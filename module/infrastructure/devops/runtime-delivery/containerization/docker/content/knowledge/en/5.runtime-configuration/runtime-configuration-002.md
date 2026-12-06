# Declaring Environment Variables with -e and --env-file

A Docker image can run in development, testing, or production environments with different configurations. Instead of editing code or rebuilding the image every time you want to change the log level, service URL, or feature flags, you can pass **environment variables** to the process running inside the container. Two common ways using the Docker CLI are the `-e` (or `--env`) flag and `--env-file`.

This lesson belongs to the **Runtime Configuration** chapter of the Docker module, building on knowledge of Docker Engine, images, and container lifecycle. Understanding syntax, variable sources, and inspection methods makes it easier to deploy applications with Dockerfile, Docker Compose, configuration management, resource limits, and supply chain security.

> **Scope:** Examples use Linux containers with the `busybox:1.36` image and mock data. Docker commands work with a running Docker Engine or Docker Desktop and an account authorized to use the Docker CLI.

## 1. What Are Environment Variables in a Container?

Environment variables are **name = value** pairs passed into a process's environment. A program can read these variables to decide its behavior without modifying the image.

| Example variable | Application-defined purpose | Sample value |
| --- | --- | --- |
| `APP_MODE` | Select environment | `development`, `staging`, `production` |
| `LOG_LEVEL` | Set logging verbosity | `debug`, `info`, `warn` |
| `API_BASE_URL` | External API address | `https://api.example.invalid` |
| `WORKER_COUNT` | Worker count parsed by the application | `4` |
| `ENABLE_REPORTS` | Feature flag interpreted by the application | `true` |

Docker passes **character strings** into the process; it does not automatically coerce `4` into a number or `true` into a Boolean. The application is responsible for reading, validating values, providing defaults, and rejecting invalid configuration.

```mermaid
flowchart LR
    A["Dockerfile ENV: image defaults"] --> D["Container environment configuration"]
    B["docker run --env-file: values from file"] --> D
    C["docker run -e: direct values or from shell"] --> D
    D --> E["Application process reads environment"]
```

Distinguish three scopes:

1. **Shell/host:** variables existing in the process invoking the Docker CLI; not all of them are automatically forwarded into the container.
2. **Container configuration:** stored by the Engine when creating the container, visible via `docker inspect`.
3. **Application inside the container:** the program may use or ignore the variables passed in. A variable's presence does not prove the corresponding feature is active.

When Docker commands use a **remote context**, files and shell variables are still read by the Docker CLI on **the machine running the command**; the necessary values are sent to Docker Engine over the API.

## 2. Using -e and --env to Pass Individual Variables

Basic syntax:

```text
docker run [OPTIONS] -e VAR_NAME=VALUE IMAGE [COMMAND] [ARG...]
docker run [OPTIONS] --env VAR_NAME=VALUE IMAGE [COMMAND] [ARG...]
```

Docker options like `-e` and `--env-file` must appear **before the image name**. Use multiple `-e` flags when passing multiple variables.

### 2.1. Assigning values directly

```bash
docker run --rm -e APP_MODE=development -e LOG_LEVEL=debug busybox:1.36 env
```

The `env` program prints the process's environment variables inside the container. Output will include:

```text
APP_MODE=development
LOG_LEVEL=debug
```

Other variables such as `PATH` or `HOSTNAME` may also appear because the image and Docker can provide variables too. `--rm` only automatically removes the container object when the process exits; the pulled image can still remain.

For values containing spaces, quote according to your terminal syntax so the entire name-and-value pair is **one argument**:

```bash
docker run --rm -e "APP_MESSAGE=Hello Docker" busybox:1.36 env
```

In this example, Bash/PowerShell passes `Hello Docker` to Docker without the outer double quotes. For special characters like `$`, `!`, or nested quotes, escaping syntax depends on the shell in use.

### 2.2. Passing variables already set in the shell

Write `-e VAR_NAME` **without an equals sign** to tell the Docker CLI to take the value of the same-named variable from the CLI's own environment.

On Linux/macOS with Bash:

```bash
export APP_REGION=ap-southeast-1
docker run --rm -e APP_REGION busybox:1.36 env
```

In PowerShell:

```powershell
$env:APP_REGION = "ap-southeast-1"
docker run --rm -e APP_REGION busybox:1.36 env
```

Output includes `APP_REGION=ap-southeast-1`. If the variable **does not exist in the CLI environment**, `-e APP_REGION` leaves the variable **unset** inside the container. Do not confuse this with setting an empty string.

| Declaration | Result |
| --- | --- |
| `-e APP_REGION=eu-west-1` | Value is `eu-west-1` |
| `-e APP_REGION=` | Variable exists with **empty string** |
| `-e APP_REGION` and shell has variable | Takes current value from shell |
| `-e APP_REGION` and shell lacks variable | Variable is **unset**, even if the image defines a default with the same name |
| Omit `-e APP_REGION` | Uses image default if present; otherwise usually absent |

**Note:** `-e PORT=8080` does not open a network port. The application must read this variable and listen on the matching port; Docker still needs port-publishing configuration `-p` if external callers need to access the service via a host port.

## 3. Using --env-file to Pass Multiple Variables

When configuring many variables, placing them in a text file is easier to manage and reuse. Create `runtime.env` with a text editor containing:

```dotenv
# Demo configuration, contains no secrets
APP_MODE=staging
LOG_LEVEL=info
API_BASE_URL=https://api.example.invalid
WORKER_COUNT=2
ENABLE_REPORTS=false
EMPTY_VALUE=
```

From the directory containing the file, run:

```bash
docker run --rm --env-file ./runtime.env busybox:1.36 env
```

The Docker CLI opens the file at the specified path, parses the variables, and sends the configuration to the Engine. **The `runtime.env` file is not automatically mounted into the container.** If the application needs to *read that file directly*, configure a bind mount/volume or another configuration-file mechanism.

### 3.1. Syntax rules for `docker run` env files

```text
# Comment starts at the beginning of a line
NAME=value
NAME_EMPTY=
NAME_FROM_HOST
```

Rules to remember:

- Each line declares one variable; blank lines are ignored.
- Lines starting with `#` are comments. A `#` anywhere else on a line is treated as **part of the value**: `COLOR=blue # note` includes ` # note`.
- `NAME=value` assigns string `value`; `NAME=` assigns an **empty string**.
- `NAME` without `=` takes the value from the host shell; if absent on the host, the variable is unset.
- Files for `docker run --env-file` **do not interpolate** `${OTHER_VAR}` expressions: values containing dollar signs and braces are passed literally.
- Do not apply shell quoting rules to the file. For example, `LABEL="hello world"` makes both quotation marks part of the value with `docker run --env-file`; for a value without quotes, write `LABEL=hello world`.
- Do not write `export NAME=value` in a Docker CLI `--env-file` file. Write only the variable name and value.

| Line content | Effective value received | Common pitfall |
| --- | --- | --- |
| `APP_MODE=production` | `production` | Direct assignment |
| `EMPTY_VALUE=` | Empty string | Variable exists |
| `APP_REGION` | From shell or unset | Different from a line with `=` |
| `MESSAGE=hello world` | `hello world` | Spaces are part of the value |
| `MESSAGE="hello world"` | `"hello world"` | Quotes remain inside the value |
| `COLOR=blue#7` | `blue#7` | `#` is not an inline comment |
| `URL=${BASE_URL}/v1` | `${BASE_URL}/v1` | Does not expand `BASE_URL` |

Save the file in UTF-8 and name variables simply using uppercase letters, digits, and underscores, not starting with a digit. For values containing control characters or multiple lines, consider passing them via separate files/secrets instead of cramming them into one env-file line.

### 3.2. Where is the file path read from?

```bash
docker run --rm --env-file ./config/runtime.env busybox:1.36 env
```

Relative paths are resolved against **the Docker CLI's current working directory**. The file must exist and the CLI must have read permissions. With a Docker context pointing to a remote Engine, the file still lives on **the machine running the CLI**, not on the server running the daemon.

`docker run` **does not automatically load** a file named `.env` in the working directory. To use it, specify `--env-file ./.env` explicitly. This differs from some default behaviors of Docker Compose.

## 4. Precedence Between Dockerfile ENV, --env-file, and -e

Suppose the application's Dockerfile provides defaults:

```dockerfile
FROM busybox:1.36
ENV APP_MODE=production
ENV LOG_LEVEL=warn
CMD ["env"]
```

A `runtime.env` file declares:

```dotenv
APP_MODE=staging
LOG_LEVEL=info
```

Then the run command adds:

```bash
docker run --rm \
  --env-file ./runtime.env \
  -e LOG_LEVEL=debug \
  busybox:1.36 env
```

The command above runs the `busybox:1.36` image directly; with the variables from the file, the result is `APP_MODE=staging`, `LOG_LEVEL=debug`. If you replace the image with an image built from the example Dockerfile, the precedence logic remains the same.

| Value source | Priority in `docker run` | Purpose |
| --- | --- | --- |
| `-e` or `--env` | Higher than the sources below | Override a few values at runtime |
| `--env-file` | Overrides same-named `ENV` in the image | Per-environment configuration |
| `ENV` in Dockerfile | Default when not overridden | General image configuration |

Multiple `--env-file` flags can be passed in the same command: for duplicate variable names, the value from the file processed later typically replaces the earlier value. Avoid defining the same variable in too many places, which makes tracing difficult. For `-e KEY` without an equals sign, the value from the shell (or unset status) can replace even the image's `ENV` default.

Do not confuse the `ARG` instruction with `ENV`: `ARG` is primarily a **build-time** variable and is not automatically present in the container process environment; `ENV` is stored as a default in the image and applies to containers created from that image unless overridden.

## 5. Inspecting the Environment and Understanding Configuration Lifecycle

### 5.1. Inspecting a running container

After creating `runtime.env` from Section 3, try:

```bash
docker run -d --name env-demo \
  --env-file ./runtime.env \
  -e LOG_LEVEL=debug \
  busybox:1.36 sleep 3600

docker exec env-demo printenv APP_MODE
docker exec env-demo printenv LOG_LEVEL
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' env-demo
```

The two `printenv` commands print `staging` and `debug` respectively. The `.Config.Env` field stores the environment variables configured by the Engine when creating the container.

**Use only mock data when printing the full environment:** `docker inspect`, `env`, or `printenv` can expose real passwords/tokens if you passed them in.

### 5.2. Does editing runtime.env and running docker restart apply changes?

**No.** The Docker CLI reads `--env-file` **when creating the container**. Editing the file afterward does not alter variables stored in the container, and `docker restart` only stops and restarts **that same container** with its old configuration.

With `env-demo` running, try changing `APP_MODE` in the file to `production` and running:

```bash
docker restart env-demo
docker exec env-demo printenv APP_MODE
```

The value is still `staging`. To pick up the new value, you must recreate the container with the edited file. Clean up the test container first:

```bash
docker stop env-demo
docker rm env-demo
```

Then recreate `env-demo` with the same `docker run -d --name env-demo --env-file ./runtime.env busybox:1.36 sleep 3600` command, and read the new variable. In real applications, place persistent data on a named volume or bind mount to avoid losing data stored only in the writable layer when deleting the old container.

### 5.3. docker exec -e only affects the new process

Assuming `env-demo` is still running:

```bash
docker exec -e LOG_LEVEL=trace env-demo printenv LOG_LEVEL
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' env-demo
```

`docker exec -e` sets variables only for **the new process** executed in the container; it does not modify the existing environment of the main application process and does not modify `.Config.Env`.

## 6. Differences from Docker Compose and .env Files

Three commonly confused concepts:

| Usage | Who reads the file? | Purpose |
| --- | --- | --- |
| `docker run --env-file ./runtime.env` | `run` command in Docker CLI | Sends variables **directly into the container** |
| `docker compose --env-file ./stage.env up` or default `.env` | Docker Compose CLI | Supplies values to **interpolate** `${VAR}` expressions in Compose configuration |
| `env_file: ./runtime.env` in `compose.yaml` | Docker Compose processing service | Injects variables from the file into **the service's container** |

Example:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "env && sleep 30"]
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: debug
```

With Compose, `environment` overrides same-named variables from `env_file`. Compose interpolation is more flexible than `docker run --env-file`: when `.env` contains `IMAGE_TAG=1.36`, `image: "busybox:${IMAGE_TAG}"` can use that value to pick the image, but **it does not mean `IMAGE_TAG` automatically enters the application environment**.

Compose has its own precedence rules when combining shell, `.env`, Compose `--env-file`, service `env_file`, `environment`, and `docker compose run -e`. Do not apply `docker run` CLI precedence verbatim to every Compose scenario.

Inspect the interpolated Compose model using:

```bash
docker compose config
```

Only share this configuration output with authorized personnel because it may include sensitive variables.

## 7. Keeping Configuration Safe When Passing Variables

Environment variables are convenient for **non-sensitive configuration**, but they are not a completely secure secret store:

- Data passed via `-e` or `--env-file` can be read via `docker inspect` by anyone with access to Docker Engine.
- Passwords written directly on the command line risk appearing in shell history, CI logs, or process-monitoring tools.
- Env files containing secrets can be committed to Git, sent by mistake, backed up, or logged. For real files, enforce strict permissions and exclude them from version control; `.gitignore` alone cannot protect data that was already committed.
- Applications, debug commands, or crash reports may print the environment to logs. Avoid dumping the entire environment in production.

For passwords, tokens, private keys, and sensitive data, prefer platform **secret management** solutions (such as Docker/Compose secrets in supported environments or an external secret manager), combined with least-privilege access and rotation mechanisms. Also avoid putting secrets into `ENV` or `ARG` in a Dockerfile so they do not leave traces in images or build history.

**Useful deployment practices:**

1. Document required variables, names, meanings, expected types, default values, and valid ranges.
2. Validate configuration at application startup and emit clear errors if required variables are missing.
3. Pass only necessary variables, separating shared configuration from per-environment configuration.
4. Recreate containers when changing runtime variables; protect data with appropriately scoped volumes.
5. Restrict Docker socket/API permissions and do not expose real environment values in public logs.

## 8. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `open ./runtime.env: no such file or directory` | File is not in the CLI's current directory | Check working directory and `--env-file` path |
| Variable does not appear | Flag omitted, typo in name, `-e NAME` but host lacks variable | Check container run command, shell env, `docker inspect` |
| Variable has empty value | `NAME=` set or host shell value is empty | Distinguish unset vs. empty string |
| Value has unwanted quotes | Used `NAME="value"` in a Docker CLI env-file | Remove outer quotes when unnecessary |
| Value still contains `${OTHER}` | Expected `docker run` env-file to interpolate like Compose | Prepare full values before invoking Docker |
| Variable includes `# note` | Placed comment to the right of value in env-file | Move comments onto their own lines starting with `#` |
| Duplicate names, unexpected value | Combined `-e`, `--env-file`, and `ENV` | Trace each source by precedence |
| Edited file but container values unchanged | Existing container does not re-read env-file | Recreate container; `docker restart` is insufficient |
| `DB_HOST` is set but database connection fails | DNS/network, hostname, port, or service permissions wrong | Check network, service discovery, app logs, and firewall |
| Put `-e` after the image name | Docker treats it as an argument to the container program | Put Docker options **before `IMAGE`** |

Command with **misplaced options**:

```bash
docker run --rm busybox:1.36 -e APP_MODE=production env
```

After `busybox:1.36`, Docker treats the following tokens as command/arguments inside the container; in the example above, the intended command may not exist. Correct command:

```bash
docker run --rm -e APP_MODE=production busybox:1.36 env
```

## 9. Comprehensive Practice and Self-Check

### Practice Exercises

1. Create `runtime.env` from Section 3 with mock variables; run `docker run --rm --env-file ./runtime.env busybox:1.36 env`. Observe `APP_MODE`, `LOG_LEVEL`, and `EMPTY_VALUE`.
2. Add `-e LOG_LEVEL=trace` to the command; predict and verify which value takes precedence.
3. In Bash, run `export APP_REGION=ap-southeast-1` followed by `docker run --rm -e APP_REGION busybox:1.36 env`. Try unsetting the host variable to observe the difference between unset and empty string.
4. Add `RAW_URL=${API_BASE_URL}/v2` to the file. Check why the value is not interpolated.
5. Create container `env-demo`, modify `runtime.env`, try `docker restart env-demo`, and compare with recreating the container.
6. Stop and remove `env-demo` with `docker stop env-demo` and `docker rm env-demo` when finished.

### Questions

1. When should you use a few `-e` flags, and when should you use `--env-file`?
2. How do `-e FEATURE`, `-e FEATURE=`, and `-e FEATURE=true` differ if the host does not have `FEATURE` set?
3. A Dockerfile declares `ENV LOG_LEVEL=warn`, the env file contains `LOG_LEVEL=info`, and the run command has `-e LOG_LEVEL=debug`: which value does the application receive?
4. Does the env file reside on the CLI machine or the Docker daemon host when the context points to a remote server?
5. Why does `docker restart` not pick up new changes in `runtime.env`?
6. Why does `PORT=8080` not mean publishing a port?
7. State the differences among Compose's default `.env` file, a service's `env_file` attribute, and `docker run --env-file`.
8. Why should you not put API keys and production passwords into `-e`, env files in repositories, or `ENV` in a Dockerfile?

## References

- [Docker CLI — docker container run, Set environment variables](https://docs.docker.com/reference/cli/docker/container/run/#set-environment-variables--e---env---env-file): syntax for `-e`, `--env-file`, host variables, comments, and basic rules.
- [Docker Engine — Running containers / Environment variables](https://docs.docker.com/engine/containers/run/#environment-variables): default variables and passing parameters.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): image defaults, distinguishing `ENV` and `ARG`.
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, `env_file`, and differences from `docker run`.
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): how Compose handles `.env` and `${VAR}` substitution.
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): Compose's own precedence order.
- [Docker Engine — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Docker secrets mechanism for sensitive data.
