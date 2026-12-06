# Checking `docker compose config` Without Exposing Sensitive Values

## 1. The Problem: Validating Configuration Without Accidentally Disclosing Secrets

A Docker Compose project typically contains multiple services and options tailored per environment: image names, networks, volumes, published ports, environment variables, database addresses, secret paths, and healthcheck settings. Before running `docker compose up`, operators want to know **whether the YAML file is valid**, whether Compose understands the fields, and whether service dependencies are referenced properly.

`docker compose config` is very helpful for answering those questions. However, **invoking it without flags and dumping the raw output into a terminal recording, CI log, or pull request comment can expose sensitive values**. Compose interpolates environment variables and resolves `env_file` entries; the printed configuration can contain concrete values rather than only the original placeholder expressions.

For example, a team has a Compose file containing:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DATABASE_PASSWORD: ${DATABASE_PASSWORD}
```

If `DATABASE_PASSWORD` was supplied in the CLI environment, printing the config can display **that variable's value in the final model**. At that point, pipeline logs, chat pastes, attachments, or screenshots all become unintended storage for sensitive information.

This topic belongs to the **Compose Configuration** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, where learners master Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, and security/resource-controlled operations.

After this lesson, you can:

1. Explain what `docker compose config` does and how it differs from `docker compose up`.
2. Use **`docker compose config --quiet`** (or `-q`) to validate configuration via **exit code** instead of printing the entire model.
3. Identify common leak paths across `environment`, `env_file`, `${VARIABLE}` interpolation, hardcoded values, and CI output.
4. Distinguish `--environment`, `--variables`, `--no-interpolate`, `--no-env-resolution`, and `--format json`, and why they are **not general-purpose secret redaction tools**.
5. Design Compose files using **file-backed secrets** or secret managers instead of embedding passwords in runtime environments where apps support it.
6. Write CI steps that publish only **PASS/FAIL**, without saving full resolved configurations into logs or artifacts.
7. Validate multi-file configurations, profiles, and variable sources without corrupting deployment environments.
8. Troubleshoot configuration errors in authorized environments using **dummy values**, and assess impact if real secrets were already logged.

## 2. What Does `docker compose config` Do?

### 2.1 Compose Reads and Builds the Application Model

Compose reads one or more configuration files such as `compose.yaml`, validates syntax and supported Compose rules, performs environment variable interpolation, merges files when `-f` is present, resolves path/`env_file` values according to flags, and constructs a configuration model for tooling to consume.

```mermaid
flowchart TD
    FILE["compose.yaml and override files"] --> PARSE["Compose CLI: parse YAML and validate"]
    ENV["Shell env / .env / --env-file per rules"] --> INTERP["Interpolate and resolve values"]
    PARSE --> INTERP
    INTERP --> MODEL["Processed Compose model"]
    MODEL --> Q{"Output mode?"}
    Q -->|"Default config"| PRINT["Print model to stdout: may contain sensitive values"]
    Q -->|"config --quiet"| STATUS["Return validation status only, no model output on success"]
    PRINT --> RISK["Terminal / CI logs / artifacts can retain data"]
```

**Printing the processed model** is useful for debugging. Yet that exact feature becomes a security risk when secrets live in the environment or Compose files.

### 2.2 Two Goals That Must Be Separated

| Goal | Appropriate command/strategy | Safe to run with production secrets in public logs? |
| --- | --- | --- |
| Verify whether configuration is valid | `docker compose config --quiet` | Prefer avoiding production secrets; output only validation status |
| Inspect declared service structure | `docker compose config --services` | Use only when service names/topology are non-sensitive |
| Inspect full final configuration for debugging | `docker compose config` | **Do not** run on unprotected channels/logs if sensitive values exist |
| Inspect interpolation environment used by Compose | `docker compose config --environment` | **Do not** print to CI/public logs when sensitive data exists |
| Export JSON/YAML for another tool | `docker compose config --format json` or default output | Must treat output as a sensitive document |
| Verify real application starts/becomes ready | `docker compose up` with smoke tests/healthchecks | Cannot be proven by `config` alone |

**Default rule:** when the goal is *validation*, use `--quiet` and inspect the **exit code**. Only view interpolated configurations in authorized environments, with dummy data, or through purpose-built secure inspection mechanisms.

### 2.3 `config` Is Not `up`

`docker compose config` primarily parses/validates the **declarative model**. On its normal validation path, it does not create containers and does not prove images can be pulled, ports are free, secret files can mount on every backend, or databases are ready.

Example:

```bash
docker compose config --quiet
docker compose up -d
```

The two commands serve different purposes. The first can exit zero while the second fails due to registry authentication, disk space, host port conflicts, Docker Engine unavailability, or a crashing service process.

Never call `docker compose config` a "full-environment integration test." It is a **static/configuration-resolution validation layer** that must be paired with runtime tests upon deployment.

## 3. Where Do Secret Leaks Occur?

### 3.1 Value Sources Processed by Compose

A rendered configuration can pull data from:

- **Direct values in YAML:** e.g., `API_TOKEN: "..."` in `environment`; already a source-management issue.
- **Shell environment interpolation:** e.g., `API_TOKEN: ${API_TOKEN}`.
- **`.env` or `--env-file` files:** used as interpolation sources per Compose rules.
- **Service-level `env_file`:** variables loaded into the container environment; when Compose resolves the model, concrete values can appear.
- **Compose override files:** can alter environments, add ports, and introduce sensitive settings.
- **Secrets/configs:** mounted or referenced files; the model can contain sensitive **paths or metadata** even if secret file contents are not printed.
- **Host paths, hostnames, registries, and labels:** can disclose internal topology, accounts, or tenant info even without passwords.

Assess both **access secrets** (passwords, tokens, private keys) and **internal metadata** (internal hostnames, private registries, account paths, project IDs). A configuration without obvious passwords is not automatically safe to publish.

### 3.2 Four Common Leak Paths

```mermaid
flowchart TB
    SEC["Secret in environment/Compose source"] --> OUTPUT["docker compose config prints full model"]
    OUTPUT --> LOG["CI job logs"]
    OUTPUT --> ART["config.yaml or config.json artifacts"]
    OUTPUT --> COPY["Pasted into issues/chat/PRs"]
    OUTPUT --> HIST["Shell recordings / terminal captures"]
    SEC --> ENVOUT["--environment or env-printing commands"]
    ENVOUT --> LOG
```

Some CI systems offer **masking** for registered secrets, yet masking should never be relied on as a complete security boundary. Values can be transformed through quoting/encoding, line splitting, serialization, truncation, or written into separate artifacts that the masker fails to match.

### 3.3 Examples to Avoid

The commands below can help in an **authorized** debugging session, yet are **unsafe as pipeline defaults when real credentials are present**:

```bash
# Not recommended in CI logs or public sharing channels:
docker compose config
docker compose config --format json
docker compose config --environment
docker compose config > resolved-compose.yaml
docker compose config | tee compose-debug.log
```

In particular, `> resolved-compose.yaml` creates a **processed copy of the configuration**. If the environment holds credentials, that file can persist credentials on disk, get committed accidentally, or be uploaded as a CI artifact.

Never paste raw output into support tickets or answers before reviewing and stripping sensitive data using a reliable process.

### 3.4 Other Environment Information Can Also Be Sensitive

It is not only `DATABASE_PASSWORD`. Values such as:

```text
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
GITHUB_TOKEN
REGISTRY_PASSWORD
JWT_SIGNING_KEY
PRIVATE_KEY
CLIENT_SECRET
DATABASE_URL
OTEL_EXPORTER_OTLP_HEADERS
```

are **example variable names** likely holding secrets. Database URLs can embed usernames/passwords directly inside the string. Do not redact only keys ending in `_PASSWORD`; sensitive data can reside in any string field.

## 4. Preferred Validation Method: `docker compose config --quiet`

### 4.1 Syntax

In a directory with a valid Compose file:

```bash
docker compose config --quiet
```

Or:

```bash
docker compose config -q
```

The core purpose of `--quiet`/`-q`: **validate configuration only, printing no model to stdout** when validation succeeds. What matters is the **exit code**:

- **0:** validation completed successfully per the running Compose CLI semantics.
- **Non-zero:** configuration has issues or the tool could not process the model due to an input/environment problem.

Command success **does not prove secret values are correct**, images are trustworthy, or services are ready.

### 4.2 Do Not Assume "Quiet Means Impossible to Leak"

`--quiet` reduces the risk of **printing a valid configuration**, yet **errors, warnings, or diagnostics on stderr** can still include input values, paths, or custom messages written in the config. Certain CLI/plugin versions may also emit additional notices.

Therefore, when handling real secrets:

1. Prefer **not passing production secrets into unnecessary lint/validate stages**.
2. Never enable `set -x` (shell tracing) or `docker --debug` casually.
3. Control where stdout/stderr are stored and who can read them.
4. When detailed error diagnostics are needed, reproduce with **dummy fixtures** rather than sending raw production logs to unauthorized people.
5. Emit only **PASS/FAIL status** into untrusted CI/PR channels.

### 4.3 Validating via Shell and Exit Code

In POSIX shells:

```bash
if docker compose -f compose.yaml config --quiet >/dev/null 2>&1; then
  printf 'Compose configuration: PASS\n'
else
  printf 'Compose configuration: FAIL\n' >&2
  exit 1
fi
```

Key points:

- `>/dev/null 2>&1` prevents output/diagnostics from entering normal logs.
- `if ...; then` evaluates the exit code rather than parsing text output.
- Only script-generated PASS/FAIL messages appear.
- Along this execution path, **never enable shell xtrace**, as xtrace can print other commands containing sensitive values.
- If validation fails, an **authorized debugging environment** should capture and inspect the error separately using dummy data or strict access controls.

Suppressing diagnostics makes CI logs terser; that is an **intentional trade-off** when logs must stay free of secrets. Do not use this as a substitute for proper secret governance.

### 4.4 PowerShell Uses Different Syntax From POSIX Shells

In PowerShell (e.g., Windows PowerShell 5.1), do not copy Bash's `2>&1` and `; then` verbatim. A minimal example:

```powershell
docker compose -f compose.yaml config --quiet *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Output "Compose configuration: PASS"
} else {
    Write-Error "Compose configuration: FAIL"
    exit 1
}
```

`*> $null` redirects all output streams per PowerShell mechanics in supported environments. These lines do not print the processed configuration, yet pipelines still need to verify how the CLI/plugin emits diagnostics and how the runner logs output. Never assume Windows PowerShell 5.1 behaves identically to every modern PowerShell version.

## 5. `config` Options and Sensitivity Levels

### 5.1 Quick Reference Table

| Command or option | Purpose | Caution level when secrets exist |
| --- | --- | --- |
| `docker compose config --quiet` | Validate without printing valid configuration | **Preferred for CI**; still manage stderr/logs and input data |
| `docker compose config --services` | Print service names | Usually omits environment values; yet service names can reveal topology |
| `docker compose config --volumes` | Print volume names | Names can hold internal info; do not treat as public docs |
| `docker compose config --profiles` | Print defined profiles | Can reveal internal environment/feature names |
| `docker compose config --images` | Print image reference list | Can reveal private registries, repositories, or releases |
| `docker compose config --variables` | Print model variable metadata and defaults per CLI support | Not safe by default if defaults contain sensitive data |
| `docker compose config --environment` | Print environment used for interpolation | **High risk:** can contain sensitive values |
| `docker compose config --format json` | Output model in JSON | **Same risk as YAML**, not redaction |
| `docker compose config --no-interpolate` | Skip Compose variable interpolation where supported | **Not guaranteed** to hide literal values or all env sources |
| `docker compose config --no-env-resolution` | Skip resolving service `env_file` contents per CLI support | **Not guaranteed** to block secrets from `environment`/interpolation |
| `docker compose config --hash` | Print service model hashes per Compose support | Never treat hashes as proof against leaks or secret inclusion |
| `docker compose config` | Print full normalized model | **Never use on public logs when sensitive data exists** |

Less common flags may depend on the Compose CLI version; check:

```bash
docker compose version
docker compose config --help
```

**There is no guaranteed `--redact-all-secrets` flag in these examples.** The safest validation strategy remains **not printing the model**, using dummy inputs, and minimizing access.

### 5.2 Why Is `--no-interpolate` Not Enough?

Suppose a Compose file has:

```yaml
services:
  worker:
    image: example/worker:dev
    environment:
      # Value written directly in YAML — still appears when printing model even without interpolation.
      UNSAFE_EXAMPLE_TOKEN: "example-only-do-not-use-in-production"
```

`--no-interpolate` can keep variable-reference expressions uninterpolated, yet **hardcoded literal values remain in the configuration**. Additionally, `env_file` sources and other metadata depend on the CLI version's resolution behavior.

Therefore, do not treat:

```bash
# Do not view this as producing output with all secrets hidden.
docker compose config --no-interpolate
```

as a way to export a safe file for sharing.

### 5.3 Why Is `--no-env-resolution` Not Enough?

`--no-env-resolution` affects how Compose resolves service `env_file` contents in the model. Other sources still remain:

- Literal values in `environment`.
- Environment variables used in **interpolation**.
- Host paths, URLs/labels/commands holding sensitive data.
- Values already present in override files.

A flag disabling one processing stage is not a general-purpose secret redactor.

### 5.4 When Is Viewing `--services` Acceptable?

If you only need to confirm the model defines `api`, `cache`, and `db`, printing the service list generally reduces exposure compared to printing the full config:

```bash
docker compose config --services
```

However, service or image names can still disclose internal architecture. When maximum protection is needed in CI, prefer **`config --quiet`**, emitting only script-controlled check statuses.

## 6. Compose Variable Interpolation and Why It Is Easily Confused With Container Environment

### 6.1 `.env` Does Not Mean Every Container Receives Every Variable

Distinguish:

- **Interpolation input:** values in the shell environment, `.env` file, `--env-file`, and Compose-supported sources used to substitute expressions like `${APP_MODE:-dev}` in the model.
- **Container environment:** variables declared via `environment` or `env_file` on a service and actually passed to the process inside the container.
- **Secrets:** files/secret data mounted or provisioned via suitable mechanisms, avoiding putting passwords in environment variables when apps can read secret files.

A variable in `.env` might only construct a published port, build arg, or path. It **is not automatically injected into all containers** unless referenced by services via supported mechanisms.

### 6.2 Use Non-Sensitive Defaults

Appropriate example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
```

Here `HTTP_PORT` is solely a lab port; the default `18080` is not a secret. It can be validated with:

```bash
docker compose config --quiet
```

When validation does not need production secrets, **supply only dummy, non-sensitive data**.

### 6.3 Dangerous Pattern: Interpolating Passwords Into the Container Environment

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DATABASE_URL: ${DATABASE_URL}
      API_KEY: ${API_KEY}
```

If the environment holds real values, `docker compose config` without `--quiet` can print them in the processed configuration. Furthermore, the container environment itself has observation surfaces such as `inspect` commands and authorized debug tools.

**Never conclude that running `config -q` makes configuring secrets via `environment` safe.** `-q` addresses the **validation command's output surface**, not runtime secret design.

### 6.4 Service `env_file` Also Needs Protection

Example:

```yaml
services:
  worker:
    image: example/worker:dev
    env_file:
      - ./config/worker.env
```

`./config/worker.env` supplies variables to the container. In default Compose modes/versions, `docker compose config` output can display those resolved values. If that file holds credentials, logging the output remains a risk.

Never confuse **service `env_file`** with the CLI `--env-file` flag used as an interpolation source. The two mechanisms serve different purposes despite similar names.

### 6.5 Precedence and Multiple Files

Variable sources, working directory, project directory, and file order can make final values differ from expectations. A common case: the CI shell environment sets a variable, causing interpolation to differ from a developer's `.env` file.

With multiple files, Compose generally applies interpolation rules per file before merging; therefore, never rely on a later override "hiding" an earlier literal or secret source during processing.

To verify the exact intended configuration, use the **exact same file list and non-sensitive variable sources** as the deployment step, rather than injecting production secrets into untrusted validation jobs.

## 7. File-Backed Secrets: Reducing Reasons to Embed Passwords in Compose YAML

### 7.1 File-Backed Secrets and the `*_FILE` Pattern

Many official images support environment variables suffixed with `_FILE` to read credentials from a mounted file. For example, PostgreSQL can read its initialization password from `POSTGRES_PASSWORD_FILE`.

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this model:

- `POSTGRES_PASSWORD_FILE` contains the **path** to the secret file, not the password itself.
- Local Docker Compose can mount the file contents into the container at `/run/secrets/db_password` per supported mechanics.
- `config` output may still display the **file path** and secret name; do not let that justify printing the full model publicly.
- `./secrets/db_password.txt` still requires protection on the **host filesystem**, backups, CI permissions, and source control.
- Across different platforms, enforcing modes/UID/GID on file-backed secrets has specific limits. Never treat local Compose as an encrypted secret vault or KMS.

### 7.2 Not Every Image Supports `*_FILE`

The `_FILE` suffix **is not a universal feature automatically supported by every application**. It works only if the entrypoint/application explicitly supports reading files via that variable name.

If an image lacks support, you must:

- Implement file-based secret reading in application code.
- Integrate a secret manager and appropriate runtime identity.
- Use a reviewed mechanism to feed secrets to the process without logging them.
- Never write a wrapper that `cat`s a secret and `echo`/prints it to stdout.

Putting passwords into a mounted file avoids certain environment-exposure paths, yet **does not eliminate all risks**. Who can read files in the container/host or control Docker Engine must still be governed.

### 7.3 Organizing Secret Access Permissions

At a minimum:

- Never commit secret files to Git.
- Add appropriate ignore rules for `secrets/`, `.env` files containing secrets, and debug output files.
- Set appropriate filesystem permissions; on POSIX use `chmod 600` for private files, while considering the executing user.
- CI should use short-lived credentials with minimal scope whenever possible.
- Never copy secrets into build contexts, image layers, or Compose config artifacts.
- Maintain rotation, revocation, and incident response procedures.
- Separate production secrets from untrusted PR validation jobs.

## 8. Practice A — Building a Compose File With a Dummy Secret and Validating With `--quiet`

**Objective:** create a Compose file **with a secret path**, run validation without printing the model, check exit codes, and distinguish sensitive configuration from dummy lab fixtures.

This lab requires only the **Docker Compose CLI** and a shell for validation; **no PostgreSQL container needs to run**. Never use real passwords, registries, or tokens.

### 8.1 Directory Structure

```text
config-safe-lab-010/
├── compose.yaml
├── .env.example
├── .gitignore
└── secrets/
    └── db_password.txt
```

Files under `secrets/` are strictly for the lab and must be excluded from source control. If practicing on Windows/PowerShell, adapt file creation/permission steps to native syntax.

### 8.2 Create the Compose File

Create `compose.yaml`:

```yaml
name: config-safe-lab-010

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend

  inspector:
    image: busybox:1.36
    command: ["sh", "-c", "echo config-validation-demo; sleep 300"]
    environment:
      APP_MODE: ${APP_MODE:-development}
    depends_on:
      db:
        condition: service_started
    networks:
      - backend

networks:
  backend:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Because the goal is **configuration validation**, do not run `docker compose up` in this lab. If you decide on your own to run the stack, PostgreSQL will initialize a database and create a named volume; during cleanup, avoid `down --volumes` if data must be kept. This image/version and setup are a learning example, not complete production hardening.

### 8.3 Create a Dummy Secret for Testing

In the lab directory with a POSIX shell:

```bash
mkdir -p secrets
printf '%s\n' 'fixture-only-not-a-real-password' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

The string `fixture-only-not-a-real-password` is strictly **dummy data, never for production**. Never paste a real token/password to "make the test realistic."

Create `.env.example` with non-sensitive values only:

```dotenv
APP_MODE=development
```

Create `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
resolved-compose.yaml
resolved-compose.json
compose-debug.log
```

`.gitignore` prevents Git from adding untracked files matching patterns; it **does not remove already-committed secrets** and does not stop CI/artifact tools from collecting files. Do not treat ignoring files as a complete security system.

### 8.4 Validate Without Printing the Model

```bash
docker compose version
docker compose -f compose.yaml config --quiet
```

If the configuration is valid under your current Compose version, `config --quiet` succeeds and **does not print the merged YAML**. Certain warnings/errors on stderr may still appear depending on conditions, so treat logs cautiously.

You can use a status-printing script:

```bash
if docker compose -f compose.yaml config -q >/dev/null 2>&1; then
  printf 'PASS: Compose model accepted\n'
else
  printf 'FAIL: Compose model rejected\n' >&2
  exit 1
fi
```

This output is safe to publish in a learning environment because it **contains no interpolated values**. To diagnose why it failed, see the troubleshooting section and use dummy data in a controlled debug environment.

### 8.5 Inspect Service Names at Lower Sensitivity

In the lab, there is no internal info to protect:

```bash
docker compose -f compose.yaml config --services
```

Expected output shows `db` and `inspector`. This has a **smaller output surface** than the full config, though service names can still be internal information in a real project.

### 8.6 Prove `config` Is Not `up`

After `config --quiet`, simply check `docker compose ps -a` in the same project if you want to observe; no containers exist because the lab never ran `up`.

```bash
docker compose -f compose.yaml ps -a
```

For a fresh, unstarted lab project, output normally shows zero project containers. Do not claim `config` failed because of this; `config` is not responsible for starting services.

## 9. Practice B — Observing Exposure Risk Using a Dummy Value

**Objective:** understand why full-print commands can leak data, using only a non-secret **marker string** in an isolated environment. Never run on a CI machine holding real credentials and never save output as an artifact.

### 9.1 Minimal YAML Intentionally Putting a Dummy Value in `environment`

In a **separate demo directory**, create a minimal `compose.yaml`:

```yaml
name: interpolation-demo-010

services:
  demo:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 300"]
    environment:
      DEMO_VALUE: ${DEMO_VALUE:-fixture-only-no-secret}
```

`DEMO_VALUE` must **never** contain a real password.

### 9.2 Compare Two Types of Output

With a file holding only a dummy value, observe:

```bash
docker compose config --quiet
docker compose config
```

The first validates without printing the full YAML. The second prints the processed model, which may show:

```yaml
environment:
  DEMO_VALUE: fixture-only-no-secret
```

This is an **illustrative output excerpt**, not a guarantee that real output uses identical indentation or key ordering across every Compose version.

Imagine `DEMO_VALUE` were a real token: the value would appear in terminal scrollback, screen recordings, job logs, or redirected files.

### 9.3 Avoid "Testing Leaks" With Real Secrets

You do not need a production token to prove exposure risk. A dummy fixture suffices to trace the data path. If a real secret was ever printed, never paste it again to describe the bug; move straight to incident response and rotation.

## 10. Validating Multiple Compose Files and Environments Without Printing Config

### 10.1 Invoke the Exact File Set Planned for Deployment

If a project has `compose.yaml` and `compose.prod.yaml`, validation must test the **exact same file order** intended for deploy:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
```

Checking `compose.yaml` alone might PASS while the production override renders the model invalid. Conversely, checking the override alone does not prove the final merged set is right.

### 10.2 Deliberately Select Interpolation Sources

When using a dummy-value file for CI, pass CLI `--env-file` per supported version/configuration:

```bash
docker compose \
  --env-file .env.validation \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
```

`.env.validation` here holds **dummy or non-sensitive values only**. If the shell already has variables of the same name, precedence can alter results; verify **precedence rules** for your Compose version and runner.

Never conclude "since `--env-file` was passed, all production values are neutralized." For real isolation, run the job with least-privilege environment scoping and only needed variables.

### 10.3 Profiles and Activated Service Sets

If the file includes optional services:

```yaml
services:
  api:
    image: example/api:dev

  debugger:
    image: busybox:1.36
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 300"]
```

Validate per profile:

```bash
docker compose --profile debug config --quiet
```

Whether the full model or a profile-filtered service set validates as expected must be verified with the Compose CLI, because cross-profile `depends_on` relationships can produce invalid combinations. Never treat default validation as proof that all profiles/overrides are valid.

### 10.4 Compose Control Variables Can Also Alter Checks

Settings such as project name, Compose files, profiles, environment files, and Docker context can alter which model is selected or where it runs. In CI:

- Explicitly pass `-f` when multiple files exist to avoid picking the wrong one.
- Explicitly pass profiles when needed.
- Use dummy values for potentially sensitive interpolation variables.
- Restrict permissions on secret files.
- Never accidentally carry a production deploy step's environment into a PR validation step.

Validation stability depends on **deterministic inputs**, not solely on `--quiet`.

## 11. CI Pattern Emitting Only PASS/FAIL to Logs

### 11.1 A Small POSIX Script

Use in a job with Docker Compose CLI installed, in a workspace containing only **test fixtures**:

```bash
#!/usr/bin/env sh

# Do not enable set -x. Do not print environment variables or interpolated config.
set -u

if docker compose -f compose.yaml config --quiet >/dev/null 2>&1; then
  printf '%s\n' 'compose-validation=PASS'
else
  printf '%s\n' 'compose-validation=FAIL' >&2
  exit 1
fi
```

The script installs no applications, pulls no images on its normal validation path, and logs no model. Environments may still impose requirements when resolving paths/options, so test against the real Compose CLI in use.

**The most important safety condition is the data source:** untrusted PR jobs should use fixtures and receive zero production credentials. If real secrets are never loaded, leak risk from validation output drops sharply.

### 11.2 Separating Two Pipelines With Different Trust Levels

```mermaid
flowchart LR
    PR["Pull request / untrusted code"] --> FIX["Synthetic env + fake secret files"]
    FIX --> VALID["compose config --quiet"]
    VALID --> RESULT["PASS/FAIL only for PR"]
    MAIN["Trusted protected branch"] --> APPROVE["Policy / environment approval"]
    APPROVE --> DEPLOY["Deploy runtime with secret manager"]
    DEPLOY --> SMOKE["Readiness / integration tests in restricted environment"]
```

In CI/CD:

- **PR validation job:** no production secrets, no privileged Docker daemon socket unless required, no artifacts holding resolved config.
- **Deploy job:** runs only from protected branches/events, requires review, minimal scoped credentials, and runtime verification.
- **Incident debug job:** data and logs strictly restricted, using samples or verified redaction, never posted to public PRs.

Never add an automatic "diagnostic" step that prints the entire environment on job failure; many secret leaks originate from that habit.

### 11.3 Do Not Rely Solely on CI Masking

CI masking may fail to mask:

- Encoded/transformed secrets.
- Values embedded inside a URL.
- Split, escaped, or multiline values.
- Secrets written into downloadable artifacts rather than logs.
- Screenshots, debug copies, or publicly readable pipeline files.

Therefore, **never producing secret output in the first place** is far better than relying on CI log filters.

### 11.4 Do Not Write Resolved Compose Files in Jobs

If a downstream tool needs to read config, do not rush into:

```bash
# Unsafe pattern when output may hold credentials:
docker compose config > /tmp/resolved-compose.yaml
```

Evaluate whether that tool can read the **raw declarations + dummy variables** or needs only an **allowlisted metadata subset**. If the full resolved model is genuinely required, handle it as a sensitive document: keep it inside an authorized environment, never upload as an artifact, limit retention, and delete securely upon completion.

**Never use a simple regex stripping lines containing `PASSWORD` and assume output is redacted.** Secrets can appear in URLs, commands, labels, or other fields missed by regexes.

## 12. Validating Config Safely Does Not Mean Runtime Is Safe

### 12.1 Four Verification Layers

| Layer | Question | Example tools/observations |
| --- | --- | --- |
| **Compose model** | Are YAML/structure/variables/dependencies accepted by Compose? | `docker compose config --quiet` |
| **Policy and security** | Any unsafe published ports, Docker socket mounts, root users, or exposed credentials? | Approved reviews/OPA/linters, secret-source scanning |
| **Container runtime** | Can images pull/build/run, and are volumes/paths/ports valid? | Deploy in lab, `docker compose ps`, Engine logs |
| **Application behavior** | Are APIs/databases ready and behaving properly? | Smoke tests, DB queries, health/readiness, integration tests |

A config with `ports: ["0.0.0.0:5432:5432"]` can be **syntactically valid** yet violate organizational security policy. A service using an image from an untrusted registry can also PASS `config -q`.

### 12.2 `--quiet` Does Not Hide Secrets at Runtime

If YAML still declares:

```yaml
environment:
  API_TOKEN: ${API_TOKEN}
```

then even though `config --quiet` prints no token, that value is still passed into the environment when the container is created. Monitoring tools, `inspect`, or processes with sufficient privileges can observe the environment per the system security model.

Thus **two independent problems** must be solved:

- **Reduce exposure surface during validation:** use `config --quiet`.
- **Design runtime secret governance:** file-backed secrets, secret managers, runtime identities, permissions, and auditing.

### 12.3 `compose.yaml` Itself Is Part of the Supply Chain

Compose contents can modify networks, volumes, image sources, secret mounts, and commands; an untrusted pull request can redirect where data is sent once a stack runs.

Config validation **is never enough to permit running** an untrusted Compose file alongside credentials or a privileged Docker socket. CI must control who may alter deployment manifests, image digests, secrets, and runtime environments.

## 13. How to Debug Errors When Full Output Is Disabled

### 13.1 A Layered Workflow

When `config --quiet` fails:

1. Verify the right file is selected: `compose.yaml` or another override file.
2. Check CLI version: `docker compose version`.
3. Inspect the relevant YAML section **in secret-free source** and verify indentation/schema.
4. Check whether static file paths, `env_file` files, and dummy secret files exist.
5. Confirm required variables were supplied **with dummy fixtures**, not production passwords.
6. Reproduce in an authorized debug environment where diagnostics cannot leak to CI/public logs.
7. Fix the error and rerun `config --quiet` with the exact planned flags/overrides.
8. Only once config is valid, proceed to policy checks, build/pull, and runtime tests.

### 13.2 Reproducing Errors With Dummy Values

Suppose YAML requires:

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DATABASE_HOST: ${DATABASE_HOST:?Required DATABASE_HOST}
```

If the variable is unset, Compose reports an interpolation error. Supply a **syntactically valid dummy hostname** to continue checking:

```bash
# Use non-sensitive placeholder only for test environments.
DATABASE_HOST=db.example.invalid docker compose config --quiet
```

This is POSIX shell syntax; PowerShell requires `$env:DATABASE_HOST` or appropriate env setup. Domain `example.invalid` is strictly a non-routable placeholder.

Custom error messages in interpolation expressions can also appear on stderr; **never embed passwords, tokens, or personal data inside error strings**.

### 13.3 When Is Running Full `config` Acceptable?

Only when:

- You have confirmed all inputs are **dummy/non-sensitive data**; or
- You are inside an authorized debug environment where stdout/stderr, terminal recordings, history, and artifacts are properly controlled.

Even in authorized environments, limit screenshots and output sharing. If you must relay details to someone unauthorized to view secrets, **manually construct an allowlisted report** containing service names, PASS/FAIL status, and rewritten config errors—never raw resolved config.

## 14. Common Scenarios and Safe Handling

| Symptom | Common cause | Safe remediation |
| --- | --- | --- |
| `config` prints passwords into CI | Default output used with secret-bearing environment | Switch to `--quiet`, remove secrets from validate job, handle credential leak |
| `config --quiet` still prints warnings | Compose stderr/diagnostics are not suppressed as model output | Restrict logs, redirect output where appropriate; review privately |
| `config -q` PASSES yet `up` fails | Runtime/network/image/port/volume not tested by `config` | Inspect runtime/Engine logs in authorized environment |
| Used `--no-interpolate`, yet token stays in output | Literal token or non-interpolation source | Stop using full output; remove secret from source and adopt secret management |
| Used `--no-env-resolution`, yet password leaks | Password in `environment` or other interpolation source | Never treat flags as redaction; use `config --quiet` |
| `--environment` leaks secret | Prints interpolation environment values | Never invoke on CI/public logs when credentials exist |
| Thought JSON was less sensitive than YAML | JSON changes only output format | Never export full resolved model |
| `.env` not sent into container as expected | Confusing interpolation input with container environment | Check `environment`/`env_file` using fixtures, never log secrets |
| Compose values differ between laptop and CI | Shell env precedence, `--env-file`, working dir, override files | Pin inputs, use validation fixtures, check CLI version |
| Single file PASSES yet combination FAILS | Override breaks schema/service relationships | Validate exact `-f` chain in deployment order |
| Missing dependency when `debug` profile is off | Profile/dependency graph changed | Validate each actual profile/combination |
| Required variable unset | Interpolation requires `:?` or `?` | Supply fake values in CI; real secrets only in deploy job |
| `config --services` leaks internal service names | Topology is also sensitive info | Print only if policy permits; use PASS/FAIL if needed |
| Secret file path missing | Fixture not created or wrong working directory | Create dummy file in CI and verify path |
| Secret file committed despite `.gitignore` | Ignore does not untrack already-committed files | Purge from history per procedure, rotate, and audit secret |
| Secret leaked in deleted log still has copies | CI artifacts, backups, caches, or notifications | Incident response, revoke/rotate, audit all copies |
| CI reports PASS yet service gets empty password | Valid config model does not validate real password | Policy check presence via fixtures; runtime test via securely provisioned secret |
| Masked `PASSWORD` line yet URL still leaked | Regex too narrow | Stop ad-hoc redaction; emit only allowlisted fields |
| `docker inspect` prints environment after deploy | Secret placed in runtime environment | Use files/secret manager, restrict Docker Engine permissions |
| Docker context is a remote host | `config` differs from runtime host, paths/mounts differ | Verify Docker context and host backend before deploy |

### 14.1 Minimal Investigation Checklist

When alerted that a "secret appeared in CI logs," never start by deleting the log and calling it done. Determine:

- Which secret leaked, whether it is still valid, and what privileges it holds.
- Which logs/artifacts/screenshots/copies contain the secret.
- Who or which systems could have viewed/downloaded the contents.
- How to rotate/revoke it and the blast radius across registries, databases, and cloud resources.
- Root cause of the leak: full `config`, `--environment`, debug mode, shell tracing, or another tool.
- Fix the pipeline so it **never emits that output again**, alongside access and retention controls.

## 15. If a Secret Already Leaked: Respond Properly

### 15.1 Treat the Secret as Compromised

A password or token that appeared in a public log or accessible artifact must be treated as **potentially accessed**, even if the log was later deleted.

Basic procedure:

1. **Stop further spread:** halt pipeline steps printing secrets; restrict log/artifact access.
2. **Scope the incident:** identify affected tokens/accounts/services, timestamps, and storage paths without pasting real values again.
3. **Revoke or rotate** the credential per runbook and priority.
4. **Check audit logs** for anomalous access; preserve evidence per policy.
5. **Purge copies** in CI artifacts, backups, comments, chats, and dashboards per governance and retention rules.
6. **Fix root cause:** adopt `config --quiet`, fake fixtures, file-backed secrets or secret managers, least privilege, and split pipelines.
7. **Verify systems still operate** after rotating credentials and updating configs.
8. **Write an incident report** covering root cause, impact, mitigations, and lessons learned.

Deleting a log message alone **is never enough** while the credential remains valid or copied.

### 15.2 Never Re-Print a Real Secret to Prove It Is Masked

When testing a fix, use an **identifiable dummy value** in an isolated environment. Never reinsert real secrets into tests, comments, consoles, or issues to compare outputs.

If testing redaction in a separate logging system, use a dummy fixture matching the format characteristics (e.g., dashes, equals signs, or newlines) with zero access to real resources.

## 16. Related Security Concerns: Beyond Avoiding `config` Output

### 16.1 Docker Engine Permissions Are Highly Sensitive

Users authorized to control Docker Engine generally hold broad power over containers, mounts, and environments. Keeping `config` from printing secrets **does not prevent** an Engine administrator from reading runtime data or launching new containers with sensitive mounts.

Therefore:

- Never grant Docker socket/daemon API access to PR check jobs unnecessarily.
- Never run containers `--privileged` to work around a Compose interpolation issue.
- Separate Compose/config management permissions from production deployment permissions where possible.
- Enforce secret managers, credential scoping, and auditing where runtime executes.

### 16.2 Sensitive Information Can Live Outside `environment`

A Compose model can contain:

- Private registry references and internal domains.
- Host mounts to sensitive files.
- HTTP credentials embedded in URLs.
- Labels carrying account/project IDs.
- Commands/entrypoints passing sensitive arguments.
- Custom DNS, network names, or internal IPs.
- Build args misconfigured to carry secrets.

Therefore, **filter safe output using an allowlist**, rather than relying on a regex looking for `PASSWORD`.

### 16.3 Handling Information During Builds

Dockerfiles/BuildKit and Compose `build:` can use build args, contexts, and secret mounts. `docker compose config --quiet` **does not detect leaks inside Dockerfiles or image layers**. When secrets are needed at build time, prefer supported build secrets rather than putting them in `ARG`/`ENV` where they persist in images.

A secure pipeline separates **Compose model checks**, **Dockerfile/build checks**, **image scanning**, and **runtime testing**.

### 16.4 Repository and Review Policies

Changes such as publishing database ports, adding privileged mounts, changing registry images, or adding `env_file` with credentials require review. On PRs:

- Validate using fake environments.
- Scan files to catch accidentally committed secrets.
- Verify Dockerfiles/build contexts contain no credentials.
- Review CI job permissions and triggering events.
- Require approval before deploying to environments holding secrets.

## 17. Team Adoption Checklist

### Before Writing Configuration

- [ ] No hardcoded passwords/tokens/private keys in `compose.yaml` or override files.
- [ ] Distinguished `.env` (interpolation) from `env_file` (container environment).
- [ ] Where possible, applications read secrets from **files/secret managers**, not environment variables.
- [ ] Secret files live outside source control, with minimal permissions and rotation workflows.
- [ ] No mounting the Docker socket, host filesystem, or secret files more broadly than required.
- [ ] Identified topology/URL/path fields that count as internal information.

### During Validation

- [ ] Use `docker compose config --quiet`/`-q` as the default step.
- [ ] Use exit codes to report PASS/FAIL; do not parse full output.
- [ ] Never enable shell tracing or unnecessary debug output.
- [ ] Never call `--environment` or output full JSON/YAML in CI logs.
- [ ] Never write resolved Compose files in directories that can be committed/uploaded.
- [ ] Use dummy fixtures in PR jobs; never grant production credentials.
- [ ] Validate with exact `-f` order, profiles, and variable sources planned for deploy.
- [ ] Open diagnostics only in authorized environments or with dummy data.
- [ ] Check Compose CLI version and supported flags.

### Before/After Real Deployment

- [ ] Policy/security checks verify ports, mounts, images, users, and resource limits.
- [ ] Config passing `config` is paired with smoke tests/health/readiness checks.
- [ ] Image digests, secrets, volumes, and backups match the target environment.
- [ ] Never post resolved configs, `docker inspect` environments, or credentials to tickets/chat.
- [ ] Logs/artifacts have appropriate access controls and retention.
- [ ] Have a revocation/rotation runbook ready if secrets ever leak.

## 18. Self-Check Questions

1. **What can default `docker compose config` expose?** It can print the interpolated and resolved model, including sensitive environment values or metadata.
2. **Which command should be used when you only want to know if a config is valid?** `docker compose config --quiet` or `-q`.
3. **Does `--quiet` protect against every form of secret leak?** No. Stderr diagnostics, source files, runtime environments, and other CI systems still carry risk.
4. **What does exit code 0 from `config -q` prove?** The Compose CLI accepted the model under validation checks; it does not prove services can run or are ready.
5. **Why is `--format json` not a redaction solution?** It only changes full output formatting without removing sensitive values.
6. **Why should `--environment` be avoided in CI containing secrets?** It can print the environment used for interpolation, including credentials.
7. **Does `--no-interpolate` guarantee hiding literal passwords in YAML?** No. Hardcoded values still remain.
8. **Does `--no-env-resolution` guarantee blocking secrets from `environment`?** No. That is a different mechanism from resolving service env files.
9. **Does `.env` automatically supply every variable to every container?** No; container environments must be declared via corresponding service mechanisms.
10. **How does service `env_file` differ from CLI `--env-file`?** One supplies the container environment, the other supplies Compose CLI interpolation sources.
11. **Should real passwords be passed into untrusted pull-request validation jobs?** No. Use dummy fixtures and least privilege.
12. **Why not run `config | tee config.log`?** It saves the processed model into a log file that may be shared or uploaded.
13. **Is `config --services` completely non-sensitive?** No. Service names can disclose topology, even without printing environment values.
14. **Are file-backed secrets automatically encrypted in local Compose?** Not by default; source files and host permissions must still be protected.
15. **Does `POSTGRES_PASSWORD_FILE` work for every application?** No. The image/entrypoint must explicitly support reading secrets from that file path.
16. **Why is `.gitignore` insufficient once a secret has been committed?** Ignoring does not remove values from history or already-created copies.
17. **Does `docker compose config -q` pull images to test registry auth?** It is not a pull/runtime test on its normal validation path.
18. **Can a main Compose file PASS while a production override FAILS?** Yes. Validate the exact file set/layers used at deploy time.
19. **Why must profiles be specified when validating?** Active service sets and dependency graphs can vary by profile.
20. **If stderr contains sensitive variable names, what should you do?** Restrict logs, reproduce with dummy data, and inspect inside an authorized environment.
21. **Why shouldn't CI masking be relied on as the sole defense?** Secrets can be transformed, split across lines, or saved in artifacts where masking does not apply.
22. **How do you prove output-leak behavior without using real secrets?** Use an identifiable dummy value in a test environment.
23. **If a password was printed in a CI log, is deleting the log enough?** No. Assess scope, revoke/rotate, and handle copies/auditing.
24. **Why must output showing registry URLs and host paths also be protected?** They can reveal infrastructure, namespaces, or internal details.
25. **Does `docker compose config --quiet` verify business logic or database migrations?** No; separate integration tests, healthchecks, and policies are required.
26. **Should a regex matching `PASSWORD` be used to redact a full model?** Not as the sole control, since secrets can live in URLs, labels, commands, and other fields.
27. **When is it acceptable to run full `docker compose config` for debugging?** When inputs are guaranteed dummy data or in an authorized environment with protected logs/outputs.
28. **Why is replacing sources with dummy fixtures helpful?** It preserves exact structure to catch syntax errors without exposing real credentials.
29. **If `config` PASSES yet runtime DB connection fails, where should you check?** Image, host/network, service credentials via secure channels, logs, readiness, and dependencies.
30. **What is the most important principle of this lesson?** **Never produce secret-bearing output when the task only requires configuration validation status**.

**Key takeaway:** `docker compose config` is very useful, yet **its processed model can contain sensitive values**. When you only want to validate configuration, prefer **`docker compose config --quiet` and exit codes**, use **dummy values** for lint/PR jobs, never print `--environment` or full YAML/JSON into CI logs, and never treat `--no-interpolate`/`--no-env-resolution` as general-purpose secret redactors. Combine **file-backed secrets/secret managers, least-privilege access, manifest reviews, runtime tests, and rotation procedures** to protect both validation steps and running systems.
