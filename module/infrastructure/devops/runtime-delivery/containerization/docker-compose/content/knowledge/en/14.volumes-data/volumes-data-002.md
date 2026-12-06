# Declaring Named Volumes and Mounting Them to the Right Data Paths

## Lesson Objectives

After this lesson, you will be able to:

- Explain why a container's filesystem is not suitable for long-term data storage and describe the role of **named volumes** in Docker Compose.
- Declare a named volume at the top level of YAML and mount it to the **exact data path inside the container** using both short and long syntax.
- Distinguish named volumes, bind mounts, and anonymous volumes; identify what acts as the **storage source** versus the **target path inside the container**.
- Determine data directories by **image, image version, and actual configuration** for PostgreSQL, Redis, and custom applications, avoiding path guesswork.
- Verify mounts with `docker compose config`, `docker compose ps`, `docker inspect`, and read/write tests.
- Predict outcomes when running `up`, `stop`, `restart`, `down`, `down -v`, or recreating containers; prevent data loss from changing project names, volume names, and mount paths.
- Apply sensible verification, backup, and restore workflows before updating images, modifying database configuration, or tearing down stacks.

This lesson belongs to the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module. In this module, Docker Compose is used to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration test stacks; and handle dependencies, secrets, persistent data, and troubleshooting. Named volumes decouple the **data** lifecycle from the **container** lifecycle, but they only protect data if mounted to **the exact directory the application actually uses**.

## 1. Why Do Containers Need Volumes?

When Docker creates a container from an image, the container gets a writable filesystem layer. If an application stores files in this layer, those files normally persist while **that same container** exists and across `stop`/`start`. However, when the container is **removed and recreated**, the writable layer attached to the old container is no longer the data source for the new container.

For example, a database service writes data into `/var/lib/postgresql/data`. If you do not configure suitable persistent storage, having Compose recreate the service can yield an empty database or make old data inaccessible as before.

Docker volumes solve this by attaching a storage region with an independent lifecycle to a path inside the container:

```text
Docker daemon host / volume storage
       |
       | named volume: project_db_data
       |
       v
+------------------------------------------+
| Container db                             |
|                                          |
| /var/lib/postgresql/data  <── volume     |
|           ^                              |
|           | PostgreSQL writes data here  |
+------------------------------------------+

Container is replaced ──> volume can still be reattached.
```

**Three key concepts:**

1. **Volume source**: storage resource outside the container's writable layer, such as the named volume `db_data` managed by Compose.
2. **Mount target**: path **inside the container** where the application reads/writes data, such as `/var/lib/postgresql/data`.
3. **Mount mapping**: the connection between volume source and mount target. A successful mapping **does not automatically prove** the application actually uses that path.

Therefore, the goal is not merely "having a volume declared in YAML". You must know **where the application writes** and verify that the files/data actually reside inside the mounted volume.

## 2. Distinguishing Named Volumes, Bind Mounts, and Anonymous Volumes

| Storage type | Typical Compose syntax | Storage determined by | When appropriate |
| --- | --- | --- | --- |
| **Named volume** | `db_data:/var/lib/postgresql/data` | Volume name managed by Docker; usually scoped to the Compose project. | Databases, persistent Redis, data that must survive container recreation. |
| **Bind mount** | `./src:/app/src` | Specific path on the machine **running the Docker daemon**. | Development source code, intentional config files, sharing files with host. |
| **Anonymous volume** | `/var/lib/postgresql/data` | Volume auto-named randomly by Docker, unnamed in Compose. | Temporary data or cases where an image/app intentionally uses an anonymous volume. |

Even though all three are mounts, they behave very differently.

### 2.1. Named Volume

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

`db_data` on the **left side** of `:` is the **logical name** of the volume in Compose; `/var/lib/postgresql/data` on the **right side** is the directory **inside the `db` container**. Docker normally stores named volumes in daemon-managed storage, not in a `./db_data` folder next to the YAML file.

Named volumes are easy to carry across container recreations **on the same daemon**, but they are not automatically backed up, encrypted, or synced to another daemon.

### 2.2. Bind Mount

Example:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

`./site` is a path on the host, resolved by Compose according to project and `-f` file path rules; `/usr/share/nginx/html` is the path inside the container. With a bind mount, you can edit files in `./site` and the application can see them right away. Whether edits appear over HTTP also depends on caching and application behavior.

**Do not confuse:** `db_data:/data` is a named volume; `./db_data:/data` is a bind mount. Adding `./` changes the left side from a **volume name** to a **host path**.

### 2.3. Anonymous Volume

Example:

```yaml
services:
  app:
    image: some-image
    volumes:
      - /var/lib/app/data
```

Specifying only the target above causes Docker to use an anonymous volume. An anonymous volume can still hold data; "anonymous" does **not** mean files automatically vanish as soon as the container stops. However, because it lacks a stable name for management, reattaching, backing up, and cleaning it up are far more error-prone than with a named volume. For databases requiring persistent data, prefer an explicitly named volume.

The `docker compose up -V` / `--renew-anon-volumes` option affects how Compose reuses anonymous volumes on recreation; it does not rename declared named volumes.

## 3. Declaring Named Volumes Properly at Two Levels

The minimal syntax involves **two places**: mounting the volume on the service and defining it under top-level `volumes`.

```yaml
name: volume-example

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Line-by-line explanation:

- `services.cache.volumes`: service `cache` mounts a volume at `/data`.
- `cache_data:/data`: left side is the logical volume name, right side is the path inside the Redis container.
- `volumes.cache_data` at the **top level**: tells Compose to manage the volume resource named `cache_data`.
- `redis:7-alpine`: Redis 7 image, whose data directory is `/data`.
- `--appendonly yes`: enables Redis AOF persistence, making the lab clearly show data surviving container replacement.

### 3.1. YAML Hierarchy Diagram

```text
compose.yaml
|
+-- services:
|   +-- cache:
|       +-- image: redis:7-alpine
|       +-- volumes:                     <-- MOUNT into container
|           +-- cache_data:/data
|
+-- volumes:                               <-- DECLARE source
    +-- cache_data:
```

**Two distinct mistakes:**

- Writing only top-level `volumes: cache_data:` **without** `services.cache.volumes`: the volume is declared but **not mounted to the service**; Redis data will not be protected by that declaration.
- Writing only `services.cache.volumes: ["cache_data:/data"]` while forgetting top-level `volumes.cache_data`: the Compose model may be rejected due to an **undeclared named volume**.

Bind mounts whose source is a host path (such as `./src:/app/src`) do not need to be declared in top-level `volumes`. Do not create a top-level volume entry for a bind path source.

### 3.2. Short Syntax and Long Syntax

**Short syntax:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

**Equivalent long syntax for the core mount semantics:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - type: volume
        source: cache_data
        target: /data

volumes:
  cache_data:
```

| Long syntax attribute | Meaning |
| --- | --- |
| `type: volume` | Selects a Docker volume mount rather than a bind mount. |
| `source: cache_data` | Logical name in top-level `volumes`. |
| `target: /data` | Path **inside the container**. |
| `read_only: true` | Read-only mount. Suitable only when the application does not need to write to that data. |
| `volume.nocopy: true` | Prevents copying existing image contents at the mount target into an empty volume on first mount. |

Example of a read-only volume used to share generated data with a read-only service:

```yaml
services:
  writer:
    image: busybox:stable
    command: ["sh", "-c", "mkdir -p /data && echo example > /data/message.txt"]
    volumes:
      - shared_data:/data

  reader:
    image: busybox:stable
    command: ["cat", "/data/message.txt"]
    volumes:
      - type: volume
        source: shared_data
        target: /data
        read_only: true

volumes:
  shared_data:
```

This example only illustrates mount permissions. To ensure `reader` runs after `writer` creates the file, you must coordinate execution order or use a dedicated check; sharing a volume **does not synchronize when data is written**. Containers writing concurrently to the same named volume also do not automatically get locking, synchronization, or application-level consistency.

## 4. Choosing the **Right Data Path** for the Image

A syntactically valid named volume mounted at the **wrong target** can still cause state loss when recreating containers.

Suppose Redis writes AOF to `/data`, but you declare:

```yaml
# WRONG for Redis 7 under this configuration:
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/backup

volumes:
  cache_data:
```

Compose can create and mount `cache_data` at `/backup` without error, yet Redis still writes data to `/data`. Data in `/data` does not reside in **the volume you mounted at `/backup`**. After the old container is removed or recreated, you may see an empty Redis instance and mistakenly think Docker lost the named volume's data.

**Correct fix:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

### 4.1. Common Data Path Reference

| Illustrative image/config | Typical mount path | Conditions to verify |
| --- | --- | --- |
| `redis:7-alpine` with default AOF/RDB | `/data` | Actual Redis `dir` and persistence mode; Redis in a container does not enable AOF automatically unless configured. |
| `postgres:16-alpine` official image default | `/var/lib/postgresql/data` | `PGDATA`, version tag, and Dockerfile/image reference. |
| `mysql:8.0` official image default | `/var/lib/mysql` | `datadir` actually used by the engine; image/version configuration can vary. |
| `mariadb:11` official image default | `/var/lib/mysql` | Actual `datadir` and write permissions inside the image. |
| Internal app, e.g. saving file uploads | Path configured by the app, e.g. `/app/uploads` | Path used by the app, working directory, permissions, and mount options. |

These are **image/tag-scoped examples**. Do not blindly copy a target across every major version. Specifically, when changing the **PostgreSQL major version**, read the documentation for **that exact tag** because directory layouts, `PGDATA`, and mount guidance may differ; **do not assume** an example path for `postgres:16-alpine` applies unchanged to every newer PostgreSQL release.

### 4.2. Check Image Documentation and Effective Configuration

Before declaring a volume for a new image, check:

1. Which data directory the official image documentation describes and whether variables like `PGDATA`, `dir`, or `datadir` are supported.
2. Whether the application's actual configuration file overrides the default directory.
3. Whether the entrypoint creates subdirectories or adjusts ownership before startup.
4. Whether Dockerfiles or base images declare a default `VOLUME`; a hidden `VOLUME` can spawn anonymous volumes if you do not mount over the exact path.
5. Whether the image version's instructions require mounting a **parent directory** rather than a subdirectory.

Example with default PostgreSQL 16:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: learning
      POSTGRES_USER: learning
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this example, the password is supplied via a secret **outside YAML**, and the real secret file must be created through a secure workflow. `pg_data` is mounted at the data directory appropriate for **`postgres:16-alpine` by default**. When customizing `PGDATA`, align the mount location with the actual data path and ensure that directory lies **inside the volume**. This template does not guarantee the container will start if the secret file is missing or Docker Engine is not ready.

### 4.3. Do Not Equate Host Paths with Container Paths

With a named volume:

```yaml
volumes:
  - pg_data:/var/lib/postgresql/data
```

`/var/lib/postgresql/data` is **not** a directory you need to pre-create in your repo folder. It is a path inside the container. Docker Engine manages where the volume is stored on the daemon host.

On Docker Desktop, the Engine may run inside a VM; the `Mountpoint` shown by `docker volume inspect` is not necessarily a folder you can open directly in macOS Finder or Windows Explorer. On a remote Docker context, storage resides on the **remote daemon host**, not on the laptop running the CLI.

Do not edit physical files directly inside Docker's internal storage directory from the host: doing so can break permissions, directory structures, WAL/AOF files, or corrupt data. To read or back up data, use application tools or a controlled temporary container mounting the volume.

## 5. How Volumes Are Created and Named

Given:

```yaml
name: training-stack

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Compose usually creates an actual volume named:

```text
training-stack_cache_data
```

`cache_data` is the logical name in the Compose model; `training-stack_cache_data` is the volume name managed on Docker Engine scoped to the project name.

**Project names affect volume names.** If you change `-p` or `COMPOSE_PROJECT_NAME` and run `up`, Compose may create a **different volume**, even though the YAML still says `cache_data`. A new Redis/PostgreSQL instance may start with empty data. The old volume is not necessarily lost—it may still exist under the previous project name.

### 5.1. When Should You Use a Fixed Volume Name?

Compose allows specifying the actual volume name:

```yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
    name: training-cache-data
```

The `name: training-cache-data` field instructs Docker to use that volume name **without automatically prepending the project prefix**. This is occasionally needed when multiple Compose projects must access the same data, though it reduces per-project isolation.

**Warning:** Two projects sharing a named volume with the same physical name can accidentally read/write the same data; running two database instances concurrently on the same data directory can cause **severe data corruption**. Do not set a fixed `name:` just for "easier memorization" if your goal is separating dev and CI.

### 5.2. `external` Volumes

If a volume is provisioned externally beforehand, you can use:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - existing_db_data:/var/lib/postgresql/data

volumes:
  existing_db_data:
    external: true
    name: database-data-managed-outside-compose
```

In this configuration, Docker Compose **will not create** `database-data-managed-outside-compose` if it does not exist; you or an infrastructure provisioning system must create/prepare it beforehand. Compose also **does not delete external volumes** when `down -v` cleans up the project.

Before attaching an external volume to a database, verify that the volume belongs to the right environment, matches the schema/data version, and has no other active writer. **External does not mean already backed up or having proper read/write permissions.**

### 5.3. Separating Data by Environment

A safe convention:

| Environment | Project name | Logical named volume | Typical physical volume name |
| --- | --- | --- | --- |
| Personal dev | `course_dev` | `db_data` | `course_dev_db_data` |
| Integration test | `course_ci` | `db_data` | `course_ci_db_data` |
| Staging | `course_staging` | `db_data` | `course_staging_db_data` |

These names illustrate how Compose prepends the project name when there is **no** fixed top-level volume `name` or `external`. Choosing distinct project names is a simple way to avoid dev and CI accidentally sharing a volume. You must also separate host ports and `external` resources if the stacks run on the same Docker Engine.

## 6. Container Lifecycle Is Not Data Lifecycle

Common Compose commands have very different effects:

| Operation | Impact on container | Default impact on named volume |
| --- | --- | --- |
| First `docker compose up -d` | Creates and starts container. | Creates volume if missing, then mounts it. |
| `docker compose up -d` when image/config changes | May stop and **recreate** container. | Normally reuses the referenced named volume. |
| `docker compose up -d --force-recreate` | Forces container recreation. | Named volume is remounted if name/mount is unchanged. |
| `docker compose stop` | Stops container without removing it. | Unchanged. |
| `docker compose restart` | Restarts the existing container. | Unchanged. |
| `docker compose down` | Removes Compose-managed containers and networks. | **Does not remove named volumes by default**. |
| `docker compose down -v` | Cleans up containers/networks and eligible volumes. | **Can remove top-level declared named volumes and anonymous volumes attached to containers**, losing data if unbacked up. |
| `docker compose up -V` | May recreate containers under normal conditions. | `-V` renews **anonymous volumes** when containers are recreated; it is not a command to delete named volumes. |

**Accurate statement:** volumes allow data to **potentially** outlive containers, but they do not prevent volume deletion, do not provide automatic backups, and do not keep applications working if mount paths or major image versions change.

### 6.1. Why Does Calling `down` Then `up` Usually Retain Data?

When `down` finishes, containers and networks are cleaned up while the named volume remains on the same daemon. On the next `up`, if the project name and volume mapping have not changed, Compose locates that same volume and attaches it to the new container's target.

Required conditions:

- Connecting to **the same Docker daemon/context**.
- Project name and physical volume name still match the volume holding the data.
- Mount target is still **the path the application actually reads**.
- The new image/application can read the old data and filesystem permissions allow it.
- No `down -v`, `docker volume rm`, or other cleanup deleted the data.

If any of these conditions differ, you may see a fresh empty database even though the old volume still exists elsewhere.

### 6.2. `down -v` Must Be Treated as a High-Risk Data Operation

Before running `down -v` on a test environment containing data you need to keep, verify:

1. Which daemon `docker context show` points to.
2. Whether `docker compose -p <project> ps` targets the right project.
3. Which volumes will be affected and whether they contain important data.
4. Whether a backup exists and has been restore-tested.
5. Whether the same `-f` files and `-p` project name are used consistently across `up`, `down`, and `config`.

Do not use `docker volume prune` to "fix" missing data. It is a daemon-wide volume cleanup operation that can affect multiple projects, not just the lab you are working on.

## 7. First Mount: Pre-Existing Image Data and Masking Behavior

Mounting can produce two easily misunderstood effects.

### 7.1. Existing Image Content Can Be Copied into an Empty Volume

When attaching **a new, empty named volume** to a container directory that already has files, Docker normally **copies existing contents at the mount target from the image into the volume** on first mount, unless configured otherwise. This is known as volume *copy-up/population*.

For example, an image contains `/app/defaults/sample.txt`; you mount an empty volume at `/app/defaults`. On first container creation, the sample file can be populated into the volume.

Long syntax option:

```yaml
services:
  app:
    image: example/app
    volumes:
      - type: volume
        source: app_data
        target: /app/defaults
        volume:
          nocopy: true

volumes:
  app_data:
```

`volume.nocopy: true` disables copying existing image content into the volume on initial mount. `example/app` is only a placeholder image; this example illustrates the `nocopy` field, not a directly runnable stack.

### 7.2. Mounts Can Mask Files at the Target Path in the Image

When a volume **that already contains data** is mounted at `/app/data`, the contents at `/app/data` in the image layer can be **masked (hidden) by the volume's contents**. The application sees the files in the volume, not the underlying image files at that mount path.

Consequently:

- Changing the image does not necessarily update config/data files at the mounted path to the new image's version.
- Mounting an entire application directory like `/app` can accidentally mask code or config files required by the image.
- Do not mount a volume onto a directory that merely "looks reasonable" if the image was not designed to store data there.
- For databases, verify the exact data storage directory and entrypoint initialization logic.

An existing non-empty volume **is not automatically overwritten** by same-named files from an image when the container is recreated. To upgrade data structures, use an appropriate application/database migration workflow.

## 8. Hands-On Lab: Proving Redis Keeps Data Across Recreate and `down`

This is a focused lab centered on named volumes. No web service or other database is needed. Running it live requires an active Docker Engine able to pull the Redis image; never run volume-cleanup commands on projects containing data you must keep.

### 8.1. Create the Directory and Compose File

In a dedicated directory such as `redis-volume-lab`, create `compose.yaml`:

```yaml
name: redis-volume-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data:
```

Here:

- Service `cache` runs Redis.
- Redis 7 uses `/data` for persistence files under this configuration.
- `cache_data` is a named volume created by Docker and mounted at `/data`.
- `--appendonly yes` enables AOF persistence, making it easy to observe data surviving container replacement.
- The healthcheck invokes `redis-cli ping`; a `PONG` response lets Compose evaluate service readiness.

**No `ports` are declared:** all Redis verification commands are run inside the container via `docker compose exec`, so there is no need to expose Redis on the host. This is safer and simpler than publishing port 6379.

### 8.2. Validate Configuration Before Running

Inside `redis-volume-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --volumes
docker compose config --services
```

Expected:

- `config --quiet` succeeds if the YAML is valid.
- `config --volumes` lists `cache_data`.
- `config --services` lists `cache`.

Note that `config --volumes` only lists volumes in the **Compose model**; it does not confirm that the physical volume has been created or contains data.

### 8.3. Start and Verify Redis

```bash
docker compose up -d
docker compose ps
docker compose exec cache redis-cli ping
```

Expect `redis-cli ping` to return `PONG`. If Redis is not ready immediately after `up -d`, check `docker compose ps` and `docker compose logs cache`, then retry once the healthcheck reports healthy. The lab does not assume a fixed wait time.

### 8.4. Write and Read Back Data

```bash
docker compose exec cache redis-cli SET course:key "named-volume-survives"
docker compose exec cache redis-cli GET course:key
```

Expected:

```text
OK
"named-volume-survives"
```

This is data **at the Redis application level**. The AOF configuration instructs Redis to write data into the mounted `/data` directory; when Redis shuts down cleanly, data can be recovered from the volume on the next run.

### 8.5. Observe the Volume Docker Created

```bash
docker volume ls
```

With project `redis-volume-lab` and logical name `cache_data`, the physical volume is typically named:

```text
redis-volume-lab_cache_data
```

You can inspect its metadata:

```bash
docker volume inspect redis-volume-lab_cache_data
```

The output typically contains `Name`, `Driver`, `Mountpoint`, and `Labels`. `Mountpoint` is a path on the daemon, not necessarily an easily accessible path from the machine running the CLI.

To inspect the **container's** mounts, first get its ID:

```bash
docker compose ps -q cache
```

Then replace `<container-id>` with the actual ID:

```bash
docker inspect <container-id>
```

In the `Mounts` list, look for:

- `Type: volume`.
- `Name` equal to `redis-volume-lab_cache_data`.
- `Destination: /data`.
- Appropriate read/write permissions for Redis.

**Do not rely solely on `docker volume ls`:** the existence of a volume does not prove the service mounted it at the right target. The container's mount record shows the path actually in use.

### 8.6. Force-Recreate the Container and Verify Data Persists

```bash
docker compose up -d --force-recreate cache
docker compose ps
docker compose exec cache redis-cli GET course:key
```

Expect `"named-volume-survives"` to still be returned.

`--force-recreate` forces Compose to create a new container even though the YAML has not changed. Named volume `cache_data` is reused by name, so Redis data remains if the old process stopped cleanly and the mount did not change.

To prove **the container actually changed**, compare `docker compose ps -q cache` before and after `--force-recreate`. Do not compare container names, since names can be reused within the project.

### 8.7. Run `down`, Then `up` Again

```bash
docker compose down
docker volume ls
docker compose up -d
docker compose exec cache redis-cli GET course:key
```

Expect the key to still return `"named-volume-survives"`. `down` removes project containers and networks, but **retains named volumes by default**.

If the key is missing, check project name, Docker context, mount target, AOF status, and actual volume. Do not conclude Docker deleted the data just because the container name changed.

### 8.8. Test a Wrong-Path Mount Error on a Separate Test Project

**Do not edit a lab holding data you want to keep before backing it up.** Create a separate test project with a different volume name, or simply analyze the following mistake statically:

```yaml
name: redis-wrong-mount-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - wrong_data:/backup

volumes:
  wrong_data:
```

Although `config --quiet` may pass, Redis is not instructed to write AOF to `/backup`. It still uses `/data` per the image/command settings. `wrong_data` does not protect real Redis data. This shows that **valid YAML does not equal correct storage configuration**.

To fix this, change it to `wrong_data:/data` **before creating data**, or plan a migration if data already exists. Do not delete the old volume during diagnosis.

### 8.9. Clean Up the Lab Safely

When you want to **keep the data** to test again:

```bash
docker compose down
```

When you intentionally want to **delete all Redis lab data** and have confirmed the exact Docker daemon and project:

```bash
# ONLY run on a practice project where all data can be discarded.
docker compose down -v
```

`down -v` can delete the named volume `cache_data` and its contents; never do this on important databases. If you already ran `down` earlier and the volume became unattached, deleting it requires an explicit volume-management decision rather than running `docker volume prune` indiscriminately.

## 9. Named Volumes for PostgreSQL and Structured Data

Redis is convenient for a quick lab, while relational databases add requirements around schemas, transactions, and consistent backups.

PostgreSQL 16 example:

```yaml
name: pg-volume-demo

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This configuration requires a valid secret file created outside Git and a working Docker Engine/registry before running. Never put real passwords into `POSTGRES_PASSWORD` in documentation or repositories.

### 9.1. Database Initialization and Pre-Populated Volumes

Database images typically run an entrypoint that initializes data when the data directory is **empty**. With the official PostgreSQL image, scripts in `/docker-entrypoint-initdb.d` are processed during initialization of a new database, and **do not rerun on every container recreation** once the data directory already holds a database.

Therefore:

- Changing `POSTGRES_DB` or `POSTGRES_USER` in Compose after the database is initialized **does not automatically recreate** the corresponding database or user.
- Changing the password secret file **does not automatically change the SQL password** already stored inside PostgreSQL.
- Changing the major image version **does not automatically upgrade the data format**. A dedicated backup and upgrade/migration process is required.
- When you want to create a test database from scratch, make an explicit decision to delete/reset the **test volume**, never out of habit on a production volume.

### 9.2. Why Do Image Upgrades Require Caution?

Switching from `postgres:16-alpine` to a newer major version may alter directory structure, permissions, `PGDATA`, and data format requirements. A named volume existing does not mean the new PostgreSQL release can read it directly. Always read the target tag's documentation, take a backup, and test migration on a copy of the data.

Similarly, Redis with AOF enabled versus Redis without persistence behaves differently when a container loses its filesystem layer. Data retention depends on **both the mount and the application's write policy**.

## 10. Backing Up and Testing Restores Before Changing Volumes

**A named volume is not a backup.** A volume can still be deleted by an administrative command, corrupted by filesystem errors, overwritten by an application bug, or lost if the host/daemon fails.

### 10.1. Backup Principles

1. Identify the physical volume, project, Docker daemon/context, and mount target in use.
2. Choose a backup method that is **consistent** with the application.
3. For live databases, prefer native tools like `pg_dump`/`pg_dumpall`, proper snapshot mechanisms, or vendor-supported backup workflows.
4. Do not assume copying volume files while a database writes continuously produces a consistent backup.
5. Store backups **outside the same volume** and test restore capability in an isolated environment.
6. Ensure backups are protected with proper access controls, encryption, and retention when containing sensitive data.

### 10.2. Example Filesystem Backup When the App Is Safely Stopped

For the Redis lab volume once stopped and with **no other active writers**, you can mount it read-only into a temporary container to archive files. Example for Bash on Linux/macOS/WSL with a local Docker daemon:

```bash
# Only do this after stopping the app and verifying the physical volume name.
mkdir -p backups

docker run --rm \
  -v redis-volume-lab_cache_data:/source:ro \
  -v "$PWD/backups":/backup \
  alpine:3.20 \
  tar -czf /backup/cache_data.tar.gz -C /source .
```

This illustrates mounting a volume into another container for backup, not a complete production backup procedure. If using Windows PowerShell or a remote daemon, passing host paths to `docker run -v` differs and must be verified; do not copy Bash's `"$PWD/backups"` assuming it works identically in every shell.

**Do not use direct `tar` while a database is actively writing and claim the backup is consistent.** For PostgreSQL, use supported logical/physical backups and proper restore workflows. Never restore into a volume with an active writer.

### 10.3. When Changing Volume Name or Path

Suppose you initially mounted `db_data:/var/lib/postgresql/data` and later change it to `new_db_data:/var/lib/postgresql/data`. The new container will use **a different volume**. Docker does not automatically copy data from `db_data` to `new_db_data`.

A safe workflow:

1. Verify the old volume and create a consistent backup.
2. Stop the application to prevent writes during migration when needed.
3. Prepare the new volume and restore data according to the application's instructions.
4. Verify owner/permissions, data format, and startup capability.
5. Test reads/writes, healthchecks, and integration in an isolated project.
6. Only after verifying the restore, switch the main configuration and decide when to remove the old volume.

Never "fix" an empty database by running `down -v` and `up` before knowing where the old volume is.

## 11. Volume Verification Workflow Before Deployment

A DevOps checklist when inspecting any stateful service:

| Step | Question | How to check |
| --- | --- | --- |
| **1. Compose model** | Are there top-level volumes and does the service mount the right source? | `docker compose config --quiet`, `docker compose config --volumes`. |
| **2. Target path** | Which mount target does the application actually write to? | Image/tag docs, app config such as `PGDATA`, Redis `dir`, or MySQL `datadir`. |
| **3. Mount type** | Is it a named volume, bind mount, or anonymous volume? | Inspect `services.<name>.volumes`, `docker inspect` at runtime. |
| **4. Project/context** | Which daemon holds the volume, and what is its physical name? | `docker context show`, project name, `docker volume inspect`. |
| **5. Runtime** | Did the container mount the right target with suitable permissions? | `docker compose ps`, `docker inspect <container-id>`, application logs. |
| **6. Data** | Can data be written to the right volume and read back after recreate/down? | Application-level write–read test; controlled restart/recreate. |
| **7. Safety** | Are consistent backups, proper permissions, and a rollback plan in place? | Backup/restore workflow and isolated environment testing. |

Use the exact same `-f`, `-p`, and environment variables when invoking `config`, `up`, `ps`, and `down`. Changing the project name or Docker context between commands can target **a different volume** even when the Compose file looks identical.

## 12. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `config` reports undeclared named volume | Service uses `cache_data:/data` without top-level `volumes.cache_data`. | Declare the volume at the proper YAML level; re-run `config --quiet`. |
| `config` passes but data disappears after recreate | Wrong target mount; app writes elsewhere; persistence disabled; changed volume name/project. | Check app data dir, `docker inspect .Mounts`, image/tag, and project. |
| Redis runs but keys disappear after `down`/`up` | Redis not persisting or volume mounted outside actual `dir`, using a new volume. | Verify Redis persistence/AOF, `/data`, volume name, and clean shutdown. |
| Database is empty after changing `-p` | Compose created a volume with the new project prefix; old volume may still exist. | Check `docker volume ls` and the right project/daemon; do not delete old volumes prematurely. |
| Image files "disappear" after mount | Volume already has data masking the image's target path content. | Check volume contents, mount target, and copy-up rules; redesign mount if needed. |
| `Permission denied` when DB writes data | Mismatched UID/GID, volume permissions, filesystem/SELinux, or directory setup. | Check logs, image docs, and actual permissions; fix properly without blind `chmod 777`. |
| `docker volume inspect` returns not found | Wrong physical volume name, wrong context, volume never created, or already deleted. | Check project name, `docker volume ls`, `docker context show`. |
| Data gone after `down -v` | Volume deleted by flag as designed, not default `down` behavior. | Check backups; stop cleanup operations and begin recovery. |
| Newer PostgreSQL image fails on old volume | Incompatible data format, mount layout, or major version. | Stop update, check version docs, backup and follow upgrade procedure. |
| `POSTGRES_DB` changed but database unchanged | Init variables only apply when initial data does not yet exist. | Run SQL/migration changes; do not reset production volumes. |
| Two DB services write to the same volume | Shared fixed top-level `name` or `external`; multiple writers unsupported. | Separate volumes per instance and check project/owner; never run two DBs on one data dir. |
| Data does not appear in repo folder | Named volumes are daemon-managed, not `./folder`. | Use `docker volume inspect` and proper backup tools instead of looking in the repo folder. |
| `down` then `up` on remote context reads different data | Context switched to another Docker daemon where a separate volume lives. | Verify `docker context show` and data location before deployment. |

Do not treat every "empty data" symptom as a deleted volume. **Wrong target path**, wrong project name, wrong daemon, or disabled application persistence can all produce the same symptom.

## 13. Self-Assessment Exercises

### Scenario 1 — Volume Declared but Unused

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]

volumes:
  cache_data:
```

**Question:** Can you conclude that Redis data is stored in `cache_data`?

**Answer:** No. The volume is only declared at the top level, with no mount under `services.cache.volumes`. You must add `cache_data:/data` to the service and verify Redis uses `/data` under that configuration.

### Scenario 2 — Wrong Mount Target

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/backup

volumes:
  cache_data:
```

**Question:** Why does `config --quiet` succeed yet Redis loses keys after container replacement?

**Answer:** Compose only checks that the mapping is syntactically valid. Redis still writes persistence data to `/data` in this configuration, not `/backup`. `cache_data` does not hold the actual persistence files. Fix the mount to `cache_data:/data` and re-test writing and reading.

### Scenario 3 — Changing the Project Name

Project `team_dev` has logical volume `db_data` containing saved data. A learner runs the same YAML with `-p team_ci`.

**Question:** Why can the database appear empty? Has the old data been deleted?

**Answer:** Compose may create a new named volume prefixed by project name `team_ci_db_data`; `team_dev_db_data` may still exist on the original daemon. Verify volume names and context rather than concluding data was deleted.

### Scenario 4 — Data Cleanup Commands

How does `docker compose down` differ from `docker compose down -v`?

**Answer:** `down` removes project containers and networks by default while preserving named volumes. `down -v` can also delete Compose-declared named volumes and anonymous volumes attached to containers, causing data loss. External volumes are not removed by Compose. For important data, back up and check project/context first.

### Scenario 5 — Upgrading the PostgreSQL Image

A service uses `postgres:16-alpine` with `pg_data:/var/lib/postgresql/data`. The team wants to upgrade to a new major version.

**Question:** Can they simply update the image tag and assume all data will be read cleanly because the named volume persists?

**Answer:** No. Retaining a volume differs from database compatibility. Read the target image tag documentation, verify target/`PGDATA`, check data format, take a consistent backup, and follow a supported upgrade/migration procedure.

### Scenario 6 — Two Containers Sharing One Volume

One service writes uploaded files, while another only generates thumbnails from those uploads. The team wants both to mount the same named volume.

**Suggested Answer:** They can mount the same volume if the application is designed for it; the thumbnail service should mount it read-only if it only reads, and coordination should handle files still being written. Never apply casual sharing like this to two PostgreSQL instances using the same data directory.

### Completion Checklist

- I understand that **named volumes are managed by Docker**, while mount paths live inside the container filesystem.
- I declare both `services.<service>.volumes` and top-level `volumes` accurately.
- I verify **the path where the application actually writes data**, not merely that the YAML validates.
- I distinguish named volumes, bind mounts, and anonymous volumes by source/target.
- I know `up`, recreate, and `down` preserve named volumes by default; `down -v` can delete data.
- I understand changing project name, volume name, or Docker context can point to a different volume rather than meaning the old volume was lost.
- I know preserving a volume does not equate to having backups, image-version compatibility, or consistent data.
- I can demonstrate persistence through the Redis lab by writing and reading before/after recreate and `down`.

## References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — named/anonymous volume traits, copy-up, lifecycle, and daemon-managed storage.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/) — top-level `volumes`, `name`, `external`, and referencing.
- [Docker Docs — Compose services volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — short/long syntax, `type`, `source`, `target`, `read_only`, and `volume.nocopy`.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — container recreation and preserving mounted volumes.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — retaining named volumes by default and the impact of `-v`.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspecting the service, mount, and volume model.
- [Docker Docs — Manage data in Docker](https://docs.docker.com/engine/storage/) — choosing between volumes and bind mounts by need.
- [Docker Docs — PostgreSQL official image](https://hub.docker.com/_/postgres) and [Redis official image](https://hub.docker.com/_/redis) — verifying data paths and initialization behavior per tag/image.
