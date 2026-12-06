# Declaring Build Context and Dockerfile Path in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Image Builds  
> **Lesson:** Declaring Build Context and Dockerfile Path

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a Docker **build context** is and why it determines which files can be included in an image.
2. Declare `build: ./app` and the long syntax `build.context`/`build.dockerfile` in a `compose.yaml` service.
3. Distinguish relative paths for the **context**, the **Dockerfile**, and the source paths of **`COPY`/`ADD`** instructions.
4. Structure single-service or multi-service projects with Dockerfiles in different locations while keeping builds reproducible.
5. Use `.dockerignore`, caching, and commands such as `docker compose build`, `docker compose up --build`, and `docker compose config` to inspect the build process.
6. Diagnose errors such as Dockerfile not found, files outside the context, cache preventing changes from appearing, and confusing build-time variables with runtime variables.

## 1. Why Does Docker Compose Need `build`?

Docker Compose manages multi-container applications. A stack might include:

- `api`: your team's source code, requiring a **custom image build**.
- `db`: PostgreSQL using a pre-built image.
- `worker`: a background processing program, which may also need to be built.
- `proxy`: a reverse proxy using an existing image or an image with custom configuration.

Each service can declare `image` to use an existing image or `build` to tell Compose how to create an image from source code and a Dockerfile. Compose orchestrates services, networks, volumes, environment variables, secrets, and healthchecks; the `build` section provides the **application image** before containers are created.

Example:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "127.0.0.1:8080:3000"

  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
~~~

Here, Compose needs to build the `api` image from the `./api` directory, while the `db` service uses the `postgres:17-alpine` image from a registry or local cache.

### Distinguishing Four Concepts

| Concept | Function | Example |
| --- | --- | --- |
| **Build context** | Set of files and directories that can be provided to the build process | `./api` |
| **Dockerfile** | Recipe for creating an image, containing `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD`, etc. | `./api/Dockerfile` |
| **Image** | Build artifact containing the filesystem and metadata to run a program | `compose-build-lab-api:dev` |
| **Container** | Running instance created from an image, with its own network, volumes, and env | The `api` service container |

**Building is not running a container.** `docker compose build` prepares the image; `docker compose up` creates and runs containers. A successful build does not prove that the API connects to the database, that secrets are mounted properly, or that the healthcheck reports healthy.

## 2. What Is a Build Context?

A **build context** is the content source that the Docker builder is permitted to read during a build, typically a local directory containing source code. When encountering:

~~~dockerfile
COPY package.json ./
COPY src/ ./src/
~~~

the builder looks for `package.json` and `src/` **relative to the build context root**, not automatically from the directory containing the Dockerfile.

Example:

~~~text
compose-build-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── package.json
    └── src/
        └── server.js
~~~

If Compose declares:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

then the context root is `compose-build-lab/api`. At the `COPY package.json ./` step, the builder grabs `compose-build-lab/api/package.json`; with `COPY src/ ./src/`, it grabs the `compose-build-lab/api/src` directory.

### Why Does Context Selection Matter?

1. **Correct content:** `COPY` can only access files inside the context or another permitted build source.
2. **Performance:** an overly large context forces the builder to process unnecessary data, even though BuildKit includes data transfer optimizations.
3. **Information protection:** sensitive files should not reside in the context if not needed for the build; `.dockerignore` helps exclude unnecessary files from the context.
4. **Caching:** modifying files referenced by `COPY`/`RUN` sources can invalidate and re-run the corresponding build steps.
5. **Reproducibility:** team members and CI need to see the same source structure and dependency lockfiles to produce consistent images.

**Do not set the entire repository as the context just because a Dockerfile sits in the root directory.** Choose the scope of files each image actually needs, then place or reference the Dockerfile to match that scope.

## 3. Short and Long `build` Syntax

### 3.1. Short Syntax

~~~yaml
services:
  api:
    build: ./api
~~~

The `./api` path is the build context. The builder uses the default Dockerfile for that context, typically named `Dockerfile` at the root of `./api`.

The short syntax is suitable when the Dockerfile is located right at the context root and no extra build options are required.

### 3.2. Long Syntax

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

This is equivalent to the short example if `./api/Dockerfile` is the default file. The long syntax lets you select a different Dockerfile and declare additional build options:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
      args:
        APP_MODE: development
      target: runtime
~~~

The snippet above is **structural illustration only**: `Dockerfile.dev` must exist, the Dockerfile must define a stage named `runtime` if `target: runtime` is used, and `APP_MODE` only takes effect if the Dockerfile uses `ARG APP_MODE`.

### Comparison

| Declaration | Context Root | Selected Dockerfile |
| --- | --- | --- |
| `build: .` | Project directory | Default `Dockerfile` in context |
| `build: ./api` | `./api` | `./api/Dockerfile` |
| `build: { context: ./api, dockerfile: Dockerfile.dev }` | `./api` | `./api/Dockerfile.dev` |
| `build: { context: ., dockerfile: docker/api.Dockerfile }` | Project directory | `./docker/api.Dockerfile` |
| `build: { context: ./api, dockerfile: ../docker/api.Dockerfile }` | `./api` | `docker/api.Dockerfile` next to `api`, resolved relative to the context |

**Key rule:** `context` (when given as a relative directory path) is resolved by Compose relative to the **base directory of the project/Compose file**, whereas `dockerfile` is resolved **relative to the build context**. Do not use the directory containing the Dockerfile as the root for `COPY` sources.

In multi-file `-f` configurations, relative paths are normally resolved based on the **first Compose file**, unless explicitly changed via `--project-directory`. Therefore, when merging override files, inspect the output of `docker compose config` before building.

## 4. `context`, `dockerfile`, and `COPY` Paths: Three Frames of Reference

Suppose the repository looks like this:

~~~text
my-project/
├── compose.yaml
├── docker/
│   └── api.Dockerfile
├── api/
│   ├── package.json
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

### Case A: Context Is the `api` Directory

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: ../docker/api.Dockerfile
~~~

In this case:

- Compose takes the context from `my-project/api`.
- Compose looks for the Dockerfile at `../docker/api.Dockerfile` **relative to `my-project/api`**.
- An instruction like `COPY package.json ./` in the Dockerfile grabs `my-project/api/package.json`.
- `COPY ../secrets/db_password.txt ...` is invalid in direction: `../secrets` is outside the context and cannot be accessed by the builder as a regular `COPY` source.

The Dockerfile **can live outside the context**, as long as the toolchain accepts the specified Dockerfile path. However, that **does not expand** the scope of `COPY`. This is the most common pitfall when moving Dockerfiles into a shared folder.

### Case B: Context Is the Entire Repository

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
~~~

Now the root for `COPY` sources is `my-project`. To copy `api/package.json` into the image, the Dockerfile must specify:

~~~dockerfile
WORKDIR /app
COPY api/package.json ./
COPY api/server.js ./
~~~

If the Dockerfile previously used `COPY package.json ./`, that instruction **is no longer valid** because the builder will look for the file at the repository root. In Case B, the `secrets` directory may also fall inside the context unless excluded via `.dockerignore`; however, secrets should not be copied into the image with `COPY`.

### Case C: Dockerfile Resides Inside the Context

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

The Dockerfile is at `api/Dockerfile`. You can write:

~~~dockerfile
WORKDIR /app
COPY package.json ./
COPY server.js ./
~~~

This is usually the easiest option to maintain for a standalone service whose complete source code resides inside `api`.

### A Diagram to Remember

~~~mermaid
flowchart TB
    C["Compose file in project"] -->|"build.context: ./api"| B["Build context root: api/"]
    C -->|"build.dockerfile: ../docker/api.Dockerfile"| D["Dockerfile path: docker/api.Dockerfile"]
    D -->|"COPY package.json ."| B
    B --> P["api/package.json"]
    B --> S["api/server.js"]
    X["secrets/ outside context"] -.->|"Cannot COPY directly via ../"| D
~~~

In this diagram, the `COPY` arrow indicates source lookup: the builder uses the **context root**, regardless of where the Dockerfile is located.

## 5. `.dockerignore`: Controlling Files Entering the Context

Create a `.dockerignore` file at the **build context root** to exclude content that does not belong in the build process.

For example, if the context is `./api`, place `api/.dockerignore`:

~~~dockerignore
node_modules
npm-debug.log
.git
.env
*.pem
secrets/
dist/
coverage/
~~~

Patterns in `.dockerignore` exclude files from the context, helping avoid copying development data or unnecessary secrets and reducing context processing overhead.

**Place it in the right location:** If the context is `./api`, a `.dockerignore` at the repository root is not the default file governing the `./api` context. If the context is `.`, the `.dockerignore` at the repository root applies.

Docker also supports Dockerfile-specific ignore rules in supported setups, named `<Dockerfile>.dockerignore` (such as `Dockerfile.dev.dockerignore`) placed alongside the Dockerfile; this feature is not needed for the basic example. Master the context rules first.

### `.dockerignore` vs. `.gitignore`

| File | Consumer | Purpose |
| --- | --- | --- |
| `.gitignore` | Git | Avoid tracking/committing files into the repository |
| `.dockerignore` | Docker builder | Avoid including files in the build context |
| `compose.yaml` | Compose | Declare services and how to build/run containers |

A file listed in `.gitignore` is **not automatically** excluded from the Docker build context. Manage both files according to your needs. Conversely, excluding a file from the context does not mean the file is protected or encrypted on the host.

### Do Not Bake Secrets Into Images

If a Dockerfile contains:

~~~dockerfile
COPY .env /app/.env
~~~

passwords and tokens in `.env` may end up in an image layer and leak when the image is shared. For runtime secrets, provide them via Compose `secrets` or your environment's secret mechanism. For secrets **required during the build**, use the builder's appropriate build secrets or SSH mount mechanism rather than `ARG` or `COPY`.

## 6. Full Hands-On Practice: Build an API and Run It with PostgreSQL

This example demonstrates how Compose builds **one service from source** and runs it alongside a service using a **pre-built image**. The Node.js API queries PostgreSQL to verify that the built image can join a Compose network, receive runtime secrets, and satisfy a healthcheck.

### 6.1. Project Structure

~~~text
compose-build-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── package.json
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

To avoid storing passwords in Git, create `.gitignore` at the root:

~~~gitignore
secrets/
.env
~~~

Create a secret dedicated to the demo environment.

**Bash/Zsh:**

~~~bash
mkdir -p compose-build-lab/api compose-build-lab/secrets
cd compose-build-lab
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force -Path compose-build-lab\api | Out-Null
New-Item -ItemType Directory -Force -Path compose-build-lab\secrets | Out-Null
Set-Location compose-build-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This is an illustrative password for local execution. Do not reuse it in real systems and do not commit secret files.

### 6.2. `compose.yaml`

~~~yaml
name: compose_build_lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-build-lab-api:dev
    ports:
      - "127.0.0.1:8080:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_USER: app
      DB_NAME: appdb
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 15s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Reading the sections relevant to this lesson:

- `build.context: ./api`: supplies only the contents of `api/` to the API image build.
- `build.dockerfile: Dockerfile`: looks for `api/Dockerfile`, resolved from the context.
- `image: compose-build-lab-api:dev`: target image name/tag that Compose can use for the service. When combining `build` and `image`, pull/build behavior also depends on `pull_policy` and the invoked command; use `docker compose build api` to explicitly build from source.
- `db.image: postgres:17-alpine`: PostgreSQL runs from an existing image, requiring no Dockerfile in the project.
- `ports`: the API publishes port 8080 on the host loopback interface, while the container listens on port 3000.
- `DB_HOST: db`: the API accesses the database via the service name on the `backend` network; `localhost` inside the API container is not PostgreSQL.
- `secrets`: the password is provided as a runtime file at `/run/secrets/db_password` for both the API and the database.
- `depends_on` with `service_healthy`: Compose waits for the DB healthcheck to report healthy before starting the API, though the application must still handle DB failures after startup.
- `db_data`: named volume that preserves PostgreSQL data when containers are recreated.

### 6.3. `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY server.js ./

USER node
EXPOSE 3000

CMD ["node", "server.js"]
~~~

In the Dockerfile:

1. `FROM` selects the Node.js base image.
2. `WORKDIR /app` sets the working directory inside the image.
3. `COPY package.json ./` copies from the **build context root `api/`** into `/app`.
4. `RUN npm install` installs dependencies at build time.
5. `COPY server.js ./` adds the application source code into the image.
6. `USER node` runs the process as a non-root user.
7. `EXPOSE 3000` is metadata indicating the port the app intends to listen on; it **does not publish the port** to the host.
8. `CMD` specifies the default command when a container runs.

The Dockerfile separates `COPY package.json` and `COPY server.js` so the dependency installation step can reuse the cache when application code changes while dependencies remain unchanged.

**For exact dependency reproducibility in real projects**, commit `package-lock.json` and use `COPY package*.json ./` combined with `RUN npm ci --omit=dev`. This introductory example uses `npm install` so it can run with only the listed files.

### 6.4. `api/package.json`

~~~json
{
  "name": "compose-build-lab-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "pg": "8.13.1"
  }
}
~~~

The `pg` library provides a PostgreSQL client for Node.js. All these dependencies are installed **during the image build**, so Node.js does not need to be installed directly on the host machine to run the API.

### 6.5. `api/server.js`

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const { Pool } = require('pg');

const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER,
  database: process.env.DB_NAME,
  password: fs.readFileSync(process.env.DB_PASSWORD_FILE, 'utf8').trim(),
  connectionTimeoutMillis: 3000
});

const server = http.createServer(async (req, res) => {
  try {
    if (req.url === '/health') {
      await pool.query('SELECT 1');
      res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('ok');
      return;
    }

    if (req.url === '/') {
      const result = await pool.query('SELECT NOW() AS db_time');
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        service: 'api',
        db_time: result.rows[0].db_time
      }));
      return;
    }

    res.writeHead(404);
    res.end('Not found');
  } catch (error) {
    console.error('Database error:', error.message);
    res.writeHead(503);
    res.end('Database unavailable');
  }
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on :3000');
});

process.on('SIGTERM', () => {
  server.close(() => {
    pool.end().then(() => process.exit(0)).catch(() => process.exit(1));
  });
});
~~~

This API provides two endpoints:

- `/` queries `SELECT NOW()` in PostgreSQL and returns JSON.
- `/health` queries `SELECT 1` and returns `ok` if the database is working; if the query fails, it returns HTTP 503.

As a result, after building the image from `api/`, we can verify **code + dependencies + service connectivity + runtime secret** in a single stack.

### 6.6. `api/.dockerignore`

~~~dockerignore
node_modules
npm-debug.log
.env
secrets/
coverage/
dist/
.git
~~~

Because the context is `./api`, this file controls what is excluded inside the `api/` directory. The `secrets/` directory at the **project root** is already outside the context, so it is not sent to the builder in the first place. The `secrets/` line in `api/.dockerignore` helps prevent accidentally adding a secrets directory **inside `api/`** to the context later.

### 6.7. Building and Running

Inside the `compose-build-lab` directory:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
docker compose logs --tail=50 api
~~~

Explanation:

- `config --quiet` validates that the Compose configuration can be parsed; this command **does not execute the Dockerfile**.
- `build api` explicitly builds the `api` service image from source using the declared `context` and `dockerfile`.
- `up -d` creates and starts both `api` and `db`. The `db` service uses the pre-built image; `api` runs from the built image.
- `ps` shows container status and healthcheck state.
- `logs` helps diagnose cases where the build succeeded but the application is not running properly.

To force Compose to rebuild services that have `build` configured in a single startup command:

~~~bash
docker compose up -d --build
~~~

When editing `server.js`, you must **rebuild the image** because this example uses build-time `COPY` rather than bind-mounting the source code. Merely restarting the container will not load new code into the old image.

Test from the host:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Example JSON returned from `/`:

~~~json
{
  "service": "api",
  "db_time": "2026-11-30T09:00:00.000Z"
}
~~~

The `db_time` timestamp comes from PostgreSQL at query time, so it changes over time.

Clean up containers and networks after the lesson:

~~~bash
docker compose down
~~~

By default, `down` **preserves the named volume** `db_data`. Do not run `down -v` while you still need the data; that flag deletes the project's named volumes.

## 7. Multi-Image Structure: Dedicated Build Context per Service

In a multi-component repository, each service can have its own context and Dockerfile:

~~~text
workspace/
├── compose.yaml
├── services/
│   ├── api/
│   │   ├── Dockerfile
│   │   └── ...
│   └── worker/
│       ├── Dockerfile
│       └── ...
└── docker/
    └── proxy.Dockerfile
~~~

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile

  worker:
    build:
      context: ./services/worker
      dockerfile: Dockerfile

  proxy:
    build:
      context: .
      dockerfile: docker/proxy.Dockerfile
~~~

- `api` only sees files inside `services/api` through its context.
- `worker` only sees files inside `services/worker`.
- `proxy` uses the entire repository as its context; `COPY` instructions in `docker/proxy.Dockerfile` must use paths **relative to the workspace root**, such as `COPY docker/nginx.conf ...` if that file exists.

**Note:** This snippet illustrates build locations, not a complete runnable stack: the Dockerfiles and source files must exist. Services can also add `networks`, `volumes`, `environment`, `secrets`, and `healthcheck` as needed.

### When Multiple Services Need Shared Libraries

If `api` and `worker` share a library in `packages/common`, choose a clear strategy:

1. Use a repository-level context so both images can access `packages/common`; write `COPY` paths relative to the repo root and configure `.dockerignore` appropriately.
2. Package the shared library as a versioned package/dependency and install it in each image.
3. In environments where the builder supports it, consider named **additional build contexts** instead of widening the entire primary context.

Do not use `COPY ../packages/common ...` to escape the context: that is not a valid shortcut. When sharing the whole repo as the context, be careful to avoid leaking files from other services or secrets into the build.

### Choosing Context by Requirement

| Scenario | Suitable Context | Reason |
| --- | --- | --- |
| Standalone API in `api/` | `./api` | Small scope, easy to reason about, easy to cache |
| Standalone worker in `worker/` | `./worker` | Avoids sending unrelated code |
| Image needs shared repo files | `.` or additional context sources | Grants the Dockerfile access to the exact needed files |
| Dockerfile in `docker/`, source in `api/` | `./api` and `dockerfile: ../docker/api.Dockerfile` | Centralizes Dockerfiles without opening the whole repo context |
| Source only exists outside builder host | Git/remote context if workflow supports it | Must specify exact version/commit for reproducibility |

There is no single best context for every project. The criteria are **sufficient required files, minimal extra files, clear paths, and reproducibility**.

## 8. Combining `image` with `build`: Image Name, Pull Policy, and Build

A service can declare both simultaneously:

~~~yaml
services:
  api:
    image: example-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

- `build` describes **how to create the image from source**.
- `image` supplies the **image name/tag** for the service when building and running.
- Whether Compose pulls or builds the image depends on the command and `pull_policy`. Do not assume that having `build` means every `up` automatically rebuilds new source code.

Explicit operations:

~~~bash
docker compose build api
docker compose up -d api
~~~

or:

~~~bash
docker compose up -d --build api
~~~

If you need to update the base image during a build, you can use:

~~~bash
docker compose build --pull api
~~~

The `--pull` option instructs the builder to try fetching newer base images matching the tag; using an unchanged image tag can still yield different content if the tag has been updated. For strict builds and supply-chain control, pin base images by a tested digest.

### Do Not Confuse `build.args` with Runtime Variables

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "1.2.3"
    environment:
      APP_ENV: development
~~~

- `args` passes parameters to Dockerfile `ARG APP_VERSION` at **image build time**.
- `environment` supplies variables to the container process at **runtime**.

If the Dockerfile does not reference `ARG APP_VERSION`, the build arg has no effect on the image behavior. If the application needs `APP_VERSION` at runtime, intentionally design how to pass it into image metadata or a runtime variable.

**Do not pass passwords or access tokens via `build.args`.** Values may be recorded in build metadata or build traces. Use BuildKit build secrets/SSH mounts for secrets needed only during build; use Compose runtime secrets for secrets needed only in the running container.

## 9. Build Cache, Dependencies, and Reproducible Results

When running `docker compose build`, the builder can reuse cache from previous steps instead of redoing everything. Instruction order in the Dockerfile affects cache reuse.

Node.js example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY server.js ./
CMD ["node", "server.js"]
~~~

- Changing `server.js` usually only forces steps after `COPY server.js` to re-run.
- Changing `package.json` invalidates and re-runs the dependency installation step.
- Changing the `node:22-alpine` base image or forcing a new image pull can invalidate many more cached layers.

For projects with a lockfile, the recommendation is:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY server.js ./
USER node
CMD ["node", "server.js"]
~~~

`npm ci` uses the lockfile for more consistent dependency installation. `package-lock.json` must exist in the context; otherwise, the `COPY` step fails.

### When to Use `--no-cache`?

~~~bash
docker compose build --no-cache api
~~~

This command tells the builder not to use the build cache for `api`, which is useful when investigating cache-related issues. However, it does not automatically fix path errors, nor does it guarantee the latest base image is used. To check for base image updates, consider `--pull` along with appropriate version controls.

### Build Context and Reproducibility in CI

For integration test pipelines:

- Commit `compose.yaml`, Dockerfiles, and dependency lockfiles to Git.
- Pin image versions, or digests when high reproducibility is required.
- Use `.dockerignore` to exclude redundant data and sensitive files from the context.
- Choose a distinct project name when running multiple stacks on the same Engine; isolate host ports or use internal networks.
- Ensure secrets are provided via CI secrets and do not enter the image.
- Run `docker compose config --quiet`, build the images, and then run real service/healthcheck tests. A successful build is not a substitute for integration tests.

## 10. Verifying Paths Before Building

### 10.1. `docker compose config` to Validate Configuration

~~~bash
docker compose config --quiet
docker compose config
~~~

`config --quiet` catches many Compose structural and variable interpolation errors. `config` outputs the normalized Compose configuration, letting you inspect the `build.context` and `build.dockerfile` that Compose resolves. Note that the output may contain sensitive configuration values if the project places them directly in `environment`.

**Limitation:** `config` does not necessarily validate every `COPY` file, Dockerfile contents, or registry reachability. You must run an actual build to catch errors at the builder stage.

### 10.2. Building Individual Services and Inspecting Logs

~~~bash
docker compose build api
docker compose build --progress=plain api
~~~

The `--progress=plain` option (when supported by the builder) shows step-by-step logs more clearly to pinpoint which `COPY` or `RUN` instruction is failing. If your Compose/plugin version does not recognize the option, run `docker compose build api` and inspect the default output.

Useful indicators:

| Log Symptom | Investigation Hint |
| --- | --- |
| Dockerfile not found | Check `dockerfile` relative to `context` |
| `COPY ... not found` | Check files relative to the **context root**, check `.dockerignore` |
| Build context too large | Context contains too many files; narrow it or adjust `.dockerignore` |
| `RUN npm ci` failed | Missing/mismatched lockfile or network/dependency error |
| Base image pull failed | Tag, registry, DNS, proxy, or registry permissions |
| Code changed but container unchanged | Image was not rebuilt or container is still using old image |

### 10.3. Identifying the Project and Docker Context

~~~bash
docker context show
docker compose config --services
docker compose ps
~~~

The Docker context determines the active Engine. If the CLI connects to a remote Engine, **local build context** source files are processed and transferred by Compose/builder according to build mechanics, whereas runtime bind mounts are subject to constraints of the remote Engine host where the container runs. Do not rely on `ls` output on your laptop to assume a runtime bind-mount path exists on a remote Engine host.

## 11. Common `context` and `dockerfile` Errors

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `failed to read dockerfile` / `no such file or directory` | `dockerfile` points to the wrong file, mistakenly written relative to `compose.yaml` | Resolve Dockerfile path **from the context**, confirm the file exists |
| `COPY ... not found` or `failed to calculate checksum` | File is outside the context or excluded by `.dockerignore` | Check context root, `COPY` path, and ignore rules |
| `COPY ../shared ...` does not work | Attempting to access a file outside the context | Move context up to an appropriate scope or use a valid additional context mechanism |
| Build sends too much data | Using `context: .` for an entire repo containing logs, artifacts, dependencies | Narrow the context and add `.dockerignore` |
| Switching context from `./api` to `.` breaks the build | `COPY` instructions still use old paths | Rewrite `COPY` sources relative to the **new context** |
| `Dockerfile.dev` exists but builder still uses `Dockerfile` | `dockerfile: Dockerfile.dev` not declared | Explicitly specify the Dockerfile in long syntax |
| `npm ci` reports missing lockfile | Missing `package-lock.json` or accidentally ignored | Generate/commit lockfile and ensure it is in the context |
| Source changed but API remains old | Container runs an unbuilt image or lacks code mount | Use `docker compose up -d --build`; inspect image and service |
| API builds fine but fails to connect to DB | Runtime error: hostname, secret, healthcheck, network | Check `docker compose logs`, `ps`, `DB_HOST: db`, and secrets |
| Build arg does not appear in container | `ARG` is effective at build-time only | Declare runtime `environment` or intentionally pass the value |
| Image contains sensitive files | Secret was in context and copied via `COPY` into image | Remove from build context, fix Dockerfile, supply secrets at the right stage; do not just delete in a later layer |
| Two stacks building/running simultaneously conflict | Shared project name/tag/host port or shared cache/output | Use distinct project names/tags and allocate separate ports; manage CI builds carefully |

### Short Diagnostic Workflow

~~~text
Identify the actual Compose file being used
                 │
                 ▼
docker compose config --quiet
                 │
                 ▼
Check context relative to project and Dockerfile relative to context
                 │
                 ▼
Review COPY/ADD paths + .dockerignore
                 │
                 ▼
docker compose build api
                 │
                 ▼
docker compose up -d + ps + logs + healthcheck
~~~

In the first step, when using multiple `-f` files, consider the merge order and path base rather than assuming paths resolve from an override file's location. When the builder reports an error, determine whether it belongs to **context/Dockerfile**, **dependencies**, or **runtime**, then fix the appropriate layer.

## 12. Self-Check Questions and Hands-On Exercises

**Exercise 1 — Path from Context.** Given the structure:

~~~text
repo/
├── compose.yaml
├── docker/
│   └── Api.Dockerfile
└── src/
    ├── package.json
    └── server.js
~~~

Write `build.context` and `build.dockerfile` so that the context is `./src` and the Dockerfile is `./docker/Api.Dockerfile`. Explain why in the Dockerfile, `COPY package.json ./` is correct while `COPY src/package.json ./` is wrong for this context.

**Exercise 2 — Changing Context.** Switch the context from `./src` to `.` in the same repo. How must `COPY package.json ./` be updated to still grab the right file? Which directory is now at higher risk of being pulled into the build context unnecessarily?

**Exercise 3 — Build vs. Runtime.** Explain the difference between:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_MODE: development
    environment:
      APP_MODE: development
~~~

Which parameter is available during the Dockerfile `ARG APP_MODE` step? Which variable does the process inside the container receive at runtime?

**Exercise 4 — Diagnosing `COPY`.** `api/.dockerignore` contains `package-lock.json`, while the Dockerfile uses `COPY package.json package-lock.json ./`. Why does the build fail even though the lockfile exists on disk? Where should this be fixed?

**Exercise 5 — Build a Real Stack.** Create all the files from Section 6, run `docker compose config --quiet`, `build api`, and `up -d`. Call `/health`, then change the `service` value in `server.js` and rebuild to verify the change appears.

**Exercise 6 — Multiple Services.** Given a repo with `services/api` and `services/worker`, write separate `build` configurations for each service. Explain why both should not accidentally share an overly broad context.

**Exercise 7 — Dockerfile Outside Context.** Place the API Dockerfile at `docker/api.Dockerfile` while keeping `context: ./api`. What is the `dockerfile` setting? Where is `COPY package.json` read from? Why does having the Dockerfile outside the context not permit `COPY ../secrets/...`?

**Exercise 8 — CI Workflow.** Design the verification steps for a service built from source: validate Compose YAML, build the image, start API + PostgreSQL, wait for healthcheck, call endpoints, and clean up the stack. Describe how to keep secrets out of the image and ensure the database volume is not accidentally deleted.

**Completion Criteria:** You can identify the build context root and Dockerfile path in at least two repository structures, explain `COPY` sources accurately, write short/long `build` syntax, use `.dockerignore`, explicitly build images, and distinguish build-time errors from runtime errors in Compose.

## Conclusion

`build.context` determines **which files the builder can see**, `build.dockerfile` determines **which build instructions are used**, and `COPY`/`ADD` resolve sources from the **context root**. Separating these three frames of reference prevents most "file not found" errors and keeps images lean and reproducible. In a Docker Compose stack, building the image properly is only the first step: the service must still run with the proper networks, volumes, environment variables, secrets, and healthchecks. Combining a clear directory layout, ignore files, build commands, and runtime verification forms the foundation for reliable development and integration testing environments.
