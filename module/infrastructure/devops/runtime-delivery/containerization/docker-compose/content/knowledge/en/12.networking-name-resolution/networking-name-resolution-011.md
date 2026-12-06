# Avoiding Hardcoded IP Addresses When Service Names Meet Requirements

In the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a key principle when building multi-container applications is: **connect to services by logical name on the Docker network, never hardcoding container IP addresses into application configuration** when service DNS already meets the requirement. This makes development and integration testing stacks much more reproducible when containers are restarted, recreated, updated to new images, or moved to another Compose project.

This lesson explains why container IPs are not durable identifiers, how Docker Compose provides service-name DNS, when service names work, how to fix configs with hardcoded IPs, and how to diagnose errors without manually configuring static IPs.

**After this lesson, you will be able to:**

- Distinguish **service name**, container ID, container IP, hostname, internal port, and host-published port.
- Replace configurations like `REDIS_HOST=172.20.0.5` with `REDIS_HOST=cache` when both services share a network.
- Observe connectivity continuing to work **by name** after a container is recreated, even though its actual IP may change.
- Understand DNS scoping by network/project, multi-replica considerations, DNS caching, and open TCP connections.
- Know when service names suffice and when assigning a static IP has a legitimate justification, along with operational risks.

## 1. Why Is Hardcoding a Container IP a Common Design Mistake?

Suppose an API is configured as:

```yaml
services:
  api:
    image: example.invalid/team/api:dev  # Illustrative only, not runnable
    environment:
      REDIS_HOST: "172.20.0.5"
      REDIS_PORT: "6379"
```

Here `172.20.0.5` is hardcoded into the application config. If that address happens to be a Redis container's current IP, the config **might work temporarily**, yet is not sustainable:

1. When `docker compose down` deletes containers/networks and `up -d` recreates them, Docker may allocate a different subnet or address.
2. When `docker compose up -d --force-recreate cache` replaces the container, the old network endpoint detaches; the new container may receive a different IP.
3. If you change the project name or run multiple projects with the same config, each project normally has its own network and IP range.
4. When scaling a service, the logical name can map to **multiple endpoints**, so no single IP represents every instance.
5. Hardcoded IPs tie the config file to transient state on **one specific Docker Engine**, making CI and teammates' machines hard to reproduce.

Preferred configuration:

```yaml
services:
  api:
    image: example.invalid/team/api:dev  # Illustrative only, not runnable
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"

  cache:
    image: redis:7-alpine
```

Neither `api` nor `cache` declares a custom network, so Compose attaches them to the same project's **default network**. The app in `api` can connect to `cache:6379`, provided Redis is listening on port 6379. **`cache` is a configuration-level logical identifier**, not a value inferred from a one-time assigned IP.

> Both YAML snippets above only illustrate configuration differences; `example.invalid/team/api:dev` is a dummy name, **not a pullable image**. The runnable lab in the next section uses real Redis images.

## 2. How Does Service-Name DNS Work?

When you declare services without specifying `networks:`, Compose creates a **default network** for the project (typically a user-defined bridge network on a single-host Docker Engine). Containers on that network can discover other services by **service name**.

```mermaid
flowchart LR
    A["client container"] -->|"DNS lookup for cache"| D["Docker DNS on network"]
    D -->|"Current endpoint of cache"| B["cache container: Redis :6379"]
    B --- V[("Named volume: redis_data")]
    subgraph N["Compose project: ip-free-lab / default network"]
        A
        D
        B
    end
    X["Old IP: may expire after recreate"] -.->|"Do not configure statically"| B
```

Operationally:

- **Project name** defines the scope of Compose resources. The default network is typically named `<project>_default`.
- **Service name** like `cache` is a name resolvable by containers on the same network. Docker keeps resolution aligned with active endpoints.
- **Container IP** is the network address currently assigned by Docker to an endpoint. That IP **is not a stable contract** across container recreations.
- **Container ID** and container name (often `<project>-<service>-1`) identify a specific container instance and should not be used as long-term dependency addresses.
- **DNS only finds an address**; it does not prove the app is healthy, authenticated via secrets, or ready to serve business requests.

Compose's user-defined bridge network differs from Docker's pre-created default `bridge` network; normally, Docker's internal DNS lets containers on Compose networks look up service names without manually editing `/etc/hosts`.

### Distinguishing Service Name from `hostname`

`hostname:` sets the hostname seen inside the container; `container_name:` sets the Docker container object name. Neither replaces the primary role of **service name on the network**, and fixing `container_name` can cause collisions or prevent scaling a service normally in Compose. If an extra name is needed, use a **network alias**, keeping in mind aliases are scoped to their respective network.

## 3. Runnable Example: Redis Server and Redis Client in Two Containers

We stand up a two-service stack:

- `cache`: Redis listening on container port 6379, with AOF enabled to write data to named volume `redis_data`, plus a healthcheck.
- `client`: a container using the Redis image so `redis-cli` is available, yet **not running a Redis server**; kept alive to test DNS/connectivity from another container.
- Both services **omit `networks:`**, automatically joining the `ip-free-lab` project's default network.

### 3.1. `compose.yaml` Configuration

Create directory `ip-free-lab` and place `compose.yaml` inside:

```yaml
name: ip-free-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: redis:7-alpine
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy

volumes:
  redis_data:
```

Key elements:

| Component | Role |
|---|---|
| `name: ip-free-lab` | Identifies the project, naming default networks and volumes accordingly. |
| Omitted `networks:` | Both services share the project's default network. |
| `REDIS_HOST: cache` | Configures the Redis endpoint by **service name** instead of IP. |
| `REDIS_PORT: "6379"` | Port **inside** the Redis container; not a host port. |
| Omitted `ports:` | Redis is not published to the host; same-network containers can still connect. |
| `redis_data:/data` | Named volume retains Redis data across container recreations. |
| `healthcheck` | Redis reports `healthy` when replying to `PING`; technical signal, not full business testing. |
| `depends_on: condition: service_healthy` | Compose waits for `cache` to become healthy when starting `client`. Does not replace retries if Redis later drops. |

This example omits a Redis password to keep commands simple **on an isolated practice machine**. Never use an unauthenticated Redis setup where untrusted networks can reach it. Real applications require authentication, network segmentation, and secrets.

### 3.2. Start Up and Verify the Service Name

From the directory containing `compose.yaml`, run:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
```

Wait for `cache` to become `healthy` and `client` to be `running`. From `client`, verify environment variables:

```bash
docker compose exec client printenv REDIS_HOST
docker compose exec client printenv REDIS_PORT
```

Expected output: `cache` and `6379`. Next, verify actual connectivity using the Redis protocol:

```bash
docker compose exec client redis-cli -h cache -p 6379 PING
```

Success output is `PONG`. This tests **from `client` to `cache`**: the command needs no knowledge of `cache`'s current IP.

If the image includes BusyBox `nslookup`, you can inspect the DNS lookup result:

```bash
docker compose exec client nslookup cache
```

The response typically contains one or more endpoint IPs on the network. Any IP displayed is **an observation at that moment**, never to be copied into `REDIS_HOST`.

> If the image is swapped for a minimal one lacking `nslookup`, that is a limitation of **tools inside the container**, not proof Docker DNS is broken. Running `redis-cli -h cache ... PING` still confirms application connectivity works.

### 3.3. Inspect the Network and Assigned Addresses

Inspect the Compose-created network:

```bash
docker network ls --filter "label=com.docker.compose.project=ip-free-lab"
docker network inspect ip-free-lab_default
```

In `docker network inspect` output, locate the endpoints/containers section and addresses assigned to `cache` and `client`. Those addresses depend on the Engine and can differ across machines.

You can check effective service config:

```bash
docker compose config --services
docker compose ps --all
```

Do not mistake IPs seen in `inspect` for addresses to save in code or `.env` files. **Service DNS is the proper abstraction** for apps on the same network.

## 4. Recreate the Container to Observe Why Service Names Beat IPs

A valuable exercise is replacing the Redis container while **keeping the service name**. In the lab, run:

```bash
docker compose up -d --force-recreate cache
docker compose ps --all
docker compose exec client redis-cli -h cache -p 6379 PING
```

Expected output once Redis finishes starting is `PONG`. If called too early, a temporary connection error may occur; wait for Redis to become ready and retry. Use:

```bash
docker compose logs --tail=50 cache
docker compose ps --all
docker network inspect ip-free-lab_default
```

### What Changes and What Stays Stable?

- Container `cache` is **recreated**, so its container ID changes.
- Its IP address **may** change; Docker can also reassign the same address on some runs. Never write tests requiring the IP to change.
- Service name `cache` in the config remains unchanged. Docker updates DNS records for the active endpoint currently attached to the network.
- Named volume `redis_data` stays mounted at Redis `/data`, so stored data does not depend on IP or container ID.
- Open TCP connections to the old container may close. DNS **does not fix dropped sockets automatically**; applications must reconnect and usually need retry/backoff.

If a client caches DNS or IPs for too long, it can keep trying to connect to the old endpoint. Thus, using **service hostnames** should go hand-in-hand with **name re-resolution and reconnect policies** in client libraries.

### Verify Persistent Data

Write data before recreating the container:

```bash
docker compose exec client redis-cli -h cache SET lesson:marker retained
docker compose exec client redis-cli -h cache GET lesson:marker
```

Then run:

```bash
docker compose up -d --force-recreate cache
docker compose exec client redis-cli -h cache GET lesson:marker
```

Once Redis is ready after normal shutdown, the value remains `"retained"` thanks to AOF persistence in the named volume. This data survives because of **the volume**, not the service name. Applications requiring stronger durability still need to account for flushing, backups, and database recovery.

## 5. `localhost`, Host IPs, and Published Ports Do Not Replace Service DNS

Another common configuration mistake inside containers:

```dotenv
REDIS_HOST=localhost
REDIS_PORT=6379
```

If supplied to `client` in our example, `localhost` or `127.0.0.1` points to **the `client` container itself**. Since Redis runs in `cache`, connecting to `localhost:6379` fails.

Fix it to:

```dotenv
REDIS_HOST=cache
REDIS_PORT=6379
```

| Calling location | Hostname/port to use | Need to publish port? |
|---|---|---|
| Container `client` → Redis `cache` on same network | `cache:6379` | **No** |
| Container API → PostgreSQL `db` on same network | `db:5432` | **No** |
| Host browser → web service | `localhost:8080` if host port 8080 is configured | **Yes**, if accessing directly from host |
| Process inside container → same container | `localhost:<internal-port>` | No |
| Container → service in another project on separate network | Service name normally **does not auto-resolve** | Needs shared network design or a properly published endpoint |

For example, if you want host access to Redis for debugging **solely on a personal machine**, you can add to `cache`:

```yaml
services:
  cache:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6380:6379"
```

After applying the change, clients **on the host** can use port 6380, while `client` on the Compose network still uses `cache:6379`. Host port `6380` is not the port internal containers should call.

**Never publish Redis/PostgreSQL to the host merely so services in the same Compose stack can talk to each other.** Publishing databases beyond loopback widens attack surface; in real environments, enforce proper firewalls, authentication, and secrets. `expose:`, if used, only documents internal ports—it is neither a firewall nor a host port mapping.

## 6. DNS Scope: Only Same-Network Services See Each Other's Names

Service names resolve **per network**, not as a global directory across every container on every Engine.

### 6.1. Two Projects Have Separate Default Networks

Suppose you run the same configuration under two different project names:

```bash
docker compose -p env-a up -d
docker compose -p env-b up -d
```

In normal setups, each project gets its own default network and volumes named after the project, such as `env-a_default` and `env-b_default`. Container `client` in `env-a` looking up `cache` reaches `cache` on **`env-a`'s network**, without automatically seeing the Redis container in `env-b`.

Note: two projects on the same Docker Engine can still collide if you publish **the same host port** or declare shared external/fixed-name resources. Our main example publishes no ports, so both projects can be compared without port conflicts.

Clean up each project properly afterward:

```bash
docker compose -p env-a down
docker compose -p env-b down
```

The default `ip-free-lab` project, if created earlier, is a separate project and must be cleaned up separately via `docker compose down` under its config/project name.

### 6.2. When Services Share No Network

An independent network segmentation example:

```yaml
name: network-groups

services:
  frontend:
    image: nginx:stable-alpine
    networks:
      - public_net

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    networks:
      - data_net

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - public_net
      - data_net

networks:
  public_net:
  data_net:
```

- `frontend` sits only on `public_net`.
- `db` sits only on `data_net`.
- `api` sits on **both networks**, so it can use service names to connect to each corresponding service.
- `frontend` and `db` **share no network**, so they cannot directly communicate via service DNS between them by default.

This is an illustrative network diagram, not a complete frontend/API application. The sample password is strictly for isolated labs; real systems require proper secrets and access controls.

Once a service explicitly declares `networks:`, Compose attaches it to **only the specified networks**, without auto-attaching the default network as happens when `networks:` is omitted. For `api` to reach `db` by name `db`, `api` must share a network with `db`. Never work around a missing network by grabbing and hardcoding `db`'s IP.

### 6.3. Network Aliases and External Networks

When a hostname different from the service name is needed, you can set a network alias:

```yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-internal

networks:
  backend:
```

Containers on `backend` can use either `cache` or `redis-internal`. Aliases are **network-scoped identifiers**, not guaranteed unique across the entire Engine; if multiple endpoints share an alias, which endpoint it resolves to can be non-deterministic.

An `external: true` network allows configured projects to attach to an already-existing network, widening discovery and connectivity scope. Do this only intentionally, with clear awareness of alias/service-name collisions and security boundaries. `docker compose down` does not delete declared external networks.

## 7. Multiple Replicas: Why Hardcoding One IP Fails Even Worse

In a system, a service can run multiple containers/replicas for load testing or capacity. The service name can then map to **multiple endpoint IP addresses** on the network:

```mermaid
flowchart LR
    C["Client"] -->|"Service name worker"| D["Docker DNS / worker endpoints"]
    D --> W1["worker replica 1"]
    D --> W2["worker replica 2"]
    D --> W3["worker replica 3"]
```

Hardcoding `172.20.0.5` pins the app to **one specific replica** and ignores the others. However, do not assume **DNS alone is a complete load balancer**: how clients pick addresses, DNS caching, connection pooling, retries, and replica orchestration all affect traffic distribution.

In single-host Compose, if a service has multiple replicas, publishing **the same fixed host port** on every container will conflict. Real load balancing requires adding a reverse proxy/load balancer, connection policies, and fault tolerance; that is a separate problem from merely replacing IPs with hostnames.

**In short:** service names handle logical identification; they do not automatically guarantee health-aware routing, session persistence, or application-level failover.

## 8. Diagnostics: DNS Errors, TCP Errors, and Application Errors Are Different

When connecting to `cache` fails, pinpoint **which layer** has the problem:

| Symptom | Common possibilities | Check steps |
|---|---|---|
| `nslookup cache` returns no address | Wrong service name, containers not on same network, different project, or endpoint doesn't exist yet. | `docker compose config --services`; `docker network inspect`. |
| DNS returns IP yet `redis-cli` reports connection refused | Redis not listening, starting/stopping, or wrong port. | `docker compose ps --all`; `docker compose logs cache`; healthcheck. |
| After recreate, an old client keeps failing | Old TCP socket closed or client cached IP/DNS too long. | Retry with a fresh connection, check DNS and client library reconnect behavior. |
| Container uses `localhost:6379` while Redis is in another service | `localhost` points to the calling container. | Use `cache:6379` on a shared network. |
| DNS and TCP succeed yet app reports auth failure | Wrong credentials, security config, or permissions. | Check secrets, app config, and security logs; **never** log passwords. |
| Connects to right name yet hits wrong environment | Multiple projects, shared external network, duplicate aliases, inconsistent project names. | Check Docker context, project labels, networks, and aliases. |
| Host cannot reach Redis via `localhost:6379` | Service didn't publish port, or host port differs from container port. | Check `docker compose ps` and `ports`; publish only when genuinely needed. |
| `nslookup` missing | Image lacks diagnostic utility. | Use a suitable toolbox image or test with the available app client. |

### Lab Inspection Sequence

```bash
# 1. Verify config and status.
docker compose config --quiet
docker compose config --services
docker compose ps --all

# 2. Inspect network and endpoints.
docker network ls --filter "label=com.docker.compose.project=ip-free-lab"
docker network inspect ip-free-lab_default

# 3. Test DNS / connection from client container.
docker compose exec client nslookup cache
docker compose exec client redis-cli -h cache -p 6379 PING

# 4. Inspect health and app errors.
docker compose logs --tail=100 cache
docker compose logs --tail=100 client
```

If `client` has not started because `cache` is not healthy yet, fix the Redis/volume issue before blaming DNS. When using a remote Docker Engine, verify the active context, because networks and IPs seen on your laptop are not necessarily those of the Engine running the project.

### How to Apply Endpoint Configuration Fixes

Suppose a service previously had `REDIS_HOST=172.20.0.5`; after changing it to `REDIS_HOST=cache` in `compose.yaml`, run:

```bash
docker compose config --quiet
docker compose up -d
docker compose exec client printenv REDIS_HOST
docker compose exec client redis-cli -h cache PING
```

`docker compose up -d` reconciles changes and recreates containers whose configuration changed. **`docker compose restart` only restarts existing containers** and is not a reliable way to update environment variables declared at container creation.

## 9. When Is a Static IP Address Actually Justified?

Not every static IP is wrong. Cases exist where an external system demands a fixed IP—such as a legacy appliance supporting only IP allowlists or a network integration requiring a pre-allocated IPAM address. Still, before assigning a static IP to a container, ask:

1. **Can we use service DNS or a stable external DNS/endpoint instead?** If so, it is usually easier to operate.
2. **Is the requirement for the container's IP or the outbound network IP?** An internal container static IP does not automatically solve requirements for a stable host source/destination IP when reaching external systems.
3. **Who manages the IP range and prevents conflicts?** You need IPAM/subnets rather than grabbing an IP observed in `inspect` and pinning it arbitrarily.
4. **What happens on scaling, migration, or CI on another Engine?** Static IPs reduce flexibility and easily collide with other networks.
5. **Are security and operational controls in place?** DNS, firewalls, secrets, TLS, healthchecks, and monitoring remain necessary.

Compose offers advanced settings like `ipv4_address` with properly designed networks and IPAM configurations. That is an **intentional exception**, never a quick fix for name-resolution errors caused by services being on the wrong network.

## 10. Checklist for Replacing Hardcoded IPs with Service Names

When refactoring a stack into a reproducible configuration, follow these steps:

| Step | What to confirm | Example |
|---|---|---|
| 1 | Is the target endpoint a **service in the same Compose stack** or external? | In-stack Redis → `cache`; external SaaS → public DNS/provided endpoint. |
| 2 | Do the two containers share a **common network**? | Both `client` and `cache` on the default network. |
| 3 | Is the service name spelled exactly as in YAML? | `cache`, not the image name `redis` or directory name. |
| 4 | Are you using the **container port** or host-published port? | `cache:6379`, not host port `6380`. |
| 5 | Is the environment variable passed to the **right container**? | `REDIS_HOST: cache` under `client`'s `environment:`. |
| 6 | Is the target service healthy/listening? | `redis-cli PING`, `ps --all`, logs, and healthcheck. |
| 7 | Does the app reconnect/retry when endpoints change? | Fresh connection after `cache` is recreated. |
| 8 | Are data and secrets managed independently of IP? | Named volume `redis_data`, separate credentials, no secrets in logs. |

A stable logical address is a solid foundation for Compose, yet **whether connections succeed still depends on networks, ports, readiness, and security**.

## 11. Hands-On Exercises and Self-Check Questions

**Exercise 1 — Spot the design flaw.** An app uses `CACHE_HOST=172.20.0.5` taken from `docker inspect`. After `down` and `up -d`, connections fail. Give at least three reasons this IP is unsuitable to store permanently, and propose the replacement hostname.

**Exercise 2 — Connect properly from another container.** Run `docker compose up -d` with `ip-free-lab`, then `docker compose exec client redis-cli -h cache -p 6379 PING`. Why is publishing Redis to the host unnecessary? If you change it to `localhost` inside `client`, how will the command fail?

**Exercise 3 — Recreate without changing service name.** Write key `lesson:marker`, run `docker compose up -d --force-recreate cache`, and test `GET` from `client`. Distinguish changes across container ID, potentially changing IP, service hostname, and named volume. Why is observing a different IP after recreation not strictly guaranteed?

**Exercise 4 — Separate projects.** Start two projects using `-p env-a` and `-p env-b` with the file that has no published ports. Why can the same hostname `cache` route to different endpoints depending on the calling container's network? How do you verify it?

**Exercise 5 — DNS is not enough.** `nslookup cache` succeeds yet the Redis client reports connection refused. Distinguish DNS, TCP, and readiness; propose a diagnostic sequence using `ps`, `logs`, and healthchecks.

**Exercise 6 — Scaling and reconnecting.** Why does hardcoding one IP poorly represent a multi-replica service? Does DNS alone guarantee load balancing and recovery of existing sockets? What mechanisms must the application architecture add?

**Exercise 7 — Valid exception.** Describe a scenario requiring a static IP due to a genuine integration constraint. What must you verify regarding subnets, IPAM, deployment environments, and alternative DNS/endpoint options before choosing `ipv4_address`?

### Clean Up Resources After Practice

In the example directory and for the active project:

```bash
docker compose down
```

This preserves named volumes by default. If you also ran `env-a` or `env-b`, clean them up individually with `docker compose -p env-a down` and `docker compose -p env-b down`. **Use `down --volumes` only when certain you want to erase Redis data** on the named volumes in scope.

## 12. Key Takeaways

- **Never hardcode container IPs** just because `docker inspect` shows a working address. IPs can change on recreation, project/network changes, or scaling.
- **Prefer service names** like `cache:6379` and `db:5432` for containers sharing a network. Docker DNS tracks current endpoints without manually editing `/etc/hosts`.
- **Use container ports when calling internal services**; `localhost` inside a container is that container itself, not another service or the host.
- **A service name is a logical identifier, not a readiness guarantee**. Design proper healthchecks, retry/reconnect, DNS refresh, and authentication/secrets.
- **Static IPs are a deliberate exception**, not the default way to build reproducible dev/CI stacks; network segmentation and persistent data still require independent management.
