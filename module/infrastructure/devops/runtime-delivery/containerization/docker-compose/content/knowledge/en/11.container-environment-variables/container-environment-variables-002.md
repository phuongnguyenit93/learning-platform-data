# Container Environment Variables

## Passing Variables via `env_file` and Distinguishing It from `.env` Used for Interpolation

A multi-container application typically requires environment-specific configuration: host access ports, database/cache addresses, application names, log modes, and feature flags. Docker Compose supports several ways to supply configuration values, among which two names are very easily confused: **.env** and **env_file**.

**Core point:** The **.env** file automatically loaded by the Docker Compose CLI in the project context primarily supplies values for **interpolating `${VAR}` expressions in the Compose configuration**. By contrast, the **env_file** field under a service reads **KEY=VALUE** pairs from a file and **passes them as environment variables to that service's container**. They can reference the same physical file if declared to do so, but they perform two distinct jobs.

This lesson belongs to the **Container Environment Variables** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Throughout the module, learners build stacks with services, networks, volumes, healthchecks, and dependencies, gradually advancing to secrets configuration, persistent data, reproducible development/integration-testing environments, and operational troubleshooting.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **variable interpolation in Compose** and **actual environment variables present inside the container**.
2. Declare **services.<service-name>.env_file** to load runtime configuration from one or more files.
3. Understand the default role of **.env** and how the **--env-file** CLI option changes the interpolation source.
4. State the precedence rules between **environment** and **env_file** within the same service, as well as the ordering of multiple **env_file** entries.
5. Verify values using **docker compose config**, **docker compose exec**, and application results.
6. Troubleshoot common errors: missing files, wrong paths, mismatched variable names, overridden values, empty interpolation results, and updating a file without the container picking up the changes.
7. Understand why **env_file is not a secrets store** and when a dedicated secrets mechanism is required.

### 2. Two Separate Stages: Compose Builds the Config, the Container Receives Its Environment

The process can be divided into two stages:

~~~mermaid
flowchart TB
    Shell["Shell variables running docker compose"] --> Interpolation
    DotEnv["CLI .env / --env-file"] --> Interpolation["Compose interpolates ${VAR}"]
    Compose["compose.yaml"] --> Interpolation
    Interpolation --> Effective["Effective Compose configuration"]
    ServiceFile["services.api.env_file: config/app.env"] --> Runtime["api container environment"]
    Effective --> Runtime
    Runtime --> App["Application process reads os.environ"]
~~~

In the **interpolation** stage, Compose replaces expressions such as **${HOST_PORT:-8080}** with values found in the environment running Compose (following the corresponding precedence order). Interpolated values can appear in **ports**, **image**, **environment**, or another attribute. This happens before Docker creates the container.

In the **container creation** stage, Compose collects variables declared for each service, such as **environment** and **env_file**, to pass to the process inside the container. A variable that exists only in the **.env** file does not automatically appear inside the container unless declared to be passed in.

A very short example:

~~~dotenv
# .env
HOST_PORT=8088
PROJECT_LABEL=from-project-env
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    environment:
      APP_LABEL: "${PROJECT_LABEL:-unknown}"
~~~

In this hypothetical example, Compose uses **HOST_PORT** to generate the published port configuration **8088:8000**, and **APP_LABEL** is passed into the container with the value **from-project-env**. The **HOST_PORT** variable itself is not passed to the container unless you declare **HOST_PORT** in **environment** or **env_file**.

### 3. Comparing Four Common Mechanisms

| Mechanism | Where Declared | Primary Purpose | Automatically Passes All Variables to Container? |
|---|---|---|---|
| Default **.env** of Compose CLI | File usually next to the project / located by CLI per execution context | Supplies variables for **${VAR}** during Compose interpolation | **No** |
| **docker compose --env-file file.env ...** | Option on the **Compose CLI command** | Specifies the variable source used for Compose interpolation instead of default file lookup | **No** |
| **services.api.env_file** | Property of a service in **compose.yaml** | Reads **KEY=VALUE** pairs and loads them into **the service's environment** | **Yes, for the declared service** |
| **services.api.environment** | Property of a service in **compose.yaml** | Directly specifies or interpolates runtime variables for the service | **Yes, for the declared keys** |

When referring to **.env**, distinguish between the **filename** and its **role**. You can certainly declare:

~~~yaml
services:
  api:
    image: nginx:alpine
    env_file:
      - ./.env
~~~

In that case, the file named **.env** can be used by the Compose CLI for interpolation and also read by the service's **env_file** field to pass variables into the container. This is the result of **two independent mechanisms**, not an automatic rule that "every `.env` file gets injected into the container."

### 4. Format and Paths of `env_file`

Single-file configuration:

~~~yaml
services:
  api:
    image: example/api:dev
    env_file: ./config/api.env
~~~

Or multiple files:

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/common.env
      - ./config/local.env
~~~

In list form, files are read from top to bottom; **a value defined in a later file overrides the value with the same name from an earlier file**. If the service also declares **environment** with the same variable name, **environment** takes higher precedence than **env_file**, even when the value is set to an empty string.

Example contents of **config/api.env**:

~~~dotenv
APP_NAME=demo-api
APP_MODE=development
CACHE_HOST=cache
CACHE_PORT=6379
FEATURE_ENABLED=false
EMPTY_VALUE=
~~~

The environment variables received by the container process have **string values**. For example, **FEATURE_ENABLED=false** is the string **"false"**; the application must parse it into a boolean itself if needed. The **=** in **EMPTY_VALUE=** represents a variable with an empty-string value.

For relative paths such as **./config/api.env**, Compose resolves service-level **env_file** paths relative to the associated Compose file's location (in single-file practice, the directory containing **compose.yaml**). Do not confuse this with **--env-file** passed on the command line: the CLI option's path is generally resolved from **the working directory where the command is run**. In the lab, all commands are run from the root directory so both resolve unambiguously.

Env files typically use **KEY=VALUE** lines and may contain comments and blank lines. Rules for quotes, whitespace, **#**, and interpolation inside env file contents follow Compose's parser; do not assume identical behavior to shell **source**. If a value contains special characters or you want to keep literal **$** characters, check how your Compose version handles quoted values or the **format: raw** feature when supported. For regular configuration, prefer clear, simple values and verify the runtime result.

### 5. Practical Precedence Rules

There are **two types of precedence** to distinguish.

**Precedence for Compose interpolation:** variables from the shell environment running the command generally take higher precedence than values with the same name in the **.env** file. Depending on how **--env-file** is invoked, directory locations, and loaded files, the underlying value source may vary. Therefore, when a **${HOST_PORT}** receives an unexpected value, inspect both shell variables and the actual input files used by the CLI.

**Precedence for environment variables inside the container:** within the same service, **environment** overrides values of the same name from **env_file**. With multiple **env_file** entries, values from files listed later override earlier ones. In **docker compose run -e** operations, values from **-e** take precedence over the service configuration for that one-off container.

Example:

~~~dotenv
# config/common.env
APP_MODE=common
APP_NAME=demo
~~~

~~~dotenv
# config/local.env
APP_MODE=local-file
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/common.env
      - ./config/local.env
    environment:
      APP_MODE: "compose-environment"
~~~

Final result inside the container: **APP_NAME=demo** and **APP_MODE=compose-environment**. If you remove the **APP_MODE** key from **environment**, the value from the last file will be **local-file**.

Do not use this ordering to infer that variables in **env_file** automatically supply values for **${APP_MODE}** expressions appearing elsewhere in **compose.yaml**. Compose interpolation uses CLI sources; **env_file supplies runtime variables for the service**. To share one value for both purposes, provide it explicitly in the appropriate interpolation source and runtime source, or interpolate it into an **environment** key.

### 6. Lab: API Receiving `env_file`, Compose Reading `.env`, and Redis as a Dependency

We will build a two-service stack:

- **api:** Python HTTP API built from a Dockerfile. This service reads **config/api.env** via **env_file**, and receives additional variables declared with **environment**.
- **cache:** Redis using a prebuilt image, sharing the default network with API, with a healthcheck and a named volume.
- **.env:** provides **HOST_PORT** and **PROJECT_LABEL** for Compose interpolation expressions.

The lab is designed to trace **each variable's path**, without letting a variable pass ambiguously through multiple mechanisms.

#### 6.1. Requirements and Structure

You need a running Docker Engine, Docker Compose v2, an editor, a terminal, network access to pull images/base images on the first run, and TCP port **8088** free on the host machine.

~~~bash
docker version
docker compose version
docker info
~~~

Create the **compose-env-lab** directory:

~~~text
compose-env-lab/
├── compose.yaml
├── .env
├── .gitignore
├── config/
│   └── api.env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Run all Compose commands below **inside the `compose-env-lab` directory**, where **compose.yaml** and **.env** reside.

#### 6.2. Create `.env` for Compose Interpolation

Contents of **.env**:

~~~dotenv
HOST_PORT=8088
PROJECT_LABEL=from-dotenv
PROJECT_ONLY=not-sent-to-container
~~~

Purpose:

- **HOST_PORT** will substitute the expression in **ports**.
- **PROJECT_LABEL** will be interpolated into a runtime variable because we **explicitly** reference it in **environment**.
- **PROJECT_ONLY** is placed in **.env** without being passed into any service. In the lab, the application will prove that this variable **does not exist inside the API container**.

#### 6.3. Create a Dedicated `env_file` for the API

Contents of **config/api.env**:

~~~dotenv
APP_NAME=from-service-env-file
APP_MODE=from-env-file
FILE_ONLY=visible-in-api
APP_FLAG=false
EMPTY_VALUE=
CACHE_HOST=cache
CACHE_PORT=6379
~~~

These are values intended for **the process inside the API container**. Redis is accessed by its service name **cache** on the Compose network; the application does not use **localhost:6379** because **localhost** inside API points to the API container itself.

To avoid accidentally committing local config or secrets to Git, you can use the following **.gitignore**:

~~~gitignore
.env
config/*.env
~~~

In team projects, you can commit template files such as **.env.example** and **config/api.env.example** containing only variable names and sample values; each environment creates its own real config files. **env_file is not a secret store**: if a file contains real credentials, set proper permissions and protect its lifecycle per project policy.

#### 6.4. Write an API to Inspect the Environment and Check Redis Connectivity

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


DISPLAY_KEYS = (
    "APP_NAME",
    "APP_MODE",
    "FILE_ONLY",
    "APP_FLAG",
    "EMPTY_VALUE",
    "CACHE_HOST",
    "CACHE_PORT",
    "PROJECT_LABEL",
)


def ping_cache():
    host = os.environ["CACHE_HOST"]
    port = int(os.environ["CACHE_PORT"])
    with socket.create_connection((host, port), timeout=2) as connection:
        connection.settimeout(2)
        connection.sendall(b"*1\r\n$4\r\nPING\r\n")
        return connection.recv(64).startswith(b"+PONG\r\n")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            cache_ok = ping_cache()
        except (OSError, ValueError, KeyError) as error:
            self.log_error("Cache unavailable: %s", error)
            cache_ok = False

        if self.path == "/health":
            return self.respond(
                200 if cache_ok else 503,
                {"status": "ok" if cache_ok else "unhealthy"},
            )

        configuration = {
            key: os.environ.get(key) for key in DISPLAY_KEYS
        }
        return self.respond(
            200 if cache_ok else 503,
            {
                "configuration": configuration,
                "project_only_in_container": "PROJECT_ONLY" in os.environ,
                "cache_ok": cache_ok,
            },
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API displays only a controlled list of keys and **does not dump all of `os.environ`**. That is a principle to preserve in production code to prevent credential leaks. The **/** endpoint here is strictly for the lab. The **ping_cache** function sends a **PING** command using the basic Redis protocol to verify networking without needing external Python libraries.

Contents of **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

The Dockerfile packages the code into the image. Values from **config/api.env** are not used during build; they are supplied when **the container runs**. Therefore, editing this file does not require rebuilding the image if source code and the Dockerfile remain unchanged.

#### 6.5. Declare `compose.yaml`

~~~yaml
name: compose-env-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    env_file:
      - ./config/api.env
    environment:
      APP_MODE: "from-compose-environment"
      PROJECT_LABEL: "${PROJECT_LABEL:-unknown}"
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

volumes:
  cache_data:
~~~

Tracing each path:

| Variable | Source | Present in API Container? | Expected Value |
|---|---|---|---|
| **HOST_PORT** | **.env** used to interpolate the **ports** field | Not automatically passed | Host port published as **8088** |
| **PROJECT_LABEL** | **.env**, referenced via **environment** | Yes | **from-dotenv** |
| **PROJECT_ONLY** | **.env**, not referenced in service | No | API returns **project_only_in_container: false** |
| **APP_NAME** | **config/api.env** via **env_file** | Yes | **from-service-env-file** |
| **APP_MODE** | Present in both **env_file** and **environment** | Yes | **from-compose-environment** because **environment** takes precedence |
| **FILE_ONLY** | API's **env_file** | Yes | **visible-in-api** |
| **APP_FLAG** | API's **env_file** | Yes | String **"false"** |
| **EMPTY_VALUE** | API's **env_file** | Yes | Empty string **""** |
| **CACHE_HOST**, **CACHE_PORT** | API's **env_file** | Yes | **cache**, **"6379"** |

The **cache** service does not declare **env_file**, so it does not automatically receive **APP_NAME**, **APP_MODE**, or **PROJECT_LABEL** from the API configuration. This demonstrates **per-service scoping**.

**Redis data:** the named volume **cache_data** is mounted at **/data** and Redis has AOF enabled. The volume illustrates persistent data separated from environment configuration; changing env files or recreating API does not require wiping Redis data.

### 7. Pre-Run Checks and Runtime Observation

First:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

**config --quiet** verifies how Compose parses and validates the configuration. **config** displays the effective configuration after interpolation and **env_file** processing. In the lab, you should see host port mapping **8088** and the API runtime values.

**Caution:** **docker compose config** can display environment variable values, which may include sensitive information. Do not attach verbatim real output to CI logs or public issues if it contains credentials.

Start up:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api cache
~~~

Once healthchecks are ready, call from the host machine:

~~~bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
~~~

On Windows PowerShell, you can use **curl.exe** instead of **curl** if it is aliased. The **/** response is expected to contain content similar to:

~~~json
{
  "configuration": {
    "APP_NAME": "from-service-env-file",
    "APP_MODE": "from-compose-environment",
    "FILE_ONLY": "visible-in-api",
    "APP_FLAG": "false",
    "EMPTY_VALUE": "",
    "CACHE_HOST": "cache",
    "CACHE_PORT": "6379",
    "PROJECT_LABEL": "from-dotenv"
  },
  "project_only_in_container": false,
  "cache_ok": true
}
~~~

The **/health** endpoint returns **{"status": "ok"}** when the API can connect to Redis. If the API temporarily returns 503, inspect **docker compose ps** and the logs of both services before changing environment variable settings.

You can verify directly inside the container:

~~~bash
docker compose exec api python -c "import os; print(os.environ['APP_NAME']); print(os.environ['APP_MODE']); print(os.environ.get('PROJECT_LABEL')); print('PROJECT_ONLY' in os.environ)"
~~~

Expected output line by line: **from-service-env-file**, **from-compose-environment**, **from-dotenv**, then **False**. This command checks the actual **environment of the process running inside the container**, not just host configuration.

### 8. Experiment A: Edit `env_file`, Keep the Image Unchanged

In **config/api.env**, change:

~~~dotenv
APP_NAME=from-service-env-file
~~~

to:

~~~dotenv
APP_NAME=from-env-file-v2
~~~

Since the change is in **env_file**, there is no need to rebuild the image. To explicitly ensure the new container receives the current env file without disturbing the healthy Redis container:

~~~bash
docker compose up -d --no-deps --force-recreate api
curl http://127.0.0.1:8088/
~~~

Expect **APP_NAME** to become **from-env-file-v2**, while **APP_MODE** remains **from-compose-environment**. When Compose detects an effective configuration change, **docker compose up -d api** can also recreate the container as needed. In this experiment, **--force-recreate** is used to guarantee re-reading the **env_file** values upon container creation.

**Why not use `docker compose restart api`?** Restart restarts the **existing container** with the set of environment variables attached at the time that container was created. It **does not automatically reload variables** from the modified **env_file** into the container configuration.

Before using **--no-deps** on other projects, check whether dependencies are ready; here Redis was already started in the previous step. If Redis is stopped, do not use **--no-deps** when Compose needs to start dependencies.

### 9. Experiment B: Edit `.env`, Affecting Compose Interpolation

In the **.env** file, change:

~~~dotenv
HOST_PORT=8088
PROJECT_LABEL=from-dotenv
PROJECT_ONLY=not-sent-to-container
~~~

to:

~~~dotenv
HOST_PORT=8089
PROJECT_LABEL=from-dotenv-v2
PROJECT_ONLY=still-not-sent
~~~

**Ensure** the shell environment running Compose does not define different **HOST_PORT** or **PROJECT_LABEL** variables; shell variable values can take precedence over `.env`. Also ensure port **8089** is free.

Validate the configuration, then apply it:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
curl http://127.0.0.1:8089/
~~~

Expected results:

- Host publishes port **8089** instead of **8088**.
- **PROJECT_LABEL** inside API becomes **from-dotenv-v2** because it is placed into **environment** via an interpolation expression.
- **PROJECT_ONLY** still does not exist inside the API container.
- **APP_NAME** still comes from **config/api.env** from the previous experiment.
- **APP_MODE** still comes from **environment** in Compose.

**Clear distinction:** modifying **.env** can change the effective configuration and cause Compose to recreate the container to apply the new port/variable. That does not mean all variables in `.env` are automatically copied into the container.

### 10. Experiment C: Specify an Interpolation File via CLI `--env-file`

Create an additional **stage.env** file in the lab root directory:

~~~dotenv
HOST_PORT=8090
PROJECT_LABEL=from-stage-env
PROJECT_ONLY=only-in-stage-interpolation
~~~

You do not need to edit **services.api.env_file** in **compose.yaml**. Inspect the effective configuration when the CLI reads this file:

~~~bash
docker compose --env-file ./stage.env config --quiet
docker compose --env-file ./stage.env config
~~~

Expect Compose to interpolate the host port as **8090** and **PROJECT_LABEL** as **from-stage-env**, while **APP_NAME**, **CACHE_HOST**, and **CACHE_PORT** are still loaded from **config/api.env** as declared on the service.

If port 8090 is free and you want to run the stage configuration on the lab project:

~~~bash
docker compose --env-file ./stage.env up -d
curl http://127.0.0.1:8090/
~~~

**Important:** Use the same **--env-file ./stage.env** option for subsequent commands if you want Compose to keep managing the project based on the stage interpolation configuration. If you invoke **docker compose up -d** again without this option, Compose falls back to the context's default interpolation source and may reapply ports/variables from **.env**.

The **--env-file** option here is a parameter of the **docker compose command**, whereas **env_file** under **services.api** is container runtime configuration. Very similar names, but **different points of effect**.

### 11. Real-World Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **Couldn't find env file** or unreadable env file error | Wrong **services.api.env_file** path or missing file | Check path relative to the Compose file, filename, and read permissions |
| **The HOST_PORT variable is not set** | CLI cannot find the variable to interpolate when config uses **${HOST_PORT}** | Check shell variables, **.env**, CLI **--env-file** option, and working directory |
| Variable exists in **.env** but API doesn't see it | Not declared in **environment** or service **env_file** | Pass the variable intentionally; do not expect `.env` to inject automatically |
| **APP_MODE** in **api.env** changed but container keeps old value | **environment.APP_MODE** overrides **env_file.APP_MODE** | Edit/remove the override key in **environment** if you want the value from the file |
| **api.env** content changed but **restart** didn't update | Restarting an old container does not alter its runtime environment | Use **docker compose up -d** or recreate the service when needed |
| **config** prints a different port than expected | Shell variable takes precedence or a different `--env-file` is being used | Check variable sources and use consistent input configuration |
| Variable of service A appears in service B? | B receives it via **environment**, **env_file**, or Dockerfile `ENV` elsewhere | Check B's declarations; `env_file` is not shared across all services by default |
| **port is already allocated** when changing `HOST_PORT` | Host port is already used by another process/container | Choose a free port or handle the process occupying the port |
| API returns HTTP 503 even though env is right | Redis is not healthy yet, wrong **CACHE_HOST**, or network issue | **docker compose ps**, **logs**, verify **cache** service DNS |
| Error when using **$** or **#** characters in env file | Env file content is parsed/quoted per Compose rules | Check quoting syntax, Compose version, and actual container value; use dedicated mechanisms for secrets |

**Troubleshooting workflow:** start with **docker compose config --quiet**, then check the effective configuration (careful with secrets), next **docker compose exec** to see whether the variable reached the container; if the app still fails, use **ps**, **logs**, and check networks/healthchecks. Distinguish "Compose picked the wrong value" from "the container wasn't recreated" and "the app failed to use the received value."

### 12. Multiple `env_file` Entries and Intentional Overrides

For a project with shared team configuration and local environment configuration:

~~~yaml
services:
  api:
    build: ./api
    env_file:
      - ./config/common.env
      - ./config/development.env
    environment:
      LOG_FORMAT: "json"
~~~

Suppose:

~~~dotenv
# config/common.env
APP_MODE=default
LOG_FORMAT=text
CACHE_HOST=cache
~~~

~~~dotenv
# config/development.env
APP_MODE=development
~~~

The final variable set in the container consists of:

| Variable | Final Value | Reason |
|---|---|---|
| **APP_MODE** | **development** | Later file overrides earlier file |
| **LOG_FORMAT** | **json** | **environment** overrides **env_file** |
| **CACHE_HOST** | **cache** | Present in `common.env`, not overridden |

This is one way to layer runtime configuration. However, if secrets are needed, do not put real secrets into committed files or return them via a debug endpoint. If every environment must have its own file, test what happens when the file is missing; by default an **env_file** must exist and Compose errors out if not found, unless the version and configuration use **required: false** in long-form syntax.

### 13. Interpolation Before Merging Multiple Compose Files

In real projects, there may be a base **compose.yaml** and an additional file such as **compose.test.yaml** to change ports or test parameters. When using multiple files with **-f**, Compose handles interpolation and merging per CLI rules; values from the additional file can change the final configuration.

Example inspection commands when both files **actually exist**:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Do not assume each file gets its own separate **.env** automatically loaded and isolated. Check the working context, shell variables, **--env-file** option, base Compose file location, and effective configuration when merging files. Service **env_file** path placement must also stay consistent with Compose's path-resolution rules across multi-file setups.

### 14. Security Boundary: `env_file` Is Not a Secret Manager

**env_file** is convenient for runtime configuration, but environment variables can appear in container metadata, **docker inspect** output, rendered configs, crash dumps, or application-printed logs. Do not treat a file containing passwords as securely managed just because it appears in **.gitignore**.

For sensitive data, consider **Compose secrets** to supply file-based data strictly to the services that need it. Structural example:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token
    environment:
      API_TOKEN_FILE: /run/secrets/api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

This example only illustrates syntax; running it requires an appropriate image and a valid source secret file. The application must actively read **/run/secrets/api_token**; the **API_TOKEN_FILE** field only passes the **path** and does not automatically turn the secret's content into an environment variable. File-based secrets in local Compose must still be protected at the source and have proper distribution/rotation procedures; they do not inherently create a centralized secrets management system.

In production environments, enforce permissions, backups, and access controls on registries/secret storage per organizational policy. **Do not deploy a config-inspection endpoint** like the lab's onto public systems.

### 15. Summary of Differences in Three Short Scenarios

**Scenario 1: Want to change the host port.** Set **HOST_PORT=8090** in the file used for Compose interpolation and reference **${HOST_PORT}** in **ports**. That variable does not need to be passed to the API if the application always listens on port **8000** inside the container.

**Scenario 2: Want the API to know the Redis address.** Set **CACHE_HOST=cache** and **CACHE_PORT=6379** in a file declared via **services.api.env_file**, or declare them directly in **services.api.environment**. No need to publish Redis's port to the host because both services share the Compose network.

**Scenario 3: Want all services to have shared variables while differing per environment.** Consider shared service-level **env_file** files and per-environment override files, combined with **environment** for explicit overrides. Track file ordering and verify the actual variable set inside the container.

### 16. Exercises and Self-Assessment Criteria

**Exercise 1 — Predict runtime values.** Given:

~~~dotenv
# .env
APP_MODE=project-default
HOST_PORT=8088
~~~

~~~dotenv
# config/api.env
APP_MODE=service-file
APP_NAME=orders-api
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/api.env
    environment:
      APP_MODE: "explicit-compose"
    ports:
      - "127.0.0.1:${HOST_PORT}:8000"
~~~

Question: What are `APP_MODE` and `APP_NAME` inside the container? What is the host port? Answer: **APP_MODE=explicit-compose**, **APP_NAME=orders-api**, host port **8088**. **APP_MODE=project-default** in `.env` is not automatically passed into the container or allowed to override **environment**.

**Exercise 2 — Distinguish CLI from service.** If **HOST_PORT** is moved to **stage.env**, choose the command that makes Compose use that file for interpolation. Answer: **docker compose --env-file ./stage.env config**. This command does not turn **stage.env** into a service **env_file**.

**Exercise 3 — Debug a missing variable.** **.env** has **FEATURE_X=true**, yet **docker compose exec api** does not see **FEATURE_X**. State two intentional ways to pass it: declare **environment: FEATURE_X: "${FEATURE_X}"** or put the value in a file declared by the service via **env_file**.

**Exercise 4 — Verify precedence order.** Set **APP_MODE** in **config/api.env** to **from-file-v2**, while keeping **environment.APP_MODE** unchanged. Predict the final value and verify with **docker compose exec api** after recreating. Explain why editing `env_file` cannot override `environment`.

**Exercise 5 — Choose the action after editing a file.** When only **config/api.env** changes while source code and Dockerfile stay untouched, should you rebuild the image or recreate the container? Answer: update/recreate the container to receive the new environment; **docker compose up -d** is usually sufficient when the effective configuration changes, while **--force-recreate** forces creating a new container. No image rebuild is needed just for changing a runtime file.

**Exercise 6 — Security review.** Why shouldn't real passwords be stored in an **env_file** and all of **os.environ** printed in an HTTP response? Propose supplying sensitive data via secret files, protecting source files, and keeping secrets out of logs.

**Completion Checklist:**

- [ ] I can explain the difference between a **.env** file used for interpolation and **env_file** under a service.
- [ ] I know what the CLI's **--env-file** does and how it differs from **services.api.env_file**.
- [ ] I understand that variables in **.env** do not automatically appear inside containers.
- [ ] I can accurately predict the precedence order of multiple **env_file** entries and **environment**.
- [ ] I can verify **ports**, runtime variables, and Redis connectivity in the lab.
- [ ] I know that changing an env file may require recreating the container and that **restart** does not reload the environment.
- [ ] I know environment variables are strings and how to handle empty/boolean values.
- [ ] I know not to use regular env files as a replacement for a secrets management mechanism.

**Expected Outcome:** You can choose the right configuration source for each purpose: **.env/--env-file CLI** for Compose interpolation and **env_file/environment** to pass variables into containers. As the stack grows with additional services, networks, volumes, healthchecks, and secrets, you can still trace where every variable originates, at which step it gets overridden, and what to inspect so development or integration-testing environments remain reproducible.
