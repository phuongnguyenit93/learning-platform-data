# Updating Individual Services and Assessing Dependency Impact

In a Docker Compose application, multiple services run together without sharing the same lifecycle. A minor API change can drop worker connections for several seconds; a database upgrade can require backward-compatible migrations; updating a proxy can briefly disrupt in-flight requests. Restarting the entire stack after every edit easily causes unnecessary downtime and data incidents.

Docker Compose lets you target **one or more specific services** across many operations such as `build`, `pull`, `up`, `logs`, `stop`, and `restart`. However, **targeting one service does not mean all of its dependencies and consumers are unaffected**. Distinguish two types of impact:

- **Control-plane impact:** Which containers Compose recreates, starts, stops, or updates according to the command, `depends_on`, and configuration.
- **Data-plane impact:** How open TCP connections, DNS, transactions, queues, caches, stored data, and user traffic are affected.

This lesson belongs to the **Compose Operations** chapter, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Its goal is to perform controlled single-service updates, measure impacts on dependent services, distinguish `restart` from `recreate`, preserve volumes, and recognize when migrations, rollbacks, or a dedicated orchestrator are needed.

## 1. Dependency Model: Updating One Service Is More Than Swapping One Container

Consider an application with:

- `db`: Redis holding sample data.
- `api`: API reading Redis and serving HTTP.
- `consumer`: application calling the API periodically.

~~~mermaid
flowchart LR
    USER["External client"] -->|"Published host port"| API["api"]
    CON["consumer"] -->|"HTTP api:8000"| API
    API -->|"Redis db:6379"| DB[("db")]
    DB --> VOL[("Named volume<br/>redis_data")]
~~~

Dependencies must be evaluated in both directions:

| When You Change | Potentially Affected Components | Impact Type |
| --- | --- | --- |
| `consumer` | Primarily the consumer and jobs/queues it processes | Paused processing, duplicate tasks on retry |
| `api` | Consumer and external clients | Dropped connections, failed requests, new container DNS/IP |
| `db` | API, and indirectly consumer and clients | Timeouts, broken connection pools, transaction/cache changes |
| `backend` network | Every service attached to that network | Connectivity, IP addresses, routing, DNS |
| `redis_data` volume | Services using the data or DB | Data loss / schema incompatibility on improper operations |
| Shared config/secret | Services receiving that file | Needs reload, recreate, or coordinated rotation |
| Reused image tag | Subsequent pulls/recreates | May pick up a new artifact even if the tag string is unchanged |

**Direct links in `depends_on` do not always reflect every business dependency.** A service without `depends_on` can still call the API over the network or via a queue. When assessing blast radius, combine the **Compose model, network diagram, live traffic, and data**.

### 1.1. Questions Before Modifying a Service

1. Which **Docker context, Compose project, profiles, and configuration files** are you operating on?
2. Does the updated service use a **registry image** or an **image built from source**?
3. Is the change code/image, environment/command, mounts, ports, healthcheck, networking, or secrets/configs?
4. Which services call this service directly or indirectly?
5. Do clients implement retry/reconnect, backoff, and timeouts?
6. Are there **persistent volumes** or migrations requiring backups and compatibility checks?
7. Are logs, metrics, healthchecks, smoke tests, and a rollback path ready?
8. Does standalone Compose meet your downtime requirements?

## 2. Compose Operations Commonly Used to Update a Service

| Command | Primary Behavior | Applies New Config/Image to Running Container? |
| --- | --- | --- |
| `docker compose build api` | Builds or rebuilds `api`'s image when `build:` exists | **Not yet**; existing container does not change automatically |
| `docker compose pull api` | Pulls the referenced image for the service | **Not yet**; running container keeps using its creation image |
| `docker compose up -d api` | Creates/starts, can recreate on config/image change; checks dependencies by default | **Potentially**, depending on model and service state |
| `docker compose up -d --no-deps api` | Updates `api` without starting `api`'s dependency services | **Yes**, if recreation is needed |
| `docker compose up -d --no-deps --build api` | Builds before starting/updating `api` | **Yes** for services with valid build config |
| `docker compose up -d --force-recreate api` | Recreates the service even if no changes are detected | **Yes**, disruption may occur |
| `docker compose restart api` | Restarts the existing container | **Does not apply Compose YAML changes** to the old container |
| `docker compose stop api` | Stops the service container | Does not update the model |
| `docker compose start api` | Starts an existing stopped container | Does not create a new container / does not apply new model |
| `docker compose run --rm api COMMAND` | Runs a **one-off container** from the service config | Does not replace the long-lived service; meant for jobs/tests |
| `docker compose down` | Stops and removes project containers/networks | Affects the **entire project**, not a single-service update |

**Note:** `up` can recreate containers when image or configuration changes, and normally preserves mounted volumes per Docker/Compose rules. However, it provides **no zero-downtime guarantee** for a single-replica service.

### 2.1. `docker compose restart` Differs from `docker compose up`

Suppose you edit:

~~~yaml
services:
  api:
    image: example/api:2.0
    environment:
      LOG_LEVEL: warning
~~~

If the `api` container is currently running `example/api:1.0`, calling:

~~~bash
docker compose restart api
~~~

only restarts **the existing container**. It neither swaps the image ID nor updates `LOG_LEVEL` in the container's creation configuration.

To have Compose apply the new model:

~~~bash
docker compose up -d --no-deps api
~~~

Compose reconciles the model/image and recreates the service when appropriate. Afterward, **verify the new container** using `docker inspect`, `docker compose ps`, logs, and smoke tests.

### 2.2. What `--no-deps` Is and Is Not

`--no-deps` in `docker compose up` means **do not start services declared as dependencies of the selected service**.

For example, when `api` depends on `db`:

~~~bash
docker compose up -d --no-deps api
~~~

does not automatically start `db` just because `api` depends on it. This is useful when `db` is already running and you only want to update the API; however, it can cause API startup to **fail** if the database is stopped, unready, or incompatible.

**`--no-deps` does not mean "other services are guaranteed unaffected in connectivity, data, or user impact."** It only restricts part of Compose's control-plane behavior. Moreover, `depends_on.restart` rules and impacts from explicit Compose operations must be evaluated separately against your actual files and Compose version.

### 2.3. Build and Pull Must Match the Image Source

For a service with `build:`:

~~~yaml
services:
  api:
    build: ./api
    image: team/api:local
~~~

the development workflow is typically:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

For a service using a registry image:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.0
~~~

the workflow is typically:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

`registry.example.com` is purely an illustrative address. When using mutable tags, verify the registry digest, artifact source, SBOM/provenance, and release policy. **A successful pull does not mean the running container is already updated.**

## 3. Targeted `up` and Scope of Automatic Changes

Under normal Compose CLI behavior, `docker compose up -d api` can start stopped dependencies and recreate a container when it detects image/config changes. This differs from `up --no-deps api`.

~~~bash
# Can also start required dependencies per model
docker compose up -d api

# Does not start dependencies just because api requires them
docker compose up -d --no-deps api
~~~

Before executing, inspect the **exact final model**:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

If the project uses `-f compose.yaml -f compose.prod.yaml`, `-p project-name`, `--profile`, or `--env-file`, pass **the exact same values** to both `config` and `up`. Passing a different file set or variables can create containers from an unintended configuration.

### 3.1. `--force-recreate` Does Not Mean Only Changed Services Need It

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Use when you genuinely need to recreate `api` even though Compose detects no model/image changes. Effects:

- Old container stops and is replaced by a new container.
- Network endpoint/IP may change.
- Open TCP connections to the old container are dropped.
- Data in the writable layer is not durable storage across recreation.
- Named volumes are normally reattached, though you should verify source and target.
- **Does not guarantee zero downtime** when the service has a single container.

The opposite option `--no-recreate` prevents recreating existing containers even if the model/image differs. Avoid it during releases meant to apply new configuration, lest you assume `up` updated them.

### 3.2. `--renew-anon-volumes` and Data Risk

`up` supports `-V` / `--renew-anon-volumes` to **recreate anonymous volumes** instead of carrying over data from the previous container's volume. This can destroy data you actually needed.

**Named volumes** such as `db_data:/var/lib/...` have an independent lifecycle and are normally reused. Still, verify actual mounts, because an image can declare `VOLUME` and create unexpected anonymous volumes.

Never run `docker compose down -v`, `docker volume prune`, or `up -V` as a "clean update" on stacks holding real data.

## 4. Declared Dependencies: What Does `depends_on` Say?

Compose can declare:

~~~yaml
services:
  db:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

`depends_on` helps Compose order and evaluate **startup and shutdown sequencing** for operations it manages. Common conditions:

| Condition | Primary Meaning | What Is Not Guaranteed |
| --- | --- | --- |
| `service_started` | Dependency has been started | Application is actually ready |
| `service_healthy` | Waits for dependency with healthcheck to report healthy as supported | Stays healthy afterward |
| `service_completed_successfully` | Waits for dependent job to exit successfully | Automatic once-only migration across all deployments |

**`depends_on` does not turn an application into a resilient distributed system.** After startup, the DB can still crash, the network can still drop, and the API must still handle reconnects and timeouts.

### 4.1. `depends_on.restart: true` Is a Special Case

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

Per Compose documentation, when **Compose directly performs certain update/restart operations on `db`**, dependent `api` can be restarted via `depends_on.restart: true` to re-establish connections.

This **differs** from:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

which is the **container restart policy** tied to PID 1's lifecycle.

**Do not confuse the two features**:

- `depends_on.restart: true` applies to explicit Compose operations and requires a supporting Compose version.
- Service-level `restart: unless-stopped` governs container lifecycle.
- Neither field causes standalone Docker Engine to restart an **unhealthy** container purely due to a failing healthcheck.
- A runtime auto-restart of a crashed container **does not automatically mean** dependent services are restarted by Compose via `depends_on.restart`.

Therefore, before targeting **only one service**, check whether other services declare `depends_on.restart: true`, then watch `docker compose ps` and actual events.

### 4.2. The Dependency Graph Provides No Traffic Draining Policy

Even when API waits for DB health at startup, Compose **does not drain in-flight requests, guarantee transactions complete, reset connection pools, or run compatible migrations**. Those responsibilities belong to the application, gateway, orchestrator, and operational procedures.

If an API serves real users with one replica, recreation causes downtime. When uninterrupted service is required, consider blue/green deployments, multiple instances behind a load balancer, or an orchestrator with rolling updates and traffic management.

## 5. Real Dependencies: Assessing Downstream and Upstream Impact

Graphs are often drawn from **consumer to provider**:

~~~text
consumer → api → db
~~~

Yet when updating `api`, impact can ripple **back to the consumer**:

~~~mermaid
flowchart LR
    API["api gets recreated"] --> NET["Old connections closed<br/>Container IP may change"]
    NET --> CON["consumer sees errors/timeouts"]
    CON --> RETRY["Fresh DNS lookup<br/>retry/backoff"]
    RETRY --> RECOVER["Recovers once API is ready"]
~~~

Evaluate using this table:

| Item | If Provider Is Updated | Needed on Consumer Side |
| --- | --- | --- |
| TCP/HTTP keep-alive | Old connections may reset | Bounded retries with timeouts, open new connections |
| Docker DNS | Service name stays, container IP may change | Re-resolve DNS, avoid long IP caching |
| gRPC/WebSocket | Long-lived streams drop | Reconnect, resume if supported by app |
| Redis/DB connections | Connection pools break when DB restarts | Detect stale connections, retry, ensure transaction safety |
| Queue jobs | In-flight jobs may be interrupted | Ack at the right time, idempotency, deduplication |
| Migration/schema | Old and new API versions share data | Expand–migrate–contract, compatibility tests |
| Shared volumes | Data-sharing services affected by writes/deletes | Backups, concurrency control, and ownership |
| Secrets/certs | Files/connections may need reloading | Phased rotation, support old/new credentials |
| Metrics/tracing | Brief error spike may appear | Monitor SLOs and tune alerting appropriately |

**Do not assume a stable service name guarantees uninterrupted connections.** DNS locates the new endpoint; open TCP connections to the old container are never migrated automatically to the new container.

## 6. Hands-On Lab: Updating Only the API in a Redis–API–Consumer Stack

This lab demonstrates what Compose handles and what **applications must handle themselves**. It uses Redis for test data, a Python HTTP server built with the standard library, and BusyBox as a consumer—no extra Dockerfile required.

**Prerequisites:**

- Docker Engine running Linux containers and a modern Docker Compose plugin.
- Ability to pull `redis:7-alpine`, `python:3.13-alpine`, and `busybox:1.36`.
- Host TCP port `18093` unused; no existing `compose-rollout-lab` project owned by someone else.
- Run locally/in a lab; never run on production or shared hosts without authorization.
- Uses dummy data; Redis in this example has **no authentication** and is not published to the host.

### 6.1. Create `compose.yaml`

In a dedicated directory named `compose-rollout-lab`, create:

~~~yaml
name: compose-rollout-lab

services:
  db:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks: [backend]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.13-alpine
    environment:
      API_REVISION: "v1"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    try:
                        with socket.create_connection(("db", 6379), timeout=2) as conn:
                            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
                            ok = conn.recv(16).startswith(b"+PONG")
                    except OSError:
                        ok = False
                    status = 200 if ok else 503
                    body = b"ready\n" if ok else b"db unavailable\n"
                elif self.path == "/":
                    status = 200
                    body = (os.environ.get("API_REVISION", "unknown") + "\n").encode()
                else:
                    status = 404
                    body = b"not found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18093:8000"
    networks: [backend]
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  consumer:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        while :; do
          wget -qO- -T 2 http://api:8000/ || true
          sleep 5
        done
    networks: [backend]
    depends_on:
      api:
        condition: service_healthy

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

**How it works:**

- `db` uses named volume `redis_data` to retain data across recreations.
- `api` exposes two endpoints: `/` returns `API_REVISION`, and `/ready` sends `PING` to Redis over a TCP socket and returns HTTP 200/503.
- `consumer` repeatedly calls `http://api:8000/` via Compose network service DNS; the loop uses `wget` and `sleep` so changes are easy to observe.
- `api` waits for `db` healthy at startup; `consumer` waits for `api` healthy. **`depends_on.restart: true` is intentionally omitted** in the lab so you can observe that consumers do not automatically restart when the API updates.
- Only `api` publishes host port `127.0.0.1:18093`; Redis exposes no host port.

**Lab limitations:** Redis has no auth, images use tags instead of pinned digests, the Python API is a practice-only server, and `consumer` ignores HTTP failures. Production requires authentication, TLS, image verification, controlled retries, metrics, and job state handling.

### 6.2. Preflight Before `up`

In the directory containing `compose.yaml`:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config

# Read-only check of existing project metadata; do not delete anything
docker compose ps -a
~~~

If the project name collides with another existing stack, **change `name:` before running**; never use `down` to "clear out" someone else's resources. Ensure port 18093 is free. Remember if the CLI targets a remote Docker context, published ports live on the daemon host, not necessarily your laptop.

### 6.3. Initial Startup and Recording a Baseline

~~~bash
docker compose up -d --wait --wait-timeout 90

docker compose ps
docker compose logs --tail 30 db
docker compose logs --tail 30 api
docker compose logs --tail 30 consumer

curl -fsS http://127.0.0.1:18093/
curl -fsS http://127.0.0.1:18093/ready
~~~

Expected HTTP output:

~~~text
v1
ready
~~~

If your environment/Compose version lacks `--wait` or `--wait-timeout`, run `up -d` then inspect `ps`, health, logs, and retry `curl` once ready. **`--wait` confirms running/healthy per model, without guaranteeing every business flow works.**

Record container IDs of all three services:

~~~bash
docker compose ps -q db
docker compose ps -q api
docker compose ps -q consumer
~~~

In Bash, you can store the baseline:

~~~bash
API_BEFORE="$(docker compose ps -q api)"
CONSUMER_BEFORE="$(docker compose ps -q consumer)"
printf 'api before: %s\nconsumer before: %s\n' "$API_BEFORE" "$CONSUMER_BEFORE"
~~~

No need to write IDs into course files; these are just shell variables in your practice session.

### 6.4. Write Sample Data into the Named Volume

~~~bash
docker compose exec -T db redis-cli SET course:marker preserved
docker compose exec -T db redis-cli GET course:marker
~~~

`GET` should return `preserved`. This verifies that updating **another service** does not accidentally alter Redis or its named volume.

### 6.5. Create `compose.release.yaml` Overriding Only the API

Create a second file alongside `compose.yaml`:

~~~yaml
services:
  api:
    environment:
      API_REVISION: "v2"
~~~

This override changes `API_REVISION` without touching image, volumes, networks, or dependency model. It is enough for Compose to treat `api` as having a config change requiring recreation.

Verify the effective config before deploying:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  config
~~~

Verify `api.environment.API_REVISION` is `v2`, while `db` and `consumer` remain identical to the base file.

### 6.6. Update Only the API

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  up -d --no-deps api
~~~

This is the **central command** of the lesson:

- Compose evaluates `api` and sees `environment` changed.
- The old API container is stopped and recreated to apply the new config.
- `--no-deps` avoids starting `api`'s dependencies, such as `db`, just because `up api` ran.
- Redis still needs to be **running and ready** because the API uses it.
- `consumer` has no dependency-restart rule in the lab, so there is no default "auto-restart consumer when API recreates" behavior.
- Consumer/client connections to the old API can fail briefly; the consumer must detect and reconnect on its own.

Observe:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml ps

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 40 api

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 40 consumer

curl -fsS http://127.0.0.1:18093/
curl -fsS http://127.0.0.1:18093/ready
~~~

Once the new API is ready, output:

~~~text
v2
ready
~~~

Compare container IDs:

~~~bash
API_AFTER="$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)"
CONSUMER_AFTER="$(docker compose -f compose.yaml -f compose.release.yaml ps -q consumer)"
printf 'api after: %s\nconsumer after: %s\n' "$API_AFTER" "$CONSUMER_AFTER"
~~~

Expected in the lab: **`API_AFTER` differs from `API_BEFORE`**, while **`CONSUMER_AFTER` equals `CONSUMER_BEFORE`** unless an external person/system touched the consumer.

Even though the consumer ID didn't change, the consumer app may still have hit transient request errors. This illustrates the difference between **not recreating a container** and **causing zero business impact**.

### 6.7. Cross-Check Image, Config, and Runtime State

~~~bash
docker inspect "$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)" \
  --format 'ID={{.Id}} Started={{.State.StartedAt}} Image={{.Image}}'

docker inspect "$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)" \
  --format 'API_REVISION={{range .Config.Env}}{{println .}}{{end}}'

docker compose -f compose.yaml -f compose.release.yaml images
~~~

Printing all of `.Config.Env` can **expose credentials** in real stacks; use only in secret-free labs. In production, inspect approved config or filter non-sensitive keys rather than dumping the entire environment.

In this lab, the API image digest/ID stays **unchanged** because only runtime environment changed; the **container ID** changed to apply the new config. This confirms image and container have separate lifecycles.

### 6.8. Stop the API and Measure Impact on the Consumer

In the lab you can create a controlled outage:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml stop api

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 30 consumer
~~~

The consumer may log errors when `wget` cannot connect. Yet the consumer process stays running because the loop retries periodically. If a production consumer lacked retries or held stale sockets forever, the outcome would be very different.

Start the previously created API container again:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml start api

curl -fsS http://127.0.0.1:18093/ready
~~~

Here `start` only resumes the existing API container; it **does not recreate and does not read a new config set**. If the API isn't ready immediately, check health/logs and retry.

### 6.9. Updating the DB: Seeing Downstream Dependency Impact

To demonstrate a dependency disruption while preserving test data:

~~~bash
# Check stored value
docker compose -f compose.yaml -f compose.release.yaml \
  exec -T db redis-cli GET course:marker

# Recreate DB container — use ONLY in LAB
docker compose -f compose.yaml -f compose.release.yaml \
  up -d --no-deps --force-recreate db

# Once DB is ready, verify again
docker compose -f compose.yaml -f compose.release.yaml \
  exec -T db redis-cli GET course:marker

curl -fsS http://127.0.0.1:18093/ready
~~~

What to note:

- The DB container is replaced, yet named volume `redis_data` reattaches.
- `course:marker` normally survives a clean DB shutdown and restart thanks to Redis AOF and the volume.
- The API may briefly return `503` on `/ready` while Redis is unreachable; health status can transition across probe cycles.
- The consumer still needs retries because a DB restart indirectly impacts the API.
- **There is no guarantee every app/transaction recovers safely merely because the volume retained data.**

Never run a DB recreate experiment in production "just to see"; verify backups, replication, failover, and downtime plans per your actual database.

### 6.10. Finish the Lab Without Accidentally Deleting Data

After confirming the project name and that containers belong only to the exercise:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml ps
docker compose -f compose.yaml -f compose.release.yaml down
~~~

Normal `down` deletes project containers/networks and **preserves named volume `redis_data`**. To delete dummy data later, verify the physical volume and ownership before a separate deletion step. **Never run `down --volumes` on projects holding important data.**

## 7. Practical Workflow for Services Built from a Dockerfile

The lab used prebuilt images to focus on Compose operations. For apps built from source, follow a similar workflow.

`compose.yaml`:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: organization/api:local
    depends_on:
      db:
        condition: service_healthy
~~~

This is a configuration template without an accompanying Dockerfile/application source. After editing code:

~~~bash
# Step 1: build only api's image
docker compose build api

# Step 2: apply only the api service
docker compose up -d --no-deps api

# Step 3: verify runtime
docker compose ps api
docker compose logs --tail 100 api
~~~

Or:

~~~bash
docker compose up -d --no-deps --build api
~~~

**Note the distinctions:**

- `build` produces a new image without replacing the running container.
- `up` handles recreation when needed.
- `--build` in `up` requests a build before starting.
- Do not assume `build api` builds **all dependent services**; `build` has `--with-dependencies` specifically when building dependencies is desired.
- Never bake secrets into `ARG`/`ENV` or image layers; use BuildKit secret mounts when builds require credentials.
- For multi-platform builds, verify the right builder, platform, and image store before deploying.

### 7.1. A Docker Image Is Not a Container Runtime

For the same service:

~~~text
Before build:    image A → container X
After build:     image B exists; container X still runs image A
After Compose up: image B → container Y
~~~

Therefore, when reporting "deployed," provide evidence that the container actually runs the new image: compare image ID/digest, creation time, container ID, startup logs, and version endpoint response. **Do not rely solely on a "build succeeded" message.**

## 8. Updating Services from a Registry and Artifact Policy

For services with only `image:`, the typical steps are pull then up:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

If a tag like `api:stable` is mutable, the same string reference can point to different manifests over time. For reproducible rollbacks, use immutable artifact identifiers where policy requires, e.g.:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

`REPLACE_WITH_REAL_DIGEST` is a placeholder, not a valid digest. For production releases, record the actual digest and ensure platform compatibility.

Distinguish:

- `docker compose pull api`: downloads the image for the service.
- `docker compose up -d --no-deps api`: updates the container from the current model/image per Compose logic.
- `docker compose images`: lists images/containers per the tool, without proving chain of custody.
- Registry manifest digest, OCI index digest, image configuration ID, and container ID **are not the same identifier**.
- When production images change, check vulnerability scans, SBOM/provenance, and push/pull access controls per policy.

A code/API change can have major business impact even when Docker Engine sees it merely as another image.

## 9. When Should Multiple Services Be Updated Together?

### 9.1. Backward-Compatible Changes

Suppose the API adds an optional response field. If old consumers tolerate unknown fields, you can update the API first, monitor, and then update consumers.

~~~text
Consumer v1 -> API v1 (baseline)
Consumer v1 -> API v2 (compatibility window)
Consumer v2 -> API v2 (complete)
~~~

Test compatibility explicitly. Never assume every new API version is backward-compatible.

### 9.2. Database Migrations: Expand–Migrate–Contract

When a database schema changes:

1. **Expand:** add new columns/tables/indexes while old code continues working.
2. **Migrate:** backfill/sync data with observable progress, lock control, and rollback capability.
3. **Deploy:** update services needing the new schema, preserving a compatibility window.
4. **Contract:** remove/rename old schema elements only after all clients have migrated and backups/rollback plans are validated.

Do not recreate a database container and treat that as a migration; storage volumes preserve data yet **do not solve schema compatibility**. Migration scripts require once-only/idempotency controls and scoped permissions—never run them repeatedly unchecked.

### 9.3. Secret Rotation and Network/Config Changes

When rotating shared credentials between API and DB, you may need **two-phase rotation** (server accepts both old and new temporarily, clients switch over, finally revoke old). Updating only the API before the DB accepts the new credential breaks API connectivity.

Changing networks, hostnames, ports, or secret paths can also force multiple services to recreate or reload. Inspect the **effective Compose model** for every affected service, not only the one you plan to edit.

### 9.4. When Is Group Updating Better?

Perform a controlled multi-service update if:

- A breaking contract change allows no safe transition window.
- Coordinated config/protocol/secret changes span multiple services.
- A network topology change alters endpoints for a whole group.
- Migrations and traffic draining are tightly coupled.
- A service strictly requires a matching dependency version.

Even then, updating multiple services together does not automatically guarantee consistency, rollback, or zero downtime. Clear choreography and per-step verification remain essential.

## 10. Observing a Successful Update: What Evidence Counts?

### 10.1. Three Verification Tiers

| Tier | Check | What to Inspect |
| --- | --- | --- |
| **Compose model** | `docker compose config` | Image, non-secret env, ports, mounts, networks, `depends_on` correct |
| **Runtime objects** | `docker compose ps`, `docker inspect` | Container ID/image ID, `StartedAt`, `State`, `Mounts`, networks |
| **Application** | Healthchecks, logs, metrics, smoke tests | Readiness, version endpoint, request errors, latency, job lag |

A zero exit code from `up -d` **does not prove a business-level release succeeded**.

### 10.2. Post-Update Read Commands

~~~bash
docker compose config --quiet
docker compose ps --all

# Inspect fresh logs for each service
docker compose logs --tail 100 api
docker compose logs --tail 100 consumer

# Inspect health/resource state
docker compose ps
docker compose top api

# Confirm new container ID
docker compose ps -q api

# Verify exact service version
curl -fsS http://127.0.0.1:18093/
~~~

Note: run these commands inside the right project and pass the exact same flags used during the update. When using multiple Compose files, pass the full `-f` list in every command; concise examples omit repetition for readability.

### 10.3. Events and Observation Windows

~~~bash
docker compose events
~~~

`events` streams live events until stopped by the operator, showing containers created, stopped, started, or changing health status. Do not run it unbounded in CI: use timeouts or structured log collection.

Alongside Compose events, collect before/after metrics:

- HTTP p95/p99, error rate, connection resets, and retry rate.
- Throughput, queue backlog, duplicate/failed job counts.
- DB connections, transaction errors, replication lag where applicable.
- CPU throttling, memory/OOM, disk I/O, and volume capacity.
- Outage duration, recovery time, and number of affected users.

A consumer that reconnects quickly may not need recreation, yet must still be observed. A consumer that **does not auto-reconnect** may require an intentional restart after API/DB updates to drop stale connection pools.

## 11. Healthchecks, Readiness, and Limits of Standalone Compose

### 11.1. Healthchecks Do Not Self-Heal

In standalone Docker Engine, healthchecks only update status to `starting`, `healthy`, or `unhealthy` when configured. An `unhealthy` container **does not automatically restart solely because of healthcheck failure**, even with `restart: always` or `restart: unless-stopped`.

If health-based self-healing is needed, implement application logic, a controlled watchdog, or an appropriate orchestrator. Do not write an infinite script running `docker compose restart` on every unhealthy probe without backoff or distinguishing dependency failures.

### 11.2. Compose `--wait` Is Helpful Yet Bounded

~~~bash
docker compose up -d --wait --wait-timeout 90
~~~

This waits for services to reach `running` or `healthy` per healthchecks and CLI implementation. However:

- Healthchecks may only hit localhost without testing the real client path.
- A service can become healthy and turn unhealthy moments later.
- Containers without a healthcheck may only need to be `running` to satisfy `--wait`.
- A one-time `--wait` does not install a controller to auto-restart or roll back later.

Therefore, run smoke tests from **the perspective of real clients**, with timeouts and assertions on response version, data, and dependencies.

### 11.3. Readiness in Multi-Replica Deployments

Standalone Compose does not provide built-in zero-downtime rolling updates. Updating a single-replica service normally incurs a brief connection drop.

If high availability is required, consider multiple replicas behind a readiness-aware proxy/load balancer, or an orchestrator supporting rollouts, health-based traffic shifting, restart/backoff, and synchronization policies. **Scaling to two containers does not automatically solve session affinity, state, DB migrations, or port publishing.**

## 12. Update Strategy by Risk Level

| Change Level | Examples | Approach |
| --- | --- | --- |
| Minor, backward-compatible | Log message / log level tweak | Update single service, smoke test, monitor |
| Code/image update with stable API contract | Compatible API v1 → v2 | Pull/build + `up` service, watch consumer retries |
| Command/env/healthcheck change | Timeouts, worker count, readiness | Recreate service to apply model; never just `restart` |
| Resource limit change | CPU quota, memory | Verify effective limits and health-timeout risk |
| Network/port change | Service attached to different network, port change | Check routing, DNS, firewall, and inter-service connectivity |
| Database minor patch | Compatible DB patch | Back up, check compatibility, follow DB restart procedure |
| Database major/schema change | Migrations | Data plan, dedicated runbook/rollback |
| Credential/secret change | Credential rotation | Multi-step transition, avoid mass connection drops |
| Shared volume/driver change | Storage migration | Backup/restore test, consistency, ownership, downtime plan |
| Breaking API contract | Protocol/schema change | Compatibility window or coordinated rollout |

**No single generic `docker compose up` command replaces impact analysis.** Some changes demand business-level coordination even when only one container is recreated.

## 13. Controlled Rollback

A valid rollback must know **what is being rolled back**: image artifact, Compose config, schema, secrets, or data.

### 13.1. Rolling Back API Version When Only Config Changed

In the lab, to return to `API_REVISION=v1`, reapply the base model:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml up -d --no-deps api

curl -fsS http://127.0.0.1:18093/
~~~

Expect `v1` once the API is ready. **Do not run `docker compose restart api` expecting the environment to revert to v1**, because restart does not re-read creation config.

### 13.2. Rolling Back Images Using Recorded Digests

For production images, record deployed digests and keep artifacts pullable. Rolling back means changing the image reference back to the prior artifact and recreating the service, with compatibility checks.

If the v2 image executed a **non-backward-compatible migration** against v1, rolling back the image alone can worsen the outage. Thus **data/schema rollback capability** must be evaluated before rollout—never wait until an incident to ask.

### 13.3. Never Use `down -v` as a Rollback

~~~bash
# DANGEROUS for named volumes holding real data
docker compose down --volumes
~~~

This deletes project-managed volumes per Compose policy; **it does not restore the old image, old schema, or version-matched data**. It can destroy the prerequisites needed to roll back.

A practical rollback policy requires: prior artifacts, prior configs, migration compatibility, tested backups/restores, clear authorization rules, and SLO/incident triggers.

## 14. Avoiding Seemingly Minor Operations with Broad Impact

### 14.1. Compose File Merging and Profiles

Suppose service `api` is configured in `compose.prod.yaml` yet an operator runs:

~~~bash
docker compose -f compose.yaml up -d --no-deps api
~~~

instead of:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  up -d --no-deps api
~~~

The result can **revert env, ports, mounts, or resource limits** even when targeting a single service. In runbooks, **lock the exact set of `-f`, `--env-file`, `-p`, `--profile`, and Docker context** between validation and application.

### 14.2. Wrong Docker Context Host

`docker context show` determines which daemon you act upon. A `docker compose up` can hit a local Docker Desktop VM, staging daemon, or remote production host if context shifted. Identical project names **do not protect against targeting the wrong host**.

Before acting:

~~~bash
docker context show
docker compose ls
docker compose ps
~~~

For remote hosts, host ports, bind mounts, and volume drivers resolve on the daemon host, not your local terminal machine.

### 14.3. Using `docker compose run` Instead of `exec`

`docker compose exec api COMMAND` runs a command **inside an existing service container**.

`docker compose run --rm api COMMAND` creates a **one-off container** from the service config, may start dependencies per flags, and **does not publish service ports by default**. It suits jobs, migrations, and tests, not replacing the live serving API container.

Do not run `run` to "update a service" expecting live API callers to switch to the one-off container.

### 14.4. Restarting a Service Leaves Stale Config

`docker compose restart api` restarts the existing container. If you modified:

- `image`,
- `environment`,
- `ports`,
- `volumes`,
- `networks`,
- `healthcheck`,

then **a simple restart will not recreate the container with the new model**. Use `up` appropriately and verify recreation occurred.

### 14.5. Do Not Pass `--remove-orphans` Carelessly

`docker compose up --remove-orphans` can delete containers belonging to the project that are missing from the currently selected Compose model. If a team splits services across profiles or file sets, a valid container from another file can be flagged as an orphan in the current invocation.

Use it only after inspecting project scope and confirming the exact list of intended services. **Do not turn a single-service update into accidental project-wide cleanup.**

## 15. Security During Individual Service Updates

Changing a service image or config is a **supply-chain and runtime-security change**, not purely an operational action:

- **Artifact provenance:** verify registry, image digest, vulnerability scans, and SBOM/provenance/signatures per policy.
- **Runtime privileges:** compare `user`, `privileged`, Linux capabilities, security options, and read-only root filesystem before and after.
- **Networking:** verify host published ports, service DNS, and network attachments so DB/admin endpoints are never exposed inadvertently.
- **Mounts and data:** do not introduce Docker socket mounts, private host directories, or extra credentials unless previously approved.
- **Secrets:** check provisioning, rotation windows, and redaction; `docker compose config` can print sensitive env vars.
- **Resources:** when changing CPU/memory limits, evaluate impact on healthchecks, connection timeouts, and latency.
- **Audit:** record who deployed, when, which service, image/config version, and post-deploy verification.
- **Recovery:** tested backups/restores, bounded restart loops, and a rollback plan.

**Never run `docker compose config --environment` or `docker inspect .Config.Env` and paste output publicly when configuration contains secrets.**

## 16. Troubleshooting Single-Service Updates

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `compose build api` succeeds yet API still serves old version | Container wasn't recreated | `up -d --no-deps api`, verify image ID/container ID |
| `compose pull api` succeeds yet callers still hit old code | Old container wasn't recreated | `compose ps`, inspect image ID, roll out service |
| Edited `environment` then `restart api`, nothing changed | Restart does not apply new Compose model | `compose config`, `up -d api`, inspect new container |
| `up -d api` also started DB | Default dependency traversal | Check `depends_on`; pass `--no-deps` when dependency is ready |
| `up --no-deps api` fails when DB is stopped | Did not auto-start dependency | Check `db` readiness and startup order |
| New API container up yet consumer didn't restart | `depends_on` doesn't restart consumers by default | Check `restart: true`, consumer retries/connection pools |
| Consumer restarted after DB update | `depends_on.restart: true` triggered by explicit Compose op | Inspect Compose model and events |
| New container lacks approved env | Mismatched file list, profile, env file, or project | `docker compose config` with identical flags |
| Recreation caused 502/503 for clients | API paused/unready; proxy held stale upstream | Readiness, logs, retries, dynamic discovery |
| API healthy yet consumer requests fail | Internal healthcheck didn't test peer path | Test from consumer network, DNS, TLS/auth |
| Service name stable yet TCP resets occurred | Container IP changed; old connections dropped | Re-resolve DNS, reconnect, bounded retries |
| DB marker gone after update | Wrong mount, different volume, persistence/migration error | `.Mounts`, volume name, DB logs, backups |
| `down -v` caused data loss | Named volumes deleted | Backup/restore; avoid clearing data on updates |
| Healthcheck went unhealthy after lowering CPU limit | Throttling/timeouts under load | `docker stats`, `cpu.stat`, probe timeout |
| Restart loop after deploy | Fatal app exit, missing config/secret, restart policy | Logs, exit code, config, resource metrics |
| One-off `run` works yet main service didn't change | `run` does not update service containers | Build/pull + `up`; distinguish `exec`/`run` |
| `--force-recreate` caused unexpected downtime | Intentionally replaced unchanged containers | Force only when necessary; plan rollout |
| `--remove-orphans` removed another container | Incomplete file list/profiles for project | Review project resources before cleaning up |
| Host port conflict during recreation | Another process/stack holds IP:port | `docker compose ps`, `docker port`, host listeners |
| New image made DB schema incompatible | Release lacked migration plan | Roll back via compatibility/backups, not blind restarts |

### 16.1. Quick Investigation Sequence

~~~bash
# 1. Right Docker Engine and Compose model?
docker context show
docker compose version
docker compose config --quiet
docker compose config --services

# 2. Which containers are running, unhealthy, or restarting?
docker compose ps --all

# 3. Logs/health
docker compose logs --tail 100 api
docker compose logs --tail 100 db
docker compose logs --tail 100 consumer

# 4. Image and container ID
docker compose images
docker compose ps -q api

# 5. Inspect running container metadata
docker inspect "$(docker compose ps -q api)" \
  --format 'Started={{.State.StartedAt}} Image={{.Image}} Status={{.State.Status}}'

# 6. Smoke test from the right client/port
curl -fsS http://127.0.0.1:18093/ready
~~~

These commands are lab templates assuming Bash/Linux/macOS/WSL. For real stacks, substitute services/ports and **pass identical `-f`, `-p`, `--env-file`, and `--profile` flags in every command**.

### 16.2. Diagnostic Flowchart by Change Type

~~~mermaid
flowchart TD
    START["Service update behaves unexpectedly"] --> CFG{"Effective Compose model right?"}
    CFG -->|No| FILE["Check -f order, env, profile, project"]
    CFG -->|Yes| ID{"New container ID/image ID right?"}
    ID -->|No| RECREATE["Pull/build + up service; avoid plain restart"]
    ID -->|Yes| HEALTH{"Container healthy/ready?"}
    HEALTH -->|No| APP["Logs, env, dependencies, resource limits"]
    HEALTH -->|Yes| PEER{"Consumer/client can connect?"}
    PEER -->|No| NET["DNS, IP change, TCP reconnect, firewall"]
    PEER -->|Yes| DATA{"Data/schema/contract compatible?"}
    DATA -->|No| MIGRATE["Compatibility, migration, rollback/restore"]
    DATA -->|Yes| DONE["Collect metrics, record release, monitor"]
~~~

A single outage can involve multiple layers simultaneously. Do not run `--force-recreate` or `down -v` before gathering evidence and understanding consequences.

## 17. Operational Checklist Before, During, and After Updates

### Before Update

- [ ] Verify **Docker context**, Compose project, file list, env sources, and profiles.
- [ ] Identify the modified service/provider and its **direct and indirect** consumers.
- [ ] Confirm target image digest/config revision and approved artifact.
- [ ] Evaluate changing networks, ports, mounts, secrets, and resource limits.
- [ ] Check database compatibility and backup/migration plans.
- [ ] Record baseline health, logs, metrics, request success, and consumer lag.
- [ ] Agree on acceptable outage window and rollback criteria.

### During Update

- [ ] Run `docker compose config --quiet` using **exact deployment inputs**.
- [ ] Pick `build` or `pull` accurately—**never confuse with recreation**.
- [ ] Run `up -d SERVICE` or `up -d --no-deps SERVICE` per actual dependency state.
- [ ] Avoid careless `down --volumes`, `up -V`, or `--remove-orphans`.
- [ ] Record before/after container IDs and image versions.
- [ ] Watch consumer errors, retries, networking, and dependency health.

### After Update

- [ ] API readiness and business endpoints return the expected version.
- [ ] Dependent services **actually function**, not merely show `running`.
- [ ] Volume data remains intact; no schema drift.
- [ ] Error rate, latency, and queue lag return to acceptable levels.
- [ ] Verify post-recreation security posture.
- [ ] Log release notes, artifact digest, and smoke test results.
- [ ] If unsuccessful, perform a controlled rollback and preserve incident evidence.

## 18. Self-Check Questions

1. **Does `docker compose build api` automatically update the running API container?** No; `up` is needed to apply the new image.
2. **Does `docker compose pull api` automatically recreate the API?** No; it only downloads the image.
3. **Why doesn't `docker compose restart api` apply new environment variables?** It restarts the old container rather than creating one from the new Compose model.
4. **What does `docker compose up -d --no-deps api` do?** Updates/creates/starts `api` per model without starting `api`'s dependencies.
5. **Does `--no-deps` guarantee consumers hit no errors while `api` recreates?** No. Clients can still lose connections.
6. **What can `--force-recreate` do even when config hasn't changed?** Stop the old container and create a new one, causing disruption.
7. **Is `--no-recreate` appropriate when rolling out a new image?** Usually not, as it prevents replacing existing containers.
8. **Do named volumes typically survive service recreation?** Yes, when still mounting the same named volume; verify source/driver.
9. **What risk does `--renew-anon-volumes` carry?** Replaces anonymous volumes and loses their previous data.
10. **What does `depends_on.condition: service_healthy` guarantee?** Waits for the dependency to become healthy during corresponding startup, not forever afterward.
11. **How does `depends_on.restart: true` differ from service-level `restart:`?** One triggers on explicit Compose dependency updates/restarts; the other is a container lifecycle policy.
12. **When an API container is recreated, can its IP change while keeping its service name?** Yes.
13. **When the IP changes, do old TCP connections automatically shift to the new container?** No; clients must reconnect/retry.
14. **Does a consumer still `running` prove it was unaffected?** No; it could be logging request errors or stuck with stale connection pools.
15. **Why shouldn't you update a database via recreation without a runbook?** Risk of dropped connections, failed locks/transactions, and data/schema issues.
16. **Is rolling back to v1 image safe after an incompatible migration?** Not guaranteed; requires compatibility and matching data.
17. **Does `docker compose run --rm api COMMAND` replace the serving API container?** No; it creates a one-off container.
18. **Does `docker compose start api` apply new Compose config?** No; it starts an already-created container.
19. **Which command previews the effective model before release?** `docker compose config` with exact `-f`, env, profiles, and project.
20. **Why isn't a `healthy` healthcheck enough to prove a rollout succeeded?** Probes may skip real client paths or business logic.
21. **Must every consumer restart after an API update?** Not by default; depends on reconnect behavior, contract, and policy.
22. **Can rotating an API secret break DB access?** Yes, if the DB doesn't accept the new credential yet; use phased rotation.
23. **When must multiple services be updated together?** When protocol/config/schema changes need coordination, lack backward compatibility, or alter shared dependencies.
24. **Does single-replica Compose provide zero-downtime updates out of the box?** No.
25. **When `up -d --no-deps api` succeeds yet the app fails, what next?** Check image/container IDs, logs, health, dependency connectivity, and smoke tests.
26. **Why record the old image digest before releasing?** To roll back accurately to the exact artifact and avoid mutable tags.
27. **Is `down --volumes` a rollback operation?** No; it can wipe data.
28. **What surprise can `--remove-orphans` cause?** Deleting valid containers omitted from the currently selected file/profile set.
29. **How do you prove the API container recreated while the consumer did not?** Compare before/after container IDs of both and inspect events.
30. **What is the ultimate measure of a successful update?** Correct resources/config **and** callers/consumers continuing smoothly with consistent data and SLO-compliant metrics.

## References

- [Docker Docs – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate, `--no-deps`, `--build`, `--force-recreate`, `--wait`.
- [Docker Docs – Deploying changes with Compose](https://docs.docker.com/compose/how-tos/production/): rebuilding and `up --no-deps -d SERVICE` to update individual services.
- [Docker Docs – docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): building/rebuilding service images, `--with-dependencies`.
- [Docker Docs – docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pulling service images.
- [Docker Docs – docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restarting without applying Compose file changes.
- [Docker Docs – docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers and differences from service containers.
- [Docker Docs – Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, `depends_on.restart: true`.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): service-level restarts, healthchecks, and dependencies.
- [Docker Docs – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): checking effective configuration before rollout.
- [Docker Docs – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): container/network/volume lifecycle.
- [Docker Docs – Container resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory limits and readiness impact.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service names, container IP changes after recreation, and reconnects.

**Mental Model:** **`build` and `pull` prepare images; `up` creates or recreates containers; `restart` only restarts existing containers**. For independent services, `up -d --no-deps SERVICE` limits **Compose's dependency startup actions**, **not application-level impacts**: clients can drop TCP connections, DBs need migrations, and shared volumes need protection. Inspect the **dependency graph, effective config, container/image IDs, health, error rates, retries, and data** before declaring an update successful.
