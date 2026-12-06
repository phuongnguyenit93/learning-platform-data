# Cleaning Up Orphan Containers, Images, Networks, and Volumes Within Verified Scope

## Lesson Objectives

After this lesson, you will be able to:

- Explain what an **orphan container** is in Docker Compose and how it differs from a **stopped container**, **dangling image**, **unused network**, or **unreferenced volume**.
- Identify the exact **Docker context/daemon**, **Compose project name**, `-f` files, profiles, service names, and labels before selecting resources to clean up.
- Distinguish **project-scoped** cleanup via `docker compose up/down --remove-orphans` from **daemon-wide** `docker ... prune` commands.
- Use `docker compose ps -a`, `docker ps -a`, `docker compose ls`, `docker image ls`, `docker network ls/inspect`, `docker volume ls/inspect`, and `docker system df -v` to build an inventory.
- Assess **who owns, references, and shares** containers, images, networks, volumes, and build caches—never inferring "safe to delete" solely from names or `Exited` status.
- Understand the impact of `docker compose down`, `down --remove-orphans`, `down -v`, `down --rmi`, `docker compose rm`, and prune variants; distinguish **reproducible operations** from **irreversible data deletion without backups**.
- Build a risk-tiered cleanup workflow with **before/after records**, approvers, backup/restore tests, maintenance windows, dry-run where supported by CLI, and appropriate rollback.
- Complete a lab without real data: create an orphan container by **changing the Compose model**, detect it via project labels, run `up --remove-orphans` on the exact project, and prove the named volume preserves data unless explicitly deleted.
- Author periodic maintenance checklists for dev/test/CI and single-host deployments, avoiding anti-patterns such as `docker system prune -a --volumes` on shared hosts or unrelated `chmod/chown`.
- Separate **disk pressure**, **lifecycle drift**, **project name changes**, and **resources intended for reuse**, choosing whether to clean or retain with evidence.

This lesson belongs to the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module teaches using Docker Compose to declare and operate multi-container stacks with services, networks, volumes, environment variables, and healthchecks; building reproducible dev/integration-testing environments; and managing dependencies, secrets, persistent data, and runtime incidents.

**Core message:** a "successful" cleanup command does not prove the result is **safe**. The goal is deleting the right resources **after verifying owners, dependencies, persistence, backups, and scope**, rather than freeing as many gigabytes as possible in one shot.

## 1. Classifying Objects to Clean Up

In Docker, a Compose project creates multiple resource types. They do not share the same lifecycle or deletion risk.

| Type | Identifying Sign | When to Consider Cleanup? | What to Verify |
| --- | --- | --- | --- |
| **Orphan container** | Container carries current project label, yet its service is absent from **current Compose model**. | After intentionally renaming/removing a service or changing config when that container is no longer used. | Effective `-f`/profiles, project labels, data in writable layer/anonymous mounts, owner. |
| **Stopped service container** | Container is `Exited` or `Created`, still belongs to a service in the model. | Service no longer needs that container, logs/state are saved, and it is reproducible. | Container might hold incident evidence; stopped ≠ orphan. |
| **Dangling image** | Untagged image, typically appearing under `dangling=true`. | Image is unreferenced by any container and outside rollback strategy. | Shared image layers/cache, digests, rollback window. |
| **Unused image** | Image referenced by no current container per CLI rules, including tagged images. | Retention policy allows and pulling/rebuilding remains possible. | `image prune -a` is broader than dangling-only; registries aren't always reachable. |
| **Unused network** | Docker network with no connected containers per prune rules. | Network no longer belongs to active stacks/projects and isn't external/shared. | Multi-owner networks, static IPs/aliases, external networks. |
| **Unreferenced volume** | Volume referenced by no container per tool rules. | Only after confirming data is non-critical or backup/restore is verified. | Stopped container refs, anonymous vs. named, external/driver, backup retention. |
| **Build cache** | Intermediate layers/BuildKit cache records. | When disk pressure/retention allows and slower rebuilds are acceptable. | Cache differs from images, volumes, and app data. |
| **Writable layer/logs** | Files written to container writable layer, stdout/stderr logs. | After collecting needed evidence, remove targeted containers or enforce log rotation. | Databases/uploads might be writing to the wrong path outside named volumes. |

**Do not conflate:**

- "Orphan" is a **relationship between a project container and the current Compose model**.
- "Unused" depends on **point-in-time tool reference checks**, not proof a business owner authorized deletion.
- "Dangling" is an **image** property, not a container or volume type.
- "Anonymous" describes **how a volume was named/created**, not whether its contents are junk.
- "External" in Compose means managed elsewhere—**not** automatically safe to prune on the Docker daemon.

### 1.1. Common Resource Layout

```text
Docker Engine / daemon
├── project: shop
│   ├── service web -> container shop-web-1
│   ├── service db  -> container shop-db-1
│   ├── network shop_default
│   └── volume shop_db_data (PostgreSQL database)
├── project: ci-492
│   ├── service test -> container ci-492-test-1
│   ├── network ci-492_default
│   └── volume ci-492_cache_data
├── standalone container (not Compose)
├── shared external network
├── images/layers potentially shared across projects
└── BuildKit cache / logs / metadata
```

Checking names like `shop_...` or `ci-...` **is not sufficient evidence**. Docker Compose V2 can generate hyphenated names (`-`), compatibility flags can vary them, and admins can set custom names. Always inspect **labels, mounts, and ownership**.

### 1.2. Operations Do Not Carry Equal Destructive Risk

From lowest to highest risk (suggested ordering; evaluate each environment):

1. **Observe**: `ps`, `logs`, `inspect`, `system df`, `config`.
2. **Stop an approved container**: may cause downtime, typically preserves volumes/data.
3. **Remove targeted stopped/obsolete container**: loses writable layer and possibly local logs; named volumes usually remain.
4. **Remove verified unused network**: can block reconnects/deploys if external consumers depend on it.
5. **Clean reviewed unused/dangling images or build cache**: can slow rollbacks or force re-pulls.
6. **Delete named/anonymous volumes**: can destroy **irrecoverable data** without backups.
7. **Daemon-wide prune with volumes**: broad blast radius; unsuitable as a routine "periodic cleanup" on shared hosts.

In production, removing or recreating running containers is also high-risk without graceful shutdown, backups, and a maintenance window.

## 2. What Is an Orphan Container in Docker Compose?

### 2.1. Definition by Effective Compose Model

Compose attaches project/service labels to containers it manages, typically:

```text
com.docker.compose.project=<project-name>
com.docker.compose.service=<service-name>
```

Suppose `compose.yaml` initially defines:

```yaml
name: cleanup-training

services:
  api:
    image: nginx:stable-alpine

  old_worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

Later, the deployment switches to:

```yaml
name: cleanup-training

services:
  api:
    image: nginx:stable-alpine
```

The `old_worker` container created under project `cleanup-training` **may still exist** on the daemon. With an effective model containing only `api`, Compose treats the container from `old_worker` as belonging to the project while its service is no longer defined—an **orphan**.

Never assume it is "junk":

- It may still be finishing a background job.
- Its writable layer may contain logs or files needing recovery.
- It may belong to a **profile or override that isn't currently enabled**.
- It may come from a release currently being rolled back.
- Operators may be running multiple code branches with **the same project name**, creating relative orphan appearances.

Thus `--remove-orphans` is a **model-targeted cleanup**, yet you must still inspect what it will delete and why.

### 2.2. Orphan Differs from Stopped Service

If `api` exists in the Compose model while its container is `Exited`, it is a **stopped container of an active service**, not an orphan merely because it stopped. Conversely, `old_worker` can still be `Up` and running yet count as an orphan because its service left the model.

Inspect:

```bash
docker compose ps -a
docker compose config --services
```

`ps -a` lists stopped containers and orphans per CLI version/flags; cross-checking **service labels against the service list** gives a firmer conclusion.

### 2.3. Orphan Does Not Automatically Mean "Unused"

In a multi-file setup:

```bash
docker compose -f compose.yaml -f compose.worker.yaml up -d
```

Later someone runs only:

```bash
docker compose -f compose.yaml up -d --remove-orphans
```

If `compose.worker.yaml` defines the worker running in the same project, it **can be treated as an orphan under the single-file model**. That is why `--remove-orphans` must not be appended blindly to every `up` when CI/developers share a project name without synchronized file sets.

**Rule:** project identity + **the complete `-f` file set** + active profiles must match the running application release.

### 2.4. Project Name Is a Critical Boundary

Compose determines project name in several ways:

- `docker compose -p project-name`.
- `COMPOSE_PROJECT_NAME` variable.
- Top-level `name:` in the Compose model.
- Default based on project directory/path when unset.

Precedence per Docker Docs: `-p` highest, then `COMPOSE_PROJECT_NAME`, top-level `name`, then default project directory behavior.

If `-p prod` and `-p staging` share a daemon, they normally isolate containers/networks/named volumes. If you switch `-p` while investigating, you may look at a different project and think containers disappeared.

A dangerous mistake is copying:

```text
docker compose -p prod down --remove-orphans
```

from a doc onto a production Docker context while intending to clean a lab. Even though Compose scopes by project labels, **targeting the wrong project causes real downtime**.

### 2.5. Profiles and One-Off Containers

Services inside a `profile` are absent from the current command's effective model unless that profile is enabled. Orphan behavior and one-off containers from `docker compose run` also vary by Compose version/labels and model selection. Never assume "profile off means safe to delete" or "`run --rm` left no data": a one-off container can mount critical named/anonymous volumes.

When investigating, record `--profile`, `COMPOSE_PROFILES`, selected services, and actual labels/container metadata.

## 3. Verify Scope Before Deleting Anything

### 3.1. Four Mandatory Questions

Before every delete command:

1. **Right daemon?** Does `docker context show` point to a laptop, Docker Desktop VM, staging, or production?
2. **Right project?** What is the effective project name—`-p`, `COMPOSE_PROJECT_NAME`, or top-level `name`?
3. **Right Compose model?** Same `-f`, `--env-file`, `profiles`, and release commit as deployment?
4. **Who owns and uses the data?** Do other containers, services, external volumes/networks, CI jobs, or rollback plans still reference it?

### 3.2. Read-Only Inventory

From the project directory, with exact deploy flags (e.g., match `-p` to avoid confusion):

```bash
docker context show
docker compose version
docker compose ls
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

`docker compose config` can print interpolated environment variables or secret paths. **Never paste raw output into public CI logs** if passwords/tokens/PII exist.

To inspect the daemon globally:

```bash
docker ps -a
docker image ls -a
docker network ls
docker volume ls
docker system df -v
```

These last commands span **the entire daemon**, including other projects. They are an inventory, **not** a deletion list.

### 3.3. Filter Containers by Project Label

Assuming the project is verified as `cleanup-training`:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Label "com.docker.compose.service"}}'
```

Output formatting depends on Docker CLI version; if nested label templates fail or aren't supported, run the simpler command:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training"
```

and inspect labels per verified container ID with `docker inspect`.

**Never** delete via regex like `docker rm $(docker ps -aq --filter name=cleanup)`: name matching can over-match similarly named projects and shifts over time. Docker Compose labels are a much stronger anchor for Compose-managed containers.

### 3.4. Filter Networks/Volumes by Label, with Caveats

```bash
docker network ls \
  --filter "label=com.docker.compose.project=cleanup-training"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

Networks/volumes **created** by Compose typically carry project labels, yet:

- External networks/volumes may **lack Compose project labels**.
- Manually managed resources can carry arbitrary labels.
- Remote/driver-backed volumes can follow different semantics than local Docker storage.
- A label says "created by/related to project", **not** "nobody is using it anymore".

Check container references on a volume:

```bash
docker ps -a --filter "volume=<ACTUAL_VOLUME_NAME>"
```

This is a template: replace `<ACTUAL_VOLUME_NAME>` with the real name from `docker compose volumes` or `docker volume ls` without typing literal `< >`. Even if Docker shows zero referencing containers, the volume may be intentionally retained for backup/data restoration.

### 3.5. Images Rarely Have a Simple "Project Owner"

Images like `nginx:stable-alpine`, `postgres:16-alpine`, or locally built images **can be shared across many projects**. `docker image ls` is not a reliable "images owned by project X" inventory based on tags or names alone. Never filter by project name to wipe images.

Check:

- Whether any **running or stopped** container references the image.
- Whether the image tag/digest falls under rollback retention.
- Whether registry images can still be re-pulled (consider license/network outage risks).
- Whether layers are shared and what `docker system df -v` reports for unique vs. shared bytes.

### 3.6. Never Equate "Mounted by No Container" with "Safe to Delete"

A named volume may be **unattached** after `docker compose down` yet hold an entire PostgreSQL/Redis database. `docker volume ls` lists it, and `docker volume prune` may treat it as unused per command criteria, while the business owner expects it ready for startup tomorrow.

**Conclusion:** prune commands see runtime references only—not backup obligations, retention policies, recovery windows, or legal data holds. For volumes, **ownership/approval and backups override "dangling/unused" status**.

## 4. Compose Project Cleanup Commands and Blast Radius

### 4.1. `docker compose up --remove-orphans`

The command:

```bash
docker compose up -d --remove-orphans
```

does two things in one step:

1. Reconciles/creates/runs services per the **effective Compose model** of the current invocation.
2. Removes **orphan containers** recognized under the **current project** that are absent from that model.

It does **not** wipe all images, all stopped containers, or unused named volumes. Still, it can **stop and delete a running orphan**, dropping in-flight work and wiping that container's writable layer and local logs.

Run only after confirming:

- Exact Docker context/server and Compose project name.
- Exact full `-f` file set and release profiles.
- The "dropped" services are genuinely retired.
- Old containers hold no unmounted files, incident logs, or un-drained jobs.
- Backups and an appropriate maintenance window if affecting production.

### 4.2. `docker compose down`

The command:

```bash
docker compose down
```

by default stops and removes containers of services defined in the project model, along with Compose-created removable networks. Named volumes and external volumes **are not deleted by default**. Anonymous volumes are preserved by default yet lack stable names for automatic reattachment on future `up` runs.

Distinguish:

- `docker compose stop`: stops containers while leaving them intact.
- `docker compose down`: stops and removes project service containers/networks, causing downtime; keeps named volumes by default.
- `docker compose down --remove-orphans`: also removes recognized orphan containers beyond current model services.
- `docker compose down -v`: additionally deletes Compose-scoped volumes; see Section 4.4 risks.

**Never treat `down` as a harmless diagnostic step.** On production hosts, it takes down the application. To clean a single orphan, investigate and use a narrower maintenance-window step.

### 4.3. `down --remove-orphans` vs. `up --remove-orphans`

| Command | Services in Current Model | Project Orphans | Networks | Volumes |
| --- | --- | --- | --- | --- |
| `up -d --remove-orphans` | Created/started/reconciled. | Removes Compose-detected orphans. | Keeps/creates needed networks. | Attaches model volumes; does not intentionally delete named data volumes. |
| `down --remove-orphans` | Stops and removes current containers. | Removes orphans. | Removes project-created networks where applicable. | Preserves named volumes by default. |
| `down` | Stops and removes current containers. | Does not target all orphans without flag. | Removes project networks in `down` scope. | Preserves named volumes by default. |

**Profile/override hazard:** If `worker` lives only in `compose.worker.yaml`, running `down --remove-orphans` with only `compose.yaml` treats `worker` as an orphan **and deletes its container**. Being absent from the current file is not proof a service is retired.

### 4.4. `down -v` Can Wipe Data

```bash
# WARNING: never run on real stateful projects without an explicit plan.
docker compose down -v
```

Per the Docker Compose CLI reference, `-v`/`--volumes` removes:

- **Named volumes declared under top-level `volumes:`** of the applied model, when Compose-scoped and not protected by `external: true`.
- **Anonymous volumes** attached to containers handled by `down`.

Key facts:

- **External volumes are not managed by Compose**, so `down -v` skips them under external semantics; this **does not** protect them from standalone Docker volume prune commands.
- A volume still in use by another container may fail deletion rather than deleting.
- Deleting named volume `db_data` wipes the database even though images and Compose YAML remain.
- `down -v` is not a "guaranteed clean sweep of all storage" if external volumes or bind mounts exist.
- On multi-project hosts, the command never asks whether you need to restore data tomorrow.

Select `-v` only for **verified disposable data**, with owner approval, exact Docker context/project, and zero recovery need.

### 4.5. `down --rmi` and Images

Compose supports:

```bash
# Syntax example only; DO NOT run in projects with rollback requirements.
docker compose down --rmi local
docker compose down --rmi all
```

- `--rmi local` removes service images **lacking a custom tag** per CLI rules.
- `--rmi all` targets images used by services in the project/model within command scope.
- An image still referenced by another container may fail removal with a conflict.
- Images can be shared across projects or kept for rollback/offline startup, so avoid `--rmi all` as a production default.

Unlike volume deletion, deleted images can normally **be re-pulled or rebuilt**, yet still risk losing unique artifacts, costing time, hitting registry outages, picking up mutated tags, or discovering images vanished from registries.

### 4.6. `docker compose rm`

`docker compose rm` deletes **stopped** containers of Compose services in scope; you can select specific services and pass flags like `--stop` (stop running ones) and `-v` (remove scoped anonymous volumes).

Illustrative example after confirming a container is no longer needed:

```bash
docker compose ps -a
docker compose rm --force old_job
```

`old_job` must still be **a service defined in the model** for Compose to match it by service name. If the service was already deleted from the model and exists only as an orphan, `docker compose rm old_job` may fail to match it; inspect containers/labels and use the appropriate orphan workflow. Avoid adding `--stop`/`-v` casually, as they broaden impact.

### 4.7. `COMPOSE_IGNORE_ORPHANS` Is Not a Cleanup Solution

Compose offers `COMPOSE_IGNORE_ORPHANS` to suppress orphan detection/warnings in certain versions/contexts. It is **not** a mechanism verifying orphans are safe to delete or fixing project identity. It can hide drift. When orphans appear, investigate the model, override files, and release lifecycle instead of silencing warnings permanently.

## 5. Docker Prune Families: From Scoped Cleanup to Daemon-Wide Sweeps

**Key difference:** most `docker ... prune` commands act across **the entire selected Docker Engine**, unaware of Compose project names—even when run inside a folder containing `compose.yaml`.

### 5.1. Comparing Major Prune Commands

| Command | Default Scope | Risks / Caveats |
| --- | --- | --- |
| `docker container prune` | All eligible **stopped containers** on the daemon. | Loses container writable layers and local metadata/logs, including containers kept for forensics. |
| `docker image prune` | Eligible dangling images. | Loses rollback/build-cache layers; not limited to current project. |
| `docker image prune -a` | All images unreferenced by containers per CLI semantics. | Can delete tagged release images of other projects; re-pull/rebuild may fail. |
| `docker network prune` | Docker networks unused by containers, excluding default networks. | Can remove custom networks temporarily unattached yet planned for reuse. |
| `docker volume prune` | On modern CLIs, typically defaults to **unused anonymous volumes**. | Can still hold recoverable data; varies by version—check `--help`. |
| `docker volume prune --all` | Extends to eligible **unused named volumes**. | Very high data risk; can wipe DB volumes intentionally kept after `down`. |
| `docker builder prune` | Build cache outside builder retention rules. | Slower future builds; may re-download many dependencies. |
| `docker system prune` | Combines cleanup of stopped containers, unused networks, dangling images, and build cache. | Daemon-wide scope; never project-only. |
| `docker system prune -a` | Expands image cleanup to all unreferenced images. | Can destroy rollback images and disrupt other projects. |
| `docker system prune --volumes` | Adds volume cleanup per version semantics (usually anonymous volumes). | Can destroy unattached data; verify exact CLI help/docs. |
| `docker system prune -a --volumes` | Combines multiple daemon-wide deletions. | **Never run as default maintenance on shared or production hosts.** |

Exact semantics of `docker volume prune`/`system prune` vary across Docker CLI/Engine versions. **Before executing, read `docker ... prune --help` on the target environment**; never rely on old blog posts or another system to assume named volumes are spared.

### 5.2. Filters Do Not Make Prune Automatically Safe

Several prune commands accept `--filter`, such as `label=...` or `until=24h` depending on object type/version:

```bash
# SYNTAX EXAMPLE ONLY: can affect the entire daemon.
docker container prune --filter "until=24h"
docker image prune --filter "until=24h"
```

Traps:

- `until` usually checks **creation time**, not necessarily "unused for 24 hours".
- Compose labels on containers/networks/volumes help narrow lists, yet **images do not always carry project labels**.
- `label!=...` does not guarantee protection for every other application's resources.
- An object with zero container references today might be yesterday's backup retention.
- Filters only **narrow technical scope**; they do not replace business approval.

**Never put prune with `until=24h` into CI scripts assuming it cannot hit other projects.** Shared runners need proper resource governance and isolated Docker daemons/namespaces.

### 5.3. Dangling Images Differ from Unused Images

Hypothetical state:

```text
nginx:stable-alpine       tagged, used by container A
myapp:v1.2                tagged, referenced by no container
<none>:<none>             dangling, referenced by no container
myapp:v1.3                tagged, referenced by stopped container B
```

- `docker image prune` targets unreferenced dangling images.
- `docker image prune -a` can remove `myapp:v1.2` since no container references it, **even if kept intentionally for rollback**.
- `myapp:v1.3` is still referenced by stopped container B: never equate "not running" with "unused image".
- Shared image layers mean reclaimed space may be less than the sum of sizes in `docker image ls`.

### 5.4. An "Unused" Network Can Still Be Infrastructure Configuration

An operator-created external network linking projects may **temporarily have zero attached containers**. `docker network prune` can treat it as unused if eligible.

Verify:

```bash
docker network ls
docker network inspect <NETWORK_NAME>
```

After inspecting `Containers`, labels, options, and owners, check **planned deployment configs**. An empty network does not mean an obsolete one.

### 5.5. Build Cache Is Not an Application Named Volume

BuildKit cache (from `docker build`/`docker compose build`) can consume substantial disk. `docker builder prune`/`docker buildx prune` follow policies separate from volumes. Clearing cache slows future builds, yet normally **does not delete DB data volumes**.

Even so, avoid clearing build cache on hosts running concurrent builds without checking races and runner ownership. When disks fill, inspect `docker system df -v` to see image/volume/container/cache ratios before acting.

## 6. Evidence-Based Method for Building a Cleanup Candidate List

### 6.1. Containers: Match Labels Against the Service Model

Start with:

```bash
docker compose config --services
docker compose ps -a
```

Once the project name is confirmed as `cleanup-training`:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training"
```

For an approved specific ID:

```bash
docker inspect \
  --format 'Name={{.Name}} Status={{.State.Status}} Image={{.Image}}' \
  <CONTAINER_ID>
```

`<CONTAINER_ID>` is a placeholder; replace with a real ID without literal `< >` (shells interpret those as redirection). Inspect labels/mounts:

```bash
docker inspect --format '{{json .Config.Labels}}' <CONTAINER_ID>
docker inspect --format '{{json .Mounts}}' <CONTAINER_ID>
```

Verify **which services left the effective model**, runtime/status, data in writable layers, and who approves removal.

### 6.2. Images: Find Images Referenced by Containers

No universal "project owns this image" label exists. Inspect:

```bash
docker image ls -a
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker system df -v
```

If a candidate image has no current container references, still check release rollback manifests, registry availability, digest pinning, and CI retention. Avoid `docker image rm -f` because forcing skips reference checks and can strip rollback tags.

### 6.3. Networks: Inspect Before Removing

```bash
docker network ls
docker network ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

For each candidate network:

```bash
docker network inspect <NETWORK_NAME>
```

Inspect `Driver`, `Labels`, `Containers`, `Internal`, IPAM, and `Name`. `external: true` networks or multi-project networks need dedicated owner sign-off. Attached networks usually fail removal; **never force-disconnect other containers** just to "tidy up networks".

### 6.4. Volumes: Inventory Data Before Removing

```bash
docker compose volumes
docker volume ls
docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

For each volume:

```bash
docker volume inspect <VOLUME_NAME>
docker ps -a --filter "volume=<VOLUME_NAME>"
```

Metadata shows `Driver`, `Mountpoint`, `Labels`, and options; it **does not** tell you which files live inside or whether they are backed up. An unattached volume can still hold backups, WALs, Redis AOFs, uploads, or TLS private keys.

To inspect contents, use a read-only helper container with constrained permissions per organizational policy; never delete files directly inside `/var/lib/docker/volumes`. With remote volume drivers, `Mountpoint` may not even sit on a local shell-accessible filesystem.

### 6.5. Keep/Delete Decision Matrix

| Candidate | Owner? | Referenced? | Backup / Reproducible? | Example Decision |
| --- | --- | --- | --- | --- |
| Stateless lab orphan `legacy_worker` | Confirmed by dev lab. | Absent from current model; job done. | Image/config preserved. | Run `up --remove-orphans` in exact project. |
| Stopped `db` container post-outage | DBA/ops. | Service still in model. | Logs/core/backups not captured yet. | **Keep** and investigate first. |
| Unreferenced `myapp:release-previous` image | Release manager. | Zero runtime refs. | Needed for offline rollback. | **Keep** per retention policy. |
| Empty `shared_gateway` network | Infra team. | Temporarily unattached. | Reused by scheduled deploy jobs. | **Keep** unless owner approves removal. |
| `db_data` volume after `down` | DBA/data owner. | Currently unmounted. | Holds data; restore untested. | **Never delete**. |
| Dedicated CI scratch volume after job | CI job/policy. | Unattached. | Disposable data, owner approved. | Delete **by exact name**, never daemon-wide prune. |
| Multi-day dangling image | Platform team. | Zero container refs. | Rebuildable/pullable. | Consider cleanup per retention during off-peak. |

**Rule:** if owner, data criticality, backup status, or reusability is unknown, **never authorize deletion** from technical status alone.

## 7. Lab: Reproducing an Orphan and Cleaning the Exact Project Without Losing Data

This lab **avoids daemon-wide prunes** and requires no host ports, Docker socket mounts, databases, or real credentials. It uses just two Alpine containers and one named volume. You will create a `legacy` container via an override, then run the project with only the base file to observe the orphan.

### 7.1. Prerequisites and Safety Scope

- Docker Compose plugin and Docker Engine/Desktop running **Linux containers**.
- Able to pull `alpine:3.20`.
- Run in an isolated directory on a **dev/lab** Docker context—never production.
- No critical project already using `orphan-scope-lab` on this daemon.
- Do not run `docker system prune`, `docker volume prune`, or `down -v` in mandatory steps.
- Operate only on the verified **`orphan-scope-lab` project**, never probing/deleting other projects' resources.

Structure:

```text
orphan-scope-lab/
├── compose.yaml
└── compose.legacy.yaml
```

If you ran this lab previously and left the named volume behind, old data persists per expected semantics; do not mistake old data for output of the fresh run. Pick a unique project name per environment policy if isolation is needed, adjusting label filters to match.

### 7.2. `compose.yaml` — Active Service

```yaml
name: orphan-scope-lab

services:
  keeper:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 30; done"]
    volumes:
      - lab_state:/state

volumes:
  lab_state:
```

Purpose:

- `keeper` always stays in the base Compose model.
- `lab_state:/state` is a project-scoped named volume, not a `./lab_state` bind mount.
- The shell loop keeps the container alive for `exec` data checks.
- No `ports`, `privileged`, Docker socket, or sensitive host paths.

### 7.3. `compose.legacy.yaml` — Service That Becomes an Orphan

```yaml
services:
  legacy:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 30; done"]
```

This override **only adds service `legacy`** to the same project. It creates no separate namespace/project, because merging `-f compose.yaml -f compose.legacy.yaml` keeps `name: orphan-scope-lab` from the base file.

### 7.4. Step 1 — Check Docker Context, Config, and Service List

In the lab directory:

```bash
docker context show
docker compose version

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  config --services
```

Expect two services:

```text
keeper
legacy
```

Display order may vary. Verify the effective project name with `docker compose ... config` if needed rather than guessing from folder name.

### 7.5. Step 2 — Start Both Services in the Exact Project

```bash
docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  ps -a
```

Expect two running containers for `keeper` and `legacy`. Never hardcode specific container names in scripts because names vary by Compose version/project settings; rely on labels or `docker compose ps -q SERVICE`.

Inspect project container labels:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

This is **read-only**; nothing is deleted.

### 7.6. Step 3 — Write a Small File Into the Named Volume

```bash
docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  exec -T keeper sh -c '
    printf "keep-this-data\n" > /state/proof.txt
    cat /state/proof.txt
  '
```

Expected:

```text
keep-this-data
```

`proof.txt` lives inside `lab_state`, **not** inside `keeper`'s writable layer. This evidence separates orphan container removal from volume data loss.

### 7.7. Step 4 — Simulate a New Release Dropping `legacy`

**No files need editing or deleting.** Simply drop the override file from the invocation:

```bash
docker compose -f compose.yaml config --services
docker compose -f compose.yaml ps -a
```

With only the base file, the service list is now just `keeper`. Container `legacy` remains on the daemon because nothing removed it. Compose may print an orphan warning depending on CLI version/config; cross-check via label inventory:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Observations:

- `keeper` belongs to a service still in the effective model.
- `legacy` belongs to **the exact same project**, yet service `legacy` is no longer in the base model.
- Therefore `legacy` is an orphan candidate **as intended by the lab**.

**Outside the lab, never delete immediately on this pattern alone.** Check in-flight work, logs, mounts, owners, and whether another file/profile intentionally defines that service.

### 7.8. Step 5 — If CLI Supports `--dry-run`, Preview the Plan

Docker Compose supports dry-run on newer CLIs; check help:

```bash
docker compose --help
```

If `--dry-run` is present and applies to your command:

```bash
docker compose \
  --dry-run \
  -f compose.yaml \
  up -d --remove-orphans
```

**Caveat:** dry-run previews planned actions per CLI logic; it is not a transactional lock on Docker Engine state. Containers can change between preview and execution, so re-verify live state in production. If your version lacks dry-run, **do not force it**: rely on `config`, `ps -a`, and label inspection above.

### 7.9. Step 6 — Clean Up the Orphan in the Exact Project

Only after confirming `legacy` is the lab container, holds no data to keep, and you are on the lab Docker context:

```bash
docker compose -f compose.yaml up -d --remove-orphans
```

Verify:

```bash
docker compose -f compose.yaml ps -a

docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Expect `keeper` to remain and `legacy` to be removed. If a `legacy` container remains, check labels, project identity, effective model, CLI logs, and container IDs—never escalate to daemon-wide prunes just to "wipe it at all costs".

### 7.10. Step 7 — Prove the Named Volume Was Not Deleted

```bash
docker compose \
  -f compose.yaml \
  exec -T keeper cat /state/proof.txt
```

Expected:

```text
keep-this-data
```

This provides empirical proof that `up --remove-orphans` removed the **orphan container** without **deleting named volume** `lab_state`.

Inspect volumes:

```bash
docker compose -f compose.yaml volumes

docker volume ls \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

The real name will usually be `orphan-scope-lab_lab_state` per default naming, yet always verify output rather than hardcoding if project/volume names are altered by `-p`, `name`, or `external`.

### 7.11. Step 8 — Stop the Stack and Verify Persistence

```bash
docker compose -f compose.yaml down

docker compose -f compose.yaml volumes

docker compose -f compose.yaml up -d

docker compose -f compose.yaml \
  exec -T keeper cat /state/proof.txt
```

On the same daemon/project with the named volume intact, expected output:

```text
keep-this-data
```

`down` removes Compose-managed service containers and networks while **preserving named volumes by default**. The file lives in the volume, so it survives recreation—unlike files written only to an old container's writable layer.

### 7.12. Step 9 — Shut Down the Lab Without Auto-Deleting Data

```bash
docker compose -f compose.yaml down
```

`proof.txt` remains inside `lab_state` unless another action deletes the volume. This is **the right resting state to demonstrate retention**.

Only if your lab goal requires wiping disposable data after confirming context/project/owner and accepting **data loss**:

```bash
# OPTIONAL DESTRUCTIVE ACTION: strictly for disposable lab projects.
docker compose -f compose.yaml down -v
```

**Never treat the line above as mandatory**, never copy it to production, and never replace it with `docker volume prune`. If a volume is referenced by another container or declared external, semantics differ; investigate specifically rather than forcing deletion.

### 7.13. Lessons Learned from the Lab

| Observation | Valid Conclusion |
| --- | --- |
| `legacy` running yet absent from base model. | It can be a **project orphan** even while not `Exited`. |
| `keeper` keeps running after `up --remove-orphans`. | The command reconciles active services rather than stopping the whole stack. |
| `legacy` removed when model has only `keeper`. | Orphan cleanup depends on **current service list** and project identity. |
| `proof.txt` survives orphan cleanup. | Removing an orphan container does not delete named volumes by default. |
| `proof.txt` survives `down` then `up`. | Named volumes persist across ordinary container removal/recreation. |
| `down -v` can delete `lab_state`. | Volume cleanup is a **separate data-loss decision**, not routine orphan cleanup. |

## 8. Backups and Rollback Before Cleaning Persistent Data

### 8.1. Backup Needs Differ by Application

| Data Type | Possible Locations | Backup Requirement |
| --- | --- | --- |
| PostgreSQL | Named volume on `PGDATA`. | Logical `pg_dump` or DB-native physical backup/snapshot, plus restore test. |
| Redis | Named volume `/data` with RDB/AOF enabled. | Backup consistent with persistence/replication policy; avoid ad hoc live file copies. |
| User uploads | Named volume/bind mount or misplaced writable-layer path. | Controlled quiesce/snapshot/copy, verifying file lists and checksums as needed. |
| TLS keys/certificates | Proxy named volume `/data`/secret store. | Protect confidentiality, retention, restore, and CA trust. |
| CI scratch data | Per-job named/temp volume. | Disposable only if policy/job owner permits; never assume all CI volumes are junk. |
| Docker image rollback | Local image/tag/digest or registry. | Save digests/release manifests and verify pullability, not just mutable tags. |
| Audit logs | Logging driver, external log system. | Retention/privacy/incident policy; never delete via container removal before shipping needed logs. |

**Important:** running `docker cp` or `tar` directly on a **live writing** PostgreSQL directory does not guarantee a consistent backup. For transactional/WAL databases, use DB-native logical/physical tools or coordinated snapshots with tested restores. Never "wipe a volume" to fix schema or permission issues.

### 8.2. A Backup Is Incomplete Without a Restore Test

A backup plan should record:

1. Project, service, volume name/driver, mount target, and timestamp.
2. Owner, sensitivity, encryption, and backup storage location.
3. Consistency point (stopped writers, coordinated quiesce snapshot, or DB-native tool).
4. Artifact existence verification, checksums/metadata as appropriate.
5. **Restore drill** into an isolated environment, measuring actual RPO/RTO.
6. Recovery steps if Docker context/project name changes.
7. Retention window and when old backups may expire.

A volume looking "empty" in `docker volume inspect` cannot be declared empty from metadata alone; `inspect` does not list file contents. If the owner cannot identify the data, retain and investigate rather than pruning.

### 8.3. Rollback Differs by Resource Type

| After Operation | How to Roll Back | Difficulty |
| --- | --- | --- |
| Stop container | `docker compose start`/`up` with right model if container still exists. | Usually low, though downtime/state impacts exist. |
| Remove orphan container | Recreate from saved image/config; **old writable layer does not come back**. | Medium/high if logs or files sat in the writable layer. |
| Remove image | Re-pull/rebuild from verified registry/artifact/digest. | Depends on registry/network; old builds might be gone. |
| Remove network | Recreate per config if no external dependencies broke. | May shift IPs/aliases/routing; verify carefully. |
| Remove named volume | Restore from valid backup/snapshot; app must see right mount/owner. | **High**; impossible without backups. |
| Remove build cache | Rebuild. | Affects time/cost, not runtime data. |

Never promise "delete it and `up` will restore it" for database volumes, uploaded files, TLS private keys, or writable-layer data.

## 9. A Controlled Maintenance Runbook

### 9.1. Phase 1 — Verify Target and Risk

Record:

```text
Change ticket: [Organization ID]
Operator: [Authorized person]
Docker context: [staging/prod/local]
Compose project: [Exact name]
Compose files: [-f base + overrides]
Profiles: [List]
Release/commit: [ID]
Cleanup goal: [orphan drift / disk pressure / CI retention]
Candidates: [IDs/names/labels/owners]
Data criticality: [disposable / durable / unknown]
Backup and restore test: [If data involved]
Maintenance window: [If downtime possible]
Approval: [Owner]
Rollback: [Specific plan]
```

**Never leave placeholders in real reports.** Record observed values and approved policies, never guesses.

### 9.2. Phase 2 — Preview Real Scope

```bash
docker context show
docker compose config --services
docker compose ps -a
docker compose volumes

docker ps -a
docker image ls -a
docker network ls
docker volume ls
docker system df -v
```

Note every object slated to be touched. Separate **project inventory** from **daemon-wide inventory** and never mix counts.

If `--dry-run` exists and supports the command, use it as supplemental evidence—never a substitute for manual review. Every real deletion still needs verification at execution time since Docker objects can shift.

### 9.3. Phase 3 — Pick the Smallest Action That Meets the Goal

- **Orphan from old release:** after verifying exact model/files, run `up --remove-orphans` in the matching project.
- **Stop dev project while keeping data:** `docker compose down` without `-v`.
- **Stopped container of a specific service:** run `docker compose rm` for the approved service, never global `container prune`.
- **Network of stopped project:** `down` removes Compose-managed networks; for external networks, require owner verification.
- **Specific unneeded image:** check refs/rollback, then run `docker image rm <ID>` per approved process—never daemon-wide `image prune -a`.
- **Large build cache:** consider `docker builder prune` with policy/filters on a managed builder.
- **Specific verified disposable volume:** back up/confirm and remove **by exact real name** after ensuring zero container refs—never global `volume prune`.
- **Disk pressure alone:** break down images/containers/volumes/build cache/logs; never assume named volumes should go first.

### 9.4. Phase 4 — Execute, Observe, and Verify Post-Conditions

After an approved change:

1. Check command exit code and stdout/stderr.
2. Re-capture `docker compose ps -a`, key logs, and labels.
3. Verify remaining services stay running/restarted as expected.
4. Test network DNS, volume mounts, and app-level read/write.
5. Compare `docker system df -v` **before and after**, without attributing every daemon-wide delta to one project's cleanup if concurrent jobs run.
6. Confirm backups and app data remain intact; watch alerts/OOM/logs.
7. Record exact objects removed, timestamps, and approver.
8. On failure, roll back config/image/network or restore data per playbook—never run more prunes to "fix" an error.

### 9.5. Phase 5 — Prevent Recurrence

- Give every environment a clear, stable project name.
- Give CI jobs unique project names and clean up in `finally/trap` scoped to **the exact project**.
- Never rely on anonymous volumes for long-lived data.
- Tag owned named volumes with labels/metadata aiding inventory and retention where appropriate.
- Enforce log rotation/retention to prevent stdout/stderr disk exhaustion.
- Define image pinning and rollback retention before deleting images.
- Monitor free disk space, free inodes, and Docker root filesystem/VM, alerting before full.
- Avoid running multiple releases under one project name with uncoordinated file sets.

## 10. CI, Dev Workstations, and Shared Hosts Need Different Strategies

### 10.1. Individual Development Machine

On a personal dev workstation, you typically want to:

- Clean up abandoned branch containers/projects.
- Keep named volumes for local databases you still use.
- Keep at least some images for offline work and quick rollback.
- Clean build cache by free-disk threshold rather than every build.
- Remember Docker Desktop runs inside a VM/disk image, so host-reported disk space can differ from `docker system df`.

**Good workflow:** from the right repo, run `docker compose config` and `ps -a`, inspect orphans by labels, then `up --remove-orphans` once sure old services are unneeded. Avoid running `system prune -a --volumes` daily just because Docker Desktop warns on space.

### 10.2. CI Shared Runner

When multiple jobs share one Docker daemon:

```text
Docker Engine (shared runner)
├── project ci-101: test + cache
├── project ci-102: test + database
├── project ci-103: build helper
└── standalone builder/cache
```

If job `ci-101` runs `docker container prune` or `docker image prune -a`, it can hit artifacts/containers **of jobs 102/103**, even though each job runs in its own directory. Docker Engine does not namespace prune by working directory.

Best practices:

1. Give every job a **unique project name**.
2. Create networks/containers/volumes within project scope.
3. Run `docker compose -p "$project" ... down --remove-orphans` at job end when appropriate.
4. Remove disposable named volumes belonging strictly to **that job** under clear policy—never daemon-wide prune.
5. Collect logs/test artifacts/DB snapshots before removing containers.
6. Grant Docker daemon access to CI under least privilege; Docker API/socket carries high host privilege.
7. Cap concurrent jobs and manage retention at the runner/daemon level.
8. Never reuse generic project names like `test` or `default` on shared hosts.

### 10.3. Bash CI Sample Preserving Exit Code and Keeping Volumes

Example **strictly for disposable jobs**, run from a repo defining `compose.yaml` and service `tests`. This is a workflow template, separate from the Section 7 orphan lab:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_JOB_ID:?CI_JOB_ID must be unique}"
project="ci_${CI_JOB_ID}"

cleanup() {
  rc=$?
  docker compose -p "$project" -f compose.yaml \
    down --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker context show

docker compose -p "$project" -f compose.yaml \
  config --quiet

docker compose -p "$project" -f compose.yaml \
  up -d

docker compose -p "$project" -f compose.yaml \
  run --rm -T tests
```

Explanation:

- `CI_JOB_ID` is required, preventing fallback to `local` and colliding on shared runners.
- `-p` keeps project name consistent across `config`/`up`/`run`/`down`.
- `trap cleanup EXIT` runs on script exit and saves `rc` before cleanup so failed tests never report success.
- `down --remove-orphans` targets containers/networks of **that job's project** via model/labels, requiring no daemon-wide prune.
- **Named volumes survive** because `-v` is omitted; this protects needed data, yet may leave disposable CI volumes behind. If CI policy requires reclaiming job data, design a step that **deletes that exact job's volumes** after collecting backups/artifacts and checking ownership, rather than making `prune` the end of every job.
- `|| true` sits only in cleanup so it never masks test failures; wrapping main test commands with it hides failures.
- Runners must lock the Docker context to the right test environment; a unique project name **does not** protect against accidentally connecting to a production daemon.

**Limitation:** a hard kill (`SIGKILL`) or runner power loss skips `trap`. Maintain a dedicated janitor job with clear inventory/TTL/ownership instead of global prune sweeping unknown data.

### 10.4. Windows PowerShell CI

PowerShell uses `$LASTEXITCODE`, not `$?`, as the numeric exit code. A skeleton:

```powershell
if ([string]::IsNullOrWhiteSpace($env:CI_JOB_ID)) {
    throw 'CI_JOB_ID must be unique'
}
$project = "ci_$($env:CI_JOB_ID)"

docker compose -p $project -f compose.yaml config --quiet
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose -p $project -f compose.yaml up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose -p $project -f compose.yaml run --rm -T tests
$testExitCode = $LASTEXITCODE

docker compose -p $project -f compose.yaml down --remove-orphans
exit $testExitCode
```

This illustrates exit-code propagation; if CI must clean up even when `up` fails, use `try`/`finally` per PowerShell version without masking the original error or running `down` on the wrong project. PowerShell 5.1 does not support Bash's `&&`.

### 10.5. Single-Host Production

For single-host production:

- Clear maintenance windows, with downtime and client impact assessed.
- Backup/restore for DB, uploads, certs, and configs alongside retention policies.
- Orphans from renamed services may hold in-flight work; stop gracefully and drain first.
- Running and rollback images pinned by digest with registry mirror/artifact access as needed.
- Never delete external networks/volumes used by other services or upcoming deploys.
- Prioritize log retention, disk/VM pressure, alerting, and incident forensics.
- `docker compose down` can halt the entire stack; avoid it when a narrower cleanup works safely.
- Post-cleanup, verify app-level health, DB queries, and network DNS/ports—not just Docker exit codes.

## 11. When Host Disk Fills Up: Never Start with `prune --volumes`

### 11.1. Measure What Is Actually Consuming Space

```bash
docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

Measurements differ in scope:

- `docker system df -v` reports Docker-managed images, containers, volumes, and build cache **across the entire daemon**.
- `docker ps --size` estimates writable-layer sizes; it does not measure named volumes, logs, or shared image layers.
- `docker volume inspect` shows metadata, **not** logical/physical size of files inside.
- Host filesystems, Docker Desktop VM disks, remote volume mounts, and log drivers can consume space not fully captured by some `docker ... df` views.
- Image layers are shared; summing image sizes per container double-counts space.

For database volumes, measure usage with approved app/storage tools; never delete WAL/AOF/postgres files directly as a "quick fix".

### 11.2. Priority Order Under Disk Pressure

Reference order (not a substitute for your organization's runbook):

1. **Locate where space ran out**: Docker root filesystem, VM disk, app bind mount, remote volume, or inode quota?
2. **Record current state**: free disk, free inodes, `docker system df -v`, affected services, logs/alerts.
3. **Prevent data loss**: identify active databases/logging/backups needing preservation.
4. **Prioritize owned reproducible objects**: expired CI artifacts, policy-eligible build cache, old images outside rollback digests/artifacts, abandoned dev containers.
5. **Keep named volumes with unclear ownership**: they may hold databases, uploads, or certs even if Docker flags them unused.
6. **Clean in small increments**, measuring disk delta after each step; never fire multiple broad prunes simultaneously.
7. **If still short on space**, expand disk/VM, move data to larger storage, or stop workloads cleanly—never wipe a DB volume to save the host.
8. **Post-incident**, fix log rotation/retention, disk/inode alerts, and CI cleanup so it doesn't recur.

### 11.3. Commands Unrelated to the Real Problem

| Actual Symptom | Wrong "Quick Fix" | Right Direction |
| --- | --- | --- |
| PostgreSQL WAL growing volume | `docker volume prune` or `rm` WAL files. | Check DB retention, replication slots, PostgreSQL backup/WAL archiving. |
| Large Caddy cert volume | `down -v`. | Check cert lifecycle/storage, backups, and issuance loops. |
| Container logs filling host disk | `image prune -a`. | Check log driver, rotation/retention, expand disk per policy. |
| Multi-GB build cache | `volume prune --all`. | Use scoped/filtered build cache cleanup; leave DB volumes untouched. |
| CI jobs leaving containers behind | `system prune -a --volumes`. | Use unique project names and owner-scoped job/project cleanup. |
| One orphan app service | Daemon-wide `network prune`. | Check effective model and run `up --remove-orphans` on exact project. |
| Huge Docker Desktop disk image despite tiny data | Indiscriminately deleting volumes. | Check Docker Desktop VM disk usage, reclaim settings, host free space, retention. |

## 12. Common Scenarios: How Cleanups Go Wrong

### 12.1. Case A — Branch Switch Marks Worker as Orphan

**Context:** Branch A runs `-f compose.yaml -f compose.worker.yaml`, while Branch B runs only `-f compose.yaml` under the same project name.

**Symptom:** `up --remove-orphans` on Branch B stops/deletes A's worker even while it processes a queue.

**Investigation:** project labels, service names in both effective models, release/CI ownership, in-flight job status, logs.

**Resolution:** never share a project name across parallel branches; or coordinate file sets/rollouts. When intentionally retiring a worker, drain and confirm job acks/idempotency before removal. Never auto-attach `--remove-orphans` to every `up` if developers/CI share an uncoordinated project.

### 12.2. Case B — Volume Wiped After Database Went Down

**Context:** Operator runs `docker compose down` for maintenance, then runs `docker volume prune --all` seeing many unused named volumes.

**Symptom:** Database starts up with an empty cluster or missing-data errors.

**Cause:** Containers were removed so the volume lost runtime references; prune considered it eligible even though it holds the project's persistent data.

**Prevention:** never prune named volumes on daemons holding unreviewed data. Check `docker compose volumes`/`docker volume inspect` first, verify backup/restore tests, and classify by owner. Once deleted, restore from DB/volume backup—recreating the volume will not bring files back.

### 12.3. Case C — Rollback Image Deleted

**Context:** Deployed `myapp:v2`, keeping `myapp:v1` locally for rollback without any referencing container. Operator runs `docker image prune -a`.

**Symptom:** Rollback needs `v1`, yet the registry dropped the tag or the host lacks internet.

**Prevention:** pin digests and enforce artifact/registry retention; distinguish unused images from approved rollback images, avoiding `-a` merely because "no container is running".

### 12.4. Case D — Wrong Docker Context Cleaned

**Context:** Laptop's `docker context` points to a production server, while the operator sits in a lab directory and runs `docker system prune`.

**Symptom:** Other production projects lose stopped containers/images/cache, jeopardizing recovery.

**Cause:** Docker prune affects **the connected daemon**, completely ignoring current working directory.

**Prevention:** mandate checking context/server identity before destructive commands; isolate test environments, require approvals, and standardize project flags. Never rely on your laptop's folder name.

### 12.5. Case E — Empty Network Still Needed

**Context:** An external bridge network is attached only by nightly batch jobs; at noon it sits empty.

**Symptom:** `docker network prune` deletes the network, causing nightly batch jobs to fail because the external network is missing.

**Prevention:** empty network ≠ "no owner". Retain per metadata/retention; if genuinely retiring it, update dependent Compose jobs with owner approval.

### 12.6. Case F — Orphan Survived Because Wrong Project Was Targeted

**Context:** Service renamed from `worker_old` to `worker`; operator runs `up --remove-orphans`, yet the old container stays.

**Possibilities:** old container belongs to `-p other-project`, a different Docker context, lacks matching Compose project labels, or still exists in another effective model.

**Investigation:** `docker context show`, `docker compose config --services`, `docker ps -a` with project labels; check container ID/labels instead of name prefixes.

**Resolution:** identify the remaining container's owner. Never run `docker rm -f` on unverified IDs just to "sweep it clean".

### 12.7. Case G — Critical File Inside an Orphan's Writable Layer

**Context:** `legacy` wrote `/app/uploads/file.jpg` while Compose mounted a volume only at `/data`. Service gets renamed and `--remove-orphans` deletes the container.

**Consequence:** The container's writable layer—and the uploaded file—is lost upon removal, even though `/data` remains intact.

**Prevention:** before removing an orphan, inspect `Mounts` and **actual application write paths**; if data sits in the writable layer, back up/copy in a controlled manner while the container still exists. Never treat the absence of a named volume on an orphan as proof the container holds nothing valuable.

### 12.8. Case H — System Prune Frees Less Disk Than Expected

**Context:** `docker image ls` totals look like 20 GiB, yet image prune reclaims only 2 GiB.

**Cause:** shared image layers, images still referenced by containers, separate build caches, and space sitting in volumes/logs.

**Resolution:** use `docker system df -v` to separate shared vs. unique space and inspect host filesystems. Never escalate to `volume prune --all` just because the first prune freed little.

## 13. Operations Playbook by Resource Type

This table separates **inspection commands** from **risky execution commands**. Destructive actions should run only after Section 9 approvals; not all steps belong in one maintenance run.

| Objective | Inspect First | Minimal Approved Action | Forbidden Inference |
| --- | --- | --- | --- |
| Confirm project orphan | `config --services` + `ps -a` + project/service labels. | `docker compose up -d --remove-orphans` with right `-f`/profiles. | Orphan = any `Exited` container. |
| Stop stack yet keep data | `config`, `ps`, volumes, downtime window. | `docker compose down`. | `down` has zero user impact. |
| Remove stopped service container | `compose ps -a`, logs, and mounts. | `docker compose rm SERVICE` for service still in model. | Stopped containers hold no evidence. |
| Clean specific image | Image ID/digest, container refs, rollback manifest. | `docker image rm IMAGE` when truly unused. | No running container = image unneeded. |
| Remove specific custom network | `network inspect`, external/shared refs. | `docker network rm NETWORK` if owner approves. | `Containers={}` = nobody will use it tomorrow. |
| Delete specific named volume | `volume inspect`, mount refs, backup/restore. | `docker volume rm VOLUME` once verified unneeded. | "Dangling" = worthless data. |
| Clean build cache | `system df -v`, builder policy. | `docker builder prune` per quota/retention. | Build cache is a database volume. |
| Free space daemon-wide | Disk/VM metrics and inventory of all projects. | Clean per category with owner, scope, and policy. | `system prune -a --volumes` is risk-free maintenance. |

### 13.1. Exact Delete Commands Still Destroy Data

`docker volume rm VOLUME` is narrower than `volume prune --all`, **yet still destroys `VOLUME` itself**. "Deleting the exact target" solves only **scope**, not **authorization to delete**.

Likewise, `docker rm CONTAINER` destroys the writable layer, `docker image rm IMAGE` can break offline rollback, and `docker network rm NETWORK` can break the next deploy. Minimal scope is only one part of safety review.

### 13.2. Check Docker Events During Incident Forensics

If an unintended deletion just happened, recent runtime events may still appear in the Docker daemon/session. Docker events **are not** a durable audit log with infinite retention. Depending on policy/permissions, also check:

- System logs and CI/CD or host audit trails.
- Operator command logs/tickets/approvals.
- Retained Docker events or deployed streaming monitors.
- Registries, artifact retention, volume snapshot catalogs, and backup job logs.
- Service health, DB state, and data integrity.

Never keep deleting objects to "reproduce state" before scoping the incident.

### 13.3. Avoid Races Between Inventory and Cleanup

While you are running `inspect`, another CI job may:

- Launch a new container under the same project name due to weak isolation.
- Attach to a previously unused volume or network.
- Pull an image and shift a tag's digest.
- Remove an old container, temporarily leaving a volume unreferenced.
- Run a backup or deploy relying on that resource.

Therefore, cleanup on shared hosts requires operational or runner-level locking/maintenance coordination, plus **re-checking right before executing destructive commands**. A morning inventory is stale by afternoon.

### 13.4. Use Labels for Investigation, Never as a Substitute for Owner Approval

Compose attaches project/service labels automatically; you can add custom labels per policy for owner/environment/retention. Still:

- Labels may be missing, wrong, or copied from old configs.
- External resources may lack Compose labels.
- Unattached volumes may still require retention.
- Images may be shared across projects without a single project owner.
- An `env=dev` label does not prove data is disposable.

Always combine labels with source control, deployment manifests, tickets/owners, and backup docs.

## 14. Self-Assessment Exercises

### Q1 — Must an orphan be `Exited`?

Container `old_worker` is `Up` with project label `shop`; `shop`'s current Compose model defines only `api`.

**Answer:** It can be a **running orphan**, because orphan status comes from comparing service labels against the effective Compose model, not from `Exited` status. Check file sets/profiles and in-flight work before removing.

### Q2 — Is a stopped service container an orphan?

Container `db` is `Exited`, while `services.db` remains in the model.

**Answer:** Not simply because it stopped. It belongs to an active model service and may hold logs/writable layer needed for debugging; never treat it as an orphan based on state.

### Q3 — Two different Compose file sets

Release A uses `-f compose.yaml -f compose.worker.yaml`; Release B uses only `-f compose.yaml` in the same project.

**Answer:** A's `worker` can be seen as an orphan by B and deleted if `--remove-orphans` runs. Coordinate releases/profiles or use separate project names to run in parallel.

### Q4 — Which command cleans orphans within project scope only?

Choose between `docker compose up -d --remove-orphans` and `docker container prune`.

**Answer:** `up --remove-orphans` targets Compose-recognized orphan containers within the current invocation's project/model while reconciling services. `container prune` deletes eligible stopped containers **daemon-wide**.

### Q5 — `down` then `up`: are named volumes lost?

A project has top-level named volume `db_data`; operator runs `docker compose down` then `up` with the same project/context.

**Answer:** `down` preserves **named volumes by default**, so data stays intact if mounted identically to the service. `down -v` can delete that data; keep project name and mount paths consistent.

### Q6 — Does `down -v` delete external volumes?

Compose declares `volumes.db_data.external: true`.

**Answer:** Compose does not manage external volume lifecycles and `down -v` **does not delete external volumes** under Compose semantics. Still, standalone Docker volume cleanup commands can affect unprotected external volumes; enforce owners and policies.

### Q7 — Unreferenced rollback image

`myapp:v1` has no referencing container, yet is needed for outage rollback; operator plans to run `docker image prune -a`.

**Answer:** Do not treat it as "unimportant unused". `image prune -a` can remove unreferenced images, breaking offline rollback. Keep per release retention/artifact policy.

### Q8 — What is a dangling image?

An image tagged `<none>`; can it always be deleted immediately?

**Answer:** Dangling describes image/tag/reference state. Still check container refs, cache/rollback, and owners; `docker image prune` picks CLI-eligible dangling images, not business-approved deletions.

### Q9 — Network with `Containers={}`

Network `shared_gateway` has no attached containers right now; another job expects to use it tonight.

**Answer:** Never delete merely because it is currently unused. `docker network prune` could remove it when eligible; external/shared networks require owners and usage history checks.

### Q10 — Unattached volume after `down`

`db_data` has zero container refs; `docker volume prune --all` could select it.

**Answer:** True risk: unattached does not mean worthless data. Verify backups/restores and retention, and never run `volume prune` carelessly on shared hosts.

### Q11 — `docker system df -v` reports 20 GiB of images

Can you state the project under investigation owns 20 GiB of images?

**Answer:** No. `system df -v` is **daemon-wide**; image layers may be shared across projects/containers. Assess unique vs. shared space and ownership separately.

### Q12 — `docker image prune` vs. `docker image prune -a`

How do they differ?

**Answer:** Default `image prune` mainly targets **dangling images**; `-a` expands to all images unreferenced by containers, including tagged images. `-a` can delete rollback images.

### Q13 — Lab `legacy` and `keeper`

In the lab, `legacy` exists only when merging `compose.legacy.yaml`. Why does `docker compose -f compose.yaml up -d --remove-orphans` remove `legacy` while keeping `keeper`?

**Answer:** Both share the project, yet the effective model now defines only `keeper`; `legacy` becomes an orphan while `keeper` is reconciled as a valid service. `keeper`'s named volume `lab_state` retains data by default.

### Q14 — Switched Docker context, same project name

On a laptop, someone runs `docker context use staging` then `docker compose -p shop down`. Could this affect `shop` in production?

**Answer:** If that context actually points to production, yes. Project names do not lock hosts; verify Docker context/daemon. Never copy potentially disruptive lab commands onto production servers.

### Q15 — Build cache filling disk

Host reports large build cache; operator wants to run `docker volume prune --all`.

**Answer:** Wrong resource category. Evaluate `docker builder prune`/BuildKit policies with proper permissions and filters; never delete named volumes to fix build-cache disk pressure.

### Q16 — Orphan's writable layer

App `old_api` wrote uploads to `/app/uploads` without a volume mount. Can `--remove-orphans` lose files?

**Answer:** Yes. Deleting the orphan container discards its writable layer; files living only there do not migrate to images/volumes automatically. Check write paths and back up/migrate before removal.

### Q17 — Mistake due to remote Docker context

You are inside a local lab directory on your laptop, yet `docker system prune` runs against a server.

**Answer:** Prune affects the Docker daemon selected by the active context, **never** limited by current working directory. Always confirm the daemon before deleting.

### Q18 — Is a time filter completely safe?

A CI job runs `docker image prune --filter "until=24h"` on a shared daemon.

**Answer:** No. `until` is not "last used"; it can delete an older image needed for rollback. Filters must pair with owners/retention and cannot replace human approval.

### Q19 — Should `--remove-orphans` go on every `up`?

A dev team runs various profiles and overrides under the same project name.

**Answer:** No. `--remove-orphans` on a narrower model can kill services from another override. Stabilize project identity/file sets or isolate projects per developer/branch.

### Q20 — CI hard-killed; does the cleanup trap run?

The runner loses power mid-job; the script defines `trap cleanup EXIT`.

**Answer:** Not guaranteed. Signals or host crashes bypass traps; build a janitor job using inventory, project-specific ownership/TTL, and policy rather than global prune.

### Q21 — Shared image layers and reclaimed disk

Three containers use the same image; image size looks huge yet removing one container frees almost no space.

**Answer:** Shared image layers are not duplicated per container. Removing a container mostly drops its writable layer; shared layers persist until the last reference goes, so reclaimed disk is far less than summing per-container sizes.

### Q22 — Should you pass `--force` to remove a referenced volume?

A named volume reports "in use" during `docker volume rm`.

**Answer:** Never force-detach or stop unidentified containers just to "make cleanup work". Check which container uses it and who owns it; if it holds a DB, quiesce and back up properly instead of forcing deletion.

### Q23 — Why doesn't `docker compose rm legacy` clean an orphan?

Service `legacy` was already removed from the current Compose model.

**Answer:** `docker compose rm` operates on services present in the model and may not recognize `legacy` as a valid service; check labels/orphans and run `up/down --remove-orphans` on the exact project/model or an approved explicit ID cleanup.

### Q24 — Distinguishing disk pressure sources

`docker system df -v` shows 8 GiB build cache and 200 GiB volumes, where a Postgres service holds 190 GiB of live data.

**Answer:** Evaluate build cache cleanup first per retention, and address database storage through DBA capacity policies; never prune volumes just to reclaim the biggest number if that data is production state.

## 15. Maintenance and Upgrade Checklist

Before cleanup:

- [ ] Docker context/server ID and operational permissions verified.
- [ ] Project name, `-p`/`COMPOSE_PROJECT_NAME`/`name`, `-f` files, profiles, and commit/release recorded.
- [ ] `docker compose config --services` matches the services meant to run.
- [ ] Orphan candidates cross-checked via project/service labels, not filtered by name prefix alone.
- [ ] Stopped containers distinguished from orphans, with logs/writable layers reviewed.
- [ ] Images checked for references, build/pull availability, and rollback retention.
- [ ] Networks checked for attached containers/labels, external/shared usage, and owners.
- [ ] Volumes checked for exact names, drivers, mounts, owners, backups, and restore tests.
- [ ] Data criticality identified; objects with unclear owners retained.
- [ ] Cleanup command chosen with **smallest scope**; never `system prune -a --volumes` by default.
- [ ] If CLI supports dry-run, plan reviewed without treating it as an absolute guarantee.
- [ ] Maintenance window/approval obtained if downtime is possible.
- [ ] CI and concurrent projects coordinated to avoid races.
- [ ] Resource-appropriate rollback plan and backups secured prior to data deletion.

After cleanup:

- [ ] Exact changed containers/images/networks/volumes recorded.
- [ ] `docker compose ps -a` and `docker ps -a` show remaining services healthy.
- [ ] Persistent volumes and data mounts verified intact and unchanged.
- [ ] App-level health/read-back, DB queries, network DNS, and external reachability pass.
- [ ] Logs/errors/alerts monitored, not just command exit codes.
- [ ] Post-change `docker system df -v` compared to baseline without double-counting shared layers.
- [ ] CI jobs/release pipelines stopped from generating new orphans via mismatched projects/files.
- [ ] Ticket/maintenance log records owner, timestamps, approvals, backup/restore status, and lessons learned.

### 15.1. Core Takeaway

```text
Orphan container?
  -> Inspect project labels and effective model.
  -> Run up/down --remove-orphans on the exact approved project.

Unused image?
  -> Check refs, digests, rollback retention.
  -> Delete only images confirmed pullable/rebuildable.

Unused network?
  -> Inspect members, external/shared ownership, deploy history.
  -> Never prune daemon-wide just because a network is briefly empty.

Unused volume?
  -> Verify data/backups/owners first.
  -> NEVER equate unused with disposable.

Host out of disk?
  -> Measure system df + host/VM filesystems + logs/data drivers.
  -> Prioritize approved reproducible resources before durable data.
```

**Bottom line:** require **stronger proof of ownership and data status** than "unused/dangling/orphan" before deleting anything. With Docker Compose, the safe approach is investigating and cleaning **within a verified project scope**, never running global prunes merely because your terminal sits inside that project's repository.

## 16. References

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--remove-orphans`, recreate, and lifecycle.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — `--remove-orphans`, `--volumes`, and `--rmi`.
- [Docker Docs — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/) — removing stopped service containers, `--stop`, and `-v`.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — listing containers/replicas and state.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — effective model and services/volumes.
- [Docker Docs — docker compose volumes](https://docs.docker.com/reference/cli/docker/compose/volumes/) — listing volumes per Compose project.
- [Docker Docs — docker compose ls](https://docs.docker.com/reference/cli/docker/compose/ls/) — Compose projects on the daemon.
- [Docker Docs — Docker Compose project name](https://docs.docker.com/compose/how-tos/project-name/) — precedence of `-p`, `COMPOSE_PROJECT_NAME`, and `name`.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — service models and file overrides.
- [Docker Docs — Pre-defined Compose env vars](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_IGNORE_ORPHANS`, `COMPOSE_PROFILES`.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/) — container/image/network/volume prune semantics.
- [Docker Docs — docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/) — daemon-wide stopped containers.
- [Docker Docs — docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/) — dangling images, `--all`, and filters.
- [Docker Docs — docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/) — unused networks.
- [Docker Docs — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/) — unused anonymous/named volumes and `--all`.
- [Docker Docs — docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/) — affected Docker daemon objects.
- [Docker Docs — docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/) — build cache cleanup.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/) — daemon-wide disk usage, unique/shared image layers.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/) — volume metadata.
- [Docker Docs — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — network details and members.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/) — persistence, anonymous/named/external semantics.
- [Docker Docs — Top-level volumes](https://docs.docker.com/reference/compose-file/volumes/) — project volumes and `external`.
- [Docker Docs — Compose file labels](https://docs.docker.com/reference/compose-file/services/#labels) — container/project labels and custom labels.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/) — identifying the Docker daemon host for each command.
