# Modeling services, networks, volumes, configs, and secrets

An application running on Docker rarely consists of just one container. For instance, a web system may include a reverse proxy, an API, a background worker, a data storage area, and several configuration files. If managed with a series of `docker run` commands, the operator must remember every port, network, volume, environment variable, startup order, and credential path. When replacing containers or switching environments, these manual steps easily drift.

**Docker Compose** describes a multi-container application using a **declarative model** (typically in `compose.yaml`), allowing the Docker Compose CLI to create, connect, start, and update the application's objects. The five foundational components to understand are:

- **`services`**: defines container groups and how they run.
- **`networks`**: specifies which services share a network to communicate.
- **`volumes`**: defines data areas that persist independently of container lifecycles.
- **`configs`**: supplies **non-sensitive** configuration content to services as files.
- **`secrets`**: purposefully supplies confidential data to designated services.

This lesson belongs to the **Docker Compose** chapter in module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. The topic connects Docker Engine architecture, images, networks, volumes, Dockerfiles, BuildKit, supply-chain security, resource controls, and deployment troubleshooting.

The goal is to read a Compose file and answer: **which service runs what, where it can connect, which data is preserved, which config files are provided, which secrets it is allowed to read, and which resources are managed by Compose**.

## 1. Compose is an application model, not a long Dockerfile

A Dockerfile mainly describes **how to build a single image**. Docker Compose describes **how to assemble images/containers into a runnable application**, along with supporting resources.

Example model:

~~~mermaid
flowchart TD
    Client["Browser / client"] -->|"host 127.0.0.1:18087"| GW["Service gateway<br/>Nginx"]
    GW -->|"api:8000 on backend"| API["Service api<br/>Python HTTP"]
    WORK["Service worker<br/>Alpine"] -->|"reads file from volume"| V[("Volume app_data")]
    API -->|"writes file"| V
    CONF["Config nginx_route<br/>proxy config"] --> GW
    SECRET["Secret demo_token<br/>secret content"] --> WORK
    GW --- FRONT["Network frontend"]
    GW --- BACK["Network backend"]
    API --- BACK
    WORK --- BACK
~~~

These are **declarative relationships**, not all of the same connection type:

| Object | Compose construct | How does the service use it? | Purpose |
| --- | --- | --- | --- |
| Service | `services.gateway` | Compose creates containers from image/build | Runs application processes |
| Network | `networks.backend` | `services.api.networks: [backend]` | Connectivity and name resolution between services |
| Volume | `volumes.app_data` | Service mounts at `/data` | Data that must persist |
| Config | `configs.nginx_route` | Gateway mounts as Nginx config file | Change config without rebuilding image |
| Secret | `secrets.demo_token` | Worker receives `/run/secrets/demo_token` | Pass sensitive data to the right service |

Key point: **declaring a top-level network/volume/config/secret does not automatically grant it to every service**. Services must explicitly reference the corresponding resource, except for the `default` network which Compose applies automatically when no custom network config is provided.

### 1.1. Project is the organizational scope for resources

A **Compose project** groups related services and resources. The project name is usually inferred from the directory or specified explicitly with `-p`, the `COMPOSE_PROJECT_NAME` variable, or top-level `name:` according to Compose's precedence rules.

Example:

~~~bash
docker compose -p sample-lab config
docker compose -p sample-lab up -d
docker compose -p sample-lab ps
docker compose -p sample-lab down
~~~

Compose normally assigns project-scoped names and labels to containers, networks, and volumes managed by the project. Two directories with identical Compose files run under **two different project names** typically create two separate sets of resources.

**Do not conflate service name, project name, container name, and image name.** They serve different identification scopes.

### 1.2. What do Compose CLI and Docker Engine handle?

~~~text
compose.yaml + referenced files
          |
          v
docker compose config  →  validate / merged model
          |
          v
docker compose up      →  Docker Engine creates network/volume/container
          |
          v
runtime                →  processes, mounts, DNS, ports, actual health state
~~~

Compose does not turn a standalone Docker Engine into a multi-node orchestrator. When running `docker compose up` against a single Docker daemon, service containers are created within that daemon's capabilities; **top-level networks and volumes do not automatically provide cross-host networking and filesystems**.

## 2. Basic Compose file structure

Minimal template:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18087:80"

networks: {}
volumes: {}
configs: {}
secrets: {}
~~~

Focus on the structure:

- `services` holds service names as **keys** and each service's configuration as **values**.
- The other four sections describe resources that services can reference.
- Empty sections can be omitted if the application does not use them; all five sections are not required for a valid file.
- Modern files generally do not need a top-level `version:` property; the Compose Specification defines the supported model.
- An application can be split across multiple Compose files and merged with `-f`; inspect the result because merge rules are not plain text concatenation.

**Recommendation:** treat `docker compose config` as the verification step for the **resulting model after interpolation and merging**, not just a YAML indentation check.

## 3. Services: declarative unit for application processes

A service defines the image/build source, command, environment, networks, mounts, ports, restart policy, healthcheck, and relevant runtime attributes.

~~~yaml
services:
  api:
    image: python:3.13-alpine
    working_dir: /app
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:18087:8000"
~~~

In this example, `api` is the **service name** and `python:3.13-alpine` is the **image reference**. Compose creates a container using that image; `command` replaces the image's default `CMD`, and `working_dir` sets the process working directory.

### 3.1. `image` and `build` are not the same

Two types of image sources:

~~~yaml
services:
  from_registry:
    image: registry.example.com/team/api:1.0

  from_source:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: team/api:local
~~~

- `image:` selects an image reference from local store/registry per pull policy and current state.
- `build:` specifies how to build the image from a Dockerfile/context. It invokes the configured Docker build backend/BuildKit.
- If both `build` and `image` are used, build/pull precedence also depends on `pull_policy` and the Compose command. Never assume every `up` automatically rebuilds from source.
- `registry.example.com` is a placeholder; there is no live registry in this lesson.

To rebuild when source code changes:

~~~bash
docker compose build api
docker compose up -d api
~~~

These commands only apply when `api` has a `build:` section in a real project. If it only uses `image:`, `docker compose build` has no source code to build from.

### 3.2. One service can have multiple containers

A Compose service is a **workload group declaration**, not necessarily tied permanently to a single container. For scalable services:

~~~bash
docker compose up -d --scale worker=3
~~~

This command is only illustrative: the `worker` service must exist, be suitable for multi-instance execution, and lack constraints like a fixed `container_name` blocking scaling. Three replicas do not mean three Docker hosts; with local Compose, they typically share the same Docker Engine.

Replicas must tolerate replacement, data contention, and request routing by design. Scaling a queue-processing worker differs from scaling a database with a single data directory.

### 3.3. Command, environment, and env_file

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "info"
    env_file:
      - ./app.env
~~~

`environment` and `env_file` create **environment variables inside the container**, not a dedicated secret mechanism. Variables can show up in configuration and inspection tools such as `docker inspect`, logs, or process listings.

Meanwhile, `.env` is typically used to **interpolate values into the Compose model**. Do not equate `.env` with a service's `env_file`, and never put credentials into Git simply because Compose supports interpolation.

### 3.4. Ports, expose, and internal ports

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8000"

  gateway:
    image: example/gateway:1.0
    ports:
      - "127.0.0.1:18087:80"
~~~

`ports` publishes a container port to the Docker host. `expose` documents an internal port **without publishing to the host**. Containers on the same user-defined network can usually reach each other on the container port whenever the app is listening, even without declaring `expose`.

Do not treat `ports` or `expose` as commands that start a server: the process must bind an actual socket, usually `0.0.0.0` inside the container so peers can reach it via the container IP.

### 3.5. Healthcheck, depends_on, and restart

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/check-health"]
      interval: 10s
      timeout: 3s
      retries: 3

  gateway:
    image: example/gateway:1.0
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
~~~

This is a structural template; `example/api:1.0` and `/app/check-health` are placeholders. Long-form `depends_on.condition: service_healthy` asks Compose to wait until the dependency reaches `healthy` **during relevant startup**, if supported by the implementation.

However:

- `depends_on` does not turn dependencies into a continuously self-healing system.
- `restart: unless-stopped` reacts to container lifecycle events; it **does not automatically restart solely because health transitions to `unhealthy`** on standalone Docker Engine.
- The application still needs retry/reconnect logic if a dependency fails after startup.
- `depends_on.restart: true` is a different feature related to specific Compose operations explicitly updating/restarting dependencies; it is not continuous health monitoring.

## 4. Networks: connectivity and service visibility scope

Compose automatically creates a default network for a project if services do not specify custom networks. Service containers on the same user-defined network can generally resolve **service names via Docker DNS**.

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    networks:
      - public
      - private

  api:
    image: example/api:1.0
    networks:
      - private

networks:
  public: {}
  private: {}
~~~

In this model, `frontend` can connect to `api` over `private`; `api` is not automatically attached to `public`.

~~~mermaid
flowchart LR
    C["External client on host"] --> FE["Service frontend"]
    FE --- PUB["Network public"]
    FE --- PRI["Network private"]
    API["Service api"] --- PRI
    API -.->|"Not auto-attached to public"| PUB
~~~

### 4.1. Calling by service DNS instead of container IP

On the same network, clients call:

~~~text
http://api:8000/
~~~

rather than hardcoding a container IP like `172.18.x.x`. IPs can change when a service is recreated; the service name continues to be provided by Docker/Compose to containers on the same network per supported mechanisms.

`localhost` inside `frontend` **points to `frontend` itself**, not `api`. Service names only resolve when an appropriate shared network exists; being in the same project yet separated into distinct networks can cause connections to fail.

### 4.2. Internal network and dual-homed gateway

~~~yaml
networks:
  frontend: {}
  backend:
    internal: true
~~~

`internal: true` creates the network as an internal network, restricting outbound connectivity through that network per Docker networking. It **is not fine-grained per-API authorization**, and a service also attached to a non-internal network still has outbound connectivity through that other network.

Actual isolation scope also depends on network driver, host firewall, namespaces, and Docker daemon policies. For sensitive resources, add authentication, TLS, network policies, and access controls.

### 4.3. Network key vs actual name

The `backend` key in Compose is typically mapped to a project-prefixed network name such as `sample-lab_backend`. If you want to attach to an independently managed network:

~~~yaml
networks:
  backend:
    external: true
    name: organization-backend
~~~

An external network must already exist on the chosen backend; Compose does not create or manage it like a regular project network. Do not use external networks to bypass trust boundaries across applications.

### 4.4. Do not confuse networks with published ports

| Question | Mechanism |
| --- | --- |
| Service A calls service B by name inside Docker | Shared network + service DNS |
| Laptop calls API through host | `ports:` or appropriate ingress mechanism |
| Block another container on the same network from calling API | Network partitioning, auth/policy, appropriate firewall |
| API only binds container loopback | Fix app bind address or design shared namespace |
| Two services share files | Volume/storage backend, not network |
| Two Docker hosts have the same network name | Does not form a distributed network with local Compose bridge alone |

## 5. Volumes: data regions outliving container lifecycles

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - app_data:/data

  worker:
    image: example/worker:1.0
    volumes:
      - type: volume
        source: app_data
        target: /shared
        read_only: true

volumes:
  app_data: {}
~~~

Both services mount the **same named volume**, even though one uses `/data` and the other uses `/shared`. `worker` only has a read-only mount, while `api` can write if filesystem permissions allow.

### 5.1. Logical key vs actual named volume

When the project is named `sample-lab`, the `app_data` key is typically created as a named volume like:

~~~text
sample-lab_app_data
~~~

However, the physical name must be verified via `docker volume ls` or `docker inspect`, especially if Compose declares `name:` or uses an external resource.

### 5.2. Removing containers differs from deleting data

| Action | Typical impact on named volumes |
| --- | --- |
| `docker compose stop` | Stops service containers, preserves volumes |
| `docker compose down` | Removes default containers/networks, **preserves named volumes** |
| `docker compose down --volumes` | Requests deletion of Compose-managed named volumes; risk of data loss |
| `docker compose up` after `down` | Can reattach the old named volume |
| `docker volume rm NAME` | Deletes named volume when unused, removing data per backend |
| `docker compose build` | Builds image, not a volume backup operation |

**Never run `down -v` on a production project for a "clean restart"** if volumes contain DB data, uploads, queues, or business state.

### 5.3. External volumes across multiple Compose projects

~~~yaml
volumes:
  app_data:
    external: true
    name: shared-app-data
~~~

This requests using an existing volume whose lifecycle is managed by an administrator or another system. Two Compose projects can share it when genuinely targeting the **same Docker daemon/backend** with proper permissions.

Sharing a volume across multiple containers **does not automatically guarantee safe concurrent writes**. Two database servers must never open the same data directory simply because a volume allows read-write mounts. Use replication/locking/transactions as designed by the application and storage backend.

### 5.4. Volumes vs bind mounts vs tmpfs

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./local-config
        target: /app/config
        read_only: true
      - type: volume
        source: persistent_data
        target: /app/data
      - type: tmpfs
        target: /run/work

volumes:
  persistent_data: {}
~~~

- Bind mounts pull files/directories from the **Docker daemon's host**.
- Named volumes are managed by Docker and have an independent lifecycle.
- Tmpfs is an ephemeral filesystem area (Linux) lost when the container stops.
- Choose a mechanism based on persistence, sharing scope, permissions, and data exposure risk.

## 6. Configs: supplying non-sensitive configuration files

Compose `configs` are well-suited for configuration data read by the application **as a file**, such as reverse proxy rules, non-sensitive feature flags, or internal endpoint lists.

~~~yaml
services:
  gateway:
    image: nginx:stable-alpine
    configs:
      - source: nginx_route
        target: /etc/nginx/conf.d/default.conf

configs:
  nginx_route:
    file: ./nginx.conf
~~~

Explanation:

- Top-level `configs.nginx_route` **defines the configuration source**.
- `services.gateway.configs` **grants permission to use the config** to the `gateway` service.
- `target` is the file path Nginx reads inside the container.
- If another service does not declare `nginx_route`, Compose does not automatically mount that config into it.
- Configuration can be updated without necessarily rebuilding the Docker image, though the app/container may need a **reload or recreate** to pick up changes.

### 6.1. Config source and config target

| Attribute | Meaning |
| --- | --- |
| `configs.nginx_route.file` | File in the environment running Compose used as the source |
| `services.gateway.configs[].source` | Name of the top-level config granted to the service |
| `services.gateway.configs[].target` | Config file path **inside the container** |
| `external: true` | References an existing config on a supported backend rather than creating from a local file |
| `uid`, `gid`, `mode` in long syntax | Intended owner/mode, though implementation limitations apply |

**Compatibility warning:** with local Docker Compose using file-backed configs via bind mounts, certain attributes like `uid`, `gid`, and `mode` in long syntax **may not be applied as users expect**. Verify actual permissions and mounts on the container/host in use. Do not assume a config file turns into an independent encrypted object merely by being declared at top level.

### 6.2. Configs vs environment variables

Both patterns can influence configuration but differ in delivery:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: info
    configs:
      - source: app_settings
        target: /etc/app/settings.yaml

configs:
  app_settings:
    file: ./settings.yaml
~~~

- `LOG_LEVEL` is passed as an environment variable.
- `settings.yaml` is mounted as a file.
- The application must be configured to **read that exact file**. Having a config inside the container does not mean the application automatically uses it.
- If the source config file changes, verify how Compose/backend updates the mount and whether the app reloads or requires a restart.

### 6.3. Do not use configs in place of secrets

Configs are primarily for **non-secret data**. A file containing a private key, password, API token, or private certificate does not become secure simply by placing it under `configs`; read permissions and the config storage mechanism must be evaluated.

A simple rule of thumb: **configuration files safe to expose to services that need them → configs; credentials granted only to specific services with secure lifecycle/authorization → secrets or an appropriate secret manager**.

## 7. Secrets: purposefully granting secrets to the right services

A service may need passwords, tokens, or private keys. Putting secrets directly into Dockerfile `ENV`, `ARG`, `COPY`, or `environment` risks leaking them via image metadata, history, inspect, logs, or source control.

Compose lets you declare a secret and **grant it only to authorized services**.

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "test -s /run/secrets/api_token && echo ready; sleep 3600"]
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

The source file `./secrets/api_token.txt` must exist and be managed securely per the environment. Inside a Linux container receiving the secret, its typical path is:

~~~text
/run/secrets/api_token
~~~

### 7.1. Top-level declaration vs service-level grant

| Component | Question |
| --- | --- |
| `secrets.api_token.file` | Where is the secret sourced from? |
| `services.worker.secrets` | Is `worker` allowed to receive this secret? |
| `/run/secrets/api_token` | Which file must the app open to read the secret? |
| Secret file permissions | Which UID/GID can actually read it? |
| Backend/implementation | How is the secret stored/delivered? |
| Rotation/reload | When the secret changes, how does the app get the new value? |

**Declaring a top-level secret alone does not grant it to all services.** However, this is not an absolute security boundary against users with high privileges on the Docker daemon or host; you must protect the Docker socket, project source, and secret management system.

### 7.2. Local Docker Compose secrets are not Swarm secrets

Important security points:

- Local Docker Compose on Linux typically provides **file-backed secrets via a file bind mount** into the container.
- The source file on the host **still exists however the operator stored it**; if stored unencrypted on the host disk, Compose does not replace it with a secure source secret manager.
- Docker Swarm secrets have their own management, distribution, and storage mechanisms; do not extrapolate them to standalone Compose.
- The `/run/secrets/...` path does not prove the source secret never touched disk, logs, CI artifacts, or shell history.
- File-backed secrets in local Compose have `uid`/`gid`/`mode` attribute limitations due to bind mount behavior; test permissions directly in your runtime.

The hands-on lab will use a **dummy string, not real credentials**. In production, provision secrets from a vault/secret manager or approved delivery channel with least-privilege read access, rotation, auditing, and storage policies.

### 7.3. Secrets vs environment variables

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      MODE: production
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Here Compose **does not automatically create** a `DB_PASSWORD` environment variable from the secret. The application must read `/run/secrets/db_password` or use file-reading support if the image provides it, commonly following the `*_FILE` convention used by several official images.

If an application only supports passwords via environment variables, weigh the risks and integration alternatives; never assume Docker automatically converts secret files into environment variables.

### 7.4. Runtime secrets vs BuildKit build secrets

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
~~~

This block belongs to **Dockerfile/BuildKit build time**, not Compose service runtime secrets. With Compose, you can pass build secrets to the build process per the Compose Build Specification, but their source and scope must be declared properly.

**Do not bake runtime secrets into images during build.** BuildKit secret mounts help avoid embedding credentials into build layers; Compose service secrets serve containers after creation. Both phases require separate management and verification.

## 8. Hands-on lab integrating all five components

This self-contained exercise uses **public images** and does not require building a new Dockerfile:

- `gateway`: Nginx acting as a reverse proxy, reading a **config** from a file.
- `api`: Python HTTP server writing `index.html` into a **named volume** and accepting requests on the internal network.
- `worker`: Alpine mounting the **same volume read-only** and receiving a **dummy secret**.
- Two networks: `frontend` for `gateway`, and `backend` connecting `gateway`/`api`/`worker` with `internal: true`.
- Only `gateway` publishes host port `127.0.0.1:18087`.

Requirements: Docker Engine running Linux containers, working Docker Compose plugin, ability to pull images; host TCP port 18087 available. Example commands use Bash/Linux/macOS/WSL. **Never use production data, credentials, or repositories for the lab.**

### 8.1. Create file structure

~~~text
compose-model-lab/
├── compose.yaml
├── nginx.conf
└── secrets/
    └── demo_token.txt
~~~

From a terminal in the learning environment:

~~~bash
mkdir -p compose-model-lab/secrets
cd compose-model-lab

# Dummy string ONLY, not a real secret
printf '%s\n' 'demo-value-not-a-real-secret' > secrets/demo_token.txt

# Restrict file permissions on POSIX environments where appropriate
chmod 600 secrets/demo_token.txt
~~~

**Never put real secret files into Git, images, or logs.** In real projects, exclude sensitive secret directories from version control and supply credentials from authorized sources; this example uses a dummy string to avoid leaking secrets.

### 8.2. Create nginx.conf

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
    }
}
~~~

The Nginx configuration uses **`api` as the service DNS name**. Nginx must share a network with `api`; do not use `localhost:8000` because `localhost` inside `gateway` is `gateway`, not `api`.

This file will be provided to Nginx via `configs.nginx_route` and mounted at `/etc/nginx/conf.d/default.conf`.

### 8.3. Create complete compose.yaml

~~~yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - >
        test -f /data/index.html ||
        echo hello-from-compose-api > /data/index.html;
        exec python -m http.server 8000
        --bind 0.0.0.0 --directory /data
    networks:
      - backend
    volumes:
      - type: volume
        source: app_data
        target: /data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  gateway:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend
      - backend
    ports:
      - "127.0.0.1:18087:80"
    configs:
      - source: nginx_route
        target: /etc/nginx/conf.d/default.conf

  worker:
    image: alpine:3.21
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -c
      - >
        test -s /run/secrets/demo_token &&
        test -s /shared/index.html &&
        echo 'secret and data mounted correctly' &&
        exec sleep 3600
    networks:
      - backend
    volumes:
      - type: volume
        source: app_data
        target: /shared
        read_only: true
    secrets:
      - demo_token

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  app_data: {}

configs:
  nginx_route:
    file: ./nginx.conf

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
~~~

**This is a lab application, not a fully hardened production architecture**: Nginx HTTP has no TLS, image tags are not digest-pinned, processes may run with default image privileges, and the secret file sits on the host. The goal is understanding Compose structure.

### 8.4. Reading the model from the configuration above

| Component | Definition section | Where referenced | Actual data/traffic |
| --- | --- | --- | --- |
| `api` | `services.api` | `volumes: app_data`, `networks: backend` | Writes `/data/index.html`, listens on TCP 8000 |
| `gateway` | `services.gateway` | Both networks, config `nginx_route` | Proxies `api:8000` to host `loopback:18087` |
| `worker` | `services.worker` | Backend, RO volume, secret | Reads `/shared/index.html`, checks secret file |
| `frontend` | `networks.frontend` | Gateway | Network scope for gateway |
| `backend` | `networks.backend` | All three services | DNS `api`, API traffic; internal network |
| `app_data` | `volumes.app_data` | API RW, worker RO | File persists beyond container lifecycles |
| `nginx_route` | `configs.nginx_route` | Gateway | Nginx conf file mounted at target |
| `demo_token` | `secrets.demo_token` | Worker | Runtime file at `/run/secrets/demo_token` |

`worker` **does not have the Nginx config**, and `gateway` **is not granted the secret** by the Compose model, because they do not reference those resources. This is a service-level allocation boundary, not a substitute for Docker host access control.

### 8.5. Validate syntax and model before running

~~~bash
docker compose version

docker compose -p compose-model-lab config --quiet
docker compose -p compose-model-lab config
docker compose -p compose-model-lab config --services
~~~

`config --quiet` checks the config per Compose CLI support, `config` displays the model with resolved sources/paths/interpolations, and `--services` lists service names. It catches missing `nginx.conf`, missing secret files, YAML errors, or references to nonexistent resources.

**Warning:** in real projects, `docker compose config` can display environment values and sensitive paths, so avoid dumping the full output to public CI logs. Use dummy strings and control console access.

### 8.6. Start and verify services

~~~bash
docker compose -p compose-model-lab up -d

docker compose -p compose-model-lab ps
docker compose -p compose-model-lab logs --tail 30 api
docker compose -p compose-model-lab logs --tail 30 gateway
docker compose -p compose-model-lab logs --tail 30 worker
~~~

Because `gateway`/`worker` use `depends_on.condition: service_healthy`, Compose waits for `api` to become healthy during initialization before proceeding with dependents as supported by the implementation.

If `api` fails to become healthy, inspect API logs and healthcheck output; do not assume `depends_on` fixes networking or application bugs.

From the host running Docker Engine (or where Docker Desktop forwards host ports appropriately):

~~~bash
curl -fsS http://127.0.0.1:18087/
~~~

Expected output:

~~~text
hello-from-compose-api
~~~

Traffic path: host port 18087 → gateway:80 → Nginx config → `api:8000` on `backend` → file on `app_data`.

### 8.7. Verify volume data

~~~bash
docker compose -p compose-model-lab exec api \
  cat /data/index.html

docker compose -p compose-model-lab exec worker \
  cat /shared/index.html
~~~

Both read `hello-from-compose-api`. However, `worker` mounts with `read_only: true`, so attempting to write to `/shared` from `worker` will be blocked at the mount level, in addition to other file permission restrictions.

Inspect actual mount metadata:

~~~bash
docker compose -p compose-model-lab ps -q api
docker compose -p compose-model-lab ps -q worker

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'
~~~

Verify `Type=volume`, `Destination=/shared`, `RW=false` on `worker`'s mount. `$(...)` syntax is for Bash; PowerShell can store the ID in a variable first.

### 8.8. Verify config and secret without exposing secret contents

~~~bash
# Nginx validates mounted config; do not print secrets
docker compose -p compose-model-lab exec gateway \
  nginx -t

# Worker checks secret file exists without printing its value
docker compose -p compose-model-lab exec worker \
  sh -c 'test -s /run/secrets/demo_token && echo "secret file available"'
~~~

You can use:

~~~bash
docker inspect "$(docker compose -p compose-model-lab ps -q gateway)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'
~~~

Both commands show mount type, source/destination, and RO/RW status. You do not need to `cat` the secret or print it to `docker logs` to prove it was provisioned; checking **permissions and file existence** suffices for the lab.

### 8.9. Verify DNS/networking

From `gateway`, test requesting `api` by service name:

~~~bash
docker compose -p compose-model-lab exec gateway \
  wget -qO- http://api:8000/
~~~

Nginx Alpine usually includes BusyBox `wget`; if the image changes and lacks that command, use another tool confirmed to exist rather than assuming every production image has a shell.

With `gateway` on both networks and `api` only on `backend`, DNS `api` resolves on the shared network. `worker` is also on `backend`; that does not mean everything is reachable from the Internet, since only `gateway` has host `ports:`.

### 8.10. Stop and restart to observe volume lifecycle

~~~bash
docker compose -p compose-model-lab down

# Named volume still exists after normal down
docker volume ls

docker compose -p compose-model-lab up -d
curl -fsS http://127.0.0.1:18087/
~~~

When `api` is recreated, `test -f /data/index.html` finds the existing file on the named volume and does not overwrite it. This tests data persistence **across container lifecycles**.

To finish the lab, stop the project:

~~~bash
docker compose -p compose-model-lab down
~~~

If you later want to remove **this exact dummy lab volume**, verify the exact name/owner and consider `down --volumes`. **Never run `down --volumes` on a production project or a project containing data to keep**; Compose-managed volumes may be deleted.

`compose.yaml`, `nginx.conf`, and `secrets/demo_token.txt` created on the host remain after `docker compose down`; Compose does not delete project source files.

## 9. Reference flow: top-level resources are not granted to every service automatically

An easy-to-verify way to read a Compose file is starting from **services**, rather than from top-level resource lists.

~~~mermaid
flowchart LR
    S["services.worker"] --> N["networks: backend"]
    S --> V["volumes: app_data"]
    S --> SE["secrets: demo_token"]
    R["Top-level resources"] --> ND["networks.backend"]
    R --> VD["volumes.app_data"]
    R --> SD["secrets.demo_token"]
    N --> ND
    V --> VD
    SE --> SD
    R --> CF["configs.nginx_route"]
    G["services.gateway"] --> CF
~~~

### 9.1. Misreading vs reading correctly

| Misreading | Correct understanding |
| --- | --- |
| Having `secrets:` at the bottom means all services get the secret | Each service must declare the `secrets` it needs |
| Having top-level `volumes:` means all containers persist data | Services must mount the volume at the path the app writes to |
| Having `configs:` means the app automatically reads config contents | The file must be granted and the app must read/reload the target path |
| Having `networks.backend` means all services share that network | Services must attach to `backend`, except for the implicit `default` network |
| Having `ports:` means the app bound the right IP/port | Port publishing does not alter the server socket |
| Having `depends_on` means the DB never fails after startup | Dependency ordering does not replace retries or continuous readiness |
| Having `restart:` means unhealthy services auto-restart | Standalone restart policies react to PID 1 lifecycle |

### 9.2. Different scopes and access rights

Networks govern **connectivity paths**, volumes govern **file data areas**, configs govern **delivered configuration data**, secrets govern **delivered sensitive data**, and applications still enforce **authentication, authorization, and runtime behavior**.

No single component replaces all the others.

## 10. Differences among configs, secrets, volumes, and environment

| Aspect | Configs | Secrets | Volumes | Environment |
| --- | --- | --- | --- | --- |
| Goal | Non-sensitive config files | Sensitive data files granted to services | Application data storage | Process configuration values |
| Common source | File/content/env/external per support | File/env/external per support | Driver or storage backend | Literal, interpolation, env file |
| Service reference | `configs:` | `secrets:` | `volumes:` | `environment:`/`env_file:` |
| Default path | May be `/CONFIG_NAME` on Linux; specify `target` | Typically `/run/secrets/SECRET_NAME` on Linux | Service chooses `target` | Not a file by default |
| Read-only | Delivered as config file; implementation depends on backend | Delivered as file with restricted permissions per backend | RO or RW depending on mount | Readable/modifiable by process per OS |
| Survives recreate | Per config/external source | Per secret source/lifecycle | Named volumes usually persist | Per config/deploy, not a data store |
| Secret security | Should not be used | Intended for delivering secrets, though backend must be assessed | Not a secret manager on its own | Unsuitable for many secret types |
| Sharing scope | Granted services | Granted services | Services mounting the same source | Process inside container |

**Do not infer absolute security properties from a key name**: local Compose configs/secrets may rely on bind mounts to host files, whereas Swarm/other backends have distinct resource management. Always verify the implementation, data source, ACLs/permissions, and how the application consumes them.

## 11. Project scope and external resources

Top-level resources are usually created by Compose under **project scope**, but you can request using externally managed resources with `external: true`.

~~~yaml
networks:
  shared_net:
    external: true
    name: organization-shared-network

volumes:
  shared_data:
    external: true
    name: organization-shared-data
~~~

Services must reference the resource to use it:

~~~yaml
services:
  app:
    image: example/app:1.0
    networks:
      - shared_net
    volumes:
      - shared_data:/data
~~~

These examples **cannot run standalone** if the external resources do not exist. External networks/volumes must be governed by the resource owner's policies, with clear backup, access, and retention requirements.

### 11.1. `name` vs `external`

~~~yaml
volumes:
  shared_data:
    name: organization-shared-data
~~~

`name` selects the underlying resource name without adding a project prefix. However, without `external: true`, the resource lifecycle may still belong to the Compose project. When sharing data across projects, explicitly using `external` helps prevent accidental deletion via `down -v`.

### 11.2. Caution when running multiple projects from the same source

If two projects share:

- **External network**: containers across projects may share a connectivity zone, requiring authentication and access restrictions.
- **External volume**: applications may share the same filesystem, requiring clear concurrent-write and ownership rules.
- **External config/secret**: depends on backend support for external resources and policies; local Compose does not provide a secure distributed secret store.
- **Host ports**: each project must avoid host IP/port collisions.
- **Project name**: must remain stable so `up/down` target the intended resources.

## 12. Compose operations and their effects on the five components

| Command | Primary effect | Important notes |
| --- | --- | --- |
| `docker compose config` | Merges, interpolates, displays model | May expose sensitive env/paths in output |
| `docker compose up -d` | Creates/starts services and needed resources | May pull/recreate, depends on actual runtime |
| `docker compose build` | Builds images for services with `build:` | Does not update already-running containers |
| `docker compose pull` | Pulls image references | Does not automatically change running containers |
| `docker compose ps` | Inspects project containers | Health/port info is status only, does not guarantee app correctness |
| `docker compose logs` | Reads service stdout/stderr | May contain sensitive data printed by the app |
| `docker compose exec SERVICE` | Runs command in existing service container | Minimal images may lack shell/tools |
| `docker compose run --rm SERVICE` | Creates one-off container with service config | Port publishing/entrypoint differ depending on options |
| `docker compose stop` | Stops containers | Does not delete named volumes |
| `docker compose start` | Starts existing containers | Does not automatically apply all Compose file changes |
| `docker compose down` | Removes project containers/networks | Usually preserves named volumes |
| `docker compose down -v` | Also removes Compose-managed volumes | **Risk of data loss** |
| `docker compose up --force-recreate` | Recreates containers per model | Causes downtime; does not automatically validate new secrets |

### 12.1. Editing the Compose file and updating runtime

For example, changing `gateway.configs`, `ports`, or `networks` in the file does not immediately mutate running containers. Compose must re-apply the model via an appropriate command, typically `docker compose up -d`; depending on the change, Compose may recreate containers.

`docker compose restart` usually just **restarts existing containers**, not applying every configuration change declared after creation. Always verify new/running containers with `docker inspect`, not just `docker compose config`.

### 12.2. Five layers of verification

1. **Model:** are `docker compose config` and service/resource references valid?
2. **Objects:** did Docker Engine create the expected networks/volumes/containers?
3. **Mounts:** does `.Mounts` show the required sources, targets, and modes?
4. **Connectivity:** do service DNS, networks, and host ports work from a real client?
5. **Application:** did the app load configs, read secrets from the right file, persist data, and pass health checks?

A valid YAML file **does not guarantee** all five layers work.

## 13. Security: necessary boundaries when using Compose

Compose is convenient, not an all-encompassing sandbox against every risk.

### 13.1. Secrets and logs

- Do not put tokens/passwords in `image:`, Dockerfile `ENV`/`ARG`, source code, or command-line arguments.
- Do not assume `.env` is a secret store. It is usually a config interpolation source that easily leaks into logs/inspect.
- For host-side secret files, control read permissions, encryption at rest, and source file lifecycle.
- Do not `cat` secrets into logs or healthcheck outputs.
- Secret rotation requires checking when the application reloads the file and how Compose/backend refreshes mounts; do not assume editing a file makes every process immediately use the new value.
- Do not grant the same secret to services that do not need it.

### 13.2. Docker daemon and mounts

- Users with rootful Docker daemon access typically wield broad host power, including creating containers that mount host volumes/files.
- Avoid mounting `/var/run/docker.sock` into untrusted applications just to "control Compose from inside."
- Choose non-root users where appropriate, restrict Linux capabilities, use `read_only` root filesystems, and eliminate unnecessary RW mounts.
- Named volumes require backups, quotas/monitoring, and restore plans; Compose does not create backups automatically.
- Consider the risk of a shared volume being altered by another service in the project.

### 13.3. Networks and ports

- Publish only ports required from the host; container-to-container traffic uses service DNS on shared networks.
- In the lab, `127.0.0.1:18087:80` restricts the host-side port while Nginx still binds `0.0.0.0:80` inside the container per config.
- `internal: true` partitions networks but does not replace authentication, TLS, firewalls, or host policies.
- A service attached to two networks can still have outbound access via the non-internal network.
- Never expose development servers/debug endpoints publicly just to work around connectivity errors.

### 13.4. Images and supply chain

- In production, use images from trusted registries, scan dependencies, verify SBOM/provenance, and pin artifacts by digest when reproducibility is required.
- Tags such as `:stable` can change; running `docker compose pull` does not automatically update existing containers' images.
- When using `build:`, separate BuildKit secrets from runtime secrets and avoid baking credentials into Docker image layers.
- Limit CPU/memory resources to reduce blast radius when a container fails or is overloaded; resource limits do not replace access controls.

## 14. Component-by-component troubleshooting

| Symptom | Component possibly misconfigured | How to verify |
| --- | --- | --- |
| `docker compose config` reports service referencing unknown network | `networks` | Check top-level keys and `services.*.networks` |
| Container cannot reach `api:8000` | `networks`, server bind, DNS | Check shared network, app binding `0.0.0.0`, logs |
| Host cannot reach gateway | `ports`, app listener, host firewall | `docker compose ps`, `docker port`, curl on right host/context |
| App has file yet worker does not see it | `volumes` | Inspect `.Mounts[].Name`/`Destination`, source volume |
| File vanishes after container recreate | Writing outside volume or using tmpfs | Check app write path, runtime mounts |
| `down -v` deleted data | Named volume lifecycle | Restore backup; avoid `-v` on real data |
| Service cannot read config | `configs` | Check source file, `target`, permissions, app reload |
| Config changed yet Nginx uses old config | Mount/recreate/reload | `nginx -t`, logs, Compose update operation |
| Worker cannot find `/run/secrets/demo_token` | `secrets` | Service-level grant, source file, `.Mounts` |
| Secret path exists yet app reports permission denied | Secret file/UID/GID | Source/target permissions, runtime user, backend limits |
| `depends_on` fails to keep app connected to DB after startup | `services`/readiness | `service_healthy`, app retry/reconnect |
| `restart: always` yet unhealthy container does not restart | Restart policy semantics | Check PID 1, `Health`, `RestartCount` |
| `docker compose up` reports name already in use | Project/container_name | Check project name and container-name collisions |
| Running 2 projects yet one misses other's volume/network | Project scoping | Intentionally use external resources, compare actual names |
| Local secrets leave file on host disk | Local Compose delivery | File-backed bind mechanism; evaluate source security, secret manager |
| Build succeeds yet container runs old image | Image vs service lifecycle | `docker compose up` recreate/pull policy, image digest |
| Config/secrets supplied yet have no effect | App does not read file or didn't reload | Check command/entrypoint, path, app logs |
| Internal network still has egress through gateway | Service has an extra external network | Inspect all service networks, routes/policy |
| Different port when switching project or context | Host binding/context | Check Docker context, effective Compose model, port ownership |

### 14.1. Minimal verification command suite

~~~bash
# 1. Correct project and Docker daemon?
docker context show
docker compose -p compose-model-lab config
docker compose -p compose-model-lab ps

# 2. Which networks/volumes were created?
docker network ls
docker volume ls

# 3. What resources is each service mounting?
docker inspect "$(docker compose -p compose-model-lab ps -q api)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q gateway)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'

# 4. Inspect startup and health logs
docker compose -p compose-model-lab logs --tail 50

# 5. Test from a real client
curl -v http://127.0.0.1:18087/
~~~

These commands only work after creating the lab project; for another project, substitute project name, services, and ports. When an application uses a minimal image without a shell, `docker compose exec ... sh` may fail; do not swap the production image or grant extra privileges just to investigate.

### 14.2. Root-cause determination workflow

~~~mermaid
flowchart TD
    START["Compose stack not working"] --> MODEL{"Is docker compose config valid?"}
    MODEL -->|No| FIX1["Fix YAML, refs, paths, interpolation"]
    MODEL -->|Yes| OBJECT{"Containers, networks, volumes created?"}
    OBJECT -->|No| FIX2["Check pull/build, Docker daemon, permissions"]
    OBJECT -->|Yes| MOUNT{"Config/secret/volume mounted properly?"}
    MOUNT -->|No| FIX3["Check source, target, RO/RW, UID/GID"]
    MOUNT -->|Yes| NET{"Service DNS + port reachable?"}
    NET -->|No| FIX4["Check shared network, bind, ports, firewall"]
    NET -->|Yes| APP{"App read config,<br/>ready, and serving correctly?"}
    APP -->|No| FIX5["Inspect health, logs, dependencies, resources"]
    APP -->|Yes| DONE["Record configuration + regression test"]
~~~

This sequence prevents "changing everything at once." An error like `Connection refused` usually points to **bind/port/network**, whereas `Permission denied` on configs/secrets/volumes usually relates to **mounts and UID/GID**. Neither is fixed by changing the restart policy.

## 15. Design considerations for common scenarios

### 15.1. Small microservices

A Compose project with gateway, API, worker, and database can use two networks: ingress for the gateway and backend for API/DB. The database should only join `backend` and generally need not publish host ports. The API uses DNS `db:5432` instead of `localhost:5432`.

If API and worker share a volume, clarify who may write and whether locking is required. If they only exchange tasks, a message queue or database is usually better than reading/writing the same files.

### 15.2. Development environments

Compose makes it easy for developers to boot multiple dependencies and bind-mount source code. However, host `./src` files can shadow code `COPY`-ed into the image; file permissions and hot reload differ across Linux, Docker Desktop, and rootless daemons.

Use Compose profiles or development override files, and avoid carrying debuggers, test credentials, or wide-open host ports into production.

### 15.3. CI and integration testing

A pipeline can:

1. Build images with BuildKit.
2. Use `docker compose up -d` to start dependencies.
3. Wait for genuine service readiness/health.
4. Run integration tests via service DNS.
5. Collect logs/metrics on failure.
6. Tear down the stack using a unique project name to avoid colliding with other jobs.

Never run `down -v` on shared resources; CI should use isolated projects and test resources with clear lifecycles.

### 15.4. Production and standalone Compose limits

Docker Compose is very effective for single-Engine applications or dev/CI workflows. However, it does not automatically deliver all capabilities of a full orchestrator: multi-host scheduling, high availability upon host failure, zero-downtime rollouts/rollbacks, centralized secret managers, and storage replication.

If deployment goals demand HA, design the right orchestrator and backend; **do not assume having `services`, `networks`, `volumes`, `configs`, and `secrets` equals a resilient distributed application**.

## 16. Self-check questions

1. **How does Compose differ from a Dockerfile?** Dockerfile describes how to build an image; Compose describes an application of services and runtime resources.
2. **Is `services.api` an image name?** No. It is a service name; `image:` specifies the image.
3. **Where do two services without custom `networks` usually land?** Compose typically creates a default project network and attaches both services to it.
4. **How should container A call container B on the same network?** Service DNS name and container port, not A's loopback.
5. **How does `ports:` differ from `expose:`?** `ports` publishes a host port; `expose` documents internal ports without publishing to the host.
6. **Does declaring top-level `volumes.app_data` mount it into every service?** No, services must reference it.
7. **Why does volume data usually survive `docker compose down`?** Named volumes have a lifecycle independent of containers.
8. **Why is `down --volumes` dangerous?** It can delete Compose-managed named volumes and their data.
9. **Do two Compose projects both defining key `app_data` share the volume automatically?** No; project scoping normally produces different physical names.
10. **When should `external: true` be used?** When using an existing resource managed outside the project, with clear ownership and lifecycle.
11. **What do `configs` supply?** Non-sensitive configuration files that a service is permitted to mount/read.
12. **If a config is mounted but the app never reads that path, does it take effect?** No.
13. **Does top-level `secrets` give every service the secret?** No. Services must be granted access explicitly.
14. **Where are Compose secret files typically located inside a Linux container?** `/run/secrets/SECRET_NAME`.
15. **Do local Compose file secrets encrypt the host source file?** No; the source file remains protected according to host/backend mechanisms.
16. **Is Compose `environment:` equivalent to `secrets:`?** No; environment variables are not a dedicated secret file mechanism.
17. **Are BuildKit secret mounts and Compose service secrets used at the same phase?** No; build time and runtime respectively.
18. **Does `depends_on.service_healthy` restart a dependency that turns unhealthy after deployment?** No.
19. **Does `restart: unless-stopped` automatically restart an unhealthy standalone container?** Not solely due to being unhealthy.
20. **Does `internal: true` eliminate all egress for a gateway on two networks?** No; the gateway still has the non-internal network.
21. **Does an RO volume on `worker` block `api` from writing to the volume?** No; RO applies only to `worker`'s mount.
22. **Why isn't `docker compose config` enough to prove a stack works?** It does not verify container mounts, networking, health, or application logic.
23. **Does editing Nginx config apply immediately?** Not necessarily; check mounts, reload, or recreate.
24. **What should you consider before scaling `worker`?** Omit fixed `container_name`, avoid resource conflicts, and design for concurrency/idempotency.
25. **Why doesn't using a Compose file provide multi-host HA?** Standalone Compose does not supply a multi-host scheduler, shared storage, or failover.

## Official documentation

- [Docker Docs – Compose file reference](https://docs.docker.com/reference/compose-file/): Compose model structure and elements.
- [Docker Docs – Services](https://docs.docker.com/reference/compose-file/services/): image, build, command, healthcheck, depends_on, networks, volumes, configs, secrets.
- [Docker Docs – Networks](https://docs.docker.com/reference/compose-file/networks/): top-level networks, default/internal/external.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS, network lifecycle, and configuration patterns.
- [Docker Docs – Volumes](https://docs.docker.com/reference/compose-file/volumes/): named/external volumes and sharing.
- [Docker Docs – Configs](https://docs.docker.com/reference/compose-file/configs/): config sources, service grants, and file permissions.
- [Docker Docs – Secrets](https://docs.docker.com/reference/compose-file/secrets/): secret sources and service grants.
- [Docker Docs – Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secrets, `/run/secrets`, and deployment limits.
- [Docker Docs – Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, and restart during Compose operations.
- [Docker Docs – Docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): validating the resolved configuration.
- [Docker Docs – Docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): lifecycle of containers, networks, and volumes.
- [Docker Docs – Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): build/BuildKit integration.

**Mental model:** **`services` decides *who runs what***, **`networks` decides *who can connect to whom***, **`volumes` decides *what data persists and is shared***, **`configs` decides *what non-secret configs are mounted as files***, and **`secrets` decides *which secrets are granted to the right services***. Top-level sections declare **sources/resources**, while service-level sections declare **usage grants and mount targets**. Even after `docker compose config` passes, verify Docker Engine objects, mounts, service DNS/ports, read permissions, health, and actual application functionality.
