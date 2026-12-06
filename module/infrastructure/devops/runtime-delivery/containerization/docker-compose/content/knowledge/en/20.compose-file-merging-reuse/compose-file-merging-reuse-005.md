# Using Extension Fields and YAML Anchors for Repeated Configuration

A Docker Compose stack may have multiple services sharing the same base image, restart policy, healthcheck, management labels, networks, or environment variables. Copying whole blocks from `api` to `worker` and `scheduler` makes it easy to miss one place when updating a shared value. Docker Compose supports **extension fields starting with `x-`**, while YAML syntax provides **anchors (`&`), aliases (`*`), and mapping merge keys (`<<`)**. Combining these features properly reduces duplication while keeping a single Compose file readable and verifiable.

Key things to remember: **`x-*` holds extension data that Compose does not treat as standard configuration fields; `&anchor` and `*alias` are YAML referencing mechanisms; `<<: *anchor` merges a mapping's keys at the current level.** They are not a programming language, do not create arbitrary dynamic templates, and are not equivalent to merging multiple Compose files with `-f`. Misunderstanding them can silently drop environment variables, duplicate ports, or expose secrets to the wrong services.

This lesson belongs to the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will author a lab with two Alpine services sharing base configuration, labels, and environment variables, verify the effective configuration and container runtime environment, and then examine limitations when reusing networks, volumes, secrets, builds, and multi-environment configurations in reproducible development or integration-test stacks.

## 1. Three Easily Confused Mechanisms: `x-*`, YAML Anchors, and Compose Merge

### Compose Extension Fields: `x-*`

The Compose Specification allows keys starting with `x-` as **extension fields**, for example:

```yaml
x-team-metadata:
  owner: platform
  cost_center: training

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

The `x-team-metadata` block is purely extension metadata; by itself, it **does not** give container `api` an `owner` environment variable or a `cost_center` label. Docker Compose does not execute this block as a service, network, or volume. External tools may interpret extension fields under their own conventions, but never assume Docker Compose applies them automatically.

Extension fields can also store configuration blocks intended for reuse via YAML aliases:

```yaml
x-defaults: &defaults
  image: alpine:3.20
  restart: "no"

services:
  api:
    <<: *defaults
    command: ["sh", "-c", "sleep 3600"]
```

In this example, the **YAML merge** is what pulls `image` and `restart` into the service definition. Without `<<: *defaults`, `x-defaults` has no effect on `api`.

### Anchors, Aliases, and Merge Keys Are YAML Syntax

| Symbol | Role | Example |
| --- | --- | --- |
| `&common` | Defines an **anchor** on a YAML node | `x-common: &common` |
| `*common` | **Alias** referencing the anchored node | `environment: *common` |
| `<<: *common` | **Merges the anchored mapping** into the current mapping | `services.api: { <<: *common, ... }` |
| `x-common` | Compose **extension field**, used to store content outside the standard schema | `x-common: &common` |

Using an alias directly as a value versus using a merge key are not equivalent:

```yaml
x-env: &shared_env
  APP_ENV: integration
  LOG_LEVEL: info

services:
  api:
    image: alpine:3.20
    environment: *shared_env
```

Here, `environment` is directly the mapping referenced by the alias. Conversely:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      <<: *shared_env
      LOG_LEVEL: debug
```

The merge key lets you add or **override specific keys** in the new mapping: `APP_ENV` stays `integration`, and `api`'s `LOG_LEVEL` becomes `debug`.

### Compose Multi-File Merging Is a Separate Step

When running `docker compose -f compose.yaml -f compose.dev.yaml config`, Compose parses each YAML file, performs interpolation, and merges the **Compose models** according to Compose Specification rules. That is not YAML `<<`. These two mechanisms differ in execution order and merge semantics; Section 8 illustrates this with an example.

```text
compose.yaml
  ├─ YAML parser: &anchor, *alias, <<
  └─ Compose interpolation/model
                                ┐
compose.dev.yaml                ├─ Compose merge (-f in order)
  ├─ Separate YAML parser       │
  └─ Compose interpolation/model┘
                 │
                 ▼
          docker compose config
           (effective model)
                 │
                 ▼
          build / up / run
```

## 2. Writing Verifiable Shared Blocks

Suppose two services both need the Alpine image, a shared network, and the same healthcheck policy. We can declare **a base mapping**:

```yaml
x-service-base: &service_base
  image: alpine:3.20
  restart: "no"
  networks:
    - backend
  command: ["sh", "-c", "while :; do sleep 60; done"]

services:
  api:
    <<: *service_base

  worker:
    <<: *service_base

networks:
  backend: {}
```

Both services receive `image`, `restart`, `networks`, and `command` from `service_base`. In the final model, they are two independent services with separate containers—not "two names for the same container."

You can specify per-service values right after the merge key:

```yaml
services:
  api:
    <<: *service_base
    command: ["sh", "-c", "echo API; exec sleep 3600"]

  worker:
    <<: *service_base
    command: ["sh", "-c", "echo WORKER; exec sleep 3600"]
```

The `command` specified **explicitly** in each service overrides the `command` merged from `service_base`. Redeclaring a scalar or sequence key at the same level does not cause Compose to keep both commands and run them in sequence.

### You Can Anchor Any Suitable YAML Node, Not Just Services

```yaml
x-common-labels: &common_labels
  org.example.team: devops
  org.example.purpose: integration-test

x-common-env: &common_env
  APP_ENV: integration
  RETRY_LIMIT: "3"

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    labels:
      <<: *common_labels
      org.example.role: api
    environment:
      <<: *common_env
      SERVICE_ROLE: api
```

Labels and environment variables are merged inside **their own nested mappings**. This not only reduces repetition but clarifies boundaries: each service defines its own `SERVICE_ROLE` and `org.example.role` while preserving shared fields.

Names starting with `x-` are just a convention for extension fields; anchor names after `&` are identifiers **within the YAML document**. They do not need to match: `x-common-env: &shared_runtime` is valid, and the alias must then be `*shared_runtime`.

## 3. Watch Out: YAML `<<` Performs Shallow Mapping Merges Only

This is the most critical real-world pitfall with anchors. Consider a base block:

```yaml
x-base: &base
  image: alpine:3.20
  environment:
    APP_ENV: integration
    LOG_LEVEL: info
    RETRY_LIMIT: "3"
```

If a service writes:

```yaml
services:
  api:
    <<: *base
    environment:
      LOG_LEVEL: debug
```

then **the entire `environment` mapping from `base` is overwritten** at the service level by the new `environment` mapping. The result of the **YAML merge** inside the same file is:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      LOG_LEVEL: debug
```

`APP_ENV` and `RETRY_LIMIT` are gone from the service's `environment` mapping. It does not deep-merge nested keys. This is a dangerous bug if a service loses database connection variables, timeouts, or security flags that the author assumed were inherited.

### The Right Way: Anchor Nested Mappings Separately

```yaml
x-base-env: &base_env
  APP_ENV: integration
  LOG_LEVEL: info
  RETRY_LIMIT: "3"

x-base-service: &base_service
  image: alpine:3.20
  command: ["sh", "-c", "sleep 3600"]

services:
  api:
    <<: *base_service
    environment:
      <<: *base_env
      LOG_LEVEL: debug

  worker:
    <<: *base_service
    environment:
      <<: *base_env
      SERVICE_ROLE: worker
```

Now, the merge inside `api`'s `environment` mapping yields `APP_ENV=integration`, `RETRY_LIMIT=3`, and `LOG_LEVEL=debug`. `worker` receives `LOG_LEVEL=info` by default. **Place anchors at the level you expect to customize**, not just at the whole-service level.

| Scenario | YAML Merge Behavior | How to Design |
| --- | --- | --- |
| Service redeclares `image` after `<<: *base` | Service's `image` wins | Acceptable if intentionally changing image. |
| Service redeclares `environment` after `<<: *base` | Entire `environment` mapping from base is replaced | Anchor the `environment` mapping separately and merge inside it. |
| Service redeclares `healthcheck` | Entire `healthcheck` object from base is replaced | Use a separate healthcheck or anchor nested mappings if appropriate. |
| Service redeclares `volumes` | New volume list replaces the base list **at the YAML merge step** | Declare the complete list or organize differently; do not expect auto-appending. |
| Service redeclares `ports` | Old list is replaced at the YAML merge step | Check host and internal ports to avoid conflicts. |

### List Aliases Do Not Support "Appending Elements" with `<<`

`<<` works on **mappings**, not sequence concatenation. For example:

```yaml
x-common-networks: &common_networks
  - backend
  - telemetry

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks: *common_networks

networks:
  backend: {}
  telemetry: {}
```

`networks: *common_networks` is valid because it reuses the entire list. However, you cannot write `networks: [*common_networks, edge]` to produce a flat three-element list: YAML produces a **nested list of lists**, which violates Compose's `networks` schema. If you need list variations, write separate lists or use multiple Compose files under verified merge rules; never invent unsupported list-concatenation syntax.

## 4. Lab: Two Services Inheriting Image, Network, Healthcheck, and Labels

This lab uses one `compose.yaml` file, the `alpine:3.20` image, and two services: `api` and `worker`. No Dockerfile, volumes, secrets, or host published ports are needed. Use Docker Engine/Docker Desktop and Docker Compose V2 on a practice Docker context; if Alpine is not cached locally, Docker may need to pull it.

Create a dedicated directory `anchors-lab`, and save the following into **`compose.yaml`**:

```yaml
x-common-env: &common_env
  APP_ENV: integration
  LOG_LEVEL: info
  RETRY_LIMIT: "3"

x-common-labels: &common_labels
  org.example.team: devops
  org.example.purpose: anchors-lab

x-service-base: &service_base
  image: alpine:3.20
  command: ["sh", "-c", "while :; do sleep 60; done"]
  restart: "no"
  networks:
    - backend
  healthcheck:
    test: ["CMD-SHELL", "test -n \"$$APP_ENV\""]
    interval: 5s
    timeout: 3s
    retries: 5

services:
  api:
    <<: *service_base
    environment:
      <<: *common_env
      LOG_LEVEL: debug
      SERVICE_ROLE: api
    labels:
      <<: *common_labels
      org.example.role: api

  worker:
    <<: *service_base
    environment:
      <<: *common_env
      SERVICE_ROLE: worker
    labels:
      <<: *common_labels
      org.example.role: worker

networks:
  backend: {}
```

The extension blocks are **placed before where anchors are used** because aliases must reference anchors already seen by the YAML parser in the same document.

The three anchors have three distinct jobs:

1. `&common_env`: shared environment values. `api` overrides `LOG_LEVEL` at the **env level**, while `worker` does not.
2. `&common_labels`: two shared labels added to each service; `org.example.role` is per-service.
3. `&service_base`: shared image, command, restart policy, network, and healthcheck. It omits `env` to avoid shallow mapping overrides wiping default keys.

The illustrative healthcheck uses `$$APP_ENV` so Compose preserves the `$` character for the shell inside the container. Because the healthcheck only checks that the variable is non-empty, a healthy status **does not prove a real API is ready**. In real apps, probe the appropriate endpoint or dependency.

### Step 1 — Inspect the Effective Configuration Without Creating Containers

From the directory containing `compose.yaml`:

```bash
docker compose version
docker context show
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml config --services
docker compose -p anchors-lab -f compose.yaml config
```

In the `config` output, inspect the **expanded service sections** rather than expecting a fixed display order:

| Effective Key | `api` | `worker` |
| --- | --- | --- |
| `image` | `alpine:3.20` | `alpine:3.20` |
| `environment.APP_ENV` | `integration` | `integration` |
| `environment.LOG_LEVEL` | `debug` | `info` |
| `environment.RETRY_LIMIT` | `"3"` | `"3"` |
| `environment.SERVICE_ROLE` | `api` | `worker` |
| `labels.org.example.team` | `devops` | `devops` |
| `labels.org.example.role` | `api` | `worker` |
| `networks` | `backend` | `backend` |

Compose may normalize values, paths, and network/project names in its output. Some CLI versions may also display extension metadata; what matters is that **the final services contain the expected inherited fields**. `config --quiet` only validates the model; it does not prove containers will run cleanly.

### Step 2 — Create Both Services

```bash
docker compose -p anchors-lab -f compose.yaml up -d
docker compose -p anchors-lab -f compose.yaml ps
```

Expect two containers for `api` and `worker`, on the same project network yet with distinct container IDs. Healthchecks will report healthy once processes see a non-empty `APP_ENV`. No host ports are published, so `curl localhost:...` is not needed to verify this lab.

### Step 3 — Read Runtime Environment and Labels

```bash
docker compose -p anchors-lab -f compose.yaml exec -T api \
  printenv APP_ENV LOG_LEVEL RETRY_LIMIT SERVICE_ROLE

docker compose -p anchors-lab -f compose.yaml exec -T worker \
  printenv APP_ENV LOG_LEVEL RETRY_LIMIT SERVICE_ROLE
```

Expected output for `api`:

```text
integration
debug
3
api
```

Expected output for `worker`:

```text
integration
info
3
worker
```

Inspect live labels from Docker Engine:

```bash
docker compose -p anchors-lab -f compose.yaml ps -q api
docker compose -p anchors-lab -f compose.yaml ps -q worker
```

Take the real IDs from the two commands above and substitute them into the label inspection command for each container:

```bash
docker inspect CONTAINER_ID \
  --format '{{json .Config.Labels}}'
```

`CONTAINER_ID` is a placeholder, not a container name. The output should include the two shared labels and the corresponding `org.example.role` label, alongside internal labels added automatically by Compose. This confirms that aliases/merges produced **real container attributes**, not just shorter YAML.

### Step 4 — Verify a Single-Service Change

Edit **only** `api`'s `LOG_LEVEL` from `debug` to `trace`, leaving `x-common-env` and `worker` untouched:

```yaml
services:
  api:
    <<: *service_base
    environment:
      <<: *common_env
      LOG_LEVEL: trace
      SERVICE_ROLE: api
```

This is **an excerpt of the edit in the lab file**, not a standalone Compose file. After editing:

```bash
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml up -d api
docker compose -p anchors-lab -f compose.yaml exec -T api printenv LOG_LEVEL
docker compose -p anchors-lab -f compose.yaml exec -T worker printenv LOG_LEVEL
```

`api` should print `trace`, while `worker` prints `info`. Compose recreates `api` when its effective environment configuration changes; a plain `docker compose restart api` does not reload new environment variables into an existing container. Changing `api`'s own fields does not recreate `worker` if `worker`'s effective config is unchanged.

### Step 5 — Clean Up the Lab

```bash
docker compose -p anchors-lab -f compose.yaml down
```

`down` stops and removes containers and networks created by the project. This lab has no named volumes, so no data-deletion flag is needed. In real stacks, `down --volumes` can delete managed volume data—**never run it just to fix an anchor mistake**.

## 5. Common Mistake: Reusing Fields That Must Be Distinct

A shared block should not hold everything simply because services look similar today. Specifically, certain fields **should not be copied verbatim**:

| Field | Risk When Copied via Anchor | Recommendation |
| --- | --- | --- |
| `ports` | Two services both publish `127.0.0.1:8080:80` on the same host → collision | Use service-specific host ports, or publish only through a proxy. |
| `container_name` | Static container names collide, blocking scaling and project isolation | Usually omit `container_name` and let Compose name containers automatically. |
| `volumes` pointing to the same named volume | Two services may write to the same location unintentionally; data corruption | Share volumes only after designing concurrency, backups, permissions, and locking. |
| `secrets` | Over-grants secrets to services that do not need them | Grant secrets per service following least privilege. |
| `configs` | Exposes private or inappropriate config files to all containers | Grant per role and validate target paths. |
| `healthcheck` | One shared endpoint/command may not reflect readiness across all apps | Share only when protocol and readiness criteria match. |
| `depends_on` | Copying nonexistent dependencies causes unnecessary waits or dependency cycles | Model the DAG to match real dependencies rather than copying blindly. |
| `build` / `image` | All services accidentally build the same context or share identical image tags | Specify sources/tags per service; group only truly shared options. |
| `environment` | Copies wrong URLs, roles, credentials, or feature flags across contexts | Anchor a minimal common mapping and override per-service values. |

Example **not to use**:

```yaml
x-bad-base: &bad_base
  image: nginx:stable-alpine
  container_name: fixed-web
  ports:
    - "127.0.0.1:8080:80"

services:
  web_a:
    <<: *bad_base
  web_b:
    <<: *bad_base
```

Both services receive the same `container_name` and attempt to publish the same host port. Renaming `web_b` does not fix two containers fighting over resources. Keep singleton-scoped fields out of base anchors and configure them per service; even better, when multiple backends need one entry point, use a reverse proxy on a shared network.

### Do Not Treat Extension Fields as a Security Mechanism

An `x-common-secrets` block containing passwords is still **plaintext inside the Compose file**. Anchors do not encrypt or hide values from file readers, and `docker compose config` can reveal interpolated data. If a service needs a secret, use the proper `secrets`/secret-store mechanism, restrict which services receive grants, and protect secret sources on hosts/CI.

Likewise, `x-common-env` does not put variables into a container by itself: only when a service uses the appropriate alias/merge and Compose creates the container from the effective configuration do those variables appear at runtime.

## 6. Using Anchors with Interpolation, Quotes, and Typed Values

Anchors operate at the **YAML layer**, while `${VAR}` and `$$` belong to **Compose interpolation**. They can be combined, but check each layer carefully.

```yaml
x-common-env: &common_env
  APP_ENV: "${APP_ENV:-development}"
  HTTP_TIMEOUT: "${HTTP_TIMEOUT:-15}"
  MESSAGE: "Cost is $$5"

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      <<: *common_env
      SERVICE_ROLE: api
```

After interpolation, `APP_ENV` takes its value from CLI/`.env` or defaults to `development`; `HTTP_TIMEOUT` stays a string; `MESSAGE` contains a literal `$` sign. Anchors do not determine interpolation variable sources or create new precedence rules.

Key notes:

- **`.env` does not automatically become the runtime environment.** It provides values for Compose interpolation; variables must be referenced in `environment` or an appropriate mechanism to enter containers.
- **Use `$$` to keep a literal `$` inside Compose YAML values.** Especially important when `sh -c` commands need variable expansion **inside the container** rather than on the host running the CLI.
- **Quote strings that YAML might coerce into other types**, such as `"3"`, `"false"`, or values containing `:` and `#`. For container environment variables, use explicit string values to avoid unintended boolean/integer coercion.
- **`&` and `*` are YAML tokens only in syntactic positions**, not arbitrary string-concatenation syntax. `image: "myapp:*tag"` is not an anchor reference; it is a literal string.
- **Never use YAML aliases as runtime parameters**. Anchors resolve at file-parse time, not dynamically while containers run.

For instance, to enable a block only during test mode, configure Compose profiles or multi-file overrides intentionally; writing `x-test: &test` in YAML does not toggle a test environment on or off.

## 7. Bounded Reuse: Lists, Mappings, YAML Scope, and Verification

### Aliases Cannot Cross File or YAML Document Boundaries

Anchors are **scoped to a single YAML document**. Suppose `compose.yaml` defines `x-base: &base`, while `compose.dev.yaml` writes:

```yaml
# compose.dev.yaml — ANTI-PATTERN: *base is undefined in this file
services:
  api:
    <<: *base
```

Even when running `docker compose -f compose.yaml -f compose.dev.yaml config`, the YAML parser processes each file separately, so an alias in `compose.dev.yaml` **cannot find `&base` from the other file**. An undefined-alias error is a YAML error and cannot be fixed by changing `-f` order while the file lacks its own anchor.

To share configuration across files, you can:

1. Place the anchor and all references inside the **same file**.
2. Put **explicit values** in the override file and rely on Compose's `-f` merge mechanism.
3. Use Compose features like `extends` or `include` when appropriate and supported by your CLI version, checking their path and resource rules.

Nor do YAML aliases create a "shared mutable runtime object." After parsing, Compose constructs per-service configuration models; changing `api` at runtime will never mutate `worker`'s labels just because both pointed to the same anchor.

### Multiple Mappings in `<<`

YAML allows merging multiple mappings via a sequence of aliases, for example:

```yaml
x-runtime: &runtime
  restart: "no"
  image: alpine:3.20

x-network: &network
  networks:
    - backend

services:
  api:
    <<: [*runtime, *network]
    command: ["sh", "-c", "sleep 3600"]

networks:
  backend: {}
```

This example has no overlapping keys between the two mappings, so its outcome is predictable. If multiple mappings declare `image` or `environment`, YAML merge priority rules across list items can surprise reviewers. For clarity, **avoid overlapping keys across an anchor list**; override explicitly on the service and verify with `docker compose config`.

### Do Not Turn Compose Files into Unreadable Template Systems

Some configurations shave off lines with dozens of aliases, making it hard to trace what each service actually receives. Practical guidelines:

- Create anchors for blocks that are **stable and meaningfully identical**, such as common labels or logging options.
- Name `x-*` and `&anchor` clearly after their intent, such as `x-default-healthcheck` and `&common_labels`, rather than `x-1` or `&a`.
- Keep fields determining **identity, access control, and exclusive resources** explicit on each service.
- For mappings needing per-key overrides, anchor the **sub-mapping** separately instead of only merging the whole service.
- Avoid deeply nested anchor hierarchies unless you verify the normalized output.

## 8. Distinguishing YAML `<<` from Multi-File Compose `-f` Merging

This is a major distinction to master when designing dev, integration, and CI configurations.

### YAML Merge in One File: Replaces Nested Mappings

Example:

```yaml
x-base: &base
  image: alpine:3.20
  environment:
    APP_ENV: integration
    LOG_LEVEL: info

services:
  api:
    <<: *base
    environment:
      LOG_LEVEL: debug
```

The YAML result for `api.environment` only contains `LOG_LEVEL`, because `<<` merges only at the `image`/`environment` key level. `APP_ENV` from the original nested mapping is overwritten.

### Compose Merge Across Files: Compose-Model Rules

Suppose base `compose.yaml` has:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      APP_ENV: integration
      LOG_LEVEL: info
```

`compose.dev.yaml` has:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Run:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

In the effective Compose model, `api` retains `APP_ENV=integration` and has `LOG_LEVEL=debug`, because **Compose merges `environment` mappings of the same service by key**. That is Compose's multi-file merge rule—**different** from the nested-mapping replacement of YAML `<<` in the previous example.

**These two files are a separate standalone example**, not the `compose.dev.yaml` from the Section 4 lab. To run these commands, create these exact two files in a separate directory.

Other Compose multi-file merge rules:

| Field Type | What to Know When Merging with `-f` |
| --- | --- |
| Scalars like `image`, `restart` | Later file's value can replace the earlier file's value for the same key. |
| Mappings like `environment`, `labels` | Keys can be merged; matching keys are decided by the later file. |
| Standard sequences | Elements can be appended under Compose rules, not replaced whole by default like YAML `<<`. |
| `ports`, `volumes`, and resource lists | Have unique-key/target identification rules; do not assume "being a list" always means append or replace. |
| `command`, `entrypoint`, `healthcheck.test` | Have special replacement semantics when overridden; two commands are not joined into one. |

Because of these rules, **never draw conclusions from a few lines of an override**. Always run `docker compose -f ... config` with the **exact file order** and environment sources used during deployment.

File order matters: later `-f` files can override values in earlier ones. With multiple files, relative paths are usually resolved from the **first Compose file's directory**, or the project directory set via `--project-directory`. Never move a lab relying on relative paths into CI with a different working directory without checking `config` output.

### `extends` and `include` Are Not Cross-File Aliases

Some projects need to reuse service definitions across files. Compose provides `extends` to inherit/merge a service and `include` to bring additional Compose models into a project depending on supported features/versions. They enable modularization, yet **do not turn YAML aliases into cross-file references**. They also carry specific rules for service names, networks, volumes, paths, and resource collisions. This lesson focuses on `x-*` and YAML anchors within one file; adopt `extends`/`include` only with a clear need, verifying CLI version and final effective configuration.

## 9. Real-World Patterns: Reducing Duplication Without Losing Isolation

### Scoping Shared Logging/Healthchecks Properly

Suppose two HTTP services both expose `/health` on **the same container port 8080** and both include `wget` in their images:

```yaml
x-http-health: &http_health
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1"]
  interval: 10s
  timeout: 3s
  retries: 5

services:
  api:
    image: example/api:1.0
    healthcheck: *http_health

  admin:
    image: example/admin:1.0
    healthcheck: *http_health
```

This is an **architectural pattern**, not a runnable lab without those images. It is only valid when both applications include `wget`, use the same endpoint/port, and share the same readiness semantics. If one service needs a different check, define it separately rather than sharing a wrong healthcheck that marks containers `unhealthy` or reports false health.

### Sharing Non-Sensitive Environment Variables Without Leaking Secrets

```yaml
x-common-environment: &common_environment
  LOG_FORMAT: json
  APP_ENV: integration

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common_environment
      DATABASE_HOST: db

  worker:
    image: example/worker:1.0
    environment:
      <<: *common_environment
      QUEUE_HOST: queue
```

Both receive `LOG_FORMAT` and `APP_ENV`; only `api` receives `DATABASE_HOST`, and only `worker` receives `QUEUE_HOST`. The `db` or `queue` resources must be declared/connected in a full stack; this snippet illustrates environment mapping rather than a complete deployable Compose file.

If the API needs a secret read from `/run/secrets/db_password`, grant the secret specifically to the API under `services.api.secrets` and declare it at top-level `secrets`, rather than storing passwords in `x-common-environment`. Likewise, worker config files must be granted per service rather than attached to every container just because they share a base anchor.

## 10. Common Errors and How to Isolate Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `found undefined alias` or similar parser error | Used `*base` before `&base`, typo in name, or referenced anchor from another file | Place anchors before aliases **in the same YAML document**; do not cross `-f` boundaries. |
| `mapping values are not allowed` or YAML parse error | Bad indentation, unescaped `:`/`#`/quotes | Fix YAML syntax and check `docker compose config --quiet`. |
| Service lacks fields from `x-base` | Defined extension field yet forgot `<<: *base` or placed alias at wrong level | Apply alias/merge in the target service mapping; inspect `config`. |
| `APP_ENV` lost when overriding `LOG_LEVEL` | YAML `<<` merges shallowly; `environment` mapping replaced whole | Anchor `environment` separately and put `<<: *common_env` inside the nested mapping. |
| Unusual nested structure in `networks` or `volumes` | Tried appending to list via `[*list, item]` | Write a flat list matching schema or use Compose merge. |
| Two services collide on same host port | Base anchor contains static `ports` | Assign distinct host ports per service or publish only from a reverse proxy. |
| Duplicate `container_name` | Anchor contains a static container name | Drop static name and let Compose manage container names. |
| Every service receives unneeded secrets | Copied `secrets` into shared base | Grant `secrets`/`configs` per service by need. |
| `worker` becomes `unhealthy` despite running normally | Reused API healthcheck that does not match worker | Separate healthchecks or write one suited to the worker. |
| Two services write to the same named volume | Reused `volumes` via alias without designing shared access | Separate volumes or enforce locking, permissions, and backups. |
| Changing `-f` order changes env vars | Compose merge favors later files, not YAML anchor precedence | Check file order and effective `config` output. |
| Works locally, fails in CI | Different interpolation sources, base paths, Compose version, or profiles | Record CLI/version/file set/input vars; run `config --quiet` and CI smoke tests. |
| Secrets appear in `docker compose config` | Passwords/tokens placed in env, extension fields, or interpolation sources | Do not log sensitive output; rotate leaked secrets; use secret stores and least privilege. |

Effective diagnostic sequence: **YAML parse → shallow alias/merge → Compose interpolation → multi-file Compose merge → `docker compose config` → container/runtime**. This reveals whether the bug lies in syntax, effective configuration, or application behavior, preventing you from deleting volumes or rebuilding images over a single wrong anchor.

## 11. Code Review and CI Checklist

Before accepting a Compose deduplication refactor, check:

- [ ] Keys starting with `x-` are extension fields; do not rely on them to configure services automatically without aliases/merges.
- [ ] Every `*alias` points to an `&anchor` declared in the **same YAML document**.
- [ ] You account for `<<` performing a **shallow mapping merge**, not a deep merge across the entire tree.
- [ ] For `environment` and `labels` needing per-key overrides, nested mappings are anchored separately and merged with `<<` inside them.
- [ ] `<<` is not used on sequences, nor are aliases combined into nested lists.
- [ ] Host ports, `container_name`, named volumes, and secrets are not blindly reused.
- [ ] Each service receives only the image, command, healthcheck, networks, volumes, configs, and secrets appropriate for its role.
- [ ] You inspected `docker compose config` output for the exact `-f` set, profiles, and environment variables.
- [ ] When using multiple files, you distinguish Compose merge from YAML merge, lock `-f` order, and check the relative-path base directory.
- [ ] Runtime smoke tests passed: services start, env/labels are right, healthchecks reflect readiness, and no unintended host ports are open.
- [ ] No secrets are printed or committed in extension fields or `config` output; `down --volumes` is never used to fix YAML mistakes.

For reproducible CI pipelines, a minimal sequence is:

```bash
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml config --services
docker compose -p anchors-lab -f compose.yaml up -d
docker compose -p anchors-lab -f compose.yaml ps
docker compose -p anchors-lab -f compose.yaml down
```

These commands fit the **Section 4 lab** when run in the directory containing `compose.yaml`. For real projects, substitute your stack's project name, files, and smoke tests; do not reuse `anchors-lab` where it could affect another project on the same Docker daemon.

## 12. Self-Check Questions

**Question 1:** You declare `x-common: &common`, yet no service references `*common`. Do services inherit the shared settings automatically? **No.** `x-*` stores extension data and does not copy content into service definitions on its own.

**Question 2:** `x-base` contains `environment.APP_ENV=integration` and `LOG_LEVEL=info`. Service `api` has `<<: *base` and also defines `environment: {LOG_LEVEL: debug}`. Does `APP_ENV` remain? **Not in that YAML merge.** The entire `environment` mapping was replaced; you must anchor the `environment` mapping separately to retain other keys.

**Question 3:** Can you define `&base` in `compose.yaml` and use `*base` in `compose.dev.yaml` when running `docker compose -f compose.yaml -f compose.dev.yaml`? **No.** Both files are parsed independently; YAML anchors cannot cross document/file boundaries.

**Question 4:** Two services share `ports: ["8080:80"]` via an alias. What can happen? **Host port bind conflict** on the same daemon. Only one container can typically bind a given IP/protocol/port tuple at a time; assign distinct ports or use a reverse proxy.

**Question 5:** Why does `docker compose -f base.yaml -f dev.yaml` keep `APP_ENV` when `dev.yaml` only changes `LOG_LEVEL`, whereas `<<: *base` inside one file drops `APP_ENV` when a service redeclares `environment`? **Because Compose multi-file merging merges mappings by key across files, whereas YAML `<<` merges only at the mapping level containing `<<`.**

**Question 6:** Do anchors automatically make secrets secure or guarantee valid healthchecks for every service? **No.** Anchors only reuse YAML syntax; secret permissions and readiness probes must still be designed per service.

**Conclusion:** Use `x-*` extension fields to store fragments, `&anchor`/`*alias` for references, and `<<` to merge **mappings at the right level**. The goal is not minimizing line count, but keeping effective configuration clear: genuinely shared parts are reused, per-service parts remain explicit, and every result is verified with `docker compose config` and runtime checks. When moving to multiple `-f` files, apply Compose's own merge rules rather than extrapolating from YAML anchors.
