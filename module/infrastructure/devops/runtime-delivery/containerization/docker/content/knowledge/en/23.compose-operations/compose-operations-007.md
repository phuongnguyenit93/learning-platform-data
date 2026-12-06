# Stopping a Project with stop vs. Tearing Down Resources with down

After running `docker compose up -d`, you may want to pause the system to save resources or wait for your next practice session. Another time, you need to remove a review environment from the Docker host to free containers and networks. These two scenarios **should not rely on the same command out of habit**: `docker compose stop` and `docker compose down` have different impact scopes.

**Core rule:** `stop` **stops** existing containers while **preserving them** so `start` can resume them; `down` **stops and removes** service containers and Compose-managed networks within its default scope. Neither command **deletes named volumes by default**. However, adding `down -v` can permanently delete data inside scoped named volumes.

This lesson belongs to the **Compose Operations** chapter of the Docker module. It connects container lifecycles, writable layers, named/anonymous volumes, bind mounts, networks, images, healthchecks, and CI/CD workflows. You will practice answering for yourself: after each command, **does the container ID still exist, do the IP/network still exist, which files survive, and how do you bring it back up?**

> **Lab scope:** Uses Docker Compose v2 on Docker Engine or Docker Desktop with Linux containers; host commands are written for Bash/Linux/macOS/WSL. All example resources use project `ops-stop-down-lab`. Practice only in a learning environment; never run `down -v`, `--remove-orphans`, or `--rmi all` against shared data. This lesson does not require creating or deleting module files beyond the assigned Markdown/YAML.

## 1. Exact Definitions: `stop` and `down`

```bash
# Stop running service containers in the project without removing them.
docker compose stop

# Stop and remove service containers along with Compose-managed networks.
docker compose down
```

Per Docker Docs:

- `docker compose stop` stops running containers **without deleting them**. You can run `docker compose start` to resume **the exact existing containers**.
- `docker compose down` stops and removes containers for the configured services and removes Compose-managed networks within command scope, including the default network if used. **External networks** are not removed.
- By default, `down` **does not remove named volumes or anonymous volumes**. However, anonymous volumes lack stable names for a subsequent `up` to automatically reattach.
- `down` **does not remove images** used to create containers by default. Only explicit image-removal flags widen that scope.

```mermaid
flowchart TD
    U["docker compose up -d<br/>Create and run services"] --> R["RUNNING containers<br/>networks/volumes attached"]
    R -->|"docker compose stop"| S["STOPPED containers<br/>still exist"]
    S -->|"docker compose start"| R
    R -->|"docker compose down"| D["Containers removed<br/>project network torn down"]
    S -->|"docker compose down"| D
    D -->|"docker compose up -d"| N["New containers created<br/>old named volumes can reattach"]
    D -.-> V["Named volumes kept by default<br/>bind sources stay on host"]
    D -. "down -v can delete named/anonymous volumes" .-> X["Data loss risk"]
```

Because `down` alters **container identity**, not merely whether the app is running, choose the command based on lifecycle intent and data-retention requirements.

## 2. Impact Scope Comparison Table

| Component | `docker compose stop` | `docker compose down` (without `-v`) |
| --- | --- | --- |
| Main process in container | Requested to stop | Requested to stop before teardown |
| **Service container** | **Preserved**, transitions to stopped/exited | **Removed** per project teardown scope |
| Container ID | Kept intact for `start` | Old ID gone; `up` creates a new ID |
| Writable layer | **Intact** on the stopped container | **Lost** when container is removed |
| Compose-managed named volume | Preserved | **Preserved** by default |
| Anonymous volume | Remains attached to stopped container | Usually still exists, yet not auto-reattached on next `up` |
| Bind mount | Definition/attachment kept with container | Container removed; **host files remain** unless deleted separately |
| Project networks | Still exist | Default and Compose-managed networks removed where possible |
| External networks/volumes | Not removed | **Not removed** by Compose `down` |
| Local images | Preserved | Preserved by default |
| Port publishing | Container stopped, so nothing serves via mapping | Container and its mapping are removed |
| `docker compose start` | Works on existing containers | Cannot recreate removed containers; needs `up` |
| Container-attached logs | Container remains inspectable/readable per log driver | Container and local logs gone; central logs separate per config |

Data behavior entries reflect **default behavior**. In real systems, apps can delete files during shutdown, volume drivers can vary, hosts can fail, or admins can delete resources directly. Never treat "preserves volumes" as equivalent to having backups or immunity to data loss.

### 2.1. Mnemonic

- **`stop` = power off the machine while keeping the machine and its container disk** ready to power back on.
- **`down` = dismantle the virtual machine/containers and project networks**, while keeping persistent volumes by default.
- **`down -v` = dismantle scoped volumes too**: treat as a data-destructive operation.

This analogy is conceptual only; Docker containers are not full VMs, and filesystem layers have their own rules.

## 3. Distinguishing Adjacent Commands: `up`, `start`, `restart`, `stop`, `down`

| Command | Primary Action | When to Use |
| --- | --- | --- |
| `docker compose up -d` | Creates/starts services; can **recreate** when config or image changes | Deploying, initial run, applying configuration changes |
| `docker compose start` | Starts **existing stopped containers**; creates no new containers | Resuming a project after `stop` |
| `docker compose restart` | Restarts service containers; **does not apply Compose config changes** | Restarting processes/containers when creation config hasn't changed |
| `docker compose stop` | Stops containers; **does not remove** | Pausing an environment temporarily |
| `docker compose down` | Stops/removes containers and Compose-managed networks | Ending a project lifecycle or performing a clean recreate |
| `docker compose rm` | Removes **stopped service containers**; own scope options | Cleaning up stopped containers, not tearing down the whole project |
| `docker compose kill` | Sends forced stop signal (default `SIGKILL`) | Controlled emergency stop, not a substitute for normal shutdown |

**Editing `environment:`, `ports:`, `volumes:`, or `networks:` in `compose.yaml` and calling `start`/`restart` does not recreate containers with the new config.** Use `docker compose up -d` when Compose should reconcile the model and recreate changed containers.

`docker compose up -d` also leaves containers untouched when nothing changed, so do not assume every `up` wipes writable layers. To force recreation for testing, pass `--force-recreate`—only when accepting that writable-layer-only data will be lost.

## 4. `stop` and `down` Differ Immediately in `docker ps`

For a service named `app`:

```bash
# State after up.
docker compose ps

# Stop containers while preserving them.
docker compose stop
docker compose ps -a

# Stopped/exited containers remain visible.
docker compose start
docker compose ps

# Tear down the project.
docker compose down
docker compose ps -a
```

After `stop`, containers still appear in `docker compose ps -a` and `docker ps -a`, whereas plain `docker ps` only lists running containers. After `down`, containers within teardown scope no longer appear.

**Why pass `-a`?** Looking only at `docker ps` after `stop` can trick you into thinking containers were deleted. `docker ps -a` distinguishes **exited** from **nonexistent**.

## 5. Lab: Building One Project with Multiple File Storage Locations

We use a Compose project with two services:

- `app`: long-running BusyBox with a **named volume** at `/data`, a **bind mount** at `/hostdata`, and an **anonymous volume** at `/scratch`; it also writes an unmounted file under `/tmp` to represent the writable layer.
- `helper`: long-running BusyBox to observe that `stop app` stops only **one service** without forcing `helper` to stop.

Test files are created **by the container during the lab**, not baked into the Docker image. They serve purely to observe storage lifecycles and contain no sensitive data.

### 5.1. Prepare the Lab Directory and Compose File

Create a **new dedicated lab directory** and `cd` into it. In Bash:

```bash
mkdir -p ./ops-stop-down-host
```

Create `compose.yaml`:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      # Named volume; automatically gets project prefix on creation.
      - ops-lab-data:/data
      # Bind mount to host directory inside the lab directory.
      - ./ops-stop-down-host:/hostdata
      # Anonymous volume; Docker assigns the name.
      - /scratch

  helper:
    image: busybox:1.36
    command: ["sleep", "3600"]

volumes:
  ops-lab-data: {}
```

No `networks:` block is needed, as Compose creates a default project network. **Declare no `ports:`**: the lab serves no HTTP and needs no host ports open.

**Project naming safety:** Pass `-p ops-stop-down-lab` in all commands below. Before `up`, verify no other user's project or named volume already uses that name:

```bash
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker volume ls --filter name=ops-stop-down-lab
docker network ls --filter name=ops-stop-down-lab
```

If an existing project or volume with data belongs to someone else, **pick another project name and update it consistently across every command**—never overwrite someone else's resources for a lab. `docker compose config` validates configuration without creating containers.

### 5.2. Launch and Write Markers to Each Location

```bash
docker compose -p ops-stop-down-lab up -d

docker compose -p ops-stop-down-lab ps
docker volume ls --filter name=ops-stop-down-lab
docker network ls --filter name=ops-stop-down-lab

# Write to writable layer, named volume, bind mount, and anonymous volume.
docker compose -p ops-stop-down-lab exec -T app sh -c \
  'printf "writable-layer\n" > /tmp/layer-only.txt; printf "named-volume\n" > /data/named.txt; printf "host-bind\n" > /hostdata/bind.txt; printf "anonymous-volume\n" > /scratch/anonymous.txt'
```

Read back the results:

```bash
docker compose -p ops-stop-down-lab exec -T app sh -c \
  'cat /tmp/layer-only.txt; cat /data/named.txt; cat /hostdata/bind.txt; cat /scratch/anonymous.txt'

# The bind-mounted file also appears on the host inside the lab folder.
cat ./ops-stop-down-host/bind.txt
```

Expected:

```text
writable-layer
named-volume
host-bind
anonymous-volume
host-bind
```

**Note:** `/tmp` in this lab's BusyBox image **is not configured as a tmpfs mount**. Thus `/tmp/layer-only.txt` resides in the container's writable layer here, not tmpfs. On other images or setups with a dedicated `/tmp` mount, behavior can differ; always inspect actual `.Mounts`.

### 5.3. Record Container ID and Anonymous Volume Name

In the **same Bash terminal**:

```bash
APP_ID_BEFORE="$(docker compose -p ops-stop-down-lab ps -q app)"

ANON_BEFORE="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  "$APP_ID_BEFORE")"

printf 'Container before stop: %s\n' "$APP_ID_BEFORE"
printf 'Anonymous volume before stop: %s\n' "$ANON_BEFORE"

docker inspect --format '{{json .Mounts}}' "$APP_ID_BEFORE"
```

`APP_ID_BEFORE` is the `app` service container ID; `ANON_BEFORE` is the random Engine-generated name of the anonymous volume mounted at `/scratch`. **Keep both variables in your terminal** to compare after `stop` and `down`.

If `ANON_BEFORE` is empty, do not run volume deletion commands later. Check `docker inspect` and verify the Compose file truly declares `- /scratch`.

## 6. Experiment A — `stop` Preserves Containers and Data

Stop the entire project:

```bash
docker compose -p ops-stop-down-lab stop

docker compose -p ops-stop-down-lab ps -a
docker inspect --format \
  'id={{.Id}} status={{.State.Status}}' \
  "$APP_ID_BEFORE"

docker network inspect ops-stop-down-lab_default
docker volume inspect ops-stop-down-lab_ops-lab-data
```

Key observations:

1. `app` and `helper` **stopped**; containers remain inspectable.
2. `APP_ID_BEFORE` remains a valid ID, unchanged by `stop`.
3. Network `ops-stop-down-lab_default` still exists on Docker Engine. Stopped container endpoints may appear differently depending on driver/state; do not infer availability from seeing an IP alone.
4. Named volume `ops-stop-down-lab_ops-lab-data` and the old anonymous volume still exist.
5. Host directory `./ops-stop-down-host` was not deleted by Docker.

**Subtle point:** While stopped, network connections and processes are inactive, yet the container's **network membership definition** is retained for restarting. Do not confuse "container isn't serving HTTP" with "project network was deleted."

### 6.1. Use `start` to Resume the Exact Old Containers

```bash
docker compose -p ops-stop-down-lab start

APP_ID_AFTER_START="$(docker compose -p ops-stop-down-lab ps -q app)"

printf 'Before: %s\nAfter:  %s\n' "$APP_ID_BEFORE" "$APP_ID_AFTER_START"

docker compose -p ops-stop-down-lab exec -T app sh -c \
  'cat /tmp/layer-only.txt; cat /data/named.txt; cat /hostdata/bind.txt; cat /scratch/anonymous.txt'
```

Expected: **container IDs before and after `start` match**, and all four files survive. Because it is **the same container**, the old writable layer and volume mounts are reused.

Even if `sleep 3600` ran to completion and exited, `start` can still start the existing container again; inspect `docker compose ps -a` to see why a service stopped.

### 6.2. Stop Just One Service

```bash
docker compose -p ops-stop-down-lab stop app

# App stopped; helper was not stopped by this command.
docker compose -p ops-stop-down-lab ps -a

docker compose -p ops-stop-down-lab start app
docker compose -p ops-stop-down-lab ps
```

`stop app` operates **per service**, unlike bare `stop` in this lesson (which stops running services across the project). Targeting a single service is handy for pausing a worker while keeping other components up; however, dependencies/traffic can still be disrupted and require traffic draining beforehand.

## 7. Experiment B — `down` Removes Containers and Networks; Which Data Survives?

Ensure Section 6 is complete and **an `app` container is running normally**. Record its ID:

```bash
APP_ID_BEFORE_DOWN="$(docker compose -p ops-stop-down-lab ps -q app)"
printf 'Container before down: %s\n' "$APP_ID_BEFORE_DOWN"

# Tear down only this project, WITHOUT -v.
docker compose -p ops-stop-down-lab down

docker compose -p ops-stop-down-lab ps -a
docker network ls --filter name=ops-stop-down-lab
docker volume ls --filter name=ops-stop-down-lab
cat ./ops-stop-down-host/bind.txt
```

Expected results:

- Project containers `app` and `helper` **are removed**, so `APP_ID_BEFORE_DOWN` can no longer be inspected. `docker compose ps -a` lists none of the old service containers.
- Default network `ops-stop-down-lab_default` **is removed**, unless held open by an external endpoint or teardown error.
- Named volume `ops-stop-down-lab_ops-lab-data` remains because **`-v` was not used**.
- The host bind source **still holds `bind.txt`**.
- Old anonymous volume `ANON_BEFORE` normally **still exists** (Docker does not remove it by default), yet has no stable reference in the Compose file to reattach automatically.
- Image `busybox:1.36` remains in the local image store if pulled earlier.

**Do not conclude writable-layer files survived merely because volumes survived.** `/tmp/layer-only.txt` belonged to the removed container, not any named volume or bind mount in the lab.

### 7.1. Bring It Back `up`: New Container and Divergent Data

```bash
docker compose -p ops-stop-down-lab up -d

APP_ID_AFTER_DOWN="$(docker compose -p ops-stop-down-lab ps -q app)"
ANON_AFTER_DOWN="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  "$APP_ID_AFTER_DOWN")"

printf 'Old container: %s\nNew container: %s\n' \
  "$APP_ID_BEFORE_DOWN" "$APP_ID_AFTER_DOWN"
printf 'Old anon volume: %s\nNew anon volume: %s\n' \
  "$ANON_BEFORE" "$ANON_AFTER_DOWN"

docker compose -p ops-stop-down-lab exec -T app sh -c \
  'test ! -e /tmp/layer-only.txt && echo "writable-layer-gone"; cat /data/named.txt; cat /hostdata/bind.txt; test ! -e /scratch/anonymous.txt && echo "new-anonymous-volume"'
```

Expected:

```text
writable-layer-gone
named-volume
host-bind
new-anonymous-volume
```

**Line-by-line explanation:**

1. `APP_ID_AFTER_DOWN` differs from `APP_ID_BEFORE_DOWN` because `down` deleted the old container and `up` created a new one. Its display name may look similar, yet the **ID is new**.
2. `/tmp/layer-only.txt` is gone because it was written in the old container's writable layer.
3. `/data/named.txt` survived because the same named volume reattached under logical name `ops-lab-data` and the unchanged project name.
4. `/hostdata/bind.txt` survived because the file resides on the host.
5. `/scratch/anonymous.txt` does not appear in the new anonymous volume. `ANON_BEFORE` may still exist in `docker volume ls` as an old unattached volume.

This is the key difference between `stop → start` and `down → up`: **the same process can run again, yet data stored solely inside the container filesystem does not persist once the container is deleted**.

### 7.2. What If a Different Project Name Is Used?

Suppose `ops-stop-down-lab_ops-lab-data` already exists, and next time you run `docker compose -p ops-stop-down-lab-new up -d`. Compose treats this as a **different project**, creating a separate network and named volume `ops-stop-down-lab-new_ops-lab-data`.

Thus **changing the project name does not resume the old environment**. Data in the old named volume is not migrated automatically. Meanwhile, bind path `./ops-stop-down-host` could still collide if both projects run from the same directory. Test a new project name in a separate lab only after checking to avoid conflicting bind paths.

## 8. `down` Options That Broaden Impact Need Careful Review

Per Docker CLI, the command syntax is:

```text
docker compose down [OPTIONS] [SERVICES]
```

Passing trailing `SERVICES` depends on the installed Compose CLI version; in most **full-project teardown** workflows, no service arguments are passed. This lab uses `down` without service arguments and **does not assume** how safe trailing service filters behave on any particular version.

| Option | Effect | Risk / Usage |
| --- | --- | --- |
| `down` | Removes scoped containers and networks; preserves volumes/images by default | Writable layer and local container logs are lost |
| `down -v` / `--volumes` | **Deletes named volumes declared in top-level `volumes:` and anonymous volumes attached to removed containers** | **Can wipe databases/uploads**; never use as routine cleanup |
| `down --rmi local` | Also removes service images without custom tags | Next startup may need to rebuild/pull |
| `down --rmi all` | Attempts to remove all images used by services | Can disrupt shared caches/other apps; use only when verified unused |
| `down --remove-orphans` | Removes containers carrying the project label whose service isn't in the current model | Risks deleting services belonging to another Compose file sharing the project name |
| `down -t SECONDS` | Sets shutdown wait timeout before forced kill | Too short disrupts writes/transactions |

**Distinguish two exceptions:**

- **External volumes and external networks** declared with `external: true` **are not deleted by `compose down`**, even with `-v`, because their lifecycle is managed externally. This does not protect them from direct `docker volume rm`/`docker network rm` commands by an authorized operator.
- **Bind mounts** reference files/directories on the Docker daemon host; `down -v` does not convert bind mounts into Docker volumes to delete host folders. Still, host data can be deleted by the app itself or non-Compose commands.

### 8.1. Why Is `down -v` Dangerous for Databases?

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: "example-only-not-a-real-secret"
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data: {}
```

This is merely a **volume illustration, not an operational PostgreSQL guide**; check data directory paths per your chosen Postgres image tag. On real deployments, `db-data` holds the project's database. Default `docker compose down` **preserves** the named volume; `docker compose down -v` **requests deleting the declared named volume** and all data inside it.

`down -v` has no Undo button. When resetting schemas or deploying new DB versions, use proper backups/migrations—**never delete the volume to "start fresh"** when data has value.

### 8.2. `down --rmi` Is Not a Default Deployment Step

Images are artifacts independent of containers. Normal `down` leaves images intact. `--rmi` extends cleanup to images; if another container uses the image or an image-retention policy applies, deletion can fail or break your ability to roll back.

**Never run `down --rmi all` on a shared host** just because old images appear in `docker image ls`. Image cleanup requires retention policies, digest/provenance checks, and consumer verification.

## 9. Shutdown Grace Periods: Both `stop` and `down` Can Wait

When a container is running, Compose normally tries stopping it gracefully using its configured stop signal/runtime mechanism and waits a window for the process to finish. If time expires before the process exits, the runtime forces termination. This grace window gives HTTP servers time to stop accepting requests, workers time to finish jobs, and databases time to flush data.

```bash
# Syntax example: allow services up to 30 seconds to shut down.
docker compose -p ops-stop-down-lab stop -t 30

# Down also supports timeout, yet REMOVES containers after stopping.
docker compose -p ops-stop-down-lab down -t 30
```

**Do not run both commands back-to-back if you only wanted to observe `stop`**: the second command destroys the existing containers. They are two syntax examples **for two different goals**.

In the Compose model, `stop_grace_period` and `stop_signal` express application shutdown requirements:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    stop_grace_period: 30s
    stop_signal: SIGTERM
```

These settings **do not magically make an app graceful**. PID 1 must handle the signal, stop taking new work, finish necessary cleanup, and exit cleanly. If the startup command is wrapped in a shell that fails to forward signals, the container may get force-killed at timeout expiry.

### 9.1. Data Consistency

`stop` avoids losing the writable layer, yet **is neither a backup nor an atomic snapshot**. An app might be mid-write when signaled or killed. `down` also stops processes first, though writable-layer data is discarded once containers are removed.

Databases require transactions, journaling, clean shutdowns, consistent backups, and restore testing. Never treat Compose printing `Stopped` as proof all transactions flushed safely.

## 10. When Should You Use `stop`, `start`, `down`, or `up`?

```mermaid
flowchart TD
    Q["What do you want to do with the Compose project?"] --> A{"Only pause temporarily<br/>and reuse old containers?"}
    A -->|"Yes"| STOP["docker compose stop"]
    STOP --> START["When resuming:<br/>docker compose start"]
    A -->|"No"| B{"Need to apply<br/>new image/config?"}
    B -->|"Yes"| UP["docker compose up -d<br/>Compose compares and recreates if needed"]
    B -->|"No"| C{"End deployment<br/>and tear down resources?"}
    C -->|"Yes"| DOWN["docker compose down<br/>preserves named volumes by default"]
    C -->|"No"| CHECK["Verify scope, data, and project name"]
    DOWN --> DATA{"Intend to delete volume data?"}
    DATA -->|"No"| KEEP["Do not pass -v"]
    DATA -->|"Yes, verified/backed up"| CLEAN["Intentional, approved<br/>volume deletion process"]
```

| Scenario | Usually Appropriate Choice | Why |
| --- | --- | --- |
| Pause lab today, resume tomorrow | `stop` then `start` | Keeps container IDs and writable layers |
| Pause worker while other services stay up | `stop worker` then `start worker` | Targets only the selected service |
| Edited `compose.yaml` and need to apply | `up -d` | Reconciles config and recreates on changes |
| End review environment, clean containers/networks | `down` | Removes runtime resources while keeping volumes if needed |
| Delete expired test data entirely | Separate volume cleanup or reviewed `down -v` | Data loss; requires explicit owner/retention |
| Host keeps images for rollback | Avoid passing `--rmi` out of habit | Preserves recovery artifacts |
| Service `unhealthy` yet process running | Diagnose healthcheck/app first | `stop`/`down` will not fix root cause automatically |

**Do not use `down` in place of `restart` just to "refresh a service"** without evaluating writable-layer data, IPs, port mappings, and active connections. When controlled recreation is needed, use Compose `up` deliberately and inspect mounted volumes.

## 11. Compose Project Names and the Risk of Touching the Wrong Environment

Project names are how Compose groups containers, networks, and named volumes. If two operators run `docker compose up` from two different folders while **sharing `-p` or `COMPOSE_PROJECT_NAME`**, they act on **the same project** via Docker daemon labels.

### 11.1. Use `-p` Consistently Across the Entire Lifecycle

```bash
# Example operations within the same project.
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker compose -p ops-stop-down-lab stop
docker compose -p ops-stop-down-lab start
docker compose -p ops-stop-down-lab down
```

If `up` used `-p app-staging` yet `down` defaulted to directory name `app`, teardown might do nothing to staging or tear down a completely different project. **Both project name and Compose file set (`-f`) must remain consistent** throughout the workflow.

### 11.2. Orphan Containers and `--remove-orphans`

When one project name is used across two configurations with **different service lists**, containers carrying the project label yet absent from the current file can be flagged as orphans. `down --remove-orphans` widens teardown to remove them.

Before using:

```bash
# Read-only inventory commands before removing anything.
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker ps -a --filter label=com.docker.compose.project=ops-stop-down-lab
docker network ls --filter label=com.docker.compose.project=ops-stop-down-lab
docker volume ls --filter label=com.docker.compose.project=ops-stop-down-lab
```

Never pass `--remove-orphans` just to silence a warning without confirming the orphan container isn't a valid service managed by another Compose file. It can delete valid containers from the same project when project naming is mishandled.

## 12. Which Data Needs Backing Up Before Teardown?

| Data / Metadata | `stop` | `down` | Protection Strategy |
| --- | --- | --- | --- |
| Database in named volume | Kept | Kept by default | App/DB backup and tested restore |
| Uploads in named volume | Kept | Kept by default | Backups, retention policy, and ACLs |
| Files only in writable layer | Kept on old container | **Lost** | Move critical data to volumes/bind mounts before teardown |
| Files on bind mount | Kept on host | Kept on host | Back up host path; avoid two environments writing the same path |
| Files in anonymous volume | Reattached on `start` | Volume may survive, not auto-remounted | Name volumes for reusable data; inventory random volumes |
| Files in tmpfs | **Lost on stop** | Lost | Never store recoverable state in tmpfs |
| Local container logs | Kept if container/driver remains | No longer accessible via deleted container ID | Ship logs centrally before cleanup |
| DNS names / container IPs | Container restarts on network | Containers/networks recreated on `up` | Use service names, retry/reconnect, never hardcode IPs |

**Especially for databases:** keeping data on a volume is necessary, not sufficient. Accidental volume deletion, host storage failure, inconsistent backups, or corruption still cause data loss. Before tearing down critical environments, verify backups, restores, migrations, and rollback plans.

### 12.1. If Someone Accidentally Ran `down` Without `-v`

Do not immediately create a blank volume with a guessed name. Investigate:

```bash
docker volume ls
docker volume inspect ops-stop-down-lab_ops-lab-data
docker compose -p ops-stop-down-lab config
```

If the old named volume still exists and Compose file/project name match, `docker compose up -d` normally creates new containers and reattaches the volume. However, **the old container's writable layer and local logs are permanently gone**. To roll back images, use controlled digests/tags rather than assuming `down` saved runtime state.

### 12.2. If Someone Accidentally Ran `down -v`

Once a named volume is removed, **there is no Docker Compose "undo `down -v`" command**. Immediately halt operations that could overwrite storage, notify administrators, and restore from existing backups/snapshots. Do not run `prune` commands or create countless new volumes guessing at data recovery.

Without reliable backups, never promise full data recovery; recoverability depends on storage backend, volume driver, filesystem, and subsequent writes.

## 13. Cases That Deviate from Default Outcomes

### 13.1. Shared or External Resources

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - shared:/data
    networks:
      - shared-net

volumes:
  shared:
    external: true
    name: approved-shared-data

networks:
  shared-net:
    external: true
    name: approved-shared-network
```

This is an **illustrative template**, requiring external volumes/networks pre-created by admins. Compose **does not create** missing external resources. `down` does not delete them during project teardown, yet other containers may still rely on them. Never delete external volumes/networks directly just to clean up one project.

### 13.2. Networks with Non-Project Endpoints

If a container outside the project was manually connected to a Compose-managed network, `down` can fail to remove that network because **active endpoints** remain. That is not a reason to run `docker network prune` or disconnect unknown containers blindly. Run `docker network inspect` and verify endpoint owners first.

### 13.3. Restart Policies and Healthchecks

`stop` is an operator-initiated stop. Docker restart policies and healthchecks have separate semantics; an `unhealthy` container can keep `running`, and standalone Docker does not auto-restart solely for a failing healthcheck. After `down`, the container no longer exists for a restart policy to apply.

Editing `healthcheck` or `restart:` in the Compose model normally requires `up` to update containers; `start` on old containers does not reload new creation settings.

## 14. Incident and Diagnostic Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `docker ps` hides container after `stop` | Container is in exited state | Use `docker compose ps -a` or `docker ps -a` |
| `docker compose start` says no containers | Project was `down`ed or never `up`ped | Run `docker compose up -d` to create |
| Files under `/tmp` remain after `stop`/`start` | Belonged to same container's writable layer | Expected behavior; don't rely on it across `down` |
| Files under `/tmp` vanish after `down`/`up` | Writable layer deleted with container | Use named volumes/bind mounts for persistent data |
| Named volume remains after `down` | `down` keeps volumes by default | Verify volume name and mounts; don't delete rashly |
| Anonymous volume "missing" after `down`/`up` | Old volume may remain yet wasn't reattached to new container | Locate old volume name; switch to named volume or migrate |
| `docker compose down` fails to delete project network | External endpoint attached, external network, or teardown error | `docker network inspect`, check ownership |
| `down -v` wiped database | Option requested volume removal | Halt writes, restore from backup per runbook |
| `up` after `stop` changed container ID | Compose detected config/image change and recreated | Check `config` and change history; contrast with `start` |
| `restart` ignored new environment variables | Restart does not update container definition | Run `up -d` to reconcile config |
| Service didn't stop within timeout | App ignored shutdown signal or had long jobs | Tune graceful shutdown / `stop_grace_period`; avoid cutting timeouts blindly |
| One `down` affected two projects | Shared project name or inconsistent `-f` list | Check `-p`, Compose config, labels, and orphans |
| Old logs unreadable after `down` | Local container logs removed with container | Ship logs before teardown; use central logging backend |
| Host port still occupied after stopping another service | Another container/project holds the same port | `docker ps`, identify exact container and owner |
| `down --rmi all` caused missing image later | Images were deleted per option | Rebuild/pull from trusted registry; verify digest/artifact |
| `stop` emptied tmpfs | tmpfs loses data once container stops | Never store persistent state in tmpfs |

### 14.1. Pre- and Post-Action Verification Flow

```mermaid
flowchart TD
    A["Preparing to stop/tear down project"] --> B["Confirm project name, -f, config"]
    B --> C["docker compose ps -a,<br/>inspect containers/networks/volumes"]
    C --> D{"Need to resume the exact same containers?"}
    D -->|"Yes"| E["stop then start"]
    D -->|"No"| F{"Is data inventoried and backed up?"}
    F -->|"No"| G["Halt destructive steps,<br/>check volumes and writable-layer files"]
    F -->|"Yes"| H["down without -v by default"]
    H --> I["Confirm project containers/networks removed,<br/>volumes properly preserved"]
    E --> J["Check PID/process,<br/>container ID, and app health"]
    I --> K["When needed: up -d + test<br/>DNS/data/application"]
```

**Read-only** inventory commands for the lab project:

```bash
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker ps -a --filter label=com.docker.compose.project=ops-stop-down-lab
docker network ls --filter label=com.docker.compose.project=ops-stop-down-lab
docker volume ls --filter label=com.docker.compose.project=ops-stop-down-lab
```

Inventory commands alone are insufficient to authorize deleting every resource: external volumes, bind paths, and non-Compose services may lack matching labels. In production, pair with manifests, backup inventories, and owner sign-off.

## 15. Cleaning Up the Lab Accurately and Within Scope

After Section 7, the project is running again from `up`. To clean up:

```bash
# Stop/remove app/helper and project network; KEEP volumes by default.
docker compose -p ops-stop-down-lab down

# Verify the named volume belongs to this lab before removing it individually.
docker volume inspect ops-stop-down-lab_ops-lab-data

# ONLY if certain you created this lab volume and no longer need its data:
docker volume rm ops-stop-down-lab_ops-lab-data
```

To clean up randomly named anonymous volumes, verify the exact `ANON_BEFORE` and `ANON_AFTER_DOWN` recorded in **the same Bash terminal**:

```bash
# Only use when variables were recorded from lab containers,
# are non-empty, and you verified they belong strictly to the lab.
printf 'old=%s new=%s\n' "$ANON_BEFORE" "$ANON_AFTER_DOWN"
docker volume inspect "$ANON_BEFORE"
docker volume inspect "$ANON_AFTER_DOWN"

# Once verified, remove only those two lab anonymous volumes:
docker volume rm "$ANON_BEFORE" "$ANON_AFTER_DOWN"
```

**Never run the anonymous-volume removal block if variables are empty or your shell session changed.** `docker volume rm` does not know which volumes belong to the lab; you must confirm exact names/IDs and ownership. If another container still mounts a volume, Docker will refuse deletion.

The host folder `./ops-stop-down-host` **is not deleted by `down`**, so remove it manually only once certain it belongs to the lab and is no longer needed. **Never run `docker volume prune` or `docker system prune`** on shared hosts.

## 16. Self-Assessment Questions and Exercises

### 16.1. Questions

1. What is the core difference between `docker compose stop` and `docker compose down`?
2. Why does `docker ps` omit containers after `stop` while `docker ps -a` shows them?
3. Does `docker compose start` create new containers? If containers were removed by `down`, which command brings them back?
4. Across `stop → start`, how do container IDs and writable-layer files behave?
5. Across `down → up`, why do writable-layer files vanish while named-volume files survive?
6. Are anonymous volumes always deleted by `down`? Why doesn't the next `up` automatically reattach the old one?
7. Which networks does `down` remove by default and which does it leave intact?
8. Which volume types does `down -v` remove? Are external volumes deleted?
9. How does `down --rmi all` differ in scope from `down`, and why shouldn't it run on every deployment?
10. Why doesn't `docker compose restart` apply new environment variables or mounts from `compose.yaml`?
11. How does `stop app` differ from `stop` with no arguments?
12. When a process receives `SIGTERM` and fails to exit in time, how does Compose handle timeout expiry?
13. Why avoid `--remove-orphans` if two Compose files might share the same project name?
14. If someone accidentally ran `down` without `-v`, which data can be recovered and which is lost?
15. Why does a named volume surviving `down` still not replace a database backup?
16. If a service is `unhealthy` while its process keeps running, does `down` fix the healthcheck root cause?

### 16.2. Hands-On Exercises

1. Run the `app` and `helper` lab. Write data across writable layer, named volume, bind mount, and anonymous volume.
2. Save `APP_ID_BEFORE`, then run `stop` and `start`. Prove the ID stayed identical and all four files survived.
3. Run `stop app` alone and verify `helper` stays `running`; then `start app`.
4. Run `down` without `-v`, and use `ps -a`, `network ls`, and `volume ls` to verify its impact.
5. Run `up -d` and record the new container ID and new volume name at `/scratch`. Compare every file.
6. Explain why the same named volume can be reused across two runs, yet changing project name creates a fresh volume.
7. Analyze on paper (without running) what happens if `-v`, `--rmi all`, or `--remove-orphans` is added to `down`.
8. Draft a CI review-environment teardown checklist covering project name, log artifacts, volumes, external dependencies, graceful shutdown, and cleanup.

## 17. References

- [Docker CLI — docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/): stopping service containers without removal, including `-t`.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): container/network removal scope, default volume preservation, external resources, `-v`, `--rmi`, `--remove-orphans`.
- [Docker CLI — docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/): starting only already-existing containers without creating new ones.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): build/(re)create/start and `--no-recreate`/`--force-recreate`.
- [Docker CLI — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restarting without applying Compose configuration changes.
- [Docker CLI — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/): removing stopped service containers; anonymous-volume deletion option.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, lifecycle, and management.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): default networks and project-scoped service discovery.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `stop_grace_period`, `stop_signal`, volume/network declarations, and restart policies.
- [Docker Compose — Project name](https://docs.docker.com/compose/how-tos/project-name/): choosing project names to avoid touching the wrong stack.
