# Protecting Credentials with Environment Variables or Secret Stores

> **Chapter:** Collection with Telegraf. **Scope:** Protecting usernames/passwords, API tokens, and credentials that Telegraf needs to pull metrics from services or write data to InfluxDB. This lesson focuses on how secrets are supplied to the agent, environment variable interpolation, secret stores, access permissions, rotation, and verification. Examples use Telegraf 1.x; plugins and secret stores have individual minimum version requirements, so check your deployed binary.

## 1. Why Must Credentials Be Managed Separately?

A Telegraf agent may require a username/password to query an HTTP endpoint or write to InfluxDB OSS 1.x, a bucket-write token for InfluxDB 2.x, a database-write token for InfluxDB 3 Core, or credentials for an upstream metrics service. If credentials sit directly inside configuration files, anyone able to read the file obtains the secret. If the file is committed to Git, secrets linger in commit history even after removal in a later commit.

Substituting credentials with environment variables separates values from TOML, yet environment variables **are not a secret vault on their own**. Values can still leak via process environments, service configs, container metadata, crash dumps, or debugging tools. Telegraf also provides **secret store plugins** to fetch credentials from keyrings, systemd credentials, Docker secrets, Vault, or other supported backends; the config stores only references rather than values.

The right choice depends on where the agent runs, the Telegraf version, target plugin options, and how your system manages secrets. The goal is delivering the right credential to the right agent, keeping secrets out of ordinary config files, scoping permissions narrowly, and rotating credentials without prolonged ingest disruption.

### Learning Objectives

After this lesson, you can:

- Distinguish environment variables from secret stores and recognize the security boundaries of each mechanism.
- Use `${VAR}` and `${VAR:?message}` syntax with valid TOML types and avoid dangerous defaults for credentials.
- Configure secret references `@{store_id:secret_name}` on plugin options that actually support them.
- Choose OS keyring, systemd credentials, Docker secrets, or Vault by deployment environment.
- Rotate tokens/passwords and verify connectivity without printing secrets.

## 2. Threat Model: Where Can Credentials Leak?

| Location | Risk | Mitigation |
|---|---|---|
| `telegraf.conf` in repository | Secrets remain in Git history, forks, or pull requests | Keep only placeholders/references; never commit secrets |
| Config file on host | Users with file read access obtain tokens | Restrict filesystem permissions; use a secret store where suitable |
| Shell history | Commands like `export TOKEN=...` or `telegraf secrets set ...` save literal values | Never type literal secrets into commands; use safe input/provisioning workflows |
| Process environment | Users with sufficient OS privileges can read process env or dumps | Restrict user/root privileges; prefer secret stores for sensitive credentials |
| systemd unit / `EnvironmentFile` | `Environment=` or env files may be world-readable | Lock down file permissions; prefer systemd credentials over env where possible |
| Docker metadata | Variables in `environment:` appear in `inspect`/metadata | Use Docker secrets and `secretstores.docker` |
| Kubernetes Pod spec / etcd | Secrets via env or manifests can leak to anyone able to read API/etcd | RBAC, etcd encryption, Secret volumes/CSI, or external secret managers |
| Logs and support bundles | Credentials may appear in error context or interpolated configs | Redact; never dump effective config or request headers |
| Backups and CI artifacts | Config copies may contain old credentials | Encrypt, restrict readers, set retention and deletion policies |

No mechanism makes a credential vanish from the process when a plugin needs it to authenticate. Secret stores **reduce where secrets are stored and exposed**, while host access, agent permissions, memory, network, and logs must still be controlled.

### 2.1. Three Layers of Protection

- **Secret at rest:** where the credential is originally stored, e.g., OS keyring, encrypted file, systemd credential, Docker secret, or Vault.
- **Secret delivery:** how the credential reaches Telegraf at startup/runtime, e.g., environment, credential directory, or secret store plugin.
- **Secret use:** plugin uses the credential to connect to sources or InfluxDB; requires TLS and least privilege.

A token stored in Vault that gets copied into TOML or logs during deployment can still leak. A token injected via environment variable stays out of config files yet may still be readable from process environment or container metadata.

### 2.2. Grant Least Privilege

Telegraf credentials should carry only the permissions required by the pipeline:

- Writers should only write to the database/bucket designated for that agent or tenant.
- Input credentials should only read required metrics endpoints.
- Never assign admin tokens, org-wide tokens, or personal user passwords to agents.
- Issue separate credentials per environment and per agent group when independent revocation is needed.
- Enforce expirations, auditing, and rotation workflows; avoid one immutable token shared across the entire fleet.

For InfluxDB OSS 1.x, `outputs.influxdb` uses HTTP username/password when authentication is enabled. For InfluxDB 2.x, `outputs.influxdb_v2` uses token and bucket/org. For InfluxDB 3.x, `outputs.influxdb_v3` uses token. Secret mechanisms in Telegraf do not replace configuring authorization on InfluxDB itself.

## 3. Environment Variables in Telegraf

### 3.1. Interpolation Happens Before TOML Parsing

In configuration files, reference variables with `${VARIABLE_NAME}`. Telegraf substitutes variables **before parsing TOML**, so quotes must match the type of the final value:

| Substituted Value | How to Write in TOML | Example |
|---|---|---|
| String | Wrap in double quotes | `token = "${INFLUX_TOKEN}"` |
| Number | Do not quote | `metric_batch_size = ${BATCH_SIZE}` |
| Boolean | Do not quote | `skip_database_creation = ${SKIP_DB_CREATE}` |
| URL inside string array | Variable inside TOML string | `urls = ["${INFLUX_URL}"]` |

InfluxDB 2.x output example:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_URL}"]
  organization = "${INFLUX_ORG}"
  bucket = "${INFLUX_BUCKET}"
  token = "${INFLUX_TOKEN}"
```

Telegraf reads variables from the **environment of the agent process itself**. Variables set in an admin's interactive shell that are not passed into the service/container will not affect the running agent.

### 3.2. Requiring Credentials Explicitly

Telegraf supports shell parameter expansion:

| Syntax | Meaning |
|---|---|
| `${VAR}` | Replaced with `VAR`; if unset, value may become empty |
| `${VAR:-default}` | Uses `default` if `VAR` is unset or empty |
| `${VAR-default}` | Uses `default` only if `VAR` is unset |
| `${VAR:?message}` | Errors out if `VAR` is unset or empty |
| `${VAR?message}` | Errors out if `VAR` is unset |

For mandatory credentials, fail fast rather than silently falling back to defaults:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_URL:?INFLUX_URL is required}"]
  organization = "${INFLUX_ORG:?INFLUX_ORG is required}"
  bucket = "${INFLUX_BUCKET:?INFLUX_BUCKET is required}"
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN is required}"
```

Never write `token = "${INFLUX_TOKEN:-demo-token}"` in production configs. If the variable goes missing, the agent may run with a bogus credential or wrong target, triggering auth failures and backlog buildup. Error messages should name only the **variable name**, never the secret value.

### 3.3. Data Types and Special Characters

Telegraf substitutes text before TOML parsing. If `BATCH_SIZE=1000`, write `metric_batch_size = ${BATCH_SIZE}` so TOML sees an integer. Writing `metric_batch_size = "${BATCH_SIZE}"` gives TOML a string and the plugin may reject the type. Likewise, `token` must be a double-quoted string.

If a string contains double quotes, backslashes, or special characters, ensure the substituted result remains valid TOML. Do not interpolate secrets into arbitrary TOML strings without controlling escaping.

### 3.4. Supplying Variables by Execution Environment

**Linux/macOS shell** (illustrating passing variables to a child process):

```bash
INFLUX_URL="https://influx.example.internal" \
INFLUX_ORG="platform" \
INFLUX_BUCKET="metrics_prod" \
INFLUX_TOKEN="VALUE_INJECTED_BY_SECURE_PROVISIONING" \
telegraf --config /etc/telegraf/telegraf.conf
```

`VALUE_INJECTED_BY_SECURE_PROVISIONING` is a placeholder, not a usable token. Never type real tokens into shell commands, scripts, or terminal history. Shell variables are not automatically inherited by an already-running systemd service.

With `.deb`/`.rpm` packages, Telegraf documentation supports declaring environment variables in `/etc/default/telegraf`, which the service reads at startup. If using this approach, restrict file permissions and keep only essential variables. That file remains plaintext storage if tokens are stored inside it.

**Windows PowerShell:** `$env:INFLUX_TOKEN` belongs only to that PowerShell process and child processes launched from it. A Windows service running under another account does not pick up variables from an interactive terminal. Never type literal tokens into commands since commands can be saved in history; use the service account's secret provisioning mechanism or Windows Credential Manager.

### 3.5. Security Limits of Environment Variables

Environment variables are convenient when deployments share one template across environments, secrets are injected by a service manager/orchestrator, or a plugin lacks secret store support for a specific option. However:

- Never commit `.env` files containing secrets; `.gitignore` does not erase previously committed secrets.
- Do not put `Environment=` in systemd unit files if unit files are broadly readable.
- Restrict read permissions on `EnvironmentFile`; do not share one user account across unrelated agents.
- Never log the environment or post-interpolation configuration.
- When a secret store plugin supports the required option, prefer direct secret references over environment variables holding long-lived tokens.

## 4. Secret Stores: References Instead of Secret Values

### 4.1. Reference Syntax

A secret store plugin is configured with a unique `id`. Other plugins reference secrets using:

```text
@{<secret_store_id>:<secret_name>}
```

Example:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  token = "@{host_keyring:influx_write_token}"
```

`secret_store_id` and `secret_name` allow only letters, digits, and underscores. For example, `host_keyring` and `influx_write_token` are valid; names with hyphens or spaces are invalid. Secret values are supplied by the store at runtime; no real token sits in TOML.

**Not every option on every plugin supports secret references.** Use `@{...}` syntax only when the plugin documentation explicitly lists **Secret store support** for that exact option. If an option does not implement secret resolution, Telegraf errors out; never assume every string option automatically resolves secrets.

### 4.2. Supported Auth Options by InfluxDB Output

| Telegraf Output | Plugin Version | Documented Secret-Store-Supported Options |
|---|---:|---|
| `outputs.influxdb` (InfluxDB 1.x) | Telegraf v0.1.1+ | `username`, `password` |
| `outputs.influxdb_v2` (InfluxDB 2.x/Cloud) | Telegraf v1.8.0+ | `token`, `http_headers` |
| `outputs.influxdb_v3` (InfluxDB 3 Core/Enterprise) | Telegraf v1.38.0+ | `token` |

Example for InfluxDB OSS 1.x:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb]]
  urls = ["https://influx-v1.example.internal:8086"]
  database = "metrics_prod"
  username = "@{host_keyring:influx_username}"
  password = "@{host_keyring:influx_password}"
```

Example for InfluxDB 2.x:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  urls = ["https://influx-v2.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

Example for InfluxDB 3.x (requires Telegraf v1.38.0+):

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v3]]
  urls = ["https://influx-v3.example.internal"]
  database = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

These examples show reference syntax; the actual secrets must exist in the keyring accessible to the **account running Telegraf**. If InfluxDB requires TLS, configure CA/TLS properly; storing a token safely does not protect it in transit over unencrypted HTTP.

### 4.3. Secret Store Plugins and Minimum Versions

| Secret Store | Minimum Telegraf Version | Secret Source / Use Case |
|---|---:|---|
| `secretstores.os` | v1.25.0 | OS keyring: Windows Credential Manager, Linux kernel keyring, macOS Keychain |
| `secretstores.jose` | v1.25.0 | Secret file encrypted with JavaScript Object Signing and Encryption (JOSE) |
| `secretstores.oauth2` | v1.28.0 | OAuth2 tokens; supports two-legged client credentials flow only |
| `secretstores.systemd` | v1.29.0 | Credentials provided by systemd; requires systemd v250+ |
| `secretstores.docker` | v1.27.0 | Docker secrets mounted in containers, default under `/run/secrets` |
| `secretstores.http` | v1.27.0 | Fetch secrets from an HTTP endpoint |
| `secretstores.vault` | v1.37.0 | HashiCorp Vault; pre-provisioned token or AppRole |
| `secretstores.googlecloud` | v1.37.0 | Token-based Google Cloud credentials |

Plugins may be excluded from a Telegraf binary depending on packaging/version. Inspect your actual binary:

```bash
telegraf version
telegraf plugins secretstores
```

Do not assume a running agent includes a plugin based on online documentation or another host.

## 5. Choosing a Secret Store by Environment

### 5.1. OS Keyring: Personal Machines or Single Hosts

`secretstores.os` uses the OS's native credential store:

- Windows: Credential Manager.
- Linux: kernel keyring.
- macOS: Keychain.

Telegraf configuration:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

You can manage secrets in configured stores via `telegraf secrets`:

```bash
telegraf --config /etc/telegraf/telegraf.conf secrets list
telegraf --config /etc/telegraf/telegraf.conf secrets set host_keyring influx_write_token REPLACE_WITH_LAB_TOKEN
```

`REPLACE_WITH_LAB_TOKEN` is a dummy placeholder illustrating syntax. `secrets set` accepts the secret value as a CLI argument; in production, never pass real tokens directly on the command line because shell history, process arguments, or deployment logs can capture them. Use provisioning/keyring tools or non-echoing secret entry workflows instead.

**Common pitfall:** keyrings are scoped to an account/identity. If an admin creates a secret in their login user's keyring while Telegraf runs under a separate service account, the agent cannot read it. Provision secrets under the exact user/service identity. On Windows, a desktop user's Credential Manager is not automatically available to a Windows service running as `LocalSystem` or another service account.

### 5.2. systemd Credentials: Agents Running as Linux Services

`secretstores.systemd` lets Telegraf read credentials provisioned specifically for a service by systemd. Credentials are stored encrypted on the host; at runtime, systemd places credential files in a service runtime directory via `CREDENTIALS_DIRECTORY`. Telegraf reads these files and exposes secrets via `@{systemd:secret_name}`.

Version requirements:

- `secretstores.systemd` plugin: Telegraf v1.29.0+.
- systemd v250+.
- `ImportCredential=` in the default unit requires systemd v254+; otherwise, configure `LoadCredentialEncrypted=` in a service override per systemd/Telegraf docs.

Create an encrypted credential on the host (dummy lab token example):

```bash
sudo systemd-creds setup
sudo install -d -m 0700 /etc/credstore.encrypted
systemd-ask-password -n | sudo systemd-creds encrypt - /etc/credstore.encrypted/telegraf.influx_token
```

`systemd-ask-password` prompts interactively; never pass real tokens via `echo`, command arguments, or shell history. Protect the encrypted credential directory and back up host keys per host security policy.

A service drop-in can supply the credential via `LoadCredentialEncrypted`:

```ini
# /etc/systemd/system/telegraf.service.d/credentials.conf
[Service]
LoadCredentialEncrypted=telegraf.influx_token:/etc/credstore.encrypted/telegraf.influx_token
```

By default, the plugin strips the `telegraf.` prefix from `telegraf.influx_token` to form secret key `influx_token`. If you change the prefix or plugin `prefix` option, ensure the reference name matches.

In `telegraf.conf`:

```toml
[[secretstores.systemd]]
  id = "systemd"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{systemd:influx_token}"
```

Apply and verify the service:

```bash
sudo systemctl daemon-reload
sudo systemctl restart telegraf
sudo systemctl status telegraf
sudo journalctl -u telegraf --since "5 minutes ago"
```

The systemd secret store **works only when Telegraf is launched as a systemd service**; running `telegraf --test` from a terminal does not inherit service credentials. Secrets in this plugin are static for the lifetime of the process; after updating a credential, restart the service to load the new value. Do not use `telegraf secrets set` for systemd credentials; manage them with `systemd-creds`.

### 5.3. Docker Secrets: Agents Running in Containers

In Telegraf v1.27.0+, `secretstores.docker` reads secrets mounted by the Docker runtime, typically under `/run/secrets`. Agent config:

```toml
[[secretstores.docker]]
  id = "docker_secrets"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{docker_secrets:influx_token}"
```

The runtime must mount a secret named `influx_token` into the container at `/run/secrets/influx_token`. When Docker Compose v2 supplies secrets from `file` or `external` sources, the plugin supports `dynamic = true` to pick up runtime changes:

```toml
[[secretstores.docker]]
  id = "docker_secrets"
  dynamic = true
```

`dynamic` applies only to Compose v2 secrets backed by `file` or `external`, not all secret source types. Leave `dynamic=true` off if secrets do not need live rotation while the agent runs.

Minimal Compose example:

```yaml
services:
  telegraf:
    image: telegraf:1.38
    volumes:
      - ./telegraf.conf:/etc/telegraf/telegraf.conf:ro
    secrets:
      - influx_token

secrets:
  influx_token:
    file: ./secrets/influx_token
```

The host source file `./secrets/influx_token` must be protected on the host and never committed to repositories. Secret mounting does not imply the host source file is encrypted at rest. Docker Swarm secrets and Compose local file-backed secrets differ in storage/operational guarantees; verify actual runtime guarantees, file permissions, and container access. Do not use `environment:` for tokens out of convenience; container metadata makes env values easier to inspect.

### 5.4. Vault: Multi-Host Fleets and Centralized Lifecycle

`secretstores.vault` (Telegraf v1.37.0+) fetches secrets from the HashiCorp Vault API. It supports KV v1/v2 and authenticates via a pre-existing token or AppRole. AppRole lets the agent authenticate with a Role ID and Secret ID, after which the plugin manages renewal/lifecycle of the issued token.

Example reading a secret path from Vault KV v2 using a token provisioned securely via the systemd secret store:

```toml
[[secretstores.systemd]]
  id = "systemd"

[[secretstores.vault]]
  id = "vault_prod"
  address = "https://vault.example.internal:8200"
  mount_path = "secret"
  secret_path = "telegraf/production"
  engine = "kv-v2"
  token = "@{systemd:vault_token}"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{vault_prod:influx_write_token}"
```

`vault_token` is a bootstrap token authorized to read that exact Vault path; never store it in TOML/Git. Vault secret store docs also cover AppRole; when using AppRole, supply Role ID/Secret ID per plugin/version requirements, and the plugin manages token lifecycle. When using a static token instead of AppRole, token renewal remains the responsibility of the issuing system.

With Vault, scope policies so the agent reads only its required path, never the entire KV mount. Enable TLS, verify CA/server identity, monitor auth/renewal errors, and maintain a procedure to revoke AppRole Secret IDs if an agent is compromised.

### 5.5. Other Secret Stores

| Plugin | When to Use | Notes |
|---|---|---|
| `secretstores.jose` | Secrets stored in a JOSE-encrypted file | Single password unlocks the store; protect the password and encrypted file backups |
| `secretstores.oauth2` | Need OAuth2 client credentials tokens | Supports two-legged client credentials only; client secret still must be provisioned safely |
| `secretstores.http` | Internal service serves secrets over HTTP API | Protect endpoint, TLS, and authentication |
| `secretstores.googlecloud` | Need token-based Google Cloud credentials | Use appropriate workload identity/permissions |

You do not need to force every credential into one store if operational models differ. An agent can configure multiple stores—keep IDs clear, permissions narrow per store, and avoid circular dependencies between stores.

## 6. Checking Compatibility Before Deployment

### 6.1. Does the Option Support Secret Stores?

Before replacing a TOML string with `@{...}`, check the exact plugin documentation for a **Secret store support** section. For example:

- `outputs.influxdb`: supports `username` and `password`.
- `outputs.influxdb_v2`: supports `token` and `http_headers`.
- `outputs.influxdb_v3`: supports `token`.
- `inputs.http`: plugin docs list support for `username` and `password`.

Do not assume `tls_key_pwd`, `cookie_auth_body`, `client_secret`, or other sensitive options automatically support secret references. Check each option per plugin/version.

### 6.2. Verifying the Deployed Binary

```bash
telegraf version
telegraf plugins secretstores
telegraf plugins outputs
```

The first confirms agent version; the second lists secret store plugins built into the binary; the third confirms output plugins. Newer online docs do not prove an older binary includes a plugin or option.

Secret store IDs and keys must match:

```toml
[[secretstores.os]]
  id = "prod_keyring"

[[outputs.influxdb_v2]]
  token = "@{prod_keyring:influx_write_token}"
```

If the store defines `id = "production"` while the output references `@{prod_keyring:...}`, Telegraf cannot resolve the store. If a secret key contains hyphens or spaces, rename it to alphanumeric/underscores only and update the reference.

## 7. Rotating and Revoking Credentials

### 7.1. Safe Rotation Procedure

1. **Issue a new credential** with the same least privileges and appropriate expiration; keep the old credential active for now.
2. **Provision the new credential into the secret store** or environment of the target agent/service account.
3. **Update the reference** or variable value in deployment config; keep the secret name unchanged if the store allows updating values under the existing key.
4. **Reload or restart the agent** per store semantics. For static stores, perform a controlled restart of Telegraf; rely on dynamic reload only when documented as supported by both plugin and store.
5. **Verify live output** via secret-free logs, test metric write/readback, and ingest lag.
6. **Revoke the old credential** after confirming agents use the new credential and no legitimate consumer still relies on the old one.
7. **Record an audit trail:** who changed it, timestamp, affected agents/tenants, versions, outcome, and rollback plan.

Never revoke the old token immediately after updating Vault/keyring; running agents may still hold the old secret in memory or connection pools.

### 7.2. Dynamic vs. Static Secrets

| Store | Updates While Agent Is Running? | Safe Action |
|---|---|---|
| OS keyring | Default reads once at startup; `dynamic=true` re-reads on plugin access | Without `dynamic`, restart after rotation |
| systemd credentials | Static for the lifetime of the Telegraf process | Update systemd-supplied credential and restart service |
| Docker secrets | `dynamic=true` supports Compose v2 secrets from `file`/`external` only | Confirm source file updated, then verify plugin picked up new value |
| Vault with AppRole | Plugin manages token lifecycle/renewal per AppRole mechanics | Monitor auth/renewal logs; rotate Secret ID per policy |
| JOSE encrypted files | Depends on store config and reader behavior | Verify version/plugin dynamic support; otherwise restart |
| Environment variable | Value fixed in process environment at launch | Update service/container environment and restart/recreate agent |

Never assume SIGHUP/config reload always reloads secrets. Reloading config and re-reading secrets from a store are separate behaviors; check documentation for your specific plugin and version.

### 7.3. When a Credential Leaks

If a token/password has appeared in Git, logs, issues, or chat:

- Revoke/rotate via provider workflow immediately; deleting from the current file does not erase copies already pulled.
- Inspect audit logs and the scope of the leaked credential; determine affected databases/buckets, agents, and exposure window.
- Search for copies in Git history, CI artifacts, backups, and support bundles; purge history per repository policy, without delaying revocation.
- Issue a narrower replacement credential, provision via secret store, and verify ingestion.
- Document the incident, leak vector, and preventive controls.

## 8. Verifying Without Exposing Secrets

### 8.1. Separating Config Checks from Auth Checks

`telegraf --test` validates config parsing and input sampling, yet does not prove outputs wrote successfully. To verify credentials against InfluxDB, run a controlled single write (`--once` or live service) and check the destination. In production, use dedicated test metrics with distinct names/tags rather than injecting dummy data into business measurements.

Never use `cat` to print files containing credentials, dump process environments, or output interpolated TOML configs. Logs should record:

- Agent/version, plugin, endpoint hostname (excluding token/query secrets), bucket/database, and timestamps.
- Auth/write outcome by status or error class.
- `source_id`, `agent_id`, batch/metric counts, and ingest lag.

Logs must **never** record passwords, bearer tokens, `Authorization` headers, URLs with userinfo credentials, or secret-bearing bodies.

### 8.2. Secret Store Verification Checklist

1. Telegraf binary includes the required secret store plugin.
2. Secret store ID and secret name follow valid syntax and exist.
3. Service account/container has access permissions to the store and credential.
4. Target plugin option is documented as supporting secrets.
5. Connectivity to secret manager/OS keyring/systemd/Docker works before outputs need the credential.
6. Token has database/bucket write permission and is unexpired.
7. TLS CA/SAN/hostname verified; certificate checks never disabled as a "quick fix."
8. Agent writes a test metric and destination readback succeeds.

For `secretstores.systemd`, test via the actual systemd service since `CREDENTIALS_DIRECTORY` exists only inside the systemd-managed process context. Do not run Telegraf manually in a shell and assume secrets are missing without reproducing the service context.

### 8.3. Memory Locking

Telegraf locks memory pages holding secrets to reduce the risk of those pages swapping to disk. Locked memory limits must accommodate the active secrets; Telegraf warns if limits are too low. On Linux, check `ulimit -l` for the **service account** and configure the service manager if needed. This mitigates swap exposure, not reading memory by sufficiently privileged OS accounts.

## 9. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Telegraf reports required variable is empty | Variable not passed into service environment | Check `EnvironmentFile`/Pod/Compose of the exact process; use `${VAR:?message}` |
| TOML reports type error | Wrong quoting around number/boolean | Quote strings; leave numbers/booleans unquoted |
| Secret store not found | Wrong ID, plugin absent from binary, or bad key name | Run `telegraf plugins secretstores`; check ID/reference |
| `@{...}` rejected as invalid | Plugin option does not support secret stores | Check Secret store support section for that plugin/version |
| OS store works manually yet fails under service | Keyring belongs to a different OS user than the service account | Provision secret under the exact account/service identity |
| systemd store lacks credential | Run manually; old systemd; wrong credential name/prefix | Run via systemd service; check v250+/v254+, `CREDENTIALS_DIRECTORY`, and prefix |
| Docker store cannot find secret | Secret not mounted in container or wrong path | Check `/run/secrets` inside container and service declaration |
| Vault authentication fails | Wrong Role/Secret ID/token, policy denies path, or TLS error | Verify AppRole, KV mount/path, policy, and CA; never log tokens |
| Agent still uses old token after rotation | Static store or process not restarted | Check dynamic semantics; restart/recreate per runbook |
| Agent runs yet InfluxDB rejects writes | Token expired/under-scoped, wrong bucket/org, or wrong endpoint | Check scope and endpoint with new credential; do not switch to admin token |
| Startup warns about locked memory | Insufficient memlock limit | Check service account limits and adjust for secret count |

## 10. Exercises and Answers

### Exercise 1 — Environment Variable or Secret Store?

A Telegraf agent runs on a single Linux server with one InfluxDB write token. Config is managed via Git and systemd. Compare two ways to supply the secret and highlight the main difference.

**Suggested answer:** You can use a tightly permissioned `EnvironmentFile`, or `secretstores.systemd` with systemd credentials (Telegraf v1.29+, systemd v250+; `ImportCredential` requires systemd v254+). `EnvironmentFile` is simple to set up, yet the token sits in plaintext on disk and enters the process environment. systemd credentials stay encrypted at rest on the host and are injected into service runtime; Telegraf references `@{systemd:influx_token}`. Both still require host/service permission hygiene and rotation.

### Exercise 2 — Fix TOML to Require Token

Config snippet:

```toml
[[outputs.influxdb_v2]]
  token = ${INFLUX_TOKEN:-demo-token}
  urls = ["${INFLUX_URL}"]
```

Fix it so `token` is a string and Telegraf refuses to start if `token` is missing.

**Answer:**

```toml
[[outputs.influxdb_v2]]
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN is required}"
  urls = ["${INFLUX_URL:?INFLUX_URL is required}"]
```

Never leave default fallback tokens in production; tokens must come from the environment or a secret store.

### Exercise 3 — Why Does `@{store:key}` Fail?

An agent sets `outputs.influxdb_v2.token = "@{os_store:influx_token}"` and Telegraf errors. List at least four checks.

**Answer:** Confirm binary includes `secretstores.os`; `[[secretstores.os]] id = "os_store"` is declared; key `influx_token` exists in the right OS user's keyring; the output plugin version supports secret references on `token`; the Telegraf service runs under that identity; the key uses only letters, digits, and underscores.

### Exercise 4 — Rotation with systemd

A service uses `secretstores.systemd`. You replaced the encrypted credential file without restarting Telegraf. Why might the agent keep using the old value?

**Answer:** systemd credentials are supplied to the process at launch and this secret store is static across the process lifetime. Update the credential per systemd mechanics, perform a controlled service restart, confirm output succeeds, and then revoke the old credential.

### Exercise 5 — Choosing a Container Plugin

Telegraf runs in a Docker container with its token runtime-mounted at `/run/secrets/influx_token`. What config and minimum version are needed?

**Answer:**

```toml
[[secretstores.docker]]
  id = "docker_secrets"

[[outputs.influxdb_v2]]
  token = "@{docker_secrets:influx_token}"
```

`secretstores.docker` requires Telegraf v1.27.0+. The secret must be mounted under the exact name by Docker runtime; confirm `token` is supported by `outputs.influxdb_v2` and protect the host source file/volume.

### Exercise 6 — Spotting Leak Paths

A team avoids committing `telegraf.conf` with tokens, yet puts `environment: INFLUX_TOKEN=...` in Compose. Anyone with container metadata access can read the token. Is this full secret management?

**Answer:** No. Environment interpolation merely keeps tokens out of TOML; container environment variables remain exposed in `inspect`/metadata. Use Docker secrets with `secretstores.docker` or a proper secret manager, while restricting Docker daemon/host privileges and protecting host source files.

## 11. Key Takeaways and References

- **Environment variables** are configuration interpolation, not a secret vault. Telegraf substitutes `${VAR}` before parsing TOML; quote according to TOML types and fail fast on mandatory credentials.
- **Secret stores** use `@{store_id:secret_name}` for runtime secret resolution. Only plugin options explicitly documented as supported accept this syntax.
- Pick stores by environment: OS keyring for hosts, systemd credentials for Linux services, Docker secrets for containers, Vault for fleets/centralized lifecycle.
- Check versions: OS/JOSE v1.25, Docker/HTTP v1.27, OAuth2 v1.28, systemd v1.29 + systemd v250+, Vault/GoogleCloud v1.37, output v3 v1.38.
- Rotation requires provisioning the new secret, reloading/restarting the right process, verifying write/readback, and only then revoking the old secret.
- Protect secrets at rest, in transit to the process, at point of use, over TLS, in logs, and in backups; never share admin tokens across agents.

Official references:

1. [Telegraf — Use environment variables in configurations](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — `${VAR}`, shell parameter expansion, TOML quoting, and supplying service env vars.
2. [Telegraf — Use secrets in configurations](https://docs.influxdata.com/telegraf/v1/configuration/secrets/) — `@{store_id:secret_name}` syntax, runtime resolution, supported options, and memory locking.
3. [Telegraf — Secret store plugins](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/) — store list, minimum versions, and credential sources.
4. [Telegraf — OS secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/os/) — Linux kernel keyring, Windows Credential Manager, and macOS Keychain.
5. [Telegraf — systemd secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/systemd/) — systemd credentials, `CREDENTIALS_DIRECTORY`, `ImportCredential`, and `LoadCredentialEncrypted`.
6. [Telegraf — Docker secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/docker/) — `/run/secrets`, Compose v2, and dynamic secrets.
7. [Telegraf — HashiCorp Vault secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/vault/) — KV v1/v2, tokens, and AppRole.
8. [Telegraf — InfluxDB v1 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/) — secret support for `username`/`password`.
9. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — secret support for `token`/`http_headers`.
10. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — secret support for `token`, requires Telegraf v1.38.0+.
11. [Telegraf — Run as a service](https://docs.influxdata.com/telegraf/v1/administer/run-as-service/) — systemd unit, `/etc/default/telegraf`, reloading/restarting services.
