# Reading the Effective Configuration to Catch Unintended Default Overrides

When a Docker Compose project spans multiple YAML files, `.env` files, and per-environment overrides, **reading a single file alone rarely shows what Docker Compose will actually run**. One file declaring `read_only: true` may be flipped to `false` by an override file; a named volume may be swapped for a bind mount; a port bound strictly to localhost may get a public port added alongside it. Reviewing only the base file easily misses those changes.

This lesson belongs to the **Service Definitions** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to use `docker compose config` to inspect the **effective** configuration after Compose loads files, interpolates variables, and merges declarations. You will practice spotting overridden defaults, separating config-layer bugs from runtime errors, and building a verification workflow before starting dev or integration-test stacks with services, networks, volumes, healthchecks, secrets, and persistent data.

## 1. What Is the Effective Configuration?

Suppose a project has three inputs:

```text
compose.base.yaml   ──┐
compose.dev.yaml    ──┼─> Docker Compose CLI ──> merged Compose model
environment vars    ──┘                         └─> creates containers/networks/volumes
```

In practice, the Compose CLI runs multiple steps: parsing YAML, interpolating environment variables, merging files in order, resolving defaults/paths, and normalizing the model. `docker compose config` is the primary tool for **viewing the configuration that the CLI actually resolves** before creating any resources.

Example:

```bash
docker compose -f compose.base.yaml -f compose.dev.yaml config
```

This prints the Compose model synthesized from **those exact two files in the specified order**. Unlike opening `compose.base.yaml` directly in an editor, its output accounts for `compose.dev.yaml` and interpolated variables.

| Action | Question it answers | Limitation |
| --- | --- | --- |
| Open `compose.base.yaml` | What were the author's defaults? | Doesn't show whether any overrides apply. |
| Open `compose.dev.yaml` | What did the environment author intend to change? | Doesn't show values kept from the base file or merge rules. |
| `docker compose ... config` | How does the CLI resolve the final combined config? | Does not prove images can be pulled, containers run, or apps are ready. |
| `docker compose ... config --quiet` | Does the config parse and validate? | Passing does not reveal a default silently overridden unintentionally. |
| `docker compose ... up -d`, `ps`, `logs` | Do actual containers start and run? | Runtime check; creates/modifies resources and requires data awareness. |

**Key point:** `config --quiet` works well for syntax checks in CI, yet to catch silently overridden values, you must **read the full effective configuration or extract the exact fields to compare**.

## 2. Knowing Which Files Compose Actually Loaded

### 2.1. Default Files and Automatic Override Files

When running `docker compose` without `-f`, Compose searches for default config files (typically `compose.yaml`/`compose.yml`, or `docker-compose.yaml`/`docker-compose.yml` variants) per CLI discovery rules. If a matching default override file such as `compose.override.yaml` exists, Compose can merge its contents automatically.

Therefore, opening `compose.yaml` and seeing no `ports` does not prove a service publishes no ports: ports may be added in `compose.override.yaml`. In existing projects, always check the **actual set of files used**, including `-f` flags, the `COMPOSE_FILE` variable, CI/script commands, and automatic override files.

To keep tests repeatable and independent of auto-discovery, this lesson uses explicit `-f` flags. Example:

```bash
docker compose -p config-lab -f compose.base.yaml config
docker compose -p config-lab -f compose.base.yaml -f compose.dev.yaml config
```

### 2.2. `-f` Order Matters

When specifying multiple files with `-f`, Compose takes the leftmost file as the base and merges subsequent files onto the prior model. Some fields are replaced outright while others append or merge by key; **the last file does not simply replace the entire first file**.

```bash
# dev file applied after base
docker compose -f compose.base.yaml -f compose.dev.yaml config

# Reversed order: effective config can differ
docker compose -f compose.dev.yaml -f compose.base.yaml config
```

With multiple files, relative paths in configuration are normally resolved relative to **the directory of the first Compose file** (or the project directory specified via `--project-directory`). This matters greatly for `build.context`, `env_file`, and bind mounts. Never assume `./data` in an override file always points relative to the override file itself.

Options such as `-p`/`--project-name`, `--env-file`, `--profile`, and the `COMPOSE_FILE` environment variable also alter context. When comparing two config outputs, keep **the same working directory, file order, environment variables, and Compose CLI version**.

### 2.3. Distinguishing Config Changes from Project Changes

`-p config-lab` sets the project name; it does not alter service merge rules. However, the project name controls default names of containers, networks, and volumes; changing the project name and running `up` can create **a completely separate set of resources**. Keep `-p` consistent when comparing configs, and never change project names carelessly while investigating persistent data.

## 3. Merge Rules That Often Surprise People

Do not assume "later file wins" uniformly across every key. Under modern Compose merging, different field types follow specific rules:

| Field kind | Examples | Typical result when later file provides a value |
| --- | --- | --- |
| Scalar value | `image`, `restart`, `read_only`, `user` | Later value replaces earlier value. |
| Mapping | `environment`, `labels`, certain `healthcheck` fields | Merged by key; only matching keys are overwritten. |
| Plain list | Some list keys like `dns`, `env_file`, `security_opt` | Often appended per key-specific rules rather than discarding old values. |
| Resource list with identifying keys | `volumes` (by target), `ports` (by IP/target/published/protocol), `secrets`, `configs` (by target) | Entries with matching identity keys merge or replace per resource rules; entries with different keys can coexist. |
| Command exceptions | `command`, `entrypoint`, and `healthcheck.test` | Later value replaces the entire earlier field, even when written as a list. |

These rules are not identical to plain YAML anchor/alias merging (e.g., `<<: *defaults`), since anchors are resolved inside YAML whereas `-f` merging is performed by Compose. Do not rely on a habit like "it's a list so it replaces the whole list" when evaluating `ports` or `volumes`.

### Example 1 — Mappings Retain Values Hidden from the Override

Base file:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: production
      LOG_LEVEL: warn
      CACHE_ENABLED: "true"
```

Later file specifies only:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

In the effective configuration, `LOG_LEVEL=debug`, yet `APP_MODE=production` and `CACHE_ENABLED=true` **still remain**. The override file does not wipe out the `environment` mapping.

### Example 2 — New Ports May Be Appended Instead of Replacing Old Ones

Base file:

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
    ports:
      - "8081:80"
```

These two port declarations have different identifying keys, so Compose can keep **both mappings** in the effective model. Port `8080` binds only to loopback in the base config; port `8081` specifies no host IP and typically publishes on all host interfaces. As a result, network exposure widens unexpectedly. Never assume the later file "changed 8080 to 8081" until you read `config` output.

When you need to replace an entire list, some Compose versions support the `!override` tag, while `!reset` clears merged values. Check whether your **running Compose CLI version** supports these tags before using them, and always inspect the resulting effective config:

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8081:80"
```

This override snippet applies where the plugin supports `!override`. A less version-dependent approach is editing the base file or structuring Compose layers so the old port isn't declared in the active combination.

### Example 3 — Volumes Sharing a Mount Target Swap Their Source

Base file:

```yaml
services:
  db:
    image: alpine:3.20
    volumes:
      - db_data:/data

volumes:
  db_data:
```

Override file:

```yaml
services:
  db:
    volumes:
      - ./local-data:/data
```

Because both entries share target `/data`, the effective mount uses bind mount `./local-data` per `volumes` merge rules. Named volume `db_data` may still appear at the top level, even though the service no longer mounts it at `/data`. This bug is very easy to miss if you only open `compose.base.yaml`, especially for databases or uploads requiring persistent storage.

**Do not run `docker compose down --volumes` to "fix" this:** that command can delete project-declared named volumes and wipe real data. First identify the effective mount, project name, and which volume holds the data to keep.

## 4. Lab: Catching Four Unintended Changes

We will build a small service to inspect Compose merging **without needing to start containers in the first verification step**. This lab uses the Docker Compose V2 plugin and the `alpine:3.20` image when testing at runtime.

Create a new practice directory and save `compose.base.yaml`:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    read_only: true
    restart: unless-stopped
    environment:
      APP_MODE: stable
      LOG_LEVEL: warn
    volumes:
      - worker_data:/state
    healthcheck:
      test: ["CMD-SHELL", "test -d /state"]
      interval: 10s
      timeout: 3s
      retries: 3

volumes:
  worker_data:
```

And save `compose.dev.yaml`:

```yaml
services:
  worker:
    read_only: false
    restart: "no"
    environment:
      LOG_LEVEL: debug
    volumes:
      - ./scratch:/state
    healthcheck:
      test: ["CMD", "false"]
```

This override intentionally introduces suspicious changes for you to spot visually:

1. `read_only` flips from `true` to `false`, removing write restrictions on the container filesystem layer.
2. `restart` changes from `unless-stopped` to `"no"`, altering the restart policy.
3. `LOG_LEVEL` changes from `warn` to `debug`, while `APP_MODE: stable` stays intact.
4. Mount `/state` switches from named volume `worker_data` to bind mount `./scratch`; the healthcheck switches from checking the directory to a command that always fails.

### Step 1 — Inspect the Base Configuration

```bash
docker compose -p effective-lab -f compose.base.yaml config --quiet
docker compose -p effective-lab -f compose.base.yaml config
```

Check the fields you care about: `read_only`, `restart`, `environment`, `volumes`, and `healthcheck`. Normalized output may display long-form mount syntax with `type: volume`, `source: worker_data`, and `target: /state` rather than the short `worker_data:/state`.

### Step 2 — Inspect the Configuration After Override

```bash
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --quiet
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config
```

When reading the output, look for these values (these are **extracted fields**, not the entire normalized output):

```yaml
services:
  worker:
    read_only: false
    restart: "no"
    environment:
      APP_MODE: stable
      LOG_LEVEL: debug
    volumes:
      - type: bind
        source: <absolute-path-to-scratch>
        target: /state
    healthcheck:
      test:
        - CMD
        - "false"
      interval: 10s
      timeout: 3s
      retries: 3
```

Bind-mount `source` is typically normalized by Compose into an absolute path; path format varies across Linux, Windows, and macOS. `command` and `image` from the base file remain present. Named volume `worker_data` may still appear under top-level `volumes:` in the model even though `worker` no longer mounts it.

To catch issues, compare **effective values against operational intent**, not just whether YAML is valid. Here, `config --quiet` succeeds even while the service loosens `read_only`, swaps its data source, and sets an always-failing healthcheck.

### Step 3 — Reverse the File Order to See the Difference

```bash
docker compose -p effective-lab -f compose.dev.yaml -f compose.base.yaml config
```

Now `read_only: true`, `restart: unless-stopped`, and `LOG_LEVEL: warn` from base can override the dev file's values because base is applied second. However, **swapping file order is not a default fix**: list items and paths still follow their own merge rules, and reversing order can alter other fields unintentionally. The proper fix is picking an intentional order and designing overrides to touch only allowed fields.

### Step 4 — Optional: Verify Data Persistence with the Base Config

Perform this step only when `docker context show` points to your intended practice daemon and no existing project shares the name. **Run the base file without the dev file that intentionally breaks the healthcheck and mount:**

```bash
docker context show
docker compose -p effective-lab -f compose.base.yaml up -d
docker compose -p effective-lab -f compose.base.yaml ps

docker compose -p effective-lab -f compose.base.yaml exec -T worker sh -c 'printf "keep-me\n" > /state/proof.txt'
docker compose -p effective-lab -f compose.base.yaml exec -T worker cat /state/proof.txt

docker compose -p effective-lab -f compose.base.yaml down
docker volume inspect effective-lab_worker_data
```

Expected outcome: the service can write `proof.txt` into the named volume even with `read_only: true` (because the `/state` mount is writable). After a regular `down`, named volume `effective-lab_worker_data` still exists. If you later switch to the dev config, `/state` points to a different bind mount, making the file look like it "disappeared" from the container even though the old volume still holds it.

Never run `down -v` just to test a hypothesis. Inspect the mount source and read the effective configuration first; data inside the volume may be exactly what you need to keep for recovery.

## 5. Environment Variables: Two Easily Confused Layers

Environment variables affect Compose in **two distinct ways**:

1. **Configuration interpolation:** Compose substitutes expressions like `${IMAGE_TAG:-3.20}` or `${HTTP_PORT:-8080}` before merging the model. Sources can be shell environment variables and env files used by the CLI for interpolation, where shell variables normally take precedence over `.env`.
2. **In-container environment:** service-level `environment:` and `env_file:` supply variables to the container process. For the same variable key, `environment:` takes precedence over service `env_file:`, including empty/unset cases per Compose syntax rules.

Example:

```yaml
services:
  api:
    image: "alpine:${IMAGE_TAG:-3.20}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: info
    env_file:
      - ./app.env
```

`--env-file .env.dev` on the command line provides **values for CLI interpolation**; it is not automatically the same as `env_file: ./app.env` inside a service. When a project uses both, do not guess solely from filenames. Moreover, an override file can change `environment.APP_MODE` and override the default coming from `app.env`.

Example check:

```bash
docker compose --env-file .env.dev -f compose.yaml config --quiet
docker compose --env-file .env.dev -f compose.yaml config
```

When troubleshooting wrong variable values, inspect the **current shell**, `.env`/`--env-file` used for interpolation, service `environment`, and service `env_file`. A variable interpolated in a base file can also be overridden by a later file; interpolation runs per file before merging.

**Security note:** `docker compose config` output can print interpolated environment values or env-file contents. Do not paste full output into issues, chats, or public logs when it contains passwords, tokens, private endpoints, or secrets. `config --quiet` fits syntax-only checks; when inspecting details, redact sensitive values.

## 6. Profiles, Networks, Volumes, and Healthchecks Must Be Checked Too

Even for a single service, effective configuration can depend on active profiles or different Compose files:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  debug:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    profiles: ["debug"]
```

`profiles` governs which services activate on `up`; when evaluating a config, verify **which profiles are actually enabled** via `--profile` or `COMPOSE_PROFILES`. Do not assume every service listed in `config` output will launch during an `up` without profiles enabled.

In multi-container stacks, fields to review beyond `image` and `command` include:

| Group | What to check in effective config | Impact if overridden |
| --- | --- | --- |
| Service | `image`, `build`, `entrypoint`, `command`, `user`, `read_only`, `restart` | Runs a different image, user, or weakens write restrictions. |
| Networking | `networks`, `network_mode`, `ports`, `expose` | Service may lose network isolation or expose unexpected ports. |
| Storage | `volumes`, bind-mount source/target, `tmpfs` | Data may move locations, write to host directories, or lose persistence. |
| Environment | `environment`, `env_file`, `secrets`, `configs` | Uses wrong settings or misses secret paths; leaks values if logged carelessly. |
| Readiness & deps | `healthcheck`, `depends_on` | Service may be treated as ready too early or never turn healthy. |
| Grouping | `profiles`, project name, `-f` file list | Unintended services appear in or vanish from execution. |

**Example with `depends_on`:** If an override changes `service_healthy` to a dependency that only waits for container startup, the API can hit the database before the database is ready. Or the healthcheck itself might be replaced with a broken command. Read the effective configuration of both the dependent service **and** the healthchecked dependency before running integration tests.

## 7. Useful Commands for Reading Configuration

Always keep the same `-f` and `-p` combination when comparing:

```bash
# Parse/validate without printing the full content
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --quiet

# View the effective model in YAML format
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config

# View the model as JSON if supported by your CLI
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --format json

# List service names and named volumes in the model
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --services
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --volumes
```

In supporting Compose V2 versions, `config --no-interpolate` shows variable expressions before interpolation, `config --no-path-resolution` avoids resolving relative paths to absolute ones, and `config --environment` shows the interpolation environment Compose uses. **Only run `--environment` in appropriately secured environments** because output can expose sensitive values.

You do not need intermediate files to spot a simple change: you can compare two outputs directly. If a CI pipeline stores normalized configs to diff against a baseline, protect the artifacts, strip secrets, and standardize inputs (working directory, paths, environment variables, CLI version), as all of these affect output.

### Reading Configuration Against Explicit Expectations

An expectation table before deployment is very effective:

| Key in lab | Expected from base | Observed with dev added | Conclusion |
| --- | --- | --- | --- |
| `worker.read_only` | `true` | `false` | Need to review why write restrictions were relaxed. |
| `worker.restart` | `unless-stopped` | `"no"` | Restart policy changed. |
| `worker.environment.LOG_LEVEL` | `warn` | `debug` | Log level changed; may increase log volume. |
| `worker.environment.APP_MODE` | `stable` | `stable` | Mapping retained non-overridden key. |
| Mount target `/state` | Named volume `worker_data` | Bind mount `./scratch` | Previous data is no longer mounted into the service. |
| `worker.healthcheck.test` | Checks `/state` exists | `false` | Container will never become healthy if healthcheck runs. |

Distinguish **values differing from intent** from **syntax errors**. All of the overrides above produce valid YAML while altering behavior in unintended ways.

## 8. Common Diagnostic Scenarios

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| `config --quiet` succeeds yet app behaves wrong | Override is valid YAML but contradicts intent | Read full `config` output and compare against expected values table. |
| Localhost port suddenly reachable externally | A later file added a port without specifying host IP | Check all `services.<name>.ports` in the effective configuration. |
| Database "lost data" after adding an override | Named volume swapped for bind mount at same target, or project name changed | Inspect effective `volumes`, actual mounts, and volume names before cleaning anything up. |
| `LOG_LEVEL` variable has wrong value | `environment` merge or shell/`.env` overrode interpolation | Check variable sources, `-f` order, `environment`, and `env_file`. |
| Container never turns healthy | `healthcheck.test`, `interval`, `timeout`, or `image` overridden | Read effective `healthcheck`, then check runtime `ps` and logs. |
| Debug service does not start | Profile not enabled or file defining service not loaded | Check `profiles`, `--profile`/`COMPOSE_PROFILES`, and `-f` list. |
| `./data` path points to wrong directory | Misunderstood base directory with multiple `-f` files | Check absolute path in `docker compose config` and location of the first file. |
| CI differs from laptop on same Git commit | Different CLI versions, environment variables, or file order/set | Record actual Compose command, version, workdir, and variable sources in both environments. |
| `config` looks right yet `up` fails | Image/registry, Docker daemon, network, volume permissions, or host resources | Run `docker version`, `docker compose ps`, logs, and check `up` error output. |

When multiple factors coexist, an effective investigation order is: **command & loaded files → environment variables → effective configuration → Docker context/daemon → runtime state**. This prevents wasting time tweaking volume permissions or images when the real culprit is an override file.

## 9. Verification Workflow Before Merging or Running CI

1. **Lock down the exact invocation:** identify all `-f`, `-p`, `--env-file`, and `--profile` arguments passed to `docker compose`; never guess from one file.
2. **Verify Compose CLI:** check `docker compose version`. Newer features like `!override` depend on plugin version.
3. **Check syntax:** run `docker compose ... config --quiet` for each environment combination (dev, test, integration).
4. **Inspect the effective model:** especially cross-check `image`, `command`, `environment`, `ports`, `volumes`, `secrets`, `healthcheck`, `depends_on`, and `profiles`.
5. **Catch high-risk changes:** ports widened to all interfaces, swapped volume sources, loosened `user`/root or `read_only`, exposed passwords/secrets, disabled healthchecks, changed project names.
6. **Test runtime safely:** use an isolated daemon/project, run `up -d`, `ps`, `logs`, and verify data/networking as needed. `config` does not guarantee passing healthchecks or persistent data.
7. **Clean up within scope:** plain `docker compose ... down` preserves named volumes; never add `--volumes` if data must be kept or hasn't been backed up.

In CI, a basic check looks like:

```bash
docker compose version
docker compose -p ci-check -f compose.base.yaml -f compose.dev.yaml config --quiet
```

To automatically block sensitive changes, you can pair `--format json` output with a policy check in your pipeline asserting rules such as `read_only=true`, no public ports outside an allowlist, mount targets using only approved sources, and valid healthchecks. Configs must be checked **against application intent**, since no single rule fits every service.

## 10. Self-Check Checklist

- [ ] Know that `docker compose config` shows the model after merging and interpolation, while `--quiet` only validates.
- [ ] Know that Compose can auto-load default override files or merge explicit `-f` files in order.
- [ ] Know that scalars are replaced, mappings typically merge by key, and lists follow resource-specific rules.
- [ ] Can point out scenarios where `ports` get appended and `volumes` swap sources due to matching targets.
- [ ] Distinguish `--env-file` for the Compose CLI from service `env_file`; trace interpolation sources and `environment` precedence.
- [ ] Know how to check effective bind-mount paths and actual project names.
- [ ] Verify `healthcheck`, `depends_on`, profiles, and secrets in multi-service projects.
- [ ] Do not treat `config --quiet` succeeding as proof that the app runs cleanly or data is preserved.
- [ ] Do not delete a named volume merely because a service stopped using it after an override.

**Question 1:** `compose.base.yaml` has `LOG_LEVEL: warn` and `APP_MODE: stable`; `compose.dev.yaml` has only `LOG_LEVEL: debug`. What are the two variables after merging? **`LOG_LEVEL=debug` and `APP_MODE=stable`**, because mappings merge by key.

**Question 2:** The base file mounts `db_data:/data`, while a later file mounts `./data:/data`. When running, which data source does the service see? **Bind mount `./data`** at target `/data` per volume merge rules; the old named volume may still exist without being mounted there.

**Question 3:** Both `docker compose config --quiet` calls exit `0`. Can you conclude both stacks share the same write permissions, ports, and healthchecks? **No**. You must read or compare the effective configuration values and run suitable runtime checks.

Reading the effective configuration bridges **YAML declarations** and **actual Compose behavior**. A reliable review always verifies the final values resolved by Compose in the exact execution context—especially for fields governing access permissions, network ports, persistent data, and multi-container readiness order.
