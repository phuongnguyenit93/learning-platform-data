# Lab Building a Compose Stack with Healthchecks and Dependency Retries

In this lab, learners build a stack consisting of a Node.js API and PostgreSQL using Docker Compose. Compose checks PostgreSQL's health status before starting the API; the application implements retries when the dependency is not yet ready and reconnects when the database restarts while the system is running.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package applications through images, connect services via networks, persist data using volumes, and manage deployment lifecycles. This lab integrates those concepts with healthchecks, timeouts, exponential backoff, jitter, and self-recovery capabilities.

## 1. Objectives and Architecture

After completing this lab, learners can orchestrate multiple services with Compose, use service names as hostnames, persist database state using a named volume, configure healthchecks, implement bounded retries with a deadline, and verify reconnection after a dependency restarts.

The stack includes:

- **`db`:** PostgreSQL 16, `db_data` volume, and a `pg_isready` healthcheck.
- **`api`:** Node.js API connecting to hostname `db` on port 5432, with a healthcheck calling `/ready`.

~~~mermaid
flowchart TD
    C[Client host] -->|127.0.0.1:8080| A[API container]
    A -->|db:5432 over Compose network| D[PostgreSQL container]
    D --> V[(db_data volume)]
    A --> H[Healthcheck /ready]
    D --> P[Healthcheck pg_isready]
~~~

Compose creates a default network for the project. Both containers resolve the service name `db` via internal DNS. Host clients access only the API; the database publishes no ports to the host.

The API exposes three endpoints:

| Endpoint | Result |
|---|---|
| `/live` | HTTP process is responsive |
| `/ready` | HTTP 200 when API is connected to DB; HTTP 503 when not ready |
| `/db-time` | Queries `SELECT NOW()` and returns the timestamp from the database |

## 2. Preparing the Directory

Create a working directory:

~~~text
compose-health-retry-lab/
├── compose.yaml
├── Dockerfile
├── package.json
└── server.js
~~~

Check Docker Engine and the Compose plugin:

~~~bash
docker version
docker compose version
docker info
~~~

The Docker daemon must be running. Commands in this lesson use Docker Compose v2.

Create `package.json`:

~~~json
{
  "name": "compose-health-retry-lab",
  "version": "1.0.0",
  "private": true,
  "description": "Compose dependency healthcheck and retry lab",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "pg": "8.13.1"
  }
}
~~~

The `pg` package is the PostgreSQL client for Node.js. The version is pinned directly for more consistent lab results. In real projects, generate and commit `package-lock.json` and use `npm ci` to lock the entire dependency tree.

## 3. Writing the Node.js Application

Create `server.js`:

~~~javascript
const http = require("node:http");
const { Pool } = require("pg");

const HOST = process.env.HOST || "0.0.0.0";
const PORT = Number(process.env.PORT || 8080);

const pool = new Pool({
  host: process.env.DB_HOST || "db",
  port: Number(process.env.DB_PORT || 5432),
  database: process.env.DB_NAME || "appdb",
  user: process.env.DB_USER || "app",
  password: process.env.DB_PASSWORD || "lab-only-password",
  max: 5,
  connectionTimeoutMillis: 2000,
  idleTimeoutMillis: 30000
});

const transientPgCodes = new Set(["57P01", "57P02", "57P03", "53300"]);
const networkCodes = new Set([
  "ECONNREFUSED", "ETIMEDOUT", "ECONNRESET",
  "EHOSTUNREACH", "ENETUNREACH"
]);

let ready = false;
let shuttingDown = false;
let reconnectPromise = null;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isTransient(error) {
  const code = error && error.code;
  if (typeof code !== "string") return false;
  return code.startsWith("08") ||
    transientPgCodes.has(code) ||
    networkCodes.has(code);
}

function backoffDelay(attempt) {
  const ceiling = Math.min(5000, 250 * (2 ** Math.min(attempt, 5)));
  return Math.floor(Math.random() * ceiling);
}

async function probeDatabase() {
  const client = await pool.connect();
  try {
    await client.query("SELECT 1");
  } finally {
    client.release();
  }
}

async function waitForDatabase() {
  const timeoutMs = Number(process.env.STARTUP_TIMEOUT_MS || 60000);
  const deadline = Date.now() + timeoutMs;
  let attempt = 0;
  let lastError;

  while (!shuttingDown) {
    try {
      await probeDatabase();
      ready = true;
      console.log("database connection ready");
      return;
    } catch (error) {
      lastError = error;
      if (!isTransient(error)) throw error;
      const remaining = deadline - Date.now();
      if (remaining <= 0) break;

      const delay = Math.min(backoffDelay(attempt), remaining);
      attempt += 1;
      console.warn(
        "database unavailable; startup retry " + attempt +
        " in " + delay + "ms (" + (error.code || error.name) + ")"
      );
      await sleep(delay);
    }
  }

  throw new Error(
    "database did not become ready within " + timeoutMs +
    "ms; last error=" + (lastError?.code || lastError?.name || "unknown")
  );
}

function reconnectDatabase() {
  if (shuttingDown) return Promise.resolve();
  if (reconnectPromise) return reconnectPromise;

  reconnectPromise = (async () => {
    let attempt = 0;
    while (!shuttingDown) {
      try {
        await probeDatabase();
        ready = true;
        console.log("database connection restored");
        return;
      } catch (error) {
        ready = false;
        if (!isTransient(error)) {
          console.error(
            "database reconnect stopped for non-transient error (" +
            (error.code || error.name) + ")"
          );
          return;
        }

        const delay = backoffDelay(attempt);
        attempt += 1;
        console.warn(
          "database unavailable; reconnect attempt " + attempt +
          " in " + delay + "ms (" + (error.code || error.name) + ")"
        );
        await sleep(delay);
      }
    }
  })().finally(() => {
    reconnectPromise = null;
  });

  return reconnectPromise;
}

pool.on("error", (error) => {
  ready = false;
  console.error("idle database client error (" + (error.code || error.name) + ")");
  void reconnectDatabase();
});

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function handleRequest(req, res) {
  if (req.url === "/live") {
    return send(res, 200, { status: "alive" });
  }

  if (req.url === "/ready") {
    return ready
      ? send(res, 200, { status: "ready" })
      : send(res, 503, { status: "not-ready" });
  }

  if (req.url === "/db-time") {
    if (!ready) {
      void reconnectDatabase();
      return send(res, 503, { error: "database is not ready" });
    }

    try {
      const result = await pool.query("SELECT NOW() AS database_time");
      return send(res, 200, { databaseTime: result.rows[0].database_time });
    } catch (error) {
      ready = false;
      console.error("database query failed (" + (error.code || error.name) + ")");
      void reconnectDatabase();
      return send(res, 503, { error: "database temporarily unavailable" });
    }
  }

  return send(res, 404, { error: "not found" });
}

const server = http.createServer((req, res) => {
  void handleRequest(req, res).catch((error) => {
    console.error("request handler failed (" + error.name + ")");
    if (!res.headersSent) send(res, 500, { error: "internal error" });
    else res.destroy();
  });
});

async function shutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  ready = false;
  console.log("received " + signal + "; stopping HTTP server");

  const forceExit = setTimeout(() => process.exit(1), 25000);
  forceExit.unref();

  server.close(async () => {
    await pool.end();
    clearTimeout(forceExit);
    process.exit(0);
  });
}

process.once("SIGTERM", () => void shutdown("SIGTERM"));
process.once("SIGINT", () => void shutdown("SIGINT"));

async function main() {
  try {
    await waitForDatabase();
    server.listen(PORT, HOST, () => {
      console.log("API listening on " + HOST + ":" + PORT);
    });
  } catch (error) {
    await pool.end().catch(() => {});
    throw error;
  }
}

main().catch((error) => {
  console.error("startup failed: " + error.message);
  process.exitCode = 1;
});
~~~

Key points to note:

- `connectionTimeoutMillis` bounds the time spent establishing a connection.
- `waitForDatabase` enforces a total 60-second deadline rather than waiting indefinitely.
- `isTransient` retries only recognized transient connection/startup errors. Authentication or configuration errors must fail cleanly instead of retrying blindly.
- `backoffDelay` raises the wait ceiling and adds random jitter to reduce simultaneous connection storms across multiple replicas.
- `reconnectDatabase` ensures only one reconnect loop runs at a time.
- `/ready` reflects database connectivity; `/live` reflects only the HTTP process.
- When a query fails, the API returns 503, marks itself not ready, and begins reconnecting.
- `SIGTERM`/`SIGINT` triggers stopping new request acceptance and closing the pool before exiting.

This is illustrative lab code. Production applications need comprehensive driver-level error classification, retry budgets, idempotency handling for requests with side effects, and proper telemetry.

## 4. Creating the Dockerfile

Create `Dockerfile`:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY --chown=node:node server.js ./

ENV HOST=0.0.0.0
ENV PORT=8080

USER node

EXPOSE 8080

CMD ["node", "server.js"]
~~~

The image contains only the Node.js runtime, the `pg` package, and the application code. The process runs as user `node`, not root. Port 8080 is declared inside the container; publishing to the host is configured in Compose.

## 5. Writing the Compose File

Create `compose.yaml`:

~~~yaml
name: compose-health-retry-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    restart: unless-stopped

  api:
    build: .
    environment:
      HOST: "0.0.0.0"
      PORT: "8080"
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
      STARTUP_TIMEOUT_MS: "60000"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: on-failure:5
    stop_grace_period: 30s
    init: true

volumes:
  db_data:
~~~

Explanation:

| Setting | Role |
|---|---|
| `depends_on` + `service_healthy` | Compose waits for DB healthcheck to pass before creating/starting API in normal `up` flows |
| `pg_isready` | Checks whether PostgreSQL is accepting connections |
| `STARTUP_TIMEOUT_MS` | Bounds total time the API waits for DB at startup |
| `restart: on-failure:5` | Allows Docker to restart the API process up to 5 times on non-zero exit |
| API healthcheck | Checks readiness endpoint from inside the container |
| `127.0.0.1:8080:8080` | Publishes API only on host loopback for the local lab |
| `db_data` | Preserves PostgreSQL data across container lifecycles |

The API healthcheck uses `fetch`, built into Node.js 22, avoiding the need to install `curl`. If switching to another runtime image, verify the healthcheck tool exists inside that image.

The default password is strictly for the local lab. You can override it via the `POSTGRES_PASSWORD` environment variable. Never commit real passwords to repositories; production environments should use a secret manager or platform-supported secrets mechanism.

## 6. Validating Configuration and Starting

Compose resolves environment variables and validates YAML structure:

~~~bash
docker compose config
~~~

Verify both `db`/`api` services, the `service_healthy` condition, healthchecks, port publishing, and the `db_data` named volume.

Build the API image and start the stack:

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 db api
~~~

Expected results:

- `db` transitions to `healthy`.
- API logs `database connection ready`.
- API logs `API listening on 0.0.0.0:8080`.
- `api` transitions to `healthy`.

Health status may take a few probe intervals to move from `starting` to `healthy`. Do not treat `starting` right after container creation as a failure.

## 7. Testing Endpoints

On Linux/macOS:

~~~bash
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/db-time
~~~

On Windows PowerShell, use `curl.exe` to avoid the PowerShell alias:

~~~powershell
curl.exe -i http://127.0.0.1:8080/live
curl.exe -i http://127.0.0.1:8080/ready
curl.exe -i http://127.0.0.1:8080/db-time
~~~

Expected results:

- `/live` returns 200 with status `alive`.
- `/ready` returns 200 with status `ready`.
- `/db-time` returns 200 with a timestamp from PostgreSQL.

The database publishes no ports to the host. The API reaches the database using hostname `db` and internal port `5432` across the Compose network.

## 8. Observing Health Status

Check status:

~~~bash
docker compose ps
~~~

View detailed health status:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  "$(docker compose ps -q db)"
~~~

For the API:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  "$(docker compose ps -q api)"
~~~

The command substitution examples above use Bash/POSIX shell syntax. In PowerShell, capture the ID first:

~~~powershell
$dbId = docker compose ps -q db
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' $dbId
~~~

View healthcheck logs:

~~~bash
docker inspect \
  --format '{{json .State.Health.Log}}' \
  "$(docker compose ps -q api)"
~~~

If the API is `unhealthy`, check application logs, DB health, DNS/service names, credentials, and timeouts before changing settings.

## 9. Testing Startup Dependency Retry

In normal flows, Compose waits for the DB to become healthy via `depends_on`. To observe the application's retry behavior, intentionally bypass starting the dependency in one lab run.

Stop API and DB:

~~~bash
docker compose stop api db
~~~

Recreate the API without automatically starting the DB:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

`--no-deps` is used solely to simulate an unready dependency. The API attempts to connect to PostgreSQL, receives transient connection errors, and logs retries with increasing backoff and jitter.

Watch logs:

~~~bash
docker compose logs -f api
~~~

In another terminal, start the DB before the 60-second startup deadline expires:

~~~bash
docker compose start db
~~~

Once PostgreSQL becomes ready, the API's retry loop succeeds and the API begins listening. Verify:

~~~bash
docker compose ps
curl -i http://127.0.0.1:8080/ready
~~~

If the DB stays stopped past 60 seconds, the API exits with a startup deadline error. The `on-failure:5` restart policy allows Docker to retry launching the process, though permanent configuration errors such as a wrong password must be fixed rather than relying on restarts.

## 10. Testing Compose Healthcheck Dependency

Restart the stack through the normal workflow:

~~~bash
docker compose down
docker compose up --build -d
~~~

Observe the sequence:

1. Compose creates the DB container.
2. The DB healthcheck runs `pg_isready` on its interval.
3. DB reaches `healthy`.
4. Only then does Compose start the API.
5. The API verifies its own connection and opens the HTTP listener.
6. The API healthcheck calls `/ready`.

`depends_on` with `service_healthy` orchestrates Compose startup only. It does not continuously monitor and restart the API whenever the DB loses connectivity later. Applications still require runtime reconnection.

## 11. Testing Runtime Reconnection When DB Restarts

Ensure both services are `healthy`. Then restart only the DB:

~~~bash
docker compose restart db
~~~

Immediately while the DB is restarting, call the query endpoint:

~~~bash
curl -i http://127.0.0.1:8080/db-time
~~~

The request may receive HTTP 503 because existing sockets closed or the DB is not yet accepting connections. The API sets `ready=false`, enters its reconnect loop, and the `/ready` healthcheck returns 503 during recovery.

Monitor:

~~~bash
docker compose logs --since=2m api db
docker compose ps
~~~

Once PostgreSQL is back up:

~~~bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/db-time
~~~

The expected result is that the API automatically restores connectivity and returns 200 without recreating the API container. Recovery time depends on PostgreSQL restart duration, connection timeout, and backoff.

## 12. Testing That Configuration Errors Are Not Retried Like Network Errors

Retries are appropriate only for transient failures. Try setting an incorrect API password in the Compose file:

~~~yaml
DB_PASSWORD: wrong-lab-password
~~~

Recreate the API:

~~~bash
docker compose up -d --force-recreate api
docker compose logs --tail=100 api
~~~

PostgreSQL rejects authentication. Because this error is outside the transient error class allowed for retry in the lab code, the API exits with a startup error rather than waiting 60 seconds.

Restore the correct password and recreate the API. Note that the PostgreSQL image uses `POSTGRES_PASSWORD` only when initializing an empty data directory. Changing environment variables after the volume has already been initialized does not update the password of an existing database role. In an already initialized lab, reset the password via SQL or use a new volume if old data can be discarded.

## 13. Distinguishing Liveness and Readiness

When the DB is down, the API process can still respond over HTTP:

~~~bash
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/ready
~~~

Expected results:

| Endpoint | When DB Loses Connectivity |
|---|---|
| `/live` | 200, HTTP process is still alive |
| `/ready` | 503, API cannot yet handle DB-dependent requests |
| `/db-time` | 503 until DB reconnects |

This distinction avoids restarting a process solely because a dependency temporarily lost connectivity. Docker Engine tracks health status but does not automatically apply all routing or restart behaviors when readiness changes.

## 14. Testing a Shorter Startup Timeout

In `compose.yaml`, lower the value:

~~~yaml
STARTUP_TIMEOUT_MS: "10000"
~~~

Stop the DB, then recreate the API using `--no-deps`. The application waits at most about 10 seconds for the startup connection. Once the deadline expires, the process exits with an error.

Restore `60000` after the experiment. Timeouts should be long enough for normal initialization yet finite so pipelines can detect dependencies that fail to become ready.

Do not pick timeouts solely from a single run on a personal machine. Production environments need startup duration measurements and budgets aligned with SLOs and dependency recovery times.

## 15. Testing Graceful Shutdown

Compose sends `SIGTERM` when stopping a container, then waits for `stop_grace_period` before forcing process termination if necessary.

Test:

~~~bash
docker compose stop api
docker compose logs --tail=30 api
~~~

Expected logs include `received SIGTERM; stopping HTTP server`. The API stops accepting new requests, waits for the server to close, and calls `pool.end()` to release connections.

Start again:

~~~bash
docker compose start api
~~~

The application reruns its startup check, establishes a new pool, and returns to `healthy` once the DB is ready.

## 16. Preserving PostgreSQL Data

Data resides in the `db_data` named volume rather than the DB container's writable layer. Inspect the volume:

~~~bash
docker volume ls
docker volume inspect compose-health-retry-lab_db_data
~~~

The actual volume name created by Compose derives from the project name and volume key; check `docker volume ls` if the project name was customized.

Stop the stack while keeping the volume:

~~~bash
docker compose down
~~~

`docker compose down` preserves named volumes by default. Do not pass `-v` if you want to keep PostgreSQL data.

Start again:

~~~bash
docker compose up -d
~~~

The database reuses the volume and previously written data. Remove the volume in the lab environment only after confirming data is no longer needed:

~~~bash
docker compose down -v
~~~

The final command deletes the project's named volume and wipes lab data. Never run it in environments holding data you need to keep.

## 17. Collecting Evidence After the Lab

Save outputs after each stage:

~~~bash
docker compose ps
docker compose logs --since=10m api db
docker compose config
docker network ls
docker volume ls
~~~

You can record in your lab report:

| Phase | Required Evidence |
|---|---|
| Normal startup | DB and API `healthy`; endpoints return 200 |
| Startup retry | Logs showing attempts, delays, and DB recovery point |
| Runtime DB restart | API temporarily returns 503 then returns to 200 |
| Permanent error | Incorrect authentication is not retried like a network error |
| Readiness/liveness | `/live` and `/ready` produce different responses when DB is down |
| Graceful shutdown | `SIGTERM` logged and pool closed |
| Volume persistence | Data still exists after `compose down` and `up` |

Never include passwords or connection strings containing secrets in shared reports or logs.

## 18. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| API does not start | DB not yet healthy or wrong credentials | `docker compose ps`, DB and API logs |
| DB healthcheck `unhealthy` | Wrong user/database or PostgreSQL startup incomplete | `pg_isready`, health log, and environment variables |
| API reports `ECONNREFUSED` | DB not listening or wrong hostname/port | `DB_HOST=db`, `DB_PORT=5432`, DB health |
| API reports `authentication failed` | User/password does not match initialized database | Check roles and volume state |
| `/live` 200 but `/ready` 503 | Process alive but DB not connected | API reconnect logs and DB status |
| API does not auto-reconnect | Error not classified as transient or pool not opening new connections | Log error codes and `isTransient` function |
| Compose does not wait for DB healthy | `depends_on` missing `condition: service_healthy` or running a different file | `docker compose config` |
| API healthcheck fails | Wrong endpoint or Node process unresponsive | Inspect health log and API logs |
| Port 8080 already in use | Host port conflict | Change host port, e.g., `127.0.0.1:8081:8080` |
| Data lost after cleanup | Volume deleted via `down -v` or prune | Check volume inventory and executed commands |

When troubleshooting, inspect in order: Compose config, container status, healthcheck logs, application logs, DNS/network, credentials, and volumes. Avoid changing multiple configurations at once because doing so makes root cause identification difficult.

## 19. Self-Assessment Questions

1. Why is PostgreSQL's `running` state alone insufficient for the API to begin accepting requests?
2. How does short-syntax `depends_on` differ from `condition: service_healthy`?
3. What does a DB healthcheck verify, and what does it not guarantee?
4. Why does the API still need a startup deadline even though Compose waits for the DB to become healthy?
5. What problems do exponential backoff and jitter solve?
6. Why should an incorrect password error not be retried like `ECONNREFUSED`?
7. When the database restarts at runtime, what must the API do with its connection pool?
8. How do `/live` and `/ready` differ?
9. Why does `docker compose down` preserve volumes while `docker compose down -v` deletes them?
10. Does a restart policy automatically restart a container solely because its health status turns `unhealthy`?

## 20. Lab Completion Criteria

- [ ] `docker compose config` succeeds.
- [ ] Stack contains two services: API and PostgreSQL.
- [ ] Database uses a named volume.
- [ ] Database healthcheck transitions to `healthy`.
- [ ] Compose waits for DB `healthy` before starting API in normal flows.
- [ ] API connects to DB via service name `db`.
- [ ] `/live`, `/ready`, and `/db-time` return expected results.
- [ ] Startup retry implements deadline, backoff, and jitter.
- [ ] Runtime DB restart switches readiness to 503 and then recovers.
- [ ] Authentication error is not retried like a transient network error.
- [ ] API handles `SIGTERM` and closes the pool.
- [ ] Data persists across `docker compose down` and `docker compose up`.
- [ ] Learner explains the roles and limits of healthchecks, `depends_on`, and restart policies.

## 21. Cleaning Up the Stack After Completion

Stop and remove Compose-managed containers and networks:

~~~bash
docker compose down
~~~

The `db_data` named volume is preserved so you can rerun the lab. To delete all lab data after confirming it is no longer needed:

~~~bash
docker compose down -v
~~~

Verify resources:

~~~bash
docker compose ps -a
docker network ls
docker volume ls
~~~

Delete the lab volume only when certain the data is no longer needed. Never run `docker system prune --volumes` on a shared Docker host to clean up a single lab.

## 22. Key Takeaways

- Compose `depends_on` with `service_healthy` coordinates startup based on a dependency's healthcheck.
- Healthchecks are periodic probes; `healthy` status does not guarantee every business query will succeed.
- Applications still require timeouts and retries because dependencies can fail after startup.
- Transient error retries should use a deadline, exponential backoff, and jitter.
- Authentication/configuration errors must fail fast and be fixed at the root cause.
- Runtime reconnection must discard broken connections and establish new ones.
- Readiness reflects ability to serve requests; liveness reflects whether the process still responds.
- Restart policies handle process exits, not healthcheck failures or reconnection.
- Compose service names are more stable than hardcoding container IPs.
- Named volumes persist data across container lifecycles; `down -v` deletes volumes.

The lab is complete when the learner can observe the full dependency lifecycle: Compose waits for the database to become ready, the API automatically retries while connections are not yet succeeding, readiness reflects connection state, and the application automatically reconnects after a database restart. This evidence shows how healthchecks, startup dependencies, and runtime retries work together as coordinated layers for controlled stack recovery.
