# Evaluating the Impact of `--remove-orphans` Before Cleaning Up Containers

## Objectives and Context

In the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you use Docker Compose to declare and operate multi-container stacks: services, networks, volumes, environment variables, healthchecks, and dependencies. When modifying a stack's structure during development or integration testing, you may encounter warnings about **orphan containers** and suggestions to add `--remove-orphans`.

That option can **delete running containers**. Therefore, before using it to clean up an environment, you must clearly identify which containers are considered orphans, why they no longer belong to the current Compose model, and which data, logs, or tasks could be affected.

After this lesson, you will be able to:

- Explain accurately what an **orphan** means in the Docker Compose context.
- Recognize changes that cause an existing service container to be treated as no longer part of the current configuration.
- Distinguish `docker compose up --remove-orphans` from `docker compose down --remove-orphans`, and the effect of `-v`.
- Inspect **project name, Compose files, profiles, container labels, data, and volumes** before deleting.
- Practice a cycle of creating an orphan, observing the impact, intentionally removing the orphan, and verifying Redis keeps its data.
- Decide when to keep and when to remove orphans to avoid accidentally deleting resources still in use.

**Principle:** Seeing an orphan warning is a cue to **evaluate**, not proof that the container can be deleted safely.

## 1. What Is an Orphan Container in Compose?

An **orphan container** is a container Compose identifies as belonging to **the same project**, yet the service that created it **is no longer in the service set of the Compose model currently in use**.

For example, an initial configuration has three services:

~~~yaml
services:
  web:
    image: nginx:alpine

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do sleep 15; done"]

  cache:
    image: redis:7-alpine
~~~

Compose creates three containers under project `demo`: `demo-web-1`, `demo-worker-1`, `demo-cache-1`. Later, the development team removes `worker:` from `compose.yaml`, leaving only `web` and `cache`.

When using the **same project name** `demo` with the new configuration, Compose can detect `demo-worker-1` as an orphan. That container does not vanish automatically when you delete a YAML block. It can keep running, emitting logs, processing work, or holding local state.

~~~mermaid
flowchart TD
    A["Project demo before editing<br/>web + worker + cache"] --> B["Created containers<br/>demo-web-1, demo-worker-1, demo-cache-1"]
    B --> C["Edited Compose file<br/>only web + cache remain"]
    C --> D["Reconcile project demo<br/>against current service set"]
    D --> E["web, cache<br/>still declared"]
    D --> F["worker<br/>no longer in current model"]
    F --> G{"Use --remove-orphans?"}
    G -->|"No"| H["Container worker may still remain"]
    G -->|"Yes"| I["Compose removes container worker"]
~~~

**Orphan does not mean “stopped container”.** An orphan can be actively running. Nor is it **synonymous** with containers created by `docker run` or containers from another project: Compose relies on managed project/service metadata to determine processing scope.

### Key Identifying Labels

Compose-managed containers typically carry these labels:

| Label | Meaning |
| --- | --- |
| `com.docker.compose.project` | Compose project the container belongs to |
| `com.docker.compose.service` | Service name that created the container |
| `com.docker.compose.container-number` | Replica sequence number of the service container |

Labels let you inspect which project owns resources without relying on auto-generated container names. Project names must be chosen consistently; changing `-p` changes the scope of inspection and management.

## 2. Common Causes That Create Orphans

| Scenario | What Changed? | Question to Answer Before Deleting |
| --- | --- | --- |
| **Removing a service from YAML** | Previously had `worker`, now only `web`, `cache` | Is `worker` still processing jobs, writing files, or holding local state? |
| **Renaming a service** | `api_old` changed to `api` | Does the old container truly need replacing, or was the rename unintentional? |
| **Running with a different `-f` combination** | Previously used base + override, now only base | Do services in the omitted file still need to run? |
| **Changing how profiles are enabled** | The active service set brought into the runtime model changed | Did you accidentally omit a profile used for jobs, debugging, or helper tools? |
| **Reusing the same project name** | Two different configurations share the same `-p` | Are two independent environments accidentally merged into one project? |
| **Changing deployment workflows** | CI/dev scripts pass a different file, profile, or project name than before | Is the old container serving another test run or user? |

Changing profiles or `-f` file lists changes the visible service set; how profiled services are reconciled also depends on the Compose model and version. **Do not infer from a name's absence in a `config` command that every matching container is definitely an orphan safe to delete.** Always combine checks of project, selected file/profile set, and actual containers.

### Orphans Differ from “Unused” Resources

An orphan container can be a resource actively doing work. Conversely, a stopped container of a service **still declared in YAML** is not an orphan merely because it stopped.

- **Compose orphan:** a **mismatch between the container's service and the current model** within the project.
- **Stopped container:** an **execution state** issue; may still belong to a valid service.
- **Dangling/unused images or volumes:** separate resource cleanup concerns, not the definition of an orphan container.
- **Container from another project:** outside the targeted project scope; does not become an orphan just because the current Compose file omits it.

Therefore, `--remove-orphans` is not a whole-Docker-Engine garbage collector.

## 3. Which Commands Have `--remove-orphans`, and How Do They Differ?

### 3.1. `docker compose up --remove-orphans`

~~~bash
docker compose -p demo up -d --remove-orphans
~~~

Compose still performs `up`: creating, starting, or updating services **remaining in the current Compose model**. Adding `--remove-orphans` also makes Compose delete containers belonging to the project whose services **are no longer defined in the current model**.

For instance, after removing `worker` from the file: `web` and `cache` stay managed by `up`; the old `worker` container is removed if identified as an orphan. This command fits when you **want to keep the current stack running** while cleaning up intentionally removed services.

### 3.2. `docker compose down --remove-orphans`

~~~bash
docker compose -p demo down --remove-orphans
~~~

`down` stops and removes containers of services **declared in the current model**, as well as non-external project-created networks by default. Adding `--remove-orphans` removes **containers of services no longer declared** in the project as well.

This command fits when you **want to tear down the entire environment** and also clean up containers removed from the model. Project named volumes are not deleted merely because `--remove-orphans` is used; understand `-v`'s effect separately.

### 3.3. Comparison with `stop`, `down`, and `-v`

Suppose project `demo` created `web`, `worker`, and `cache`, yet current YAML only keeps `web` and `cache`.

| Command | Declared `web`, `cache` | Orphan `worker` Container | Compose-Managed Named Volumes |
| --- | --- | --- | --- |
| `docker compose stop` | Stops selected service containers | Not meant to clean orphans | Kept |
| `docker compose up -d` | Runs/updates per current config | Usually kept; may emit warning | Kept |
| `docker compose up -d --remove-orphans` | Runs/updates per current config | **Removes orphan container** | Kept by default |
| `docker compose down` | Stops and removes containers in current model | Does not proactively clean orphans | Kept by default |
| `docker compose down --remove-orphans` | Stops and removes containers in current model | **Also removes orphans** | Kept by default |
| `docker compose down --remove-orphans -v` | Removes containers and related networks | **Also removes orphans** | **Deletes volumes within `-v` scope; risks data loss** |

`docker compose rm` is a different command: primarily used to **delete stopped service containers**, not synonymous with removing running orphans. `docker container prune` affects **stopped containers across the entire Docker Engine**, ignoring Compose project service models. Avoid swapping these commands without understanding their scopes.

## 4. Practical Impact When Removing Orphans

### 4.1. Running Processes and Tasks Are Stopped

An orphan might still be a queue worker, cron-like job, log-shipping sidecar, or older API version. Removing the container terminates the process, potentially interrupting in-flight work. Before deleting, check logs, job state, retry capability, and whether other services depend on it.

### 4.2. Container-Bound Logs and Writable Layer Are Lost

Once a container is deleted, logs stored only in the container/local log driver may no longer be accessible via `docker logs` or `docker compose logs`. Files written by the app into the **container's writable layer** are also lost with the container.

If you need to investigate an incident or keep files, collect them before deleting:

~~~bash
docker logs <container-name> --tail 100
docker cp <container-name>:/path/inside/container ./inspection-copy
~~~

These lines are **command templates**: replace `<container-name>` and paths with verified values. Not every file inside a container needs or can be copied, and logs shipped to a centralized logging system have a separate lifecycle.

### 4.3. Named Volumes, Anonymous Volumes, and Bind Mounts

Three storage cases must be separated:

| Storage Type | When Orphan Container Is Removed via `--remove-orphans` | When Adding `down -v` |
| --- | --- | --- |
| **Named volume** | Contents are not deleted automatically just because the container was removed | Compose deletes named volumes declared in `volumes:` **of the current model** within management scope; do not assume every old volume is cleaned |
| **Anonymous volume** | May remain, yet is not auto-reattached when creating new containers | `-v` requests deleting anonymous volumes attached to removed containers within scope |
| **Bind mount** | Host files/directories are not deleted automatically | `-v` does not delete data at host bind-mount paths |

For a volume previously belonging to a service now removed from YAML, the volume name might no longer appear in the current model. **Do not assume `down --remove-orphans -v` will automatically wipe all such old volumes.** Inspect volume lists and labels separately before acting on data.

For external volumes, Compose does not own the volume lifecycle and will not delete them via `down -v`. If a container shared a volume or bind mount, **deleting the container** does not mean shared data was cleared.

### 4.4. Networks and Inter-Service Connections

An orphan might still be attached to the project's default network or an external network. Removing the container breaks active connections using it. `down` also acts on project-managed networks; `up` typically preserves or creates networks so remaining declared services continue operating.

If an orphan container still holds a network connection, `down` **without** `--remove-orphans` may fail to remove the network because active endpoints remain. When that happens, check which containers actually use the network before deciding to remove them.

### 4.5. Does Not Necessarily Affect Only “The Last Container”

Orphans can be **one or many** containers matching removed/renamed services, including multiple replicas of a service. Never guess counts from service names; inspect the actual container/project-label list.

## 5. Evaluation Process Before Running `--remove-orphans`

Before any deletion operation, follow these steps in order.

### Step 1: Lock Down Docker Context and Project

~~~bash
docker context show
docker compose version
docker compose ls --all
~~~

Confirm you are connected to the right Docker Engine, right dev/test environment, and right project name. If the project was created with `-p demo`, keep using `-p demo` across related commands. Changing the project name can hide old containers or affect a different project.

### Step 2: Confirm Active File Set and Profiles

~~~bash
docker compose -p demo config --services
docker compose -p demo config --profiles
docker compose -p demo config
~~~

If the stack previously ran with multiple files or a specific profile, **repeat the exact** options used earlier when comparing, e.g.:

~~~bash
docker compose -p demo -f compose.yaml -f compose.dev.yaml --profile tools config --services
~~~

This is a syntax example, not an instruction to create `compose.dev.yaml`. Which services load depends on files, profiles, interpolation environment, and model selection. Never conclude a service was intentionally removed when you actually omitted a `-f` file or profile.

`config` also helps verify whether changes to `environment`, `depends_on`, `networks`, or `volumes` cause orphan removal to impact remaining services.

### Step 3: List Actual Project Containers, Including Stopped Ones

~~~bash
docker ps -a --filter "label=com.docker.compose.project=demo"
docker ps -a --filter "label=com.docker.compose.project=demo" --filter "label=com.docker.compose.service=worker"
~~~

Compare actual containers' `com.docker.compose.service` labels against the service set in the current Compose model. Use `docker ps -a` because `docker ps` hides **stopped containers** by default.

Names like `demo-worker-1` are examples; Compose V1 and V2 may format names differently. **Project and service labels** are more reliable than guessing container names from strings.

### Step 4: Assess Impact Before Deleting

For each suspected orphan container, check:

- Is it running an important job, serving requests, or processing unfinished messages?
- Do logs need saving for incident investigation or test comparison?
- Does data reside in a named volume, anonymous volume, bind mount, or container writable layer?
- Do other services rely on this container via network, volume, or DNS name?
- Does the container belong to an environment you are authorized to clean, or is the project name shared by two teams/jobs?
- Can it be safely recreated from its image, config, and persisted data?

If unverified, **do not run** `--remove-orphans` yet. Instead, double-check project selection, files/profiles, and what created the container.

### Step 5: Choose the Appropriate Action

~~~mermaid
flowchart TD
    A["Orphan seen or suspected"] --> B{"Right Docker context,<br/>project, files, profiles?"}
    B -->|"Not yet"| C["Re-verify configuration and labels"]
    B -->|"Right"| D{"Does old service still need to run<br/>or hold data to keep?"}
    D -->|"Yes / Unclear"| E["Keep container, collect logs/data,<br/>fix model if service was omitted"]
    D -->|"No"| F{"Want to keep current stack running?"}
    F -->|"Yes"| G["up -d --remove-orphans"]
    F -->|"No"| H["down --remove-orphans"]
    G --> I["Verify project, services, volumes after command"]
    H --> I
~~~

**`--remove-orphans` is not a “dry run” option.** Listing, comparing, and saving data must happen before adding this flag. There is no reason to pass `-v` merely because you want to delete orphan containers.

## 6. Hands-On: Deliberately Create an Orphan and Assess Consequences

This experiment simulates an architectural change: initially there are `web`, `worker`, and `cache`. Later `worker` is removed from the Compose file while the old container remains. We inspect logs, verify Redis data, and only finally remove the orphan.

**Prerequisites:** Working Docker Engine/Desktop, runnable `docker compose version`, permission to pull images, and free host TCP port `18088`. Use a **dedicated lab directory**, avoiding project name collisions with existing environments. Commands below target project `orphan-lab-demo` and **should not run in production**.

### Step 1: Create Initial `compose.yaml`

~~~yaml
name: orphan-lab-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"

  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        echo "state-within-container" > /tmp/worker-state.txt
        while true; do
          echo "worker-tick"
          sleep 15
        done

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

In this example:

- `web` serves Nginx at `http://localhost:18088`.
- `worker` writes `/tmp/worker-state.txt` **inside the container writable layer**, then prints logs repeatedly. This file has no volume mounted.
- `cache` is Redis with AOF enabled, using named volume `redis_data` for persistence.
- Compose creates a default network for the project and likely names the volume `orphan-lab-demo_redis_data`.

### Step 2: Start and Write Observable Data

~~~bash
docker compose -p orphan-lab-demo config --quiet
docker compose -p orphan-lab-demo up -d
docker compose -p orphan-lab-demo ps -a
docker compose -p orphan-lab-demo logs --tail=10 worker
docker compose -p orphan-lab-demo exec worker cat /tmp/worker-state.txt
docker compose -p orphan-lab-demo exec cache redis-cli SET lesson_state "redis-data-is-kept"
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

Expected results:

- `worker` logs `worker-tick`, and `/tmp/worker-state.txt` contains `state-within-container`.
- Redis returns `OK` for `SET` and `"redis-data-is-kept"` for `GET`.
- `docker compose ps -a` shows three services and their corresponding containers.

At this point **there are no orphans** because all three services are still declared.

### Step 3: Remove **Only the `worker:` Block** from `compose.yaml`

After editing, the file has two services: `web` and `cache`. Keep `volumes:` and all other declarations untouched:

~~~yaml
name: orphan-lab-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

**Do not delete any containers manually in this step.** Inspect the new model:

~~~bash
docker compose -p orphan-lab-demo config --services
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo" --filter "label=com.docker.compose.service=worker"
~~~

`config --services` lists `web` and `cache`. However, the label filter in `docker ps -a` still shows container `worker` present: it was created under the prior model and now lacks a matching service in the current model.

### Step 4: Observe the Warning **Without Removing the Orphan Yet**

~~~bash
docker compose -p orphan-lab-demo up -d
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

Compose typically warns about orphans and suggests using `--remove-orphans`. Exact wording depends on version. Since we **have not** added that flag yet, the `worker` container is not proactively removed solely because the service model changed.

Try inspecting old worker logs while the container still exists:

~~~bash
docker logs orphan-lab-demo-worker-1 --tail 10
~~~

The container name above illustrates modern Compose's auto-naming convention. If your machine uses another name, take the actual name from `docker ps -a`.

### Step 5: Evaluate Data Before Removal

At this stage, identify which files will be lost if the `worker` container is removed:

- `/tmp/worker-state.txt` lives **in `worker`'s writable layer**, so it will vanish when the worker container is deleted.
- Redis writes to `cache`'s named volume `redis_data`; it is not a worker file, and is not deleted merely by `up --remove-orphans`.
- Locally stored logs of `worker` may become inaccessible after the container is removed.

If you genuinely need to keep the worker file, copy it **before** deleting:

~~~bash
docker cp orphan-lab-demo-worker-1:/tmp/worker-state.txt ./worker-state-copy.txt
~~~

This is an intentional demonstration step: it creates `worker-state-copy.txt` on the host. If your container has a different name, use the name/ID from `docker ps -a`. In real systems, also evaluate queues, transactions, checkpoints, secrets, and volume-backed data.

### Step 6A: Keep `web`/`cache` Running and Remove the Orphan

**Choose this branch if you want to keep operating the current stack**:

~~~bash
docker compose -p orphan-lab-demo up -d --remove-orphans
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

Expected results:

- The `worker` container disappears from the project list.
- `web` and `cache` continue existing under the new model.
- `GET lesson_state` still returns `"redis-data-is-kept"`; Redis's named volume is preserved.
- `docker logs` can no longer query the **removed worker container** directly.

To check the volume if needed:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

The value in Redis proves data persists in the **named volume**. It does not prove files in `worker`'s writable layer survived; those two data stores have different lifecycles.

### Step 6B: Alternative — Tear Down the Entire Stack Along with Orphans

**If the goal is to stop and remove the entire stack**, choose this command **instead of Step 6A**, while `worker` still exists:

~~~bash
docker compose -p orphan-lab-demo down --remove-orphans
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker volume ls --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

Expected results: `web`, `cache`, and the orphan `worker` container are all removed. The Redis named volume remains because `-v` was not used. To rebuild the **currently declared** services (`web`, `cache`), run:

~~~bash
docker compose -p orphan-lab-demo up -d
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

`GET` still returns `"redis-data-is-kept"`, provided the Redis volume and exact project name are kept.

### Step 7: Clean Up the Lab Intentionally

Whether you took branch 6A or 6B, once finished with the exercise, ensure the current Compose file still describes `web` and `cache`, then clean up containers/networks:

~~~bash
docker compose -p orphan-lab-demo down
~~~

This keeps the named volume; you can rerun the lab with Redis data intact. **Only if this truly is disposable test data**, and you want to delete declared volumes too:

~~~bash
docker compose -p orphan-lab-demo down -v
~~~

Before doing so on real projects, never assume `-v` only deletes orphan data: it can delete **named volumes of currently declared services**, like the Redis volume in this lab.

## 7. Three Scenarios Where Orphans Are Easily Deleted by Mistake

### Scenario A: `worker` “Vanishes” Because an Override File Was Forgotten

Previously the application started with:

~~~bash
docker compose -p shop -f compose.yaml -f compose.worker.yaml up -d
~~~

Later someone runs only:

~~~bash
docker compose -p shop -f compose.yaml up -d --remove-orphans
~~~

If `worker` was declared only in `compose.worker.yaml`, selecting an incomplete model can cause the `worker` container to be flagged as an orphan and deleted even though the team still needs it. The fix is to **restore the exact `-f` combination** when managing the project before deciding whether any service is truly obsolete.

### Scenario B: A Helper Service Lives in a Separate Profile

A debug or test service might reside under a profile:

~~~yaml
services:
  web:
    image: nginx:alpine

  inspector:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 60; done"]
~~~

When `--profile debug` or `COMPOSE_PROFILES` changes across sessions, the selected service set can change. Check profiles, project names, and the config model before cleaning up. **Do not assume an inactive profile means its container may be deleted**; someone else might actively be using that service for diagnostics.

### Scenario C: Two CI Jobs Share the Same Project Name

Pipelines A and B both run:

~~~bash
docker compose -p ci-test up -d
~~~

yet the two jobs have different Compose files. If one job passes `--remove-orphans`, it can affect containers created by the other job inside **the same project**. Always assign a **unique project name per job/test run**, such as `ci_1042`, `ci_1043`, and clean up by exact project after the job ends.

A project name is a management boundary, not absolute host-data isolation. If two jobs still share bind mounts, external volumes/networks, or host ports, they can interfere even with distinct project names.

## 8. Questions to Answer Before Cleaning Up in Real Environments

To judge an orphan **safe to remove**, gather evidence across all four areas:

| Evaluation Area | Required Evidence | Action When Unclear |
| --- | --- | --- |
| **Identity and scope** | Exact Docker context, project name, files/profiles, and container labels | Halt deletion plan, re-verify Compose model |
| **Application lifecycle** | Old service has been superseded, no dependent requests/jobs remain | Check owner, logs, healthchecks, queues, or job states |
| **Data and recovery** | Know which data resides in writable layer, named/anonymous volumes, bind mounts; necessary backups exist | Export critical logs/files, verify mounts, back up first |
| **Post-cleanup impact** | Decided whether other services stay running or entire stack comes down; post-command verification ready | Pick explicit `up --remove-orphans` or `down --remove-orphans`; avoid adding `-v` out of habit |

Before running commands that alter containers, you can use this read-only command set:

~~~bash
docker context show
docker compose -p demo config --services
docker compose -p demo ps -a
docker ps -a --filter "label=com.docker.compose.project=demo"
docker volume ls --filter "label=com.docker.compose.project=demo"
docker network ls --filter "label=com.docker.compose.project=demo"
~~~

These commands reveal visible scope and resources; for stacks with multiple files/profiles, pass the **exact `-f` and `--profile` options** while checking.

## 9. Troubleshooting Common Issues

| Symptom | Likely Explanation | Resolution |
| --- | --- | --- |
| Compose warns of orphans during `up` | Containers exist in the same project for services absent from the current model | Check `-p`, `-f`, profiles, and labels before using the flag |
| `--remove-orphans` made a running worker vanish | Worker was no longer in the active service model; flag authorized removal | Restore proper config, check logs/backups; bring worker back if still needed |
| `down` says network has active endpoints or cannot remove | Other containers remain connected to network, possibly including orphans | List containers/networks, identify owners before removing |
| Volumes remain after `down --remove-orphans` | `--remove-orphans` handles containers, not automatic named volume deletion | Evaluate data retention needs; pass `-v` only when deletion is permitted |
| Redis lost data after `down -v` | Named volume in the current model was deleted | Restore from backup if available; avoid `-v` for data to preserve |
| A container outside the project was not deleted | It carries a different project label or is not managed by this Compose project | Check labels; do not blindly broaden cleanup across the entire Engine |
| Old-named container remains after renaming service | Container from the old service wasn't cleaned up yet | Check logs/data and consider `--remove-orphans` once verified |
| No orphan warning yet old container seems present | Wrong project selected, inspection command hides stopped containers, or orphan detection disabled | Use `docker ps -a` filtered by labels and check project/files/profiles |

### Is `COMPOSE_IGNORE_ORPHANS` a Safe Cleanup Method?

Compose supports the `COMPOSE_IGNORE_ORPHANS` environment variable to **suppress orphan detection** in certain compatibility scenarios. This variable **does not delete containers**, does not make orphans safe, and does not fix mismatched projects/files/profiles. If you see an environment with this variable set, proactively inspect labels/containers instead of relying on the absence of warnings.

## 10. Self-Check Knowledge Quiz

**Question 1.** A `worker` service is still running yet was removed from the current Compose file. Can it be an orphan?  
**Answer:** Yes. Orphan status depends on the relationship between the project's container and the current service model, not whether the container is running or stopped.

**Question 2.** How does `docker compose up -d --remove-orphans` differ from `docker compose down --remove-orphans`?  
**Answer:** `up` continues creating/running declared services and removes orphans; `down` removes both declared service containers and orphans along with project-managed networks.

**Question 3.** Why can omitting `-f compose.worker.yaml` be dangerous when passing `--remove-orphans`?  
**Answer:** Compose sees a different model without `worker` in the selected configuration; the old worker container can be treated as an orphan and deleted.

**Question 4.** Does `--remove-orphans` automatically delete the Redis named volume?  
**Answer:** No. It is an option to remove **orphan containers**. Volume deletion involves `-v` or separate volume management actions, requiring data evaluation.

**Question 5.** An orphan container holds a file at `/tmp/session.txt` with no volume mounted. What happens when the container is deleted?  
**Answer:** The file in the container's writable layer is lost; to keep it, export or store it in a persistent location before removing.

**Question 6.** To keep `web`/`cache` running while cleaning up an undeclared worker, what do you choose after verifying safety?  
**Answer:** `docker compose -p PROJECT_NAME up -d --remove-orphans`.

**Question 7.** Why is `docker container prune` not an equivalent substitute?  
**Answer:** It targets stopped containers across the Docker Engine rather than a Compose project's service model; besides, orphans may still be running.

## References

- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): `--remove-orphans` during service creation/startup.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): `--remove-orphans`, `--volumes`, networks, and deleted resources.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): viewing containers, statuses, and options to display orphans.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): viewing the parsed model and service/profile lists.
- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, `name:`, and project scope.
- Docker Docs — [Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): changing the active service set by profile.
- Docker Docs — [Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_IGNORE_ORPHANS` and Compose control variables.
