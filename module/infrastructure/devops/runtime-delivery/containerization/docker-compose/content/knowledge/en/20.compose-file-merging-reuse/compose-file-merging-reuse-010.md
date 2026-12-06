# Reading the Final Configuration to Verify Results Instead of Guessing from Individual Files

## 1. The Problem: Reading Two Files Separately Does Not Tell You What Compose Will Run

In a Docker Compose project, you might have a base file `compose.yaml`, a developer file `compose.dev.yaml`, and a CI file `compose.ci.yaml`. One person reads each file and assumes: "The dev file comes later, so all base fields get replaced." Another thinks: "All lists simply concatenate." **Both assumptions are overly simplistic.**

For example, the base file declares:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8090:80"
    environment:
      APP_MODE: base
      LOG_LEVEL: info
```

Additional file:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:8091:80"
    environment:
      APP_MODE: development
```

When you run:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

the result is normally not "only port 8091, only `APP_MODE`." Under **Compose configuration merge rules**, both distinct host ports can coexist, `APP_MODE` takes the later file's value, and `LOG_LEVEL` stays from the earlier file.

This is the focus of **"Reading the Final Configuration to Verify Results Instead of Guessing from Individual Files"** in the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module. In multi-container stacks with networks, volumes, environment variables, healthchecks, and secrets, misguessing merged configurations can cause:

- Unintentionally publishing extra host ports, widening exposure for databases or APIs.
- Injecting wrong variables into containers, targeting the wrong database or running with wrong environment settings.
- Replacing a data path's mount source so containers see a different dataset.
- Accidentally retaining `depends_on`, healthchecks, or restart policies from the base file.
- Running CI on a project/config different from what was validated, creating hard-to-reproduce bugs.

**Learning objectives:**

1. Know **which files participate**, their `-f` order, and how paths resolve.
2. Distinguish merging of **mappings**, **scalars**, **ordinary sequences**, **sequences with uniqueness rules**, and specially replaced fields.
3. Inspect the final model via `docker compose config` instead of reading raw YAML sources alone.
4. Recognize variable interpolation, `env_file`, profiles, networks/volumes, and reset/override tags.
5. Distinguish the **final Compose model** from **running container state**, then verify via `ps`, `port`, `inspect`, `logs`, and application tests.
6. Build a reproducible preflight workflow for dev, integration testing, and single-host deployment.

> **Core principle:** Treat **`docker compose ... config` run with the exact full parameters of the intended operation** as the authoritative evidence of the *merged and processed Compose configuration model*. Yet remember it does not replace runtime and resource verification after `up`.

## 2. Map of How Compose Forms the Effective Configuration

A useful mental model:

```mermaid
flowchart TD
    A["Select file set and exact order<br/>-f compose.yaml -f compose.dev.yaml"] --> B["Interpolate variables per file<br/>shell / .env / --env-file"]
    B --> C["Apply Compose merge rules<br/>mappings, scalars, sequences, unique keys"]
    C --> D["Resolve / normalize model<br/>paths, networks, volumes, services..."]
    D --> E["docker compose config<br/>Final model to inspect"]
    E --> F["docker compose up / run / build"]
    F --> G["Docker Engine creates resources<br/>Containers / networks / volumes / ports"]
    G --> H["Observe runtime<br/>ps / port / inspect / logs / healthcheck"]
```

Distinguish the layers:

| Layer | Verification Question | Tool |
| --- | --- | --- |
| Inputs | **Which files, and in what order** am I passing? | Check the CLI command itself or `COMPOSE_FILE` |
| Interpolation | From which source does `${APP_MODE:-dev}` resolve? | Check shell, `--env-file`, `config` |
| YAML merging | Did `ports` append or replace? Which `environment` keys stayed? | **`docker compose config`** |
| Normalized model | What are mount sources, networks, project name, healthcheck? | `config`; sometimes `--format json` |
| Apply | Were containers recreated? Was the new image used? | `up`/`build`/`pull` with exact same parameters |
| Runtime | Actual ports, actual mounts, actual env, actual readiness? | `ps`, `port`, `inspect`, `exec`, `logs` |

**Not everything in the second file "completely overwrites" the first.** Compose applies field-specific rules. Verify against final output rather than interpreting YAML shapes manually.

### 2.1. `config` Does Not Start the Stack

The command:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

reads, validates, interpolates, merges, and prints the model. It **does not** mean Compose has:

- Pulled or built images.
- Created containers or attached volumes.
- Successfully bound ports on the host.
- Proven secret files or bind-mount sources actually work at runtime.
- Executed healthchecks or confirmed API/database readiness.

If `config` succeeds yet `up` fails with "port already allocated" or a missing bind-mount file, there is no contradiction: the model can be valid while conflicting with **actual host state**.

## 3. Which Files Are Selected, and What Does Order Mean?

### 3.1. Declaring Files Explicitly with Multiple `-f` Flags

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

The **first** file is the base; **later** files apply per merge rules and can replace or merge corresponding fields. Reversing the order can change the result:

```bash
# Not necessarily equivalent to the previous command!
docker compose -f compose.dev.yaml -f compose.yaml config
```

For instance, `environment.APP_MODE` in the last file can overwrite earlier values. Furthermore, an override file is often **not self-contained** (having only partial fields), so reversing order can break paths or yield unexpected models.

**Recommendation:** write preflight and apply commands with the **exact same `-f` set, order, `-p`, profiles, and env sources**. Never verify base+dev and then deploy base+prod.

### 3.2. Compose Auto-Discovers Base and Default Override Files

In many projects, when `-f` is omitted and `COMPOSE_FILE` is unset, Compose locates a standard file like `compose.yaml` and can auto-load a conventional override file like `compose.override.yaml` in supported locations.

This means:

- `docker compose config` without `-f` may pick **a different file set** than `docker compose -f compose.yaml config`.
- A leftover `compose.override.yaml` in the workspace can alter results even if you only looked at `compose.yaml`.
- Custom-named files like `compose.dev.yaml` are **not automatically loaded** just for sitting in the same directory; they must be specified via CLI/configuration mechanisms.

If results differ between a bare command and an `-f` command, check **which file set was loaded** rather than blaming Docker Compose for "inconsistent merging."

### 3.3. `COMPOSE_FILE` and `-f`

The `COMPOSE_FILE` variable can specify a Compose file list instead of repeating `-f` on every command. When the CLI passes `-f` explicitly, treat that as the command's file selection and verify interaction/precedence in your environment.

Configuring CI via environment variables can be harder to audit than explicit `-f` flags. When investigating issues, record the **exact command**, `COMPOSE_FILE` value, project name, and working directory. Never use `config` output captured in shell A to claim what a stack run from shell B will do.

### 3.4. Project Name Is Part of the Context

Example:

```bash
docker compose -p merge-reading-lab -f compose.yaml -f compose.dev.yaml config
```

`-p` sets the project name, affecting default names of Compose-managed resources (containers, networks, volumes). It takes high precedence over `name:` inside the model. However, `-p` **does not alter merge rules** like `ports` merging.

Do not assume every resource is automatically isolated by project if YAML hardcodes `name:` or sets `external: true` on networks/volumes. Check both the model and actual resource names.

## 4. Merge Rules You Must Know to Read Output Accurately

### 4.1. Mappings: Merged by Key, Matching Keys Replaced

Example:

```yaml
# Base file
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
```

```yaml
# Later file
services:
  api:
    environment:
      APP_MODE: development
      FEATURE_FLAG: "true"
```

After merging, the service configuration is equivalent to:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: info
      FEATURE_FLAG: "true"
```

`LOG_LEVEL` stays because the later file **did not delete that key**. `APP_MODE` takes the later value because keys matched. Mappings like `labels` and many attribute groups behave similarly.

**Warning:** setting `environment: {}` in a later file does not necessarily delete variables from earlier files. When you need to clear part of a configuration, use a supported reset/override mechanism and verify via `config`.

### 4.2. Scalars: Later Value Usually Replaces Earlier Value

For single-value fields like `image`, `restart`, or `mem_limit`, the later file's value replaces the earlier value under merge rules.

```yaml
# Base
services:
  web:
    image: nginx:stable-alpine
    restart: "no"
```

```yaml
# Override
services:
  web:
    restart: unless-stopped
```

Final output shows `restart: unless-stopped`. You do not need to delete `web` and redeclare all other fields.

### 4.3. Ordinary Sequences: Usually Append

List fields can **append** elements from later files. Still, do not generalize to "every sequence concatenates verbatim": some item types follow uniqueness rules, and some fields are replacement exceptions.

For example, `dns` and several other lists append values; exact deduplication, ordering, and normalization depend on Compose's rules for each field.

### 4.4. `ports`: Uniqueness Rules Mean "New Port Does Not Automatically Overwrite Old Port"

Example:

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8090:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8091:80"
```

The two mappings have **different host ports**, so the result can **retain both**. Compose treats a port mapping as a resource keyed by properties such as `ip`, `target`, `published`, and `protocol`; entries with different keys do not replace one another simply because both target container port 80.

**Security consequence:** someone writing a dev file thinking they "changed port 8090 to 8091" may have **published 8091 while leaving 8090 open**. In production, the same mistake can expose extra host ports for APIs or databases. Always inspect `services.web.ports` in the final output.

### 4.5. `volumes`: Entries Sharing a Mount Target Key by `target`

```yaml
# Base
services:
  web:
    volumes:
      - base_cache:/var/cache/nginx
```

```yaml
# Override
services:
  web:
    volumes:
      - dev_cache:/var/cache/nginx
```

These are two volume mounts sharing **`target` `/var/cache/nginx`**. Under volume-mount uniqueness rules, the later entry can replace the earlier source at that same target. The container sees **`dev_cache`** at that path, not two mounts stacked uselessly on one destination.

Data implications:

- `base_cache` may **still appear** in the top-level model, even though `web` no longer mounts it at that target after the override.
- Not seeing old data inside the container **does not prove the old volume was deleted**.
- Never run `down --volumes` to "fix" missing data; inspect live mounts and check backups first.

Target-based uniqueness also matters for bind mounts and file configs; inspect actual types and sources after merging rather than eyeballing two source lines.

### 4.6. `command` and `entrypoint` Are Special Replacement Fields

Example:

```yaml
# Base
services:
  job:
    command: ["sh", "-c", "echo BASE"]
```

```yaml
# Override
services:
  job:
    command: ["sh", "-c", "echo DEV"]
```

The result is not a 6-element list combining both commands. **`command` is replaced by the later file's command**. `entrypoint` shares this special replacement behavior. For `healthcheck.test`, the test command is replaced by the later declaration while other healthcheck attributes merge by key.

If your app runs the wrong PID 1 or the healthcheck runs an old command, inspect the **final model** before editing your Dockerfile.

### 4.7. Quick Reference Summary

| Group | Examples | Typical Predicted Outcome |
| --- | --- | --- |
| Mapping | `environment`, `labels` | Merge by key; matching keys take later value |
| Scalar | `image`, `restart` | Later file's value replaces earlier |
| Ordinary sequence | Selected list fields | Can append per field rules |
| Unique sequence | `ports` | Keyed by uniqueness; different host ports can coexist |
| Unique sequence | `volumes` | Keyed by mount target; matching target can swap source |
| Special replace | `command`, `entrypoint`, `healthcheck.test` | Takes entire later value; command arrays do not concatenate |
| Reset/override | YAML tags `!reset`, `!override` if supported | Intentionally clears or replaces an entire section |

**This table is a mental framework only.** Other fields like `secrets`, `configs`, `devices`, `networks`, and `depends_on` have their own rules; never extrapolate from a single row. When data or security is affected, inspect normalized output from your actual Compose version.

## 5. Lab: Merging Base + Dev and Inspecting Final Model with `config`

This lab uses real images `nginx:stable-alpine` and `busybox:1.36`. You will create:

- `compose.yaml`: base file with `web` service and `smoke` job.
- `compose.dev.yaml`: specifying only dev changes/additions.

No real database or secrets are needed. A named volume is included solely to observe mount sources; do not store important data in it.

### 5.1. Preparation

Prerequisites:

1. Docker Compose V2 installed.
2. Create a **dedicated lab directory**, e.g., `compose-merge-reading-lab/`.
3. To run containers after config verification, Docker Engine must be running and able to pull those two images.
4. Host ports `127.0.0.1:8090` and `127.0.0.1:8091` must be free; if occupied, pick another pair and update both files consistently.
5. Do not reuse project name `merge-reading-lab` if another stack on the same Engine already uses it.

**Never run `down --volumes`** to clean up a lab until you confirm which project owns the data.

### 5.2. `compose.yaml` — Base Configuration

```yaml
services:
  web:
    image: nginx:stable-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    ports:
      - "127.0.0.1:8090:80"
    volumes:
      - site_cache:/var/cache/nginx
    networks:
      - frontend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 10s
      timeout: 3s
      retries: 5
    restart: "no"

  smoke:
    image: busybox:1.36
    command: ["sh", "-c", "echo BASE_SMOKE; wget -qO- http://web:80/"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend
    restart: "no"

networks:
  frontend:

volumes:
  site_cache:
```

Explanation:

- `web` is Nginx listening on container port 80, mapped to loopback host port 8090.
- `site_cache` is a named volume mounted at `/var/cache/nginx`.
- The healthcheck runs inside the Nginx container hitting port **80**, not host port 8090.
- `smoke` is a finite BusyBox job fetching `web:80` via service DNS on `frontend`.
- `depends_on: service_healthy` tells Compose to start `smoke` after `web` passes its healthcheck, without guaranteeing downstream business logic succeeds.
- `APP_MODE` and `LOG_LEVEL` illustrate merging only; default Nginx does not alter behavior based on these arbitrary variables.

### 5.3. `compose.dev.yaml` — Dev Additions

```yaml
services:
  web:
    environment:
      APP_MODE: development
      DEV_TRACE: "true"
    ports:
      - "127.0.0.1:8091:80"
    volumes:
      - dev_cache:/var/cache/nginx
    healthcheck:
      interval: 2s

  smoke:
    command: ["sh", "-c", "echo DEV_SMOKE; wget -qO- http://web:80/"]

volumes:
  dev_cache:
```

Notice it **omits** `image`, `networks`, and `depends_on`. Compose does not treat this as an independent service; those fields come from base unless overridden by the merge.

### 5.4. Inspect Effective Configuration Without Creating Resources

Run inside the lab directory:

```bash
# Validate structure after interpolation, merge, and normalization
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --quiet

# Print final model (normalized YAML)
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config
```

The first validates processing; the second lets you **read every final field**.

Optional JSON output:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --format json
```

JSON helps when programmatically inspecting keys like `services.web.environment`, `services.web.ports`, `services.web.volumes`, and `services.web.healthcheck` without grepping YAML text. Fields may expand from shorthand into canonical long forms.

In PowerShell 5.1, you can pipe **command output** to `ConvertFrom-Json` for structured querying; in bash, use an appropriate JSON tool, though this lab requires no tools beyond Docker Compose.

### 5.5. Predict, Then Compare Every Field

**Expected answer table** (exact byte-for-byte YAML formatting is not required as ordering/normalization varies by version):

| Field in Final Model | Expected Value | Rule |
| --- | --- | --- |
| `services.web.image` | `nginx:stable-alpine` | Dev did not change image |
| `services.web.environment.APP_MODE` | `development` | Matching mapping key, later file wins |
| `services.web.environment.LOG_LEVEL` | `info` | Base-only key preserved |
| `services.web.environment.DEV_TRACE` | `"true"` | New key added |
| `services.web.ports` | **Two mappings:** host 8090→80 and 8091→80 | Distinct published ports coexist |
| `services.web.volumes` at `/var/cache/nginx` | Source is **`dev_cache`** | Unique key by target, later file swaps source |
| `services.web.healthcheck.interval` | `2s` | Later file overrides scalar |
| `services.web.healthcheck.test` | `wget` command from base | Later file did not redefine test |
| `services.web.healthcheck.timeout` | `3s` | Inherited from base |
| `services.smoke.command` | `DEV_SMOKE` then `wget` | Command replaced completely |
| `services.smoke.depends_on.web.condition` | `service_healthy` | Dev did not alter dependency |
| `services.web.networks` | Includes `frontend` | Network inherited |

**Most important takeaway:** the dev file has only `ports: ["127.0.0.1:8091:80"]`, yet **does not delete** base port 8090. If the intent was to *replace* the host port, that overlay design has a bug that needs fixing.

### 5.6. Re-Check with File Order Reversed

Run `config` only, **do not `up`**:

```bash
docker compose -p merge-reading-lab \
  -f compose.dev.yaml -f compose.yaml config
```

In this order, `APP_MODE` reverts to `base`, `healthcheck.interval` to `10s`, and `smoke.command` to `BASE_SMOKE` because base applies last. Unique sequences still merge according to their own rules.

**Never treat reversing file order as an environment deployment strategy.** Overrides are authored against base structures; improper ordering yields confusing configs or broken paths. This step simply proves **order matters**.

### 5.7. Do You Always Need to Run Containers to Verify the Model?

To verify merge rules, **`config` is sufficient**—no containers, networks, or volumes need to be created. For additional hands-on verification when your Engine is running:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml \
  up -d --wait web

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps

# From the Docker host itself, test both host ports
curl -sS http://127.0.0.1:8090/
curl -sS http://127.0.0.1:8091/
```

Both URLs should return Nginx's default welcome page because both host ports map to **the same container port 80**. On PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; use `curl.exe` to match the example flags.

On Compose versions lacking `--wait`, run `up -d web` and monitor `ps` and health/logs until `web` is ready.

### 5.8. Internal Job and Live Mount

Once `web` is healthy, run the one-off `smoke` job:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml \
  run --rm --no-deps smoke
```

Expected output contains `DEV_SMOKE` and Nginx HTML. `--no-deps` is appropriate **only because** `web` was already started and verified above; when running the job fresh, omit `--no-deps` so dependencies are managed properly.

To verify the runtime mount rather than relying only on `config`, in bash/zsh:

```bash
cid="$(docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -q web)"

docker inspect --format '{{json .Mounts}}' "$cid"
```

In `.Mounts`, look for `Destination=/var/cache/nginx` and a volume source referencing `dev_cache`. The real volume name may have a project prefix like `merge-reading-lab_dev_cache`. **Do not assume `site_cache` was deleted just because `web` no longer mounts it at that target.**

### 5.9. Clean Up the Right Project

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml down
```

Normal `down` preserves named volumes. Though this lab holds no business data to protect, **never pass `down --volumes` out of reflex**, since deleting data is a separate decision. If you experimented with multiple `-f` sets, use the matching file set and project when checking or cleaning resources.

## 6. When You Actually Want to **Clear** or **Completely Replace** a Field

When reading `config` reveals an unwanted leftover value, sometimes the real goal is to **reset** or **completely replace** a list rather than merge.

### 6.1. `!reset`: Reset a Field to Empty

Suppose an overlay wants to strip all host ports from a service:

```yaml
services:
  web:
    ports: !reset []
```

Intent is resetting `ports` to an empty list after merge; this is handy in CI when test runners share the Compose network and **do not need published host ports**.

Note that `!reset` is a Compose-specific YAML syntax feature, not standard YAML understood by every tool. Check your **Compose CLI version** and run `docker compose config` to confirm the final output truly omits host ports.

### 6.2. `!override`: Completely Replace a Field, Including Lists

On Compose V2 supporting `!override` (introduced in the Compose V2 line starting in **2.24.4**), you can specify:

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8091:80"
```

When supported, the intent is keeping **only port 8091→80** instead of appending alongside 8090. Older versions will error in `config`. Never introduce new tags into production stacks before verifying the target environment's Compose version.

### 6.3. Be Careful When Resetting Other Fields

`ports`, `environment`, `volumes`, `secrets`, and `depends_on` affect multiple layers:

- Clearing port mappings can stop Docker host tools from reaching the API.
- Clearing environment variables can make apps fall back to wrong defaults.
- Clearing mounts can send new writes into the container's writable layer instead of a persistent volume.
- Clearing secret mounts can crash application startup.
- Clearing dependencies/healthchecks can introduce race conditions.

**Safe workflow:** clarify intent → edit overlay → run `config` on the exact file set → compare every critical field → only then run `up` and smoke tests. If swapping a database mount source, check data and backup/rollback plans first.

### 6.4. Do Not Force Merges by Accidentally Stripping Base Keys

Some people edit the base file to drop ports or dev volumes, breaking other environments in the process. When feasible, keep base minimal with **shared, safe defaults**, and put environment-specific published ports and bind sources in dedicated files. That minimizes how much needs resetting after merge.

## 7. Variable Interpolation Happens Before Files Are Merged

This is one of the hardest behaviors to spot when reading raw YAML alone.

### 7.1. Each File Interpolates Against Variable Sources

Base example:

```yaml
services:
  api:
    environment:
      API_MODE: "${API_MODE:-base}"
```

Dev file:

```yaml
services:
  api:
    environment:
      API_MODE: "${API_MODE:-development}"
```

When the shell **leaves `API_MODE` unset** (and no other interpolation source exists), base interpolates to `base` and dev to `development`; merging then picks `development` because dev overrides the same key.

However, if the invoking shell sets:

```bash
export API_MODE=production
```

then **both files** interpolate `API_MODE=production` before merging. The final result is `production`—**not `development`**—even though the dev file comes last.

In PowerShell:

```powershell
$env:API_MODE = "production"
```

When testing, use a clean terminal and inspect whether shell vars, `.env`, or `--env-file` affect the outcome. **Never infer final values solely from the fallback inside `${VAR:-default}`.**

### 7.2. `--env-file` Differs from Service `env_file:`

Suppose you have `values.dev.env`:

```dotenv
APP_MODE=development
LOG_LEVEL=debug
```

CLI:

```bash
docker compose --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

`--env-file` supplies sources for **interpolating Compose expressions**. It **does not inject every key in the file into containers**. For a variable to appear at runtime, the service config must use `environment`/`env_file` or an appropriate delivery mechanism.

By contrast:

```yaml
services:
  api:
    env_file:
      - runtime.env
```

Service-level `env_file:` injects variables **into the container** from the referenced file. Compose can resolve its contents when rendering `config`; be mindful that env-file contents may appear in output, including sensitive data if misconfigured.

When the same variable name appears in multiple places, distinguish **interpolation sources** from **runtime environment override rules**. Changing `--env-file` does not necessarily alter containers if YAML does not reference those variables.

### 7.3. Unset vs. Empty Can Produce Different Outcomes

```yaml
services:
  api:
    environment:
      A: "${MY_VALUE:-fallback-if-unset-or-empty}"
      B: "${MY_VALUE-fallback-only-if-unset}"
```

If `MY_VALUE` **is set to an empty string**, `A` uses the fallback while `B` receives an empty string. If completely unset, both use their respective fallbacks.

This frequently affects `build.args`, image tags, host ports, and bind-mount paths. Run:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

to check the final resolved values instead of reading uninterpolated expressions.

### 7.4. Security When Exporting Configuration

`docker compose config` and `config --format json` can display interpolated environment values or secret paths. **Never post raw output into public CI logs** when it contains credentials, tokens, private URLs, or sensitive data.

Some Compose versions support flags in `docker compose config --help` to control env-file resolution, interpolation, or normalization. Use them only when you understand their purpose; by default, this lesson's goal is **verifying the effective configuration**, not masking or altering data to make output look "pretty."

## 8. Relative Paths and Multiple Files: Inspect Paths **After Resolution**

If the base file contains:

```yaml
services:
  api:
    build:
      context: ./api
    volumes:
      - ./config:/app/config:ro
```

and the override sits in another directory:

```text
workspace/
├── compose.yaml
├── config/
├── api/
└── environments/
    └── compose.dev.yaml
```

do not assume relative paths in the override resolve relative to **the override's directory**. With multiple `-f` files, Compose resolves paths relative to the **base file** (usually the first file), unless project directory overrides or special mechanisms apply.

Example:

```bash
docker compose -p paths-lab \
  -f compose.yaml -f environments/compose.dev.yaml config
```

In `config` output, inspect what `build.context` and `volumes.source` resolved to. Changing `-f` order can alter both merged values and the **path resolution root**.

### Dangerous Bind-Mount Trap

Suppose you intended to mount `./config/app.yaml`, yet the final model resolves source to `./configs/app.yaml` or outside the workspace. With short-syntax bind mounts, a missing source file can be auto-created as a **host directory** when the container starts. `config` shows the final path, yet **does not verify that the source exists or has the right file type**.

When a host config file must exist, prefer:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

This prevents accidentally creating a host directory when the source is missing and restricts container write access. Still verify the actual daemon host, symlinks, file permissions, and real paths. **Syntactically valid merging does not guarantee safe mounts.**

### With Remote Docker Contexts

Bind-mount sources live on the **Docker Engine host's** filesystem, which may differ from the machine running the CLI. Never use paths on your laptop to guess what a container on a remote daemon will see. Certain relative host paths are constrained to local runtimes per Compose rules. Diagnostics must always note `docker context show` and the final source/target paths.

## 9. Profiles, Services, and Resources in the Final Model

### 9.1. Profiles Control Activation, Not Merging Away Services

Example:

```yaml
services:
  api:
    image: nginx:stable-alpine

  debug:
    image: busybox:1.36
    profiles: ["tools"]
    command: ["sh", "-c", "echo debug"]
```

`debug` remains a **service definition** in the Compose model, while profiles determine when a command activates it. Depending on command and version, `docker compose config` can still display services in inactive profiles; never assume `up` will start a service just because it appears in the model.

With:

```bash
docker compose --profile tools -f compose.yaml config
```

you change the active profile context. Check `config --profiles` if supported, and use `docker compose ps -a` to inspect **actual** containers after starting.

### 9.2. Top-Level Resources Can Remain Even When Unmounted

In the lab, once the dev file swapped `site_cache` for `dev_cache` at the same target, top-level `volumes.site_cache` stayed in the model because you didn't remove its definition.

Do not confuse:

- **Declared in the model:** a volume/network/secret has a top-level entry.
- **Referenced by a service in the final model:** a service actually uses that volume/network/secret.
- **Created on Docker Engine:** the resource physically exists.
- **Mounted/used by a live container:** verified via runtime inspect.

These are four separate questions. For persistent data, never delete a resource solely because it is no longer mounted in a new configuration.

### 9.3. Service Networks and DNS After Merge

If base attaches `api` to `backend` and dev adds `frontend`, inspect final `services.api.networks` to see every network attached. Misaligned networks can prevent clients from resolving `db` or open unintended routing paths.

Service names on internal Compose networks serve as DNS names, such as `db:5432` and `cache:6379`. Never call `localhost` inside an API container expecting to reach another DB container. Nor should you infer published host ports from `expose` in the model.

### 9.4. Check Both Levels for Secrets and Configs

Model example:

```yaml
services:
  api:
    image: example/api:1.0  # Illustrative
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

If an override changes `secrets` on the service or redeclares the same resource name with a different source, verify both **service references** and **top-level definitions** in the final model. A missing secret mount can break startup; a swapped secret source can point a container at another environment's credentials.

Never assume `config` validates secret file contents, read permissions, or credential validity. Keep secret files out of Git, restrict permissions, and avoid printing sensitive outputs.

## 10. When Reusing with Anchors, `extends`, or `include`

Beyond multiple `-f` flags, configs can use reuse features that make reading a single YAML snippet even less complete.

### 10.1. YAML Anchors and `x-` Fields

Single-file example:

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_REGION: local

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common-env
      APP_MODE: api

  worker:
    image: example/worker:1.0
    environment:
      <<: *common-env
      APP_MODE: worker
```

YAML anchors resolve within a single YAML document/file per parser rules. Do not assume an alias in another file can reference an anchor in `compose.yaml`. `x-` fields are extension areas for organizing settings; to inspect the final environments of `api` or `worker`, read `config`.

### 10.2. `extends` Is Not Copying a Whole File

`extends` lets a service reuse/merge another service's definition from the same or another file as supported. However, resources like networks/volumes/secrets referenced by that service must still be declared/satisfied validly in the final model—never think "`extends` copies an entire project."

When using `extends`, check:

- Which fields the resolved service actually received.
- Whether top-level resources exist with accurate sources.
- Which final image, command, environment, and healthcheck the service ends up with.

### 10.3. `include` Differs from `-f` Overlays

Compose's `include` feature on supported versions imports modular Compose definitions. It **should not be treated like an ordinary `-f` override at the end of the CLI list**. Its purpose, path handling, and resource collision rules differ.

When a project mixes `include`, `extends`, and multiple `-f` flags, `docker compose config` from your active CLI version is the practical way to inspect all resolved services and resources. Never edit configs by guessing precedence across those mechanisms.

## 11. Distinguishing the Final Model from Running Containers

Reading `config` tells you the **intended definition**; when a stack is already running, you still must prove **the definition has been applied**.

### 11.1. Cases Where the Model Is Right Yet Runtime Differs

| Symptom | Why `config` Isn't Enough | How to Verify |
| --- | --- | --- |
| Changed `environment`, yet app sees old vars | Old container wasn't recreated | `up -d`, compare container ID, `exec printenv` |
| Changed `build.args`, yet artifact is stale | Image wasn't rebuilt and container updated | `build`/`up --build`, compare image ID and artifact |
| Port 8091 is in model, yet `up` fails | Host port already bound by another app/container | `ps`, `docker compose port`, check host sockets |
| Model mounts dev volume, yet old data missing | Mount source changed; old data sits in another volume | `docker inspect .Mounts`, inspect volumes and backups |
| `depends_on` has healthcheck, yet API errors post-start | Healthcheck only measures status at probe time | `ps`/logs, timeouts/retries, smoke tests |
| `secrets` declared, yet app fails to read them | Wrong host file/permissions or wrong secret ID | Check host files, permissions, runtime path |
| Model has service under profile, yet it doesn't run | Profile not activated or service omitted | `--profile`, `ps -a`, exact command |

### 11.2. Never Use `restart` to Apply YAML Changes

If you edit `environment`, `ports`, `volumes`, or `healthcheck` in a dev file and only run:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml restart web
```

`restart` only stops and starts **the existing container**; it does not recreate the container from the new model. Run `up -d` to apply config updates; for image-build changes, rebuild or pull the updated image first.

### 11.3. Structured Runtime Verification

In the Section 5 lab:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml logs --tail=50 web

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml port web 80
```

When one container port is published via **multiple** host ports, `docker compose port web 80` may not list every binding on all versions. Use `ps` or `docker inspect .NetworkSettings.Ports` to inventory **all** published bindings.

To inspect:

```bash
cid="$(docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -q web)"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{json .Config.Env}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

**Caution:** `.Config.Env` can expose sensitive variables passed at container creation. Never post this output to public logs or share outside authorized teams.

## 12. Preflight Workflow for Dev, CI, and Production

### Step 1. Record Configuration Sources

Before deploying, record:

- Which Docker context/Engine will run.
- Project name (`-p`, `COMPOSE_PROJECT_NAME`, or `name:`).
- Exact `-f` file list **in order**.
- `--env-file`, shell values, and active profiles.
- Docker Compose version, especially when using `!reset`/`!override` or newer features.

Keep credentials out of reports—record only **management sources** and required variable names.

### Step 2. Build a `config` Command Matching Deployment

Dev example:

```bash
docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

If deployment uses profiles, add the **same `--profile`** to preflight. Keep the same working directory and base file so paths match.

### Step 3. Audit Critical Field Groups

| Group | What to Confirm in Final Model |
| --- | --- |
| Images/build | Exact `image` tag/digest, `build.context`, `build.args`, target |
| Env | Right keys, defaults, empty/unset handling, `env_file` sources |
| Ports | All host IP/port → container port mappings, no extras published |
| Networks | Network memberships, DNS/service aliases, internal/external flags |
| Volumes/binds | Right sources, targets, RW/RO modes, no unintended swap of data volumes |
| Secrets/configs | Top-level resources, service grants, and file paths |
| Health | `healthcheck.test`, interval/timeout/retries, readiness criteria |
| Dependencies | `service_started`/`service_healthy`/`service_completed_successfully` |
| Lifecycle | `command`, `entrypoint`, restart/stop policies, profiles |

### Step 4. Verify Host Conditions and Permissions

`config` neither reserves ports nor tests reading every file. Before `up`:

- Confirm host ports do not collide.
- Confirm bind sources exist and have the right type; avoid creating stray host directories.
- Verify volumes/backups when changing mount sources or database images.
- Verify secrets and registry credentials are securely provisioned.
- Confirm host disk, RAM, and network policies are ready.

### Step 5. Apply with Exact Parameters, Then Smoke Test

Skeleton example (use only with valid stack files and images):

```bash
docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml up -d --wait

docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml ps
```

`up --wait` waits for running/healthy status per defined healthchecks; it **does not replace functional testing**. Test real requests, DB/cache connectivity over service names, secret access, mounts, and application logs. If images build from source, ensure builds run before `up`; if using a registry, pull/pin the right tag or digest in the pipeline.

### Step 6. Retain Evidence and Rollback Plan

For production deployments:

- Archive the **sanitized** final configuration, image tags/digests, project/file order, and smoke-test results.
- Prepare an image/config rollback plan while remembering **rolling back an image does not roll back databases or volumes**.
- Never use `down --volumes` as a blanket fix.
- If deployment fails, gather `ps`, `logs`, `inspect`, and timestamps before recreating or removing containers.

## 13. Common Mistakes When Inferring from Individual Files

| Symptom | False Assumption | Verification / Fix |
| --- | --- | --- |
| Both 8090 and 8091 open | "Port in dev automatically replaces base port" | Inspect `config.services.web.ports`; use `!override`/`!reset` if appropriate |
| `LOG_LEVEL=info` persists | "Dev only set `APP_MODE`, so other vars disappeared" | Mapping merge keeps un-overridden keys |
| Data in `site_cache` vanished | "Dev only added a volume without touching old source" | Same-target mount switched to `dev_cache`; inspect `.Mounts` |
| `smoke` prints `BASE_SMOKE` instead of `DEV_SMOKE` | Wrong file order or override omitted | Check `-f` and `config.services.smoke.command` |
| `APP_MODE=production` despite dev default | Shell/`.env`/`--env-file` interpolated before merge | Check variable sources and `config` |
| `docker compose config` changes when `-f` is omitted | Default override file or `COMPOSE_FILE` active | Specify file sets explicitly; keep preflight and `up` identical |
| Mount source resolves to wrong folder | Base path/`--project-directory`/file order differs | Inspect resolved paths in `config` |
| `config` passes, `up` fails "port allocated" | Another process already binds that host port | Check host sockets, change mapping, or stop conflicting process |
| `config` passes, app cannot read secret | Model valid, yet host file/permissions are wrong | Check secret source and runtime permissions |
| Debug service appears in `config` yet doesn't run | Profile not activated | Check `--profile` and `ps` |
| `restart` ignores new env/ports | Restart does not recreate containers | Run `up` with right files, compare container IDs |
| CI job hits wrong DB | Wrong project/network/`env_file`, or shared external network | Inspect final model, project, DNS, volumes, and secrets |
| `ports: []` still keeps base ports | Plain empty list does not force reset in merge | Use supported `!reset` tag and check `config` |
| `image` updated yet container runs old code | Image not built/pulled or container not updated | Compare image ID/digest, `up --build`, or pipeline pull |

### Quick Verification Command Set

```bash
# Final result using one consistent parameter set
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --format json

# List service names in the model only
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --services

# Check actual containers after up
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -a
```

`config --services` shows which service definitions exist in the model; it **does not** prove every service will run (due to profiles or targeted service startup). Avoid printing outputs containing secrets in public pipelines.

## 14. Output-Prediction Exercises

### Exercise 1. Merging Variables by Key

Base file:

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
```

Override file:

```yaml
services:
  api:
    environment:
      APP_ENV: staging
      FEATURE_X: "true"
```

**Question:** What are the three variables after merge?

**Answer:** `APP_ENV=staging`, `LOG_LEVEL=info`, and `FEATURE_X="true"`. Mappings merge by key, with matching keys taking the later value.

### Exercise 2. Replacing or Adding a Host Port?

Base has `ports: ["127.0.0.1:8080:80"]`; override has `ports: ["127.0.0.1:8081:80"]`. Is only 8081 guaranteed to remain?

**Answer:** No. Distinct published ports can coexist due to port-mapping uniqueness rules. Inspect `docker compose config` output. To keep only 8081, consider `!override` (on supported versions) or redesign base.

### Exercise 3. Volumes Sharing a Target

Base mounts `db_data:/var/lib/db`; override mounts `test_data:/var/lib/db`. Is `db_data`'s data automatically deleted?

**Answer:** Not automatically. The final model selects `test_data` at that target under uniqueness rules. `db_data` may still exist; inspect and manage data explicitly rather than assuming deletion.

### Exercise 4. `command` in the Later File

Base has `command: ["sh", "-c", "echo A"]`; override has `command: ["sh", "-c", "echo B"]`. Does Docker run both A and B?

**Answer:** No. The later file's `command` replaces the old command entirely; expect only `echo B` to run if the container starts properly.

### Exercise 5. Pre-Merge Interpolation

Base has `APP_MODE: "${APP_MODE:-base}"`; override has `APP_MODE: "${APP_MODE:-dev}"`. Shell sets `APP_MODE=prod`. What is the final value?

**Answer:** `prod` from the shell (assuming no higher-precedence interference), because each file interpolates before merging. Never look only at the `dev` fallback in the later file.

### Exercise 6. `config` Passes Yet `up` Fails

`docker compose config --quiet` passes, yet `up` reports `port is already allocated`. Does this mean the parser/merge failed?

**Answer:** No. `config` does not attempt to bind host ports; `up` asks the Engine to create the binding. Check which host process uses that port rather than altering merges blindly.

### Exercise 7. Profiles and Service List

`docker compose config --services` includes `debug` under profile `tools`, yet default `docker compose up -d` does not create `debug`. Is this a contradiction?

**Answer:** No. The service definition is in the model, yet inactive under default profiles. Check `--profile`, selected services, and `docker compose ps -a`.

### Exercise 8. Diagnosing Dev vs. Production Config

An administrator runs `docker compose -f compose.yaml -f compose.dev.yaml config` and then deploys with `docker compose -f compose.yaml -f compose.prod.yaml up -d`. Can the dev preflight output verify production?

**Answer:** No. The two commands use **different file sets**. Run `config` with `compose.prod.yaml` and the matching `-p`, `--env-file`, profiles, and context before deploying and testing runtime.

### Exercise 9. Resetting Lists

CI needs no host ports published, yet base declares `ports`. The CI file uses `ports: []`; output still includes base ports. What should you do?

**Answer:** Use the reset/override mechanism supported by your Compose version (e.g., `ports: !reset []`) or move host ports out of base into environment-specific files. Always check final `config`.

### Exercise 10. Final Config Differs from Runtime

You update `APP_ENV` in an overlay, `docker compose config` prints the new value, yet `docker compose exec api printenv APP_ENV` still prints the old value. Is merging broken?

**Answer:** Not necessarily. The old container may not have been recreated. Run `docker compose up -d` with the exact same arguments to apply the change, then verify container ID and runtime env; `restart` does not alter existing container configuration.

## 15. Pre-`up` / Pre-`build` Checklist

- [ ] I know **every file loaded**, the `-f` order, and whether a default override applies.
- [ ] I use identical project name, Docker context, working directory, and env sources across `config` and deployment.
- [ ] I understand mappings like `environment` merge by key without removing unmentioned keys.
- [ ] I reviewed **every** entry in `ports` to prevent unintended host port exposure.
- [ ] I checked **source and target** of every mount, especially database/persistent data volumes.
- [ ] I know `command`, `entrypoint`, and `healthcheck.test` follow special replacement rules.
- [ ] I verified the final `healthcheck`, `depends_on`, and `restart` rather than reading only one file.
- [ ] I checked variable interpolation across shell, `.env`, and `--env-file` before merging, and distinguished them from service `env_file`.
- [ ] I ran `docker compose config --quiet` and inspected the model via `config`/`--format json`.
- [ ] I do not treat `config` as proof that ports are unbound, secrets are readable, or services are healthy.
- [ ] I verified relative paths resolve against the base/project directory and confirmed host bind sources exist.
- [ ] I audited profiles, networks, service DNS, top-level volumes/secrets/configs, and service references after merge.
- [ ] When clearing/replacing whole lists, I used version-compatible `!reset`/`!override` and verified output.
- [ ] I never print sensitive values from `config`, `inspect .Config.Env`, or CI logs.
- [ ] After `up`, I verified `ps`, port mappings, mounts, runtime env, logs/health, and real application connectivity.
- [ ] I do not run `restart` expecting YAML edits to apply, nor delete volumes to resolve merge bugs.
- [ ] I have a backup/rollback plan for images, migrations, and persistent data when switching environment files.

**Remember:** With multiple Docker Compose files, **never predict the final configuration just by reading files one by one**. Compose interpolates values, merges according to per-field rules, and normalizes paths and resources. Always run **`docker compose -f ... -f ... config` with the exact order, project, env, and profiles**, then inspect every critical field: **ports, environment, volumes, healthcheck, command, networks, and secrets**. Even then, verify **live containers and runtime behavior**—because a *valid model* does not automatically mean *services are running properly and securely*.
