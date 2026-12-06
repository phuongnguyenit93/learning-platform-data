# Choosing the Process User and Group with --user

When creating a container, Docker needs to know **which identity the process inside runs as**. If an image does not set a default user, a typical Linux container process runs with UID `0` (`root`). That is convenient for administrative tasks, yet usually unnecessary for an API, worker, or data-processing job. The `--user` option of `docker run` allows selecting a UID and GID before starting the process.

Choosing an appropriate user is part of Docker runtime configuration and security: the application needs sufficient permissions to read code, configuration, and write to designated data directories, while restricting its ability to alter other components. This technique relates directly to Dockerfile, images, volumes, bind mounts, Compose, BuildKit, and operations. You need to understand **Linux permissions**, **filesystem access rights**, and **container boundaries** to avoid `Permission denied` errors or excessive `root` privileges.

After this lesson, you will be able to:

- Explain UID, GID, supplementary groups, and the effect of `docker run --user` or `-u`.
- Select a user by name or numeric UID/GID and inspect the actual process identity.
- Set defaults with `USER` in a Dockerfile and override them deliberately at runtime.
- Use `user:` in Docker Compose and `docker exec --user` during diagnostics.
- Handle write permissions across bind mounts, named volumes, read-only filesystems, and user namespaces.
- Apply least-privilege principles without confusing `--user` with rootless Docker or complete isolation.

## 1. UID, GID, and File Permissions in Linux Containers

On Linux, the kernel checks permissions primarily using **user ID (UID)**, **group ID (GID)**, and other privileges granted to a process. Names like `appuser` or `appgroup` are human-friendly representations, usually mapped to IDs in the image's `/etc/passwd` and `/etc/group`.

| Concept | Meaning | Example |
| --- | --- | --- |
| UID | User identifier of the process | `0` (root), `10001` (application user) |
| Primary GID | Primary group of the process | `10001` |
| Supplementary GIDs | Additional groups that may grant access permissions | `20000` for a shared directory |
| File owner and group | Owner and group of a file/directory | `10001:10001` |
| Mode bits | Read, write, execute permissions for owner/group/others | `750`, `640` |

For example, a directory owned by UID `10001`, GID `10001` with mode `750` allows the owner to read/write/traverse the directory, group members to read/traverse, and everyone else has no access. For directories, the **execute** bit permits traversing the path; having write without execute is usually not enough to create files inside.

Display names do not determine access: two processes using **the same numeric UID** can be treated as the same owner under Unix permission rules, even if user names differ across images. Likewise, a UID without an entry in `/etc/passwd` can still be accepted by the kernel; however, programs that look up user names or home directories may fail.

~~~mermaid
flowchart LR
    A["docker run --user 10001:10001"] --> B["Process inside container"]
    B --> C["Effective UID: 10001"]
    B --> D["Primary GID: 10001"]
    C --> E["Kernel checks permissions"]
    D --> E
    F["File Owner/GID + mode/ACL"] --> E
    E --> G{"Sufficient permissions?"}
    G -->|Yes| H["Read, write, execute"]
    G -->|No| I["Permission denied"]
~~~

Linux containers may use user namespaces, capabilities, and other isolation mechanisms. Therefore, a UID inside a container **does not necessarily** correspond to the same UID number on the host machine; this is especially important when Docker Engine enables user namespace remapping, rootless mode, or runs inside a Docker Desktop VM.

## 2. Syntax of `docker run --user`

Both forms have the same meaning:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 id
docker run --rm -u 10001:10001 alpine:3.21 id
~~~

General form:

~~~text
docker run [OPTIONS] --user USER[:GROUP] IMAGE [COMMAND] [ARG...]
docker run [OPTIONS] -u USER[:GROUP] IMAGE [COMMAND] [ARG...]
~~~

Here `USER` can be a **numeric UID** or a **username present in the image**, and `GROUP` can be a **numeric GID** or a **group name present in the image**. Examples:

| Declaration | Meaning | Requirement |
| --- | --- | --- |
| `--user 10001:10001` | UID 10001 and primary GID 10001 | Image does not need corresponding names |
| `--user 10001` | Selects UID 10001; default GID depends on how Docker/image resolves identity | Specify GID explicitly when group permissions matter |
| `--user appuser:appgroup` | Looks up username and group name in the image | Both names must exist in the image's account/group database |
| `--user appuser` | Looks up user by name and uses its configured primary group | User must be defined in the image |
| `--user 0:0` | Requests running with root UID/GID inside container | Use only with valid administrative justification |

In applications using volumes or bind mounts, specifying **`UID:GID` explicitly** usually keeps permission assignment and diagnostics consistent. Do not assume every system uses UID `1000` or every image contains a user named `app`.

### 2.1. Observing process identity

Running `id` inside the container reports the UID/GID of that process:

~~~bash
docker run --rm alpine:3.21 id
docker run --rm --user 10001:10001 alpine:3.21 id
docker run --rm --user 10001:10001 alpine:3.21 sh -c 'id -u; id -g; id -G'
~~~

With the default Alpine image running as root, the first command typically outputs `uid=0(root)`. With the next two commands, you will see UID/GID `10001`. Numeric IDs may be shown without names; this **does not mean** `--user` failed.

To check the user Docker stored in the container configuration:

~~~bash
docker run --name demo-user-check --user 10001:10001 alpine:3.21 id
docker inspect --format '{{.Config.User}}' demo-user-check
docker rm demo-user-check
~~~

The `inspect` result shows the user value configured at container creation. To verify **a process's actual identity** and supplementary groups, run `id` inside the relevant process. Container configuration does not say whether a subsequent `docker exec --user` command ran under another UID.

### 2.2. Non-root processes can still write to permitted directories

Running a program with a non-root UID does not mean it cannot write files:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'id; echo "hello" > /tmp/user-demo.txt; cat /tmp/user-demo.txt'
~~~

The `/tmp` directory in common images usually permits creating temporary files. Now try writing to a system configuration directory:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'echo "test" > /etc/user-demo.conf'
~~~

The second command is **expected to fail** with a message like `Permission denied` and a non-zero exit code, because this UID lacks write permission on `/etc`. This is the desired behavior of permission enforcement.

The examples use `--rm` to automatically remove the container after the process finishes. Files created in the container's ephemeral writable layer also disappear with the container; use a volume or external storage if data must persist.

## 3. Image Defaults: `USER` in Dockerfile

In development and deployment workflows, default user configuration should be part of the image whenever possible. The `USER` instruction in a Dockerfile sets the user for subsequent `RUN` instructions during build and for the default process when a container runs, unless overridden at runtime.

Project example:

~~~text
demo-user/
├── Dockerfile
└── script.sh
~~~

`script.sh`:

~~~sh
#!/bin/sh
set -eu
printf 'Running with UID=%s GID=%s\n' "$(id -u)" "$(id -g)"
printf '%s\n' 'written by application' > /srv/app/data/result.txt
cat /srv/app/data/result.txt
~~~

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Create accounts while still holding administrative privileges during build.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /srv/app/data \
    && chown 10001:10001 /srv/app/data

WORKDIR /srv/app
COPY --chown=10001:10001 script.sh /srv/app/script.sh

# No root privileges needed to execute the application.
USER 10001:10001
CMD ["sh", "/srv/app/script.sh"]
~~~

Build and run from the directory containing both files:

~~~bash
docker build -t demo-user:1 .
docker image inspect --format '{{.Config.User}}' demo-user:1
docker run --rm demo-user:1
~~~

Expected results: `docker image inspect` displays `10001:10001`; at runtime, the script prints UID/GID `10001` and creates `/srv/app/data/result.txt` because the directory was granted appropriate ownership. After the container exits, this file does not persist unless mounted to a volume.

Notes on choices in the Dockerfile:

- `addgroup` and `adduser` create group/user entries; these commands use **Alpine** syntax and cannot be copied verbatim to Debian/Ubuntu without adjustment.
- `COPY --chown=10001:10001` sets ownership for files copied into the image. If the application has thousands of files, structure layers and `COPY` ordering so BuildKit can leverage caching.
- `RUN` creates directories and assigns permissions before switching to `USER`, since subsequent steps needing root privileges would otherwise fail.
- Choosing stable non-privileged UID/GIDs in the image makes testing and deployment predictable. `10001` is only an example; avoid conflicting with ID policies in real environments.
- In multi-stage builds, each stage has its own scope. Verify that the final runtime stage also declares an appropriate `USER`; setting `USER` only in a build stage does not ensure non-root runtime execution.

### 3.1. Runtime can override `USER`

The following command overrides the image's default user **for a single container creation**:

~~~bash
docker run --rm --user 0:0 demo-user:1
~~~

In this example, the process runs with UID/GID `0`. This is an observation step to understand precedence, **not** a permission fix to apply long-term.

Try another UID that has not been granted permissions on the data directory:

~~~bash
docker run --rm --user 20002:20002 demo-user:1
~~~

This command is expected to fail writing to `/srv/app/data/result.txt`. The image itself is still valid; the issue is simply that the process is running with a different UID/GID than the directory owner.

**Effective order:** Dockerfile `USER` supplies a default value; `docker run --user` or equivalent runtime configuration reselects the user for a specific container. The `USER` instruction does not lock down identity against anyone permitted to control Docker Engine.

## 4. Named vs. Numeric Users: Practical Trade-offs

| Criterion | By name, e.g. `appuser:appgroup` | By number, e.g. `10001:10001` |
| --- | --- | --- |
| Configuration readability | Clear role description | Easy to match against file/host permissions |
| Image requirements | Names must exist in user/group database | Numeric UID/GID can be used even without name entries |
| Tools needing `getpwuid`, home directory | Usually smoother if account has complete metadata | May fail if UID lacks an `/etc/passwd` entry |
| Mount permissions on Linux | Still resolved to numeric UID/GID underneath | Makes required host IDs explicit |
| Stability across images | Names may map to different UIDs across images | Numeric IDs specify the exact identity requested |

For applications requiring a home directory, shell, or user lookup operations, **create the account in the image** and set `HOME` and directory permissions consistently. For minimal images or apps that merely execute a single binary, numeric UID/GID may suffice.

Do not confuse Dockerfile `USER` with the `USER` or `HOME` environment variables. Setting `ENV USER=appuser` only changes an environment variable, not the UID/GID the kernel checks for permissions. Conversely, `--user 10001:10001` does not automatically create a home directory or update application environment variables.

## 5. Primary Group and Supplementary Groups with `--group-add`

The primary GID is usually sufficient for simple applications. When a directory or resource grants access to **another group**, Docker supports adding supplementary groups with `--group-add`.

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 20000 \
  alpine:3.21 id
~~~

Expected output shows UID `10001`, primary GID `10001`, and a supplementary group with GID `20000`. Adding a group **does not automatically grant** access to all files: files/directories still need matching group ownership, mode bits, or ACLs for that GID.

If the application needs multiple supplementary groups, `--group-add` can be passed multiple times. In Docker Compose, the corresponding field is `group_add:`.

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "10001:10001"
    group_add:
      - "20000"
    command: ["id"]
~~~

**A GID is not root privilege.** Group members can access paths granted to that group; choose groups for specific purposes. In particular, avoid adding ordinary applications to a group permitted to control the Docker socket, because permission to call Docker Engine can equate to broad administrative control over the host.

## 6. Interaction with Bind Mounts, Named Volumes, and Read-Only Filesystems

This is where learners frequently run into errors even after setting `--user` with valid syntax. The kernel checks permissions on a path **after mounting**; permissions you set on a directory inside the image can be masked by data mounted over that exact path.

### 6.1. Bind mounts: host permissions can decide the outcome

Suppose a Linux host has a project directory `./data` owned by UID `1000` with mode `700`. A container running with `--user 10001:10001` typically cannot write to this bind-mounted directory, even if `/data` inside the image was `chown`ed to UID `10001`.

~~~mermaid
flowchart LR
    A["Host directory ./data\nowner 1000, mode 700"] -->|"bind mount"| B["/data inside container"]
    C["PID 1, --user 10001:10001"] --> D["Write /data/output.txt"]
    D --> E{"Check UID/GID,\nmode/ACL on mount"}
    B --> E
    E -->|Insufficient permissions| F["Permission denied"]
~~~

On a standard Linux Engine, design compatible permissions via one of these approaches: assign appropriate owner/group, use a shared group with write access, or structure storage locations per policy. **Do not use `chmod 777`** as a default fix because it opens excessive permissions unnecessarily.

Docker Desktop on Windows and macOS uses a file-sharing layer with a Linux VM; UID/GID mapping and host permission behavior can differ from native Linux. Consequently, the same bind-mount command can exhibit different file-permission behavior between a Windows/macOS laptop and a Linux CI runner. Before production rollout, verify on an environment with an equivalent permission model.

To inspect inside the container:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'id; ls -ld /tmp /etc; ls -ln /tmp'
~~~

For an actual mounted directory, replace the inspected paths with the failing path. `ls -ln` shows **numeric** UID/GIDs, which helps when usernames differ between host and image.

### 6.2. Named volumes: data persisting beyond container lifecycle

A named volume is managed by Docker and can survive after a container is deleted. However, that does not mean every UID has permission to write to the volume. The volume root directory and its contents must have owner, group, and mode bits matching the process.

When mounting an empty volume onto a path that already exists in the image, Docker has a mechanism to initialize/copy data in some cases; do not rely on this behavior to assume the volume has correct permissions for every image. For a volume that already contains data, changing the application version's UID/GID can cause failures because existing files still belong to the old identity.

A safe approach is designing a controlled **data and permission initialization step**: for instance, creating the volume and setting permissions before switching the workload to the application UID, or using a properly scoped init job. Run `chown` only on owned paths with backups when needed; avoid blindly running recursive ownership changes across large data directories or paths shared with other workloads.

### 6.3. Combining `--user` with a read-only filesystem

`--read-only` sets the container's filesystem layer to read-only mode; `--user` restricts process identity. These are **two independent mechanisms** that complement each other. An application needing scratch space must be given dedicated writable directories such as `tmpfs` or suitable mounts.

Example running a container allowed to write only to `/tmp`:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,size=16m,uid=10001,gid=10001 \
  alpine:3.21 \
  sh -c 'echo "temporary" > /tmp/result.txt; cat /tmp/result.txt'
~~~

Do not apply `--read-only` mechanically: many applications require cache directories, PID files, or sockets. Inventory all paths that must be writable, attach appropriate mounts at those paths, and test thoroughly. `tmpfs` stores data in memory and loses it when the container stops.

## 7. Using `user:` in Docker Compose

Docker Compose provides a service-level `user:` property to specify UID/GID for the process. This matches the purpose of `docker run --user` and **overrides** the default user declared by Dockerfile `USER` for that service.

Example `compose.yaml` using the image built in Section 3:

~~~yaml
services:
  app:
    image: demo-user:1
    user: "10001:10001"
    restart: "no"
~~~

Run:

~~~bash
docker compose run --rm app
docker compose config
~~~

Quotation marks around `10001:10001` make it explicit that this is a `UID:GID` string. In Compose, `user:` controls the service runtime identity; it does not automatically `chown` bind mounts, install Linux accounts into the image, or grant Docker Engine access.

Some projects pass developer UID/GIDs into Compose to prevent files created by the container on bind mounts from being owned by another user. This is a **platform- and team-policy-dependent** choice requiring explicit fallbacks; do not assume `UID`/`GID` environment variables exist in PowerShell, macOS, CI shells, or every Docker Desktop setup.

If the service uses volumes, add mounts in Compose after designing the corresponding permissions. Do not assume that merely setting `user: "10001:10001"` lets a database with pre-existing data start normally.

### 7.1. When to configure in Dockerfile, Compose, or `docker run`?

| Location | Effect | Reasonable choice |
| --- | --- | --- |
| `USER` in Dockerfile | Image default and build steps after the instruction | Establish a safe identity suited to the application |
| `docker run --user` | A single container created from CLI | Testing, one-off jobs, special runtimes |
| `user:` in Compose | Containers belonging to that service | Per-environment service configuration |
| `docker exec --user` | Only the new process executed via `exec` | Controlled diagnostics without changing PID 1 |

Prefer designing images to run safely by default; override at runtime only when clearly needed. Across dev/test/production environments, deployment documentation should specify the UID/GID, required writable paths, and how permissions are provisioned.

## 8. `docker exec --user` Does Not Change the Main Process Identity

`docker exec` starts a **new** process inside a running container. You can select UID/GID solely for that command using `--user`.

Run a container keeping its main process alive:

~~~bash
docker run -d --name user-exec-demo \
  --user 10001:10001 alpine:3.21 sleep 300
docker exec user-exec-demo id
docker exec --user 20002:20002 user-exec-demo id
docker inspect --format '{{.Config.User}}' user-exec-demo
docker stop user-exec-demo
docker rm user-exec-demo
~~~

In the first `exec` command, `id` uses the container's default user; in the second, `id` reports UID/GID `20002`. The container's `Config.User` remains `10001:10001`. The `sleep` process running as PID 1 also does not change its user because of `exec`.

If the image includes a shell and direct diagnostics are required, you can run `docker exec -it --user 10001:10001 NAME sh`. The `-it` flags attach STDIN/TTY for the shell; `--user` specifies the identity running the shell. Distroless or scratch images may **contain no shell**, so never assume `exec sh` will always succeed.

Permission to control the Docker daemon can allow launching processes with different privileges inside a container; therefore, **do not treat Dockerfile `USER` as an absolute barrier preventing Engine administrators from escalating privileges**. Secure the API/socket, registry, and host according to policy.

## 9. Security: What Does `--user` Solve and What Does It Not Solve?

Running an application as a non-root user is a **privilege-reduction** layer. For instance, if an application is exploited via an arbitrary file-write bug, UID `10001` normally cannot modify `/etc` inside the container. However, overall security also depends on mounts, Linux capabilities, user namespaces, container privileges, and host design.

| Mechanism | Scope |
| --- | --- |
| `--user 10001:10001` | Selects UID/GID for processes inside the container |
| `USER 10001:10001` | Sets default user inside the image |
| `--group-add` | Adds supplementary groups for the process |
| `--read-only` | Restricts writes to the container filesystem layer |
| `--cap-drop`, `--security-opt` | Drops privileges or applies other security constraints |
| User namespace remapping | Maps container identities to a different UID/GID range on the host when configured |
| Rootless Docker | Runs Docker daemon and containers without a root daemon, with platform-specific constraints/features |

**Three distinctions to keep clear:**

1. `--user` **does not** make the Docker daemon rootless. Docker Engine still runs under the daemon's own privilege model.
2. UID `0` inside a container does not equate to full host privileges in all configurations, yet can lead to severe consequences when sensitive paths are mounted, broad capabilities are granted, `--privileged` is used, or the Docker socket is exposed.
3. Running non-root does not automatically restrict network access, cap CPU/RAM, protect secrets, or replace image scanning and supply-chain controls.

In production deployments, combine measures: vetted images, non-root `USER`, restricted writable paths, minimal capabilities, no exposed Docker socket, externally managed secrets, and appropriate resource limits. On Docker Desktop, the Linux backend runs inside a VM; when moving to Docker Engine on a Linux server, re-verify permission mappings and mounts instead of assuming both environments behave identically.

## 10. Troubleshooting User and Group Errors

| Symptom | Common cause | Inspection and fix |
| --- | --- | --- |
| `Permission denied` writing to `/app/data` | Image directory or mount lacks permission for UID/GID | Check `id`, `ls -ldn`, owner/group/mode, ACLs, and mount path; grant access to the right identity |
| `unable to find user appuser` | Image does not declare `appuser` | Inspect `/etc/passwd` in image or use a known numeric UID |
| `unable to find group appgroup` | Group does not exist in image | Inspect `/etc/group`, create group in Dockerfile, or use numeric GID |
| `whoami` fails even though `id` shows correct UID | Numeric UID lacks an `/etc/passwd` entry | Create an account with that UID in the image or configure tools not to require name lookup |
| App reports missing `HOME` or cannot write cache | `--user` does not create a home directory | Set appropriate `HOME`, create directory, and assign ownership before switching `USER` |
| Works locally, fails writing bind mount in CI | Different host UID/GID; user namespaces or different backend | Compare container `id` and host owner/mode; fix layout/mount or groups |
| Dockerfile has `chown` yet bind mount still fails | Mount masks directory contents/permissions from image | Check actual permissions of mount source; do not expect `COPY --chown` to alter host |
| App fails to bind port after switching to non-root | Port privilege mechanism, capabilities, or runtime policy | Check required port, environment config; prefer high ports like 8080 when appropriate |
| `docker exec` says container is not running | Main process has exited | `docker ps -a`, `docker logs`, `docker inspect`; fix exit cause |
| Setting `--user 0:0` makes app work again | Used root privileges to bypass permission error | Track down exact file/mount requiring writes and grant least privilege; do not keep root as default |
| Supplementary group does not allow reading file | Group owner, ACL, or mode bits mismatch; missing traverse permission on parent directory | Inspect `id -G`, `ls -ldn` for each path component and actual permissions |
| Non-root app still holds dangerous host power | Docker socket mounted or overly broad privileges/capabilities | Review runtime design, remove unneeded mounts/privileges, protect daemon |

Useful inspection commands:

~~~bash
docker ps -a
docker image inspect --format '{{.Config.User}}' demo-user:1
docker inspect --format '{{.Config.User}}' user-exec-demo
docker exec user-exec-demo id
docker exec user-exec-demo ls -ldn /tmp
docker logs user-exec-demo
~~~

The two commands referencing `user-exec-demo` only work while that container **exists**; `docker exec` only runs while it is `Running`. Replace example names with the container under investigation. For images without `id`, `ls`, or a shell, use organization-approved observability/debug tooling rather than modifying production images ad hoc.

If an application writes persistent data, also check permissions **on volumes and backups/restores**. Changing a UID during an image upgrade must be treated as a data-compatibility change, because files created by earlier versions may belong to a different UID/GID.

## 11. Practice Labs and Completion Criteria

### Lab A: Observing UID/GID

1. Run `docker run --rm alpine:3.21 id` and record the default UID/GID.
2. Run `docker run --rm --user 10001:10001 alpine:3.21 id`. Explain why the ID changes without modifying the image.
3. Try writing to `/tmp` and then to `/etc` as UID `10001`. Note which succeeds and which is denied.
4. Re-run with `--group-add 20000`, inspect `id -G`, and explain why supplementary groups only grant access when the filesystem allows them.

### Lab B: Creating a Default Non-Root Image

1. Create `script.sh` and `Dockerfile` as in Section 3; build image `demo-user:1`.
2. Inspect configuration with `docker image inspect --format '{{.Config.User}}' demo-user:1`.
3. Run with defaults and verify the script writes `/srv/app/data/result.txt`.
4. Override with `--user 20002:20002`; explain where the permission error occurs.
5. Run with `--user 0:0` solely to observe precedence, then verify default deployment still uses UID/GID `10001`.

### Lab C: Applying Compose and Process Diagnostics

1. Create `compose.yaml` with `user: "10001:10001"` and run `docker compose run --rm app`.
2. Run the `user-exec-demo` example from Section 8; compare `docker exec ... id` with `docker exec --user 20002:20002 ... id`.
3. Inspect `docker inspect --format '{{.Config.User}}' user-exec-demo` to confirm `exec` did not alter PID 1's configuration.
4. Explain why a bind mount can cause permission errors even when the image uses `COPY --chown` and `chown` during build.
5. Name at least three controls combined with `--user` to protect a workload: mount restrictions, write permissions, capabilities, secrets, or Docker socket protection.

**Completion criteria:** you can choose process UID/GID with `--user`, distinguish Dockerfile `USER` defaults from runtime overrides, describe group permissions, resolve `Permission denied` errors using actual ownership/mount state, and understand the security boundaries of non-root containers. These skills form the foundation for building least-privilege images, deploying consistently with Compose, and troubleshooting containers safely.

### References

- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Dockerfile: USER](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Compose: services.user and group_add](https://docs.docker.com/reference/compose-file/services/)
- [Docker CLI: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Docker Engine: user namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Engine: rootless mode](https://docs.docker.com/engine/security/rootless/)
