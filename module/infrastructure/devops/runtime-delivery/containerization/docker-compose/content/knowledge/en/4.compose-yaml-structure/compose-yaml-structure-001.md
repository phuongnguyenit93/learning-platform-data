# Reading the Compose Specification Structure and Top-Level Sections

## 1. What is the Compose Specification used for?

The **Compose Specification** is a specification that describes a **multi-service application** as a declarative model, typically written in a YAML file named `compose.yaml`. A common implementation is **Docker Compose V2**, invoked via the `docker compose` command, which reads this model and interacts with Docker Engine to create and manage containers, networks, volumes, and related resources.

In the **Compose YAML Structure** chapter of the **DEVOPS_DOCKER_COMPOSE** module, the goal of this lesson is to know how to **read a Compose file from the top level down to individual services**: distinguishing which keys define shared resources and which keys configure a container; from there, you can write stacks for development/integration testing, handle dependencies, environment variables, healthchecks, secrets, and persistent data.

The Compose Specification describes an **application model**, not a Dockerfile or Docker Engine itself. A Dockerfile primarily describes how to build an image; Compose describes the services that use those images and how they work together. A Compose project can use prebuilt images, images built from a Dockerfile, or a combination of both.

> In modern versions of Compose, the Compose Specification serves as the common baseline instead of having to choose between “Compose format v2 or v3”. The top-level `version` field is now obsolete and exists only for backwards compatibility; when using Docker Compose V2, omit this field.

## 2. Overall Skeleton of a `compose.yaml` File

Consider a minimal file:

```yaml
name: demo-stack

services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Set DB_PASSWORD}"

volumes: {}
networks: {}
```

Reading from left to right and top to bottom:

1. `name` specifies the **project name** (here `demo-stack`), which Compose uses to group and name resources.
2. `services` is a **mapping** containing the services. `web` and `db` are **service names** chosen by the author.
3. Keys such as `image`, `ports`, and `environment` **reside inside** each service, not as top-level keys.
4. `volumes` and `networks` at the root are where resources are defined **so they can be referenced by services**. In this example they are empty mappings and can be omitted.
5. The expression `${DB_PASSWORD:?Set DB_PASSWORD}` instructs Compose to resolve the value of `DB_PASSWORD` when reading the configuration and fail with an error if the variable is missing or empty. This example does not yet declare a persistent volume for the database; do not use it to store important data.

### Key Scope Diagram

```mermaid
flowchart TD
    Root["compose.yaml — document root"]
    Name["name — project name"]
    Services["services — map of services by name"]
    Networks["networks — defined networks"]
    Volumes["volumes — defined volumes"]
    Configs["configs — file-based configurations"]
    Secrets["secrets — file-based secret data"]
    Web["web: image, ports, networks, ..."]
    DB["db: image, environment, volumes, ..."]

    Root --> Name
    Root --> Services
    Root --> Networks
    Root --> Volumes
    Root --> Configs
    Root --> Secrets
    Services --> Web
    Services --> DB
```

**You cannot tell what a key means by its name alone.** For example, `volumes` appears at **two different levels**:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:                     # SERVICE LEVEL: requests mounting a volume
      - db_data:/var/lib/postgresql/data

volumes:                         # ROOT LEVEL: defines the volume resource
  db_data: {}
```

Similarly, `networks` at the root level defines networks; `networks` inside a service attaches the service to a network. `secrets` and `configs` also have two levels: defining them at the root and granting access to use them inside each service.

## 3. Top-Level Declarations in the Compose Specification

The most common keys at the **root**:

| Top-level key | Role | Typical values | Required in every stack? |
|---|---|---|---|
| `name` | Sets the Compose project name | String, e.g., `demo-stack` | No |
| `services` | Defines the application's services | Mapping `service_name: {...}` | Core for typical stacks |
| `networks` | Defines shared networks | Mapping network name → configuration | No; Compose creates a default network if needed |
| `volumes` | Defines named volumes | Mapping volume name → configuration | Only needed when referencing named volumes that require declaration |
| `configs` | Defines configuration data sources injected into containers | Mapping config name → `file`/`external`/... | No |
| `secrets` | Defines secret data sources injected into containers | Mapping secret name → `file`/`external`/... | No |
| `include` | Loads additional Compose models from other files (when supported by version) | List of paths or include configs | No |
| `x-*` | Extension keys for reusing metadata/configuration | `x-common`, `x-logging`, ... | No |

Newer specification versions and implementations may include additional extensions or top-level elements, such as `models` for AI model-related capabilities. For typical web/database applications, focus on the six main sections `name`, `services`, `networks`, `volumes`, `configs`, and `secrets`, and check your Compose version when using advanced keys.

A file may **omit** many sections from the table. Compose applies default behavior when appropriate; for instance, if two services have no explicit network declaration, Compose typically connects them to the **project's default network**.

### 3.1. `name` — Name of the Compose Project

```yaml
name: inventory-dev

services:
  api:
    image: nginx:alpine
```

A project is the grouping unit for containers, networks, and volumes. Compose typically labels resources and uses the project name to distinguish stacks. When `name` is not set, Docker Compose infers the project name from the directory/file context according to CLI precedence rules.

You can override the project name:

```bash
docker compose -p inventory-test up -d
```

Sources that can determine the project name, in Docker Compose's typical order of precedence: the `-p` option, the `COMPOSE_PROJECT_NAME` variable, the `name` field in the configuration file, and then defaults based on the project directory name. When merging multiple files, the last `name` field in the merged configuration may be the value used.

**Do not confuse project name with context name.** A context selects the target Docker Engine; the project name selects the resource group on that Engine. Two commands using the same project name but different Docker contexts can affect two stacks on two different hosts.

### 3.2. `services` — The Core of the Application

`services` is a **mapping**: keys are service names, and values are the container runtime configurations for those services.

```yaml
services:
  api:
    build:
      context: ./api
    image: demo-api:dev
    ports:
      - "8080:8000"
    environment:
      APP_ENV: development

  db:
    image: postgres:17-alpine
```

Here:

- `api` and `db` are service names; they are also names usable for DNS resolution between containers on the same Compose network.
- `build` specifies how to create the image from source/Dockerfile; `image` specifies the image name to run or the tag of the built image depending on the case.
- `ports`, `environment`, `volumes`, `depends_on`, `healthcheck`, and `networks` are **service-level configurations**.
- A service is a **logical definition**. By default, one container may be created for a service; some services can be scaled to multiple containers if the configuration permits.

Commands like `docker compose up` use the entire service definitions to create or update the stack. Keys under `services.api` only affect service `api`, unless Compose has a reference relationship to another service.

### 3.3. `networks` — Declaring Shared Internal Networks

```yaml
services:
  api:
    image: nginx:alpine
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

At the root, `frontend` and `backend` are **network definitions**. Inside `services.api.networks`, they are **network attachment references**. In the example, `api` sees both networks; `db` only sees `backend`. The `internal: true` attribute restricts external routing out of that network within the scope supported by the implementation, which is useful for isolating databases.

Without an explicit network declaration, Compose typically creates a default network. Services on the same default network can call each other via **service name** such as `db`, without needing to know how container IPs change.

You can reference a pre-created network:

```yaml
networks:
  shared:
    external: true
    name: team-shared-net
```

With `external: true`, Compose **does not create** the network; it must already exist on the target Docker Engine. If missing, deployment fails with an error.

### 3.4. `volumes` — Persistent Data Independent of Containers

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

`db_data` is a **named volume**. Compose instructs Docker Engine to create the volume when needed and mount it at PostgreSQL's data path. When the container is recreated, the volume can be mounted back so data continues to be used.

Distinguish three cases:

| Declaration in service | Meaning |
|---|---|
| `db_data:/var/lib/postgresql/data` | Named volume managed by Docker; `db_data` is declared at the root. |
| `./db:/var/lib/postgresql/data` | Bind mount from a host directory; paths and permissions depend on the Engine/runtime host. |
| `type: tmpfs` in long mount syntax | Temporary in-memory data; do not use for database data requiring persistence. |

If using an `external` named volume, Compose does not own creating or deleting that volume:

```yaml
volumes:
  shared-db:
    external: true
    name: existing-db-volume
```

The `docker compose down` command does not remove named volumes by default. `docker compose down -v` can remove named volumes **declared and managed** by the project along with anonymous volumes attached to containers, so exercise extreme caution if data is present. Volumes marked `external: true` are not removed by Compose's project management mechanism.

### 3.5. `configs` — Distributing Configuration as Files

Some applications require configuration files such as `nginx.conf` rather than just environment variables. `configs` lets you describe a configuration source at the root, then mount it into one or more services that declare permission to use it.

```yaml
services:
  web:
    image: nginx:alpine
    configs:
      - source: nginx_conf
        target: /etc/nginx/conf.d/default.conf

configs:
  nginx_conf:
    file: ./config/default.conf
```

Here:

- `configs.nginx_conf.file` points to the source file.
- `services.web.configs` specifies that service `web` receives that config.
- `target` specifies the path inside the container. When using Docker Compose with a local file source, the file is typically mounted via runtime mechanisms and has appropriate read-only characteristics.
- Merely defining a config at the root **does not automatically** inject it into every service.

`configs` is meant for ordinary configuration content. **Do not put passwords or secret keys into a config just because it is mounted as a file**; use the appropriate secret mechanism.

### 3.6. `secrets` — Providing Sensitive Data to Services

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

`secrets.db_password` at the root defines the **secret source**. `services.db.secrets` grants the secret to **service `db`**; secrets are typically exposed as `/run/secrets/db_password` in Linux containers. The PostgreSQL image supports the `POSTGRES_PASSWORD_FILE` variable to read the password from this file path.

Compared to environment variables, mounting secrets as files helps applications avoid storing sensitive values directly in container environment configuration. However, with local Docker Compose, `file: ./secrets/db_password.txt` still points to a **plaintext file on the source host**; Compose does not automatically encrypt it or turn that file into a dedicated secret manager. Do not commit this file to Git; restrict read permissions, and use a secret manager or suitable storage solution for production environments.

When an application does not support reading secrets from a file, you must design an appropriate way to load the secret; merely declaring `secrets` does not make the application automatically receive the password.

## 4. Reading a Complete Compose Example from Root to Each Service

The following example includes Nginx as a gateway, Adminer as a PostgreSQL administration UI, and PostgreSQL as the database. The goal is to clearly illustrate the **top-level sections** and how services reference resources. This stack is intended for **local development**.

### 4.1. Lab Directory Structure

```text
compose-spec-lab/
├── compose.yaml
├── config/
│   └── default.conf
└── secrets/
    └── db_password.txt    # Do not commit this file to Git
```

### 4.2. The `compose.yaml` File

```yaml
name: compose-spec-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    configs:
      - source: web_conf
        target: /etc/nginx/conf.d/default.conf
    networks:
      - frontend
    depends_on:
      - adminer

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  db_data: {}

configs:
  web_conf:
    file: ./config/default.conf

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

These are the six top-level sections **`name`, `services`, `networks`, `volumes`, `configs`, `secrets`** in a single file. Every short path and resource name at the service level must be read alongside its corresponding top-level section to understand its effect.

### 4.3. The `config/default.conf` File

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://adminer:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Nginx forwards requests to `adminer:8080` over the `frontend` network. The hostname `adminer` is resolved via the service name on the shared network between `web` and `adminer`.

### 4.4. The `secrets/db_password.txt` File

Create a file containing **a single line with a password used exclusively for this lab**, for example:

```text
change-this-local-only-password
```

Add this file to `.gitignore` if using Git; never put real passwords into documentation, logs, issues, or commits. For an already initialized database, changing the secret file and restarting the container **does not automatically change the password in the database**, because PostgreSQL initialization variables typically take effect only when the data directory is empty.

### 4.5. Reading Relationships Between Sections

| Component | Root definition | Service reference | Operational result |
|---|---|---|---|
| Public internal network `frontend` | `networks.frontend` | `web` and `adminer` | Gateway calls Adminer via service name. |
| Private network `backend` | `networks.backend.internal` | `adminer` and `db` | Database connects only to the backend network within the stack. |
| PostgreSQL data `db_data` | `volumes.db_data` | `services.db.volumes` | Database preserves data across container lifecycles. |
| Nginx configuration `web_conf` | `configs.web_conf.file` | `services.web.configs` | Nginx receives the config file at the `target` path. |
| Password `db_password` | `secrets.db_password.file` | `services.db.secrets` | PostgreSQL reads the secret from `/run/secrets/db_password`. |
| Startup flow | No `depends_on` section at root | `adminer.depends_on.db`, `web.depends_on` | Adminer waits for DB to be healthy before creation; Nginx is created after Adminer. |

In the example, `healthcheck` belongs to **service `db`**, not as a root-level key. `depends_on` is also a service-level configuration; the `service_healthy` condition only checks status at startup time and does not guarantee the database will remain available indefinitely. Real-world applications still need timeouts, retries, and disconnect handling.

Similarly, `ports: "127.0.0.1:8080:80"` belongs to `web` and publishes the port on the loopback interface of the **Docker Engine host**. With a remote Docker Engine, `localhost:8080` on the machine running the CLI may not reach a port published on the remote host.

### 4.6. Verifying and Running the Example

After creating all three files, navigate to the `compose-spec-lab` directory and run:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
```

`docker compose config --quiet` verifies that Compose can parse and normalize the configuration, catching many YAML/schema errors or missing source files before creating containers. It **does not guarantee** that the images will run or that the application works properly. `docker compose up -d` instructs Docker Engine to pull the images and create/start the stack.

Once the stack is ready, open `http://127.0.0.1:8080` on the local Engine host. Adminer displays the login interface; select PostgreSQL, server `db`, user `demo`, database `demo`, and the password from the lab secret file. The Nginx configuration file acts as the gateway to Adminer.

To inspect healthcheck status and logs:

```bash
docker compose ps
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker compose logs --tail=100 web
```

Stop the stack while keeping named volumes:

```bash
docker compose down
```

A standard `down` removes containers and networks created for the project while keeping named volumes intact. Only consider `docker compose down -v` when you genuinely want to **delete lab data**. This example does not cover production measures such as backups, TLS in front of the gateway, or access control for the Adminer UI.

## 5. YAML Reading Rules to Avoid Confusing Declaration Levels

YAML relies on **indentation** to represent parent–child relationships; Compose files do not use JSON-style opening and closing braces. Key rules to remember:

1. **Mappings** use `key: value` syntax. For example, `services:` contains keys `web:` and `db:`.
2. **Lists** use `-`. For example, `ports:` or `secrets:` inside a service are usually lists.
3. **Indent with spaces**, never tabs. Consistently use 2 spaces per level.
4. **Strings containing colons** such as `"8080:80"` should be quoted to avoid type misinterpretation and improve clarity.
5. **Key names and scopes depend on position**. `volumes` at root is a definition; `volumes` in a service is a list of mounts.
6. **Comments** start with `#`; comments explain intent but do not affect runtime behavior.
7. `{}` is a valid empty mapping, e.g., `frontend: {}`. Leaving `frontend:` with a null value also typically expresses default network configuration, but `{}` makes the intent to define an object clearer.

Example of **wrong placement**:

```yaml
services:
  web:
    image: nginx:alpine
  volumes:
    data: {}
```

Here `volumes` is placed **inside** `services`, so Compose interprets it as a service name (and that service configuration is invalid). Fix it to:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - data:/usr/share/nginx/html

volumes:
  data: {}
```

Another mistake is writing `environment` at the root expecting it to apply to all services. `environment` is a **service-level** configuration. If you need to reuse multiple fields, consider YAML anchors or `x-*` extensions and apply them to each service.

## 6. Extensions and File Organization Techniques

### 6.1. `x-*` Extension Fields and YAML Anchors

When multiple services share configuration, you can declare an `x-*` extension and reuse it:

```yaml
x-logging: &default-logging
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"

services:
  api:
    image: nginx:alpine
    logging: *default-logging

  worker:
    image: busybox:stable
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    logging: *default-logging
```

`x-logging` is an extension field allowed by Compose for organizing data. `&default-logging` creates a **YAML anchor**, and `*default-logging` reuses the value within the same document. Extension fields **do not automatically create** services or Engine resources.

YAML anchors help reduce repetition, but avoid letting multiple layers of references obscure a service's behavior. To inspect the final configuration, use `docker compose config`.

### 6.2. `include` and Multiple Compose Files

With Docker Compose versions supporting `include`, you can load additional models:

```yaml
include:
  - ./monitoring/compose.yaml

services:
  api:
    image: nginx:alpine
```

`include` is useful for organizing Compose models across different directories/files. If identically named declarations appear across included models, conflict handling differs from **merging** multiple files via `-f`; do not assume `include` overrides services.

Another common approach is using multiple files with the `-f` flag:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

This combines the configurations of two files according to Compose merge rules, commonly used to override or add values for development environments. **Lists and mappings have different merge rules**, so do not assume simply that “the later file replaces the entire earlier file”. Verify the result with `docker compose config`.

**Support scope:** Advanced features like `include` or certain newer Compose Specification fields depend on the implementation version; check `docker compose version` and `docker compose config --quiet` in your actual environment.

### 6.3. `profiles` Belongs to a Service, Not a Root Key

Some services only run when needed, such as diagnostic tools:

```yaml
services:
  api:
    image: nginx:alpine

  diagnostics:
    image: busybox:stable
    command: ["sh", "-c", "echo diagnostics; sleep 30"]
    profiles:
      - tools
```

When running `docker compose up -d`, the `diagnostics` service is not enabled under the default profile. When running:

```bash
docker compose --profile tools up -d
```

Compose additionally activates services belonging to the `tools` profile. `profiles` is placed **inside a service**; do not create a root `profiles:` section to list profile sets.

## 7. Distinguishing Fields Commonly Placed at the Wrong Level

| Need | Correct level | Example |
|---|---|---|
| Name the entire application | Root | `name: billing-dev` |
| Declare an image/API/DB | Under `services.<name>` | `services.api.image` |
| Publish ports | Inside service | `services.api.ports` |
| Pass environment variables to a container | Inside service | `services.api.environment`, `env_file` |
| Build an image from a Dockerfile | Inside service | `services.api.build.context` |
| Set a readiness check | Inside service | `services.db.healthcheck` |
| Wait for another service at startup | Inside service | `services.api.depends_on` |
| Attach a service to a network | Inside service | `services.api.networks` |
| Define a shared network | Root | `networks.backend` |
| Mount data into a container | Inside service | `services.db.volumes` |
| Define a named volume | Root | `volumes.db_data` |
| Allow a service to read a config | Inside service | `services.web.configs` |
| Define a config source | Root | `configs.web_conf` |
| Allow a service to read a secret | Inside service | `services.db.secrets` |
| Define a secret source | Root | `secrets.db_password` |
| Conditionally enable a service by profile | Inside service | `services.diagnostics.profiles` |
| Set deployment constraints if supported by runtime | Inside service | `services.api.deploy` |

Additional notes on environment configuration:

- **`environment`** provides environment variable values passed directly into the container.
- **`env_file`** inside a service is a list of files containing environment variables to pass into the container.
- **`.env`** next to the Compose project typically supplies values for **variable interpolation inside the Compose file**; it does not automatically inject all variables into every container.
- **`secrets`** supplies sensitive data via files to services that declare them, though it does not replace a production secrets management system.

When encountering `${VARIABLE}` or variants like `${VARIABLE:-default}` and `${VARIABLE:?message}`, understand that these represent **variable interpolation while Compose reads the configuration**, not shell commands running inside the container. Use `docker compose config` to see the resolved configuration; be cautious when sharing output since interpolation can expose sensitive configuration values.

## 8. Sequence for Reading and Inspecting an Unfamiliar `compose.yaml`

When taking over a repository containing Compose, you can proceed step by step:

1. **Identify the root and project name:** locate `name`; check if there are other config files, `-p`, or `COMPOSE_PROJECT_NAME`.
2. **Read `services`:** note names, `image`/`build`, `ports`, `environment`/`env_file`, `depends_on`, `healthcheck`, and `profiles`.
3. **Trace networks:** from `services.*.networks` to root-level `networks`. Determine which services can actually connect to the database/cache.
4. **Trace data:** from `services.*.volumes` to root-level `volumes`. Distinguish named volumes from bind mounts and identify data that could be lost during cleanup.
5. **Trace configs and secrets:** inspect `configs` and `secrets` at both levels, evaluating how source files are provided and each service's access permissions.
6. **Identify the target Engine:** check the Docker context and `docker info` if multiple hosts/daemons exist; the same `compose.yaml` can run against two different Engines.
7. **Validate syntax and merged config:** use `docker compose config --quiet`, `docker compose config --services`, and when needed `docker compose config`.
8. **Run and observe:** `docker compose up -d`, `docker compose ps`, `docker compose logs`; when troubleshooting, compare Compose info against the actual Engine state.

The inspection flow can be visualized as follows:

```mermaid
flowchart TD
    A["compose.yaml + supplementary files"]
    B["Validate YAML structure & interpolation<br/>docker compose config"]
    C["Verify target Engine/context"]
    D["Compose model: services and resources"]
    E["Docker Engine creates images/containers/networks/volumes"]
    F["Observe logs, health, connectivity, data"]
    A --> B --> C --> D --> E --> F
```

If `docker compose config` reports an error, first check **indentation levels, key names, mapping/list types, and variable interpolation**. If the configuration is valid yet `up` fails, move on to the image build/pull layer, Docker Engine, networks, mounts, or the application itself. Separating these two layers helps pinpoint the true root cause.

## 9. Self-Check Exercises

**Question 1.** In the snippet below, how do the two `volumes` keys differ?

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - app_data:/var/lib/postgresql/data

volumes:
  app_data: {}
```

**Question 2.** You have placed `secrets.api_token` at the root, but service `api` does not declare `secrets`. Can the `api` container automatically read `/run/secrets/api_token`?

**Question 3.** To allow only `api` and `db` to communicate with each other over a private internal network, where do you need to make changes?

**Question 4.** If you see `depends_on` and `healthcheck` at the root, can you conclude the file conforms to the Compose Specification? Which level do these keys belong to?

**Question 5.** A colleague wants to verify a Compose file before running it against a remote Docker Engine. Which commands should be checked, and why is running only `docker compose config --quiet` insufficient?

### Suggested Answers

1. `services.db.volumes` is a mount request; `volumes.app_data` is where the named volume is defined.
2. **No.** The root definition only declares the source; the service must reference `secrets: [api_token]` for Compose to grant the secret.
3. Declare `networks.backend` at the root, then add `backend` to `services.api.networks` and `services.db.networks`; consider `internal: true` and ensure the services do not share another network if isolation is required.
4. `depends_on` and `healthcheck` are **service-level** configurations, not root sections.
5. Use `docker compose config --quiet` to verify the Compose model, `docker context show/inspect` to check the endpoint, and `docker info` to verify the daemon actually responds. `config` does not launch containers and does not prove the target Docker Engine is the intended host.

---

**Key takeaway:** The Compose Specification organizes an application around `services`. Root-level sections such as `networks`, `volumes`, `configs`, and `secrets` **define resources**, while configuration inside each service **specifies how those resources are used**. Reading the right level, validating the model with `docker compose config`, and verifying the target Engine are three essential habits for building and operating multi-container stacks safely and reproducibly.
