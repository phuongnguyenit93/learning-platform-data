# `VOLUME` and the Consequences of Declaring Data Mount Points in an Image

## Objectives and Context

In the **Dockerfile** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we learned that an image is an artifact used to create containers. Real applications do not contain only code and libraries: they also have databases, uploads, caches, logs, and directories that must be writable at runtime. The `VOLUME` instruction in a Dockerfile lets the image author **mark one or more paths inside the container as volume mount points**. This decision directly affects how Docker creates containers, initializes data, and cleans up resources.

This knowledge connects to Docker Engine architecture, image layers, copy-on-write, Dockerfile/BuildKit, Compose, resource controls, and supply chain security. More importantly, it prevents the false assumption that declaring `VOLUME` means data is backed up, has a fixed name, or automatically reappears after every deployment.

After this lesson, you will be able to:

1. Write valid `VOLUME` syntax, read `.Config.Volumes` metadata, and distinguish **declaring a mount point in an image** from **selecting a mount source at runtime**.
2. Explain why Docker creates an **anonymous volume** when an image declares `VOLUME` and a container is started without an explicit data source mount.
3. Distinguish writable layers, anonymous volumes, named volumes, bind mounts, and `tmpfs` regarding initialization, sharing, recreation, and removal.
4. Explain **initial data seeding** from an image path into an empty volume, mount shadowing, and the `volume-nocopy` option.
5. Choose how to manage persistent storage via Docker CLI or Compose with proper plans for permissions, backup, restore, and cleanup.
6. Identify risks from `VOLUME` inherited from base images and differences between BuildKit and the legacy builder when modifying files after `VOLUME`.

> **Key message:** `VOLUME ["/data"]` only marks a **target path inside the container**. It does **not** name the volume, specify where `/data` resides on the host, configure backups, or guarantee that data will automatically reattach to the same volume after a container is deleted and recreated.

## 1. Why separate data from the container writable layer?

Each container normally has a **writable layer** stacked on top of read-only image layers. When a process modifies files at an unmounted path, changes live for that container's lifecycle. `docker restart` normally keeps the writable layer; removing the container with `docker rm` deletes it.

A Docker volume is storage whose lifecycle is independent of the writable layer. When mounted at `/data`, reads and writes under `/data` go to the **volume** rather than the union filesystem's upper layer. Volume data can survive container removal, though whether it persists depends on the volume type and **cleanup commands**.

```mermaid
flowchart TB
    SRC["Dockerfile and source code"] --> IMAGE["Image: read-only layers<br/>+ metadata VOLUME /data"]
    IMAGE --> CA["Container A"]
    IMAGE --> CB["Container B"]
    CA --> WA["Writable layer A"]
    CB --> WB["Writable layer B"]
    CA --> MA["Mount at /data"]
    CB --> MB["Mount at /data"]
    MA --> VA["Named / anonymous volume<br/>or bind mount"]
    MB --> VB["Separately configured volume<br/>or shared volume if specified"]
```

With `VOLUME`, the distinction is that **the image announces paths expected to use external storage outside the writable layer**. Whoever creates the container must still decide which volume to use, whether it is shared, and who manages the data lifecycle.

| Where data is written | Where does it come from? | Behavior on container deletion |
| --- | --- | --- |
| Writable layer | Created by Docker per container | Deleted with the container |
| Anonymous volume | Docker creates a volume with a random name | Usually persists on normal container removal; removed with `--rm`, `rm -v`, or volume pruning |
| Named volume | Docker volume with an explicitly given name | Usually persists until explicitly deleted |
| Bind mount | Host path specified at runtime | Host files are not deleted just because the container is removed |
| `tmpfs` | Temporary kernel-backed filesystem | Does not persist after mount/container ends |

`VOLUME` **does not turn the root filesystem read-only**. The rest of the container filesystem remains writable if runtime permissions allow; `read_only: true` or `docker run --read-only` is a separate mechanism.

## 2. Syntax and true meaning of `VOLUME`

Dockerfiles support JSON array form and string form:

```dockerfile
# Prefer explicit JSON array form.
VOLUME ["/data"]

# Or multiple paths:
VOLUME ["/data", "/var/log/myapp"]

# String form is also valid:
VOLUME /data
```

Include **only one** form in a real Dockerfile unless you genuinely intend to declare additional mount points. JSON array form requires **double quotes** per JSON rules: `VOLUME ['/data']` is invalid JSON syntax.

Example image with seed data:

```dockerfile
FROM alpine:3.22

RUN mkdir -p /opt/app /var/lib/demo-data \
    && printf 'schema=1\n' > /var/lib/demo-data/seed.txt \
    && printf 'application-binary-placeholder\n' > /opt/app/README.txt

VOLUME ["/var/lib/demo-data"]
CMD ["sleep", "600"]
```

Suppose this image is built as `local/volume10:1.0`. Inspect its metadata:

```bash
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'
```

Output typically looks like:

```json
{"/var/lib/demo-data":{}}
```

This is a **map of mount point paths**; nothing in it says data goes to a volume named `mydata`, disk `/dev/sdb`, or host directory `/srv/data`.

### 2.1. Distinguishing `VOLUME`, `RUN mkdir`, `COPY`, and `--mount`

| Syntax | Phase | Effect |
| --- | --- | --- |
| `RUN mkdir -p /data` | Image build | Creates a directory in image filesystem; **does not** declare a volume |
| `COPY seed.txt /data/` | Image build | Places files into an image layer, usable as seed data for a new volume |
| `VOLUME ["/data"]` | Image build | Records metadata requiring a mount point when creating a container |
| `docker run -v appdata:/data IMAGE` | Container creation | Selects **named volume** `appdata` as source |
| `docker run --mount type=volume,target=/data IMAGE` | Container creation | Requests an anonymous volume at `/data` |
| `docker run --mount type=bind,source=/srv/data,target=/data IMAGE` | Container creation | Selects host path `/srv/data` |
| `docker run --tmpfs /data IMAGE` | Container creation | Provisions temporary storage at `/data`, not a persistent Docker volume |

You cannot write `VOLUME /host/path:/container/path` to "map a host folder like `-v`" inside a Dockerfile. Doing so conflates two phases: an image must remain portable across hosts, whereas host paths are decided **at container creation time**.

### 2.2. `VOLUME` is image metadata, not a backup instruction

A Dockerfile specifies only the **mount target**. It does not perform any of the following:

- Does not create backups, snapshots, replication, or encryption.
- Does not specify storage classes, disks, capacity, quotas, or durability.
- Does not automatically fix user permissions across every storage backend.
- Does not create a fixed named volume across all `docker run` invocations.
- Does not package volume data into the image or registry.
- Does not ensure containers on different nodes see the same data.

For availability, data storage must be designed explicitly with named volumes, bind mounts, or appropriate storage services; measure RPO/RTO and test actual restores.

## 3. When no mount source is specified: anonymous volumes appear

Suppose the image declares `VOLUME ["/var/lib/demo-data"]`, and the run command is simply:

```bash
docker run -d --name volume10-anon local/volume10:1.0
```

Docker Engine creates an **anonymous volume** for the declared path, unless another mount is supplied for that same destination. An anonymous volume still has a `Name` attribute, yet **the name is auto-generated by Docker**, typically an unreadable hash string; it is not a stable name designed by an operator.

```bash
docker inspect --format '{{json .Mounts}}' volume10-anon
docker volume ls
```

The `.Mounts` output may include an object similar to:

```json
[
  {
    "Type": "volume",
    "Name": "a1b2c3...random...",
    "Source": "/var/lib/docker/volumes/a1b2c3.../_data",
    "Destination": "/var/lib/demo-data",
    "Driver": "local",
    "Mode": "",
    "RW": true,
    "Propagation": ""
  }
]
```

This is an **abbreviated example**. The `Source` path varies across Engines, Docker Desktop, rootless mode, and volume drivers; never guess names/paths or directly edit Docker's internal directories.

### 3.1. Why do anonymous volumes cause surprises?

If you start two independent containers:

```bash
docker run -d --name volume10-a local/volume10:1.0
docker run -d --name volume10-b local/volume10:1.0
```

Docker typically creates **two distinct anonymous volumes** for `/var/lib/demo-data`, rather than sharing one common volume just because both containers use the same image. Data written by A does not automatically appear in B.

A new container created after deleting A will not know the random volume name that A previously used either. Without explicitly reattaching that exact name or configuring a named volume, the new container gets a fresh empty anonymous volume.

### 3.2. Deleting a container does not necessarily delete its anonymous volume

`docker stop` and `docker start` normally preserve the existing container's mounts. When `docker rm` deletes a stopped container, **anonymous volumes are normally retained** unless explicitly deleted. This is why systems accumulate many orphaned random volumes over repeated deployments.

Conversely:

```bash
# The -v flag on docker rm removes anonymous volumes attached to the container.
docker rm -v <stopped-container-id>
```

Use this only after inspecting the exact container's data; `-v` does not delete named volumes. With `docker run --rm`, Docker automatically deletes the container **and its associated anonymous volumes** when the process exits. Never run workloads with data you want to keep solely on an image declaring `VOLUME` plus `docker run --rm` without specifying a named volume or bind mount.

> **Common trap:** Having `VOLUME` can leave data **sitting on the host after `docker rm`**, yet a new container **will not automatically reconnect to it**. "Data wasn't deleted" is different from "the app is configured to find that data again."

## 4. What happens to files already present at the mount point?

An important Docker volume mechanism is **initialization from image contents**:

1. The image author creates `/var/lib/demo-data/seed.txt` **before** declaring `VOLUME`.
2. A user creates a container and attaches an **empty volume** to that path.
3. Under default Docker volume behavior, files existing in the image filesystem at the target path are copied into the empty volume.
4. The container reads data from the mounted volume rather than directly modifying lower image layers.

```mermaid
flowchart LR
    IMG["Image /data<br/>seed.txt: schema=1"] --> CHECK{"Mounted at /data"}
    CHECK -->|"Empty volume, default copy"| V1["Volume receives seed.txt"]
    CHECK -->|"Non-empty volume"| V2["Existing volume contents<br/>shadow image data"]
    CHECK -->|"Empty volume, volume-nocopy"| V3["Volume stays empty<br/>seed.txt is not copied"]
    CHECK -->|"Host bind mount"| V4["Host path contents<br/>shadow image data"]
```

### 4.1. Empty volumes get seeded, not "synced"

Seeding is a **one-time copy when the volume is empty**, not a two-way synchronization link between image and volume. When a newer image updates `seed.txt`, a pre-existing populated named volume will **not be overwritten** with the new image's version.

This is critical for images with databases or default config data: **swapping the image is not a database migration**. Applications need explicit data migration/versioning and backup plans before schema changes.

### 4.2. Mounts shadow files inside the image

If a populated volume is mounted onto `/var/lib/demo-data`, it hides the image's contents at that path from the container's perspective. The same applies to bind mounts. Files in the image aren't physically deleted, yet processes no longer see them at the mount point.

This is a frequent cause of "the image has the config file, yet inside the container it's missing": inspect `.Mounts` before editing the image or reinstalling packages.

### 4.3. The `volume-nocopy` option

To prevent Docker from copying image contents into an empty volume:

```bash
docker run --rm \
  --mount type=volume,source=volume10-empty,target=/var/lib/demo-data,volume-nocopy \
  local/volume10:1.0 \
  sh -c 'ls -la /var/lib/demo-data'
```

`volume10-empty` must be a new or verified-empty volume when running this experiment. `volume-nocopy` applies only to **volume mounts** and does not tell Docker to "erase existing data." It alters neither files in the image nor files already inside a non-empty volume.

Do not enable `volume-nocopy` blindly unless you intentionally want to skip seed data; decide based on the image's initialization behavior.

## 5. Lab A: image declaring `VOLUME` creating an anonymous volume

**Prerequisites:** Docker Engine on Linux, permission to use Docker CLI, standard BuildKit, and connectivity to pull `alpine:3.22` if not present. Practice in an isolated environment; never run volume-deletion commands on production hosts. Use prefix `volume10-` for easy tracking.

### Step 1 — Create test image

Create directory `volume10-lab/`, containing a `Dockerfile` with these **exact contents**:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /var/lib/demo-data /opt/app \
    && printf 'schema=1\n' > /var/lib/demo-data/seed.txt \
    && printf 'image-content\n' > /opt/app/build.txt
VOLUME ["/var/lib/demo-data"]
CMD ["sleep", "600"]
```

In the **parent directory** of `volume10-lab/`, run:

```bash
docker build -t local/volume10:1.0 ./volume10-lab
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'
docker image history local/volume10:1.0
```

Expected metadata includes `/var/lib/demo-data`. `/opt/app/build.txt` remains regular image content with no `VOLUME` on `/opt/app`.

### Step 2 — Run container without `-v` or `--mount`

```bash
docker run -d --name volume10-anon local/volume10:1.0
docker inspect --format '{{json .Mounts}}' volume10-anon
docker exec volume10-anon cat /var/lib/demo-data/seed.txt
```

Expected `.Mounts` includes an entry `Type=volume`, `Destination=/var/lib/demo-data`, with an auto-generated name; `cat` prints `schema=1` due to seeding the empty volume.

To record the volume name before removing the container, in Bash:

```bash
anon_name="$(docker inspect \
  --format '{{range .Mounts}}{{.Name}}{{end}}' volume10-anon)"
printf 'Anonymous volume name: %s\n' "$anon_name"
docker volume inspect "$anon_name"
```

This lab has **only one mount**, so `range` yields the target volume name. For real containers with multiple mounts, filter by `.Destination` rather than concatenating every `.Name`.

### Step 3 — Write data, then stop and remove container

```bash
docker exec volume10-anon sh -c \
  'printf "saved-by-container\n" > /var/lib/demo-data/state.txt'

docker restart volume10-anon
docker exec volume10-anon cat /var/lib/demo-data/state.txt

docker stop volume10-anon
docker rm volume10-anon

# After normal docker rm, the volume can still exist:
docker volume inspect "$anon_name"
```

If `docker volume inspect "$anon_name"` still succeeds, launch a second container **explicitly attaching the recorded volume name**:

```bash
docker run --rm \
  --mount "type=volume,source=$anon_name,target=/data,readonly" \
  alpine:3.22 cat /data/state.txt
```

Expected output is `saved-by-container`: the data wasn't in the old writable layer, yet the new container **only finds it when specifying that exact volume**. Even though the volume started as anonymous, this final command references it explicitly with `source=<actual-name>`, so Docker does not treat this mount as a new anonymous volume to remove alongside `--rm`.

Only after confirming this volume belongs solely to this exercise and no container uses it:

```bash
docker volume rm "$anon_name"
```

**Warning:** `docker volume rm` permanently deletes data inside the volume; never run it if `anon_name` is empty, contains multiple names, or points to a non-lab volume. You do not even need to run this deletion to understand Docker's behavior; you can simply record the name in your lab report and clean up separately.

### Step 4 — Contrast `docker run --rm` with `docker rm`

```bash
docker run -d --rm --name volume10-autorun local/volume10:1.0
auto_name="$(docker inspect \
  --format '{{range .Mounts}}{{.Name}}{{end}}' volume10-autorun)"
printf 'Auto-remove volume: %s\n' "$auto_name"
docker volume inspect "$auto_name"

# Stop container; --rm asks Docker to auto-delete anonymous volumes too.
docker stop volume10-autorun

# Next command is expected to report the volume no longer exists.
docker volume inspect "$auto_name"
```

Unlike regular `docker rm`, `docker run --rm` automatically removes the **container and its attached anonymous volumes** when the container exits. Named volumes explicitly referenced by name are not deleted by this flag itself. That is why `--rm` suits short-lived test jobs, yet is dangerous if an image writes unique data into an anonymous volume.

## 6. Lab B: using a named volume for controlled container recreation

Named volumes have a stable name scoped to the active Docker daemon. That does not mean the volume exists across all hosts: moving machines or running multi-node clusters requires migration/restore or an external storage driver.

```bash
# Confirm no conflicting volume name exists before starting.
docker volume ls --filter name=volume10-persistent

# Create a dedicated volume for the lab.
docker volume create volume10-persistent

# Image still declares VOLUME at /var/lib/demo-data,
# yet source is now specified explicitly.
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'cat /var/lib/demo-data/seed.txt; echo hello > /var/lib/demo-data/user.txt'

# Data written by the first container is read by the second container.
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 cat /var/lib/demo-data/user.txt
```

Expected result: `schema=1` prints on the first run because the empty volume receives seed data; the second container prints `hello` because it attaches the **same named volume**. Docker did not auto-discover the volume by image name: `source=volume10-persistent` created the stable link.

### 6.1. Checking whether seed data auto-updates from a new image

Suppose a newer image changes `/var/lib/demo-data/seed.txt` to `schema=2`. When attaching the already-populated `volume10-persistent`, contents at the mount path come from the volume and are not overwritten by the new image's seed. Never rely on `VOLUME` to update database schemas or config files already managed inside a volume.

Verify shadowing directly with the current image:

```bash
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'echo changed-by-volume > /var/lib/demo-data/seed.txt'

docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 cat /var/lib/demo-data/seed.txt
```

Expected output is `changed-by-volume`. The original `schema=1` file in the image remains untouched; the volume shadows the image file at the mount target.

### 6.2. Verifying `volume-nocopy` with a new volume

```bash
docker volume create volume10-nocopy

docker run --rm \
  --mount type=volume,source=volume10-nocopy,target=/var/lib/demo-data,volume-nocopy \
  local/volume10:1.0 \
  sh -c 'if [ -e /var/lib/demo-data/seed.txt ]; then echo has-seed; else echo no-seed; fi'
```

Expected output is `no-seed`. `volume-nocopy` altered only initialization; it did not modify the image's `VOLUME` metadata. If a volume already holds data, `volume-nocopy` does not delete existing data.

When the lab is finished and you are certain neither volume is used elsewhere:

```bash
docker volume rm volume10-nocopy
docker volume rm volume10-persistent
```

These commands are **intentional deletion of demo data**; never run them without verifying exact volume names or whether results are still needed.

## 7. Lab C: replacing the source with a bind mount

An image declaring `VOLUME` does not force operators to use a Docker-managed volume there. Operators can attach a host path via a bind mount:

```bash
mkdir -p ./volume10-host

docker run --rm \
  --mount "type=bind,source=$(pwd)/volume10-host,target=/var/lib/demo-data" \
  local/volume10:1.0 \
  sh -c 'if [ -e /var/lib/demo-data/seed.txt ]; then echo seed-visible; else echo seed-hidden; fi; echo host-value > /var/lib/demo-data/result.txt'

cat ./volume10-host/result.txt
```

This example uses a Bash shell on a Linux host from a writable directory and assumes `./volume10-host` holds no critical data. Because the bind mount targets an empty host directory, image seed files are **shadowed**; there is no automatic seed-copy mechanism as with a fresh Docker volume. `result.txt` stays on the host after the `--rm` container exits.

Exercise caution with bind mounts:

- Mounting the wrong path can make the application miss files baked into the image.
- Writes inside the container can modify or delete **real host files**.
- UID/GID permissions, SELinux/AppArmor, and user namespaces can affect access.
- Different hosts may lack identical directory structures.
- With `--mount type=bind`, the host source must normally already exist; `-v` may silently create missing paths, masking typos.

Bind mounts are not inherently superior to named volumes; choose based on data management, portability, permissions, and backup requirements. For read-only configuration, use read-only mounts whenever the app supports it.

## 8. Reading mounts and metadata accurately

Two sources to check are **image metadata** and **active container mounts**:

```bash
# Which VOLUME mount points did the image author declare?
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'

# What is the container actually mounting?
docker inspect --format '{{json .Mounts}}' <container-id>

# Which volumes exist on the daemon?
docker volume ls

# Trace source, driver, and configuration of a specific volume.
docker volume inspect <volume-name>
```

Never look only at `/var/lib/demo-data` inside an image and assume files live at `/var/lib/demo-data` on the host. Always inspect `.Mounts[].Source` and `.Mounts[].Destination` on the **specific container** to see where data actually resides. `.Mounts` can also contain mounts unrelated to `VOLUME`, configured via Docker CLI/Compose or the deployment platform.

### 8.1. Interpreting a mount entry

| Field | Question answered |
| --- | --- |
| `Type` | Is this `volume`, `bind`, or `tmpfs`? |
| `Name` | If a Docker volume, is it a user-chosen stable name or an auto-generated name? |
| `Source` | Which host path or Docker-managed storage location backs it? |
| `Destination` | At which path does the container app see the data? |
| `RW` | Is the mount writable? |
| `Driver` | Which volume driver is used, if it is a volume? |

These fields verify the live attachment, yet do not prove data is backed up, replicated across hosts, or transactionally consistent.

### 8.2. Difference between copy-up and volume seeding

These are two **very different** mechanisms:

| Mechanism | When does it happen? | Write destination | Consequence |
| --- | --- | --- | --- |
| **OverlayFS copy-up** | Process modifies a file from a lower image layer at an unmounted path | Container writable layer | Edits are normally lost when the container is removed |
| **Volume population** | Empty volume mounted over an image directory containing files, unless `volume-nocopy` is used | Mounted Docker volume | Volume contents have an independent lifecycle and do not auto-sync future image updates |

If `/data` is volume-mounted, writing `/data/file` does not necessarily trigger image copy-up; the app writes to the mounted volume. Confusing the two mechanisms causes miscalculations of disk usage, recreate behavior, and backup targets.

## 9. When using Docker Compose: declare volumes explicitly

Compose creates and manages service containers per project. Even if an image has `VOLUME`, long-lived services should declare **explicit data sources** in `compose.yaml` so operators know which volumes need backups and reattach cleanly across recreations.

### 9.1. A Compose pattern with a named volume

Example `compose.yaml` in a project where `local/volume10:1.0` is built:

```yaml
services:
  storage-demo:
    image: local/volume10:1.0
    command: ["sleep", "600"]
    volumes:
      - demo_data:/var/lib/demo-data
    restart: unless-stopped

volumes:
  demo_data: {}
```

Validate config and run:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose ps -q storage-demo
docker volume ls
```

Compose normally names the **actual volume** `<project>_demo_data`, unless `name:` or `external:` is set explicitly. Changing the **project name** can therefore cause Compose to pick a different volume, even when service names and images stay identical.

Write test data into the running container:

```bash
docker compose exec storage-demo sh -c \
  'echo compose-state > /var/lib/demo-data/compose.txt'
docker compose exec storage-demo cat /var/lib/demo-data/compose.txt
```

Then test recreating:

```bash
docker compose up -d --force-recreate
docker compose exec storage-demo cat /var/lib/demo-data/compose.txt
```

Because the service attaches an explicit named volume, the output remains `compose-state`. Recreating replaces the container without **replacing the named volume**.

### 9.2. Comparing `up --force-recreate`, `up -V`, `down`, and `down -v`

| Compose V2 operation | Container object | Volumes attached to service |
| --- | --- | --- |
| `docker compose restart` | Restarts existing container | Mounts remain unchanged |
| `docker compose up -d` | Creates or recreates when needed | Per service config; normally preserves existing mounted volumes across recreate |
| `docker compose up -d --force-recreate` | Forces container recreation | **Preserves mounted volumes per Compose rules**, including previous anonymous volumes during recreate |
| `docker compose up -d -V` | Recreates anonymous volumes if needed | `-V`/`--renew-anon-volumes` requests fresh anonymous volumes instead of reusing old data |
| `docker compose down` | Stops and deletes project service containers and networks | Named volumes stay; anonymous volumes are not deleted by default yet **do not auto-reattach on the next `up`** |
| `docker compose down -v` | Same as `down` | Deletes named volumes declared in top-level `volumes:` and attached anonymous volumes; risks data loss |

**Subtle distinction:** Saying "Compose recreate always loses anonymous volumes" is **overstated**. During service recreation, `docker compose up` can retain volumes previously attached to the container; `--renew-anon-volumes` alters that behavior. Once you run `docker compose down`, however, anonymous volumes lack stable config names so a subsequent `up` cannot reattach them automatically. Therefore **never rely on anonymous volumes for durable persistence**.

Volumes marked `external: true` are not deleted by `docker compose down`; that does not mean they automatically have backups or survive external storage failures.

With the section 9.1 Compose setup, run only:

```bash
docker compose down
```

You can then run `docker compose up -d` again in the **same project** and read the named volume. Only when certain all data belongs to the lab and is no longer needed:

```bash
# WARNING: deletes the demo project's named volume too.
docker compose down -v
```

Never run this on projects with real databases/uploads without approval, backups, and a tested restore plan.

### 9.3. Image `VOLUME` and Compose `volumes:` do not replace each other

An image can declare `VOLUME` even when `compose.yaml` omits `volumes:`. Docker Engine can still create anonymous volumes when creating containers from that image. Conversely, **Compose can attach named volumes or bind mounts to images that never declare `VOLUME`**.

To understand a running deployment, inspect **image metadata, Compose config, and the live container's `.Mounts`**—not just one Dockerfile.

## 10. Instruction ordering caveats in Dockerfiles

### 10.1. Initialize data before `VOLUME` for clarity

Prefer placing directory creation, seed data, file permissions, and initialization steps **before** `VOLUME`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /srv/state \
    && printf 'v1\n' > /srv/state/version.txt \
    && chown -R 10001:10001 /srv/state
VOLUME ["/srv/state"]
USER 10001:10001
CMD ["sh", "-c", "cat /srv/state/version.txt && sleep 600"]
```

This ensures seed files exist in the image before Docker runtime initializes the volume, with ownership matching the target UID/GID. Whether permissions work cleanly in real containers also depends on filesystems, volume drivers, rootless/user namespaces, and SELinux/AppArmor; verify on the target environment.

### 10.2. What if files are modified after `VOLUME` is declared?

A Dockerfile might have:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /data && echo before > /data/file.txt
VOLUME ["/data"]
RUN echo after > /data/file.txt
```

**Builder differences:**

- With the **legacy builder**, build-step changes to a `VOLUME` path made after its declaration could be discarded.
- With **BuildKit**, those changes are preserved in the build result.

Because of this historical difference, avoid writing logic that depends on modifying volume paths after `VOLUME` when supporting diverse builder environments. Watch for `RUN`, `COPY`, or initialization steps after `VOLUME` too. The clean, portable pattern is: **create seed data, set permissions, then declare `VOLUME`**.

`VOLUME` is a metadata instruction, not a backup trigger or a `RUN` step writing filesystem data. Inspect `.Config.Volumes` via `docker image inspect` rather than counting image layers and guessing.

### 10.3. `VOLUME` is inherited from base images

If `FROM some-base-image` uses a base that already declared `VOLUME /data`, child images generally inherit that volume metadata. Detect this with:

```bash
docker image inspect <base-image:tag> \
  --format '{{json .Config.Volumes}}'
docker image inspect <child-image:tag> \
  --format '{{json .Config.Volumes}}'
```

Never assume an image creates no volumes at runtime simply because your Dockerfile lacks a `VOLUME` line. Always inspect the **final image**, including inherited metadata.

In current Dockerfile documentation, **experimental** syntax `docker/dockerfile:1-labs` offers `VOLUME --unset` and `FROM --reset=volume` to clear inherited volume metadata. These are **not stable Dockerfile syntax yet**; do not adopt them in production pipelines without checking BuildKit/frontend support and compatibility risks. When avoiding experimental features, pick a suitable base image or configure explicit runtime mounts.

### 10.4. Do not confuse `VOLUME` with BuildKit cache mounts

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

This assumes `package.json` and `package-lock.json` exist in the build context. `RUN --mount=type=cache` is a mount **scoped strictly to that build step**, allowing dependency installs to reuse the npm cache. It does not add `VOLUME` to final image metadata or declare a runtime data volume. Build caches have different lifecycles and pruning rules than named volumes holding app data.

Distinguish BuildKit mounts, image `VOLUME`, and Compose `volumes:` by **when they operate**: build time, image metadata, and container runtime.

## 11. Should you declare `VOLUME` or leave it to deployment config?

Not every image needs `VOLUME`. Declaring it makes sense for images advertising a standard storage point for the application; however, it introduces side effects users must understand.

| Scenario | Include `VOLUME` in image? | Guidance |
| --- | --- | --- |
| Database image with a default data directory | Can be reasonable to advertise the data path | Operators must still attach named volumes or durable storage |
| Stateless API needing only temp scratch files | Usually unnecessary | Use writable layer or runtime-configured `tmpfs` |
| One-shot CLI tool run with `docker run --rm` | Be cautious | If image has `VOLUME`, anonymous volumes may be created and wiped on exit |
| Image shipping default configs in `/etc/app` | Usually avoid `VOLUME` just for manual config edits | Manage configs via images, env, Compose configs, or read-only bind mounts |
| Shared library/base image used by many teams | Consider metadata inheritance impact | Document mount paths, permissions, and expected lifecycle |
| App using external cloud object store / managed DB | Unnecessary just to signify "has data" | Configure connection/secrets and manage storage externally |

**Design principle:** The image author defines **which paths the application uses**; the operator decides **storage type, source, permissions, backups, restores, and lifecycle**. By default, define storage in Compose/orchestrators where full environment context is known.

## 12. Operational and security risks requiring explicit design

### 12.1. Persistent data is not automatically safe data

When a named volume survives `docker rm`, that only means `docker rm` did not delete it. Local volumes still depend on the underlying disk and host; if the disk fails, the filesystem corrupts, the volume is deleted, or ransomware encrypts it, keeping a volume name does not save the data.

Before deploying stateful workloads, determine:

1. **Which data is critical?** Databases, uploads, files, session state, caches, or regenerable artifacts?
2. **Which storage backend?** Local volumes, managed databases, network storage, object storage, or external volume drivers?
3. **What are the RPO/RTO targets?** How much data loss is tolerable, and how fast must recovery complete?
4. **Are backups consistent?** For databases, raw file copies during active writes can yield unusable backups; use database-native backup/snapshot workflows and application-consistent policies.
5. **Have restores been tested?** Do you have access credentials, encryption keys, compatible schemas, and verified startup with restored data?
6. **Who is authorized to delete?** Approval gates for `docker volume rm`, `docker compose down -v`, retention rules, and intentional deletion workflows?

Volumes do not automatically replicate between two hosts running the same image. Moving a service to a new host requires migrating/restoring data to storage accessible by that new host.

### 12.2. Initializing ownership and non-root users

An image may run with:

```dockerfile
USER 10001:10001
VOLUME ["/var/lib/demo-data"]
```

Yet `VOLUME` **does not automatically chown** an existing populated named volume to `10001:10001`. Permissions on volumes, bind mounts, and image directories must align with the application's actual UID/GID. Under rootless Docker, user namespaces, or network storage, UID/GID mapping imposes additional host and driver constraints.

When encountering `Permission denied`, check user, permissions, and mounts:

```bash
docker image inspect <image:tag> --format '{{.Config.User}}'
docker inspect --format '{{json .Mounts}}' <container-id>
docker exec <running-container-id> id
```

`docker exec` works only while the container is running and the image includes `id`. Never reflexively run `chmod 777` or `chown -R` on production mounts: doing so can alter real host files and expose other applications.

### 12.3. `VOLUME` does not shield secrets from image layers

Never write a Dockerfile like this with real credentials:

```dockerfile
# NOT recommended: credentials can persist inside image layers!
FROM alpine:3.22
COPY prod-password.txt /var/lib/demo-data/prod-password.txt
VOLUME ["/var/lib/demo-data"]
```

Having Docker create a volume at runtime does not scrub secrets from the built image or registry. Once a credential is `COPY`ed into a layer, it can be extracted from the image; even deleting it in a later layer may not remove bytes from earlier layers.

Instead, use BuildKit secret mounts **for build-time secrets**, and secret managers / runtime secret mechanisms **for runtime secrets**. Audit Docker socket access, volume permissions, and token logging. Never assume named volumes encrypt data or hide it from root users on the host.

### 12.4. Read-only root filesystem and writable volumes

`docker run --read-only` sets the container's root filesystem to read-only via Docker; it **does not automatically turn mounted volumes read-only**.

```bash
# Illustrative only; target app image and volume must exist:
docker run --rm --read-only \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'echo writable-volume > /var/lib/demo-data/test.txt'
```

The app can still write to a read-write volume mount if UID/GID and policies allow. To make a data source read-only:

```bash
docker run --rm --read-only \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 \
  sh -c 'cat /var/lib/demo-data/seed.txt'
```

`volume10-persistent` here is a demo name that may have been removed during lab cleanup; create a real volume to run it. Image authors cannot use `VOLUME` to enforce read-only policies, host paths, or backup rules for every user of the image.

## 13. Troubleshooting `VOLUME`-related issues

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `docker run` without `-v` still shows a volume in `.Mounts` | Image or base image declares `VOLUME` | Check `docker image inspect ... .Config.Volumes` |
| Long, unrecognizable volume names | Auto-generated Docker anonymous volume | Inspect `.Mounts`; switch to managed named volumes for important data |
| Container recreated and database looks "empty" | New container got a different volume or storage wasn't reused | Compare old/new volume source names and project; **do not hastily overwrite/delete old volumes** |
| `docker compose up` recreates yet data persists | Compose preserves mounted volumes during recreate | Inspect `compose.yaml`, `.Mounts`, and `-V` usage |
| After `docker compose down` then `up`, data changed | Anonymous volumes lack stable names to reattach automatically | Switch to named volumes/bind mounts and locate old anonymous volumes |
| `docker compose down -v` wiped the database | Project named/anonymous volumes deleted per flag scope | Restore from backup; enforce confirmation policies and access controls |
| Image seed file missing at runtime | Mount holds older data shadowing image file, or `volume-nocopy` used | Inspect `.Mounts`, mount source, and initialization rules |
| Image updated seed file yet app sees old version | Existing named volume does not re-copy seed automatically | Perform controlled migration; never delete volumes just to force new seeds |
| Writes inside container absent from `docker diff` | Writes go to volume/bind mount outside writable layer | Check `.Mounts` and actual storage location |
| App cannot write to mount | UID/GID, readonly mount, SELinux/AppArmor, host permissions | Check user, `RW`, permissions, and policies; avoid casual `--privileged` |
| `docker volume rm` says volume is in use | Container (possibly stopped) still references it | Check `docker ps -a`, `docker inspect`, review lifecycle before cleanup |
| Host disk full despite removing containers | Anonymous/named volumes, build cache, or images/logs remain | Inspect `docker system df -v`, `docker volume ls`, `df -h`, `df -i` |
| Child image creates volumes despite lacking `VOLUME` | Inherited metadata from base image | Inspect `.Config.Volumes` of base and final images |
| Seed data differs between two build machines | Builder/cache or Dockerfile writing after `VOLUME` | Check BuildKit vs. legacy, move seed steps before `VOLUME` |

### 13.1. Verification workflow before modifying or deleting data

```mermaid
flowchart TD
    A["App cannot see expected data"] --> B["Verify host/context and container ID"]
    B --> C["docker image inspect .Config.Volumes"]
    C --> D["docker inspect .Mounts"]
    D --> E{"What is mounted at the path?"}
    E -- "Anonymous volume" --> F["Record name, compare old vs. new volumes"]
    E -- "Named volume" --> G["Compare volume name and Compose project"]
    E -- "Bind mount" --> H["Check host path and permissions"]
    E -- "No mount" --> I["Check writable layer and Dockerfile"]
    F --> J["Back up / evaluate data before acting"]
    G --> J
    H --> J
    I --> J
    J --> K["Fix Compose/runtime config or restore right source"]
```

Above all, **never run `docker volume prune` immediately upon seeing random volumes**. It can wipe unattached volumes that still contain recoverable data. Identify owners, inventory backups, and follow retention policies when cleaning up.

### 13.2. Status commands to run first

```bash
docker context show
docker ps -a
docker image inspect <image:tag> --format '{{json .Config.Volumes}}'
docker inspect <container-id> --format '{{json .Mounts}}'
docker volume ls
docker volume ls --filter dangling=true
docker system df -v
docker logs --tail=100 <container-id>
```

`docker volume ls --filter dangling=true` lists volumes Docker considers unreferenced by containers; it **does not** prove they hold no business value. Never read/modify `/var/lib/docker/volumes/...` directly when Docker APIs, backup tools, and proper data workflows are available.

## 14. Comprehensive exercises and completion criteria

### Scenario A — Image declares data path, yet operator doesn't know volume name

An image contains:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /data && echo initialized > /data/seed.txt
VOLUME ["/data"]
CMD ["sleep", "600"]
```

Then:

```bash
docker run -d --name app-a local/app:1.0
docker exec app-a sh -c 'echo order-123 > /data/order.txt'
docker stop app-a
docker rm app-a
docker run -d --name app-b local/app:1.0
```

Assume `local/app:1.0` was built from the Dockerfile above. Predict:

1. When creating `app-a`, what kind of volume does Docker attach to `/data`?
2. After `docker rm app-a`, is the old volume guaranteed to be deleted?
3. Will `app-b` automatically see A's `order.txt`?
4. If the old volume still exists, what evidence do you gather and what flags do you pass to read the data back?
5. Why does using a named volume `app-data` in `--mount` or Compose avoid this discovery issue?

**Answer guide:** default volume is anonymous; normal `docker rm` leaves anonymous volumes behind; B normally gets a new empty volume; you must look up **A's actual volume name** and mount that explicit source. In production, backup/migration and permissions are always separate requirements.

### Scenario B — Using Compose yet accidentally wiping data

Suppose Compose defines:

```yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - dbdata:/var/lib/example-db

volumes:
  dbdata: {}
```

`example/database:1.0` is a **hypothetical image**; do not run this skeleton as a real database. Evaluate the impact of:

- `docker compose restart db`
- `docker compose up -d --force-recreate db`
- `docker compose down`
- `docker compose down -v`

Distinguish container IDs from named volume contents, and explain why automated pipelines must forbid running `down -v` blindly when databases hold business data.

### Scenario C — Outdated seed file version

The new image has `seed.txt = schema=2`, while the existing named volume has `seed.txt = schema=1`. After deploying the new image, the app reads `schema=1`.

Analyze: is this a Docker bug? Does `VOLUME` sync files automatically? Why is deleting the volume to "get the new seed" inappropriate for populated databases? Propose versioned migrations, pre-change backups, and tested restores.

### Verification lab

Using `local/volume10:1.0` from section 5:

1. Prove `.Config.Volumes` stores only paths, not volume names.
2. Create an anonymous volume via `docker run` without mount flags, and save its name from `.Mounts`.
3. Prove normal `docker rm` keeps the anonymous volume, then read the data via `source=<name>`.
4. Contrast with `docker run --rm`: anonymous volumes are cleaned up when the container exits.
5. Attach a stable named volume to the mount point and read the data from a new container.
6. Run `volume-nocopy` on an empty volume and explain why seed data is absent.
7. Attach a bind mount to an empty host folder and prove the mount shadows image seed data.
8. Perform cleanup **only** on recorded demo resources without running system-wide `prune`.

| Evaluation criterion | Expected evidence |
| --- | --- |
| Understands `VOLUME` | `image inspect` shows `.Config.Volumes`, not confused with `.Mounts` |
| Understands anonymous volumes | Auto-generated names appear when no mount source is supplied |
| Understands lifecycles | Distinguishes `docker rm`, `docker rm -v`, and `docker run --rm` |
| Understands seeding | Empty volumes receive defaults; `volume-nocopy` suppresses copying |
| Understands data sources | Named volumes/bind mounts shadow image paths when attached |
| Understands Compose | Distinguishes recreate, `down`, `down -v`, and `renew-anon-volumes` |
| Operational safety | Uses backup/restore workflows, avoids deleting unverified volumes |
| Image control | Understands inherited metadata and builder behavior after `VOLUME` |

## 15. Conclusion

`VOLUME` is a **declaration of a data storage point in an image**, not a complete storage solution. It can cause Docker to auto-create anonymous volumes, seed empty volumes from image paths, and let mounts shadow image contents. These behaviors are helpful when understood clearly, yet risky when operators omit volume names or mistake container recreation for automatic volume reattachment.

In environments requiring durability, **declare storage explicitly at runtime**, preferring named volumes or suitable external storage alongside verified backups/restores. At the image layer, manage seed data and permissions with Dockerfile/BuildKit while keeping secrets out of image layers. At deployment, use Compose/orchestrators and inspect `.Mounts` to know precisely where data is read and written.

## References

- [Docker Docs — Dockerfile `VOLUME`](https://docs.docker.com/reference/dockerfile/#volume): JSON syntax, metadata, data initialization, legacy builder vs. BuildKit notes, and experimental `VOLUME --unset`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, data propagation, `volume-nocopy`, lifecycle, and backups.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `-v`, `--rm`, anonymous volumes, and `--read-only`.
- [Docker Docs — `docker container rm`](https://docs.docker.com/reference/cli/docker/container/rm/): `-v` and removing anonymous volumes when removing containers.
- [Docker Docs — `docker image inspect`](https://docs.docker.com/reference/cli/docker/image/inspect/) and [`docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): reading image metadata and container mounts.
- [Docker Docs — `docker volume`](https://docs.docker.com/reference/cli/docker/volume/): creating, listing, inspecting, and managing volumes.
- [Docker Docs — Compose `up`](https://docs.docker.com/reference/cli/docker/compose/up/): recreate, mount preservation, and `--renew-anon-volumes`.
- [Docker Docs — Compose `down`](https://docs.docker.com/reference/cli/docker/compose/down/): removal scope for service containers, networks, anonymous/named volumes, and `-v`.
- [Docker Docs — Compose `rm`](https://docs.docker.com/reference/cli/docker/compose/rm/): deleting stopped service containers and pruning anonymous volumes.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, shadowing, and portability limits.
- [Docker Docs — BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/) and [Build secrets](https://docs.docker.com/build/building/secrets/): distinguishing build-time mounts from runtime volumes and preventing secret leaks.
