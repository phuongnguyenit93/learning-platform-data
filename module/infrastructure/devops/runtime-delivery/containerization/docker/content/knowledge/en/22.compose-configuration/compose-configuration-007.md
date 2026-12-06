# Setting Project Names to Avoid Mixing Environments and Resources

A development team may run the same Docker Compose application for multiple purposes: `dev` for coding, `staging` for testing releases, a review environment per pull request, and multiple concurrent CI test runs. If all of them use the **same Compose project name** on one Docker Engine, they can be treated as **the same resource group**, even if the deployer thinks each directory or run is independent.

The consequences are immediate: `docker compose up` in one place affects services from another; container lists intermingle; a `down --remove-orphans` cleans up the wrong workload; or data volumes get reused unexpectedly. Therefore, **setting an explicit and consistent project name is a fundamental way to separate environments**, not merely a way to make `docker ps` output look tidier.

This lesson belongs to the **Compose Configuration** chapter of the Docker module, connecting to Docker Engine, container networking, volumes, Compose CLI, CI/CD workflows, and safe operations. The focus is on **how Compose chooses the project name, which resources are named by project, how to verify, and exceptions where environments still collide**.

> **Lab scope:** Uses Docker Compose v2 via `docker compose` on Docker Engine/Docker Desktop. The lab runs two projects named `compose-name-lab-dev` and `compose-name-lab-staging`, uses only the `busybox:1.36` image, opens no host ports, and requires no real database. **Run only on a practice Docker host** after confirming the lab names are not in use by another project.

## 1. A Project Is the Management Boundary in Compose

A `compose.yaml` file describes services and resources such as networks and named volumes. When Compose creates them on Docker Engine, it attaches those objects to **a project**; the project name distinguishes deployments.

For example, with the same two services `web` and `db`:

```mermaid
flowchart TB
    SOURCE["One Compose definition<br/>services: web, db<br/>volumes: db-data"]
    SOURCE --> DEV["Project: shop-dev"]
    SOURCE --> STG["Project: shop-staging"]
    DEV --> DC["shop-dev-web-1<br/>shop-dev-db-1"]
    DEV --> DN["shop-dev_default"]
    DEV --> DV["shop-dev_db-data"]
    STG --> SC["shop-staging-web-1<br/>shop-staging-db-1"]
    STG --> SN["shop-staging_default"]
    STG --> SV["shop-staging_db-data"]
```

This is a **diagram of common naming conventions**, not directly measured output. Containers in Compose v2 typically use hyphens between project, service, and replica number; some legacy compatibility modes may differ. Compose-managed networks/volumes usually have names shaped like `PROJECT_NETWORK` or `PROJECT_VOLUME`.

| Object | Logical name in YAML | Typical Docker resource name |
| --- | --- | --- |
| Project | `shop-dev` | Orchestration parameter, not a container |
| Service | `web` | Container `shop-dev-web-1` |
| Service | `db` | Container `shop-dev-db-1` |
| Default network | `default` | `shop-dev_default` |
| Named volume | `db-data` | `shop-dev_db-data` |
| Service DNS name | `db` | Used inside the project's network, e.g., `db:5432` |

**Project name is not service name:** Across two projects `shop-dev` and `shop-staging`, both can have a service named `db`. Inside each separate default network, `db` resolves to the container of the **corresponding project**. You do not need to cram environment names into every service name when projects already distinguish them.

### 1.1. Project Name Is Not an Absolute Security Boundary

The project name helps Compose name and manage resources separately. It **does not protect** data if two services bind the same host directory, share an external volume/network, share a Docker daemon with broad admin access, or publish to the same host port.

Another differently named project can also **intentionally connect to an accessible network/volume** if the actor holds corresponding Docker Engine permissions. Therefore, "different project" is an **operational isolation default**, not an IAM mechanism, guaranteed container sandbox, or tenant security boundary.

## 2. In What Order Does Docker Compose Determine the Project Name?

Compose has several ways to select a project name. Per Docker Docs, **precedence from highest to lowest** is:

| Priority | Project name source | Example |
| --- | --- | --- |
| **1 — highest** | CLI `-p` or `--project-name` | `docker compose -p shop-dev up -d` |
| **2** | Environment variable `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop-dev` |
| **3** | Top-level `name:` field in Compose file | `name: shop-dev` |
| **4** | Name of the project directory containing the Compose file, or based on the first file in `-f` | Folder `shop-dev/` |
| **5 — lowest** | Current working directory name if no Compose file is specified | CLI execution directory |

When passing **multiple Compose files** via `-f` containing `name:` fields, **the last `name:` value in the merged file chain** takes effect, unless overridden by `-p` or `COMPOSE_PROJECT_NAME`.

Valid project names contain only **lowercase letters a–z, digits 0–9, hyphens `-`, or underscores `_`**, and **must start with a lowercase letter or digit**. Examples:

| Name | Result | Reason |
| --- | --- | --- |
| `shop-dev` | Valid | Lowercase and `-` |
| `shop_staging2` | Valid | Lowercase, `_`, and digits |
| `pr42` | Valid | Starts with lowercase letter |
| `2shop` | Valid | Starts with digit |
| `ShopDev` | Invalid | Contains uppercase letters |
| `shop.dev` | Invalid | Contains a dot |
| `-shop` | Invalid | Starts with `-` |
| `shop dev` | Invalid | Contains whitespace |

Do not merely swap spaces or cram overly long project names. A short, stable, traceable convention is better.

### 2.1. Method 1: Specify `-p` Directly on the CLI

```bash
docker compose -p shop-dev config
docker compose -p shop-dev up -d
docker compose -p shop-dev ps
docker compose -p shop-dev down
```

`-p` applies **to the current Compose invocation**; it **does not modify the Compose file** and does not ensure subsequent terminals/commands reuse the same name. Every step of the workflow — `up`, `logs`, `exec`, `ps`, `down` — must specify **the same project name** or share consistent naming configuration.

This is explicit and well-suited for CI pipelines, labs, and deployment scripts.

### 2.2. Method 2: `COMPOSE_PROJECT_NAME`

In Bash, you can pass the environment variable for a single invocation:

```bash
COMPOSE_PROJECT_NAME=shop-dev docker compose config
COMPOSE_PROJECT_NAME=shop-dev docker compose up -d
COMPOSE_PROJECT_NAME=shop-dev docker compose ps
```

Or export it for a shell session:

```bash
export COMPOSE_PROJECT_NAME=shop-dev
docker compose config
docker compose up -d
docker compose ps
unset COMPOSE_PROJECT_NAME
```

**Do not forget the variable persists in the terminal**: if you `export COMPOSE_PROJECT_NAME`, then `cd` into another project folder and run `docker compose up`, the new project name **may still be `shop-dev`**. Therefore, scope the variable strictly to the appropriate job/session or pass `-p` explicitly.

Compose can also pick up `COMPOSE_PROJECT_NAME` through environment file loading mechanisms when configured appropriately. Inspect the **resolved project name** using `docker compose config` instead of inferring from a `.env` file without checking existing shell environment variables.

### 2.3. Method 3: Top-Level `name` in the Compose File

```yaml
name: shop-dev

services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

Top-level `name:` is the default project name for this configuration unless higher-priority `-p` or `COMPOSE_PROJECT_NAME` overrides it.

To reuse one Compose file across environments, you can combine interpolation:

```yaml
name: ${STACK_PROJECT:-shop-dev}

services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

When `STACK_PROJECT` has no value, Compose uses `shop-dev`. When CI passes `STACK_PROJECT=shop-pr42`, the top-level name becomes `shop-pr42` — **though it still has lower precedence than `-p` and `COMPOSE_PROJECT_NAME`**.

**You do not need to declare top-level `version:` just to use `name:`.** The current Compose Specification treats `version` as a legacy compatibility field, not required for schema selection.

### 2.4. Method 4: Default From Directory Name

If run inside `/projects/checkout/` with `compose.yaml`:

```bash
cd /projects/checkout
docker compose config
docker compose up -d
```

Without a higher-precedence naming mechanism, the project name is typically `checkout`. Directory-based naming is convenient for personal projects on a local machine, yet **prone to collisions on CI/shared hosts** if multiple working copies share the same basename like `app`, `repo`, or `backend`.

If the directory name has uppercase letters, spaces, or invalid characters, pick a valid project name using one of the methods above rather than expecting Compose to always sanitize it as desired.

## 3. Decision Table When Multiple Name Sources Exist

Suppose `compose.yaml` contains:

```yaml
name: from-file
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

| Available inputs | Chosen name | Reason |
| --- | --- | --- |
| Only file with `name: from-file` | `from-file` | Top-level name |
| Shell has `COMPOSE_PROJECT_NAME=from-env` | `from-env` | Env beats file |
| Shell has env, yet CLI runs `-p from-cli` | `from-cli` | CLI is highest |
| No env and no `name:`, folder `shop/` | `shop` | Project directory name |
| Two files `-f base.yaml -f env.yaml` have `name: base` and `name: env` respectively | `env` | Last file's `name` wins if no CLI/env |

Inspect *before modifying containers*:

```bash
# Only reads/normalizes Compose model; does not create containers or delete data.
docker compose -p from-cli config

# Lists services, networks, and volumes declared in the model.
docker compose -p from-cli config --services
docker compose -p from-cli config --networks
docker compose -p from-cli config --volumes
```

`docker compose config` output usually includes the resolved project name under `name:`. If the result is not what you expect, **do not rush to run `up`/`down`**; fix `-p`, env, top-level name, or file paths first.

## 4. How Are Resources Separated by Project?

With a simple Compose configuration:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data

volumes:
  app-data:
```

When running this same file under two project names, Compose typically creates:

| Type | Project `compose-name-lab-dev` | Project `compose-name-lab-staging` |
| --- | --- | --- |
| Logical service | `app` | `app` |
| Container (v2 convention) | `compose-name-lab-dev-app-1` | `compose-name-lab-staging-app-1` |
| Default network | `compose-name-lab-dev_default` | `compose-name-lab-staging_default` |
| Named volume | `compose-name-lab-dev_app-data` | `compose-name-lab-staging_app-data` |
| Internal DNS | `app` on dev network | `app` on staging network |

**Data written into dev's volume does not appear in staging's volume** just because the two Compose files are identical. This is the intended separation for databases or test data.

However, these examples represent **default conventions**. If you use `container_name:`, `volumes.<key>.name:`, `networks.<key>.name:`, `external: true`, bind mounts, or host ports, certain resources **are no longer project-scoped by the rules above**.

### 4.1. Check Labels Instead of Guessing Only by Name

Compose attaches metadata labels to managed resources, such as:

- `com.docker.compose.project` for the project owning the resource.
- `com.docker.compose.service` for the service on a container.
- `com.docker.compose.network` for a Compose-managed network.
- `com.docker.compose.volume` for a Compose-managed named volume.

The following inspection commands are useful on the Docker host running the lab:

```bash
docker ps -a --filter label=com.docker.compose.project=compose-name-lab-dev
docker network ls --filter label=com.docker.compose.project=compose-name-lab-dev
docker volume ls --filter label=com.docker.compose.project=compose-name-lab-dev

docker compose -p compose-name-lab-dev ps -a
docker compose ls
```

Reading labels prevents mistaking resources when multiple projects share service names. Yet **never rely solely on a name prefix to decide to delete resources**; verify that the object actually belongs to the environment you manage.

## 5. Lab: Running Dev and Staging From the Same `compose.yaml`

This is the core of the lesson. We intentionally **omit top-level `name:`** in the file so we can see the effect of `-p` and avoid depending on directory names.

### 5.1. Prepare the Compose File and Check for Collisions

In **a new directory dedicated to the lab**, create `compose.yaml`:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data

volumes:
  app-data: {}
```

Before running, verify the lab names are **not already in use** on your Docker Engine:

```bash
docker compose -p compose-name-lab-dev ps -a
docker compose -p compose-name-lab-staging ps -a

docker volume ls --filter name=compose-name-lab
docker network ls --filter name=compose-name-lab
```

If real containers/volumes/networks with these names already exist and were not created by you for this lab, **stop, pick different lab names**, and update the project names consistently across all commands. Never overwrite or delete resources of unknown ownership.

### 5.2. Inspect Resolved Project Names

```bash
docker compose -p compose-name-lab-dev config
docker compose -p compose-name-lab-staging config
```

Only `-p` differs, yet the project name in output differs. Because the Compose file has volume `app-data`, the actual names on the Engine are separated by project once resources are created.

### 5.3. Run Two Independent Environments

```bash
docker compose -p compose-name-lab-dev up -d
docker compose -p compose-name-lab-staging up -d

docker compose -p compose-name-lab-dev ps
docker compose -p compose-name-lab-staging ps
docker network ls --filter name=compose-name-lab
docker volume ls --filter name=compose-name-lab
```

In the lab, both `app` containers run `sleep 3600`, yet each sits in a **different project** and mounts a **different named volume**. They need no `ports` because no server is running.

### 5.4. Write Different Data to Prove Volumes Are Not Mixed

```bash
docker compose -p compose-name-lab-dev exec -T app \
  sh -c 'printf "environment=dev\n" > /data/environment.txt'

docker compose -p compose-name-lab-staging exec -T app \
  sh -c 'printf "environment=staging\n" > /data/environment.txt'

docker compose -p compose-name-lab-dev exec -T app \
  cat /data/environment.txt

docker compose -p compose-name-lab-staging exec -T app \
  cat /data/environment.txt
```

Expected result:

```text
environment=dev
environment=staging
```

The two `cat` commands run inside **two different containers**. Both read `/data/environment.txt` yet get distinct contents, because `/data` is attached to **two project-scoped named volumes**.

### 5.5. Inspect Labels and Actual Mount Sources

```bash
docker inspect --format \
  '{{index .Config.Labels "com.docker.compose.project"}}' \
  "$(docker compose -p compose-name-lab-dev ps -q app)"

docker inspect --format \
  '{{json .Mounts}}' \
  "$(docker compose -p compose-name-lab-staging ps -q app)"

docker volume inspect compose-name-lab-dev_app-data
docker volume inspect compose-name-lab-staging_app-data
```

In `.Mounts`, check `Name` and `Destination` to see which volume is attached at `/data`. The two different volume names are Engine-level proof; the two different file contents are application-level proof.

### 5.6. Stop/Down and Reuse the Right Data

```bash
# Stop and remove only dev's container/network; do not use -v.
docker compose -p compose-name-lab-dev down

# Staging keeps running because it is managed by a different project.
docker compose -p compose-name-lab-staging ps

# Recreate dev with the exact same project name.
docker compose -p compose-name-lab-dev up -d
docker compose -p compose-name-lab-dev exec -T app \
  cat /data/environment.txt
```

Expected result after dev `down` then `up`: still `environment=dev`, because `down` by default **does not remove declared named volumes**. If you rerun the same file under a completely different project name, Compose typically creates **a new, separate volume**, so the old file does not appear.

**Note when doing the lab slowly:** The `sleep 3600` service exits after roughly one hour. If the container is no longer running, check `docker compose ... ps -a` and run `up -d` again; do not assume the volume was deleted just because `exec` failed.

### 5.7. Clean Up the Lab Without Deleting Anyone Else's Data

First stop both exact projects:

```bash
docker compose -p compose-name-lab-dev down
docker compose -p compose-name-lab-staging down
```

If this is a dedicated Docker host and you **have confirmed** the two volumes hold only lab files, you can remove them by exact name:

```bash
# ONLY do this after confirming these volumes belong to your lab.
docker volume inspect compose-name-lab-dev_app-data
docker volume inspect compose-name-lab-staging_app-data

docker volume rm compose-name-lab-dev_app-data
docker volume rm compose-name-lab-staging_app-data
```

Never delete named volumes on real systems without checking data, backups, and ownership. **Do not run `docker system prune`, `docker volume prune`, or `docker compose down -v` on a shared host just to clean up a lab.**

## 6. When Two Environments Still Mix Resources Despite Different Project Names

This is the most crucial takeaway after learning default behavior. `-p dev` and `-p staging` **do not guarantee isolation** of resources outside Compose-managed defaults.

| Resource | Why can it still collide? | Design controls needed |
| --- | --- | --- |
| Host port | Both projects publish the same `0.0.0.0:8080` | Use distinct host ports or do not publish if unneeded |
| Bind mount | Both mount `./data` from the **same project folder** or same absolute host path | Use separate folders per environment, control permissions/backups |
| `container_name` | Engine container names are global per daemon | Avoid hardcoding; let Compose name by project |
| `networks.<key>.name` | Explicit name is used **verbatim**, without project prefix | Name per environment or use external networks intentionally |
| `volumes.<key>.name` | Explicit name is used **verbatim** | Name per environment; avoid unintentional storage sharing |
| `external: true` | Multiple projects can reference the same existing network/volume | Intentional sharing, ACLs, and dedicated lifecycle governance |
| Image tag | Same tag `myapp:latest` on local image store/registry | Tag/digest per build/release and control sources |
| External secrets/configs | Same file source or non-project-scoped resource | Separate permissions and sources per environment |
| Docker daemon | Shared admin API/socket, storage, and system resources | Never treat project name as an isolation/security boundary |

### 6.1. Host Port Collisions

Example **not to run concurrently** without adjustment:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "8080:80"
```

Running two projects with this same file causes the second project to fail binding the same host address/port, even though network/container names differ. Host ports **have no project namespace**.

Simple separation:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18080}:80"
```

Specify a different `API_HOST_PORT` per environment: e.g., dev 18080, staging 18081. This config **publishes only to host loopback** in the example; for production, design explicit ingress, TLS, firewalls, and access limits.

**Do not rely on project names to route host ports.** Two Nginx containers in two projects can both listen internally on port 80 without conflict; conflicts occur only when both attempt to claim the same host address/port.

### 6.2. Bind Mounts Still Point to the Same Path

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - ./app-data:/data
```

If the same Compose file is run twice from the **same project directory** with `-p dev` and `-p staging`, bind mount `./app-data` can point to the **same host folder**. Changing the project name does not turn a bind mount into a named volume.

To separate, use environment-specific sources:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./runtime-data/${DATA_DIR_NAME:-dev}
        target: /data
        bind:
          create_host_path: false
```

In this configuration, **create the chosen host directory beforehand**; `create_host_path: false` detects a missing source rather than silently creating an empty folder. Apply this only when source paths and shell/Compose environments are controlled. For databases, project-scoped named volumes are often cleaner than bind paths when direct host file management is unnecessary.

### 6.3. Explicit Volume/Network Names Do Not Automatically Receive Project Prefixes

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data
    networks:
      - backend

volumes:
  app-data:
    name: shared-app-data

networks:
  backend:
    name: shared-backend-net
```

In this example, `shared-app-data` and `shared-backend-net` are **explicit resource names** and **do not automatically change to `dev_shared-app-data` or `staging_shared-app-data`** when `-p` changes. Running multiple projects declaring the same explicit resource can trigger ownership label conflicts, warnings, errors, or unintended sharing depending on resource type and scenario.

Do not use this pattern to "try sharing a database" between staging and dev. If true sharing is intended, use a **separately managed external resource** with approved access and proper application concurrency handling.

### 6.4. `container_name` Breaks Default Naming

```yaml
services:
  app:
    image: busybox:1.36
    container_name: app
    command: ["sleep", "3600"]
```

Container name `app` is **unique across the Docker Engine**. If two different projects run this Compose file together, the second project can fail with **container name already in use**, even with distinct project names. Furthermore, Compose cannot scale a service with `container_name` to multiple replicas normally.

**Recommendation:** Usually **omit `container_name`**; use the service name for DNS connectivity and `docker compose -p PROJECT exec SERVICE` for operations.

## 7. Project Names and Multi-Environment CI/CD Workflows

On a shared CI runner, multiple jobs may check out into identically named directories such as `repo`. Letting Compose default to the directory basename can lump concurrent jobs into the same project. A good convention embeds the environment and job/build ID:

```text
shop-dev
shop-staging
shop-prod
shop-pr42
shop-ci-1042
shop-ci-1043
```

Bash example where CI provides `CI_JOB_ID`:

```bash
# Use only if CI_JOB_ID actually exists and is controlled.
PROJECT_NAME="shop-ci-${CI_JOB_ID}"
docker compose -p "$PROJECT_NAME" config
docker compose -p "$PROJECT_NAME" up -d

# Run pipeline tests in a separate step.
# Always clean up that exact project when finished.
docker compose -p "$PROJECT_NAME" down
```

`CI_JOB_ID` must be normalized to contain only characters allowed by Compose; avoid passing branch names with `/`, dots, uppercase letters, or special symbols directly. In real workflows, use a CI-sanitized project variable of reasonable length that is unique across the Docker host.

### 7.1. Every Stage in a Pipeline Must Use the Same Name

An error-prone example:

```bash
docker compose -p shop-ci-1042 up -d

# WRONG: missing -p, may inspect/delete a different project by mistake.
docker compose ps
docker compose down
```

Replace with:

```bash
PROJECT_NAME="shop-ci-1042"
docker compose -p "$PROJECT_NAME" up -d
docker compose -p "$PROJECT_NAME" ps
docker compose -p "$PROJECT_NAME" logs --tail=50
docker compose -p "$PROJECT_NAME" down
```

**Do not copy these two blocks into production to test.** They contrast operations with and without project names. In a good pipeline, pass the exact same project name variable to **all** Compose commands and record it in log metadata for traceability.

### 7.2. Compose Profiles Do Not Create New Project Names

`profiles` enable or disable services by environment/task, such as `debug` or `test`. However, `--profile debug` **does not automatically create a `shop-debug` project** and does not separate that project's named volumes/networks.

If dev and staging need to run **concurrently with separate data**, they must have different project names (along with separated external/host-level resources), not merely different profiles.

## 8. Orphans: The Risk When Multiple Deployments Share a Project Name

Compose tags containers belonging to the same project using labels. If you use the same project name with **two Compose files that do not share the same service set**, Compose can treat containers from one file as **orphans** relative to the other.

Example:

```text
File A with project=shop-dev:
  services: api, db

File B with project=shop-dev:
  services: web, cache

When using File B:
  api, db may be reported as orphans of project shop-dev.
```

Consequences:

- A `docker compose up` with a different service set can update containers whose service names collide within the same project.
- Compose may warn about orphan containers if they carry the project label while being absent from the current model.
- `docker compose up --remove-orphans` or `docker compose down --remove-orphans` can delete project orphans, **not just containers the caller thinks "belong to my directory."**
- Using `down -v` can also delete named volumes declared in the current Compose file. When a project is accidentally shared due to a name collision, data-loss risk is severe.

**How to avoid:** give each independent environment its own project name; never share one project name across two stacks not designed to be managed together. Before using `--remove-orphans`, inspect container lists and project labels, understand the impact, and have a backup/rollback plan.

### 8.1. Inspect Before Cleaning Up or Redeploying

```bash
docker compose -p shop-dev config
docker compose -p shop-dev ps -a
docker ps -a --filter label=com.docker.compose.project=shop-dev
docker network ls --filter label=com.docker.compose.project=shop-dev
docker volume ls --filter label=com.docker.compose.project=shop-dev
```

**Never run `docker compose -p shop-dev down --remove-orphans -v` as a "test run"**: it is a destructive operation, not a dry run. Check with read-only commands and confirm exact projects/volumes before cleaning up.

## 9. Real-World Scenario: One Codebase, Three Environments

Suppose a `payments` application consists of an API, Redis, and a background worker. The codebase may be identical, yet you must distinguish:

| Attribute | Dev | Staging | Production |
| --- | --- | --- | --- |
| Project name | `payments-dev` | `payments-staging` | `payments-prod` |
| Image | Dev tag or build from source | Candidate tag/digest | Approved digest |
| Database/volume | Test data | Staging data | Production data |
| Network | Dev network | Staging network | Prod network |
| Host port/ingress | Loopback or dev port | Dedicated staging port | Production ingress/TLS |
| Secrets/config | Dev secrets, narrow scope | Staging secrets | Prod secrets per policy |
| Logs/monitoring | For debugging | Pre-release testing | Operational tracing, alerting |
| Cleanup | Test data can be wiped deliberately | Per staging retention | Never auto-delete data |

**Project naming solves only part of the table.** To truly avoid mixing environments, separate database connection details, secrets, network ownership, host bind paths, ingress, and image artifacts, while ensuring operators hold appropriate permissions.

### 9.1. One Compose File With Shared Structure Across Environments

Configuration model example:

```yaml
services:
  api:
    image: ${APP_IMAGE:?set APP_IMAGE}
    environment:
      APP_ENV: ${APP_ENV:-dev}
      DB_HOST: db
    ports:
      - "127.0.0.1:${HOST_PORT:?set HOST_PORT}:8080"
    depends_on:
      - db

  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: ${DB_PASSWORD:?set DB_PASSWORD}
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data: {}
```

This is an **illustrative template**, not a runnable lab: a real API also needs application config, Postgres data layout/tags matching the chosen version, migrations/backups, and proper secret handling. `DB_PASSWORD` in the example demonstrates interpolation; **putting real passwords in easily exposed files/env vars is discouraged**; production should use Compose secrets or a controlled secret management platform.

When dev and staging use different `-p` flags, the logical volume `db-data` is project-scoped by default. However, **if both use the same `HOST_PORT` on the Docker host**, they still collide on the host port. If both use the same credentials to an external DB, project names **do not isolate data inside that database** either.

## 10. Troubleshooting: What Bugs Does Misnaming Cause?

| Symptom | Possible cause | Inspection and fix |
| --- | --- | --- |
| `docker compose ps` does not show newly started container | Using different project name, directory, or Compose file | Check `docker compose ls`, `config`, `-p` |
| `up` recreates another environment's service | Two environments share project name and service name | Use distinct `-p`, inspect labels before fixing |
| Unexpected orphan containers warning | Two different configs share the same project | Read Compose project labels; do not rush `--remove-orphans` |
| `Container name is already in use` | Hardcoded `container_name` collides across projects | Remove `container_name` or name uniquely as required |
| `Bind for 0.0.0.0:8080 failed` | Two projects publish the same host port | Pick distinct host ports or use reverse proxy/ingress |
| Running `-p staging` reads dev data | Bind mount to same host path, explicit volume name, or shared external storage | Inspect `.Mounts`, volume names, DB source, config/env |
| Running with new project name "lost data" | New named volume created for new project name | Check old volume without deleting; reuse exact project or migrate |
| `down -v` wiped test data | `-v` actively deletes declared named volumes | Verify backups; never use as default cleanup |
| `-p` disagrees with `name:` | CLI `-p` outranks YAML | Run `docker compose config` to see final name |
| Shell in folder A and CI in folder B create different projects | Default name comes from directory basename | Specify project name explicitly in both places |
| `name` unexpectedly came from override file | Last `-f` file's `name:` overrode earlier one | Check `-f` order and `config` output |
| `COMPOSE_PROJECT_NAME` "sticks" across commands | Exported in session or job | Check env vars and `config`; unset/override deliberately |
| Cannot create project name `My App` | Contains invalid uppercase/spaces | Pick lowercase name with `-`/`_`, valid leading character |
| `external network not found` | Compose configured to reference missing external network | Manage network creation separately, verify exact name |
| `network/volume name` lacks project prefix | Explicit `name:` disables name scoping | Include environment in name or omit explicit name when unnecessary |
| `docker compose down` does not delete volume | Default keeps named volumes to protect data | Inspect volume; delete only per cleanup/retention workflow |

### 10.1. Non-Destructive Diagnostic Workflow

```mermaid
flowchart TD
    A["Compose affecting wrong environment?"] --> B["Run docker compose config<br/>check name and services"]
    B --> C["Check -p, COMPOSE_PROJECT_NAME,<br/>name:, and project directory"]
    C --> D["docker compose ls / ps<br/>and Docker labels"]
    D --> E{"Are resources mixed?"}
    E -->|"No"| F["Check app config,<br/>network DNS, host ports"]
    E -->|"Yes"| G["Identify explicit names,<br/>external, bind paths, ports"]
    G --> H["Plan project separation,<br/>backup/migrate if needed"]
    H --> I["Redeploy cleanly,<br/>do not rush deleting old data"]
```

When suspecting mixed data, **prioritize read-only investigation**: `docker compose config`, `docker ps`, `docker network inspect`, `docker volume inspect`, `docker inspect`. **Never** immediately run `down -v`, `rm`, or `prune`; those commands can turn a fixable configuration mistake into permanent data loss.

## 11. Naming Conventions for Teams and CI

A practical convention:

```text
<application>-<environment>[-<instance>]

Examples:
  catalog-dev
  catalog-staging
  catalog-prod
  catalog-pr42
  catalog-ci-1845
```

**Naming principles:**

1. Use only Compose-allowed characters; sanitize branch names and job IDs.
2. Never share a name across two environments with independent data or lifecycles.
3. Have a single authoritative source for the project name: `-p` in CI scripts, or intentionally managed env/top-level `name`.
4. Keep the name stable within the **same deployment**: changing the project name makes Compose treat it as a different project, not a safe in-place rename.
5. Include review/CI IDs when running concurrently, and clean up exact resources when the job ends.
6. Check host ports, bind mounts, external resources, and image tags **outside** project scope.
7. In production, document the project name, image digest, and deploy path in operational runbooks to prevent mis-targeted commands.

### 11.1. If You Want to Rename a Project That Has Data

Never simply change `-p old` to `-p new` expecting data/volumes to move automatically. Compose can create **new containers, networks, and named volumes** under the new name. The old volume still exists if undeleted, yet is not attached to the new project.

Proper workflow:

1. Inventory resources and data of the old project; take a tested backup/restore if important data exists.
2. Confirm the new project does not collide on host ports, bind paths, external volumes/networks, secrets, or configs.
3. Plan data migration/cutover or switch to properly managed external storage; ensure applications do not perform unauthorized concurrent writes.
4. Start the new project and test data state, networking, authentication, health, and ports.
5. Shift traffic per a plan with rollback.
6. Only afterward delete the old project/resources per retention and approval; **never use `down -v` as a project-rename step**.

## 12. Practice Exercises and Self-Check Questions

### 12.1. Hands-On Exercises

1. Create `compose.yaml` with `app` and `app-data` from section 5.
2. Run `docker compose -p compose-name-lab-dev config` and `-p compose-name-lab-staging config`; point out where the project name differs.
3. Start both projects. Inspect containers, networks, and volumes; verify `com.docker.compose.project` labels.
4. Write `environment=dev` and `environment=staging` to `/data/environment.txt` in each service. Explain why reading them back yields different results.
5. Run `down` then `up` for dev; confirm data persists even though a new container is created.
6. Add top-level `name: shop-from-file` to a **test copy of the Compose model** (without modifying other environments), and run `-p shop-from-cli config` to observe CLI priority. Test `config` only; no `up` needed.
7. In a lab shell, compare `COMPOSE_PROJECT_NAME=shop-from-env docker compose config` with `docker compose -p shop-from-cli config`.
8. Analyze why two projects can still collide if both use `ports: ["8080:80"]`, `container_name: fixed-api`, or `volumes.app-data.name: shared-data`.
9. Build a resource inventory table on a shared Docker host using `docker ps/network ls/volume ls --filter label=...` per project.
10. Draft a CI plan that creates a unique project per build and passes the exact same `-p` to `up`, `ps`, tests, and `down`.

### 12.2. Review Questions

1. How does a Compose project name differ in role from a service name like `api`?
2. If `-p`, `COMPOSE_PROJECT_NAME`, and `name:` are all set, which value takes priority?
3. When running two projects with the same service name `db` yet different project names, how do default network/volume names typically change?
4. Why does setting different project names **not prevent** two projects from trying to bind `0.0.0.0:8080`?
5. Why can `container_name` cause collisions between two projects and block scaling?
6. Two differently named projects both mount `./data:/data` from the same host folder: is their data independent?
7. How do `volumes.data.name: shared-data` and `volumes.data: {}` differ in Engine resource naming?
8. Does ordinary `docker compose down` delete named volumes? Which option can delete them?
9. Why can a project name change make an application appear to "lose data," even though the old volume was not deleted?
10. Why should concurrent CI jobs not use the default folder name `repo` for all jobs on the same Docker Engine?
11. Does `--profile test` automatically create a separate project from `--profile dev`?
12. When an orphan container warning appears, why shouldn't you rush to pass `--remove-orphans`?
13. Do two environments with different project names that share an external database automatically isolate their data?
14. Which fields must be inspected before cleaning up or renaming a project that holds data?

## 13. End-of-Lesson Checklist

| Question | How to verify |
| --- | --- |
| What is the final project name? | `docker compose config` |
| Where was the name chosen from? | Check `-p`, env, top-level `name:`, and project directory |
| Running commands against the right project? | Always pass the same `-p PROJECT` or use one consistent config mechanism |
| Which project label do containers carry? | `docker ps --filter label=com.docker.compose.project=...` |
| Are networks and volumes separated? | `docker network ls/inspect`, `docker volume ls/inspect` |
| Did any resource escape the project prefix? | Look for `container_name`, top-level resource `name:`, `external` |
| Are there host-level collisions? | Compare host published ports, bind paths, image tags, external resources |
| Is there data-loss risk? | Check `down -v`, `--remove-orphans`, volume ownership, and backups |
| Is the project stable after redeploy? | Test controlled `up` / `down`, keeping expected volumes and DNS |
| Are concurrent CI jobs independent? | Unique project name per job, cleanup using exact ID |

**Conclusion:** Use **explicit and consistent project names** so Compose manages containers, networks, and named volumes per environment. Yet to truly avoid mixing environments, also check **host ports, bind mounts, explicit resource names, external services/storage, and Docker Engine permissions**. Never treat `-p` as a security switch or automatic data migration tool.

## References

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): precedence of `-p`, `COMPOSE_PROJECT_NAME`, `name:`, and project directory; valid naming syntax.
- [Docker CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/): `-p` syntax, organizing commands by project.
- [Docker Compose — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): `name:` field, interpolation, and `version:` status.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default network, service DNS, and project-scoped network names.
- [Docker Compose — Volumes reference](https://docs.docker.com/reference/compose-file/volumes/): named volumes, labels, un-prefixed `name`, and `external`.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): network labels, `name`, and external networks.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): cleaned resources, `--volumes`, and `--remove-orphans`.
- [Docker Docs — Use environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_PROJECT_NAME` and behavior of Compose config variables.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): inspecting the final model and verifying before deploy.
