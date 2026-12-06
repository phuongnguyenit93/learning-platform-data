# Docker Compose Overview

## Prerequisites and Hands-On Compose Roadmap

Docker Compose is a tool for declaring and operating **multi-container applications** using a YAML configuration file. Instead of running individual `docker run` commands to create the app, database, network, and volume, you describe components as **services** and then use `docker compose` to create and manage the entire stack.

In the **DEVOPS_DOCKER_COMPOSE** module, the goal goes beyond running a single `compose.yaml` file. Learners need to know how to reproduce development or integration testing environments, organize services–networks–volumes, pass environment variables, wait for service readiness using healthchecks, manage secrets and persistent data, and diagnose runtime failures.

This lesson clarifies the prerequisite knowledge and tools to prepare, proposes a learning path, and provides an end-to-end foundational hands-on lab. The example stack comprises a **Python API** and **PostgreSQL**: the API connects to the database over Compose's internal network; PostgreSQL stores data in a named volume; both use healthchecks; and the password is passed via a file-based secret.

### 1. Prerequisite Knowledge Before Starting

| Knowledge Area | How Deep Should You Understand It? | Connection to Compose |
|---|---|---|
| Containers and images | An image is a template; a container is a process running from an image | `image`, `build`, container lifecycle |
| Dockerfile | Know `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD` | Compose can build service images |
| Network ports and addresses | Distinguish container port, host port, and `localhost` | `ports`, service-to-service communication |
| Filesystems | Understand that data in a container's writable layer can be lost when replaced | `volumes`, bind mounts, persistent data |
| YAML | Know space-based indentation, mappings, lists, and strings | `compose.yaml` structure depends strictly on valid YAML |
| Environment variables | Know variable names, values, process scope, and `.env` files | Separating configuration from images |
| Terminal | Run commands, change directories, read exit codes and logs | Inspecting, starting, stopping, and debugging stacks |

Beginners do not need to master Kubernetes or write complex applications. However, you should practice running a single container first: run `docker run --rm hello-world`, inspect the output, and be able to explain what the Docker client asked Docker Engine to do.

### 2. Machine Setup and Environment Verification

Choose one of the two Docker installation options suited to your operating system:

- **Windows/macOS:** Docker Desktop, with **Linux containers** mode enabled. On Windows, use the WSL 2 backend when supported and enable the required virtualization features.
- **Linux:** Docker Engine and the **Docker Compose plugin** (Compose v2). This guide uses the `docker compose` command with a space, not the legacy `docker-compose` v1 CLI.

You need Internet access for initial image and package downloads, an editor supporting UTF-8/YAML, a writable project directory, and TCP port **8000** free of other processes. For the two-service lab, allocate a few GB of free disk space and roughly 4 GB or more of available RAM; lower-spec machines can still run it, though image builds and database initialization will be slower. These resource figures are lab recommendations, not fixed technical requirements of Compose.

Open a terminal and verify:

```bash
docker version
docker compose version
docker info
docker run --rm hello-world
```

**Expected:** `docker version` prints both client and server details; `docker compose version` reports Compose v2; `docker info` connects to the Docker daemon; and `hello-world` runs cleanly and removes its container upon exit.

If you see `Cannot connect to the Docker daemon`, check that Docker Desktop/the daemon is running and check your active Docker context before editing YAML. If `docker compose` is unrecognized, install or update the **Compose plugin**. Failures to pull images usually point to network, registry, or proxy settings; socket permission errors on Linux relate to Docker Engine access permissions. Never fix permission errors by blindly granting broad system-wide permissions.

### 3. The Right Mindset Before Writing `compose.yaml`

Compose describes the **desired state** of an application within a project. Core elements play distinct roles:

| Element | Role | Question to Ask |
|---|---|---|
| `services` | Defines containers to run, image/build, commands, configuration | What processes exist and what does each process do? |
| `networks` | Enables services to communicate by service name | Which services need to see each other? |
| `volumes` | Decouples persistent data from the container lifecycle | Which data must survive container replacement? |
| `environment` | Passes configuration into container processes | Does this value differ across environments? |
| `secrets` | Mounts sensitive data as files for authorized services | Which service actually needs to read this secret? |
| `healthcheck` | Verifies readiness according to defined conditions | How do we know the process is ready to serve requests? |
| `depends_on` | Coordinates service startup order and readiness conditions | Which state must a dependency reach before starting? |

Key example: the API calls `db:5432` because **`db` is the service name resolved by DNS inside Compose's network**. `localhost` inside the API container points only to **the API container itself**, not to the PostgreSQL container or the host machine. The `ports` field is only needed when publishing ports outside the Compose network; internal API-to-database access does not require publishing the database port to the host.

`depends_on` with `condition: service_healthy` can wait for the database to pass its healthcheck at startup. It does **not** replace disconnect handling and retry strategies inside the application once the stack is running. Likewise, a good healthcheck verifies conditions the application genuinely relies on rather than just checking that a PID exists.

### 4. Lab: Building an API + PostgreSQL Stack

Create a `compose-lab` directory and the files below. Save files as **UTF-8 without BOM**; YAML uses spaces, never tabs.

```text
compose-lab/
├── compose.yaml
├── .env
├── .gitignore
├── secrets/
│   └── db_password.txt
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

#### 4.1. Configuring Environment Variables and Secrets

Create `.env`:

```dotenv
POSTGRES_DB=compose_lab
POSTGRES_USER=labuser
```

Create `secrets/db_password.txt` containing **a single line** with a sample password for lab use only:

```text
compose-lab-local-password
```

Add `.gitignore` to avoid accidentally committing local config and secrets:

```gitignore
.env
secrets/
```

In real projects, commit a `.env.example` file containing only variable names and dummy values; each team member creates their own `.env` and secret files. Compose automatically uses `.env` in the project context to **substitute `${...}` expressions when parsing configuration**. Having a value in `.env` does not automatically expose that variable inside every container: it must be declared via `environment` or `env_file` for each service that needs it. Top-level `secrets` are likewise mounted only into services explicitly granted access in their own `secrets` block.

#### 4.2. Writing a Small API Application

Create `api/requirements.txt`:

```text
psycopg[binary]==3.2.9
```

Create `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg


def check_database():
    password = Path(os.environ["DB_PASSWORD_FILE"]).read_text(
        encoding="utf-8"
    ).strip()
    with psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    ) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            return cursor.fetchone()[0]


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            database_name = check_database()
        except Exception as exc:
            self.log_error("Database unavailable: %s", exc)
            return self.respond(503, {"status": "unhealthy"})

        if self.path == "/health":
            return self.respond(200, {"status": "ok"})
        return self.respond(200, {
            "message": "Docker Compose is ready",
            "database": database_name,
        })


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

The `/health` endpoint returns **HTTP 200** when the API can query the database, and **HTTP 503** when the connection fails. This check fits the lab's needs. In production applications, weigh the cost of healthchecks and separate readiness from liveness so transient database hiccups do not trigger unnecessary restart loops.

Create `api/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8000
CMD ["python", "app.py"]
```

A Python image runs the code; `psycopg` is the PostgreSQL client library. Whenever `app.py` changes, the image must be rebuilt to package the updated code into the container under the current configuration.

#### 4.3. Writing the Compose Configuration

Create `compose.yaml`:

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-compose_lab}
      POSTGRES_USER: ${POSTGRES_USER:-labuser}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_NAME: ${POSTGRES_DB:-compose_lab}
      DB_USER: ${POSTGRES_USER:-labuser}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    networks:
      - backend
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Identify each design decision in the configuration:

1. `db` uses an existing PostgreSQL image; `api` is built from the Dockerfile in `api/`.
2. Both services sit on the `backend` network; the API uses `DB_HOST=db` to reach PostgreSQL on default internal port 5432.
3. Only the API publishes port `8000`, bound to `127.0.0.1` on the host to limit external exposure during practice.
4. Named volume `db_data` mounts onto PostgreSQL's data directory so removing and recreating containers does not delete data by default.
5. PostgreSQL reads its password via `POSTGRES_PASSWORD_FILE`; the API reads the same secret via `DB_PASSWORD_FILE`. Compose mounts the secret at `/run/secrets/db_password` inside each declared service.
6. `depends_on` waits for `db` to evaluate as `healthy` before starting `api`. The API healthcheck tests database querying through `/health`.

The `$$POSTGRES_USER` and `$$POSTGRES_DB` notation in the healthcheck string is intentional: `$$` preserves a literal `$` after Compose interpolation so the shell **inside the `db` container** expands the environment variables at check time. Writing a single `$` directly could cause Compose to try substituting host-side variables.

**Security scope:** file-based secrets in local Docker Compose avoid placing passwords directly in `environment` and restrict which services mount the file. They do not create a centralized secret management system or automatically rotate passwords. Sensitive data in source files must be protected via file permissions, distribution workflows, and an appropriate secret vault in real environments.

#### 4.4. Validating, Starting, and Verifying the Stack

Inside `compose-lab`, run in order:

```bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 db api
```

- `config --quiet` checks syntax and how Compose parses the config; it validates configuration only and **does not prove the application will run properly**.
- `config --services` should list `db` and `api`.
- `up -d --build` builds/pulls required images, creates networks, volumes, and containers, and runs in detached mode.
- `ps` reports each container's status and, once healthchecks run, `healthy`/`unhealthy` status.
- `logs` lets you inspect application or database startup errors.

Once `api` is ready, call it from a browser or terminal:

```bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
```

On Windows PowerShell where `curl` is an alias, call `curl.exe` for standard CLI behavior. The expected output at `/` has `database` equal to `compose_lab`; `/health` returns `{"status": "ok"}`. If containers just started, re-check `docker compose ps` after a few seconds since healthchecks run periodically.

#### 4.5. Verifying Data Persistence

Create and populate a small table in PostgreSQL:

```bash
docker compose exec db psql -U labuser -d compose_lab -c "CREATE TABLE IF NOT EXISTS demo (id integer PRIMARY KEY, note text NOT NULL);"
docker compose exec db psql -U labuser -d compose_lab -c "INSERT INTO demo (id, note) VALUES (1, 'persisted record') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
docker compose exec db psql -U labuser -d compose_lab -c "SELECT * FROM demo;"
```

These commands assume you kept `POSTGRES_DB=compose_lab` and `POSTGRES_USER=labuser` in `.env`; if you changed them, pass the matching names to `psql`. Next, stop and remove the project's containers and networks, then bring the stack back up:

```bash
docker compose down
docker compose up -d
docker compose exec db psql -U labuser -d compose_lab -c "SELECT * FROM demo;"
```

**Expected:** the row `1 | persisted record` is still there because `docker compose down` preserves the named volume `db_data` by default. In the lab, only when you explicitly want to erase stored data and reinitialize the database from scratch should you run:

```bash
docker compose down -v
```

**Warning:** the `-v` option deletes named volumes declared by Compose for the project as well as anonymous volumes attached to removed containers; data inside them may be unrecoverable without a backup. Never run this command on a project holding data you need to keep.

A common gotcha: `POSTGRES_USER`, `POSTGRES_DB`, and the initial password are primarily used by the PostgreSQL entrypoint **when the data directory is empty**. Changing `.env` or the secret after the volume has already been initialized does not automatically update existing database names, users, or passwords. On systems where data must be retained, perform migrations or administrative SQL commands rather than deleting the volume.

### 5. Recommended Hands-On Learning Path

Do not try to learn every Compose option at once. The path below progresses from a single minimal service to a reproducible, testable multi-service stack:

| Stage | Practice Focus | Completion Criteria |
|---|---|---|
| **0. Tooling check** | Verify Docker Engine, Compose plugin, image pulls, and terminal | `docker compose version`, `docker info`, and `hello-world` succeed |
| **1. Single service** | Declare `image` or `build`, `ports`, `command`; run `up`, check `ps` and `logs` | Start and stop a single application with one Compose command |
| **2. Multi-service & networking** | Add database or cache; call by service name; distinguish internal vs. host ports | API calls `db:5432` without publishing the DB port |
| **3. Environment-based config** | Use `.env`, `${VAR}`, `environment`; inspect `docker compose config` | Explain which variables are interpolated by Compose vs. injected into containers |
| **4. Persistent data** | Use named volumes; compare `down` vs. `down -v`; identify bind mounts | Recreate containers while DB data remains intact |
| **5. Dependencies & health** | Write healthchecks and `depends_on: condition: service_healthy`; induce connection failures | Observe `healthy`/`unhealthy` and use logs to diagnose causes |
| **6. Secrets & integration testing** | Mount secrets, avoid hardcoding; call API endpoints and verify DB operations | Stand up a fresh stack from config, local secrets, and a single test command |
| **7. Reproducibility & troubleshooting** | Rebuild, pull images, remove/recreate containers, read effective config | Someone else can bring up and diagnose the same stack from instructions |

Once you complete Stage 7, you can expand to queue workers, Redis, message brokers, multi-profile configs (`profiles`), bind-mounting source code for rapid development, or CI pipelines running integration tests. Each extension should have a measurable goal and an independent verification step.

### 6. Commands You Need to Master

| Command | Common Use |
|---|---|
| `docker compose config` | Display interpolated configuration to help spot misconfigurations |
| `docker compose up -d --build` | Build if needed and start services in detached mode |
| `docker compose ps` | View containers, status, and published ports |
| `docker compose logs -f api` | Follow logs of the `api` service; press Ctrl+C to stop tailing |
| `docker compose exec db sh` | Open a shell in the running `db` container |
| `docker compose run --rm api ...` | Spin up a one-off container from `api`'s config to run a task |
| `docker compose restart api` | Restart the existing `api` service container |
| `docker compose stop` | Stop containers while keeping project resources to restart |
| `docker compose down` | Remove containers and networks created by Compose, keeping named volumes by default |
| `docker compose down -v` | Also wipe project volumes when intentionally resetting lab data |

`docker compose run` creates a new container for a one-off task, behaving differently from `exec` (which runs a command inside an existing container). If your goal is inspecting a process currently serving requests, prefer `exec`; if running a standalone migration or test job, consider `run --rm` and understand its effect on dependent services.

### 7. Typical Failure Scenarios and Investigation Steps

| Symptom | Common Cause | How to Check or Fix |
|---|---|---|
| `docker compose` not found | Compose plugin not installed or wrong CLI version | Check `docker compose version` and install/update the appropriate plugin |
| Cannot connect to daemon | Docker Engine not running, wrong context, or missing permissions | Inspect `docker info`, Desktop/daemon status, and access permissions |
| YAML parse error or empty variables | Bad indentation, tabs used, or undeclared variables | Run `docker compose config`; check `.env` and YAML key spelling |
| API logs `connection refused` to DB | Used `localhost`, wrong host/port, or DB not ready yet | Set `DB_HOST=db`; inspect `docker compose ps` and `logs db` |
| API status `unhealthy` | `/health` returns error code; DB down or secret mismatch | Check `docker compose logs api db`, mounted secret, and connection settings |
| `port is already allocated` | Host port 8000 already in use | Stop the conflicting process or change the left side, e.g., `127.0.0.1:8001:8000` |
| DB lost data | Ran `down -v`, wrote outside volume, or changed project/volume name | Check `volumes` and project name; restore from backup if data was deleted |
| Changed secret yet DB rejects password | PostgreSQL already initialized the user with the old password in the volume | Manage users/passwords inside the DB; do not expect init vars to update them |
| API still runs old code | Code was `COPY`ed into the image without rebuilding | Run `docker compose up -d --build api` and check logs |

When an incident occurs, move from **effective configuration** (`config`) to **container state** (`ps`), **logs** (`logs`), and finally **in-container checks** (`exec`). Distinguish three failure modes: Compose can parse the file yet cannot create resources; containers are running yet the service is unhealthy; or the service is healthy yet business output is wrong. Those three modes require different fixes.

### 8. Post-Lesson Self-Assessment Criteria

Try repeating the lab in a fresh directory or on another machine using configuration files, source code, and local secrets created according to the instructions:

1. Explain why the API uses `db` to connect to PostgreSQL, and why PostgreSQL does not need a `ports` field.
2. Successfully run `docker compose config --quiet` and `docker compose up -d --build`; confirm `/` returns the database name and `/health` returns HTTP 200.
3. Point out where `environment`, `.env`, `secrets`, `networks`, `volumes`, `healthcheck`, and `depends_on` are used in `compose.yaml`.
4. Insert a record, run `down` then `up`, and prove the data still exists.
5. Intentionally change `DB_HOST` to a nonexistent name, observe the symptom, use `ps`/`logs` to diagnose it, and restore the configuration.
6. Explain why secrets must be protected and why `down -v` must only be used intentionally.

Meeting these criteria means you have a solid foundation for practicing Docker Compose in development and integration testing: a stack that can be rebuilt, with checked dependencies and health status, protected persistent data, and a structured debugging workflow when services misbehave. Before using it for production, add backup/restore plans, monitoring, resource limits, secrets management, and image update policies suited to the target system.
