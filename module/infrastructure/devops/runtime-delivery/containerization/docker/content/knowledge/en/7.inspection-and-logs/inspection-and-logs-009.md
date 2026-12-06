# Viewing Writable Layer Changes with `docker diff`

Once a container has been running for a few hours, the application may create log files, caches, modify configuration files, or delete files that originally came with the image. Those changes usually live in the **container writable layer**, separate from the read-only layers of the image. The **`docker diff`** command lets you quickly identify which **paths** have been added, changed, or deleted relative to the image filesystem state at container creation time.

This lesson belongs to the **Inspection and Logs** chapter of the Docker module. You will learn what `A`, `C`, and `D` mean in `docker diff` output, complete a repeatable lab, distinguish writable-layer changes from data in volumes/bind mounts/tmpfs, and combine `docker ps`, `docker inspect`, and `docker logs` to pinpoint operational drift. Examples use Docker Engine running **Linux containers**.

## 1. Where Does Docker Write Data While a Container Runs?

A Docker image typically consists of read-only layers. When creating a container, Docker adds a dedicated **writable layer** on top to store filesystem changes not directed to another mount. Processes inside the container see one unified directory tree, while the underlying storage driver separates the layers.

```mermaid
flowchart TB
    I["Image: read-only layers"] --> V["Filesystem seen by container processes"]
    W["Container's own writable layer"] --> V
    V --> P["Application: reads, creates, modifies, deletes files"]
    M["Volume / bind mount / tmpfs"] --> V
    D["docker diff"] -.->|Lists writable layer changes| W
```

For example, suppose an image ships `/app/config.yml` containing `mode: basic`. After the container starts, a process edits that file to `mode: advanced`. With a **copy-on-write** storage driver, the modified file is copied into the container's writable layer while the image layers stay unchanged. Another container started from the same image does not inherit changes from the first container.

If the application creates `/app/cache.json` and `/app` has no separate mount, the new file lives in the writable layer. Conversely, if `/data` is a Docker volume, writes to `/data` go **onto the volume**, not into the container's writable layer.

| Write Location | Data Belongs To | When Container Is Removed | Does `docker diff` List Changed Contents? |
| --- | --- | --- | --- |
| `/app/cache.json`, no mount | Container's own writable layer | Deleted with the container | **Yes**, if the path modifies the writable layer |
| `/data/result.db` on a named volume | Docker-managed volume | Usually persists until the volume is removed | **No**; changes solely on volumes are not shown |
| `/workspace/main.go` on a bind mount | Host filesystem | Depends on host files, independent of container removal | **No**; changes solely on bind mounts are not shown |
| `/tmp/session.tmp` on tmpfs | Mounted temporary storage | Gone once tmpfs is unmounted | **No**; changes solely on tmpfs are not shown |

This is the most important boundary when using `docker diff`: **the command reflects filesystem changes managed by the container's writable layer**, not a complete audit log of every write across all storage mounts accessible to the process.

## 2. Syntax and Meaning of `A`, `C`, `D`

Syntax:

```bash
docker diff CONTAINER

# Equivalent full subcommand form:
docker container diff CONTAINER
```

`CONTAINER` can be a **name**, **full ID**, or **unique ID prefix**. The Docker CLI queries the Docker daemon of the active context, so it only inspects containers belonging to that daemon.

Output lines have the format:

```text
A /path/to/new-file
C /path/to/changed-file
D /path/to/removed-file
```

| Code | Meaning | Description in `docker diff` | Example |
| --- | --- | --- | --- |
| **`A`** | Added | File or directory added to the container filesystem | `A /app/generated.json` |
| **`C`** | Changed | File or directory modified relative to the initial recorded state | `C /app/config.yml` |
| **`D`** | Deleted | File or directory present in the image that was deleted from the container's view | `D /app/old.cfg` |

**`C` does not guarantee that text content actually changed.** Metadata updates such as permissions or file ownership can cause the filesystem driver to record a change. Likewise, `docker diff` does not display old vs. new line diffs like `git diff`.

Real output often includes parent directories, such as:

```text
C /app
A /app/output.txt
```

`C /app` does not mean `/app` changed as a regular file (it is a directory): it typically reflects updated directory entries or metadata. When reading output, focus on **specific leaf paths and context**.

### Does `docker diff` Work on Running or Stopped Containers?

It works on any container still existing in the daemon, including **exited containers**:

```bash
docker ps -a
docker diff my-container
```

This is a major advantage when diagnosing containers that crashed or exited abnormally. However, once a container is **removed** (e.g., started with `--rm` and exited), Docker no longer has an object for `docker diff` to inspect, and its writable layer is normally deleted as well.

## 3. Lab 1 — Creating All Three Change Types: Add, Change, Delete

This lab builds an image with three initial files, then uses a container to modify those exact paths. The names `diff-lab` and `diff-lab:1.0` are for practice only; avoid them if another application already uses them in your Docker daemon.

### Step 1. Create the Dockerfile

In a new lab directory, create `Dockerfile`:

```dockerfile
FROM alpine:3.23

RUN mkdir -p /lesson \
    && printf 'before\n' > /lesson/modify.txt \
    && printf 'remove-me\n' > /lesson/delete.txt \
    && printf 'keep-me\n' > /lesson/keep.txt

CMD ["sleep", "3600"]
```

The image initially contains:

```text
/lesson/
├── modify.txt    # initial content: before
├── delete.txt    # initial content: remove-me
└── keep.txt      # initial content: keep-me
```

Build the image:

```bash
docker build -t diff-lab:1.0 .
```

### Step 2. Start a Container and Observe Initial State

```bash
docker run -d \
  --name diff-lab \
  --label exercise=docker-diff \
  diff-lab:1.0

docker ps --filter 'name=diff-lab'
docker diff diff-lab
```

Right after creation, `docker diff diff-lab` should show few or no lines under `/lesson`. Certain runtime components may touch other paths, so do not require **completely empty output** to consider the lab valid.

### Step 3. Add, Modify, and Delete

```bash
docker exec diff-lab sh -c \
  'printf "after\n" > /lesson/modify.txt; \
   printf "new\n" > /lesson/new.txt; \
   rm /lesson/delete.txt'
```

Three operations:

1. Overwrite `/lesson/modify.txt`, which came from the image.
2. Create a new file `/lesson/new.txt`.
3. Delete `/lesson/delete.txt`, which came from the image.

### Step 4. Read the List of Changes

```bash
docker diff diff-lab
```

Expected key lines:

```text
C /lesson
C /lesson/modify.txt
A /lesson/new.txt
D /lesson/delete.txt
```

Line ordering and extra entries may vary across runtimes, OSes, and storage drivers. Verify that the **three target files** show `C`, `A`, and `D` respectively; do not rely on exact line order in tests.

To narrow display output in a Linux shell, filter by path:

```bash
docker diff diff-lab | grep '/lesson'
```

In PowerShell, an equivalent filter is:

```powershell
docker diff diff-lab | Select-String '/lesson'
```

This is **post-command text filtering**, because `docker diff` is not a regex query engine and does not support `--format` like `docker ps`.

### Step 5. Compare File Contents

`docker diff` shows only **paths and change types**. To inspect file contents, use additional tools.

```bash
# Current content inside the container:
docker exec diff-lab cat /lesson/modify.txt

# Original content in the image (using a fresh container):
docker run --rm diff-lab:1.0 cat /lesson/modify.txt
```

The first command prints `after`; the second prints `before`. Distinguish the two objects: a fresh container from the image starts with the original filesystem, while `diff-lab` has its own writable layer. Nothing in this lab modified the `diff-lab:1.0` image.

Check the untouched file:

```bash
docker exec diff-lab cat /lesson/keep.txt
```

`keep.txt` remains intact inside the container and normally **does not appear** in the diff output. This confirms `docker diff` lists only modified paths rather than the entire filesystem.

### Step 6. Stop the Container Without Removing It for Investigation

```bash
docker stop diff-lab
docker ps -a --filter 'name=^/diff-lab$'
docker diff diff-lab
```

After `docker stop`, the container is `exited` yet **not deleted**, so `docker diff` still works. Only after completing the remaining labs should you run `docker rm diff-lab` to clean up.

## 4. Reading Output Accurately: `docker diff` Is Not an Operation History

`docker diff` returns a **snapshot of differing paths**, not a chronological event log.

| Action Inside Container | What Appears in Output | What Cannot Be Inferred |
| --- | --- | --- |
| New file created and still present | `A /path/file` | Creation time, creator, or file contents |
| Image file modified | `C /path/file` | Which lines changed or why |
| Image file deleted | `D /path/file` | Who deleted it or which command ran |
| File created then deleted immediately | Diff entry **may disappear** | Cannot prove the file never existed |
| Image file renamed | May appear as delete/add or metadata changes | No dedicated `R` code confirming a rename |
| Permissions or ownership changed | May appear as `C`, even with identical content | Cannot conclude content changed |
| File overwritten then restored to original bytes | Depending on storage driver, `C` may still appear | Cannot prove final bytes still differ from `C` alone |
| Writes to a named volume | Files changed solely on the volume are omitted | Does not mean the volume received no writes |

`docker diff` records no timestamps per change, no responsible process identity, no history, and no edit counts. If an app edits a file ten times, you see only the current net difference.

### Modifying Image Files Does Not Alter the Base Image

Deleting `/lesson/delete.txt` inside a container can use a filesystem **whiteout** entry to hide the file from lower layers. The container no longer sees the file, yet the image and new containers started from it **still have the original file**.

```bash
# File is deleted in diff-lab: the command below requires the container to be running.
# If stopped in Lab 1, start it first:
docker start diff-lab
docker exec diff-lab sh -c 'test ! -e /lesson/delete.txt && echo "absent in container"'

# File still exists in the original image:
docker run --rm diff-lab:1.0 cat /lesson/delete.txt
```

Do not try to use `docker diff` to "roll back files"—it performs no rollback. To return to a clean state, normally **start a new container from the clean image** and reattach persistent storage properly.

### Parent Directory Changes

When `/lesson/new.txt` is created, Docker may also report `C /lesson`. A directory showing modified entries or metadata does not mean every child file changed. When reporting findings, prioritize the type and path of **leaf entries** verified by inspection.

## 5. Lab 2 — Why Don't Changes on Volumes and `tmpfs` Appear?

Volumes, bind mounts, and tmpfs are presented **inside** the container's directory tree, yet their storage lives independently of the writable layer. Consequently, `docker exec cat` can read a file that `docker diff` never lists.

### Step 1. Create a Named Volume and a Container with Two Mounts

```bash
docker volume create diff-lab-data

docker run -d \
  --name diff-mounted \
  --mount type=volume,src=diff-lab-data,dst=/data \
  --tmpfs /scratch:rw,size=8m \
  diff-lab:1.0
```

Here:

- `/data` mounts named volume `diff-lab-data` to persist data across container removal.
- `/scratch` is a temporary tmpfs mount for in-memory scratch data during the container lifecycle.
- `/lesson` remains part of the container's root filesystem because no mount covers it.

### Step 2. Write the Same Kind of File to All Three Locations

```bash
docker exec diff-mounted sh -c \
  'printf "volume\n" > /data/mounted.txt; \
   printf "tmpfs\n" > /scratch/temp.txt; \
   printf "layer\n" > /lesson/from-container.txt'

docker exec diff-mounted sh -c \
  'cat /data/mounted.txt /scratch/temp.txt /lesson/from-container.txt'
```

All three files are readable inside the container. Yet when you run:

```bash
docker diff diff-mounted
```

you will see the change for `/lesson/from-container.txt`, such as `A /lesson/from-container.txt`, while **no `A /data/mounted.txt` or `A /scratch/temp.txt` entries appear from writing into the mounts**. Certain directory stubs created by Docker/runtime at mountpoints may appear depending on backend; distinguish **data paths inside mounts** from writable-layer changes.

### Step 3. Cross-Check Mount Configuration

```bash
docker inspect --format '{{json .Mounts}}' diff-mounted
docker inspect --format '{{json .HostConfig.Tmpfs}}' diff-mounted
docker volume inspect diff-lab-data
```

In `.Mounts`, check `Type`, `Source`, `Destination`, and `RW`. Tmpfs mounts can also appear in `HostConfig.Tmpfs`. Never conclude no data was written simply because `docker diff` is empty; check **where the application actually writes**.

### Step 4. Remove the Container and Verify Volume Persistence

```bash
docker rm -f diff-mounted

# Start another container mounting the same volume:
docker run --rm \
  --mount type=volume,src=diff-lab-data,dst=/data,readonly \
  alpine:3.23 cat /data/mounted.txt
```

The last command still prints `volume` even though `diff-mounted` was removed. `/scratch/temp.txt` is gone because tmpfs unmounted, and `/lesson/from-container.txt` vanished with the old container's writable layer. **Volumes have an independent lifecycle**, requiring their own backup, permission, and cleanup policies.

### Bind Mounts Are Also Outside `docker diff` Scope

Suppose the host directory `/home/me/config` is mounted to `/config` inside a container:

```bash
# Linux host example; run only if the source path actually exists.
docker run --rm \
  --mount type=bind,src=/home/me/config,dst=/config \
  alpine:3.23 sh -c 'ls -la /config'
```

Files modified through `/config` go straight to the host filesystem, not the writable layer. If mounted **read-write**, the container can modify host files, and `docker diff` will not audit those changes. If only read access is needed, mark bind mounts `readonly` or `ro`.

## 6. Lab 3 — Combining `--read-only` with Authorized Writable Mounts

One way to minimize unexpected container modifications is enabling a **read-only root filesystem**. Creating or modifying files on the standard root filesystem fails, while explicitly mounted writable paths continue accepting data.

Keeping the `diff-lab-data` volume from Lab 2, run:

```bash
docker run -d \
  --name diff-readonly \
  --read-only \
  --mount type=volume,src=diff-lab-data,dst=/data \
  --tmpfs /tmp:rw,size=8m \
  diff-lab:1.0
```

Attempt to write inside `/lesson` on the root filesystem:

```bash
docker exec diff-readonly sh -c 'echo blocked > /lesson/blocked.txt'
```

This command is **expected to fail** with an error like `Read-only file system`. Meanwhile, the two mounts in the same container remain writable:

```bash
docker exec diff-readonly sh -c \
  'echo temporary > /tmp/runtime.txt; echo durable > /data/runtime.txt'

docker diff diff-readonly
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' diff-readonly
```

`HostConfig.ReadonlyRootfs` is expected to be `true`. The files written to `/tmp` and `/data` will **not appear as `A` entries in the writable layer**. `docker diff` may still show minor runtime setup entries depending on container initialization; do not treat an absolute empty diff as the sole security check.

This example demonstrates:

1. `--read-only` and `docker diff` both apply to the **root filesystem / writable layer**.
2. Mounts govern their own write permissions; `--read-only` does not automatically make volumes `ro`.
3. If an application needs temporary scratch space and durable data, attach **tmpfs for scratch** and **volumes for durable state** instead of writing arbitrarily to root.

Once finished verifying, clean up all three lab objects:

```bash
docker rm -f diff-readonly
docker rm -f diff-lab
docker volume rm diff-lab-data
```

**Run cleanup only if you created these exact objects and no longer need the lab data.** `docker volume rm` deletes volume contents; finishing this lab never requires host-wide cleanup like `docker system prune --volumes`.

## 7. Distinguishing `docker diff` from Other Inspection Commands

During incident investigation, each command answers a different question. Never force `docker diff` to act as a log viewer, resource monitor, or file content reader.

| Question | Suitable Command | Limit to Remember |
| --- | --- | --- |
| Which containers exist and what are their statuses? | `docker ps -a` | Does not list changed filesystem paths |
| Which paths were added, changed, or deleted since container creation? | `docker diff CONTAINER` | Does not show content, timestamps, or responsible process |
| What are the container's image, CWD, mounts, env, and config? | `docker inspect CONTAINER` | Metadata does not replace reading actual file contents |
| What did the app write to stdout/stderr? | `docker logs CONTAINER` | Depends on logging driver/config; omits private log files |
| How much CPU/RAM/I/O is used? | `docker stats CONTAINER` | Does not show which files changed |
| What does a file currently contain? | `docker exec ... cat FILE` or `docker cp` | Needs read permissions and tools; `exec` requires a running container |
| Which layers/instructions built the image? | `docker image history IMAGE` | Describes image build history, not container runtime edits |
| Roughly how large is the writable layer? | `docker ps -s` | Size does not replace the list of modified paths |

Example quick inspection sequence:

```bash
docker ps -a --filter 'name=my-service'
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  my-service
docker inspect --format '{{json .Mounts}}' my-service
docker diff my-service
docker logs --tail 100 my-service
```

Following this order confirms the **right object**, clarifies mounts and config, and then puts filesystem changes and logs in proper context.

### `docker diff` vs. `git diff`

`git diff` compares file contents and metadata within a Git repository. `docker diff` lists only **change types and paths** inside **one container's** filesystem—with no added/removed line patches, commits, branches, authors, or change history.

To compare actual file contents, extract the file from the container and compare it against a trusted reference (original image, build artifact, or snapshot/backup) using a dedicated diff tool. Never assume a `C` entry automatically means manual tampering.

### `docker diff` vs. `docker commit`

`docker commit` creates a **new image from a container's changes** at that moment. That is not what `docker diff` does, nor does committing replace reproducible releases via Dockerfile/BuildKit. Committing a container risks baking sensitive data from the writable layer into an image, while mounted volume data is excluded by normal commits.

In standard build and release workflows, update the **Dockerfile, application config, or pipeline**, build a fresh image, and redeploy. Reserve `commit` only for deliberate debugging, forensic capture, or controlled workflows.

## 8. Combining with Docker Compose

Compose manages multiple services/containers, yet `docker diff` still operates on **one individual container**, not an entire Compose project in a single aggregated command.

Example `compose.yaml` in the Lab 1 Dockerfile directory:

```yaml
services:
  worker:
    build: .
    image: diff-lab:1.0
    volumes:
      - worker-data:/data

volumes:
  worker-data:
```

Run:

```bash
docker compose up -d --build
docker compose ps
docker compose ps -q worker
```

`docker compose ps -q worker` outputs container IDs for the `worker` service. If scaled to multiple replicas, it returns **multiple IDs**. Pick **one actual ID** to pass to `docker diff`.

Example creating two changes inside the service container:

```bash
docker compose exec -T worker sh -c \
  'echo compose-layer > /lesson/compose.txt; \
   echo compose-volume > /data/compose.txt'

# Replace CONTAINER_ID with an ID from docker compose ps -q worker:
docker diff CONTAINER_ID
```

The output will show the added file in `/lesson`, without listing the new file written solely to the `/data` volume. Inspect mounts with:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Operational notes:

- `docker compose up --force-recreate` creates a **new container with a fresh writable layer**. `docker diff` for the old container is gone once the old container is deleted.
- `docker compose run --rm worker ...` deletes the container upon exit; if you need to inspect with `docker diff`, avoid auto-removing the object before gathering evidence.
- Data in `worker-data` has an independent lifecycle. Regular `docker compose down` keeps named volumes; `docker compose down -v` deletes those volumes and their data.

When finishing this **isolated Compose lab** and confirming no data needs to be kept, run:

```bash
docker compose down -v
```

In real environments, never run `down -v` just to delete containers; manage persistent data with explicit backup and volume cleanup procedures.

## 9. Workflow for Investigating Unexpected Container Changes

Suppose a running API container suddenly reads a config different from the released artifact, and ops suspects a file was modified inside the container. An evidence-based workflow:

### Step 1. Confirm the Right Docker Daemon and Container

```bash
docker context show
docker ps -a --filter 'name=api'
docker inspect --format '{{.Name}} {{.Id}} {{.Image}} {{.State.Status}}' CONTAINER
```

Never assume containers sharing a name across hosts or deployments are the same instance. When a container is deleted and recreated, **its ID and writable layer change**.

### Step 2. Identify the Base Image and Mount Locations

```bash
docker inspect --format '{{.Image}}' CONTAINER
docker inspect --format '{{json .Mounts}}' CONTAINER
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' CONTAINER
```

If the suspect path sits on a mount, inspect the **volume, bind mount, or external storage**. `docker diff` will not show changes inside mounts.

### Step 3. Retrieve the Diff List

```bash
docker diff CONTAINER
```

Group paths by purpose:

| Path Category | Example | Initial Interpretation |
| --- | --- | --- |
| Configuration | `C /etc/myapp/config.yml` | Config changed in writable layer; compare contents against expected config |
| Runtime files | `A /run/myapp.pid` | Likely a startup PID file; not necessarily abnormal |
| Cache | `A /var/cache/app/index` | Legitimate app cache; assess lifecycle and disk footprint |
| Data files | `A /var/lib/app/data.db` | Check whether the app is writing durable data to the writable layer by mistake |
| System files | `C /usr/bin/tool` | Possible runtime binary modification; verify against build artifact and update logs |
| Deleted files | `D /app/default.cfg` | Could be valid cleanup or accidental config removal |

**Do not label an incident a "compromise" solely because `C` or `A` appears.** Many applications legitimately write runtime files. Evaluate against deployment baselines, file contents, release history, logs, events, and application behavior.

### Step 4. Compare Contents or Metadata to Find Root Cause

For a running container:

```bash
docker exec CONTAINER sh -c 'ls -l /app/config.yml; cat /app/config.yml'
```

If the container has stopped, `docker exec` will not run. Use `docker cp` to **copy the existing file** out to the host for inspection:

```bash
# Retrieve a file from a stopped or running container if it exists:
docker cp CONTAINER:/app/config.yml ./config-from-container.yml
```

Adjust names and paths to your real scenario. `docker cp` requires Docker daemon access and a writable local destination. Config files may hold secrets, so safeguard extracted files per data-protection rules. If a file was deleted (`D`), you cannot directly `docker cp` its deleted contents using `docker diff` alone.

### Step 5. Assess Impact and Fix the Release Source

```bash
docker logs --tail 200 CONTAINER
docker ps -s --filter 'name=api'
```

If the app continuously writes large databases, caches, or logs into the writable layer, fix the write paths, attach proper volumes, or route logs to stdout/stderr. If the program modifies its own code/config at runtime, identify why and move intentional changes into the Dockerfile or deployment configuration for reproducibility.

Never turn `docker diff` into an automated "sync container edits back to image" step. For critical systems, changes must flow through version control, review, build, and controlled deployment.

## 10. Common Errors and Misconceptions

| Symptom | Likely Explanation | Verification Step |
| --- | --- | --- |
| `docker diff` reports container not found | Wrong daemon/context, wrong name/ID, or object was deleted | `docker context show`; `docker ps -a` |
| `docker diff` is empty yet app wrote data | Data went to a volume, bind mount, or tmpfs | `docker inspect --format '{{json .Mounts}}' CONTAINER` and check write path |
| `C /etc` and multiple items appear right after start | Startup processes/runtime initialized or updated files | Compare against image baseline and app startup behavior |
| `C` appears yet file content looks identical | Metadata changed or storage driver performed copy-up | Check file metadata and storage driver; do not equate `C` with content diff |
| `A /app/log.txt` appears while `docker logs` is empty | App logs to a file instead of stdout/stderr | Inspect logging config and file contents |
| `D /app/file` appears yet another image/container still has it | Deleting inside a container never deletes the image's read-only layer | Run a fresh container from the image and verify |
| `docker diff` still works after stopping container | Container still exists in `exited` state | `docker ps -a`; lost only when container is removed |
| Cannot inspect diff after running with `--rm` | Container automatically deleted upon exit | Re-run without `--rm` when preserving evidence |
| File previously marked `A` disappeared after redeploy | New container received a fresh writable layer | Check deployment ID, volumes, and persistence policy |
| `docker diff` shows many entries yet `docker ps -s` is tiny (or vice versa) | Entry count does not reflect byte size; disk usage depends on file sizes/driver | Inspect file sizes, mounts, and actual disk usage |
| Data lost after `docker rm` | Files lived only in the writable layer, not a persistent volume/storage | Review Dockerfile/mounts/backups; fix storage architecture |

### Why Doesn't `docker diff` Show Changed Line Contents?

The command outputs a **list of path entries and status codes**, not a file patch. For instance, `C /etc/app.conf` does not show `port=8080` changing to `port=9090`. Extract or read the current file, compare it against the original image or artifact, and use a file-comparison tool.

### Why Shouldn't `docker diff` Output Be Treated as an Audit Log?

An actor with file access can create and delete a file before you inspect, or write into a volume outside the writable layer. `docker diff` stores **no user identity**, **no timestamp**, **no command**, and **no intent**. Time-ordered audit evidence requires application logs, orchestrator/access logs, host auditing, and proper security monitoring.

## 11. Operational and Security Best Practices

### 11.1. Treat the Writable Layer as Ephemeral

The writable layer is handy for runtime scratch files, yet it is **not durable storage**. Critical data such as databases, user uploads, and backed-up files belong on proper storage; when a container is deleted, its writable layer normally disappears with it.

### 11.2. Restrict System File Modifications

When an application only needs to read code and configuration, enable `--read-only` and grant controlled writable mounts via tmpfs/volumes. Combine this with non-root users, dropped capabilities, tight volume permissions, and avoiding `--privileged`. **No `docker diff` check replaces preventing unauthorized writes upfront.**

### 11.3. Keep Images Reproducible

Editing code/configs in a container and calling `docker commit` may work for quick experiments, yet it breaks reproducibility and risks baking secrets into images. With Dockerfile/BuildKit, rebuild artifacts from source/lockfiles and track dependencies, image digests, and SBOMs for supply-chain assurance.

### 11.4. Capture Evidence Before Deleting a Failed Container

During an incident, if policy allows, collect the container ID, image ID, mount config, `docker diff`, logs, exit code, and relevant files **before removing or recreating the container**. Restarting the same container can introduce further diffs; recreating it discards the old layer.

### 11.5. Understand Observation Scope Limits

Running `docker diff` on a live container happens while the application may still be writing files. The output reflects what the daemon sees at query time—**not a frozen forensic snapshot**. When strict evidence integrity is required, use platform-supported snapshot/backup and auditing mechanisms.

## 12. Self-Check Questions

**Question 1.** What is `docker diff` used for? What do `A`, `C`, and `D` mean?

**Question 2.** An image ships `/app/settings.yml`. Inside the container, the application edits the file. Which code will `docker diff` likely show? Does it show which YAML lines changed?

**Question 3.** A container creates and deletes `/tmp/test.txt` within seconds. Afterward, `docker diff` has no line for that file. Can you conclude the file never existed?

**Question 4.** An application writes `/data/orders.db` onto a named volume. Why might `docker diff` show no database lines even though writes happen constantly?

**Question 5.** After `docker stop`, can you still run `docker diff`? What happens if the container was started with `--rm`?

**Question 6.** A container shows `C /etc/myapp.conf`. Can `docker diff` alone tell you who modified it and when? Name two additional evidence sources to combine.

**Question 7.** Why don't `docker ps -s` and `docker diff` replace each other? How should you pair them when investigating a growing writable layer?

**Question 8.** You want a read-only root filesystem while allowing the application to write temporary files and a database. Propose the mounts and explain what `docker diff` will show.

**Question 9.** In Compose, service `worker` runs three replicas. Why must you fetch each container's ID before running `docker diff`?

**Question 10.** If a legitimate configuration change is discovered in `/app/config.yml` in production, what is the more durable way to roll it out?

### Suggested Answers

1. Lists paths **Added (`A`)**, **Changed (`C`)**, and **Deleted (`D`)** in the container filesystem relative to the image.
2. Typically `C /app/settings.yml`; no old/new line diffs are shown. Inspect/compare contents with other tools.
3. **No.** `docker diff` reports current net differences, not a historical log of past operations.
4. Volume data resides outside the container's writable layer; inspect the volume or underlying storage instead.
5. **Yes**, while the container object still exists. With `--rm`, the container auto-deletes on stop, leaving nothing to diff.
6. No. Combine application logs, host audit logs, deployment logs/system events, and artifact comparisons.
7. `docker ps -s` estimates writable layer byte size; `docker diff` identifies **changed paths and change types**. Together they pinpoint which files consume space.
8. Enable `--read-only`; mount tmpfs for scratch files and a volume or appropriate storage for the database. `docker diff` omits changes made solely on those mounts.
9. Each replica has **its own ID and writable layer**, which can diverge even from the same image. `docker diff` inspects one container per call.
10. Commit the change to version-controlled source/config, review, build/deploy a new artifact, or supply runtime configs via proper mounts/secret management.

## Official References

- [Docker Docs — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): syntax and the three change codes `A`, `D`, `C`.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): relationship between writable layers and mount types.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): image layers, writable layers, and copy-on-write behavior.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycle and data outside container layers.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mounts and impact on host files.
- [Docker Docs — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): ephemeral in-memory storage for Linux containers.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): reading container configuration and mounts.
- [Docker Docs — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): creating an image from container changes and data scope.

**Key takeaway:** `docker diff` is a quick check of **modified paths in a container's writable layer**; it does not show changed file contents, operation history, or modifications inside volumes, bind mounts, or tmpfs. Always read its output alongside mount configurations, the base image, logs, and the application's storage design to tell expected runtime files from unwanted drift.
