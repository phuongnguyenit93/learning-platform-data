# Starting, Stopping, Recreating, and Removing a Stack with Compose Commands

> **Chapter:** Running Multi-Container Applications with Docker Compose

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. An application typically consists of multiple components such as a web server, API, worker, database, and cache. Docker Compose allows describing those components in a unified configuration and managing their lifecycle as a single project.

Operating a Compose stack involves more than running `docker compose up`. Operators must know how to validate configuration, pull or build images, start services, follow logs, stop and resume containers, recreate them when configuration changes, scale replica counts, and remove resources when tearing down an environment. In particular, it is essential to know which commands preserve containers, which remove containers, and which can delete volumes containing data.

## 1. Compose Stacks and Projects

Docker Compose reads one or more configuration files—typically `compose.yaml` or `docker-compose.yml`—and manages the services described within them. A service can create one or more containers. Compose also manages the networks and volumes declared for the project.

Example directory layout:

```text
orders-platform/
├── compose.yaml
├── compose.override.yaml
├── .env
├── api/
│   └── Dockerfile
└── worker/
    └── Dockerfile
```

A Compose file might describe an API and worker:

```yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8080"
    depends_on:
      - db

  worker:
    build: ./worker
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD: change-me
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

This example illustrates structure only. In real environments, passwords should be supplied via appropriate secrets; never store production passwords directly in Compose files or repositories.

Compose groups resources by **project name**. Containers, networks, and volumes created by Compose typically carry names derived from the project and resource name. As a result, two projects can use the same service names like `api` or `db` while remaining isolated if their project names differ.

The project name can be determined by:

- The `-p` or `--project-name` option.
- The `COMPOSE_PROJECT_NAME` environment variable.
- The `name` field in the Compose file on supporting versions.
- The project directory name under Compose's default rules.

When operating on a stack, use the project name and configuration files consistently. Running `up` with one project name and `down` with another can affect a different set of resources or fail to locate the intended stack.

## 2. Selecting Compose Files and Project Before Running Commands

If the current directory contains `compose.yaml`, Compose usually discovers it automatically. You can specify files explicitly using `-f`:

```bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
```

Multiple files can be combined. Compose merges files in the order specified; later files supplement or override settings according to merge rules:

```bash
docker compose \
  -f compose.yaml \
  -f compose.production.yaml \
  config
```

An override file can change image tags, environment variables, ports, or resource limits for a specific environment. When using multiple files, invoke operational commands with the same `-f` list in the same order to ensure they operate on the same effective configuration.

Specify the project name explicitly:

```bash
docker compose -p orders-staging -f compose.yaml up -d
```

Use the same project name when checking status or stopping the stack:

```bash
docker compose -p orders-staging -f compose.yaml ps
docker compose -p orders-staging -f compose.yaml stop
```

In CI/CD, assign project names by environment or an established deployment identifier. Avoid having multiple pipelines operate on the same project name if they can run concurrently.

## 3. Validating Configuration Before Modifying the Stack

Before running, verify that the Compose file is valid and interpolated values are provided:

```bash
docker compose config
```

This command displays the configuration after Compose merges files and interpolates variables. To validate syntax without printing the full configuration, supporting Compose versions can use:

```bash
docker compose config -q
```

Exercise caution when sharing `docker compose config` output: interpolated variable values may contain internal endpoints or sensitive data. Do not paste outputs containing secrets into tickets, public CI logs, or unauthorized chats.

Verify which services Compose recognizes:

```bash
docker compose config --services
```

Check active projects:

```bash
docker compose ls
```

`docker compose ls` lists Compose projects known to the Docker CLI. When multiple environments exist, pass an explicit project name to avoid acting on the wrong stack.

## 4. Pulling Images and Building Services

A service can use an existing image from a registry or be built from a Dockerfile.

### 4.1. Pulling Images Before Running

Pull images declared in the Compose file:

```bash
docker compose pull
```

Pull the image for a single service:

```bash
docker compose pull api
```

`pull` downloads images without creating or starting containers. This command is useful for staging images ahead of a deployment or checking registry reachability.

If the file uses mutable tags like `latest`, image contents may change between pulls. For deployments requiring reproducibility, use explicit version tags or digests per release policy.

### 4.2. Building Images from Compose

Build services that specify `build`:

```bash
docker compose build
```

Build a single service:

```bash
docker compose build api
```

You can rebuild without using the cache:

```bash
docker compose build --no-cache api
```

`--no-cache` rebuilds steps without reusing standard build cache; it does not automatically prune the builder's cache. Use it only when testing a clean build or troubleshooting cache issues.

### 4.3. Building and Starting Together

The command:

```bash
docker compose up -d --build
```

instructs Compose to build services that have a build configuration, then create or update containers and run them in detached mode. This is a common choice in development and simple deployments.

If a service specifies `image` without `build`, Compose requires the image to already exist or be pullable under current settings and flags. You can pull images beforehand with `docker compose pull` and then run `up`.

## 5. Starting a Stack with `docker compose up`

`up` is the primary command for creating and starting services:

```bash
docker compose up
```

In foreground mode, Compose attaches to container output to stream logs. Pressing Ctrl+C signals the containers to stop via Compose's shutdown sequence; the command exits once stopping completes.

To run the stack in the background:

```bash
docker compose up -d
```

The `-d` or `--detach` flag returns terminal control after containers are created and started. Logs can be viewed separately with `docker compose logs`.

Start a single service along with its Compose-managed dependencies:

```bash
docker compose up -d api
```

By default, Compose may start services that the target service depends on via `depends_on`. To act only on the specified service without starting its dependencies, use `--no-deps` once you know dependencies are already ready.

### 5.1. When Does Compose Recreate Containers?

When running `up`, Compose compares service configurations and images against existing containers. If changes requiring application are detected, Compose can stop and recreate the affected containers. Mounted volumes remain attached according to configuration, so data stored in volumes generally survives recreation.

Examples of changes:

- Image tag or image ID.
- Environment variables.
- Port mappings.
- Volume mounts.
- Networks or certain service attributes.
- `command` or `entrypoint` settings.

`up` does not simply restart every container. It can leave unchanged containers running and recreate only affected ones.

### 5.2. Avoiding Recreation of Existing Containers

The `--no-recreate` option tells Compose not to recreate existing containers even if service configuration or images have changed:

```bash
docker compose up -d --no-recreate
```

This flag is useful when you need to start missing services while keeping existing containers untouched. However, new configurations will not be applied to existing containers.

### 5.3. Forcing Container Recreation

Use `--force-recreate` when you must replace existing containers:

```bash
docker compose up -d --force-recreate
```

It can also target a single service:

```bash
docker compose up -d --force-recreate api
```

Compose stops and recreates containers using the current configuration. Data inside volumes is preserved if those volumes remain mounted as before. Data stored only in a container's writable layer can be lost when the container is deleted and recreated.

If anonymous volumes need to be replaced alongside the container, consider `--renew-anon-volumes` (`-V`). Do not use this option without knowing where the application stores its data.

### 5.4. Removing Orphan Containers

When a service is removed from the Compose file, old containers from that service may still linger in the project. Run:

```bash
docker compose up -d --remove-orphans
```

Compose removes containers belonging to the project that are no longer declared in the current configuration. Before using this in environments with multiple override files or profiles, verify that the configuration renders as expected so you do not delete services you still need.

## 6. Monitoring Status After Startup

Check service status:

```bash
docker compose ps
```

Include stopped containers:

```bash
docker compose ps --all
```

View logs for the entire project:

```bash
docker compose logs
```

Follow logs continuously:

```bash
docker compose logs -f
```

View only API logs, limiting line count:

```bash
docker compose logs --tail=100 -f api
```

View running processes inside containers:

```bash
docker compose top
```

Open a shell or execute a command inside a running container:

```bash
docker compose exec api sh
```

If the image lacks a shell, run an executable available inside the image or a diagnostic command supported by the application. `exec` requires a running container; if the container has stopped, inspect logs and status first.

Check published ports:

```bash
docker compose port api 8080
```

Observation commands verify that services were created, processes are running, logs show no errors, and ports are published as expected.

## 7. Stopping a Stack While Keeping Containers

Use `stop` to halt services while preserving containers:

```bash
docker compose stop
```

Stop a single service:

```bash
docker compose stop worker
```

Stop with a specific timeout:

```bash
docker compose stop --timeout 30
```

Compose sends a stop signal to processes inside containers and waits up to the allotted timeout. If a process has not exited, the runtime may forcefully terminate it according to the stop timeout mechanism.

Stopped containers still exist. They can be inspected with `docker compose ps --all` and started again with `docker compose start`.

`stop` is useful when pausing an application, performing maintenance, or preserving containers to resume later. It does not remove containers, networks, or volumes.

## 8. Starting Stopped Containers Again

Use `start` to run existing containers that are currently stopped:

```bash
docker compose start
```

Start a single service:

```bash
docker compose start api
```

`start` does not create new containers and does not apply recent changes made to the Compose file. If you have edited environment variables, images, ports, or volumes in the file, use `docker compose up -d` so Compose evaluates and applies the configuration.

### 8.1. `start` vs. `up`

| Command | Purpose | Creates New Containers? | Applies Config Changes? |
|---|---|---:|---:|
| `docker compose start` | Start existing stopped containers | No | No |
| `docker compose up -d` | Create and start the stack per config | When needed | Yes, by recreating affected services |
| `docker compose restart` | Restart existing containers | No | No |
| `docker compose stop` | Stop while keeping containers | No | No |

If a container has never been created or was previously removed, `start` cannot recreate it. Use `up` to create containers from the configuration.

## 9. Restarting Services and Limits of the `restart` Command

Run:

```bash
docker compose restart
```

Or restart a single service:

```bash
docker compose restart api
```

You can specify a timeout:

```bash
docker compose restart --timeout 30 api
```

`restart` stops and starts existing containers again. It does not reread and apply changes from the Compose file like a recreate does. For example, if you edit `environment` in `compose.yaml`, running `restart` will not give containers the new environment. Use `docker compose up -d` to apply configuration changes.

Restarting is useful for restarting a process after a transient issue or administrative action inside a container. Do not use `restart` as a substitute for deploying a new image version.

## 10. Forcefully Stopping with `kill`

`docker compose kill` sends a signal directly to containers:

```bash
docker compose kill api
```

By default, the command usually sends `SIGKILL`. You can specify a different signal:

```bash
docker compose kill --signal SIGTERM api
```

This is a forceful action, especially with `SIGKILL` because the application gets no chance to perform graceful shutdown. Prefer `stop` in routine operations so applications can close connections and finish in-flight work. Use `kill` when you need to send a specific signal or handle emergencies.

## 11. Recreating Services After Image or Configuration Changes

A standard update workflow involves:

1. Modifying source code or configuration.
2. Building a new image or pulling a new image.
3. Validating the Compose config.
4. Running `up -d` so Compose recreates affected containers.
5. Checking status, logs, and health.
6. Confirming the application serves the expected version.

Example building and updating the API:

```bash
docker compose config -q
docker compose build api
docker compose up -d api
docker compose ps
docker compose logs --tail=100 api
```

If the image lives in a registry:

```bash
docker compose pull api
docker compose up -d api
```

To ensure the API container is recreated:

```bash
docker compose up -d --force-recreate api
```

Compose may also recreate dependent services if configuration or dependencies require it. To avoid unintended impact, understand `depends_on` and use `--no-deps` only when dependencies are managed separately and already ready.

### 11.1. Creating Containers Without Starting Them

`create` creates containers for services without starting them:

```bash
docker compose create
```

You can then run:

```bash
docker compose start
```

This can be useful in certain preparation or inspection workflows, though most routine operations use `up` to create and start in one step.

### 11.2. Running a One-Off Command with `run`

`run` creates a temporary container for a service to execute a specific command:

```bash
docker compose run --rm api npm run migrate
```

The one-off container is created using the service's configuration while running the specified command. `--rm` removes the one-off container after the command finishes. By default, `run` does not publish the service's ports to avoid conflicts; if ports are needed, pass `--service-ports`.

Do not confuse `run` with `up`: `run` is for one-time tasks such as migrations, data imports, or administrative commands; `up` manages the project's long-running services.

## 12. Removing Containers and Stacks

There are multiple levels of removal. Choose the command matching the resources you want to remove and check data impact before proceeding.

### 12.1. Removing Stopped Containers with `rm`

`docker compose rm` removes stopped service containers:

```bash
docker compose rm
```

You can skip interactive confirmation:

```bash
docker compose rm -f
```

If containers are not yet stopped, pass `-s` to stop them before removal:

```bash
docker compose rm -s -f api
```

The `-v` flag requests deletion of anonymous volumes attached to removed containers. Review container and volume lists carefully before using it. `rm` does not remove named volumes declared in top-level `volumes` by default.

### 12.2. Removing a Stack with `down`

Run:

```bash
docker compose down
```

This command stops and removes the project's containers along with networks created and managed by Compose in the project. It does not remove images or named volumes by default.

You can remove orphan containers belonging to the project:

```bash
docker compose down --remove-orphans
```

Networks or volumes declared as `external` are not removed by Compose. Bind mounts pointing to host directories or files are also not deleted by `down`.

### 12.3. Deleting Volumes with `down -v`

The `-v` or `--volumes` option instructs Compose to delete named volumes declared in the Compose file and anonymous volumes attached to containers:

```bash
docker compose down --volumes
```

This operation can delete database data, uploaded files, or application state. Use it only when intentionally removing an environment's data, after verifying the volumes belong to the right project and ensuring backups exist if needed.

Compose does not delete external volumes. Bind mounts are also left untouched; data in host directories remains intact.

Before deleting, inspect volumes:

```bash
docker volume ls
docker compose config
```

Never assume data is safe merely because a container was removed. Data may reside in named volumes, anonymous volumes, bind mounts, or external storage.

### 12.4. Removing Images Along with the Stack

`down` does not delete images by default. Compose provides `--rmi` to remove images used by services:

```bash
docker compose down --rmi local
```

`local` restricts removal to images without custom tags per Compose rules; `all` has a broader scope and can delete images referenced by services. Use it only after confirming those images are not needed by other containers or projects, as images may be shared across multiple containers/projects.

## 13. Profiles and Running Part of a Stack

Compose profiles allow grouping optional services. Example:

```yaml
services:
  api:
    image: orders-api:2.4

  db:
    image: postgres:16

  adminer:
    image: adminer
    profiles:
      - debug
```

Run the default stack:

```bash
docker compose up -d
```

Also run services in the `debug` profile:

```bash
docker compose --profile debug up -d
```

Profiles are useful for debug tools, migration UIs, or development-only services. Before running `down`, `up`, or `--remove-orphans`, make sure the correct project, files, and profiles are selected to avoid acting on the wrong environment.

## 14. Scaling the Container Count of a Service

If a service is suitable for running multiple replicas, use `--scale`:

```bash
docker compose up -d --scale worker=3
```

This command tells Compose to run three containers for the `worker` service. When scaling, each replica needs its own name and resources. Avoid declaring a fixed `container_name` on services that need scaling because multiple containers cannot share one name.

Not every service can be safely scaled. Evaluate:

- Does the application support multiple instances?
- Do instances share a writable volume?
- Do jobs have locking or distribution mechanisms to avoid duplicate processing?
- Will host ports conflict across replicas?
- Does a load balancer or service discovery distribute traffic?

A service with fixed host `ports` cannot scale to multiple replicas on the same host because every container competes for the same host port. Use a reverse proxy, load balancer, or appropriate publishing scheme to distribute traffic.

## 15. Sample Stack Operational Lifecycle

Suppose a project has `api`, `worker`, and `db` services.

### Initial Startup

```bash
docker compose config -q
docker compose pull
docker compose up -d
```

If any service uses `build`, you can run `docker compose up -d --build` instead of pulling those images.

### Post-Startup Verification

```bash
docker compose ps
docker compose logs --tail=100
docker compose top
```

Check health status, error logs, port mappings, and connectivity between services. `depends_on` controls creation/startup order per configuration, but does not automatically guarantee every dependency is ready to serve without suitable health conditions and application connection retries.

### Pausing the Environment

```bash
docker compose stop
```

Containers remain intact and can be started again:

```bash
docker compose start
```

### Updating the API

```bash
docker compose build api
docker compose up -d api
docker compose logs --tail=100 -f api
```

Compose recreates the API container if the image or configuration requires an update. Verify health and logs before concluding the deployment succeeded.

### Removing a Test Environment

```bash
docker compose down
```

This removes project-managed containers and networks while preserving named volumes by default. If the goal is to erase test data as well, verify the volumes and only after confirmation run:

```bash
docker compose down -v
```

Never run `down -v` in production without formal approval and a data protection plan.

## 16. Impact of Commands on Containers, Networks, Volumes, and Images

| Command | Containers | Project Networks | Named Volumes | Images |
|---|---|---|---|---|
| `up -d` | Create/run; recreate when needed | Create if missing | Create if missing; keep existing | Use current image; build/pull per options |
| `stop` | Stop, keep | Keep | Keep | Keep |
| `start` | Start existing containers | Keep | Keep | Keep |
| `restart` | Restart current containers | Keep | Keep | Keep |
| `rm` | Remove stopped containers | Keep | Named volumes usually kept | Keep |
| `down` | Stop and remove project containers | Remove Compose-managed project networks | Keep by default | Keep |
| `down -v` | Stop and remove containers | Remove project networks | Remove named/anonymous volumes in command scope | Keep by default |
| `down --rmi local` | Stop and remove containers | Remove project networks | Keep by default | Remove local images per option rules |

This table summarizes typical Docker Compose behavior. External resources, bind mounts, profiles, Compose versions, and additional flags can alter scope. Always verify the effective configuration and project name before performing deletions.

## 17. Compose vs. Docker Swarm Stacks

`docker compose` manages Compose applications on the current Docker context. By contrast, `docker stack deploy`, `docker stack services`, and `docker stack rm` belong to the Docker Swarm model.

Example Swarm commands:

```bash
docker stack deploy -c compose.yaml orders
docker stack services orders
docker stack rm orders
```

These commands differ from `docker compose up` and `docker compose down`. Swarm deploys services across a cluster with a scheduler and desired state across nodes; the standard Compose CLI manages a project on a single Docker context. Do not mix commands from the two models without confirming the deployment platform.

Some attributes in a Compose file may be supported differently between local Compose and Swarm stacks. Before reusing a file, verify compatibility and how the target platform interprets the settings.

## 18. Common Operational Pitfalls

**Running `start` does not pick up new configuration changes.** `start` only runs existing containers. Use `up -d` so Compose applies changes and recreates when necessary.

**Running `restart` after editing env still uses old values.** `restart` does not recreate the container environment. Use `up -d` after updating configuration.

**`up` does not use a newly built image.** Check whether the service has a `build` section or only `image`, which tag is referenced, and build results. Run `docker compose build` or `pull` appropriately, then `up`.

**Services missing from `ps`.** Check project name, `-f` files, profiles, and current directory. Use `docker compose ls` to identify existing projects.

**`down` does not delete database data.** Named volumes are preserved by default. Identify volumes and back them up before deciding to delete with `down -v`.

**After `down`, the next `up` does not see old data in an anonymous volume.** Anonymous volumes are not guaranteed to reattach automatically to new containers. Important data should use named volumes or explicitly managed storage.

**Unable to remove a network.** The network may be external or still used by containers outside the project. Check resource ownership and connected containers.

**Unable to scale a service.** Check `container_name`, fixed host ports, shared volumes, and whether the application supports multiple instances.

**Containers removed unexpectedly when using `--remove-orphans`.** The active configuration may omit services defined in another file or profile. Verify the full `-f` file list and project name before running.

**Logs mixed across environments.** Use distinct project names, target specific services, and apply `--tail` or timestamps to narrow log output.

## 19. Safe Operations Checklist

Before every stack lifecycle operation, verify:

- [ ] You are in the right Compose project directory.
- [ ] The right project name is set via `-p` or `COMPOSE_PROJECT_NAME`.
- [ ] All `-f` files are specified in the correct merge order.
- [ ] Rendered configuration has been validated with `docker compose config`.
- [ ] Images to pull or build are confirmed.
- [ ] Service status, logs, and health are inspected after running.
- [ ] Differences between `stop`, `start`, `restart`, `up`, and `down` are understood.
- [ ] You know which services will be recreated on `up`.
- [ ] Important data resides in named volumes or durable storage.
- [ ] External volumes, bind mounts, and volumes slated for deletion have been checked.
- [ ] `down -v` is not used unless data deletion is explicitly intended.
- [ ] Profiles and orphans have been verified before cleaning up the stack.
- [ ] You confirmed whether the commands target local Compose or Swarm.

## 20. Conclusion

Docker Compose provides dedicated commands for each lifecycle phase: `up` creates and starts the stack, `stop` halts while keeping containers, `start` resumes existing containers, `restart` restarts current containers, `rm` deletes stopped containers, and `down` stops and removes project containers and networks. When configuration or images change, `up` is the command used to apply updates and recreate affected services.

Always separate container lifecycle from data lifecycle. Named volumes are preserved during a normal `down` and are deleted only when the corresponding volume flag is specified; host bind mounts remain intact. Before every operation, verify the project name, Compose files, service state, and resource scope. Using these commands accurately makes deploying, maintaining, and tearing down stacks predictable while safeguarding data that must persist.
