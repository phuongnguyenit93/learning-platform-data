# Development Workflows

## Avoiding Conflicts Between Host Dependency Directories and Container Environments

A major benefit of Docker Compose during development is **bind-mounting source code from the host into the container**: you edit files in your familiar editor, and the app inside the container picks up changes without rebuilding an image for every line of code. However, if you mount the entire project directory onto the exact path holding libraries installed inside the image, you can accidentally **shadow the container's dependency directory** and replace it with host data.

For example, with Node.js:

~~~yaml
services:
  web:
    build: .
    volumes:
      - .:/workspace
~~~

If the Dockerfile ran **npm ci** and created **/workspace/node_modules**, the line **.:/workspace** overlays the host project directory onto **/workspace** inside the container. Consequences:

- Host **has no node_modules**: the app may report **Cannot find module 'express'**, even though Docker build just installed Express successfully.
- Host has **node_modules from Windows/macOS**: the Linux container may see host libraries with binaries, symlinks, permissions, or layouts incompatible with its environment.
- Host has **node_modules from a different Node version/lockfile**: loaded dependencies may not match the built image; bugs can surface after a package upgrade.
- Dependency artifacts are accidentally written back from the container to the host: your editor, Git, and local tools see unwanted files.

**Core solution:** Separate **source code that needs syncing** from **dependency directories managed for the container environment**. A common Compose dev pattern is bind-mounting source code to **/workspace**, while attaching a **separate named volume to /workspace/node_modules**. Run **npm ci** inside the container to install dependencies from **package-lock.json** directly into that volume.

This lesson belongs to the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module covers declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data for reproducible development and integration-testing environments. Here, you learn how to organize **source bind mounts**, **dependency directories**, **image builds**, and **volume lifecycles** so code editing stays fast without environment drift.

### 1. Learning Objectives

After this lesson, you can:

1. Explain why bind-mounting **.:/workspace** can shadow libraries installed into the image by **RUN npm ci**.
2. Distinguish source code, lockfiles, **host node_modules**, **image node_modules**, and **named-volume node_modules**.
3. Identify the risks of mixing binaries across Windows/macOS/Linux, x86_64/ARM64, and glibc/musl.
4. Combine a **source bind mount** with a **nested named volume** for dependencies in Docker Compose.
5. Understand the role of **volume.nocopy: true**, volume copy-up behavior, and why dependency versions must still be managed explicitly.
6. Generate **package-lock.json** using containerized tools and run **npm ci** for consistent lockfile-based installs.
7. Run a **Node.js/Express + Redis** lab using two files (**compose.yaml** and **compose.dev.yaml**), verifying health and source edits.
8. Reproduce **MODULE_NOT_FOUND** with an optional service missing the `node_modules` volume, then compare it against the working dev service.
9. Distinguish **rebuilding the image**, **recreating the container**, **restarting the process**, and **refreshing the dependency volume**.
10. Apply the same principle to Python **.venv**, PHP **vendor**, Rust **target**, and other cache/build folders, while cleaning up without data loss.

### 2. Root Mechanism: Mounts Shadow Existing Image Paths

Suppose a Dockerfile:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci

COPY server.js ./
CMD ["node", "server.js"]
~~~

In the built image, **/workspace** contains:

~~~text
/workspace/
├── package.json
├── package-lock.json
├── server.js
└── node_modules/
    └── express/
~~~

If you run a container **without a bind mount**, Node uses **/workspace/node_modules** provided by the image.

But when Compose declares:

~~~yaml
services:
  web:
    build: .
    volumes:
      - type: bind
        source: .
        target: /workspace
~~~

**/workspace displays the contents of the host directory**. If the host only contains:

~~~text
project/
├── package.json
├── package-lock.json
└── server.js
~~~

the container sees exactly those files at **/workspace**, while **node_modules present in the image is no longer visible through the shadowed path**.

**Common misconception:** Docker **does not delete libraries from the image** when bind-mounting. The image layers remain intact. Only the path in the **running container's filesystem view** is shadowed by the new mount. Running another container from the same image **without the bind mount** still finds the libraries.

~~~mermaid
flowchart TB
    Image["Image after Docker build<br/>/workspace/server.js<br/>/workspace/node_modules"] --> Mount["Container runtime"]
    Host["Host directory ./<br/>server.js, package.json<br/>no node_modules"] --> Bind["Bind . → /workspace"]
    Bind --> Mount
    Mount --> Hidden["/workspace inside container<br/>reflects host contents"]
    Hidden --> Error["require('express') may fail"]
~~~

**You cannot fix this just by adding COPY . . or RUN npm ci to the Dockerfile** if a bind mount still shadows the exact path holding dependencies. You must examine both the **build-time filesystem** and **runtime mounts**.

### 3. Three Places Libraries Can Live

| Storage Location | Created By | Controlled By | Risks |
|---|---|---|---|
| **Host ./node_modules** | npm/yarn/pnpm run on host | Host toolchain and OS | May be incompatible with Linux containers; can slip in via bind mount |
| **Image /workspace/node_modules** | **RUN npm ci** during docker build | Dockerfile, image, and lockfile | Can be **shadowed by /workspace bind mount** at runtime |
| **Named volume node_deps at /workspace/node_modules** | **npm ci** run inside container or initial copy-up | Container runtime and volume lifecycle | Can retain stale dependencies across rebuilds unless refreshed intentionally |

A reliable development pattern must answer:

1. **Where does source code come from?** In dev, usually from the host for fast editor iterations.
2. **Where do dependencies come from?** Must be installed by the runtime/toolchain inside the container from a managed lockfile.
3. **Are dependencies shadowed?** Is there a separate nested mount, or is the install directory outside the bind mount?
4. **When dependencies or the image change, what updates the volume?** You cannot expect an image rebuild to automatically refresh an existing named volume.

### 4. Why Host and Container Dependencies Are Not Always Interchangeable

Not every package contains OS-bound binaries; **Express is primarily JavaScript** and works across many platforms. However, real projects frequently depend on packages containing **native addons, executables, or prebuilt binaries**.

Sources of incompatibility:

| Axis of Difference | Example | Potential Symptom |
|---|---|---|
| **Operating system** | Windows host and Linux container | Incompatible binary format/extension or execute permissions |
| **CPU architecture** | ARM64 laptop, amd64 container | Native module "wrong architecture", fails to load binary |
| **C runtime / distro** | Debian/Ubuntu glibc vs. Alpine musl | Prebuilt binary expects different system libraries |
| **Runtime version** | Node 18 on host, Node 22 in container | Native ABI or API mismatch |
| **Dependency layout** | npm, pnpm symlink layout, Yarn Plug'n'Play | Unexpected directory or symlink structure |
| **Permissions and file sharing** | Linux UID/GID, Docker Desktop/WSL | `EACCES`, file watching fails |
| **Lockfile state** | Host installed from old lockfile, container builds from new one | Missing modules / version drift |

Therefore, **never use "node_modules works on my machine" as proof that mounting it into a container is valid**. With native modules such as certain versions of **sharp**, **sqlite3**, or packages shipping platform-specific binaries, discrepancies may appear only at runtime, causing hard-to-reproduce bugs across teammates.

### 5. Solution Pattern: Source Bind Mount Plus a Dedicated Dependency Volume

Common dev configuration:

~~~yaml
services:
  web:
    build: .
    working_dir: /workspace
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node_deps
        target: /workspace/node_modules
        volume:
          nocopy: true

volumes:
  node_deps:
~~~

Visualizing the filesystem:

~~~mermaid
flowchart LR
    Host["Host project ./<br/>package.json, server.js"] -->|"bind mount"| Code["Container<br/>/workspace"]
    Volume["Named volume node_deps<br/>installed via npm ci in container"] -->|"nested mount"| Deps["/workspace/node_modules"]
    Code --> Node["Node process"]
    Deps --> Node
    Node --> Result["Fresh source + container-native dependencies"]
~~~

The two mounts have **nested target paths**:

- **.:/workspace** makes host code and lockfiles appear immediately in the container.
- **node_deps:/workspace/node_modules** ensures the dependency path inside the container is backed by a **named volume**, independent of host **./node_modules**.

Even if the host contains **./node_modules**, the nested mount at **/workspace/node_modules** points the container to its **dedicated volume** at that path instead of consuming host libraries directly.

**volume.nocopy: true** instructs Docker not to automatically copy pre-existing data at the image's mount target into a newly created volume, as supported by Docker Compose/Engine. This keeps the lab from relying on implicit copy-up; we will **run npm ci inside the container** to populate the volume. Without **nocopy**, an empty Docker volume usually **copies existing target contents from the image** on initial creation. Copy-up can be handy, yet **does not guarantee an existing volume stays in sync across future image rebuilds**.

**Remember:** An existing named volume has an independent lifecycle. Rebuilding the image does not erase or clean that volume; to get updated dependencies matching the lockfile, you must run an explicit update step.

### 6. Why Use `npm ci` Instead of `npm install` in Lockfile Workflows?

**npm ci** is designed for when a valid **package-lock.json** exists:

- Installs dependencies strictly per the lockfile and typically **does not modify package.json/package-lock.json**.
- Errors out if declared dependencies disagree with the lockfile instead of silently resolving a different tree.
- Removes existing **node_modules** contents at the install location and rebuilds them from the lockfile, avoiding stale dependencies.

In the lab, running **npm ci** inside the container is a practical way to standardize dependencies for the image's Linux/Node environment. However, running **npm ci on every startup** adds startup latency and may require network/cache access; larger projects can optimize with scripts or image/volume caching, provided lockfile verification and error handling remain clear.

**Do not use a workaround that checks "does node_modules already exist" and skips installation forever.** Directory existence does not prove versions match. If the lockfile changes without reinstalling, the app can misbehave or fail mysteriously.

### 7. Lab: Run a Clean Image, Reproduce the Bind-Mount Error, Then Fix It with a Volume

This lab builds a **Node.js/Express + Redis** stack. The goal isn't learning Express, but observing three setups:

- **Base image:** Dockerfile installs dependencies into the image; no source bind mount. Container runs cleanly using image libraries.
- **Broken dev:** Bind-mounts the whole project to **/workspace** without a nested volume. When host lacks **node_modules**, Express is shadowed and the process fails to start.
- **Correct dev:** Bind-mounts source while placing **/workspace/node_modules** on a dedicated named volume and running **npm ci** inside the container. Dependencies match the environment while source remains editable on the host.

We use **compose.yaml** as the base and **compose.dev.yaml** as an override **explicitly selected via -f**. Naming a file **compose.dev.yaml does not auto-load it** when invoking Compose without `-f`; this prevents dev settings from accidentally leaking into other environments.

#### 7.1. Prepare the Project

You need Docker Engine running, Compose plugin v2, a terminal, an editor, and initial Internet access to pull Node/Redis images and npm packages. Host port **8089/TCP** must be free.

Create a **new, clean directory without node_modules**:

~~~text
dev-deps-boundary-lab/
├── compose.yaml
├── compose.dev.yaml
├── Dockerfile
├── .dockerignore
├── .gitignore
├── package.json
├── package-lock.json       # generated in bootstrap step
└── server.js
~~~

**Do not copy node_modules from an existing project into the lab folder.** The error reproduction step relies on the host lacking a dependency directory. Never delete `node_modules` from an active working project just for this lab.

Run all **docker compose** commands below from **dev-deps-boundary-lab**.

#### 7.2. Declare Dependencies via `package.json`

Create **package.json**:

~~~json
{
  "name": "dev-deps-boundary-lab",
  "version": "1.0.0",
  "private": true,
  "type": "commonjs",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "express": "4.21.2"
  }
}
~~~

**Express 4.21.2** is pinned in `package.json` for the lab. The lockfile will further pin transitive dependencies and metadata so **npm ci** reproduces builds reliably. Do not write `package-lock.json` by hand; the next step generates it using npm inside the **Node image**.

#### 7.3. Write `server.js`

Create **server.js**:

~~~javascript
const express = require("express");
const net = require("node:net");

const app = express();
const CACHE_HOST = process.env.CACHE_HOST || "cache";
const CACHE_PORT = Number(process.env.CACHE_PORT || 6379);

function pingRedis() {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    let finished = false;

    function finish(ok) {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(ok);
    }

    socket.setTimeout(1500);
    socket.once("timeout", () => finish(false));
    socket.once("error", () => finish(false));
    socket.once("data", (chunk) => {
      finish(chunk.toString("utf8").startsWith("+PONG"));
    });

    socket.connect(CACHE_PORT, CACHE_HOST, () => {
      socket.write("*1\r\n$4\r\nPING\r\n");
    });
  });
}

app.get("/health", async (req, res) => {
  const ok = await pingRedis();
  res.status(ok ? 200 : 503).json({ status: ok ? "ok" : "not_ready" });
});

app.get("/", async (req, res) => {
  const ok = await pingRedis();
  res.status(ok ? 200 : 503).json({
    message: "Express runs in Docker Compose",
    app_mode: process.env.APP_MODE || "unset",
    runtime_platform: process.platform,
    runtime_arch: process.arch,
    express_path: require.resolve("express"),
    redis_ok: ok
  });
});

app.listen(3000, "0.0.0.0", () => {
  console.log("Web listening on 0.0.0.0:3000");
});
~~~

Notes:

- **require("express")** executes immediately at startup. If **node_modules** is invisible at runtime, Node errors out before binding the port.
- The API binds **0.0.0.0:3000** inside the container so the host can reach it via the published port.
- **/health** returns HTTP 200 only when Redis `PING` succeeds; Compose uses this endpoint to observe readiness.
- **/** returns **express_path** to show where Node resolved the library. Expose path details only in this lab; never expose internal paths, environment variables, or real secrets on public endpoints.

The Redis PING snippet uses **RESP** and Node's standard library to avoid adding an extra dependency just for illustration. It is not a production Redis client. Real applications need authentication/TLS where appropriate, timeouts, retries, reconnect logic, and security policies.

#### 7.4. Dockerfile Installing Dependencies into the Image

Create **Dockerfile**:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY server.js ./

EXPOSE 3000
CMD ["node", "server.js"]
~~~

**Why copy package.json and package-lock.json before server.js?** Docker can reuse the dependency-install layer when only source changes. When the lockfile changes, the `npm ci` layer rebuilds with the new data.

Create **.dockerignore**:

~~~text
node_modules/
.git/
.env
coverage/
dist/
.npm/
*.log
~~~

**.dockerignore affects the build context**, not runtime bind mounts. If the host has `node_modules` and you omit `.dockerignore`, `docker build` can ship unneeded files into the build context—or worse, `COPY . .` in another Dockerfile could copy host dependencies into the image. Prevent both by excluding host dependency directories from the build context.

Create **.gitignore**:

~~~text
node_modules/
.env
dist/
coverage/
*.log
~~~

**.gitignore does not replace .dockerignore.** It only keeps Git from tracking matching untracked files; it does not prevent Docker from bind-mounting host directories. **package-lock.json** should be kept and committed per application workflows, never placed in `.gitignore`.

#### 7.5. `compose.yaml`: Base Uses Image Dependencies, No Bind Mount

Create **compose.yaml**:

~~~yaml
name: dev-deps-boundary-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  web:
    image: dev-deps-boundary-lab:web
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      APP_MODE: "image"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:8089:3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  lockfile:
    image: node:22-alpine
    profiles:
      - tools
    working_dir: /workspace
    volumes:
      - type: bind
        source: .
        target: /workspace
    command:
      - npm
      - install
      - --package-lock-only
      - --ignore-scripts
      - --no-audit
      - --no-fund

volumes:
  redis_data:
~~~

**The `lockfile` service** is a one-shot tool belonging to profile `tools`: it uses Node/npm inside a container to generate/update **package-lock.json** on the host. It has no dependencies and does not require building the `web` image. **Do not run `docker compose --profile tools up -d`** to create the lockfile, as that would also try starting `web` before `package-lock.json` exists. Instead, **target `lockfile` explicitly** in the next step.

**Why does base have no bind mount?** When running from the image, libraries installed at **/workspace/node_modules inside the image** are visible exactly as the Dockerfile created them. This tests a release-like image and reduces host filesystem reliance.

**Cache has a named volume and does not publish port 6379 to the host.** `web` on the same network connects via hostname **cache**, and the healthcheck makes Compose wait until Redis is ready before starting `web`. Lab Redis enables no password; never use that configuration on untrusted networks.

#### 7.6. `compose.dev.yaml`: Source Bind + Dependency Volume

Create **compose.dev.yaml**:

~~~yaml
services:
  web:
    environment:
      APP_MODE: "dev-bind"
    command:
      - sh
      - -c
      - "npm ci --no-audit --no-fund && node --watch server.js"
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node_deps
        target: /workspace/node_modules
        volume:
          nocopy: true

  broken:
    profiles:
      - repro
    image: dev-deps-boundary-lab:web
    working_dir: /workspace
    command: ["node", "server.js"]
    volumes:
      - type: bind
        source: .
        target: /workspace

volumes:
  node_deps:
~~~

**Merged `web` configuration:**

- Keeps **build**, **image**, **ports**, **healthcheck**, and **depends_on** from base.
- Overrides **APP_MODE** from **image** to **dev-bind** while retaining **CACHE_HOST/CACHE_PORT**.
- Adds the source bind mount and nested dependency named volume.
- Overrides `command` to run **npm ci into the volume on every start**, then launch **node --watch server.js**.

**The `broken` service** exists strictly to reproduce the error. It uses the **same image built for `web`** yet mounts only **.:/workspace**, intentionally **omitting /workspace/node_modules**. It belongs to profile **repro**, so it won't start during normal dev runs.

**Important:** In Compose dev, named volume **node_deps** receives a project-scoped Docker name, typically **dev-deps-boundary-lab_node_deps**. Do not hardcode volume names across projects, and never mount another project's dependency volume into the lab. **nocopy: true** keeps an empty volume from inheriting libraries from the image; `web`'s **npm ci** step handles installation.

### 8. Generate the Lockfile Using Node in a Container

In the clean lab directory, after creating **package.json**, **compose.yaml**, **compose.dev.yaml**, **Dockerfile**, and **server.js**, run:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml run --rm --no-deps lockfile
~~~

The second command **explicitly targets `lockfile`**, so even with `profiles: [tools]`, Compose runs this job without enabling the entire profile. `--no-deps` keeps the job standalone without starting unnecessary services; `--rm` cleans up the one-off container on exit. It runs only **npm install --package-lock-only** to generate the lockfile without installing dependencies into host `node_modules`.

After success, the project directory should contain:

~~~text
package.json
package-lock.json
server.js
Dockerfile
compose.yaml
compose.dev.yaml
~~~

**If `node_modules` appeared on the host despite `--package-lock-only`**, inspect the exact command run and project state. Under normal lab execution, no `node_modules` should be created on the host.

**Ownership note on Linux:** The npm container runs as the image's default user and the source bind mount is writable to emit the lockfile. If the generated file is owned by a UID different from your host user, fix ownership strictly within the lab scope per host policy; never run **chmod -R 777** across the repo. On Docker Desktop/WSL, UID/GID behavior may differ.

**Do not exclude `package-lock.json` from Git thinking it is "just a generated file."** Lockfiles are the dependency version contract; for npm-based Node apps, they keep builds and CI stable. When changing dependencies, update the lockfile deliberately.

### 9. Experiment A: Base Image Works Without Bind Mounts

Validate using only the base file:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d --build
docker compose -f compose.yaml ps
~~~

Wait for `cache` and `web` to become healthy; if startup lags, inspect logs:

~~~bash
docker compose -f compose.yaml logs --tail=60 cache web
~~~

Test from the host:

~~~bash
curl -i http://127.0.0.1:8089/
curl -i http://127.0.0.1:8089/health
~~~

Example JSON from `GET /`:

~~~json
{
  "message": "Express runs in Docker Compose",
  "app_mode": "image",
  "runtime_platform": "linux",
  "runtime_arch": "x64",
  "express_path": "/workspace/node_modules/express/index.js",
  "redis_ok": true
}
~~~

**runtime_arch** may be **arm64** depending on platform. `express_path` shows the library resolved from **node_modules inside the container image**, not proof that the host has Express installed.

Check directly:

~~~bash
docker compose -f compose.yaml exec web node -p "require.resolve('express')"
docker compose -f compose.yaml exec web npm ls --depth=0
~~~

**Expected:** Express is found and npm lists valid dependencies.

At this point, the Dockerfile and image are proven to contain all dependencies needed to run. If the next step reports missing Express, the cause isn't a broken build: **a runtime mount is shadowing the path installed in the image**.

Stop base containers while keeping the Redis volume:

~~~bash
docker compose -f compose.yaml down
~~~

This preserves volume data by default; **do not pass `-v`** when data must be kept.

### 10. Experiment B: Reproduce the Bind Mount Shadowing `node_modules` Error

Verify the **host project directory still has no `node_modules`**. If you previously ran **npm install on the host**, this demo may not trigger the expected error. **Do not delete a dependency folder from a real project**; test in a fresh lab directory or inspect why the host has it.

The next command reuses the image built in Experiment A while starting **broken**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile repro run --rm --no-deps broken
~~~

Explanation:

- **-f compose.yaml -f compose.dev.yaml** merges base and dev files.
- **--profile repro** enables `broken` (though some targeting commands also select it).
- **run --rm** creates a one-off container, executes `broken`'s command, and removes it on exit.
- **--no-deps** skips starting Redis/web during this import-error test.
- **broken** bind-mounts **.:/workspace** without **node_deps:/workspace/node_modules**.

With no `node_modules` on the host, this **is expected to fail** with output similar to:

~~~text
Error: Cannot find module 'express'
Require stack:
- /workspace/server.js
code: 'MODULE_NOT_FOUND'
~~~

This **is not an unintended lab failure**; its exact purpose is proving the Dockerfile installed Express, yet **the source directory bind mount shadowed the library at runtime**.

If the host happens to have **node_modules**, `broken` may run for pure-JS Express or fail differently on native dependencies. That **does not disprove the mount behavior**—it means the container is consuming host dependencies, the exact situation a robust dev design avoids.

### 11. Experiment C: Proper Dev Setup with Nested Dependency Volume

Explicitly select **both files**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

In the effective `web` config, verify two mounts exist:

~~~yaml
volumes:
  - type: bind
    source: /path/to/host/project
    target: /workspace
  - type: volume
    source: node_deps
    target: /workspace/node_modules
    volume:
      nocopy: true
~~~

This is an **illustrative excerpt**. Compose normalizes absolute paths, volume names, and field ordering; your actual host path will differ.

Start up:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=60 web
~~~

**Expected sequence:**

1. Build image installing Express from `package-lock.json`.
2. Create `web` container with bind **/workspace** and volume **/workspace/node_modules**.
3. On container start, **npm ci --no-audit --no-fund** installs dependencies **into named volume `node_deps`**.
4. **node --watch server.js** launches the API reading host source.
5. Redis becomes healthy and `web` returns HTTP 200 at **/health**.

Note: **npm ci** may download packages on first run, so `web` won't be ready immediately upon container creation. Healthchecks must tolerate normal startup duration. On slow networks, raise timeout/retries/start_period with justification or optimize npm caching; never alter healthchecks to always exit 0 to mask errors.

Verify HTTP:

~~~bash
curl -i http://127.0.0.1:8089/
curl -i http://127.0.0.1:8089/health
~~~

`GET /` JSON will show **app_mode=dev-bind**, **express_path** still pointing to **/workspace/node_modules/express/index.js**, and **redis_ok=true**.

Verify inside the container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec web node -p "require.resolve('express')"
docker compose -f compose.yaml -f compose.dev.yaml exec web npm ls --depth=0
docker compose -f compose.yaml -f compose.dev.yaml exec web node -e "const fs=require('node:fs'); console.log(fs.existsSync('/workspace/node_modules/express'))"
~~~

Expected:

~~~text
/workspace/node_modules/express/index.js
dev-deps-boundary-lab@1.0.0 /workspace
└── express@4.21.2

true
~~~

npm output formatting can vary across versions, yet must show the dependency properly installed.

**Why did `broken` fail while `web` succeeded?** Both bind-mounted source; only **web has the nested `/workspace/node_modules` volume and in-container `npm ci` step**. `web`'s dependencies no longer depend on host `node_modules`.

### 12. Inspect Both Mounts to Verify the Root Cause

Do not rely solely on source YAML. Get the running container ID:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml ps -q web
~~~

Substitute the real ID for **CONTAINER_ID**:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
~~~

In the mounts list, look for:

- A **bind** entry with **Destination=/workspace**.
- A **volume** entry with **Destination=/workspace/node_modules**.

Do not confuse Docker's managed volume **Source** path with **./node_modules on the host**. Named volumes live under Docker/driver storage, and on Docker Desktop the actual path may reside inside the Linux VM rather than an easily browsable host folder.

You can inspect volumes via:

~~~bash
docker volume ls
~~~

The lab volume will typically be named **dev-deps-boundary-lab_node_deps** depending on project name. **Never manually chmod or copy dependency files via the Mountpoint path while containers run**; let npm and Docker manage volume contents.

### 13. Editing Source: When Does Hot Reload Work?

With the dev command:

~~~yaml
command:
  - sh
  - -c
  - "npm ci --no-audit --no-fund && node --watch server.js"
~~~

Node 22 includes **--watch**: when it detects edits to watched files, it restarts the app process. Edit **server.js on the host**, changing:

~~~javascript
message: "Express runs in Docker Compose",
~~~

to:

~~~javascript
message: "Source updated from host",
~~~

and run:

~~~bash
curl http://127.0.0.1:8089/
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=40 web
~~~

If file watching over Docker Desktop/WSL or remote filesystems misses events, do not immediately blame the bind mount. First inspect the actual file inside the container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec web grep "Source updated" /workspace/server.js
~~~

If the file updated yet the watcher did not restart, you can intentionally restart the lab service:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml restart web
~~~

**Restart differs from rebuild:** When editing only bind-mounted **server.js**, the image does not need rebuilding for the dev container to see new source. However, restarting this lab service re-runs **npm ci**, increasing startup time on larger projects. When verifying whether a newly built image embeds updated source, use **up -d --build** intentionally.

**Never let live file watchers replace a production strategy.** In CI and production, run images built from controlled source rather than live code open in a developer's editor.

### 14. Changing `package.json` or `package-lock.json`: What About the Old Volume?

This is the second major failure mode after `node_modules` shadowing. A named volume exists independently of the image, so:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
~~~

rebuilds the image yet **does not automatically wipe/replace existing `node_deps` contents**. If `web`'s command only runs **node server.js** and relies on `node_modules` from an earlier install, libraries can go stale.

The lab avoids this by running **npm ci before starting Node**. When changing dependencies, follow this workflow:

1. Edit **package.json** intentionally.
2. Update **package-lock.json** using compatible npm (you can use the `lockfile` service).
3. Review diffs for both `package.json` and the lockfile to avoid unintended broad version bumps.
4. Re-apply the dev build/runtime so `web` runs **npm ci** into the dependency volume.
5. Verify **npm ls --depth=0**, imports, and a real integration test.
6. Let CI build clean images from the same lockfile without reusing developer caches/volumes as dependency sources.

Example updating the lockfile after editing `package.json`:

~~~bash
docker compose -f compose.yaml run --rm --no-deps lockfile
docker compose -f compose.yaml -f compose.dev.yaml up -d --build web
docker compose -f compose.yaml -f compose.dev.yaml exec web npm ls --depth=0
~~~

If **package.json** and **package-lock.json** mismatch, **npm ci** errors out. That is a signal to fix the lockfile—**not a reason to discard lockfiles or silently switch to `npm install` at startup**.

**When should you delete the dependency volume?** Consider it if `npm ci` cannot recover state, the volume is corrupted, or you intentionally upgraded a major runtime/OS and want a clean reset. First identify **the exact dependency volume**, distinguishing it from **redis_data or other database volumes**. Never run **docker compose down -v** when only intending to clean `node_modules`; that command can wipe the project's **Redis volume too**.

### 15. Clean Up the Dependency Volume Intentionally Without Deleting Wrong Data

In this lab, the two named volumes serve completely different purposes:

| Volume | Mount | Contents | Reconstructible? |
|---|---|---|---|
| **node_deps** | **/workspace/node_modules** | Dependencies installed from package-lock | **Yes**, via `npm ci` and appropriate npm registry |
| **redis_data** | Redis **/data** | Redis/AOF data written by service | **Not guaranteed** without backup/restore |

Suppose you genuinely want to reset the dependency volume. **Only on the lab project**, do:

1. Stop only `web` so no process is actively using `node_deps`.
2. Inspect **docker volume ls**, **docker volume inspect**, and `web`'s mounts to confirm **the exact volume name**.
3. Ensure no container still references that volume; Docker refuses to delete volumes attached to containers even when stopped.
4. Only after confirming, remove **only the `node_deps` volume** using the appropriate workflow; never touch `redis_data`.
5. Restart `web` so `npm ci` repopulates a fresh dependency volume.

**There is no single hardcoded `docker volume rm` command safe for every project name.** Compose may use **-p**, `COMPOSE_PROJECT_NAME`, or external/custom volume names. Always identify the actual volume rather than copying a deletion command from an example unchecked.

A non-destructive cleanup command for the entire lab when finished:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

This removes project containers and networks while **preserving both `node_deps` and `redis_data` by default**. If you need Redis or other data backups, use dedicated backup/restore procedures; **volume persistence is not a backup**.

### 16. Roles of Dockerfile Cache, `.dockerignore`, and Bind Mounts

These mechanisms act at different stages:

| Mechanism | When It Takes Effect | Purpose | What It Cannot Solve |
|---|---|---|---|
| **Dockerfile COPY package + RUN npm ci** | **Build time** | Installs dependencies in image and leverages layer cache | If runtime bind shadows `/workspace`, image deps are hidden |
| **.dockerignore** | **Build context** | Keeps host `node_modules` and junk out of Docker build | Does not block host directories from appearing via bind mounts |
| **Bind mount .:/workspace** | **Container runtime** | Updates source rapidly from host | Can shadow image contents at target |
| **Named volume /workspace/node_modules** | **Container runtime** | Isolates dependencies from host source | Can hold stale dependencies unless reinstalled |
| **npm ci in container** | **Runtime/install step** | Installs exact lockfile dependencies into container/volume filesystem | Does not replace image version control or data backups |
| **Lockfile** | **Dependency resolution** | Pins dependency tree versions | Does not fix incompatible host binaries if host modules are reused |

An easily missed mistake: a Dockerfile ends with **COPY . .** while `.dockerignore` lacks `node_modules`. If the host installed `node_modules`, `COPY` pulls host dependencies into the image and breaks the build environment. **Always inspect the build context and exclude dependency directories in `.dockerignore`.**

Another mistake: putting `node_modules/` in **.gitignore** and assuming Docker builds and bind mounts skip it too. False. Git, Docker build context, and runtime bind mounts are three independent mechanisms.

### 17. Separate Base and Dev Files So Mounts Never Reach Production

The lab used:

~~~text
compose.yaml      # image/build, network, healthcheck, Redis volume
compose.dev.yaml  # source bind, dependency volume, file watch
~~~

Commands with explicit intent:

~~~bash
# Run base config without source bind:
docker compose -f compose.yaml up -d --build

# Run dev, merging source bind and named volume:
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
~~~

A file named **compose.dev.yaml** is a project-chosen optional file; **Compose does not merge it automatically just because it exists**. In CI, pass the exact **-f** list so only intended config runs. If a project also has **compose.override.yaml**, omitting **-f** causes the CLI to auto-load that default override; never let dev bind mounts slip into production jobs.

**Never carry workstation source binds into production** as a default. Images must embed built, tested, and versioned code and dependencies; production runtimes should never depend on code folders on a developer's laptop.

If another environment like CI wants to run smoke tests by service name, it can run **docker compose -f compose.yaml up -d** or select a CI file, then run **docker compose run --rm ...** with an appropriately declared test service. Using Redis and a named volume in tests does not guarantee clean state; isolate project names/test data per run.

### 18. Alternative Patterns

**Pattern A — Bind-mount individual source files/subfolders instead of the whole project.**

~~~yaml
services:
  web:
    build: .
    volumes:
      - ./server.js:/workspace/server.js
~~~

Without mounting over **/workspace**, **/workspace/node_modules inside the image** stays visible. This is simple for small projects, though you must list editable source/config paths; if `package-lock.json` changes, the image still needs rebuilding/reinstalling.

**Pattern B — Install libraries outside the bind-mounted directory.**

In Python, place a virtual environment at **/opt/venv** in the image and bind-mount source into **/workspace**; the venv isn't shadowed. In Node you can place a dependency directory outside source and configure **NODE_PATH**, though you must evaluate module resolution and build tools; for standard Node setups, a nested `node_modules` volume is clearer.

**Pattern C — Compose Watch or a sync tool instead of bind mounts.**

Some Docker Compose versions support **develop/watch** to sync source or rebuild on changes. This avoids mounting the whole project and separates **source syncing** from **rebuilding on lockfile changes**. Still, support and syntax vary by version; check your installed Compose plugin docs rather than swapping workflows blindly.

**Pattern D — Avoid mounting dependency caches into source.**

An npm cache folder like **/root/.npm** is different from executable **node_modules**. You can cache downloaded tarballs to speed up **npm ci** while installing actual dependencies into a dedicated volume. Never treat an npm download cache as proof the app has `node_modules` installed.

### 19. Other Ecosystems Facing the Same Issue

| Ecosystem | Potentially Conflicting Directory | Handling Pattern |
|---|---|---|
| **Node.js/npm** | **node_modules/** | Nested volume at dependency path or bind only needed source |
| **Python** | **.venv/** inside project | Place venv at **/opt/venv** outside bind mount, or use a dedicated volume matching Python version |
| **PHP/Composer** | **vendor/** | Run Composer install inside container, separate volume for `vendor`, or avoid shadowing `vendor` |
| **Rust** | **target/** | Build artifacts depend on target triple/toolchain; use dedicated container volume/cache |
| **Go** | **vendor/**, **GOMODCACHE**, build binaries | Separate module cache and build output; avoid host binaries built for wrong OS/arch |
| **Java/Gradle/Maven** | **.gradle/**, **target/**, **build/** | Keep cache outside source mount or separate build outputs per toolchain |
| **Frontend frameworks** | **.next/**, **dist/**, bundler caches | Isolate container-generated outputs/caches from host when needed and tune watches |

Python image example:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /workspace

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
CMD ["python", "app.py"]
~~~

If you bind-mount only source code into **/workspace**, **/opt/venv** remains intact outside the shadowed path. Still, when **requirements.txt** changes, rebuild or reinstall dependencies intentionally. Never reuse a **.venv** created on Windows to run Linux Python in a container just because both share the same requirements.

**Note:** Not every project needs a nested volume. Pick the design matching where dependencies actually live and your dev goals. If dependencies sit outside the bind path unshadowed, adding an extra volume adds unnecessary complexity.

### 20. When Do File Watches, Permissions, and Filesystems Slow Down Dev?

Beyond dependency directories, bind mounts introduce other side effects:

- **File watching over Docker Desktop/WSL:** host file events travel into containers differently than on native Linux. If a watcher fails to reload, verify the file updated inside the container before debugging code.
- **UID/GID:** when containers write into bind mounts on Linux, new files can have UIDs/GIDs mismatched with the host user. Use appropriate user mapping or container users, verify permissions, and never make the entire repository world-writable.
- **Symlinks/case sensitivity:** managers like pnpm rely on symlinks; Windows/macOS and Linux differ in filesystems, filename casing, and execute bits. Installing dependencies inside the container lowers risk.
- **I/O performance:** mounting hundreds of thousands of `node_modules` files across filesystem sharing can be slow. Docker named volumes typically reduce host–VM filesystem chatter, though speed depends on workload.
- **Live editing and build outputs:** watch processes can write **dist/**, **coverage/**, or caches. Direct outputs to a volume/temp path or ignore appropriately if you don't want generated files flooding the host.
- **Accidental host writes:** writable bind mounts let container processes modify host files within the mount. Consider **read_only: true** on source binds when the container only reads source and has separate RW volumes for dependencies/outputs.

Example hardening the source mount:

~~~yaml
services:
  web:
    volumes:
      - type: bind
        source: .
        target: /workspace
        read_only: true
      - type: volume
        source: node_deps
        target: /workspace/node_modules
~~~

Test this setup with your actual tooling: `npm ci` needs write access to the nested volume, watchers read source, and some frameworks write caches or generated files under `/workspace` needing dedicated volumes/paths. **Do not apply `read_only` blindly and assume all nested mounts are also read-only**; permissions apply per mount.

### 21. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Verification and Fix |
|---|---|---|
| **Cannot find module 'express'** right after binding source | Mount **.:/workspace** shadowed image `node_modules` | Inspect `docker inspect Mounts`, `require.resolve`; add nested dependency volume and `npm ci` |
| Docker build ran `npm ci` fine yet runtime lacks packages | Image dependencies shadowed by runtime mount | Distinguish build-time image from runtime container filesystem |
| Local host Node works, container errors on native addon | Host `node_modules` built for wrong OS/arch/libc/Node ABI | Reinstall inside container environment; avoid mounting host dependencies |
| After editing `package.json` app still runs old package | Named volume retained stale dependencies without reinstalling | Update lockfile, run `npm ci` inside container, check `npm ls` |
| **npm ci** reports package/lockfile out of sync | `package.json` differs from `package-lock.json` | Update lockfile intentionally; never delete lockfile carelessly |
| **npm ci** hits `Permission denied` in `node_modules` | Volume owner/UID incompatible with runtime user | Check user, mount, owner; fix permissions appropriately |
| Rebuilt image yet dependencies stayed old | Named volume doesn't auto-sync with new image | Ensure startup/install runs against lockfile or refresh volume deliberately |
| Source edits missing inside container | Wrong mount path, wrong `-f` files, wrong cwd | `docker compose config`, inspect mounts, read file inside container |
| Source updated in container yet browser unchanged | File watcher missed event or app cached | Check watch logs, intentionally restart service |
| Dev runs new code while production image stays stale | Source bind shadowed runtime; release wasn't rebuilt | Build clean image and test base without bind mounts |
| `docker compose config` shows both mounts yet `web` isn't ready | `npm ci`/network error, Redis unhealthy, wrong port | Web/cache logs, healthcheck, network, `npm ls` |
| Host has `node_modules` despite using volume | Someone ran `npm install` on host or local tool auto-installed | Check actual source; volumes do not delete host folders |
| Container uses host modules despite having volume | Nested mount missing in active Compose file or typo in target | Check `config`/`inspect` with exact `-f` flags and target |
| **down -v** wiped Redis data | Cleanup command removed all project volumes | Restore from backup; never use `-v` just to reset dependencies |
| Dockerfile `COPY . .` pulled host `node_modules` into image | `.dockerignore` missing `node_modules` | Add to `.dockerignore` and perform clean rebuild |
| Permission errors only on Linux CI | File/volume UID/GID differs from Docker Desktop | Inspect metadata and user; never default to `chmod 777` |
| Host port 8089 already in use | Another process bound that port | Change `HOST_PORT` intentionally; do not mistakenly alter container port 3000 |
| CI passes while dev fails | Clean image works, yet dev bind shadowed deps or volume is stale | Compare base/dev configs, mounts/lockfiles, and logs |
| One dev runs Node 22, another runs Node 18 | Toolchain/version drift | Pin image/toolchain, commit lockfiles, install dependencies in container |

**Recommended debugging sequence:**

1. Verify whether you ran **-f compose.yaml** or **-f compose.yaml -f compose.dev.yaml**; run **docker compose ... config** to inspect the effective config.
2. Confirm containers are actually running/healthy and check logs for **MODULE_NOT_FOUND** or **EACCES**.
3. Inspect mounts with **docker inspect**; verify which mount backs **/workspace** and **/workspace/node_modules**.
4. Verify **package-lock.json** exists, matches `package.json`, and is visible inside the container.
5. Run **npm ls --depth=0** and **require.resolve("express")** in the right container.
6. Isolate whether the failure comes from the file watcher, Node runtime version, platform architecture, or dependency package.
7. Only then reinstall/rebuild/recreate or adjust permissions—never delete all volumes reflexively.

### 22. Self-Practice Exercises

**Exercise 1 — Bind shadowing.** A Dockerfile ran **RUN npm ci** and the image holds **/workspace/node_modules**. The host has **server.js**, **package.json**, and **package-lock.json** with no `node_modules`; Compose mounts **.:/workspace**. Predict why **require('express')** fails. Answer: the bind mount shadows image contents at **/workspace**, including the dependency directory.

**Exercise 2 — Compare `broken` and `web`.** In the lab, run **broken** and **web**; point out the exact two `volumes` entries enabling `web` to read container dependencies while `broken` fails on an empty host.

**Exercise 3 — Distinguish three dependency locations.** Diagram **host node_modules**, **image node_modules**, and **named volume node_deps**. Identify which one runs in base, in `broken` if host has `node_modules`, and in proper dev.

**Exercise 4 — Why isn't Docker build enough?** A teammate adds **RUN npm ci** to the Dockerfile and rebuilds successfully, yet runtime still throws **MODULE_NOT_FOUND**. List what evidence to inspect from **docker compose config**, **docker inspect Mounts**, and **require.resolve**.

**Exercise 5 — Updating the lockfile.** You add a dependency to `package.json` and forget to update `package-lock.json`. When `web` runs **npm ci**, what happens? Why is failing fast better than silently installing unpinned dependencies?

**Exercise 6 — Stale volume.** You rebuild the image after upgrading major Node or packages, yet named volume `node_deps` persists. Why doesn't rebuilding alone guarantee the volume refreshes? Propose a safe refresh procedure that leaves **redis_data** untouched.

**Exercise 7 — OS comparison.** A package with a native addon was installed on a Windows host, and then `node_modules` was bind-mounted into an Alpine container. Name differences involving OS, libc, CPU, and Node ABI; explain why container-side installation is preferred.

**Exercise 8 — Hot reload.** You edit **server.js** on the host, the file updates in the container, yet the endpoint returns old output. How do you check watch logs and what command restarts the dev service? Contrast that with rebuilding the image.

**Exercise 9 — Python equivalent.** A Python project builds **.venv** at **/workspace/.venv** in the Dockerfile, then bind-mounts source **.:/workspace**. Predict the issue and propose moving the venv to **/opt/venv** or an appropriate nested volume.

**Exercise 10 — Separating CI/prod.** Why use a base image without source bind mounts for CI/production and select the dev file explicitly? State the risks of leaving source binds and environment-specific dependency volumes in production config.

**Exercise 11 — Preserving data.** A project has two named volumes: `node_deps` and `redis_data`. A teammate wants to run **docker compose down -v** just to reset `node_modules`. Explain the risk and how to identify the exact dependency volume before any deletion command.

**Exercise 12 — Bind write permissions.** A Node container running as root writes build files into a bind mount so the host user cannot edit them. Why does this happen? Propose user mapping, separate outputs, read-only source mounts, or clean permissions instead of `chmod 777` across the repo.

### 23. Completion Checklist

- [ ] I understand bind mounts can **shadow image filesystem contents**, without deleting contents inside the image.
- [ ] I know **host node_modules** cannot be trusted as a dependency source for Linux containers.
- [ ] I can distinguish **host deps, image deps, and volume deps**.
- [ ] I maintain a valid **package-lock.json** and run **npm ci** inside images/containers.
- [ ] I add **node_modules/** to **.dockerignore** and **.gitignore** for their respective scopes.
- [ ] I know **.dockerignore** does not block runtime bind mounts.
- [ ] I combine a **source bind mount + nested named volume `/workspace/node_modules`** when appropriate.
- [ ] I understand **nocopy** and that volumes do not auto-sync with image rebuilds.
- [ ] I run **docker compose config** to verify dev overrides and volumes are applied.
- [ ] I verify using **docker inspect Mounts**, **npm ls**, and **require.resolve**.
- [ ] I observed the `broken` service fail when the host lacked `node_modules`.
- [ ] I ran dev `web` with Express and Redis healthy and got expected host responses.
- [ ] I understand file watching may need special handling on Docker Desktop/WSL.
- [ ] I know changing dependencies requires updating the lockfile and reinstalling into the volume.
- [ ] I never run **down -v** just to reset dependencies and wipe the Redis data volume.
- [ ] I recognize the same pattern across Python `.venv`, PHP `vendor`, Rust `target`, and other toolchains.
- [ ] I keep dev config separate so host source is never accidentally bound in CI/production.
- [ ] I do not confuse named volume persistence with a verified backup.

Finish the lab using the dev file set:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Docker Compose **preserves named volumes `node_deps` and `redis_data` by default**, so subsequent runs can reuse them. In the lab, **npm ci** still runs before starting `web` to enforce lockfile dependencies. When done with the lab entirely, remove resources by exact project name and data type—never run unchecked prune or `down -v` commands.

**Expected outcome:** You can explain why **node_modules baked into an image can vanish from the filesystem view when bind-mounting host source**, why bringing host dependencies into containers risks incompatibilities, and how to structure Compose dev so **source updates rapidly while dependencies remain cleanly managed for the container environment**. More importantly, you can verify behavior via mounts, lockfiles, and real Node commands while keeping business-data named volumes safe.
