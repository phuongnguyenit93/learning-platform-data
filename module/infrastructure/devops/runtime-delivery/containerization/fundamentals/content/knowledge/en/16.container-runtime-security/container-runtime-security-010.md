# Read-Only Root Filesystems and Dedicated Writable Points

In the **Container Runtime Security and Privilege Reduction** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. An important hardening measure is running a container with a read-only root filesystem, and then explicitly providing only the locations where the application genuinely needs to write.

When the root filesystem is read-only, processes cannot arbitrarily modify files in the container's base filesystem. Necessary write points such as business data, temporary files, runtime sockets, caches, or uploads are provided via volumes, bind mounts, or `tmpfs`. This organization reduces an attacker's ability to alter binaries, change configs, install persistence, or write files into unexpected directories after exploiting an application.

A read-only root filesystem does not mean the entire filesystem visible to the container is read-only. A volume mounted in writable mode can still accept writes; `tmpfs` still receives temporary data; bind mounts are also writable unless configured as read-only. Therefore, you must inventory intentional write points, attach the appropriate mount type, and verify permissions for the user running the application.

## 1. What Does a Container's Root Filesystem Contain?

Images are built from filesystem layers. When creating a container, the runtime combines the image layers with a container-specific filesystem layer and any runtime-configured mounts. In default mode, processes can usually write to the container's writable layer. When a read-only root filesystem is enabled, the runtime mounts the container's root filesystem in read-only mode.

You can visualize it as:

~~~text
Container filesystem view
├── /usr                 image files, read-only
├── /bin                 image files, read-only
├── /etc                 image files, read-only (except dedicated mounts)
├── /opt/app             application binaries, read-only
├── /var/lib/app         named volume, writable if granted
├── /tmp                 tmpfs, writable and temporary
├── /run/app             tmpfs, writable and temporary
└── /etc/app             config bind mount, typically read-only
~~~

The root filesystem is the base layer containing paths such as `/usr`, `/etc`, `/opt`, and other image directories. A mount attached at a path obscures the underlying contents at that mount point. Consequently, volumes or `tmpfs` remain writable even when the root filesystem is set to read-only.

~~~mermaid
flowchart TD
    A[Image filesystem] --> B[Container root filesystem]
    B --> C[Read-only mount]
    C --> D[/usr, /etc, /opt/app: read-only]
    C --> E[/var/lib/app: dedicated volume]
    C --> F[/tmp and /run/app: dedicated tmpfs]
    C --> G[/etc/app: read-only bind mount]
    E --> H[Data needing long-term persistence]
    F --> I[Temporary data scoped to container lifecycle]
    G --> J[Externally managed configuration]
~~~

A read-only root filesystem shrinks the area a process can alter, but does not automatically protect data on mounts granted write access. If the application is exploited, an attacker can still modify or delete data inside writable mounts accessible to the process.

## 2. Why Enable a Read-Only Root Filesystem?

In a standard container, an attacker who compromises a process may try to write files to the writable layer: replacing binaries, modifying scripts, creating config files, installing tools, or storing payloads to survive certain operational actions. If the root filesystem is read-only, many of these write operations fail.

Key benefits:

- **Reduces persistence in the root filesystem:** compromised processes cannot easily write binaries or scripts into `/usr`, `/bin`, `/opt`, or locations without writable mounts.
- **Reduces unexpected modifications:** the application can only write to designed paths.
- **Clarifies data boundaries:** configuration, persistent data, and temporary data are separated from the image.
- **Supports container recreation:** application state lives in intentional volumes or data services.
- **Surfaces hidden application assumptions:** write errors against rootfs pinpoint runtime directories that should be provisioned explicitly.

Read-only rootfs is one hardening layer. It does not replace non-root execution, minimal capabilities, seccomp, AppArmor/SELinux, network policies, resource limits, or image/kernel patching.

## 3. Classifying Application Write Points

Before enabling read-only mode, identify every path the application may write to. They can be grouped into categories:

| Data Category | Example Paths | Typically Suitable Mount Type | Lifecycle |
| --- | --- | --- | --- |
| Persistent business data | `/var/lib/app`, database data directory, uploads | Named volume or external storage | Must survive recreation |
| Temporary data | `/tmp`, `/var/tmp`, extracted files | `tmpfs` | Can be lost when container stops |
| Runtime state | `/run/app`, PID files, Unix sockets | `tmpfs` or volume depending on need | Usually needed only while process runs |
| Reconstructible cache | `/var/cache/app`, package/runtime caches | `tmpfs` or cache volume | Can be cleared and rebuilt |
| Logs | stdout/stderr or `/var/log/app` | Logging driver or volume | Per log retention policy |
| Configuration | `/etc/app`, certificates, config files | Read-only bind mount/secret | Managed outside the image |
| File uploads | `/srv/app/uploads` | Named volume or object storage | Must survive deployments |
| PID and lock files | `/run/app/app.pid`, lock files | `tmpfs` | Not needed after process exits |

Not every directory named `cache` can be safely discarded; some applications store important state in caches. Read application documentation and observe actual runtime behavior before choosing mount types.

### Paths Commonly Requiring Attention

- `/tmp`: temporary files, temporary sockets, or files created during request handling.
- `/var/tmp`: temporary data that may persist longer than `/tmp` by system convention; in containers, verify whether the application relies on those semantics.
- `/run` and `/var/run`: PID files, Unix sockets, and runtime state; `/var/run` is often a symlink to `/run`.
- `/var/cache`: application or library caches.
- `/var/log`: log files if the application does not log to stdout/stderr.
- `$HOME`: caches, user configs, history, or library runtime files.
- `/dev/shm`: shared memory; Docker usually provides a dedicated `tmpfs`, adjustable with `--shm-size`.

For Java applications, `java.io.tmpdir` usually points to `/tmp`. Some native libraries or tools may extract files into the temp directory; test compatibility if `/tmp` is mounted with `noexec`. Node.js, Python, .NET, or Go applications may also write caches, temp files, or runtime state based on their own settings.

## 4. Choosing the Right Mount Type for Each Write Point

Three mount types are commonly used to provide write points:

### Named Volume

Named volumes suit data that must persist across container deletion and recreation. Docker manages the volume lifecycle independently of the container.

~~~bash
docker volume create app-data

docker run -d \
  --name app \
  --read-only \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  example/app:1.0
~~~

The root filesystem is read-only, while `/var/lib/app` can write to the `app-data` volume subject to filesystem permissions. When the container is removed and recreated with the same volume, the data remains.

Named volumes are not automatically backed up or encrypted. Put appropriate backup, access control, and retention policies in place.

### tmpfs

`tmpfs` creates a temporary in-memory filesystem for paths requiring writes that do not need to persist across the container's lifecycle.

~~~bash
docker run -d \
  --name app \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777 \
  --tmpfs /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750 \
  example/app:1.0
~~~

In this example:

- `/tmp` gets a `tmpfs` capped at 64 MiB with mode `1777`.
- `/run/app` gets a `tmpfs` capped at 16 MiB, owner UID/GID 10001, and mode `0750`.
- `noexec`, `nosuid`, and `nodev` restrict certain uses of the mount.
- `tmpfs` contents are lost when the mount/container ends.

`tmpfs` capacity consumes memory and can be subject to memory cgroups and swap policies. `size` is a maximum limit, not necessarily pre-allocated upfront. Do not set overly large sizes without accounting for them in the host's memory budget.

The `noexec` option can break applications that extract and execute helper binaries from a temporary directory. Enable it only after testing. `nosuid` and `nodev` should also be evaluated against application requirements.

### Bind Mount

Bind mounts use a specific path on the host. They suit configurations, certificates, or data managed by external systems.

Mount configurations in read-only mode:

~~~bash
docker run -d \
  --name app \
  --read-only \
  --mount type=bind,src="$(pwd)/config",dst=/etc/app,readonly \
  example/app:1.0
~~~

The container can read config files, but cannot modify the source directory via this mount. Writable bind mounts can be used for data exchanged with the host, though they increase coupling and require controlling owner, permissions, SELinux labels, and source paths.

### Selection Table

| Need | Suitable Choice | Reason |
| --- | --- | --- |
| Database or user data | Named volume or dedicated storage | Needs to persist independently of the container |
| Per-request temp files | `tmpfs` | No need to keep after container lifecycle |
| Runtime PID/socket | `tmpfs` at `/run/...` | State only needed while process runs |
| Operator-managed config | Read-only bind mount or secret mount | Container only needs read access |
| Logs | stdout/stderr and logging driver | Decouples logs from container filesystem |
| Reconstructible cache | `tmpfs` or cache volume | Choose based on size and rebuild cost |
| Large file uploads | Named volume or object storage | Needs clear capacity and retention policy |

## 5. Enabling Read-Only Root Filesystem via Docker CLI

Docker supports `--read-only` at container creation:

~~~bash
docker run -d \
  --name web \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777 \
  --mount type=volume,src=web-data,dst=/var/lib/web \
  --mount type=bind,src="$(pwd)/config",dst=/etc/web,readonly \
  --publish 127.0.0.1:8080:8080 \
  example/web:1.0
~~~

This command assumes:

- The `web-data` volume already exists or Docker can create it per the mount configuration.
- The `config` directory exists on the host.
- The application runs under UID/GID 10001 and listens on port 8080.
- The application only needs to write to `/tmp` and `/var/lib/web`.
- Configs in `/etc/web` only need read access.

If the application needs to write to `/run`, `/var/cache`, or `$HOME`, provide matching mounts. Do not disable `--read-only` just to bypass a `Read-only file system` error; identify which path needs writes and choose the right mount type.

Create the volume beforehand if you want explicit management:

~~~bash
docker volume create web-data
~~~

Inspect configuration after creation:

~~~bash
docker inspect web --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect web --format '{{json .Mounts}}'
~~~

`ReadonlyRootfs` must be `true`; the mount list shows which targets are writable or read-only as configured.

## 6. Configuring in Docker Compose

Compose supports the `read_only` attribute on a service, alongside `tmpfs` and `volumes` to provide dedicated write points.

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"

volumes:
  app-data:
~~~

In this configuration:

- `read_only: true` places the service's root filesystem in read-only mode.
- `tmpfs` provides temporary write space for `/tmp` and `/run/app`.
- Named volume `app-data` persists data at `/var/lib/app`.
- Bind mount `./config` allows read-only access.
- `cap_drop: ALL` and `no-new-privileges` are additional hardening layers that must be tested for application compatibility.

`tmpfs` syntax and mount options depend on the platform/runtime. Validate the Compose file with `docker compose config` and test launching in the actual deployment environment.

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
~~~

If a service has multiple write points, declare dedicated mounts for each path rather than granting broad write access to `/var` or `/home`.

## 7. Preparing Write Permissions for a Non-Root User

A read-only rootfs is commonly deployed alongside a non-root user. In that setup, not only must the mount be writable, the process's UID/GID must also have permission to write to the mount.

Example Dockerfile:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app \
    && mkdir -p /var/lib/app /run/app \
    && chown -R 10001:10001 /var/lib/app /run/app \
    && chmod 1777 /tmp

WORKDIR /opt/app
COPY --chown=10001:10001 app /opt/app/app

USER 10001:10001
ENTRYPOINT ["/opt/app/app"]
~~~

The application runs under UID/GID 10001. However, when mounting a volume onto `/var/lib/app`, the actual volume's permissions determine whether the process can write. With an empty named volume, Docker can initialize contents from the image's mount point via copy-up behavior; if the volume already has data, the volume's existing permissions are preserved.

If the volume is pre-created or provisioned from external storage, prepare appropriate ownership beforehand. You can use an init job or storage administration operation to set permissions before the application runs. Avoid running the application as root just to fix permissions on every startup.

### Checking UID/GID and Permissions

~~~bash
docker exec api id
docker exec api ls -ldn /var/lib/app /run/app /tmp
docker exec api sh -c 'touch /var/lib/app/write-test'
~~~

If the image lacks a shell or `id`, `ls`, `touch`, use a controlled helper container attached to the same volume or host diagnostic tools.

### Rootless and User Namespaces

With rootless Docker or user namespace remapping, UIDs/GIDs inside the container can map to different IDs on the host. Bind mounts are especially sensitive to this mapping. Check permissions from the container process's perspective and actual host permissions; do not assume UID 10001 inside the container is always UID 10001 on the host.

## 8. Designing Write Points for Different Application Types

### Stateless APIs

Stateless APIs generally do not need to store business state in the rootfs. You can:

- Set the rootfs to read-only.
- Use `tmpfs` for `/tmp` and `/run/app`.
- Log to stdout/stderr.
- Store uploads or persistent data in object storage or dedicated volumes.
- Mount configs and certificates in read-only mode.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
~~~

If the application writes caches or uploaded files, provide a dedicated location or offload to external storage.

### Databases

Databases must write to a data directory and may also need WAL, transaction logs, sockets, or temporary files. PostgreSQL example:

~~~yaml
services:
  db:
    image: postgres:16
    read_only: true
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=128m
      - /run/postgresql:rw,noexec,nosuid,nodev,size=16m
    stop_grace_period: 2m

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This example illustrates common write points; actual data directories, sockets, and temp directories depend on the PostgreSQL image and configuration. Test the exact image/version before enabling read-only rootfs. Do not move WAL or tablespaces onto different mounts without an appropriate backup and recovery design.

### File-Processing Workers

Workers may need a temporary directory to extract or process large files. Input/output data needing persistence must be mounted separately; staging areas can use `tmpfs` if capacity limits are appropriate.

~~~yaml
services:
  worker:
    image: example/worker:1.0
    read_only: true
    user: "10001:10001"
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=256m,mode=1777
    volumes:
      - type: volume
        source: job-data
        target: /var/lib/worker
      - type: bind
        source: ./trusted-input
        target: /input
        read_only: true

volumes:
  job-data:
~~~

Do not use `tmpfs` for large files if it could trigger memory pressure or OOMs. For large staging data, use a temporary volume with quotas or dedicated storage.

## 9. Logs, Caches, and Home Directories

### Logs

Containerized applications should prefer writing logs to stdout/stderr so Docker logging drivers or log collection platforms can manage them. If an application must write files, provision a volume or `tmpfs` for that exact log directory and configure rotation/retention. Do not mount all of `/var/log` as writable if a single service only needs one subdirectory.

### Caches

Reconstructible caches are often suited for `tmpfs` if small and disposable. Large caches or ones expensive to rebuild may need a dedicated volume. Before discarding a cache, confirm it holds no critical state or data requiring persistence.

### HOME

Some runtimes and libraries write into `$HOME`, such as `.cache`, `.config`, history, or library runtime files. If `HOME` points to `/root` while the process runs as non-root and rootfs is read-only, the application may fail. You can point `HOME` to a temporary directory:

~~~dockerfile
ENV HOME=/tmp/app-home
~~~

Then create the directory with appropriate permissions at startup or mount a dedicated `tmpfs` at that path. If contents in `HOME` must persist, provide a dedicated volume instead of `tmpfs`.

## 10. Specialized Write Points to Check

| Component | Potential Write Point | Handling Approach |
| --- | --- | --- |
| PID file | `/run`, `/var/run` | `tmpfs` at the exact runtime directory |
| Unix socket | `/run/app`, `/var/run/app` | `tmpfs` or managed socket mount |
| Java temp | `/tmp`, `java.io.tmpdir` | Sufficiently sized `tmpfs`; test `noexec` |
| JVM crash dump | Configured dump path | Disable if unneeded or provide a quota-bound mount |
| Python bytecode/cache | `__pycache__`, `$HOME/.cache` | Place cache on `tmpfs` or disable bytecode writing if appropriate |
| Node cache | `$HOME/.npm`, library caches | Disable runtime caching or provision a dedicated cache volume |
| File uploads | Application upload directory | Named volume or object storage |
| Database temp | Engine temp directory | `tmpfs` or temporary storage with sufficient capacity |
| Package manager | `/var/cache`, `/var/lib` | Do not install packages at runtime; prepare during image build |
| Core dumps | Working directory or kernel config | Disable or provide a controlled location |
| Shared memory | `/dev/shm` | Adjust `--shm-size` when needed |
| Certificate updates | `/etc/ssl`, trust store | Build into image or mount prepared read-only configuration |

Applications may have custom write paths governed by frameworks or environment variables. Inspect documentation and logs when running with a read-only rootfs to identify them accurately.

## 11. Read-Only Rootfs Does Not Make Every Mount Read-Only

A container can simultaneously have:

- A read-only root filesystem.
- Read/write data volumes.
- Read/write `tmpfs`.
- Read-only configuration bind mounts.
- Read-only secret mounts.
- Special runtime-managed mounts.

Each mount's permissions are determined independently. Therefore, saying "the container runs read-only" is shorthand for a read-only rootfs, not that the process cannot write any data anywhere.

Example:

~~~bash
docker run --read-only \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  --mount type=bind,src="$(pwd)/config",dst=/etc/app,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/app:1.0
~~~

In this setup, the process can write to `/var/lib/app` and `/tmp`, read configs at `/etc/app`, and cannot arbitrarily write to the rest of the root filesystem.

If a volume is mounted in read-only mode, the application cannot write to it even though the volume itself is writable. With `--mount`, use the `readonly` or `read-only` attribute per supported CLI syntax; in Compose, use `read_only: true` on the volume entry.

## 12. Verifying a Read-Only Root Filesystem

After starting the container, check the runtime configuration:

~~~bash
docker inspect app --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect app --format '{{json .Mounts}}'
~~~

Try writing to a path inside the rootfs:

~~~bash
docker exec app sh -c 'touch /etc/read-only-probe'
~~~

With a read-only rootfs, this operation is expected to fail with `Read-only file system` or an equivalent permission error. To distinguish mount errors from permission errors, read the specific message and mount options.

Try writing to `tmpfs`:

~~~bash
docker exec app sh -c 'touch /tmp/write-probe && ls -l /tmp/write-probe'
~~~

Try writing to the volume:

~~~bash
docker exec app sh -c 'touch /var/lib/app/write-probe && ls -l /var/lib/app/write-probe'
~~~

The latter two operations succeed only if the mount exists, is writable, and the process's UID/GID has permission. If the image lacks a shell or `touch`, use a suitable helper container or check from the host.

Inspect the mount table inside the container:

~~~bash
docker exec app sh -c 'cat /proc/self/mountinfo'
~~~

`findmnt` may present a more readable view if the image includes it. On the host, combine `docker inspect`, `mount`, and runtime info to verify mount source, target, and read-only flags.

## 13. Troubleshooting After Enabling Read-Only

Common errors:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Read-only file system` at startup | App writes to rootfs | Identify path and provision matching `tmpfs`/volume |
| `Permission denied` on volume | UID/GID or mode disallows writes | Check owner, group, ACLs, and user namespace |
| API runs, but upload requests fail | Upload directory is not mounted | Provision a named volume or object storage |
| Database fails to start | Data, WAL, socket, or temp path not provisioned | Check engine config and mount each required path |
| App cannot create PID/socket | `/run` or subdirectory is read-only | Provision `tmpfs` with proper owner/mode |
| Java cannot run helper in `/tmp` | `tmpfs` has `noexec`, yet app executes temp files | Remove `noexec` on that mount after risk review or change path |
| Cache lost after restart | Cache resides on `tmpfs` | Accept rebuilding or move to a volume if persistence is needed |
| Container starts, yet loses data on recreate | Data written to `tmpfs` or writable layer | Move persistent data to a volume/external storage |
| Volume is writable, yet rootfs still changes | Mount obscures only part of a path; read-only not enabled | Check `ReadonlyRootfs` and mount list |
| Compose reports invalid mount config | Syntax or feature unsupported by version | Run `docker compose config`, check version |

### Finding Which Path Is Being Written To

Several approaches can help:

- Read application logs for `EROFS` (read-only filesystem), `EACCES`, or `Permission denied`.
- Run the application in a test environment under `strace -f -e trace=file` if tools and permissions permit.
- Inspect framework configurations such as temp directory, cache path, upload path, and log path.
- Compare the mount table before/after running.
- Run a test with a read-only rootfs and add mounts one by one to isolate exact write points.

Do not grant write access to all of `/var`, `/etc`, or `/` just to get the application running. Grant only the smallest directory and re-verify.

## 14. Read-Only Rootfs in Kubernetes

Kubernetes provides the `readOnlyRootFilesystem` attribute in a container's `securityContext`. Necessary write points are provisioned via `volumeMounts`, such as `emptyDir` for temporary data and `PersistentVolumeClaim` for persistent data.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
spec:
  containers:
    - name: web
      image: example/web:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
      volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: app-data
          mountPath: /var/lib/web
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 64Mi
    - name: app-data
      persistentVolumeClaim:
        claimName: web-data
~~~

`emptyDir` with `medium: Memory` uses `tmpfs`; data is removed when the Pod is deleted. `PersistentVolumeClaim` provides storage with an independent lifecycle governed by storage class and reclaim policies. These mounts remain writable even when the container's root filesystem is read-only.

The Kubernetes manifest is a conceptual example; configure an appropriate StorageClass/PVC and filesystem permissions. When multiple containers mount the same volume, verify access modes and driver behavior.

## 15. Risks and Limits of Dedicated Write Points

Read-only rootfs reduces the ability to modify the base filesystem, but writable mounts remain an attack surface:

- Volumes holding sensitive data can still be read or deleted if the process is compromised.
- Writable bind mounts can modify files on the host.
- `tmpfs` can fill up, causing memory pressure.
- Cache or upload volumes can grow until storage runs out.
- Overly permissive mounts can let a process alter files belonging to another workload.
- Temporary data may inadvertently store tokens or secrets.

Risk mitigation measures:

1. Mount only required directories.
2. Use read-only mounts for configs, certificates, and inputs that do not need edits.
3. Choose `tmpfs` for temporary data and set a size limit.
4. Set quotas/monitoring for volumes if supported by storage.
5. Use minimal UID/GID and permissions.
6. Separate volumes by application or data category.
7. Do not mount host root or the Docker socket.
8. Back up persistent data volumes.
9. Monitor disk usage, inodes, and memory.
10. Test restores and data lifecycles.

## 16. Checklist for Deploying Read-Only Root Filesystems

| Item | Confirmation Question |
| --- | --- |
| Root filesystem | Are `read_only`/`--read-only` enabled? |
| User | Does the application run under a non-root UID/GID? |
| `/tmp` | Are writes needed, what is the max size, and is `noexec` compatible? |
| `/run` | Where are PIDs/sockets needed, and are owner and mode correct? |
| `$HOME` | Does the runtime write caches/configs into home? |
| Cache | Can the cache be rebuilt or does it need a dedicated volume? |
| Logs | Does the application write to stdout/stderr or files? |
| Database/data | Is persistent data mounted onto a dedicated named volume/storage? |
| Uploads | Must user files survive container recreation? |
| Config/secrets | Are mounts read-only with minimal read permissions? |
| Permissions | Can the UID/GID write to the intended mounts? |
| `tmpfs` | Are size limits and memory budgets accounted for? |
| Bind mounts | Are host source paths accurate and protected? |
| Runtime | Have `docker inspect` and the mount table been verified? |
| Restore | Do data volumes have backups and a recovery procedure? |
| Compatibility | Have startup, requests, shutdown, and recreation been tested with read-only rootfs? |

## Common Misconceptions

**"Enabling `--read-only` means the container cannot write anywhere."** The root filesystem is read-only; volumes and `tmpfs` mounted in writable mode can still accept data.

**"Just give a volume to `/var`."** Broad mounts expand the writable surface and obscure large portions of image contents. Provision only the exact paths the application actually needs.

**"`tmpfs` works for all temporary data, no limit needed."** `tmpfs` consumes memory and can cause memory pressure. Set a size and factor it into the memory budget.

**"If a volume is writable, any process can write to it."** UID/GID, modes, ACLs, user namespaces, and mount options still govern access.

**"Read-only rootfs replaces non-root."** A root process still holds broad privileges over granted mounts and may hold sensitive capabilities. Combine non-root execution with reduced capabilities.

**"Logs must be written to `/var/log`."** Containers can typically log to stdout/stderr for a logging driver to collect, avoiding writable mounts solely for log files.

**"A `Read-only file system` error means read-only must be turned off."** It usually indicates an unprovisioned write point. Identify the path and provide the smallest suitable mount.

## Conclusion

A read-only root filesystem restricts where container processes can make changes after launch. For applications to work, classify write paths into persistent data, temporary data, runtime state, caches, and logs; then provision named volumes, bind mounts, or `tmpfs` at the right locations with proper permissions. Configuring non-root execution, proper ownership, read-only mounts for read-only data, and capacity limits reduces risks from granted write points.

Before deploying, audit the application's write behavior, verify `ReadonlyRootfs`, the mount list, and UID/GID, and test write operations in a staging environment. Data that must persist should reside in volumes or storage with backups; temporary data can reside on `tmpfs` with appropriate limits. Combining read-only rootfs with minimal capabilities, seccomp, LSMs, and monitoring creates a more controllable and reproducible runtime configuration.
