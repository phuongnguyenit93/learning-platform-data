# Distinguishing Single-File Mounts from Directory Mounts

## Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish **single-file bind mounts** from **directory bind mounts** across two dimensions: object type at the source (host) and object type at the target (container).
- Write Docker Compose YAML to replace **a single configuration file** or provide **an entire source code/static content directory** to a container.
- Explain how **mounting over a path obscures pre-existing image contents**.
- Recognize errors caused by nonexistent sources, Docker accidentally creating a directory, **file ↔ directory** type mismatches, wrong relative paths, and permissions.
- Use long syntax with `type: bind`, `read_only: true`, and `bind.create_host_path: false` to reduce errors and control mount behavior.
- Verify mounts with `docker compose config`, `docker compose ps`, `docker inspect`, `docker compose exec`, and HTTP checks.
- Know when to use bind mounts versus **named volumes**, **Compose configs/secrets**, or **tmpfs** for temporary data, rather than using one mount type for every purpose.

This lesson belongs to the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module equips you to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible dev/integration testing stacks; and manage dependencies, secrets, persistent data, and failures. Within that workflow, bind mounts are commonly used to bring configuration files or source code from a dev machine into a container, making it essential to understand how **mounting a single file** differs from **mounting an entire directory**.

## 1. What is a bind mount?

A **bind mount** makes an existing path on the filesystem of the **machine running the Docker daemon** appear at a path inside a container. The *source* can be a file or a directory. The *target* is the corresponding path in the container's filesystem.

Compose example:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

Here:

- `./config/default.conf` is the **source**: a **file** on the host.
- `/etc/nginx/conf.d/default.conf` is the **target**: the Nginx config file location inside the container.
- `:ro` is the **read-only** option: processes inside the container cannot use this mount to write to the host file.
- This is a **bind mount** because the source begins with the host path `./`, not a named volume name.

**Do not confuse mounting with copying files.** A bind mount does not bake an independent copy of the source into the image. The container sees the mounted filesystem object; appropriate host-side changes can be visible inside the container, though whether the application reloads the contents automatically is a separate matter.

### 1.1. Two visual diagrams

**Mounting a single file:**

```text
HOST                                    CONTAINER nginx
project/
└── config/
    └── default.conf  ────────────────> /etc/nginx/conf.d/default.conf
                                         ^
                                         Only this file is obscured/replaced by the mount
```

**Mounting an entire directory:**

```text
HOST                                    CONTAINER nginx
project/
└── site/  ───────────────────────────> /usr/share/nginx/html/
    ├── index.html                      ├── index.html
    └── assets/                         └── assets/
        └── app.css                         └── app.css

The entire directory tree beneath the target is seen through the bind mount.
```

When mounting a directory, original contents at that target inside the image are obscured while the mount is active. They are **not merged** with the files in the host source.

## 2. Direct comparison: file-to-file vs. directory-to-directory

| Criterion | Bind mount **a single file** | Bind mount **an entire directory** |
| --- | --- | --- |
| Source on host | Path to an existing **file**. | Path to an existing **directory**. |
| Target in container | A **file** path, usually a config file. | A **directory** path, usually a content or source code folder. |
| Short syntax | `./nginx.conf:/etc/nginx/nginx.conf:ro` | `./site:/usr/share/nginx/html:ro` |
| Scope of mounted data | One single file. | Contents of the entire directory tree at source. |
| Obscured image contents | Only the file at the exact target path. | Every file/directory previously visible beneath the target. |
| Common use cases | Nginx config, app config, a public certificate file. | Dev source code, static sites, test fixtures, host-shared folders. |
| Path stability | Fails easily if host file wasn't created or changed name/type. | Easy to accidentally obscure image files if mounted too broadly. |
| Container-generated data | Should not write if `:ro`; source remains host-managed. | Without `:ro`, writes at target can write into the host directory. |
| When app updates files | App usually needs a reload/restart to pick up new config. | New/edited files usually appear via the mount; hot reload depends on the framework. |

**Concise rule:** mount a file onto a **file location**, and a directory onto a **directory location**. Placing a file at a directory path or vice versa typically causes container creation errors or an unintended filesystem layout.

### 2.1. YAML structure for both cases

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      # File -> file:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro

      # Directory -> directory:
      - ./site:/usr/share/nginx/html:ro
```

These two mounts can coexist because their targets do not overlap. The config file governs what Nginx serves, while the site directory holds the content being served.

When a service has multiple mounts, determine the **path interactions** between them. Mounting a parent directory and then mounting a child file inside it can be valid in some setups, yet the ordering/impact on the parent mount's contents is harder to predict; in foundational usage, prefer independent, unambiguous mounts.

## 3. Mounting a single file: replacing config without replacing the whole directory

Suppose the `nginx:alpine` image has `/etc/nginx/conf.d/` containing multiple config files. You only want to replace `default.conf` with your project's configuration.

Host layout:

```text
my-app/
├── compose.yaml
└── config/
    └── default.conf
```

Configuration:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

With this setup:

- Host file `config/default.conf` appears at `/etc/nginx/conf.d/default.conf`.
- **Other** files in the image's `/etc/nginx/conf.d/` are not obscured by a directory mount.
- You can version-control `default.conf` as long as it **contains no secrets**.
- If the source is a regular file and the app expects to overwrite it, reconsider the design: deployment configs are normally mounted **read-only**.

**Special note:** if the target file already exists in the image, its contents are obscured by the mount. If the host file is edited, Nginx **does not automatically reload its config** simply because bytes changed; you must validate and reload/restart the process using Nginx's mechanism.

Example after editing the host file:

```bash
docker compose exec web nginx -t
docker compose exec web nginx -s reload
```

`nginx -t` validates Nginx configuration inside the container; `nginx -s reload` tells the Nginx process to re-read its configuration. Only run these commands when the `web` service is genuinely running Nginx and the updated file is valid configuration.

### 3.1. Why mounting all of `/etc/nginx` can be too broad

The following looks convenient but easily breaks the image layout:

```yaml
# NOT recommended if you only want to replace default.conf
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config:/etc/nginx:ro
```

If `./config` only contains `default.conf`, you have **obscured the entire `/etc/nginx`** directory of the image, including the main `nginx.conf` file and other resources Nginx needs to start. Nginx may fail to find its base configuration and exit with an error.

Even mounting:

```yaml
volumes:
  - ./config:/etc/nginx/conf.d:ro
```

replaces the **entire `conf.d` directory**, not just `default.conf`. That fits when you intend to manage **all** config files in `conf.d`, but differs from replacing only a single file.

### 3.2. Editors may replace a host file instead of editing it in place

On some hosts/filesystems/editors, "saving a file" writes a temporary file and then **renames/replaces** the old file. With a single-file bind mount, the container may continue seeing the old mount target in some cases because the mount references the filesystem object from before replacement. Therefore:

- Do not assume every host file save reflects instantaneously inside the container.
- If the host file changed but the container still sees old contents, compare contents from both sides.
- After verifying the right path, you can **recreate the container** to establish a fresh mount; `restart` on the same container does not necessarily refresh the attached bind target.
- For configurations requiring frequent hot reloads, consider binding the **containing directory**, provided doing so does not obscure critical image configs.

This is one practical difference between a **single-file bind** and a **directory bind** that reading YAML alone does not reveal.

## 4. Mounting an entire directory: sharing a file tree and understanding obscuring

When you need to bring an entire source tree or static assets from the host into the container, use a directory source:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

If the host has:

```text
site/
├── index.html
├── about.html
└── assets/
    └── style.css
```

the container sees:

```text
/usr/share/nginx/html/index.html
/usr/share/nginx/html/about.html
/usr/share/nginx/html/assets/style.css
```

**Crucial point:** the default `index.html` and `50x.html` files originally in Nginx's `/usr/share/nginx/html` can be **obscured** by the directory bind. You only see files from `./site` under that target while the mount is active; Docker does not merge host and image contents.

### 4.1. Common mistake: mounting source code over the built application directory

Suppose a production image is built with complete code and dependencies under `/app`. Then Compose runs:

```yaml
services:
  api:
    image: my-team/api:prod
    volumes:
      - ./src:/app
```

You only meant to inject code from `./src`, yet you mounted over **the entire `/app` directory**. Executables, configs, dependencies, or build artifacts under `/app` in the image get obscured. The app fails to start even though the image runs fine on its own.

Fixes:

- Pick a **narrow** target where the app supports reading source, such as `./src:/app/src` if compatible with the image.
- Only bind-mount code for **dev/test** when hot reload is the goal; production should prefer immutable images when source mounting is unnecessary.
- If the image expects a built directory, do not mount over it with a host folder containing only part of the required structure.

### 4.2. Directory binds can write directly to the host

Without `:ro`, bind paths are writable by default according to filesystem capabilities and permissions:

```yaml
services:
  dev:
    image: alpine:3.20
    command: ["sh", "-c", "echo new-file > /workspace/generated.txt"]
    volumes:
      - ./workspace:/workspace
```

After the container executes, `./workspace/generated.txt` can appear on the host. This is useful for building assets or running tests, yet it can cause:

- Host files with awkward ownership/permissions (Linux UID/GID).
- Overwriting developer files.
- Leaking runtime artifacts into the repository.
- Container scripts unintentionally modifying host data.

When read access is enough, specify `read_only: true` or `:ro`. Mount-level read-only **does not** make the entire container read-only and **does not** replace host/daemon isolation controls.

## 5. Short syntax, long syntax, and `create_host_path: false`

### 5.1. Familiar short syntax

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
```

In `SOURCE:TARGET:MODE`:

- `SOURCE` is the file/directory on the host side.
- `TARGET` is the file/directory inside the container.
- `MODE` can be `ro` or `rw` as needed.
- `./` or `../` tells Compose the source is a **relative host path**, rather than a named volume name.

### 5.2. Long syntax explicitly declaring bind type

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./config/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false

      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

This configuration states clearly that Docker **must not auto-create** a missing host path when setting up the bind mount. It helps for both files and directories:

- If `./config/default.conf` does not exist yet, prevent Docker from accidentally creating a **directory** named `default.conf`.
- If `./site` is missing or mistyped, **fail early** instead of running Nginx with an empty site folder silently created by Docker.

### 5.3. Why missing sources easily trigger "not a directory" errors

Short `volumes` syntax maintains legacy compatibility with `docker run -v`. When a bind source does not exist, **auto-creating the host path as a directory** can occur by default; Docker cannot infer from a `.conf` extension that you wanted a file.

Wrong example:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/missing.conf:/etc/nginx/conf.d/default.conf:ro
```

If `./config/missing.conf` does not exist:

1. Docker/Compose may create a **directory** named `missing.conf` on the host.
2. When mounting that directory onto the `default.conf` **file** target, the runtime fails with `not a directory`, `Are you trying to mount a directory onto a file?`, or another mount error.
3. Learners assume Nginx is broken, whereas the root cause is a **wrongly auto-created source type**.

Better workflow:

```bash
# Verify the actual file exists with the right content.
# Create the file with an editor or project config provisioning before up.
docker compose config --quiet
docker compose up -d
```

And prefer long syntax `bind.create_host_path: false` for critical bind mounts. **Note:** `config --quiet` validates the Compose model, not a complete check that every host file path exists, matches the right type, or is permitted by the target daemon. Real errors may only surface at container creation time.

### 5.4. Never rely on extensions to infer source type

A file named `config` with no extension can still be a file. A directory can easily be named `settings.json`. Docker relies on the **actual filesystem object type**, not dots in the filename.

Before running, verify:

- `./config/default.conf` is a **file**, not a directory.
- `./site` is a **directory**, not a file.
- The path sits in the right project and resolves as intended by Compose.
- The source exists **on the Docker daemon's host** with proper permissions.

## 6. Relative paths, remote daemons, and platform differences

### 6.1. Relative paths in Compose

Example:

```text
repository/
├── compose.yaml
├── config/
│   └── default.conf
└── site/
    └── index.html
```

With `compose.yaml` at the repository root:

```yaml
volumes:
  - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
  - ./site:/usr/share/nginx/html:ro
```

Both relative sources resolve against the Compose project's base directory. If you pass multiple files with `-f`, relative paths in the model resolve against **the first base Compose file**, unless project directory is explicitly configured via a supported mechanism.

Example:

```bash
docker compose -f compose.yaml -f deploy/compose.dev.yaml config
```

Do not assume `./config` in the override resolves from `deploy/`. Verify `docker compose ... config` using the exact `-f` set you will run. For reproducibility, prefer running from a standardized project directory, specifying files explicitly, and avoiding hardcoded absolute paths tied to an individual's home directory.

### 6.2. The source lives on the Docker daemon side, not always your laptop

On a local Linux Docker Engine, host paths are normal Linux filesystem paths. On Docker Desktop for macOS/Windows, Desktop manages sharing paths from the host OS into the Linux VM running containers. On a remote Docker context, a bind path must be valid **for the target daemon/server**; files existing only on the laptop running the CLI are not automatically transferred over the network to a remote daemon.

Specifically:

- If `docker context show` points to a remote Engine, `./config/default.conf` on your laptop may not exist on the Docker server.
- On Windows/WSL 2, shared paths and file permissions depend on the backend, distro, and Docker Desktop settings.
- On Linux with SELinux, filesystem labels can affect container read access to bind mounts; Docker offers `z`/`Z` options in some mount forms, but understand Compose support limits and relabeling side effects before using them.
- Across operating systems, filename case sensitivity and how editors save files can differ. Keep paths consistent across the repo.

**Do not fix permission errors with `chmod 777` or exposing the whole host filesystem to the container** before identifying the root cause. Check the container user, permissions, security labels, and daemon environment.

## 7. How do bind mounts differ from named volumes and tmpfs?

This chapter covers bind mounts and tmpfs, yet choosing a mount also depends on **data lifecycle**.

| Mount type | Source | Suitable for long-term persistence? | Typical use cases |
| --- | --- | --- | --- |
| **Single-file bind mount** | A specific host file | File follows host lifecycle; no built-in backup. | Config files, public certs, policy config files. |
| **Directory bind mount** | A host directory | Contents follow host filesystem; affected by host users. | Dev source code, static sites, test fixtures. |
| **Named volume** | Docker-managed volume, e.g., `db_data` | **Yes**, provided app writes to right target and volume isn't deleted. | PostgreSQL/Redis persistence, application data. |
| **Tmpfs mount** | Temporary memory-backed filesystem in container environment | **No**; not meant for persistence across container lifecycle. | Temp caches, intermediate files not needed after container stops. |
| **Compose configs/secrets** | Config/secret files or values delivered via Compose | Supplies configuration data; does not replace DB storage. | Non-sensitive configs; runtime credentials with proper permissions. |

Tmpfs example:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "echo temp > /scratch/example.txt && cat /scratch/example.txt"]
    tmpfs:
      - /scratch
```

`/scratch` is a temporary mount area; it **takes no source file or directory from the host** like a bind mount. Contents are not persistent data and will not remain like volume data after the container is removed. Tmpfs support and behavior depend on the platform/runtime; do not assume identical support across Linux containers and Windows containers.

Named volume example:

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Here `cache_data` is a **named volume** rather than a host path, and `/data` must be the directory where Redis actually writes persistence files. Do not write `./cache_data:/data` when the goal is letting Docker manage storage under a project volume name.

### 7.1. Should you bind-mount a file containing secrets?

A container can read a host file via a bind mount, but that **does not make it a secrets management system**. When an application needs runtime passwords/tokens:

- Prefer Compose `secrets` or your organization's designated secret manager.
- Avoid committing secrets or printing secret contents via `docker compose config`/logs.
- Restrict read permissions and paths exposed to the container.
- Distinguish secrets needed **at runtime** from registry credentials needed **before pulling images**.

If a config file contains sensitive information, avoid casually mounting `./config:/etc/nginx` with a whole folder holding extra unnecessary files; minimize the data scope visible to the container.

## 8. Hands-on lab: one config file and one static site directory

This lab uses two distinct Nginx services, each demonstrating **one bind mount style** so you can observe them easily. They do not use volumes with critical data and publish ports only on host `127.0.0.1` for local use.

### 8.1. Preparation

Requirements:

- Docker CLI with Compose plugin and Docker Engine running.
- Ability to pull `nginx:alpine` (if not cached locally).
- Host ports `8081` and `8082` unused by other apps.
- Run on a test Docker context; do not use real data or secrets.

Create `bind-file-dir-lab`:

```text
bind-file-dir-lab/
├── compose.yaml
├── file-case/
│   └── default.conf
└── dir-case/
    └── site/
        ├── index.html
        └── note.txt
```

`file-case/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    default_type text/plain;

    location / {
        return 200 "mounted-file-ok\n";
    }
}
```

`dir-case/site/index.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Directory bind</title></head>
<body><h1>mounted-directory-ok</h1></body>
</html>
```

`dir-case/site/note.txt`:

```text
This file is also inside the bind-mounted directory.
```

### 8.2. Write the Compose file

`compose.yaml`:

```yaml
name: bind-file-dir-lab

services:
  file_case:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8081:80"
    volumes:
      - type: bind
        source: ./file-case/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false

  dir_case:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8082:80"
    volumes:
      - type: bind
        source: ./dir-case/site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

Analysis:

- `file_case`: replaces only **one** Nginx config file from the image with a host file. Remaining files in `/etc/nginx/conf.d` and `/etc/nginx` are not obscured by a directory bind.
- `dir_case`: replaces **the entire** Nginx static HTML directory with a host directory, obscuring the image's default page.
- Both mounts are read-only; Nginx reads content without being able to write back to the host via these mounts.
- `create_host_path: false` catches missing sources instead of silently creating an unwanted directory.
- `ports` only allow the host to reach both services; they do not affect file/directory source selection.

### 8.3. Validate inputs and model

Run inside `bind-file-dir-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Expect `config --services` to list `file_case` and `dir_case`, with the file mount targeting `/etc/nginx/conf.d/default.conf` and the directory mount targeting `/usr/share/nginx/html`. Some Compose versions normalize source paths into absolute paths.

**Limitation:** `config --quiet` only validates the model. Docker Engine still needs access to the exact files/directories, with matching types and permissions, at container creation time.

### 8.4. Start and verify content over HTTP

```bash
docker compose up -d
docker compose ps
```

On Linux/macOS/WSL with `curl`:

```bash
curl --fail http://127.0.0.1:8081/
curl --fail http://127.0.0.1:8082/
```

In PowerShell, use `curl.exe` to invoke the real curl binary rather than the alias:

```powershell
curl.exe --fail http://127.0.0.1:8081/
curl.exe --fail http://127.0.0.1:8082/
```

Expected:

- Port `8081` returns `mounted-file-ok` from the directive in **config file** `file-case/default.conf`.
- Port `8082` returns HTML containing `mounted-directory-ok` from **static site directory** `dir-case/site`.

This is HTTP-level proof that the mounts are actively used by the application, not just valid YAML.

### 8.5. Check target types from inside the containers

```bash
docker compose exec -T file_case sh -c 'test -f /etc/nginx/conf.d/default.conf && echo source-is-file'
docker compose exec -T dir_case sh -c 'test -d /usr/share/nginx/html && echo source-is-directory'
```

Expected:

```text
source-is-file
source-is-directory
```

The `test -f` and `test -d` checks verify **the filesystem type seen by the container** at the target. To verify actual mount sources, inspect Docker Engine metadata next.

### 8.6. Cross-check mounts with `docker inspect`

Get container IDs:

```bash
docker compose ps -q file_case
docker compose ps -q dir_case
```

Then run `docker inspect <container-id>` with the exact ID returned. Under `Mounts`:

| Service | `Type` | `Source` | `Destination` | `RW` |
| --- | --- | --- | --- | --- |
| `file_case` | `bind` | Host path ending in `file-case/default.conf` | `/etc/nginx/conf.d/default.conf` | `false` |
| `dir_case` | `bind` | Host path ending in `dir-case/site` | `/usr/share/nginx/html` | `false` |

**Note:** `Source` may display the path as understood by the Docker Engine/VM, especially on Docker Desktop. Do not expect that path to match your CLI input character-for-character if your environment uses a filesystem-sharing layer.

### 8.7. Modify host contents and observe what happens

**Experiment A — Nginx config file:**

Edit the line:

```nginx
return 200 "mounted-file-updated\n";
```

in `file-case/default.conf`. Verify the file inside the container reflects the change:

```bash
docker compose exec file_case cat /etc/nginx/conf.d/default.conf
docker compose exec file_case nginx -t
docker compose exec file_case nginx -s reload
```

Then test:

```bash
curl --fail http://127.0.0.1:8081/
```

If you see `mounted-file-updated`, Nginx loaded the new config. If the content **inside the container is still the old version**, check whether your editor uses atomic replace; you may need to recreate the container to pick up the current mount source. **Do not** assume `docker compose restart` automatically rebinds a single-file bind.

**Experiment B — HTML directory:**

Edit `dir-case/site/index.html`, then access:

```bash
curl --fail http://127.0.0.1:8082/
```

Normally Nginx serves the updated HTML file without reloading configuration, though other apps may use caching or dev-server watchers. Add a file `dir-case/site/new.txt` and you will see it at `/usr/share/nginx/html/new.txt` inside the container via:

```bash
docker compose exec dir_case ls -l /usr/share/nginx/html
```

This is the practical difference: a directory bind allows newly added files in the host directory tree to appear at the target, whereas a file bind targets one specific object.

### 8.8. Safely test a missing-source error

**Do not intentionally alter sources of a running stack before finishing observations.** Construct a test YAML **mentally** or in a separate lab project:

```yaml
services:
  bad:
    image: nginx:alpine
    volumes:
      - ./missing/nginx.conf:/etc/nginx/conf.d/default.conf:ro
```

If `./missing/nginx.conf` does not exist yet, the source may be created as a **directory** in short syntax compatibility mode. Mounting a directory onto a file target will prevent the container from starting.

Explicit version:

```yaml
services:
  bad:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./missing/nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

With a nonexistent source, Compose/Engine fails immediately on the source path instead of silently creating a directory. That is the **expected** behavior to catch issues early.

### 8.9. Clean up the lab

```bash
docker compose down
```

This stops/removes the lab project's containers and networks. **Both host source paths are not deleted** by `down`; they remain ordinary host files/directories. The lab uses no named volumes, so `down -v` is unnecessary. Do not run host-file deletion commands during exercises without knowing what they contain.

## 9. Tricky scenarios: mismatched types, permissions, and file updates

### 9.1. File source with directory target

Example:

```yaml
volumes:
  - ./config/nginx.conf:/etc/nginx:ro
```

If `./config/nginx.conf` is a file while `/etc/nginx` is a directory, this is a **file-to-directory mismatch**; it typically errors on container creation. The right approach when replacing only the main config file is:

```yaml
volumes:
  - ./config/nginx.conf:/etc/nginx/nginx.conf:ro
```

Ensure the Nginx config is complete and valid before replacing the main file.

### 9.2. Directory source with file target

Example:

```yaml
volumes:
  - ./config:/etc/nginx/nginx.conf:ro
```

If `./config` is a directory while `/etc/nginx/nginx.conf` is a file in the image, this is a **directory-to-file mismatch**. Change the source to the specific file, or change the target to an appropriate directory if the goal truly is mounting the whole folder.

### 9.3. File exists yet Nginx cannot read it

Possible reasons:

- The host file lacks read permissions for the process/daemon.
- Docker Desktop has not shared the path per machine policy.
- SELinux/AppArmor/security policy blocks reading.
- The file is mounted, yet Nginx reports a syntax error.
- The file has line endings/encoding incompatible with the config parser.

How to handle: inspect `docker compose logs` and `docker compose exec ... nginx -t`, and cross-check the host path with `docker inspect .Mounts`. **Do not** switch to `privileged: true`, mount the entire host, or widen permissions arbitrarily to work around a broken config file.

### 9.4. File changes on host but container does not pick it up

Separate these checks:

1. **Did the file inside the container change?** Use `cat`/checksum on the container path (never do this on secret files if logs could be exposed).
2. **If the file changed**, does the app require reloading, process restart, or cache clearing?
3. **If the file did not change**, did the editor save via atomic rename? Is the single-file bind mount still pointing to the old object? Is the Docker daemon using a different host/context?
4. **If the service is recreated**, does the new container have the right files/volumes and permissions?

Do not equate "Docker sees the new file" with "the application has loaded the new file." Both conditions must be verified separately.

### 9.5. Mounting over an image directory prevents commands from running

If the host source directory is empty while the image target directory holds executables, configs, or dependencies, mounting onto that target **obscures all** of those files. The application may fail on startup with `file not found` or `permission denied`.

The usual fix is mounting onto a dedicated subdirectory for the data you actually want to replace, rather than mounting over the entire application root. When in doubt, run the image **without mounts** in a test project to compare against the bind-mounted service.

## 10. Workflow for choosing mounts in a multi-service project

Before writing any `volumes` line, answer these questions:

1. **Where is the data?** Is the source a file, directory, named volume, or temporary scratch data?
2. **Where does the app read/write?** Is the target file or directory confirmed by the image documentation?
3. **Does the data need write access?** If read-only suffices, mount `read_only: true`.
4. **Does the host path already exist?** If it must exist beforehand, use long syntax `create_host_path: false`.
5. **Does the mount obscure critical image files?** Especially when directory-binding `/app`, `/etc`, or `/usr/share/nginx/html`.
6. **Where does it run?** Docker Desktop, Linux Engine, WSL 2, CI, or remote daemon? Is the source available to the daemon?
7. **Are there secrets or persistent data?** Use Compose secrets/named volumes or appropriate systems instead of arbitrary bind mounts.
8. **How will you verify and roll back?** `docker compose config --quiet` → `up` in test env → `inspect`/test app → `down` on the right project.

A layout separating dev and persistent/secret data might look like:

```yaml
services:
  api:
    image: my-team/api:dev
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false

  database:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is an **illustrative configuration blueprint**, not a runnable stack out of the box: `my-team/api:dev` only works if that image exists, the secret file must be securely provisioned outside Git, and the API app must actually read `/app/src`. The key observation is that **dev source code uses a directory bind**, **the database uses a persistent named volume**, and **the password uses a secret** — three data types that should not be lumped into a single mount solution.

## 11. Quick troubleshooting

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| `not a directory` when mounting `default.conf` | Source file did not exist so Docker created a directory; or source/target types mismatch. | Check host source type, target, and use `create_host_path: false`. |
| Bind source exists in repo yet container reports missing | Relative path resolved elsewhere; remote Docker daemon cannot see file; file not shared. | `docker compose config`, `docker context show`, daemon permissions/paths. |
| Nginx reports missing `nginx.conf` after mounting `./config:/etc/nginx` | Directory bind obscured image config files. | Mount only the file to replace; compare against unmounted container. |
| Image's default `index.html` vanishes | Directory bind `./site:/usr/share/nginx/html` obscures image content. | Check `./site`; this may be the intended behavior. |
| Edited host file yet Nginx still serves old config | Forgot to reload Nginx or single-file bind still points to old inode after atomic replace. | Compare container file; `nginx -t`, controlled reload/recreate. |
| Added new file to host directory yet container doesn't see it | Wrong target/source, different context, overlapping mounts, or filesystem sync issue. | `docker inspect .Mounts`, `docker compose exec ... ls`. |
| Container files written unexpectedly onto host | Bind mount is writable; container writes directly to host source. | Use `:ro`/`read_only: true` if only reading is needed. |
| `permission denied` despite valid path | UID/GID, SELinux/host policy, Docker Desktop file sharing. | Check permissions and security policies; do not grant broad privileges carelessly. |
| `docker compose config --quiet` passes yet `up` fails on mount | Compose validation does not replace runtime filesystem/daemon checks. | Read Engine error, source type, path, and permissions. |
| Mount succeeds yet app writes disappear after recreate | Bind target isn't where data is written; app writes elsewhere; or using tmpfs. | Verify app write path, mount type, and actual data location. |
| Cannot mount laptop source on remote CI | Docker daemon host is the CI machine, not your laptop. | Use runner files, images, configs, or proper data distribution. |
| Mounting config exposes secret in logs | File holds token/password and debug commands print `cat`/`env`, or committed to Git. | Move secret to a secure mechanism, limit access, revoke leaked tokens. |

## 12. Self-assessment exercises

### Scenario 1 — Choosing bind mount type

You have `./nginx/default.conf` and want to replace just `/etc/nginx/conf.d/default.conf`, preserving other config files in the image.

**Suggested answer:**

```yaml
volumes:
  - type: bind
    source: ./nginx/default.conf
    target: /etc/nginx/conf.d/default.conf
    read_only: true
    bind:
      create_host_path: false
```

This is **file-to-file**, not mounting all of `/etc/nginx`.

### Scenario 2 — Container missing files after mount

A production image has `/app` containing executables and dependencies. A developer mounts `./src:/app`, and the container reports missing executables.

**Answer:** The directory bind obscured **the entire `/app` contents** of the image. If app structure allows, mount only `./src:/app/src`; or remove source bind mounts in production and run the built image directly.

### Scenario 3 — `not a directory` error

Compose declares `./config/server.conf:/etc/app/server.conf:ro`. Host path `./config/server.conf` does not exist yet.

**Answer:** With short syntax, Docker may mistakenly create a **directory** named `server.conf`. Mounting that directory onto a file target causes a runtime type mismatch error. Create the actual file first and use long syntax `bind.create_host_path: false` to fail early.

### Scenario 4 — A new file appears in the directory

A service mounts `./site:/usr/share/nginx/html:ro`, then the learner adds `./site/help.html`. Do you need a new mount entry for this file?

**Answer:** No. This is a **directory bind**; the new file sits inside the mounted source tree and normally appears in the container. The app may have its own cache handling, but Compose does not need per-file bind entries.

### Scenario 5 — Choosing tmpfs or bind mount?

A tool creates temporary files not needed across container recreates; another app must retain PostgreSQL data long-term; an Nginx instance needs a version-controlled config file.

**Answer:** Temporary files → **tmpfs** on supported environments; PostgreSQL → **named volume** at the image version's exact data dir; Nginx config → **single-file read-only bind** or suitable Compose config.

### Scenario 6 — Edited file, app does not pick it up

Host file `default.conf` changed, yet Nginx returns the old HTTP response.

**Answer:** First check whether `/etc/nginx/conf.d/default.conf` inside the container changed. If yes, check Nginx syntax and reload. If no, check the source path, editor atomic replace, or a different daemon; consider recreating the container to establish a fresh mount. Do not assume editing the host file automatically reloads Nginx.

### Completion checklist

- I can distinguish **file sources** from **directory sources**, and choose matching targets.
- I understand a **file bind** only obscures the target file, whereas a **directory bind** obscures the entire directory tree at the target.
- I know missing sources in short syntax can auto-create a directory, leading to `not a directory`.
- I use `read_only` when read-only access suffices and know `bind.create_host_path: false` prevents missing-source mistakes.
- I understand `docker compose config` only validates the model, while real mounts must be verified via the container and Docker Engine.
- I distinguish bind mounts from named volumes, tmpfs, and Compose configs/secrets by lifecycle and data sensitivity.
- I can run the Nginx lab, verify HTTP responses, cross-check `Mounts`, and explain when to reload versus recreate.

## References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — host source/container target concepts, obscuring contents, and permission/daemon considerations.
- [Docker Docs — Compose services, volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — short/long syntax, `type: bind`, `source`, `target`, `read_only`, `bind.create_host_path`.
- [Docker Docs — Bind mounts in Compose](https://docs.docker.com/compose/how-tos/mount-bind-mounts/) — using bind mounts in multi-container applications.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — when to use named volumes instead of host bind sources.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — temporary data that does not need to persist when a container ends.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/) and [secrets](https://docs.docker.com/reference/compose-file/secrets/) — approaches for delivering config files/secrets to services.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspecting resolved Compose configuration.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/) — inspecting actual container mounts.
