# Understanding Project-Scoped Volume Names and the Impact of Changing Project Names

## 1. The Problem: Change the Project Name, Where Did the Data Go?

You have a Docker Compose stack with an API and PostgreSQL. Yesterday, running `docker compose up -d` showed all your tables and rows; today you rename the project directory, change `name:` in Compose, or run with `-p staging`, then start the stack again. The database reports "ready to accept connections", yet the application sees **an empty database as if freshly installed**.

A very common explanation is: **Compose created and mounted a new named volume**, because default volumes are named after the **Compose project**. Your old data usually still sits in the volume belonging to the old project rather than having vanished. However, data **can truly be lost** if an operator accidentally removes volumes with `down -v`, `docker volume rm`, or another cleanup command.

In the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson helps you understand:

- Why a single logical declaration `volumes: data:` can produce physical volumes like `catalog-dev_data` and `catalog-it_data`.
- How the project name is resolved and which resources change when it changes.
- Why `docker compose down` typically preserves data, whereas `down -v` can delete it.
- When to let Compose auto-name volumes versus when to use `name:` or `external: true`.
- How to inspect, isolate dev/test environments, reuse an old volume, or migrate data safely when renaming a project.

This is a foundational skill when using Docker Compose to run multi-container stacks with services, networks, environment variables, healthchecks, secrets, and persistent data in development or integration testing.

> **Most important rule:** **changing the project name does not automatically rename existing volumes and does not automatically migrate data**. Compose simply sees a new physical volume name, creates it if missing, and mounts it into the new container.

## 2. Distinguishing Logical Volume Names from Physical Docker Engine Names

Suppose `compose.yaml` is:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

There are **two naming layers**:

1. `db_data` in `services.db.volumes` and `volumes.db_data` is the **logical key** in the Compose model, linking the service to the volume declaration.
2. The physical name in Docker Engine is typically constructed by Compose following **`<project>_<volume-key>`**. For example, project `catalog-dev` gets volume `catalog-dev_db_data`.

Diagram:

```mermaid
flowchart TD
    Y["compose.yaml<br/>volumes: db_data"]
    D["Docker Engine"]
    P1["Project catalog-dev"]
    P2["Project catalog-it"]
    C1["Container db of catalog-dev"]
    C2["Container db of catalog-it"]
    V1["Named volume<br/>catalog-dev_db_data"]
    V2["Named volume<br/>catalog-it_db_data"]
    Y --> P1
    Y --> P2
    P1 --> C1
    P2 --> C2
    D --> V1
    D --> V2
    C1 -->|"mount /var/lib/postgresql/data"| V1
    C2 -->|"mount /var/lib/postgresql/data"| V2
```

Both projects use the **same Compose file**, the same service name `db`, the same `db_data` key, and even the same PostgreSQL image. Yet under default naming rules, they receive **two separate named volumes** on the same Docker Engine.

### Concepts That Must Not Be Confused

| Concept | Example | Role |
|---|---|---|
| Compose project name | `catalog-dev` | Identifies one Compose application instance on an Engine. |
| Volume key in Compose | `db_data` | Logical name used in YAML for services to reference. |
| Physical volume name | `catalog-dev_db_data` | Name used by Docker Engine to identify the named volume. |
| Mount destination | `/var/lib/postgresql/data` | Path **inside the container** where the volume's filesystem appears. |
| Image | `postgres:17-alpine` | Blueprint for creating containers, not long-term database storage. |
| Docker context/Engine | `desktop-linux` or a staging Engine | Determines **which set of Docker resources** is being operated on. |

**A physical volume name is not a host filesystem path.** The Docker volume driver governs how actual data is stored and mounted; Docker Desktop and remote Engines may store volumes inside a VM or on another host. To manage volumes, prefer the Docker CLI rather than manually modifying `/var/lib/docker/volumes`.

## 3. How Is the Project Name Selected?

To know what a new volume will be named, you must first know the **effective project name**. Docker Compose generally resolves it in descending order of precedence:

1. `docker compose -p NAME ...` or `--project-name NAME`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` in the Compose model; when merging multiple `-f` files, the final `name` value may take effect.
4. The project directory name containing the Compose config (or the directory of the first Compose file when multiple `-f` files are used).
5. The current working directory name when no file-based config is specified.

Example:

```yaml
name: inventory

services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - results:/results

volumes:
  results: {}
```

| Command/invocation | Effective project name | Default volume name |
|---|---|---|
| `docker compose up -d` | `inventory` | `inventory_results` |
| `docker compose -p inventory-dev up -d` | `inventory-dev` | `inventory-dev_results` |
| `COMPOSE_PROJECT_NAME=inventory-ci docker compose up -d` | `inventory-ci` | `inventory-ci_results` |
| Omit root `name:` and overrides | Usually the project directory name | `<project-directory>_results` |

The leading environment-variable syntax only illustrates **Bash**; PowerShell uses its own syntax. Passing `-p` is the clearest way to choose a project explicitly for a specific invocation.

When moving a repository directory or renaming a parent folder, the project name **only changes due to the folder** if you rely on directory-based naming; if you already specify `-p` or a stable root `name:`, renaming the directory does not necessarily change the project.

### Project Names Must Be Valid

Under Docker Compose rules, a project name may contain only lowercase letters `a-z`, digits `0-9`, `-`, and `_`, and must begin with a lowercase letter or digit. For instance, `billing_dev` and `billing-it` are valid. Never pass a Git branch name containing `/`, uppercase letters, or spaces directly into `-p` without sanitizing it.

### More Than Just the Volume Changes Name

When switching the project name from `catalog-dev` to `catalog-it` on the **same Engine**, Compose typically creates a new group of resources:

| Resource | Old project | New project |
|---|---|---|
| Service container `db` | `catalog-dev-db-1` (typical V2 name) | `catalog-it-db-1` |
| Default network | `catalog-dev_default` | `catalog-it_default` |
| Named volume `db_data` | `catalog-dev_db_data` | `catalog-it_db_data` |
| Image `postgres:17-alpine` | May share the Engine's image cache | May share the image |
| Bind mount `./data:/data` | Depends on host source path | **Does not auto-prepend project prefix** |
| Host port `8080` | Belongs to host port namespace | Can **collide** if both projects publish it |

Thus, **distinct project names provide default resource-management boundaries**, not absolute isolation boundaries. Projects can still share host ports, host filesystems, images, and shared external resources if configured to do so.

## 4. Persistent Volume Mechanism and Container Lifecycle

Named volumes are managed by Docker Engine outside a container's writable layer. When a service mounts:

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - app_data:/data
    command: ["sleep", "3600"]

volumes:
  app_data: {}
```

contents written to `/data` are stored in the **named volume**, not merely in the container's temporary writable filesystem. Having Compose recreate containers in the **same project** with the same volume reference normally reattaches that exact volume.

### Comparing the Three Mount Types

| Mount type | Service example | Identity/lifecycle | Affected by project name changes? |
|---|---|---|---|
| **Default named volume** | `app_data:/data` | Docker volume named by Compose | **Yes**, because the default name carries the project prefix. |
| **Bind mount** | `./host-data:/data` | Host/Engine path reference | **Not via volume prefix rules**; depends on source path. |
| **Anonymous volume** | `/data` | Docker creates a volume with no stable logical name in Compose | Cannot rely on project prefix to rediscover it like a named volume. |

An anonymous volume may still exist after its container is removed, but without a stable name in the model, a subsequent `up` **is not guaranteed to reattach that old anonymous volume**. For databases or data that must be kept, use an **explicit named volume** or an appropriately managed storage strategy.

Bind mounts can also persist data, yet changing the working directory or project path can point `./host-data` to a different host location, making the app **look like it lost data**. That is a different cause from project-prefixed named volume renaming and must be diagnosed separately.

## 5. What Actually Happens When You Change the Project Name?

Suppose you initially ran:

```bash
docker compose -p shop-dev up -d
```

with:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Docker Compose typically creates `shop-dev_db_data`. After the database has data, you run:

```bash
docker compose -p shop-test up -d
```

on the **same Docker Engine**, from the **same Compose file**.

Compose treats `shop-test` as **a separate project** and looks for `shop-test_db_data`. If that volume does not exist, the Engine creates a new volume. PostgreSQL mounts the empty volume and initializes a fresh data directory; the application therefore sees an empty database, even though `shop-dev_db_data` still exists.

### What Does Not Happen Automatically

- Compose **does not rename** `shop-dev_db_data` to `shop-test_db_data`.
- Compose **does not copy** data from the old volume to the new volume.
- Compose **does not delete** the old volume just because you ran `up` with a new project name.
- Running `docker compose -p shop-test down` does not clean up resources previously created from this Compose file under `shop-dev`.
- Using the same PostgreSQL image **does not** cause the two volumes to share data.

### Do Not Confuse an "Empty Database" with "Deleted Data"

When a new service initializes, images like PostgreSQL may run initialization on a data directory that **has no database yet**. Logs may show fresh initialization messages; that indicates the image is looking at a new/clean volume, **not proof** that old data was deleted.

Before attempting to "fix" it with volume-destroying commands, inspect old and new volume names, Docker context, actual mounts, and backup status.

## 6. Verifying Which Project Owns a Volume

### 6.1. Listing by Name and Labels

Several safe, read-only commands:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker volume ls
docker volume ls --filter label=com.docker.compose.project=shop-dev
docker volume ls --filter label=com.docker.compose.project=shop-test
```

Docker Compose attaches management labels to many volumes it creates, for example:

- `com.docker.compose.project=shop-dev`: the project that created/manages the volume.
- `com.docker.compose.volume=db_data`: the logical volume key in Compose.

You can inspect volume metadata:

```bash
docker volume inspect shop-dev_db_data
```

`inspect` reveals fields like `Name`, `Driver`, `Mountpoint`, `Labels`, and `Scope`. Do not conclude "the volume does not exist" just because a label filter returns nothing: external volumes, volumes created via Docker CLI, or older volumes may lack expected Compose labels.

### 6.2. Inspecting Which Volume a Container Currently Mounts

If service `db` is running, first obtain its container ID:

```bash
docker compose -p shop-dev ps -q db
```

On Bash, you can run:

```bash
docker inspect "$(docker compose -p shop-dev ps -q db)" \
  --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
```

Illustrative output:

```text
volume shop-dev_db_data /var/lib/postgresql/data
```

If the service has no container created yet, `ps -q` may return empty. In that case, use `docker volume ls` and `docker volume inspect` to locate existing volumes, or review the configuration model.

**Do not rely solely on container names:** users can set a fixed `container_name`. Mount metadata and labels verify resources much more reliably than guessing names.

## 7. Self-Contained Lab: Two Projects, Two Volumes, Two Datasets

This lab intentionally **avoids databases** so you can verify exact volume-naming behavior without database initialization quirks or corruption risks. It only requires a working Docker Engine and Compose V2.

### 7.1. Create `compose.yaml`

In practice directory `volume-project-lab`, create one file:

```yaml
name: volume-demo

services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data: {}
```

`name: volume-demo` itself is the default project value. In this lab, every command explicitly passes `-p`, thereby **overriding the root `name`**. Service `writer` exists so we can run `exec` to write and read a file in the volume; it publishes no host ports, allowing two projects to run side by side without port conflicts.

### 7.2. Run the First Project and Write Data

From `volume-project-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet

docker compose -p catalog-dev up -d
docker compose -p catalog-dev exec writer sh -c 'printf "%s\n" "created-by-catalog-dev" > /data/marker.txt'
docker compose -p catalog-dev exec writer cat /data/marker.txt
```

Expected output:

```text
created-by-catalog-dev
```

The file is written to the `/data` mount, so it resides in named volume `catalog-dev_data`.

### 7.3. Run Another Project from the Same File

Without editing the YAML, run:

```bash
docker compose -p catalog-it up -d
docker compose -p catalog-it exec writer sh -c 'if test -f /data/marker.txt; then cat /data/marker.txt; else echo "marker not found in catalog-it"; fi'
```

If `catalog-it` has not been used before, expected output is:

```text
marker not found in catalog-it
```

This is the correct behavior: `catalog-it_data` is a new volume, **distinct** from `catalog-dev_data`. If you see the old marker, verify whether you used the right project/Engine and whether `catalog-it_data` already existed from a prior practice run.

### 7.4. Inspect the Two Separate Volumes

```bash
docker volume ls --filter label=com.docker.compose.project=catalog-dev
docker volume ls --filter label=com.docker.compose.project=catalog-it

docker volume inspect catalog-dev_data
docker volume inspect catalog-it_data
```

You will typically see two physical names:

```text
catalog-dev_data
catalog-it_data
```

Both share the logical key `data` in Compose, yet belong to two distinct projects. Each volume holds independent data by default.

### 7.5. `down` Does Not Lose Named Volumes

Run:

```bash
docker compose -p catalog-dev down
docker compose -p catalog-it down
```

Stopping and removing containers and networks **does not delete named volumes** with regular `down`. Verify:

```bash
docker volume ls
docker volume inspect catalog-dev_data
```

Then start `catalog-dev` again:

```bash
docker compose -p catalog-dev up -d
docker compose -p catalog-dev exec writer cat /data/marker.txt
```

Expected to still print:

```text
created-by-catalog-dev
```

This proves that a stable **project + volume key** lets Compose reattach the named volume and retain data across container lifecycles.

To finish this part while keeping the lab data:

```bash
docker compose -p catalog-dev down
```

### 7.6. Contrast with the Dangerous Operation: `down -v`

**Do not run the following command in the lab** if your goal is to keep the data:

```bash
# ILLUSTRATION ONLY: removing project volumes can cause data loss
docker compose -p catalog-dev down -v
```

`down -v` requests deleting named volumes declared in the model's `volumes` section along with anonymous volumes attached to containers within Compose's management scope—**unlike** regular `down`. `external: true` resources are not deleted by Compose this way.

Before any cleanup using `-v`, confirm the project name, Engine, physical volumes, and data recovery options. Never run `down -v` merely due to a DB connection error or seeing an empty database after changing projects.

## 8. When Is a Volume Name Not Prefixed with the Project Name?

There are two important cases: **explicitly specified physical names** and **external volumes**.

### 8.1. `volumes.<key>.name` — Explicit Physical Name

```yaml
services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data:
    name: shared-data
```

Across every project using this configuration on the same Engine, the logical key remains `data` while the physical name is **`shared-data`**—not `catalog-dev_shared-data` or `catalog-it_shared-data`.

However, if two projects both mount `shared-data`:

- Data is shared at the Docker volume level.
- Two applications can overwrite or corrupt files if operating on the same files.
- Compose may still treat a non-external volume as a model-managed resource; cleanup commands, especially `down -v`, become risky and can face ownership/label issues.
- An explicit name **does not automatically provide backup policies, access control, or write locking**.

Therefore, **do not use `name: shared-data` just to "fix" perceived missing data** without clearly designing lifecycle and ownership.

### 8.2. `external: true` — Using an Already-Existing Volume

```yaml
services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data:
    external: true
    name: catalog-dev_data
```

Meaning:

- Logical key `data` in the new project points to the pre-existing physical volume `catalog-dev_data`.
- Compose **will not create this volume** if it does not exist; instead, an error prompts you to provision the external volume.
- Compose **does not own deletion lifecycle** for external volumes; `docker compose down -v` will not delete a volume declared external in this model.
- The fact that the volume carries label `com.docker.compose.project=catalog-dev` does not mean only the old project can mount it. Labels mainly reflect **original management origin**, not an ACL mechanism.

When declaring an external volume, do not mix volume-creation properties such as `driver` or `driver_opts` into the same block; the Compose Specification restricts valid properties under `external: true`, with `name` optional to identify the physical name.

### Comparing Three Naming Approaches

| Root `volumes` declaration | Physical name when project is `catalog-it` | Lifecycle behavior |
|---|---|---|
| `data: {}` | `catalog-it_data` | Compose can create and manage the volume scoped to the project. |
| `data: {name: shared-data}` | `shared-data` | Name is unprefixed; exercise extreme caution with sharing and cleanup. |
| `data: {external: true, name: catalog-dev_data}` | `catalog-dev_data` | Volume must already exist and have its lifecycle managed outside the active project. |

**None of these three approaches "auto-migrate data".** They solely determine which volume is looked up or created and attached to the container.

## 9. Advanced Lab: Changing Project Name While Intentionally Reusing the Old Volume

This exercise is **strictly for the lab marker file**; never perform it directly on PostgreSQL holding real data.

Suppose you completed Section 7, still have volume `catalog-dev_data`, and stopped `catalog-dev`'s containers using `down` **without `-v`**.

### 9.1. Create an Override File for the New Project

Add `compose.reuse.yaml` in the lab directory:

```yaml
volumes:
  data:
    external: true
    name: catalog-dev_data
```

Keep the original `compose.yaml`. When passing both `-f` files, Compose merges the model and applies the external volume definition from the override.

Before running, verify the source volume actually exists:

```bash
docker volume inspect catalog-dev_data
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next config --quiet
```

If `docker volume inspect` reports not found, **do not start the stack** and experiment blindly. Verify the Engine, original project name, and data state before proceeding.

### 9.2. Run the New Project with the Old Volume

Only after confirming the **old project has stopped writing data**, run:

```bash
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next up -d
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next exec writer cat /data/marker.txt
```

Expected output:

```text
created-by-catalog-dev
```

This runs project **catalog-next** while **intentionally mounting `catalog-dev`'s physical volume**. It demonstrates that default naming boundaries are a convention, not a lock preventing another project from accessing a volume.

Stop the new project using the same configuration files:

```bash
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next down
```

Volume `catalog-dev_data` remains because it is configured as external in the new project.

### 9.3. Critical Warning for Databases

**Never run two independent PostgreSQL instances writing concurrently to the same PGDATA directory**, even if one belongs to the old project and one to the new project. Sharing a named volume does not provide clustering, leader election, locking, or safe distributed storage. PostgreSQL may refuse to start or suffer data corruption if misconfigured.

To switch projects for a real database:

1. Identify who owns the data and the PostgreSQL/runtime version.
2. Back up and **verify restore capability**.
3. Stop writes and shut down the old database cleanly before the new project mounts the old volume.
4. Ensure the new image and configuration are compatible with the existing data directory.
5. Allow only **one** instance to use the writable data volume at a time, unless the storage/DB system is explicitly architected otherwise.

Keeping the volume unchanged does not solve everything else when switching projects: network hostnames, host ports, environment variables, secrets, process UID/GID, and mount paths can still change.

## 10. Three Strategies When Renaming a Project in Real Environments

### Strategy A — Keep the Project Name Stable

This is usually the **simplest** option if you only rename the repository directory or refactor deployment layout.

For instance, if you always want the project to be `billing-dev` regardless of directory name:

```yaml
name: billing-dev

services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data: {}
```

Or run explicitly:

```bash
docker compose -p billing-dev up -d
```

Pros: Compose continues finding `billing-dev_data` and existing project resources. Cons: you must ensure no **two independent systems** on the same Engine accidentally share the project name `billing-dev`.

Be careful when running **different Compose files with the same project name**: some containers may be flagged as orphans, and `--remove-orphans` or `down` can affect resources from the other workflow. **A project name is not an arbitrary label free of operational consequences.**

### Strategy B — New Project, Intentionally Reusing the Old Volume

When the requirement is to **change stack identity while keeping the same data directory**, you can declare `external: true` pointing to the old volume name after stopping the old app/DB.

Pros: avoids copying large amounts of data when format and permissions remain compatible. Cons: the new project still depends on a volume with legacy name/labels; clear ownership documentation and cleanup procedures are needed.

Never run `down -v` on the **old** project while it still treats the volume as managed, especially if the new project is now using that volume. Let a dedicated data-maintenance workflow decide when the volume is retired.

### Strategy C — New Project, New Volume, Controlled Data Migration

When full environment isolation is needed or the new project should own a fresh volume, create a new volume and perform a **controlled data migration** rather than merely renaming the project.

For plain file data inside a volume, after stopping all writers and verifying backups:

```bash
docker volume inspect billing-old_data
docker volume create billing-new_data
docker run --rm \
  -v billing-old_data:/source:ro \
  -v billing-new_data:/target \
  alpine:3.21 sh -c 'cp -a /source/. /target/'
```

**This is a Bash-syntax illustration strictly for plain files.** Verify exact physical volume names, Engine, owner/mode, and write permissions before running. `docker volume create billing-new_data` creates the volume via Docker CLI and does not attach Compose project labels for `billing-new`. If Compose will manage this volume afterward, plan clearly whether to declare `external: true` or handle ownership rather than assuming Compose created it.

For **PostgreSQL/MySQL**, **do not treat `cp -a` on a running database as a valid backup**. Use a database-supported backup/restore or replication/migration method ensuring a consistent snapshot and integrity verification. For example, PostgreSQL can use `pg_dump`/`pg_restore`, while restore planning must also cover roles, extensions, schemas, versions, and write downtime.

### Strategy Selection Table

| Goal | Suitable approach | Risks to manage |
|---|---|---|
| Rename project folder while keeping stack intact | Keep `-p` or root `name:` stable | Project name collision with another app on the Engine. |
| Rename project and keep old physical volume | Stop old workload; new project uses `external: true`, `name: <old-volume>` | Ownership, cleanup, avoiding concurrent DB writes with old stack. |
| Create isolated dev and test environments | Two different project names, let Compose name volumes | Host ports, bind mounts, or external resources may still collide. |
| Move DB to a new project with independent data | Backup/restore into a new controlled volume | Consistency, compatibility, rollback, permissions, and disk space. |
| Share read-only data across services | Can use an external volume with `:ro` mount where appropriate | Does not automatically enforce ACLs, update coordination, or security. |

## 11. Other Factors That Can Make Data Look "Gone"

Not every empty-data incident comes from changing the project name.

### 11.1. Changing the Volume Key in Compose

Suppose within the same `billing-dev` project you change:

```yaml
volumes:
  db_data: {}
```

to:

```yaml
volumes:
  postgres_data: {}
```

and update the service mount from `db_data:/var/lib/postgresql/data` to `postgres_data:/var/lib/postgresql/data`. Compose will look for **`billing-dev_postgres_data`** instead of **`billing-dev_db_data`**. Changing the **logical key** has the same effect as changing the project prefix.

### 11.2. Changing the Mount Location Inside the Container

```yaml
volumes:
  - db_data:/different/location
```

If PostgreSQL still reads `/var/lib/postgresql/data`, it **will not see data mounted elsewhere**, even though the old volume is intact. Always check the actual data path used by the image, not just the volume name.

### 11.3. Changing Engine or Docker Context

Running the exact same command:

```bash
docker compose -p billing-dev up -d
```

on a laptop Engine versus a staging Engine creates **two independent sets of physical resources**. Having the same name `billing-dev_db_data` on two Engines **does not mean they hold the same data**.

Check `docker context show`, `docker info`, and `docker volume ls` on the **right endpoint**. If `DOCKER_HOST` or `DOCKER_CONTEXT` is set, inspect the effective endpoint rather than assuming the default context.

### 11.4. Changing a Bind Mount Path

With `./data:/data`, changing the working directory or project location can point `./data` to a different host directory. This is unrelated to project-prefix rules for named volumes. Inspect how Compose resolves the path and what the actual mounts are.

### 11.5. Wrong Permissions or Ownership

A named volume may contain data that a service running under a different UID/GID cannot read or write. Changing `user:`, switching images, or changing platforms can trigger `Permission denied`. Never "fix" this by deleting the volume or running `chmod -R 777`; inspect permissions, owner, mount mode, and application requirements.

### 11.6. Changing Database Init Passwords

In many database images, initialization password variables and init scripts only take effect when **the data directory has no database yet**. Changing `POSTGRES_PASSWORD_FILE` or environment variables after the volume has been initialized **does not update the existing database password**. Use the database's credential-change procedure and keep secrets synchronized.

## 12. Caution When Deleting and Cleaning Up Resources

| Action | Typical impact on named volumes |
|---|---|
| `docker compose stop` | Stops containers, does not delete named volumes. |
| `docker compose up -d` same project/model | Uses or reattaches volumes by name; may recreate containers as needed. |
| `docker compose down` | Removes Compose-managed containers/networks; **keeps named volumes** by default. |
| `docker compose down -v` | **Can delete** named volumes declared in the model and associated anonymous volumes. |
| `docker volume rm <name>` | Deletes the specified physical volume, typically requiring no containers using it. |
| `docker volume prune` | Deletes unused volumes according to Docker scope and flags; inspect carefully even when no container mounts them. |
| `docker compose down` with external volume | Does not delete external volumes under that declaration. |

**Note:** a volume attached to a stopped container may still be considered "in use" by Docker. Conversely, an unattached volume **is not necessarily disposable**: it may hold data needed for recovery. Never assume "unused = disposable".

### Pre-Cleanup Checklist

1. Identify the target **Docker Engine/context**.
2. Identify the **project name** used when the data was created.
3. List and `inspect` the relevant volumes.
4. Check which containers currently mount each volume.
5. Verify backups and test restores if the data is important.
6. Only then execute approved, properly scoped deletion commands.

When a project has been renamed, **never run `down -v` repeatedly under both the old and new names** just to "clean up". That is an easy way to destroy recoverable data.

## 13. CI, Integration Testing, and Shared Environments

Project names allow multiple application stack instances to run on the same Engine. For example, each pipeline job sets:

```text
COMPOSE_PROJECT_NAME=ci_1042
COMPOSE_PROJECT_NAME=ci_1043
```

Although both use volume key `db_data`, default volumes become `ci_1042_db_data` and `ci_1043_db_data`. Thus tests in one job do not overwrite the other job's database.

Even so, real isolation requires more:

- Each job gets a **distinct**, sanitized, non-colliding **project name**.
- Never set a fixed `volumes.<key>.name` for parallel test databases.
- Never point multiple jobs to the same writable bind-mount directory without a sharing mechanism.
- Do not publish overlapping host ports on the same Engine; for internal test communication, use service DNS and container ports.
- Scope secrets and environment variables per job so they never leak across projects.
- Wait for the database to become healthy via healthchecks, while tests/apps still implement retries for transient dependency delays.
- Clean up project containers and networks cleanly; **only delete test volumes when data is truly disposable**, never touching another job's volume.

If a CI job aborts mid-run, named volumes may linger. Establish an inventory/retention policy based on project labels and age, checking data before automated pruning.

## 14. Quick Troubleshooting Table

| Symptom | Hypothesis to check | First action |
|---|---|---|
| Renamed folder and DB is empty | Default project name changed with folder | Identify old/new project, list volumes by name/label. |
| Changed `-p` from `dev` to `test`, data missing | Compose uses `test_db_data` instead of `dev_db_data` | Confirm both volumes; choose to keep project, reuse, or migrate. |
| Volume still present after `docker compose down` | Default behavior keeps named volumes | Normal; do not pass `-v` unless intending to delete data. |
| Volume gone after `down -v` | Compose-managed volume was removed | Halt all writes, assess backup recovery; do not promise undelete. |
| `docker volume ls --filter label=...` misses volume | External/manual volume lacks Compose labels | Run full `docker volume ls` and `inspect` expected name. |
| Volume name has no project prefix | `volumes.*.name` or `external: true` is set | Check interpolated Compose model and metadata. |
| Two projects affect each other's data | Pointing to the same physical volume or bind mount | Check `Mounts`; separate volumes, never share DB writes. |
| DB reports `Permission denied` | Mismatched UID/GID/mount mode | Inspect permissions and owner; never delete volume to "fix". |
| Changed project but app says host port in use | Two stacks publishing the same host port | Change host port or stop the conflicting stack; unrelated to volumes. |
| Old data exists but app reads different tables | DB/schema/name/connection string changed | Check actual database, user, schema, env vars, and logs. |
| Same project name on another server shows different data | Different Engine/context | Verify endpoint and volume store where app runs. |
| Volume exists but is not remounted | Changed volume key or mount path | Check `services.*.volumes` and resolved physical name. |

## 15. Self-Check Exercises

### Exercise 1 — Predicting the Volume Name

Given:

```yaml
name: notes

services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - files:/data

volumes:
  files: {}
```

If you run `docker compose -p notes-it up -d` on an Engine with no existing volumes, what is the default physical volume name?

**Answer:** **`notes-it_files`**. The `-p notes-it` option takes precedence over top-level `name: notes`.

### Exercise 2 — Why Does the DB Look Like It "Lost Data"?

Yesterday you ran `docker compose -p orders-dev up -d`; today you ran `docker compose -p orders-test up -d`. Both use `db_data:/var/lib/postgresql/data`. Can you conclude the old data was deleted?

**Answer:** **No.** Typically there are two volumes, `orders-dev_db_data` and `orders-test_db_data`. Inspect the Engine, `docker volume ls`, `inspect`, and container mounts before drawing conclusions. The empty data may simply be the new project using a new volume.

### Exercise 3 — Named Volume vs. Bind Mount

With `db_data:/data`, how does changing the project name affect it? What about `./data:/data`?

**Answer:** Default named volumes carry a project prefix, so changing the project name can create a new volume. Bind mounts use a **host path**; they do not get a project prefix, though changing the working directory or source path can point them at different data.

### Exercise 4 — When to Use External

A new project must read data from an existing volume `oldproject_reports`. You want Compose **neither to auto-create nor auto-delete** that volume. How should you write the top-level volume declaration?

**Answer:**

```yaml
volumes:
  reports:
    external: true
    name: oldproject_reports
```

The service must mount `reports:/appropriate/path`. Even when declared external, you must still manage permissions and concurrent read/write safety across services.

### Exercise 5 — Does Cleanup Delete Data?

Explain the difference between:

```bash
docker compose -p reports-dev down
docker compose -p reports-dev down -v
```

**Answer:** `down` normally keeps named volumes; `down -v` additionally requests removing model-declared named volumes and associated anonymous volumes, which can cause data loss. External volumes are not removed by Compose via their external declaration.

### Exercise 6 — Two Databases Sharing One Volume?

Two PostgreSQL projects both mount volume `shared-postgres-data` at `/var/lib/postgresql/data` and run concurrently to "share one database". Is this safe?

**Answer:** **No.** Sharing a data directory does not form a cluster; two independent PostgreSQL servers writing concurrently can corrupt data or refuse to start. To share a database, run **one** database service accessed over the network with proper permissions, or build an official replication/clustering setup.

### Exercise 7 — Finding Resources on Docker Engine

You know the old project was `billing-dev` and the volume key was `data`, but you are unsure if the volume still exists. What two read-only commands check this on the active Engine?

**Answer:**

```bash
docker volume ls --filter label=com.docker.compose.project=billing-dev
docker volume inspect billing-dev_data
```

Also run `docker context show` to confirm you are querying the right Engine.

### Exercise 8 — Inspecting Effective Mounts

How do you confirm that the `db` container of project `orders-dev` is actually mounting `orders-dev_db_data` at `/var/lib/postgresql/data`?

**Answer:** Run `docker compose -p orders-dev ps -q db` to get the container ID, then inspect `.Mounts` via `docker inspect <ID> --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'`.

## 16. Official References

- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Use a volume in Docker Compose](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Specify a Compose project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker volume ls](https://docs.docker.com/reference/cli/docker/volume/ls/)
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)

**Key Takeaway:** For named volumes without an explicit physical name, Compose normally names them **`<project>_<volume-key>`**. Changing the project name changes the volume name Compose looks for, so the application may mount a fresh volume and appear empty while the old volume still remains. Always verify the **Docker Engine, project name, volume key, physical volume name, and actual mounts** before cleaning up or moving data. To change projects safely, keep the project name stable, reuse an external volume in a controlled manner, or back up and restore into a new volume—**never let independent databases write concurrently to the same data directory**.
