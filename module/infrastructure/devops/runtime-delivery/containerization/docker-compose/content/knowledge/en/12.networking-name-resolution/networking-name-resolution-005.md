# Networking and Name Resolution

## Configuring Network Aliases and Understanding Name Resolution Scope

In Docker Compose, containers do not need to know each other's fixed IP addresses to communicate. When participating in the same Compose-managed Docker network, a service can be reached by its **service name**, such as **cache:6379**. If you want to give a service one or more additional DNS names meaningful to your application, you can declare **network aliases** under the service's network configuration.

Crucially, **network aliases are scoped per network**. An alias assigned on the **backend** network does not automatically become resolvable for a container attached only to the **ops** network. This rule helps design clear multi-service topologies without depending on container IPs, and lets you accurately diagnose errors such as **Name or service not known**, **Temporary failure in name resolution**, or **Connection refused**.

This lesson belongs to the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module covers declaring and operating reproducible multi-container development/integration testing stacks with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets, as well as troubleshooting. Here we focus on **defining aliases, DNS scope, and connectivity verification**, while also using volumes and healthchecks in a practical example.

### 1. Learning Objectives

You should be able to:

1. Distinguish **service name**, **network alias**, **container name**, **hostname**, and **IP address**.
2. Write the correct **services.<service>.networks.<network>.aliases** syntax in Compose.
3. Explain why an alias resolves only from containers sharing the appropriate network.
4. Set **different aliases for the same service on two networks** without renaming the service.
5. Verify DNS and TCP connectivity from **inside containers**, rather than inferring from the host machine.
6. Troubleshoot wrong aliases, services on disjoint networks, unready containers, or duplicate names.
7. Explain why network aliases are **not** authentication, authorization, or a guarantee of application readiness.

### 2. Name Resolution Model in Compose

With a typical configuration, Compose creates a default network for the project. Services on that network can call each other by service name. Example:

~~~yaml
services:
  api:
    image: example/api:dev
  cache:
    image: redis:7-alpine
~~~

When both are created in the same project and share the default network, the application inside the **api** container can call Redis at **cache:6379**. The name **cache** is provided by Docker's DNS mechanism on that network.

From a container's perspective:

- **cache** is the service name resolvable by containers on the same network.
- **6379** is the port Redis listens on **inside** the container.
- **localhost** points to **the calling container itself**, not to Redis in another container.
- **The container's IP** can change after container recreation; the service name is the more stable interface for connection configuration.

To provide an extra memorable name, such as **redis-main**, you can declare:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-main

networks:
  backend:
~~~

Then, from **api** on the **backend** network, both **cache:6379** and **redis-main:6379** resolve to the **cache** service. An alias **does not change the service key from cache to redis-main**; Compose commands still use the service name **cache**:

~~~bash
docker compose ps cache
docker compose logs cache
~~~

### 3. How Do Network Aliases Differ from Other Names?

| Concept | Where configured | Purpose | Scope |
|---|---|---|---|
| **Service name** | Key **services.cache** | Service identifier in Compose; standard DNS name on shared networks | Networks joined by both the service container and the client |
| **Network alias** | **services.cache.networks.backend.aliases** | Adds DNS names for a service on a specific network | **Only the network where the alias is declared** |
| **hostname** | **services.cache.hostname** | Sets the hostname visible from inside the container | Should not substitute for service discovery declarations for other services |
| **container_name** | **services.cache.container_name** | Forces the container name at the Docker Engine level | Unnecessary for service discovery; can cause collisions/limit scaling |
| **Container IP** | Auto-assigned by Docker on the network | Actual address of the network endpoint | Can change on recreation; should not be hardcoded |
| **Network name** | **networks.backend** | Defines the network and connectivity boundary between containers | Project Docker resource or external network |
| **Published port** | **services.api.ports** | Lets the host or outside reach a container port via the host | Does not create a service DNS name on the host machine |

**Service name is the best default choice** when services in the same project simply need normal communication. Aliases are useful when multiple clients call a unified logical name, a service must remain compatible with existing configs, or the same service needs distinct names on different networks.

You do not need to set **container_name** to use aliases. In Compose v2, Docker automatically generates container names based on project, service, and replica. Renaming containers is not the standard way to control DNS used by other services.

### 4. Correct Network Alias Syntax

Aliases are declared **per network beneath a service**, so you must use the mapping form of **networks**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - kv-backend
          - cache-primary
      ops:
        aliases:
          - kv-ops

networks:
  backend:
  ops:
~~~

Here the **cache** service joins two networks:

- On **backend**, the service gains the names **kv-backend** and **cache-primary**.
- On **ops**, the service gains the name **kv-ops**.
- The service name **cache** still works from containers sharing either **backend** or **ops** with `cache`.
- Alias **kv-backend** is not automatically advertised on **ops**; **kv-ops** is not automatically advertised on **backend**.

**There is no global alias across all networks from a single declaration.** If you want the same alias on multiple networks, you must declare it under each corresponding network. This also means managing aliases is part of topology management, not just swapping hostname strings.

When another service joins multiple networks, its config might look like:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - backend
      - public
~~~

Service **api** can communicate over **backend** and **public**, but aliases belonging only to **ops** still do not appear in `api`'s DNS. A container only sees network endpoints on networks it actually shares.

**Naming note:** prefer clear, lowercase aliases with hyphens where needed, avoiding collisions with other services on the same network. Do not rely on aliases containing unusual characters or patterns that applications/DNS clients might interpret differently.

### 5. Self-Contained Lab: One Redis, Two Aliases Across Two Networks

We build a stack with four services and three networks:

- **cache**: Redis, joining both **backend** and **ops**; aliased as **kv-backend** on `backend` and **kv-ops** on `ops`.
- **api**: Python HTTP API, joining only **backend**; uses **CACHE_HOST=kv-backend** to probe Redis.
- **monitor**: Python diagnostic container, joining only **ops**.
- **outsider**: Python container for testing DNS boundaries, joining only **isolated**.

~~~mermaid
flowchart LR
    Host["Host: curl 127.0.0.1:8080"] --> API
    subgraph Backend["Network backend"]
        API["Service api"] -->|"kv-backend:6379"| Redis1["Service cache (Redis)"]
    end
    subgraph Ops["Network ops"]
        Monitor["Service monitor"] -->|"kv-ops:6379"| Redis2["cache endpoint on ops"]
    end
    subgraph Isolated["Network isolated"]
        Outsider["Service outsider"]
    end
    Redis1 -.- Redis2
~~~

**Redis1 and Redis2 in the diagram are two network endpoints of the same `cache` service, not two separate Redis instances.** Service **outsider** shares no network with `cache`, so it has no service/alias DNS records from the `backend` and `ops` networks.

#### 5.1. Preparation

You need a running Docker Engine, Docker Compose v2, an editor, a terminal, Internet access to pull images initially, and host TCP port **8080** available.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory structure:

~~~text
network-alias-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    └── app.py
~~~

All following Compose commands run **from the `network-alias-lab` directory**, where **compose.yaml** resides.

#### 5.2. Write an API That Probes DNS and TCP to Redis

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "kv-backend")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def probe_cache():
    addresses = sorted(
        {
            entry[4][0]
            for entry in socket.getaddrinfo(
                CACHE_HOST, CACHE_PORT, type=socket.SOCK_STREAM
            )
        }
    )

    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis RESP: PING
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        pong = conn.recv(64).startswith(b"+PONG\r\n")

    return addresses, pong


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        try:
            addresses, pong = probe_cache()
            error = None
        except OSError as exc:
            self.log_error("Cache probe failed: %s", exc)
            addresses, pong, error = [], False, type(exc).__name__

        if self.path == "/health":
            payload = {"status": "ok" if pong else "unhealthy"}
        else:
            payload = {
                "cache_host": CACHE_HOST,
                "resolved_addresses": addresses,
                "redis_pong": pong,
                "error_type": error,
            }

        data = json.dumps(payload).encode("utf-8")
        self.send_response(200 if pong else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API performs two distinct checks:

1. **socket.getaddrinfo** resolves **CACHE_HOST** into one or more IP addresses; this is the **DNS** layer.
2. **socket.create_connection** and **PING** verify Redis is actually listening on TCP 6379 and responding; this is the **connectivity/service** layer.

Successful name resolution **does not guarantee** Redis is ready. When Redis is stopped, DNS may change or lose the endpoint; while Redis is starting up and not yet accepting commands, an IP may still exist while connections are refused.

In this lab, the code sends a raw RESP `PING` command to avoid installing a Redis client library. This is a protocol illustration, not a full Redis client library for production systems.

Contents of **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

The self-built Python image needs no packages beyond the standard library. Port **8000** is the container-internal port; publishing to the host is configured in Compose.

#### 5.3. Declare Networks and Aliases in `compose.yaml`

~~~yaml
name: network-alias-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      backend:
        aliases:
          - kv-backend
      ops:
        aliases:
          - kv-ops
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    environment:
      CACHE_HOST: kv-backend
      CACHE_PORT: "6379"
    networks:
      - backend
    ports:
      - "127.0.0.1:8080:8000"
    depends_on:
      cache:
        condition: service_healthy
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

  monitor:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - ops

  outsider:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - isolated

networks:
  backend:
  ops:
  isolated:

volumes:
  redis_data:
~~~

**Explanation of key structures:**

| Location in YAML | Meaning |
|---|---|
| **services.cache.networks.backend.aliases** | Assigns alias **kv-backend** to the Redis endpoint on the `backend` network |
| **services.cache.networks.ops.aliases** | Assigns alias **kv-ops** to the Redis endpoint on the `ops` network |
| **services.api.networks** | API joins only `backend`, so it sees the alias intended for `backend` |
| **services.monitor.networks** | Monitor joins only `ops`, so it sees the alias intended for `ops` |
| **services.outsider.networks** | Outsider sits alone on `isolated`, sharing no network with `cache` |
| **services.api.environment.CACHE_HOST** | API chooses the logical hostname **kv-backend**, not a container IP |
| **services.api.ports** | Host machine calls the API via **127.0.0.1:8080**, without making Redis public |
| **depends_on + service_healthy** | Compose waits for Redis to pass its healthcheck when initializing `api` |
| **redis_data:/data** | Redis data is separated from the container's writable layer via a named volume |

**Why not publish Redis?** Containers on `backend` or `ops` can reach Redis port **6379** without a `ports` entry. Publishing Redis to the host only opens an extra access path and is unnecessary for DNS or container-to-container connectivity. The lab Redis has no authentication enabled; do not expose this setup to untrusted traffic.

**Why three networks?** To establish verifiable boundaries. A container only on **isolated** does not suddenly see aliases from **backend** or **ops**. If every service were placed on a single network, the exercise would not clearly demonstrate per-network scoping.

**Why do `monitor` and `outsider` run sleep?** They are diagnostic containers kept alive long enough to run **docker compose exec**. The **time.sleep(3600)** pattern keeps the process running for about an hour; if it exits, restart the service to continue the lab. In real systems, sleep-only containers should not be used as a monitoring mechanism.

### 6. Start Up and Test the Success Case

Validate syntax and service names:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

The second command lists **cache**, **api**, **monitor**, and **outsider**. **config --quiet** validates syntax and effective configuration, but does not verify runtime DNS or TCP.

Start the stack:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api cache
~~~

Wait for **cache** and **api** to become **healthy**. Call the API from the **host machine**:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

If Windows PowerShell aliases **curl** to another command, use **curl.exe**. The **/** response has a structure similar to:

~~~json
{
  "cache_host": "kv-backend",
  "resolved_addresses": ["<internal IP assigned by Docker>"],
  "redis_pong": true,
  "error_type": null
}
~~~

The IP address is only an illustrative dynamic value; do not hardcode it into **compose.yaml**. The **/health** endpoint returns **{"status":"ok"}** when the API successfully connects to Redis using the alias.

**What has been proven?** The API resolved **kv-backend** because it shares the **backend** network with the Redis endpoint carrying that alias. The `PING` reply further proves Docker routed traffic to the actual Redis process on port 6379.

### 7. Verify Scope from Within the Containers

To avoid confusing host DNS with Docker DNS, run checks **inside the containers** using the included Python interpreter.

#### 7.1. From `api` on `backend`

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Both commands are expected to return an internal IP address. Service name **cache** and alias **kv-backend** both point to the `cache` endpoint on `backend`. When DNS returns multiple addresses, **gethostbyname** yields only a single IPv4 address; use **getaddrinfo** if you need to observe full resolution results.

Now try the name intended for the `ops` network:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-ops'))"
~~~

**Expected to fail** with a name resolution error because API only joins `backend`, not `ops` where **kv-ops** is declared. Just because Redis has two aliases does not mean `api` automatically sees both.

#### 7.2. From `monitor` on `ops`

~~~bash
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('kv-ops'))"
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Both commands above are expected to succeed. From `monitor`, try the `backend` name:

~~~bash
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('kv-backend'))"
~~~

**Expected to fail** because `monitor` does not join `backend`. Note: `monitor` can still call Redis via **cache** or **kv-ops**, because `monitor` **shares the `ops` network with Redis**. An alias is not a mechanism that blocks access to an already-reachable endpoint.

To test TCP from `monitor` without installing **redis-cli**:

~~~bash
docker compose exec monitor python -c "import socket; c=socket.create_connection(('kv-ops',6379),timeout=2); c.sendall(b'*1\r\n$4\r\nPING\r\n'); print(c.recv(64)); c.close()"
~~~

Expected output contains **b'+PONG\r\n'**. This proves both the DNS name and TCP port work from the `ops` network.

#### 7.3. From `outsider` on `isolated`

~~~bash
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('kv-backend'))"
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('kv-ops'))"
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

These commands are expected to fail in a standard lab environment, because **outsider** shares no network with Redis. If a hostname happens to match a name resolvable via another DNS source in a special environment, the result may be an address **that does not belong to the Compose endpoint**; therefore, do not judge network isolation from a single DNS answer alone. Cross-check network metadata and test TCP to the target endpoint.

**Do not run these checks from the host machine** and conclude Docker aliases are broken. The host OS generally does not use internal DNS of user-defined Docker networks. To reach an application from the host, publish the appropriate port, such as **127.0.0.1:8080** for the API in the lab.

### 8. Inspect Docker Networks and Membership

After **up**, list the networks:

~~~bash
docker network ls
~~~

With project name **network-alias-lab**, resource names normally look like:

~~~text
network-alias-lab_backend
network-alias-lab_ops
network-alias-lab_isolated
~~~

Inspect details:

~~~bash
docker network inspect network-alias-lab_backend
docker network inspect network-alias-lab_ops
docker network inspect network-alias-lab_isolated
~~~

Expected per topology:

| Network | Participating services | Notable aliases |
|---|---|---|
| **backend** | **api**, **cache** | `cache` has **kv-backend** |
| **ops** | **monitor**, **cache** | `cache` has **kv-ops** |
| **isolated** | **outsider** | Contains no `cache` endpoint |

If you override the project name with **docker compose -p other-name ...** or related environment variables, created network names may differ. In that case, obtain actual names from **docker network ls**. If using an **external** network, resource names may also be defined by an administrator rather than created by Compose.

You can inspect resolver settings from inside a container:

~~~bash
docker compose exec api python -c "print(open('/etc/resolv.conf').read())"
~~~

On common user-defined bridge networks, Docker typically uses an embedded DNS server at an address like **127.0.0.11** inside the container's network namespace. This is an implementation detail for reference, **not the address of the cache service**, and should not be hardcoded as an application server. The durable approach is using the service name or alias.

### 9. Network Alias Is Not Network Connectivity: Three Layers to Distinguish

Communication failures between containers can occur at three layers:

| Layer | Question | Failure example | Check step |
|---|---|---|---|
| **Network membership** | Do the two containers share a network? | API on `backend`, cache only on `ops` | **docker network inspect** and **networks** config |
| **DNS name resolution** | Is the target name registered on a network the client sees? | API calls **kv-ops** even though the alias is only on `ops` | **socket.getaddrinfo**, **gethostbyname** from the container |
| **TCP and readiness** | Is a process listening on the right port, without error and ready? | **kv-backend** resolves, but Redis is stopped or unhealthy | **socket.create_connection**, Redis **PING**, **ps/logs/healthcheck** |

**Adding an alias does not connect two networks together.** If the API is only on `backend` and the database is only on `ops`, configuring an alias with the same name in two places creates no network route. You must design the topology so the endpoints share **at least one common network**, or use an authorized gateway/proxy across the boundary.

**Resolving a name does not mean access is controlled.** Any container attached to the network where `cache` is present can try calling the service via **cache** or its endpoint IP, regardless of whether it knows a particular alias. To protect databases, use properly designed network segmentation, limit published ports, enforce authentication, authorization, TLS where appropriate, and secrets management; never treat aliases as passwords or ACLs.

**Adding `ports` does not fix DNS.** Publishing **6379:6379** exposes the Redis port via the host, but does not make an unattached container resolve **kv-backend**. It can also widen the attack surface. In the lab, Redis intentionally publishes no ports.

### 10. Replacing Containers: Why Not Save the Old IP?

Containers can be recreated when you change images, environment variables, networks, or run a force-recreate command. Service/alias DNS lets clients locate the new endpoint without editing IP configurations.

Record the IP seen by `api`:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
~~~

Recreate Redis in the lab:

~~~bash
docker compose up -d --force-recreate cache
docker compose ps
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
curl http://127.0.0.1:8080/
~~~

During container replacement, the API may briefly return HTTP 503 because `cache` is not ready yet; wait for Redis to become healthy and retry. **The IP after recreation may change, though it is not guaranteed to change** because Docker can reassign the previous address. The reliable value is the hostname **kv-backend**, not a memorized IP.

**Old TCP connections do not survive Redis replacement.** Applications must open new connections and implement sensible timeout/retry/backoff policies. The lab's API code opens a new connection per request, making recovery after Redis readiness observable.

Redis has a named volume with AOF enabled, yet **recreation is not a backup**. With real data, always test backup/restore and image version compatibility before replacing databases.

### 11. If an Alias Changes, Which Clients Must Be Updated?

Suppose you change the `backend` alias from:

~~~yaml
services:
  cache:
    networks:
      backend:
        aliases:
          - kv-backend
~~~

to **kv-primary**:

~~~yaml
services:
  cache:
    networks:
      backend:
        aliases:
          - kv-primary
~~~

In the API configuration, the value:

~~~yaml
environment:
  CACHE_HOST: kv-backend
~~~

must be updated to:

~~~yaml
environment:
  CACHE_HOST: kv-primary
~~~

After validating YAML and applying Compose:

~~~bash
docker compose config --quiet
docker compose up -d
curl http://127.0.0.1:8080/
~~~

If you keep **CACHE_HOST=kv-backend** after removing the old alias, the API will fail to resolve that name and return 503. For a smoother transition, you can **temporarily declare both the old and new aliases** on `backend` while migrating clients:

~~~yaml
networks:
  backend:
    aliases:
      - kv-backend
      - kv-primary
~~~

Only remove the old alias after confirming every client has switched to **kv-primary**. This allows phased logical renaming, though it does not prevent runtime errors if Redis itself is not ready.

**Remember to check scope:** changing an alias on **backend** does not require changing **kv-ops** on the `ops` network if `monitor` still uses that name.

### 12. Duplicate Aliases and Unpredictable Routing Risks

A network alias **is not exclusive**. Docker permits an alias to be shared by multiple endpoints on the same network; when multiple containers/services register the same name, a client container may receive one or more addresses with **no clear guarantee of which endpoint receives a request**.

Example risky configuration:

~~~yaml
services:
  cache_a:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - shared-cache

  cache_b:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - shared-cache

networks:
  backend:
~~~

If the application expects Redis A with specific data, calling **shared-cache:6379** might send the request to Redis B. **Do not use duplicate aliases as a safe failover mechanism or an order-guaranteed load balancer.** When actual load balancing is the goal, choose technology/architecture matching the protocol, state, and health requirements.

When sharing an **external** network across multiple projects, alias or service name collisions become even more likely. Another project might register the same name on that network. Establish naming/namespace conventions, control who can join the network, and audit active endpoints.

For a service scaled to multiple replicas, service resolution may return multiple endpoints depending on network/driver and version. Clients must never assume DNS always returns a single fixed IP. Load balancing, session affinity, and fault tolerance must be designed at the application/proxy level.

### 13. Using External Networks When Connecting Projects

By default, Compose creates separate networks per project; two different projects **do not automatically** share a network just because both name a service **cache**. When genuinely needed, you can attach services from two projects to an existing Docker network.

Example external network structure:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - shared_backend

networks:
  shared_backend:
    external: true
    name: team-shared-backend
~~~

This snippet is only a syntax illustration and **is not runnable if the image or network does not exist**. The network named **team-shared-backend** must be created and managed beforehand via a separate process; Compose **does not automatically create** a network marked **external: true**.

When two projects join the same external network, they can see endpoint names registered on that network. This is a decision to **expand the DNS and connectivity domain**, not merely reusing a string. Evaluate alias conflicts, trust boundaries, application authentication, access permissions, and network lifecycle.

In the main lab, keep Compose-created networks to avoid accidentally connecting to another environment.

### 14. Distinguishing Network Aliases from Easily Confused Settings

| Setting | What it actually does | Does it replace network aliases? |
|---|---|---|
| **networks.<name>.aliases** under service | Registers extra names for the endpoint on that network | This is the exact mechanism for aliases |
| **hostname** | Sets the hostname inside the container | Should not substitute for aliases in service discovery |
| **container_name** | Sets a specific container name at the Engine level | Unnecessary and less flexible than service name/alias |
| **extra_hosts** | Adds static hostname → IP mappings in the target container | Does not auto-update when the target container IP changes |
| **ports** | Publishes a container port via the host | Does not create a DNS alias for other containers |
| **expose** | Documents container ports expected to be used, without publishing to host | Does not create aliases; same-network communication does not require `expose` |
| **links** | Legacy linking mechanism, sometimes providing aliases/compatibility | Generally unnecessary in modern Compose; prefer networks and service names |
| **depends_on** | Defines startup order/dependencies based on applicable conditions | Does not create network aliases or guarantee persistent connectivity |
| **healthcheck** | Evaluates container health using a probe command | Does not change DNS names; helps determine runtime readiness |

A common mistake is setting **hostname: kv-backend** on `cache` and expecting every service to resolve **kv-backend** automatically. The right way to provide extra discovery names is declaring **aliases** under the appropriate network. Similarly, putting **kv-backend** into **extra_hosts** with an observed IP might work temporarily but breaks when the Redis endpoint is recreated and its IP changes.

### 15. Layered Troubleshooting: Symptoms and Causes

| Symptom | Possible cause | Check steps |
|---|---|---|
| **Name or service not known: kv-backend** | Wrong alias or client does not join `backend` network | Compare **services.cache.networks.backend.aliases** and **services.api.networks**; run **docker network inspect** |
| **kv-ops** works from `monitor` but not from `api` | Alias is registered only on `ops`; `api` only joins `backend` | Expected scoped behavior; use **kv-backend** or add membership intentionally |
| **cache** resolves but **kv-backend** does not | `cache` and client share a network, but alias is on another network or misspelled | Check network-specific `aliases` config and actual attached networks |
| DNS resolves but **Connection refused** | Redis is not listening, wrong port, or process unready | **docker compose ps**, **logs cache**, healthcheck, TCP/PING check |
| API returns 503 right after recreating Redis | Dependency temporarily unready or old TCP connection dropped | Wait for `cache` healthy, verify retry/timeout and API endpoint |
| **localhost:6379** from `api` fails to reach `cache` | `localhost` is the `api` container itself | Use **cache:6379** or **kv-backend:6379** |
| Host cannot resolve **kv-backend** | Docker DNS for container networks is not the host OS's default DNS | Test via **docker compose exec** inside a client container |
| `cache` IP changed after **up --force-recreate** | Docker endpoint was recreated with a dynamic IP | Never hardcode IPs; use service name/alias and reconnect |
| Works intermittently when calling an alias | Multiple endpoints share the alias, or multiple replicas/unhealthy instances | Inspect network, avoid duplicate names, check load-balancing/health |
| Renamed alias yet API still uses old name | Environment or container config was not updated | Check **docker compose config**, recreate API container with **up** |
| **undefined network backend** | Service references an undeclared network or has a typo | Declare top-level **networks.backend**, verify YAML |
| Added alias yet still cannot reach Redis from a separate network | Aliases do not bridge networks | Design proper network membership/routing and check security |

**Recommended diagnostic workflow**:

1. Validate the file with **docker compose config --quiet** and inspect the placement of **networks/aliases** fields.
2. Run **docker compose ps** to confirm containers are running.
3. Run **docker network inspect** to verify client and server share a common network.
4. From **the client container itself**, test DNS with **socket.getaddrinfo**.
5. Once DNS succeeds, test TCP/Redis **PING**.
6. Finally, check **healthcheck**, **docker compose logs**, environment variables, application endpoints, and reconnect policies.

Following this order avoids confusing DNS errors with port errors, application errors, or readiness issues.

### 16. Security and Production Operations

Network aliases are a **naming and endpoint-lookup** mechanism, not access control. Key principles when scaling a stack:

- **Limit network membership:** services should join only the networks they need. A container on multiple networks can bridge zones if its application/proxy allows forwarding.
- **Avoid unnecessary port publishing:** internal Redis/databases do not normally need **ports**. If a port must be opened, restrict bind address, firewall, and access permissions.
- **Never treat aliases as secrets:** services need authentication, TLS, or proper secret management; an obscure name does not protect an endpoint.
- **Naming conventions:** aliases should describe roles (**cache-primary**, **kv-backend**) rather than personal names or IP addresses; avoid duplicates on the same network.
- **Readiness and resilience:** DNS can work while the app is still unhealthy; use appropriate healthchecks, timeouts, backoff, and retries.
- **Reproducibility:** keep topology and aliases in **compose.yaml**; manage external networks, image versions, and volume data independently.
- **Observability:** on failures, capture service name, alias, network, container state, and relevant logs. Never write secrets or sensitive data to diagnostic logs.

### 17. Hands-On Exercises and Guided Answers

**Exercise 1 — Predict DNS scope.** With the lab running, predict the outcomes:

| Where command runs | Hostname | Expected | Reason |
|---|---|---|---|
| **api** | **kv-backend** | Resolves | Shares `backend` with `cache` |
| **api** | **cache** | Resolves | Service name available on shared `backend` |
| **api** | **kv-ops** | Does not resolve via `backend` Docker DNS | Alias is declared only on `ops` |
| **monitor** | **kv-ops** | Resolves | Shares `ops` with `cache` |
| **monitor** | **cache** | Resolves | Service name available on shared `ops` |
| **monitor** | **kv-backend** | Does not resolve via `ops` Docker DNS | Alias is declared only on `backend` |
| **outsider** | **cache** | Does not resolve via `cache`'s network DNS | `isolated` shares no network with `cache` |

Run the **docker compose exec** commands in Section 7 to verify. If your machine has custom DNS answering an unexpected name, cross-check **docker network inspect** and the returned IP before concluding.

**Exercise 2 — Fix a configuration error.** A teammate writes:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    aliases:
      - kv-backend
    networks:
      - backend

networks:
  backend:
~~~

Find the mistake and fix it. Answer: **aliases** cannot be placed directly under the service. You must use the mapping form:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - kv-backend

networks:
  backend:
~~~

**Exercise 3 — Add an alias for a specific purpose.** `monitor` needs to reach the same Redis via **cache-metrics** instead of **kv-ops**. Add **cache-metrics** under **services.cache.networks.ops.aliases** without changing **backend**. Predict whether `api` can resolve **cache-metrics**, and explain.

**Exercise 4 — Observe during recreation.** Record the IP of **kv-backend**, run **docker compose up -d --force-recreate cache**, wait for the healthcheck to pass, and re-check. Why might the IP stay the same or change while the API's connection hostname needs no update?

**Exercise 5 — Distinguish DNS from readiness.** When `api` resolves **kv-backend** yet fails to PING Redis, the cause is no longer a missing DNS record. Describe how to check **ps**, **logs cache**, healthcheck, TCP port, and Redis readiness timing.

**Exercise 6 — Duplicate aliases.** Two independent Redis services both register the alias **shared-cache** on one network. Should you rely on that name to guarantee which Redis receives requests? Explain why and propose two distinct aliases.

**Exercise 7 — External network design.** Two Compose projects must communicate via an existing network. State the condition for a service DNS name in Project A to be usable by Project B, and list two risks when a network is shared too broadly.

### 18. Self-Assessment Checklist

- [ ] I can explain how a service name and a network alias differ.
- [ ] I know how to declare **aliases** under the right **services.<service>.networks.<network>**.
- [ ] I can predict which networks an alias is valid on and which ones it is not.
- [ ] I understand that containers with no shared network cannot automatically resolve each other's internal names.
- [ ] I can test DNS using Python from a client container rather than only from the host.
- [ ] I distinguish successful DNS from successful TCP connectivity and readiness.
- [ ] I can run the lab and explain why `api` sees **kv-backend** while `monitor` sees **kv-ops**.
- [ ] I know how to use **docker compose ps**, **logs**, and **docker network inspect** to diagnose issues.
- [ ] I know container IPs can change; I avoid hardcoding IPs in connection configs.
- [ ] I do not treat aliases as authentication or security controls.
- [ ] I understand the risks of duplicate aliases and shared external networks.
- [ ] I know how to stop the lab without unintentionally deleting volumes containing data.

At the end of the lab, if containers are no longer needed:

~~~bash
docker compose down
~~~

This stops and removes containers and Compose-created networks for the project; **the named volume `redis_data`** is preserved by default. Do not run **docker compose down -v** just to finish a DNS test, because that option can delete volume data. To resume the lab from its prior state, start it again with **docker compose up -d --build**.

**Expected outcome:** Learners can configure clear network aliases, know precisely why a name is valid on one network and absent on another, and verify it via DNS, network membership, TCP connectivity, and healthchecks. This forms the foundation for building reproducible multi-container Compose stacks that handle dependencies properly and diagnose connectivity issues without relying on container IPs.
