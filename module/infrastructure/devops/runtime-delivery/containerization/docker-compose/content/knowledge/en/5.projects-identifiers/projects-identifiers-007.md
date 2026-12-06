# Running multiple copies of the same application without project collisions

## Objective and context

In the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we need to solve a familiar situation: two developers or two integration test suites use the **same Compose file** and want to run two copies of the application on the **same Docker Engine**. Each copy needs its own containers, network, and data; stopping or removing one copy must not accidentally affect the other.

After this lesson, you will be able to:

- Understand what a **Compose project** is and why the project name determines resource scope.
- Use `-p`, `COMPOSE_PROJECT_NAME`, or `name:` to assign a distinct identifier to each copy.
- Control which resources are named by project and which resources **can still collide**, especially host ports and explicitly specified names.
- Bring up two Nginx–Redis stacks simultaneously from the same `compose.yaml`, with separate environment variables, healthchecks, and named volumes.
- Confirm data does not leak between the two projects; stop, update, and remove each copy within its proper scope.

**Core principle:** Docker Compose groups services into a **project**. Two runs of `docker compose up -d` with the **same project name** typically operate on the **same Compose application**, rather than creating two independent copies.

## 1. A Compose project is the resource management boundary

A project is a collection of services, containers, networks, volumes, and related resources managed together by Compose. Compose uses the **project name** to name and label many resources.

Given `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

If using project name `app_alpha`, resource names typically look like:

| Resource type | Example in project `app_alpha` |
| --- | --- |
| Container for service `web` | `app_alpha-web-1` |
| Container for service `cache` | `app_alpha-cache-1` |
| Default network | `app_alpha_default` |
| Named volume `cache_data` | `app_alpha_cache_data` |
| Compose label on resources | `com.docker.compose.project=app_alpha` |

Compose V2 and later typically use `-` between project, service, and index in **auto-generated container names**; network and volume names typically use `_` between project and logical name. This is a default naming convention—do not treat an auto-generated name as a stable API to hardcode in scripts.

When creating another project `app_beta`, Compose creates **different** containers, a different default network, and a different named volume for `app_beta`. Even though both copies have logical services named `web` and `cache`, they are managed separately.

~~~mermaid
flowchart TB
    F["One compose.yaml"] --> A["Project app_alpha"]
    F --> B["Project app_beta"]
    A --> AW["web, cache"]
    A --> AN["Network app_alpha_default"]
    A --> AV["Volume app_alpha_cache_data"]
    B --> BW["web, cache"]
    B --> BN["Network app_beta_default"]
    B --> BV["Volume app_beta_cache_data"]
~~~

**Note:** projects separate default management scope, **they do not automatically create a separate Docker Engine or virtual machine**. Projects on the same host still share CPU/RAM resources, the image cache, and the host's TCP/UDP port space.

## 2. Choosing a project name: `-p`, environment variable, and `name:`

Compose has several ways to determine the project name. Precedence order from highest to lowest:

1. **CLI option `-p PROJECT_NAME`**, e.g., `docker compose -p app_alpha up -d`.
2. **Environment variable `COMPOSE_PROJECT_NAME`**.
3. **Top-level `name:` field** in the Compose file; when using multiple `-f` files, `name:` is taken from the merged configuration, with the last value taking effect.
4. **Project directory name** (typically the directory containing the first selected Compose file, or the directory specified by `--project-directory`).
5. **Current working directory name** if no Compose file is specified and none of the naming methods above are present.

### Method 1: Use `-p` per invocation

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

`-p` is very convenient for CI/CD, preview environments, integration testing, and running multiple copies from the same directory. Valid project names may only contain lowercase letters `a-z`, digits `0-9`, `-`, or `_`; the first character must be a lowercase letter or digit.

Valid examples: `demo1`, `test_pr_42`, `feature-login`. Avoid uppercase letters, spaces, Vietnamese diacritics, or special characters in project names.

### Method 2: Use `COMPOSE_PROJECT_NAME`

In Bash:

~~~bash
COMPOSE_PROJECT_NAME=app_alpha docker compose up -d
COMPOSE_PROJECT_NAME=app_beta docker compose up -d
~~~

In PowerShell:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "app_alpha"
docker compose up -d

$env:COMPOSE_PROJECT_NAME = "app_beta"
docker compose up -d
~~~

Environment assignment syntax varies by shell, while Compose behavior stays the same. When both `-p` and `COMPOSE_PROJECT_NAME` are present, **`-p` takes precedence**.

### Method 3: Declare `name:` in the Compose file

~~~yaml
name: local-app

services:
  web:
    image: nginx:alpine
~~~

Running `docker compose up -d` in that context uses project name `local-app`, unless overridden by `-p` or `COMPOSE_PROJECT_NAME`. The `name:` field is helpful for a clear default identifier, but **a single fixed `name:` value does not automatically create multiple copies**.

To run copies in parallel from the file above, use:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

Every subsequent operational command (`ps`, `logs`, `exec`, `up`, `down`) must also specify the **right project name**. If you forget `-p`, Compose may fall back to the default project, making it look like containers disappeared or creating an unintended copy.

## 3. What does a project name isolate, and what does it not?

| Resource or identifier | When changing project name | What to watch out for |
| --- | --- | --- |
| Containers with **auto-generated** names | Usually separated per project | Do not set the same static `container_name` |
| Default network | Separated per project | Same-named services on two networks remain isolated by default |
| Named volumes without custom `name:` | Separated per project | Data can persist independently per copy |
| Internal Compose-managed secrets/configs | Scoped per project by naming rules | Host source files may still be shared |
| Images like `nginx:alpine` | **Not separated** | The same Docker Engine can share images |
| Host ports like `8080:80` | **Not separated** | Two containers cannot bind the same occupied host address/TCP port |
| Bind mounts like `./data:/data` | **Not automatically separated** | From the same Compose directory, both may write to the same host directory |
| `container_name: fixed-web` | **Not separated** | User-specified container names are unique per Docker Engine |
| `volumes.data.name: shared-data` | **Not automatically separated** | Explicit volume names are used verbatim without a project prefix |
| `networks.net.name: shared-net` | **Not automatically separated** | Explicit network names may be shared or cause conflicts |

Two common errors when running in parallel are **host port collisions** and **sharing static resource names**. Thus, simply changing `-p` is not enough if the Compose file hardcodes host-wide values.

### Host port collision example

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

If both `app_alpha` and `app_beta` publish port `8080` on the same host address, the second copy typically fails with a bind/port already allocated error. Both projects can use port **80 inside the container**; the port that must differ is the **left-hand side on the host**.

Solution:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "${WEB_PORT:?Set WEB_PORT}:80"
~~~

For each copy, supply a different `WEB_PORT` before running `up`.

### Static container name conflict example

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web
~~~

Two projects declaring `container_name: fixed-web` will collide because that name must be unique on the Docker Engine. Avoid declaring `container_name` when you want to run multiple copies or scale a service. Let Compose auto-name containers by project and service.

### Shared explicit volume example

~~~yaml
volumes:
  cache_data:
    name: shared-cache-data
~~~

Unlike `cache_data:` without `name`, this example tells Docker to use the **exact** volume name `shared-cache-data`. Both projects can point to this name, risking data sharing or ownership/metadata errors. If you want isolated data, let Compose prepend the project prefix or assign distinct names per copy. If you **intentionally** share a volume, design access permissions and data safety carefully; the project name will not prevent intentional sharing.

## 4. Practice: running two independent Nginx–Redis copies

This lab creates two copies from the **same** `compose.yaml`, using `-p` and two different environment files:

| Copy | Project name | Host port | Redis data volume |
| --- | --- | --- | --- |
| A | `app_alpha` | `8081` | `app_alpha_cache_data` |
| B | `app_beta` | `8082` | `app_beta_cache_data` |

**Requirements:** Docker Engine or Docker Desktop running; working `docker compose version`; ability to pull images from a registry. Host ports 8081 and 8082 must be free. Run in a dedicated lab directory.

### Step 1: Create `compose.yaml`

~~~yaml
name: multi-copy-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "${WEB_PORT:?WEB_PORT must be set}:80"
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID must be set}"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Meaning of key parts:

- `name: multi-copy-lab` is the **default name**, overridden by `-p app_alpha` or `-p app_beta`.
- `WEB_PORT` is the port on the **host** and must differ between the two copies.
- `INSTANCE_ID` is passed into the `web` container's environment to verify each copy.
- `cache` enables Redis AOF and mounts the named volume `cache_data` at `/data` so data survives container recreation.
- The healthcheck verifies Redis replies to `PING`. `depends_on.condition: service_healthy` makes Compose wait for **that project's own** Redis to become healthy before creating/starting `web` during `up`.

This is a learning lab: Nginx in this example is not configured to connect to Redis; `depends_on` is used to illustrate startup ordering within a single project, not to prove Nginx accesses the cache.

### Step 2: Create two environment files

Create `.env.alpha`:

~~~dotenv
WEB_PORT=8081
INSTANCE_ID=alpha
~~~

Create `.env.beta`:

~~~dotenv
WEB_PORT=8082
INSTANCE_ID=beta
~~~

These values are for lab use only, **not secrets**. For real passwords or tokens, do not commit them to source control; consider Compose `secrets` and an appropriate secrets management system.

`--env-file` supplies variables for **interpolating** `${WEB_PORT}` and `${INSTANCE_ID}` expressions in the Compose file. Simply having a variable in an `.env` file **does not automatically inject it into containers**: `INSTANCE_ID` appears in the container thanks to the service's `environment:` field.

### Step 3: Validate the configuration of each copy

~~~bash
docker compose --env-file .env.alpha -p app_alpha config --quiet
docker compose --env-file .env.beta -p app_beta config --quiet

docker compose --env-file .env.alpha -p app_alpha config
docker compose --env-file .env.beta -p app_beta config
~~~

Under `ports`, project A must show host port `8081`, and project B must show `8082`. The configuration must also show `INSTANCE_ID: alpha` or `beta` respectively.

`config` validates interpolation and structure, though it does not catch every runtime error, such as a host port already occupied by another program.

### Step 4: Start both projects simultaneously

These commands work in both Bash and PowerShell:

~~~bash
docker compose --env-file .env.alpha -p app_alpha up -d
docker compose --env-file .env.beta -p app_beta up -d
~~~

Then inspect:

~~~bash
docker compose --env-file .env.alpha -p app_alpha ps
docker compose --env-file .env.beta -p app_beta ps

docker compose --env-file .env.alpha -p app_alpha exec web printenv INSTANCE_ID
docker compose --env-file .env.beta -p app_beta exec web printenv INSTANCE_ID
~~~

Expected output:

- Both projects have `web` and `cache` running; Redis passes its healthcheck.
- `printenv INSTANCE_ID` prints `alpha` in project A and `beta` in project B.
- `http://localhost:8081` and `http://localhost:8082` both display the default Nginx page.

Both Nginx pages look identical because they use the same image. They are **two distinct containers**, identified by project name, labels, and `INSTANCE_ID`.

### Step 5: Verify networks, containers, and volumes are separated

Use Compose labels to locate resources for the right project:

~~~bash
docker ps --filter label=com.docker.compose.project=app_alpha
docker ps --filter label=com.docker.compose.project=app_beta

docker network ls --filter label=com.docker.compose.project=app_alpha
docker network ls --filter label=com.docker.compose.project=app_beta

docker volume ls --filter label=com.docker.compose.project=app_alpha
docker volume ls --filter label=com.docker.compose.project=app_beta
~~~

Under the lab's default configuration, you will see networks `app_alpha_default`, `app_beta_default` and volumes `app_alpha_cache_data`, `app_beta_cache_data`. The `com.docker.compose.project` label is much more reliable than string-concatenating container names in automation.

Each project has `cache` service DNS on **its own network**. From the `web` container in project A, hostname `cache` resolves to project A's cache; likewise for B. Without connecting additional networks, the two default networks are isolated and do not automatically bridge the two projects.

### Step 6: Prove Redis data does not mix

Write key `owner` with different values:

~~~bash
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli SET owner alpha
docker compose --env-file .env.beta -p app_beta exec cache redis-cli SET owner beta

docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
docker compose --env-file .env.beta -p app_beta exec cache redis-cli GET owner
~~~

Result:

~~~text
# GET in app_alpha:
"alpha"

# GET in app_beta:
"beta"
~~~

Both projects share the same service name `cache`, the same Redis command, and the same volume name `cache_data` **in the YAML file**, yet data does not mix because Compose created **two separate physical volumes** per project.

### Step 7: Stop one copy while keeping the other running

~~~bash
docker compose --env-file .env.alpha -p app_alpha stop

docker compose --env-file .env.alpha -p app_alpha ps -a
docker compose --env-file .env.beta -p app_beta ps
~~~

Project A stops its containers while keeping them intact; project B is unaffected. B continues serving at `http://localhost:8082`.

Start A again:

~~~bash
docker compose --env-file .env.alpha -p app_alpha start
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
~~~

The value `owner=alpha` is still there because A's containers and volume were preserved.

### Step 8: Tear down one copy and recreate it

~~~bash
docker compose --env-file .env.alpha -p app_alpha down
docker compose --env-file .env.beta -p app_beta ps
~~~

A's `down` removes containers and networks **belonging to A**. B stays running. A's named volume `app_alpha_cache_data` is **not deleted** by default.

Bring A back up and check:

~~~bash
docker compose --env-file .env.alpha -p app_alpha up -d
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
~~~

The `owner` key still holds `alpha` because the volume was reused.

### Step 9: Clean up each project individually

Once finished and certain the lab data can be deleted:

~~~bash
docker compose --env-file .env.alpha -p app_alpha down -v
docker compose --env-file .env.beta -p app_beta down -v
~~~

`down -v` removes containers, networks, and named volumes managed by the **corresponding project**. Do not apply `-v` in environments with databases/files that must be preserved. If you want to retain volume data for later restarts, use `down` **without** `-v`.

## 5. Managing multiple copies consistently in practice

### 5.1. Do not mix project names across commands

A classic mistake:

~~~bash
docker compose -p test_01 up -d
docker compose logs web
docker compose down
~~~

The latter two commands may operate on the **default project** instead of `test_01`. Keep them consistent:

~~~bash
docker compose -p test_01 up -d
docker compose -p test_01 logs web
docker compose -p test_01 down
~~~

If the file requires interpolated variables from `--env-file`, pass the **same environment file** to every command as shown in the lab. This prevents scripts from accidentally applying another copy's port/variable configuration during an `up` update.

### 5.2. Name by purpose and lifecycle

You can use a convention such as:

| Context | Example project name | Characteristics |
| --- | --- | --- |
| Personal dev | `dev_an` | Fixed, may keep volumes across multiple days |
| Feature integration | `feature_login_17` | Tied to a branch or test target |
| Pipeline CI | `ci_4821` | Must be unique across jobs sharing a Docker Engine |
| Temporary preview | `preview_pr_42` | Clean up resources when the preview lifecycle ends |

Project names should be **short, clear, and stable throughout the copy's lifecycle**, without containing secrets or unnecessary personal data. If multiple jobs on the same machine reuse one project name, they can accidentally operate on the same containers or volumes.

### 5.3. Project names can change, but old resources are not automatically renamed

If you already ran:

~~~bash
docker compose -p app_alpha up -d
~~~

and then switch to:

~~~bash
docker compose -p app_gamma up -d
~~~

Compose treats this as a **new project**. Containers, networks, and volumes of `app_alpha` are not automatically renamed to `app_gamma`. To stop/remove A, you must still specify `-p app_alpha`; do not manually delete volumes whose data you have not verified.

Run `docker compose ls --all` to inspect Compose projects detected by Docker; use `docker compose -p app_alpha ps -a` to check A's specific services/containers. If the same project name is used across multiple directories, be extra cautious because Docker Compose uses the project name to manage resources; different folder names **do not guarantee** isolation.

### 5.4. Bind mounts, images, secrets, and external resources

Project names clearly isolate Compose's default-named resources, yet you still need to design the following parts:

- **Bind mounts:** `./data:/data` in the same Compose directory can cause both A and B to write to the same host directory. For data needing separation, use different paths per `INSTANCE_ID` or use default per-project named volumes.
- **Images:** projects can share images, which saves disk space. When multiple pipelines build/tag an image using a **static tag** on the same Engine, consider per-build tags to avoid overwriting each other.
- **Secrets/configs:** resource names can be managed per project by Compose, while host source files or `external: true` resources may still be shared. Do not confuse changing the project name with isolating sensitive secrets.
- **External networks:** if two projects both join the same external network, containers can reach each other over that network; default network isolation no longer applies.
- **Resources with explicit `name:`:** top-level `volumes.*.name` or `networks.*.name` are used **verbatim**, without automatically prepending the project prefix. Avoid shared names when spawning multiple independent copies.

### 5.5. Shared host resources still need limits

Even when container, network, and volume names differ, two stacks still compete for CPU, memory, I/O, and host ports. With multiple parallel CI jobs, you may need service resource limits, retry policies, proper healthchecks, and a non-conflicting port allocation strategy. Healthchecks and `depends_on` coordinate services **within each project**; they do not guarantee that other projects on the host are ready.

## 6. Common troubleshooting

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| Starting copy B reports `port is already allocated` | Both A and B publish the same host port | Change `WEB_PORT`; check `docker ps` and host services occupying the port |
| Creating B reports conflict with A's container name | Both use the same `container_name` | Remove `container_name` so Compose auto-names them |
| Wrote to Redis in A yet B sees the data | May share an explicit `name:` volume, external volume, or same bind mount | Check `docker compose config`, `docker volume inspect`, and mount paths |
| Changed `-p` and old containers disappeared from view | Looking at a different project | Run `docker compose ls --all` and inspect project labels on containers |
| `down` removed the wrong stack | Command used the wrong project name or shared a project | Always pass the right `-p` and `--env-file`; check `ps` before `down` |
| `up` reports `WEB_PORT must be set` | Interpolation variable not supplied | Pass the right `--env-file` or shell environment variable |
| `up` on B altered A | Same project name or reusing the same static resource | Compare `docker compose config`, `com.docker.compose.project` labels, volume/network names |
| Container B cannot reach A's `cache` | Both projects have separate networks; `cache` resolves on B's network | Verify networks and intended connectivity; only join a shared network when actually needed |

**Suggested diagnostic commands:**

~~~bash
docker compose ls --all
docker compose --env-file .env.alpha -p app_alpha config
docker compose --env-file .env.alpha -p app_alpha ps -a
docker ps --filter label=com.docker.compose.project=app_alpha
docker network ls --filter label=com.docker.compose.project=app_alpha
docker volume ls --filter label=com.docker.compose.project=app_alpha
~~~

Before running data-destructive commands like `down -v`, verify both the project name **and** the actual volumes belonging to that project. `docker compose down` preserves named volumes by default, whereas `down -v` can permanently delete data.

## 7. Self-check

**Question 1.** Do two calls to `docker compose up -d` from the same directory with the same project name create two independent applications?  
**Answer:** No. Compose normally manages the same project, updating or recreating existing containers.

**Question 2.** When `name: local-app` is already in YAML, which option overrides it to create copy `test_42`?  
**Answer:** `docker compose -p test_42 up -d`.

**Question 3.** Why do two different projects still encounter `address already in use` errors?  
**Answer:** Ports published on the host are not partitioned by project; each copy must use non-conflicting host addresses/ports.

**Question 4.** Can both projects keep the same logical volume name `cache_data` under `volumes:`?  
**Answer:** Yes, provided Compose auto-manages the volume name per project. Be careful if an explicit `name:` or `external: true` is declared.

**Question 5.** After starting with `-p app_alpha`, why might `docker compose down` without `-p` fail to stop the right containers?  
**Answer:** Because that command may resolve a different project name from the environment, `name:`, or directory.

**Question 6.** To clean up project A while keeping project B, what is the appropriate command?  
**Answer:** `docker compose --env-file .env.alpha -p app_alpha down`. Only add `-v` if A's volume data may be deleted.

## References

- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): choosing names, precedence, and valid characters.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): per-project networks and service-based DNS.
- Docker Docs — [Volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): named volumes, `name:`, and `external:`.
- Docker Docs — [Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file`, `${VAR}`, and default/required values.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/) and [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): creating, updating, and removing resources.
- Docker Docs — [Compose services](https://docs.docker.com/reference/compose-file/services/): `depends_on`, `healthcheck`, `container_name`, and service attributes.
