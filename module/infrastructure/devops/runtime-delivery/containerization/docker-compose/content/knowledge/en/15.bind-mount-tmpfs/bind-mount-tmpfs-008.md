# Using tmpfs for Temporary Data When Supported

In the **Bind mounts and tmpfs** chapter of the Docker Compose module, not all data generated while a container runs needs to exist on disk. Scratch files, intermediate processing outputs, sockets, temporary files, or short-lived session data have a completely different lifecycle from databases and user-uploaded files. On a Docker Engine running Linux containers, a **tmpfs mount** is an option for providing temporary storage tied to the container lifecycle rather than persistent stack data.

Docker Compose can declare tmpfs for a service, yet you must understand **platform support requirements, memory limits, write permissions, data lifecycle, and security**. Confusing tmpfs with a named volume or bind mount easily causes data loss after `restart`, application crashes from missing files, or configs mistakenly assumed "RAM-only and therefore completely secret" when real environments involve swap, process permissions, and separate secret management.

After this lesson, you will be able to choose properly among **tmpfs**, **named volumes**, **bind mounts**, and a container's writable layer; declare tmpfs in Compose; observe data before/after restart; check Docker Engine support; and incorporate tmpfs into a reproducible dev/integration-testing stack without misusing it for data that must persist long-term.

## 1. What is tmpfs and what problem does it solve?

On Linux, `tmpfs` is a temporary filesystem managed by the kernel. Its data can reside in memory and, depending on host settings, **can be swapped out to storage devices**. Docker lets you mount tmpfs at a path **inside a Linux container**, such as `/run/scratch` or `/tmp`.

Key operational characteristics:

- **Not tied to an arbitrary host directory**: unlike bind mount `./cache:/cache`, tmpfs requires no host path to store contents.
- **Not a persistent named volume**: files in tmpfs are not preserved like volume data across container stops and restarts.
- **Scoped per container**: two containers both mounting tmpfs at `/run/scratch` do not share data; they are **two independent mounts**.
- **Resource-bounded**: temporary files consume memory and can exert pressure on container memory/cgroup limits and the host; never treat tmpfs as infinite.
- **Support boundaries**: Docker tmpfs mounts target **Linux containers**; they are not an equivalent storage feature for Windows containers. On Docker Desktop running Linux containers, tmpfs lives inside the Linux environment Docker manages, and exact behavior depends on backend/version.

Suitable use cases include: scratch directories for unpacking/processing intermediate data, temporary app files, regenerable runtime caches, or short-lived test working directories. **Do not** use tmpfs for primary PostgreSQL data directories, Redis persistence, user uploads that must be retained, mandatory audit logs, or artifacts needed after the container stops.

### Container-bound tmpfs lifecycle

~~~mermaid
flowchart TD
    C["Compose declares tmpfs /run/scratch"] --> S["Container starts running"]
    S --> W["App creates temporary files"]
    W --> R{"What happens next?"}
    R -->|"Container running"| A["Files remain in container's tmpfs"]
    R -->|"Stop / restart / remove"| L["Tmpfs data is not retained"]
    L --> N["Start again / new container"]
    N --> E["App must recreate needed temp files"]
    P["Named volume /data"] --> V["Data can persist across restart and recreate"]
~~~

A common source of confusion: if a startup script **recreates** `/run/scratch/ready.txt` after a restart, seeing that file **does not prove** tmpfs preserved data. To verify ephemerality, create a **manual marker file** outside the startup script and check whether it disappears after a stop/restart.

## 2. Comparing tmpfs, named volumes, bind mounts, and writable layers

| Option | Data source | Typical lifecycle | Shared across containers? | When to use |
| --- | --- | --- | --- | --- |
| **Tmpfs** | Kernel-managed temporary filesystem | Lost when container stops; fresh mount on next run | **Not automatically shared** across containers | Scratch space, non-persistent caches, temp files |
| **Named volume** | Docker Engine-managed storage | Usually kept across `stop`, `restart`, `down`, and container recreation | Can attach to multiple containers if configured and app allows | DB data, persistent state, durable artifacts |
| **Bind mount** | File/dir on host or daemon environment | Data follows host path lifecycle | Can attach same source to multiple containers | Dev source code, config files, host inputs/outputs |
| **Writable layer** | Container's private write layer | Lives with container object; lost when container is removed/recreated | Not shared by default | Minor temp files with no special needs; never for persistent data |

**Tmpfs is not "a named volume stored in RAM."** Named volumes are named, managed, and typically survive container deletion; tmpfs is a temporary mount for **a single container**. Giving two services the same `target` does not turn them into shared storage.

### Compose illustration

~~~yaml
services:
  app:
    image: alpine:3.20
    tmpfs:
      - /run/scratch
    volumes:
      - app_data:/data
      - ./host-input:/mnt/input:ro

volumes:
  app_data: {}
~~~

The three paths inside `app` are completely different:

- `/run/scratch` is **tmpfs**; temporary contents tied to the container.
- `/data` is **named volume** `app_data`; can persist across container replacement.
- `/mnt/input` is a **read-only bind mount** from `./host-input` on the host; host changes can appear inside the container per the platform's file-sharing mechanism.

The `:ro` flag on the bind mount marks only that mount as **non-writable from the container**; it does not make tmpfs or the named volume read-only.

## 3. Support prerequisites before choosing tmpfs

Never assume a Compose file using `tmpfs` behaves identically on every machine. Before putting it into deployment docs or CI, verify these conditions.

### 3.1. Linux or Windows containers?

- **Docker Engine with Linux containers**: tmpfs is supported in compatible Linux environments—either a Linux host or Docker Desktop running Linux containers.
- **Docker Desktop**: check which container type Docker is running and which Linux backend/VM is active. Tmpfs operates inside Docker's Linux environment, not as a native RAM folder on a Windows/macOS host.
- **Windows containers**: do not assume `tmpfs` works like on Linux; if a workflow requires Windows containers, design equivalent temporary storage and verify platform documentation/runtime support.
- **Remote Docker Engine**: mounts are created by the daemon on the **remote machine**. Running `docker compose` from a laptop does not put tmpfs inside the laptop's filesystem environment.
- **Rootless, user namespaces, or restricted sandboxes**: mount, cgroup, memory, and filesystem options may be constrained by the system. Test tmpfs creation directly in the target environment.

Platform verification commands:

~~~bash
docker compose version
docker info
docker context show
~~~

`docker info` reports daemon details including OS/container runtime type; `docker context show` confirms which Engine you control. There is no need to reconfigure your daemon just to finish a lab if your current platform lacks support: in that case, note the limitation and choose a design that works on supported platforms.

### 3.2. Checking Compose compatibility

~~~bash
docker compose config -q
docker compose config
~~~

`config` catches many syntax mistakes or invalid fields **before creating containers**. However, a passing `config` **does not prove** the daemon/kernel can actually mount tmpfs; create the container and verify the mount at runtime.

Some tmpfs options (such as size, mode, and mount flags) depend on Compose/Engine version, syntax form, and OS. For broad compatibility, start with **simple syntax**, test `docker compose config` and `docker compose up`, and add advanced options only after verifying support.

### 3.3. Never use tmpfs to mask insufficient memory

Setting a maximum size on tmpfs does not mean that RAM is pre-allocated or guaranteed available on the host. As the app writes data, the kernel uses memory/swap per host policy; exceeding the tmpfs limit can trigger `No space left on device`; hitting memory/cgroup pressure can trigger OOM-kills or impact sibling services.

Therefore, monitor **temp file sizes**, **container memory usage**, and **host resources** together. In CI running multiple stacks concurrently, each container gets its own tmpfs, and cumulative memory use must be accounted for beforehand.

## 4. Declaring tmpfs in Docker Compose

### 4.1. Short form at the service level

Simple form:

~~~yaml
services:
  app:
    image: alpine:3.20
    tmpfs:
      - /run/scratch
      - /tmp/work
~~~

When creating the container, Docker mounts tmpfs at both separate target points. No top-level project volume declaration is needed for `/run/scratch`; it is **not a named volume**.

The `tmpfs` key signals the intent "this directory is for temporary storage." Still, if the app writes to `/run/scratch`, inspect actual mount permissions and the container user. Tmpfs paths can also obscure pre-existing image contents at that path.

### 4.2. Long form in `volumes`, with size limit

On Docker Compose versions supporting mount long syntax, you can use `type: tmpfs`:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 16777216
~~~

`16777216` is **16 MiB in bytes**. This caps the temporary filesystem's maximum size; it does not pre-allocate 16 MiB of RAM. Besides `size`, some versions/platforms support mode or mount options; check docs for your exact Compose/Engine and test at runtime. Never declare two mounts of different types onto the same `/run/scratch` target within one service.

**The two examples in section 4 are alternatives**, not two snippets to combine in one service.

### 4.3. Permissions, mode, and container user

A service can run under an unprivileged UID:

~~~yaml
services:
  app:
    image: alpine:3.20
    user: "10001:10001"
    tmpfs:
      - /run/scratch
~~~

The `user` line sets process identity, **not guaranteeing** every tmpfs target gets created with an owner/mode writable by that process. If the tmpfs mount has compatible permissions, that UID can create files; if mode/owner is incompatible, it receives `Permission denied`.

Inspect first with `id`, `ls -ldn`, `mount`, or `stat` inside the container, then configure mode/ownership through an appropriate initialization mechanism if needed. `mode` options on tmpfs mounts vary by runtime/Compose support; never set `777` across the entire filesystem just to hide an uninvestigated permission error.

If multiple processes **inside one container** collaborate on the same tmpfs, design owner/group, umask, ACLs, or mount flags appropriately. That still **does not** share tmpfs with any other container.

## 5. Lab: observing tmpfs lose data while named volumes and bind mounts keep it

We build a two-service Compose stack running Alpine Linux:

- **`app`** writes a startup marker into `/run/scratch` (**tmpfs**), maintains a state file in `/data` (**named volume**), and reads an input file from `/mnt/input` (**read-only bind mount**). It includes a healthcheck verifying those paths are prepared.
- **`observer`** also mounts tmpfs at the **exact same `/run/scratch` path**, yet as a **separate, independent** mount. It shares a network with `app` so you clearly see that "same network/same path" still does not mean "same filesystem."
- Compose creates network `labnet` so both containers resolve service names; no ports are published because the lab runs probes via `docker compose exec`.

### 5.1. Prerequisites and file layout

Requires Docker Engine running Linux containers and Docker Compose CLI v2. On Windows/macOS, switch Docker Desktop to Linux containers or use an equivalent tmpfs-capable environment.

Create the lab directory:

~~~text
compose-tmpfs-lab/
├── compose.yaml
└── host-input/
    └── notice.txt
~~~

Create `host-input/notice.txt` containing:

~~~text
Host input survives container restart.
~~~

You can create the directory/file in an editor. In Bash:

~~~bash
mkdir -p host-input
printf '%s\n' 'Host input survives container restart.' > host-input/notice.txt
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force host-input
Set-Content -Path host-input/notice.txt -Value "Host input survives container restart."
~~~

Run these commands only **inside the lab directory you created**. Do not write test files into directories containing important data.

### 5.2. Complete `compose.yaml`

~~~yaml
name: tmpfs-lab

services:
  app:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-lab}"
    command:
      - sh
      - -ec
      - |
        echo "boot marker from current start" > /run/scratch/boot.marker
        if [ ! -f /data/persist.marker ]; then
          echo "persistent marker" > /data/persist.marker
        fi
        exec tail -f /dev/null
    tmpfs:
      - /run/scratch
    volumes:
      - app_data:/data
      - ./host-input:/mnt/input:ro
    networks:
      - labnet
    healthcheck:
      test:
        - CMD-SHELL
        - "test -f /run/scratch/boot.marker && test -f /data/persist.marker && test -r /mnt/input/notice.txt"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  observer:
    image: alpine:3.20
    command: ["sh", "-c", "exec tail -f /dev/null"]
    tmpfs:
      - /run/scratch
    networks:
      - labnet

networks:
  labnet: {}

volumes:
  app_data: {}
~~~

**Why this design was chosen:**

| Component | Intent |
| --- | --- |
| `name: tmpfs-lab` | Makes the project's containers, network, and named volume easy to identify. |
| `app.tmpfs: /run/scratch` | Stores data needed only while the container is running. |
| `app.volumes: app_data:/data` | Preserves marker persistently across container restarts/recreates. |
| `./host-input:/mnt/input:ro` | Supplies read-only input data from the host. |
| `observer.tmpfs: /run/scratch` | Proves identical paths in two containers are still two separate tmpfs mounts. |
| `APP_MODE` | Illustrates Compose environment variables; does not dictate mount lifecycle. |
| `labnet` | Places both containers on a shared network; **does not** make tmpfs a shared filesystem. |
| `healthcheck` | Verifies `app` created expected files; not a security test or persistence proof. |

Both Alpine services run as root in this lab to keep focus on **storage lifecycles** without needing named-volume ownership init. In real apps, use unprivileged UID/GIDs and test per-mount write permissions instead of leaving root by habit.

**Why no `ports`?** Neither container serves HTTP to the host; publishing ports does not help inspect tmpfs. If adding a real web service, manage ports, networks, healthchecks, and environment variables per that system's requirements.

### 5.3. Validate configuration and start up

Run inside `compose-tmpfs-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps -a
~~~

`config -q` validates basic configuration. `config` displays interpolated mounts and settings; it **does not create tmpfs**. `up -d --wait` creates/starts both containers and waits for running/healthy status per the healthcheck. If your Compose version lacks `--wait`, run `docker compose up -d` and check `ps`/`logs`.

Expected results:

- `app` is running and its healthcheck turns healthy after the command creates `boot.marker`/`persist.marker`.
- `observer` is running; it does not automatically have `app`'s `boot.marker`.
- Named volume `tmpfs-lab_app_data` and network `tmpfs-lab_labnet` are normally created unless project name is overridden or otherwise configured.
- Host folder `host-input` stays on the host and is bind-mounted into `app`'s `/mnt/input`.

If `app` is unhealthy, inspect `docker compose logs app` and verify the bind mount source existed before starting.

## 6. Experiment A: verifying filesystem type and all three data stores

### 6.1. Confirm tmpfs is genuinely mounted

~~~bash
docker compose exec app sh -c 'id; mount | grep "/run/scratch"; df -h /run/scratch'
docker compose exec app sh -c 'ls -ld /run/scratch /data /mnt/input'
docker compose exec app sh -c 'cat /run/scratch/boot.marker; cat /data/persist.marker; cat /mnt/input/notice.txt'
~~~

In tmpfs-supporting environments, `mount` normally prints a `tmpfs` entry at `/run/scratch`, and `df -h` shows the filesystem and its capacity. `df` does not replace memory/cgroup monitoring: it primarily shows filesystem capacity, not overall RAM/swap pressure.

The `cat` commands read three locations:

1. `/run/scratch/boot.marker` on tmpfs, created by `app`'s command on every start.
2. `/data/persist.marker` on the named volume, created only if absent.
3. `/mnt/input/notice.txt`, the host file bind-mounted read-only into the container.

You can inspect mounts without modifying data:

~~~bash
docker compose ps -q app
docker volume ls --filter "label=com.docker.compose.project=tmpfs-lab"
docker network ls --filter "label=com.docker.compose.project=tmpfs-lab"
~~~

Use the real container ID from the first command to run `docker container inspect <APP_CONTAINER_ID>`. In the output, inspect `HostConfig.Tmpfs` (for matching tmpfs syntax), `Mounts`, and Engine-reported mount fields; exact representation varies by syntax and Engine version. For named volumes/bind mounts, fields like `Type`, `Source`, `Destination`, and `RW` pinpoint where data lives.

### 6.2. Test writing to tmpfs

~~~bash
docker compose exec app sh -c 'echo "temporary data" > /run/scratch/manual.marker'
docker compose exec app sh -c 'cat /run/scratch/manual.marker'
~~~

The write succeeds because the lab runs as root and tmpfs is mounted writable. Note that `manual.marker` is **not in the startup script**, making it a reliable marker to observe across restarts.

### 6.3. Test the read-only bind mount

~~~bash
docker compose exec app sh -c 'cat /mnt/input/notice.txt'
docker compose exec app sh -c 'echo "should fail" > /mnt/input/blocked.txt'
~~~

The read succeeds; the second write **is expected to fail** with an error like `Read-only file system`. This intentionally demonstrates mount mode—not a reason to run `chmod 777` on the host directory.

If writing to a bind mount is genuinely required, configure an `rw` mount and evaluate host permissions/UID/GID. In this lab, the input file is read-only so `:ro` is the right setting.

## 7. Experiment B: tmpfs is not shared across containers

Both `app` and `observer` mount **`/run/scratch`**. Check a file that exists only in `app`:

~~~bash
docker compose exec app sh -c 'test -f /run/scratch/manual.marker && echo "app has marker"'
docker compose exec observer sh -c 'if [ -e /run/scratch/manual.marker ]; then echo "unexpected shared marker"; else echo "observer has no marker"; fi'
~~~

Expected output:

~~~text
app has marker
observer has no marker
~~~

Create data in `observer`'s tmpfs:

~~~bash
docker compose exec observer sh -c 'echo "observer only" > /run/scratch/observer.marker'
docker compose exec observer sh -c 'cat /run/scratch/observer.marker'
docker compose exec app sh -c 'if [ -e /run/scratch/observer.marker ]; then echo shared; else echo isolated; fi'
~~~

The final output is expected to be `isolated`.

**Why?** Docker creates **two distinct tmpfs mounts**. Matching path names only mean each container has a directory at that same path. Sharing network `labnet` enables container-to-container network/DNS communication; it **does not create a shared filesystem**.

If multiple containers truly must read/write shared data, consider a named volume, bind mount, or shared storage service with proper access controls and synchronization. **Do not switch to tmpfs** just for speed when the actual requirement is sharing persistent state.

## 8. Experiment C: restart clears temp files while volumes remain

After experiments A/B, run:

~~~bash
docker compose restart app
docker compose ps -a
~~~

The `app` container stops and starts again. Data from the old tmpfs is not preserved; Docker mounts a fresh temporary filesystem for the next run. The startup script recreates `boot.marker`. Verify:

~~~bash
docker compose exec app sh -c 'if [ -e /run/scratch/manual.marker ]; then echo "unexpected: still here"; else echo "tmpfs marker disappeared"; fi'
docker compose exec app sh -c 'test -f /run/scratch/boot.marker && echo "boot marker recreated"'
docker compose exec app sh -c 'test -f /data/persist.marker && echo "volume marker persisted"'
docker compose exec app sh -c 'cat /mnt/input/notice.txt'
~~~

Expected:

~~~text
tmpfs marker disappeared
boot marker recreated
volume marker persisted
Host input survives container restart.
~~~

This is the core lesson:

- `manual.marker` was created manually **inside tmpfs**, so it disappeared after restart.
- `boot.marker` reappeared because the **application startup script recreated it**, not because tmpfs retained data.
- `persist.marker` survived because it resides in a **named volume**.
- `notice.txt` survived because it belongs to a **host-backed bind mount**.

If a container crashes unexpectedly or gets OOM-killed and auto-restarts, you also **cannot rely on tmpfs to recover state**. Application design must tolerate an empty temporary directory on process startup.

### Comparing `restart` vs. container-recreating `up`

`docker compose restart app` restarts the **existing container**, yet tmpfs remains temporary and is not preserved. When image/config changes cause `docker compose up -d` to recreate the container, the old container's tmpfs is also gone, whereas named volumes can reattach.

Thus, the "temporary file" lifecycle differs from the "container ID object" lifecycle. Never assume "if the container ID stays the same, tmpfs data stays intact."

## 9. Experiment D: `down` preserves named volumes, not tmpfs

Create one more marker in tmpfs and one in the named volume:

~~~bash
docker compose exec app sh -c 'echo "throw away" > /run/scratch/before-down.marker'
docker compose exec app sh -c 'echo "keep me" > /data/after-down.marker'
docker compose down
~~~

`down` removes the project's containers and networks. With this lab setup:

- Tmpfs data at `/run/scratch` is gone because the container stopped and was removed.
- Named volume `tmpfs-lab_app_data` **is normally preserved** because `down` does not delete named volumes by default.
- Host directory/file `host-input/notice.txt` remains on the host because bind mounts do not transfer host source ownership to Compose.

Bring it back up:

~~~bash
docker compose up -d --wait
docker compose exec app sh -c 'test -f /data/after-down.marker && echo "named volume kept"'
docker compose exec app sh -c 'if [ -e /run/scratch/before-down.marker ]; then echo unexpected; else echo "tmpfs reset"; fi'
~~~

Expected output is `named volume kept` and `tmpfs reset`. If you change the project or volume name, Compose may use a different named volume even though the old one still exists on the Engine. Always check actual project/volume names before concluding data was lost.

**Data loss warning:** `docker compose down --volumes` also deletes declared named volumes and associated anonymous volumes. Use it only when certain no data needs keeping or after backing up. It is not required to clear tmpfs: **tmpfs is already cleared when the container stops/is removed**.

## 10. Choosing size limits and monitoring memory pressure

For applications handling many temporary files, an unbounded config can create resource pressure. Using mount long syntax with `tmpfs.size` caps temporary capacity:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 16777216
~~~

With a 16 MiB cap, writes exceeding remaining capacity can fail with `No space left on device`. That error **does not necessarily mean the host's persistent disk is full**. Unlike `Permission denied`, running `chown`/`chmod` will not give tmpfs more space.

Inspection commands in the lab (after switching to the sized mount syntax and recreating the container if testing):

~~~bash
docker compose exec app df -h /run/scratch
docker compose exec app du -sh /run/scratch
docker stats
~~~

`df -h` shows filesystem capacity; `du -sh` estimates current directory file usage; `docker stats` tracks container resource metrics. How memory is accounted for and reported depends on cgroup/runtime, so never rely on a single `df` figure in place of comprehensive memory monitoring.

### Testing a full tmpfs safely

Never write huge files in environments with real data. In an **isolated lab** configured with a small size where you want to observe the error, use a standard utility to create a modest test file and then delete it; remember `size` must be supported by the daemon.

Example creating an ~8 MiB file in a tmpfs capped higher than that:

~~~bash
docker compose exec app sh -c 'dd if=/dev/zero of=/run/scratch/sample.bin bs=1M count=8'
docker compose exec app df -h /run/scratch
docker compose exec app rm -f /run/scratch/sample.bin
~~~

This strictly illustrates resource consumption. Do not raise `count` to dangerous levels, especially on CI runners with low memory limits. If tmpfs fills up, reduce temp data, stream data instead of buffering to files, delete files after use, or raise limits thoughtfully—**do not** leave size unbounded by reflex.

### Does tmpfs strictly stay in physical RAM only?

Do not phrase it that way. On Linux, tmpfs can use swap depending on host policy; if sensitive data must never reach storage devices, evaluate kernel/swap configuration, host security, encryption, and organizational policy as well. Tmpfs alone does not guarantee "impossible to ever hit disk under any condition."

## 11. Permissions, read-only root filesystems, and special mounts

### 11.1. Tmpfs has real filesystem permissions

A tmpfs directory still has owner UID/GID, mode, and access controls like any Linux filesystem. If an app runs with `user: "10001:10001"`, test writing as **that exact user** rather than running `docker compose exec -u root ...` and assuming everything works.

The test below applies only to writable mounts with compatible permissions:

~~~bash
docker compose exec app sh -c 'id; ls -ldn /run/scratch; touch /run/scratch/write-check'
~~~

If the container uses an unprivileged user and the probe fails, inspect mode/owner and mount options before altering permissions. Setting mode via Compose/Engine can vary by platform, so do not rely solely on YAML when security requirements are strict.

### 11.2. Combining with a read-only root filesystem

A pattern used in write-restricted environments:

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /tmp
      - /run/app
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
~~~

`read_only: true` blocks writes to the container's **root filesystem**, while separate mounts retain permissions as declared. Here temp files live in `/tmp`/`/run/app`, and persistent data lives in named volume `/var/lib/app`.

This is an **architectural pattern**, not a complete Compose file for a specific image. Real apps may need writes to other paths, sockets, or encounter incompatible UID/GIDs on mounts. Inventory write requirements and test thoroughly before enabling a read-only root filesystem in production.

### 11.3. `/dev/shm` is not interchangeable with every tmpfs

Docker typically provides `/dev/shm` for container shared memory and allows sizing it via `shm_size` when an image/app requires it. However:

- `/dev/shm` serves a specific purpose for shared-memory APIs.
- `tmpfs: /run/scratch` is a temporary mount at an app-chosen path.
- Increasing `shm_size` does not raise limits on other tmpfs mounts.
- Two services cannot share filesystem data just by both naming `/dev/shm` or `/run/scratch`; design an explicit sharing mechanism instead.

Do not adjust `shm_size` to fix "tmpfs `/run/scratch` out of space"—the two filesystems do not share a quota.

## 12. Should tmpfs be used to store secrets?

Some applications create temporary files containing sensitive data, such as decrypted data during a processing step. Using tmpfs for that temporary path **can avoid writing ordinary files to persistent storage**, yet **does not turn tmpfs into a secret manager**:

- The kernel may swap data depending on host policy.
- Authorized processes in the same container or on the host can still read files.
- Logs, crash dumps, copies at other paths, or values passed via environment variables can still leak secrets.
- Tmpfs vanishes when the container stops; the app must have a way to re-obtain needed credentials.
- Two containers do not share tmpfs contents, so never use one service's tmpfs as a "shared secret store" for another service.

Docker Compose offers `secrets` to **deliver secret files to authorized services**, for example:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is a short example of **runtime secrets**, not a variant of the tmpfs lab. With local Docker Compose, file-based secrets are delivered via Engine/Compose mount mechanics; **do not assume every Compose secret is an encrypted tmpfs**. Source files still require protection and must never be committed to Git; encryption/secret-store policies depend on the deployment environment.

When handling sensitive temporary files, combine: a secret manager, least-privilege scoping, file permissions, cleanup procedures, log suppression, swap settings, and host policies. Never pick tmpfs merely as a substitute for an unanalyzed security requirement.

## 13. Common tmpfs issues in Compose

Diagnose in order: **Compose model → container/daemon type → actual mount → permissions and resources → app lifecycle**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 app
docker compose exec app sh -c 'id; mount | grep "/run/scratch"; df -h /run/scratch'
docker compose exec app sh -c 'ls -ldn /run/scratch /data /mnt/input'
docker volume ls --filter "label=com.docker.compose.project=tmpfs-lab"
~~~

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| Docker errors creating tmpfs mount | Windows container, unsupported daemon/kernel, or unsupported option | Check `docker info`, Docker context, Engine/Compose versions; use supported Linux env or another design. |
| `docker compose config` passes yet `up` fails | Parser accepts YAML yet runtime cannot mount | Read container creation logs and Engine error; simplify to basic tmpfs syntax. |
| Temp file disappears after `restart` | **Expected tmpfs behavior** | Recreate caches/temp files at start; move data needing retention to named volume/bind. |
| `observer` does not see `app`'s file at same path | Two tmpfs mounts are independent | Use an explicit sharing mechanism if data truly must be shared. |
| Data "lost" after `down` | Files were written to tmpfs instead of persistent volume | Inspect `mount`/`inspect` and fix the app's storage path. |
| `Permission denied` writing to tmpfs | Incompatible UID/GID or mode/mount flags | Check `id`, `ls -ldn`, parent directory permissions; configure controlled permissions. |
| `Read-only file system` at `/mnt/input` | Bind mount declared `:ro` | Intended lab result; never write to read-only inputs. |
| `No space left on device` in `/run/scratch` | Tmpfs hit capacity or inode limit | Check `df -h`/`df -i`, temp data volume; clean files and evaluate `size`. |
| Container OOM-killed while processing temp files | Memory/cgroup/host pressure | Check `docker stats`, memory limits, and daemon logs; reduce temp memory footprint. |
| `df` prints unexpected size vs host RAM | Tmpfs sizing logic differs across Engines/VMs/cgroups | Check actual mount size and Docker Desktop/remote daemon environment. |
| Tmpfs obscures pre-existing image files | Mount attached over path holding image contents | Pick another target or copy/initialize needed contents at start. |
| `down --volumes` wiped DB data | Deleted named volumes, not just tmpfs | Restore backups; avoid destructive cleanup commands when unnecessary. |
| Container healthy yet app fails writing files | Healthcheck does not probe the actual write path | Expand checks appropriately, verify UID, inspect logs. |
| CI passes on Linux yet fails on Windows containers | Tmpfs support differs across OS targets | Separate configs by OS/target runtime; do not assume universal portability. |

### Decision workflow for using tmpfs

1. **Can the data safely disappear as soon as the container stops?** If not, choose an appropriate named volume/bind/object storage.
2. **Must the data be shared across containers?** If yes, per-container tmpfs is insufficient.
3. **Does the exact Docker Engine/Compose in your environment support Linux tmpfs?** If unsure, test `config` and an actual mount.
4. **Can data grow large or unpredictably?** Set limits, monitor memory, and handle full-filesystem errors.
5. **Does the app have write permissions and recreate temp files cleanly?** Check UID/GID, mode, and startup/recovery behavior.
6. **Are there security/secret requirements?** Evaluate swap, host access, logs, secrets mechanisms, and encryption; tmpfs alone does not guarantee all of them.
7. **Is backup/restore required?** Tmpfs is not backup-friendly storage; place artifacts needing retention in durable storage.

## 14. Practice exercises and self-assessment

**Exercise 1 — Classify storage.** For these data types: JSON parse cache, intermediate compiler outputs, PostgreSQL database, user-uploaded files, runtime secrets, and read-only config files—choose tmpfs/named volume/bind/secret and explain by **lifecycle, sharing, security, and support**.

**Exercise 2 — Inspect mounts.** Start `tmpfs-lab`, run `docker compose config` and `up -d --wait`. Use `mount`/`df -h` inside `app` to prove `/run/scratch` is tmpfs. Inspect `docker volume ls` and `docker container inspect` to distinguish named volumes/bind mounts from tmpfs.

**Exercise 3 — Test restart.** Create `/run/scratch/manual.marker` and `/data/manual.marker` from `app`. After `docker compose restart app`, predict which files survive and explain why `boot.marker` can reappear.

**Exercise 4 — Test sharing.** Both `app` and `observer` use `/run/scratch`. Write a test proving a file created in `app`'s tmpfs does not appear in `observer`. Does sharing `labnet` change the result?

**Exercise 5 — Test read-only bind.** Read `/mnt/input/notice.txt` and then try creating `/mnt/input/new.txt` from `app`. Predict the error and explain why running `chmod 777` inside the container is not the right fix for `:ro` mounts.

**Exercise 6 — Set size limit.** Switch `/run/scratch` to long syntax `type: tmpfs` with `size: 16777216`, apply with `up`, and inspect `df -h`. Why does setting a size limit not mean 16 MiB of RAM is pre-allocated? What error occurs when full?

**Exercise 7 — Unprivileged user.** Suppose the service switches to UID:GID `10001:10001`. Use `id`/`ls -ldn` and a write probe to determine whether tmpfs and the named volume are writable. Why is adding `user:` alone not enough?

**Exercise 8 — Data lifecycles.** Run `down` then `up`. Compare `/run/scratch`, `/data`, and `/mnt/input`. Why does `down --volumes` risk losing named volume data while being unnecessary to clear tmpfs?

**Exercise 9 — Platform support.** A CI pipeline has both Linux runners and Windows-container runners. Describe how to detect tmpfs support, how to provide a fallback for temporary data when unsupported, and the constraints of Docker Desktop or remote daemons.

**Exercise 10 — Security.** A team proposes placing the DB password inside the app container's tmpfs and calling it an "encrypted secret." Point out the flawed assumptions and propose Compose secrets/secret managers, least-privilege read access, and swap/log controls.

**Exercise 11 — Investigating OOM.** A service processing large temp files in `/run/scratch` restarts due to OOM. Distinguish tmpfs size limits, container RAM limits, `df` status, and `docker stats`; state how to shrink temporary data and ensure clean recovery after restart.

**Pass criteria:** You understand tmpfs as a Linux-container-specific temporary mount, distinguish it from named volumes/bind mounts, choose storage by data lifecycle, create and inspect tmpfs via Compose/Engine, prove data loss across restarts, evaluate memory limits/write permissions/security, and handle unsupported platforms properly.

## Key takeaways

**Tmpfs is appropriate when data only needs to exist while the container runs, can be regenerated, and the Docker environment genuinely supports Linux tmpfs.** Declare it via `services.<service>.tmpfs` or `type: tmpfs` mounts when extra options are needed; verify at runtime rather than just reading YAML. After `stop`/`restart`/`down`, tmpfs data is not kept; named volumes and bind mounts follow different lifecycles. Tmpfs is isolated per container, can consume memory/swap, and is subject to filesystem limits/permissions; it is **neither a shared named volume nor a secrets management mechanism**. In durable Compose stacks, keep critical data in proper persistent storage, manage networks/volumes/healthchecks explicitly, and use tmpfs intentionally for truly temporary data.
