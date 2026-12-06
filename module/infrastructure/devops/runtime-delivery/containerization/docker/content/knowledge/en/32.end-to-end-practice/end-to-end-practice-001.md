# Observing Images, Containers, Processes, and Writable Layers on a Small Example

When first learning Docker, learners easily treat **image**, **container**, and **process** as the same thing: "building an image means the application is already running," "a stopped container means the data inside is lost," or "editing a file in a container means editing the image." All three statements are wrong in different ways. A Docker image is a set of filesystem layers and metadata serving as an **initialization template**; a container is a **separate runtime object** with its own configuration, state, and **writable layer**; a process exists only when the container is started and has not stopped.

This lesson belongs to the **End-to-End Practice** chapter of the Docker module (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`). Using a small shell application running on Alpine, we will manually walk through the sequence **Dockerfile → build image → create container → start process → inspect/logs/exec/top/stats → modify filesystem → inspect docker diff → stop/start → remove/recreate**, and then compare it against a **named volume**. The goal is not to memorize many commands, but to accurately predict **which object changes, how long the change persists, and which command provides the evidence**.

> **Safety and scope:** Only practice on a Docker Engine/VM or learning machine that you **are authorized to use**. The example opens no network ports and requires no tokens, databases, or personal data. The names `e2e-layer-demo` and `e2e-layer-demo-data` are reserved for the lab: **do not create/remove them if objects with those names owned by someone else already exist**. Do not run `docker system prune`, `docker container prune`, `docker volume prune`, edit `/var/lib/docker` directly, or use `--privileged` for experimentation.

## 1. Learning Outcomes: Four Objects, Four Types of Observation

After this lesson, you should be able to:

1. Explain that an image consists of read-only layers and default configuration; a container has **its own writable layer** on top.
2. Identify the **image ID**, **container ID**, container name, CMD/USER/WORKDIR configuration, and **image layers** using the CLI.
3. Distinguish container states `created`, `running`, and `exited` from a running process.
4. Read `docker top`, `docker exec ps`, `docker inspect .State.Pid`, `docker logs`, and `docker stats` in the proper context.
5. Create all **three types of differences** in the writable layer: `A` (added), `C` (changed), `D` (deleted), and verify them with `docker diff`.
6. Prove that `docker stop` → `docker start` still uses the old writable layer, whereas `docker rm` → creating a new container **does not carry over the deleted writable layer**.
7. Distinguish data in the writable layer from data written to a **named volume**, and know what data should not be placed in the writable layer.
8. Explain why `docker ps --size`, `docker inspect --size`, and `docker system df -v` do not equal the sum of logs/volumes/cache sizes.
9. Collect evidence before cleaning up containers or debugging images, without losing logs/data and without modifying the Docker daemon outside the lab scope.

| Object | When does it exist? | What to observe | Typical commands |
| --- | --- | --- | --- |
| **Image** | After `build` or `pull`; does not require a running container | Image ID, layers, history, metadata | `docker image ls/inspect/history` |
| **Container** | After `create` or `run`, even when stopped | Container ID, status, referenced image ID, mounts | `docker ps -a`, `docker inspect` |
| **Process** | When the container is in the `running` state and has an executing process | PID namespace, PID 1, child processes, signals/exit | `docker top`, `docker exec ps` |
| **Writable layer** | Bound to a **specific container** from creation until removal | Files created/modified/deleted, disk size, persistence across restart | `docker diff`, `docker inspect --size` |
| **Volume** | A separate storage resource whose lifecycle is independent of the container | Mount source/target, data persistence/permissions | `docker volume ls/inspect`, `docker inspect .Mounts` |

## 2. Mental Model Before Typing Commands

```mermaid
flowchart TD
    SRC["Dockerfile + seed.txt + worker.sh"] --> BUILD["docker build"]
    BUILD --> IMG["Image: e2e-layer-demo:lab<br/>read-only layers + metadata"]
    IMG --> CREATE1["Container A: e2e-layer-demo<br/>created, no running PID yet"]
    IMG --> CREATE2["Container B: created later<br/>DIFFERENT writable layer"]
    CREATE1 --> START["docker start<br/>PID 1 process running"]
    START --> RW1["Writable layer A<br/>counter.txt, note.txt,<br/>policy.txt modified, seed.txt deleted"]
    CREATE2 --> RW2["Independent writable layer B<br/>does not have A's note"]
    START --> LOGS["stdout/stderr → logging driver<br/>docker logs"]
    START --> TOP["process list, cgroups<br/>docker top/stats"]
    RW1 --> STOP["docker stop/start<br/>writable layer A still remains"]
    STOP --> RM["docker rm container A<br/>removes writable layer A"]
    IMG --> VOL["Named volume: separate lifecycle<br/>does not belong to writable layer"]
```

A helpful analogy is to think of an image as a **read-only document template**, and each container as a **separate draft copy**. The process is "the person currently working on the draft," while a volume is a "separate data repository" that can be used across multiple container creations. This analogy does not describe every filesystem driver detail, but it helps keep lifecycle boundaries clear.

### 2.1. Distinguishing build, create, start, and run

| Command | Creates an image? | Creates a container? | Runs a process immediately? |
| --- | --- | --- | --- |
| `docker build -t TAG .` | **Yes** (or reuses cache/artifacts per the build graph) | Does not create a user-managed **runtime container** like `docker run` | Does not run the runtime application; build steps may run builder processes |
| `docker pull IMAGE` | Downloads image metadata/layers from a registry | No | No |
| `docker create IMAGE` | No | **Yes** (`created` state) | **Not yet** |
| `docker start NAME` | No | Uses an existing container | **Yes** |
| `docker run IMAGE` | Does not build; may **pull** the image if absent | **Yes** | **Yes** (`create` + `start` operationally) |
| `docker exec NAME CMD` | No | Does not create a new container | Runs an **additional process inside a running container** |
| `docker stop NAME` | No | Does not remove the container | Requests the main process to stop |
| `docker rm NAME` | No | **Removes the container object** | The container usually must be stopped first, unless forced |

In particular, `docker run` **creates a new container every time it is called**. It does not "find an old container from the same image and start it." The command to restart the exact same stopped object is `docker start`.

## 3. Preflight: Verify the Right Docker Engine and Lab Boundaries

The lab uses Linux containers and a terminal supporting shell/Bash (Linux, macOS, WSL, or equivalent terminal). Docker CLI commands run on a machine with access to a Docker Engine **for learning**. Docker Desktop runs the Docker Engine inside a VM, so the daemon host's process PID **is not necessarily the PID on the Windows/macOS host**.

### 3.1. Read-only checks

```bash
docker context show
docker version
docker info --format 'OS={{.OSType}} Architecture={{.Architecture}} Storage={{.Driver}}'
docker image ls
docker container ls -a
```

If the Docker context points to a remote/production Engine, **do not create lab resources**. If `docker info` returns a permission/daemon not reachable error, resolve connection permissions through an approved procedure; do not run `sudo chmod 666 /var/run/docker.sock` as a "quick fix." Permission to control the Docker daemon is generally equivalent to high privileges on the host.

### 3.2. Checking name collisions and option meanings

Before creating resources:

```bash
# Read-only; may return "No such object" if the names do not exist yet.
docker container inspect e2e-layer-demo
docker image inspect e2e-layer-demo:lab
docker volume inspect e2e-layer-demo-data
```

**Stop if a name already exists and you are not sure you own it**, including the image tag. You may choose another lab prefix, but you must substitute it **consistently** across all subsequent examples. Do not delete existing resources just to reclaim a name.

Verify beforehand that your shell supports `$(...)` syntax and single quotes properly. The lab template requires no network when running the container; only pulling `alpine:3.21` the first time may require registry access. If the registry is blocked, contact your administrator or use a **provided/verified** Alpine image; do not substitute an untrusted image.

## 4. Create Three Small Source Files in the Lab Directory

Create a separate directory, for example `docker-rw-layer-lab/`. Structure:

```text
docker-rw-layer-lab/
├── Dockerfile
├── seed.txt
└── worker.sh
```

The files here are **illustrative content for the learner to create in the lab directory**, not files written by an agent into the lesson repository. Do not place the Docker context at the root of your home directory or a repository containing tokens or a production `.env`.

### 4.1. seed.txt — data that will become part of the image

```text
seed-v1
```

This is a single-line file. When `COPY seed.txt /app/seed.txt` runs in the Dockerfile, the file's contents are packaged into the image. Modifying or deleting `/app/seed.txt` inside the **container** later will not modify the `seed.txt` file on the host.

### 4.2. worker.sh — main process writing data over time

```sh
#!/bin/sh
set -eu

# Receive stop signal and exit intentionally.
trap 'echo "worker: received stop signal"; exit 0' TERM INT

n=0
echo "worker-started pid=$$"

while :; do
    n=$((n + 1))
    printf '%s\n' "$n" > /data/counter.txt
    printf 'tick=%s\n' "$n"
    sleep 3 &
    wait "$!" || true
done
```

Explanation:

- `#!/bin/sh`: the script is executed by the Alpine shell; here **the shell script is the container's main process**.
- `trap ... TERM INT`: catches stop signals; `sleep 3 & wait "$!"` allows the shell to handle signals while waiting.
- `n` is an **in-memory variable of the process**; when the container stops/starts, a new process starts and `n` begins from 0.
- `/data/counter.txt` is a **file on the container filesystem**; each iteration overwrites the counter value. While the container exists, the file belongs to the writable layer, though its content can be overwritten by the process upon restart.
- `echo` writes to stdout for `docker logs` to display; stdout does not mean a `/var/log/...` file inside the container's writable layer.

The script only produces small logs every three seconds. **Do not leave the lab running for hours/days** because logs can still grow; limit the duration and clean up the container within scope when finished.

### 4.3. Dockerfile — an image with initial files and metadata

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

LABEL edu.example.lab="rw-observe"
WORKDIR /app
COPY seed.txt /app/seed.txt
COPY worker.sh /app/worker.sh

RUN mkdir -p /data \
    && printf 'image-default\n' > /data/policy.txt \
    && chmod 0755 /app/worker.sh \
    && chown -R 10001:10001 /app /data

USER 10001:10001
CMD ["/app/worker.sh"]
```

This is a least-privilege illustrative image:

1. `FROM alpine:3.21` selects the base image; this tag is for the lab—real releases should pin the digest after a source verification process.
2. `COPY` places `seed.txt` and `worker.sh` into the image filesystem.
3. `RUN` creates `/data/policy.txt` with content `image-default`, preparing execute/write permissions for UID 10001; this command executes **at build time**, not on every container start.
4. `USER 10001:10001` sets the container's default user (a corresponding Linux username in `/etc/passwd` is not required).
5. `CMD` specifies the command to run when the container is **started** if not overridden.

**Note on `COPY` and `RUN`:** They can create distinct filesystem layers. Metadata instructions such as `LABEL`, `USER`, and `CMD` mainly change image configuration; do not assume "every Dockerfile instruction always creates a layer containing files." Inspecting `docker image history` and `.RootFS.Layers` will help distinguish them.

### 4.4. Signs of a Correct Lab Setup

Before building, answer on paper:

- When the image is freshly built, does `/app/seed.txt` exist? **Yes**.
- Does `/data/policy.txt` exist in the image? **Yes**, created by `RUN`.
- Does `/data/counter.txt` exist in the image? **Not yet**, because the script writes it when the container is running.
- Does the newly built image have a process continuously writing numbers? **No**; that process only appears when a container is started.

## 5. Build the Image and Observe Metadata/Layers Before Creating a Container

Run inside the directory containing the three lab files:

```bash
docker build --progress=plain -t e2e-layer-demo:lab .
docker image ls e2e-layer-demo
```

The build command sends the build context `.` to the builder. If the sources in the context are valid, BuildKit executes or uses cache for the instructions, then outputs a **locally tagged image**. The build command **does not launch CMD** to create a background worker. If the build fails, inspect the failing step; **do not fix it with `docker system prune`**.

`docker build --no-cache` only requests skipping cache reuse for the build steps in that build run; it **does not delete the writable layer of already created containers**, does not automatically recreate containers, and is not required for this lab. To prove that the image and writable layer are two distinct objects, compare the image ID and container ID in the following steps.

### 5.1. Read image ID, WORKDIR, CMD, and user

```bash
docker image inspect e2e-layer-demo:lab \
  --format 'id={{.Id}} workdir={{.Config.WorkingDir}} user={{.Config.User}}'

docker image inspect e2e-layer-demo:lab \
  --format 'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}'

docker image inspect e2e-layer-demo:lab \
  --format 'os={{.Os}} arch={{.Architecture}}'
```

Expected: `workdir=/app`, `user=10001:10001`, and `cmd=["/app/worker.sh"]`. `id=sha256:...` is the **local image ID** (digest of the image configuration), not the container ID or necessarily the registry manifest digest.

### 5.2. View layer structure and build history

```bash
docker image history e2e-layer-demo:lab
docker image inspect e2e-layer-demo:lab \
  --format '{{json .RootFS.Layers}}'
docker system df -v
```

`docker image history` shows the image history steps/records. `.RootFS.Layers` lists layer DiffIDs in the image config for images of a compatible format. DiffIDs, image IDs, and registry manifest digests are **hashes at different levels**; do not compare those strings as if they must be identical.

When an image is used to create multiple containers, they typically **share those read-only image layers**. Each container gets **its own writable layer**; Docker does not have to copy the entire image on every run under common overlay/copy-on-write mechanisms. The exact way layers are stored depends on the Docker image store and storage driver/snapshotter.

### 5.3. Inspect base files without leaving a long-lived container

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'echo "seed:"; cat /app/seed.txt; echo "policy:"; cat /data/policy.txt; if test -e /data/counter.txt; then echo "counter exists"; else echo "counter absent"; fi'
```

This is still `docker run`: it **creates a new container, runs the shell, and removes the container because of `--rm`**. We are only avoiding keeping a long-lived container; there is no command to "run inside an image" without creating a container environment.

Illustrative output:

```text
seed:
seed-v1
policy:
image-default
counter absent
```

The command above overrides the entrypoint to `sh` to read the image files; the default worker script **is not executed**. This is evidence that the image contains the two initial files and does not yet have `counter.txt`.

## 6. Docker create: Container Exists, No Running Process Yet

Create a named container:

```bash
docker create \
  --name e2e-layer-demo \
  --label edu.example.lab=rw-observe \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  e2e-layer-demo:lab

docker container ls -a --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'id={{.Id}} status={{.State.Status}} pid={{.State.Pid}}'
```

Expected:

- The CLI returns a **new container ID** different from the **image ID** seen in section 5.
- `STATUS` is `Created` (or JSON `.State.Status` has value `created`).
- `.State.Pid` is normally `0` because there is no running main process yet.
- The container has metadata, `none` network configuration, and its own writable layer, even though the application has not started.

**Deduce before typing:** `docker logs e2e-layer-demo` may be empty because the worker has not run to write stdout. `docker exec e2e-layer-demo ...` cannot run a command inside a `created` container, because `exec` requires a running container.

### 6.1. Compare image ID and container .Image

```bash
docker image inspect e2e-layer-demo:lab --format 'image_id={{.Id}}'
docker inspect --type container e2e-layer-demo \
  --format 'container={{.Id}} created_from_image={{.Image}}'
```

The two values `image_id` and `created_from_image` usually **match**, while the container ID differs. If the tag `e2e-layer-demo:lab` is later reassigned to a new image, the existing container **still references the image ID from when it was created**, and does not automatically switch versions.

## 7. Start Container: One Main Process and Child Processes

Run:

```bash
docker start e2e-layer-demo
docker container ls --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'status={{.State.Status}} running={{.State.Running}} pid_host={{.State.Pid}}'
```

Expect the container to be `running`, with the main process executing `/app/worker.sh`, while the script may spawn a child `sleep` process. UID 10001 has write access to `/data` because the image configured ownership.

### 7.1. Observe PID 1 inside the container

```bash
docker exec e2e-layer-demo sh -c 'echo "--- pid namespace ---"; ps; echo "--- /proc/1 ---"; cat /proc/1/comm'
docker top e2e-layer-demo
```

You will typically see the **shell script** corresponding to PID 1 in the container's PID namespace and a `sleep` process at the snapshot moment. `docker exec ... ps` also spawns temporary `sh` and `ps` processes, so the row count may vary each time.

`docker top` shows container processes as collected by the Docker daemon; the PIDs may be PIDs on the **daemon host**. `docker exec ... ps` runs **inside the container's PID namespace**. On Docker Desktop, the daemon host is typically a Linux VM, so `.State.Pid` is not the Windows/macOS host PID you see in Task Manager/Activity Monitor.

### 7.2. Do not conflate container with process

| Situation | Does the container still exist? | Is the main process still running? | Does the writable layer still exist? |
| --- | --- | --- | --- |
| Just ran `docker create` | Yes | **Not running yet** | Yes |
| Currently `running` | Yes | **Running** | Yes |
| `docker stop` | Yes, `exited` state | No | **Yes** |
| Main process exits on its own | Yes, unless created with `--rm` | No | **Yes** while the container exists |
| `docker rm` | **No** | No | **Removed with the container** |

Running an extra process via `docker exec` **does not turn that process into a new container**. Docker manages container lifecycle primarily through the **main process**; when the main process terminates, the container typically leaves the running state.

## 8. Logs and Resources: Observing Without Confusing Them with Writable Files

### 8.1. Reading stdout/stderr from the worker

```bash
docker logs --tail 8 e2e-layer-demo
docker logs --timestamps --tail 8 e2e-layer-demo
docker exec e2e-layer-demo sh -c 'echo "counter-on-disk:"; cat /data/counter.txt'
```

Illustrative logs output:

```text
worker-started pid=1
tick=1
tick=2
tick=3
```

The `tick=...` content is written by `echo` to stdout and managed by the Docker logging driver. `/data/counter.txt` is **data written by the worker to the container filesystem**. The same event may generate both stdout and a file, but they are stored and observed through two separate paths.

**Do not assume `docker diff` must list the lines of `docker logs`.** Docker logging-driver log files normally reside outside the container's writable layer; logging backends and retention can vary. Removing a container may prevent `docker logs` from retrieving old logs through the Engine, even if a centralized logging system retains data under its own retention policy.

### 8.2. Reading CPU, RAM, and process count

```bash
docker stats --no-stream e2e-layer-demo
docker container ls --size --filter name=e2e-layer-demo
```

`docker stats --no-stream` takes a resource snapshot: CPU%, memory usage/limit, network I/O, block I/O, and PIDs. Because the script sleeps most of the time, low CPU% is normal. The PIDs column may count threads as well; **do not equate it with the row count of `ps`**.

`docker container ls --size` observes the **disk size of the writable layer**, which differs from the **memory usage** in `docker stats`. Very small files mean SIZE may only be a few KB; measurements are affected by the filesystem driver and metadata.

### 8.3. Data and privilege limits in the lab

`--network none` disables IP network connectivity for the container; `--publish` is not used because the script does not serve HTTP. `--cap-drop ALL`, `no-new-privileges`, and `USER 10001:10001` reduce privileges. `--pids-limit` and `--memory` constrain resources if supported by the Engine/kernel.

However, the lab **does not use `--read-only`** because the lesson specifically needs to observe a writable root filesystem. In production applications, data requiring writes should be separated into volumes/tmpfs and a read-only rootfs should be considered, rather than allowing every path to be writable by default.

## 9. Adding, Modifying, and Deleting Files and Reading docker diff

This is the core of the lesson: **without rebuilding the image**, use `docker exec` only to modify the filesystem of the **running container**.

### 9.1. Observe the diff right before manual edits

```bash
docker diff e2e-layer-demo

docker exec e2e-layer-demo sh -c \
  'echo "--- image inputs ---"; cat /app/seed.txt; cat /data/policy.txt; echo "--- runtime output ---"; cat /data/counter.txt'
```

Expect `docker diff` to already report at least `A /data/counter.txt` created by the worker, along with directory/metadata changes depending on the storage backend. `/app/seed.txt` and `/data/policy.txt` still contain the initial image contents.

**Note:** Docker may list additional system files, directories, and metadata modified by the runtime or container processes. Exact line-for-line output matching is not required; focus on the three target files and their corresponding markers.

### 9.2. Intentionally create A, C, and D

```bash
# ONLY modify three small files inside the lab container you created.
docker exec e2e-layer-demo sh -c \
  'printf "container-override\n" > /data/policy.txt; printf "note-created\n" > /data/note.txt; rm /app/seed.txt'

docker exec e2e-layer-demo sh -c \
  'echo "--- policy ---"; cat /data/policy.txt; echo "--- note ---"; cat /data/note.txt; echo "--- seed status ---"; if test -e /app/seed.txt; then echo present; else echo absent; fi'

docker diff e2e-layer-demo
```

Typical output (order and directory lines may vary):

```text
C /data
C /data/policy.txt
A /data/note.txt
A /data/counter.txt
C /app
D /app/seed.txt
```

| `docker diff` marker | Meaning | File in lab | What happened? |
| --- | --- | --- | --- |
| `A` | **Added**: file/directory added | `/data/note.txt`, `/data/counter.txt` | File did not exist in the initial image; newly written by the container |
| `C` | **Changed**: file/directory changed | `/data/policy.txt` | File existed in the image, but the container wrote different content to it |
| `D` | **Deleted**: file/directory removed from the container's view | `/app/seed.txt` | Image file is masked as deleted in the writable layer |

**A `C /data` or `C /app` line does not mean the entire directory was overwritten.** Adding or deleting child files can cause directory metadata to change. Focus on verifying the target paths; do not automatically treat every `C` as an error.

### 9.3. What docker diff does not tell you

`docker diff` is a tool that lists **paths** added/changed/deleted compared to the image filesystem when the container was created. It:

- **Does not** print file contents or line-by-line diffs like `git diff`.
- **Does not** prove which process modified the file, when it happened, or whether the modified content is valid.
- **Is not** a complete data source for named volumes, bind mounts, tmpfs, external databases, or Docker logging-driver logs.
- **Does not** prove the base image changed; on the contrary, it describes changes inside a **specific container**.
- **Does not** show process memory heaps or stdout lines sent to the logging driver.

For example, if `/data/policy.txt` is written multiple times by a process, `docker diff` still only reports that the path changed; it does not keep a history of each value. To inspect **current content**, use `docker exec ... cat` or `docker cp` after checking permissions.

### 9.4. Whiteout: deleting an image file does not modify the image

When running `rm /app/seed.txt` inside the container, the original file from the image is neither overwritten nor removed from the registry/shared layer. In overlay/union-filesystem-style storage backends, a **whiteout/tombstone** in the writable layer can cause the underlying read-only file **to no longer appear when viewed from this container**.

```mermaid
flowchart TD
    VIEW["Filesystem seen by container A"] --> U["Writable layer A"]
    VIEW --> L["Read-only image layers (shared)"]
    U --> ADD["/data/note.txt = note-created"]
    U --> CHANGE["/data/policy.txt = container-override"]
    U --> DEL["whiteout: /app/seed.txt hidden"]
    L --> ORIG1["/app/seed.txt = seed-v1"]
    L --> ORIG2["/data/policy.txt = image-default"]
    L --> SCRIPT["/app/worker.sh"]
```

You do not need to know the physical path where whiteout files are stored to use `docker diff`. Docker supports multiple storage drivers/snapshotters (overlay2/overlayfs/containerd image store/rootless, etc.); never assume the host always has `/var/lib/docker/overlay2/.../diff` or manipulate internal daemon directories directly.

## 10. Proving the Image Is Unchanged Even Though the Container Modified Files

This is the most important comparison to eliminate the misconception that "modifying a container modifies the image."

### 10.1. Read the three files from container A

```bash
docker exec e2e-layer-demo sh -c \
  'cat /data/policy.txt; cat /data/note.txt; if test -e /app/seed.txt; then echo seed-present; else echo seed-deleted; fi'
```

Expected:

```text
container-override
note-created
seed-deleted
```

Container A is seeing **its own writable layer** layered on top of the image.

### 10.2. Read the same image again via a temporary container B

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'cat /data/policy.txt; cat /app/seed.txt; if test -e /data/note.txt; then echo unexpected-note; else echo no-note-in-image; fi'
```

Expected:

```text
image-default
seed-v1
no-note-in-image
```

This proves that **two containers created from the same image have separate writable layers**: B sees the original policy, the original seed, and none of A's note. Running `docker run --rm` again creates another temporary container that also receives the original image state, without using A's or B's writable layer.

**Self-check question:** If you edit `seed.txt` *on the host* and run `docker run` from the **old image without rebuilding**, will B see the edited host file? **No**, because `COPY` took a snapshot of the file content during the previous build. You must build a new image if you want to change files inside the image.

### 10.3. Compare image ID before/after modifying the container

```bash
docker image inspect e2e-layer-demo:lab --format 'image_id={{.Id}}'
docker inspect --type container e2e-layer-demo --format 'image_used={{.Image}}'
```

Both values still reference the same image ID, even though A's writable layer changed. If a new build/cache operation reassigns the **tag** `e2e-layer-demo:lab` to a different image, the image ID referenced by container A does not automatically change; do not infer from the current tag when debugging an old container.

## 11. Stop and Start: Process Changes, Writable Layer Remains

### 11.1. Stop via signal instead of removing the container

```bash
docker stop -t 10 e2e-layer-demo
docker container ls -a --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} pid={{.State.Pid}}'
docker diff e2e-layer-demo
```

Because `worker.sh` has a signal handler, `docker stop` typically sends SIGTERM to the script and exits cleanly. If the process does not stop after the timeout, Docker may send a force-kill signal. **Exit codes can vary depending on signal/runtime; do not rely on a single fixed exit code as the sole criterion**.

The container state becomes `exited`; `.State.Pid` is normally 0. **The container ID still exists and `docker diff` can still observe the writable layer changes**, even when no process is running. `docker exec` cannot run while the container is stopped.

### 11.2. Start the **same container** again

```bash
docker start e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'container_id={{.Id}} status={{.State.Status}} pid_host={{.State.Pid}}'

docker exec e2e-layer-demo sh -c \
  'echo "--- persisted policy ---"; cat /data/policy.txt; echo "--- persisted note ---"; cat /data/note.txt; echo "--- seed still absent? ---"; if test -e /app/seed.txt; then echo present; else echo absent; fi'

docker logs --tail 12 e2e-layer-demo
```

Expect policy to still be `container-override`, `note.txt` to still have `note-created`, and seed to still be masked as deleted. **The container ID does not change**, while the main process is started anew and the host PID may change.

**An intentional detail of the lab:** `counter.txt` **does not necessarily keep its pre-stop counter value**, because the script starts with `n=0` and **overwrites** the counter on the first iteration of the new process. This is **application behavior rewriting a file**, not evidence that Docker deletes the writable layer on stop.

### 11.3. Distinguishing restarts and recreate

| Operation | Container ID | Writable layer | Process |
| --- | --- | --- | --- |
| `docker stop` | Kept | Kept | Stopped |
| `docker start` | Kept | Kept | Creates a new run of the main process |
| `docker restart` | Kept | Kept | Stops then starts again; signal/timeout per config |
| `docker rm` | Gone | **Removed** | Container must be stopped (or forced) |
| `docker run` from same image | **New ID** | **New layer**, independent | New process |
| `docker compose up` on recreate | May change | New layer for new container | New process; mounts volumes per config |

Do not use `docker restart` to test the durability of **critical business data** without backups. It verifies that the writable layer survives a restart, but the writable layer **is not a persistence solution** when a container is replaced.

## 12. Remove/Recreate: When Does Writable Layer Data Actually Disappear?

### 12.1. Collect evidence before deletion

Before removing container A, ensure no information needed for investigation remains in the layer or logs:

```bash
docker diff e2e-layer-demo
docker logs --tail 15 e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'id={{.Id}} image_id={{.Image}} mounts={{json .Mounts}}'
```

In the lab, the data is dummy data and there are no volumes. In real environments, never delete a stopped container merely because it is not running: its writable layer may hold crash dumps, log files, and temporary configurations needed for incident analysis. If retention is required, extract scoped copies via `docker cp` or an approved backup process before removal.

### 12.2. Remove the exact lab container

```bash
# Stop first; DO NOT use docker rm -f unnecessarily.
docker stop -t 10 e2e-layer-demo
docker rm e2e-layer-demo

docker container ls -a --filter name=e2e-layer-demo
docker image inspect e2e-layer-demo:lab --format '{{.Id}}'
```

After `docker rm`:

- Container A/its ID and its corresponding writable layer **no longer exist**.
- You cannot run `docker start e2e-layer-demo` or `docker diff e2e-layer-demo` because the container has been removed.
- **The image still exists**, because `docker rm` is not equivalent to `docker image rm`.
- A container created later from the base image **does not have `/data/note.txt`** and **does not remember the deletion of `seed.txt`**.

### 12.3. Creating a new container with the same name: same name, different identity

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'cat /data/policy.txt; cat /app/seed.txt; if test -e /data/note.txt; then echo unexpected; else echo note-absent; fi'
```

Expected:

```text
image-default
seed-v1
note-absent
```

Running `docker run --rm` creates a new container that is not kept after the script exits. If you want to compare container IDs, you can `docker create --name e2e-layer-demo-v2 ...`, inspect the ID, and then `docker rm e2e-layer-demo-v2`; do not reuse names belonging to others.

**Important boundary:** **Removing a container does not remove everything the container touched.** Named volumes, bind-mounted host files, external databases/queues, container images, and registry artifacts have their own lifecycles. This is why the next section checks volumes before concluding "data is lost."

## 13. Disk Usage: Writable Layer, Image Layers, Volumes, and Logs Do Not Simply Add Up

### 13.1. Three measurement commands with different scopes

Before removing in section 12 (or using a newly created, unremoved lab container), you can run:

```bash
docker container ls -a --size --filter name=e2e-layer-demo

docker inspect --size --type container e2e-layer-demo \
  --format 'rw_bytes={{.SizeRw}} rootfs_bytes={{.SizeRootFs}}'

docker system df -v
```

| Metric | Main meaning | Limitations |
| --- | --- | --- |
| `docker ps --size`: `SIZE` | Relative size of the container's **writable layer** | Does not fully account for volumes/logs/metadata outside the layer |
| `docker ps --size`: `virtual` | Logical size of read-only image layers + writable layer | Shared image layers are counted again per container if summed manually |
| `docker inspect --size`: `SizeRw` | Size of files created/modified compared to the image | Not the size of data in mounted volumes |
| `docker inspect --size`: `SizeRootFs` | Total container filesystem size as accounted by Docker | Does not directly reflect actual total host disk usage |
| `docker system df -v` | Breakdown of images, containers, local volumes, build cache | Not a transactional snapshot; depends on image store/driver |
| `docker stats --no-stream` | CPU/memory/net/block I/O/PIDs **at runtime** | Memory usage **is not disk footprint** |

Note: after section 12, `e2e-layer-demo` no longer exists; the `inspect --size` commands above are shown for you to try **before deletion** or after recreating the lab container for observation. Do not treat a `No such object` error after removal as a Docker storage bug.

### 13.2. Why deleting an image file may not reduce disk usage

If a file resides in a **read-only image layer**, running `rm` on that file in the writable layer typically creates metadata masking the file rather than erasing bytes in the base image layer. This **does not make the image smaller**. To make an image smaller, you must design Dockerfile/build stages to exclude unnecessary files **before publishing the final image**, or rebuild the artifact properly.

Similarly, if an application overwrites a large file that already exists in the image, copy-on-write in the storage backend may need to copy-up the data into the container's own layer, making the writable layer larger even if only a few bytes were modified. This is why you should not use the container layer to store continuously active databases or high-write-volume datasets.

### 13.3. Why host disk usage does not equal the sum of virtual sizes

```text
Image A, theoretical size: 20 MB
Container 1 RW:             2 MB
Container 2 RW:             3 MB

Two containers share the same 20 MB read-only image layers:
Layer-related storage may be approximately 20 + 2 + 3 = 25 MB,
NOT (20 + 2) + (20 + 3) = 45 MB.
```

The numbers are **conceptual examples**, not measurements on a real system. Docker also stores logs, metadata, build cache, volume files, copy-on-write filesystem overhead, and data managed by the logging driver. Docker Desktop uses a disk image/VM, so storage changes observed on the host can differ from what the daemon reports.

### 13.4. Do you need to inspect UpperDir directly on the host?

Some Linux Docker Engines with compatible storage drivers return fields in `.GraphDriver.Data` (e.g., `UpperDir`, `MergedDir`). Read-only commands can be used to **identify the backend**:

```bash
docker info --format 'StorageDriver={{.Driver}}'

# Metadata depends on the driver; UpperDir/MergedDir may not exist.
docker inspect --type container e2e-layer-demo \
  --format '{{json .GraphDriver}}'
```

**Do not assume UpperDir always exists.** Docker Desktop, rootless mode, containerd snapshotters, and other drivers have different storage structures. **Never run `rm`, `mv`, `chmod`, `chown`, or manually edit files inside Docker root/storage driver paths**, as doing so can corrupt all image/container metadata or lose data. The lesson's objective is to use the Docker API/CLI, not break the underlying storage layer.

## 14. Named Volume: Data Living Outside the Writable Layer

**Write-enabled extension exercise:** Only run on the lab Docker Engine, after confirming the name `e2e-layer-demo-data` does not belong to someone else. This exercise needs no database and does not use `docker volume prune`.

### 14.1. Create a dedicated named volume

```bash
docker volume create \
  --label edu.example.lab=rw-observe \
  e2e-layer-demo-data

docker volume inspect e2e-layer-demo-data
```

Unlike a container's writable layer, a **named volume** has its own name/ID and lifecycle; it does not disappear simply because a container that used it is removed. Here the volume is still empty because it has not been attached yet, unless it was a pre-existing resource (in which case you **must stop and verify the owner**).

### 14.2. Mount the volume to /data, which already contains policy.txt in the image

```bash
# Only on the newly created lab volume. On first mount, /data contents
# from the image may be copied into an empty volume by default behavior.
docker run -d \
  --name e2e-layer-volume-lab \
  --network none \
  --mount type=volume,source=e2e-layer-demo-data,target=/data \
  --label edu.example.lab=rw-observe \
  e2e-layer-demo:lab

docker inspect --type container e2e-layer-volume-lab \
  --format '{{json .Mounts}}'

docker exec e2e-layer-volume-lab sh -c \
  'cat /data/policy.txt; printf "volume-note\n" > /data/keep.txt; cat /data/keep.txt'

docker diff e2e-layer-volume-lab
```

According to Docker Docs, when an **empty volume** is mounted into a container directory that **already contains files**, Docker **by default copies those files into the volume upon initialization**. Since `/data` in the image already has `policy.txt` owned by UID 10001, the new volume is typically initialized with those corresponding files/permissions, and user 10001 can write `keep.txt`. With special volume drivers or permission policies, inspect ownership/permissions; **do not open broad permissions like `chmod 777` to bypass errors**.

**Observation point:** `docker diff e2e-layer-volume-lab` **is not a listing of files changed inside the volume**. `/data/keep.txt` belongs to the volume mount, not the writable layer like `/data/note.txt` in container A earlier. Docker may display metadata of the mountpoint or other runtime changes, but do not use `docker diff` as a backup or listing of volume contents.

### 14.3. Remove the container and still read the volume data

```bash
docker stop -t 10 e2e-layer-volume-lab
docker rm e2e-layer-volume-lab

# Another new container attaching the same named volume.
docker run --rm --network none \
  --mount type=volume,source=e2e-layer-demo-data,target=/data \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'echo "persisted:"; cat /data/keep.txt; echo "copied policy:"; cat /data/policy.txt'
```

Expect `/data/keep.txt` to still contain `volume-note`, even though the container named `e2e-layer-volume-lab` has been deleted. The new container uses **its own writable layer**, but mounts **the same named volume** so it can read the previously created data.

**If you later build image v2 with a different `/data/policy.txt` and mount the same old volume at /data**, the file in the volume can **obscure the new image's content** at the mount destination. This is a common cause of the phenomenon "the image is updated, yet the runtime file is still old."

### 14.4. Clean up the exact volume after confirming the data is no longer needed

```bash
docker volume inspect e2e-layer-demo-data

# ONLY if this is the volume you just created in the lab and no container references it:
docker volume rm e2e-layer-demo-data
```

**No `--rm` flag on any container automatically deletes this named volume.** Removing a named volume is a separate operation that can cause unrecoverable data loss without a backup. Do not run `volume rm` on any volume whose owner/retention is unclear.

### 14.5. Other cases: anonymous volume, bind mount, and tmpfs

| Storage | Data source | How is it tied to container lifecycle? | In `docker diff`? |
| --- | --- | --- | --- |
| Writable layer | Container-specific filesystem over image layers | Removed along with the container | **Yes**, at the path-change level |
| Named volume | Docker-managed volume with an explicit name | Survives container removal, unless deleted separately | **Do not use diff to inspect volume contents** |
| Anonymous volume | Docker-managed volume with a random name | Exists independently; `--rm` may clean up anonymous volumes attached to the container | Do not use diff to inspect payload |
| Bind mount | Path on the **daemon host** | Host files remain after container removal | Do not use diff to inspect payload |
| tmpfs | Memory-backed mount | Contents are typically lost when the container stops/is removed | Do not use diff to inspect payload |

When a volume is mounted onto a path that already has image data, **the mount obscures the image content at the destination**. An **empty volume** may have original image files copied in by Docker on first mount; to avoid copy-up, `volume-nocopy` is an option when creating the mount. The two behaviors **obscuring content** and **copying initial data** do not contradict each other: they occur under different conditions/timings.

## 15. Collecting Evidence, docker cp, and Why Not to Use commit Instead of Dockerfile

### 15.1. Need to keep a file before removing a container?

If `/data/note.txt` in container A needed to be preserved for investigation, `docker cp` could be used **before the `docker rm` step in section 12**:

```bash
# SYNTAX example: only run while container e2e-layer-demo still exists
# and /data/note.txt was created in section 9.
docker cp e2e-layer-demo:/data/note.txt ./note-from-container.txt

# This is a copy inside the lab directory on the host.
cat ./note-from-container.txt
```

`docker cp` does not require the container to be running; a stopped-but-unremoved container can still provide files. Copying the file modifies the **destination directory on the host**, does not alter the image, and does not solve the problem of backing up a continuously writing database (which requires consistent snapshots/backups).

If the file is gone because the container was already removed, **there is no automatic `docker cp` mechanism to recover** from a deleted writable layer. Do not try to edit Docker storage directories as host root to extract files without an approved forensic runbook.

### 15.2. docker commit can freeze changes, but is not the standard build method

```text
# ILLUSTRATIVE ONLY; no need to run in the main lab.
docker commit e2e-layer-demo e2e-layer-demo:debug-snapshot
```

If called before removing container A, `docker commit` can create a **new image** based on changes in the container's filesystem/config; this is an intentional debug/snapshot operation. However:

- It cannot replace a Dockerfile and CI build reproducibility (manual editing history may not be reviewed).
- It can accidentally bake secrets or sensitive debug files into the new image.
- According to Docker Docs, it **does not include data inside mounted volumes**.
- An image created from commit typically lacks traceability regarding source revision, test results, signing/provenance, and vulnerability policy.
- It does not convert in-memory processes or active network sessions into a restorable state.

To produce a new release image, **edit `seed.txt`/`worker.sh`/Dockerfile on the host, review, rebuild, run tests, and publish by approved digest**. Do not operate production by exec/SSH-ing into a container, editing files, and calling `docker commit` a "new release."

### 15.3. docker export and docker save are different

| Command | What it packages | What is omitted or easily confused |
| --- | --- | --- |
| `docker export CONTAINER` | A tar snapshot of the **merged container filesystem** | Does not preserve image layer history; **does not export volume contents** |
| `docker save IMAGE` | Image archive with layers and metadata/tags in Docker format | Does not contain a specific container's writable layer |
| `docker cp CONTAINER:/path HOST` | Selected file/folder between container and host | Not a consistent full backup while an app is writing |
| `docker commit CONTAINER TAG` | New image from a container's changes | Does not include volumes; hard to manage reproducibility |
| Official volume/database backup | Persistent data per engine/storage/app | Requires a consistent procedure and restore verification |

**Do not use a `docker save` of an image to claim you backed up data generated inside a container.** Similarly, a `docker export` normally does not include data from mounted volumes. The two concepts "image artifact" and "application data backup" must be managed separately.

### 15.4. Recording evidence in an auditable way

When troubleshooting a valuable system, a minimal evidence sheet includes:

| Information | Examples to record |
| --- | --- |
| Docker context/daemon | Local machine, VM, remote Engine, Docker version |
| Container ID/name | Full ID and owner/project labels |
| Image ID/digest | Container `.Image` + image/registry identity |
| Lifecycle | Created/StartedAt/FinishedAt, ExitCode, restart count |
| Processes | `top`, PID namespace, command, container stats |
| Filesystem | `docker diff` with categorized A/C/D paths |
| Mounts | `.Mounts` with volumes/binds and ownership |
| Logs | Relevant stdout/stderr lines with secrets redacted |
| Data retention | Which files need `docker cp` / volume backup / external backup |
| Cleanup approval | Who authorized removing the container/image/volume |

Only store fields sufficient for investigation. Full `docker inspect` output may contain environment variables and internal paths; never publish raw outputs or credentials publicly.

## 16. How to Think When Debugging an Image/Container in a Real Environment

### 16.1. Least-impact observation sequence

```mermaid
flowchart TD
    A["Error symptoms in container"] --> B["docker context show<br/>verify right daemon"]
    B --> C["docker ps -a / inspect<br/>exact container ID and image ID"]
    C --> D{"Is container running?"}
    D -->|"Yes"| E["docker logs/top/stats<br/>+ inspect Mounts"]
    D -->|"No"| F["docker logs + inspect exit<br/>+ docker diff (if still exists)"]
    E --> G["docker diff and file checks<br/>within authorized permissions"]
    F --> G
    G --> H{"Where does the data live?"}
    H -->|"Image"| I["Rebuild proper Dockerfile<br/>and verify image ID"]
    H -->|"Writable layer"| J["Backup/retention before remove"]
    H -->|"Volume/bind"| K["Check owner, mounts,<br/>backup, and permissions"]
    H -->|"Logs/process"| L["Analyze exit/signal/logging"]
    I --> M["Make changes only after approval"]
    J --> M
    K --> M
    L --> M
```

Prioritize read-only commands first: `ps`, `image inspect`, `container inspect`, `logs`, `top`, `stats --no-stream`, and `diff`. Only after scoping the issue should you use `exec` to inspect files or perform controlled operations. **A read command like `exec cat` may be low-impact, whereas `exec rm` or redirection can destructively overwrite data**, so distinguish them carefully.

### 16.2. Process questions when a container exits unexpectedly

1. What is `docker inspect .State.ExitCode`? Did the container exit due to normal app termination, a signal, or a runtime error?
2. Does `.State.OOMKilled` reflect an OOM event? Were memory limits or workloads changed?
3. What is in `docker logs` at the end of the lifecycle? Does the logging driver still retain the logs?
4. What are the image's actual `CMD` and `ENTRYPOINT`? Were they overridden by `docker run`/Compose?
5. Did the main process exit while child processes continued in the background? A container usually stops when its main process ends.
6. `docker top` only works on a running container; are there enough metrics/logs to analyze after exit?
7. Does the writable layer/logs contain evidence that must be preserved before recreation?

A container can be created from the right image yet run the wrong process if `command`/`entrypoint` is overridden. **Image correctness** and **runtime configuration correctness** are two separate conditions.

### 16.3. When to use read-only rootfs, volumes, and tmpfs

| Application data type | Usually appropriate storage location | Reason |
| --- | --- | --- |
| Binaries, runtime source code, non-sensitive default config | Image read-only layers | Versioning and provenance can be controlled |
| Temporary cache not needed across restarts, non-sensitive | tmpfs or external cache as required | No need to commit into the writable layer |
| Databases, uploads, user data | Named volume or backed-up/HA storage service | Lifecycle separated from the container |
| Secrets | Secret manager/secret mount, not `COPY` into image | Limits exposure and supports rotation |
| Stdout/stderr | Logging driver/centralized logging with retention | Observability and audit separated from container layer |
| Disposable temporary runtime scratch | Writable layer or size-limited tmpfs | Must accept loss on recreation |
| Crash dumps/diagnostics | Storage/evidence path with retention and permissions | Prevents loss when the container is removed |

**Limitation of `--read-only`:** if an application genuinely needs to write files, you must declare writable mounts at the exact paths (tmpfs/volume); do not enable read-only and then "fix" it with `--privileged`. The lab intentionally leaves rootfs writable; production has different requirements.

## 17. Troubleshooting: Common Misinterpretations and How to Resolve Them

| Symptom | Possible cause | Safe verification method |
| --- | --- | --- |
| `docker build` succeeds, `docker ps` shows no app | Build does not start a container | `docker ps -a`; use `create/start` or `run` on the right image |
| `docker exec` says container not running | Container is `created` or `exited` | `docker inspect .State.Status` |
| File exists in image, but `docker diff` shows `D` | File was deleted in the container's writable layer | Run a fresh container from the image to compare |
| `docker diff` reports `C /data` | Directory metadata changed due to child files | Inspect specific file paths; do not assume all data was modified |
| `docker logs` has ticks, `docker diff` has no log file | stdout belongs to the logging driver, not an app file in the layer | Compare `docker logs` with `docker exec cat /data/counter.txt` |
| `docker top` PIDs differ from `docker exec ps` | Host PID namespace differs from container PID namespace | `docker inspect .State.Pid`; note Docker Desktop VM |
| `docker stats` MEM is high, `docker ps --size` is low | Memory usage is different from disk layer size | Read each metric with its own units and meaning |
| `docker stop` then `start`, counter resets to 1 | Script resets `n=0` and overwrites the file when the new process starts | Inspect note/policy/seed to confirm the layer still remains |
| Container was `rm`'d, yet the image still exists | Container lifecycle does not delete the image | `docker image inspect` |
| Created new container, `note.txt` is gone | Old writable layer was removed with container A | `docker run --rm` from the base image |
| Mounted volume at `/data`, policy file appears changed | Volume data obscures image file, or copy-up occurred on first mount | `docker inspect .Mounts`, volume owner/contents |
| `docker diff` does not show `volume-note.txt` | Volume contents live outside the writable layer | Inspect mounts and read files in the volume with proper permissions |
| `docker volume rm` says in use | A container still references the volume, even if stopped | `docker ps -a`, inspect mounts before removing |
| `docker run --rm` leaves no container to inspect afterward | `--rm` automatically removes the container on exit | Run without `--rm` if needed for forensics/history |
| `docker image inspect` ID does not match registry digest | Image config ID differs from manifest/index digest | Check the right hash level and platform |
| `docker image history` does not map 1:1 to file layers | Metadata instructions/cache/history differ from filesystem DiffIDs | Compare with `.RootFS.Layers` |
| `docker ps --size` shows unusually large size | Writable edits, copy-up, filesystem backend; logs/volumes have separate metrics | `docker diff`, size inspect, storage assessment |
| User 10001 cannot delete/write files in container | Ownership/mode or mount ownership mismatch | `docker exec id`, `ls -l`, do not `chmod 777` |
| Build fails on `COPY seed.txt` | Wrong build context/`.dockerignore` or file not created yet | Verify source paths, run from the lab directory |
| Container exits right after create/start | Broken CMD/script, missing execute bit, main process exited | `docker ps -a`, `docker logs`, `inspect .State.ExitCode` |
| Lab uses remote Docker Engine, bind mount host path fails | Mount path is resolved on the **daemon host** | `docker context show`, use a non-bind lab if unsure |

### 17.1. Actions that easily destroy evidence

- Running `docker rm -f` immediately when a container crashes can delete the writable layer and lose the ability to read logs through the Engine.
- `docker system prune -a --volumes -f` cleans up many resources across the entire daemon, not just the selected lab image/container.
- `docker commit` on a container containing secrets can push sensitive data into a new image.
- `docker cp` on a directory containing real data can leak secrets onto the operator's workstation.
- `chmod -R 777 /data` to "fix permissions" increases risk and masks the root cause.
- Editing storage backend/UpperDir files directly as host root can corrupt metadata.
- `docker run --privileged -v /:/host` is not a safe way to learn Docker and is completely unnecessary for this lesson's goals.

**Principle:** gather evidence first, confirm ownership, classify image/container/volume/process, choose the smallest action, and verify after the change.

## 18. End-to-End Practice Worksheet: Record Evidence, Not Just Commands

This is a template for learners to fill in during practice. Illustrative placeholders in square brackets must be replaced with results from your **actual lab machine**:

| Milestone | Command or action | What to record and conclude |
| --- | --- | --- |
| M0 | `docker context show` | [context], [daemon], confirm correct lab |
| M1 | `docker build` | [image tag], [image ID], [build success] |
| M2 | `docker image history/inspect` | [layers], [CMD], [USER], [WORKDIR] |
| M3 | `docker create` | [container ID], State=created, PID=0/not running |
| M4 | `docker start` | State=running, main PID appears |
| M5 | `docker top`, `docker exec ps` | [host PID], [container PID 1], child process |
| M6 | `docker logs`, `docker stats` | [stdout ticks], [CPU/MEM], explain difference from disk |
| M7 | `docker diff` before edits | Shows `A /data/counter.txt` and directory metadata |
| M8 | `docker exec` create/modify/delete files | `A note.txt`, `C policy.txt`, `D seed.txt` |
| M9 | Container B `docker run --rm` | Still `seed-v1`, `image-default`, lacks A's note |
| M10 | `docker stop/start` | Container ID and note/policy persist; process restarts from beginning |
| M11 | `docker inspect --size` | [SizeRw/SizeRootFs], do not mis-add logs/volume |
| M12 | `docker rm` | Container/writable layer A gone; image ID remains |
| M13 | Lab named volume | Data in volume persists after the other container is removed |
| M14 | Scoped cleanup | No lab containers/volumes remain; image removed only after verifying owner |

### 18.1. Classifying evidence by persistence

| Question | Answer the learner must prove |
| --- | --- |
| What is **built once**? | Files/config in image layers |
| What is **created per container**? | Container ID, runtime config, writable layer |
| What **does not exist when a container stops**? | Main process and child processes |
| What **remains after stop/start**? | That container's writable layer unless overwritten by the app |
| What **is lost on rm**? | Container metadata and its own writable layer |
| What **is not lost merely by removing the container**? | The image and named volumes remain unless deleted separately |
| What does `docker diff` show? | A/C/D paths in the container filesystem, not full history |
| What does `docker logs` show? | Stdout/stderr via logging driver, distinct from data files in the layer |

### 18.2. Grading rubric

| Criterion | Passing condition |
| --- | --- |
| **Safe scope** | Verified context and owner names; did not touch others' hosts/volumes |
| **Image identity** | Correctly identified image ID, config, layers/history, and distinguished from container ID |
| **Lifecycle** | Explained created/running/exited and PID/main process |
| **Filesystem diff** | Accurately produced and explained A, C, D across the three lab files |
| **Isolation** | Proved container B from the same image does not see A's writes/deletions |
| **Persistence** | Proved writable layer survives stop/start but is lost on rm; volume persists beyond container lifecycle |
| **Metrics** | Did not confuse MEM, SizeRw, virtual image size, volume data, and logs |
| **Troubleshooting** | Collected evidence before cleanup; understands permissions/mounts/storage driver |
| **Cleanup** | Deleted only self-created lab resources; did not run daemon-wide prune |

A lab is considered complete when the learner **answers with evidence and explains the mechanism**, not merely after seeing many log lines or deleting many MBs.

## 19. Advanced Exercises and Self-Assessment Questions

### 19.1. Controlled hands-on exercises

1. Create the three files from section 4; before building, predict whether `/data/policy.txt`, `/app/seed.txt`, and `/data/counter.txt` will exist inside the image.
2. Build the image; use `docker image inspect` to explain the difference between image ID, tag, and `.RootFS.Layers`.
3. Use `docker create` and inspect the `created` state; explain why no worker process appears yet.
4. Run `docker start`, observe `docker top` and `docker exec ... ps`; explain PID 1 versus the host PID.
5. Observe `docker logs` and `/data/counter.txt`; state the difference between stdout logging and file writes.
6. Run `docker diff` before editing. Analyze the cause of `A /data/counter.txt` and the `C` entries for directories.
7. Inside the exact lab container, modify `policy.txt`, add `note.txt`, and delete `seed.txt`. Capture the A/C/D output or a copy with sensitive info redacted.
8. Create another one-off container from the same image and prove `seed-v1` still exists and policy is still `image-default`.
9. Stop and start A again. Check the container ID, host PID, `note.txt`, and counter. Why can counter reset to 1 while note remains?
10. Before removing, compare `docker ps --size`, `docker inspect --size`, and `docker system df -v`. Why can't host disk usage be calculated by summing virtual sizes?
11. Remove A and verify the image remains. If you create a new container with the same name, will its ID and file state match old A?
12. Create a dedicated lab named volume and mount it at `/data`; explain default copy-up and how it differs from `volume-nocopy`.
13. Remove the container using the volume, then create another one-off container to prove `keep.txt` is still stored in the named volume.
14. Use `docker inspect .Mounts` to distinguish bind mounts, named volumes, and writable layer data.
15. If you run `docker build` again after editing `seed.txt` on the host, predict the new image ID and its impact on **previously created** container A.
16. Design a production Dockerfile with a read-only rootfs, a volume for persistent data, and tmpfs for temporary files; explain why the lab did not enable `--read-only`.
17. Describe a scenario requiring `docker cp` for forensic files before `docker rm`, and why `docker commit` is not a database backup method.
18. Draw a diagram of image shared layers + container A/B independent writable layers + volume to explain to someone new to Docker.

### 19.2. Reasoning questions

1. Does `docker build` leave the image's `CMD` process running permanently?
2. How do `docker run` and `docker start` differ in creating a container ID?
3. Can an image ID, container ID, and process PID be the same? Why shouldn't they be conflated?
4. Why does `docker create` have container metadata without a running process yet?
5. Does a stopped container still have a writable layer?
6. Why can `docker logs` contain data that `docker diff` does not report?
7. How does `docker top` differ from `docker exec ps` in terms of namespace perspective?
8. Is `docker stats` memory usage the same as the container's filesystem size?
9. What do the three markers `A`, `C`, and `D` in `docker diff` stand for respectively?
10. Why doesn't `rm /app/seed.txt` inside a container remove the file from the shared image?
11. Why can modifying one byte of a file that already exists in the image increase disk usage by more than one byte?
12. After `docker stop` then `docker start`, why are files in the layer preserved while the shell variable `n` is not?
13. Why don't two containers using the same image share a writable layer?
14. Why does `docker rm` cause the note file to disappear while `docker image inspect` still works?
15. Do `docker container ls -a --size` and `docker system df -v` measure the same type of size?
16. When mounting a named volume at `/data` where `policy.txt` already exists, what can happen on the first run versus subsequent runs?
17. Why does `docker diff` not replace volume backups and not suffice to verify contents?
18. If `docker image ls --digests` shows `<none>` for a local image, does that prove the image is invalid?
19. Does `docker commit` package data inside mounted volumes?
20. Does `docker save` of an image include files you created inside a container's writable layer?
21. How does Docker Desktop's use of a Linux VM affect how `.State.Pid` is interpreted on the host?
22. During a production incident, why must you not run `docker system prune -a --volumes -f` to reclaim disk space before investigating?

## 20. Summary and Official References

### 20.1. Final comparison table

| Key takeaway | Verification command | Accurate conclusion |
| --- | --- | --- |
| Image has base files, config, and read-only layers | `docker image inspect/history` | Building an image **does not** run the worker CMD |
| Container is a separate instance of an image | `docker create` + `docker inspect` | Container ID **differs** from image ID |
| Processes run only when the container starts | `docker start/top/exec ps` | Host PID differs from internal PID namespace |
| Logs are not files in the writable layer | `docker logs` and `docker exec cat` | Docker logging driver and app filesystem are separate |
| File A/C/D per layer | `docker diff` | The image is not altered when a container edits files |
| Restart keeps the same container's writable layer | `stop` → `start` | Process restarts, but note/policy remain |
| Remove discards the writable layer | `docker rm` then new `docker run` | New container sees the original image state |
| Volume keeps data outside the container layer | `docker volume inspect` and remount | Data remains when the old container is removed |
| Memory, disk, and logs are distinct metrics | `stats`, `ps --size`, `inspect --size` | Do not sum virtual sizes as actual host disk usage |
| All operations must stay in scope | `docker context show`, owner labels | Do not prune/delete data outside the lab |

**Conclusion:** A Docker image is a **template with read-only filesystem layers and metadata**; each container is an **independent runtime object** with its own processes, configuration, and writable layer. `docker diff` shows paths added/modified/deleted on that layer; `docker logs` shows process stdout/stderr; `docker top` and `docker stats` give execution/resource visibility. Stop/start **does not remove the writable layer**, whereas removing the container does, and a **named volume** exists on its own lifecycle. Understanding these four layers clearly helps prevent mistakes like "the container is the image," "restarting loses data," and "deleting a file in the container shrank the image."

### 20.2. Official Docker documentation

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): container writable layer and choosing between volumes, bind mounts, and tmpfs.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): image layers, writable layer, copy-on-write, and size/virtual size calculation.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, lifecycle, copy-up on empty volume mount, and obscuring data on mount.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `RUN`, `COPY`, `USER`, `CMD`, `WORKDIR`.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): inspecting image layer/build instruction history.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image ID, metadata, config, and RootFS layers.
- [Docker CLI — docker container create](https://docs.docker.com/reference/cli/docker/container/create/): creating a container without starting it.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): create + start, `--rm`, mounts, and resource limits.
- [Docker CLI — docker container start](https://docs.docker.com/reference/cli/docker/container/start/): starting a created or stopped container while preserving state.
- [Docker CLI — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): `ps -a`, status, and `--size`.
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): `State.Pid`, `Mounts`, `--size`, and Engine metadata.
- [Docker CLI — docker container top](https://docs.docker.com/reference/cli/docker/container/top/): running processes of a container.
- [Docker CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): running an additional process inside a running container.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): retrieving container stdout/stderr logs from the logging backend.
- [Docker CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, I/O, and PID counts.
- [Docker CLI — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): listing A/C/D paths added, changed, or deleted since container creation.
- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): copying files to/from a container.
- [Docker CLI — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): snapshotting changes into an image, excluding mounted volumes.
- [Docker CLI — docker container export](https://docs.docker.com/reference/cli/docker/container/export/): exporting the merged container filesystem; differences from volumes and image history.
- [Docker CLI — docker image save](https://docs.docker.com/reference/cli/docker/image/save/): saving image layers/metadata, excluding container writable layers.
- [Docker CLI — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): disk usage statistics for images, containers, volumes, and build cache.
