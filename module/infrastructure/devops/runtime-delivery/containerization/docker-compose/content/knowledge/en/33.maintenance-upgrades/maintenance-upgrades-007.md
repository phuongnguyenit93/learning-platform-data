# Distinguishing Single-Project Cleanup from Host-Wide Docker Prune Commands

During maintenance of a Docker Compose stack, `docker compose down` can be the right way to tear down the containers and networks of **one project**. Yet jumping from that to `docker system prune` or `docker volume prune --all` thinking "let's clean up more thoroughly" is a massive change in **blast radius**: prune commands inspect resources **across the entire Docker daemon**, not merely resources created by the Compose project in your current directory.

For example, a shared CI host runs two projects, `cleanup-a-001` and `cleanup-b-001`. Project A finishes its test run; its containers stop while its named volume retains data needed for comparison. Running `docker compose -p cleanup-a-001 down` cleans up A's runtime resources and preserves its managed volume by default. However, if you follow up with a daemon-wide volume prune while A's volume is unreferenced by any container, that volume's data can be wiped; a broad prune can also hit Project B's resources or **non-Compose** workloads sharing the same daemon.

This lesson belongs to the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**. You will understand the **Compose project ↔ Docker host/daemon** boundary, container/network/image/volume/build-cache lifecycles, `down` flags, and each `prune` family; then practice running two projects from one Compose file with services, networks, named volumes, environment variables, and healthchecks. The goal is maintaining dev or integration-testing environments while protecting persistent data, secrets, co-located projects, and stack reproducibility.

> **Safety scope:** Prune commands in this lesson are examples **to recognize scope and risks**, not a checklist to run on a real machine. The lab uses only disposable test projects and volumes on a **dedicated testing** Docker Engine. Never run `prune`, `down --volumes`, `rm`, or `docker system df -v` on unauthorized production/shared hosts. This content was authored in STEP 4 without **running live Docker runtime** or destructive resource tests.

## 1. Resource Scope: One Project Does Not Equal One Docker Host

The Docker CLI/Compose plugin communicates with the **Docker daemon** selected by Docker context/endpoint. A Docker Compose project is a logical group of resources on that daemon, whereas host-level Docker Engine commands like `docker container prune` or `docker system prune` act on the state of **all eligible resources across the daemon**.

```text
                  Docker CLI / Compose
                          │
                   Docker context
                          ▼
                 Docker Engine: host X
       ┌─────────────────────────────────────┐
       │                                     │
       │ Project cleanup-a-001               │
       │   app-a ── network-a                │
       │      │                              │
       │   named volume-a                    │
       │                                     │
       │ Project cleanup-b-001               │
       │   app-b ── network-b                │
       │      │                              │
       │   named volume-b                    │
       │                                     │
       │ Outside both projects               │
       │   other-container, other-image      │
       │   other-network, build cache        │
       └─────────────────────────────────────┘
             ▲                    ▲
             │                    │
     compose -p A down        docker system prune
     targets scope A          scans all of daemon X
```

| Concept | Identifies | Does Not Guarantee |
| --- | --- | --- |
| Docker **context** | Which Docker daemon receives commands | Context named `qa` does not prove it is a test box |
| Compose **project name** (`-p`) | Groups Compose resources per project on a daemon | No data isolation if shared external volumes/networks are used |
| Compose **service** | Workload role like `web`, `db`, `worker` | A service can have multiple replicas or one-off containers |
| Container | Runtime object with `running`/`exited` state | Stopped containers still hold references to volumes and images |
| Named volume | Docker-managed storage region | Not a backup, and not replicated across hosts |
| Image | Artifact used to create containers | Multiple projects can share the same image/tag/digest |
| Build cache | Data accelerating image builds | Does not belong cleanly to any single Compose project |

**Key point:** `docker compose -p cleanup-a-001 down` does not ask the daemon to scan every `exited` container and delete them. Conversely, `docker container prune` **never asks** which Compose folder you stand in or which file you just edited; it applies "stopped container" across the entire Docker daemon.

### Why Do Same-Named Projects on Two Daemons Form Two Separate Stacks?

`cleanup-a-001` on host X and `cleanup-a-001` on host Y are independent resource groups if the two daemons are genuinely separate. However, two contexts named `dev` and `qa` can **point to the same daemon**; then `-p cleanup-a-001` hits the exact same project. Before any data-modifying command, verify **actual daemon + project + resource ownership**, not folder names or shell prompts.

## 2. Cleanup Levels: From Low-Impact to Data-Destroying

In operations jargon, "clean up containers" means at least five distinct things. Never hide these differences behind a vague word like `clean`.

| Goal | Typical Command | Scope | Data / Impact to Watch |
| --- | --- | --- | --- |
| Pause/stop service | `docker compose stop api` | Containers of service in project | Containers, networks, and named volumes remain |
| Restart existing container | `docker compose restart api` | Service in project | Does not apply new YAML/env; may drop in-flight requests |
| Remove stopped service container | `docker compose rm api` | Service in project | Removes container; does not delete named volumes |
| Tear down stack runtime | `docker compose down` | Compose-managed project containers/networks | Named volumes and images usually kept |
| Tear down stack **with volumes** | `docker compose down --volumes` | Project + eligible named/anonymous volumes | **Can wipe DB, upload, and queue data** |
| Tear down stack **with images** | `docker compose down --rmi all` | Project + selected images per option | Affects cache/pulls and can remove shared images |
| Prune stopped containers | `docker container prune` | **Entire daemon** | Stopped containers of other projects can be deleted |
| Prune unused images | `docker image prune` or `-a` | **Entire daemon** | Unreferenced images can be deleted |
| Prune unused networks | `docker network prune` | **Entire daemon** | Unattached networks, even outside current project |
| Prune unused volumes | `docker volume prune`/`--all` | **Entire daemon** | Unreferenced volume data can be lost |
| Prune multiple resource types | `docker system prune` | **Entire daemon** | Removes containers/networks/images/cache; adding `--volumes` raises risk |
| Prune build cache | `docker builder prune`, `docker buildx prune` | Selected builder/cache | Impacts performance and offline builds of other jobs |

For `--all`/`-a` flags across commands, **the meanings are not uniform**. For example, `docker image prune -a` expands from dangling images to all images unreferenced by containers; `docker volume prune --all` (where supported) expands to **named volumes unreferenced by containers**. Never assume `-a` shares identical deletion rules across containers, images, and volumes.

### Command Selection Rule

If your goal is **"stop and tear down Project A, keeping data to start again later"**, use Compose with the exact `-p` and `-f`, **without** `--volumes`. If your goal is **"reclaim storage across the whole Docker Engine because disk is nearly full"**, that is a host-level task requiring an inventory, owners, backup/retention checks, cleanup policy, and separate approval—**never** simply swap `down` for `prune`.

## 3. Understanding Default `docker compose down` Precisely

When invoked with the exact Compose files and project, standard `down` stops and removes:

1. Project service containers managed by Compose per the model/command.
2. Networks created by Compose for the project, including the default network if present.
3. By default, it does not delete declared named volumes or service images.

Example:

```bash
docker compose -p cleanup-a-001 -f compose.yaml down
```

If Project A stores a PostgreSQL database in named volume `cleanup-a-001_db_data`, that volume normally **survives** the command. A subsequent `up` can reuse the data if project name, volume source, and mount target stay unchanged. Nor is `down` a backup operation; a volume sitting on the same daemon can still be lost to disk/host failure or other delete commands.

### Which Containers Are Removed and Which Are Not?

Compose uses project/service metadata on Docker Engine to identify managed containers. A container started with `docker run` lacking matching Compose project metadata **does not become part of the project** merely via a similar name. Conversely, a service container dropped from the current Compose file can become an **orphan** needing intentional handling.

Inspect state first:

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker ps -a --filter "label=com.docker.compose.project=cleanup-a-001"
```

`docker ps -a --filter label=...` queries **across the daemon** by label, returning only containers matching the project label. Labels are useful ownership hints, **not an access-control mechanism or proof that no resources are shared**.

### `down` Does Not Refresh Volumes or Images

It is completely normal after `down` for:

```bash
docker volume ls
docker image ls
```

to still list volumes and images used by the project. They have independent lifecycles. If an anonymous volume survives default `down`, it may not reattach cleanly on the next `up` because it lacks a stable reference name. For critical data, prefer **named volumes or explicitly identified storage** rather than relying on an old container remaining around.

## 4. `down` Flags That Drastically Expand Scope

### `--volumes` / `-v`: Acts Directly on Data

```bash
# SYNTAX EXAMPLE ONLY; never run on stacks holding data to preserve.
docker compose -p cleanup-a-001 -f compose.yaml down --volumes
```

Under Compose semantics, `--volumes` removes **named volumes declared in the Compose project's `volumes` section**, plus eligible **anonymous volumes** attached to containers. It **does not remove `external: true` volumes via `down --volumes`**, yet never treat `external` as armor: host-level commands or Docker-privileged operators can still delete an external volume under the right command.

**If a volume holds PGDATA, uploads, message queues, or test data needed for comparison, `down --volumes` can leave the app booting into an empty database afterward.** Compose never asks table by table whether PostgreSQL data can be discarded.

### `--remove-orphans`: Deletes Containers Absent from the Current Model

```bash
# Only after inventorying orphans of the exact project and file set.
docker compose -p cleanup-a-001 -f compose.yaml \
  down --remove-orphans
```

An orphan is a container carrying the project's label whose service **is no longer defined in the current Compose model**. It may be a deleted/renamed service, or a service declared in an override file you **forgot to pass with `-f`**. Thus `--remove-orphans` stays within the project yet can remove containers you never meant to touch if given the wrong files, profiles, or project name.

**Before running:** inspect `docker compose ps -a`, `docker ps -a --filter label=com.docker.compose.project=...`, the `-f` set, and who owns the orphan container. Never wipe another project's orphans by "guessing names".

### `--rmi local|all`: Images Can Be Shared

```bash
# ILLUSTRATIVE ONLY. May force future deploys to re-pull/rebuild.
docker compose -p cleanup-a-001 -f compose.yaml down --rmi local
docker compose -p cleanup-a-001 -f compose.yaml down --rmi all
```

`--rmi local` asks Compose to remove project images lacking a custom tag per Compose criteria; `--rmi all` targets images used by project/model services. Actual removal depends on Docker Engine: an image referenced by another container may refuse deletion. **Never assume calling `down` on Project A means the image is exclusive property of A**—Project B may share that digest/tag, and deleting it forces B or CI to re-pull later.

### Never Combine Destructive Flags to "Reset Just to Be Sure"

```bash
# ANTI-PATTERN — DO NOT RUN ON SHARED ENVIRONMENTS:
docker compose -p some-project -f compose.yaml \
  down --volumes --rmi all --remove-orphans
```

This combines removing containers/networks with volume data, images, and orphan containers. It can be valid for an **inventoried disposable test project**, yet is dangerous as routine maintenance. Specifically, never use `down -v` to "fix" unhealthy containers, startup races, or image upgrades incompatible with PGDATA.

## 5. `prune` Families Operate at the Docker Daemon Level

`prune` means **garbage-collecting objects matching an unreferenced/unused state** per command rules and Docker version. "Unused" here is a technical status, **not** "nobody needs this data anymore".

### 5.1. `docker container prune`

```bash
# REFERENCE ONLY, DO NOT RUN ON SHARED DAEMONS:
docker container prune
```

This targets **stopped containers** daemon-wide, without distinguishing Project A, B, or `docker run` containers. A migration job with `Exited (0)` may be kept intentionally as test evidence; it still qualifies as stopped for prune. Running containers are normally unaffected.

If a stopped container still mounts a named volume, it holds a **reference to that volume**. Removing the container can turn the volume "unused" per Engine rules, raising the risk that a later volume prune wipes it.

### 5.2. `docker image prune` and `docker image prune -a`

```bash
# REFERENCE ONLY, DO NOT RUN BLINDLY:
docker image prune
docker image prune -a
```

By default, `image prune` targets **dangling images**—untagged images per Engine rules. Adding `-a` expands scope to **all images unreferenced by any container**, including tagged images. A single image may underpin multiple projects; deleting an image unused at this instant can cause network load and downtime on the next restart if the registry is unreachable.

**Image prune does not delete volumes**, yet it can break offline reproducibility if an image existed only in local cache and the registry tag vanished. Record image digests, registries, and rollback artifacts per policy before maintenance.

### 5.3. `docker network prune`

```bash
# REFERENCE ONLY; runs daemon-wide.
docker network prune
```

Deletes **networks unused by containers** per Engine rules, excluding protected system networks. If a team pre-creates an external network outside Compose to link projects, that network may briefly have zero attached containers and be treated as unused. `external: true` in YAML does not exempt it from host-level commands.

Once deleted, any stack referencing `external: true` fails to start until the network is recreated with matching config, subnet, labels, and policies.

### 5.4. `docker volume prune` and `docker volume prune --all`

```bash
# EXTREMELY DATA-SENSITIVE. For reading syntax only:
docker volume prune
docker volume prune --all
```

On Docker CLIs/Engines supporting `--all`, default `volume prune` targets **unused anonymous volumes**, while `--all` expands to **unused named volumes**. Exact flags and behavior vary by Docker version, so inspect `docker volume prune --help` on your target daemon/CLI rather than assuming legacy behavior stays constant.

"Unused" usually hinges on whether **any container references the volume**. A named volume holding the database of a project after `down` may have **zero container references**, even while its data remains a critical asset. Running a prune covering named volumes is a very real path to data loss.

Never make `docker volume prune --all` a default CI step on shared daemons. When retiring a test volume, verify **exact name, project ownership, backups, and active use**, then use a tightly scoped operation managed by the owning team—bearing in mind the data-loss risk if the target is wrong.

### 5.5. `docker system prune`

```bash
# EXAMPLES TO RECOGNIZE SCOPE, DO NOT RUN ON REAL HOSTS:
docker system prune
docker system prune -a
docker system prune -a --volumes
```

`docker system prune` combines multiple daemon-wide sweeps, typically stopped containers, unused networks, dangling images, and unused build cache. `-a` expands to unused images; `--volumes` adds volume pruning per Engine version policy, usually documented for **anonymous volumes** on current Docker releases. Never equate `system prune --volumes` with `volume prune --all`: read `--help` for each command.

**Chained hazard:** System prune can delete stopped containers first, dropping the last references to their volumes. A subsequent standalone volume prune then sees even more "unused" volumes than before, even though retention requirements never changed.

### 5.6. Build Cache Does Not Belong Exclusively to One Project Either

```bash
# HOST/BUILDER-LEVEL COMMANDS; do not execute in lab:
docker builder prune
docker buildx prune
```

BuildKit/buildx cache is shared by the active builder/daemon. Clearing cache frees disk space, yet slows builds for other repos/jobs or breaks them if registries/package mirrors go offline. Some drivers/builders isolate cache from default Docker Engine storage; inspect **the selected builder** and retention policy before cleaning.

## 6. Accidental Deletion Risk Escalates Along the Container → Volume Chain

Trace a named volume holding a database:

```text
   running db container
          │ mounts
          ▼
   named volume data
          │
       compose stop
          ▼
   stopped container still exists
          │ still references volume
          ▼
   compose down / container prune
          │ container removed
          ▼
   named volume still holds data
          │ yet may have zero
          │ container references
          ▼
   volume prune --all (host-level)
          │ if volume qualifies as unused
          ▼
   VOLUME DELETED → data-loss risk
```

This is why **"no container is running" is never proof a volume is safe to delete**. During maintenance, a database may be stopped temporarily; during an image upgrade, the old container may be recreated; after QA finishes, the data volume may still be needed for audit.

| Current State | Container References Volume? | Must Data Be Kept? | Safe to Prune? |
| --- | --- | --- | --- |
| `db` running | Yes | Usually yes | No; prune never replaces backups |
| `db` stopped (`stop`) | Usually yes, if container remains | Possibly yes | Not based solely on stopped state |
| `down` removed container, volume remains | Possibly no | Very likely yes | **No**; rely on ownership/retention |
| CI one-off volume with test marker | Depends whether `--rm` ran | Depends on evidence workflow | Never infer from absent container |
| Disposable volume with approved deletion | Possibly no | No | Delete only in exact scope post-check |

### Named Volumes, Anonymous Volumes, Bind Mounts, and External Volumes

- **Named volumes**: have stable names, usually prefixed by Compose project unless `name:` is fixed. Easy to reuse and vulnerable to host-level volume prune when unreferenced.
- **Anonymous volumes**: auto-named/ID'd by Docker; may outlive container removal depending on commands, yet cannot be cleanly reattached on a fresh `up`. Never use them for critical data.
- **Bind mounts**: data lives in a host directory. Docker volume prune **does not manage host directory contents**, though `rm -rf` from a shell, app writes, or wrong mount paths can still destroy data. `down` does not "back up" bind mounts.
- **External volumes**: Compose uses existing externally managed resources so `down -v` skips them under Compose rules; **host-level prunes, admin actions, and backend retention can still affect them** without separate safeguards.

Putting `volumes: state: external: true` in `compose.yaml` does not make the Engine flag "this volume is production, never delete"; to Docker, it remains a volume with real metadata and lifecycle.

## 7. Preflight Before Any Cleanup: Right Daemon, Right Project, Right Data

Check in order: **daemon → project → containers → networks/volumes/images → data → deletion authority**.

### Step A — Verify Docker Context and Daemon

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}} os={{.OSType}}'
docker compose version
```

With a remote Docker context, `docker compose down` or `docker system prune` executes on the **remote daemon**, not your laptop drive just because you typed it on your laptop. A context named `qa` does not prove it is the QA server; compare endpoint/daemon ID against your approved inventory.

### Step B — Inventory the Exact Project

```bash
docker compose -p cleanup-a-001 -f compose.yaml config --quiet
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker network ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"
```

Compose attaches `com.docker.compose.project` and `com.docker.compose.service` labels to containers, plus corresponding ownership labels to managed networks/volumes. **External and manually created resources may lack Compose labels**, so project filters might omit shared dependencies needing protection.

### Step C — Understand Host-Wide Resources Before Considering Prune

```bash
# Read-only / daemon disk summary.
docker system df
docker system df -v
docker ps -a
docker image ls
docker volume ls
docker network ls
```

`docker system df -v` summarizes storage and reference counts per Engine info; **it is not a dry-run of `docker system prune`** and must not be used as an exact "files to be deleted" list. When disks fill up, OS files, backup dumps, and other VM disks may consume space outside Docker's breakdown.

### Step D — Confirm Data Retention Policy

Before modifying anything:

1. Which volumes hold databases, migrations, uploads, rebuildable caches, or retained test artifacts?
2. Which backups have passed restore tests, and are copies off-host?
3. Are any stopped containers still needed as records/artifacts by another job?
4. Are any image tags/digests required for rollback or offline execution?
5. Does the project rely on external networks/volumes or orphan containers from forgotten overrides?
6. Is the host a shared CI runner, multi-team host, rootless/remote Docker daemon, or shared buildx builder?
7. Could other users/automation be creating containers/volumes while you inventory?

**Never** run a host-level prune just because objects look `unused`. "Unused per Engine" does not mean "deletable per business".

## 8. Lab: Two Projects on One Daemon, Completely Isolated Volumes

We will use **one `compose.yaml` file** and run it twice under **two different project names**, with no published ports, no bind-mounted data, and no real databases:

```text
                        Docker Engine LAB
           ┌────────────────────────────────┐
           │  cleanup-a-001                 │
           │   app ── lab_net               │
           │     └── volume state (A)       │
           │                                │
           │  cleanup-b-001                 │
           │   app ── lab_net               │
           │     └── volume state (B)       │
           │                                │
           │  one-off inspector per project │
           └────────────────────────────────┘

 After down A: A's app/network removed;
 A's volume remains; B's app and volume unchanged.
```

**Prerequisites:** Docker Engine/Compose V2 on a dedicated practice daemon, ability to pull `alpine:3.20`, permissions for test projects, and minor disk space. Never run host-wide purge commands in the lab. These two project names are safe only if **no one else uses them on that daemon**.

### 8.1. Create `compose.yaml`

In a fresh directory, save:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo "APP_RUNNING"
        exec sleep 3600
    volumes:
      - state:/state
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "test -d /state"]
      interval: 5s
      timeout: 2s
      retries: 5

  inspector:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-ec", "cat /state/owner.txt"]
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: volume
        source: state
        target: /state
        read_only: true
    networks:
      - lab_net

networks:
  lab_net: {}

volumes:
  state:
    labels:
      training.purpose: "docker-compose-cleanup-lab"
```

Lab design:

- `app` stays running and turns `healthy` once `/state` mount exists.
- `inspector` is an optional service under profile `tools`; when invoked directly via `run --rm -T inspector`, it reads the marker file from **that project's named volume** without writing.
- No host ports or fixed container names, preventing conflicts between A and B.
- The volume carries label `training.purpose` so learners can practice inventorying; labels are **not** deletion locks and do not replace ownership checks.
- No `external: true` or fixed volume name, since each project needs its own volume.
- The healthcheck checks only the mount path, **not whether the marker was written**; later steps verify contents explicitly.

### 8.2. Preflight Before Launching

```bash
docker context show
docker compose version
docker compose -p cleanup-a-001 -f compose.yaml config --quiet
docker compose -p cleanup-b-001 -f compose.yaml config --quiet
docker compose ls --all
```

Confirm the daemon **is truly a lab**, not a production Docker context. Confirm project names A and B belong to no one else. `config --quiet` confirms YAML validity only, not whether identically named resources on the daemon may be overwritten.

## 9. Lab: Launch A and B and Write Distinct Markers

### Step 1 — Start Both Projects

```bash
docker compose -p cleanup-a-001 -f compose.yaml up -d app
docker compose -p cleanup-b-001 -f compose.yaml up -d app

docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker compose -p cleanup-b-001 -f compose.yaml ps -a
```

After a few healthcheck intervals, `app` in both projects should show `Up (healthy)`. They are **two distinct containers** with separate networks and named volumes, even though both run `alpine:3.20`.

### Step 2 — Write Different Data Into Each Volume

Example commands for Bash/Zsh/WSL2:

```bash
docker compose -p cleanup-a-001 -f compose.yaml exec -T app \
  sh -c 'printf "%s\n" "DATA_OWNED_BY_A" > /state/owner.txt'

docker compose -p cleanup-b-001 -f compose.yaml exec -T app \
  sh -c 'printf "%s\n" "DATA_OWNED_BY_B" > /state/owner.txt'
```

Writing via `exec` confirms each container's attached named volume **exists on the selected daemon**. If running PowerShell and hitting quoting issues with native CLIs, use WSL2/Bash or carefully adjust quoting—never guess host volume paths.

### Step 3 — Read Markers Using the One-Off Inspector

```bash
docker compose -p cleanup-a-001 -f compose.yaml \
  run --rm -T inspector

docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

Expected:

```text
Project A → DATA_OWNED_BY_A
Project B → DATA_OWNED_BY_B
```

These two lines describe **expected values**, not literal Compose prefixes. `run --rm` spawns a **one-off container** to read the file and removes only that container afterward. It **never deletes the named volume**. If `inspector` errors with `No such file`, check the write step and `-p` flags before jumping to delete/recreate.

### Step 4 — Inventory Metadata and Actual Volume Names

```bash
docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-b-001"

docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state

docker compose ls --all
```

By default Compose naming, the two volumes are typically named:

```text
cleanup-a-001_state
cleanup-b-001_state
```

Always read project labels and resource names directly from the live daemon before deleting. Never assume those names apply everywhere if YAML specifies `volumes.name`, `external: true`, or another Compose platform.

### Step 5 — Prove Both Projects Share an Image Yet Never Share a Volume

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -q app
docker compose -p cleanup-b-001 -f compose.yaml ps -q app
docker image inspect alpine:3.20 \
  --format 'image_id={{.Id}}'
```

A and B have distinct container IDs, while both reference the **exact same `alpine:3.20` image ID** on the daemon. Thus **projects get isolated resource groups** while **the image store and build cache remain shared across the daemon**. That is why image pruning lacks clean `-p` owner boundaries.

## 10. Lab: `down` Project A, Confirm A's Volume Survives and B Is Untouched

Run only after confirming both projects are **your own disposable lab projects**.

### Step 1 — Tear Down A's Runtime Without `--volumes`

```bash
docker compose -p cleanup-a-001 -f compose.yaml down
```

Afterward, A's `app` container and managed network are gone. Yet **A's named volume remains intact**.

### Step 2 — Re-Inspect Both A and B

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker compose -p cleanup-b-001 -f compose.yaml ps -a

docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state

docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

Expected:

| Check | After `down A` | Meaning |
| --- | --- | --- |
| A's `ps -a` | No app/runtime containers for A | Project A runtime was torn down |
| `volume inspect cleanup-a-001_state` | Succeeds | Project A's named volume was preserved |
| B's `ps -a` | `app` still running/healthy | Project B was untouched |
| B's inspector | `DATA_OWNED_BY_B` | Project B data remains readable |
| B's volume | Still exists | `down A` never targets B's volume |
| `alpine:3.20` image | Still usable by both projects | `down` does not delete images by default |

**Lesson:** project-scoped `down` **differs** from daemon-wide `prune`. Remember this proof covers **project-managed private volumes**. If two projects point to a shared fixed-name `external volume`, stopping one project can still impact business logic using that shared resource if apps/traffic depend on it, even though Compose does not delete the volume.

### Step 3 — Bring A Back Up and Verify Data Persists

```bash
docker compose -p cleanup-a-001 -f compose.yaml up -d app
docker compose -p cleanup-a-001 -f compose.yaml \
  run --rm -T inspector
```

Expect `DATA_OWNED_BY_A` to still print even though A's old container was removed and recreated. This shows **persistence across `down`/`up` on the same daemon**, not a backup. If the marker vanishes, compare context/project/volume mount—never run host prune to "fix" missing data.

## 11. Optional Lab: Scoped `down --volumes` Deletes A Without Touching B

This step **deletes data**. Execute only if both markers/volumes are **disposable lab data** and you confirmed the Docker daemon shares no real resources.

### Step 1 — Verify Ownership Before Deleting

```bash
docker context show
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state
```

Because A just ran `up` again, A's volume is attached to A's container. Never run deletion if A/B belong to someone else or if A's volume holds data worth keeping.

### Step 2 — Destroy Only A's Volume

```bash
# RUN ONLY FOR DISPOSABLE LAB PROJECT A.
docker compose -p cleanup-a-001 -f compose.yaml down --volumes
```

With A's Compose-managed named volume `state`, this command removes `cleanup-a-001_state` alongside A's runtime. **It does not target Project B's `cleanup-b-001_state`** in this lab.

### Step 3 — Verify A's Data Is Gone While B Remains Intact

```bash
# Expect "No such volume" error for A; this is the intended test outcome.
docker volume inspect cleanup-a-001_state

# Expect success for B.
docker volume inspect cleanup-b-001_state
docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

`docker volume inspect` for A exits non-zero because the volume was **intentionally** removed; skip putting that in a `set -e` CI script if you only want post-delete observation. For B, the marker must still read `DATA_OWNED_BY_B`.

### Step 4 — Clean Up Project B When Truly Finished with the Lab

If B is also a disposable lab project approved for teardown:

```bash
docker compose -p cleanup-b-001 -f compose.yaml down
```

This keeps B's volume. If you also want to remove **lab B's data**, treat it as an independent decision after checking ownership/retention rather than assuming finishing a lesson means wiping every volume. You may run `down --volumes` once verified strictly lab-owned, or delete the exact named volume via an approved procedure. **Never run `docker volume prune --all` just to delete B's single volume.**

## 12. No Universal "Prune Dry-Run": Build Your Own Candidate List

Many expect `docker system prune --dry-run` to list exactly what will be deleted. **No unified, reliable dry-run flag exists across common Docker CLI prune commands.** `docker system df -v`, `docker ps -a`, `docker volume ls`, and `docker image ls` are inventory tools, not a guarantee of the exact items a prune command will delete.

### Read-Only Inventory Before Touching Host-Level Commands

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}}'

docker system df -v
docker ps -a
docker image ls
docker volume ls
docker network ls
docker buildx ls
```

`docker buildx ls` lists builders when the buildx plugin is available; seeing a `default` builder does not mean every team's build cache sits in one place. Remote/custom-driver builders follow separate cache lifecycles.

### Docker Prune Has Filters, Yet Filters Are Not Security Guardrails

Many prune commands accept criteria such as `until` or `label`; exact support depends on **each subcommand and Docker version**. Read:

```bash
docker container prune --help
docker image prune --help
docker network prune --help
docker volume prune --help
docker system prune --help
docker builder prune --help
```

There is no guarantee a `label=com.docker.compose.project=A` filter applies uniformly across containers, images, networks, volumes, and build cache. Many images/build caches **carry no project label**. Labels can also be misapplied or duplicated, and "unused" status can shift **between inventory and execution** while other CI jobs start and stop containers.

### Why Is `--force` Dangerous in Automation?

`docker system prune -f` or `docker volume prune -f` skips interactive confirmation prompts. It **does not narrow scope**, perform backups, verify owners, or guarantee "clean only the current job". In CI, scripts passing `-f` destroy data faster by removing the last human pause to spot a wrong daemon/project.

**Recommendation:** When solving disk exhaustion on shared daemons, find the root cause, schedule a maintenance window, coordinate owners, record exact inventories/backups/targets, and execute controlled cleanup. Better yet, use **ephemeral test runners/daemons** where tearing down **the entire test VM** is safe per policy instead of running blind host prunes on multi-workload daemons.

## 13. Exceptions Where Even "Scoped Cleanup" Can Affect Beyond the Project

`docker compose down` bounds **Compose-managed containers and networks by project**, yet business impact can ripple further if shared resources exist.

### External Volumes and Networks

```yaml
# ILLUSTRATIVE SNIPPET: not a complete lab.
services:
  app:
    image: alpine:3.20
    volumes:
      - shared_data:/data
    networks:
      - shared_net

volumes:
  shared_data:
    external: true

networks:
  shared_net:
    external: true
```

When two projects share `shared_data` or `shared_net`, they share a dependency. `down -v` does not delete external volumes per Compose semantics, yet applications in one project can **modify/delete files inside the shared volume**. Conversely, host-level `docker volume prune --all` or `network prune` can touch external resources if unreferenced at prune time.

### Fixed Names and Overridden Project Names

Fixed `container_name` or `volumes.name` can create collisions and unclear co-ownership. `COMPOSE_PROJECT_NAME`, top-level `name:`, `-p`, and working directory all govern project naming per Compose precedence. **Passing `-p` explicitly** and inspecting config/project labels reduces confusion, while still requiring Docker context verification.

### Override Files, Profiles, and Orphans

A real stack might start with:

```bash
docker compose \
  -p business-dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d
```

If during cleanup you **forget `-f compose.dev.yaml`**, the effective model differs from what ran. A service defined only in the override becomes an orphan; `--remove-orphans` can delete a container another developer actively needs. Never rely on a teammate's shell `COMPOSE_FILE` to decide deletions without verifying the active config.

### Remote Docker Daemons and Shared Privileges

Two developers with contexts `qa-1` and `qa-2` can point to the exact same Docker daemon. One person's `docker system prune` sees **the same images/cache/volumes** as everyone else. Shared access to a Docker daemon carries vast privilege; organizations should scope runners/credentials per environment, audit actions, and isolate production from CI tests to prevent accidental cleanup disasters.

## 14. CI: Project-Scoped Cleanup, Never Daemon-Wide Prune

CI often needs post-test cleanup while preserving logs and data artifacts on failure. A safe ordered workflow:

1. **Choose a dedicated test daemon**, verifying Docker context/endpoint/daemon ID against an approved inventory—never a production context.
2. **Assign a unique per-job project name** allowing only safe characters; never build project/volume names from untrusted PR input.
3. **Pass the exact Compose files/profiles** without changing project names mid-job.
4. **Run tests and capture exit codes** per step; `ps` returning 0 never proves containers are healthy or tests passed.
5. **Collect evidence before cleanup:** `ps -a`, `logs --timestamps`, test/SQL outputs, and artifacts; redact passwords/secrets.
6. **Decide volume retention:** back up/export migration/test data needed for debugging per retention; never delete before artifacts save cleanly.
7. **Clean up only that project:** `docker compose -p ... -f ... down` per policy; pass `--volumes` only when all job data is disposable and approved.
8. **Never run host prune** after every job on shared CI daemons. Handle capacity cleanup in a dedicated maintenance job with host-level policies and audits.

### Example Guard Against Picking the Wrong Project or Daemon

On a trusted Bash CI runner, given `EXPECTED_DAEMON_ID` from secure inventory and CI-provided `CI_RUN_SLUG`:

```bash
set -eu

: "${EXPECTED_DAEMON_ID:?missing expected daemon ID}"
: "${CI_RUN_SLUG:?missing CI run slug}"

case "$CI_RUN_SLUG" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid CI_RUN_SLUG" >&2
    exit 21
    ;;
esac

actual_id="$(docker info --format '{{.ID}}')"
if [ -z "$actual_id" ] || [ "$actual_id" != "$EXPECTED_DAEMON_ID" ]; then
  echo "REFUSE: Docker daemon does not match approved test host" >&2
  exit 22
fi

project="ci-$CI_RUN_SLUG"
printf 'Verified daemon; project=%s\n' "$project"

docker compose -p "$project" -f compose.yaml config --quiet
docker compose -p "$project" -f compose.yaml ps -a
```

**This is an inspection/verification guard; it does not run `down` itself.** Real scripts must protect the source of `EXPECTED_DAEMON_ID` and project ownership rather than reading expected IDs from the suspect daemon in the same job. Also restrict unapproved `DOCKER_HOST`/`DOCKER_CONTEXT` overrides; pass explicit `docker --context <approved-context>` everywhere if policy mandates. Against an untrusted daemon, daemon ID is a technical check rather than a cryptographic certificate.

### What Traps Can Shell `trap` Cleanups Hit?

In Bash, `trap ... EXIT` helps clean up failed jobs, yet:

- Cleaning up before capturing logs/backups erases incident evidence.
- If `project` becomes empty or changes, cleanup may target the wrong project.
- Passing `--volumes` when DB tests need state preservation wipes records right when CI fails.
- Putting `docker system prune -af --volumes` inside a trap widens scope to the entire daemon, not just the job.
- If the Docker daemon disconnects, `trap` cannot guarantee cleanup succeeds; use an isolated runner's TTL/reaper keyed by ownership.

Therefore structure CI as **evidence collection → target verification → scoped cleanup**, treating runner/daemon isolation as stronger protection than any Bash line.

## 15. Reclaiming Space Safely: Diagnose the Cause Before Deleting

When a Docker host runs low on disk, match the response to **which resource grew**:

| Symptom | Proper Check | What Not to Do Immediately |
| --- | --- | --- |
| Image store surged after many builds | `docker system df -v`, image IDs/digests, registry/cache policy | `docker image prune -a` before checking offline rollback images |
| Build cache consuming space | `docker buildx ls`, active builder, cache policy | `docker builder prune -af` on shared builders |
| Stopped containers accumulating | `docker ps -a`, labels/owners, one-off jobs | `docker container prune -f` across entire CI host |
| Many named volumes | `docker volume ls`, inspect labels/mounts, backup inventory | `docker volume prune --all -f` |
| Unattached networks | `docker network ls`, inspect networks and external dependencies | `docker network prune -f` |
| PostgreSQL volume growing | DB size, WAL retention, backup policy, disk/inodes | Deleting files inside volume or `down --volumes` |
| Container logs filling disk | Logging driver, log rotation, log retention | Randomly deleting files inside Docker data-root |
| Host filesystem full outside Docker | Authorized OS/disk/FS inventory tools | Assuming `docker system prune` fixes everything |

Items Docker calls "reclaimable" are technical reference estimates, **not a guarantee deletion loses no business value**. Right after upgrading PostgreSQL, a named volume holding old data for rollback looks unattached once the old container is gone—deleting it then destroys your fallback path.

### Minimum Retention Policies to Maintain

- **Critical databases/volumes:** govern via tested backups/restores, retention, and RPO/RTO—never Compose `down`.
- **Rollback images:** keep digests and valid registry/cache access rather than hoping tags won't change.
- **Test artifacts:** define viewers/deleters, TTLs, and protection for sensitive test data.
- **Build cache:** enforce quotas and dedicated builder eviction policies rather than ad hoc host prunes.
- **Shared resources:** assign owners, document purpose, and schedule cleanup notified to all teams.

## 16. Post-Cleanup/Post-Prune Incident Matrix

| Symptom | Possible Cause | Investigation / Remediation |
| --- | --- | --- |
| Volume still present after `compose down` | Named volumes preserved by default | Normal behavior; check volume ownership, do not prune |
| `compose up` sees an "empty" database | Changed project name, Docker context, volume source, or deleted volume | Stop writes, inspect mounts/volumes, locate backups; never reset further |
| Tables/PGDATA vanished after `down --volumes` | Project named volume was deleted | Activate restore runbook; never expect `docker start` to recover it |
| Project B lost stopped test containers after cleaning A | Ran host-level `container prune` or `system prune` | Review audits/labels and prune output; separate scoped from host commands |
| Recently used image gone after prune | Unreferenced image hit by `image prune -a` | Re-pull/rebuild from trusted digest/registry; check rollback artifacts |
| CI builds turn very slow post-maintenance | Build cache pruned | Review builder policy, cache import/export, avoid global clears |
| External network vanished | Unused network deleted by host prune despite `external` in YAML | Recreate per admin config, verify subnets/security; never guess IPs |
| Volume "unused" yet holds critical data | Referencing container was removed via `down`/rm before retention expired | Protect volume via inventory; never run `volume prune --all` |
| `volume prune` skips container-mounted volume | Reference still exists | Normal; never stop/remove containers just to force volume unused |
| `down --remove-orphans` removed unexpected service | Missing override file or mismatched project name | Check labels and exact Compose file set; restore per runbook |
| `down --rmi all` breaks pull on next deploy | Image deleted while registry unavailable | Use approved digest/registry mirror; prepare rollback |
| `docker system df -v` shows high reclaimable yet prune frees little | Estimates/refs/cache differ from prune scope | Inventory per category; stop blindly repeating `prune -f` |
| A and B volumes/containers mixed | Shared project name/context or fixed `volumes.name` | Check daemon ID, project labels, mounts, external resources |
| Cleanup script accidentally targeted production | `DOCKER_CONTEXT`/`DOCKER_HOST` override or mislabeled `qa` | Halt immediately, record audit trail, trigger incident response |
| `docker system prune` exits 0 yet app fails afterward | Supporting image/cache/network/container removed | Inspect logs, networks, missing artifacts; never equate exit 0 with "zero impact" |

### Procedure When Accidental Data Deletion Is Suspected

1. **Halt further writes/deletions**; run no more prunes and never initialize a fresh DB on the same volume name just "to test".
2. **Record daemon/context, project, timestamps, exact command run, and output** without placing secrets in public logs.
3. **Inspect remaining metadata** (containers, volumes, mounts, backup service logs) within granted permissions; never edit Docker data-root directly.
4. **Notify owner/incident response** if live data or SLAs are impacted.
5. **Restore from verified backups** or specialized storage workflows; verify schemas/data/transactions before reopening traffic.
6. **Tighten guards/retention/permissions/runner isolation** post-incident. A volume being unreferenced is never sufficient grounds to skip ownership verification.

## 17. Checklist and Self-Check Questions

- [ ] Understand `docker compose down` targets one project on the selected daemon, whereas `docker * prune` operates daemon/builder-wide.
- [ ] Verified **Docker context, daemon identity, project name, and `-f` file set** prior to cleanup.
- [ ] Never confuse `stop`, `restart`, `rm`, `down`, and `down --volumes`.
- [ ] Know default `down` keeps **named volumes** and images, and is not a backup.
- [ ] Know `down --volumes` can destroy persistent project data.
- [ ] Know `down --remove-orphans` risks deleting services if an override file/service is omitted.
- [ ] Know `down --rmi local|all` can disrupt image caches and redeployment.
- [ ] Distinguish `container prune`, `image prune [-a]`, `network prune`, `volume prune [--all]`, `system prune`, and `builder/buildx prune`.
- [ ] Never treat `reclaimable`, `unused`, or `dangling` as business authorization to delete.
- [ ] Know removing a stopped container can turn its previously referenced volume into unused.
- [ ] Recognize an unreferenced named volume can still contain critical data.
- [ ] Know `external: true` does not grant immunity against host-level commands.
- [ ] Never use host-wide prunes as default cleanup on shared CI runners.
- [ ] Use labels/inspect for inventorying, never as access control or a dry-run substitute.
- [ ] Secure tested backup/restore, retention, and RPO/RTO before deleting stateful volumes.
- [ ] Never manually delete files inside Docker data-root to relieve disk pressure.
- [ ] On incidents, stop mutations and preserve evidence before restoring or restarting Compose.

**Q1:** Project A ran `down`; PostgreSQL volume A still exists with no attached container. Is `docker volume prune --all` on a shared daemon guaranteed safe? **No.** Volume A may qualify as unused and be deleted even though it holds recoverable data.

**Q2:** How do `docker compose -p A down` and `docker container prune` differ? **The first targets Project A's runtime** per the Compose model; the second sweeps eligible stopped containers across the **entire daemon**.

**Q3:** Does `docker compose down --volumes` delete external named volumes by default? **Not under Compose `down` semantics**; yet external volumes can still be affected by other Docker-daemon-level commands/permissions.

**Q4:** A `migrate` job container is `Exited (0)` and kept for forensics. Can `docker container prune` delete it? **Yes.** Exit code 0 does not exempt it from being treated as a stopped container.

**Q5:** After Project A runs `down`, Project B keeps running while both A and B use `alpine:3.20`. Should you run `docker image prune -a` to "delete A's image"? **No.** Images are shared artifacts; image prune checks container references daemon-wide, not exclusively Project A.

**Q6:** What can happen if `--remove-orphans` runs while omitting `compose.dev.yaml`? **Containers for services defined only in the override can be treated as orphans and removed** if they share the project.

**Q7:** Is `docker system df -v` an exact dry-run for `docker system prune -a --volumes`? **No.** It reports storage statistics; actual prune behavior depends on command, flags, version, and live reference state at execution time.

**Q8:** Why can `docker volume prune --all` become more dangerous right after `container prune`? **Stopped containers being removed might hold the last references to named volumes**, marking those volumes unused in Docker even while their data remains critical.

**Q9:** A project uses `external: true` for a shared network. Does `docker network prune` automatically know to keep that network forever because it is external? **No.** Host prune evaluates networks at Engine level; enforce daemon-level ownership and policies.

**Q10:** Should CI put `docker system prune -af --volumes` inside `trap EXIT` to keep runners clean? **Not on shared daemons.** That command has host-wide scope; use unique project names, collect logs/artifacts, and run project-scoped cleanup.

**Q11:** In the lab, two projects run on the **same daemon** with logical volume name `state`. Do they share the same named volume by default? **No.** Compose normally creates `cleanup-a-001_state` and `cleanup-b-001_state`. Fixed `name:` or external volumes would change that and require separate evaluation.

**Q12:** Disk is nearly full and `docker system df -v` shows large cache. Should you delete PGDATA for quick space? **No.** Identify the real disk consumer, retention rules, and safe cleanup targets; backups and persistent data are never arbitrary cache to wipe.

**Conclusion:** In Docker Compose, **cleaning up a single project** and **pruning on a Docker host** operate at two distinct levels. `docker compose down` tears down a project's runtime while normally keeping named volumes, whereas `container/image/network/volume/system/builder prune` commands can impact **many other projects and workloads on the same daemon**. In particular, a volume holding critical data can look unused to the Engine once its container stops or is removed. To maintain stacks safely, verify daemon and project, inventory labels and mounts, protect backups and retention, pick the smallest command satisfying your goal, and **never replace project-scoped cleanup with host-wide prune just for speed**.
