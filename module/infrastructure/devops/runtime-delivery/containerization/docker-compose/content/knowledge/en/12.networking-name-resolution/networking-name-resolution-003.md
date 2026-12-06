# Distinguishing Container `localhost` from the Host and Other Containers

In the **Networking and Name Resolution** chapter, a very common Docker Compose mistake is an application inside a container trying to connect to a database using `localhost:5432` or Redis using `127.0.0.1:6379`, even though the database/Redis is running in a **different container**. The address looks reasonable at a glance, yet `localhost` always refers to **the network namespace where the calling process is running**. Consequently, `localhost` inside an application container does not automatically point to the host machine, nor does it point to the database container.

This lesson helps you answer three questions accurately: **where are you running from**, **which process do you want to reach**, and **which network is the target on**. Afterward, you will build a Docker Compose stack with an HTTP API, Redis, and a network-probing container to observe service DNS, loopback, internal ports, and published ports. This is foundational for operating reproducible development/integration testing stacks with multiple services, networks, volumes, and healthchecks.

## 1. `localhost` Belongs to the Calling Process's Network Namespace

`localhost` usually resolves to IPv4 loopback `127.0.0.1` or IPv6 `::1`. Loopback is the internal path of a **single network namespace**. Docker Engine normally gives each container its own network namespace, complete with its own interfaces, IP addresses, routing table, and listening ports.

Imagine a stack with three places where commands run:

- **Host machine**: your terminal and browser.
- **`api` container**: HTTP process running on port `8000`.
- **`cache` container**: Redis running on port `6379`.

In all three places, `localhost` means "myself"—but **"myself" is three different network entities**.

| Where the command runs | `localhost` / `127.0.0.1` points to | Does NOT automatically point to |
| --- | --- | --- |
| Terminal on the host | Network namespace of the **host** | Container `api` or `cache` |
| Shell/process inside `api` | Network namespace of **container `api`** | Host or container `cache` |
| Shell/process inside `cache` | Network namespace of **container `cache`** | Host or container `api` |
| Shell inside container `probe` | Network namespace of **container `probe`** | Any other container |

**Important exception:** special network modes like `network_mode: host` allow a container process to share the host's network namespace on supported platforms. This lab uses **Compose user-defined bridge networks**, so the rule that each container has its own loopback applies. Do not treat the exception as the assumption for standard Compose setups.

### Mental Model Diagram

~~~mermaid
flowchart LR
    H["Host<br/>localhost:8080"]
    subgraph F["Network frontend"]
        A["Container api<br/>localhost:8000"]
        P["Container probe<br/>localhost: no HTTP server"]
    end
    subgraph B["Network backend"]
        C["Container cache<br/>localhost:6379"]
    end
    H -->|"Host port 8080 → container port 8000"| A
    P -->|"http://api:8000"| A
    A -->|"cache:6379"| C
    A -.->|"localhost:6379 is not Redis"| A
    P -.->|"localhost:8000 is not api"| P
~~~

In the diagram, the `probe → api` arrow uses the **service name** over a shared network; the `api → cache` arrow also uses the service name, but over the `backend` network. The self-pointing `localhost` loops indicate the actual loopback targets—**not** successful connections to the intended applications.

## 2. Service Names and Docker DNS Solve Container-to-Container Connectivity

On a user-defined network managed by Compose, Docker provides service name resolution for containers participating in the **same network**. Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  backend: {}
~~~

In this configuration, `api` can locate `cache` via hostname `cache` and connect to Redis port `6379`. Conversely, `cache` can resolve `api` when both share the `backend` network.

**Key distinctions:**

- `cache` is the **service name in YAML**, not the Docker image name.
- `cache:6379` means "port 6379 of the `cache` service on the shared network."
- A service name may resolve to a different internal IP address when a container is recreated. Applications should use the **service hostname**, not hardcode IPs.
- Docker DNS depends on **network membership**. Two containers in the same Compose project that share no network cannot automatically resolve or reach one another.
- Service names operate within Docker network DNS and **are not automatically registered in the host machine's DNS**. Typing `http://api:8000` in a host browser does not mean the same thing as calling it from another container on the same network.

On typical Docker user-defined bridge networks, containers use Docker's embedded DNS for name resolution. You may notice an internal DNS address like `127.0.0.11` when inspecting a container's resolver config, but do not mistake this internal address for an HTTP service or a way to reach containers from the host.

### Why Not Use Compose-Generated Container Names?

Container names might look like `demo-api-1`, whereas the service name `api` is more stable and manageable when containers are replaced or scaled. A service can have multiple containers, and Docker DNS can return multiple addresses in appropriate configurations. Applications need strategies to handle dropped connections and retry/re-resolve as needed; **do not rely on a one-time recorded internal IP**.

Manually setting `container_name` is not a substitute for service DNS. It also creates engine-wide name collision risks and prevents scaling a service to multiple containers.

## 3. Three Port Layers: Process Port, Container Port, Host Port

Suppose the API process **listens on `0.0.0.0:8000` inside the container** and Compose declares:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
~~~

Breaking down `127.0.0.1:8080:8000`:

| Part | Where it applies | Meaning |
| --- | --- | --- |
| `0.0.0.0:8000` in the Python command | Inside the `api` container | The process listens on all IPv4 interfaces of the container, including the Docker network interface. |
| Trailing `8000` in `ports` | **Container** port | Destination port to which Docker forwards traffic. |
| Middle `8080` | **Host** port | Port that a browser on the host machine connects to. |
| Leading `127.0.0.1` in `ports` | Bind address on the **host** | Publishes only on host loopback in standard setups; restricts incoming connections on other network interfaces. |

When the host runs `curl http://127.0.0.1:8080/`, the request passes through the **published port**, which Docker forwards to `api:8000` in the container. That does not make `127.0.0.1:8080` the right address for **another container**.

When container `probe` shares a network with `api`, it should call:

~~~text
http://api:8000/
~~~

Not:

~~~text
http://localhost:8000/
http://127.0.0.1:8080/
~~~

The latter two URLs target **`probe`'s** own loopback. Host port `8080` is also not the default service port for container-to-container communication.

### Can a Process Bind `127.0.0.1` Inside the Container?

Yes, with a consequence: if the API listens only on `127.0.0.1:8000` **inside `api`**, it accepts connections only from `api`'s own network namespace. A `probe` container calling `api:8000` targets `api`'s Docker network interface address, so it may be refused even though the API works fine when calling `localhost:8000` from inside `api`.

**Practical rule:** web servers running in containers usually need to bind `0.0.0.0` or the appropriate interface address so other containers or host port publishing can reach them. Limiting access sources should be controlled via networks, host publish bind addresses, firewalls, and authentication—not merely via hostname choices.

## 4. `ports`, `expose`, and Internal Networks Are Not the Same

Docker Compose supports:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
    expose:
      - "8000"
~~~

The two fields are **not synonymous**:

- `ports` **publishes** a container port to a **host** address/port. The example maps host loopback `8080` to container `8000`.
- `expose` **documents ports intended for inter-container communication** without **publishing** them to the host. Containers on the same network can communicate via container ports when the application is listening, even if you **do not declare `expose`**.
- `EXPOSE` in a Dockerfile serves as documentation/metadata; it does not publish ports to the host.
- Actual reachability still depends on whether the two containers share a network, the process binds the right interface, firewalls, and environment policies.

**`ports` is not needed on Redis** just for the API to connect to Redis. When the API and Redis share the `backend` network, the API uses `cache:6379`. Opening `6379` on the host increases exposure surface and is usually unnecessary for internal application flows.

| Requirement | Address/port to use | Need to publish? |
| --- | --- | --- |
| Host browser to API | `127.0.0.1:8080` | Yes, on the API service |
| Container `probe` to API (same network) | `api:8000` | No |
| Container `api` to Redis (same network) | `cache:6379` | No |
| Redis CLI running **inside `cache`** | `127.0.0.1:6379` | No |
| Tool on host directly to Redis | Requires a dedicated access path, e.g., controlled publish | Yes, if choosing the publish approach |
| Any container sharing no network with `cache` | No default service DNS path | No; first evaluate network connectivity and permissions |

## 5. Reproducible Lab: API, Redis, and Probe Container

The lab uses **three services** across **two networks** to clearly demonstrate both expected successes and expected failures of connectivity:

- `api`: runs a Python HTTP server on port `8000`; joins `frontend` and `backend`.
- `cache`: runs Redis on port `6379`, with a healthcheck and named volume; joins **only** `backend`.
- `probe`: container dedicated to running `curl`; joins **only** `frontend`. It can reach the API via name `api`, but has no `cache` service DNS on `frontend`.

Prerequisites: Docker Engine or Docker Desktop and Compose CLI v2 working. Create any working directory, e.g., `compose-localhost-lab`, containing:

~~~text
compose-localhost-lab/
└── compose.yaml
~~~

Contents of `compose.yaml`:

~~~yaml
name: loopback-lab

services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DEMO_CACHE_HOST: "cache"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    entrypoint: ["/bin/sh", "-c", "while true; do sleep 3600; done"]
    networks:
      - frontend

networks:
  frontend: {}
  backend: {}

volumes:
  redis_data: {}
~~~

**Why is this configuration well-suited for learning?**

| Field | Purpose |
| --- | --- |
| `name: loopback-lab` | Fixes the project name so networks/containers/volumes are easy to locate. |
| `api.ports` | Publishes the API only on host loopback; change the host port via `WEB_PORT` if occupied. |
| `api.command` | Makes the Python HTTP server listen on `0.0.0.0:8000` inside the container. |
| `api.networks` | API acts as an **application** bridge between two network zones, without becoming a router/NAT for `probe`. |
| `cache.networks: [backend]` | Redis is not present on the `frontend` network. |
| `probe.networks: [frontend]` | Probe and API share a network, but probe shares no network with Redis. |
| `cache.healthcheck` | `redis-cli ping` confirms Redis readiness at a basic level. |
| `api.depends_on` | Compose waits for Redis to be healthy before starting the API initially. |
| `redis_data` | Named volume retains Redis data across container lifecycles. |

`DEMO_CACHE_HOST=cache` is an example of an environment variable holding a service hostname. Python's `http.server` does not use that variable to call Redis by default; verification commands later will explicitly open connections. The goal of the lab is **observing networking**, not building a business API that reads Redis.

**Safety note:** Redis in this lab has no password configured and does not publish port `6379` to the host. Use only in trusted learning environments; in shared/production stacks, evaluate secrets, authentication, network restrictions, and access control. Python `http.server` is for demos, not for use as a production web server.

### Starting and Inspecting Objects

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps -a
~~~

`config -q` validates the configuration before running; `config` shows networks, volumes, and ports after interpolating `WEB_PORT`. `up -d --wait` waits for services to be running or healthy when healthchecks are present. If your CLI does not support `--wait`, run `up -d` and check `ps`/`logs`.

In the lab, no `.env` file is needed: `${WEB_PORT:-8080}` defaults to `8080`. If host port `8080` is busy, create a `.env` next to the YAML with `WEB_PORT=8081` and run `up -d`; the host port changes while the container port remains `8000`.

## 6. Experiment A: From Host to API via Published Port

In a **terminal on the host**, run:

~~~bash
curl -I http://127.0.0.1:8080/
docker compose port api 8000
docker compose ps
~~~

`curl -I` sends an HTTP HEAD request. The Python HTTP server in the lab returns a success response (typically `HTTP/1.0 200 OK`) if the API is running. `docker compose port api 8000` is expected to show the published host address/port, e.g., `127.0.0.1:8080`.

If you changed `WEB_PORT`, replace `8080` in the URL above with the actual value printed by `docker compose port`. When using a Docker context pointing to a **remote Engine**, host ports are published on **the machine running the Engine**, not necessarily on the laptop where you type the command. Similarly, Docker Desktop has a forwarding layer between the host machine and its Linux VM; use a URL supported by that environment.

**Path analysis:** `127.0.0.1:8080` here is the **host's** loopback. Docker forwards the request through the publish mapping to port `8000` of container `api`. Looking only at `http.server` opening port `8000` inside the container does not imply the host can call `localhost:8000` directly; you must check `ports`.

## 7. Experiment B: From `probe` to `api` by Service Name

Containers `probe` and `api` both join the `frontend` network. Call from **`probe`**:

~~~bash
docker compose exec probe curl --noproxy '*' -I http://api:8000/
~~~

Expected result is HTTP 200. There is no need to publish `api` port `8000` to the host for `probe` to call it. `api` is resolved by Docker DNS to the API container's address on the `frontend` network.

Try intentionally calling the wrong targets:

~~~bash
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://localhost:8000/
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://127.0.0.1:8080/
~~~

Both commands above are **expected to fail** under the lab configuration. Both target **`probe`'s** loopback, where no corresponding HTTP process exists. Port `8080` in the second command is also the **host's** published port, not a port exposed by `api` on the `frontend` network.

These failing commands may return non-zero exit codes; that is an **intentional outcome of the lesson**, not a prompt to modify the `probe` container. The `--noproxy '*'` flag prevents any environment HTTP/HTTPS proxy from altering the internal test path.

### Clues to Tell Where You Are

- `docker compose exec probe ...` runs a command **inside the `probe` container**.
- `docker compose exec api ...` runs a command **inside the `api` container**.
- `curl ...` typed directly in a host terminal runs in the host's network.
- The name `api` is service DNS meaningful from containers on the same network, and should not be assumed to be a hostname on the user's host machine.

If `probe` reaches the API via `api:8000` but not via `localhost:8000`, you have demonstrated the role of **network namespaces** and **service DNS**.

## 8. Experiment C: `api`'s `localhost` Differs from `cache`'s `localhost`

Verify that `api` sees **its own** HTTP server via loopback:

~~~bash
docker compose exec api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Expected output: `200`.

Next, from **`api`**, resolve Redis by service name:

~~~bash
docker compose exec api python -c 'import socket; print(socket.gethostbyname("cache"))'
~~~

The output is an internal IP for Redis on `backend`. The exact address is **not fixed**; do not write it into YAML.

Test a TCP connection to Redis:

~~~bash
docker compose exec api python -c 'import socket; s=socket.create_connection(("cache", 6379), timeout=3); print("connected to cache:6379"); s.close()'
~~~

Expected output is `connected to cache:6379`. This is only a **TCP path check**, not Redis authentication or a full Redis operation test. The Redis service publishes no port to the host; `api` connects because both join `backend`.

Test the wrong target:

~~~bash
docker compose exec api python -c 'import socket; socket.create_connection(("127.0.0.1", 6379), timeout=3)'
~~~

The final command is expected to raise `ConnectionRefusedError`, because no Redis process is listening on **`api`'s** loopback. Even though API and Redis belong to the same Compose project, `127.0.0.1:6379` inside API **does not** turn into `cache:6379`.

Conversely, run directly inside **`cache`**:

~~~bash
docker compose exec cache redis-cli -h 127.0.0.1 -p 6379 ping
~~~

Expected output is `PONG`. Inside the `cache` container, `127.0.0.1:6379` truly is Redis running in the same namespace. These three checks make it clear: **the same loopback address yields different results depending on where the calling process runs**.

## 9. Experiment D: Service DNS Depends on a Shared Network

In the Compose YAML:

- `api` joins `frontend` and `backend`.
- `probe` joins only `frontend`.
- `cache` joins only `backend`.

Therefore, `probe` can find `api`, but there is no `cache` service DNS on `probe`'s network. Test:

~~~bash
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://cache:6379/
~~~

Under this configuration, the expected output is an error similar to `Could not resolve host: cache`. The command uses `curl` to test name resolution; **Redis does not speak HTTP**, so even if the hostname resolved, an HTTP request is not a proper Redis test. If you see a different proxy error, remember that we disabled proxies with `--noproxy '*'`.

### Using `network inspect` to Confirm Membership

~~~bash
docker network ls --filter "label=com.docker.compose.project=loopback-lab"
docker network inspect loopback-lab_frontend
docker network inspect loopback-lab_backend
docker compose ps -a
~~~

If the project name is not overridden, Docker Compose normally names the networks `loopback-lab_frontend` and `loopback-lab_backend`. In `docker network inspect`, look under `Containers` to see the endpoints attached to each network, along with `Labels` tying them to the project and logical network name.

| Network | Expected containers |
| --- | --- |
| `loopback-lab_frontend` | `api` and `probe` |
| `loopback-lab_backend` | `api` and `cache` |

A service joining two networks **does not automatically become a router for other containers**. `probe` cannot assume it is allowed to reach `cache` merely because `api` sits on both. If a real API implements logic that queries Redis, `probe` can call the API and let **the API perform the Redis operation on `probe`'s behalf** at the application layer; that is an entirely different flow from `probe` opening TCP directly to `cache`.

### Hands-On Variation: Temporarily Adding `probe` to `backend`

To verify network relationships, you can edit **only `probe`'s configuration** to:

~~~yaml
probe:
  image: curlimages/curl:8.11.1
  entrypoint: ["/bin/sh", "-c", "while true; do sleep 3600; done"]
  networks:
    - frontend
    - backend
~~~

This is a **snippet under `services`**, not a standalone Compose file. After re-applying with `docker compose up -d`, `probe` also joins `backend`; it now has a DNS path to `cache`. However, expanding `probe`'s network membership simultaneously opens direct access to Redis—**use this only for learning or debugging when needed**, then revert. In real applications, network segmentation should follow the principle of least privilege.

## 10. When a Container Needs to Call a Service Running on the Host

A different requirement from container-to-container communication is: **an application inside a container needs to reach a service actually running on the host machine**. Here, `localhost` inside the container still points to **the container**, not the host.

Two common approaches:

1. On **Docker Desktop**, the special hostname `host.docker.internal` is commonly supported for containers to reach the host.
2. With **Docker Engine on Linux** and supported configurations, you can declare a hostname mapping using the `host-gateway` value.

Example additional configuration for a service:

~~~yaml
services:
  api:
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

This setting lets the container resolve `host.docker.internal` to the Docker-supported host gateway address; it **does not automatically open ports**, start services, or guarantee connection success. The host machine must have a process listening on an address/interface reachable from containers, and firewalls/network policies must permit it.

**Important warning:** if the service on the host binds only to `127.0.0.1`, connections to the host gateway address may **fail to reach that service**. Do not change it to bind `0.0.0.0` on a development machine just to test without checking security implications; restrict firewalls and listening addresses appropriately.

| Target to call from a container | Approach |
| --- | --- |
| Process inside the same container | `localhost:<container-port>` |
| Compose service on the same network | `<service-name>:<container-port>` |
| Actual service running on host, Docker Desktop | `host.docker.internal:<host-service-port>` when supported by config/version |
| Service running on host, Linux Engine | Host gateway or reachable host IP, with appropriate config/permissions |
| External non-Docker service on Internet/VPN | Service's real DNS/IP, permitted by network and access policies |

In this lab, `host.docker.internal` is **not needed** to reach Redis or the API from another container. API and Redis already have Docker networks and service DNS. Only use host-bound paths when **the target genuinely resides on the host**.

## 11. Aliases, Scaling, and Changing Addresses

Compose allows declaring aliases scoped to a network. Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      frontend:
        aliases:
          - http-backend

networks:
  frontend: {}
~~~

If the calling container and `api` share the `frontend` network, hostname `http-backend` can also resolve to the `api` service. Aliases are **scoped per network**; assigning the same alias to multiple containers/services can make resolution non-deterministic across targets, so avoid unintended duplicate aliases.

When scaling a service, the service name may correspond to multiple endpoints. Do not assume only a single IP is ever returned, or cache an IP forever. Running `docker compose up` to apply changes can replace containers, invalidating old IPs. Applications should have timeouts, reconnect handling, and DNS re-resolution suitable for their protocol.

Also distinguish these concepts:

| Concept | Purpose | Is it the default way other containers find a service? |
| --- | --- | --- |
| Service name (`api`) | Logical identifier in Compose; DNS on shared network | **Yes** |
| Network alias (`http-backend`) | Additional name, per network | Yes, within the declared network |
| Container `hostname` | Sets the hostname inside the container | Not a default substitute for network service discovery |
| `container_name` | Container object name on the Engine | Should not be hardcoded as a long-term endpoint |
| Container IP address | Current network endpoint | Not durable across container recreation |
| `localhost` / `127.0.0.1` | Calling namespace's loopback | **No**, unless the target truly is in the same namespace |

## 12. How Do Healthchecks, Environment Variables, and Secrets Relate to Connectivity?

Working networking does not guarantee the application is ready. In the lab:

- `api` has an HTTP healthcheck calling `http://127.0.0.1:8000/` **from the `api` container itself**, so using `localhost` here is **correct**.
- `cache` has a `redis-cli ping` healthcheck running **inside the `cache` container**, so checking `127.0.0.1:6379` is appropriate in context.
- `depends_on: condition: service_healthy` makes Compose wait for Redis to be healthy before starting `api`. It **does not** repair connections later if Redis restarts or drops off the network.
- `DEMO_CACHE_HOST=cache` only provides the **hostname string** to the service; for an application to actually access Redis, code must read that variable and select the right port `6379`.
- The named volume `redis_data` preserves Redis data when the container is recreated; it **does not preserve** old IPs or network connections.
- Secret files (if an application has DB/Redis passwords) are provided to containers through their own mechanism, **unrelated to where `localhost` points**. Having DNS and TCP connectivity does not imply authentication succeeded.

To test persistent data without exposing Redis to the host:

~~~bash
docker compose exec cache redis-cli SET networking:lesson "persisted"
docker compose exec cache redis-cli GET networking:lesson
docker compose down
docker compose up -d --wait
docker compose exec cache redis-cli GET networking:lesson
~~~

If reusing the same named volume and Redis has persisted data per its AOF configuration, the `GET` after coming back up will return `"persisted"`. After `down` then `up`, networks and containers may be newly created and IPs may change; continuing to use the **service name** for new connections remains valid. Only run `docker compose down --volumes` when you genuinely want to delete lab volumes/data.

## 13. Debugging: Wrong Name, Wrong Port, or Application Not Listening?

When connectivity fails, identify the **sender**, **intended target**, **hostname**, **port**, **shared network**, and **process status**. Recommended inspection sequence:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker network ls --filter "label=com.docker.compose.project=loopback-lab"
docker network inspect loopback-lab_frontend
docker network inspect loopback-lab_backend
docker compose port api 8000
~~~

| Symptom | Primary possibility | Direction to check |
| --- | --- | --- |
| `api` calling `localhost:6379` gets refused | `localhost` is the `api` container, not Redis | Use `cache:6379`; verify shared `backend` network. |
| `probe` calling `localhost:8000` fails | `localhost` is `probe`, not `api` | Use `api:8000` on the `frontend` network. |
| Host cannot reach `localhost:8000`, but `localhost:8080` works | `8000` is the container port, `8080` is the host port | Check `ports` and `docker compose port api 8000`. |
| `probe` cannot resolve `cache` | `probe` is not on the `backend` network | Check `docker network inspect`; evaluate architecture instead of widening networks carelessly. |
| DNS resolves `api` but TCP is refused | HTTP server not listening on the right port/interface, or process failed | Check logs, `ps`, command, and `0.0.0.0` binding. |
| `api:8080` fails while `api:8000` works | Confused host port with container port | Container-to-container uses container port `8000`. |
| Host cannot open `http://api:8000` | Docker service DNS does not exist on the host by default | Use the published host address, e.g., `127.0.0.1:8080`. |
| Container cannot call `host.docker.internal` | Platform/daemon doesn't support it, or host bind/firewall blocks it | Check Docker Desktop/Linux `host-gateway` and actual service on host. |
| Container `running` but `unhealthy` | Process exists, but healthcheck is failing | Read logs, run the probe from **the right container**. |
| Open connection drops after `up` recreates a service | Old container/IP/endpoint changed | Use service name, open new connection, implement timeouts/retries. |
| Redis still has data after `down` | Named volume was preserved | Expected default behavior; inspect mounts/volumes before deleting. |

**Step-by-step diagnostic flow for a real issue:**

1. Read the `localhost:...` URL and identify **whether the command/app runs on the host or inside which container**.
2. If the target is another container, replace `localhost` with the appropriate **service name** and **container port**.
3. Verify both services share a **common network** using `docker compose config` and `docker network inspect`.
4. Verify the target has a process **listening** on the right interface/port, along with `ps`/`logs`/healthchecks.
5. If going from host to container, verify `ports`, published port, and host bind address.
6. If going from container to host, use a supported host gateway mechanism and inspect firewalls, bind addresses, and the Docker context.
7. If TCP connects yet the application still errors, move on to checking protocol, auth/secrets, data, and retry handling.

A DNS error, a connection refused error, and an HTTP 503 are **three distinct failure stages**. Observe the specific message rather than randomly renaming containers, adding `ports`, or wiping volumes.

## 14. Hands-On Exercises

1. **Predict loopback.** In the three-service lab, does `localhost:8000` target the same destination when called from the host, `api`, `cache`, and `probe`? Predict which ones have an HTTP server listening and explain each case.
2. **Prove service DNS.** Run `docker compose exec probe curl --noproxy '*' -I http://api:8000/`. Why is `ports` unnecessary for this connection? What role does host port `8080` play?
3. **Prove `localhost` misuse.** From `api`, run Python to open a connection to `127.0.0.1:6379` and then `cache:6379`. Record the difference and explain it in terms of network namespaces.
4. **Verify network isolation.** Have `probe` call `cache:6379`, then use `docker network inspect` to show why the name did not resolve. If you temporarily attach `probe` to `backend`, what changes in reachability and risk?
5. **Distinguish bind addresses.** Predict what happens if you change Python's HTTP server from `--bind 0.0.0.0` to `--bind 127.0.0.1` while keeping `ports` and the `frontend` network. Test from inside `api` and then from `probe`.
6. **Change the host port.** Set `WEB_PORT=8081` in `.env` and run `up -d`. Which address changes: `127.0.0.1:8081` on the host or `api:8000` inside `frontend`? Why?
7. **Host gateway.** A real HTTP service runs on the host, outside Compose. How would you verify using `host.docker.internal` on Docker Desktop vs. Linux Engine? Why might it still fail to connect if the server binds only to host loopback?
8. **Lifecycle.** Write a Redis key, run `down`, and then `up`. Explain why data can be preserved while container IDs/IPs may change, and why applications should reconnect using hostname `cache`.
9. **Investigation scenario.** A service declares `DB_HOST=localhost` and `DB_PORT=5432`, while PostgreSQL runs in a `db` service with no published ports. Correct the intended connection configuration and list the DNS/network, healthcheck, data, and secrets checks to run if connections still fail.

**Completion criteria:** you can distinguish host `localhost` from each container's `localhost`; choose the right service name/internal port for container-to-container communication; understand that `ports` only publishes host ports, `expose` does not grant network permissions, and service DNS depends on shared networks; know when to use host gateways; and verify with `compose ps/logs`, `network inspect`, `curl`, or TCP checks from the right namespace.

## Key Takeaways

**`localhost` always refers to where the calling process is running.** Inside container `api`, `localhost` is `api`; inside container `cache`, it is `cache`; on the host, it is the host. For one container to call another, use **the Docker Compose service name and container port**, and ensure they share a **common network**. For the host to call a container, **publish a port** and use the host address/port; for a container to call a real service on the host, use a reachable host address or platform-appropriate `host.docker.internal` mechanism. Never hardcode container IPs, never expose database ports to the host solely so other containers can connect, and always separate DNS errors, TCP errors, application/healthcheck errors, and authentication or data errors.
