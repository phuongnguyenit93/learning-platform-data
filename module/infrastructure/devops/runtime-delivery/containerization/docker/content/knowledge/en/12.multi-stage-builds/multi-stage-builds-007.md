# File ownership when copying between stages

## Objectives and context

In the **Multi-stage builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we use Dockerfiles and BuildKit to create artifacts in a build stage and transfer only the necessary files to a runtime image. This keeps compilers, package managers, and test tools out of the deployment image. However, **file content** is not the only attribute that matters: files in Linux also carry **UID, GID, permission bits, and their path in the directory tree**.

A common pitfall occurs when the builder stage produces `app.jar`, a Go binary, or static files under a separate user, while the final stage runs as a different `USER` and fails with `Permission denied`. Another common mistake is running an image successfully while leaving config files or artifacts root-owned, then trying to fix it with `chmod 777`, breaking security. For reproducible builds and safe operations, you must decide **who owns artifacts entering the final stage**, **who only needs read/execute access**, and **which paths are writable**.

This knowledge ties directly to Docker Engine architecture, image layers, Dockerfiles, BuildKit/Buildx, Compose, resource limits, and supply chain security. The content focuses on **Linux containers**; flags such as `COPY --chown` and `COPY --chmod` are not supported identically when building Windows containers.

### Learning outcomes

After this lesson, you can:

1. Distinguish usernames, **numeric UID/GID**, ownership, file modes, and the image's runtime `USER`.
2. Explain that `COPY --from=builder` copies **content from the source stage** yet defaults to creating files in the target stage with **UID/GID `0:0`** when `--chown` is omitted.
3. Use `COPY --chown=<uid>:<gid>` and `COPY --chmod=<mode>` to set ownership/mode at copy time instead of adding unnecessary `RUN chown -R` layers.
4. Understand name resolution in `/etc/passwd` and `/etc/group` of the **target stage's root filesystem**, and pick numeric UID/GID for `scratch`, distroless, or minimal images.
5. Recognize why a root-owned binary can still **execute** as a non-root user while a root-owned data directory **cannot be written to**.
6. Distinguish ownership inside an image from permissions on bind mounts, named volumes, rootless Docker, and user namespaces.
7. Verify with `stat`, `id`, `docker image inspect`, and runtime testing, then resolve permission errors without running production containers as root.

> **Core takeaway:** `COPY --from` chooses *where files come from*; `--chown` sets *who owns the copy in the target image*; `--chmod` sets *access permissions on the copy*; and `USER` selects *the UID/GID used for subsequent commands and processes*. These four are related, yet **do not substitute for one another**.

## 1. Permissions in Linux containers

A file in a Linux filesystem carries several key attributes:

- **UID (user ID):** numeric owner identifier, e.g., `0` or `10001`.
- **GID (group ID):** numeric group owner identifier.
- **Mode bits:** read `r`, write `w`, and execute/traverse `x` permissions for owner, group, and others; potentially including setuid/setgid/sticky bits.
- **Path and parent directories:** to open `/opt/app/bin/run`, a process usually needs **search/execute (`x`) permission on every parent directory**, plus matching permissions on the target file.
- **Process credentials:** effective UID/GID, supplementary groups, Linux capabilities, user namespaces, and security policies can all affect effective access.

Example output:

```text
$ stat -c '%u:%g %a %n' /opt/app/run
0:0 755 /opt/app/run
```

This means the file belongs to UID `0`/GID `0`, mode `0755`: the owner can read/write/execute, while group and others can read/execute. A file **does not need** to belong to UID `10001` for user `10001` to run it; mode and directory traversal permissions can still allow execution.

### 1.1. Ownership vs. access permissions

| File / directory | UID:GID | Mode | User `10001:10001` (not in other groups) |
| --- | --- | --- | --- |
| `/usr/local/bin/app` | `0:0` | `0755` | Can read and execute, normally cannot write |
| `/usr/local/bin/app` | `0:0` | `0700` | Normally cannot read or execute |
| `/app/config.yaml` | `0:0` | `0644` | Can read, cannot write |
| `/app/config.yaml` | `0:0` | `0600` | Normally cannot read |
| `/var/lib/app` | `0:0` | `0755` | Can enter and list per permissions, cannot create files |
| `/var/lib/app` | `10001:10001` | `0750` | Owner can create files, read, and enter |

This table assumes no ACLs, extra capabilities, or special security policies. Running `chmod` on a file alters its **mode**, not its UID/GID. Running `chown` alters **ownership**, without automatically ensuring an appropriate mode.

### 1.2. Account names are not universal identifiers

In Linux, the kernel enforces permissions via **numeric UID/GID**; names like `app`, `node`, or `nobody` are mapped from the environment's `/etc/passwd` and `/etc/group`. Two stages with different base images can define the same name `app` with different UIDs, or the same UID under different names.

```text
Build stage:    app  -> UID 1000, GID 1000
Runtime stage:  app  -> UID 10001, GID 10001
```

Do not predict post-copy ownership solely from an account name in the builder. When using `COPY --chown=app:app`, name resolution happens inside the **target stage**, not by "transferring the username from the source stage."

## 2. `COPY --from` copies files, not the builder's user

Each `FROM ... AS <stage>` opens a stage with its own base image, filesystem, and metadata. A Dockerfile can select files from an earlier stage:

```dockerfile
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho hello\n' > /out/start.sh \
    && chmod 0755 /out/start.sh \
    && chown 2345:2345 /out/start.sh

FROM alpine:3.22 AS runtime
COPY --from=build /out/start.sh /usr/local/bin/start.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

The `build` stage set `/out/start.sh`'s owner to `2345:2345`. Even so, under Dockerfile `COPY --chown` semantics for Linux, **if `--chown` is omitted, copied files are created with UID/GID `0:0`** at the destination. The final stage's `USER 10001:10001` metadata does not automatically alter the owner of `COPY`-ed files.

With mode `0755`, the non-root process `10001:10001` can still run the script. Conversely, if it were a `0600` data file or a root-writable-only directory, the process might fail to use it. That is why you must determine **which permissions the application actually needs**, instead of blindly running `chown` across the whole image.

```mermaid
flowchart LR
    B["Build stage<br/>/out/start.sh<br/>2345:2345, 0755"] --> C["COPY --from=build<br/>without --chown"]
    C --> R["Runtime stage<br/>/usr/local/bin/start.sh<br/>0:0, 0755"]
    B --> C2["COPY --from=build<br/>--chown=10001:10001"]
    C2 --> R2["Runtime stage<br/>/usr/local/bin/start.sh<br/>10001:10001, 0755"]
    U["USER 10001:10001"] -. "Selects process credentials;<br/>does not chown files" .-> R
    U -. "Selects process credentials" .-> R2
```

### 2.1. Where does `COPY --from` resolve paths from?

```dockerfile
FROM alpine:3.22 AS build
WORKDIR /src
RUN echo demo > /src/result.txt

FROM alpine:3.22 AS runtime
WORKDIR /opt/app
COPY --from=build /src/result.txt ./result.txt
```

When using `--from`, the **source path** resolves from the root filesystem of the source stage, not relative to `WORKDIR /src` in the builder. The **destination path** can be relative to `WORKDIR` in the target stage; here it becomes `/opt/app/result.txt`.

Prefer stage names (`AS build`) over stage indices (`--from=0`) to avoid errors when adding or reordering stages. `COPY --from` can also pull from an external image or named build context, so always verify the specified source.

### 2.2. Scope of `USER`

| Instruction | Effect |
| --- | --- |
| `USER builder` before `RUN` in build stage | Subsequent `RUN` steps execute under that identity unless overridden |
| `RUN chown ... /out` in build stage | Changes owner **inside the build stage filesystem** |
| `FROM ... AS runtime` | Creates a new stage with its own base image/user/config |
| `COPY --from=build /out/file /app/file` | Copies file to target stage, root-owned by default without `--chown` |
| `COPY --chown=10001:10001 --from=build ...` | Sets owner of the **copy** in the target stage |
| `USER 10001:10001` in runtime stage | Sets default identity for subsequent `RUN` steps and runtime container processes |
| `docker run --user 20002:20002 ...` | Overrides running container process identity, **does not alter image file owners** |

Similarly, `WORKDIR` may create a directory and shift relative command/copy paths, yet it does not mean every file beneath it is automatically owned by `USER`. When a target directory needs write access, create it with explicit owner/mode.

## 3. `COPY --chown`: setting UID and GID at copy time

### 3.1. Standard syntax

```dockerfile
# Set numeric UID:GID — no name lookup required.
COPY --from=build --chown=10001:10001 /out/app /usr/local/bin/app

# If the runtime stage has an account/group named app:
COPY --from=build --chown=app:app /out/app /usr/local/bin/app

# Specify a single numeric UID:
COPY --from=build --chown=10001 /out/app /usr/local/bin/app
```

`--chown` applies to copied files/directories, including contents when copying a directory. Do not use `USER` as a substitute for `--chown`. With a single numeric UID (`--chown=10001` or `--chown=10001:`), the GID is set to the **same number** `10001`, rather than looking up a primary GID from `/etc/passwd`.

Valid forms:

| Flag | How UID/GID is determined |
| --- | --- |
| `--chown=10001:10001` | Both numeric, no account name needed |
| `--chown=10001` | Both UID and GID are numeric `10001` |
| `--chown=app:app` | Looks up user and group names in the target stage |
| `--chown=app` | Looks up UID and primary GID of user in the target stage |
| `--chown=10001:staff` | Numeric UID and group name from the target stage |

The build **fails** if a name cannot be resolved in the target stage's filesystem. Using numeric UID/GID works well for `scratch`/distroless images, while still requiring alignment with the runtime user and external storage.

### 3.2. Names resolve in `/etc/passwd` and `/etc/group` of the **destination**

Example:

```dockerfile
FROM alpine:3.22 AS builder
RUN mkdir -p /out && echo data > /out/output.txt

FROM alpine:3.22 AS runtime
RUN addgroup -g 10001 appgroup \
    && adduser -D -H -u 10001 -G appgroup app
COPY --from=builder --chown=app:appgroup /out/output.txt /app/output.txt
USER app
```

In the Alpine runtime image, `app`/`appgroup` are created before `COPY`, allowing BuildKit to look up UID/GID via `/etc/passwd` and `/etc/group` in the **runtime stage**. Ensure user-creation syntax matches the base image: Alpine/BusyBox `adduser`, Debian `useradd`, and distroless images differ.

With `FROM scratch` or a base lacking matching entries, `COPY --chown=app:appgroup` **cannot be expected to work**. Lacking account names does not necessarily prevent running under **numeric UID/GID**; Linux accepts numeric process credentials in compatible setups.

### 3.3. Watching out for `COPY --link`

BuildKit supports `COPY --link` to isolate copy layers for cache reuse/rebasing when appropriate. When combining `--link` with `--chown`, the Dockerfile frontend performs the copy against an empty target filesystem; therefore **it cannot rely on `/etc/passwd` for name lookup** in that step. Use **numeric UID/GID**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN mkdir -p /out && echo demo > /out/data.txt

FROM alpine:3.22 AS runtime
COPY --link --from=build --chown=10001:10001 /out/data.txt /app/data.txt
```

`COPY --link` also has its own constraints regarding destination paths and symlinks; use it when you want its caching benefits and have verified actual behavior, not as an unconditional speed flag. Numeric ownership should still be checked with `stat` after building.

## 4. `COPY --chmod`: permissions that `--chown` does not solve

`--chown` changes UID/GID, whereas `--chmod` sets the **permission mode**. Both can be combined with `COPY --from`:

```dockerfile
# syntax=docker/dockerfile:1
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/launcher /usr/local/bin/launcher

COPY --from=build --chown=10001:10001 --chmod=0640 \
    /out/config.yaml /etc/myapp/config.yaml
```

The first example is for an executable the runtime user must invoke. The second is for a config file writable only by owner and readable by group. Never use `0777` to "fix" permission errors: it grants write access to every user in the container and widens the attack surface.

### 4.1. Common octal modes

| Mode | Typical effect | Suitable use case |
| --- | --- | --- |
| `0644` | Owner read/write; group/others read | Non-sensitive artifacts/static configs |
| `0600` | Owner read/write only | Sensitive files, though secrets **should not be baked into images** |
| `0755` | Owner read/write/execute; others read/execute | Binaries/scripts invoked by runtime user |
| `0750` | Full owner; group read/execute; others none | Binaries/directories restricted to the application group |
| `0700` | Owner enter/execute only | Private data directories of the runtime user |

The `x` bit on a **directory** allows traversing/searching the path, distinct from executing a file. To open `/opt/app/config/settings.yaml`, the runtime user may need `x` on `/`, `/opt`, `/opt/app`, `/opt/app/config`, plus read access on the file. Thus inspecting only the target file's mode sometimes fails to explain `Permission denied`.

### 4.2. `--chmod` can replace some `RUN chmod` commands

Instead of:

```dockerfile
COPY --from=build /out/start.sh /usr/local/bin/start.sh
RUN chmod 0755 /usr/local/bin/start.sh && chown 10001:10001 /usr/local/bin/start.sh
```

you can write:

```dockerfile
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/start.sh /usr/local/bin/start.sh
```

Setting metadata at copy time makes Dockerfiles cleaner, often avoids an extra step/layer fixing ownership later, and keeps caching clearer. However, **not every permission need is solved by `COPY`**: separately created directories, data on mounted volumes, ACLs, or permissions imposed by the runtime platform may require other mechanisms.

Depending on the Dockerfile frontend version, `--chmod` supports octal and symbolic forms (`+x`, `u=rwX,go=rX`); symbolic syntax requires a supporting frontend. For broad compatibility across docs/CI, this lesson mainly uses octal notation, while recommending pinning/verifying the Dockerfile frontend per policy.

## 5. Hands-on lab: one file, two ways of copying across stages

**Environment:** Docker Engine running Linux containers, Buildx/BuildKit or a Docker builder supporting current Dockerfiles, able to pull `alpine:3.22`. Commands target a Linux/Bash terminal and a test daemon. The lab creates two local images without altering production volumes or apps. Do not point Docker CLI at an unintended remote context.

### 5.1. Prepare a three-stage Dockerfile

Create directory `ms07-lab/`, and inside it create a `Dockerfile` with:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: produce two artifacts, builder owner = 2345:2345.
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\nprintf "uid=%%s gid=%%s\\n" "$(id -u)" "$(id -g)"\ncat /opt/demo/settings.txt\n' > /out/start.sh \
    && printf 'stage=build\n' > /out/settings.txt \
    && chmod 0755 /out/start.sh \
    && chmod 0600 /out/settings.txt \
    && chown 2345:2345 /out/start.sh /out/settings.txt
RUN stat -c '%u:%g %a %n' /out/start.sh /out/settings.txt

# Stage 2: default copy, WITHOUT --chown.
FROM alpine:3.22 AS defaultowner
COPY --from=build /out/ /opt/demo/
RUN stat -c '%u:%g %a %n' \
    /opt/demo/start.sh /opt/demo/settings.txt
USER 10001:10001
ENTRYPOINT ["/opt/demo/start.sh"]

# Stage 3: copy only needed artifacts and assign owner/mode.
FROM alpine:3.22 AS fixedowner
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/start.sh /opt/demo/start.sh
COPY --from=build --chown=10001:10001 --chmod=0600 \
    /out/settings.txt /opt/demo/settings.txt
RUN stat -c '%u:%g %a %n' \
    /opt/demo/start.sh /opt/demo/settings.txt
USER 10001:10001
ENTRYPOINT ["/opt/demo/start.sh"]
```

`stat`, `id`, and `cat` are included in the Alpine image used here. Escaped newlines in `printf` create an illustrative shell script and config file without secrets. Three clearly named stages allow building each `--target`.

**Note on end of Dockerfile:** the default last stage is `fixedowner`. To compare accurately, this lab uses `--target defaultowner` and `--target fixedowner` rather than relying on final-stage placement.

### 5.2. Build two images to compare

From the parent directory of `ms07-lab`:

```bash
docker context show
docker buildx version

docker buildx build --load --target defaultowner \
  -t local/ms07-default:1.0 ./ms07-lab

docker buildx build --load --target fixedowner \
  -t local/ms07-fixed:1.0 ./ms07-lab
```

`--load` is for single-platform lab builds so the images appear in Docker Engine's image store for immediate `docker run`. If your active builder is a remote backend or does not support loading this way, switch to an appropriate Docker builder or inspect the exporter; never assume a successful build automatically produced a local image.

When the `RUN stat` steps print output, expect:

| Stage | File | Owner after `COPY` | Mode |
| --- | --- | --- | --- |
| `build` | `/out/start.sh` | `2345:2345` | `755` |
| `build` | `/out/settings.txt` | `2345:2345` | `600` |
| `defaultowner` | `/opt/demo/start.sh` | `0:0` | `755` |
| `defaultowner` | `/opt/demo/settings.txt` | `0:0` | `600` |
| `fixedowner` | `/opt/demo/start.sh` | `10001:10001` | `755` |
| `fixedowner` | `/opt/demo/settings.txt` | `10001:10001` | `600` |

Observation: source file modes can still carry over during copy when `--chmod` is omitted; the **default owner**, however, becomes root. Stage `fixedowner` sets both attributes explicitly so the outcome is easy to verify.

### 5.3. Inspect image metadata and runtime behavior

```bash
docker image inspect local/ms07-default:1.0 \
  --format 'User={{.Config.User}}'
docker image inspect local/ms07-fixed:1.0 \
  --format 'User={{.Config.User}}'

docker run --rm local/ms07-default:1.0
docker run --rm local/ms07-fixed:1.0
```

**Expected output:**

- Both images have `Config.User` set to `10001:10001`.
- `local/ms07-default:1.0`: the script executes thanks to mode `0755`, printing `uid=10001 gid=10001`, yet `cat /opt/demo/settings.txt` fails with **Permission denied** because the `0600` file belongs to UID 0; the final command exits non-zero.
- `local/ms07-fixed:1.0`: also runs as `10001:10001`, yet succeeds in reading `stage=build` because the file belongs to that same UID.

This example shows that **`USER` does not guarantee reading every file** and **a root-owned executable is not always an error**. Actual results may differ if the host applies special runtime configurations; verify using the commands below.

### 5.4. Verify permissions without altering the image

Subject to test daemon policy, you can override the user with UID 0 **solely for observation**:

```bash
docker run --rm --user 0:0 --entrypoint stat \
  local/ms07-default:1.0 \
  -c '%u:%g %a %n' /opt/demo/start.sh /opt/demo/settings.txt

docker run --rm --user 0:0 --entrypoint stat \
  local/ms07-fixed:1.0 \
  -c '%u:%g %a %n' /opt/demo/start.sh /opt/demo/settings.txt

# Read back actual identity from an image with shell/id without changing files.
docker run --rm --entrypoint id local/ms07-fixed:1.0
```

`--user 0:0` changes the **inspection process's** identity without modifying file owners in the image, and must never be used to bypass permissions in production. Running as UID 0 even in minimal inspection also warrants checking security policy.

### 5.5. Clean up only lab-owned resources

```bash
docker image rm local/ms07-default:1.0 local/ms07-fixed:1.0
```

Run cleanup only when these lab images are no longer used by any container and evidence is no longer needed. Never run `docker system prune -a` to wipe the whole daemon. To repeat the experiment, keep the `Dockerfile` in your own study directory and rebuild rather than editing files inside a running container.

## 6. Distinguishing read-only artifacts from writable data

The goal of the runtime stage is not making every file owned by `app`. The **principle of least privilege** can be achieved when executables are owned by root and granted only **read/execute** to the runtime user, while directories needing writes receive dedicated ownership.

```mermaid
flowchart TB
    R["Runtime process UID=10001"] --> B["/usr/local/bin/app<br/>0:0, 0755<br/>Read/execute"]
    R --> C["/etc/app/config.yaml<br/>0:0, 0644<br/>Read"]
    R --> D["/var/lib/app<br/>10001:10001, 0700<br/>Write data"]
    R --> E["/tmp<br/>tmpfs per policy<br/>Temp files"]
    V["Volume/storage backend"] --> D
```

### 6.1. When keeping binaries root-owned is the right choice

If a binary never rewrites itself, root ownership paired with mode `0755` can be ideal: the runtime user cannot modify executable contents. In a compromise scenario, this limits an attacker's ability to overwrite binaries in the image root filesystem without elevated privileges.

Likewise, non-sensitive read-only configs can belong to `0:0` with mode `0644`. For configs containing secrets, **do not bake secrets into the image** just to apply `0600`; use runtime secret delivery with appropriate access controls.

### 6.2. When the runtime user must own a directory

Applications need to write uploads, caches, or state. You can create the directory before switching to non-root:

```dockerfile
FROM alpine:3.22 AS runtime
RUN mkdir -p /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0700 /var/lib/myapp
USER 10001:10001
```

This sets permissions on **the directory inside the image**. If a named volume or bind mount is later mounted at `/var/lib/myapp`, the mounted storage's contents and permissions can mask the metadata you just configured. Never treat `RUN chown` in a Dockerfile as a guarantee for permissions on pre-existing production volumes.

### 6.3. Parent directory permissions can block properly owned files

Suppose `/opt/app/config.yml` is `10001:10001, 0600`, while `/opt/app` is `root:root, 0700`. Runtime UID 10001 still cannot open the config because it lacks traversal permission through `/opt/app`.

When investigating, inspect every path component:

```bash
stat -c '%u:%g %a %n' /opt /opt/app /opt/app/config.yml
id
```

The commands above assume an environment with `stat`/`id` available and appropriate inspection permissions. When `scratch`/distroless images lack a shell, inspect metadata via a tool-equipped test stage or an approved debug image rather than installing packages directly into the runtime image.

### 6.4. Copying whole directories: `--chmod=0755` can be overly broad

If you write:

```dockerfile
COPY --from=build --chown=10001:10001 --chmod=0755 /out/ /app/
```

the mode flag can apply to many copied entries, including data files that should never be executable. Conversely, `--chmod=0644` over an entire directory tree can strip the `x` bit from subdirectories, preventing the runtime user from entering them. **Group files and directories** and copy executables, configs, and static assets separately—or use a supporting frontend's symbolic modes carefully tested.

Running `chown -R` on all files to the runtime user can allow an app to **modify its own binary/logic**, when in truth it only needs write access to `/var/lib/app`. Limiting code self-modification is a valuable defense-in-depth layer.

## 7. `scratch`, distroless, and account names

### 7.1. `scratch` normally has no `/etc/passwd`

A `FROM scratch` stage begins from an empty filesystem, with no shell, `chown`, `stat`, user database, or default shared libraries. Therefore, when copying a statically compiled binary, use numeric ownership:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

This example requires a **real Go project** (`go.mod`, `go.sum`, `./cmd/server`), target compiler support, and a binary needing no runtime files beyond those copied. When the program makes HTTPS calls or uses named timezones, you may need to add CA certificates/timezone data or pick a compatible runtime base. `CGO_ENABLED=0` does not guarantee every project builds/runs properly if native dependencies are used.

**Remember:** `COPY --chown=10001:10001` does not require account `10001` to have a name in `/etc/passwd`. However, `COPY --chown=app:app` will fail if the target stage lacks the matching user/group entries.

### 7.2. Distroless may have users without a shell

Some distroless images include a `nonroot` identity or fixed UID, yet names and IDs vary across variants and base images. Never guess that `nonroot` is always `10001`; read the image's documentation and metadata and verify. When deterministic ownership is needed on copy, specify numeric UID/GID matching the real runtime user.

Never add `RUN chown -R` **after `FROM scratch`**: there is no shell or `chown` utility to run. Set or copy proper ownership beforehand or via `COPY --chown`. To debug, build a separate `--target debug` with appropriate Linux tools instead of putting a shell and package manager into the final image just to inspect it.

### 7.3. Multi-platform builds and permissions

When using Buildx to ship `linux/amd64` and `linux/arm64`, verify binaries match **each architecture** along with ownership/mode in each artifact. Numeric UID/GID remain Linux filesystem metadata; they do not change across CPU architectures. An `exec format error` typically points to wrong CPU/OS binary or missing runtime support, distinct from `Permission denied` caused by mode/path/user.

The cross-compilation Dockerfile using `BUILDPLATFORM`, `TARGETOS`, and `TARGETARCH` is only one approach. Java, Node.js, Python apps with native extensions, or Go CGO need tailored processes to produce target-compatible runtime artifacts. Proper ownership **cannot rescue** a wrong-architecture binary.

## 8. When runtime mounts a volume or bind mount

`COPY --chown` and `RUN chown` operate on **the image's filesystem**. When Docker Engine creates a container and attaches a volume or bind mount at a path, contents from the mount source can **mask** both files and ownership configured in the image at that path.

Suppose an image defines:

```dockerfile
RUN mkdir -p /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0700 /var/lib/myapp
USER 10001:10001
```

When deployed via Compose:

```yaml
services:
  api:
    image: example/myapp:1.0
    user: "10001:10001"
    volumes:
      - appdata:/var/lib/myapp
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=64m

volumes:
  appdata: {}
```

`example/myapp:1.0` is a **hypothetical image** illustrating permissions, not a runnable app out of the box. `user` in Compose sets runtime process credentials without automatically running `chown` on `appdata`. `read_only: true` mounts the root filesystem read-only, while mounted volumes remain writable according to their own policy. `tmpfs` provides bounded scratch storage as configured.

### 8.1. Empty vs. pre-populated named volumes behave differently

When mounting an **empty named volume** over a path that already has content in the image, Docker typically copies initial data from the image into the volume per volume-population rules (unless `volume-nocopy` is chosen). Initialized metadata/ownership can influence starting permissions on that volume.

With a **pre-populated volume**, however, Docker does not overwrite or recursively chown existing contents simply because a new image contains `COPY --chown` or `RUN chown`. If the runtime stage's UID/GID changes from `1000` to `10001`, the updated app may fail to write existing data.

Therefore:

- Never expect `COPY --chown` to "fix" ownership on an existing external volume.
- Design a permission migration procedure when changing runtime UID/GID, after backing up and checking impacts on other services sharing the volume.
- Separate code/image updates from application data updates; rolling back an image does not roll back UID/GID changes on storage.
- Never rely purely on volume names: across different hosts, local volumes with the same name can represent distinct storage.

### 8.2. Bind mounts: numeric UID/GID must be understood relative to the host

A bind mount points to a specific host file/directory. The container process writes using kernel-mapped credentials and effective permissions. If the host path has ownership incompatible with process UID `10001`, `COPY --chown=10001:10001` in the image **does not change** host path ownership.

When troubleshooting, inspect both sides:

```bash
# Check from inside the container, if shell/utilities are available.
id
stat -c '%u:%g %a %n' /var/lib/myapp

# From the Linux host (only on paths you are authorized to administer).
stat -c '%u:%g %a %n' /path/to/mounted/directory
```

If Docker runs in **rootless mode** or uses `userns-remap`, UID/GID visible inside the container may map to different IDs on the host. Never assume container UID `10001` always equals host UID `10001`. Docker Desktop also introduces VM/file-sharing abstractions, so verify against your real environment rather than relying solely on a pure-Linux example.

Do not resolve errors by running `chown -R` across an entire production bind-mounted directory without checking who else uses it; you risk altering permissions on business data outside the container's scope.

### 8.3. `:ro` / `readonly` does not equal ownership

A read-only mount blocks writes across the mount even when UID/GID match. Conversely, a read-write mount **only permits write operations at the mount level**; processes can still be denied by file mode, ACLs, SELinux, or AppArmor.

Distinguish the two errors:

| Typical message | Primary cause |
| --- | --- |
| `Read-only file system` | Root filesystem or mount is mounted read-only |
| `Permission denied` | UID/GID, mode, ACL, user namespace, or security policy forbids access |

Never flip `:ro` to `:rw` just to mask an unrelated error; revisit the path's business requirements.

## 9. Building secure runtime images without `chown -R` everywhere

A well-designed Dockerfile separates **immutable artifacts** from **writable state**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho ready\n' > /out/app \
    && chmod 0755 /out/app

FROM alpine:3.22 AS runtime
# Keep the binary root-owned while allowing execution.
COPY --from=build --chown=0:0 --chmod=0755 /out/app /usr/local/bin/app

# Only directories genuinely requiring writes belong to the runtime user.
RUN mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0700 /var/lib/app

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

`/usr/local/bin/app` does not need `10001` ownership because the application only **executes** it, whereas `/var/lib/app` needs matching ownership if the process writes there. If a volume is later mounted at `/var/lib/app`, manage volume permissions per section 8.

### 9.1. Why avoid `RUN chown -R /app` at the end?

Suppose an image copied thousands of files and dependencies. Running:

```dockerfile
RUN chown -R 10001:10001 /app
```

can slow builds, generate large metadata changes in a later layer, and make the runtime user own files it never needs to modify. With OverlayFS/layering, metadata updates can trigger copy-up or add extra layer data depending on the storage driver. A better approach:

1. Group artifacts into runtime read-only vs. writable paths.
2. Use `COPY --chown=...` on files that **require** specific ownership.
3. Keep immutable binaries/configs root-owned when read/execute is enough.
4. Run `chown`/`chmod` only on data directories requiring writes.
5. Set a non-root `USER` and test runtime permissions after building.

Do not claim `COPY --chown` always yields a smaller image in every scenario; measure across image layers and storage drivers. Even so, it keeps **ownership intent visible right where copying occurs**, making code reviews and debugging easier.

### 9.2. Java pattern: permissions on JARs and data

For a Java application built by Maven/Gradle in a builder stage, the runtime stage can do:

```dockerfile
# Runtime stage example; requires a build stage producing /out/service.jar.
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 --chmod=0644 \
    /out/service.jar /app/service.jar
RUN mkdir -p /var/lib/service \
    && chown 10001:10001 /var/lib/service
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

A JAR normally needs only **read permission**, not an executable bit; the `java` process opens the JAR. Application uploads/caches written to `/var/lib/service` receive dedicated permissions. This snippet shows only the runtime stage; pair it with a real `build` stage and compatible JVM selection.

### 9.3. Node.js pattern: built-in user in base image

Some official Node images pre-create a `node` account in the runtime stage. Once verified in the actual base image, you can use:

```dockerfile
# Illustrative runtime stage; requires build stage producing /workspace/dist.
FROM node:24-alpine AS runtime
WORKDIR /app
COPY --from=build --chown=node:node /workspace/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

If code only needs to be read and executed, leaving it root-owned can also work; `--chown=node:node` is not a mandatory default. Ensure the final stage includes genuinely required runtime dependencies without copying build tools. Do not rely on user `node` if switching bases to distroless/scratch or an image lacking that account.

### 9.4. BuildKit secret mounts and secret permissions

When a builder needs a token to fetch dependencies, never `COPY credentials.json` into the image and `rm` it in a later step. Even if absent in the runtime stage, build secrets require dedicated handling: keep them out of image layers, caches/logs, and never share builders with untrusted code.

BuildKit secret mounts accept `uid`, `gid`, and `mode` when exposing a secret to a `RUN` step, completely distinct from `COPY --chown`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN --mount=type=secret,id=repo_token,uid=10001,gid=10001,mode=0400 \
    sh -c 'test -r /run/secrets/repo_token && echo secret-present'
```

This example only checks file existence to explain the mount; it does **not** print secret contents or produce artifacts. Supply the secret in the matching build command; otherwise `test -r` fails. Secret mount options govern ownership/mode of the **temporary file during the build step**, not ownership of runtime artifacts. Moreover, if the Dockerfile executes untrusted code, that code can intentionally read or exfiltrate provided secrets.

## 10. Ownership review checklist at image release

| Question | Evidence or decision |
| --- | --- |
| Which stage provides the source artifact? | `COPY --from=build` points to the right stage using stable names |
| Under which UID/GID does the runtime process run? | `USER` in Dockerfile, `docker image inspect .Config.User`, Compose `user` |
| Is `--chown` needed? | Distinguish read-only artifacts from writable files; avoid blanket chown |
| If `--chown=name` is used, where do names live? | `/etc/passwd`/`/etc/group` of the **destination stage** |
| What if the minimal image lacks a user DB? | Use numeric UID:GID and verify runtime behavior |
| Does the binary have its executable bit? | `COPY --chmod=0755` or source mode, test `ENTRYPOINT` |
| Do JARs/static/configs need exec? | Usually read-only; set appropriate mode |
| Do parent directories have `x` permission? | `stat` parent directories down to the file |
| Is the writable directory on a volume? | Inspect `.Mounts` and real storage permissions, not just image metadata |
| Do rootless/userns remap IDs? | Check runtime and host IDs |
| Building for multiple architectures? | Inspect platform/digest, test binaries on matching runtimes |
| Are any secrets baked into the image? | Use runtime secrets or BuildKit secret mounts; inspect artifacts |
| Are automated checks in place? | Build target and run as real UID/GID against representative data |

## 11. Common errors and troubleshooting

| Symptom | Likely hypothesis | How to verify and resolve |
| --- | --- | --- |
| Builder uses `USER app`, yet runtime files are root-owned | `COPY --from` omitted `--chown` | `stat` in destination stage; add `--chown` if needed |
| `COPY --chown=app:app` reports user/group not found | **Target** stage lacks entries in passwd/group | Create account before COPY or use numeric IDs |
| `COPY --link --chown=app:app` fails | No name lookup against empty copy filesystem | Use numeric `--chown=10001:10001` |
| `FROM scratch` cannot run `RUN chown` | No shell or `chown` binary | Set metadata via `COPY --chown`, never `RUN` in scratch |
| File has right owner yet fails to execute | Missing `x` bit, missing parent dir traversal, missing script interpreter | `stat`, check `ENTRYPOINT`, interpreter, and platform |
| Executable is `755` yet fails with `exec format error` | Binary built for wrong CPU/OS or incompatible interpreter | `docker image inspect .Os/.Architecture`, build flags, and real binary |
| Script fails with `no such file` despite existing | Shebang points to missing interpreter; CRLF line endings or missing loader | Inspect shebang, base image, and line endings |
| `Permission denied` reading `0600` config | File owned by UID 0 while runtime user is another UID | `stat` file, pick appropriate `--chown`/mode |
| File is `10001:10001, 0600` yet still unreadable | Parent directory lacks search (`x`) permission | `stat` every directory from root to file |
| `RUN chown` after `USER 10001` fails with Operation not permitted | Build step running non-root | Move directory creation/chown before `USER`, minimize unneeded permission edits |
| `COPY --chmod=0644` over directory makes path inaccessible | Directory mode missing `x` bit | Set modes separately for files/dirs, verify after build |
| `COPY --chown` is right yet container cannot write `/data` | `/data` is a volume/bind mount masking image metadata | Check `.Mounts`, `RW`, and source permissions on storage |
| Host sees strange UID while container sees `10001` | Rootless/userns UID mapping | Verify user namespace and host permissions; never `chown -R` carelessly |
| `Read-only file system` error | Rootfs or mount is read-only | Check `ReadonlyRootfs` and `.Mounts`, verify expected writable paths |
| Build works locally yet fails in production | Compose `user:`, `group_add`, volumes, or security policies differ | Compare runtime metadata, mounts, policies; test production-like setups |
| Binary can be modified by application user | Too many files chowned to runtime user | Keep code root-owned read/exec; grant writes strictly to state paths |

### 11.1. Minimal inspection sequence

When a container fails to start or hits permission errors:

```bash
# 1. Confirm Docker context/daemon.
docker context show
docker ps -a

# 2. Inspect configured process identity and latest state.
docker image inspect <image:tag> --format 'User={{.Config.User}}'
docker inspect <container-id> \
  --format 'User={{.Config.User}} OOM={{.State.OOMKilled}}'

# 3. Inspect real mounts rather than assuming from Dockerfile.
docker inspect <container-id> --format '{{json .Mounts}}'

# 4. Inspect real logs.
docker logs --tail 100 <container-id>
```

`docker image inspect` reports image configuration; `docker inspect` reports container configuration, which can differ due to `--user`/Compose. `docker logs` may reveal `Permission denied`, yet **does not by itself disclose** the mode and owner of the offending file.

If the image includes `stat`/`id` and can run diagnostic commands, use a separate test container:

```bash
docker run --rm --entrypoint id <image:tag>
docker run --rm --entrypoint stat <image:tag> \
  -c '%u:%g %a %n' /opt/app /opt/app/bin/service
```

These paths are placeholders; substitute real files. For `scratch` or distroless images lacking these tools, test ownership in a **tool-equipped stage before release** or with approved artifact inspection tools. Avoid modifying a runtime container's filesystem to install `stat` and treating that state as the source of truth.

### 11.2. Choosing the right place to fix

```mermaid
flowchart TD
    A["Permission error running multi-stage image"] --> B{"Is the path mounted?"}
    B -- "Yes" --> C["Check volume/bind source,<br/>RW/ro mount, UID mapping"]
    B -- "No" --> D{"File or directory?<br/>Need read/execute/write?"}
    D --> E{"Are owner/mode of copy<br/>in final image right?"}
    E -- "No" --> F["Fix COPY --chown/--chmod,<br/>parent directories, or build step"]
    E -- "Yes" --> G["Check USER, supplementary groups,<br/>ACLs/policies, interpreter"]
    C --> H["Retry in a representative environment"]
    F --> H
    G --> H
    H --> I["Review, test, rebuild,<br/>roll out new image"]
```

If an error occurs only on host A and not on host B, compare **image digests, Compose configs, user namespaces, mount sources, and storage permissions**, not just image tags. Sharing a tag does not guarantee hosts run identical image bytes.

## 12. Applied exercises and verification criteria

### Exercise A — Predicting ownership

Consider this Dockerfile:

```dockerfile
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && echo hello > /out/report.txt \
    && chmod 0600 /out/report.txt \
    && chown 2000:3000 /out/report.txt

FROM alpine:3.22
COPY --from=build /out/report.txt /app/report.txt
USER 10001:10001
CMD ["cat", "/app/report.txt"]
```

Answer:

1. Which UID/GID owns `/app/report.txt` in the final image without `--chown`?
2. What is the file mode without `--chmod`?
3. Can `cat` at runtime read the file?
4. Which `COPY` flag lets UID `10001` read the file while keeping mode `0600`?
5. If the file is just public documentation needing read access, must you change owner or is mode `0644` enough?

**Hint:** default owner `0:0`, mode `0600`, non-root normally cannot read; `--chown=10001:10001` is one option, or granting group/others read mode if appropriate for sensitivity and security requirements.

### Exercise B — Same name, different UID

The builder stage has user `app` at UID 1000; the runtime stage has user `app` at UID 10001. The final Dockerfile uses:

```dockerfile
COPY --from=builder --chown=app:app /out/server /usr/local/bin/server
```

Explain why resulting ownership depends on the **runtime stage's user/group database**, not UID 1000 from the builder. If the runtime stage were `scratch`, how would you update `--chown`? Explain why numeric UID/GID should be used across multiple runtime images.

### Exercise C — Distinguishing mode errors from ownership errors

Given these scenarios:

- `app` is `0:0, 0755`; runtime UID `10001`.
- `config.yml` is `10001:10001, 0600`; parent directory `/opt/app` is `0:0, 0700`.
- `run.sh` is `10001:10001, 0644`.
- `/data` in image is `10001:10001`, yet a host bind mount mounts `0:0, 0700` there.

Identify which case can work, which ones fail, and whether to fix **mode, owner, or mount** and where. Do not suggest `chmod 777` as a blanket solution.

### Exercise D — Designing a secure runtime stage

A document processing service has:

- A binary produced by the build stage.
- Read-only config supplied via the image or Compose.
- Uploads stored on a named volume.
- Temp files in `/tmp`.
- Process running as UID/GID `10001:10001`.

Propose an appropriate runtime Dockerfile snippet and Compose config. Identify whether the binary needs chown, which paths should be read-only, which need volumes/tmpfs, and who manages volume ownership and backups. Include a `docker run --user` test step confirming runtime needs no root privileges.

### Completion criteria

| Criterion | Evidence of completion |
| --- | --- |
| Distinguish source and dest | Explain `COPY --from` pulls content while ownership defaults to the target stage |
| Use `--chown` properly | Build with numeric UID/GID and observe expected `stat` output |
| Use `--chmod` properly | Executables and configs carry purpose-fit modes |
| Understand `USER` | Non-root runtime runs and accesses only authorized files |
| Understand name lookup | Know `/etc/passwd`/`/etc/group` belong to target stage; `scratch` uses numeric IDs |
| Separate code and state | Code/binary root-owned; writable data matches required UID/GID |
| Understand mounts | Distinguish image permissions from runtime-attached storage |
| Reproducibility | Rebuild and run images without manual container edits/chown |
| Security | Never grant write access across all code or bake secrets into images |

## 13. Conclusion

Copying artifacts between stages is fundamental to multi-stage builds, yet **putting files in the right path** is not enough. In Linux Dockerfiles, `COPY --from` without `--chown` creates root-owned copies by default; `--chown` sets UID/GID, while `--chmod` controls mode. `USER` determines stage/runtime process credentials without changing owners of existing files.

In operations, assign explicit ownership to **what must be written**; read/execute-only code and binaries can stay root-owned to limit tampering. For `scratch`/distroless and `COPY --link`, explicit numeric UID/GID are usually more compatible than name lookups. And whenever a path is mounted, inspect **permissions on the real storage**, not just the Dockerfile.

A dependable workflow is: decide process UID/GID → set artifact ownership/mode → build and verify with `stat` → test non-root container runs against representative storage → deploy verified artifacts. That produces reproducible images, prevents production permission failures, and upholds least privilege.

## References

- [Docker Docs — Dockerfile reference: `COPY`, `--from`, `--chown`, `--chmod`, `--link`](https://docs.docker.com/reference/dockerfile/#copy): default owner rules, user/group name lookup, numeric IDs, and chmod.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): stages, `AS`, `COPY --from`, `--target`, and separating build/runtime artifacts.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): choosing base images, caching, shrinking runtime images, and non-root users.
- [Docker Docs — `USER` Dockerfile instruction](https://docs.docker.com/reference/dockerfile/#user): identity used for subsequent build steps and runtime processes.
- [Docker Docs — BuildKit secrets](https://docs.docker.com/build/building/secrets/): secret mounts with dedicated owner/mode, keeping secrets out of images.
- [Docker Docs — Resource constraints and storage](https://docs.docker.com/engine/storage/): distinguishing writable layers, volumes, and mounts.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host data, source paths, read-only flags, and access permissions.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume population, lifecycle, and independent storage permissions.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): Docker daemon privilege boundaries and user mapping.
- [Docker Docs — Isolate containers with user namespaces](https://docs.docker.com/engine/security/userns-remap/): container UID/GID and host mapping.
