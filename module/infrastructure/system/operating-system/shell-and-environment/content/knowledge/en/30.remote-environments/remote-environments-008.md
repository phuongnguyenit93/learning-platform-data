# Build-time image configuration vs. runtime container configuration

## 1. Why can the same image create many different containers?

A team builds an application into a **container image**, pushes it to a registry, and runs the exact same image on developer laptops, staging environments, and production. Source code and dependencies inside the image are identical, yet service URLs, tokens, mount paths, published ports, CPU/RAM limits, and execution identities differ.

If everything is hardcoded into the image, every URL or token change forces a rebuild and risks leaking secrets inside layers. Conversely, installing dependencies and compiling every time a container starts makes startup slow, network-dependent, and hard to reproduce.

Separate two phases:

1. **Build time — creating the image:** the builder processes the Dockerfile, build context, base image, dependencies, and build arguments to produce filesystem layers and image metadata.
2. **Run time — creating/running a container:** the runtime takes the image as its base and applies container-creation configuration: environment variables, mounts, networking, user identity, resource limits, command/arguments, and secret injection.

```text
Source + Dockerfile + dependencies
                 |
               Build
                 v
             image:app-v1
               /     \
              /       \
     staging container   production container
       APP_ENV=test        APP_ENV=production
       test storage        production storage
       staging token       production token
```

**An image is a reusable template; a container is an instance with its own configuration and state.**

The lesson **"Build-time image configuration vs. runtime container configuration"** belongs to the **Remote Environments** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. It supports the overarching goal: mastering shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and processes across platforms, distinguishing Bash from PowerShell to automate safely and testably.

**After this lesson, you will:**

- Distinguish Dockerfile `ARG`, `ENV`, and `RUN` from `docker run -e`, `--env-file`, `--mount`, `--user`, and orchestrator settings.
- Identify which information exists only during build, which resides in **image config**, and which appears only when a **container is created**.
- Understand `CMD`/`ENTRYPOINT`, shell/exec forms, startup commands, PID 1, signals, and exit status.
- Reduce risks of baking secrets, endpoints, or environment-specific state into images.
- Design **one artifact for multiple environments**, with independent build/run tests and an operational checklist.

> **Example scope:** Dockerfile/Docker CLI and Docker Compose are primary examples; other OCI runtimes/orchestrators provide equivalent functions with potentially different syntax. Commands shown are educational and must not be run on production images/containers.

## 2. Lifecycle: build context → image → container process

```mermaid
flowchart TD
    A["Source + Dockerfile + context"] --> B["Builder"]
    G["ARG + base image"] --> B
    S["Build-time Secret/SSH mounts"] --> B
    B --> I["Image: filesystem layers + config"]
    I --> R["Container create/start"]
    C["Env, mounts, user, network, limits"] --> R
    R --> P["Process PID 1 and child processes"]
    P --> O["Stdout/stderr + exit status"]
    V["Volume/bind mounts"] <--> P
```

### 2.1. An image is not a running process

An image contains filesystem layers and image config: environment defaults, working directory, user, entrypoint, command, exposed ports, and other metadata. Images can be pushed to a registry or referenced by tag/digest. **Building an image does not run the application.**

The container runtime combines the image and runtime configuration to establish the filesystem view, isolation, and processes. Multiple instances from the same image can run with different mounts, environments, networks, and resource limits.

### 2.2. Build artifacts and mutable state

Tags can be reassigned, whereas a digest binds to a specific image manifest's content. Containers normally have a writable filesystem layer atop image layers unless configured read-only; mounts follow separate lifecycles and permissions.

**Immutable images do not make every file inside a container immutable.** Processes can write to the writable layer or volumes. When deleting and recreating a container, data residing only in the old writable layer can disappear. Persistent data requires a **separate volume/storage strategy**.

## 3. Matrix of what persists after build

| Configuration / action | Active during build? | Saved inside image? | Used when container runs? |
|---|---|---|---|
| `FROM` | Picks base image and stage | Filesystem and metadata from base | Yes, in final image |
| `COPY/ADD` | Copies content into build stage | Yes, if in final image or copied to final | Files are available |
| `RUN` | Executes during build step | Filesystem changes snapshotted into layer/build stage | **No**, RUN does not re-execute at start |
| `ARG NAME=...` | Build parameter in scope | Not automatically runtime ENV; may appear in metadata/history/provenance | Not present unless forwarded |
| `ENV NAME=value` | Sets environment for subsequent build steps | **Yes**, in image config | Runtime default, overridable |
| `RUN export NAME=x` | Only inside that RUN's shell/process | Not saved as env for later steps | Does not persist |
| `WORKDIR /app` | CWD for subsequent steps | **Yes**, image config | Default CWD unless overridden |
| `USER app` | Default user for applicable steps | **Yes**, image config | Default user unless overridden |
| `CMD` | Records default command | **Yes**, image config | Used/overridden on start |
| `ENTRYPOINT` | Records entrypoint | **Yes**, image config | Used/overridden on start |
| `EXPOSE 8080` | Records intended port metadata | **Yes**, metadata | **Does not auto-publish** to host |
| `VOLUME /data` | Declares intended mount point | **Yes**, metadata | Can trigger anonymous volumes per runtime, not a full persistence policy |
| `docker run -e NAME=value` | No | Does not alter image | Present in container from that run |
| `docker run --mount ...` | No | Does not alter image | Mount active for that instance |
| `docker run --memory ...` | No | Does not alter image | Runtime resource policy if supported by OS/runtime |

**Never assume build `ARG` values are secret:** build args can surface in build history, cache metadata, or provenance/attestations. **Never treat `ARG` as a secret vault.**

### 3.1. A classic misconception

```dockerfile
FROM alpine:3.21
RUN export MY_MODE=staging
RUN printf 'MY_MODE=%s\n' "$MY_MODE"
CMD ["printenv", "MY_MODE"]
```

In this Dockerfile, `RUN export MY_MODE=staging` executes in **that build step's own process**. It does not persist `MY_MODE` into image metadata. The subsequent `RUN` and container runtime **do not see** that value by default; the final `printenv` exits nonzero due to the missing variable.

If you want a **runtime default**, use `ENV`. If you want a **build parameter** only, use `ARG`. If you want a **value that varies across deployments**, inject it at run time instead of rebuilding the image.

## 4. Dockerfile parser, build shell, and container process are three layers

A Dockerfile is **not a Bash script**. Instructions like `FROM`, `ARG`, and `ENV` are parsed by the Dockerfile frontend/builder; a shell appears only when an instruction uses shell form (e.g., `RUN echo hello`) or when runtime executes shell-form `CMD`/`ENTRYPOINT`.

```dockerfile
# Educational example; base tags should be pinned/reviewed by the project.
FROM alpine:3.21
ARG APP_VERSION=dev
ENV APP_HOME=/opt/demo
WORKDIR /opt/demo
RUN printf 'version=%s\n' "$APP_VERSION" > version.txt
CMD ["cat", "/opt/demo/version.txt"]
```

**Build:** the shell in `RUN` handles `$APP_VERSION` and `>` redirection. `/opt/demo/version.txt` is produced during the build step. **Runtime:** `CMD` records the command for runtime to run `cat` later; it does not run at build time. An image can build cleanly yet fail at startup if files, permissions, or executables are mismatched.

### 4.1. Shell form and exec form are not the same

```dockerfile
# Shell form; on Linux normally runs via /bin/sh -c:
RUN echo "Building..."

# Exec form, JSON array; does not rely on shell operator parsing:
RUN ["sh", "-c", "echo Building..."]

# Exec form of runtime command:
CMD ["my-server", "--port", "8080"]

# Shell form: runtime invokes shell per image rules:
# CMD my-server --port "$PORT"
```

In **exec form**, each JSON array element is one argument; no shell automatically expands `$PORT`, `*`, `&&`, or `|`. In **shell form**, the command string undergoes shell parsing/expansion and spawns a shell process in certain configs. Picking the wrong form breaks signal handling or lets user input be parsed as shell code.

### 4.2. Role of `SHELL` and Windows differences

Dockerfiles offer a `SHELL` instruction to switch the default shell used for subsequent shell-form instructions. On Linux, the standard default is `["/bin/sh", "-c"]`; Windows containers have different defaults and can select PowerShell/CMD.

Never copy POSIX-style `RUN export X=y` into a Windows image expecting it to work. PowerShell uses `$env:X`; CMD uses `set "X=y"`. Even on Windows, **a variable set solely inside that `RUN` process does not persist** as a runtime default without `ENV` or equivalent config.

### 4.3. The build-time shell is not necessarily the runtime shell

An image might use a shell to install dependencies during `RUN`, yet start the final executable directly via exec-form `ENTRYPOINT`. A distroless image may even **lack any shell in the final stage**. Never assume `docker exec container sh` works simply because earlier Dockerfile steps used a shell.

## 5. `ARG`: parameters scoped to image build

`ARG` declares a **build argument**: a default value or one supplied via `docker build --build-arg`. Build args typically select dependency versions, compile flags, or target platforms. They **do not automatically become runtime environment variables**.

```dockerfile
FROM alpine:3.21

ARG APP_VERSION=local
RUN printf 'version=%s\n' "$APP_VERSION" > /version.txt

CMD ["cat", "/version.txt"]
```

```sh
# Syntax example; run only in a demo workspace containing this Dockerfile:
docker build --build-arg APP_VERSION=1.2.3 -t demo-config:1.2.3 .
docker run --rm demo-config:1.2.3
```

Expected runtime output is the `/version.txt` written during build. Running `docker run -e APP_VERSION=9.9 ...` on the same image **does not change the built file**—a new runtime env variable cannot travel back in time to re-run `RUN`.

### 5.1. Scope of `ARG` across multi-stage builds

```dockerfile
ARG BASE_TAG=3.21
FROM alpine:${BASE_TAG} AS builder
ARG APP_VERSION=dev
RUN printf '%s\n' "$APP_VERSION" > /build-version

FROM alpine:3.21
COPY --from=builder /build-version /build-version
CMD ["cat", "/build-version"]
```

An `ARG` **before `FROM`** can be used in `FROM`; to reference a global `ARG` **inside** instructions after `FROM`, redeclare it in the stage scope per Dockerfile rules. An `ARG` declared inside one stage is not automatically in scope in an independent stage (modulo stage inheritance rules).

`COPY --from=builder` copies the file **generated using the build arg**; it does not put `APP_VERSION` itself into the final stage's runtime environment.

### 5.2. `ARG` is not a place for credentials

**Do not use:**

```dockerfile
# ANTI-PATTERN — illustrative only, never use in practice:
# ARG PRIVATE_TOKEN
# RUN curl -H "Authorization: Bearer $PRIVATE_TOKEN" ...
```

Build args can leak in image history, build cache, logs, or provenance/attestations depending on builder settings. Unsetting the variable after `RUN` does not scrub prior history/cache records. When private registry/dependency credentials are needed during build, use **builder secret mounts or SSH mounts**, limit scopes, and never copy secrets into the final image.

### 5.3. Build args still affect cache and artifacts

When an `ARG` value changes and is consumed by an instruction, cache keys/build steps may invalidate and re-run. **Do not** treat a cache hit as proof dependencies are still fresh; if base tags, package indexes, or upstream dependencies move, enforce pinning/digests/rebuild policies. Conversely, an `ARG` unused by a step may not invalidate that step the way learners expect.

### 5.4. Decide build-time vs. runtime via the business question

If changing a value requires recompiling, generating files, or repackaging, it may be a **build-time input**. If it merely picks an endpoint, feature mode, or deployment secret, it usually belongs in **runtime config**. Some cases cross both (e.g., frontend apps baking an API URL into static JS at build time), which is an explicit architectural tradeoff: that image is **no longer environment-agnostic** for that field.

## 6. `ENV`: defaults active at both build and runtime

`ENV NAME=value` writes an environment variable into the **image config**. It takes effect for subsequent build steps in that stage and serves as the default when a container starts unless overridden.

```dockerfile
FROM alpine:3.21
ENV APP_MODE=production
ENV APP_HOME=/opt/app
WORKDIR /opt/app
CMD ["printenv", "APP_MODE"]
```

```sh
# Illustrating runtime override on a built image:
docker run --rm demo-env:example
docker run --rm -e APP_MODE=staging demo-env:example
```

Here `demo-env:example` is a **fictional tag** you would build from the Dockerfile for practice. The first command prints the default `production`; the second prints `staging` because runtime `-e` overrides the image default for that container. **The image itself is unchanged** by `docker run -e`.

### 6.1. `ENV` values can be read from image metadata

Never place passwords, access tokens, private keys, or long-lived API keys inside Dockerfile `ENV`. Values can be read via image inspection or across image distribution/storage systems. Runtime env injection also demands controlling access to process/container diagnostics; secrets in env **are not inherently confidential**.

### 6.2. `ENV` can affect the build process

Setting `ENV DEBIAN_FRONTEND=noninteractive` in a Debian-based image can keep affecting programs run **later** in the container when unneeded. To scope a variable to a single build step, set it inside that `RUN` instead of persisting it via `ENV`.

```dockerfile
# Sets variable solely for this build step's process:
RUN MY_BUILD_FLAG=1 some-build-command
```

This assumes `some-build-command` exists; inline assignment-before-command is POSIX-like shell syntax and does not translate verbatim to Windows shells. It limits variable scope, yet does not stop command logs or filesystems from recording secrets.

### 6.3. Intentionally passing a build `ARG` into `ENV`

```dockerfile
FROM alpine:3.21
ARG DEFAULT_MODE=production
ENV APP_MODE=${DEFAULT_MODE}
CMD ["printenv", "APP_MODE"]
```

Here a build arg populates a **runtime default** in the image. This is intentional: the value becomes part of image config. Never use this pattern for secrets. Runtime `docker run -e APP_MODE=...` can still override it per Docker CLI rules.

### 6.4. `ENV` is not dynamic config reloading

Runtime environment is typically injected when the process is created. Editing `.env` or deployment settings **after a container is running** does not update the running process automatically. Applying new values usually requires **recreating the container/Pod** or using an explicit application reload mechanism. `docker restart` does not necessarily pick up edits to Compose files or `.env` if the existing container is not recreated.

## 7. `RUN`: executes at build, snapshots filesystem, never re-runs at start

`RUN` executes a build step in the current stage. Filesystem changes are committed to the layer; **process-only state** such as `cd`, `export`, shell variables, or background processes does not automatically carry into the next `RUN`. Builds can cache steps based on inputs and builder settings.

### 7.1. `cd` in `RUN` vs. `WORKDIR`

```dockerfile
FROM alpine:3.21
RUN mkdir -p /opt/app
RUN cd /opt/app && printf 'ready\n' > result.txt
# A new RUN does not automatically inherit the prior RUN shell's cwd.
RUN pwd
WORKDIR /opt/app
RUN pwd
CMD ["cat", "/opt/app/result.txt"]
```

In `RUN cd /opt/app && ...`, `cd` applies only within that step's shell. The next `RUN pwd` does not inherit that cwd. `WORKDIR /opt/app` is the instruction that updates the default working directory for subsequent build instructions and runtime defaults.

### 7.2. Chaining build steps does not turn `RUN` into runtime init

```dockerfile
RUN set -eu; \
    mkdir -p /opt/app; \
    printf 'generated during build\n' > /opt/app/marker.txt
```

This uses POSIX shell-form `RUN`. `set -e` is not an absolute catch-all for every error; pipelines, command substitutions, and conditionals follow their own rules. `marker.txt` is created in the stage's filesystem at build time. When the container runs, the file is present (if included in the final image), yet **the write command never re-executes**.

### 7.3. Build cache hits do not prove dependencies are fresh

If `RUN apk add ...` or `RUN curl ...` hits cache, the builder reuses the cached layer without hitting the network. Rebuilding the same Dockerfile may skip fetching newer packages. Conversely, when cache invalidates, unpinned dependencies may pull newer versions even if source code did not change.

To improve reproducibility: pin base images/dependencies per policy; manage lockfiles and build context; define cache/rebuild policies; record versions/provenance **without secrets**; and test the final image rather than trusting `RUN` success alone.

### 7.4. Never start long-running daemons in `RUN`

`RUN my-server &` is not how runtime services are defined. Build-step processes are not runtime-managed processes after image creation. To launch an application at container start, configure `ENTRYPOINT`/`CMD` or an appropriate startup mechanism.

## 8. Build-time secrets differ from runtime secrets

Builds may need **read access to a private registry** to fetch dependencies; runtime needs **access to a database**. Those are two distinct purposes and secret scopes.

### 8.1. Why `ARG SECRET` and `ENV SECRET` are unsafe

Build args and `ENV` values can persist in image metadata, history/cache/provenance, or logs. Even deleting a secret file in a later `RUN` leaves the bytes inside earlier layers. A private key `COPY`'d into an image and deleted with `RUN rm` **is not guaranteed erased from prior layers**.

### 8.2. BuildKit secret mounts for build-only credentials

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Illustrative mount usage only; never hardcode secrets.
RUN --mount=type=secret,id=repo_token \
    test -s /run/secrets/repo_token
```

```sh
# BuildKit syntax when a team-managed secret file exists:
# docker build --secret id=repo_token,src=/secure/path/token.txt -t demo:secret-test .
```

BuildKit secret mounts keep secrets **out of persistent image layers** unlike regular files. Still, build commands **can write/print secrets** into artifacts, stdout, or logs, so there is no automatic immunity against leaks. Narrow scopes/permissions, never log secret contents, and manage build log/cache retention.

### 8.3. SSH mounts for private dependencies

BuildKit `RUN --mount=type=ssh` lets builds use an SSH agent without copying private keys into the image. The builder/runner needs properly provisioned SSH agent forwarding and verified host key trust. **Never disable host-key verification** to "fix" build errors.

### 8.4. Runtime secrets

Applications can receive secrets via orchestrator secret stores, protected file mounts, or identity-based secret providers. Runtime env injection is also common, though environment variables can be inherited by children, inspected via diagnostics with sufficient privileges, or printed accidentally by scripts. Never commit production passwords/API keys into Dockerfiles, `docker build --build-arg`, or labels.

**Policy example:** the builder holds a read-only registry token; runtime production holds a credential scoped strictly to the target database/service. Never share one token just because both variables are named `TOKEN`.

### 8.5. Check presence without printing values

```sh
if [ -n "${APP_TOKEN-}" ]; then
    printf 'Token configured\n'
else
    printf 'Token missing\n' >&2
fi
```

This checks **variable presence only**; it neither proves the token is valid/authorized nor turns environment variables into a fully secure secret store. Proper runtime secrets require narrow scope, rotation, auditing, and access control.

## 9. Multi-stage builds: keep tooling in build stages, keep runtime images lean

Multi-stage Dockerfiles let compilers/toolchains run in a builder stage and copy **only runtime artifacts** into the final stage. That trims unneeded runtime dependencies, though it does not replace vulnerability scanning and secret hygiene.

```dockerfile
# Framework-independent example creating a minimal demo script.
FROM alpine:3.21 AS builder
WORKDIR /work
RUN printf '#!/bin/sh\nprintf "ready\\n"\n' > /work/start.sh \
    && chmod 755 /work/start.sh

FROM alpine:3.21
WORKDIR /app
COPY --from=builder /work/start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

Shell commands in the builder create the script; the final stage gets only the copied file, **without all builder packages, caches, or secrets**. Still, if the copied artifact embeds secrets or malware, those transfer to the final image; audit what gets copied.

### 9.1. `COPY --from` vs. inheriting an entire stage

Starting `FROM ... AS builder` and then a fresh `FROM ...` starts the final stage from a new base image; only explicitly copied artifacts or files created in the final stage exist. `ENV` declared in the builder **does not transfer** to an independent final stage. If a stage instead starts with `FROM builder`, stage inheritance differs.

### 9.2. Runtime images lacking a shell are completely normal

Distroless or scratch final images can lack `/bin/sh`, `bash`, `ps`, and `curl`. For debugging, rely on logs, health checks, and platform-managed debug tooling; **do not demand installing a shell in production** merely out of habit for `docker exec -it ... sh`.

### 9.3. Build context and `.dockerignore`

The builder receives the build context; `COPY . .` risks pulling unwanted local files (secrets, tokens, caches, logs) into the image. Use `.dockerignore` and selective `COPY`. Yet `.dockerignore` is not a complete security boundary if secrets reside in a shared build context or remote builder. Ideally, **keep plaintext secrets out of the source/build context tree** when dedicated secret injection is available.

### 9.4. Build for the right target architecture

Build-time `TARGETPLATFORM`, `BUILDPLATFORM` (where BuildKit supports them), and runtime architecture govern native binaries. An x86-built image will not run natively on ARM if it contains only x86 binaries. Building multi-platform images or cross-compiling is a **build-time** choice, while schedulers select matching variants at deploy time.

## 10. `docker run`: configuring a single container instance

Conceptually, `docker run` **creates and starts** a container from an image with specified options. Flags for environment, port publishing, bind mounts, network, user, working directory, and resource limits never re-run the Dockerfile.

```sh
# Short-lived example requiring no host config changes:
docker run --rm --name demo-one \
  -e APP_MODE=staging \
  -w /work \
  --user 10001:10001 \
  alpine:3.21 \
  /bin/sh -c 'printf "mode=%s cwd=%s uid=%s\n" "$APP_MODE" "$PWD" "$(id -u)"'
```

These commands are **practice patterns**; the Docker daemon must permit container creation, the image must provide `/bin/sh` and `id`, and working directories behave per runtime rules. Mounting host paths or using UIDs lacking permissions changes outcomes. `--rm` deletes the container after exit (not the image), so omit it if you need to inspect a stopped container.

### 10.1. Same image, multiple runtime configurations

```sh
# Example image built and tagged per project:
docker run --rm -e APP_MODE=staging demo-app:v1
docker run --rm -e APP_MODE=production demo-app:v1
```

If the app reads `APP_MODE` at startup, the two containers behave differently. Yet **image artifacts/bytes** never change just from passing `-e`. For apps that baked API endpoints into build artifacts, runtime `-e` has no effect—how the app consumes configuration decides.

### 10.2. Runtime settings belong to the created container

Passing different flags in a later `docker run` does not mutate an already-running container. Changing environment, mounts, or ports typically requires **creating a new container** (Compose: recreate; Kubernetes: rollout/new Pod). A few runtime properties can be updated dynamically via specific APIs, yet never assume every container property is mutable live.

### 10.3. Image defaults are not security boundaries

Dockerfile `USER app` sets a default user; runtime `--user` can override it. Image `EXPOSE 8080` merely documents an intended port; runtime `-p` publishes it. `CMD` sets a default command that runtime arguments can override. Always inspect the **actual runtime deployment config**, not just the Dockerfile.

## 11. Runtime environment: `-e`, `--env-file`, and precedence

Docker CLI supports passing environment variables at container creation:

```sh
# Set a single variable:
docker run --rm -e APP_MODE=staging demo-app:v1

# Use a file of team-protected runtime variables:
docker run --rm --env-file ./app.env demo-app:v1
```

`--env-file` reads a **file from the client/CLI-side context**, not a file `COPY`'d into the image. Its entries populate the new container's environment. Any file holding secrets must have restricted permissions and stay out of Git and build contexts.

### 11.1. Override order in Docker CLI

A typical hierarchy:

```text
Image ENV defaults
      |
      +--> runtime --env-file
               |
               +--> explicit docker run -e KEY=value (takes precedence for same KEY)
```

When the same key appears in image `ENV`, env-file, and explicit `-e`, runtime overrides follow CLI rules, with explicit `-e` winning here. With multiple env files or overrides, establish internal policy and verify actual behavior on your Docker/Compose version.

### 11.2. `-e NAME` differs from `-e NAME=value`

Passing `docker run -e NAME` without `=value` tells Docker CLI to pull `NAME` from the client's current environment, with missing-variable behavior governed by the CLI contract. That creates an **implicit dependency on the terminal/CI host**. In serious automation, prefer explicit `-e NAME=value` populated from controlled config/secret stores or managed env files, and test missing/empty cases.

Note: `-e APP_TOKEN=...` can expose secrets in command-line arguments observable via process lists or logs by authorized users. Prefer dedicated orchestrator secret mechanisms when available.

### 11.3. Host environment does not automatically become container environment

```text
Host shell:
  export APP_MODE=staging

Container:
  does not inherit all host variables by default
  has only image defaults + runtime-injected/configured variables
```

Never infer from `echo "$APP_MODE"` on the host that the containerized app sees the same value. The Docker daemon, container runtime, container image, and container shell can each hold **different environments**.

### 11.4. Variables with spaces, dollar signs, or special characters

With a POSIX host shell:

```sh
docker run --rm \
  -e 'GREETING=Hello world' \
  -e 'LITERAL=$HOME' \
  alpine:3.21 printenv GREETING
```

**Host shell** quoting decides which arguments reach the Docker CLI. If a value is later evaluated inside a container shell, another layer of parsing/expansion occurs when that shell starts. Never assemble command strings passing user input through both host shell and `sh -c`; every parser layer increases injection risk.

## 12. Runtime storage: bind mounts, named volumes, and writable layers

Data and configuration files enter containers via several mechanisms:

| Mechanism | Data source | When to use | Cautions |
|---|---|---|---|
| Baked into image | `COPY`/build artifact | Code, static assets, fixed dependencies | Changing files normally requires rebuilding image |
| Writable container layer | Process writes to container filesystem | Temporary non-persistent data | Lost when container is deleted/recreated |
| Bind mount | Host path mounted into container | Dev source, host-managed configs | Permissions, paths, host coupling; source changes independently of image |
| Named volume | Volume managed by engine/driver | Persistent application data | Separate backup, ownership, driver, lifecycle |
| tmpfs mount | Memory-backed storage when supported | Short-lived sensitive temp data | Size limits and eviction; non-persistent by default |
| Orchestrator secret/config mount | Externally managed data | Runtime secrets/configs | File permissions, update semantics, reload policy |

### 12.1. Read-only bind mount example

```sh
# Host path /srv/demo/config must exist with appropriate permissions:
docker run --rm \
  --mount type=bind,src=/srv/demo/config,dst=/app/config,readonly \
  demo-app:v1
```

`readonly` applies to that mount per runtime semantics; it does not make the entire container filesystem read-only. The container can still write to other paths, networks, or writable volumes if permitted.

If a bind mount overlays a directory containing image files, **image files underneath the mountpoint are hidden** while running. This is a frequent reason for "the image had the config yet runtime cannot see it".

### 12.2. Named volumes for persistent data

```sh
# Example only; created volume has a lifecycle independent of the container.
docker run --rm \
  --mount type=volume,src=demo-data,dst=/data \
  demo-app:v1
```

`--rm` removes the container on exit yet **does not delete named volumes by default**. Named volumes need separate backup, quota, permission, and cleanup policies. Never treat `docker run --rm` as wiping everything written outside the image.

### 12.3. Permissions on mounted files do not come from image `COPY --chown`

`COPY --chown=app:app` sets ownership of files **copied into the image** on Linux, yet when runtime mounts a host directory over that path, the **mounted content's** ownership and permissions govern access. UID/GID mapping, ACLs, SELinux labels, rootless/userns, and Windows filesystem semantics complicate this further.

Never "fix" mounted volume permission errors by running the whole app as root or running `chmod -R 777`. Provision appropriate user/group/ACL/volume permissions.

### 12.4. Mounts do not re-run `RUN`

Suppose an image builds `/app/config/default.yml`. Mounting a runtime config directory over `/app/config` hides the image's default file; the build step that created it **never re-runs to restore it**. Merging defaults with user configs requires explicit startup logic and clear policy, rather than expecting Docker to blend two directories.

## 13. `USER`, `WORKDIR`, and runtime process privileges

`USER` and `WORKDIR` set defaults in image config via the Dockerfile. Runtime can override them with `docker run --user` or `-w`. These are two distinct layers:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app \
    && mkdir -p /app && chown app:app /app
USER app
WORKDIR /app
CMD ["id"]
```

```sh
# On an image built from that Dockerfile:
docker run --rm demo-user:example
docker run --rm --user 10000:10000 -w /tmp demo-user:example
```

`addgroup`/`adduser` are Alpine/BusyBox utilities, not portable verbatim to every Linux image. `USER app` sets the default identity; `docker run --user` picks a different UID/GID. The process needs permissions on its paths/mounts; `-w /tmp` only sets cwd without granting extra rights.

### 13.1. Build-time user vs. runtime user

Placing `USER app` **before** a privileged `RUN apk add ...` causes the build step to fail for lacking rights. Typically, install packages and prepare files under an appropriate build identity, adjust ownership, and then switch to an unprivileged `USER` for runtime. Still, root inside a container does not equate to unrestricted host root; evaluate user namespaces, capabilities, and mounts.

### 13.2. Image defaults do not override orchestrator policy

Kubernetes `securityContext.runAsUser`, runtime flags, and admission policies can override or constrain identity. Some platforms enforce random UIDs to reduce risk. Never assume an `/etc/passwd` entry exists for the runtime UID or that `/home/app` is always writable; design directory permissions around the platform's UID/GID/group policy.

### 13.3. Privileges and filesystem policies still matter

`USER app` reduces privileges yet **is not a full sandbox**. Capabilities, privileged mode, host sockets/mounts, filesystem ACLs, network policies, and seccomp/MAC still determine effective capabilities. A non-root process can still damage any resource it has write permission to.

### 13.4. Runtime mounts can override image ownership

Even if `/app/data` had `chown app` in the image, mounting a host path onto that directory puts the mounted path's permissions in charge of read/write access. Never expect a Dockerfile `chown` to fix host volume permissions. Provision mounted storage for the runtime identity.

## 14. Networks, ports, and resource limits are runtime configuration

A Dockerfile can declare `EXPOSE 8080` to document which port the application expects to use. It **does not publish a host port**.

```dockerfile
FROM alpine:3.21
EXPOSE 8080
CMD ["sleep", "60"]
```

```sh
# Syntax illustration only; image must actually run a server listening on port 8080:
docker run --rm -p 127.0.0.1:18080:8080 demo-server:v1
```

`-p 127.0.0.1:18080:8080` requests publishing host loopback port 18080 to container port 8080 in standard Docker environments. **Having a port mapping does not prove a service is listening** or that host firewalls/network policies allow traffic. Host IP binding and external reachability depend on Docker Engine/network/host configuration.

### 14.1. `EXPOSE` is only metadata

- `EXPOSE 8080`: documents the container's intended port; opens no host firewall rules.
- `-p HOST:CONTAINER`: explicitly publishes per runtime policy.
- `-P`: publishes `EXPOSE`d ports to runtime-chosen host ports.
- Docker Compose `ports` and Kubernetes Service/Ingress have their own configurations.

Never hardcode host ports into images; one image can serve many instances with different mappings.

### 14.2. Network namespaces and service names

Applications should use runtime `DB_HOST` instead of hardcoding `localhost` in images. Inside a container's network namespace, `localhost` normally points to **the container itself**, not databases on the host or in sibling containers. In Compose/Kubernetes, DNS/service discovery follows network and orchestrator contracts.

### 14.3. Runtime resource limits and observability

```sh
# Example syntax; do not run against someone else's image:
docker run --rm --memory=256m --cpus=1 demo-worker:v1
```

Resource limits depend on Docker/host OS and cgroups/job objects enforcement. **A process can be OOM-killed** even after building and starting cleanly. Never treat image metadata as guaranteed resources; monitor runtime exit reasons/metrics and set sensible quotas.

### 14.4. Image health checks vs. application readiness

Dockerfiles provide `HEALTHCHECK` to define container checks in supporting Docker runtimes, yet an image cannot guarantee service readiness by itself. Health checks can be overridden or disabled at deploy time. Kubernetes separates readiness/liveness/startup probes with distinct mechanics. Never treat a log line `Ready` or shell prompt as sole proof; test actual APIs/ports/operations.

## 15. `CMD` and `ENTRYPOINT`: "what to run" and "which args to pass"

These two instructions set the image's **default startup configuration**. Unlike `RUN`, they do not execute at build time; runtime uses them to start the container process.

### 15.1. No ENTRYPOINT: CMD is the default command

```dockerfile
FROM alpine:3.21
CMD ["echo", "default command"]
```

```sh
docker run --rm demo-cmd:v1
docker run --rm demo-cmd:v1 echo overridden
```

The second command replaces default `CMD` with `echo overridden` without altering the image. Executable paths and arguments resolve against the container's OS/environment.

### 15.2. ENTRYPOINT + CMD in exec form

```dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo"]
CMD ["default message"]
```

```sh
docker run --rm demo-entry:v1
docker run --rm demo-entry:v1 "custom message"
```

When `ENTRYPOINT` is exec form, `CMD` provides **default arguments** to the entrypoint. `docker run IMAGE ARG...` replaces the `CMD` arguments while keeping the entrypoint unless overridden with `--entrypoint`.

### 15.3. Shell-form ENTRYPOINT has notable consequences

```dockerfile
# Anti-pattern when PID 1 must receive signals directly:
# ENTRYPOINT my-server --port "$PORT"

# Usually preferable when args are static:
ENTRYPOINT ["/usr/local/bin/my-server"]
CMD ["--port", "8080"]
```

Shell-form `ENTRYPOINT` normally runs under a shell, affecting how `CMD`/CLI args pass and how signals arrive. For servers needing `SIGTERM` for graceful shutdown, exec form helps make the main binary the runtime-managed process. If shell initialization is needed, use a short entrypoint script ending in **`exec "$@"`** per Bash/POSIX to replace the shell with the app process.

### 15.4. Exec form does not automatically expand shell variables

```dockerfile
ENV APP_PORT=8080
CMD ["echo", "$APP_PORT"]
```

In this exec form, `echo` receives literal `$APP_PORT` (unless **the program itself** interprets it). To read environment variables, apps should use language environment APIs; or if shell expansion is genuinely required:

```dockerfile
CMD ["sh", "-c", "exec my-server --port \"$APP_PORT\""]
```

This shell pattern requires `sh` and `my-server` in the image and strict control of variable/argument values; never interpolate untrusted user input into command text without boundaries. `exec` inside the shell replaces the shell process with `my-server` if exec succeeds.

### 15.5. Overriding entrypoint can break image invariants

`docker run --entrypoint ...` helps with debugging, yet can skip directory setup, config validation, or privilege dropping expected by the image before starting the server. If a deployment must override the entrypoint, review security/initialization impact rather than treating it as swapping a command string.

## 16. PID 1, signals, and lifecycle: build-time shell differs from runtime process

A container is usually considered running as long as its **main process** stays alive. That main process holds PID 1 in the container's PID namespace in standard deployments. It is not just a command line: it handles stop signals and child/zombie processes where applicable.

### 16.1. Shell wrapper without `exec` can block signals from reaching the app

```sh
#!/bin/sh
# Anti-pattern for a server needing graceful shutdown:
my-server --port 8080
```

Here the shell script may be PID 1 with `my-server` as a child. Signals sent to container PID 1 **are not automatically forwarded properly** by shells to all children/jobs. When no post-command cleanup is needed in the script, prefer:

```sh
#!/bin/sh
set -eu
exec my-server --port 8080
```

`exec` replaces the shell process with the app executable rather than keeping an extra shell running alongside. The app still needs its own signal handling; `exec` **does not inject** cleanup logic into the app.

### 16.2. `docker stop` and exit status

In standard Docker Engine setups, stop sends a stop signal (commonly `SIGTERM` for Linux containers unless configured otherwise), waits a grace period, and then sends a stronger kill signal if still running. Dockerfile `STOPSIGNAL` and runtime options affect the signal used. Windows containers follow different semantics from Linux signals.

Automation should:

1. Define a **graceful shutdown** policy with a bounded timeout.
2. Record status/cancellation and verify data flushed.
3. Never treat stopping a container as proof business work succeeded.
4. Capture exit code and termination reason from the runtime/orchestrator.

### 16.3. PID 1 and zombie process reaping

PID 1 also carries special responsibility for orphaned/exited child processes in certain container models. If an app spawns many grandchildren without reaping them, zombies accumulate. Docker provides `--init` using a lightweight init to assist with signals/reaping where appropriate, or you can use an explicit process supervisor. **Never try to solve every lifecycle error by adding a shell wrapper.**

### 16.4. Health checks differ from exit codes

A server can stay alive while its API stops responding; health checks detect that when configured. Conversely, a batch job **intentionally exiting 0** after finishing is normal even though the container does not stay running. Never use "container still running" as the success criterion for one-shot jobs; verify exit code, artifacts, and postconditions.

## 17. Docker Compose: `.env`, `env_file`, and `environment` are not equivalent

Compose groups multi-service runtime config in a YAML file. A frequent confusion is that Compose's `.env` primarily provides **values for interpolation inside the Compose model**, whereas `env_file` and `environment` declare the container's runtime environment.

### 17.1. Compose example using variables for image selection and runtime env

```yaml
services:
  web:
    image: "example/web:${APP_TAG:-dev}"
    environment:
      APP_MODE: "${APP_MODE:-staging}"
      LOG_LEVEL: "info"
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Compose substitutes `APP_TAG` into the **selected image tag** before pulling/creating, while `APP_MODE` enters the web container's **runtime environment** because it is explicitly declared under `environment`. The `:-` operator follows Compose interpolation semantics; do not conflate it with Bash parameter expansion while reading YAML.

If `.env` defines `APP_MODE=production`, Compose uses it for interpolation per Compose CLI precedence rules. Yet **not every variable in `.env` enters the container unless `compose.yaml` references or declares it**.

### 17.2. `env_file` injects into the container

```yaml
services:
  worker:
    image: example/worker:dev
    env_file:
      - ./worker.env
    environment:
      LOG_LEVEL: debug
```

Compose reads `worker.env` as an environment source for the `worker` service per supported format. `LOG_LEVEL` declared directly under `environment` takes higher precedence than the same key in `env_file` per Compose rules. Image `ENV` defaults apply only to keys not overridden at runtime.

Default `.env` (for interpolation) and `env_file` (for container environment) **both look like `key=value` files**, yet serve different roles. Exact syntax, escaping, quoting, and precedence vary across Docker CLI, Compose, and versions; never write a custom env-file parser assuming all tools match.

### 17.3. Precedence matrix across tools

| Source | Docker CLI `docker run` | Docker Compose |
|---|---|---|
| Image `ENV` | Default if not overridden | Default if service does not override |
| `--env-file` | Injects container env | Compose uses service `env_file` |
| Explicit `-e NAME=value` | Overrides runtime env | Compose `environment`, and `docker compose run -e` for one-off runs |
| Compose `.env` | Not a default `docker run` mechanism | Compose CLI interpolation source depending on context |
| Host shell env | Can supply value via `-e NAME` | Can act as interpolation source with its own precedence |
| Build `ARG` | Used during `docker build`, not auto-injected | `build.args` used for build, distinct from runtime env |

Do not state a single universal precedence order across **all** tools. In Compose, exact runtime env precedence also depends on shell/`.env` interpolation, `docker compose run -e`, env files, and image defaults. When keys collide, inspect the **resolved Compose model** and test an actual container.

### 17.4. `docker compose config` inspects resolved configuration

```sh
# Use only on a reviewed demo Compose project:
docker compose config
```

This prints the Compose model after merging and interpolation, helping catch wrong image tags, ports, mounts, and env variables before launch. **Caution:** output can include sensitive config values including runtime env; never post raw output to public CI logs.

### 17.5. Changing `.env` does not update an already-running container

If you edit a Compose file or `.env` after `docker compose up`, running containers do not pick up the new environment merely because host files changed. You usually need Compose to **recreate** the service/container per deployment procedure; some mounted files update live, yet the app must still support reloading. Never assume **`docker compose restart` = reloading new Compose config** in all cases.

## 18. Kubernetes: image chosen in deployment, config injected into Pod

Kubernetes uses a pre-built image and configures Pods at creation: `image`, `env`, `envFrom`, `volumeMounts`, `resources`, `securityContext`, `command`, and `args`.

### 18.1. Workload example with ConfigMap reference

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-worker
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-worker
  template:
    metadata:
      labels:
        app: demo-worker
    spec:
      containers:
        - name: worker
          image: example/worker:1.0
          env:
            - name: APP_MODE
              value: "production"
            - name: DB_HOST
              valueFrom:
                configMapKeyRef:
                  name: worker-config
                  key: dbHost
          resources:
            requests:
              memory: "64Mi"
            limits:
              memory: "256Mi"
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
```

This is an illustrative schema: `worker-config` must exist in the namespace and the image must support UID 10001. `example/worker:1.0` is not a verified artifact. `env` from ConfigMap populates runtime environment for **new** processes and does not live-update running processes.

### 18.2. ConfigMaps and Secrets are not image layers

ConfigMaps hold non-secret configuration; Secrets are separate objects for sensitive data requiring proper access controls. Both can be injected as env variables or volumes. Never assume "using a Kubernetes Secret" automatically gives encryption-at-rest, least-privilege RBAC, or immunity from API/diagnostic exposure; inspect cluster policy.

**Reload difference:** environment from ConfigMaps/Secrets does not update in running processes. Projected volume contents **can** update via runtime with latency and caveats (such as `subPath` skipping normal volume updates). The app itself must reload if needed.

### 18.3. `command` and `args` are runtime overrides

Kubernetes `command` and `args` roughly override the image's entrypoint and arguments. They do not automatically run as a Bash script just because they contain `|`, `&&`, or `$VAR`. To use shell syntax, explicitly pick a shell executable **present in the image**, then manage quoting, PID 1, and signals.

### 18.4. Schedulers/reconcilers do not rebuild images

When a rollout updates env, `securityContext`, or resource limits, Kubernetes normally creates **new Pods/containers** matching the new spec; it never rebuilds the image from a Dockerfile. However, mutable tags can point to different images and `imagePullPolicy` controls pulls; pin digests/provenance per release policy.

### 18.5. Pod-scoped runtime security and storage

`securityContext` and Pod specs set UID/GID/capabilities/filesystem groups depending on platform. PersistentVolumeClaims, ephemeral volumes, and network policies are managed by the orchestrator. Mounted volume permissions must match the runtime UID/GID/ACLs, not just what `chown` set in the image.

## 19. Designing one image for staging and production

Suppose an HTTP service needs a controlled binary version, listening port 8080, environment-specific log level and database endpoint, plus data volumes and secrets provisioned per environment.

### 19.1. Classifying data by lifecycle phase

| Information | Proper phase | Why |
|---|---|---|
| Source revision, dependency lockfile | Build | Defines the artifact |
| Compiler target, optimizations | Build | Affects binary bytes |
| Base OS/runtime libraries | Build | Part of image filesystem |
| Default `APP_HOME` | Image `ENV/WORKDIR` | Shared non-secret default |
| Default `ENTRYPOINT` | Image config | Standard startup mechanism |
| `APP_ENV`, `LOG_LEVEL` | Runtime | Varies per deployment |
| `DB_HOST` | Runtime | Environment-specific service discovery |
| Database credentials | Runtime secret | Never belongs in image/build args |
| Host port/network policy | Runtime | Infrastructure-dependent |
| Data volume/backup policy | Runtime/storage | Persistence separate from image |
| CPU/memory limits | Runtime | Quota/demand-dependent |
| Image digest | Release manifest | Pins artifact and rollback |

### 19.2. Immutable, credential-free image

```dockerfile
# Schematic: ./server must exist and match the target OS/architecture.
FROM alpine:3.21
WORKDIR /app
COPY ./server /app/server
RUN chmod 755 /app/server
USER 10001:10001
ENV APP_PORT=8080
EXPOSE 8080
ENTRYPOINT ["/app/server"]
```

**Do not run as-is without `./server`.** In real projects, compile the artifact in a builder stage, verify architecture and libraries, ensure UID 10001 can read/execute the binary, and grant proper write permissions on output paths.

### 19.3. Same image, different runtime configs

```sh
# Staging illustration (assuming image tag was already built):
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=debug \
  -e DB_HOST=staging-db.internal \
  -p 127.0.0.1:18080:8080 \
  demo-server:release
```

Production normally uses dedicated orchestrator configs, secrets, mounts, networks, and limits. **"One image across environments"** works only if the application **reads config from environment/files/mounts at runtime**, never baking URLs or tokens into static assets/binaries at build time.

### 19.4. Build once, deploy many

```text
Source + lockfiles
   -> Build image digest D
   -> Scan + unit/integration tests
   -> Approve digest D
   -> Staging: digest D + staging config/secret/volume
   -> Production: digest D + production config/secret/volume

Rollback: previous approved digest + compatible runtime config/data policy
```

This reduces artifact drift across environments. Still, identical image digests **do not guarantee identical behavior**: database schemas, networks, secret scopes, mounts, and runtime flags can differ. Release testing must include the **target runtime environment**.

### 19.5. When must a different image be built?

If code must be compiled for a different CPU/OS, compile-time flags, or static frontend assets with endpoints baked in at build time, a separate artifact is needed. Define the **explicit contract**: which config fields update via redeploy/recreate, which require rebuild, and how new artifacts are verified.

## 20. Runbook: build passes yet container runs with wrong config

Runtime failures must be analyzed across layers rather than jumping straight to editing the Dockerfile or enabling root.

### Step 1 — Identify the exact deployed image

```sh
# Read-only; replace image/container names with authorized targets:
docker image inspect demo-app:v1
docker inspect demo-container
```

`docker image inspect` reports image config; `docker inspect` reports container instance and runtime settings. **Both can print env/secrets or sensitive metadata**; restrict output access and avoid pasting verbatim into public tickets.

Never compare only the `latest` tag: mutable tags can drift. In release pipelines, compare **digests, provenance, and deployment revisions**.

### Step 2 — Separate image config from container config

Fields to compare depending on Docker Engine:

```text
Image:
  Config.Env, Config.User, Config.WorkingDir
  Config.Entrypoint, Config.Cmd, Config.ExposedPorts

Container:
  Config.Env, Config.Entrypoint, Config.Cmd
  HostConfig.Binds / Mounts, PortBindings
  HostConfig.Memory / NanoCpus
  Process labels/status/exit code
```

These are common descriptive field names, **not an immutable schema contract across all runtimes/versions**. If the container lacks expected `APP_MODE`, inspect **deployment injection**, not just the Dockerfile.

### Step 3 — Inspect the real process, not only metadata

```sh
# Only when container has appropriate tools and you are authorized:
docker exec demo-container printenv APP_MODE
docker top demo-container
docker logs --tail 100 demo-container
```

`docker exec` works only on running containers containing the binary; distroless images may lack shells/`printenv`. `docker logs` reflects container output per logging driver/config, not necessarily file-based app logs. Never print secret variables or send sensitive logs to public locations.

### Step 4 — Verify mounts and permissions

If the app sees unexpected files:

1. Check mount source/destination and read-only flags.
2. Check whether a mount **shadows an image file** at the same path.
3. Compare runtime UID/GID against mounted directory owner/ACLs.
4. Confirm whether volume persistence is expected.
5. Never run `chown -R` or `chmod 777` on host volumes just for quick testing.

### Step 5 — Verify process startup, signals, and failure reason

Immediate exit can stem from wrong `CMD`/`ENTRYPOINT`, missing executable, architecture mismatch, permission denied, missing required config, or intentional exit. A "running yet unresponsive" container can stem from listen address, port publishing, health/readiness, network policy, or deadlock. Capture **exit code, stderr, runtime state, and health metrics** instead of guessing from a shell prompt.

### Step 6 — Controlled reproduction

Use a redacted copy of config in a demo environment, pin the exact image digest, vary one runtime parameter at a time, and record results. Never test with production credentials or mount production data into a broad debug container. Clean up test volumes/containers per policy; never run delete commands on real resources without confirming ownership.

### 20.1. Symptom → common root-cause table

| Symptom | What to inspect | Distinction |
|---|---|---|
| `ARG VERSION` right at build, absent at runtime | `ARG` does not become `ENV` | Image config vs. runtime env |
| `RUN export X=y` missing in next `RUN` | Process env does not persist | Use `ENV` or build arg intentionally |
| `ENV APP_MODE` right in image, app sees different value | `docker run -e`/Compose/K8s override | Inspect runtime config |
| File present in image disappears at run | Bind/volume shadows mountpoint | Inspect mounts |
| Cannot write to mounted path | Runtime UID/GID/ACLs | Provision permissions |
| Container exits immediately | CMD/ENTRYPOINT/exec perms/config | Exit code/stderr |
| App misses `SIGTERM` | Shell wrapper/PID 1/signal handling | Exec form, trap/exec/init policy |
| `EXPOSE 8080` yet host cannot reach | `EXPOSE` does not publish | `-p`, listener, firewall |
| Edited `.env` yet app stays unchanged | Old container/process not recreated | Deployment restart/recreate semantics |
| Build still uses old package | Cache/lockfile/base tag | Pin/rebuild policy |
| Prod differs from staging with same digest | Runtime config/secrets/storage/network | Diff deployment manifests |
| Compose `.env` missing inside container | Interpolation vs. env injection | `environment`/`env_file` |

## 21. Security and reproducibility boundaries to check

Build and runtime present **two separate attack surfaces**, though a build defect becomes a runtime failure if the artifact ships unwanted code or config.

### 21.1. Trust in build context, base images, and toolchains

A Dockerfile running `COPY . .` can accidentally pull sensitive files into the context/image, or `RUN curl ... | sh` executing an unpinned remote script can alter the image unexpectedly. Review base image sources, signatures/provenance where supported, digests/lockfiles, dependency integrity, and copied file lists.

Build caches can retain intermediate artifacts, logs, and metadata; **do not treat a cache server as a default secret vault**. On remote CI builders, restrict access to build context and caches.

### 21.2. Runtime overrides can break image policies

Even if a Dockerfile sets `USER 10001`, deployments can override the user, attach writable host mounts, enable privileged mode, use special networking, or mount admin sockets. "Non-root in the image" cannot compensate for overly broad runtime privileges.

Conversely, an image defaulting to root may be forced non-root by an orchestrator, failing if file/directory permissions mismatch. The right pattern is **designing images for least privilege and enforcing consistent runtime policies**.

### 21.3. Runtime environment can be exposed

`docker inspect`, `docker compose config`, Pod specs, or logs can hold or expose env values. Restrict access to the Docker socket/API and orchestration clusters: anyone controlling the runtime typically holds major influence over workloads or the host. Never run full `printenv` in production debug scripts.

### 21.4. Paths, shell quoting, and expansions span three spaces

A Docker command run on a host can pass through:

```text
Host shell           Docker CLI/parser            Container shell/app
   "$VAR"                -e NAME=value              reads getenv("NAME")
  quote/glob             env-file/flags             or sh -c "$NAME"
  & / | / >              image, mounts, ports       PID1, argv, stdout/stderr
```

On a PowerShell host, `$env:APP_MODE` and native argument quoting differ from POSIX Bash. A Windows Docker host can still run Linux containers using POSIX `/bin/sh`; **the host shell is not the container shell**. Strings containing `$VAR`, `%VAR%`, or `&` must be parsed at the right layer without concatenating user input into unnecessary `sh -c`/`cmd /c` wrappers.

### 21.5. Runtime config cannot "un-leak" secrets after logging

A secret injected at run time can still be written to files, logs, or crash dumps by the process. Separating build secrets from runtime secrets only limits exposure if **the application avoids persisting/printing** them. Enforce masking, retention, permissions, rotation, and incident response policies.

### 21.6. Data can outlive container deletion

Deleting a container does not automatically remove named volumes, host bind mounts, external databases, registry artifacts, build caches, or logs. Manage lifecycles of **images, containers, volumes, secrets, and external storage** independently. Never run broad cleanup commands (like prune/volume delete) on shared hosts without verifying ownership.

## 22. Build-time vs. runtime test matrix

Good tests distinguish **effects on the artifact** from **effects on an instance**. Never stop at "docker build succeeded".

| Test case | Action / input | Expected verification |
|---|---|---|
| `ARG` changes | Build with `--build-arg VERSION=...` | `RUN`-generated artifact/file changes per policy |
| `ARG` not promoted to `ENV` | Run image without injecting that var | No automatic runtime env from `ARG` |
| `ENV` default | `ENV APP_MODE=production` | Runtime sees default when un-overridden |
| `ENV` override | `docker run -e APP_MODE=test` | New container sees `test`; image unchanged |
| `RUN export` | `RUN export X=1` then next `RUN` | `X` does not persist |
| `WORKDIR` | Dockerfile `WORKDIR` vs. `docker run -w` | Runtime `-w` overrides instance default |
| `USER` | Dockerfile `USER` vs. `--user` | Verify actual UID and mount permissions |
| `CMD` override | Image `CMD`, run `IMAGE command` | Default `CMD` replaced cleanly |
| `ENTRYPOINT` args | Exec-form `ENTRYPOINT` + `CMD` | Args passed cleanly, no quoting errors |
| Shell form vs. exec form | Contains `$PORT` | Expansion follows the right parser, not accidental literal |
| `EXPOSE` without publish | Image only uses `EXPOSE` | Host port not opened automatically |
| Port mapping | `-p HOST:CONTAINER` | Server listens properly and network policy permits |
| Bind mount | Runtime mount over `/app/config` | Underlying image files shadowed as expected |
| Named volume | Container recreated | Data persists per policy, independent of writable layer |
| Build secret | BuildKit mount | Zero secrets inside final artifact/logs |
| Runtime secret | Secret injected | Received solely by right process, never logged |
| Cache hit/miss | Dependency/lockfile changes | Rebuilds per policy, right version |
| Multi-stage | Selective copy from builder | Final image lacks build-only tools/secrets |
| Image digest | Same digest in two envs | Identical artifact, distinct runtime config |
| Compose interpolation | `.env` edited | Resolved model accurate, declared vars enter container |
| Compose `env_file` | Same key in `environment` | Precedence matches Compose rules |
| K8s ConfigMap env | Update object after Pod runs | Running process env does not auto-update |
| Health/readiness | Service broken while process lives | Probe detects per contract |
| SIGTERM/PID1 | Stop container | Graceful shutdown or controlled failure |
| Resource pressure | Tight memory limit | OOM/exit reason reported and handled |
| OS/shell mismatch | Linux shell syntax in Windows container | Tests catch non-portability |
| Missing runtime secret | Omit required token | App fails fast, no build-time fallback |

### 22.1. Unit tests vs. integration tests

**Unit tests** verify env parsing, default values, validation, output schemas, and startup error handling in the app. **Integration tests** build the real image, start containers with real flags/mounts/networks, and check process exit, env, files, permissions, health, signals, and resource limits.

You do not need production tokens or host admin rights to test. Use isolated test projects/registries/namespaces, dummy secrets, and demo storage.

### 22.2. Verifying config without exposing secrets

Never publish raw `docker inspect` or `docker compose config` output when sensitive env exists. Tests should verify **presence/absence, non-secret allowlisted values, non-leaking hashes/metadata**, and application behavior. To verify a secret works, run an authorized authentication check and log status rather than printing the token.

### 22.3. Testing negative cases

A reliable system must handle:

- Missing runtime `DB_HOST`, missing config file, or uninjected secret.
- Read-only mounted path when the app tries to write; UID lacking permissions.
- Container stopped mid-flight, or startup exceeding deadline.
- Port already bound, network policy blocking traffic, or broken DNS/service discovery.
- Image tag pointing to wrong digest or incompatible architecture.

The expectation is **controlled failure with clear observability**, never silent overwrites, privilege escalation, or printing secrets to debug.

## 23. Scenario exercises with answers

### Exercise A — Build arg missing at runtime

**Scenario:** Dockerfile sets `ARG APP_VERSION=1.2.3`. Build succeeds, yet container `printenv APP_VERSION` finds nothing.

**Answer:** `ARG` is a build-time variable scoped to the Dockerfile and **does not automatically become runtime environment**. If a non-secret runtime default is needed, explicitly declare `ENV APP_VERSION=...`; if it varies per deployment, inject via `docker run -e` or the orchestrator.

### Exercise B — `RUN export` does not carry across multiple `RUN` steps

**Question:** Why does `RUN export MODE=debug` followed by `RUN echo "$MODE"` fail to print `debug`?

**Answer:** Each `RUN` runs in a separate build process/step; `export` only affects the environment of that step's process and its descendants, without persisting metadata. Use `ENV` to carry variables to subsequent steps, or `ARG` for stage-scoped build parameters.

### Exercise C — Effect of `docker run -e`

**Scenario:** Image has `ENV APP_MODE=production`, yet you run `docker run -e APP_MODE=staging`.

**Answer:** The **new** container sees `APP_MODE=staging` via runtime override; the image retains its `production` default. Another container launched without overrides still gets `production`.

### Exercise D — Does runtime env modify a build-generated file?

**Scenario:** A build step writes `/app/version.txt` from `ARG VERSION=1`; later you run the image with `-e VERSION=2`.

**Answer:** No. `-e` injects environment only into the new instance; it **never re-runs build steps** or modifies already-built files. If config files must be generated per startup, implement explicit safe runtime initialization.

### Exercise E — Build-time vs. runtime for database host?

**Answer:** Normally **runtime**, because DB endpoints differ across staging/production and are not invariant binary bytes. Inject via environment/config mount/service discovery. Never bake production usernames/passwords into images.

### Exercise F — Is a secret safe in `ARG PASSWORD`?

**Answer:** No. `ARG` can leak in build metadata, logs, cache/provenance, or artifacts. Use BuildKit secret/SSH mounts for build-only credentials and runtime secret providers for runtime secrets. In both cases, ensure the app does not log or persist secrets.

### Exercise G — Why is `COPY private-key; RUN rm private-key` dangerous?

**Answer:** Once copied into an earlier layer, deleting the file in a subsequent layer only adds a new diff layer without erasing bytes from prior layers or cache. Secrets must stay out of build contexts and image layers; inject via dedicated mechanisms.

### Exercise H — Does `EXPOSE 8080` open host port 8080?

**Answer:** No. `EXPOSE` primarily records metadata about the intended port. Actual port publishing must be configured by runtime/orchestrator (e.g., `-p`). Even with port mapping, the service must **listen on the right address/port** and network policy must permit traffic.

### Exercise I — Does `CMD ["echo", "$APP_MODE"]` expand variables?

**Answer:** Not automatically. Exec-form `CMD` passes literal `$APP_MODE` to `echo`. Have the app read environment directly, or explicitly launch `sh -c` with proper input and signal design.

### Exercise J — How do `ENTRYPOINT` and `CMD` interact?

```dockerfile
ENTRYPOINT ["echo"]
CMD ["hello"]
```

**Question:** Running `docker run IMAGE goodbye`, what does the process normally execute?

**Answer:** With exec-form `ENTRYPOINT`, runtime keeps `echo` and passes `goodbye` in place of default `CMD` arguments. Valid image tag/command and actual binary must still exist.

### Exercise K — Can a shell wrapper keep a container from stopping cleanly?

**Scenario:** `ENTRYPOINT` runs `/bin/sh -c "my-server"`, yet the service does not receive `SIGTERM` cleanly.

**Answer:** The shell can become PID 1 and fail to forward signals or reap children as expected. Use exec-form `ENTRYPOINT` invoking the server directly, or a startup script ending in `exec my-server ...`, tested with graceful shutdown, timeouts, and init policy.

### Exercise L — Does multi-stage preserve the builder's `ENV`?

**Scenario:** Builder stage sets `ENV BUILD_MODE=debug`; final stage starts independently with `FROM alpine:...`.

**Answer:** Environment metadata is not inherited automatically from an independent builder stage. Only explicitly copied files/artifacts or items created in the final stage exist. If the final stage instead uses `FROM builder`, inheritance differs.

### Exercise M — Bind mount hides an image config file

**Scenario:** Dockerfile runs `COPY config/default.yml /app/config/default.yml`, yet mounting a host directory at `/app/config` hides that file at runtime.

**Answer:** Bind mounts **shadow image contents at the mountpoint**. Inspect with `docker inspect` and check mount source/destination instead of blindly rebuilding or running `chmod`. Decide clearly between image defaults and runtime mounts.

### Exercise N — Does `COPY --chown` change host bind-mount permissions?

**Answer:** No. It sets ownership on files copied into the image per image semantics. Runtime bind mounts expose **host files/directories**, governed by source UID/GID/ACLs and platform mappings. Provision mounted storage for the runtime identity.

### Exercise O — Does `docker run --rm` delete named volumes?

**Answer:** `--rm` deletes the container after exit; it **does not delete named volumes by default**. Volumes have separate lifecycles, backups, and cleanup. Never run broad prune/delete commands on shared hosts without confirming ownership.

### Exercise P — Does Compose `.env` automatically enter containers?

**Answer:** Not all variables. Compose normally uses `.env` for **Compose model interpolation**; injecting runtime env into a container requires `environment`/`env_file` or equivalent directives. Inspect `docker compose config` (protecting sensitive output) and test actual runtime behavior.

### Exercise Q — Does updating a Kubernetes ConfigMap change a running process's env?

**Answer:** No. Environment is injected when the container process starts. For ConfigMap/Secret volumes, runtime may update files with delay and exceptions; the app must reload them. Updating the deployment spec creates new Pods rather than rebuilding images.

### Exercise R — Why does `localhost` inside a container miss the host DB?

**Answer:** `localhost` points to loopback inside the **container's own network namespace**. Host or sibling-container databases have separate addresses/service discovery. Runtime config must supply `DB_HOST` per network/orchestrator instead of baking host-specific addresses into the image.

### Exercise S — Is Dockerfile `USER app` enough against runtime privilege escalation?

**Answer:** Insufficient alone. Runtime can override user, mount host sockets, grant capabilities, enable privileged mode, attach writable `hostPath`s, or grant broad networking. Review both image policy **and** deployment runtime `securityContext`/flags/ACLs/secret scopes.

### Exercise T — Designing a verifiable release

**Task:** One app runs the same binary in staging and production. List what belongs in build, runtime, and observability, plus one negative test.

**Answer:** **Build**: source revision, dependency lockfile, base image digest, binary, and default `ENTRYPOINT`. **Runtime**: `APP_ENV`/`DB_HOST`, provider-supplied secrets, volumes, network, UID, ports, CPU/RAM, health/readiness policy. **Audit**: image digest, deployment revision, config reference, timestamps, exit status, redacted logs, and readiness state. **Negative test**: omit DB credentials or mount volume read-only; the app must fail cleanly without escalating privileges or printing secrets. The exact same digest must be tested against both staging and production configs.

## 24. Image/container build and deployment checklist

### 24.1. Before building

- [ ] Identified **invariant contents for the image**: code, dependencies, binaries, static assets.
- [ ] Selected/pinned base image per policy; verified OS, architecture, and version.
- [ ] Used Dockerfile `ARG` only for **non-secret** build parameters.
- [ ] Used Dockerfile `ENV` only for **non-secret** runtime defaults, never production credentials.
- [ ] Kept `RUN` steps self-contained, never assuming process/env state persists across steps.
- [ ] Declared sensible `WORKDIR`, `USER`, and `CMD`/`ENTRYPOINT`.
- [ ] Never `COPY`'d tokens, secret `.env` files, or private keys into image/context.
- [ ] Used **BuildKit secret/SSH mounts** for build-time credentials and bounded logs/caches.
- [ ] Reviewed build context, `.dockerignore`, lockfiles, build cache, and multi-stage artifacts.
- [ ] Checked build reproducibility, image provenance, vulnerability policy, and SBOM if required.

### 24.2. Before running containers

- [ ] Selected exact **image digest/release**, not only a mutable tag.
- [ ] Explicitly declared runtime env, config files, and secret references.
- [ ] Distinguished Compose `.env` interpolation from `env_file` and `environment`.
- [ ] Matched runtime user/UID/GID and mounted volume ACLs/permissions.
- [ ] Checked mount sources/destinations/read-only flags without accidentally shadowing image files.
- [ ] Defined backup/retention policies for named volumes, bind mounts, and external data.
- [ ] Configured ports/networking/service discovery; never mistook `EXPOSE` for publishing.
- [ ] Defined CPU/memory/resource limits, restart policies, and log drivers.
- [ ] Tested `ENTRYPOINT`/`CMD` args, shell/exec forms, PID 1, signals, and graceful shutdown.
- [ ] Established clear observation for health/readiness/cancellation/timeouts and exit status.
- [ ] Avoided privileged mode, admin socket mounts, and overly broad host mounts unless approved.
- [ ] Ensured runtime config exposes no secrets in public Docker/Compose inspect/logs.

### 24.3. When changing configuration

- [ ] Classified whether the change needs an **image rebuild** or **container/Pod recreation**.
- [ ] Avoided unnecessarily rebuilding versioned artifacts when only runtime config changed.
- [ ] When editing ConfigMaps/Secrets, accounted for **rollouts** for env and update semantics for mounted files.
- [ ] When editing `.env`/Compose, knew when `up`/recreate is required rather than assuming restart suffices.
- [ ] Tested both staging and production configs against the approved image digest.
- [ ] Prepared rollback compatible with database/data schemas and secret rotation.
- [ ] Logged changed config references **without exposing secret values**.

### 24.4. Four shortest rules

1. **Package invariants into the image.** Never put credentials or single-deployment values into image layers/config.
2. **Inject environment-specific values at runtime.** Environment, mounts, ports/networks, user, and quotas can differ across containers from the same image.
3. **Never mix shell, Dockerfile, and runtime parsers.** `RUN` is a build step; `CMD`/`ENTRYPOINT` are startup defaults; exec form does not expand `$VAR`.
4. **Verify artifact and instance separately.** A passing build does not prove startup/readiness works; the same image digest does not guarantee identical runtime config/secrets/storage.

**Conclusion:** Reliable container architecture separates **build-time inputs** creating a controlled image from **runtime configuration** supplied to each container. Understanding that boundary eliminates needless rebuilds, keeps secrets out of images, controls processes/permissions, and makes debugging straightforward across Docker CLI, Compose, CI, and Kubernetes.

### Technical references

- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `ARG`, `ENV`, `RUN`, `WORKDIR`, `USER`, `COPY`, `CMD`, `ENTRYPOINT`, `HEALTHCHECK`.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/) — `ARG`/`ENV` scope, build args, predefined build parameters.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts, SSH mounts, and boundaries with runtime credentials.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — separating builder stages from final images.
- [Docker Docs — Build cache](https://docs.docker.com/build/cache/) — cache reuse, invalidation, and dependency freshness.
- [Docker Docs — Docker build context](https://docs.docker.com/build/concepts/context/) — build context, `.dockerignore`, and remote contexts.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — runtime environment, user, mounts, network, command, and resource settings.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mounts, filesystem/permissions, and mountpoints.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — volume lifecycle and persistence.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env` and Compose variable substitution.
- [Docker Docs — Compose environment precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — runtime env source precedence in Compose.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/) — `environment`, `env_file`, `ports`, `volumes`, `user`.
- [Docker Docs — Image/container runtime concepts](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-container/) — image and container instance concepts.
