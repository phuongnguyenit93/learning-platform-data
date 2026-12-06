# Understanding the Default Network and Service-to-Service Connectivity

In the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a very common requirement is allowing an API to connect to a database, a web frontend to connect to a backend, or a worker to connect to Redis without knowing each container's IP address beforehand. **Docker Compose creates a default network for the project and provides service name resolution on that network.** As a result, components of a stack can communicate using configuration-stable addresses such as `db:5432` or `cache:6379`, even when containers are recreated.

This lesson focuses on the **default network**, DNS resolution by **service name**, the conditions required for two containers to communicate, and how to diagnose connectivity errors. The goal is to be able to build and verify a multi-service development/integration testing stack using networks, volumes, environment variables, and healthchecks for their intended purposes.

## 1. What Is the Default Network?

When a `compose.yaml` file defines services **without declaring `networks` on them**, Docker Compose automatically creates and attaches them to the project's **default network**.

Minimal configuration example:

```yaml
name: networking-lab

services:
  web:
    image: nginx:stable-alpine

  cache:
    image: redis:7-alpine
```

When running:

```bash
docker compose up -d
```

Compose will typically create:

- Two containers for the `web` and `cache` services.
- A default network named something like `networking-lab_default`.
- Each container attached to that network with an internal IP address.
- Docker-provided DNS on the network so containers on the same network can resolve the names `web` and `cache`.

The name `networking-lab_default` is typical when using `name: networking-lab` and not overriding the network name. If the project name or network configuration changes, resource names may also differ.

```mermaid
flowchart TB
    H["Host running Docker Engine"]
    subgraph P["Compose project: networking-lab"]
        subgraph N["networking-lab_default"]
            W["Service web / Nginx container :80"]
            C["Service cache / Redis container :6379"]
            T["Service toolbox / Alpine container"]
        end
    end
    H --> P
    T -->|"DNS: web → web container IP"| W
    T -->|"DNS: cache → cache container IP"| C
    W <-.->|"Can communicate if application is listening"| C
```

**You do not need to manually create a network with `docker network create` for this case.** Compose manages the network along with the project lifecycle. Custom network configuration is only needed when you want to change the connectivity topology, restrict which services can see one another, or share a network intentionally.

### The Default Network Is Not the Same as Docker's Default `bridge` Network

Compose typically creates a **user-defined bridge network** for the project on a single-host Docker Engine. This is **not** the pre-created network literally named `bridge` in Docker. A user-defined bridge supports service discovery via internal DNS by name; Docker's default `bridge` network has different name discovery behavior, so the two should not be equated.

## 2. Conditions for Two Services to Communicate by Name

For a container to call `http://web:80` or connect to `cache:6379`, all of the following must be satisfied simultaneously:

1. **A shared network path:** the calling container and the target container are attached to at least one common, appropriate Docker network.
2. **Name resolution within the network scope:** Docker provides the service name/alias on that network; the lookup points to an existing endpoint.
3. **Target process is listening:** the web server must listen on port 80, and Redis must listen on port 6379 inside the container.
4. **Application uses the right protocol/port:** HTTP to Nginx, Redis protocol to Redis; DNS only resolves the target address.
5. **Service is ready to respond:** DNS returning an IP does not prove the application has finished starting, received the right secrets, or that the database is accepting connections.

On the same network, addresses used by applications typically look like:

| Calling from container A | Address in application config | Meaning |
|---|---|---|
| API calling PostgreSQL | `db:5432` | `db` is the **service** name, 5432 is the port **inside the PostgreSQL container**. |
| Worker calling Redis | `cache:6379` | `cache` is the Redis service name on the shared network. |
| Toolbox calling Nginx | `http://web:80` | HTTP to the Nginx service name; port 80 is the container port. |
| Browser on host calling Nginx | `http://localhost:8098` if port is published | This is the **host** address; requires a corresponding `ports` declaration. |

Avoid taking an IP address from `docker inspect` and hardcoding it in static configuration: when a container is recreated, its IP can change, whereas **service name remains the connection method Compose is designed to support**.

## 3. Hands-On: Using `toolbox` to Test DNS and Connectivity

We will bring up three services on the default network:

- `web`: Nginx serving HTTP on internal port 80.
- `cache`: Redis with a healthcheck and a named volume `redis_data` to persist data.
- `toolbox`: Alpine running in the background so you can exec into the container and test service names with `nslookup` or HTTP requests with `wget`.

### 3.1. Create the `compose.yaml` File

Create a dedicated directory `networking-lab` and place the following `compose.yaml` file inside it:

```yaml
name: networking-lab

services:
  web:
    image: nginx:stable-alpine

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  toolbox:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      cache:
        condition: service_healthy

volumes:
  redis_data:
```

**There is no `networks:` section at either the service level or top level.** That absence is exactly what connects all three services to the project's default network. The `redis_data` volume is for Redis data; it is **not** a network and does not participate in name resolution. The `redis-cli ping` healthcheck confirms Redis responds at check time.

`depends_on: condition: service_healthy` makes Compose wait for `cache` to become healthy when initializing `toolbox`. This mechanism only assists startup ordering; it does not automatically guarantee all subsequent connections will succeed—applications still need retry/backoff when a dependency loses connectivity.

### 3.2. Start and Inspect the Resources

In the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
docker network ls --filter "label=com.docker.compose.project=networking-lab"
```

With this configuration, you will usually see the `networking-lab_default` network. To inspect container endpoints attached to the network:

```bash
docker network inspect networking-lab_default
```

Under `Containers`, the network should list the containers for `web`, `cache`, and `toolbox`. The IP addresses shown in the output are for **observation only**; do not copy them into static application configuration.

### 3.3. Resolve Service Names from `toolbox`

Run:

```bash
docker compose exec toolbox nslookup web
docker compose exec toolbox nslookup cache
```

In a typical Docker Engine environment with a user-defined bridge, Docker provides internal DNS to containers, commonly via `127.0.0.11` in `/etc/resolv.conf`. The `nslookup` output will show `web` or `cache` resolving to a Compose network IP address. The actual address is not fixed and may change after a container is recreated.

Verify that HTTP actually works:

```bash
docker compose exec toolbox wget -qO- http://web:80
```

The output is typically the default Nginx welcome page. This command proves **both name resolution and application connectivity**, which is stronger than running `nslookup` alone.

Test Redis using the tool included in the Redis image:

```bash
docker compose exec cache redis-cli -h cache -p 6379 ping
```

The expected result is `PONG`. This command runs **inside the `cache` container**, but intentionally connects using the service name `cache` to test network connectivity by hostname instead of connecting to `localhost`. To test Redis connectivity from an actual client in another service, that client must have a compatible Redis client/protocol tool; `wget` uses HTTP and is not a tool for testing Redis.

### 3.4. Verify Persistent Data Independently of DNS

Write a value to Redis:

```bash
docker compose exec cache redis-cli SET lesson:network ok
docker compose exec cache redis-cli GET lesson:network
```

Then run:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:network
```

The value `ok` persists when Redis uses the named volume `redis_data` with AOF mode enabled. A regular `down` stops and removes Compose-managed containers and networks while **preserving named volumes**. This lets development/integration testing environments recreate the stack without wiping data that should be kept.

**Do not run `docker compose down --volumes` unless you are ready to lose the data in the volumes.**

## 4. Service Name vs. IP, Hostname, and Container Name

### Service Name Is the Recommended Connection Point

In the example, `web` and `cache` are **service names**, declared directly under `services:`. Internal DNS allows a container on the **same network** to use that name to locate the endpoint. When upgrading or recreating a service:

```bash
docker compose up -d --force-recreate web
docker compose exec toolbox nslookup web
docker compose exec toolbox wget -qO- http://web:80
```

The `web` container is recreated, and its IP address **may** change; Docker updates the service's name resolution records on the network. Therefore, clients should **re-resolve names and handle dropped connections**, rather than holding onto old IPs indefinitely. `--force-recreate` can interrupt `web` during the lab, so only run it in test environments.

### Comparing Four Concepts

| Concept | Role | Should it be used as a service-to-service address? |
|---|---|---|
| **Service name** (`web`, `cache`) | Logical name in the Compose file; resolvable on a shared network. | **Yes**, this is the standard and configuration-stable approach. |
| **Container IP** | Endpoint address assigned by Docker when the container attaches to a network. | **Do not hardcode**; it can change after recreation. |
| **`hostname:`** | Sets the hostname inside the container according to config. | Should not be treated as a substitute for service DNS; to add custom access names, use a network alias. |
| **`container_name:`** | Explicitly sets the Docker container name. | Usually unnecessary; can cause name collisions and restrict service scaling. |
| **Network alias** | Additional name for an endpoint/service within the scope of a specific network. | Usable when legitimately needed; avoid duplicate aliases that make the target unpredictable. |

If an alias is needed, you can configure it for a service on a specific network:

```yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      backend:
        aliases:
          - postgres-internal

networks:
  backend:
```

Containers on the `backend` network can use either `db` or `postgres-internal`. An alias is meaningful **only within that network**. If multiple services/containers share the same alias, you should not rely on which specific endpoint a DNS query will point to.

## 5. Distinguishing Internal Ports, `ports`, `expose`, and `localhost`

### 5.1. Service-to-Service Uses the Container Port

Nginx in the example listens on port 80 **inside the container**. From `toolbox`, the following command works even though the `web` service has no `ports:` declared:

```bash
docker compose exec toolbox wget -qO- http://web:80
```

Similarly, an API can use `cache:6379` to connect to Redis on the same network **without** publishing the Redis port to the host.

### 5.2. Publishing Ports Is Only Needed When the Host or Outside Needs Access

If you want to open Nginx from a browser **on the machine running Docker**, add the following under the `web` service:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8098:80"
```

After applying the configuration with `docker compose up -d web`, a browser on the host can access `http://localhost:8098`. For connections **from `toolbox`**, still use `http://web:80`—**not** port 8098. The host port is 8098 and the container port is 80; they serve two different access paths.

Mapping `127.0.0.1:8098:80` restricts publishing to the host loopback instead of opening it across all interfaces. When running Docker Engine on another machine, the browser's `localhost` may also not be the machine hosting the Engine.

### 5.3. `localhost` Inside a Container Means Only That Container

From `toolbox`:

- `http://localhost:80` looks for port 80 **inside the `toolbox` container itself**, so it is not Nginx's address.
- `http://web:80` finds Nginx via service DNS on the Compose network.
- `127.0.0.1` and `localhost` inside a container do not point to the Docker host by default.

There are platform-dependent mechanisms to reach the host from a container, such as `host.docker.internal`, but that is a **container-to-host** problem, distinct from **service-to-service**; you do not need it when two services share a Compose network.

### 5.4. `expose` Does Not Replace `ports` and Is Not a Firewall

`expose` documents the internal ports a service is expected to use, but **does not publish ports to the host**. Two containers on the same network can still connect to a listening port even without a corresponding `expose:` entry. Adding `expose` does not automatically create rules blocking other ports on the same network.

| Connection | Address to use | Is `ports` needed? |
|---|---|---|
| Toolbox → Nginx on same network | `http://web:80` | **No** |
| Application → Redis on same network | `cache:6379` | **No** |
| Browser on host → Nginx | `http://localhost:8098` | **Yes**, requires appropriate 8098:80 publishing |
| Toolbox → toolbox itself | `localhost:<port>` | No; this is toolbox's loopback |

## 6. Default Networks Are Isolated Per Project

Typically, each Compose project has its own default network. For example, if the same file is run for two projects `lab-a` and `lab-b`, the default networks will look like:

- `lab-a_default`.
- `lab-b_default`.

The service name `web` in `lab-a` resolves within **`lab-a`'s network**; a container attached only to `lab-b_default` does not automatically see `lab-a`'s `web` service. This is how Compose reduces collisions between dev/test stacks sharing a Docker Engine.

**Project-level separation is not absolute isolation across all resources.** If two projects publish the same host port, share a bind mount, access the same external database outside Docker, or both attach to an external network, they can still affect each other.

If you want to run **two copies** of the lab simultaneously without host port conflicts, use the configuration **without `ports`** from Section 3 and run:

```bash
docker compose -p lab-a up -d
docker compose -p lab-b up -d

docker network ls --filter "label=com.docker.compose.project=lab-a"
docker network ls --filter "label=com.docker.compose.project=lab-b"
```

Check Redis in each project:

```bash
docker compose -p lab-a exec cache redis-cli SET project:marker A
docker compose -p lab-b exec cache redis-cli GET project:marker
```

With `lab-b`'s fresh volume, `GET` will typically return `(nil)`; each project has its own named volume prefixed with the project name per default naming rules. This demonstrates Compose's separation of both networks **and** volumes. To clean up both projects, pass the corresponding `-p`:

```bash
docker compose -p lab-a down
docker compose -p lab-b down
```

The `down` command does not delete default named volumes. If on another run you added `ports: "127.0.0.1:8098:80"`, the second project would need to change or omit the host port to avoid conflicts.

## 7. When You Need Network Segmentation: `frontend` and `backend`

For multi-component applications, you may **not want all services on the same network**. For example, Nginx serves the frontend, Redis runs on a backend network, and an integration service needs access to both.

Here is an **independent alternative configuration**, not layered onto the file from Section 3:

```yaml
name: segmented-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - frontend

  cache:
    image: redis:7-alpine
    networks:
      - backend

  toolbox:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    networks:
      - frontend
      - backend

networks:
  frontend:
  backend:
```

When a service explicitly declares `networks:`, Compose attaches that service to **only the listed networks**; it does not automatically add the default network for that service. In this example:

- `web` is only on `frontend`.
- `cache` is only on `backend`.
- `toolbox` is on **both**, so it can resolve and reach both `web` and `cache`.
- `web` and `cache` **share no common network**, so they cannot rely on direct DNS/service-name communication between them in this configuration.

```mermaid
flowchart LR
    subgraph FE["frontend network"]
        WEB["web"]
        TB1["toolbox"]
    end
    subgraph BE["backend network"]
        CACHE["cache"]
        TB2["toolbox"]
    end
    TB1 --- TB2
    TB1 --> WEB
    TB2 --> CACHE
    WEB -. "No shared network" .- CACHE
```

To test:

```bash
docker compose up -d
docker compose exec toolbox nslookup web
docker compose exec toolbox nslookup cache
docker compose exec toolbox wget -qO- http://web:80
docker compose down
```

You do not need to assign static IPs or customize DNS to achieve this topology. When a service must use a pre-managed **external** network, you can declare `external: true`, but you must ensure the network exists and understand that `docker compose down` does not remove external resources. Sharing an external network across projects also expands the scope of connectivity/name discovery, requiring proper control of aliases and access permissions.

## 8. DNS Resolving a Name Does Not Mean the Application Is Ready

The following phenomena belong to **three different layers**:

1. **DNS resolution**: `nslookup cache` returns one or more addresses.
2. **TCP connection to port**: is the target process listening on `cache:6379`?
3. **Application request handling**: does Redis respond `PONG`, does the database accept authentication, has the API finished migrations and returned a valid response?

`depends_on` and healthchecks can help delay dependent startup steps; they do not guarantee smooth connectivity afterward. When a container restarts or is recreated, its IP address and open TCP connections can change or close. Applications should re-resolve names, establish fresh connections, and apply retry/backoff appropriately.

With multi-replica services, a single service name may represent multiple endpoints; do not assume DNS always returns **a single IP** or provides full application load balancing. When designing multi-replica systems, you must consider orchestration tooling, load balancing, session state, and host ports. In particular, publishing **a fixed host port** can cause conflicts if you scale multiple containers of the same service on a single Engine.

## 9. Diagnosing Service Name and Connectivity Errors

| Symptom | First check | Troubleshooting direction |
|---|---|---|
| `nslookup web` reports name not found | Do the caller container and `web` share a network? Is the service name exact? | Inspect `docker compose config --services` and `docker network inspect`. |
| DNS returns an IP but `wget http://web:80` fails | Is Nginx running/ready and listening on port 80? | Check `docker compose ps --all`, `docker compose logs web`. |
| Container calling `localhost:6379` cannot reach Redis | `localhost` is the calling container, not the `cache` service. | Use hostname `cache` and container port `6379`. |
| Host browser cannot reach `web` | Has the service published a host port, or did it publish the wrong address/port? | Add appropriate `ports` and use the host address/port. |
| Old service name still used after config change | Is the app hardcoding the name or using an old/orphan container? | Check effective config, project labels, and existing containers. |
| Name is correct but connections fail intermittently | Container recreation, process restart, healthcheck failure, dependency timeout? | Check logs/healthcheck, implement retry and reconnect by name. |
| Project A cannot resolve Project B's service | Both projects are on separate default networks. | Share a network intentionally if genuinely needed, or use an explicit access endpoint. |
| DNS succeeds but service rejects access | Authentication/secrets, protocol, ACLs, database permissions? | Check application and security config; DNS does not replace authentication. |

Practical verification sequence in the `networking-lab` project:

```bash
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker network ls --filter "label=com.docker.compose.project=networking-lab"
docker network inspect networking-lab_default
docker compose exec toolbox nslookup web
docker compose exec toolbox wget -qO- http://web:80
docker compose logs --tail=100 web
docker compose logs --tail=100 cache
```

If `toolbox` is not running, `exec` will fail; first use `ps --all` and `logs` to determine whether `cache` has not yet reached `healthy`, preventing the `depends_on` condition from being satisfied. Knowing service DNS **does not** fix application healthcheck or secret errors.

## 10. Relationship to Environment Variables, Secrets, and Persistent Data

Service addresses are usually passed via environment variables instead of being hardcoded in source code:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    command: ["sh", "-c", "sleep 3600"]

  cache:
    image: redis:7-alpine
```

Both services are on the same default network, so the `api` app can use `REDIS_HOST=cache` and `REDIS_PORT=6379` to open a connection to Redis (this example only declares the configuration; the Alpine image here **does not include a Redis client application**). This keeps the logical address stable when container IPs change.

However, **being on the same network does not mean secure or authorized access**. DNS only locates the destination. For databases, APIs, or message brokers that protect data, you must still use proper credentials/secrets and access restrictions. Secrets mounted as files or managed securely are not replaced by DNS. Do not publish internal ports such as PostgreSQL/Redis to the host just so Compose services can talk to each other.

Persistent data is yet another concept: named volumes preserve files/databases across container recreations; networks preserve logical connectivity between services. When running `docker compose down` followed by `up -d`, Compose may create a new network and new containers, yet services still find each other by **name**, and volumes can still retain data. These are two independent foundations that make an integration environment reproducible.

## 11. Self-Check Exercises

**Exercise 1 — Identifying the default network.** With the `compose.yaml` file in Section 3, run `docker compose up -d` and then `docker network ls`. Why does `networking-lab_default` appear even though `networks:` was not declared?

**Exercise 2 — DNS and real connectivity.** Run `nslookup web` and `wget -qO- http://web:80` from `toolbox`. How do the results of the two commands test different layers? Why is `ports` not needed for `toolbox` to reach Nginx?

**Exercise 3 — `localhost` and host ports.** If you publish `127.0.0.1:8098:80`, distinguish `http://localhost:8098` in a host browser from `http://web:80` inside `toolbox`. Why is `http://localhost:8098` inside `toolbox` not the right way to call Nginx?

**Exercise 4 — Recreated containers.** Run `docker compose up -d --force-recreate web` in the lab and re-test `nslookup web` and `wget`. Why should a client use the service hostname and reconnect when an old socket closes instead of hardcoding an IP?

**Exercise 5 — Network segmentation.** With the `segmented-lab` config in Section 7, why can `toolbox` resolve both `web` and `cache`, while `web` has no direct connectivity to `cache` via a shared network?

**Exercise 6 — Data and DNS.** Write `lesson:network=ok` to Redis, run `down`, and then `up -d`. Explain why the data still exists when the network and containers were recreated. What happens if you intentionally run `down --volumes`?

**Exercise 7 — Connection refused errors.** `nslookup cache` succeeds, yet the client still gets connection refused. List at least three possible causes and the Compose commands needed to investigate.

## 12. Key Takeaways

- **The default network** is automatically created by Compose for services without `networks:` declared; it is typically a user-defined bridge network named `<project>_default`.
- **Service names** serve as logical addresses for communication within the same network: `db:5432`, `cache:6379`, `http://web:80`. Avoid hardcoding container IPs.
- **`localhost` inside a container refers only to that container**; `ports` publishes ports to the host and is **not required** for service-to-service communication.
- **DNS is scoped by network membership**. Two projects have separate default networks; when separating frontend and backend, explicitly configure which services join which networks.
- **DNS, TCP connectivity, and readiness are three separate concerns**. Healthchecks, retry/backoff, secrets, and named volumes remain essential for operating multi-container stacks reliably.
