# Distinguishing `stop`, `restart`, `down`, and `rm` by Affected Resources

In the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a common operational question is: *“I just want to pause the application for a moment, restart it to troubleshoot an error, or remove containers to build a clean environment — which command should I use?”* Choosing the wrong command can disrupt the entire stack, cause confusion after configuration changes, or lose test data.

This lesson focuses on **`docker compose stop`, `restart`, `down`, and `rm`** according to the exact resource types they affect: containers, networks, named volumes, anonymous volumes, and images. The examples target development/integration-testing stacks with services, environment variables, healthchecks, and persistent data, while also highlighting consequences for secrets and configuration changes.

## 1. Quick Overview: Four Commands with Different Purposes

- **`docker compose stop`**: stops running containers of the selected services; **keeps the containers** so they can be turned back on with `start`.
- **`docker compose restart`**: stops and starts service containers again; **does not recreate containers to apply Compose changes**.
- **`docker compose down`**: stops and **removes containers along with Compose-managed networks** for the stack; keeps named volumes and images by default.
- **`docker compose rm`**: **removes stopped service containers**, typically used for one or a few services while keeping the rest of the networks/project; does not delete volumes by default.

One way to visualize the lifecycle:

```mermaid
flowchart LR
    A["Running container"] -->|"docker compose stop"| B["Stopped container"]
    B -->|"docker compose start"| A
    A -->|"docker compose restart"| A
    B -->|"docker compose rm"| C["No container left"]
    A -->|"docker compose down"| D["No container + project network removed"]
    B -->|"docker compose down"| D
    C -->|"docker compose up -d"| E["New container"]
    D -->|"docker compose up -d"| E
```

The diagram only illustrates **container and network** state. Volumes and images have separate lifecycles; `down` **does not delete named volumes** by default.

## 2. Matrix of Affected Resources

The table below assumes: running with the same project and the same `compose.yaml` file, no flags to delete volumes/images, existing service containers, Compose-created networks, and named volumes declared in the file.

| Resource/Behavior | `stop` | `restart` | `down` | `rm` |
|---|---|---|---|---|
| Process inside container | Stopped | Stopped then started again | Stopped | Only removes **stopped** containers by default; use `-s` to stop first |
| Existing container object | **Kept** in stopped state | **Kept** container, restarted | **Removed** stack containers | **Removed** selected service containers |
| Container ID | Unchanged | Unchanged during normal restart | Gone; subsequent `up` creates a new container | Gone for removed containers |
| Compose-created network | Kept | Kept | **Removed** managed networks, if no blocking endpoints remain | Kept |
| Named volume | Kept | Kept | **Kept by default** | **Kept by default** |
| Anonymous volume attached to container | Kept with container | Kept with container | Not deleted by default, but next `up` **does not auto-reattach** old anonymous volumes | Kept by default; `rm -v` can remove anonymous volumes attached to the container |
| Image | Kept | Kept | Kept by default | Kept |
| Newly edited configuration/env vars | Not applied to old container | **Not applied** to old container | Next `up` reads configuration again to create containers | Next `up` creates new containers per current configuration |
| Typical scope | Can specify individual services | Can specify individual services | Clean up stack/project | Can specify individual services |

**Important note on “keeping data”:** Data in **named volumes** exists independently of containers; data written only to a container's **writable layer** can be lost when the container is removed (`down` or `rm`). **Bind mounts** pointing to files/directories on the host are not automatically deleted from the host by these commands. Therefore, a service “with a volume” can still lose data written *outside* the mounted path.

### Cases with Additional Flags

| Command/Flag | Important Additional Impact |
|---|---|
| `docker compose down --volumes` (or `-v`) | Removes **named volumes declared in `volumes:`** of the project and anonymous volumes attached to removed containers; carries data loss risk. |
| `docker compose rm --volumes` (or `-v`) | Removes **anonymous volumes attached to the `rm`'d containers**; does not delete project named volumes by default. |
| `docker compose rm --stop` (or `-s`) | Stops running containers before removing them. |
| `docker compose rm --force` (or `-f`) | Skips the confirmation prompt when removing; **does not mean** automatically stopping containers. |
| `docker compose down --rmi local` | In addition to containers/networks, removes images without a custom tag according to the `local` option policy. |
| `docker compose down --rmi all` | Removes images used by services; they must be pulled/rebuilt on the next run. |
| `docker compose down --remove-orphans` | Also removes containers in the same project whose services are no longer in the active configuration. |

Volumes or networks declared with `external: true` are external to the project: **Compose does not remove them with `down --volumes`**. Even so, application data must still have proper backup plans and access permissions.

## 3. Sample Stack: Nginx and Redis with Persistent Data

To test each command, create a dedicated directory, such as `lifecycle-lab`, with a `compose.yaml` file:

```yaml
name: lifecycle-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data:
```

Key characteristics:

- `web` exposes Nginx at `http://localhost:8096`, on host loopback only.
- `cache` is Redis, with no ports published to the host; `web` and `cache` can resolve service names on the Compose-created **default network**. Nginx in this example only illustrates an independent service and **does not automatically use Redis**.
- `command: ["redis-server", "--appendonly", "yes"]` enables Redis AOF persistence to save data to `/data`.
- `cache_data` is a **named volume**, allowing Redis to reuse data after containers are removed/recreated.
- `healthcheck` invokes `redis-cli ping`; a `healthy` result signals Redis responds, **not guaranteeing the entire business flow is ready**.

Open a terminal in the exact directory containing `compose.yaml` and run:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
```

If the configuration is valid and images pull cleanly, `web` and `cache` will run. To create a value that should persist across container stops/removals:

```bash
docker compose exec cache redis-cli SET lesson:marker retained
docker compose exec cache redis-cli GET lesson:marker
```

The expected `GET` output is `"retained"`. The Redis commands execute inside the `cache` container. For the following steps, **do not use `down -v`** while you still want to keep this data.

## 4. `docker compose stop`: Stop While Keeping Containers

### Syntax

```bash
docker compose stop
docker compose stop web
```

Omitting service names makes Compose stop the project's services within command scope. Passing `web` stops only Nginx; Redis keeps running.

Practice:

```bash
docker compose stop web
docker compose ps --all
docker compose start web
docker compose ps
```

After `stop web`, the `web` container transitions to `stopped`/`exited`; port 8096 is no longer served by Nginx. **The container still exists**, so `start web` can run it again, retaining the configuration created earlier.

#### What Remains After `stop`?

- Containers and their current configuration: **kept**.
- Compose networks and associated endpoints: network resources **kept**; no need to recreate the whole stack.
- Named volume `cache_data`: **kept**.
- Nginx/Redis images: **kept**.
- Compose files, `.env` files, source secret files, and host bind-mount directories: not deleted by Compose.

`stop` sends a process termination request following the container stop mechanism; Docker waits for a grace period before forcing termination if the process does not exit. For databases or workers with active jobs, account for the possibility of stopping before flushing data or finishing jobs. You can configure an appropriate wait time via the service's `stop_grace_period` and supported CLI timeout options.

**When to use:** temporarily pausing a component for diagnostics or resource savings when you plan to start the exact same old container again.

## 5. `docker compose restart`: Restart Existing Containers

### Syntax

```bash
docker compose restart
docker compose restart cache
```

`restart` stops and restarts container processes. Container state is refreshed, but **there is no step to replace containers per new Compose configuration**. This is a critical difference from `docker compose up -d`.

Try with Redis:

```bash
docker compose ps -q cache
docker compose restart cache
docker compose ps -q cache
docker compose exec cache redis-cli GET lesson:marker
```

Both `docker compose ps -q cache` calls usually return **the same container ID**, because the operation only restarts the existing container. The `lesson:marker` value is still preserved.

### Why Doesn't `restart` Apply Environment Changes?

Suppose a service was originally created with `environment: MODE=development`, and later you change the Compose file to `MODE=testing`. Running:

```bash
docker compose restart
```

will **not refresh** the environment of the already-created container. Docker restarts the container with its old container configuration. To have Compose reconcile and recreate services when needed, use:

```bash
docker compose config --quiet
docker compose up -d
```

Similarly, if you edit `ports`, mounts, `image`, or `command`, **`restart` is not the command to apply the new configuration**. `docker compose up -d` can recreate containers when changes are detected; `--force-recreate` is the option when you want to force recreation even without detected differences.

### `restart` Is Not Equivalent to a Restart Policy

- **`docker compose restart`** is a CLI operation you invoke manually.
- **`restart: unless-stopped`**, `on-failure`, etc. in service configuration are **Docker Engine restart policies** under corresponding conditions.

Restart policies do not replace healthcheck conditions, business monitoring, or retry mechanisms when dependencies disconnect.

**When to use:** a process needs a restart for temporary recovery or to reload data the app reads at startup itself, and **no** container configuration change is needed.

## 6. `docker compose down`: Tear Down the Entire Stack and Networks

### Syntax

```bash
docker compose down
```

`down` stops and **removes service containers in the project** and **removes Compose-created networks for the project** (if removable). Named volumes are kept by default; images are also kept. Do not equate `down` with “wipe everything”.

Practice preserving data:

```bash
docker compose down
docker compose ps --all
docker volume ls
docker compose up -d
docker compose exec cache redis-cli GET lesson:marker
```

After `down`, `docker compose ps --all` no longer lists the two removed containers. `docker volume ls` still shows the project's named volume, typically named something like `lifecycle-lab_cache_data`. When running `up -d` again, Compose creates new containers and networks while reusing the volume; the Redis value is still `"retained"`.

**Note on networks outside the project:** `down` does not remove networks declared `external: true`. If a Compose-managed network still has external containers connected, Docker may be unable to remove the network until those endpoints are detached.

### The `--volumes` Flag Significantly Changes the Outcome

```bash
docker compose down --volumes
```

This flag requests deletion of **declared named volumes** under `volumes:` and **anonymous volumes attached to containers**. In this example, `cache_data` is deleted, so Redis no longer has the `lesson:marker` data when a new volume is created.

Therefore, **only run `down --volumes` when you accept deleting the data**, such as wanting to reset a test environment from scratch. For databases, the volume may hold data, transaction logs, migrations, and integration test state.

### The `--remove-orphans` Flag

If you previously removed or renamed a service in `compose.yaml` while the old service's container still belongs to the same project, an **orphan container** may appear. Once you verify that the service is no longer needed, use:

```bash
docker compose down --remove-orphans
```

Plain `down` focuses on services currently remaining in the configuration; `--remove-orphans` extends scope to containers belonging to the project whose services are no longer declared. Verify the exact project name and `-f`/profile flags before cleaning up.

**When to use:** finishing a dev/test stack and needing to tear down containers and networks for a clean rebuild. If data must be kept, do not add `--volumes`.

## 7. `docker compose rm`: Selectively Remove Stopped Containers

### Syntax and Conditions

```bash
docker compose rm web
docker compose rm -f web
docker compose rm -s -f web
```

- **`rm web`**: removes **stopped** containers of the `web` service; may prompt for confirmation.
- **`rm -f web`**: skips the confirmation prompt. `-f` here means `--force` for confirmation, **not** automatically stopping containers.
- **`rm -s -f web`**: requests **stopping if needed** before removal and skips confirmation.

`rm` does not remove Compose networks the way `down` does; it does not remove images and **keeps named volumes** by default. When you only want to replace a single service's container, `rm` has a narrower scope than `down`.

Safe practice:

```bash
docker compose stop web
docker compose rm -f web
docker compose ps --all
docker compose up -d web
docker compose ps --all
```

During this process, `cache` can keep running and using `cache_data`. After `rm web`, the `web` container is gone, while the default network is maintained; `up -d web` creates a new container for the `web` service.

### Does `rm -v` Delete `cache_data`'s Data?

`docker compose rm -v` only requests cleaning up **anonymous volumes attached to the removed container**. The declared named volume `cache_data` in this example **is not deleted merely because of `rm -v`**. However, data placed in the removed container's writable layer will be lost; therefore, you still need to know exactly where the application writes its data.

**When to use:** removing stopped containers of a single service, clearing out unneeded old containers, or preparing for `up` to create a fresh container without tearing down the entire project.

## 8. When to Use `up`, `start`, `stop`, `restart`, `down`, or `rm`?

Although the focus is on four commands, `up` and `start` complete the lifecycle picture:

| You Want To | Usually Suitable Command | Why? |
|---|---|---|
| Pause all services, keep containers | `docker compose stop` | Can `start` them back up later. |
| Pause only `web`, keep `cache` running | `docker compose stop web` | Affects only the selected service. |
| Start stopped containers keeping old config | `docker compose start` | Starts already-created containers without creating new ones. |
| Restart a process to try fixing an error | `docker compose restart cache` | Restarts within the same container; does not re-read config to recreate. |
| Apply edited image/ports/environment in Compose | `docker compose up -d` | Reconciles and recreates containers when needed. |
| Remove a stopped service container to recreate later | `docker compose rm -f web` | Does not tear down networks or other services. |
| Stop and tear down a dev/test stack, keep named volume data | `docker compose down` | Removes managed containers/networks, keeps volumes by default. |
| Reset stack **and disposable data** | `docker compose down --volumes` | Also removes volumes within managed scope. |

In practice, **restarting through errors** may only treat symptoms. If a service is unhealthy, use `docker compose logs`, `docker compose ps --all`, and inspect environment variables, volume permissions, dependency order, and application bugs instead of calling `restart` repeatedly.

## 9. Practical Consequences for Environment, Healthchecks, Secrets, and CI

### 9.1. Environment Variables and Secrets

If `.env` or `environment` declarations change after a container is created, `stop`/`start`/`restart` will not reload that container configuration. Only `up -d` has the opportunity to replace the container to apply changes. For file-based secrets in Compose, content update behavior depends on how the mount is set up and how the application reads the file; **do not assume `restart` updates every secret**—verify the secret mechanism and follow an appropriate rotation procedure.

`down` or `rm` does not delete `.env` files or source secret files on the host; however, newly created containers afterward can receive updated configs/secrets. Avoid printing passwords into logs, command lines, and shared outputs during testing.

### 9.2. Healthchecks and Service Dependencies

`restart` only affects the target container. If `web` depends on a database/cache, **restarting the database does not guarantee `web` keeps its connection sessions**. Applications need retry/backoff logic. Healthchecks help evaluate container status; however, a `healthy` status does not prove all business functionality works properly.

When running `down` then `up`, containers are created anew and may be assigned different IP addresses on the Compose network. Other services should connect via **service DNS names** (e.g., `cache`) instead of hard-coding container IPs.

### 9.3. CI and Reproducible Integration Testing

A typical CI workflow:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps --all
# Run the project's integration test suite here.
docker compose down
```

For real CI, ensure the cleanup step executes even when tests fail, choose a unique project name when multiple jobs run concurrently, and handle orphans intentionally if service definitions change. Only add `down --volumes` when the test environment is allowed to discard data. If using `up -d` to test services with healthchecks, wait for appropriate readiness conditions before running tests, rather than relying solely on `up` returning the prompt.

## 10. Self-Check Questions and Exercises

**Exercise 1 — Identify Resources:** With the `web + cache` stack running, fill in “keep”, “stop”, or “remove” for containers, networks, and volumes after each command: `stop`, `restart`, `down`, `rm`. Cross-check with the matrix in Section 2.

**Exercise 2 — Check Container ID:** Run `docker compose ps -q cache`, `docker compose restart cache`, and `docker compose ps -q cache` again. Why does the container ID usually stay unchanged? Next, compare with `docker compose down`, `docker compose up -d`, and check the new ID.

**Exercise 3 — Preserve Data:** Set the Redis key `lesson:marker`; check it after `stop/start`, `restart`, and `down/up`. Explain the role of `cache_data` and why you should not run `down --volumes` while wanting to keep the key.

**Exercise 4 — Selective Removal:** Run `docker compose stop web`, `docker compose rm -f web`, and then `docker compose up -d web`. Verify `cache` is still running and Redis data is unchanged. How does this differ from `down`?

**Exercise 5 — Port Change Having No Effect:** Change `web`'s host port in `compose.yaml` from `8096` to `8097`. Run `docker compose restart web` and observe the port; then run `docker compose up -d web`. Explain why only the latter command applies the change. Verify with `docker compose ps` and access the corresponding loopback address.

After the lab, to keep data without keeping containers running:

```bash
docker compose down
```

Only when you are certain you want to completely delete the example's data should you use `docker compose down --volumes`.

## 11. Key Takeaways

- **`stop`** stops containers while keeping containers, networks, volumes, and images.
- **`restart`** restarts existing containers; **does not apply** newly edited images, ports, or environment variables in Compose.
- **`down`** stops and removes Compose-managed containers/networks; **keeps named volumes by default**, whereas **`down --volumes` can delete data**.
- **`rm`** selectively removes stopped service containers; `-s` stops first, `-f` skips confirmation, and `-v` applies to anonymous volumes.
- **`up -d`** is the choice to reconcile configuration and create/recreate containers when needed. Always distinguish data in the writable layer, named/anonymous volumes, bind mounts, and external resources before removing any container.
