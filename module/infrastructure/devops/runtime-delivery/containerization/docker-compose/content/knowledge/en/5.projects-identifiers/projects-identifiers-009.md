# Identifying orphan containers when service configurations change

In the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we have used Docker Compose to declare and run multi-container applications. When editing a running stack, you may encounter the message **`Found orphan containers (...) for this project`**. This is an important signal: one or more containers still belong to the **current Compose project**, yet the service that created them no longer appears in the set of services Compose is currently evaluating.

This lesson explains how to identify orphan containers, trace their cause from **project and service identifiers**, assess impact before cleanup, and handle them safely. This skill is particularly valuable in development stacks, integration testing, when renaming services, splitting Compose files, toggling profiles, or modifying CI pipelines.

## 1. What is an orphan container?

In Docker Compose's context, an **orphan container** is a container created by Compose and associated with the **same project**, but carrying a service label that **is not part of the service configuration Compose is evaluating in the current run**.

Picture the following state:

```mermaid
flowchart LR
    P["Project: orphan-lab"] --> W["web (still in compose.yaml)"]
    P --> J["jobs (still in compose.yaml)"]
    P -.-> O["worker (old container)"]
    O -.->|"service worker is no longer declared"| X["ORPHAN"]
```

For example, the configuration previously had two services: `web` and `worker`. After you rename `worker` to `jobs`, Compose treats `jobs` as a **new service**. The `worker` container may still remain: that is the orphan. It may be **running**, stopped, consuming resources, or holding ports, so it should not be ignored just because the new stack works.

### Distinguishing commonly confused cases

| Symptom | Is it an orphan of the current project? | Why? |
|---|---|---|
| Container for service `worker` still exists after renaming `worker` to `jobs`, same project | **Likely an orphan** | Project label still matches, while service label `worker` is no longer in the current configuration. |
| Container `web` is stopped while service `web` is still declared | **No** | Stopped/exited state is different from a service no longer being declared. |
| Container created with `docker run`, outside any Compose project | **No** | Lacks a corresponding Compose project relationship. |
| Container belonging to project `site-a` while running Compose for `site-b` | **No** | The two projects have separate management scopes. |
| Unused images or volumes | **Not the orphan container concept** | Images/volumes have their own identification and cleanup mechanisms. |
| Multiple replicas of a service still present in configuration | **Not just because there are multiple replicas** | Container count does not determine orphan status. |

**Note:** "Orphan" describes the **relationship between a container, a project, and the currently declared service set**, not container health. An orphan's healthcheck may still report `healthy` and its process may still serve traffic.

## 2. How are projects and services identified?

Compose uses the **project name** to separate stacks. The common precedence order for determining the project name is:

1. `-p`/`--project-name` option on the `docker compose` command.
2. `COMPOSE_PROJECT_NAME` environment variable.
3. Top-level `name:` field in the Compose configuration.
4. Project directory or current directory name as resolved by Compose when none of the above are set.

Compose attaches metadata, with two particularly useful labels:

- `com.docker.compose.project`: which project the container belongs to.
- `com.docker.compose.service`: which service the container was created for.

For instance, with `name: orphan-lab`, the container for service `worker` typically carries:

```text
com.docker.compose.project=orphan-lab
com.docker.compose.service=worker
```

Compose V2's default container name usually follows `<project>-<service>-<index>`, such as `orphan-lab-worker-1`. However, **rely on labels** for accurate identification, because displayed names can vary when custom naming configurations or different tool versions are used.

`docker compose config --services` lists the service names **resolved from the Compose files, environment variables, and profiles of that invocation**. Comparing that list against each container's `com.docker.compose.service` label gives solid grounds for identifying orphans.

## 3. Practice: creating an orphan by renaming a service

We will use a small example with Nginx and a BusyBox worker. Neither service requires accounts or secrets to practice.

### Step 1. Create the initial configuration

Create directory `orphan-lab` and file `compose.yaml`:

```yaml
name: orphan-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8099:80"

  worker:
    image: busybox:1.36
    command:
      - sh
      - -c
      - "while true; do echo worker-running; sleep 30; done"
```

From the directory containing that file, run:

```bash
docker compose config --services
docker compose up -d
docker compose ps --all
```

The initial service list will show `web` and `worker`. Open `http://localhost:8099` to verify Nginx. Depending on your local Docker setup, container names will likely look similar to `orphan-lab-web-1` and `orphan-lab-worker-1`.

Inspect all containers belonging to the project using **labels**:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

This intentionally uses `docker ps -a` rather than `docker ps` alone so stopped containers are not missed.

### Step 2. Rename the service while keeping the project

In `compose.yaml`, change only the `worker:` key to `jobs:`, keeping the rest of the service unchanged:

```yaml
name: orphan-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8099:80"

  jobs:
    image: busybox:1.36
    command:
      - sh
      - -c
      - "while true; do echo worker-running; sleep 30; done"
```

Then:

```bash
docker compose config --services
docker compose up -d
```

`docker compose config --services` now shows `web` and `jobs`. When running `up -d`, Compose may output a warning similar to:

```text
Found orphan containers ([orphan-lab-worker-1]) for this project.
If you removed or renamed this service in your compose file,
you can run this command with the --remove-orphans flag to clean it up.
```

Container names and warning formatting may vary across Compose versions. The meaning is unchanged: the old `worker` service container is still attached to project `orphan-lab`, yet `worker` is no longer in the current configuration's service set.

**Renaming a service key does not rename the container in place.** Compose can create a container for `jobs` and leave the `worker` container behind. Thus, "changing just one YAML line" can still leave an extra process running.

### Step 3. Verify using project and service labels

View the project's containers:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

Filter specifically for containers tagged with the old service:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab" \
  --filter "label=com.docker.compose.service=worker"
```

> In **PowerShell on Windows**, you can write the filter command on **one line**:
>
> `docker ps -a --filter "label=com.docker.compose.project=orphan-lab" --filter "label=com.docker.compose.service=worker"`

You can also read all labels on a specific container (replace the name below with the name shown in `docker ps -a`):

```bash
docker inspect orphan-lab-worker-1 --format '{{json .Config.Labels}}'
```

Compare:

- In the **current** Compose configuration: services `web` and `jobs`.
- On the old container: `com.docker.compose.project=orphan-lab` and `com.docker.compose.service=worker`.
- Conclusion: the `worker` container is an **orphan of project `orphan-lab`** in this invocation.

Some Compose versions can also display orphans via `docker compose ps --all`. Still, filtering `docker ps -a` by label is a clear method when you need to distinguish old containers from services still present in the file.

## 4. Handling orphans safely

### 4.1. Checks before deleting

Before using cleanup flags, confirm:

1. **Is this the right project?** Check `name:`, `-p`, and `COMPOSE_PROJECT_NAME`; avoid accidentally running against another stack.
2. **Is the service set complete?** Review `-f` files, override configs, and active profiles; you may be running only **part** of the project's configuration.
3. **Is the orphan still serving anything?** Check `docker ps -a`, host ports, logs, dependencies, and verify whether the old service is still used by the app/CI.
4. **Is there data to preserve?** Distinguish the container's writable layer, bind mounts, and named volumes; review backup/migration plans before removing stateful workloads.

### 4.2. Clean up orphans when certain the old service is no longer needed

In this example, once you confirm `worker` was replaced by `jobs`, run:

```bash
docker compose up -d --remove-orphans
```

`--remove-orphans` instructs Compose to remove containers belonging to the current project whose services are no longer defined in the evaluated configuration. `web` and `jobs` remain declared services; the old `worker` container is the target to clean up.

Verify:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
docker ps -a --filter "label=com.docker.compose.service=worker"
```

The second line may show `worker` containers from **other projects** if the host runs other projects using the same service name. Therefore, **to verify accurately**, filter by both project and service labels together as in Step 3.

### 4.3. When you want to stop and remove the entire stack

To remove containers/networks of current services **and** orphans belonging to the project, you can run:

```bash
docker compose down --remove-orphans
```

This command disrupts the **entire** stack, so it is inappropriate if you only want to clean up an orphan while keeping active services running.

Command comparison:

| Command | Primary effect |
|---|---|
| `docker compose up -d` | Creates/updates current services; may **warn** about remaining orphans. |
| `docker compose up -d --remove-orphans` | Creates/updates current services and removes orphan containers belonging to the project. |
| `docker compose down` | Stops/removes containers and networks of current services; does not automatically remove all orphans. |
| `docker compose down --remove-orphans` | Stops/removes the current stack **and** corresponding orphans. |
| `docker compose down --remove-orphans --volumes` | Also removes Compose-managed volumes in command scope; **risk of data loss**. |

**Do not add `--volumes` just to resolve an orphan warning.** Named volumes preserve data across container recreations; deleting volumes can wipe out databases or important integration data. Conversely, omitting `--volumes` does not guarantee all data is safe: data residing only in a removed container's writable layer is still lost with that container. For stateful applications, inspect mount paths and storage before cleaning up.

## 5. Why do orphans appear when projects or configurations change?

### 5.1. Removing or renaming a service

This is the most common cause. Example:

```yaml
# Before
services:
  api:
    image: my-api:1.0
  worker:
    image: my-worker:1.0
```

```yaml
# After: worker removed or replaced by service named jobs
services:
  api:
    image: my-api:1.0
  jobs:
    image: my-worker:1.0
```

If the old `worker` container remains in the same project, Compose can detect it as an orphan. The `com.docker.compose.service` label keeps the old name even if `jobs` uses the exact same image as before.

### 5.2. Running without an override or Compose file

Suppose you originally ran:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

If `compose.dev.yaml` adds `debug-ui`, and next time you only run:

```bash
docker compose -f compose.yaml up -d
```

then the service set Compose evaluates has changed. The remaining `debug-ui` container can be flagged as an orphan **even though its file was never deleted from the repository**. In this situation, confirm the intended set of files before applying `--remove-orphans`.

### 5.3. Changing active profiles

Profiles enable/disable services depending on context. When running with a different set of profiles than when containers were created, the active service set can differ. Check `--profile`, `COMPOSE_PROFILES`, and `docker compose config --services` output before assuming an orphan represents a genuinely removed service.

**Do not remove all orphans merely because the current profile does not use them** if they are still needed by another test scenario or pipeline sharing the same project.

### 5.4. Changing the project name: a different mechanism

Compare two commands:

```bash
docker compose -p dev-a up -d
docker compose -p dev-b up -d
```

The two commands create **two different projects** even though they use the same `compose.yaml`. Remaining containers from `dev-a` do not become orphans **of `dev-b`**, because their project labels differ. Running `--remove-orphans` under `dev-b` is not a way to clean up project `dev-a`.

Similarly, editing `name:` or changing `COMPOSE_PROJECT_NAME` can leave the old stack running under the old project name while a new stack is created under the new project name. When you notice duplicated services with no orphan warning, check the **project names of both container groups**.

## 6. What issues can orphans cause in a multi-container stack?

| Impact | Real-world scenario | How to check |
|---|---|---|
| **Resource consumption** | Old worker keeps running in the background consuming CPU/RAM. | `docker ps -a`, `docker stats`, old service logs. |
| **Port conflicts** | New service tries to publish the same port held by the old container. | Check the PORTS column in `docker ps` and ports in configuration. |
| **Duplicate job execution** | Both old and new workers pull jobs from the queue. | Check consumer counts, logs, and actual running service names. |
| **Wrong connection endpoints** | Old container stays attached to the project network; old DNS endpoints/services can still affect testing. | Inspect container networks and application host/service name configuration. |
| **Uncontrolled data writes** | Old container continues writing to the same database, bind mount, or volume. | Check mounts, write logs, and workload cutover plans. |
| **Non-reproducible CI** | Repeated runs with the same project name leave behind containers from earlier configurations. | Use per-job project names where appropriate, verify, and clean up within proper scope. |

Orphan containers can make integration test results unreliable, especially when multiple services share networks, environment variables, or persistent data. A "correct" Compose file alone cannot guarantee a clean environment if containers from dropped services are still running.

## 7. Workflow for diagnosing an orphan warning

When encountering `Found orphan containers`, follow this workflow:

```mermaid
flowchart TD
    A["Compose reports orphan"] --> B["Identify active project"]
    B --> C["Check current services: config --services"]
    C --> D["List containers by project label"]
    D --> E{"Is container's service label<br/>in current configuration?"}
    E -->|Yes| F["Not an orphan from a removed service"]
    E -->|No| G["Determine why service is absent"]
    G --> H{"Due to changed files/profiles<br/>or still in use?"}
    H -->|Yes| I["Restore right files/profiles;<br/>do not delete hastily"]
    H -->|No| J["Inspect logs, ports,<br/>mounts, and data"]
    J --> K["up -d --remove-orphans"]
    K --> L["List containers by label to verify"]
```

Quick diagnostic commands for project `orphan-lab`:

```bash
docker compose config --services
docker compose ps --all
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

If the project name is not `orphan-lab`, substitute the actual project name. You can inspect the current project configuration with `docker compose config`, though avoid sharing output if environment variables contain secrets.

### Should you use COMPOSE_IGNORE_ORPHANS?

Compose provides the `COMPOSE_IGNORE_ORPHANS` environment variable to ignore orphan detection/warnings in appropriate cases. However, **suppressing the warning does not stop or remove old containers**. For reproducible development and CI environments, it is usually better to identify why services/files/profiles changed and actively manage container lifecycles. Only use ignore settings when you clearly understand the trade-offs and have a process for managing those containers.

## 8. Reinforcement exercises

**Exercise 1 – Identify by labels:** Start the `web + worker` configuration, rename `worker` to `jobs`, and run `docker compose up -d` again. List the containers belonging to `orphan-lab`, and identify which container carries a service label no longer present in `docker compose config --services`.

**Exercise 2 – Controlled cleanup:** Once certain the old worker is no longer needed, run `docker compose up -d --remove-orphans`. Verify again using both **project + service** label filters and confirm Nginx is still serving at `http://localhost:8099`.

**Exercise 3 – Changing project names:** Try creating two projects with `-p lab-a` and `-p lab-b` on a stack that does *not* publish a shared host port (or uses different ports). Explain why `lab-a` containers are not treated as orphans when operating on `lab-b`. Clean up each project using its exact `-p`.

**Exercise 4 – Real-world decision making:** An integration stack has `api`, `db`, and `worker`, where `db` uses a named volume. A run without an override file triggers an orphan warning for `worker`. What should you check before running `--remove-orphans`? **Suggested direction:** inspect the file/profile set, project label, service label, worker status, and active tasks; inspect mounts/data and ensure no other pipeline is sharing the project. Do not use `down --volumes` to fix this warning.

After practicing the example, clean up the active stack:

```bash
docker compose down --remove-orphans
```

If you started additional projects with `-p`, run `down` separately for each project within its own scope; do not assume the command above cleans up every project on the host.

## 9. Takeaways

- An **orphan** is a container belonging to the current Compose project whose creating service is not in the **currently evaluated service set**. It is not necessarily stopped or unhealthy.
- **Labels `com.docker.compose.project` and `com.docker.compose.service`** verify the cause far more reliably than looking at container names alone.
- Renaming/removing a service, omitting `-f` files, or switching profiles can trigger the warning; **changing the project name creates a different namespace**, so it is not the same orphan mechanism.
- Use **`docker compose up -d --remove-orphans`** after thorough verification to clean up old containers. **`docker compose down --remove-orphans`** tears down the entire stack and can be disruptive.
- Protect persistent data: **never add `--volumes` casually**; inspect volumes, bind mounts, secrets, and services still sharing resources before deleting.
