# Hands-On: Connecting an Application, Database, and Private Network with Compose

In the **Running Multi-Container Applications with Docker Compose** chapter, a system typically comprises multiple components with distinct responsibilities: an application handling business logic, a database persisting state, and supporting services. Docker Compose describes these components in one configuration file, creates networks so they can communicate, mounts volumes to persist data, and controls the entire stack's lifecycle through a unified set of commands.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. This lesson builds a sample stack consisting of an API built from a Dockerfile and PostgreSQL using a prebuilt image. The API and database communicate over a private backend network; only the API publishes a port to the host; database data is kept in a named volume.

After this lesson, learners will be able to:

- Model an application, database, networks, and volumes inside one Compose project.
- Combine a service built from a Dockerfile with a service using a prebuilt image.
- Create a private network to restrict which components can reach the database.
- Use a service name as a hostname via Compose's internal DNS.
- Persist database data in a named volume across container lifecycles.
- Manage credentials using secret mounts suited to the environment.
- Declare healthchecks and readiness-based startup conditions.
- Start, inspect, update, stop, and clean up a stack without accidentally deleting data.

## 1. Multi-Container Application Model

A simple web application can be divided into:

- **API:** handles requests, business logic, and data queries.
- **Database:** stores stateful data, such as PostgreSQL.
- **Networks:** provide private connectivity between services.
- **Volumes:** keep database data outside the container's writable layer.

Hands-on architecture:

~~~mermaid
flowchart LR
    CLIENT["Dev machine / client"] -->|"127.0.0.1:8080"| API["api container"]
    subgraph COMPOSE["Docker Compose project"]
        API --- FRONT["frontend network"]
        API --- BACK["backend network (internal)"]
        DB["db container"] --- BACK
        DB --- VOL[("database-data volume")]
    end
~~~

The API joins both the `frontend` network and the `backend` network. The API port is published on the host's loopback interface for local client access. The database joins only the `backend` network and publishes no port to the host. The volume is attached to PostgreSQL's data directory.

This design reduces direct access paths to the database. Containers outside the `backend` network cannot use the database's service DNS name to connect over that Compose network.

## 2. Preparing the Project Layout

Example directory layout:

~~~text
catalog-stack/
  compose.yaml
  .env
  .gitignore
  secrets/
    db_password.txt
  api/
    Dockerfile
    .dockerignore
    package.json
    package-lock.json
    server.js
~~~

In this lab:

- `api` holds the application's source code and Dockerfile.
- `compose.yaml` describes services, networks, volumes, and secrets.
- `secrets/db_password.txt` holds the password used in the lab environment.
- `.dockerignore` restricts files sent to the build context.

Never commit real passwords, `.env` files containing credentials, or private keys to Git. In production, use a secret manager or secret delivery system appropriate to the deployment platform.

## 3. Creating a Dockerfile for the API

The example below uses Node.js to illustrate an application service. If your project uses Java, Go, Python, or another runtime, adapt the Dockerfile and startup command to your actual app.

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev

COPY . .

ENV NODE_ENV=production
ENV PORT=8080

USER node

EXPOSE 8080
CMD ["node", "server.js"]
~~~

The API must:

- Listen on `0.0.0.0` inside the container to accept connections across the container interface.
- Read the database hostname from the `DB_HOST` environment variable.
- Use internal port `5432` to connect to PostgreSQL.
- Read the password from the mounted secret file, if the application supports that configuration pattern.
- Expose a health endpoint such as `/health` to verify process and dependency health per application design.

If the server binds only `127.0.0.1` inside the container, other containers and port publishing cannot reach it. Always bind to the appropriate container interface.

### Limiting the Build Context

Create `api/.dockerignore`:

~~~text
node_modules
.git
.env
secrets
*.pem
*.key
coverage
dist
~~~

Adjust this list to match your project structure. The goal is avoiding sending host-installed dependencies, old build outputs, or unnecessary credentials to the builder.

## 4. Creating the Database Secret File

Create a password file for the lab environment:

~~~bash
mkdir -p secrets
printf '%s' 'replace-with-a-local-development-password' > secrets/db_password.txt
~~~

On Linux, restrict read permissions:

~~~bash
chmod 600 secrets/db_password.txt
~~~

On Windows, use filesystem ACLs to restrict which accounts can read the file. File-backed secrets in Docker Compose are mounted into containers per secret config; storing and securing source files remains the operator's responsibility.

Add paths to `.gitignore`:

~~~text
secrets/
.env
~~~

Local Compose secrets typically read from files and mount them into authorized services. This is convenient for development and single-host Docker setups, yet it does not turn source files into a centralized secret manager.

## 5. Declaring the Stack in `compose.yaml`

Create `compose.yaml`:

~~~yaml
services:
  api:
    image: local/catalog-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      PORT: "8080"
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: catalog
      DB_USER: catalog
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - database-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: unless-stopped

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  database-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is the core configuration of the lab. Each section plays a clear role:

| Component | Configuration | Purpose |
|---|---|---|
| API image | `image` and `build` | Assign local image tag and build from Dockerfile |
| Database image | `postgres:16` | Use published PostgreSQL image |
| `frontend` | `bridge` | Connects API with clients via port publishing |
| `backend` | `bridge`, `internal` | Private network for API and database |
| `database-data` | named volume | Persists PostgreSQL data |
| `db_password` | file-backed secret | Supplies password only to services needing it |
| `healthcheck` | `pg_isready` | Verifies PostgreSQL is ready for connections |

## 6. Understanding the `frontend` and `backend` Networks

Compose creates dedicated networks for the project. In this setup:

- The API joins `frontend` and `backend`.
- The database joins only `backend`.
- Clients from the host reach the API via the published port.
- The API reaches the database via hostname `db` on the `backend` network.
- The database publishes no ports and is not connected to `frontend`.

`backend` specifies `internal: true`. This network is created to isolate external outbound connectivity per Docker Engine's behavior. The database still communicates with the API because both attach to `backend`.

Having `frontend` and `backend` networks does not imply `frontend` is the public Internet. In the example, API port publishing binds only to `127.0.0.1` on the host, so only the local host can access it over loopback. If remote hosts need access, update the bind address deliberately and configure firewalls.

### Service Name as Hostname

Compose provides internal DNS for services on a shared network. Here, the API uses:

~~~text
DB_HOST=db
DB_PORT=5432
~~~

`db` resolves to the database container's address on `backend`. Never use `localhost` for the API to reach the database because `localhost` inside the API container refers to the API container itself.

Never hardcode container IPs. IPs can change when containers recreate; service names remain stable within Compose networks.

### Why Does the Database Not Publish a Port?

The database only needs connections from the API on `backend`. Omitting:

~~~yaml
ports:
  - "5432:5432"
~~~

avoids exposing the database port directly on the host. If an admin tool is needed from the dev machine, run a client container attached to `backend` or temporarily publish the port strictly on host loopback in a controlled environment.

## 7. Volumes Protect Database Data

Inside service `db`:

~~~yaml
volumes:
  - database-data:/var/lib/postgresql/data
~~~

`database-data` is a Compose-managed named volume. PostgreSQL writes data to `/var/lib/postgresql/data` inside the container; Docker stores that data on the volume outside the container's writable layer.

When the database container is replaced:

- The old container can be removed.
- The PostgreSQL image can be upgraded according to plan.
- The `database-data` named volume remains intact unless deleted.
- The new container reattaches the volume at the same destination to read existing data.

Do not arbitrarily change the destination path when upgrading images. PostgreSQL images can follow version-specific data directory conventions; review image docs and upgrade procedures before changing major versions.

Inspect the volume:

~~~bash
docker compose exec db sh -c 'ls -ld /var/lib/postgresql/data'
docker volume ls
docker volume inspect project_database-data
~~~

Replace `project` with the actual Compose project name. Volume names usually carry the project prefix; use `docker volume ls` or `docker compose config` to confirm the exact name.

## 8. Granting Secrets Specifically to API and Database

In Compose, secrets are declared at the top level:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Then only services needing the secret declare:

~~~yaml
secrets:
  - db_password
~~~

Inside the container, secrets typically mount at `/run/secrets/db_password`. Official PostgreSQL images support `POSTGRES_PASSWORD_FILE` to read the password from a file. The API app must include logic to read `DB_PASSWORD_FILE`; that variable is a sample application convention, not an automatic feature of every image.

Avoid passing passwords directly on command lines whenever possible, as values can appear in shell history or process listings. Likewise, never bake secrets into images via Dockerfiles.

## 9. Healthcheck and Startup Order

A `running` container does not guarantee the service inside is ready. A database needs time to initialize, check its filesystem, and begin accepting connections.

Healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s
~~~

`pg_isready` tests whether PostgreSQL is accepting connections.

The API declares:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

Compose waits for `db`'s healthcheck to report `healthy` before creating or starting the API under this dependency condition. This controls startup order, not continuous database health across the application's entire lifecycle.

Applications should still implement retry/backoff when connecting to the database, as the database can restart or lose connectivity after the API is already running.

## 10. Validating Configuration Before Startup

From the directory containing `compose.yaml`:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

These commands verify YAML syntax, service names, and merged Compose settings. Avoid sharing resolved output if it contains sensitive information.

Verify referenced files:

~~~bash
test -f api/Dockerfile
test -f secrets/db_password.txt
~~~

In PowerShell, you can run:

~~~powershell
Test-Path api/Dockerfile
Test-Path secrets/db_password.txt
~~~

If a context path, Dockerfile, or secret file is missing, Compose can fail before creating the stack.

## 11. Building the API and Pulling the Database Image

Build the API service:

~~~bash
docker compose build api
~~~

Pull the PostgreSQL image:

~~~bash
docker compose pull db
~~~

Inspect images:

~~~bash
docker compose images
docker image inspect local/catalog-api:dev
docker image inspect postgres:16
~~~

The API is built from context `./api` and tagged `local/catalog-api:dev`. The database uses `postgres:16` from a registry or existing local image store.

In offline environments, preload the PostgreSQL image and base images required for building the API via a controlled artifact distribution process. `pull_policy: never` can prevent Compose from trying to pull once images exist locally.

## 12. Starting the Full Stack

Run:

~~~bash
docker compose up -d
~~~

Compose will:

1. Create `frontend` and `backend` networks if they do not exist.
2. Create the `database-data` named volume if it does not exist.
3. Create database and API containers per configuration.
4. Wait for the database healthcheck condition before starting the API.
5. Publish the API port on host loopback.

Check status:

~~~bash
docker compose ps
docker compose ps --all
~~~

View logs:

~~~bash
docker compose logs --tail=100 db
docker compose logs --tail=100 api
~~~

Follow live logs:

~~~bash
docker compose logs -f api db
~~~

If the API fails to come up, inspect database logs first to see whether the healthcheck, credentials, or volume initialization had an issue.

## 13. Checking Networks and Internal DNS

List networks:

~~~bash
docker network ls
docker compose ps
~~~

Inspect the `backend` network, replacing the name with the actual listed name:

~~~bash
docker network inspect project_backend
~~~

Confirm `db` is attached to `backend` and `api` is attached to both networks.

From the API container, test DNS:

~~~bash
docker compose exec api getent hosts db
~~~

If the API image lacks `getent`, use another DNS tool or a diagnostic container attached to the same `backend` network.

Test the PostgreSQL port from the API:

~~~bash
docker compose exec api sh -c 'nc -vz db 5432'
~~~

This requires `netcat` inside the image. If production images omit it, use a separate debug container on `backend`. Never add debug utilities to production images solely for a one-off check.

## 14. Testing API and Database Connectivity

From the host, call the API:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

If the app provides a health endpoint, its response should reflect application health as defined by that endpoint. HTTP 200 alone does not prove every database query succeeds if the health endpoint checks only the process.

Test the database using `psql` inside the service:

~~~bash
docker compose exec db psql -U catalog -d catalog -c "SELECT 1;"
~~~

Alternatively, have the API application run a test query configured via the secret file. Inspect API logs to verify it connected to host `db` and database `catalog`.

## 15. Database Cannot Be Accessed Directly from the Host

In the current configuration, `db` has no `ports`. Therefore, running the following from the host will fail to connect:

~~~bash
psql -h 127.0.0.1 -p 5432 -U catalog -d catalog
~~~

That is intentional private-network isolation: the database accepts connections only from containers on `backend`.

To run administrative commands, execute `psql` inside the database container:

~~~bash
docker compose exec db psql -U catalog -d catalog
~~~

Or run a temporary client container on `backend` with the same secret and delete the container afterward. There is no need to expose the database port on all interfaces simply for an admin task.

If host access is required during development, bind the port strictly to loopback:

~~~yaml
db:
  ports:
    - "127.0.0.1:5432:5432"
~~~

This is a deliberate choice for local development. Remove it in environments where the database must remain purely internal.

## 16. Checking Volumes and Data Persistence

Inspect the database mount:

~~~bash
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q db)"
~~~

Confirm:

- Type is `volume`.
- Source points to the project's named volume.
- Destination is PostgreSQL's data directory.
- Mount is not read-only.

You can insert test data via the API or `psql`, then recreate the database container:

~~~bash
docker compose up -d --force-recreate db
~~~

Check the data again once the database is healthy. Recreating the container does not delete the named volume as long as the config still references the same volume.

Do not run `docker compose down -v` when you intend to retain `database-data`. Normal `down` removes project containers and networks while preserving named volumes.

## 17. Updating Services and Configuration Changes

When the API source changes:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

`--no-deps` avoids restarting the API's dependencies when only the API needs updating. Use it only when the database and dependencies are healthy and unchanged.

When Compose configuration changes or services need recreation:

~~~bash
docker compose up -d
~~~

Compose compares configuration and updates affected containers. Volumes remain intact if names and declarations stay unchanged.

When upgrading a PostgreSQL major version, never just swap the image tag. Read PostgreSQL's upgrade guide, verify data format compatibility, take backups, and plan migrations. Newer database images often refuse to start against data directories created by an older major version.

## 18. Stopping the Stack and Safe Cleanup

Stop and remove project containers and networks:

~~~bash
docker compose down
~~~

Named volumes are kept by default. You can start again with:

~~~bash
docker compose up -d
~~~

Delete volumes only when intentionally discarding data:

~~~bash
docker compose down -v
~~~

This deletes Compose-managed named volumes and associated anonymous volumes. Before running it, confirm the project, volumes, and backup state. Never place this command in default cleanup scripts if volumes hold data to retain.

Check volumes before and after:

~~~bash
docker volume ls
docker volume inspect project_database-data
~~~

Replace `project` with the real Compose project name.

## 19. Backing Up Before Major Changes

Named volumes preserve data across container lifecycles, yet they do not replace backups. Volumes can still be deleted accidentally, suffer filesystem corruption, or be altered by migrations.

Before upgrading:

- Use a consistent database backup utility.
- For PostgreSQL, consider `pg_dump` or physical backup methods suited to dataset size and recovery objectives.
- Verify backups are readable and run test restores in an isolated environment.
- Record image version, schema state, and backup timestamp.
- Pause or coordinate writers to avoid inconsistent backups.

Never merely tar the data directory of an active database without consistent snapshots or backup tooling. A raw filesystem archive can capture files in an inconsistent state.

## 20. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| API cannot resolve `db` | Services lack a shared network or wrong service name | `docker compose config`, `network inspect` |
| Connection refused to `db:5432` | PostgreSQL not yet listening, wrong port, or not healthy | `logs db`, healthcheck, `pg_isready` |
| API reports authentication failed | Secret mismatch or app reads wrong file | Check secret source, `DB_PASSWORD_FILE`, and logs |
| API fails to start because `db` is unready | Missing healthcheck/`depends_on` condition or missing app retries | `compose config`, logs, and retry logic |
| Host access to `db:5432` fails | Database publishes no port | Expected behavior; use `exec` or a client on `backend` |
| API unreachable from host | Wrong port mapping, bind address, or app listens only on `localhost` in container | `docker compose ps`, `logs api`, listener |
| Database loses data after recreation | Data not inside named volume or volume name changed | `docker inspect` Mounts, `docker volume ls` |
| Permission denied on data directory | Mismatched UID/GID or owner/mode | `id`, `stat`, `logs db` |

When troubleshooting, step through configuration, networks, DNS, listeners, authentication, and data in order. Avoid changing multiple layers simultaneously, which obscures the root cause.

## 21. Common Misconceptions

**"Services in Compose must publish ports to call each other."** Containers on the same network call each other by service name and container port. Port publishing is for connections from outside the network.

**"Use `localhost` for the API to call the database."** `localhost` inside the API container is the API itself. Use service name `db` on the shared network.

**"`depends_on` guarantees the database stays ready."** `depends_on` orders startup and can wait for a healthcheck with the right condition. Applications still must handle disconnects after startup.

**"Not publishing a port means the database has no network."** The database still has the `backend` network and the API can still connect.

**"An internal network is a complete firewall."** Internal networks restrict connectivity per Docker network behavior, yet they do not replace authentication, TLS, host firewalls, and application-level access controls.

**"`Compose down` deletes data."** `down` preserves named volumes by default. Only `down -v` requests removing Compose-scoped volumes.

**"Having a volume means data is backed up."** Volumes only decouple data from containers. Backups, restore testing, and retention policies are still needed.

**"A healthy `db` container means API business queries will succeed."** Database healthchecks verify only one readiness aspect. Verify application-level connections and queries separately.

## 22. Comprehensive Hands-On Exercise

Follow this sequence:

1. Create the `catalog-stack` structure with `api`, `compose.yaml`, and `secrets`.
2. Write the API Dockerfile and an appropriate `.dockerignore`.
3. Create the database password secret file and restrict read permissions.
4. Declare service `api` built from Dockerfile and service `db` using the `postgres` image.
5. Declare `frontend` network and `backend` network with `internal: true`.
6. Attach `db` only to `backend`; attach `api` to both networks.
7. Do not publish the database port; publish only the API on host loopback.
8. Attach named volume `database-data` to PostgreSQL's data directory.
9. Declare a `healthcheck` and `depends_on` condition `service_healthy`.
10. Run `docker compose config --quiet` to validate configuration.
11. Build the API, pull PostgreSQL, and run `docker compose up -d`.
12. Inspect services, health, logs, DNS for `db`, and port `5432` connectivity from `api`.
13. Insert a test record in the database via the API or `psql`.
14. Recreate the database container and verify data remains intact.
15. Run `docker compose down` and then `up` again, confirming the volume remains attached.
16. Verify the database publishes no host port.

Expected outcomes:

- The API is reachable at `127.0.0.1:8080`.
- The API resolves hostname `db` and connects to PostgreSQL over `backend`.
- The database publishes no port on the host.
- Data in `database-data` survives container recreation.
- The stack can stop and restart without losing the named volume.

## 23. Check Your Understanding

Explain or demonstrate the following scenarios:

1. Why must the API and database share a network to communicate by service name?
2. Why does the database need no `ports` declaration if only the API accesses it?
3. If the API joins both `frontend` and `backend` while the database joins only `backend`, can a client on `frontend` connect directly to the database over `backend`?
4. How does `internal: true` change the `backend` network's properties, and which security layers remain necessary?
5. Why should `DB_HOST` be `db` instead of a container IP or `localhost`?
6. How does a `pg_isready` healthcheck differ from the container `running` state?
7. Why does `depends_on` with `service_healthy` still not replace retry logic inside the API?
8. If the project name changes, how can Compose create a new volume, and how do you keep volume names stable?
9. Why should you avoid publishing a database port on all interfaces in a stack where only the API accesses it?
10. After recreating the database container, what should you inspect to prove data remained intact?

## 24. Key Takeaways

- Compose integrates services, images, networks, volumes, secrets, and healthchecks in one repeatable deployment model.
- Services on a shared network call one another by service name; port publishing is unnecessary for internal communication.
- An internal `backend` network restricts database reachability to services connected to that network.
- Publish ports only for components needing host access; keep databases entirely on the backend network.
- Named volumes retain database data across container lifecycles, provided volume names and mount destinations stay stable.
- Secret files must be protected on the host and granted only to services that need them; never bake credentials into images.
- Healthchecks and `depends_on` govern startup order, while applications still need retries when dependency states change.
- Verify config, services, networks, DNS, health, volumes, and logs after startup or updates.
- Backups and restore testing are separate requirements; named volumes do not replace a backup strategy.
- Cleanup must distinguish `docker compose down` from `docker compose down -v` to prevent unintentional data loss.
