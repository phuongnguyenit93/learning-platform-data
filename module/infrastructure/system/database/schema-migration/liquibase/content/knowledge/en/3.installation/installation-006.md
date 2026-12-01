# Preparing a Practice Database with Docker Compose

To learn and verify Liquibase, you first need a database that can be recreated quickly, retains data across restarts, and has a clear way to inspect its status. Docker Compose lets you describe the database, connection port, environment variables, storage volume, and health check in a single configuration shared across the team. Each learner can spin up the exact same local environment without installing the database management system directly on their host machine.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the practice database is where you test schema and data changes using changelogs, changesets, preconditions, checksums, and rollbacks, while also checking how Liquibase coordinates with multiple environments, Spring Boot, and CI/CD. This lesson uses PostgreSQL as a concrete example. The principles of containers, volumes, networking, and readiness also apply to other DBMSs, though the image, initialization variables, ports, and check commands must change to match the chosen database.

## 1. Objectives and Practice Environment Architecture

The local environment needs to satisfy these requirements:

- Initialize the database consistently using configuration that can be stored alongside the repository.
- Decouple data from the container lifecycle so containers can be stopped or recreated without losing data.
- Provide a health check to know when the database is ready to accept connections.
- Be reachable from Liquibase CLI or a Spring Boot application running on the host machine.
- Be reachable from other containers on the same Compose network by service name.
- Make it easy to view logs, inspect data, and intentionally wipe data when starting an exercise over.

The basic model consists of one PostgreSQL service, one named volume for the data directory, and one port published on the host:

~~~text
Development machine
  |
  | localhost:5432
  v
Docker Compose
  |
  +-- service: db
        |
        +-- PostgreSQL
        |
        +-- named volume: liquibase_pgdata

Liquibase CLI / Spring Boot running on host
  |
  +-- JDBC: jdbc:postgresql://localhost:5432/liquibase_lab

Application running in Compose network
  |
  +-- JDBC: jdbc:postgresql://db:5432/liquibase_lab
~~~

There are two connection addresses to distinguish. Programs running directly on the development machine use `localhost` and the published host port. Another container inside the same Compose project uses the service name `db` and internal port `5432`. Inside the database container, `localhost` refers only to that container itself; never use `localhost` to call another database service.

## 2. Preparing Docker and Docker Compose

Install Docker Desktop on Windows or Docker Engine with the Docker Compose plugin on Linux/macOS. On Windows, Docker Desktop typically runs Linux containers via WSL 2. After installing, start the Docker Engine and open a terminal in the project directory.

Verify the CLI and daemon:

~~~bash
docker --version
docker compose version
docker info
~~~

The first two commands confirm the CLI and Compose plugin are available. `docker info` checks whether the client can communicate with the Docker Engine. If it reports it cannot connect to the daemon, start Docker Desktop or the Docker service before running Compose.

Use `docker compose` (the modern Compose plugin) and validate configuration syntax on your actual machine with `docker compose config`. If the team uses an older environment, confirm that the installed version supports the attributes in the Compose file.

## 3. Creating the Compose Configuration for PostgreSQL

In the exercise working directory, create a file named `compose.yaml` with the following contents:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ${DB_NAME:-liquibase_lab}
      POSTGRES_USER: ${DB_USER:-liquibase}
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    ports:
      - "${DB_PORT:-5432}:5432"
    volumes:
      - liquibase_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    restart: unless-stopped

volumes:
  liquibase_pgdata:
~~~

Key parts of this configuration:

- `services.db` declares a database service named `db`. The service name is also the DNS name usable by containers on the same network.
- `image` selects the PostgreSQL image. For example, using the `16-alpine` major branch provides a stable environment along a major version. In team projects, pin a patch version or image digest so everyone pulls the exact same image; upgrading major versions requires a dedicated data upgrade plan.
- `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` are initialization variables for the official PostgreSQL image. They create the initial database and user when the data directory is empty.
- `ports` maps the host port to the PostgreSQL port inside the container. By default, the host uses `5432`, while the container continues listening on `5432`.
- `volumes` attaches a named volume to the data directory. Data persists after the container is removed and recreated.
- `healthcheck` runs `pg_isready` to verify whether PostgreSQL is ready to accept connections. Compose marks the service `healthy` once checks pass.
- `restart` allows the container to restart automatically when the Docker Engine recovers. For exercises, you can omit this field if you want every start to be initiated manually by the learner.

There is no need to declare a top-level `version` field in modern Compose files. Compose follows the Compose Specification and interprets the structure according to the installed version.

### 3.1. Declaring Local Environment Variables

Create a `.env` file in the same directory as `compose.yaml`:

~~~dotenv
DB_NAME=liquibase_lab
DB_USER=liquibase
DB_PASSWORD=replace-with-a-local-only-password
DB_PORT=5432
~~~

Compose automatically reads `.env` to substitute variable expressions in the configuration file. Replace the sample password with a unique value for your practice machine. This file is for local use only; never push real passwords to Git, expose them in logs or screenshots, or reuse production passwords.

Add `.env` to `.gitignore`:

~~~gitignore
.env
~~~

If you want to share the configuration structure, the team can store a `.env.example` file containing only sample values and no secrets. Each member copies it to `.env` and fills in their local values. There is no need to create `.env.example` if the repository already follows another configuration convention.

The required-variable syntax in Compose mandates that `DB_PASSWORD` be supplied; if missing, Compose raises an error immediately when parsing the configuration. This avoids accidentally initializing a database with an empty password. Default-value syntax provides fallback values when a variable is unset or empty; distinguish these two behaviors carefully when configuring environments.

### 3.2. Why Must You Use a Named Volume?

Containers are replaceable runtime units. If a database is stored only in the container's writable filesystem layer, deleting the container destroys all data. A named volume separates the data directory from the container:

~~~yaml
volumes:
  - liquibase_pgdata:/var/lib/postgresql/data
~~~

`liquibase_pgdata` is managed by Docker and mounted by Compose at PostgreSQL's data path. When you run `docker compose down`, the project's containers and networks are removed, while the named volume remains by default. When you run `docker compose up` again, the new container reuses the existing volume.

This property is vital when practicing Liquibase: history in DATABASECHANGELOG and migrated structures survive container recreation. If the volume is deleted, the database returns to a fresh initialization state and Liquibase will re-run changesets against an empty database.

Never attach the same PostgreSQL data directory to multiple simultaneously running database containers. A named volume is not a database replication mechanism; only one appropriate PostgreSQL process should manage that data directory.

## 4. Validating the Configuration and Starting the Database

From the directory containing `compose.yaml`, verify that Compose can read variables and configuration:

~~~bash
docker compose config --quiet
~~~

If there are no errors, start only the database service:

~~~bash
docker compose up -d db
~~~

`-d` runs the container in the background. The first run may pull the image if it is not yet cached locally. Check status:

~~~bash
docker compose ps
docker compose logs --tail=100 db
~~~

Wait for the status column to show `healthy` if a health check is configured. A `running` state only indicates the container process is running; it does not confirm the database has finished initializing or is accepting connections. To follow startup progress, use:

~~~bash
docker compose logs -f db
~~~

Press `Ctrl+C` to exit log streaming; this does not stop the container.

You can check readiness directly inside the container:

~~~bash
docker compose exec db pg_isready -U liquibase -d liquibase_lab
~~~

And run a SQL query:

~~~bash
docker compose exec db psql -U liquibase -d liquibase_lab -c "SELECT current_database(), current_user, version();"
~~~

The result should show the current database as `liquibase_lab`, user as `liquibase`, and the running PostgreSQL version. If a PostgreSQL client is installed on the host, you can also connect from the host with `psql -h localhost -p 5432 -U liquibase -d liquibase_lab`; the client will prompt for a password. If `psql` is not installed on the host, use `docker compose exec` as shown above or a database administration tool that supports PostgreSQL.

## 5. Understanding Ports and Connection Addresses

Connection details depend on where the Liquibase process or application runs:

| Where the Client Runs | Host | Port | Example JDBC URL |
|---|---|---:|---|
| Development machine (host) | `localhost` | 5432 | `jdbc:postgresql://localhost:5432/liquibase_lab` |
| Container on same Compose network | `db` | 5432 | `jdbc:postgresql://db:5432/liquibase_lab` |
| Another machine on the LAN | Docker host address permitted to access | Published port | Open only when needed and properly firewalled |

The `5432:5432` mapping forwards port `5432` on the host to port `5432` inside the container. If a local PostgreSQL installation on your machine already occupies port `5432`, update `.env` to:

~~~dotenv
DB_PORT=5433
~~~

Then recreate or restart the service with the new configuration. Clients running on the host must use `localhost:5433`; clients inside the Compose network continue using `db:5432` because the internal port has not changed.

Do not use a container IP address as a fixed connection address. Container IPs can change when Compose recreates containers; the service name `db` is resolved by Docker DNS within the project network and is far more stable.

## 6. Connecting Liquibase to the Practice Database

Liquibase needs a JDBC URL, the corresponding driver, a username, and a password with appropriate privileges. For PostgreSQL, the basic JDBC URL is:

~~~text
jdbc:postgresql://localhost:5432/liquibase_lab
~~~

When Liquibase runs on the host, the URL uses `localhost` and the host port. When Liquibase runs inside a container attached to the same Compose network, the URL uses `db:5432`. Change only the host address based on where the client runs; the database name and credentials must still match the initialized setup.

Liquibase manages history tables such as DATABASECHANGELOG and DATABASECHANGELOGLOCK automatically when running against a suitable database. There is no need to create these two tables manually with SQL before running migrations. Let the changelog manage the application schema; Liquibase's internal tables track deployment state.

Before applying the first migration, verify:

1. The target database is the intended local practice database.
2. The JDBC URL points to the right host and port for where Liquibase runs.
3. The username and password match the initialized database.
4. The user has privileges to create the objects required by changesets.
5. The root changelog is correctly specified and included files exist in the application or working directory.

When using Spring Boot with Liquibase, you can configure the corresponding properties in a local profile:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/liquibase_lab
spring.datasource.username=liquibase
spring.datasource.password=${DB_PASSWORD}
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
~~~

An application running on the host uses `localhost`. If the application is packaged as a service in the same Compose file, the URL must switch to `jdbc:postgresql://db:5432/liquibase_lab`. `DB_PASSWORD` must be provided to the Spring Boot process from its runtime environment; the placeholder syntax above is Spring's configuration mechanism, not Compose automatically forwarding variables into a host process.

If adding the application to Compose, declare a readiness-conditioned dependency:

~~~yaml
services:
  app:
    # application image or build
    depends_on:
      db:
        condition: service_healthy
    environment:
      SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/liquibase_lab
~~~

`depends_on` with `service_healthy` tells Compose to wait until the database health check passes before starting the dependent service. This handles basic startup ordering, though the application should still handle connection retries if the database restarts or experiences temporary network interruptions.

## 7. Distinguishing Container Initialization from Liquibase Migrations

The official PostgreSQL image supports `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and the initialization script directory `/docker-entrypoint-initdb.d`. These settings and scripts are applied only when PostgreSQL initializes an empty data directory for the very first time.

This means:

- Changing `POSTGRES_PASSWORD` in `.env` after the volume already contains a database does not automatically change the existing user's password.
- Changing `POSTGRES_DB` does not automatically create a new database in an already-initialized volume.
- Adding scripts to `/docker-entrypoint-initdb.d` after the initial bootstrap does not cause those scripts to run.
- Recreating the container while preserving the named volume is not the same as creating a fresh database.

This is a frequent source of confusion during practice. If you need to change a password or create an additional database inside an existing volume, use appropriate administrative SQL commands such as `ALTER ROLE` or `CREATE DATABASE` with the required privileges. If you want to start completely fresh in a learning environment and accept losing existing data, delete the volume as described in the cleanup section.

Scripts in `/docker-entrypoint-initdb.d` are suitable for initial environment bootstrapping, such as creating extensions or sample lab databases. They do not replace changelogs. Schema and data changes belonging to the application lifecycle should be expressed as changesets so Liquibase tracks them, verifies checksums, and records history on every database.

## 8. Preparing the Database for Liquibase Exercises

A fresh database typically starts with the database and user initialized by the image and no business schema yet. This is a convenient state for learning how Liquibase creates tables, constraints, and data.

A sensible practice sequence:

1. Start PostgreSQL and confirm the health check succeeds.
2. Connect to `liquibase_lab` and verify the user and database are correct.
3. Choose the application schema to use, such as `public` for the first exercise or a dedicated schema like `app`.
4. Configure Liquibase to point to the database and root changelog.
5. Preview changes using the SQL preview command or task supported by your Liquibase version.
6. Run the migration in the local environment.
7. Inspect the structure and data using `psql` or a database admin tool.
8. Read the Liquibase history tables to confirm the changesets were recorded.

After the first migration, you can query the history tables (PostgreSQL folds unquoted identifiers to lowercase):

~~~sql
SELECT id, author, filename, dateexecuted, exectype
FROM databasechangelog
ORDER BY orderexecuted;

SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

Column names can vary depending on Liquibase version and configuration, so check the actual table schema if a query does not match. The lock table usually holds one row representing lock state. Never edit history tables directly to force Liquibase to skip migrations; manual changes there can desynchronize changelog state from the database.

If a separate schema is required, you can create the schema in an initial changeset and configure Liquibase to use the appropriate schema. Separate the application's default schema from the schema holding Liquibase tracking tables if the team wants metadata isolated from business objects. Do not pre-create DATABASECHANGELOG manually unless executing a separately documented and controlled administrative procedure.

## 9. Persistent Data, Backups, and Resetting the Environment

A named volume preserves data across container lifecycles, but it is not a replacement for backups. In exercises, data may be disposable; for data you need to keep, take a backup before testing migrations that might delete or transform data.

You can export the database using `pg_dump` inside the container and redirect output to the host. The example below shows a Bash-style shell command:

~~~bash
docker compose exec -T db pg_dump -U liquibase -d liquibase_lab > liquibase_lab_backup.sql
~~~

Restore commands should be tested on a separate target database and verified after recovery. Never treat merely having a dump file as proof of a usable backup; check file size, read permissions, and actual restorability.

Lifecycle management commands:

~~~bash
# Stop the container while keeping the container and volume
docker compose stop db

# Start the stopped service again
docker compose start db

# Remove project containers and network; named volume is preserved
docker compose down

# List Docker volumes
docker volume ls
~~~

To start over from an empty database, `docker compose down --volumes` deletes named volumes managed by Compose for the project as well. This is a destructive operation. Use it only after confirming the exact Compose project, the exact volume, and that no data needs to be retained. Afterward, `docker compose up -d db` initializes a fresh database from the current variables.

On machines with multiple Compose projects, actual volume names are typically prefixed with the project name. Using consistent project names helps avoid deleting the wrong volume; never guess volume names when deleting. Before deleting, inspect `docker compose config` and `docker volume ls` to confirm resources belong to the right lab.

## 10. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check and Resolve |
|---|---|---|
| `docker compose` fails to run | Compose plugin not installed or terminal cannot find Docker CLI | Check `docker --version`, `docker compose version`; install or update Docker accordingly |
| Docker daemon not responding | Docker Desktop is not running or Docker Engine has not started | Start the daemon and verify with `docker info` |
| Port 5432 already in use | Local PostgreSQL or another container occupies the host port | Change `DB_PORT` to `5433`, restart, and update the host JDBC URL |
| Container running but not healthy | Database still initializing, wrong user/database in health check, or PostgreSQL error | Check `docker compose logs db`, verify init variables and `pg_isready` command |
| `password authentication failed` | User/password does not match the existing cluster in the volume | Verify `.env`; remember changing init variables does not modify users already created in the volume |
| `database does not exist` | Database name mismatch or init variables only applied on first boot | Check database name in URL and list databases via `psql` |
| Host cannot connect | Port not published, wrong host port, or firewall blocking | Check `docker compose ps`, port mapping, and JDBC URL |
| Application container cannot find database | Client runs inside a container but uses its own loopback address | Use service hostname `db` and internal port `5432` |
| Liquibase reports lock is held | Another migration process is running or a stale lock remained after failure | Check pipelines, processes, and logs first; only release lock after confirming no migration is active |
| Changelog ran, config edit had no effect | Existing volume still holds initialized database; init scripts do not re-run | Use SQL or a new changeset to modify the current state |

When investigating errors, start from the lowest layer: Docker daemon, container status, database logs, readiness, ports, and authentication. Once a direct SQL connection succeeds, check JDBC configuration, Liquibase, and changesets. Stepping layer by layer distinguishes local infrastructure issues from connectivity or migration errors.

## 11. From Local Lab to Shared Configuration

The Compose setup in this lesson is intended for learning and local development. Before using it in CI or shared environments, the team must make additional operational decisions:

- Pin image versions or digests, roll out updates in a controlled manner, and rehearse PostgreSQL upgrades.
- Move credentials into a secret manager or platform secret mechanism; never store secrets in the repository.
- Restrict database port exposure to only what is necessary. If only host-local clients need access, bind the port to loopback such as `127.0.0.1:5432:5432` instead of publishing on all interfaces.
- Choose volumes and backup policies suitable for the deployment environment; a local named volume is not a production storage solution.
- Separate the migration account with DDL privileges from the runtime account that only needs business data access.
- Ensure health checks, logging, monitoring, retries, and tested recovery procedures are in place.
- Let the pipeline orchestrate migrations in a controlled manner; avoid having multiple replicas or jobs run migrations concurrently.
- Test changelogs against the exact DBMS and database version used in the target environment.

Locally, a simple account lets learners focus on Liquibase. When moving to staging or production, review privileges, secrets, networking, backups, backward compatibility, and deployment workflows. Never copy lab passwords, open ports, or volume policies verbatim into real environments.

## 12. Completion Checklist Before Learning Migrations

| Item | Passing Condition |
|---|---|
| Docker | Docker CLI communicates with Docker Engine |
| Compose | `docker compose config --quiet` reports no errors |
| Container | `db` service is in `running` and `healthy` state |
| Database | Can connect to `liquibase_lab` with the configured user |
| Readiness | `pg_isready` returns accepting-connections status |
| Storage | Named volume is mounted to PostgreSQL's data directory |
| Address | Host uses `localhost:DB_PORT`; container on same network uses `db:5432` |
| Local security | `.env` is not committed; password is for lab use only |
| Liquibase | JDBC URL, driver, changelog, and database privileges are properly configured |
| Repeatability | Stopping/recreating the container preserves data when the volume is not deleted |

Once these conditions are met, the database is ready for Liquibase exercises. Learners can start with table-creation changesets, move on to adding constraints and reference data, and then verify preconditions, checksums, rollbacks, and deployment history on the same database. Compose provides a reproducible database environment; Liquibase manages changes inside the database through versioned history.
