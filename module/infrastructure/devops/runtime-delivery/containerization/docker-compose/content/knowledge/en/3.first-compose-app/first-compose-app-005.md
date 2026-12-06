# Modifying Configuration and Re-running `up` to Compare Update Behavior

## 1. Lab Objectives

In the first Docker Compose lesson, running `docker compose up` once only showed how to **create** a multi-container application. The more important next step is: **what happens when you edit `compose.yaml` and run `up` again?**

After this lesson in the **First Compose App** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you can:

1. Create a small Compose stack to observe services, networks, volumes, environment variables, and healthchecks.
2. Record the baseline state: HTTP response content, host port, container IDs, and Redis data.
3. Change one service's configuration, re-run `docker compose up -d`, and identify which service is **recreated** and which service is **kept**.
4. Distinguish `up`, `restart`, `stop/start`, `down`, `--no-recreate`, and `--force-recreate`.
5. Understand the impact of updates on persistent data, dependencies, secrets, and how to diagnose when results differ from expectations.

This lab uses two containers: **`web`** running Nginx and **`store`** running Redis. `web` displays a revision configured via an environment variable; `store` persists a value in a named volume. Both services sit on a dedicated Compose network. This is a **lifecycle experiment model**, not a full business application: Nginx in this example does not query Redis, so no artificial dependency is declared between the two services.

> **Scope:** You work in a separate lab directory using Docker Compose V2 (`docker compose` syntax). Choose a distinct project name for the lab to avoid affecting any running development, integration test, or real deployment stacks. The examples run on a single Docker Engine; Compose does not provide multi-host fault-tolerant orchestration on its own.

## 2. Understanding `up` When Configuration Has Changed

`docker compose up` compares the desired description in Compose files against the state of existing containers belonging to the same project, then creates or starts the necessary services. When a service's configuration or image differs from its existing container, Compose normally **stops and recreates that service's container** to apply the changes; networks and named volumes are reused according to the applicable configuration. If nothing has changed, re-running `up` normally does not recreate containers.

Do not confuse three distinct objects:

| Object | Examples | What Happens When Re-running `up`? |
| --- | --- | --- |
| **Service configuration** | `environment`, `command`, `ports`, `healthcheck` | When effective configuration differs from before, the corresponding container is usually recreated |
| **Image** | `image: nginx:stable-alpine`, `build` output | When the image in use has changed, the container can be recreated; to build new code, use an explicit build workflow |
| **Data** | Named volume `store_data` | Usually reattached to the new container, **not automatically lost just because the container was recreated** |

A few operational rules:

- `up` does not mean "update everything": Compose only replaces services whose configuration changed or that are affected by the operation you requested.
- `up -d` runs in background mode; `up` without `-d` attaches the terminal session to the containers' logs.
- `docker compose restart` only restarts the **existing container**; it does not recreate the container to pick up newly edited `environment`, `ports`, or `command` values from YAML.
- `docker compose down` removes the project's containers and networks; named volumes are preserved by default. `down --volumes` also removes volumes declared in the project and associated anonymous volumes, so use it only when you are sure the data is allowed to be deleted.

Update flow diagram:

```mermaid
flowchart TD
    Edit["Edit compose.yaml"] --> Validate["docker compose config"]
    Validate --> Up["docker compose up -d"]
    Up --> Compare{"Service config / image changed?"}
    Compare -->|No| Keep["Keep existing container (if running)"]
    Compare -->|Yes| Recreate["Recreate container needing update"]
    Keep --> Observe["Compare ps, IDs, HTTP, data"]
    Recreate --> Volume["Reattach matching volume"]
    Volume --> Observe
```

This is the normal behavior when no flags forcing or preventing recreation are passed. Special cases—such as renaming a service, changing the project name, altering mounts, changing image/tag, or using `--no-recreate`—are examined separately in later sections.

## 3. Lab Setup: A Working Compose File

Requirements:

- Docker Engine running and Docker Compose V2 plugin installed.
- Ability to pull the Nginx and Redis images from the registry.
- Host ports `127.0.0.1:8080` and `127.0.0.1:8081` are available; if either is already in use on your machine, choose two other ports and substitute them **consistently** throughout the example.
- Create a dedicated directory, e.g., `compose-update-lab/`, and save the contents below as `compose.yaml`. Run all commands from this directory.

Check versions:

```bash
docker version
docker compose version
```

Initial `compose.yaml` contents:

```yaml
services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - |
        printf 'Revision: %s\n' "$$DEMO_REVISION" > /usr/share/nginx/html/index.html
        exec nginx -g 'daemon off;'
    environment:
      DEMO_REVISION: v1
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  store:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - store_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  app_net:

volumes:
  store_data:
```

**Role of each component:**

| Component | Role in Lab |
| --- | --- |
| `web` | Runs Nginx; the shell command generates `index.html` from `DEMO_REVISION` each time the container starts |
| `environment.DEMO_REVISION` | Value read by the process inside the container to generate the page content |
| `ports` | Maps **host port** `8080` to **container port** `80`; bound to loopback so the lab is not exposed externally |
| `store` | Runs Redis; `redis-cli ping` reflects Redis readiness |
| `store` `command` | Enables append-only persistence so Redis writes data into `/data` |
| `store_data:/data` | Named volume preserving Redis data across container recreations |
| `app_net` | Internal network; services on the same network can use DNS names `web` or `store` |
| `healthcheck` | Provides `healthy/unhealthy` status signals; does not by itself guarantee full business functionality |

On the `"$$DEMO_REVISION"` line there are **two `$` characters** because Compose uses `$$` to keep a literal `$` for the shell inside the container. Writing `${DEMO_REVISION}` or an unescaped `$DEMO_REVISION` would cause Compose to try interpolating the variable from the environment running `docker compose` instead of letting the in-container script read `DEMO_REVISION`.

`web`'s `command` explicitly invokes `/bin/sh -c`; Docker Compose **does not automatically wrap a shell** when you declare `command` as an array. The script writes the page and then `exec`s Nginx in the foreground so the Nginx process receives stop signals properly.

> The images use tags chosen for lab demonstration. For CI or production requiring strict reproducibility, pin an appropriate version tag or digest, manage image pulling workflows, and test versions before applying. Do not use this lab verbatim as a production deployment template.

## 4. First Run and Recording Baseline Evidence Before Editing

In all commands, `-p compose-update-lab` pins the **Compose project** name. This ensures you always inspect the exact containers, networks, and volumes of this lab, even if you rename the directory. Do not run `down --volumes` on any other project.

### 4.1. Validate and Initialize

```bash
# Validate configuration before applying
docker compose -p compose-update-lab config --quiet

# Create and run services in the background, waiting for running/healthy
docker compose -p compose-update-lab up -d --wait

# Status and published host ports
docker compose -p compose-update-lab ps
```

At this step, Docker Compose should create one `web` container, one `store` container, the `app_net` network, and the `store_data` named volume (actual resource names usually carry the project prefix). Once healthchecks pass, the containers should display `healthy`. If your Compose version does not support `--wait`, run `up -d` and check `ps` and `logs` until the services are ready.

### 4.2. Record Three Types of Evidence

```bash
# HTTP: page is currently at revision v1
curl -sS http://127.0.0.1:8080/

# Container IDs: write down or save for comparison
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab ps -q store

# Set a value in Redis, then read it back
docker compose -p compose-update-lab exec -T store redis-cli SET lesson:key persisted
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; if the output differs from standard curl, use `curl.exe`. The remaining `docker compose` commands work with the syntax above in an appropriate Docker terminal.

Expected values:

- HTTP returns `Revision: v1`.
- The two `ps -q` commands return two container IDs; let's label them **W1** for `web` and **S1** for `store`. Actual IDs differ on each machine.
- Redis returns `OK` on `SET` and `persisted` on `GET`.

Record the baseline observation table:

| Indicator | Before Editing |
| --- | --- |
| `web` container ID | W1 (record actual ID) |
| `store` container ID | S1 (record actual ID) |
| Access URL | `http://127.0.0.1:8080/` |
| HTTP content | `Revision: v1` |
| Value of `lesson:key` | `persisted` |

**Why record IDs?** Container and service names can stay identical after an update, whereas a **changed container ID** is clear proof that the old container was replaced.

## 5. Main Experiment: Edit Configuration and Re-run `up`

Open the **exact same `compose.yaml` file you just used**, edit **two lines in `web`**, and leave the `store` service untouched:

```diff
 services:
   web:
     environment:
-      DEMO_REVISION: v1
+      DEMO_REVISION: v2
     ports:
-      - "127.0.0.1:8080:80"
+      - "127.0.0.1:8081:80"
```

This diff snippet illustrates only the lines to change, not the entire YAML configuration. After editing, the file must still retain the full `image`, `command`, `healthcheck`, `store`, `networks`, and `volumes` sections.

### 5.1. Predict Before Running

Try answering:

1. Will the `web` container keep ID W1 or get a new ID?
2. Does Redis `store` need to be recreated when only `web`'s `environment` and `ports` changed?
3. Will `:8080` or `:8081` serve the new content?
4. Will the Redis key `lesson:key` still hold `persisted`?

### 5.2. Validate the New Configuration and Apply It

```bash
docker compose -p compose-update-lab config --quiet
docker compose -p compose-update-lab up -d --wait

docker compose -p compose-update-lab ps
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab ps -q store
```

Compose detects that `web`'s effective configuration changed, so it **normally recreates `web`**. `store` did not change, so its existing running container is kept. Specifically, you will see:

- `web` ID **W2 differs from W1**.
- `store` ID usually **remains S1**.
- `web`'s published port changed from `127.0.0.1:8080` to `127.0.0.1:8081`.
- The Redis volume remains intact and data inside it is not deleted.

Do not expect Compose output to match a fixed log format verbatim, as progress messages and rendering vary across versions. **Observing actual state** via `ps`, IDs, HTTP, and Redis is more reliable than matching a sample log string.

### 5.3. Verify Behavior After the Update

```bash
# New port returns revision v2
curl -sS http://127.0.0.1:8081/

# Old port no longer belongs to the lab's web service
curl -sS http://127.0.0.1:8080/

# Redis still retains the value written during the first up
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key

# Check logs if behavior does not match
docker compose -p compose-update-lab logs --tail=50 web
```

Expected result: port `8081` returns `Revision: v2`; port `8080` is no longer being listened on by the **lab's `web` service**. If another process on the host happens to use port `8080`, it might still answer HTTP, so do not rely solely on "the old port still responds" to conclude Compose failed.

The `lesson:key` key continues to hold `persisted`. In this round Redis was not recreated, and using a named volume also preserves data **even when the Redis container itself must be recreated** (see the additional experiment in section 8).

| Indicator | Before 2nd `up` | After 2nd `up` | Conclusion |
| --- | --- | --- | --- |
| `web` container ID | W1 | W2 | `web` was recreated |
| `store` container ID | S1 | S1 | Unchanged service was kept |
| Host port of `web` | 8080 | 8081 | New `ports` took effect |
| HTTP content | `Revision: v1` | `Revision: v2` | New `environment` entered the container and was used by the script |
| Redis `lesson:key` | `persisted` | `persisted` | Data was unaffected |

**Core insight:** Compose does not mutate `environment` or port mappings in-place inside a running container. It creates a new container with the updated configuration and brings the service to the desired state.

## 6. Control Experiment: Does `restart` Pick Up New Configuration?

Keep port `8081` and make another edit in `compose.yaml`:

```diff
     environment:
-      DEMO_REVISION: v2
+      DEMO_REVISION: v3
```

**Do not run `up` yet.** Try restarting the existing `web` container:

```bash
docker compose -p compose-update-lab restart web
curl -sS http://127.0.0.1:8081/
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'
docker compose -p compose-update-lab ps -q web
```

Expected result is **still `Revision: v2`**, and the variable inside the container is still `v2`. Reason: `restart` only stops and starts the **container created with configuration v2**, so the script regenerates HTML from the old environment variable. The container ID remains W2.

Apply configuration v3 with `up`:

```bash
docker compose -p compose-update-lab up -d --wait
curl -sS http://127.0.0.1:8081/
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'
docker compose -p compose-update-lab ps -q web
```

This time both the HTTP output and environment variable become `v3`; `web`'s ID changes to **W3**. This makes the distinction clear:

- **`restart`:** acts on the process lifecycle of an already existing container.
- **`up`:** evaluates the declarative configuration and updates containers when necessary.

Changing `ports`, `environment`, `command`, or mounts in YAML and running only `restart` is a common cause of "I edited the file, yet the app still runs the old config."

## 7. Running `up` Again When Nothing Changed

Keep the v3 file as-is, record ID W3, and run:

```bash
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab up -d --wait
docker compose -p compose-update-lab ps -q web
```

With the same configuration, the same image, and containers already in the desired state, the `web` ID **normally does not change**. Compose exhibits nearly **idempotent** behavior here: repeating the operation does not needlessly multiply containers or reset data.

Be careful not to interpret this as a guarantee that every `up` under every circumstance keeps IDs unchanged: if an image is updated, a container is missing, project/config changes, a service needs recovery, or you pass `--force-recreate`, the outcome can differ.

## 8. Additional Experiment: Recreating a Container with a Volume

To **directly test** data persistence when the `store` container is recreated, perform this only on the lab project:

```bash
# Read data and ID beforehand
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
docker compose -p compose-update-lab ps -q store

# Force recreation of just the store service (on the test project)
docker compose -p compose-update-lab up -d --wait --force-recreate store

# Compare ID and read data again
docker compose -p compose-update-lab ps -q store
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

The `store` ID afterward must differ from S1 if the command succeeded, yet Redis still reads `persisted` because the AOF file in `store_data` was reattached at `/data`. This experiment only confirms storage behavior in the tested case; volumes can still lose data due to deletion commands, disk failure, or host incidents, so **volumes do not replace backups**.

Compare data handling across actions:

| Action on Lab | Containers | Named Volume `store_data` |
| --- | --- | --- |
| `up` when only `web` changed | `web` recreated, `store` normally kept | Kept |
| `up --force-recreate store` | `store` is recreated | Reattached, data remains |
| `restart store` | Restarts the same container | Not removed |
| `down` | Removes project containers and networks | Named volumes **kept** by default |
| `down --volumes` | Removes containers/networks | **Removes** named volumes declared in the project and associated anonymous volumes, except external volumes |

In a development environment, you may want to keep sample data across sessions. In integration testing, you typically want to remove volumes **of each isolated job** after saving test results to ensure a clean state. In a single-host deployment, real data requires backups, restores, and an update plan independent of Compose recreating containers.

## 9. Which Changes Require a Different Update Approach?

### 9.1. Changing `image` or Building New Code

When changing a tag in `image:`, for instance from one tested version to another, `up` applies the new image configuration and recreates the service when needed. If the tag is not cached locally, Compose may pull the image according to the pull policy. If you use `build:` for your own source code, editing the code **does not mean** the old image updates on its own. Rebuild intentionally:

```bash
# For services with a build: attribute, build then up
docker compose -p compose-update-lab up -d --build
```

**Note for this lab:** the Compose file uses `image:` for `web` and `store` without declaring `build:`, so `--build` compiles no application code here. For images published to a registry, the standard workflow is updating the version/digest, running `pull` as appropriate, and then `up -d`. Do not assume editing code on the host or re-pushing the same tag will automatically update running containers.

### 9.2. Changing Interpolated Environment Variables

Besides literal values like `DEMO_REVISION: v3`, Compose supports variable interpolation from the shell and environment files. For example, if you change the port config to:

```yaml
ports:
  - "127.0.0.1:${HOST_PORT:-8081}:80"
```

When you change `HOST_PORT` in the interpolation source and re-run `up`, Compose evaluates the **interpolated configuration**. Run `docker compose config` with the **same `-f`, `--env-file`, project, and shell variables** as `up` to inspect the exact effective configuration.

Distinguish:

- `.env` or `--env-file` can supply values for **Compose interpolation**.
- Service-level `environment` or `env_file` decides which variables are injected into the **container environment**.
- `secrets` allows applications to receive file-based secrets if supported by the image, but protecting the source file and read permissions still requires careful design; modifying a secret source does not automatically make running processes reload the value.

Do not print real secret contents in examples, do not commit files with credentials, and do not post interpolated `config` output in public places.

### 9.3. Adding a Dependent Service

In this lab, `web` does not need Redis to render the page, so there is no `depends_on`. If this were a real API that must connect to Redis, you could declare:

```yaml
services:
  api:
    image: example-api:1.0   # illustrative image, not present in this lab
    depends_on:
      store:
        condition: service_healthy
    networks:
      - app_net
```

With `store` having a `healthcheck`, `condition: service_healthy` helps Compose wait for Redis to be ready before creating the dependent service during stack startup. However, it does not replace retries if connections drop at runtime, does not run migrations automatically, and does not prove every Redis or API feature works.

## 10. Comparison Table of Commonly Confused Commands

| Command | Primary Effect | When to Use? |
| --- | --- | --- |
| `docker compose up -d` | Creates/runs the stack; applies changed config and images by recreating when needed | After editing `compose.yaml` or when recovering services |
| `docker compose up -d --wait` | Like `up -d`, plus waits for supported running/healthy states | When subsequent steps require services to be ready |
| `docker compose restart web` | Restarts the existing `web` container; **does not** apply new environment/ports | When you only need to restart the process with the current container config |
| `docker compose stop` / `start` | Stops/starts existing containers | Pausing the stack without removing containers |
| `docker compose up -d --no-recreate` | Does not recreate existing containers even if configuration needs updating | Only when you intentionally want to skip updating existing containers |
| `docker compose up -d --force-recreate` | Forces recreation of target containers, even if config has not changed | Lifecycle testing or controlled recovery requiring recreation |
| `docker compose pull` | Pulls images per declarations | Preparing newer images before `up`; `pull` alone does not replace containers |
| `docker compose up -d --build` | Builds services with `build:` and applies the stack | When source code/Dockerfile used to build an image has changed |
| `docker compose down` | Removes the project's containers and networks | Stopping and tearing down the stack; named volumes are kept by default |
| `docker compose down --volumes` | Also removes volumes within the command's scope | Cleaning a **test project** when you truly accept deleting data |

In the table, commands are written concisely; when practicing with this lab, **append `-p compose-update-lab`** after `docker compose` so you always target the same project.

## 11. Diagnosing When `up` Behaves Unexpectedly

First check **whether you are targeting the right project, file, and Docker context**. The same service name `web` can exist in multiple projects; if you omit `-p`, you might create a new stack instead of updating the running one.

Use these inspection commands:

```bash
# Effective configuration after Compose parses YAML and environment variables
docker compose -p compose-update-lab config

# Containers, status, and ports
docker compose -p compose-update-lab ps

# Latest service logs
docker compose -p compose-update-lab logs --tail=100 web
docker compose -p compose-update-lab logs --tail=100 store

# Environment variable the web container actually holds
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'

# Check data value in Redis
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

If running `config` with real data, be cautious because sensitive values can appear in the output.

| Symptom | Possible Cause | Inspection and Resolution Steps |
| --- | --- | --- |
| `up` finishes but HTTP still shows v2 | Only ran `restart`; wrong project; edited a different file than the one used for `up` | Compare `config`, `ps -q`, actual vars in container; use the right project and `up -d` |
| Cannot access `:8081` | Web not healthy yet, port occupied, wrong publish/bind, or Nginx command error | `ps`, `logs web`, `config`, test request to the exact `127.0.0.1` address |
| `web` ID did not change despite thinking YAML changed | Effective values did not change, or `--no-recreate` was used | Check `config` and command flags; verify the file was saved |
| `store` ID changed despite not editing `store` | Used `--force-recreate`, image changed, different project/context, or old container was missing | Check the command used, `ps`, config, and image status |
| Redis data empty after update | Volume deleted, volume/mount changed, different project used, or wrong DB/key queried | Check project name, mounts, `volumes`, cleanup history, and backups |
| `up` reports `port is already allocated` | Host port is already used by another process/container | Change the host port in Compose or free the process holding the port |
| Service reports `unhealthy` | Healthcheck command failed or app is not ready | Check `logs`, run healthcheck inside container, adjust timing and check method |
| Two CI jobs interfere with each other | Colliding project name, host port, or external volume | Use a unique project per job, prefer internal networks, clean up the right project after tests |

**An important lesson about healthchecks:** "running" only indicates the container process is alive; "healthy" depends on the declared check command. `up --wait` does not replace end-to-end API testing. For multi-container apps, add business-flow tests after services report healthy.

## 12. Safe Lab Cleanup

When finished, if you want to keep Redis data for next time:

```bash
docker compose -p compose-update-lab down
```

If you need to wipe the **test data** of just this lab to start again from a blank slate:

```bash
# ONLY use if this project is indeed the lab and data is allowed to be deleted
docker compose -p compose-update-lab down --volumes
```

Before running the second command, verify the project name and the data in the volumes. Never carry a `down --volumes` habit into production applications: deleting volumes can destroy data you need to keep, with no recovery if there is no backup.

## 13. Self-Check Exercises

### Exercise 1. Explain the Result

Someone runs the v1 stack, edits `DEMO_REVISION` from `v1` to `v2`, and then runs `docker compose restart web`. HTTP output still shows `v1`. Is this a Docker bug? List the command to run and the evidence to check.

**Suggested Answer:** Not a Compose bug. The container created from the v1 config keeps the v1 environment on restart. Run `docker compose up -d` for the right project to recreate the necessary container; inspect `ps -q web`, the environment variable inside, and the HTTP response.

### Exercise 2. Proof of Recreation

You observe that the container name `compose-update-lab-web-1` stays the same before and after `up`, yet its ID changed from W1 to W2. What does that prove? Was the Redis volume deleted?

**Suggested Answer:** The `web` container was replaced with a new one while its name stayed stable by project/service. Replacing `web` does not delete the Redis volume. When the volume is reattached per configuration without destructive operations, its data remains intact.

### Exercise 3. Choose the Update Method

Pick the appropriate operation for each goal:

1. Change `environment` and `ports` of a running service.
2. Only restart the process while keeping the existing container configuration.
3. Edited the Dockerfile and source code for a service declaring `build:`.
4. Verify whether a named volume persists after its container is recreated.
5. Clean up all temporary database data of a finished CI job.

**Suggested Answer:** (1) `up -d`; (2) `restart`; (3) `up -d --build`; (4) `up -d --force-recreate <service>` then read data back; (5) `down --volumes` **only on an isolated CI project** after archiving artifacts/test results.

### Exercise 4. Level Up

Change `web`'s host port to `8082`, run `config`, predict the ID, run `up`, and compare. Then answer: if a dependent service changes from "healthy" to "unhealthy", what does `depends_on: condition: service_healthy` help with at stack startup, and what must the application still handle itself when the dependency loses connectivity later?

**Suggested Answer:** `web` will be recreated because its port mapping changed; content at `:8082` reflects the current environment value. `depends_on` coordinates readiness conditions at initialization time; the application still needs timeouts, bounded retries, and runtime connection-error handling.

## 14. Completion Checklist

- [ ] I created the `web + store` stack using `docker compose up`.
- [ ] I know how to check the merged configuration with `docker compose config` before updating.
- [ ] I recorded container IDs, URL, HTTP content, and Redis data before editing YAML.
- [ ] I changed `DEMO_REVISION` and `ports`, re-ran `up`, and verified evidence after the update.
- [ ] I can explain why `restart` does not apply new environment values from YAML.
- [ ] I verified a container can be recreated while its named volume preserves data.
- [ ] I can distinguish changing configuration, changing images, rebuilding code, and changing data.
- [ ] I understand the limits of healthcheck/`depends_on` and know how to use `ps` and `logs` on errors.
- [ ] I cleaned up the right lab project and understand when `down --volumes` causes data loss.

**Key takeaway:** When re-running `docker compose up` after editing files, trace **effective config → container ID → ports and app behavior → volume data**. That is how you prove Compose applied the change, avoiding guesswork from a single log line or container name. This skill applies directly to development stacks, reproducible integration tests, and single-host deployments; at each scope, managing secrets, persistent data, and downtime risk requires dedicated policies.
