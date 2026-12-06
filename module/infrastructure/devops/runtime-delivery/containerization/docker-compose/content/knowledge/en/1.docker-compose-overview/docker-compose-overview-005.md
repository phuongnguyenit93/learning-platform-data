# Running Multiple `docker run` Commands vs. Managing an Application with Docker Compose

## Learning Objectives

After this lesson, you will be able to:

- Explain why being able to run multiple containers with `docker run` does not equate to managing a **multi-container application**.
- Translate `docker run` flags such as `--network`, `--mount`, `-e`, `-p`, and `--health-*` into `services`, `networks`, `volumes`, `environment`, `ports`, and `healthcheck` declarations in Compose.
- Use `docker compose up`, `ps`, `logs`, `exec`, and `down` to operate and troubleshoot the entire stack.
- Distinguish startup ordering from readiness status, persistent data from container lifecycle, and configuration variables from secrets.

**Context:** An application typically consists of multiple components: a web UI, an API, a database, a cache, or workers. Docker Engine remains the place where containers run; Docker Compose is how you **declare and operate them as a single project** on the selected Docker Engine—typically a single machine used for development and integration testing. Compose does not turn a single Docker Engine into a multi-host orchestration system like Kubernetes.

## 1. Two Approaches to the Same Application

Suppose you need to run a WordPress website backed by MariaDB:

- Container **web** runs WordPress and listens on HTTP port 80 inside the container.
- Container **db** runs MariaDB, persists data in a volume, and communicates only internally with `web`.
- Web connects to the database via DNS name `db` on a Docker network.
- Database passwords come from local secret files; database data lives outside the container's temporary writable layer.

`docker run` operates on **individual containers**. The operator manually creates networks, volumes, and containers, passes configuration, checks status, and cleans up resources in the right order.

`docker compose` operates on **an application described by a YAML file**. Compose reads the service model, creates the required resources, groups containers under a single project, and supports starting, following logs, and stopping the stack with consistent commands.

~~~mermaid
flowchart LR
    Browser["Browser on development machine"] -->|"localhost:8080"| Web["web: WordPress\ncontainer port 80"]
    Web -->|"db:3306 · backend network"| DB["db: MariaDB"]
    DB --> Volume[("Volume db_data\npersists data")]
    Secrets["Secret files on host"] -.-> Web
    Secrets -.-> DB
~~~

**Core point:** Docker Compose **does not replace Docker's containers, images, networks, or volumes**. It describes the relationships among those resources and helps reproduce how the application is operated. Typing two `docker run` commands sequentially does not create a project scope, dependency definitions, or a declarative configuration that can be reviewed in Git.

## 2. The Manual Way: Running Multiple `docker run` Commands

The examples below use **Bash** on Linux/macOS or a compatible shell environment (such as WSL). On PowerShell, line-continuation syntax, `$PWD`, and quoting for bind mounts must be adjusted. Prerequisites: Docker Engine is running and able to pull images.

### 2.1. Prepare Two Secret Files

Create a `secrets/` directory inside your practice folder. Create two files, `secrets/db_password.txt` and `secrets/db_root_password.txt`, each containing **a strong, distinct password**, and keep them out of Git. You can use the commands below if OpenSSL is available:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Add `secrets/` to your project's `.gitignore`. This is a local development pattern for secret files; files in a project folder should not be mistaken for a centralized secrets management system. Do not write passwords directly into run commands or committed YAML files.

### 2.2. Create the Network and Volume First

~~~bash
docker network create cms-backend
docker volume create cms-db-data
~~~

The network allows both containers to find each other by internal name/alias. The `cms-db-data` volume preserves the data directory even if the `db` container is removed and recreated.

### 2.3. Run the Database and Configure Its Healthcheck Manually

~~~bash
docker run -d \
  --name cms-db \
  --network cms-backend --network-alias db \
  --restart unless-stopped \
  --mount type=volume,src=cms-db-data,dst=/var/lib/mysql \
  --mount "type=bind,src=$PWD/secrets/db_password.txt,dst=/run/secrets/db_password,readonly" \
  --mount "type=bind,src=$PWD/secrets/db_root_password.txt,dst=/run/secrets/db_root_password,readonly" \
  -e MARIADB_DATABASE=wordpress \
  -e MARIADB_USER=wp \
  -e MARIADB_PASSWORD_FILE=/run/secrets/db_password \
  -e MARIADB_ROOT_PASSWORD_FILE=/run/secrets/db_root_password \
  --health-cmd="healthcheck.sh --connect --innodb_initialized" \
  --health-interval=10s --health-timeout=5s \
  --health-retries=10 --health-start-period=30s \
  mariadb:11.4
~~~

In this example, **port 3306 is not published to the host**: WordPress only needs to reach MariaDB over the Docker network. `MARIADB_PASSWORD_FILE` and `MARIADB_ROOT_PASSWORD_FILE` are variables supported by the MariaDB image to read passwords from files rather than placing password values in environment variables.

The command returns as soon as the container is created; the database may **not be ready yet** while initializing data. Inspect status with:

~~~bash
docker inspect --format '{{.State.Health.Status}}' cms-db
docker logs --tail 50 cms-db
~~~

Wait until the health result is `healthy` before starting `web`. If you want to automate this manual workflow, you have to write your own wait loop, error checks, and retry logic.

### 2.4. Run WordPress and Wire the Network Manually

~~~bash
docker run -d \
  --name cms-web \
  --network cms-backend \
  --restart unless-stopped \
  -p 127.0.0.1:8080:80 \
  --mount "type=bind,src=$PWD/secrets/db_password.txt,dst=/run/secrets/db_password,readonly" \
  -e WORDPRESS_DB_HOST=db:3306 \
  -e WORDPRESS_DB_USER=wp \
  -e WORDPRESS_DB_NAME=wordpress \
  -e WORDPRESS_DB_PASSWORD_FILE=/run/secrets/db_password \
  wordpress:php8.3-apache
~~~

Open `http://localhost:8080` and complete the WordPress setup screen. The name `db` in `WORDPRESS_DB_HOST` works because of `--network-alias db` on the database container. If you forget to attach the same network or use the wrong alias, `web` cannot resolve the database hostname.

To inspect and tear down the stack manually:

~~~bash
docker ps
docker logs --tail 50 cms-web
docker logs --tail 50 cms-db
docker rm -f cms-web cms-db
docker network rm cms-backend
~~~

Removing containers and the network **does not delete the `cms-db-data` volume**. Run `docker volume rm cms-db-data` only when you genuinely want to wipe practice data. If you rename containers, change configs, or add a cache/worker, you must edit and re-run the corresponding steps in your scripts or runbooks.

## 3. The Declarative Way: One `compose.yaml` File for the Whole Stack

Place `compose.yaml` next to the `secrets/` directory you created. The file below expresses the same two containers and all required relationships:

~~~yaml
name: cms-lab

services:
  db:
    image: mariadb:11.4
    restart: unless-stopped
    environment:
      MARIADB_DATABASE: wordpress
      MARIADB_USER: wp
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  web:
    image: wordpress:php8.3-apache
    restart: unless-stopped
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      WORDPRESS_DB_HOST: db:3306
      WORDPRESS_DB_USER: wp
      WORDPRESS_DB_NAME: wordpress
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

**How to read the declaration:**

- `services` describes two roles: `web` and `db`. Compose generates containers scoped by project and service, eliminating the need for a hardcoded `container_name`.
- `networks.backend` creates a dedicated network for the project. Inside that network, hostname `db` is mapped by Compose to the database service without needing `--network-alias`.
- `volumes.db_data` creates a project-managed named volume mounted at `/var/lib/mysql`. Its physical name typically gets the project prefix, such as `cms-lab_db_data`.
- `secrets` declares local file sources and grants mount access only to the services that need them at `/run/secrets/...`. In local Docker Compose, the files remain stored on the host; Compose secrets **do not automatically encrypt or rotate passwords**.
- `environment` holds config values and **paths** to secrets, not the passwords themselves. The images use `*_FILE` variables to read the files.
- `healthcheck` instructs Docker to test MariaDB's state; `depends_on.db.condition: service_healthy` makes Compose wait for `db`'s healthcheck to pass before starting `web` during `up`.
- `ports` publishes WordPress only to host loopback. `WEB_PORT` is configurable when running Compose.

You can create a `.env` file as follows:

~~~dotenv
WEB_PORT=8080
~~~

Compose reads `.env` to **substitute variables in YAML**; `${WEB_PORT:-8080}` uses the default `8080` when not supplied. Do not confuse `.env` (used for Compose interpolation) with `env_file:` (used to pass variables into container environments). They serve different purposes; variables interpolated in YAML are also **not automatically** injected into containers unless referenced in `environment` or `env_file`.

### 3.1. Operating the Whole Application with Compose

Run these commands from the directory containing `compose.yaml`:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs -f --tail=50
~~~

`docker compose config` validates parsing, variable interpolation, and configuration structure before running. `up -d` creates networks, volumes, and required containers and returns control to the terminal; `ps` displays service status. Stopping log tailing with `Ctrl+C` does not stop containers.

Common tasks:

| Purpose | Command |
|---|---|
| Follow WordPress logs only | `docker compose logs -f web` |
| View database logs | `docker compose logs --tail=100 db` |
| Open a shell in the running `web` container | `docker compose exec web sh` |
| Check project container status | `docker compose ps -a` |
| Recreate services with updated config when needed | `docker compose up -d` |
| Stop and remove project containers/networks | `docker compose down` |
| Stop and **also delete project named volumes** | `docker compose down -v` |

By default, `down` keeps named volumes so database data can be reused on the next `up`. `down -v` deletes Compose-declared volumes and their data: only run it on test stacks where deleting data is acceptable.

If you want to run multiple independent instances from the same configuration, change the project name with `docker compose -p cms-test up -d`. Note that two projects both publishing `127.0.0.1:8080` will **collide on the port**; assign a different `WEB_PORT` to each instance.

### 3.2. Does Compose Truly Guarantee Every Dependency Is Always Ready?

There are three distinct concepts:

1. **Container created:** Docker knows the container exists.
2. **Container running:** The main process has started, though the application might not yet accept connections.
3. **Service healthy:** A specific healthcheck passes according to configured criteria.

Short-form `depends_on`, such as `depends_on: [db]`, mainly controls start/stop ordering; **it does not wait for the database to be ready to process queries**. Long-form `condition: service_healthy` combined with `healthcheck` waits for healthy status at startup. Even then, a database failure occurring **after** the stack is up can still cause `web` errors. Applications should implement timeouts, retries, and graceful disconnect handling; Compose does not replace application-layer resilience.

## 4. Direct Comparison Table

| With multiple `docker run` commands | In `compose.yaml` | Operational difference |
|---|---|---|
| One `docker run` command per container | One entry under `services` per role | Single file describes every component of the application |
| `docker network create` and `--network` | `networks` and attaching networks to services | Compose creates project-scoped networks and provides service-name DNS |
| `docker volume create` and `--mount` | `volumes` and service `volumes` entries | Named volumes have a lifecycle separate from containers |
| `-p 127.0.0.1:8080:80` | `ports: ["127.0.0.1:8080:80"]` | Uses the same Docker Engine port mapping mechanism |
| `-e NAME=value`, `--env-file` | `environment`, `env_file` | Easy to review multi-service config in one place |
| Manually bind-mounting password files | `secrets` and per-service secret lists | Centralized declaration of which service receives which file |
| `--health-cmd` and `--health-*` flags | `healthcheck` | Can be paired with `depends_on: condition: service_healthy` |
| Manually handling startup order and readiness | `depends_on` with `healthcheck` | Declares startup dependencies; app-level retries are still needed |
| `docker logs`, `docker exec` per container name | `docker compose logs`, `exec` by service name | Consistent operational interface across the project |
| Manually removing the right containers, networks, volumes | `docker compose down` / `down -v` | Consistent project-wide lifecycle operations |

**Note on reproducible configurations:** A YAML file ensures teammates share the same structure. However, image tags can be updated, volume data changes, secret files are supplied per machine, and occupied ports vary. For environments requiring high immutability, control versions and consider pinning images by digest; do not assume `up -d` guarantees every machine has byte-for-byte identical data state.

## 5. Practice Exercises: Testing the Differences

**Exercise A — Change the port and recreate.** In `.env`, set `WEB_PORT=8081`, run `docker compose config` to inspect the interpolated mapping, then run `docker compose up -d`. Visit `http://localhost:8081`. With `docker run`, a created container's port cannot simply be changed via a variable in a declaration file; you must manually recreate the `web` container with a new `-p`.

**Exercise B — Verify data persistence.** After setting up WordPress, run `docker compose down` followed by `docker compose up -d` and revisit the site. The initialized database remains in the named volume. Compare `docker volume ls` before and after; do not run `down -v` if you want to keep your practice state.

**Exercise C — Observe dependencies.** Starting from an empty volume, run `docker compose up -d` and inspect `docker compose ps` and `docker compose logs db`. Observe MariaDB's health state and when `web` starts. Next, run `docker compose stop db` and access WordPress: `healthcheck`/`depends_on` at `up` time does not mean `web` automatically handles every subsequent database outage.

**Exercise D — Extend the design.** If the application adds Redis and a worker, identify the service names, which networks they should join, whether volumes are truly required, configuration variables, and appropriate health conditions. With `docker run`, the number of commands, ordering steps, and cleanup procedures grows with every component; with Compose, new components are expressed in the same model.

### Common Failure Scenarios

| Symptom | Check / Resolution |
|---|---|
| Web reports database connection failure | Inspect `docker compose ps` and `logs db web`; verify `WORDPRESS_DB_HOST=db:3306`, shared `backend` network membership, and password from secret |
| `db` is running but `web` does not start | Check healthcheck via `docker compose ps` and `docker inspect`; read MariaDB init logs, secret file permissions, and existing volume data |
| Error that port 8080 is already in use | Change `WEB_PORT` or free the port; re-run `docker compose up -d` |
| Changed password in file but old DB still expects previous password | MariaDB initialization variables usually apply only when the data directory is empty; change the password **inside the database** via proper DB steps instead of deleting volumes containing needed data |
| Changed `compose.yaml` but container hasn't picked up the config | Run `docker compose config`, then `docker compose up -d` so Compose reconciles/recreates as needed; `docker compose restart` only restarts existing containers |
| Secret file missing or unreadable | Check the path relative to the Compose directory, file existence, and read permissions; never paste secret contents into logs or chat |
| Data disappeared after cleanup | Check whether `down -v` was run or the project name changed (creating a volume with a different project prefix) |

## 6. When to Choose Which Approach?

**Use `docker run`** when quickly testing an image, running a one-off command, inspecting an isolated container, or learning individual Docker primitives. Manual commands remain valid and can be scripted; the downside is that scripts must manage relationships, error checks, and lifecycle cleanup for the whole stack themselves.

**Use Docker Compose** when an application has multiple communicating services, a team needs a shared way to spin up development environments, or a CI integration test pipeline needs to repeatedly start and tear down a stack. Compose is especially valuable when services, networks, volumes, environment variables, secrets, and healthchecks must be managed consistently. Even so, multi-node deployment, large-scale rolling upgrades, and cluster scheduling require dedicated orchestration mechanisms.

### Self-Check

1. If both containers show status `running` yet the website fails to connect to the DB, which check is missing? Why is short-form `depends_on` insufficient?
2. Why does running `docker compose down` not necessarily delete MariaDB data, whereas `down -v` can?
3. If you add a worker that connects to the database, which configurations must be added in Compose? With `docker run`, which extra commands and checks would you have to add?
4. Why should passwords live in secret files rather than being written directly into `compose.yaml` or CLI commands saved in shell history?
5. Which parts of a stack does Compose help reproduce, and which factors can still vary across machines?

**Practical takeaway:** Multiple `docker run` commands are enough to **run** a set of containers; a Compose file helps teams **describe, rebuild, inspect, and operate** them as a single application. Understanding images, networks, volumes, and healthchecks at the Docker layer helps you read Compose accurately and troubleshoot effectively.
