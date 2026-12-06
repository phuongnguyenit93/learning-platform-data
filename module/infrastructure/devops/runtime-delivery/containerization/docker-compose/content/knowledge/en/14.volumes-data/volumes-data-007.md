# Inspecting Volume Details and Verifying Data Persistence After Container Recreation in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Volumes and Data  
> **Lesson:** Inspecting volume details and verifying data after container recreation

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **new container does not mean new data** when an application writes to a persistent volume.
2. Distinguish **named volumes**, **anonymous volumes**, **bind mounts**, and a container filesystem's writable layer.
3. Read `docker volume ls`, `docker volume inspect`, and `docker container inspect` outputs to determine a volume's name, driver, mount destination, and Compose project.
4. Design an evidence-backed test verifying data **before and after container recreation** via `docker compose up --force-recreate`.
5. Predict the impact of `docker compose stop`, `restart`, `up`, `down`, `down -v`, and `--renew-anon-volumes` on data.
6. Distinguish actual data loss from **wrong volume mounts**, **project name changes**, **mount path changes**, **different Docker Engines/contexts**, or **querying the wrong database**.
7. Recognize that data surviving recreation **is not a backup**, and that applications still require dedicated backup, restore, migration, secrets, and healthcheck plans.

## 1. Real-World Scenario: Container Updated and Suddenly "Empty Database"

A Compose stack may consist of an API, PostgreSQL, a worker, and a test service. When upgrading an image or updating configuration, an operator runs:

~~~bash
docker compose up -d --force-recreate
~~~

This command can replace the old container with a new container. The crucial question is: **is PostgreSQL's data preserved?**

The answer depends on **where data is written**, not merely on the container ID.

If data lives inside a container filesystem directory without a persistent mount, removing/recreating the container can lose changes in the old writable layer. If the database writes to a **named volume** mounted at the exact data directory, the volume exists independently of the container lifecycle and can be reattached to the new container.

### Three Entities to Keep Distinct

| Entity | Role | Example |
| --- | --- | --- |
| **Image** | Defines software and read-only layers when creating containers | `postgres:17-alpine` |
| **Container** | Process, mutable container filesystem, and runtime config at a point in time | Container `db` before/after recreate |
| **Volume** | Docker-managed data storage with a lifecycle decoupled from containers | `volume_recreate_lab_pg_data` |

A proper verification check must confirm **both**:

1. **The container genuinely changed** — the new ID differs from the old ID.
2. **Data is still readable from the right mount** — files or database rows hold the same values after the new container starts.

Seeing `docker compose ps` report `running` does not prove data survived. Seeing a volume name in `docker volume ls` also does not prove the application is actually using that volume.

## 2. Where Can Data Reside?

### 2.1. Container Writable Layer

If a service runs:

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

and you create a file inside the container:

~~~bash
docker compose exec files sh -c 'echo sample > /tmp/sample.txt'
~~~

the file is written to the container's mutable filesystem if `/tmp` is not separately mounted. It normally persists across **stop/start of the same container**, yet is not persistent storage when the container is **removed and recreated**.

This should never be used to store databases, user uploads, queue state, or business data.

### 2.2. Named Volume

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - notes_data:/data

volumes:
  notes_data: {}
~~~

Compose creates or reuses a Docker-managed volume keyed `notes_data` and mounts it at `/data` inside the container. Data written under `/data` resides on the volume, not solely in the container's writable layer.

In standard configurations, Compose derives the **actual volume name** from the project name and volume key, e.g. `volume_recreate_lab_notes_data`. The actual name also depends on `name`, `-p`, or project environment config; never guess without inspecting.

### 2.3. Anonymous Volume

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /data
~~~

With no source name before `:/data`, Docker creates an anonymous volume. It also resides outside the container's writable layer, yet is **harder to reference and manage reliably**.

Compose may keep/reuse anonymous volumes during container recreation in some `up` flows, yet after `down` these volumes are not automatically reattached stably by name like named volumes. `docker compose up --renew-anon-volumes` (or `-V`) requests creating fresh anonymous volumes instead of reusing data from the previous container.

**For persistent data needing traceability and reattachment across multiple lifecycles, prefer a named volume or an explicitly managed external volume.**

### 2.4. Bind Mount

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./local-data:/data
~~~

The path `./local-data` is a directory on the **Docker Engine host** according to how Compose/runtime resolves bind mounts; its contents are shared into `/data` inside the container.

Bind mounts are useful for source code or exchanging files with the host, yet depend on host paths, file permissions, and runtime environment. On Docker Desktop, host paths pass through the built-in VM layer; with a remote Docker context, carefully distinguish CLI paths from the filesystem accessible to the daemon.

### 2.5. Comparison Table for "Data Survives Recreate"

| Write location | Stop/start same container | Container recreate | After `down` then `up` | Recommended for data to keep? |
| --- | --- | --- | --- | --- |
| Unmounted container filesystem | Usually retained | **Not guaranteed; old writable layer usually lost** | **No** | No |
| Named volume | Retained | **Retained** if the same volume is reattached | **Retained** by default | Yes |
| Anonymous volume | Retained | May be reused depending on operation | Not stably reattached automatically | Not preferred |
| Bind mount | Retained on host source | Retained if same host path | Retained if same host path | Yes, if source/backup/permissions are controlled |
| External named volume | Retained | Retained if still referenced properly | Retained; outside Compose project lifecycle | Yes, if ownership workflow is clear |

This is the **expected behavior** when the volume is not accidentally deleted, modified, or corrupted. It does not guarantee backups, application-level consistency, or cross-host accessibility.

## 3. Understanding Data Flow During Container Recreation

~~~mermaid
flowchart TB
    I["Image postgres:17-alpine"] --> C1["Old container db"]
    I --> C2["New container db"]
    V[("Named volume pg_data<br/>Stores data independently")]
    C1 -->|"mount /var/lib/postgresql/data"| V
    C2 -->|"remounts same target"| V
    R["docker compose up --force-recreate"] -->|"removes / replaces container"| C1
    R -->|"creates new container"| C2
~~~

Meaning:

- The image may stay identical or change tag/digest.
- The old and new containers have **different IDs**.
- `pg_data` is reused provided the project name, volumes configuration, and source name still match.
- PostgreSQL reads the same data directory on the volume when the new container starts.

You cannot infer from this diagram that **every** PostgreSQL image change is safe. Upgrading a PostgreSQL **major version** requires a corresponding migration, and newer image releases may change the default data directory layout. The lab example **pins `postgres:17-alpine` and target `/var/lib/postgresql/data`** specifically to test recreation storage behavior, not database upgrades.

## 4. Reading Volume Lists via the Docker CLI

### 4.1. `docker volume ls`

~~~bash
docker volume ls
~~~

Typical output:

~~~text
DRIVER    VOLUME NAME
local     volume_recreate_lab_notes_data
local     volume_recreate_lab_pg_data
~~~

The example names apply only when the project name is `volume_recreate_lab` and the volume keys are `notes_data` and `pg_data`. In practice, inspect the actual command output rather than assuming.

Filter by name:

~~~bash
docker volume ls --filter "name=volume_recreate_lab"
~~~

Name filtering is handy for quick exploration, though it can match multiple similarly named volumes. Do not treat a prefix match as proof of ownership.

### 4.2. Filtering by Compose Labels

Compose-managed volumes typically carry labels such as:

- `com.docker.compose.project`: the project name Compose used when creating the resource.
- `com.docker.compose.volume`: the volume key under `volumes` in the Compose configuration.

Example:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
docker volume ls --filter "label=com.docker.compose.volume=pg_data"
~~~

These labels help trace volumes belonging to a project. However, **external volumes pre-created by other tools may lack Compose labels**, and not every similarly named resource belongs to the active project.

### 4.3. `docker volume inspect`

~~~bash
docker volume inspect volume_recreate_lab_pg_data
~~~

JSON output can contain fields such as:

~~~json
[
  {
    "CreatedAt": "2026-11-30T00:00:00Z",
    "Driver": "local",
    "Labels": {
      "com.docker.compose.project": "volume_recreate_lab",
      "com.docker.compose.volume": "pg_data"
    },
    "Mountpoint": "/var/lib/docker/volumes/volume_recreate_lab_pg_data/_data",
    "Name": "volume_recreate_lab_pg_data",
    "Options": null,
    "Scope": "local"
  }
]
~~~

**This is illustrative output**; creation timestamps, mount paths, options, labels, and driver details vary with your Docker Engine and actual volume.

| Field | How to read it | What you **cannot** conclude from this field alone |
| --- | --- | --- |
| `Name` | Actual volume name in Docker Engine | That the application is currently using this exact volume |
| `Driver` | Plugin/driver managing the volume, usually `local` | That the volume has been backed up |
| `Mountpoint` | Mount location reported by Engine/driver | That you can and should edit data directly via host path |
| `Labels` | Metadata for tracking and governance | That internal data is valid or safe |
| `Scope` | Scope reported by the driver/Engine | That multiple Docker Engines automatically share the same data |
| `CreatedAt` | Volume creation timestamp | When the last record was written in the database |
| `Options` | Driver options, if any | That the application used the right configuration |

On Docker Desktop, `Mountpoint` is usually a path **inside the Engine's Linux VM**, not a direct path on the macOS/Windows host. With a remote Docker context, the path belongs to the remote Engine host. Never manipulate `_data` manually while a database is running: this risks permission errors and data corruption.

### 4.4. Formatting Output to Extract Exact Fields

~~~bash
docker volume inspect volume_recreate_lab_pg_data --format '{{.Name}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Driver}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Mountpoint}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{json .Labels}}'
~~~

These commands retrieve state from the **active Docker Engine**, not from theoretical YAML. On specialized volume drivers or Desktop environments, mountpoint display may vary.

## 5. Inspecting Which Volume Is Mounted to **Which Container**

`docker volume inspect` describes the volume, yet to be sure a container uses **the right volume and right path**, inspect the container's `.Mounts`.

### 5.1. Get the Container ID from the Service

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Then replace `CONTAINER_ID` with the ID of the service to inspect:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
~~~

Example excerpt for the database container:

~~~json
[
  {
    "Type": "volume",
    "Name": "volume_recreate_lab_pg_data",
    "Source": "/var/lib/docker/volumes/volume_recreate_lab_pg_data/_data",
    "Destination": "/var/lib/postgresql/data",
    "Driver": "local",
    "Mode": "rw",
    "RW": true
  }
]
~~~

This JSON is **illustrative** and abbreviated. If the container has secret mounts, tmpfs, or other mounts, the real list can be longer.

### 5.2. Fields That Determine Data Verification

| `.Mounts` field | Meaning | Diagnostic question |
| --- | --- | --- |
| `Type` | `volume`, `bind`, `tmpfs`... | Is it truly a named volume, or a bind mount? |
| `Name` | Docker volume name if a volume mount | Does it match the inspected volume name? |
| `Source` | Source location per Engine | Does it point to the expected source? |
| `Destination` | Path inside the container | Is it the exact directory the app writes to? |
| `RW` | Read-write or read-only mount | Does the mount allow the app to write data? |
| `Driver` | Volume management driver, if applicable | Is it the driver the environment expects? |

**Important:** if a volume exists with the right name yet is mounted at `/data` while the application actually writes to `/var/lib/postgresql/data`, database data will still go elsewhere. Always verify **the path the application actually uses**.

### 5.3. Combining Labels, Mounts, and Contents

A solid trace sequence follows this order:

~~~text
Compose project / service / volume key
                │
                ▼
docker compose ps -q SERVICE
                │
                ▼
docker container inspect ID → .Mounts
                │
                ▼
docker volume inspect VOLUME_NAME
                │
                ▼
Read file / query DB inside container
~~~

Never substitute a single isolated output for the entire chain of evidence.

## 6. Practice: Stack with a Marker File and PostgreSQL Using Named Volumes

This lab is designed to verify **two exact data types**:

1. A plain text file we explicitly write to `notes_data`.
2. A real SQL record stored in PostgreSQL's `pg_data`.

Both services run in the same Compose project. The database has a secret and a healthcheck; an internal network allows extending to an API or worker stack when needed.

### 6.1. Directory Structure

~~~text
volume-recreate-lab/
├── compose.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Create a fresh directory for the lab. **Bash/Zsh:**

~~~bash
mkdir -p volume-recreate-lab/secrets
cd volume-recreate-lab
printf '%s' 'local-lab-password-only' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force volume-recreate-lab\secrets | Out-Null
Set-Location volume-recreate-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore` file:

~~~gitignore
secrets/
.env
~~~

The password in this example is **strictly for the lab**. In real environments, use proper secret management and never commit secrets.

### 6.2. Complete `compose.yaml`

~~~yaml
name: volume_recreate_lab

services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - notes_data:/data
    networks:
      - backend

  db:
    image: postgres:17-alpine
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
      start_period: 10s

networks:
  backend: {}

volumes:
  notes_data: {}
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 6.3. Why This Configuration Suits Recreation Testing

- `name: volume_recreate_lab`: sets a stable project name for the lab. Passing `-p` or `COMPOSE_PROJECT_NAME` overrides the effective project name according to Compose precedence.
- `files.volumes: [notes_data:/data]`: files under `/data` are written to named volume `notes_data`.
- `db.volumes: [pg_data:/var/lib/postgresql/data]`: PostgreSQL 17's data directory is attached to named volume `pg_data`.
- `volumes: notes_data, pg_data`: declares both project-managed volumes.
- `POSTGRES_PASSWORD_FILE`: PostgreSQL image reads the password from the secret file, keeping passwords out of YAML.
- `healthcheck`: uses `pg_isready` to observe when PostgreSQL is ready for connections.
- `backend`: project-internal network; the example does not publish DB ports to the host.
- `files` keeps a `sleep` process running so we can run `docker compose exec` to read/write files via CLI.

**Note:** this example uses the exact mount target for PostgreSQL **17**. For another major version, verify the image documentation and `PGDATA` layout before reusing the mount line as-is.

### 6.4. Validate Config and Start

~~~bash
docker context show
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

`docker context show` reminds you which **active Engine** is targeted. `config --quiet` checks Compose syntax and references; it does not prove volumes are created or PostgreSQL is ready. `up -d` creates the needed resources.

Inspect logs and health status:

~~~bash
docker compose logs --tail=30 db
docker compose ps
~~~

Only proceed to SQL commands once `db` is healthy or `psql` connects successfully. `up -d` does not guarantee every service is ready immediately.

### 6.5. Write Data to Named Volume `notes_data`

~~~bash
docker compose exec files sh -c 'printf "%s\n" "marker=before-recreate" > /data/checkpoint.txt'
docker compose exec files cat /data/checkpoint.txt
~~~

Expected output:

~~~text
marker=before-recreate
~~~

We deliberately write to `/data/checkpoint.txt` because `/data` is the **mount target of the named volume**.

Writing to `/tmp/checkpoint.txt` instead of `/data/checkpoint.txt` would test the container writable layer or another mount, not persistence of `notes_data`.

### 6.6. Write a Real PostgreSQL Record

Create the table:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS milestones (id integer PRIMARY KEY, note text NOT NULL);"
~~~

Insert a marker with a fixed key, allowing idempotent re-runs if needed:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO milestones (id, note) VALUES (1, 'before-recreate') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
~~~

Query the row:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Illustrative output:

~~~text
 id |       note
----+-----------------
  1 | before-recreate
(1 row)
~~~

`psql` inside the container is the PostgreSQL CLI client. This relies on how the PostgreSQL 17 image configures local container access and the `app` user created via `POSTGRES_USER`. If local connection is denied due to customized auth policies, check database config and supply credentials via an authorized method; never print passwords into logs.

### 6.7. Verify Volume Names on the Engine

~~~bash
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
~~~

You should see two project-created volumes named similarly to:

~~~text
volume_recreate_lab_notes_data
volume_recreate_lab_pg_data
~~~

Inspect each volume individually:

~~~bash
docker volume inspect volume_recreate_lab_notes_data
docker volume inspect volume_recreate_lab_pg_data
~~~

If the actual names differ, use **the names from `docker volume ls`** or `.Mounts`, never guessed names.

### 6.8. Verify Mounts Used by Containers

Get the IDs:

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Substitute actual IDs for `FILES_ID` and `DB_ID`:

~~~bash
docker container inspect FILES_ID --format '{{json .Mounts}}'
docker container inspect DB_ID --format '{{json .Mounts}}'
~~~

Look for at least:

| Container | `Type` | Expected `Name` | `Destination` |
| --- | --- | --- | --- |
| `files` | `volume` | `volume_recreate_lab_notes_data` | `/data` |
| `db` | `volume` | `volume_recreate_lab_pg_data` | `/var/lib/postgresql/data` |

Never rely on a guessed name while ignoring `Destination`. If the DB writes elsewhere, the persistence test tests the wrong path.

## 7. Primary Verification: Recreate Containers and Compare Data

### 7.1. Record IDs Before Recreation

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Save both IDs in your notes. In Bash environments, you can automate this:

~~~bash
FILES_BEFORE=$(docker compose ps -q files)
DB_BEFORE=$(docker compose ps -q db)
printf "files before: %s\n" "$FILES_BEFORE"
printf "db before: %s\n" "$DB_BEFORE"
~~~

In PowerShell:

~~~powershell
$filesBefore = docker compose ps -q files
$dbBefore = docker compose ps -q db
Write-Output "files before: $filesBefore"
Write-Output "db before: $dbBefore"
~~~

### 7.2. Recreate Both Containers

~~~bash
docker compose up -d --force-recreate
docker compose ps
~~~

`--force-recreate` instructs Compose to recreate containers even when config and images are unchanged. This command **does not delete named volumes** and does not invoke `down -v`.

Wait for `db` to report healthy; if your Compose plugin supports `up --wait`, you can use that instead of manual polling. Never treat container `running` as equivalent to PostgreSQL accepting queries.

### 7.3. Prove the Container IDs Changed

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

In Bash, if variables were saved:

~~~bash
FILES_AFTER=$(docker compose ps -q files)
DB_AFTER=$(docker compose ps -q db)

test "$FILES_BEFORE" != "$FILES_AFTER" && echo "files container recreated"
test "$DB_BEFORE" != "$DB_AFTER" && echo "db container recreated"
~~~

In PowerShell:

~~~powershell
$filesAfter = docker compose ps -q files
$dbAfter = docker compose ps -q db

Write-Output "files changed: $($filesBefore -ne $filesAfter)"
Write-Output "db changed: $($dbBefore -ne $dbAfter)"
~~~

If an ID did not change, verify you are comparing the right project/service, whether `up` succeeded, and whether the same Docker context is active. For this lesson, **a changed ID** is proof that the container was genuinely recreated; `restart` does not provide that proof.

### 7.4. Read Back the File After Recreation

~~~bash
docker compose exec files cat /data/checkpoint.txt
~~~

Expected output **unchanged**:

~~~text
marker=before-recreate
~~~

### 7.5. Re-Query the Database After Recreation

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Expected output:

~~~text
 id |       note
----+-----------------
  1 | before-recreate
(1 row)
~~~

If both tests pass and the container IDs changed, you have strong evidence that **the named volumes were properly reused across container recreation**.

### 7.6. Re-Verify Mounts After Recreation

Do not stop at seeing the file/SQL still present. Re-verify:

~~~bash
docker compose ps -q files
docker compose ps -q db
docker volume inspect volume_recreate_lab_notes_data --format '{{.Name}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Name}}'
~~~

Inspect `.Mounts` of both **new** containers using their new IDs. The output should show the exact same named volume names and destinations. This distinguishes **reattaching the old source** from an app accidentally seeding identical default data into a fresh source.

### Evidence Table to Record

| Evidence | Before recreate | After recreate | Expected |
| --- | --- | --- | --- |
| Container ID of `files` | ID A | ID B | **Different** |
| Container ID of `db` | ID C | ID D | **Different** |
| Volume name in `files.Mounts` | `..._notes_data` | `..._notes_data` | **Same** |
| Volume name in `db.Mounts` | `..._pg_data` | `..._pg_data` | **Same** |
| `/data/checkpoint.txt` | `marker=before-recreate` | `marker=before-recreate` | **Same** |
| SQL `milestones(id=1)` | `before-recreate` | `before-recreate` | **Same** |
| PostgreSQL healthcheck | Healthy before test | Healthy before query | Passed |

Recording IDs and mounts alongside file/SQL contents lets you state clearly: **the process/container changed while persistent storage remained untouched**.

## 8. Additional Check: `down` Then `up`

After verifying recreate, test the wider project lifecycle:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
docker compose up -d
docker compose ps
~~~

Meaning:

1. `down` removes project-created containers and networks, **yet preserves named volumes by default**.
2. `docker volume ls` confirms `notes_data` and `pg_data` remain on the Engine.
3. `up` creates new containers and reattaches the configured volumes by name.
4. Once DB is healthy, re-query the file and SQL.

~~~bash
docker compose exec files cat /data/checkpoint.txt
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Expected output continues to show `before-recreate` in both sources.

### Caution: `down -v` Is an Entirely Different Operation

~~~bash
docker compose down -v
~~~

This command requests deleting **named volumes declared in `volumes`** and **anonymous volumes attached to containers** within the project (within Compose's management scope); volumes declared with `external: true` are not deleted by Compose.

**This is an intentionally destructive data command. Do not run it in this lab while you still want to inspect existing data.**

If you need to reset the lab from scratch, verify the data is disposable and holds nothing worth keeping. Other commands such as `docker volume rm` or prune flags can also delete data if misused; never execute them without verifying exact volume names and ownership.

## 9. Why Changing the Project Name Is Easily Mistaken for Data Loss

Compose usually names named volumes following the pattern:

~~~text
<project-name>_<volume-key>
~~~

Suppose you initially ran:

~~~bash
docker compose -p inventory_dev up -d
~~~

with volume key `pg_data`, the actual volume may be `inventory_dev_pg_data`.

Later, someone runs the same `compose.yaml` under a different project:

~~~bash
docker compose -p inventory_test up -d
~~~

Compose creates `inventory_test_pg_data`, **a different volume**. PostgreSQL sees an empty directory and initializes a new database. The operator thinks data was lost, while `inventory_dev_pg_data` may still sit untouched.

### How to Tell Them Apart

~~~bash
docker volume ls
docker volume inspect inventory_dev_pg_data
docker volume inspect inventory_test_pg_data
~~~

Check the resolved project name:

~~~bash
docker compose config
~~~

Or specify `-p` explicitly and consistently across the entire command chain. `COMPOSE_PROJECT_NAME` and root `name:` also affect the project name according to Compose precedence.

**Never change the project name and conclude old volumes were deleted.** First search for volumes by label, name, and mounts.

### Use a Fixed Volume `name` Only When Truly Needed

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data:
    name: shared_pg_data
~~~

`name: shared_pg_data` sets an explicit Docker volume name without prepending a project prefix. However, when Compose **manages** a fixed-name volume, multiple projects can collide on the same resource and lifecycle conflicts can arise. For externally governed volumes, use `external: true` alongside `name` and clear ownership rules:

~~~yaml
volumes:
  pg_data:
    external: true
    name: shared_pg_data
~~~

External volumes must exist beforehand; Compose neither creates nor deletes them with the project lifecycle. **Never allow two PostgreSQL instances to write concurrently to the same data directory to "share data"**: that is not replication and can corrupt the database.

## 10. Named Volumes vs. Anonymous Volumes and Bind Mounts After Recreate

### 10.1. Named Volume: Easily Traceable Source

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - state:/state

volumes:
  state: {}
~~~

When replacing containers, Compose locates the exact named volume from configuration. You can run `docker volume inspect` on that volume even after `down`.

### 10.2. Anonymous Volume: Holds Data Without a User-Managed Stable Name

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /state
~~~

After a container is removed, the anonymous volume may still exist on the Engine, yet Compose has no stable **named volume key** to locate and reattach it on a new `up`. `--renew-anon-volumes` creates fresh anonymous volumes during recreation, so data in the previous anonymous volume is not carried into the new container.

Anonymous volumes are fine for intentionally ephemeral scratch data, but should not be relied on as storage traceable across `down`/`up`.

### 10.3. Bind Mount: Persistence Depends on the Host Path

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./host-state:/state
~~~

If a new container uses **the same host path** with proper read/write permissions, data remains present. Yet if CI runs from a different directory, on a different Engine, or the host path does not exist/is not shared, the new container may read a different location.

A bind mount does not appear in `docker volume ls` like a named volume. To inspect it, run `docker container inspect ID --format '{{json .Mounts}}'`; `Type` will be `bind` and `Source` will show the host path.

### 10.4. Anonymous Volumes from Image `VOLUME` Declarations

Some images have `VOLUME /path` in their Dockerfile or create volumes implicitly at container creation. This can yield unintended anonymous volumes if Compose does not explicitly mount a source at the path the app uses.

Do not rely on guessing from the Dockerfile. Inspect `.Mounts` of **the actual container** for `Type`, `Name`, and `Destination`. For databases, always declare an explicit named volume at the exact target.

## 11. Common Mistakes When "The Volume Exists Yet Data Is Missing"

| Symptom | Possible cause | Priority check |
| --- | --- | --- |
| `docker volume ls` shows volume yet app is empty | New container uses a different volume or mount | `docker container inspect ID --format '{{json .Mounts}}'` |
| PostgreSQL initializes a fresh database on startup | Empty source volume, changed project name, or changed `PGDATA` | Volume name, destination, DB init logs |
| `checkpoint.txt` disappears after recreate | Previously written to `/tmp` instead of `/data` | Compare write path against `Destination` |
| No container left after `down` | Normal behavior; named volume may still exist | `docker volume ls`, then `up` |
| Data lost after `down -v` | Explicitly requested deleting project volumes | Check backup/restore plan; avoid repeating on real environments |
| Changed `-p` and DB appears empty | Each project uses a differently prefixed named volume | `docker volume ls` and Compose project name |
| `docker volume inspect` says not found | Wrong name, different Docker context, or volume deleted | `docker context show` and `docker volume ls` |
| Volume mounted right yet app cannot write | UID/GID, mode, read-only mount, or filesystem policy | `RW`, user, logs, file permissions inside container |
| Volume has strange mountpoint on Windows/macOS | Docker Desktop runs inside a Linux VM | Inspect via Engine/CLI; never manually edit files at VM path |
| CI starts with a fresh DB every run | Ephemeral runner/Engine, project name and volume differ per job | Design test data/seeding; do not expect volumes to survive across runners |
| SQL data missing while marker file remains | Connected to wrong database, schema, user, or cluster | `psql -d appdb`, `SELECT current_database()`, DB mount |
| App writes OK yet DB errors on restart | Data corruption, permissions, or migration; not purely volume lifecycle | Logs, backups, version compatibility, healthcheck |
| Volume has `Driver: local` yet needed on another host | Local volumes do not sync across Engines automatically | Design replication/backup or appropriate storage driver |
| `--renew-anon-volumes` loses state | Relying on anonymous volume instead of named volume | Switch to named volume for traceability |
| Data deleted by cleanup script | Unintended prune/rm/`down -v` execution | Audit pipeline, isolate environments, set data protection policies |

### How to Investigate When Seeing a "Brand-New" Database

~~~text
Verify active Docker context / Engine
                   │
                   ▼
Verify effective project name (-p / COMPOSE_PROJECT_NAME / name)
                   │
                   ▼
docker volume ls + docker volume inspect
                   │
                   ▼
docker compose ps -q db
                   │
                   ▼
docker container inspect DB_ID → Mounts
                   │
                   ▼
Compare Name + Destination with app data path
                   │
                   ▼
Check DB logs, database/schema, and query marker
                   │
                   ▼
Only then judge whether data was truly lost or mounted to wrong source
~~~

A common mistake is immediately deleting volumes that "look old" when a DB reports empty. Doing so can destroy **the exact old data you needed to recover**.

## 12. Container Recreation Is Not Application Data Upgrading

### 12.1. Recreating Keeps the Volume, Not Version Compatibility

Suppose the old DB container ran PostgreSQL 17, so the volume uses PostgreSQL 17's on-disk layout. Switching to a different major version and reattaching the volume does not automatically upgrade the data format. You need a database-supported migration/upgrade workflow with backups and a rollback plan.

Similarly, a new application image may change:

- Internal data directories.
- UID/GID permissions required to access data.
- File formats or database schemas.
- Environment variables controlling storage locations.
- Healthcheck semantics and initialization logic.

That is why the lab intentionally keeps **the same image version**, changing only **the container ID** to isolate the variable under test.

### 12.2. Volumes Are Not Backups

Even if data survives dozens of recreations, it can still be lost due to:

- Accidental volume deletion commands.
- Filesystem corruption or hardware failure.
- Application bugs performing filesystem-valid deletes or updates.
- Ransomware, misconfigured permissions, or host outages.
- Failed database migrations.
- Errors when migrating to another Engine or host.

For PostgreSQL, use supported backup/restore methods such as `pg_dump`/`pg_restore` or consistent physical backup solutions per database guidance. Never treat raw copying of the PostgreSQL data directory while the database is actively writing as a consistent backup.

**A recreation persistence test answers "does data remain on the same volume?", not "can we recover after a host disaster?".**

### 12.3. Restore Testing Is Proof of Backup

A real-world strategy may require:

1. Regular backups stored separately from the host holding the live volume.
2. Verifying backup files and access permissions.
3. Restoring into an isolated environment without overwriting the live DB.
4. Running queries to validate data and application behavior.
5. Recording recovery duration, acceptable data loss, and secret management steps.

Docker Compose can orchestrate services, volumes, and networks for restore testing, yet it does not provide consistent backups merely by declaring `volumes`.

## 13. Caution with Networks, Secrets, and CI When Testing Volumes

### 13.1. No Need to Publish PostgreSQL Ports to Verify Volumes

In the lab, SQL runs via:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Because the command runs inside the `db` container, `ports: ["5432:5432"]` is unnecessary. This reduces host port exposure in development environments.

If an API needs to connect to the database, it only needs to share the appropriate network and use hostname `db` and container port `5432`. Networks and volumes solve **two different problems**.

### 13.2. Secrets Must Not Be Used as Persistent Test Data

The password at `/run/secrets/db_password` serves authentication and has its own lifecycle and delivery mechanism. Never use a secret path to store a marker proving volume persistence. In local Docker Compose, secrets are supplied from files at runtime; they are **not the named volume** `pg_data` and are not necessarily managed under the same backup workflow.

### 13.3. CI Requires Environment-Isolated Persistence Tests

An integration test job can run:

1. Assign a unique Compose project name for the job, e.g. via `-p`.
2. Start the DB and wait for the healthcheck.
3. Write a data marker via SQL or API.
4. Record container IDs and volume names.
5. Run `up -d --force-recreate`.
6. Verify IDs changed, volume names stayed identical, and the marker survived.
7. Clean up the project according to test-data policy.

If CI runners use ephemeral Docker Engines, **do not expect volumes to survive across two jobs or two different runners**. The test proves persistence **within the same Engine session** across recreation, not across machines.

### 13.4. Caution with CI Cleanup

In a strictly disposable test environment, a pipeline may be configured to delete named volumes once evidence is collected. Still, verify the exact project name and Engine so cleanup never touches dev or production volumes.

In concurrent pipelines, avoid setting a shared `volumes.<key>.name` across jobs unless state sharing is intended: default project-scoped volume names prevent jobs from colliding on each other's data.

## 14. Checklist Before Concluding Data Survives Recreation

| Question | Required evidence |
| --- | --- |
| Where is data written? | File path / PGDATA matches mount destination |
| Which volume type is it? | `Type` in container `.Mounts`: `volume` or `bind` |
| What is the actual volume name? | `Name` in `.Mounts` and `docker volume inspect` |
| Which driver manages it? | Volume `Driver`/`Options` |
| Which Engine is active? | `docker context show` |
| Is the Compose project name stable? | `name`, `-p`, or `COMPOSE_PROJECT_NAME` |
| Was the container truly recreated? | Before/after IDs **differ** |
| Was the right volume reattached? | Before/after `Name` and `Destination` **match** |
| Does the marker file remain? | `cat /data/checkpoint.txt` shows the same content |
| Does the SQL marker remain? | `SELECT` on the right database/schema returns the same row |
| Is the DB ready? | Healthcheck and query succeed |
| Did any volume-deletion command run? | Check history/pipeline, especially `down -v`/`rm`/prune |
| Is there a backup/restore plan? | Evidence of off-volume backup and restore testing |
| Was the DB major version kept consistent? | Version compatibility and migration plan |

If all core evidence checks pass, you can conclude within the scope of the test: **containers were recreated and data remained on the properly reattached named volumes**.

## 15. Questions and Practical Exercises

**Exercise 1 — Distinguishing Data.** A container writes `/tmp/a.txt` and `/data/b.txt`, where `/data` is a named volume. When running `up --force-recreate`, which file can reasonably be expected to survive? Why?

**Exercise 2 — Reading `volume inspect`.** Metadata shows `Name=inventory_pg_data`, `Driver=local`, `Mountpoint=/var/lib/docker/volumes/.../_data`, and Compose labels. Which fields indicate the volume belongs to the project? Which fields **do not yet prove** the DB is using the volume?

**Exercise 3 — Reading `container inspect`.** `db`'s `.Mounts` reports `Name=inventory_pg_data`, `Destination=/backup` while PostgreSQL writes data at `/var/lib/postgresql/data`. Why can `docker volume inspect` look completely valid yet the DB fails to persist as expected?

**Exercise 4 — File Practice.** Bring up the stack in Section 6, write `/data/checkpoint.txt`, record the container ID, run `up -d --force-recreate`, and verify the new ID differs while the file keeps its old content.

**Exercise 5 — SQL Practice.** Create table `milestones`, write marker `before-recreate`, recreate service `db`, and re-query it. Why does the SQL test provide evidence that simply reading a file in a volume does not?

**Exercise 6 — Lifecycle.** Compare the effects of `docker compose restart`, `up --force-recreate`, `down`, and `down -v` on the named volumes in this lesson. Which command **intentionally deletes volumes** and must be avoided when data still matters?

**Exercise 7 — Project Name.** Project `inventory_dev` originally used `pg_data`, then ran with `-p inventory_ci` and showed an empty DB. List the commands to check whether the old volume still exists and explain why changing the project name creates a new volume.

**Exercise 8 — Anonymous Volume.** A service declares `volumes: ["/state"]` with no source name. Why should this configuration not be relied on for data across multiple `down`/`up` cycles? What does `--renew-anon-volumes` do?

**Exercise 9 — Docker Desktop.** `docker volume inspect` returns a `Mountpoint` inside the Linux VM. Why should you not try to locate that path on your Windows/macOS host and edit PostgreSQL files by hand?

**Exercise 10 — CI.** Design a job verifying database persistence: start, wait for healthy, write marker, save IDs/mounts, recreate, re-query, clean up. Describe how to avoid touching another job's volumes on the same Engine.

**Exercise 11 — Backup.** Why is a named volume preserved across recreate still not a backup? Propose a PostgreSQL backup and restore-testing workflow that does not raw-copy a live DB directory.

**Exercise 12 — External Volume.** Given:

~~~yaml
volumes:
  data:
    external: true
    name: shared_data
~~~

Who is responsible for creating and deleting `shared_data`? Is `docker compose down -v` an appropriate way to delete this volume? Why should two database servers never write concurrently to the same data directory?

**Exercise 13 — Incident Investigation.** After an image upgrade, PostgreSQL cannot read the data directory even though `docker volume ls` still lists the volume. List an investigation order covering Docker context, project name, mount destination, filesystem permissions, database version, and logs; explain why you should not delete the volume to "retry".

**Completion criteria:** you can use `docker volume ls/inspect` and `docker container inspect .Mounts`, prove container IDs changed while volume `Name`/`Destination` and data markers stayed intact, distinguish `down` from `down -v`, and identify the limits of persistence compared to backup/restore.

## Conclusion

**Containers can be replaced while data stays intact** because named volumes have lifecycles independent of containers. To prove this, never look solely at `running` or a volume name: cross-check **before/after container IDs**, `.Mounts` of the new container, `docker volume inspect`, and a **real data marker** in a file or PostgreSQL. Distinguish named, anonymous, and bind mounts; keep project names and data paths consistent; and avoid `down -v` when data must be kept. In a Docker Compose stack with networks, secrets, and healthchecks, verifying persistence is an essential step toward reproducible dev and integration-testing environments, yet backups, restores, and migration plans remain mandatory to protect data against failures beyond container lifecycles.
