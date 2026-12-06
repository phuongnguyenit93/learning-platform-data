# Understanding a project as the resource grouping boundary for an application deployment

## 1. Why does Docker Compose need the project concept?

Suppose a single Docker Engine serves three environments: Team A's sales application, Team B's reporting application, and an integration test instance. All three have services named `web` and `db`, and may even use the same PostgreSQL image. Relying solely on service names, Compose cannot tell which container, network, and volume belong to which environment when running `up`, viewing logs, or cleaning up.

Docker Compose solves this with a **project**: a **group of resources belonging to a single logical deployment of a Compose application on a platform/Engine**. A project has an **identifier name**; from that name, Compose groups related services and resources, assigns default names to many resources, and attaches labels to manage the lifecycle of the entire group.

In the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you will learn how to identify this boundary when building multi-container applications with services, networks, volumes, environment variables, and healthchecks; how to run multiple dev/test instances in parallel; and what exceptions to watch out for to avoid overwriting data, mixing up secrets, or tearing down the wrong stack.

> **Key point to get right:** "One application run" here means **a deployment instance identified by a project name on an Engine**, not each time you type `docker compose up`. Running `up` a second time with the **same project** typically updates/reconciles the existing stack; it does not automatically create a new project. To create a second application instance on the same Engine, you need a different project name and must address host-scoped resources.

## 2. How do project, service, container, and Engine differ?

| Concept | Role | Example |
|---|---|---|
| **Docker Engine** | Daemon managing all containers, networks, images, and volumes of a Docker endpoint | Engine on a laptop or CI machine |
| **Docker context** | Specifies the Docker Engine/endpoint to which the CLI sends commands | `desktop-linux`, `staging` |
| **Compose project** | Identifier and resource group of **one application instance** on the selected Engine | `store-dev`, `store-it` |
| **Compose service** | Definition of one type of workload within a project | `api`, `db`, `redis` |
| **Container** | An instance created from an image according to a service configuration | `store-dev-db-1` |
| **Image** | Filesystem/configuration template for creating containers; can be shared across multiple projects | `postgres:17-alpine` |

A project can have multiple services; a service can have one or more containers when scaled appropriately. The same service name `db` can appear in multiple projects without inherently causing conflicts, because they are managed in separate resource groups.

```mermaid
flowchart TD
    Engine["One Docker Engine"]
    PDev["Project: store-dev"]
    PIT["Project: store-it"]
    DWeb["Service adminer<br/>container store-dev-adminer-1"]
    DDB["Service db<br/>container store-dev-db-1"]
    IWeb["Service adminer<br/>container store-it-adminer-1"]
    IDB["Service db<br/>container store-it-db-1"]
    DN["Network store-dev_default<br/>Volume store-dev_pg_data"]
    IN["Network store-it_default<br/>Volume store-it_pg_data"]
    Images["Engine image cache<br/>adminer:4 / postgres:17-alpine"]

    Engine --> PDev
    Engine --> PIT
    Engine --> Images
    PDev --> DWeb
    PDev --> DDB
    PDev --> DN
    PIT --> IWeb
    PIT --> IDB
    PIT --> IN
```

The diagram illustrates common naming conventions in **Docker Compose V2**. Actual container names may differ when using `container_name`, compatibility mode, or a different deployment version; **the project name and resource labels** are more reliable than a naming guesswork rule.

### A project is a management boundary, not an absolute security wall

By default, each project has its own default network so services within the project can discover each other via internal DNS, and many resources are named after the project. However, a project is **not an independent security isolation mechanism**:

- Containers still run under the same Docker Engine and share the host's infrastructure capacity.
- Two projects can share the same image; images are not duplicated just because the project name is different.
- Published ports on the host (for example `8080:80`) belong to the **host/Engine port space**, so two projects can compete for the same port.
- Bind mounts can point to the same directory on the host; resources declared with `external: true` or an explicit `name:` can also be shared.
- If you explicitly connect services from two projects to the same external network, they can communicate with each other over that network.

Therefore, **project identification separates stack management**, while the actual level of isolation additionally depends on networks, volumes, permissions, ports, secrets, and runtime configuration.

## 3. How is the project name determined?

Compose requires a valid project name. In order of **precedence from highest to lowest** in Docker Compose:

1. Command-line option `-p` or `--project-name`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` attribute in `compose.yaml`; if multiple `-f` files are used, the final merged `name` value may be selected.
4. Name of the project directory containing the Compose file (or the directory of the first file when using multiple `-f` flags).
5. Name of the current working directory if no configuration file is specified.

Example:

```yaml
# compose.yaml
name: catalog

services:
  web:
    image: nginx:alpine
```

| How it is run | Effective project name | Explanation |
|---|---|---|
| `docker compose up -d` | `catalog` | Uses `name: catalog` if there is no override. |
| `COMPOSE_PROJECT_NAME=preview docker compose up -d` | `preview` | Example of one-line Bash syntax; the environment variable takes precedence over `name`. |
| `docker compose -p catalog-it up -d` | `catalog-it` | The `-p` option has the highest precedence among ways to select a project. |
| `docker compose -p catalog-dev config --quiet` | `catalog-dev` | The model validation command uses the selected project name; it does not create containers. |

**Naming rules:** a project name may only contain lowercase letters `a–z`, digits `0–9`, hyphens `-`, and underscores `_`; the first character must be a lowercase letter or a digit. Accordingly, names like `shop-dev` and `ci_1042` are valid; `Shop.Dev` is invalid under this rule.

You can check the resolved project name with:

```bash
docker compose config --format json
```

In the JSON output, the `name` property represents the normalized Compose model project name. If you need to validate without printing potentially sensitive interpolated values, use:

```bash
docker compose config --quiet
```

The `--quiet` command only verifies that the configuration is readable; **it does not print the project name**. To check the actual running projects, combine `docker compose ls`, `docker compose ps`, and resource labels.

### Two different meanings of `name`

```yaml
name: shop-dev                  # Project name

services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
    name: shared-db-data         # ACTUAL volume name on the Engine
```

`name: shop-dev` at the root is the project identifier. In contrast, `volumes.db_data.name` is the **physical name of the volume** and is used verbatim; it does **not** automatically receive the `shop-dev_` prefix. This can cause two projects to accidentally point to `shared-db-data`. For networks, the `networks.<key>.name` key behaves similarly.

When you need multiple independent instances, prefer letting Compose auto-name networks/volumes unless there is a clear reason to reference an external resource.

## 4. How does Compose group resources by names and labels?

With project `store-dev`, service `db`, and volume `pg_data`, Docker Compose V2 typically creates names such as:

| Resource type | Logical identifier in Compose | Common physical name on the Engine |
|---|---|---|
| Project | `store-dev` | Represented via labels/management conventions |
| Container for service `db` | `services.db` | `store-dev-db-1` |
| Container for service `adminer` | `services.adminer` | `store-dev-adminer-1` |
| Default network | `default` | `store-dev_default` |
| Named volume | `volumes.pg_data` | `store-dev_pg_data` |

Compose also attaches identifying labels to the resources it creates, notably:

- `com.docker.compose.project=store-dev`: the resource belongs to project `store-dev`.
- `com.docker.compose.service=db`: the container is an instance of service `db`.
- `com.docker.compose.network=default` or `com.docker.compose.volume=pg_data`: identifies the corresponding network/volume.

The `com.docker.compose.*` labels belong to a namespace managed by Compose; do not arbitrarily declare or modify these reserved labels. When investigating incidents, **filtering by label** is usually more reliable than guessing container name prefixes.

Examples on the **Engine currently selected by the Docker CLI**:

```bash
docker container ls -a --filter label=com.docker.compose.project=store-dev
docker network ls --filter label=com.docker.compose.project=store-dev
docker volume ls --filter label=com.docker.compose.project=store-dev
```

To inspect information about a specific container:

```bash
docker inspect store-dev-db-1
```

Note that the container name here is illustrative only. In practice, retrieve the container ID from `docker compose -p store-dev ps -a` or from label-filtered commands, avoiding reliance on auto-generated name strings.

## 5. Practice: two projects from the same compose.yaml

We will deploy **two independent instances** of the same small application on the same Docker Engine: `store-dev` for development and `store-it` for integration testing. Each instance has Adminer and PostgreSQL, its own network and named volume, a database healthcheck, and a different host port.

### 5.1. Example layout

```text
compose-project-lab/
├── compose.yaml
├── .env.dev
└── .env.it
```

These files are **examples for learners to practice with**; you do not need to create them inside this Markdown lesson directory.

### 5.2. Contents of compose.yaml

```yaml
name: store-base

services:
  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:${ADMINER_PORT:?Set ADMINER_PORT}:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Set DB_PASSWORD}"
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pg_data: {}
```

The configuration above does not declare a custom network, because Compose automatically creates a **default network for each project**. In each instance, Adminer resolves the hostname `db` to the PostgreSQL container **in the same project**. `depends_on: condition: service_healthy` makes Adminer wait for the database to report healthy at startup; real-world applications still need to handle connection interruptions afterward.

Create `.env.dev`:

```dotenv
ADMINER_PORT=8080
DB_PASSWORD=local-dev-change-me
```

Create `.env.it`:

```dotenv
ADMINER_PORT=8081
DB_PASSWORD=local-it-change-me
```

These are dummy passwords for **local testing**. Do not store real passwords in Git or use `.env` as a production secrets store. Variables from `--env-file` here are used to **interpolate the Compose file**; the value of `POSTGRES_PASSWORD` is passed into the container because there is a corresponding `environment` entry. For real systems, design secret injection via files or a secret manager and limit exposing values when inspecting configuration.

### 5.3. Verify Engine and configuration before running

Inside the `compose-project-lab` directory, run:

```bash
docker context show
docker info --format 'Engine={{.Name}} | OS={{.OperatingSystem}}'

docker compose --env-file .env.dev -p store-dev config --quiet
docker compose --env-file .env.it -p store-it config --quiet
```

`docker context show` shows the selected context; also check `DOCKER_HOST`, `DOCKER_CONTEXT`, or the `--context` option if an endpoint override is set. `docker info` verifies that the server is actually responding.

In the Compose commands, `-p store-dev` or `-p store-it` overrides `name: store-base`. The two `config --quiet` commands validate the configuration and required variables; they **do not create resources yet**. To observe port differences without running the stack, you can use `docker compose ... config`, but avoid sharing the output as it may contain interpolated passwords.

### 5.4. Create two application instances on one Engine

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.it -p store-it up -d

docker compose ls
docker compose --env-file .env.dev -p store-dev ps
docker compose --env-file .env.it -p store-it ps
```

If successful, both projects have `adminer` and `db` services but with different container/network/volume names. On a local Engine host, the Adminer web interface will be accessible via:

- **`http://127.0.0.1:8080`** → project `store-dev`.
- **`http://127.0.0.1:8081`** → project `store-it`.

Use Adminer with server `db`, user `demo`, database `demo`, and the password from the corresponding environment file. There is no need to publish the PostgreSQL port to the host: Adminer connects to PostgreSQL using hostname `db` and container port `5432` on each project's default network.

If the Docker Engine is running on a remote server, ports 8080/8081 are ports **on that Engine host**, not automatically `localhost` of the laptop running the CLI.

Expected resources named by Compose:

| Project | DB container (typical) | Default network | Named volume | Adminer port on host |
|---|---|---|---|---|
| `store-dev` | `store-dev-db-1` | `store-dev_default` | `store-dev_pg_data` | `127.0.0.1:8080` |
| `store-it` | `store-it-db-1` | `store-it_default` | `store-it_pg_data` | `127.0.0.1:8081` |

Both projects can use the same `postgres:17-alpine` and `adminer:4` images from the image cache of **one Engine**. Sharing the same image does not make the two databases share a volume.

### 5.5. Verify the data boundary

Create a table **only in the dev project's database**:

```bash
docker compose --env-file .env.dev -p store-dev exec -T db \
  psql -U demo -d demo -c "CREATE TABLE project_marker (note TEXT);"
```

The command is shown in **Bash** syntax using `\` for line continuation. In PowerShell, put the entire command on one line or use the appropriate PowerShell line-continuation character:

```powershell
docker compose --env-file .env.dev -p store-dev exec -T db psql -U demo -d demo -c "CREATE TABLE project_marker (note TEXT);"
```

Check in the integration test project's database:

```bash
docker compose --env-file .env.it -p store-it exec -T db \
  psql -U demo -d demo -c "SELECT to_regclass('public.project_marker');"
```

If `store-it` uses a clean new volume, the `to_regclass` column returns empty (NULL): the table only exists in `store-dev`. The two projects share the `services.db` definition but have **different containers, networks, and named volumes**.

If the table creation command in dev reports "already exists", it means the dev database has data from a previous lab run. This also demonstrates the persistence of named volumes: running `up` again with the same project does not wipe out old data.

### 5.6. Stop the right project and preserve data

```bash
docker compose --env-file .env.dev -p store-dev down

docker compose --env-file .env.it -p store-it ps
docker volume ls --filter label=com.docker.compose.project=store-dev
```

After `down`, the containers/network of `store-dev` have been stopped/removed according to default behavior; `store-it` keeps running because it belongs to a different project. The named volume `store-dev_pg_data` remains and can be reused when running `up -d` for `store-dev`.

When finished with the lab, you can stop the remaining project with:

```bash
docker compose --env-file .env.it -p store-it down
```

**Be careful with `down -v`:** the `-v` option removes both named volumes declared in the Compose project and anonymous volumes attached to containers; PostgreSQL data in the volume can be lost. Only use it when you intentionally want to destroy test data and have verified the right project/Engine.

## 6. Does running `up` multiple times create more projects?

**No**, if the Engine and project name do not change. Compose looks at the project identifier and the state of existing resources to decide whether to start, create, or recreate the necessary containers.

Example:

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.dev -p store-dev up -d
```

The second run typically sees that the existing containers are already running and does not need to recreate them if the configuration/image has not changed. When the configuration or image changes, Compose may **recreate** the corresponding container. A properly mounted named volume retains data across container recreation, unless the operator explicitly deletes/replaces the data.

Conversely:

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.it -p store-it up -d
```

two different project names represent **two instances**, and Compose creates two separately identified resource groups.

### Same project name but using a different Compose file

A common source of confusion: you keep `-p store-dev` but run from a different Compose file with a modified set of services. Compose still treats this as the **same project** on that Engine. Containers belonging to the project that are no longer in the current model may be reported as **orphans** (containers for services no longer declared).

The `--remove-orphans` option of `up`/`down` can remove those orphan containers. On a shared host, **do not use this option before confirming you own the right project**, because containers from another workflow sharing the same project name could also be affected.

Similarly, running `docker compose down` with a different project name will not "find and stop every container created from this file"; it targets the project identified by the selected name and model on the Engine.

## 7. What lies inside and outside the project boundary

The project boundary is a **convention for identifying, grouping, and managing resources**, though some resources are defined outside the default naming convention.

| Object | Relationship to project | Consequence |
|---|---|---|
| Container created from `services` | Usually named/labeled with the project | Can be filtered, viewed in logs, and orchestrated by project |
| Default network | Usually named `<project>_default` | Two projects have separate default networks |
| Named volume managed by Compose | Usually named `<project>_<volume>` | Data of two projects is separated if the name is not overridden |
| Image | Engine's image cache, shareable | Different projects do not force image duplication |
| Port published to host | Host/Engine scope | Must choose non-conflicting host ports |
| Bind mount | Host/runtime filesystem path | Two projects can read/write the same directory |
| `external: true` network/volume | Managed outside the project | Can be shared by multiple projects; Compose does not delete external resources |
| `networks.*.name` / `volumes.*.name` | Explicit physical name, no automatic project prefix | Risk of name collision or unintended sharing |
| `container_name` | Fixed container name on the Engine | Easily collides between two projects; prevents service scaling |
| File-based secret/config | Source file and permissions scoped per service | Different projects do not automatically isolate source files if sharing the same file |
| Docker context | Selects Engine/endpoint | The same project name on two Engines still refers to two distinct resource groups |

### 7.1. Shared networks/volumes are intentional exceptions

Example using an externally pre-created network:

```yaml
services:
  api:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: team-shared-network
```

`team-shared-network` must already exist on the **target Engine**. Two projects joining this network can communicate over connections permitted by the network; therefore it is **no longer a per-project private network**. Compose does not manage the lifecycle of an external network the way it manages project-created networks.

Similarly, for a volume:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - shared_data:/var/lib/postgresql/data

volumes:
  shared_data:
    external: true
    name: existing-postgres-data
```

If two projects both mount the `existing-postgres-data` volume into PostgreSQL, they risk accessing/writing to the same data. **Do not run two independent PostgreSQL instances writing to the same PGDATA** just to test volume sharing; data may be corrupted or the service may refuse to start. Only share a volume when the workload and storage design genuinely support it.

### 7.2. `container_name` negates the benefits of project-based naming

```yaml
services:
  worker:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    container_name: fixed-worker
```

If you deploy this same configuration as two projects on the same Engine, both will want a container named `fixed-worker`, causing a name conflict. Additionally, Compose cannot scale a service with an explicit `container_name` to multiple replicas.

Normally, let Compose auto-generate container names, use **service names** for service-to-service calls, and use **project/service labels** when administrative actions are needed.

### 7.3. Separate networks do not resolve host port conflicts

Two projects both have:

```yaml
ports:
  - "8080:80"
```

Even though the containers are on two different default networks, typically only one container can bind the same host IP address and TCP port `8080` at a time. Change the port on one project (for example `8081:80`), use another appropriate host IP, or omit port publishing on services that do not need host access.

## 8. Project and Docker context form a two-dimensional identifier

Imagine a two-dimensional table:

| | Local Docker Engine | Staging Docker Engine |
|---|---|---|
| Project `store-dev` | `store-dev` instance on local | `store-dev` instance on staging |
| Project `store-it` | `store-it` instance on local | `store-it` instance on staging |

Two cells with the same project name but on **two different Engines** are two separate instances. Conversely, two projects on the same Engine share global host resources such as the image store and published port space.

When running:

```bash
docker --context staging compose -p store-dev ps
```

`--context staging` selects the **staging Engine**, and `-p store-dev` selects the **store-dev project on the staging Engine**. If either parameter differs from what you expected, the returned list of containers can be completely different.

For any command with mutating effects, verify all of:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p store-dev ps
```

If the terminal has `DOCKER_CONTEXT`, `DOCKER_HOST`, or the `--host` option overriding the target, verify the actual effective endpoint; `docker context show` alone is not absolute proof of which server receives the command.

## 9. Useful commands for managing by project

| Purpose | Sample command | Notes |
|---|---|---|
| Validate model for a project | `docker compose -p store-dev config --quiet` | Does not create containers; add `--env-file` if the config requires variables |
| List Compose projects on selected Engine | `docker compose ls` | Does not search projects across all Docker contexts |
| List containers of a project | `docker compose -p store-dev ps -a` | Scoped to the selected project |
| View project logs | `docker compose -p store-dev logs --tail=100` | Can append a service name |
| Execute inside a service | `docker compose -p store-dev exec db sh` | Targets the `db` service belonging to that project |
| Stop while keeping containers | `docker compose -p store-dev stop` | Can be restarted with `start` |
| Create/update stack | `docker compose -p store-dev up -d` | May recreate services if model/image changes |
| Remove stack containers and networks | `docker compose -p store-dev down` | Does not delete named volumes by default |
| Filter containers by label | `docker ps -a --filter label=com.docker.compose.project=store-dev` | Runs on the currently selected Engine |
| Filter volumes by label | `docker volume ls --filter label=com.docker.compose.project=store-dev` | Useful for verifying data before cleanup |

In the Section 5 practice example, Compose commands need `--env-file .env.dev` or `--env-file .env.it` matching the project because `compose.yaml` requires the `ADMINER_PORT` and `DB_PASSWORD` variables.

**Do not conflate `stop` and `down`:**

- `stop` halts containers, typically keeping containers/networks/volumes for `start` later.
- `down` removes containers and networks managed by Compose for the model, but keeps named volumes by default.
- `down -v` also deletes Compose-managed volumes defined in the model and associated anonymous volumes; risk of data loss.
- Resources marked `external: true` are not deleted by Compose during `down` the way internal resources are.

## 10. Common misconceptions about projects

**"A project is the directory containing compose.yaml."** The directory name is only one **default naming** source. The actual project can be selected via `-p`, `COMPOSE_PROJECT_NAME`, or `name:`.

**"Running `docker compose up` again creates a new instance."** Incorrect. With the same Engine and same project name, Compose identifies the same resource group to maintain or update it.

**"Two projects with different names will never collide."** Incorrect. They can compete for host ports, share a `container_name`, share a bind mount, or reference the same explicitly named or external volume/network.

**"The same project name means the same stack on every machine."** Incorrect. Each Docker Engine has its own resource store. Context/endpoint is the second dimension of identification to check alongside project name.

**"A service named `db` can only exist once on an Engine."** Incorrect. Service names are DNS-scoped within the networks a container joins; two projects can both have `db` on separate networks.

**"`docker compose down` deletes all project data."** Incorrect for named volumes by default. However, container filesystem changes outside volumes can be lost when containers are removed/recreated; `down -v` increases the risk of deleting volume data.

**"Same image means shared database."** Incorrect. An image is the template used to create containers; runtime data depends on each container's volumes, mounts, and configuration.

**"A Compose project is a security authorization mechanism."** Incorrect. A project is primarily an identification and resource lifecycle boundary. Additional network policies, Engine permissions, secret management, and host configuration are required to achieve security goals.

**"You can fix every `container_name` to make things easier to find."** That should not be the default. Fixed names easily collide when running multiple instances and prevent scaling services; project/service labels are usually better suited for identifying resources.

## 11. Applying projects in CI and integration testing workflows

Projects are especially useful when multiple pipelines share **one Docker Engine**.

For example, two test jobs triggered close together:

- The first job uses project `ci_1042`.
- The second job uses project `ci_1043`.

Each job has containers, networks, and volumes identified by Compose under its own project. Service names inside both projects can still be `api`, `db`, and `redis`.

However, to avoid conflicts and dirty data, pipelines should simultaneously satisfy:

1. **Unique and valid project name** per concurrent job/run; record that name for accurate cleanup.
2. **Non-overlapping host ports**, or omit publishing unnecessary ports; test containers can reach services on the internal network by service name.
3. **Clear volume lifecycle**: use named volumes isolated per project; have a separate cleanup step for test data once confirmed no longer needed.
4. **Reproducible images and configuration**: pin image versions/digests appropriately, and control environment variables and secret sources.
5. **Healthchecks and dependency handling**: wait for required services to become healthy on startup, while the application implements retries and timeouts.
6. **Cleanup targeting the right context and project**: avoid running `down --remove-orphans` or `down -v` on a project name shared with other jobs.

When multiple dev/test instances are needed **on the same host**, separate project names are usually necessary but not sufficient. When deploying **on different Engines**, check the Docker context before checking the project name.

## 12. Self-check exercises

### Exercise 1. Distinguishing one project across multiple command invocations

You run:

```bash
docker compose -p orders-dev up -d
docker compose -p orders-dev up -d
docker compose -p orders-it up -d
```

Question: On the same Engine, in terms of identifiers, how many projects are there? Does the second command automatically create a new project?

**Answer:** There are **two projects**: `orders-dev` and `orders-it`. The second command still operates on `orders-dev`, typically keeping or updating this project's resources.

### Exercise 2. Why do two instances sharing a port fail?

Two projects `web-a` and `web-b` have separate default networks, yet both use `ports: ["8080:80"]`. The second project reports that it cannot bind the port.

**Answer:** Host port `8080` is a host/Engine resource and is not automatically duplicated per project. Change one project to `8081:80` or design access so it does not publish conflicting ports.

### Exercise 3. Is the data of two databases independent?

Consider two configurations running on the same Engine:

```yaml
volumes:
  db_data:
    name: shared-data
```

Both use `db_data` to mount into the database and differ only by `-p`. Question: Does a different project name guarantee data independence?

**Answer:** **No.** `name: shared-data` at the volume level specifies a physical volume name that does not receive a project prefix. The configuration risks colliding on or referencing the same volume. With PostgreSQL, two instances should not write to the same data directory. To separate data, remove the fixed physical name and let Compose use per-project volumes, or provide a distinct name for each project.

### Exercise 4. Finding containers by label

You know the project name is `pay-it`, but you are not sure how Compose named the containers. Choose a lookup method that relies minimally on naming conventions.

**Suggested answer:**

```bash
docker ps -a --filter label=com.docker.compose.project=pay-it
```

You can combine this with `docker compose -p pay-it ps -a` if you still have the Compose file and required configuration variables. Remember to verify the currently selected Docker Engine.

### Exercise 5. Cleanup in CI

Two CI jobs use the same project name `test-stack` on the same Engine. Job A runs `docker compose -p test-stack down --remove-orphans` while Job B is still running.

**Answer:** This is a risky design because the commands can target the same resource group and stop/remove containers that the other job is using. Each concurrent job needs its own project name; cleanup must target the right Engine and that specific job's project.

---

## References

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Define and manage volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)

**Takeaway:** **The project name identifies a Compose instance on the selected Engine**, grouping containers, networks, volumes, and lifecycle operations. Changing the project name creates a new identifier namespace for most Compose-managed resources; running again with the same project name typically acts on the existing instance. Always check **Docker context**, host ports, bind mounts, external resources, and data management practices before running multiple projects in parallel.
