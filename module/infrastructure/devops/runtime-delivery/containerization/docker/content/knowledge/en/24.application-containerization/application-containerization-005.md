# Connecting Databases over the Network and Keeping Data Outside the Writable Layer

## Goals and Context

When **containerizing an application** with Docker, two questions must be answered together:

1. **How does the application find the database?** For instance, an API in container `api` must reach PostgreSQL in container `db` using the right address, port, credentials, and network.
2. **Where does the data live after the database container is removed or recreated?** PostgreSQL continuously writes data files, WAL segments, metadata, and indexes. If those files reside only in the **container writable layer**, data longevity becomes coupled to the container's lifecycle instead of being managed as an independent asset.

In the **Application Containerization** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, we combine Docker Engine, Dockerfiles, images, networking, volumes, BuildKit, and Compose to build a **stateless application + stateful database** model. The goal is not memorizing a `docker run -p` invocation, but mastering the boundaries: container names and IPs can change, host ports differ from container ports, a `running` process is not necessarily `ready`, and **volumes exist independently of the container writable layer yet never replace backups**.

### After This Lesson, You Will Be Able To

1. Distinguish a **stateless application** from stateful database storage and identify which directories must persist.
2. Explain **user-defined bridge networks, Compose service DNS, container ports, published host ports, `localhost`, and network scope**.
3. Connect apps to databases via `DB_HOST=db` and `DB_PORT=5432` on a shared Compose network without hardcoding container IPs.
4. Use `depends_on: condition: service_healthy` as startup-ordering assistance while implementing **retry/backoff/reconnect** for slow DB startups and runtime interruptions.
5. Keep PostgreSQL data **outside the container writable layer** using Docker named volumes and understand how they differ from bind mounts.
6. Understand the effects of `docker compose stop`, `up --force-recreate`, `down`, `down -v`, `volume rm`, project renaming, and Docker host changes.
7. Run a PostgreSQL 17 lab with a client container, **writing and reading back a row across `down`/`up`**.
8. Protect credentials with Compose secrets (understanding local Compose encryption limits), separate DB roles, and avoid publishing DB ports unnecessarily.
9. Plan tested backup/restore, migrations, DB upgrades, and disk/I/O/WAL monitoring.
10. Diagnose DNS failures, connection refused, timeouts, wrong listeners, authentication errors, volume permissions, and "missing data" caused by mismatched volumes or project names.

> **Two core principles:** Connect to the database using **service name + container port on a controlled network**. Store database files in a **persistent volume or storage with an independent lifecycle**, never relying on preserving the container writable layer.

## 1. Application Containers and Databases Have Different Lifecycles

An API can usually be recreated cleanly from the same image and config; durable business state belongs in databases, object storage, queues, or equivalent systems. Databases differ: beyond the process and image, they manage **mutating persistent data** and metadata requiring strict consistency.

```mermaid
flowchart LR
    C["Client / reverse proxy"] --> A["API container<br/>stateless process"]
    A -->|"db:5432 on Compose network"| D["PostgreSQL container"]
    D -->|"data directory"| V[("Docker named volume<br/>dbdata")]
    A -. "can recreate<br/>from image" .-> A
    D -. "can recreate<br/>while keeping volume" .-> V
```

This diagram covers **a single Docker Engine host**. When moving workloads to another host, local Docker named volumes do not follow the container automatically; storage migration, replication, or backup/restore is a **separate** step.

### 1.1. Distinguishing the Components

| Object | Example | Lifecycle and Notes |
| --- | --- | --- |
| Image | `postgres:17-alpine` | Artifact pulled from a registry; contains no user data generated after startup |
| Container | Service `db` in Compose | Runs the PostgreSQL process with its own writable layer |
| Container writable layer | Files outside mounted volumes | Tied to the container; typically lost when the container is removed |
| Named volume | `app05_lab_dbdata` | Docker-managed storage that can reattach when a container is recreated |
| Bind mount | `/srv/postgres-data:/var/lib/postgresql/data` | Mounts a host directory; permissions and lifecycle managed by host/operator |
| Network | `app05_lab_backend` | Connects containers; provides service-name DNS on user-defined bridges |
| Database credentials | DB user/password, certificates | Never bake into images; manage provisioning, rotation, and permissions independently |
| Backup | `pg_dump` / physical backup + WAL as needed | Recoverable copy of data; **not the same as** an existing volume |

### 1.2. What Is the "Writable Layer"?

A Docker image typically consists of **read-only image layers**. When running a container, the storage driver places a **writable layer** on top so processes can modify unmounted paths. On backends like `overlay2`, modifying a file from a lower layer can trigger **copy-up**; specifics vary by storage driver.

```text
Container view (example):
  /app/...                      image layers + writable layer
  /tmp/...                      usually writable layer / tmpfs depending on mounts
  /var/lib/postgresql/data/...  Docker volume when properly mounted

                  ┌───────────────────────────┐
                  │ Container writable layer  │  ← tied to container
                  ├───────────────────────────┤
                  │ Read-only image layers    │  ← tied to image
                  └───────────────────────────┘

  dbdata volume  ────────────────> /var/lib/postgresql/data
               (separate storage, outside writable layer)
```

**Stopping a container does not immediately erase files in the writable layer.** As long as the container exists, its writable layer remains attached. Risk hits when you **remove/recreate** the container or prune storage: the writable layer is discarded with the container. Named volumes persist independently until explicitly removed or reconfigured.

Never claim "Docker always wipes all data on restart"; distinguish **restart**, **remove**, **recreate**, **volume lifecycle**, and **host failure**.

### 1.3. Why Does a Database Need Suitable Filesystem Semantics?

PostgreSQL writes more than `table.csv`: it manages heap/index pages, transaction logs (**WAL**), catalogs, checkpoints, and metadata. It relies on `fsync`/flushing and write ordering to preserve durability and crash recovery within a compliant infrastructure setup.

For real databases, evaluate **I/O latency, filesystem semantics, durability, quotas, free space, backups, crash consistency, and snapshotting**. Declaring `volumes:` does not turn an unreliable or full host filesystem into production-grade storage.

## 2. Connecting Databases over Docker Networks: Right Name and Port

With Docker Compose on a single Linux Docker Engine, projects typically use a user-defined bridge network. Any service attached to that network can **resolve service names** of peers **on the same network** via Docker's embedded DNS.

Example of an `api` service connecting to PostgreSQL:

```text
api container:
    DB_HOST=db
    DB_PORT=5432
    DB_NAME=appdb
    DB_USER=appuser

    DNS: "db" -> current IP of the database endpoint on the network
    TCP: db:5432
    Auth: PostgreSQL protocol + credentials
```

Docker IPAM assigns bridge endpoint IPs dynamically; **never hardcode** an IP like `172.24.0.3` because container recreation can change it. Compose **service name `db`** is a clean logical reference for services sharing a network.

### 2.1. `localhost` Means Different Things by Network Namespace

When the API runs in its own container:

```text
127.0.0.1 inside api container → api itself
127.0.0.1 inside db container  → db itself
127.0.0.1 on Docker host       → host network namespace
```

Thus `DB_HOST=localhost` inside the API **does not point to the PostgreSQL container** in a standard Compose network. Use `DB_HOST=db` (or a deliberate network alias/FQDN). `host.docker.internal` is a separate mechanism to reach the **host** in certain setups, not a replacement for project service DNS.

### 2.2. Container Port Is Not Published Host Port

Assume PostgreSQL listens on `5432/tcp`:

| Who Connects? | Address / Port Used | Does DB Need `ports:`? |
| --- | --- | --- |
| `api` service on same network | `db:5432` | **No** |
| Test container on same network | `db:5432` | **No** |
| `docker compose exec db` via Unix socket | Local socket inside DB container | **No** |
| Tool on **host** | `127.0.0.1:15432` if `ports: ["127.0.0.1:15432:5432"]` configured | **Yes**, if intentionally routing via host port |
| Host on LAN / Internet | Depends on ingress/proxy, firewall, policy | **Do not expose DB publicly** without strong necessity |

When a client container connects to `db:5432`, it bypasses host port `15432`. Dockerfile `EXPOSE 5432` is metadata only and does not publish a host port. For peers on the same bridge, **never publish the database port to the host** just for internal communication.

### 2.3. Creating and Inspecting Networks

In Compose you can declare a dedicated network:

```yaml
services:
  api:
    image: example/api:1.0
    networks: [backend]
  db:
    image: postgres:17-alpine
    networks: [backend]

networks:
  backend:
    driver: bridge
```

`example/api:1.0` is an **illustrative** image, not meant to be pulled verbatim. Compose normally creates a network named `<project>_backend`. Service name `db` resolves **within the shared network**. Project names separate default networks cleanly, yet **do not replace security segmentation, DB authentication, or firewalls**.

Inspection commands:

```bash
docker compose ps
docker network ls
docker network inspect <project>_backend
docker inspect <api-container-id> --format '{{json .NetworkSettings.Networks}}'
```

`<project>` and `<api-container-id>` are placeholders; substitute real values from `docker compose` and Docker labels. Network inspection reveals endpoints, drivers, IPAM, and aliases, but **does not prove** PostgreSQL is listening or credentials match.

### 2.4. Do Not Equate "Shared Network" with "Authorized DB Access"

Network membership enables routing and DNS, while PostgreSQL **enforces authentication and privileges** via `pg_hba.conf`, TLS settings, listen addresses, and role permissions. A peer on the same network lacking valid credentials or blocked by ACLs must still be denied access.

Production designs should segment networks per service need and assign a **least-privilege DB role** to the app: avoid granting `SUPERUSER`, `CREATEDB`, `CREATEROLE`, or unrestricted schema ownership by default. Never expose the Docker socket to workloads to "fix networking."

## 3. Startup Ordering, Healthchecks, and Connection Resilience

Setting `depends_on: [db]` in Compose **does not guarantee** PostgreSQL is ready for SQL queries when the API boots. Docker can mark the DB container `running` while PostgreSQL is still initializing its data directory, replaying WAL, running init scripts, or opening its listener.

### 3.1. `running` Process Differs from `ready` Database

```text
t0  Compose creates DB container
t1  PostgreSQL entrypoint checks/initializes data directory
t2  Docker process state = running
t3  PostgreSQL opens TCP listener, starts accepting connections
t4  DB can execute SQL queries required by the app
t5  Application finishes startup and serves traffic
```

These timestamps are **illustrative**, not a fixed sequence everywhere. A DB accepting TCP connections might still lack newly migrated schemas; `pg_isready` only verifies **accepting connections**, not that business queries succeed.

### 3.2. Compose `depends_on.condition: service_healthy`

```yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

This is an **illustrative timing snippet**: a real DB also needs valid credentials and a data volume, and `example/api:1.0` is not a real verified image. Once `db` transitions to `healthy`, Compose starts dependent services. However:

- It does not ensure schemas are migrated for `api`.
- It **does not stop API requests** if the DB later becomes unhealthy.
- It does not guarantee the DB stays reachable over the network forever.
- It cannot fix `DB_HOST=localhost` or wrong credentials.

### 3.3. Runtime Retries and Reconnection Are Mandatory

Even a DB healthy at boot can drop connections due to restarts, failovers, DNS/network blips, host I/O stalls, exhausted sessions, or timeouts. APIs need:

1. **Finite connection timeouts** so requests never hang indefinitely.
2. **Bounded retries** with exponential backoff and jitter for transient errors.
3. **Pool management:** evicting broken connections and re-establishing pools after backend changes.
4. **Transaction semantics:** never blindly retry non-idempotent writes (avoid double charges or duplicate records).
5. **Readiness logic:** stop taking traffic when critical dependencies fail, while keeping liveness distinct from transient DB blips.
6. **Alerting and observability** on connection errors, query latency, saturation, and active connection counts.

Illustrative backoff pseudocode:

```python
# Algorithmic illustration, not a complete production program.
import random
import time

max_attempts = 5
for attempt in range(max_attempts):
    try:
        db = connect_to_database(timeout_seconds=3)
        break
    except TransientConnectionError:
        if attempt == max_attempts - 1:
            raise
        delay = min(0.5 * (2 ** attempt), 8.0)
        time.sleep(delay + random.uniform(0.0, 0.2))
```

`connect_to_database` and `TransientConnectionError` are **placeholders** to replace with real driver APIs and exceptions. Retry only **proven-transient errors**; bad passwords, missing privileges, incompatible schemas, or TLS mismatches require config fixes, not endless retries.

### 3.4. `restart: unless-stopped` Does Not Fix Broken Connections

Restart policies manage container restarts when processes exit per daemon rules. They **do not** fix an unready DB, rotate passwords, or restart containers when healthchecks turn `unhealthy`. Crashing on a bad `DB_HOST` and auto-restarting simply creates a crash loop.

Inspect logs and health, fix configuration, add application-level retries, and tune startup budgets before touching restart policies.

## 4. Keeping PostgreSQL Data Outside the Writable Layer

Docker provides two common persistent mount types:

- **Named volume**: Docker manages the volume object and storage location; commonly suited for local/lab/single-host databases using an appropriate volume driver.
- **Bind mount**: attaches an explicit host path into the container; useful when operators manage host paths directly, though bringing permission, filesystem, and daemon-host path considerations.

`tmpfs` mounts **memory** on Linux; suitable for sensitive ephemeral data or caches, **unsuitable for durable databases**.

### 4.1. Declaring a Named Volume

With the **Docker Official PostgreSQL 17 image**, an example volume mount:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data

volumes:
  dbdata: {}
```

Here `dbdata` is the Compose **volume key**. The actual Docker volume name typically takes the form `<project>_dbdata`, depending on project name and `name:`/`external` settings. Destination `/var/lib/postgresql/data` matches the data directory convention for the **PostgreSQL 17 image used here**.

**Major-version caution:** PostgreSQL Official Docker images can change `PGDATA`, `VOLUME`, and recommended mount paths across major versions (notably starting in version 18). Never swap `postgres:17-alpine` for `postgres:18` or `latest` while keeping the same mount path without reading the new version's migration and mount path docs.

### 4.2. A Named Volume Is Not "A Disk Outside the Docker Host"

Volumes sit outside the **container writable layer**, yet with the `local` driver, files still live **on the Docker daemon host filesystem** (or Docker Desktop's Linux VM). This means:

- Removing/recreating containers usually **preserves** named volumes.
- Disk/host loss or deleting the volume still destroys data.
- Two separate Docker daemons **do not automatically share** identically named local volumes.
- `docker compose down` preserves named volumes by default; `down -v` deletes Compose-scoped volumes when requested.
- Volumes do not automatically add replication, encryption, consistent snapshots, or backups.

**"Persistent" means surviving the container lifecycle within its storage scope**, not "immortal and immune to data loss."

### 4.3. Comparing Writable Layer, Named Volume, Bind Mount, and Tmpfs

| Criterion | Container Writable Layer | Named Volume | Bind Mount | Tmpfs |
| --- | --- | --- | --- | --- |
| Tied to container lifecycle? | **Yes** | **Not directly** | **Not directly** | Ephemeral in RAM |
| Survives `docker rm`? | **No**, for layer-only files | Usually **yes** if volume kept | Yes if host path remains | No |
| Storage location | Managed by Docker storage driver | Managed by Docker volume driver | Host path chosen by operator | RAM and host swap per config |
| Suitable for DB data dir? | Not recommended | Often suitable with proper driver/storage | Possible; manage filesystem & permissions | **No** for durable data |
| Moving to another host | Does not travel automatically | Requires backup/restore or shared driver | Requires moving host storage | No |
| Common pitfalls | Data loss on recreate | Accidental volume deletion, host disk loss | UID/GID, SELinux, missing path, weak fsync | Lost immediately on stop/crash |

Switching from a volume to a bind mount does not magically fix performance or permissions. Evaluate storage for **durability semantics, IOPS, fsync, capacity, ownership, backups**, and Docker Engine/VM/host support.

### 4.4. Intentional Bind Mount Example

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: bind
        source: /srv/postgres/appdb-data
        target: /var/lib/postgresql/data
```

**Configuration example only, not copy-paste runnable:** the source must exist on the **Docker daemon host** with a compliant filesystem, matching UID/GID permissions for Postgres, sufficient capacity, and a backup policy. On Docker Desktop, shared host paths inside the Linux VM have different I/O behavior than native Linux; on remote contexts, local laptop paths are not uploaded to the server.

For I/O-heavy databases, avoid arbitrary network shares or bind paths lacking POSIX/`fsync` guarantees. Never disable host-wide SELinux policies to fix bind errors; configure proper mount labels/contexts per Docker and OS documentation.

### 4.5. Image `VOLUME` Does Not Replace Explicitly Managed Volumes

Some database images declare `VOLUME` in their Dockerfile. If no persistent source is mounted at that path, Docker creates an **anonymous volume**. Data may survive container removal in some flows, yet anonymous volumes easily become **orphan volumes** that are hard to identify, reattach, or protect from pruning.

For production and persistence tests, **declare explicit named volumes** at the exact data directory. In Compose, distinguish service-level `volumes` mounts from top-level `volumes` declarations.

## 5. Compose Design: Private Network, Volume, and Credentials

The design needs at least three boundaries:

1. **Network:** only containers requiring DB access join the backend network.
2. **Storage:** PostgreSQL 17's `/var/lib/postgresql/data` mounts a named volume rather than the writable layer.
3. **Credentials:** passwords never appear in images, Dockerfiles, Compose YAML, or logs.

### 5.1. Avoid Publishing the Database Port Unless Needed

Safer layout for a small project:

```mermaid
flowchart LR
    LB["Client / ingress"] --> API["API service<br/>frontend + backend"]
    API -->|"db:5432 / TCP"| DB["PostgreSQL service<br/>backend only"]
    DB --> V[("Named volume<br/>persistent data")]
    DEV["Operator"] -. "docker compose exec<br/>in authorized environments" .-> DB
```

When the database omits `ports:` in Compose, apps on the same network **still connect via `db:5432`**. To run `psql` from the host, prefer `docker compose exec` or an authorized client container. If local workflow genuinely demands host connectivity, consider a **loopback-restricted binding** backed by auth and firewalls:

```yaml
# Example strictly for controlled development environments.
ports:
  - "127.0.0.1:15432:5432"
```

**Never add `5432:5432` unconditionally:** omitting the host IP can publish on all host interfaces, exposing the database unexpectedly. Even loopback bindings do not replace checking actual Docker version behavior, IPv6, direct routing, and firewalls.

### 5.2. Compose `secrets` to Keep Passwords Out of Direct Env Vars

Example:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

The Docker Official PostgreSQL image supports **`POSTGRES_PASSWORD_FILE`** in its entrypoint. The container reads the password from `/run/secrets/db_password`, sourced from `./secrets/db_password.txt` on the host. Local Compose `secrets:` typically creates a **read-only file mount**; it **does not encrypt** the host file. In production, provision secrets via a secret manager or encrypted storage with narrow permissions, auditing, and rotation.

When building application containers, ensure **the app reads secrets from files**. Not every framework or DB driver automatically supports `_FILE` suffixes; some official entrypoints implement that convention, whereas custom apps must read the file or integrate a secret client.

### 5.3. Never Use Root/Superuser for Production Applications

In the Docker Official PostgreSQL image, `POSTGRES_USER` creates the **initial database superuser** when initializing an empty data directory. Setting `POSTGRES_USER=appuser` in a lab **does not make `appuser` a least-privilege role**. Therefore:

- Labs may use a simple bootstrap role for clarity.
- Production must create a **dedicated application role** granted only `CONNECT`, `USAGE`, and required `SELECT/INSERT/UPDATE/...` on target schemas/tables, revoking excess defaults.
- Migration/schema-owner roles may need higher privileges, separate from the runtime API role.
- DB admin passwords and runtime app passwords should have independent lifecycles rather than sharing one admin credential across services.

Review this carefully when moving from "the containerized app runs" to "deployment is secure."

### 5.4. Compose Secret Paths Are Not Encryption at Rest

Host file `./secrets/db_password.txt` persists after `docker compose down`. Backing up the folder or committing it to Git/build context risks exposure. Always:

- Never commit plaintext credentials to Git.
- Use `.gitignore` **alongside** secret scanning; `.gitignore` does not purge committed history.
- Keep secret source files outside the Docker build context when possible, or exclude via `.dockerignore`.
- Never log `cat /run/secrets/db_password`, shell password variables, or connection strings with credentials.
- Recognize that privileged host users or Docker socket access can read mounted secret files.
- Establish revocation/rotation at the issuer/database rather than merely editing a local file.

**Do not confuse runtime secrets with BuildKit secrets:** `RUN --mount=type=secret` provides temporary credentials during **builds**, whereas `services.<service>.secrets` mounts files into **running containers**. Never bake credentials into images with `ARG DB_PASSWORD` or `ENV DB_PASSWORD`.

## 6. Lab A — Connecting to PostgreSQL by Service Name

This lab pairs a **PostgreSQL server** and a **PostgreSQL client** in separate containers on the same user-defined bridge network. The client queries `db:5432` without a host port, creates a table, inserts a row, and proves the row survives removing and recreating the project containers with the same named volume.

**Why not use a real API in this lab?** The focus here is observing **network paths and storage lifecycles** cleanly. `postgres:17-alpine` already ships `psql`, letting a dedicated client container verify DNS and TCP without adding packages or credentials to a sample API image. Real driver integration is shown in Section 8.

### 6.1. Prerequisites and Warnings

- Docker Engine running **Linux containers** and Docker Compose V2 supporting `depends_on.condition: service_healthy` and `docker compose up --wait` (if using `--wait`).
- A **local/test** Docker daemon able to pull `postgres:17-alpine` with enough RAM, disk, and volume/network permissions.
- Bash shell on Linux/macOS/WSL for heredoc examples; PowerShell requires multiline syntax adjustments.
- A fresh lab directory `app05-lab/` and project name `app05_lab` **not used by another app**.
- Password file holding a **dummy credential**, never company or real DB passwords.
- Never run `down -v`, `volume rm`, `prune`, or delete host files during persistence checks.

Pre-check existing resources:

```bash
docker context show
docker version
docker compose version
docker compose ls --all

docker ps -a --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker network ls --filter label=com.docker.compose.project=app05_lab
```

If `app05_lab` resources already exist, **stop and choose a different project name**. Never run `docker compose down` on a project whose owner is unknown.

### 6.2. Create the Dummy Secret Source

Create a **new** directory `app05-lab/`, enter it, and create the secret file:

```bash
umask 077
mkdir -p ./secrets
printf 'local-demo-password-only-do-not-reuse\n' > ./secrets/db_password.txt
chmod 600 ./secrets/db_password.txt

test -s ./secrets/db_password.txt
ls -l ./secrets/db_password.txt
```

Use only the harmless demo string above. `chmod 600` is a filesystem permission, **not encryption**; privileged host users can still read it. Never print secret contents to logs/terminals or commit `secrets/` to Git.

### 6.3. Create the Complete `compose.yaml`

Place `compose.yaml` inside `app05-lab/`:

```yaml
name: app05_default

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: labowner
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  client:
    image: postgres:17-alpine
    # Client only provides psql and stays running for exec commands.
    entrypoint: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    secrets:
      - db_password

networks:
  backend:
    driver: bridge

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Reading the design choices:**

| Setting | Role |
| --- | --- |
| `name: app05_default` | Fallback name in file; overridden by `-p app05_lab` in the lab |
| `db.image: postgres:17-alpine` | Pinned major version matching this example's data dir path |
| `POSTGRES_PASSWORD_FILE` | DB entrypoint reads password from secret file instead of literal YAML |
| `dbdata:/var/lib/postgresql/data` | Mounts PostgreSQL 17 data dir to a named volume |
| `backend` | Shared user-defined bridge for client and DB; DNS name `db` |
| No `ports:` | Does not expose port `5432` to the host |
| `pg_isready ...` | Healthcheck probes PostgreSQL listener via DB container loopback |
| `depends_on: service_healthy` | Waits for DB health status before creating `client` |
| `client.entrypoint` | Keeps client alive for `psql` commands via `docker compose exec` |
| `client.secrets` | Grants dummy password read access to client; production apps need separate least-privilege secrets |

`POSTGRES_USER=labowner` creates a **high-privilege bootstrap role** in this demo, not an access template for production apps. Also, there is **no real API** here; `client` runs `psql` to isolate networking, auth, and persistence.

### 6.4. Validate Configuration Before `up`

```bash
docker compose -p app05_lab -f compose.yaml config
docker compose -p app05_lab -f compose.yaml config --services
```

`config` confirms the Compose model defines two services and valid file mounts. However, it **does not prove** storage is durable, processes are ready, or backend passwords match. In real stacks, `config` output can expose sensitive paths/metadata—review before posting publicly.

### 6.5. Start and Check Health

```bash
# On Compose V2 supporting --wait:
docker compose -p app05_lab -f compose.yaml \
  up -d --wait --wait-timeout 120

docker compose -p app05_lab -f compose.yaml ps
docker compose -p app05_lab -f compose.yaml logs --tail 50 db
```

If your Compose version lacks `--wait`, run `up -d` and watch `docker compose ps` and `db`'s `.State.Health` until healthy before querying. Never hardcode `sleep 10` as a readiness guarantee.

Expect `db` **healthy** and `client` **running**. Because `client` only runs `sleep`, it has no healthcheck, and `running` **does not prove** SQL queries succeed. Next steps test live SQL.

### 6.6. Verify Client Sees Database via DNS and TCP

```bash
# Verify PostgreSQL accepts TCP connections via service name.
docker compose -p app05_lab -f compose.yaml \
  exec -T client pg_isready -h db -p 5432 -U labowner -d labdb

# Inspect the network endpoint created by Compose.
docker network ls --filter label=com.docker.compose.project=app05_lab
docker network inspect app05_lab_backend \
  --format '{{json .Containers}}'
```

Actual network names can differ if `name:` or `external` overrides are present, so **confirm the name from `docker network ls`** before inspecting. `pg_isready` should output `accepting connections`; since it **does not verify SQL execution with a password**, run `psql` next.

Verify why `localhost` fails from the client container:

```bash
# This hits the client's own TCP loopback, not the db container.
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'if pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb; then echo "UNEXPECTED: investigate listener"; else echo "EXPECTED: no PostgreSQL listener inside client"; fi'
```

Normally `client` runs no PostgreSQL server, so `127.0.0.1:5432` is unreachable. If this unexpectedly succeeds, check which container/context you targeted. **Never confuse container loopback with Docker host loopback.**

### 6.7. Run a Real Query Over TCP `db:5432`

In the lab, to avoid printing the dummy password to your terminal, the command reads the secret **inside `client`**, passes `PGPASSWORD` temporarily to `psql`, and executes a `SELECT` against hostname `db`:

```bash
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1 -tAc "SELECT current_database(), current_user, inet_server_port();"'
```

**Use this `PGPASSWORD` pattern strictly with dummy lab credentials.** It places the value into `psql`'s process environment during execution; production systems should use approved credential handling (properly permissioned libpq passfile, workload identity, proxy/secret agent, or file-reading driver) because process environments can be inspected by privileged users.

Expect database `labdb`, user `labowner`, and server port `5432` (formatting depends on `psql`). This proves **DNS, TCP reachability, authentication, and SQL execution** work from `client` to `db`.

### 6.8. Create a Table and Insert a Row into the Volume

In Bash, use a **heredoc** to pipe SQL into `psql`'s stdin—no `docker cp`, no installing tools into running containers, and no exposing DB ports to the host:

```bash
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1' <<'SQL'
CREATE TABLE IF NOT EXISTS public.lab_notes (
    id INTEGER PRIMARY KEY,
    note TEXT NOT NULL
);

INSERT INTO public.lab_notes (id, note)
VALUES (1, 'persisted-in-named-volume')
ON CONFLICT (id) DO NOTHING;

SELECT id, note FROM public.lab_notes ORDER BY id;
SQL
```

On PowerShell, save **only the non-sensitive SQL** to a managed test file and pipe it to `docker compose exec -T client ...`; never place real passwords in that file. `ON CONFLICT DO NOTHING` makes repeated inserts idempotent for ID=1, and `ON_ERROR_STOP=1` makes `psql` fail on SQL errors instead of continuing silently.

Expected `SELECT` output:

```text
 id |            note
----+-----------------------------
  1 | persisted-in-named-volume
```

What this proved: `psql` inside `client` sent SQL to `db:5432`, and PostgreSQL wrote data through the `dbdata` mount rather than the image or container writable layer.

### 6.9. Inspect the Exact Named Volume and Mounts

```bash
docker volume ls --filter label=com.docker.compose.project=app05_lab

db_id="$(docker compose -p app05_lab -f compose.yaml ps -q db)"
test -n "$db_id"
docker inspect "$db_id" \
  --format '{{json .Mounts}}'

docker inspect "$db_id" \
  --format '{{json .NetworkSettings.Networks}}'
```

Expect `.Mounts` to show a `volume` mount with `Destination=/var/lib/postgresql/data` and `Name` typically `app05_lab_dbdata`, and network endpoint `app05_lab_backend`. Rely on observed output rather than guessing IDs/IPs, especially if names are overridden.

**Never cite `docker volume inspect` as proof of backups.** It displays storage object metadata, not cross-host replication or consistent restore points.

### 6.10. Stop and Remove Containers While Keeping the Volume

After writing data and verifying the volume:

```bash
docker compose -p app05_lab -f compose.yaml ps

# Remove project containers and network, WITHOUT -v.
docker compose -p app05_lab -f compose.yaml down

# Verify the named volume still exists.
docker volume ls --filter label=com.docker.compose.project=app05_lab
```

Default `down` **does not delete declared named volumes**. Both `db` and `client` containers and the network are removed, while `dbdata` survives. Unlike `docker compose stop` (which merely halts containers), `down` is a stronger persistence test because fresh containers will be created next.

**Never run `down -v` "to compare" while testing persistence:** that deletes the very data under test. It is a destructive operation reserved for intentionally discarding test storage.

### 6.11. Restart the Project and Verify Data Survived

```bash
docker compose -p app05_lab -f compose.yaml \
  up -d --wait --wait-timeout 120

docker compose -p app05_lab -f compose.yaml ps

printf 'SELECT id, note FROM public.lab_notes ORDER BY id;\n' |
  docker compose -p app05_lab -f compose.yaml \
    exec -T client sh -c \
    'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1'
```

**Expected result:** row `id=1, note='persisted-in-named-volume'` is still present. Compose created brand-new containers (with new IDs/IPs), yet PostgreSQL reattached **the same named volume** because project name and volume key stayed unchanged. Data came from independent persistent storage, not the image or `docker cp`.

### 6.12. Two Comparison Tables for True Persistence Understanding

| Action | Data in Named Volume | Writable Layer / Container |
| --- | --- | --- |
| `docker compose restart db` | Preserved | Container kept; process restarts |
| `docker compose stop` then `start` | Preserved | Containers kept; processes start again |
| `docker compose up -d --force-recreate db` | Usually preserved with same mount/volume | DB container recreated; old writable layer discarded |
| `docker compose down` | **Usually preserves** named volumes | Containers removed |
| `docker compose down -v` | **Can delete project named volumes** | Containers removed |
| Changing `-p` from `app05_lab` to `other_lab` | May attach **a new volume** while old data stays under old name | New project-scoped containers/resources |
| `docker volume rm <volume>` | **Deletes volume data** if removal succeeds | Separate from container removal |
| Moving to another Docker host | **Does not carry local volumes automatically** | Requires new deployment and storage migration |

Thus "the database looks empty after changing the Compose project name" does not necessarily mean the volume was deleted; the DB may simply be pointing to **another empty volume**. Always check `docker volume ls`, labels, and mounts before restoring or deleting anything.

### 6.13. Controlled Lab Cleanup

After finishing:

```bash
docker compose -p app05_lab -f compose.yaml ps -a
docker compose -p app05_lab -f compose.yaml down

# Inspect remaining lab volume and metadata.
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker volume inspect app05_lab_dbdata
```

Run `docker volume inspect app05_lab_dbdata` only after verifying that exact name in output. To keep data for later review, **leave the volume intact**; to discard dummy data completely, verify owner, name, and backup policy before deleting explicitly. Destructive example left **commented**:

```bash
# Only after confirming this is a demo volume with nothing worth keeping:
# docker volume rm app05_lab_dbdata
```

`./secrets/db_password.txt` remains on the host after `down`; clean up or revoke per policy. Deleting a file **never** revokes real database passwords.

### 6.14. Note on Lab Session Timeout

The demo client runs `sleep 3600` (one hour) for `exec` commands. If you work longer and it exits, Compose reports `client` as stopped; restart `client` under the same project without deleting the DB or volume. Never run `sleep` as a real application in production—it is solely a debug container carrying `psql`.

## 7. Database Initialization vs. Keeping the Existing Volume on Redeploy

### 7.1. `POSTGRES_*` Variables Apply Only to Initial Cluster Bootstrap

The PostgreSQL Official Image uses `POSTGRES_USER`, `POSTGRES_PASSWORD`/`POSTGRES_PASSWORD_FILE`, `POSTGRES_DB`, and scripts under `/docker-entrypoint-initdb.d/` to **initialize an empty data directory**.

When mounting a volume that already contains an initialized cluster, the entrypoint normally **skips initialization**. Therefore:

- Changing `POSTGRES_DB=another_db` in Compose **does not create or rename** an existing database.
- Changing `POSTGRES_USER` **does not alter roles/superusers** in an initialized cluster.
- Editing `POSTGRES_PASSWORD_FILE` **does not automatically rotate** existing DB role passwords.
- Editing scripts in `/docker-entrypoint-initdb.d/` and restarting **does not rerun** them once initialized.
- Upgrading the image major version **does not automatically migrate** database data format.

For schema changes, use **versioned database migrations** via a dedicated migration job with proper privileges instead of relying on init scripts. To rotate credentials, update the role password in PostgreSQL safely and roll out updated secrets to apps.

### 7.2. Init Scripts Run Only at First Bootstrap

Example (illustrative; never run against an existing populated DB):

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
      - ./init:/docker-entrypoint-initdb.d:ro
```

SQL or shell scripts in `./init` execute during **first-time bootstrap** when the entrypoint sees an uninitialized data directory. Check image documentation for execution order, and avoid embedding secrets or non-idempotent logic.

If an init script fails mid-way, startup can halt with a partially initialized cluster, and subsequent restarts may not rerun everything. Never delete a production volume "just to rerun init scripts"—use migration tools, backups, and repair procedures.

### 7.3. Changing Compose Project Name Can Create a Fresh "Empty" DB

Earlier you ran:

```bash
docker compose -p app05_lab -f compose.yaml up -d
```

creating volume `app05_lab_dbdata`. If an operator later omits `-p` and the file declares `name: app05_default`, Compose creates `app05_default_dbdata`, and PostgreSQL initializes a brand-new empty cluster.

Common false alarm: "my database vanished after deploying!" In reality, **the old volume still exists**, while the app points to a second cluster.

Run **read-only** diagnostics first:

```bash
docker compose ls --all
docker volume ls
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_default
```

Inspect mount sources with `docker inspect`, confirm owners/data, and back up before reattaching or migrating. Never run `docker volume prune` assuming old volumes are "unused garbage."

### 7.4. `volumes.<key>.name` and `external` Alter Naming and Lifecycle

```yaml
volumes:
  dbdata:
    name: organization-dbdata
```

Setting `name:` on a top-level volume uses that exact Docker resource name **without a project prefix**. Two projects reusing the same name can accidentally mount the same database directory, risking **data corruption** if two PostgreSQL servers open the same cluster simultaneously.

If a volume is provisioned externally:

```yaml
volumes:
  dbdata:
    external: true
    name: organization-dbdata
```

Compose expects that external volume to exist already and **will not create or delete it** automatically. Yet `external: true` **does not mean encrypted, replicated, or backed up**; operators must manage ownership, drivers, lifecycle, IAM, and disaster recovery.

**Rule:** Never run two independent PostgreSQL servers concurrently on the same **PostgreSQL data directory** simply because two containers can mount one volume. That is not HA or replication; use supported PostgreSQL or platform replication mechanisms.

## 8. Application Code Connecting to PostgreSQL and Reading Credentials Safely

In real APIs, database drivers accept `host`, `port`, `database`, `user`, `password`, plus (in production) **TLS settings**, connection pool/timeout configs, and app-specific retry strategies.

### 8.1. Python Example with `psycopg` (Real Driver Illustration)

This snippet illustrates **reading a password file, using service DNS, and bounding connection time**. It requires `psycopg` pinned/audited in requirements, matching DB/schema/CA settings, and full error handling before production use:

```python
import os
from pathlib import Path

import psycopg


def read_password(path: str) -> str:
    # Provisioned files may end with a trailing newline.
    # Strip only a single trailing newline if the secret source contract specifies it.
    value = Path(path).read_text(encoding="utf-8")
    return value.removesuffix("\n")


def list_notes():
    db_host = os.environ.get("DB_HOST", "db")
    db_port = int(os.environ.get("DB_PORT", "5432"))
    db_name = os.environ["DB_NAME"]
    db_user = os.environ["DB_USER"]
    db_password = read_password(os.environ["DB_PASSWORD_FILE"])

    # Choose TLS mode per real environment policy.
    # verify-full succeeds only when server cert, CA, and hostname match.
    sslmode = os.environ["DB_SSLMODE"]

    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname=db_name,
        user=db_user,
        password=db_password,
        sslmode=sslmode,
        connect_timeout=3,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, note FROM public.lab_notes ORDER BY id")
            return cursor.fetchall()
```

Corresponding Compose service pattern:

```yaml
services:
  api:
    image: example/notes-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: labuser
      DB_PASSWORD_FILE: /run/secrets/app_db_password
      DB_SSLMODE: verify-full
    secrets:
      - app_db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
```

`example/notes-api:1.0` is a placeholder; `labuser` is a **least-privilege app role that must be explicitly created and granted permissions**—it does not appear automatically from environment vars. `DB_SSLMODE=verify-full` models production TLS targets: **PostgreSQL must enable TLS with a certificate whose SAN matches `db` and a trusted root CA provisioned securely**. The lab PostgreSQL container does not enable TLS out of the box; **do not copy this snippet into the lab expecting it to run as-is**.

Key idea: **pass config via env, passwords via secret files, and target the service hostname**. With multiple instances, add connection pooling, readiness checks, and reconnect logic instead of opening unbounded connections per request.

### 8.2. Why TLS Still Matters on a Docker Bridge

A user-defined bridge **segments networks**, without encrypting PostgreSQL wire traffic. If a workload or host is compromised or traffic on the segment is sniffed, plaintext DB sessions can leak credentials and data. When transport security is required:

- Configure PostgreSQL SSL/TLS, CAs, and server certificates.
- Use `sslmode=verify-full` with the proper CA on clients to **verify server identity**, not merely encrypt opportunistically.
- Consider mTLS client certificates or a DB proxy/IAM where policy demands.
- Never set `sslmode=disable` in production just to silence certificate errors.
- Ensure the client's DNS hostname matches the certificate SAN (including Docker service alias `db` if used).

The lab uses a private network, dummy password, and no PostgreSQL TLS solely to **focus on DNS, TCP, auth, and volume persistence**. Never treat the lab setup as secure-by-default production config.

### 8.3. Connection Pooling and Resource Limits

Ten API replicas each holding up to 50 connections can open **500 PostgreSQL connections** unless bounded and coordinated. PostgreSQL consumes RAM and backend processes per connection; connection spikes can starve startup queries and requests.

Pool design should address:

- `max_connections`, pool min/max, acquisition timeout, and statement timeout.
- Retries with backoff and jitter to avoid reconnect storms on DB restarts.
- Bounding long queries, uncommitted transactions, and row locks.
- Keeping readiness probes lightweight rather than opening dozens of connections.
- Using dedicated poolers such as PgBouncer at high replica counts while understanding transaction vs. session pooling trade-offs.

This is why a `healthy` DB does not guarantee it can absorb unlimited clients booting simultaneously.

### 8.4. Connection Targets Across Environments

| Environment | Host to Target | What to Avoid |
| --- | --- | --- |
| API and DB on same Compose network | `db` | `localhost` or host-mapped port |
| Local developer tool on Docker host | `127.0.0.1:15432` **if** loopback port-mapped | Assuming `5432` is auto-published |
| API in a different Compose project | Shared network/hostname or authorized ingress | Assuming `db` DNS is daemon-wide |
| App on another host/VM | Routable, secured environment DB endpoint | Targeting private bridge IPs from another host |
| Production managed database | Provider FQDN + TLS/IAM | Using `db` outside a shared Compose network |

Across multiple hosts or cloud managed DBs, Docker Compose **does not provide** cross-host service discovery or secure tunnels. DNS, firewalls, routes, load balancers/proxies, mTLS/IAM, and storage lifecycles must be engineered beyond a single local bridge.

## 9. Named Volumes Do Not Replace Backups, Restores, or Replication

A volume preserves data across container lifecycles, yet cannot protect against accidental volume deletion, erroneous `DELETE` statements, disk failures, ransomware, filesystem corruption, botched major upgrades, or host loss. Distinguish:

| Concept | Purpose | Limitations |
| --- | --- | --- |
| **Persistent volume** | Keeps data outside container writable layer | Does not prevent host/disk loss, accidental deletion, or corruption |
| **Backup** | Restorable point-in-time data copy | Useful only if consistent and tested via restore |
| **Snapshot** | Captures storage state at a moment | Not automatically transaction-consistent under active DB writes |
| **Replication** | Maintains standby copies for HA/read scale | Replicates logical errors and `DELETE`s too; not a backup |
| **WAL archiving / PITR** | Recovers PostgreSQL to an exact time/state | Requires base backups, continuous WAL, retention, and drills |
| **Migration** | Versioned schema/data evolution | Does not back up or guarantee rollback |

### 9.1. Practice: Logical Backup with `pg_dump`

**Run only against the dummy `labdb` database in the lab** while the Compose project is up. On host Bash:

```bash
# Run inside app05-lab/; stdout from pg_dump -Fc is BINARY DATA.
# Always pass exec -T so no pseudo-TTY corrupts bytes.
docker compose -p app05_lab -f compose.yaml \
  exec -T db pg_dump -U labowner -d labdb --format=custom \
  > ./labdb-backup.dump

test -s ./labdb-backup.dump
ls -lh ./labdb-backup.dump
```

`pg_dump --format=custom` produces a logical backup compatible with `pg_restore`, redirected **on the host** into a local backup file. `-T` disables PTY allocation so binary output stays uncorrupted. On Windows PowerShell 5.1, **output redirection can alter binary bytes**; use a shell/tool supporting raw binary streaming or an approved file-export workflow.

The lab PostgreSQL image pairs matching client tools with local socket auth. In production, provision backup-role permissions, TLS/passwords, and execution hosts securely. `pg_dump` gives a transactionally consistent logical snapshot of one database, **excluding** cluster-wide roles/tablespaces and PITR/WAL history.

**Backups contain sensitive data!** This lab holds dummy rows, whereas production backups require encryption, strict access controls, off-host storage, retention policies, and tested restores. Never commit real `.dump` files to Git.

### 9.2. Test Restoring into a Separate Database Without Overwriting Source

Run **only in the isolated lab** using the backup you created:

```bash
# Create a new target database to verify restore.
docker compose -p app05_lab -f compose.yaml \
  exec -T db createdb -U labowner restored_labdb

# Stream host binary backup into pg_restore inside the container.
docker compose -p app05_lab -f compose.yaml \
  exec -T db pg_restore -U labowner -d restored_labdb \
  --no-owner --no-acl < ./labdb-backup.dump

# Verify restored rows.
docker compose -p app05_lab -f compose.yaml \
  exec -T db psql -U labowner -d restored_labdb \
  -tAc "SELECT id, note FROM public.lab_notes ORDER BY id;"
```

`createdb` errors if `restored_labdb` already exists; never casually `dropdb` to rerun. In production, always restore into an **isolated test instance** to measure RTO, integrity, and permissions before certifying backups.

This covers **single-database logical backup/restore**, not a full disaster-recovery runbook. Extensions, roles/privileges, large objects, encodings, DB versions, and global cluster objects must also be included per app requirements.

### 9.3. Why Never Copy a Live Raw Data Directory?

A running PostgreSQL instance updates multiple files across different transaction orders. Copying a `docker volume` with `tar` or `cp -a` **directly from an active data directory** without a DB-consistent backup mechanism can produce an unrecoverable copy.

For physical backups, use PostgreSQL-aware tooling such as `pg_basebackup`, WAL archiving, or DB-coordinated volume snapshots alongside tested recovery procedures. Never assume "storage snapshot succeeded" equals **transaction-consistent database backup**.

### 9.4. RPO and RTO Must Be Measured, Not Just Written in SLAs

- **RPO (Recovery Point Objective):** how much data in time can be lost during recovery?
- **RTO (Recovery Time Objective):** how fast must service be restored?

A nightly `pg_dump` cannot satisfy a few-minute RPO; WAL/PITR or another strategy is needed. A multi-hundred-GB dump can take hours to restore, blowing RTO. Only **restore rehearsals** prove you can meet targets.

### 9.5. Local Volumes and High Availability

A single-host Docker Compose stack works well for dev, POCs, or small systems with modest availability needs, but **provides no HA** for databases. If the host dies, local volumes become unreachable. Multi-host production requires real HA options:

- Managed databases with backups, replication/failover, and SLAs.
- PostgreSQL replication/failover topologies using proven tooling, fencing, and split-brain controls.
- Storage backends with verified durability/replication semantics aligned with DB consistency.
- Backup/WAL recovery plans meeting RPO/RTO targets.

**Never attach two PostgreSQL primary instances to the same volume** calling it HA; concurrent uncoordinated writes corrupt data.

## 10. Upgrades, Migrations, and Release Workflows

### 10.1. Upgrading the App Version Is Not Upgrading the Database Version

An API can be replaced directly from a new image while keeping DB data intact. Changing PostgreSQL **major versions**, however, introduces incompatible data formats and upgrade requirements:

```text
App v1 -> v2: build new image, run matching migrations
Postgres 17 -> 18: requires a dedicated database upgrade plan
```

Never swap `image: postgres:17-alpine` for `postgres:18-alpine` or `latest` against the same volume expecting automatic data upgrades. Follow official Docker image and PostgreSQL major-upgrade procedures covering **`PGDATA` paths, data formats, extensions, backups, and rollback**.

### 10.2. Use Versioned Database Migrations

Real projects track schema evolution with numbered migration files:

```text
V001__create_notes_table.sql
V002__add_status_column.sql
V003__create_index.sql
```

Migration tools (Flyway, Liquibase, Alembic, Rails migrations, etc.) record applied versions. Unlike `/docker-entrypoint-initdb.d`, migrations run **across subsequent releases**, not only on empty volumes.

Standard flow:

1. Take backups and confirm DB rollback options.
2. Check compatibility between old/new app versions and target schema.
3. Run migrations from a **dedicated, properly permissioned job/role**, never concurrently across every API replica.
4. Route traffic to the new API only once migrations and readiness checks pass.
5. Monitor errors, locks, replication lag, and latency post-deploy.
6. On severe failures, roll back the app or follow pre-tested schema/data recovery plans.

On large tables, use **expand–migrate–contract** and avoid lock-heavy DDL outages. Rolling back an API image is easy; rolling back mutated database state is hard.

### 10.3. `depends_on` Does Not Manage One-Time Migrations

Compose supports `service_completed_successfully` for one-shot startup dependencies where supported, letting apps wait for an init job to exit 0. You still must manage concurrent deployments, schema locks, idempotency, and retries. DB `depends_on: service_healthy` **never** replaces migration jobs.

### 10.4. Separate Runtime Roles from Migration Roles

A runtime API usually only reads/writes tables in a schema, whereas migrations need `ALTER TABLE`, `CREATE INDEX`, or owner rights. Granting the runtime API user DDL/admin powers increases blast radius if the API is compromised.

Separate:

- Bootstrap/admin role with tightly restricted scope.
- Dedicated migration role scoped to release execution.
- Least-privilege runtime API role.
- Purpose-built backup/read-only/monitoring roles.

Give each role its own secret lifecycle and audit trail; avoid stuffing all passwords into one Compose env file.

## 11. Connection Troubleshooting: DNS, TCP, Auth, or Database?

A container can be `Up` while the database remains unreachable. Follow the real path:

```mermaid
flowchart TD
    A["App cannot query DB"] --> B{"Does DB_HOST point to<br/>the right service/endpoint?"}
    B -- "No" --> C["Fix localhost, service name,<br/>Docker context/network"]
    B -- "Yes" --> D{"Does DNS resolve<br/>db?"}
    D -- "No" --> E["Check Compose networks,<br/>aliases, membership"]
    D -- "Yes" --> F{"Does TCP to db:5432<br/>connect?"}
    F -- "No" --> G["PostgreSQL listener, readiness,<br/>routing/firewall/port"]
    F -- "Yes" --> H{"Do authentication<br/>and pg_hba/TLS pass?"}
    H -- "No" --> I["Role/password/secret file,<br/>TLS/certificates/pg_hba"]
    H -- "Yes" --> J{"Are SQL/schema/grants<br/>valid and data present?"}
    J -- "No" --> K["Migrations, DB name,<br/>volume/cluster, grants"]
    J -- "Yes" --> L["Connection pool, timeouts,<br/>locks, load, app logic"]
    C --> R["Re-verify from the<br/>actual client container"]
    E --> R
    G --> R
    I --> R
    K --> R
    L --> R
```

Do not touch database volumes when evidence points to DNS. Never expose DB ports to the Internet to "fix" communication between containers on the same network.

### 11.1. Symptom and Verification Table

| Symptom | Common Cause | Appropriate Verification |
| --- | --- | --- |
| API uses `localhost:5432` and gets `Connection refused` | Loopback points to API container itself | Use `db:5432` on shared network |
| `could not translate host name "db"` | Different networks, wrong service name, DNS failure | `docker compose config`, `network inspect`, client DNS |
| `pg_isready -h db` reports no response | DB not ready, wrong network, listener/route/firewall | `docker compose ps/logs`, health, `.NetworkSettings.Networks` |
| `db` DNS resolves, TCP times out | Network filtering, host route, service not listening, policy | Check listener and routes from client namespace |
| `connection refused` | PostgreSQL not listening on endpoint/port or rejecting | DB logs, healthcheck, `pg_isready` against right host |
| `password authentication failed` | Wrong password/version or role credential mismatch | Check secret version, role, app config without printing secret |
| `no pg_hba.conf entry` | Source IP, role, database, or TLS mode rejected by policy | PostgreSQL logs/`pg_hba.conf` and TLS config |
| TLS certificate mismatch | Client hostname mismatches SAN or wrong CA trust | Verify CA/server cert, DNS name, `sslmode` |
| `database "labdb" does not exist` | Wrong `POSTGRES_DB`, old cluster, uninitialized/unmigrated | List DBs on actual cluster, check volume mounts |
| `relation "lab_notes" does not exist` | Missing migration, connected to wrong DB or schema | `SELECT current_database(), current_schema()`, migration history |
| `permission denied for table ...` | Runtime role lacks grants | Audit role permissions and schema ownership |
| `remaining connection slots are reserved` | Connection leak or oversized pools | `pg_stat_activity`, connection limits, pool metrics |
| `could not open file ... Permission denied` | Volume owner/UID, SELinux, rootless, mount mode | DB logs, `.Mounts`, host filesystem metadata |
| `No space left on device` | Host volume filesystem or quota exhausted | Host disk usage, Docker volume mount path, PG logs |
| Postgres refuses to start with invalid data dir | Wrong `PGDATA`/mount path or permissions | Major version layout, mount destination, init logs |
| Data looks empty after `up` | Different project name, new volume, or wrong DB name | `compose ls`, `volume ls/inspect`, `.Mounts` |
| Volume remains after `down` | Named volumes have independent lifecycle | `docker volume ls`, understand `down` vs. `down -v` |
| Data vanished after `down -v` | Named volumes deleted on request | Check backups and restore plan; stop pruning |
| Data dir holds PG 17 data while running PG 18 | Major version/path/format mismatch | PostgreSQL upgrade docs, image layout, backups |
| DB healthy while API still errors | Probe checks connection acceptance only; app/migration/auth broken | Run SQL test from app network as real role |
| PostgreSQL slow under heavy load | I/O, checkpoints, locks, WAL, RAM, connection pool | DB/storage/host metrics and query plans |
| `docker compose exec client` fails | Client `sleep` expired and container stopped | `compose ps`, restart/recreate client in project |
| Host cannot reach `localhost:5432` | DB intentionally omits host port publishing | Use `docker compose exec`/client container; publish only if needed |

### 11.2. Low-Risk Diagnostic Workflow

```bash
# Start by confirming context and project.
docker context show
docker compose version
docker compose -p app05_lab -f compose.yaml config
docker compose -p app05_lab -f compose.yaml ps -a

# Inspect DB logs and health without printing credentials.
docker compose -p app05_lab -f compose.yaml logs --tail 100 db
db_id="$(docker compose -p app05_lab -f compose.yaml ps -q db)"
if [ -n "$db_id" ]; then
  docker inspect "$db_id" \
    --format '{{json .State.Health}}'
  docker inspect "$db_id" \
    --format '{{json .Mounts}}'
fi

# Inspect project network and named volumes.
docker network ls --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_lab
```

`docker inspect` and logs can reveal IPs, paths, metadata, or sensitive values—never paste raw output into public tickets. These commands are **mostly read-only**, safe for gathering evidence without mutating DB data.

### 11.3. Separating DNS/TCP from Database Permissions

In order:

```bash
# 1. Is the DB container running and healthy?
docker compose -p app05_lab -f compose.yaml ps

# 2. From the client container, can we reach the network listener?
docker compose -p app05_lab -f compose.yaml \
  exec -T client pg_isready -h db -p 5432 -U labowner -d labdb

# 3. Over the same network, run real SQL with dummy lab credentials:
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1 -tAc "SELECT 1;"'
```

`pg_isready` proves only that the server accepts connections, not that credentials or schemas are valid. `psql SELECT 1` additionally tests **login + SQL execution**. Real business queries also depend on schema objects and grants.

If step (2) fails, troubleshoot networking and listeners first. If (2) passes and (3) fails, check credentials, roles/`pg_hba.conf`/TLS, and database names. If (3) passes while the real API fails, inspect app config, schemas, queries, timeouts, pools, and code.

### 11.4. Distinguishing Docker, PostgreSQL, and Application Logs

| Source | What Question Does It Answer? |
| --- | --- |
| `docker compose ps` | Are containers running, healthy, or exited? |
| `docker compose logs db` | PostgreSQL init/startup, auth failures, checkpoints/logging |
| `docker inspect .State.Health` | How is the healthcheck running and why did it fail? |
| `docker inspect .Mounts` | Is the DB data dir attached to the expected volume/source? |
| `docker volume inspect` | Which volume name, driver, and mountpoint does Docker manage? |
| API application logs | Redacted connection URLs, timeouts, driver errors, migration status |
| PostgreSQL views/metrics | Connections, locks, query latency, replication/WAL/storage |

Log line `database system is ready to accept connections` **does not mean** the API's schema is migrated. Likewise, `docker compose ps` showing `healthy` **does not** prove data survived a project rename.

## 12. Security and Operations for Database Containers

### 12.1. Least Privilege and Attack Surface Reduction

- Place the DB on a **backend network** restricted to services that truly connect to it.
- Do not publish PostgreSQL ports without approved operational need; when needed, restrict host IP, ACLs, and TLS.
- Runtime app roles need least privilege; never use the bootstrap superuser in production.
- Use secret managers or protected secret files; never bake passwords into images, Compose YAML, or Git.
- Restrict Docker API/socket access: anyone controlling a rootful Docker daemon holds host-equivalent power.
- Pin image versions/digests per release policy, verify provenance, scan CVEs, and never blindly `latest`-upgrade DB major versions.
- Run with appropriate permissions (official Postgres images drop privileges via entrypoint); never add `--privileged` to bypass mount errors.

### 12.2. Preserving Data Integrity

- Never let **two independent DB processes** write to the same data directory.
- Never place `PGDATA` on `tmpfs` or ephemeral storage.
- Never blindly `chown`/`chmod` volume permissions without understanding UID/GID, SELinux, and image rules.
- Never disable `fsync` or synchronous durability flags just to boost benchmarks.
- Use PostgreSQL-consistent backups, test restores regularly, and validate RPO/RTO.
- Monitor free disk, I/O latency, WAL growth, checkpoints, replication lag, and locks.
- Use versioned migrations with rollback plans; never wipe volumes to reset schemas in production.

### 12.3. Monitoring Database Resources

```bash
# Container CPU/memory/network I/O:
docker compose -p app05_lab -f compose.yaml ps
docker stats --no-stream

# Volume metadata; DOES NOT show backups or usable disk quotas.
docker volume inspect app05_lab_dbdata
```

`docker stats` reports container runtime metrics but **does not replace** volume disk capacity/latency monitoring or PostgreSQL telemetry. For production data, monitor the backing host/VM/storage filesystem directly.

Inside PostgreSQL, inspect `pg_stat_activity`, `pg_stat_database`, `pg_stat_bgwriter`, and dedicated metrics exporters. Check view schemas against your exact PostgreSQL version instead of copying queries blindly from older versions.

### 12.4. A Compose Project Is Not a Complete Security Boundary

Dedicated project names isolate default containers, networks, and volumes, yet **the host, Docker daemon, published ports, bind mounts, and external volumes can still be shared**. An attacker with Docker socket or host root access crosses Compose boundaries trivially. Separate sensitive dev, staging, and prod tiers at the host/daemon, IAM, secrets, and storage layers.

### 12.5. Databases Are Stateful—Do Not Scale Them Like Web Services

`docker compose up --scale db=3` **does not create PostgreSQL replication** or sharding. Sharing one volume risks corruption; using separate volumes creates **three unrelated data clusters** unless proper replication is configured. HA Postgres requires designed primary/standby replication, leader election, WAL streaming, failover, and fencing, or a managed database.

Conversely, stateless APIs scale across replicas easily, provided **connection pooling**, session state, migrations, and load balancing are handled. "Scaling containers" is not "scaling data consistency."

## 13. Lab B — Distinguishing the Writable Layer from a Named Volume

This exercise uses a **BusyBox container without a database** to avoid intentionally corrupting PostgreSQL. It proves files written only to the writable layer belong to **one container instance**, while named volumes have an independent lifecycle.

### 13.1. Testing a Writable-Layer-Only File

On the lab daemon, ensure `app05-layer-demo` does not exist:

```bash
docker ps -a --filter name=app05-layer-demo
```

Then run:

```bash
docker run -d --name app05-layer-demo \
  busybox:1.36 sh -c \
  'printf "only-in-container-layer\n" > /tmp/layer-marker; sleep 3600'

docker exec app05-layer-demo cat /tmp/layer-marker

# Stopping and starting the SAME container usually retains writable-layer files.
docker stop app05-layer-demo
docker start app05-layer-demo
docker exec app05-layer-demo cat /tmp/layer-marker
```

Expected: `/tmp/layer-marker` persists across **stop/start of the same container** (assuming your environment does not mount tmpfs over `/tmp` by default).

Remove the demo container (only after verifying ownership):

```bash
docker rm -f app05-layer-demo
```

When starting a **new** container from `busybox:1.36`, `layer-marker` is not in the image and **does not exist**:

```bash
docker run --rm busybox:1.36 sh -c \
  'if test -e /tmp/layer-marker; then echo "UNEXPECTED"; else echo "EXPECTED: no old writable layer file"; fi'
```

Notice that `docker restart` did not wipe data; **removing the container and creating a new container** left the old writable layer behind.

### 13.2. Contrasting with the PostgreSQL Volume Lab

In Lab A, `dbdata` survived removing `db` and `client` via `docker compose down`. Running `up` again with the same project name and volume key reattached **the same volume**, keeping the SQL row intact—the fundamental difference from writable-layer files.

However, deleting a named volume via `down -v`, `volume rm`, or storage pruning still destroys it. **"Persistent" never means "indestructible."**

## 14. Checklist for Containerizing Stateful Applications with Compose

Every row needs **verified evidence**, not merely a YAML stanza:

| Area | Check Question | Evidence |
| --- | --- | --- |
| Docker daemon | Is CLI targeting the right host/environment? | `docker context show`, `docker version` |
| Compose project | Do effective `-p`/`name:` match existing storage? | `docker compose config`, `ls`, resource labels |
| Image | Are image tag/digest and major DB version approved? | `docker image inspect`, release metadata |
| Network | Do API and DB share the required network with working service DNS? | Compose `networks`, `network inspect`, client DNS |
| Port | Does API target **container port** `5432` rather than host port? | `DB_HOST`, `DB_PORT`, `pg_isready` from client |
| Ingress | Was `5432` accidentally exposed to host/Internet? | Compose `ports`, `docker port`, firewall rules |
| Credentials | Are passwords absent from images, Git, and logs? | Secret scans, Compose secrets, controlled runtime inspect |
| DB roles | Does app use a least-privilege role separate from admin/migration? | Grants and role audit |
| Start readiness | Are DB healthchecks and app startup waits configured properly? | `.State.Health`, `depends_on`, SQL tests |
| Runtime resilience | Does app implement reconnect, backoff, and bounded timeouts? | Controlled failover/restart tests |
| Data directory | Do `PGDATA` and mount path match the DB image version? | Image docs + `.Mounts` |
| Persistent storage | Is DB data dir on a durable named volume or compliant bind mount? | `docker volume inspect`, container mounts |
| Volume ownership | Are UID/GID, SELinux, quotas, and host paths valid? | Logs, filesystem metadata, storage checks |
| Isolation | Does each project truly get its own volume without unintended sharing? | Labels, `external`/`name:` review |
| Migrations | Are schema upgrades versioned, idempotent, and properly permissioned? | Migration history, CI verification |
| Backup | Are consistent logical/physical backups encrypted and stored off-host? | Backup inventory and restore report |
| Restore | Has a restore drill succeeded within target RTO in an isolated DB? | Restore rehearsal and SQL verification |
| Capacity | Are alerts configured for disk, WAL growth, connections, and latency? | Metrics and alert policies |
| Upgrade | Is there a dedicated major-version upgrade and rollback plan? | Change plan, backups, compatibility tests |
| Cleanup | Are `down -v`/prune blocked against live DBs needing retention? | Dry-run project/volume ownership review |

### 14.1. Repeatable Deployment Workflow

```text
1. Verify Docker daemon + project name + Compose file set.
2. Verify image versions, credentials, networks, and volume mounts.
3. Back up DB / verify recovery point before any migration.
4. Validate Compose model and ownership of existing networks/volumes.
5. Apply controlled schema migrations (when required).
6. Run docker compose up per release plan; wait for DB/app readiness.
7. Test SQL from the application network using the app role.
8. Run end-to-end API requests through the real ingress path.
9. Monitor connection errors, 5xx responses, locks, disk/WAL, and pool saturation.
10. If rolling back, preserve data volumes and follow the data compatibility plan.
```

In production, never treat `docker compose up -d` returning exit 0 as proof that live requests work. Verify **app → DB → query → response** from real request origins alongside data durability and recovery evidence.

### 14.2. When Should You Avoid Self-Managing a Database in Compose?

Compose describes multi-container stacks on a single Docker Engine well for local dev, integration tests, and certain controlled single-host deployments. Yet if you need **multi-zone HA, automated failover, point-in-time recovery, managed patching, KMS key governance, or strict RPO/RTO**, a managed database or dedicated DB platform is usually better suited.

In that model, your API still runs in Docker/Compose while `DB_HOST` points to an **external database endpoint** with proper DNS, TLS, IAM/ACLs, and retries. The principle "keep data outside the container writable layer" still holds—the **data plane** is simply delegated to a specialized system.

## 15. Practice Exercises and Self-Check Questions

### Exercise A — `localhost` Bug Between Two Containers

An API and PostgreSQL share Compose network `backend`. The API configures:

```yaml
environment:
  DB_HOST: localhost
  DB_PORT: "5432"
```

Explain why the API client cannot connect using this configuration alone. What should `DB_HOST` change to? Does the DB need `ports: ["5432:5432"]` for the API to connect? Name **two tests** separating DNS issues from authentication failures.

*Hint:* `localhost` points to the API container itself; use service name `db` and **container port 5432** on the shared network. `pg_isready -h db` checks connection acceptance, while `psql SELECT 1` additionally tests auth and SQL execution.

### Exercise B — Container Running While Database Not Ready

The database needs 35 seconds for WAL recovery after restart; the API starts 2 seconds later using short-form `depends_on`.

1. What does short-form `depends_on` guarantee, and what does it not guarantee?
2. How do a `pg_isready` healthcheck plus `condition: service_healthy` help?
3. Why must the API still implement retry/backoff if the DB drops 10 minutes later?
4. When should API liveness differ from API readiness?
5. Does `restart: unless-stopped` fix a wrong DB password?

### Exercise C — Selecting Persistent Storage

Evaluate four places to store PostgreSQL's data directory:

1. No volume declared; all files stay in the writable layer (assuming no image `VOLUME`).
2. Named volume `dbdata`.
3. Bind mount `/srv/postgres/data` on a compliant filesystem with proper permissions.
4. `tmpfs` mount at the data directory.

Compare `docker rm` behavior, host-failure risk, permissions, backups, and performance. Which options are **unsuitable** for durable persistence? Why doesn't picking a named volume **automatically protect** against host disk failure?

### Exercise D — Why `down` and `down -v` Differ

An app defines:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
volumes:
  dbdata: {}
```

Answer:

- If you run `docker compose down` then `up` with **the same project name**, what happens to the named volume?
- What happens if you run `down -v`?
- If you switch from `-p shop_dev` to `-p shop_test`, does data migrate automatically?
- Which **read-only** commands show which volume the DB is actually using?
- Why avoid `docker volume prune` while investigating "missing" data?

### Exercise E — Initialization Variables Do Not Rerun

A database was initialized with `POSTGRES_USER=labowner` and `POSTGRES_DB=labdb`. An operator later edits Compose to `POSTGRES_USER=appuser` and `POSTGRES_DB=appdb` and recreates the container, yet PostgreSQL does not create the new objects.

Explain entrypoint behavior on an already-initialized volume. How do you safely add new roles, schemas, or databases via migrations/DB administration? Why is deleting the volume to "reset" unacceptable in production?

### Exercise F — Real Database Role Separation

In the lab, `POSTGRES_USER=labowner` creates a privileged bootstrap role. A team plans to reuse it in the production API because "it already works."

Propose a split among bootstrap/admin, migration owner, runtime app role, and backup role; explain the blast radius if an API is compromised holding DB superuser credentials. Does delivering the password via Compose secrets change the role's superuser power?

### Exercise G — Verifying Restorable Backups

Operations claims: "Data is in a Docker volume, so we have backups." Counter this:

- How does a volume differ from a backup?
- What does `pg_dump -Fc` provide, and what does it lack compared to physical backups + WAL/PITR?
- Why can `tar`-archiving a live data directory produce corrupt copies?
- What do RPO and RTO mean?
- What steps must a restore rehearsal test to prove recoverability?

### Exercise H — Major Version Image Upgrades

Compose currently uses `postgres:17-alpine` mounted at `/var/lib/postgresql/data`. Someone proposes bumping to `postgres:18` with no other changes.

Draft a preflight plan: check release notes, new mount/`PGDATA` paths, data format compatibility, backup/restore and upgrade procedures, driver/extension versions, rollback, and staging tests. Why can't a database container be upgraded like a stateless API?

### Exercise I — Connection Storms and Resources

An API scales to 12 replicas, each configured with a max pool of 40 connections. Compute the **theoretical maximum** connection count and explain risks to PostgreSQL when replicas restart simultaneously. Outline mitigation strategies: pool caps, timeouts, exponential backoff + jitter, PgBouncer, monitoring, and failover handling. Why doesn't `pg_isready` returning healthy guarantee enough slots for all replicas?

### Exercise J — Multi-Host Deployment

A team deploys Compose project `shop_prod` onto two separate Docker hosts using the same volume key `dbdata`, believing identical project and volume names share data across hosts.

Explain why `local` volumes are **scoped to one Docker daemon/host** and do not replicate. Propose realistic alternatives: managed DB, PostgreSQL replication, replication-capable storage drivers with consistency guarantees, and backup/restore. Why must two primary servers never mount the same PostgreSQL data directory simultaneously?

### Exercise K — Investigating "Lost Data" After Deploy

After a deploy, the API no longer sees older rows. Facts:

```text
Before:
  docker compose -p shop_prod up -d
  volume: shop_prod_dbdata

After:
  docker compose -p shop-production up -d
  volume: shop-production_dbdata
```

Outline a **non-destructive** investigation plan to locate the original volume: check context, project names, resource labels, mount destinations, and database identity. Why avoid restoring onto the new volume, deleting the old volume, or rotating secrets before confirming which cluster is active?

### Exercise L — Designing a Responsible Production Application

Sketch an API + PostgreSQL stack with:

- API on frontend/backend networks; DB on backend only.
- No published DB host port without real operational need.
- DB data on backed-up storage with tested restores.
- Role-scoped secrets and validated TLS certificates on connections.
- Least-privilege DB runtime role and dedicated migration job.
- Health/readiness, retry/backoff, and bounded connection pools.
- Versioned DB upgrades/schemas, RPO/RTO, and monitoring.

Identify which pieces **Compose handles itself** versus what **requires external services/processes** such as KMS, DB backups, replication, firewalls, cloud IAM, and load balancers.

### Self-Assessment Matrix

| Competency | Passing Evidence |
| --- | --- |
| Networking | From a client on the Compose network, reach `db:5432` and run `SELECT 1` |
| Namespaces | Explain why `localhost` inside the API is not the DB |
| Ports | Know container-to-container traffic needs no `-p` |
| Readiness | Use healthchecks/`service_healthy` while still implementing runtime reconnect |
| Storage | Distinguish writable layer, named volume, bind mount, and tmpfs |
| Persistence | Insert a row, run `down` without `-v`, run `up` again, and read the row back |
| Project identity | Avoid accidental `-p`/volume renames pointing apps to empty clusters |
| Initialization | Understand `POSTGRES_*` and init scripts run primarily on empty data dirs |
| Security | Never run apps as DB superuser or expose DB ports unnecessarily |
| Backup | Take a logical dump and test restoring into an isolated DB |
| Upgrade | Know major DB upgrades require data migration beyond API recreation |
| Troubleshooting | Isolate DNS, TCP, auth, SQL, mounts, and capacity from evidence |

## 16. Conclusion

**Containerizing database-backed applications** requires solving both **connectivity** and **data lifecycle**. Inside a Compose network, APIs connect via service name `db` and **container port `5432`**, never API `localhost` and without needing host port publishing. `depends_on: service_healthy` mitigates startup races, yet cannot replace runtime retry/backoff, DB privilege controls, or monitoring.

On the storage side, PostgreSQL's data directory belongs in a **named volume or bind mount built for persistence**, never the container writable layer. Volumes let data survive `docker compose down` and recreation under the same project and mount, yet **do not protect against host/disk failure, accidental deletion, erroneous SQL, bad migrations, or security breaches**. Consistent backups, restore drills, RPO/RTO, lifecycle governance, and major-version upgrades remain distinct operational responsibilities.

A dependable architecture links **Docker service DNS → PostgreSQL TCP/auth/TLS → database schemas/queries → persistent storage → backup/recovery**, backed by least-privilege roles, versioned config, and verification from real request origins. That is the line between "a container that runs" and "a stateful system you can operate, upgrade, and recover."

## References

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network namespaces, embedded DNS, published host ports.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and service discovery.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, default networks, and container recreation.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `depends_on`, healthchecks, `ports`, `secrets`, mounts, restart policies.
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `service_healthy` and startup ordering limits.
- [Docker Docs — Persist data in containers](https://docs.docker.com/get-started/docker-concepts/running-containers/persisting-container-data/): writable layers and persistent storage.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, mount semantics, lifecycle.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, mount behavior, portability.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): top-level volume config, naming, external resources.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): secret file delivery, scope, `_FILE` conventions, security limits.
- [Docker Official Image — PostgreSQL](https://hub.docker.com/_/postgres): image config, environment init, major-version data mount paths.
- [docker-library/postgres — Official Image source and documentation](https://github.com/docker-library/docs/blob/master/postgres/README.md): entrypoint init scripts, `PGDATA`, ownership, environment variables.
- [PostgreSQL 17 Documentation — Backup and Restore](https://www.postgresql.org/docs/17/backup.html): logical/physical backups, WAL, recovery.
- [PostgreSQL 17 Documentation — pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html): logical backups, consistency, formats.
- [PostgreSQL 17 Documentation — pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html): restoring custom-format dumps.
- [PostgreSQL 17 Documentation — Upgrading a PostgreSQL Cluster](https://www.postgresql.org/docs/17/upgrading.html): major upgrades and data compatibility.
- [PostgreSQL 17 Documentation — Client Authentication](https://www.postgresql.org/docs/17/client-authentication.html): `pg_hba.conf`, auth methods.
- [PostgreSQL 17 Documentation — SSL Support](https://www.postgresql.org/docs/17/ssl-tcp.html): TLS on client/server connections.
- [PostgreSQL 17 Documentation — Database Roles](https://www.postgresql.org/docs/17/user-manag.html): users, roles, privileges.
