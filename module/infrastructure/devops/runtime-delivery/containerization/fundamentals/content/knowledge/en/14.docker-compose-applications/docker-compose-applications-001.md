# Role of Compose and Orchestration Limits on a Single Engine Environment

An application often consists of multiple components that need to run together: an API, a web interface, a database, a cache, a message broker, and background workers. If operators create each container using multiple `docker run` commands, they have to keep track of images, networks, volumes, environment variables, startup order, and how those components connect to one another. Docker Compose consolidates the descriptions of those components into a declarative file so the entire application can be created, updated, observed, and stopped with a unified set of commands.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice building and running images, managing networking, storage, configuration, and the deployment lifecycle. Compose ties those concepts together into a multi-container application. This lesson explains what Compose manages, how to operate a project, and its limitations when working against a single Docker Engine.

## 1. What Is Docker Compose?

Docker Compose is a tool for describing and managing a multi-container application using declarative configuration. The Compose file is typically named `compose.yaml` or `docker-compose.yml`. It describes services, images or build contexts, networks, volumes, runtime configuration, and required dependencies.

With Compose, operators declare the desired state and then use the CLI to ask Docker Engine to create or reconcile the corresponding resources:

~~~mermaid
flowchart TD
    A[compose.yaml] --> B[Docker Compose CLI]
    B --> C[Current Docker Engine]
    C --> D[Service containers]
    C --> E[Networks]
    C --> F[Volumes]
    D --> G[Multi-component application]
    E --> G
    F --> G
~~~

Compose helps you:

- Declare multiple services in a single configuration that can be stored alongside source code.
- Create networks so services communicate using service names.
- Declare named volumes and mount data.
- Pass configuration via environment variables, config files, and secrets.
- Build images from a Dockerfile or run prebuilt images.
- Start, stop, update, and inspect logs for the entire project.
- Standardize development, testing, and certain single-host deployments.

Compose does not replace Docker Engine. The Compose CLI reads the configuration and calls the API of the Engine currently selected in the Docker context. Containers, networks, and volumes are still created and executed by the Engine.

## 2. Core Concepts in Compose

| Concept | Role | Example |
|---|---|---|
| Project | A group of resources belonging to the same Compose application | `payments-dev` |
| Service | Configuration template for a workload/container type | `api`, `worker`, `db` |
| Container | Actual instance created from a service | `payments-dev-api-1` |
| Image | Artifact used to create a container | `example/payments-api:1.0` |
| Network | Connectivity between services | `backend`, `frontend` |
| Volume | Data storage outside the writable layer | `db-data` |
| Config | Non-sensitive configuration file provided to a service | `app-config` |
| Secret | Sensitive data provided to a service via a supported mechanism | `db-password` |
| Profile | Group of services that only run when activated | `debug`, `test` |

A service describes how to run one type of workload. A service can create one or more container instances. A project is the resource-grouping scope for a single Compose deployment; Compose typically prefixes the project name to container, network, and volume names it manages to reduce conflicts between projects.

## 3. Minimal Compose File

Example of an application consisting of an API and PostgreSQL:

~~~yaml
services:
  api:
    build:
      context: .
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: payments
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    ports:
      - "8080:8080"
    depends_on:
      db:
        condition: service_healthy
    secrets:
      - db_password
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: payments
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db-data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d payments"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: unless-stopped

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is an illustrative configuration for a development environment. The API application must support reading the password from the `DB_PASSWORD_FILE` file; the PostgreSQL image needs the corresponding `POSTGRES_PASSWORD_FILE` variable. The secret file must be created before running Compose and protected from being committed or accessed without authorization.

In this example, the API service connects to the database via the hostname `db`, which is the service name on the Compose network. There is no need to hardcode container IP addresses because IPs can change when a service is recreated.

The modern Compose Specification does not require a `version:` field at the top of the file. Older files may still include this field; with modern Compose plugins, `version` is obsolete and kept for informational purposes only.

## 4. Services and Container Instances

A service is the desired declaration, while a container is the actual instance. For example:

~~~bash
docker compose up -d
docker compose ps
~~~

The first command creates or updates the required containers according to the configuration. The second lists the containers belonging to the project and their status.

A service can run multiple instances:

~~~bash
docker compose up -d --scale worker=3
~~~

This command instructs Compose to run three containers for the `worker` service. You should not set a fixed `container_name` on a service that needs to scale, because multiple instances cannot share the same container name.

The service name is typically used as a DNS name on a shared network. A new container may receive a different IP, so applications should connect by service name rather than storing a fixed IP. With multiple instances, DNS may return multiple addresses; how the client selects an address and balances requests depends on the resolver, library, and application architecture.

## 5. Project Name and Isolating Multiple Environments

Compose uses the project name to group resources. You can set the project name via:

- The `-p` CLI option.
- The `COMPOSE_PROJECT_NAME` environment variable.
- The `name:` field in the Compose file under the Compose Specification.
- The project directory name in some default invocations.

Example of running the same configuration as two separate projects:

~~~bash
docker compose -p payments-dev up -d
docker compose -p payments-test up -d
~~~

The two projects typically have separate containers, networks, and volumes created by Compose. This is a convenient way to run multiple environment instances on the same Engine, though they still share the Docker host's CPU, RAM, disk, kernel, and capacity.

If you declare a volume or network as external with a fixed name, multiple projects can reference that same resource outside the project. When doing so, you must actively manage permissions, data, lifecycle, and conflicts between applications.

## 6. Basic Lifecycle of a Compose Project

Commonly used commands:

| Command | Function |
|---|---|
| `docker compose config` | Merge and validate Compose configuration after interpolation |
| `docker compose build` | Build images for services with a build configuration |
| `docker compose pull` | Pull declared images |
| `docker compose up -d` | Create/update and run services in detached mode |
| `docker compose ps` | View the status of containers belonging to the project |
| `docker compose logs -f` | Follow service logs |
| `docker compose exec api sh` | Run a command inside a running container |
| `docker compose restart` | Restart existing containers |
| `docker compose stop` | Stop containers while keeping resources |
| `docker compose start` | Start stopped containers again |
| `docker compose down` | Stop and remove containers and networks created by the project |

A typical development workflow:

~~~bash
docker compose config
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
~~~

When modifying a Dockerfile or source code, rebuild the image and run `up` to apply changes:

~~~bash
docker compose up -d --build
~~~

Compose compares the configuration and image to determine which containers need to be recreated. To force recreation of containers with the current configuration:

~~~bash
docker compose up -d --force-recreate
~~~

Do not run `docker compose down -v` casually. The `-v` option deletes named volumes declared in the project and anonymous volumes attached to containers; data can be lost. Before deleting volumes, confirm that data is backed up or no longer needed.

## 7. Networks and Service Discovery

Compose typically creates a default network for a project if no custom network is declared. Services connected to this network can resolve each other by service name:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  backend:
    driver: bridge
~~~

Inside the API container, the database hostname is `db`. Compose DNS maps the service name to the appropriate endpoint on the network. Do not configure applications to depend on fixed container IPs.

You can separate frontend and backend networks to restrict which services can see each other:

~~~yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "8080:80"
    networks:
      - frontend

  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true
~~~

In this example, the database does not join the frontend network. The `internal: true` attribute creates an isolated network according to Docker's behavior; you should verify actual network reachability and not treat this as a replacement for a firewall or application-level access control.

## 8. Volumes and Data with an Independent Lifecycle

A database must store data outside the container's writable layer:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

A named volume exists independently of the container lifecycle. When Compose recreates the database service, data remains intact as long as the volume is not deleted. This makes it possible to update the image or configuration without erasing database data.

Bind mounts are suitable when mapping a specific host directory or file, such as source code in a development environment. Named volumes are typically suited for container-managed data. Choosing the mount type requires considering backups, UID/GID permissions, performance, and portability.

Compose does not automatically turn a local volume into multi-host shared storage. If a project is run on a different Engine, a local named volume with the same name may point to a completely different data area.

## 9. Environment Configuration and Interpolation

Compose supports environment variables so the same configuration can be reused:

~~~yaml
services:
  api:
    image: "${API_IMAGE:-example/api:latest}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      HTTP_PORT: "8080"
    ports:
      - "${HOST_PORT:-8080}:8080"
~~~

A `.env` file in the project directory or a file passed via `--env-file` can supply values for interpolation. Inspect the resolved configuration:

~~~bash
docker compose --env-file config/staging.env config
~~~

Distinguish clearly between:

- Interpolation substitutes expressions such as `${HOST_PORT}` within the Compose file.
- `environment:` passes variables into the container's environment.
- `env_file:` on a service reads a file and injects its variables into the container.
- `--env-file` on the Compose command provides variables for interpolation; it does not automatically share the same scope as service-level `env_file:`.

Environment values can be inspected via container metadata by anyone with Docker privileges. Do not use interpolation or environment variables to bake sensitive secrets into an image. Use an appropriate secret mechanism and restrict read permissions.

## 10. Secrets and Configs

The Compose Specification allows declaring configs and secrets and attaching them to services. For example:

~~~yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password
    configs:
      - source: app_config
        target: /etc/app/config.yaml

secrets:
  db_password:
    file: ./secrets/db_password.txt

configs:
  app_config:
    file: ./config/app.yaml
~~~

The application can read the secret as a file and the config at the declared path. With Docker Compose running on a single Engine, file-backed secrets/configs do not have the same storage, encryption, and distribution model as Docker Swarm secrets/configs. Exact implementation details also depend on the operating system and Compose implementation.

Do not commit real secret files to a repository. In production environments, retrieve secrets from a controlled secret management system with access restrictions and rotation. Compose does not replace a centralized secret manager.

## 11. Startup Order and Health Checks

Compose can describe dependencies between services using `depends_on`. The short syntax guarantees creation/startup order based on dependencies, but does not by default wait for the dependent service to be ready to serve requests.

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

The database container may already be running while PostgreSQL is not yet ready to accept connections. To wait for a health check, declare a healthcheck on the database and use the `service_healthy` condition:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d payments"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Dependency conditions can include:

- `service_started`: the dependent service has been started.
- `service_healthy`: the dependent service's health check reports healthy.
- `service_completed_successfully`: the dependent service has exited successfully, suited for initialization/migration jobs in certain workflows.

`depends_on` primarily orchestrates startup order. It does not guarantee that a dependency stays healthy throughout the entire application lifecycle, nor does it replace retries, timeouts, circuit breakers, or connection-loss handling in application code. If the database becomes unhealthy after the API is already running, Compose does not automatically restart the API solely because the database health status changed.

Health checks report status for observability and for coordinating certain startup steps. Docker restart policies generally react when the container process exits under configured conditions; an `unhealthy` status by itself does not mean the Engine will automatically restart the container.

## 12. Restart Policies and Self-Healing on a Single Engine

Compose can declare a restart policy:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Common values:

| Policy | Behavior |
|---|---|
| `no` | Do not restart automatically; this is the default |
| `always` | Restart the container when the process exits; the Engine applies the policy when the daemon restarts |
| `on-failure` | Restart when the container exits with a non-zero exit code, optionally with a retry limit |
| `unless-stopped` | Restart unless the container was explicitly stopped by an operator |

A restart policy helps handle certain process-exit scenarios on the same Engine. It is not a distributed scheduler: if the host loses power, a disk fails, or Docker Engine cannot run, Compose does not move containers to another host.

A restart policy also does not fix configuration, dependency, or data errors. A container that fails repeatedly may keep restarting; you must inspect logs, exit codes, health status, and root causes.

## 13. Scaling Services on a Single Engine

You can increase the number of container instances for a service:

~~~bash
docker compose up -d --scale api=3
~~~

Compose instructs the Engine to create three containers for the `api` service. All instances still reside on the same Docker Engine and share host resources. Compose does not automatically distribute them across multiple machines.

When scaling, keep in mind:

- Do not set a fixed `container_name` on a service that needs multiple instances.
- Do not assign the same fixed host port to every replica.
- The service must be stateless or have a safe shared-state mechanism.
- Database connection pools, CPU, memory, and file descriptors must accommodate the total replica count.
- Workers need claiming/locking/queueing mechanisms to avoid duplicate job processing.
- A reverse proxy or load balancer is required if you want explicit ingress traffic distribution.

Compose service discovery provides service names on the network; it is not equivalent to an ingress controller or a multi-node load balancer. How requests are distributed across multiple endpoints depends on DNS behavior and the proxy you deploy.

## 14. Profiles for Optional Services

Profiles allow starting certain services only when needed:

~~~yaml
services:
  api:
    image: example/api:1.0

  db:
    image: postgres:16

  adminer:
    image: adminer
    profiles:
      - debug

  test-runner:
    image: example/test-runner:1.0
    profiles:
      - test
~~~

Run the application normally:

~~~bash
docker compose up -d
~~~

Also enable the debug tool:

~~~bash
docker compose --profile debug up -d
~~~

Profiles are useful for avoiding running debug-only or test-only tools on every startup. A profile is not an authorization mechanism or security boundary; you still need to control ports, networks, secrets, and access permissions for optional services.

## 15. Orchestration Limits on a Single Docker Engine

Compose is well suited for describing and operating multi-container applications on a single Engine environment. When moving beyond the scope of one Engine/host, understand these limits:

| Requirement | Compose on a Single Engine | Capability Needed in a Multi-Node System |
|---|---|---|
| Creating multiple containers | Yes | Scheduler distributing workloads |
| Scaling replicas | Can increase instances on the current Engine | Placement and capacity-aware scheduling across nodes |
| Restarting exited containers | Can use Engine restart policies | Self-healing and rescheduling workloads onto other nodes |
| Host failure or disconnection | Does not automatically move workloads to another host | Cluster control plane and node failover |
| Rolling updates | Can recreate services/containers via host-level workflow | Orchestrator managing rollout, availability, and cluster-wide rollback |
| Service discovery | DNS/networking within the Engine's networks | Cross-node service discovery and endpoint lifecycle |
| Ingress load balancing | Must deploy a suitable proxy/load balancer yourself | Built-in ingress/load balancer or controller |
| Multi-host storage | Not automatically provided by local volumes | Shared/distributed storage and attach policies |
| Placement by zone/node label | No cluster scheduler to select nodes | Placement constraints, affinity, and topology |
| Resource isolation | Can configure container limits on the host | Cluster-wide quota and capacity management |

Compose has no cluster control plane to monitor multiple nodes, choose which host runs a container, migrate workloads on node failure, or ensure replicas are spread across failure domains. If the Docker context points to a remote Docker Engine, Compose still controls that single Engine; a remote Engine does not turn Compose into a multi-node scheduler.

A Compose file can serve as input to other tools or platforms, but feature support and attribute semantics may vary by implementation. Do not assume a Compose configuration running locally will automatically behave identically when moved to Swarm, Kubernetes, or another deployment platform.

## 16. The `deploy` Field and Implementation Differences

The Compose Specification includes a `deploy` field to describe deployment attributes such as replicas, resource limits, placement, and update policies. Support for these attributes depends on the implementation and runtime environment.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
        reservations:
          memory: 128M
~~~

Before relying on `deploy`, check the Compose version and the documentation for the implementation in use. Some attributes have clear semantics in Swarm or orchestration platforms, yet are not supported identically when running local Compose. For local Docker Compose, use supported service-level attributes such as `cpus`, `mem_limit`, or version-appropriate equivalents when limiting host resources; verify the resolved configuration with `docker compose config` and inspect actual containers.

Do not treat declaring `deploy.replicas` or `deploy.placement` in YAML as proof that local Compose will schedule workloads across multiple hosts. Compose lacks a cluster scheduler to perform multi-node placement.

## 17. Compose vs. Docker Swarm and Kubernetes

| Criterion | Docker Compose | Docker Swarm | Kubernetes |
|---|---|---|---|
| Control scope | One Docker Engine per deployment | Cluster of Docker Engines | Cluster of nodes |
| Primary goal | Multi-container apps, local/dev/test, and single-host | Container orchestration on a Docker cluster | Workload orchestration and extensible ecosystem |
| Multi-node scheduling | No | Yes | Yes |
| Cluster desired state | No | Yes | Yes |
| Service discovery | Network/DNS within the Engine | Swarm overlay networks and service discovery | Cluster Services and DNS |
| Rolling updates | Depends on single-host workflow/implementation | Built-in service update mechanism | Built-in Deployment/rollout |
| Multi-node storage | Depends on external volume backend | Depends on volume drivers/plugins | Depends on StorageClass/CSI |
| Operational complexity | Lower for a single host | Requires cluster management | Broader ecosystem and operational model |

Choose the tool according to requirements:

- Use Compose when describing a multi-container application on a developer machine, CI runner, or single host.
- Consider Swarm if you need cluster orchestration with Docker's service model and overlay networking.
- Consider Kubernetes when you need a broad orchestration ecosystem, declarative APIs, schedulers, controllers, and platform integrations.

Not every application needs a cluster. A single-host deployment can be appropriate if downtime, capacity, backup, and failure-domain limits are acceptable. When high-availability requirements exceed a single host, you need an architecture and platform capable of distributing workloads across multiple nodes.

## 18. Observing and Troubleshooting Compose

Useful commands:

~~~bash
docker compose ps
docker compose logs --tail=100 api
docker compose logs -f db
docker compose top
docker compose config
docker compose events
~~~

To inspect actual containers and resources:

~~~bash
docker compose ps -q
docker stats
docker inspect <container-id>
~~~

When a service is not working, check in order:

1. Is the configuration valid after interpolation?
2. Did the image pull/build succeed?
3. Did the container exit immediately; what are its exit code and logs?
4. Are the network and DNS service names correct?
5. Are volumes mounted at the right paths with proper UID/GID permissions?
6. Are dependencies healthy; does the application retry when dependencies are not ready?
7. Does the host have sufficient CPU, RAM, disk, and inodes?
8. Is the host port already in use or blocked by a firewall?

| Symptom | Possible Cause | How to Check |
|---|---|---|
| API cannot connect to database | Wrong service hostname, network, or credentials | Inspect Compose networks, config, and logs |
| API starts before DB is ready | Only using started dependency, missing health condition or retry | Add a healthcheck and retry handling in the application |
| `docker compose up` creates unexpected new containers | Image/config/environment changed | Compare `docker compose config`, image, and container inspect |
| Service scaling fails | Fixed `container_name` or host port conflict | Remove fixed name, design ingress/proxy |
| Data lost after `down` | Used `down -v` or data was stored in the writable layer | Check volumes and backup procedures |
| Container is unhealthy yet still running | Health check only reports status and does not auto-restart containers | Inspect health logs and fix the application/dependency |
| Compose does not move workloads to another host | Compose controls a single Engine | Use a multi-node orchestration platform if required |

## 19. Hands-On: Standing Up and Operating a Project

Create the directory structure:

~~~text
compose-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Create a test secret file not used in any real environment, then save `compose.yaml` following the example in section 3. Ensure the API application can read `DB_PASSWORD_FILE` and the database image supports the `POSTGRES_PASSWORD_FILE` variable.

Validate the configuration:

~~~bash
docker compose config
~~~

Build and run:

~~~bash
docker compose up -d --build
~~~

Observe:

~~~bash
docker compose ps
docker compose logs -f
~~~

Test DNS resolution from the API to the database using a tool available in the image or a diagnostic container on the same network. Verify that the API connects to the database and that data persists after recreating the database container in the lab.

Try scaling a worker service that does not publish a host port:

~~~bash
docker compose up -d --scale worker=2
~~~

Observe the container count and confirm they are all running on the same Docker Engine. Then stop the project:

~~~bash
docker compose down
~~~

The named volume `db-data` is preserved if `-v` is not used. Verify with:

~~~bash
docker volume ls
~~~

## 20. Best Practices for Using Compose Effectively

- Keep declarative service configuration in `compose.yaml` and manage it alongside source code.
- Use a separate project name for each environment running on the same Engine.
- Use service names for internal connections; do not hardcode container IPs.
- Separate networks according to required communication boundaries.
- Store persistent data in named volumes or appropriate storage backends.
- Pass runtime configuration via environment/config; manage secrets outside images.
- Use healthchecks and application-level retries; do not rely solely on startup order.
- Do not scale services with fixed host ports unless ingress has been designed.
- Monitor aggregate resource usage since all containers share the host.
- Check implementation behavior before relying on the `deploy` field.
- Use Swarm/Kubernetes or an appropriate platform when multi-node scheduling and recovery are required.

## 21. Key Takeaways

- Docker Compose describes and manages multi-container applications using declarative configuration.
- A service is a workload template; a container is an instance; a project groups the resources of a deployment.
- The Compose CLI controls the currently selected Docker Engine, while the Engine executes containers, networks, and volumes.
- Compose supports build, pull, up, down, logs, exec, profiles, scale, and runtime configuration.
- Default networks and service-name DNS enable services to communicate without depending on container IPs.
- Named volumes retain data across container lifecycles; `down -v` can delete data.
- `depends_on` assists with startup order and conditions; healthchecks do not replace retries or automatically restart services when a dependency becomes unhealthy.
- Scaling creates additional instances on the current Engine; ports, proxies, state, and resources must be designed accordingly.
- Compose has no cluster scheduler, multi-node placement, or workload failover upon host failure.
- Support for the `deploy` field varies by implementation; always verify in the actual environment.
- Choose Compose for single-host workloads; choose a multi-node orchestration platform when high availability and cross-host scheduling are needed.

Compose makes multi-container applications easy to describe, reproduce, and operate on a single Docker Engine. By understanding the single-host scope and the responsibilities that still belong to the application or other platforms, operations teams can use Compose for its intended purpose and recognize when to transition to multi-node orchestration.
