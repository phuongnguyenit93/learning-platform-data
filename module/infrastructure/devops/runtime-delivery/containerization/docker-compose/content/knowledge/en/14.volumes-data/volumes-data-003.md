# Distinguishing Named, Anonymous, and External Volumes in Docker Compose

A container can be removed and recreated after an image upgrade, a configuration change, or running `docker compose down` followed by `up`. If data lives only inside the container's writable layer, it risks being lost with the container lifecycle. Docker **volumes** decouple data from that writable layer, yet not all volumes share the same naming, reuse, and management behavior.

For example, a PostgreSQL service might mount `pgdata:/var/lib/postgresql/data`, whereas a scratch service only specifies `/data`. Both declarations can create a Docker volume, but their reattachment behavior across subsequent container creations differs significantly. If a volume has already been provisioned by an infrastructure team, Compose can also reference it via `external: true` to avoid taking over lifecycle ownership.

This lesson belongs to the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to choose the right declaration type for multi-container development/integration testing stacks, protect persistent data, predict CLI command effects, and avoid accidentally deleting data during troubleshooting.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **named volumes**, **anonymous volumes**, and **external volumes** along two dimensions: identification and lifecycle ownership.
2. Write short and long Compose syntax to mount the right volume to the right container path.
3. Explain data behavior across `up`, `up --force-recreate`, `up --renew-anon-volumes`, `down`, and `down -v`.
4. Predict how physical volumes are named based on the Compose **project name**.
5. Demonstrate in practice that a named volume is reattached after `down`/`up`, while an old anonymous volume is not automatically rediscovered after `down`.
6. Declare an **externally existing** volume using `external: true` and verify Compose does not delete it with `down -v`.
7. Identify errors such as wrong volume mounts, project name changes, write permission failures, database initialization quirks, and data deletion risks.

**Lab prerequisites:** Docker Engine or Docker Desktop running, Docker Compose plugin working via `docker compose version`, and permission to manage volumes on the practice Docker host. The first run may need to pull `alpine:3.20`. Only run these commands against test data—**never run them directly on a machine holding production volumes**.

## 2. Key Insight: Three Terms Are Not Three Separate Storage Engines

Separate **two classification axes**:

- **Identification:** a *named volume* has a stable name referenced by users/Compose; an *anonymous volume* receives an auto-generated name from Docker that the application normally does not know from configuration.
- **Management ownership in Compose:** a volume can be **managed by Compose within the project** or declared **external**, meaning Compose only uses a pre-existing resource rather than creating or deleting it.

Therefore, **an external volume is essentially a named Docker volume flagged as a resource outside the Compose project**. You should not claim "external is a third storage technology" separate from named/anonymous at the storage layer.

| Common declaration type | Who sets the actual name? | Does Compose auto-create on `up`? | Re-referenceability | Meaning |
| --- | --- | --- | --- | --- |
| **Named, Compose-managed** | Compose derives name from project and volume key, unless explicit `name:` is set | **Yes**, if missing | **High**, via deterministic name | Suitable for long-lived project data |
| **Anonymous** | Docker generates a random name | **Yes**, when a new volume mount is needed | **Unstable from config**; actual name inspectable via Docker | Container data needing separation from writable layer without a stable Compose identifier |
| **External** | An operator or provisioning system created the volume with the specified name | **No**; if missing, usually errors | **High**, via pre-created volume name | Suitable for shared resources or independently managed lifecycles |

The three columns describe **standard Compose behavior on a single Docker Engine**. Where Docker volume data actually resides and which driver is used also depend on the environment: Docker Desktop uses a VM layer, the `local` driver is generally tied to a single host, and external drivers can provide other storage backends.

## 3. Named Volumes: Logical Names and Reusability

The most common syntax:

```yaml
name: shop-dev

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "only-for-local-training"
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

This is an **illustrative PostgreSQL volume example**, using a dummy password for lab use only. In real projects, never hard-code credentials in Compose; use secrets or an appropriate credential-delivery mechanism.

Analysis:

- `pgdata` in `services.db.volumes` is the **logical volume name** used by the service.
- `/var/lib/postgresql/data` is the **mount path inside the container**, where PostgreSQL in this example image stores data.
- Top-level `volumes.pgdata` declares a named volume belonging to the Compose model.
- With project `shop-dev`, the actual Docker volume name is typically `shop-dev_pgdata`.
- When container `db` is recreated, `pgdata` can still be attached to the new container, so data **does not depend on container ID**.

Note: the project-prefixed name is the normal rule when `name:` is **not** specified on the volume. Inspect the actual volume name using `docker volume ls` or `docker volume inspect` instead of guessing in environments using `-p`, `COMPOSE_PROJECT_NAME`, or a different top-level `name:`.

### 3.1. Equivalent Short and Long Syntax

Short syntax:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Long syntax showing every field explicitly:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - type: volume
        source: pgdata
        target: /var/lib/postgresql/data

volumes:
  pgdata:
```

Here `type: volume` selects a Docker volume mount; `source: pgdata` is the **logical volume name**; `target` is the container mount destination. When only a volume mount is needed, short syntax is usually easier to read. Long syntax is helpful when specifying extra options such as read-only mode or other mount settings.

### 3.2. Logical Name vs. Actual Docker Volume Name

You can instruct a volume to use a specific actual Docker name **without adding a project prefix**:

```yaml
name: shop-dev

services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
    name: shop_database_files
```

Here the Compose key remains `pgdata`, while the actual Docker volume name is `shop_database_files`. **Common misconception:** a volume with an explicit `name:` **is not necessarily external**. Without `external: true`, it remains a Compose-managed volume; `docker compose down -v` can delete it.

Changing the project name can make default volumes take a new name and make it look like "the database lost data", even though the old volume is still on the host. Do not rush to run `down -v`; inspect **the project name, actual volume name, and container mounts**.

## 4. Anonymous Volumes: A Volume Without a Stable Config Name

Anonymous volumes commonly appear via **target-only** short syntax:

```yaml
services:
  scratch:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - /data
```

Compose/Docker must create a Docker volume to mount at `/data`, yet the author **did not specify a source name**. Docker assigns the volume an auto-generated name, typically a long string.

Equivalent long syntax in intent:

```yaml
services:
  scratch:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: volume
        target: /data
```

In long syntax, **`source` is omitted** because it is an anonymous volume. Adding `source: scratch_data` turns it into a **named volume**, which should then be declared under top-level `volumes:`.

A Dockerfile may also declare `VOLUME /data`. When a container is created without another source mounted at that target, Docker can create an anonymous volume for the declared path; hence you sometimes see a volume even when the Compose file has no `volumes:` line on the service.

### 4.1. Anonymous Does Not Mean Data Is Deleted Immediately When the Container Stops

Key points to remember:

- `docker compose stop`: stops the container while keeping the container and mounts; volume data can still be used on `start`.
- When Compose **recreates a managed container**, it usually tries to preserve anonymous volumes from the previous container to prevent accidental data loss.
- `docker compose up --renew-anon-volumes` (shorthand `-V`) requests **creating fresh anonymous volumes instead of reusing** the previous container's anonymous volumes during recreation.
- Regular `docker compose down` **does not delete anonymous volumes**, but removes the container holding the old mount reference; the next `up` will typically create a **new** anonymous volume. The old volume remains on the host but **is not automatically referenced again by the configuration**.
- `docker compose down -v` also requests deleting anonymous volumes **attached to containers removed by `down`**; orphaned anonymous volumes left behind from a **previous `down`** may fall outside this scope.

**Important:** an anonymous volume is **not where you should store data you expect to recover via a stable Compose name**. It may retain bytes on disk after a container vanishes, but it lacks a durable logical reference in configuration. If data needs to be reused across sessions, choose a **named volume** or a properly managed storage mechanism.

## 5. External Volumes: Using Externally Managed Resources

Suppose the infrastructure team has created a volume named `company_shared_data` and owns its backups, access permissions, and lifecycle. The Compose project should only **reference** it, never create or delete it.

Declaration:

```yaml
services:
  reports:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared:/data

volumes:
  shared:
    external: true
    name: company_shared_data
```

Two distinct names and roles:

- `shared` is the **logical volume key in Compose**.
- `company_shared_data` is the **pre-created actual volume name** in the target Docker environment.
- `external: true` instructs Compose **not to create** and **not to delete** this volume when running `down -v`.

Before `up`, provisioning must create the volume, for example on the appropriate Docker Engine:

```bash
docker volume create company_shared_data
```

If the volume does not exist, Compose normally fails with an error because the declared external volume cannot be found. Compose **does not "auto-fix" this by creating the volume**. This is intentional behavior to avoid silently substituting fresh empty storage for a required resource.

### 5.1. `external` Does Not Change the Driver or Enable Multi-Host Sharing

By default, `docker volume create` on a single Engine creates a volume using the **`local` driver**. Declaring `external: true` does not make data concurrently usable from different Docker hosts, configure NFS, or guarantee backups or encryption.

If the volume is backed by a special plugin/driver, the resource owner must configure the proper driver, storage backend, and permissions. Compose merely attaches to the named resource in the environment where it runs.

### 5.2. `external` Restricts Allowed Declaration Attributes

When `external: true` is set, the top-level volume configuration mainly serves to describe a **reference to an existing resource**. Do not add creation options like `driver`, `driver_opts`, or `labels` alongside `external: true` as if Compose were allowed to provision and customize it: the configuration may be rejected under the Compose Specification. Put provisioning attributes in the **external volume creation** workflow.

### 5.3. External Volumes Can Be Shared Across Projects, With Controls

Two different projects can both declare an external volume with the same `name: company_shared_data`. They can then attach **the same Docker volume on the same storage environment**, but:

- Sharing a directory **does not resolve write conflicts** between two processes.
- Two database instances writing concurrently to the same data directory is normally **unsafe** unless the database engine is specifically designed for that multi-writer model.
- A volume name is not an access-control boundary; Docker daemon and filesystem permissions still require management.
- Schema/data upgrades by one project can break the other project.

Therefore, external volumes make sense for resources with clear ownership and procedures—**not** as a default shortcut for "letting multiple containers share data" while ignoring application safety.

## 6. Lifecycle Comparison Table

This table covers common cases for **Docker Compose on a single Docker host**, with properly declared volumes and no manual deletion by a user or external system.

| Operation | Compose-managed named volume | Anonymous volume | External volume |
| --- | --- | --- | --- |
| First `docker compose up -d` | Creates if missing and attaches to container | Creates a newly generated volume name when needed | **Must already exist**, then attaches |
| `docker compose stop` | Keeps data and mount | Keeps data and mount | Keeps data and mount |
| `docker compose start` | Reuses existing container and volume | Reuses existing container and volume | Reuses existing container and volume |
| `docker compose up -d --force-recreate` | Creates new container, reattaches **same-named** volume | Usually attempts to reuse anonymous volume from previous container | Creates new container, reattaches external volume |
| `docker compose up -d -V` on recreate | Does not change named volume | Requests **renewing** anonymous volume instead of reusing | Does not change external identity |
| `docker compose down` | **Keeps** volume; next `up` reattaches by name | **Keeps volume**, but next `up` does not automatically reconnect old volume | **Keeps** volume |
| `docker compose down -v` | **Deletes** named volumes declared in project `volumes:` | **Deletes** anonymous volumes attached to containers removed by `down` | **Does not delete** external volume |
| Changing project name | May use a **new volume name** with new prefix | New volume when new container is created after `down` | Still points to external volume by specified `name:` |

**Important warning:** `down -v` is a destructive data operation for project-owned named volumes. Never run it on a project with real data just to "start fresh". Conversely, **do not treat `down` as a backup**: the volume survives, but can still be destroyed by other volume management commands, disk failure, or host issues.

### 6.1. Three Questions to Answer Before Using `-v`

1. Which volumes belong to the project and do **not** declare `external: true`?
2. Is there a restore-tested backup, or is this purely disposable demo data?
3. Are there any anonymous volumes from previous runs that still exist but have **lost association with current containers**?

If you cannot answer these, **do not run `down -v`**. Inspect first using `docker compose ps`, `docker volume ls`, and `docker volume inspect`; keep in mind that Docker API access can reveal infrastructure details, so avoid posting raw inspect output from production environments publicly.

## 7. Lab A: Comparing Named and Anonymous Volumes Across `down`/`up`

We use two Alpine containers solely to write a test file; no Dockerfile, database, or Internet access is needed once the image is available. The goal is to observe **the same `down`/`up` commands yielding different data recoverability**.

### 7.1. Create `compose.yaml`

Create a dedicated directory `volume-identity-lab` and save `compose.yaml`:

```yaml
name: volume-identity-lab

services:
  named:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - named_data:/data

  anonymous:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - /data

volumes:
  named_data:
```

Explanation:

- `named` mounts source `named_data` at `/data`. Compose manages that named volume under the project.
- `anonymous` declares only mount target `/data` with no source, so Docker allocates an anonymous volume.
- Both containers run a long-lived background command so `docker compose exec` can inspect data.
- Neither service publishes ports or needs DNS to write files; the exercise strictly examines volumes.
- The data written is dummy text that can be safely discarded within this lab.

### 7.2. Write a File to Each Volume

From the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Write and read back:

```bash
docker compose exec named sh -c 'echo named-v1 > /data/record.txt'
docker compose exec anonymous sh -c 'echo anonymous-v1 > /data/record.txt'

docker compose exec named cat /data/record.txt
docker compose exec anonymous cat /data/record.txt
```

Expected output:

```text
named-v1
anonymous-v1
```

At this point, **both volumes truly store data outside the container's writable layer**. The difference is not yet in writing files, but in how configuration references the volume after container replacement.

### 7.3. Identify the Actual Volume Names

Run:

```bash
docker volume ls
docker compose ps -q named
docker compose ps -q anonymous
```

Copy each service's **real container ID** and substitute it into the placeholders below:

```bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <NAMED_CONTAINER_ID>
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <ANONYMOUS_CONTAINER_ID>
```

Output lines will look similar to:

```text
volume volume-identity-lab_named_data /data
volume 7c3a...<auto-generated-name> /data
```

This is **illustrative output**, not a fixed auto-generated volume name. Observe that the named volume carries a meaningful name while the anonymous volume carries a Docker-generated random name.

If you record the anonymous volume's name for personal verification, keep it in local lab notes; **do not hard-code this name into application configuration as a standard practice**.

### 7.4. Run `down` Then `up` and Re-Check

Run:

```bash
docker compose down
docker compose up -d

docker compose exec named cat /data/record.txt
docker compose exec anonymous sh -c 'if test -f /data/record.txt; then cat /data/record.txt; else echo "no-record-in-current-anonymous-volume"; fi'
```

Expected output:

```text
named-v1
no-record-in-current-anonymous-volume
```

Why?

1. `down` removes containers and **does not remove** the lab's volumes by default.
2. The named volume has key `named_data`, so the next `up` **finds and attaches the exact same volume** for the project.
3. The old anonymous volume may still exist on the Docker host, but once the old container is gone, `- /data` **contains no name to reference it again**.
4. Docker/Compose creates a **new** anonymous volume for the new `anonymous` container, so the previous `record.txt` does not appear in the current mount.

**Do not conclude the anonymous data was deleted merely because `cat` did not find the file.** It may still sit in an old unattached Docker volume. The core problem is **losing a stable reference path in the Compose model**.

### 7.5. Contrast with Recreate Without `down`

While the current `anonymous` container is running, write another file:

```bash
docker compose exec anonymous sh -c 'echo anonymous-current > /data/current.txt'
docker compose up -d --force-recreate anonymous
docker compose exec anonymous cat /data/current.txt
```

Compose typically **reuses the anonymous volume** from the previous container during an in-project recreate. Thus `current.txt` usually remains.

To request a **fresh anonymous volume** during recreation:

```bash
docker compose up -d --force-recreate --renew-anon-volumes anonymous
docker compose exec anonymous sh -c 'if test -f /data/current.txt; then echo "unexpected-file"; else echo "fresh-anonymous-volume"; fi'
```

Expected output this time:

```text
fresh-anonymous-volume
```

The `--renew-anon-volumes`/`-V` flag requests **not carrying over data from the previous container's anonymous volume**. It is not a command to purge all orphaned anonymous volumes on the host; a separate cleanup workflow may be required after carefully checking unused volumes.

### 7.6. End the Lab Deliberately

If you only want to stop containers while **keeping the named volume**:

```bash
docker compose down
```

In this lesson, **do not** run `down -v` until you are certain no data needs to be kept. If you intentionally want to delete practice data **for volumes still managed by Compose**, you can run:

```bash
# ONLY RUN AFTER CONFIRMING THIS IS A LAB PROJECT:
docker compose down -v
```

Note: if an earlier `down` left old anonymous volumes unattached, running `down -v` later **does not guarantee cleaning up every anonymous volume from prior runs**. Never run `docker volume prune` on a shared machine just to "tidy up"; inventory the exact volumes to be deleted first.

## 8. Lab B: Pre-Created External Volume Retained After `down -v`

The second lab demonstrates the difference between **Compose-managed named volumes** and **externally declared named volumes**.

### 8.1. Provision the Volume Before Compose

Use a lab-specific name:

```bash
docker volume create external-lab-data
docker volume inspect external-lab-data --format '{{.Name}}'
```

You must create the volume **before** Compose starts. If a team or CI lacks permission to create Docker volumes, this step belongs to a provisioning system with appropriate permissions. Never reuse another application's volume name arbitrarily.

### 8.2. Create the Compose File

Create directory `external-volume-lab` and save `compose.yaml`:

```yaml
name: external-volume-lab

services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/data

volumes:
  shared_data:
    external: true
    name: external-lab-data
```

`shared_data` is Compose's logical key; `external-lab-data` is the actual Docker volume. There is **no** `external-volume-lab_` prefix on the explicitly named volume.

### 8.3. Write Data and Run `down -v`

```bash
docker compose config --quiet
docker compose up -d
docker compose exec writer sh -c 'echo external-survives > /data/check.txt'
docker compose exec writer cat /data/check.txt
docker compose down -v
```

After `down -v`, verify **the volume still exists**:

```bash
docker volume inspect external-lab-data --format '{{.Name}}'
```

Reuse it:

```bash
docker compose up -d
docker compose exec writer cat /data/check.txt
```

Expected output:

```text
external-survives
```

Compose removed containers and networks during `down -v`, but did not delete the **external volume**. This is the lifecycle guarantee of `external: true`, **not** because the volume holds "extra-durable" data compared to other named volumes.

### 8.4. Clean Up the External Lab Separately

```bash
docker compose down
```

The external volume still exists. **Only when certain** no other container/project needs it and all data is purely from the lab, the resource administrator can delete it separately:

```bash
# ONLY DELETE THE LAB VOLUME AFTER VERIFYING NAME AND NO ACTIVE USE:
docker volume rm external-lab-data
```

If the volume is still attached to a container, Docker may refuse to remove it. Never force-delete shared external data without understanding its owner and backup policy.

## 9. Differences from Bind Mounts and tmpfs

All three concepts studied here rely on **Docker volumes**. Compose also supports other mount types:

| Mount type | Compose example | Typical use case | Key distinction |
| --- | --- | --- | --- |
| Named volume | `- pgdata:/var/lib/postgresql/data` | Local database data, project-retained caches | Docker manages a named volume |
| Anonymous volume | `- /data` | Scratch area not needing long-term name reattachment | Docker generates a random name |
| External volume | Top-level `shared: external: true`, service mounts `shared:/data` | Volume provisioned/backed up independently | **Lifecycle** policy, not a separate filesystem type |
| **Bind mount** | `- ./src:/app/src` | Development needing host-side code edits visible in container | Mounts a **host path**, not a Docker-managed volume |
| **tmpfs** | `tmpfs: - /tmp/work` | In-memory temporary data where supported | Not used to persist data across container lifecycles |

Bind mount examples like `./src:/app/src` depend on config file location, project directory, and operating system. They fit fast development loops but do not share the provisioning/reuse semantics of Docker volumes.

In particular, **do not use an anonymous volume just because you want "temporary data always auto-deleted"**. Anonymous volumes can linger after `down`; if your goal is non-persistent temporary data, intentionally pick an appropriate mount/lifecycle type and verify environment behavior.

## 10. Which Type to Choose for Development and Integration Testing Stacks?

| Need | Usually appropriate choice | Why |
| --- | --- | --- |
| PostgreSQL in a dev project, keeping data across recreates | **Named volume** | Easy to reference and reattach per project |
| Redis used purely as a rebuildable cache | Named if keeping cache; unmounted if data need not survive | Avoids unnecessary volume management |
| Files produced by a one-off task, unneeded on next run | Anonymous or tmpfs depending on requirement | No stable name needed; must understand cleanup |
| Shared data provisioned and backed up by infrastructure team | **External volume** | Compose does not own resource lifecycle |
| Source code edited on host needing hot reload | **Bind mount** | Container reads files from host directory |
| CI tests needing a clean DB on every run | Project-scoped named volume per test run, cleaned up **in a controlled way** | Prevents prior-run data from polluting tests; avoids dev/prod volumes |
| Multiple projects needing to share files | External volume or dedicated data-sharing mechanism | Requires permission control and avoiding unsafe concurrent writes |
| API/DB credentials | **Compose secrets/secret manager**, never treat regular volumes as a vault | Separates secret lifecycle from application data |

### 10.1. Applying This to PostgreSQL

A PostgreSQL service using a named volume can be declared as:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "only-for-local-training"
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgdata:
```

This example is strictly for learning environments **and must not use real passwords**. In an integration stack, the API can use `depends_on: db: condition: service_healthy`, connect to hostname `db` over the Compose network, and fetch credentials via proper secrets.

**Common pitfall:** the PostgreSQL image's `POSTGRES_PASSWORD` variable normally participates only in **initializing the cluster when the data directory is empty**. If the named volume already contains data, editing the password in `environment` does not automatically reset the role password inside the database. That is a **persistent data state** behavior, not a failed volume mount.

Similarly, changing the PostgreSQL major version may require **upgrading data via database procedures**. An existing volume does not mean the old version's data directory is compatible with the new binary.

### 10.2. Backup and Restore Are Not the Same as Mounting a Volume

A long-lived named or external volume is not automatically safe:

- Host disks or storage backends can still fail.
- Volume deletion commands or administrative mistakes can still destroy data.
- Volume data can be accidentally modified or deleted by the application.
- Copying raw files from a running database can yield an **inconsistent** snapshot without proper coordination.

For databases, prefer logical backup tools such as `pg_dump`/`pg_restore` or tested consistent snapshot solutions. In addition to taking backups, test **restore capability** in an isolated environment. Never treat `docker volume inspect` or `docker compose down` as a backup.

## 11. Common Mistakes

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| DB data "disappears" after renaming folder/project | Default named volume carries the new project prefix | Check project name and `docker volume ls`; do not delete old volumes before checking |
| Declared `- /data` expecting `down/up` to rediscover files | Anonymous volume lacks a stable source name | Switch to named volume, plan migration for data to keep |
| `down -v` wiped dev database | Volume was Compose-managed and within deletion scope | Use `-v` only for disposable tests; backup/restore as needed |
| `down -v` did not delete external volume | Intended behavior of `external: true` | Manage deletion via separate provisioning, not as a Compose bug |
| `up` reports external volume does not exist | Volume not yet created on target Docker Engine or wrong name | Check `docker volume ls`, `volumes.*.name`, and provisioning |
| Volume with `name: fixed` still deleted on `down -v` | `name:` does not automatically imply `external: true` | Set `external` policy if the resource must live outside the project |
| Named volume mounted, yet app cannot write files | Container UID/GID/directory permissions mismatch | Check environment-appropriate permissions/ownership; avoid blind `chmod 777` |
| Upgraded DB version and DB refuses to start | Data directory needs migration/upgrade, not a mount error | Back up, check DB version upgrade instructions, never delete volume as a "quick fix" |
| Changed DB init vars but user/password unchanged | Volume already holds an old cluster so init scripts do not re-run | Perform proper DB administration; do not delete data to change a password |
| `--renew-anon-volumes` hides old files | Compose created a fresh anonymous volume | Use only when discarding current anonymous data |
| External volume on host A missing on host B | Separate local drivers/storage namespaces | Configure shared backend or proper provisioning; `external` does not auto-share across hosts |
| Multiple DB containers write to the same external volume | Unsupported data contention | Never share a data directory multi-writer against database design |
| `docker volume prune` accidentally deleted data | An unreferenced volume still held data worth keeping | Inventory names and owners; never prune carelessly on shared hosts |
| Host/image files hidden when mounting volume | Mount masks existing target contents in container, or empty volume copies up depending on type | Check source/target and init data; do not confuse mount behavior with data loss |
| Backing up a live DB directory produces a broken archive | Inconsistent file copy during active DB writes | Use consistent backups/snapshots and test restores |

### 11.1. Ordered Diagnostic Workflow

1. **Inspect configuration:** `docker compose config --quiet` then inspect `volumes:` when no sensitive secrets appear in output. Verify source/target for the right service and path.
2. **Inspect project and services:** `docker compose ps -a`. Do not assume containers are still running.
3. **Inspect volumes:** `docker volume ls`; locate the actual name with project prefix or declared `external` name.
4. **Inspect container mounts:** `docker inspect ... --format '{{json .Mounts}}'` in authorized environments; compare `Type`, `Name`, `Source`, and `Destination`.
5. **Inspect application logs:** `docker compose logs --tail=100 db`; check for permission, schema, version, or credential errors.
6. **Before deleting:** verify ownership, data to preserve, backups, command intent, and project scope.
7. **After fixing:** restart the service and verify with a non-sensitive data write/read test rather than merely seeing `running`.

Do not paste volume names or inspect outputs from production systems publicly if they expose infrastructure details, paths, or sensitive data.

## 12. Self-Check Exercises

**Q1.** You declare `- pgdata:/var/lib/postgresql/data` with top-level `volumes: pgdata:`. Which group does this volume belong to?

**Answer:** A Compose-managed named volume, unless `external: true` is also set. It has logical key `pgdata` and its actual name typically carries the project prefix.

**Q2.** You declare `- /var/lib/postgresql/data` with no source specified. What kind of volume is this, and should it be used for DB data kept across `down/up`?

**Answer:** An anonymous volume. It still stores data outside the writable layer, but lacks a stable name reference in Compose; it should not be chosen for DB storage needing long-term reattachment.

**Q3.** Does `docker compose down` delete the named volume `pgdata` by default?

**Answer:** No. Named volumes are normally retained for future `up` runs. Only `down -v` requests deleting project named volumes within scope.

**Q4.** Why can an anonymous volume remain on the Docker host after `down`, yet the new container does not see old files?

**Answer:** `down` may keep the old volume while removing the container holding its mount association. An anonymous declaration has no source name to rediscover it, so the next `up` creates a new volume.

**Q5.** What is the difference between `docker compose up -d --force-recreate anonymous` and `docker compose up -d --force-recreate -V anonymous`?

**Answer:** The first normally reuses the previous container's anonymous volume; the `-V` flag requests renewing anonymous volumes instead of keeping old data. Neither deletes named volumes merely due to recreation.

**Q6.** External volume `shared_data` has `name: company_shared_data`. If the actual volume does not exist, will Compose create it automatically?

**Answer:** No. `external: true` requires the resource to exist beforehand and fails if missing. It must be pre-provisioned via infrastructure management.

**Q7.** Does `volumes: pgdata: name: fixed_db_data` (without `external: true`) protect the volume from `down -v`?

**Answer:** No. `name:` only sets the actual Docker volume name; Compose can still own and delete it. To keep a resource outside project lifecycle, declare `external` appropriately.

**Q8.** Should two independent PostgreSQL containers run concurrently using the same external volume for their data directory?

**Answer:** No, unless the software/storage architecture is explicitly designed for multi-writer operation. Two PostgreSQL processes writing concurrently to the same data directory risk data corruption.

**Q9.** You renamed the Compose project and the database now looks empty. What should you do first?

**Answer:** Check the actual Docker volume name, project prefix, container mounts, and list of old volumes. Compose likely created a named volume under the new name while the old data remains untouched.

**Q10.** A database's named volume survives every restart. Can it be considered a safe backup?

**Answer:** Not yet. Data still sits on existing storage and remains vulnerable to accidental deletion, disk failure, or application bugs. Consistent backups and restore tests are required.

## 13. Key Takeaways

- **Named volume:** has a logical name for stable Compose reattachment; suited for data that must survive container replacement and `down/up`.
- **Anonymous volume:** auto-named by Docker; should not be used when stable data references are needed across project lifecycles.
- **External volume:** still a Docker volume, usually named, but **managed outside the project**; must be pre-created and is not deleted by `docker compose down -v`.
- **`name:` does not mean `external: true`.** A volume with a fixed name can still be deleted by Compose if owned by the project.
- **`down` differs from `down -v`:** adding `-v` can destroy data in named volumes and anonymous volumes within command scope.
- **`up -V` renews anonymous volumes on recreate**; it is not a safe way to reset a database's named volume.
- **Bind mounts, tmpfs, and Docker volumes are distinct mount mechanisms**; choose based on hot-reload code, scratch data, or persistence needs.
- **Protecting data requires more than a volume:** restrict Docker access, plan backups/restores, manage schemas/migrations, and keep secrets out of configs and logs.

### Official Docker References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker volume](https://docs.docker.com/reference/cli/docker/volume/)

When you clearly distinguish **a volume's name and its lifecycle owner**, you know when containers can be recreated while preserving data, when an anonymous volume risks becoming hard to recover, and when Compose must yield management to an external system. That is the foundation for building multi-container Docker Compose stacks that are persistent, reproducible, and safe to operate.
