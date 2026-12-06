# Distinguishing Regular `down` from `down --volumes`

## Objectives and Context

In the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we use Docker Compose to build and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. After a development or integration-testing session, you need to clean up containers and networks—sometimes **preserving the database**, and other times **wiping all test data to start fresh**.

Two commands look nearly identical:

~~~bash
docker compose down
docker compose down --volumes
~~~

Yet the impact on data is enormous. `docker compose down` stops and removes containers along with project-managed networks within its default scope, while **not deleting named volumes**. The `--volumes` flag (shorthand `-v`) additionally requests deleting **named volumes declared in the Compose model's `volumes:` section** and **anonymous volumes attached to removed containers**.

**Warning:** If volumes hold a database, uploaded files, or critical state, `down --volumes` can cause irreversible data loss if no backup exists.

After this lesson, you will be able to:

- Describe accurately which resources `down` and `down --volumes` remove versus keep.
- Distinguish **named volumes**, **anonymous volumes**, **bind mounts**, **container writable layer** data, and **external volumes**.
- Predict which data survives an `up → down → up` cycle and which disappears after `down -v`.
- Explain why an anonymous volume may **still exist after `down` yet fail to reattach automatically** when creating new containers.
- Run inspection commands checking Compose models, project labels, mounts, and volumes before deleting anything.
- Practice a **Redis + Alpine writer** stack to verify all three storage types.
- Choose safe stack-cleanup strategies for dev/CI, multi-project setups, and data requiring backups.

## 1. Distinguishing `stop`, `down`, and `down --volumes`

First, consider a Compose project containing `api`, `cache`, and the default network.

| Command | Containers of current services | Compose-managed networks | Named volumes in `volumes:` | Data in container writable layer |
| --- | --- | --- | --- | --- |
| `docker compose stop` | **Kept**, only stops processes | Kept | Kept | Kept because containers are not removed |
| `docker compose start` | Restarts stopped containers | Continues using existing resources | Kept | Kept |
| `docker compose down` | **Stopped and removed** | **Removes** default and non-external model networks | **Kept** | **Lost** with removed containers |
| `docker compose down --volumes` | **Stopped and removed** | **Removes** like `down` | **Deletes** named volumes within option scope | **Lost** with removed containers |

Read the table together with these exceptions:

- By default, `down` handles containers of **services currently defined in the Compose model**. Containers from older services removed from the model may be **orphans**; cleaning them up requires `--remove-orphans`.
- Networks/volumes declared `external: true` have lifecycles **outside the project**; Compose does not remove them with `down` or `down --volumes`.
- **Anonymous volumes** are not deleted by `down` by default, yet can be deleted by `down --volumes` if attached to containers removed by `down`.
- **Bind mounts** point to host paths, not Docker-managed volumes deleted by `down -v`; files in host directories are not deleted.
- Neither command deletes images by default: managing images requires separate actions/flags such as `--rmi`.

`-v` and `--volumes` are **two spellings of the same flag on `docker compose down`**:

~~~bash
docker compose down -v
docker compose down --volumes
~~~

They are not two different deletion levels. When you see `-v` in `docker run -v source:target`, that is a **volume-mount flag** on a different command—do not confuse it with `down`'s volume-deletion flag.

## 2. Know Exactly Where Data Lives

Compose offers several data storage mechanisms. Without knowing which mount holds your data, it is easy to misread the outcome of `down`.

### 2.1. Named Volume: Stable Name, Reusable

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

- `cache_data` is the **logical name** in the Compose file.
- If the project name is `store_dev`, Docker typically creates physical volume `store_dev_cache_data`, unless an explicit name or `external` is configured.
- `/data` is the volume path mounted **inside the Redis container**.
- Provided Redis actually writes data to `/data`, the volume preserves those files across container removal and recreation.

When `docker compose down` removes the Redis container, the named volume retains a stable name so the next `up` reattaches it. With `down --volumes`, `cache_data` in `volumes:` falls within the deletion scope.

**"Mounted a volume" does not prove the app writes to that mount.** If the application writes to `/tmp` instead of `/data`, that data will still be lost with the container under both forms of `down`.

### 2.2. Anonymous Volume: Holds Data Without a Stable Logical Name

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /scratch
~~~

`- /scratch` is a volume mount specifying only the **target path**, with no source name. Docker creates an **anonymous volume** with a random name and mounts it at `/scratch`.

Keep two facts in mind simultaneously:

1. When a container is removed with `docker compose down`, the anonymous volume **is not deleted by default**.
2. Because it has no stable name in the Compose model, the next `up` **does not automatically reattach the old volume**; a new anonymous volume may be created and old files will not appear in the new container.

Therefore, never conclude "data was deleted from Docker Engine" simply because `cat /scratch/file.txt` finds nothing after `down → up`. The data may still sit inside an **old unreferenced anonymous volume**.

If data must be reused easily, choose a **named volume** or a bind mount with an explicit path.

### 2.3. Bind Mount: Stored at a Host Path

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./host-data:/host-data
~~~

`./host-data` is resolved relative to the Compose file context. Contents written to `/host-data` by the container reside in that host directory.

- `docker compose down` **does not delete** `./host-data` directories or files.
- `docker compose down --volumes` also **does not delete** those directories or files.
- However, applications or users **can still edit or delete** bind mount contents through other actions. The fact that `down -v` does not delete bind mounts does not mean bind mounts are automatically safe or backed up.

On Docker Desktop, paths and mount permissions go through the host OS filesystem integration layer; if permission or file-sharing errors arise, resolve them separately.

### 2.4. Container Writable Layer: Unprotected by Volumes

If a program saves `/tmp/report.txt` while `/tmp` **has no mount**, the file sits in the container's writable layer.

- `stop` keeps the container, so the file remains.
- `start` reuses the container, so the file can remain.
- `down` removes the container, so the file disappears with it.
- `down --volumes` also removes the container, so the file disappears with it.

Whether **`--volumes` is passed only determines whether in-scope Docker volumes are also deleted**; it never protects writable-layer data when the container is removed.

### 2.5. External Volume: Independent Lifecycle

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - shared_data:/data

volumes:
  shared_data:
    external: true
    name: shared-redis-data
~~~

In this example, a volume named `shared-redis-data` **must already exist**; Compose does not auto-create external volumes. Neither `down` nor `down --volumes` **deletes** a volume declared `external: true`.

Do not confuse `external: true` with a standalone `name:`:

~~~yaml
volumes:
  cache_data:
    name: shared-redis-data
~~~

**Without `external: true`**, `name:` sets the exact physical name **without prepending a project prefix**, yet the volume remains a Compose-managed resource. Because it is declared under `volumes:`, `down --volumes` can request deleting it. Sharing an identical explicit `name:` across projects risks accidental data sharing and accidental deletion; never treat `name:` as deletion protection.

## 3. Outcomes Matrix by Data Location

Assume the stack has the declared mounts properly configured and commands run against **the right project**.

| Where data is stored | `stop → start` | `down → up` | `down --volumes → up` |
| --- | --- | --- | --- |
| Compose-managed named volume `cache_data:/data` | Kept | **Kept, automatically reattached** | **Deleted then recreated**, old data lost unless restored |
| Anonymous volume `/scratch` | Kept | Old volume remains yet **not auto-reattached**; usually gets a fresh mount | Anonymous volume attached to removed container is **deleted**; next `up` gets a new mount |
| Bind mount `./host-data:/host-data` | Kept | **Kept**, same host path | **Kept**, not deleted by `down -v` |
| Unmounted file `/tmp/report.txt` | Kept | **Lost** because container is removed | **Lost** because container is removed |
| Volume `external: true` | Kept | **Kept** | **Kept** because externally managed |

The `down → up` column assumes the project name, volume name, mount paths, and data source configuration stay consistent. Changing `-p`, `volumes.*.name`, or mount targets can make Compose use a different volume; old data may not be deleted, merely **no longer mounted in the right place**.

### Why Does `down --volumes` Not Necessarily "Wipe Every Volume of the Project"?

This flag has a specific scope:

- Deletes **named volumes declared in the current model's `volumes:` section**.
- Deletes **anonymous volumes currently attached to containers removed by `down`**.
- **Does not delete external volumes**.
- **Does not clean up** anonymous volumes left stranded by earlier `down` runs; they are no longer attached to the containers being removed.
- **Does not delete** old volumes no longer declared in the active Compose model merely because their names resemble the project.
- **Does not delete bind mounts** or any data at host paths.

If a volume is still used by a container outside the command's scope, Docker may refuse to delete it because it is in use. That does not remove the requirement to verify ownership and backups before issuing any destructive command.

## 4. Lifecycle Diagram of a Named Volume

~~~mermaid
flowchart TD
    A["compose.yaml<br/>volumes: cache_data:"] --> B["docker compose up -d"]
    B --> C["Redis container + data volume"]
    C --> D{"Cleanup command?"}
    D -->|"docker compose stop"| E["Keeps container, network, volume"]
    E --> F["docker compose start"]
    F --> C
    D -->|"docker compose down"| G["Removes container and network<br/>Keeps cache_data"]
    G --> H["docker compose up -d"]
    H --> I["New container reattaches<br/>old cache_data"]
    I --> C
    D -->|"docker compose down --volumes"| J["Removes container/network<br/>and requests deleting cache_data"]
    J --> K["docker compose up -d"]
    K --> L["Creates fresh volume<br/>No old data"]
~~~

This guides cleanup choices:

- **Update containers, keep the database:** use `down` without `-v`, or let `up` perform appropriate recreation.
- **Reset test data completely:** consider `down -v` **only after** verifying scope and confirming data is disposable.
- **Keep containers for fast restarts:** use `stop`/`start`.

## 5. Easily Confused Syntax and Flags

### Regular `down`

~~~bash
docker compose down
~~~

Compose stops and removes service containers in the current model along with regular project-managed networks. It **keeps named volumes** and anonymous volumes by default, though old anonymous volumes lack a persistent identifier for the next `up` to reattach.

### `down --volumes` / `down -v`

~~~bash
docker compose down --volumes
# Equivalent:
docker compose down -v
~~~

In addition to stopping/removing containers and networks, Compose deletes volumes within the flag's scope. This is **not** a "network-only cleanup" command and should never be used out of habit when data must be preserved.

### `down --remove-orphans` Is Different

~~~bash
docker compose down --remove-orphans
~~~

This option additionally removes containers for services **no longer defined in the current model** that belong to the same Compose project. It is **not equivalent** to `--volumes`. Combining flags:

~~~bash
docker compose down --remove-orphans --volumes
~~~

carries both the risk of removing orphan containers and the risk of deleting in-scope volumes. Evaluate **both** impacts, especially when `-f` combinations or profiles change.

### `down --rmi` Is Also Independent

~~~bash
docker compose down --rmi local
~~~

`--rmi` controls removing images per supported mode, **not `--volumes`**. Image removal options do not preserve or delete volume data on their own; never guess a flag's behavior from similar-looking names.

### `docker compose up -V` Differs from `down -v`

`up -V` (or `up --renew-anon-volumes`) requests creating fresh **anonymous volumes** instead of carrying over old containers' anonymous volumes during recreation. It is **not** a command to delete named volumes like `down --volumes`. When preserving a database in a named volume, never confuse these two data types.

## 6. Before Deleting: Identify the Exact Project and Volumes

Inputs to a `down` command include **Docker context, project name, Compose file list, profiles, and environment variables**. If `up` used `-p store_dev` and `down` omits `-p`, you may target a different project or mistakenly think data disappeared.

### Read-Only Checks

~~~bash
docker context show
docker compose ls --all
docker compose -p store_dev config --quiet
docker compose -p store_dev config --volumes
docker compose -p store_dev config
docker compose -p store_dev ps -a
~~~

- `config --volumes` prints **logical volume names declared in the model**; it does not prove all data lives solely in those volumes.
- Full `config` reveals `volumes:`, `external: true`, `name:`, bind mounts, service mount paths, and interpolated values.
- `ps -a` shows service containers including stopped ones, confirming you are managing the right project.
- If the stack started with multiple `-f` files, `--profile`, or `--env-file`, pass **those exact options** during inspection and cleanup.

### Inspecting Real Volumes on Docker Engine

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=store_dev"
~~~

Compose typically attaches `com.docker.compose.project` and `com.docker.compose.volume` labels to **Compose-managed named volumes**. External or anonymous volumes may not appear under this filter as expected. Therefore, **never rely solely on label filter output** to claim you have seen all data.

Once you know the physical volume name, inspect it:

~~~bash
docker volume inspect store_dev_cache_data
~~~

This is an **example name**; substitute the real name. `inspect` displays `Name`, `Driver`, `Mountpoint`, labels, and other volume attributes; `Mountpoint` is Docker's managed data location, not a path to modify or delete directly from the host shell.

### Inspecting Exact Container Mounts

If containers are still active, get the ID:

~~~bash
docker compose -p store_dev ps -q cache
~~~

With the actual ID returned:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination .Source}}{{end}}' <CONTAINER_ID>
~~~

Reading the output:

- `Type=volume`, `Name=store_dev_cache_data`, `Destination=/data`: Redis named volume.
- `Type=volume`, `Name=<random-string>`, `Destination=/scratch`: anonymous volume.
- `Type=bind`, `Destination=/host-data`: bind mount; inspect `Source` for the actual host directory.

**Replace placeholders only after observing real IDs/names.** Never run deletion commands using guessed names.

## 7. Lab: Proving `down` vs. `down --volumes` with Real Data

This lab creates a two-service stack:

- **`cache`** running Redis with AOF enabled, mounting **named volume `cache_data`** at `/data`, with a healthcheck.
- **`writer`** running Alpine, mounting an **anonymous volume** at `/scratch` and a **bind mount** at `/host-data`, waiting for Redis to become healthy.

We will write three kinds of data and compare two cleanup runs.

**Prerequisites:** Docker Engine/Desktop active, `docker compose version` working, ability to pull Redis/Alpine images. Create a **dedicated lab directory**, avoiding project names used by other environments. Never use real data.

### Step 1: Create the Lab Directory and `compose.yaml`

Create `host-data` alongside `compose.yaml` (e.g., via `mkdir host-data`). This makes the bind mount clearly observable.

~~~text
down-volumes-lab/
├── compose.yaml
└── host-data/
~~~

Create `compose.yaml`:

~~~yaml
name: down-volumes-lab

services:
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

  writer:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do sleep 60; done"]
    volumes:
      - /scratch
      - ./host-data:/host-data
    depends_on:
      cache:
        condition: service_healthy

volumes:
  cache_data:
~~~

The lab does not publish Redis ports to the host; `writer` needs no host ports either. Because both services share the project's default network, `cache` would be reachable by hostname if needed. Here, however, `writer` exists strictly to **observe mounts**, not to run Redis logic.

**Note on Redis data:** `--appendonly yes` enables Redis AOF; the official Redis image uses `/data` for storage. Tests also invoke `SAVE` to write a snapshot, clearly demonstrating persistence across container recreation. This does not replace production backups.

### Step 2: Validate Configuration and Start

~~~bash
docker compose config --quiet
docker compose config --volumes
docker compose config
docker compose up -d
docker compose ps
~~~

`config --volumes` should list logical name `cache_data`. Under `services.writer.volumes`, `config` also shows the `/scratch` and `/host-data` mounts.

Compose creates the project's default network, named volume `down-volumes-lab_cache_data`, and a randomly named anonymous volume attached to `writer`.

### Step 3: Write Data into All Three Storage Types

Write to Redis:

~~~bash
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_key "named-volume-survives"
docker compose exec cache redis-cli SAVE
docker compose exec cache redis-cli GET lesson_key
~~~

Expected output: `PONG`, `OK`, `OK`, `"named-volume-survives"`.

Write files to the anonymous volume and bind mount:

~~~bash
docker compose exec writer sh -c "echo anonymous-first > /scratch/run.txt"
docker compose exec writer sh -c "echo bind-kept > /host-data/keep.txt"

docker compose exec writer cat /scratch/run.txt
docker compose exec writer cat /host-data/keep.txt
~~~

The two `cat` commands print `anonymous-first` and `bind-kept` respectively.

**Note:** You can open `host-data/keep.txt` directly on the host to inspect its contents. Conversely, do not touch Docker's internal storage directories for named/anonymous volumes from the host.

### Step 4: Record Volumes Before Cleanup

~~~bash
docker volume ls --filter "label=com.docker.compose.project=down-volumes-lab"
docker volume inspect down-volumes-lab_cache_data
docker compose ps -q writer
~~~

Using `writer`'s container ID, inspect its mounts:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <WRITER_CONTAINER_ID>
~~~

You should see:

~~~text
volume  <anonymous-volume-name>   /scratch
bind                                 /host-data
~~~

Line order and spacing are illustrative; `Name` for the bind mount may be empty. **Record the real name of the anonymous volume** mounted at `/scratch` to compare after `down`. Do not use placeholder text in subsequent commands.

### Step 5: Run `down` **Without** `--volumes`

~~~bash
docker compose down
docker compose ps -a
docker volume inspect down-volumes-lab_cache_data
~~~

Expected:

1. Containers `cache` and `writer` plus the default network are removed within Compose scope.
2. `docker compose ps -a` no longer shows the two service containers.
3. Inspecting named volume `down-volumes-lab_cache_data` **still succeeds**.
4. `host-data/keep.txt` on the host still exists.
5. The anonymous volume recorded in Step 4 **may still exist** even though no container uses it.

To confirm the fifth point, run:

~~~bash
docker volume inspect <RECORDED_ANONYMOUS_VOLUME_NAME>
~~~

If the volume still exists, metadata is returned; this does not mean the next `up` will automatically reconnect to it.

### Step 6: Bring Up Again After `down` to See Which Data Reattaches

~~~bash
docker compose up -d

docker compose exec cache redis-cli GET lesson_key
docker compose exec writer cat /host-data/keep.txt
docker compose exec writer sh -c "if test -e /scratch/run.txt; then echo found-old-file; else echo new-anonymous-volume; fi"
~~~

Expected results:

| Location | Result |
| --- | --- |
| Redis in named volume `cache_data` | `"named-volume-survives"` |
| Bind mount `host-data/keep.txt` | `bind-kept` |
| Anonymous mount `/scratch/run.txt` | `new-anonymous-volume` — did not automatically reattach old volume |

Do not misread `new-anonymous-volume` as Docker deleting the old volume. The old volume may still exist on the host with a random name, **simply not automatically reattached**.

That is the difference between **physical existence** and **automatic reuse**. For important data, anonymous volumes are unsuitable as sole storage.

### Step 7: Prepare Data to Verify `down --volumes`

Write fresh data in the **new containers**:

~~~bash
docker compose exec cache redis-cli SET lesson_key "will-be-removed"
docker compose exec cache redis-cli SAVE
docker compose exec writer sh -c "echo anonymous-second > /scratch/run.txt"
docker compose exec writer cat /scratch/run.txt
~~~

Check the new `writer` ID and record the anonymous volume name **currently attached** at `/scratch`:

~~~bash
docker compose ps -q writer
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <NEW_WRITER_CONTAINER_ID>
~~~

This name will normally **differ from the anonymous volume recorded before the first `down`**.

### Step 8: Run `down --volumes` — Strictly in the Lab

After confirming this is a lab project and the Redis data can be discarded:

~~~bash
docker compose down --volumes
~~~

Equivalent:

~~~bash
docker compose down -v
~~~

**Run only one of the two lines—never run both thinking it "cleans harder".**

Verify:

~~~bash
docker compose ps -a
docker volume inspect down-volumes-lab_cache_data
~~~

Inspecting the named volume **is expected to fail** (usually reporting no such volume). That is the intended result when choosing to delete lab data.

If you recorded the anonymous volume name **attached in Step 7**, try:

~~~bash
docker volume inspect <STEP_7_ANONYMOUS_VOLUME_NAME>
~~~

This is also expected to fail because that anonymous volume belonged to the container removed with `--volumes`.

**However**, the older anonymous volume detached from the container back in Step 5 may **still exist**. `down --volumes` does not sweep and delete every unattached volume across Docker Engine.

Finally, `host-data/keep.txt` on the host should still contain `bind-kept`: bind mounts **are not deleted** by `--volumes`.

### Step 9: Bring Up Again to Confirm the Named Volume Was Reset

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET lesson_key
docker compose exec writer cat /host-data/keep.txt
~~~

Expected results:

- `GET lesson_key` returns `(nil)`, because Redis starts with a **fresh named volume** free of old data.
- `host-data/keep.txt` still contains `bind-kept`.
- `/scratch` receives yet another fresh anonymous volume.

At the end of the lab, if you do not want to keep the newly created Redis volume:

~~~bash
docker compose down --volumes
~~~

**Do not run `docker volume prune` to "clean up leftovers" without evaluating other projects' resources.** Pruning acts broadly across Docker Engine; leftover unused anonymous volumes must be identified individually before deliberate removal. `host-data/keep.txt` remains a host file and is not deleted by Compose.

## 8. When Should You Use Which Command?

| Need | Suitable command | Why |
| --- | --- | --- |
| Pause services to `start` the exact same containers later | `docker compose stop` | Preserves containers, writable layers, networks, and volumes |
| Shut down dev stack at day's end while keeping Redis/PostgreSQL | `docker compose down` | Removes containers/networks; keeps named volumes |
| Apply image/config changes while keeping data | `docker compose up -d` with accurate config | Compose can recreate containers while keeping proper mounts |
| Completely reset a test database when data loss is acceptable | `docker compose down --volumes` | Deletes model-declared named volumes and attached anonymous volumes |
| Remove containers for services deleted from YAML | Consider `--remove-orphans` after checking | Orphan cleanup, **distinct from deleting volumes** |
| External volume serving multiple stacks | Never delete via `down -v`; manage via separate policy | Compose does not own external volume lifecycles |
| Clean up images/build cache | Use controlled image/build cleanup tools | Unrelated to volume data |

**CI/integration tests:** `down -v` is useful so every test run starts with clean data, provided project names are unique, no shared volumes are used, and all test data is disposable. If CI runs concurrent jobs on one Engine, assign unique project names to prevent cross-job interference.

**Personal dev:** `down` is the safer default when keeping databases, though it does not replace backups. Volumes can still be lost via other commands, hardware failure, wrong Docker context, or application bugs.

**Staging/production:** never treat `down -v` as routine cleanup. Before any destructive step, require owner approval, verified backups/restores, and a rollback plan.

## 9. Things `down -v` Does Not Automatically Solve

### 9.1. Volume with a Name Shared Across Multiple Projects

Suppose two Compose projects use:

~~~yaml
volumes:
  database_data:
    name: central-database-volume
~~~

This is a **shared physical name** on Docker Engine without a project prefix. Without `external: true`, one project running `down -v` can request deleting that volume under its own model. If another container is actively using it, Docker may refuse deletion; if no container is currently attached, unintended data loss can still occur.

Prevention: use project-prefixed default named volumes for isolated instances, or `external: true` with dedicated ownership and backup processes when sharing is genuinely intended.

### 9.2. Changing the Project Name Makes Data "Disappear"

~~~bash
docker compose -p dev_alpha up -d
docker compose -p dev_alpha down
docker compose -p dev_beta up -d
~~~

Project `dev_beta` typically creates a **different** named volume from `dev_alpha`. If Redis in `dev_beta` returns `(nil)`, you cannot conclude `dev_alpha`'s data was deleted; check `dev_alpha_cache_data`. Always confirm the **project name** before running `down -v`.

### 9.3. Renaming Volumes or Changing Compose Files

If a volume was previously `old_db` and later YAML renames it to `db_data`, running `down -v` under the **new** model does not necessarily cover the old undeclared named volume. That can leave behind orphaned resources needing separate management, and is another reason **never to guess volume names for bulk deletion**.

When multiple Compose files, profiles, or `-f` flags exist, run `docker compose config` with **the exact matching configuration** before cleaning up.

### 9.4. Named Volumes Do Not Guarantee Backups or Application Compatibility

When upgrading Redis/PostgreSQL versions or changing data directory layouts:

- The volume may remain, yet the new image may require migration or refuse to read old data.
- A healthy healthcheck does not prove all data restored cleanly.
- If the app mounts a new path, it may be reading a **different volume** or blank data.
- `down -v` is not a data-repair tool; it merely deletes targeted resources.

Keep **backups, migrations, and restore testing** separate from container cleanup.

### 9.5. Stranded Anonymous Volumes

After repeated `down` calls without `-v`, unattached anonymous volumes can accumulate. A later `down -v` **does not automatically gather every old volume** to delete. Inventorying and reclaiming unused volumes should follow a dedicated policy that checks names, labels, and origins.

`docker volume prune` and `docker system prune --volumes` operate at **a broader Docker Engine scope** than one Compose project. Never use them as an unconditional substitute for `docker compose down`.

## 10. Safety Workflow Before Deleting Volumes

When asked to "reset the environment", proceed in order:

1. **Confirm Docker context**: are you connected to the right machine/Engine?
2. **Confirm project name**: are `-p`, `COMPOSE_PROJECT_NAME`, or `name:` set?
3. **Confirm Compose model**: exact `-f` files, profiles, interpolation sources, and `volumes:` section?
4. **Identify all relevant mounts**: named, anonymous, bind, external, and writable layer—where does real data reside?
5. **Confirm authorization to delete**: is this disposable test data or data that must be kept? Do other projects share the volume?
6. **Back up and restore-test if needed**: prefer native database/app mechanisms. A random file copy during live DB writes is not guaranteed consistent.
7. **Pick the smallest command meeting the goal**: `stop`, `down`, or `down --volumes`; never append `-v` out of habit.
8. **Inspect output and verify afterward**: `docker volume inspect`, `docker volume ls`, and appropriate application checks.

A pre-decision inspection suite:

~~~bash
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config --volumes
docker compose config
docker compose ps -a
docker volume ls
~~~

This is **not a dry run of `down -v`**: these commands simply reveal scope. Docker Compose has no universal dry-run mode guaranteeing prediction of every data effect of volume deletion. You must understand the exact model and live resources.

## 11. Common Errors and Remedies

| Symptom | Possible cause | Verification and remedy |
| --- | --- | --- |
| `down` then `up` Redis still has data | Named volume was kept and reattached | Normal behavior; check `volumes:`, `docker volume inspect` |
| `down --volumes` leaves Redis empty | Named volume deleted, next `up` created a fresh one | Expected for lab resets; restore from backup if real data lost |
| File in `/scratch` gone after `down → up` without `-v` | Old anonymous volume was not reattached | Check mounts/old volumes; use a named volume for persistence |
| File in `./host-data` persists after `down -v` | Bind mount, not a Compose-deletable volume | Not a bug; manage host directory separately |
| External volume remains after `down -v` | `external: true` delegates lifecycle ownership externally | Manage via external procedures; do not auto-delete |
| `down -v` did not delete an old project-labeled volume | Volume no longer in active `volumes:` or already detached from containers | Compare old/new models, mounts, labels, and ownership |
| Volume fails to delete with `volume is in use` | Another container still mounts the volume | Check consuming containers; never force-remove without knowing owner |
| Changing `-p` starts app as if data is empty | New named volume created for new project | Check both project and actual volume names before claiming data loss |
| `down` kept volume yet DB still errors | App writes wrong path, image upgrade, migration, or permissions | Check logs, mount paths, schemas, and backups |
| After `down -v`, image files still exist | Original files live in image or are recreated on startup | Distinguish image layers from volume-written data |
| `docker volume ls` has many odd-named volumes | Accumulated anonymous volumes from prior containers | Inspect via `docker volume inspect`; avoid reckless bulk pruning |
| Need to recover data deleted by `down -v` | Volume was deleted; no reliable undelete exists | Use tested backups if available; stop overwriting resources |

### Distinguishing "Data Not Visible" from "Data Deleted"

To diagnose accurately, ask:

- Does the volume still exist according to `docker volume inspect`?
- Is the new container mounting **the exact old volume**?
- Does the application write to that exact path?
- Could data have been re-copied/re-initialized from the image into a newly created empty volume?
- Did project name, directory, or Compose files change, pointing to a different mount source?

Only after checking these should you conclude data was genuinely deleted by `--volumes`.

## 12. Knowledge Check

**Q1.** After `docker compose down`, is a named volume `cache_data` declared in top-level `volumes:` deleted by default?  
**Answer:** No. Standard containers and networks are removed, while named volumes remain.

**Q2.** Does `docker compose down -v` differ from `docker compose down --volumes`?  
**Answer:** No. `-v` is the short flag for `--volumes` on the same command.

**Q3.** On `down --volumes`, which volume types are within deletion scope?  
**Answer:** Named volumes declared in top-level `volumes:` of the active model and anonymous volumes attached to removed containers. External volumes are not deleted.

**Q4.** Why can a file in an anonymous volume vanish from the new container after `down → up` even without `--volumes`?  
**Answer:** The old anonymous volume is not automatically reattached. It may still exist on Docker Engine, while the new container receives a fresh volume.

**Q5.** Does `down -v` delete files inside a host directory `./uploads` bind-mounted into a container?  
**Answer:** No. Bind mounts are managed as host paths and lie outside `down -v`'s deletion scope.

**Q6.** Will an unmounted file `/tmp/result.json` survive `down`?  
**Answer:** No. Once the container is removed, its writable layer is lost as well, even without `-v`.

**Q7.** A volume specifies `name: shared-db` **without** `external: true`. Is it protected from `down -v`?  
**Answer:** No. `name:` only sets the physical name; the volume can still fall within Compose's deletion scope.

**Q8.** A project switches from `-p dev_a` to `-p dev_b` and Redis returns `(nil)`. Can you conclude `dev_a`'s volume was deleted?  
**Answer:** No. Typically the new project uses a different named volume; inspect the old volume first.

**Q9.** To keep containers so you can `start` them again later, should you use `stop` or `down`?  
**Answer:** `stop`, because `down` removes containers and standard networks.

**Q10.** Can `down -v` be used as a routine cleanup step on a production database?  
**Answer:** No. It is a data-destructive operation; production requires backups, migrations, ownership checks, and explicit approvals.

**Key Takeaway:** `down` removes **containers + networks** while keeping named volumes; `down --volumes` additionally requests deleting **declared named volumes + attached anonymous volumes**. Bind mounts and external volumes remain governed by separate mechanisms; container writable layer data is lost under **both** forms of `down`.

## References

- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): default scope, `-v/--volumes`, `--remove-orphans`, external networks/volumes, and anonymous volume caveats.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): creating/recreating containers and preserving mounted volumes.
- Docker Docs — [Compose file reference: Volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, `external`, `name`, labels, and volume sharing.
- Docker Docs — [Docker storage: Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, mounts, and lifecycles.
- Docker Docs — [Docker storage: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths and implications when containers write files.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--volumes` to list logical volume names in the model.
- Docker Docs — [`docker volume inspect`](https://docs.docker.com/reference/cli/docker/volume/inspect/) and [`docker volume ls`](https://docs.docker.com/reference/cli/docker/volume/ls/): verifying volumes before/after cleanup.
- Docker Docs — [Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): difference between project-scoped cleanup and Engine-wide pruning.
