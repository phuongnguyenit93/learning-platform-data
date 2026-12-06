# Declaring Database Services with Appropriate Images and Volumes in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Database and Initialization  
> **Lesson:** Declaring Database Services with Appropriate Images and Volumes

## Learning Objectives

After this lesson, you can:

1. Select a **database image** with provenance, version, and architecture suitable for development or integration testing environments.
2. Declare a PostgreSQL service in Compose with `image`, `environment`, `secrets`, `networks`, `volumes`, and `healthcheck`, understanding the distinct role of each component.
3. Explain why the **mount destination path must match the data directory the image actually uses**, rather than an arbitrary path.
4. Distinguish between **named volume**, **bind mount**, **anonymous volume**, and **tmpfs**, choosing the appropriate storage location for a database and avoiding data loss when containers are recreated.
5. Know when the PostgreSQL image's initialization mechanism runs and why changing `POSTGRES_USER`, `POSTGRES_DB`, or adding SQL init scripts **does not re-initialize a volume that already contains a cluster**.
6. Stand up a stack with PostgreSQL and a dedicated test client in the `test` profile; initialize schema/seed data, query across the Docker network, and prove that data persists across `up --force-recreate` and `down`/`up`.
7. Read `docker compose ps`, `docker volume inspect`, `docker container inspect .Mounts`, and logs to diagnose path, permission, version, healthcheck, credential, and data directory errors.
8. Distinguish **data durability across container lifecycles** from **backup/restore**, migrations, and security requirements in real operational environments.

## 1. The Problem: New Container, Same Data

In a multi-container Docker Compose system, APIs/workers can be replaced daily; the database, however, holds records that must persist across deployments or repeated test runs.

Suppose you run:

~~~bash
docker compose up -d
docker compose up -d --force-recreate db
~~~

The database container may get a new ID after the second command. Data will be preserved if the new container **reattaches the exact same persistent source at the exact data directory**, the image is compatible with the existing cluster, and no delete/corrupt operation occurs.

Conversely, the following situations easily make data appear "lost":

- The database writes into the container's writable layer instead of a persistent mount.
- The volume is mounted at `/data`, while PostgreSQL actually uses `/var/lib/postgresql/data`.
- You change the Compose project name, causing Compose to create a **named volume with a new name**.
- You change the image major version, making the layout/data format incompatible.
- You run `docker compose down -v` or `docker volume rm`.
- You change the `PGDATA` variable, mount source, or run against a different Docker Engine/context.
- You assume init SQL will re-run after a cluster already exists, so you do not see the new schema.

The goal of this lesson is not merely "getting a PostgreSQL container running," but **accurately declaring the boundary between the image, the database process, and persistent data**.

### Overview Diagram

~~~mermaid
flowchart TB
    A["API / worker"] -->|"db:5432 on backend network"| DB["Container db<br/>PostgreSQL 17"]
    T["Test client in test profile"] -->|"db:5432"| DB
    S["Compose secret<br/>db_password"] -->|"POSTGRES_PASSWORD_FILE"| DB
    V[("Docker named volume<br/>pg_data")] <-->|"mount /var/lib/postgresql/data"| DB
    I["Image postgres:17-alpine"] --> DB
    H["healthcheck pg_isready"] --> DB
~~~

In the diagram:

- The image provides the PostgreSQL software, entrypoint, and accompanying tools.
- The container runs the process and configuration at a given point in time.
- The volume stores the database cluster files **outside the lifecycle of the container's writable layer**.
- The secret provides the initial password, while the network limits which services have direct communication paths in the Compose topology.
- The healthcheck reports readiness signals according to the chosen check, **not replacing an SQL integration test**.

## 2. Choosing a Database Image Before Writing `compose.yaml`

### 2.1. Prefer Images with Clear Provenance

For PostgreSQL, for example using the Docker Official Image:

~~~yaml
services:
  db:
    image: postgres:17-alpine
~~~

Choose an image based on the following criteria:

| Criterion | Question to Answer |
| --- | --- |
| **Provenance** | Who publishes the image, and does it have documentation, a security policy, and updates? |
| **Major version** | Which PostgreSQL major versions do the project's application/drivers/migrations support? |
| **Variant** | Is Alpine or Debian-based better suited for the project's extensions, locales, native libraries, and debugging tools? |
| **Architecture** | Does the manifest support Linux/amd64, Linux/arm64, or the platform used by runners/developers? |
| **Updatability** | Is there a plan for minor patch updates, compatibility testing, and image re-release? |
| **Volume layout** | Which data directory does the image use, how is `PGDATA` set, and is there a Dockerfile `VOLUME`? |
| **Entrypoint/init** | Does the image support `POSTGRES_*`, `_FILE`, and `/docker-entrypoint-initdb.d` according to that version's documentation? |

In the hands-on lab, `postgres:17-alpine` is chosen to provide a clear data directory path illustration. This is **not a claim that PostgreSQL 17 is the latest version** or the best choice for every project.

### 2.2. Distinguishing Major Tags, Minor Tags, and Digests

For example:

~~~yaml
image: postgres:17-alpine
~~~

This tag stays on the PostgreSQL 17 branch with the Alpine variant, but it can be updated over time. That is convenient for getting patches, while also meaning the same tag string **does not necessarily point to the same image digest forever**.

In CI/production where strict reproducibility is required, you can pin an image by a verified digest:

~~~yaml
# Syntax illustration; do not use a fake digest as a real image.
image: postgres:17-alpine@sha256:<digest-da-xac-minh>
~~~

The line above **will not run until the placeholder is replaced with a real digest**. For multi-platform images, select the manifest/digest matching your platform policy. Never invent digests in operational configurations.

Do not use `latest` for a database if you need to control major upgrades: an unintended change could push a cluster into an unprepared upgrade process.

### 2.3. Trade-offs Between Alpine and Debian-Based Images

| Variant | Typically Suitable For | Things to Check |
| --- | --- | --- |
| `postgres:17-alpine` | Simple labs, environments needing compact images | musl libc, native packages/extensions, locales, and diagnostic tools |
| A Debian-based PostgreSQL 17 tag | Library/extension ecosystems requiring glibc or Debian packages | Image size, package list, and patching policy |
| Custom-built database image | Needing custom extensions, CA certificates, or packaged configuration | Dockerfile, base image updates, SBOM/scanning, provenance |
| Image from another vendor | Having support contracts or specialized features | Entrypoint, environment variables, data paths, and upgrade path **may differ** |

Do not assume that every image containing PostgreSQL supports the same `POSTGRES_PASSWORD_FILE` variable or the same mount target. When switching images/vendors, re-read **that image's documentation** and verify with an actual container.

### 2.4. Distinguishing an Image Patch Update from a Database Major Upgrade

Recreating a container using the same PostgreSQL 17 major version and the existing volume is a normal persistence test. However, switching from one major version to another cannot be treated as "just change the tag and run `up`."

A PostgreSQL cluster's data format depends on the major version. A major upgrade generally requires a PostgreSQL-supported procedure such as `pg_upgrade` or dump/restore, along with backups, validation, and a rollback plan.

**Rule:** Pin the version used to build the lab, and do not arbitrarily change the major version while verifying volume lifecycle behavior.

## 3. Four Storage Locations and Their Suitability for Databases

| Storage Source | Compose Syntax | Behavior on Recreate | Recommendation for PostgreSQL |
| --- | --- | --- | --- |
| **Container writable layer** | No data directory mount | Can be lost when the old container is removed | **Do not use** for data that must persist |
| **Named volume** | `pg_data:/var/lib/postgresql/data` | Preserves data if the volume is reattached properly | **Sensible default choice** for local Compose |
| **Bind mount** | `./pg-data:/var/lib/postgresql/data` | Persists on host path if source/permissions are valid | Use when there is a specific reason to manage data from the host |
| **Anonymous volume** | `- /var/lib/postgresql/data` | May exist, but hard to reattach reliably across `down`/`up` | Not preferred for critical state |
| **tmpfs** | `tmpfs: ["/var/lib/postgresql/data"]` | Data does not persist across mount lifecycle | **Do not use** for DBs requiring durability |

### 3.1. What Is a Named Volume?

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}
~~~

`pg_data` on the left side is the **Compose volume key**; `/var/lib/postgresql/data` is the **path inside the container** used by PostgreSQL 17 per the image's default configuration.

Compose typically creates the actual volume prefixed with the project name, for instance:

~~~text
database_init_lab_pg_data
~~~

when the project name is `database_init_lab`. However, the real name also depends on `name`/`-p`/`COMPOSE_PROJECT_NAME` or `volumes.<key>.name`. Check `docker volume ls` and `.Mounts`; **do not guess names and accidentally delete the wrong volume**.

### 3.2. Are Bind Mounts Suitable?

Example:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: bind
        source: ./local-pgdata
        target: /var/lib/postgresql/data
        bind:
          create_host_path: false
~~~

A bind mount stores data at a host path and can be appropriate when the operations team actively manages that filesystem. However, it introduces extra responsibilities:

- Create the source path beforehand to avoid accidentally creating an empty directory due to a typo.
- Ensure proper UID/GID, access permissions, SELinux/ACLs, and filesystem semantics.
- On Docker Desktop macOS/Windows, file sharing across the VM can introduce latency and I/O semantics different from native Linux; databases with heavy small I/O, `fsync`, and file locks should be **evaluated separately**, typically favoring named volumes when host binds are unnecessary.
- With a remote Docker Engine, the source path resides on the Engine/daemon side; a path on your laptop does not automatically become the mount source on the remote machine.

Do not manually edit files inside the PostgreSQL data directory while the database is running. If you need to export data, use backup/database interfaces rather than editing disk files like text.

### 3.3. Why Not Rely on Default Anonymous Volumes?

Some official images declare `VOLUME` in their Dockerfile. If a user does not explicitly attach a named volume to the exact data directory, Docker may create an **anonymous volume**. While the data is not necessarily stored in the container's writable layer, when the container is removed and recreated, the old volume may be orphaned and **not automatically reattached by a stable name within the Compose project**.

For reproducible and observable results:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

is generally better than relying on an Engine-created anonymous volume behind the scenes.

### 3.4. Tmpfs Is Not Durable Database Storage

Tmpfs is useful for temporary intermediate files that do not need persistence and require explicit memory limits. However, a database needs durability across failures/recreates. Mounting the PostgreSQL data directory on tmpfs is only suitable for **one-off test scenarios that intentionally accept data loss**, not for stateful development setups or production.

Tmpfs also does not guarantee that data always stays strictly in RAM, cannot be swapped, or is encrypted by default. Do not choose tmpfs merely because a short benchmark shows low write latency.

## 4. The Right **Data Directory Path** Matters More Than the Volume Name

### 4.1. PostgreSQL 17 in the Lab

For the `postgres:17-alpine` image and the default configuration used in this lesson:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data
~~~

The mount target `/var/lib/postgresql/data` matches the data location expected by the image. If you set `PGDATA` yourself, verify the actual location:

~~~yaml
environment:
  PGDATA: /var/lib/postgresql/data/pgdata
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

This configuration illustrates a `pgdata` subdirectory **inside the volume**, which can be useful when path control is needed; however, do not add `PGDATA` unnecessarily, and do not assume it applies to every image/version.

### 4.2. Anti-pattern: Mounting a Volume While the Application Writes Elsewhere

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/archive

volumes:
  pg_data: {}
~~~

Here, PostgreSQL does not automatically switch its data directory to `/archive` just because that volume exists. The container may write data to `/var/lib/postgresql/data` via an auto-created volume or another source, leaving `pg_data` empty when you inspect it.

The right question is: **do the `PGDATA` value and `.Mounts[].Destination` correspond to each other?**

### 4.3. Do Not Blindly Copy Mount Paths to Another Major Version

The default directory layout of the Docker Official Image can change across major versions, notably in newer PostgreSQL releases. Before switching an image to major version 18 or another version, read the image documentation for that **specific** version regarding `PGDATA`, `VOLUME`, and recommended mount paths. Do not treat a PostgreSQL 17 snippet as a permanent contract across all versions.

### 4.4. Volume Mounts Can Obscure Existing Image Contents

When mounting a volume onto a container path, the contents of the mount source become what is visible at the target; existing files in the image at that same target can be hidden. For a new volume, Docker has an initial data copy-up mechanism in certain cases, but you should not rely on it to create database schemas.

**Database initialization must be verified via logs and SQL queries**, not by assuming a volume automatically copies a default directory.

## 5. Image Entrypoint and First-Time PostgreSQL Initialization

The PostgreSQL Docker Official Image has an entrypoint mechanism that accepts environment variables to create the cluster/user/database when **the data directory does not yet contain an initialized cluster**.

Common variables in the image line used for this lesson:

| Variable | Role on First Init | Limitation |
| --- | --- | --- |
| `POSTGRES_USER` | Initial database superuser name created by the entrypoint | Does not automatically rename owners/users on an existing cluster |
| `POSTGRES_DB` | Initial database created | Does not automatically rename an existing database |
| `POSTGRES_PASSWORD` | Initial password; sensitive if placed directly in config | Does not automatically reset the password of an existing cluster |
| `POSTGRES_PASSWORD_FILE` | Path to a file containing the password for the entrypoint to read | Requires the file to actually exist and the image to support the `_FILE` suffix |
| `PGDATA` | Data directory PostgreSQL will use | Must be consistent with the volume mount and image layout |
| `POSTGRES_INITDB_ARGS` | Additional arguments for `initdb` during first init | Has no effect to re-run `initdb` on a volume with an existing cluster |

**Important:** These initialization variables primarily take effect when the entrypoint encounters an **uninitialized data directory**. Modifying them after a cluster already exists **does not change the user/password/schema/database** of existing data.

### 5.1. First-Run and Subsequent Lifecycle Model

~~~mermaid
flowchart TD
    S["PostgreSQL container starts"] --> Q{"Does PGDATA already contain a cluster?"}
    Q -->|"No"| I["initdb + create user/database"]
    I --> SQL["Run /docker-entrypoint-initdb.d files"]
    SQL --> P["Start main PostgreSQL server"]
    Q -->|"Yes"| SKIP["Skip first-run initialization"]
    SKIP --> P
    P --> R["Accept connections on port 5432"]
    R --> C["Stop / recreate container"]
    C --> S
~~~

A new volume may require initialization. An old volume containing an initialized database requires the new container to **reuse** that data.

### 5.2. SQL and Shell Scripts in `/docker-entrypoint-initdb.d`

The PostgreSQL image supports executing certain types of initialization files located in `/docker-entrypoint-initdb.d` during first-time cluster initialization via the image's entrypoint mechanism.

Example:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
  - type: bind
    source: ./db/init
    target: /docker-entrypoint-initdb.d
    read_only: true
    bind:
      create_host_path: false
~~~

These are two mounts with **different roles**:

- `pg_data`: stores the persistent database cluster.
- `./db/init`: collection of scripts used for **first-time initialization**, not for storing database data files.

Do not mount `./db/init` over `/var/lib/postgresql/data`. And do not use init scripts as a migration tool on every deployment: they are **not designed to re-run on an existing cluster**.

### 5.3. Mid-Initialization Failures Can Leave an Incomplete Cluster

If `initdb` finishes creating the data directory structure, and a subsequent SQL script fails, the next startup may see that the cluster already exists and **skip re-running the remaining scripts**.

Remediation procedure:

1. Read the logs to find the first failing file and statement.
2. Inspect the actual database/schema state.
3. If it is a completely disposable empty test environment and deletion is permitted, reset the volume through a controlled procedure.
4. If data already exists, **do not delete the volume**: fix it using reviewed migrations/SQL with backup/rollback.

Do not increase healthcheck retries to resolve deterministic SQL init errors.

## 6. Which Fields Does a Compose Database Service Need?

Short illustrative example:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

What you need to understand for each field:

| Field | Role | Common Mistake |
| --- | --- | --- |
| `image` | Selects binary/entrypoint/version/variant | Using `latest` and causing uncontrolled major upgrades |
| `restart` | Restart policy when the container exits under conditions | Treating a restart loop as an automatic fix for any database error |
| `environment` | Configures entrypoint/process | Thinking `POSTGRES_PASSWORD_FILE` changes an existing cluster's password |
| `secrets` | Supplies secret files into the container | Thinking local Docker Compose includes a centralized secret manager by default |
| `volumes` | Mounts persistent data at the right target | Mounting the volume to the wrong path or deleting it with `down -v` |
| `networks` | Internal communication path for app/client | Assuming `expose` acts as a firewall |
| `healthcheck` | Periodic readiness probe | Thinking `pg_isready` proves all SQL, auth, and schemas are valid |
| `ports` *(omitted)* | Does not publish DB via a host port | Adding `5432:5432` even though apps only need internal communication |

A database can run fine **without `ports`**. Other services on the same network use `db:5432`. For administration from the host, consider a dedicated secure access path as required instead of exposing the database on all interfaces by default.

## 7. Reproducible Lab: PostgreSQL + Test Client

The lab consists of:

- `db`: PostgreSQL 17 on a named volume, password from secret, healthcheck.
- `db-client`: a PostgreSQL client container running **once** under the `test` profile, connecting to the DB via Docker DNS.
- `db/init/001_schema.sql`: SQL to create the table schema and seed data **only when the volume does not yet have a cluster**.

The lab does not publish the PostgreSQL port to the host and does not build a custom image; all files can be created with an editor and run via Compose.

### 7.1. Directory Structure

~~~text
database-init-lab/
├── compose.yaml
├── .gitignore
├── db/
│   └── init/
│       └── 001_schema.sql
└── secrets/
    └── db_password.txt
~~~

Create the directories with Bash/Zsh:

~~~bash
mkdir -p database-init-lab/db/init database-init-lab/secrets
cd database-init-lab
printf '%s' 'local-demo-only-change-me' > secrets/db_password.txt
~~~

With PowerShell:

~~~powershell
New-Item -ItemType Directory -Force database-init-lab\db\init | Out-Null
New-Item -ItemType Directory -Force database-init-lab\secrets | Out-Null
Set-Location database-init-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This is a **lab-only** password. In real environments, choose a strong secret, manage its lifecycle/permissions through an appropriate system, and never commit it to the repository.

The `.gitignore` file:

~~~gitignore
secrets/
.env
~~~

**You do not need to pre-create a host data directory** because the lab uses a named volume, not a data directory bind mount.

### 7.2. The `db/init/001_schema.sql` File

~~~sql
CREATE TABLE IF NOT EXISTS demo_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO demo_events (message)
VALUES ('seeded-on-first-init');
~~~

The script creates a table and inserts an initial marker. Do not treat `CREATE TABLE IF NOT EXISTS` as a migration framework; it does not thoroughly check schema differences or versions, and the `INSERT` here would still create a new row **if an operator manually re-ran the SQL**.

In the Docker Official Image's standard workflow, `001_schema.sql` is placed into the first-run init mechanism. Once the cluster exists, restarting or recreating the container **does not automatically re-run this SQL**.

### 7.3. Complete `compose.yaml` File

~~~yaml
name: database_init_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/init
        target: /docker-entrypoint-initdb.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - backend
    stop_grace_period: 30s
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U app -d appdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  db-client:
    profiles: ["test"]
    image: postgres:17-alpine
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -v ON_ERROR_STOP=1 \
          -c 'SELECT id, message FROM demo_events ORDER BY id;'
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: app
      PGDATABASE: appdb
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.4. Reading the Configuration by Data Flow

~~~mermaid
flowchart LR
    C["db-client (profile test)"] -->|"PGHOST=db:5432"| D["db / postgres:17-alpine"]
    PASS["db_password file secret"] -->|"read as file"| D
    PASS -->|"read for client connection"| C
    INIT["./db/init/001_schema.sql"] -->|"read-only first-run scripts"| D
    D -->|"data files"| V[("pg_data named volume")]
~~~

Key constraints:

1. `db` has no profile, so `docker compose up -d` creates/starts the database.
2. `db-client` belongs to the `test` profile and does not run during a default `up -d`.
3. `pg_data` is mounted to the **PostgreSQL 17 data directory**.
4. `./db/init` is mounted **read-only** at the init scripts directory, not the data path.
5. `db_password` is granted only to services that actually need to read it; the demo client is granted the secret to test an authenticated connection.
6. PostgreSQL does not publish `5432` to the host; the client connects using the Docker DNS hostname `db` on the `backend` network.
7. `stop_grace_period: 30s` gives the database process a configured extra grace period to shut down; it does not replace backup/transaction design.
8. `pg_isready` checks the listener and ability to accept connections, **not SQL data or password validity**.

### 7.5. Why Use `$$` in the Client Command?

In Compose:

~~~yaml
command:
  - |
    export PGPASSWORD="$$(cat /run/secrets/db_password)"
    psql -v ON_ERROR_STOP=1 -c 'SELECT 1;'
~~~

`$$` escapes the `$` sign so Compose does not interpolate it as a host variable; after Compose processes it, the shell **inside the client container** receives `$(cat /run/secrets/db_password)` and reads the secret file contents.

The `psql` command uses `PGHOST`, `PGUSER`, `PGDATABASE`, and `PGPORT` to connect to the DB. The `PGPASSWORD` variable is created inside the test client process without putting the secret value into Compose YAML.

`PGPASSWORD` is convenient for a lab; in real operations, consider `PGPASSFILE`, a secret provider, and secure process environment management according to security policy. Never print password values or the entire environment into logs.

## 8. Starting Up and Verifying First-Run Initialization

### 8.1. Checking the Docker Context and Compose Model

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

A successful `config --quiet` confirms that the configuration is valid at the Compose model level; it **does not prove** that the image can run, the mounts are right, or the SQL has executed.

**Security:** `docker compose config` can print environment values or sensitive configuration if you place secrets improperly. Do not post the full output to public CI logs.

### 8.2. Starting the Database

~~~bash
docker compose up -d db
docker compose ps -a
docker compose logs --timestamps --tail=120 db
~~~

On the first run, logs typically show `initdb` running and files under `/docker-entrypoint-initdb.d` executing; afterwards, the main PostgreSQL server starts.

Do not query SQL the instant the container shows `Up`: the database may still be `starting`. Wait for healthy status with:

~~~bash
docker compose ps
~~~

or, if your Compose plugin version supports it:

~~~bash
docker compose up -d --wait db
~~~

If the database becomes `unhealthy`, read the logs and healthcheck output before increasing `retries`. Errors in SQL init, passwords, mount permissions, or data formats will not go away just by waiting more times.

### 8.3. Querying SQL Directly Inside the Container

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

Sample output:

~~~text
 id |        message
----+----------------------
  1 | seeded-on-first-init
(1 row)
~~~

This command uses a Unix-domain socket/local connection inside the container per the image/lab's default auth policy. If you have customized PostgreSQL authentication, provide credentials as permitted.

To verify the actual cluster/database connected:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user, version();"
~~~

Do not rely solely on `ps` or `pg_isready` to conclude that tables have been created.

### 8.4. Running the Standalone Client to Verify Docker Network and Password

Once the database is healthy:

~~~bash
docker compose run --rm --no-deps db-client
~~~

The expected output also includes the `seeded-on-first-init` marker. Here:

- `db-client` is **explicitly targeted**, so it can be run without enabling the entire `test` profile.
- `--no-deps` indicates that the DB is already started and verified; Compose does not need to restart dependencies when running the client.
- `--rm` removes the one-off client container; it **does not delete `pg_data`**.
- Publishing the DB port to the host is not needed for the client to reach `db:5432`.

If you want Compose to evaluate dependencies itself, omit `--no-deps`; still inspect status/health/logs to verify when errors occur.

## 9. Inspecting the Named Volume and Actual Mounts on the Engine

### 9.1. Finding the Right Volume

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=database_init_lab"
~~~

The actual volume name for the lab typically looks like:

~~~text
database_init_lab_pg_data
~~~

If `-p` or a different project name variable is used, the name can change. Take the **actual name** from the `docker volume ls` output.

Inspect:

~~~bash
docker volume inspect database_init_lab_pg_data
docker volume inspect database_init_lab_pg_data --format '{{.Name}} {{.Driver}} {{.Mountpoint}}'
~~~

`Driver=local` is typically the simple Docker-managed choice. `Mountpoint` belongs to the Docker Engine and may be a path **inside Docker Desktop's VM** or on a remote daemon, not necessarily directly on the host where you type the CLI commands.

### 9.2. Inspecting the `db` Container

Get the ID:

~~~bash
docker compose ps -q db
~~~

Replace `DB_CONTAINER_ID` with the real value:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

You should see at least:

| Mount | `Type` | `Destination` | Meaning |
| --- | --- | --- | --- |
| `pg_data` | `volume` | `/var/lib/postgresql/data` | Database cluster/data files |
| `./db/init` | `bind` | `/docker-entrypoint-initdb.d` | Read-only init scripts |

A secret mount may also appear depending on Engine/Compose; do not treat having exactly two mounts as a mandatory condition.

### 9.3. Connecting Source and Data

A complete verification flow is:

~~~text
docker compose config → expected mount target
                   │
                   ▼
docker compose ps -q db → container ID
                   │
                   ▼
docker container inspect ID → .Mounts
                   │
                   ▼
docker volume inspect actual name → driver / labels
                   │
                   ▼
psql SELECT marker → actual data
~~~

A properly named volume alone is not enough to prove PostgreSQL is **using** it. Cross-check `Destination` against the image's data directory.

## 10. Recreating the Container: Does the Data Survive?

### 10.1. Writing an Additional Marker After DB Initialization

~~~bash
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO demo_events (message) VALUES ('written-before-recreate');"
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

You should now expect **two rows**: the marker from first-run init and the marker written afterward.

### 10.2. Recording the Container ID Before Replacement

~~~bash
docker compose ps -q db
~~~

You can save the ID in your notes. With Bash/Zsh:

~~~bash
DB_BEFORE="$(docker compose ps -q db)"
printf "before=%s\n" "$DB_BEFORE"
~~~

PowerShell:

~~~powershell
$dbBefore = docker compose ps -q db
Write-Output "before=$dbBefore"
~~~

### 10.3. Intentionally Recreating the Database Container

~~~bash
docker compose up -d --force-recreate db
docker compose ps -a
docker compose logs --timestamps --tail=60 db
~~~

Wait for the DB to become healthy, then get the new ID:

~~~bash
docker compose ps -q db
~~~

In Bash:

~~~bash
DB_AFTER="$(docker compose ps -q db)"
test "$DB_BEFORE" != "$DB_AFTER" && echo "container recreated"
~~~

PowerShell:

~~~powershell
$dbAfter = docker compose ps -q db
Write-Output "container changed: $($dbBefore -ne $dbAfter)"
~~~

**A new ID differing from the old ID** is proof that Compose replaced the container. However, you still need to check the volume and contents.

### 10.4. Querying the Markers After Recreate

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
docker compose run --rm --no-deps db-client
~~~

Both markers are expected to remain:

~~~text
seeded-on-first-init
written-before-recreate
~~~

And PostgreSQL logs **do not re-run the full first-run initialization** because the data directory on `pg_data` already has a cluster.

Do not conclude the volume is broken if the result differs from expectations before checking the project name, volume source, data directory, and connected database.

### 10.5. Cross-Checking `.Mounts` After Recreate

~~~bash
docker compose ps -q db
docker volume inspect database_init_lab_pg_data --format '{{.Name}}'
~~~

Use the new ID to inspect `.Mounts`. Before and after must show the same volume name and destination.

| Evidence | Before Recreate | After Recreate | Expected |
| --- | --- | --- | --- |
| Container ID | ID A | ID B | **Different** |
| Volume name | `..._pg_data` | `..._pg_data` | **Same** |
| Destination | `/var/lib/postgresql/data` | `/var/lib/postgresql/data` | **Same** |
| Init marker | Present | Present | **Same** |
| Post-init marker | Present | Present | **Same** |
| DB readiness | Healthy before test | Healthy before query | Pass |

This test only proves **persistence within the same Docker Engine and the same volume**; it does not prove data recovery after host failure or migration to another machine.

## 11. `down`/`up` and the Risk of Deleting Volumes

### 11.1. Stopping/Removing Containers While Keeping Named Volumes

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=database_init_lab"
docker compose up -d db
docker compose ps
~~~

By default, `docker compose down` removes project-managed containers and networks, **but does not remove named volumes** declared under top-level `volumes`. On `up`, Compose finds and reattaches the same source if the project/volume name has not changed.

After the DB is healthy, verify:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

### 11.2. `down -v` Is a Data-Destructive Operation

~~~bash
docker compose down -v
~~~

The command above requests removing **Compose-declared named volumes** and anonymous volumes attached to Compose-managed containers within removable scope; external volumes are not removed by Compose via that mechanism.

**Do not run this command during a persistence test while data is still needed.** Use it only to reset a **disposable test environment** after verifying the exact Docker context, project name, data source, and cleanup policy.

For real PostgreSQL instances, ensure backups/restores are in place before any volume-destructive operation. A named volume is not protection against accidental deletion commands.

### 11.3. Changing the Project Name Does Not Necessarily Mean Data Loss

With the default project `database_init_lab`, the volume may be named `database_init_lab_pg_data`.

If you run:

~~~bash
docker compose -p database_init_ci up -d db
~~~

Compose may create a new source named `database_init_ci_pg_data`. The database appears as if on first-run init. The old source may still sit on the Engine.

Verify:

~~~bash
docker volume ls
docker volume inspect database_init_lab_pg_data
docker volume inspect database_init_ci_pg_data
~~~

**Do not delete the old volume before confirming where the actual data resides.** If external/shared volumes are needed, design ownership/lifecycle explicitly rather than arbitrarily sharing one volume across multiple projects.

## 12. Connecting to the Database Over Compose Network and Ports

### 12.1. Container-to-Container Uses Service Name and Container Port

In the lab, the client connects to:

~~~text
host = db
port = 5432
~~~

The hostname `db` is resolved by Docker DNS for containers on the same user-defined network `backend`. Do not use `localhost:5432` inside `db-client`: `localhost` there refers to **the `db-client` container itself**.

Similarly, if you later add an API service:

~~~yaml
services:
  api:
    image: example/api:tested
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
~~~

This snippet only illustrates **connectivity/environment variables**; `example/api:tested` is not a provided image to run the lab. A real application must have its own driver and retry/health logic.

### 12.2. Databases Do Not Need Published Ports for Same-Network Services

The setting:

~~~yaml
ports:
  - "5432:5432"
~~~

publishes a container port to the host with bind scope depending on Engine configuration. It is **unnecessary** when only APIs/clients inside the `backend` network connect to the database.

If administration from the **host itself** is needed on a separate lab, you can use:

~~~yaml
ports:
  - "127.0.0.1:5433:5432"
~~~

The host uses `127.0.0.1:5433`, while other containers on `backend` still use `db:5432`. Loopback binding limits publish scope compared to all interfaces, **but is not authentication**; other processes on the host can still connect, and specific Docker/network configurations must be checked.

### 12.3. `expose` Is Not a Firewall

~~~yaml
expose:
  - "5432"
~~~

`expose` primarily documents ports intended for internal service use; it does not replace the app actually listening, does not filter same-network peers, and does not publish to the host. Adding or removing `expose` is not a way to protect a database from an untrusted container attached to the same network.

To reduce the attack surface, connect the DB only to services that need it, avoid publishing host ports unnecessarily, and still configure proper authentication/authorization.

## 13. Healthcheck, `depends_on`, and When the DB Is Ready

### 13.1. What Does `pg_isready` Check?

Example healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
~~~

It checks **whether the PostgreSQL server is accepting connections per the `pg_isready` probe**. A successful return **does not prove** that:

- The application's password is correct.
- The user has sufficient privileges to create/write tables.
- Schemas/migrations have completed.
- Required seed data is present.
- The API can execute end-to-end business transactions.

Therefore, the lab still needs `psql SELECT` to check data and `db-client` to verify connections from another container using the secret-file password.

### 13.2. `depends_on.condition: service_healthy` Is Not Reconnect Logic

The declaration:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

makes Compose wait for the DB to become healthy **during the startup phase of the dependent service** as supported by Compose.

Afterward, if the DB restarts or the network is interrupted, the application must handle connection errors, timeouts, reconnects, transaction retries, and idempotency itself. `depends_on` does not automatically replay failed SQL requests.

### 13.3. Do Not "Fix" a Failing Database Init by Increasing Retries Infinitely

If `pg_isready` fails repeatedly, inspect:

~~~bash
docker compose logs --timestamps --tail=150 db
docker compose ps -a
~~~

Errors caused by invalid SQL, data directory permissions, a full disk, or incompatible database files will not resolve themselves just by raising `retries: 10` to `100`.

Conversely, if valid initialization genuinely takes longer in CI, measure it and adjust `start_period`/`timeout` reasonably, with a test deadline and alerts if startup exceeds thresholds.

## 14. Image, Volume, and File Permission Pitfalls

| Symptom | Hypothesis to Check | Remediation |
| --- | --- | --- |
| PostgreSQL runs `initdb` on every start | Volume not reattached properly, project name changed, wrong data path | Inspect volume Name/Destination and `PGDATA` |
| `database files are incompatible with server` | Image major version changed while reusing old cluster | Restore matching image version; plan migration/upgrade |
| `Permission denied` on PGDATA | UID/GID, bind mount, ACL/SELinux, or read-only | Inspect `.Mounts`, user, source permissions, and host policy |
| `initdb: directory exists but is not empty` | Mount path has stray files or invalid PGDATA structure | Check contents/PGDATA; do not delete unbacked-up data |
| `password authentication failed` | Wrong password/role; old volume holds initial credentials | Check connection/auth, reset via permitted SQL |
| Changing `POSTGRES_PASSWORD_FILE` did not change DB password | Init variable does not re-apply on existing cluster | Use `ALTER ROLE` per security workflow |
| Added `002_more.sql` but table does not exist | Init scripts only run on first cluster initialization | Run a managed migration |
| DB unhealthy despite logs showing server running | Healthcheck has wrong host/user/db/timeout, or init unfinished | Inspect `.State.Health.Log`, verify actual probe |
| Docker reports port already allocated | Another container/process publishes the same host port | Do not publish DB if unnecessary; pick another host port |
| `db-client` cannot resolve `db` | Wrong network, project/target service, or Docker DNS | `docker compose config`, inspect Networks |
| `db-client` opens TCP but query fails | Auth/schema/permission mismatch | `psql` with actual user/db, read exact error |
| `docker volume inspect` shows unfamiliar mountpoint | Docker Desktop VM or remote daemon | Check active Docker context; do not edit DB files directly |
| `docker volume ls` shows volume but DB is empty | Attached wrong volume or database/schema | Cross-check `.Mounts`, `current_database()`, query marker |
| Container stopped after `down` but data persists | `down` keeps named volumes by default | `docker volume ls` then `up` |
| Data lost after `down -v` | Requested removal of project-owned volumes | Restore from backup if available; improve cleanup policy |
| Postgres data on bind mount very slow on Desktop | VM file sharing, heavy small-file I/O/fsync | Consider named volume; benchmark real workload |
| New CI job sees empty DB | Ephemeral runner/Engine, separate volume/project | Seed data per job; do not rely on state from old runners |
| `restart: always` causes continuous error loop | Root cause unfixed; entrypoint keeps failing | Read logs/ExitCode before changing restart policy |

### 14.1. Investigation Chain Before Concluding Data Is Lost

~~~text
1. Correct Docker context / Engine?
                  │
                  ▼
2. What is the actual project name?
                  │
                  ▼
3. Did the image tag/major version change?
                  │
                  ▼
4. docker compose config: volume target and PGDATA?
                  │
                  ▼
5. docker volume ls/inspect: which volume is the real source?
                  │
                  ▼
6. docker container inspect .Mounts: which source is DB using?
                  │
                  ▼
7. docker compose logs: fresh init or existing cluster?
                  │
                  ▼
8. psql SELECT: right database/user/schema/marker?
                  │
                  ▼
9. Only then decide on recovery, migration, or fixing mounts
~~~

Do not delete an "old-looking" volume immediately when a database appears empty: it may contain **the exact old data you are looking for**.

### 14.2. Reading Key Metadata

~~~bash
docker compose ps -q db
docker volume ls
docker volume inspect database_init_lab_pg_data
~~~

Take the actual container ID, then run:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
docker container inspect DB_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect DB_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restartCount={{.RestartCount}}'
~~~

- `.Mounts` shows `Type`, `Name`, `Source`, `Destination`, and `RW`.
- `.State.Health` shows probe results if the image/service defines a healthcheck.
- `ExitCode`/`OOMKilled`/`RestartCount` help distinguish crashes, OOMs, and healthcheck failures, though a single value alone does not prove root cause.

## 15. Backup, Migration, and Data Reproducibility

### 15.1. A Named Volume Is **Not a Backup**

A volume preserves data across normal container lifecycles, but it does not prevent:

- Valid SQL deleting the wrong objects.
- Accidental volume deletion, filesystem/host corruption, or malware.
- Migration/upgrade errors corrupting schema/data.
- Loss of the Docker Engine/VM or an ephemeral runner.
- Misconfigured permissions allowing unauthorized reading/modification of data.

To protect data, you need backups stored **outside the volume's failure domain**, restore testing, and an upgrade plan.

### 15.2. PostgreSQL Logical Backup

Example creating a **passwordless** dump using a local connection in the lab:

~~~bash
docker compose exec -T db pg_dump -U app -d appdb -Fc > appdb.dump
~~~

This command runs in **Bash/Zsh/PowerShell on the host** to redirect binary data into `appdb.dump` on the host. `-T` disables pseudo-TTY, which is appropriate for binary dumps. Keep dump files out of public repositories and handle them as sensitive data; dumps can contain personal information/application secrets.

**Do not** use the following as a safe backup of a running database:

~~~bash
# DO NOT DO THIS: directly copying a live data directory and treating it as a consistent backup
cp -r /var/lib/postgresql/data ./backup
~~~

The path in that example is inside the container/Engine, and raw copying while the DB is active can produce an inconsistent copy. Use `pg_dump`/`pg_restore`, supported physical backup tools, or strategies recommended by the database vendor.

### 15.3. A Backup Is Only Valuable Once Restore Has Been Tested

Appropriate workflow:

1. Store backups with proper access control and encryption.
2. Verify the backup file was created successfully and is non-empty.
3. Restore into an **isolated database/project**, never overwriting the active database.
4. Run SQL checks on row counts/schema and application integration tests.
5. Record recovery time, potential data loss, PostgreSQL version, and accompanying extensions.

For critical systems, also add backup schedules, retention, monitoring, RPO/RTO, replication, or WAL archiving as appropriate. Those capabilities lie outside the automatic scope of Compose `volumes`.

### 15.4. Init Scripts Differ from Migrations

| Need | Appropriate Approach |
| --- | --- |
| Create schema and seed **first time** on an empty DB | `/docker-entrypoint-initdb.d` |
| Add columns/indexes/schemas after the system is running | Versioned, ordered migrations with a rollback plan |
| Change an existing user's password | `ALTER ROLE` / approved rotation procedure |
| Upgrade PostgreSQL major version | Supported upgrade workflow, backup/restore, validation |
| Recreate test data in CI | Seed and teardown per isolated job/project |
| Recover after data corruption | Verified backup + restore, not merely recreating containers |

Do not mix ongoing migrations into first-run init scripts and expect every `docker compose up` to re-run them.

## 16. Designing for CI and Integration Testing

### 16.1. CI Needs an Isolated Database with a Deterministic Starting Point

A reliable pipeline can:

1. Choose a **per-job** Compose project name.
2. Provide secrets via a CI secret provider/file with proper permissions.
3. Start the database and wait for healthy within a deadline.
4. Run image init/seed or a controlled migration job.
5. Run smoke tests/SQL integration tests and check exit codes.
6. Collect logs/health/metadata on failure without leaking secrets.
7. Clean up test containers/networks/volumes per policy and only when the data is genuinely disposable.

Example with an isolated project name:

~~~bash
docker compose -p database_ci_42 config --quiet
docker compose -p database_ci_42 up -d --wait db
docker compose -p database_ci_42 run --rm --no-deps db-client
docker compose -p database_ci_42 down
~~~

`--wait` requires a Compose plugin version that supports it. Otherwise, replace it with polling `docker compose ps` and testing `psql` within a bounded timeframe.

**Use `-p database_ci_42` consistently across all commands for the same job.** If `down` omits `-p`, it may act on another project.

### 16.2. Should CI Retain Volumes Between Jobs?

Usually **no**: ephemeral runners, distinct job names, or isolation policies prevent old volumes from being reused. If tests need fixed data, initialize data via per-job SQL/fixtures and verify after startup.

Avoid using a single global fixed volume name across concurrent jobs, because two database processes writing to the same data directory **is not replication** and risks corrupting data.

### 16.3. Running Tests from a Container on the Same Network

If CI only needs to connect to the DB to run integration tests, you do not need:

~~~yaml
ports:
  - "5432:5432"
~~~

A test client like `db-client` joins the same `backend` network, connects to `db:5432`, and uses the appropriate secret. This avoids host port conflicts between jobs and reduces exposure.

### 16.4. Caution with Cleanup

On disposable runners with isolated project names, pipelines may include an intentional step to remove test volumes. However, **never copy a `down -v` command from CI into dev or production environments** without verifying the Docker context, project name, and data ownership.

When a job fails, place log/artifact collection and cleanup in a `finally`/`always` pipeline block, because scripts that halt on non-zero test exit codes can skip trailing cleanup commands.

## 17. Pre-Use Checklist for Compose Databases in a Project

| Question | Expected Evidence |
| --- | --- |
| Where does the image come from? | Trusted source with clear documentation and support |
| Does the major version fit app/extensions? | Compatibility matrix/testing |
| Are tags/digests controlled? | Pinned version and patch update plan |
| Does the image support runner platforms? | Manifest and test run on target architecture |
| What is the actual data directory? | Image docs, `PGDATA`, and mount target |
| Is the mount a named volume or bind? | `services.db.volumes` and `.Mounts` |
| If bind mount, are permissions/file sharing right? | UID/GID, ACL/SELinux, I/O validation |
| Is the volume name stable? | Project name, volume key, `docker volume inspect` |
| Does data survive recreate? | Container ID changes; volume name and SQL markers persist |
| Is the secret file properly provisioned? | `POSTGRES_PASSWORD_FILE` and file permissions |
| Are passwords exposed in YAML/logs? | No |
| Does the database expose unnecessary host ports? | Unpublished if internal-only communication |
| Are services on the right networks? | Client reaches `db:5432` from the same `backend` |
| Is the healthcheck accurate with enough time? | `pg_isready`, logs, readiness test |
| Do init scripts run on first run? | Logs and SQL markers |
| Is there a post-init migration strategy? | Not relying on init scripts re-running |
| Could `down -v` be used unintentionally? | Controlled cleanup policy |
| Is there a data plan for major upgrades? | Backup/migration/rollback |
| Are there backups outside Docker volumes? | Off-volume backup files/storage and restore tests |
| Does CI isolate projects and data? | Per-job project name, clear seed/cleanup |
| Are end-to-end SQL queries run? | Not relying solely on healthy status |

This checklist aligns with the exact scope of `DEVOPS_DOCKER_COMPOSE`: configuring services, networks, volumes, environment, healthchecks, and secrets while ensuring a reproducible and diagnosable dev/integration-test stack.

## 18. Self-Check Questions and Hands-On Exercises

**Exercise 1 — Choosing an image.** Why is `postgres:17-alpine` suitable for the lab, yet not necessarily the right choice for production with native extensions? What must you check before choosing between Alpine and Debian-based variants?

**Exercise 2 — Image tags.** What is the difference between `postgres:17-alpine` and an image pinned by a verified digest? Why can `latest` be dangerous for a stateful database?

**Exercise 3 — Mounting the right target.** With PostgreSQL 17 in the lab, why is `pg_data:/var/lib/postgresql/data` the right target compared to `pg_data:/archive`? Which command verifies the container's active mounts?

**Exercise 4 — Lifecycle.** How do named volumes, anonymous volumes, bind mounts, and tmpfs differ across `up --force-recreate` and `down`/`up`? Which should be preferred for a database that must retain data?

**Exercise 5 — First-run init.** Describe the sequence of `initdb`, user/database creation, and `/docker-entrypoint-initdb.d` execution. Why does a `002_new_table.sql` file added after a cluster already exists not run automatically?

**Exercise 6 — Secrets.** How does `POSTGRES_PASSWORD_FILE` keep passwords out of YAML? Why does editing the password file after DB initialization **not automatically change an existing role's password**?

**Exercise 7 — Healthcheck.** What does `pg_isready` prove, and what does it not prove? Why is an additional login/`SELECT` check needed before concluding the API will work properly?

**Exercise 8 — Running the lab.** Create the files from Section 7, run `docker compose up -d --wait db`, inspect initialization logs, and query `demo_events` both from inside the container and from `db-client`.

**Exercise 9 — Recreate.** Insert the `written-before-recreate` marker, record the container ID, run `up --force-recreate db`, verify the ID changed, and query that both markers remain intact. What evidence shows the old volume was reattached?

**Exercise 10 — `down` vs `down -v`.** Which command keeps named volumes by default? Which can delete data? Why should you not run `down -v` to "fix" an unreadable database?

**Exercise 11 — Project name.** Previously you used project `database_init_lab`, then switched to `-p database_ci_42` and saw an empty DB. Describe how to check whether the old volume still exists and why this is not yet proof of data loss.

**Exercise 12 — Network.** Why does `db-client` connect to `db:5432` instead of `127.0.0.1:5432`? When is publishing a host port actually needed, and what are the limits of loopback binding?

**Exercise 13 — File permissions.** PostgreSQL reports `Permission denied` on the data directory. In what order do you inspect mount type, source path, UID/GID, SELinux/ACLs, and bind-mount performance? Why is `chmod -R 777` not a standard solution?

**Exercise 14 — Major upgrade.** An existing DB uses PostgreSQL 17 data files, and someone changes the tag to a new major version and runs `up -d`. What is the risk? List the backup/migration/restore/validation steps needed before the change.

**Exercise 15 — Backups.** A team says "having a named volume is safe enough, no backups needed." Name at least four incidents a named volume cannot prevent and how to test restores.

**Exercise 16 — CI.** Design a workflow with a dedicated project name, temporary secret provisioning, DB start/wait, seed/migrate, SQL integration test with exit codes, and cleanup. Why should two concurrent PostgreSQL jobs not share a single data volume?

**Exercise 17 — Changing init SQL.** After first run, you edit `001_schema.sql` to add a column. Why does recreating the container not alter the table? Write an appropriate migration plan for a database that already contains data.

**Exercise 18 — Incident investigation.** After a deployment, PostgreSQL "looks like a brand-new DB." Outline an investigation flow covering Docker context, Compose project name, image major version, `PGDATA`, `.Mounts`, volume inspect, logs, and SQL markers without losing the old data source.

**Completion criteria:** You select an image within proper scope, declare `pg_data` mounted to the **exact data directory**, provision secrets and networks cleanly, configure a healthcheck, prove first-run init via SQL, and confirm data survives new container creation. You also distinguish persistence from backup/migration and know how to avoid accidental volume destruction.

## Conclusion

Declaring a database in Docker Compose is more than picking `image: postgres:...` and running `up`. A reliable service requires **choosing an appropriate image/major version**, **mounting a named volume to the image's exact data directory**, **provisioning credentials through a secret mechanism**, restricting networks/host ports, and configuring a healthcheck plus end-to-end SQL verification. PostgreSQL's first-run initialization mechanism is only for creating the initial cluster/schema when the data directory is empty; restarting or recreating with the same named volume **does not re-run init scripts**, nor does it automatically apply new passwords or major upgrades. Prove data retention using **container IDs, mount metadata, logs, and SQL markers**, while maintaining backups/restores, migrations, and controlled cleanup. That is the foundation for building reproducible multi-container development or integration-test stacks that still protect database state.
