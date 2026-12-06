# Evaluating Initial Contents When Mounting a Volume onto an Image Path

## 1. Core Question: Which Data Appears After Mounting?

Suppose a Docker image already contains `/opt/app/seed/version.txt` with content `v1`. In Docker Compose, you declare:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - app_data:/opt/app/seed

volumes:
  app_data:
```

When the container is created, will you see `version.txt` containing `v1`, an empty directory, or data written from a previous run?

**The answer depends on the mount type and the data state of the mount source:**

- With an **empty named volume**, Docker normally **copies existing contents at the target path in the container filesystem into the volume on first mount**, unless you disable this behavior with `nocopy`.
- With a **non-empty named volume**, the volume's contents are displayed at the mount path; the image's contents at that same path are **masked (hidden)**. Docker does not automatically overwrite old data with new files from the image.
- With a **bind mount** from a host directory, the host directory's contents are displayed; the image's contents at that same path are **masked**, even if the host directory is empty. There is no automatic copying of image files into the host directory like the default behavior of an empty named volume.
- With an **empty volume with `nocopy: true`**, Docker **does not** copy existing image contents into the volume; the target path may appear empty.

Distinguishing these four scenarios is the goal of this lesson in the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will practice building a reproducible stack, comparing image contents against persistent data, analyzing stale data during image upgrades, and learning how to avoid accidentally deleting data or leaking secrets.

After this lesson, you should be able to do five things:

1. Predict the contents at a path before and after attaching a named volume, bind mount, or volume with `nocopy`.
2. Accurately explain **copy-up/initial population** versus **a mount masking the image filesystem**.
3. Prove experimentally that rebuilding an image **does not automatically update** contents in a named volume that already holds data.
4. Distinguish data **copied by Docker on mount** from data **initialized by an entrypoint or application at runtime**.
5. Decide how to handle data retention, migrations, backups, and volume cleanup for dev, integration testing, or single-host deployment.

> **Note:** Examples use Docker Compose V2. The images, projects, paths, and volumes in the lab are strictly for experimentation. Never run `down --volumes` or delete volumes on systems holding real data without verifying backups.

## 2. Four Possible Outcomes at the Exact Same Path

Suppose image `demo-image:v1` contains:

```text
Image filesystem
└── /opt/app/seed/
    ├── version.txt        # "from-image=v1"
    └── settings.conf      # "default-config=on"
```

When mounting onto `/opt/app/seed` itself, expected outcomes are:

| Mount source type | Source state before mount | Copies files from image to source? | Contents visible to container at `/opt/app/seed` |
| --- | --- | --- | --- |
| Named volume | **Empty**, default | **Yes**, Docker can copy existing target contents into the volume | `version.txt`, `settings.conf` populated from the image |
| Named volume | **Already has data** | **No new copy-up occurs** | Volume contents; image files at the same path are masked |
| Named volume | Empty, `nocopy: true` | **No** | Empty, or data written by the application after start |
| Bind mount | Empty host directory | **No** | Empty directory from host; image files are masked |
| Bind mount | Host directory with files | **No** | Host files; image files at the same path are masked |
| No mount | — | No copy needed | Contents baked into the image, minus changes in the container's writable layer |

**Subtle detail:** Docker performs *population* for **empty volumes**, not as a blanket rule that "every mount pulls files from the image". Moreover, copy-up happens at **container creation and eligible volume attachment time**, not on every application restart or whenever an image changes.

### Visual Flowchart

```mermaid
flowchart TD
    A["Image has /opt/app/seed/version.txt = v1"] --> B{"What is mounted at /opt/app/seed?"}
    B -->|No mount| C["Reads v1 file from image"]
    B -->|Empty named volume| D{"nocopy?"}
    D -->|false default| E["Copies image contents to volume<br/>Container reads v1 from volume"]
    D -->|true| F["Does not copy<br/>Container sees empty volume"]
    B -->|Non-empty named volume| G["Keeps volume contents<br/>Masks image data"]
    B -->|Bind mount| H["Shows host data<br/>Masks image data"]
```

In the named volume branch, after Docker populates it, `version.txt` **resides inside the volume**; the container is no longer reading the file directly from the image layer at that mounted path. This distinction explains many "we updated the image yet the files stayed old" incidents.

## 3. Why Can a Mount Mask Image Contents?

A container created from an image has a filesystem composed of built image layers and a runtime writable layer. When a source is mounted onto `/opt/app/seed`, Docker presents **the mount source's filesystem at that location**.

Imagine placing a sheet of cardboard over a printed page: the text underneath is not erased, yet it is **invisible at that path** while the cardboard sits on top. For bind mounts or non-populated volumes, this is the clearest mental model.

For example, suppose an image has:

```text
/opt/app/
├── binary
└── seed/
    ├── version.txt
    └── settings.conf
```

You bind-mount an empty host directory onto `/opt/app/seed`. When the container runs:

- `/opt/app/binary` remains visible because it **lies outside the mount path**.
- `/opt/app/seed/version.txt` is invisible because it **is masked by the host directory's contents**.
- If the app looks for `/opt/app/seed/settings.conf` on startup, it may report a missing file even though the Dockerfile executed `COPY` for it.

Renaming the container, changing `hostname`, or adding `expose` will not fix this error. You must inspect **`volumes`, the mount source, and the target path**.

### Are Files Deleted from the Image?

**No.** A mount hides the path inside the running container; it does not modify the built image. You can launch **another container from the same image without mounting the volume** to see the original files. In the lab, we will verify this exact behavior.

### Target Paths Must Be Chosen Carefully

Mounting a volume onto the entire application directory like `/app` can accidentally mask executables, libraries, or required config files. In real applications, separate:

```text
/opt/app/bin/          # Immutable binaries/assets from the image
/opt/app/config/       # Default config; can be intentionally overridden
/var/lib/myapp/        # Runtime data requiring persistence
```

If an application needs "default config templates from the image that can later be edited persistently", design an explicit populate/migrate mechanism rather than relying on unverified mount behavior.

## 4. Empty Named Volumes: What Does Docker Copy and When?

### 4.1. Initial Population Mechanism (Copy-Up)

When Docker creates a container with an **empty volume** mounted to a path that **already contains files or directories in the container**, Docker normally copies the existing target contents into the volume, unless `nocopy` is configured.

Example:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - app_seed:/opt/app/seed

volumes:
  app_seed:
```

If `app_seed` does not exist yet, Compose instructs Docker to create that named volume. When the container is created and the volume is attached:

1. Docker sees `/opt/app/seed` containing existing files from the container/image filesystem.
2. The volume source is empty and `nocopy` is not enabled.
3. Docker populates the initial data into the volume.
4. The container sees the data **through the volume mount** at the same path.

The actual named volume name normally includes a project prefix, e.g. project `seed-lab` + key `seed_data` becomes `seed-lab_seed_data`. If the config uses a fixed `name:` or `external: true`, naming and lifecycle differ; never assume every volume is always project-isolated.

### 4.2. An Empty Volume Does Not Have to Be Brand New

The determining condition is **whether the volume is empty at mount time**, not just the age of the volume. An existing named volume that has been completely emptied can also be populated when attached to a path holding data in a new container, unless `nocopy` is set.

Therefore, do not oversimplify the rule as "copy only happens the very first time a volume is created". Always check **actual volume contents and mount options**.

### 4.3. Data Generated After the Container Starts Is Different

If the target path in the image is originally empty, Docker has no initial files to copy. Afterward, the entrypoint or application process may create new files at the mounted path; those files are written **directly into the volume**.

Two processes must be distinguished:

| Process | When does it happen? | Who performs it? |
| --- | --- | --- |
| Docker populates empty volume | At container creation and eligible volume mount | Docker Engine |
| Entrypoint creates initial config/DB | At process startup per application logic | Entrypoint script or program |
| Migration/schema update | When a migration job runs | Migration tool or application |
| User data writes | During request handling | Application inside the container |

A volume holding image-copied files does not mean a database finished initializing, migrations succeeded, or the healthcheck is `healthy`.

## 5. Non-Empty Volumes: Files Are Not Updated Simply by a New Image

Suppose on the first run, image `v1` creates:

```text
/opt/app/seed/version.txt = from-image=v1
```

Docker populated that file into `app_seed`. Later you build a new image `v2` containing:

```text
/opt/app/seed/version.txt = from-image=v2
/opt/app/seed/new-default.conf = enabled
```

When recreating the container **while still attaching the same populated named volume**:

- `/opt/app/seed/version.txt` inside the container **can still be `from-image=v1`**, because the volume holds the old copy.
- `new-default.conf`, present only in image `v2`, **may not appear** in the container at the mounted path, because Docker does not merge new image files into a non-empty volume.
- User-written files in the volume remain intact, provided the volume is not removed and the application does not overwrite them.

**Conclusion:** Upgrading an image **is not** an operation that updates already-mounted data. If formats, schemas, or default files inside a volume must change, you need an explicit migration strategy, conditional sync, or idempotent bootstrap logic.

### Why Is This Both a Strength and a Risk?

Strength: users retain state, uploaded files, database records, or customized configuration across container recreations. Risk: "default" data copied from an older image can become **stale** or **incompatible** with the application in the new image.

Consequently, never "fix" stale volume files by immediately deleting the volume. Deleting it may wipe real user data that must be preserved.

## 6. `nocopy`: Disabling Copy-Up on Empty Volumes

In Compose, you can use long syntax for volumes to enable `nocopy`:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - type: volume
        source: clean_data
        target: /opt/app/seed
        volume:
          nocopy: true

volumes:
  clean_data:
```

Meaning:

- `type: volume`: source is a Docker volume, not a bind mount.
- `source: clean_data`: volume key at the Compose project level.
- `target: /opt/app/seed`: path inside the container.
- `volume.nocopy: true`: do not copy existing files at the target path in the image/container into an empty volume.

If `clean_data` is empty, the container will not see `/opt/app/seed/version.txt` from the image at the mounted path. The application must prepare volume data itself, or you must seed/migrate in a separate step.

**`nocopy` does not delete existing data.** If the volume already contains files, the mount still shows those files. This option strictly controls initial population into an empty volume; it is neither a reset command nor a write-blocking mechanism.

When should you consider `nocopy`?

- The image directory holds sample files you **do not want** silently copied into runtime data.
- You run a dedicated, versioned seed/migration workflow with explicit error checking.
- The directory holds large assets and default copying does not fit your architecture.

Do not turn on `nocopy` casually if the application **expects** default files to be present at the mount target. Test against both **fresh** volumes and **existing** data before deploying.

## 7. Bind Mounts: Host Contents Mask Image Contents

Example:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - type: bind
        source: ./host-data
        target: /opt/app/seed
```

When `./host-data` is an empty directory on the host, the container sees an **empty directory** at `/opt/app/seed`. Docker does not automatically copy `version.txt` from the image to `./host-data`. If the host directory contains its own `version.txt`, the host file's contents appear at the target path.

Key differences from named volumes:

| Criterion | Named volume | Bind mount |
| --- | --- | --- |
| Where does source data live? | Managed by Docker in the Engine volume store | At the specified host path |
| Source empty, image target has files | Docker can **populate** target data by default | Image contents are **masked**, not auto-populated |
| Moving project to another machine | Needs backup/restore or volume transfer method | Must prepare corresponding host path and data |
| Dependency on host path layout | Lower in Compose declaration | Higher, especially relative paths and file permissions |
| Best suited for | Databases/state, persistent caches, app data | Dev source code, host config files, intentionally shared directories |

With short-syntax bind mounts, Compose/Docker may create a missing host path as a directory in some cases. Long syntax lets you control path creation with `bind.create_host_path` where supported. **Proactively create and verify host paths beforehand**, especially when mounting a single config file, so the container does not see an empty directory instead of the expected file.

### Risk of Bind-Mounting the Entire Application Source Tree

In development, a configuration such as:

```yaml
services:
  web:
    build: .
    volumes:
      - ./:/app
```

makes host source code available in the container. Yet it can also **mask** artifacts the image built inside `/app`, such as dependencies, bundles, or binaries. If `node_modules`, `dist`, or config files go missing, the culprit is sometimes the bind mount rather than a failed Dockerfile step.

There is no rule that **every** build-artifact directory should be bind-mounted. Design image paths, bind mounts, and named volumes according to data type.

## 8. Lab: Observing Copy-Up, Stale Data, `nocopy`, and Bind Mounts

This lab is structured to **avoid databases** and prevent variability from complex init entrypoints. You will build an Alpine image with two sample files, observe a named volume, rebuild a `v2` image, and verify the old data remains intact.

### 8.1. Requirements and Scope

- Docker Engine running and Docker Compose V2 working.
- Ability to pull `alpine:3.20` on first build.
- Use a **fresh practice directory**, e.g. `compose-volume-seed-lab/`.
- Commands strictly use project `seed-lab`. Never target volume or container names of running applications.
- No host ports need to be published; most checks use `docker compose exec`.

### 8.2. Create `Dockerfile` — Two Sample Files Baked into the Image

```dockerfile
FROM alpine:3.20

ARG SEED_VERSION=v1

RUN mkdir -p /opt/app/seed \
    && printf 'from-image=%s\n' "$SEED_VERSION" > /opt/app/seed/version.txt \
    && printf 'default-config=on\n' > /opt/app/seed/settings.conf

WORKDIR /opt/app
CMD ["sh", "-c", "while :; do sleep 3600; done"]
```

When built with `SEED_VERSION=v1`:

```text
/opt/app/seed/version.txt    → from-image=v1
/opt/app/seed/settings.conf  → default-config=on
```

`CMD` simply keeps the container running so you can use `exec`; this is not a production app. Do not declare `VOLUME` in the Dockerfile so Compose explicitly controls mounts in every test.

### 8.3. Create `compose.yaml` — Default Named Volume Mount

```yaml
services:
  app:
    build:
      context: .
      args:
        SEED_VERSION: v1
    image: compose-volume-seed:lab
    volumes:
      - seed_data:/opt/app/seed

volumes:
  seed_data:
```

Configuration:

- Builds local image `compose-volume-seed:lab` from Dockerfile with `ARG SEED_VERSION=v1`.
- Mounts named volume `seed_data` onto **the exact directory holding the two files in the image**.
- Omits `nocopy`, leaving Docker's default empty-volume population active.
- Uses project name `-p seed-lab`; the actual volume is typically named `seed-lab_seed_data`.

### 8.4. Run A — Empty Named Volume Receives Initial Data

In the directory holding both files:

```bash
docker compose -p seed-lab config --quiet
docker compose -p seed-lab build app
docker compose -p seed-lab up -d --no-build app

docker compose -p seed-lab ps
docker compose -p seed-lab exec -T app ls -la /opt/app/seed
docker compose -p seed-lab exec -T app cat /opt/app/seed/version.txt
docker compose -p seed-lab exec -T app cat /opt/app/seed/settings.conf
```

If `seed_data` does not exist yet, Compose creates it when starting the service. **Expected** initial output:

```text
from-image=v1
default-config=on
```

Inspect the volume Compose created:

```bash
docker volume ls --filter label=com.docker.compose.project=seed-lab
docker volume inspect seed-lab_seed_data
```

`docker volume inspect` returns metadata like name, driver, and mountpoint; it **does not** print the contents of `version.txt`. If your setup uses a custom volume name, do not hard-code `seed-lab_seed_data`—read the actual name from Compose/Docker.

**Why did the files appear?** Not because Docker ignored the volume. On the contrary, Docker **copied** the initial data into the empty named volume, and the container now reads those files via the volume mount.

### 8.5. Write New Data to the Volume, Then Recreate the Container

Write a "user-created" file in the lab:

```bash
docker compose -p seed-lab exec -T app \
  sh -c 'printf "written-at-runtime\n" > /opt/app/seed/user-state.txt'

docker compose -p seed-lab exec -T app cat /opt/app/seed/user-state.txt
```

Expected value: `written-at-runtime`. The file resides in the **volume**, not merely in the container's writable layer.

Stop and remove the container and network while **keeping the named volume**:

```bash
docker compose -p seed-lab down

# Same project name and same Compose file
docker compose -p seed-lab up -d --no-build app
docker compose -p seed-lab exec -T app cat /opt/app/seed/version.txt
docker compose -p seed-lab exec -T app cat /opt/app/seed/user-state.txt
```

Expected output: `from-image=v1` and `written-at-runtime` still appear. Regular `down` **does not delete named volumes**; when bringing up the new container, the volume is already populated, so Docker does not re-copy from the image.

Note that `docker compose restart app` **does not create a new container** and does not reset the volume. To prove persistence, `down` then `up` above is much clearer.

### 8.6. Run B — Build `v2` Image, Yet Volume Keeps `v1` Contents

Create override file **`compose.v2.yaml`**:

```yaml
services:
  app:
    build:
      args:
        SEED_VERSION: v2
```

Then build the new image and apply it:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml build app

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml up -d --no-build app

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml exec -T app cat /opt/app/seed/version.txt

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml exec -T app cat /opt/app/seed/user-state.txt
```

Because the volume already holds data from Run A, the output **inside the volume-mounted container** is still expected to be:

```text
from-image=v1
written-at-runtime
```

Why not `v2`? The new image contains the updated `version.txt`, yet when the container attaches **the same already-populated volume**, the volume's contents take precedence. Docker does not overwrite volume files with changed files from the image.

To prove the image **truly is `v2`**, run a **one-off container without mounting the volume** from the newly built image:

```bash
docker run --rm --entrypoint cat \
  compose-volume-seed:lab /opt/app/seed/version.txt
```

Expected output:

```text
from-image=v2
```

**These two contrasting reads are the centerpiece of the lesson:**

| Read path | Active image | Volume mounted at `/opt/app/seed`? | Result |
| --- | --- | --- | --- |
| `docker compose exec app cat ...` | Image v2 | Yes, populated `seed_data` volume | `from-image=v1` |
| `docker run --rm --entrypoint cat ...` | Image v2 | **No** | `from-image=v2` |

Seeing a container print `v1` is **insufficient to conclude** that the `v2` build failed. Check whether the inspected path comes from the image or a volume.

### 8.7. Run C — Mount an Empty Volume with `nocopy: true`

Create **`compose.nocopy.yaml`**:

```yaml
services:
  no-copy:
    profiles: ["nocopy"]
    image: compose-volume-seed:lab
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: volume
        source: nocopy_data
        target: /opt/app/seed
        volume:
          nocopy: true

volumes:
  nocopy_data:
```

With the image built in Run B, launch the test service:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy up -d --no-build no-copy

docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy exec -T no-copy ls -la /opt/app/seed

docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy exec -T no-copy \
  sh -c 'if test -e /opt/app/seed/version.txt; then echo FOUND; else echo NOT_COPIED; fi'
```

If `nocopy_data` is a new empty volume, expected output is: **`NOT_COPIED`**. `version.txt` still exists inside the `v2` image, yet it was not copied into the new volume because of `nocopy: true`.

`docker run --rm --entrypoint cat compose-volume-seed:lab /opt/app/seed/version.txt` still prints `from-image=v2`, confirming the image file was never deleted.

**Note:** Never attach a `nocopy_data` volume left over with data from a previous test and conclude `nocopy` "does not work". A populated volume continues showing its existing data; `nocopy` does not wipe it.

### 8.8. Run D — Bind-Mount an Empty Host Directory

Inside the lab directory, create host directory **`host-empty`** and ensure it **contains no files**:

```bash
mkdir host-empty
```

`mkdir` may report the directory already exists if you are repeating the lab; check its contents first. Never delete a host directory containing real work data just to make it "empty".

Create **`compose.bind.yaml`**:

```yaml
services:
  bind-probe:
    profiles: ["bind"]
    image: compose-volume-seed:lab
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./host-empty
        target: /opt/app/seed
```

Run:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind up -d --no-build bind-probe

docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind exec -T bind-probe ls -la /opt/app/seed

docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind exec -T bind-probe \
  sh -c 'if test -e /opt/app/seed/version.txt; then echo FOUND; else echo HIDDEN_BY_BIND; fi'
```

If `./host-empty` is truly empty, expected output is: **`HIDDEN_BY_BIND`**. Docker does not copy image contents into the host directory. The `v2` file in the image still exists, yet is masked by the bind mount at the container's target path.

You can add a test file to `host-empty` with an editor and run `ls` inside the container: the host content immediately appears under `/opt/app/seed`. That is filesystem sharing, not an image build step.

### 8.9. Complete Lab Results Table

| Test | Active image | Source mounted at `/opt/app/seed` | Data seen by container |
| --- | --- | --- | --- |
| A | v1 | Named volume `seed_data`, **empty** at creation | Default files from v1 copied into volume |
| After A | v1 | `seed_data` holding runtime file | `version=v1` + `user-state.txt` |
| B | v2 | **Same populated `seed_data`** | Still `version=v1` + `user-state.txt` |
| Check image B | v2 | **No mount** | `version=v2` |
| C | v2 | Empty named volume `nocopy_data`, `nocopy: true` | Image files masked; not populated |
| D | v2 | Empty bind mount `./host-empty` | Image files masked; not copied to host |

If you observe different results, **do not rush to edit the Dockerfile**. Check project name, override files, old volumes, build state, and actual mounts first.

## 9. Using `inspect` to Prove Where Data Comes From

These commands inspect the container's mount sources rather than guessing from filenames.

### 9.1. What Resources Do Compose and Docker See?

```bash
# Effective Compose model
docker compose -p seed-lab -f compose.yaml config

# Container list, including stopped containers
docker compose -p seed-lab -f compose.yaml ps -a

# Find volumes labeled for the project
docker volume ls --filter label=com.docker.compose.project=seed-lab

# Inspect metadata of a created named volume
docker volume inspect seed-lab_seed_data
```

If the running container was launched with override `compose.v2.yaml`, pass that same file to `config` or `ps`. Using a different set of files during troubleshooting makes it easy to think Compose is reading the wrong image or volume.

### 9.2. Inspecting Container Mounts

In bash/zsh:

```bash
cid="$(docker compose -p seed-lab -f compose.yaml ps -q app)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

In Windows PowerShell:

```powershell
$cid = docker compose -p seed-lab -f compose.yaml ps -q app
docker inspect --format '{{json .Mounts}}' $cid
```

Mount details usually include:

- `Type`: `volume` or `bind`.
- `Name`: volume name when the source is a Docker volume.
- `Source`: Docker Engine-managed source path or host path for bind mounts.
- `Destination`: path inside the container, e.g. `/opt/app/seed`.
- `RW`: whether the mount is writable or read-only.

If `Type=volume` and `Destination=/opt/app/seed`, contents read in `app` come from that volume rather than directly from the same path in the image. `docker inspect .Mounts` **does not show which files were copied at creation time**; to determine that, compare volume contents against image contents and container creation timing.

### 9.3. Do Not Edit Data via Docker's Internal Path

`docker volume inspect` can output a volume's `Mountpoint` on the Engine. On Docker Desktop, that path may even reside inside the virtual machine rather than a regular host OS folder.

**Do not directly edit** files in the volume store by accessing Docker's mountpoint. Instead, use a dedicated inspection/backup container, an application script, or an explicit data-management workflow. Direct mountpoint edits risk breaking ownership, permissions, synchronization, or corrupting databases.

## 10. Database Data: Docker Copy-Up Differs from Application Initialization

Example PostgreSQL service:

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: change_me_for_real_use
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:
```

This YAML **illustrates mount configuration**; trivial passwords must never be used in real environments. The PostgreSQL image includes entrypoint logic that initializes the data directory when no database exists yet, runs `initdb`, creates the user/database, and executes init scripts per image policy.

That is **different** from Docker copy-up:

- Docker copy-up is a **filesystem mount** step triggered by an empty volume and existing target contents when creating the container.
- PostgreSQL initialization is an **entrypoint/application process running afterward**, driven by data directory state and image-specific rules.
- If `db_data` holds an old database, a new image does not re-create a clean database just because YAML changed.
- Changing `POSTGRES_DB` or `POSTGRES_PASSWORD` in Compose **does not automatically** create an additional database or change an existing user's password in an already-initialized data directory.

The same holds for Redis: mounting `/data` for AOF or RDB preserves state, not a promise that Docker will automatically migrate contents when the Redis image changes. Migration, backup, and compatibility steps must be designed separately.

**Never run `down --volumes` as a way to fix database startup errors in production.** That command can wipe critical data; first diagnose the cause and ensure verified backups/restores exist.

## 11. Copy-Up and Security: What Should Not Be Inside Images or Volumes?

### 11.1. Secrets Can Be Copied Unintentionally

If an image contains a sensitive file inside a directory later mounted with an **empty named volume**, initial population can **copy that sensitive file** into persistent storage. Removing the file from the image in a later release or editing the Dockerfile **does not delete** the copy sitting inside the volume.

Anti-pattern to avoid:

```text
Image contains /opt/app/seed/production-token.txt
         |
         v
Empty named volume mounted at /opt/app/seed
         |
         v
Token is copied into volume and can persist across many up/down cycles
```

Better: **never bake real secrets into a Docker image in the first place**. Use proper runtime secrets or a secret manager with restricted read access. If you discover a secret was baked into an image or copied into a volume, revoke/rotate it, purge copies, and audit affected logs, caches, and backups.

### 11.2. File Permissions and Ownership

When image files are populated into a volume, file permissions and owner/group can affect container processes, especially if the image runs as a non-root user. In the Alpine lab, the container runs as root by default so file writes work simply; **do not generalize** this behavior to non-root production images.

If an app reports `Permission denied`, check:

- The UID/GID the app runs under inside the container.
- Ownership and mode of the mounted directory.
- Read-only/read-write state of the mount.
- Host filesystem permission differences with bind mounts, especially Docker Desktop/rootless.

Never resolve permission errors with `chmod 777` or by defaulting to root. Adjust ownership, permissions, and storage policy following least privilege.

### 11.3. Images, Secrets, and Volumes Have Separate Lifecycles

| Resource | Typically updated by | Does not automatically guarantee |
| --- | --- | --- |
| Image | `docker compose build`, `pull`, publishing a new tag/digest | Volume data gets updated |
| Container | `docker compose up`, `restart`, `down` | Named volume gets deleted when container is removed |
| Named volume | Application writes, migrations, volume admin operations | New image files overwrite old data |
| Runtime secret | Secret provisioning/rotation workflows | Old secrets vanish from images/volumes that previously captured them |

When planning a single-host deployment, manage all four lifecycles deliberately.

## 12. CI and Development Environments: Preventing Test Data from "Sticking"

In integration testing, you often want a **clean** database/cache on every run. Yet if two jobs reuse the same project name and named volume, stale data can break tests or cause flakiness.

Example:

```bash
# Each CI run uses a dedicated project name
docker compose -p ci-4821 up -d
docker compose -p ci-4821 ps
```

With volumes namespaced by project by default, `ci-4821_data` and `ci-4822_data` are two independent volumes. However, this **does not hold** if the config intentionally uses a fixed `volumes.<name>.name` or `external: true` to share a volume.

### Three Test Data Management Strategies

| Strategy | How it works | Notes |
| --- | --- | --- |
| Clean test per run | Unique project name, fresh volume, controlled seed/migration | Clean up after saving artifacts and checking tests |
| Reused test data | Keep named volume across multiple `up/down` runs | Data easily grows stale or skews results |
| Standard snapshot/fixture | Seed specific dataset via versioned, tested scripts | Verify fixtures, schema, idempotency, and readiness timing |

Do not treat an "empty Docker volume" as a guarantee that "the DB is ready for tests". Test runners must wait for an appropriate healthcheck, run required migrations/seeds, and inspect the test **exit code**. Never rely on `depends_on` as a full substitute for retries and runtime error handling.

### If You Want to Reset the Lab to Observe Copy-Up Again

After confirming the **exact project and volumes hold only test data**, you can clean up:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml \
  -f compose.nocopy.yaml -f compose.bind.yaml \
  --profile nocopy --profile bind down --volumes
```

This removes **project-declared named volumes** and related anonymous volumes. It **does not delete the host directory `./host-empty`** of the bind mount; to clean that directory, inspect it separately and confirm it holds nothing worth keeping.

After cleanup, running `docker compose -p seed-lab up -d --no-build app` with `compose.yaml` populates the new volume from whichever image/tag **currently exists**, not necessarily `v1`. Because you rebuilt tag `compose-volume-seed:lab` as `v2` during the lab, to observe `v1` again you must **rebuild** under the `v1` configuration first.

**Caution:** If a project uses shared volumes or evolving configs, never decide to delete solely from `-p`. Inspect the volume list and data before running destructive commands. `down --volumes` is not the default choice for apps with real databases.

## 13. Diagnosing Unexpected Initial Contents

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| New named volume lacks image files | Image path had no files at mount time, `nocopy` enabled, or mounted to a different path | Check Dockerfile, `docker run` without mount, `docker compose config`, and `.Mounts` |
| After building v2, container still reads v1 file | Volume already contained data populated during v1 run | Read image contents via container **with no mount**; check attached volume |
| Using bind mount makes default files "disappear" | Host directory masks image contents | Check `source` path, host file existence, `.Mounts.Type=bind` |
| `nocopy: true` yet old files still appear | Volume was not empty—held prior-run files or app generated them | Check source volume and entrypoint commands; test with a disposable fresh volume |
| Data disappears after `up` on another project | Two projects have distinct named volumes; wrong project targeted | Check `-p`, actual volume name, and mount `Destination` |
| Two projects see identical data | Shared `external` volume or fixed `name:` | Check `external`, `name`, `docker volume inspect` |
| Data lost after `down --volumes` | Named/anonymous volumes were removed | Restore from backup if available; never use this command outside labs |
| Database does not re-init after changing `POSTGRES_DB` | Entrypoint initializes only when data directory is uninitialized | Inspect existing DB, run appropriate SQL/migration; do not delete volume |
| App reports `Permission denied` on mounted folder | Mismatched UID/GID, mode, or bind/volume permissions | Check user, ownership, mount RW, security policies |
| Sample files exist in image yet app fails to start | Mount masked required executables/configs | Inspect target scope; avoid mounting over the whole app directory |
| Seeded files reappear after "deleting everything" | Volume became empty and Docker re-populated on mount | Distinguish deleting files inside volume, deleting volume, and `nocopy` |
| Volume contents differ from what services expect | Multiple containers mounting volume, concurrent writes, or missing locks | Review sharing design, concurrency, and data format |

### Non-Destructive Verification Command Set

```bash
# Check config model without creating containers
docker compose -p seed-lab -f compose.yaml config

# View containers and images in the project
docker compose -p seed-lab -f compose.yaml ps -a
docker compose -p seed-lab -f compose.yaml images

# Read data from the running service
docker compose -p seed-lab -f compose.yaml exec -T app ls -la /opt/app/seed
docker compose -p seed-lab -f compose.yaml exec -T app cat /opt/app/seed/version.txt

# Read the version inside the image with no volume mounted
docker run --rm --entrypoint cat compose-volume-seed:lab /opt/app/seed/version.txt

# Inspect volume names/metadata
docker volume ls --filter label=com.docker.compose.project=seed-lab
docker volume inspect seed-lab_seed_data
```

If containers were started with override `compose.v2.yaml`, include that override in Compose commands when inspecting the effective model. `docker run` above starts a new container **with no volume attached**, solely to inspect image contents. These commands do not guarantee runtime data safety if multiple writers or transactions are active; database backups require application-consistent methods.

## 14. Outcome Prediction Exercises

### Q1. Empty Named Volume and Files Present in the Image

An image contains `/usr/share/app/welcome.txt = hello`. Compose mounts an empty named volume `site_data` at `/usr/share/app`, without `nocopy`. Under normal conditions, does the container see `welcome.txt`?

**Answer:** Yes, Docker can populate files from the container/image target into the empty volume by default. Afterward, the file resides in the volume; do not regard it as reading directly from the image.

### Q2. Recreating the Container After User Data Writes

After the first run, volume `site_data` holds `welcome.txt = edited` and `user.txt`. You run `down` then `up` on the same project without `--volumes`. Which files remain?

**Answer:** Typically both `welcome.txt = edited` and `user.txt` remain because the named volume is preserved. Docker does not overwrite volume data with initial image files by default.

### Q3. Changing the Image While Keeping the Volume

Image v2 contains `welcome.txt = new` and `new-feature.txt`, while `site_data` still holds data from v1. Do those two v2 files appear automatically in the container?

**Answer:** You cannot assume so. A non-empty volume masks the image path and is not automatically synced with new image files. To update data, you need a migration or conditional copy strategy.

### Q4. Replacing with an Empty Host Bind Mount

You replace `site_data:/usr/share/app` with `./empty-dir:/usr/share/app`, where the host directory is empty. Is `welcome.txt` from the image automatically copied into the host directory?

**Answer:** No. A bind mount exposes the host directory's contents at the target path, masking image files. Docker does not perform initial population into bind mounts like it does by default for empty Docker volumes.

### Q5. True Effect of `nocopy`

A new empty named volume is mounted at `/usr/share/app` with `volume.nocopy: true`. The image has `welcome.txt`. After the container starts, does that file exist in the volume solely due to Docker?

**Answer:** No. `nocopy` disables Docker's initial copy behavior. If the file appears, check whether the application or another script created it.

### Q6. An Old Volume That Was Emptied

A volume created yesterday is now completely empty. You mount it to an image path containing files, without `nocopy`. Is "since it's an old volume, it definitely won't copy" accurate?

**Answer:** No. The relevant condition is **whether the volume source is empty at mount time**. An empty volume can still be populated on new container creation even if the volume itself was not freshly created.

### Q7. Is PostgreSQL Initialization the Same as Copy-Up?

A DB image mounts `db_data:/var/lib/postgresql/data`; when the data dir is empty, the entrypoint script runs `initdb`. Can you conclude Docker Engine copied an entire sample database from the image into the volume?

**Answer:** No. `initdb` is **entrypoint/application** behavior, not Docker's copy-up mechanism. Inspect initial image contents, volume contents, and entrypoint logic to determine where files originated.

### Q8. Secrets Captured in a Volume

Image v1 accidentally contained `/opt/app/seed/token.txt`, and an empty volume was populated from it. Image v2 removes the token from the Dockerfile. The new container still reads the token. What should you do?

**Answer:** Inspect affected volumes and artifacts, **revoke/rotate the token**, purge sensitive data securely, check image caches/logs/backups, and avoid baking secrets into images in the first place. Changing the image does not remove files already copied into a volume.

## 15. Checklist Before Mounting a Volume onto a Populated Path

- [ ] I have identified the exact **mount type**: named volume, anonymous volume, or bind mount.
- [ ] I know which files/directories exist at the **image target path** prior to mounting.
- [ ] I checked whether the volume is **empty or already populated**, rather than guessing from its name.
- [ ] I understand an empty named volume can **be populated from the target filesystem** by default.
- [ ] I know `nocopy: true` **disables copy-up**, and does not wipe pre-existing data.
- [ ] I understand bind mounts **do not copy image files to the host** and can mask configs/binaries.
- [ ] I do not assume a new image refreshes contents inside a volume that already has data.
- [ ] I distinguish Docker copy-up from entrypoint/application database initialization or seeding.
- [ ] I know the actual volume name, project name, source, destination, and effective `-f` files.
- [ ] I verified file permissions, UID/GID, and mount path compatibility with the app user.
- [ ] I do not place secrets inside images or directories that could be copied into persistent volumes.
- [ ] I have a migration/backup/restore plan before upgrading an image that uses existing volume data.
- [ ] I only run `down --volumes` after confirming **the target is disposable test data**.

**Key Takeaway:** When Docker mounts an **empty named volume** to a path that already has data in the container, initial contents are normally **copied into the volume**, unless `nocopy` is enabled. When the volume **already contains data**, or when using a **bind mount**, the mount source **masks** image contents at that path and does not auto-sync when the image changes. Evaluating **mount source + emptiness + target path + container creation timing** accurately is the key to keeping persistent data, default configs, and Docker Compose upgrades safe.
