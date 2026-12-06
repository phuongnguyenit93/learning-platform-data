# Relationships Between Project, Service, Container, Image, Network, and Volume in Docker Compose

A multi-component application typically needs to run several independent processes: a web frontend, an API, a database, and supporting services. **Docker Compose** lets you describe these components and their relationships in a `compose.yaml` file, then bring up and manage the entire stack with `docker compose` commands.

To understand Compose properly, you need to distinguish six objects: **project, service, container, image, network, and volume**. They belong to different layers: a project groups an application; a service describes a component; an image is a software template; a container is a specific running instance; a network handles connectivity; and a volume preserves persistent data.

## 1. The Big Picture

| Concept | Answers the question | Example |
| --- | --- | --- |
| **Project** | "Which resources belong to the same Compose application?" | `compose-lab` |
| **Service** | "What components does the application need and how do they run?" | `db`, `adminer` |
| **Image** | "What template is the software packaged from?" | `postgres:16-alpine` |
| **Container** | "Which process is actually running?" | `compose-lab-db-1` |
| **Network** | "Which containers can communicate, and by what names?" | `compose-lab_backend` |
| **Volume** | "Which data must survive after a container is replaced?" | `compose-lab_pgdata` |

Diagram illustrating a project with two services, each running one container:

```mermaid
flowchart TD
    P["Project: compose-lab"] --> S1["Service: adminer"]
    P --> S2["Service: db"]
    S1 --> C1["Container: compose-lab-adminer-1"]
    S2 --> C2["Container: compose-lab-db-1"]
    I1["Image: adminer:4"] --> C1
    I2["Image: postgres:16-alpine"] --> C2
    C1 --- N["Network: compose-lab_backend"]
    C2 --- N
    C2 --- V["Volume: compose-lab_pgdata"]
```

When running `docker compose up`, Compose reads the **project** declarations, prepares the **images**, creates **containers** according to each **service** configuration, attaches them to **networks**, and mounts **volumes**. Docker Engine is the component that directly creates and operates those resources.

**Important distinction:** project and service are declarative and management concepts; image is the template for creating containers; container, network, and volume are runtime resources. Do not treat them as six names for the same object.

## 2. Project: Grouping and Isolating a Stack

A **Compose project** is the shared management scope for an application. Two teams can use the same `compose.yaml` with the same `db` service name, yet run with two different project names to obtain two isolated sets of resources.

You can set the project name directly in the file:

```yaml
name: compose-lab
```

Or specify the name at runtime:

```bash
docker compose -p compose-lab up -d
```

The `-p` option takes precedence over the `name` field. Compose also supports `COMPOSE_PROJECT_NAME`; if no explicit name is given, it typically derives the name from the project directory.

With the name `compose-lab`, Compose generally names resources according to this convention:

- First container of `db`: `compose-lab-db-1`.
- Declared network `backend`: `compose-lab_backend`.
- Declared named volume `pgdata`: `compose-lab_pgdata`.

These are examples of default naming, not a fixed contract: names can differ if resources are configured with `name`, `external`, or special deployment setups. Applications should connect via **service name** rather than relying on auto-generated container names.

Projects help run two stacks side by side, manage logs, and clean up resources as a unit. However, a project does not isolate external resources such as **host ports**: two projects publishing port `8080` on the same host address will still conflict.

## 3. How Does a Service Differ from an Image and a Container?

### 3.1. A Service Is a Declaration

In Compose:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
```

`db` is the **service name**. It describes which image to use, which environment variables to supply to the program, where data is mounted, and which networks the container should join. A service is not yet a running process.

A service can produce one or more **containers**. By default, simple examples run one container, while suitable services can run multiple replicas. Therefore, you cannot assume "one service always equals one container." For stateful services like PostgreSQL, scaling replicas does not automatically set up replication or guarantee data consistency.

### 3.2. An Image Is a Template; a Container Is an Instance

An **Image** is a package containing filesystem layers and metadata needed to start a process. Images can be referenced via the `image` key or built from a Dockerfile using the `build` key:

```yaml
services:
  api:
    build: ./api
    # Requires Dockerfile and source code at ./api
```

A **Container** is created from an image and executes the program with its own configuration: environment, process, networks, mounts, and running/stopped state. Two containers can use the same image with different environment variables, networks, or volumes.

When a container is removed and recreated, temporary writes to the old container's filesystem layer are gone. Running a new image does not automatically copy data from the old container. Important data must therefore live outside the container lifecycle, such as in a named volume.

The relationship can be summarized as:

```text
service db --references--> image postgres:16-alpine
           --Compose creates--> container db (running)
                                |-- joins network
                                |-- mounts volume
```

In Compose, changing a service's configuration can cause Compose to recreate its container while the service name stays the same.

## 4. Network: Connecting by Service Name

If no custom network is declared, Compose usually creates a **default network** for the project and attaches services to it. When declaring custom networks, you explicitly decide which services can communicate within the same Docker network.

```yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      - backend

  adminer:
    image: adminer:4
    networks:
      - backend

networks:
  backend:
```

Two containers attached to `backend` can resolve service names via Docker-provided DNS. From the `adminer` container, the application connects to PostgreSQL at **`db:5432`**:

- `db` is the **service name** on the shared network.
- `5432` is the **PostgreSQL port inside the container**.

**Do not use `localhost` inside the Adminer container to call the database**, because `localhost` there points to the Adminer container itself. Container IPs can change on recreation; service hostnames keep configuration stable.

### Container-to-Container and Host-to-Container Are Two Different Paths

For example, when the Adminer service declares:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

a browser on the Docker host accesses Adminer at `http://localhost:8080`. Meanwhile, Adminer still reaches PostgreSQL via `db:5432` on the internal network.

**Service-to-service communication on the same network does not require `ports`.** You can omit publishing PostgreSQL's port to the host and Adminer can still connect. `ports` primarily controls exposing container ports to the host.

A container can connect to multiple networks. Two services that do not share an appropriate network will not automatically resolve and communicate with each other by service name across separate networks. Networks partition connectivity paths, but they do not replace service authentication and authorization.

## 5. Volume: Data Survives Container Replacement

For a database, data typically must outlive a single container run. A **Named volume** is storage managed by Docker and mounted at a path inside the container:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Here, `pgdata` is the **logical name** in `compose.yaml`; `/var/lib/postgresql/data` is where PostgreSQL 16 stores data **inside the container**. With project name `compose-lab`, the actual volume name is typically `compose-lab_pgdata`.

| Operation | Container | Named volume | Data |
| --- | --- | --- | --- |
| `docker compose stop` | Stopped, still exists | Preserved | Intact |
| `docker compose up -d` | Started or recreated as needed | Reused | Intact if volume was not deleted |
| `docker compose down` | Removes containers and Compose networks | **Preserved by default** | Available when bringing stack back up |
| `docker compose down -v` | Removes containers and networks | Removes project-managed named volumes, except external volumes | **Risk of permanent data loss** |

**Named volumes and bind mounts are not the same.** Named volumes have their storage location managed by Docker and suit service data. Bind mounts attach a host path directly, such as `./src:/app/src`, which is convenient for editing source code during development.

A common pitfall with the PostgreSQL image: `POSTGRES_USER` and `POSTGRES_DB` variables are applied when **initializing an empty data directory**. Changing them and restarting the container does not automatically migrate or alter an existing database already stored in the volume.

## 6. Complete Example: PostgreSQL + Adminer

This hands-on lab creates one **project**, two **services**, two **images**, two **containers** (one replica per service), one **network**, and one **named volume**. Adminer provides a web UI to query the PostgreSQL database.

Prerequisites: Docker Engine/Docker Desktop installed, Docker daemon running, and `docker compose version` working. Create an empty directory containing the following files.

**`compose.yaml`**

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

networks:
  backend:

volumes:
  pgdata:
```

**`.env`** (for local machine example only)

```dotenv
DB_PASSWORD=local-demo-change-me
```

Breaking down the relationships:

1. `name: compose-lab` defines the project scope.
2. `services.db` declares the PostgreSQL container created from `postgres:16-alpine`; data resides on `pgdata`.
3. `services.adminer` declares the Adminer container created from `adminer:4`, accepting browser requests on host port `8080`.
4. Both services belong to `backend`, so Adminer can use the hostname `db` to connect to PostgreSQL.
5. `healthcheck` runs `pg_isready` to verify PostgreSQL accepts connections; `depends_on.condition: service_healthy` makes Adminer wait for healthy status before starting. This condition does not verify that application schemas are ready, nor does it handle subsequent connection drops.
6. The syntax `${DB_PASSWORD:?...}` tells Compose to pull the variable from the environment or `.env`. In the healthcheck, `$$` prevents Compose from interpolating too early so the shell inside the container expands `$POSTGRES_USER` and `$POSTGRES_DB`.

The `.env` file is convenient for practice, **not a secret protection mechanism**. Never commit real passwords; real systems should use appropriate secrets management. `docker compose config` can display interpolated environment values. The image tags used in this lesson are version-branch tags without pinned digests; when exact test environment reproducibility is required, pin versions/digests appropriately.

### Step 1: Start the Stack and Inspect Containers

Run in the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

- `config` parses and displays the interpolated configuration.
- `up -d` pulls images if needed, creates networks and volumes, and starts containers in detached mode.
- `ps` shows the status of project containers and host port mappings.

A service may be recreated during updates; use `docker compose ps` to check actual state rather than guessing container names.

### Step 2: Observe Connectivity Over the Network

Open `http://localhost:8080` in a browser on the Docker host. Log in to Adminer:

| Field | Value |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `demo` |
| Password | `local-demo-change-me` (value from `.env`) |
| Database | `demo` |

If login succeeds, you have verified two paths: **browser → host:8080 → Adminer** and **Adminer → `backend` network → db:5432**.

You can inspect further via CLI:

```bash
docker compose logs --tail=40 db
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

`docker compose exec db` locates the running container of **service `db`**, without requiring you to type the auto-generated Compose container name.

### Step 3: Test Data Persistence

In Adminer's SQL interface, execute:

```sql
CREATE TABLE IF NOT EXISTS compose_probe (
    id integer PRIMARY KEY,
    note text NOT NULL
);

INSERT INTO compose_probe (id, note)
VALUES (1, 'volume survives container removal')
ON CONFLICT (id) DO NOTHING;

SELECT * FROM compose_probe;
```

Next, in the terminal:

```bash
docker compose down
docker compose up -d
```

Log in to Adminer again and run:

```sql
SELECT * FROM compose_probe;
```

The record is still there because PostgreSQL saved it on the reattached **named volume**, even though the container was removed and recreated. This demonstrates the difference between the **container lifecycle** and the **data lifecycle**.

When finished, use `docker compose down` to clean up containers and networks while keeping the practice data. **Only use `docker compose down -v` if you intentionally want to delete the volume and its contents.**

## 7. When Configuration Changes, Which Objects Are Affected?

| Action | Related objects | Expected outcome |
| --- | --- | --- |
| Change `image` or `build` | Image → container | Container may be recreated from the new image; data in the volume remains separate |
| Change `environment` | Service → container | Container receives the new config; existing application data is not automatically converted |
| Change `networks` | Service → network → container | Changes connectivity paths and resolvable service names |
| Remove `ports` on `db` service | Host connectivity | Does not stop other services on the same network from using `db:5432` |
| Change project name | Project → network, volume, container | Resources are created under the new name prefix; old named volumes may not be reused automatically |
| Remove container, keep volume | Container and volume | Container can be recreated while data on the volume remains intact |
| Scale a service | Service → multiple containers | Does not automatically handle load balancing, fixed host port conflicts, or data consistency for stateful services |

**Startup dependencies and ongoing readiness are two different things.** `depends_on` helps coordinate startup order; healthchecks reflect a check at a given point in time. Applications still need connection retry logic when the database restarts or the network experiences transient interruptions.

## 8. Common Confusions and How to Diagnose Them

| Symptom | Correct understanding | How to inspect |
| --- | --- | --- |
| Adminer cannot connect to `localhost:5432` | `localhost` inside Adminer is the Adminer container itself | Use `db` and verify shared network membership |
| Browser cannot reach `localhost:8080` | Issue with host port or Adminer container | `docker compose ps` and `docker compose logs adminer` |
| `db` is running but app still hits SQL errors | Running container does not mean application schema is ready | DB logs, healthcheck, migrations, and app retries |
| Data disappears after recreating container | Volume not mounted properly or data written outside the mount | Compare the image's data path with the `volumes` declaration |
| Changed project name and DB looks empty | Likely using a volume with the new project prefix | Compare project name and existing Docker volumes |
| Two projects cannot run simultaneously | Likely binding the same host port | Check `ports` and change one host port if needed |
| Ran `down` and volume still exists | `down` preserves named volumes by default | Use `docker volume ls` to inspect; avoid deleting unless certain |

Basic diagnostic commands:

```bash
docker compose config
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
docker network ls
docker volume ls
```

Check sequentially from **service declaration → container state → process logs → network → volume** to find which relationship is misconfigured.

## 9. Self-Check Questions

**1. A project has two services, each running one container. Must there be two different images?**  
No. Multiple services can share one image while differing in command, environment variables, or mounts. In the Adminer–PostgreSQL example, the two services reference two different images.

**2. Why does Adminer connect to `db:5432` while the browser accesses `localhost:8080`?**  
The first connection uses the service name and internal port inside the Docker network; the second uses Adminer's port mapping exposed to the host.

**3. Does removing and recreating the PostgreSQL container delete the database?**  
No, if data is written properly to a preserved volume. If data was only in the container's writable layer, or if the volume is deleted, data can be lost.

**4. Will changing the project name definitely reuse the old `pgdata` named volume?**  
No. Compose-managed named volumes typically carry the project name prefix; a new project may create a new volume. Only share an old volume when explicitly configuring `name`/`external` and understanding the impact.

**5. Does `depends_on` guarantee PostgreSQL is always ready for every query after Adminer starts?**  
No. `service_healthy` checks initial readiness via the healthcheck; it does not guarantee schemas or continuous connectivity. Real applications need retries and error handling.

### Key Takeaways

- **Project** groups a Compose stack into a management unit.
- **Service** declares how to run; **image** is the template used to create **containers**.
- **Network** lets containers discover and call each other by service name.
- **Volume** preserves data across container removals and recreations.
- Together, these relationships allow Compose to bring up consistent and reproducible development or integration testing stacks.
