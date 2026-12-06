# Distinguishing `up`, `create`, and `start` in the Application Lifecycle

In the **CLI and Lifecycle** chapter, three Docker Compose commands that are easily confused are `docker compose up`, `docker compose create`, and `docker compose start`. All three work with the services declared in `compose.yaml`, but **their purpose and execution conditions differ**:

- **`up`**: brings the stack to the running service model defined by the current configuration; it can create new containers or recreate containers that need updating.
- **`create`**: prepares containers from the Compose model without **starting** them yet.
- **`start`**: starts **previously created** Compose containers; it does not create missing containers and does not apply configuration changes.

Understanding this difference helps you choose the right command in development, integration testing, and multi-container operations, especially when a stack includes networks, volumes, environment variables, secrets, healthchecks, and dependencies.

## 1. Lifecycle Mindset: The Model vs. Existing Containers

Docker Compose uses a declarative file to describe the **desired state**. Docker Engine stores the **actual state** as containers, networks, volumes, images, mounts, and running statuses. These two layers do not automatically stay in sync just because you edit the YAML file.

A service can go through the following states:

1. **No container yet**: the definition exists in YAML, but Docker Engine has not created the corresponding container object.
2. **Created**: the container has been created with its image, network, mount, environment, and port configuration; the application process is **not running yet**.
3. **Running**: the container has been started; the application inside may need time to become ready.
4. **Exited/Stopped**: the container still exists, but the process has exited or was requested to stop.
5. **Removed**: the container has been deleted; named volumes containing data and cached images may still remain.

~~~mermaid
flowchart LR
    A["No container yet"] -->|"docker compose create"| B["Created"]
    B -->|"docker compose start"| C["Running"]
    A -->|"docker compose up -d"| C
    B -->|"docker compose up -d"| C
    C -->|"docker compose stop"| D["Stopped / Exited"]
    D -->|"docker compose start"| C
    D -->|"docker compose up -d"| C
    C -->|"docker compose down"| A
    D -->|"docker compose down"| A
    C -->|"Edit config + docker compose up -d"| E["Container recreated when needed"]
    E --> C
~~~

The diagram is a simplified model for learning. **The actual state can have multiple containers for a single service**, a container may exit on its own due to an error, or it may reach the `running` state while its healthcheck reports `unhealthy`. When `up` recreates a container, the new container ID differs from the old ID; networks or named volumes can be reused.

### Why Is “Created” Not Yet “Ready”?

A container created in the `created` state already has its runtime configuration, but no application process is serving yet. Once the container is `running`, the process is active, yet the application might still not be ready to accept connections. **Healthy** is the result of the check declared by `healthcheck`, not synonymous with Running.

For example, PostgreSQL may still be initializing and not accepting connections yet; or Nginx may be running while the business endpoint is not ready. Therefore, after `start` or `up`, you should inspect `docker compose ps` and `docker compose logs`, or wait for the healthcheck when needed.

## 2. Comparison Table: `up`, `create`, and `start`

| Criterion | `docker compose up` | `docker compose create` | `docker compose start` |
| --- | --- | --- | --- |
| Goal | Create/update and run the stack according to configuration | Create containers from the model, **without running** | Restart **existing** containers |
| When no container exists yet | Creates and starts | Creates and leaves in `created` state | No container to start |
| When container is stopped | Starts and applies necessary configuration | Prepares/recreates if needed, **does not run** | Starts the old container |
| When YAML is edited (image, ports, environment, etc.) | Can recreate containers to apply changes | Can re-prepare containers per configuration and options | **Does not apply** changes to old containers |
| Runs the application process after the command? | Yes, unless using a no-start option | No | Yes |
| Default live log attachment | `up` without `-d` attaches to logs | No | Does not attach continuously to logs |
| When to use | Standing up an environment initially, updating a stack | Preparing containers for a later start step | Resuming a `stop`ped stack with no config changes |

**Quick selection rule:** to ensure services are created and running per the current `compose.yaml`, use `up`; to pre-create containers without running them yet, use `create`; to turn previously stopped containers back on without changing configuration, use `start`.

### Other Easily Confused Commands

- `docker compose stop`: stops existing containers **while keeping the containers**.
- `docker compose restart`: restarts existing containers, **does not apply new YAML**.
- `docker compose down`: stops and **removes containers and networks** managed by Compose; **keeps named volumes** by default.
- `docker compose build`: builds images for services with `build`, without starting the whole stack.
- `docker compose run`: creates a container to run a one-off task for a service; its purpose differs from `up`, which maintains the stack's services.
- `docker compose exec`: runs a command **inside an already running container**, not a command to create or start a new container.

## 3. Hands-On Environment: PostgreSQL + Adminer

We will use a two-service stack to clearly observe the `created`, `running`, and `stopped` states. PostgreSQL has a named volume to persist data, a password provided via a secret file, and a healthcheck; Adminer depends on the DB for browser access. These examples are suitable for development or integration testing environments, not a full production configuration.

**Prerequisites:** Working Docker Engine/Docker Desktop and Docker Compose CLI v2. Verify with:

~~~bash
docker compose version
docker info
~~~

Create the lab directory:

~~~text
compose-lifecycle-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Contents of `compose.yaml`:

~~~yaml
name: compose-lifecycle-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${DB_USER:-demo}
      POSTGRES_DB: ${DB_NAME:-demo_db}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Contents of `.env`:

~~~dotenv
DB_USER=demo
DB_NAME=demo_db
ADMINER_PORT=8080
~~~

Create `secrets/db_password.txt` containing a strong password on a single line. Do not commit the password file to Git; add `secrets/` to `.gitignore` and protect file read permissions. A local file secret mounted into a container grants read access; it does not automatically turn into an encrypted secret store or a Docker Swarm secret service.

**Read the configuration before running:**

~~~bash
docker compose config -q
docker compose config
docker compose config --services
~~~

- `config -q` detects basic syntax/schema errors without printing the entire configuration.
- `config` shows the model after interpolating values from `.env`; this command **does not create containers**.
- `--services` lists `db` and `adminer`, which are logical names referenced in Compose commands.
- `.env` serves `${...}` interpolation; it does not automatically inject all variables into containers unless they are declared under `environment` or `env_file`.

Key parts of the model:

| Component | What happens when the containers run? |
| --- | --- |
| `services.db` | PostgreSQL runs on internal port `5432`, with no port published to the host. |
| `services.adminer` | Adminer web UI runs on port `8080` inside the container, mapped to `127.0.0.1:8080` on the host. |
| `networks.backend` | Both services share the network; Adminer reaches the DB via hostname `db`. |
| `volumes.db_data` | A Docker named volume attached to where PostgreSQL stores data, persisting across container recreations. |
| `secrets.db_password` | Provides `/run/secrets/db_password` to the DB; the PostgreSQL image reads it via `POSTGRES_PASSWORD_FILE`. |
| `healthcheck` | `pg_isready` checks if the DB accepts connections; returns healthy/unhealthy after the container starts. |
| `depends_on` | When Compose starts following dependencies, requires the DB to be healthy before starting Adminer. |

`$$POSTGRES_USER` and `$$POSTGRES_DB` in the healthcheck preserve the `$` sign for the shell **inside the container**, avoiding premature interpolation on the host machine.

## 4. Experiment A: `create` Creates Containers Without Running Them

In the lab directory, once the configuration is valid:

~~~bash
docker compose create
docker compose ps -a
docker compose ps -a -q db
docker compose ps -a -q adminer
~~~

`docker compose create` prepares containers according to the service definitions. If an image is not yet available locally, Compose will pull or build the image based on the corresponding policy and options. Necessary resources such as networks and volumes can be prepared during the creation phase. However, **`create` does not start the PostgreSQL or Adminer processes**.

Expected observations:

| Item | After `create` |
| --- | --- |
| DB Container | Exists in Docker Engine; state is `created`. |
| Adminer Container | Exists; state is `created`. |
| PostgreSQL Process | Not running yet; database not initialized from the image yet. |
| DB Healthcheck | No check cycles yet since the process is not running. |
| Adminer Port on Host | No Adminer application serving connections yet. |
| Compose Network | Prepared to connect containers per the configuration. |
| DB Named Volume | May have been created and mounted per configuration, with no data written by the DB process yet. |

**Observe with `ps -a` instead of just `ps`:** `docker compose ps` defaults to focusing on running containers; with `-a`, it shows containers that are created but not yet running or have exited. In Compose v2, container names typically look like `compose-lifecycle-lab-db-1` and `compose-lifecycle-lab-adminer-1`, though you should always get the actual names from `ps -a`.

To inspect detailed state via Docker Engine, you can use:

~~~bash
docker container inspect compose-lifecycle-lab-db-1
docker network ls --filter "label=com.docker.compose.project=compose-lifecycle-lab"
docker volume ls --filter "label=com.docker.compose.project=compose-lifecycle-lab"
~~~

In the container inspect output, look for `State.Status`, `Config.Image`, `Config.Labels`, `NetworkSettings`, and `Mounts`. Do not confuse **a created container** with **a running database**: you cannot run `docker compose exec db ...` while the DB is still `created`, because `exec` requires an active running container.

> When the application is not running yet, you can still inspect the container configuration and allocated resources, but you cannot conclude that the healthcheck passes or that the web endpoint responds.

### When Is `create` Useful?

`create` is useful when an operational workflow separates the **preparation step** from the **execution step**—for example, when you want to inspect containers, mounts, environment, or port mappings before application processes start, or when an external orchestration tool will issue `start` later. In everyday workflows where you just need to bring up a running stack, `up -d` is more concise because it performs both preparation and startup.

A closely equivalent option in intent is `docker compose up --no-start`: it applies the creation step while leaving containers unstarted. However, when learning to distinguish CLI commands, `create` makes the “create, do not run yet” action explicit.

## 5. Experiment B: `start` Runs Existing Containers

Continue immediately after `create`:

~~~bash
docker compose start
docker compose ps
docker compose logs --tail=80 db
~~~

`docker compose start` instructs Docker Engine to **start existing Compose containers**. After the command, the containers can transition to `running`. PostgreSQL may need time for initial data initialization; check `ps` and logs to see if the DB is accepting connections yet. If a service fails to start due to a missing file, port bind error, or application error, the command may fail or the container may exit early, requiring you to check `ps -a` and logs.

Verify the state:

~~~bash
docker compose ps -a
docker compose exec db pg_isready -U demo -d demo_db
docker compose logs --tail=50 adminer
~~~

If the DB is not ready yet, `pg_isready` may return a non-zero exit code; check the logs again and wait for initialization to complete. Use your actual user/database values if you changed `DB_USER` or `DB_NAME`.

Once Adminer is serving, open **http://localhost:8080** on the machine running Docker. In Adminer, select PostgreSQL, server `db`, user `demo`, database `demo_db`, and the password from the secret file. The browser connects to Adminer's published port; inside the Compose network, Adminer connects to hostname `db` on port `5432`.

**Important limitation of `start`:** it starts the container configuration **that was previously created**. If you edit `compose.yaml` or `.env` after `create`, `start` will not recreate containers to apply new ports, images, environment variables, or mounts. To synchronize service definitions, run `docker compose up -d` again.

### Why Are Healthchecks and Dependencies Still Worth Observing?

`depends_on: condition: service_healthy` expresses a dependency requirement between services, clearest when Compose performs creation/startup via `up`. It does not replace mechanisms the application must implement itself, such as DB connection retries. A container can be `running` while its healthcheck reports `unhealthy`; startup orchestration policies do not guarantee an application stays healthy forever.

When you need to wait for readiness after creating/starting per the model, use once:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

Depending on the Compose version, `--wait` waits for services to reach `running` or `healthy` according to their healthchecks. For Adminer, which has no healthcheck in this example, you only know the container is running, not necessarily that every HTTP request is being served. If your CLI does not support `--wait`, run `up -d` and then monitor `ps` and logs.

## 6. Experiment C: `up` Automatically Creates and Runs Per Configuration

Suppose you haven't created anything yet, or you ran `down` to remove the containers. Usually, all you need is:

~~~bash
docker compose up -d
docker compose ps
~~~

`up` combines the steps required to get the application running according to the current Compose model:

1. Read and interpolate the configuration.
2. Prepare images per policy/options, and create missing networks, volumes, and containers.
3. Compare existing service containers against the requested configuration/image, recreating any containers that need changes.
4. Start unstarted services and handle dependencies supported by Compose.
5. With `-d`, return the terminal so containers continue running in the background.

**`up` can recreate existing containers.** For example, if you change `adminer`'s port mapping from `8080` to `8081` and run `up -d`, Compose needs to replace the Adminer container because port mappings are fixed at container creation time. Replacing a container can cause a brief interruption. The DB volume can still be reattached without deleting data.

### Foreground vs. Detached `up`

~~~bash
docker compose up
~~~

The default form attaches the terminal to output from the services to follow logs. If you press `Ctrl+C` to stop the foreground command normally, Compose also stops the containers from that session. For environments that need to run in the background while returning the terminal, use:

~~~bash
docker compose up -d
docker compose logs -f
~~~

The `logs -f` command only tails logs; pressing `Ctrl+C` in the log view does not stop containers running in detached mode. To stop the stack, use `docker compose stop` or `docker compose down` depending on your goal.

### CLI Flags of `up` to Understand Correctly

| Option | Primary Behavior | When to Use |
| --- | --- | --- |
| `-d` / `--detach` | Runs containers in the background, returns terminal. | Dev/test environments. |
| `--wait` | Waits for services to be running/healthy; implies detached mode. | Test scripts needing basic readiness checks. |
| `--build` | Builds images before starting services with `build`. | Application source code has changed. |
| `--force-recreate` | Forces container recreation even if Compose detects no config/image changes. | Intentionally refreshing containers. |
| `--no-recreate` | Does not recreate existing containers. | When there is a clear reason to preserve existing containers. |
| `--no-start` | Creates/prepares containers without starting them. | Wanting to pre-stage similarly to `create`. |
| `--remove-orphans` | Cleans up containers for services no longer in the current model. | After confirming old services can be removed. |

Some flags may conflict in meaning or be inappropriate together. Before using `--force-recreate`, consider the impact on active connections and running tasks; **recreating a container does not automatically delete named volumes**, but the process inside the container is replaced.

### Are New Images Pulled from the Registry Automatically?

Do not think of `up` as a watcher that automatically updates every remote image tag. If an image is already local and the pull policy does not require checking for updates, Compose can use the existing image. When you intentionally want to fetch updated images and apply them:

~~~bash
docker compose pull
docker compose up -d
~~~

For test environments requiring exact reproducibility, use specific image versions or digests while managing volume data, environment variables, and secrets. A version-pinned image tag can still be overwritten on a registry if the publisher mutates the tag.

## 7. Experiment D: `stop` → `start`; `down` → `up`

The easiest point to remember is that **`stop` keeps containers, whereas `down` removes containers**.

### Case 1: Pause and Resume

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
~~~

After `stop`, the DB/Adminer containers still exist and typically have status `exited`. `start` restarts those exact containers. If no changes need to be applied, this workflow fits pausing a stack and resuming it later.

You can compare container IDs before and after:

~~~bash
docker compose ps -q db
docker compose stop
docker compose start
docker compose ps -q db
~~~

For a container that is only stopped and started, the ID remains unchanged because the container object was never deleted. If the container was recreated by another command in between, that no longer holds.

### Case 2: Remove Containers and Recreate

~~~bash
docker compose down
docker compose ps -a
docker compose start
~~~

After `down`, the project's containers are gone; therefore, `start` **cannot recreate the stack on its own**. The appropriate approach is:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

After `up`, DB and Adminer are recreated with new container IDs. The named volume `db_data` typically remains because `down` **keeps named volumes by default**, allowing DB data to continue being used. Compose-managed networks are recreated if they were removed.

### Resource Lifecycle Table

| Command | Containers | Compose-Managed Networks | Named Volumes | Application Data |
| --- | --- | --- | --- | --- |
| `create` | Created, not running | Prepared as needed | Created/attached as needed | No data written by a running app yet |
| `start` | Starts existing containers | Uses containers' existing networks | Uses configured mounts | Preserved per current storage state |
| `up -d` | Creates/starts/recreates as needed | Creates/reuses as needed | Creates/reuses as needed | Named volumes retain data unless deleted |
| `stop` | Stops, keeps containers | Kept | Kept | Preserved on volumes |
| `down` | Removes containers | Removes removable project networks | **Kept by default** | Usually preserved if stored on named volumes |
| `down --volumes` | Removes containers | Removes project networks | **Removes declared named volumes and related anonymous volumes** | Can cause **unrecoverable data loss** if not backed up |

Do not run `docker compose down --volumes` on an environment containing data you need to keep. In practice, if you want to completely reset a database to test from scratch, decide deliberately and back up if necessary. By default, `down` does not delete secret files on the host or local images.

## 8. Experiment E: Edit Configuration and Check Which Command Applies It

Once the container has been created with port `8080`, edit the line in `.env`:

~~~dotenv
ADMINER_PORT=8081
~~~

Then run:

~~~bash
docker compose config
docker compose stop adminer
docker compose start adminer
docker compose ps
~~~

`docker compose config` now shows the **desired** host port as `8081`. However, `start adminer` starts the old container with its previously created port mapping, so it still uses the old `8080` mapping. This is a classic example of **the Compose file changing while the actual container has not changed**.

Apply it with:

~~~bash
docker compose up -d
docker compose ps
docker compose port adminer 8080
~~~

Compose can now recreate the Adminer container and map the host port to the new value, expected to be `127.0.0.1:8081`. Verify the new URL in your browser. The same applies to changes in image, environment, mounts, healthcheck, and service configuration that require recreation.

**Distinguish configuration updates from DB data:** changing `DB_USER`, `DB_NAME`, or the password file after PostgreSQL has already initialized the volume does not automatically change users/databases/passwords inside the existing data. The initialization variables of the official PostgreSQL image primarily take effect when the data directory is empty. To modify DB data, use SQL/migrations or administrative procedures—do not use `up` as a command to alter database contents.

### When Is `create` Needed Again?

If you want to prepare containers according to new YAML **without running the application yet**, you can use `docker compose create` to prepare and inspect state. However, controlling whether existing containers are recreated or preserved requires checking options like `--no-recreate` and `--force-recreate` supported by your Compose version. For the standard need of **applying configuration and running**, `up -d` communicates intent most clearly. `start` is the clear command when **no update is required**.

## 9. Real-World Failure Scenarios and Appropriate Commands

| Scenario | Recommended Command/Check | Reason |
| --- | --- | --- |
| Freshly cloned repository, no containers yet | `docker compose config -q`, then `up -d` | Need to create and run the application. |
| Want to prepare containers and inspect them before processes run | `docker compose create`, `ps -a`, `docker container inspect` | Only creates; does not serve HTTP/DB yet. |
| Just ran `docker compose stop`, no config edits | `docker compose start` | Containers still exist, just need to be started again. |
| Just ran `docker compose down`, want to run again | `docker compose up -d` | `down` removed the containers; `start` does not create new ones. |
| Changed port/entrypoint/image variables in Compose YAML | `docker compose up -d` | Need to reconcile and potentially recreate containers. |
| Standing up stack for integration tests needing a healthy DB | `up -d --wait`, `ps`, `logs` | Wait for running/healthy signals before running business tests. |
| Container running but healthcheck unhealthy | `docker compose ps -a`, `logs db`, `exec db ...` | Must diagnose the DB; `start` does not fix failing healthchecks. |
| DB loses connection after Adminer is already running | App logs, connection retries, healthchecks | `depends_on` does not replace runtime recovery mechanisms. |
| Want to clean up containers while keeping the DB | `docker compose down` | Keeps named volumes by default. |
| Want to wipe all lab data | Check volumes/back up first; only when intentional run `down --volumes` | Avoid accidental data loss. |

### Observe Instead of Guessing

Use these commands when an operation does not produce the expected result:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker compose ls
~~~

- `config` helps verify the **current Compose model**.
- `ps -a` shows **actual container state**; distinguish created, running, exited, and health.
- `logs` explains why DB/web processes fail to start or exit.
- `ls` helps verify whether you are looking at the right Compose project.

You can compare container names or IDs before and after `up` using `docker compose ps -q <service>` to confirm whether a container was replaced. When working with multiple projects, use `docker compose -p <project> ...` consistently to avoid inspecting or modifying the wrong resources.

## 10. Common Misconceptions

**Misconception 1: “`create` already opened the web port because the container has a `ports` configuration.”** A container with `HostConfig.PortBindings` that is not yet running has no web application serving. Creating a container and starting its process are two separate steps.

**Misconception 2: “`start` is a short version of `up`.”** `start` only starts existing containers. `up` can also create and recreate containers to match a new Compose model.

**Misconception 3: “Editing `.env` and running `start` is enough.”** Environment variables and port mappings are baked into the container configuration when it is created. You need `up` to apply changes that require recreation.

**Misconception 4: “`down` is the same as `stop`.”** `stop` preserves containers; `down` removes containers and project-created networks, though it keeps named volumes by default. That difference determines whether `start` can still run.

**Misconception 5: “`running` means `healthy`.”** Running means the container process is active; healthy means the healthcheck succeeded. A service can be running yet unhealthy.

**Misconception 6: “`up -d` watches and fixes every change forever.”** `up` applies state at the time it is invoked; editing YAML is not automatically deployed once the command finishes. Docker Engine has restart policies and apps can have retries, but they serve a different purpose than a continuous reconciliation loop.

**Misconception 7: “Recreating a container deletes all data.”** Data in a container's writable layer can be lost when the container is replaced, whereas data in a named volume is preserved if the volume is not deleted and the service reattaches to the same volume. Distinguish **container lifecycle** from **data lifecycle**.

## 11. Self-Check Hands-On Exercises

Perform these sequentially with the `compose-lifecycle-lab` stack:

1. **Distinguish model and runtime.** Before running, use `docker compose config -q` and `config --services`. Why can't these commands make `http://localhost:8080` work yet?
2. **Create without running.** Run `docker compose create` then `ps -a`. Record the status of `db` and `adminer`. Why isn't `docker compose exec db ...` appropriate at this moment?
3. **Start existing containers.** Run `start`, then `ps` and logs. Distinguish PostgreSQL's `running` state from the `pg_isready` check. State the expected behavior of `depends_on`/healthcheck during startup.
4. **Stop and start.** Note the container ID of `db`, run `stop` then `start`, and compare the ID again. Why does it usually stay the same?
5. **Down and start.** Run `down` then `start`. Explain why you cannot restore the stack with `start` and use `up -d` instead. Check whether the named volume still exists.
6. **Edit configuration.** Change `ADMINER_PORT` to `8081`, try `stop adminer`/`start adminer`, and observe the port. Next, run `up -d` and observe the difference.
7. **Persistent data.** Create a test table/record in PostgreSQL, run `down` then `up`; explain why the record remains if the volume is preserved. State the risk of running `down --volumes`.

Example data creation (assuming `demo`/`demo_db` are still used):

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS lifecycle_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO lifecycle_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM lifecycle_probe;"
~~~

The output contains the row `id = 1` when the existing volume is reused. If data existed before this lab and you are using a different project name, avoid running cleanup commands on an unverified project.

**Completion criteria:** you can accurately predict which operation creates containers, which only starts containers, and which can recreate them to apply YAML; explain the `created`/`running`/`healthy`/`exited` states; and select the right command to resume or rebuild a stack without unintended data loss.

## Key Takeaways

The three core commands express three different intents: **`create` prepares unstarted containers; `start` runs existing containers; `up` creates, updates when needed, and runs services per the current Compose model**. `stop` keeps containers so `start` works; `down` removes containers so `up` is needed to recreate them. Stable application operation also depends on networks, volumes, secrets, healthchecks, connection handling, image configuration, and actual data. When state is unclear, compare `docker compose config` with `docker compose ps -a` and `logs` before deciding what to do.
