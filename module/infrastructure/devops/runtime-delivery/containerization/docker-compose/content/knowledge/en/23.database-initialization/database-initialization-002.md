# Passing Connection Information to Applications via Service Name and Internal Port

In the **Database and Initialization** chapter, one of the most important requirements when standing up a multi-container stack with Docker Compose is **having the application connect to the database using the right address on the Compose network**, rather than an address that only makes sense on the host machine. When attached to the same Docker network, containers can use the **service name** such as `db` to resolve the database container's IP. The application connects to the **port inside the database container**, such as PostgreSQL's `5432`, without needing a PostgreSQL port published to the host.

A typical connection configuration for an application service:

~~~yaml
environment:
  DB_HOST: "db"
  DB_PORT: "5432"
  DB_NAME: "appdb"
  DB_USER: "app"
  DB_PASSWORD_FILE: "/run/secrets/db_password"
~~~

Here, `db` is the **PostgreSQL service name**, `5432` is the **port PostgreSQL listens on inside the container**, and `DB_PASSWORD_FILE` is the path to the password file **inside the application container**. These values must be combined with `networks` and `secrets` so the application actually has access.

This lesson moves from Docker Compose DNS principles to a reproducible lab containing **PostgreSQL, seed initialization data, a named volume, a healthcheck, and a client service using `psql` to connect and write real data**. We will also observe common mistakes with `localhost`, host ports, service names, passwords, and data lifecycles, establishing clean patterns for passing connection details to APIs, workers, and integration tests.

## 1. Connection Model: Which Network Does the App Use to Call the Database?

Consider a Compose project containing two services:

- `db`: a PostgreSQL container accepting TCP connections on port **5432**.
- `client`: a service acting as a task/worker application that needs to read and write PostgreSQL.
- `backend`: a user-defined Docker network that both services join.

~~~mermaid
flowchart LR
    subgraph Host["Host machine"]
        CLI["Docker Compose CLI"]
        Local["Host app<br/>no automatic DNS for db"]
    end
    subgraph Net["Docker network backend"]
        C["client<br/>DB_HOST=db<br/>DB_PORT=5432"]
        DNS["Docker DNS<br/>db → container IP"]
        DB["db<br/>PostgreSQL :5432"]
    end
    Volume[("Named volume db_data<br/>Persistent data")]
    CLI -->|"up / run"| C
    CLI -->|"up"| DB
    C -->|"Lookup db"| DNS
    DNS -.->|"Resolves current IP"| C
    C -->|"TCP db:5432"| DB
    DB --> Volume
    Local -.->|"Cannot directly use db:5432<br/>when outside Docker network"| DB
~~~

**Core principle:** the hostname `db` is a name provided by Docker within the scope of the corresponding network; it is **not a public DNS name** and it is not `localhost` on the development machine. The container may be recreated and receive a new IP, while services on the same network continue using the logical hostname `db`.

### The Right Address Depends on Where the Client Runs

| Where Is the Client Running? | Hostname to Use | Port to Use | Condition |
| --- | --- | --- | --- |
| `client` service in Compose, same network as `db` | `db` | `5432` | PostgreSQL listens on TCP and services share a network. |
| Another API/worker on `backend` network | `db` | `5432` | Configured with valid hostname and credentials. |
| Process running **inside the `db` container** | `localhost` or appropriate Unix socket | `5432` | Because this is the PostgreSQL container itself. |
| App running directly on the **host** | `127.0.0.1` or suitable host address | E.g., `5433` if `127.0.0.1:5433:5432` is published | The host port must be published; it does not exist by default. |
| `client` container calling PostgreSQL with `localhost` | **Wrong in a two-container model** | `5432` | `localhost` points to the **`client` container**, not `db`. |
| Service on another network with no shared network | Cannot use `db` by default | — | Requires designing proper network attachment/access authorization. |

A `ports: ["5433:5432"]` mapping is **not required** for the `client` container to reach `db:5432`. Port publishing is only needed when a client sits **outside** the Docker network and must access via the host.

## 2. Docker DNS Resolves **Service Names**, No Fixed IP Needed

With a user-defined Docker Compose network, the `db` service is registered in Docker's name resolution for containers attached to that network. Applications can open connections to hostname `db`; Docker DNS returns the address matching the current network state.

Minimal example:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      - backend

  app:
    image: example/app:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend

networks:
  backend: {}
~~~

This is only a **DNS/network illustration**, not a complete PostgreSQL stack: an actual database still needs credentials, storage, and startup policies. What matters is that both services declare the **same `backend` network**.

**Do not hard-code container IPs.** An IP like `172.20.0.3` depends on the network allocator, project, container creation order, and various runtime factors. After `docker compose up --force-recreate` or network changes, the address can change. The service name is a much more stable connection contract within a Compose project.

### Service Name, Container Name, and Hostname Are Different

- **Service name** (`db`) is the key declared under `services`; it is the best default choice for same-network services to locate each other.
- **Container name** may include a project prefix and numeric suffix, such as a Compose-generated name. Avoid forcing apps to depend on a specific container name string.
- **`container_name`** sets a fixed name, which is unnecessary for service-name connections and can cause collisions or restrict scaling.
- **`hostname`** changes the hostname the container sees for itself, not what other clients need to find the database.
- **Network alias** can be useful in special cases, but aliases are network-scoped, can collide, and must be managed carefully. For a standard database service, `DB_HOST=db` is clearer.

If a project has multiple networks, verify that the application service and database share **at least one common network**. A hostname valid on one network is not automatically resolved by a container attached only to another network.

## 3. Distinguishing the Internal Port from a Host-Published Port

PostgreSQL typically listens on TCP port **5432** inside its container. Even without declaring `ports`, containers on the same network can still connect to this port.

~~~yaml
services:
  db:
    image: postgres:16-alpine
    # No ports:
    networks:
      - backend
~~~

When a PostgreSQL tool installed on the **host** needs to reach a lab DB, you can **optionally** add:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

How to read it:

| Part | Meaning |
| --- | --- |
| `127.0.0.1` | Bind address **on the host**; intended for local host access only under normal Docker operation. |
| `5433` | **Host port** that host-side tools connect to. |
| `5432` | **PostgreSQL port inside the container** that Docker forwards to. |

After publishing as in the example, two connection paths coexist:

~~~text
Client container:   db:5432
Client on host:     127.0.0.1:5433
~~~

**Do not change `DB_PORT` for an in-container app to `5433`** just because the host published `5433`. From the client container, the logical endpoint remains `db:5432`. Similarly, `0.0.0.0` in server listen/bind configs is not a hostname for clients to type; it is a wildcard bind used on the server side.

Because our lab uses a client inside the Compose network, we **do not publish the PostgreSQL port**. This shrinks the exposure surface from the host/LAN, though database authentication and authorization still apply. If publishing is required in real systems, evaluate firewalls, TLS, routing, bind addresses, and security policies; never expose an unprotected database on a public network.

## 4. What Does a Complete Connection Bundle Include?

For PostgreSQL, an application typically needs:

| Field | Example | Purpose |
| --- | --- | --- |
| `DB_HOST` | `db` | Service name used to resolve the database IP on the network. |
| `DB_PORT` | `5432` | Database TCP port inside the container. |
| `DB_NAME` | `appdb` | Logical database the app accesses. |
| `DB_USER` | `app` | PostgreSQL role/user the app logs in as. |
| Password | Read from `/run/secrets/db_password` | Authenticates with PostgreSQL without embedding it directly in YAML. |
| `DB_PASSWORD_FILE` | `/run/secrets/db_password` | Path to the secret file that **application code** must actively read. |
| SSL/TLS mode | Per policy | Specifies whether TLS encryption is required for the connection. |
| Connect timeout | E.g., 5 seconds | Prevents hanging indefinitely when DNS/database is unavailable. |

In Compose:

~~~yaml
services:
  client:
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

There are two separate concepts here:

1. `environment` passes **non-sensitive values or paths** to the process. Setting `DB_PASSWORD_FILE` does not automatically make an application read a password.
2. `secrets` provisions a secret file at `/run/secrets/db_password` inside the `client` container. The application must read that file and supply the value to its database driver via a supported interface.

Avoid putting real passwords into `DATABASE_URL=postgresql://user:password@db:5432/appdb` inside Compose YAML or command lines without proper protections. Connection URIs require escaping special characters in passwords and leak easily via config printing, inspect, or logs. In this lab, we separate host/port/user/database and move the password into a secret file so each component's responsibility stays clear.

### The PostgreSQL Image and the Application Use Passwords for Different Purposes

When initializing the official PostgreSQL image:

~~~yaml
environment:
  POSTGRES_USER: app
  POSTGRES_DB: appdb
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

`POSTGRES_PASSWORD_FILE` is a **convention supported by the PostgreSQL image entrypoint**. It is used during initial instance setup as defined by the image.

By contrast, `DB_PASSWORD_FILE` on the client is a **convention defined by our client application itself**. A PostgreSQL driver will not automatically read a variable named `DB_PASSWORD_FILE` unless application code implements it. This matters when moving to another framework: variable names and credential loading must match the actual app/driver.

## 5. Right Connection Info Differs from Database "Being Healthy"

When running `docker compose up`, the database goes through phases: container start, PostgreSQL process start, data directory initialization if needed, init script execution on a fresh init, and finally accepting connections. An app starting the instant the DB container is created can hit `Connection refused` or transient errors.

Compose allows:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

with a healthcheck on the DB service:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"']
  interval: 5s
  timeout: 3s
  retries: 12
  start_period: 10s
~~~

The `service_healthy` condition tells Compose to **wait for the database healthcheck to report healthy** before starting the dependent service during coordinated startup. It helps reduce race conditions, **but does not replace application-level retry/reconnect logic** if the DB drops later.

**`pg_isready` does not validate an SQL transaction using the app's user/password.** It primarily indicates whether the server responds to connection checks, and can report "accepting connections" without proving the client's password is valid. For comprehensive verification, you need **a real client using the right host, port, database, user, and password**, executing SQL with observable results.

### Startup Dependency Is Not Runtime Dependency

| Scenario | Does `depends_on: service_healthy` Help? | What Must the App Still Do? |
| --- | --- | --- |
| DB not yet started on initial Compose run | Waits for DB healthy before starting client per condition. | Use bounded retries if startup races still occur. |
| DB loses network after app is running | Does not automatically restart/recover app connections. | Timeouts, reconnect, retry with backoff, error handling. |
| Client password is wrong | `pg_isready` can still report healthy. | Verify real authentication; fail fast and report errors safely. |
| Database exists, schema is missing | DB-level healthcheck does not prove tables exist. | Run migrations/schema validation before serving business logic. |
| DB restarts and container IP changes | Service DNS can point to the new IP. | Open fresh connections; avoid caching stale IPs/connections indefinitely. |

## 6. Lab: PostgreSQL + Client Service Executing SQL Queries via `db:5432`

The lab uses **two main services**:

- **`db`** runs PostgreSQL 16, initializes a table via an SQL script **only when the data directory is new/empty**, persists data in a named volume, and receives its password from a secret file.
- **`client`** plays the role of a batch/worker application. It receives `DB_HOST=db`, `DB_PORT=5432`, `DB_NAME=appdb`, `DB_USER=app`, and the password file path. The service uses **`psql` over TCP** to execute real `SELECT` and `INSERT` statements, then exits.
- **`backend`** is the shared network; no DB port needs to be published to the host.

To keep focus on networking and connection details, the client service uses `postgres:16-alpine` **solely because `psql` is already included**. A real production application should use its own language runtime and database library rather than packaging an entire PostgreSQL image into an API just for a client tool.

### 6.1. Project Structure

Create the directories:

~~~text
compose-db-connection-lab/
├── compose.yaml
├── app/
│   └── run.sh
├── db/
│   └── init/
│       └── 001_schema.sql
└── secrets/
    └── db_password.txt
~~~

Create all three directories `app`, `db/init`, and `secrets` before running Compose. Use UTF-8 encoding for files; shell scripts in particular should use **LF** line endings to avoid errors inside Linux containers. The operator creates `db_password.txt`, containing a **single-line strong lab password**, not a real production password. Add `secrets/` to the repository's `.gitignore` so it is never committed accidentally.

### 6.2. Schema Initialization SQL

Contents of `db/init/001_schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS public.demo_messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO public.demo_messages (source, content)
VALUES ('bootstrap', 'created by initial database setup');
~~~

The official PostgreSQL image can execute `.sql` files and supported script types in `/docker-entrypoint-initdb.d` **when initializing a fresh data directory**. Thus the record `source='bootstrap'` in the lab illustrates **first-run seeding**. Once the named volume holds a PostgreSQL cluster, `stop`/`start` or container recreation **will not re-run init SQL by default**.

`CREATE TABLE IF NOT EXISTS` keeps table creation easy to follow, but it **does not turn an init script into a migration mechanism**. Other statements in the file may still not be idempotent if executed manually again.

### 6.3. Client/Application Script

Contents of `app/run.sh`:

~~~sh
#!/bin/sh
set -eu

: "${DB_HOST:?DB_HOST is required}"
: "${DB_PORT:?DB_PORT is required}"
: "${DB_NAME:?DB_NAME is required}"
: "${DB_USER:?DB_USER is required}"
: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"

case "$DB_PORT" in
  ""|*[!0-9]*)
    echo "DB_PORT must be a numeric TCP port" >&2
    exit 64
    ;;
esac

if [ "$DB_PORT" -lt 1 ] || [ "$DB_PORT" -gt 65535 ]; then
  echo "DB_PORT is outside range 1..65535" >&2
  exit 64
fi

if [ ! -r "$DB_PASSWORD_FILE" ] || [ ! -s "$DB_PASSWORD_FILE" ]; then
  echo "Database password file is missing, empty or unreadable" >&2
  exit 64
fi

# For lab use only: psql reads PGPASSWORD from the environment
# within this short-lived process scope. Never print the value to stdout/logs.
PGPASSWORD=$(cat "$DB_PASSWORD_FILE")
export PGPASSWORD
PGCONNECT_TIMEOUT=5
export PGCONNECT_TIMEOUT
trap 'unset PGPASSWORD' EXIT

echo "Connecting to database host=$DB_HOST port=$DB_PORT name=$DB_NAME user=$DB_USER"

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c 'SELECT current_database(), current_user, inet_server_addr(), inet_server_port();'

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c "INSERT INTO public.demo_messages (source, content)
      VALUES ('client', 'connected from Compose service')
      RETURNING id, source, content;"

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c 'SELECT id, source, content FROM public.demo_messages ORDER BY id;'

echo "Client completed SQL operations successfully"
~~~

The script has several intentional characteristics:

1. `set -eu` halts the script if a critical command returns a non-zero exit code or a required variable is unset.
2. `: "${DB_HOST:?...}"` checks required variables **up front**. The script does not silently fall back to `localhost` when `DB_HOST` is missing.
3. `DB_PASSWORD_FILE` is checked for readability and non-zero size; a whitespace-only file still requires semantic/password validation at the database layer.
4. `psql -h "$DB_HOST" -p "$DB_PORT"` forces **TCP access to another service**, instead of a Unix socket connection inside a database container.
5. `psql -v ON_ERROR_STOP=1` ensures SQL errors fail the command so pipelines/Compose observe a non-zero exit code.
6. `-X` instructs `psql` not to read `.psqlrc` startup configs that could alter lab output.
7. `current_database()`, `current_user`, and `inet_server_port()` prove which SQL endpoint is **actually** serving requests.
8. `INSERT ... RETURNING` output proves the application **has write permissions** on the schema, not just socket reachability.

**Lab security note:** `PGPASSWORD` is a temporary environment variable supported by `psql`, but it can be observed via process/environment inspection on some systems; it is not an optimal password-protection pattern for production. Real applications should use drivers that read secrets securely, secret managers, platform auth configs, or protected credential files, avoiding logging passwords or password-bearing connection URIs. This script never prints the password value.

### 6.4. Complete `compose.yaml`

~~~yaml
name: db-connection-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  client:
    image: postgres:16-alpine
    entrypoint: ["/bin/sh", "/app/run.sh"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - ./app/run.sh:/app/run.sh:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    profiles:
      - test
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This file is runnable for the lab **once you have created all required source files**. The client is a task that exits after running SQL, not a continuously running web server.

| Declaration | Why Needed? |
| --- | --- |
| `name: db-connection-lab` | Names the project to help identify Compose-created networks/volumes. |
| `db.image: postgres:16-alpine` | Provides the PostgreSQL server and database initialization entrypoint. |
| `POSTGRES_PASSWORD_FILE` | Database reads the initial password from the secret file. |
| `./db/init:/docker-entrypoint-initdb.d:ro` | Mounts seed/init SQL where the entrypoint runs it on fresh init. |
| `db_data:/var/lib/postgresql/data` | Persists the PostgreSQL cluster across container recreations. |
| `backend` on both services | Allows `db` to be resolved inside `client` and connected over TCP. |
| `DB_HOST: db` | Supplies the database service name to app configuration. |
| `DB_PORT: "5432"` | Supplies the database's **internal port**, not a host port. |
| `DB_NAME/DB_USER` | Declares the database/user needed for SQL connections. |
| `DB_PASSWORD_FILE` + `client.secrets` | Gives `client` the exact credential file to open the connection. |
| `depends_on.condition: service_healthy` | Reduces startup races; does not replace app retries on mid-run DB outages. |
| `profiles: [test]` | Client service does not run by default with `up db`; runs only when tests are requested. |
| `client.restart: "no"` | SQL task completes and exits; prevents Docker from repeatedly re-inserting rows. |
| No `db.ports` | Client is on the same network, so **no need to publish 5432** to the host. |

### 6.5. Difference Between Password Source and Password Target

The path `./secrets/db_password.txt` in top-level `secrets` is the **source file** on the project/host; Compose/Engine must be able to access it. In both `db` and `client`, the secret is granted via `secrets: - db_password`, and the default Linux target path is `/run/secrets/db_password`.

Do not write:

~~~yaml
environment:
  DB_PASSWORD_FILE: "./secrets/db_password.txt"
~~~

and assume the app will find the file: that is a **host/project** path, not the target the service receives inside the container. Similarly, `DB_PASSWORD_FILE` only sets an environment variable; **it does not grant** the secret if the service omits the `secrets:` grant.

For file-backed secrets in local Docker Compose, the implementation may rely on bind mounts; host source permissions and UID mapping must be protected and checked at runtime. Do not assume all local Compose secrets are encrypted on disk. If running an image with an unprivileged UID, ensure the process can read the target file without overly broad host permissions.

## 7. Preflight: Verify Sources Before Starting

In the directory containing `compose.yaml`, check:

~~~bash
test -f ./app/run.sh
test -f ./db/init/001_schema.sql
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

If a `test` command fails in an interactive shell, subsequent commands **do not stop automatically** if you keep typing. In CI or scripts, check exit codes or use shell `set -e`; do not run `up` when required files are missing.

With PowerShell:

~~~powershell
Test-Path -LiteralPath .\app\run.sh -PathType Leaf
Test-Path -LiteralPath .\db\init\001_schema.sql -PathType Leaf
(Test-Path -LiteralPath .\secrets\db_password.txt -PathType Leaf) -and
  ((Get-Item -LiteralPath .\secrets\db_password.txt).Length -gt 0)
docker compose config -q
~~~

The PowerShell snippet above is for **observation**. To fail a pipeline automatically, check each result and `$LASTEXITCODE` instead of merely glancing at `True/False` output.

`docker compose config -q` validates the Compose model; it **does not prove** the PostgreSQL server initializes the DB successfully or that the client user can log in. That requires runtime verification in the next sections.

Key notes:

- `run.sh` must be a regular file, not a directory created accidentally because the bind mount source did not exist.
- If the script source has Windows CRLF endings, `/bin/sh` inside the Linux container may fail on `\r`; save it with LF line endings.
- The password secret should be supplied by the operator/CI, never committed in plaintext to Git or printed during checks.
- On Docker Desktop/remote Engines, source paths and file sharing depend on where the daemon actually runs; verify Docker context and file permissions accordingly.
- Do not forget to escape `$` in Compose healthcheck commands: `$$POSTGRES_USER` in YAML expands the variable **inside the container**, instead of mistakenly pulling from the host environment.

## 8. Running the Database, Then Running the Client for SQL Execution

### 8.1. Starting the Database

~~~bash
docker compose up -d --wait db
docker compose ps -a
docker compose logs --tail=80 db
~~~

On first run, Docker may pull the image; PostgreSQL creates the data directory, user/database, runs init SQL, and becomes ready. `--wait` works on supported Compose versions to wait for running/healthy; if your CLI lacks it, run `docker compose up -d db` and watch `ps`/`logs`.

In first-run database logs, you may see entries showing the entrypoint processing `001_schema.sql`. Do not grep for a fixed exact log line because image versions may format output differently. When reusing an existing named volume, not seeing init SQL re-run is **normal behavior**, not necessarily an error.

### 8.2. Running the Client on the Compose Network

~~~bash
docker compose --profile test run --rm client
~~~

Compose creates a temporary `client` container, mounts `./app/run.sh` and the secret, attaches it to the `backend` network, and runs the script. Because `client` defines `depends_on: db.condition=service_healthy`, Compose enforces the dependency at runtime as supported by the CLI.

If the connection succeeds, stdout is expected to contain:

~~~text
Connecting to database host=db port=5432 name=appdb user=app
...
 current_database | current_user | inet_server_addr | inet_server_port
------------------+--------------+------------------+-----------------
 appdb             | app          | ...              | 5432
...
 client completed SQL operations successfully
~~~

The IP returned by `inet_server_addr()` depends on the Docker network, so it does not need to match any example or be hard-coded. What you need to verify is:

1. Host prints `db`.
2. Port prints `5432`.
3. `current_database()` is `appdb`.
4. `current_user` is `app`.
5. `INSERT ... RETURNING` succeeds and `SELECT` shows the new data.

**This is a real SQL/authentication check**, completely different from just running `pg_isready` or opening a TCP socket. The client is accessing the PostgreSQL server in another container over the Docker network with real credentials.

### 8.3. Checking from Inside the Database Container

You can inspect table contents:

~~~bash
docker compose exec db psql -U app -d appdb -c "SELECT id, source, content FROM public.demo_messages ORDER BY id;"
~~~

Output should include both `bootstrap` and `client` records. Note, however, that `docker compose exec db psql ...` **may use a local Unix socket and a different authentication method**, so its result **does not replace** the TCP password-authenticated test from `client` to `db:5432`. Both commands complement each other.

### 8.4. Running the Client Again

~~~bash
docker compose --profile test run --rm client
~~~

On the second run, the client inserts another record with `source='client'`. However, the `source='bootstrap'` seed from `001_schema.sql` **is not duplicated just because the client ran twice**; init scripts belong to PGDATA initialization lifecycle, independent of how many times the client runs.

If a real client task should avoid inserting duplicate data, design idempotency/unique keys and check before inserting. This demo intentionally inserts each time to show SQL executing per run while database initialization happens only once on a fresh volume.

## 9. Proving `localhost` Is Wrong When Client and DB Are Two Containers

In the lab, force the client to use the wrong hostname:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_HOST=localhost client
~~~

This is an **intentional failure test**. Inside `client`, `localhost` points to the **`client` container itself**. The `client` container is not running a PostgreSQL server at `127.0.0.1:5432`, so `psql` typically reports `Connection refused` (or an equivalent error). Do not reflexively "fix" this by publishing the database to the host.

Return to the correct configuration:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_HOST=db client
~~~

Because `db` is running on the shared network, the client connects again via Docker DNS. The `--no-deps` flag in this test merely prevents `run` from starting dependent services itself; it **does not** create a separate network or remove the client's connection settings.

### The Case of `host.docker.internal`

`host.docker.internal` is commonly used in some Docker Desktop environments for a container to reach **a service running on the host**, not the default name of PostgreSQL service `db` in the same Compose project. On Linux Engine, support for that name may require extra configuration such as `host-gateway`. For this lab, use `DB_HOST=db` instead of looping out through the host; avoid unnecessary paths through port mappings.

## 10. Proving a Host Port Is Not the Container Port

Intentionally set the wrong port:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_PORT=5433 client
~~~

The command usually fails because PostgreSQL `db` in the lab still listens on **5432**. `5433` is an example of a port you **might** publish on the host if needed, but inside the Compose network it does not automatically become the DB port.

Run properly:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_PORT=5432 client
~~~

### When the Host Needs to Use SQL Tools

If you genuinely want to connect with `psql` running on your laptop (not inside a container), you can add to service `db`:

~~~yaml
ports:
  - "127.0.0.1:5433:5432"
~~~

Apply the change with `docker compose up -d db` so Compose recreates the container with the new port mapping; `docker compose restart db` does not guarantee updating port mappings on an already-created container. `psql` on the **host** uses host `127.0.0.1`, port `5433`, user `app`, and database `appdb`. Meanwhile, the Compose client still uses `db:5432`.

**No port needs to be added just for the lab.** Opening host ports can expose the DB more widely than intended if a host bind IP is omitted; for databases holding real data, apply appropriate network and authentication controls. For quick checks from the host without publishing ports, you can use `docker compose exec db psql ...`, remembering the difference between a local socket and an authenticated TCP client.

## 11. When a Service Cannot Resolve `db`

Service name DNS is **network-scoped**. Suppose an `isolated` service only joins the `frontend` network, while `db` belongs only to `backend`:

~~~yaml
services:
  isolated:
    image: postgres:16-alpine
    command: ["pg_isready", "-h", "db", "-p", "5432"]
    networks:
      - frontend

networks:
  frontend: {}
~~~

This is an **illustrative snippet**, not an existing service in the lab file. If it only joins `frontend` and shares no network with `db`, calling `db` will not be resolved to the DB address by Docker DNS on that network. The connection failure may report hostname resolution failure rather than `Connection refused`.

To allow an application to connect, attach it to the appropriate network **intentionally**, rather than exposing every network or publishing ports indiscriminately.

A design principle:

- `backend`: database, API, workers that need DB access.
- `frontend`: reverse proxy/web edge if it does not need direct DB access.
- The API can join both networks when it needs to receive requests from the edge and talk to the DB.
- The database only joins networks serving authorized clients; **not every container in the same project should be able to see the DB**.

**Same project does not always mean same network** if the YAML defines separate networks. Inspect `docker compose config` and `docker network inspect` whenever in doubt.

## 12. Database Initialization and Application Connection Have Different Lifecycles

The lab places SQL in `/docker-entrypoint-initdb.d` and data in `db_data`. Separate two concepts:

**Initialization** (first time creating the data directory):

- The official PostgreSQL entrypoint uses `POSTGRES_USER`, `POSTGRES_DB`, and `POSTGRES_PASSWORD_FILE` to prepare the cluster/database per image conventions.
- Scripts in `/docker-entrypoint-initdb.d` are run **when PGDATA is uninitialized** per entrypoint logic.
- If an init script fails, the container may stop. Once the data directory has been partially created, a subsequent start **does not guarantee init scripts re-run**; check logs/status and have a recovery plan.

**Application connection** (every time the app needs the DB):

- The client reads `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and the password from the secret.
- The client connects to the running PostgreSQL server and performs authentication/SQL.
- Database users/schemas may have existed for a long time; connecting does not re-trigger init scripts.
- When the DB restarts or networks change, running clients need bounded retry/reconnect logic.

### Do Not Edit the Password File Expecting the SQL Password to Change

If volume `db_data` already contains a cluster, editing `./secrets/db_password.txt` does not automatically update the password for role `app` inside PostgreSQL. `POSTGRES_PASSWORD_FILE` mainly relates to initial setup. Thus, running the client with a new secret while the DB password remains old causes SQL authentication to fail.

In real systems, credential rotation requires proper DB administration, synchronized client/secret updates, and a rollback plan. **Do not delete the volume** to force PostgreSQL to re-initialize a password when the database holds important data.

### Init SQL Is Not a Migration System

Schema changes after an application is running must be managed via **versioned migrations** (such as a migration tool suited to your language/framework). Editing `001_schema.sql` in the project source and running `docker compose restart db` **does not** replay that script on an initialized database.

This distinction is crucial during development:

| Task | Appropriate Method |
| --- | --- |
| Create a fresh DB for the first lab run | PostgreSQL init entrypoint with an empty data directory. |
| Change schema on a DB with existing data | Controlled migrations with backup/rollback. |
| Change app hostname/port | Update `DB_HOST`/`DB_PORT`, apply updated container config when needed. |
| Change password for an existing DB role | SQL password management and synchronized secret/client updates. |
| View written data | Query via `psql` or a driver with appropriate privileges. |
| Delete all demo data | Execute only after confirming the lab volume holds no data to keep. |

## 13. Named Volumes Preserve Data Across Container Recreation

After records exist:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=db-connection-lab"
docker compose up -d --wait db
docker compose exec db psql -U app -d appdb -c "SELECT id, source, content FROM public.demo_messages ORDER BY id;"
~~~

With the lab's default project name, Compose typically creates the named volume `db-connection-lab_db_data`. `docker compose down` **does not delete named volumes by default**, so the cluster and committed records survive when `db` is recreated. There is no reason for init SQL to run again.

To inspect the volume:

~~~bash
docker volume inspect db-connection-lab_db_data
~~~

Check `Name`, `Mountpoint`, `Driver`, and labels. On Docker Desktop, the mountpoint typically resides inside Docker's Linux VM, not a directory meant to be modified freely from the host file explorer.

**Warning:** `docker compose down --volumes` deletes project-declared named volumes and related anonymous volumes within command scope. For a fresh lab with no data worth keeping, that can be an **intentional** reset; for a real database, it can cause irreversible data loss. Never use it to "fix `DB_HOST`" or "turn the healthcheck green" without understanding the root cause.

If you change `-p`, `name:`, or the volume name, the application may use a different volume. The old data is not necessarily deleted; check the project/volumes before concluding data is lost.

## 14. Testing Wrong Connection Details and Reading Meaningful Errors

An application can fail due to DNS, port, password, database name, SQL privileges, or DB unavailability. Read the symptoms to fix the right layer.

| Which Layer Is Wrong? | Example | Likely Symptom | Remediation |
| --- | --- | --- | --- |
| **Service name/DNS** | `DB_HOST=localhost` or `postgresql` when service is named `db` | Connection refused, hostname unresolvable, or connecting to wrong local process | Use `db`, verify shared network. |
| **Port** | `DB_PORT=5433` while DB only listens on 5432 | Connection refused/timeout | Use container port `5432`, not host published port. |
| **Network** | Client is not on `backend` | Hostname `db` fails to resolve or route | Check `networks` on both services. |
| **Server not ready** | App starts too early | Refused or server not accepting yet | Healthcheck/dependency and bounded retries. |
| **Wrong password** | Client secret does not match SQL password | `password authentication failed` | Check secret source/target and rotation workflow; do not log passwords. |
| **Wrong database name** | `DB_NAME=otherdb` | `database ... does not exist` | Use the actual created DB, manage creation/migrations. |
| **Wrong user** | `DB_USER=missing_role` | Role/login failure | Verify role and granted privileges. |
| **Missing table** | `demo_messages` not created yet | `relation ... does not exist` | Inspect init logs, data volume, and migrations. |
| **Missing write privilege** | User only has SELECT | `permission denied for table ...` | Grant proper DB privileges; do not blindly grant superuser. |
| **Unreadable secret file** | Wrong mount/UID/mode | Script aborts early reporting missing/empty/unreadable | Check source file and runtime permissions; never `chmod 777`. |
| **DB restarted mid-request** | Connection pool holds stale socket | Connection reset/broken pipe | Driver reconnect, timeout, retry/idempotency where appropriate. |
| **Init SQL changed after volume existed** | New table does not appear | Starts normally but keeps old schema | Use migrations instead of assuming init scripts replay. |

### Four Priority Questions

1. **Where is the client actually running?** In another container `localhost` is the client itself, whereas from the host there is no automatic DNS for `db`.
2. **Which port does the database listen on inside the container?** `5432` differs from host mapping `5433:5432`.
3. **Do both services share a network?** Docker service DNS is network-scoped.
4. **Have SQL authentication and queries passed?** `pg_isready`/TCP probes do not verify credentials, roles, database names, or schemas.

### Layered Diagnostic Commands

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose --profile test run --rm client
docker compose exec db pg_isready -h 127.0.0.1 -p 5432 -U app -d appdb
docker compose ps -q db
~~~

If container inspection is needed:

~~~bash
docker container inspect <DB_CONTAINER_ID>
~~~

Replace `<DB_CONTAINER_ID>` with the actual ID from `docker compose ps -q db`. Inspect `NetworkSettings.Networks`, `Mounts`, `State`, and relevant fields; **do not share full environments/metadata containing paths or sensitive values** without reviewing them first.

`docker compose config` shows the **desired configuration** after interpolation; `ps`, `logs`, `inspect`, and `psql` queries show **what is actually running**. If YAML was edited without recreating the container, runtime environment values may not have updated. Run `docker compose up -d db` or the equivalent command so Compose applies needed changes, rather than running `restart` and assuming the container picks up new environment settings.

## 15. Real Application Design: Flexible Configuration, Disciplined Connections

A Python, Node.js, Java, or Go API all need a similar connection contract:

~~~text
DB_HOST = db
DB_PORT = 5432
DB_NAME = appdb
DB_USER = app
DB_PASSWORD = read from secret manager or provisioned file
~~~

This outlines the required data, not code for a specific driver. Each library has its own API: some read discrete fields, some accept a DSN/URI, and some frameworks use property files. If building a connection string, properly encode components rather than naively concatenating passwords containing special characters into a URL.

Principles:

- **Use clear variable names** so the app knows where host, port, database, and user come from. Never hard-code `localhost` for a database in a separate container.
- **Keep the logical service hostname**; never pin container IPs.
- **Separate passwords from source code/images**, supply secrets only to services that need them, and protect source files.
- **Use internal ports** when calling from containers on the same network; publish host ports only when clients outside the Compose network truly exist.
- **Set timeouts on every connection** and retry per policy; avoid infinite loops that hang startup.
- **Separate readiness from business correctness**: DB accepting connections does not mean migrations or SQL privileges are ready.
- **Size connection pools reasonably**: multiple replicas can open too many DB connections; cap pools against `max_connections` and system capacity.
- **Plan graceful shutdown**: stop accepting new work, finish/rollback in-flight transactions, and close connections before Docker forces termination.
- **Never log credentials**: log hostname, database, user, and port when debugging within allowed boundaries, while masking passwords, tokens, and sensitive DSNs.
- **Manage persistent data deliberately**: named volumes and backups/migrations are separate responsibilities, not to be confused with connection configs.

### Multi-Environment Usage

In dev, PostgreSQL may be a `db` service in the same Compose project. In staging/production, the DB may be a managed PostgreSQL instance at a platform-assigned DNS hostname, and `DB_HOST` must change per environment. That **does not change the principle**: applications always obtain host/port/credentials through configuration rather than hard-coding them in source code.

For databases external to Compose, verify DNS, firewalls, TLS, service accounts, network policies, and external service readiness. Do not create a fake `db` service just to keep the same hostname when the real environment uses a managed database; configuration should reflect operational topology.

## 16. Integration Checklist Before Accepting a Stack

A useful checklist for dev/CI environments:

~~~text
[ ] DB image/version and data volume are clearly declared.
[ ] Secret source file exists, is non-empty, and is not committed to Git.
[ ] Service db receives the proper secret and POSTGRES_PASSWORD_FILE.
[ ] Client receives only the secret scope it needs to read.
[ ] Client DB_HOST matches the database service name or real DNS.
[ ] Client and db share a network allowing communication.
[ ] Client DB_PORT uses the database's internal container port.
[ ] DB is not published to the host unnecessarily.
[ ] DB has an appropriate healthcheck; client has needed timeouts/retries.
[ ] SQL authentication verified using the client's real user/password.
[ ] Database name, schema/tables, and SELECT/INSERT privileges verified.
[ ] Init SQL is only expected on fresh PGDATA; schema changes use migrations.
[ ] Know which volumes are affected by down / down --volumes.
[ ] After editing Compose environment, config is applied and verified at runtime.
[ ] Logs/test output contain no passwords or secrets.
~~~

A checklist does not replace integration tests; it helps prevent "DB healthy but app cannot log in" or "works on host but container fails to connect."

## 17. Hands-On Exercises

**Exercise 1 — Trace the path.** With `db` and `client` on the same network, trace `client → Docker DNS → db:5432`. Explain why a DB container's IP address should not be hard-coded in source.

**Exercise 2 — Identify the right hostname.** When PostgreSQL is service `db` and the app is service `api` on network `backend`, fill in the exact `DB_HOST`/`DB_PORT`. What happens if `localhost:5432` is configured in the API?

**Exercise 3 — Distinguish host and internal ports.** Add `127.0.0.1:5433:5432` to `db.ports` in a separate lab. Compare the endpoint for a client container and a host SQL tool; why does `DB_PORT` inside the client stay `5432`?

**Exercise 4 — Build the lab and verify SQL.** Create `compose.yaml`, `run.sh`, `001_schema.sql`, and the password file. Run `docker compose up -d --wait db` and `docker compose --profile test run --rm client`. Record the actual database name, user, and port returned by the SQL query.

**Exercise 5 — Test wrong hostname.** Use `-e DB_HOST=localhost` when running the client. Predict the error type, and compare it with a client sharing no network with `db` hitting a DNS error.

**Exercise 6 — Test wrong port.** Try `-e DB_PORT=5433` then `DB_PORT=5432`. Why does publishing a port on the host (if configured) not change the internal PostgreSQL port?

**Exercise 7 — Secret paths.** Point out the host source file and in-container target in `db`/`client` for `db_password`. If you only set `DB_PASSWORD_FILE` and omit `client.secrets`, what error will the script observe?

**Exercise 8 — Readiness vs authentication.** DB `pg_isready` is healthy, yet the client reports authentication failed. Name three layers to inspect and explain why a healthcheck should not be treated as a password test.

**Exercise 9 — One-time SQL init.** After the first run, edit `001_schema.sql` to add another seed row and run `docker compose restart db`. Why does the new seed not appear on the old volume? What is the right way to change schemas?

**Exercise 10 — Persisting data across `down`.** Run the client to insert several records, run `docker compose down`, then `up`. Verify whether data remains. What does `down --volumes` do, and why must it not be run on a database holding real data?

**Exercise 11 — Recreating the DB container.** Recreate `db` while keeping the named volume. Why can the IP change while `DB_HOST=db` remains valid? How must the app handle already-closed connections?

**Exercise 12 — Privileges and password rotation.** An operator changes `db_password.txt`, but the database was initialized earlier. Explain why the new secret can cause the client to fail and outline a safe SQL/secret/client password rotation sequence.

**Exercise 13 — Network segmentation.** Design three services `proxy`, `api`, and `db` with `frontend`/`backend` networks so `proxy` cannot directly reach the DB while `api` connects to `db:5432`. Check which networks each service must join.

**Exercise 14 — Dev vs managed database.** When switching from a PostgreSQL service in Compose to a managed database, how must `DB_HOST`, `DB_PORT`, secrets, and TLS change? Why should `DB_HOST=localhost` not be kept?

**Exercise 15 — Investigating network and business-layer errors.** Write a diagnostic procedure for five errors: DNS cannot find `db`, connection refused, password authentication failed, database does not exist, and table does not exist. Show suitable check commands without exposing secrets.

**Exercise 16 — CI testing.** Propose steps to check source files, `docker compose config -q`, `up -d --wait db`, running the client service via profile, verifying exit codes/SQL, and cleaning up without unintentionally deleting volumes. If tests re-run, how will you control seed data and prevent duplicate records?

**Completion criteria:** You correctly specify the **service name** and **internal port** for clients on the Compose network, distinguishing them from hostnames/host ports; provide credentials via secret files at the proper targets; verify both healthchecks and real SQL; understand init SQL runs only on fresh data directories; preserve named volumes; and troubleshoot DNS, port, auth, schema, and readiness errors without exposing ports or deleting data indiscriminately.

## Key Takeaways

**In Docker Compose, applications connect to a same-network database using the service name and the port the database listens on inside its container — e.g., `db:5432` — not the application container's `localhost` and not a host-published port.** Supply `DB_HOST`, `DB_PORT`, `DB_NAME`, and `DB_USER` through runtime config; supply passwords via secret files/secret managers and have the application actively read credentials. `depends_on: service_healthy` coordinates startup, but does not prove SQL authentication or automatically retry after DB interruptions. PostgreSQL init scripts belong to the **fresh data lifecycle**, whereas application connections happen throughout the operational lifecycle; use migrations for schema changes and rotation workflows for credentials. Verify connectivity with real SQL queries, keep data in named volumes, and publish host ports only when there is an evaluated requirement.
