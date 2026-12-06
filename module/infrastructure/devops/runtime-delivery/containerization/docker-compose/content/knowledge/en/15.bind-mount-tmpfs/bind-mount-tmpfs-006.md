# Using Read-Only Mode for Data Containers Do Not Need to Modify in Docker Compose

A multi-container application often needs to **read** configuration files, public certificates, HTML templates, JSON files, or reference datasets without **modifying** them. If mounts allow writes by default, a software bug, startup script, or compromised process could accidentally overwrite those files on the host machine or inside a Docker volume. Docker Compose lets you enforce **read-only** permissions per mount, narrowing where container processes are allowed to write.

Conversely, many applications still require certain **temporary writable** paths for sockets, PID files, caches, or intermediate data. When making the entire container filesystem read-only, `tmpfs` can provide temporary write space that does not need to survive container recreation. The key is cleanly distinguishing **read-only mounts**, **read-only root filesystems**, and **writable tmpfs**, rather than treating all three as one mechanism.

This lesson belongs to the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Examples target reproducible development and integration-testing stacks: a service reading static resources from the host, a mount-verification service, healthchecks, networks, local ports, and considerations when combining persistent volumes or secrets.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why bind mounts are **writable by default** and when to add `:ro` or `read_only: true`.
2. Write both short and long Compose syntax for **read-only bind mounts** and **read-only named volumes**.
3. Distinguish `services.<name>.read_only: true` from `services.<name>.volumes[*].read_only: true`.
4. Use `tmpfs` to provide temporary write areas for applications with a read-only root filesystem, and understand lifecycle limits on that data.
5. Read mount inspection output, reproduce denied write attempts, and verify that the application can still read files.
6. Recognize security boundaries: read-only mounts **do not encrypt files**, **do not stop the host from editing files**, and **do not turn files into secrets**.
7. Select appropriate combinations of mounts, named volumes, tmpfs, networks, healthchecks, and secrets for development/CI environments.

## 2. What does read-only protect, and at what scope?

Suppose a service is configured as:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - "./config:/app/config:ro"
```

Inside the container, `/app/config` contains data from the host directory `./config`. The `:ro` suffix specifies that processes **cannot write through this mount**. They can still **read** files if file permissions allow.

Separate three scopes:

| Scope | Common configuration | Primary behavior |
| --- | --- | --- |
| **A specific mount** | `./config:/app/config:ro` or `volumes[*].read_only: true` | Blocks container processes from writing through **that mount** |
| **Container root filesystem** | `services.app.read_only: true` | Blocks writes to the container's root filesystem; separate mounts follow their own permissions |
| **Temporary tmpfs area** | `tmpfs: ["/tmp"]` | Provides an in-memory mount, usually **writable** and non-persistent across container removal/recreation |

**Key distinction:** `read_only: true` at the **service level** does not automatically make all volumes/bind mounts read-only. Conversely, `:ro` applies only to its target mount path; it **does not** make every other path in the container read-only.

### 2.1. Impact on source data

With bind mount `./config:/app/config:ro`:

- The container **reads** source files in `./config` when read permissions allow.
- Writes through `/app/config` from the container are rejected by the mount's read-only enforcement.
- Users or processes **on the host** with sufficient permissions can still modify files in `./config`.
- After the host modifies a file, programs in the container can see updated contents on re-read; **whether the app auto-reloads configuration** is a separate question.
- Host files remain when the container stops or is removed; `docker compose down` does not delete bind-mounted host directories.

With named volume `assets:/mnt/assets:ro`, the same holds **for the reading container's mount**. Another **container** can mount that exact same volume read-write if configured and permitted; `:ro` does not lock the volume globally everywhere.

### 2.2. "Read-only" does not mean secret or unconditionally immutable

Read-only primarily prevents write operations **through the mount inside the container**; it does not on its own provide:

- **Confidentiality:** files can still be read, sent over the network, or logged if the application/process has read access.
- **Immutability on the host:** authorized host users can still alter contents.
- **Protection from Docker administrators:** users with daemon/host privileges generally hold broader authority than a single container's mount.
- **Backup/restore:** a directory mounted read-only can still be deleted or corrupted at its storage source.
- **Secrets management:** passwords, private keys, and tokens require proper delivery channels, access controls, and rotation; `:ro` is only an additional control layer.

## 3. Short syntax with the `:ro` suffix

In `services.<service>.volumes`, short syntax for a bind mount:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./settings:/etc/myapp:ro"
```

Components of `"./settings:/etc/myapp:ro"`:

| Component | Meaning |
| --- | --- |
| `./settings` | **Source**: host directory, resolved relative to the Compose file directory in standard usage |
| `/etc/myapp` | **Target**: path where it appears inside the container |
| `ro` | **Mount option**: read-only |
| `rw` (when explicit) | Read-write, typically the default when `:ro` is omitted |

Short syntax for a read-only **named volume**:

```yaml
services:
  consumer:
    image: alpine:3.20
    volumes:
      - "reference_data:/mnt/reference:ro"

volumes:
  reference_data:
```

The visible differentiator is **source**:

- `./settings` or an absolute host path → **bind mount**.
- `reference_data` → **named volume** declared at top level.
- Writing only `/mnt/reference` without a source name → **anonymous volume**, not a "host path."

**Recommendation:** quote mount strings containing `:` for readability and to avoid YAML parsing surprises. Avoid confusing `:ro` with Unix `chmod 444`: one operates at the **mount** layer and the other at **file permissions**, and they are not equivalent in all situations.

### 3.1. When not to use `:ro`?

If the application genuinely needs to write to that path—for example, PostgreSQL updating `/var/lib/postgresql/data`—mounting it read-only breaks the database. Do not slap `:ro` onto every volume indiscriminately.

Typically use read-only for **inputs** and read-write for **state**:

```yaml
services:
  processor:
    image: example/processor:1.0
    volumes:
      - "./rules:/app/rules:ro"
      - "results:/app/results"

volumes:
  results:
```

This example **illustrates data separation**; `example/processor:1.0` is not a guaranteed public image. `rules` are provided read-only; outputs are written to named volume `results`.

## 4. Long syntax: `read_only` and `bind` options

Long syntax is clearer when configurations must be maintained by a team or when you want to avoid accidentally creating host paths:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./settings
        target: /etc/myapp
        read_only: true
        bind:
          create_host_path: false
```

Meaning:

| Field | Role |
| --- | --- |
| `type: bind` | Selects mounting from a **host path** |
| `source: ./settings` | Source directory/file |
| `target: /etc/myapp` | Path inside the container |
| `read_only: true` | Read-only mode for **this mount** |
| `bind.create_host_path: false` | Instructs Compose **not to auto-create the source path** just because it does not exist yet |

`create_host_path: false` is helpful for input configurations. With short syntax, Compose maintains legacy compatibility that can **auto-create a host directory** if the path is missing. That easily causes an application to start with an empty directory instead of failing clearly over a missing config file.

**Limitation:** enforcement may differ on older Compose versions; use a compatible Docker Compose plugin and check `docker compose config`. In production/CI, deployment workflows should still **verify beforehand that source files/directories exist**.

### 4.1. Long syntax for a read-only named volume

```yaml
services:
  reader:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: volume
        source: assets
        target: /mnt/assets
        read_only: true

volumes:
  assets:
```

This declaration matches `assets:/mnt/assets:ro` in intent. The mount still pulls data from Docker volume `assets`, yet **the `reader` container** cannot write through that mount.

Easy oversight: an empty named volume **does not magically contain reference data** just because you mounted it read-only. You need a prior mechanism to populate data—such as a prep job, provisioning step, or image/mount with controlled initialization. Do not expect a "read-only reader" to generate initial data.

### 4.2. One volume, two mount modes across two services

```yaml
services:
  generator:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/output

  reader:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/input:ro

volumes:
  shared_data:
```

- `generator` can write outputs to `/output` (if file permissions permit).
- `reader` can read outputs at `/input` without writing through this mount.
- `:ro` is **an attribute of reader's mount**, not a global lock on `shared_data`.
- Both services still need write/read coordination: `reader` might observe partially written files depending on how the writer writes. Read-only **does not automatically provide consistent snapshots**.

When integration tests require immutable outputs, consider producing versioned artifacts and pointing the reader only to completed outputs rather than reading concurrently modified files.

## 5. Service-level `read_only`: locking the container's root filesystem

Beyond individual mount attributes, Compose supports a **service-level** option:

```yaml
services:
  tool:
    image: alpine:3.20
    read_only: true
    command: ["sh", "-c", "while true; do sleep 3600; done"]
```

`read_only: true` here instructs Docker to create the container with a **read-only root filesystem**. Writes to paths on the container's root filesystem will be denied.

This is useful when a program only needs to execute code and read data without modifying the image layer. It also helps expose unexpected write paths during testing.

**Keep the two levels of `read_only` distinct:**

```yaml
services:
  tool:
    image: alpine:3.20
    read_only: true
    volumes:
      - "./input:/app/input:ro"
      - "state:/app/state"
    tmpfs:
      - /tmp
    command: ["sh", "-c", "while true; do sleep 3600; done"]

volumes:
  state:
```

This snippet configures:

- Container root filesystem: **read-only**.
- Bind mount `/app/input`: **read-only**.
- Named volume `/app/state`: **still writable** subject to mount and file permissions.
- Tmpfs `/tmp`: **temporarily writable** for processes.

Therefore, to protect specific files, inspect **that exact mount** rather than inferring protection from a read-only flag elsewhere.

### 5.1. Why can a read-only root filesystem break applications?

Not every image runs out of the box with `read_only: true`. Processes commonly need to write to:

- `/tmp` for temporary files.
- `/run` or equivalent paths for Unix sockets/PID files.
- Package caches, framework caches, or session files.
- `/var/log` if the app writes log files instead of stdout/stderr.
- Upload directories, report generation folders, or embedded databases inside the container.

Enabling `read_only: true` without providing required write paths can trigger `Read-only file system`, crash-loops, or failed healthchecks. **Do not fix this by immediately turning off all read-only settings**; first identify which paths genuinely need write access and supply narrowly scoped mounts.

For container logs, prefer writing to **stdout/stderr** if supported by the app so `docker compose logs` collects logs without writing files into the image layer. Never print secrets, tokens, or credentials into logs.

## 6. `tmpfs`: intentional scratch space, not persistent data

`tmpfs` is a temporary filesystem in the Docker host's memory (on Docker Desktop, inside the Linux VM Docker uses). Unlike bind mounts and named volumes, its purpose is **data that does not need to survive container removal or recreation**.

Simple Compose configuration:

```yaml
services:
  worker:
    image: alpine:3.20
    read_only: true
    tmpfs:
      - /tmp
    command: ["sh", "-c", "while true; do sleep 3600; done"]
```

In this example:

- `/tmp` is a **temporarily writable** mount.
- Other paths on the read-only root filesystem remain restricted by `read_only: true`.
- Data in `/tmp` **is not persistent storage**; when the container is removed/recreated, temporary contents are not restored like a named volume.
- Tmpfs consumes memory resources and under some conditions can interact with swap/host memory management. Do not treat tmpfs as an inaccessible vault for secrets.

### 6.1. `tmpfs` is not an alternative to `:ro`

Do not assume mounting `tmpfs: /tmp` "makes all data secure because it's in RAM." Tmpfs is normally **writable** and meant for scratch space. By contrast, `:ro` **forbids writes through the mount** and fits reference inputs.

| What you need | Typical suitable configuration | Why |
| --- | --- | --- |
| Read config files from host without container edits | Bind mount `:ro` | Source already exists; no write access needed |
| Share artifacts to a read-only consumer service | Named volume mounted `:ro` on reader | Reader cannot alter artifacts through its mount |
| Run app while blocking writes to image filesystem | Service-level `read_only: true` | Blocks writes to root filesystem |
| App still needs temporary files | `tmpfs: ["/tmp"]` | Creates dedicated, non-persistent writable area |
| PostgreSQL needing data across runs | **Writable** named volume | Data directory requires persistence and updates |
| Tokens and private keys passed to container | Compose secrets/secret manager + permissions | Sensitive data needs dedicated management, not just read-only mounts |

### 6.2. Watch your paths

Never mount tmpfs over a directory containing data you need to keep. The new mount can **obscure** pre-existing files at that path inside the container. If the app expects `/tmp/my.conf` from the image yet you mount tmpfs onto `/tmp`, that file will no longer be visible at the old path.

In real systems, inspect which write paths an image uses before adding tmpfs. Also cap tmpfs size according to resources and needs using options supported by your Docker/Compose version, preventing runaway temp writes from exhausting memory.

## 7. Hands-on lab: web reading host data read-only, inspector with writable tmpfs

This lab uses **two services**:

- `web`: Nginx reading HTML pages from `./site` via a **read-only long-syntax bind mount**. Nginx cannot modify site contents through the mount.
- `inspector`: Alpine using **short-syntax `:ro`** to read the same directory at `/mnt/site`; its entire root filesystem is read-only, yet it has **tmpfs `/tmp`** for creating temporary files.
- Compose's default network enables service-name resolution; `web` publishes only on host loopback. A healthcheck verifies Nginx before `inspector` starts.

### 7.1. Prepare the directory and data files

Create the layout:

```text
readonly-mount-lab/
├── compose.yaml
└── site/
    └── index.html
```

**`site/index.html`** (dummy data, no secrets):

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Read-only Compose lab</title>
</head>
<body>
  <h1>Read-only site v1</h1>
</body>
</html>
```

Save the file before running Compose. The bind mount source must be an **existing `site` directory**. Creating and editing this file is performed **on the host** by the operator, not inside the container.

### 7.2. Complete `compose.yaml`

```yaml
name: readonly-mount-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - "./site:/mnt/site:ro"
    depends_on:
      web:
        condition: service_healthy
```

**Why does this intentional lab setup work?**

1. `web` mounts `./site` onto the Nginx image's static content directory.
2. `read_only: true` **inside `web`'s `volumes` entry** locks only `/usr/share/nginx/html`; `web`'s root filesystem remains default because Nginx may need other write paths.
3. `inspector` has `read_only: true` **at the service level**, making `inspector`'s root filesystem unwritable.
4. `./site:/mnt/site:ro` separately locks the source mount in `inspector`.
5. `tmpfs: ["/tmp"]` gives `inspector` a temporary write area to test.
6. `depends_on` waits for `web` to become healthy; it **does not grant file permissions** and does not alter read-only options.
7. Both services share the project's default network; `inspector` can call `http://web:80/` by service name without needing host port `8080`.

This file needs no top-level `volumes:` key because the lab defines no named volumes; both `site` mounts are bind mounts.

### 7.3. Validate configuration and start the stack

Inside `readonly-mount-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Observe `web` healthy and `inspector` running. If host port `8080` is already in use, change the **host port** under `ports`, such as `"127.0.0.1:8081:80"`, keeping target `80`.

Verify from the **host machine**:

```bash
curl -fsS http://127.0.0.1:8080/
```

In PowerShell where `curl` is an alias, use `curl.exe -fsS http://127.0.0.1:8080/`. Adjust the URL if you changed the host port. The HTML output will include `Read-only site v1`.

Verify from the **inspector container**:

```bash
docker compose exec inspector wget -q -O - http://web:80/
```

Even without `ports` on `inspector`, it reaches Nginx because both share a network and Nginx listens on **container port `80`**.

### 7.4. Test reading and attempting to write to read-only bind mounts

Read a file:

```bash
docker compose exec inspector cat /mnt/site/index.html
```

This succeeds if file permissions permit reading. Next, **intentionally attempt a write expected to fail**:

```bash
docker compose exec inspector sh -c 'echo should-fail > /mnt/site/created-from-container.txt'
```

The expected result is a non-zero exit code, typically with `Read-only file system`. This proves the container **cannot write through the bind mount**. If automating this exercise, record this as an **expected failure**—do not "fix" it by removing `:ro`.

Test directly on `web` (which typically runs with broad container user privileges in the lab):

```bash
docker compose exec web sh -c 'echo should-fail > /usr/share/nginx/html/another.txt'
```

This also fails because **`/usr/share/nginx/html` is mounted read-only**. Running as root inside the container **does not bypass a kernel read-only mount**.

### 7.5. Read-only root filesystem, yet tmpfs is writable

Try writing to a path outside tmpfs or separate volumes:

```bash
docker compose exec inspector sh -c 'echo should-fail > /etc/not-allowed.txt'
```

Expected failure due to service-level `read_only: true`.

Now write to `/tmp`:

```bash
docker compose exec inspector sh -c 'printf "temporary-data\n" > /tmp/probe.txt && cat /tmp/probe.txt'
```

Expected output:

```text
temporary-data
```

Because `/tmp` is a separate tmpfs mount, the process can write there despite the underlying read-only root filesystem.

Now **recreate** the `inspector` container:

```bash
docker compose up -d --force-recreate inspector
docker compose exec inspector sh -c 'if test -f /tmp/probe.txt; then echo "unexpected-old-tmpfs-data"; else echo "tmpfs-starts-fresh"; fi'
```

Expected output:

```text
tmpfs-starts-fresh
```

This demonstrates tmpfs **is not for persisting data across container removal and recreation**. If an app needs persistent data, use a named volume or appropriate storage.

### 7.6. Host can still update data even though containers are read-only

On the **host machine**, open `site/index.html` in an editor and change:

```html
<h1>Read-only site v1</h1>
```

to:

```html
<h1>Read-only site v2</h1>
```

Save the file **on the host**, not inside the container. Then check again:

```bash
curl -fsS http://127.0.0.1:8080/
docker compose exec inspector cat /mnt/site/index.html
```

Results typically display `Read-only site v2` because the bind mount points to host data. If a browser still shows old content, rule out browser/proxy caching and check the file directly from `inspector`.

**Key takeaway:** `:ro` blocks containers from writing **to the source through the mount**, yet does not stop the host from editing files. Applications that read config only at startup may require a reload/restart to pick up new values; that is application behavior, not Compose auto-reloading.

### 7.7. Inspect mount attributes with `docker inspect`

Get container IDs from Compose:

```bash
docker compose ps -q web
docker compose ps -q inspector
```

Copy real IDs into the placeholders below; **do not type literal angle brackets**:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{range .Mounts}}{{println .Type .Destination .RW}}{{end}}'
docker inspect <INSPECTOR_CONTAINER_ID> --format '{{range .Mounts}}{{println .Type .Destination .RW}}{{end}}'
docker inspect <INSPECTOR_CONTAINER_ID> --format '{{.HostConfig.ReadonlyRootfs}}'
```

You should see lines equivalent to:

```text
bind /usr/share/nginx/html false
bind /mnt/site false
true
```

This is **illustrative output**, not three consecutive lines from a single command. `.RW = false` shows the mount denies writes; `.HostConfig.ReadonlyRootfs = true` shows `inspector`'s root filesystem is read-only.

Do not inspect only one field and assume all data is protected. Each mount has its own permissions, and tmpfs contents are writable as configured. In environments with real secrets, avoid posting full `docker inspect` output to public logs because container metadata can contain sensitive paths, environment variables, or configuration details.

### 7.8. Clean up the lab

```bash
docker compose down
```

Host directory `site` and `index.html` **still exist**. The lab uses no named volumes, and the removed container's tmpfs was never a backup location.

In real stacks with databases and named volumes, **do not run `docker compose down -v` just to "reset mount permissions"**: `-v` can delete the project's persistent data.

## 8. Using read-only in practical scenarios

### 8.1. Mounting service configuration from the host

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./config:/etc/app:ro"
```

This is an illustrative example; `example/app:1.0` is not a verified registry image. If the app only reads `/etc/app/settings.yaml` on startup, read-only prevents it from writing back into `./config`.

Note: if the app needs to modify config files, a cleaner design usually separates **input config** from **runtime-generated state**, rather than enabling `rw` on the whole config directory.

### 8.2. Static assets for Nginx or a reverse proxy

Nginx serving only HTML/CSS/JS can receive a read-only static assets bind mount:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./public:/usr/share/nginx/html:ro"
```

If assets must match a release deterministically, consider **packaging them into a versioned image** instead of bind-mounting a mutable host directory. A read-only mount **does not guarantee identical content across hosts**: two machines with different `./public` contents will serve different results from an identical `compose.yaml`.

### 8.3. Service reading exported data from a named volume

A report-generating job writes to named volume `reports`; another web service only reads reports:

```yaml
services:
  reporter:
    image: example/reporter:1.0
    volumes:
      - reports:/out

  viewer:
    image: example/viewer:1.0
    volumes:
      - reports:/srv/reports:ro

volumes:
  reports:
```

The `example/...` images illustrate intent only. In integration tests, you can wait for the writer job to complete before `viewer` starts, though **startup ordering does not replace data synchronization** if `reporter` writes continuously.

### 8.4. Databases, tmpfs, and durable data

Never mount a PostgreSQL data directory read-only if the database must update data. Choose a named volume with proper write access:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: only-for-local-training
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

The password in the example is a dummy training value; **never hard-code real passwords** in Compose. In operations, move credentials to Compose secrets/secret managers and configure proper healthchecks.

Some DB workloads may use tmpfs for intermediate data, yet **never** put durable data directories on tmpfs unless intentionally creating a disposable test environment where data loss across the container lifecycle is acceptable.

### 8.5. Reading secrets with narrow privileges

For credentials, a read-only mount reduces the risk of the container altering the file, yet still **does not block reading/exfiltrating**. If tokens/passwords must come from files, consider:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

This is a short example of **file-based secret declaration**, not a runnable lab because the app image is hypothetical and no real secret file exists. The application must be designed to read a path like `/run/secrets/app_token`. Control host file permissions, never commit secret files to Git, never print secrets to logs, and maintain revocation/rotation procedures. In local Compose, file-based secrets still rely on host mounts/permissions and do not constitute absolute security against Docker administrators.

## 9. Choosing by purpose: decision table

| Data type / need | Configuration to consider | Avoid |
| --- | --- | --- |
| Fixed YAML/JSON config file on host | Bind mount `:ro` or long `read_only: true` | Default `rw` bind when app needs no writes |
| Static HTML, templates, assets | Bind `:ro` or bake into image | Allowing web server arbitrary writes to source |
| Artifacts generated by one job for another service | Writer mounts named volume rw; reader mounts `:ro` | Assuming `:ro` stops other writers from editing |
| App not needing writes to image filesystem | Service-level `read_only: true` | Leaving root filesystem broadly writable by habit |
| Scratch files for a read-only-rootfs app | Tmpfs `/tmp` (with size limit where appropriate) | Named volume when only disposable temp data is needed |
| PostgreSQL/Redis needing durable storage | **Writable** named volume with proper backups | Mounting data directory `:ro` or accidentally using tmpfs |
| Tokens and private keys | Secrets manager/Compose secrets, access control/rotation | Treating `:ro` as a complete secrets management solution |
| Source code needing hot reload on host | Bind mount; choose `:ro` if app only reads source | Unnecessary `rw` on code the container should not edit |
| Integration CI needing immutable job input configs | Versioned image or bind `:ro` to deterministic test data | Using uncontrolled mutable host directories and expecting reproducible results |

**Advice:** apply the **least-write-privilege** principle. Start with read-only mounts whenever data is input-only; switch to writable only when you can clearly explain who writes, what is written, the lifecycle, and whether data must survive later.

## 10. Common errors and troubleshooting

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `Read-only file system` when app writes config | Path is mounted `:ro`, yet app tries to write there | Separate output/state onto a writable mount; do not drop `:ro` if it is input data |
| Nginx crashes after adding service-level `read_only: true` | Nginx needs to write cache/PID/sockets to rootfs | Identify write paths and grant dedicated tmpfs/volumes; or only set site bind `:ro` |
| Host file invisible inside container | Wrong source path or directory doesn't exist | Check `compose.yaml` location, relative paths, `config`, and bind mount; use `create_host_path: false` to catch missing sources |
| Config file turns into empty directory | Short bind can auto-create a directory host path when missing | Create the right file/dir beforehand; use long syntax and `bind.create_host_path: false` |
| Source file updated on host yet app reads stale values | App reads config only at startup or caches it | Reload/restart app per its docs; verify mounted file |
| Container cannot write `/tmp` with readonly rootfs | Forgot tmpfs or incompatible permissions/mode | Add tmpfs `/tmp` and check permissions and resource limits |
| Mount is `:ro` yet app can still modify other data | Other mounts/paths remain `rw` | Check **each mount** and rootfs; narrow writable paths |
| Container reads secret despite `:ro` file | Read-only blocks writes, not reads | Restrict which services receive access, use secret stores, do not log, limit egress |
| Tests pass on machine A yet fail permissions on machine B | Host filesystem permissions, UID/GID, or platform differ | Check proper read/write permissions; avoid careless `chmod 777` |
| Tmpfs vanishes after recreate | Temporary data is not meant to persist | Move data needing retention to a named volume |
| Added `:ro` volume expecting app to initialize files on first run | No write permissions on that mount | Pre-populate via a writer/provisioning job, then mount read-only for readers |
| HTTP from host fails while app is running | Unrelated to `:ro`: likely wrong port, network, or healthcheck | Use `docker compose ps`, `logs`, and check ports and service names |
| Docker Compose reports invalid mount config | Wrong YAML indentation or missing `type/source/target` fields | Run `docker compose config --quiet`; compare short/long syntax |
| Adding `read_only: true` stops DB from starting | DB data directory requires write access | Keep data named volume **writable**; protect separate inputs with `:ro` |
| Files in image "vanish" after mounting | Mount obscures previous contents at target path | Check source/target; avoid accidentally mounting over mandatory image paths |

### 10.1. Layered troubleshooting steps

1. **Compose configuration:** run `docker compose config --quiet`; in environments without real secrets, inspect `docker compose config` to verify `volumes`, `read_only`, and `tmpfs`.
2. **State:** `docker compose ps -a` to check whether services are running or exited.
3. **Logs:** `docker compose logs --tail=50 SERVICE` for `Read-only file system`, `Permission denied`, or startup errors.
4. **Actual mounts:** run `docker inspect` on the exact container, checking `.Mounts[*].RW` and `.HostConfig.ReadonlyRootfs`.
5. **Behavior probe:** read an input file, try writing **a non-sensitive test file** at the chosen target, and check the exit code.
6. **Application:** if mount permissions match yet the app fails, verify file paths, user UID/GID, config syntax, and reload behavior.
7. **Security:** audit which secrets the container can read, whether bind paths are overly broad, and what privileges Docker host users hold.

**Be careful with debug commands:** `docker compose config` and `docker inspect` can reveal sensitive paths and environment variables. Do not paste full production outputs into issues, public chats, or CI logs.

## 11. Deployment considerations across environments

### 11.1. Host paths and reproducibility

Bind mounts depend on actual data on the **host running the Docker daemon**. If laptop A has a different `./site/index.html` from laptop B, two containers will serve different content despite identical images and `compose.yaml`.

For reproducible tests:

- Version-control required **non-sensitive test data** or bake it into the image.
- Use long syntax `create_host_path: false` to fail on missing source directories rather than silently creating empty ones.
- Use `:ro` to stop containers from modifying input fixtures and affecting subsequent test runs.
- Keep input directories, output directories, and secret locations strictly separated.
- Verify relative paths against the Compose file location and how CI invokes `-f`/project directory.

On Docker Desktop, mounts traverse a VM/platform folder-sharing layer; performance and permissions can differ from native Linux. Do not extrapolate solely from Linux examples that UID/GID and filesystem behavior match across every OS.

### 11.2. Interaction with healthchecks and dependencies

A service can use `depends_on: condition: service_healthy` to wait for another app to be ready, yet that relationship **does not fix** mount permissions. If a program fails due to missing write permissions, its healthcheck can also fail continuously.

Never put tokens/passwords into healthcheck commands or logs while debugging mount permissions. To verify a program loaded a config file, check a status endpoint or non-sensitive behavior rather than printing secret file contents.

### 11.3. When is more than read-only mounts needed?

An application genuinely requiring **strictly immutable filesystems, sandboxing, or strong isolation** needs additional controls beyond `:ro`: unprivileged container users, dropping unnecessary capabilities, never mounting the Docker socket, network/egress restrictions, appropriate AppArmor/SELinux/seccomp profiles, proper secrets management, and host/daemon access controls. Read-only mounts are one piece of **least privilege**, not the sole security boundary.

## 12. Self-check questions

**Question 1.** Who does `./config:/etc/app:ro` prevent from writing to the config directory?

**Answer:** It prevents processes inside the container from writing **through the `/etc/app` mount**. Authorized users on the host can still edit `./config`; it also does not prevent the app from writing to another writable path.

**Question 2.** Write the long syntax equivalent of `"./site:/usr/share/nginx/html:ro"`.

**Answer:**

```yaml
volumes:
  - type: bind
    source: ./site
    target: /usr/share/nginx/html
    read_only: true
```

You can add `bind.create_host_path: false` to prevent Compose from mistakenly creating the source path if missing.

**Question 3.** Does service-level `read_only: true` automatically convert named volume `data:/data` to read-only?

**Answer:** No. It makes the container's root filesystem read-only; write permissions for individual volumes/mounts are configured separately. To restrict `/data`, add `:ro` or `volumes[*].read_only: true`.

**Question 4.** Why can an app with a read-only rootfs still create `/tmp/file.txt` when `tmpfs: ["/tmp"]` is configured?

**Answer:** Because `/tmp` is a separate writable tmpfs mount, outside the underlying read-only rootfs layer. This data is temporary and not meant for persistent storage.

**Question 5.** Should you mount `pgdata:/var/lib/postgresql/data:ro` for a live PostgreSQL instance?

**Answer:** No. PostgreSQL must write data, WAL, and metadata inside its data directory. Use a writable named volume for data; apply read-only to separate input files that genuinely need no edits.

**Question 6.** If service `writer` mounts named volume `shared:/output` read-write while `reader` mounts `shared:/input:ro`, can `writer` still write?

**Answer:** Yes, if file permissions allow. `:ro` restricts only `reader`'s mount, not the Docker volume globally.

**Question 7.** Host file `./config/settings.yaml` is edited from an editor while the container runs with `:ro`. Can the container see the updated version?

**Answer:** Potentially yes, because read-only restricts **container writes to the source**, not host edits to the source. Whether the program re-reads or caches contents depends on the application's reload mechanism.

**Question 8.** Why use `bind.create_host_path: false` for a mandatory configuration directory?

**Answer:** So a missing source path becomes a detectable error rather than Compose inadvertently creating an empty directory (legacy behavior common with short syntax), leading to an app running without config.

**Question 9.** Can `tmpfs` be used to permanently store reports generated after each CI run?

**Answer:** No. Tmpfs is temporary data tied to the container lifecycle. Export artifacts to persistent storage or an appropriate named volume/host storage as required.

**Question 10.** Why cannot `:ro` on a token file be treated as complete token protection?

**Answer:** Because a process permitted to read can still transmit or print the token externally; users with host/daemon privileges can also access the data. Secrets management, access control, and log/network controls are required.

## 13. Key takeaways

- **Whenever a container only needs to read, mount input data read-only.** Use `:ro` in short syntax; use `read_only: true` **on the mount entry** in long syntax.
- **Read-only has multiple scopes.** `services.app.read_only: true` sets the root filesystem to read-only without automatically locking other mounts.
- **Tmpfs is for temporary writes**, not creating persistent data. It is particularly useful when a read-only-rootfs app still needs `/tmp`.
- **Bind mounts point to host data.** `:ro` stops the container from writing via the mount, yet the host can still update files; manage data reproducibility carefully.
- **Named volumes can grant different permissions per service.** A writer can write while a reader uses `:ro` for read-only access.
- **Persistent data differs from input data and temporary data.** Databases need writable named volumes and backups; read-only configs, tmpfs scratch space, and secrets each have distinct delivery mechanisms.
- **Verify via behavior and metadata:** `config`, `ps`, `logs`, `docker inspect ... .RW`, and `ReadonlyRootfs`; do not infer from a running service that all mount permissions are right.
- **Read-only is a write-reduction layer, not complete security.** Never use it as a substitute for authentication, secrets managers, host permissions, or egress controls.

### Official documentation for further reading

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Compose services: read_only](https://docs.docker.com/reference/compose-file/services/#read_only)
- [Docker Docs — Compose services: tmpfs](https://docs.docker.com/reference/compose-file/services/#tmpfs)
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

By clearly separating **read-only data**, **persistent writable state**, and **temporary scratch areas**, you can grant exact permissions to each Docker Compose service, lower the risk of containers corrupting source data, and maintain smooth execution, testing, and troubleshooting.
