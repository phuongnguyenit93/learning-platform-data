# Checking Project Scope Before Any Stop or Remove Operation

In the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module, commands like `docker compose stop`, `docker compose rm`, and `docker compose down` help manage a multi-container stack. However, these commands are only safe when you know for certain **which Docker Engine, which Compose project, and which service set** they affect.

Suppose you are running two test environments using the same `compose.yaml` file. If you accidentally reuse a project name, run from the wrong directory, or omit an override file, a stop/remove command can affect different containers than intended. Even when the command completes cleanly, data on named volumes, shared networks, or orphan containers may remain unexpectedly.

Lesson goal: build the habit of **confirming the exact scope before any stop or remove operation**, especially in development/integration-testing environments with services, networks, volumes, environment variables, healthchecks, and secrets.

## 1. What Makes Up the “Scope” of a Compose Command?

A `docker compose` command does not depend solely on the command name. The outcome is also determined by:

1. **Docker context/Engine**: which Docker Engine is the CLI targeting — local laptop, VM, or remote daemon?
2. **Project name**: the Compose resource namespace managed by the command. Two differently named projects have separate default containers and resources, even when sharing the same configuration.
3. **Compose file set and effective configuration**: `compose.yaml`, extra `-f` files, environment variables, and interpolation settings can alter the service/resource set.
4. **Selected profiles and services**: you may only enable certain services or target `web` rather than the entire stack.
5. **Resource types and deletion flags**: containers, networks, images, named/anonymous volumes, external resources, and orphans follow different lifecycle rules.

```mermaid
flowchart TD
    A["Command: docker compose ..."] --> B["Docker context / Engine"]
    B --> C["Effective project name"]
    C --> D["-f files, .env, profiles, target services"]
    D --> E["Managed resources"]
    E --> F["Containers"]
    E --> G["Networks"]
    E --> H["Volumes"]
    E --> I["Images"]
    F --> J{"stop / rm / down action?"}
    G --> J
    H --> J
    I --> J
```

**Operational rule:** Never infer scope solely from a folder name or containers visible on screen. Before stopping/removing, verify **the right context, right project, right config, and right services**.

## 2. Determining the Effective Project Name

Docker Compose uses the **project name** as a namespace to group resources. Common precedence order for determining the project name:

| Priority | Naming Method | Example |
|---|---|---|
| 1 — highest | `-p`/`--project-name` CLI flag | `docker compose -p test-blue ps` |
| 2 | `COMPOSE_PROJECT_NAME` environment variable | `COMPOSE_PROJECT_NAME=test-blue` |
| 3 | Top-level `name:` field in Compose config | `name: myapp` |
| 4 | Base name of the project directory as resolved by Compose | Directory `app-lab` |
| 5 | Base name of the current working directory if no other name source exists | Directory where command runs |

When using multiple `-f` files containing `name:`, configurations merge in file order; values from later files can override earlier ones. `--project-directory` can change the project directory Compose uses, thereby also affecting file lookup/path resolution and fallback naming.

Suppose `compose.yaml` has:

```yaml
name: demo-app

services:
  web:
    image: nginx:stable-alpine
```

These three commands **do not necessarily point to the same project**:

```bash
docker compose up -d
docker compose -p demo-a up -d
docker compose -p demo-b up -d
```

Without a higher-priority environment variable, the first command uses project `demo-app`; the latter two use `demo-a` and `demo-b`. They can create **three separate groups of containers**. If startup used `-p demo-a` yet stopping forgot `-p`, the stop command will target `demo-app` instead of `demo-a`.

### Compose Labels Are More Useful Than Guessing Container Names

Docker Compose typically attaches labels:

- `com.docker.compose.project`: project name of the container/network/volume managed by Compose.
- `com.docker.compose.service`: service name of the container (e.g., `web` or `db`).

Compose V2 containers typically have names like `demo-a-web-1`, yet names can vary by config or version. **Project and service labels are far more reliable than eyeballing container names**. Fixed `container_name:` also does not replace project name and should not be used as the sole signal to decide deletion.

## 3. Pre-Stop / Pre-Remove Verification Command Set

For a hypothetical project `test-blue`, perform a **read-and-reconcile** pass.

### 3.1. Step 1 — Confirm Docker Context

```bash
docker context show
docker context ls
```

`docker context show` prints the currently CLI-selected context; `docker context ls` identifies local/remote contexts. Options/environment variables like `--context`, `DOCKER_CONTEXT`, or `DOCKER_HOST` can also change where Docker connects. Therefore, check the actual command/pipeline if it specifies a custom endpoint.

**Consequence:** The same project name `test-blue` on two Docker Engines represents **two distinct resource groups**. Conversely, accidentally pointing context at a shared server can cause a dev-intended command to hit another environment.

### 3.2. Step 2 — View Projects Known to the Engine

```bash
docker compose ls --all
```

This lists recognized Compose projects, including stopped projects if your Compose version supports `--all`. Inspect names, statuses, and displayed config file paths. This list is a **prompt for verification**, not a guarantee that every container of a project will be deleted by any arbitrary `down` command.

### 3.3. Step 3 — Lock In Project Name and Config Files

When inspecting project `test-blue` from the directory containing `compose.yaml`, run:

```bash
docker compose -p test-blue -f compose.yaml config --quiet
docker compose -p test-blue -f compose.yaml config --services
docker compose -p test-blue -f compose.yaml ps --all
```

- `config --quiet` checks whether Compose config parses cleanly. It **does not** verify services are running well.
- `config --services` shows service names in the effective Compose config; also factor in active profiles when deciding which services are real targets.
- `ps --all` shows service containers tied to the project (including stopped containers within Compose's visible scope).

If the project uses multiple files, **repeat the entire `-f` chain in the exact order**, e.g.:

```bash
docker compose -p test-blue -f compose.yaml -f compose.test.yaml config --services
docker compose -p test-blue -f compose.yaml -f compose.test.yaml ps --all
```

Those two lines only apply if the project actually has `compose.test.yaml`. In real operations, use the exact files, profiles, and environment variables used to run the stack; never copy illustrative filenames into projects that lack them.

**Secrets note:** `docker compose config` can print interpolated config, including sensitive values passed via `environment`. For routine checks, prefer `config --quiet` or `config --services` and never post config output containing passwords into shared logs.

### 3.4. Step 4 — Inspect Containers by Project Label

```bash
docker ps -a --filter "label=com.docker.compose.project=test-blue"
```

Unlike looking only at `docker compose ps`, filtering labels at the Docker Engine level finds both stopped containers and containers still carrying an old project label whose services were renamed/removed in the current file (orphans).

To find containers for only service `web` in the project:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=test-blue" \
  --filter "label=com.docker.compose.service=web"
```

`\` line continuation suits Bash-style shells. On **PowerShell**, put it on one line:

```powershell
docker ps -a --filter "label=com.docker.compose.project=test-blue" --filter "label=com.docker.compose.service=web"
```

Compare container names, statuses, ports, and labels against the service you intend to stop. If you see a `worker` container while `config --services` only lists `web`/`db`, investigate files/profiles/renames before using `--remove-orphans`.

### 3.5. Step 5 — Check Networks, Volumes, and External Parts

For Compose-created networks/volumes carrying project labels, start with:

```bash
docker network ls --filter "label=com.docker.compose.project=test-blue"
docker volume ls --filter "label=com.docker.compose.project=test-blue"
```

These commands are **not enough to determine the full list of resources that will be deleted**:

- Networks or volumes declared `external: true` are usually not created/labeled per project by Compose; even if containers use them, `down` will not remove external resources.
- Bind mounts are host files/directories outside Docker's named volume list; deleting containers does not delete host files.
- Named volumes may store databases or integration-test state; `down --volumes` differs drastically from plain `down`.
- Explicitly named networks or volumes (e.g., `name: shared-db`) may be designed for sharing across multiple stacks. Check sharing level before cleaning up resources.

To view actual mounts, pick the **exact container name or ID** from `docker ps -a`, then run `docker inspect <container>` and check `Mounts`. `<container>` is a placeholder for the real ID, not literal text to run.

## 4. Hands-On: Same Config, Two Separate Projects

We create a small Compose file with Nginx and Redis to show that changing only `-p` creates two resource groups. This example **publishes no host ports**, avoiding collisions when running two copies concurrently. Nginx is just a demo service; it does not use Redis in this lesson.

Create directory `scope-lab` and `compose.yaml`:

```yaml
name: scope-default

services:
  web:
    image: nginx:stable-alpine
    networks:
      - app_net
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  app_net:

volumes:
  cache_data:
```

`web` and `cache` share internal network `app_net`; Redis writes AOF data to named volume `cache_data`. When Compose creates two projects, containers, networks, and named volumes **are named per project by default**. The fallback name `scope-default` in the file is overridden by `-p`.

### 4.1. Create Two Independent Projects

From the directory containing `compose.yaml`:

```bash
docker compose -p lab-a up -d
docker compose -p lab-b up -d
docker compose ls --all
docker compose -p lab-a ps --all
docker compose -p lab-b ps --all
```

Observe: identical `web` and `cache` services, yet containers in `lab-a` and `lab-b` belong to two separate project label groups.

```bash
docker ps -a --filter "label=com.docker.compose.project=lab-a"
docker ps -a --filter "label=com.docker.compose.project=lab-b"
```

Check Redis data for each project:

```bash
docker compose -p lab-a exec cache redis-cli SET lesson:scope alpha
docker compose -p lab-a exec cache redis-cli GET lesson:scope
docker compose -p lab-b exec cache redis-cli GET lesson:scope
```

Assuming both volumes started fresh, `lab-a` returns `"alpha"` and `lab-b` returns `(nil)`. Two independent projects have separate Redis volumes; however, **default isolation does not apply to external or shared host resources**.

### 4.2. Check Scope Before `stop`

Preview services of `lab-a`:

```bash
docker compose -p lab-a config --services
docker compose -p lab-a ps --all
```

After confirming the right project, stop only `web` in `lab-a`:

```bash
docker compose -p lab-a stop web
docker compose -p lab-a ps --all
docker compose -p lab-b ps --all
```

Expected outcome: `web` in `lab-a` stopped; `cache` in `lab-a` and both services in `lab-b` remain running. Start the right container back up:

```bash
docker compose -p lab-a start web
```

### 4.3. Check Scope Before `down`

When needing to tear down only environment `lab-a`:

```bash
docker compose -p lab-a ps --all
docker ps -a --filter "label=com.docker.compose.project=lab-a"
docker compose -p lab-a down
docker compose -p lab-b ps --all
```

`down` stops and removes Compose-managed containers/networks for **`lab-a`**. `lab-b` stays running; volume `lab-a_cache_data` **is kept** by default. Bring `lab-a` back up and verify data:

```bash
docker compose -p lab-a up -d
docker compose -p lab-a exec cache redis-cli GET lesson:scope
```

You must still pass the same project name to reuse the default `lab-a`-prefixed volume. If you swap to `-p lab-c`, Redis will normally use a different volume; the impression of “lost data” can stem from **running the wrong project**, not the old volume being deleted.

### 4.4. Clean Up the Lab Environment

When done, clean up both projects separately:

```bash
docker compose -p lab-a down
docker compose -p lab-b down
```

Both commands preserve named volumes so data can be checked again later. Only when this data can definitely be discarded should you consider scoped volume deletion; for example, `docker compose -p lab-a down --volumes` should run only once you understand and accept deleting `lab-a`'s declared volumes.

## 5. Factors That Silently Shift Scope

### 5.1. Wrong Directory or Forgotten `-p`

A repo has `name: app-a`, yet the pipeline passes `-p ci-1042`. When an operator runs `docker compose down` without repeating `-p ci-1042`, Compose can target **`app-a`** instead of `ci-1042`.

**Measure:** specify and consistently reuse exact `-p` across every `up`, `ps`, `logs`, `stop`, `rm`, and `down` command; in CI, assign a distinct project name per job when overlap must be avoided.

### 5.2. Missing Override File or Altered `-f` Order

Initially the stack started with:

```bash
docker compose -p ci-app -f compose.yaml -f compose.ci.yaml up -d
```

Later, if someone runs:

```bash
docker compose -p ci-app -f compose.yaml down
```

the service/resource set Compose evaluates may differ. A service defined only in `compose.ci.yaml` can appear as an **orphan** relative to the current configuration. `down` is not a “delete everything sharing this project name” switch across arbitrary configs; results depend on the evaluated files/services and orphan handling.

**Measure:** reuse the exact `-f` set and file order both when inspecting and when acting. When handling orphans, inspect all containers by project label before considering `--remove-orphans`.

### 5.3. Profiles and Environment Variables

`COMPOSE_PROFILES` or `--profile` flags can change the active service set. Variables from the shell, `.env` files, and `COMPOSE_PROJECT_NAME` can alter the project name or effective configuration. Know precisely which variables are active when commands execute.

In projects containing debug/test services enabled via profiles, their absence in the current command invocation **does not automatically prove they are safe to delete**.

### 5.4. External Resources or Fixed Names

Different project names do not guarantee complete isolation if the configuration uses:

- `external: true` to share existing networks/volumes.
- `name: shared-data` for explicitly named volumes/networks.
- Bind mounts to the same host directory or shared external databases.
- `ports` publishing the same host port; different projects can still collide on ports.
- Fixed `container_name`; two projects can collide on container names.

In particular, Compose commands only act within Compose's managed scope; this **does not replace** managing data in external services, backups, or secret stores.

### 5.5. Changed Docker Context

One terminal points to local Docker Desktop while another has `DOCKER_HOST` pointing to a team server. Identical commands and `-p` flags can act on completely different resources. Before stopping/removing, verify the actual context/endpoint, especially in CI/CD scripts or when using remote Docker daemons.

## 6. Understanding the Exact Impact Scope of Stop and Remove Commands

| Operation | Project/Service Scope | Affected Resources | Operational Warning |
|---|---|---|---|
| `docker compose stop [SERVICE...]` | Selected services in current project config; omitting targets services in command scope. | Stops processes; keeps containers, networks, volumes, and images. | Picking the wrong project can disrupt other services even without deleting data. |
| `docker compose restart [SERVICE...]` | Selected services or current project scope. | Restarts existing containers; does not recreate to apply new config. | Restarting a database can drop connections of other apps. |
| `docker compose rm [SERVICE...]` | Stopped service containers in project, selectable individually. | Removes containers; keeps networks, images, and named volumes by default. | `-s` stops before removing; `-f` skips confirmation, does not mean auto-stop. |
| `docker compose down` | Stack per project and Compose configuration of that run. | Stops/removes Compose-managed containers and networks; keeps named volumes/images by default. | Orphans may remain; `--remove-orphans` widens removal scope. |
| `docker compose down --volumes` | Same as `down`, plus volumes within Compose management scope. | Can delete declared named volumes and container-attached anonymous volumes. | Database/test data may be lost; do not use merely to “clean up” without checking first. |

Note that `docker compose rm -v` only cleans **anonymous volumes attached to the `rm`'d containers**, not project named volumes by default. With `down --volumes`, Compose does not delete `external: true` volumes. Data inside removed containers' writable layers can still be lost even without volume flags.

### Check Before Adding `--remove-orphans`

An orphan container carries the target project label yet has a service label no longer present in the current command's Compose service set. Orphans can result from renaming/deleting services, omitting `-f` files, or changing profiles. Therefore:

1. List `docker ps -a --filter "label=com.docker.compose.project=..."` and compare service labels.
2. Verify old containers are not running important workers/jobs or holding data resources that must remain.
3. Only once certain, run `docker compose ... --remove-orphans`.

**Do not use `down --remove-orphans --volumes` by default in shared environments.** This combination has broad deletion power, requiring inspection of both orphans and volumes beforehand.

## 7. Pre-Stop / Pre-Remove Checklist

Apply sequentially for both manual runs and automated scripts:

| Step | Check | Question to Answer |
|---|---|---|
| 1. Engine | `docker context show`, endpoint set by CLI/script | Am I connected to the right machine/daemon? |
| 2. Project | `docker compose ls --all` and `-p`/`COMPOSE_PROJECT_NAME`/`name:` | Does the effective project match the name used during `up`? |
| 3. Files & profiles | Same `-f` set, order, `--profile`/`COMPOSE_PROFILES` | Does this config miss services or overrides compared to startup? |
| 4. Services | `docker compose ... config --services` | Do I intend to stop/remove one service or all services in config? |
| 5. Actual containers | `docker compose ... ps --all`, `docker ps -a` by project label | Are there unexpected, stopped, running, or orphan containers? |
| 6. Networks/volumes | `docker network ls`, `docker volume ls`, inspect mounts | Are there external resources, bind mounts, named volumes, or shared data? |
| 7. Final command | `stop`/`rm`/`down` and flags `-s`, `-f`, `--remove-orphans`, `--volumes` | Exactly which resources will be stopped or deleted? |

After acting, **re-read state** using `ps --all` and project-label filters instead of trusting exit codes alone. For systems with healthchecks, verify both `healthy` status and business flows after restarts; healthchecks do not replace retry logic when dependent services are interrupted.

## 8. Application in CI and Integration Testing

A pipeline may run multiple builds concurrently on the same Docker Engine. Sharing a project name lets new jobs alter an earlier job's containers, and one job's cleanup step can tear down another job's environment. Hence every job should receive a **unique project identifier**, stable enough to reuse across startup, testing, and cleanup.

Example for a specific job named `ci-1042`:

```bash
docker compose -p ci-1042 -f compose.yaml config --quiet
docker compose -p ci-1042 -f compose.yaml up -d
docker compose -p ci-1042 -f compose.yaml ps --all
# Run integration tests and verify services/healthchecks here.
docker compose -p ci-1042 -f compose.yaml down
```

In real pipelines, the `down` step must run even when tests fail (e.g., CI cleanup/`finally` step). For test data using named volumes, consider removing volumes deliberately once certain the job no longer needs them; avoid deleting external volumes accidentally. If the pipeline uses secrets, `.env` files, or credentials, avoid printing interpolated configuration into public logs.

## 9. Failure Scenarios and Reasoning

### “`docker compose ps` shows no containers, yet `docker ps` shows them”

Check: wrong `-p`, wrong Docker context, wrong `-f` file set, or are containers orphans relative to the current configuration? Filter `docker ps -a` by the actual container's project label and compare with the effective project name.

### “Containers remain after running `down`”

Those containers may belong to another project, represent services removed from config (orphans), or were not created by Compose. **Do not run `docker system prune` as a knee-jerk reaction**; its scope goes far beyond one project and can wipe unrelated resources. Check labels and ownership first.

### “Switched directory and ran `up`, database data looks lost”

The default project name or volume config may have changed, creating a different named volume. Inspect `docker volume ls`, labels, and project names. Do not rush to run `down --volumes`, as it could destroy data still intact on the old volume.

### “Two separate projects still collide”

Check published host ports, fixed `container_name`, bind-mount paths, and `external` resources. Separating project names isolates default Compose resources, not creating two separate Docker Engines or two independent hosts.

### “Want to stop one service while keeping the database running”

Verify the service name via `config --services`, inspect `ps --all`, then run `docker compose -p <project> stop web` with the real project name. This is narrower than `down`. When databases/queues have dependents, applications still need reconnect handling if you stop a component they depend on.

## 10. Self-Check Exercises

**Exercise 1 — Project scope:** Given `compose.yaml` with `name: scope-default`, explain why `docker compose -p lab-a up -d` and `docker compose -p lab-b up -d` create two projects. Which command verifies both container groups by label?

**Exercise 2 — Selective stop:** Using the `lab-a`/`lab-b` example, stop only `web` in `lab-a`. Confirm other containers keep running and explain why `docker compose down` is unsuitable for this goal.

**Exercise 3 — Wrong project name:** Someone starts with `-p ci-1042` and then runs `docker compose down` without `-p`. State two possible consequences: failing to clean up the intended environment and potentially hitting a different project if config selects another name.

**Exercise 4 — Orphans:** Initially ran `compose.yaml + compose.debug.yaml`, then ran only `compose.yaml`. Seeing orphan `debug-ui`, what should you check before passing `--remove-orphans`? **Hint:** active file set, profiles, project/service labels, and whether the debug service is still needed.

**Exercise 5 — Preserving data:** Why does `docker compose -p lab-a down` followed by `up -d` still read Redis keys from `cache_data`? If switched to `-p lab-c`, why might keys not appear even though the `lab-a` volume still exists?

**Exercise 6 — Decision before deletion:** A pipeline fails because an old container occupies a host port. Outline the steps to verify Docker context, project name, container labels, files/profiles, and mounts before choosing `rm`, `down`, or `--remove-orphans`.

## 11. Key Takeaways

- **Compose operation scope = Engine/context + project name + files/profiles + target services + resource flags.**
- **Repeat `-p` and `-f` both when checking and when acting.** Folder names or displayed container names alone are insufficient to deduce exact scope.
- **Rely on `com.docker.compose.project` and `com.docker.compose.service` labels** to find real containers, including stopped or orphan ones.
- **`stop` keeps containers; `rm` removes stopped service containers; `down` removes stack containers/networks.** `--remove-orphans` and `--volumes` widen deletion scope.
- **Networks, volumes, bind mounts, and secrets have independent lifecycles.** Verify data and external/shared resources before stopping or removing to keep development and integration-testing environments reproducible.
