# Using labels to trace project resources in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Projects and Identifiers  
> **Lesson:** Using labels to trace project resources

## Learning objectives

After this lesson, you will be able to:

1. Explain what a **project** is in Docker Compose and why one Docker Engine can host multiple similar stacks.
2. Distinguish **project name**, **service name**, **Docker resource name**, and **label**; recognize which labels Compose attaches automatically.
3. Use `docker container ls`, `docker network ls`, `docker volume ls`, and `docker ... inspect` to locate resources by project label.
4. Add custom labels to services, networks, and volumes for tracing in development, integration testing, and CI environments.
5. Identify situations where **containers were deleted while named volumes remained**, or where resources lack a project label because they were declared `external`.
6. Perform safety checks before cleaning up resources, avoiding accidental deletion of persistent data from another project.

## 1. Problem: One Docker Engine running multiple projects

Imagine a development or CI machine running three Compose stacks:

- `shop_dev`: test UI and database for the e-commerce application.
- `shop_test`: the same source code running against a separate dataset for integration tests.
- `billing_dev`: an accounting application that also has a service named `db`.

All three may declare a `db` service, a `backend` network, and a `dbdata` volume. Looking solely at the name `db` in YAML, we cannot tell which container or volume belongs to which stack. When a pipeline fails, an operator needs quick answers:

- Which project does the PostgreSQL container being inspected belong to?
- Which network did Compose create for that project?
- Why did `docker compose down` run yet a volume still remains on Docker Engine?
- Are there old containers from a service that was removed from the configuration?
- Have two test runs truly isolated their data and resources?

Docker Compose handles this grouping and tracing using **projects** and **labels (metadata tags)**. Each Compose-managed resource can carry key–value pairs, allowing Docker tools to filter by project even when an operator does not remember exact resource names.

### What are labels?

Docker labels are **`key=value`** metadata attached to Docker resources. Docker Engine stores labels alongside resources, enabling you to:

- Find containers, networks, and volumes by attributes.
- Categorize resources by project, service, owning team, or environment.
- Inspect the origin of resources during incident investigation and test environment cleanup.
- Automate monitoring or reporting commands without depending entirely on naming conventions.

Labels are **not** security keys, authorization mechanisms, or proof of authentic origin. Anyone with permission to create Docker resources can set their own labels. Do not store passwords or tokens in labels because anyone with inspect permissions can read them.

## 2. Identifiers in Compose: project, service, Docker name, and label

A Compose project is a logical group of services and resources managed by Compose. When executing `docker compose up`, Compose uses the **project name** and configuration content to name and create networks, volumes, and containers, and attaches relevant metadata.

| Concept | Example | Usage |
| --- | --- | --- |
| Project name | `shop_dev` | Groups resources belonging to the same stack |
| Service key | `db`, `api` | Defines a component under `services` |
| Actual container name | e.g., `shop_dev-db-1` | Container identifier shown in Docker CLI; may vary by configuration/version |
| Actual network name | e.g., `shop_dev_backend` | Typically created by Compose from project and network key |
| Actual named volume name | e.g., `shop_dev_dbdata` | Typically created by Compose from project and volume key |
| Standard container project label | `com.docker.compose.project=shop_dev` | Traces the project regardless of container name |
| Standard container service label | `com.docker.compose.service=db` | Traces the service defined in YAML |

For example, on the same Engine, two containers may carry the labels:

~~~text
Container A:
  com.docker.compose.project = shop_dev
  com.docker.compose.service = db

Container B:
  com.docker.compose.project = shop_test
  com.docker.compose.service = db
~~~

Both containers run the `db` service but belong to **two different projects**. Filtering by both labels pinpoints the exact container to inspect.

**Do not treat container names as the single source of truth.** Names can be customized via `container_name`, and can change when scaling or when Compose updates naming rules; project/service labels provide clearer traceability for Compose-created containers. When multiple replicas of a service exist, multiple containers can share the same project/service label pair.

## 3. Standard labels attached by Docker Compose

Compose uses the **`com.docker.compose.`** prefix for labels owned by the tool itself. Labels commonly used for tracing:

| Resource type | Label | Sample value | Meaning |
| --- | --- | --- | --- |
| Service container | `com.docker.compose.project` | `shop_dev` | Compose project name |
| Service container | `com.docker.compose.service` | `api` | Service key in YAML |
| Compose-created network | `com.docker.compose.project` | `shop_dev` | Project that created/manages the network |
| Compose-created network | `com.docker.compose.network` | `backend` | Network key in YAML |
| Compose-created named volume | `com.docker.compose.project` | `shop_dev` | Project that created/manages the volume |
| Compose-created named volume | `com.docker.compose.volume` | `dbdata` | Volume key in YAML |

Compose may attach **other internal labels** to track container replica numbers, configuration hashes, versions, or deployment operations. Do not build core logic on unstandardized internal labels: details can vary across Compose versions.

### How do standard labels differ from team-defined labels?

Compose automatically attaches labels like `com.docker.compose.project` and `com.docker.compose.service` when creating eligible resources. Authors **do not** add these labels manually in `compose.yaml`.

You can add custom labels such as:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      com.example.team: platform
      com.example.environment: development
~~~

For instance, `com.example.team` follows a team convention to classify ownership. Use your own reverse-domain namespace such as `com.example.*` to avoid colliding with labels managed by Docker or other software. **Do not use the reserved `com.docker.compose.*` prefix for custom labels** in YAML; Compose reserves this namespace and may error if a configuration attempts to override it.

### An important warning about scope

The `com.docker.compose.*` labels above apply to **resources created/managed by Compose**. Objects referenced with `external: true` already exist independently, so Compose does not recreate or re-label them with the current project. A bind mount is just a path on the host filesystem, not a Docker named volume discoverable via `docker volume ls`. Images should also not be considered "exclusively owned" by one project simply because a service uses that image.

## 4. How is the project name determined?

To filter accurately by `com.docker.compose.project`, you must first determine the **actual project name** Compose is using.

In common cases, the precedence order from highest to lowest is:

1. `-p` or `--project-name` flag on the Compose command.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` key in the Compose configuration (if multiple files are used, the effective value after merging).
4. Base name of the project directory, typically tied to where the first Compose file resides or the directory specified by `--project-directory`.
5. Current working directory name when no clearer naming source is provided.

Example:

~~~yaml
name: shop_dev

services:
  web:
    image: nginx:alpine
~~~

With this file, the command:

~~~bash
docker compose up -d
~~~

uses project `shop_dev` if no higher-precedence source exists.

Meanwhile, the command:

~~~bash
docker compose -p shop_ci_42 up -d
~~~

selects project **`shop_ci_42`** even though the YAML specifies `name: shop_dev`. In that case, the `web` service container gets the label `com.docker.compose.project=shop_ci_42`.

### Project naming conventions

Project names should be stable, readable, unique within the **scope of the same Docker Engine**, and compliant with Compose naming rules: lowercase letters, digits, hyphens, or underscores; starting with a lowercase letter or digit.

In CI, you can name projects after jobs/runs, such as `shop_ci_42`, to separate containers, networks, and named volumes across test runs. However, **different project names do not resolve host port conflicts**: two stacks still cannot bind `127.0.0.1:8080` on the same Engine at the same time. Assign distinct host ports or use internal-only networking when publishing is unnecessary.

### How to check which name is currently applied

~~~bash
docker compose config
docker compose ls --all
~~~

`docker compose config` shows the configuration after Compose parses and interpolates it, normally including the effective project name. `docker compose ls --all` helps view Compose projects recognized by the CLI, including cases with stopped containers where supported.

If you are unsure which name a running stack uses, inspect its labels directly with the Docker CLI in the following sections; changing the shell's working directory after startup does not alter labels on existing containers.

## 5. Practice: Creating a stack with project labels and custom labels

The following example uses **PostgreSQL** as the database and **Adminer** as the web UI. The main goal is learning to identify resources by labels while maintaining Compose operational best practices: dedicated network, named volume, secret, environment variables, and healthcheck.

### 5.1. Prepare the directory

~~~text
labels-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Create the `labels-lab` directory and open a terminal inside it. Example in Bash/Zsh:

~~~bash
mkdir -p labels-lab/secrets
cd labels-lab
printf '%s' 'demo-local-password' > secrets/db_password.txt
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force labels-lab\secrets | Out-Null
Set-Location labels-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-local-password',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Use this password **only for this local lab**. Configure `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Create `.env` containing the Adminer host port:

~~~dotenv
ADMINER_PORT=8080
~~~

### 5.2. Contents of `compose.yaml`

~~~yaml
name: labels_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    labels:
      com.example.team: platform
      com.example.purpose: label-training
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend
    labels:
      com.example.team: platform
      com.example.purpose: label-training

networks:
  backend:
    labels:
      com.example.team: platform
      com.example.purpose: label-training

volumes:
  dbdata:
    labels:
      com.example.team: platform
      com.example.purpose: label-training

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Key details to observe in the configuration:**

- `name: labels_lab` selects the project name when not overridden by `-p` or `COMPOSE_PROJECT_NAME`.
- Both services have custom labels `com.example.team=platform` and `com.example.purpose=label-training`. The actual service names remain `db` and `adminer`.
- Network `backend` and volume `dbdata` have **their own `labels` blocks at the resource declaration level**. Labels under `services.db.labels` only apply to the `db` container; they do not propagate automatically to networks or volumes.
- Compose still automatically adds standard labels `com.docker.compose.project`, `com.docker.compose.service`, `com.docker.compose.network`, and `com.docker.compose.volume` to the corresponding resources.
- `POSTGRES_PASSWORD_FILE` instructs PostgreSQL to read the secret from `/run/secrets/db_password`. The source file resides on the host at `./secrets/db_password.txt`.
- `dbdata` persists database data across container recreations, though it does not replace backups.
- `depends_on: condition: service_healthy` waits for PostgreSQL to pass its healthcheck before starting Adminer. The `pg_isready` healthcheck verifies PostgreSQL accepts connections, **not password authentication**.
- The `$$` pair in the healthcheck command preserves a literal `$` for the shell inside the container, preventing Compose from interpolating host environment variables.
- `127.0.0.1` publishes Adminer's port only on host loopback. The database service publishes no port to the host.

Image `adminer:latest` is fine for a demo but does not guarantee the same version on every pull. For CI requiring strict reproducibility, pin a tested image tag or digest.

### 5.3. Diagram of objects and labels

~~~mermaid
flowchart TB
    P["Project: labels_lab"] --> C1["Container: db<br/>project=labels_lab<br/>service=db"]
    P --> C2["Container: adminer<br/>project=labels_lab<br/>service=adminer"]
    P --> N["Network: backend<br/>project=labels_lab<br/>network=backend"]
    P --> V["Volume: dbdata<br/>project=labels_lab<br/>volume=dbdata"]
    C1 --- N
    C2 --- N
    C1 --- V
~~~

Branches from the project represent **management relationships via labels**, not network connectivity. The network connects services to each other; the volume provides storage for PostgreSQL.

### 5.4. Start and verify

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 db
~~~

These commands validate the configuration, create resources, and inspect status. If port 8080 is busy, change `ADMINER_PORT=8081` in `.env` before running `up -d` again.

Once `db` is healthy and `adminer` is running, open `http://127.0.0.1:8080`, select PostgreSQL, and log in:

| Field | Value |
| --- | --- |
| Server | `db` |
| Username | `app` |
| Password | Contents of `secrets/db_password.txt` |
| Database | `appdb` |

Note that the main focus of this lesson is label tracing; logging in simply confirms the stack works.

## 6. Finding project containers by label

### 6.1. List all containers of a project

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

- `docker container ls -a` displays both running **and stopped** containers.
- `--filter "label=KEY=VALUE"` selects containers whose label `KEY` equals `VALUE`.
- The command applies to the **Docker Engine currently connected to the CLI**. Changing the Docker context changes the queried resource set.

The output typically includes the two containers `db` and `adminer` of project `labels_lab`. Container names may carry the project prefix, but relying on labels avoids depending on naming conventions.

### 6.2. Find only one service in a project

~~~bash
docker container ls -a \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.service=db"
~~~

In Bash/Zsh, `\` continues lines as shown above. In PowerShell, you can write it on one line:

~~~powershell
docker container ls -a --filter "label=com.docker.compose.project=labels_lab" --filter "label=com.docker.compose.service=db"
~~~

Both filters are combined to select containers matching **both project and service**. Filtering only by `com.docker.compose.service=db` could return databases from multiple different projects on the same Engine.

### 6.3. Filter by team-defined labels

~~~bash
docker container ls -a --filter "label=com.example.team=platform"
docker container ls -a --filter "label=com.example.purpose=label-training"
~~~

Because custom labels may appear across multiple projects, add a `com.docker.compose.project` filter when you want to restrict results to one stack.

**Note:** `docker compose ps` is convenient when you know the project and are in the right Compose directory. `docker container ls --filter label=...` is more useful when investigating across the entire Engine, when the Compose directory is no longer present, or when a container is no longer in the current service list.

## 7. Finding a project's networks and volumes

The Docker CLI supports label filters for these resource types as well, not just containers.

### 7.1. Networks

~~~bash
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.network=backend"
~~~

For the Compose-created network in this example, the label `com.docker.compose.network=backend` holds the **network key in YAML**. That differs from the **actual network name** displayed by Docker, typically `labels_lab_backend`. When multiple projects declare `backend`, filter by project at the same time:

~~~bash
docker network ls \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.network=backend"
~~~

### 7.2. Named volumes

~~~bash
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.volume=dbdata"
~~~

Similarly, `com.docker.compose.volume=dbdata` represents the **volume key** in the configuration. The Docker name displayed is typically `labels_lab_dbdata`. To pinpoint the exact project's volume, combine both:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.volume=dbdata"
~~~

### 7.3. Command reference table

| Resource | List command | Additional label to narrow filter |
| --- | --- | --- |
| Container | `docker container ls -a --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.service=db` |
| Network | `docker network ls --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.network=backend` |
| Volume | `docker volume ls --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.volume=dbdata` |

There is no single `docker ... ls` command covering every resource type. To investigate a project's full footprint, query **each resource type separately**; disappearing containers do not mean volumes disappeared too.

## 8. Viewing actual labels with `inspect`

`ls --filter` locates resources; `inspect` shows detailed metadata for verification.

### 8.1. Inspect container

~~~bash
docker compose ps -q db
~~~

This command returns the `db` container ID for the project from the current configuration. Copy the ID and run:

~~~bash
docker container inspect CONTAINER_ID
~~~

In the JSON output, locate `Config.Labels`:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.service": "db",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

This is an **illustrative excerpt of the labels object**, not the entire JSON returned by `docker container inspect`. Docker may attach additional internal labels.

There is no need to guess container names: you can retrieve the ID from `docker compose ps -q` or from `docker container ls -a --filter ...`.

### 8.2. Inspect network

First find the network name/ID:

~~~bash
docker network ls --filter "label=com.docker.compose.project=labels_lab"
~~~

Then:

~~~bash
docker network inspect NETWORK_ID_OR_NAME
~~~

In the network JSON, the `Labels` field may contain:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.network": "backend",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

### 8.3. Inspect volume

~~~bash
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
docker volume inspect VOLUME_NAME
~~~

The `Labels` field of a Compose-created named volume may contain:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.volume": "dbdata",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

To inspect the right resource type accurately, use `docker container inspect`, `docker network inspect`, or `docker volume inspect` accordingly. The examples above use placeholders `CONTAINER_ID`, `NETWORK_ID_OR_NAME`, and `VOLUME_NAME`: substitute the actual ID/name obtained from the previous command before running.

### Why is `docker compose config` not enough to know runtime labels?

`docker compose config` validates and displays the Compose configuration after interpolation. It can display **custom labels** written in YAML, whereas standard labels attached by Compose **when managing resources on Docker Engine** can only be verified reliably using `inspect`. Therefore:

1. Use `config --quiet` to verify input configuration validity.
2. Use `up -d` to create the stack when runtime inspection is needed.
3. Use label filters and `inspect` to verify actual runtime labels.

## 9. What happens to labels during the project lifecycle?

### 9.1. On `up` or container recreation

When Compose creates a new container for service `db`, that container receives standard project/service labels and configured custom labels. If the service is recreated (for example due to an image or config change), the **container ID may change**, while the project/service labels still indicate its role in the stack. That is why tracking by labels is more reliable than hardcoding container IDs.

### 9.2. On `stop`

~~~bash
docker compose stop
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

Stopped containers still exist and still carry their labels, so `-a` is needed to see them. Networks and volumes are also not deleted simply by `stop`.

### 9.3. On `down`

~~~bash
docker compose down
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
~~~

After a normal `down`, project-created containers and default networks are typically removed, while **named volumes are preserved**. Thus, the container and network filter commands may return empty results, while `docker volume ls` still displays `dbdata`. This behavior is intentional to preserve data.

Do not treat remaining volumes as "junk" just because the project no longer has running containers. Before deleting a volume, determine whether the data is still needed, requires backup, and has a recovery plan if deleted by mistake.

**`docker compose down -v` can delete named volumes containing database data.** Use it only in test environments where data loss is acceptable; volumes marked `external` fall outside Compose's internal deletion scope.

### 9.4. Service removed from YAML: traces of an "orphan"

Suppose an earlier version had a `worker` service. After you remove `worker` from `compose.yaml` and run `up -d` again, an old container may still exist under the same project. This is an **orphan container** in Compose terminology.

Trace it by label:

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

Compare the `com.docker.compose.service` label of the discovered containers with the active services in:

~~~bash
docker compose config --services
~~~

If you find a service removed from the configuration, verify that the container truly needs cleanup and does not belong to another stack accidentally sharing the same project name. Once confirmed, Compose supports `--remove-orphans` for appropriate commands, such as `docker compose up -d --remove-orphans` or `docker compose down --remove-orphans`. This removes containers; do not apply it indiscriminately to a project shared across multiple teams.

## 10. `external` resources and tracing limitations

Not everything a service uses gets labeled with the project by Compose.

### 10.1. Network shared across multiple projects

Example where `shared_backend` was pre-created by an administrator:

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: shared_backend
~~~

Compose only **references** the `shared_backend` network. It does not create a new network carrying `com.docker.compose.project` for the current project; you cannot assume a shared network can be found by filtering on the project label.

Because the network exists independently, inspect the network directly and check the list of containers attached to it. One network can serve multiple projects at once; even if a project label happens to exist on the network, it does not mean every container attached to it belongs to that project.

### 10.2. External volume

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - shared_dbdata:/var/lib/postgresql/data

volumes:
  shared_dbdata:
    external: true
    name: existing_dbdata
~~~

Compose uses the pre-existing `existing_dbdata` volume and **does not create or automatically attach the current project's label**. Inspect this resource with `docker volume inspect existing_dbdata`; do not conclude it is unused simply because `label=com.docker.compose.project=...` returns nothing.

### 10.3. Bind mounts and file-based secrets

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - ./config:/app/config:ro
~~~

`./config` is a path on the host filesystem. There is no corresponding Docker named volume listed via `docker volume ls`, and hence no automatic volume label for this bind mount.

In single-host Compose environments, secrets sourced from local files are typically provided to containers via file mounts rather than Swarm secrets managed by `docker secret ls`. For investigative purposes, check the `secrets` configuration, containers granted access, and secure source files; do not assume every secret will appear as a Docker object carrying a project label.

### 10.4. Labels do not imply global ownership

A project label is only meaningful on the **Docker Engine currently being queried**. Two different machines or two different Docker contexts can both contain a `labels_lab` project completely unrelated to one another. When investigating in CI, first verify:

~~~bash
docker context show
docker info
~~~

Only then run label filters on the right Engine. Avoid putting deletion commands in scripts without verifying that the Docker context and project name target the intended environment.

## 11. Managing custom labels systematically

Beyond standard labels, operations teams can declare custom metadata to make resources easier to locate.

### 11.1. Consistent labeling

Example:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      org.example.owner: team-platform
      org.example.env: integration
      org.example.cost-center: cc-123

networks:
  backend:
    labels:
      org.example.owner: team-platform

volumes:
  appdata:
    labels:
      org.example.owner: team-platform
      org.example.retention: manual-review
~~~

Custom label choices depend on internal project conventions. Helpful principles:

- Use stable key names with a dedicated namespace to prevent collisions.
- Values must be **non-sensitive** metadata, never containing secrets or private data.
- Attach labels to the **exact resource type** if you want to filter with `container ls`, `network ls`, or `volume ls` respectively.
- For variables changing per CI run, ensure values interpolate cleanly and do not leak sensitive info.
- Do not rely on custom labels as a substitute for Docker access control, network policies, or backups.

### 11.2. Mapping syntax vs. list syntax for labels

Compose allows declaring container labels as a mapping:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      org.example.env: dev
      org.example.owner: platform
~~~

Or as a list:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      - "org.example.env=dev"
      - "org.example.owner=platform"
~~~

With matching values, both serve the same purpose of attaching metadata to the container. Mappings are usually easier to read as label counts grow; lists are handy for `KEY=VALUE` patterns. When switching formats, keep exact key names and values intact.

**Do not confuse `services.api.labels` with `deploy.labels`:** in environments supporting service-level deploy models, `deploy.labels` has different semantics. When you want to filter **local Compose containers** with `docker container ls --filter label=...`, place labels directly under the service as shown above.

## 12. Real-world investigation scenario: "Project is down, why is data still there?"

Suppose a test job ran `docker compose down`, yet a volume named something like `labels_lab_dbdata` still sits on the Engine. Instead of deleting it immediately, follow these steps:

**Step 1 — Verify which Engine you are inspecting.**

~~~bash
docker context show
docker info
~~~

If the CI job ran on a different Engine, results on your local machine cannot tell you the state of that job.

**Step 2 — List resources by project label.**

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
~~~

If containers and networks are absent yet the volume still shows up, this matches the default behavior of `down`.

**Step 3 — Inspect the volume before making a decision.**

~~~bash
docker volume inspect VOLUME_NAME
~~~

Examine `Labels`, volume name, driver, mountpoint, and auxiliary info. The `com.docker.compose.volume=dbdata` label helps correlate it with the volume key in Compose YAML. Labels do not tell you whether the volume holds data that must be retained; that requires checking the database/application context.

**Step 4 — Choose the right action.**

- If the project will be started again and data must be kept: **leave the volume intact** and run `docker compose up -d` when needed.
- If the volume holds disposable test data: confirm its name and scope, ensure no other stack uses it, and only then run an approved cleanup procedure.
- If it is an external/shared volume: identify the actual owning projects and owners before modifying anything, as Compose labels alone cannot establish full ownership.

Bottom line: **tracing with labels helps establish origin, but does not replace impact assessment before deleting data**.

## 13. Common errors when filtering resources by label

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `docker container ls` misses target container | Default command shows running containers only | Use `docker container ls -a` |
| Project filter returns empty | Misspelled project name, wrong `-p`/`COMPOSE_PROJECT_NAME`, or wrong Docker context | Check `docker compose config`, `docker context show`, inspect container |
| Same `db` service appears in multiple places | Multiple projects share the same service name | Combine `project` and `service` filters |
| Container name differs from predicted | Naming rules changed or `container_name` is set | Use project/service labels as the tracing anchor |
| Network works yet is missing from project label filter | Network declared `external: true` or created externally | Inspect network by actual name/ID |
| Volume remains after `down` | Named volumes are preserved by default | Assess data retention needs; do not auto-delete |
| Volume is in config yet missing from filter | `external` volume, not yet created, or inspecting wrong Engine | Check `volumes` section, `docker volume inspect`, and context |
| `com.example.team` appears on container but not network | Labels were only placed under `services` | Add separate labels under `networks` declaration if needed |
| Setting `com.docker.compose.project` manually in YAML errors | The `com.docker.compose.` prefix is reserved by Compose | Remove manual reserved label, use a valid project name |
| Label changed yet old resource keeps old value | Labels are applied at creation time; not all config updates recreate resources | Inspect actual resource, follow proper recreation flow and check data impact |
| Another test run fails with `port is already allocated` | Different project names still publish the same host port | Choose different published ports or omit publishing when internal-only |
| Deleted wrong stack by project name | Two teams used the same project name on the same Engine | Namespace project names by team/job, confirm context and labels before acting |

### Short verification workflow

~~~text
Verify Docker context
          │
          ▼
Determine effective project name
          │
          ▼
Filter containers / networks / volumes by project label
          │
          ▼
Inspect suspect resources
          │
          ▼
Cross-check services/networks/volumes with Compose YAML
          │
          ▼
Decide to keep, recreate, or clean up in a controlled manner
~~~

## 14. Practice exercises

**Exercise 1 — Identify the project.** Given a configuration with `name: labels_lab`, explain the project label value when running:

~~~bash
docker compose up -d
docker compose -p labels_ci_7 up -d
~~~

Explain why running both on one Engine does not automatically avoid a conflict on host port 8080.

**Exercise 2 — Trace all three resource types.** After starting the `labels_lab` stack, find:

1. All containers belonging to the project.
2. Only the container for service `db`.
3. The network with key `backend`.
4. The named volume with key `dbdata`.

Use `--filter "label=..."` instead of guessing container names.

**Exercise 3 — Inspect and explain.** Inspect container `db`, network `backend`, and volume `dbdata` in turn. Name at least two meaningful standard labels for each resource type; distinguish the YAML key from the actual Docker name.

**Exercise 4 — Test the lifecycle.** Run `docker compose stop`, check containers with `container ls -a`, then run `docker compose down`. Compare the lists of containers, networks, and volumes before and after; explain why the volume may still exist.

**Exercise 5 — Custom labels.** Add `org.example.course: devops` to service `adminer` and network `backend`. After updating the stack, use label filters to verify which resources received the new label. Why did the volume not automatically receive that label?

**Exercise 6 — External resources.** Suppose a project uses network `shared_backend` with `external: true`. Explain why filtering networks by `com.docker.compose.project` might not return that network even though the project's services connected successfully.

**Exercise 7 — CI scenario.** Two test runs share an Engine, use identical configurations, and both have a service named `db`. Propose project names, a method for filtering logs/containers by project, and a way to keep each run's volumes from mixing. Name at least one case where different project names alone are still insufficient to prevent conflicts.

**Completion criteria:** you can determine the effective project name, filter containers/networks/volumes accurately by labels, read labels with `inspect`, distinguish Compose-managed resources from external/bind mounts, and explain leftover volume traces after a stack is torn down.

## Conclusion

Labels are an essential mechanism for answering **"which project does this Docker resource belong to, and what role does it play?"** Docker Compose attaches standard labels to the containers, networks, and named volumes it manages; users can add custom metadata to trace environments and owners. Combining **accurate project names, label filters, `inspect`, and an understanding of container/network/volume lifecycles** lets you systematically operate multi-container development and integration-test stacks, especially when debugging failures, distinguishing runs, or protecting persistent data before cleanup.
