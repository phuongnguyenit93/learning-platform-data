# Handling Quotes, Special Characters, and Paths in Variable Values

A Docker Compose file can be valid YAML yet behave incorrectly simply because a configuration value contains spaces, quotes, `#`, `$`, or Windows paths with `\` characters. For instance, a password like `abc$123` may be processed by a different layer than expected; a string `hello: world` can cause a YAML error if written improperly; and a bind mount to `./test data` can be misinterpreted if the user adds extra quotes inside the variable value itself.

This lesson belongs to the **Configuration Interpolation** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to establish consistent handling across the shell, `.env` files, YAML, and the Docker Compose CLI, and then verify the effective configuration before bringing up a multi-container stack with services, networks, volumes, environment variables, healthchecks, and secrets. The emphasis is on **preserving exact string contents and exact paths** when moving from a developer machine to an integration-testing or CI environment.

## 1. Understanding the Four Places That Can Process a Value

When running `docker compose`, a value may pass through several layers:

```text
Terminal / shell
    │  Parses CLI arguments, passes current session environment variables
    ▼
Compose interpolation sources
    │  Shell environment, .env, or --env-file per precedence rules
    ▼
Compose YAML + ${VAR} interpolation
    │  Parses YAML, substitutes variables, merges -f files, normalizes paths
    ▼
Effective configuration
    │  Creates containers, networks, volumes, and mounts
    ▼
Process inside container
       Receives final environment, mount paths, and command
```

Separate these questions:

1. **Does the shell modify the string before invoking Docker?** In Bash/Zsh, double-quoted strings expand `$VAR`, whereas single-quoted strings normally keep characters literal. PowerShell has different interpolation and escaping syntax.
2. **How does Compose parse `.env` files?** `.env` quoting syntax affects whether values undergo further interpolation or keep `$`, `#`, quotes, and `\` literal.
3. **How does YAML interpret types and strings?** Leading/trailing whitespace, `:`, `#`, and quotes can affect parsing; `\` in double-quoted YAML strings follows escaping rules.
4. **Does Compose substitute `${VAR}` and from which source?** Compose interpolates values in the model; when you need to preserve a literal dollar sign, `$$` is Compose's escape syntax.

Reading `compose.yaml` alone or printing `.env` does not prove the final value is right. `docker compose config` lets you inspect the **configuration model the CLI actually sees** before creating containers.

## 2. Compose Interpolation Syntax: Defaults, Required Checks, and Escaping

In Compose YAML values, common syntax is `${NAME}` or `$NAME`. Prefer curly braces when concatenating strings so variable boundaries are unambiguous, especially next to underscores or digits.

| Expression | Meaning | When `NAME` is unset | When `NAME` is set to empty string |
| --- | --- | --- | --- |
| `${NAME}` | Uses variable value | Compose typically warns and substitutes empty string | Empty string |
| `${NAME:-fallback}` | Default when variable is **unset or empty** | `fallback` | `fallback` |
| `${NAME-fallback}` | Default only when variable is **unset** | `fallback` | Empty string |
| `${NAME:?message}` | Requires non-empty value | Fails with error, stops processing | Fails with error, stops processing |
| `${NAME?message}` | Requires variable to be set, allows empty | Fails with error, stops processing | Empty string |
| `${NAME:+replacement}` | Uses replacement if variable is set and non-empty | Empty string | Empty string |
| `${NAME+replacement}` | Uses replacement if variable is set (including empty) | Empty string | `replacement` |

**Literal escaping:** If you want Compose **not** to interpret a dollar sign, write `$$`: `$$HOME` becomes `$HOME`, and `$${HOME}` becomes `${HOME}` after Compose interpolation. Neither example depends on the `HOME` variable of the machine running the CLI. However, if the resulting string is passed to `sh -c` inside a container, the shell can still expand the variable at runtime. Do not confuse `$${HOME}` with `$$${HOME}`: the three-dollar form contains an additional interpolation expression and can yield a different result.

Example:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_URL: "${API_URL:?Set API_URL before starting}"
      OPTIONAL_NOTE: "${OPTIONAL_NOTE-default note}"
      PRICE_TEXT: "Cost is $$5"
```

With `APP_MODE` unset, runtime `APP_MODE` receives `development`. If `API_URL` is unset or empty, Compose fails **right at configuration reading**. `PRICE_TEXT` has the literal value `Cost is $5`, neither needing nor using a variable named `5`.

**Distinguish two different goals:** `${VAR}` pulls a variable value from the **Compose CLI host environment** to populate the model; `$$VAR` preserves `$VAR` through Compose so the shell **inside the container** can expand it when running `sh -c`. Example:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      GREETING: hello
    command:
      - sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

Compose converts `$$GREETING` into `$GREETING` in the container's command. Then `sh -c` reads the runtime variable `GREETING` and prints `hello`. If you wrote `$GREETING` directly in YAML, Compose might try to interpolate it from the **CLI host**, before the container is created.

## 3. Quotes in `.env` Files

Compose `.env` files follow their own parsing rules; they are **not** shell script files. Example `lab.env`:

```dotenv
# Everything after = is part of the value, except valid comments
PLAIN=hello world
QUOTED="hello: world # important"
LITERAL='price is $5 and name is ${USER}'
WITH_DOUBLE="mode=${MODE:-dev}"
HOST_DATA_DIR="./sample data"
EMPTY_VALUE=
```

| `.env` syntax | Key takeaway |
| --- | --- |
| `PLAIN=hello world` | Spaces **inside** an unquoted value are preserved; surrounding whitespace is trimmed per parser rules. |
| `QUOTED="hello: world # important"` | `:`, spaces, and `#` inside double quotes are literal content. |
| `LITERAL='price is $5 and name is ${USER}'` | Single quotes keep values **literal** during `.env` parsing; `${USER}` and `$5` are not interpolated from `.env` contents. |
| `WITH_DOUBLE="mode=${MODE:-dev}"` | Double-quoted values allow Compose-style interpolation directly inside `.env`. |
| `HOST_DATA_DIR="./sample data"` | Compose strips the quotes to obtain a path containing spaces. |
| `EMPTY_VALUE=` | Variable is set with an empty value, distinct from being completely unset. |

For unquoted values, `#` starts a comment when preceded by a space:

```dotenv
A=hello # this is a comment
B=hello#this-is-part-of-value
C="hello # this is part of the value"
D='hello # also part of the value'
```

For `A`, the value is `hello`; for `B`, `C`, and `D`, `#` is part of the value. Whenever a value contains spaces, `#`, or quotes, quote it explicitly so readers do not have to guess what is a comment.

### Double Quotes and Escape Sequences in `.env`

The `.env` parser supports certain escape sequences inside double-quoted values, such as `\n` or `\t` converting to newline or tab:

```dotenv
MULTILINE="line one\nline two"
TABBED="left\tright"
WINDOWS_PATH='C:\work\test data'
```

When `WINDOWS_PATH` is enclosed in single quotes, `\` is kept literal. For Windows paths in double quotes, watch out for `\t` or `\n` being parsed into control characters. Do not blindly apply Bash, PowerShell, or JSON escaping habits to `.env`.

Another important detail: **quotes in a `.env` value only tell the parser the string boundaries**; they do not become part of the variable's value. If the actual value must contain `"` or `'`, write and escape it per `.env` syntax, then verify with `docker compose config`.

### `$` Signs in Passwords, URLs, and JSON

When you need a literal string containing `$` in an interpolation source file, single quotes in `.env` keep it literal:

```dotenv
EXAMPLE_PASSWORD='demo$5!#with:special'
JSON_TEXT='{"amount":"$5","message":"ready: #1"}'
```

These are **public sample values**, not a recommendation to store real passwords in Git. Verify where the variable is used in Compose; simply placing a variable in `.env` does not create a runtime variable in containers. When secrets are truly required at build or runtime, use proper secrets/secret-store mechanisms rather than writing plaintext in committable or shareable files.

## 4. Quotes and Special Characters in Compose YAML

After reading variable sources, Compose also parses **YAML** itself. Certain values should be quoted:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      FEATURE_ENABLED: "false"
      RETRY_LIMIT: "3"
      MESSAGE: "hello: world # useful"
      JSON_TEXT: '{"status":"ok","note":"a:b #c"}'
      LITERAL_CURRENCY: "Pay $$5"
      WINDOWS_EXAMPLE: 'C:\work\test data'
```

In this example:

- `FEATURE_ENABLED` and `RETRY_LIMIT` are **strings** because container environment variables are represented as strings; quoting avoids YAML implicitly interpreting `false` as a boolean and `3` as a number in sensitive contexts.
- `MESSAGE` contains `:` followed by a space and `#`; quoting makes YAML keep the content intact instead of treating it as mapping/comment syntax.
- `JSON_TEXT` is wrapped in YAML single quotes so the inner double quotes are ordinary characters.
- `LITERAL_CURRENCY` uses `$$` so Compose leaves a single `$`.
- `WINDOWS_EXAMPLE` uses YAML single quotes to keep `\` intact.

In **double-quoted YAML**, `\` is an escape character; for example, to express `C:\work\test data` directly in a YAML value, write `"C:\\work\\test data"` or use single quotes `'C:\work\test data'`. Even so, a syntactically valid path string in YAML does not guarantee it can be bind-mounted: it depends on the environment where the Docker daemon is running.

**Do not confuse YAML single quotes with `.env` single quotes.** Single quotes in `.env` keep content literal against `.env` parser interpolation. Meanwhile, Compose applies interpolation to **values in the Compose model**, so to ensure `$` survives all the way to the container, use Compose's `$$` syntax and inspect `config` output. Do not rely on swapping double quotes for YAML single quotes to always block interpolation.

### Interpolation Does Not Automatically Apply to Mapping Keys

This example does **not** guarantee interpolating the label key name:

```yaml
services:
  app:
    image: alpine:3.20
    labels:
      "${TEAM_LABEL_KEY}": "enabled"
```

Compose mainly interpolates **values**. When you need a dynamic label or environment key name, use `KEY=VALUE` list syntax, whose string items can be interpolated:

```yaml
services:
  app:
    image: alpine:3.20
    labels:
      - "${TEAM_LABEL_KEY:?Set TEAM_LABEL_KEY}=enabled"
```

This approach is only suitable when dynamic keys are genuinely needed; static key names are normally easier to review and less error-prone.

## 5. Paths with Spaces, Colons, and Backslashes

Bind mounts are where string issues frequently turn into real runtime errors. Short syntax:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - "${HOST_DATA_DIR}:/workspace/data:ro"
```

Here double quotes wrap **a YAML value**, not shell quotes. After interpolation, if `HOST_DATA_DIR=./sample data`, Compose sees a mount specification whose source contains a space. Spaces in a YAML value do not split into two shell arguments because Compose has already parsed the file into structured data.

However, short syntax uses `:` as a delimiter, so special paths (especially `C:` drive letters on Windows), mount flags, or variable values can be confusing to read. When paths come from variables, **long mount syntax** is usually clearer:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:?Set HOST_DATA_DIR}"
        target: /workspace/data
        read_only: true
        bind:
          create_host_path: false
```

`type: bind` specifies mounting a host directory/file; `source` is a dedicated field so readers do not have to parse `:` delimiters; `target` is the path **inside the container**. `create_host_path: false` tells Compose not to auto-create the source directory if the path does not exist, helping catch typos. Support for individual options varies by Compose CLI version and Docker environment.

### Where Are Paths Resolved From?

Distinguish:

- `--env-file lab.env` is the path to an interpolation source file loaded by the **CLI**; relative paths for this flag are resolved relative to the **current working directory**.
- `./sample data` interpolated into a bind mount's `source` is resolved by Compose relative to the **Compose project/file** base directory. When using multiple `-f` files, relative paths typically resolve from the **first** Compose file; `--project-directory` can change that base directory.
- With Docker Desktop, WSL2, or a remote Docker Engine, directories accessible to the daemon do not always match how your terminal sees paths. A valid shell path does not guarantee daemon access.

Do not build paths by stuffing extra quotes inside the variable itself, e.g., `HOST_DATA_DIR='"./sample data"'`: once the parser reads those quotes as **content**, the mount source may contain unintended `"` characters. Instead, keep the variable as a clean path and quote at the proper **syntax layer**.

### Windows and WSL2 Notes

- In PowerShell, `$env:HOST_DATA_DIR = 'C:\Users\Me\test data'` uses PowerShell single quotes to preserve `\` and spaces. That is a PowerShell rule, not a Compose YAML rule.
- In `.env` files, you can use `HOST_DATA_DIR='C:\Users\Me\test data'` to preserve `\`. When placing values directly in YAML, use YAML single quotes or escape `\` accordingly.
- Only use Windows paths when the active Docker Desktop/engine supports that mount style. If commands run inside WSL2, Linux paths such as `/home/user/project/data` or `/mnt/c/...` are usually more appropriate. Do not assume from one example that every Docker context sees the exact same paths.
- Never hard-code personal directories into shared Compose files; prefer environment variables with safe defaults and a pre-run mount-source verification step.

## 6. Lab: Quotes, `#`, `$`, JSON, and Paths with Spaces

This lab uses an Alpine image to observe **the final values inside the container**. No private registry or real secrets are needed; Docker Compose V2 and a running Docker daemon suffice. Create a dedicated practice directory with this structure:

```text
interpolation-lab/
├── compose.yaml
├── lab.env
└── sample data/
    └── probe.txt
```

### Step 1 — Create `lab.env`

```dotenv
USER_MESSAGE='Quote "hello": cost $5 #demo'
JSON_PAYLOAD='{"route":"a:b #c","price":"$5"}'
HOST_DATA_DIR="./sample data"
EMPTY_VALUE=
RUNTIME_PATH="/opt/app data"
```

Single quotes in `USER_MESSAGE` and `JSON_PAYLOAD` preserve `$` during environment-file parsing. Double quotes in `HOST_DATA_DIR` keep a path value containing a space; after the parser strips the outer quotes, the source content is `./sample data`.

### Step 2 — Create Host Data

In Bash, Zsh, or WSL2 (inside `interpolation-lab`):

```bash
mkdir -p "sample data"
printf 'file from host\n' > "sample data/probe.txt"
```

In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\sample data' | Out-Null
Set-Content -LiteralPath '.\sample data\probe.txt' -Value 'file from host'
```

Choose **one** command set matching your shell. No volumes or registry accounts are required. The `sample data` path intentionally contains a space to force checking interpolation and bind mounting.

### Step 3 — Create `compose.yaml`

```yaml
services:
  inspector:
    image: alpine:3.20
    environment:
      USER_MESSAGE: "${USER_MESSAGE:?Set USER_MESSAGE in lab.env}"
      JSON_PAYLOAD: "${JSON_PAYLOAD:?Set JSON_PAYLOAD in lab.env}"
      COST_LITERAL: "Cost is $$5"
      EMPTY_UNSET_ONLY: "${EMPTY_VALUE-default-if-unset}"
      EMPTY_OR_UNSET: "${EMPTY_VALUE:-default-if-empty}"
      RUNTIME_PATH: "${RUNTIME_PATH:-/opt/default path}"
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:?Set HOST_DATA_DIR in lab.env}"
        target: /input
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -c
      - |
        printf 'USER_MESSAGE=[%s]\n' "$$USER_MESSAGE"
        printf 'JSON_PAYLOAD=[%s]\n' "$$JSON_PAYLOAD"
        printf 'COST_LITERAL=[%s]\n' "$$COST_LITERAL"
        printf 'EMPTY_UNSET_ONLY=[%s]\n' "$$EMPTY_UNSET_ONLY"
        printf 'EMPTY_OR_UNSET=[%s]\n' "$$EMPTY_OR_UNSET"
        printf 'RUNTIME_PATH=[%s]\n' "$$RUNTIME_PATH"
        printf 'FILE=[%s]\n' "$$(cat /input/probe.txt)"
```

**Note:** In `command:`, each `$$VARIABLE` preserves `$` through Compose so the shell inside the container reads the runtime variable. `$$(cat ...)` preserves command substitution syntax for the shell **inside the container**. Meanwhile, `${...}` expressions in `environment` and `source` are interpolated by Compose from `lab.env` before the container exists.

### Step 4 — Inspect Effective Configuration

From the directory containing `compose.yaml` and `lab.env`:

```bash
docker compose version
docker context show
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml config --quiet
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml config
```

With modern Compose V2, `config` displays the normalized mount source (typically an **absolute path** ending with `sample data`), `USER_MESSAGE` and `JSON_PAYLOAD` with literal `$5`, `EMPTY_UNSET_ONLY` as an empty string, and `EMPTY_OR_UNSET` as `default-if-empty`.

**Do not use real secrets in the lab:** `config` can print the entire post-interpolation environment. In real projects, use `config --quiet` when only syntax validation is needed; when inspecting values, mask tokens/passwords before posting output in issues or CI logs.

### Step 5 — Run the Container and Verify Output

```bash
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml run --rm inspector
```

Expected output content:

```text
USER_MESSAGE=[Quote "hello": cost $5 #demo]
JSON_PAYLOAD=[{"route":"a:b #c","price":"$5"}]
COST_LITERAL=[Cost is $5]
EMPTY_UNSET_ONLY=[]
EMPTY_OR_UNSET=[default-if-empty]
RUNTIME_PATH=[/opt/app data]
FILE=[file from host]
```

If results do not match, compare **`config` output** with **container output**. If `config` is already wrong, the bug may be in the `.env` parser, variable source, or YAML syntax. If `config` is right yet the container cannot read `/input/probe.txt`, check host paths, directory permissions, Docker Desktop/WSL2 file sharing, or a remote Docker daemon.

### Step 6 — Clean Up the Lab While Keeping Host Data

```bash
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml down
```

`down` cleans up containers and networks created by the project. The `sample data` bind-mount directory stays on the host and is not deleted by `down`. Only remove the practice directory manually once you are sure you no longer need `probe.txt` or other files inside it. Do not run `docker system prune` to "fix" interpolation errors.

## 7. Special Cases When Combining Multiple Compose Files

Compose processes interpolation **per file before the merge step**. Thus, an override file can replace values after the base file has already interpolated, yet interpolation cannot be treated as a global substitution pass running once again over the combined result. This matters when combining `compose.yaml`, `compose.dev.yaml`, and `compose.ci.yaml`.

Base file example:

```yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-warn}"
```

Override file:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: "${CI_LOG_LEVEL:-info}"
```

If `LOG_LEVEL=debug` in the shell and `CI_LOG_LEVEL=trace` in `--env-file`, the effective model of `-f compose.yaml -f compose.ci.yaml` typically has `LOG_LEVEL=trace` because the later file's value merges into the same field. `LOG_LEVEL=debug` itself was used when interpolating the base file, then overridden.

Verify with:

```bash
docker compose --env-file lab.env -f compose.yaml -f compose.ci.yaml config --quiet
docker compose --env-file lab.env -f compose.yaml -f compose.ci.yaml config
```

This is a **syntax template** for a project that already has those files and variables; do not run it verbatim right after the lab unless you have created `compose.ci.yaml`. Notably, relative paths in multi-`-f` combinations usually resolve from the first Compose file's directory. When CI runs from a different directory than local, re-verify `--env-file`, `--project-directory`, shell variables, and Docker context.

### When You Need to Preserve All `$` Values in a Runtime Env File

Modern versions of Compose V2 support long-form `env_file` with `format: raw` to load values from a **service's** environment file into the container without applying ordinary env-file interpolation/escape rules:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - path: ./runtime.env
        format: raw
```

`format: raw` requires a supporting Compose version (introduced in Compose 2.30.0). Use it when an application needs strings like JSON or `$`-containing values preserved verbatim from `runtime.env`, after verifying runtime output. It does **not** alter interpolation rules for other values in the Compose file and is not a secrets manager.

## 8. Common Errors and How to Pinpoint the Right Layer

| Symptom | Possible cause | How to check or fix |
| --- | --- | --- |
| `invalid interpolation format` | String contains `$` resembling variable syntax but invalid | If you want a literal `$` in YAML, use `$$`; inspect the exact YAML line reported. |
| `The VAR variable is not set` | Variable missing from Compose's active interpolation sources | Check variable name, shell environment, `.env`/`--env-file`, and `${VAR:-...}` defaults. |
| `${REQUIRED:?}` causes `config` to fail | Variable is unset or empty | Supply the value before running; do not delete required checks just to bypass errors. |
| `#team` gets truncated in `.env` | Unquoted value has a comment after whitespace | Quote strings containing `#` appropriately, verify output. |
| Unexpected `"` appears in mount path | Quotes were embedded as **variable content** rather than syntax quoting | Remove extra quotes from the value; quote at YAML or `.env` syntax level. |
| Windows path gains newline/tab characters | `\n` or `\t` parsed inside double-quoted string | Use single quotes appropriately or escape backslashes at the right syntax layer. |
| Bind mount to `./sample data` not found | Wrong base directory or path does not exist | Run `docker compose config` to see actual source, create host folder, check permissions. |
| Values from `.env` do not appear in container | Variable was only used for interpolation; service lacks `environment` or `env_file` | Add the variable to runtime config and recreate the container. |
| `$HOME` in `command` becomes CLI host's home | Compose interpolated `$HOME` before container started | Use `$$HOME` to defer expansion to the shell inside the container. |
| JSON or URL with `:` causes YAML error | Unquoted string in YAML where quoting is needed | Quote the entire value or interpolate from a validly parsed variable; check `config --quiet`. |
| Local run differs from CI with identical files | Different shell vars, `--env-file`, working directory, or `-f` order | Record exact Compose command, Compose version, and interpolation sources per environment. |
| `config` looks right yet service still fails | Container not recreated, mount/volume lacks permissions, or app parses string further | Inspect `up`/`run`, `ps`, logs, paths, and how the app reads env. |

To isolate rapidly, inspect in order: **shell → Compose variable sources → YAML/interpolation → `config` output → container/runtime**. This avoids editing Dockerfiles, volumes, or Docker daemon permissions when the root cause is merely a misplaced quote.

## 9. Workflow for Reviewing Sensitive Values and Paths in CI

When Compose is used to bring up development or integration-testing stacks, standardize a pre-`up` verification step:

1. **Confirm the command invocation:** record `docker compose version`, working directory, `-f`, `--env-file`, `-p`, and profiles. Never assume CI loads the same `.env` file as a laptop.
2. **Categorize variables:** image tags/build args interpolation, runtime config, mount paths, secrets, and variables used only in `command`. Each group has different escaping contexts.
3. **Check special characters:** values containing `$`, `#`, `:`, `\`, quotes, spaces, or JSON must have expected output examples.
4. **Use appropriate defaults and required checks:** `:-` for values safe to fall back when empty; `:?` to fail early when mandatory info is missing.
5. **Validate the effective model:** run `docker compose ... config --quiet`; when paths or values must be compared, inspect `config` in a privileged environment with secrets masked.
6. **Verify mounts and runtime environment:** run a test container in a dedicated Docker context; check files inside bind mounts and values received by the app, avoiding opening ports or overwriting real databases.
7. **Clean up within scope:** `docker compose ... down` for practice projects; keep necessary named volumes/bind mounts and never run broad data-deletion commands without backups.

Additional diagnostic flags (depending on Compose V2 version):

```bash
# Inspect variable names/values from interpolation environment: may expose sensitive data
docker compose --env-file lab.env -f compose.yaml config --environment

# Inspect model without interpolation to compare placeholder locations
docker compose --env-file lab.env -f compose.yaml config --no-interpolate

# Inspect relative paths before normalization (if supported by CLI)
docker compose --env-file lab.env -f compose.yaml config --no-path-resolution
```

**Security note:** `config --environment` and `config` can display tokens, passwords, and sensitive data from the environment or `env_file`. Inspect only in trusted terminals; never write output containing secrets into CI artifacts or public issues. If a real secret is ever exposed, handle/revoke it per organizational incident procedures rather than merely deleting log lines.

## 10. Checklist and Self-Check Questions

- [ ] Can explain why shell, `.env` parser, YAML, and Compose interpolation are distinct layers.
- [ ] Can distinguish `${VAR:-fallback}` from `${VAR-fallback}` and `${VAR:?message}` from `${VAR?message}`.
- [ ] Know that `$$` preserves `$` in Compose YAML; know to use `$$VAR` in `sh -c` when the container shell should interpolate the variable.
- [ ] Know that single quotes in `.env` keep values literal, whereas double-quoted values can interpolate and process escape sequences.
- [ ] Know when to quote `#`, `:`, JSON, boolean/numeric strings, and paths in YAML.
- [ ] Do not embed shell quotes as content inside path variables, especially when sources contain spaces.
- [ ] Know how to use long-form bind mounts and inspect normalized paths with `docker compose config`.
- [ ] Distinguish CLI `--env-file` from service `env_file` and never treat `.env` as a secret store.
- [ ] Know how to inspect the effective configuration, verify container environments, and preserve needed data when cleaning up labs.

**Question 1:** `.env` has `EMPTY_VALUE=`. What do `${EMPTY_VALUE-default}` and `${EMPTY_VALUE:-default}` evaluate to? **The first yields an empty string**, and the second yields `default`, because `:` also checks the empty state.

**Question 2:** You want the service to print `LOG_LEVEL` supplied by `environment`, yet Compose tries to read `$LOG_LEVEL` from the terminal. How should you write it in `command: ["sh", "-c", ...]`? **Use `$$LOG_LEVEL`** to pass `$LOG_LEVEL` to the shell inside the container.

**Question 3:** A bind mount source is `./sample data`, the file is at `/project/compose.yaml`, yet the CI job invokes Compose from `/project/scripts`. What must you check? **The `--env-file` path resolves from the command invocation directory, whereas bind mount sources resolve relative to the Compose project/file base**; inspect `config` to confirm the actual source.

**Question 4:** `lab.env` has `PASSWORD='p$5#x:y'`. Is it safe to store a real password in this file and commit it? **No.** Single-quote syntax preserves characters, but provides no secret-storage protection. Use a secret store and appropriate runtime/build secret mechanisms.

Whenever configuration values contain special characters, identify **which layer is permitted to process the string** before choosing quotes or escapes. Use `docker compose config` to inspect effective values and a test container to verify runtime behavior. This keeps Compose configurations stable between local and CI while minimizing path, data, and sensitive-information bugs in multi-container stacks.
