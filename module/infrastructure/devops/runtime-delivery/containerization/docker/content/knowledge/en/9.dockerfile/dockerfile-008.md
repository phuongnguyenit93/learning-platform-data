# USER to Change the Execution Identity

In a Dockerfile, the `USER` instruction specifies the **user and primary group identity** used to execute subsequent `RUN` commands during the build, and sets the default identity of the main process when a container is created from that image. Choosing the right `USER` lets an application follow the **principle of least privilege**, avoiding running an HTTP service or worker that needs no system administration privileges as UID `0` (root). However, placing `USER` in the wrong spot or failing to prepare directory permissions commonly leads to `Permission denied` errors.

This lesson belongs to the **Dockerfile** chapter of the Docker module: `USER` decisions connect directly to Docker Engine, images/layers, BuildKit, containers, bind mounts, volumes, Docker Compose, and supply chain security. The goal is not merely adding a `USER 10001` line, but proving the application **runs**, **writes to the right places**, and **is not granted excessive privileges**.

After this lesson, you will be able to:

- Write correct `USER <user>[:<group>]` syntax using names or numeric UIDs/GIDs.
- Distinguish the effect of `USER` on `RUN` steps versus `CMD`/`ENTRYPOINT`.
- Create an application account, prepare file/directory permissions, and use `COPY --chown`.
- Verify the default user in an image and the actual user of a running container.
- Understand precedence among Dockerfile `USER`, `docker run --user`, Compose `user:`, and `docker exec --user`.
- Troubleshoot permission issues with bind mounts, named volumes, multi-stage builds, and BuildKit cache/secret mounts.
- Distinguish application privilege reduction from rootless Docker, user namespaces, and other runtime protections.

## 1. Users, groups, and permissions in Linux containers

Linux checks filesystem permissions based on process identity and object permission metadata. Account names are a friendly mapping; **numeric UIDs/GIDs** are the core identifiers the kernel checks for ownership.

| Term | Meaning | Example |
| --- | --- | --- |
| UID | User ID | `0` is usually root, `10001` can be an application account |
| Primary GID | Primary group of the process | `10001` |
| Supplementary groups | Additional groups that may grant access | GID `20000` for a shared directory |
| File owner/group | Owning identity of a path | `10001:10001` |
| Mode/ACL | Read, write, execute permissions | Directory `750`, file `640` |

For example, a directory with owner `10001` and mode `700` allows that UID to access it; a process running as UID `20002` is normally denied unless ACLs or another permission mechanism grants access. For **directories**, execute permission is required to traverse the path, while write and execute are normally required to create files inside.

A process can still run as UID `10001` even if the image **has no matching username** in `/etc/passwd`. However, software relying on `getpwuid`, `whoami`, `HOME`, or a home directory may fail. Numeric UIDs suffice for some minimal applications, while creating a full account in the image is often better when the runtime environment expects names and a home directory.

~~~mermaid
flowchart TD
    A["Dockerfile: USER 10001:10001"] --> B["Image Config.User"]
    B --> C["Docker Engine creates container"]
    D["docker run --user / Compose user"] -.->|"Can override"| C
    C --> E["Process with effective UID/GID"]
    E --> F{"File/mount grants sufficient permissions?"}
    F -->|Yes| G["Executes and writes successfully"]
    F -->|No| H["Permission denied"]
~~~

### 1.1. Do Docker images always run as root by default?

Many basic Linux images run as root when no user is defined. Yet you cannot assume **every image** behaves that way: a base image may already declare `USER`, or an entrypoint may drop privileges after startup. Always read image documentation and inspect actual configuration.

Inside a Linux container, UID `0` is container root; it does not automatically carry full host privileges in every mode. Even so, root combined with capabilities, sensitive mounts, or the Docker socket can pose severe risks. Running apps as non-root limits blast radius when an application is compromised, though it is **not the sole security boundary**.

## 2. Syntax and when USER takes effect

Syntax:

~~~dockerfile
USER <user>[:<group>]
~~~

Equivalent **alternatives**:

~~~dockerfile
USER appuser
USER appuser:appgroup
USER 10001
USER 10001:10001
~~~

`<user>` is a username or numeric UID. `<group>` is a group name or numeric GID. Use names when the account/group exists in the image; use numbers when tying to explicit permission IDs, especially with mounts and minimal images.

An important Dockerfile detail: when explicitly specifying `USER appuser:appgroup`, the specified group becomes the primary group, and **supplementary group memberships configured for the user in the image may not be preserved the way running with username alone does**. If the application needs shared groups, configure and verify supplementary groups via runtime flags such as `--group-add`.

| Point in time | How does USER take effect? | What does not happen automatically |
| --- | --- | --- |
| `RUN` appearing **after** `USER` in the same stage | Build command runs with the new UID/GID | Does not automatically `sudo` or `chown` files |
| `CMD`/`ENTRYPOINT` when running the image | Main process uses the image's default user | Does not automatically restrict networks/volumes/resources |
| `docker run --user` | Overrides user when creating a specific container | Does not modify the underlying image |
| Compose `user:` | Overrides for the runtime service | Does not automatically change bind mount ownership |
| `docker exec --user` | Changes user **only for the new exec process** | Does not change PID 1's UID |

**Note:** `USER` applies to `RUN` instructions **that follow it**, not retroactively to earlier build steps. In a multi-stage Dockerfile, each stage has its own configuration environment.

### 2.1. Comparing USER, ENV USER, and WORKDIR

~~~dockerfile
ENV USER=appuser
ENV HOME=/home/appuser
WORKDIR /app
USER 10001:10001
~~~

These serve distinct functions:

- `ENV USER=...` only sets an environment variable; the kernel does not use it to pick UIDs.
- `ENV HOME=...` neither creates a home directory nor grants access permissions to it.
- `WORKDIR /app` sets the working path and may create the directory if missing, yet **does not guarantee ownership matches** the running user.
- `USER 10001:10001` switches the execution identity; the app still needs permissions on relevant paths.

A Dockerfile with valid `USER` syntax can still fail if the application writes to a non-existent `HOME` or attempts to write into a root-owned `WORKDIR`.

## 3. Example Dockerfile running a non-root HTTP service

Practice with a small Node.js HTTP server needing no third-party Node.js packages. Directory:

~~~text
dockerfile-user-lab/
├── Dockerfile
├── server.js
└── .dockerignore
~~~

### 3.1. Create server.js

~~~javascript
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const port = Number(process.env.PORT || 3000);
const dataFile = path.join(process.env.DATA_DIR || '/var/lib/demo', 'events.log');

const server = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/healthz') {
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.end('ok\n');
    return;
  }

  if (req.method === 'POST' && req.url === '/write') {
    try {
      fs.appendFileSync(dataFile, 'event=' + Date.now() + '\n');
      res.writeHead(200, { 'content-type': 'text/plain' });
      res.end('saved\n');
    } catch (error) {
      console.error('Cannot write data:', error.code || error.message);
      res.writeHead(500, { 'content-type': 'text/plain' });
      res.end('write failed\n');
    }
    return;
  }

  res.writeHead(404, { 'content-type': 'text/plain' });
  res.end('not found\n');
});

server.listen(port, '0.0.0.0', () => {
  console.log('Listening on port ' + port
    + '; uid=' + process.getuid() + ' gid=' + process.getgid());
});

function shutdown(signal) {
  console.log('Received ' + signal);
  server.close(() => console.log('Server closed'));
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

The `GET /healthz` endpoint verifies the server, while `POST /write` appends a test event line. This is an educational example of file permissions, not a complete production API design; real systems require timeouts, retries, authentication, data protection, and proper graceful shutdown.

### 3.2. Create Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

# While still having needed privileges, create account and writable directory.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /app /var/lib/demo \
    && chown 10001:10001 /app /var/lib/demo

WORKDIR /app
COPY --chown=10001:10001 server.js ./server.js

ENV NODE_ENV=production \
    PORT=3000 \
    DATA_DIR=/var/lib/demo

# From here on, subsequent RUNs and default runtime process use this user.
USER 10001:10001
EXPOSE 3000
CMD ["node", "server.js"]
~~~

**Analysis:**

1. `FROM node:24-alpine` chooses a base image with Node.js. The `adduser`/`addgroup` syntax above is Alpine-specific; Debian/Ubuntu uses different flags and user utilities.
2. `RUN` creates account `appuser` with UID `10001`, group `appgroup` with GID `10001`, and prepares directories writable by the app.
3. `COPY --chown=10001:10001` sets ownership on the copied file directly without needing a separate `chown` step just for that file.
4. `USER 10001:10001` is placed **after** filesystem setup. It sets Node.js's identity when `CMD` runs.
5. `EXPOSE 3000` documents the port in the image and **does not** publish host ports.

An application does not necessarily need to own all source code to read it; read/execute permissions suffice. Restrict write access to directories that genuinely need it: `/var/lib/demo` here, not all of `/` or `/usr`.

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
node_modules
coverage
*.log
*.pem
*.key
~~~

Adjust to your real project. `.dockerignore` keeps secrets and unnecessary dev files out of the build context; it does not protect against a Dockerfile fetching secrets from elsewhere or writing secrets directly in `RUN`.

### 3.3. Build and verify metadata

In the directory containing the Dockerfile:

~~~bash
docker build -t user-lab:1 .
docker image inspect --format '{{.Config.User}}' user-lab:1
docker run --rm user-lab:1 id
~~~

Expected output is `10001:10001` in image config and the matching UID/GID from `id` inside the container. Passing `id` after the image name **overrides CMD** for that test container, so the server does not start during that check.

Start the server:

~~~bash
docker run -d --name user-lab -p 127.0.0.1:8087:3000 user-lab:1
docker ps --filter name=user-lab
docker logs --tail 20 user-lab
~~~

On the host, open `http://127.0.0.1:8087/healthz` or run:

~~~bash
curl http://127.0.0.1:8087/healthz
curl -X POST http://127.0.0.1:8087/write
~~~

Expected: the first returns `ok` and the second returns `saved`. On Windows PowerShell 5.1, `curl` may be an alias, so use `curl.exe` when curl flags are required. Publishing `127.0.0.1:8087:3000` binds only host loopback; outside testing, ports and exposure policies must be explicitly designed.

Verify effective identity and permissions:

~~~bash
docker exec user-lab id
docker exec user-lab sh -c 'ls -ldn /var/lib/demo; ls -ln /var/lib/demo'
docker logs --tail 30 user-lab
~~~

The app writes `events.log` despite being non-root because the directory was granted proper ownership. This file resides in the container's **writable layer** and disappears when the container is removed; for persistent data, use volumes or external storage.

Clean up:

~~~bash
docker stop user-lab
docker rm user-lab
~~~

## 4. How does USER affect RUN during builds?

A common error is switching to non-root **before** installing packages or creating system directories.

~~~dockerfile
# Example expected to fail at the RUN step:
FROM alpine:3.21
USER 10001:10001
RUN echo "demo" > /etc/my-config
~~~

User `10001` lacks write permission to `/etc`. Likewise, `RUN apk add` or `RUN apt-get install` generally needs write access to system directories. Proper structure:

- Install packages, create accounts, and prepare directories while appropriate privileges remain.
- Switch to an unprivileged `USER` before steps needing only read access or write access inside granted workspaces.
- Use `COPY --chown` or targeted ownership to avoid running `chown -R` across large data in a later layer.
- End the runtime stage with the intended `USER`.

### 4.1. Can USER be changed multiple times?

Yes. For example:

~~~dockerfile
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
RUN id

USER root
RUN mkdir -p /opt/config && chown 10001:10001 /opt/config

USER 10001:10001
CMD ["id"]
~~~

The first `RUN id` runs as UID `10001`, directory creation runs as root, and the final `CMD` runs non-root again. This illustrates syntax, **not a recommendation** to toggle users needlessly. Grouping root-privileged setup steps near the top of the Dockerfile makes privileges easier to audit and cache.

### 4.2. USER does not automatically change ownership

| Instruction | Role | Notes |
| --- | --- | --- |
| `USER 10001:10001` | Selects identity for RUN/runtime | Does not chown files automatically |
| `WORKDIR /app` | Sets working directory | Created directory may not belong to the app user |
| `COPY server.js /app/` | Copies files | Default owner is usually root unless configured otherwise |
| `COPY --chown=10001:10001 server.js /app/` | Copies with specified owner | Permissions apply in image, do not alter bind mounts |
| `RUN chown ...` | Changes ownership at build time | Requires appropriate execution privileges |
| `RUN chmod ...` | Changes mode bits | Avoid granting broader permissions than needed |

When using `COPY --chown=appuser:appgroup`, the builder resolves those names from the image/stage user and group records at copy time. On images lacking those records, numeric `COPY --chown=10001:10001` is simpler and more predictable.

At the image layer level, running `RUN chown` over large file trees incurs build cost and layer duplication. Set ownership directly in `COPY` when possible, while keeping BuildKit layer/cache design sensible without redundant steps editing the same files repeatedly.

## 5. USER in multi-stage Dockerfiles

Each `FROM` instruction starts a new stage inheriting configuration from **that stage's base image**. `USER` from a builder stage does not automatically transfer to another runtime stage.

Independent multi-stage Dockerfile example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN mkdir -p /out \
    && printf 'built artifact\n' > /out/result.txt

FROM alpine:3.21 AS runtime
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /app \
    && chown 10001:10001 /app

WORKDIR /app
COPY --from=builder --chown=10001:10001 /out/result.txt ./result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
~~~

Save this example in a **separate test directory**; do not overwrite the earlier Node.js Dockerfile if you are still using it. Run:

~~~bash
docker build -t multi-user:1 .
docker image inspect --format '{{.Config.User}}' multi-user:1
docker run --rm multi-user:1 id
docker run --rm multi-user:1
~~~

The runtime image runs as UID/GID `10001` and receives only `result.txt` from builder. Using `COPY --from=builder --chown=10001:10001` prevents forgetting ownership when moving files across stages. If the final stage starts `FROM` a different base image, check that base image's `Config.User` rather than assuming it matches the builder.

### 5.1. Checking if a base image already defines USER

~~~bash
docker image inspect --format '{{.Config.User}}' node:24-alpine
~~~

If this field is empty, on many Linux images the default is root. However, an entrypoint may switch users at startup, and other base images already declare a non-root user. When using a base image that already sets `USER`, package-installation steps may need an intentional switch for build privileges followed by **switching back to the application user before ending the runtime stage**.

## 6. Runtime can override the Dockerfile USER

Image metadata defines **defaults**, without locking every container's identity.

### 6.1. docker run --user

~~~bash
docker run --rm user-lab:1 id
docker run --rm --user 0:0 user-lab:1 id
docker run --rm --user 20002:20002 user-lab:1 id
~~~

The first uses the default `10001:10001`; the second runs as root inside the container to illustrate precedence; the third uses another UID/GID. Never use `--user 0:0` as a permanent fix for permission errors.

UID `20002` can read world-readable source code, but cannot necessarily write to `/var/lib/demo` owned by UID `10001`. When overriding identity at runtime, review **every writable path**, especially volumes and cache directories.

### 6.2. Docker Compose user

Example `compose.yaml`:

~~~yaml
services:
  api:
    image: user-lab:1
    user: "10001:10001"
    ports:
      - "127.0.0.1:8087:3000"
    restart: unless-stopped
~~~

Run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec api id
docker compose down
~~~

Compose's `user:` attribute picks the service's identity and can override image `USER`. If supplementary groups are needed for shared resources, configure `group_add:` as authorized. Avoid adding application users to groups controlling the Docker socket.

Do not assume `UID` or `GID` environment variables are automatically populated and identical across PowerShell, Bash, macOS, and CI runners. When using dynamic UIDs/GIDs, projects must define variable sources and fallbacks explicitly.

### 6.3. docker exec --user

While `user-lab` is running:

~~~bash
docker exec user-lab id
docker exec --user 20002:20002 user-lab id
docker inspect --format '{{.Config.User}}' user-lab
~~~

`docker exec --user` changes the identity of **only the newly spawned auxiliary process**, without altering `Config.User` or the main Node.js process's UID/GID. Once a container is `exited`, `docker exec` no longer works; inspect `docker ps -a`, `docker logs`, and exit codes instead.

## 7. USER and permissions on bind mounts and named volumes

A runtime mount can **completely shadow the contents and permissions** of a directory created inside the image. Consequently, `RUN chown /var/lib/demo` at build time does not guarantee write access on a mount attached at that same path.

~~~mermaid
flowchart TD
    A["Image: /var/lib/demo owner 10001"] --> B["Mounted at /var/lib/demo"]
    C["Bind/volume source: its own ownership"] --> B
    B --> D["Container sees mount filesystem"]
    E["Process UID 10001"] --> F{"Owner/group/mode permits write?"}
    D --> F
    F -->|Yes| G["Data write succeeds"]
    F -->|No| H["Permission denied"]
~~~

### 7.1. Bind mounts

For example, on a Linux Docker Engine: host directory `./data` is owned by UID `1000` with mode `700`. A container running `USER 10001:10001` normally cannot write into that bind mount. `COPY --chown` and `chown` in the Dockerfile do not alter ownership of the **mount source on the host**.

Troubleshooting workflow:

1. Run `id` inside the container to verify UID, primary GID, and supplementary groups.
2. Check owner/group/mode/ACLs of the **actual host path** and parent directories.
3. Grant targeted ownership/group access or use controlled shared groups.
4. Do not use `chmod -R 777`, `--privileged`, or `--user 0` to work around errors without a valid reason.

On Docker Desktop for Windows/macOS, file sharing through the Linux backend maps permissions differently from direct Linux hosts. Local tests therefore do not prove identical behavior on CI or production Linux servers.

### 7.2. Named volumes and UID migrations

Named volumes are managed by Docker and can persist after containers are deleted. Still, files inside a volume carry owners, modes, and ACLs. Fresh volumes and pre-populated volumes can have different ownership, so never assume adding `USER 10001` automatically converts existing volume data permissions.

When upgrading an image from UID `1000` to UID `10001`, treat data ownership updates as a **migration**: back up first, verify compatibility, scope permission updates cleanly, test reads/writes, and keep a rollback plan. Never run `docker compose down --volumes` to "fix" permission errors because it can destroy persistent data.

### 7.3. Read-only filesystems

`USER` does not make the filesystem read-only. You can combine it with `--read-only` and grant writable paths via `--tmpfs` or volumes:

~~~bash
docker run --rm --user 10001:10001 --read-only --tmpfs /tmp:rw,size=16m,uid=10001,gid=10001 alpine:3.21 sh -c 'id; echo ok > /tmp/check.txt; cat /tmp/check.txt'
~~~

This example writes only to `/tmp`. For real applications, inventory all caches, sockets, logs, PID files, and persistent data paths to provision mounts accurately. `tmpfs` data is not persistent storage.

## 8. USER combined with BuildKit cache and secret mounts

Once switched to non-root, BuildKit `RUN --mount` steps also execute under that user. Temporary mounts must have matching ownership/modes, or package installations and secret reads will still be denied.

### 8.1. Cache mounts

Syntax example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /home/appuser/.cache \
    && chown -R 10001:10001 /home/appuser

USER 10001:10001
RUN --mount=type=cache,target=/home/appuser/.cache,uid=10001,gid=10001 \
    sh -c 'echo cached > /home/appuser/.cache/example.txt'
~~~

`uid`/`gid` on a cache mount set ownership when the cache directory is created; they do not automatically rewrite ownership of pre-existing files inside a reused cache. BuildKit caches are separately managed intermediate data and do not automatically become layers in the published image.

### 8.2. Secret mounts with explicit read permissions

Never `COPY` tokens into an image and delete them with `RUN rm` in a later layer. Secret contents can remain in the earlier layer. BuildKit provides temporary secrets:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
RUN --mount=type=secret,id=private_token,uid=10001,gid=10001,mode=0400 \
    sh -c 'test -r /run/secrets/private_token'
~~~

This illustrates syntax; the build step requires the pipeline to supply a secret with `id=private_token` and fails if a required secret is missing. In real environments, pass `docker build --secret id=private_token,src=...` from an organization-managed secret source. Do not generate real tokens for exercises, do not print secrets to logs, and do not copy secrets into artifacts. `uid`, `gid`, and `mode` determine whether the active user can read the mount.

Beyond `USER`, supply chain security requires updating base images, controlling dependencies, checking image digests, scanning vulnerabilities, and governing registry access.

## 9. Security limitations of USER

Running non-root is one layer of defense, not proof that a container is completely secure.

| Mechanism | Scope | Relationship to USER |
| --- | --- | --- |
| `USER` | Default user in image and subsequent `RUN` steps | Selects application identity |
| `--user` / Compose `user:` | User when creating a container/service | Can override image USER |
| Rootless Docker | Daemon/container model running without a root daemon | Not synonymous with setting non-root USER |
| User namespace remapping | Maps container UID/GID to different host UID/GID | Does not automatically pick app user |
| `--read-only` | Restricts writes to container filesystem layer | Writable mounts still require governance |
| `--cap-drop`, seccomp, AppArmor/SELinux | Restricts privileges and syscalls | Complementary, does not replace UID separation |
| `--memory`, `--cpus` | Resource limits | Does not alter filesystem permissions |

Even as UID `10001`, an application can still read secrets supplied to it, modify/delete files on writable volumes, access networks, and execute allowed syscalls. Combine non-root images with mount controls, capability drops, resource limits, logging, healthchecks, secret management, and Docker Engine hardening.

**Docker socket is a sensitive boundary:** a container mounted with `/var/run/docker.sock` and granted socket access can control many Engine resources. Running non-root inside the container **does not eliminate** that risk if it can still talk to the daemon.

## 10. Troubleshooting common errors

| Symptom | Possible cause | How to verify / fix |
| --- | --- | --- |
| `RUN apk add` or `apt-get` fails | Switched to non-root before installing packages | Place package installation before `USER` or adjust build stage |
| `unable to find user appuser` | Username does not exist in image | Create account or use numeric UID |
| `unable to find group appgroup` | Group does not exist in image | Create group or use numeric GID |
| `COPY --chown=appuser` fails | Name not yet created or minimal image lacks account records | Use numeric UID/GID or create user before COPY |
| `whoami` fails while `id` works | Numeric UID has no `/etc/passwd` entry | Add account entry if app looks up usernames |
| App fails with `EACCES` on `/app` | Directory created by WORKDIR lacks write permission | Check `id`, `ls -ldn`, and set permissions on path |
| Cache, npm, or pip fails to write | HOME/cache folder owned by root or missing | Create home/cache and chown before USER, or use proper cache mounts |
| Works on laptop yet fails in CI | Different UID/GID or bind mount mapping | Compare `id`, owner/mode, and Docker backend |
| `COPY --chown` fails to fix bind mount permissions | Mount shadows image directory permissions | Fix permissions on mount source, not just Dockerfile |
| Multi-stage final image runs as root | Set USER only in builder, not in final stage | Check runtime Dockerfile stage and image `Config.User` |
| Adding a new user breaks writes to existing volume | Old volume data owned by previous UID/GID | Back up and perform controlled permission migration |
| Non-root service cannot bind port | Privileged port restriction or runtime policy | Check listening port/capabilities; prefer high ports when appropriate |
| `docker exec` says container is not running | PID 1 exited | Inspect `docker ps -a`, `docker logs`, `docker inspect` |

Observation commands:

~~~bash
docker image inspect --format '{{.Config.User}}' user-lab:1
docker ps -a --filter name=user-lab
docker inspect --format '{{.Config.User}} {{.State.Status}}' user-lab
docker logs --tail 50 user-lab
docker exec user-lab id
docker exec user-lab sh -c 'ls -ldn /app /var/lib/demo'
~~~

`docker exec` works only while the container is `running`; `inspect` requires the object to still exist. On images without a shell, `ls`, or `id`, use organization-approved debugging methods instead of assuming those tools exist.

To analyze any permission error, gather at minimum: process UID/GID and groups, path owner/mode/ACLs, mount source and type, `Config.User` on image/container, Compose user overrides, and Docker backend. Never jump straight to "must run as root" from a single error message.

## 11. Comprehensive lab

### Part A: USER at build time and runtime

1. Create `Dockerfile` and `server.js` from section 3, then build `user-lab:1`.
2. Use `docker image inspect --format '{{.Config.User}}'` and `docker run --rm user-lab:1 id` to verify the user.
3. Run the same image with `--user 20002:20002` and compare `id` output.
4. In a test Dockerfile copy, move a `RUN` writing to `/etc` after `USER` and explain why the build fails. Revert the test edit.
5. Explain differences among `USER`, `ENV USER`, `WORKDIR`, and `COPY --chown`.

### Part B: Verifying write permissions

1. Start `user-lab`, call `GET /healthz` and `POST /write`.
2. Inspect `docker exec user-lab id` and `ls -ln /var/lib/demo`.
3. Use a temporary container running as UID `20002` to attempt writing to a path owned by `10001`; explain the `Permission denied` output.
4. Describe a bind mount from a host directory owned by `1000` onto `/var/lib/demo`. Propose minimal permission changes.
5. Explain why changing UID on an image attached to a volume with existing data requires backup and migration.

### Part C: Multi-stage, Compose, and security

1. Build the multi-stage Dockerfile from section 5 in a separate directory; inspect `Config.User` of the runtime image.
2. Use Compose `user: "10001:10001"` and `docker compose exec api id` to verify.
3. Explain why `COPY --from=builder --chown=10001:10001` is useful.
4. Describe how to use a BuildKit secret mount when `RUN` executes as non-root.
5. List three controls beyond `USER` to reduce risk: restricting mounts/sockets, dropping capabilities, secret management, resource limits, or image scanning.

**Completion criteria:** you can predict the execution identity of every `RUN` step and runtime process, build a non-root image that still writes to intended directories, distinguish image defaults from runtime overrides, and explain root causes of permission errors on bind mounts/volumes. This establishes a foundation for writing safer Dockerfiles and deploying applications consistently via Docker Engine, BuildKit, and Compose.

### References

- [Dockerfile reference: USER](https://docs.docker.com/reference/dockerfile/#user)
- [Dockerfile reference: COPY --chown](https://docs.docker.com/reference/dockerfile/#copy---chown---chmod)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Optimize cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker Compose: services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine: rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine: user namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
