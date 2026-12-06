# Using YAML Anchors, Aliases, and `x-*` Extension Fields to Reduce Duplication

## Objectives and Use Cases

In the **Compose YAML Structure** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we declare `services`, `networks`, `volumes`, environment variables, healthchecks, and multi-container dependencies. When a stack has multiple services sharing the same image, restart policy, environment variables, or logging configuration, copying identical YAML blocks easily introduces bugs: updating one service while forgetting the others.

Compose supports YAML's reuse features and **extension fields** to reduce duplication within **the same Compose file**. This lesson focuses on four constructs:

- `&name`: declares an **anchor** (naming a YAML value or block).
- `*name`: uses an **alias** to reference the anchored value.
- `<<: *name`: **merge mapping**, inserting key–value pairs from a shared mapping into the current mapping.
- `x-...`: **extension field**, a place to store auxiliary configuration accepted by Compose without directly serving as service configuration.

After this lesson, you will know how to write shared configuration once, add or override only what each service needs, inspect the YAML after Compose processes it, and recognize situations where anchor usage causes confusion.

## 1. Distinguishing Anchors, Aliases, Merges, and Extensions

| Element | Syntax | Purpose | Processed by? |
| --- | --- | --- | --- |
| Anchor | `&common` | Names a YAML node | YAML parser |
| Alias | `*common` | Reuses a named node | YAML parser |
| Merge key | `<<: *common` | Merges keys from one **mapping** into another mapping | YAML parser with merge support |
| Extension field | `x-common:` | Holds shared configuration in a valid position without creating resources | Compose |
| Service | `services.web:` | Defines a container/service to run | Compose |

Shortest example:

~~~yaml
x-common-env: &common-env
  APP_ENV: development
  LOG_LEVEL: info

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      APP_ROLE: web

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      APP_ROLE: worker
~~~

Here, `x-common-env` holds the shared environment mapping. `&common-env` names that mapping. Each service uses `<<: *common-env` to inherit `APP_ENV` and `LOG_LEVEL`, then adds its own `APP_ROLE`. After merge processing, the result is semantically equivalent to:

~~~yaml
services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ENV: development
      LOG_LEVEL: info
      APP_ROLE: web

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ENV: development
      LOG_LEVEL: info
      APP_ROLE: worker
~~~

The first example is cleaner when there are many services or shared fields. `x-common-env` **is not a service**, creates no containers, and does not automatically inject variables into any container; only services that explicitly reference `*common-env` receive these values.

## 2. Anchor `&` and Alias `*`: Reusing Values Verbatim

An anchor is attached to **the value following** the `&` symbol; an alias `*name` references that value again.

~~~yaml
x-app-image: &app-image "python:3.12-alpine"

services:
  web:
    image: *app-image
    command: ["python", "-m", "http.server", "8080"]

  worker:
    image: *app-image
    command: ["python", "-c", "print('worker started')"]
~~~

Both services use the same image string, so bumping the image version only requires editing one place. Similarly, an alias can reuse an entire mapping or sequence:

~~~yaml
x-common-dns: &common-dns
  - 1.1.1.1
  - 8.8.8.8

services:
  diagnostic:
    image: alpine:3.21
    command: ["sleep", "3600"]
    dns: *common-dns
~~~

In the DNS example, `*common-dns` substitutes the **entire** list on the `dns` field; this is a **whole-sequence reference**, not an operation that appends items.

Important rules:

1. The anchor name immediately follows `&`, and the alias name immediately follows `*`: `&env`, `*env`.
2. An anchor must be **defined before an alias uses it** within the same YAML document.
3. Anchors and aliases are YAML features, not variables accessible to processes inside containers.
4. Anchor names are scoped only to the YAML document being parsed; you cannot directly reference an anchor from another Compose file.
5. Compose resolves anchors/aliases **before environment variable interpolation**. Do not use `${VAR_NAME}` to dynamically construct anchor or alias **names**; environment variables can still appear inside ordinary YAML values.

## 3. Merge `<<`: Inheriting Defaults and Overriding per Service

When you need to inherit several properties while adding service-specific properties, use the `<<` merge key.

~~~yaml
x-common-service: &common-service
  image: python:3.12-alpine
  restart: unless-stopped
  init: true

services:
  web:
    <<: *common-service
    command: ["python", "-m", "http.server", "8080"]
    ports:
      - "8080:8080"

  worker:
    <<: *common-service
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    restart: "no"
~~~

After merging:

- `web` receives `image`, `restart: unless-stopped`, and `init: true`, plus `command` and `ports`.
- `worker` also receives `image` and `init`, yet **overrides** `restart` to `"no"`.
- `<<` operates on **keys at the same level** of the mapping. Keys declared directly on the service take precedence over identically named keys from the anchor.

### No Automatic Deep Merge for Nested Mappings

This is a common pitfall when putting `environment`, `healthcheck`, `labels`, or `depends_on` inside a shared block.

~~~yaml
x-defaults: &defaults
  image: alpine:3.21
  environment:
    APP_ENV: development
    LOG_LEVEL: info

services:
  worker:
    <<: *defaults
    command: ["sleep", "3600"]
    environment:
      APP_ROLE: worker
~~~

**Result:** `worker.environment` only contains `APP_ROLE: worker`; `APP_ENV` and `LOG_LEVEL` **are not preserved**. Because merging at the service level sees the `environment` key declared on the service and replaces the **entire mapping value** brought in from `x-defaults`.

The right way when you want to **add a variable while keeping shared variables** is to place a separate anchor at the `environment` mapping level and merge right at that level:

~~~yaml
x-env: &env
  APP_ENV: development
  LOG_LEVEL: info

x-defaults: &defaults
  image: alpine:3.21
  restart: unless-stopped

services:
  worker:
    <<: *defaults
    command: ["sleep", "3600"]
    environment:
      <<: *env
      APP_ROLE: worker
~~~

The final environment contains `APP_ENV`, `LOG_LEVEL`, and `APP_ROLE`. This is **explicit merging at each level**, not automatic deep merging.

### Overriding a Key in a Merged Mapping

~~~yaml
x-env: &env
  LOG_LEVEL: info
  APP_ENV: development

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *env
      LOG_LEVEL: debug
~~~

`web` receives `APP_ENV: development` and `LOG_LEVEL: debug`. Placing the key override directly under `environment` helps readers spot the service's exception immediately.

### Merging from Multiple Mappings

Compose accepts merging from multiple sources:

~~~yaml
x-env-base: &env-base
  APP_ENV: development

x-env-observability: &env-observability
  LOG_LEVEL: info
  METRICS_ENABLED: "true"

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: [*env-base, *env-observability]
      APP_ROLE: web
~~~

Design source mappings with **non-overlapping keys** for readability. When keys overlap, YAML merge order follows specific precedence rules; keys declared directly on the service always have the highest priority. For complex configurations, inspect `docker compose config` output to confirm the effective values.

## 4. Limitation: Merge Applies Only to Mappings, Not List Concatenation

YAML has two primary collection types:

- **Mapping:** `KEY: value` pairs, e.g., `environment: { LOG_LEVEL: info }`.
- **Sequence:** `-`-prefixed lists, e.g., `ports: ["8080:80"]`.

**`<<` only merges mappings.** You cannot use `<<` to automatically append elements to `ports`, `volumes`, `command`, `dns`, or other lists.

Invalid attempt at concatenating lists:

~~~yaml
x-common-ports: &common-ports
  - "8080:80"

services:
  web:
    image: nginx:alpine
    ports:
      <<: *common-ports  # Wrong: ports must be a sequence, << does not merge lists
      - "8443:443"
~~~

Even though you can use an alias to **substitute an entire list**:

~~~yaml
x-common-dns: &common-dns
  - 1.1.1.1
  - 8.8.8.8

services:
  web:
    image: nginx:alpine
    dns: *common-dns
~~~

you still cannot write `dns: [*common-dns, 9.9.9.9]` to flatten lists automatically: the alias sits inside another sequence, resulting in a **nested sequence**, which is not the type `dns` expects.

Depending on your requirements, declare each list explicitly on the service or use Compose's **multi-file merge** mechanism (e.g., `-f compose.yaml -f compose.dev.yaml`). Multi-file merging follows Compose's own rules, which are **completely different** from the YAML merge key `<<`.

**Special note on `environment`:** this field accepts both mapping form (`FOO: bar`) and list form (`- FOO=bar`). To use `<<` for inheriting individual variables, choose the **mapping form**, not the list form.

## 5. `x-*` Extension Fields: Where Reusable Configuration Fragments Live

In Compose, unrecognized keys normally trigger configuration validation errors. Keys prefixed with **`x-`** are permitted as extension fields at the top level or at supported positions in the Compose structure. Compose **ignores these fields themselves** when interpreting application configuration.

~~~yaml
x-team-owner: platform-team
x-app-defaults: &app-defaults
  restart: unless-stopped
  init: true

services:
  web:
    <<: *app-defaults
    image: nginx:alpine
    x-documentation: "Serves dev UI"
~~~

In this example:

- `x-team-owner` and `x-documentation` are arbitrary metadata that do not alter container behavior on their own.
- `x-app-defaults` holds a shared mapping. Because `web` **explicitly** pulls in `*app-defaults` via `<<`, `restart` and `init` become real properties of `web`.
- If `x-app-defaults` is declared without **any service referencing it**, the restart policy is not automatically applied to any service.

Helpful naming conventions include `x-app-env`, `x-common-service`, `x-logging`, and `x-healthcheck-redis`. These are names chosen by your team, **not Compose configuration keys with built-in behavior**.

Extension fields can hold metadata for external tools, though you should check that tool's documentation before relying on them. In plain Docker Compose, `x-*` is not a substitute declaration site for `secrets`, `volumes`, or `networks`.

## 6. Full Lab: `web`, `worker`, and `cache` Sharing Configuration

The goal of this lab is to run a **3-service** stack with Compose's default internal network, a named volume, environment variables, and a healthcheck:

- `web` runs a test HTTP server using Python.
- `worker` runs a background process and prints information from environment variables.
- `cache` runs Redis with a healthcheck and stores data in a named volume.

`web` and `worker` share the image, restart policy, and `depends_on`, while having separate `command`, `APP_ROLE`, and `LOG_LEVEL` settings. No Dockerfile or external application code is needed outside the Compose file.

### Step 1: Create `compose.yaml`

~~~yaml
name: compose-anchor-lab

# Shared environment variable mapping.
x-app-env: &app-env
  APP_ENV: development
  CACHE_HOST: cache
  LOG_LEVEL: info

# Properties shared by web and worker.
x-app-defaults: &app-defaults
  image: python:3.12-alpine
  restart: unless-stopped
  depends_on:
    cache:
      condition: service_healthy

# Healthcheck configuration fragment.
x-redis-health: &redis-health
  test: ["CMD", "redis-cli", "ping"]
  interval: 5s
  timeout: 3s
  retries: 5

services:
  web:
    <<: *app-defaults
    command: ["python", "-m", "http.server", "8080", "--directory", "/tmp"]
    environment:
      <<: *app-env
      APP_ROLE: web
      LOG_LEVEL: debug
    ports:
      - "8088:8080"

  worker:
    <<: *app-defaults
    command:
      - python
      - "-u"
      - "-c"
      - "import os,time; print('worker ready, cache=' + os.getenv('CACHE_HOST','?')); time.sleep(3600)"
    environment:
      <<: *app-env
      APP_ROLE: worker

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck: *redis-health

volumes:
  cache_data:
~~~

In the YAML above, the `x-*` fragments appear **before** `services:` so that anchors are defined before they are used. This does not mean extensions must always go at the top of a file, but this layout is easy to read and avoids undefined-anchor errors.

### Step 2: Validate and Inspect the Expanded Result

Ensure Docker Engine is running and Compose is available:

~~~bash
docker compose version
docker compose config --quiet
docker compose config
docker compose config --services
~~~

`config --quiet` validates the configuration, while `config` prints the configuration parsed and normalized by Compose. Look for:

| Service | Values to verify in the parsed configuration |
| --- | --- |
| `web` | `image: python:3.12-alpine`, `restart: unless-stopped`, `CACHE_HOST: cache`, `APP_ROLE: web`, `LOG_LEVEL: debug` |
| `worker` | Same image and restart policy, `APP_ROLE: worker`, `LOG_LEVEL: info` |
| `cache` | Redis image, `healthcheck.test` using `redis-cli ping`, volume `cache_data` |

`config --services` lists **three services: `web`, `worker`, `cache`**. There are no services named `x-app-env` or `x-app-defaults`, because those keys are purely extension fields.

**Validation limits:** `docker compose config` validates structure and variable interpolation, yet does not verify whether host ports are free, images can be pulled, or applications run cleanly. With sensitive data, never paste `config` output publicly because it may include interpolated environment values.

### Step 3: Start and Observe

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 worker
docker compose exec web printenv LOG_LEVEL
docker compose exec web printenv APP_ROLE
docker compose exec worker printenv LOG_LEVEL
docker compose exec worker printenv CACHE_HOST
docker compose exec cache redis-cli PING
~~~

Expected results:

- `worker` logs include a line starting with `worker ready, cache=cache`.
- `web` has `LOG_LEVEL=debug` and `APP_ROLE=web`.
- `worker` has `LOG_LEVEL=info` and `CACHE_HOST=cache`.
- Redis responds `PONG`, after which Compose starts `web` and `worker` once `cache` reaches the healthy state per `depends_on`.

In a browser, `http://localhost:8088` may display an empty directory listing served by Python's HTTP server from `/tmp`. Port 8088 must be free; if already in use, change the left side of `"8088:8080"` to an available port.

**Example scope:** `CACHE_HOST=cache` is the hostname configured on the Compose network; `worker` in this lab only prints that variable and does not yet include code to connect to or read/write Redis. Redis's healthcheck proves Redis responds to `PING`, not that an application successfully performs business operations against the cache.

### Step 4: Try Overriding a Variable to See Merge Behavior

Edit service `worker`:

~~~yaml
environment:
  <<: *app-env
  APP_ROLE: worker
  LOG_LEVEL: warning
~~~

Run:

~~~bash
docker compose config
docker compose up -d
docker compose exec worker printenv LOG_LEVEL
docker compose exec web printenv LOG_LEVEL
~~~

The expected result is `worker` receives `warning` while `web` keeps `debug`. Other variables are still inherited from the shared anchor. When configuration changes, `docker compose up -d` recreates the necessary container to apply the update; `docker compose start` does not replace this step.

### Step 5: Clean Up Lab Resources

~~~bash
docker compose down
~~~

`down` removes the project's containers and networks while preserving the named volume `cache_data`. Only if you are **sure you no longer need the experimental data**, run:

~~~bash
docker compose down -v
~~~

`-v` also deletes named volumes managed by the project. Depending on container state, the second command may have nothing left to remove besides the volume; for real stacks, confirm the project and data before running it.

## 7. Three Common Error Scenarios

### Scenario A: Alias Used Before Anchor

~~~yaml
services:
  web:
    image: *app-image

x-app-image: &app-image "nginx:alpine"
~~~

The YAML parser will report an undefined alias. Place `x-app-image` **before** `services`, or define the anchor at a position that precedes the alias.

### Scenario B: Overwriting a Nested Mapping Drops Shared Config

~~~yaml
x-service: &service
  environment:
    APP_ENV: development
    LOG_LEVEL: info

services:
  worker:
    <<: *service
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ROLE: worker
~~~

`worker` **loses** `APP_ENV` and `LOG_LEVEL`. Define a separate anchor for `environment` and merge with `<<: *env` **inside** `environment`, as shown in section 3.

### Scenario C: Trying to Use an Anchor Across Two Compose Files

Suppose `compose.yaml` declares:

~~~yaml
x-app-common: &app-common
  restart: unless-stopped
~~~

You **cannot** write in `compose.dev.yaml`:

~~~yaml
services:
  web:
    <<: *app-common  # Alias does not exist in this YAML document
~~~

Even when running `docker compose -f compose.yaml -f compose.dev.yaml config`, Compose still parses each file's YAML individually, so an anchor from one file does not exist inside the other. To reuse configuration **across multiple files**, look into `-f` for merging Compose models or `extends`/`include` depending on your use case. **Do not conflate** YAML mapping merge (`<<`) with Compose multi-file merging.

## 8. Checklist When Designing Reusable Configurations

| What to check | How to handle it |
| --- | --- |
| Which blocks truly repeat? | Put only identical, stable properties into `x-* &anchor`. |
| Is the shared block a mapping or a sequence? | Use `<<` for mappings; use a whole-node alias for sequences. |
| Does a service override `environment`, `healthcheck`, or `labels`? | Remember parent-level YAML merge replaces the whole key; to add child keys, merge inside the child mapping. |
| Are anchors placed before aliases? | Put shared fragments at the top of the file or before where they are used. |
| Are aliases referenced from another file? | Do not reference across files; use appropriate Compose multi-file mechanisms. |
| Are extensions mistaken for active config? | `x-*` has no effect unless referenced by a valid Compose field. |
| Are there `${VAR}` values inside shared blocks? | Interpolation still runs on values; check variables before `up`. |
| Is `x-*` used to store real passwords? | No; `x-*` is not encrypted and is not a secret store. Prefer `secrets` and proper secret management. |
| Are too many alias layers hurting readability? | Keep fragments small, name them clearly, comment where needed, and verify with `docker compose config`. |

A few extra YAML reminders:

- In mapping-form environment variables, values such as `true`, `false`, `yes`, and `no` should be quoted when meant as **strings**, e.g., `FEATURE_ENABLED: "true"`.
- `${VAR}` values can interpolate from the shell environment or `.env` per Compose rules, though `.env` is not automatically equivalent to a service's `environment:` field.
- YAML reuse only manages **static configuration**; it does not replace checking images, networks, dependencies, and healthchecks when the stack actually runs.

## 9. Self-Check

**Question 1:** What is the role of `x-app-defaults`?  
**Answer:** It is an extension field holding a configuration fragment; by itself it creates no containers. When a service uses `<<: *app-defaults`, the keys from the shared mapping are applied to that service.

**Question 2:** How do `&base`, `*base`, and `<<: *base` differ?  
**Answer:** `&base` defines a name, `*base` reuses the entire value as-is, and `<<: *base` merges keys from a mapping into the current mapping.

**Question 3:** A service inherits default `environment` from a service anchor, yet declares its own `environment`. Are the inherited variables kept automatically?  
**Answer:** No. That overwrites the entire `environment` key; you must merge separately inside the `environment` mapping to retain the shared keys.

**Question 4:** Can `<<` concatenate two `ports` lists?  
**Answer:** No. The YAML merge key only works on mappings; an alias can only reuse an **entire** sequence.

**Question 5:** Can `*common` in `compose.dev.yaml` point to `&common` declared in `compose.yaml`?  
**Answer:** No. Anchors/aliases are scoped to a single YAML document; to share across files, use Compose's file merging or inheritance features.

## References

- Docker Docs — [Fragments: YAML anchors and aliases](https://docs.docker.com/reference/compose-file/fragments/): `&`, `*`, merge keys, and interpolation order.
- Docker Docs — [Extensions `x-*`](https://docs.docker.com/reference/compose-file/extension/): storing shared configuration, combining anchors with extensions.
- Docker Docs — [Compose file reference](https://docs.docker.com/reference/compose-file/): structure of `services`, `volumes`, `networks`, `secrets`, and properties.
- Docker Docs — [Merge Compose files](https://docs.docker.com/reference/compose-file/merge/): **multi-file** merging mechanism, separate from YAML merge keys.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): `-f`, `extends`, and `include` as needed.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): verifying configuration after Compose parses it.
