# Compose File Structure with services, networks, and volumes

In the **Running Multi-Container Applications with Docker Compose** chapter, this lesson walks through reading and organizing a Compose file using three key top-level blocks: `services`, `networks`, and `volumes`. These three blocks describe which containers need to run, which networks connect them, and which data must be stored independently of the container lifecycle.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Compose brings multi-container configuration together in a declarative model, making development, testing, and deployment environments repeatable.

## 1. A Compose File Describes a Multi-Container Application

Docker Compose uses a YAML file to describe the services and resources an application requires. Instead of memorizing multiple `docker run` commands with network, volume, and environment variable flags, operators declare the configuration in one or more Compose files and use `docker compose` to create and manage the application.

A minimal structure:

```yaml
services:
  api:
    image: example/orders-api:1.0

  db:
    image: postgres:16

networks:
  backend:

volumes:
  db-data:
```

In this structure:

- `services` declares the components that run as containers, such as the API and database.
- `networks` declares the networks used to connect services.
- `volumes` declares storage areas managed independently of containers.

Compose files are processed according to the modern Compose Specification. The top-level `version` attribute in older Compose files has become obsolete informational metadata and does not need to be added to new files. You can start directly with `services`.

```mermaid
flowchart TB
    CF[Compose file YAML]
    S[services]
    N[networks]
    V[volumes]
    API[Service api]
    DB[Service db]
    FE[Network frontend]
    BE[Network backend]
    DATA[Named volume db-data]
    CF --> S
    CF --> N
    CF --> V
    S --> API
    S --> DB
    N --> FE
    N --> BE
    V --> DATA
    API --- FE
    API --- BE
    DB --- BE
    DB --- DATA
```

`services`, `networks`, and `volumes` are top-level YAML keys. A service references networks and volumes by the names declared in those corresponding blocks.

## 2. The `services` Block: Declaring Application Components

`services` is the central block of a Compose file. Each child key is the name of a service; its value describes how Compose creates and runs containers for that service.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
```

Compose creates containers for the `api` and `db` services. Service names also play a role in service discovery: containers on the same network can use service names to find one another via internal DNS.

### 2.1. `image` and `build`

A service can use an existing image from a registry or build an image from source:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.0

  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
    image: example/orders-worker:dev
```

- `image` specifies the image that the container will use.
- `build.context` specifies the build context sent to the builder.
- `build.dockerfile` selects the Dockerfile inside the build context.
- Both `build` and `image` can be declared: Compose builds the image and tags it according to `image` when configured appropriately.

If only `image` is present, Compose can pull the image from the registry if it is missing locally and the pull policy permits. If `build` is present, Compose can build the image from the context depending on the invoked command.

### 2.2. `ports` and `expose`

`ports` publishes container ports to the host:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
```

The left side is the host port; the right side is the container port. You can also specify a host IP address:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

This example binds the host port only on loopback, which is suitable when only clients on the host should have access. Exact publishing behavior also depends on the Docker platform and network configuration.

`expose` documents ports that a service provides to other containers on the network; it does not publish ports to the host:

```yaml
services:
  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
```

On a user-defined network, containers can usually connect to a listening application port without `expose`. This field mainly serves as metadata and documentation for internal ports; it does not replace network configuration or firewalls.

### 2.3. `environment` and `env_file`

`environment` declares environment variables passed into the container:

```yaml
services:
  api:
    image: example/orders-api:1.0
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
```

You can use `env_file` to load a group of variables from a file:

```yaml
services:
  api:
    image: example/orders-api:1.0
    env_file:
      - ./config/api.env
```

`environment` takes precedence over `env_file` if the same variable is declared in both places. A `.env` file next to the Compose file primarily provides variable interpolation in the Compose model; it does not automatically inject all variables into containers. Distinguish clearly between `.env`, `env_file`, and `environment`.

Do not place passwords or tokens directly in committed Compose files. Use appropriate secret management for sensitive data and protect env files containing environment-specific values.

### 2.4. `command` and `entrypoint`

You can override the image's default command:

```yaml
services:
  worker:
    image: example/orders-worker:1.0
    command: ["python", "worker.py"]
```

`entrypoint` overrides the image's `ENTRYPOINT`. `command` provides the default command or arguments corresponding to the image configuration. Understand how these two fields interact with `ENTRYPOINT` and `CMD` in the Dockerfile to avoid inadvertently dropping a required executable or argument.

### 2.5. `restart`, `healthcheck`, and `depends_on`

`restart` describes the policy for restarting a container when its process exits:

```yaml
restart: unless-stopped
```

`healthcheck` defines how to verify a service's readiness status:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s
```

In Compose, `depends_on` can define startup order and dependency conditions:

```yaml
depends_on:
  db:
    condition: service_healthy
```

`service_healthy` requires the `db` service to reach the healthy state before Compose starts the dependent service during `up`. If only the short syntax `depends_on: - db` is used, Compose guarantees creation/startup order, which does not mean the database is ready to accept connections.

A healthcheck does not replace application-level retry capability. In real operations, the database may still restart or become temporarily unreachable after the API is running; the application must handle reconnection and backoff.

## 3. The `networks` Block: Defining Communication Scopes

Top-level `networks` declares the networks used by the project. Services join a network by referencing its name under the service configuration.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
```

In this example, the API joins both `frontend` and `backend`; the database joins only `backend`. Containers on `frontend` do not automatically communicate with the database because they share no common network. The API acts as the component bridging the two networks.

### 3.1. Default Compose Network

If top-level `networks` is omitted and no custom network is specified for services, Compose creates a default network for the project. Services in the same project connect to that network and can resolve one another by service name.

Minimal example:

```yaml
services:
  api:
    image: example/orders-api:1.0
  db:
    image: postgres:16
```

Both services join the default network. The API can use the hostname `db` to connect to the database if the application is listening on the right port.

When you need to separate communication zones or attach specific driver settings, declaring networks explicitly makes the file easier to read and control.

### 3.2. `driver` and `internal`

A network can declare a driver:

```yaml
networks:
  backend:
    driver: bridge
```

`bridge` is typically used for containers on the same Docker Engine. In Swarm environments, overlay networks provide connectivity across nodes according to cluster configuration.

You can configure a network in internal mode:

```yaml
networks:
  data-net:
    driver: bridge
    internal: true
```

`internal: true` creates a network isolated from external connectivity according to Docker network behavior. If a service needs Internet access or another network, design an appropriate additional network. Do not set `internal` solely to hide ports; port publishing, firewalls, and network isolation are separate aspects that must be evaluated.

### 3.3. Network Aliases

A service can have additional aliases within the scope of a network:

```yaml
services:
  db:
    image: postgres:16
    networks:
      backend:
        aliases:
          - orders-database

networks:
  backend:
```

Other containers on `backend` can use either the service name `db` or the alias `orders-database` to resolve the endpoint. An alias is valid only on the network where it is declared.

### 3.4. External Networks

You can instruct Compose to use a network that already exists outside the project:

```yaml
networks:
  shared-proxy:
    external: true
    name: shared-proxy
```

With `external: true`, Compose does not create or manage the lifecycle of that network as an internal project resource. The network must exist before running Compose; otherwise deployment will fail. You can create it beforehand with:

```bash
docker network create shared-proxy
```

External networks are useful when multiple Compose projects need to connect through a shared network. Carefully control which services join this network, since its communication scope extends beyond a single project.

## 4. The `volumes` Block: Declaring Persistent Data

Top-level `volumes` declares named volumes used by the project. Services reference those volumes in their own `volumes` section.

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

`db-data` is the logical name in the Compose file. Docker creates a named volume and mounts it at `/var/lib/postgresql/data` inside the database container. Volume data exists independently of the container; if the container is removed and recreated, the service can reuse that volume.

### 4.1. Configuring the Volume Driver

By default, Compose uses the local volume driver:

```yaml
volumes:
  db-data:
    driver: local
```

You can specify driver options when supported by the backend:

```yaml
volumes:
  shared-data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /srv/shared-data
```

This example configures the local driver to use a host path in bind mode. Ensure the host path exists with appropriate permissions. For standard bind mounts, you can declare them directly on the service; a top-level volume entry is unnecessary unless you need a name or shared configuration.

### 4.2. External Volumes

If a volume is already created and managed outside the Compose project:

```yaml
volumes:
  database-data:
    external: true
    name: production-database-data
```

Compose uses the volume whose actual name is `production-database-data` and does not create or remove it as part of the project lifecycle. The volume must exist before running Compose:

```bash
docker volume create production-database-data
```

External volumes suit data managed independently of the project, though you should avoid having multiple applications write concurrently to the same volume unless the applications or filesystem support that sharing model.

### 4.3. Named Volumes vs. Bind Mounts on a Service

A named volume references a name declared under top-level `volumes`:

```yaml
services:
  db:
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

A bind mount references a path on the host:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Named volumes are suited for application data that must survive container lifecycles and be managed by Docker. Bind mounts are suited when directly sharing a host path, such as source code or configuration files.

### 4.4. Long Syntax and Short Syntax

Short syntax is concise:

```yaml
volumes:
  - db-data:/var/lib/postgresql/data
```

Long syntax is more explicit:

```yaml
volumes:
  - type: volume
    source: db-data
    target: /var/lib/postgresql/data
    read_only: false
```

Long syntax is helpful when specifying extra attributes such as `read_only`, `volume` options, or bind options. For bind mounts, you can set `create_host_path: false` in supporting Compose implementations to require the source path to exist rather than automatically creating a host directory on a typo.

## 5. Complete Example: API and PostgreSQL

The example below illustrates how the three blocks work together. The API connects to PostgreSQL over the `backend` network; the API port is published to the host; the database uses a named volume to persist data.

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_USER: orders
      DB_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD before starting}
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
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD before starting}
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      backend:
        aliases:
          - orders-database
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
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

volumes:
  db-data:
```

Structure breakdown:

- `services.api` defines the API and publishes container port `8080` to host port `8080`.
- `services.db` defines PostgreSQL, receives database settings, and mounts data at `/var/lib/postgresql/data`.
- `services.api.networks` attaches the API to both frontend and backend.
- `services.db.networks` attaches the database only to backend, so the database is not directly on the frontend network.
- `services.db.networks.backend.aliases` adds the name `orders-database` for the database endpoint on backend.
- `services.api.depends_on` requires the database to be healthy before starting the API during `up`.
- `volumes.db-data` declares the named volume used by the database.
- `networks.frontend` and `networks.backend` declare two separate communication zones.

In this example, `DB_PASSWORD` is required from the environment or a `.env` file used for Compose interpolation. Do not commit real values to the repository. For production environments, use the platform's secret mechanism instead of passing passwords directly as environment variables.

```mermaid
flowchart LR
    HOST[Client on host]
    API[Service api]
    DB[Service db]
    FE[(frontend network)]
    BE[(backend network)]
    VOL[(db-data volume)]
    HOST -->|8080:8080| API
    API --- FE
    API --- BE
    DB --- BE
    DB --- VOL
```

## 6. Compose Projects and Actual Resource Names

Compose groups resources by project. By default, the project name is typically derived from the project directory name; it can be overridden with `-p`, the `COMPOSE_PROJECT_NAME` variable, or the top-level `name` attribute under the Compose Specification.

Example:

```bash
docker compose -p orders-dev up -d
```

Compose usually generates resource names prefixed with the project name, for example:

```text
orders-dev-api-1
orders-dev-db-1
orders-dev_backend
orders-dev_db-data
```

Exact names may vary depending on `container_name`, `name`, or the Compose version. Applications should not depend on Compose-generated container names; use service names via internal DNS instead.

### 6.1. Separating Projects Across Environments

You can use the same Compose file with different project names:

```bash
docker compose -p orders-dev --env-file config/dev.env up -d
docker compose -p orders-staging --env-file config/staging.env up -d
```

Different project names keep Compose-managed resources separated. However, if configurations point to the same external network or external volume, projects may still share those resources. Verify external resource names and access permissions explicitly.

## 7. Lifecycle of Networks and Volumes

When running `docker compose up -d`, Compose reads the configuration, creates necessary networks and volumes, pulls or builds images, and then creates and starts containers according to dependencies.

Common commands:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs -f
docker compose exec api sh
docker compose down
```

`docker compose config` merges and validates the Compose configuration after variable interpolation. Its output may contain sensitive values if placed in environment variables; control where you store or share this output.

`docker compose down` stops and removes the containers and networks created by Compose for the project. Named volumes are typically preserved so data can be reused on redeployment. If `-v` is added:

```bash
docker compose down -v
```

Compose deletes the named volumes declared in the project and can cause database data loss. Do not use `-v` in environments with data to retain without confirming backups and the intent to delete.

External networks and external volumes are not part of the normal project creation/deletion lifecycle. Compose uses them without managing their deletion like internal resources.

## 8. Common YAML Structure Mistakes

Because Compose files are YAML, indentation and data types matter greatly. Common mistakes:

| Mistake | Cause | Fix |
|---|---|---|
| `services` nested under `networks` | Incorrect indentation turns a top-level key into a child key | Align `services`, `networks`, and `volumes` at the same level |
| Service references a non-existent volume | Typo or missing top-level `volumes` declaration | Declare the exact name at the top level |
| Service cannot connect to database | Two services share no common network or wrong hostname | Check service-level `networks` and use service name/alias |
| Incorrect port mapping | Swapped host/container order or missing quotes | Use `"HOST:CONTAINER"` string syntax and verify the listening port |
| Volume data deleted | Ran `docker compose down -v` or removed the volume | Check volume lifecycle and back up before deletion |
| External network/volume not found | Resource not yet created or wrong `name` | Create it beforehand and verify the exact resource name |
| Database not ready when API starts | Short-form `depends_on` only controls order | Use a healthcheck with `condition: service_healthy`, plus retries in the API |
| Wrong type in environment config | YAML auto-converts numbers/booleans or interpolation is missing | Quote values meant to be strings and use required interpolation where appropriate |

## 9. Validating a Compose File Before Deployment

Before creating containers, run:

```bash
docker compose config
```

This command catches invalid YAML, missing interpolated variables, and malformed Compose structures. Note that interpolated output may contain sensitive values; do not send raw output to unauthorized destinations.

List recognized services:

```bash
docker compose config --services
```

List volumes:

```bash
docker compose config --volumes
```

After deployment:

```bash
docker compose ps
docker compose logs --tail=100 api
docker network ls
docker volume ls
```

Inspect a specific network or volume:

```bash
docker network inspect orders-dev_backend
docker volume inspect orders-dev_db-data
```

Actual names depend on the project name. Obtain the names from `docker compose ps`, `docker network ls`, and `docker volume ls` rather than guessing.

## 10. Principles for Maintainable Compose Files

- Each service should represent a component with its own deployment lifecycle, such as an API, worker, database, or cache.
- Use explicit image tags or digests; production should pin tested artifacts.
- Split networks according to required communication scopes; avoid placing every service on a single network unnecessarily.
- Publish ports only for components that need access from the host or externally; internal traffic should use shared networks.
- Use named volumes for data that must persist across container recreations.
- Use bind mounts for host source code or config files that need direct sharing, considering read-only mode.
- Use external resources when a resource's lifecycle is managed outside the Compose project.
- Declare healthchecks for services whose readiness can be tested; do not treat startup order as readiness.
- Avoid `container_name` unless specifically required; service names work better with DNS and scaling.
- Separate configuration by environment and never commit secrets.
- Use `docker compose config` to validate configuration before running.
- Understand `down`, `down -v`, and prune commands before acting on data.

## 11. Conclusion

A Compose file describes a multi-container application through top-level blocks. `services` defines images/builds and how each component runs; `networks` defines communication zones and which services participate in each; `volumes` defines data managed independently of containers. Services reference networks and volumes by name, making the deployment structure readable, verifiable, and reusable.

When these three blocks are organized properly, the API can communicate with the database over a private network, the database persists data in a named volume, and only necessary ports are published to the host. Understanding project scope, external resources, healthchecks, and the `down`/`down -v` lifecycle enables controlled Compose operations while avoiding accidental data loss during redeployment.
