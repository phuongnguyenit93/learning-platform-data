# Managing Persistent Data Separately by Component

## Objectives and Context

In the **Multi-tier Applications** chapter of the **DEVOPS_DOCKER_COMPOSE** module, an application typically consists of multiple containers with very different responsibilities: a reverse proxy handling HTTP, an API running business logic, PostgreSQL storing records, Redis holding cache entries, and a directory holding user-uploaded files. Docker Compose declares these services, networks, volumes, environment variables, secrets, and healthchecks in a single model.

The core issue: **not every component needs persistent storage, and components that do need persistence should not casually share a single storage area**.

If you mount the same host directory into both the database and the API, or let uploaded files sit only inside a container's writable layer, the system runs into hard-to-spot failures:

- Recreating the API wipes user-uploaded files.
- Resetting Redis to test caching accidentally deletes PostgreSQL transactional data.
- PostgreSQL backups succeed, yet file attachments are lost because they sit in another volume.
- Upgrading a database image fails to check the data directory path.
- Running `down --volumes` to clean up an environment deletes data that needed to be kept.
- Running two copies of the same Compose file with a fixed volume name causes test data to collide with real data.

After this lesson, you will be able to:

1. Classify data by tier: **stateless, durable business data, durable files, rebuildable cache, logs, and secrets**.
2. Design **separate volumes per owner** instead of sharing storage arbitrarily across containers.
3. Distinguish container writable layers, named volumes, bind mounts, anonymous volumes, external volumes, and external storage services.
4. Understand data lifecycles across `stop`, `restart`, `up --force-recreate`, `down`, and `down --volumes`.
5. Stand up a four-service stack (**Nginx gateway → Python API → PostgreSQL + Redis**) with two separate named volumes.
6. Prove via tests that database records and uploaded files survive `recreate`/`down`, while the lab's Redis cache clears on restart.
7. Verify project names, volume paths, write permissions, backups, restores, and cross-tier consistency.
8. Recognize why **a volume is a persistence mechanism, not automatically a backup, replication, or migration strategy**.

**Design principle:** Ask `who owns this data?`, `can this data be rebuilt?`, and `which data must survive if a service is deleted or recreated?` before writing a single line under `volumes:`.

## 1. Think in Data Flows, Not Just a List of Containers

A simple multi-tier architecture:

~~~mermaid
flowchart LR
    U["User"] --> G["gateway / Nginx<br/>holds no business state"]
    G --> A["app / Python API"]
    A --> D["db / PostgreSQL<br/>transactional data"]
    A --> R["cache / Redis<br/>rebuildable data"]
    A --> F["uploads_data<br/>user-submitted files"]
    D --> V["postgres_data<br/>independent named volume"]
~~~

In the diagram, **PostgreSQL** is the authoritative owner of records, the **uploads volume** holds file contents, and **Redis** holds only ephemeral, rebuildable cache entries. The gateway owns no business data.

One Compose project name manages all four services, yet that **does not mean they should share a single volume**.

| Component | Typical data | Must survive recreate? | Suggested storage | What NOT to do |
| --- | --- | --- | --- | --- |
| Gateway / reverse proxy | Routing config, short-lived connection state | No business state needs keeping | Image config or read-only bind/config | Store uploads or DB files in the gateway's writable layer |
| API / worker | Code, config vars, in-memory processing | Code rebuilds; business state must live elsewhere | Image + configs/secrets + DB connection | Hold transactional records in RAM or writable layer |
| Database | Tables, indexes, WAL, metadata | **Yes, mandatory** | Named volume or managed DB storage | Share PGDATA with another container or wipe volumes to fix app bugs |
| File uploads | Images, PDFs, user files | **Yes, unless moved to object storage** | Dedicated named volume, managed bind mount, or object storage | Leave files in `/tmp` or API's ephemeral filesystem |
| Redis cache | Rebuildable keys/TTL/session cache | Depends on business rules | No persistence for pure cache; separate volume if persistence is needed | Use cache as the sole source of critical data |
| Logs / metrics | Request logs, metrics, traces | Separate retention policy | Docker logging driver/collector/monitoring | Treat container logs as data backups |
| Secrets | Passwords, tokens, private keys | Dedicated governance lifecycle | Secret manager or protected Compose secrets | Commit to Git, place in public uploads volume, or log |

**Important caveat:** Redis is not always disposable cache. If you use Redis as a queue, stream, critical session store, or primary datastore, it may **need its own persistence and backups**. In this lab, Redis is intentionally configured as a **rebuildable cache**, not for storing unique data.

## 2. How Docker Storage Layers Differ

### 2.1. Container Writable Layer

When an app runs:

~~~python
with open("/tmp/upload.bin", "wb") as f:
    f.write(b"example")
~~~

and `/tmp` is not backed by a persistent mount, the file goes into the **container's writable layer**. It survives stop/start of the same container, yet **is lost when the container is deleted or recreated**.

This fits temporary scratch data, never user data you need to keep.

A key test question: *If I run `docker compose up -d --force-recreate app`, does this file still exist?* If you aren't sure, your storage design is not explicit enough.

### 2.2. Named Volume

In Compose:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
~~~

`postgres_data` is a **logical volume** name in the model. Docker Engine manages this storage outside the container's writable layer. After replacing the DB container and reattaching the same volume, data **remains intact** as long as the database and data format are compatible.

Named volumes can be reused across multiple `up/down` cycles of the **same project**, though they do not automatically provide backups or replication to other hosts.

### 2.3. Bind Mount

For example:

~~~yaml
services:
  gateway:
    image: nginx:stable-alpine
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
~~~

This is a **bind mount** of a host file supplying Nginx configuration. `:ro` prevents the container from writing into the mount. Relative paths resolve relative to the Compose file's base path.

Bind mounts can also hold business data, but then you must manage host permissions, directory layouts, backups, security, and cross-environment portability yourself. Do not use bind mounts casually where a simple named volume fits the lab.

### 2.4. Anonymous Volume

A volume without an explicit logical name can be created by a mount declaration or an image `VOLUME` directive. It may persist on Docker Engine after certain operations, yet **lacks a stable Compose-project name for clean reuse like a named volume**.

Therefore, data worth keeping should have clear naming and ownership. **Do not rely on anonymous volumes to protect a database** simply because one happens to linger after `down`.

### 2.5. External Volumes and External Storage

An externally created/managed volume can be declared as:

~~~yaml
volumes:
  shared_data:
    external: true
    name: explicitly-managed-volume
~~~

Compose attaches to the existing resource; `down --volumes` **does not delete external volumes** per Compose rules. Still, `external: true` does not mean the volume is backed up, encrypted, or safe for concurrent writes from multiple services.

Beyond Docker volumes, real applications often store files in object storage (S3-compatible or cloud blob storage), databases in managed DB services, or data on centrally managed storage drivers. Compose then manages **clients/configs/networks**, without necessarily owning the data lifecycle.

## 3. Principle of One Owner per Storage Area

Separate storage by **purpose and write authority**:

~~~yaml
volumes:
  postgres_data:
  uploads_data:
~~~

- `db` mounts **`postgres_data`** at the exact PostgreSQL data directory.
- `app` mounts **`uploads_data`** at the application-owned upload directory.
- `gateway` mounts **neither** volume.
- `cache` mounts **neither**; the lab cache is rebuildable.

| Storage area | Valid writer in lab | Valid reader | Backup method | Independent reset? |
| --- | --- | --- | --- | --- |
| `postgres_data` | PostgreSQL process | App via SQL/TCP; never read PGDATA files directly | `pg_dump`, DB-native backup, consistent snapshot | Only when authorized to destroy DB data |
| `uploads_data` | Python API | API; gateway accesses only via HTTP API | Controlled file archive/snapshot | Only when uploaded files have no value |
| Redis RAM | Redis server | API via Redis protocol | No backup needed if rebuildable | Yes, expected on Redis restart |
| `nginx.conf` config | Operator / source control | Nginx read-only | Reviewed Git/release artifacts | Redeploy from trusted source |

A shared network **does not grant direct filesystem write access to another service's volume**. The API talks to PostgreSQL via `db:5432`—**never mount `postgres_data` into `app`** to inspect or edit database files directly. Multiple processes touching PGDATA outside PostgreSQL's own engine can corrupt the database.

### Do Not Share Volumes Just for "Convenience"

An example of what **NOT to do**:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - all_data:/data

  db:
    image: postgres:17-alpine
    volumes:
      - all_data:/var/lib/postgresql/data

volumes:
  all_data:
~~~

When two services mount **the same volume root** at different container paths, they can see and overwrite each other's files. Here, the API could accidentally write into PostgreSQL files, break ownership, and increase data-loss risk.

**Fix:** use separate `postgres_data` and `uploads_data` volumes, or an intentional storage architecture with isolated subpaths and ownership policies. For databases, never share the data directory with a non-database service.

## 4. Matching Storage to Each Tier's Lifecycle

| Command / action | Gateway / App containers | PostgreSQL data on named volume | Files on uploads named volume | Non-persistent cache in lab |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Stopped, containers remain | Preserved | Preserved | RAM lost when cache process stops |
| `docker compose start` | Existing containers resume | Preserved | Preserved | Redis boots with empty cache |
| `docker compose restart app` | App process restarts | DB volume untouched | Uploads preserved | Redis unaffected if not restarted |
| `docker compose up -d --force-recreate app` | New app container | Still on DB service/volume | Reattaches same volume | Unaffected if Redis is not recreated |
| `docker compose down` then `up -d` | New containers | **Named volume preserved** by default | **Named volume preserved** by default | Fresh Redis RAM starts empty |
| `docker compose down --volumes` | Removes containers/networks | **Deletes** DB named volume | **Deletes** uploads named volume | Cache empty as container is removed |
| Changing project name `-p` | Separate container set | Typically **different volume** unless external/fixed name | Typically **different volume** | Independent cache |

**Never run `down --volumes` just to deploy a new API version.** It is a data-destroying operation, not a harmless "clean restart".

### Image Path and Version Considerations

This lab uses `postgres:17-alpine` with `postgres_data:/var/lib/postgresql/data`. Across different **major versions**, default paths/PGDATA or upgrade procedures can change. In particular, PostgreSQL 18+ images adopt different volume conventions that you must check in the specific tag's documentation.

Data inside a volume **does not automatically upgrade its schema or on-disk format** just because you bumped the image tag. You need a dedicated migration/upgrade plan, backups, and restore testing.

## 5. Boundaries to Protect Beyond Volumes

A solid multi-tier design normally looks like:

~~~mermaid
flowchart LR
    H["Host: 127.0.0.1:18241"] --> G["gateway<br/>edge network"]
    G --> A["app<br/>edge + data networks"]
    A --> D["db<br/>data network"]
    A --> C["cache<br/>data network"]
    D --- V["postgres_data"]
    A --- U["uploads_data"]
~~~

Where:

- `gateway` publishes only to the **Docker host's loopback** (for the lab).
- `app` joins both `edge` and `data`, calling `db` and `cache` by **service name**.
- `db` and `cache` sit only on `data` with no host ports published.
- `data` can set `internal: true` to limit default outbound connectivity.
- The PostgreSQL password is supplied via `secrets`, not written directly in YAML.

**Limitation:** `internal: true` is not an absolute security wall. The multi-homed `app` service still has `edge` (non-internal) for potential egress, and Docker Engine/host access must still be governed. Networks also **do not replace** database user policies, file permissions, secrets management, and firewalls.

## 6. Four-Service Lab: DB Data, Uploads, and Cache with Different Lifecycles

The lab creates a small API using **only the Python standard library**. The API invokes the PostgreSQL client `psql` for demo SQL queries and speaks minimal Redis protocol over a raw socket; Nginx reverse-proxies HTTP from host to app. The program **avoids frameworks or connection pools** so it stays obvious where data resides.

**Lab goal:** create a PostgreSQL record, save a small file, and set a cache key; then recreate/stop individual tiers to observe which data survives.

**Prerequisites:** Docker Engine/Desktop, Docker Compose V2, ability to pull `nginx:stable-alpine`, `python:3.12-alpine`, `postgres:17-alpine`, and `redis:7-alpine`; building the app image requires installing the Alpine `postgresql-client` package. TCP port `18241` on the Docker host must be free. Use demo data/passwords only, and never expose this lab publicly to the Internet.

### 6.1. Directory Structure

~~~text
tiered-data-lab/
├── compose.yaml
├── nginx.conf
├── .gitignore
├── .private/
│   └── db_password
├── initdb/
│   └── 01_schema.sql
└── app/
    ├── Dockerfile
    └── app.py
~~~

From the lab root, create directories on a POSIX shell:

~~~bash
mkdir -p .private initdb app
printf '%s\n' 'demo-password-only-never-production' > .private/db_password
~~~

In PowerShell, use an editor to create a UTF-8 file and verify no unexpected whitespace or extra characters are inserted. The demo file in this lesson **is not a production credential**.

`.gitignore`:

~~~gitignore
.private/
.env.local
backups/
~~~

`.gitignore` only reduces accidental commits of untracked files; it **does not purge already-committed secrets** from Git history and does not encrypt files on the host.

### 6.2. SQL Bootstrap: `initdb/01_schema.sql`

~~~sql
CREATE SCHEMA IF NOT EXISTS lab;

CREATE TABLE IF NOT EXISTS lab.notes (
    note_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The official `postgres:17-alpine` image executes supported SQL files in `/docker-entrypoint-initdb.d` **when initializing a brand-new cluster**. Once the named volume already contains a PostgreSQL cluster, modifying this file **does not apply schema changes** to existing data.

In real systems, use versioned migrations instead of editing init scripts and expecting them to re-run on recreate.

### 6.3. Nginx Config: `nginx.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    client_max_body_size 8k;

    location / {
        proxy_pass http://app:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}
~~~

Nginx forwards requests to service name `app` over `edge`. The config file is bind-mounted **read-only**; no named volume is needed for HTTP gateway state.

**Note:** Nginx may cache the resolved upstream IP at startup. In the lab, whenever we recreate `app`, we will also recreate `gateway` so the proxy does not hold an outdated IP. Real systems should configure dynamic DNS re-resolution or service discovery compatible with their chosen proxy.

### 6.4. API Image: `app/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

RUN apk add --no-cache postgresql-client

WORKDIR /opt/demo
COPY app.py /opt/demo/app.py

EXPOSE 8000
CMD ["python", "-u", "/opt/demo/app.py"]
~~~

`postgresql-client` provides `psql`. The API spawns `psql` once per lab query. This approach is **not suited for production** because spawning processes hinders transaction control and connection pooling; real apps should use a PostgreSQL driver with **parameterized queries, pooling, least-privilege DB roles, retries, and transactions**.

### 6.5. Python API: `app/app.py`

~~~python
import os
import socket
import subprocess
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UPLOAD_DIR = Path("/srv/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DB_PASSWORD = Path("/run/secrets/db_password").read_text(
    encoding="utf-8"
).strip()
if not DB_PASSWORD:
    raise RuntimeError("database password is missing")

PGHOST = os.environ.get("PGHOST", "db")
PGUSER = os.environ.get("PGUSER", "labuser")
PGDATABASE = os.environ.get("PGDATABASE", "labdb")
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")


def db_query(sql):
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    result = subprocess.run(
        [
            "psql", "-X", "-w", "-v", "ON_ERROR_STOP=1",
            "-h", PGHOST, "-U", PGUSER, "-d", PGDATABASE,
            "-At", "-c", sql
        ],
        env=env,
        text=True,
        capture_output=True,
        timeout=4,
        check=True,
    )
    return result.stdout.strip()


def redis_command(*parts):
    payload = ("*" + str(len(parts)) + "\r\n").encode()
    for part in parts:
        encoded = part.encode("utf-8")
        payload += (
            b"$" + str(len(encoded)).encode() + b"\r\n"
            + encoded + b"\r\n"
        )

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(payload)
        reader = conn.makefile("rb")
        first = reader.readline()
        if first.startswith(b"+"):
            return first[1:].strip().decode("utf-8")
        if first.startswith(b"$"):
            length = int(first[1:].strip())
            if length < 0:
                return None
            return reader.read(length).decode("utf-8")
        raise OSError("unexpected Redis reply")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not log headers, cookies, or request bodies in the lab.
        pass

    def reply(self, status, message):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, "alive\n")
            return

        try:
            if self.path == "/readyz":
                db_query("SELECT COUNT(*) FROM lab.notes;")
                self.reply(200, "ready\n")
            elif self.path == "/db":
                count = db_query("SELECT COUNT(*) FROM lab.notes;")
                self.reply(200, "notes=" + count + "\n")
            elif self.path == "/uploads":
                count = sum(
                    1 for item in UPLOAD_DIR.glob("*.bin")
                    if item.is_file()
                )
                self.reply(200, "uploads=" + str(count) + "\n")
            elif self.path == "/cache":
                value = redis_command("GET", "demo:marker")
                self.reply(200, "cache=" + (value or "missing") + "\n")
            else:
                self.reply(404, "not-found\n")
        except (OSError, ValueError, subprocess.SubprocessError):
            self.reply(503, "dependency-unavailable\n")

    def do_POST(self):
        try:
            if self.path == "/db":
                # Server-generated UUID; no SQL constructed from request input.
                note_id = str(uuid.uuid4())
                db_query(
                    "INSERT INTO lab.notes (note_id) VALUES "
                    + "('" + note_id + "'::uuid);"
                )
                self.reply(201, "note-created\n")
            elif self.path == "/uploads":
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    self.reply(400, "invalid-length\n")
                    return

                if not 1 <= size <= 4096:
                    self.reply(413, "invalid-size\n")
                    return

                body = self.rfile.read(size)
                if len(body) != size:
                    self.reply(400, "incomplete-body\n")
                    return

                # Server-generated filename; ignore any client-supplied path.
                target = UPLOAD_DIR / (uuid.uuid4().hex + ".bin")
                with target.open("xb") as output:
                    output.write(body)
                self.reply(201, "upload-created\n")
            elif self.path == "/cache":
                redis_command("SET", "demo:marker", "warm")
                self.reply(201, "cache-updated\n")
            else:
                self.reply(404, "not-found\n")
        except (OSError, ValueError, subprocess.SubprocessError):
            self.reply(503, "dependency-unavailable\n")


print("app: HTTP listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Technical notes:

- `POST /db` inserts a row containing only a **server-generated UUID**, never user input in SQL. Still, this is demo code only; production must use **SQL parameter binding** with a proper driver.
- `POST /uploads` caps bodies at **4 KiB**, generates a random server-side filename, and writes to **`/srv/uploads`**. Rejecting client-provided filenames avoids basic path traversal.
- `POST /cache` sets a fixed key `demo:marker` in Redis. This is **rebuildable** data.
- `GET /db`, `GET /uploads`, and `GET /cache` observe each storage layer independently.
- `/healthz` only checks that the process serves HTTP; `/readyz` queries the PostgreSQL table to confirm DB/schema readiness.
- `psql` receives the password via child process **environment**, read from the secret file rather than query strings or CLI args. This is purely illustrative; privileged processes can still inspect environment variables. Production should use a native driver and secure credential handling.
- The code has no authentication, rate limits, cross-DB-and-file transactions, virus scanning, quotas, or backups. **Never use this as a production upload server.**

### 6.6. Creating `compose.yaml` with Per-Service Storage Isolation

~~~yaml
name: tiered-data-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18241:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - edge
    depends_on:
      app:
        condition: service_healthy

  app:
    build:
      context: ./app
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
      REDIS_HOST: cache
    secrets:
      - db_password
    volumes:
      - uploads_data:/srv/uploads
    networks:
      - edge
      - data
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_started
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=2
              )
          except Exception:
              sys.exit(1)
      interval: 10s
      timeout: 3s
      retries: 4
    stop_grace_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    networks:
      - data
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labuser -d labdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 20s

  cache:
    image: redis:7-alpine
    # Pure cache: disable RDB snapshots and AOF.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 4

networks:
  edge:
  data:
    internal: true

volumes:
  postgres_data:
  uploads_data:

secrets:
  db_password:
    file: ./.private/db_password
~~~

Reviewing the storage ownership map:

| Service | Business data mount | Key env / secrets | Networks |
| --- | --- | --- | --- |
| `gateway` | **None**; read-only `nginx.conf` only | Needs no DB password | `edge` |
| `app` | **`uploads_data:/srv/uploads`** | Receives `db_password` for SQL | `edge` + `data` |
| `db` | **`postgres_data:/var/lib/postgresql/data`**, read-only init SQL | Receives same `db_password` | `data` |
| `cache` | **No named volume for cache** | Receives no DB secret | `data` |

**Important:** Sharing the same password secret between `app` and `db` does not mean they share a **data volume**. Secrets are sensitive configuration supplied per service; `postgres_data` and `uploads_data` are separate business storage areas with independent lifecycles.

**Good to know:** The Redis image may declare a `/data` `VOLUME`, causing Docker to create an **anonymous volume** depending on setup. Since both RDB and AOF are disabled here, Redis writes no cache keys there, so `demo:marker` does not survive process restarts.

## 7. Hands-on Verification of Each Data Tier

### Step 1: Validate Config Before Starting

Inside `tiered-data-lab`:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose config
~~~

Confirm:

- Services are `gateway`, `app`, `db`, `cache`.
- There are exactly two **intentional named volumes**: `postgres_data`, `uploads_data`.
- `db` mounts data at `/var/lib/postgresql/data` for **PostgreSQL 17**.
- `app` mounts only upload data, never PGDATA.
- Redis mounts **neither** of those two named volumes.
- Only `gateway` publishes `127.0.0.1:18241`.
- `db` and `cache` publish no host ports.
- `gateway` is only on `edge`; `db` and `cache` are only on `data`.
- `app` spans both networks to connect the tiers.
- The secret file and init script exist at the expected host paths.

A valid `config` does not guarantee the image builds, mount permissions succeed, or the host port is free—those are checked on `up`.

### Step 2: Build and Start the Stack

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 db app gateway cache
~~~

Expected order: Redis starts; PostgreSQL initializes cluster/schema and turns healthy; `app` starts after dependencies; `gateway` waits for `app`'s healthcheck before starting.

Check through the gateway on the **Docker host**:

~~~bash
curl -i http://127.0.0.1:18241/healthz
curl -i http://127.0.0.1:18241/readyz
curl -i http://127.0.0.1:18241/db
curl -i http://127.0.0.1:18241/uploads
curl -i http://127.0.0.1:18241/cache
~~~

With fresh volumes and no data yet:

~~~text
/db       -> notes=0
/uploads  -> uploads=0
/cache    -> cache=missing
~~~

Endpoints return plain text with no JSON or HTTP auth. If you get `503`, check `docker compose ps` and logs to distinguish unready DB, missing schema, or unreachable cache.

### Step 3: Write One Entry at Each Tier

~~~bash
# 1. One transactional record in PostgreSQL
curl -i -X POST http://127.0.0.1:18241/db

# 2. One uploaded file stored on the app's named volume
curl -i -X POST --data-binary 'hello-file'   http://127.0.0.1:18241/uploads

# 3. One intentionally non-durable cache value
curl -i -X POST http://127.0.0.1:18241/cache
~~~

Check again:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Expected output if each `POST` ran **once**:

~~~text
notes=1
uploads=1
cache=warm
~~~

Running `POST` multiple times increments the record/file counts accordingly. The API generates a unique UUID per write. This is **test data**, containing no real user information.

Verify the database directly without mounting PGDATA into `app`:

~~~bash
docker compose exec db psql -U labuser -d labdb -Atc   "SELECT COUNT(*) FROM lab.notes;"
~~~

Expected output: `1`. In the lab, running `psql` inside the PostgreSQL container over the local Unix socket uses the image's default local auth; `app` still connects from another container via TCP with its password.

### Step 4: Inspect Named Volumes and Actual Mounts

List them:

~~~bash
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker compose ps -q db
docker compose ps -q app
~~~

Use the **actual container IDs** from `ps -q` to inspect mounts:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <DB_ID>
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <APP_ID>
~~~

On standard Docker Engine, named volumes take physical names prefixed by project, such as:

~~~text
tiered-data-lab_postgres_data -> /var/lib/postgresql/data
tiered-data-lab_uploads_data  -> /srv/uploads
~~~

Actual host storage paths vary by Docker context/volume driver; never assume data sits under the Compose file's current host directory.

**Check ownership:** `db` mounts only `postgres_data`; `app` mounts only `uploads_data`. Verifying this separation matters more than the names looking similar.

### Step 5: Recreate `app` and `gateway` While Keeping DB and Cache

To prove code/app containers can change without losing data:

~~~bash
docker compose up -d --no-deps --force-recreate app
docker compose up -d --no-deps --force-recreate gateway
docker compose ps
~~~

`--no-deps` prevents `up` from pulling untargeted dependencies into the recreate. `gateway` is recreated after `app` to refresh `app` name resolution if the proxy cached the old IP.

Verify:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Expect:

~~~text
notes=1
uploads=1
cache=warm
~~~

Because:

- PostgreSQL and `postgres_data` were neither recreated nor deleted.
- The new `app` container reattached the **same `uploads_data`**.
- Redis kept running and preserved RAM keys.

If DB or upload counts drop to 0, check the **project name**, volume names, mount targets, and whether `down -v` or another Compose context was used by mistake.

### Step 6: Restart Only Redis to Prove Cache Clears While Durable Data Remains

~~~bash
docker compose restart cache
docker compose ps
curl http://127.0.0.1:18241/cache
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
~~~

The lab's Redis runs with `--save ""` and `--appendonly no`, so `demo:marker` lives solely in RAM and vanishes on Redis restart.

Expected output:

~~~text
cache=missing
notes=1
uploads=1
~~~

If requests arrive too quickly before Redis is ready, `/cache` may briefly return HTTP 503. Check `docker compose ps`/healthcheck and retry once Redis is healthy. **Never delete the PostgreSQL volume to fix a cache connection error.**

Repopulate:

~~~bash
curl -i -X POST http://127.0.0.1:18241/cache
curl http://127.0.0.1:18241/cache
~~~

`cache=warm` returns. That is what **"cache is rebuildable"** means.

### Step 7: `down` the Whole Stack and `up` Again

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker compose up -d
docker compose ps
~~~

`down` removes containers/networks while **preserving named volumes** by default. Verify:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Expected:

~~~text
notes=1
uploads=1
cache=missing
~~~

Interpret this by **storage lifecycle**, not container IDs:

- `db` reuses the existing cluster on `postgres_data`, preserving tables and rows.
- `app` is a new container reattaching `uploads_data`, preserving uploaded files.
- The fresh Redis process starts with empty RAM and no persistence configured.

If you created extra records/files earlier, counts greater than 1 are expected.

### Step 8: What Happens When Intentionally Deleting Named Volumes?

**Only in a lab where you accept losing all data**, run:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

`down --volumes` removes both `postgres_data` and `uploads_data`, not just cache. PostgreSQL initializes a fresh cluster from init SQL, and uploads start with a new empty volume.

After resetting, results return to:

~~~text
notes=0
uploads=0
cache=missing
~~~

**Never run this step on data you need to keep.** It is destructive. It also does not delete `./initdb/01_schema.sql`, `./nginx.conf`, app source, or `.private/db_password` on the host; revoking/deleting credentials requires its own process.

## 8. Persistence Policies Must Match Business Requirements

A component that "holds data" does not automatically require durable storage; a component called "cache" cannot always afford data loss. Classify by real impact:

| Data type | Impact if lost | Appropriate policy |
| --- | --- | --- |
| Payment / order records | Business discrepancy, not easily regenerated | Durable DB, backups, PITR/replication as needed |
| User-uploaded files | Original content lost if client no longer has it | Durable storage, backups, checksums, restore procedure |
| Product price cache derived from DB | Higher latency on cache miss, yet rebuildable | TTL, cache warming, persistence optional |
| Redis queue holding unacked jobs | Lost jobs and processing state | Durable persistence/queue store; idempotency |
| Login sessions stored only in Redis | Users logged out on session loss | Evaluate SLA; may need persistence or stateless sessions |
| Temporary chunk files mid-upload | Client can be asked to retry | Temp storage with quotas and cleanup |
| Incident investigation logs | Missing forensic evidence, compliance violation | Off-container log shipping and retention policy |
| Secrets / tokens | Unauthorized access or inability to recover system | Secret manager, rotation, access controls, never in upload volume |

In production, **RPO** (max acceptable data loss) and **RTO** (max acceptable recovery time) must be defined per data class. PostgreSQL data might require an RPO of minutes, uploads require durable redundancy, while cache may accept an RPO of "total loss".

Never pick volumes merely on "I want files to survive container restarts"; choose the **storage type, backup strategy, retention, and recovery plan** matching the requirement.

## 9. Backing Up Two Places Does Not Guarantee Consistent Restores

When the API updates a PostgreSQL record and writes an uploaded file, you have **two separate persistent storage areas**. They are storage-independent, yet **business-coupled**.

Real-world example:

~~~text
DB:     attachment_id=123, file_path=/srv/uploads/123.pdf
Volume: /srv/uploads/123.pdf
~~~

If the DB backup runs at 10:00 and the uploads volume backup runs at 10:15, writes occurring in between cause:

- The DB referencing files **missing** from the uploads backup.
- The uploads backup holding files **with no matching metadata** in the DB.
- Restores producing "orphan files" or "broken references".

**Separate volumes for proper ownership; do not split business recovery responsibility.**

### 9.1. Minimal Lab Backup Example

From the lab root, create a backups directory:

~~~bash
mkdir -p backups
~~~

To stop the API from writing during a simple lab file snapshot, **quiesce writes briefly**:

~~~bash
docker compose stop gateway app
~~~

The database remains up, so dump schema and data through the DB client:

~~~bash
docker compose exec -T db pg_dump -U labuser -d labdb -Fc   > backups/labdb.dump
~~~

`-T` disables pseudo-TTY for binary output; `-Fc` produces a PostgreSQL custom-format archive. Verify **exit code and file size**; never assume a non-empty file is a valid backup.

For the uploads named volume, confirm the **physical volume name**:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker volume inspect tiered-data-lab_uploads_data
~~~

In a lab with a fixed project name, on a POSIX shell:

~~~bash
docker run --rm   -v tiered-data-lab_uploads_data:/source:ro   -v "$PWD/backups:/backup"   alpine:3.21   tar -czf /backup/uploads.tar.gz -C /source .
~~~

The archive runs inside a helper container mounting uploads **read-only**. Never mount a live PostgreSQL data directory and `tar` it while the DB is writing and call it a consistent database backup.

Start the paused services again:

~~~bash
docker compose start app gateway
docker compose ps
~~~

**This is a lab backup illustration only.** Production requires test-restoring into an isolated environment, off-host storage, encryption, access controls, retention, version compatibility, and DB/file consistency. Stopping the API does not guarantee all writes stopped if workers, schedulers, or other DB clients exist.

### 9.2. When You Need a Real Restore

A sound recovery procedure generally follows these steps:

1. **Identify the exact project, Docker context, volumes, and target data.**
2. Prepare an **isolated restore environment**—never overwrite a live production DB in place.
3. Stand up a compatible PostgreSQL cluster version/extensions, then restore `-Fc` dumps with `pg_restore`; never copy raw PGDATA files across versions carelessly.
4. Restore upload files into a volume/path with proper ownership and permissions.
5. Verify schema, row counts, file existence, checksums, and DB ↔ file referential integrity.
6. Only after verification, switch traffic or proceed with planned release steps.
7. Record restore evidence: timestamps, checksums, and backup access audit.

**An untested backup is not a recovery guarantee.** Local named volumes only keep data on the current Docker host; if that host or volume driver fails, data can still be lost.

## 10. Common Storage Design Mistakes in Multi-Tier Applications

### 10.1. Storing Uploads in the App's Writable Layer

~~~yaml
services:
  app:
    image: example/app:dev
    # Missing volume mount on the app's upload directory.
~~~

If the app writes to `/srv/uploads` without a persistent mount, recreating the container wipes files. **Fix:** mount a dedicated named volume at that path or store uploads in object storage.

### 10.2. Using the Same Named Volume for Database and Uploads

If both `app` and PostgreSQL mount one shared volume, files from both owners overlap in paths and permissions, risking corruption and excessive access. **Fix:** use two separate volumes and have the app access the DB strictly over SQL.

### 10.3. Thinking Top-Level `volumes:` Is Enough

~~~yaml
volumes:
  uploads_data:
~~~

Declaring a logical volume at the top level **does not attach it to any container**. You must also mount it under the target service:

~~~yaml
services:
  app:
    volumes:
      - uploads_data:/srv/uploads

volumes:
  uploads_data:
~~~

Likewise, mounting a volume in Compose does not automatically force the app to write to that directory. Verify both the app's configured path and the runtime mount.

### 10.4. Mounting the Wrong Database Path

For `postgres:17-alpine`, the lab uses `/var/lib/postgresql/data`. Other images/tags may use a different `PGDATA`. Mounting the wrong target causes the database to store data **outside the intended volume**, losing data on recreate or creating unexpected anonymous volumes.

**Fix:** check the image/tag docs, `docker compose config`, `docker inspect .Mounts`, `SHOW data_directory` in PostgreSQL, and your backup/upgrade plan.

### 10.5. Seeing Redis Data "Vanish" and Mounting Redis to the PostgreSQL Volume

Redis and PostgreSQL **cannot share a data directory** to restore caches. If Redis needs durability, configure a **dedicated Redis volume** at its proper path with RDB/AOF enabled per requirements. If Redis is purely a cache, keys disappearing on restart is expected.

### 10.6. Using `docker commit` as a Database Backup

`docker commit` snapshots a container's filesystem layer, **excluding mounted volume data** from a complete backup. Use database backup tools for PostgreSQL and file/object-storage backups for uploads.

### 10.7. Colliding Project Names or Fixed Volume Names

For project `tiered-data-lab`, Docker names volumes like `tiered-data-lab_postgres_data`. If another project uses the **same project name** on the same Engine, both deployments share resources.

If you hardcode:

~~~yaml
volumes:
  postgres_data:
    name: shared-postgres-data
~~~

the physical name **is not prefixed by the project**. That may be intentional for centrally managed shared resources, yet greatly increases the chance that two dev/test stacks overwrite each other's data.

**Fix:** use distinct project names per environment, avoid fixed physical names without explicit sharing design, and check `docker volume ls` and labels before modifying or deleting.

## 11. Persistent Data Does Not Mean High Availability

A `local`-driver named volume is tied to the **current Docker Engine host**. It does not automatically:

- Replicate data to another machine.
- Fail over if the host dies.
- Take scheduled snapshots or backups.
- Maintain consistency if two writers edit files concurrently.
- Encrypt data or enforce retention policies.
- Upgrade schemas when app/database versions change.

Production therefore often requires **managed databases, object storage, replication, consistent snapshots, scheduled backups, capacity monitoring, and disaster recovery plans**. Docker Compose remains valuable for dev/test and select deployments, but does not become an HA storage platform.

### Volume Capacity and Write Permissions

If `app` cannot write to `/srv/uploads`, check:

- Which UID/GID does the process run as?
- Was the volume created earlier with a different owner?
- Do host/volume driver ACLs, SELinux, or AppArmor block writes?
- Does the filesystem still have free space and inodes?
- Is the container mounting `:ro` instead of `:rw`?
- Is the application accidentally writing to a different directory?

In the lab, `app` runs as the image default user to keep permissions simple. **Production should run non-root**, initialize named-volume ownership cleanly, and verify permissions—never apply `chmod 777` or `privileged` just to silence mount permission errors.

## 12. Quick Troubleshooting Table

| Symptom | Likely cause | How to inspect and resolve |
| --- | --- | --- |
| Recreating `app` loses uploaded files | Files written to writable layer or wrong mount target | `docker inspect .Mounts`, verify `uploads_data:/srv/uploads` and app write path |
| Database loses data after deploy | Wrong volume/project, `down -v`, wrong PGDATA mount, or data never saved | Check `docker compose config`, actual volumes, DB logs, and backups |
| PostgreSQL healthy yet app SQL errors | Missing schema, wrong password, wrong network, or missing migration | Check `pg_isready`, `psql`, SQL schema, `depends_on`, and logs |
| Redis key disappears after restart | Lab disabled RDB/AOF | Expected behavior; if Redis holds critical data, design persistence separately |
| Restarting cache also breaks `/db` | App treats cache errors as fatal or ties readiness too tightly to cache | Separate mandatory vs. optional dependencies and inspect app logic |
| Gateway returns 502 after recreating `app` | Proxy cached old upstream IP or `app` not yet ready | Check DNS/network; reload/recreate `gateway` in lab |
| `docker compose config --volumes` shows volume yet app sees no data | Declared top-level only or wrong mount target | Check `services.app.volumes` and runtime `Mounts` |
| Two projects see the same DB | Same `-p`, `external: true`, or fixed `volumes.name` | Inspect physical volume names and ownership policies |
| Volumes still exist after `down` | Named volumes are preserved by default | Data-preservation behavior; do not delete if still needed |
| `down --volumes` wiped uploads | Upload volume belonged to project and was deleted | Restore from backup; never pass `-v` when keeping data |
| New SQL file doesn't run on existing DB | PostgreSQL image only runs init scripts on uninitialized clusters | Use versioned migrations; never wipe volumes to apply schemas |
| App cannot reach `db` via `localhost` | `localhost` refers to `app` container | Use service name `db`, container port 5432, shared network |
| Nginx cannot read `nginx.conf` | Wrong bind source or host file permissions | Check path, Compose config, Nginx logs, read-only mount |
| `pg_dump` succeeds yet uploads are missing | Backed up DB only, forgot `uploads_data` | Schedule/snapshot DB and uploads consistently |
| Upgrading PostgreSQL image fails to load volume | Major/tag changed PGDATA or incompatible data format | Read tag docs, back up, and follow upgrade plan |
| `docker volume prune` deleted unrelated resources | Engine-wide cleanup instead of scoped project/volume | Inventory resources before cleanup; always scope operations |
| Secret file remains on host after `down -v` | Source secret is a host bind file, not a Docker named volume | Rotate/remove credentials via dedicated process |
| Backups lost when host died | No off-host copies or restore drills | Store backups off-host, verify checksums, run restore drills |

### Layered Verification Command Set

~~~bash
# 1. Model and logical volume names
docker compose config --quiet
docker compose config --volumes
docker compose config --services

# 2. Project/containers and healthchecks
docker compose ps -a
docker compose logs --tail=50 db app gateway cache

# 3. Actual named volumes managed by project
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"

# 4. Are SQL records still there?
docker compose exec db psql -U labuser -d labdb -Atc   "SELECT COUNT(*) FROM lab.notes;"

# 5. Are uploaded files still available via API?
curl http://127.0.0.1:18241/uploads

# 6. Does Redis still hold the demo key?
docker compose exec cache redis-cli GET demo:marker
~~~

Never conclude data is lost merely because `curl` returns 503. Distinguish **unready service**, **broken network**, **wrong mount**, **different volume**, **missing table**, and **actual data deletion**.

## 13. Storage Review Checklist for a Multi-Tier Stack

1. **Classify each data type:** transactions, uploads, cache, sessions, queues, logs, secrets, temp files.
2. **Assign owners:** which service writes directly, and which services access only via API/protocol?
3. **Separate storage areas:** dedicated volume for DB; dedicated volume or object storage for uploads; explicit persistence policy for cache.
4. **Mount exact targets:** match image/tag docs and the path the app actually uses.
5. **Check scope and naming:** can project names, external volumes, or fixed physical names cause environments to share data?
6. **Avoid direct DB file sharing:** the app connects to PostgreSQL via SQL, never touching PGDATA.
7. **Trace lifecycles:** how do `stop`, `start`, `recreate`, `down`, and `down -v` affect each data class?
8. **Design backups/restores:** RPO/RTO, retention, and consistent snapshots when DB and uploads relate.
9. **Verify permissions:** UID/GID, write rights, read-only mounts, and disk usage.
10. **Protect secrets:** source files excluded from Git, scoped to right services, never logged.
11. **Segment networks cleanly:** gateway needs no DB access; app mediates; DB publishes no host port.
12. **Verify with sample data:** write row/file/key, recreate individual services, and compare results.
13. **Test cache loss:** does the app tolerate cache misses and rebuild values?
14. **Plan upgrades:** DB schemas/major versions and app code cannot rely on bumping a tag and hoping formats match.
15. **Clean up intentionally:** never run `down -v`, `volume prune`, or delete host folders without confirming data status.
16. **Test restores into an isolated environment** rather than just confirming a backup file was created.

## 14. Knowledge Check

**Question 1.** An API writes user files to `/tmp` without mounting a volume. Does `--force-recreate app` guarantee the files survive?  
**Answer:** No. Files sit in the container's writable layer and are lost with the container. Use a named volume, managed bind mount, or object storage.

**Question 2.** Why should PostgreSQL and uploads use two separate named volumes?  
**Answer:** Different owners, formats, write permissions, backup methods, retention, and restore procedures; never share PGDATA with the app.

**Question 3.** If `volumes: {uploads_data: {}}` appears only at the top level, does `app` mount it automatically?  
**Answer:** No. You must declare `services.app.volumes` with the target path.

**Question 4.** Does `docker compose down` delete `postgres_data` by default?  
**Answer:** No; named volumes are preserved by default.

**Question 5.** What can `docker compose down --volumes` delete in the lab?  
**Answer:** Both `postgres_data` and `uploads_data` named volumes, losing records and files—not just cache.

**Question 6.** Why does Redis key `demo:marker` vanish after `docker compose restart cache`?  
**Answer:** The lab deliberately disabled RDB/AOF, so keys exist solely in the Redis process's RAM.

**Question 7.** Can an **unpersisted** Redis cache act as the sole source of truth for paid orders?  
**Answer:** No. Unique business data requires durable storage and an appropriate backup policy.

**Question 8.** Can changing project name `-p` make PostgreSQL appear empty even though the old volume still exists?  
**Answer:** Yes. A different project name normally creates different named volume names, initializing a fresh cluster.

**Question 9.** Does running `pg_dump` on PostgreSQL alone guarantee full recovery of a system storing attachments in `uploads_data`?  
**Answer:** No. You must also back up uploads and ensure backups are consistent across time/business references.

**Question 10.** Does a local named volume automatically replicate or back up to another Docker host?  
**Answer:** No. Separate storage, backups, or replication are required.

**Question 11.** When the API connects to PostgreSQL over a Compose network, should it use `localhost:5432` or `db:5432`?  
**Answer:** `db:5432` by service name on the shared network. `localhost` inside `app` is the `app` container itself.

**Question 12.** Should you mount `postgres_data` directly into `app` to read table files?  
**Answer:** No. Access data through the PostgreSQL protocol/SQL, never read or alter PGDATA files directly from app code.

**Question 13.** After recreating `app`, `gateway` returns 502 even though `app` is running. What is one likely cause?  
**Answer:** The proxy still holds the old upstream IP; check DNS and resolution/reload configuration, or recreate `gateway` in the lab.

**Question 14.** Does adding a new SQL file to `/docker-entrypoint-initdb.d` automatically upgrade an existing PostgreSQL database?  
**Answer:** No. Image init scripts normally run only when creating a new cluster; use migrations for existing DBs.

**Question 15.** Is the bind mount `./nginx.conf:...:ro` durable storage for uploaded files?  
**Answer:** No. It provides read-only Nginx config from the host and has nothing to do with upload ownership.

**Question 16.** Why is seeing a volume in `docker volume ls` insufficient to prove data is safe?  
**Answer:** The volume may hold corrupted data, live on a single host, have no backups, lack restore tests, or have wrong permissions.

**Question 17.** What is the benefit of using different `-p` values for lab copies, and what is the limitation?  
**Answer:** Isolates default container/network/named-volume names; **does not isolate static host ports**, so two stacks can still collide on the same port.

**Question 18.** If upload metadata lives in PostgreSQL and files live in a separate volume, why are consistent backups needed?  
**Answer:** Because DB and files can change at different times; restoring mismatched snapshots creates orphan files or broken DB references.

**Key takeaway:** In multi-tier applications, **persist data by data class and owner**, not by container count or the convenience of a shared folder. PostgreSQL, uploads, and caches can have completely different lifecycles; Docker Compose declares those boundaries, while backups, migrations, and recovery still need explicit design.

## References

- Docker Docs — [Use volumes in Docker Compose](https://docs.docker.com/compose/how-tos/volumes/): top-level volume declarations, service mounts, reuse, and external volumes.
- Docker Docs — [Compose Specification: Volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, drivers, `external`, `name`.
- Docker Docs — [Volumes in Docker Engine](https://docs.docker.com/engine/storage/volumes/): data outside writable layers, volume lifecycle, and backups/migrations.
- Docker Docs — [Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, default vs. custom networks.
- Docker Docs — [Compose network specification](https://docs.docker.com/reference/compose-file/networks/): service network attachments and `internal: true`.
- Docker Docs — [PostgreSQL guide](https://docs.docker.com/guides/postgresql/): DB volumes, version-specific mount paths, and persistence.
- Docker Official Image — [PostgreSQL initialization](https://github.com/docker-library/docs/blob/master/postgres/README.md): init scripts, `POSTGRES_PASSWORD_FILE`, and fresh cluster conditions.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): providing secrets to services via files instead of hardcoding.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): removing containers/networks, preserving volumes by default, and `--volumes` behavior.
- PostgreSQL Docs — [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) and [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): logical database backups and restoration.
