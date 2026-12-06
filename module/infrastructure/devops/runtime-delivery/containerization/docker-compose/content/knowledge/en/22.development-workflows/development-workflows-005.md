# Excluding Dependency Directories, Generated Files, and Sensitive Data from Watching

In the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**, an effective development loop typically looks like: edit code on the host, Docker Compose detects the change, syncs source into the container or rebuilds/restarts the right service, and the developer verifies the result. **Compose Develop Watch** supports this workflow via `develop.watch` declarations and `docker compose watch` or `docker compose up --watch` on supported CLI versions.

However, **not every file in a project should be watched or synced**. Dependency folders like `node_modules` can contain tens of thousands of files and OS-specific binaries; `dist`, `coverage`, `tmp`, and logs are generated artifacts; `.env`, private keys, and `secrets` directories can contain sensitive information. Treating all of them like source code can cause watcher sync loops, spike CPU/IO load, push incompatible files into containers, and inadvertently place secrets onto filesystems where they do not belong.

This lesson focuses on using **`develop.watch.ignore`** to exclude those paths accurately, while understanding why **`.gitignore`, `.dockerignore`, and Compose Watch's ignore list are three distinct layers**. You will build a hands-on Node.js + Redis stack with networks, volumes, environment variables, and healthchecks, observe edits to watched vs. ignored files, and build a safety checklist for local machines and CI.

## 1. What Does "Tracking / Watching" Mean Here?

In a development repository, "tracking/watching" has at least three easily confused meanings:

1. **Compose Watch:** monitors host file changes to perform actions like syncing files, restarting, or rebuilding containers.
2. **Git tracking:** decides which files enter version history via `git add`/`commit`.
3. **Docker build context:** decides which files are sent to the builder and available to instructions like `COPY` in a Dockerfile.

Because these three mechanisms serve different pipeline stages, **no single ignore file protects every stage**.

| Mechanism | Configuration Location | What Does It Block? | What Does It Not Automatically Block? |
|---|---|---|---|
| **Compose Watch** | `develop.watch[].ignore` under a service | Files/paths excluded from watch actions **for that rule**. | Git commits, Docker build context, separately declared bind mounts, files read explicitly by the app. |
| **Git** | `.gitignore` and Git index | **Untracked** files skipped when Git considers new files. | Files already tracked by Git; watch sync and build context. |
| **Docker build** | `.dockerignore` in the build context (or equivalent ignore mechanism) | Files excluded from data sent to the builder per build rules. | Files already tracked by Git, Compose Watch, and runtime bind mounts. |
| **Filesystem permissions / secrets** | Permissions, secret stores, Compose `secrets:` | Restricts or coordinates access to sensitive data. | Does not replace verifying whether files leaked into images, logs, or Git through other paths. |

**Example:** Adding `api/node_modules/` to `.gitignore` prevents Git from suggesting commits for that directory if untracked. Yet a Compose Watch rule with `path: ./api` can still watch it **unless configured with proper exclusions**. And Docker builds can still ship that folder into the build context unless `.dockerignore` excludes it.

### Why Must a Directory Be Excluded at Multiple Layers?

```mermaid
flowchart TB
    HOST["api/ on development machine"]
    HOST --> G["Git: .gitignore"]
    HOST --> B["Docker build: .dockerignore"]
    HOST --> W["Compose Develop Watch: ignore"]
    G --> HIST["Source code / commit history"]
    B --> IMG["Build context → image"]
    W --> ACT["sync / restart / rebuild events"]
    X["node_modules, dist, logs, .env, secrets"] -.->|"Needs explicit policy at each layer"| G
    X -.->|"Needs explicit policy at each layer"| B
    X -.->|"Needs explicit policy at each layer"| W
```

This diagram illustrates control layers only. **Ignore rules are not an absolute security boundary**: an application can still read secrets from a file you intentionally mounted; a script can copy secrets into a watched directory; and previously committed files can persist in Git history. You must inspect access permissions, secret storage locations, and pipeline behavior as well.

## 2. Structure of a Compose Watch Rule

Example focused on Node.js source code:

```yaml
services:
  api:
    build:
      context: ./api
    develop:
      watch:
        - action: sync
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - coverage/
            - .env
            - .env.*
            - secrets/
            - "*.log"
```

Breakdown of each part:

- `develop.watch` is the list of **watch rules** for the `api` service.
- `action: sync` requests syncing matching changes from the host path to the target inside the container.
- `path: ./api` is the **watched host source path**; not a path inside the container.
- `target: /app` is the **destination path in the container filesystem** for the sync action.
- `ignore` lists files/directories that **should not be synced by this rule**.
- A separate `action: rebuild` rule watches changes to the Dockerfile or dependency manifest to rebuild the image/container instead of merely copying files.

### `ignore` Is Evaluated Relative to Each Rule's `path`

This is the most crucial detail. Given:

```yaml
path: ./api
ignore:
  - node_modules/
  - dist/
  - .env
```

`node_modules/` means the directory **beneath `./api`**, i.e., `./api/node_modules`, not `./node_modules` at the repository root. If you change the rule to `path: ./api/src`, the ignore patterns are evaluated **relative to `./api/src`**. An `api/node_modules` folder sitting outside `api/src` isn't within watch scope to begin with.

Ignore patterns use semantics similar to `.dockerignore` syntax; trailing `/` clarifies directory exclusions. For deeply nested files, globs like `**/*.log` or `**/*.pem` can work, though you should test how your CLI version interprets patterns, especially wildcards. Never rely on a vague pattern to guard all secrets.

**An `ignore` list applies only to that rule.** If the service has another rule watching `./api` or a parent directory, check the second rule's ignore list separately. Do not assume excluding something in one rule automatically excludes it from other `rebuild`/`sync` actions.

## 3. File Types to Exclude vs. Files to Keep

### 3.1. Locally Installed Dependency Directories

Common examples:

- Node.js: `node_modules/`.
- Python: `.venv/`, `venv/`, `__pycache__/`.
- Java/Gradle: `.gradle/`, `build/` (distinguish caches from build artifacts).
- Java/Maven: `target/` containing build outputs.
- Frontend: bundler and package manager caches like `.next/cache/` or `.cache/`.

Reasons to exclude:

1. **Massive file counts:** a single `npm install` can generate thousands of filesystem events.
2. **Cross-platform differences:** dependencies with native binaries built on macOS/Windows may be incompatible with Linux inside the container.
3. **Sync loops:** containers or build tools write outputs, the watcher sees changes, and sync/restart loops continuously.
4. **Not source to commit:** dependencies should be recreated cleanly from manifests and lockfiles in managed workflows.

**Do not accidentally exclude manifests and lockfiles.** For Node.js, `package.json` and `package-lock.json` usually should be tracked in Git and included in the build context for reproducible dependency installs. They may need a dedicated **rebuild rule** when edited, rather than being stripped from the build process altogether.

### 3.2. Build/Test/Runtime Generated Files

Examples: `dist/`, `coverage/`, `tmp/`, `logs/`, `*.log`, `*.tsbuildinfo`, `.cache/`, test reports, or editor temp files.

Many artifacts are regenerated constantly and are unrelated to source edits that need syncing. If the watcher tracks them, every test run or build can trigger unnecessary rebuilds or refreshes.

**Consider the artifact's actual role:** if the app **runs directly out of `dist`**, ignoring `dist` without a corresponding build rule will leave the container running stale code. In that case, design a `source change → rebuild application` flow or explicit build pipeline rather than ignoring `dist/` and hoping the app updates itself.

### 3.3. Sensitive Data

Common examples:

- `.env`, `.env.local`, `.env.production` containing passwords/tokens.
- `secrets/` or files like `credentials.json`, `*.pem`, `*.key`.
- Private keys, unshared certificates, kubeconfigs, cloud credentials.
- Config files holding connection strings with passwords, session dumps, or real data exports.

Exclude them **from Watch, build context, AND Git**, while protecting them via permissions, secret stores/`secrets:`, and log hygiene. Specifically, an ignore pattern neither encrypts secrets nor removes copies already pushed into images, containers, or Git history.

### 3.4. Decision Table

| Example Path | Compose Watch | Git | Docker Build Context |
|---|---|---|---|
| `api/server.js` | **Watch** to sync/restart on source edits. | Track. | Include in image. |
| `api/package.json` | **Rebuild** when manifest changes; don't just sync. | Track. | Include in image. |
| `api/package-lock.json` (if present) | Usually rebuild when lockfile changes. | Track. | Include in image for exact versions. |
| `api/node_modules/` | Ignore. | Ignore if untracked. | Ignore; install in image when needed. |
| `api/dist/` in source-run workflows | Ignore if not a runtime input. | Usually ignore. | Usually ignore; adjust if image requires dist. |
| `api/coverage/`, `api/logs/` | Ignore. | Ignore. | Ignore. |
| `api/.env`, `api/secrets/` | Ignore. | Ignore; keep secrets out of Git. | Ignore; never COPY secrets into image. |
| `api/.env.example` without secrets | Usually no sync needed. | **Track** as config template. | Depends on image; usually no COPY needed. |
| `api/Dockerfile` | Trigger **rebuild**, do not sync into `/app`. | Track. | Used as build instructions. |

## 4. Working Lab: Compose Watch for Node.js + Redis

Let us build a small project containing:

- **`api`**: Node.js HTTP server with source in `api/server.js` on the host. Compose Watch syncs code, restarts the API on source edits, and rebuilds when the Dockerfile or package manifest changes.
- **`cache`**: Redis with a `PING` healthcheck and named volume `redis_data`. Its data sits outside the watched source tree.
- **`inspector`**: optional container to test Redis connectivity by service name when the `debug` profile is enabled.
- **`app_net`**: shared network; the host only publishes the API HTTP port on loopback.

The lab uses Node core modules with **no external packages installed** to highlight the boundary between watched source code and hypothetical dependency directories in real projects. Later sections cover workflows using `npm ci` or real build pipelines.

### 4.1. Create the Directory Structure

```text
compose-watch-lab/
├── compose.yaml
├── .gitignore
└── api/
    ├── Dockerfile
    ├── .dockerignore
    ├── package.json
    └── server.js
```

Directories like `api/node_modules`, `api/dist`, `api/coverage`, or `api/.env` **do not need to exist** to run the lab. You can create harmless dummy files/directories when verifying ignore rules, but **never create real secrets** just for practice.

`api/package.json`:

```json
{
  "name": "compose-watch-lab",
  "version": "1.0.0",
  "private": true,
  "type": "commonjs",
  "scripts": {
    "start": "node server.js"
  }
}
```

`api/server.js`:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || "3000");
const message = "Version A";

const server = http.createServer((request, response) => {
  if (request.url === "/health") {
    response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("ok\n");
    return;
  }

  response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  response.end(
    "mode=" + (process.env.APP_MODE || "dev") +
    "; message=" + message + "\n"
  );
});

server.listen(port, "0.0.0.0", () => {
  console.log("[startup] HTTP listening on " + port);
});

process.on("SIGTERM", () => {
  console.log("[shutdown] received SIGTERM");
  server.close(() => process.exit(0));
});
```

You will change `"Version A"` to `"Version B"` in the hands-on step without manually editing the built image. The `/health` endpoint lets the Compose healthcheck confirm Node is serving HTTP.

`api/Dockerfile`:

```dockerfile
FROM node:22-alpine

WORKDIR /app
RUN chown node:node /app

COPY --chown=node:node package.json server.js ./

USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

Here, target `/app` is granted write permission for user `node` so Compose Watch `sync` can create/update files beneath it. Watch needs suitable access permissions and filesystem utilities in the image; switching to an ultra-minimal image or a user lacking write permissions can break syncing even when YAML is valid.

No `npm install` is needed since the sample server uses only Node built-in modules. In real projects, dependency installation should rely on manifests/lockfiles and be managed explicitly during builds.

### 4.2. `.dockerignore` File: Exclude from Build Context

`api/.dockerignore`:

```dockerignore
node_modules
dist
coverage
tmp
logs
.cache
.env
.env.*
secrets
**/*.log
**/*.pem
**/*.key
.git
```

The service's build context is `./api`, so patterns in `api/.dockerignore` apply to **that context's contents**. This file keeps host dependencies, generated files, and secrets from being sent unnecessarily to the builder.

**Note:** `.dockerignore` **does not control whether Git tracks a file**. Nor is it a reason to skip `develop.watch.ignore`: Compose Watch handles dev events/syncing, while Docker builds govern data sent to the builder.

### 4.3. `compose.yaml` with Watch Rules

Place the following at the root of `compose-watch-lab`:

```yaml
name: compose-watch-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${API_PORT:-8099}:3000"
    environment:
      PORT: "3000"
      APP_MODE: development
      REDIS_HOST: cache
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 10
    develop:
      watch:
        - action: sync+restart
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - coverage/
            - tmp/
            - logs/
            - .cache/
            - .git/
            - .env
            - .env.*
            - secrets/
            - "**/*.log"
            - "**/*.pem"
            - "**/*.key"
            - Dockerfile
            - .dockerignore
            - package.json
        - action: rebuild
          path: ./api/Dockerfile
        - action: rebuild
          path: ./api/package.json
        - action: rebuild
          path: ./api/.dockerignore
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

Key highlights:

| Configuration | Purpose |
|---|---|
| `develop.watch[0].action: sync+restart` | For unignored source files, sync to `/app` and restart the API container so Node reads the new code. |
| `path: ./api`, `target: /app` | Selects host file tree and container runtime location. |
| `ignore: node_modules/, dist/, ...` | Avoids syncing dependencies, generated outputs, logs, secrets, and build-only files. |
| `action: rebuild` for Dockerfile/package.json/.dockerignore | Changing files that determine image contents rebuilds instead of merely copying to `/app`. |
| `REDIS_HOST: cache` | Example internal service DNS config; the sample Node server **does not connect to Redis yet**. |
| `redis_data:/data` | Redis data is stored in a named volume **outside watch path `./api`**. |
| `healthcheck` | Verifies API HTTP and Redis PING while the stack operates. |
| `inspector.profiles: ["debug"]` | Does not start by default; can be enabled to inspect Redis with an available client. |

**About versions:** `develop.watch`, `sync+restart`, and related options have varying support across Compose CLI releases. Before running, check `docker compose version` and `docker compose watch --help`. If the CLI rejects `sync+restart`, see the alternative approach section; do not invent nonexistent YAML flags.

**About security:** `REDIS_HOST` is only an internal hostname, not a password. Redis in this lab publishes no ports and uses no authentication, making it suitable only for an isolated practice environment. With real secrets, store and supply them through dedicated mechanisms rather than putting them inside `./api` just because the watcher ignores them.

### 4.4. Add `.gitignore` for the Repository

At the root of `compose-watch-lab`, `.gitignore` can be:

```gitignore
# Local dependencies and outputs.
api/node_modules/
api/dist/
api/coverage/
api/tmp/
api/logs/
api/.cache/
*.log

# Secrets, machine-specific configs, private keys.
.env
.env.*
!.env.example
api/.env
api/.env.*
!api/.env.example
api/secrets/
*.pem
*.key
```

This file is for **Git**, not Compose Watch. Files like `api/package.json`, `api/server.js`, `api/Dockerfile`, and `api/.dockerignore` **should still be version-controlled**. In real projects with lockfiles, lockfiles should normally be tracked so environments install exact dependencies—never add them to Git ignore.

The `!` negations allow keeping template files like `.env.example` when they hold no secrets. **Never place real passwords inside template files** just because they are tracked in Git.

## 5. Check CLI and Start Watching

### 5.1. Verify Compose Understands the Configuration

In `compose-watch-lab`:

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
docker compose config --services
```

`docker compose config --quiet` confirms Compose parses the configuration, yet **does not prove** actual syncing will succeed, ignore patterns behave as expected, or the filesystem has write permissions. If the CLI reports `develop` or `sync+restart` is unsupported, upgrade appropriately or use the option in section 10.

In environments with sensitive variables, **never dump raw `docker compose config` output into public logs**: it can print interpolated values. The lab uses only non-sensitive variables.

### 5.2. Bring Up the Stack in the Background

```bash
docker compose up --build -d
docker compose ps --all
docker compose logs --tail=50 api
```

Test the API from the Docker host:

```bash
curl http://127.0.0.1:8099/
curl http://127.0.0.1:8099/health
```

Expected output when the server is healthy:

```text
mode=development; message=Version A
ok
```

The two `curl` commands run separately so each prints its respective output. If host port 8099 is occupied, set `API_PORT` to a free port and run `docker compose up -d` to apply it. From containers on the same network, the service address is `api:3000`, not host port 8099.

### 5.3. Start Compose Watch

In a **second terminal** in the same project directory, run:

```bash
docker compose watch
```

Keep this command running to receive file change events. Alternatively, when supported by your CLI, run `docker compose up --build --watch` to start and watch in a single terminal; that differs from running `up -d` then `watch` in two terminals.

Once `docker compose up --build -d` has run, `docker compose watch` monitors the active project. `sync+restart` applies only while Watch is running: **having `develop.watch` in YAML alone will not sync files without starting Watch**.

Exit Watch mode using Ctrl+C in the watching terminal. When the stack was started separately in the background, exiting `watch` **should not be mistaken for tearing down the whole project**; use `docker compose down` when you actually want to remove the stack.

## 6. Prove Watched Files Are Updated

While Compose Watch is running, open `api/server.js` on the host and edit:

```javascript
const message = "Version B";
```

Save the file and inspect the Watch terminal and logs:

```bash
docker compose logs --tail=50 api
curl http://127.0.0.1:8099/
```

With `action: sync+restart` working properly:

1. Compose Watch receives the change event for `server.js` under `path: ./api`.
2. The file matches no ignore rule, so it syncs into `/app`.
3. Container `api` restarts so Node executes the new code.
4. Once the API is ready, HTTP responses return `message=Version B`.
5. The Redis cache and its named volume do not have to rebuild/restart just because API source changed.

If you send HTTP requests right during the restart, you may see a brief connection error; wait for the healthcheck and retry. **Compose Watch does not guarantee zero downtime** and does not replace graceful shutdown/retries when continuous availability is required.

You can confirm contents inside the container:

```bash
docker compose exec api cat /app/server.js
docker compose ps --all
```

If the server still returns Version A, check whether Watch is still running, whether your CLI supports `sync+restart`, whether `./api/server.js` is inside `path`, and whether `/app` is writable. Do not rush to edit DNS or delete the Redis volume.

## 7. Prove Dependency, Output, and Secret Directories Are Ignored

### 7.1. Create Harmless Dummy Generated Files to Test

Keep Watch running. Inside `compose-watch-lab`, create a few test paths **containing only harmless text**:

```text
api/
├── node_modules/
│   └── fake-package.txt
├── dist/
│   └── generated.txt
├── coverage/
│   └── summary.txt
├── logs/
│   └── server.log
└── secrets/
    └── fake-test-only.txt
```

These files are illustrative test data only. Never create real passwords or copy production tokens into `api/secrets` to prove ignore rules work.

In the Watch terminal, creating/editing them **should not trigger `sync+restart` for the source-sync rule**, because `node_modules/`, `dist/`, `coverage/`, `logs/`, and `secrets/` are all ignored. Observe Watch logs and check whether Node restarts.

To verify deeper inside the container:

```bash
docker compose exec api ls -la /app
```

In a clean lab where these files weren't in the image, ignored test folders generally **are not synced into `/app`**. If they still appear, they might already exist in the image/container from a previous build, be synced by another rule, or be created by the app itself. **Ignore only blocks the corresponding Watch action; it does not delete pre-existing files from the container by default.**

### 7.2. Test `.env` and Key Files Without Using Real Secrets

You can create `api/.env` holding only a harmless dummy line like `FAKE_VALUE=example` and verify the watcher does not sync it. Still, avoid placing `.env` files with sensitive data inside Watch-monitored directories in the first place; ignore is a risk-reduction layer, not trustworthy secret storage.

For nested files like `api/config/dev.key` or `api/keys/private.pem`, patterns `**/*.key` and `**/*.pem` intend to exclude nested files too. If your CLI/version/OS evaluates patterns differently than expected, update explicit ignores and test with dummy files before using the workflow with real data.

**Remember:** If you added `api/.env` to Git previously, a new `.gitignore` **does not automatically remove the file from Git history**. If a real secret was ever committed or baked into an image, handle it as a secret leak—revoke/rotate credentials and clean repository history properly rather than treating an ignore line as remediation.

### 7.3. Changing Dockerfile/`package.json`: Rebuild Instead of Sync

Edit a valid line in `api/Dockerfile`, such as adding a descriptive lab `LABEL` (or changing metadata without affecting the app), and observe Watch:

```dockerfile
LABEL org.example.purpose="compose-watch-lab"
```

This line must be **inserted into a valid Dockerfile**, not replace the entire file. The `action: rebuild` rule for `./api/Dockerfile` triggers an image rebuild and service recreation as supported by Compose Watch.

Similarly, when editing `api/package.json`, a separate `rebuild` rule makes more sense than plain sync: in real projects, dependency manifest changes require re-running package installation during build.

**The current example has no external dependencies**, so editing `package.json` introduces no new packages. In projects using `npm ci`, prepare lockfiles, Dockerfiles, and rebuild rules properly. Never pass host `node_modules` into the container as a substitute for installing dependencies in the image.

## 8. Distinguishing `.dockerignore`, `.gitignore`, and `develop.watch.ignore`

These three files/rules can contain similar-looking patterns, yet they **apply at completely different points**.

### `.gitignore`: Protects the Repository and Reduces `git status` Noise

```bash
git status --short
git check-ignore -v api/node_modules/fake-package.txt
git check-ignore -v api/dist/generated.txt
```

These commands are **only for running inside a real Git repository**; the lab does not require running `git init`. `git check-ignore -v` shows which rule causes an untracked file to be ignored.

If a file is already tracked by Git, adding it to `.gitignore` **does not untrack it**. You need a workflow to remove it from the Git index, clean history, and protect/rotate credentials if secrets were present. Never blindly delete source folder contents to "fix" tracking.

### `.dockerignore`: Restricts the Build Context

```bash
docker compose build api
```

`api/.dockerignore` excludes dependencies/outputs/secrets from the context when building `api`. Yet if the image receives sensitive files from another step, base image, or script, `.dockerignore` won't magically delete them.

With a Dockerfile running only `COPY package.json server.js ./` as in the lab, the copy scope is already tight. `.dockerignore` remains helpful as a safeguard if the Dockerfile expands to `COPY . .` in the future.

### `develop.watch.ignore`: Reduces Events and Runtime Syncing

Compose Watch observes changes at `path` and runs `action` for files not ignored. This mechanism runs whenever Watch is active, **regardless of whether files are tracked by Git**.

Three good diagnostic questions:

1. "Should this file appear in a **commit**?" → check `.gitignore` and Git index.
2. "Should this file be sent to the **image build context**?" → check `.dockerignore` and Dockerfile.
3. "Should editing this file trigger **dev sync/restart/rebuild**?" → check `develop.watch.path`, `ignore`, and `action`.

**Never use one mechanism to perform the job of the other two.**

## 9. Data Safety: Secrets, Logs, Mounts, and Volumes

### Watch Ignore Is Not a Security Boundary

Patterns like `.env`, `secrets/`, and `**/*.pem` only restrict which files Compose Watch handles in the corresponding rule. They **do not prevent** a container from accessing secrets if you intentionally supply them via bind mounts, do not encrypt secrets in the repo, and do not scrub previously logged leaks.

For systems with database passwords, API tokens, or private keys:

- Supply secrets via `secrets:`, secret stores, or environment-appropriate mechanisms.
- Keep secret source files in a protected location, avoiding placing them inside synced source trees unless necessary.
- Restrict permissions and avoid printing secrets in logs, `printenv`, `docker compose config`, or healthcheck output.
- Never use production data to test ignore/watch rules.
- If a secret is committed or pushed, treat it as an incident requiring **credential revocation/rotation** and appropriate history cleanup.

### Watch Does Not Replace Named Volumes for Persistent Data

In the lab, Redis writes AOF to named volume `redis_data`, not to `./api/data`. Consequently, editing `server.js` does not sync database files, and `docker compose down` preserves the volume by default.

Verify data persistence:

```bash
docker compose exec cache redis-cli SET lesson:watch retained
docker compose exec cache redis-cli GET lesson:watch
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:watch
```

When Redis writes AOF and stops cleanly, the key normally survives recreation. **Never run `down --volumes` to troubleshoot a broken file watcher**, as it can wipe data belonging to other services in the stack.

### What If You Use a Bind Mount Instead of Watch?

Example:

```yaml
services:
  api:
    volumes:
      - "./api:/app"
```

A bind mount gives the container direct access to host source. It has different characteristics and issues compared to Compose Watch:

- Host files are mounted onto the target, **bypassing `develop.watch.ignore`** unlike sync actions.
- `node_modules` or `.env` remain visible inside the container through the mount if they sit under that source and target.
- Bind mounts can shadow files/dependencies preinstalled in the image and cause permission or file-watching issues on Docker Desktop.
- For apps needing hot reload, you must configure the framework/process's own watcher when using bind mounts alone.

**Do not carelessly declare both a bind mount `./api:/app` and Compose Watch sync onto `/app`** in the same workflow: overlapping mechanisms create confusion around file sources, write permissions, and restart behavior. Pick one primary approach and design exceptions intentionally.

## 10. Options When Compose CLI Does Not Support Watch or `sync+restart`

Check tools first:

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
```

If `docker compose watch` is not supported, you can still develop using:

1. **Bind-mounting** the source directory (with restricted permissions and avoiding mounting unnecessary secrets/dependencies), paired with a hot-reload tool inside the container; or
2. **Intentional rebuilding** after code edits via `docker compose up -d --build`, accepting slower feedback in exchange for reproducibility; or
3. Upgrading the Compose CLI per environment policy after verifying compatibility with `develop.watch` and its actions.

If the CLI has `watch` and `action: sync` but lacks `sync+restart`, an available variant is:

```yaml
services:
  api:
    # Keep real service build/environment settings.
    develop:
      watch:
        - action: sync
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - .env
            - secrets/
```

**However, plain `sync` will not automatically restart the Node process in the lab**, because Node code is loaded into memory at startup. With `sync`, run the app using an appropriate hot-reload mechanism (e.g., `node --watch server.js` where Node/CLI/platform supports it) or restart intentionally. Never assume a synced file means the server is already running the new code.

For compiled technologies such as TypeScript, Java, Go, or Rust, syncing source alone may not suffice: you need `rebuild`, a compile-watch tool, or a build workflow matching the runtime artifact.

## 11. What Happens on Docker Desktop and in CI Environments?

### Docker Desktop / macOS / Windows

File events may pass through shared filesystems between the host OS and Linux VM. Some editors use **atomic replace**, some build tools write large batches of files, and Windows filesystems differ from Linux in path/permission rules. This can cause watchers to emit duplicate events, lag, or fail to sync.

Follow this checklist in order:

1. Verify the right Docker context/Engine.
2. Verify `path` actually contains the file being edited.
3. Verify `ignore` did not accidentally exclude source that needs syncing.
4. Inspect the `docker compose watch` terminal and application logs.
5. Check `target` write permissions for the user running inside the container.
6. Use HTTP endpoints/healthchecks to confirm the new code is actually executing.

Never escalate system-wide privileges or apply `chmod 777` just to "make the watcher work"; identify whether the failure comes from paths, permissions, or CLI capabilities.

### CI: Usually No Need to Run Watch Continuously

Compose Watch targets interactive development loops. In CI, source code is checked out at a commit and builds/tests should have **clear start/end boundaries**, not rely on an endless watcher waiting for edits.

A typical CI sequence:

```bash
docker compose -p ci-watch-example config --quiet
docker compose -p ci-watch-example up -d --build
docker compose -p ci-watch-example ps --all

# Run business tests here, with proper timeouts and healthchecks.

# Cleanup must be invoked by CI even if tests fail.
docker compose -p ci-watch-example down
```

This is a workflow pattern and does not guarantee `down` executes if the runner aborts on a failing command; place cleanup in CI's `finally`/`after_script` hook. Use a dedicated project name per job, avoid host port collisions, and keep workspaces free of secrets mixed with image-copied source.

**Watch ignore does not replace CI security scanning, build reproducibility, or artifact verification.** Pipeline artifacts and credentials must be managed according to pipeline lifecycles and organizational policies.

## 12. Symptom-Based Troubleshooting Table

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| `docker compose watch` reports unknown command | CLI version lacks support. | `docker compose version`, `watch --help`; use fallback approach. |
| `config` reports invalid action | CLI/spec lacks `sync+restart` or invalid YAML. | Check version, `develop.watch` indentation, and valid action. |
| Edited `server.js` but HTTP still shows Version A | Watch not running; file ignored; sync failed; app didn't restart. | Watch terminal, `exec api cat /app/server.js`, startup logs, healthcheck. |
| Editing `api/node_modules` restarts API repeatedly | Missing ignore, wrong rule, or unexpected `path` scope. | Check `watch[].ignore` **per rule**, relative paths, and event logs. |
| Changed `package.json` but dependencies didn't update | Only synced manifest, didn't rebuild/install packages in image. | Add `rebuild` rule and install dependencies from manifest/lockfile in Dockerfile. |
| Sync fails with `permission denied` | Container user cannot write target or image lacks needed filesystem utilities. | Check UID/GID, target permissions, and image; never run `privileged` carelessly. |
| App lacks file despite Watch logging sync | Wrong target, another mount shadows target, process reads different path. | `docker compose exec api ls /app`, `working_dir` config, bind mounts, logs. |
| `.env` file appears inside container | Another rule watches it, bind mount brings it in, Dockerfile COPY, or pre-existing. | Cross-check Watch, mounts, Dockerfile/.dockerignore, and prior container state. |
| Git still sees ignored secret file | File was previously tracked; `.gitignore` doesn't untrack it. | Check Git index, revoke exposed credentials, follow security incident procedures. |
| CPU/IO spikes after running tests | Watch tracking continuous generated outputs or `node_modules`. | Ignore `coverage`/`dist`/`tmp` and inspect event logs. |
| On macOS/Windows, watcher lags or misses files | File sharing/atomic replace/filesystem quirks. | Compare host–container paths, Watch events, Docker Desktop, and logs. |
| Redis lost data after debugging Watch issues | Accidentally deleted named volume or changed project name. | `docker compose ps`, `volumes`, check `down --volumes` and backups. |

### Diagnostic Command Set in the Lab

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
docker compose ps --all
docker compose logs --tail=100 api
docker compose exec api ls -la /app
docker compose exec api cat /app/server.js
docker compose exec cache redis-cli PING
docker context show
```

If container `api` hasn't started yet, `docker compose exec api ...` will fail. First inspect `up --build -d` output, Dockerfile, image permissions, healthcheck, and Watch terminal; do not treat an `exec` error as definitive proof that `ignore` is misconfigured.

## 13. Watch Design Checklist for a Real Project

Before adding `develop.watch` to a project, answer these questions:

| Category | Question | Practical Rule |
|---|---|---|
| **Scope** | Is `path` too broad? | Choose the smallest useful source tree; avoid watching the whole repository if only `api/src` is needed. |
| **Dependencies** | Do host dependency folders enter the container? | Ignore `node_modules`/`.venv`; install dependencies properly for the image OS/runtime. |
| **Generated files** | Do builds/tests produce continuous output? | Ignore caches/logs/reports not used as inputs; choose `rebuild` when artifacts are required. |
| **Secrets** | Are `.env`, keys, credentials, or sensitive dumps within `path`? | Avoid storing under watch paths, ignore at multiple layers, supply via proper secret store. |
| **Action** | Does editing the file need sync, restart, or rebuild? | Runtime source → `sync`/`restart`; Dockerfile/manifest → `rebuild`. |
| **Target** | Does the container user have write permission? | Design `WORKDIR`, `USER`, directory permissions, and filesystem utilities. |
| **Git** | Are non-committable files ignored by Git? | `.gitignore` and verify index; do not exclude essential lockfiles. |
| **Build** | Can the builder receive sensitive files or outputs? | `.dockerignore`, selective `COPY`, and image build review. |
| **Runtime data** | Are databases/caches accidentally watched? | Use separate named volumes; never watch actively written data directories. |
| **Observability** | How do you confirm the right action ran? | Watch logs, app logs, `exec`, healthchecks, and test endpoints. |
| **CI** | Does this workflow run interactively or automatically? | CI should build/test with timeouts and cleanup, typically without keeping Watch running. |

A good configuration is not the one with **as many ignore patterns as possible**. It is the one that accurately expresses **which files are source, which are artifacts, which are secrets, which changes need sync, and which need rebuild**.

## 14. Hands-On Exercises and Self-Check Questions

**Exercise 1 — Three ignore layers.** Explain the differences among `develop.watch.ignore`, `.dockerignore`, and `.gitignore`. If you only add `node_modules` to `.gitignore`, does Compose Watch automatically skip changes in that folder?

**Exercise 2 — Relative base of ignore.** With `path: ./api` and `ignore: [node_modules/, dist/]`, which paths are excluded? If you change `path` to `./api/src`, how does the meaning of those patterns change?

**Exercise 3 — Synced source.** In the lab, change `"Version A"` to `"Version B"` while Watch is running. Which action do you expect? Which commands prove the file reached the container **and** Node is running the new version?

**Exercise 4 — Generated files ignored.** Create `api/dist/generated.txt` and `api/coverage/summary.txt` with dummy content. Why shouldn't those two files restart the API? If a real app runs directly from `dist`, how must you redesign the action?

**Exercise 5 — OS-specific dependencies.** A developer on macOS has `api/node_modules` containing native binaries. Why can syncing that entire folder to a Linux container fail? How do manifests/lockfiles and image builds prevent this?

**Exercise 6 — Secret handling.** Someone saves a real API token in `api/.env.local` believing the ignore rule provides complete protection. What other paths could still expose the token? How should secrets be stored and provided?

**Exercise 7 — Manifest changes.** Why should editing `package.json` generally use `action: rebuild` rather than only `sync`? Should lockfiles go into Git ignore or be version-controlled?

**Exercise 8 — Bind mount difference.** If you also declare `./api:/app` under `volumes`, does `develop.watch.ignore` prevent the container from seeing `api/.env` through the bind mount? Why avoid overlapping two mechanisms on the same target?

**Exercise 9 — Container permissions.** Watch reports permission denied when syncing `server.js` into `/app`. How do you inspect who runs inside the container, target permissions, and the Dockerfile? Why shouldn't you use `privileged` as a quick fix?

**Exercise 10 — Stale file diagnosis.** Watch logs show an ignored directory is no longer synced, yet it still exists inside the container. List the possibilities regarding files already in the image, previously synced, or generated by the app.

**Exercise 11 — Redis data.** Write a key to Redis, edit `server.js`, then run `down`/`up -d`. Why can the key remain in the named volume? What happens if you accidentally run `down --volumes`?

**Exercise 12 — Choosing Watch scope.** A monorepo has frontend, backend, docs, huge caches, and secrets. How would you organize `path`, `ignore`, and `action` per service to avoid rebuilding everything when editing only docs?

**Exercise 13 — CI workflow.** Why should CI typically use `up --build -d` and timed integration tests instead of keeping `docker compose watch` running? How should project names, secrets, logs, and cleanup be protected?

**Exercise 14 — CLI capabilities.** If a Compose CLI supports `sync` but rejects `sync+restart`, propose an alternative workflow ensuring Node reloads new code. Which capabilities must you check before automating?

### Safe Lab Cleanup

Stop `docker compose watch` in the watching terminal with Ctrl+C, then inside `compose-watch-lab`:

```bash
docker compose down
```

By default, `down` removes project containers and networks while **preserving the `redis_data` named volume**. Host source files and dummy ignore test files are not deleted by Compose; manage them via normal Git/filesystem workflows. **Only delete volumes when certain the data isn't needed**; never use `down --volumes` as a watcher troubleshooting step.

## 15. Key Takeaways

- **`develop.watch.ignore` filters files per Compose Watch rule**, relative to that rule's `path`; it does not replace `.gitignore` or `.dockerignore`.
- **Exclude dependencies, outputs, caches, logs, and secrets** from unnecessary syncing: `node_modules/`, `dist/`, `coverage/`, `tmp/`, `.env*`, and sensitive key files. Verify glob scopes and overlapping rules.
- **Pick actions by change type:** source files can use `sync`/`sync+restart`; Dockerfiles or dependency manifests usually require `rebuild`. Ignore generated artifacts only when the app does not require them as runtime inputs.
- **Watch ignore is not a complete security boundary.** Combine Git ignore, build ignore, access permissions, secret stores, and avoid mounting/logging sensitive data.
- **Watch is for the dev loop; CI and persistent data have different requirements.** Use healthchecks, networks, named volumes, timeouts, and properly scoped cleanup—never sync database files or delete volumes to fix Watch issues.
