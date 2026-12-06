# Controlling Ports and Cleaning Up One-Off Containers with `run --service-ports` and `--rm`

## 1. Context: Why Are One-Off Containers Needed?

When operating multi-container applications with **Docker Compose**, we typically encounter two kinds of workloads:

- **Long-running services:** APIs, web servers, databases, caches, or workers continuously handling requests. These services are usually started with `docker compose up -d` and managed according to the project lifecycle.
- **One-off tasks:** validating configuration, running tests, executing migrations, running administrative scripts, seeding mock data, or opening a short-lived diagnostic shell. The task runs until completion and exits.

For the second kind, the right command is usually **`docker compose run`**. It creates a **new container** based on the configuration of **a service declared** in `compose.yaml`, rather than necessarily using the long-running container created by `up`.

In the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson focuses on two options paired with `run`:

- **`--service-ports`** (short form `-P`): lets the one-off container inherit the port publishing configurations declared on the service.
- **`--rm`**: automatically removes the **one-off container** after its process exits.

This is a critical skill when standing up development or integration-testing stacks with services, networks, volumes, environment variables, healthchecks, and secrets. You need to know **when a container is allowed to open host ports**, **when the container disappears**, and **which data remains** to avoid port collisions or accidental data deletion.

> **Main objective:** understand why `docker compose run --rm web` does not publish ports by default while `docker compose run --rm --service-ports web` uses the service's port mappings; also understand that removing a container **is not synonymous** with deleting named volumes, images, networks, or dependent services.

## 2. Distinguishing `up`, `run`, and `exec`

These three commands are easy to confuse because all involve running programs inside containers.

| Command | Creates a New Container? | Uses the Service's Port Mappings? | When to Use? |
|---|---|---|---|
| `docker compose up -d web` | Yes if needed; later runs can reuse/recreate the service container | **Yes**, per `ports` | Running main long-lived services. |
| `docker compose run web <command>` | **Yes**, creates a one-off container for the service | **No**, by default | Running short-lived commands that usually do not need published ports. |
| `docker compose run --service-ports web` | **Yes**, creates a one-off container | **Yes**, uses service `ports` | Testing web/API from a fresh container and accessing it via host. |
| `docker compose run --rm web <command>` | **Yes**, then deletes the container when command finishes | No, unless adding `--service-ports` or `-p` | Running tests, scripts, migrations with automatic container cleanup. |
| `docker compose exec web <command>` | **No**, runs an extra process inside a running service container | Keeps the container's existing mappings | Diagnosing or acting inside a service already started by `up`. |

Note: `docker compose run` still inherits many service settings such as image, environment, mounts, networks, user, and working directory. However, a command passed after the service name **overrides the service's default `command` for the one-off container**. If no command is passed, Compose uses the command configured on the service/image.

Example:

```yaml
services:
  web:
    image: python:3.12-alpine
    working_dir: /site
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:8080:8000"
```

- `docker compose up -d web`: runs the Python HTTP server in the background with host mapping `127.0.0.1:8080`.
- `docker compose run web python --version`: creates a new container, runs `python --version`, and exits; **does not publish port 8080**.
- `docker compose run --service-ports web`: creates a new container and runs the default HTTP server with the port mapping.
- `docker compose exec web python --version`: only works when the `web` container is running; uses the **existing** container.

An application can simultaneously have a long-running container from `up` and a one-off container created by `run`. They belong to the same Compose project for management purposes, yet **are not the same container**.

## 3. Exact Syntax of `docker compose run`

General syntax:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

The two focal options of this lesson:

```bash
docker compose run --service-ports --rm web
docker compose run --rm --service-ports web
```

Both orderings of `--service-ports` and `--rm` are valid. `run` options are placed **before the service name**. `web` is the **service name** inside `services` in `compose.yaml`; after the service name comes the optional command to run inside the new container.

Commonly used related options:

| Option | Effect | Note |
|---|---|---|
| `--service-ports` or `-P` | Publishes the service's ports per `ports` | Can collide on host ports with running services. |
| `--rm` | Removes the one-off container when process exits; overrides service restart policy | Does not automatically delete named volumes or dependent containers. |
| `-p` / `--publish` | Publishes a port mapping **specified inline in the command** | Useful when avoiding the service's default host port. |
| `--no-deps` | Does not automatically start dependent services | Use only when knowing dependencies are unneeded or already prepared. |
| `-T` / `--no-tty` | Disables pseudo-TTY allocation | Common in CI pipelines without an interactive terminal. |
| `-e` / `--env` | Sets or overrides environment variables for this run | Avoid passing secrets on command lines that may be logged in history. |
| `-w` / `--workdir` | Overrides working directory for the one-off container | Does not modify `working_dir` in the Compose file. |
| `-u` / `--user` | Overrides user for this run | Still requires permissions on mounts and volumes. |
| `--build` | Builds the image before creating the container | When the image is built from source in the service definition. |

Example of running a test task without needing ports:

```bash
docker compose run --rm -T api python -m pytest
```

This command is a **template** for an `api` service with Python/pytest installed; it cannot run unless the image contains the application and pytest. In CI, the command's exit code can mark the job as passing or failing. With `--rm`, the container is removed after finishing, even if tests fail.

**Distinguishing `-P`:** in `docker compose run`, `-P` means `--service-ports`. Do not infer from Docker Engine CLI's `docker run -P` (which publishes `EXPOSE`d ports to random host ports): the two commands differ and their publishing mechanisms are not the same.

## 4. Default Behavior of `run`: Do Not Publish Ports

### 4.1. Why Does Compose Disable Port Publishing on One-Off Containers?

Suppose service `web` declares:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

When running:

```bash
docker compose up -d web
```

Compose creates/runs the main service and asks Docker Engine to bind `127.0.0.1:8080` on the **Engine host** to port `80` inside the container.

If you later just want to check a file using a temporary container:

```bash
docker compose run --rm web nginx -v
```

publishing port 8080 is **unnecessary**. If Compose published ports by default for every `run`, temporary commands would easily fail because the long-running web container already occupies the port. Therefore, **`run` does not create mappings for ports declared in the service's `ports` by default**.

This **does not mean the one-off container lacks networking**. It can still join project networks and reach other services per network configuration, while ports inside the container **are not automatically published to the host**.

### 4.2. `ports`, `expose`, and Host Binding Are Three Separate Things

| Declaration or Behavior | Meaning | Directly Reachable from Host? |
|---|---|---|
| `expose: ["8000"]` in service | Documents/exposes internal port for network connections | Not published to host automatically. |
| `ports: ["8080:8000"]` | Requests publishing host port 8080 to container port 8000 when ports apply | Yes; if no host IP is specified, may bind default interfaces. |
| `ports: ["127.0.0.1:8080:8000"]` | Publishes only on host loopback | Usually reachable only from the Engine host, or via an appropriate tunnel. |
| `docker compose run web` | Creates one-off container **without applying service ports** | No host mapping from `ports`. |
| `docker compose run --service-ports web` | Creates one-off container with **service ports** | Yes, if Docker Engine can bind the port. |
| `docker compose run -p 127.0.0.1:8081:8000 web` | Creates one-off container with mapping **chosen inline** | Yes via host port 8081 if bind succeeds. |

Within the same Docker network, containers can usually connect using **container** ports, such as `db:5432`, without publishing database ports to the host. Port mapping is mainly used when **clients outside the Docker network** need to access the application.

Examples binding `127.0.0.1` limit access scope on a local lab machine. If the Docker context points to a remote Engine, the host port resides on **the machine running that Engine**, not the laptop typing the command.

## 5. When to Enable `--service-ports`?

`--service-ports` lets the one-off container **use the exact mappings** declared in `ports` in the service definition:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
```

```bash
docker compose run --rm --service-ports web
```

If the service's command is an HTTP server on container port 8000, you can access `http://127.0.0.1:8080` on the Engine host while the container runs.

When to enable it:

1. Testing a web/API version in a **fresh container** when no other service occupies the host port.
2. Running a short-lived demo environment that users must access over HTTP.
3. Diagnosing a service using Compose's real network/port config without starting the entire long-running application.
4. Running the service's default command to reproduce a connection issue from the host machine.

**Do not use** `--service-ports` when merely running migrations, unit tests, opening a shell, reading files, updating volume data, or running scripts that only communicate with services over internal networks.

### 5.1. Port Conflict: The Most Common Issue

If `docker compose up -d web` already published `127.0.0.1:8080:8000`, then:

```bash
docker compose run --rm --service-ports web
```

will very likely fail because **host port 8080 is already used by the running `web` container**. Two containers cannot normally bind the exact same host IP, protocol, and port on the same Engine simultaneously.

Resolutions depending on your goal:

- Want to use the **already running** web: access the running container on host port 8080, or `docker compose exec web ...` to inspect inside.
- Want a **one-off** web using exact port 8080: stop the service holding the port and verify the port is free before running one-off.
- Want to run **two instances side by side**: use a different host port mapping via `-p` or an appropriate Compose project/override file.

### 5.2. `--publish`/`-p` Lets You Pick a Different Host Port

You can **omit `--service-ports`** and instead publish a port explicitly:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

This command publishes host `8081` to `8000` inside the one-off container, even though `compose.yaml` declares host port 8080. While `web` runs concurrently on port 8080, the one-off container can use port 8081.

You can pass multiple `-p` flags if the app needs multiple ports. Avoid combining `-p` and `--service-ports` in simple examples, as it obscures mapping intent and increases collision risk.

### 5.3. Accessing a Remote Host

Suppose you are using a Docker context `staging` pointing to a remote Engine and run:

```bash
docker --context staging compose run --rm --service-ports web
```

Binding `127.0.0.1:8080`, if supported, applies on **the staging host's loopback**, not your laptop's loopback. Typing `http://127.0.0.1:8080` in your laptop browser will fail to connect. Always verify the actual Engine host, firewall policy, and authorized network/tunnel mechanism.

Before publishing ports, verify **which Docker context/Engine actually receives the command** and which project is targeted. Opening ports on another host can affect that environment's services.

## 6. What Does `--rm` Remove, and What Does It Keep?

`--rm` is an option for **`docker compose run`** instructing Compose to **automatically remove the one-off container when its process exits**. This option also overrides the service's restart policy for the one-off container so it does not keep restarting instead of exiting.

```bash
docker compose run --rm web python --version
```

Typical flow:

```mermaid
flowchart TD
    A["docker compose run --rm web COMMAND"]
    B["Read compose.yaml and select project/Engine"]
    C["Prepare image, network, volume;<br/>may start dependencies"]
    D["Create one-off container for web"]
    E["Run COMMAND; write stdout/stderr"]
    F["COMMAND exits with exit code"]
    G["Auto-remove one-off container"]
    H["Image, named volume,<br/>dependencies, external data may remain"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Distinguish clearly:

| Object After `run --rm` | Typical Outcome |
|---|---|
| Just-created one-off container | **Removed** when the process exits. |
| stdout/stderr printed to the caller | Received by caller; save separately if needed for reports. |
| Process exit status | `run` returns the appropriate status so scripts/CI detect failures. |
| Pulled/built image | **Still remains** in the Engine's image store. |
| Named volume mounted to container | **Still remains**; written data is not automatically reverted. |
| Bind mount to host directory | Files created/edited on host **still remain**. |
| Compose network just created | Not necessarily deleted; belongs to the project. |
| Dependency containers started during one-off | Not guaranteed to auto-stop/remove just because one-off was `--rm`'d. |
| Source secrets/configs on host or invoking environment | Not auto-destroyed by `--rm`. |

**Understand the consequence properly:** `--rm` cleans up the **temporary container shell**, not database transactions, cache entries in named volumes, or every related resource. A migration that altered a database leaves its changes even after the migration container vanishes.

### 6.1. What Happens When a Task Fails?

```bash
docker compose run --rm web sh -c 'exit 7'
```

This command **intentionally fails** with exit code 7. `--rm` still cleans up the one-off container when the process exits. In Bash you can check the exit code immediately afterward:

```bash
echo "$?"
```

In PowerShell:

```powershell
$LASTEXITCODE
```

If you need to inspect a failed container with `docker inspect` or examine its temporary filesystem, **omit `--rm` during that diagnostic run**, because once removed, the container can no longer be inspected. Afterward, use `docker compose rm` to clean up relevant **stopped containers** after verifying the project.

### 6.2. Comparing `--rm`, `compose rm`, and `down`

| Command | Scope | Primary Impact |
|---|---|---|
| `docker compose run --rm web <cmd>` | **One one-off container** just created by the command | Auto-removed after command exits. |
| `docker compose rm` | **Stopped service containers**, including leftover applicable one-offs | Removes containers; does not delete project named volumes. |
| `docker compose down` | Resources belonging to selected **Compose project**/model | Stops and removes Compose-managed containers and networks; named volumes kept by default. |
| `docker compose down -v` | Project + volumes in option scope | Can delete declared named volumes and anonymous volumes attached to containers; **carries data loss risk**. |

`docker compose rm` supports `-f` to skip confirmation prompts; use only after reviewing which containers need cleanup. `docker compose down` and `down -v` require verifying project, context, and data before running.

## 7. Hands-On Lab: Seeing the Difference Between `run`, `--service-ports`, and `--rm`

This example uses the **built-in Python HTTP server in the image**, needing no separate Dockerfile or app source. It includes:

- One `web` service.
- One host port mapping `127.0.0.1:8080` to container `8000`.
- One named volume `site_data` to verify persistent data.
- One one-off command to create HTML content, one `run` launching the server, and one `run` cleaning up the container.

**Prerequisites:** Running Docker Engine and Docker Compose V2; host ports 8080 and 8081 unoccupied. The commands below act on **the Docker Engine currently selected by the CLI**. Example data is for local environments only.

### 7.1. Prepare the Directory and `compose.yaml`

Create a `compose-run-lab` directory and a `compose.yaml` file inside:

```yaml
name: compose-run-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /site
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - site_data:/site

volumes:
  site_data: {}
```

The service's default command runs a Python HTTP server listening on container port 8000. Binding `0.0.0.0` **inside the container** lets the server accept connections on the container interface; publishing `127.0.0.1:8080:8000` opens the port only on the Engine host's loopback.

Named volume `site_data` stores `index.html`. Separating data from the container allows verifying the exact impact scope of `--rm`.

From the `compose-run-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
```

Proceed only once Compose validates the configuration cleanly and you confirm the right Engine/host. `docker compose config --quiet` only validates config without starting containers.

### 7.2. Use `run --rm` to Create a File and Exit

Run a Python command **instead of the service's default HTTP server**:

```bash
docker compose run --rm web python -c "from pathlib import Path; Path('/site/index.html').write_text('Hello from Compose run!')"
```

What happens?

1. Compose selects project `compose-run-lab`.
2. Compose instructs Engine to prepare named volume `site_data` and create a one-off container from `web`'s configuration.
3. Because you passed `python -c ...` after the service name, that command **overrides the HTTP server command** declared in the service.
4. The one-off container writes `/site/index.html` into the named volume and exits.
5. Thanks to `--rm`, **the one-off container is deleted**; volume `site_data` retains its contents.

Check stopped/leftover containers:

```bash
docker compose ps -a
```

If the project has no other service containers yet, you usually see no leftover one-off container because `--rm` removed it. Still seeing networks or volumes is normal.

Read the volume content back via **another one-off container**:

```bash
docker compose run --rm web python -c "from pathlib import Path; print(Path('/site/index.html').read_text())"
```

Expected output:

```text
Hello from Compose run!
```

Two one-off containers were sequentially created and removed, yet the file inside the **project's shared named volume** remains. This directly demonstrates that `--rm` **does not delete persistent data**.

### 7.3. Run `web` Without `--service-ports`

Try:

```bash
docker compose run --rm web
```

Here you passed no override command, so Compose runs the service's default HTTP server. The process keeps the one-off container running and prints logs to the terminal. However, **host port 8080 is not published yet**, because this is `run` without `--service-ports` or `-p`.

Open a **second terminal** on the host and try:

```bash
curl http://127.0.0.1:8080/
```

Assuming no other app is listening on port 8080, the connection fails. This is **expected** behavior: the HTTP server is active **inside the container** without a host-to-container mapping.

To end the test, return to the first terminal and press **Ctrl+C**. With `--rm`, the one-off container is removed after exiting. If interrupted abnormally, check `docker compose ps -a` and clean up any leftover containers as needed.

### 7.4. Run the Same `web` Again with `--service-ports`

In the first terminal:

```bash
docker compose run --rm --service-ports web
```

This time Docker Engine creates the `127.0.0.1:8080:8000` mapping for the one-off container. In the second terminal, run:

```bash
curl http://127.0.0.1:8080/
```

Expected HTTP body:

```text
Hello from Compose run!
```

On Windows PowerShell, if `curl` is an alias for `Invoke-WebRequest`, you can print just the body via:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:8080/').Content
```

The crucial difference between `7.3` and `7.4` **is solely the port publishing option**, as volume content and server command did not change. Press **Ctrl+C** to stop the one-off server; `--rm` cleans up the container again while `site_data` still persists.

### 7.5. Choose a Different Port with `-p` Instead of `--service-ports`

Don't want to use host port 8080? While no other one-off server holds the port, run:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

In the second terminal:

```bash
curl http://127.0.0.1:8081/
```

The output is also `Hello from Compose run!`. The `8081:8000` mapping comes from the **command argument**; it does not modify `ports: ["127.0.0.1:8080:8000"]` in `compose.yaml`. Stop with **Ctrl+C**.

### 7.6. Observe Port Conflict While the Main Service Is Running

Start the long-running service via Compose:

```bash
docker compose up -d web
docker compose ps
```

With `up -d`, the service's `127.0.0.1:8080:8000` mapping **is applied by default**. If you immediately run:

```bash
docker compose run --rm --service-ports web
```

you will usually see an error such as “port is already allocated” or “bind: address already in use”, because the main service container already occupies host port 8080. This is **not a bug in `--rm`**, but a conflict from trying to publish the same address/port on the Engine.

At that point there are two appropriate options:

```bash
docker compose exec web python --version
```

That runs inside the active service container, **creating no new container and binding no port again**; or:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

The second command creates a one-off server using a different host port. Stop the one-off server with **Ctrl+C** after verifying.

At the end of the lab, stop the main service:

```bash
docker compose down
```

`down` keeps named volumes by default. You can check:

```bash
docker volume ls --filter label=com.docker.compose.project=compose-run-lab
```

If you want to **also delete lab data**, confirm the exact project/Engine and only once ready to discard the demo file:

```bash
docker compose down -v
```

`down -v` **differs** from `run --rm`: it can delete named volume `site_data` and `index.html`. Do not apply the `down -v` habit to real databases or volumes holding data to preserve.

## 8. Relationship with Dependencies, Healthchecks, and Secrets

A one-off service can still depend on other services, such as migrations needing a database:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  migration:
    image: your-application-image:stable
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
    secrets:
      - db_password
    command: ["app-migrate", "upgrade"]

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is an **illustrative example**, not a directly runnable lab: `your-application-image:stable`, the `app-migrate` command, and how the app reads secrets must be replaced with real images/scripts. For PostgreSQL, the password file used during initialization must be provisioned and protected properly.

In this scenario:

```bash
docker compose run --rm migration
```

Compose creates a one-off container for `migration`. Per the dependency configuration, Compose **can start the required database** before running the migration. When the migration completes, `--rm` cleans up only the migration container; **the started database, named volume, and schema/data changes can remain intact**. Healthchecks/`depends_on` assist startup orchestration; the migration app still needs real timeouts, retries, and error handling.

If you know dependencies are already ready or the task truly needs no dependent services:

```bash
docker compose run --rm --no-deps migration
```

`--no-deps` skips auto-starting dependencies; it **does not turn a database-requiring command into a database-free one**. Misuse can cause the migration to fail on connection.

For this task, **`--service-ports` is normally unnecessary**, since migrations only connect to the database over the internal network. Publishing the migration service's ports brings no benefit and risks host port collisions.

**Secrets and data:** `--rm` removes the container without automatically revoking secrets leaked in logs or reverting database operations. Avoid printing secrets to stdout, restrict permissions on source files, and use an appropriate secret manager in real deployments.

## 9. Usage in CI and Integration Testing

`docker compose run --rm` fits when a pipeline needs to initialize an environment, run tests, and clean up the test runner container.

Example **template** workflow with a `tests` service pre-packaged with test tools:

```bash
docker compose config --quiet
docker compose up -d --wait db
docker compose run --rm -T tests pytest -q
```

- `config --quiet` validates the model before touching the Engine.
- `up -d --wait db` starts the database service and waits for running/healthy status per config, in Compose versions supporting `--wait`.
- `run --rm -T tests pytest -q` creates a temporary test container without publishing service ports or requesting an interactive TTY.
- The test command passes its exit code so the pipeline decides success/failure; one-off containers do not accumulate across runs.
- The pipeline must still explicitly clean up dependencies and test volumes per data policy. Do not treat `--rm` as cleaning up everything.

In this lesson, there is no concrete `tests` image; the snippet above only runs once you define a `tests` service with an image containing `pytest` and database connection settings.

If tests fail and you need to preserve the container for investigation, run a pass **without `--rm`**, save stdout/stderr, inspect the stopped container, and then clean up with `docker compose rm` after gathering info. Do not rely solely on logs from a container that was auto-deleted.

### Recommendations When Multiple Jobs Run Concurrently

- Assign a unique project name per job, e.g., `docker compose -p ci_1042 ...`, to separate containers/networks/volumes.
- Do not publish overlapping host ports when jobs share one Docker Engine. When tests run inside the Compose network, prefer internal container ports.
- Use `--rm` for test runner containers, while still managing the lifecycle of databases/caches/volumes separately.
- Verify Docker context/Engine before `up` or `down` since identical project names on different Engines are separate stacks.
- Consider exporting test reports to artifacts or a volume/bind mount **before the container is cleaned up**; files residing solely in the container's writable layer vanish when the container is deleted.

## 10. Common Errors and Diagnostic Guidance

| Symptom | Common Cause | Check and Fix |
|---|---|---|
| `docker compose run web` is running yet `localhost:8080` fails to connect | `run` **does not publish service ports** by default | Add `--service-ports` or `-p` if host access is genuinely needed. |
| `run --service-ports` reports “port already allocated” | Host IP/port already occupied by `up` or another program | `docker compose ps`, `docker ps`; stop the holder or pick a different host port. |
| `run --service-ports` runs yet no HTTP response | Server not bound to expected port/container IP, or command was overridden | Check `command`, `docker compose logs` if container remains, or `run` stdout; verify container port. |
| `--rm` ran yet network/volume remain | `--rm` only removes the one-off container | Distinguish project resources; decide separate cleanup as needed. |
| Database contains data even though migration container was removed | Migration wrote to database/named volume | Normal behavior; `--rm` does not roll back data. |
| One-off exits quickly and cannot be inspected | `--rm` was used | Omit `--rm` during a debug run; collect logs/exit code and clean up stopped container afterward. |
| Running `run` unexpectedly started DB/cache | Service has dependencies | Check `depends_on`; use `--no-deps` only when dependencies need not auto-start. |
| Host port 8080 is right yet laptop browser cannot reach app | Docker Engine runs on a remote machine | Check `docker context show`, `docker info`, host IP/firewall/authorized tunnel. |
| CI hangs waiting for interaction | Pseudo-TTY/STDIN and command incompatible with non-interactive job | Use `-T` and a non-interactive command; confirm test command terminates. |
| One-off container deleted even though service has `restart: always` | `--rm` overrides restart policy for that run | Expected behavior for one-off containers. |

### Short Pre-Run Verification Sequence

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

To inspect port mappings of a service **running via `up`**:

```bash
docker compose port web 8000
```

`port` here checks the published port of service `web`, assuming the service was created and has a mapping. For one-off containers, observe the `run` command output directly and list containers/ports while it is still active; a container deleted by `--rm` leaves no metadata to query after exit.

## 11. Command Selection Decision Table

| Practical Need | How to Execute | Why |
|---|---|---|
| Run long-lived web/API with declared ports | `docker compose up -d web` | Operates the main service and publishes ports. |
| Run standalone script without host access needed | `docker compose run --rm web <cmd>` | Does not open ports; auto-cleans container upon exit. |
| Test web in one-off container on service's host port | `docker compose run --rm --service-ports web` | Applies all service port mappings during the run. |
| Test one-off web on separate host port 8081 | `docker compose run --rm -p 127.0.0.1:8081:8000 web` | Uses an explicit mapping for the test. |
| Run tests in CI without TTY | `docker compose run --rm -T tests <cmd>` | Auto-cleans container and requires no interactive terminal. |
| Run command inside an already active web container | `docker compose exec web <cmd>` | Neither creates a container nor publishes new ports. |
| Debug failed one-off needing post-exit inspection | `docker compose run web <cmd>` | Does not auto-delete; clean up container later. |
| Clean up only leftover stopped one-off containers | `docker compose rm` | Review the list before confirming deletion. |
| Tear down entire stack, keep named volumes | `docker compose down` | Cleans project containers/networks, preserves volume data by default. |
| Intentionally wipe lab data as well | `docker compose down -v` | Can delete named volumes; do not use on data that must be kept. |

## 12. Self-Check Questions and Exercises

**Question 1.** A service has `ports: ["127.0.0.1:8080:8000"]`. You run:

```bash
docker compose run --rm web
```

The HTTP server inside the container runs normally, yet accessing `localhost:8080` fails. Why? How do you fix the command?

**Answer:** `run` does not publish `ports` mappings by default. If you need to use the service's exact port, run `docker compose run --rm --service-ports web` provided the host port is free; or pick another port via `-p`.

**Question 2.** A main web service is running via `docker compose up -d web` using host port 8080. You want to spin up a one-off web **simultaneously** on port 8081. Which command fits?

**Answer:**

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

This lets the one-off publish its own port, avoiding occupying the main service's host port 8080.

**Question 3.** You run `docker compose run --rm worker python generate_report.py`. The script writes `report.csv` into a named volume and exits. Is the file deleted along with the container?

**Answer:** **No**, provided the file was genuinely saved inside the named volume. The one-off container is deleted, while data in the named volume persists for other runs/containers in the project. Files written solely to the container's own writable layer, without a volume or bind mount, are not kept after container removal.

**Question 4.** Why can running a migration via `docker compose run --rm migration` still leave a PostgreSQL container running?

**Answer:** Compose may start `migration`'s dependencies. `--rm` only cleans up the `run` command's one-off container; it does not guarantee stopping/removing dependencies. Databases and volumes must be managed through dedicated workflows after verifying the right project.

**Question 5.** A one-off test exits with code 1. Does using `--rm` cause the pipeline to think the test succeeded or ignore the error?

**Answer:** **No.** `--rm` controls container cleanup; the process exit code is still surfaced by `run` so CI knows the test failed. Inspect exit codes or runner status evaluation while also saving logs/reports before container cleanup.

**Question 6.** How do these two commands differ?

```bash
docker compose run --rm --service-ports web
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

**Answer:** The first applies **all** port mappings declared on service `web`; the second publishes **a caller-specified mapping** from host 8081 to container 8000. Both create a one-off container and auto-remove it when finished.

---

## 13. References

- [Docker Docs — `docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/) — syntax, default non-publishing of ports, `--service-ports`, `-p`, `--rm`, and `--no-deps`.
- [Docker Docs — Compose CLI FAQ](https://docs.docker.com/compose/support-and-feedback/faq/) — differences among `up`, `run`, and `start`.
- [Docker Docs — `docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/) — cleaning up stopped service containers and leftover one-off containers.
- [Docker Docs — `docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/) — project cleanup scope and volume deletion options.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/) — container-to-container connectivity, service hostnames, and port publishing.

**Takeaway:** `docker compose run` creates a **one-off** container and **does not publish service ports by default**. Add `--service-ports` when needing mappings from `compose.yaml`; use `-p` when needing a distinct host port. Add `--rm` to auto-clean the container when the task exits, while remembering **named volumes, dependencies, and written data can still persist**. This provides clear, controlled Compose usage across development, integration testing, and short-lived operational tasks.
