# Distinguishing working directory, project directory, and Compose file location

When running Docker Compose, three paths may **coincide, though they are not required to**: the terminal's **current working directory**, the **project directory** used by Compose, and the **physical location of the Compose configuration file**. Confusing these paths is a common reason Compose fails to find `compose.yaml`, mounts the wrong data directory, reads the wrong `.env`, or creates resources under an unexpected project name.

This lesson belongs to the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will clearly distinguish the three concepts using concrete paths, understand the roles of `-f` and `--project-directory`, and practice verifying Compose-resolved paths before bringing up a development or integration-test stack.

## 1. Three concepts, three different questions

| Concept | Question to answer | How to determine |
| --- | --- | --- |
| **Current working directory** (CWD/PWD) | "Where is the terminal located when invoking the command?" | `pwd` on Linux/macOS or `Get-Location` in PowerShell; changed with `cd` |
| **Compose file path** | "Which YAML file does Compose read, and where is it located?" | Auto-discovered or specified via `-f` / `COMPOSE_FILE`; there may be multiple files |
| **Project directory** | "Which root directory does Compose use as the base for resolving project relative paths?" | Defaults typically to the directory containing the **first Compose file**; can be changed with `--project-directory` |

These are three independent concepts by **role**, even though in simple cases they share the same path.

Do not confuse the **project directory** with the **project name**. The project directory is a **path**; the project name is an **identifier** used to group containers, networks, volumes, and other Compose-managed resources. The project name can be set using `-p`, `COMPOSE_PROJECT_NAME`, or `name:` in the file; it does not have to match the directory name.

Another concept easily confused is `working_dir:` **inside a service**:

```yaml
services:
  api:
    image: example/api:1.0
    working_dir: /app
```

Here, `working_dir: /app` is the working directory **of the process inside the container**. It does not change the terminal's current directory, the location of `compose.yaml`, or Compose's project directory. The image in this example only illustrates structure and is not intended as a runnable lab.

## 2. Simple case: all three in the same place

Suppose we have:

```text
/workspace/demo/
├── compose.yaml
└── site/
    └── index.html
```

Standing in `/workspace/demo` and running:

```bash
cd /workspace/demo
docker compose config
docker compose up -d
```

In this example:

- **Working directory:** `/workspace/demo`.
- **Discovered Compose file:** `/workspace/demo/compose.yaml`.
- **Default project directory:** `/workspace/demo`.

If the Compose file has a mount `./site:/usr/share/nginx/html:ro`, the corresponding host directory is `/workspace/demo/site`.

This is why beginners often do not notice the difference: when always standing right next to `compose.yaml`, all paths coincide. Running the command from a different directory exposes the rules Compose applies.

### How does Compose find configuration files when `-f` is omitted?

For commands like `docker compose config` or `docker compose up`, when `-f` or another Compose file source is not provided, Compose typically searches for a file with a default name (preferring `compose.yaml` or `compose.yml`; legacy names like `docker-compose.yml` are also supported) starting from the working directory and walking up parent directories.

Example:

```text
/workspace/
└── demo/
    ├── compose.yaml
    └── src/
        └── web/
```

If the terminal is in `/workspace/demo/src/web`, Compose can find `/workspace/demo/compose.yaml` in the parent directory. However, **do not rely on this auto-discovery when writing CI scripts**, because changing the execution directory or having another Compose file in a closer directory can alter which configuration gets selected.

The following command examples use Linux/macOS POSIX path structures for readability. On Windows, substitute the corresponding drive paths; the rules distinguishing the three concepts still apply.

## 3. When the Compose file is in another directory

Consider this layout:

```text
/lab/
└── shop/
    ├── site/
    │   └── index.html
    └── ops/
        └── compose.yaml
```

Contents of `/lab/shop/ops/compose.yaml`:

```yaml
name: shop-demo

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Our goal is for Nginx to serve the contents of **`/lab/shop/site`**. Let us analyze what happens when running from `/lab` with `-f`.

### Case A: using `-f` only

```bash
cd /lab
docker compose -f ./shop/ops/compose.yaml config
```

The three paths at this point:

| Component | Value |
| --- | --- |
| Current working directory | `/lab` |
| Compose file location | `/lab/shop/ops/compose.yaml` |
| Default project directory | `/lab/shop/ops` |
| Path `./site` in mount declaration | **`/lab/shop/ops/site`** |

**The surprise:** the CLI path `-f ./shop/ops/compose.yaml` is resolved from where the command is called (`/lab`), but `./site` **inside the Compose file** is not automatically resolved from `/lab`. In the standard case, it is resolved relative to the project directory, which is the directory containing the first Compose file.

If `/lab/shop/ops/site` does not exist, the short bind mount syntax `./site:/...` can cause Docker/Compose to create an empty host directory in some deployment situations. Then Nginx will not see `index.html` as intended. Therefore, **checking with `docker compose config` before `up`** is a very helpful step.

### Case B: explicitly specifying the project directory

Still standing in `/lab`, run:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

Now:

| Component | Value |
| --- | --- |
| Current working directory | `/lab` |
| Compose file location | `/lab/shop/ops/compose.yaml` |
| Specified project directory | **`/lab/shop`** |
| Path `./site` in mount declaration | **`/lab/shop/site`** |

`--project-directory ./shop` changes the root directory Compose uses for relative project paths in the configuration. It **does not move `compose.yaml`**, **does not run `cd`** in the terminal, and **does not alter file contents**.

After verifying the mount points to `/lab/shop/site` and port `8080` is free, you can deploy:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  up -d

docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  ps
```

Open `http://localhost:8080` on the machine running Docker. The `index.html` page in `/lab/shop/site` will be served by Nginx via the bind mount. If the image is not yet available locally, `up` may pull it first.

To clean up the right project, use the **same path options**:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  down
```

Using the same parameters across `up`, `ps`, `logs`, and `down` reduces the chance of acting on the wrong project or configuration.

> **Shell syntax note:** The `\` character for line continuation in the Bash blocks above is suited for Linux/macOS; in PowerShell, write the command on **one line** or use the corresponding line-continuation syntax. The Compose flags and path semantics remain unchanged.

## 4. Path rules to master

We must distinguish **paths typed on the command line** from **paths appearing inside the Compose file**.

| Path location | Example | Resolution base in standard usage |
| --- | --- | --- |
| `-f` argument on CLI | `-f ./shop/ops/compose.yaml` | From the **shell's working directory** |
| `--project-directory` argument | `--project-directory ./shop` | From the **shell's working directory** |
| Relative bind mount in service | `./site:/usr/share/nginx/html:ro` | From Compose's **project directory** |
| `build.context` | `build: ./api` | From the **project directory** in standard configurations |
| `env_file` in service | `env_file: ./config/web.env` | From the **root directory applied to the Compose file**, usually the project directory |
| `build.dockerfile` | `dockerfile: Dockerfile.dev` | Normally resolved **relative to the build context**, not directly from the shell directory |
| Absolute path | `/srv/app/site` | Uses the exact absolute location written, independent of relative root directories |

Combined example:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
    env_file:
      - ./config/api.env
    volumes:
      - ./uploads:/app/uploads
```

If the project directory is `/lab/shop`:

- Build context: `/lab/shop/api`.
- Dockerfile: `/lab/shop/api/Dockerfile.dev`.
- Service environment file: `/lab/shop/config/api.env`.
- Host bind mount: `/lab/shop/uploads`.

However, **a path starting with `./` is not always a host path**, and vice versa. For example, `target: /app/uploads` is a location inside the container; only the source `./uploads` is the host path. With a named volume such as `dbdata:/var/lib/postgresql/data`, `dbdata` is a **volume name**, not a `./dbdata` directory on the host.

### How can you tell whether the final path was resolved correctly?

The most useful command is:

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
```

The normalized configuration section typically displays the bind mount something like:

```yaml
services:
  web:
    volumes:
      - type: bind
        source: /lab/shop/site
        target: /usr/share/nginx/html
        read_only: true
```

This is an **illustrative snippet**; Compose may add other fields and output formatting varies by version. What to verify is that `source` points to **`/lab/shop/site`**, not `/lab/shop/ops/site`.

`docker compose config --quiet` is suitable for validating structure and certain declared values; when investigating paths, run **`config` without `--quiet`** to view the normalized result.

## 5. Multiple `-f` files: an override file's location is not necessarily the path base

Compose supports merging configuration files, such as a base file and a development-specific file:

```text
/lab/
└── shop/
    ├── site/
    │   └── index.html
    ├── ops/
    │   └── compose.yaml
    └── overrides/
        └── dev.yaml
```

Running from `/lab`:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  -f ./shop/overrides/dev.yaml \
  --project-directory ./shop \
  config
```

Here:

1. Both paths passed to `-f` are resolved from **CWD `/lab`**.
2. Compose reads and merges declarations in order: later files can add to or override corresponding sections according to merge rules.
3. When merging multiple files via `-f`, **relative paths across files** share a single base. By default, that is the directory of the **first `-f` file**; when `--project-directory` is set, the specified root is used.
4. Do not assume `./site` inside `overrides/dev.yaml` is always resolved from `/lab/shop/overrides`.

This rule allows both files to consistently reference the same project directory. It also explains why changing the **order of `-f`** can affect both the merge result and path resolution if the project directory is not explicitly set.

**Scope:** This is the rule for merging files via multiple `-f` arguments. Advanced features like `include` have their own path context mechanisms; when using them, read and verify according to that specific feature.

## 6. The `.env` directory is easily confused with the project directory

In practice, the same configuration often contains interpolation expressions:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

A `.env` file might contain:

```dotenv
WEB_PORT=8081
```

**Do not assume `.env` is always next to the Compose file or always in the project directory.** When `--env-file` is not used, how Compose locates `.env` sources relates to the **current working directory (PWD)** and may also include `.env` in the **project directory** at lower priority, depending on how configuration is selected. Existing shell environment variables also participate in interpolation precedence rules.

In the previous path example, we might stand in `/lab`, read the Compose file at `/lab/shop/ops/compose.yaml`, and set project directory `/lab/shop`. All three locations are different; predicting `WEB_PORT` solely by looking at `.env` next to the Compose file is very error-prone.

### How to make the variable source explicit in scripts

You can specify the variable file explicitly:

```bash
docker compose \
  --env-file ./shop/config/dev.env \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

The `./shop/config/dev.env` path passed on the CLI in this example is resolved from **CWD `/lab`**. That file must be created with the required values before running. `--env-file` actively selects the interpolation source, avoiding dependence on which directory you happen to stand in. You can inspect the interpolated values Compose receives with:

```bash
docker compose \
  --env-file ./shop/config/dev.env \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config --environment
```

**Different mechanisms:**

| Mechanism | What is it used for? | What to watch out for |
| --- | --- | --- |
| `.env` / `--env-file` | Supplies values for Compose to interpolate `${VAR}` expressions in YAML | Does not automatically pass every variable to processes inside containers |
| `env_file:` inside a service | Loads one or more environment variable files for **that service's** containers | Paths are resolved in the Compose configuration context, not from arbitrary terminal locations |
| `environment:` inside a service | Passes specified variables into the container environment | The variable must actually be consumed by software inside the container to take effect |

**Security:** Environment files are not secure secrets stores. Do not commit real passwords or API keys to Git; `docker compose config` and `config --environment` can display interpolated values. In real stacks, use proper secrets management rather than relying on `.env` lookup behavior.

## 7. Project directory and project name: related but not identical

For configurations **without** a `name:` key and without an explicit project name, Compose usually derives the project name from the **project directory's folder name**. Therefore:

- If the default project directory is `/lab/shop/ops`, the project name may be `ops`.
- If `--project-directory ./shop` is used from `/lab`, the default project name may be `shop`.

This affects the names of Compose-created resources, such as containers like `shop-web-1` or network `shop_default`. It does not mean the directory itself turns into a container or that `compose.yaml` must sit at its root.

Precedence order for selecting the **project name** in modern Compose usage, from highest to lowest:

1. `-p project-name` on the `docker compose` command.
2. `COMPOSE_PROJECT_NAME` environment variable.
3. Top-level `name:` key in the Compose configuration (if multiple files, the effective value after merging).
4. Base name of the project directory as determined by Compose.
5. In some cases where no configuration file is specified, the base name of the current working directory.

Example:

```bash
docker compose \
  -p shop-test \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

`-p shop-test` sets the **project name**, while `--project-directory ./shop` sets the **path root**. Using `-p` **does not move** bind mounts or build contexts. Conversely, changing the project directory **can change** the default project name if `-p`/`COMPOSE_PROJECT_NAME`/`name:` is not set.

In the Section 3 lab file, `name: shop-demo` is already set, so the project name remains `shop-demo` even if the project directory changes, unless a higher-precedence naming method overrides it.

**Especially with data:** If the project name changes, Compose-managed named volumes scoped by project name may end up with different physical names, making the new stack appear to have no data. Do not rush to run `docker compose down -v` to "clean up" before verifying the old volumes. Bind mount paths and named volume names are two different things: changing `-p` generally affects resource identifiers, whereas changing `--project-directory` generally affects relative path resolution and can indirectly affect the default project name.

## 8. Verification workflow before running a flexibly structured project

When working in a repository with separate source directories, deployment directories, and override files, follow this workflow.

### Step 1: Explicitly identify all three locations

Example:

```text
Terminal directory:    /lab
Compose file:          /lab/shop/ops/compose.yaml
Project directory:     /lab/shop
Desired bind mount:    /lab/shop/site
Project name:          shop-demo
```

Instead of guessing from filenames, state these paths explicitly at the top of project runbooks or CI scripts.

### Step 2: Use a consistent set of parameters

```bash
cd /lab

docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config --services
```

Verify the `source` fields in the `config` output and ensure the service list matches expectations. If the configuration uses interpolated variables, confirm the variable source or specify `--env-file` before deploying.

### Step 3: Deploy and inspect

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop up -d
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop ps
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop logs --tail=30 web
```

Open `http://localhost:8080` on the machine running Docker and verify that the contents of `site/index.html` appear. If the container is running but shows an unexpected page, go back and check the bind mount path in `config`; do not rush to rebuild images when the real issue is the path root.

### Step 4: Clean up the exact same project

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop down
```

The Nginx lab only uses a bind mount; no named volume is declared. For projects with databases using named volumes, `down` typically preserves data, whereas `down -v` can remove project-managed named volumes. Ensure `-f`, `--project-directory`, `-p`, and variable sources are used consistently when operating across multiple environments.

## 9. Common errors and how to isolate them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `no configuration file provided` | Compose cannot find a file in the current directory/parent directories | Check `pwd` or `Get-Location`; specify `-f` properly |
| `open ... no such file or directory` for `-f` argument | File path on CLI is resolved from an unexpected CWD | Use an absolute path or `cd` to the right directory before calling |
| Nginx runs but serves the wrong HTML page | `./site` points to a subdirectory under `ops` instead of `shop` | Inspect `source` in `docker compose config`; consider `--project-directory` |
| Build reports Dockerfile not found | Wrong `build.context` or confused base for `build.dockerfile` | Inspect normalized context; Dockerfile is normally relative to context |
| `env_file` reported as missing | Service environment file resolved against the wrong relative root | Distinguish `env_file` in YAML from `--env-file` on CLI |
| `${WEB_PORT}` value differs from expected | Compose is reading a shell variable or a different `.env` file | Check CWD, `--env-file`, and `docker compose config --environment` |
| Ran `down` yet containers remain | Command targeted a different project/Compose file | Reuse the exact `-f` and project name; check `docker compose ps -a` |
| Changed location or project name and saw empty volume | New named volume is named after a different project | Check project name and `docker volume ls` before deleting anything |
| Two stacks collide on ports despite different projects | Publishing the same TCP port on the same host address | Adjust `ports`; different project names do not separate host ports |

When starting an investigation, ask **"Where is the terminal located, which file is Compose reading, and what is the actual project directory?"** before asking about images, networks, or data. Those three answers govern many downstream paths.

Safe inspection commands:

```bash
pwd
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config --services
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop ps -a
```

The final commands must be run from the location matching the `-f` argument; if your terminal is not in `/lab` as assumed, substitute the appropriate path.

## 10. Self-check

**Question 1.** You are in `/lab` and run `docker compose -f ./shop/ops/compose.yaml config`. What are the CWD, file location, and default project directory, respectively?

**Answer:** CWD is `/lab`; file is `/lab/shop/ops/compose.yaml`; default project directory is `/lab/shop/ops`.

**Question 2.** Still in `/lab`, you add `--project-directory ./shop`. With mount `./site:/usr/share/nginx/html:ro`, which host directory will be used?

**Answer:** `/lab/shop/site`, because the mount's relative path is resolved from the specified project directory.

**Question 3.** Why does passing `-p shop-ci` not fix mounting the wrong `./site`?

**Answer:** `-p` sets the **project name**, not the base for resolving relative paths. You need to fix the mount path or use an appropriate `--project-directory`.

**Question 4.** You have two files `-f ./shop/ops/compose.yaml` and `-f ./shop/overrides/dev.yaml`. Without setting `--project-directory`, which directory are relative paths inside the override file normally based on?

**Answer:** The directory of the **first Compose file** in the `-f` list, which is `/lab/shop/ops` in this example; it does not default to the `overrides` directory.

**Question 5.** Why are `env_file: ./config/web.env` and `--env-file ./shop/config/dev.env` not necessarily resolved from the same directory?

**Answer:** `env_file` is a YAML property and normally follows the Compose configuration's base directory; `--env-file` is a CLI argument whose path is resolved from the CWD. The two mechanisms also serve different purposes: passing environment variables to a service vs. configuration interpolation.

**Question 6.** Can `docker compose config --quiet` confirm which host directory a bind mount points to?

**Answer:** `--quiet` only returns validation status without printing the full configuration. To confirm the final mount, run `docker compose config` and inspect the mount's `source` field.

## 11. Takeaways

- **CWD** is where the terminal invokes the command; it affects CLI argument paths such as `-f` and `--env-file`.
- **Compose file path** is the location of the YAML being read; it can be specified with `-f` and can lie outside the CWD.
- **Project directory** is the root Compose uses to resolve many relative paths in declarations; by default it is usually the directory containing the first Compose file and can be explicitly changed with `--project-directory`.
- **Project name** is a separate identifier subject to the precedence of `-p`, `COMPOSE_PROJECT_NAME`, `name:`, and fallback naming; it is not synonymous with project directory.
- **Checking with `docker compose config` before `up`** catches wrong bind mounts, build contexts, environment files, and differences caused by running commands from another directory.

When the three paths and the project name are determined consistently, Docker Compose configurations become much more reproducible across developer machines, integration testing environments, and CI pipelines. This lays the groundwork for adding services, networks, volumes, healthchecks, secrets, and dependencies without accidentally using the wrong files or data.
