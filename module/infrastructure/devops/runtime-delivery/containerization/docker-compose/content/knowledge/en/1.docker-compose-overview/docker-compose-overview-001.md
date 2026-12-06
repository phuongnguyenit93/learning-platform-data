# What Docker Compose Is and How It Solves Multi-Container Applications

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Docker Compose Overview

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an application consisting of an API, a database, and supporting components needs a multi-container coordination mechanism.
2. Distinguish **image, container, service, project, network, volume** in Docker Compose.
3. Read and write a `compose.yaml` file declaring services, networks, storage, environment variables, secrets, and healthchecks.
4. Start, inspect, stop, and recreate a development/testing stack using `docker compose` commands.
5. Identify the root causes of common errors: wrong connection address, service not ready, port conflicts, missing environment variables, and data loss.

## 1. Why Does Running Individual Containers Separately Become Inconvenient?

A modern web application is rarely a single process. For example, an API handles HTTP requests, PostgreSQL stores data, Redis can act as a cache, and a reverse proxy receives traffic from the browser.

When using only `docker run`, operators have to remember each command with many flags: which image, which port to expose on the host, the network name, environment variables, which volume to mount, startup order, and how to check readiness. Some commands work on the author's machine but are difficult to reproduce identically on a teammate's machine or in CI.

| Problem when running individual containers | How Compose helps |
| --- | --- |
| Each component has different run commands and parameters | Declare components under `services` in a single YAML file |
| Components must be able to find each other | Create a shared network and resolve service names via internal DNS |
| Database data disappears when the container is removed | Mount a **named volume** to the data directory |
| The API starts before the database is ready | Combine `depends_on` with `healthcheck` to wait for initial readiness |
| Configuration differs across environments | Use environment variables, interpolation parameters, and environment-specific config files |
| Difficult to bring up and tear down the entire system | Use `docker compose up`, `ps`, `logs`, `exec`, `down` commands |

**Docker Compose** solves this problem by describing a **multi-container application** as a declarative configuration. You describe the desired state of the services; Docker Compose reads the configuration and creates/manages the corresponding containers, networks, and volumes through Docker Engine.

Compose is especially suitable for **development environments**, **integration testing**, demos, and some simple single-host deployments. It does not inherently provide multi-host orchestration, automatic failover across zones, or high availability guarantees like dedicated orchestration systems.

## 2. Core Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Image** | A template containing the program, libraries, and base configuration | `postgres:17-alpine` |
| **Container** | A running (or stopped) instance created from an image | PostgreSQL container created by Compose |
| **Service** | Definition of how a type of component runs; can have one or more containers | `api`, `db` |
| **Project** | A group of resources for a Compose application, keeping stacks separated | `compose-demo` |
| **Network** | Connectivity and name resolution space between containers | `backend` |
| **Volume** | Storage area independent of the container lifecycle | `pgdata` |
| **Secret** | Sensitive data provided to a container as a file path | `/run/secrets/db_password` |
| **Healthcheck** | A check verifying whether a container is serving the required functionality properly | `pg_isready`, `GET /health` |

A service can be created from an existing image using `image:` or built from source code using `build:`. Compose typically uses a `compose.yaml` file (also supports the name `compose.yml`) in the project directory.

### How Does Docker Compose Differ from Docker Engine?

Docker Engine actually creates and runs containers. Docker Compose is a tool for configuring and coordinating **multiple Docker resources** into one application. In the modern CLI, the primary syntax is **`docker compose`** (with a space); `docker-compose` refers to the legacy standalone tool commonly seen in older documentation.

### Internal Network and Published Ports

If `api` and `db` both belong to the `backend` network, the API connects to PostgreSQL using the hostname `db` and port **5432 inside the Docker network**. The name `db` is resolved by Docker without needing to know the container IP.

`localhost` inside the API container refers to **the API container itself**, not PostgreSQL. The setting `ports: ["127.0.0.1:8080:3000"]` maps port 8080 on the host machine to port 3000 of the API; it does not change the port the API must use for internal communication. The database does not need `ports` declared if only the API on the same network accesses it.

## 3. Execution Flow Illustration

The diagram below shows a two-service stack: an API serving HTTP responses and a PostgreSQL instance storing data.

~~~mermaid
flowchart LR
    U["Browser / curl"] -->|"localhost:8080"| A["Service api<br/>Node.js container :3000"]
    A -->|"DNS db, TCP 5432"| D["Service db<br/>PostgreSQL container :5432"]
    D --- V[("Named volume pgdata")]
    S["Local secret file"] -.-> A
    S -.-> D
    subgraph B["Compose network: backend"]
      A
      D
    end
~~~

- **The browser** accesses only the API through the port published on the host.
- **The API** accesses the database using the service name `db` on the shared network.
- **PostgreSQL** writes data to the `pgdata` volume, so replacing the container does not automatically delete the data.
- **The secret** is mounted as a file by Compose so the application reads it at runtime; the configuration author does not need to pass the password in the container run command.

## 4. Hands-On: Running an API + PostgreSQL Stack with Compose

The example below uses Node.js and the `pg` library to query PostgreSQL. It directly demonstrates service connectivity, waiting for database readiness, using secrets, persisting data, and checking application health.

**Prerequisites:** Docker Engine and the Docker Compose plugin are installed on the machine (Docker Desktop usually includes them). Verify with:

~~~bash
docker version
docker compose version
~~~

Create a `compose-demo` directory with the following files:

~~~text
compose-demo/
├── compose.yaml
├── Dockerfile
├── package.json
├── server.js
├── .dockerignore
└── secrets/
    └── db_password.txt
~~~

### 4.1. Declaring `compose.yaml`

~~~yaml
services:
  api:
    build:
      context: .
    ports:
      - "127.0.0.1:8080:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_USER: ${DB_USER:-app}
      DB_NAME: ${DB_NAME:-appdb}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: ${DB_USER:-app}
      POSTGRES_DB: ${DB_NAME:-appdb}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test: ['CMD-SHELL', 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Read the configuration along **service → connectivity → state**:

- `api.build.context: .` instructs Compose to build the API image from the `Dockerfile` in the current directory.
- `ports` publishes the API only on the host machine's loopback address; PostgreSQL is not published to the host.
- `DB_HOST: db` relies on service DNS inside the `backend` network.
- `${DB_USER:-app}` and `${DB_NAME:-appdb}` use **Compose interpolation**: taking the value from the shell environment or `.env` file, or falling back to the default after `:-` if unset.
- `secrets` grants both the API and database read access to the same `/run/secrets/db_password` file. PostgreSQL supports `POSTGRES_PASSWORD_FILE`; the API reads `DB_PASSWORD_FILE` directly.
- `depends_on.db.condition: service_healthy` waits for `db`'s healthcheck to report healthy **before creating/starting the API**.
- The API `healthcheck` sends a request to `/health` and succeeds only when the API can query the database.
- `pgdata:/var/lib/postgresql/data` persists PostgreSQL data in a named volume. The left side is the volume name; the right side is the path inside the container.
- `restart: unless-stopped` handles cases where the container process exits; **an unhealthy healthcheck status does not automatically cause Docker to restart the container**.

### 4.2. Building the Image and API Source Code

`Dockerfile`:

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

`package.json`:

~~~json
{
  "name": "compose-demo-api",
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

`server.js`:

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const { Pool } = require('pg');

const pool = new Pool({
  host: process.env.DB_HOST || 'db',
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER || 'app',
  database: process.env.DB_NAME || 'appdb',
  password: fs.readFileSync(process.env.DB_PASSWORD_FILE, 'utf8').trim(),
  connectionTimeoutMillis: 2000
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
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify({
        service: 'api',
        db_time: result.rows[0].db_time
      }));
      return;
    }

    res.writeHead(404);
    res.end('Not found');
  } catch (error) {
    console.error('Database request failed:', error.message);
    res.writeHead(503);
    res.end('Database unavailable');
  }
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});

process.on('SIGTERM', () => {
  server.close(() => {
    pool.end().then(() => process.exit(0)).catch(() => process.exit(1));
  });
});
~~~

`.dockerignore`:

~~~text
node_modules
.git
.env
secrets
~~~

The `.dockerignore` file prevents unnecessary data—especially the secrets directory—from being sent into the **build context**. The Dockerfile installs dependencies during the build so the host machine does not need Node.js installed.

**Create the secret for the demo environment.** On Bash (Linux/macOS or compatible environments):

~~~bash
mkdir -p secrets
printf 'dev-only-change-me' > secrets/db_password.txt
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'dev-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

The password here is only for local hands-on practice. Add `secrets/` to `.gitignore` in real projects and use a managed secret provisioning mechanism appropriate for your deployment environment. **A Compose secret backed by a local file does not automatically encrypt the source file.**

### 4.3. Validating and Starting the Stack

Run these commands from the `compose-demo` directory:

~~~bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs -f api
~~~

- `config --quiet` checks whether the Compose configuration can be parsed; it does not prove that the application runs correctly.
- `up --build -d` builds the API image if needed, creates the resources, and runs the stack in detached (background) mode.
- `ps` displays containers, published ports, status, and health information.
- `logs -f api` follows the API logs; pressing Ctrl+C only stops following logs and does not stop the container.

Open `http://localhost:8080/` in a browser or use:

~~~bash
curl http://localhost:8080/
curl http://localhost:8080/health
~~~

A sample response from `/` looks like:

~~~json
{
  "service": "api",
  "db_time": "2026-11-30T09:00:00.000Z"
}
~~~

The `db_time` value is the timestamp returned from PostgreSQL, so it differs on each request. The `/health` endpoint returns `ok` when the database connection succeeds.

### 4.4. Inspecting from Inside the Containers

~~~bash
docker compose exec api node -e "console.log(process.env.DB_HOST)"
docker compose exec db pg_isready -U app -d appdb
docker compose logs --tail=50 db
~~~

The first command prints `db`, confirming that the API uses the service name as the hostname. The second command checks whether PostgreSQL is accepting connections inside the DB container; if you changed `DB_USER`/`DB_NAME`, substitute `app`/`appdb` accordingly.

### 4.5. Verifying Data Persistence

Create a table and insert data directly via PostgreSQL:

~~~bash
docker compose exec db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS demo (id integer PRIMARY KEY, note text);"
docker compose exec db psql -U app -d appdb -c "INSERT INTO demo (id, note) VALUES (1, 'persisted') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
docker compose down
docker compose up -d
docker compose exec db psql -U app -d appdb -c "SELECT * FROM demo;"
~~~

After `down` and `up`, the row `(1, persisted)` is still present because `pgdata` was preserved. Here `down` removes containers and networks created by the project, **without removing named volumes by default**.

**Caution:** `docker compose down -v` also removes the project's named volumes. Use this command only when you genuinely want to delete lab data; never run it against a database you need to keep.

## 5. How Does Compose Handle Dependencies?

There are three levels to distinguish:

1. **Container created/started:** Short-form `depends_on` only establishes ordering and does not guarantee that the dependency is already accepting connections.
2. **Service initially ready:** `depends_on` with `condition: service_healthy` waits for the healthcheck to succeed before Compose creates/starts the dependent service.
3. **Service remains operational after startup:** The database can lose connectivity at any time due to restarts or network errors. The application must handle timeouts, proper reconnect/retry logic, and business errors; `depends_on` does not replace those mechanisms.

A healthcheck must reflect **actual ability to serve traffic**. For example, an HTTP check that always returns 200 is insufficient if the API depends on the database to process requests. In the demo, `/health` executes `SELECT 1`, so when the database is unreachable, the endpoint returns 503. In larger systems, **liveness** (the process is alive) is often separated from **readiness** (it can accept requests) to avoid restarting a process due to transient dependency failures.

Compose also does not automatically create schemas, run migrations, or roll back databases. Those steps must be managed separately via scripts, jobs, or pipelines.

## 6. Environment Variables, Secrets, Networks, and Volumes: Boundaries to Remember

### 6.1. `.env` Is Not the Same as `environment`

A `.env` file next to `compose.yaml` may contain:

~~~dotenv
DB_USER=app
DB_NAME=appdb
~~~

Compose uses these values to substitute expressions like `${DB_USER:-app}` when reading the YAML. Only variables declared in `environment` (or `env_file`) are injected into the process environment inside the container. Having a variable appear in `.env` **does not mean** every container automatically receives that variable.

`env_file` is a convenient way to pass many variables into a container, but it is also **not a secure secret store**. In this lesson, the password is read from a secret file rather than passed directly via `environment`.

### 6.2. Volumes vs. Bind Mounts

- **Named volume** (`pgdata:/var/lib/postgresql/data`): Docker manages the storage location, suitable for database data that must survive container recreation.
- **Bind mount** (`./src:/app/src`): Maps a specific directory on the host machine into the container, convenient for development and hot reload.
- **Data inside the container filesystem**: Can be lost when the container is removed; important data should not be placed there.

Volumes keep data persistent across container replacements on **the same Docker environment**, but they do not automatically sync to other machines and **do not replace backups**.

### 6.3. Networks Are Not Port Publishing

Services on the same Compose network can usually call each other by service name even without `ports`. `ports` is only needed when accepting connections **from outside that container/network**, such as from the host machine. Avoiding publishing database ports reduces unnecessary exposure.

If an application has multiple component tiers, you can declare separate networks such as `frontend` and `backend`, and attach each service only to the networks it needs. Internal networks should not be treated as a complete authorization mechanism; authentication, secret management, and connection controls are still required at the appropriate layers.

### 6.4. How Reproducible Is a Stack?

A YAML file captures **how services are wired together**, not every frozen dependency automatically. To get consistent results between local machines and CI:

- Commit `compose.yaml`, the Dockerfile, source code, and **dependency lockfiles** to Git; do not commit real secrets.
- Use specific image versions; for strict reproducibility, pin image digests as well.
- Separate configurations per environment and inspect the interpolated values from Compose before running.
- Use distinct project names (for example, `docker compose -p integration_123 ...`) so test runs do not share containers, networks, and project-scoped named volumes.
- Design seed data, migrations, and test data cleanup explicitly. Reusing an old volume can cause test results to depend on leftover state from a previous run.

In the minimal example, the Dockerfile runs `npm install`, so transitive dependencies can still change on rebuilds. In real pipelines, generate and commit `package-lock.json` and replace the install step with `npm ci --omit=dev` to reduce drift across builds.

## 7. Common Compose Commands

| Command | When to use |
| --- | --- |
| `docker compose config` | View the merged/interpolated configuration; note that output may expose sensitive config values |
| `docker compose up -d --build` | Bring up or update the stack in detached mode |
| `docker compose ps` | Inspect services and container status |
| `docker compose logs -f --tail=100 api` | Follow the latest 100 log lines of the API |
| `docker compose exec api sh` | Open a shell inside the running API container |
| `docker compose run --rm api ...` | Run a one-off command in a new container using the service configuration |
| `docker compose restart api` | Restart the API container |
| `docker compose stop` / `start` | Stop / restart existing containers |
| `docker compose down` | Tear down containers and networks of the stack, preserving named volumes by default |
| `docker compose down -v` | Tear down the stack and **also delete named volumes**, losing the data inside them |

When using multiple Compose files, you can specify the order with `-f compose.yaml -f compose.dev.yaml`; later files override or supplement earlier configuration according to Compose merge rules. Always verify the final result with `docker compose config`.

## 8. Troubleshooting Common Issues

| Symptom | Likely cause to check | How to check / resolve |
| --- | --- | --- |
| `port is already allocated` | Host port 8080 is already in use | Check which process occupies the port or change the left side in `ports`, e.g., `127.0.0.1:8081:3000` |
| API cannot connect to DB | Using `localhost` instead of `db`; wrong service name, port, or network | Check `DB_HOST`, `networks` list, API/DB logs, and `docker compose ps` |
| DB container is running but API errors | PostgreSQL is still initializing or healthcheck has not passed | Check `docker compose logs db` and `docker compose ps`; ensure `depends_on.condition: service_healthy` |
| `password authentication failed` | Password mismatch; database volume was initialized with an old password | Check the secret and initialization info. Changing `POSTGRES_PASSWORD_FILE` after DB initialization **does not automatically update existing role passwords** |
| Environment variable lacks expected value | Confusing YAML interpolation variables with container environment variables | Inspect `docker compose config` and `docker compose exec api env`; avoid exposing sensitive values |
| Changed image but DB data did not change | Named volume still holds previous state | Determine whether migrations or a test data reset are needed; do not hastily delete the volume |
| Edited source code but API did not change | Image was built from old code | Run `docker compose up -d --build`; consider bind mounts and watch mode during development |
| API reports `unhealthy` but container keeps running | Healthcheck failed; unhealthy status does not trigger an automatic container restart | Call the health endpoint, inspect logs and dependencies; adjust the check or fix the root cause |

**Short diagnostic workflow:** start with `docker compose config --quiet`, then `docker compose ps`, `docker compose logs --tail=100 <service>`, and finally `docker compose exec <service> ...` to inspect inside the container. This helps pinpoint whether the fault lies in configuration, startup, networking, or application logic.

## 9. Self-Check Questions and Practice Exercises

1. If the API runs in a container and the database belongs to the `db` service, why is the connection string `localhost:5432` usually wrong? State the correct hostname.
2. Why does `depends_on` not guarantee that an application will never encounter connection errors after startup?
3. What happens to PostgreSQL data when running `docker compose down`? What changes if you add `-v`?
4. Change the published API port from 8080 to 8081 **without changing the port inside the container**, then call the `/health` endpoint to verify.
5. Intentionally stop the `db` service in the demo environment and observe the HTTP 503 from the API; restart `db` and verify recovery. Explain why the application still needs error handling even with a healthcheck configured.

**Completion criteria:** you can explain the role of each service, run `docker compose up -d --build`, access the API from the host machine, explain how the API connects to the DB via service name, verify that data persists across `down`/`up`, and know when you must never use `down -v`.

## Conclusion

Docker Compose turns scattered container startup commands into a **shared, versionable, and reusable description** for an entire stack. Its core value is not just starting multiple containers with one command, but also describing **relationships between services, internal networking, persistent data, configuration, and readiness conditions**. Using these mechanisms properly makes development and integration testing environments more consistent while providing a foundation for systematic troubleshooting.
