# Bind Mounts for Development Source Code and Application Configuration

During development, programmers often want to **edit code on their local machine and see the results immediately inside a container** without rebuilding the image after every file save. In another scenario, an application needs to read a configuration file supplied by an operator without hardcoding that configuration into the image. **Bind mounts** are the Docker mechanism suited for both needs, though read/write permissions, source paths, and mount lifecycles must be designed differently.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the Docker module, connecting with images, containers, BuildKit, Docker Compose, and safe operations. The focus is on **runtime bind mounts**: sharing source code in development, mounting read-only configuration files, avoiding obscuring files in the image, protecting host data, and troubleshooting on Docker Engine and Docker Desktop. Volumes and tmpfs are contrasted so you select the right storage type rather than substituting them mechanically for bind mounts.

After this lesson, you will be able to set up a Node.js + Nginx environment with Compose, edit source code and observe hot reload, supply an Nginx config file via a read-only bind mount, inspect actual mounts via `docker inspect`, explain "the file exists on the host, yet the container cannot see it," and choose separate patterns for development and production.

## 1. Nature of a Bind Mount: A Host Path Exposed Inside the Container

A **bind mount** attaches an **existing file or directory on the machine running the Docker daemon** to a path inside the container's filesystem. When the container process reads the target path, it reads data from the mounted host source rather than a copy Docker created inside the image.

Example on a Linux host:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/src",target=/workspace/src \
  alpine:3.23 ls -la /workspace/src
```

This command succeeds only when the `src` directory exists, the Docker daemon can access it, and you have permission to use bind mounts. The path `/workspace/src` is the **target inside the container**, not the current working directory path on the host.

```mermaid
flowchart LR
    H["Host: ./app/server.js"] <-->|Bind mount rw| C["Container: /workspace/server.js"]
    EDIT["Editor on host"] --> H
    C --> PROCESS["Node.js reads source at runtime"]
    IMG["Image: /workspace/server.js (if present)"] -.->|Obscured by mount| C
    CFG["Host: ./config/default.conf"] -->|Read-only bind mount| NGINX["Nginx: /etc/nginx/conf.d/default.conf"]
```

Key properties:

| Property | Bind mount behavior |
| --- | --- |
| **Data source** | File/directory path on the Docker daemon's host |
| **Target path** | File/directory inside the container; must be an absolute path |
| **Default write permission** | Usually **read/write** unless `ro`/`readonly` is specified |
| **Writing inside container** | Can directly modify source data on the host if the mount is read-write and permissions allow |
| **Writing on host** | Container sees changes per filesystem/file-sharing mechanics; whether the app reloads automatically is separate |
| **Mounting onto a dir with image data** | Image data at the mount point is **obscured**, not automatically merged |
| **When container is removed** | Host file/directory remains; removing the container **does not delete** the bind mount source |
| **Portability** | Depends on paths, OS, and permissions on the machine running the daemon |

**Important:** bind mounts **do not have a "copy-up image content into the host directory" mechanism** like an empty Docker volume does. If an empty host directory is mounted over `/app` where code already exists in the image, the app may no longer see that code.

## 2. Choosing Mount Types by Purpose

Bind mounts are usually best when **humans or tools outside the container** need to manage the same files; Docker named volumes are usually better for application-managed data; tmpfs is for temporary data that does not need to persist.

| Need | What to consider | Why |
| --- | --- | --- |
| Edit source code in a host editor, run app in container | **Source directory bind mount** | File changes are visible on both sides |
| Read Nginx or app config from a host file | **`read_only` file bind mount** | Config lives outside the image; container normally cannot alter config files |
| Store databases, uploads, persistent state | **Named volume** or suitable storage service | Lifecycle independent of the source tree; easier to manage and back up |
| Session cache or temp files that do not need keeping | **Tmpfs** or dedicated cache area | Avoids writing to the writable layer when only transient data is needed |
| Pass secrets to the app | **Secret manager / Compose secrets / equivalent** | Clearer secret permission and lifecycle governance than ad-hoc bind mounts |
| Package artifacts/code into a production image | **Dockerfile `COPY` / multi-stage build** | Reproducible image deployable across multiple hosts |
| Source needed only during a build step | **BuildKit `RUN --mount=type=bind`** | Build-time bind mounts differ completely from runtime mounts |

Do not decide based solely on "which mount is faster." Who owns the data, who can modify it, how long it lives, whether backups are needed, and whether it must move across hosts are the primary design questions.

### Is a Bind Mount a Volume?

In Docker CLI and Compose terminology, `volumes` is sometimes used as a generic field name for declaring multiple mount types. Yet **a bind mount is not a named volume**:

- A bind mount has a **host path** as its source.
- A named volume has a resource name and storage area managed by Docker / a volume driver.
- Tmpfs has no bind-style host source path and has a temporary lifecycle.

When inspecting with `docker inspect`, read `Mounts[].Type` rather than guessing the storage type from the `volumes` key in Compose.

## 3. `docker run --mount` and `-v` Syntax

Docker supports two bind mount syntaxes at runtime.

### 3.1. `--mount`: Explicit Syntax

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  -w /workspace \
  node:24-alpine node --version
```

In this command:

- `type=bind` specifies the mount type.
- `source` (or `src`) is the source path on the **daemon's host**.
- `target` (or `dst`, `destination`) is the path **inside the container**.
- `-w /workspace` sets the **process's** working directory; it does not create a bind mount.
- `--rm` only removes the container on exit; `./app` on the host is not deleted.

In the example, the source `$(pwd)/app` must exist. Using absolute paths in scripts makes the exact location clear, even though modern Docker versions also support certain relative path forms.

Setting read-only:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/config",target=/etc/myapp,readonly \
  alpine:3.23 ls -la /etc/myapp
```

This is a **directory** mount. An individual configuration file can also be mounted by specifying the source file and target file. Source and target must have compatible path types.

### 3.2. `-v`/`--volume`: Shorthand Syntax

```bash
docker run --rm \
  -v "$(pwd)/app:/workspace:rw" \
  node:24-alpine node --version

docker run --rm \
  -v "$(pwd)/config/default.conf:/etc/example.conf:ro" \
  alpine:3.23 cat /etc/example.conf
```

For `-v`, the string has the form `host-path:container-path[:options]`. The `ro`/`rw` markers only control permissions at the mount level. Whether the host lets the container's user read or write the file also depends on filesystem permissions and security policies.

**Dangerous difference when the source is mistyped:**

| Situation | Default `--mount type=bind` | `-v` bind mount |
| --- | --- | --- |
| Host source **does not exist** | Usually reports `bind source path does not exist` | May **auto-create a host directory** at that path |
| Intended source is a **config file**, but name is mistyped | Fails fast, easy to catch | May create a **directory** instead of a file, leading to file-vs-directory errors |
| Source exists, permissions allow | Mounts as configured | Mounts as configured |

Docker Engine has a `bind-create-src` option to intentionally request directory source creation with `--mount`; **do not enable it when you want to ensure a configuration file already exists**.

### 3.3. Docker Compose Short and Long Syntax

```yaml
services:
  app:
    image: node:24-alpine
    volumes:
      # Short syntax: bind a source directory for development.
      - ./app:/workspace:rw
      # Short syntax: read-only config file.
      - ./config/app.yml:/etc/myapp/app.yml:ro
```

In serious development projects, **long syntax** helps clarify mount types and control path creation:

```yaml
services:
  app:
    image: node:24-alpine
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
      - type: bind
        source: ./config/app.yml
        target: /etc/myapp/app.yml
        read_only: true
        bind:
          create_host_path: false
```

`bind.create_host_path: false` triggers an early failure when the source is missing rather than accidentally creating an empty host directory. `read_only: true` expresses the intent that the container may **only read the config**.

The example above is a **syntax illustration**, not a runnable complete app: both `./app` and `./config/app.yml` must exist and the image must contain a valid program. The lab section below supplies all required files.

## 4. Lab 1 — Node.js Development with a Source Bind Mount

We will create an HTTP server with no external Node.js packages so we can focus on **bind mounts and hot reload**. When editing `server.js` on the host, the process inside the container uses the mounted version of the file. `node --watch` restarts the app upon receiving file-change events.

**Requirements:** Docker Engine running Linux containers, Docker Compose v2, permission to pull Node.js and Nginx images, and an editor or terminal to modify files. Command examples use a Bash/POSIX shell; on PowerShell you can create files in an editor and run the exact same `docker compose` commands.

### Step 1. Create the Directory Structure

```text
bind-config-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.js
└── config/
    └── default.conf
```

Create both `app/` and `config/` beforehand. That way, when using `create_host_path: false`, Compose will not need to create any source paths for you.

### Step 2. Create `app/server.js`

```javascript
const http = require("node:http");

// Change dev-v1 to dev-v2 to test hot reload.
const version = "dev-v1";

const server = http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  if (req.url === "/healthz") {
    res.end("ok\n");
    return;
  }
  res.end("source from bind mount: " + version + "\n");
});

server.listen(3000, "0.0.0.0", () => {
  console.log("server listening on :3000");
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
});
```

The server listens on `0.0.0.0:3000` **inside the container** so the Nginx service on the same Compose network can reach it. `/healthz` provides a basic check; the example omits production healthchecks, authentication, rate limiting, or specialized logging.

### Step 3. Create the Dockerfile for the Application

File `app/Dockerfile`:

```dockerfile
FROM node:24-alpine

WORKDIR /workspace
COPY server.js ./

EXPOSE 3000
CMD ["node", "server.js"]
```

The Dockerfile copies `server.js` so the image **can run standalone without a bind mount**. Yet in development, we will mount `./app` onto `/workspace`; the mounted files **obscure the file `COPY`ed into the image** at that same path.

File `app/.dockerignore`:

```dockerignore
node_modules
.git
.env
.env.*
*.log
coverage
dist
```

`.dockerignore` excludes unneeded files from the build context; it **does not control runtime bind mount contents**. Even if `node_modules` is ignored during build, if it exists in `./app` on the host and you mount the entire directory, the container will still see it at `/workspace/node_modules`. Those are two distinct scopes.

### Step 4. Run the Container with a Direct Bind Mount

From `bind-config-lab`:

```bash
docker run --rm \
  --name ps006-node-cli \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  -w /workspace \
  -p 127.0.0.1:18081:3000 \
  node:24-alpine node --watch server.js
```

In another terminal:

```bash
curl http://127.0.0.1:18081/
curl http://127.0.0.1:18081/healthz
```

Expected output:

```text
source from bind mount: dev-v1
ok
```

Try changing the `version` constant in `app/server.js` to `"dev-v2"` on the development machine, save the file, and call the endpoint again. When filesystem events propagate properly, `node --watch` restarts the app and you will see `dev-v2`.

**Important limitation:** delivery of **filesystem events** across a bind mount depends on the OS, Docker Desktop, file sharing, editor, and watch tool. The new file may already appear inside the container while the watcher fails to restart. If you do not see v2 yet, verify the file contents inside the container and restart the process/container in a controlled manner; do not jump to concluding the bind mount is broken.

Stop the lab directly with `Ctrl+C` in the terminal running `docker run`. With `--rm`, the container is removed on exit; source code on the host is not deleted.

## 5. Lab 2 — Supplying Nginx Config with a Read-Only File Bind Mount

Applications often need configuration files that differ per environment, such as an Nginx reverse proxy. Instead of building a new image just to change proxy routes, we pass an **individual host config file** into the container.

### Step 1. Create `config/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://app:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

This file is intended for the **Nginx container sharing a network with the Compose `app` service** in Lab 3. The name `app` is the DNS name provided by Compose for that service, not a hostname resolvable from arbitrary containers outside the project.

When mounted at `/etc/nginx/conf.d/default.conf`, the host file **obscures the default configuration file** provided by the Nginx image at that exact path. Other files in `/etc/nginx` are not obscured if we mount only a single file.

### Step 2. Understand the Difference Between File Mounts and Directory Mounts

| Choice | Source path | Container path | Impact |
| --- | --- | --- | --- |
| **File → file** | `./config/default.conf` | `/etc/nginx/conf.d/default.conf` | Replaces only the default config content in that file |
| **Directory → directory** | `./config` | `/etc/nginx/conf.d` | **Obscures all** existing contents inside `conf.d` |
| **File → directory** or vice versa | Type mismatch | Type mismatch | May error with `not a directory`/`is a directory` when mounting |

When editing a single config file, **file → file** mounts usually cause fewer side effects than mounting the entire directory. However, editors may **write a new file and rename over the old file** on Save; with a single-file bind mount, the container may keep seeing the old inode/file or hit write/rename errors on the host, depending on the platform. When updating config, the predictable approach is to **verify mount contents and recreate the container to establish a fresh mount**.

### Step 3. Do Not Put Secrets Directly in Config Files

The `default.conf` file in this lab contains ordinary routing and **no passwords or tokens**. If an app needs TLS keys, passwords, or API tokens, do not check them carelessly into the repository or mount broad sensitive directories. Use Compose secrets, a secret manager, or the platform's secret delivery mechanism, and set proper file permissions.

`read_only: true` protects the host file from being written directly by the container process through the mount; it **does not encrypt contents**, does not prevent processes permitted to read the file, and does not protect the host file from edits by editors or admins on the host.

## 6. Lab 3 — Combining Node.js and Nginx in Docker Compose

We combine the two labs into one development environment:

- Service `app` binds the **source directory** in read-write mode, running `node --watch`.
- Service `web` binds **one Nginx config file** in read-only mode.
- Only Nginx publishes an HTTP port on the host loopback; the Node app communicates over Compose's internal network.

### Step 1. Create `compose.yaml`

```yaml
name: bind-config-lab

services:
  app:
    build:
      context: ./app
    working_dir: /workspace
    command: ["node", "--watch", "server.js"]
    environment:
      NODE_ENV: development
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false

  web:
    image: nginx:1.28-alpine
    depends_on:
      - app
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./config/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

**Explanation of settings:**

| Field | Role |
| --- | --- |
| `build.context: ./app` | Builds the Node image from `app/Dockerfile` |
| `working_dir: /workspace` | Sets the working directory of the Node process |
| `command: ["node", "--watch", "server.js"]` | Overrides CMD to enable the watcher for development |
| `source: ./app`, `target: /workspace` | Host source code appears inside the container |
| `source: ./config/default.conf` | Mounts the exact Nginx config file, not the whole directory |
| `read_only: true` | Nginx cannot modify the config file via the mount under normal conditions |
| `create_host_path: false` | Fails early if the source does not exist |
| `127.0.0.1:18080:80` | Publishes the Nginx port only on host loopback for the local lab |

When Compose runs on a local Docker runtime, `./app` and `./config/default.conf` are resolved relative to the **Compose file directory**. With multiple `-f` files or non-local deployment models, path rules must be checked against your Compose version and merge behavior; do not assume every machine has the same absolute paths.

### Step 2. Check Configuration Before Running

```bash
docker compose version
docker compose config
docker compose build
```

`docker compose config` lets you inspect the merged Compose configuration and resolved paths; it **does not prove files are readable inside the container** or that watchers work. `build` uses the Dockerfile; runtime source bind mounts are attached at **container creation time**, and are not present during `RUN` instructions in the Dockerfile.

### Step 3. Start and Test

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 50 app
docker compose logs --tail 50 web
```

Call the endpoints through Nginx:

```bash
curl http://127.0.0.1:18080/
curl http://127.0.0.1:18080/healthz
```

Expected output:

```text
source from bind mount: dev-v1
ok
```

If `web` starts before `app` is ready, the very first request might fail (for instance HTTP 502) and then succeed. Short-syntax `depends_on` only coordinates basic startup order, **not readiness checks**. For stricter coordination, add a healthcheck and `depends_on.condition: service_healthy` where appropriate.

### Step 4. Edit Code Without Rebuilding the Image

Change `version` in `app/server.js` to `"dev-v2"` and save the file. Check:

```bash
docker compose exec app cat /workspace/server.js
docker compose logs --tail 30 app
curl http://127.0.0.1:18080/
```

If the watcher received the event, you will see `dev-v2` **without needing `docker compose build`**. If `/workspace/server.js` already shows v2 yet HTTP still returns v1, the issue is likely **the watcher or process not reloading**, not the mount losing the file. Try:

```bash
docker compose restart app
curl http://127.0.0.1:18080/
```

`restart` makes the process re-read the mounted file, yet **does not rebuild the image** and does not automatically apply Compose config changes you just edited. To apply mount, port, or environment changes in Compose, you normally need to **recreate** the container.

### Step 5. Inspect Actual Mounts

```bash
docker compose ps -q app
docker compose ps -q web

# Replace CONTAINER_ID_APP/WEB with the real IDs from the two commands above:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID_APP
docker inspect --format '{{json .Mounts}}' CONTAINER_ID_WEB
```

On container `app`, expect an entry with `Type: "bind"`, `Destination: "/workspace"`, and `RW: true`. On container `web`, the config entry has `Destination: "/etc/nginx/conf.d/default.conf"` and `RW: false`. Do not rely on `docker compose config` alone; `docker inspect` shows the **mounts of the actual running container**.

### Step 6. Verify Read-Only Configuration

```bash
docker compose exec web nginx -t

# Deliberate write attempt into the mounted file (expected to FAIL):
docker compose exec web sh -c \
  'echo "# unwanted" >> /etc/nginx/conf.d/default.conf'
```

The write attempt is expected to report `Read-only file system` or `Permission denied`. That is the right outcome. Do not enable write permissions just to make that test succeed.

### Step 7. Updating the Nginx File

To change proxy rules, edit `config/default.conf` on the host. Before applying in real deployments, validate syntax and how Nginx reloads. With a **single-file bind mount**, editors may replace the file via rename, so merely running `nginx -s reload` does not guarantee the container reads the new host file.

Predictable approach in the lab:

```bash
# Recreate only Nginx so the mount attaches to the current file.
docker compose up -d --no-deps --force-recreate web

# Check syntax after mounting and inspect status:
docker compose exec web nginx -t
docker compose logs --tail 50 web
```

If the config file is invalid, Nginx may fail to start; verify host file contents before editing and rerunning. In production, use a strategy that validates config **before replacing containers**, alongside healthchecks and rollbacks; `--force-recreate` in the lab does not by itself deliver zero-downtime deployment.

### Step 8. Clean Up the Lab

```bash
# Run from the bind-config-lab directory.
docker compose down
```

This command removes the containers and network created by the Compose project, and **does not delete `app/` and `config/` on the host**. The lab uses no named volumes, so `down -v` is unnecessary. Keep source/config if you want to continue with the exercises below.

## 7. Read-Only Configuration: Safer, Yet Not Absolutely Immutable

For host configuration files, default to considering a **read-only** mount:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/config/default.conf",target=/tmp/default.conf,readonly \
  alpine:3.23 cat /tmp/default.conf
```

This example only reads the file without running Nginx. It illustrates that `readonly` stops the container from writing **through the mount**, not the host from editing the file.

### Read/Write, Filesystem Permissions, and Application Privileges

| Mechanism | What does it do? | What does it NOT solve? |
| --- | --- | --- |
| `read_only: true` on a bind | Blocks writes to the mount inside the container per mount policy | Does not stop host/admin edits; does not encrypt |
| Unprivileged `USER` | Reduces container process privileges | Does not ensure all bind files match UID/GID |
| Host file permissions, ACLs, SELinux/AppArmor | Dictate whether the process can read/write per OS rules | Does not protect source from deployment errors or wrong path mounts |
| `read_only: true` on Compose root filesystem | Restricts writes to the container's **root filesystem** | Does not automatically make all bind/volume mounts read-only |
| Secret manager / Compose secrets | Intentionally supplies and manages sensitive data | Still requires protecting processes, logs, and secret consumer permissions |

If Nginx reads configuration normally yet cannot write to it, `read_only: true` is working as intended. If another application requires **generating or modifying config files itself**, separate **read-only** inputs from a writable **state/cache** directory rather than opening write access on a directory containing secrets.

### Configs and Secrets Are Not the Same

- **Config**: ordinary non-sensitive data such as routes, timeouts, feature settings, and templates.
- **Secret**: passwords, tokens, private keys, credentials; requires protection and rotation workflows.

In Compose, `configs` and `secrets` help declare resources supplied to a service clearly. With local Docker Compose, some implementations may use bind mounts under the hood for those features; **do not assume automatic encryption, rotation, or identical behavior to Docker Swarm or Kubernetes**. In production, choosing secret storage depends on platform and organizational policy.

## 8. Bind Mounts Easily Obscure Data Already in the Image

Suppose a Dockerfile contains:

```dockerfile
FROM node:24-alpine
WORKDIR /workspace
COPY server.js ./server.js
CMD ["node", "server.js"]
```

If you mount an **empty host directory** onto `/workspace`, `/workspace/server.js` from the image will not appear under the mount. This is standard Linux mount behavior, not Docker deleting files from the image.

```text
Image filesystem:
  /workspace/server.js    <- file COPY'd at build time

Host ./empty/
  (empty)

Container when ./empty is bound onto /workspace:
  /workspace/             <- sees empty host directory
  /workspace/server.js    <- image file is invisible while mounted
```

**Fix:** identify which exact path really needs binding, prefer **mounting subdirectories** when the app does not need to replace the entire workspace, or keep source inside the image for production. If you need to inspect original image contents, start a separate container **without that bind mount**; do not attempt manual `umount` inside a running container.

### Empty Volumes Do Not Share the Same Initial Behavior

An **empty** Docker named volume attached to an image directory containing files can be **populated with image content** under default behavior; bind mounts **do not copy**. Do not attach an empty host bind mount expecting Docker to auto-populate sample files.

### A Config File Can Be Replaced by a Directory

Common mistake:

```yaml
services:
  web:
    image: nginx:1.28-alpine
    volumes:
      # If ./config/default.conf DOES NOT exist,
      # short syntax can create a DIRECTORY on the host:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

Then the container may fail with `not a directory` when mounting, or Nginx fails to read the file. Fix it by **creating the source file with the right type first** and preferring long syntax with `bind.create_host_path: false`. Do not fix it by granting `privileged` or deleting host directories before verifying what data they hold.

## 9. Node.js with Dependencies: Avoid Overwriting `node_modules`

Lab 1 used Node core modules so there was no `node_modules`. In real apps, Node libraries can contain native binaries tied to OS and CPU. When binding all of `./app:/workspace`, `node_modules` from the image can be **obscured** by the host directory, and packages installed on macOS/Windows may not run inside a Linux container.

### Configuration Pattern When the App Needs npm Packages

Suppose `app/package.json` and `app/package-lock.json` exist and are valid. Dockerfile:

```dockerfile
FROM node:24-alpine
WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
CMD ["npm", "run", "dev"]
```

Compose for development:

```yaml
services:
  app:
    build: ./app
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: app-node-modules
        target: /workspace/node_modules
    command: ["npm", "run", "dev"]

volumes:
  app-node-modules:
```

**Key points:**

- `/workspace` shows code from the host.
- `/workspace/node_modules` is a **separate volume mount**, overriding that sub-area of the bind source and holding dependencies installed inside the container environment.
- If the volume is new and empty, Docker may populate `node_modules` from the image under volume rules. Still, do not rely on copy-up to manage dependency upgrades.
- When `package-lock.json` changes, **an existing volume does not automatically sync** newer packages from the image. Run `npm ci` inside the container environment with suitable permissions and filesystem, or deliberately recreate the dev volume after confirming it holds no important data.

Example updating dependencies in an existing dev volume:

```bash
# Use only for a project with a real package.json and lockfile declared.
docker compose exec app npm ci
```

This installs dependencies into `/workspace/node_modules` on the attached volume, avoiding installing Linux packages directly into the host source tree. Each package manager has its own cache paths and install rules; for Python venvs, Go modules, or Java Maven/Gradle, do not blindly copy the `node_modules` pattern.

**Do not run `docker compose down -v` on a project with important data just to "fix dependencies."** That command can remove all named volumes managed by the project, not just the package volume.

## 10. Host Paths, Docker Desktop, and Remote Docker Daemons

Bind mounts create a dependency **on the machine executing the Docker daemon**, not simply on the machine running the CLI command.

### 10.1. Linux Docker Engine

On Linux, the daemon and CLI are usually on the same host, so `source="$(pwd)/app"` can point right to the directory you created. However, if `docker context` points to a **daemon on another machine**, the source path must exist on the **daemon machine**, not the user's laptop.

```bash
docker context show
docker info --format '{{.OperatingSystem}}'
```

These two commands help identify which context/daemon is active; do not send secrets or sensitive mount instructions to a daemon you do not control.

### 10.2. Docker Desktop on Windows/macOS

Docker Desktop runs a Linux daemon inside a VM/backend and provides a **host path sharing** mechanism to bind-mount Windows/macOS paths into Linux containers. Therefore:

- Paths, case sensitivity, symlinks, and file permissions can differ from native Linux.
- Read speed for many small files and file-change notifications can differ, affecting hot reload.
- If files sit outside shared/permitted directories, mounts can fail with permission or file-sharing errors.
- Do not assume the source path in `docker inspect .Mounts` looks identical to the path displayed in Explorer/Finder.

For large projects, consider placing your workspace in a filesystem suited for Docker Desktop/WSL 2 and using file-sync features supported by your Desktop version if genuinely needed. **Do not skip verifying whether source code is mounted correctly** just because the image built cleanly.

### 10.3. Relative Paths in Compose

Local Compose interprets `./app` relative to the directory containing the Compose file, whereas for **remote deployments**, relative bind paths may be rejected or unsuitable. When moving a project to another host, standardize source locations/config variables and ensure the target host has the corresponding files.

**Do not hardcode personal paths** like `C:\Users\alice\...` or `/home/alice/...` in shared Compose files unless that is an explicitly designed infrastructure constraint.

## 11. Ownership, User Namespaces, and SELinux

Bind mounts do not automatically adjust UID/GIDs to match the container. On Linux, container processes are checked for access against host inodes according to user namespace mappings and corresponding security policies.

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Host editor can edit, yet container app cannot write | Container user lacks write permission on host path | `id` inside container; owner/mode/ACLs on host |
| App creates files, then host user cannot edit/delete them | Container process uses a UID/GID mismatched with the host user | `ls -ln` on host and `id` inside container |
| Unix permissions match, yet still `Permission denied` | SELinux/AppArmor, rootless/userns, filesystem sharing | Daemon logs, security policies, and context |
| `ro` mount, yet app wants to write cache inside it | Cache placed inside read-only config/source dir | Separate cache directory or use an appropriate volume/tmpfs |
| Bind works on laptop, fails in CI | Source path/permissions differ on CI runner | Check build/deploy context and UID/GID |

### Do Not Fix with `chmod -R 777`

Making an entire source tree world-writable or running containers `--privileged` to bypass permission errors is risky and rarely necessary. Prefer:

1. Choosing an appropriate UID/GID when running development containers, or designing clear group/ACL permissions.
2. Separating output directories that the app needs to write to.
3. Mounting config files read-only and mounting data storage with least-privilege permissions.
4. Checking rootless mode, user namespace remapping, and host policies if applicable.

On SELinux-enabled hosts, `:z` or `:Z` options in certain bind mount declarations can relabel host data for shared or private access. **Relabeling alters security metadata on the host** and can have severe consequences if applied to system directories or broad home directories. Do not add `:Z` to `/home`, `/usr`, or a workspace without understanding the policy; consult Docker docs and system administrators beforehand.

## 12. Bind Mounts, `tmpfs`, and Read-Only Root Filesystems

The chapter covers tmpfs as well because it is another way to store data outside the writable layer, yet **you should not use tmpfs to replace source code bind mounts**.

### Runtime Comparison

| Feature | Bind mount | Named volume | Tmpfs |
| --- | --- | --- | --- |
| Source | Host file/directory | Docker/volume driver | Temporary storage managed by kernel |
| Edit/view same file from host editor | **Yes**, if path is shared | Not directly like bind; needs suitable tools | Not its purpose |
| Data can survive container removal | **Yes**, host files are not deleted | **Yes**, unless volume is deleted | **No** once tmpfs is unmounted |
| Can be mounted readonly | **Yes** | **Yes** | Per mount options |
| Copies image data into source on attach | **No** | Can copy-up when volume is empty | **No** |
| Used for | Dev source, config files, host-specific data | Databases/uploads/state | Scratch/session/temporary caches |

### Tmpfs Example for Temporary Data

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,size=32m,mode=1777 \
  alpine:3.23 sh -c 'echo temporary > /tmp/test.txt; cat /tmp/test.txt'
```

Here the root filesystem is requested read-only, while the process can still write to `/tmp` as a separately provisioned tmpfs. Temporary files **do not persist after the container stops** and are not written back to a host directory. Tmpfs consumes memory resources and **counts against the memory cgroup**; configuring a size limit does not increase the container's RAM limit, and data may be swapped depending on host configuration. Hence do not claim tmpfs guarantees secrets never touch physical disk.

### Compose Example Combining Bind and Tmpfs

```yaml
services:
  worker:
    image: alpine:3.23
    command: ["sh", "-c", "cat /etc/myapp/app.conf; echo ok > /tmp/status; sleep 30"]
    read_only: true
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/myapp/app.conf
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:rw,size=32m,mode=1777
```

This is a **standalone** example separate from the Nginx lab; you must create `./config/app.conf` before running. In production, tmpfs must also account for directory permissions, whether the app needs files in `/run` or `/var/cache`, and resource limits.

## 13. BuildKit Bind Mounts Are Not Runtime Bind Mounts

Do not confuse:

```dockerfile
# Temporarily mount source during a single RUN step at BUILD time:
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'ls /src'
```

with:

```bash
# Bind source when CREATING/RUNNING a container:
docker run --rm \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  node:24-alpine node --version
```

| Aspect | BuildKit `RUN --mount=type=bind` | Docker runtime `--mount type=bind` |
| --- | --- | --- |
| Purpose | Supplies input for a **single build step** | Shares host files with a **running container** |
| Lifecycle | Only during one `RUN` instruction | Follows the container mount's lifecycle |
| Source | Build context/stage/image/named context per BuildKit config | Path on daemon host, or Desktop host file sharing |
| Default write mode | **Read-only**; `rw` temp writes are not saved back | Usually **read/write** |
| Changes to source data | Does not write back to host under build `rw` mechanics | Can write directly to host when mounted `rw` |
| Retained artifacts | Only outputs written **outside** the build mount and kept in the stage | Host data exists independently of the image |

In a Dockerfile, `COPY` puts needed files into the image; `RUN --mount=type=bind` borrows temporary inputs. In Compose, service `volumes` apply when running containers and **do not appear inside Dockerfile `RUN` steps**.

## 14. Development Configuration Differs from Production

Source-code bind mounts speed up development, yet introduce risks if copied unchanged into production:

- Containers depend on a **specific path on the host**; moving nodes/hosts may fail to find the source.
- Application code can drift outside image build and test pipelines.
- Read/write mounts can let a container process alter the host repository.
- Hot reload / watch mode is suboptimal for production resource usage and stability.
- Host configuration files may lack clear versioning and backups.

### Separating a Development Compose File

One way to organize:

```text
project/
├── compose.yaml          # default run configuration
├── compose.dev.yaml      # mounts/hot reload strictly for dev
├── app/
└── config/
```

Example dev overrides in `compose.dev.yaml`:

```yaml
services:
  app:
    command: ["node", "--watch", "server.js"]
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
```

Run with explicit files:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

This is an **override separation pattern**; it cannot run alone unless `compose.yaml` declares the service/build/image. Overlapping `target` mounts and Compose merge rules should be verified with `docker compose -f ... config`.

In production, prefer building and releasing tested images referenced by controlled digests/tags; non-secret configs can be delivered via platform configuration mechanisms, while secrets are managed separately. Only use bind mounts in production when the **host filesystem is an intentionally designed dependency with controlled permissions and backups**.

## 15. Troubleshooting Workflow When Containers Cannot See Code or Config

Investigate from outside in:

1. **Right Docker daemon/context?** `docker context show`; identify Docker Desktop / local / remote.
2. **Does the host source exist with the right type?** Distinguish file vs. directory; check `pwd`, `ls -l`.
3. **How did Compose resolve the path?** `docker compose config`, especially `source` and project directory.
4. **What is the container actually mounting?** `docker inspect --format '{{json .Mounts}}' CONTAINER`.
5. **Does the mount obscure files in the image?** Compare against another container started from the image with no mounts.
6. **What are the permissions and file-sharing setup?** UID/GID, SELinux, Docker Desktop, rootless.
7. **Did the file change yet the app did not reload?** Check the watcher, signals, and application caches.
8. **Is config read-only yet the app tries to write?** Move required writes to a volume/tmpfs; do not open `rw` without controls.

### Quick Check Commands

```bash
docker context show
docker compose config
docker compose ps
docker compose logs --tail 80 app
docker compose logs --tail 80 web

# Substitute the specific ID from docker compose ps -q:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

If the container has stopped, `docker exec` will not run; you can still use `docker inspect` and logs. For config files containing secrets, avoid pasting entire contents into logs or tickets just to check a mount.

### Troubleshooting Table

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| `bind source path does not exist` | Missing source, wrong host/daemon context, or file renamed | Create/verify the right file on the daemon side; do not create dummy directories |
| `not a directory` when mounting Nginx config | Source file accidentally created as a directory by `-v`/Compose short syntax | Check path type; use long syntax + `create_host_path: false` |
| Host source is right, yet container does not see it | Wrong `target`, wrong Compose project/context, or not recreated | Read `.Mounts`, verify source/destination, and recreate the service |
| Container cannot see code `COPY`ed into image | Bind mount onto parent directory **obscured** image files | Mount source at the right target or run unmounted image to compare |
| Edited source, yet HTTP still serves old version | Watcher missed file events or app did not restart | Check file inside container; restart/reload cleanly |
| After editing config file, Nginx still reads old contents | File-level mount may hold old inode; service not reloaded | Inspect mounted file; recreate and validate `nginx -t` |
| Nginx `403`/permission denied reading file | Host permissions, SELinux, container user, or file sharing | Check UID/GID, ACLs, policies, and read permissions |
| App writes unwanted files into host source | Bind defaults to `rw` | Apply least privilege; use `read_only` for configs and separate outputs |
| Dev builds fine, production lacks code | Dockerfile did not `COPY` code and relied on dev bind mount | Build self-contained image with runtime artifacts and test unmounted |
| `node_modules` wrong or missing | Bind source obscured dependencies in image | Use a dedicated volume, install npm in container, update with lockfile |
| `Permission denied` creating file in project | UID/GID, ACLs, `read_only` mount, rootless/userns | Check `id`/`ls -l`/`Mounts[].RW`; adjust permissions deliberately |
| Remote daemon cannot see laptop directory | Bind source resides on daemon's host | Package code into image/registry or provision filesystem on daemon |
| Config leaked in logs/tickets | Ran `cat` or copied config file holding secrets | Read metadata only / redact; move secrets to a dedicated mechanism |
| `--read-only` still allows writing into a mount | Read-only root filesystem does **not** make every bind/volume readonly | Set `read_only: true` explicitly on mounts that need protection |
| Tmpfs runs out of space or container OOMs | Size/memory limits exceeded, temp cache grew quickly | Measure `docker stats`, cap sizes/usage, fix temp file lifecycle |

## 16. Pre-Adoption Checklist for Bind Mounts in a Project

- **Which exact files need sharing?** Mount a specific file when only config is needed; source directory for development.
- **Who is allowed to write?** Dev source can be `rw`; configs/CAs should usually be `ro`.
- **Does the source already exist?** Use `create_host_path: false` in Compose long syntax to fail fast.
- **Does it obscure important image files?** Check targets, especially `/app` and `/etc/nginx/conf.d`.
- **Can the image run standalone without binding source?** Test with `docker run` without mounts.
- **Does hot reload depend on filesystem events?** Test on the target Docker Desktop/WSL/CI environment.
- **Do native dependencies differ by OS/CPU?** Do not mix host `node_modules`/venvs with Linux containers.
- **Does the file contain secrets?** Keep them out of repositories and broad binds; use proper secrets mechanisms.
- **Is persistent state needed?** Use named volumes/storage rather than putting databases inside host source directories by default.
- **Are temporary files needed?** Use tmpfs/volumes per capacity and security requirements.
- **Does it run on remote daemons or multiple hosts?** Avoid personal paths; standardize artifact/config delivery.
- **Did you verify `docker inspect .Mounts`?** Do not trust YAML alone.
- **Is there a config-change and rollback process?** Validate before recreating/reloading; track config versions.
- **Does cleanup leave host data intact?** `docker compose down` does not delete bind sources; do not prune or delete host files recklessly.

## 17. Self-Check Questions and Exercises

**Q1.** How do bind mounts differ from Docker named volumes in data source and lifecycle?

**Q2.** When binding an empty host directory onto `/workspace`, why can files already `COPY`ed into the image disappear from the container's view?

**Q3.** How does `docker run --mount type=bind,src=...,dst=...` differ from `-v src:dst` when the host source does not exist?

**Q4.** In Compose, what do `read_only: true` and `bind.create_host_path: false` mean?

**Q5.** Why should `default.conf` be mounted **file → file** instead of mounting all of `/etc/nginx/conf.d` in the Nginx example?

**Q6.** Editing `server.js` on the host updated what `docker compose exec app cat` reads, yet the HTTP endpoint still returns v1. What are the causes and next check steps?

**Q7.** Why might an Nginx config file saved by a host editor not be picked up by the container through a single-file bind mount?

**Q8.** Why is `.dockerignore` not enough to prevent a host `node_modules` directory from appearing via a runtime bind mount?

**Q9.** A container has `read_only: true` at the service level yet can still write to a named volume. Is that a contradiction?

**Q10.** A program needs to write temporary files that do not need saving, while the container's root filesystem is read-only. Which mount can you use, and what limits must you watch?

**Q11.** The CLI runs on a laptop, while the Docker context points to a daemon on another machine. Why might binding a laptop directory fail?

**Q12.** In CI/CD, why shouldn't a production image run merely by bind-mounting source from a checkout?

**Q13.** A container cannot write to a host file despite an `rw` bind mount. Name three causes unrelated to mount options.

**Q14.** If a config contains passwords, should you put them directly in `./config/default.conf`, commit to Git, and mount `:ro`? Why or why not?

**Q15.** Design a development configuration for a Node app with dependencies, taking source from the host while keeping `node_modules` inside the Linux container.

### Answer Hints

1. Bind mounts use files/directories from the daemon host; named volumes are managed by Docker/drivers. Removing a container does not automatically delete either the bind source or the named volume.
2. Linux mounts **obscure** underlying image paths; they do not merge data.
3. `--mount` fails by default when the source is missing; `-v` can create an empty host directory.
4. `read_only` prevents the container from writing through the mount; `create_host_path: false` prevents creating an unintended source when missing.
5. It replaces only the targeted config file; mounting the whole directory can obscure other configs in the image.
6. File sharing worked, yet the watcher/app did not reload. Check logs, restart the app cleanly, and re-query the endpoint.
7. The editor may use atomic replace/rename, leaving a single-file bind mount pointing to the old file/inode; inspect mounts and recreate/reload appropriately.
8. `.dockerignore` affects the build context/`COPY`; runtime bind mounts take host files directly and ignore those rules.
9. No. The root filesystem and individual mounts have independent permissions; you must set `read_only` on the mount itself to make that mount read-only.
10. Use tmpfs, bounded by `size` and memory cgroup limits; data is lost when unmounted and may swap depending on the host.
11. Bind sources attach from the **daemon's host**, not automatically from the CLI machine's directories.
12. Images must contain tested, reproducible code/artifacts runnable across nodes; bind-mounting checkout sources does not guarantee that.
13. UID/GID/ACLs, SELinux/AppArmor, rootless/user namespaces, Docker Desktop file sharing, or host filesystem permissions.
14. No. `ro` neither encrypts nor protects secrets from repos/logs; use a secret manager or Compose secrets with proper access controls.
15. Bind `./app:/workspace`, attach a **separate named volume at `/workspace/node_modules`**, install dependencies from the lockfile **inside the container**, and update the volume when the lockfile changes.

## Official References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host file/directory mounting mechanics, `ro`, `-v` vs. `--mount`, obscuring image content, SELinux, and Docker Desktop.
- [Docker Docs — Compose container specification, volumes](https://docs.docker.com/reference/compose-file/container-spec/#volumes): short/long syntax, `type: bind`, `read_only`, and `bind.create_host_path`.
- [Docker Docs — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary data, memory limits, `--tmpfs`, and mount lifecycle.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): comparing named volumes with bind mounts and population behavior.
- [Docker Docs — Develop your app with Compose](https://docs.docker.com/compose/how-tos/): development tooling, service configuration, build, and runtime.
- [Docker Docs — Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): syncing/rebuilding on file changes when bind mounts and watchers fall short.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/): supplying configuration data to services.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): controlled secret distribution.
- [Docker Docs — Build cache and bind mounts](https://docs.docker.com/build/cache/optimize/): bind mounts at build time, **distinct** from runtime binds.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `WORKDIR`, `COPY`, `CMD`, and image impact.

**Key takeaway:** Use **read-write bind mounts for source code in development** when live editing from the host is needed; use **read-only bind mounts for non-secret configuration files** when supplying runtime configuration. Always verify the exact source/target, host permissions, and `docker inspect .Mounts`; remember that mounts **obscure image data** and file watchers are separate from the mount itself. For production, prefer self-contained images, intentionally managed configs/secrets, and named volumes or tmpfs for their respective data classes.
