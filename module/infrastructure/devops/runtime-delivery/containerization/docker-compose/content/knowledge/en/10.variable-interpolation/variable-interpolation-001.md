# Understanding Variable Interpolation When Compose Reads the Configuration Model

## Learning Objectives

In Docker Compose, an expression like `${WEB_PORT:-8080}` is not a statement executed inside the container. It is **variable interpolation syntax**: Docker Compose reads the expression, resolves its value from available environment sources, substitutes that value into the configuration model, and **only then** uses that model to create or update Docker resources.

Because interpolation occurs before containers run, the same `compose.yaml` file can produce different results on a developer machine, in another terminal, or in a CI pipeline. Without recognizing when this processing happens, you can easily end up with the wrong published port, an unexpected database name, an incorrect image tag, or a script inside a container receiving an empty variable.

After this lesson, you will be able to:

- Accurately describe **when** Compose interpolates variables in the sequence: reading files → processing the model → creating services.
- Distinguish variables used for **Compose interpolation** from container **runtime environment** variables and variables expanded by a shell inside the container.
- Use `docker compose config`, `--environment`, and `--no-interpolate` to inspect results.
- Explain the meaning of default values, empty variables, required variables, and escaping with `$$`.
- Determine the effect of `.env`, `--env-file`, variables exported in the shell, and multiple `-f` files.
- Apply this to a development or integration-testing stack with services, networks, volumes, and healthchecks while avoiding exposing secrets in configuration output.

> The demonstration environment uses Docker Compose v2 with the `docker compose` command (with a space). Path resolution and variable source behavior can depend on how Compose is invoked and the installed version; when applying this in CI, check directly using `docker compose version` and `docker compose config`.

## 1. Interpolation Is a Model-Processing Step, Not Container Behavior

Consider a Compose snippet:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

If Compose receives `WEB_PORT=8090` from an appropriate environment source, the post-interpolation model has host port 8090. Docker Engine never sees the `${WEB_PORT:-8080}` expression and does not decide this value when Nginx starts running. Compose already processed the expression before the container creation/update step.

~~~mermaid
flowchart TD
    A["compose.yaml and -f files"] --> B["Compose reads YAML"]
    E["Shell vars, .env, or --env-file"] --> C["Interpolates expressions on YAML values"]
    B --> C
    C --> D["Merges files, validates,<br/>normalizes the model"]
    D --> F["docker compose config<br/>inspect effective model"]
    D --> G["docker compose up / run / build"]
    G --> H["Containers, networks, volumes,<br/>healthchecks, and runtime processes"]
    H --> I["App or shell inside container<br/>reads environment if provided"]
~~~

In practice, Compose may parse YAML and handle internal steps in its own implementation order, but the **semantics to remember** are: interpolation is applied to **each file individually before Compose files are merged**, and then the effective model drives operations such as `up` or `build`.

| Stage | Processed by | Example | Key takeaway |
|---|---|---|---|
| Configuration interpolation | Docker Compose CLI | `${WEB_PORT:-8080}` becomes `8090` | Happens before containers are created. |
| Resource creation | Compose driving Docker Engine | Binds `127.0.0.1:8090` to container port 80 | Docker receives already-resolved values. |
| Process startup | Container runtime | Nginx or Python starts serving HTTP | Only receives variables passed into the container. |
| Shell variable expansion | `sh`/`bash` if the app actually runs a shell | `$APP_MODE` becomes `development` | Happens **inside the container**, separate from Compose interpolation. |

**Common pitfall:** The `.env` file helps Compose look up values during interpolation; it **does not automatically inject all variables into every container**. For a program to see a variable, you need `environment:`, `env_file:`, or an equivalent runtime configuration mechanism.

## 2. Practice Reading the Model Before Running the Stack

We will build a small project consisting of `web` (a Python HTTP server) and `smoke` (an HTTP check job on the same network). This example is enough to observe both pre-run interpolation and runtime variables inside containers without needing real accounts or secrets.

Create the structure:

~~~text
interpolation-lab/
├── compose.yaml
└── .env
~~~

### 2.1. Declaring `compose.yaml`

~~~yaml
name: interpolation-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      CONFIG_ORIGIN: "${CONFIG_ORIGIN:-compose-default}"
    networks:
      - appnet
    volumes:
      - web_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - appnet
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null http://web:8000/
        printf 'smoke: runtime APP_MODE=%s\n' "$$APP_MODE"

networks:
  appnet:

volumes:
  web_data:
~~~

Lines to observe:

- `${WEB_PORT:-8080}` selects the **host port**. The port inside the container remains `8000`.
- `${APP_MODE:-development}` and `${CONFIG_ORIGIN:-compose-default}` are replaced with the values Compose receives when reading the file; the resolved results are then passed into the service's `environment`.
- `$$APP_MODE` in the `smoke` script is kept by Compose as `$APP_MODE` so the **shell inside the container** reads the runtime value.
- `web` and `smoke` share the `appnet` network; the job calls `web:8000` via Compose DNS, so it does not depend on the interpolated host port.
- `web_data` is a named volume: data inside the volume has a lifecycle independent of the container. The logical name of the volume does not automatically change with `WEB_PORT`.
- `depends_on.condition: service_healthy` makes the job wait for the web HTTP healthcheck during startup. This does not replace application-level retries if the dependency loses connectivity later.

### 2.2. The `.env` File for Interpolation

~~~dotenv
WEB_PORT=8080
APP_MODE=development
CONFIG_ORIGIN=dotenv
~~~

In a simple scenario, when running commands in the project directory containing `compose.yaml` and `.env`, Compose uses variables from `.env` unless a higher-priority source is present. You do not need to pass `.env` into a service's `environment` for Compose to interpolate the three expressions above.

Run:

~~~bash
docker compose config -q
docker compose config
~~~

`docker compose config -q` verifies that Compose accepts the model and prints nothing when successful. `docker compose config` prints the **effective** model after interpolation and normalization.

Sample excerpt of expected output (port representation and field order vary by Compose version):

~~~yaml
name: interpolation-lab
services:
  web:
    environment:
      APP_MODE: development
      CONFIG_ORIGIN: dotenv
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
  smoke:
    environment:
      APP_MODE: development
# ... remaining normalized fields ...
~~~

Thus, Compose has already replaced `${APP_MODE:-development}` with `development` and `${WEB_PORT:-8080}` with `8080` **even before any container has been run**.

### 2.3. Running a Test to Distinguish the Two Stages

~~~bash
docker compose up -d web
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose --profile tests run --rm -T smoke
~~~

Once `web` is ready:

- The HTTP request from the host returns `200 OK` and the `/srv` directory listing page (which may initially be empty).
- `smoke` accesses `web` via the service name `web` and prints `smoke: runtime APP_MODE=development`.
- The string `$$APP_MODE` in the source file was converted by Compose into a single dollar sign and then expanded by `/bin/sh` inside the `smoke` container.

Use `docker compose exec` to inspect actual runtime variables inside `web`:

~~~bash
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose exec -T web python -c "import os; print(os.getenv('WEB_PORT'))"
~~~

The first line is expected to print `development` because `APP_MODE` is declared in `environment`. The second line is expected to print `None`: `WEB_PORT` was only used to interpolate `ports`, and **was not provided to the container** via `environment`. This is direct proof of the two different scopes.

Clean up the example:

~~~bash
docker compose down
~~~

By default, `down` preserves the named volume `web_data`. If you are practicing with data you need to keep, avoid `down -v` because that command deletes volumes managed by the project.

## 3. Sources of Values Compose Uses for Interpolation

Compose can pull values from the environment of the process invoking the command, a `.env` file automatically read by Compose, or a file specified with `--env-file`. In the simple case of one `compose.yaml` and one `.env` in the same directory, keep in mind:

1. **Variables already set in the shell invoking Compose** can take precedence over same-named values in `.env`.
2. When no shell variable is set, Compose can read values from `.env` based on the working/project directory context.
3. With `docker compose --env-file FILE ...`, the specified file is used to supply interpolation values; shell variables can still take precedence.
4. If Compose cannot find a variable and the expression has no fallback, it may warn and interpolate an empty string. A required expression causes a substitution error.

**Be careful with paths:** When running Compose from another directory or combining `-f`/`--project-directory`, the location from which `.env` is read may differ from what you expect. To make CI environments reproducible, explicitly specify the working directory and environment file rather than relying on a preconfigured terminal.

### 3.1. Testing Shell Variables Overriding `.env`

With Bash on Linux/macOS/WSL:

~~~bash
WEB_PORT=8090 APP_MODE=staging docker compose config
~~~

Even though `.env` specifies `WEB_PORT=8080` and `APP_MODE=development`, in the invocation above the values from the shell are `8090` and `staging`.

With PowerShell:

~~~powershell
$env:WEB_PORT = "8090"
$env:APP_MODE = "staging"
docker compose config
~~~

Environment variables in a PowerShell session affect subsequent Compose commands. Once you finish testing, you can remove the variables you just set:

~~~powershell
Remove-Item Env:\WEB_PORT -ErrorAction SilentlyContinue
Remove-Item Env:\APP_MODE -ErrorAction SilentlyContinue
~~~

Or open a new terminal with a clean environment to return to the values in `.env`. With Bash, the `WEB_PORT=8090 ... docker compose config` syntax above only sets values for **that single command**.

### 3.2. Selecting a Dedicated File for the Test Environment

Create `.env.test`:

~~~dotenv
WEB_PORT=8081
APP_MODE=test
CONFIG_ORIGIN=test-file
~~~

Then run:

~~~bash
docker compose --env-file .env.test config
~~~

In an environment without overriding shell values, the output should show host port `8081`, `APP_MODE=test`, and `CONFIG_ORIGIN=test-file`. The same Compose file can be used for dev or test without editing the values in YAML.

If you decide to run the stack with this file, you must use **the same option** during startup and verification:

~~~bash
docker compose --env-file .env.test up -d web
docker compose --env-file .env.test ps
curl -i http://127.0.0.1:8081/
docker compose --env-file .env.test down
~~~

If you only pass `--env-file .env.test` in the `config` step, but run `docker compose up -d` without `--env-file`, Compose may build a **different model** using port 8080. The difference comes from the two invocations, not from Docker Engine "changing variables" after the container starts.

### 3.3. `.env` Used for Interpolation vs. Service `env_file`

| Configuration | Who reads and uses it? | Result |
|---|---|---|
| `.env` file for Compose | Compose CLI when evaluating `${VAR}` expressions | Can change image tags, ports, values in `environment`, or other model attributes. |
| CLI option `--env-file .env.test` | Compose CLI | Selects the interpolation values file for the corresponding invocation. |
| Field `services.web.env_file: ./web.env` | Compose processes the file to build the container environment | Variables from the file are provided to processes in the service according to `env_file`/`environment` rules. |
| Field `services.web.environment` | Compose passes resolved values into the container | The application or runtime shell sees the provided variables. |
| Field `services.web.secrets` | Compose mounts secret files for authorized services | The application must read the secret file path; different from string interpolation. |

Example:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    env_file:
      - ./web.env
~~~

`web.env` can contain `APP_MODE=production`, and that variable will enter the `web` container. However, **you should not rely on `services.web.env_file` to provide values for `${APP_MODE}` in other parts of Compose**. If you need to interpolate the model, provide the variable via the shell, `.env`, or `--env-file`.

## 4. Commonly Used Interpolation Expressions

Compose supports several familiar shell-like syntaxes, but this is **Compose's own interpolation ruleset**, not running an arbitrary shell to compute values.

| Expression in YAML value | Expected result |
|---|---|
| `${VAR}` or `$VAR` | Uses the value of `VAR` if provided; if absent, typically warns and substitutes an empty string. |
| `${VAR:-default}` | Uses `default` if `VAR` is **unset or empty**. |
| `${VAR-default}` | Uses `default` only if `VAR` is **unset**; an empty string is preserved. |
| `${VAR:?message}` | Fails with `message` if `VAR` is unset or empty. |
| `${VAR?message}` | Fails if `VAR` is unset; an empty value is still accepted. |
| `${VAR:+replacement}` | Uses `replacement` when `VAR` is set and non-empty; otherwise uses an empty string. |
| `${VAR+replacement}` | Uses `replacement` when `VAR` is set, including when its value is empty. |
| `$$` | Passes a literal dollar sign to the model/container, preventing Compose from interpolating at that step. |

### 4.1. Unset Variable vs. Set-but-Empty Variable

Suppose the configuration contains:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      A: "${MY_VAR:-fallback}"
      B: "${MY_VAR-fallback}"
~~~

If `MY_VAR` **does not exist**, both `A` and `B` receive `fallback`.

If `MY_VAR` **exists but is an empty string**:

~~~bash
MY_VAR= docker compose config
~~~

`A` receives `fallback`, while `B` receives an empty string. This is an important distinction when a CI job intentionally exports an empty variable, or when code expects a default for a port, image tag, or database name.

### 4.2. Required Variables Help Fail Early

Instead of letting Compose silently use an empty value for a required component, write:

~~~yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
~~~

If `APP_IMAGE` is missing or empty, `docker compose config` fails **before the container creation step**. This approach fits required configuration inputs in test or deployment pipelines. Do not over-enforce it on parameters that have safe defaults, but avoid letting critical configuration silently turn into an empty string.

### 4.3. Interpolation Syntax Has Limits

The expressions Compose supports, such as fallbacks and required checks, are not equivalent to full Bash shell syntax. You cannot assume `$(command)`, Bash arithmetic operators, or arbitrary shell string manipulations will be executed by Compose when reading the file. If complex computation is needed, compute it beforehand in a script/CI step and pass the **resulting value** to Compose via an environment variable, or let the application handle it at runtime.

Values that could cause YAML to be parsed differently than intended—especially port mappings containing `:`—should be wrapped in quotes:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

If a variable's value will be used as a string, pay attention to YAML interpreting unquoted numbers or booleans; preserve the intended type explicitly in `environment`.

## 5. Compose and the In-Container Shell Process Dollar Signs at Two Different Times

This distinction causes many bugs when launching workers or custom scripts.

Suppose a service has:

~~~yaml
services:
  task:
    image: alpine:3.20
    environment:
      GREETING: "Hello from container"
    command:
      - /bin/sh
      - -c
      - |
        printf '%s\n' "$$GREETING"
~~~

Processing order:

1. Compose reads the script string and sees `$$GREETING`; the `$$` sequence tells Compose not to interpolate `GREETING` while reading the configuration.
2. The model passed to runtime contains `$GREETING` inside the argument to `/bin/sh -c`.
3. The shell inside the container reads the `GREETING` variable set by `environment` and prints its value.

If you use `$GREETING` directly in YAML:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$GREETING\""]
~~~

Compose will look up `GREETING` from the **interpolation environment on the host**, before the container runs. If that variable does not exist on the host, Compose may replace it with an empty string even though `environment.GREETING` is declared in the same service. The `environment` field is model data—**it does not become a general interpolation source** for other fields.

### When Is a Shell Not Needed?

For example:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

is already an executable with explicit arguments. There is no need to invoke `sh -c`. Conversely, only invoke a shell explicitly when you need `&&`, `|`, `>`, loops, or runtime variables expanded by a shell. Compose does not implicitly run a shell just because `command` is written as a string.

Also distinguish: for `healthcheck.test`, `CMD-SHELL` indicates running a command string via a shell, whereas `CMD` indicates running an executable directly. This is specific to healthcheck semantics; do not infer that an ordinary string `command` automatically invokes a shell.

## 6. Interpolation Applies to YAML Values, Not Arbitrary Mapping Keys

Compose applies interpolation to **YAML values** in supported locations. For arbitrary keys in a mapping (such as dynamic environment variable names or labels), do not write a `${...}` key expecting Compose to rename the key automatically.

Misleading example:

~~~yaml
services:
  web:
    image: alpine:3.20
    environment:
      "${CONFIG_KEY}": enabled
~~~

If you want the **environment variable name** itself to be dynamic, use the `KEY=VALUE` list syntax:

~~~yaml
services:
  web:
    image: alpine:3.20
    environment:
      - "${CONFIG_KEY:-APP_FEATURE}=enabled"
~~~

With `CONFIG_KEY=APP_FEATURE`, the result is equivalent to runtime variable `APP_FEATURE=enabled`. The same rule is useful for labels with dynamic names.

However, because interpolating key names can make configurations harder to read and prone to differing across environments, larger projects typically choose **static** variable/label names and only interpolate **values**. In particular, do not turn interpolation into a mechanism for dynamically generating service names or Compose structures unsupported by the specification.

## 7. Each File Is Interpolated Before Merging Multiple Configurations

When using multiple Compose files with `-f`, remember an important behavior: **interpolation is applied to each individual file before Compose merges those files**.

Suppose `compose.yaml` contains:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      APP_URL: "http://${APP_HOST:-web}:8000"
      APP_MODE: "${APP_MODE:-development}"
~~~

and `compose.test.yaml` contains:

~~~yaml
services:
  web:
    environment:
      APP_URL: "${TEST_APP_URL:-http://mock:8000}"
      APP_MODE: "test"
~~~

Run:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

When `APP_HOST`, `APP_MODE`, and `TEST_APP_URL` are not supplied, Compose processes placeholders in **each file** in turn. After merging, `services.web.environment.APP_URL` uses the value from the test file (`http://mock:8000`), and `APP_MODE` becomes `test` because the later file overrides the corresponding mapping entry.

This has two consequences:

- You **cannot** declare a new field in an override file and treat it as an environment variable for interpolating an earlier file. To substitute `${APP_HOST}`, you must provide the value through a valid interpolation variable source.
- The order of `-f` flags matters greatly: a later file can override values after interpolation. Compose does not wait to interpolate *only once at the end* over the merged configuration.

For a reproducible dev/test workflow, `config` and `up` must use **the same set of files and the same variable sources**:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config -q
docker compose -f compose.yaml -f compose.test.yaml up -d
~~~

If the test environment requires `.env.test`, pass `--env-file .env.test` to both commands as well. When using multiple files, relative paths to bind mounts or secrets may be resolved relative to the base Compose file or project directory; inspect `config` before starting to avoid mounting the wrong directory.

## 8. Inspecting What Compose Saw Using `docker compose config`

You do not need to create new containers to verify interpolation. Use:

~~~bash
docker compose config
docker compose config --environment
docker compose config --no-interpolate
docker compose config --format json
~~~

| Option | Purpose | Things to note |
|---|---|---|
| `config` | Inspect the effective model: variables substituted, files merged, and structure normalized. | Does not prove the image exists or the service starts successfully. |
| `config --environment` | Inspect the variables/values Compose uses for interpolation. | May print sensitive data; never send raw output to public logs. |
| `config --no-interpolate` | View un-substituted expressions to compare against the interpolated result. | Mainly for diagnostics; do not treat its output directly as a runtime guarantee. |
| `config --format json` | Export the model as JSON so scripts/CI can inspect specific fields. | Normalized structure may differ from the original shorthand YAML. |
| `config -q` | Validate configuration and return an exit code, usually printing nothing on success. | Exit code 0 does not guarantee the application works properly. |

If your Compose version supports `docker compose config --variables`, that command can help list the variables used by the model for interpolation along with any defaults. Confirm available options with `docker compose config --help`, as output capabilities vary across versions.

### 8.1. Comparing Expected vs. Effective Configuration

In `interpolation-lab`, run:

~~~bash
docker compose config --format json
~~~

If `jq` is installed, you can filter:

~~~bash
docker compose config --format json | jq '.services.web.environment'
docker compose config --format json | jq '.services.web.ports'
~~~

Check specific questions: is the host port right; is `APP_MODE` `development` or a test value; does `smoke` use the `web` host and shared network? Mismatched fields usually stem from a lingering shell variable, a different `.env` file than expected, or an override file.

### 8.2. When `.env` Changes but the Running Container Keeps Old Values

Re-interpolating a file in a **new Compose invocation** does not make an already-running process automatically update the environment variables it received. For example, if you ran `up -d` with `APP_MODE=development` and then edited `.env` to `APP_MODE=staging`, the running container does not pick up `staging` immediately.

Use:

~~~bash
docker compose config
docker compose up -d web
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
~~~

`docker compose up -d` compares the model against existing containers and recreates them when configuration changes require it. By contrast, `docker compose restart web` only restarts the existing container and **does not apply new environment variable values** the way container recreation does.

If you changed the env file or variable source on run, keep the same choice when calling `up`. When updating a service that holds data, protect named volumes and consider an appropriate downtime window.

## 9. Do Not Use Interpolation to Transport Secrets

Compose allows variable interpolation in many places, including `environment` or `build.args`. That **does not make interpolation a secret-storage mechanism**.

Risky example:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD: "${DB_PASSWORD}"
~~~

When running `docker compose config`, the value of `DB_PASSWORD` can appear in the configuration output. If CI logs, issues, or tickets contain that output, sensitive information can be exposed. Moreover, container environment variables have their own observability and access-control surface; interpolation does not automatically encrypt or restrict access.

When supported by the image, use a dedicated runtime secret file:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **example excerpt**; before running, you must create both valid password files on the host, protect their permissions, and exclude them from Git. In local Compose, secret files still reside on the host and must be protected with appropriate storage/permission policies. `secrets` does not automatically provide a vault system, encryption, or password rotation.

Distinguish between:

- `${DB_PASSWORD}` is an **interpolation expression** placed into the configuration model.
- `MARIADB_PASSWORD_FILE: /run/secrets/db_password` is a **static path value** from which the image reads the secret file at runtime.
- `build.secrets` is a separate scope, meant for secrets needed in a Dockerfile's `RUN --mount=type=secret` during image build. Build secrets are not automatically carried over into runtime.

Even if an interpolated secret does not appear in the source Compose file, it can still show up in `docker compose config` or container metadata. Never print `config --environment` or `docker inspect` from an environment holding credentials to unauthorized places.

## 10. Common Compose Interpolation Pitfalls

| Symptom | Likely cause | How to check |
|---|---|---|
| Host port differs from `.env` value | A shell variable is overriding it, or a different `--env-file`/override is active. | Inspect `docker compose config`, shell environment, and CLI flags used. |
| Compose warns about unset variable, then config becomes an empty string | `${VAR}` has no value in interpolation sources. | Add fallback `${VAR:-default}` or require `${VAR:?message}`, and verify the right env file. |
| Default is not used even though variable is empty | Used `${VAR-default}` instead of `${VAR:-default}`. | Compare "unset" vs. "set but empty" behavior. |
| Container script prints empty string despite `environment` having the variable | Compose replaced `$VAR` on the host before the shell ran. | In YAML scripts, use `$$VAR` so the runtime shell reads the variable. |
| Variable in `.env` is missing inside the container | `.env` only supplies interpolation values; it was not passed to runtime. | Add appropriate `environment` or `env_file`; verify with `exec`. |
| Changed `.env` but app keeps previous config | Running container is not automatically updated. | Run `docker compose config` then `up -d` to apply changes requiring recreation; do not just `restart`. |
| Later `-f` file wipes out expected value | Interpolation occurs per file before merging; the later file can override it. | Run `config` with the exact `-f` order and variable sources used for `up`. |
| Variable only appears in `services.web.env_file` and does not interpolate elsewhere | Runtime env files are not model interpolation sources in the way expected. | Pass via shell, `.env`, or Compose CLI `--env-file`. |
| Dynamic key `"${NAME}"` is not substituted as expected | Interpolation applies to YAML values, not arbitrary keys automatically. | Use `"${NAME}=value"` list form in `environment`/`labels` if truly needed. |
| `docker compose config -q` passes but service fails to connect to DB | Parseable configuration does not mean dependencies are ready. | Check `docker compose ps -a`, `logs`, healthchecks, and run real requests/queries. |

### Quick Investigation Workflow

~~~mermaid
flowchart TD
    A["Incorrect value in Compose"] --> B["Run docker compose config"]
    B --> C{"Is the interpolated model wrong?"}
    C -->|Yes| D["Check shell vars,<br/>.env / --env-file / -f"]
    D --> E["Check :-, -, :?, $$ syntax"]
    E --> B
    C -->|No| F{"Does running container have the new value?"}
    F -->|No| G["Re-apply with up -d<br/>and check environment"]
    F -->|Yes| H["Inspect logs, healthcheck,<br/>actual requests or queries"]
~~~

Follow this order to determine whether the issue lies in the **configuration model** or **runtime**. If the model displays correctly but the application fails, fix the dependency, network, port, volume, permission, secret, or application layer instead of repeatedly tweaking interpolation variables.

## 11. Self-Check Exercises

### Exercise A — Prove Interpolation Happens Before `up`

In the lab from section 2, before running any container:

~~~bash
docker compose config
docker compose config --no-interpolate
docker compose config --environment
~~~

**Pass criteria:** You can point out the resolved `WEB_PORT` and `APP_MODE` values in the model, and identify the original expressions in `--no-interpolate` mode. Explain why output appears even when no containers exist.

### Exercise B — Shell Variables Can Override `.env`

With Bash:

~~~bash
WEB_PORT=8095 APP_MODE=ci docker compose config
~~~

**Pass criteria:** The host port becomes 8095 and `APP_MODE=ci`, even though `.env` contains different values. Explain why a subsequent invocation (without those temporary variables) reverts to the values in `.env`.

### Exercise C — Test Two Types of Fallbacks

Write a service environment with two variables:

~~~yaml
environment:
  WHEN_EMPTY_DEFAULT: "${OPTION:-fallback}"
  ONLY_UNSET_DEFAULT: "${OPTION-fallback}"
~~~

Test when `OPTION` does not exist and when `OPTION` exists but is empty. **Pass criteria:** Identify the two cases that produce different results and explain why.

### Exercise D — Compose Interpolation vs. Runtime Variables

After `docker compose up -d web`:

~~~bash
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose exec -T web python -c "import os; print(os.getenv('WEB_PORT'))"
docker compose --profile tests run --rm -T smoke
~~~

**Pass criteria:** `APP_MODE` has its value from `environment`, whereas `WEB_PORT` is normally absent from `web`'s environment; the `smoke` job prints the runtime mode thanks to `$$APP_MODE`, not a second interpolation inside the container.

### Exercise E — Check Changes After a Container Is Running

Change `APP_MODE` in `.env`, then compare:

~~~bash
docker compose config
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose up -d web
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
~~~

**Pass criteria:** Distinguish the new model value from the old container's environment; after Compose re-applies the configuration, the new container reflects the new mode. With differing project names or environment sources, results may not match expectations unless Compose commands are invoked consistently.

### Exercise F — Design a Multi-Container Test Configuration

Suppose a stack has `web`, `db`, `worker`, a `backend` network, and a `db_data` named volume. Propose which variables should be interpolated into `ports`, image tags, database names, or run modes; which variables should be required; and which must not be placed directly in `environment` because they are passwords. Use `config -q` to validate syntax, `config` to inspect the model, and then `ps`/`logs`/healthchecks plus real requests/queries to confirm the stack runs properly.

## Review Questions

1. When does `${WEB_PORT:-8080}` interpolation occur: when Compose reads the file, when Docker Engine creates the port mapping, or when the web process starts?
2. Why might `.env` have `WEB_PORT=8080` while the effective configuration uses 8090?
3. How do `.env`, `--env-file`, and `services.web.env_file` differ?
4. Why is a variable defined in `services.web.environment` not automatically used to substitute `$VAR` in another `command` field?
5. When should you write `$$APP_MODE` in Compose?
6. How does interpolating each file **before merging** affect the `-f compose.yaml -f compose.test.yaml` order?
7. Does `docker compose config -q` exiting with 0 guarantee that the database is healthy and volume data is persisted reliably?
8. If a credential is interpolated into `environment`, what risk arises when sharing `docker compose config` output?

**Key takeaway:** Docker Compose **interpolates variables when reading and processing the configuration model**, before containers run. The post-interpolation model determines ports, environment, images, and many other attributes; the shell inside a container only processes runtime variables passed to it. Verify with `docker compose config`, use consistent variable sources and file order across every invocation, and manage secrets separately to keep development and integration-testing stacks reproducible.
