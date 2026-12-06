# Distinguishing Merge Rules for Mappings, Lists, and Scalar Values in Docker Compose

Docker Compose is commonly used to define a shared stack in `compose.yaml` and then add configurations for development, integration testing, or deployment environments in separate files. For instance, the base file declares `api`, `db`, networks, volumes, and healthchecks; the dev file changes log levels, publishes extra ports, or mounts source code. When running multiple files with `docker compose -f ... -f ...`, Docker Compose **merges the configuration models**, but **not every field follows a "later file replaces earlier file" rule**.

A common mistake is writing `ports` in an override file and assuming the port list in the base file disappears. In practice, both ports can coexist. Conversely, when overriding `command` with a new list, Compose **does not** append arguments onto the old command. To avoid networking bugs, exposed ports, lost data mounts, or broken healthchecks, you must understand how Compose handles **mappings**, **scalars**, and **lists**, along with several specific exceptions.

This lesson belongs to the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module. This knowledge helps you build reproducible multi-container stacks where services, networks, volumes, environment variables, healthchecks, dependencies, and secrets are declared consistently across environments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain precedence when using multiple `-f` files in `docker compose`.
2. Distinguish **mappings merged by key**, **scalars replaced by the later value**, and **sequences that usually append**.
3. Recognize the exceptions: `command`, `entrypoint`, and `healthcheck.test` are **replaced**, even though they can be written as lists.
4. Understand the **unique-key rules** for `ports`, `volumes`, `secrets`, and `configs` at the service level.
5. Use `docker compose config` to check the **final configuration**, instead of guessing from individual YAML files.
6. Know when `!reset`, `!override`, or file restructuring is needed to replace an entire list.
7. Distinguish Compose merging from YAML anchors/merge keys and handle variable interpolation and relative paths properly.
8. Practice merging base and dev files, observing merged mappings, two published ports, and an updated healthcheck.

**Lab prerequisites:** Running Docker Engine or Docker Desktop, working `docker compose` plugin, ability to pull `python:3.12-alpine` and `alpine:3.20`. Examples use dummy data only—no real passwords or production volumes.

## 2. Starting with File Order: Right-Hand Files Apply Later

Suppose two files sit in the same directory:

```text
merge-lab/
├── compose.yaml
└── compose.dev.yaml
```

The command:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

reads the base `compose.yaml` and then merges `compose.dev.yaml` into that model. For replaceable fields, **files declared later have higher precedence**. Swapping the order:

```bash
docker compose -f compose.dev.yaml -f compose.yaml config
```

can produce a **different result**. Override files should never depend on operators remembering the right order manually; standardize the command in documentation, scripts, or CI.

### 2.1. High-Level Merge Flow

```mermaid
flowchart TD
    A["compose.yaml — base config"] --> M["Compose merge"]
    B["compose.dev.yaml — override part"] --> M
    M --> N["Final Compose model"]
    N --> C["docker compose config — verify first"]
    N --> U["docker compose up — create or update stack"]
```

**Do not confuse merging with running two independent stacks.** Two `services.web` declarations across two files are interpreted as **two parts of the same logical `web` service** in the final model, not two separate web containers just because there are two files.

When `-f` is omitted, Compose can automatically detect `compose.yaml` along with a default `compose.override.yaml` override file if present by convention. For custom files like `compose.dev.yaml`, pass `-f` explicitly or manage the file list via the appropriate Compose CLI mechanism.

### 2.2. Summary Rule Table

| Data Form | General Principle When Both Base and Later Files Exist | Examples |
| --- | --- | --- |
| **Scalar** (string, number, boolean) | **Later value replaces earlier value** | `image`, `restart`, `working_dir`, `read_only` |
| **Mapping** (key → value) | **Merged by key**; duplicate keys take the later value, remaining keys are kept | `environment`, `labels`, service attribute sections |
| **Sequence** (list) | **Usually appends** earlier and later elements | Standard lists merged by Compose |
| **Special sequence** | Special rule, **not simply concatenated** | `command`, `entrypoint`, `healthcheck.test` |
| **Unique-key resource sequence** | Merged by each resource's **unique key** | `ports`, `volumes`, `secrets`, `configs` at service level |

**Technical note:** "mapping," "scalar," and "sequence" refer to the **parsed and normalized Compose model**, not just the raw initial YAML text shape. Some fields like `environment` or `labels` can be written as YAML lists yet are processed with mapping semantics.

## 3. Rule 1: Scalars Are Overwritten by the Later File

A **scalar** is a single value such as a string, boolean, or number.

For example, base `compose.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /app
    read_only: false
    restart: "no"
```

`compose.dev.yaml`:

```yaml
services:
  api:
    working_dir: /workspace
    read_only: true
    restart: on-failure
```

The merged model essentially becomes:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /workspace
    read_only: true
    restart: on-failure
```

**Why?** The three overlapping fields `working_dir`, `read_only`, and `restart` take the later values; `image` exists only in the base file, so it is preserved.

This table helps avoid a faulty assumption:

| Attribute | Base | Dev | After Merge |
| --- | --- | --- | --- |
| `image` | `alpine:3.20` | omitted | `alpine:3.20` |
| `working_dir` | `/app` | `/workspace` | `/workspace` |
| `read_only` | `false` | `true` | `true` |
| `restart` | `"no"` | `on-failure` | `on-failure` |

Never say "the later file deletes all fields it omits from the earlier file." It only **replaces values for redeclared keys**, following the rules of each respective field.

### 3.1. Warning on Empty or `null` Values

A `null` or empty string does not always mean "delete the attribute" the way you might expect. For instance, `command: null` has specific semantics regarding the image's default command; `command: []` may indicate running no default command. If your goal is to **remove inherited configuration**, use a Compose-supported reset mechanism or redesign the base/override split instead of guessing what `null` means for every attribute.

## 4. Rule 2: Mappings Merge by Key Rather Than Replacing the Whole Object

This rule is critical for `environment`, `labels`, and nested mappings.

**Base file:**

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      FEATURE_X: "false"
    labels:
      com.example.team: platform
      com.example.tier: backend
```

**Override file:**

```yaml
services:
  api:
    environment:
      APP_ENV: dev
      DEBUG: "true"
    labels:
      com.example.team: local-dev
      com.example.stage: development
```

Logical result:

```yaml
services:
  api:
    environment:
      APP_ENV: dev
      LOG_LEVEL: info
      FEATURE_X: "false"
      DEBUG: "true"
    labels:
      com.example.team: local-dev
      com.example.tier: backend
      com.example.stage: development
```

Explanation:

- `APP_ENV` exists in both files, so `dev` **replaces** `base`.
- `LOG_LEVEL` and `FEATURE_X` exist only in base, so they **are retained**.
- `DEBUG` exists only in dev, so it **is added**.
- Both `environment` and `labels` mappings are merged **key by key**, rather than being wiped out when an override appears.

### 4.1. Nested Mappings Also Merge

For example:

```yaml
# Base
services:
  api:
    healthcheck:
      interval: 15s
      timeout: 5s
      retries: 3
      test: ["CMD", "true"]
```

```yaml
# Override
services:
  api:
    healthcheck:
      interval: 5s
```

After merging, `interval` changes to `5s`, while `timeout`, `retries`, and `test` from base remain. This is very useful when you only want to adjust the **healthcheck cadence** in dev while keeping the shared probe command.

**Note:** the `healthcheck.test` field itself has a **separate replacement rule** if redeclared in an override file, covered in Section 6.

### 4.2. Mappings Do Not Guarantee Every Key Pair Is "Harmless"

For example, an override that only changes `build.context` or `networks.backend.external` can alter where the image is built or which network is referenced. When a mapping has keys that are logically coupled, automatic merging can produce a combination that is **valid YAML yet wrong in intent**.

Therefore, always inspect the **final model** using `docker compose config` and keep overlays small and easy to audit.

## 5. Rule 3: Sequences Usually Append

A **sequence** is a list of items. Unlike scalars, the general rule is to **keep base items and append override items**.

Conceptual example with a DNS list:

```yaml
# compose.yaml
services:
  api:
    image: alpine:3.20
    dns:
      - 1.1.1.1
```

```yaml
# compose.dev.yaml
services:
  api:
    dns:
      - 8.8.8.8
```

The resulting list can contain **both** addresses in file order. The DNS addresses here are **illustrative values only**, not a recommendation to alter application DNS. Changing Docker DNS can break service-name resolution or create environment dependencies; do not add `dns:` unless needed.

Simple mental model:

```text
Base sequence     = [A, B]
Override sequence = [C]
Typical result    = [A, B, C]
```

### 5.1. Sequences Do Not Automatically Remove Base Items

Suppose you configure `ports`:

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8080:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
```

Do not assume the result only has `8081:80`. The two mappings **do not share the same unique key** because their `published` ports differ, so both `8080` and `8081` can exist.

**Security consequence:** if base publishes `"8080:80"` on all interfaces and an override adds `"127.0.0.1:8081:80"`, that **does not close** the old port 8080. To completely replace the publishing policy, use the appropriate override/reset mechanism or fix the base design.

### 5.2. Lists Do Not Behave Identically Across All Attributes

The Compose Specification defines **exceptions** for lists with special semantics. Specifically:

- `command`, `entrypoint`, `healthcheck.test` → **replaced** instead of appended.
- `ports`, `volumes`, `secrets`, `configs` → merged based on each entry's **unique key**.
- Some attributes can be written as sequences in YAML yet normalized into mappings, such as `environment` and `labels`.

Therefore, never write a blanket rule like "all arrays append" and apply it blindly across Compose.

## 6. Exception 1: `command`, `entrypoint`, and `healthcheck.test` Are Replaced

This is the easiest trap to fall into because all three are commonly written as YAML lists.

**Base:**

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "echo base; sleep 3600"]
```

**Override:**

```yaml
services:
  worker:
    command: ["sh", "-c", "echo dev; sleep 3600"]
```

After merging, `worker` runs **the override's command**:

```yaml
command: ["sh", "-c", "echo dev; sleep 3600"]
```

Compose never joins them into a 6-element list like:

```text
["sh", "-c", "echo base; sleep 3600", "sh", "-c", "echo dev; sleep 3600"]
```

If they were concatenated like that, the program would receive invalid arguments and many services would fail to start.

### 6.1. `entrypoint` Is Also Replaced Entirely

```yaml
# Base
services:
  job:
    image: alpine:3.20
    entrypoint: ["sh", "-c"]
```

```yaml
# Override
services:
  job:
    entrypoint: ["/bin/sh", "-c"]
```

The `entrypoint` in the later file **replaces** the earlier one. Remember, however, that `entrypoint` and `command` **work together** to form the container's runtime command: overriding one can affect the semantics of the other. Whenever you change `entrypoint`, verify the complete result and startup behavior—not just a single YAML line.

### 6.2. `healthcheck.test` Is Special Even Though It Is a List

```yaml
# Base
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
      interval: 10s
      timeout: 3s
```

```yaml
# Override
services:
  api:
    healthcheck:
      test: ["CMD-SHELL", "python -c 'import sys; sys.exit(0)'"]
      interval: 5s
```

Logical result:

```yaml
healthcheck:
  test: ["CMD-SHELL", "python -c 'import sys; sys.exit(0)'"]
  interval: 5s
  timeout: 3s
```

The `healthcheck` mapping merges by key, but **the value of `test` is replaced whole**, even though it is a list. This is another reason you should not judge merge rules purely by seeing `-` bullets in YAML.

**Important:** the healthcheck `import sys; sys.exit(0)` only illustrates merging; it **does not measure real health**. In the runnable lab, we use an HTTP check.

## 7. Exception 2: `ports`, `volumes`, `secrets`, and `configs` Have Unique Keys

Several service-level sequences represent **resources** with keys that identify equivalent items across files.

| Service-Level Field | Key Distinguishing Items | Consequence |
| --- | --- | --- |
| `ports` | Combination of `ip`, `target`, `published`, `protocol` | Different published ports allow two mappings to coexist |
| `volumes` | `target` — mount path **inside the container** | Two mounts with the same target are merged/overridden by target rather than appearing independently at that path |
| `secrets` | `target` | Same target is treated as the same secret delivery location in the container |
| `configs` | `target` | Same target is identified by config delivery location |

Compose treats entries with **different keys** as distinct items; when **keys match**, properties are merged/prioritized according to resource semantics instead of blindly appending duplicates.

### 7.1. `ports`: Matching `target` Alone Does Not Replace

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8080:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
```

The result can include both ports:

```text
127.0.0.1:8080 -> container:80/tcp
127.0.0.1:8081 -> container:80/tcp
```

Host IP and container target match, but **`published` ports differ**, making these **two entries with different keys**. If two entries share the exact same full identity key, they are not treated as two separate ports to publish twice.

**Risk:** merely adding a new loopback port does not guarantee the old public port was removed. Review **every** port mapping in the final model before running `up`.

### 7.2. `volumes`: `target` Is the Unique Key

```yaml
# Base
services:
  db:
    volumes:
      - dbdata:/var/lib/postgresql/data

volumes:
  dbdata:
```

```yaml
# Override (merge-rule example ONLY; DO NOT apply carelessly to real data)
services:
  db:
    volumes:
      - ./local-db:/var/lib/postgresql/data
```

Here, both entries share **`target` `/var/lib/postgresql/data`**. The final model cannot attach two different sources to **the exact same mount target** as two independent mounts; the entry for that target follows the unique-key rule, so the base volume source can be replaced by the dev bind mount.

**Data warning:** if the DB already has data in the named volume `dbdata` and an overlay switches to the host directory `./local-db`, the DB may initialize fresh data and appear to have "lost data." The old volume may still exist on the Docker host, but **the container has mounted a different source**. Do not run `down -v` as a "quick fix."

### 7.3. `secrets` and `configs` Also Use `target`

**Explanatory example only**:

```yaml
# Base
services:
  api:
    secrets:
      - source: api_key_v1
        target: api_key
```

```yaml
# Override
services:
  api:
    secrets:
      - source: api_key_v2
        target: api_key
```

Both entries share `target: api_key`, so Compose recognizes the **same target file path** and applies the unique-resource merge rule. This snippet is **not a standalone runnable file**: it requires real top-level secret definitions and proper provisioning/revocation systems. Changing the secret source **does not automatically revoke** the old credential at the API provider or database.

Similarly, `configs` identifies entries by `target`. If your goal is to remove or completely replace the `secrets` or `configs` list, inspect the merge explicitly and use an appropriate structure or override mechanism—do not assume "listing a later file makes the earlier file vanish."

### 7.4. Do Not Confuse Top-Level `volumes` with `service.volumes`

```yaml
volumes:
  pgdata:
    driver: local
```

This is a **top-level mapping** describing the `pgdata` resource. By contrast:

```yaml
services:
  db:
    volumes:
      - pgdata:/var/lib/postgresql/data
```

is a **sequence of service mounts**, keyed uniquely by `target`. Both share the name `volumes`, yet their **YAML locations differ**, so do not assume the same merge rule applies to both.

## 8. Runnable Lab: Merging Mappings, Scalars, Ports, and Command

We will run a Python HTTP server and an Alpine worker using **two Compose files**. The example intentionally selects fields with different merge rules so you can verify them via `docker compose config` and live runtime behavior.

What to observe:

- `environment` and `labels` are mappings: matching keys are updated, other keys are kept.
- `working_dir` is a scalar: dev overrides base.
- `command` is a special list: dev **completely replaces** base.
- `ports` has two entries with different published ports: both 8080 and 8081 route to container port 8000.
- `healthcheck.test` is replaced entirely from CMD to CMD-SHELL, while base `timeout` and `retries` remain when omitted in dev.
- Named volume `webdata` remains declared and mounted per base configuration.

### 8.1. Create the Directory and Base File

Create the structure:

```text
compose-merge-lab/
├── compose.yaml
└── compose.dev.yaml
```

Contents of **`compose.yaml`**:

```yaml
name: compose-merge-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-u", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    labels:
      com.example.owner: training
      com.example.tier: frontend
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - webdata:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WORKER_MODE: base
      LOG_LEVEL: info
    depends_on:
      web:
        condition: service_healthy

volumes:
  webdata:
```

**The base file can run on its own:** Python provides `http.server` and `urllib.request` in its standard library; Alpine has `/bin/sh` and `sleep`. The named volume `webdata` mounts at `/srv` to hold demo content persistently across recreations—not sensitive data.

### 8.2. Create the Dev Environment Override File

Contents of **`compose.dev.yaml`**:

```yaml
services:
  web:
    working_dir: /srv
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /srv
    environment:
      APP_MODE: dev
      TRACE_HTTP: "false"
    labels:
      com.example.owner: developer
      com.example.stage: development
    ports:
      - "127.0.0.1:8081:8000"
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/", timeout=2)' || exit 1
      interval: 5s

  worker:
    command: ["sh", "-c", "echo worker-dev; while true; do sleep 3600; done"]
    environment:
      WORKER_MODE: dev
```

Notes:

- The dev file **does not repeat** `image`, `volumes`, `depends_on`, or top-level `webdata`. These are preserved from base.
- `APP_MODE` and `WORKER_MODE` are **non-sensitive values** illustrating merges; no `.env` file is needed.
- `web`'s `command` is replaced by a complete list including `--directory /srv`. If Compose had appended argument arrays instead of replacing, the server would receive invalid arguments.
- `healthcheck.test` changes from CMD to CMD-SHELL; `interval` drops to 5 seconds, while `timeout: 3s` and `retries: 3` are retained via mapping merge.
- `ports` does **not** mean "dev replaces 8080 with 8081." Both host ports are published in the final model.

### 8.3. Inspect Merged Configuration Before Running

From inside `compose-merge-lab`:

```bash
docker compose version
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
```

In this demo environment without secrets, you can inspect the full `config`. In real systems, **never print full configs to public CI logs** when sensitive environment variables exist: `docker compose config` can output **interpolated values**.

Look for the following results in the normalized output:

| Field | Expected Result | Rule Verified |
| --- | --- | --- |
| `web.image` | `python:3.12-alpine` | Base kept when dev omits it |
| `web.working_dir` | `/srv` | Later scalar takes precedence (same value in this example) |
| `web.environment.APP_MODE` | `dev` | Matching mapping key replaced |
| `web.environment.LOG_LEVEL` | `info` | Base-only mapping key kept |
| `web.environment.TRACE_HTTP` | `"false"` | Dev-only mapping key added |
| `web.labels.com.example.owner` | `developer` | Matching mapping key replaced |
| `web.labels.com.example.tier` | `frontend` | Base mapping key kept |
| `web.labels.com.example.stage` | `development` | Dev mapping key added |
| `web.command` | Only the dev list including `--directory /srv` | `command` sequence **replaces**, does not append |
| `web.ports` | Host `8080` **and** `8081`, both to target `8000` | Two port entries with different published keys |
| `web.healthcheck.test` | Begins with `CMD-SHELL` | Special test sequence replaced |
| `web.healthcheck.interval` | `5s` | Scalar inside mapping replaced |
| `web.healthcheck.timeout` | `3s` | Remaining key from base |
| `worker.environment.LOG_LEVEL` | `info` | Base mapping key kept |
| `worker.environment.WORKER_MODE` | `dev` | Dev mapping key replaces base |
| `web.volumes` | Mount `webdata:/srv` | Base sequence kept since dev omits it |

**Note:** `docker compose config` may normalize `ports` syntax into `target/published/host_ip/protocol` form and convert env lists into mappings; exact rendering depends on the Compose version. Compare **field semantics**, not just whitespace formatting.

### 8.4. Start the Stack and Observe Both Published Ports

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml port web 8000
```

Because `web` has two mappings to the same target `8000`, `docker compose port web 8000` may not display **all mappings** on every version. Use `docker compose ... ps` and compare against both mappings in `config`; do not conclude the second port does not exist from a single line of output.

Test from the host machine:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8081/
```

In PowerShell where `curl` is an alias, use `curl.exe -fsS ...`. Both URLs reach **the same `web` container service**, so they typically return the same default Python HTTP directory listing page.

If `8080` or `8081` is already in use, Docker will fail to bind. Change the **published host port** in your lab files, re-run `config` and `up -d`; do not blindly change the internal container port `8000`, because the server and healthcheck rely on it.

### 8.5. Create a Demo File Inside the Named Volume

Use this command with **non-sensitive** data:

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec web sh -c 'printf "merge-ok\n" > /srv/result.txt'
```

Because `/srv` is the named volume `webdata`, the Python HTTP server serves this file. Fetch it:

```bash
curl -fsS http://127.0.0.1:8080/result.txt
curl -fsS http://127.0.0.1:8081/result.txt
```

Expected output on both ports:

```text
merge-ok
```

This demonstrates that **both merged port entries lead to the same service**, while the `webdata:/srv` mount from base remains active.

### 8.6. Swap File Order to Prove Precedence

Only **inspect the configuration**, no need to re-run containers:

```bash
docker compose -f compose.dev.yaml -f compose.yaml config --quiet
docker compose -f compose.dev.yaml -f compose.yaml config
```

When the base file is applied **last**, matching scalars and mapping keys like `APP_MODE`, `WORKER_MODE`, `com.example.owner`, and `healthcheck.test` revert to base values. However, the two port entries with different published ports **can still coexist** under the unique-resource rule; do not treat reversing file order as a reliable way to drop a port.

Do not run `up -d` with reversed order on a real active project just to "test," because it can recreate containers with altered settings. `config` is the right inspection step first.

### 8.7. Clean Up Resources Properly

Reuse the **exact same file combination** that was started:

```bash
docker compose -f compose.yaml -f compose.dev.yaml down
```

The named volume `webdata` normally remains after `down`. **Do not run `down -v` just to end the lab if data needs to be kept**; the `-v` flag removes the project's named volumes.

## 9. When You Need to Replace a Sequence Completely: Reset and Override

Sometimes you **do not want to append**—for example, you need to **remove all published ports** from base in a CI file, or replace the entire port list so no unintended endpoints stay open.

### 9.1. `!reset` — Reset Attribute to Default/Empty

Example base file:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Override file:

```yaml
services:
  web:
    ports: !reset []
```

On Compose versions supporting this tag, `!reset` resets the attribute to its **default or empty value** instead of merging normally. Here, the intent is to **publish no ports** for `web` in the merged model.

**Note:** `!reset` is a Compose-specific YAML tag, not standard YAML syntax understood by every parser. Check your plugin version before introducing it to CI; do not assume arbitrary YAML tools can parse it.

### 9.2. `!override` — Replace the Entire Attribute

To replace the **entire** port list with a new one, Compose supports `!override` in compatible versions (**Docker Compose 2.24.4 and later**):

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8081:80"
```

Intent: port `8080` from base is gone, keeping only the `8081` mapping from the overlay. Standard append/unique-resource rules are bypassed for the tagged attribute.

If your system uses an older Compose that lacks support, **do not apply the tag and assume it works**. You can redesign the configuration—putting port publishing only in environment-specific files while keeping `ports` out of base—or upgrade the Compose plugin through an approved workflow.

### 9.3. Decision Rules

| Goal | Typical Approach |
| --- | --- |
| Replace a single scalar | Redeclare the field in the later file |
| Add/adjust a few mapping keys | Redeclare specific keys |
| Add items to a normal sequence | Declare sequence in the later file |
| Add another host port | Declare `ports` in later file, then **check old ports too** |
| Remove all `ports` | `ports: !reset []` if supported |
| Replace all `ports` | `ports: !override [...]` on supported versions |
| Keep base free of published ports | Design base without `ports`, put publishing in environment overlays |
| Change mount at the same `target` | Understand target unique key, verify data source and data |

**Recommendation:** when security policy requires that certain ports **never** open in CI/production, designing base **without published ports** and adding them intentionally in the dev overlay is usually simpler, easier to audit, and less dependent on override tags.

## 10. Two Easy Confusions: Per-File Interpolation and Relative Paths

The merge rules above happen in a pipeline after Compose processes the input data. Two more factors can make results differ from expectations.

### 10.1. Interpolation Runs Per File Before Merging

Example:

```yaml
# compose.yaml
services:
  api:
    image: alpine:3.20
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

```yaml
# compose.dev.yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Compose interpolates **each file individually**, then merges the models. Here, dev overrides `LOG_LEVEL` to `debug`. Never think of `LOG_LEVEL` in the override file as a "local variable" referenced by the base file during interpolation: files do not pass YAML values to one another like a programming language.

Interpolation sources such as shell environment, `.env`, or `--env-file` apply when **Compose reads the model**, and are not automatically identical to the container's `environment:`. With real credentials, `docker compose config` can print **interpolated values**; prefer `config --quiet` and proper Compose secrets/secret managers.

### 10.2. Relative Paths Usually Follow the First Base File

When specifying multiple files with `-f`, relative paths in the configuration are resolved within the context of the **first specified base Compose file**, because override files may be partial fragments rather than standalone models.

Example structure:

```text
project/
├── compose.yaml
├── app/
└── overlays/
    └── dev.yaml
```

Invocation:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

If `overlays/dev.yaml` specifies `build.context: ./app` or binds `./app:/app`, do not automatically assume `./app` means `overlays/app`. Under standard multi-file `-f` merging, relative paths normally resolve against the **first base file's directory** `project/` (unless other project-directory mechanisms or options are used).

**Best practice:** standardize base file placement and always run `docker compose ... config` to catch invalid build/mount paths; in CI, verify source files actually exist before running `up`. In particular, bind mounts can silently create empty directories when paths are wrong, leading operators to think data disappeared.

## 11. Compose Merge Is Not YAML Anchors, `extends`, or `include`

Several configuration reuse techniques exist, operating at **different levels**:

| Mechanism | Scope and Purpose | Key Distinction |
| --- | --- | --- |
| `-f base -f override` | Merges **multiple Compose models** into one, in order | Applies Compose mapping/scalar/sequence merge rules |
| YAML anchor `&name` and alias `*name` | Reuses nodes **within a single YAML document/file** | Handled earlier by the YAML parser; cannot reference anchors from another file |
| YAML merge key `<<: *common` | Merges **YAML mappings** within one document when parser supports it | Does not share Compose's sequence/unique-resource rules |
| Extension field `x-...` | Holds reusable config fragments, often combined with YAML anchors | Does not generate services on its own; must be referenced properly |
| `extends` | Lets one service inherit another service's config per Compose rules | Has its own conditions and rules, not equivalent to adding another `-f` file |
| `include` | Composes modular submodels via Compose's include mechanism | Has its own path/scope/collision semantics, not ordered overlay merging like `-f` |

YAML anchor example inside **a single file**:

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  REGION: local

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: api

  worker:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: worker
```

Here `<<: *common-env` is a **YAML mapping merge**, reusing two environment keys within **one document**. It does not replace Compose's merge rules when passing multiple `-f` flags. Never define an anchor in `compose.yaml` and reference it in `compose.dev.yaml`: each file is parsed independently, so cross-file aliases will not resolve as intended.

When building large modular structures with `extends` or `include`, consult official documentation separately and check your Compose version. This lesson focuses on **merging files selected via `-f`**, without assuming all reuse techniques share identical behavior.

## 12. Verification Habits Before `up` or Deploy

A safe workflow for multi-file projects:

1. **Lock file order:** base first, environment overlays after. Record the official command in README or managed CI scripts.
2. **Check syntax:** run `docker compose -f compose.yaml -f compose.dev.yaml config --quiet`.
3. **Inspect final model:** in environments without real secrets, inspect `config`—specifically `ports`, `volumes`, `environment`, `command`, `healthcheck`, `networks`, and `secrets`.
4. **Verify intentional differences:** which scalars changed, which mapping keys stayed, which sequences appended or were overridden.
5. **Verify paths:** do build context, bind sources, env files, and secret files point to the intended host locations?
6. **Verify ports and networks:** were any old public ports unintentionally kept; are services on the required networks?
7. **Verify data:** is the DB service still attached to the right named volume/target? Never run `down -v` to "clean up" a merge mistake.
8. **Verify healthcheck:** did a new test replace the old one completely, do tools exist in the image, and does it use the internal port?
9. **Run `up -d` carefully:** inspect `ps`, app logs, and integration tests rather than assuming valid config means healthy services.
10. **Pin tool versions:** especially when using `!reset`, `!override`, `include`, or newer Compose features.

**Security note:** never paste credentials into Compose overrides, committed `.env` files, CI logs, or `docker compose config --environment`. If you only need structural validation, run `config --quiet`; if you must inspect full output, use dummy data or controlled operational channels.

## 13. Common Errors Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Dev file adds port 8081, yet host still opens 8080 | `ports` is a unique-resource sequence; entries with different keys coexist | Inspect all `ports` in `config`, use `!reset`/`!override` or remove ports from base |
| `command` in dev loses flags from base | `command` is **replaced whole**, not appended | Write out the complete desired command in the overlay |
| `healthcheck.test` unexpectedly switched from CMD to CMD-SHELL | Test sequence is a replacement exception | Check the complete merged test and available shell in the image |
| `LOG_LEVEL` still comes from base despite dev defining `environment` | Mapping merge retains non-overridden keys | Explicitly set `LOG_LEVEL` in dev if you want to change it |
| `labels` retains old stage keys | Mappings do not automatically remove existing keys | Use an appropriate reset/replace mechanism or design separate environment labels |
| Database looks like it lost data after dev overlay | Mount at the same target switched from named volume to bind mount | Inspect `services.db.volumes` after merge and Docker mounts; do not delete old volume |
| Override file in subdirectory cannot find bind source | Relative paths resolve against the first base file | Check paths relative to base/project directory |
| Interpolated variable does not pull from YAML `environment` | Interpolation occurs before merge and before container start | Use shell/`.env`/`--env-file` for Compose, separate from runtime env |
| `!override` reports unsupported tag | Compose plugin is too old or external parser lacks tag support | Check version, upgrade in controlled fashion, or redesign overlays |
| YAML alias reports undefined | Anchor referenced from another file or wrong document | Keep anchors and aliases in the same file/document |
| Different `-f` order between dev machine and CI | Scalars/mapping keys follow file order precedence | Standardize scripts/commands, check CI `config` output |
| Container reports "port already allocated" | Conflicting host ports remain after merge | Inspect all port mappings across both files, change/remove unneeded entry |
| `docker compose config` passes, yet API fails to start | Merge checks structure, not application health | Check image, logs, healthcheck, DNS, volumes, and credentials |
| Edited Compose file and only ran `restart` | Restart does not apply new container definitions | Run `docker compose -f ... up -d SERVICE` to reconcile changes |
| No changes seen because `compose.override.yaml` auto-loaded | Compose auto-discovers the default override when `-f` is omitted | Confirm the exact list of files being used |

### 13.1. Minimal Diagnostic Recipe

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 web
```

Only print full `config` on audited non-sensitive data because it can reveal interpolated environment variables. `config --quiet` validates the model, though it does not guarantee error messages or other logs are free of secrets.

## 14. Self-Check Exercises

**Question 1.** Base defines `image: alpine:3.20` and `restart: "no"`; overlay only defines `restart: on-failure`. Which fields remain after merge?

**Answer:** `image: alpine:3.20` is kept from base; `restart` becomes `on-failure` from the overlay. Scalars are replaced on matching keys without deleting keys absent from the later file.

**Question 2.** Base has `environment: {APP_ENV: base, LOG_LEVEL: info}`; dev has `environment: {APP_ENV: dev, DEBUG: "true"}`. Result?

**Answer:** `APP_ENV=dev`, `LOG_LEVEL=info`, `DEBUG=true` (string). Mappings merge by key.

**Question 3.** Base has `ports: ["127.0.0.1:8080:80"]`; dev has `ports: ["127.0.0.1:8081:80"]`. Does only port 8081 remain?

**Answer:** No. The two entries differ in `published`, so usually **both 8080 and 8081** remain in the final model. Use reset/override or redesign if you only want one port.

**Question 4.** Why doesn't `command: ["python", "app.py"]` append to base's `command: ["python", "-u", "app.py"]`?

**Answer:** `command` is an exception: the later file **replaces the value whole**, even though it is written as a YAML sequence.

**Question 5.** Base has `healthcheck: {interval: 10s, timeout: 3s, test: ["CMD", ...]}`. Dev only defines `healthcheck.interval: 5s`. What happens to the other fields?

**Answer:** `interval` becomes `5s`; `timeout` and `test` stay from base, because mappings merge by key and dev did not override them.

**Question 6.** If dev declares `healthcheck.test` as a `CMD-SHELL` list, does it append onto the old `CMD` test list?

**Answer:** No. `healthcheck.test` is a replacement-exception sequence, not appended.

**Question 7.** Base mounts `pgdata:/var/lib/postgresql/data`, dev mounts `./temp-db:/var/lib/postgresql/data`. Why is this dangerous?

**Answer:** `services.db.volumes` identifies entries by **target**; the overlay can replace the source at the same mount target, causing the DB to use another directory's data. The old named volume may still exist; do not run `down -v` hastily.

**Question 8.** How do `!reset []` and `!override [...]` differ when applied to `ports`?

**Answer:** `!reset []` resets inherited port values to empty; `!override` replaces the whole list with the new list. `!override` requires a supporting Compose plugin (2.24.4+).

**Question 9.** Dev file is in `overlays/dev.yaml`, base is in `compose.yaml`. Which directory does relative path `./app` in dev normally resolve against when merging with `-f`?

**Answer:** Against the first base Compose file's directory under standard multi-file `-f` merging, not by default against the dev file's own directory.

**Question 10.** Can you define `&common` in base and use `*common` in a separate dev file?

**Answer:** Not via standard YAML anchors: each YAML document/file is parsed independently, so aliases cannot cross file boundaries.

**Question 11.** Why should you avoid printing full `docker compose config` in CI containing real secrets?

**Answer:** Interpolated values in `environment` and configurations can be rendered verbatim. Use controlled inspection channels; `config --quiet` reduces output when checking syntax, though it does not inherently block every leak path.

**Question 12.** When reversing order to `-f dev -f base`, does it always remove ports declared only in dev?

**Answer:** No. Order primarily determines precedence for scalars/mapping keys, whereas `ports` with distinct keys can still coexist. Inspect the final model or use intentional reset/override.

## 15. Summary

- **`-f` order matters:** later files merge onto earlier files, which does not mean every base attribute is deleted.
- **Scalars:** later values **replace** earlier values at the same key.
- **Mappings:** merge by key; matching keys take the later value, non-matching keys **are kept**.
- **Sequences:** usually **append**, but do not apply this blindly to every attribute.
- **Replacement exceptions:** `command`, `entrypoint`, and `healthcheck.test` do not concatenate like ordinary lists.
- **Unique-key resources:** `ports` keys on ip/target/published/protocol; `volumes`, `secrets`, and `configs` key on target.
- **Do not confuse YAML positions:** top-level `volumes:` is a mapping; `services.db.volumes:` is a list of mounts with its own rules.
- **To remove inherited items:** use `!reset`/`!override` when appropriate and supported by your plugin, or redesign base to avoid unintended open ports or data overrides.
- **Compose interpolation runs per file before merge**, and relative paths with multiple `-f` flags usually follow the first base file.
- **Always verify with `docker compose config`**, combined with runtime, healthcheck, network, and persistence tests; never print real secrets into logs.

### Official Docker Documentation

- [Docker Docs — Compose: Merge](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Docs — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Compose Specification: Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Fragments with YAML anchors](https://docs.docker.com/reference/compose-file/fragments/)
- [Docker Docs — Include](https://docs.docker.com/reference/compose-file/include/)

Understanding **which values get replaced, which mappings retain keys, and which lists accumulate** enables you to scale Compose across environments without accidentally publishing extra ports, swapping data paths, or losing startup commands. A small edit in an override file is only safe once you have verified the **final model**, rather than reading the override file in isolation.
