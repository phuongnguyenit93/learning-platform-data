# Understanding When `docker compose up` Recreates Containers Due to Configuration or Image Changes

## Lesson Objectives

After this lesson, you will be able to:

- Describe how `docker compose up` decides to **create a new container**, **start a stopped container**, **keep a running container unchanged**, or **stop and recreate a container**.
- Distinguish changes to **service configuration** from changes to an **image** and changes to **mounted file contents**.
- Explain the roles of `--build`, `--pull`, `--no-recreate`, `--force-recreate`, `--no-deps`, and `--renew-anon-volumes` in controlling the lifecycle.
- Distinguish `up`, `start`, `restart`, `stop`, and `down`; understand the risk of using `restart` after modifying environment variables.
- Verify using container IDs, environment variables, images, and named volumes that container recreation occurs as expected while persistent data remains intact.

This lesson belongs to the **CLI and Lifecycle** chapter in the **DEVOPS_DOCKER_COMPOSE** module. The module aims at declaring and operating multi-container applications using services, networks, volumes, environment variables, and healthchecks; building reproducible development/testing stacks; and managing dependencies, secrets, persistent data, and runtime issues. Understanding `up`'s behavior accurately is foundational for updating services without accidentally losing data or running an outdated configuration.

## 1. `up` Is Not Just “Turn On Containers”

The command:

```bash
docker compose up -d
```

asks Compose to **bring the project to the desired state** according to the current configuration model. Compose inspects each service's existing containers, the resolved service configuration, and the corresponding image to decide what action to take.

| State Before Command | Config/Image Change Detected by Compose? | `up -d` Behavior |
| --- | --- | --- |
| No container exists for service | N/A | **Creates** a new container and starts it. |
| Container is running | No | Typically **keeps the existing running container**; does not recreate merely because `up` was called again. |
| Container exists but is stopped | No | **Starts the existing container** without needing recreation. |
| Container is running or stopped | **Yes** | **Stops and recreates** the container to apply the new config/image, then starts it. |
| Container was removed by `down`/`rm` | N/A | **Creates a new one** on the next `up` since the old container is gone. |

The rule in Docker's documentation: if a service's configuration or image changes after its container was created, `docker compose up` picks up those changes by stopping and recreating the container while **preserving mounted volumes**. Two controlling flags are `--no-recreate` (do not recreate existing containers) and `--force-recreate` (force recreation even when config/image has not changed).

**Recreation differs from restart.** When recreating, the old container is replaced by a new container with a **new container ID**; when restarting an existing container, the container ID stays the same. The new container still belongs to the same service and Compose project as long as project identifiers remain unchanged.

### 1.1. Foreground and Background Modes

By default, `docker compose up` attaches the terminal to the log stream. When you interrupt the foreground command with Ctrl+C, Compose stops the containers from that `up` session. Add `-d` / `--detach` to run in the background and return control to the terminal:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50
```

In this hands-on lab, use `-d` to easily observe container IDs before and after each update.

## 2. Which Changes Does Compose Evaluate?

There are two main categories of triggers:

1. **The service configuration model changed** compared to when the container was created.
2. **The service's image changed** compared to the image used to create the old container.

Compose evaluates the **resolved configuration model** after reading files, applying overrides, interpolating variables, and processing related options. It does not merely look at YAML file modification timestamps.

### 2.1. Examples of Configuration Changes That Can Lead to Recreation

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: info
    ports:
      - "8080:8080"
```

If you later edit it to:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: debug
    ports:
      - "8081:8080"
```

then the `LOG_LEVEL` environment variable and the port mapping changed in the service configuration. Running `docker compose up -d` normally updates by **recreating the `api` container**, provided it already exists and the current Compose version detects the difference.

Service configuration changes that commonly affect the lifecycle:

- `environment` after interpolation, `command`, `entrypoint`, `user`, or `working_dir`.
- `ports`, `networks`, `volumes`, and mount points, if they alter how the container is created.
- `healthcheck`, `restart`, resource limits, or other runtime configurations.
- `image`/`build` and the resulting selected image of the service.
- Changes in override files or interpolated values that make the **merged service configuration** differ.

The `example/api:1.0` example is solely for illustrating structure; it is not an available runnable image. The lab in Section 8 uses an official image.

### 2.2. Changes That Usually Do **Not** Automatically Make `up` Recreate Containers

| What Did You Just Change? | Does It Alter the Config/Image `up` Compares? | What Should You Do If the App Must Pick Up the Change? |
| --- | --- | --- |
| Added comments or changed whitespace in YAML without altering the parsed model | Usually **no** | No recreation needed solely for file formatting changes. |
| Edited source code in a **bind mount** directory, keeping the mount declaration unchanged | Not necessarily | Check the app's reload/watch mechanism; may need a process restart or rebuild. |
| Edited contents of a host config file that is bind-mounted, without changing the mount path | Not necessarily | Check the file inside the container and the app's reload mechanism; don't assume Compose watches file contents. |
| A new image was pushed to the same tag on a **remote registry**, while the local image hasn't changed | Cannot rely solely on the remote tag changing | Pull the appropriate image then run `up` to apply the new local version. |
| Build context source code changed, but you didn't rebuild the image | Not guaranteed | Use `up --build`, or `build` then `up` per workflow. |
| Container is `unhealthy` while config/image did not change | Healthcheck status does not equate to a config/image change | Investigate logs, healthcheck, and restart policy; `up` is not a universal self-healing mechanism. |

**Distinguish “edited file” from “changed container model”:** changing a value in `.env` can cause `environment` or `image` to interpolate to a new value, leading to recreation; however, changing a variable in `.env` that is **not referenced** in service configuration does not automatically change the container.

When using `env_file`, behavior depends on the processed Compose model. To be certain, run `docker compose config`/`config --quiet` and inspect the specific configuration; do not rely solely on a newer modification timestamp on a variable file.

## 3. When an Image Changes, What Does `up` Do?

An image is the source filesystem and metadata to **create** a container. Once a container has been created, replacing the local image does not automatically update that existing container's filesystem. Compose must create a new container from the new image.

### 3.1. Case 1 — Directly Changing the Tag in YAML

Initially:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "100000"]
```

Later edited to:

```yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "100000"]
```

Compose sees that the service model uses a different tag. Once `alpine:3.21` is available locally or pulled as appropriate, `docker compose up -d` recreates the container to run from the selected image.

### 3.2. Case 2 — Keeping the Same Tag, While the Registry Updated the Tag's Contents

Suppose the configuration keeps:

```yaml
services:
  worker:
    image: registry.example.com/team/worker:stable
```

The team just pushed a new image to the registry under the same `stable` tag. Merely updating the registry **does not mean the running container automatically changes**. If Compose still uses the old local image, `up` may not detect a new image.

Proactive update workflow:

```bash
docker compose pull worker
docker compose up -d worker
```

Or instruct Compose to pull before running:

```bash
docker compose up -d --pull always worker
```

If pulling retrieves an image different from the one used to create the container, `up` normally recreates the corresponding container. If the actual digest/image ID did not change, there is no reason to recreate **merely because** `pull` ran.

**Note:** tags are mutable labels; for releases requiring strict reproducibility and traceability, prefer immutable tags or pin images by verified digests. Do not use `--force-recreate` as a substitute for pulling if the goal is to obtain a new image from the registry.

### 3.3. Case 3 — Image Built from Source Code

Example:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: local/api:dev
```

Editing source code, the Dockerfile, or dependencies can produce a **newly built image** distinct from the old image; however, changing source **does not guarantee** that `up -d` without building will automatically detect every content change in the build context.

To proactively build before updating:

```bash
docker compose up -d --build api
```

Or split into two steps for clearer visibility:

```bash
docker compose build api
docker compose up -d api
```

`--build` requests building images before starting; caching may still reuse layers when inputs have not changed. If the resulting image did not change, running `--build` alone does not guarantee a new container will be created; to recreate even when config/image are identical, use `--force-recreate` when warranted.

**DevOps implication:** in CI, record the released image tag or digest, perform proactive builds/pulls, and then run `up`. Avoid operating on the assumption that a familiar tag name always contains the latest code.

## 4. Distinguishing Similar Lifecycle Commands

| Command | Primary Behavior | Container ID | Applies New Config/Image? | Typical Impact on Data |
| --- | --- | --- | --- | --- |
| `docker compose up -d` | Creates/starts, or recreates when changes are detected | Preserved or changed depending on state | **Yes**, when updates are detected and not blocked | Preserves mounted volumes on recreation. |
| `docker compose start` | Starts **existing** stopped service containers | Unchanged | **Does not** recreate merely due to new config | Preserves mounts created for the old container. |
| `docker compose stop` | Stops containers without removing them | Unchanged | No | Data in volumes remains. |
| `docker compose restart` | Restarts service containers | Unchanged | **Does not** apply new YAML config changes such as env vars | Container reuses its creation-time config. |
| `docker compose down` | Stops and removes containers and project-managed networks | Containers removed | Next `up` creates new containers | Named volumes **are not deleted by default**; `down -v` can delete them. |

**Common mistake:** editing `environment: APP_MODE: new` in YAML, then running:

```bash
docker compose restart api
```

The service may restart successfully yet still run with the **old** environment variable, because environment settings are attached when the container is created. Docker documentation explicitly states that `restart` does not apply Compose configuration edits made after container creation.

Appropriate way to apply the change:

```bash
docker compose up -d api
```

The evidence to observe is that **the container ID changes** after the service model changes, along with the new environment variable inside the container.

## 5. Important Flags of `docker compose up`

| Option | Effect | When to Use |
| --- | --- | --- |
| `-d` / `--detach` | Runs in background without keeping terminal attached to logs | Running dev/test stacks and checking status afterward. |
| `--build` | Builds images before starting containers | Code, Dockerfile, or dependencies of a service with `build` changed. |
| `--pull always` | Attempts to pull images before running | Wanting to proactively check and fetch images from the registry. |
| `--pull missing` | Pulls when image is missing per requested policy | Wanting to avoid unnecessary pulls; not for refreshing remote tags. |
| `--pull never` | Does not pull before running | Offline environments or pre-staged images, assuming needed images exist. |
| `--no-recreate` | Keeps existing containers even if config/image is newer | Temporarily preserving old runtime state for investigation; do not use if changes must apply. |
| `--force-recreate` | Forces container replacement even when config/image did not change | Intentional recreation needed, e.g., checking container-state issues. |
| `--no-deps` | Does not start linked dependency services when targeting a single service | Narrow-scope updates; only when dependencies are already ready or unneeded. |
| `--always-recreate-deps` | Recreates dependent containers per Compose rules | When dependencies must also be refreshed; cannot combine with `--no-recreate`. |
| `-V` / `--renew-anon-volumes` | Recreates anonymous volumes instead of reusing from previous containers | When intentionally resetting anonymous volume data; distinct from named volumes. |
| `--wait` | Waits for services to reach running/healthy per healthcheck availability | Waiting for stack readiness before running integration tests. |

These flags are documented in [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/). Additional flags depend on the Compose CLI version: check `docker compose up --help` on your actual machine.

### 5.1. Commonly Misused Flags

**`--no-recreate` does not mean “skip if errors occur”.** It keeps existing containers, which can leave applications running with **old** images, environment variables, or ports. This flag does not prevent Compose from creating containers for services that **do not yet exist**.

**`--force-recreate` does not pull new images.** If the local image is still old, the new container may still run the same old image. To update from a registry, pull/build properly first.

**`--force-recreate` and `--no-recreate` cannot be combined**, because their purposes are opposite.

**`--no-deps` can leave the stack unready.** When updating only the API, PostgreSQL or Redis dependencies might still be stopped or unhealthy. Use only when you understand `depends_on` relationships and have verified dependent services.

**`--renew-anon-volumes` does not equate to deleting named volumes.** For PostgreSQL and data requiring persistence, verify the exact volume type before picking data-related flags.

## 6. What Happens to Data During Recreation?

**Containers and volumes have separate lifecycles.** When Compose stops and recreates a container to update configuration/image, it attempts to preserve mounted volumes. This is why a database service can have its container replaced while data remains intact.

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

- `db_data` is a Docker-managed **named volume**; it mounts onto PostgreSQL's data directory.
- If you change `healthcheck`, an environment variable, or the image, Compose can recreate the `db` container while still mounting the same `db_data`.
- The secret file lives outside the container lifecycle and is mounted when the new container is created; editing the source file **does not automatically update** the user password inside an already-initialized database.
- `docker compose down` does not delete named volumes by default; `docker compose down -v` can delete data. Do not use `down -v` to “update configuration” in environments with important data.

**Note on database version upgrades:** keeping data in a volume **does not guarantee** a newer database image version can read the old data format. Upgrading a PostgreSQL major version requires compatibility checks, backups, and a dedicated migration procedure. Compose's ability to recreate containers does not replace data upgrade work.

**Note on changing mounts:** if you rename a volume or change a mount path in YAML, the new container may mount a different location. Old data remains in the old volume, but the application looking at the new path may treat data as missing. Inspect `docker compose config` before and after editing.

## 7. Observe with Real Data Instead of Guessing

To know whether an `up` invocation performed recreation, observe **container identifiers before and after**.

### 7.1. Basic Inspection Commands

Inside the right project and working directory:

```bash
docker compose ps
docker compose ps -q api
docker compose images
docker compose logs --tail=50 api
```

- `docker compose ps -q api` prints the container ID of the `api` service if the container exists. Record the ID before and after `up` to compare.
- `docker compose images` helps match which images are used by project containers.
- `docker compose logs` lets you see whether the app restarted or encountered runtime errors.
- For deeper state, run `docker inspect` on the exact container ID to inspect `.Created`, `.State`, and image ID; be careful to avoid exposing sensitive environment data in logs.

### 7.2. Interpretation Table

| Observation | Reasonable Interpretation |
| --- | --- |
| ID before and after `up` is **identical**, container remains running | Compose reused the container; no recreation occurred on that service. |
| ID after `up` is **different** | A new container replaced or was created; check logs and recent commands to confirm why. |
| ID stays identical after `restart` | This was a restart of the old container; does not prove new config was applied. |
| New ID even though env/image values didn't change | May be due to `--force-recreate`, prior container removal, or another lifecycle trigger. |
| ID changed, files in named volume still exist | Recreation occurred and data was preserved via the volume. |

**Do not draw conclusions from container name alone.** Compose typically names containers like `<project>-<service>-1` and can reuse that name upon recreation; a new container ID is much easier to verify as evidence. A project with multiple replicas can have multiple IDs, so the lab below uses a single replica to avoid confusion.

## 8. Step-by-Step Lab: Proving When `up` Recreates

### 8.1. Preparation

Prerequisites: Docker CLI with the Compose plugin, running Docker Engine, and ability to pull the Alpine image from the registry if not cached locally. Practice in a **dedicated directory** `compose-recreate-lab`, targeting only a test Docker context.

Create `compose.yaml`:

```yaml
name: recreate-lab

services:
  worker:
    image: alpine:3.20
    command: ["sleep", "100000"]
    environment:
      DEMO_MODE: first
    volumes:
      - worker_data:/data

volumes:
  worker_data:
```

Explanation:

- `worker` is an Alpine container running `sleep` long enough to observe.
- `DEMO_MODE` is an environment variable used to verify actual runtime configuration inside the container.
- `worker_data` is a named volume at `/data`; the lab creates a marker file to confirm data survives recreation.
- `name: recreate-lab` keeps the project name recognizable in the lab environment. If your Docker context points to another host, do not proceed before verifying.

Initial checks:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Expect `config --services` to output `worker`.

### 8.2. First Run: Compose Creates the Container

```bash
docker compose up -d
docker compose ps
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Record the container ID as **ID-A**. The environment variable returns `first`.

Create a data marker in the named volume:

```bash
docker compose exec worker touch /data/marker.txt
docker compose exec worker ls -l /data/marker.txt
```

No ports or extra databases are needed for this example.

### 8.3. Second Run, No Edits: Container Is Reused

Run again:

```bash
docker compose up -d
docker compose ps -q worker
```

Record the new ID and compare with **ID-A**. Under normal conditions, the ID is still **ID-A**: there are no configuration or image changes and the container is running, so `up` does not need to recreate.

If the ID unexpectedly changed, check whether you are in the right project/context, whether input files changed, and whether another task removed/recreated the container.

### 8.4. Change Environment Variable: `up` Creates a New Container

Edit just one value in `compose.yaml`:

```yaml
environment:
  DEMO_MODE: second
```

Leave all other lines unchanged. Validate then run:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
docker compose exec worker ls -l /data/marker.txt
```

Expected:

1. The ID changes from **ID-A**; call it **ID-B**.
2. `DEMO_MODE` returns `second`.
3. `/data/marker.txt` still exists.

This is clear evidence of **recreation due to configuration change** and **named volume preservation**. Note that the old container is gone, while the `worker_data` volume persists and is attached to the new container.

### 8.5. Using `restart` After Editing YAML: New Config Not Applied

Edit `compose.yaml` again:

```yaml
environment:
  DEMO_MODE: third
```

This time **do not call `up` yet**. Try:

```bash
docker compose restart worker
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Expected: the ID is still **ID-B**, and the variable is still `second` even though YAML says `third`. `restart` only restarts the container already created with the old configuration.

To apply the new value:

```bash
docker compose up -d
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Expected: a new **ID-C** distinct from ID-B appears, and `DEMO_MODE` becomes `third`.

### 8.6. Change Image: `up` Creates Container from New Image

Keep `DEMO_MODE: third` and change:

```yaml
image: alpine:3.21
```

Execute:

```bash
docker compose config --quiet
docker compose up -d --pull always
docker compose ps -q worker
docker compose exec worker cat /etc/alpine-release
docker compose exec worker ls -l /data/marker.txt
```

Expected:

- The ID changes again; call it **ID-D**.
- `/etc/alpine-release` reflects the Alpine 3.21 release of the new image.
- `/data/marker.txt` still exists inside the named volume.

`--pull always` proactively fetches the declared tag. It may require network/registry access and take time to download the image. This lab illustrates how image updates work; in real systems, always verify application compatibility before changing versions.

### 8.7. Try `--force-recreate` with No Changes

Keep the YAML and image unchanged after step 8.6:

```bash
docker compose up -d --force-recreate
docker compose ps -q worker
docker compose exec worker ls -l /data/marker.txt
```

Expected: another new container ID, even though neither configuration nor image changed. The marker file remains because the volume is preserved. This verifies that `--force-recreate` **forces** recreation rather than waiting for Compose to detect a change.

### 8.8. Try Controlled `--no-recreate` (Optional)

Change `DEMO_MODE` to `fourth` while keeping Alpine 3.21. Run:

```bash
docker compose up -d --no-recreate
docker compose exec worker printenv DEMO_MODE
```

Expected: the value inside the container is still `third`. `--no-recreate` preserved the existing container despite YAML differing. To apply the current configuration:

```bash
docker compose up -d
docker compose exec worker printenv DEMO_MODE
```

Now the new value is `fourth` and the container ID changes again. **Do not use `--no-recreate` when verifying that an update has been deployed.**

### 8.9. Clean Up the Lab, Keeping Data for Further Observation

```bash
docker compose down
```

The lab project's container and network are removed, while the named volume `worker_data` is kept by default. When running `docker compose up -d` again, a new container will be **created** even with no YAML edits because `down` removed the old container; the marker file in the volume remains readable:

```bash
docker compose up -d
docker compose exec worker ls -l /data/marker.txt
docker compose down
```

If you want to **intentionally delete test data** after the exercise, verify the exact project/context before running volume cleanup. `docker compose down -v` can unrecoverably delete data in the project's named volumes; never apply that habit to real databases.

## 9. Real-World Scenario with Multiple Services

Consider a stack with an API, a PostgreSQL database, and Redis:

```yaml
services:
  api:
    build: ./api
    environment:
      DATABASE_HOST: db
      REDIS_HOST: redis
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10

  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In a test environment, this configuration requires an actual secret file at the specified path, Docker Engine running Linux containers, and source code with a Dockerfile inside `./api`. This is a model example, not a pre-supplied API application in this lesson.

Suppose only the API code changed:

```bash
docker compose up -d --build api
```

Compose builds the API image first, then updates the `api` service if the resulting image differs. Dependencies can be managed per `depends_on` relationships and current states. If the goal is to update **only** the API while the database and Redis are running stably, you can consider `--no-deps`:

```bash
docker compose up -d --build --no-deps api
```

`--no-deps` is not a fix for an unhealthy database; use it when there is a clear reason to leave dependencies out of command scope. If you also edited the database or Redis configuration, follow appropriate update and data-compatibility procedures.

When changing healthchecks or `depends_on`, inspect `docker compose config` and observe `docker compose ps` after `up`. `depends_on.condition: service_healthy` waits for health conditions **when starting dependencies**; it does not replace application retry/reconnect logic if the database loses connection later.

## 10. Safe Update Workflow for Dev and CI

A pipeline can apply the same logic, provided it keeps the same file set, project, and daemon across steps:

1. **Identify scope:** Docker context, project name, `-f` file set, target services to update, and related volumes.
2. **Validate configuration:** run `docker compose ... config --quiet` with the target environment's exact variables and overrides.
3. **Prepare images:** proactively `pull` images from the registry or `build` images from source. Record the selected tag/digest.
4. **Apply:** run `docker compose ... up -d`, adding `--build` or `--pull` as appropriate. Only use `--force-recreate` if you want to replace containers regardless of detected changes.
5. **Verify:** compare service IDs, image versions, expected config variables, `healthy` statuses, logs, and integration tests.
6. **Data:** preserve named volumes, follow backup/migration workflows before upgrading databases; do not put `down -v` into routine update jobs.

Example in a CI environment with an override file:

```bash
docker context show
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci config --quiet
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci up -d --build
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci ps
```

Filenames and project names are illustrative. `compose.ci.yaml` must actually exist. If CI runs multiple jobs concurrently on the same daemon, project names/ports/volumes must be isolated; if CI uses a remote context, confirm it is the intended test daemon.

**Limitation note:** Compose helps recreate containers, but it does not automatically provide **zero downtime**, safe rollback, database migrations, or service readiness. If a service is recreated and is the sole replica, connections can drop. Design appropriate healthchecks, retries, and rollout strategies.

## 11. Troubleshooting and Diagnostics

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Edited `compose.yaml` but `up` did not recreate | Only changed comments/formatting; edited a file not read by the command; or used `--no-recreate`. | Check working directory, `-f`, `docker compose config`, and active flags. |
| Edited `.env` but container keeps old variable | Variable not referenced; another variable source took precedence; only ran `restart`; or didn't call `up`. | Inspect interpolation in Compose model, check `printenv` inside container, and call `up`. |
| Registry has a new image but container runs old version | Remote tag changed while local image wasn't pulled or shares the same digest. | `docker compose pull`/`up --pull always`; compare image used by container. |
| Edited code but `up` doesn't include new code | Image wasn't rebuilt, or change lies outside the build context. | Use `up --build`, check Dockerfile, build context, and cache. |
| `up` unexpectedly recreates container even though YAML looks unchanged | Local image differs, variable/override changed model, different project/context, or another process replaced container. | Compare interpolated model, image ID, container ID, and command history. |
| `restart` doesn't pick up new configuration | `restart` does not recreate. | Use `up -d` instead of just restarting. |
| Database restarts without showing old data | Wrong volume name attached, mount path changed, project name changed, or app initialized elsewhere. | `docker compose config`; verify volume names and mounts before touching data. |
| Database fails to start after major image change | Data format incompatible with the new image. | Stop updating, check logs, backups, and dedicated upgrade/migration steps. |
| `up --force-recreate` still runs old code | Recreated from **the same old image**. | Build/pull the new image first, then `up`. |
| Newly started API cannot reach DB/Redis | Dependency not ready, wrong network, missing secret, or app lacks retry logic. | `docker compose ps`, healthchecks, logs, secret mounts, and connection config. |
| `down` does not see managed containers | Different project name, Compose file, or Docker context. | Verify `docker context show`, `-p`, `-f`, and `docker compose ls`. |

When recreating containers in environments with important data, always identify the **root cause** before using `--force-recreate` or volume-deletion operations.

## 12. Self-Assessment Exercises

### Question 1 — Lifecycle Prediction

Suppose service `api` is already running from image `team/api:1.0` using named volume `api_data`:

1. You run `docker compose up -d` with no changes.
2. You change `environment.LOG_LEVEL` from `info` to `debug`, then run `docker compose up -d`.
3. You change `LOG_LEVEL` again to `trace` but only run `docker compose restart api`.
4. You run `docker compose up -d` again.
5. You run `docker compose up -d --force-recreate api` without changing anything else.

**Suggested Answer:** (1) Usually keeps container; (2) recreates to pick up `debug`; (3) restarts the same container and remains `debug`; (4) recreates to pick up `trace`; (5) recreates despite unchanged config/image. The named volume is preserved throughout unless mounts are changed or the volume is deleted.

### Question 2 — Image Tag Has a New Release

You use `image: registry.example.com/team/api:stable` and just pushed a new image to the `stable` tag. `docker compose up -d` does not replace the container.

**Question:** Why? How do you instruct Compose to update?

**Suggested Answer:** A new remote tag does not automatically update local images or running containers. Pull the appropriate image (`docker compose pull api` or `up --pull always`) and then call `up -d api`. Check image ID/digest and container ID to verify; `--force-recreate` alone does not guarantee fetching a new image.

### Question 3 — Source Code and Mounted File Changes

A service has `build: ./api` and bind mount `./src:/app/src`. You edit `src/main.py` without editing YAML.

**Question:** Will the container be recreated when calling `up -d`? When is a rebuild needed?

**Suggested Answer:** Editing bind-mounted contents does not necessarily change the service model, so `up` can keep the container. The new file can be visible immediately inside the container, but the application needs its own reload/restart mechanism. If the program or dependencies are baked into the image, you must rebuild the image and use `up` to apply it. Handling depends on the development workflow and Dockerfile.

### Question 4 — Data Preservation

A PostgreSQL database has volume `db_data:/var/lib/postgresql/data`. Compose recreates the container due to a healthcheck change. Question: is data necessarily lost? How does `down -v` differ from `down`?

**Suggested Answer:** Normal recreation preserves mounted volumes, so data inside the volume can remain intact. `down` keeps named volumes by default; `down -v` can delete them. Changing mounts, changing project name, or upgrading a major database version can prevent the application from reading data even if the volume was not deleted.

### Completion Checklist

- I can distinguish **create**, **start**, **restart**, **recreate**, and **remove** for containers.
- I know recognized changes to service configuration or images can cause `up` to create a new container ID.
- I distinguish **pulling an image**, **building an image**, and **recreating a container** as separate actions.
- I observed before/after IDs and confirmed the named volume kept the marker file in the lab.
- I know why `restart` does not apply new environment variables and why `--force-recreate` does not automatically pull new code/images.
- I know to verify context, project, services, healthchecks, and data before updating a real stack.

## References

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — creating/starting/recreating, preserving volumes, and `--build`, `--pull`, `--no-recreate`, `--force-recreate` flags.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — explaining why restart does not apply Compose YAML changes.
- [Docker Docs — docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/) and [stop](https://docs.docker.com/reference/cli/docker/compose/stop/) — starting/stopping existing containers.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — removing containers/networks and volume handling.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) and [pull](https://docs.docker.com/reference/cli/docker/compose/pull/) — updating images from build contexts or registries.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) and [config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspecting existing containers and processed configuration.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — lifecycle and persistent data across multiple containers.
