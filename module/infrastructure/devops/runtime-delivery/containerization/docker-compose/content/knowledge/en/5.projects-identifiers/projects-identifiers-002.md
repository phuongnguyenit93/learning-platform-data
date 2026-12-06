# Determining project names from `-p`, `COMPOSE_PROJECT_NAME`, `name`, and directories

## 1. A project is the identifier of a Compose stack

In **DEVOPS_DOCKER_COMPOSE**, you declare and operate multi-container applications using services, networks, volumes, environment variables, and healthchecks. When the same machine runs multiple instances of an application—such as a development environment, an integration test run, and a deployment on a single host—Docker Compose needs to know **which resources belong to the same application**. That is the role of the **project name**.

For example, the same `compose.yaml` file describing two services `web` and `db` can be run as two independent projects: `shop-dev` and `shop-test`. Each project typically gets containers, networks, and volumes named within its own scope. If you run `up`, `ps`, `logs`, or `down` with a **different project name**, you may end up affecting a different stack even though the Compose file is identical.

Objectives of this lesson in the **Projects and Identifiers** chapter:

1. Correctly state the **precedence order** when determining the project name from the `-p` flag, `COMPOSE_PROJECT_NAME` variable, `name:` field, and directory name.
2. Predict the project name before running based on the command, environment, file contents, and Compose file location.
3. Use `docker compose config` and inspection commands to **verify** the actual name.
4. Distinguish **project name**, **service name**, **container name**, network name, and volume name.
5. Create two stacks from one configuration while isolating containers, internal DNS, and data; recognize conflict cases such as fixed host ports or `external` resources.

> **Scope:** This lab uses Docker Compose V2 with the `docker compose` syntax. Create/delete commands should only be run on dedicated lab projects. Do not run cleanup commands on real projects before confirming their exact names and data.

## 2. Exact precedence order

When there are no configuration errors, Docker Compose determines the project name in order **from highest to lowest**:

| Precedence | Source | Example | Key point to remember |
| --- | --- | --- | --- |
| **1 — Highest** | CLI flag `-p` / `--project-name` | `docker compose -p shop-test up -d` | Overrides all sources below |
| **2** | Environment variable `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop-ci` | Applies when `-p` is absent |
| **3** | Top-level `name:` attribute of the Compose model | `name: shop-local` | When merging multiple files with `name:`, the last `name` value is applied |
| **4** | Project directory name | Directory `warehouse/` → `warehouse` | Used when none of the three sources above exist; the project directory can be adjusted with `--project-directory` |
| **5 — Fallback** | Current directory name when no configuration file is specified | Currently in `workspace-demo/` → `workspace-demo` | Considered only when no valid higher-precedence naming source exists |

**Rule of thumb:** `-p` > `COMPOSE_PROJECT_NAME` > `name:` > project directory name > current directory (in fallback cases).

Project names must follow identifier rules: use only **lowercase letters `a-z`, digits `0-9`, hyphens `-`, and underscores `_`**, and **the first character must be a lowercase letter or digit**. Names like `shop-test`, `team_a`, and `ci123` are valid. Do not rely on directory names with uppercase letters, spaces, or Vietnamese diacritics; provide a valid name via `-p`, `COMPOSE_PROJECT_NAME`, or `name:`.

### 2.1. `-p` beats every other source

Suppose the file contains:

```yaml
name: from-file
services:
  web:
    image: nginx:stable-alpine
```

And the shell environment has `COMPOSE_PROJECT_NAME=from-env`. The command:

```bash
docker compose -p from-cli -f compose.yaml config
```

will yield the effective project name **`from-cli`**. The `-p` flag binds the project name for **that command invocation**; it does not modify the `name` field in the file and does not alter shell environment variables.

Practical consequence: to view logs or clean up the **exact** stack you just started with `-p from-cli`, continue passing `-p from-cli`:

```bash
docker compose -p from-cli -f compose.yaml ps
docker compose -p from-cli -f compose.yaml logs web
docker compose -p from-cli -f compose.yaml down
```

If you omit `-p` in subsequent commands, Compose may pick `from-env` or `from-file`, making you think you stopped the stack while the `from-cli` containers keep running.

### 2.2. `COMPOSE_PROJECT_NAME` precedes `name:`

This variable can be supplied from the shell environment or an environment source loaded by Compose. Example on **bash/zsh**:

```bash
COMPOSE_PROJECT_NAME=from-env docker compose -f compose.yaml config
```

In **Windows PowerShell**:

```powershell
$env:COMPOSE_PROJECT_NAME = 'from-env'
docker compose -f compose.yaml config
Remove-Item Env:COMPOSE_PROJECT_NAME
```

Only use the PowerShell snippet above when you know changing the variable in the current session will not affect other tasks. If the variable already holds an important value, save and restore its previous value instead of removing it.

Another approach is to create a separate file containing Compose input configuration, such as `.env.lab`:

```dotenv
COMPOSE_PROJECT_NAME=from-env
```

Then:

```bash
docker compose --env-file .env.lab -f compose.yaml config
```

If the shell already has `COMPOSE_PROJECT_NAME` set, the shell value can **take precedence over** the variable of the same name loaded from `--env-file`. Therefore, when the result does not match expectations, check **both the shell environment** and the loaded file, then inspect the resolved configuration with `config`.

**Important distinction:** `COMPOSE_PROJECT_NAME` is a variable used by Compose to determine the project name and can be used for **interpolation** in the configuration. It does not automatically become an environment variable inside **every container**; only variables you declare under `environment` or `env_file` in a service are passed according to their respective rules.

### 2.3. `name:` is a top-level field in the file

```yaml
name: from-file

services:
  web:
    image: nginx:stable-alpine
```

`name:` sits at the same level as `services:`, `networks:`, and `volumes:`. It is **not** placed inside a service's configuration:

```yaml
# INCORRECT usage: this is not how to set the project name
services:
  web:
    name: from-file
    image: nginx:stable-alpine
```

The second snippet is not a valid model for setting the project name; Compose may report that the `name` attribute is unsupported on a service. When a file already contains `name:`, two people running Compose from two different directories **can still use the same project name** if they operate against the same Docker Engine/context and do not specify a different name. This is why `-p` is commonly used in CI or for multiple clones on one host.

### 2.4. Without the sources above: using the directory name

Suppose you have this structure:

```text
workspace/
└── payments/
    └── compose.yaml
```

The `compose.yaml` file has no `name:`, the shell has no `COMPOSE_PROJECT_NAME`, and the command has no `-p`. When using the Compose file in the `payments` directory, the default project name is **`payments`**.

Moving an identical copy of the file to `workspace/orders/compose.yaml` can result in the default project **`orders`**. The YAML content does not need to change; the file location and project directory changed.

Because directory names can easily change accidentally when cloning a repo, opening a new folder, or running on a CI runner, you should not treat the default project name as a stable identifier for long-lived environments.

## 3. How `-f` and `--project-directory` affect the directory-name fallback

The directory your **terminal is currently in** is not necessarily the directory that determines the project name. When specifying a Compose file via `-f` without `-p`, `COMPOSE_PROJECT_NAME`, or `name:`, the project directory defaults to the directory containing the **first** Compose configuration file; you can override the project directory with `--project-directory`.

Example:

```text
workspace/
├── scripts/
└── app-stack/
    ├── compose.yaml
    └── compose.dev.yaml
```

Standing in `workspace/scripts/` and running:

```bash
docker compose -f ../app-stack/compose.yaml config
```

If the file has no `name:`, the default name based on the project directory is **`app-stack`**, not `scripts`. With multiple `-f` flags, the location of the first file is also the default base for relative paths when merging files in the standard way.

When using `--project-directory` to explicitly set the project directory, the default value is derived from the new directory if all higher-precedence naming sources are absent. This option also affects how Compose resolves certain relative paths and environment files. Consequently, verify **both the project name and effective paths** with `docker compose config` before running `up`.

```bash
docker compose \
  --project-directory ../app-stack \
  -f ../app-stack/compose.yaml config
```

In the example above, the declared project directory remains `app-stack`. If you want to change the project name **without changing the base for path resolution**, `-p custom-name` usually expresses that intent more clearly.

> **Verification rule:** `-f` selects configuration files; `--project-directory` sets the project directory; `-p` sets the project name. These are related concepts, but they are **not synonymous**.

## 4. Merging multiple files: which `name:` is selected?

Docker Compose allows merging a base file with supplementary files. Look at two example files:

```yaml
# compose.yaml
name: from-base
services:
  web:
    image: nginx:stable-alpine
```

```yaml
# compose.ci.yaml
name: from-ci
services:
  web:
    environment:
      CI_MODE: "true"
```

Run:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

Without `-p` or `COMPOSE_PROJECT_NAME`, the project name after merging is **`from-ci`** because `name:` in the later supplementary file overrides `name:` from the earlier file. Changing the file order can **change the project name** and how configuration is merged.

In CI, to prevent an override file from unexpectedly renaming resources, use a consistent command with an explicit project name:

```bash
docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml up -d

docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml ps

docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml down
```

`ci-4821` is just an example; in real pipelines use a valid and unique job identifier. If two jobs run concurrently on the same Docker Engine, sharing the **same project name** can cause them to manage the same resources, modifying or deleting each other's containers.

## 5. From project name to containers, networks, and volumes

Compose uses the project name to group resources managed by a project. With Docker Compose V2, actual names typically take the form:

| Resource | Original declaration | Typical name format when project is `inventory-dev` |
| --- | --- | --- |
| Container replica #1 | Service `web` | `inventory-dev-web-1` |
| Container replica #1 | Service `db` | `inventory-dev-db-1` |
| Default network | No custom network declared | `inventory-dev_default` |
| Declared network | `networks: backend:` | `inventory-dev_backend` |
| Named volume | `volumes: db_data:` | `inventory-dev_db_data` |

Actual names may differ if the configuration uses custom resource names, `external: true`, or corresponding mechanisms. Do not write scripts hardcoding container name patterns; prefer Compose syntax such as `docker compose -p inventory-dev ps -q web` or `docker compose -p inventory-dev exec web ...`.

**Four names to distinguish:**

1. **Project name:** identifies the entire stack, e.g., `inventory-dev`.
2. **Service name:** the key under `services:`, e.g., `web`; containers on the same network typically reach this service using the DNS name `web`.
3. **Container name:** the name of a specific container, typically generated by Compose from project + service + replica. A service can have multiple replicas.
4. **Hostname:** the host name inside the container; setting `hostname:` does not change the project or service name.

Do not overuse `container_name:` to hardcode container names. When `container_name` is declared, Compose cannot scale that service to multiple replicas. Two different projects configured with the same `container_name` will also collide on container names on a single Docker Engine.

### 5.1. Project-scoped names vs. shared names

Example:

```yaml
name: inventory-dev
services:
  db:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Volumes declared here typically receive project-prefixed names, so `inventory-dev` and `inventory-test` can have **two separate volumes**. However, if you use a configuration like:

```yaml
volumes:
  db_data:
    external: true
    name: shared-db-data
```

then both projects can point to **one external volume** `shared-db-data`. Changing the project name does not automatically separate external resources, nor does it resolve data or access permission conflicts.

Similarly, a network with a fixed `name:` or `external` is not namespaced per project. Inspect the specific configuration before concluding that stacks are completely isolated.

### 5.2. A project name does not isolate host ports

Two projects can both run Nginx containers on internal port `80` without interfering with each other. However, if **both publish `"8080:80"` on the same host IP**, the second project risks failing with `port is already allocated`. The project name manages Compose resource identification and scoping; it **does not partition ports of the host operating system**.

In parallel integration testing environments, prefer letting services communicate via internal DNS names on the project network; only publish ports to the host when needed, and use non-conflicting host ports.

## 6. Project name prediction table by inputs

Assuming all names are valid; when no other information is specified, the Compose file is located in the `myapp/` directory:

| `-p` | `COMPOSE_PROJECT_NAME` | Top-level `name:` | Project directory | Result |
| --- | --- | --- | --- | --- |
| `release-9` | `ci-4` | `shop` | `myapp` | **`release-9`** |
| — | `ci-4` | `shop` | `myapp` | **`ci-4`** |
| — | — | `shop` | `myapp` | **`shop`** |
| — | — | — | `myapp` | **`myapp`** |
| — | — | `base` then `overlay` in a later `-f` file | `myapp` | **`overlay`** |
| `fix-demo` | — | `overlay` | `myapp` | **`fix-demo`** |
| — | — | — | Selected by `--project-directory` as `sandbox/` | **`sandbox`** |

**Note:** The "—" symbol in the table means that source is not provided. If `COMPOSE_PROJECT_NAME` is set in the **shell** even though you do not see it in `compose.yaml`, count it at the second precedence level. Likewise, a `.env` file or `--env-file` can supply this variable during Compose execution.

## 7. Lab: running two projects from the same file

The following lab requires no custom application or Dockerfile. You will run two stacks `sandbox-a` and `sandbox-b` from the same file, and observe containers, networks, volumes, and Redis data.

### 7.1. Preparation

Requires a running Docker Engine, working Docker Compose V2, and ability to pull Nginx/Redis images. Create a new lab directory, such as `project-name-lab/`, containing `compose.yaml`:

```yaml
name: identifier-lab

services:
  web:
    image: nginx:stable-alpine
    environment:
      LAB_MODE: ${LAB_MODE:-development}
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  backend:

volumes:
  cache_data:
```

No `ports:` are declared: we only need containers to reach each other within each project's internal network, which allows running multiple projects on the same host without competing for a fixed published port.

`web` and `cache` are two independent services in this lab. `web` does not actually call Redis, so no artificial `depends_on` is added. Redis writes AOF into `/data` mounted on a named volume so we can observe the data lifecycle. `LAB_MODE` illustrates Compose variable interpolation, not a factor determining the project name.

### 7.2. Predict, then inspect the default name

From the lab directory, run:

```bash
docker compose config
```

Look for `name: identifier-lab` in the processed output from Compose. This is a reasonable prediction if neither `-p` nor `COMPOSE_PROJECT_NAME` is set in the current environment. If the output is not `identifier-lab`, first check active environment variables or loaded configuration sources.

Try `-p` to prove highest precedence **without creating containers**:

```bash
docker compose -p sandbox-a config
docker compose -p sandbox-b config
```

The output should contain the effective project name `name: sandbox-a` and `name: sandbox-b`, respectively. Do not use `config --quiet` when you want to **inspect the name**: that flag is suitable for validation but normally does not print the configuration model.

### 7.3. Create two stacks

```bash
docker compose -p sandbox-a up -d --wait
docker compose -p sandbox-b up -d --wait

docker compose -p sandbox-a ps
docker compose -p sandbox-b ps
```

Each project has its own `web` and `cache` services. If your Compose version does not support `--wait`, replace it with `up -d` and check `ps` and `logs` until the services are ready. Sharing the Nginx/Redis images does not cause the two projects to share containers.

Read the container IDs of the `cache` service in both projects:

```bash
docker compose -p sandbox-a ps -q cache
docker compose -p sandbox-b ps -q cache
```

The two IDs must be different. You can also inspect resources by Compose labels:

```bash
docker network ls --filter label=com.docker.compose.project=sandbox-a
docker network ls --filter label=com.docker.compose.project=sandbox-b
docker volume ls --filter label=com.docker.compose.project=sandbox-a
docker volume ls --filter label=com.docker.compose.project=sandbox-b
```

Resources created by Compose usually carry labels for the project and service/volume. Displayed names also typically have the `sandbox-a_` or `sandbox-b_` prefix for networks/volumes.

### 7.4. Prove data isolation

Write a key only to `sandbox-a`'s Redis:

```bash
docker compose -p sandbox-a exec -T cache redis-cli SET project:key only-a
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

Result:

- `sandbox-a`: `SET` returns `OK`, `GET` returns `only-a`.
- `sandbox-b`: `project:key` does not exist because this Redis instance uses a separate container and volume.

Now write a different value in `sandbox-b`:

```bash
docker compose -p sandbox-b exec -T cache redis-cli SET project:key only-b
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

The two projects continue reading back `only-a` and `only-b`, respectively. This is direct evidence of data isolation **when resources are created per project by Compose and no external/shared resources are used**.

### 7.5. Stop one project without affecting the other

```bash
docker compose -p sandbox-a down
docker compose -p sandbox-b ps
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

Project `sandbox-a` has had its containers/network removed. Project `sandbox-b` continues serving and Redis still holds `only-b`. The named volume of `sandbox-a` remains because a standard `down` does not delete it.

If you start `sandbox-a` again, Redis will pick up the old AOF on the named volume:

```bash
docker compose -p sandbox-a up -d --wait
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
```

The expected output is `only-a`. When the lab is finished and you confirm that test data may be deleted, clean up **each project individually**:

```bash
docker compose -p sandbox-a down --volumes
docker compose -p sandbox-b down --volumes
```

**Caution:** `down --volumes` removes named volumes declared in the project and associated anonymous volumes. Use it here only because the lab Redis data is disposable. In deployment environments with real data, you need backup/restore procedures, volume protection, and risk assessment before cleanup.

## 8. Common scenarios when identifying projects

### 8.1. Two developers clone the same repo on one Docker Engine

If the file has `name: webapp`, each person running `docker compose up -d` may end up operating on the **same `webapp` project** on that Engine. Merely having different clone paths does not separate them if `name:` has higher precedence. The solution is to assign distinct names:

```bash
docker compose -p webapp-alice up -d
docker compose -p webapp-bob up -d
```

In this example, the projects are independent provided networks, volumes, and container names are not configured as shared; fixed host ports still need separate handling.

### 8.2. Multiple CI jobs running integration tests in parallel

A pipeline running jobs `ci-101` and `ci-102` on the same runner needs two different project names:

```bash
docker compose -p ci-101 -f compose.yaml -f compose.test.yaml up -d
docker compose -p ci-102 -f compose.yaml -f compose.test.yaml up -d
```

Of course, this example assumes you **have** a suitable `compose.test.yaml` file. The lab only creates a single `compose.yaml` file. In real CI, keep the same project name and the same `-f` set across `up`, test execution, log collection, and `down`; do not accidentally clean up another job's project. Test outcomes should be determined from the test runner's exit code, not merely from container `running` status.

### 8.3. Does changing the project name "rename" a running stack?

No. Suppose you ran project `old-app`, then changed `name: old-app` to `name: new-app` and ran `up` without `-p` or a higher-precedence variable. Compose will treat `new-app` as a **different project**; `old-app` resources may still be running. Docker Compose does not automatically "migrate" containers, volumes, and networks from an old project to a new project.

Therefore, when changing the identifier of a stateful stack:

1. Confirm the old project and actual resource names.
2. Plan data migration, networking, downtime, and the new naming convention.
3. Verify data/application health in the new project before shutting down the old project.
4. Clean up old resources only after an appropriate rollback/backup plan is in place.

Never use `down --volumes` on the old project as a way to "finish renaming" when the volume holds data that must be kept.

### 8.4. One project, but invoked from two different directories

Suppose `compose.yaml` has no `name:`, and two people work on the same host but specify different files via `-f`. When the base project directory differs, the default project name can also differ. Explicitly pass `-p` in long-lived administrative commands or intentionally use a fixed `name:`, rather than relying on where the terminal happens to be.

## 9. Common mistakes and troubleshooting

| Symptom | Common cause | Verification and resolution |
| --- | --- | --- |
| `up` creates another stack instead of updating the old stack | Forgot `-p` or the project name source changed | Run `config` with the exact flags, check `docker compose ls` and `ps` per project |
| `down` finishes yet containers are still running | `down` used a different project name than `up` | Reuse the exact same `-p`, `-f` files, and Docker context |
| `name:` is ignored | Shell has `COMPOSE_PROJECT_NAME`, or CLI has `-p` | Check precedence order and env sources; inspect with `config` |
| Changing `-f` order changes the project name | Files contain multiple different `name:` fields | Check merged `config` output, pin `-p` if needed |
| Invalid project name | Contains uppercase, spaces, or invalid starting character | Use lowercase letters, digits, `-`/`_` according to rules |
| Two projects still compete for port `8080` | Publishing the same host IP:port | Use distinct host ports or do not publish when only internal networking is needed |
| Two projects modify the same data | Sharing an external volume/network or fixed name | Inspect `volumes`, `networks`, `external`, `name`, and avoid unintended sharing |
| Cannot scale a service | Fixed `container_name:` or fixed host port publishing | Remove `container_name` when scaling is needed; design appropriate publishing/load balancing |
| App cannot find database | Wrong service DNS or in a different project's network | Inspect networks and call the service by its exact name within the shared network |
| Using `.env` but the name is still unexpected | Shell value takes precedence over variable of the same name in env-file | Check shell, `--env-file`, and `config` output |

### Quick diagnostic command set

```bash
# Effective project name and configuration
docker compose -p expected-name config

# Compose projects currently tracked by Docker
docker compose ls -a

# Services belonging to the right project
docker compose -p expected-name ps -a

# Containers by project label
docker ps -a --filter label=com.docker.compose.project=expected-name

# Networks/volumes by project label
docker network ls --filter label=com.docker.compose.project=expected-name
docker volume ls --filter label=com.docker.compose.project=expected-name
```

`docker compose ls -a` helps view recognized projects, including stopped stacks whose containers still exist; a project where all containers were removed by `down` may no longer appear even though its named volumes have not been deleted. Run these commands against the **same Docker context/Engine** used for `up`. The same project name on two different Docker Engines does not mean they manage the same containers.

## 10. Practice predicting project names

**Question 1.** File `compose.yaml` in `/work/cart/` contains `name: cart-local`. The shell currently has `COMPOSE_PROJECT_NAME=cart-ci`. The operator runs `docker compose -p cart-pr-8 up -d`. What is the project name?

**Answer:** `cart-pr-8`, because `-p` has the highest precedence.

**Question 2.** Neither `-p` nor `COMPOSE_PROJECT_NAME` is set. The first file declares `name: core`, and the second override file declares `name: staging`. The command uses `-f compose.yaml -f compose.staging.yaml`. What is the project name?

**Answer:** `staging`, because `name:` from the last merged file has that value.

**Question 3.** The Compose file has no `name:`, and the shell has no `COMPOSE_PROJECT_NAME`. You are in `/work/tools/` and run `-f ../service-a/compose.yaml`. By default, what is the project name?

**Answer:** `service-a`, because the default project directory is based on the directory containing the selected Compose file, not simply where the terminal is located.

**Question 4.** Two projects `test-a` and `test-b` both declare `ports: ["8080:80"]`. Do different project names guarantee parallel execution?

**Answer:** No. Both services are attempting to bind the same host IP:port; separate the host ports or communicate only internally over the Compose network.

**Question 5.** Two projects have different names, but both use `external: true` with `name: shared-db-data`. Do Redis/PostgreSQL in the two projects have strictly separate data?

**Answer:** No. Both can point to the same external volume; project names do not isolate resources that are intentionally shared. For databases, multiple processes sharing a single data directory also risks data corruption.

**Question 6.** You initially start the stack with `docker compose -p billing-dev up -d`, then run `docker compose down` in the same directory where the YAML has `name: billing`. Why might `billing-dev` still be running?

**Answer:** The `down` command selected project `billing` instead of `billing-dev`. You need to pass `-p billing-dev` and the appropriate configuration to stop the right stack.

## 11. Checklist before running or cleaning up a Compose project

- [ ] I know which naming source has the highest precedence currently active: `-p`, `COMPOSE_PROJECT_NAME`, `name:`, or project directory.
- [ ] I checked the `-f` files in the exact order and know whether any `name:` field is overridden.
- [ ] I used `docker compose config` to confirm the effective project name and configuration.
- [ ] I do not use a directory name with invalid characters as the default project name.
- [ ] I distinguish project name from service, container, hostname, network, and volume names.
- [ ] CI jobs or stacks sharing an Engine have distinct project names and non-conflicting host ports.
- [ ] I know which networks/volumes are namespaced by project and which are `external` or fixed-name.
- [ ] `ps`, `logs`, `exec`, and `down` commands reuse the **exact project name** used during `up`.
- [ ] I verified whether data inside volumes may be deleted before running `down --volumes`.

**Takeaway:** The precedence order for determining a project name is **`-p` → `COMPOSE_PROJECT_NAME` → top-level `name:` → project directory name → current directory in fallback cases**. Verify the result with `docker compose config`. When operating multiple Compose stacks on the same host, clear and consistent project names isolate containers, networks, and volumes and reduce the risk of accidental operations; however, you must still manage host ports, shared resources, secrets, and persistent data.
