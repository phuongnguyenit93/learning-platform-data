# Stopping Applications and Distinguishing Keeping Containers from Removing Resources

## Lesson Objectives

In the **First Compose App** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you have seen how Docker Compose describes and runs multi-container applications through services, networks, volumes, and environment configuration. When you need to wrap up a practice session, perform service maintenance, or clean up a test environment, the next step is choosing the **right way to stop the application**.

After this lesson, you can:

- Distinguish `docker compose stop`, `start`, `up`, `down`, and `down -v`.
- Explain what happens to containers, networks, volumes, images, and data after each command.
- Stop and restart a stack **without losing existing containers**, or tear down the stack to recreate it from configuration.
- Verify for yourself whether Redis data persists or is lost when stopping, removing containers, and deleting volumes.
- Choose the appropriate command during application development or integration test environment cleanup.

**Main idea:** *Stopping a container process* differs from *removing a container*; *removing a container* in turn differs from *deleting data in a volume*. These three actions do not have the same consequences.

## 1. Looking at the Resources Compose Creates

Suppose `compose.yaml` describes two services `web` and `cache`, a default network, and a named volume for Redis. When you run:

~~~bash
docker compose up -d
~~~

Compose can create and start these resources:

| Resource | Role | Does It Remain If Containers Are Stopped? |
| --- | --- | --- |
| **Container** | An instance created from an image to run each service; has states like `running`, `exited`, etc. | **Yes**, transitions to a stopped state |
| **Project network** | Allows services to communicate with each other by service name | **Yes** |
| **Named volume** | Stores data outside the container's writable layer, e.g., Redis data at `/data` | **Yes** |
| **Image** | Template used to create containers, e.g., `redis:7-alpine` | **Yes** |
| **Bind mount** | A path or file on the host machine mounted into the container | **Yes**, original files on the host remain |
| **Container writable layer** | File changes existing only inside the container, outside volumes/bind mounts | **Yes if container is kept; lost when container is removed** |

Compose identifies the set of resources to manage based on the *project*. A project name can be set via `name:` in YAML, the `-p` flag, or `COMPOSE_PROJECT_NAME`; if unset, Compose infers it from the directory context. Therefore, always run commands in the **right project** to avoid thinking volumes or containers were "lost" because another project name was used accidentally.

### Lifecycle Diagram

~~~mermaid
flowchart TD
    A["docker compose up -d<br/>Containers running"] -->|"docker compose stop"| B["Containers stopped<br/>Containers / network / volume remain"]
    B -->|"docker compose start"| A
    A -->|"docker compose down"| C["Containers and network removed<br/>Named volume remains"]
    B -->|"docker compose down"| C
    C -->|"docker compose up -d"| A
    A -->|"docker compose down -v"| D["Containers, network,<br/>and Compose-managed volumes removed"]
    B -->|"docker compose down -v"| D
    D -->|"docker compose up -d"| E["New containers and new volume<br/>Old data in volume is lost"]
~~~

The diagram shows the case of **volumes created by Compose without `external: true`**. External volumes, bind mounts, and images follow separate rules explained in later sections.

## 2. `docker compose stop`: Stop Services While Keeping Containers

~~~bash
docker compose stop
~~~

This command stops the project's running service containers **without removing** them. Compose keeps the related resources so they can be started again:

- Containers remain in the `exited` state, with their existing configuration and writable layer preserved.
- Networks created by the project remain.
- Named/anonymous volumes and the data inside them remain.
- Images remain on the machine.
- Application processes stop running; TCP ports on the host that containers were listening on are released.

Example after `up -d`:

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
~~~

`docker compose ps -a` lets you see stopped containers. `docker compose start` starts **those exact existing containers**, without creating new ones. It is suitable when you want to pause a practice session and resume later with the exact same configuration and containers.

You can act on a single service without stopping the entire stack:

~~~bash
docker compose stop web
docker compose start web
~~~

The remaining services can keep running. However, if they depend on `web`, the overall application may temporarily stop working properly; keep `depends_on`, healthchecks, and application reconnection logic in mind.

**Important limitation:** `docker compose start` does not create containers that do not exist yet, nor does it automatically apply new changes to `compose.yaml`, images, or container environment variables. If configuration changed, normally use `docker compose up -d` so Compose reconciles configuration and recreates containers when needed.

### Graceful Shutdown and Timeout

Normally, Docker asks the main process inside a container to shut down gracefully before forcefully terminating it if the timeout expires. You can set the wait duration at execution time:

~~~bash
docker compose stop --timeout 30
~~~

Or configure `stop_grace_period: 30s` on a service in YAML when an application needs time to close connections or flush data. For databases, queue workers, or services writing files, graceful shutdown reduces the risk of incomplete operations.

## 3. `docker compose down`: Stop and Remove Containers/Networks

~~~bash
docker compose down
~~~

Unlike `stop`, `down` **stops and then removes the project's service containers** and non-external networks managed by Compose, including the default network.

By default, `down` **does not remove**:

- Named volumes declared in the `volumes:` section of the Compose file.
- Anonymous volumes, although old anonymous volumes **are not automatically reattached** to new containers on `up`.
- Volumes and networks declared with `external: true`.
- Data/files in host bind mounts.
- Pulled or built images, unless an image-removal option is added.

As a consequence, after `down`, `docker compose start` **cannot restart the old stack** because the containers have been removed. To run again, containers must be recreated:

~~~bash
docker compose down
docker compose up -d
~~~

With named volumes preserved, new containers can reattach the old volumes and continue using the data. By contrast, any files written **only to the container's writable layer** rather than a volume/bind mount are lost when the container is removed.

> **Note on logs:** `docker compose logs` reads logs from existing containers. When `down` removes containers, the old containers are no longer there to inspect with this command; if you need to investigate issues, save important logs or ship logs to a centralized collector before tearing down the stack.

## 4. `docker compose down -v`: Also Remove Project Volume Data

~~~bash
docker compose down --volumes
# Short form:
docker compose down -v
~~~

`-v` instructs Compose to additionally remove:

1. **Named volumes** declared in the `volumes:` section of the Compose file and managed by the project.
2. **Anonymous volumes** attached to the removed containers.

This normally **permanently deletes application data in those volumes**: databases, persisted caches, uploaded files, etc. A subsequent `up -d` creates new volumes initialized with default image or application data.

Items that `down -v` **does not automatically remove** include: `external: true` volumes (not owned by Compose), host bind-mount directories, and images (unless `--rmi` is passed). If a volume is still in use by another container, Docker may also refuse to remove it.

**Do not use `down -v` as a default cleanup step** on stacks with important data. Check the Compose file, project name, attached volumes, and backups before running it. In integration testing environments requiring clean data on every run, `down -v` can be the right choice if test data can be regenerated.

## 5. Command Comparison Table

The following table assumes the stack was created with `up`, has a default network, and has a Compose-managed named volume `cache_data` that is not external.

| After Execution | `stop` | `down` | `down -v` |
| --- | --- | --- | --- |
| Running service processes | Stopped | Stopped | Stopped |
| Service containers still exist | **Yes**, stopped state | **No** | **No** |
| Container writable layer | **Kept** | **Lost** | **Lost** |
| Project default network | **Kept** | **Removed** | **Removed** |
| Named volume `cache_data` | **Kept** | **Kept** | **Removed** |
| Data inside named volume | **Kept** | **Kept** | **Lost** |
| Anonymous volume | **Kept and reusable with old container** | **Usually remains, but not auto-reattached to new container** | **Removes volumes attached to removed containers** |
| Host bind-mount data | **Kept** | **Kept** | **Kept** |
| Images | **Kept** | **Kept** | **Kept** |
| Command to bring app back up | `docker compose start` | `docker compose up -d` | `docker compose up -d`, volume data reset |

Some related commands that are easy to confuse:

| Command | When to Use? | Key Difference |
| --- | --- | --- |
| `docker compose up -d` | Create and run stack or apply new configuration | May recreate containers when configuration/image changes |
| `docker compose start` | Start already-created containers that are stopped | Does not create new containers |
| `docker compose stop` | Pause operation while keeping containers | Does not remove resources |
| `docker compose restart` | Restart existing containers | Does not automatically apply Compose file edits |
| `docker compose down` | Tear down stack while preserving named volume data for rebuild | Removes project containers/networks |
| `docker compose down -v` | Reset stack and project-managed volume data | Can cause data loss |
| `docker compose rm` | Remove **stopped service containers** | Not equivalent to `down`: project network may remain; `rm -v` affects anonymous volumes |
| `docker compose pause` / `unpause` | Temporarily freeze/resume processes | Different from `stop`; container remains in paused state |

## 6. Hands-On Practice: Observing Redis Data Across Three Ways of Ending

The exercise below uses a two-container application consisting of **Nginx** as `web` and **Redis** as `cache`. The configuration includes a default network, a named volume, port mapping, and a healthcheck. Redis enables AOF to save data under `/data`, making it clear to observe the difference between preserving and deleting volumes.

**Prerequisites:** Docker Engine/Desktop running, terminal able to invoke `docker compose version`, internet access to pull images on first run, and host port 8088 free. Use a separate practice directory to avoid mixing with other projects.

### Step 1: Create `compose.yaml`

~~~yaml
name: compose-stop-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "8088:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    stop_grace_period: 30s

volumes:
  cache_data:
~~~

Why `cache_data:/data`? Because Redis writes AOF files into `/data`, the named volume `cache_data` allows data to live independently of container lifecycles. Compose also creates a default network for the project; on that network, services can connect to one another via hostnames `web` or `cache` if the application is configured to use them.

Run all commands below **in the directory containing `compose.yaml`**. If a project named `compose-stop-lab` already exists on your machine, change the `name:` field to a unique name before starting.

### Step 2: Start the Stack and Write Data

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_state "du-lieu-can-giu"
docker compose exec cache redis-cli GET lesson_state
~~~

Expected result: `PING` returns `PONG`, `SET` returns `OK`, `GET` returns `"du-lieu-can-giu"` (quote formatting depends on `redis-cli` version). Visiting `http://localhost:8088` shows the default Nginx page.

Use these commands to inspect containers and resources belonging to the project without confusing them with other projects on the same Docker Engine:

~~~bash
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=compose-stop-lab
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
~~~

### Step 3: `stop` Then `start` — Keep Existing Containers

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
docker compose exec cache redis-cli GET lesson_state
~~~

Observations:

- Right after `stop`, containers still appear in `ps -a` but are not running; services no longer handle requests.
- `start` starts the old containers.
- `GET lesson_state` still returns `"du-lieu-can-giu"` because both containers and volume are intact.

Try stopping only the frontend and starting it again:

~~~bash
docker compose stop web
docker compose ps -a
docker compose start web
~~~

Redis can keep running while `web` is stopped. This shows why acting on a single service is sometimes preferable to stopping the whole application.

### Step 4: `down` Then `up` — New Containers, Data Remains

~~~bash
docker compose down
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=compose-stop-lab
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
~~~

At this point `docker compose ps -a` lists no containers for the project; the project's default network has been removed. **The named volume is still listed**.

Start again and query:

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET lesson_state
~~~

Expected result is still `"du-lieu-can-giu"`. Compose creates new containers and a new network, but reattaches the `cache_data` named volume preserved across `down`.

If at this step you ran `docker compose start` right after `down`, the command could not bring up the stack because the old containers were removed. That scenario sharply distinguishes `start` from `up`.

### Step 5: `down -v` Then `up` — Data Is Deleted

**Perform this only on the `compose-stop-lab` project above with disposable test data.**

~~~bash
docker compose down -v
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
docker compose up -d
docker compose exec cache redis-cli GET lesson_state
~~~

Expected result: the `lesson_state` key **is gone** (Redis normally prints `(nil)`). Reason: `down -v` deleted the old named volume; `up` then created a fresh empty volume.

Clean up the resources created after finishing the practice session:

~~~bash
docker compose down -v
~~~

**Takeaway from the experiment:** Redis data surviving `down` is not because Redis "remembers" the old container, but because **the named volume was kept and attached to the new container**.

## 7. Choosing Commands for Real-World Scenarios

| Need | Common Command | Reason |
| --- | --- | --- |
| Take a break from studying and resume with the same containers | `docker compose stop` → `start` | Keeps containers, writable layer, and volumes |
| Temporarily stop one service for testing | `docker compose stop web` → `start web` | Other services do not have to stop |
| Edit YAML/image and reapply the stack | `docker compose up -d` | Evaluates changes and recreates containers as needed |
| Tear down dev stack to free containers/network, keeping database | `docker compose down` | Named volumes remain for rebuilding |
| Wipe test data and build a clean environment from scratch | `docker compose down -v` → `up -d` | Resets Compose-managed named/anonymous volumes |
| Remove only stopped containers, keeping project network | `docker compose rm` | Removes stopped containers without tearing down the whole project |
| Clean up stack images as well | Consider `docker compose down --rmi ...` | **Not** default `down` behavior; assess whether images are used elsewhere |

In integration environments, services often have **dependencies, environment variables, secrets, and persistent data**. Running `down -v` on a stack with PostgreSQL/MySQL/Redis or file-storing apps can erase irreproducible state. Always distinguish regenerable test data from data that must be kept, and ensure vital data lives in controlled named volumes/bind mounts with proper backups.

## 8. Common Misconceptions and Troubleshooting

### "I ran `stop`, so why doesn't `docker ps` show the containers?"

`docker ps` shows only running containers by default. Check stopped containers with:

~~~bash
docker compose ps -a
docker ps -a
~~~

The first filters within the Compose project; the second checks the Docker Engine. After `down`, containers are removed so they appear in neither list.

### "I ran `start` after `down`, and the app didn't come up"

`start` only starts **existing** containers. After `down`, run:

~~~bash
docker compose up -d
~~~

### "I ran `down`, yet `docker volume ls` still shows a volume?"

That is the default behavior: `down` keeps named volumes and does not actively delete anonymous volumes. If you want to delete **disposable test data**, you can use `down -v` while the stack is still managed with the right project and Compose file. Do not run volume-deletion commands carelessly in environments with real data.

### "I ran `down -v`, yet the data directory on the host is still there?"

If Compose uses a bind mount like `./db-data:/var/lib/postgresql/data`, that is a **host directory**, not a Docker named volume. `down -v` does not delete host directories. Similarly, volumes declared with `external: true` are not owned by Compose and are not removed by `down -v`.

### "I ran `stop`, edited `compose.yaml`, then ran `start` — why hasn't the config changed?"

`start` reuses the old container. Instead run:

~~~bash
docker compose config
docker compose up -d
~~~

Compose re-evaluates configuration and recreates containers when needed. For services with important data, verify volumes are mounted in the right place before allowing recreation.

### "`down` then `up`, yet old data disappeared even without `-v`?"

Possibilities to investigate:

1. The application wrote data into the container's writable layer, **not** into a volume/bind mount.
2. Data resided in an anonymous volume, so the new container **did not automatically reattach** the old volume.
3. The project name or volume name changed, causing the new container to use a different named volume.
4. The mount path changed; the application wrote to a different path.
5. The application itself initialized/cleared data on startup, not `down` directly.

Inspect YAML, `docker compose config`, `docker volume ls`, and startup logs before concluding Docker deleted a volume.

### "Is stopping the app with Ctrl+C the same as `down`?"

When running in **attached mode**:

~~~bash
docker compose up
~~~

Pressing Ctrl+C causes Compose to stop the containers running in that attached session; the basic behavior is like **stopping**, not removing containers and deleting volumes. With `docker compose up -d`, the command exits after startup and containers keep running in the background, so closing the terminal is not equivalent to `down`.

## 9. Self-Check Knowledge Quiz

1. After `docker compose stop`, which command starts **the exact same old containers** again? **Answer:** `docker compose start`.
2. To remove containers and networks while keeping the database in a named volume, which command do you choose? **Answer:** `docker compose down`.
3. To reset test data in a named volume and start fresh from scratch, which commands do you choose? **Answer:** `docker compose down -v`, followed by `docker compose up -d`.
4. Does `docker compose down` remove the `redis:7-alpine` image? **Answer:** Not by default; images are only removed with an appropriate option, such as `--rmi`.
5. Why does `down` keep anonymous volumes yet `up` may no longer see old data? **Answer:** Anonymous volumes have no stable name for Compose to automatically reattach to newly created containers.

**Rule of thumb:** to **pause and reuse existing containers**, choose `stop/start`; to **tear down and rebuild while keeping persistent data**, choose `down/up`; only when you truly want to **erase Compose-managed volume data**, use `down -v`.

## References

- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/) and [`docker compose start`](https://docs.docker.com/reference/cli/docker/compose/start/): stopping/starting existing containers.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): resources removed by default, `-v`, `--rmi`, external volumes/networks.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): creating, starting, and recreating containers when configuration changes.
- Docker Docs — [`docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/): removing stopped containers and anonymous volume rules.
- Docker Docs — [Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): distinguishing `up`, `run`, `start`.
- Docker Docs — [Compose Quickstart](https://docs.docker.com/compose/gettingstarted/): example of Redis data persisting after `down` and resetting with `down -v`.
