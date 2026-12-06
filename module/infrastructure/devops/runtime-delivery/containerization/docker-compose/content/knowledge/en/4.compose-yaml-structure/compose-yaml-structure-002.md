# Roles of services, networks, volumes, configs, and secrets in Compose YAML

## Lesson Objectives

After completing this lesson, you will be able to:

- Read and explain the five core blocks of a `compose.yaml` file: `services`, `networks`, `volumes`, `configs`, and `secrets`.
- Distinguish **top-level resource declarations** from **granting permissions or attaching resources to individual services**.
- Design communication paths between containers via networks, separate persistent data into volumes, and distribute configuration and sensitive information using the proper mechanisms.
- Write and verify a Docker Compose stack consisting of Nginx and PostgreSQL, with a private network, named volume, config, secret, and healthcheck.
- Recognize common mistakes when configuring networks, mounts, application configuration, secrets, or stack teardown operations.

This lesson belongs to the **Compose YAML Structure** chapter of the **DEVOPS_DOCKER_COMPOSE** module. This module focuses on declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; then building reproducible development or integration testing environments, handling dependencies, secrets, persistent data, and runtime incidents. The five blocks in this lesson form the foundation of that configuration.

## 1. The Big Picture: Five Blocks, Five Responsibilities

A Compose file is a YAML document describing the **desired state** of a multi-service application. Compose reads this document and coordinates with Docker Engine to create or update containers and the required resources.

| Top-level block | Question this block answers | Example | How does a service use it? |
| --- | --- | --- | --- |
| `services` | Which application components will run, and with what image, command, ports, environment variables, and policies? | `web`, `api`, `db` | Each entry is a service; inside the service you declare the resources it needs. |
| `networks` | How do services connect, discover, and isolate from one another? | `frontend`, `backend` | `services.<name>.networks`. |
| `volumes` | Which data must persist beyond a container's lifecycle or be shared via the filesystem? | `db_data` | `services.<name>.volumes`. |
| `configs` | Which **non-secret** configuration files are provided to containers without rebuilding the image? | `nginx_config` | `services.<name>.configs`. |
| `secrets` | Which passwords, tokens, or keys should only designated services receive? | `db_password` | `services.<name>.secrets`. |

The key difference lies in **declaration scope**:

- `services` directly declares the components that run the application.
- Top-level `networks`, `volumes`, `configs`, and `secrets` declare or reference resources **that can be shared by multiple services**. They are **not attached to all services by default**.
- To use a named resource, a service must reference that exact name in the corresponding field. One service can use multiple networks, volumes, configs, and secrets simultaneously.

Minimal YAML skeleton:

```yaml
services:
  app:
    image: example/app
    networks:
      - app_net
    volumes:
      - app_data:/data
    configs:
      - app_config
    secrets:
      - app_secret

networks:
  app_net:

volumes:
  app_data:

configs:
  app_config:
    file: ./config/app.conf

secrets:
  app_secret:
    file: ./secrets/app_secret.txt
```

This is a **structural example**: the `example/app` image is purely illustrative and not guaranteed to exist for execution; the full lab in section 7 uses concrete images.

Compose does not require the exact ordering of the five blocks shown above, but this arrangement helps readers move from the application down to its resources. Key names and YAML indentation must be exact: `services` ends with an **s**, whereas an individual service might be `app`; singular `network` **cannot** replace top-level `networks`.

## 2. `services`: Describing the Components to Run

A **service** is the unit that declares how to run a type of application component. A service can spawn one or more containers with the same configuration, depending on how it is run and its scaling settings. The service name serves both as a configuration identifier and typically for internal DNS discovery on shared networks.

```yaml
services:
  api:
    image: myorg/api:1.0
    command: ["./start-api"]
    environment:
      LOG_LEVEL: info
      DB_HOST: db
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    networks:
      - backend

networks:
  backend:
```

**Note:** `myorg/api:1.0` and `./start-api` merely illustrate a team's application; without a corresponding Dockerfile/binary, this example cannot run on its own.

Commonly encountered fields under a service:

| Property | Role |
| --- | --- |
| `image` | Selects an existing image; in self-built projects, `build` can be used. |
| `command` / `entrypoint` | Specifies the process to run inside the container. |
| `environment` / `env_file` | Provides environment values to the process; suitable for general configuration, not a secret-protection mechanism. |
| `ports` | Publishes container ports to the host, e.g., to access an API from a browser. |
| `networks` | Attaches the service to one or more Compose networks. |
| `volumes` | Attaches a named volume, bind mount, or appropriate mount type into the container filesystem. |
| `configs` / `secrets` | Grants read access to configuration files or secrets for that service. |
| `healthcheck` | Describes the command that evaluates whether the container meets health criteria. |
| `depends_on` | Describes startup ordering relationships; with `condition: service_healthy`, waits for the dependency to reach the healthy state. |
| `restart` | Specifies the container restart policy based on runtime conditions. |

**Distinguishing service vs. container:** `api` is a logical definition. When running `docker compose up -d`, the Engine creates the corresponding container. A container can be replaced after `up --force-recreate`, while the service name and configuration remain unchanged.

**Distinguishing internal port vs. host port:** with `"127.0.0.1:8080:8080"`, the application inside the container listens on port 8080, and the host accesses it via `127.0.0.1:8080`. Between containers on the same network, another service uses `api:8080`, not `localhost:8080`, and typically does not need `ports`. `localhost` inside a container refers only to that container itself.

## 3. `networks`: Connecting and Partitioning Communication

### 3.1. The Default Network

If `networks` is not declared on services, Compose typically creates a `default` network for the project and attaches the services to it.

```yaml
services:
  api:
    image: example/api
  db:
    image: postgres:16-alpine
```

On this default network, when the `api` service runs with a suitable program, it can connect to `db:5432` via the service name. There is no need to hardcode container IPs, because IPs can change on every recreation.

*The snippet above only illustrates the networking mechanism and is not a directly runnable stack because `example/api` is a hypothetical image and the database does not declare a password.*

### 3.2. Explicit Networks and Frontend/Backend Segmentation

To isolate services that do not need direct communication:

```yaml
services:
  proxy:
    image: nginx:alpine
    networks:
      - frontend

  api:
    image: example/api
    networks:
      - frontend
      - backend

  db:
    image: postgres:16-alpine
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true
```

- `proxy` and `api` share `frontend`, so they can communicate over this network.
- `api` and `db` share `backend`, so they can communicate over this network.
- `proxy` and `db` **have no network in common**, so there is no direct connection path across the two declared Compose networks.
- `internal: true` creates a network capable of isolating traffic from external access. This is a network connectivity property and does not fully replace application-level security controls.
- `api` can still make outbound connections via `frontend` if that network permits it.

**Two easily confused properties:**

- `networks.<name>.external: true` means the network is managed **outside** the project lifecycle. Compose looks for an existing network; if absent, it fails with an error instead of creating one.
- `ports` maps ports to the host; it is **not** a mechanism for connecting two services onto the same network. A database does not need to publish a port to the host for an API to use `db:5432`.

In a real stack, limit the number of services on the network containing the database and publish to the host only the ports truly needed.

## 4. `volumes`: Keeping Data Outside the Container Lifecycle

A container has a writable filesystem layer, but that layer can be lost when the container is deleted or recreated. A **named volume** is a storage resource managed by Docker with a lifecycle independent of containers, making it suitable for databases, persistent queues, or data that must survive updates.

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: local-example-only
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Here:

- `volumes.db_data` declares a **named volume** at the application scope.
- `services.db.volumes` mounts that volume at `/var/lib/postgresql/data` inside the PostgreSQL container.
- Docker persists data in the volume even if the `db` container is replaced.
- `docker compose down` removes project containers and networks by default while **preserving named volumes**. `docker compose down -v` can remove named volumes managed by Compose along with the data inside: only use it when intentionally deleting data.

The password in this small example is only an illustrative value to show structure; in the full lab, the password is moved to `secrets`.

### 4.1. How Does a Named Volume Differ from a Bind Mount?

| Mount type | Example service syntax | Who chooses the storage location? | Best suited for |
| --- | --- | --- | --- |
| **Named volume** | `db_data:/var/lib/postgresql/data` | Docker/volume driver | PostgreSQL, Redis data, artifacts requiring persistence. |
| **Bind mount** | `./src:/app` | Operator chooses host path | Syncing source code, development config files, logs viewed from the host. |
| **Anonymous volume** | `/var/lib/postgresql/data` | Docker assigns an unstable project-scoped name | Temporary container data; hard to reuse reliably upon recreation. |

Bind mounts use host paths accessible to the Docker daemon; when using Docker Desktop or a remote Docker context, data location and file-sharing mechanics differ from a Linux Engine running directly. Bind mounts do not need to be declared in the top-level `volumes` block.

### 4.2. Data Lifecycle and Volume Sharing

- A named volume can be declared as shared by multiple services, but **concurrent access depends on the application and filesystem**; do not attach the same database directory to two independent PostgreSQL servers and expect it to be safe.
- The actual volume name usually carries a project prefix, e.g., `myproject_db_data`, unless you configure a custom `name` or `external`.
- `external: true` on a volume requires the volume to exist beforehand, and Compose does not manage deleting that resource.
- A named volume **is not a backup**. Separate backup and restore procedures are needed for critical data.
- Changing the contents of a secret file or the `POSTGRES_PASSWORD` variable **does not automatically change the password of a database already initialized in the volume**: initialization variables take effect only when the data directory is empty.

See [Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/) and [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/).

## 5. `configs`: Distributing Non-Sensitive Configuration

`configs` creates or references configuration content to mount as a **file** inside a container. You can update operational configuration without repackaging files into a new image.

For example, an application needs `/etc/myapp/app.toml`:

```yaml
services:
  app:
    image: example/myapp
    configs:
      - source: app_settings
        target: /etc/myapp/app.toml

configs:
  app_settings:
    file: ./config/app.toml
```

**Two locations have distinct roles:**

1. `configs.app_settings.file` identifies the data source as `./config/app.toml` relative to the project directory.
2. `services.app.configs` **specifically grants** the config to `app`; `target` is the file path inside the container.

If another service also needs the config, you must add a `configs` entry to that service. Declaring the top-level `configs` block alone does not give every container the file.

### 5.1. Short and Long Syntax

```yaml
services:
  app:
    image: example/myapp
    configs:
      - app_settings
```

In short syntax, on **Linux containers**, the config is mounted at `/app_settings` by default. If the application expects a different filename or path, use the long syntax with `source` / `target`.

Configs are typically provided as **read-only** files. In Compose, a config source can come from `file`, `environment`, `content`, or `external` depending on Compose/platform capabilities. With a `file` source, certain permission details like `uid`, `gid`, and `mode` are not fully enforced by Docker Compose due to bind mount mechanics; do not rely on them to protect secrets.

**Choose `configs` when** the data is strictly non-sensitive configuration: Nginx reverse proxy rules, logging parameters, application config files, display messages. Do not use `configs` to distribute passwords because its purpose is not secret protection.

When the source content changes, the application may need a reload or restart to re-read it; Compose does not guarantee the application process automatically picks up new content.

See [Configs top-level element](https://docs.docker.com/reference/compose-file/configs/).

## 6. `secrets`: Providing Sensitive Data per Service

A secret holds values whose exposure must be restricted, such as database passwords, API keys, or private certificates. Compose lets you declare secrets at the top level and **grant them only** to services that need them.

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In a **Linux container**, Compose mounts a secret as a file, defaulting to `/run/secrets/<secret_name>`. For instance, the PostgreSQL Official Image supports the `POSTGRES_PASSWORD_FILE` variable, so the variable value is only the **file path**, not the password itself.

**Not every application supports the `_FILE` convention.** For custom-written applications, your code must read the secret file's contents from the exact path; Docker Compose does not automatically turn a secret into an environment variable carrying the secret value.

Common secret sources:

- `file: ./secrets/db_password.txt`: reads content from a file on the machine executing Compose.
- `environment: DB_PASSWORD`: reads from an environment variable on the Compose runner; this is a Docker Compose feature, not equivalent to `docker stack deploy` support.
- `external: true`: references a secret resource managed by an external system, if supported by the corresponding backend.

### 6.1. Distinguishing `configs`, `secrets`, and `environment`

| Mechanism | How does data enter the container? | Suitable for passwords? |
| --- | --- | --- |
| `environment` | Process environment variables. | Avoid for secrets because they can be inspected or accidentally written to logs/debug output. |
| `configs` | Configuration file mounted for the service. | No; should be used for non-sensitive data. |
| `secrets` | Secret file mounted for authorized services. | Yes; control where the source is stored and host access permissions. |

**Limitations to understand accurately:**

- Docker Compose running on a standard Docker Engine does not turn a secret file into an encrypted secret vault with key rotation and centralized access control. With a `file` source, the source still resides on the host filesystem and Compose uses file mounts.
- Anyone with administrative privileges on the host or Docker daemon can potentially access sensitive data. Controlling Docker access and source file storage remains important.
- Secret sources should never be committed to Git. Add the appropriate paths to `.gitignore`, restrict file read permissions, and supply files via a CI secret store or organizational secret management system.
- Docker Docs currently describes **Compose secrets for Linux containers**, because Windows containers do not support single-file bind mounts used to provide secrets. Verify the container OS before relying on this example.
- Do not display secret contents with `cat` in recorded terminals or CI logs. When verifying, only check that the file exists and that the application authenticates successfully.

See [Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/) and [Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

## 7. Lab: A `compose.yaml` Using All Five Blocks

This lab uses two services to illustrate the structure:

- **`web`**: Nginx serving a simple page, configuration pulled from `configs`, port 8080 published on the host loopback interface.
- **`db`**: PostgreSQL using a named volume to persist the database and a secret containing the initialization password. The database is attached only to an internal network and does not publish any port to the host.

Nginx in this example only returns static content and **does not query PostgreSQL**. Having both join `backend` illustrates the built-in connectivity ready for replacing `web` with a real API in the next lesson. `depends_on` is used to demonstrate waiting on the database's healthcheck condition.

### 7.1. Prepare the Directory Structure

Create a lab directory, e.g., `compose-five-blocks`:

```text
compose-five-blocks/
├── compose.yaml
├── nginx/
│   └── default.conf
└── secrets/
    └── db_password.txt
```

**File `nginx/default.conf`:**

```nginx
server {
    listen 80;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "Docker Compose demo is ready\n";
    }
}
```

**File `secrets/db_password.txt`:** create it with a local editor, writing a password used solely for learning (e.g., generated by your OS password generator); do not push real passwords to Git or submit them in assignments. Ensure the file is non-empty and never print the value in logs. On Linux/macOS, you can generate a sample file with OpenSSL if available:

```bash
mkdir -p nginx secrets
openssl rand -hex 24 > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

These commands only create the secret; **you must create `nginx/default.conf` separately** as shown above. On Windows/PowerShell, use a file creation method suited to your OS instead of copying Bash commands verbatim.

### 7.2. Create the `compose.yaml` File

```yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
      - backend
    configs:
      - source: nginx_config
        target: /etc/nginx/conf.d/default.conf
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    networks:
      - backend
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  frontend:
  backend:
    internal: true

volumes:
  db_data:

configs:
  nginx_config:
    file: ./nginx/default.conf

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is a complete Compose file using a Docker Engine running **Linux containers**, a Compose plugin supporting `configs`/`secrets`, and the ability to pull the chosen images. If another service is already using port `8080` on the host, change the left-hand port number in `ports`.

### 7.3. Reading Line by Line by Resource

| Declaration location | Meaning in the stack |
| --- | --- |
| `services.web` | Runs Nginx and maps host `127.0.0.1:8080` to container port 80. |
| `services.db` | Runs PostgreSQL; has no `ports`, so the database port is not exposed to the host. |
| `networks.frontend` | Network for the web access tier. |
| `networks.backend.internal: true` | Externally isolated backend network; `web` and `db` both join so they can communicate internally. |
| `volumes.db_data` and `services.db.volumes` | Preserves PostgreSQL data at `/var/lib/postgresql/data` across container recreations. |
| `configs.nginx_config` and `services.web.configs` | Mounts the Nginx config file from the host to the exact path Nginx reads. |
| `secrets.db_password` and `services.db.secrets` | Only service `db` gets the secret mounted at `/run/secrets/db_password`. |
| `db.healthcheck` | Invokes `pg_isready` inside the container to check PostgreSQL. |
| `web.depends_on.db.condition` | Waits for `db` to be healthy before creating `web`. |

**Key observation:** even though secret `db_password` is declared at the top level, it is **not mounted into `web`**, because `web` does not list it in `services.web.secrets`. Similarly, the named volume is attached only to `db`, not `web`.

### 7.4. Check Syntax and Configuration Before Starting

Inside the directory containing `compose.yaml`, run:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Expected output:

- `docker compose version` prints the Compose plugin version.
- `docker compose config --quiet` exits cleanly without printing the entire interpolated configuration.
- `docker compose config --services` lists `web` and `db`.

If `nginx/default.conf` or `secrets/db_password.txt` has not been created at the proper paths yet, complete step 7.1 before concluding the configuration is ready.

**Scope of `config`:** this command verifies Compose structure and how fields are parsed; it **does not** prove Nginx can read the config, PostgreSQL can access the secret, or the volume has write permissions. Those must be verified at runtime.

### 7.5. Start and Verify at Runtime

When Docker Engine is running and can pull images:

```bash
docker compose up -d
docker compose ps
```

Open a browser at `http://127.0.0.1:8080`. If Nginx is configured properly, you will see `Docker Compose demo is ready`.

Verify the config file supplied to Nginx:

```bash
docker compose exec web nginx -t
```

Verify PostgreSQL and the secret **without printing the password value**:

```bash
docker compose exec db pg_isready -U demo -d demo
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo "secret file present"'
```

If you need to inspect issues:

```bash
docker compose logs web
docker compose logs db
docker compose ps -a
```

Common causes include: missing source files, wrong `target` path, Nginx syntax errors, host port already in use, Docker Engine not running, secret file permissions missing, or PostgreSQL needing time to initialize.

### 7.6. Prove That the Named Volume Preserves Data After `down`

Once the database is healthy, create a test table and insert a row:

```bash
docker compose exec db psql -U demo -d demo -c 'CREATE TABLE IF NOT EXISTS lesson_marker (id integer PRIMARY KEY);'
docker compose exec db psql -U demo -d demo -c 'INSERT INTO lesson_marker (id) VALUES (1) ON CONFLICT DO NOTHING;'
```

Stop and remove the project's containers and networks while **keeping the volume**:

```bash
docker compose down
```

Start again and check the data:

```bash
docker compose up -d
docker compose exec db psql -U demo -d demo -c 'SELECT * FROM lesson_marker;'
```

The expected result includes the row `id = 1`. The data remains because the PostgreSQL directory is mounted to a named volume, rather than residing solely on the old container's filesystem layer.

When finished with the lesson, stop the stack:

```bash
docker compose down
```

Do not use `docker compose down -v` if you want to keep the data for further practice. If you want to wipe **learning data** in the volume, verify the exact project and resource before intentionally deleting it.

## 8. Common Structural Mistakes and Fixes

### 8.1. Declaring a Resource but Forgetting to Attach It to a Service

**Wrong expectation:**

```yaml
services:
  api:
    image: example/api

secrets:
  api_token:
    file: ./secrets/token.txt
```

The secret is declared, but `api` does not have `secrets: [api_token]`, so it does not receive the secret file. The same principle applies to configs, volumes, and custom networks.

### 8.2. Confusing a Named Volume with a Host Directory Path

```yaml
services:
  app:
    image: example/app
    volumes:
      - app_data:/data       # named volume
      - ./src:/app           # bind mount from host directory

volumes:
  app_data:
```

Do not declare `./src` in the top-level `volumes` block. The path `./src` means mounting a host directory; the name `app_data` denotes a volume resource managed by Docker.

### 8.3. Connecting by Name Without a Shared Network

If `web` is only on `frontend` and `db` is only on `backend`, calling `db:5432` from `web` will not work across those separate networks. Grant an intermediate service (such as `api`) membership in both networks, or adjust your design. Do not expose the database port on the host just to mask an internal networking misconfiguration.

### 8.4. Using `configs` or `environment` for Real Passwords

Configs are generally readable by the attached process. Environment variables can appear in configuration dumps or logs. If the application supports reading files, use `secrets` and control the secret source. If the application only accepts environment variables, evaluate how they are supplied and restrict access separately rather than assuming renaming a variable to `SECRET_*` makes it safe enough.

### 8.5. Changing the Source Password While the Database Still Uses the Old Password

If PostgreSQL has already initialized data in `db_data`, replacing `secrets/db_password.txt` **does not automatically update** the user/password stored inside the database. An appropriate SQL password-change procedure is required; do not delete the volume to fix this error because you will lose data.

### 8.6. Confusing `depends_on` with Application Resilience

`depends_on: [db]` only enforces dependency startup order; it does not wait for the database to be ready. `condition: service_healthy` adds an initial readiness condition, yet applications still need retry handling if the database disconnects after startup.

### 8.7. Overusing `external: true`

`external: true` on a network or volume means the resource must already exist and be managed by another system; Compose will not create it if missing. Only use it when multiple projects or systems need to share a resource with an independent lifecycle. For small projects, declaring normal networks/volumes is usually easier to reproduce.

## 9. How to Evaluate a New Compose Design

When reviewing another stack's configuration, ask in order:

1. **Services:** what processes exist? Which services publish ports to the host? Are there healthchecks for critical dependencies?
2. **Networks:** who needs to talk to whom? Which services should not share a network? Does the backend need an internal network?
3. **Volumes:** which data needs persistence? Are backup/restore procedures in place? Would `down -v` destroy data that must be kept?
4. **Configs:** which configuration files do services need? Where are the source files located and are they mounted at the right `target`?
5. **Secrets:** how are sensitive values generated, granted, and read? Which services genuinely need them? Are secret sources kept out of Git?

### Self-Assessment Exercise

A team has an API, PostgreSQL, Redis, and a reverse proxy. The API must use PostgreSQL and Redis; the proxy only needs to talk to the API. Sketch or rewrite the Compose blocks so that:

- The proxy is on the `frontend` network, the API is on both `frontend` and `backend`, and the database/Redis are only on `backend`.
- PostgreSQL has a named volume for data, has a healthcheck, and the API waits for its healthy state at startup.
- The reverse proxy receives a config file and PostgreSQL receives a password secret; do not grant that secret to the proxy.
- The API has ordinary environment variables (e.g., `LOG_LEVEL`) and connects to the database via service name `db`, without hardcoded IPs.
- You can run `docker compose config --quiet` before `up` and verify separately that data remains after `down`.

**Passing criteria:** You can explain **why each resource appears at the top level**, **which service references that resource**, and **what happens when a service/container is recreated**. Each resource has its own responsibility, so one block should not be arbitrarily substituted for another.

## References

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/) — official structure of `compose.yaml`.
- [Services top-level element](https://docs.docker.com/reference/compose-file/services/) — service attributes and lifecycle.
- [Networks top-level element](https://docs.docker.com/reference/compose-file/networks/) and [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — default network, custom networks, DNS, and isolation.
- [Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/) — named volumes, external volumes, and drivers.
- [Configs top-level element](https://docs.docker.com/reference/compose-file/configs/) — providing configuration files to services.
- [Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/) and [Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — file/environment secret sources and per-service attachment.
- [Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` and healthcheck.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) and [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — validating configuration and managing resource lifecycles.
