# Combining Host Source Code with Container Runtimes

In the **Development Workflows** chapter, Docker Compose helps developers keep **source code on the host machine**—where their IDE, Git, editor, and familiar tools live—while running the **runtime and dependencies inside containers**. This is a way to create a nearly identical development environment across machines: learners edit files on the host, Compose services use the modified content, and the runtime version, database, network, and startup configuration are declared centrally.

For example, a Node.js project can use Node 22 inside a container without requiring Node 22 to be installed directly on the laptop. The `src/server.mjs` file stays on the host and is mounted into the container; when code is edited, the `node --watch` process can automatically restart to apply changes. In the same stack, PostgreSQL runs in a separate service using a named volume for data, a secret file for the password, and a healthcheck to verify readiness to serve.

This approach is only effective when you clearly understand the **host/container boundary**. A bind mount can shadow content already packaged inside the image; write permissions and file change events depend on the platform; a container's `localhost` is not the host's `localhost`; and editing source code is different from changing environment variables or dependencies. This lesson builds a hands-on workflow, showing verification commands and how to choose between **bind mounts, live reload, Compose Watch, and image rebuilds**.

## 1. The Model: Edit on the Host, Execute in the Container

Let us clearly separate the roles:

| Component | Where It Operates | Purpose |
| --- | --- | --- |
| IDE, Git, and `src/server.mjs` | Host machine | Edit code, review diffs, commit, manage history. |
| Docker Compose CLI | Where project management commands run | Read configuration, instruct Docker Engine to create/adjust services. |
| Docker Engine | Linux host, Docker Desktop VM, or remote host | Manage containers, networks, mounts, and volumes. |
| `node` runtime | `api` container | Run application code with the version chosen in the image. |
| PostgreSQL | `db` container | Provide database service to the API over the Docker network. |
| Named volume `db_data` | Engine-managed storage | Persist DB data across container lifecycles. |
| Bind mount `./src:/workspace/src` | Links host source to a path inside the container | Lets the container see the code being edited on the host. |
| Browser/curl on the host | Host machine | Access the API through the port published by Compose. |

~~~mermaid
flowchart LR
    subgraph Host["Development machine / host"]
        IDE["IDE + Git<br/>./src/server.mjs"]
        Browser["Browser / curl<br/>127.0.0.1:8080"]
    end
    subgraph Engine["Docker Engine / Linux containers"]
        subgraph Network["Compose network backend"]
            API["api<br/>Node.js runtime<br/>/workspace/src/server.mjs"]
            DB["db<br/>PostgreSQL :5432"]
            TEST["tests<br/>Node.js smoke test"]
        end
        VOL[("Named volume<br/>db_data")]
    end
    IDE -->|"Bind mount code"| API
    Browser -->|"Host port 8080 → container 3000"| API
    API -->|"db:5432 (service DNS)"| DB
    TEST -->|"http://api:3000"| API
    DB --> VOL
~~~

Key takeaway: **source code and the execution environment are two independent layers connected intentionally**. Editing `src/server.mjs` on the host allows the application in the container to see the new content; however, editing source files alone does not automatically change the Node version, libraries installed in the image, environment variables attached to the container, or `ports`/`networks` configuration.

### Three Types of Changes to Distinguish

1. **Editing bind-mounted source files:** the updated file data can appear immediately in the container; the process needs to *reload* or be restarted by a file watcher to run the new code.
2. **Editing the image/runtime/dependencies:** usually requires reinstalling/rebuilding the image and running `docker compose up -d --build` to apply the new container. A source code bind mount does not replace content installed inside the image.
3. **Editing `compose.yaml`, environment variables, ports, or mounts:** re-run `docker compose up -d` (which may recreate containers); `docker compose restart` does not reliably apply container creation configuration changes.

## 2. Bind Mounts as the Bridge Between Host Source and Runtime

Common short Compose syntax:

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /workspace
    volumes:
      - "./src:/workspace/src:ro"
    command: ["node", "--watch", "src/server.mjs"]
~~~

Breaking down `./src:/workspace/src:ro`:

- `./src`: **source directory on the host** (relative to the project / Compose file path).
- `/workspace/src`: **target inside the container**.
- `:ro`: the container has read access through the mount and cannot write to the host source through that mount. The host can still edit code using an IDE.
- `command`: the Node runtime runs the file at the mount target; `--watch` helps automatically restart the application process when changes are detected, depending on watcher/platform support.

More explicit long syntax:

~~~yaml
volumes:
  - type: bind
    source: ./src
    target: /workspace/src
    read_only: true
~~~

**Important:** `read_only: true` restricts the **container from writing back to the source mount**; it does not prevent the IDE on the host from writing files. However, whether host edits are immediately detected by the watcher depends on filesystem sharing and the runtime watcher.

### Bind Mounts Can Shadow Files in the Image

Suppose the image already contains `/workspace/src/server.mjs` because the Dockerfile used `COPY`. When host `./src` is bind-mounted directly onto `/workspace/src`, the directory content from the image at that path is **shadowed by the mount's filesystem** for as long as the container uses that mount.

Consequences:

- If `./src` on the host is missing `server.mjs`, the container does not "fall back to the file in the image"; running the app may fail with `MODULE_NOT_FOUND`/`ENOENT`.
- If the host has a different code version than what was built, the container **runs the host-mounted version**, not necessarily the packaged version.
- If you bind-mount the entire project root (`./:/workspace`), directories in the image under `/workspace` can be shadowed, including dependencies installed in `node_modules`. Therefore, you should usually **mount only the source directory**, keeping dependencies in the image or a separate volume with a clear installation workflow.

### A Bind Mount Is Not an Image Build

| Action | When Does Runtime Code Change? | Are New Dependencies Installed? |
| --- | --- | --- |
| Edit `./src/server.mjs` while bind-mounted | New file appears in the container; requires reload/watch to run | No. |
| `docker compose restart api` | Restarts the process in the existing container, re-reading mounted files | Does not automatically rebuild the image. |
| `docker compose up -d api` | Applies service configuration, recreating if needed | Does not automatically install new packages if the image hasn't changed. |
| `docker compose up -d --build api` | Rebuilds services with `build:` and applies them | Yes, if the Dockerfile installs dependencies from the package manifest/lockfile. |
| `docker compose build api` | Only builds the image for services with `build:` | Potentially, but does not automatically replace running containers. |
| `docker compose watch` / `up --watch` | Syncs/rebuilds per `develop.watch` rules if supported | Depends on the declared `sync`/`rebuild` action. |

Do not use `docker compose down --volumes` to "update code": this command can delete databases and persistent data; editing source code does not require deleting named volumes.

## 3. Goals of a Reproducible Development Workflow

A good workflow is not just "getting a web page to open." It should meet these criteria:

- **Consistent runtime:** language/tool versions are pinned via an image or Dockerfile; avoid relying on arbitrarily installed host packages.
- **Short feedback loop:** edit code and verify changes without rebuilding the entire stack for every edited line.
- **Clear data lifecycles:** source on the host, temporary files in an appropriate location, database in a named volume; know which commands can delete data.
- **Minimal exposure:** dev API published only on host loopback; database does not publish a port if only API/tests need access.
- **Separated variables and secrets:** non-sensitive variables in `environment`/`.env` where appropriate; DB password in a separate secret file, never committed to Git.
- **Dependency checks:** PostgreSQL has a healthcheck; the API uses the service name `db` instead of `localhost`.
- **Tests running on the same network:** the test service can call `api:3000` and can be reproduced in CI.
- **Easy cleanup:** `down` stops/removes project containers and networks while preserving named volumes unless deletion is explicitly requested.
- **Never blindly use dev config as production:** source mounts, watchers, debug flags, and dev ports must be separated from the actual deployment image.

The following lab implements these criteria using the Node.js standard library to avoid installing external packages. PostgreSQL serves as a dependency to demonstrate networking, secrets, and persistent data; the API only performs a TCP check to the DB and **does not execute SQL or database authentication**.

## 4. Complete Lab: Edit Code on Host, Run Node in Container

### 4.1. Prerequisites and Project Structure

You need Docker Engine/Docker Desktop running **Linux containers** and Docker Compose CLI v2; the environment must be able to pull the `node:22-alpine` and `postgres:16-alpine` images. If there is no network access to the registry or the images are not cached yet, the `up` step will require resolving the image pull first.

Create the lab directory:

~~~text
host-code-runtime-lab/
├── compose.yaml
├── .env
├── src/
│   └── server.mjs
├── tests/
│   └── smoke.mjs
└── secrets/
    └── db_password.txt
~~~

Create the `src`, `tests`, and `secrets` directories **before starting**. Bind mount paths must point to existing sources; if a source is missing, some syntaxes/implementations may create an unintended host directory or raise an error, causing confusion when Node cannot find the file.

`.env` file:

~~~dotenv
WEB_PORT=8080
~~~

The `WEB_PORT` variable is used for **Compose interpolation** in `ports`. It does not automatically appear in the container's environment; to pass a value into the application, declare it in `services.api.environment` or an equivalent mechanism.

`secrets/db_password.txt` file: create a **strong, single-line dedicated development password** using a secrets management tool or text editor. Do not reuse real credentials. Do not commit the file: add `secrets/` to `.gitignore` or the repository's equivalent ignore mechanism. Do not print the password to the screen while debugging.

### 4.2. Node.js Server

Contents of `src/server.mjs`:

~~~javascript
import http from "node:http";
import net from "node:net";

const CODE_VERSION = "source-v1"; // Will be edited on the host to test reload.
const host = process.env.HOST ?? "0.0.0.0";
const port = Number(process.env.PORT ?? "3000");
const dbHost = process.env.DB_HOST ?? "db";
const dbPort = Number(process.env.DB_PORT ?? "5432");
const greeting = process.env.APP_GREETING ?? "Hello from Compose";

function tcpReachable(address, targetPort, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const socket = net.createConnection({
      host: address,
      port: targetPort,
    });
    let finished = false;

    function settle(result) {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(result);
    }

    socket.setTimeout(timeoutMs, () => settle(false));
    socket.once("connect", () => settle(true));
    socket.once("error", () => settle(false));
  });
}

function sendJson(res, status, value) {
  const body = JSON.stringify(value);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(body),
  });
  res.end(body);
}

const server = http.createServer(async (req, res) => {
  const pathname = new URL(req.url ?? "/", "http://local.test").pathname;

  if (req.method !== "GET") {
    sendJson(res, 405, { error: "method_not_allowed" });
    return;
  }

  if (pathname !== "/" && pathname !== "/health") {
    sendJson(res, 404, { error: "not_found" });
    return;
  }

  const reachable = await tcpReachable(dbHost, dbPort);
  if (pathname === "/health") {
    sendJson(res, reachable ? 200 : 503, {
      status: reachable ? "ok" : "db_unreachable",
    });
    return;
  }

  sendJson(res, reachable ? 200 : 503, {
    greeting,
    code_version: CODE_VERSION,
    node_version: process.version,
    db_host: dbHost,
    db_tcp_reachable: reachable,
  });
});

server.listen(port, host, () => {
  console.log(
    `api listening on ` + host + ":" + port +
    " code_version=" + CODE_VERSION
  );
});
~~~

The log statement uses string concatenation so the example runs directly; the application only prints non-sensitive information. In real projects, avoid logging tokens/passwords or the entire `process.env` object.

What this demonstrates:

- `CODE_VERSION` resides in the **source file on the host**, proving that code edits affect the runtime executing inside the container.
- `APP_GREETING`, `DB_HOST`, and `DB_PORT` come from **environment variables set when the container is created**; editing source files does not automatically update container environment variables.
- `node_version` is the actual Node version **inside the container**, not the Node version on the host.
- `dbHost=db` uses the Compose service name on the shared network.
- `/health` returns 200 when a TCP connection to PostgreSQL succeeds; this is only **TCP reachability**, not checking username/password or SQL migrations.
- The server binds `0.0.0.0:3000` inside the container so host port publishing and container tests can connect. It does **not** mean the API is published on all host addresses.

### 4.3. Tests Running Inside a Container

Contents of `tests/smoke.mjs`:

~~~javascript
import assert from "node:assert/strict";

const apiUrl = process.env.API_URL ?? "http://api:3000";
const expectedVersion =
  process.env.EXPECTED_CODE_VERSION ?? "source-v1";

const response = await fetch(apiUrl + "/");
assert.equal(response.status, 200, "API must return HTTP 200");

const body = await response.json();
assert.equal(body.code_version, expectedVersion);
assert.equal(body.db_host, "db");
assert.equal(body.db_tcp_reachable, true);
assert.ok(body.node_version.startsWith("v22."));
assert.equal(typeof body.greeting, "string");

const health = await fetch(apiUrl + "/health");
assert.equal(health.status, 200);

console.log("smoke test passed: " + body.code_version);
~~~

This test runs inside the `tests` container and calls `http://api:3000` **over the Docker network**. From the host, the hostname `api` does not resolve via DNS by default; the host uses the published port, such as `http://127.0.0.1:8080`.

### 4.4. Complete `compose.yaml`

~~~yaml
name: host-code-runtime-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: node:22-alpine
    init: true
    user: "node"
    working_dir: /workspace
    command: ["node", "--watch", "src/server.mjs"]
    environment:
      HOST: "0.0.0.0"
      PORT: "3000"
      DB_HOST: "db"
      DB_PORT: "5432"
      APP_GREETING: "Hello from Compose"
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:3000"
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
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  tests:
    image: node:22-alpine
    profiles:
      - test
    user: "node"
    working_dir: /workspace
    command: ["node", "tests/smoke.mjs"]
    environment:
      API_URL: "http://api:3000"
      EXPECTED_CODE_VERSION: "source-v1"
    volumes:
      - type: bind
        source: ./tests
        target: /workspace/tests
        read_only: true
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Why is this a host-source/container-runtime workflow?**

| Declaration | Behavior |
| --- | --- |
| `api.image: node:22-alpine` | Pins the Node runtime line in the container environment without requiring Node on the host. |
| `api.working_dir: /workspace` | Keeps the program execution path consistent. |
| `api.volumes: ./src → /workspace/src` | Source is edited on the host and read from the container. |
| `read_only: true` | Prevents processes in the container from modifying host code through the mount. |
| `node --watch src/server.mjs` | Watches supported source changes to restart the Node process without rebuilding the image. |
| `user: node` | Runs the API as the unprivileged user built into the image; requires **read** permissions on the bind source. |
| `init: true` | Supports signal handling and child process management for the runtime watcher via Docker's init mechanism. |
| `db` + `db_data` | PostgreSQL runs separately with data persisted in a named volume. |
| `db_password` | Dedicated password file provided to DB; API and tests are not granted this secret. |
| `api.healthcheck` | Verifies HTTP and TCP connectivity to DB; does not reload code or fix dependencies. |
| `tests.profiles: [test]` | Does not run the test service during daily development; only runs when requested. |
| `backend` | API, DB, and tests communicate via service DNS without publishing a DB port. |

In the PostgreSQL healthcheck, `$$POSTGRES_USER` and `$$POSTGRES_DB` escape the `$` character so the **shell inside the container** expands the variables after Compose interpolation. The `POSTGRES_PASSWORD_FILE` line holds a **file path**, avoiding putting the password directly into the DB container's environment.

## 5. Preflight: Verify Configuration Before Starting the Stack

In the lab root directory, verify that the files exist:

~~~text
src/server.mjs
tests/smoke.mjs
secrets/db_password.txt
compose.yaml
.env
~~~

Specifically, `./src` and `./tests` must be directories containing the declared files; the secret must be an existing, non-empty file. For a POSIX shell:

~~~bash
test -f ./src/server.mjs
test -f ./tests/smoke.mjs
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

In an interactive shell, each failing `test` command only returns a non-zero exit code and **does not automatically stop subsequent commands** if you keep running them; for automation, use a script with `set -e` or check exit codes at each step. `docker compose config -q` validates the model, but **does not prove** that the host bind mount has read permissions compatible with the container UID or that PostgreSQL will initialize successfully.

Also check `docker context show` if the machine has multiple Docker contexts or connects to a remote Engine. With a **remote Engine**, bind mount sources must be available on the **machine running the Engine**, and are not automatically readable from the local filesystem where commands are typed. Docker Desktop has specific filesystem sharing mechanisms; check your actual environment before assuming a source directory will mount as intended.

### Starting Up

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`up -d --wait` waits for services to become running or healthy according to configured healthchecks on Compose versions that support it. If an older Compose CLI lacks `--wait`, use `docker compose up -d db api` and inspect `ps`/`logs`. The first run may need to pull images and initialize the database, so the healthy state may not appear immediately.

Expected state:

- `db` is healthy and exposes port `5432` **only inside the Docker network**, not published to the host.
- `api` is healthy when the HTTP server opens container port `3000` and TCP to PostgreSQL succeeds.
- `tests` **does not run automatically** because it belongs to the `test` profile and has not been requested.
- Named volume `host-code-runtime-lab_db_data` may be created for DB data.

If you need to change the host port because `8080` is occupied, edit `WEB_PORT=8081` in `.env` and run `docker compose up -d api` to apply the new port mapping. The container port remains `3000` and the service hostname remains `api`.

## 6. Confirm the Node Runtime Is Reading Host Source

On the host machine:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
docker compose port api 3000
~~~

With `WEB_PORT=8080`, `GET /` is expected to return JSON similar to:

~~~json
{
  "greeting": "Hello from Compose",
  "code_version": "source-v1",
  "node_version": "v22.x.x",
  "db_host": "db",
  "db_tcp_reachable": true
}
~~~

`v22.x.x` is an illustrative placeholder; the runtime returns the specific version of the running Node image.

Inside the API container:

~~~bash
docker compose exec api node --version
docker compose exec api sh -c 'id; pwd; ls -ln /workspace/src'
docker compose exec api sh -c 'grep "source-v1" /workspace/src/server.mjs'
docker compose exec api printenv DB_HOST
~~~

These checks prove three distinct things:

1. `node --version` reflects the **runtime inside the container**, not Node tools on the host.
2. `/workspace/src/server.mjs` is the file read by the container through the **bind mount**.
3. `DB_HOST=db` is a runtime environment variable, and `db` only resolves as service DNS from containers on the same network.

Node does not need to be installed on the host to run `docker compose exec api node --version`, because the `node` command executes **inside the container**.

### Inspect the Actual Mount Instead of Guessing

~~~bash
docker compose ps -q api
~~~

Grab the real container ID, then run:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Under `Mounts`, look for `Type: bind`, `Source` pointing to the actual source seen by the Engine, `Destination: /workspace/src`, and `RW: false`. If `Source` is not the intended directory, check relative paths, Docker context, and Docker Desktop file sharing settings.

`<API_CONTAINER_ID>` is a placeholder: replace it with the actual ID printed by `ps -q`. Do not use `docker inspect` to publicly expose the full environment of a real service if it contains sensitive information.

## 7. Edit Code on the Host and Watch Node Reload Automatically

Edit in the editor on the **host**:

~~~javascript
// src/server.mjs — change only this line
const CODE_VERSION = "source-v2";
~~~

Save the file and watch the logs:

~~~bash
docker compose logs -f api
~~~

If the watcher successfully receives the change event, Node watch mode restarts the process running the source. Logs may indicate the process restarted and the server is listening again with `code_version=source-v2`. Press Ctrl+C to **stop following logs**, without stopping the running container.

Verify from the host:

~~~bash
curl http://127.0.0.1:8080/
docker compose ps -q api
~~~

`GET /` is expected to change `code_version` to `source-v2`, while the **container ID does not need to change**. Node watch restarts the application process inside the container; Compose does not recreate the container or rebuild the image.

**Distinguish three situations:**

| Observation | Explanation |
| --- | --- |
| File in container has `source-v2` and HTTP also returns `source-v2` | Both bind mount and watcher are working. |
| File in container is `source-v2` but HTTP still returns `source-v1` | Bind mount works, but the watcher did not reload; check the watcher or restart the process. |
| File in container is still `source-v1` | Wrong bind source path, unsaved host file, file sharing/remote Engine out of sync, or an old container without the expected mount. |

### When the Watcher Misses File Changes

On some Docker Desktop setups, VM/file sharing layers, network filesystems, or editors that replace files in special ways, **filesystem events** may not reach the watcher the same way as on native Linux. In that case:

1. Verify the updated file content **inside the container** using `docker compose exec api grep ...`.
2. Check watcher logs and the running Node version.
3. You can use `docker compose restart api` to **re-read the bind source** in the lab when watch events are unreliable.
4. For frameworks that support polling, configure the framework's polling option appropriately, keeping CPU/IO overhead in mind.
5. When more reliable file synchronization is needed on systems with limited bind-mount events, consider **Compose Watch** with `develop.watch` depending on CLI/runtime support.

Do not default to `docker compose up --build` on every file save: if source is bind-mounted and the watcher works, rebuilding is usually unnecessary. Conversely, if source lives **inside the image**, changing a host file will not affect the image without a bind mount or sync.

## 8. Run Integration Smoke Tests on the Same Docker Network

In the lab project:

~~~bash
docker compose --profile test run --rm tests
~~~

Compose creates a `tests` task container, mounts `./tests`, attaches it to the `backend` network, and runs Node `tests/smoke.mjs`. The test calls `http://api:3000`, not `http://localhost:3000`—because `localhost` inside the test container is **the test container itself**, not the API.

When the source is still `source-v1` and API/DB are healthy, the test is expected to print:

~~~text
smoke test passed: source-v1
~~~

After changing `CODE_VERSION` to `source-v2`, the default test run will **intentionally fail** because `EXPECTED_CODE_VERSION` is still `source-v1`. This is an important signal: the test is verifying the **exact code version**. You can run:

~~~bash
docker compose --profile test run --rm -e EXPECTED_CODE_VERSION=source-v2 tests
~~~

Expected output:

~~~text
smoke test passed: source-v2
~~~

When a test fails, `docker compose run` normally returns a non-zero exit code; a CI pipeline should treat that as a failure and never swallow errors with `|| true` or equivalent.

**Test scope limits:** this is an HTTP and TCP dependency check, **not an SQL query test** nor proof that PostgreSQL secrets are valid for a client. Real DB integration testing requires a client/driver, migrations, and credentials supplied through an appropriate mechanism without copying secrets into test code.

### Why Use a Profile for Tests?

The test service does not need to stay running long-term during development. With `profiles: [test]`, during a normal `docker compose up -d`, Compose does not start the test container; when needed, `--profile test run --rm tests` creates a short-lived task and removes the container after completion.

This pattern works well in CI or for running smoke tests after changes, but remember that `depends_on`/healthcheck are only **startup coordination helpers**; the tests themselves must validate business behavior.

## 9. Source Code, Dependencies, and Runtime Data Should Not Share One Mount

For Node/Python/Java, bind-mounting the entire repository into the container's working directory can shadow dependencies or prebuilt artifacts inside the image.

### The Node Case with `node_modules`

A common Dockerfile:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/

CMD ["node", "src/server.mjs"]
~~~

If Compose then uses:

~~~yaml
volumes:
  - "./:/workspace"
~~~

the entire `/workspace` is shadowed by the host directory. The `node_modules` directory created by `npm ci` in the image at `/workspace/node_modules` may **no longer be visible**, leading to `Cannot find package` when the runtime needs dependencies.

An often easier-to-control solution is to **bind-mount only the source**:

~~~yaml
volumes:
  - "./src:/workspace/src:ro"
~~~

Then `node_modules` in the image remains at `/workspace/node_modules`. If the project also needs to edit template or config files on the host, mount **only those specific directories**, avoiding binding the entire workspace without understanding the impact.

### When Do You Need a Separate Volume for Dependencies?

Some workflows use:

~~~yaml
volumes:
  - "./:/workspace"
  - "node_modules_cache:/workspace/node_modules"

# Top-level:
volumes:
  node_modules_cache: {}
~~~

This is an **illustrative option only**, not a required lab configuration; do not add it blindly to the main `compose.yaml`. It separates the container's dependency directory from the host directory, but introduces **dependency version synchronization** issues: an old named volume may retain `node_modules` from a previous installation even when a new image has different packages. To use this pattern, you need an explicit install/migration process into the volume and lockfile verification—do not expect Docker to handle everything automatically.

**Safe rule for beginners:** whenever possible, use a Dockerfile to install dependencies from a lockfile, bind-mount **only** the source that needs editing, and rebuild when the manifest/lockfile changes. Do not pass host `node_modules` (which may be built for a different OS/architecture) into a Linux container.

### Change Decision Table

| Change | What Is Required? | Why? |
| --- | --- | --- |
| Edit bind-mounted `server.mjs`, watcher working | Save file, observe reload, and run tests | Runtime reads new source via the mount. |
| Edit `server.mjs` but watcher not working | Restart process/container or configure watcher | Bind mount only syncs file bytes; it does not force the program to reload. |
| Change `package.json`/`package-lock.json` and Dockerfile installs deps | Rebuild image and apply container | Packages installed in the image must match the lockfile. |
| Change `Dockerfile` or Node base version | Build/pull appropriate image, recreate service | Runtime does not change just because a source mount updates. |
| Change `WEB_PORT` in `.env` | `docker compose up -d api` | Host port is a container config and needs the new mapping applied. |
| Change `APP_GREETING` in `environment` | `docker compose up -d api` to apply new container | Environment is injected at container creation; watchers do not reload Compose. |
| Change DB secret file | Controlled rotation/restart/recreate per image | PostgreSQL with an existing data volume does not automatically change its SQL password. |
| Change DB schema/migrations | Application migration/rollback and backup | Volumes persist data; changing code does not automatically apply schema changes. |

## 10. Bind Mounts and Compose Watch Are Different Mechanisms

Docker Compose supports an alternative workflow to bind mounts on versions with **Compose Watch**: declaring `develop.watch` to sync files into the container or rebuild the image when a group of files changes.

An **independent alternative example** (do not merge directly into the main lab that already binds the same target):

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    working_dir: /workspace
    command: ["node", "--watch", "src/server.mjs"]
    develop:
      watch:
        - action: sync
          path: ./src
          target: /workspace/src
        - action: rebuild
          path: ./package-lock.json
~~~

Meaning:

- `sync`: Compose Watch watches `./src` on the host and **syncs changes into the target inside the container**.
- `rebuild`: when the lockfile changes, triggers an image rebuild and service update according to the feature's mechanism.
- `node --watch` inside the container is still responsible for **restarting the process when files update**; syncing files does not guarantee framework reload on its own.
- `develop.watch` is **not equivalent** to a continuous bind mount; it is an event-driven workflow managed by Compose.

For the `develop.watch` example to actually run, the Dockerfile must **copy source and dependencies into the image**, the service must be buildable, and the target must have write permissions for syncing. You need a Compose version/implementation that supports the respective actions, compatibility with the target Engine, and a compatible file watcher; `action: rebuild` only makes sense if the service has an appropriate `build:`.

An illustrative Dockerfile accompanying the Watch approach for a Node app with no external packages:

~~~dockerfile
FROM node:22-alpine
WORKDIR /workspace
COPY src/ ./src/
CMD ["node", "--watch", "src/server.mjs"]
~~~

In this approach, by default you should **not bind-mount `./src` to the same `/workspace/src`** when using `sync`, because two mechanisms managing the same target cause confusing behavior or are unsupported.

Common commands when Compose supports Watch:

~~~bash
docker compose up --watch
~~~

or start services first and then watch:

~~~bash
docker compose up -d --build
docker compose watch
~~~

**Do not use the syntax above as an immediate replacement for the main lab unless you create a separate Dockerfile and Watch configuration.** In the main lab, the watcher is **Node `--watch`** and source comes from a **bind mount**. With Watch, syncing/rebuilding depends on `develop.watch` and the running Compose version.

### When to Choose Which?

| Approach | Best Suited When | Trade-offs |
| --- | --- | --- |
| Bind source + runtime watch | Docker Engine/host file sharing works well; need fast edit-run | Bind mount file events can be unreliable on some platforms. |
| Bind source + manual restart | Small project or no watcher available | Must restart process/container on every edit. |
| Compose Watch `sync` | Need Compose-managed event-driven sync | Requires supported version, sync permissions, and accurate action/path config. |
| Compose Watch `rebuild` | Manifests, dependencies, or artifacts need a new image | Builds have cost and are slower than reloading a process. |
| Build image + run without bind | Release testing, staging, production, immutable environments | Slower edit cycle, but easier to verify image versions. |

## 11. Permission and Performance Issues When Mounting Source

On a Linux Engine, containers read/write bind-mounted files through the host filesystem subject to relevant permissions and user namespace mappings. With `user: "node"` in the lab, source files must be **readable** by the UID/GID that the image uses for the `node` user.

Verification commands:

~~~bash
docker compose exec api sh -c 'id; ls -ldn /workspace/src'
docker compose exec api sh -c 'ls -ln /workspace/src/server.mjs'
docker compose exec api sh -c 'test -r /workspace/src/server.mjs && echo readable'
~~~

If the application needs to write cache files or artifacts, do not switch all source mounts to `rw` without thinking. Instead:

1. Identify the **exact path that actually needs writes**.
2. Place it in a named volume, tmpfs, or a dedicated host directory according to the data lifecycle.
3. Grant minimal UID/GID, group permissions, and ACLs.
4. Do not use `chmod -R 777` or run the app as root as a default workaround.
5. Verify read/write access as the actual application user after mounting.

### Linux, macOS, Windows, and Remote Engines

- **Native Linux Engine:** bind mounts closely follow host permissions and paths; numeric UID/GID usually matters.
- **Docker Desktop on macOS/Windows:** source goes through a file sharing layer with the Linux VM; watchers and performance can differ from native Linux. Large repositories can cause heavy I/O and high latency.
- **Windows paths, newlines, and case-sensitivity:** paths, casing, and CRLF line endings in scripts can cause errors inside Linux containers; normalize filenames and line endings as needed.
- **Remote Engine:** bind source paths belong to the filesystem of the **host running the daemon**, not automatically the local directory of the machine running the CLI. In this case, consider cloning/building source on the remote host, using Compose Watch sync, or appropriate image build/push workflows.
- **Rootless/user namespaces/SELinux:** host permissions and policies can block mounts or reads/writes even when `ls -l` looks fine; diagnose per platform rather than applying one `chown` recipe to every machine.

### Performance and Directories with Many Files

Bind-mounting an entire large repository can force watchers to scan tens of thousands of files, especially `node_modules`, caches, build outputs, or Git metadata. Mount only the necessary directories; avoid watching generated output directories that trigger reload loops; configure ignores in the watcher/Compose Watch as supported; and measure actual performance instead of assuming all machines behave the same.

## 12. Config, Secrets, Networks, and Data Volumes in Dev Workflows

Even with source on the host, the remaining components still require intentional organization.

### Environment Variables and Source Code Change on Different Lifecycles

Suppose you change:

~~~yaml
environment:
  APP_GREETING: "Hello from changed Compose env"
~~~

Saving `compose.yaml` does not automatically change the environment of a running container. Node `--watch` only watches source/modules and **does not manage Compose environment changes**. You need:

~~~bash
docker compose config
docker compose up -d api
curl http://127.0.0.1:8080/
~~~

If Compose detects a change in container creation config, it recreates the container to inject the new environment. When unsure, inspect `docker compose exec api printenv APP_GREETING` and `docker compose ps -q api`.

### Containers Call the Database by Service Name

From the API, PostgreSQL's hostname is `db` because both services share the `backend` network. Do not set `DB_HOST=localhost` to call another DB container. Port `5432` here is the **container port**, not a host port.

Because the DB declares no `ports`, the host cannot reach the DB directly via `localhost:5432` using the lab YAML alone. This reduces the exposure surface when only API/tests are real clients of the DB.

### Secrets and Named Volumes Are Not Part of Hot-Reloaded Source Code

- `secrets/db_password.txt` is the **secret source file** on the project/host. Compose provides that file to the `db` service; the API is not granted the secret.
- `db_data` is a **named volume** for PostgreSQL data. It can persist across `docker compose down` and `up`. If you change API config or source, there is no need to delete the DB volume.
- Changing the password file does not automatically change the database user password stored in PostgreSQL once the data directory has been initialized. Rotation requires a DB administration procedure and updating clients accordingly.
- Do not let your IDE or hot reload automatically log secrets or copy secrets into bundles/source/images.

A convenient dev environment should not be an excuse to disable authentication, store real credentials in Git, or publish databases to the host unnecessarily.

## 13. Daily Workflow: Edit → Observe → Test → Clean Up

A short working loop can look like this:

~~~mermaid
flowchart TD
    E["Open project on host and verify Compose config"]
    U["docker compose up -d --wait db api"]
    S["Edit ./src/server.mjs in IDE"]
    R["Node --watch detects and reloads in container"]
    C["curl / or /health from host"]
    T["docker compose --profile test run --rm tests"]
    D{"Expected result?"}
    F["Read logs, check bind, DNS, runtime"]
    N["Commit code and tests"]
    X["docker compose down (keep volume)"]
    E --> U --> S --> R --> C --> T --> D
    D -->|"No"| F --> S
    D -->|"Yes"| N --> X
~~~

Reference commands in order:

~~~bash
docker compose config -q
docker compose up -d --wait db api
docker compose ps -a
docker compose logs -f api
~~~

After saving code and stopping log following with Ctrl+C:

~~~bash
curl http://127.0.0.1:8080/
docker compose --profile test run --rm tests
docker compose down
~~~

For the variant where `CODE_VERSION` was changed to `source-v2`, pass `EXPECTED_CODE_VERSION=source-v2` to the test as shown in section 8. These commands illustrate the workflow; do not run the test expecting `source-v1` if the source has already changed to `v2`.

**Do not use `down --volumes` at the end of every development session** if you want to keep DB data. If you need to reset the database for the lab, acknowledge that it deletes the lab project's data and verify the exact project/volume before running a destructive command.

### Operational Commands by Goal

| Goal | Appropriate Command | Notes |
| --- | --- | --- |
| View interpolated Compose model | `docker compose config` | Does not prove the watcher reloaded. |
| Start API and DB | `docker compose up -d --wait db api` | Requires valid secret file and source beforehand. |
| Watch reload logs | `docker compose logs -f api` | Ctrl+C only stops following logs. |
| Run a command in the runtime container | `docker compose exec api node --version` | Does not require Node installed on the host. |
| Run short test and remove test container | `docker compose --profile test run --rm tests` | Tests use `api:3000`, not localhost. |
| Apply environment/ports changes | `docker compose up -d api` | May recreate service; inspect with `ps`/`inspect`. |
| Stop while keeping containers | `docker compose stop api` | Can `start api` again later. |
| Tear down stack while keeping DB volume | `docker compose down` | Named volumes persist by default. |
| Intentionally delete lab volumes as well | `docker compose down --volumes` | **Data loss**; never use by default. |

## 14. Separating Development Environments from Deployment Images

Bind mounts are a development tool, not a production deployment contract. For releases, you typically need a self-contained image with tested code:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY src/ ./src/
USER node
EXPOSE 3000

CMD ["node", "src/server.mjs"]
~~~

This is a minimal Dockerfile for an app without external packages, illustrating **packaging source into an image**. A project with package dependencies needs `COPY package.json package-lock.json` and `npm ci` at the appropriate step, while verifying file/user permissions. Use build/push/tag digest per CI procedures; do not directly use a dev image relying on host-bound source to guarantee reproducible releases.

In practice, you can keep shared config in `compose.yaml` and dev-only config in `compose.dev.yaml`, for example:

~~~yaml
services:
  api:
    volumes:
      - "./src:/workspace/src:ro"
    command: ["node", "--watch", "src/server.mjs"]
    ports:
      - "127.0.0.1:8080:3000"
~~~

This snippet is an **illustrative dev override**, not an extra file to merge with the main lab (the lab already has a bind mount and port). With Compose merging, ports/mounts/environments have specific merge rules; do not expect a production file that merely omits dev keys to make those keys disappear if they exist in the base file. Design **minimal base + dev override + prod override** separately from the start to avoid carrying watchers, source binds, and debug env vars into production.

### Reproducibility Differences Between Dev and Release

- **Dev:** code is actively edited on the host, the container runtime can reload, and DB data can persist across runs for testing.
- **CI integration:** tests run against a defined source/revision, clear image/runtime and DB fixtures, the test container exits with an exit code, and test data is cleaned up per policy.
- **Release/prod:** code and dependencies are packaged, image versions are explicit; no reliance on code directories on a developer's laptop or hot reload.

Do not trade pipeline reproducibility for the convenience of bind mounts. A test suite that only passes on a machine with source mounts but fails on the built image signals that an image build+test step is missing.

## 15. Troubleshooting When Host Source Does Not Match Runtime

The debugging workflow should proceed from **source → mount → runtime process → network → service dependencies**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose exec api sh -c 'id; pwd; ls -ln /workspace/src'
docker compose exec api node --version
docker compose port api 3000
~~~

| Symptom | Common Cause | Verification and Fix |
| --- | --- | --- |
| Edited `server.mjs` on host but API still returns `source-v1` | Watcher missed event or wrong source file | Run `exec grep` to inspect the file inside the container first; check watch logs, perform a controlled restart. |
| Container file is still the old version | Wrong bind `source`/`target`, remote daemon, unsaved host file | Check `docker compose config` and `docker inspect Mounts`; verify Docker context. |
| Node reports `Cannot find module` | Missing bind file, wrong `working_dir`, or full-workspace mount shadowed image files | Check `pwd`, `ls`, mount config; bind-mount source selectively. |
| File exists but reports `Permission denied` | User `node` cannot read source or parent directory | Check `id`, `ls -ldn`, ACL/host mapping; grant minimal permissions. |
| Container writes file and host sees it owned by root | Service runs as root with `rw` bind mount | Configure appropriate UID/GID and permissions; avoid writing artifacts into source unnecessarily. |
| Watcher consumes high CPU | Scanning large directories or overly broad polling | Watch/bind-mount only the necessary directory, ignore generated output. |
| Host `curl localhost:3000` fails | Confusing container port `3000` with host port `8080` | Run `docker compose port api 3000` and inspect `ports`. |
| Tests call `localhost:3000` and fail | `localhost` in `tests` is not `api` | Use `http://api:3000` on the shared network. |
| API cannot resolve `db` | Services not on the same network or DB not running | Check `config`, `ps`, network inspect; verify `DB_HOST`. |
| API healthcheck reports unhealthy | DB not ready, Node not listening, or TCP failing | Check DB/API logs, healthcheck, DNS, and port 5432. |
| Changed `APP_GREETING` but response unchanged | Container's old environment was not recreated | Run `up -d api` and `exec printenv APP_GREETING`. |
| Added a package but Node cannot import it | Dependency not installed into image/volume | Update Dockerfile/lockfile, rebuild image, and recreate. |
| `docker compose up --build` does nothing to source | Service only uses `image: node:22-alpine` with no `build:` | Source bind and watcher are the lab mechanism; `build` only applies to services with a Dockerfile. |
| Changed PostgreSQL password source but new password not accepted | Existing data volume already initialized the user | Rotate password via DB rather than deleting the volume. |
| Bind mount works on Linux but doesn't sync on Desktop | Different file sharing/event delivery | Inspect mount content, check Watch/polling and Engine version. |
| Port `8080` fails to bind | Host port already in use | Change `WEB_PORT` and run `up -d api`; do not blindly publish `0.0.0.0`. |
| App works but default test fails after changing code to v2 | `EXPECTED_CODE_VERSION` is still `source-v1` | Pass the v2 expectation or intentionally update the test. |
| DB data remains after `down` | Named volume persists by design | Verify volume name; only delete when genuinely resetting the lab. |

### Three Quick Isolation Checks

**One — mount:** does `/workspace/src/server.mjs` inside the container match the file just edited on the host? If not, the watcher is not the first suspect; check bind source/path/daemon.

**Two — runtime:** if the file in the container is correct, did the Node process restart and is it reading the right file? Check `command`, `working_dir`, logs, and Node `--watch`.

**Three — communication:** if the API serves the right source but healthcheck fails, check the network and PostgreSQL. Running the app in a container does not guarantee the DB is always healthy or `db` DNS always resolves.

## 16. Practice Exercises

**Exercise 1 — Draw the boundaries.** Identify where the IDE/Git, `server.mjs`, Docker Engine, Node runtime, DB, and named volume reside in the lab. Trace the two request paths: host browser → API and `tests` container → API.

**Exercise 2 — Build the lab.** Create `compose.yaml`, `src/server.mjs`, `tests/smoke.mjs`, and the secret file correctly. Run `docker compose config -q`, `up -d --wait db api`, then read logs and call `GET /`. Note the returned Node version.

**Exercise 3 — Read-only bind mount.** Why does `./src:/workspace/src:ro` still allow a developer to edit code in the host IDE? Which command proves the mount has `RW: false`? Why should container writes to source be restricted?

**Exercise 4 — Hot reload.** Change `CODE_VERSION` from `source-v1` to `source-v2` on the host. Follow logs and HTTP responses. If the file inside the container is already v2 but the response is still v1, what do you check before rebuilding the image?

**Exercise 5 — Network testing.** Run `docker compose --profile test run --rm tests`. Why does the test use `api:3000` instead of `localhost:8080`? After updating source to v2, how do you change the test expectation with `-e`?

**Exercise 6 — Source vs. runtime.** Suppose a laptop has Node 24 while the container uses `node:22-alpine`. Which command reveals the actual runtime? Does the IDE strictly need Node 22 on the host to edit files and run Compose?

**Exercise 7 — Bind shadowing dependencies.** A Dockerfile runs `npm ci` into `/workspace/node_modules`, yet Compose bind-mounts the entire repository to `/workspace`. Why might the container lack packages? Design a way to mount only `src` or manage `node_modules` separately.

**Exercise 8 — Changing environment.** Change `APP_GREETING` in Compose without editing source code. Why might Node watch not update the value? Which command applies the change, and how do you verify with `printenv`?

**Exercise 9 — Changing host port.** Set `WEB_PORT=8081`. Compare host port, container port, and the `api` hostname on the network. Why can `tests` still use `api:3000` unchanged?

**Exercise 10 — Database and secrets.** PostgreSQL runs only on `backend`, the password is provided via `POSTGRES_PASSWORD_FILE`, and a named volume holds the data. Why doesn't the API need port 5432 published to the host? Why shouldn't passwords be put inside `server.mjs`?

**Exercise 11 — Compose Watch.** Compare bind mount + Node `--watch` with `develop.watch` `sync`/`rebuild` actions. Why shouldn't `sync` and a bind mount be configured simultaneously on the same target without a clear design?

**Exercise 12 — Permissions and cross-platform.** A service runs as user `node`, but the bind source on a Linux host is owned by root with mode `700`. What error can occur? On Docker Desktop for Windows/macOS, how might UID/GID assumptions and file events differ?

**Exercise 13 — CI and production.** Propose a workflow: edit source on host → smoke test container → build image packaging source → test image → publish release. Why shouldn't production depend on a bind mount from a laptop?

**Exercise 14 — Stale runtime troubleshooting.** `docker compose config` is valid, the mounted file is correct, yet runtime code is still stale. Write a 5-step sequence to distinguish watcher, command, `working_dir`, container ID, and image build issues.

**Exercise 15 — Persistent data.** After `docker compose down` and `up` again, PostgreSQL retains old data while source remains on the host. Is this expected? What risk does `down --volumes` pose if a project holds important data?

**Completion criteria:** you can coordinate host source with container runtimes/dependencies; verify real bind mounts and Node versions, perform hot reload at the right layer, run smoke tests over service DNS, avoid shadowing image dependencies, apply code/env/image changes separately, handle permissions and platform differences, and protect secrets and persistent data.

## Key Takeaways

**A Docker Compose development workflow should clearly separate "editing source on the host" from "running runtime and dependencies inside containers."** Bind mounts bring host files to a container path, but new files only **execute** when the program reloads or restarts; `node --watch` or Compose Watch supports fast edit loops depending on the platform. Source code does not alter the runtime version or container creation environment. When adding dependencies, editing the Dockerfile, or changing Compose configuration, rebuild or recreate appropriately; when a test container calls another service, use **the service name and internal port**, not the container's localhost. Keep databases in named volumes, keep secrets out of source code, publish only necessary ports to the host, and never carry development bind mounts or hot reload blindly into production.
