# Distinguishing Source-Mounted Development Mode from Deployment Images

## 1. One Application, Two Ways to Put Code into a Container

When containerizing an application, a foundational question is: **where does the container get its source code?** During development, engineers want to edit a file in their IDE and see updates immediately without rebuilding an image on every keystroke. At deployment time, systems need a built, tested, versioned, and governed artifact; source files on a deployer's machine **must never accidentally alter running application behavior**.

Two common models emerge:

- **Source-mounted development mode (development bind mount):** Code lives on the developer machine's filesystem and is mounted into the container at runtime via a **bind mount**. The app or a file watcher / hot reloader picks up host edits. The image mainly provides the runtime and development tooling.
- **Deployment image:** Application code and compiled artifacts are baked **into the image at build time** using `COPY`/`ADD` or copied from a build stage. Containers run from that specific image; editing host source **never changes** the image's filesystem. To ship a new version, build and publish a new image, then replace containers through the deployment workflow.

The difference is not "dev uses Docker while production does not"; **both run Docker**. The difference lies in **where code originates**, **when changes take effect**, **reproducibility**, and **host coupling**.

```mermaid
flowchart LR
    subgraph Dev["Development: bind source"]
        HostCode["Host filesystem\nsrc/server.js"] -->|bind mount at runtime| DevContainer["Dev container\nnode --watch"]
        DevContainer --> App1["Dev app"]
    end
    subgraph Deploy["Deployment: packaged code"]
        Source["Source + Dockerfile"] -->|docker build| Image["Image with code\nand runtime"]
        Image -->|push/pull or local run| DeployContainer["Deploy container\nnode src/server.js"]
        DeployContainer --> App2["Deployed app"]
    end
```

In module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this topic ties together Docker Engine, Dockerfiles, BuildKit, image layers, volumes, networking, and Compose. Mastering it streamlines your inner dev loop, prevents deployments from depending on host source folders, preserves image provenance, and helps diagnose mounts shadowing built artifacts.

### 1.1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the difference between **bind-mounting source at runtime** and **`COPY`ing source into an image at build time**.
2. Know when source edits take effect immediately versus when reload, restart, or rebuild/recreate is required.
3. Distinguish **hot reload**, **file sync**, **image rebuild**, **container restart**, and **container recreation**.
4. Write a Dockerfile producing a self-contained deployment image alongside a Compose file for bind-mounted development.
5. Run a lab with one HTTP service in both modes, proving the difference via HTTP responses, `docker inspect`, and build logs.
6. Prevent bind mounts from shadowing image-installed `node_modules`, compiled outputs, or configs.
7. Troubleshoot permissions, file-sync delays, file watchers, build caches, project paths, and remote Docker Engines.
8. Design a clean dev–CI–deployment workflow governing secrets, persistent state, tags/digests, and rollbacks.

> **Scope:** Examples use Docker Engine with Linux containers, Docker Compose v2, Node.js 22 for its built-in file watcher, and POSIX shells. Node.js merely serves as an accessible runnable example; the same principles apply to Java/Spring Boot, Go, Python, .NET, and frontend bundlers. No Docker commands were run against the workspace host while authoring; run the steps below only in an authorized lab environment.

## 2. Comparing the Two Models by Operational Properties

| Property | Development: Source Bind-Mounted | Deployment: Packaged Image |
| --- | --- | --- |
| Runtime code source | Host files/directories via bind mount | Files/compiled artifacts **inside the image** |
| When code enters container | At container creation via `volumes`/`mounts` | During `docker build` / BuildKit build |
| Editing a host file | Container usually sees new file; app must reload to use it | Does not alter code inside already-built images |
| Rebuild after every edit? | Usually **no**, for watched bound files | **Yes**, to produce a new release artifact |
| Reproducibility | Depends on host source state, watcher, and runtime | Higher when image digest, config, arch, and dependencies are pinned |
| Sharing via registry | Cannot push a bind mount as part of an image | Image can be tagged, pushed, and pulled via registries |
| Security concerns | Host file access, source/secrets exposure via mounts, dev tools | Artifact provenance, vulnerability scanning, runtime privileges |
| Host filesystem coupling | High: paths, permissions, file-sharing speed | Low for **application code**; volumes still hold durable data |
| Runtime command | Watch/reload/dev server, debugger as needed | Foreground production server or compiled binary |
| Debugging | Direct IDE edits; fast iteration loop | Tied to built image, logs/traces/metrics; code changes go through new releases |
| Best suited for | Local machines, devcontainers, certain integration tests | CI releases, staging, production, governed environments |

**Not everything in production is strictly immutable.** Deployed containers still mount volumes for data, certificates, logs, configs, or caches, and environment variables/secrets vary per target. The crucial point is that **application code is released as part of the image**, independent of mutable host source directories.

### 2.1. How Does a Source Edit Propagate?

**With a bind mount:**

```text
Edit src/server.js on host
  -> Docker bind mount exposes updated file at /app/src/server.js
  -> file watcher detects change (if running)
  -> watcher restarts/reloads process or module
  -> subsequent requests hit updated code
```

**With a deployment image:**

```text
Edit src/server.js in repository
  -> docker build / CI rebuilds artifact
  -> new build produces corresponding image ID/digest
  -> push/pull or select new image
  -> recreate/roll out container from new image
  -> requests to new instances run updated code
```

Common confusion: **seeing a modified file inside a bind mount** does not mean running code has reloaded. Node, Python, or Java processes keep loaded modules in memory until a watcher reloads, JVM hotswap applies, or the process restarts. Likewise, `docker compose restart` **does not rebuild images**, though under a bind mount it can cause the process to reread modified host files.

### 2.2. A Bind Mount Is Not an Image Layer

A mount operates on **the running container's filesystem view**. It neither modifies the image on disk nor creates an image layer. If you inspect:

```bash
docker image inspect myapp:dev
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER_ID
```

`docker image inspect` describes image metadata, whereas `.Mounts` belongs to a container instance. Host files attached by bind mount are never uploaded when you `docker push myapp:dev`.

Conversely, `COPY src/ /app/src/` in a Dockerfile bakes files into the build output. `docker image history` shows build steps, yet verifying actual code requires checking build inputs, image digests, SBOM/provenance, and running smoke tests rather than trusting history strings alone.

### 2.3. "Do Not Bind Source" Does Not Mean "Mount Nothing at All"

A deployment container may still require:

- Named volumes at `/var/lib/app` for databases, uploads, or state.
- Secret files at `/run/secrets` from a secret manager or Compose secrets.
- **Read-only** bind mounts for externally managed config files when architecture dictates.
- Tmpfs at `/tmp` for ephemeral scratch files.
- Network ports, env vars, logging, resource limits, and healthchecks.

Never conflate "source code" with "persistent data." **Never bake database files, private keys, or user uploads into an image simply because deployment images avoid source bind mounts.**

## 3. Development Bind Mounts: How Files Become Visible

### 3.1. Bind-Mounting Source via Docker CLI

Suppose a Node.js container mounts host `./src` to `/app/src`:

```bash
# Syntax illustration only; ./src/server.js must exist to run.
docker run --rm \
  --name dev-sample \
  --mount type=bind,src="$PWD/src",dst=/app/src,readonly \
  -w /app \
  -p 127.0.0.1:18086:8080 \
  node:22-alpine \
  node --watch src/server.js
```

Breakdown:

- `--mount type=bind`: attaches a **Docker host** filesystem path.
- `src="$PWD/src"`: host source directory in a POSIX shell.
- `dst=/app/src`: path read **inside the container**.
- `readonly`: prevents container processes from writing back to host files while your IDE edits normally.
- `node --watch`: asks Node's watcher to restart/reload on watched file edits; filesystem event delivery depends on environment.
- `-p 127.0.0.1:18086:8080`: binds host IPv4 loopback to container port 8080, **unrelated to source mounting**.

This is a **sample command**; the full lab uses Compose below. On PowerShell/Windows, host path syntax differs, and Docker Desktop adds VM folder sharing. With a **remote** Docker daemon, `src` resolves on the daemon host—unlike `docker build`, it does not upload laptop folders to the server.

### 3.2. Host and Container See the Same Tree, Under Different Permissions

On the host:

```text
project/
  src/
    server.js
```

Inside the container with `./src:/app/src`:

```text
/app/
  src/
    server.js
```

File edits via bind mounts can appear nearly instantly, though Docker Desktop VM sharing can introduce latency or differing filesystem notifications compared to native Linux. A watcher missing an event **does not mean Docker copied the code into an image**; inspect mounts, watcher status, and actual file contents.

**Permissions:** Container users differ from host users. Bind mounts can hit `Permission denied` or leave container-created host files owned by root. In development, align UID/GID mappings, run non-root container users, and set clean filesystem permissions. Avoid `chmod -R 777`, `--privileged`, or mounting your entire home directory "for convenience."

### 3.3. Binding Source Shadows Files Already Copied into the Image

If a Dockerfile has:

```dockerfile
WORKDIR /app
COPY src/ ./src/
```

yet you start the container with:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./src:/app/src"
```

then inside the container **host `./src` completely shadows `/app/src` from the image**. There is no automatic merge of "image source + host source."

Consequences:

- Image built with `/app/src/server.js` version A while host holds version B → process sees version B.
- Host directory missing a file copied at build time → process fails with `MODULE_NOT_FOUND` / `FileNotFoundError`.
- Mounting the wrong subdirectory onto the runtime path → app runs code different from the tested artifact.
- Running `docker image inspect` to "verify running code" misleads you if a bind mount overrides it at runtime.

When debugging, inspect **the exact path read by the process**, `docker inspect .Mounts`, and the active launch command.

### 3.4. Why Mounting the Entire Repository Breaks `node_modules`

Suppose a Node.js app installs `node_modules` **inside the image**:

```dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
```

If Compose mounts **the whole repo root**:

```yaml
services:
  app:
    build: .
    volumes:
      - ".:/app"
```

then `.:/app` **hides `/app/node_modules`** installed inside the image. If the host has no `node_modules`, module imports fail. If the host has macOS/Windows `node_modules`, native binaries fail inside a Linux container.

Clean solutions by stack:

1. **Mount only editable source folders**, e.g., `./src:/app/src:ro`, leaving image `/app/node_modules` uncovered.
2. If you must mount the root, isolate `/app/node_modules` in its own named/anonymous volume and **install dependencies inside the matching container environment** (watch out for stale volumes when lockfiles change).
3. Where supported, use Compose `develop.watch` to sync source files selectively and trigger rebuilds on lockfile/Dockerfile edits rather than broad mounts.
4. Use a dedicated dev Dockerfile target if compilers, debuggers, or hot-reload tools differ from release.

Avoid running `npm install` arbitrarily on macOS/Windows hosts and copying `node_modules` into Linux deployment images. Prefer lockfiles and in-build installation matching target OS/CPU architecture.

### 3.5. Named Volumes Are for State, Not Releasing Code

In local dev, a named volume can preserve database state across container recreations while source is bind-mounted from the host. In deployment, named volumes continue serving **data state**. The two mechanisms are orthogonal:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./src:/app/src:ro"     # Development source
      - "app-data:/var/lib/app" # Persistent state

volumes:
  app-data:
```

This snippet illustrates mount separation rather than a runnable production service. Avoid accidentally wiping `app-data` with `docker compose down -v` when you only intended to update code or images.

## 4. Deployment Images: Packaging Artifacts Before Running

### 4.1. An Image Is a Build Output, Not a Runtime Source Folder

A Dockerfile packages source directly:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY src/ ./src/
EXPOSE 8080
CMD ["node", "src/server.js"]
```

When you run:

```bash
docker build -t local/hello-web:1.0 .
```

Docker/BuildKit reads the **build context** filtered by `.dockerignore` and executes `COPY` to assemble the image. Containers run the code baked in at build time. Editing `./src/server.js` **on the host** afterward never changes `local/hello-web:1.0`.

To ship updated code: rebuild the image, assign a new tag/digest, and roll out/recreate containers per your pipeline. Remember `:1.0` is mutable and can be overwritten; an **image digest** pins exact content.

Registry digest references look like `registry.example.com/team/app@sha256:REPLACE_WITH_REAL_DIGEST` (placeholder). Registry manifest/index digests pin distributed artifacts; note that `docker image inspect .Id` shows the local config/image ID rather than the registry manifest digest (especially for multi-platform images). Record real digests from build/push/registry output instead of assuming tag names stay fixed.

### 4.2. Typical Release Workflow

```mermaid
flowchart LR
    Git["Source commit + lockfile"] --> CI["Build & test\nDockerfile / BuildKit"]
    CI --> Image["Versioned image\nmanifest / digest"]
    Image --> Registry["Container registry"]
    Registry --> Deploy["Deploy by digest\nor governed tag"]
    Deploy --> Runtime["Container running\nimmutable app artifact"]
    Runtime --> Observe["Smoke test,\nlogs, metrics"]
```

Essential steps:

- Build from an exact source commit with locked dependency versions.
- Run unit/integration tests, container startup checks, and port/health probes.
- Manage base image updates, vulnerability scans, SBOMs, and provenance/signatures where required.
- Tag by release/commit and record the deployed manifest digest.
- Never mount developer source folders into deployment containers.
- Manage secrets, configs, and runtime limits in the deployment environment.
- Verify rollouts and retain rollback paths to a known image digest.

**Never treat `docker commit` on a dev container as a standard packaging workflow.** A container with bind mounts does not embed mounted contents into committed images, and manual snapshots break source/Dockerfile reproducibility. Releases belong in build pipelines.

### 4.3. `COPY` and BuildKit Caching

When a Dockerfile orders instructions as:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
```

BuildKit reuses the cached dependency layer whenever lockfiles remain unchanged, invalidating only `COPY src` and later steps on code edits. Proper instruction ordering accelerates rebuilds.

By contrast, bind-mounting source at runtime **creates no build cache layers** on edits. These serve two distinct optimization goals:

- **Dev loop:** skip rebuilding on source edits.
- **Release build:** reuse layer caches to build updated immutable artifacts faster.

### 4.4. Build Context and `.dockerignore` Form a Security Boundary

`docker build .` ships the build context to the builder. Keep credentials, private keys, bloated caches, local `node_modules`, unnecessary Git history, and user data out of the context and image.

Example `.dockerignore`:

```dockerignore
.git
.env
.env.*
node_modules
coverage
dist
tmp
*.pem
*.key
```

This list is illustrative; keep `dist` if a pipeline genuinely builds from precompiled host artifacts. Do not break valid builds while trimming context. For build-time secrets, use BuildKit secret mounts per approved policy instead of `ARG`/`ENV`/`COPY` credentials.

### 4.5. Leave Dev Servers and Debug Tooling Out of Releases

Watchers, debuggers, test runners, source maps, and live reloaders belong in development. Deployment images should:

- Run the **production command**, without `--watch` or unneeded hot reloaders.
- Ship only runtime dependencies, using multi-stage builds when compilation is required.
- Run the main process in the foreground with signal handling and graceful shutdown.
- Use a non-root user, drop excess capabilities, and use a read-only rootfs where feasible.
- Avoid publishing debug ports or mounting the Docker socket.
- Keep secrets out of the image (never bundle `.env` with real tokens).
- Include healthchecks, metrics, logging, and testing under resource limits.

A deployment image **need not be minimal at all costs**: balance security, operational debuggability, runtime compatibility, and performance. Aim for a controlled, reproducible artifact decoupled from developer workstations.

## 5. Lab Setup: One HTTP Application in Both Modes

To compare fairly, use **the exact same source file** across two runtime configurations. No NPM packages, databases, native extensions, or compilers are required—the goal is proving **where running code comes from**, not benchmarking Node.js.

### 5.1. Prerequisites and Directory Layout

Lab requirements:

- Authorized Docker Engine with Linux containers and Compose v2 (`docker compose`).
- Ability to pull `node:22-alpine` or an organization-approved equivalent.
- Host ports `18086` and `18087` free; if occupied, pick unused lab ports consistently.
- A **new, empty** lab directory, never a production repository or secret-bearing folder.
- `curl` or an equivalent HTTP client on the Docker host/desktop host.
- Never run against production hosts. Remote Docker daemons interpret host bind paths and `localhost` differently from local Desktop/Engine.

```text
source-vs-image-lab/
├── src/
│   └── server.js
├── Dockerfile
├── .dockerignore
├── compose.dev.yaml
└── compose.deploy.yaml
```

In a POSIX shell, if the directory does not exist yet:

```bash
mkdir -p source-vs-image-lab/src
cd source-vs-image-lab
```

Create the five files below. If an existing folder holds data, pick a new name instead of overwriting. Code snippets are **templates for the learner to create on the lab host**, not pre-executed files.

### 5.2. File `src/server.js`

```javascript
"use strict";

const http = require("node:http");

const CODE_VERSION = "code-v1";
const APP_MODE = process.env.APP_MODE || "unspecified";
const PORT = Number(process.env.PORT || "8080");

const server = http.createServer((req, res) => {
  const path = req.url || "/";
  const status = path === "/" || path === "/health" ? 200 : 404;
  const body =
    path === "/health"
      ? { status: "ok" }
      : path === "/"
        ? { codeVersion: CODE_VERSION, mode: APP_MODE }
        : { error: "not found" };

  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
  });
  res.end(JSON.stringify(body) + "\n");

  console.log(
    JSON.stringify({
      event: "request",
      path,
      status,
      codeVersion: CODE_VERSION,
      mode: APP_MODE,
    }),
  );
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(
    JSON.stringify({
      event: "listening",
      port: PORT,
      codeVersion: CODE_VERSION,
      mode: APP_MODE,
    }),
  );
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 5000).unref();
});
```

Application behavior:

- `GET /` returns JSON containing `codeVersion` and `mode`.
- `GET /health` returns `{"status":"ok"}` for healthchecks.
- Every request prints one JSON log line to stdout with zero credentials.
- `CODE_VERSION` lives **inside the source file**, deliberately used to test changing `"code-v1"` to `"code-v2"`.
- `APP_MODE` is **read from runtime environment**, distinguishing dev vs. deploy without modifying code.
- Listener `0.0.0.0:8080` sits **inside the container**; Compose maps separate host ports.
- Handlers read no bodies, write no files, call no external services, and enforce no auth. Thus the lab binds host loopback only and must never be exposed as a production API.

### 5.3. File `Dockerfile` for the Deployment Image

```dockerfile
FROM node:22-alpine

WORKDIR /app

# Copy source into the image; deployment containers do not bind-mount source.
COPY --chown=node:node src/ ./src/

ENV NODE_ENV=production
USER node

EXPOSE 8080
CMD ["node", "src/server.js"]
```

With zero NPM dependencies, the image needs only the Node runtime and source code. Real apps use lockfiles, `npm ci`, and multi-stage builds for transpilation/compilation, discussed later.

Directives:

- `FROM`: base image providing Node runtime; CI releases should pin/track base digests and patch per policy.
- `WORKDIR`: sets the container working directory.
- `COPY --chown=node:node`: embeds code **at build time** owned by user `node`; no live host mount.
- `ENV NODE_ENV=production`: non-sensitive runtime default; Compose can override non-sensitive vars.
- `USER node`: avoids running as root.
- `EXPOSE 8080`: port metadata only; does not publish a host port.
- `CMD`: runs normal production mode, **without `--watch`**.

### 5.4. File `.dockerignore`

```dockerignore
.git
.env
.env.*
node_modules
coverage
test-results
.vscode
.idea
*.pem
*.key
```

Prevents extraneous local files from entering the build context. It **does not** filter runtime bind mounts; if you bind-mount the repo root in dev, host files excluded by `.dockerignore` still appear inside the container.

Never embed secrets in Dockerfile `ARG`/`ENV`/`COPY`. Use BuildKit secrets and authorized registry auth when builds need private packages, and scan/test deployment images before publishing.

### 5.5. Two Independent Signals to Prove the Difference

The lab uses two separate signals intentionally:

| Signal | Source | Expected Behavior |
| --- | --- | --- |
| `codeVersion` | Constant `CODE_VERSION` **in source file** | Dev updates when watcher reloads; deploy stays unchanged until rebuilt |
| `mode` | Env var `APP_MODE` **in Compose env** | Dev returns `development`; deploy returns `production` |

Thus seeing `mode` differ while `codeVersion` matches proves only differing runtime env, **not differing source code**. Updating `codeVersion` on the host and querying both URLs reveals whether code comes from the bind mount or the image.

## 6. Compose for Development: Bind Source and Enable Watcher

### 6.1. File `compose.dev.yaml`

```yaml
name: source-bind-dev-lab

services:
  app:
    image: node:22-alpine
    user: node
    working_dir: /app
    command: ["node", "--watch", "src/server.js"]
    init: true

    environment:
      APP_MODE: "development"
      PORT: "8080"

    ports:
      - "127.0.0.1:18086:8080"

    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
```

Field breakdown:

1. `image: node:22-alpine` is solely the **development runtime**; **there is no `COPY src` step** in dev Compose.
2. `working_dir: /app` sets the process working directory.
3. `command: ["node", "--watch", "src/server.js"]` asks Node's watcher to restart when watched files change.
4. `user: node` avoids root privileges; source only needs reading, so `read_only: true` protects the bind mount.
5. `volumes[].source: ./src` maps host source to `/app/src` inside the container.
6. `ports` publishes to Docker host IPv4 loopback; peers on the same network use service name + **container port**.
7. `init: true` aids signal forwarding and process reaping, especially with watch child processes.
8. `APP_MODE` configures runtime env; it **does not dictate source origin**.

This configuration is strictly for development. Never deploy `node:22-alpine` + bind-mounted source to production just to skip image builds.

### 6.2. Validate and Start the Development Service

```bash
docker compose -f compose.dev.yaml config

docker compose -f compose.dev.yaml up -d

docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml logs --tail=30 app
```

Expected: Node starts with `--watch` and logs `listening`. Pulling the image the first time may take longer.

Query on the matching Docker host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
```

Expected JSON:

```json
{"codeVersion":"code-v1","mode":"development"}
```

**Important:** With a remote Docker Engine, bound source must exist on the **daemon host**. On Docker Desktop, folder sharing through the VM can alter filesystem event notifications compared to native Linux. If `node --watch` misses edits, check the mount and watcher before blaming image caching.

### 6.3. Inspect to Prove Source Is Bind-Mounted

Get the container ID:

```bash
docker compose -f compose.dev.yaml ps -q app
```

Inspect using that ID:

```bash
docker inspect --format '{{json .Mounts}}' TEN_DEV_CONTAINER_ID

docker inspect --format \
  'image={{.Image}} cmd={{json .Config.Cmd}}' \
  TEN_DEV_CONTAINER_ID
```

In `.Mounts`, expect:

- `Type: bind`.
- `Source` pointing to host `src` (platform path formatting may vary).
- `Destination: /app/src`.
- `RW: false` matching `read_only: true`.

`.Config.Cmd` should show `node --watch src/server.js`. Checking **mounts** is the strongest proof that dev runs host files rather than baked-in image code.

### 6.4. Edit Source While the Dev Service Runs

In your host IDE, open `src/server.js` and change **exact line**:

```javascript
const CODE_VERSION = "code-v1";
```

to:

```javascript
const CODE_VERSION = "code-v2";
```

Save the file. If the watcher detects the edit, Node restarts the process and logs a restart plus `listening` with `code-v2`.

```bash
docker compose -f compose.dev.yaml logs --follow --tail=15 app
```

`logs --follow` streams output; press `Ctrl+C` to exit **only the log stream**, leaving the service running. In another terminal:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
```

If the watcher reloaded:

```json
{"codeVersion":"code-v2","mode":"development"}
```

**If unchanged:** Wait briefly, inspect the file inside the container, and check watcher logs. On platforms where filesystem events do not cross cleanly, restart **only the dev container** intentionally:

```bash
docker compose -f compose.dev.yaml restart app
```

After restarting, the process rereads the **bind-mounted host file**, updating `codeVersion` without rebuilding any image. This fallback verifies the mount, **though it does not prove the watcher auto-triggers**. Framework hot reloaders can also differ from `node --watch` (full restart vs. HMR vs. class reload).

### 6.5. Why Avoid `docker compose up --build` on Every Edit?

This dev Compose file has no `build:` section; `node:22-alpine` holds only the Node runtime. "Rebuilding the app on source edits" makes no sense when code **is not copied into that image**. Building the official Node image would not change host source files.

Rebuilds are only needed when adding OS/runtime dependencies, updating the base runtime, or modifying a dev Dockerfile. For **edits to `src/server.js`**, watching or restarting the dev process suffices.

## 7. Compose for Deployment: Running an Image Containing Code

### 7.1. File `compose.deploy.yaml`

```yaml
name: source-bind-deploy-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile

    # Built locally in lab; real releases should use immutable tags/digests.
    image: local/source-bind-demo:1.0
    init: true

    environment:
      APP_MODE: "production"
      PORT: "8080"

    ports:
      - "127.0.0.1:18087:8080"

    # Code lives in the image. Never mount ./src onto /app/src.
    read_only: true
    tmpfs:
      - /tmp

    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/health').then(r => { if (!r.ok) process.exit(1); }).catch(() => process.exit(1));"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

This is a **lab simulation of deployment**, not a complete production stack. It builds locally so you can observe the contrast. In real CI/CD, production hosts **pull pre-built, tested, published images** from a registry rather than building ad hoc during deployment.

Key choices:

- `build.context: .` and `Dockerfile` build an image executing `COPY src/`.
- `image: local/source-bind-demo:1.0` names the local artifact. Overwriting `:1.0` is convenient for the lab; production requires immutable versioning/digests.
- **No `volumes` mounting `./src`.** `/app/src/server.js` comes strictly from the image.
- `read_only: true` locks the container rootfs read-only; `tmpfs: /tmp` supplies scratch space if needed.
- Dockerfile `USER node` runs non-root.
- Default `command` from Dockerfile runs `node src/server.js` **without watch mode**.
- `healthcheck` uses Node inside the image to probe **internal port** 8080 without touching host port 18087 or replacing performance tests.

### 7.2. Build, Run, and Inspect the Image

Before building, if you completed Section 6.4, host source currently holds `code-v2`. To contrast clearly, **temporarily revert `CODE_VERSION` back to `"code-v1"`** before this initial image build. We will switch to `code-v2` again in Section 8.

```bash
docker compose -f compose.deploy.yaml config

docker compose -f compose.deploy.yaml up -d --build

docker compose -f compose.deploy.yaml ps

docker compose -f compose.deploy.yaml logs --tail=30 app
```

Compose builds the image (via BuildKit) and starts the deploy container. Test on the Docker host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Expected after reverting source to `code-v1`:

```json
{"codeVersion":"code-v1","mode":"production"}
```

Compare with dev on port 18086. Distinct Compose project names and host ports let both stacks run concurrently on one Docker host if resources allow.

### 7.3. Inspect Image ID, Container ID, and Mounts

```bash
docker image inspect --format '{{.Id}}' \
  local/source-bind-demo:1.0

docker compose -f compose.deploy.yaml ps -q app
```

Using the real container ID:

```bash
docker inspect --format \
  'image={{.Image}} cmd={{json .Config.Cmd}}' \
  TEN_DEPLOY_CONTAINER_ID

docker inspect --format '{{json .Mounts}}' \
  TEN_DEPLOY_CONTAINER_ID
```

In the deploy instance:

- `.Image` matches the image ID used to create the container.
- `.Config.Cmd` shows `["node","src/server.js"]` without `--watch`.
- `.Mounts` contains **no source bind mount** for `./src` or `/app/src` (only tmpfs or configured state mounts).
- `docker image inspect` reports the ID currently pointed to by that tag **at query time**; if the tag is later overwritten, running containers continue pointing to their original image ID.

Never compare only tag strings like `:1.0`, since tags are movable pointers; record actual image digests/IDs in deployment records.

### 7.4. Never Share One Live Source Tree Across Dev and Deploy Without Tracking State

In this lab, dev reads live host files while deploy bakes a point-in-time snapshot. Editing host files does not affect an already-built deploy container, yet running `up -d --build` on deploy builds from whatever currently sits in the directory—the exact behavior this lab highlights.

In real teams, separate developer workspaces from clean CI build contexts (pinned to Git commits/tags) so deployments never accidentally package uncommitted laptop edits. Pin deployments by image digest.

## 8. The Decisive Experiment: Change Source Without Changing the Deploy Image

### 8.1. Establish a Clean Baseline

To isolate one variable, first verify host `src/server.js` contains:

```javascript
const CODE_VERSION = "code-v1";
```

Ensure both stacks are updated per Sections 6 and 7 so both return `code-v1` (run `docker compose -f compose.dev.yaml restart app` if your watcher missed the revert).

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Expected baseline:

| Endpoint | `codeVersion` | `mode` |
| --- | --- | --- |
| Dev `127.0.0.1:18086` | `code-v1` | `development` |
| Deploy `127.0.0.1:18087` | `code-v1` | `production` |

If either differs, check source files, built images, commands, mounts, and Docker context. Do not proceed until the baseline matches.

### 8.2. Edit Only Host Source

Change `src/server.js` from `code-v1` to `code-v2` **once** and save; **do not run build, and do not recreate the deploy container**.

In dev, the watcher restarts the process. If the watcher does not pick up host events, restart **only the dev container** to verify the bind mount:

```bash
docker compose -f compose.dev.yaml restart app
```

Observe both endpoints:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Expected:

| Endpoint | `codeVersion` After Host Edit | Reason |
| --- | --- | --- |
| Dev `127.0.0.1:18086` | **`code-v2`** | App reads bind-mounted host source |
| Deploy `127.0.0.1:18087` | **`code-v1`** | Container still runs code baked into the prior image |

This is direct proof of the separation. If deploy unexpectedly switched to `code-v2` without rebuilding/recreating, check whether deploy accidentally bind-mounts source or you queried the wrong URL/project/host.

### 8.3. Restarting the Deploy Container: Does Code Change?

```bash
docker compose -f compose.deploy.yaml restart app

curl --fail --silent --show-error http://127.0.0.1:18087/
```

The output remains `code-v1`, because `restart` reruns the process against the **existing image filesystem** without pulling in host source edits when no bind mount exists. Key verification: **restart is not rebuild**.

### 8.4. Rebuild the Image and Replace the Deploy Container

To deploy `code-v2`:

```bash
docker compose -f compose.deploy.yaml \
  up -d --build --force-recreate

docker compose -f compose.deploy.yaml ps

curl --fail --silent --show-error http://127.0.0.1:18087/
```

Expected:

```json
{"codeVersion":"code-v2","mode":"production"}
```

Flags in this lab:

- `--build`: rebuilds the image per Compose configuration before starting.
- `--force-recreate`: forces replacing the container to run the new image/config.
- In production, avoid gratuitous `--force-recreate` that drops live requests; use rolling/canary rollouts, health gates, and rollbacks.
- Overwriting `:1.0` in the lab is **not** recommended release versioning.

### 8.5. Evidence Matrix Across Four Actions

| Action | Dev (Bind-Mounted Source) | Deploy (Packaged Image) |
| --- | --- | --- |
| Edit host file without reloading process | File changes in container; process **may not** reflect it yet | Unchanged |
| Watcher detects edit and restarts dev process | Serves updated host code | Unchanged |
| `docker compose ... restart app` on deploy | Unrelated | Reruns code from **old** image |
| Rebuild image without replacing deploy container | Unrelated | **Running** container still uses previous image ID |
| Recreate deploy container from new image | Unrelated | Serves newly packaged code |

To verify accurately, compare **container ID and image ID before and after**. Reassigning a tag to a new image ID does not switch already-running containers onto the new image.

### 8.6. Scoped Cleanup of Both Lab Projects

```bash
docker compose -f compose.dev.yaml down

docker compose -f compose.deploy.yaml down
```

Both commands target only the two uniquely named lab projects. **Never run `down -v` or `docker system prune`.** Keep the local image if you want to re-run tests; before removing an image, verify no other containers use it.

Do not delete your real app source folder; having `src/server.js` updated to `code-v2` is part of the exercise, not generated trash.

## 9. How Bind Mounts, Hot Reload, Compose Watch, and Rebuilds Differ

Terms like "code sync," "hot reload," "restart," and "Docker rebuild" are not interchangeable—they act at **different layers**:

| Mechanism | Actual Effect | Creates New Image? |
| --- | --- | --- |
| Bind mount `./src:/app/src` | Host files appear at runtime container path | No |
| File watcher, HMR, `node --watch` | Process/module reloads when file edits are detected | No |
| Compose `develop.watch` (`sync`) | Selectively copies host edits into container filesystem | Not necessarily |
| `docker build` / BuildKit | Builds image layers from context and Dockerfile | Yes |
| `docker compose restart` | Restarts process inside **existing container** | No |
| `docker compose up --force-recreate` | Replaces container object from chosen image/config | Does not itself ensure freshly built image |

### 9.1. Hot Reload Is a Runtime/Framework Feature

A bind mount **merely surfaces files in the container's filesystem view**. The process still needs a mechanism to reload files or restart itself:

| Stack | Dev Tooling | Deployment Image Form |
| --- | --- | --- |
| Node.js | `node --watch`, Vite HMR, nodemon | Tested Node server / compiled `dist` |
| Python | Uvicorn `--reload`, Flask reloader | ASGI/WSGI server without reloader |
| Java/Spring Boot | DevTools, IDE hotswap, compiler watcher | CI-built JAR/classes |
| Go | File watcher recompiling binary | Binary compiled for target OS/arch |
| .NET | `dotnet watch` | `dotnet publish` output in runtime image |
| Frontend | Vite/Webpack dev server | Pre-built static bundle |

Never use dev servers or watch modes as default production commands: they carry unnecessary watchers, debug privileges, and resource overhead.

### 9.2. Compose Watch as an Alternative to Bind Mounts

Modern Docker Compose v2 offers `develop.watch`, shown here as an **architectural pattern**:

```yaml
services:
  app:
    build: .
    command: ["node", "--watch", "src/server.js"]
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

Where supported by Compose:

```bash
docker compose up --watch
```

**Not runnable verbatim on its own**—it requires matching Dockerfile/source, write access to `/app/src`, and complete config. `sync` writes into the container filesystem, so avoid targeting a `read_only: true` rootfs without writable space or mixing arbitrarily with a bind mount on the same path.

Compose Watch supports `sync`, `rebuild`, and `sync+restart` depending on version; check `docker compose version` and `docker compose watch --help`. Both bind mounts and Compose Watch are **development tools**, never substitutes for building release images.

### 9.3. When a Watcher Misses File Edits

1. Inspect `docker inspect .Mounts`: is the right host path mounted?
2. Inspect the non-sensitive `/app/src/server.js` inside the container: did it update to `code-v2`?
3. Check `docker compose -f compose.dev.yaml logs app`: did the watcher log a restart?
4. Verify you hit the right host port with client/browser caching disabled.
5. Restart **only the dev process/container** to verify whether the updated mounted file loads.
6. If mounted files change yet watchers stay silent, check polling options or Compose Watch, weighing CPU and VM file-sharing overhead.

Never escalate Docker privileges or disable security policies just to fix a file watcher.

### 9.4. When Source Must Compile, Binding Source Files Alone Is Insufficient

For TypeScript, Java, .NET, or Go, source files differ from the **compiled artifact** executed by the runtime. If Node runs `dist/server.js` while you bind-mount only `src/server.ts`, `dist` never updates on its own. You need a compiler watcher regenerating outputs in dev, and deployment images must receive **compiled, tested artifacts** rather than expecting production containers to compile source on boot.

## 10. Dependencies and the Build-Time vs. Runtime Boundary

### 10.1. Changing Lockfiles Requires Reinstalling Dependencies, Not Just Hot Reload

Real Node.js apps use `package.json` and `package-lock.json`. Illustrative **multi-stage Dockerfile for an app with an npm build script** (distinct from our dependency-free lab):

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

Editing `src` requires recompiling output; changing lockfiles requires reinstalling dependencies. Bind-mounting the whole repo root onto `/app` **shadows `/app/node_modules`** built into the image, breaking imports or loading incompatible host native modules. Mount only `src` or isolate `node_modules` in a container-installed volume rather than relying on host native modules.

### 10.2. Separating Dev and Runtime Targets

One multi-stage Dockerfile can define explicit targets:

- `development`: toolchain, compiler, debugger, and dev dependencies for watch mode.
- `build`: compiles and tests outputs.
- `runtime`: contains only runtime and required artifacts as a non-root user.

Dev Compose uses `build.target: development` plus bind-mounted source; CI builds `target: runtime` for release images. The goal is not forcing two Dockerfiles on every team, but **keeping dev tooling out of production images**.

### 10.3. Be Careful When Merging Compose Overrides

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

Compose merges mappings and sequences according to specific rules. Never assume a second file **automatically strips** bind mounts or ports from the base file. Danger case: base Compose declares `volumes: ["./src:/app/src"]`, while a deploy override swaps only `image: release`—leaving the source bind mount active!

**Always verify** `docker compose config` after merging, followed by `docker inspect .Mounts` on running containers. This lab uses two separate files specifically to avoid accidental merge surprises.

### 10.4. BuildKit Cache and Image Digests Have Distinct Roles

BuildKit reuses cached `RUN npm ci` layers when lockfiles stay unchanged, speeding up release builds. Yet build caches are not runtime caches, do not inject host source into deployment images, and do not guarantee an artifact contains the intended code.

If deployed code looks unexpectedly stale, inspect `COPY` paths, `.dockerignore`, build context, target stage, tag/digest, build cache, and container image ID. `--no-cache` is a diagnostic tool when warranted, **not a permanent bandage** for broken Dockerfiles.

### 10.5. Release Artifacts Must Link to Exact Revisions

A release record should capture at least:

| Area | Evidence |
| --- | --- |
| Source | Git commit/tag, build context, clean working tree status |
| Dependencies | Lockfile version/hash, package manager version |
| Dockerfile | Build target, base image digest, non-sensitive build args |
| Artifact | Image ID/manifest digest, registry path, target platform |
| Testing | Unit, integration, and container smoke tests |
| Governance | Scans, SBOM, provenance, or signatures as required |
| Deployment | Exact deployed image digest, config revision, rollout and rollback records |

Overwriting `:1.0` in a lab aids quick comparisons; production releases should publish **new immutable versions/digests** so audit trails stay intact.

## 11. Source Code, Configuration, Secrets, and State Have Four Lifecycles

| Category | Suitable in Dev | Suitable in Deployment |
| --- | --- | --- |
| Source code | Bind / sync / watch | `COPY` / build artifact into image |
| Compiled outputs | Rebuilt by dev watcher | Built in CI and `COPY`'d from build stage |
| Runtime libraries | Installed in dev container/volume per lockfile | Packaged in image |
| Non-secret config | `environment`, `env_file` | Reviewed runtime configuration |
| Credentials | Minimal dev-only secrets | Secret manager / Compose secrets with rotation |
| Persistent user data | Named volumes | Volumes / managed storage + backups |
| Scratch / cache | Writable layer / bounded tmpfs | Tmpfs / cache separated from source |
| Logs | Console, Compose logs | Collector + retention / masking |

### 11.1. Deployments Still Mount Volumes for Data

```yaml
services:
  app:
    image: registry.example.com/team/app:RELEASE_TAG
    volumes:
      - app-data:/var/lib/app
    environment:
      APP_MODE: "production"

volumes:
  app-data:
```

This image reference is a placeholder, not runnable verbatim. **Never bind `./src`**, yet still attach named volumes for **state**. Writing databases or uploads into the writable layer loses data on container recreation. Never confuse persistent state with versioned application code.

### 11.2. Changing `ENV` Is Not Changing Source Code

Changing `APP_MODE` in Compose updates **runtime configuration**. Environment variables are captured at container creation; updating Compose normally requires recreating the container rather than `restart`. Editing `COPY`, Dockerfiles, or build-time source requires rebuilding the image to package a new artifact.

Never bake secrets into images via `ARG`/`ENV`/`COPY`. Use approved runtime secret stores/managers with tight permissions and rotation, and never publish raw `docker inspect .Config.Env` outputs containing credentials.

### 11.3. Read-Only Root Filesystem Still Allows Dedicated Scratch/Data Mounts

In the deploy Compose lab, `read_only: true` locks the root filesystem while `tmpfs: /tmp` supplies ephemeral scratch space. If an app attempts to write caches, logs, or uploads into `/app/src`, it fails with `EROFS`. Instead:

- Log to stdout/stderr.
- Use tmpfs for temporary files.
- Mount state volumes at dedicated business directories with proper ownership.
- Run non-root with least-privilege filesystem permissions.
- Never allow apps to patch their own source code at runtime.

A read-only **bind mount** in dev differs from a read-only **container rootfs** in deployment; configure the matching field for each.

## 12. Security and Reproducibility from Dev to Deployment

### 12.1. Writable Source Bind Mounts Expand Host Exposure

A writable bind mount lets container processes **modify host files directly**. If compromised, the container can tamper with host source or config. Read-only binds block writes back to the host, yet **still expose whatever sensitive files reside in the mounted path**.

Safeguards:

1. Mount only the narrowest required folder or file; never mount your entire home directory.
2. Mark source mounts `read_only: true` when the container does not need to write.
3. Never mount `~/.ssh`, `~/.aws`, private keys, or `/var/run/docker.sock` into ordinary app containers.
4. Run non-root and align UID/GID, SELinux, and host file permissions.
5. Remember `.dockerignore` guards **build context**, not runtime bind mounts.
6. Never use `--privileged` or `chmod -R 777` to solve watcher or permission issues.

### 12.2. Source Bind Mounts in Production Undermine Tested Artifacts

Example of a **risky configuration**:

```yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    volumes:
      - "/srv/source/api:/app:rw"
```

Because `/srv/source/api` shadows the image's code, the container runs **unverified host files** instead of the CI-scanned and tested artifact. Out-of-band host edits cause silent drift, hosts missing that folder fail to boot, and writable mounts let compromised containers alter host code.

Switching `:rw` to `:ro` blocks container writes without making host folders immutable image artifacts. Eliminate source bind mounts in production and mount only governed config, secrets, and state.

### 12.3. Hardening Deployment Images as Required

- Build images from verified commits; tag and digest-pin per policy.
- Use multi-stage builds with production dependencies only, dropping dev/debug tooling.
- Run non-root in the foreground with `SIGTERM`/graceful shutdown support.
- Close debugger/admin ports; expose only required host/network endpoints.
- Keep secrets out of images with least-privilege runtime mounts.
- Enable read-only rootfs where compatible, isolating tmpfs and volume write paths.
- Configure healthchecks, SLO observability, CPU/memory limits, and alerts.
- Enforce supply-chain controls: base patching, SBOMs, scanning, provenance, and signing where required.
- Enforce registry push/pull/retention policies and roll back by real image digest.

Having zero source bind mounts **does not alone guarantee** security or absolute determinism: host kernels, platforms, env config, external services, and persistent data still affect runtime behavior.

## 13. Diagnosing Mismatches Between Dev Bind Source and Deployment Images

An app that "works on my laptop but breaks in deploy" rarely points to a Docker Engine bug. Usually **code, dependencies, commands, networks, or state** differ between modes. Troubleshoot in order: **right project/container → image vs. mount source → process/command → dependencies/config → network/storage → app logic**.

### 13.1. Symptom and Resolution Table

| Symptom | Likely Cause | Inspection and Fix |
| --- | --- | --- |
| Edited `src/server.js`, dev response unchanged | Watcher missed event, mount missing, or app caches old module | `docker inspect .Mounts`; check file in container; watcher logs; restart dev |
| Edited source, dev updates while deploy stays old | **Working as designed**: host edits do not mutate images | Build new image and roll out/recreate from new artifact |
| Rebuilt image, deploy response still old | Container still runs old image ID, wrong project/tag/target | Compare `docker image inspect .Id` with `docker inspect .Image`; check rollout |
| `docker compose restart` on deploy ignores new code | Restart does not rebuild images | Build new artifact and replace container |
| `docker compose up --force-recreate` still runs old code | Recreated from old image without rebuilding or pulling | Check `image:`/`build:`, rebuild or pull target artifact |
| Image `COPY`'d file missing in dev container | Bind mount at same path **shadows image file** | `docker inspect .Mounts`, compare `Source`/`Destination` |
| Mounted repo root, `Cannot find module` error | `/app/node_modules` inside image shadowed | Mount only `src`; install dependencies inside container/isolated volume |
| Works on macOS/Windows dev, fails on Linux deploy | Host `node_modules` or native binaries built for wrong OS/arch | Build dependencies/binaries for target Linux platform in CI |
| `ENOENT` / file-not-found in dev | Source path typo, missing host file, or wrong target | Check `docker compose config`, host path, `.Mounts`, working dir |
| Bind-mounted file turns into a directory | Short mount syntax auto-created directory for missing path | Verify host file exists; use long syntax with `create_host_path: false` |
| `Permission denied` writing files in dev | UID/GID/SELinux mismatch, `read_only` mount, or host FS perms | Inspect owner/policy; grant only minimum needed permissions |
| `EROFS: read-only file system` in deploy | App tries to write into read-only image rootfs | Separate scratch tmpfs and persistent volumes; log to stdout |
| Dev watcher spikes CPU | Aggressive polling or watching massive directories | Narrow watch paths, ignore build artifacts, reduce polling |
| Dev sees stale file on Docker Desktop | Host–VM file-sharing delay or missed inode events | Verify file inside container, use polling/Compose Watch, or restart dev |
| `compose config` looks clean, yet container has unexpected source bind | Merged override kept `volumes` from base file | Inspect merged `docker compose -f ... config` + `docker inspect .Mounts` |
| Remote Docker CLI cannot find local bind path | Bind paths resolve on **daemon host**, not laptop | Check Docker context and daemon path; adopt remote-friendly dev flow |
| Dev HTTP opens, deploy port unreachable | Wrong host port, container bound `127.0.0.1`, health/startup fail | Inspect `docker compose ps`/`port`/logs and listen address |
| Changed `APP_MODE`, response unchanged | Container not recreated for new env or app ignores variable | Check `docker compose config`, recreate container, inspect non-secret value |
| Source updated, browser still shows old output | Browser/CDN/service-worker cache or wrong port | Test directly with `curl`, check cache headers, verify project/host |
| `docker push` dev image lacks new source on server | Bind-mounted source was never baked into pushed image | Build release image with `COPY`, push/pull by digest |
| Same digest behaves differently across environments | Different config, secrets, volumes, kernels, arch, or external deps | Compare runtime configuration and external dependencies |
| Uploaded files disappear after deploy recreate | Written to container writable layer instead of persistent storage | Verify mount target, volume, and backup policy |
| `restart` cannot revert broken code | New image replaced old image; restart reuses current container | Redeploy prior image digest and verify schema compatibility |
| `COPY src` omits files from image | Wrong build context, `.dockerignore` rule, stage, or path | Inspect context, Dockerfile, and build logs; rebuild cleanly |
| Watcher restart drops in-flight dev requests | Dev watch kills/restarts without graceful drain | Normal for dev; avoid watchers in production and implement draining |

### 13.2. Runbook to Verify Which Code Is Actually Running

**Step 1 — Verify context and services.**

```bash
docker context ls
docker compose -f compose.dev.yaml ps
docker compose -f compose.deploy.yaml ps
```

**Step 2 — Capture container IDs and image ID.**

```bash
docker compose -f compose.dev.yaml ps -q app
docker compose -f compose.deploy.yaml ps -q app

docker image inspect --format '{{.Id}}' \
  local/source-bind-demo:1.0
```

**Step 3 — Inspect runtime code origin.** Using the real ID:

```bash
docker inspect --format \
  'image={{.Image}} command={{json .Config.Cmd}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  '{{json .Mounts}}' TEN_CONTAINER_ID
```

- Dev should show `Type=bind`, `Destination=/app/src`, and `node --watch`.
- Deploy should show **no source bind mount** and `node src/server.js`.
- Finding an unexpected source bind mount on deploy is a **deployment architecture defect** to fix immediately.

**Step 4 — Compare HTTP output and logs.**

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/

docker compose -f compose.dev.yaml logs --tail=50 app
docker compose -f compose.deploy.yaml logs --tail=50 app
```

**Step 5 — Act only after isolating the root cause.** Fix broken watchers, rebuild/release missing image code, recreate containers for updated env vars, or repair volume permissions. Never run `docker system prune` or `down -v` blindly to "reset everything."

### 13.3. Distinguishing "Recreated Container" from "Changed Image"

Two independent axes exist:

| Selected Image | Running Container | Interpretation |
| --- | --- | --- |
| Old image ID | Old container ID | Still running old release |
| Old image ID | New container ID | Recreated, **code unchanged** |
| New image ID | Old container ID | New image/tag built, **not yet rolled out** |
| New image ID | New container ID | New code likely running; confirm via smoke tests |

When a mutable tag is reassigned to a new image ID, older containers still point to the image ID they were created from. Thus **identical tag strings do not prove two containers run the same bytes** over time. Record exact digests and container IDs.

## 14. Scenario Exercises and Review Questions

### 14.1. Scenario A — Dev Edit Updates HTTP Response Immediately

Dev Compose mounts `./src:/app/src:ro` and runs `node --watch src/server.js`. Editing an HTTP handler causes the next request to return updated output.

**Task:** Separate what the bind mount does from what the Node watcher does. If the watcher is disabled, are file changes still visible inside the container? Does the running app automatically execute the new code?

### 14.2. Scenario B — Deploy Keeps Running Old Code After Host Source Edits

Deployment runs image `app:1.0` built from `v1` **without source mounts**. An operator edits host source from `v1` to `v2` and runs `docker compose restart app`.

**Task:** Explain why responses still return `v1`. Propose a proper workflow covering image rebuilds, digest tracking, rollout/recreation, and SLO smoke tests.

### 14.3. Scenario C — Source Bind Shadows Dependencies

A Node image installed `npm ci` into `/app/node_modules`. Dev Compose mounts `.:/app`, triggering `Cannot find module`.

**Task:** Explain why dependencies vanished; compare mounting only `./src` against isolating `node_modules` in a separate volume. How should dependency updates work when lockfiles change?

### 14.4. Scenario D — Same Image Checksum Behaves Differently

Staging and production run the exact same image digest, yet production uses different `APP_MODE`, DB URLs, secrets, an older volume schema, and a different host kernel.

**Task:** Why doesn't an identical digest **guarantee identical responses across environments**? Distinguish artifact reproducibility from runtime config, data migrations, and dependency readiness.

### 14.5. Scenario E — Base Bind Mount Leaks into Production Override

Base Compose sets `volumes: ["./src:/app/src"]`. Production overrides `image` and `ports` without clearing `volumes`, so `docker compose config` still retains the bind mount.

**Task:** Identify the risks of host code shadowing release images. Propose splitting dev/deploy Compose files or stripping source mounts from base so production never binds source, verified via `docker inspect .Mounts`.

### 14.6. Scenario F — Application Compiles Source into `dist`

A TypeScript app receives edits in `/app/src`, yet Node executes `/app/dist/server.js`; the watcher watches `src` without compiling.

**Task:** What compiler watch step is missing in dev? Why didn't saving `.ts` change runtime output? In deployment, which artifact should be copied into the runtime image?

### 14.7. Scenario G — Production Container Fails with Read-Only Filesystem

An API tries to save uploaded files to `/app/uploads` inside a `read_only: true` rootfs and hits `EROFS`.

**Task:** Explain why uploads are state rather than source. Choose appropriate volume/object storage and UID/GID permissions. Should you remove `read_only: true` just to pass uploads without revisiting data architecture?

### 14.8. Scenario H — Remote Docker Engine and Dev Bind Paths

A laptop CLI talks to a remote Docker daemon on a server. `./src` exists on the laptop, while the path does not exist on the daemon host.

**Task:** Contrast how Docker CLI sends build contexts versus how runtime bind mounts resolve on the daemon host. Should you open wide remote mounts just to expose laptop folders? Suggest clean remote-dev or CI workflows.

### 14.9. Scenario I — Tag-Based Rollback Fails to Revert Code

A release pipeline overwrites `app:latest` on every build. After an incident, an operator redeploys `app:latest` expecting to roll back.

**Task:** Why are mutable tags unreliable version pins? How do immutable tags or image digests ensure accurate artifact rollback, and what DB/schema compatibility checks are still required?

### 14.10. Self-Check Questions

1. How do bind-mounting source and Dockerfile `COPY` differ in **timing** and **location**?
2. Does editing a host file automatically mutate a built image?
3. Why does `docker push` on a dev image **omit** bind-mounted host files?
4. Are file watching and hot reload automatic features of Docker bind mounts?
5. How can `node --watch` and frontend HMR apply changes differently?
6. Does `docker compose restart` on a deploy container rebuild its image?
7. What does `docker compose up -d --build --force-recreate` change in the lab?
8. When can a newly recreated container still run old code?
9. Why compare **image IDs/digests** rather than image tags alone?
10. How does `docker inspect .Mounts` prove where runtime code comes from?
11. How does binding `.:/app` break `node_modules`?
12. When a lockfile changes, is source hot-reload enough or must dependencies be reinstalled?
13. Does excluding a file in `.dockerignore` keep it out of a runtime bind mount?
14. Why does `read_only: true` on a mount differ from `read_only: true` on the root filesystem?
15. What should you do if a deployed app tries to write into `/app/src`?
16. Why don't named volumes for databases contradict immutable deployment images?
17. Is `APP_MODE` build-time or runtime data in the lab?
18. Why shouldn't production deployments run dev watchers or debug modes by default?
19. How does Compose Watch `sync` differ from bind mounts and `rebuild`?
20. Under Docker Desktop bind mounts, why can file watchers miss file events?
21. In a remote Docker context, whose filesystem supplies bind-mounted source?
22. During image builds, how can `.dockerignore` or a wrong context omit source files?
23. Why keep secrets and private keys out of release images?
24. What risk does a writable source bind mount introduce to the host workspace?
25. Why does a deployment image still need healthchecks, metrics, secrets, and dedicated volumes?
26. How do multi-stage builds shrink runtime attack surface?
27. Why might rolling back code still require checking database schema/migration compatibility?
28. When identical digests behave differently across environments, which variables should you inspect?

## 15. Checklist: Development Source Mount vs. Deployment Image

### 15.1. Development Mode

- [ ] Confirmed active Docker context, Compose project, and source directory.
- [ ] `docker compose config` shows expected `volumes` source→target mappings.
- [ ] Host source exists and is accessible to the Docker daemon.
- [ ] `docker inspect .Mounts` confirms `Type=bind` at the intended code path.
- [ ] Source mount is `read_only` whenever container writes are unneeded.
- [ ] User/UID/GID/SELinux allow reading code without `--privileged`.
- [ ] Watchers/dev servers are enabled intentionally and restricted to dev environments.
- [ ] Edits appear inside the container and trigger watcher/reloader refreshes.
- [ ] Not mounting the full repo root over image dependencies, binaries, or configs.
- [ ] Dependency installs and compiled outputs stay isolated from incompatible host binaries.
- [ ] Dev/debug ports bind loopback only, with access policies for remote use.
- [ ] Never mounting the Docker socket, SSH keys, or unneeded credentials.

### 15.2. Deployment Image

- [ ] Dockerfile `COPY`s source or built artifacts from a verified revision / CI build.
- [ ] `.dockerignore` excludes clutter and secrets from the build context.
- [ ] Dependencies installed from lockfiles matching target OS and architecture.
- [ ] Build/push records image ID/digest plus provenance, SBOM, and scan results per policy.
- [ ] Deployment references an approved artifact, independent of laptop/server source trees.
- [ ] `docker compose config` contains zero source bind mounts on deploy services.
- [ ] Actual `docker inspect .Mounts` confirms zero source bind mounts.
- [ ] `.Config.Cmd` runs the production command without `--watch` or debuggers.
- [ ] Non-root runtime user with explicit write paths and volumes designed.
- [ ] Configs and secrets supplied via runtime mechanisms, never baked into images.
- [ ] Ports, networks, healthchecks, resource limits, logs, and startup verified.
- [ ] Source updates build fresh artifacts and roll out/recreate containers cleanly.
- [ ] Smoke/integration tests, monitoring/alerts, and digest-based rollback in place.
- [ ] Named volumes and database state preserved with backup and migration policies.

### 15.3. Final Decision Table

| What Changed? | In Development | In Deployment |
| --- | --- | --- |
| Plain source read directly by runtime | Bind/sync + reload/restart process as needed | Build new image and roll out |
| Source needing compilation/transpilation | Compile/watch artifacts | CI builds artifact into new image |
| Lockfile / dependencies | Install/build dev dependencies cleanly | Build new image with updated dependencies |
| Dockerfile / base image | Rebuild dev image/target if used | Build, test, and publish new image |
| Runtime environment variables | Apply/recreate per config | Apply/recreate under release/config governance |
| Bind-mounted config file | Reload/restart app per mechanism | Controlled config update without changing code artifact |
| Data in named volume | Per data workflow | Back up/migrate/retain; never bake into image |
| Host published port | Recreate container for updated bindings | Deploy updated endpoint per policy |
| Watcher missing file events | Check bind, polling/Compose Watch, restart dev | Never enable watchers as a deployment fix |

**Key takeaway:** Development optimizes for tight feedback: **host source → bind/sync → watcher/reload → dev app**. Deployment optimizes for governed artifacts: **source commit → build/test → image digest → fresh container rollout**. Bind mounts create no image layers; image `COPY` does not track host edits post-build; `restart` never replaces `rebuild`. Verify **where running code really comes from** via `docker inspect .Mounts`, image IDs/digests, and HTTP smoke tests while keeping state and secrets separate from code for safe, reproducible deployments.
