# Initializing Volume Contents From an Image and Obscured Directory Cases

A Docker image may ship with sample configurations, website content, or initialization data under `/app/data`. When creating a container and attaching a **Docker volume** to that exact path, sometimes those sample files appear in the volume; on another deployment, they "disappear" and the application reports missing files. This is not necessarily a `COPY` bug or Docker deleting data on its own: the root cause usually lies in the **empty-volume population mechanism** (*volume population/copy-up*) and **mount obscuring** of the underlying directory.

This lesson belongs to the **Persistent Storage** chapter of the Docker module. You will learn exactly when Docker copies existing data from an image into a volume, when a volume or bind mount obscures data in the image, how to use `volume-nocopy`/`nocopy`, how to verify mounts with `docker inspect`, and how to upgrade images without accidentally overwriting existing data. Examples run primarily on Docker Engine with **Linux containers**; behavior/paths/permissions on Windows containers and specialized volume drivers must be verified separately.

## 1. Data Regions to Distinguish Before Attaching a Mount

Inside a container, paths may look like a single filesystem tree, yet they actually belong to layers with different lifecycles:

| Data region | Source | When the container is removed | Does it modify the original image? |
| --- | --- | --- | --- |
| **Image layers** | Content created by `FROM`, `COPY`, `RUN` at build time | Remains in the image as long as the image is not deleted | No; image layers are read-only |
| **Container writable layer** | Files created/modified/deleted at runtime outside mounts | Normally deleted along with the container | No |
| **Docker volume** | Volume managed by Docker, typically using the `local` driver | Can persist after the container is removed | No |
| **Bind mount** | File/directory from the host/daemon filesystem | Independent of the container | No; writes can modify **host files** |
| **Tmpfs** | Temporary mount (primarily Linux), usually stored in memory | Lost when tmpfs is unmounted | No |

```mermaid
flowchart TB
    IMG["Image: /srv/app/data/seed.txt"] --> ROOT["Container root filesystem"]
    RW["Container writable layer"] --> ROOT
    VOL["Named volume: ps005-seed"] -->|Mounted at /srv/app/data| ROOT
    ROOT --> VIEW["Application sees /srv/app/data"]
    IMG -.->|Obscured once volume is mounted| HIDE["Image files no longer appear directly"]
    VOL -->|Data stored separately| PERSIST["Survives container deletion/recreation"]
```

At **the same target path**, the mount's contents take precedence over the underlying filesystem contents. If `/srv/app/data/seed.txt` exists in the image and you mount a volume at `/srv/app/data`, the application sees **the volume's contents at the mount point**, not an automatic merge of volume files and image files.

What is special about an **empty Docker volume** is that Docker can **copy existing contents at the target path in the container into the volume before the mount is used**. This creates the impression that "the image files are still there" on the first run, when in fact the application has already begun reading **the copies inside the volume**.

## 2. Decision Rules: Copy-Up, Obscure Directory, or Do Not Copy?

For standard volumes managed by Docker Engine, review the table below before running commands:

| Mount source | Source state | Does target path have files in image? | What happens on container creation |
| --- | --- | --- | --- |
| **Named volume**, default | **Empty** | Yes | Docker normally **copies contents from the image path into the volume**, then mounts the volume there |
| **Named volume**, default | **Already has data** | Yes | **Does not merge** data; underlying image content is **obscured** |
| **Named volume**, using `volume-nocopy` | Empty | Yes | **Does not copy** image data; empty mount obscures image content |
| **Named volume**, default | Empty | No | No seed data to copy; volume starts empty |
| **Bind mount** | Host directory with/without files | Yes | **No copy-up mechanism from image**; host directory is mounted and obscures target directory |
| **Tmpfs mount** | New temporary area | Yes | Underlying image data is obscured; no seed behavior like Docker volume |

**The rule depends on whether the volume is empty at mount time**, not directly on whether the volume name is "new" or "old." A volume pre-created via `docker volume create` that is still empty can receive seed data when first mounted onto a path that has files. An existing volume whose contents were completely deleted can also be treated as an empty volume when mounted at another time. Therefore, do not treat copy-up as a migration mechanism guaranteed to run **strictly once in history**.

### Decision Flowchart

```mermaid
flowchart TD
    A["Attach mount at /srv/app/data"] --> T{"Mount type?"}
    T -->|Bind / tmpfs| H["Obscure image path, no copy-up"]
    T -->|Volume| E{"Is the volume empty?"}
    E -->|No| H2["Show volume data; image files obscured"]
    E -->|Yes| N{"Is volume-nocopy set?"}
    N -->|Yes| H3["Keep volume empty; image files obscured"]
    N -->|No| S{"Does target path have content?"}
    S -->|Yes| C["Copy target content to volume, then use volume"]
    S -->|No| R["Volume stays empty"]
```

### Copying Does Not Mean Long-Term Synchronization

Docker **does not maintain a synchronization link** between image contents and the volume after population. When the application edits files in the volume, the image does not change; when building a new image, new sample files in the image **do not automatically overwrite** a volume that already has data.

This is a useful feature for persistent data, yet also the source of "rebuilt the image but configs did not update" or "default app directory was obscured" issues.

## 3. When Does Volume Copy-Up Occur?

When Docker creates a container with an empty volume mounted onto a path containing data, existing contents at **the target path in the image/container filesystem** are copied into the volume by Docker Engine's default mechanism. Then the operating system mounts the volume at the target path, so the application sees the data in the volume.

This is **not** the Dockerfile `COPY` instruction, not `docker cp` from the CLI, and not the application process copying files itself. It is mount-preparation behavior performed by the container runtime/Engine.

### Distinguishing the Stages

1. **Build image:** The Dockerfile can create `/srv/app/data/seed.txt` and `/srv/app/data/original.txt`. This content belongs to image layers.
2. **Create volume:** `docker volume create ps005-seed` only creates the volume; it does not yet know which image to pull data from.
3. **Create container and attach volume:** Docker inspects the mount location and volume state; if the volume is empty, the target has content, and `volume-nocopy` is not enabled, contents are populated into the volume.
4. **Application runs:** The program reads/writes the mount path like a normal filesystem; at this point the data is on the volume.
5. **Container is removed:** The named volume normally persists unless a separate volume removal command is run.
6. **Another container reattaches the same volume:** As long as the volume still has data, the new container sees the old data rather than the image files underneath the mount.

**Permission note:** Copied files can carry ownership/permission metadata from the source, while the mount root and volume driver have their own management behaviors. An application running as a non-root user may hit `Permission denied` even if files were seeded successfully. You must verify UID/GID and access rights on **the actual volume**, not just on the path in the build stage.

### Volume Population Differs From Storage Driver Copy-on-Write

In this lesson, `copy-up` is used in the common sense of **populating an empty volume from the target directory**. Do not confuse it with **OverlayFS/storage driver copy-up**: when a process modifies a file in a read-only image layer, the driver can copy that file up to the **container writable layer** before editing. Both mechanisms involve copying, yet **their storage destination, timing, and lifecycle differ**. With volume population, the copy goes into an **independent volume**; with copy-on-write, the copy typically goes into the **container's writable layer**.

### Is `VOLUME` Required in the Dockerfile?

**Not required.** You can attach a named volume when running a container via:

```bash
docker run --mount type=volume,src=ps005-seed,dst=/srv/app/data IMAGE
```

Dockerfile `VOLUME /srv/app/data` only declares a mount point and affects how the runtime creates an anonymous volume when no user-supplied mount is provided; it **is not a prerequisite for Docker to seed a named volume**. In practice, many systems prefer declaring volumes explicitly in `docker run`/Compose to manage names and lifecycles intentionally.

## 4. Lab 1 — Empty Volume Populated From the Image

This lab builds an image with sample data, then uses a **new/empty named volume** to verify copy-up. You need Docker Engine running Linux images, permission to create containers/volumes, and network access to pull Alpine. Commands follow Bash/POSIX shell syntax; PowerShell users can put commands on one line or adjust line-continuation syntax.

**Safety before starting:** the names `ps005-seed`, `ps005-existing`, and `ps005-nocopy` are test names. Verify they **do not belong to valuable data** using `docker volume ls`/`docker ps -a`, avoiding accidentally deleting existing resources.

### Step 1. Create a Directory and Dockerfile

In an empty practice directory, create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

ARG INITIAL_VERSION=v1

RUN mkdir -p /srv/app/data \
    && printf 'seed=%s\n' "$INITIAL_VERSION" > /srv/app/data/seed.txt \
    && printf 'image-owned\n' > /srv/app/data/original.txt \
    && printf 'outside-mount\n' > /srv/app/readme.txt

CMD ["sleep", "3600"]
```

Here `/srv/app/data` **contains two files right from build time**. `/srv/app/readme.txt` sits outside the mount we are about to attach, demonstrating that a mount only obscures contents at **the exact attached path**.

Build the image:

```bash
docker build --build-arg INITIAL_VERSION=v1 \
  -t volume-seed-lab:v1 .

# Prove default content resides in the image before mounting:
docker run --rm volume-seed-lab:v1 \
  sh -c 'ls -la /srv/app/data && cat /srv/app/data/seed.txt'
```

Expected output includes `seed=v1` and `original.txt`.

### Step 2. Create an Empty Named Volume

```bash
docker volume create ps005-seed
docker volume inspect ps005-seed
```

`docker volume inspect` reports `Name`, `Driver`, `Mountpoint`, and driver-specific details. With Docker Desktop, `Mountpoint` is usually a path **inside the Linux VM/backend**, not an equivalent folder directly accessible in Windows File Explorer or macOS Finder.

Creating the volume **does not automatically copy image data**. At this point, the volume has not been attached to a container with `/srv/app/data`.

### Step 3. Create a Container With the Volume

```bash
docker run -d \
  --name ps005-first \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data \
  volume-seed-lab:v1

docker exec ps005-first sh -c \
  'ls -la /srv/app/data && cat /srv/app/data/seed.txt'

docker exec ps005-first cat /srv/app/readme.txt
```

Expected contents in `/srv/app/data`:

```text
original.txt
seed.txt
```

And `seed.txt` contains `seed=v1`. These sample files are now read **from the populated volume**, not directly from the image layer beneath the mount.

`/srv/app/readme.txt` still prints `outside-mount` because it is **outside the obscured scope**.

### Step 4. Verify the Mount Used

```bash
docker inspect --format '{{json .Mounts}}' ps005-first
docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Destination .RW}}{{end}}' \
  ps005-first
```

Confirm `Type=volume`, `Name=ps005-seed`, `Destination=/srv/app/data`, and the `RW` attribute. Do not conclude "the volume was seeded" solely from mount metadata: inspecting the **actual file contents in the volume** from the previous step is the real proof.

### Step 5. Write New Data Into the Volume

```bash
docker exec ps005-first sh -c \
  'printf "runtime-data\n" > /srv/app/data/runtime.txt'

docker exec ps005-first sh -c \
  'cat /srv/app/data/seed.txt; cat /srv/app/data/runtime.txt'
```

`runtime.txt` was created by the app/container **after the mount became active**. It is written to the named volume. Do not mistake this file for an image layer or data belonging only to container `ps005-first`.

## 5. Lab 2 — Removing the Container, Reusing the Volume, and Changing the Image

A major benefit of volumes is that data can survive after the container running the app is deleted. At the same time, that is why **new sample content in an updated image does not automatically overwrite old data**.

### Step 1. Stop and Remove the Old Container, Keep the Volume

```bash
docker stop ps005-first
docker rm ps005-first

# The volume still exists independently:
docker volume inspect ps005-seed
```

Do not run `docker volume rm ps005-seed` here; we still need the data created in Lab 1.

### Step 2. Build a New Version of the Image

Do not edit the Dockerfile. Only change the build argument when building:

```bash
docker build --build-arg INITIAL_VERSION=v2 \
  -t volume-seed-lab:v2 .
```

Verify the v2 image **without mounting a volume**:

```bash
docker run --rm volume-seed-lab:v2 \
  cat /srv/app/data/seed.txt
```

Result: `seed=v2`. The v2 image now holds the new default content.

### Step 3. Reattach the Existing Populated Volume to the New Image

```bash
docker run -d \
  --name ps005-second \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data \
  volume-seed-lab:v2

docker exec ps005-second sh -c \
  'cat /srv/app/data/seed.txt; cat /srv/app/data/runtime.txt'
```

Expected output:

```text
seed=v1
runtime-data
```

Because `ps005-seed` **already had data**, Docker does not merge or overwrite it with `seed.txt` v2 from the new image. The volume **obscures** `/srv/app/data` in the v2 image, so you still see the v1 seed plus runtime data.

### Step 4. Compare Both Views

| Observation method | Value of `/srv/app/data/seed.txt` | Reason |
| --- | --- | --- |
| New container from `volume-seed-lab:v2`, **no mount** | `seed=v2` | Sees content inside image v2 |
| Container `ps005-second` from image v2, **mounting `ps005-seed`** | `seed=v1` | Sees old content preserved in the volume |
| Container from image v1 mounting another empty volume | `seed=v1` after copy-up | Initial content of image v1 when empty volume was mounted |

This is **expected behavior**, not `docker build` using stale cache once you have confirmed the new image contains `seed=v2`. If you want to **upgrade schemas/data** inside a volume, you must have a controlled migration mechanism rather than expecting Docker to merge files when the image version changes.

### Step 5. Check Whether the Image Files Were Actually Deleted

```bash
# Without mounting the volume: image files still exist.
docker run --rm volume-seed-lab:v2 \
  sh -c 'cat /srv/app/data/seed.txt; cat /srv/app/data/original.txt'

# Mounting the old volume: volume content takes precedence.
docker exec ps005-second \
  sh -c 'ls -la /srv/app/data'
```

If volume content differs from image content, it does not mean the image layers were modified or deleted. **The mount obscures the data**, just like mounting a disk over a directory on a Linux host. For an existing mounted container, the easiest way to inspect the underlying image data is to **start another container from the image without that mount**.

## 6. Lab 3 — A Volume That Already Has Files Obscures the Entire Image Directory at the Mount Point

This lab creates a **non-empty volume without the image's seed files**, then mounts it at `/srv/app/data` where the image has files. The goal is to distinguish **obscuring** from **copying/merging**.

### Step 1. Create a Volume and Pre-Write Different Data

```bash
docker volume create ps005-existing

docker run --rm \
  --mount type=volume,src=ps005-existing,dst=/data \
  alpine:3.23 sh -c \
  'printf "only-in-existing-volume\n" > /data/volume-only.txt'
```

The `/data` path in this Alpine example has no sample files to copy; the command creates `volume-only.txt` directly on the volume. The volume is now **non-empty**.

### Step 2. Mount the Volume Into a Directory That Has Files in the Image

```bash
docker run -d \
  --name ps005-obscured \
  --mount type=volume,src=ps005-existing,dst=/srv/app/data \
  volume-seed-lab:v2

docker exec ps005-obscured sh -c \
  'ls -la /srv/app/data; cat /srv/app/data/volume-only.txt'
```

Inside the mount path, you see `volume-only.txt` and **do not see** `seed.txt`/`original.txt` from the image.

Verify with:

```bash
docker exec ps005-obscured sh -c \
  'test ! -e /srv/app/data/seed.txt && echo "image file obscured"'

docker run --rm volume-seed-lab:v2 \
  test -f /srv/app/data/seed.txt
```

The last command succeeds because image v2 still has the file. Docker **neither deletes nor merges image contents**; it exposes the volume's filesystem at the mount point.

### Why Can't `docker exec` Easily "Unmount the Volume"?

Container mounts are configured at container creation time. Manually calling `umount` from inside the container generally lacks privileges and is not a recommended administrative operation. To compare against image contents, **create a separate container without the volume mounted**; to change mount configuration, **recreate the container** with new mount declarations.

Do not run `docker cp` from a **container obscured by a mount** expecting to extract the underlying image files. `docker cp` reads the path as seen by the container, so it normally retrieves data from the volume mounted at that path.

## 7. Lab 4 — Disabling Copy-Up With `volume-nocopy`

Sometimes an image contains example data, yet you want the volume to start **completely empty**—for instance, when the application downloads its database from a backup, runs a dedicated init job, or initializes a fresh workspace. The `volume-nocopy` option addresses this need.

### Step 1. Create an Empty Volume

```bash
docker volume create ps005-nocopy
```

### Step 2. Mount Onto a Directory With Image Data While Disabling Copy-Up

```bash
docker run -d \
  --name ps005-no-seed \
  --mount type=volume,src=ps005-nocopy,dst=/srv/app/data,volume-nocopy \
  volume-seed-lab:v2

docker exec ps005-no-seed sh -c \
  'ls -la /srv/app/data; test ! -e /srv/app/data/seed.txt'
```

Result: the volume **does not receive** `seed.txt`/`original.txt` from the image, and the target directory appears empty (aside from standard directory entries like `.`/`..`). The files still exist in the v2 image layer, **obscured**.

### Step 3. Write New Data Into the Volume

```bash
docker exec ps005-no-seed sh -c \
  'printf "independent\n" > /srv/app/data/created-by-app.txt'

docker exec ps005-no-seed cat /srv/app/data/created-by-app.txt
```

`volume-nocopy` only prevents **copying image content into the volume at mount time**; **it does not make the volume read-only**. As long as the mount defaults to writable and the user has permissions, the app can still create files on the volume.

### Equivalent Syntax With `-v`

The Docker CLI also supports this option for named volumes in `-v` form:

```bash
# Syntax illustration only; no need to run another container.
docker run -v ps005-nocopy:/srv/app/data:volume-nocopy \
  volume-seed-lab:v2
```

To declare the volume name, mount point, and options clearly, `--mount` is usually easier to read in documentation and complex scripts. **`volume-nocopy` does not apply to bind mounts**: bind mounts never perform image population.

## 8. Lab 5 — Bind Mounts Always Obscure Directories and Never Seed Data From the Image

A **bind mount** exposes a host directory inside the container. It **does not** automatically copy files from the image as an empty volume does. That is why "volume" and "bind mount" should not be used interchangeably when diagnosing obscured files.

### Step 1. Create a Host Directory With a File

On Linux/macOS/WSL with Bash:

```bash
mkdir -p ./ps005-host-data
printf 'host-file\n' > ./ps005-host-data/host-only.txt
HOST_DATA="$(pwd)/ps005-host-data"
```

The host directory must **exist** before using `--mount type=bind`. With Docker Desktop, make sure the path is shared/accessible to the Docker daemon per Desktop settings.

### Step 2. Mount Over the Exact Path Containing Image Files

```bash
docker run --rm \
  --mount "type=bind,src=$HOST_DATA,dst=/srv/app/data,readonly" \
  volume-seed-lab:v2 \
  sh -c 'ls -la /srv/app/data; test ! -e /srv/app/data/seed.txt'
```

You see `host-only.txt` instead of `seed.txt` and `original.txt`; Docker does not copy image files into `$HOST_DATA`. The `readonly` option protects the host directory from normal writes from the container during the lab.

Afterward you can inspect on the host:

```bash
ls -la "$HOST_DATA"
cat "$HOST_DATA/host-only.txt"
```

No new `seed.txt` was copied from the image. If you replaced the bind mount with a **standard empty volume**, default copy-up could create `seed.txt` inside the volume; the difference comes down to **mount type**.

### Warning About `-v` vs. `--mount` When Host Source Does Not Exist

For bind mounts, `--mount type=bind,src=...` usually requires the host source to exist, whereas `-v host-path:container-path` can automatically create a **directory** on the host if the source is missing. That makes it easy to obscure an image path with a newly created empty host directory, leading the app to think files disappeared.

Error example:

```bash
# DO NOT RUN with important data paths:
# If ./config-host does not exist yet, -v may create a host directory.
docker run -v "$(pwd)/config-host:/srv/app/data" volume-seed-lab:v2
```

To avoid surprises, verify the host source beforehand, prefer explicit `--mount` syntax, and do not mount over image directories containing data without a clear plan.

## 9. Docker Compose: Default Copy-Up and `nocopy: true`

Compose lets you declare named volumes in its configuration file. The population/obscuring mechanism is still handled by Docker Engine when creating containers.

### 9.1. Standard Named Volume

Example `compose.yaml`:

```yaml
services:
  app:
    image: volume-seed-lab:v1
    command: ["sleep", "3600"]
    volumes:
      - app-data:/srv/app/data

volumes:
  app-data:
```

Run in the directory containing the Compose file and the built image:

```bash
docker compose up -d
docker compose ps
docker compose exec app sh -c 'ls -la /srv/app/data'
docker compose config
```

With a new Compose project and non-existent volume, Docker creates the project's named volume—typically prefixed by project name—and **can seed image contents into the empty volume**.

If you change `volume-seed-lab:v1` to `volume-seed-lab:v2` and recreate the service, the **already-populated** volume continues to be used; Docker **does not auto-upgrade** `seed.txt` from v1 to v2.

### 9.2. Disabling Copy-Up in Compose

The long syntax of `services.*.volumes` includes `volume.nocopy`:

```yaml
services:
  app:
    image: volume-seed-lab:v2
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app-data
        target: /srv/app/data
        volume:
          nocopy: true

volumes:
  app-data:
```

Use a **different Compose project/empty volume** when testing the difference of `nocopy: true`. If you reuse the volume already populated in Section 9.1, switching from default to `nocopy: true` **does not delete old data**; the option only prevents copy-up when initializing an empty volume from the image.

### 9.3. Checking Lifecycle With `down` and `down -v`

```bash
# Stops and removes Compose-managed containers/networks;
# normally does NOT remove named volumes:
docker compose down

# WARNING: only for lab projects whose data may be deleted.
docker compose down -v
```

`docker compose down -v` can delete the project's declared named volumes and container-attached anonymous volumes; do not run it in environments with data to retain. A named volume declared with `external: true` is managed outside the project and is not deleted by Compose via the standard mechanism.

**Do not use "down then up" to test initial copy-up** if the volume still contains data. To test the empty-volume case, prepare **a separate, truly empty volume** rather than deleting a production volume.

## 10. Named Volumes, Anonymous Volumes, and `VOLUME` in Dockerfiles

| Type | Example | How to identify | Lifecycle notes |
| --- | --- | --- | --- |
| **Named volume** | `--mount type=volume,src=ps005-seed,dst=/data` | Fixed name, reusable | Not lost just by deleting container; must be removed explicitly when needed |
| **Anonymous volume** | `--mount type=volume,dst=/data` | Docker generates a random name | Can survive normal container removal; `--rm` can delete container's anonymous volumes |
| **Dockerfile `VOLUME`** | `VOLUME /data` | Declares mount point in image | On container creation, Docker may create an anonymous volume for a mount point lacking another mount |
| **Bind mount** | `--mount type=bind,src=/host/path,dst=/data` | Mount from host path | Not a Docker volume; no copy-up from image |

Example:

```dockerfile
FROM alpine:3.23
RUN mkdir -p /data && printf 'default\n' > /data/example.txt
VOLUME /data
CMD ["sleep", "3600"]
```

When running a container from an image containing `VOLUME /data` without specifying another mount for `/data`, Docker Engine may create an **anonymous volume** there. If the volume is empty and no-copy is not enabled, default image data can be populated. However, each new container may receive **a different anonymous volume**, leading to the misconception "data got reset" if you do not reattach the exact old volume.

**Do not confuse `VOLUME` with `docker volume create`**: `VOLUME` is image mount-point metadata and does not pre-assign a predictable volume name across runs.

### `--rm` and Anonymous Volumes

`docker run --rm` removes the container upon exit and can also clean up **anonymous volumes** attached to the container per Docker's rules. Explicitly provided **named volumes** are not removed just because of `--rm`. When testing data that must persist, use a named volume intentionally.

## 11. Initializing Databases, Configurations, and Web Content: Proper Patterns

Volume population is useful, but it is not an automatic migration system. Choose the pattern matching the nature of the data:

| Data | Suitable pattern | Reason |
| --- | --- | --- |
| **Default static website** | Can seed an empty volume from image when content editing is desired | Copy-up provides starter files; subsequent image updates do not auto-update the volume |
| **Default configuration** | Usually kept in image or supplied via Config/Secret; if editable, copy from template in a controlled way | Avoids old config obscuring new config on upgrade |
| **Database data directory** | Dedicated named volume + database init/migration logic | Persistent state and schemas require migrations, backups, and locking |
| **User uploads** | Volume or backed-up external storage, not seeded from image | User-generated data, not part of the build artifact |
| **Temporary cache** | Tmpfs/separate cache as needed | Does not require permanent retention in image/writable layer |
| **SQL migrations** | Usually kept inside the image at a path **not obscured by mounts**, executed in a controlled way | If placed inside a volume-mounted directory, new scripts may not appear |

### Web Server Case: Sample Index File and Volume

A web server ships `/usr/share/nginx/html/index.html` in the image. When mounting an **empty** volume at `/usr/share/nginx/html`, the sample file may be copied into the volume. Afterward:

- The operator edits `index.html` inside the volume.
- A new image has a different website version.
- The new container uses **the same old volume**.
- Users still see the version from the volume, not automatically replaced by the new website version.

This works for content meant to be **edited and retained**; however, for a statically released website, it is often better **not to mount a volume over the static asset directory**, so content updates with every new image deployment.

### Init-From-Template Pattern When Volume Must Start Empty

If you want explicit initialization conditions and future migration support, place the **template outside the directory that will be mounted**:

```text
Image filesystem:
  /opt/defaults/config.yml    # stable template shipped with image
  /data/                      # will have a volume mounted
```

Entrypoint (logic illustration only):

```sh
#!/bin/sh
set -eu

if [ ! -e /data/config.yml ]; then
    cp /opt/defaults/config.yml /data/config.yml
fi

exec /usr/local/bin/app
```

This is **application-driven file initialization**, distinct from Docker copy-up. It has the advantage that the template stays visible at `/opt/defaults` when `/data` is obscured. However, checking `[ ! -e ... ]` then copying **is unsafe if multiple replicas start simultaneously**, does not handle schema migrations, and can overwrite data in special race cases. Real systems need idempotent/atomic init, proper locking, permissions, and backups.

**Do not blindly overwrite existing volume files from the image on every startup.** Doing so can wipe user edits or corrupt a database without a formal migration.

## 12. File Permissions, Unprivileged Users, and Read-Only Mounts

Population can mislead learners into thinking "files exist in the volume" implies "the app can write files." On Linux, access still depends on **UID/GID, mode, ownership, ACLs, mount options, and security policies**.

Suppose the application inside the image runs as:

```dockerfile
USER 10001:10001
```

If the volume or seeded directory is owned by root and only root has write access, the app may hit:

```text
Permission denied
```

Inspect:

```bash
# While the LAB container is running:
docker exec ps005-second id
docker exec ps005-second ls -ld /srv/app/data
docker exec ps005-second ls -l /srv/app/data
```

This lab uses Alpine's default root user, so its output does not prove a non-root production setup will work. With unprivileged users, design proper ownership in the image, volume provisioning, or an authorized init job. Never casually apply `chmod 777` or run privileged containers as a workaround.

### Read-Only Volume Differs From Read-Only Root Filesystem

```bash
# Volume mounted read-only:
docker run --rm \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data,readonly \
  volume-seed-lab:v2 \
  sh -c 'cat /srv/app/data/seed.txt'
```

`readonly`/`ro` restricts writes to that mount. Conversely, `docker run --read-only` applies to the container's **root filesystem** and **does not automatically make every volume read-only**. For a volume that must be read-only, specify the mount's read-only flag explicitly.

Note that mounting an empty volume read-only over a path containing sample data has population and permission nuances depending on the runtime/driver; in deployments, intentionally initialize data in a writable step first, then attach the volume `readonly` to consumers instead of relying on implicit behavior.

## 13. Inspecting Mounts and Data When the Application Reports "Missing Files"

Instead of recreating the container repeatedly or immediately deleting the volume, investigate in order:

1. **Identify container and image ID:** `docker ps -a`, `docker inspect`, see which image is actually running.
2. **Inspect mount configuration:** `docker inspect --format '{{json .Mounts}}' CONTAINER` for `Type`, `Name`, `Source`, `Destination`, and `RW`.
3. **Determine obscured directories:** compare `Destination` with the path the app needs. A mount on a parent directory obscures all child files too.
4. **Inspect current volume/bind data:** if the container is running, use `docker exec` with appropriate tools; if stopped, consider a helper container mounting the volume read-only.
5. **Compare with original image contents:** run another container from the same image **without mounting the suspected path**.
6. **Check permissions and user:** files present on the mount yet unreadable/unwritable by the user is a different problem from copy-up.
7. **Review deploy history:** did the volume already exist before the image changed, or did Compose create a new volume because the project name changed?
8. **Only after gathering evidence**, decide on migration, restoring from backup, adjusting mount config, or creating a new volume.

Read-only inspection commands:

```bash
docker context show
docker ps -a
docker inspect --format '{{.Image}} {{.State.Status}}' CONTAINER
docker inspect --format '{{json .Mounts}}' CONTAINER
docker volume ls
docker volume inspect VOLUME_NAME
```

If the app has stopped while the volume still exists, you can use a helper container to **read data without writing**:

```bash
# Replace VOLUME_NAME with the actual volume name when authorized to access it.
docker run --rm \
  --mount type=volume,src=VOLUME_NAME,dst=/data,readonly \
  alpine:3.23 sh -c 'ls -la /data'
```

**Important warning:** if you **mistype the name of a non-existent volume**, Docker can **create a new empty volume** instead of throwing an error, causing a false conclusion that "data is gone." Before using a helper container, always verify the name with `docker volume inspect VOLUME_NAME` and confirm the volume actually exists.

### Why Doesn't `docker diff` Solve Every Case?

`docker diff CONTAINER` shows changes in the container's filesystem/writable layer; **it does not provide a complete list of content modified directly on named volumes or bind mounts**. If `docker diff` omits `/srv/app/data`, that does not prove volume data remained unchanged.

Accurate comparison requires inspecting `.Mounts` and data on the **actual storage source**.

## 14. Common Errors Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Mounted empty volume and image files appeared | Docker **default copy-up** from target path | Verify volume and seed data; usually expected behavior |
| Mounted non-empty volume and image files are missing | Volume **obscures** target directory without merging files | Inspect `docker inspect .Mounts`; compare with unmounted container |
| New image has v2 config, but container still sees v1 | Old volume holds v1 content, obscuring new file | Use migration/config management; do not auto-delete data |
| Newly created volume is empty even though image has files | `volume-nocopy` enabled or mounted at path with no files | Check mount/target config; test with a fresh volume |
| Bind mount does not show default image files | Bind mount **does not copy-up** and obscures directory | Check host source and mount type |
| Ran with `-v` and lost image files | Host source did not exist, so Docker created an empty directory | Check host path; use `--mount type=bind` and create directories explicitly |
| `docker volume inspect` shows an unfamiliar path on Windows | Docker Desktop manages volumes inside a VM | Use CLI/helper container to view volume, do not edit files directly |
| Compose recreate caused data to look "lost" | Project name or volume name changed, or used a new volume | `docker volume ls`, `docker compose config`, check volume names |
| `docker compose down -v` deleted lab data | `-v` removes Compose-managed named/anonymous volumes | Restore from backup; avoid `down -v` in production |
| Volume has files, yet app gets `Permission denied` | UID/GID/mode/ACL mismatch | Check `id`, `ls -l`, design consistent permissions |
| Cannot delete named volume | Still referenced by a container | Check referencing containers; do not force-remove if data is needed |
| Volume is empty after container recreate | Container used a new anonymous volume instead of the old named volume | Specify a stable named volume and inspect `.Mounts` |
| File exists in image, yet `docker cp` from container misses it | Path is obscured by a mount | Create another container from image without the mount |
| App-written data missing from `docker diff` | App writes to a mount, not the writable layer | Read mount metadata and actual storage source |
| Files updated after restart without copy-up | Entrypoint/app has custom init/migration logic | Check entrypoint, logs, scripts, and deploy policy |

## 15. Data Lifecycle and Protection During Application Upgrades

Volumes surviving independently of containers support upgrades, yet **persistence does not equal backup**. A volume can still lose data through intentional deletion, disk failure, node loss, or storage subsystem incidents.

### Five Deployment Principles

1. **Separate immutable code/config from mutable data.** Release binaries and assets belong in the image; databases, uploads, and state belong in appropriate volumes/storage.
2. **Do not place updatable migration scripts inside the exact directory obscured by a volume.** Put binaries/scripts in a separate image path and grant them access to the volume at runtime.
3. **Back up before migrating.** Never rely on copy-up or container recreation as a schema conversion strategy.
4. **Pin the right volume at deploy time.** Docker Compose can vary volume names by project; Kubernetes PVCs and many drivers have their own lifecycles/rules—do not assume they behave identically to local named volumes.
5. **Restrict data access permissions.** Mount read-only for consumers, separate writer/reader duties, run as unprivileged users, and verify backups can be restored.

### Lab Named Volume Backup Example

This is an **example for test data only**. For real databases, quiesce the application or use a database-consistent backup tool; running `tar` while the app writes does not guarantee a transactionally consistent snapshot.

```bash
mkdir -p ./ps005-backups
BACKUP_DIR="$(pwd)/ps005-backups"

docker run --rm \
  --mount type=volume,src=ps005-seed,dst=/data,readonly \
  --mount "type=bind,src=$BACKUP_DIR,dst=/backup" \
  alpine:3.23 sh -c \
  'tar -C /data -czf /backup/ps005-seed.tar.gz .'

ls -lh ./ps005-backups/ps005-seed.tar.gz
```

Backups must be stored on separate storage with access controls, encryption, and retention appropriate for critical data. A backup file created without error does not prove it can be restored; test restoration in an isolated environment.

### Controlled Lab Resource Cleanup

**Only after finishing all labs, backing up anything you want to keep, and confirming the names below were truly created by you**, clean up the practice containers and named volumes:

```bash
# Specific containers created in the labs above:
docker rm -f ps005-second ps005-obscured ps005-no-seed

# WARNING: the command below DELETES DATA in the three lab named volumes.
docker volume rm ps005-seed ps005-existing ps005-nocopy

# Only remove images if no containers reference them and they are no longer needed:
docker image rm volume-seed-lab:v1 volume-seed-lab:v2
```

Container `ps005-first` was already removed in Lab 2. If any command reports an object does not exist, check existing names with `docker ps -a`/`docker volume ls` before continuing; **do not substitute a system-wide prune**. The host directories `ps005-host-data` and `ps005-backups` live on the host and are not deleted by `docker volume rm`; remove them separately only when you are sure you no longer need the created files.

## 16. Checklist Before Mounting Over a Populated Directory

- **Does the image path already contain files?** Inspect the image using a container without mounts.
- **Is the source a Docker volume or a bind mount?** Copy-up applies conditionally only to volumes.
- **Is the volume currently empty or populated?** Verify via inspect and a read-only helper, never guess from the name.
- **Is `volume-nocopy`/`nocopy: true` enabled?** If so, do not expect seed data.
- **Which directory will the mount obscure?** Mounting a parent directory obscures many nested files.
- **Does the data need to survive deployments?** If yes, manage named volumes explicitly and back them up.
- **Does the new image introduce new sample files or schemas?** Use controlled migrations rather than relying on copy-up.
- **Does the application user have permissions on the volume?** Check UID/GID and mount flags.
- **Is the container/Compose using the right volume name?** Verify project name, `.Mounts`, and volume name.
- **Is anything currently using the volume?** Never delete/prune without confirming the impact.
- **Is there a way to inspect the original image?** Run an unmounted container from the exact image digest if needed.
- **Is there a tested, restorable backup?** Especially before schema changes, migrations, or volume deletion.

## 17. Self-Check Questions and Exercises

**Question 1.** An image contains `/data/default.txt`. You create an empty named volume and mount it at `/data` without `volume-nocopy`. Can the file appear inside the volume? Why?

**Question 2.** A volume already has `/data/my.txt`, and the image has `/data/default.txt`. When mounting the volume onto `/data`, which files does the container see? Does Docker merge both directories?

**Question 3.** Image v2 has `seed=v2`, yet a new container attaching the old volume still reads `seed=v1`. Was image v2 built wrong? How do you verify?

**Question 4.** What does `--mount type=volume,src=data,dst=/data,volume-nocopy` change? Does it make the mount read-only?

**Question 5.** What is the difference between mounting an **empty volume** versus mounting an **empty bind mount** over an image directory containing files?

**Question 6.** Why doesn't `docker volume create data` immediately copy image contents into the volume?

**Question 7.** How does `docker run --rm` affect anonymous volumes versus named volumes when a container exits?

**Question 8.** A Dockerfile has `VOLUME /data`. Does that automatically set a fixed volume name across every container?

**Question 9.** Compose keeps volumes across `docker compose down`. Why does running `up` with a new image still show old data?

**Question 10.** A project needs to run new SQL migrations shipped in the image, yet the entire `/app` directory is obscured by a volume. How should you reorganize paths?

**Question 11.** When an application reports `Permission denied` on seeded files, what details should you check?

**Question 12.** Why can't you conclude a volume hasn't changed just because `docker diff` shows no matching entry?

**Question 13.** When you want to view original image files obscured by a volume, why should you create a separate unmounted container?

**Question 14.** A startup script checks if a file is missing and copies a template into the volume. Why does that logic need synchronization if multiple replicas start together?

**Question 15.** If you want to test `nocopy` without risking live data, how should you design your lab?

### Suggested Answers

1. **Yes.** An empty Docker volume mounted onto a populated path is populated from the image filesystem by default.
2. The container sees the volume's data, e.g., `my.txt`; underlying image files are obscured, with **no automatic merge**.
3. Not necessarily. Check image v2 using a container **without mounts**, then inspect mount metadata and the old volume's contents.
4. Prevents copy-up when the volume is empty; **does not enable read-only**.
5. An empty volume may receive a copy from the image; a bind mount **does not copy-up** and obscures image content.
6. At volume creation time, Docker does not yet know which image directory will be mounted or what data needs to be populated.
7. `--rm` can delete anonymous volumes attached to the container; explicitly supplied named volumes persist.
8. No. `VOLUME` declares a mount point, while Docker names anonymous volumes; for stability, use a named volume declared by the operator.
9. Named volumes are normally **not removed by `down`**, so when the new container reattaches, it still sees old data.
10. Place migrations/scripts at an image path **outside the mount**, mounting only the mutable data directory.
11. Check the application's UID/GID, file owner/mode/ACL, `.Mounts`, read-only flags, and security policies.
12. `docker diff` tracks the writable layer, not the full change history of a volume.
13. A new unmounted container sees the original image layers; unmounting directly inside a running container is not a standard operation.
14. Two replicas may both see the file missing and write concurrently, causing races/overwrites; use idempotent init and locking/atomic operations.
15. Create a **new test volume**, confirm it is empty, run test containers/images with different options, and **do not touch production volumes**.

## Official References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): rules for mounting over existing data, **copy-up with empty volumes**, `volume-nocopy`, and volume lifecycles.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mounts obscuring image directories and differences from volumes.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): distinguishing writable layers, volumes, bind mounts, and tmpfs.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): declaring named volumes and lifecycles with Compose.
- [Docker Docs — Compose service volumes](https://docs.docker.com/reference/compose-file/services/): long syntax `type: volume`, `source`, `target`, and `volume.nocopy`.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): creating volumes independently of containers.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): identifying driver, mountpoint, and metadata.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `-v`, and `--rm` syntax.
- [Docker Docs — Dockerfile reference, VOLUME](https://docs.docker.com/reference/dockerfile/#volume): declaring mount points in images.

**Key takeaway:** Docker **can copy image directory contents into an empty volume** when creating a container, unless `volume-nocopy` is used. However, a **populated volume** or a **bind mount** at the same path **obscures image contents** rather than merging with them. When upgrading images, never expect new sample files to automatically overwrite old volumes; manage data, permissions, migrations, and backups as distinct parts of the application lifecycle.
