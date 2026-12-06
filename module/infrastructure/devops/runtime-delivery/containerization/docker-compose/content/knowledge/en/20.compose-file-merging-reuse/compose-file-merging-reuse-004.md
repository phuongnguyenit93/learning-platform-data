# Verifying Relative Paths When Merging Multiple Files

In the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we often split configuration into multiple files: `compose.yaml` for shared services, `overrides/dev.yaml` for development, and a CI file for integration tests. When running `docker compose -f compose.yaml -f overrides/dev.yaml up -d`, Compose **merges the files into a single application model**. However, a common source of bugs is that **relative paths inside those files are not necessarily resolved from the directory containing the file where they are written**.

When merging multiple files via **multiple `-f` options**, the core practical rule is: **relative paths in the merged model are resolved against the base directory of the first Compose file** (normally the directory containing the first file), unless a mechanism with different rules such as `--project-directory` is used. If you move an override into a subdirectory and instinctively change `./site` to `../site`, Compose may look in the wrong directory, mount the wrong data, miss secrets/configs, or build the wrong context.

This lesson helps you verify the exact locations of source code, environment files, config files, Dockerfiles, secrets, and mounted data when operating a stack with multiple services, networks, volumes, healthchecks, and environment variables. We will run an Nginx + Redis + Alpine example, inspect the effective configuration, and examine the exceptions.

## 1. Understanding Three Easily Confused Locations

A Compose command can involve **three distinct locations**:

1. **Current terminal directory** (*working directory*): where you type the command and where relative CLI path arguments like `-f overlays/dev.yaml` are resolved by the command rules.
2. **Project/Compose base directory**: with multiple `-f` flags, this defaults to the **first Compose file**. This is the key anchor Compose uses to resolve paths like `./site` inside the merged configuration model.
3. **Container filesystem**: targets like `/usr/share/nginx/html` or `/app`. Target paths exist inside the container, **not** as the base for resolving `./site` on the host.

```mermaid
flowchart TD
    C["Terminal: run docker compose -f compose.yaml -f overrides/dev.yaml"] --> P["Compose loads files in order"]
    F["compose.yaml: first file"] --> B["Base directory: directory containing compose.yaml"]
    O["overrides/dev.yaml: additional file"] --> P
    P --> M["Merged Compose model"]
    B --> R["Resolve ./site, ./config/probe.env ..."]
    R --> M
    M --> E["Docker Engine: create networks, volumes, containers"]
    E --> T["Bind host source → container target"]
```

Given the structure:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── dev.yaml
├── site/
│   └── index.html
└── config/
    └── probe.env
```

and running from inside `compose-path-lab`:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

the path `./site` inside **`overlays/dev.yaml`** is normally resolved as:

```text
compose-path-lab/site
```

and **not**:

```text
compose-path-lab/overlays/site
```

Therefore, writing `../site` in the override **does not "go up one level from overlays"** as you might expect; it can cause Compose to point to the parent directory of `compose-path-lab`. That is the central mistake to avoid in this lesson.

## 2. `-f` Order Determines Both Merging and the Path Base

Suppose you have two files `compose.yaml` and `overlays/dev.yaml`:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Compose loads the first file and then applies additions from the later file according to **Compose's merge rules**. The later file can override or extend fields depending on data types and field-specific rules. Do not assume "every field in the later file always replaces the entire earlier file."

### File Order Has Two Independent Effects

| Aspect | When `compose.yaml` Is First | If `overlays/dev.yaml` Is Put First |
|---|---|---|
| Base for relative paths | Normally the `compose-path-lab` directory. | May shift to `compose-path-lab/overlays` unless `--project-directory` is set. |
| Merge order | `dev.yaml` adds to/overrides matching sections in base. | `compose.yaml` is processed last; merged values can also change. |
| `source: ./site` in override | Targets `compose-path-lab/site`. | May target `compose-path-lab/overlays/site`. |
| `env_file: ./config/probe.env` | Targets `compose-path-lab/config/probe.env`. | May wrongly target `overlays/config/probe.env`. |
| Reproducibility | Stable when invocations use the same file pair, order, and base. | Error-prone if operators swap order thinking the files are peers. |

**Operational rule:** repeat the exact same **`-f` order** for `config`, `pull`, `up`, `ps`, `exec`, `logs`, and `down`. Do not create containers with a merged configuration and then inspect or tear down the project with a different file without understanding the effect.

Also distinguish **invoking Compose commands from different working directories**: when `-f` arguments are relative paths, finding the **first file itself** can fail if you are in the wrong directory. Standardize invocations in scripts or use absolute paths to **the Compose files** when commands must run from anywhere.

## 3. Common Path Fields and Their Resolution Rules

When merging with multiple `-f` flags, inspect these carefully:

| Compose Field | Example | What Should It Be Checked Against? |
|---|---|---|
| Short-syntax bind mount | `./site:/usr/share/nginx/html:ro` | `./site` is the **host source**; normally resolved relative to the first Compose file's base. |
| Long-syntax bind mount | `type: bind`, `source: ./site` | Also a host source; verify it exists, is the right file/dir, and has proper permissions. |
| Service-level `env_file` | `env_file: ./config/probe.env` | Environment file path relative to the merged model's base, not automatically relative to the override's location. |
| `build.context` | `context: ./api` | **Build context** path computed from the Compose base under multiple `-f`. |
| `build.dockerfile` | `dockerfile: Dockerfile.dev` | **Relative to the build context**, not simply relative to the override file. |
| `configs.<name>.file` | `file: ./config/app.conf` | Source config file on host; check against Compose's active path base. |
| `secrets.<name>.file` | `file: ./secrets/token.txt` | Source secret file on host; must exist where Compose/Engine can provide it and be protected. |
| Named volume | `cache_data:/data` | `cache_data` is a **Docker resource name**, not a `./cache_data` directory. |
| Tmpfs mount | `tmpfs: ["/run/tmp"]` | Temporary in-container storage target; **no host source directory** like a bind mount. |
| `image` | `nginx:stable-alpine` | Image reference, **not a file path**; `./` resolution does not apply. |

**Key exception:** `build.dockerfile` uses **`build.context`** as its base. In addition, sources specified as URL/Git contexts or special mechanisms follow their own rules. Never blindly apply the bind-mount base-directory rule to every string that looks like a path.

### Short vs. Long Syntax Does Not Change the Base Path

These two snippets intend to mount the same source:

```yaml
volumes:
  - "./site:/usr/share/nginx/html:ro"
```

and:

```yaml
volumes:
  - type: bind
    source: ./site
    target: /usr/share/nginx/html
    read_only: true
    bind:
      create_host_path: false
```

This is an example of the **service `volumes` field**. Long syntax clarifies `type: bind` and prevents accidentally creating missing source paths via `create_host_path: false`; **it does not make `./site` resolve relative to the override file**.

Short syntax can create a host directory when the source is missing for compatibility reasons, causing hard-to-spot bugs. For configuration files or source code, long syntax paired with `create_host_path: false` helps **fail fast** even if a single `../` is off.

## 4. Runnable Lab: Merging `compose.yaml` and `overlays/dev.yaml`

We will build a three-service development stack:

- **`web`**: Nginx serving an HTML file from the host via a bind mount declared in the override.
- **`cache`**: Redis running with a named volume and healthcheck defined in the base file.
- **`probe`**: Alpine running in the background, waiting for `web` and `cache` to be healthy at startup; reads a variable from an `env_file` declared in the override and calls Nginx over service DNS.

Because the override sits inside `overlays` while the actual files sit in `site` and `config`, we can immediately confirm how Compose resolves paths.

### 4.1. Prepare the Directory Structure

Create these exact directories and files:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── dev.yaml
├── site/
│   └── index.html
└── config/
    └── probe.env
```

Contents of `site/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Compose merge path lab</title>
  </head>
  <body>
    <h1>Merge path OK</h1>
    <p>This file is at site/index.html in the project.</p>
  </body>
</html>
```

Contents of `config/probe.env`:

```dotenv
LAB_MESSAGE=from-project-config
```

`LAB_MESSAGE` is a non-sensitive variable used to verify that `env_file` was read from the right place. In real systems, **never print passwords/tokens to logs or run `printenv` on sensitive variables**. `env_file` populates service environment variables; it is not a secret store.

### 4.2. First File: `compose.yaml`

Place this file **directly in the root `compose-path-lab` directory**:

```yaml
name: path-merge-lab

services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

The base file defines the topology: three services sharing a network, Redis data in a named volume, healthchecks for `web`/`cache`, and a dependent `probe`. There is no HTML bind mount or probe env file yet; those two belong in the override.

### 4.3. Second File: `overlays/dev.yaml`

Place this file inside the **`overlays`** directory:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:-8098}:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false

  probe:
    env_file:
      - ./config/probe.env
```

**Most important point:** even though `dev.yaml` sits inside `overlays`, both `source: ./site` and `env_file: ./config/probe.env` point to the **project root directory**, because we will invoke:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml ...
```

Do not change those two paths to `../site` or `../config/probe.env` just because the override file is nested one level deeper. Under the multiple `-f` merge rules in this lesson, `../...` paths would point outside the `compose-path-lab` root, causing mounts to fail or reading the wrong file.

### 4.4. Inspect Before Starting

Inside the **`compose-path-lab` directory**, run:

```bash
docker compose version
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml config --services
docker compose -f compose.yaml -f overlays/dev.yaml config
```

When `config` displays the effective configuration, note:

1. Service `web` keeps `image`, healthcheck, and network from `compose.yaml`, while receiving `ports` and `volumes` from `dev.yaml`.
2. `web.volumes` shows a source corresponding to **`compose-path-lab/site`**, not `compose-path-lab/overlays/site`.
3. `probe` gets `env_file` at `compose-path-lab/config/probe.env`; depending on CLI version rendering, loaded variables may appear inside `environment` rather than keeping the `env_file` line verbatim.
4. `cache_data` remains a Docker **named volume**, not turning into a host path just because it looks like a name.

A typical host source representation on Linux might look like:

```text
/absolute/path/to/compose-path-lab/site
```

On Windows or Docker Desktop, path syntax may differ. Do not require an exact hardcoded absolute string; compare the **base directory, filename, and target**.

**Limitation of `config --quiet`:** it catches configuration/interpolation errors and some missing input file errors, but it does not guarantee every bind source exists, has valid permissions, that images can be pulled, or that the app starts cleanly. With `create_host_path: false`, Docker fails when the source is missing during container creation—a valuable extra safeguard.

**Security:** `docker compose config` can reveal interpolated variables or values loaded from `env_file`. Only inspect full output when safe; never push configurations containing secrets to public CI logs.

### 4.5. Start and Verify the Actual Files Used

Once paths look right:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml up -d
docker compose -f compose.yaml -f overlays/dev.yaml ps --all
```

Test HTTP from the **Docker host**:

```bash
curl http://127.0.0.1:8098/
```

The page output should contain:

```text
Merge path OK
```

If host port 8098 is already taken, change `WEB_PORT` when invoking Compose or set it in the project's `.env` file, then re-run `up -d`. From other containers, the `web` service port remains 80.

Verify the mounted source **inside the `web` container**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec web cat /usr/share/nginx/html/index.html
```

If correct, the content matches the HTML file you placed at `compose-path-lab/site/index.html`. Verify `env_file` using the non-sensitive variable:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec probe printenv LAB_MESSAGE
```

The output should be `from-project-config`. Test network connectivity:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec probe wget -qO- http://web:80
```

These three checks verify distinct layers: **mount source**, **`env_file` path**, and **DNS/service-to-service connectivity**. They are much stronger than seeing `docker compose config` pass.

### 4.6. Verify Named Volume Data

Write a key to Redis:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli SET lab:merge retained
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli GET lab:merge
```

Then tear down and bring the stack back up using the **same file pair and order**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml down
docker compose -f compose.yaml -f overlays/dev.yaml up -d
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli GET lab:merge
```

With Redis AOF stored in the named volume `cache_data`, the value survives normal shutdown. Redis data persists via the **volume**, unrelated to how the HTML bind path resolves from the first file.

**Do not add `down --volumes` if you need to keep Redis data**. Also, `down` does not delete `site/index.html` or `config/probe.env` on the host.

## 5. Reproducing the Bug: Writing Paths Relative to the Override File

Someone opens `overlays/dev.yaml` and sees the `site` directory at the same level as `overlays`. Thinking "this file is inside overlays," they change it to:

```yaml
services:
  web:
    volumes:
      - type: bind
        source: ../site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

If still run with:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

then `../site` resolves relative to the **first file's base directory**, pointing to:

```text
parent-of-compose-path-lab/site
```

instead of `compose-path-lab/site`. This bug **has nothing to do with DNS or Nginx**—it comes from misunderstanding the origin point of bind-mount source resolution.

### Possible Symptoms

| Symptom | Why? | What to Check |
|---|---|---|
| `bind source path does not exist` | `../site` points to a nonexistent directory outside the project; `create_host_path: false` prevents auto-creation. | Check the resolved absolute path in `config` and fix it back to `./site`. |
| Container mounts successfully yet serves the wrong file | A `site` directory happened to exist outside the project, mounting unintended real files. | Compare host contents with `cat` inside the container; don't just check for errors. |
| Web returns 404 | Web root was mounted from an empty directory or one lacking `index.html`. | Check source/target, `ls`/`cat`, and Nginx logs. |
| `probe` lacks `LAB_MESSAGE` | `env_file` points to the wrong file or wasn't loaded. | Check the path and `printenv LAB_MESSAGE`. |
| Works on laptop A but fails in CI | Source/bind path or input file does not exist on another host/runner. | Check base path, Docker context, file permissions, and CI checkout layout. |

**Do not fix by running `chmod 777`, hardcoding container IPs, or deleting volumes.** When paths are wrong, first inspect the path Compose resolved and fix the configuration. Only adjust permissions after confirming both the path and a real permission error.

### Do Not "Quick-Fix" by Reversing `-f` Order Either

Putting `overlays/dev.yaml` first changes the **path base**; at the same time it changes **merge order**, which can alter the entire effective configuration. Never flip `-f` just to make a `../site` path look right. Establish a consistent base and maintain that order across every environment.

## 6. How Does `--project-directory` Change the Project Base?

Docker Compose provides the CLI flag **`--project-directory`** to explicitly set the **project/path base directory** rather than relying solely on the first file's location by default. This option can help when running from another directory or organizing multiple Compose files.

**Syntax example** (replace placeholder paths with real absolute paths to your project):

```bash
docker compose --project-directory /absolute/path/to/compose-path-lab \
  -f /absolute/path/to/compose-path-lab/compose.yaml \
  -f /absolute/path/to/compose-path-lab/overlays/dev.yaml \
  config
```

This sample uses trailing `\` line continuations for POSIX shells; on PowerShell, write it on one line or use PowerShell's line-continuation syntax.

**Separate two things:**

- The paths to the **`-f` files themselves** must be locatable by the CLI as invoked (absolute paths avoid confusion when changing working directories).
- Paths **inside Compose YAML** resolve against the base determined by Compose, and `--project-directory` can override that base.

This option **does not move files or directories**, does not copy `./site` to the Engine, and does not grant permissions. Changing project directory to a location without `site`/`config` will still cause `./site` to point to the wrong place.

### Verifying in Scripts

Before `up`, run the **exact intended flags**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Then inspect host/target sources and run runtime checks like `cat`/`printenv`. Never validate `config` for one project directory and then run `up` with a different `--project-directory`.

## 7. Additional Example: `build.context` and `Dockerfile` Do Not Share the Same Base

Another mistake is confusing how the **Dockerfile** path resolves versus the **build context** path. Suppose a project has:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── build.dev.yaml
└── api/
    ├── Dockerfile.dev
    └── app.js
```

In `overlays/build.dev.yaml`, you might declare an **additional service**:

```yaml
services:
  api:
    image: path-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile.dev
```

When invoking:

```bash
docker compose -f compose.yaml -f overlays/build.dev.yaml config
```

then:

1. `build.context: ./api` resolves relative to the **first Compose file's base** → `compose-path-lab/api`.
2. `build.dockerfile: Dockerfile.dev` is looked up **relative to the build context** → `compose-path-lab/api/Dockerfile.dev`.
3. If the Dockerfile contains `COPY ./app.js /app/app.js`, the `COPY` source resides inside the **build context**; that follows build rules, not the override file's directory.

This example illustrates **paths only**; `build` cannot run unless you actually create valid `api/Dockerfile.dev` and `api/app.js` files. It is separate from the runnable stack in Section 4.

### When the Dockerfile Sits Elsewhere

Suppose the actual Dockerfile sits at `compose-path-lab/docker/Dockerfile.dev` while the context remains `./api`. Then `dockerfile` must be written **relative to `api`**, such as `../docker/Dockerfile.dev`, rather than relative to `overlays/build.dev.yaml`.

In CI, verify:

- `context` contains only the source code allowed to be sent to the builder.
- `dockerfile` points to the right file relative to the context.
- `COPY`/`ADD` instructions in the Dockerfile reference content inside the context; do not try to escape the context to bypass build boundaries.
- Secret sources are not accidentally included in the build context or image layers.
- Built images target the proper project/architecture and use proper tags/digests.

**Never hardcode absolute paths tied to a developer's machine** as a workaround; that makes CI non-portable and can leak internal filesystem layouts.

## 8. Secret and Config File Paths in Overrides Also Need Checking

**Standalone syntax-illustration example**:

```yaml
services:
  api:
    image: example.invalid/team/api:dev
    secrets:
      - db_password
    configs:
      - source: app_config
        target: /etc/app/config.yaml

secrets:
  db_password:
    file: ./secrets/db_password.txt

configs:
  app_config:
    file: ./config/app.yaml
```

When this snippet resides in an override file merged via `-f compose.yaml -f overlays/secure.yaml`, verify `./secrets/db_password.txt` and `./config/app.yaml` relative to the **merged model's path base**, without changing them to `../secrets/...` just because the override sits in `overlays`.

`file:` paths are **host source paths**. `target` values like `/etc/app/config.yaml` are paths **inside the container**. Secrets inside the container are read by the application at runtime; secret delivery does not substitute for ensuring the host source file is accurate and secured.

**Warning:** `example.invalid/team/api:dev` is a placeholder image; it cannot be pulled and does not form a runnable stack. Never print passwords, private keys, or tokens from secret files into `docker compose config`/logs just to "check paths." For local secret files, protect the host files, keep them out of Git, and use a secret store when required by the environment.

### `.env`, `--env-file`, and `env_file` Are Not the Same

These three concepts are easily mixed up:

| Component | Primary Purpose | What to Check |
|---|---|---|
| `.env` used by Compose CLI | Supplies interpolation values like `${WEB_PORT:-8098}`. | Which file the CLI loads depends on invocation and project directory; do not infer from the override's location. |
| `--env-file ./env/dev.env` on CLI | Explicitly specifies the input variable file for this Compose CLI call. | Relative paths on **CLI flags** typically resolve from the **invocation working directory**; different from service `env_file`. |
| `env_file: ./config/probe.env` on service | Injects environment variables into the service container. | When merging multiple `-f` files, relative paths inside **service config** resolve from the Compose model base. |
| `environment:` on service | Supplies or overrides variable values for the container. | Can use Compose interpolation, but does not automatically pull variables from `env_file` to interpolate other YAML fields. |

CLI example:

```bash
docker compose --env-file ./config/probe.env -f compose.yaml -f overlays/dev.yaml config
```

This command uses `./config/probe.env` as the **CLI interpolation source** (a different role from `probe` declaring `env_file`), and the path to `--env-file` resolves from where the command is invoked. If you run from a different directory, how `./config/probe.env` is located can change even though the two `-f` flags point to the same Compose files.

Choose a clear, consistent variable-loading pattern for CI; avoid putting passwords in shared `.env` files or exposing full interpolated configurations publicly.

## 9. Exceptions: `include`, `extends`, and Non-Host-File Sources

**Do not equate every reuse mechanism with merging multiple `-f` files.** Compose also provides `include` and `extends` (when supported by your Compose/Specification version) with their own goals and rules.

### `include` Is Not Just Another `-f`

`include` loads another **Compose model** into the current model. Under Compose's rules, an included model can have its **own project directory** for resolving relative paths, defaulting to the directory of the included Compose file; the `include` block can also explicitly set `project_directory` with supported syntax.

Conceptual example:

```yaml
include:
  - ./components/metrics/compose.yaml
```

With `include`, **never automatically apply the rule "all paths follow the first `-f` file"** to included contents. Check CLI version, actual `include` syntax, the submodel's base/project directory, and the effective config output.

### `extends` and Other Reuse Mechanisms

`extends` lets a service inherit/merge configuration from another service or file. It is **not simply equivalent** to passing another file via `-f`. When using it, read the `extends` rules for referenced file scope, path resolution, and dependent resources; do not guess that everything resolves like the `-f` examples in this lesson.

Likewise, `x-...` and YAML anchors only share configuration snippets within valid YAML scope; they **do not change where host source files live**. Do not use YAML tricks to mask source path or mount permission bugs.

### When Using `stdin` Instead of Ordinary `-f` Files

A special case is passing configuration via **stdin** using `-f -`. There is no directory containing an "stdin file"; relative path resolution may fall back to the **working directory** under Compose rules. If using this in automation, test `docker compose config` in the target environment instead of extrapolating from disk-based two-file examples.

## 10. Docker Desktop, Remote Engines, and Filesystem Permissions

A path resolved accurately by Compose at the **model** level is not automatically mountable by the Docker Engine:

- **Local Linux:** bind source paths generally reside on the same filesystem as the machine running the Docker daemon.
- **Docker Desktop on macOS/Windows:** host files are shared into a Linux VM through Docker Desktop mechanisms; verify file-sharing permissions, path translation, and occasionally file-watching/performance behavior.
- **Remote Docker Engine:** the final bind source path must be reachable by the daemon on the **Engine host**, not merely a directory existing only on the laptop running the Compose CLI.
- **CI runner:** source checkout, working directory, user/UID-GID, and the runner's Docker context determine whether sources exist and are readable.

Check where the CLI connects:

```bash
docker context show
docker context ls
```

**A source path normalized to an absolute path does not prove the file was successfully mounted on a remote Engine.** After `up`, inspect files inside the container or check Docker mount metadata when needed, matching the right Engine and context.

For bind mounts containing **source code or config files**, prefer `read_only: true` when the container only needs read access. If the container must write to the source, inspect UID/GID, permissions, SELinux, symlinks, and Docker Desktop sharing settings. Never use `chmod 777` or `privileged` unconditionally to work around path bugs.

## 11. Diagnostic Workflow When Merge Succeeds Yet the App Still Fails

| Symptom | Possible Root Cause | How to Check |
|---|---|---|
| `config` passes, but `up` reports missing bind source | Valid syntax, but source does not exist at the actual path. | Check first file's base, `source`, `create_host_path: false`, and Docker host. |
| Nginx returns 404 even though HTML exists on laptop | Bind source points to wrong directory or mounts at wrong target. | `config` shows source; `exec web cat` checks actual file at target. |
| `probe` lacks `LAB_MESSAGE` | `env_file` points to wrong file or was overridden/not loaded. | `config`, `exec probe printenv LAB_MESSAGE`, and host file location. |
| `build` cannot find Dockerfile | Confused `build.context` base with `build.dockerfile` base. | Inspect context, dockerfile, and `COPY` rules together. |
| Secret/config file does not exist | `file: ./...` resolved against an unexpected base. | Check source path in merged model; do not print secret contents. |
| Running from another directory breaks `-f` | Relative file arguments are resolved from CLI invocation directory. | Standardize working directory or pass absolute file paths. |
| Swapped `-f` order and sources broke | Base and merge order changed simultaneously. | Restore standard order; run `config` before `up`. |
| Fails only on Docker Desktop/CI | File-sharing permissions, remote daemon, working directory, or cross-OS paths. | Check context, checkout files, permissions, and runtime mounts. |
| Source is right, yet app does not update | Process caches old config, atomic file replacement, or needs reload. | Inspect file inside container, logs; reload/recreate appropriately. |
| Redis data lost after cleanup | Volume deleted or project/volume name changed. | Check `down --volumes`, project name, and actual volumes. |

### Checklist Before Every Multi-File `up`

1. **Lock the first file and `-f` order.** Document one standard command for team/CI.
2. **Identify the base directory** Compose uses, including when `--project-directory` is set.
3. **Inspect relative sources**: bind mounts, `env_file`, `build.context`, `secrets.file`, `configs.file`.
4. **Do not blindly apply the same base to `Dockerfile`**; verify `build.dockerfile` against `build.context`.
5. **Run `config --quiet` and inspect `config` when safe**, confirming effective source paths.
6. **Verify files/directories exist, have the right type, and are accessible** on the target host.
7. **After `up`, test from inside containers**: check mounted files, environment variables, inter-service connectivity, and healthchecks.
8. **Use the exact same `-f` pair for logs/exec/down** to avoid observing or tearing down the wrong project.
9. **Protect secrets and data**: do not publish sensitive configs, and never delete named volumes to troubleshoot path errors.

Diagnostic command set for the lab:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml ps --all
docker compose -f compose.yaml -f overlays/dev.yaml logs --tail=100 web
docker compose -f compose.yaml -f overlays/dev.yaml exec web cat /usr/share/nginx/html/index.html
docker compose -f compose.yaml -f overlays/dev.yaml exec probe printenv LAB_MESSAGE
docker compose -f compose.yaml -f overlays/dev.yaml exec probe wget -qO- http://web:80
```

If containers failed to create, `exec` cannot run; resolve path/permission errors from `up` output and `config` first.

## 12. Practice Exercises and Self-Check Questions

**Exercise 1 — Identify the base.** With the `compose-path-lab` layout and `-f compose.yaml -f overlays/dev.yaml`, which path does `source: ./site` in the override point to? Why not `overlays/site`?

**Exercise 2 — Off by one `../`.** Change source in `overlays/dev.yaml` to `../site` and run `config`. Where does the effective path point? Why does `create_host_path: false` make this bug easier to catch?

**Exercise 3 — Merge order.** If you reverse the order to `-f overlays/dev.yaml -f compose.yaml`, what else changes besides source paths? Why shouldn't you reverse file order to fix a mount error?

**Exercise 4 — Runtime checks.** Start the lab and run `exec web cat`, `exec probe printenv LAB_MESSAGE`, and `exec probe wget`. What does each command verify beyond `config --quiet`?

**Exercise 5 — `env_file`.** Explain the difference between `env_file: ./config/probe.env` inside a service and `--env-file ./config/probe.env` on the CLI. If run from another directory, which one is affected by the working directory?

**Exercise 6 — Build context.** An override file has `build.context: ./api` and `dockerfile: Dockerfile.dev`. Where is the Dockerfile searched for? If the Dockerfile lives in a `docker` folder sibling to `api`, how should `dockerfile` be written?

**Exercise 7 — Secrets/configs.** If an override declares `secrets.db_password.file: ./secrets/db_password.txt`, what base should the source path be checked against? Why shouldn't you print secret contents while debugging?

**Exercise 8 — `include`.** Why can't you say every file loaded with `include` resolves paths relative to the first `-f` file? What must you check when using `include` with its own project directory?

**Exercise 9 — Remote Engine.** `config` on your laptop shows the right source path, yet `up` on a remote Engine still fails to mount. List at least three things to check regarding host, Docker context, and file permissions.

**Exercise 10 — Protecting data.** Start the lab, write a Redis key, then run `down`/`up -d` with the same `-f` pair. Why does the key survive when AOF/volume work properly? What happens if you add `--volumes`?

**Exercise 11 — Running from CI.** A pipeline runs parallel projects, each using two Compose files. Design how to lock working directory, `-f` order, project name, variable sources, and cleanup to avoid mounting wrong files or tearing down the wrong resources.

**Exercise 12 — Production scenario.** A production override mounts host source code using an absolute path from a developer's laptop. Why is this design non-reproducible? When should you package source into the image, use configs/secrets/volumes, and pin image digests instead?

### Clean Up the Practice Stack

Inside the `compose-path-lab` directory, stop and remove the stack using the **same file order used to create it**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml down
```

This command does not delete `site/index.html` or `config/probe.env` on the host and preserves the named volume `cache_data` by default. If you experimented with another project name, use the **matching project** to clean up. Only add `--volumes` when you are certain you want to erase that project's Redis data.

## 13. Key Takeaways

- With **multiple `-f` files**, relative paths in the merged model normally use the **first Compose file as their base**, rather than resolving from each override file's directory.
- **`-f` order affects both merging and the base path**. Keep a standard order for `config`, `up`, `exec`, `logs`, and `down`.
- **Distinguish path types**: bind sources, `env_file`, `build.context`, `secrets.file`, and `configs.file` belong to configuration sources; `build.dockerfile` is relative to **`build.context`**; named volumes are not host directories.
- **`--project-directory`, `include`, and `--env-file` have their own rules**. Never blindly apply multiple `-f` rules to every file source or CLI path.
- **`docker compose config` is essential yet insufficient on its own**. After `up`, verify actual mounts, environment, networks, healthchecks, and data; protect secrets and never delete volumes to troubleshoot path errors.
