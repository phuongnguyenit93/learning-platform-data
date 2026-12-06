# Inspecting Merge Results and Deprecated or Unsuitable Fields

In the **Maintenance and Upgrades** chapter, a Docker Compose stack can start cleanly while still carrying configuration no longer suitable for the new application version. The cause is usually not a YAML syntax error: **Compose files merge according to per-field rules**, rather than "the later file replaces the entire service from the earlier file". Consequently, an upgraded configuration may retain old host ports, debug environment variables, sensitive mounts, unneeded networks, startup commands, secret grants, or outdated dependency settings.

For instance, v1 of an API publishes `127.0.0.1:18080:8000`, sets `FEATURE_FLAG=true`, and mounts a legacy log volume. `compose.upgrade.yaml` intends to deploy v2 on port `18081` and disable the old feature simply by **omitting** `FEATURE_FLAG`. Yet after merging, Compose may still create **two port mappings**, still supply `FEATURE_FLAG=true`, and still mount the legacy log volume. `docker compose config -q` reports valid syntax; the app reports healthy; yet the upgrade intent **was never carried out**.

This lesson dives into **reading the effective configuration, spotting unwanted inherited fields, and fixing them with verification** within module **DEVOPS_DOCKER_COMPOSE**: multi-container applications with services, networks, volumes, environment variables, healthchecks, secrets, and persistent data. The goal is not merely "pretty YAML", but controlling security posture, compatibility, and resource lifecycles on a Docker host.

After this lesson, you will be able to:

1. Determine the exact `-f` file order, project, profiles, interpolated variables, and **final merged model** to be deployed.
2. Analyze merge rules for `environment`, `ports`, `volumes`, `networks`, `command`, `healthcheck`, and resource declarations.
3. Spot stale fields incompatible with new images/configs, even when omitted from the final override file.
4. Use `!reset`, `!override`, or base/override redesign **when supported by the CLI version**, verifying output before `up`.
5. Cross-check **model → container runtime → application behavior**, understanding why `restart` does not apply a new model.
6. Perform safe cleanup: dropping a reference does not delete Docker networks/volumes, and never wipe PostgreSQL data just to "clean up".
7. Design automated CI checks to catch merge regressions before the next upgrade.

> **Golden rule:** `docker compose config` output is only the starting point for reviewing merges; `docker compose ps`, `inspect`, and application tests confirm whether running containers actually match the reviewed model.

## 1. Three Layers to Verify During Maintenance and Upgrades

~~~mermaid
flowchart TD
    A["Source configs<br/>compose.yaml + override + .env"]
    B["Merged and interpolated model<br/>docker compose config"]
    C["Created containers<br/>image, env, mounts, ports, networks"]
    D["Application behavior<br/>health, business tests, logs"]
    E["Audit stale fields<br/>security + compatibility + disk"]
    F["Fix base/override or reset<br/>and re-render"]
    G["Planned up -d / recreate"]
    A --> B --> E
    E -->|"Old keys or mappings found"| F --> B
    E -->|"Model clean"| G --> C --> D
    D -->|"Failed"| B
~~~

| Verification Layer | Command / Inspection | What It Answers | What It Does Not Prove |
| --- | --- | --- | --- |
| **Source files** | Review `compose.yaml`, overrides, and env inputs | What did the author intend to change? | Whether the final Compose model dropped all old keys. |
| **Effective model** | `docker compose -f ... config` | Which services, ports, env, mounts, and networks result from this render? | Whether live containers recreated to apply it. |
| **Container runtime** | `docker compose ps -a`, `docker inspect` (safe fields only) | What image, bindings, mounts, networks, and env were used at creation? | Whether app code actually uses those variables properly. |
| **Application** | HTTP/SQL smoke tests, healthchecks, logs | Does code work and reach dependencies? | That no stale ports/grants remain just because HTTP returned 200 OK. |
| **Lingering resources** | `docker network ls`, `docker volume ls`, inspect scopes | Are there old volumes/networks to inventory? | That every existing unattached resource is unused and deletable. |

A project upgraded repeatedly accumulates **two layers of history**: Compose file history and live container/volume/network history. A clean merged config **does not delete data** already inside old volumes; running containers created before `up` also keep their old env/ports when you edit files.

## 2. Compose Merge Is Not "Override Replaces the Whole Service"

The command:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config
~~~

reads the two files in order. For common fields:

- Mappings such as `environment`, `labels`, and some sub-configs merge **key by key**. Keys absent from the later file **remain present**.
- Ordinary sequences generally append, while certain sequences follow deduplication/unique-key rules.
- `ports` uses an identifying key combining host IP, container target, published port, and protocol; two mappings with **different host ports** both persist.
- Service `volumes` use the **mount target** as the distinguishing key: overriding the same target replaces the old mapping, while a different target **adds a second mount**.
- Service `secrets` and `configs` also match by target; grants targeting different paths remain.
- `command`, `entrypoint`, and `healthcheck.test` follow specialized replacement semantics rather than concatenating list items.
- Top-level `volumes` and `networks` stay declared in the model even if no service uses them until those declarations are removed.

This is a **directional summary**, not a custom algorithm covering every Compose Spec corner case. Because exceptions exist, the standard practice is always **rendering the final configuration with the exact Docker Compose CLI version being deployed**.

### Short Example: Old Mapping Keys Stay

Base file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: legacy
      FEATURE_FLAG: "true"
      DB_HOST: db
~~~

Upgrade file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
      NEW_FLAG: enabled
~~~

Result is effectively:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
      DB_HOST: db
      FEATURE_FLAG: "true"
      NEW_FLAG: enabled
~~~

Omitting `FEATURE_FLAG` in the override **is not a delete command**. Disabling a flag by omitting its name can leave production executing legacy behavior.

### Short Example: Old Port Is Not Automatically Replaced

Base file:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8000"
~~~

Upgrade file:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18081:8000"
~~~

After merging, two port mappings with different `published` ports **coexist**. This stays valid as long as neither host port collides. For bindings exposed on all interfaces (e.g., `0.0.0.0`), leaving an old mapping behind is a **security vulnerability**, not just clutter.

### Short Example: Different Mount Targets Keep Both

Base file:

~~~yaml
services:
  api:
    volumes:
      - legacy_logs:/var/legacy
~~~

Upgrade file:

~~~yaml
services:
  api:
    volumes:
      - cache_data:/var/cache/api
~~~

The two mounts have **different targets**, so Compose has no reason to infer that the new cache replaces the old log volume. To drop `/var/legacy`, replace the list with an appropriate technique and check `config`.

## 3. Start with the Exact File Set, Project, and Interpolation Sources

During an upgrade, all review/deploy/verify commands must target **the exact same** project and file order.

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config -q
docker compose -f compose.yaml -f compose.upgrade.yaml config
docker compose -f compose.yaml -f compose.upgrade.yaml ps -a
~~~

If `config` includes the upgrade file while `up` omits `-f`, you are checking two different models. For production, use consistent explicit invocations, for example:

~~~bash
docker compose \
  -p shop-prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file releases/2026-11-30.env \
  config
~~~

This command is an **argument example** only; those files and project do not belong to the lab below. Do not run it if the files do not exist.

### Factors That Commonly Shift Scope

| Factor | Symptom | How to Verify |
| --- | --- | --- |
| `-f` and **file order** | Unexpected keys/ports from overrides | Spell out the full command and inspect `config`. |
| `COMPOSE_FILE` | Invocations without `-f` load unexpected files | Inspect shell inputs and file lists. |
| `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:` | Inspecting containers/DB volumes of a different project | `ps -a`, labels, project identity. |
| `--env-file` and `.env` | Ports/flags interpolate differently between laptop and CI | Safely inspect `config --environment`. |
| Shell variables | `OLD_API_PORT` or `NEW_API_PORT` shadowed | Verify which variables Compose actually uses. |
| `--profile` | Debug/test service appears or disappears | `config --profiles`, `--services`, and profile flags. |
| Working/project directory | Source mounts/`env_file` point to wrong paths | Inspect normalized paths in `config`. |
| Docker context/Engine | `ps`/`inspect` misses newly deployed containers | `docker context show` and runner context. |

A classic pitfall: **changing the project name during an upgrade**. Compose then creates a new project with a separate named volume, making PostgreSQL appear to have "lost all data" while data sits intact in the old project's volume. Never run `down --volumes` or overwrite DBs via restore before confirming the project and volume.

### Multi-File Compose Paths

With multiple `-f` flags, relative paths typically resolve relative to **the base file/project directory** per Compose rules, not automatically relative to the override file's directory. If an upgrade file sits in `releases/` or `ops/`, verify what absolute source paths `config` renders. This matters critically for bind mounts, service `env_file`, secret files, and build contexts.

## 4. Command Set for Auditing Merges

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --profiles
docker compose config --format json
~~~

**Always include the exact `-f`/`--env-file`/`-p` flags used by your project.** Short examples omit them only for readability.

| Command | Purpose | Caveat |
| --- | --- | --- |
| `config -q` | Check model validity under the CLI | Misses stale fields that are still syntactically valid. |
| `config` | View full model after merge, interpolation, normalization | May print secrets/env; never paste verbatim into tickets. |
| `config --services` | List services in the model | Does not replace checking runtime profiles. |
| `config --profiles` | List declared profiles | Does not tell you which profiles were active in another `up` run. |
| `config --format json` | Automated assertions via CI parsers | Normalized structure; verify schema/CLI version. |
| `config --environment` | Input variables used for **Compose interpolation** | Not actual container runtime env; may contain secrets. |
| `config --no-interpolate` | View `${VAR}` expressions pre-interpolation | Not the final resolved model. |
| `config --no-env-resolution` | Skip resolving service `env_file` values in output | Does not imply the running container won't load those vars. |

Some options exist only in specific Compose CLI versions. Run:

~~~bash
docker compose version
docker compose config --help
~~~

to confirm support on your runner/host. If `--format json` is unavailable, audit the YAML output manually or upgrade the CLI per policy; do not assume Compose failed to merge merely because a display flag is unsupported.

### Effective Model Does Not Mean Runtime Applied

Even after `config` looks clean, old containers retain old env, ports, or images until **recreated**. `docker compose restart api` normally restarts the existing container **without re-reading the Compose model for new environment/ports/mounts**. Perform a planned `up`/recreate, then verify runtime.

## 5. Fields to Audit During Upgrades

Do not search only for "deprecated YAML keys" by name. A field can **still be supported by Compose yet unsuitable for operational requirements**.

| Category | Signals to Audit | Consequence If Missed |
| --- | --- | --- |
| **Image** | `image: latest`/mutable tags, stale tags, wrong platform, inherited `build` | Wrong artifact runs; unintended host builds. |
| **Build** | Dev `build.context`/`dockerfile`/`args`/`target` left over | Accidental build/pull, leaking build context, unreproducible image. |
| **Command/entrypoint** | Debug flags, old migration commands, missing executables/paths | Crash loops or unintended features enabled. |
| **Environment/env_file** | `DEBUG`, `FEATURE_FLAG`, `LEGACY_ENDPOINT`, old tokens/endpoints | Legacy behavior active, wrong dependencies targeted, secret leaks. |
| **Ports** | Old host ports or bind IPs, unwanted protocols | Accidental external exposure or port conflicts. |
| **Volumes/bind mounts** | Docker socket mount, debug source mounts, writable mounts, old log paths | Excessive privileges, stale data, or shadowing files inside the image. |
| **Networks** | Debug/external networks still attached, legacy network mode | Services retain unneeded network paths. |
| **Secrets/configs** | Old secret targets or grants, missing source files | Over-privileged access or startup failures. |
| **Healthcheck** | Stale probe paths, overly low timeouts, probes not testing readiness | False healthy or false unhealthy after upgrade. |
| **`depends_on`** | Removed dependencies, missing readiness conditions | Wrong startup ordering; does not solve runtime outages. |
| **Resource limits** | Memory/CPU and `deploy` mismatch target host | OOMs, poor performance, wrong execution assumptions. |
| **Logging** | Old drivers/`max-size`/`max-file`, DEBUG logging left on | Disk bloat, missing retention, or lost diagnostics. |
| **Security** | Legacy `privileged`, `cap_add`, `security_opt`, `user` | Privileges broader than the new release needs. |
| **Labels/ingress** | Old routing labels, retired proxy domains/backends | Public routing hits wrong service or blocks clean rollback. |
| **Project identity** | Changed `name`, `-p`, or external volume/network names | Wrong data mounted, duplicate resources, broken connectivity. |
| **Profiles** | Debug/admin services enabled during deploy | Internal tools deployed to unintended environments. |

There are also **obsolete syntax fields**. Top-level `version:` in modern Compose files is kept only for historical compatibility and may trigger obsolete warnings; it **does not revert Compose V2 to a fixed historical schema**. Never think changing `version: "3.9"` to `"3.8"` disables a merge rule. Actual rules depend on the Compose Specification and installed CLI/Engine.

Conversely, `deploy` includes fields implemented by Compose in various contexts; **do not generalize that all `deploy.*` keys are ignored** or always limited on local Docker Engine. Check per-feature behavior on your CLI/target and verify at runtime instead of guessing by section name.

## 6. Techniques to Remove Inherited Fields: Replace, Reset, and Redesign

### 6.1. Overriding a Single Mapping Key

To update just one key:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
~~~

the mapping retains all other keys. This is **desirable** for keeping `DB_HOST`/`DB_PORT`, yet **insufficient** to remove `LEGACY_ENDPOINT` or `FEATURE_FLAG`.

### 6.2. `!reset`: Explicitly Clear/Remove Inherited Values

Compose supports the custom YAML tag `!reset` on compatible versions. Example:

~~~yaml
services:
  api:
    environment:
      LEGACY_ENDPOINT: !reset null
      FEATURE_FLAG: !reset null
    ports: !reset []
~~~

Intent:

- Both environment keys are cleared from the merged model.
- The inherited `ports` list is reset, leaving **no host ports** for the service.

This example applies **when removing all host ports**. If the upgrade still needs `18081` published, do not reset everything and forget the new port; use a replacement list or design the files so only one mapping remains.

For some fields, `!reset null` or `!reset []` resets the field to its **default**; how `config` renders it depends on the field type. Verify the rendered output, and never assume `!reset` cleans existing resources off Docker Engine disks.

### 6.3. `!override`: Replace an Entire Attribute Instead of Merging

On **Docker Compose v2.24.4+**, which supports `!override`, a later file can replace an attribute wholesale:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18081:8000"
    environment: !override
      APP_MODE: upgraded
      DB_HOST: db
      DB_PORT: "5432"
~~~

When applying `!override` to `environment`, every key you want to keep must be **re-declared**: forgetting `DB_HOST` causes the API to lose its database address. The upside is an **explicit allowlist** post-upgrade; the trade-off is requiring careful review.

For `ports`, `!override` replaces the entire list, preventing `18080` from lingering. The same works for `volumes` and `networks`, provided all necessary mounts and networks are retained.

**Version note:** Older CLIs reject `!override`. Never run `up` if `config -q` errors on the tag. Where support across laptops/CI/hosts is uneven, design a **minimal base + per-environment files**, or build a complete release Compose file instead of relying on custom tags not yet supported across all runners.

### 6.4. Removing a Reference Differs from Deleting the Resource

Changing API `volumes` to drop `legacy_logs:/var/legacy` **does not delete the contents of existing named volume `legacy_logs`**. Likewise, removing `debug_net` from API networks **does not mean the old network instantly disappears** from the Engine if other containers remain attached or it hasn't been cleaned up.

**Never run `docker compose down --volumes` to clean up an unused legacy volume** on a stack holding `db_data`: it can wipe PostgreSQL data as well. Inventory resources and follow separate retention/backup policies.

## 7. Reproducible Lab: Upgrading Python API While Accidentally Carrying Over Stale Fields

We build a two-service stack:

- **`db`:** PostgreSQL 16, named volume `db_data`, secret file `db_password`, and `pg_isready` healthcheck; DB sits on the internal network only with no host ports published.
- **`api`:** Python HTTP server reading `environment`, checking TCP to `db` via Docker DNS, with a healthcheck and host loopback port.
- **Legacy version:** Python `3.12-alpine`, host port `18080`, debug network `debug_net`, `legacy_logs` mount, and legacy env flags.
- **Careless upgrade:** Python `3.13-alpine`, new port `18081`, network `metrics_net`, `cache_data` mount, **without removing stale fields**.
- **Clean upgrade:** uses `!override` to declare a final allowlist, dropping old ports, env vars, mounts, and debug network while preserving required networks and DB data.

This is a **configuration lab**, not a mandate to upgrade Python 3.12 to 3.13 in real production. Production requires testing dependency compatibility, CVEs, and image provenance. Lab image tags keep setup simple; real releases should pin immutable digests and retain previous artifacts for rollback.

### 7.1. Lab File Structure

~~~text
compose-merge-audit-lab/
├── compose.yaml
├── compose.upgrade.yaml
├── compose.upgrade.clean.yaml
├── .env
├── app/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Prerequisites: Docker Engine/Desktop running Linux containers, Docker Compose CLI v2, pullable (or pre-cached) `python:3.12-alpine`, `python:3.13-alpine`, and `postgres:16-alpine` images, and specifically **Docker Compose v2.24.4+** for the clean `!override` file. On older CLIs, you can still **read the theory and run base/upgrade**; update the CLI or use a non-`!override` design before running the clean exercise.

Create `secrets/db_password.txt` with a **lab-only, single-line, non-empty password that is not a production credential**. Add `secrets/` to `.gitignore`; never paste plaintext into issues or CI logs.

`.env`:

~~~dotenv
OLD_API_PORT=18080
NEW_API_PORT=18081
~~~

These variables perform **Compose interpolation**. Do not assume they appear inside the API's runtime environment unless mapped into `services.api.environment`. Watch out for shell overrides of `OLD_API_PORT`/`NEW_API_PORT`, since the shell can take precedence over `.env`.

### 7.2. Python API `app/server.py`

~~~python
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


SAFE_KEYS = (
    "APP_MODE",
    "FEATURE_FLAG",
    "LEGACY_ENDPOINT",
    "NEW_FLAG",
    "DB_HOST",
    "DB_PORT",
)


def database_tcp_reachable():
    host = os.environ.get("DB_HOST", "db")
    port = int(os.environ.get("DB_PORT", "5432"))
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Never log raw paths, queries, headers, or environments.
        pass

    def respond(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_reachable()
            self.respond(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.respond(200, {
                "python_version": sys.version.split()[0],
                "environment_allowlist": {
                    key: os.environ.get(key, "(absent)")
                    for key in SAFE_KEYS
                },
                "legacy_path_exists": Path("/var/legacy").exists(),
                "cache_path_exists": Path("/var/cache/api").exists(),
                "db_tcp_reachable": database_tcp_reachable(),
            })
            return

        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    print("API started with Python " + sys.version.split()[0],
          flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API returns only a **non-sensitive demo allowlist**; in real products, even hostnames or feature flags can be sensitive internal metadata. Never dump full `os.environ`, passwords, tokens, secret files, or source mounts. `/info` is strictly for the lab—never expose publicly.

`/health` tests TCP to `db:5432`, **which does not prove SQL authentication, schema, or transactions work**. It is sufficient for a merge exercise; real integration tests need SQL queries and business workflows.

### 7.3. `compose.yaml` — Legacy Base with Debug Resources

~~~yaml
name: merge-maintenance-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_MODE: "legacy"
      FEATURE_FLAG: "true"
      LEGACY_ENDPOINT: "https://legacy.invalid/api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./app/server.py:/app/server.py:ro
      - legacy_logs:/var/legacy
    ports:
      - "127.0.0.1:${OLD_API_PORT:-18080}:8000"
    networks:
      - app_net
      - debug_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  app_net: {}
  debug_net: {}

volumes:
  db_data: {}
  legacy_logs: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is an **intentionally legacy base**, not a production template: the API attaches an old volume and a debug network. `db` publishes no host port and sits only on `app_net`. The file-backed secret is granted only to `db` since the lab API needs no SQL password.

`$$POSTGRES_USER` and `$$POSTGRES_DB` in YAML are converted by Compose to `$POSTGRES_USER`/`$POSTGRES_DB` for **the shell inside the container** to expand. Using a single `$` directly causes Compose to interpolate from the host shell first and produce wrong values.

Top-level `legacy_logs` exists as a named volume; even if the API writes nothing to it, that mount remains a resource to inventory during upgrades.

### 7.4. `compose.upgrade.yaml` — Upgrade Failing to Clear Old Fields

~~~yaml
services:
  api:
    image: python:3.13-alpine
    environment:
      APP_MODE: "upgraded"
      NEW_FLAG: "enabled"
    ports:
      - "127.0.0.1:${NEW_API_PORT:-18081}:8000"
    volumes:
      - cache_data:/var/cache/api
    networks:
      - app_net
      - metrics_net

networks:
  metrics_net: {}

volumes:
  cache_data: {}
~~~

The author's subjective intent was:

- Swap Python 3.12 for Python 3.13.
- API uses `APP_MODE=upgraded` and `NEW_FLAG=enabled`.
- Move host port from 18080 to 18081.
- Use `cache_data` instead of the legacy log volume.
- Use `metrics_net` instead of the debug network.

**Yet those lines never actually say "remove the old fields".** Only rendering the merge reveals reality.

### 7.5. `compose.upgrade.clean.yaml` — Clean Allowlist Upgrade Model

Use only when the CLI supports `!override` (Compose v2.24.4+):

~~~yaml
services:
  api:
    image: python:3.13-alpine
    environment: !override
      APP_MODE: "upgraded"
      NEW_FLAG: "enabled"
      DB_HOST: "db"
      DB_PORT: "5432"
    ports: !override
      - "127.0.0.1:${NEW_API_PORT:-18081}:8000"
    volumes: !override
      - ./app/server.py:/app/server.py:ro
      - cache_data:/var/cache/api
    networks: !override
      - app_net
      - metrics_net

networks: !override
  app_net: {}
  metrics_net: {}

volumes: !override
  db_data: {}
  cache_data: {}
~~~

Intentional design points:

- **`environment: !override`** keeps only the four required keys, dropping `FEATURE_FLAG` and `LEGACY_ENDPOINT` from the model.
- **`ports: !override`** keeps only host port 18081, dropping 18080.
- **`volumes: !override`** retains the read-only source bind and new cache, removing `/var/legacy`.
- **`networks: !override`** on the API keeps only app/metrics networks.
- **Top-level `networks` and `volumes` also use `!override`** to drop debug/legacy declarations, while **explicitly preserving `app_net` and `db_data`** because `db` requires them.
- `db`, secrets, and healthchecks are not overridden, so valid configs inherit cleanly from the base file.

**Risk of top-level `!override`:** forgetting a network/volume needed by another service can break `config -q` or runtime. In real projects, check **all services**, not just `api`.

### 7.6. An Upgrade File Should Not Swap Images via Mutable Tags

The lab uses the official `python:3.13-alpine` tag for simplicity. Production requires a release manifest with digests, recorded config revisions, and staged last-known-good artifacts. If a `latest` tag changes in the registry, `config` can print the exact same tag while container bytes differ. Merge auditing must pair with image artifact management; **identical model text does not guarantee identical container image bits**.

## 8. Predict Merge Outcomes Before Running Upgrade Commands

Consider the situation: base has port 18080, `FEATURE_FLAG=true`, `LEGACY_ENDPOINT`, `legacy_logs` mount, and `debug_net`. The new upgrade file declares only port 18081, `APP_MODE=upgraded`, `NEW_FLAG=enabled`, cache mount, and `metrics_net`.

### Expectation Matrix for the Three Modes

| API Attribute | Base v1 | Base + Unclean Upgrade | Base + Clean Upgrade |
| --- | --- | --- | --- |
| Image | `python:3.12-alpine` | `python:3.13-alpine` | `python:3.13-alpine` |
| `APP_MODE` | `legacy` | `upgraded` | `upgraded` |
| `FEATURE_FLAG` | `true` | **Still `true`** | **Absent** |
| `LEGACY_ENDPOINT` | Legacy URL | **Still present** | **Absent** |
| `NEW_FLAG` | Absent | `enabled` | `enabled` |
| `DB_HOST`, `DB_PORT` | `db`, `5432` | Inherited from base | Explicitly re-declared |
| Host port | Only `18080` | **`18080` and `18081`** | Only `18081` |
| Mount targets | `/app/server.py`, `/var/legacy` | Source, legacy, **`/var/cache/api`** | Source and cache |
| Network membership | `app_net`, `debug_net` | App, debug, **`metrics_net`** | App, metrics |
| Top-level volumes | `db_data`, `legacy_logs` | Kept + added `cache_data` | `db_data`, `cache_data` |
| Top-level networks | `app_net`, `debug_net` | Kept + added `metrics_net` | `app_net`, `metrics_net` |

These are **predictions based on merge rules**; always confirm with the real Docker Compose CLI on your machine, especially across differing versions/implementations.

### Detailed Breakdown of Four Easily Retained Fields

**Environment:** `environment` is a mapping; `APP_MODE` overrides due to matching key, whereas `FEATURE_FLAG` and `LEGACY_ENDPOINT` persist because no delete operation occurred.

**Ports:** Old and new bindings differ in published port, so they are not treated as the same unique key. Sharing container target 8000 **does not make** the new port replace the old one.

**Volumes:** Mount targets `/var/legacy` and `/var/cache/api` differ; thus both remain unless the list is explicitly replaced. For `/app/server.py`, the clean upgrade re-declares it to keep the source code bound read-only.

**Networks:** The unclean upgrade adds `metrics_net` without removing `debug_net`. Across multiple upgrades, lingering network attachments can leave the API able to reach legacy services or unintended external networks.

## 9. Render and Verify Merge Results for All Three States

### 9.1. File and CLI Preflight

From `compose-merge-audit-lab`, run in a POSIX shell:

~~~bash
test -f compose.yaml
test -f compose.upgrade.yaml
test -f compose.upgrade.clean.yaml
test -f app/server.py
test -s secrets/db_password.txt

docker compose version
docker compose config --help
~~~

In an interactive shell, a failing `test` returns a non-zero exit code without stopping subsequent manual commands. In CI/scripts, fail fast and print which file is missing. In PowerShell, use `Test-Path`/`Get-Item` to verify paths and non-empty secret files.

**Never run `cat secrets/db_password.txt`.** Confirming the file exists and is non-empty is enough; never print passwords to terminals or logs.

### 9.2. Render Base

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml config
~~~

Look for `python:3.12-alpine`, single host port `18080`, two networks `app_net`/`debug_net`, and two mount targets `/app/server.py` and `/var/legacy`.

### 9.3. Render Unclean Upgrade

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  config
~~~

Inspect the **effective model**, not just `compose.upgrade.yaml`. Even though `-q` PASSES, look for:

~~~text
services.api.image         = python:3.13-alpine
services.api.environment   = APP_MODE, NEW_FLAG,
                             FEATURE_FLAG, LEGACY_ENDPOINT,
                             DB_HOST, DB_PORT
services.api.ports         = 18080->8000 AND 18081->8000
services.api.volumes       = /app/server.py, /var/legacy,
                             /var/cache/api
services.api.networks      = app_net, debug_net, metrics_net
volumes                    = db_data, legacy_logs, cache_data
networks                   = app_net, debug_net, metrics_net
~~~

The lines above are a **semantic summary**, not literal Compose output formatting. Rendered YAML typically normalizes ports into objects with `host_ip`, `published`, `target`, `protocol`, and expands source paths into absolute paths.

When auditing by eye, do not look only for `18081`: explicitly **check whether `18080` is still there**. Similarly, finding `APP_MODE=upgraded` is insufficient if `LEGACY_ENDPOINT` remains.

### 9.4. Render Clean Upgrade

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config
~~~

Expect `api.ports` to contain only binding `18081`; `api.environment` free of `FEATURE_FLAG` and `LEGACY_ENDPOINT`; no `/var/legacy` mount target; service detached from `debug_net`; and top-level `legacy_logs`/`debug_net` absent from the final model.

If `config -q` reports **unknown tag `!override`** or a YAML parse error, check Docker Compose version; never run `up` on an unparseable file. When the CLI is too old, generate a **complete standalone release Compose file requiring no merge**, or restructure base/overrides using a workflow tested on your runner/host.

### 9.5. Compare JSON Output

When supported by the CLI:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml \
  config --format json

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  config --format json
~~~

JSON makes it easy to assert `ports`, `volumes`, and `environment`/`networks` mappings without relying on YAML key ordering. However, output **can contain sensitive environment values**. The lab holds only demo values and a secret file path; in production, never copy full JSON into public CI artifacts.

## 10. Automated Assertions to Block Lingering Legacy Fields

If the runner has `jq`, validate the **clean model** via JSON parsing. Here is an example reading only non-sensitive fields without dumping full config to the terminal:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config --format json |
jq -e '
  . as $cfg
  | $cfg.services.api as $api
  | ($api.environment | has("FEATURE_FLAG") | not)
    and ($api.environment | has("LEGACY_ENDPOINT") | not)
    and ($api.environment.APP_MODE == "upgraded")
    and ($api.environment.DB_HOST == "db")
    and ($api.environment.DB_PORT == "5432")
    and (($api.ports | length) == 1)
    and (($api.ports[0].published | tostring) == "18081")
    and ([ $api.volumes[].target ] | index("/var/legacy") == null)
    and ($api.networks | has("debug_net") | not)
    and ($cfg.networks | has("debug_net") | not)
    and ($cfg.volumes | has("legacy_logs") | not)
'
~~~

`jq -e` exits 0 if all expressions evaluate to `true`, and non-zero on `false` or parser error. **Never rely on a command printing `false` while exiting 0** in CI.

### Why Assert Specific Properties Instead of Grepping Raw YAML?

- `grep FEATURE_FLAG compose.upgrade.clean.yaml` misses values inherited from the base file.
- String `18080` could appear inside a comment or env var without being a published port.
- `ports` may be normalized into objects, making raw text search brittle.
- A mount target could stay named identically while its source or `read_only` changed; inspect the exact mapping.
- JSON mappings distinguish an **absent key** from a key holding an empty string.

Whenever CLI versions, render schemas, or service names change, update assertions accordingly; never treat an aging CI check as permanent proof. Secret-bearing fields should never be printed or included in failure messages. If a job inspects real configs with sensitive values, secure pipeline/stdout/log permissions and keep `set -x` off.

### Additional Security Policy Checks

In projects handling sensitive data, verify alongside the checks above:

~~~text
[ ] No DB service publishes ports to the host.
[ ] API binds only allowed host IPs.
[ ] No Docker socket or unapproved host path mounts.
[ ] No debug/admin profile services in production.
[ ] API is not granted unnecessary secrets.
[ ] No privileged: true or arbitrary cap_add.
[ ] No lingering external networks from old debugging.
[ ] No retired public routing labels kept.
[ ] Logging has size/file rotation suited to the host.
[ ] No mutable image tags on releases requiring deterministic rollback.
~~~

**Never treat `config -q` as a complete policy/security tool.** It checks Compose structure and types, not your team's operational security requirements.

## 11. Start v1 and Capture Runtime Baseline

Now create the lab containers. From the root directory:

~~~bash
docker compose -f compose.yaml up -d --wait db api
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=30 db
docker compose -f compose.yaml logs --tail=30 api
~~~

`--wait` is available on supporting Compose CLIs to wait for running/healthy states. On older CLIs lacking `--wait`, run `up -d db api`, then check `ps`, logs, and `curl`. PostgreSQL may take a moment to initialize PGDATA in the named volume on first run.

Check from host:

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
~~~

Expected `/info` shape:

~~~json
{
  "python_version": "3.12.x",
  "environment_allowlist": {
    "APP_MODE": "legacy",
    "FEATURE_FLAG": "true",
    "LEGACY_ENDPOINT": "https://legacy.invalid/api",
    "NEW_FLAG": "(absent)",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "legacy_path_exists": true,
  "cache_path_exists": false,
  "db_tcp_reachable": true
}
~~~

`"3.12.x"` is **representative version notation**, not a literal Python string. At runtime, `sys.version.split()[0]` returns a concrete version like `3.12.8` depending on the pulled image. Because image tags can be rebuilt for patch releases, never hardcode patch numbers in assertions.

Inspect selected demo variables:

~~~bash
docker compose -f compose.yaml exec api printenv APP_MODE
docker compose -f compose.yaml exec api printenv FEATURE_FLAG
docker compose -f compose.yaml exec api printenv DB_HOST
~~~

**Never run `printenv` with no arguments in production** if the environment holds tokens or passwords. In the lab, read only non-sensitive allowlisted keys.

### Confirm the Project Was Created with the Right Name

~~~bash
docker compose -f compose.yaml ps -q api
docker volume ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
docker network ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

If another project already occupies port 18080, do not force-delete their containers; check port owner, project name, and Docker context. Changing host ports requires updating interpolation sources consistently before deployment.

## 12. Deploy the Unclean Upgrade: Observe a "Valid" Failure

**Run only in the lab** with both ports 18080 and 18081 free. The goal is to prove Compose does not delete fields simply because an override omits them.

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  up -d --wait api

docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  ps -a
~~~

Compose reconciles the API container to use the new image and merged model, recreating `api`. PostgreSQL config remains unchanged and the DB named volume is preserved. Still, `up api` may inspect or interact with dependencies depending on context; never promise an `up` command cannot affect other services if shared files/configs changed.

### Test Both the Old Port and the New Port

~~~bash
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18081/info
~~~

With the unclean model, **both ports can answer from the upgraded API**. This clearly signals the old port stayed published even though `compose.upgrade.yaml` listed only `18081`.

**Never rely on a single successful `curl` to prove an old port was removed**: inspect port bindings from container runtime. `curl` could hit a different host process if the port was reused.

### Compare Received Environment Values

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv APP_MODE

docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv FEATURE_FLAG

docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv LEGACY_ENDPOINT
~~~

Expect `APP_MODE=upgraded`, yet `FEATURE_FLAG=true` and `LEGACY_ENDPOINT` remain present. API `/info` returns `legacy_path_exists=true` and `cache_path_exists=true`, showing both mount targets remain active.

### Why Can This Slip Past `--wait`?

The API healthcheck only checks TCP to the database. An API exposing an extra port, keeping a debug flag, or carrying an unnecessary mount still **reports healthy**. Therefore, upgrade verification requires **policy assertions** alongside functional healthchecks. `--wait` never audits least privilege or network segmentation.

## 13. Inspect Runtime Instead of Trusting Config Alone

### 13.1. Get the Exact Container ID

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml ps -q api
~~~

Substitute the returned ID for `<API_CONTAINER_ID>`:

~~~bash
docker container inspect \
  --format '{{.Config.Image}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Ports}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .Mounts}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <API_CONTAINER_ID>
~~~

These are helpful runtime fields: `.NetworkSettings.Ports` shows host bindings, `.Mounts` shows mount sources/targets, and `.NetworkSettings.Networks` shows attached networks.

**Caution:** mount/network output can reveal host paths or internal topology. Share only reviewed/redacted extracts. Never print full `docker inspect` output in production if `Config.Env` contains secrets.

### 13.2. Do Not Confuse `.Config.Image` with an Immutable Image ID

`.Config.Image` may show tag `python:3.13-alpine`, yet tags can be reassigned in registries. To check the exact image ID bound to the container:

~~~bash
docker container inspect \
  --format '{{.Image}}' <API_CONTAINER_ID>
~~~

In production, match runtime image IDs/registry digests against the approved release manifest. A Compose model showing a familiar tag does not prove the underlying image bytes match; this is part of safe upgrade maintenance.

### 13.3. Runtime Differs from Model: Maybe the Container Was Never Recreated

Try editing `compose.upgrade.yaml` without running `up`, then compare:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config
docker compose -f compose.yaml -f compose.upgrade.yaml ps -q api
~~~

`config` reflects **the model from the updated files**, while the container ID and runtime inspect reflect the earlier container. Running `docker compose restart api` does not tell the Engine to apply new ports/env/mounts. Execute a planned `up`/recreate after review, accounting for data preservation and downtime.

If your CLI offers `--force-recreate`, it can isolate tests in a lab, whereas production must weigh in-flight requests, local logs, image compatibility, and graceful shutdown. **Never recreate just to mask the issue while the new model itself is still wrong.**

## 14. Switch to the Clean Configuration and Verify

After understanding the merge bug, switch to the clean file:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  up -d --wait api
~~~

**`up` targets the exact same Compose project** via top-level `name` in the base file. The API container recreates due to changed env/ports/mounts/networks. PostgreSQL DB data in `db_data` remains preserved.

Verify:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a

curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/info
~~~

Expected `/info` output:

~~~json
{
  "python_version": "3.13.x",
  "environment_allowlist": {
    "APP_MODE": "upgraded",
    "FEATURE_FLAG": "(absent)",
    "LEGACY_ENDPOINT": "(absent)",
    "NEW_FLAG": "enabled",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "legacy_path_exists": false,
  "cache_path_exists": true,
  "db_tcp_reachable": true
}
~~~

Again, `3.13.x` represents patch-level variation. In `SAFE_KEYS`, Python returns literal `"(absent)"` when the key is missing; it is **not an actual variable set to `"(absent)"` by Compose**.

### Verify Keys Are Truly Absent

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  exec api python -c \
  'import os; print("present" if "FEATURE_FLAG" in os.environ else "absent")'

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  exec api python -c \
  'import os; print("present" if "LEGACY_ENDPOINT" in os.environ else "absent")'
~~~

Why not use `[ -z "$FEATURE_FLAG" ]`? Because an **absent key** differs from a key **present with an empty string**. When fixing security configs, distinguish the two clearly.

### Verify Port 18080 No Longer Belongs to the API

Instead of only running `curl` on the old port, inspect container `.NetworkSettings.Ports` or run:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a
~~~

If something still responds on `18080`, it may be **another process/container** using that port. Never assume it is the current API without checking ownership.

### Verify Mounts and Networks

Grab the new API ID and inspect `Mounts` and `NetworkSettings.Networks` as in Section 13. Expect only `/app/server.py` bind and `/var/cache/api` mount, with `/var/legacy` gone; networks include `app_net` and `metrics_net`, without `debug_net`.

Do not forget the **DB service**: `db` still needs `app_net` and `db_data` and does not need deleting/recreating just because the API changed. Post-upgrade, run business smoke/integration tests if the real application depends on database schemas.

## 15. Another Trap: Field Removed from Config Yet Resource Lingers on Host

After running `up` with the clean file, you may still see the old named volume or network when listing resources:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=merge-maintenance-lab"

docker network ls \
  --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

This is **not automatically a merge bug**. The final config may have dropped `legacy_logs` and `debug_net`, yet the Engine retains existing resources from the earlier lifecycle. An old volume may hold logs or data needing backup/retention; an old network might still have another container attached.

### Proper Cleanup Order

1. **Prove the final model is clean** via `config` and JSON assertions.
2. **Prove the new API no longer uses the old resources** by inspecting mounts/networks/port bindings.
3. **Inventory owners and related resources**: labels, containers mounting/attaching, data retention, and backups.
4. **Confirm project cleanup authorization** ensuring zero impact on DB.
5. **Remove only specific authorized old objects** using supported Docker tools; never delete "every volume with the project label" blindly.

### Risk of `down --volumes`

The lab has `db_data` storing PostgreSQL data. Running:

~~~bash
docker compose -f compose.yaml \
  -f compose.upgrade.clean.yaml down --volumes
~~~

can delete **named volume `db_data`** and all DB data. This is **not** a way to clean up a post-merge configuration on systems holding data to keep.

Standard `docker compose down` removes project-managed containers and networks while preserving named volumes by default. Still, in production `down` causes downtime; never use it just to clear a lingering port when updating the model and safely recreating the service works instead.

### `--remove-orphans` Is Not a Harmless Cleanup Either

When a model drops an old service while a container in the same project remains, Compose offers `--remove-orphans` to remove containers absent from the file. However, **an orphan could be a live service still handling traffic** omitted due to wrong file selection or profiles. Before running it, confirm the full file set, project scope, and impact—never run it merely to make things "look tidier".

## 16. Subtle Merge Pitfalls Outside the Lab

### 16.1. Omitting a Key in `environment` Does Not Unset It

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
      DEBUG_MODE: "true"
~~~

New override:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: warn
~~~

`DEBUG_MODE` remains `true`. For an API requiring debug off, **this is a security bug**. Use `!reset null`, `!override`, or move debug settings into an opt-in profile/file. If the key must exist as false, write `DEBUG_MODE: "false"` and verify the app parses that string as intended rather than guessing YAML booleans/mappings.

### 16.2. Service `env_file` Differs from CLI `--env-file`

~~~yaml
services:
  api:
    env_file:
      - ./config/api.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

- `services.api.env_file` injects variables **into the container**.
- `docker compose --env-file ./release.env` supplies variables for **Compose interpolation**.
- `environment.LOG_LEVEL` can override `LOG_LEVEL` from the service `env_file`.
- Removing a key from YAML does not prove it is gone if `env_file` still supplies it.
- `docker compose config --no-env-resolution` skips rendering service env-file contents in output; at runtime, the container can still receive those variables.

To prove a key is truly gone, inspect **both the effective model and runtime environment** (non-sensitive keys only). Never dump full `env_file` contents or `printenv` on live systems.

### 16.3. `command` and `entrypoint` Should Not Be Blindly Combined

For these fields, overriding `command` or `entrypoint` **replaces** the old value; two shell commands do not concatenate automatically. When upgrading images with changed entrypoints/CLI flags, review:

~~~yaml
services:
  worker:
    command: ["python", "-m", "worker", "--mode", "new"]
~~~

Do not inspect only the upgrade file while ignoring an inherited `entrypoint` that alters how argv is passed. Also verify `user`, `working_dir`, signal handling, `stop_grace_period`, and binary compatibility in the new image.

### 16.4. `healthcheck.test` Has Specialized Merge Behavior

~~~yaml
services:
  api:
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "print('ok')"
~~~

If an override replaces `healthcheck.test` with a new command while **interval/timeout/retries** stay inherited, the final model may mismatch the new endpoint/latency profile. When changing readiness paths or startup timings, review **the entire healthcheck object**, not just the `test` line.

A command like `python -c "print('ok')"` exits 0 even when the DB is dead; using it in production creates **false healthy states**. Healthchecks must match real service readiness, paired with integration tests.

### 16.5. Legacy `build` Remains When a Later File Only Changes `image`

Suppose a dev base has:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.dev
    image: local/api:dev
~~~

Production file:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:release-42
~~~

The merged result can keep **both `build` and `image`**. When running `up --build` or depending on `pull_policy`/flags, workflows may rebuild from the old context instead of deploying the verified release artifact. Never assume Compose always pulls or builds identically across versions; verify CLI, `pull_policy`, image presence, and flags.

Solution: separate build/dev files from the production base, put artifact digests in release configs, inspect `config`, and avoid accidentally calling `up --build` on rollbacks.

### 16.6. `ports`, `expose`, and `network_mode` Are Not Equivalent

- `ports` publishes container ports to the host.
- `expose` is mainly metadata/internal port documentation; it does not publish host ports.
- Containers on the same network can usually reach any port a process listens on even without `expose`.
- `network_mode: host` and special modes have semantics completely different from user-defined networks; never switch to them just to "fix a port".
- `ports` is not an access-control boundary against other containers on the same network.

When upgrading network segmentation, inspect both **host bindings and network membership**. Dropping a public port does not isolate the API from co-located containers on the same network.

## 17. Sensitive Stale Fields: Secrets, Configs, Privileges, and Routing

Some stale fields are invisible in HTTP responses yet carry higher risk than ports because they widen container privileges.

### 17.1. Secret Grants per Target Can Persist

Base file:

~~~yaml
services:
  api:
    secrets:
      - source: legacy_api_token
        target: legacy_api_token
~~~

Upgrade override:

~~~yaml
services:
  api:
    secrets:
      - source: current_api_token
        target: current_api_token
~~~

If the two grants use different `target` names, the final config can supply **both the old and new secrets**, rather than inferring the new secret replaces the old one. That is why you must audit `services.api.secrets` **post-merge**, not just read the upgrade file.

**Do not copy this snippet directly into the lab**: `legacy_api_token` and `current_api_token` are illustrative identifiers not defined in top-level `secrets`. In real projects, manage secrets via secure sources and inspect grants/targets without ever printing plaintext with `cat` inside containers.

Similarly, `configs` can retain old config targets. If a legacy config file holds an old admin endpoint or certificate, failing to remove it can cause the app to read the wrong configuration.

### 17.2. Mounting the Docker Socket Is a Special Risk

~~~yaml
services:
  worker:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

This may originate from an old lab/debug setup, yet if inherited into production it gives container processes very high control over the Docker Engine. **Never keep a Docker socket mount unless required by a reviewed design with strict access controls.** Putting `read_only: true` on a socket bind mount does not automatically make the Docker API read-only; socket access can still permit write operations over the API.

To remediate, remove the mount from the merged model, recreate the container, and verify live `Mounts`. Never delete the socket file on the host.

### 17.3. `privileged` and Linux Capabilities

If the base enabled `privileged: true`, `cap_add`, or a debug `security_opt`, omitting them in the upgrade file **does not remove them**. Inspect the full merged model and runtime `HostConfig`.

Check:

- `user` and `group_add`: does the new app still run non-root with proper permissions?
- `read_only` root filesystem: compatible with any new write paths?
- `cap_add`/`cap_drop`: any privileges exceeding requirements?
- `security_opt`/seccomp/AppArmor: hardening policies intact?
- Mounts `:rw` vs `:ro`: source paths, targets, and permissions changed?

A healthy container does not prove compliance with **least privilege**.

### 17.4. Routing Labels and Proxy Configuration

An old service may carry:

~~~yaml
services:
  api:
    labels:
      - "traefik.http.routers.old-api.rule=Host('old.example.invalid')"
~~~

This string is **illustrative label syntax**, not guaranteed for every proxy. If an upgrade only adds a new router label without removing the old one, the reverse proxy may keep exposing the old route. Audit `labels` post-merge and active proxy config; never equate deleting Compose `ports` with removing all public ingress routes.

### 17.5. Debug Flags and Sensitive Data

Keys like `DEBUG`, `ADMIN_MODE`, `CORS_ALLOW_ALL`, `ALLOW_INSECURE_HTTP`, or `METRICS_PUBLIC` can linger via mapping merges. No naming convention protects you automatically: **policy must explicitly declare which keys are allowed in production**, and assertions must inspect the final model.

Moreover, `environment` is not suitable for long-term plaintext secrets when a secret manager or Compose secrets fit better. When checking for legacy variables, never dump full `docker compose config --environment` or `docker compose exec env` to public logs. Report **only violating key names**, never sensitive values.

## 18. Maintenance Runbook: Check Before, Deploy After, Verify Runtime

An upgrade should never start with `docker compose up -d` followed by hunting for which ports stayed open. Make **model review** a hard gate before any runtime action.

~~~mermaid
flowchart TD
    A["Lock release/image + config revision"]
    B["Set exact -f / --env-file / -p<br/>and Docker context"]
    C["docker compose config -q<br/>YAML/JSON config"]
    D{"Stale fields remain?"}
    E["Fix base/override/reset<br/>do not delete DB volume"]
    F["Policy assertions<br/>ports/env/mounts/networks/secrets"]
    G{"Model passes?"}
    H["Backup/rollback readiness<br/>old image + DB compatibility"]
    I["docker compose up -d --wait<br/>planned recreate"]
    J["Inspect runtime and tests<br/>API/DB/contract/security"]
    K{"PASS?"}
    L["Record release,<br/>monitor, separate cleanup"]
    M["Investigate and decide<br/>safe rollback/roll-forward"]
    A --> B --> C --> D
    D -->|"Yes"| E --> C
    D -->|"No"| F --> G
    G -->|"No"| E
    G -->|"Yes"| H --> I --> J --> K
    K -->|"Yes"| L
    K -->|"No"| M
~~~

### 18.1. Pre-Upgrade: Record Last-Known-Good

Record:

1. Actual image references/digests of all changing services, not just mutable tags.
2. Git commits or artifact versions of every Compose file, `-f` order, and profiles.
3. Env sources (shell/`.env`/`--env-file` and service `env_file`).
4. Project name/Docker context, published host ports, and networks.
5. Named volumes and DB schema/data compatibility.
6. Secret references (never plaintext values).
7. Healthcheck, business smoke baseline, and error/latency metrics.
8. Rollback window expiration and image retention policy.

**Rolling back old images/configs does not revert PostgreSQL data.** If an upgrade includes breaking migrations, prepare an expand–migrate–contract plan or separate roll-forward/DB recovery path. Never treat `down --volumes` as a rollback step.

### 18.2. Render and Classify Diffs

With baseline and candidate models, inspect **post-render structural diffs** rather than source line diffs alone. Classify changes as:

| Category | Example | Approval |
| --- | --- | --- |
| **Intended** | Python 3.12 → 3.13, port 18080 → 18081 | Release record and tests. |
| **Intended yet risky** | Dropping debug network, changing secret target, DB schema change | Security/compatibility/data plan. |
| **Unwanted** | Both host ports kept, legacy token/flag still present | Block deployment, fix merge. |
| **Unclear** | Added mount/named volume, altered healthcheck/restart | Investigate with owner; never auto-approve. |
| **Potentially destructive** | Changed project name/volume mapping, removing `db_data` | Stop; verify backups and migration plan. |

If using diff tools, avoid saving raw configs with secrets into public artifacts. Extract permitted fields (images, ports, networks, mount targets, env key names) and diff as JSON; store full hashes/config snapshots in restricted security storage if needed for audit.

### 18.3. Recreate Containers Within Exact Scope

In the lab, run only after confirming a clean model:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  up -d --wait api

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a
~~~

In production, run with the approved project and CLI flags, accounting for downtime when a single-replica API recreates. `depends_on` does not guarantee lifelong readiness, and `--wait` does not replace consumer contract tests.

Never pass `up --build` on a release specifying image digests if the goal is deploying the exact verified artifact; and never use mutable tags without registry immutability policies.

### 18.4. Measure Runtime Post-Upgrade

After `up`:

- Match runtime **image ID/digest** against the release record.
- Verify **port bindings** contain no old ports.
- Verify **environment key presence**: old keys are absent, not merely empty strings.
- Verify **mounts**: no Docker socket or legacy paths; new mounts have expected `ro/rw`.
- Verify **network memberships**: only allowed networks.
- Verify **secrets/configs grants**: targets/permissions and files exist in proper scope without printing contents.
- Run **healthchecks + business smoke/integration tests**, especially DB tests.
- Monitor logs/metrics for crashes, retries, or security regressions.
- Record runtime evidence and rollback window closing date.

**Mark the upgrade complete only once all expected evidence passes.** `config -q` passing alone is never enough.

## 19. When Should You Fix the Base Instead of Adding Another Override?

Piling on overrides is a sign configuration is becoming unmaintainable:

~~~text
compose.yaml
compose.dev.yaml
compose.debug.yaml
compose.stage.yaml
compose.prod.yaml
compose.prod-hotfix.yaml
compose.prod-hotfix-2.yaml
~~~

If every cleanup of a stale field adds a new file, operators lose track of which combination is canonical. At that point, **refactoring the source** beats scattering `!reset`/`!override` everywhere.

### A Healthier Structure

- **Minimal base:** services, networks, volumes, and secret references needed in every environment.
- **Dev-only overrides:** source bind mounts, debuggers, host ports, build contexts, verbose logging, test profiles.
- **Production release config:** image digests, tested ingress and security policies, inheriting zero debug services.
- **Config schema/allowlist:** published list of allowed variables/mounts/ports/networks.
- **Release-specific snapshot:** reproducible image + Compose/config version pair for rollback.

For example, `!override` isn't needed at all if `compose.yaml` never included `debug_net` or `legacy_logs`—only the dev file adds them, and production never loads the dev file.

### When Is `!override` Still a Good Choice?

- A shared base file cannot be refactored immediately.
- Laptop/runner/host CLIs are uniform and support `!override`.
- Replacing the entire `ports`/`volumes`/`networks` list is deliberate.
- Reviewers understand every kept item/key must be re-declared.
- CI assertions block accidental omission of DB hosts, secret grants, mounts, or logging.

### When Should You Split Out a Standalone Release Compose File?

If production topology, secrets, image policies, and permissions diverge widely from dev, a single rendered/approved release file can be easier to audit than a chain of six overlays. Still, preserve source/versions/manifests for rollback and avoid editing generated files outside controlled processes.

## 20. Symptom-Based Troubleshooting for Merge and Upgrade Bugs

| Symptom | Common Cause | Evidence to Inspect |
| --- | --- | --- |
| Old host port still active post-upgrade | `ports` merged with distinct unique keys | `config.ports`, inspect container ID bindings. |
| `config -q` PASSES yet policy fails | Valid syntax yet legacy fields remain | JSON assertions and review. |
| `FEATURE_FLAG` present despite override omission | `environment` merges by key | `config.environment`, `exec` check specific key. |
| `LEGACY_ENDPOINT` absent in YAML yet present at runtime | Inherited from base or service `env_file` | Inspect all sources and final model. |
| `/var/legacy` mount still exists | `volumes` merges by distinct target | `config.volumes` and `inspect Mounts`. |
| API has both `debug_net` and `metrics_net` | `networks` list was not replaced | `config` and `inspect Networks`. |
| Top-level `debug_net` remains after service drops it | Declaration still sits in base | `config.networks` and file order. |
| Old volume remains on disk despite clean config | Volume lifecycle is independent of containers | `docker volume ls`/inspect owner; never delete blindly. |
| API sees "empty" DB after upgrade | Changed project name/volume mapping | `-p`, container mount targets, and labels. |
| Parser rejects `!override` | CLI older than support floor | `docker compose version`, fallback refactor. |
| Clean `config` yet container keeps old port/env | Not recreated; only edited file or ran `restart` | ID and runtime inspect; run `up` with exact flags. |
| New API unhealthy after cleaning env | `!override` accidentally dropped `DB_HOST`/`DB_PORT` | Verify full env allowlist, health/logs. |
| PostgreSQL healthy yet API fails business calls | Health tests TCP/connectivity, not SQL app contract | Integration/SQL/consumer tests. |
| Host reports port already allocated | Another project/container holds port | `ps`, bindings, and host process ownership. |
| API fails to start after Python image change | Dependencies/code incompatible with new interpreter | Logs, image ID, unit/integration tests. |
| `up --build` unexpectedly builds dev code | `build` remained inherited in model | `config.services.api.build`, release policy. |
| Debug/admin service appears in prod | Wrong profile/file selection | `--profile`, `config --services`, deploy command. |
| Old secret still granted | New secret grant target did not remove old grant | `config.services.api.secrets`, permission review. |
| Reverse proxy still routes old domain | Old routing labels merged/kept | Rendered labels and active proxy config. |
| Container lost debug net yet holds high host privileges | `privileged`/`cap_add`/socket mount remained | Compose + runtime security settings. |
| Image tag matches yet artifact bytes wrong | Mutable tag or changed pull policy | Digest/ID vs. release record. |
| External network vanished after file edit | List replacement dropped required network | `config`/membership, topology contract. |
| CI PASSES on laptop yet fails on runner | Different CLI version, shell env, context, project | Print versions/args; audit runner config. |
| Hard to reason about stacked files | Base/override lacks clear dev/prod split | Refactor file ownership, release snapshots. |

### Investigation Decision Tree

~~~mermaid
flowchart TD
    S["Suspected wrong upgrade configuration"]
    A["Verify -f / -p / env / context"]
    B["config -q and config JSON"]
    C{"Legacy fields in model?"}
    D["Fix override/reset/base design"]
    E["Inspect container image/env/<br/>ports/mounts/networks"]
    F{"Runtime matches model?"}
    G["Planned up -d/recreate"]
    H["Health + security + business tests"]
    I{"All PASS?"}
    J["Record release, monitor, separate cleanup"]
    K["Investigate compatibility/<br/>rollback or roll-forward"]
    S --> A --> B --> C
    C -->|"Yes"| D --> B
    C -->|"No"| E --> F
    F -->|"No"| G --> E
    F -->|"Yes"| H --> I
    I -->|"Yes"| J
    I -->|"No"| K
~~~

Never fix at the wrong layer: if the model carries legacy `FEATURE_FLAG`, do not tweak networking to "stop debug logs". If the model is clean yet runtime is stale, stop adding overrides and check container lifecycle. If runtime matches yet the app errors, inspect code compatibility, DB schema, and external dependencies.

## 21. Limited Cleanup and Rollback on a Single Host

In the lab, if you tested the clean upgrade and want to return to **base v1**, re-render and apply:

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml up -d --wait api
~~~

This selects Python 3.12 and the legacy base config again to demonstrate **API image/config** rollback. It does not roll back PostgreSQL volumes/data or revert external side effects. In real operations, revert to an older release only if schema/data/secrets remain compatible and the old image is preserved under an evidenced digest/ID.

When finished with the lab, stop containers/networks for the project:

~~~bash
docker compose -f compose.yaml down
docker volume ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

By default, `down` does not delete named volumes. `db_data` containing PGDATA persists and will be reused if the project restarts with the same volume name. Legacy volumes absent from the final file also remain on the Engine and should be inventoried separately.

**Never use `down --volumes` to handle leftover merge fields** when valuable data exists. Wiping the lab is appropriate only after confirming project name, disposable volumes, and acceptable data loss. On shared hosts, never run `docker system prune -a --volumes` as a generic "post-upgrade cleanup".

### Must You Re-Audit Old Fields After a Rollback?

Yes. Reverting to base v1 because Python 3.13 broke brings back v1's legacy fields **per the selected v1 release**. That might be temporarily acceptable or now violate security policies. A rollback can restore functionality while **re-opening old access/secret surfaces**; document the risk decision and prepare a hotfix/roll-forward path.

## 22. Merge Audit Checklist Before Every Maintenance Window

~~~text
[ ] Verify Docker context/Engine and project name (-p/name).
[ ] Record exact -f order, profiles, and --env-file for deployment.
[ ] Docker Compose CLI/Engine supports all required attributes and YAML tags.
[ ] Render config -q and interpolated config on the target runner/host.
[ ] Validate final model with JSON assertions, not raw YAML source diffs alone.
[ ] Image references/digests match approved release.
[ ] No build contexts/dev Dockerfiles inherited into production.
[ ] Command, entrypoint, working_dir, and user match the new image.
[ ] No debug env, legacy endpoints, or old credential variables remain.
[ ] Distinguish absent environment keys from empty strings.
[ ] Host ports and host IP bindings match allowlist; no old ports left open.
[ ] DB/brokers publish no unintended host ports.
[ ] Mount targets/sources/ro-rw accurate; no Docker socket/debug mounts kept.
[ ] Network membership accurate; no unneeded debug/external networks remain.
[ ] Secret/config grants assign only right targets to right services.
[ ] Top-level volumes/networks hold no obsolete declarations.
[ ] PostgreSQL volumes/data preserved safely, untouched by cleanup.
[ ] Healthcheck.test/start_period/interval/retries suit the new version.
[ ] depends_on is not mistaken for database integration testing.
[ ] Logging policy and retention will not fill host disks.
[ ] Privileged/capabilities and resource limits reviewed.
[ ] Ingress/proxy labels keep no legacy hostnames or backends.
[ ] Debug/test profile services are not accidentally enabled.
[ ] Previous release image/config and compatible data plan ready for rollback.
[ ] Recreate/downtime, graceful shutdown, and monitoring planned.
[ ] Post-up: inspect image, bindings, mounts, networks, env allowlist.
[ ] Health, SQL/consumer contract, integration, and security tests PASS.
[ ] Record release log, expected/actuals, approvals, and timestamps.
[ ] Old resource cleanup handled under a separate procedure.
~~~

### Why Must This Checklist Still Run on the Target Environment?

Even when CI PASSES, differences can exist between a laptop and production: Docker Compose version, Docker Engine, rootless mode, registry credentials, shell env, firewalls, Docker context, or image caches. Always **verify the merged configuration on the target deploy environment**, then verify runtime after `up`. A passing `config -q` never substitutes for real application, security, or data-state checks.

A Compose change **is never just editing a few YAML lines**: it can recreate containers, alter ports, mounts, or networks, and disrupt in-flight requests. Maintenance demands release control, backup/rollback planning, and post-deployment observation, especially when the stack holds persistent databases.

## 23. Practice Exercises

**Exercise 1 — Mapping inheritance.** Base declares `APP_MODE=legacy`, `FEATURE_FLAG=true`, `DB_HOST=db`; override sets only `APP_MODE=upgraded`. Write the final environment model and explain why `FEATURE_FLAG` persists.

**Exercise 2 — Port uniqueness.** Base publishes `127.0.0.1:18080:8000`, upgrade adds `127.0.0.1:18081:8000`. Why can both mappings remain? Which fields form the port's identifying key?

**Exercise 3 — Mount targets.** Base mounts `legacy_logs:/var/legacy`, upgrade adds `cache_data:/var/cache/api`. Why do both usually stay in the model? When are two mounts considered the same target?

**Exercise 4 — Network membership.** Base attaches `app_net` and `debug_net`, upgrade adds `metrics_net`. Predict which networks remain attached to the API and explain the risk of stale networks.

**Exercise 5 — Build the lab.** Create `compose.yaml`, `compose.upgrade.yaml`, `compose.upgrade.clean.yaml`, `app/server.py`, `.env`, and the secret file. Run `config -q` with the exact file order.

**Exercise 6 — Baseline runtime.** Start base v1, query `/info` on port 18080, record Python version, `FEATURE_FLAG`, existing mount paths, and active networks.

**Exercise 7 — Unclean upgrade.** Apply the unclean upgrade file and check whether ports 18080/18081, `LEGACY_ENDPOINT`, `legacy_logs`, and `debug_net` persist.

**Exercise 8 — Config syntax vs. policy.** Why can `config -q` PASS even though `FEATURE_FLAG=true` and port 18080 remain? Write three assertions enforcing upgrade requirements.

**Exercise 9 — `!override`.** Use the clean file and confirm only port 18081, the env allowlist, cache mount, and app/metrics networks remain. Why did `DB_HOST`/`DB_PORT` need re-declaring?

**Exercise 10 — `!reset`.** Write an override using `FEATURE_FLAG: !reset null` and `ports: !reset []`. How would you still publish a new host port if needed?

**Exercise 11 — Absent key vs. empty string.** Compare `FEATURE_FLAG: ""`, an undefined variable, and custom tag reset. Write a Python check testing membership in `os.environ`.

**Exercise 12 — JSON policy.** Use `config --format json` and `jq -e` to assert that `LEGACY_ENDPOINT`, `/var/legacy`, `debug_net`, and the old published port are all absent.

**Exercise 13 — Runtime inspect.** Fetch the API container ID and read `.Image`, `NetworkSettings.Ports`, `Mounts`, and `NetworkSettings.Networks`. Where can runtime differ from the model before recreation?

**Exercise 14 — Restart.** Edit YAML only and run `restart api`. Why won't environment/ports/mounts necessarily change? Which operation applies new container creation configs?

**Exercise 15 — Volume still on host.** After clean upgrade, `legacy_logs` still shows in `docker volume ls`. Is this necessarily a merge bug? How must ownership, data, and consumers be verified before cleanup?

**Exercise 16 — Protecting PostgreSQL.** Why is `docker compose down --volumes` not the way to clean up a legacy volume? Describe the danger to `db_data`.

**Exercise 17 — Wrong project.** An operator upgrades with `-p merge-upgrade-v2` instead of the original project. Why might the DB look empty? How do you verify the right project/volume?

**Exercise 18 — Shell override.** `.env` sets `NEW_API_PORT=18081` while the shell exports `NEW_API_PORT=18082`. Which value usually wins interpolation? How do you verify and safely restore the shell?

**Exercise 19 — Service `env_file`.** `LEGACY_ENDPOINT` is absent from `environment` yet still supplied by a service `env_file`. Why must both model and runtime be inspected?

**Exercise 20 — Secret targets.** Base grants `legacy_api_token`, upgrade grants `current_api_token` with a different target. What can remain post-merge? How do you audit grants without printing plaintext?

**Exercise 21 — Build/image.** Dev base includes `build: ./api`, production override updates only `image`. Why can `up --build` yield an unintended artifact? Propose a cleaner dev/prod separation.

**Exercise 22 — Healthcheck.** A new release swaps `healthcheck.test` while keeping overly short `interval`/`timeout` from base. Describe risks of false healthy, false unhealthy, and log noise.

**Exercise 23 — Docker socket.** Bind mount `/var/run/docker.sock:/var/run/docker.sock` lingers from debugging. Why doesn't marking the mount read-only guarantee safety? How do you remove it from both model and runtime?

**Exercise 24 — Routing labels.** An old reverse proxy router label remains in `config.labels`. Why doesn't removing a `ports` mapping guarantee the public route is gone?

**Exercise 25 — Mutable tag.** `image: app:stable` text stays unchanged while the image ID shifts between deploys. Distinguish model text from artifact provenance and recommend digest pinning.

**Exercise 26 — CLI version.** Laptop supports `!override` while CI runner reports an unknown tag. Outline three paths: tested CLI upgrade, base refactor, or full standalone release Compose file.

**Exercise 27 — Orphan cleanup.** A debug container in the same project drops out of the final model. Why must `--remove-orphans` be reviewed before running on a multi-service host?

**Exercise 28 — Security policy.** Design a CI allowlist forbidding `privileged: true`, host Docker socket mounts, debug/admin profiles, public DB ports, and legacy secret grants. Separate static config checks from runtime checks.

**Exercise 29 — Rollback.** Upgrading to Python 3.13 breaks a dependency. How do you revert to evidenced v1 release image/config without losing `db_data`? What if a migration broke v1 compatibility?

**Exercise 30 — Runbook.** Write a maintenance runbook covering: verifying context/project/files, rendering model, classifying diffs, policy assertions, backups, `up`, runtime inspect, business/security tests, rollback decisions, and separate cleanup.

**Pass criteria:** you accurately predict merge results for environment mappings, ports, volumes, networks, and special fields; use `docker compose -f ... config`, `--format json`, and `!reset`/`!override` where supported; spot stale fields omitted from the upgrade file; inspect runtime after recreation; preserve PostgreSQL data; and enforce final-model checks in CI before release.

## Key Takeaways

**During Docker Compose maintenance or upgrades, a new override file does not automatically clear all old configurations.** Environment mappings can retain legacy variables; ports can retain multiple host bindings; volumes merge by mount target; and networks, secrets, configs, and routing labels also require auditing. Preserve **the exact file order, project, profiles, env sources, and Docker context** when running `docker compose config`. Use JSON assertions against unsuitable fields; when full attribute replacement is needed, use `!override`/`!reset` on compatible CLIs or redesign base/overrides. After `up`, cross-check images, env, ports, mounts, networks, and live behavior; **`restart` does not apply a new model to existing containers**. Dropping a reference from Compose does not delete existing volumes/networks: **never use `down --volumes` to tidy up an upgraded configuration if PostgreSQL still holds data to preserve**.
