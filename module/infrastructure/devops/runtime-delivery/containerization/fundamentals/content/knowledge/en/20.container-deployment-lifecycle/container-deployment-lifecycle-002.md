# Recreating Containers on Image or Config Changes Instead of Editing Directly

In the chapter **Safe Application Deployment and Update Lifecycle**, this lesson explains why containers should be replaced whenever an image or creation-time configuration needs to change. A container is created from an image along with a set of configurations at creation time; modifying a Dockerfile, image tag, environment variable, or port mapping does not automatically update a running container. A deployment workflow should create a new container from the specified image and configuration, verify that it works, and then shift traffic according to an appropriate strategy.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Recreating containers is a core operational action to introduce image/configuration changes into a running environment while preserving required data and maintaining rollback capability.

## 1. Images, containers, and initialization configuration

An image is a read-only template used to create containers. It consists of filesystem layers and metadata such as default command, entrypoint, user, working directory, default environment, exposed ports, and volume declarations. When creating a container, the runtime combines the image with the supplied runtime configuration to instantiate a specific container.

A container has its own state:

- The container's writable layer.
- Environment variables passed at create time.
- Command/entrypoint overrides.
- Port bindings and network attachments.
- Mounts, volumes, and bind mounts.
- Resource limits, restart policy, security options, and other runtime settings.

These settings belong to the configuration of the already-created container. Editing a Dockerfile or Compose YAML on disk does not automatically update the configuration of an existing container. Likewise, updating a tag in the registry does not switch the current container to the new image.

```mermaid
flowchart TB
    SRC[Source code + Dockerfile] --> BUILD[Build image]
    BUILD --> IMG[Image digest]
    CFG[Runtime configuration] --> CREATE[Create container]
    IMG --> CREATE
    CREATE --> RUN[Running container]
    RUN --> WRITE[Writable layer + process state]
    DATA[Named volumes / external data] -. persist independently .-> CREATE
    DATA -. survive replacement .-> RUN
```

When an image or create-time configuration needs updating, the typical workflow is:

1. Identify the new source revision and image.
2. Prepare the new runtime configuration.
3. Pull or build the image.
4. Create a new container from the new image and configuration.
5. Verify health, connectivity, and functionality.
6. Shift traffic or complete replacement according to the deployment strategy.
7. Retain the previous image/config version for rollback if needed.

## 2. Why not edit running containers directly?

Containers are designed to be created from a known image and configuration. Modifying the filesystem directly inside a running container creates state that diverges from the source image and is difficult to reproduce.

For example, an engineer might exec into a container and edit a file:

```bash
docker exec -it orders-api sh
```

And then use an editor or shell command to modify `/app/config/application.yml`. The change might work temporarily, but:

- It is not recorded in the Dockerfile or deployment configuration.
- New containers created from the same image will not have that change.
- When the container is recreated, the old writable layer is discarded and the change can be lost.
- Two replicas may end up running different configuration contents.
- It is hard to trace who made the edit, when, and exactly what was changed.
- It is difficult to test, roll back, or reproduce the environment.

Direct editing can be useful for short-term diagnosis in a lab, but findings must be folded back into managed source/config and deployed through the standard workflow. Do not use `docker exec` as a release process.

## 3. Which changes require recreation?

| Change | Does the existing container pick it up automatically? | Common way to apply |
|---|---|---|
| New image built or pulled | No | Recreate the container from the new image |
| Image tag updated in registry | No | Pull the new tag and recreate; pinning a digest is better |
| Dockerfile or entrypoint in image changed | No | Build a new image and recreate |
| Environment variable passed at create time | No | Update configuration and recreate |
| Command/entrypoint override | No | Recreate with the new command |
| Port mapping | No | Recreate with new port bindings |
| Network attachment/IPAM settings | Not automatically updated by Compose file | Update networks and recreate/reconnect as needed |
| Resource limit, restart policy, or security options | Not all attributes can change on a running container | Use `docker update` for supported attributes; recreate if unsupported |
| File contents on a bind mount | Host file changes may be visible depending on mount and how the app reads files | Reload the app or recreate per config workflow |
| Named volume contents | Usually visible directly to container via mount | Update data via app workflow; no need to recreate solely for volume data changes |

`docker update` can modify certain Docker-supported resource limits and restart policies, but it does not turn an existing container into one created from a new image/config. Distinguish updating supported runtime attributes from changing a container's definition.

## 4. Writable layer and data that must be preserved

Each container has its own writable layer sitting atop read-only image layers. Data written to the container's filesystem can vanish when the container is removed/recreated.

Do not store data that needs long-term persistence solely in the writable layer, such as:

- Database files.
- User uploads.
- Transaction files or documents that must be retained.
- Queue/spool data that must survive container replacement.
- State files needed by the app after restart/recreate.

Place persistent data in named volumes, managed bind mounts, or external storage systems. The new container can remount the same volume to continue using the data.

### 4.1. Example of database data in a named volume

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

When the `db` service is recreated from a new image, the named volume `db-data` persists and is remounted to PostgreSQL's data path. Keeping the volume does not mean a new image is always compatible with the old data format; read database upgrade guides, back up, and migrate before changing major versions.

### 4.2. Bind mounts for host-managed files

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

A bind mount exposes a host directory into the container. A new container can mount the same source path. Files updated by the host may appear inside the container depending on mount type; however, whether the application reloads them automatically is a separate matter. If the app reads config once at startup, perform a controlled reload or recreate to load the new configuration.

### 4.3. Anonymous volumes and hard-to-manage data

Anonymous volumes may be created automatically when an image declares `VOLUME` or when the runtime requests one. On container recreation, whether the old volume is kept or a new one is created depends on the command and flags used. If data needs long-term management, declare an explicitly named volume and back up/restore it properly.

Do not use `docker compose down -v` when named volumes must be preserved. The `-v` flag requests deletion of Compose-managed volumes for the project and can cause data loss.

## 5. Changing images: build/pull and recreate

### 5.1. Building a new image

After editing source or Dockerfile, build a new image:

```bash
docker build -t registry.example.com/platform/orders-api:1.5.0 .
```

With Compose:

```bash
docker compose build api
```

Building produces a new image based on the build context and Dockerfile. It does not automatically replace the image currently used by existing containers.

### 5.2. Pulling a new image from a registry

If the image was built and pushed by a pipeline:

```bash
docker pull registry.example.com/platform/orders-api:1.5.0
```

Or:

```bash
docker compose pull api
```

Pulling updates the image in the local image store. The existing container still runs with the image ID used at create time. To use the newly pulled image, recreate the container.

### 5.3. Using a digest to identify the exact image

Tags can be updated to point to another image. For environments needing repeatability and clear rollbacks, use a digest:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

The digest here is an illustrative placeholder. In real deployments, use the digest returned by the registry/build pipeline. Record the running digest so you can identify and revert to the exact previous artifact.

### 5.4. Recreating with the Docker CLI

For a single container running from a new image, a manual workflow might look like:

```bash
docker stop orders-api
docker rm orders-api
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  --env-file ./config/orders-api.env \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  registry.example.com/platform/orders-api:1.5.0
```

This example illustrates creating a new container from the new image while reapplying the restart policy, port, environment file, and named volume. Before removing the old container, confirm that data to preserve is in volumes/external storage and the old configuration is saved for rollback.

For critical workloads, do not run individual commands manually without a controlled procedure. Use Compose or a deployment system to manage configuration and replacement order.

## 6. Changing configuration: environment, command, ports, and mounts

### 6.1. Environment variables

A container's environment variables are fixed when the process/container is created. Editing `.env` or `environment` values in Compose does not modify the environment of running processes.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.5.0
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
```

After changing `LOG_LEVEL` in the Compose file, recreate the service for the new process to receive the new value, unless the application implements a dedicated, controlled dynamic configuration mechanism.

Do not put sensitive passwords or tokens into committed `.env` files. Use secrets or an appropriate secret manager; when a secret is rotated, ensure the new container receives the right secret version and the app has a reconnect mechanism.

### 6.2. Command and entrypoint

Command/entrypoint overrides are applied at create time. Editing Compose `command` or Dockerfile `ENTRYPOINT` does not change running processes. Rebuild the image if the entrypoint is inside the image, or recreate with the new command override if configuration lives in Compose/runtime.

### 6.3. Ports and networks

Port bindings and network settings are create/runtime configurations. If you change a host port, network membership, or static IP in Compose, let Compose recreate/reconfigure the container as supported by your version. Check `docker inspect` post-deploy to confirm actual ports/networks.

### 6.4. Mounted configuration files

With directory bind mounts, updated host files may become visible immediately inside the container. However, the application might cache configuration in memory and not re-read it. With single-file bind mounts, updating a file via atomic rename on the host can cause discrepancies because the mount holds a reference to the old inode depending on the filesystem/implementation. Always verify actual behavior.

Common strategies:

- Use versioned configuration and recreate containers to load the new version.
- Trigger a reload endpoint/signal if the app supports safe reloading.
- Use an orchestrator/config provider with a defined update and rollout mechanism.
- Keep sensitive configuration in a secret store, restricting read and logging permissions.

Never assume modifying a mounted file causes the app to update all settings automatically.

## 7. Recreating containers with Docker Compose

Compose reads YAML, resolves images/configurations, and compares them with existing container state. When applicable changes are detected, `docker compose up` can stop and recreate service containers.

### 7.1. Updating image and configuration

A common workflow:

```bash
docker compose config
docker compose pull api
docker compose up -d api
```

`docker compose config` validates and renders the Compose model after variable interpolation. `pull` fetches the declared image. `up -d` creates or updates containers according to the new model and preserves declared volumes for reuse.

If the service builds locally from a Dockerfile:

```bash
docker compose build api
docker compose up -d api
```

Compose can detect image/config changes and recreate containers. If you need to force recreation even when Compose detects no difference:

```bash
docker compose up -d --force-recreate api
```

### 7.2. Recreating only the service that changed

If only the API image changed, scope the operation:

```bash
docker compose up -d --no-deps api
```

`--no-deps` prevents Compose from starting/recreating declared dependencies for that service. Use this only when dependencies are already running and need no changes. If database or network dependencies also need updates, do not skip them.

### 7.3. Controlling recreation behavior

Useful options:

| Option | Meaning |
|---|---|
| `--force-recreate` | Force container recreation even if Compose detects no changes |
| `--no-recreate` | Do not recreate existing containers |
| `--no-deps` | Do not start/recreate dependencies of the specified service |
| `--pull always` | Always attempt to pull the image before running if the image reference permits |
| `--build` | Build images before creating/updating containers |
| `--renew-anon-volumes` | Create new volumes for anonymous volumes instead of reusing old ones |
| `--remove-orphans` | Remove containers belonging to the project that are no longer in the Compose model |

Check `docker compose up --help` for your version because flags and behavior vary across releases. `--renew-anon-volumes` can cause the app to lose sight of data in old anonymous volumes; use only when you understand which data must be preserved.

### 7.4. `restart` is not `recreate`

```bash
docker compose restart api
```

`restart` stops and starts the existing container again. It does not pull new images, apply new environment/ports/commands from Compose YAML, or change the image the container uses.

When you need to change an image or create-time configuration, use `docker compose up` to recreate according to the new model. When you only need to restart a process/container after an issue without changing its definition, `restart` is the appropriate operation.

## 8. Lifecycle before and after recreation

A recreation typically goes through these states:

1. Compose identifies services needing changes.
2. New images are pulled/built if needed.
3. Old containers are stopped within timeout/grace periods.
4. Old containers are replaced with new containers using the new configuration.
5. Volumes/networks are reattached or created per the Compose model.
6. New processes start and health checks begin.
7. Operators verify the service and traffic.

For a single service/replica, replacement can cause downtime because the old container must stop before or while the new container is created. Single-host Docker Compose does not automatically guarantee rolling updates or zero downtime merely from `up -d`.

If zero disruption is required, you need a multi-replica architecture with traffic routing and health-aware rollout mechanisms—for example, a reverse proxy/load balancer combined with a blue-green strategy or an orchestrator supporting rolling updates. You must also verify data and session compatibility across versions.

## 9. Preserving data during recreation

### 9.1. Separating application image and persistent data

Images contain code, runtime, and immutable files needed by the app. Persistent data should live outside the container writable layer.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.5.0
    volumes:
      - uploads:/app/uploads

  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  uploads:
  db-data:
```

When the API or database is recreated, Compose reattaches the named volumes. However, the data must be compatible with the new application/database version.

### 9.2. Backing up before risky changes

Before upgrading a database, changing schemas, or altering file formats:

- Identify volumes and external storage holding data.
- Select a backup method consistent with the app/database.
- Verify backups can be restored.
- Record the current image version and schema version.
- Determine whether migrations can roll back or only forward-fix.
- Plan compatibility between old and new versions.

Do not treat the mere existence of a volume as proof that data is recoverable. A backup is only valuable once the restore procedure has been tested.

### 9.3. Data and schema migrations

If a new version requires a new schema, migrations must be explicitly coordinated. Common strategies:

- Expand/contract: add compatible structures first, deploy new code, migrate data, and remove old structures in a later release.
- A one-off migration job that must finish successfully before the new API receives traffic.
- Backups/restores or snapshots before risky migrations.
- Maintaining the ability for old and new code to both read/write data during rollout if running multiple replicas.

Do not start multiple migration processes concurrently unless migrations are designed to be idempotent and lock-safe.

## 10. Health checks and readiness after recreation

A new container in the `Up` state is not guaranteed to be ready for traffic. Check:

- The main process has started and did not exit immediately.
- Health check transitions to `healthy` if the image defines `HEALTHCHECK`.
- Readiness endpoint returns a serving-ready status.
- Required dependencies are reachable.
- Logs show no configuration, migration, or authentication errors.
- Ports/networks/volumes match intended configuration.

Example:

```bash
docker compose ps
docker compose logs --tail=100 api
docker inspect <api-container> --format '{{json .State.Health}}'
```

If using a load balancer, route traffic only to ready instances. For slow-starting apps, set appropriate health check start periods and timeouts to avoid premature unhealthy marks.

## 11. Rolling back when a new image or config fails

Rollback requires the previous version's artifact and configuration. Before deploying, record:

- The current version's image digest or immutable tag.
- Deployed Compose file/config version.
- Appropriate secret/config version references.
- Schema/database version and compatibility plan.
- External dependency or network changes.

If the new release fails, restore the previous image/config version and recreate:

```bash
docker compose pull api
docker compose up -d api
```

These commands are only meaningful after reverting the Compose file to the previous image reference and configuration. If using digests, restore the exact digest recorded before deployment.

Do not just revert a tag to `latest` or `stable` if that tag may have been updated. Rolling back by specific digest ensures exact artifact identification.

### 11.1. Code rollback does not always roll back data

If the new release ran a breaking migration, reverting to the old image may fail against the new schema. Assess backward compatibility and data recovery before migrating. Some migrations cannot be safely reversed; in those cases, use a forward-fix or restore from a verified backup.

### 11.2. Retaining old images

Do not delete old images immediately after deploying. Retain artifacts per a retention policy long enough for rollback, investigation, and auditing. Registry retention must ensure deployed digests are not garbage-collected while still needed.

## 12. Low-disruption deployment strategies

### 12.1. Simple single-host recreate

For internal apps or labs, brief downtime may be acceptable:

```bash
docker compose pull api
docker compose up -d api
docker compose ps
```

This workflow is simple but does not guarantee zero downtime. Clients need appropriate retries and operators must verify the service after replacement.

### 12.2. Blue-green

Blue-green uses two instance groups:

- Blue: the version currently serving traffic.
- Green: the new version created and tested separately.

Once green is ready, the load balancer/proxy switches traffic to green. If an error occurs, switch back to blue. This requires sufficient resources to run both in parallel, and data must be compatible while both versions coexist.

### 12.3. Rolling update

Rolling updates replace replicas in batches. They require multiple replicas, health-aware traffic routing, limits on unavailable instances, and data compatibility. Local Docker Compose does not provide cluster scheduling and rolling update orchestration equivalent to an orchestration platform; do not treat `up -d` as a rolling update.

### 12.4. Reverse proxy and multiple independent containers

On one host, you can start a new container with a different internal name/port, test it, and update the reverse proxy to switch traffic. However, you must manage service discovery, volumes, sessions, connection draining, and old container cleanup after verification. Do not allow two versions to write concurrently if schemas/behaviors are incompatible.

## 13. Sample Docker Compose with stable image version and volume

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.5.0
    restart: unless-stopped
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - uploads:/app/uploads
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/live"]
      interval: 20s
      timeout: 3s
      retries: 3
      start_period: 30s

volumes:
  uploads:
```

When changing the image version or environment variables, update the Compose file and run:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

Compose replaces the container per the new model and reattaches the `uploads` named volume. Because upload data is not in the writable layer, it persists across recreation. Verify permissions and application compatibility with existing data.

The health check example uses `curl`, so the image must include this tool. If not, replace it with a packaged probe or an available endpoint/tool.

## 14. Commands to distinguish

| Command | Behavior | When to use |
|---|---|---|
| `docker restart CONTAINER` | Restarts the same existing container | Need to restart the process without changing image/config |
| `docker stop` + `docker start` | Stops and restarts the same container | Manual operations with existing configuration |
| `docker rm` + `docker run` | Deletes the old container and creates a new one | Changing image or create-time config via CLI |
| `docker compose restart SERVICE` | Restarts the existing service container | No need to apply a new image/Compose model |
| `docker compose up -d SERVICE` | Creates/updates the service per Compose model, recreating when needed | Changing image or service configuration |
| `docker compose up -d --force-recreate SERVICE` | Forces container replacement | Must ensure recreation even if Compose sees no diff |
| `docker compose down` | Stops/removes project containers and networks | Stopping the whole project; named volumes are kept by default |
| `docker compose down -v` | Removes project volumes in addition to containers/networks | Only when intentionally deleting volume data |

Do not use `restart` expecting to pick up a new image. Do not use `down -v` as a default deployment step because it can delete persistent data.

## 15. Controlled deployment workflow

A deployment checklist may include:

1. Confirm source revision, image digest, and release configuration.
2. Build/test the image or pull the CI-released artifact.
3. Inspect the Compose model with `docker compose config`.
4. Identify persistent data, backups, and needed migrations.
5. Record the current image/config version for rollback.
6. Check ports, networks, volumes, secrets, and resource settings of the new version.
7. Pull/build the new image.
8. Recreate the service per the chosen strategy.
9. Check processes, health, readiness, dependencies, and logs.
10. Check business requests and metrics after switching traffic.
11. Retain old image/config according to retention policy.
12. Roll back or forward-fix if verification conditions fail.

For stateful services, add backup/restore verification and migration compatibility steps. For multiple replicas, add traffic draining, batch rollouts, and unavailable instance controls.

## 16. Lab: changing image and configuration with Compose

Perform in a lab project using test images and test data.

### 16.1. Create the initial Compose file

```yaml
services:
  web:
    image: nginx:1.26-alpine
    environment:
      APP_RELEASE: v1
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - web-data:/usr/share/nginx/html

volumes:
  web-data:
```

Start it:

```bash
docker compose up -d
docker compose ps
docker compose exec web sh -c 'echo persistent-data > /usr/share/nginx/html/release.txt'
```

Record the container ID, image, and file contents in the named volume.

### 16.2. Change image/config

Edit the Compose file to the target lab image version and change `APP_RELEASE`:

```yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      APP_RELEASE: v2
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - web-data:/usr/share/nginx/html

volumes:
  web-data:
```

Validate the model and recreate:

```bash
docker compose config
docker compose pull web
docker compose up -d web
```

### 16.3. Verify the new container and remaining data

```bash
docker compose ps
docker compose exec web printenv APP_RELEASE
docker compose exec web cat /usr/share/nginx/html/release.txt
```

Confirm the new environment variable is `v2`, the container uses the new image, and `release.txt` in the named volume remains intact. Compare container IDs before/after to confirm the container was replaced.

### 16.4. Test rollback

Revert the Compose file to the initial image/config, then run `docker compose up -d web` to recreate. Confirm the environment reverts to `v1` and volume data remains intact.

### 16.5. Cleanup

```bash
docker compose down
```

This command preserves the `web-data` named volume. If this is only lab data and you want to delete it, verify the right project first before running:

```bash
docker compose down -v
```

## 17. Common errors when recreating

| Symptom | Possible cause | Resolution |
|---|---|---|
| Compose edited but container still uses old image | Only ran `restart`, didn't pull/build or run `up` to recreate | Pull/build image and run `docker compose up -d SERVICE` |
| Process environment unchanged | Environment is fixed at create time | Update Compose config and recreate the container |
| Files edited inside container disappear after deploy | Edits were in the writable layer | Move persistent data to named volume/bind mount or external storage |
| Recreate breaks database startup | Volume/data format incompatible with new image or wrong permissions | Check migrations, owner/mode, and database upgrade path |
| Uploads disappear | Uploads were in container filesystem or replaced anonymous volume | Use named volume/external object storage and verify mounts |
| Port conflict when creating new container | Host port held by another service | Check mappings/listeners and pick suitable port/bind |
| New container `Up` but not serving | App not ready, bad health check, or dependency failure | Check readiness, health, logs, and dependencies |
| Compose does not recreate as expected | Change not in fields Compose compares or image tag not pulled | Check config/image ID and use `--force-recreate` intentionally |
| `--force-recreate` causes downtime | Service has only one instance or lacks traffic switching | Use multiple replicas/proxy/orchestrator to minimize disruption |
| Rolled back image but app still errors | Schema/data changed in a backward-incompatible way | Design expand/contract migrations, backups, and data rollback plans |
| Volume deleted | Used `down -v` or removed volume | Restore from backup; avoid deleting volumes in normal deployments |

## 18. Operational principles

- Treat the image and container config as fixed inputs of a creation operation.
- Apply changes to Dockerfile/image, environment, command, ports, or security settings via a new-container creation workflow.
- Use immutable image tags or digests to identify artifacts accurately.
- Use `docker compose up` to apply the Compose model; distinguish it from `restart`.
- Only use `--force-recreate` when needed and understand its downtime impact.
- Place persistent data in named volumes, controlled bind mounts, or external storage.
- Do not store critical state in a container's writable layer.
- Back up and test restore capability before risky migrations.
- Verify health/readiness and real requests before marking a release successful.
- Keep previous image/config versions for rollback.
- Do not use `docker compose down -v` as a default deployment operation.
- If zero downtime is required, use multiple instances and proper routing/rollout mechanisms; do not assume single-host Compose provides rolling updates out of the box.

## 19. Conclusion

A running container is instantiated from the image and configuration present at create time. Editing a Dockerfile, changing an image tag, environment variable, command, or port mapping does not automatically update an existing container. When applying these changes, build/pull the image and recreate the container via Docker CLI or Compose.

Safe recreation requires separating application images from persistent data, preserving named volumes or external storage, verifying health/readiness, recording digests/config versions, and preparing rollbacks. With Compose, `up -d` applies the new model and recreates as needed; `restart` only restarts the old container. Recreating containers from controlled configurations keeps deployments repeatable, traceable, and reduces drift across environments.
