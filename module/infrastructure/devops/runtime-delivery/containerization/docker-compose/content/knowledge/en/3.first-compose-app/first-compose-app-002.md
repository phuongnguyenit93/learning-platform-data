# Running Applications with `docker compose up` and Detached Mode

## 1. Lesson Objectives

In the **First Compose App** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we will run a multi-container application using `docker compose up`. This is the foundational operation for spinning up a reproducible development or integration testing stack: Docker Compose reads service declarations, creates networks and volumes, provides environment variables, runs healthchecks, and starts the required containers.

After this lesson, you can:

- Run a stack with `docker compose up` to follow logs directly in the terminal.
- Run a stack with `docker compose up -d` (or `--detach`) to regain control of the terminal while containers continue running.
- Understand the exact effect of `Ctrl+C` in attached mode compared to `Ctrl+C` when only following logs with `docker compose logs -f`.
- Inspect services, read logs, execute commands inside containers, and manage the lifecycle with `ps`, `logs`, `exec`, `stop`, `start`, and `down`.
- Distinguish data inside a container from data on a named volume; troubleshoot common issues with ports, configuration, and healthchecks.

> **Scope:** This lesson uses **Docker Compose V2** with the `docker compose` syntax (with a space). Commands are executed in the directory containing `compose.yaml`; the Docker Engine must be running.

## 2. Preparing the Practice Stack

To clearly observe dependency-based startup, we build two services:

- `db`: PostgreSQL storing data in a named volume `pgdata` with a healthcheck.
- `adminer`: a browser-based database administration interface that only starts after `db` reports healthy.

Architecture model:

```mermaid
flowchart LR
    B["Browser on your machine"] -->|"localhost:8080"| A["adminer :8080"]
    subgraph P["Compose project: first-compose-app"]
        A -->|"Internal DNS: db:5432"| D["db: PostgreSQL"]
        D --> V[("Volume: pgdata")]
    end
```

### 2.1. Check Docker and Compose

Open a terminal and run:

```bash
docker version
docker compose version
```

`docker version` shows whether the Docker CLI can connect to the Docker Engine; `docker compose version` confirms the Compose plugin is available. If the Engine is not running, start Docker Desktop or the appropriate Docker daemon before practicing.

Create a `first-compose-app` directory and place **two files** inside it: `compose.yaml` and `.env`. You can create the directory with:

```bash
mkdir first-compose-app
cd first-compose-app
```

### 2.2. Declare the Application in `compose.yaml`

Contents of `compose.yaml`:

```yaml
name: first-compose-app

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set_DB_PASSWORD_in_.env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12

  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

volumes:
  pgdata:

networks:
  backend:
```

Contents of `.env` **for local personal practice**:

```dotenv
DB_PASSWORD=local_demo_change_me
ADMINER_PORT=8080
```

Keep `.env` out of Git and do not use this demo password in real environments. In environments that require protecting sensitive information, consider file-based secrets or a secret management system. **`.env` is not automatically a secrets vault**; values substituted into `environment` can still appear in container metadata.

| Configuration Component | Meaning When Running `up` |
|---|---|
| `services` | Two containers corresponding to the two services `db` and `adminer` are created/started. |
| `image` | Docker uses a local image or pulls from the registry if needed. |
| `environment` | Passes configuration to the process inside the container; `${...}` is interpolated by Compose before container creation. |
| `ports` | Adminer's port 8080 is exposed on the host's loopback address 127.0.0.1; PostgreSQL does not need to expose a port to the host. |
| `networks` | Both connect to `backend`, so Adminer reaches PostgreSQL via the service DNS name `db`. |
| `volumes` | The PostgreSQL data directory is mounted to the named volume `pgdata` to preserve data across container recreations. |
| `healthcheck` | Docker periodically executes `pg_isready` to determine whether PostgreSQL is accepting connections. |
| `depends_on: condition: service_healthy` | Compose waits for `db` to become healthy before creating/starting `adminer` during startup. |

**Note on dependencies:** `depends_on` here coordinates *startup*, not continuous database availability. When database connections are interrupted during runtime, real-world applications still need retry/backoff mechanisms. `pg_isready` also only checks whether connections are accepted, and does not replace business-logic verification.

Before running, check syntax and declared variables:

```bash
docker compose config --quiet
```

No output and a successful exit code mean Compose parsed the configuration; this command **does not** prove the image runs properly or that services are healthy. If you want to inspect the interpolated configuration, use `docker compose config`, but avoid sharing the output because it may contain passwords from environment variables.

## 3. Running Attached to the Terminal: `docker compose up`

In the directory containing the two files, run:

```bash
docker compose up
```

Docker Compose will perform the necessary steps in sequence:

1. Read and merge the project's Compose configuration; interpolate variables such as `DB_PASSWORD`.
2. Use existing images or pull missing ones; create the `backend` network and named volume `pgdata` if they do not already exist.
3. Create containers for services, or recreate containers when configuration/image changes need to be applied.
4. Start `db`, monitor its healthcheck, and start `adminer` once the dependency condition is satisfied.
5. **Attach the current terminal to the aggregated log stream** of the services; the command stays running in the foreground.

You will see logs from the services prefixed similarly to `db-1 |` and `adminer-1 |`. Actual log details and ordering depend on image versions and startup timing.

Once the services are ready, open `http://localhost:8080` on the machine running Docker. In Adminer, select system **PostgreSQL**, server `db`, user `appuser`, the password from `.env`, and database `appdb`. If you set `ADMINER_PORT` to something other than 8080, use that corresponding port instead.

### What Does `Ctrl+C` Do in the `docker compose up` Window?

When `docker compose up` is attached to the terminal, pressing **`Ctrl+C`** instructs Compose to gracefully stop the application's containers and then exit the command. The terminal returns to the prompt. The containers may still exist in a stopped/exited state; networks and named volumes are not deleted simply because you pressed `Ctrl+C`.

Verify:

```bash
docker compose ps --all
```

Key point to remember: the terminal displaying logs during `up` does not mean the containers are just a temporary command-line process; however, interrupting the `up` command **in attached mode** causes Compose to stop the stack. This differs from running detached.

## 4. Running in the Background: `docker compose up -d`

After stopping the `up` command from the previous section, run:

```bash
docker compose up -d
```

`-d` stands for `--detach`. Compose creates/starts the services as declared, and once startup handling finishes, the command **returns the terminal to you** instead of staying occupied displaying logs. Containers keep running inside the Docker Engine, even if you close the terminal window, as long as the Docker Engine and host continue running normally.

Do not assume "the command returned the prompt" means the entire application is functionally ready. A service might still be `starting`, a healthcheck may not have completed yet, or the application may still be initializing resources.

Check services and status:

```bash
docker compose ps
docker compose ps --all
```

With the sample stack, `db` usually transitions from starting to `healthy` once PostgreSQL is ready; `adminer` is started according to the dependency condition. If a service exited or failed to start, `ps --all` helps reveal stopped containers.

### Viewing Logs of Background Containers

```bash
docker compose logs --tail=50
docker compose logs -f --tail=50
docker compose logs -f db
```

- `logs --tail=50` displays the last 50 log lines for each service and then exits.
- `logs -f` continues following new logs, similar to viewing logs when running in the foreground.
- `logs -f db` restricts logs to the `db` service.

**Important difference:** Pressing `Ctrl+C` while running **`docker compose logs -f`** only stops following the logs. Containers started with `up -d` **are not stopped**. Open another terminal and try `docker compose ps` to verify this yourself.

### Running Commands Inside a Service

Once the database is running, test the connection using the `psql` tool built into the PostgreSQL image:

```bash
docker compose exec db psql -U appuser -d appdb -c "SELECT current_database();"
```

If successful, it returns the database name `appdb`. `exec` runs a new process inside a **running** container; it does not restart the service. If errors occur, check `docker compose ps --all` and `docker compose logs db` first.

## 5. Comparing the Two Run Modes

| Aspect | `docker compose up` | `docker compose up -d` |
|---|---|---|
| Command mode | Attached to terminal (attached/foreground). | Detached from terminal (detached/background). |
| After startup | Continues printing logs and keeps the terminal busy. | Returns the prompt so you can continue entering commands. |
| Viewing logs | Logs appear directly in the running window. | Use `docker compose logs` or `logs -f`. |
| `Ctrl+C` while running | Compose stops the containers in the stack. | `up -d` has usually already finished; `Ctrl+C` on `logs -f` does not stop containers. |
| When to use | When you want to observe logs directly while debugging errors or doing a first test run. | When you need services running long-term while continuing to use the terminal, code, test APIs, or run tests. |
| Data on volumes | Persists after a normal stop. | Persists after a normal stop. |

Both commands read the **same Compose file** and create the same kinds of resources. The `-d` flag changes how Compose attaches to the terminal; it **does not** turn the stack into a multi-node cluster, add fault tolerance, or replace healthchecks or restart policies.

## 6. Managing Lifecycle After Startup

From the project directory, the following commands use the same configuration and project name (`first-compose-app` in this example):

| Command | Effect | Thing to Remember |
|---|---|---|
| `docker compose up -d` | Creates/starts and updates containers when needed. | Suitable for applying Compose configuration changes. |
| `docker compose ps --all` | Lists both running and stopped containers in the project. | Check service name, status, and published ports. |
| `docker compose logs -f adminer` | Follows logs of the Adminer service. | `Ctrl+C` only interrupts log following. |
| `docker compose stop` | Stops the project's containers. | Does not remove containers, networks, or named volumes. |
| `docker compose start` | Starts previously created containers again. | Does not create new containers and does not apply edited Compose configuration. |
| `docker compose restart db` | Restarts the existing `db` service container. | Does not update environment variables or new settings in the file. |
| `docker compose down` | Stops and removes containers and networks created by Compose for the project. | By default **does not remove named volume** `pgdata`. |
| `docker compose down --volumes` | Additionally removes the project's declared volumes. | **Deletes data** on named volumes; only use when you want to reset the environment. |

Try a safe sequence of operations:

```bash
docker compose stop
docker compose ps --all
docker compose start
docker compose ps
docker compose down
docker compose up -d
```

After `down` then `up -d`, Compose recreates the necessary containers and network; the database still uses the existing `pgdata` named volume. That is why data is preserved even though the old container was removed. Use `down --volumes` **only** when you are certain the test data is no longer needed.

### What Command to Run When Changing the Compose File?

If you change `ADMINER_PORT=8080` to `ADMINER_PORT=8081` in `.env`, run:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Compose uses the newly interpolated configuration on the next invocation and updates containers when needed; then access `http://localhost:8081`. If the old port still shows, check whether a shell environment variable is overriding `.env`, and inspect the `docker compose ps` output.

To request **recreating** containers even when Compose detects no changes to apply, you can use `docker compose up -d --force-recreate`. Recreating containers does not automatically delete named volumes.

When a service has a `build:` field pointing to a Dockerfile, you can use `docker compose up -d --build` to build the image before starting. **The sample stack only uses `image:`**, so `--build` adds no value in this example.

> **PostgreSQL behavior:** The `POSTGRES_USER`, `POSTGRES_DB`, and `POSTGRES_PASSWORD` variables are used by the image to **initialize** the database when the data directory is empty. Changing `DB_PASSWORD` after the `pgdata` volume already has data **does not automatically change the password** of the existing PostgreSQL user. To change the password on a database that already has data, perform the appropriate SQL administrative operation instead of deleting the volume.

## 7. Diagnosing Common Errors

### a. Configuration File Not Found

Messages like `no configuration file provided` usually appear when you run commands in the wrong directory or do not pass a file. Return to the directory containing `compose.yaml`; if you want to specify the file explicitly, use:

```bash
docker compose -f compose.yaml up -d
```

### b. Cannot Connect to Docker Engine

If the Docker CLI reports it cannot connect to the daemon, check Docker Desktop or the Docker Engine service. `docker compose version` confirms the Compose plugin, while `docker version` helps spot Engine connectivity issues.

### c. Port 8080 Is Already in Use

If the `adminer` service reports a bind/publish port error, another process may be listening on `127.0.0.1:8080`. Change `ADMINER_PORT=8081` in `.env`, run `docker compose up -d`, and visit the new address.

### d. Service Not Running or Unhealthy

Use:

```bash
docker compose ps --all
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
```

If `db` is not healthy yet, Compose may not have started `adminer` due to the `depends_on` condition. Check database initialization error logs, password configuration, host resources, or volume issues. Repeated healthcheck failures do not mean Docker Compose can fix application bugs on its own.

### e. Adminer Opens, but Cannot Log In to the Database

In Adminer, the server must be **`db`** (the service name on the Compose network), not `localhost`. `localhost` inside the Adminer container points to that container itself. Check user `appuser`, database `appdb`, and the password used when initializing the PostgreSQL volume. If you edited `DB_PASSWORD` after the database initialized, keep in mind the limitation noted in section 6.

### f. Data Appears Lost When Recreating the Stack

Distinguish `docker compose down` from `docker compose down --volumes`. In the example, data is only persisted because the PostgreSQL directory is mounted to `pgdata`. Data written to other paths inside the container without a volume can be lost when the container is recreated.

## 8. Self-Check Practice Exercises

**Exercise A – Foreground and `Ctrl+C`**

1. Run `docker compose up` and watch logs until the database is ready.
2. Open the Adminer interface, then press `Ctrl+C` in the terminal running `up`.
3. Run `docker compose ps --all` and explain why the containers are stopped yet still exist.

**Exercise B – Detached and Viewing Logs**

1. Run `docker compose up -d`; check Adminer's port with `docker compose ps`.
2. Run `docker compose logs -f db` and press `Ctrl+C`.
3. Run `docker compose ps` again. **Expected result:** `db` is still running; only the log-following process exited.

**Exercise C – Volume and Lifecycle**

1. In Adminer, log in to PostgreSQL and create a small table in `appdb`.
2. Run `docker compose down` then `docker compose up -d`.
3. Log in again and confirm the table still exists thanks to the `pgdata` volume. Do not use `down --volumes` when you want to keep data.

**Exercise D – Updating the Port**

1. Change `ADMINER_PORT` from `8080` to `8081` in `.env`.
2. Run `docker compose config --quiet` then `docker compose up -d`.
3. Check `docker compose ps` and access Adminer on the new port; explain why `docker compose start` alone is not enough to apply this change.

## 9. Key Takeaways

- **`docker compose up`** creates/starts the stack and attaches the terminal to show logs; **`Ctrl+C` in this `up` session stops the containers**.
- **`docker compose up -d`** runs the stack in detached mode. View logs with **`docker compose logs -f`**; `Ctrl+C` in the log viewer does not stop containers.
- **`stop` keeps containers**, **`start` starts existing containers**, and **`down` removes the project's containers/networks**. Named volumes are kept by default and are only removed when explicitly requested, such as with `down --volumes`.
- Compose makes it reproducible to run multiple services with networks, volumes, environment variables, and healthchecks; applications still need to handle connection errors and manage secrets/persistent data appropriately for the target environment.
