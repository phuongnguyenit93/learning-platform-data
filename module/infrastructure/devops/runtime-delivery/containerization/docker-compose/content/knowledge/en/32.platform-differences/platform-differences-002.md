# Handling Paths, Separators, and Shell Syntax Across Operating Systems

## Lesson Objectives

After this lesson, you will be able to:

- Clearly distinguish **paths on the machine running Docker CLI**, **paths on the host running Docker Engine**, **paths inside the container**, and **relative paths when Compose processes YAML files**.
- Write bind mount, build context, Dockerfile, `env_file`, `configs`, and `secrets` configurations that depend minimally on Linux, macOS, Windows PowerShell, `cmd.exe`, Git Bash, or WSL 2.
- Avoid pitfalls with `/`, `\`, `:` in Windows drive letters, spaces in paths, `#`, YAML quotes, and `source:target[:mode]` syntax.
- Understand that relative paths across multiple `-f` Compose files resolve against the **base Compose file**, not by default against the override file's directory.
- Use the proper list separator in `COMPOSE_FILE`: typically `:` on Linux/macOS and `;` on Windows; know `COMPOSE_PATH_SEPARATOR` and why passing `-f` multiple times is usually clearer.
- Distinguish the **host shell** where commands are typed from the **shell inside the container**, as well as Bash, PowerShell 5.1/7, `cmd.exe`, and Git Bash/MSYS2.
- Understand differences in environment variables, quoting, line continuation characters, capturing exit codes, and output redirection across shells; never copy Bash syntax verbatim into PowerShell or vice versa.
- Use Compose interpolation `${VAR}`, defaults `${VAR:-value}`, and `$$` escaping when you want the in-container shell to expand variables rather than Compose substituting them on the host.
- Recognize errors caused by CRLF line endings, UTF-8 BOM, executable bits, case-sensitive filenames, bind mount permissions, and WSL 2/Docker Desktop file sharing.
- Practice a **portable** Docker Compose stack using `alpine:3.20`, a relative-path bind mount, and a named volume; test it on Bash, PowerShell, or cmd without modifying YAML.
- Diagnose wrong mounts, wrong base paths, empty interpolated variables, container shell commands not running, wrong CI exit codes, and remote Docker daemons.

This lesson belongs to the **Platform Differences** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; reproducing development or integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents. The scope of this lesson is **Linux container applications with Docker Compose V2** controlled from multiple operating systems and shells. Windows containers have their own filesystem/shell/volume rules and are mentioned for contrast; do not apply Linux commands by default to Windows containers.

**Principle:** A string like `./data` or `$HOME` does not mean the same thing at every **processing layer**. Ask *who is interpreting this string, on which machine, before or after container creation?*

## 1. Four Layers of Path and Command Processing

A Compose workflow involves at least four environments:

```text
[1] Host shell (Bash / zsh / PowerShell / cmd / Git Bash)
     |
     |  Parse quotes, expand host env, line continuations, and arguments
     v
[2] Docker Compose CLI
     |
     |  Read -f, .env, interpolate ${...}, resolve relative paths,
     |  build service configs, bind mounts, networks, volumes
     v
[3] Docker Engine daemon / Docker Desktop VM / remote host
     |
     |  Mount host paths, manage named volumes, create containers
     v
[4] Container OS + process/shell
     |
     |  Linux: /bin/sh, /bin/bash if image includes it; Windows container:
     |  cmd or PowerShell depending on image/entrypoint
     v
Application running in container, reading /data or /app/config
```

When seeing a `no such file or directory` error, the first question is not "Is Linux or Windows wrong?" but:

1. Did the error occur **before Compose created the container** (shell quoting, `-f` file not found)?
2. Did Compose read the file fine, yet the **bind source on the Docker daemon host** does not exist?
3. Did the container start, yet the **file at the container path** does not exist or was masked by a mount?
4. Does the container have the file, yet the **shell interpreter** cannot parse the syntax or the file lacks execute permission?

### 1.1. Comparison Table of Path Types

| Context | Example | Who interprets it? | Notes |
| --- | --- | --- | --- |
| Linux host path | `/home/dev/app/data` | Linux shell/Engine if daemon is local. | `/` separator, case-sensitive on typical filesystems. |
| macOS host path | `/Users/dev/app/data` | macOS shell; Docker Desktop manages sharing into the VM. | macOS host is not the Linux container filesystem; file sharing/permissions may differ. |
| Windows host path | `C:\Users\dev\app\data` | PowerShell/cmd, Windows Compose CLI, Desktop backend. | Has **drive colon**, backslashes, and spaces; easily confused with mount short syntax. |
| WSL Linux path | `/home/dev/app/data` | Linux CLI inside WSL distro; backend/volume sharing depends on config. | Not `C:\...`; Docker Desktop WSL integration differs from Docker VMM. |
| Windows drive in WSL | `/mnt/c/Users/dev/app` | WSL Linux; accesses mounted Windows filesystem. | Bind mounts can be slower than Linux ext4; file watchers/permissions differ. |
| Relative bind mount | `./data` | Compose resolves per appropriate base/project directory. | **Not** a container path; depends on Compose file location and CLI flags. |
| Named volume | `db_data` | Docker Engine creates/manages storage. | Not a `./db_data` directory on the host. |
| Linux container path | `/var/lib/postgresql/data` | Linux container runtime/app. | Do not use `C:\...` as a target inside a Linux container. |
| Windows container path | `C:\app\data` | Windows container. | Do not apply Linux image/mount target configurations verbatim. |

### 1.2. Bind Mount Diagram

```text
Dev machine (Windows/macOS/Linux)       Docker daemon host / VM
            |                                     |
  docker compose -f compose.yaml                  |
            |                                     |
  source: ./data --------------------------------> | host source understood by daemon
                                                  |
                                                  +-- bind mount -->
                                                       Linux container /app/data
```

The `target: /app/data` field is always a **path inside the Linux container** in this example, regardless of whether `docker compose` is called from Windows or Linux. If the Docker CLI connects to a **remote daemon**, the bind source must be accessible on the **Docker daemon machine**; `./data` is not automatically uploaded from the laptop.

## 2. Host Paths Differ from Container Paths

### 2.1. Bind Mounts, Named Volumes, and Application Directories

Side by side:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      # Directory on the Docker host/Desktop shared filesystem:
      - type: bind
        source: ./source
        target: /app/source
        read_only: true
        bind:
          create_host_path: false

      # Storage managed by Docker Engine:
      - type: volume
        source: app_data
        target: /app/data

volumes:
  app_data:
```

- `./source` is a **relative bind path**; Compose locates the source per project/base file rules.
- `/app/source` and `/app/data` are **container paths**; they do not turn into `C:\app\...` when running Docker Desktop with Linux containers.
- `app_data` is a logical **named volume**, not `./app_data` or `C:\app_data`.
- `create_host_path: false` makes Compose fail if the bind source is missing, avoiding auto-creating a misnamed directory.
- `read_only: true` prevents the container from writing back to the host source directory.
- The source file/folder must already exist with the **matching type** (file or directory) when using `create_host_path: false`.

### 2.2. Why Use Relative Paths with Forward Slashes `/`?

When a repository is cloned to different locations:

```text
Linux:   /home/alice/repos/demo/compose.yaml
macOS:   /Users/alice/dev/demo/compose.yaml
Windows: C:\Users\Alice\Projects\demo\compose.yaml
WSL:     /home/alice/demo/compose.yaml
```

A line `source: ./source` can be resolved appropriately by Compose per platform and base Compose file directory. You do not need to hardcode another developer's drive letter or home directory in the repo.

However, **portable syntax does not mean portable file permissions/performance**: on Windows NTFS, Docker Desktop, and WSL, mode bits/file watchers can behave differently from native Linux. Always verify empirically on the target environment.

### 2.3. How to Distinguish Two Easily Confused Strings

```yaml
volumes:
  # Named volume:
  - app_data:/data

  # Relative bind mount:
  - ./app_data:/data
```

These two lines **cannot be used at the same time for the same mount target** in normal usage; they are placed here for comparison. Just adding `./` changes the source type. When learners see `./app_data` empty on the host while the container has files in `/data`, they should check whether Docker mounted a **named volume or a bind mount** via `docker inspect .Mounts` instead of assuming data was lost.

### 2.4. The Docker Host Is Not Necessarily the Machine Running the Command

```bash
docker context show
docker info
```

If the context points to a remote Docker Engine, a relative host bind mount may fail because the CLI machine's path does not exist on the remote host. `docker compose config` can display the resolved source path yet **does not guarantee the remote daemon has that file**.

With a remote daemon, use container images containing the required source/config, named volumes backed by a managed volume driver, or sync/create files on the remote host through a controlled deployment process. Do not expose the Docker socket or share sensitive filesystems just for a "quick fix" to a bind mount.

## 3. YAML, Quotes, and Paths Containing Spaces

### 3.1. Why Long Syntax Is Clearer Than Short Syntax on Windows

Short syntax uses colons to split `source:target[:mode]`:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./my data:/app/data:ro"
```

This syntax is concise but can become hard to read when the source contains a drive letter (`C:\`), UNC path, `:`, or multiple separators. Docker Compose has logic to recognize Windows paths in supported cases, yet **that does not make every string portable**.

Long syntax:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./my data
        target: /app/data
        read_only: true
        bind:
          create_host_path: false
```

Long syntax separates `source`, `target`, permissions, and mount type, reducing confusion with drive colons. Both examples require the `my data` directory to exist inside the corresponding base Compose directory.

### 3.2. `:`, `#`, `[`, `{`, and Spaces in YAML

A few safe rules:

- YAML strings containing `: ` (colon + space), or starting with `#`, `[`, `{`, or special syntax characters should be properly **quoted**.
- Host paths with spaces: use YAML scalar quotes, e.g., `source: "./Project Files/data"`. You cannot arbitrarily escape spaces with `\` like in Bash.
- In YAML **double quotes**, backslash is an escape introducer. For example, `"C:\temp\data"` may cause YAML to treat `\t` as a tab; for literal Windows paths, use single quotes `'C:\temp\data'` or forward slashes `C:/temp/data` when supported by the backend.
- A `#` inside a quoted string is literal data, whereas an unquoted `#` in an appropriate comment position starts a comment.
- In YAML, `"true"` is a string; `true` can be a boolean, which matters for `environment` and port strings.

Safe example for a **Windows-only** absolute path when invoking the Windows Docker CLI:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: 'C:\Projects\Compose Lab\data'
        target: /app/data
        read_only: true
```

**This is not a portable configuration** for Linux/macOS or a remote Linux daemon. Prefer `source: ./data` in cross-OS repositories.

### 3.3. Do Not Confuse YAML Escaping with Host Shell Escaping

Three-layer table:

| Where written | Where quotes take effect | Example |
| --- | --- | --- |
| YAML `compose.yaml` | Compose YAML parser. | `source: './my data'`. |
| Bash command on host | Bash argument parsing. | `docker compose -f "./configs/compose dev.yaml" config`. |
| PowerShell command on host | PowerShell argument parsing. | `docker compose -f '.\configs\compose dev.yaml' config`. |
| `/bin/sh -c` command inside Linux container | Shell inside the container. | `command: ["/bin/sh","-c","echo hello"]`. |

A quote used in YAML **does not automatically become a shell quote**, because Compose parses the file and passes the values as container args/mount config. Likewise, PowerShell quotes are not passed verbatim as part of a filename (unless intentionally escaped to become literal characters).

## 4. Relative Paths When Using `-f` and Override Files

### 4.1. Base Compose File Rule

Example repository:

```text
repo/
├── compose.yaml
├── src/
│   └── app.py
├── config/
│   └── app.env
└── deployment/
    └── compose.ci.yaml
```

`compose.yaml`:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    volumes:
      - ./src:/app/src:ro
```

`deployment/compose.ci.yaml`:

```yaml
services:
  app:
    env_file:
      - ./config/app.env
    volumes:
      - ./src:/app/src:ro
```

When run from `repo/`:

```bash
docker compose -f compose.yaml -f deployment/compose.ci.yaml config
```

Docker Docs specify that **relative paths across files merged via `-f` are resolved against the base Compose file**, meaning **the first file specified**. Thus `./config/app.env` in the override above is looked up at `repo/config/app.env`, **not** `repo/deployment/config/app.env`.

`build.dockerfile` has its own rule: the Dockerfile path is typically interpreted **relative to the build context**, e.g., `context: .` and `dockerfile: Dockerfile` select `repo/Dockerfile`. Do not blindly apply a single path-resolution rule to every field.

### 4.2. Reversing `-f` Order Changes the Meaning

These two commands are **not equivalent**:

```bash
docker compose -f compose.yaml -f deployment/compose.ci.yaml config

docker compose -f deployment/compose.ci.yaml -f compose.yaml config
```

In the second command, the first file is `deployment/compose.ci.yaml`, so relative paths may resolve against `deployment/`; at the same time, **the merge/override order also changes**. If service build contexts or bind sources change, Compose may read the wrong directory or create an unintended project.

**Convention:** Always keep a stable base `compose.yaml` as the first `-f` file, followed by environment overrides. Run `docker compose ... config` to review the result before `up`.

### 4.3. `--project-directory` and Working Directory

`--project-directory` lets you specify the project working directory from the CLI; it can affect how Compose locates `.env`, names the project, and resolves paths. Do not assume `cd` into an arbitrary directory always suffices to determine the project when `-f` uses a different path.

Example:

```bash
docker compose \
  --project-directory ./repo \
  -f ./repo/compose.yaml \
  config
```

This syntax only makes sense if you are in the **parent directory** containing `repo`. A simpler choice when documenting for multiple operating systems is to run commands **from the repository root**, keep an explicit `-f` set, and cross-check with `config`.

### 4.4. When to Use `include` Instead of `-f`?

Per Docker Docs, the `include` feature lets you pull Compose files/modules into a project with each included file retaining its own project directory, helping handle monorepos with per-component paths. However, `include` semantics **differ from `-f` merging** and require a supporting Compose version. Do not bulk-replace `-f` with `include` just to fix one relative path without reading how scoping, dependencies, and network merging behave.

Sources: [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) and [Compose include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/).

## 5. `COMPOSE_FILE` and Platform-Specific Separators

`COMPOSE_FILE` is a Compose CLI environment variable used to specify one or more Compose files. It **differs** from the `:` colon in mount `source:target[:mode]` and from shell command separators.

| Where Compose CLI runs | Default `COMPOSE_FILE` separator | Example |
| --- | --- | --- |
| Linux/macOS | `:` | `compose.yaml:compose.dev.yaml` |
| Windows | `;` | `compose.yaml;compose.dev.yaml` |

**The platform of the Compose binary determines the default.** Git Bash on Windows may invoke Windows `docker.exe`, whereas native WSL Linux may invoke a Linux CLI; do not guess solely from the terminal name.

Bash/zsh (Linux, macOS):

```bash
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config --quiet
unset COMPOSE_FILE
```

PowerShell:

```powershell
$env:COMPOSE_FILE = 'compose.yaml;compose.dev.yaml'
docker compose config --quiet
Remove-Item Env:COMPOSE_FILE
```

`cmd.exe`:

```bat
set "COMPOSE_FILE=compose.yaml;compose.dev.yaml"
docker compose config --quiet
set COMPOSE_FILE=
```

`COMPOSE_PATH_SEPARATOR` lets you customize the multi-file separator, **without** changing volume syntax. On Windows, using `;` also avoids colliding with the colon in drive letters `C:\...`.

**The most portable approach** is to omit `COMPOSE_FILE` altogether for critical workflows and repeat the global `-f` flag:

```text
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Use the same command across Bash, PowerShell, and cmd from the repository root. It makes the merge order explicit and avoids separator differences. `-f` goes before the `config`/`up`/`run` subcommand. If file paths contain spaces, quote them per the host shell.

Source: [Docker Compose pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/).

## 6. Bash, PowerShell, cmd.exe, and Git Bash: Do Not Mix Syntax

### 6.1. Quick Reference Table

| Action | Bash/zsh | PowerShell 5.1/7 | cmd.exe |
| --- | --- | --- | --- |
| Current directory | `pwd` | `Get-Location` | `cd` |
| Change into path with space | `cd "/home/me/Compose Lab"` | `Set-Location 'C:\Work\Compose Lab'` | `cd /d "C:\Work\Compose Lab"` |
| Create directory | `mkdir -p input` | `New-Item -ItemType Directory -Force input` | `mkdir input` |
| Set session env var | `export TAG=dev` | `$env:TAG = 'dev'` | `set "TAG=dev"` |
| Inspect env var | `echo "$TAG"` | `$env:TAG` | `echo %TAG%` |
| Unset env var | `unset TAG` | `Remove-Item Env:TAG` | `set TAG=` |
| Exit code of preceding Docker cmd | `$?` | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Disable TTY for Compose run | `docker compose run --rm -T tests` | Same command | Same command |

PowerShell 5.1 **does not** support the `&&` operator like Bash/cmd; PowerShell 7 has pipeline chain operators, but when writing portable scripts check `$LASTEXITCODE`. In PowerShell, `$?` is a Boolean indicating whether the last operation succeeded, **not** the integer exit code of the Docker CLI.

### 6.2. Line Continuations Differ

Bash:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

PowerShell: uses a **backtick** (grave accent), represented by the character at the end of each line below:

```powershell
docker compose `
  -f compose.yaml `
  -f compose.dev.yaml `
  config --quiet
```

Windows cmd.exe: uses a **caret**:

```bat
docker compose ^
  -f compose.yaml ^
  -f compose.dev.yaml ^
  config --quiet
```

The line-continuation character must be at the very end of the line, with no trailing whitespace. In PowerShell, backtick is the escape character and breaks easily during copy/paste. A single line `docker compose -f compose.yaml -f compose.dev.yaml config --quiet` is usually easiest to use.

### 6.3. Quoting File Paths in Commands

Bash:

```bash
docker compose -f "./ops config/compose.yaml" config
```

PowerShell:

```powershell
docker compose -f '.\ops config\compose.yaml' config
```

cmd:

```bat
docker compose -f ".\ops config\compose.yaml" config
```

In cmd, single quotes `'` do not group arguments as in Bash/PowerShell; use double quotes. In Bash/PowerShell, single quotes create literal strings while double quotes can expand variables; do not mix host shell quoting with YAML quoting.

### 6.4. Proper Exit Codes in CI

Bash:

```bash
docker compose -f compose.yaml config --quiet
rc=$?
printf 'exit=%s\n' "$rc"
exit "$rc"
```

PowerShell:

```powershell
docker compose -f compose.yaml config --quiet
$rc = $LASTEXITCODE
Write-Host "exit=$rc"
exit $rc
```

cmd batch file:

```bat
@echo off
docker compose -f compose.yaml config --quiet
set "RC=%ERRORLEVEL%"
echo exit=%RC%
exit /b %RC%
```

**Read the exit code immediately after the command you want to check.** Do not run another command before reading `$?`, `$LASTEXITCODE`, or `%ERRORLEVEL%`. In cmd, `%ERRORLEVEL%` inside a parenthesized block is expanded at parse time, so complex scripts need delayed expansion.

### 6.5. Git Bash/MSYS2 May Auto-Convert Path Arguments

Git Bash on Windows runs a POSIX shell yet may invoke native Windows `docker.exe`. In that case, MSYS path conversion can rewrite an argument like `/app/data` that is actually a **Linux container path**:

```bash
docker compose exec -T app ls /app/data
```

If you confirm an error is caused by path conversion in that Git Bash session, try setting it **only for the necessary invocation**:

```bash
MSYS_NO_PATHCONV=1 docker compose exec -T app ls /app/data
```

Do not blindly enable `MSYS_NO_PATHCONV` globally because other Windows programs may need path conversion. Switching to native WSL Linux can reduce this pitfall, though you must verify which Docker runtime/backend is in use.

### 6.6. Windows Paths in PowerShell

```powershell
Set-Location 'C:\Work\Compose Lab'
docker compose -f compose.yaml config
```

When using Docker Desktop Linux mode, Compose/Docker Desktop handles sharing Windows host files into the VM. With a remote Linux Docker Engine, `C:\Work\...` on the laptop **does not automatically exist** on the server. Prefer relative paths, test images containing artifacts, or an appropriate sync/volume driver process.

## 7. Host Shell Differs from the Shell Inside the Container

### 7.1. `command` Does Not Automatically Understand `&&`, Pipes, or `$VAR`

Per the Compose Specification, `services.<service>.command` **does not automatically run inside a Dockerfile shell context**. An easy mistake:

```yaml
services:
  app:
    image: alpine:3.20
    command: "echo first && echo second"
```

Do not expect `&&` to run like Bash. If you want shell operators, invoke a shell **inside the container**:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - /bin/sh
      - -ec
      - |
          echo first
          echo second
```

`-c` executes the command string; `-e` helps fail on error in appropriate cases, though it does not replace proper exit-status handling in complex scripts. For long-running servers, consider `exec app-binary` at the end of a shell script so PID 1 receives signals properly.

Shell-independent exec-list form:

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
```

Each element is an argument; there is no automatic shell expansion, piping, or globbing. If interpolation from the container environment is needed, invoke an appropriate shell or let the binary read variables itself.

### 7.2. Host PowerShell Does Not Turn a Linux Container Into PowerShell

`alpine:3.20` includes BusyBox `/bin/sh`, not necessarily Bash or PowerShell. A POSIX script:

```sh
#!/bin/sh
set -eu
test -f /workspace/input/message.txt
printf '%s\n' "ok"
```

can run **inside a Linux container** even when Compose is invoked from PowerShell. Bash-specific syntax such as `[[ ]]`, arrays, process substitution, or `source` is not portable across all `/bin/sh` implementations.

Windows containers are a different environment:

| Criterion | Linux container | Windows container |
| --- | --- | --- |
| Target path | `/app/data` | Example `C:\app\data`. |
| Shell | `/bin/sh`, Bash if included in image. | cmd/PowerShell depending on image. |
| Script | `.sh`, LF, executable bit/shebang. | `.cmd`, `.ps1`, or Windows executable. |
| Filesystem | Linux mode/UID/GID, case-sensitive common. | NTFS/ACL and different path semantics. |
| Image | `alpine:3.20`, `nginx:stable-alpine`. | Windows image compatible with host/runtime. |

An `alpine` image requires Linux containers mode; it will not run just because the host is Windows running in **Windows containers mode**.

### 7.3. Healthchecks Use the Container's Shell If `CMD-SHELL` Is Chosen

```yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
```

`CMD` invokes the binary directly, minimizing shell dependencies. If you use:

```yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
```

then the shell **inside the container** must support pipes and the image must include `grep`. It does not run under host PowerShell.

## 8. Compose Interpolation `${VAR}` and Escaping `$$`

### 8.1. Two Phases of Variable Expansion

```yaml
services:
  inspector:
    image: alpine:3.20
    environment:
      MESSAGE: ${MESSAGE:-hello-from-compose}
    command:
      - /bin/sh
      - -ec
      - |
          printf 'MESSAGE=%s\n' "$$MESSAGE"
```

- Before creating the container, Compose interpolates `${MESSAGE:-hello-from-compose}` from the host shell/`.env`/`--env-file`.
- The container receives `MESSAGE` in its environment.
- `$$MESSAGE` in the Compose value becomes a literal `$MESSAGE`, avoiding re-interpolating a host value.
- `/bin/sh` executes inside the container and expands `$MESSAGE` from the **container environment**.

If you write a single `$MESSAGE` in a YAML value instead of `$$MESSAGE`, Compose may substitute it on the host before the command reaches the container. When debugging, inspect `docker compose config`, but avoid printing real secrets to the console.

### 8.2. Forms to Remember

| Compose expression | Meaning |
| --- | --- |
| `${VAR}` | Interpolate the value of VAR. |
| `${VAR:-fallback}` | Fallback if unset or empty. |
| `${VAR-fallback}` | Fallback when unset; preserve empty. |
| `${VAR:?message}` | Fail if unset or empty. |
| `${VAR?message}` | Fail if unset; allow empty. |
| `$$VAR` | Preserve literal `$` for the next layer. |

For a required bind source declaration:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ${HOST_DATA_DIR:?Set HOST_DATA_DIR}
        target: /data
        bind:
          create_host_path: false
```

`HOST_DATA_DIR` must come from the **Compose CLI** environment or an env interpolation source, not solely from the container environment after container creation.

### 8.3. Three Types of Env Handling Must Not Be Equated

- Default `.env` and `--env-file`: sources for **Compose CLI interpolation** of the model.
- `services.app.env_file`: injects variables into the **container environment**.
- `services.app.environment`: defines/overrides container variables; may use Compose interpolation.

Example:

```yaml
services:
  app:
    image: alpine:3.20
    env_file:
      - ./config/app.env
    environment:
      APP_MODE: ${APP_MODE:-development}
```

Do not expect placing `HOST_DATA_DIR` only inside `services.app.env_file` to make it available to Compose to resolve `volumes.source` in the earlier phase. Use the host shell, default `.env`, or `--env-file`, and verify with `config`/`config --environment`.

Variable-setting commands:

```bash
# Bash / zsh:
export MESSAGE='hello'
docker compose config --environment
unset MESSAGE
```

```powershell
# PowerShell:
$env:MESSAGE = 'hello'
docker compose config --environment
Remove-Item Env:MESSAGE
```

```bat
REM cmd.exe:
set "MESSAGE=hello"
docker compose config --environment
set MESSAGE=
```

`config --environment` can print interpolated values; do not use it with real secrets or in public CI logs.

### 8.4. `.env` Is Not a Bash Script

Per Docker Docs:

- Blank lines and comment lines are ignored.
- Unquoted/double-quoted values undergo interpolation; single-quoted values remain literal.
- `#` in an unquoted value can act as a comment after whitespace; inside quotes it is literal data.
- Double quotes may contain escapes like `\n`, `\t`.
- `.env` typically uses `KEY=value` and does not by default support Bash syntax like `export`/loops/functions.
- `.env` is not a secret vault.

Example:

```dotenv
APP_MODE=development
HOST_DATA_DIR=./input
WELCOME="Hello world"
PATTERN='${LITERAL_TEXT}'
```

If a variable contains a Windows absolute path or spaces, inspect `docker compose config` output to ensure the final path/value is accurate. Avoid hardcoding passwords into `.env.example`.

Sources: [Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) and [Environment variables](https://docs.docker.com/compose/how-tos/environment-variables/).

## 9. Line Endings, BOM, Execute Bit, and Case Sensitivity

### 9.1. CRLF and Linux Shebangs

Linux scripts typically use LF (`\n`), whereas many Windows editors produce CRLF (`\r\n`). A `start.sh` file containing:

```sh
#!/bin/sh
echo hello
```

if saved with CRLF, can leak a `\r` character into the shebang, causing Linux to report `/bin/sh^M: bad interpreter` or `no such file or directory`. Compose YAML can parse CRLF normally, yet **that does not prove a script mounted into the container will run properly**.

Convert only **verified text scripts**; do not run bulk CRLF conversion commands on binaries, database dumps, or secrets.

### 9.2. Git Attributes for Linux Container Sources

Suggested example:

```gitattributes
*.yaml text eol=lf
*.yml text eol=lf
*.sh text eol=lf
Dockerfile text eol=lf
*.env.example text eol=lf

*.bat text eol=crlf
*.cmd text eol=crlf

*.png binary
*.jpg binary
```

This configuration should be reviewed against the actual repository and languages; do not normalize an entire project on your own when team-managed files are present.

### 9.3. UTF-8 BOM

PowerShell 5.1 with `Set-Content -Encoding UTF8` can write a UTF-8 BOM; PowerShell 7 has different UTF-8 no-BOM behavior/options. A BOM can cause older parsers/interpreters to misread the first token, especially `#!` or env variable names. Choose **UTF-8 without BOM** for YAML, `.env`, and shell scripts whenever possible, and check encoding in your editor/CI.

The lab below uses only ASCII in `message.txt`, so PowerShell 5.1 can use `-Encoding ascii` when creating the file without introducing a BOM.

### 9.4. Executable Bit and Windows Bind Mounts

An `entrypoint.sh` script, even with LF, can still fail with `Permission denied` if it lacks execute permission on Linux. Proper approaches:

- Set the executable bit in Git and build the image from normalized source.
- Dockerfile `COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh` when supported by the builder.
- Explicitly run `sh /path/entrypoint.sh` if the file is readable and does not need direct execution.

Do not solve this with `chmod 777`. Bind mounts on NTFS/WSL/macOS map file permissions differently from native Linux, so for CI/prod package scripts into the image and define permissions at build time.

### 9.5. Case-Sensitive Filenames and Symlinks

`Config.yaml` differs from `config.yaml` on typical Linux filesystems; on default Windows/macOS filesystems they may be case-insensitive depending on configuration and path. Therefore, names in `-f`, `env_file`, build `COPY`, and code should **match case exactly**.

A host symlink can point outside the repository or to a path not shared by Docker Desktop / missing on a remote daemon; always verify the resolved target and security policy before mounting.

## 10. Docker Desktop, WSL 2, Docker VMM, and Remote Daemons

### 10.1. Same Windows Host, Multiple Execution Combinations

You cannot write "On Windows always convert `C:\` to `/mnt/c`" and treat it as universally true.

| Execution setup | Common shell/CLI | Bind mount source | Points to watch |
| --- | --- | --- | --- |
| Docker Desktop, Windows PowerShell | Windows `docker.exe` | `C:\Projects\...` or Windows relative path forwarded by Desktop into VM. | Desktop file sharing, NTFS permissions, line endings. |
| Docker Desktop WSL 2 backend + WSL integration | Docker CLI inside Linux distro | `/home/user/project` or `/mnt/c/...`. | Linux filesystem is typically faster and supports inotify better. |
| Docker Desktop using Docker VMM via WSL interop | Can run Windows `docker.exe` from WSL distro. | Per Docker VMM docs, bind mounts from WSL may be restricted to Windows drives `/mnt/c/...`; `/home/...` inside the distro may be rejected. | Distinguish Docker VMM from the WSL 2 integration backend. |
| Native Linux Engine | Linux Docker CLI | `/home/...`, `/srv/...` directly on Engine host. | UID/GID, Linux permissions, SELinux/AppArmor. |
| Mac Docker Desktop | macOS Docker CLI | `/Users/...`, shared by Desktop into Linux VM. | File sharing, case sensitivity, performance. |
| Remote Docker context | CLI on any platform | **Path on the target daemon host**. | Does not automatically sync source from the client machine. |

Because Docker Desktop backends can vary by version/configuration, **verify the Docker Desktop engine mode, CLI binary, Docker context, and where the source actually lives** before applying tips from another environment.

### 10.2. WSL 2 Integration: Keep Source on the Linux Filesystem

In Docker Desktop WSL 2 backend configurations supporting WSL integration, Docker Docs recommend keeping bind-mounted source code on the **distro's Linux filesystem**, for example:

```text
/home/developer/projects/demo
```

instead of:

```text
/mnt/c/Users/Developer/projects/demo
```

Main reasons:

- File access is typically faster from the Linux filesystem.
- Linux file-change events/inotify usually work better; watcher-based hot-reload apps may miss changes on Windows mounted drives.
- Linux file permissions are more predictable when building/running Linux containers.

This is a **backend-conditional recommendation**. If Docker Desktop is using Docker VMM and invoking Windows `docker.exe` via WSL interop, per current Docker VMM docs, bind-mounting a `/home/...` path inside the distro may be rejected and require the source on a Windows drive; in that case do not force the "always use /home" rule, but read the exact logs/Docs for the chosen backend.

### 10.3. Limitation of Docker VMM via WSL Interop

An example error when using Docker VMM might state that source `/home/user/app` lives inside a WSL distro and Docker VMM currently only allows bind mounts from Windows drives (e.g. `/mnt/c`).

This **does not prove Docker Compose does not support WSL**. It is a limitation of a specific backend/CLI invocation path. Environment-dependent solutions may include:

- Keeping the source on a Windows drive when Docker VMM requires it and invoking the compatible Docker CLI.
- If Linux filesystem/inotify performance is needed, reviewing the option of using the Docker Desktop WSL 2 backend with proper integration per policy.
- For CI/prod, **packaging source into the image** rather than bind-mounting a workstation working tree.
- Avoid creating symlinks/workarounds to mount host paths beyond backend limits or altering unsupported Docker system paths.

Sources: [Docker Docs — WSL 2 best practices](https://docs.docker.com/desktop/features/wsl/best-practices/) and [Docker Desktop WSL/Docker VMM](https://docs.docker.com/desktop/features/wsl/).

### 10.4. Native Linux Engine: File Permissions Are a Different Issue

On native Linux, a bind source may exist properly yet container `uid=10001` cannot write because of owner/mode/ACL or SELinux. This is not a `C:\` or `/mnt/c` error.

If inspection is needed:

```bash
docker context show
docker compose config
docker compose ps -a
docker compose exec -T app id
docker compose exec -T app ls -ldn /data
```

Run `exec` only when service `app` has a running container and the image contains the necessary tools. Do not use `chmod -R 777` or `privileged: true` as a blanket fix for "Windows/Linux issues."

### 10.5. Docker Desktop File Sharing Is Not Remote Daemon Paths

When Docker Desktop runs locally, it manages sharing host directories into the Linux VM. With a **remote Docker Engine**, the Docker CLI sends a bind mount request; the daemon needs to see the source path **on the remote host itself**.

For example, a PowerShell laptop has:

```text
C:\Projects\demo\input\message.txt
```

while the Docker daemon on a Linux server has:

```text
/srv/app/demo/...
```

A Compose model run from the laptop referencing `./input` may fail to create the corresponding bind mount on the server because the file is not there. Do not treat a passing `docker compose config --quiet` as proof the source reached the server.

### 10.6. File Sharing Performance and Persistent Data

- Dev source code / edit-hot-reload: bind mounts are helpful, though file watchers/performance vary by OS.
- Production databases: typically prefer named volumes or appropriate managed storage rather than bind-mounting into a Windows desktop source folder just for convenience.
- Secrets/configuration: avoid mounting an entire home directory or host credentials into a container; use `secrets`/`configs` or an appropriate image build pipeline.
- Logs/test artifacts: if output to the host is needed, mount only the artifact directory and verify permissions/EOL; do not write sensitive files into an unprotected workspace.
- Cross-platform CI: build images/test containers independent of the host filesystem when possible; pin dependencies and export output artifacts via runner mechanisms.

## 11. Portable Lab: One Compose YAML, Runnable from Bash or PowerShell

Goal: use **one single `compose.yaml` file**, without hardcoding `C:\`/`/home`, having a Linux container read a host file and write to a named volume. The commands to create the input are the **only part that differs between shells**.

### 11.1. Prerequisites and Structure

Requirements:

- Docker Engine/Desktop with Linux containers, Compose V2.
- Ability to pull `alpine:3.20`.
- Local Docker context suitable for source bind mounts (do not use a remote daemon lacking the data).
- Permission to create an `input` directory in the workspace and Docker file sharing enabled for that path.
- No passwords, real data, or shared production volumes.

```text
portable-path-lab/
├── compose.yaml
└── input/
    └── message.txt
```

### 11.2. `compose.yaml` File

```yaml
name: portable-path-lab

services:
  inspector:
    image: alpine:3.20
    working_dir: /workspace
    environment:
      LAB_TEXT: ${LAB_TEXT:-hello-from-compose}
    volumes:
      - type: bind
        source: ./input
        target: /workspace/input
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: results
        target: /workspace/output
    command:
      - /bin/sh
      - -ec
      - |
          printf 'working_dir=%s\n' "$$PWD"
          printf 'LAB_TEXT=%s\n' "$$LAB_TEXT"
          cat /workspace/input/message.txt
          printf 'value=%s\n' "$$LAB_TEXT" > /workspace/output/result.txt
          cat /workspace/output/result.txt

volumes:
  results:
```

**Analysis of each choice:**

1. `source: ./input` is a relative bind path; Compose resolves it against the base Compose file on each supported platform.
2. `target: /workspace/input` is a **Linux container path**; always uses `/`, even when invoked from Windows PowerShell.
3. `create_host_path: false` yields a clear error when the source is missing, avoiding auto-creating the wrong directory.
4. `read_only: true` prevents the container from modifying host input data.
5. `results:/workspace/output` is a Docker-managed named volume, not pointing to a `./results` directory.
6. `LAB_TEXT` is interpolated by Compose from the host shell or default.
7. `$$LAB_TEXT` and `$$PWD` must be kept by Compose as literal `$LAB_TEXT`/`$PWD` so `/bin/sh` **inside the container** expands them.
8. `/bin/sh -ec` runs the commands in a Linux shell, independent of host PowerShell/Bash.
9. `printf`/`cat` are standard tools present in the Alpine image used in the lab.
10. No `ports` or `privileged`; the lab exposes no services.

### 11.3. Create `input/message.txt` in Bash

In a Linux/macOS/WSL shell (if the corresponding backend supports the bind path):

```bash
mkdir -p input
printf 'portable hello\n' > input/message.txt
```

If currently in a subdirectory or different directory, `cd` into `portable-path-lab` **before** creating the file. `sudo` is not needed to create files in a personal workspace.

### 11.4. Create Input in PowerShell

In Windows PowerShell 5.1/7:

```powershell
New-Item -ItemType Directory -Path input -Force | Out-Null
Set-Content -Path input/message.txt -Value 'portable hello' -Encoding ascii
```

`-Encoding ascii` is used here because the sample contains only ASCII characters, avoiding PowerShell 5.1's UTF-8 BOM difference. If a real project needs Vietnamese text, use UTF-8 **without BOM** via an editor/tool that supports it; do not convert Unicode text to ASCII as characters will be lost.

### 11.5. Create Input in cmd.exe

```bat
if not exist input mkdir input
echo portable hello>input\message.txt
```

Use Windows path `input\message.txt` in the **host cmd** command, while YAML still keeps `source: ./input` and the Linux container still reads `/workspace/input/message.txt`. Do not copy host `\` into the container target.

### 11.6. Check Compose Before Running

Common commands for any shell:

```text
docker compose version
docker context show
docker compose config --quiet
docker compose config
```

Verify in the resolved model:

- `inspector.volumes` has `type: bind` with source being the actual `input` directory and target `/workspace/input`.
- The second mount is `type: volume`, target `/workspace/output`.
- `LAB_TEXT` has the default value or your chosen env override.
- The command after Compose interpolation contains literal `$LAB_TEXT` for the container shell to expand.
- No host-published ports, no real secrets.

**If `config --quiet` passes yet `up`/`run` still fails on mount**, it may be backend file-sharing, host source missing on the daemon, access permissions, or Docker Desktop settings. Static validation cannot confirm all runtime conditions.

### 11.7. Run a One-Time Test via a One-Off Container

Common command:

```text
docker compose run --rm -T inspector
```

Expected output contains lines like:

```text
working_dir=/workspace
LAB_TEXT=hello-from-compose
portable hello
value=hello-from-compose
```

If `LAB_TEXT` was set on the host, the output will reflect that value. `--rm` removes the **one-off container**, yet **does not delete the `results` named volume**. Thus `/workspace/output/result.txt` can still be read on the next `run`.

### 11.8. Check That the Result Remains in the Named Volume

```text
docker compose run --rm -T inspector cat /workspace/output/result.txt
```

Arguments after the service name `inspector` override the service's `command` for that run; it does not invoke a shell, running `cat` directly. The result file should remain in the `results` volume provided the same Docker project/context is used and the volume has not been removed.

If you switch to a different project name, you may see **a different named volume** (project-scoped) and the file will no longer appear. That does not mean Compose lost the file; check the project name and `docker compose volumes`.

### 11.9. Run with Different Environment Variables

Bash:

```bash
export LAB_TEXT='from-bash'
docker compose run --rm -T inspector
unset LAB_TEXT
```

PowerShell:

```powershell
$env:LAB_TEXT = 'from-powershell'
docker compose run --rm -T inspector
Remove-Item Env:LAB_TEXT
```

cmd.exe:

```bat
set "LAB_TEXT=from-cmd"
docker compose run --rm -T inspector
set LAB_TEXT=
```

All three methods only change the **host env source for Compose interpolation**; the YAML and Linux container command **do not change**. After a run, inspect `docker compose config` to see the interpolated value, and remember to unset the host variable before working on other projects.

### 11.10. Rename Directory to Observe the Path Error Firsthand

**Only on the lab project**, after a successful run:

1. Rename the `input` folder to `input-old` on the host.
2. Run `docker compose run --rm -T inspector` again.
3. With `create_host_path: false`, expect Compose/daemon to report the source does not exist or mount failure rather than creating an empty directory.
4. Rename `input-old` back to `input`.
5. Run again to confirm it works.

Do not apply source-renaming tests to projects with databases or important data. If using a remote Docker Engine, inspect the source on the daemon host rather than only on the workstation.

### 11.11. Finish and Clean Up the Lab

```text
docker compose down
```

`down` keeps the `results` named volume by default. If you **intentionally want to delete test data of this disposable lab** and have verified the context/project, you can use:

```text
docker compose down -v
```

**Warning:** `-v` can remove project named volumes. Do not use `down -v` or `docker volume prune` on a project holding real databases or secrets just to test path differences.

## 12. Cross-OS Troubleshooting Runbook

### 12.1. Inspect from Outside In

```text
Did the host shell parse arguments properly?
            |
            v
Did Compose select the right -f, project, .env, profile?
            |
            v
Did Compose resolve source/target/build context properly?
            |
            v
Does Docker Engine see the host path and have mount permission?
            |
            v
Does the container have the appropriate shell, files, and permissions?
            |
            v
Does the app read/write the right paths and return the right exit code?
```

Before trying fixes, record `docker context show`, `docker compose version`, the working directory, and the actual `-f` set. Then use `docker compose config --quiet`, `docker compose config`, and logs/runtime errors. Do not delete volumes or change permissions across whole directories just because of a "file not found" message.

### 12.2. Cause — Evidence — Remediation Table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Compose cannot find YAML | Wrong directory or filename/case, wrong path quoting. | `pwd`/`Get-Location`/`cd`, use explicit `-f`. |
| `COMPOSE_FILE` loads only one file | Used colon on Windows or semicolon on Linux/macOS. | Use separator matching Compose CLI platform, or repeat `-f`. |
| Wrong paths when swapping two `-f` files | First base file changed, and merge order also changed. | Keep base `compose.yaml` first; inspect `config`. |
| Windows bind source `C:\...` fails to parse | Drive colon, quoting, or unexpected backend. | Use long syntax `type: bind` and `source: ./dir` when possible. |
| YAML reports invalid escape | Double-quoted Windows path contains `\t` or `\n`. | YAML single quotes/relative path with slashes; check resolved config. |
| Host folder named `app.conf` when expecting a file mount | Short bind auto-created directory because source file was missing. | Create actual file, long syntax `create_host_path: false`. |
| Bind mount missing source though laptop has file | Docker context points to a remote daemon. | Source must exist on daemon host or be built into image. |
| WSL2 `/home` cannot be bound | Docker VMM via WSL interop has different limits from WSL2 backend. | Identify backend; use Windows drive or appropriate backend. |
| Hot reload misses file changes on WSL | Source on `/mnt/c`/Windows filesystem; inotify/performance differs. | With proper WSL2 integration, prefer Linux filesystem; verify backend. |
| Git Bash corrupts `/app/data` path | MSYS path conversion to Windows executable. | Try `MSYS_NO_PATHCONV=1` for that command or WSL. |
| `/bin/bash: not found` | Linux image lacks Bash (Alpine ships with sh by default). | Use POSIX `/bin/sh` or an image with Bash. |
| `command` with `&&` does not run as expected | Compose command does not invoke a shell automatically. | `["/bin/sh","-c","cmd1 && cmd2"]`. |
| `/bin/sh^M: bad interpreter` | Shell script saved with CRLF. | Convert verified text script to LF, use `.gitattributes`. |
| `entrypoint.sh: Permission denied` | Missing execute bit or host mount permission. | Set executable bit at build/Git, or invoke `sh script` if appropriate. |
| PowerShell 5.1 rejects `&&` | Syntax from Bash/PowerShell 7. | Use `if ($LASTEXITCODE -eq 0)`. |
| cmd rejects `$env:TAG` | That is PowerShell syntax. | Use `set "TAG=value"` and `%TAG%`. |
| Container sees wrong host `HOME` | Compose interpolated single `$` before container started. | Use `$$HOME` to keep literal dollar for container shell. |
| Variables in `services.app.env_file` do not change bind source | Confused container environment with Compose interpolation. | Use host env/`.env`/`--env-file` for source interpolation. |
| `config --quiet` passes, `run` fails | Runtime mount, image, permission, filesystem, or daemon host source error. | `docker context show`, runtime error/log, check mounts. |
| `Config.yaml` works on Windows yet fails on Linux | Case sensitivity differs. | Fix exact case in Git/file refs. |
| Output file does not appear in `./results` | Using named volume `results`, not a bind mount. | Check `docker compose volumes`, read target inside container. |
| Same data differs across two projects | Different project-scoped named volumes. | Check `-p`, `COMPOSE_PROJECT_NAME`, and Docker context. |
| PowerShell writes UTF8 file yet script fails on first token | UTF-8 BOM can break parsers/interpreters. | Choose UTF-8 no-BOM, inspect bytes/EOL. |
| Windows Docker image fails on Linux mode | Image/container OS incompatible with Engine. | Choose matching image/runtime; do not tweak shell paths to bypass OS errors. |

### 12.3. Targeted Inspection of the Resolved Model

```text
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
```

Inspect `volumes.type/source/target`, `build.context/dockerfile`, `env_file`, `environment`, `command/entrypoint`, `ports`, and project name. `config --quiet` only validates **statically**; it does not prove bind paths exist on the daemon or that processes have read/write permissions.

`docker compose config --environment` is useful to see active interpolation variables, **but never let real secrets print to console/CI logs**.

## 13. Portable CI: Let the Host Wrapper Script Handle the OS

### 13.1. Separate the Compose Model from Host Scripts

Keep `compose.yaml` neutral:

- Relative bind sources, explicit Linux container targets.
- `command` as exec-list or explicit container shell, no host PowerShell syntax.
- Repeated `-f` instead of OS-dependent `COMPOSE_FILE` delimiters.
- Interpolated variables supplied by the CI host shell or standardized env file.
- Unique project name when multiple jobs share a Docker daemon.
- Preserve test exit codes, with controlled cleanup.

### 13.2. Bash CI Sample

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Real CI must provide a unique ID if jobs run in parallel.
project="ci_paths_${CI_JOB_ID:-local}"

cleanup() {
  rc=$?
  docker compose -p "$project" -f compose.yaml down --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker compose -p "$project" -f compose.yaml config --quiet
docker compose -p "$project" -f compose.yaml run --rm -T inspector
```

The snippet preserves the test exit code because the `EXIT` trap saves `rc=$?` before cleanup. `|| true` is used only in cleanup, **not** to mask the main test command. Never let two CI jobs fall back to `ci_paths_local` on a shared daemon.

### 13.3. PowerShell CI Sample

```powershell
if ([string]::IsNullOrWhiteSpace($env:CI_JOB_ID)) {
    throw 'CI_JOB_ID is required for parallel CI jobs'
}

$project = 'ci_paths_' + $env:CI_JOB_ID

docker compose -p $project -f compose.yaml config --quiet
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

docker compose -p $project -f compose.yaml run --rm -T inspector
$testExitCode = $LASTEXITCODE

docker compose -p $project -f compose.yaml down --remove-orphans
exit $testExitCode
```

This pattern preserves the exit code from `run` instead of returning the exit code from `down`. In a real pipeline with multiple steps or needing cleanup when `config` fails, use `try`/`finally` and a state variable per CI policy, making sure not to delete another job's project.

### 13.4. Capturing Logs and Exit Codes

Bash:

```bash
set -o pipefail
docker compose run --rm -T inspector 2>&1 | tee test.log
```

Without `pipefail`, the pipeline's exit code may be `tee`'s. In PowerShell, native-command pipeline behavior varies across versions; an easily auditable approach is saving `$LASTEXITCODE` **immediately after the Docker invocation** before running other logging/artifact tools.

Do not use `down -v` as default cleanup on hosts holding real data. Named volumes are typically preserved by `down`; delete only per verified disposable test project policies.

## 14. Self-Assessment Exercises

### Question 1 — Does the Linux Target Change When Running PowerShell?

`source: ./input`, `target: /workspace/input`, and an Alpine image run from Windows PowerShell.

**Answer:** The target does not change. Compose resolves the source per platform/backend, while the target is a path **inside the Linux container**.

### Question 2 — Choosing the Separator in `COMPOSE_FILE`

On the Windows Compose CLI, you write `compose.yaml:compose.dev.yaml`.

**Answer:** Windows defaults to semicolon `;`. Linux/macOS defaults to colon `:`. Repeating `-f` is a clearer way to avoid delimiter differences.

### Question 3 — Override File in a Subdirectory

`repo/compose.yaml` comes first, and override `repo/deploy/compose.dev.yaml` contains `env_file: ./config/app.env`.

**Answer:** Relative paths in overrides are resolved against the **first base Compose file**, i.e., `repo/config/app.env` per `-f` merge rules.

### Question 4 — Why Is `C:\...` in Short Syntax Error-Prone?

**Answer:** Drive colons and path separators can make short bind syntax hard to parse/cross-platform. Use long syntax with separate `source`, or `./data` with an appropriate Docker context.

### Question 5 — Host Shell Bash, Container Shell Alpine

Can you use `source ./script.sh` inside Alpine's `/bin/sh` because the host runs Bash?

**Answer:** No. The shell inside the container is BusyBox `sh`; Bash-specific syntax does not automatically appear. Write POSIX sh or build an image containing Bash.

### Question 6 — `command` with `&&`

You write `command: "echo a && echo b"` expecting two commands to run.

**Answer:** Compose does not invoke a shell automatically. Use `["/bin/sh","-c","echo a && echo b"]` if the image has sh.

### Question 7 — Compose Variables vs Container Shell Variables

You want `/bin/sh` inside the container to expand `$HOME`, yet Compose pulls it from the host.

**Answer:** In the Compose value, write `$$HOME` to preserve a literal dollar until the container shell executes.

### Question 8 — Env Syntax on Windows

In PowerShell, to set `TAG=dev`, should you use `export TAG=dev`?

**Answer:** No. PowerShell uses `$env:TAG = 'dev'`; cmd uses `set "TAG=dev"`; Bash uses `export TAG=dev`.

### Question 9 — PowerShell Exit Code

Why is `$?` insufficient to return an accurate test status?

**Answer:** `$?` is a Boolean. Use `$LASTEXITCODE` immediately after a native Docker command to get the integer exit code.

### Question 10 — CRLF in Shell Script

A Linux container reports `/bin/sh^M: bad interpreter`.

**Answer:** The file has CRLF in the shebang. Use LF for `.sh` and Git policy `text eol=lf`; do not blindly alter binaries.

### Question 11 — Execute Permission

`entrypoint.sh` has LF yet reports `Permission denied`.

**Answer:** Check the executable bit/UID/GID/mount permissions. Use `COPY --chmod` at build time or fix the Git mode appropriately; do not use `chmod 777`.

### Question 12 — Where Should WSL 2 Source Be Placed?

One developer always insists on placing source in `/home` for fast inotify, while another uses Docker VMM via WSL interop and gets mount denied.

**Answer:** Different backends. WSL 2 integration usually favors the Linux filesystem, whereas Docker VMM via WSL interop may currently restrict bind sources to Windows drives. Identify the backend and CLI invocation path.

### Question 13 — Git Bash Alters `/app/data`

`docker compose exec app ls /app/data` receives a Windows path when invoking `docker.exe`.

**Answer:** Suspect MSYS path conversion; try `MSYS_NO_PATHCONV=1` for that invocation or native WSL Linux, without changing container paths to Windows paths.

### Question 14 — Remote Docker Daemon

Windows client has `C:\Projects\demo\input`, yet the daemon is a Linux server.

**Answer:** The bind source must exist on the **target daemon host**; Compose does not automatically upload local folders. Build artifacts into the image or provision data on the remote host properly.

### Question 15 — `config --quiet` Passes Yet `run` Fails

**Answer:** A static Compose model being valid does not prove the backend has the source file, file sharing/UID/GID permits the mount, the image has a shell, or filenames match case. Runtime verification is required.

### Question 16 — Data Not Visible in `./results`

Compose uses `results:/workspace/output`.

**Answer:** `results` is a named volume, not a `./results` bind mount. Use `docker compose volumes` and read files inside the container; `down -v` can delete it.

## 15. Portability Checklist

| Question | Passing criterion |
| --- | --- |
| **Docker context clear?** | Know whether Docker daemon is local, Desktop VM, or remote server. |
| **Container OS right?** | Linux images run on Linux containers runtime; do not use Windows shells in Linux containers. |
| **Base Compose stable?** | `-f compose.yaml` first, overrides after; understand merge/path rules. |
| **Paths portable?** | Use relative `./input` when possible, long bind syntax, explicit Linux container targets. |
| **Volume type right?** | Named volumes are not confused with `./name` bind paths; data has a backup policy. |
| **Host shell syntax right?** | Do not mix Bash `export`/`\` with PowerShell `$env:`/backtick or cmd `set`/`^`. |
| **Env delimiters right?** | `COMPOSE_FILE` colon on Linux/macOS, semicolon on Windows, or repeat `-f`. |
| **Quoting right?** | Files with spaces are properly quoted for both host shell and YAML parser. |
| **Interpolation right?** | Distinguish Compose `${VAR}` from `$$VAR` for container shell expansion. |
| **Resolved config checked?** | `docker compose config --quiet` + `config` reviewed before `up`. |
| **Encoding/EOL right?** | Shell scripts LF, YAML/.env UTF-8 no BOM when needed, exact casing. |
| **Permissions right?** | Executable bit/UID/GID/ACL/SELinux and Desktop sharing not overlooked. |
| **WSL backend verified?** | Distinguish WSL2 integration and Docker VMM interop; do not apply wrong-backend tips. |
| **CI exit code right?** | Use `$?`, `$LASTEXITCODE`, `%ERRORLEVEL%` per shell and capture before cleanup. |
| **Data safe?** | No arbitrary `down -v`, chmod/chown/prune on production projects. |

## 16. References

- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — base Compose file, merge order, relative paths, and `-f`.
- [Docker Docs — Include other Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — cases where each included file has its own project directory.
- [Docker Docs — Pre-defined Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR`, and `COMPOSE_CONVERT_WINDOWS_PATHS`.
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/) — `${VAR}`, defaults/required, and `$$`.
- [Docker Docs — Variable interpolation and .env syntax](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — source precedence, quoting/comments, and `config --environment`.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — `environment` and `env_file`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/) — `command`, `volumes`, `working_dir`, `healthcheck`, and paths.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volume vs bind mount.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — source/target, host filesystem, type, and read-only.
- [Docker Docs — Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/) — flags, project/environment, and Compose commands.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — resolved model and validation.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — shell/exec forms, `COPY --chmod`, and path semantics.
- [Docker Docs — WSL 2 best practices](https://docs.docker.com/desktop/features/wsl/best-practices/) — Linux filesystem/inotify/performance.
- [Docker Docs — Docker Desktop WSL integration and Docker VMM](https://docs.docker.com/desktop/features/wsl/) — backend-specific bind mount limitations.
- [Docker Docs — Compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — named volume retention and `down -v`.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_environment_variables) — PowerShell `$env:NAME`.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell quotes, native arguments, and escaping.
- [Microsoft Learn — cmd set command](https://learn.microsoft.com/windows-server/administration/windows-commands/set_1) — cmd environment variable syntax.
- [Git — gitattributes](https://git-scm.com/docs/gitattributes) — text normalization, `eol=lf`, and `eol=crlf`.
