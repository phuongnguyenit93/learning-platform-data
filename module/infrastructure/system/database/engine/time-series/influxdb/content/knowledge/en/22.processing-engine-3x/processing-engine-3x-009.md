# Authorization, Secret Protection, and Limiting the Blast Radius of Plugin Code

> **Chapter:** Processing Engine (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Securing InfluxDB 3 Core and Enterprise when running Python plugins via the Processing Engine: trust boundaries, code and trigger deployment permissions, tokens, secrets, dependencies, trigger restrictions, host-level sandboxing, network/resource controls, auditing, and incident response. Examples must be verified against your running InfluxDB 3 edition and version.

## 1. Why Must Plugins Be Treated as Privileged Code?

The Processing Engine allows InfluxDB 3 to run Python plugins on data-write events, scheduled intervals, or HTTP requests. Plugins can query data, write derived data, use cache, invoke external tools, and expose integration endpoints. As a result, many tasks can run right alongside the database without a separate middleware application.

This capability also expands the attack surface. A buggy or malicious plugin can:

- Read data accessible to the database process.
- Write or delete data through the APIs provided to the plugin.
- Call external services, exfiltrate data over the network, or leak credentials readable by the process.
- Consume CPU, RAM, threads, I/O, or generate excessive queries.
- Log sensitive data, leaking tokens in logs or error messages.
- Affect other plugins or the database itself by mutating shared state or exhausting resources.

Therefore, plugins must be governed as software components executing inside the server process. Anyone permitted to upload or update plugins is effectively granted the ability to introduce executable code into the database environment.

## 2. Understanding the Processing Engine's Isolation Boundary

### 2.1. The Python VM Is Embedded in the InfluxDB Process

The Processing Engine is an embedded Python virtual machine running inside the InfluxDB 3 process. Plugins do not run by default in separate containers or separate OS processes per Python file. Architectural documentation describes plugins running in the same process space as the database; plugins execute inside the same Python process.

The Processing Engine provides separate execution contexts per invocation along with cache/resource management mechanisms. While helpful for execution lifecycle and plugin state, this **does not equate to an OS-level security sandbox**. Never infer that one plugin cannot affect another plugin or access resources readable by the InfluxDB process.

### 2.2. Three Layers to Distinguish

| Layer | Mechanism | What does it protect? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| InfluxDB permissions | Admin tokens, resource tokens (by edition), RBAC | Who can administer APIs, databases, and deploy code | Does not isolate Python code from the process |
| Processing Engine rules | `plugin-dir`, path validation, trigger allowlist, package policy | Where plugins load from, trigger types, and dependency sources | Does not fully restrict OS privileges per individual plugin |
| Host protection | systemd sandbox, containers, filesystem ACLs, network policy, quotas | OS resources and surface area available to the process | Does not automatically enforce per-plugin permissions within the same process |

### 2.3. Trust Model Consequences

Only place reviewed and approved plugins into the plugin directory. Never allow untrusted users to upload Python code to the server. Never cite path validation or `--package-manager disabled` as proof that a plugin cannot perform dangerous actions: those two controls address only specific attack vectors.

If a workload must execute code provided by multiple untrusted teams or tenants, isolate them in separate worker services with dedicated OS identities, containers, networks, and quotas. Never treat the Processing Engine execution context as a multi-tenant boundary.

## 3. Code Deployment and Trigger Administration Permissions

### 3.1. Uploading and Updating Plugins Requires an Admin Token

In InfluxDB 3 Core and Enterprise, uploading plugins via CLI `--upload` or the `/api/v3/plugins/files` API requires an admin token. Updating a plugin currently used by triggers also requires an admin token. Standard resource tokens do not have permission to upload or modify plugin code.

This establishes an important boundary:

- Data operators can be granted appropriate database read/write permissions.
- Plugin developers can submit code for review and testing.
- Only authorized release administrators may push reviewed code into the live environment.

Do not share admin tokens across developers, CI/CD, on-call operators, and runtime applications. Admin tokens hold full server administrative power; if leaked, attackers can perform administrative actions rather than merely writing data.

### 3.2. Operator Tokens and Named Admin Tokens

In InfluxDB 3 Core, the operator token is named `_admin`, is created first, holds full privileges, and does not expire per current descriptions. You can regenerate the operator token; this invalidates the previous token. Named admin tokens also have full privileges, yet support expiration dates and can be managed individually.

Operational rules:

1. Store the operator token in an administrative secret vault and use it only for bootstrapping or necessary administrative recovery.
2. Create dedicated named admin tokens for plugin deployment pipelines.
3. Set the shortest practical expiration matching deployment schedules and revoke tokens when no longer needed.
4. Never commit tokens to source code, Docker images, plugin files, shell command histories, or CI logs.
5. When a token is suspected compromised, revoke/regenerate it per token type and audit related administrative activity.

### 3.3. Core and Enterprise Differences in Tokens/RBAC

Do not copy token examples mechanically across editions:

- InfluxDB 3 Core documentation currently specifies operator/named admin tokens and the CLI `influxdb3 create token --admin`.
- InfluxDB 3 Enterprise documents resource tokens with database permissions such as `db:telemetry:read` or `db:telemetry:read,write`; tokens can have an expiry. Enterprise 3.12 supports multi-user authentication and RBAC, though this feature is opt-in.
- Core and Enterprise CLI docs can vary by release. Check `influxdb3 create token --help` on the actual binary before using Enterprise's `--permission` flags or token API endpoints.

Example Enterprise-only database token when supported by your deployed version:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "telemetry-reader" \
  --expiry 30d
```

This token restricts external applications to read access on the `telemetry` database. It neither turns plugins into sandboxed processes nor replaces the admin permissions required to upload/update plugins.

### 3.4. Role Separation in the Release Process

| Role | Responsibility | Recommended permissions |
| --- | --- | --- |
| Plugin author | Write and test code | Source repo, dev environment; no production admin access |
| Reviewer | Review source, dependencies, and impact permissions | Read access to source, manifests, test reports |
| Release operator | Place approved artifacts in plugin directory and create/update triggers | Time-bounded named admin token |
| Runtime service | Run InfluxDB and plugins | Unprivileged OS account with read/write limited to necessary paths |
| Data client | Read/write database via API | Narrow resource token if supported by edition |
| Auditor | Inspect change history and status | Read-only access to logs, inventory, deployment records |

Anyone with permission to update a plugin can alter the behavior of every trigger referencing that file. Consequently, code review and release duties must be separated from daily data operations.

## 4. Protecting the Plugin Directory and Code Supply Chain

### 4.1. `plugin-dir` Is the File-Loading Boundary

The Processing Engine activates only when `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR` is configured. In current distributions, Docker images and DEB/RPM packages typically pre-enable the plugin directory; binary/source builds remain disabled unless configured.

Plugin paths supplied when creating or updating triggers must resolve inside `plugin-dir`. InfluxDB blocks:

- Relative paths containing `../` or `../../`.
- Absolute paths such as `/etc/passwd` or `/tmp/plugin.py`.
- Symlinks pointing outside the plugin directory.

Example:

```text
PLUGIN_DIR/
├── transforms/
│   └── normalize.py
├── alerts/
│   └── temperature_alert.py
└── __init__.py
```

Valid paths are `transforms/normalize.py` or `alerts/temperature_alert.py` because they reside inside `PLUGIN_DIR`. Path validation prevents directory traversal; it does not verify that the Python logic is safe.

### 4.2. Controlling Filesystem Permissions

Only the InfluxDB service account and authorized release processes need access to the plugin directory. Application users, Telegraf accounts, and unrelated accounts should not have write access here.

Common layout:

- Plugin directory and released source: readable by the service; writable only by release operators.
- Virtual environment/dependency directory: modifiable only by dependency management processes.
- Data directory and log directory: permissions scoped strictly to service requirements.
- Secret files: stored outside source/plugin directories, readable only by the process identities that genuinely need them.

Do not place the plugin directory inside a developer's home directory. The default systemd unit for InfluxDB 3 Core enables `ProtectHome=true`, preventing the process from accessing `/home`; this is part of the host sandbox rather than a plugin bug.

### 4.3. Caution with Plugins Fetched from GitHub or Remote Repositories

Plugins prefixed with `gh:` are fetched from the configured repository, defaulting to InfluxData's official plugin repository. InfluxDB fetches source on trigger creation for validation and re-fetches when the trigger starts, such as on server startup or when re-enabled. Thus, plugins pointing to a branch can receive new contents when the trigger reloads.

Safe practices:

1. Review source and change history before adopting external plugins.
2. Prefer internal repositories or approved mirrors for production environments.
3. Record the source, version, commit/tag, or artifact checksum of reviewed code in release records.
4. Do not let production triggers depend automatically on an uncontrolled mutable source.
5. In InfluxDB 3.12.3 and later, update `gh:` plugins with `influxdb3 update trigger --path` per documentation; older builds follow a disable/enable workflow to reload.

Do not mistake a plugin path living inside `plugin-dir` for trustworthiness of the code source. A file downloaded from the Internet is still executable code inside the InfluxDB process.

### 4.4. Reviewing Dependencies Like Source Code

Plugins can install Python libraries into the embedded virtual environment. A malicious or hijacked dependency can execute arbitrary code inside the same privileged environment as the plugin.

Before installing:

- Install only genuinely needed dependencies.
- Verify package origin, version, and license.
- Scan for vulnerabilities and inspect transitive dependencies.
- Avoid installing packages directly from URLs or unpinned branches in production.
- Test compatibility with the Python environment bundled with InfluxDB 3; do not create a virtualenv using system Python instead of InfluxDB's bundled Python.
- Record dependency locks/manifests alongside plugin versions.

In InfluxDB 3 Core, `--package-manager disabled` still blocks package install requests, though the option has been deprecated since 3.10; in newer releases, `pip` is bundled and always used for dependency installation, while `disabled` is retained for compatibility and returns HTTP 403 on install requests. Check warnings and docs for your exact version before standardizing configs.

## 5. Restricting Allowed Trigger Types

### 5.1. Three Trigger Types Carry Different Attack Surfaces

| Trigger | How it fires | Risks to control |
| --- | --- | --- |
| WAL/data write: `table:<name>` or `all_tables` | When data is written/flushed per trigger | High frequency, write-path impact, inadvertently reading sensitive tables |
| Scheduled: `every:` or `cron:` | On a schedule | Long-running work, overlapping runs, broad range queries |
| HTTP request: `request:<path>` | Via `/api/v3/engine/<path>` endpoint | API exposure, forged requests, large payloads, abuse, or SSRF if plugins fetch user-supplied URLs |

Create triggers strictly matching the intended purpose. If a plugin only aggregates periodically, do not grant an HTTP trigger. If a plugin processes one specific table, prefer `table:<TABLE_NAME>` over `all_tables` with in-code filtering.

### 5.2. Server-Level Trigger Allowlist

InfluxDB 3 Core includes `--restrict-plugin-triggers-to` to limit permitted trigger types. Documented values include `wal`, `schedule`, and `request`; the corresponding environment variable is `INFLUXDB3_RESTRICT_PLUGIN_TRIGGERS_TO`.

Example permitting only WAL triggers:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --plugin-dir /var/lib/influxdb3/plugins \
  --restrict-plugin-triggers-to=wal
```

If schedule or request triggers are needed, add only the approved trigger types following your installed version's syntax. This is a server-wide allowlist, not per-plugin authorization. Check `influxdb3 serve --help` and the config reference for your running release before applying.

### 5.3. Narrowing Data Scope at the Trigger Level

Do not use `all_tables` merely for convenience. Overly broad triggers can execute plugins on unexpected data, increase load, and feed sensitive data into processing code. If `all_tables` is unavoidable, check table names at the start of the function and return early for unapproved tables; the allowlist must be reviewed as security configuration.

Example:

```python
ALLOWED_TABLES = {"sensor_readings", "machine_status"}

def process_writes(influxdb3_local, table_batches, args=None):
    for batch in table_batches:
        table_name = batch["table_name"]
        if table_name not in ALLOWED_TABLES:
            continue

        # Only process data from approved tables.
        process_batch(influxdb3_local, table_name, batch["rows"])
```

An in-code allowlist is an extra logic check; still restrict triggers by table whenever possible. If plugin code is altered, an in-code allowlist can be removed, whereas separating triggers and deployment permissions establishes an additional control gate.

## 6. Protecting Secrets and Credentials

### 6.1. Never Embed Secrets in Source Code or Trigger Arguments

Trigger arguments are passed into plugins as a string dictionary (`Dict[str, str]`). They suit configuration values such as thresholds, table names, notification channels, or processing modes. Do not treat trigger arguments as a secret store.

Never place the following in source code, trigger arguments, plugin filenames, or logs:

- Admin tokens, database tokens, or API keys.
- Database or object storage passwords.
- Private keys, client secrets, or webhook signing secrets.
- Connection strings containing usernames/passwords.

Acceptable configuration example:

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "threshold_check.py" \
  --trigger-arguments "threshold=90,notify_channel=ops-alerts" \
  --database telemetry \
  threshold_monitor
```

`threshold` and `notify_channel` are business configuration, not credentials. Secrets sent to external services must be supplied via a secret manager or secured configuration files managed by the operations platform.

### 6.2. No Per-Plugin Secret Vault in the Core API

Processing Engine documentation covers `args`, `influxdb3_local`, and trigger context, but does not describe a per-plugin secret vault or per-plugin secret access permissions. Because plugins share a Python process, any secret placed in the shared environment or a file readable by the process must be considered accessible to all plugin code running in that process.

Therefore:

1. Prefer your deployment platform's secret manager; supply credentials through protected runtime mechanisms.
2. If using files, store them outside `plugin-dir`, restrict owner/group/mode, and mount them only into environments that need them.
3. Never store secrets in repositories, Docker images, `.py` files, notebooks, fixtures, or training examples.
4. Never log `os.environ`, request headers, request bodies, or exceptions containing URLs/credentials.
5. Scope credentials by purpose and target system; never reuse a single broad API key across all plugins.
6. Maintain rotation and revocation procedures when operators, plugins, or servers change.

### 6.3. Protecting Credentials in Systemd Deployments

InfluxDB 3 Core DEB/RPM packages ship systemd units with default directories like `/etc/influxdb3`, `/var/lib/influxdb3`, and `/var/lib/influxdb3/plugins`. Documentation recommends tightening `/etc/influxdb3` permissions to `0750` if storing credentials there. Verify actual ownership/group and service account read permissions.

The default unit enables `ProtectHome=true`; do not place secrets in an administrator's home directory expecting plugins to read them. Store credentials in locations accessible to the service account, without loosening filesystem permissions merely to get a plugin working.

### 6.4. HTTP Triggers Must Treat Requests as Untrusted Input

HTTP plugins receive request headers, query parameters, and bodies. Do not log all headers because they may carry authorization or signature values. Practices:

- Verify caller signatures or identities at a gateway/reverse proxy per your deployment model.
- Allowlist HTTP methods, content types, and body sizes.
- Validate schemas, data types, and array lengths.
- Block caller-supplied URLs or validate target hosts/IPs to prevent SSRF.
- Redact tokens/cookies/authorization headers before logging.
- Enforce rate limits and timeouts at the ingress layer.
- Never return stack traces, internal paths, or secrets in responses.

The `/api/v3/engine/<REQUEST_PATH>` endpoint is a custom API created by the trigger. Place the endpoint behind an internal network or controlled reverse proxy; do not assume it is private just because it executes inside the database.

## 7. Limiting Data and API Access Rights

### 7.1. Distinguishing API Caller Rights from Plugin Rights

Tokens authenticate user or application CLI/HTTP API requests. Plugins execute via the Processing Engine and receive the internal `influxdb3_local` API object to query, write, log, and manage cache. Do not assume the token of the user who created a trigger automatically becomes an isolated runtime identity for that plugin.

When designing permissions:

- Issue external client tokens scoped strictly to the needed databases and operations.
- Issue admin tokens only to release operators or administrative tasks.
- Never embed admin tokens inside plugins for plugins to call admin APIs on themselves.
- Keep sensitive operations like creating databases, rotating tokens, uploading code, and updating triggers in a separate administrative workflow.
- If a plugin calls external services, provision credentials scoped strictly to the required APIs and resources.

### 7.2. Resource Tokens and RBAC in Enterprise

In InfluxDB 3 Enterprise, resource tokens can scope databases and actions. Example read-only token for the `telemetry` database:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "telemetry-reader" \
  --expiry 30d
```

Read/write token:

```bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-transformer" \
  --expiry 7d
```

Resource tokens suit external clients and integrations requiring database access. They do not grant plugin upload/update rights; those operations still require an admin token. In Enterprise, multi-user RBAC can be enabled starting in 3.12; verify actual authentication and role configuration before assigning access across teams.

### 7.3. Avoid the Illusion of Per-Plugin Authorization

One database can host multiple triggers and plugins. If they execute in the same Python process and share internal APIs, attaching triggers to a database does not create a security boundary between plugins.

If two teams require different trust boundaries:

1. Do not allow both teams write access to the same plugin directory.
2. Separate plugins, triggers, and databases by business responsibility.
3. Restrict code deployment privileges to a single release group.
4. For untrusted code, use separate worker/service processes with dedicated OS identities and credentials.
5. If strong isolation between workloads is required, consider separate instances or isolated nodes/processes per edition capabilities, while still evaluating credentials and internode channels.

## 8. Host Hardening with Systemd or Containers

### 8.1. Default DEB/RPM Systemd Sandbox

On Linux with systemd 248 or later, the default InfluxDB 3 Core DEB/RPM unit provides a sandbox layer for the entire database process:

| Directive | Effect |
| --- | --- |
| `User=influxdb3`, `Group=influxdb3` | Runs the service under an unprivileged user |
| `UMask=0027` | Creates files with restricted default permissions |
| `NoNewPrivileges=true` | Prevents the process from gaining extra privileges |
| `CapabilityBoundingSet=` and empty `AmbientCapabilities=` | Drops unnecessary Linux capabilities |
| `ProtectSystem=strict` | Makes most of the system filesystem read-only |
| `ProtectHome=true` | Blocks access to home directories |
| `PrivateTmp=true` | Isolates `/tmp` from the host |
| `PrivateDevices=true` | Restricts visible devices |
| `RestrictNamespaces=true` | Blocks creating new namespaces |
| `SystemCallFilter=...` | Limits allowed syscalls |

If systemd is older than 248, some directives may be unsupported and the service could run without the full expected sandbox. Inspect the journal for `Unknown lvalue` errors and verify the active unit via `systemctl cat influxdb3-core`.

### 8.2. Adding Environment-Specific Limits

InfluxDB documentation suggests directives that may need tuning:

- `IPAddressAllow` and `IPAddressDeny`: restrict network addresses the process may connect to.
- `MemoryHigh` and `MemoryMax`: limit process memory; useful to protect the host against memory-hungry plugins.
- `CPUQuota`, `Nice`, `TasksMax`, `LimitNPROC`: limit CPU, processes, and threads.
- `IOWeight`: adjust I/O priority.
- `ReadOnlyPaths`, `ReadWritePaths`, `InaccessiblePaths`: restrict additional readable/writable paths.

Skeleton systemd override example:

```ini
[Service]
MemoryHigh=<SOFT_MEMORY_LIMIT>
MemoryMax=<HARD_MEMORY_LIMIT>
CPUQuota=<CPU_QUOTA>
TasksMax=<MAX_TASKS>
```

Values must be chosen based on actual database and plugin load. These limits apply to the **entire InfluxDB process**, not per-plugin quotas; setting them too low can disrupt the database, ingestion, or queries. Measure a baseline first and test under peak workload.

Do not blindly enable `PrivateNetwork=true`: InfluxDB 3 Core docs note socket activation limitations make this option currently unusable. Network filtering with `IPAddressAllow/Deny` also affects the database process and plugins together; keep required addresses for clients, DNS, object storage, internode traffic, and integrations.

### 8.3. Using Containers as an Additional Protection Layer

When running Docker or Kubernetes:

- Run containers as a non-root user if supported by the image/deployment.
- Never mount the Docker socket or host filesystem into plugin containers.
- Mount only genuinely needed data directories, plugin directories, and secret volumes.
- Use a read-only root filesystem where compatible; separate writable volumes cleanly.
- Limit CPU, memory, PIDs, and ephemeral storage via container/orchestrator configs.
- Use network policies so the database can connect only to required services.
- Never use `privileged`, host PID, or host network without an explicit requirement.

Containers wrap the entire InfluxDB process in a boundary. Because plugins run inside that process, a container does not isolate plugin A from plugin B.

### 8.4. When Is a Separate Process Node Needed in Enterprise?

In an InfluxDB 3 Enterprise cluster, the Processing Engine can run on a separate node in `process` mode to isolate plugin load from ingest/query nodes. This isolates operational load and scales processing capacity.

However, a process node is **not a security boundary**. It requires object storage credentials, license, and internode credentials just like peer nodes; plugins query/write/log over the internode protocol. Without internode TLS/JWT configured per the guide, internode traffic may be unencrypted. Isolate nodes for load management, not as a substitute for trusting source code and protecting credentials.

## 9. Limiting Impact While Triggers Are Running

### 9.1. Choosing Synchronous vs. Asynchronous Deliberately

By default, triggers run synchronously: each instance waits for the prior instance to complete. Asynchronous mode can be enabled so multiple instances of the same trigger run concurrently. Asynchronous execution increases throughput for independent workloads, yet increases concurrent CPU, RAM, queries, and writes.

Do not enable asynchronous execution merely to mask a slow plugin. Before enabling, verify:

- Does the handler hold shared mutable state?
- Could two runs write the same measurement/tag/timestamp?
- Is there an event ordering requirement to preserve?
- Do external services support idempotency keys or deduplication?
- Are concurrency limits sufficient at both application and server layers?

If parallel execution safety cannot be proven, keep the synchronous default.

Example enabling asynchronous mode and auto-disable on error:

```bash
influxdb3 create trigger \
  --trigger-spec "table:metrics" \
  --path "heavy_process.py" \
  --run-asynchronous \
  --error-behavior disable \
  --database telemetry \
  metrics_processor
```

Enable `--run-asynchronous` only when code is concurrency-safe. `--error-behavior disable` stops the trigger on error; operators must check logs and actively re-enable it after remediation.

### 9.2. Selecting Trigger Error Behavior

InfluxDB supports these behaviors:

| error_behavior | Behavior | When appropriate |
| --- | --- | --- |
| log | Log error; default | Errors needing manual investigation or where automatic retries should not occur |
| retry | Retry immediately after error | Operations safe to repeat when errors are likely transient |
| disable | Automatically disable trigger on error | Sensitive tasks that must halt to prevent further impact |

Retries can repeat partial side effects that happened before the plugin threw an error. For example, a plugin sent an email and then failed while writing a metric; a retry can send the email again. Design idempotency keys, persist checkpoints, and decouple side effects from calculation before enabling retries.

### 9.3. Enforcing Limits Inside Plugin Code

Plugins should enforce logic limits independent of server limits:

- Bound the number of rows processed per batch.
- Bound query time ranges; never query entire history when only a few minutes are needed.
- Bound external API call counts and set timeouts on every request.
- Break out of loops if an internal deadline is exceeded.
- Avoid loading whole datasets into RAM; process in chunks.
- Never spawn unbounded threads/processes.
- Allowlist tables, endpoints, measurements, and tag filters.
- Validate inputs before constructing queries or URLs.

In-code limits do not replace OS CPU/memory quotas. If a plugin hits an infinite loop or a native library hangs, host-level limits are still needed to protect the server.

## 10. Logging, Auditing, and Traceability

### 10.1. Never Log Secrets or Sensitive Payloads

Plugins can log via `influxdb3_local.info()`, `warn()`, and `error()`. Log status, record counts, trigger names, and correlation IDs; never log tokens, passwords, request `Authorization` headers, private keys, or full sensor payloads containing sensitive data.

Safe logging example:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    batch_id = (args or {}).get("batch_id", "unknown")
    influxdb3_local.info(
        f"rollup started batch_id={batch_id} scheduled_at={call_time}"
    )
```

Avoid formatting entire `args` or `request_headers` into logs if they could contain credentials. Error messages from HTTP/database libraries sometimes embed URLs with query parameters; redact them before logging.

### 10.2. Auditing Loaded Plugins

Inspect plugins via CLI:

```bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
```

Or query the `system.plugin_files` system table in the `_internal` database:

```sql
SELECT
  plugin_name,
  file_name,
  file_path,
  size_bytes,
  last_modified
FROM system.plugin_files
ORDER BY last_modified DESC;
```

This table helps inventory files, paths, sizes, and modification times. It does not replace Git diffs, checksums, or code reviews. Compare against approved release manifests to detect unauthorized plugin file modifications.

### 10.3. Monitoring Triggers and Execution Errors

Use `influxdb3 show summary --database <DATABASE>` to inspect triggers bound to a database. Plugin errors under `log` behavior are written to stdout and to `system.processing_engine_logs` in the trigger's database.

Monitor:

- New triggers appearing or unexpectedly disabled.
- Plugin files modified outside release windows.
- Sudden spikes in execution counts or durations.
- Repeated errors, continuous retries, or auto-disabled triggers.
- CPU/RAM/network spikes coinciding with trigger runs.
- Signs of tokens, headers, or sensitive payloads in logs.

Retain logs long enough for investigations without storing sensitive payloads indefinitely. Restrict access to logs because they may contain metadata about internal data and configurations.

## 11. Deployment Configurations by Risk Level

### 11.1. If Plugins Are Unused, Disable the Processing Engine

If a workload needs no plugins, disabling the Processing Engine avoids initializing the Python environment and PyO3 bindings, reducing attack surface and resource consumption.

- In Docker, remove the `INFLUXDB3_PLUGIN_DIR` environment variable from the container environment. Setting it to an empty string does not disable the engine; unset or remove the variable.
- In DEB/RPM, comment out or delete `plugin-dir` in the systemd config file and restart the service.
- In binary/source, omit `--plugin-dir`.

Do not delete the plugin directory merely to disable the engine. Activation depends on whether `plugin-dir` is configured, not whether the directory exists.

### 11.2. Production Profile with Plugins

A production deployment profile should feature:

1. `plugin-dir` inside service-managed storage; code written by release operators, read by the service.
2. Trigger types allowlisted as needed; avoid enabling HTTP if no endpoints are required.
3. Dependencies reviewed and installed from approved sources; runtime package installation locked down per edition/version policy.
4. Service running as an unprivileged user; filesystem, network, and resource quotas hardened at host/container level.
5. Admin tokens dedicated to releases, with expiry if supported; never placed inside the plugin runtime.
6. Plugin inventory, artifact checksums, trigger configurations, and logs retained for audit.
7. Procedures to disable triggers, roll back code, and rotate credentials during incidents.

### 11.3. Version Notes on Package Installation

Plugin docs include examples using `--package-manager disabled` to block package installation in air-gapped environments. However, starting in InfluxDB 3 Core 3.10, `package-manager` is deprecated; Python and `pip` are bundled, and `pip` is used to install dependencies. The `disabled` value is retained for compatibility and continues blocking CLI/API package install requests with HTTP 403.

Accordingly, for 3.10 and later:

- Verify whether the binary accepts the option and inspect startup deprecation warnings.
- Pre-install approved dependencies before locking down package installation.
- Do not interpret `disabled` as a Python code sandbox; plugins still run with process privileges.
- Control package sources and separate package-install API admin privileges from trigger execution rights.

## 12. Plugin Release and Change Management Process

### 12.1. From Source to Production Artifact

A release workflow can be structured into steps:

1. **Development:** authors work on feature branches without production admin tokens.
2. **Review:** inspect logic, internal APIs called, data reads/writes, external URLs, filesystem access, logging, and error handling.
3. **Dependency review:** lock versions, audit transitive dependencies, and scan for vulnerabilities.
4. **Testing:** run in dev/staging with synthetic data and triggers lacking broad privileges.
5. **Packaging:** produce immutable artifacts, checksums, and release notes; store corresponding source.
6. **Approval:** reviewers verify database, trigger type, permissions, secrets, and resource budgets.
7. **Deployment:** release operator uses a named admin token to upload/update or deploy files into the plugin directory through a protected workflow.
8. **Enablement:** create/enable triggers after verifying files and settings.
9. **Observation:** monitor logs, durations, invocation counts, resources, and business outcomes.
10. **Closure:** record checksums, token identity, deployer, timestamp, and status.

### 12.2. Modifying a Plugin Already in Use

Updating a plugin swaps code immediately while preserving trigger configuration. This streamlines releases, yet a newly introduced bug impacts every trigger referencing that file.

Before updating:

- Identify every trigger referencing the plugin file.
- Save the prior code and configuration before applying changes.
- Evaluate output schemas, side effects, and compatibility.
- Prepare a trigger disable plan if health checks fail.

After updating:

- Verify `system.plugin_files` and artifact checksums.
- Run controlled trigger tests.
- Confirm logs show no recurring errors and output data is accurate.
- On failure, disable triggers, restore the approved artifact, and re-verify.

### 12.3. Lifecycle Management of Triggers

Triggers can be created, inspected, disabled, enabled, and deleted via CLI/API. Do not leave test triggers enabled in production. For HTTP triggers, delete or disable triggers when endpoints are retired; update gateways/routes simultaneously to avoid orphaned endpoints.

Error-behavior policy is also part of the release:

- `log`: monitor and handle manually.
- `retry`: only when the entire operation is safe to repeat.
- `disable`: suitable for sensitive processing requiring fail-closed behavior.

Document this choice in the release record rather than letting an implicit default become an unintended decision.

## 13. Responding to a Suspected Plugin Compromise

When discovering an unfamiliar plugin, leaked token, unexpected data exfiltration, or anomalous trigger activity, prioritize stopping ongoing impact:

1. Disable affected triggers or shut down the Processing Engine if scope cannot be determined.
2. For HTTP triggers, block routes at the gateway/firewall while investigating.
3. Preserve logs, trigger summaries, plugin inventories, and copies of current artifacts for forensics.
4. Compare plugin files against approved release source/checksums; determine deployment time and identity.
5. Revoke or regenerate exposed tokens; rotate credentials for external services that may have been accessed.
6. Audit databases, endpoints, and external systems the plugin may have read or written to.
7. Restore plugins from verified artifacts; do not hot-patch a few lines without leaving an audit trail.
8. Re-enable triggers only after confirming the root cause is resolved and permissions/resources are bounded.

Never delete logs or plugin files before preserving necessary evidence. If an admin token was leaked, treat it as an instance-wide administrative incident, not just a single-plugin issue.

## 14. Lab: Hardening a Plugin Trigger

Run this lab in a dedicated InfluxDB 3 Core test environment. Never use production admin tokens, real secrets, or Internet endpoints carrying sensitive data.

### Step 1 — Create a Status-Logging-Only Plugin

Create `safe_probe.py` in the plugin directory:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    run_label = (args or {}).get("label", "dev-probe")
    influxdb3_local.info(
        f"probe started label={run_label} call_time={call_time}"
    )
    return {"ok": True, "label": run_label}
```

This plugin reads no files, makes no external network calls, takes no tokens, and writes no data. Use it to verify the trigger lifecycle before testing APIs with side effects.

### Step 2 — Create a Scheduled Trigger with Non-Sensitive Config

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "safe_probe.py" \
  --trigger-arguments "label=staging-probe" \
  --database telemetry \
  safe_probe
```

Do not put credentials in trigger arguments. Confirm the trigger runs only against the test database.

### Step 3 — Test Path Validation

Attempt to create a trigger with path `../outside.py` or an absolute path outside the plugin directory. The server must reject the invalid path. Afterward, use a valid relative path inside the plugin directory.

### Step 4 — Test Trigger Type Restrictions

Start a test instance with the trigger allowlist permitting only WAL, then attempt to create a schedule trigger. Confirm trigger types outside the allowlist are rejected per server version. Restart the instance with the required allowlist config before continuing the lab.

### Step 5 — Verify Upload and Update Permissions

Attempt to upload a plugin using a test admin token. Then try the same operation using a standard resource token in an Enterprise environment supporting resource tokens. Confirm resource tokens cannot upload or modify plugin code.

### Step 6 — Inspect Inventory and Logs

```sql
SELECT
  plugin_name,
  file_name,
  file_path,
  size_bytes,
  last_modified
FROM system.plugin_files
ORDER BY last_modified DESC;
```

Read trigger logs in `system.processing_engine_logs` and verify no tokens or secret payloads appear. Compare file inventory against recorded release checksums.

### Step 7 — Test Error Behavior

Create a test plugin that intentionally raises an error. Test each of `log`, `retry`, and `disable` on separate triggers. Record execution counts, trigger states, and side effects; do not test retries against real webhooks/emails.

### Step 8 — Write the Assessment Record

Document:

- InfluxDB version/edition and deployment type.
- Plugin path, checksum, and dependencies.
- Trigger type, database, and trigger arguments.
- Which token type was used to deploy.
- Whether path validation and trigger allowlists functioned.
- Whether logs/inventory are auditable.
- Which resource and network policies protect the process.

## 15. Security Checklist Before Enabling Production Plugins

- [ ] Source code reviewed with an assigned owner.
- [ ] Plugins uploaded/updated only by authorized release operators.
- [ ] Admin tokens absent from source, trigger arguments, logs, and runtime plugin configs.
- [ ] Application tokens scoped by database/action/expiry where supported by edition.
- [ ] Trigger types restricted; avoid HTTP or `all_tables` unless needed.
- [ ] Plugin paths reside inside the plugin directory with no escaping symlinks.
- [ ] Plugin source and dependencies have stored versions/checksums/manifests.
- [ ] Runtime package installation complies with policy and exact version semantics.
- [ ] Secrets reside in a secret manager or protected file outside plugin source.
- [ ] HTTP triggers enforce authentication, validation, size limits, rate limits, and network controls at ingress.
- [ ] Systemd/containers run as an unprivileged user with filesystem/network/resource limits.
- [ ] Evaluated shared Python process risk; never treat execution context as a sandbox.
- [ ] Synchronous/asynchronous and error behaviors chosen deliberately.
- [ ] Logs, inventory, checksums, release records, and rollback plan exist.
- [ ] Procedures exist for disabling triggers, rotating tokens, and incident response.

## 16. Official References for Verification

1. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/): embedded Python VM, process model, execution context, cache, and resource handling.
2. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): plugin lifecycle, trigger types, arguments, dependency management, upload/update, path validation, and plugin security.
3. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): `plugin-dir`, `plugin-repo`, `package-manager`, `restrict-plugin-triggers-to`, and resource configuration.
4. [InfluxDB 3 Core — Security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, user/group, filesystem protection, network filtering, and resource directives.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): CLI/API authentication and providing tokens.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator token, named admin tokens, and admin privileges.
7. [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/): database/system permissions and expiry for resource tokens.
8. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): roles and multi-user authentication limits.
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): separating process nodes, internode credentials, and note that process nodes are not a security boundary.

**Remember:** Processing Engine plugins are trusted code running inside the InfluxDB process. Admin tokens control introducing code onto the server; `plugin-dir`/path validation controls file locations; trigger allowlists restrict how code is invoked; systemd/containers restrict process privileges on the host. These layers complement one another yet do not create an isolated sandbox per plugin. Protecting secrets, reviewing dependencies, auditing artifacts, and maintaining rollbacks are essential for safe plugin operations.