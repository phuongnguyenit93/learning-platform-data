# Auditing Legacy Configurations When Migrating from docker-compose to docker compose

An application operated for years may have a `docker-compose.yml` file, `docker-compose up -d` scripts, `version: "3.8"`, and CI commands relying on container names like `myproject_api_1`. When migrating to **Docker Compose V2** with the `docker compose` command, simply removing the hyphen in scripts is usually **not enough**: model parsing, resource identity, images, environment variables, and external tooling assumptions all need auditing.

The biggest worry is not a syntax deprecation warning. The greater risk is **starting a different project, creating a new named volume, changing a bind mount source, or accidentally deleting data** during a "Compose upgrade". In addition, `docker compose pull` does not automatically replace running containers, and `restart` does not apply new images or configurations. A safe migration procedure must therefore separate **changing the CLI/model format**, **changing image versions**, and **changing databases/schemas**.

This lesson belongs to the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**, focusing on declaring and operating multi-container applications with services, networks, volumes, environment variables, healthchecks, secrets, and reproducible integration testing. We will compare Compose V1/V2, build a migration risk checklist, inspect models with `config`, and practice a lab using **two config files** (legacy style and modern style) for the same **Nginx + Alpine smoke test + named volume** stack. The lab keeps a **fixed project name** to confirm data is never lost across the file switch.

> **Scope:** Compose V1 was the legacy standalone program, primarily written in Python, and is no longer maintained by Docker as the active Compose line. Compose V2 is the CLI plugin invoked via `docker compose`, following the **Compose Specification**. Specific features and flags depend on the installed plugin version; there is no guarantee every legacy file is 100% compatible merely because `docker compose config` exits 0. The lab **does not require installing V1** and performs no destructive production data operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify whether a workflow uses standalone V1 `docker-compose` or the V2 plugin `docker compose`.
2. Explain why the top-level `version:` field is now considered **obsolete** and no longer selects a separate Compose schema as understood in the V1 era.
3. Distinguish **project**, **service**, and **container** names; understand the impact of underscores (`_`) changing to hyphens (`-`) in Compose-generated container names.
4. Audit `docker-compose.yml`, `compose.yaml`, `docker-compose.override.yml`, `compose.override.yaml`, `-f` files, and relative paths without mixing up merge order.
5. Determine interpolated values beforehand from the shell, `.env`, `--env-file`, `env_file:`, `COMPOSE_PROJECT_NAME`, and `COMPOSE_PROFILES`.
6. Re-evaluate `depends_on`, `healthcheck`, `ports`, `volumes`, `networks`, `secrets`, `deploy`, `profiles`, `build`, and inherited fields that can cause drift.
7. Recognize that `config --quiet` checks the **static model**, whereas verifying live state requires `ps`, logs, mount inspection, and smoke/integration tests.
8. Retain the exact named volume, avoid creating a new data project unintentionally, and never use `down -v` as a migration step.
9. Execute a controlled upgrade workflow: inventory → snapshot/backup → normalize model → dry-run → test → apply → verify → rollback.
10. Create an acceptance checklist and runbook for CI, development, staging, or single-host deployments.

**Lab prerequisites:** Docker Engine/Docker Desktop with the Compose V2 plugin; permission to pull `docker.io/library/nginx:stable-alpine` and `docker.io/library/alpine:3.20`; a shell on Linux/macOS/WSL or PowerShell. No Dockerfile, database, or password is required. The lab exposes HTTP at `127.0.0.1:8096` and creates only a dummy-data named volume that can be deleted after verifying the exact project.

## 2. V1 and V2: Changing Commands, Not Just Filenames

### 2.1. Identify Which Binary Is Running

| Aspect | Compose V1 | Compose V2 |
| --- | --- | --- |
| Common invocation | `docker-compose up -d` | `docker compose up -d` |
| Distribution | Legacy standalone program | Docker CLI plugin |
| Support status | Legacy line, no longer maintained | Active Compose line developed by Docker |
| YAML model | Strongly shaped by `version: "2.x"/"3.x"` formats | Based on the modern Compose Specification |
| Auto-generated container names | Typically `project_service_1` | Typically `project-service-1` |
| Command extensibility | Depends on installed V1 version | Newer flags/features depend on V2 plugin version |
| Target | Docker Engine via Compose | Docker Engine via Docker CLI/plugin |

Actual check:

```bash
docker compose version
docker version
```

If both exist on the machine, check **version only** without creating containers:

```bash
docker-compose version
```

The `docker-compose` command may not exist; on some machines it may be a **wrapper/Compose Switch** forwarding to V2 rather than real V1. Thus **do not infer from the hyphen in the command that it is definitely V1**; check the version output and how it was installed.

### 2.2. Basic Command Mapping Table

| Operation | Common Legacy Form | V2 Form |
| --- | --- | --- |
| Validate config | `docker-compose config` | `docker compose config` |
| Start stack | `docker-compose up -d` | `docker compose up -d` |
| Pull images | `docker-compose pull` | `docker compose pull` |
| Build service | `docker-compose build api` | `docker compose build api` |
| List services/containers | `docker-compose ps` | `docker compose ps` |
| View logs | `docker-compose logs -f api` | `docker compose logs -f api` |
| Enter container | `docker-compose exec api sh` | `docker compose exec api sh` |
| Run one-off job | `docker-compose run --rm test` | `docker compose run --rm test` |
| Stop and clean up stack | `docker-compose down` | `docker compose down` |

**Important:** This table only maps common operations. There is no guarantee every **CLI flag**, output format, secondary exit code, environment variable, or default behavior is identical. Scripts parsing output with `grep`/regex or using uncommon flags must be tested against the target V2 version.

### 2.3. Changing the CLI Does Not Change the Docker Engine

Compose V2 connects to the Docker Engine selected by the active Docker context/host. Before running commands touching data:

```bash
docker context show
docker context ls
docker info
```

If the CLI suddenly points to a **remote daemon** or a different Docker Desktop context, you might see an "empty project" and think data was lost. In reality, the old named volume still resides on the other daemon. Do not rush to initialize a new database or run cleanup; verify the **daemon, project name, and actual mount source**.

## 3. Audit YAML Files Before Changing Anything

### 3.1. Legacy Filenames Are Still Accepted

Common filenames:

- `docker-compose.yml` or `docker-compose.yaml`: common names in legacy workflows.
- `compose.yaml` or `compose.yml`: preferred modern Compose naming.
- `docker-compose.override.yml` and `compose.override.yaml`: supplemental files for local environments in some workflows.
- `compose.dev.yaml`, `compose.prod.yaml`, `ci.yaml`: overlays selected via `-f` or environment variables.

V2 can still read the familiar legacy filenames. **You do not need to rename everything before testing behavior.** If a directory holds **both new and old filenames**, know which file Compose selects by search order or pass `-f` explicitly to avoid picking the wrong file.

Explicit command example:

```bash
docker compose \
  -f docker-compose.yml \
  -f compose.prod.yaml \
  config --quiet
```

Before running in production, verify both files **actually exist**, are merged in the intended order, and have suitable path/variable policies.

### 3.2. The `version` Field: Obsolete Yet Does Not Restructure Anything by Itself

A typical V1 file:

```yaml
version: "3.8"

services:
  api:
    image: example/api:1.0
```

A Compose Specification file can simply write:

```yaml
services:
  api:
    image: example/api:1.0
```

In modern Compose V2, top-level `version:` is **obsolete/informative** and may trigger a warning when parsed; it **no longer enforces "use schema 3.8"**. The usual cleanup is removing the field **after auditing the full model**, rather than rewriting every configuration just because `3.8` was present.

**Do not confuse**:

- `version: "3.8"` at the root of Compose YAML → legacy Compose file format marker.
- Image tag `postgres:16-alpine` → image/service version, **not** Compose version.
- `docker compose version` → CLI plugin version.
- Docker Engine API version → daemon communication surface.

Removing `version` **does not automatically fix** bad `depends_on`, leaked secrets, `deploy` settings that do not behave as expected, or mispointed source mounts.

### 3.3. Top-Level `name` Sets the Project Intentionally

Compose V2 supports top-level `name:`:

```yaml
name: inventory-app

services:
  api:
    image: example/api:1.0
```

This is helpful once the project name is officially defined. However, adding `name: inventory-app` to a configuration currently running under a different project name can create **a new set of containers/networks/volumes** when `-p` is not overriding it. Before adding it, check the existing project name in deploy scripts/CI/labels and decide whether to preserve it or migrate intentionally.

## 4. Project Name and Container Names: The Biggest Migration Risk

### 4.1. Project Name Resolution Rules

In V2, sources typically follow this priority order:

1. CLI option `-p PROJECT`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` in the Compose model (with multiple `-f`, the effective value from the final merged config per merge rules).
4. Project directory name, with details depending on how files/project directory are selected.
5. Current working directory name when no file is specified in the usual way.

**Keeping the project name stable** is the simplest way to avoid accidentally renaming Compose-managed resources:

```bash
docker compose -p inventory-prod -f compose.yaml ps -a
```

In parallel CI runs, each run should use **its own unique project name**. When migrating **a production stack with live data**, you must keep **the exact existing project name** unless a data migration plan exists.

### 4.2. How Resource Names Differ

Example project `inventory-prod`, service `api`:

```text
Typical Compose V1: inventory-prod_api_1
Typical Compose V2: inventory-prod-api-1
Service DNS on network: api
Default named volume: inventory-prod_dbdata
```

These are examples of **generated naming conventions**, not a guarantee every resource follows those exact strings. Docker labels, project names, top-level `volumes.*.name`, `external: true`, container renames, and tool versions can change actual names.

**Operational impacts:**

- Scripts calling `docker exec inventory-prod_api_1 ...` can break after migration.
- Monitors, log collectors, or allowlists matching names with underscores (`_`) may fail to find new containers.
- Networking rules using hostnames with `_` are unfriendly to DNS hostname conventions; V2 prefers hyphens (`-`).
- If the project name shifts unintentionally, project-scoped networks/volumes receive new names, making the database look "brand new".

**Prefer service DNS** (e.g., `http://api:8000` from a container on the same network), explicit `-p/-f` Compose CLI calls, or Docker labels to locate containers instead of hardcoding generated names.

### 4.3. Compatibility Flags Are Not a Long-Term Strategy

Some Compose V2 releases offer compatibility options like `--compatibility` or `COMPOSE_COMPATIBILITY` to emulate parts of legacy behavior, including naming in applicable cases. However:

- Scope and behavior depend on the plugin version.
- Not every V1/V2 difference is preserved.
- It does not fix changed project names, images, volume sources, or application logic.
- It prolongs technical debt if all scripts still rely on hardcoded container names.

The sustainable solution is **removing container-name assumptions from automation** and replacing them with service discovery, labels, or Compose commands. Use compatibility mode only as a temporary bridge **after verifying support** and with a sunset plan.

### 4.4. `container_name` Breaks Scaling

```yaml
services:
  api:
    image: example/api:1.0
    container_name: fixed-api
```

With a fixed `container_name`, Compose cannot scale the service to multiple replicas sharing one name. Never add `container_name` to every service just to "preserve V1 names"; that architectural change restricts scaling and risks name collisions across projects.

## 5. Volumes, Networks, and Persistent Data: Inventory Before Acting

In a real migration, what must be protected is **state**, not replaceable containers.

### 5.1. Distinguish Sources Managed by Compose

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./config/postgres.conf:/etc/postgresql/postgres.conf:ro

volumes:
  db-data:
```

- `db-data` is a **logical named volume source**; the physical resource name usually carries a project prefix.
- `./config/postgres.conf` is a **bind mount source** on the host/daemon, subject to relative path rules.
- The database data directory **is not** ephemeral scratch space that can be wiped and regenerated on an image bump.
- Standard `docker compose down` cleans up containers/networks while keeping named volumes; `down -v` can **delete named volumes**.

### 5.2. Changing Project Name Can Look Like "Data Loss"

Suppose an old project used:

```text
oldproject_db-data
```

After running V2 with a new project name, Compose may create:

```text
newproject_db-data
```

The new DB sees an empty data directory and initializes a fresh cluster. The old data **still sits inside the old volume**; the new container is simply mounting a different volume. **Never run `down -v`, `volume prune`, or ad hoc backup/restore** before locating the real volume.

To inspect project and volumes prior to migration:

```bash
docker compose -p oldproject -f docker-compose.yml ps -a
docker volume ls
docker network ls
```

With an actual container ID, inspect its mounts:

```bash
docker inspect <DB_CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

**Never guess** mount sources solely from YAML paths when live data exists; cross-check both config and running containers.

### 5.3. External Volumes and Explicit Names

```yaml
volumes:
  shared-db:
    external: true
    name: company-db-data
```

`external: true` tells Compose to reference an existing volume, **not create it** and not remove it via `down -v`. Conversely, switching from a project-scoped named volume to an external fixed-name volume changes **the mounted data source**. That requires data migration/backup/restore and permission checks, not just a YAML edit.

A single external volume name can also be shared by multiple projects and cause data corruption. External declarations **do not automatically guarantee** multi-host or multi-writer safety.

### 5.4. Internal Networks and Service Names

Compose still provides DNS service discovery on project networks. Clients should connect to `db:5432` or `api:8000` rather than container IPs or generated container names.

Audit:

- Default and custom `networks:`, plus `external: true` where shared.
- Duplicate `aliases:` across services or projects.
- Legacy `network_mode: host`, `links:`, `external_links:` creating host/network dependencies.
- Firewalls, published ports, and TLS termination points.
- Hardcoded IPs/hostnames in old scripts, healthchecks, Nginx upstreams, or monitoring.

Never change `container_name` or service DNS merely to match a `ps` output format.

## 6. Merging Multiple Files and Relative Paths

Many legacy projects launch stacks with:

```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

When migrating, preserve **the exact `-f` order**:

```bash
docker compose \
  -f docker-compose.yml \
  -f docker-compose.prod.yml \
  config --quiet
```

### 6.1. Not All YAML Types Merge by the Same Rule

| Compose Data Type | Typical Rule | Common Source of Drift |
| --- | --- | --- |
| Scalar values | Later file overrides earlier file | `image`, `restart`, `read_only` silently changed |
| Mappings | Key-by-key / recursive merge per schema | `environment`, `labels` retain old keys alongside new ones |
| Sequences | Usually appended, with exceptions | Two sets of `ports`/`dns`/mounts coexist |
| `command`, `entrypoint`, `healthcheck.test` | Specialized replacement semantics | Commands do not concatenate two fragments like ordinary lists |
| `ports` | Resource-identity matching rules | Old published ports may remain instead of being "replaced" |
| Service `volumes` | Mount target is a key merge identifier | Swapping source on the same target can point DB at different data |
| `!reset`, `!override` | Compose tags supported in corresponding versions | Do not use if target plugin version lacks support |

**Never guess merge outcomes from YAML indentation.** Inspect the **merged model** using `docker compose config`, paying close attention to `ports`/`volumes`/`command`/`healthcheck`.

### 6.2. Source Paths Resolve Relative to the Base Configuration

When using multiple `-f` flags normally, relative paths resolve against **the base/first Compose file** per Compose rules, not necessarily relative to the overlay file containing the mount line. Moving a file out of `deploy/` to root or reversing `-f` order can therefore change bind sources or build contexts.

Example:

```text
repo/
├── compose.yaml
├── deploy/
│   └── prod.yaml
└── source/
```

If `prod.yaml` declares `./source:/app`, do not assume it means `repo/deploy/source` when `compose.yaml` is the base file. Inspect normalized `config` output and test the mount. With modern `include`, path resolution rules can differ from classic `-f` merging; check documentation and minimum plugin version before changing inheritance mechanisms.

### 6.3. Renaming Files and Auto-Discovery Precedence

If you keep `docker-compose.yml` while adding `compose.yaml`:

- Running `docker compose up` without `-f` may pick a different file than old scripts did.
- An auto-discovered override file may not match the filename you expect.
- CI using `COMPOSE_FILE` or explicit `-f` flags may still read the old file.

**Risk mitigation:** during migration, pass `-f` **explicitly** in runbooks and CI, and delete/rename legacy files only after verifying every environment and updating automation.

## 7. Variable Interpolation: `.env` Is Not `env_file`

This is a frequent cause of "config passes yet services hit the wrong DB".

### 7.1. Variables for Compose Model Interpolation

```yaml
services:
  api:
    image: "example/api:${API_TAG:-1.0}"
    ports:
      - "${HOST_PORT:-8080}:8000"
```

Compose interpolates `API_TAG` and `HOST_PORT` when parsing the model from shell environment, `.env`, or `--env-file` according to CLI rules. Note that interpolated host ports can broaden network exposure depending on binding, so **never publish host ports carelessly**.

### 7.2. `env_file` Passes Variables Into Containers

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./config/api.env
```

`env_file:` supplies variables **to the service container**; its keys are not automatically used to interpolate the Compose model itself. Conversely, `.env` used for interpolation **does not automatically enter containers** unless referenced via `environment` or `env_file`.

| Mechanism | Primary Purpose | Pitfall |
| --- | --- | --- |
| Shell environment | High-precedence variable source in many interpolation scenarios | CI can unexpectedly override `.env` |
| `.env` in Compose workflow | Model/CLI interpolation and project settings | Not a secret manager |
| `docker compose --env-file FILE` | Explicitly chooses interpolation/CLI env file | Path/file resolution depends on cwd/project context |
| `services.api.environment` | Declares runtime container variables | Sensitive values may leak via `config`/`inspect` |
| `services.api.env_file` | Injects an env file into the container | Does not automatically replace `--env-file` |
| `COMPOSE_PROJECT_NAME` | Sets project identity for Compose calls | Can inadvertently rename volumes/networks |
| `COMPOSE_PROFILES` | Enables optional profile services | CI/tests may unintentionally start tools/DB migration jobs |

### 7.3. `$$` Escaping When the Shell Inside the Container Needs Interpolation

If embedding a shell script in Compose YAML:

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo "Container PID: $$"
        echo "VALUE=$$MY_RUNTIME_VAR"
```

This snippet **illustrates escaping only**. In Compose, `$$` passes a literal `$` to the container command instead of letting Compose interpolate it first. If a literal `$$` is needed after Compose processing, account for container shell expansion as well; always verify with `config` and a disposable job.

**Never dump `docker compose config` to public logs**: output may expose interpolated passwords/tokens. Use `config --quiet` for CI syntax checks and export full models only into restricted locations for comparisons.

## 8. Auditing Service Attribute Groups

### 8.1. Compatibility and Operational Impact Checklist

| Field / Mechanism | What to Audit When Moving to V2 |
| --- | --- |
| `services.*.image` | Did repository/tag/digest change? Was the image pulled and container recreated? |
| `services.*.build` | How do build context/path, Dockerfile, BuildKit, cache, and base images differ from V1? |
| `container_name` | Scaling restrictions, host collisions, hardcoded name dependencies |
| `hostname`/`domainname` | Does the app rely on specific hostnames instead of service DNS? |
| `command`/`entrypoint` | Shell vs. exec form, quoting, env interpolation, executable path |
| `environment`/`env_file` | Precedence, escaping, empty/undefined values, relative file paths |
| `ports`/`expose` | Host port collisions, bound host IPs, target ports, and service DNS |
| `volumes`/`tmpfs` | Named/anonymous/bind, source/target, RO/RW, external, ownership/permissions |
| `networks` | Default network, custom aliases, external resources, and service discovery |
| `depends_on` | **Startup order** vs. **application readiness**; inspect long syntax and healthchecks |
| `healthcheck` | Does the image include the probe tool? `CMD`/`CMD-SHELL`, timings, healthy/unhealthy |
| `restart` | Engine container restart policy; does not auto-restart merely because healthcheck turns unhealthy |
| `profiles` | Are optional services skipped or unintentionally started in another environment? |
| `secrets`/`configs` | File-backed mounts, permissions, ownership, lifecycle, and leak prevention |
| `deploy` | Some attributes depend on context; never assume Swarm = local Compose |
| `links`/`external_links`/`volumes_from` | Legacy compatibility and why still used; modernize to networks/volumes where appropriate |
| `privileged`/`cap_add`/`security_opt` | Did permissions expand post-migration? Never "quick fix" with `privileged` |
| `logging` | Do driver/rotation settings apply on the daemon? Did log stream names change? |
| `platform` | Multi-arch manifests, differing CI runner CPUs, pulling/building matching architectures |
| `develop`/`watch`/`include` | Use only after confirming V2 version support; unavailable in V1 |

### 8.2. `depends_on` Does Not Guarantee Readiness

Legacy:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: postgres:16-alpine
```

Short-form `depends_on` mainly sets dependency and startup order; it **does not guarantee** PostgreSQL is ready for business queries immediately. V2 supports long syntax with conditions such as:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**This is an illustrative snippet, not a complete runnable lab:** the API image and secret file must be provided. Long syntax helps when startup must wait for a healthy dependency, yet:

- `pg_isready` shows PostgreSQL accepts connections per the probe, not that tables/schemas are migrated.
- `depends_on` does not replace retry/reconnect logic if the DB fails **after the API has started**.
- Docker Engine does not automatically restart a container solely because its healthcheck becomes `unhealthy`.
- Legacy files under older schemas/V1 versions vary in long-syntax support; never change too many semantics at once without testing.

### 8.3. `deploy` Does Not Always Imply a Scheduler

An older file may declare:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 512M
```

The `deploy` attribute originates from service deployment contexts and **does not promise** identical behavior across local Compose, Swarm, and Kubernetes. Certain fields are supported in local Compose V2 depending on version/Engine. Verify:

- Actual replicas via `docker compose ps -a`.
- Enforced memory/CPU limits via `docker inspect` and `docker stats`.
- Whether host ports or fixed `container_name` prevent scaling.
- Whether resource limits apply per container or across the service.
- Whether the file targets `docker compose up` or `docker stack deploy`.

**Never migrate Swarm workloads directly to local Compose just by swapping command names.** `docker stack deploy` is a different mechanism and does not handle every Compose field identically; plan separately.

### 8.4. Profiles Can Make a Service Disappear or Run Unexpectedly

```yaml
services:
  api:
    image: example/api:1.0

  migrate:
    image: example/api:1.0
    profiles: ["tools"]
    command: ["sh", "-c", "echo migration-placeholder"]
```

A profiled service runs only when its profile is enabled or **when targeted explicitly** per Compose semantics. Legacy V1 CI may not have used profiles, while a V2 pipeline setting `COMPOSE_PROFILES=tools` inadvertently could run extra jobs.

**Never place migration jobs or privileged tools into default startup.** Audit all profiles, `-f` overlay order, and `up`/`run` commands in CI.

### 8.5. `build` and `pull` Differ

- `docker compose pull api` downloads the **declared image** when applicable, without rebuilding Dockerfiles.
- `docker compose build --pull api` attempts to fetch updated base images for the build, **without updating pinned digests** inside the Dockerfile.
- `docker compose up -d --build api` rebuilds as needed and applies the service, which does not imply the image passed security gates.
- `docker compose restart api` **does not apply new configs/images** just because YAML or a registry tag changed.
- When images/containers change, `up` can **recreate** containers. Plan for stateful services and in-flight requests.

When replacing V1 with V2, verify actual image IDs/digests and build configs rather than checking only "container running".

## 9. Safe Migration Workflow for a Stateful Stack

### 9.1. Before Changing Anything: Inventory All Constraints

1. **Identity:** Docker context, hostname/daemon, active project name, existing V1 and target V2 Compose versions.
2. **Model sources:** base file, overrides, `-f` order, `COMPOSE_FILE`, `--project-directory`, CLI flags.
3. **Runtime:** current services/containers, image IDs/digests, labels, published ports, networks, mount sources.
4. **State:** named/external volumes, bind paths, databases and file uploads, backup locations.
5. **Env/secrets:** shell variables, `.env`, `env_file`, secret files, and permissions.
6. **Dependencies:** healthchecks/startup, migrations, queue/cache/network aliases, external services.
7. **Automation:** CI, Makefiles, systemd, cron, deploy scripts, monitoring, log collectors, scripts parsing container names.
8. **Risk acceptance:** maintenance window, RTO/RPO, owners, restore capability, and rollback.

Illustrative read-only commands, **using the exact project/file**:

```bash
docker context show
docker compose version
docker compose -p <OLD_PROJECT> -f docker-compose.yml ps -a
docker compose -p <OLD_PROJECT> -f docker-compose.yml config --quiet
docker volume ls
docker network ls
```

`<OLD_PROJECT>` is a placeholder, not a literal shell argument. When inspecting a stack started by V1, `docker-compose ps` can be used only if V1 is actually still installed, without relying on reinstalling an unmaintained tool.

### 9.2. Backups and Maintenance Window

For databases:

- Ensure a **DB-tool-consistent backup**; PostgreSQL typically uses `pg_dump`/`pg_basebackup` as appropriate, never ad hoc copying of a live PGDATA directory.
- Have tested restoring elsewhere and know maximum acceptable data loss and recovery time.
- Have snapshots/backups for uploaded files and policies for secrets/configs.
- Never treat `docker volume ls` as proof of a backup.
- Avoid changing project/volume sources at the same time as a DB major version upgrade unless strictly necessary.

**Limit scope:** on the initial CLI migration, try to **keep image versions, database schema, volume sources, and service topology unchanged**, fixing only what is required for compatibility. Handling dependency/image upgrades in separate changes simplifies debugging and rollback.

### 9.3. Two Verification Loops: Model and Runtime

```mermaid
flowchart TD
  A["Inventory: daemon/project/volumes/images"] --> B["Backup + checkpoint + change review"]
  B --> C["Normalize files for V2"]
  C --> D["docker compose config --quiet"]
  D --> E["Compare model/ports/mounts/env/depends_on"]
  E --> F["Staging: up/recreate in safe project"]
  F --> G["Healthchecks + smoke/integration tests"]
  G --> H{"State and behavior correct?"}
  H -->|Yes| I["Controlled rollout + record evidence"]
  H -->|No| J["Block cutover / planned rollback"]
```

**`config` PASS** proves the model parses and normalizes under the installed Compose V2 plugin; it **does not prove** images exist, host mounts succeed, database schemas are compatible, or business tests pass.

## 10. Runnable Lab: Two Old/New YAML Files, Same Project and Named Volume

This lab is designed to **visibly confirm** what migration must preserve:

- `legacy.yml` simulates V1 habits with `version: "3.8"`.
- `compose.yaml` follows Compose V2, dropping `version` and adding top-level `name`.
- Both declare **identical services**, named volume `app-data`, and bind mount `site/index.html`.
- All startup commands pass `-p compose-migrate-lab` to keep the project name constant.
- After switching from `-f legacy.yml` to `-f compose.yaml`, the marker file inside the named volume **must remain intact**.
- No V1 installation needed: we use V2 to parse the legacy file first, verifying a safe model transition. This **does not replace** testing real runtime differences between V1 and V2 in production.

### 10.1. Directory Structure

```text
compose-migrate-lab/
├── legacy.yml
├── compose.yaml
└── site/
    └── index.html
```

Create `compose-migrate-lab/site` and stay inside `compose-migrate-lab` before running commands.

`site/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Compose migration lab</title>
</head>
<body>
  <h1>compose-migrate-lab</h1>
  <p>Static content for verifying the bind mount source.</p>
</body>
</html>
```

No secrets or API tokens are used. The `site` file is bind-mounted read-only into Nginx.

### 10.2. `legacy.yml` — Legacy-Style Model

```yaml
version: "3.8"

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"
    volumes:
      - app-data:/data
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    restart: unless-stopped

  check:
    image: docker.io/library/alpine:3.20
    depends_on:
      - web
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F compose-migrate-lab"

volumes:
  app-data:
```

**Note:** `version: "3.8"` is an example legacy YAML marker. Compose V2 may print an obsolete-attribute warning; that is a signal to remove it after verification, not a reason to delete the file or volume. `check` is a **one-off smoke test**, invoked only via `run --rm check` in the steps below rather than running continuously alongside `web`.

### 10.3. `compose.yaml` — Compose Specification Model

```yaml
name: compose-migrate-lab

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"
    volumes:
      - app-data:/data
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    restart: unless-stopped

  check:
    image: docker.io/library/alpine:3.20
    depends_on:
      - web
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F compose-migrate-lab"

volumes:
  app-data:
```

Both files intentionally keep **all service/volume attributes identical**. The deliberate difference is removing obsolete `version` and adding top-level `name`. Since all commands pass `-p compose-migrate-lab`, the effective project name does not change.

**Why not switch to healthcheck-dependent `depends_on` immediately?** That is a **behavior change**, so keep it in a separate PR after the baseline migration PASSES. Isolating changes tells you whether failures stem from the CLI or new readiness settings.

### 10.4. Preflight: Validate Both Models Without Starting Containers

Inside the lab directory:

```bash
docker compose version
docker context show

docker compose -p compose-migrate-lab -f legacy.yml config --quiet
docker compose -p compose-migrate-lab -f compose.yaml config --quiet

docker compose -p compose-migrate-lab -f legacy.yml config --services
docker compose -p compose-migrate-lab -f compose.yaml config --services
```

Expected matching service list:

```text
web
check
```

Print order may vary. `--quiet` prevents dumping models containing environments/secrets to logs; it checks only configuration validity. This is a **static** step and does not prove port 8096 is free or images can be pulled.

If the plugin is too old to recognize `name:`, or Docker Engine is stopped, record tool versions and fix the environment; **never delete fields arbitrarily and declare migration successful**.

### 10.5. Start the Stack from the Legacy File with Compose V2

```bash
docker compose -p compose-migrate-lab -f legacy.yml up -d --wait web
docker compose -p compose-migrate-lab -f legacy.yml ps
```

If `--wait` is unsupported by your V2 version, run `up -d web` and inspect `ps` and healthcheck state using supported commands. Once `web` is healthy:

```bash
docker compose -p compose-migrate-lab -f legacy.yml run --rm check
```

The smoke test output should contain:

```text
<h1>compose-migrate-lab</h1>
```

If Nginx is not ready, inspect `ps`/`logs web` and confirm `site/index.html` is a file rather than a directory. Never delete volumes to troubleshoot HTML issues.

### 10.6. Write a Marker Into the Project's Named Volume

Create a **dummy** state file inside `app-data`:

```bash
docker compose -p compose-migrate-lab -f legacy.yml \
  exec web sh -ec 'printf "migration-marker\n" > /data/marker.txt'

docker compose -p compose-migrate-lab -f legacy.yml \
  exec web cat /data/marker.txt
```

Expected:

```text
migration-marker
```

We avoid PostgreSQL files or secrets for this demo. The marker in the named volume verifies **data source preservation**; Nginx is not acting as a real application state store here.

Verify the created volume:

```bash
docker volume ls
```

With the given project name, the default volume is typically named `compose-migrate-lab_app-data`. Never hardcode this convention in production; for real data, check Docker-reported labels and mount sources.

### 10.7. Switch to `compose.yaml` While Keeping `-p`

Do not run `down -v` and do not create a new project. Switch only **the config file used**:

```bash
docker compose -p compose-migrate-lab -f compose.yaml up -d --wait web

docker compose -p compose-migrate-lab -f compose.yaml \
  exec web cat /data/marker.txt

docker compose -p compose-migrate-lab -f compose.yaml \
  run --rm check

docker compose -p compose-migrate-lab -f compose.yaml ps
```

**Expected outcomes:**

- `web` runs/healthy under Compose V2.
- `/data/marker.txt` still contains `migration-marker`.
- Smoke test still returns content from `site/index.html`.
- The volume source did not change simply from switching `-f legacy.yml` to `-f compose.yaml` when project name and volume declarations stayed intact.

Depending on Compose version and config-diff detection, the container may be kept or recreated. That is **not a failure** if state is valid and data survives. What matters is **no data loss, right services, right images, right networks, and passing smoke tests**.

### 10.8. Verify the Actual Mount of `web`

Get container ID:

```bash
docker compose -p compose-migrate-lab -f compose.yaml ps -q web
```

With the real ID:

```bash
docker inspect <WEB_CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

Expect one named volume at `/data` and one read-only bind mount at `/usr/share/nginx/html/index.html`. Compare against pre-migration mount info to verify **the volume is truly the exact same resource**.

`docker compose config` verifies declarations, whereas **Docker inspect provides runtime proof** of actual mounts. Never paste raw `docker inspect` output from applications containing passwords into unauthorized channels; share only reviewed fields.

### 10.9. Diagnosing If the Marker Vanishes

Do not run `down -v` immediately. Check in order:

1. Are you connected to the exact same Docker context/daemon?
2. Was `-p compose-migrate-lab` passed **in both commands**?
3. Does the service mount `app-data:/data` in both files?
4. Did top-level `volumes:` change `name`/`external`/driver?
5. Does the old volume still appear in `docker volume ls`?
6. Did any cleanup operation delete volumes earlier?
7. Did `exec` enter the wrong container/project?

If the project/volume mismatched, correct the reference **in a controlled way**; never write new production data into a newly created "empty" volume before finding the root cause.

### 10.10. Safe Lab Cleanup

Preserve the named volume for later verification:

```bash
docker compose -p compose-migrate-lab -f compose.yaml down
```

Only when certain this is a **disposable test project** and the marker file is no longer needed:

```bash
# WARNING: deletes named volumes belonging to the lab project.
docker compose -p compose-migrate-lab -f compose.yaml down -v
```

**Never bring `down -v` into a production V1 → V2 migration runbook.** For stacks with PostgreSQL, Redis, RabbitMQ, or uploads, deleting named volumes destroys business state.

## 11. What the Lab Does Not Prove

The lab provides a runnable baseline, but cannot replace full production migration testing:

- Reading `legacy.yml` with V2 **is not** running real V1, so it cannot reproduce every quirk of an old V1 binary.
- An Nginx test on a named volume does not verify database major upgrades, migrations, or file locking.
- `config --quiet` does not check real secret values, backups, external networks, or business healthchecks.
- Keeping the project name reduces source-drift risk, yet does not guarantee all external/bind volumes point identically if YAML changed.
- The lab does not exercise `docker stack deploy` or multi-host orchestrators.
- There is no live traffic, rolling updates, HA, or load balancing; single-host Compose remains a host-level single point of failure.
- Newer V2 flags like `--wait`, `watch`, or special merge tags may be absent on older plugin versions; determine your minimum version.

**Proper perspective:** the lab proves **no unintended project/volume is created when switching models under the same project name**, not that "V1 and V2 are always equivalent".

## 12. Migrating Scripts and CI/CD: Audit Every Compose Invocation

Search for legacy assumptions across Makefiles, scripts, systemd units, cron jobs, CI pipelines, and deployment docs **within authorized project scope**:

| Common Legacy Pattern | What to Fix / Check |
| --- | --- |
| `docker-compose up -d` | Switch to `docker compose up -d`; verify plugin is installed on runners |
| `docker-compose -f ...` | Preserve exact file order and project name |
| Hardcoded `project_api_1` | Use `docker compose ps -q api`, labels, or service DNS |
| Regex parsing `docker-compose ps` output | V2 output may differ; check exit codes and structured output where appropriate |
| `docker-compose exec -T db ...` | Verify stdin/TTY handling and binary-safe redirects in CI shells |
| `docker-compose config > env.log` | Can expose secrets; handle logs/artifacts safely |
| `docker-compose pull && restart` | Restart does not apply new images; use controlled up/recreate |
| `COMPOSE_PROJECT_NAME` in CI | Ensure unique project per job, or intentionally fixed for production |
| `COMPOSE_FILE` | Point to intended new/override files; do not alter order accidentally |
| `COMPOSE_HTTP_TIMEOUT` and legacy tool-specific vars | Verify whether V2 still honors them; do not assume all V1 vars apply |
| Custom shell alias `docker-compose` | Never depend on aliases absent in CI runners |
| Scripts sleeping via `sleep 10` | Replace with healthchecks/smoke tests and bounded retries |
| `down -v` or global prune cleanups | Remove from production or restrict strictly to disposable test projects |
| Image built from local source | Use V2 build/test and verify artifact digests rather than blind pulls |

### 12.1. Recording Version Details in CI

A pipeline should **log** the Docker/Compose versions it actually uses:

```bash
docker version
docker compose version
docker context show
docker compose config --quiet
```

Do not mix in an unmaintained standalone Python `docker-compose` binary while assuming CI uses the new version. On self-hosted runners, establish a **V2 plugin version pinning/mirroring/update process** aligned with organizational policy.

### 12.2. POSIX Shell Preflight Template for an Identified Project

This is a **skeleton**—substitute real paths and projects; never run verbatim in production without setting variables:

```bash
#!/bin/sh
set -eu

PROJECT="inventory-prod"
BASE="compose.yaml"
OVERLAY="compose.prod.yaml"

docker compose version
docker context show
docker compose -p "$PROJECT" \
  -f "$BASE" -f "$OVERLAY" config --quiet

# After preflight, review model and backup/maintenance gates.
# Apply only once approved:
# docker compose -p "$PROJECT" -f "$BASE" -f "$OVERLAY" up -d
```

`set -eu` halts on ordinary errors or unset variables, yet **does not replace** data/security gates. With shell pipelines or complex background tasks, ensure exit statuses propagate properly. Do not treat this preflight as a complete deployment automation script.

## 13. Rollout and Rollback Process on a Running Host

### 13.1. Before Rollout

- Lock a maintenance window or verified zero-disruption strategy.
- Record current Compose plugin version, Docker context, project, file list, and old image digests.
- Capture mount sources/volume names; back up and test-restore DB and critical files.
- Ensure updated Compose files and env/secrets have been reviewed.
- Run `config --quiet` and diff normalized models across high-risk fields.
- Test in staging with **authorized data**, never placing sensitive production backups in unprotected areas.
- Stage rollback files/CLI/images and verify schema migration compatibility.

### 13.2. During Deployment

Change as few things at once as possible:

1. Update CLI invocations in runbooks/scripts to `docker compose`.
2. Preserve the project name via `-p` or agreed mechanism.
3. Keep volume/external/bind sources unchanged.
4. Keep approved image digests/tags unchanged.
5. Apply `up -d` to targeted services and monitor which containers recreate.
6. Check logs/healthchecks and run smoke/integration tests.
7. Verify DB connections, data integrity, volume mounts, and external consumers.
8. Clean up orphans only after **verifying each container is truly no longer needed**.

Example deployment commands—**substitute exact project/files**:

```bash
docker compose -p inventory-prod -f compose.yaml \
  up -d

docker compose -p inventory-prod -f compose.yaml ps -a
docker compose -p inventory-prod -f compose.yaml logs --tail=100
```

If the app uses DB migrations, do not bundle a migration tool into default `up` without idempotency, ordering, and recovery design. **Never switch CLI and upgrade a major DB version simultaneously** unless covered by a separately tested change procedure.

### 13.3. Rollback Must Account for Data

A rollback may require:

- Reverting Compose/config files and image references to the approved prior version.
- Recreating containers from a compatible older image.
- Restoring the earlier project name/network/volume mappings.
- Adjusting scripts/monitoring tied to new container names.
- Handling schema/DB migrations separately; **downgrading a binary does not roll back a database**.
- Reviewing logs/smoke tests and accounting for any data modified since the backup point.

**Never use `down -v` as a rollback button.** It can wipe data without restoring the previous version.

## 14. Common Errors and Diagnostic Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `docker compose` unrecognized | V2 plugin not installed or wrong PATH/context | Install/register plugin for the platform; check `docker compose version` |
| `docker-compose` still runs yet prints V2 | Wrapper/Compose Switch or newer binary | Inspect version and binary path; do not guess from command syntax |
| `version is obsolete` warning | File contains top-level `version:` | Remove after auditing model; do not bulk-edit blindly |
| Container names changed `_` to `-` | Different V2 naming convention | Update scripts/monitoring; use service DNS/labels |
| Project "disappeared" after migration | Different project name or Docker context | Verify `-p`, context, volumes, and labels before creating anew |
| Database initialized empty | Mounted wrong named volume/project or external source | Inspect actual mount source; never delete old volume |
| Service missing despite being in model | Changed profiles/defaults | Check profiles, invoked command, and CI env |
| Docker port already allocated | Host port held by another service/project | Inspect published ports; avoid running simultaneously on same IP/port |
| `config --quiet` PASSES yet app fails | Wrong env/secret, image, network, or DB schema | Inspect logs, health, smoke/integration tests |
| `depends_on` set yet app fails DB connection | Startup order does not ensure readiness | Use healthchecks + retry logic in app |
| `restart` does not update image | Restart keeps old container | Pull/build then planned `up`/recreate |
| V2 CLI rejects legacy flag | Version/feature differences | Check `docker compose COMMAND --help` and update scripts |
| Bind source changed path | Changed base file/`-f` order/project-directory | Inspect normalized config and live mounts |
| Duplicate ports/mounts from overlays | Merge rules are not simple replacement | Inspect `config`, adjust overlays/plugin version |
| `deploy.replicas` or memory limit unexpected | Runtime/Engine/Compose version differences | Check container count and `docker inspect` |
| Container refuses to scale | Fixed `container_name` or host port | Remove fixed name; use proxy/port planning |
| Tests miss a service | Profile disabled or command targeted single service | Check `--profile`/`run`/`up` arguments |
| Nginx upstream DNS fails | Hardcoded V1 container name or stale IP | Use service DNS; check network |
| CI job wipes data | Cleanup ran `down -v` or wrong project | Halt rollout, confirm backup/restore, restrict cleanup |
| Monitoring misses services | Changed labels/container names/output formats | Use Docker labels, service identity, and verify collectors |

### 14.1. Order of Investigation When Old Data Appears Missing

1. Stop writes to the newly created "empty" database if doing so risks diverging data.
2. Confirm the Docker daemon/context and host are right.
3. Confirm the old project name from deploy commands/labels.
4. Compare `docker volume ls` against the named/external source the container actually mounts.
5. Check bind paths relative to the first `-f` file and project directory.
6. Check whether any `docker compose down -v` or prune script ran.
7. Verify backups and restore readiness, **without accidentally deleting the old volume**.
8. Only after locating the true source, restore connections/app via a verified procedure.

## 15. Self-Check Questions and Answers

**Q1.** Why can't switching `docker-compose` to `docker compose` be treated as a pure text refactor?

**A:** V1 and V2 differ in CLI plugin architecture, Compose Specification, project/container naming, merge/config normalization, and runtime behavior. Models, resources, and automation must be audited, not just string-replaced.

**Q2.** Does `version: "3.8"` in V2 still select a specific schema?

**A:** No. Top-level `version` is obsolete and may trigger a warning; V2 follows the Compose Specification.

**Q3.** Must `docker-compose.yml` be renamed to `compose.yaml` on day one?

**A:** No. V2 can still read legacy names; keep explicit `-f` flags during migration and rename after thorough testing.

**Q4.** V1 typically creates `project_api_1`; what does V2 typically create?

**A:** Typically `project-api-1`. Automation must not depend on generated names; use Compose commands, service DNS, or labels.

**Q5.** Why is a fixed `container_name` a poor solution for naming migration?

**A:** It risks name collisions across projects and prevents scaling a service to multiple replicas.

**Q6.** If the project name changes, what can happen to named volumes?

**A:** Compose may reference or create a new volume with a different project prefix; the DB looks empty even though the old volume still exists.

**Q7.** Does `docker compose down` delete named volumes by default?

**A:** Usually no. `down -v` can delete project-scoped named volumes; never use it during production migration.

**Q8.** Does `docker compose config --quiet` PASS prove PostgreSQL restored old data?

**A:** No. It validates only the static model; inspect mounts/runtime and run query/restore verification.

**Q9.** Do `.env` and service `env_file:` serve the exact same purpose?

**A:** No. `.env` mainly serves CLI/model interpolation; `env_file:` injects runtime variables into a service's container.

**Q10.** When using `-f base.yml -f prod.yml`, does order matter?

**A:** Yes. Later files override or merge with earlier ones per field rules, and relative paths follow the base file semantics.

**Q11.** Why can moving an overlay change bind mount targets?

**A:** In standard multi-file merges, relative paths resolve against the base Compose file/project directory; moving files or reordering `-f` can alter resolved paths.

**Q12.** Does `depends_on: [db]` ensure the app can query the DB immediately?

**A:** No. It controls startup dependency ordering, not business readiness.

**Q13.** Does an `unhealthy` `healthcheck` make Docker automatically restart the container?

**A:** Not solely because it is unhealthy; restart policies generally react to process/container exit. Implement monitoring and proper recovery mechanisms.

**Q14.** `docker compose pull web` fetched a new image; is `restart web` enough?

**A:** No. Restart does not change the container's image; run a planned `up`/recreate after approving the new build.

**Q15.** Does `docker compose build --pull api` rewrite `FROM ...@sha256:<old>`?

**A:** No. Pinned digests must be updated intentionally, rebuilt, and tested.

**Q16.** Does `--compatibility` guarantee V2 matches every V1 behavior?

**A:** No. It emulates only parts of legacy behavior where supported; test projects, resources, and automation directly.

**Q17.** Does `deploy:` work identically across local Compose and Swarm?

**A:** Not automatically. Certain fields apply depending on runtime/version; verify actual replicas and resource limits.

**Q18.** Why isn't `docker-compose version` alone enough to conclude you are running V1?

**A:** It could be a wrapper/Compose Switch or another binary; inspect the version output and installation details.

**Q19.** Why should CLI migration be separated from a PostgreSQL major version upgrade?

**A:** Each change has distinct failure modes and rollback steps; separating them lowers risk and clarifies root causes.

**Q20.** When assessing migration success, what key evidence matters beyond `config PASS`?

**A:** Right project/daemon, right volumes/mount sources, image and runtime state, healthchecks, smoke/integration tests, intact persistent data, and a tested rollback path.

## 16. Pre-Approval Checklist for a Compose V1 → V2 Migration PR

### CLI and Resources

- [ ] Target Docker Engine and Compose V2 plugin versions identified.
- [ ] No lingering calls to unmaintained V1 binaries in CI/runners.
- [ ] Scripts, aliases, Makefiles/systemd units, and docs audited.
- [ ] Existing project name verified; never inadvertently altered by filename/cwd changes.
- [ ] Target Docker context/daemon confirmed with proper operational permissions.
- [ ] Container-name dependencies replaced with service DNS/labels/Compose commands.
- [ ] No fixed `container_name` added to scalable services.
- [ ] Volumes/networks/bind sources cross-checked against live runtime.
- [ ] No `down -v` or global prune used as "migration cleanup".

### YAML Configuration

- [ ] Compose filenames, override files, `-f` order, and base path clear.
- [ ] Legacy `version:` removed where appropriate after review, without dropping fields.
- [ ] Top-level `name:`, if present, matches the intended project name.
- [ ] `config --quiet` checked with exact env/flags/profiles.
- [ ] Merged model reviewed for `ports`, `volumes`, `command`, `healthcheck`.
- [ ] `.env`/`--env-file`/`env_file`/`environment` clearly separated.
- [ ] No secrets printed into CI logs or public artifacts via `config`.
- [ ] `depends_on`/`healthcheck` verified with accurate semantics.
- [ ] `deploy`/resource constraints/replicas verified at runtime.
- [ ] `profiles`/optional tools not accidentally enabled in production.
- [ ] Build contexts, image sources/digests, and platforms verified.
- [ ] Newer fields like `include`/`develop`/`!override` used only with version-pinned plugins.

### Upgrades, Data, and Recovery

- [ ] Data services backed up using consistent tools with tested restores.
- [ ] Image/DB/schema upgrades separated from CLI migration whenever possible.
- [ ] Staging tested with matching project/resource mappings simulating production.
- [ ] Maintenance/rollout plan accounts for load and downtime window.
- [ ] Recreated containers, host ports, and external dependencies anticipated.
- [ ] Smoke/integration tests cover frontend/API/DB/queue as needed.
- [ ] Proof that named volumes and file uploads still point to original data sources.
- [ ] Monitoring/log collector scripts do not rely on V1 names or old output formats.
- [ ] Separate rollback plans exist for model/image and DB migrations.
- [ ] Approver, change log, and rollout abort triggers assigned.

## 17. Summary

- **Compose V2 uses `docker compose`** and the Compose Specification model; standalone V1 `docker-compose` is legacy and unmaintained.
- **Top-level `version:` is obsolete** in V2. Remove it to clear warnings after reviewing, but never treat that as the whole migration.
- **Project name is a critical identifier.** Changing project name makes Compose target different volumes/networks; preserve it via `-p` when migrating stateful stacks.
- **Auto-generated container names can shift from `_` to `-`.** Replace hardcoded names in scripts with service DNS, labels, or Compose CLI; avoid defaulting to `container_name`.
- **Paths and `-f` merge order matter.** Model merging is not simply "later file replaces the whole previous file".
- **`.env` and `env_file` have distinct roles**, just as image pull, build, restart, and up/recreate perform distinct operations.
- **Healthchecks are not failover**, `depends_on` does not handle runtime dependency crashes, and `deploy` does not behave identically across all orchestrators.
- **`config --quiet` verifies only the static model.** Inspect live container mounts, projects/volumes, images, health, logs, and smoke/integration tests.
- **Never run `down -v`, global `prune`, or arbitrary external volume swaps** when upgrading Compose for stacks holding PostgreSQL, Redis, RabbitMQ, or uploads.
- **Safe migration is incremental, evidence-driven, and reversible.** Keep image/data topology constant first, and perform database/application upgrades in separately tested changes.

### Official Reference Documentation

- [Docker Docs — Migrate from Docker Compose V1 to V2](https://docs.docker.com/compose/releases/migrate/)
- [Docker Docs — Compose Specification](https://docs.docker.com/reference/compose-file/)
- [Docker Docs — Compose file: Version and name](https://docs.docker.com/reference/compose-file/version-and-name/)
- [Docker Docs — Control project names](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose production](https://docs.docker.com/compose/how-tos/production/)

The most important question when migrating from `docker-compose` to `docker compose` is not **"Does the new CLI run?"** but **"Is the new CLI controlling the exact right Docker Engine, right project, right services, right images, and especially the exact existing data sources?"**. Only when answered with preflight checks, model audits, mount inspections, and smoke/restore tests can a Compose upgrade be considered controlled maintenance.
