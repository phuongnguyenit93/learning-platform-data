# Rules for Merging Multiple Files and How to Verify the Resulting Configuration

When a Docker Compose application is deployed across multiple environments, teams typically maintain a **base configuration** file and add files for development, testing, staging, or production. For example, `compose.yaml` defines shared services and networks, `compose.dev.yaml` adds bind mounts and development ports, and `compose.prod.yaml` sets resource limits, restart policies, and production ports.

The risk lies in the word **"merge"**: Docker Compose does not simply let the later file overwrite the entire earlier file. It **merges structures** using different rules for scalars, mappings, sequences, resources with unique keys, and certain special fields. Consequently, misguessing even one rule can leave the actual configuration with **two published ports**, a bind mount from development, or an unexpected environment variable.

**The safe practice is to inspect the merged configuration using `docker compose config` with the exact list of files, project name, and environment variable sources to be used at deployment time**, before invoking `docker compose up`.

This lesson belongs to the **Compose Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Docker Engine, services, networks, volumes, Dockerfile/BuildKit, resource limits, and security: clearly reading the final Compose model shows which image will run, which ports are published, which data mounts are used, and which secrets risk accidental inclusion in the configuration.

## 1. The Model: From Multiple Files to One Application Model

~~~mermaid
flowchart TD
    BASE["compose.yaml<br/>base configuration"] --> M["Compose merge engine"]
    DEV["compose.dev.yaml<br/>development overrides"] --> M
    PROD["compose.prod.yaml<br/>production overrides"] -.->|"Selected instead of dev<br/>when deploying prod"| M
    ENV["Shell / .env / --env-file<br/>interpolation values"] --> I["Per-file interpolation"]
    I --> M
    M --> MODEL["Effective Compose model"]
    MODEL --> INSPECT["docker compose config<br/>YAML / JSON / verification"]
    INSPECT --> RUN["docker compose up<br/>Docker Engine creates resources"]
~~~

**Three layers must be distinguished:**

1. **Source files:** the partial configurations maintained by the development team.
2. **Effective Compose model:** the result after file selection, variable interpolation, merging, normalization, and path resolution.
3. **Runtime objects:** the actual containers, networks, volumes, and mounts created by Docker Engine after `up`.

`docker compose config` shows the **intent resolved by Compose**, yet **does not prove** that images exist, host ports are free, config files are valid, mounts work, or the application is healthy. To prove runtime behavior, you also need `docker compose ps`, `docker inspect`, healthchecks, logs, and tests from real clients.

### 1.1. Multi-Environment Configuration Example

~~~text
application/
├── compose.yaml                 # base configuration
├── compose.dev.yaml             # development-specific changes
├── compose.prod.yaml            # production-specific changes
├── .env                         # interpolation values if present
├── public-dev/                  # test content
└── overrides/
    └── compose.extra.yaml       # example file placed in another folder
~~~

A single Compose invocation can use just two files:

~~~bash
# Development
docker compose -f compose.yaml -f compose.dev.yaml config

# Production: do not automatically include compose.dev.yaml
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

**The file list and order are part of the deployment configuration.** Changing the order can alter the result even when every file's contents stay identical.

## 2. `-f` Order Determines Precedence

When using multiple `-f` flags, Compose processes them **from left to right**. Files appearing later can add to or replace values from earlier files according to merge rules.

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

In the example above, `compose.dev.yaml` is the override layer on top of `compose.yaml`. If you reverse the order:

~~~bash
docker compose \
  -f compose.dev.yaml \
  -f compose.yaml \
  config
~~~

then fields with matching keys can be overwritten back by the base layer. **Do not treat the two commands as equivalent.**

### 2.1. Default `compose.yaml` and `compose.override.yaml`

When calling `docker compose` **without specifying `-f`**, Compose can automatically detect `compose.yaml` along with `compose.override.yaml` if present and use both according to the default convention.

Conversely:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

uses **only the two selected files**; it does not automatically insert `compose.override.yaml` in between just because it exists in the folder.

The names `compose.yaml` / `compose.yml` are preferred in modern conventions; `docker-compose.yaml` / `docker-compose.yml` remain supported for compatibility. Do not rely on automatic file discovery for critical deployments; specify `-f` explicitly for reproducibility.

### 2.2. `COMPOSE_FILE` and `-f`

The `COMPOSE_FILE` environment variable can also specify the list of Compose files:

~~~bash
# Bash/Linux/macOS; example on a Unix host
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config
~~~

The separator in `COMPOSE_FILE` depends on the operating system: usually `:` on Unix and `;` on Windows; it can be overridden with `COMPOSE_PATH_SEPARATOR` as supported by Compose.

**When explicit `-f` flags are present, the command-line file list takes precedence over `COMPOSE_FILE`.** In CI, use explicit `-f` flags or a tightly controlled `COMPOSE_FILE` variable to avoid implicit settings from a deployer's shell.

### 2.3. `name` and Project Scope Do Not Follow File Merge Order Alone

The Compose project name is determined by its own set of rules: `-p` on the CLI, `COMPOSE_PROJECT_NAME`, top-level `name:` in files, and the project directory name. With multiple files containing `name:`, the effective value from a later file can beat an earlier file, unless overridden by `-p` or an environment variable.

~~~bash
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

`-p compose-merge-lab` clarifies the project scope for both inspection and `up/down`. Two commands using **different project names** can create two separate sets of containers/networks/volumes even with an identical service Compose model.

## 3. General Rules: Scalars, Mappings, and Sequences

### 3.1. Scalars: Later File Value Replaces Earlier Value

`compose.yaml`:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: "no"
~~~

`compose.prod.yaml`:

~~~yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
~~~

After merging, service `api` uses image `example/api:2.0` and restart policy `unless-stopped`.

A scalar in a later file **replaces** the scalar at the same path in an earlier file. This does not mean the entire `api` service is replaced: other fields are processed according to their data types.

### 3.2. Mappings: Merge by Key, Override Matching Values

`compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      FEATURE_FLAG: "false"
~~~

`compose.prod.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      NEW_OPTION: enabled
~~~

Effective result in content:

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      FEATURE_FLAG: "false"
      NEW_OPTION: enabled
~~~

**Old keys not appearing in the override file are generally kept.** That is why a variable such as `DEBUG` or `DEV_PROXY` from base can accidentally persist in production unless actively removed.

Mapping-typed fields such as `environment`, `labels`, `build.args`, and `deploy.resources` generally merge structurally; inspect the normalized output rather than guessing from YAML formatting.

### 3.3. Sequences: Usually Append, Not Automatically Replace

`compose.yaml`:

~~~yaml
services:
  api:
    dns:
      - 1.1.1.1
~~~

`compose.dev.yaml`:

~~~yaml
services:
  api:
    dns:
      - 8.8.8.8
~~~

The logical result can include **both** DNS servers:

~~~yaml
services:
  api:
    dns:
      - 1.1.1.1
      - 8.8.8.8
~~~

However, **you cannot say "every list is concatenated verbatim"**: Compose has deduplication rules for certain sequences, unique-key rules for ports/volumes/configs/secrets, and full-replacement exceptions for `command`/`entrypoint`/`healthcheck.test`.

| Type | Baseline rule | Caution |
| --- | --- | --- |
| String/number/boolean | Later file replaces matching value | Easy to overlook that a value changed |
| Mapping | Merges keys, later file wins on matching keys | Unmentioned keys still persist |
| Ordinary sequence | Appends values from later file | May keep unwanted elements |
| Deduplicated sequences | Merges and drops duplicates per rules | Do not assume final count equals sum |
| Ports/volumes/configs/secrets | Uses distinct *uniqueness* criteria | Sometimes merges entries, sometimes appends |
| `command`/`entrypoint`/`healthcheck.test` | Later file replaces whole value | Does not concatenate into two commands |

## 4. Exceptions You Must Memorize

### 4.1. `command`, `entrypoint`, `healthcheck.test` Are Replaced Completely

Base:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo base; sleep 3600"]
~~~

Override:

~~~yaml
services:
  worker:
    command: ["sh", "-c", "echo overridden; sleep 3600"]
~~~

The effective command is **only the command from the override file**. Compose does not concatenate two arrays into a longer command.

Similarly, `healthcheck.test` uses the value from the later file when overridden; inspect interval, timeout, and retries separately because they are separate configuration fields.

### 4.2. `ports`: Uniqueness by Four Factors

According to the Compose Specification, a port mapping has a unique key combining **host IP**, **container target port**, **host published port**, and **protocol**.

Base:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8000"
~~~

Dev override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18089:8000"
~~~

Because the published port differs, they are **two distinct entries**, so both generally remain in the effective model:

~~~text
127.0.0.1:18088 -> container:8000/tcp
127.0.0.1:18089 -> container:8000/tcp
~~~

This is one of the most important configuration traps. The override author may think "dev uses 18089 instead of 18088," yet Compose interprets it as "dev also has 18089."

If the later file declares the **same unique key**, the two entries are merged per resource rules rather than always producing two separate entries. Use `docker compose config` to verify, especially with protocols, empty host IPs, and short/long port syntaxes.

### 4.3. `volumes`: Uniqueness by Target

Base:

~~~yaml
services:
  api:
    volumes:
      - app_data:/data
~~~

Dev override:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./public-dev
        target: /data
        read_only: true
~~~

Sharing the **container target `/data`**, the override entry replaces/merges the mount at that target. The resulting configuration to verify is a **bind** mount to `/data`, not two mounts with different sources at the same target.

This is a dangerous trap: a development override can turn a persistent volume into a source-folder bind mount; if mistakenly carried into production, the application reads/writes in a completely different location.

### 4.4. `configs` and `secrets`: Uniqueness by Target

These two resources also use unique-key rules based on the **file mount target**. If base and override supply two configs or secrets to the same target, they are not simply concatenated into two files at the same path.

Distinguish between:

- Resource declarations at top-level `configs:` / `secrets:`.
- Assigning resources to a service at `services.SERVICE.configs` / `secrets`.
- The actual `target` path the application will read.

For secrets, a mis-merged configuration can cause a service to receive a **different secret than intended**. A valid `docker compose config` does not prove the secret-provisioning workflow has proper permissions and lifecycle controls.

### 4.5. Sequences With Deduplication Mechanisms

Some lists such as `cap_add`, `cap_drop`, `expose`, and `security_opt` have deduplication rules when merged. Others such as `dns`, `dns_search`, `env_file`, and `tmpfs` may keep duplicate items per Compose rules.

Do not rely on "all arrays behave the same." Whenever changing Linux capabilities, exposed ports, seccomp/security options, DNS, or `env_file` ordering, **inspect the normalized output**.

## 5. Intentional Deletion and Replacement: `!reset` and `!override`

In modern Docker Compose versions supporting extended YAML tags, `!reset` or `!override` can be used to avoid default merging.

### 5.1. `!reset`: Drop a Value From Base

Base:

~~~yaml
services:
  api:
    image: python:3.13-alpine
    ports:
      - "127.0.0.1:18088:8000"
    environment:
      DEBUG: "true"
      LOG_LEVEL: info
~~~

Override:

~~~yaml
services:
  api:
    ports: !reset []
    environment:
      DEBUG: !reset null
~~~

Result: no inherited host ports remain and `DEBUG` is absent from the service environment; `LOG_LEVEL` is preserved.

`!reset null` / `!reset []` are **Compose custom YAML tags**, not standard YAML features or proof that Compose has applied changes to running containers.

### 5.2. `!override`: Completely Replace a Field, Bypassing Merge Rules

Base:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8000"
~~~

Prod override:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18090:8000"
~~~

Result: only **port 18090** exists in this configuration. This is the right choice when you want to replace the entire `ports` list without appending.

**Compatibility:** `!override` requires a sufficiently recent Docker Compose CLI version. Check `docker compose version` and run `docker compose config -q` on the actual CI/production host; an older Compose binary may report `unknown tag` or a parse error. `!reset` also requires implementation support per the Compose Specification.

### 5.3. Why Not Write `ports: []` to Delete?

~~~yaml
services:
  api:
    ports: []
~~~

In a merge context, **an empty sequence does not automatically delete an existing sequence** under list-appending logic. Thus, `ports: []` may fail to achieve "remove old ports." Use `!reset []` or `!override []` after confirming version support, then inspect the effective config.

### 5.4. When Should You Not Reset?

Do not clear `healthcheck`, security options, resource limits, or network mounts just because an override file is "hard to run." An override using `!reset` can strip protections granted in base.

When introducing a new override file into CI, diff the **final model**, especially these fields:

- `ports`: did it accidentally open additional host ports?
- `volumes`: did it turn a named volume into a bind mount?
- `user`, `privileged`, `cap_add`, `security_opt`: did it escalate privileges?
- `secrets`, `configs`: did it change targets or grant additional resources?
- `healthcheck`, `restart`, `read_only`, `cpus`, `mem_limit`: did it weaken operational controls?

## 6. Comprehensive Practice: Base, Development, and Production

This practice **prioritizes inspecting the model with `docker compose config`**; there is no need to create or start containers for most exercises. An optional runtime check is included after verification.

Requirements:

- Docker Compose v2 plugin supporting `config --format json` if you want to use JSON.
- For the production example using `!override`, a Compose version supporting that custom tag.
- Perform in a lab environment; never use production project names or volumes.
- If using `jq`, the tool must be installed to run the JSON assertions.

### 6.1. Create the Lab Structure

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
└── public-dev/
    └── index.html
~~~

On Bash/Linux/macOS/WSL:

~~~bash
mkdir -p compose-merge-lab/public-dev
cd compose-merge-lab
printf '%s\n' 'Hello from development bind mount' > public-dev/index.html
~~~

Create the Compose files with the exact contents below. The YAML files in this lesson are **instructional material**; the lesson does not automatically create these files in the module workspace.

### 6.2. `compose.yaml`: Base

~~~yaml
name: compose-merge-lab

services:
  api:
    image: python:3.13-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /data
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      DEBUG: "false"
    ports:
      - "127.0.0.1:18088:8000"
    volumes:
      - app_data:/data
    networks:
      - backend
    labels:
      com.example.layer: base

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: ["jobs"]
    networks:
      - backend

networks:
  backend: {}

volumes:
  app_data: {}
~~~

Meaning:

- `api` uses the Python image and binds `0.0.0.0:8000` inside the container.
- The API publishes host loopback `18088`, with data stored on named volume `app_data`.
- `worker` has the `jobs` profile and uses Alpine; profiles help activate optional workloads when needed.
- `backend` is the shared network for API/worker when worker is enabled.
- `name:` sets the default project name when no `-p` or higher-priority environment variable is set.

### 6.3. `compose.dev.yaml`: Change Environment, Add Port, Swap Mount

~~~yaml
services:
  api:
    environment:
      APP_MODE: development
      DEBUG: "true"
    ports:
      - "127.0.0.1:18089:8000"
    volumes:
      - type: bind
        source: ./public-dev
        target: /data
        read_only: true
    labels:
      com.example.layer: dev
~~~

**Predict before running `config`:**

1. `APP_MODE` changes to `development`.
2. `DEBUG` changes to `true`.
3. `LOG_LEVEL: info` from base **is preserved**, because the override does not mention it.
4. **Both host ports** 18088 and 18089 exist.
5. The `/data` mount switches from the named volume to a bind mount of `./public-dev`.
6. Label `com.example.layer` changes from `base` to `dev`.
7. `worker`, `backend`, and the top-level `app_data` declaration remain in the effective model; whether top-level resources are actually created depends on the model/command and version.

### 6.4. Inspect the Development Config

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Inspect `services.api`, paying attention to **`ports`** and **`volumes`**. Effective output normalized by Compose can differ from source formatting: ports can become mappings containing `target`, `published`, `host_ip`, and `protocol`; relative bind paths can become absolute paths.

If `jq` is available, verify precisely with JSON:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.environment.APP_MODE'

docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.ports[] | "\(.host_ip):\(.published):\(.target)/\(.protocol)"'

docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.volumes[] | "\(.type):\(.target):\(.source)"'
~~~

Expected semantic result:

~~~text
APP_MODE = development
ports    = 127.0.0.1:18088:8000/tcp and 127.0.0.1:18089:8000/tcp
/data    = bind mount from the public-dev folder
~~~

Note: the first three `jq` commands **print the selected fields**, not literal label lines like `APP_MODE = ...`; the output block above is an explanatory summary for learners. `jq` syntax requires JSON output matching the current schema and existing field paths; if the schema differs, inspect the raw JSON before adjusting the query.

### 6.5. `compose.prod.yaml`: Drop `DEBUG`, Replace All Ports

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      DEBUG: !reset null
    ports: !override
      - "127.0.0.1:18090:8000"
    restart: unless-stopped
~~~

This is an **override for a production-like lab**, not a template for exposing production to the Internet. The host port still binds to `127.0.0.1` so the test service is not exposed to LAN/Internet.

Merge **base + prod**:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
~~~

Expected:

- `APP_MODE=production`.
- `LOG_LEVEL=warning`.
- `DEBUG` is gone thanks to `!reset null`.
- Only host port `18090` remains thanks to `!override`; base port 18088 does not exist in the effective model.
- `restart=unless-stopped`.
- `/data` still uses `app_data` from **base**, because prod did not declare a volume replacement.
- `worker` remains a service under profile `jobs`.

With JSON and `jq`:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '.services.api.environment.APP_MODE == "production"'

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.ports | length) == 1'

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.environment | has("DEBUG")) | not'
~~~

`jq -e` returns a non-zero exit code when the test condition evaluates to false/null. This turns **assumptions about merging** into checks that CI can use to block releases.

If Compose reports it does not understand `!override`, upgrade the plugin per organization policy or use a standalone configuration compatible with the deployed version; **do not drop the tag and assume the old port will disappear**.

### 6.6. Do Not Accidentally Merge Both Dev and Prod

~~~bash
# Example to evaluate very carefully; DO NOT use for production deployment
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.prod.yaml \
  config
~~~

The prod override uses `!override` on `ports`, bringing ports to 18090; **yet the dev bind mount at `/data` may still be inherited** because prod did not override `volumes`. The result is a configuration labeled production that reads data from a development folder.

This is why you must never think `compose.prod.yaml` "automatically scrubs all dev config." **Use only the file list for the target environment** and check every security-relevant field.

### 6.7. Optional Trial Run After Config Inspection

Only when the learning machine has Docker Engine, container execution is permitted, and host port 18089 is confirmed free:

~~~bash
# Create the app for the exact lab project
docker compose -f compose.yaml -f compose.dev.yaml up -d api

# Use dev's published host port
curl -fsS http://127.0.0.1:18089/

# Inspect actual mounts/ports
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail 20 api
~~~

Expected HTTP output contains `Hello from development bind mount`, because the Python HTTP server serves `/data` bound to the host's `public-dev`.

**Base port 18088 may also have been published in the dev model.** That is precisely the behavior to observe. A successful `curl` does not prove no other port was opened.

Clean up containers/networks of **the exact project and exact file list**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Do not add `--volumes` just to clean up a lab without understanding the consequences. If using a custom `-p` project name, pass the same `-p` to every `config/up/ps/down` command.

## 7. Relative Paths Always Need Verification

When merging with multiple `-f` flags, Compose resolves relative paths (build context, bind mounts, `env_file`, config/secret file sources...) **against the directory of the first base file** or the explicitly configured project directory per CLI rules, not relative to each override's directory.

### 7.1. Example of a Path in an Override Located in a Subdirectory

~~~text
repo/
├── compose.yaml
├── public-dev/
│   └── index.html
└── overrides/
    └── compose.dev.yaml
~~~

When invoking:

~~~bash
docker compose \
  -f compose.yaml \
  -f overrides/compose.dev.yaml \
  config
~~~

in the override, the declaration:

~~~yaml
services:
  api:
    volumes:
      - ./public-dev:/data:ro
~~~

is resolved relative to the **directory containing base file `repo/compose.yaml`**, not `repo/overrides/`. Writing `./public-dev` inside the override does not mean `overrides/public-dev`.

### 7.2. The First `-f` Determines the Base Directory

If you reverse the file order:

~~~bash
docker compose \
  -f overrides/compose.dev.yaml \
  -f compose.yaml \
  config
~~~

you not only reverse **merge precedence**, you can also change the **base directory** used for relative paths. Consequently, bind mount, build context, and env file paths can resolve differently than expected.

Depending on version, use `--project-directory` to specify the project directory explicitly if needed; verify its exact effect under the current Compose CLI.

### 7.3. Using `--no-path-resolution` to Diagnose

~~~bash
docker compose -f compose.yaml -f overrides/compose.dev.yaml \
  config --no-path-resolution

docker compose -f compose.yaml -f overrides/compose.dev.yaml \
  config
~~~

Comparing the two outputs reveals which paths were normalized and where they point. **`--no-path-resolution` is an inspection tool, not a substitute for configuring paths properly.**

With a remote Docker context/daemon, **bind mount sources are executed on the Docker daemon host** per runtime capabilities. A path displayed on the machine running Compose CLI does not guarantee that path exists on the remote daemon.

### 7.4. `include` When Keeping Per-Module Relative Paths

The Compose Specification also provides top-level `include` to combine **Compose application models** from other files. With `include`, each included model has its own project directory per supported rules, rather than resolving all relative paths against the first file like `-f` merging.

~~~yaml
include:
  - path: ./payments/compose.yaml
  - path: ./notifications/compose.yaml
~~~

This is only a model example: the child files must actually exist and the Compose version must support `include`. It is **not a strict syntax equivalent** to `-f compose.yaml -f ...` because resource conflicts, scope, and model loading differ. When reusing services, `extends` also exists with its own semantics; do not pick them merely to avoid learning merge rules.

## 8. Variable Interpolation Happens Before Merging, Per File

This is subtle yet critically important: in Compose, **interpolation applies to each file's values before that file is merged**.

### 8.1. Example With Default and Required Values

~~~yaml
services:
  api:
    image: "python:${PYTHON_TAG:-3.13-alpine}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8000"
    environment:
      APP_MODE: "${APP_MODE:-base}"
      SERVICE_URL: "${SERVICE_URL:?SERVICE_URL is required}"
~~~

Expressions:

| Expression | Meaning |
| --- | --- |
| `${VAR}` | Gets VAR; if undefined, may warn and substitute empty string |
| `${VAR:-default}` | Uses default when VAR is unset or empty |
| `${VAR-default}` | Uses default only when VAR is unset |
| `${VAR:?message}` | Requires VAR to be set and non-empty, otherwise errors |
| `${VAR?message}` | Requires VAR to be set, empty allowed |
| `$$VAR` | Literal dollar sign so Compose does not interpolate normally |

Do not use an unprovided variable like `${PORT}` without a default/required guard hoping Compose will know which port to pick.

### 8.2. Changing a Variable in an Override Does Not Rewind Interpolation

Suppose the base file uses:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-1.0}"
~~~

Dev override:

~~~yaml
services:
  api:
    environment:
      IMAGE_TAG: "2.0"
~~~

**Do not expect** `IMAGE_TAG: "2.0"` inside `services.api.environment` to change the base file's image to `example/api:2.0`. The `environment` field is environment data **supplied to the container**, whereas `image:` interpolation draws variables from the Compose CLI/`.env`/`--env-file` environment.

To select an image tag per environment, set `IMAGE_TAG` in the shell or `--env-file`, or override `image:` directly in the later file.

### 8.3. Per-File Preprocessing Can Create Unexpected Differences

For instance, one file uses `${APP_MODE:-base}` and a later file uses `${APP_MODE:-dev}` in the same field. Compose interpolates **each file individually with the environment in effect at processing time**, then merges. Thus, when both reference a variable and the shell already has a value, the shell value beats both defaults, and then the later file still wins during merging.

**Variable sources must be controlled upfront.** Adding an `environment:` line inside a service is not a reliable way to alter interpolation variables in other Compose files.

## 9. `.env`, `--env-file`, and `env_file` Are Different

There are two separate questions:

1. **Where does Compose get values to interpolate the model** at `${VAR}` placeholders?
2. **Which environment variables does the final container receive** when PID 1 starts?

The two questions can be related, yet they do not share the same mechanism.

### 9.1. Compose Interpolation Variables

In standard Compose CLI behavior, interpolation values come from precedence rules involving the shell environment, `--env-file`, or `.env` files loaded according to the project directory and working directory.

~~~bash
# Select an env file supplying values for interpolation
docker compose --env-file ./environments/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

To see **which values Compose is actually using**, you can run:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml \
  config --environment

docker compose -f compose.yaml -f compose.dev.yaml \
  config --variables
~~~

`--environment` prints **environment values used for interpolation**; `--variables` lists referenced variables and defaults as supported by the CLI version. **Do not run these commands on public consoles/logs if the environment contains sensitive data.**

### 9.2. Service `env_file` Passes Variables Into the Container

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: warning
~~~

`env_file` under `services.api` supplies variables to the **container environment**. It is not the same as the CLI `--env-file` flag. If `api.env` contains `LOG_LEVEL=info`, the service's `environment.LOG_LEVEL=warning` generally takes higher priority.

### 9.3. The Shell Can Silently Change `.env` Values

Suppose `.env` contains:

~~~dotenv
IMAGE_TAG=1.0
~~~

yet the operator's shell already has:

~~~bash
export IMAGE_TAG=2.0
~~~

With `image: "example/api:${IMAGE_TAG:-latest}"`, the shell value typically takes precedence for interpolation, yielding tag `2.0`. **Never look solely at `.env` to assert what the effective model will be.**

In CI, explicitly specify environment sources, log **non-sensitive values** needed for verification, and use `config` to inspect the resulting image reference.

### 9.4. Single-Quoted Values and Literal Dollar Signs

In `.env` files, quote syntax has its own rules: single-quoted values are typically treated literally, whereas unquoted/double-quoted values can be interpolated.

In Compose YAML, `$$` can be used when you want to **preserve a dollar sign for the shell inside the container to expand at runtime**:

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RUN_MODE: test
    command:
      - sh
      - -c
      - 'echo "$$RUN_MODE"'
~~~

If you only write `"$RUN_MODE"` in the Compose file, Compose may try to interpolate from the **host/CLI** environment before the container is created. `$$RUN_MODE` prevents Compose from consuming it; the shell inside the container receives and expands `$RUN_MODE`.

**Note:** this escaping applies when the command invokes a shell; exec-form commands without a shell do not automatically expand variables like a shell script.

## 10. `docker compose config`: Toolkit for Inspecting the Final Model

`docker compose config` parses Compose files, merges, interpolates, normalizes shorthand syntax, and displays the application model per CLI configuration/version.

| Command | Purpose | Limitations |
| --- | --- | --- |
| `docker compose config` | View effective model in default YAML | Does not verify real containers |
| `config --quiet` / `config -q` | Validate configuration and return exit code | Does not print model for review |
| `config --format json` | Output model in JSON for automated checks | Schema/output depends on CLI version |
| `config --environment` | Print environment values Compose uses for interpolation | Can expose sensitive information |
| `config --variables` | View referenced variables/defaults | Does not mean all variables enter the container |
| `config --services` | List service names | Does not guarantee services are running |
| `config --profiles` | List defined profiles | Does not show which profiles are active |
| `config --images` | List image references in the model | Does not prove images are pulled/built |
| `config --networks` | List network names | Does not prove networks are created |
| `config --volumes` | List volume names | Does not prove volumes exist |
| `config --hash` | Print configuration hash per service | Not an OCI image digest or source proof |
| `config --no-interpolate` | Skip interpolation to inspect raw expressions | Not a standard deploy model |
| `config --no-path-resolution` | Keep unnormalized paths for debugging | Does not replace mount-source verification |
| `config --no-env-resolution` | Skip resolving service `env_file` in config output | Different from disabling all interpolation |
| `config --no-normalize` | Reduce some normalization for debugging | Not standard production configuration |

**Do not assume every option exists on very old Compose CLI versions.** Check `docker compose version` and `docker compose config --help` in your environment.

### 10.1. Start With `--quiet` to Fail Fast

~~~bash
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

If Compose reports a syntax error, unresolved required variable, missing file, or model conflict, **do not proceed to `up`**. If `--quiet` succeeds, that is still only **one layer of verification**.

### 10.2. View YAML First, JSON for Automated Checks

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json
~~~

YAML is suited for manual review; JSON is suited for `jq`, policy-check scripts, or comparing specific fields. Both rely on the same effective model if flags, env, project directory, and CLI version stay unchanged.

### 10.3. `--services` and `--profiles`

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --services

docker compose -f compose.yaml -f compose.prod.yaml \
  config --profiles
~~~

In the lab, `jobs` is the profile of `worker`. Seeing a service listed by `config --services` does not mean `docker compose up` without a profile will always start that service. Profiles govern **service selection for actions** per Compose rules, rather than always stripping services from output models.

You can enable a profile:

~~~bash
docker compose --profile jobs \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

For production, pass the exact same profile flags that will be used with `up`; do not rely on `config` output from a different command.

### 10.4. `--hash` Is Not an Image Hash

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --hash
~~~

The hash computed by Compose is for service configuration change detection per the implementation. **It is not a Docker/OCI manifest digest**, nor does it prove artifact signatures/provenance or that the running image contents match a release.

To verify deployed images, use image digests and inspect registry/image metadata through a separate supply-chain workflow.

### 10.5. Flags for Inspection, Not for Bypassing Errors

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --no-interpolate

docker compose -f compose.yaml -f compose.prod.yaml \
  config --no-path-resolution
~~~

These flags are useful when asking **"how did Compose transform the sources?"** Never use them to bypass a required-variable error or hide misresolved paths. For deployment, verify the model with full interpolation and path resolution enabled.

## 11. Pre-Deployment Verification Using a Release Checklist

In CI/CD, lock down three inputs:

~~~text
(1) Compose file list and order
(2) Project name / project directory / profiles
(3) Environment variable sources and approved values
                 |
                 v
        docker compose config -q
                 |
                 v
        Analyze effective YAML/JSON
                 |
                 v
        Verify release policies
                 |
                 v
        docker compose up / rollout
                 |
                 v
        Runtime inspection + smoke tests
~~~

### 11.1. Check Critical Fields With `jq`

Assuming `compose.yaml` and `compose.prod.yaml` from the lab:

~~~bash
# Check selected image reference
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -r '.services.api.image'

# Check published port: only one entry and bound to host loopback
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.ports | length == 1) and
         (.services.api.ports[0].host_ip == "127.0.0.1") and
         (.services.api.ports[0].published == "18090")'

# Check DEBUG is gone
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.environment | has("DEBUG")) | not'
~~~

If a `jq` check returns a non-zero exit code, the pipeline should stop and report the reason. Do not use `jq` solely to print JSON and **ignore the exit code**.

### 11.2. Check Mount Sources and Permissions

A policy check might require:

- Production has no bind mounts pointing to local source code or development directories.
- Sensitive mounts are marked read-only when the service does not need to write.
- Database/debug ports are not unintentionally published on `0.0.0.0`.
- No `privileged: true`, `network_mode: host`, or `pid: host` unless policy permits.
- Appropriate CPU/memory limits and purposeful healthchecks exist.
- Secrets/configs are granted only to the right services, with no tokens printed in environment/commands.
- Images are pinned by digest/approved per policy when reproducible deployments are required.

**A valid config file does not mean a safe config.** These checks must rely on policy and real context, not solely a YAML parser.

### 11.3. Keep the Exact File List From `config` to `up`

If you validated:

~~~bash
docker compose \
  -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

then the corresponding apply step must use **the same `-p`, `-f` in the same order**, along with the approved profiles and environment variables:

~~~bash
# Controlled lab deployment example; do not run without review
docker compose \
  -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  up -d
~~~

If `config` was run with `--env-file prod.env` yet `up` omitted that file or ran under a changed shell environment, **the validated model is no longer the deployed model**.

In real production workflows, also verify image artifacts, readiness, migrations, backups, and rollback capability; `up -d` alone does not provide zero-downtime rollouts or high availability.

## 12. Compose File Merging Differs From YAML Anchors, `extends`, and `include`

These mechanisms support configuration reuse but serve different purposes.

| Mechanism | What is it for? | What not to confuse it with |
| --- | --- | --- |
| `-f base -f override` | Merge multiple Compose files into one model in order | Relative paths follow the base Compose file |
| YAML anchors / aliases | Reuse YAML nodes **within a single YAML document** | Anchors are not shared across separate files |
| `x-*` extension fields | Hold custom fragments/metadata for anchors or tools | Not automatically Docker runtime options |
| `extends` | Inherit service configuration per spec | Has its own merge rules and reference requirements |
| `include` | Load additional application models for modularization | Not identical to a linear `-f` override |

### 12.1. YAML Anchors Do Not Cross Files

~~~yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_MODE: standard

services:
  api:
    image: alpine:3.21
    environment:
      <<: *common-env
      API_MODE: http

  worker:
    image: alpine:3.21
    environment:
      <<: *common-env
      WORKER_MODE: async
~~~

The `&common-env` anchor and `*common-env` alias work only within the YAML document where the anchor is defined. Do not write an alias in `compose.prod.yaml` expecting it to read an anchor declared earlier in `compose.yaml`; files are parsed and merged in separate steps.

### 12.2. When to Use `extends`/`include`?

Use `extends` when the goal is reusing **service configuration** and its inheritance/merge rules are acceptable. Use `include` when organizing multi-module applications that have separate Compose files, base directories, and dependent resources. Use `-f` when you only need a base plus a few override layers.

**Do not use complex mechanisms to dodge inspecting the final model.** Regardless of source structure, `docker compose config` output and runtime inspection remain essential.

## 13. Common Errors and How to Investigate

| Symptom | Typical cause | Check/remediation |
| --- | --- | --- |
| Added `ports` in override, yet base port remains | New port entry has a different unique key, so it appends | `config --format json`, `!override` when compatible |
| Wrote `ports: []`, yet ports were not removed | Empty sequence does not reset merged values automatically | `!reset []` or `!override []` |
| `DEBUG` from base still exists in production | Mapping merge keeps non-overridden keys | `!reset null` on key, check environment |
| Changed volume source, kept target path | Volume unique key is target; source replaced/merged | Inspect `config` and `.Mounts` after `up` |
| Overrode `command`, and old command stopped running | Shell command is a replacement exception | Inspect final `services.api.command` |
| File in subfolder binds wrong path | Relative paths across `-f` follow first base file | `config`, `--no-path-resolution`, `--project-directory` |
| `!override` causes parse error | Compose CLI too old or implementation unsupported | Check version, use compatible alternative |
| Interpolation yields empty value | Shell/`.env` variable missing, no guard | Use `${VAR:?message}`, `config --environment` |
| `.env` sets `TAG=1`, yet config gets `TAG=2` | Shell environment has higher precedence | Inspect `config --environment`, standardize CI env |
| Changed `services.api.environment.TAG`, yet `image` unchanged | Runtime environment is not an interpolation source | Use `--env-file`/shell or override `image` |
| `--env-file` and `env_file:` confused | Former supplies CLI interpolation vars; latter supplies container vars | Separate the two phases and verify with `config` |
| `config -q` passes, yet app fails to run | Model validation does not check startup/runtime | `up`, `ps`, `logs`, `inspect`, smoke tests |
| `config --services` lists `worker`, yet `up` skips it | Service belongs to an optional profile | `config --profiles`, `--profile jobs` |
| Someone running with a different project name creates duplicate resources | Differing `-p`, top-level `name`, or env | Verify project name, labels, and context |
| Compose uses different image/tag after deploy | Files/env differed between `config` and `up`, or mutable tag | Lock inputs, pin image digest when needed |
| Dev override leaked into prod | Wrong `-f` list, bind mounts/ports inherited | Check JSON paths/ports/volumes, separate file lists |
| `docker compose restart` does not apply new config | Restart does not merge/recreate a new model | `up -d` and inspect recreated container |
| Relative path fails against remote Docker context | Source path belongs to daemon host, not local CLI machine | Check context, host/VM, and mount path |
| Running `down` on wrong project deletes another stack's services | Wrong `-p`, `-f`, or project scope | Verify names/labels before destructive actions |
| Secrets appear in `config --environment` output | Printing full interpolation env to stdout | Never log publicly; use secret manager and redaction |

### 13.1. Read-Only Investigation Sequence

~~~bash
# Check Docker context, Compose CLI
docker context show
docker compose version

# Validate exact expected file list (must match workflow)
docker compose -f compose.yaml -f compose.prod.yaml config --quiet

# View merged model
docker compose -f compose.yaml -f compose.prod.yaml config

# View interpolation sources / variables (ONLY when output is protected)
docker compose -f compose.yaml -f compose.prod.yaml config --environment
docker compose -f compose.yaml -f compose.prod.yaml config --variables

# View services, profiles, and images
docker compose -f compose.yaml -f compose.prod.yaml config --services
docker compose -f compose.yaml -f compose.prod.yaml config --profiles
docker compose -f compose.yaml -f compose.prod.yaml config --images

# When runtime exists, cross-check project and containers
docker compose -f compose.yaml -f compose.prod.yaml ps
~~~

`config` commands do not require running `up` first, though they **require valid source files and paths**; certain options may depend on CLI version and file/registry resolution environments.

### 13.2. Workflow for Determining Which Setting Actually Wins

~~~mermaid
flowchart TD
    A["Effective config is not as expected"] --> B{"Right -f order / COMPOSE_FILE / -p?"}
    B -->|No| F1["Fix input file list and project scope"]
    B -->|Yes| C{"Are interpolated variables right?"}
    C -->|No| F2["Check shell/.env/--env-file<br/>and per-file interpolation"]
    C -->|Yes| D{"Does field type need special merge handling?"}
    D -->|Yes| F3["Check ports/volumes/configs/secrets,<br/>command, and !reset/!override"]
    D -->|No| E{"Are relative paths right against base file?"}
    E -->|No| F4["Fix path or project directory"]
    E -->|Yes| G["Compare config --format json<br/>with approved model"]
    F1 --> G
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H["If deployed: inspect docker inspect,<br/>logs, health, and traffic"]
~~~

Change **one cause** at a time, then rerun the exact same `config` command used initially. Do not flip `-f`, change shell env, and edit files simultaneously if you want a clear root-cause investigation.

## 14. Security Principles When Using Override Files

### 14.1. An Override Is Also an Access Change

An override file can:

- Add `ports: ["0.0.0.0:..."]` and accidentally expose an API.
- Mount `/var/run/docker.sock` into a container or set `privileged: true`.
- Replace a production named volume with a host-directory bind mount.
- Attach a service to a network it should not access.
- Remove a healthcheck, `read_only`, memory/CPU limits, or change the user to root.
- Switch an image tag/digest to an unapproved artifact.
- Alter config/secret sources or targets, leaking data.

Therefore, an override file must undergo **code review like infrastructure and security configuration**, not just be treated as a developer convenience.

### 14.2. Do Not Use Environment Variables as a Secret Store

Shell/`.env` variables can be inserted into YAML by Compose after interpolation. `docker compose config --environment`, build logs, CI logs, or `docker inspect` can expose sensitive values.

When runtime credentials are needed, prefer a secret manager or Docker/Compose secrets with awareness of backend implementation and host source protection. When tokens are needed at build time, use BuildKit secret mounts rather than `ARG`/`ENV` containing secrets.

### 14.3. Config Merging Does Not Replace Artifact Pinning

Even if `docker compose config` consistently outputs `image: example/api:stable`, a registry tag can change its underlying contents after approval. When reproducibility is required, use a **verified digest**, keep release records, and verify the actual image.

Similarly, `config --hash` is a hash of the Compose service configuration, not proof of image digest or SBOM/provenance.

### 14.4. Check the Scope of Destructive Commands

~~~bash
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml ps

# Only after confirming the right project and accepting the impact
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml down
~~~

`docker compose down --volumes` can delete Compose-managed named volumes and cause data loss. Never use this flag just to "refresh config" when databases/uploads or state must be preserved.

## 15. Self-Check Questions

1. **In what order does `-f base -f override` merge files?** Left to right; later files can add/override per merge rules.
2. **Without `-f`, how is `compose.override.yaml` handled?** It can be automatically loaded alongside the default base file if present.
3. **With `-f base -f prod`, does Compose auto-load `compose.override.yaml`?** No, only the selected files.
4. **A base `environment` mapping has three keys, and the override edits one key: what happens to the other two?** They are generally preserved.
5. **Can a scalar `image` in an override for the same service beat base?** Yes.
6. **Does a `ports` list in an override always replace base ports completely?** No; entries with different unique keys can be appended.
7. **What factors determine `ports` uniqueness?** Host IP, container target port, host published port, and protocol.
8. **What determines `volumes` uniqueness?** The target path inside the container.
9. **What determines service-level `configs` and `secrets` uniqueness?** Target mount path.
10. **Is `command` in a later file concatenated onto the earlier command?** No, `command` is a replacement exception.
11. **To remove old ports, is writing `ports: []` guaranteed to work?** No; use `!reset []`/`!override []` when the CLI supports them.
12. **When is `!override` used?** When you want to replace a field completely, bypassing default merge rules.
13. **Why must you check the Compose version when using `!override`?** Not all versions support this custom tag.
14. **Which directory are relative paths in an override inside a subfolder usually resolved against?** Against the first base Compose file, or the configured project directory.
15. **Do `include` and `-f` merging handle relative paths identically?** No; `include` has its own project directory rules for each included model.
16. **Does `${VAR}` interpolation happen before or after merging?** Before merging, per file.
17. **Does service `environment.TAG: 2.0` automatically change base `image: api:${TAG}`?** No; the container environment differs from the CLI's interpolation environment.
18. **Does `.env` automatically put all variables into containers?** No; they must be referenced via the Compose model or `env_file`/`environment`.
19. **How do CLI `--env-file` and `services.api.env_file` differ?** One provides model interpolation values, the other provides the container environment.
20. **Why can a shell `IMAGE_TAG` beat `.env`?** The shell environment generally takes higher priority in interpolation.
21. **What does `docker compose config --quiet` do?** Validates configuration and returns an exit code without printing the effective model.
22. **When is `config --format json` useful?** For CI/policy tests using parsers like `jq`.
23. **What risk can `config --environment` pose?** Exposing sensitive information if printed to public logs/terminals.
24. **Does `config --services` prove services are running?** No.
25. **Is `config --hash` an OCI image digest?** No.
26. **If a prod config is valid yet contains a dev bind mount, where is the fault?** Merging inherited the mount from a dev file due to an incorrect `-f` list.
27. **Why must `config` tests and `up` use the same flags/env?** Otherwise the approved model is no longer the deployed model.
28. **Can YAML anchors be used across two Compose files?** No; anchors are scoped to a single YAML document.
29. **Why must healthchecks/CPU limits also be reviewed after overrides?** They can be changed/reset, leaving the app unprotected or throttled.
30. **When `config` passes, is that sufficient proof the system is secure and healthy?** No; image verification, runtime mounts/ports, health, logs, and smoke tests are still needed.

## Official References

- [Docker Docs – Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): file ordering, default overrides, base directory.
- [Compose Specification – Merge](https://docs.docker.com/reference/compose-file/merge/): scalars/mappings/sequences, uniqueness, `!reset`, `!override`.
- [Docker Docs – docker compose](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, profiles, `COMPOSE_FILE`.
- [Docker Docs – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): flags for inspecting YAML/JSON, environment, variables, paths, and hashes.
- [Compose Specification – Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): `${VAR}`, `$$`, per-file interpolation before merge.
- [Docker Docs – Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, shell, `--env-file`.
- [Docker Docs – Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): distinguishing container env from interpolation env.
- [Docker Docs – Services](https://docs.docker.com/reference/compose-file/services/): `environment`, `env_file`, `command`, `ports`, `volumes`.
- [Docker Docs – Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): choosing between merge, extends, and include.
- [Compose Specification – Include](https://docs.docker.com/reference/compose-file/include/): splitting models and base directories with include.
- [Docker Docs – Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): toggling optional services by profile.

**Memory model:** **`-f` order determines precedence**; mappings merge by key, scalars are usually replaced, sequences are usually appended yet **ports/volumes/configs/secrets have unique keys**, while `command`/`entrypoint`/`healthcheck.test` are replacement exceptions. **`!reset` deletes and `!override` replaces outright** when supported by the CLI. Relative paths across multiple `-f` files follow the **first base file**, and interpolation happens **per file before merging**. Every environment must run **`docker compose config` with the exact file list, project name, and env sources of the deployment**, and then verify the Docker Engine runtime.
