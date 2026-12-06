# Using Internal Networks and Verifying Actual Connectivity Scope

## Lesson Objectives

In the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a development or integration testing stack may include an API, frontend, Redis, databases, and workers. Services do not necessarily need direct communication with one another or Internet access. Putting every service on the same default network often grants overly broad DNS resolution and internal connectivity compared to actual needs.

Docker Compose lets you declare multiple networks and attach each service only where needed. With **`internal: true`**, Compose instructs Docker to create a network that **isolates external connectivity**. However, this property does not by itself turn a stack into a complete security system, nor does it guarantee that a service attached to another network lacks an outbound path.

After this lesson, you will be able to:

- Distinguish the default network, custom networks, and **internal networks** in Compose.
- Explain **DNS resolution by service name** and TCP connectivity scoped to **shared networks**.
- Design a `frontend` / `backend` topology where Redis sits only on `backend` and the API bridges both networks.
- Observe precisely who can resolve `api` and `cache`, who can reach Redis, and the conditions under which a container has outbound access.
- Distinguish `ports`, `expose`, `networks`, `internal`, `aliases`, and `depends_on`.
- Verify the model, network membership, DNS, and TCP using `docker compose` commands and Python tools built into the image.
- Identify security limitations, common misconfigurations, and how to clean up resources without deleting data.

**Key idea:** `internal: true` is a property of **a single network**, not a "block all access" setting on a service. Actual connectivity depends on **all networks a service joins**, port publishing, application config, and the Docker Engine environment.

## 1. From a Default Network to Segmented Networks

When `networks` is omitted, Compose normally creates a bridge-type network for the project, such as `shop_default`:

~~~yaml
services:
  api:
    image: nginx:alpine

  cache:
    image: redis:7-alpine
~~~

Both `api` and `cache` attach to the default network. From `api`, hostname `cache` resolves via Docker DNS to the Redis container's address. There is no need to compute IPs manually or use `links`.

However, sharing one network makes **both members of the same communication domain**. When designing an application with a public-facing tier and internal storage, we usually want segmentation:

~~~mermaid
flowchart LR
    U["Host / user"] -->|"127.0.0.1:18097"| A["api<br/>frontend + backend"]
    F["frontend_probe<br/>frontend only"] --- FN["frontend<br/>standard bridge"]
    A --- FN
    A --- BN["backend<br/>internal: true"]
    B["backend_probe<br/>backend only"] --- BN
    R["cache / Redis<br/>backend only"] --- BN
~~~

In this model:

- `api` is a **multi-homed service**: it accepts HTTP over `frontend` and connects to Redis over `backend`.
- `cache` joins only the `backend` network with `internal: true`; no Redis port is published to the host.
- `frontend_probe` is only on `frontend`, so it is not a member of `backend`.
- `backend_probe` is only on `backend`; it can probe Redis but has no external connectivity over standard bridge networking.
- Both probes exist solely for verification; they do not represent end users and have no Docker privileges on the host.

## 2. What Does `internal: true` Actually Mean?

Syntax:

~~~yaml
networks:
  backend:
    internal: true
~~~

Per the Compose Specification, `internal` specifies creating an **externally isolated** network. On Docker Engine-managed bridge networks, containers attached **only** to an internal network can communicate with each other within that network, without normal routing/NAT connectivity to external networks.

Key distinctions:

| Situation | Network expectation |
| --- | --- |
| `cache` and `worker` both join internal `backend` | Can resolve service names and open TCP connections to listening ports |
| `frontend_probe` joins only `frontend`; `cache` joins only `backend` | No direct shared network; DNS name `cache` is out of `frontend_probe`'s scope |
| `backend_probe` joins only internal `backend` | No outbound path over standard bridge networking |
| `api` joins both `frontend` and `backend` | Can communicate on both networks; **can still have egress via `frontend`** |
| Host with Docker Engine control | Can still run `docker compose exec`, `inspect`, and alter networks or container configs |
| API app queries Redis and returns results to HTTP clients | Clients can still access Redis info **indirectly via the API** if source code permits |

Therefore, an internal network **reduces unnecessary network paths**, without replacing authentication, authorization, organizational firewall policies, secrets protection, Docker privilege limits, or business-logic checks.

### An Internal Network Does Not Mean "Nobody Can Read the Data"

If Redis holds passwords or sensitive data, do not rely solely on `internal: true` for protection. Any container attached to that same network (with suitable tools and access) can still attempt to reach Redis. Anyone with Docker administrative privileges can also run diagnostic containers, exec commands, or modify network attachments.

**Practical rule:** segment networks by connectivity needs, avoid publishing backend ports unless required, and enforce authentication and secrets management for services holding sensitive data.

## 3. Service Discovery and DNS Are Scoped to Each Network

On user-defined Docker networks (such as Compose networks), Docker provides internal DNS. Containers attached to the same network can resolve one another by **service name** or **network alias**.

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - frontend
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
~~~

For this configuration:

- From `api`, hostname `cache` resolves because both attach to `backend`.
- From a service attached only to `frontend`, hostname `cache` normally **does not resolve** through that network's Docker DNS.
- From `cache`, hostname `api` resolves over the `backend` network.
- The Redis port for **inter-container** connections is `6379`; `ports: "6379:6379"` is not required.

**Service names are more stable connection identifiers than IPs**: when Compose recreates containers, IP addresses may change, while services remain discoverable by name on shared networks. Application code should handle reconnecting or re-querying DNS when old connections drop.

### DNS Resolution Differs from Successful Connectivity

A check like:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

shows only that DNS returned an address. It **does not** prove Redis is listening, TCP reaches the port, authentication succeeds, or the app knows how to speak Redis.

A TCP check:

~~~bash
docker compose exec api python -c "import socket; s=socket.create_connection(('cache',6379),3); print('tcp-ok',s.getpeername()); s.close()"
~~~

shows that `api` can open a connection to `cache` on that port. Whether Redis actually responds to commands must be tested separately, e.g., with `redis-cli PING`.

### Network Aliases Are Scoped per Network

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-internal

networks:
  backend:
    internal: true
~~~

Containers on `backend` can use either `cache` or `redis-internal`. Aliases take effect only on the declared network. The same alias can be attached to multiple containers/services on the same network, in which case **there is no guarantee** which specific container it resolves to. Avoid duplicate aliases for services with distinct roles.

`hostname:` adjusts the container's internal hostname, `container_name:` sets the container name at the Docker Engine level, and `aliases:` adds names **per network**; do not treat these as three interchangeable ways to name services. In particular, static `container_name` hinders scaling a service.

## 4. Separating Three Questions: Network, Port, and Application

Consider this snippet:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks: [frontend, backend]
    ports:
      - "127.0.0.1:18097:8000"

  cache:
    image: redis:7-alpine
    networks: [backend]
    expose:
      - "6379"

networks:
  frontend: {}
  backend:
    internal: true
~~~

| Component | What Compose/Docker does | What **does not happen automatically** |
| --- | --- | --- |
| `networks: [backend]` | Attaches the container to `backend` | App does not automatically connect to other services |
| `internal: true` | Requests an externally isolated network | Does not restrict access from containers **on the same `backend` network** |
| `expose: ["6379"]` | Documents internal port used by the service | Does not publish to host; not a firewall between same-network containers |
| `ports: ["127.0.0.1:18097:8000"]` | Publishes host loopback port 18097 to container port 8000 | Does not make the Python process automatically listen on port 8000 |
| `depends_on:` | Coordinates lifecycle startup order; can wait for healthchecks | Does not guarantee resilient connections or enable retries in the app |
| `healthcheck:` | Runs the declared check command | Does not validate full business logic or authorization |

For backends, you typically **need neither `ports` nor `expose`** for two containers on the same network to communicate. A service must actively listen on its port; DNS and networks are necessary conditions, not sufficient ones.

The host IP `127.0.0.1` in `ports` only restricts where the published port binds as supported by Docker/host. It does not mean the app runs on `127.0.0.1` **inside the container**. In the lab, Python listens on `0.0.0.0:8000` to accept connections from the Docker network.

## 5. Hands-On Lab: Frontend/Backend Segmentation and Real Verification

This lab uses four services:

1. `api`: Python HTTP server with code that sends Redis `PING`, connected to both `frontend` and `backend`.
2. `cache`: Redis with AOF and a named volume, attached **only** to internal `backend`.
3. `frontend_probe`: Python attached only to `frontend` to test DNS/HTTP; cannot reach Redis by backend service name without a shared network.
4. `backend_probe`: Python attached only to `backend` to test Redis DNS/TCP and outbound Internet connectivity.

This is a **lab environment**, not a production config. Redis has no password configured to keep network-scope demonstration simple; real systems require authentication, secrets management, access policies, and monitoring.

**Prerequisites:** Docker Engine/Desktop running, `docker compose version` available, connectivity to pull images initially, and host TCP port 18097 free. Create a dedicated lab directory without valuable data.

### Step 1: Create the `compose.yaml` File

~~~yaml
name: internal-net-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                try:
                    with socket.create_connection(("cache", 6379), timeout=3) as conn:
                        conn.sendall(b"PING\r\n")
                        answer = conn.recv(64).decode("utf-8").strip()
                    body = ("api=ok\nredis=" + answer + "\n").encode("utf-8")
                    code = 200
                except OSError as exc:
                    body = ("cache-error: " + type(exc).__name__ + "\n").encode("utf-8")
                    code = 503
                self.send_response(code)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18097:8000"
    networks:
      - frontend
      - backend
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 4s
      retries: 3

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  frontend_probe:
    image: python:3.12-alpine
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - frontend

  backend_probe:
    image: python:3.12-alpine
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  redis_data:
~~~

In this file, because every service attaches to networks **explicitly**, none of them is auto-attached to the project's `default` network. Compose creates two project-prefixed networks, e.g., `internal-net-lab_frontend` and `internal-net-lab_backend`.

**Why does `api` join two networks?** `api` is allowed to receive HTTP requests from `frontend` and query Redis on `backend`. The network model does not stop `api` from bridging **at the application layer**; whether `api` leaks sensitive data depends on source code, authentication, and authorization.

### Step 2: Validate Configuration Before Running

~~~bash
docker compose config --quiet
docker compose config
docker compose config --services
~~~

In `config` output, confirm:

- `backend.internal: true`.
- `frontend.internal` is not enabled and uses driver `bridge`.
- `api` is on both networks; `cache` is only on `backend`.
- `frontend_probe` is only on `frontend`; `backend_probe` is only on `backend`.
- Redis has **no `ports:`** published to the host.
- API publishes `127.0.0.1:18097` to container port 8000.

`docker compose config` validates the **configuration model**, without proving Docker Engine created networks successfully or that HTTP/TCP actually works.

### Step 3: Start Services and Confirm They Run

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=25 api
docker compose exec cache redis-cli PING
~~~

Redis should reply `PONG`. Redis's healthcheck must pass before Compose starts `api` per `depends_on.condition: service_healthy`. `api` also has its own healthcheck hitting the HTTP endpoint where Python issues Redis `PING`.

On the host running Docker, test:

~~~bash
curl http://127.0.0.1:18097/
~~~

Expected output:

~~~text
api=ok
redis=+PONG
~~~

The line `redis=+PONG` is the inline-protocol Redis reply returned by **the Python API code**, not Compose connecting to Redis itself.

If `curl` is missing in your shell, open `http://127.0.0.1:18097/` in a browser. With a remote Docker Engine, `127.0.0.1` on the user's machine is not necessarily the remote Docker host; verify the appropriate address and publish policy in that case.

### Step 4: Verify DNS and HTTP from `frontend`

~~~bash
docker compose exec frontend_probe python -c "import socket; print('api=', socket.gethostbyname('api'))"
docker compose exec frontend_probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/',timeout=5).read().decode())"
~~~

Both commands should succeed: `frontend_probe` and `api` **share the `frontend` network**. HTTP `api:8000` uses the **container port**, not host port 18097.

Try resolving Redis from `frontend`:

~~~bash
docker compose exec frontend_probe python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

**This command is intentionally expected to fail**, typically with `socket.gaierror`, because `cache` is registered only on `backend` and shares no network with `frontend_probe`. Such a failed test is the expected observation—**not a reason to add `cache` to `frontend` for convenience**.

Note: DNS can be influenced if you manually configure `extra_hosts`, aliases, or external DNS. This lab contains no such overrides.

### Step 5: Verify Redis Connectivity from `backend`

~~~bash
docker compose exec backend_probe python -c "import socket; print('cache=', socket.gethostbyname('cache'))"
docker compose exec backend_probe python -c "import socket; s=socket.create_connection(('cache',6379),3); print('tcp-ok',s.getpeername()); s.close()"
docker compose exec backend_probe python -c "import socket; print('api=', socket.gethostbyname('api'))"
~~~

Because `backend_probe`, `cache`, and `api` all join `backend`, service resolution and Redis TCP 6379 connectivity should succeed. A TCP check sends no Redis commands; use `docker compose exec cache redis-cli PING` when verifying the Redis application itself.

This proves that `internal: true` **does not block internal communication within that same network**.

### Step 6: Inspect Internal Flag and Network Members

~~~bash
docker network ls --filter "label=com.docker.compose.project=internal-net-lab"
docker network inspect internal-net-lab_backend --format '{{.Internal}}'
docker network inspect internal-net-lab_backend --format '{{range .Containers}}{{println .Name}}{{end}}'
docker network inspect internal-net-lab_frontend --format '{{range .Containers}}{{println .Name}}{{end}}'
~~~

Expected:

- `.Internal` on `internal-net-lab_backend` returns `true`.
- `backend` lists `api`, `cache`, `backend_probe` (actual container names carry project prefix and replica suffix).
- `frontend` lists `api`, `frontend_probe`.
- `cache` does not appear as a member of `frontend`.

`docker network inspect` provides evidence of **network membership and attributes**. The DNS/TCP queries in the two prior steps provide evidence of **actual connectivity behavior**. Always combine both rather than guessing from a line of YAML.

### Step 7: Test Egress When Attached Only to an Internal Network

To test connectivity to a public IP address (without relying on DNS name resolution), run **the exact same test** from both probes:

~~~bash
docker compose exec frontend_probe python -c "import socket; s=socket.create_connection(('1.1.1.1',443),4); print('frontend-egress-ok'); s.close()"
docker compose exec backend_probe python -c "import socket; s=socket.create_connection(('1.1.1.1',443),4); print('backend-egress-ok'); s.close()"
~~~

In a standard Docker bridge environment where the host has outbound connectivity:

- `frontend_probe` on the non-internal bridge network **can** establish TCP to the Internet.
- `backend_probe` on only the internal network normally **has no outbound egress path**, so the second command reports network unreachable or times out.

**Interpret cautiously:** if **both** commands fail, the host, VPN, proxy, firewall, NAT, or CI environment may be blocking Internet access. That is **not independent proof** that `internal: true` is working. Conversely, results on Docker Desktop, remote Engines, or other network drivers may differ; verify against `docker network inspect` and actual network policies.

Do not rely on testing a single public IP to claim security. When strict egress policies are required, combine network/firewall rules, container permissions, service authentication, and testing in the actual target deployment environment.

### Step 8: Demonstrate Limits of a Multi-Network Service

`api` sits on both `frontend` and `backend`. From `api`, test the Redis hostname:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

`cache` must resolve because `api` belongs to `backend`. If `api` has outbound egress through `frontend`, having `backend` marked internal **does not lock down all egress from `api`**. Access policies must evaluate all network attachments of a service, not just one network.

At the application layer, HTTP clients can indirectly receive Redis output via `api` even though those clients are not on `backend`. In the lab, `api` intentionally returns `redis=+PONG` to illustrate this. In production, APIs must restrict endpoints and returned data using authentication/authorization controls.

### Step 9: Try a Wrong Edit to Observe the Consequence

**This is an optional test; back up your original Compose file before editing.**

Try removing `backend` from `api.networks`:

~~~yaml
# Only the api.networks section after the test edit:
networks:
  - frontend
~~~

Run:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

The YAML remains **valid**, yet `api` no longer shares a network with Redis. When calling `http://127.0.0.1:18097/`, the Python code catches the DNS/TCP failure and returns `503 cache-error: gaierror`; the `api` healthcheck may also flip to `unhealthy`.

**Conclusion:** lacking a shared network is a topology error; Compose cannot magically "fix" API logic. Restore `backend` on `api`, run `docker compose up -d` to apply, and verify the endpoint again.

### Step 10: Verify Data Persistence and Clean Up the Lab

Write a Redis key:

~~~bash
docker compose exec cache redis-cli SET network_lesson "stored-in-volume"
docker compose exec cache redis-cli GET network_lesson
~~~

Preserve data while removing containers/networks:

~~~bash
docker compose down
~~~

After `down`, the named volume `redis_data` persists by default. Bringing the stack back up with `docker compose up -d`, `GET network_lesson` should still return `"stored-in-volume"` thanks to Redis AOF and the reused volume.

Only when sure the lab data can be discarded, run:

~~~bash
docker compose down -v
~~~

The `-v` flag **deletes named volumes along with their data** and is not required to clean up networks. Never run `-v` on databases that must be preserved.

## 6. Common Misconceptions

### Misconception 1: "An internal network blocks all services from talking to each other"

False. An internal network primarily restricts connectivity **outside the network**; containers **on the same internal network** can still communicate over ports their applications actually listen on.

### Misconception 2: "If the API is on internal `backend`, it definitely has no Internet access"

False if the API simultaneously joins a non-internal `frontend` network. Multi-homed services can have outbound paths through other networks. Inspect **all** entries in `services.api.networks`.

### Misconception 3: "Adding `expose: [6379]` acts as a firewall"

False. `expose` creates no security boundary between containers on the same network; Docker network attachments, firewalls, and the applications themselves are what actually govern connectivity.

### Misconception 4: "Without `ports`, other containers cannot call Redis either"

False. `ports` handles **publishing to the host**, which is not needed for communication between containers on the same Docker network. Clients should use `cache:6379` with the service name and **container port**.

### Misconception 5: "DNS resolving `cache` means Redis is usable"

Insufficient. You must verify TCP, Redis `PING`, authentication, and application logic. Healthchecks measure only what was declared, not full business functionality.

### Misconception 6: "`localhost` inside `api` means Redis"

False. `localhost` or `127.0.0.1` inside the `api` container points to **the `api` container itself**, not to the Redis service. Use `cache:6379` for the Redis service on the shared network.

### Misconception 7: "Two Compose projects with a service named `cache` always see each other"

False. Service discovery depends on **shared networks**, not matching service names alone. With separate default project networks, two projects are normally isolated. If both connect to the same external network, services can see each other; duplicate aliases on a shared network can make resolution unpredictable.

### Misconception 8: "Because `cache` isn't in `frontend` DNS, secrets are automatically safe"

Insufficient. DNS is only one piece of connectivity. Containers with Docker access, APIs permitting indirect reads, shared mounts, host/other network configs, or application vulnerabilities can all alter access boundaries. Protecting secrets requires dedicated measures.

## 7. Diagnostic Table When Actual Networking Differs from Expectations

| Symptom | Possible cause | Check / Fix |
| --- | --- | --- |
| `socket.gaierror` for `cache` | Calling container does not share a network with `cache` | `docker compose config`, `docker network inspect`, check `networks:` |
| DNS succeeds yet TCP `cache:6379` fails | Redis not listening, unhealthy, wrong port, or network restriction | `docker compose ps`, `logs cache`, `redis-cli PING` |
| Host cannot call `api` | Wrong port mapping, wrong bind address, app not listening, or port occupied | Check `ports`, `ps`, `logs api`, test internally first then from host |
| `api` returns 503 after network edit | `api` no longer on `backend` so it cannot reach Redis | Restore `api.networks: [frontend, backend]` |
| Backend-only still resolves an "external" service hostname | Actual config has a shared network, alias, `extra_hosts`, or other DNS | Inspect `config`, `network inspect`, `/etc/hosts`, and resolver |
| Backend-only has no Internet, yet frontend-only fails too | Host/CI may block outbound traffic or route/DNS is broken | Compare both probes against the same target; check host infra |
| `api` still reaches Internet despite internal `backend` | `api` also joins non-internal `frontend` | Inspect all network attachments and routes |
| `cache` accessed from another project | Shared external network, published port, or multi-attached container | Check `networks`, `external`, `ports`, `docker network inspect` |
| Edited Compose yet seeing old behavior | Containers not recreated or running wrong project/file | Check `docker compose config`, `up -d`, `-p`, `-f` |
| Redis data remains after `down` | Named volume is preserved by default | Expected behavior; delete volumes only when authorized |
| `docker network inspect` reports network missing | Different project name, network uncreated, or wrong Docker context | `docker context show`, `docker compose ls`, `docker network ls` |

### Short Verification Sequence

~~~bash
# Layer 1: What topology does Compose understand?
docker compose config
docker compose config --services

# Layer 2: How were containers and networks created?
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=internal-net-lab"
docker network inspect internal-net-lab_backend

# Layer 3: How do DNS, TCP, and the app actually respond?
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
docker compose exec api python -c "import socket; s=socket.create_connection(('cache',6379),3); print(s.getpeername()); s.close()"
docker compose exec cache redis-cli PING
~~~

Verification must progress from **the model** to **network state** to **actual connectivity**. Never weaken a security boundary merely to make a DNS check pass if the original design intentionally restricted access.

## 8. Design Guidelines for Development and Integration Testing Environments

1. **Segment by required communication flows:** frontend/proxy only on client-facing networks, API on both frontend/backend, databases or caches only on backend.
2. **Set `internal: true` on backend when blocking egress from backend-only containers**, and verify runtime behavior on the target Docker Engine and network driver.
3. **Do not publish backend ports unnecessarily.** Use service names and container ports internally; if host debugging of a DB is required, consider controlled temporary solutions rather than broad default exposure.
4. **Avoid static IPs** as application connection endpoints. Use service names, handle DNS changes/reconnection, and configure healthchecks.
5. **Attach only required networks:** a service on two networks can act as a business bridge between zones, so enforce authentication, endpoint restrictions, and output filtering.
6. **Do not treat networks as a secret store or complete access control.** Redis/databases still require authentication, least privilege, secrets, logging, and backups.
7. **Control project names and external networks:** distinct project names normally isolate networks; `external: true` networks can link multiple projects. Avoid unintended shared external names.
8. **Verify both allowed and denied paths:** probe from frontend, backend, and host. Know which checks are expected to fail so expected denials don't lead to opening networks carelessly.
9. **Be cautious relying on a single egress test:** failing to reach one public IP could stem from the host or CI environment; compare against a non-internal network and check host policies.
10. **Clean up data according to lifecycle:** `down` removes project containers and networks while preserving named volumes; `down -v` deletes data.

### Special Case: `network_mode`

In Compose, `network_mode: host` uses the host's network stack and does not follow service-name resolution rules on Compose-created bridge networks. `network_mode: none` disables container networking. Do not arbitrarily mix `network_mode` and `networks` on the same service: they express different mechanisms, and certain combinations are rejected by Compose.

For ordinary frontend/backend segmentation, explicit `networks:` as in this lab is far clearer and easier to verify than `network_mode: host`.

## 9. Self-Check Exercises

**Question 1.** A Redis service joins only `backend` with `internal: true`. Can another service also on `backend` resolve and connect to Redis?  
**Answer:** Yes, provided Redis is listening on the right port and no additional restrictions block it. `internal` does not block communication among members of the same network.

**Question 2.** Service `frontend_probe` joins only `frontend`; Redis joins only `backend`. Why does `gethostbyname('cache')` normally fail?  
**Answer:** Because the two containers share no Docker network, so the Redis service name is outside `frontend`'s DNS scope.

**Question 3.** If `api` joins both `frontend` and `backend`, does `internal: true` on `backend` guarantee `api` cannot reach the Internet?  
**Answer:** No. `api` can still have an egress path through the non-internal `frontend` network.

**Question 4.** Is `ports: ["6379:6379"]` needed for `api` to call Redis?  
**Answer:** No. `api` only needs to share a network with Redis and connect to `cache:6379`. Publishing ports exposes access to the host/external side.

**Question 5.** `socket.gethostbyname('cache')` succeeds, yet `socket.create_connection(('cache',6379),3)` fails. What should you do?  
**Answer:** DNS already works; check whether Redis is running/healthy, listening on the port, logs, and any further connectivity restrictions.

**Question 6.** Why is a failing TCP check to `1.1.1.1:443` from `backend` insufficient to declare the whole system secure?  
**Answer:** It could fail due to host or upstream network blocking, and it tests only one outbound path. You must inspect network membership, routes, multi-homed services, host privileges, and application policies.

**Question 7.** Do two projects both having a service named `cache` automatically resolve each other?  
**Answer:** No, if they use separate project networks. Only when sharing a network or configured with another connectivity path can they reach each other.

**Question 8.** Why can `api` still return Redis data to users even though users are not on `backend`?  
**Answer:** `api` participates in both networks and actively queries Redis before sending HTTP responses. Network segmentation does not replace authorization in the API.

**Question 9.** After `docker compose down`, is the Redis named volume lost?  
**Answer:** Not by default. Note that `down -v` adds deletion of volumes managed within Compose's scope.

**Summary:** `internal: true` creates an externally isolated network; **who can reach whom** is governed by shared networks, service discovery, and listening ports. Verify with `docker network inspect`, DNS, TCP, and application behavior rather than relying on a single YAML attribute.

## References

- Docker Docs — [Define and manage networks in Docker Compose](https://docs.docker.com/reference/compose-file/networks/): default networks, `internal: true`, `external`, network names, and Compose attributes.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, network scope, internal networks, multiple networks, cross-project access, and diagnostics.
- Docker Docs — [Service networks and aliases](https://docs.docker.com/reference/compose-file/services/#networks): service network attachments, per-network aliases, and limits when aliases collide.
- Docker Docs — [Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): container-to-container reachability, user-defined bridges, and port publishing.
- Docker Docs — [Networking overview](https://docs.docker.com/engine/network/): Docker DNS, network options, and managing connectivity.
- Docker Docs — [`docker network inspect`](https://docs.docker.com/reference/cli/docker/network/inspect/): inspecting attributes and containers attached to a network.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/), [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): checking the model and runtime status.
