# Assessing Impact Before Using `prune` Commands

A full Docker Engine disk does not mean every object taking up space is **trash safe to delete**. A stopped container may hold logs and files residing solely in its writable layer needed for incident investigation. An image unused by any container may be a pre-staged rollback artifact. A named volume attached to no container may contain a critical database from a temporarily stopped environment. Build cache may allow CI to build in minutes instead of re-downloading and recompiling for hours.

The `docker ... prune` command family cleans **resources Docker identifies as unreferenced or unused according to each type's own rules**. They **do not know the business value** of data, log retention requirements, rollback plans, or organizational recovery commitments. Thus, "unused/dangling" is only a **technical criterion for consideration**, never authorization to delete.

This lesson belongs to the **Docker Engine Operations** chapter of the Docker module. Learners will compare `container prune`, `image prune`, `network prune`, `volume prune`, `system prune`, `builder prune`, and `buildx prune`; determine impact scopes before deletion; inventory via read-only commands; analyze interactions across multiple resource types; and design safe cleanup workflows for Docker Compose/BuildKit/CI.

> **Safety rule for this lesson:** Never run any `prune` command on a shared Docker host or one holding critical data just to practice. The `prune` command snippets in this lesson are **syntax for risk analysis**, not execution instructions. The primary hands-on lab uses read-only operations or self-created resources with dedicated names; if testing bulk deletion at all, do so only on a **disposable single-use Docker Engine/VM** with explicit authorization.

## 1. Before Cleaning Up: Define Targets and Trust Boundaries

A request to "clean Docker to reclaim 20 GB" requires at least five answers:

1. **Which machine?** Is the Docker CLI pointing to a local Docker Engine, a Docker Desktop Linux VM, a remote machine, or a shared CI builder?
2. **Which disk is full?** The daemon's disk, a separate BuildKit builder's disk, the filesystem holding volumes, or the Docker Desktop VM disk image?
3. **Which resource is consuming space?** Stopped containers, infrequently used images, build cache, local volumes, or log files?
4. **Who could be affected?** Compose projects, staging environments, CI, rollback images, database volumes, owners of external networks, and currently running jobs?
5. **Is there a verified recovery path?** Can images be re-pulled by exact digest? Are volumes backed up and restore-tested? Are logs shipped centrally? Are private dependencies still available?

```mermaid
flowchart TD
    A["Disk pressure / Docker cleanup request"] --> B["Confirm Docker context/daemon/builder"]
    B --> C["Measure docker system df -v<br/>buildx du, resource inventory"]
    C --> D{"Any containers, volumes, or<br/>artifacts worth keeping?"}
    D -->|"Yes / unknown"| E["STOP: verify owner, backups,<br/>logs, rollback, and dependencies"]
    D -->|"Classified"| F["Choose the narrowest prune<br/>by type and scope"]
    F --> G["Review candidates, labels/time,<br/>races with running jobs"]
    G --> H{"Approved, with rollback?"}
    H -->|"Not yet"| E
    H -->|"Yes"| I["Execute in maintenance window<br/>and record audit trail"]
    I --> J["Measure space, run tests,<br/>and document outcome"]
```

**The default path should be observe → classify → scoped cleanup → verify**, rather than typing `docker system prune -a --volumes -f` the moment a disk alert fires.

## 2. Distinguishing "unused", "dangling", "stopped", and "reclaimable"

Terms in the Docker CLI do not mean the same thing across every resource group:

| Term | Typical technical meaning | Dangerous misconception |
| --- | --- | --- |
| **Stopped container** | Container is not running, yet the container object still exists | "Not running means no logs or data worth keeping" |
| **Dangling image** | Image layer/tag record without a referenced name/tag per image store rules | "Every dangling image definitely has zero investigative value" |
| **Unused image** | Referenced by zero **existing** containers, including stopped containers | "Not currently running means no need to keep it for rollback" |
| **Unused network** | Network with zero participating endpoints/containers per prune criteria | "No endpoints means this network belongs to no system" |
| **Unused volume** | Referenced by **no existing container at all** | "Unattached means the volume is empty or backed up" |
| **Unused build cache** | Build cache records no longer treated as active/retained by builder policy | "Clearing cache has no performance or private-artifact impact" |
| **Reclaimable** | Space Docker estimates can be reclaimed under that object's accounting | "After pruning, that exact number of GB will appear free on the host disk" |

**Especially for volumes:** A **stopped yet still-existing** container can still reference a volume. Cleaning containers first can flip that volume from "referenced" to "unused," making it eligible for deletion in the next volume prune.

**Especially for images:** A stopped container can also keep an image referenced. If that container is pruned, its image can become eligible for `image prune -a`, even if it was intentionally kept as a rollback version.

## 3. Map of `prune` Commands and Real Scopes

| Command | Deleted by default | When scope is expanded | What must be checked first |
| --- | --- | --- | --- |
| `docker container prune` | Stopped containers on the **connected daemon** | `--filter until=...`, `label=...` select subsets | Container logs, writable layers, debugging state, owners |
| `docker image prune` | Dangling images | `-a` removes **all images unreferenced by existing containers**, including tagged | Rollback/offline images, re-pull/rebuild capability, digests |
| `docker network prune` | Networks with zero participating containers, excluding built-in non-prunable defaults | Time/label filters | Pre-created networks for deployments or Compose external networks |
| `docker volume prune` | **Anonymous local volumes** unreferenced by any container | `-a / --all` includes **unused named volumes** (API 1.42+) | Databases/uploads, backup/restore, external volumes |
| `docker system prune` | Stopped containers, unused networks, dangling images, unused build cache | `-a` widens images; `--volumes` adds **unused anonymous volumes** | Multiple resource types affected in one pass |
| `docker builder prune` | Build cache per default builder/backend | `-a`, `--keep-storage`, filters | CI performance, cache mounts, who the builder serves |
| `docker buildx prune` | Cache of the **selected builder** | `-a` includes frontend/internal images; type/age/space filters | Driver/builder, shared cache, dependencies, and active builds |

The `-a` flags **do not mean the same thing across commands**: on `image prune` it adds unused tagged images; on `volume prune` it adds unused named volumes; and on `buildx prune` it allows deleting internal/frontend images as well. Always check `--help` and version docs for the **exact command**.

### 3.1. Prune Has No Universal Preview Mode

The Docker CLI prune commands covered here **do not have a single universal `--dry-run` that guarantees an exact list of everything about to be deleted without deleting anything**. `docker system df -v`, `docker ps -a`, `docker image ls`, and `docker volume ls` help **estimate/inventory**, rather than providing an atomic transactional preview of prune outcomes.

Between inventory and running prune, CI or another process can create, delete, attach, or detach resources. There is a **race condition** between your reviewed candidate list and the live state when the command executes.

## 4. `container prune`: Why Do "Stopped Containers" Still Have Value?

Syntax for recognition:

```text
docker container prune
docker container prune --filter "until=24h"
docker container prune --filter "label=cleanup-approved=true"
```

These are **syntax examples; DO NOT run by default**. `docker container prune` can remove stopped containers across the entire daemon, not just containers in your current directory or Compose project.

### 4.1. What Is Commonly Lost When Removing a Container

- The container's **writable layer**: files/logs/caches stored inside the container filesystem without a volume/bind mount.
- **Container metadata**, ID, certain `inspect` fields, restart history/status, and network endpoints.
- **Docker-managed container logs** may no longer be readable via `docker logs CONTAINER_ID`; external log backends have their own retention.
- **Ability to `docker start` the old container**. Once removed, it must be recreated with `docker run` or `docker compose up`.
- **References to images and volumes** may disappear, making them candidates for other prune commands.

`container prune` **is not equivalent to deleting data inside every named volume**: named volumes usually survive separately. However, data stored only in the writable layer may be unrecoverable if not backed up.

### 4.2. The `until` Filter Is Easy to Misread

Per Docker CLI, `docker container prune --filter "until=24h"` evaluates **when the container was created**, **not** "stopped for at least 24 hours." A container created a month ago that crashed a few minutes ago **still matches the age condition**.

Therefore, **never use `until=24h` as the sole criterion** for a policy of "delete only containers stopped for over 24 hours." For post-incident retention, inspect status/timestamps separately via an operations-controlled workflow.

### 4.3. Non-Destructive Inspection

```bash
docker context show
docker container ls -a
docker container ls -a --filter status=exited

# Compose containers for a specific project (replace project name).
docker ps -a --filter label=com.docker.compose.project=review-app

# Pick an owner-verified ID to inspect mounts and timestamps.
docker inspect --format \
  'name={{.Name}} created={{.Created}} status={{.State.Status}} image={{.Image}}' \
  CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

**Note:** `status=exited` is only one status group; `created` or other states may follow distinct rules. `docker ps` output is not an absolute preview of all container prune candidates. Never post secrets from `docker inspect` or logs to public channels.

## 5. `image prune`: Distinguishing `dangling` from `unused`

Two commonly seen commands:

```text
docker image prune
docker image prune -a
```

**Deciding question:** On the current Docker daemon, is this image referenced by any **existing container**? Docker does not automatically know an image is a **standby rollback version**.

| Image scenario | `image prune` | `image prune -a` | Why? |
| --- | --- | --- | --- |
| Dangling image, no container reference | Eligible for deletion | Eligible for deletion | No tag or container retaining it |
| Tagged image `api:rollback-v2`, no container reference | Usually kept | **Eligible for deletion** | `-a` expands to unused tagged images |
| Image referenced by a running container | Kept | Kept | Active container reference exists |
| Image referenced by a stopped container | Kept | Kept **while container exists** | Stopped container still holds a reference |
| Image just lost its reference via `container prune` | Depends on image/tag | Eligible for deletion | Outcome depends on operation order |

Images can share layers. Removing one tag/image does not equal freeing its full virtual size: layers used by other images are not reclaimed. Conversely, a local image with zero containers may be critical when the registry is down or deployments cannot access the network.

### 5.1. Inventory Images Before Deleting

```bash
docker image ls -a
docker image ls --filter dangling=true
docker system df -v

# Pick a specific image and inspect tags/digests.
docker image inspect IMAGE_ID

# Existing containers using images can be inspected via docker ps -a.
docker ps -a --no-trunc
```

If the goal is freeing old images, **evaluate your rollback plan** before running `image prune -a`: pin digests in manifests/registries, verify pull permissions, network egress, image signatures/provenance, and recovery time.

Never assume `docker pull repo:tag` tomorrow is guaranteed to fetch the **exact same bytes** as today; tags are mutable. Use digests or verified official artifacts.

## 6. `volume prune`: The Highest-Risk Zone for Data Loss

Docker volumes are designed to exist independently of containers. A named volume can hold a PostgreSQL database, user uploads, queue state, or customer data even if the container using it was removed weeks ago.

Per current Docker CLI:

```text
docker volume prune          # Only unused anonymous local volumes (default)
docker volume prune --all    # Also includes unused named local volumes (API 1.42+)
```

**"Unused" here means referenced by no existing container**, not that the volume is empty, worthless, unnamed, or outside a paused project.

| Volume | Container reference? | `volume prune` | `volume prune --all` |
| --- | --- | --- | --- |
| Anonymous volume unreferenced by any container | No | **Eligible for deletion** | **Eligible for deletion** |
| Named volume `project_db-data`, unreferenced | No | Kept by default | **Eligible for deletion** |
| Named volume referenced by a **stopped** container | Yes | Kept | Kept |
| Volume referenced by a running container | Yes | Kept | Kept |
| Volume declared `external: true` in Compose, unreferenced | No | Depends on anonymous/named type | **Not protected by Compose from Engine-wide `docker volume prune --all`** |

**An `external` volume is a Compose ownership exception, not a shield against daemon-wide volume pruning.** The fact that `docker compose down` leaves an external volume intact **does not prove** `docker volume prune --all` will spare it once no container references it.

### 6.1. Cascading Chain Risk

```mermaid
flowchart LR
    C["Stopped db container<br/>still holds reference"] --> V["Named volume db-data<br/>holds critical data"]
    C -->|"container prune"| D["Container removed"]
    D --> U["Volume loses reference"]
    U -->|"volume prune --all"| X["Volume can be deleted<br/>no Undo"]
    V -. "Without backup -> data loss" .-> X
```

This is especially dangerous when one scheduled job runs `container prune` periodically and another runs `volume prune --all`. **Each job looks like "cleaning unused resources," yet their combination destroys data.**

### 6.2. Inventory and Protect Volumes

```bash
docker volume ls
docker volume ls --filter dangling=true
docker system df -v

# Pick only known volumes; do not print sensitive data.
docker volume inspect project_db-data

# Check project containers, including stopped ones.
docker ps -a --filter label=com.docker.compose.project=project
```

`docker volume ls --filter dangling=true` is a **way to find candidates with no container reference**, not proof they are safe to delete.

Before considering deleting a named volume, verify: owner, related systems, whether data/backups have value, retention policy, verified snapshots, restore tests, and confirmation that no workload is about to reattach it. Looking at `Mountpoint` alone is never enough to declare contents safe to delete.

**Never use `--force` to skip evaluation:** `-f` only skips the interactive prompt; it does not make the command any safer.

## 7. `network prune`: "No Endpoints" Does Not Mean Unowned

```text
docker network prune
docker network prune --filter "until=24h"
docker network prune --filter "label=cleanup-approved=true"
```

Docker removes networks no longer used by containers per engine rules—primarily user-defined networks—while built-in default networks are not deleted by this prune command.

A `backend_shared` network may be pre-created by an operator **beforehand** so two Compose projects can attach to it. If both projects are `down`, that network temporarily has zero endpoints. **`docker network prune` can delete it**, even though the Compose files still declare:

```yaml
networks:
  shared:
    external: true
    name: backend_shared
```

The next `docker compose up` will fail because the external network no longer exists; Compose will not auto-create it because `external: true` declares it externally managed.

### 7.1. Inspect Networks and Labels First

```bash
docker network ls
docker network inspect backend_shared
docker network ls --filter label=com.docker.compose.project=project
```

Not every operationally important network carries full labels. An external network or one created by a script/provisioner may **lack Compose project labels**. Check infrastructure docs, owners, and ability to recreate the network with the exact same subnet/driver/options.

**Pruning a network can sever connectivity for an upcoming deployment** and disrupt attach/firewall workflows, even if it does not directly erase database bytes.

## 8. `system prune`: One Command Affecting Multiple Resource Types

Some online guides recommend:

```text
docker system prune
docker system prune -a
docker system prune --volumes
docker system prune -a --volumes -f
```

These are **four different scope levels**, not synonymous commands.

| Command | Scope per current Docker Docs |
| --- | --- |
| `system prune` | Stopped containers, unused networks, dangling images, unused build cache |
| `system prune -a` | Above **plus unused tagged images** with no container reference |
| `system prune --volumes` | Default **plus unused anonymous volumes** |
| `system prune -a --volumes` | Combines the groups above; large simultaneous blast radius, easy to miss cross-resource dependencies |
| Adding `-f` | **Only skips confirmation**; does not narrow targets |

**Key point:** `docker system prune --volumes` **does not share the same scope as** `docker volume prune --all`. Per Docker Docs, `system prune --volumes` targets unused **anonymous** volumes, whereas `volume prune --all` can also delete unreferenced **named volumes**.

`system prune` also cleans **BuildKit cache**, including eligible cache mounts created with `RUN --mount=type=cache`. Thus a command thought to clean only containers/images can slow CI compilation significantly.

### 8.1. System Prune Has No Project Scope

`docker system prune` operates on the **selected daemon**; it does not know which directory you just `cd`ed into or which Compose project you meant to clean. Your Docker context may point to:

- A local Linux Docker Engine.
- A Docker Desktop daemon inside a Linux VM.
- A remote Docker Engine over SSH/TCP/TLS.
- A shared runner host serving multiple pipelines or teams.

Never treat the interactive `"Are you sure?"` prompt as a full inventory of owner-approved resources. The prompt only summarizes resource **categories**; it cannot verify whether data is backed up or images are part of a rollback plan.

### 8.2. Age/Label Filters on `system prune` Still Require Scope Checks

Syntax examples:

```text
docker system prune --filter "until=24h"
docker system prune --filter "label=cleanup-approved=true"
```

Per `system prune` documentation, `until` applies to containers, images, and networks per their respective timestamps; **it cannot be assumed to act as a uniform time rule for named volumes and all build cache types**. `label` also depends on each resource carrying labels and supporting the filter.

**Never use a "reasonable-looking" filter on `system prune` as proof that every deleted object belongs to one project.** Prefer resource-specific classification first, with dedicated permissions and approvals for data.

## 9. `builder prune` and `buildx prune`: Cache Is an Operational Asset

BuildKit cache can include source contexts, `RUN` results, compiler layers, artifact downloads, and cache mounts for Maven/Gradle/npm/apt. Clearing cache can spike network egress, CI duration, private registry load, and image rebuild recovery time.

### 9.1. `docker builder prune`

```text
docker builder prune
docker builder prune -a
docker builder prune --filter "until=24h"
docker builder prune --keep-storage 20GB
```

`docker builder prune` targets build cache; `-a` removes **all unused build cache**, not just dangling cache records under this builder mechanism. `--keep-storage` sets a retention target per available options—**not a mechanism for pinning specific files flagged by ops**.

### 9.2. `docker buildx prune`

```text
docker buildx ls
docker buildx du

# Syntax reading only; DO NOT run delete commands without approval.
docker buildx prune --filter "until=24h"
docker buildx prune --filter "type=source.local"
docker buildx prune --max-used-space 20GB
docker buildx prune -a
```

`docker buildx prune` acts on the cache of the **selected builder**. Docker Buildx can manage multiple builders using `docker`, `docker-container`, or other drivers. Always verify which builder is active before measuring or pruning.

In Buildx:

- `-a / --all` additionally allows deleting **internal/frontend images** such as artifacts supporting Dockerfile frontends.
- `--filter until=24h` evaluates BuildKit cache records by **usage age**, unlike `container prune until` which uses creation time.
- `--max-used-space`, `--min-free-space`, and `--reserved-space` throttle disk consumption; exact GC mechanics depend on the builder driver.
- `--filter "type=exec.cachemount"` targets cache mounts; these may hold private dependencies/metadata valuable to other builds.

**Caution:** `docker system df -v` covers only the daemon. A `docker-container` or remote BuildKit builder has its own storage/cache scope; combine `docker buildx ls`, `docker buildx du`, and knowledge of where the builder stores data to know which disk actually gets freed.

### 9.3. Garbage Collection Is Usually Better Than Aggressive Cron Prunes

BuildKit supports **garbage collection policies** based on cache age/size and `reservedSpace`, `maxUsedSpace`, and `minFreeSpace` thresholds on supported builder versions/drivers. Many setups ship with default GC.

Instead of running `buildx prune -a -f` after every CI job:

1. Separate untrusted branch/PR builders from release builders.
2. Cap cache size and age according to real build volume.
3. Protect caches holding internal dependencies with appropriate permissions.
4. Track cache hit rates, build durations, total size, and growth rates.
5. Tune GC/retention before wiping all cache.

**Supply-chain note:** BuildKit secret mounts do not persist secret values into images/caches by design, yet build scripts can still **write secrets into output or cache mounts**. Pruning cache never replaces revoking/rotating credentials after an exposure incident.

## 10. Filters: `label`, `until`, and Why They Are Not Foolproof Guardrails

### 10.1. Label Filters

Docker CLI supports `--filter` with `label=KEY`, `label=KEY=VALUE`, or `label!=...` on supported resource families. For example, CI-created objects might carry:

```text
cleanup.owner=ci-review
cleanup.approved=true
environment=ephemeral
```

A label-based cleanup strategy can be **narrower** than sweeping the whole daemon, yet:

- Not every object is labeled at creation time; missing a label **does not mean permission to delete**.
- Images, containers, networks, and volumes have **different label origins**; a container label does not automatically propagate to images/volumes/networks.
- Labels do not reflect actual backup/retention status unless governance keeps them updated.
- Negative filters like `label!=keep` are far riskier than **positive allowlist filters** like `label=cleanup.approved=true`.
- Not every BuildKit cache type supports label filters equivalent to Docker objects.

### 10.2. How Multiple Filters Combine

Per Docker CLI rules for standard resource prunes:

- Multiple filters with **different keys** combine with **AND**: e.g., `label=cleanup.approved=true` **and** `until=168h`.
- Multiple filters with the **same key** can combine with **OR**: e.g., `label=team=a` **or** `label=team=b`.
- Buildx cache filters have their own syntax/operators (`=`, `!=`, `~=`) and combine per Buildx rules—**do not infer them from Docker image/volume filters**.

Never assemble labels/filters dynamically in a script without verifying the exact command/version semantics. An unexpected `OR` expression can widen the deletion set dramatically.

### 10.3. `until` Does Not Always Mean "Unused for N Days"

| Command | Key points to remember about `until` |
| --- | --- |
| `container prune` | Evaluates **container creation** age; not time since last stopped |
| `image prune` | Evaluates **image creation** time per metadata/Engine |
| `network prune` | Evaluates **network creation** time |
| `volume prune` | **Lacks `until` like the types above**; primarily supports label filters |
| `buildx prune` | Evaluates cache records by BuildKit **last used/age** |

`until` accepts a duration like `24h` or a timestamp parsed by CLI/daemon. With a remote Docker daemon and a timestamp lacking a timezone offset, the **daemon's timezone** can affect results. Use explicit timezone-aware timestamps and check the source of truth in multi-region setups.

## 11. *Read-Only* Inventory Checklist Before Proposing `prune`

### 11.1. Verify the Right Docker Context and Daemon

```bash
docker context show
docker context ls
docker version
docker info
```

`docker info` reveals Docker Root Dir, storage driver, rootless/security options, and resource settings; **do not post raw output to public channels** as it may expose internal details. Distinguish your laptop's Docker CLI from the actual daemon on a server/VM.

**If you are unsure which daemon you are pointing to, halt the prune plan immediately.** Never confirm targets based on terminal window titles or your current working directory.

### 11.2. Measure Space Consumers First

```bash
docker system df
docker system df -v
docker container ls -a --size
docker image ls -a
docker volume ls
docker network ls
```

Interpretation:

- `docker system df` summarizes counts/total sizes/reclaimable space for images, containers, volumes, and build cache per runtime/version.
- `docker system df -v` breaks down shared/unique image sizes, container writable sizes, and volume usage where supported by the driver.
- `docker container ls -a --size` helps spot large writable layers, yet **does not replace total log/volume accounting**.
- `docker volume ls` lists volumes; it does not prove any volume is backed up.
- `docker network ls` identifies networks, **not major disk usage**, since network metadata is rarely the disk culprit.

**`Reclaimable` is not the exact number of GB that will appear free on the host disk.** Shared image layers, cache records, filesystem accounting, Docker Desktop sparse VM disks, and open file descriptors can create discrepancies.

### 11.3. Inspect Builders and Build Cache Separately

```bash
docker buildx ls
docker buildx du
```

When using multiple builders, verify **which builder actually runs builds needing space**. Never run `docker buildx prune` casually while CI jobs are building or when cache belongs to a production builder with build-time SLAs.

### 11.4. Inventory Containers/Volumes by Project and Labels

```bash
# Replace PROJECT with a verified project name.
docker ps -a --filter label=com.docker.compose.project=PROJECT
docker network ls --filter label=com.docker.compose.project=PROJECT
docker volume ls --filter label=com.docker.compose.project=PROJECT

# Read-only inspection of one Compose project's services/containers.
docker compose -p PROJECT ps -a
docker compose -p PROJECT config
```

**Lacking a project label does not mean a resource is unused:** external networks, host-created volumes, image caches, or `docker run` containers may have no Compose labels.

### 11.5. Record Minimum Evidence

For each object proposed for deletion, build a record:

| Evidence field | Example entry in change ticket |
| --- | --- |
| Docker context/daemon | `ci-runner-02`, driver/version, host owner |
| Resource type/ID | Container ID / image digest / volume name / builder ID |
| Owner and environment | `team-payments`, `review-pr42` |
| State and timestamps | When stopped, when created, cache last-used |
| Current references | Container → image/volume, network endpoints, cache builder |
| Business value | DB data, compliance logs, rollback image, private dependencies |
| Recoverability | Backup ID + restore test, image digest and pull access |
| Expected impact | Estimated space, downtime, build-cache miss, network recreation |
| Approval/rollback | Owner sign-off, maintenance window, on-call contact |

Only consider a deletion command after this record is approved. **Never turn a bulk prune command into a substitute for a change management ticket.**

## 12. Simulated Scenario: Predicting Exact Cascading Impact

Suppose a Docker Engine has these objects (**this is a hypothetical table for reasoning, not real data from your machine**):

| Simulated ID | Type | Status/references | Potential value to retain |
| --- | --- | --- | --- |
| C1 | Container `api-running` | Running, uses image I1 and volume V1 | Production traffic |
| C2 | Container `api-debug-old` | Stopped, uses image I2 and volume V2 | Logs + investigative writable layer |
| I1 | Image `api:current` | Referenced by C1 | Production release |
| I2 | Image `api:rollback` | Referenced by C2 | Rollback artifact |
| I3 | Image `tool:old` | Tagged, zero container references | Potentially needed for incident response |
| V1 | Named volume `prod_db` | Referenced by C1 | Production database |
| V2 | Named volume `debug_snapshot` | Referenced by C2 | Data for investigation |
| V3 | Named volume `retained_backup` | Zero container references | Unverified backup |
| V4 | Anonymous volume | Zero container references | Unknown; needs inspection |
| N1 | User-defined network `shared-ingress` | Has endpoint C1 | Production connectivity |
| N2 | User-defined network `review-ready` | Zero endpoints | Pre-staged network for upcoming job |
| B1 | BuildKit cache | Not held active by builder | CI acceleration |

### 12.1. Predictions for Individual Commands

| Assuming **only one command** runs | Potential deletion candidates | Retained per model |
| --- | --- | --- |
| `container prune` | C2 | C1, plus images/volumes not deleted by this command itself |
| `image prune` | Dangling images **if any** (none listed in table) | Tagged I1/I2/I3 kept by default |
| `image prune -a` before `container prune` | I3 | I1 and I2 still have container references |
| `volume prune` | V4 | V1, V2, and named V3 |
| `volume prune -a` before `container prune` | V3, V4 | V1 and V2 still have container references |
| `network prune` | N2 | N1 still has endpoint C1 |
| `system prune` | C2, N2, cache B1, dangling images if any | Named volumes kept by default |
| `system prune -a --volumes` | C2, N2, I2/I3 if unreferenced, V4, B1 | I1 and named V1/V2/V3 remain per resource type; **not a guaranteed backup** |

**Ordering note:** The `system prune -a --volumes` row analyzes scope *after references are removed*; Docker Engine/BuildKit still maintain internal in-use guards and cleanup ordering. Never use this table to predict exact bytes or individual image layers removed.

### 12.2. Running `container prune` Before `volume prune --all`

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker Engine
    participant C as C2 (stopped)
    participant V as V2 (named snapshot)
    O->>D: container prune
    D->>C: Delete C2
    Note over V: Reference from C2 lost<br/>yet data remains temporarily
    O->>D: volume prune --all
    D->>V: May delete V2<br/>if no containers reference it
    Note over O,V: Without backup -> data loss
```

Thus the right question is not only "What does this command delete?" but also **"Which resources does it expose to deletion by the next cleanup command?"**

## 13. Safe Practice: Inventory Lab Without Running `prune`

The default lab is **read-only**. On an authorized Docker machine, run:

```bash
# 1. Confirm the right operational target.
docker context show
docker version

# 2. Measure space and tally objects.
docker system df -v
docker ps -a
docker image ls -a
docker network ls
docker volume ls

# 3. Check the active builder.
docker buildx ls
docker buildx du

# 4. Record findings using the lesson's inventory form.
# DO NOT RUN prune in the default practice lab.
```

Then pick **one stopped container** you are authorized to inspect (containing no sensitive information) and answer:

1. When was it created? When did it stop? Why did it stop?
2. Which image ID/digest does it hold? Does that image serve a rollback role?
3. What volumes/bind mounts does `docker inspect CONTAINER_ID` show?
4. Are the container's logs needed for incident review?
5. If the container is removed, which volumes become unused?
6. Do other projects/jobs on the daemon use the same image or external network?
7. Are approval, backups, and a concrete `up` or restore plan in place?

**The lab is complete when all seven questions are answered**, not when gigabytes are reclaimed. This practices pre-destruction assessment without risking shared hosts.

### 13.1. Optional Isolated Lab (Do Not Run on Shared Hosts)

If you own a **completely disposable single-use Docker Engine/VM**, you can create labeled test objects to observe references (creation commands below **run no prune**):

```bash
# Run ONLY in a dedicated lab Docker VM after verifying names.
docker volume create --label training.owner=prune-lab prune-impact-lab-data

docker container create \
  --name prune-impact-lab-stopped \
  --label training.owner=prune-lab \
  --mount type=volume,source=prune-impact-lab-data,target=/data \
  busybox:1.36 sleep 3600

docker ps -a --filter name=prune-impact-lab
docker volume inspect prune-impact-lab-data
docker inspect --format '{{json .Mounts}}' prune-impact-lab-stopped
```

The container is created with `docker container create` without starting, illustrating **a volume is already referenced by a container even before its process runs**. Compare against the simulation table; **you do not need to run any prune commands**.

Once certain these are the resources **you just created inside the lab VM**, clean up by exact name:

```bash
# Clean only the two lab objects; DO NOT use daemon-wide prune.
docker rm prune-impact-lab-stopped
docker volume rm prune-impact-lab-data
```

Run `docker volume rm` only after confirming the data holds no value and no container references it. If objects with matching names already existed, **do not create or delete** them; change the lab prefix and verify owners.

## 14. Compose: `down` Is Project-Scoped, `prune` Is Daemon-Scoped

A Compose project usually creates containers, networks, and named volumes tied to a project name. Comparison:

| Command | Scope | Primary impact |
| --- | --- | --- |
| `docker compose -p app-dev stop` | Service containers of the selected Compose project | Stops yet retains containers and mounts |
| `docker compose -p app-dev down` | Selected project/Compose files | Stops/removes service containers and managed networks; keeps named volumes by default |
| `docker compose -p app-dev down -v` | Selected project/Compose files | **Also deletes declared named volumes and anonymous volumes**, except external |
| `docker container prune` | **Whole daemon** | Deletes stopped containers, potentially across many Compose projects |
| `docker volume prune --all` | **Whole daemon** | Can delete unused named volumes across many projects |
| `docker system prune` | **Whole daemon** | Cleans multiple resource types simultaneously |

**`docker compose -p PROJECT down` does not guarantee deleting the right resources if you pass the wrong project name or wrong `-f` file set.** Still, it provides far clearer scoping than `docker system prune`, which has no awareness of which project you intended.

### 14.1. A Named Volume Waiting for Its Service to Return

Suppose `docker compose down` on staging tore down containers/networks and **kept named volume** `staging_db-data`. Before staging is brought back `up`, the volume has zero container references.

- `docker system prune --volumes` still keeps named volumes within its usual scope.
- `docker volume prune --all` can **delete this named volume** if unreferenced by any container.
- If the project uses an **external volume**, `docker compose down -v` does not delete it under the Compose model, yet Engine-level `docker volume prune --all` can still see it as unused.

Never let a temporary maintenance shutdown turn into "old data nobody uses."

## 15. Approval and Safe Execution Workflow on CI/Shared Hosts

### 15.1. Recommended Policy

For multi-tenant Docker hosts, consider a policy featuring:

1. **Scheduled inventory:** `docker system df -v`, container/image/volume/network audits, and Buildx usage; prioritize observation over auto-deletion.
2. **Owner classification:** every new resource carries team/project/environment/retention metadata; never auto-delete unowned resources.
3. **Type-specific retention:** incident containers 7 days, rollback images per release policy, volumes per backup/retention, build cache by age/size; day counts are **examples**, not universal rules.
4. **Narrow-scoped commands:** use exact object IDs or prune by approved **positive allowlist labels**, rather than `system prune -a --volumes -f` everywhere.
5. **No automatic volume deletion without controls:** delete only with confirmed owner, backups, and restore tests for valuable data.
6. **Isolate CI builders:** ephemeral runners can use stricter cleanup policies than shared release builders.
7. **Maintenance window and on-call owner:** inspect running jobs and prevent races with deploys/recoveries before cleaning.
8. **Audit outcomes:** verify actually deleted objects, before/after disk usage, regressions, and build times.

### 15.2. Change Assessment Ticket Template

```text
Request:            Reclaim disk space on Docker host ______
Docker context:     ______ (host/daemon verified)
Builder:            ______ (if BuildKit-related)
Current disk:       ______ GiB used, ______ GiB free
Object candidates:  Container IDs / image digests / network names / volume names
Planned command:    ______ (single resource group if possible)
Filters/labels:     ______
Objects to keep:    ______
CI impact:          ______ (cache hits, build latency)
Runtime impact:     ______ (logs, rollback, network, data)
Backup/restore:     ______ (ID + tested)
Approval:           ______ / ______
Execution window:   ______
Abort criteria:     ______
Post-check:         df/health/build check + audit
```

**Never include passwords, tokens, or personal data in tickets.** Store evidence in an access-controlled operations repository.

### 15.3. Should You Schedule Nightly `prune -f` via Cron?

Not on shared hosts lacking clear policies and ownership. `-f` skips prompts and easily enables unsupervised automation. If you do automate cleanup on ephemeral CI runners, ensure dedicated runners, zero persistent production volumes, no shared rollback image requirements, bounded builder cache rules, and tested cleanup behavior.

**Strictly avoid** host-wide `docker volume prune --all -f` schedules on machines where a team might temporarily stop a database or run `docker compose down` for maintenance.

## 16. Reclaimed GB May Differ from Estimates

`docker system df` measures objects within the Docker daemon's scope. Factors causing discrepancies:

- **Shared layers:** two images may reference the same layer; deleting one image does not free its full virtual size.
- **Containers and log files:** writable layer size differs from total log/metadata usage.
- **Volumes:** volume data may sit on a local filesystem or dedicated volume driver/provider, outside image layer accounting.
- **Buildx builders:** independent builders store cache in separate containers, VMs, or remote hosts.
- **Docker Desktop VM disk image:** Docker may report space reclaimed inside the VM before the host filesystem shrinks the virtual disk file, depending on backend/filesystem.
- **Filesystems/snapshots:** copy-on-write, overlays, open file descriptors, and snapshots can keep host usage from dropping linearly.
- **Post-cleanup re-downloads:** CI may immediately re-pull/rebuild images/cache, making space gains short-lived.

### 16.1. Measure Before/After and Verify Functionality

Once an authorized operator executes an approved change, record:

```bash
# Run BEFORE and AFTER the approved change.
docker system df
docker system df -v
docker buildx du
docker ps -a
docker volume ls
docker network ls
```

After cleanup, verify:

1. Critical services remain `healthy`/`running` per application standards.
2. Critical volumes/datasets remain intact and mount/restore properly.
3. External network names and ingress configs remain compatible with upcoming deployments.
4. Rollback images or approved image digests remain retrievable from trusted sources.
5. CI builds maintain acceptable cache hit rates, build durations, and private dependency access.
6. **Actual** host free disk space and disk-pressure alerts improved as intended.

## 17. If You Prune by Mistake: What Can Be Recovered?

| Deleted resource | What can you do? | What cannot be promised |
| --- | --- | --- |
| Stopped container | Recreate via Compose/Dockerfile/image if artifacts and configs remain | Deleted writable layers/local logs **do not come back automatically** |
| Image tag/layer | Re-pull by **exact digest** or rebuild from pinned source | Mutable tags do not guarantee identical bytes; registry may lack the image |
| User-defined network | Recreate with matching driver/subnet/options if managed via IaC/Compose | Endpoint IDs/IPs and firewall/routing state are not guaranteed identical |
| Named volume | Restore from tested backups/snapshots | Without backups, Docker has **no Undo prune** |
| Anonymous volume | Recover only from backups or independent sources | Cannot retrieve by random ID once data is wiped |
| Build cache | Rebuild/re-download dependencies, or restore exported cache if available | Build speed and network bandwidth costs will not remain unchanged |

**If accidental data deletion is suspected:** Immediately pause jobs that could write new data or overwrite storage; inspect authorized logs/audits; notify owners and trigger incident/restore procedures. Never run additional `prune` or `volume rm` commands trying to "fix" the error.

If deleted images/caches previously contained secret credentials, pruning **does not revoke copies already pushed or accessed earlier**. Revoke/rotate tokens and handle artifacts per incident response.

## 18. Troubleshooting: Common Misconceptions Leading to Bad Cleanups

| Symptom or claim | Where is it wrong? | Right assessment |
| --- | --- | --- |
| "Container Exited, so it's safe to delete" | Writable layer/logs may still be useful | Check owner, incident retention, and mounts |
| "`until=24h` means stopped over 24h" | `container prune` evaluates **created time** | Inspect `Created`/`FinishedAt` separately |
| "`image prune -a` only deletes dangling images" | It also deletes unused tagged images | List rollback candidates and registry digests |
| "A named volume without a container is trash" | Named volumes may hold databases awaiting restore | Verify backups/owner/retention before deleting |
| "`system prune --volumes` deletes all named volumes" | Per current Docs, it targets unused anonymous volumes | Distinguish from `volume prune --all` |
| "Compose external volumes are safe from all prunes" | External is a **Compose** lifecycle concept, not daemon-global | Review `volume prune --all` |
| "External networks always persist" | `network prune` can delete endpoint-less networks | Maintain IaC inventory and policy labels |
| "`docker system df` is an exact preview" | Only summary statistics/estimates | Inspect individual objects/refs and races |
| "`-f` is safer because it doesn't ask" | `-f` only skips the prompt | Never use auto-force without an allowlist |
| "Tagged images cannot be pruned" | `image prune -a` can delete unused tagged images | Check references and rollback plans |
| "Pruning cache has no operational impact" | Future builds slow down; private registries can overload | Monitor builder cache hits/latency |
| "Prune cleans only the current directory's project" | Prune targets the **daemon**, not a Compose project | Verify Docker context and labels |
| "All unused items are over a day old" | Commands have distinct age rules; some lack `until` | Check `--help`/docs for exact subcommands |
| "Host disk didn't drop after prune, so nothing ran" | Shared layers/Desktop VM/other builders cause gaps | Measure the right target and accounting |
| "`buildx prune -a` deletes all Docker images" | It manages builder cache/frontend/internal images | Check builder driver, `buildx du`, and docs |

### 18.1. Quick Decision Tree for Disk Shortages

```mermaid
flowchart TD
    A["Disk full on Docker host?"] --> B["Check docker context, df -v<br/>and buildx du"]
    B --> C{"Main space consumer?"}
    C -->|"Build cache"| D["Check builders, GC policy,<br/>cache scopes, CI dependencies"]
    C -->|"Stopped containers"| E["Check logs, writable data,<br/>references, incident retention"]
    C -->|"Unused images"| F["Check tags/digests,<br/>rollback, and registry availability"]
    C -->|"Volumes"| G["Check owner, dataset,<br/>backups, and restore tests"]
    C -->|"Other"| H["Host logs/VM disk/driver<br/>investigate right storage layer"]
    D --> I["Build approved cleanup list<br/>by type and owner"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Approve; never use system prune<br/>as a substitute for classification"]
```

## 19. Exercises and Self-Assessment Questions

### 19.1. Read-Only Exercises

1. On an authorized Docker context, run `docker system df -v` and record which container/image/volume/build cache may be the primary space consumer. **Do not run prune.**
2. Using `docker ps -a`, pick a stopped container. List files/mounts/logs to preserve before removing it and which image/volume references would be released.
3. Build a table covering images: dangling, tagged unused, tagged referenced by a stopped container, and tagged referenced by a running container. Predict differences between `image prune` and `image prune -a`.
4. On paper, explain why `container prune` followed by `volume prune --all` can delete a database volume that `volume prune --all` alone could not delete beforehand.
5. For an `external: true` network, identify its owner and what happens if `network prune` deletes it before the next deployment.
6. Compare `system prune --volumes` against `volume prune --all` for named vs. anonymous volumes.
7. Run `docker buildx ls` and `docker buildx du` to distinguish daemon cache from cache in another builder driver.
8. Analyze the effect of `container prune --filter "until=24h"` if a container was created 30 days ago yet stopped only 10 minutes ago.
9. Design a label set `cleanup.owner`, `cleanup.approved`, `retention` for CI, proposing **recommended criteria** only without applying unverified filters across the whole daemon.
10. Fill out the change assessment template in Section 15 for a staging environment whose containers were torn down while keeping its named volume.

### 19.2. Reasoning Questions

1. Why can you never conclude an unused volume is unwanted data?
2. How can `docker container prune` change eligibility for deleting images and volumes?
3. How do `image prune` and `image prune -a` differ?
4. Will an image tagged `rollback-v1` with zero referencing containers be preserved by `image prune -a`?
5. Why is `docker system prune --volumes` not equivalent to `docker volume prune --all`?
6. When a Compose project uses `external: true`, why must `network prune` or `volume prune --all` still be reviewed?
7. Is `docker system df -v` an exact dry-run of `docker system prune`?
8. Does `--filter until=24h` share identical semantics across every prune command?
9. Why should `cleanup.approved=true` act as a positive allowlist, and why are labels alone still insufficient to replace backups?
10. Which caches does `buildx prune` affect, and why can it slow down CI?
11. Is `docker buildx prune -a` the same as `docker image prune -a`?
12. Why can a remote Docker daemon get pruned even when the operator is inside a different local folder?
13. How do you estimate reclaimable space when images share layers?
14. If container logs are needed for incident investigation, how must cleanup coordinate with the logging backend/retention?
15. If a volume is deleted without backups, does Docker offer an undo command?
16. If build cache artifacts previously held secret tokens, does clearing cache replace revoking/rotating credentials?

## 20. Conclusion and References

### 20.1. Risk-Level Summary

| Resource group | Potential loss | Primary safeguard |
| --- | --- | --- |
| Stopped containers | Writable layer, local logs, debug state, loss of `start` ability | Incident retention, backing up important data |
| Unused/dangling images | Offline artifacts, rollback readiness, re-pull/rebuild costs | Image digests, artifact registry, provenance |
| Unused networks | Pre-staged network infrastructure, external network references | IaC, owners, and network labels |
| **Unused volumes** | **Potentially irreversible data loss** | **Backups/restores and separate sign-off before any named volume deletion** |
| BuildKit cache | Slower CI, private dependency re-downloads, build disruption | GC policy, trusted builders, and cache scopes |
| System prune | Multiple types affected at once; cascading reference changes | Prefer narrow commands, inventories, and verification |

**Final takeaway:** *Docker knows which objects are unreferenced, yet it cannot know whether an object still holds value for your organization.* Select the right Docker context, distinguish each command's scope, evaluate cascading impacts, protect data/rollbacks, and clean only owner-verified resources. When unsure, **do not run `prune`**.

### 20.2. Official Docker Documentation

- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): overview of images, containers, networks, volumes, build cache, and system prune.
- [Docker CLI — docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/): scope of `--all`, `--volumes`, filters, and build cache.
- [Docker CLI — docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/): stopped containers and `until` conditions.
- [Docker CLI — docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/): dangling/unused images and `-a`.
- [Docker CLI — docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/): unused networks and filters.
- [Docker CLI — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/): anonymous by default, named with `--all`, label filters.
- [Docker CLI — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): disk usage stats, shared/unique size, reclaimable, and `-v`.
- [Docker CLI — docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/): build cache and `--keep-storage`.
- [Docker CLI — docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/): selected builder cache, `--all`, filters, and space limits.
- [Docker CLI — docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): viewing cache usage per builder.
- [Docker Docs — Build cache garbage collection](https://docs.docker.com/build/cache/garbage-collection/): GC policies for BuildKit/docker driver and other builders.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): tearing down a project and volume/external resource scope.
