# Inspecting Actual Container Variables Without Exposing Secrets

> **Chapter:** Container Environment Variables  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, healthchecks, and dependencies; creating reproducible development or integration-testing stacks.

When an API cannot connect to PostgreSQL, a worker fails to pick up jobs, or a healthcheck keeps failing, the root cause often involves **container environment variables**: wrong variable names, unpassed variables, empty values, containers not recreated after editing Compose, or an application expecting a file-based secret while receiving only an environment variable. Hastily checking with `docker compose exec api env`, `printenv`, or `docker inspect` can dump every password, token, API key, and sensitive detail into terminal output, support transcripts, CI logs, or clipboard history.

This lesson explains how to verify configuration **in the right container, at the right time, and in the right process**, reporting only **the necessary status** without revealing secret values. Examples use dummy data with no real credentials and can be adopted as a pre-flight or troubleshooting routine for Compose stacks.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish variables used to **interpolate `compose.yaml`** from variables **passed to the container** and variables **set by a process after startup**.
2. Identify sources capable of producing runtime variables: `environment`, service `env_file`, image `ENV`, and overrides on `docker compose run`/`exec`.
3. Use `docker compose exec -T` to check whether a variable is **present** or **non-empty** using status messages or exit codes, without printing sensitive values.
4. Recognize the limitations of `docker compose config`, `docker inspect`, `printenv`, `/proc/.../environ`, and `docker compose logs` during safe diagnostics.
5. Verify a file-mounted secret without opening or printing its contents, while understanding that checking permissions as one user does not necessarily simulate the application itself.
6. Practice on a Compose service using dummy values to simulate absent variables, empty variables, populated variables, and stale configuration after file edits.

**Prerequisites:** Docker Compose V2 and Docker Engine or Docker Desktop running:

```bash
docker compose version
docker version
```

`docker version` must show both Client and Server when inspecting containers. If you cannot reach the daemon or lack permission to use the Docker socket, resolve that separately before following this guide.

## 2. What Should You Check, and at Which Layer?

A variable can exist in several different spaces. Avoid concluding a variable is "in Docker" just because you saw it in one file or one command.

```text
Host / CI shell
      |
      +-- .env / --env-file (Compose interpolation sources)
      |          |
      |          v
      +----> docker compose reads compose.yaml
                   |
                   +-- services.api.environment
                   +-- services.api.env_file
                   +-- Defaults from image ENV
                   |
                   v
             Docker Engine creates container
                   |
                   +-- Environment at container creation
                   |       |
                   |       +-- PID 1: app may read or modify its own state
                   |       +-- docker compose exec: new process
                   |
                   +-- Runtime secrets mounted as files
                           (do not automatically appear as env vars)
```

| Layer | Example | What to Remember |
|---|---|---|
| **Interpolation** sources | `.env`, CLI `--env-file`, shell variables | Used when Compose evaluates `${VAR}` expressions; does not automatically push all variables into containers |
| Compose model | `services.api.environment`, `services.api.env_file` | Declares service environment, but does not prove the current container was recreated |
| Created container config | Docker Engine `Config.Env` | May contain real values; viewing verbatim risks exposure |
| Process inside container | `docker compose exec api COMMAND` | New process inherits container environment plus its own overrides; may not reflect post-startup mutations inside PID 1 |
| Runtime secret file | `/run/secrets/<name>` or configured mount target | Is a **file**, not an environment variable; the app must know its path and how to read it |

**Diagnostic rule:** Asking "Is `API_TOKEN` declared in YAML?" differs from "Does the current container have `API_TOKEN`?" and also differs from "Is the real application using the right credential and authorized against the target API?" Confirm the exact question you are answering, and avoid collecting secret values when you only need status.

## 3. Why Do Familiar Inspection Commands Carry Risk?

| Command / Approach | Information Potentially Exposed | Precaution Level |
|---|---|---|
| `docker compose exec api env` | All environment variables visible to `env` | **Do not use** for diagnostics on containers with secrets |
| `docker compose exec api printenv API_TOKEN` | Full value of one variable | **Do not use** for tokens/passwords |
| `docker inspect <container>` | Container metadata, including `Config.Env` with values | Verbatim output can leak secrets |
| `docker compose config` | Interpolated config, potentially including `environment`/`build.args` with sensitive values | Share only redacted versions; never paste verbatim |
| `docker compose config --environment` | Source variable values used by Compose for interpolation | Can expose secrets from host/CI |
| `cat /proc/1/environ` or decoding it | Process environment variables; may hold secrets | Do not read/print verbatim for debugging |
| `docker compose logs api` | Application output; the app might accidentally log credentials | View/share only over protected channels; apply redaction |
| `set -x`, `env`/`printenv` in CI | Commands and entire environment may be written to job logs | Avoid tracing around secrets; never dump environment |

**Replace them with checks that return only needed information**: `present/absent`, `non-empty/empty-or-missing`, exit code `0`/`1`, or healthcheck status. Even these signals reveal **the existence** of a secret, so run them only on systems you are authorized to inspect and omit sensitive variable names from public reports if policy forbids it.

### 3.1. Do Not Mistake the Docker CLI for a Safe Secrets Viewer

Users with access to the Docker Engine typically hold powerful privileges over containers and the host. Hiding values on a terminal **does not replace** Docker socket access controls, CI RBAC, secrets encryption, or restricted access to registries/logs. The procedures below are meant to **reduce accidental exposure**, not to isolate someone who already holds daemon admin rights.

### 3.2. When Is Printing Values Acceptable?

Print values **only when confirmed non-sensitive** — such as `APP_MODE=development`, ports, or public feature flags — within an appropriate scope. Even a variable named `URL` can embed a username/password or access token in a query string; never judge sensitivity by variable name alone.

## 4. Checking Variable Presence Without Printing Contents

The examples below rely on `sh` available in typical Linux images. They execute **inside the running container**, without assuming the host's `.env` equals the container environment.

### 4.1. Is the Variable **Set or Not?**

From Bash on the host (Linux/macOS/WSL), run:

```bash
docker compose exec -T api sh -c 'if [ "${DB_PASSWORD+x}" = x ]; then echo "DB_PASSWORD: present"; else echo "DB_PASSWORD: absent"; fi'
```

Replace `api` with the service name you are authorized to inspect. This example does not print `DB_PASSWORD`; it prints only one of two states:

```text
DB_PASSWORD: present
```

or:

```text
DB_PASSWORD: absent
```

Explanation:

- `${DB_PASSWORD+x}` is **POSIX shell syntax inside the container**. When the variable exists (even as an empty string), the expression yields `x`; if unset, it yields an empty string.
- Single quotes in the **host shell** preserve `$` so the script is evaluated by `sh -c` inside the container. This is a **CLI command**, not content inside `compose.yaml`, so there is no Compose YAML interpolation layer.
- `-T` disables pseudo-TTY allocation for clean output suitable for CI.

In PowerShell, single quotes also preserve `$` in that argument string. In Windows `cmd.exe`, quoting rules differ; use PowerShell, Bash, or place the check script inside the image instead of copying the syntax verbatim.

### 4.2. Is the Variable **Non-Empty** or Empty/Unset?

```bash
docker compose exec -T api sh -c 'if [ -n "${DB_PASSWORD:-}" ]; then echo "DB_PASSWORD: non-empty"; else echo "DB_PASSWORD: empty-or-absent"; fi'
```

`-n` tests whether the string has at least one character, **without** printing the string. `${DB_PASSWORD:-}` yields an empty string when the variable is unset or set to empty, so this check distinguishes only **non-empty** from **empty/absent**.

To distinguish all three cases:

```bash
docker compose exec -T api sh -c '
  if [ "${DB_PASSWORD+x}" != x ]; then
    echo "DB_PASSWORD: absent"
  elif [ -z "${DB_PASSWORD}" ]; then
    echo "DB_PASSWORD: present-but-empty"
  else
    echo "DB_PASSWORD: present-and-non-empty"
  fi
'
```

Never use `echo "$DB_PASSWORD"`, `printf "%s" "$DB_PASSWORD"`, or `set` to "double-check the value" afterward: printing the contents is precisely what we want to avoid.

### 4.3. Use Exit Codes Instead of Names or Status Text in Logs

In CI, sometimes only a pass/fail signal is needed. Example check for a non-empty variable:

```bash
docker compose exec -T api sh -c 'test -n "${DB_PASSWORD:-}"'
```

The command returns exit code **0** when the variable has content, and **1** when empty or absent (it can also return another error code if `exec` itself fails). No secret value is printed. If a pipeline uses `set -e`, exit code 1 fails the job—expected behavior when the variable is required.

To check **presence only**:

```bash
docker compose exec -T api sh -c 'test "${DB_PASSWORD+x}" = x'
```

Check **container status first** so a failed `exec` is not mistaken for an absent variable. For example:

```bash
docker compose ps -a
```

If the service has stopped or the image lacks `sh`, handle the command execution error rather than concluding a secret is missing.

### 4.4. Limitations of the Check

Checking `present`/`non-empty` does not prove a secret has **the right value, is still valid, or has permission on external resources**. An expired token is still a non-empty string. When verifying that the application can connect successfully, prefer functional checks (such as a healthcheck verifying DB connectivity) and log only **success/failure** status, never credentials or error messages containing sensitive details.

## 5. Where Do Actual Variables Come From?

### 5.1. `environment` in Compose

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "development"
      RETRY_LIMIT: "3"
      OPTIONAL_FLAG: ""
    command: ["sleep", "3600"]
```

Keys under `environment` are passed into the container environment when Docker creates the container. `OPTIONAL_FLAG` exists but is empty. Quote string values whenever YAML might interpret them as booleans or numbers.

### 5.2. Service `env_file`

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "development"
    command: ["sleep", "3600"]
```

`runtime.env` supplies variables **to the container**. It differs from `.env` used by the Compose CLI to interpolate `${VAR}`, and also differs from the CLI `--env-file` parameter. If a variable appears in both `env_file` and `environment`, `environment` normally takes precedence. Matching variables from image `ENV` have lower precedence than explicit Compose runtime configuration.

**Note:** An `env_file` may hold sensitive data in plaintext. Do not commit it to public Git or print the entire file in logs. If the application supports secret files, use Compose secrets or an appropriate secret store instead of environment variables containing passwords.

### 5.3. `.env`/`--env-file` for Compose Interpolation

Example:

```dotenv
# .env
APP_MODE=staging
```

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose reads `APP_MODE` from the interpolation source and places it into `environment.APP_MODE`. If `.env` contains `DB_PASSWORD` but the service **never references or passes** it via a runtime mechanism, the container **does not automatically receive** `DB_PASSWORD` simply because the file exists on the host.

### 5.4. Image `ENV` and Runtime Overrides

A Dockerfile can declare `ENV APP_MODE=default`. The container inherits this default unless overridden by runtime config. Meanwhile:

```bash
docker compose run --rm -e APP_MODE=one-off api printenv APP_MODE
```

illustrates setting a variable for a **one-off container**. `printenv` here is used solely for the non-sensitive `one-off` value. It does not modify the service's running API container.

Similarly, `docker compose exec -e APP_MODE=diagnostic api ...` passes a variable to the **new exec process**, without changing PID 1's environment. Avoid `-e SECRET=value` with real secrets in commands if those arguments could end up in shell history, process listings, or logs.

## 6. A Running Container May Hold Stale Configuration

Suppose you edit `APP_MODE` or `runtime.env`, then run:

```bash
docker compose config --quiet
docker compose config
```

`docker compose config` can show the **new Compose model**, yet the running container was created **before** you edited the files. Running `docker compose exec` into the old container still sees that container's existing environment/config—it does not update automatically when YAML changes.

To apply environment changes to a service, you normally need to **recreate** the container with:

```bash
docker compose up -d api
```

Compose can recreate it when it detects configuration or image changes. When an explicit recreation is needed in a test environment, you can use `docker compose up -d --force-recreate api` after assessing the impact. Do not assume `docker compose restart api` applies new `environment`/`env_file` values.

**Caution:** Recreating a service can interrupt in-flight requests/workers and discard data stored in unmounted writable layers. In database stacks, ensure volumes/bind mounts are configured properly and understand clean shutdown behavior before acting.

### 6.1. `exec` Does Not Necessarily Reflect All of PID 1's Environment

Every process has its own environment. `docker compose exec` starts a new process based on the container's environment config, plus any overrides from `exec -e`. If PID 1 alters its own internal state after startup, an `exec` process does not automatically inherit those runtime mutations. Thus, checking presence via `exec` confirms **the environment configuration supplied to the container**, but does not by itself prove every library inside the real app is actively using a particular value.

Reading `/proc/1/environ` verbatim to "compare against PID 1" is discouraged: that data may contain credentials, and furthermore what the OS exposes there has caveats when a process modifies its own environment.

## 7. File-Based Secrets: Checking Mounts Without Reading Contents

Environment variables are not the only way applications receive secrets. Docker Compose provides a **secrets** mechanism to supply sensitive data to containers as files.

Illustrative example (never use real secrets in documentation):

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - api_key

secrets:
  api_key:
    file: ./api-key.txt
```

When running Compose on a Linux container, a secret named `api_key` is normally mounted at `/run/secrets/api_key` unless a different target is configured. It **does not automatically** create an `API_KEY` environment variable. The application must know how to read that file, for instance via a `--secret-file` flag or a non-sensitive variable such as `API_KEY_FILE=/run/secrets/api_key` if supported by the image.

### 7.1. Check File Existence, Readability, and Non-Empty Size

```bash
docker compose exec -T api sh -c '
  if [ ! -e /run/secrets/api_key ]; then
    echo "api_key: missing"
  elif [ ! -r /run/secrets/api_key ]; then
    echo "api_key: not-readable"
  elif [ ! -s /run/secrets/api_key ]; then
    echo "api_key: empty"
  else
    echo "api_key: present-readable-nonempty"
  fi
'
```

This command returns only **status**, never running `cat`, `head`, or placing secrets into shell history. `-e` tests path existence, `-r` tests readability for the user running the command, and `-s` tests whether file size is greater than zero. Not all shells and environments are identical; this example assumes the container has `/bin/sh` supporting those test flags.

**Limitation:** The user executing `exec` may differ from the application's user, so `readable` in a debug process does not guarantee the application has read permission. If troubleshooting permissions, identify the application process's user and test under that user's permissions rather than arbitrarily using root to force a check to pass. Local Docker Compose also differs in how it mounts file secrets compared to orchestrator secret management platforms.

### 7.2. Do Not Leak Paths and Secrets Through Debug Commands

The path `/run/secrets/api_key` in this lesson is merely **an illustrative name**. In an organization, secret names or mount layouts themselves may require restricted access. Avoid pasting directory listings of `/run/secrets` onto public tickets; report status only for the specific secret you are authorized to inspect.

## 8. Safe Practice Lab: Present, Empty, and Absent Variables

The lab below uses **dummy values only, not real credentials**. You will start an Alpine container, check variable states, and update configuration to see the difference between new configuration and an old container.

### 8.1. Prepare the Example Files

Create a dedicated directory `compose-safe-env-lab` with this structure:

```text
compose-safe-env-lab/
  compose.yaml
  runtime.env
```

`runtime.env`:

```dotenv
LAB_FAKE_SECRET=training-placeholder-only
LAB_FROM_ENV_FILE=yes
```

`training-placeholder-only` is intentionally harmless text—**never use real tokens/passwords**. In production environments, never store credentials in examples or source control.

`compose.yaml`:

```yaml
name: compose-safe-env-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "development"
      LAB_EMPTY: ""
      LAB_DISABLED: "false"
    healthcheck:
      test: ["CMD-SHELL", "test -d /tmp"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Explanation:

- `LAB_FAKE_SECRET` and `LAB_FROM_ENV_FILE` come from the service's `env_file`.
- `APP_MODE`, `LAB_EMPTY`, and `LAB_DISABLED` come from `environment`.
- `LAB_EMPTY` exists as an empty string; `LAB_NOT_DEFINED` is intentionally **undeclared**.
- The healthcheck merely checks that `/tmp` exists, not real API readiness.
- `sleep 3600` keeps the container alive to practice `exec`.

### 8.2. Start Up and Inspect Only Public Variables

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose exec -T app printenv APP_MODE
```

`printenv APP_MODE` in the lab is expected to return `development`. Because this is a **public value**, printing it for comparison is appropriate. Never substitute a real password variable for `APP_MODE` when reusing the command.

### 8.3. Check Variable Presence/Absence Without Printing Values

```bash
docker compose exec -T app sh -c 'test "${LAB_FAKE_SECRET+x}" = x && echo "LAB_FAKE_SECRET: present"'
docker compose exec -T app sh -c 'test -n "${LAB_FAKE_SECRET:-}" && echo "LAB_FAKE_SECRET: non-empty"'
docker compose exec -T app sh -c 'test "${LAB_EMPTY+x}" = x && echo "LAB_EMPTY: present"'
docker compose exec -T app sh -c 'test -z "${LAB_EMPTY:-}" && echo "LAB_EMPTY: empty"'
docker compose exec -T app sh -c 'test "${LAB_NOT_DEFINED+x}" != x && echo "LAB_NOT_DEFINED: absent"'
```

Expect all five commands to print the right **status** at the end of the line, without printing `training-placeholder-only`. When you only need the exit code of a condition, run `test ...` alone without `echo`.

### 8.4. Demonstrate That the Old Container Does Not Pick Up New Variables Automatically

In `runtime.env`, change:

```dotenv
LAB_FROM_ENV_FILE=yes
```

to:

```dotenv
LAB_FROM_ENV_FILE=updated
```

Do not run `up` right away. If you run:

```bash
docker compose exec -T app printenv LAB_FROM_ENV_FILE
```

the **running** container typically still prints `yes`, because variables were fixed when the container was created. This value is non-sensitive, so printing it in the lab is safe.

Then recreate the service:

```bash
docker compose up -d --force-recreate app
docker compose exec -T app printenv LAB_FROM_ENV_FILE
```

The new output is expected to be `updated`. In real projects, do not use `--force-recreate` indiscriminately, as it can cause downtime or affect unmounted data.

### 8.5. Clean Up Resources

```bash
docker compose down
```

This stops and removes containers and networks belonging to the lab project; images may remain cached. The lab creates no named volumes. For stacks containing PostgreSQL and persistent data, do not automatically append `--volumes` to cleanup commands.

## 9. Reading Logs and Using Healthchecks Without Leaking Information

### 9.1. Healthchecks Should Return Only Minimal Operational Status

Real applications may test connectivity to a database, queue, or dependent service. Healthchecks should consume variables/secrets **without printing** them, returning exit code 0 on success and nonzero on failure.

Illustrative example checking only that a required variable has a value:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      REQUIRED_SETTING: "configured"
    command: ["sleep", "3600"]
    healthcheck:
      test: ["CMD-SHELL", "test -n \"$$REQUIRED_SETTING\""]
      interval: 10s
      timeout: 3s
      retries: 3
```

`$$REQUIRED_SETTING` is crucial: inside `compose.yaml`, `$$` preserves the `$` so **the container shell** expands the variable instead of Compose interpolating from the host shell. `test` itself prints nothing. **However**, healthy status in this example only means the variable is non-empty; it does not prove real connectivity or a valid token.

For healthchecks using credentials, avoid commands containing literal credentials or commands that might print headers, response bodies, or access details. Failed healthcheck output can be stored in health-status metadata and viewed by anyone with inspect permissions.

### 9.2. Application Logs Can Accidentally Contain Secrets

`docker compose logs` surfaces whatever the application writes out. If an app logs a URL containing a password, dumps the entire environment, or prints an exception containing a token, logs become sensitive data. Therefore:

- Never paste raw logs automatically into public issues.
- Restrict log access and configure masking/redaction at the source and in log collection pipelines.
- When reporting errors, describe error types, timestamps, status codes, service names, and verification steps rather than copying credentials.
- If you suspect a secret was ever logged or pushed to a registry, execute incident response and rotate the credential—do not merely clear recent logs.

## 10. Common Misconceptions and Frequent Scenarios

| Symptom | Possible Cause | Safe Check |
|---|---|---|
| `docker compose config` shows the variable, yet container reports it missing | Stale container, variable only used for interpolation, or runtime config did not pass it | Check the exact service, `environment`/`env_file`, and `present` check in the container |
| `.env` has `DB_PASSWORD`, yet `exec` reports absent | `.env` mainly supplies interpolation values, not automatic injection | Check if the service has `environment: DB_PASSWORD: "${DB_PASSWORD}"` or a proper runtime mechanism; avoid printing values |
| `LAB_EMPTY` reports present, yet non-empty fails | Variable exists as an empty string | Distinguish `${VAR+x}` from `-n "${VAR:-}"` |
| `exec -T api sh -c ...` says service is not running | Container PID 1 exited, service is not `up`, or is restarting | `docker compose ps -a`, inspect logs over a secure channel |
| `sh: not found` | Minimal image has no shell | Use existing binaries/healthchecks or suitable debug tools; do not arbitrarily install shells in production |
| After editing `runtime.env`, `exec` still sees old config | Container was not recreated | Run appropriate `docker compose up -d`; verify after recreate |
| Secret file exists, yet app reports permission denied | App user differs from debug user; mount permissions wrong | Test readability as the application user without opening the file |
| `printenv APP_MODE` differs from what the real app uses | App may mutate its own state or read a different config source | Inspect app logic, startup flags, and config mechanisms rather than inferring from one debug process |
| CI leaks tokens in logs | Dumping environment, `docker compose config --environment`, or shell trace | Stop dumping, redact, assess and rotate credentials |
| Healthcheck is healthy, yet DB login fails | Check only verified variable presence or TCP reachability, not authentication | Use functional healthchecks without printing secrets |
| Variable exists, yet credentials fail | Non-empty string does not mean valid token | Verify auth/permissions via app operation returning only status codes |

### 10.1. Short Decision Tree

```text
Application reports missing/wrong configuration?
   |
   +-- Is the container running? -- No --> ps -a / logs, troubleshoot startup error
   |
   +-- Yes --> Is the variable supplied via environment or secret file?
                |
                +-- Environment --> check present / empty / non-empty
                |                      |
                |                      +-- Missing --> check env_file,
                |                      |               environment, interpolation sources,
                |                      |               recreate timing
                |                      |
                |                      +-- Present --> check app, permissions,
                |                                      valid endpoint/credential
                |
                +-- Secret file --> check path/permission/non-empty
                                      |
                                      +-- Valid at file level --> check
                                          whether app is configured to read that file
```

## 11. Security Checklist Before Logging or Sharing Results

- [ ] I know the exact **service/project/context** and running container I am authorized to inspect.
- [ ] I only need `present`/`absent`/`non-empty` status or exit codes, never the secret value itself.
- [ ] I do not run `env`, `printenv SECRET`, raw `docker inspect`, or `docker compose config --environment` and publish the output.
- [ ] I distinguish interpolation `.env`, service `env_file`, `environment`, and image `ENV`.
- [ ] When new variables are added or env files change, I know whether the container needs recreating.
- [ ] I do not confuse an `exec` process's environment with every runtime change inside PID 1.
- [ ] For file-based secrets, I verify only existence/readability/non-empty size under the right user, never `cat` the file.
- [ ] Healthchecks never print credentials or embed literal tokens in commands.
- [ ] CI scripts do not dump the full environment, enable shell tracing around secrets, or leak values into artifacts.
- [ ] If a secret leaked via logs/screenshots/issues/images, I revoke or rotate it per security procedures.

**Self-Check Questions**

1. Why is `docker compose exec api env` a risky check when a container holds secrets?
2. How do `${VAR+x}` and `${VAR:-}` behave differently if `VAR` exists with an empty value?
3. Why does having a password in `.env` not guarantee the container receives that password variable?
4. Why can `docker compose config` display the new environment while an `exec` session in a running container still sees the old value?
5. Why does `test -s /run/secrets/api_key` not prove that the API key is still valid?
6. When checking a secret file, why should the user running `exec` match the application's user?
7. Does `docker compose exec -e X=1 api ...` change PID 1's environment?
8. When should you run a functional healthcheck instead of checking only variable presence?

## Official References

- [Compose file reference — environment and env_file](https://docs.docker.com/reference/compose-file/services/#environment)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Compose file reference — Healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)

**Remember:** Distinguish **Compose interpolation sources**, **the environment supplied at container creation**, **actual process environments**, and **runtime secret files**. During troubleshooting, prefer **status or exit-code** checks, never dumping all environment variables or credential values. Only after confirming configuration delivery should you verify application behavior and dependencies with protected logging.
