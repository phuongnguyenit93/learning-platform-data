# Distinguishing Cleanup of Containers, Images, Volumes, Networks, and Build Cache

A Docker host can gradually run out of disk space even without deploying new applications: stopped containers accumulate, unused old images remain, build cache layers pile up across builds, test networks sit uncleaned, and volumes holding forgotten data linger on disk. Seeing the disk nearly full, many users immediately run `docker system prune -a --volumes`. That is a **high-risk approach**: the command can sweep across resources on a shared Docker Engine before anyone verifies which data is still needed for recovery.

Within the **Docker Engine Operations** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson helps you **identify and clean up the right object types**, understand when they are still referenced, when they qualify as unused/dangling, and **the exact impact of each deletion command**. The concepts link images/layers, container lifecycles, persistent data volumes, Docker networks, Dockerfile/BuildKit/Buildx, and Compose—while accounting for security, data preservation, and build performance.

**Core mindset:** before cleaning up, ask **"What object am I deleting, who is using it, and what data will become unrecoverable?"** `prune` is not a harmless "trash cleaner"; it is a resource-collection policy executed according to rules evaluated by the Docker Engine/Builder at execution time.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **containers**, **images**, **named/anonymous volumes**, **networks**, and **BuildKit build cache** by lifecycle and reference rules.
2. Use `docker ps -a`, `docker image ls`, `docker volume ls`, `docker network ls`, `docker system df -v`, and `docker buildx du` to inventory before deleting.
3. Explain the differences between **stopped**, **unused**, **dangling**, **reclaimable**, and resources **still referenced by a stopped container**.
4. Choose accurately among `docker container rm/prune`, `docker image rm/prune`, `docker volume rm/prune`, `docker network rm/prune`, and `docker builder/buildx prune`.
5. Analyze the exact impact levels of `docker system prune`, `-a`, `--volumes`, and `--force`.
6. Understand why removing a container can make an image/volume/network eligible for cleanup in a subsequent step.
7. Distinguish `docker compose down`, `down -v`, `down --rmi`, and cleaning BuildKit cache that sits **outside a single Compose project's scope**.
8. Design a cleanup workflow incorporating inventories, owners, backups, disk thresholds, and confirmation before destructive commands.
9. Run an isolated lab without accidentally deleting images, containers, or volumes belonging to other workloads on the same Engine.
10. Diagnose why disk space barely drops after pruning, or why a specific object was not deleted.

## 1. Five Resource Types, Five Distinct Meanings

Docker uses several object types that exist independently yet link to one another:

~~~mermaid
flowchart TD
    I["Image<br/>layers + config"] --> C1["Running container<br/>writable layer"]
    I --> C2["Stopped container<br/>still references image"]
    V["Docker named / anonymous volume<br/>independent storage"] --- C1
    V --- C2
    N["Docker network<br/>endpoints/DNS/config"] --- C1
    N --- C2
    B["BuildKit build cache<br/>records, snapshots, cache mounts"] -.->|"speeds up builds"| I
    C1 --> L["Logs, runtime state<br/>container lifecycle"]
~~~

This diagram is a **conceptual model**: build cache can share data/layers with images, and Docker Engine manages its content store depending on backend. Do not assume every box in the diagram maps to a separate directory or always occupies independent disk space.

| Object | Example | Primary data/purpose | Targeted removal action |
| --- | --- | --- | --- |
| **Container** | `api-1`, container ID | Process config, writable layer, logs, runtime metadata | `docker rm` |
| **Image** | `myapi:1.2`, image ID/digest | Filesystem layers + config used to create containers | `docker image rm` |
| **Volume** | `db-data`, anonymous volume ID | Data living independently of the writable layer | `docker volume rm` |
| **Network** | `project_default`, `my-bridge` | Connectivity config, IPAM, network endpoints | `docker network rm` |
| **Build cache** | BuildKit cache records | Snapshots/layers/cache mounts accelerating builds | `docker builder prune` / `docker buildx prune` |

**Never equate them:** removing an image does not delete data in a named volume; removing a container does not automatically remove its image; clearing build cache is not like deleting volumes; removing a network does not delete images. Conversely, a combined command can **affect multiple groups at once**.

### 1.1. Container Writable Layer Differs from Persistent Data Volumes

When a container writes to a path not mounted as a volume/bind mount, the data usually lands in the **container's own writable layer**. Removing the container can wipe that layer; another container created from the same image **does not inherit** contents written in the previous writable layer.

If a container writes to `/var/lib/postgresql/data` on a named volume, the data resides in that volume and can survive container removal. However, deleting **the volume itself** removes the Docker-managed data inside it; without a copy/backup, it is generally unrecoverable.

**Bind mounts** (e.g., `./db:/var/lib/postgresql/data`) live at a host/VM path rather than a Docker-managed volume. `docker volume prune` is not intended to delete host bind-mount directories; however, manual host operations and app lifecycles can still cause data loss.

### 1.2. An Image Tag Is Not a Separate Disk Copy

An image can have multiple tags pointing to the same image ID/layers. If you remove one tag with `docker image rm myapi:old`, Docker may **only untag** it while bytes referenced by another tag or container remain. `Untagged` and `Deleted` in the output have different meanings.

An image also shares many layers with other images. Therefore, image `SIZE` numbers **cannot be summed directly** to predict reclaimable disk space.

### 1.3. A Network Is Not a Database Store

A user-defined bridge network primarily manages connectivity/DNS/endpoints. Removing an unused network reclaims little disk space, and if any container still needs it, Docker normally refuses removal. Never delete default `bridge`, `host`, or `none` networks as if they were temporary test networks.

### 1.4. Build Cache Is Not a Runtime Image

BuildKit cache stores build step results (cache records/snapshots) so later builds do not have to re-run everything. Cache may include:

- `RUN` and `COPY` caches and snapshots for layer reuse.
- Temporary build source/git checkout data managed by BuildKit.
- `RUN --mount=type=cache` preserving package caches across builds.
- Dockerfile frontend/internal helper records depending on builder.

Clearing cache usually **does not delete application data in named volumes**, though it can slow down subsequent builds and force re-downloading dependencies. If CI relies on builder cache, reclaimed space may quickly be reallocated.

## 2. Three Easily Misunderstood Terms: `stopped`, `unused`, `dangling`

### 2.1. A Stopped Container Still Exists

~~~bash
docker ps
docker ps -a
docker ps -a --filter status=exited
docker ps -a --filter status=created
~~~

`docker ps` shows running containers by default; `docker ps -a` also shows exited/stopped containers. A stopped container **can still hold references to images and volumes**, so:

- The image it uses may not qualify for `docker image prune -a`.
- Named/anonymous volumes it references may not qualify for volume prune.
- Its container metadata, writable layer, and logs can still consume disk space.

**Note:** Never delete a stopped container solely because it is not running. It may hold incident forensic data, batch job output, an auditable one-off migration, or be meant for `docker start`.

### 2.2. `unused` Means Unreferenced Under Each Command's Rules

The term `unused` has **different criteria by object type**:

| Object | Common meaning |
| --- | --- |
| Container | Not running; `container prune` evaluates stopped containers |
| Image | Referenced by no container; `image prune -a` evaluates all unused images |
| Volume | Referenced by no container; default `volume prune` evaluates only anonymous volumes |
| Network | No container attached to the network, per Docker Engine semantics |
| Build cache | Cache records no longer held in-use/protected by builder GC |

A stopped container can keep a volume/image **referenced**, even when no active process is using that data.

### 2.3. Dangling Images Are a Narrower Subset of Unused Images

In image cleanup terminology, **dangling** refers to an image without a useful tag and unreferenced by any container, typically left behind after rebuilds/re-tags. An **unused image**, by contrast, may still carry a tag like `myapp:old-release` while currently referenced by zero containers.

~~~bash
docker image ls
docker image ls --filter dangling=true
docker image ls --filter dangling=false
~~~

**Important:** `docker image prune` cleans dangling images by default; `-a` expands to **all unused images**, including tagged ones. A tagged image retained for rollback can be deleted by `-a` if no container references it.

## 3. Safe Inventory Before Touching `prune`

Run a **read-only** set of commands first:

~~~bash
docker context show
docker info --format '{{.Name}} {{.OperatingSystem}}'
docker ps -a
docker image ls --digests
docker volume ls
docker network ls
docker system df
docker system df -v
docker buildx ls
docker buildx du
~~~

These commands answer: **which Docker Engine** you are connected to, how many containers/volumes/images/cache records exist, and how much space is marked reclaimable. Checking `docker context show` is vital when the same machine manages local Docker Desktop, a remote Docker host, or CI environments.

**Never conclude "`RECLAIMABLE` = guaranteed safe to delete."** Reclaimable only reflects Docker's rules on referenced objects and sizes; it **does not know** which image is needed for rollback or which volume holds unbacked data.

### 3.1. `docker system df -v` Is Useful but Not All-Seeing

~~~bash
docker system df -v
~~~

Output may cover:

- Images: total/active/size/reclaimable; shared/unique size breakdown.
- Containers: container counts, writable-layer sizes, and related state.
- Local volumes: total size and reference counts.
- Build cache: cache entries and sizes.

Values vary by Docker version, image store (classic/containerd), BuildKit driver, storage backend, and accounting capabilities. `df` is not a complete OS disk audit: log files, volume bind mounts, host filesystem snapshots, registry storage, and other processes can still consume disk outside the displayed figures.

### 3.2. Distinguish the Selected Builder from Other Builders' Caches

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker builder prune --help
docker buildx prune --help
~~~

With multiple Buildx builder instances (`docker`, `docker-container`, or `remote` drivers), cache can reside in **different backends**. `docker buildx du` reports usage of the **selected builder**; it does not represent every cache across all Docker hosts/builders owned by your organization.

Check `docker buildx ls` and the driver before running `buildx prune`; if the builder is remote, the command may affect cache on **shared build infrastructure** rather than just your laptop.

### 3.3. Inventory Container/Volume Ownership

Inspect a specific container:

~~~bash
docker inspect --format '{{.Name}} {{.Image}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
docker inspect --format '{{json .Config.Labels}}' CONTAINER_ID
~~~

Replace `CONTAINER_ID` with a real name/ID. `Mounts` and labels reveal volumes, bind mounts, Compose project, owner, and related data. **Do not** print environment variables containing secrets into public tickets or logs.

Inspect a volume:

~~~bash
docker volume inspect VOLUME_NAME
~~~

`Mountpoint` is a path managed by Docker Engine; never treat it as a safe directory for manual `rm -rf`. Docker Desktop may store data inside a VM; never edit volume mountpoints directly without an appropriate backup/permission workflow.

### 3.4. `docker system df` Is Not a Prune Dry-Run

Docker does not provide a universal `docker system prune --dry-run` in current Docker CLI releases. Therefore:

1. List objects and references via read commands.
2. Check project/owner, labels, and retention rules.
3. Prefer deleting **one specific object** or pruning one type with appropriate filters.
4. Read Docker's confirmation prompt carefully; never add `-f` just to skip review.
5. Re-measure with `docker system df -v` and verify services.

Never call `docker image prune -a` a "dry-run" just because Docker prompts `Are you sure?`. It is a **real deletion command** once confirmed.

## 4. Container Cleanup: Removing Process Lifecycle and Writable Layer

### 4.1. Stopping a Container Does Not Delete It

~~~bash
docker stop CONTAINER_NAME
docker ps -a --filter name=CONTAINER_NAME
docker start CONTAINER_NAME
~~~

`docker stop` typically sends a graceful stop signal (default `SIGTERM`, or `STOPSIGNAL`/`stop_signal` if configured), waits for the timeout, then force-terminates. Afterward, the container remains in a stopped state; depending on the app, its writable layer/logs/metadata stay intact and it can be started again.

For a service running a database or queue worker, ensure graceful shutdown, durable state flushing, and backups; **never** default to `docker kill` or `docker rm -f` when you only want to clean logs/disk.

### 4.2. Removing a Stopped Container

~~~bash
docker container rm CONTAINER_NAME
docker rm CONTAINER_NAME
~~~

Both commands are equivalent. A removed container can no longer be started again under the same ID; its writable layer and attached metadata are deleted. The image used to create it and **named volumes attached to it** are not automatically deleted.

If the container is still running, `docker rm` usually refuses; use `docker stop` before `docker rm` to let the application shut down gracefully.

**Beware of `-f`:**

~~~bash
# Example to understand; DO NOT run on unapproved production containers.
docker rm -f CONTAINER_NAME
~~~

`-f` can send `SIGKILL` to a running container and remove it immediately. This skips graceful draining, potentially leaving transactions incomplete, dropping requests, and losing data sitting only in the writable layer.

### 4.3. `docker rm -v` Applies Only to Anonymous Volumes

~~~bash
docker rm -v CONTAINER_NAME
~~~

The `--volumes`/`-v` option on `docker rm` cleans **anonymous volumes associated with the container** per Engine semantics. **Named volumes are not deleted simply by adding `docker rm -v`.**

Even so, an anonymous volume can still contain data worth keeping. To preserve data before removing a container, inspect `Mounts` and perform the appropriate backup/export first.

### 4.4. `container prune` Deletes All Eligible Stopped Containers

~~~bash
# WARNING: Engine-wide scope, not limited to the current project.
docker container prune
~~~

By default it targets **stopped containers**; it can delete stopped containers across multiple projects, including containers needed for postmortems or rollback. Do not confuse it with cleaning a single Compose service.

You can narrow it by age/labels:

~~~bash
# Illustrative filter scope; run only after reviewing list and owners.
docker container prune --filter "until=24h"
docker container prune --filter "label=training.project=gc-lab"
~~~

For `container prune`, `until=24h` checks **container creation time** per Docker semantics, not necessarily "stopped for 24 hours." Thus if a container ran for two months and stopped today, `until=24h` can still consider it old enough to delete. Check owner and state, not age alone.

### 4.5. Do Not Conflate `prune` with Retention Policies

A batch container at `exited (0)` is not automatically safe to delete immediately: you may need its stdout logs or internal artifacts for auditing. Ship logs/artifacts to durable storage first, then clean the container. A stopped database container might be the last chance to inspect/reattach a volume before maintenance; never delete it solely because it is stopped.

**Container takeaway:** removing a container cleans runtime metadata/writable layer/logs and **alters references** to images/volumes/networks. That can make additional objects eligible for **other prune commands** in a later step.

## 5. Image Cleanup: `untag`, `rm`, `dangling`, and `unused`

### 5.1. Deleting a Specific Tag or Image

~~~bash
docker image ls
docker image inspect myapp:old
docker image rm myapp:old
~~~

`docker image rm`/`docker rmi` removes a tag/digest reference or deletes the image when no longer in use. If the image is still referenced by a container or multiple tags/layers share the underlying bytes, reclaimed space may be small or zero.

Never delete an image kept for **rollback** just because no container currently runs it; on the next rollout, the host would have to re-pull it, impacting bandwidth, recovery time, and deployment ability during a registry outage.

### 5.2. `docker image prune` Cleans Only Dangling Images by Default

~~~bash
docker image ls --filter dangling=true
docker image prune
~~~

Docker looks for eligible dangling images: typically untagged layers/images unreferenced by any container. This is a **narrower** scope than deleting all unused images.

### 5.3. Adding `-a` Widens the Scope Significantly

~~~bash
# WARNING: can delete tagged rollback images if unreferenced by any container.
docker image prune -a
~~~

`-a`/`--all` expands to **all images not referenced by at least one container**. Even an image tagged `myapp:release-previous` can be deleted if zero containers reference it.

Comparison:

| Image state | Default `image prune` | `image prune -a` |
| --- | --- | --- |
| Dangling, no container reference | Eligible for deletion | Eligible for deletion |
| Tagged, no container reference | **Kept** | **Eligible for deletion** |
| Referenced by stopped container | Usually kept | **Kept**, as a container reference exists |
| Referenced by running container | Kept | Kept |
| In registry only, not pulled locally | Not on Engine to prune | Not on Engine to prune |

Note: after running `container prune`, stopped containers disappear, and images **previously retained** become eligible for `image prune -a`. This is why **cleanup order changes the outcome**.

### 5.4. Age and Label Filters Do Not Replace Verification

~~~bash
# Examples requiring review first; not recommended for blind scheduled execution.
docker image prune -a --filter "until=168h"
docker image prune -a --filter "label=training.project=gc-lab"
~~~

The `until=168h` filter checks **image creation time**, not "unused for seven days." An image built long ago yet still kept for rollback can match the filter.

With positive label filters, first list matching images:

~~~bash
docker image ls --filter "label=training.project=gc-lab"
~~~

**Do not confuse image labels with container labels:** `docker run --label` labels the container, not retroactively the image.

### 5.5. Security Considerations When Deleting Images

Deleting a local image does not revoke an image pushed to a registry, remove tags across other hosts, or fix vulnerabilities in production artifacts. If an image baked credentials into an old layer, deleting the local copy **does not** remove those credentials from the registry, build cache, backups, or other machines.

Conversely, removing stale images helps reclaim disk space and prevent accidentally running EOL versions, yet must be paired with retention policies and image provenance rather than "pruning away CVEs."

## 6. Volume Cleanup: The Highest-Risk Operation for Durable Data

Volumes commonly hold database files, user uploads, search indices, file-loaded runtime secrets, or business caches. Docker **does not know** which data is backed up or reconstructible. Thus "unreferenced by any container" **never means** "data no longer needed."

### 6.1. Named Volumes vs. Anonymous Volumes

Example:

~~~bash
docker volume create db-data
docker volume ls
docker volume inspect db-data
~~~

`db-data` is a **named volume**. An anonymous volume can be created automatically by Docker when a container uses an image-declared `VOLUME` or unnamed mount syntax.

| Volume type | Example | Reference method | Risk |
| --- | --- | --- | --- |
| Named | `db-data` | Reused by name | Important data easily lost via `volume rm`/`prune -a` |
| Anonymous | Auto-generated ID | Tied via container or ID | Hard to recognize; may still hold real data despite being anonymous |
| External named | `volumes: data: external: true` in Compose | Compose references existing object | Outside Compose volume deletion lifecycle, yet direct `docker volume rm` can delete if unused |
| Bind mount | `./db:/var/lib/db` | Host/VM path | Not cleaned by `docker volume prune`, yet data still needs backups |

### 6.2. `docker volume rm` Targets One Specific Volume

~~~bash
docker volume ls
docker volume inspect db-data
docker volume rm db-data
~~~

**Never run `docker volume rm db-data` if it holds unbacked real data.** Docker normally refuses to delete a volume still referenced by a container; removing old containers to allow deletion eliminates your chance to inspect/recover if you did not check first.

### 6.3. Default `docker volume prune`: Only Unused Anonymous Volumes

Per current Docker documentation:

~~~bash
docker volume prune
~~~

By default this collects only **unused anonymous local volumes**. Named volumes are not pruned by this command in default mode.

**Never assume "anonymous = worthless."** A removed container may have left behind an anonymous volume containing SQLite/DB data, and `volume prune` will wipe it out.

### 6.4. `docker volume prune -a` Expands to Named Volumes

~~~bash
# CRITICAL WARNING: unused named volumes also become eligible for deletion.
docker volume prune --all
~~~

`-a`/`--all` in `docker volume prune` means **remove all unused local volumes**, including **both named and anonymous** (where supported by Docker Engine/API). That is a major difference from `docker image prune -a`, despite sharing the `--all` flag.

| Volume state | `volume prune` | `volume prune --all` |
| --- | --- | --- |
| Anonymous, unreferenced | Eligible for deletion | Eligible for deletion |
| Named, unreferenced | **Kept** | **Eligible for deletion** |
| Named/anonymous, referenced by stopped container | Kept | Kept |
| Named/anonymous, referenced by running container | Kept | Kept |
| Host bind-mount directory | Out of scope | Out of scope |

**Dangerous pitfall:** after `docker compose down`, a named volume can have **zero referencing containers**, even though you intentionally kept it to bring the database back up later. Running `docker volume prune --all` afterward can wipe that volume, even though `compose down` omitted `-v`.

### 6.5. Volumes Are Not Automatically Tagged by Data Criticality

Establish a clear ownership/retention convention:

- Labels like `owner=team-x`, `environment=dev`, `retention=keep`, or project identifiers.
- An inventory mapping which apps use which volumes and when restore tests last ran.
- Alerts and review before deleting unreferenced volumes.
- A dedicated decommissioning procedure for databases and stateful services.

**Note:** adding labels alone does not make a volume indestructible. A prune with an imprecise exclusion filter or a direct `docker volume rm` can still delete it; labels work only when paired with proper processes and permissions.

### 6.6. Backups Must Be Verified Before Deletion

For databases, backups should use database-consistent mechanisms (dumps, quiesced snapshots, WAL/PITR...) rather than copying actively written files. For regular files, use archive/copy tools with checksum verification and restore drills.

**Never** store the only backup inside the **same volume you are about to delete**. Backups must reside on independent storage with proper access controls and be restore-tested before decommissioning critical data.

## 7. Network Cleanup: Does Not Delete Volume Data, Yet Can Break Connectivity

A Docker network stores network driver/IPAM config, endpoints, aliases, and container connectivity relationships. On a user-defined bridge, the network provides container service discovery/DNS, while host port publishing is managed via `-p`/`ports`.

### 7.1. Inspect Networks and Connected Containers

~~~bash
docker network ls
docker network inspect NETWORK_NAME
~~~

In inspect output, review driver, scope, labels, IPAM, and containers/endpoints. In Compose, networks are normally named after the project (e.g., `shop_default`), unless overridden via `name:` or `external: true`.

### 7.2. `docker network rm` Removes a Specific Network

~~~bash
docker network rm NETWORK_NAME
~~~

The Engine generally blocks removing a network with active container references/endpoints. Do not disconnect containers from a production network just to force `rm` to succeed: API/database/queue communication will break.

When decommissioning a network, identify all workloads, migrate traffic/configs first, and confirm zero remaining dependencies. For Compose, `docker compose down` typically handles cleaning project-owned networks.

### 7.3. `docker network prune`: All Unused User-Defined Networks

~~~bash
# WARNING: Engine-wide scope, not limited to the current project.
docker network prune
~~~

Per Docker documentation, default mode removes **custom networks unreferenced by any container**; built-in `bridge`, `host`, and `none` networks are never pruned.

You can filter:

~~~bash
docker network prune --filter "until=24h"
docker network prune --filter "label=training.project=gc-lab"
~~~

**`until=24h` on `network prune` checks network creation time**, not "unused for 24 hours." A long-lived network belonging to a temporarily stopped stack can be deemed unused by Docker while still needed for the next deployment.

### 7.4. Networks Use Few MB Yet Have High Operational Impact

Removing a network does not reclaim tens of GB of disk: it mainly cleans bridge devices, routing/iptables state, network config, and endpoints. However, if a subsequent deployment expects a deleted **external network**, `docker compose up` can fail or apps can lose connectivity.

**Key rule:** low disk footprint does not equal low importance. Clean networks by **owner and connectivity lifecycle**, not in hopes of saving major disk space.

## 8. BuildKit Build Cache Cleanup: Trading Disk Space for Build Speed

Build cache can be **regenerated by builds** in many cases, yet regeneration time, registry dependencies, package repositories, and network bandwidth can be costly. Cache mounts can also hold dependencies not stored elsewhere, though cache should never be treated as a backup of business data.

### 8.1. Inspect the Builder Before Pruning

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker buildx du --verbose
~~~

A builder using the `docker` driver manages cache differently from a separate `docker-container` builder or remote builder. If your company uses a shared CI builder, know **which builder is selected** before cleaning.

In `docker buildx du` output, fields such as `RECLAIMABLE`, `SIZE`, `LAST ACCESSED`, and record type help identify cache candidates. `RECLAIMABLE=true` indicates the builder can evict the entry—**not** that other users do not need it for fast builds.

### 8.2. `docker builder prune`

~~~bash
# WARNING: deletes eligible build cache on the Docker Engine's builder.
docker builder prune
~~~

`docker builder prune` removes eligible build cache; per CLI reference, default mode cleans dangling cache and `-a`/`--all` expands to all **unused build cache**. It does not delete Docker containers, named volumes, or networks.

Examples with age limits and cache budgets:

~~~bash
docker builder prune --filter "until=24h"
docker builder prune --keep-storage 10GB
~~~

Do not treat `10GB` as a universal threshold for every builder: adjust to disk size, build cadence, dependency download speed, and project count. Check `docker builder prune --help` for exact retention option semantics on your version/driver.

### 8.3. `docker buildx prune` Affects the Selected Builder

~~~bash
# Check the selected builder first:
docker buildx ls
docker buildx du

# Run these examples only when authorized to clean this builder.
docker buildx prune
docker buildx prune --filter "until=24h"
~~~

Per Buildx documentation, `docker buildx prune` deletes build cache of the **selected builder** (or the one you specify). If the builder is remote or shared across CI, its blast radius affects many users even when run from your laptop.

To target a builder explicitly:

~~~bash
docker buildx du --builder mybuilder
docker buildx --builder mybuilder prune --filter "until=168h"
~~~

`mybuilder` is an illustrative name; match against `docker buildx ls`. Never create or delete builders just to free space unless you understand their drivers and backends.

### 8.4. Difference in `-a` Between `builder prune` and `buildx prune`

| Command | Meaning of `-a`/`--all` |
| --- | --- |
| `docker builder prune -a` | Cleans all **unused build cache**, not just dangling |
| `docker buildx prune -a` | Includes BuildKit **internal/frontend images** beyond default cache |

Despite similar names, their flag semantics are not identical. Check your Docker/Buildx version and `--help` before scripting flags in automation.

### 8.5. Budgeted Pruning Instead of Wiping Everything

Buildx offers space limits for retention targets:

~~~bash
# Illustrative examples; verify limits and permissions before running.
docker buildx prune --max-used-space 8GB
docker buildx prune --min-free-space 20GB
docker buildx prune --reserved-space 2GB
~~~

- `--max-used-space`: caps the amount of cache kept.
- `--min-free-space`: targets remaining free disk space.
- `--reserved-space`: cache floor retained before pruning policies, depending on backend.

These options govern **cache** by policy rather than touching database volumes. Never apply `8GB`/`20GB`/`2GB` verbatim as a universal standard; on a small host, `--min-free-space 20GB` may be unachievable.

### 8.6. Build Cache Mounts Can Also Be Pruned

A Dockerfile may contain:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
~~~

This is an **illustrative Dockerfile snippet**, not enough to build a standalone app. The cache mount at `/root/.cache/pip` is **BuildKit cache**, not a container runtime Docker named volume. Per Docker docs, `docker system prune` can also clean eligible BuildKit cache mounts.

With `docker buildx prune`, you can filter by record type, e.g.:

~~~bash
# Filter illustration only; do not run without confirming the selected builder.
docker buildx prune --filter "type=exec.cachemount"
docker buildx prune --filter "type!=exec.cachemount" --filter "until=168h"
~~~

The `exec.cachemount` type helps identify cache origin. Clearing cache mounts can force `pip`/`npm`/`apt` to re-download dependencies on the next build; it is **not** a way to reset database/runtime volume data.

### 8.7. Local Build Cache Differs from Registry Cache

A Buildx pipeline may use external cache:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  .
~~~

This is illustrative syntax; the registry URL is fictional and requires appropriate access. Deleting local BuildKit cache **does not delete cache artifacts pushed to the registry**. Conversely, deleting a cache reference on the registry does not automatically purge records on a local BuildKit builder.

To clean remote registry artifacts, use the registry's lifecycle/retention policies while retaining release-linked manifests/attestations/SBOMs for required periods. Never run `docker builder prune` and claim all copies of build data are gone.

### 8.8. A Buildx Builder Instance Differs from Build Cache Records

`docker buildx rm BUILDER_NAME` **removes the builder instance/configuration**, potentially affecting cache/state depending on driver and options. It should **not** be used as a substitute for `docker buildx prune` when you only want to clean old cache records.

On a shared CI builder, deleting the builder can break pipelines or force infrastructure reprovisioning. Prefer managing retention/GC on the designated builder and backing up required configurations before decommissioning.

## 9. `docker system prune`: One Command, Multiple Resource Types Affected

`docker system prune` is a composite command. It is not scoped to the Compose project in the current directory; it evaluates the **entire Docker Engine targeted by your active Docker context**.

### 9.1. What Does Default `system prune` Remove?

~~~bash
# DESCRIPTION ONLY; DO NOT run on a shared Engine without review.
docker system prune
~~~

Per current Docker documentation, default mode can remove:

- **All eligible stopped containers**.
- **Custom networks unused by any container**.
- **Dangling images**.
- **Unused build cache**, potentially including BuildKit cache mounts.

**Named volumes are not deleted by default**, and anonymous volumes are not pruned unless `--volumes` is enabled. Still, removed stopped containers can hold data never placed in a volume or forensic clues; never call `system prune` a "cache-only cleanup."

### 9.2. `-a` Expands Image Scope, Not Every Data Type

~~~bash
docker system prune -a
~~~

With `docker system prune`, `-a`/`--all` widens images from dangling to **all unused images** (including tagged images with zero referencing containers). Because stopped containers are removed during the same `system prune`, additional images become unused; hence the sweep can be broader than running `image prune -a` prior to removing stopped containers.

**Never equate `-a` here with `docker volume prune -a`.** `-a` on `system prune` does not expand to all named volumes.

### 9.3. `--volumes` Adds Anonymous Volumes

~~~bash
# WARNING: may lose data in unreferenced anonymous volumes.
docker system prune --volumes
~~~

Docker documentation states that `--volumes` on **system prune** additionally cleans **unused anonymous volumes**. It is **not** equivalent to `docker volume prune --all`, which can also delete unused named volumes.

### 9.4. `-a --volumes` Has Broad Scope and High Risk

~~~bash
# ANALYSIS ONLY; unconditional execution discouraged:
docker system prune -a --volumes
~~~

This combination can clean **stopped containers, unused custom networks, unused tagged images, unused build cache, and unused anonymous volumes**. Because it operates Engine-wide, it can impact multiple projects simultaneously and force re-pulls/rebuilds for rollbacks and subsequent deployments.

**Named volumes are not automatically pruned by this command per current docs**, yet data **in stopped container writable layers** and **anonymous volumes** can still be lost. If someone later runs `docker volume prune --all`, named volumes left unattached after `down`/container cleanup can be deleted.

### 9.5. `system prune` Impact Matrix

| Object | `system prune` | `system prune -a` | `system prune --volumes` | `system prune -a --volumes` |
| --- | --- | --- | --- | --- |
| Stopped containers | Yes | Yes | Yes | Yes |
| Unused custom networks | Yes | Yes | Yes | Yes |
| Dangling images | Yes | Yes | Yes | Yes |
| Unused tagged images | No | **Yes** | No | **Yes** |
| Unused BuildKit/build cache | Yes | Yes | Yes | Yes |
| Unused anonymous volumes | No | No | **Yes** | **Yes** |
| Unused named volumes | No | No | No | No |
| Bind-mounted host directories | Not directly | Not directly | Not directly | Not directly |

**Caveat:** Docker/BuildKit only remove objects eligible per ref/GC state; the table describes type scope, **not a guarantee everything will be deleted**. Registry artifacts and remote hosts remain outside the local Engine's scope.

### 9.6. `--force` Only Skips the Prompt; It Does Not Make Cleanup Safer

~~~bash
docker system prune -af --volumes
~~~

This illustrates a **combination to avoid running out of habit**: `-f`/`--force` only bypasses confirmation. It adds no backups, shows no exact preview list, and does not restrict scope by project.

If CI requires automated cleanup, design retention by owner/age/labels and cache budgets with monitoring and rollback policies. Never run `-af --volumes` nightly host-wide without strict scope boundaries.

### 9.7. Filters Do Not Turn `system prune` into Single-Project Cleanup

~~~bash
# Shows how filtering works; does not replace an inventory:
docker system prune --filter "until=168h"
docker system prune --filter "label=training.project=gc-lab"
~~~

Object types have **different filter support**, and labels on images/containers/networks/volumes are not guaranteed to match across a Compose project. Caches are also managed by builders with their own filters.

**Especially:** never rely on `system prune` filters as a guarantee of cleaning *only* one Compose project. To decommission an application, prefer project-scoped Compose commands and targeted removal of reviewed resources.

## 10. Docker Compose `down`: Project Scope and the `-v`, `--rmi` Pitfalls

A Compose project normally owns service containers, networks, declared named volumes, and may reference externally built/pulled images. This is why many workflows should start at the **Compose project lifecycle** rather than Engine-wide `system prune`.

### 10.1. Default `docker compose down`

~~~bash
docker compose -p demo-app ps -a
docker compose -p demo-app down
~~~

`down` stops and removes:

- Containers of services in the Compose model.
- The default network and networks owned by the Compose project as applicable.

Per Compose documentation, **anonymous volumes are not deleted by default**, yet lack stable names to automatically reattach on the next `up`. **Named volumes are kept by default.** Networks/volumes declared `external: true` fall outside `compose down` deletion scope.

Never assume `down` cleans only stopped containers; it **stops running services**, causing service disruption. In production, require a maintenance/rollback plan first.

### 10.2. `docker compose down -v` Deletes Project Data

~~~bash
# DANGEROUS if the project holds databases/storage:
docker compose -p demo-app down --volumes
~~~

`-v`/`--volumes` on `compose down` can delete **named volumes declared in the Compose file's `volumes` section** as well as **anonymous volumes attached to containers**. This is one of the cleanup actions capable of directly destroying persistent data.

Volumes declared `external` are not deleted by `compose down`; however, Engine-level `docker volume rm` or `docker volume prune --all` still require separate governance.

**Key difference:** `docker rm -v` only cleans anonymous volumes tied to a container, whereas `docker compose down -v` can delete named volumes declared by the project. Never assume the same `-v` flag gives them identical scope.

### 10.3. `--rmi local` or `all` Removes Project-Scoped Images

~~~bash
# Understand impact fully before running:
docker compose -p demo-app down --rmi local
docker compose -p demo-app down --rmi all
~~~

Per Compose CLI:

- `--rmi local`: removes service images **without a custom tag**.
- `--rmi all`: removes **images used by services**, subject to Engine references.

Images shared with other projects or referenced by other containers may fail to delete completely. Removing service images forces the next `up` to re-pull, affecting rollback and offline deployments.

`--rmi` does not delete named volumes or build cache. Cleaning build cache requires separate builder/cache procedures.

### 10.4. `--remove-orphans` Does Not Mean "Delete Unknown Containers"

~~~bash
docker compose -p demo-app down --remove-orphans
~~~

This removes **orphan containers** recognized by Compose as belonging to the same project whose service is no longer in the active configuration file. Useful when renaming services or dropping an override/profile.

**Caution:** an orphan may be a stateful or running service omitted from your Compose model only because you passed the wrong `-f`, profiles, or working directory. Verify the Compose project name and effective Compose files before adding `--remove-orphans`.

### 10.5. Cleaning Just One Service: Do Not Force-Down the Whole Stack

If the goal is replacing/recreating a single service, do not `down` the entire project; use service-level Compose commands once dependencies are understood:

~~~bash
docker compose -p demo-app ps -a
docker compose -p demo-app stop api
docker compose -p demo-app rm api
~~~

The commands above are **examples**, valid only if service `api` exists and may be stopped/removed. `docker compose rm` removes stopped service containers; it does not clean all images/volumes across the Engine.

When updating image/config, `docker compose up -d --no-deps api` can recreate just that service without starting dependencies, provided you have a readiness/dependency plan; that is a deployment operation, not a prune command.

### 10.6. Same Project Name in the Wrong Directory Is Risky

Compose relies on project name, labels, and YAML files to identify resources. Running:

~~~bash
docker compose -p demo-app down
~~~

inside **another project's Compose directory** can produce unintended results. Always specify `--project-directory`/`-f` or run from the exact directory holding the right Compose file; inspect `docker compose config` and `docker compose ps` before cleaning up.

**Do not guess network/volume names from directory names** or assume every resource with a similar prefix shares the same owner.

### 10.7. Compose `--dry-run` Applies Only to Supported Compose Commands

Docker Compose V2 offers a **global `--dry-run` option** for supported CLI operations:

~~~bash
# Example checking the plan without changing the stack; verify CLI version.
docker compose --dry-run -p demo-app down
~~~

Supported operations and dry-run output vary by version. This is a **Compose CLI dry-run**, **not** `docker system prune --dry-run` (which has no universal equivalent). Dry-run output is helpful, yet you must still review volume data and script/hook side effects.

## 11. Comparison Table of Cleanup Commands and Real Scopes

| Command | Target | Default scope | Key risks to note |
| --- | --- | --- | --- |
| `docker rm NAME` | Named container | One stopped container | Loses container writable layer and logs |
| `docker rm -f NAME` | Named container | Can kill running container | Disruption, skips graceful shutdown |
| `docker rm -v NAME` | Container + linked anonymous volumes | One container | Can lose anonymous volume data |
| `docker container prune` | Stopped containers | Whole Engine | Deletes postmortem containers; drops image/volume refs |
| `docker image rm TAG` | Specific tag/image | One image reference | May only untag; affects rollback |
| `docker image prune` | Dangling images | Whole Engine | Old image cache may be lost |
| `docker image prune -a` | Unused images, including tagged | Whole Engine | Deletes tagged release images kept for rollback |
| `docker volume rm NAME` | Named/anonymous volume | One unreferenced volume | **Can delete durable data** |
| `docker volume prune` | Unused anonymous volumes | Whole Engine | Anonymous volumes can still hold real data |
| `docker volume prune -a` | Unused named + anonymous volumes | Whole Engine | **Very easy to accidentally delete DB volumes after `down`** |
| `docker network rm NAME` | Named network | One unused network | Missing network dependency on redeploy |
| `docker network prune` | Unused custom networks | Whole Engine | Deletes pre-created networks; breaks future deploys |
| `docker builder prune` | Build cache | Builder/Engine cache | Slower rebuilds; re-downloading dependencies |
| `docker buildx prune` | BuildKit cache | **Selected builder** | Impacts CI if builder is shared |
| `docker system prune` | Stopped containers, dangling images, unused networks, build cache | Whole Engine | Not just cache deletion |
| `docker system prune -a` | Above + unused tagged images | Whole Engine | Deletes rollback release images |
| `docker system prune --volumes` | Default + unused anonymous volumes | Whole Engine | Anonymous volume data can be lost |
| `docker compose -p X down` | Containers, networks of project X | Compose project/model | Stops services; named volumes kept by default |
| `docker compose -p X down -v` | Containers/networks + project volumes | Compose project/model | **Can delete named database volumes** |
| `docker compose -p X down --rmi all` | Containers/networks + service images | Compose project/model, subject to image refs | Forces image re-pull; loses local rollback copy |

**Critical point:** "Scoped to Compose project" does not guarantee 100% safety. A project may run a production database, a named volume may still be needed after service `down`, or an image may be shared with another workload. **Verify actual owners and dependencies**, never just project names.

### 11.1. Which Command Reclaims the Most Space?

There is no fixed ranking:

- Large container writable layers or unrotated logs → removing the right old containers can reclaim a lot.
- Many stale unused image layers/tags → image cleanup can be substantial.
- Large DB volumes → volume cleanup may free the most space yet carries the **highest data-loss risk**.
- Frequent CI builds without BuildKit GC → buildx cache may dominate disk usage.
- Many networks using tiny disk → `network prune` will rarely solve "no space left on device."

Base decisions on **`docker system df -v`**, `docker buildx du`, OS disk metrics, and data classification rather than picking the most aggressive command by habit.

## 12. Safe Lab: Create Isolated Resources, Verify References, Clean Up by Name

This lab uses zero Engine-wide `prune` commands. The goal is to **demonstrate reference relationships directly**, then clean up only the container/volume/network you created. If the Docker host is shared with production, run this only with authorization, the right Docker context, and permission to create/delete test resources.

### 12.1. Ensure Names Do Not Collide with Existing Resources

Pick dedicated lab names:

~~~text
Container: engine-gc-lab-writer
Volume:    engine-gc-lab-data
Network:   engine-gc-lab-net
Image tag: engine-gc-lab:demo
Label:     training.project=engine-gc-lab
~~~

**Before creating**, verify:

~~~bash
docker context show
docker ps -a --filter "name=engine-gc-lab"
docker volume ls --filter "name=engine-gc-lab"
docker network ls --filter "name=engine-gc-lab"
docker image ls engine-gc-lab
~~~

If any name already exists, **do not overwrite or delete it**; pick another set of names and replace them consistently throughout the lab. Use Docker Desktop/Engine in a dev or lab host, never a production context just because commands work there.

### 12.2. Create a Dedicated Named Volume and Network

~~~bash
docker volume create \
  --label "training.project=engine-gc-lab" \
  engine-gc-lab-data

docker network create \
  --label "training.project=engine-gc-lab" \
  engine-gc-lab-net
~~~

These two commands create only the **lab objects**, with no containers using them yet. Next:

~~~bash
docker volume inspect engine-gc-lab-data
docker network inspect engine-gc-lab-net
~~~

For real ownership/retention governance, maintain ownership conventions beyond labels alone. Never rely on labels as absolute deletion protection.

### 12.3. Create a Container That Writes Data and Exits

~~~bash
docker run --name engine-gc-lab-writer \
  --label "training.project=engine-gc-lab" \
  --network engine-gc-lab-net \
  --mount type=volume,source=engine-gc-lab-data,target=/data \
  alpine:3.21 sh -c "echo lab-value > /data/lesson.txt"
~~~

This pulls `alpine:3.21` if absent. The container runs a simple shell command, writes a file in the volume, and exits with expected exit code 0. **Do not** pass `--rm` here because we want to observe the stopped container remaining.

Verify:

~~~bash
docker ps -a --filter "name=engine-gc-lab-writer"
docker inspect --format '{{json .Mounts}}' engine-gc-lab-writer
docker inspect --format '{{.Image}}' engine-gc-lab-writer
docker network inspect engine-gc-lab-net
~~~

Important observations:

- The stopped container still retains its record, mount reference, and image reference.
- The named volume persists and holds `lesson.txt`.
- Image `alpine:3.21` does not become unused because the lab container still references it (and other containers may use it too).
- The network may still list endpoints/references for the stopped container; inspect actual state on your Engine.

### 12.4. Read the Named Volume from a Temporary Container

~~~bash
docker run --rm \
  --mount type=volume,source=engine-gc-lab-data,target=/data,readonly \
  alpine:3.21 cat /data/lesson.txt
~~~

Expected output: `lab-value`. The temporary reader container is removed on completion via `--rm`; the named volume loses no data. This illustrates how data tied to a **volume** outlives individual containers.

This command exposes no host ports, grants no `--privileged` mode, and mounts no Docker socket. Outside Bash, multi-line continuation may need to be entered on one line or adapted to your shell's syntax.

### 12.5. Test Behavior While the Volume Is Still Referenced by a Container

**Only with the lab volume**, try the following to observe reference-protection errors:

~~~bash
docker volume rm engine-gc-lab-data
~~~

Because `engine-gc-lab-writer` still exists and attaches the volume, Docker normally **refuses to delete a volume in use**. This is the expected container → volume reference guard. If not on a lab host or if you see unexpected behavior, stop the test, check context/IDs, and do not continue cleanup actions.

**Never repeat this command on real volumes**, and never delete mountpoints directly to "bypass" Docker's safety check.

### 12.6. Remove Only the Stopped Container; Observe the Volume Remains

~~~bash
docker rm engine-gc-lab-writer
docker ps -a --filter "name=engine-gc-lab-writer"
docker volume ls --filter "name=engine-gc-lab-data"
~~~

Expected: the container disappears while the **named volume stays**. Read again:

~~~bash
docker run --rm \
  --mount type=volume,source=engine-gc-lab-data,target=/data,readonly \
  alpine:3.21 cat /data/lesson.txt
~~~

Seeing `lab-value` again proves the difference between **removing a container** and **deleting named volume data**.

### 12.7. Use Labels to Verify Ownership Before Cleanup

~~~bash
docker volume ls --filter "label=training.project=engine-gc-lab"
docker network ls --filter "label=training.project=engine-gc-lab"
docker ps -a --filter "label=training.project=engine-gc-lab"
~~~

These commands are **read-only** for objects carrying the lab label. The external `alpine:3.21` image **does not** automatically inherit this label just because the container had it. Do not use image prune label filters assuming they will match container labels.

### 12.8. Remove Only the Lab Named Volume and Network When Done

**Run only after saving anything needed and confirming the exact lab names.** This deletes the test data:

~~~bash
docker volume rm engine-gc-lab-data
docker network rm engine-gc-lab-net
~~~

Removing the volume deletes `lesson.txt`. In production, require backup/restore/approval before doing the equivalent; never use `down -v` or `volume prune -a` to delete a single known volume.

### 12.9. Creating and Removing a Custom Image Tag Without Losing the Base Image

If `alpine:3.21` is already local from the lab:

~~~bash
docker image tag alpine:3.21 engine-gc-lab:demo
docker image ls engine-gc-lab
docker image inspect --format '{{.Id}}' engine-gc-lab:demo
docker image inspect --format '{{.Id}}' alpine:3.21
docker image rm engine-gc-lab:demo
~~~

Two tags can point to the **same image ID**. Removing only `engine-gc-lab:demo` leaves `alpine:3.21`'s bytes intact because the original tag still references them. Never delete `alpine:3.21` in the lab if other workloads use it.

This demonstrates a crucial lesson: **`docker image rm` on one tag does not necessarily free disk space**.

### 12.10. Compare Disk Usage Before and After the Lab

~~~bash
docker system df -v
docker buildx du
~~~

Results may change little because the lab is tiny, image layers are shared, or builder cache stays separate. Never run `docker system prune -a --volumes` just to force the numbers to move.

**What did we learn?** Stopped containers still hold references; named volumes are not deleted by `docker rm`; image tags do not represent independent bytes; targeted cleanup by name/owner has a much narrower scope than global `prune`.

## 13. Risk-Based Cleanup Workflow: Measure, Verify, Clean Layer by Layer

When freeing disk space on a Docker host, follow an evidence-based workflow rather than reaching for one global command.

~~~mermaid
flowchart TD
    A["Disk nearly full / cleanup needed"] --> B["Confirm Docker context and host owner"]
    B --> C["system df -v + buildx du + OS disk metrics"]
    C --> D{"Where is space concentrated?"}
    D -->|Build cache| E["Pick right builder, cache retention/GC"]
    D -->|Stopped containers| F["Check owner, artifacts, writable layer, logs"]
    D -->|Images| G["Check active refs, rollback retention, tags/layers"]
    D -->|Volumes| H["Check dataset/backups/refs, approval authority"]
    D -->|Networks| I["Check endpoints/external dependencies"]
    E --> J["Pick narrow target and matching filters"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Review/approval before destructive command"]
    K --> L["Delete in small batches, record results"]
    L --> M["df -v + app/restore checks"]
    M --> N{"Goal met?"}
    N -->|Yes| O["Finish, record audit"]
    N -->|No| C
~~~

### 13.1. Step 1 — Confirm Docker Context/Engine

~~~bash
docker context show
docker version
docker info --format '{{.Name}} {{.DockerRootDir}}'
~~~

A laptop can control a remote production Engine via Docker context without the user noticing. **Every subsequent prune command applies to the connected daemon**, not necessarily the local terminal machine.

On Docker Desktop, Docker data generally lives in a VM/disk image and host-visible disk usage may differ from `docker system df`. `DockerRootDir` identifies the daemon's storage root, yet is **not** an invitation to delete subdirectories underneath it.

### 13.2. Step 2 — Identify Which Group Consumes Space

~~~bash
docker system df -v
docker buildx ls
docker buildx du
docker ps -a --size
~~~

`docker ps -a --size` reports writable layer/virtual sizes per Docker, not total volume or bind-mount usage of the container. Never look at a container's `SIZE` column and conclude its database volume is only a few KB.

On Linux hosts, OS tools like `df -h` and disk/inode utilities complete the picture; never (ever) run `rm -rf /var/lib/docker` to fix "no space left on device."

### 13.3. Step 3 — Verify Resource Ownership and Retention Period

At minimum, record:

~~~text
Docker context / host:
Object type / exact ID:
Object owner / Compose project:
Running/stopped status:
Referenced by:
Data importance:
Backup and restore verified:
Retention deadline:
Expected reclaimed space:
Rollback consequence:
Approver:
~~~

**Never delete when the owner is unknown.** If an object lacks useful labels or tags, inspect `docker inspect`, Compose metadata, and deployment history. Missing metadata is a **reason to investigate further**, not proof of "trash."

### 13.4. Step 4 — Choose the Narrowest Possible Command

Examples:

| Actual need | Preferred approach |
| --- | --- |
| One unneeded stopped test container | `docker rm TEST_CONTAINER` |
| One unused test image tag | `docker image rm TEST_IMAGE:TAG` |
| One backed-up, decommissioned test volume | `docker volume rm TEST_VOLUME` |
| One custom bridge network with no endpoints | `docker network rm TEST_NETWORK` |
| Personal builder consuming heavy cache | `docker buildx du` then policy-based `buildx prune` |
| Clean a dev Compose project keeping data | `docker compose -p PROJECT down` **without `-v`** |
| Clean a fully retired, backed-up Compose project | Review `down -v`/`--rmi` piece by piece, never by default |
| Clean whole multi-team Engine | Only via reviewed policy with filters/retention/backups and maintenance window |

In production, sometimes **you should not delete right away** even if disk is nearly full: expanding capacity temporarily, offloading logs/backups, or throttling concurrent builds may be safer than deleting unverified data.

### 13.5. Step 5 — Record Before/After and Test Functionality

After cleaning one small batch:

~~~bash
docker system df -v
docker ps -a
docker volume ls
docker network ls
~~~

Check service health, logs, network connectivity, data readability, backups/restores, and build times. For rollback readiness, verify images remain pullable from the registry or digest artifacts remain intact; never assume `docker start` alone recovers a removed container.

## 14. Common Dangerous Misconceptions

### 14.1. "The Container Exited, So Anything Can Be Deleted"

False. A stopped container may hold the **only writable layer** containing unexported processing results, or serve as a postmortem container for crash investigation. It may also reference a named/anonymous volume holding a database.

**Action:** inspect mounts, logs, owner, and job status before removing; back up data worth keeping; avoid `rm -f` unless necessary.

### 14.2. "Pruning Images Will Delete the Database Volume Too"

Wrong scope: `docker image prune` acts on images, not named volumes. However, a sequence like `compose down -v` or `volume prune -a` afterward can delete volumes. Analyze the **entire runbook**, not just one isolated command.

### 14.3. "`docker volume prune -a` Only Deletes Volumes Never Used"

False. The criterion is **referenced by no container at the time of pruning**, not "never held data." A named volume created a year ago with an incomplete backup that was just detached becomes eligible for deletion.

### 14.4. "`docker system prune --volumes` Deletes All Named Volumes"

Per current Docker documentation, **no**: `--volumes` on `system prune` adds **unused anonymous volumes**. Expanding to unused named volumes is the scope of `docker volume prune --all` or targeted `docker volume rm`.

**However:** that does not make `system prune --volumes` harmless. It still removes stopped containers, cache, eligible images/networks, and anonymous volume data.

### 14.5. "`docker image prune -a` Deletes Running Images"

By default the Engine never prunes an image still referenced by a container, whether running or stopped. However, **unused release images** kept for rollback can be deleted; verify retention policies.

### 14.6. "Named Volumes Are Automatically Protected by Docker Because They Have Names"

Docker protects a volume while a container references it, not simply because it has a name or important data. `docker volume prune --all` can delete **unused named volumes**. A named volume is not a backup.

### 14.7. "Build Cache Is Not Application Data, So Wipe It All"

Wiping build cache can force pipelines to re-download gigabytes of dependencies or rebuild for hours, causing outages via registry/rate limits. Cache is not durable business data, yet remains an **operational resource** requiring budgets and GC policies.

### 14.8. "Prune Won't Touch Production Because I'm in a Dev Folder"

False. The Docker CLI targets the **active Docker daemon/context**, not the terminal's working directory. `docker system prune`/`docker image prune` never restrict themselves to the nearest Compose file's project.

### 14.9. "Adding `-f` So the Script Doesn't Hang Is Safe"

`--force` only skips the confirmation prompt. With a buggy filter or wrong Docker context, `prune -f` can immediately destroy irrecoverable resources. Automation requires RBAC/access control, strict scope, metrics, logging, and approval gates.

### 14.10. "Seeing 15 GB Reclaimable Images Means Freeing Exactly 15 GB"

Not necessarily. Layers/cache may be shared across images/build records, and filesystem allocation varies by storage backend; the output is an Engine-level estimate. Measure actual disk after cleanup and never add `SIZE` rows like independent files.

### 14.11. "Removing a Volume from Compose Automatically Deletes the Old Data"

Editing a Compose file does not delete an existing named volume; that acts as a data-protection behavior. Yet if someone later runs `docker volume prune --all`, the unreferenced volume may be deleted. Maintain explicit data decommissioning procedures.

### 14.12. "Deleting a Network Fixes Connectivity Bugs"

Deleting a bridge network will not fix misconfigured DNS/service discovery; it can worsen things by removing a network dependency. First inspect network membership, container status, and application listening addresses.

## 15. Troubleshooting When Cleanup Fails or the Disk Stays Full

### 15.1. `docker rm` Reports the Container Is Running

Cause: you are trying to remove a running container. Check:

~~~bash
docker ps -a --filter "name=CONTAINER_NAME"
docker logs --tail 100 CONTAINER_NAME
docker inspect --format '{{.State.Status}}' CONTAINER_NAME
~~~

If decommissioning is approved, use `docker stop` with a graceful period first, then `docker rm`. Never switch to `rm -f` just because of the "container is running" error.

### 15.2. `docker image rm` Reports Image Referenced by a Container

A stopped container or image alias may hold a reference. Check:

~~~bash
docker ps -a --filter "ancestor=IMAGE_REF"
docker image inspect IMAGE_REF
~~~

If the container still holds value, keep the image. If the container is eligible for removal, clean the container **by ID** after review, then retry. Do not force `docker image rm -f` to bypass dependency checks blindly.

### 15.3. `docker volume rm` Reports `volume is in use`

A stopped container can also hold a volume reference. Read:

~~~bash
docker volume inspect VOLUME_NAME
docker ps -a --filter "volume=VOLUME_NAME"
~~~

Depending on Docker API/CLI version, the `volume=` filter finds containers using that volume; you can also run `docker inspect --format '{{json .Mounts}}'` on suspected containers. Remove the container only if data is backed up and the owner agrees.

**Never** run `rm -rf` on Docker's volume mountpoint to force deletion while the Engine manages the volume.

### 15.4. `docker network rm` Reports Active Endpoints

Check:

~~~bash
docker network inspect NETWORK_NAME
docker ps -a
~~~

If endpoints remain attached, verify which services use them. Never disconnect a production database or gateway network just to delete an old name. If a Compose network is `external: true`, the owner may be **shared infrastructure**, not the current app.

### 15.5. Disk Remains Full After `docker system prune`

Possibilities:

1. **Named volumes** hold large databases/uploads that `system prune` leaves untouched.
2. **Running containers** still have large writable layers/logs.
3. Buildx cache lives on a **different builder** or remote builder untouched by the current command.
4. Docker Desktop VM disk allocation has not shrunk on the host filesystem despite space freed inside the VM.
5. Bind mounts/host directories, registry storage, or OS logs sit outside Docker-managed volumes/cache accounting.
6. Many image layers/cache records remain referenced or shared.
7. The host exhausted **inodes** rather than bytes; check with OS tools.

**Never keep running more aggressive prunes by instinct.** Repeat the inventory, inspect the actual storage backend, and consult owners before touching named volumes or host filesystems.

### 15.6. Builds Suddenly Slow Down After Pruning

This is expected when BuildKit cache records/mounts are removed. Check:

- Was the active builder switched?
- Which cache records remain in `docker buildx du`?
- Did Dockerfile/lockfile changes invalidate cache?
- Are package managers re-downloading dependencies from the Internet?
- Is external `--cache-from` valid with proper registry access?
- Is a CI retention policy pruning too aggressively between builds?

Configure appropriate cache budgets, retention, and external caches rather than disabling GC entirely. Never use `docker volume prune` to "fix slow build cache"—they are completely different object types.

### 15.7. Docker Desktop Reports Different Disk Usage Than `docker system df`

Docker Desktop may store Linux backend data inside a virtual disk image. Reclaiming filesystem blocks inside the Engine does not always shrink the VM image file immediately on the host. Consult current Docker Desktop guidance on **disk image location/size and reclamation**; never manually delete VM backing files while the Engine is running.

### 15.8. No Built-In Undo After Pruning

After `docker volume rm` or `docker volume prune`, Docker provides no "undo" button to recover deleted data. Recovery relies on storage-layer backups/replication. Images may be re-pulled if still in a registry; if never pushed or deleted from the registry, built artifacts may be lost. Cache can be rebuilt at a time/compute cost.

**Safeguards must happen before deletion**, not after noticing `prod` in the volume name.

## 16. Case Studies: Selecting the Right Objects to Clean

### Case A — Classifying Objects and Impact

A Docker Engine contains:

~~~text
Container web-1       running, uses image web:v2 and network app_default
Container web-old     exited, uses image web:v1, named volume uploads
Image web:v1          tagged, referenced by web-old
Image web:v2          tagged, referenced by web-1
Image old-test:v1     tagged, no container reference
Volume uploads        named, contains customer files
Volume tmp-abcdef     anonymous, no container reference
Network app_default   used by web-1 and web-old
Network old-ci        custom, no container reference
Build cache records   15 GB, builder selected in CI
~~~

For **each** command below, identify which objects **could** be eligible for deletion and which data must be protected:

1. `docker container prune`
2. `docker image prune`
3. `docker image prune -a`
4. `docker volume prune`
5. `docker volume prune --all`
6. `docker network prune`
7. `docker system prune`
8. `docker system prune -a --volumes`
9. `docker buildx prune` on the selected CI builder

**Key insight:** `container prune` can delete `web-old`, leaving `web:v1` and volume `uploads` unreferenced; in subsequent cleanup steps, `image prune -a` can remove the tagged image and `volume prune --all` can wipe `uploads`. Since `uploads` holds customer files, this sequence **must never** be automated without verified backups and approval.

### Case B — Why Default `volume prune` and `-a` Differ

Given two volumes:

~~~text
orders-db     named, unreferenced by containers, holds an incomplete DB backup
anon-xyz      anonymous, unreferenced by containers, holds only test scratch
~~~

Answer:

- Which volume does default `docker volume prune` target?
- Which volumes can `docker volume prune -a` target?
- Does `docker system prune --volumes` automatically delete `orders-db`?
- Why is `orders-db` being unused by containers **insufficient** to approve deletion?
- How must backups be verified before decommissioning a database volume?

### Case C — A Stopped Container Holding References

Using the lab in Section 12:

1. Create `engine-gc-lab-data` and `engine-gc-lab-writer`.
2. Verify the container exited yet still has the `/data` mount.
3. Why is `docker volume rm engine-gc-lab-data` rejected while the stopped container still references it?
4. After `docker rm engine-gc-lab-writer`, is the volume deleted automatically?
5. Read `lesson.txt` again using an ephemeral container before deciding to delete the volume.
6. Explain the difference between `docker rm -v` and `docker compose down -v`.

**Criterion:** never use `docker volume prune --all` to remove a single known lab volume.

### Case D — Accurately Assessing Compose Cleanup Impact

Project `shop-prod` has:

~~~yaml
services:
  api:
    image: example/api:2
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

This is an architectural example; the image/API lacks required production configuration. Compare:

1. `docker compose -p shop-prod stop api`
2. `docker compose -p shop-prod rm api`
3. `docker compose -p shop-prod down`
4. `docker compose -p shop-prod down --rmi local`
5. `docker compose -p shop-prod down -v`
6. `docker compose -p shop-prod down --rmi all -v`

Specify which commands **stop the database**, which **delete the data volume**, and which **affect only the API container/image**. Do not run this example on a real environment; use it for risk analysis.

### Case E — Cleaning Build Cache Without Deleting Databases

Suppose `docker system df -v` shows:

~~~text
Build cache: 95 GB
Named DB volumes: 240 GB
Unused tagged images: 12 GB
Stopped test containers: 0.8 GB
~~~

Requirement: reclaim roughly 25 GB for new CI builds without losing DB data or deleting rollback images.

1. Why is `docker volume prune -a` the wrong choice?
2. Why might `docker system prune -a` delete more than intended?
3. Which **read-only** commands identify the Buildx builder and reclaimable cache?
4. Which retention flags in `docker buildx prune` fit a disk budget requirement?
5. Which metrics and acceptable build-time impact will you check post-cleanup?
6. If the selected builder is remote/shared, whose approval is needed and how are other pipelines impacted?

### Case F — Image Tag Kept for Rollback

Image `web:v1` has no running containers, while `web:v2` serves current production. Someone proposes:

~~~bash
docker image prune -a
~~~

Determine:

- If stopped container `web-old` still references `web:v1`, is the image eligible for pruning?
- If `web-old` is deleted, what changes?
- Why does `web:v1` retain rollback value even with zero containers using it?
- Does the registry still hold the digest/image to re-pull? Is it signed/integrity-checked?
- What retention policy is needed before removing old releases from the host?

### Case G — Docker Context Pointing to the Wrong Host

An engineer is in `~/local-project`, yet `docker context show` returns `prod-remote`. They want to clean "local junk" using:

~~~bash
docker system prune -af --volumes
~~~

Explain which Docker Engine will be affected, why working directory does not limit scope, and what checks/approvals are required beforehand. Propose **read-only** commands to verify context, running resources, volume data, and builders.

### Case H — Finding Space Consumers After Pruning

After `docker system prune`, the OS still reports the disk 92% full. List sources to check:

- Running container logs/writable layers.
- Named volumes and bind-mounted host directories.
- Remote/alternate Buildx builders.
- Docker Desktop VM backing disk and reclaim behavior.
- Image layers/cache records still shared/referenced.
- Host logs, registry storage, inode exhaustion.

Propose an investigation sequence using `docker system df -v`, `docker buildx du`, and OS tools instead of blindly running `volume prune --all`.

### Case I — Designing a Retention Policy for a Development Team

A team runs 20 projects on a dev Docker host with these data categories:

~~~text
CI build cache                  reconstructible, yet builds take time
Disposable test containers      not needed after pipeline finishes
Release images N and N-1        needed for rollback
Dev database named volumes      keep until owner confirms deletion
Anonymous test volumes          can be cleaned after a grace period
Compose custom networks         clean when project ends
Production secrets/credentials  never put inside images/caches
~~~

Design a policy covering:

1. Owner/labels/retention per object type.
2. Cache budgets and free-disk thresholds per builder.
3. Conditions for deleting old release images and re-pullability from the registry.
4. Backup + restore drill procedures for named volumes.
5. Compose project decommissioning workflow.
6. Alerts before reaching critical disk thresholds.
7. Audit logs for automated cleanup and rollback handling.

**Requirement:** never choose a nightly `docker system prune -af --volumes` as the entire policy.

## 17. Pre-Deletion Operational Checklist

| Item | Question to answer | Action/evidence |
| --- | --- | --- |
| Docker context | Which host will the command run on? | `docker context show`, `docker info` |
| Owner | Which project/team owns the resource? | Labels, metadata, deployment inventory |
| Object type | Container/image/volume/network/cache? | `ls`/`inspect` for the right type |
| Status | Running, stopped, unused, dangling, in-use? | `ps -a`, references, `buildx du` |
| Data classification | DB, uploads, credentials, job results? | Data inventory and owner |
| Backups | Is the latest backup readable/restorable? | Restore drill, checksum, TTL |
| Resource sharing | Do multiple containers/tags/builders reference it? | Inspect refs, disk usage |
| Image rollback | Are old images needed for rollback/offline deploy? | Retention list, registry digest |
| Builder ownership | Local builder or shared CI/remote builder? | `docker buildx ls` |
| Prune scope | Which resources does the command affect; `-a`/`-v` set? | CLI help, inventory preview |
| Filters | Do labels and `until` match semantics for this object? | List with filters first |
| Confirmation | Is `-f` skipping the prompt? | Only in reviewed automation |
| Approval | Who authorized deleting this data? | Change ticket/maintenance window |
| Security | Are Docker API, secrets, or logs exposed? | Least privilege, restricted logging |
| Expected savings | Is this actually the major disk consumer? | `system df -v` and `buildx du` |
| Post-check | Do services/DBs/CI builds keep working? | Health/smoke tests and metrics |
| Audit | Are deleted IDs and decisions recorded? | Change record |
| Recovery | If cleanup goes wrong, where do we restore from? | Backups, registry, rebuild plan |

## 18. Quick Decision Table

| What do you want to do? | Command/area to consider | Command to avoid running blindly |
| --- | --- | --- |
| Delete one stopped test container | `docker rm TEST_CONTAINER` | Engine-wide `docker container prune` |
| Delete one test image tag | `docker image rm TEST:TAG` | Unfiltered `docker image prune -a` |
| Delete one backed-up test volume | `docker volume rm TEST_VOLUME` | Engine-wide `docker volume prune --all` |
| Clean one unused custom network | `docker network rm TEST_NETWORK` | `docker network prune` without owner review |
| Clean your own builder's cache | `docker buildx du` + policy-based `buildx prune` | `docker system prune -a --volumes` |
| Stop/clean a Compose project | `docker compose -p PROJECT down` | `down -v` while DB is still needed |
| Evict stale aged build cache | `builder/buildx prune --filter "until=..."` | Cleaning shared builder without approval |
| Free disk space without knowing the cause | `docker system df -v`, `buildx du` | Any `prune -f` |

### Command Selection Flowchart

~~~mermaid
flowchart TD
    A["Which resource to clean?"] --> B{"Container?"}
    B -->|Yes| C["ps -a, inspect, logs/volume refs"]
    C --> D["stop if running, then rm approved ID"]
    B -->|No| E{"Image?"}
    E -->|Yes| F["Check tags/digests/container refs/rollback"]
    F --> G["Targeted image rm or scoped prune"]
    E -->|No| H{"Volume?"}
    H -->|Yes| I["Check dataset, owner, backup, container refs"]
    I --> J["Targeted volume rm after approval"]
    H -->|No| K{"Network?"}
    K -->|Yes| L["network inspect, endpoints, external deps"]
    L --> M["rm specific network object"]
    K -->|No| N{"Build cache?"}
    N -->|Yes| O["buildx ls/du, selected builder, retention"]
    O --> P["builder/buildx prune per cache budget"]
    N -->|No| Q["Return to inventory before choosing system prune"]
~~~

## 19. Key Takeaways Summary

| Statement | True or false? | Reason |
| --- | --- | --- |
| `docker stop` deletes the container | **False** | Only stops the process; container remains |
| `docker rm` deletes the base image | **False** | Images are separate objects |
| `docker rm -v` deletes all named volumes of the container | **False** | Applies only to anonymous volumes |
| A stopped container can still hold references to images/volumes | **True** | Even without a running process |
| `docker image prune` cleans unused tagged images by default | **False** | Default cleans only dangling images |
| `docker image prune -a` can clean unused tagged images | **True** | Including rollback images if unreferenced by any container |
| `docker volume prune` cleans unused named volumes by default | **False** | Default cleans only anonymous local volumes |
| `docker volume prune -a` can delete unreferenced named volumes | **True** | Major data-loss risk |
| `docker network prune` cleans DB disk usage | **False** | Networks are not DB volumes |
| `docker buildx prune` deletes running containers and named volumes | **False** | Cleans build cache of the selected builder |
| `docker system prune` cleans only cache, not containers | **False** | Also cleans stopped containers, unused networks, dangling images |
| `docker system prune --volumes` deletes all unused named volumes | **False** | Per Docker docs, adds only anonymous volumes |
| `docker compose down` keeps named volumes by default | **True** | Unless another volume-deletion action occurs |
| `docker compose down -v` can delete DB named volumes | **True** | Deletes project-declared named volumes |
| `docker system df` is an exact preview of prune | **False** | Only an inventory/usage estimate |
| `prune -f` is safer because there is no prompt | **False** | Merely skips confirmation |

**Conclusion:** Docker has **five resource groups with distinct lifecycles**: containers, images, volumes, networks, and build cache. Cleaning properly requires knowing which resources are **still referenced**, which data is **irreplaceable**, which project/builder **owns** each object, and which `rm`/`prune`/`down` command **actually applies**. Start with `docker system df -v` and `docker buildx du`, prefer **removing explicitly identified objects**, and treat `docker system prune -a --volumes` as a high-scope operation requiring review—never as an automatic reflex when the disk fills up.

### Official References

- [Docker: Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Docker CLI: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker CLI: docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/)
- [Docker CLI: docker image rm](https://docs.docker.com/reference/cli/docker/image/rm/)
- [Docker CLI: docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/)
- [Docker CLI: docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/)
- [Docker CLI: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker CLI: docker network rm](https://docs.docker.com/reference/cli/docker/network/rm/)
- [Docker CLI: docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/)
- [Docker CLI: docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/)
- [Docker CLI: docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/)
- [Docker CLI: docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/)
- [Docker CLI: docker system df](https://docs.docker.com/reference/cli/docker/system/df/)
- [Docker CLI: docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/)
- [Docker CLI: docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker CLI: docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/)
- [Docker: Compose project names](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker: Build cache garbage collection](https://docs.docker.com/build/cache/garbage-collection/)
- [Docker: BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/)
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Docker Desktop disk usage settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
