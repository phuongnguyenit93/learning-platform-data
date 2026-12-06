# Combining Multiple Compose Files with `-f` in a Deterministic Order

## Objectives and Context

In the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module, the same multi-container application often runs in different contexts: local development, integration testing, debugging, or a deployment environment with specific constraints. We want to keep the shared definitions of services, networks, volumes, environment variables, and healthchecks, while still being able to adjust image tags, host ports, startup commands, and logging modes **without duplicating the entire `compose.yaml`**.

Docker Compose lets you pass multiple configuration files using **`-f`** options (long form `--file`):

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Compose **reads and merges the files in the exact order specified**: the first file serves as the base, and subsequent files add to or override previous values according to **each field's merge rules**. Importantly, this merging cannot be treated as "every attribute in the last file completely wins." Some fields are mappings merged by key, some lists append, and some lists enforce a unique key.

After this lesson, you will be able to:

- Use multiple `-f` flags in an explicit order, and recognize when `-f` is omitted and the default `compose.override.yaml` file applies.
- Predict how **scalars, mappings, sequences, and uniquely keyed resources** are merged.
- Know why `command` is replaced while `ports` usually **accumulates**, and why `volumes` with the same mount target are overridden.
- Use `!reset` or `!override` when you need to remove or completely replace an attribute, taking version requirements into account.
- Explain the relative path resolution rule based on the **first Compose file** and how variable interpolation happens **per file before merging**.
- Use `docker compose config` to verify the final model before running `up`.
- Practice with an Nginx–Redis–probe stack using base, dev, and debug variants, complete with healthchecks, volumes, and connectivity checks.
- Avoid mistakes caused by running `up` and `down` with **different file combinations, project names, or environment sources**.

**Key takeaway:** The `-f` order is part of your deployment configuration. Record the **exact file list and order**, and inspect the result with `docker compose ... config` instead of guessing from individual YAML files.

## 1. How Does `-f` Produce a Single Compose Model?

Suppose you have three files:

~~~text
compose.yaml
compose.dev.yaml
compose.debug.yaml
~~~

Run:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Compose sequentially loads:

1. **`compose.yaml`** — base definition: services, images, networks, volumes, healthchecks.
2. **`compose.dev.yaml`** — additions/overrides for the development environment.
3. **`compose.debug.yaml`** — final adjustments when debugging is needed.

~~~mermaid
flowchart LR
    A["1. compose.yaml<br/>Base configuration"] --> M["Merge model"]
    B["2. compose.dev.yaml<br/>Dev changes"] --> M
    C["3. compose.debug.yaml<br/>Final adjustments"] --> M
    M --> D["Final Compose model"]
    D --> E["docker compose config<br/>inspect"]
    E --> F["docker compose up -d<br/>apply"]
~~~

Using the same three files in a different order:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config
~~~

can lead to a **different final model**: fields with matching keys are overridden by the `dev` file (listed last) instead of `debug`.

Three files do not create three Compose projects or three independent stacks. They are merged into **a single Compose application** in one command invocation. If you want two copies running in parallel, you must adjust `-p`, published ports, volumes, and shared resources.

### Where Does the `-f` Option Go?

Common syntax:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

`-f` is a **global option of `docker compose`**, so write it before subcommands such as `config`, `up`, `ps`, and `down`. Always use a consistent file list for the same environment.

## 2. When `-f` Is Omitted

When `-f` is not specified, Compose searches for default files (preferring standard names like `compose.yaml`; several legacy names are also supported). With a **`compose.override.yaml`** file in the corresponding location, Compose can automatically merge the base and override files via its default discovery mechanism:

~~~text
compose.yaml
compose.override.yaml
~~~

The command:

~~~bash
docker compose config
~~~

typically uses both `compose.yaml` and `compose.override.yaml` if found according to Compose's rules.

However:

~~~bash
docker compose -f compose.yaml config
~~~

selects the file **explicitly**. Do not expect `compose.override.yaml` to be automatically merged when you specify an `-f` list.

| Command | File Combination to Understand |
| --- | --- |
| `docker compose config` | Default file and default override discovery, based on directory/CLI context |
| `docker compose -f compose.yaml config` | Only the explicitly specified file |
| `docker compose -f compose.yaml -f compose.dev.yaml config` | Base then dev |
| `docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config` | Base → dev → debug |
| `docker compose -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config` | Base → debug → dev; **may produce a different result** |

Using clear role-based filenames (`compose.dev.yaml`, `compose.test.yaml`, `compose.debug.yaml`) and explicit CLI commands in project documentation is much more reproducible than relying solely on default file discovery.

If your environment uses **`COMPOSE_FILE`** instead of `-f`, that variable can supply the file list. When you pass `-f` explicitly on the CLI, the CLI list takes precedence. The separator for multiple paths in `COMPOSE_FILE` depends on the platform, commonly `:` on Linux/macOS and `;` on Windows; for cross-platform documentation, multiple `-f` flags are usually easier to read.

## 3. Key Merge Rules

Compose applies rules based on **the configuration type and field semantics**, not merely the raw YAML text shape. Shorthand syntax is normalized into the canonical model before the appropriate rules are applied.

### 3.1. Scalars: Later File Replaces Earlier Value

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Dev:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
~~~

With `-f compose.yaml -f compose.dev.yaml`, the final image is `nginx:stable-alpine`. A single-value field like `image` does not become a list of two images.

Attributes such as `command`, `entrypoint`, or `healthcheck.test` also have a **special replacement rule**: a definition in a later file **replaces the previous value entirely**, rather than concatenating two commands into one.

For example:

~~~yaml
# compose.yaml
services:
  probe:
    image: alpine:3.21
    command: ["sh", "-c", "echo base-probe; sleep 3600"]
~~~

~~~yaml
# compose.dev.yaml
services:
  probe:
    command: ["sh", "-c", "echo dev-probe; sleep 3600"]
~~~

The final command is `echo dev-probe; sleep 3600`, **not** running `base-probe` followed by `dev-probe`.

### 3.2. Mappings: Merged by Key, Duplicate Keys Take the Later File

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      BASE_ONLY: retained
~~~

Dev:

~~~yaml
services:
  web:
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      DEV_ONLY: added
~~~

Equivalent result:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      BASE_ONLY: retained
      DEV_ONLY: added
~~~

It is **not** the case that having `environment` in the dev file wipes out all base variables. Keys not redeclared are kept; duplicate keys take the value from the later file.

Similarly, mappings in `services`, `labels`, or nested properties are merged according to their rules. If an override defines a **new service name**, that new service is added to the final model.

### 3.3. Sequences: Usually Append Elements

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
~~~

Dev:

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:18191:80"
~~~

The final result has **both published ports**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
      - "127.0.0.1:18191:80"
~~~

Therefore, assuming the dev file "changed port" 18190 to 18191 is wrong. It **adds** another published port; if your goal is to keep only 18191, you need a way to replace the list, such as `!override` on supported Compose versions.

Lists like `dns`, `env_file`, or `expose` also follow appropriate append/merge rules. Some lists deduplicate identical entries; do not mechanically apply "every list always appends including duplicates" across the entire Compose structure.

### 3.4. Exception: Resources with Unique Keys

In the Compose Specification, certain service-level lists are merged by a unique key:

| Attribute | Key Used to Identify Equivalent Items | Practical Consequence |
| --- | --- | --- |
| `volumes` | **Mount target** (`target`) | A new mount with the same target can replace the previous mount |
| `secrets` | **Mount target** (`target`) | Entries with the same target are merged by key |
| `configs` | **Mount target** (`target`) | Entries with the same target are merged by key |
| `ports` | Combination `{ip, target, published, protocol}` | A different published port is usually treated as a separate entry |

Example with the same volume target:

~~~yaml
# compose.yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - web_state:/var/cache/nginx
volumes:
  web_state:
~~~

~~~yaml
# compose.dev.yaml
services:
  web:
    volumes:
      - web_state_dev:/var/cache/nginx
volumes:
  web_state_dev:
~~~

As a result, the `web` service **does not mount both volumes at the exact same target**. The mount at `/var/cache/nginx` is taken from the later dev file. Meanwhile, the top-level `volumes` in the model may still contain both `web_state` and `web_state_dev` definitions; the fact that a resource exists in the model does not mean every service uses it.

**Why does `ports` differ from `volumes`?** Both target container port 80, yet host published ports 18190 and 18191 are **two distinct host endpoints**, so they do not collide on the unique key of `ports`. Conversely, sharing the mount target `/var/cache/nginx` makes no sense for keeping two separate mount sources at one target under the merge rules.

### 3.5. `environment` and `env_file` Behave Differently When Merged

- `environment:` as a mapping merges **by variable name**; duplicate keys take the value from the later file.
- `env_file:` is a list of file paths that can be **appended in order**, and when a service has multiple env files, a later file can override keys with the same name when constructing the container environment.
- Service `environment:` generally takes precedence over values from service `env_file:`, including empty values.

Do not confuse **merging two Compose YAML files** with **runtime environment variable precedence inside the container**. They are two separate steps.

### 3.6. `command`, `entrypoint`, and `healthcheck.test` Are Replaced

If base has:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      retries: 3
~~~

and the override only specifies:

~~~yaml
services:
  cache:
    healthcheck:
      test: ["CMD-SHELL", "redis-cli ping >/dev/null || exit 1"]
~~~

then the later `test` replaces the earlier `test`, while `interval` and `retries` are preserved from the base mapping. The two probes are not concatenated into one command. Always use `config` to verify the final healthcheck; an invalid probe can cause `service_healthy` dependencies to block.

## 4. Removing or Completely Replacing Values with `!reset` and `!override`

By default, writing a new `ports` list does **not** guarantee that the old list is removed. When you genuinely need a full replacement, the Compose Specification supports special YAML tags.

### 4.1. `!reset`: Remove Inherited Values

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
    environment:
      DEBUG_FLAG: "0"
~~~

Override:

~~~yaml
services:
  web:
    ports: !reset []
    environment:
      DEBUG_FLAG: !reset null
~~~

Result: `web` no longer has the declared published port, and `DEBUG_FLAG` is removed from `environment`. `!reset []` suits sequences; `!reset null` suits removing a scalar or mapping key value.

This tag **does not delete a YAML file on disk**; it only instructs Compose to drop the corresponding value from the merged model.

### 4.2. `!override`: Completely Replace an Attribute Instead of Merging

With **Docker Compose 2.24.4 and later**, you can use:

~~~yaml
services:
  web:
    ports: !override
      - "127.0.0.1:18191:80"
~~~

If the base file had port 18190, `!override` ensures the final list contains only port 18191. This is the clearest way to express that you do not want both published ports to coexist.

**Check your version before using it:**

~~~bash
docker compose version
~~~

Compose's special YAML tags might not be recognized by generic YAML linters that do not understand `!reset`/`!override`. Therefore, `docker compose ... config --quiet` is a necessary validation step for the Compose model alongside your chosen YAML linters.

**Do not use tags indiscriminately to "overwrite everything":** losing required `secrets`, `networks`, or `volumes` entries can prevent a service from accessing resources or cause it to read the wrong data. Full replacement must be an intentional, reviewed decision.

### 4.3. Why Not Just Set `ports: []`?

In a list merge context, a plain empty list is not necessarily an instruction to delete all elements from the base. Use `!reset []` or `!override` as needed and inspect the `config` output.

## 5. Relative Paths Are Always Resolved Against the First File

This is one of the most common mistakes.

Suppose:

~~~text
project/
├── compose.yaml
├── app/
│   └── Dockerfile
├── env/
│   └── dev.env
└── variants/
    └── compose.dev.yaml
~~~

Command:

~~~bash
docker compose -f compose.yaml -f variants/compose.dev.yaml config
~~~

If `variants/compose.dev.yaml` contains:

~~~yaml
services:
  web:
    env_file:
      - ./env/dev.env
    volumes:
      - ./app:/usr/share/nginx/html:ro
~~~

then `./env/dev.env` and `./app` are resolved relative to the **directory of the base file `compose.yaml`**, not `variants/`. This is intentional: override files may contain only configuration fragments, so Compose unifies the base path around the **first file in the `-f` list**.

Affected paths include:

- `build.context`, and `build.dockerfile` when relative to the build context.
- Service-level `env_file`.
- Bind mounts `./host-dir:/container-dir`.
- File sources for `configs` and `secrets`.
- Similar resources using relative paths.

**If you swap the first file's position**, not only does precedence change, but the **base directory for paths** can also change. Therefore, do not put an override file from another directory first just to test overriding unless you intend to change path resolution as well.

You can use `--project-directory` when you genuinely need to adjust the base directory via CLI rules, but it must be used consistently across documentation, CI, and cleanup scripts. The command:

~~~bash
docker compose -f compose.yaml -f variants/compose.dev.yaml config
~~~

will show the resolved paths. If each file truly needs to resolve paths relative to its own directory, look into Compose's `include` feature instead of assuming `-f` behaves like independent file inclusion.

## 6. Variable Interpolation Happens Per File Before Merging

Compose supports `${VAR}`, `${VAR:-default}`, `${VAR:?message}`, and similar syntax using values from the shell, `.env`, or `--env-file`. According to the Compose Specification, **each file is interpolated individually before files are merged**.

For example:

~~~yaml
# compose.yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_ENV: "${APP_ENV:-base}"
~~~

~~~yaml
# compose.dev.yaml
services:
  web:
    environment:
      APP_ENV: "${DEV_APP_ENV:-development}"
~~~

If none of these variables are set, the final result has image `nginx:alpine` and `APP_ENV=development`. Defaults are evaluated while interpolating each file, and then `environment.APP_ENV` from the later dev file overrides the base value.

**Critical pitfall:** if the base file contains a required expression `${REQUIRED_VAR:?Missing REQUIRED_VAR}`, overriding that property in a later file **will not necessarily prevent the error**, because base interpolation happens before merging. Ensure required variables are supplied or design configurations appropriately per environment.

### `--env-file` Is Different from `-f`

~~~bash
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml config
~~~

- `--env-file .env.dev`: supplies **values for Compose interpolation** (such as image tags, host ports).
- `-f compose.yaml -f compose.dev.yaml`: supplies **YAML models** to merge.

The two mechanisms serve **different purposes**. A `.env.dev` file is not a YAML override file, and `services.web.env_file` injects variables **into the container**, which is not equivalent to the CLI `--env-file` flag.

Variables in the shell invoking Compose can take higher precedence than values in an env file used for interpolation. To inspect:

~~~bash
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml config --environment
~~~

**Warning:** `config` and `config --environment` can display sensitive interpolated values. Do not post raw output into CI logs or public issues if credentials are present.

## 7. Lab: base → dev → debug with Nginx, Redis, and Probe

This lab demonstrates **actual merging**, first with `config` and then with running containers.

Services:

- **`web`**: Nginx publishing host ports, carrying `APP_ENV` and `LOG_LEVEL` variables to observe merge results, with a volume mounted at `/var/cache/nginx`.
- **`cache`**: Redis with AOF, a healthcheck, and a named volume `cache_data`.
- **`probe`**: Alpine printing the mode name and sleeping, illustrating how `command` is replaced.

In this lesson, `APP_ENV` and `LOG_LEVEL` on Nginx are used to **observe the container environment**; the default Nginx image **does not automatically change its UI or log level simply because these two variables are set**.

**Prerequisites:** Docker Engine/Desktop, working Docker Compose, ability to pull `nginx:alpine`, `redis:7-alpine`, and `alpine:3.21`. Loopback ports 18190 and 18191 on the Docker host must be free. Use a dedicated lab directory without real data.

### Step 1: Prepare the Three-File Structure

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
└── compose.debug.yaml
~~~

Keep the files in the same directory to focus on precedence before trying the path scenario in Section 5.

### Step 2: Create `compose.yaml` as the Base

~~~yaml
name: compose-merge-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      BASE_ONLY: retained
    volumes:
      - web_state:/var/cache/nginx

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

  probe:
    image: alpine:3.21
    command: ["sh", "-c", "echo base-probe; sleep 3600"]
    depends_on:
      cache:
        condition: service_healthy

volumes:
  cache_data:
  web_state:
~~~

Key points: `web` only publishes 18190 in base; `probe` has one `command`; Redis has a `healthcheck` so Compose coordinates `probe` to start after `cache` is healthy.

### Step 3: Create `compose.dev.yaml`

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:18191:80"
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      DEV_ONLY: added
    volumes:
      - web_state_dev:/var/cache/nginx

  probe:
    command: ["sh", "-c", "echo dev-probe; sleep 3600"]
    environment:
      PROBE_MODE: development

volumes:
  web_state_dev:
~~~

Note that the dev file **does not need to redeclare `image`** for `web` or `probe`. Un-overridden fields come from base, while the listed fields participate in the merge.

### Step 4: Create `compose.debug.yaml`

~~~yaml
services:
  web:
    environment:
      LOG_LEVEL: trace
      DEBUG_SWITCH: "enabled"

  probe:
    command: ["sh", "-c", "echo debug-probe; sleep 3600"]
    environment:
      PROBE_MODE: debug
~~~

The debug file overrides `LOG_LEVEL` and `PROBE_MODE`, without redefining `APP_ENV`, ports, or networks/volumes.

### Step 5: Compare Models **Without Starting Containers**

**Base only:**

~~~bash
docker compose -p merge_lab -f compose.yaml config --quiet
docker compose -p merge_lab -f compose.yaml config
~~~

Expect `web` to have only `18190:80`, `APP_ENV=base`, `LOG_LEVEL=info`, mount `web_state:/var/cache/nginx`; `probe` prints `base-probe`.

**Base then dev:**

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml config
~~~

Compare:

| Attribute | Base | Base + dev |
| --- | --- | --- |
| `web.image` | `nginx:alpine` | Still `nginx:alpine` |
| `web.environment.APP_ENV` | `base` | `development` |
| `web.environment.LOG_LEVEL` | `info` | `debug` |
| `web.environment.BASE_ONLY` | `retained` | **Still `retained`** |
| `web.environment.DEV_ONLY` | Absent | `added` |
| `web.ports` | 18190 | **18190 and 18191** |
| `web:/var/cache/nginx` mount | `web_state` | `web_state_dev` |
| `probe.command` | `base-probe` | `dev-probe` |
| `cache.healthcheck` | Redis PING | Still Redis PING |

**Base → dev → debug:**

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config --quiet
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Expected output:

- `APP_ENV=development` (debug does not override this key).
- `LOG_LEVEL=trace` (debug is last).
- `BASE_ONLY=retained`, `DEV_ONLY=added`, `DEBUG_SWITCH=enabled`.
- `web` still publishes **both 18190 and 18191**.
- `web` mounts `web_state_dev` at `/var/cache/nginx`.
- `probe.command` is replaced with `debug-probe`; `PROBE_MODE=debug`.
- `cache` still has its healthcheck and `cache_data` volume.

Do not read **only the debug file** and assume omitted fields no longer exist. `config` prints the **merged model**, so it is the right source of truth to check.

### Step 6: Reverse the Order to See a Different Result

Without starting containers, try:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config
~~~

Now dev is last:

- `LOG_LEVEL=debug` instead of `trace`.
- `PROBE_MODE=development`, `probe.command` is `dev-probe`.
- `DEBUG_SWITCH=enabled` **still exists** because dev did not remove it.
- `APP_ENV=development` as before.
- Both published ports are still present because `!override` was not used.

This is a strong demonstration that **the last file does not "reset the entire mapping"**; it only overrides keys/attributes redeclared according to the merge rules.

### Step 7: Run the Stack with the Chosen Combination

Choose **base → dev → debug** and use the same project name `merge_lab`:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml up -d
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml ps
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml logs --tail=20 probe
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli PING
~~~

Expected results:

- Redis returns `PONG` once healthy.
- `probe` prints a `debug-probe` line on startup, showing that the debug file's `command` won.
- `web` publishes both **18190** and **18191** on the host; a single Nginx instance serves through both entry points.

On the Docker host:

~~~bash
curl http://127.0.0.1:18190/
curl http://127.0.0.1:18191/
~~~

Both URLs should return the same default Nginx page. That makes sense because both published ports map to **container port 80 of one service**, not two separate Nginx instances.

Inspect container environment (only **non-sensitive** demo variables):

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec web env
~~~

In the output, look for `APP_ENV=development`, `LOG_LEVEL=trace`, `BASE_ONLY=retained`, `DEV_ONLY=added`, and `DEBUG_SWITCH=enabled`. **Do not run a command that prints all environment variables on real applications with credentials**, as it can expose secrets.

### Step 8: Verify Redis Data Survives Normal Recreate/Down

Write a Redis key:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli SET merge_key "kept"
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli GET merge_key
~~~

Stop and remove the stack using the **exact same file combination and project name**:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down
~~~

The named volume `cache_data` is preserved by default. Bring it back up with the same configuration:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml up -d
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli GET merge_key
~~~

The value `"kept"` should still be present thanks to Redis AOF and the named volume. This illustrates that **persistent data lifecycle is independent of Compose file merging**.

### Step 9: Try `!override` for Ports — Without Creating Containers

This step requires a Docker Compose version supporting `!override` (2.24.4+). Create **an optional file** named `compose.replace-ports.yaml`:

~~~yaml
services:
  web:
    ports: !override
      - "127.0.0.1:18192:80"
~~~

Check:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.replace-ports.yaml config
~~~

Now `web.ports` **only** has 18192, with 18190/18191 gone; `!override` bypasses the port accumulation rule. If your Compose version is too old, do not use this file in the running stack; either upgrade Compose or redesign the base/override files within your available capabilities.

**This is only a `config` check**. It does not automatically change the published ports of the containers already running from Step 8. To apply the new configuration, you must run `up` with the **exact file combination containing the override** and verify the runtime result. Changing ports may recreate the container.

### Step 10: Clean Up the Lab Safely

After the previous runtime tests, stop the exact file combination currently running:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down
~~~

By default, the named volumes `cache_data`, `web_state`, and `web_state_dev` may persist depending on how they were created/used. When you want to delete **lab-only** data, inspect actual resources before requesting deletion.

If you run:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down --volumes
~~~

Compose can delete the named volumes declared in the merged model, wiping Redis data. **Do not include `--volumes` in routine cleanup** for databases that must retain data. Old volumes detached from the model or external resources may require a separate inventory process; `down -v` does not "wipe everything on the Engine."

## 8. An Advanced Case: Multiple Files Across Multiple Directories

In a monorepo:

~~~text
repo/
├── infra/
│   ├── compose.yaml
│   └── data/
└── teams/
    └── payments/
        ├── compose.dev.yaml
        └── dev.env
~~~

Suppose you run from the `repo` directory:

~~~bash
docker compose -f infra/compose.yaml -f teams/payments/compose.dev.yaml config
~~~

If `teams/payments/compose.dev.yaml` specifies `env_file: ./dev.env`, the path **does not automatically point** to `teams/payments/dev.env`. Under `-f` merging, relative paths are resolved against the directory of the **base file `infra/compose.yaml`**. You must write the path relative to the base location, for example:

~~~yaml
services:
  payments:
    env_file:
      - ../teams/payments/dev.env
~~~

Verify with:

~~~bash
docker compose -f infra/compose.yaml -f teams/payments/compose.dev.yaml config
~~~

For designs where each component truly needs to keep its own root directory, Compose's `include` feature may fit better than `-f` because it has its own project directory rules. `extends`, meanwhile, is useful when you want to inherit a single service's configuration. These are **distinct** mechanisms; do not mix up their path rules or precedence with direct merging via multiple `-f` flags.

## 9. Merging Alone Does Not Guarantee a Safe Deployment Environment

A YAML model that is valid after merging can still fail or introduce risks:

- **Host port conflicts:** an override adds extra `ports`, or two different projects publish the same host port on the same Engine.
- **Secret exposure:** a dev file puts passwords directly in `environment` or alters secrets mount settings; `config` can print sensitive values.
- **Wrong volume target:** an override replaces the `/data` mount of Redis with another source. Old data may still sit in the old volume without being attached.
- **Broken dependencies:** misusing `!reset` or `!override` on `depends_on` causes the API to start before Redis is healthy.
- **Invalid healthcheck:** an override replaces `healthcheck.test` with a command missing from the image, marking the service unhealthy.
- **Incorrect paths:** an override file in another directory writes paths relative to itself instead of the base file.
- **Inconsistent project name:** changing `-p`, `COMPOSE_PROJECT_NAME`, or top-level `name:` creates the stack with different resource names.
- **Wrong image:** an override changes the image tag without testing on the current architecture/version.
- **Interpolation errors:** a required variable in the base still errors before merging, even if an override intends to replace that field.

An effective review workflow is: **lock the file order → run `config --quiet` → inspect the diff of the merged model → verify ports, mounts, environment/secrets, networks, and healthchecks → only then run `up` in the target environment**.

## 10. Verification Tools and Operational Commands

| Command | Purpose | Notes |
| --- | --- | --- |
| `docker compose -f A -f B config --quiet` | Validate syntax and consistency of the A→B model | Does not create containers or guarantee host ports are free |
| `docker compose -f A -f B config` | Print the interpolated, merged, and normalized model | May expose interpolated secrets |
| `docker compose -f A -f B config --services` | List final services | May include new services added by overrides |
| `docker compose -f A -f B config --images` | List final images | Does not prove images are pulled or runtime-compatible |
| `docker compose -f A -f B config --networks` | List networks in the model | Does not prove runtime networks exist yet |
| `docker compose -f A -f B config --volumes` | List logical volume names | Not a list of all old volumes on Docker Engine |
| `docker compose -f A -f B config --environment` | View variable sources used for interpolation | Handle sensitive values with care |
| `docker compose -f A -f B up -d` | Create/start stack using model A→B | May recreate containers if configuration changed |
| `docker compose -f A -f B ps` | List containers in the current project | Must pass the same `-p` project name if specified |
| `docker compose -f A -f B down` | Remove containers/networks in the current model | Preserves named volumes by default |
| `docker compose -f A -f B down -v` | Also remove volumes in scope | **Can delete data**; confirm before running |

### Record Exact Commands for Reproducibility

In CI, you can standardize exact commands, for example:

~~~bash
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml config --quiet
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml up -d
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml ps
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml down
~~~

The project name `integration_42` is just an example. When multiple jobs share one Docker Engine, each job needs its own project name while avoiding **static host port** collisions and shared external resource conflicts.

Do not change the `-f` order between `config` and `up` or between `up` and `down` without a controlled reason. A minor change can produce a model with different services, named volumes, secrets, or mounts.

## 11. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Dev file replaces port 18190 with 18191, yet both open | `ports` merges by unique key and adds a new entry | Use `!override` to replace the whole list, or design base without publishing ports |
| `probe` `command` only runs the debug version | `command` is a replacement field | Expected behavior when debug is last |
| `BASE_ONLY` remains after dev overrides `environment` | Mappings merge by key | Use `!reset null` for keys you want to remove |
| `/var/cache/nginx` mount points to dev volume | `volumes` merges by **target** | Inspect the final mount with `config`; do not expect both volumes at the same target |
| `env_file` in override directory is not found | Relative paths resolve from the **first file** | Adjust path relative to base or consider `include` |
| `docker compose config` fails on missing required variable even though override replaces it | Interpolation happens per file before merging | Supply the variable or redesign the required expression |
| `!override` is rejected by parser | Docker Compose is too old or YAML linter does not support custom tags | Check `docker compose version`; use Compose 2.24.4+ for `!override` |
| `-f compose.yaml` does not pick up `compose.override.yaml` | You provided an explicit file list | Add `-f compose.override.yaml` if you want it included |
| `config` passes, but `up` fails on port | Valid merge does not prove the host port is free | Run `docker ps`, `docker compose ps`, check host processes |
| Container uses old image/command despite YAML edits | Wrong file combination used or container not recreated | Compare `config`, `ps`, run `up -d` with the right config |
| Redis data "vanished" after changing files | Override changed volume name/mount or project name | Check actual volume name and mounts before deleting any data |
| Service does not appear after `up` | File defining that service was not passed, or service has an inactive profile | Run `config --services`, check `--profile` and `-f` list |
| `down` does not remove containers believed to belong to the project | Wrong `-p`/file list used, or orphans exist | Check `docker compose ls`, `ps -a`; consider controlled `--remove-orphans` |
| `config` leaks passwords/tokens in logs | Secrets interpolated into model/environment | Do not post raw output; switch to proper secret mechanisms and rotate exposed secrets |
| File order changes results unexpectedly | Last file has precedence without resetting other keys | Diff `config` between combinations and understand field types |
| Redis healthcheck lost after override | `healthcheck.test` was overridden or `!reset` was used | Check healthcheck in final model and fix the command for the image |

### Layered Diagnostic Workflow

~~~bash
# Step 1: Compose version and model
docker compose version
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config

# Step 2: Final services and resources
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config --images
docker compose -f compose.yaml -f compose.dev.yaml config --volumes

# Step 3: Once running, observe runtime state
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30
~~~

These example commands omit `-p`, so they use the project name determined by Compose from the model/context. For a project started with `-p`, **you must include the same `-p` in every inspection command**.

## 12. Checklist Before Merging Files for Dev/Test

1. **Keep the base small and clear:** shared images, service topology, networks, volumes, healthchecks.
2. **Organize overrides by purpose:** dev, test, debug, without copying the entire base unnecessarily.
3. **Write out the complete `-f` list in exact order** for each environment; do not rely on memory.
4. **Know merge types:** scalars replace; mappings merge by key; lists follow field-specific rules.
5. **Review `ports`:** new ports usually append rather than replacing old published ports.
6. **Check `volumes` with the same target:** a later file can replace the source; verify real volume names to protect databases.
7. **Check `secrets` and `configs`:** grant to the right services and ensure debug files do not accidentally expose sensitive data.
8. **Define paths relative to the base file:** especially when overrides live in subdirectories.
9. **Interpolation happens before merge:** ensure required variables are set and use `--env-file` explicitly when needed.
10. **Use `!reset`/`!override` only when you understand the impact and version support**, and verify with `config`.
11. **Keep the same `-p`, `-f`, and `--env-file` across `config`, `up`, `ps`, and `down`.**
12. **Never add `down -v` blindly to cleanup:** named volumes may hold persistent data that needs to be kept.

## 13. Knowledge Self-Check

**Question 1.** In what direction does `docker compose -f compose.yaml -f compose.dev.yaml config` merge files?  
**Answer:** Base `compose.yaml` first, `compose.dev.yaml` second; later files can add to or override earlier ones according to each field's rules.

**Question 2.** Does switching to `-f compose.dev.yaml -f compose.yaml` guarantee the same result?  
**Answer:** No. Precedence reverses and the base directory for relative paths can change if the two files reside in different directories.

**Question 3.** Base has `environment: {A: "1", B: "2"}`, dev has `environment: {B: "3"}`. What is the result?  
**Answer:** `A=1`, `B=3`: mappings merge by key, and dev overrides `B`.

**Question 4.** Base publishes `18190:80`, dev publishes `18191:80`. Is port 18190 automatically removed?  
**Answer:** No. The two ports have different unique keys and usually both appear.

**Question 5.** If you want only port 18191 on a supported Docker Compose version, what can you use?  
**Answer:** `ports: !override ["127.0.0.1:18191:80"]` (Compose 2.24.4+) to replace the entire list, then verify with `config`.

**Question 6.** Base has `web_state:/var/cache/nginx`, dev has `web_state_dev:/var/cache/nginx`. Which source does the final `web` service mount?  
**Answer:** `web_state_dev`, because mounts with the same target are merged by target key.

**Question 7.** Why might an override file in `variants/` with `env_file: ./dev.env` not point to `variants/dev.env`?  
**Answer:** When merging via `-f`, relative paths in all files are resolved against the directory of the first Compose file.

**Question 8.** Can a required variable in the base file still cause an error even if a later file intends to override the field containing it?  
**Answer:** Yes. Variable interpolation runs per file **before** merging.

**Question 9.** Are `--env-file .env.dev` and `-f compose.dev.yaml` the same?  
**Answer:** No. `--env-file` supplies variables for interpolation; `-f` supplies a Compose YAML model to merge.

**Question 10.** Why is `probe`'s `command` `debug-probe` after base → dev → debug instead of three concatenated commands?  
**Answer:** `command` follows a **replacement** rule, so the value in the last file wins.

**Question 11.** Does a successful `docker compose config --quiet` prove Redis is healthy and host ports are free?  
**Answer:** No. It validates the model; you need `up`, `ps`, healthchecks, and runtime checks to confirm operational behavior.

**Question 12.** If `up` used `-p merge_lab -f A -f B`, but `down` omits `-p`, what is the risk?  
**Answer:** You may target the wrong project or fail to clean up the created containers; always use the same context, project name, and file list when managing the lifecycle.

**Remember:** **The `-f` order determines precedence, but merging does not simply mean "the last file replaces everything."** Read mapping, list, and unique-resource rules carefully, verify paths and pre-merge interpolation, and use `docker compose config` as a mandatory check before `up`.

## References

- Docker Docs — [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): using multiple `-f` flags, merge order, default override, relative paths.
- Docker Docs — [Compose Specification: Merge](https://docs.docker.com/reference/compose-file/merge/): mapping, sequence, unique keys, `!reset`, and `!override` rules.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, `COMPOSE_FILE`, and project name precedence.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): inspecting the interpolated, merged, and normalized model.
- Docker Docs — [Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): per-file interpolation before merge, `${VAR:-default}`, `$$`.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): when to use `-f`, `extends`, or `include`.
- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): managing resource namespaces and avoiding collisions across multiple copies.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): cleaning up containers/networks and the risks of `--volumes`.
