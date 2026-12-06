# Detecting Unexpectedly Retained Ports, Volumes, or Environment Variables

In the **Configuration Merging and Reuse** chapter, a subtle Docker Compose pitfall is creating an override file to switch from development to testing or deployment, only to find **old published ports, development bind mounts, or stale environment variables still present in the final configuration**. This happens because Docker Compose does not simply replace an earlier service wholesale with a same-named service in a later file. Instead, it **merges configuration models according to field-specific rules**.

For example, the base file declares `ports: ["127.0.0.1:8080:8000"]`, and the production file adds `ports: ["127.0.0.1:8088:8000"]`. Many people expect port `8088` to replace `8080`. Because Compose treats these as **two distinct port mappings by identity key**, both can be retained. Similarly, if the base file mounts `./dev-notes:/opt/dev-notes:ro` and the override mentions only `app_data:/data`, the dev bind mount does not vanish. A `TRACE_ENABLED=true` variable in the base file also persists unless explicitly overridden or reset.

This lesson guides you through reading the **actual merged result** with `docker compose -f ... -f ... config`, understanding merge rules for `ports`, `volumes`, and `environment`, spotting unexpected inheritance, and resolving issues via overrides/`!reset`/`!override` suited to your Compose version. The lab uses a **Python API, PostgreSQL, internal network, secret file, named volume, and healthchecks** to mirror reproducible multi-container stack operations.

## 1. The Later File Does Not Replace the Earlier File Wholesale

Command example:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Compose sequentially parses the listed files and builds **one merged project model**. General rules, subject to field-specific exceptions:

- **Mappings** (keyed objects): usually **merged by key**. Keys absent from the later file retain earlier values; matching keys follow the corresponding replacement/merge rules.
- **Scalars/single values**: when redeclared in a later file, the new value typically overrides the previous one.
- **Sequences/lists**: many lists **append or merge by unique key**, rather than replacing the entire list automatically.
- **Fields with special rules**: `ports` and `volumes` use identity keys for merging; `command`, `entrypoint`, and `healthcheck.test` follow special replacement rules.
- **Omitted fields** in an override are not deleted from the existing model.

Diagram:

~~~mermaid
flowchart TD
    A["compose.yaml (base)<br/>ports 8080, bind dev-notes,<br/>TRACE_ENABLED=true"]
    B["compose.prod.yaml (override)<br/>ports 8088, volume /data,<br/>APP_MODE=production"]
    A --> M["Compose merges per field rules"]
    B --> M
    M --> C["Final model<br/>ports 8080 + 8088,<br/>dev-notes bind remains,<br/>TRACE_ENABLED remains"]
    C --> V["docker compose ... config"]
    V --> Q{"Any unexpected resources?"}
    Q -->|"Yes"| F["Edit files, use reset/override,<br/>or split stacks by scope"]
    Q -->|"No"| U["Only then consider up/deploy"]
~~~

**Risk-control rule:** evaluate the **merged model**, never guessing from the last file alone. A "minimal" override does not mean deployment has shed all development leftovers.

### Rules Table to Know

| Setting | Notable Merge Behavior | Risk If Misunderstood |
| --- | --- | --- |
| `environment` | Mappings merge by **variable name**; old keys remain unless overridden/reset | Debug variables, old endpoints, or feature flags stay enabled. |
| `ports` | Uses unique key `(ip, target, published, protocol)`; mappings with different keys are kept alongside | Publishes both old and new ports, including dev-only ports. |
| Service `volumes` | Deduplicates by **container destination path (`target`)** | Mounts at different targets remain, leaking dev host data into prod. |
| `labels` | Merges key-value pairs; old keys can stay | Debug, routing, or monitoring labels stay attached. |
| Service `networks` | Merges resource/network attachments per rules | Service stays connected to networks no longer intended. |
| `command`, `entrypoint` | Follow special replacement rules rather than ordinary list merging | Easy to confuse with `ports`, which uses unique keys. |
| `configs` and `secrets` | Service grants can merge by target | Old config/secret files stay mounted unless explicitly removed. |

This table builds intuition, but **the final authority is the merged Compose model output by the CLI you run**. Especially with newer flags or multi-layer files, run `config` to verify.

## 2. `-f` Order and Scope of Merging

When running:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.local.yaml config
~~~

the first file is the base; later files sequentially add to or override it per Compose rules. Swapping order can change the outcome:

~~~bash
docker compose -f compose.prod.yaml -f compose.yaml config
~~~

Never flip order arbitrarily, because scalar fields like `environment.APP_MODE` can end up with unintended values, and lists can combine unexpectedly.

File selection patterns:

| Invocation | Meaning |
| --- | --- |
| `docker compose config` | Uses files auto-discovered/selected in the current context. |
| `docker compose -f compose.yaml -f compose.dev.yaml config` | Merges both files in exact order. |
| `docker compose -f compose.yaml -f compose.prod.yaml up -d` | Applies the **merged model**, not `prod` alone. |
| `docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config` | Adds a cleanup/pinning layer for fields needing full replacement. |
| `COMPOSE_FILE=...` | Selects Compose files via CLI control variable; verify source and order. |

**Command consistency:** if you validated with `-f compose.yaml -f compose.prod.yaml config`, use **that exact file set and order** for `up`, `down`, `ps`, and `logs`. Running `docker compose up` without `-f` may pick a completely different file set than what you just checked.

### Variable Interpolation and Paths Can Mislead

- Interpolation such as `${APP_PORT:-8080}` runs **per file before merging**, not as a single templating pass after all files merge.
- Interpolation sources can be shell, `.env`, or `--env-file`; container runtime environment is still governed by service `environment`/`env_file`.
- When merging via `-f`, relative paths in configurations normally resolve against the **first base Compose file** (or specified project directory), not each override file's directory. Thus, an override in a subdirectory can mount the wrong source.
- Merging files does not automatically push `.env` variables into every container.

A common test mistake: running `config` on a laptop with `APP_MODE=staging` in the shell while CI uses a different variable. Always validate using the **exact interpolation sources and project directory of the target environment**.

## 3. `ports` Rule: New Ports May Only Be *Added*, Not Replace Old Ones

Suppose base has:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
~~~

After merging, the model can hold both mappings:

~~~yaml
services:
  api:
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This is an **illustrative normalized excerpt**; exact presentation and ordering vary by CLI version. Both reach container port `8000`, yet `published` differs, so they **do not share the same unique key**.

The uniqueness comparison tuple for ports is:

~~~text
(host_ip, container_target, published_host_port, protocol)
~~~

In the Compose Specification, these fields are called `ip`, `target`, `published`, and `protocol`. Changing any part of this key means you cannot assume the later entry replaces the earlier one.

### Risk When Moving from Local to Broader Networks

If base has:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

and the override has:

~~~yaml
ports:
  - "0.0.0.0:8088:8000"
~~~

the result can expose **two published bindings**: host loopback on `8080` and all applicable IPv4 interfaces on `8088`. Adding the second mapping does not remove the first. When endpoints serve sensitive data, this expands exposure unexpectedly.

**Do not confuse `ports` with container-to-container networking.** Services on the same network call `api:8000`; published ports are for the host or external clients. If DB serves only the API, DB normally needs no `ports` at all. Adding port mappings to "fix" `localhost` connection errors between two containers solves the wrong problem.

### Commands to Check Final Ports

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Once started in a test environment, verify further:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml port api 8000
~~~

When a container port is published via **multiple** mappings, `docker compose port` may print only one binding depending on flags/version. Therefore, **never rely solely on `port` to conclude a second mapping is absent**; inspect full `config`, `ps`, and if needed `docker inspect` (`NetworkSettings.Ports`/`HostConfig.PortBindings`).

## 4. `volumes` Rule: Mount Target Matters More Than Source Name

For entries in `services.<service>.volumes`, Compose uses the **container destination mount path** as the unique key during merging.

### Case A — Different `target`: Both Mounts Remain

Base file:

~~~yaml
services:
  api:
    volumes:
      - "./dev-notes:/opt/dev-notes:ro"
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - "app_data:/data"
~~~

The two targets differ (`/opt/dev-notes` and `/data`), so after merging, **both the `dev-notes` bind mount and the `app_data` named volume** remain. Omitting the old bind mount in the override **does not delete it**.

This is particularly risky if the mount source holds dev-only configs/credentials or if CI deploys onto a host lacking `dev-notes`, causing bad mounts or auto-created directories depending on syntax/implementation.

### Case B — Same `target`: Later Entry Can Replace Earlier Entry

Base file:

~~~yaml
services:
  api:
    volumes:
      - "app_data:/data"
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - "./test-data:/data"
~~~

Both share target `/data`. Compose reconciles them by target; the later entry can replace the earlier mount at that target instead of attaching both to the same path. **Important consequence:** the service can switch from a persistent named volume to a host bind mount, changing visible data and write permissions.

If an override needs to replace the entire mount list, **changing just one target is not enough** when mounts at other targets still exist.

### Mount Types Easily Misunderstood

| Mount | Role | Risk If Left Over After Merge |
| --- | --- | --- |
| `app_data:/data` | Named volume holding data | Service may reuse an unintended old volume. |
| `./dev-notes:/opt/dev-notes:ro` | Bind mount of host files into container | Dev files/host paths leak into another environment. |
| `./src:/app:rw` | Source code hot-reload | Host source overwrites built image contents. |
| `./secrets:/run/secrets:ro` | Binds a sensitive directory | Risks granting broader read access than needed. |
| `type: tmpfs, target: /tmp` | Ephemeral container-lifecycle storage | Not persistent; not equivalent to a named volume. |

Neither `VOLUME` in a Dockerfile nor existing image contents at that path fixes picking the wrong source: mounts shadow image contents. When databases are involved, **never run `down --volumes`** to "clean up" a merge mistake—it can destroy data that must be retained.

## 5. `environment` Rule: Variables Omitted from Override Remain Inherited

Base file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "debug"
      TRACE_ENABLED: "true"
      LEGACY_ENDPOINT: "http://legacy.internal.invalid:9090"
~~~

Override file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "warn"
~~~

Typical result:

~~~yaml
environment:
  APP_MODE: production
  LOG_LEVEL: warn
  TRACE_ENABLED: "true"
  LEGACY_ENDPOINT: http://legacy.internal.invalid:9090
~~~

Only `APP_MODE` and `LOG_LEVEL` were overridden. **`TRACE_ENABLED` and `LEGACY_ENDPOINT` remain**. Leaving old keys out of the override is not a deletion. This creates major operational risks: verbose logging, staging endpoints, debug flags, or wrong integration configs can keep reaching containers.

### Do Not Confuse Runtime `environment` with Interpolation Variables

These are two separate mechanisms:

~~~dotenv
# Compose CLI .env
APP_MODE=local
~~~

~~~yaml
# compose.yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Here, `.env` provides the value to interpolate `environment.APP_MODE`. A later file can override `APP_MODE` to `production`. Still, **a variable listed only in `.env`, without being referenced or passed via `env_file`, does not enter the container automatically**.

Setting `environment: {}` in an override **does not erase all environment variables from earlier files**. To remove them, use explicit reset/override mechanisms or structure files so dev settings stay out of the base layer.

### Be Careful with `null` and Empty Strings

Do not treat these three as equivalent:

~~~yaml
environment:
  LEGACY_ENDPOINT: ""
~~~

~~~yaml
environment:
  LEGACY_ENDPOINT:
~~~

~~~yaml
environment:
  LEGACY_ENDPOINT: !reset null
~~~

- `""` is an **empty string**, which is still passed to the process.
- `null` or a valueless key has variable resolution/removal semantics that depend on source and host environment; do not rely on it as a universal "delete inherited config" command.
- `!reset null` is **Compose's custom YAML tag** to reset/remove the inherited key under merge rules on supported versions.

Inspect `docker compose ... config` and container environments after `up` directly, rather than guessing from YAML diffs.

## 6. Lab: Intentionally Triggering Retained Settings and Detecting Them Before `up`

Lab features:

- `api` runs a Python HTTP server with a healthcheck, network, and named volume `app_data`.
- `db` runs PostgreSQL on the `backend` network with a secret file for its password and named volume `db_data`.
- `compose.yaml` contains base settings including local port `8080`, a **dev-only bind mount**, and `TRACE_ENABLED` / `LEGACY_ENDPOINT`.
- `compose.prod.yaml` tries to switch to port `8088` and `APP_MODE=production`, yet **intentionally fails to clear** the old bind mount, port, and variables.
- `compose.clean.yaml` demonstrates how to fix this on Compose versions supporting `!reset`/`!override`.

**This lab deliberately embeds undesirable settings for observation.** All published ports in the main exercises bind `127.0.0.1` only, avoiding LAN/Internet exposure. Never use the lab's "prod" file as a real deployment template without checking the merged result.

### 6.1. Layout

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.prod.yaml
├── compose.clean.yaml
├── .env
├── dev-notes/
│   └── README.txt
└── secrets/
    └── db_password.txt
~~~

Create `dev-notes/README.txt` with a non-sensitive line such as:

~~~text
This is a development-only bind mount.
~~~

Create `secrets/db_password.txt` with a **strong lab-only test password** on one line. Never commit secret files, print secret contents into logs, or share them in terminals; add `secrets/` to `.gitignore`. If the file is missing, Compose fails when creating `db`—an environment setup error distinct from a merge bug.

`.env`:

~~~dotenv
APP_MODE=development
~~~

**Note:** `APP_MODE` here serves strictly as an interpolation source. The API container receives `APP_MODE` because `compose.yaml` declares it under `environment`.

### 6.2. Base File `compose.yaml`

~~~yaml
name: compose-merge-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /data
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "debug"
      TRACE_ENABLED: "true"
      LEGACY_ENDPOINT: "http://legacy.internal.invalid:9090"
      DB_HOST: "db"
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - app_data:/data
      - ./dev-notes:/opt/dev-notes:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  app_data: {}
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Component roles:**

| Component | Purpose |
| --- | --- |
| `db` | Illustrates a dependent service with a secret, healthcheck, and persistent data. |
| `api` | Service under inspection for `ports`, `volumes`, and `environment` merging. |
| `app_data:/data` | Named volume served by the HTTP server; no pre-existing files needed. |
| `./dev-notes:/opt/dev-notes:ro` | Dev bind mount intentionally placed in base to observe retention. |
| `127.0.0.1:8080:8000` | Dev host port; not auto-removed if an override adds another host port. |
| `TRACE_ENABLED` and `LEGACY_ENDPOINT` | Old dev variables; unused by Python `http.server` yet retained in container env. |
| `DB_HOST=db` | Service hostname on `backend` network; Python `http.server` does not query DB with it either. |

**Important:** Python `http.server` does not read `LOG_LEVEL`, `TRACE_ENABLED`, or `DB_HOST` by default; those variables prove **environment injection into the container**. Real applications/frameworks actively read such variables. This lab isolates Compose merge behavior from database business logic.

### 6.3. Override File `compose.prod.yaml`

~~~yaml
services:
  api:
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "warn"
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - app_data:/data
~~~

The override **omits** `TRACE_ENABLED`, `LEGACY_ENDPOINT`, and the `/opt/dev-notes` bind mount. That sets up three deliberate misconceptions:

1. "Prod only keeps port `8088`." — False unless `8080` is cleared under merge rules.
2. "Prod only mounts the named volume at `/data`." — False because `/opt/dev-notes` has a different target.
3. "Prod only has `APP_MODE` and `LOG_LEVEL`." — False because `environment` merges by key.

Do not run `up` immediately: first **predict and inspect the final model**.

## 7. Inspecting Merged Config and Catching Retained Resources

From the lab directory:

~~~bash
docker compose version
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

`config` output will resemble this excerpt (Compose may sort/normalize differently by version):

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      DB_HOST: db
      LEGACY_ENDPOINT: http://legacy.internal.invalid:9090
      LOG_LEVEL: warn
      TRACE_ENABLED: "true"
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: bind
        source: /absolute/path/to/dev-notes
        target: /opt/dev-notes
        read_only: true
~~~

This is an **illustrative excerpt**, not an exact line-by-line match. Actual volume names may carry project prefixes, bind sources expand to absolute paths, and element ordering can vary. **What matters is verifying whether the three unwanted items remain**: `8080`, `/opt/dev-notes`, and `TRACE_ENABLED`/`LEGACY_ENDPOINT`.

### Pre-Deployment Checklist

| Question | Check on Merged Model | What If Wrong? |
| --- | --- | --- |
| Are any unintended ports present? | Inspect **all** `services.api.ports` | Do not `up`; reset/override the list first. |
| Do ports bind the right host IP? | Check `host_ip` and `published` | Avoid accidentally exposing on `0.0.0.0` or the wrong interface. |
| Are dev bind mounts present? | Inspect **all** `services.api.volumes`, each `target` and `source` | Remove disallowed mounts from the final model. |
| Are old debug/endpoint variables present? | Inspect **all** `services.api.environment` | Remove explicitly or keep the base minimal. |
| Which configs/secrets are mounted? | Check `configs`/`secrets` and per-service grants | Grant only needed files; do not share broadly by default. |
| Did the DB volume change? | Check `services.db.volumes` and volume name | Prevent unintended re-initialization or data loss. |
| Do YAML files use the right variable sources? | Run `config` with the target environment's shell/`--env-file` | Avoid discrepancies between laptop and CI. |

### Verifying Runtime Values Comes Next

In your local lab using loopback-only ports, you can run:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv TRACE_ENABLED
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv LEGACY_ENDPOINT
docker compose -f compose.yaml -f compose.prod.yaml exec api sh -c 'ls -ld /data /opt/dev-notes'
curl -I http://127.0.0.1:8080/
curl -I http://127.0.0.1:8088/
~~~

Expect `APP_MODE=production`, yet `TRACE_ENABLED=true` and `LEGACY_ENDPOINT=http://legacy.internal.invalid:9090` **still exist**. Both host ports `8080` and `8088` reach the API HTTP server, and `/opt/dev-notes` remains bind-mounted from the host.

**Do not assume ports 8080/8088 are free on every host:** if occupied, `up` will fail. In that case, test merging via `config` alone or pick free ports in both files and re-verify. No `0.0.0.0` binding or host DB port is needed for this lab.

To inspect every binding instead of querying a single endpoint:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps -q api
~~~

Pass the real API container ID to `docker container inspect <API_CONTAINER_ID>` and examine `HostConfig.PortBindings`/`NetworkSettings.Ports`, `Mounts`, and `Config.Env`. **Never post full `inspect` output publicly if the environment may hold sensitive data.**

## 8. The Fix: `!reset` and `!override`

On Docker Compose versions supporting custom merge tags, you can use:

- **`!reset`**: resets an attribute to its default or removes an inherited value during merging.
- **`!override`**: replaces **the entire attribute** with the specified value, bypassing standard merge rules for that field.

`!override` requires Docker Compose **2.24.4 or newer**. Support for `!reset`/`!override` also depends on your Compose implementation. If CI or teammates run an older Compose version, **do not use these tags without verifying support first**. Check `docker compose version` and `docker compose ... config -q` on the target environment.

### 8.1. Remove Inherited Ports and Replace with One Port List

To keep **only the new port** and drop old ones:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8088:8000"
~~~

This explicitly states "final `ports` contains only the listed mapping" instead of merging by unique keys.

To publish **no ports at all**, another option is:

~~~yaml
services:
  api:
    ports: !reset []
~~~

With `!reset []`, `ports` resolves to an empty list, unlike a plain empty list which might not remove entries from earlier files.

### 8.2. Remove Old Bind Mounts

To keep only `app_data:/data`:

~~~yaml
services:
  api:
    volumes: !override
      - "app_data:/data"
~~~

Using `!override` on `volumes` drops mounts at other targets declared in the base file. If no mounts are wanted, `volumes: !reset []` works on supported Compose versions.

**Caution:** replacing an entire `volumes` list can accidentally drop **a named volume holding data** if written carelessly. Only use it after inventorying every required mount, especially on databases. Diff with `config` before recreating containers.

### 8.3. Remove Inherited Environment Keys

For keys that must not exist:

~~~yaml
services:
  api:
    environment:
      TRACE_ENABLED: !reset null
      LEGACY_ENDPOINT: !reset null
~~~

On supporting implementations, `!reset null` removes the inherited values for these two keys. **This is not equivalent** to `TRACE_ENABLED: ""` (which keeps an empty-string variable). Check `config` to confirm the keys vanish from the final model's environment. If keys still appear, never assume it is safe; inspect Compose version/rendering and choose another structure.

An alternative is replacing the entire mapping, provided you list every required variable:

~~~yaml
services:
  api:
    environment: !override
      APP_MODE: production
      LOG_LEVEL: warn
      DB_HOST: db
~~~

This creates an explicit runtime variable **allowlist**. However, omitting a required variable like `DB_HOST` breaks the app, so verify dependencies and runtime behavior after merging.

## 9. File `compose.clean.yaml`: Fixing All Three Issues in the Lab

Create a third file with:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8088:8000"
    volumes: !override
      - app_data:/data
    environment:
      TRACE_ENABLED: !reset null
      LEGACY_ENDPOINT: !reset null
~~~

Crucially, **the clean file goes after the prod file** to strip leftover inherited items:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config
~~~

Expected result:

| Attribute | Base + Prod Only | Base + Prod + Clean |
| --- | --- | --- |
| API host ports | `8080` **and** `8088` | Only `8088` |
| `app_data:/data` mount | Present | Present |
| `./dev-notes:/opt/dev-notes:ro` bind | **Retained** | **Removed** |
| `APP_MODE` | `production` | `production` |
| `LOG_LEVEL` | `warn` | `warn` |
| `DB_HOST` | `db` | `db` |
| `TRACE_ENABLED` | **Retained** | Removed/reset |
| `LEGACY_ENDPOINT` | **Retained** | Removed/reset |

For key-value mappings like `environment`, exact rendering can vary by Compose version; **the acceptance criterion is that reset keys are no longer passed to the container**.

### Verify Live Runtime Rather Than Guessing from `config`

Once `config` looks right:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml up -d --wait
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api sh -c 'if printenv TRACE_ENABLED >/dev/null; then echo unexpected; else echo absent; fi'
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api sh -c 'if [ -e /opt/dev-notes/README.txt ]; then echo unexpected; else echo absent; fi'
curl -I http://127.0.0.1:8088/
~~~

Expect port `8088` to respond, `TRACE_ENABLED` to be absent, and files from the `dev-notes` bind mount to be gone from the API container. Port `8080` is no longer published by **this API project** once Compose recreates the container with the new configuration; note that another process or project on the host could still bind `8080`, so `curl` to that port alone is not sole proof of which container holds it.

**Important:** `docker compose restart api` only restarts the existing container—it does not apply new `ports`/`volumes`/`environment` changes. Run `up -d` with **all three files** so Compose reconciles and recreates the container as needed, then confirm with `ps`/`inspect`.

### Why Not Mix Different File Sets?

If you created the service with:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml up -d
~~~

yet verified with:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config
~~~

you are comparing a **clean desired model** against **live containers still built from the old model**. To state "ports/mounts/env were removed," check the exact file set passed to `up` and inspect the new container.

## 10. What If Your CLI Does Not Support `!override`?

Older Compose versions or external implementations may not understand custom YAML tags. In those cases, **never treat omitting a key in an override as deleting it**. Intentional alternatives:

1. **Keep dev-only settings in the dev file.** The base file holds only truly shared items; `compose.dev.yaml` adds dev ports, bind sources, and debug env vars. The prod invocation **does not include the dev file**, so there is nothing to strip out.
2. **Use a complete standalone deployment file** instead of base + override if differences are large and merge rules become hard to audit. Not merging dev/base files containing unwanted ports eliminates inheritance risk.
3. **Upgrade Compose** through your organization's change process and verify CLI/runners before relying on `!override`/`!reset`.
4. **Re-evaluate merge keys**: for some fields, an override using the same identity key (such as a volume at the same target) replaces one entry, though this **is not a full-list deletion tool** when unwanted entries live at other targets or ports.

### Safer Structure Pattern: Minimal Base + Environment-Specific Files

`compose.yaml` should contain only what **every environment shares**:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
    networks:
      - backend

networks:
  backend: {}
~~~

`compose.dev.yaml` adds development settings:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - "./src:/app:rw"
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
      TRACE_ENABLED: "true"
~~~

`compose.prod.yaml` adds only production settings:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
    environment:
      APP_MODE: production
      LOG_LEVEL: warn
~~~

Two independent invocations:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

**Never merge dev and prod together.** When the base file has no dev mounts or ports, prod never needs to strip them. This design is generally easier to review and more portable across Compose versions than cleaning up multiple override layers.

The snippets above illustrate file layout only—not a runnable stack, since `example/api:1.0` and `db` are not fully defined. The runnable lab in Section 6 is for hands-on testing.

## 11. Limits of `!reset`: No Substitute for Clean Config Design

Custom tags help, yet they do not solve everything:

- You still have to know the **exact keys/fields** to reset. Another mount in base that you missed will stay.
- Resetting `ports` does not revoke internal network access: containers on the same network can still reach container ports.
- Removing `environment.SECRET_NAME` does not guarantee the secret is absent from mounted files, Dockerfile `ENV`, sidecars, or other files.
- Resetting `volumes` on a service can drop an application's data path or point a new container at different storage; this **does not delete the old named volume**, yet can make the app look like it lost data.
- Specific fields, lists, or custom tags can behave slightly differently across versions; always check `config` and runtime state.
- Changing `-f`, profiles, or project name alters which model is evaluated or built. Record the exact command used for build, test, and deploy.

### Checking Intentional "Absences"

Rather than only asking "what did the override declare?", maintain a list of **things that must never remain**:

~~~text
Production policy:
- Must not publish host port 8080.
- Must not bind-mount ./dev-notes or ./src.
- Must not pass TRACE_ENABLED.
- Must not pass LEGACY_ENDPOINT.
- Must not publish PostgreSQL port 5432 to the host.
- Must preserve DB_HOST=db and the database named volume.
~~~

Verify each rule against the **final model**. When automating, parse normalized Compose YAML/JSON in CI and write schema-aware assertions rather than relying on a brittle `grep`, since formatting and ordering can shift. This lesson does not require writing a custom QA tool, yet recommends explicit allowlist/denylist verification before `up`.

## 12. Paths, Profiles, `extends`, and Other Reuse Structures

Unintended inheritance does not only come from two `-f` files. Compose includes other reuse and service-selection mechanisms:

| Mechanism | Purpose | What to Check |
| --- | --- | --- |
| `-f file1 -f file2` | Merges multiple Compose files in order | Resulting ports, mounts, env vars, and source paths. |
| YAML anchors/aliases | Reuses YAML blocks inside one file | Do not confuse YAML anchor merging with Compose file merging; anchor scope is one YAML document. |
| `x-*` extension fields | Stores reusable settings for tooling/anchors | Keys merged into a service may carry unintended variables or debug flags. |
| `extends` | Inherits settings from another service/file under Compose rules | Inspect the resolved service model after inheritance, not only the child. |
| `include` | Composes multiple component Compose models | Differs from `-f` merge; has distinct namespace/path semantics—check version and final model. |
| `profiles` | Selects which service groups start | Profiles do not strip ports or env vars from a service that is enabled. |
| `COMPOSE_FILE` | Selects file list via CLI environment variable | CI and laptops may merge different file sets. |

**Never use these mechanisms as an excuse to skip checking the final model.** For example, a YAML anchor reduces line count yet may still inject `TRACE_ENABLED` into a service that shouldn't have it; once expanded, the final output must still be verified.

### Path Warning Across Multiple Files

Suppose the base file is `/workspace/app/compose.yaml` and the override is `/workspace/app/deploy/compose.prod.yaml` containing:

~~~yaml
volumes:
  - "./data:/data"
~~~

In standard `-f` merging, `./data` resolves relative to the **project directory / base file**, not `deploy/`. Without checking, you can mount `/workspace/app/data` instead of `/workspace/app/deploy/data`. Always inspect `services.<name>.volumes[].source` in `docker compose ... config`.

Do not blindly rewrite every source path to an absolute path: that hurts portability between developers and CI. Define a clear project-directory convention and verify with the CLI in real environments.

## 13. Layer-by-Layer Debugging: Merged Model vs. Stale Container?

When a port, mount, or env var "refuses to go away," check in this order:

1. **Right file set?** Did the command pass all `-f` flags in the right order? Are `COMPOSE_FILE`, `--env-file`, `-p`, or profiles affecting it?
2. **Still present after merge?** Run `docker compose ... config`. If the field is still there, the bug is in **merge rules or file design**, not runtime.
3. **Model is clean, yet container is stale?** Did you run `up` to apply changes, or only `restart`?
4. **Inspecting the right project/container?** Check project name, service, ID, labels, and volumes; you may be looking at another project's resources.
5. **Resource still exists even though unmounted?** Named volumes, bind sources, and host ports have separate lifecycles. Never delete data just because a mount was removed from config.
6. **Container environment differs from model?** Check user, image `ENV`, `environment`, `env_file`, container ID, and recreation timestamp; do not share secrets from `inspect`.

Diagnostic table:

| Symptom | Likely Layer at Fault | Fix |
| --- | --- | --- |
| Prod file declares `8088`, `config` keeps `8080` | `ports` sequence merge | Use `!override` or move dev ports out of base. |
| `config` shows only `8088`, yet `ps`/`inspect` still shows `8080` | Container created from old model | Run `up -d` with the **new file set** and verify recreation. |
| `/opt/dev-notes` still mounted in prod | Mount with different target retained | `volumes: !override` or put dev binds only in dev file. |
| `app_data:/data` turned into `./test-data:/data` | Two mounts shared `/data` target | Check target, source, and data requirements; do not delete old volume. |
| `TRACE_ENABLED` remains `true` | `environment` mapping inherited key | `!reset null` or allowlist via `environment: !override`. |
| Env key becomes empty instead of vanishing | Used `""` expecting deletion | Distinguish unset/empty/reset; check runtime. |
| Override in subdirectory mounts wrong host path | Base-path resolution rule under `-f` | Check normalized absolute source in `config`, standardize project directory. |
| `!override` throws YAML error | CLI lacks tag support | Check Compose version; redesign dev/prod split. |
| `docker compose up` hits different project than review | Missing `-f`/`-p` or `COMPOSE_FILE` changed | Standardize CI script commands; verify project name. |
| Container environment unchanged after YAML edit | Only ran `restart` | Run `up -d` to reconcile config/recreate. |
| DB "lost" data after `volumes` edit | Different volume attached, not deleted data | Check mount source/volume name and back up before intervening. |
| DB port `5432` exposed on host | Unintended inherited `ports` on `db` | Remove from base, reset/override on that service, check host IP. |
| Old secret/config still mounted | Service grant carried over from base/`extends` | Check `configs`/`secrets` in final model and remove intentionally. |

Lab diagnostic commands:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
docker compose -f compose.yaml -f compose.prod.yaml ps -a
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=60 api
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=60 db
docker compose -f compose.yaml -f compose.prod.yaml ps -q api
~~~

To inspect live containers, get real IDs via `ps -q` and run `docker container inspect <ID>`, checking `Config.Env`, `Mounts`, `NetworkSettings.Ports`, and `State`. **Never paste full metadata containing sensitive variables** into public places.

## 14. Security and Persistent Data Risks from Unintended Inheritance

### Ports and Bind Addresses

A leftover port mapping can leave an unintended endpoint open. Binding `0.0.0.0` or omitting host IP exposes services more broadly than loopback; verify firewalls, routing, and platform policies. **Loopback binding does not replace authentication**, though avoiding wide bindings when only host access is needed is good hygiene.

### Bind Mounts and Secrets

A dev bind mount can inadvertently expose host source code, config files, or credential files inside a new container. Even `:ro` mounts grant **read access** to container processes. Never place a developer secrets folder in the base layer expecting it to vanish simply because prod doesn't mention it.

Docker Compose offers `secrets` for per-service sensitive data delivery, yet service grants can also be inherited; check **which services still retain access to each secret**. Never treat `.env` as a vault: values passed to `environment` can leak via inspect tools or logs.

### Named Volumes

If mount targets or sources shift unexpectedly, containers may read from the wrong volume, or old volumes may sit orphaned on the Engine. **Never run `docker compose down --volumes` as a fix for a merge mistake**, as it can delete database data. When migrating storage, plan backups/migrations and verify project and volume names.

### CI/CD and Change Control

Before `up`/deploy, pipelines should render the final model with the **exact file set, order, and env sources**. Enforce allowlists for ports, mounts, secrets, environment variables, hostnames, and resource names. When separating dev/staging/prod, keep differences **explicitly declared** rather than relying on omitted keys in overrides.

## 15. Practice Exercises

**Exercise 1 — Predict the merge.** Using the lab's `compose.yaml` and `compose.prod.yaml`, list the expected API ports, mounts, and environment variables before running any commands. Compare with `docker compose -f compose.yaml -f compose.prod.yaml config`. How many items differed from your initial assumption?

**Exercise 2 — Two ports to one target.** Why can `127.0.0.1:8080:8000` and `127.0.0.1:8088:8000` coexist even though both point to container port `8000`? Name all components of the `ports` uniqueness key.

**Exercise 3 — Retained bind mount.** The override only lists `app_data:/data`, yet `./dev-notes:/opt/dev-notes:ro` stays. Explain the difference between their `target` paths, then use `config` to locate each mount's source and target.

**Exercise 4 — Same target swaps source.** Test overriding `./test-data:/data` against `app_data:/data` in an isolated lab. Under `volumes` uniqueness rules, what happens? Why should you never swap a real database mount like this without a backup?

**Exercise 5 — Omitted variables are not deleted.** Predict the final values of `APP_MODE`, `LOG_LEVEL`, `TRACE_ENABLED`, and `LEGACY_ENDPOINT`. Use `config` and `docker compose exec api printenv` to demonstrate the difference between overriding a key and **omitting it**.

**Exercise 6 — Empty string, `null`, and `!reset`.** Compare `TRACE_ENABLED: ""`, `TRACE_ENABLED:`, and `TRACE_ENABLED: !reset null`. On a supporting Compose version, verify which actually removes the key rather than leaving an empty value.

**Exercise 7 — Pinning `ports`.** Use `ports: !override` to keep only `127.0.0.1:8088:8000`. Verify `config` and `ps` after `up`. Why is `ports: []` in an override usually insufficient to clear inherited ports?

**Exercise 8 — Pinning `volumes`.** Use `volumes: !override` to keep only `app_data:/data`, preserving data paths. Run `config` to confirm the dev bind mount vanished. Which `docker inspect` `Mounts` fields verify the live runtime mount?

**Exercise 9 — Environment allowlist.** Replace all of `environment` with `!override` keeping only `APP_MODE`, `LOG_LEVEL`, and `DB_HOST`. Which variables might be missed if a real app used more settings than the example? Propose a dependency-verification checklist.

**Exercise 10 — Older Compose.** Your CI CLI lacks `!override` support. Redesign `compose.yaml`, `compose.dev.yaml`, and `compose.prod.yaml` so the base file holds no debug ports, mounts, or env vars. Why does this minimize the need for resets?

**Exercise 11 — Relative paths.** An override file sits in `deploy/` and writes `./files:/data`. With `-f compose.yaml -f deploy/compose.prod.yaml`, where does the bind source resolve under base-file rules? Verify with `config` instead of guessing.

**Exercise 12 — Persistent data.** After switching from named volume `app_data` to a bind mount at the same `target`, the app looks like it lost data. Why shouldn't you run `down --volumes`? Which commands and metadata help locate the original volume?

**Exercise 13 — Security audit.** A dev file published `0.0.0.0:9090:9090` for an admin UI, while prod only added `443`. Identify the risk when merging both files and the steps to block deployment if port `9090` appears in `config`.

**Exercise 14 — Stale configs/secrets.** A base service grants `secrets: - debug_token`; prod omits that grant. Is it guaranteed to be removed? Propose checks and least-privilege secret rules.

**Exercise 15 — Staging workflow.** Write a CI checklist: lock `-f` set/order, interpolate from the right env, render `config`, verify ports/`host_ip`, volume targets/sources, environment, and grants, then run `up -d --wait` and check `ps`/`inspect` plus endpoints. Explain why testing only one port is insufficient.

**Passing criteria:** you can spot when **distinctly keyed ports get added**, **mounts with other targets stay**, and **omitted environment keys remain inherited**; use `docker compose config` with the exact file set to detect them; distinguish final models from running containers; apply `!reset`/`!override` safely or separate dev/prod configs; and avoid leaking secrets, exposing ports, or losing data.

## Key Takeaway

**In Docker Compose, an override file does not replace a service whole.** `ports` generally merges by `(ip, target, published, protocol)`, `volumes` by `target`, and `environment` by variable name. Consequently, **an unmentioned port, bind mount, or variable can persist in the final model**. Before starting a stack, always inspect `docker compose -f ... -f ... config` using the exact file order and env sources intended for deployment. When you need full removal or replacement, use `!reset`/`!override` on supporting CLIs or design a minimal base with cleanly separated dev and prod overrides. After changing configs, run `up` so Compose reconciles containers and verify with `ps`/`inspect`; never treat `restart`, `down --volumes`, or omitting keys from YAML as safe silent fixes.
