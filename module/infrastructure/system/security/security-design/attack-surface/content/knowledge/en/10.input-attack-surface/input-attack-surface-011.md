# Environment input

Applications do not receive data solely from HTTP requests, forms, or files. When a process starts, it also receives many values from its execution environment: environment variables, command-line arguments, deployment configurations, injected secrets, container metadata, and settings supplied by cloud platforms. These values dictate where the application connects, which identity it assumes, where it writes data, and which features are enabled.

**Environment input** is data or configuration received by a process from its execution environment and used to control application behavior. The most common source is environment variables, though the scope also includes runtime configuration, startup arguments, mounted config files, orchestrator metadata, and values passed from CI/CD or cloud platforms.

These values are commonly treated as operational configuration, yet they can still be altered by deployers, administrative accounts, pipelines, container orchestrators, or parent processes. If an application consumes them without verifying trust origins, data types, bounds, and ownership, environment input can become an attack path.

## 1. What is environment input?

Every process runs within an environment carrying multiple attributes. For example:

- Deployment environment names such as `development`, `staging`, or `production`.
- Addresses for databases, caches, message brokers, and external services.
- Listening ports, data directories, and temporary paths.
- Service names, default tenants, or feature flags.
- Timeout durations, worker counts, and resource limits.
- Workload identities, credentials, or references to secrets.
- TLS, proxy, logging, and telemetry settings.
- Runtime or library options.

These values may be supplied via environment variables, config files, command-line arguments, or metadata APIs. Applications typically read them at startup, and occasionally reload them at runtime.

### 1.1. Process environment variables

An environment variable is a name-value pair stored in a process's environment. When a process spawns a child process, it typically passes a copy of its environment to the child unless the program explicitly filters what is inherited.

Illustrative example:

~~~text
APP_ENV=production
APP_PORT=8080
APP_LOG_LEVEL=info
DATABASE_HOST=db.internal.example
UPLOAD_ROOT=/srv/app/uploads
~~~

Environment variables are convenient for separating configuration from source code and running the same artifact across environments. However, they do not automatically constitute trusted data or secure secret storage.

### 1.2. Environment input and application configuration

Environment input is one source of application configuration. An application may pull configuration from:

| Source | Example | Risks to manage |
|---|---|---|
| Environment variables | `APP_PORT`, `DATABASE_HOST` | Values overridden or leaked via process inspection |
| Command-line arguments | `--config`, `--mode` | Secrets exposed in command history or process listings |
| Configuration files | YAML, JSON, TOML | Read/write permissions, parsers, and release provenance |
| Secret manager | Secrets referenced by name | Access permissions, rotation, and auditing |
| Container/orchestrator | `ConfigMap`, `Secret`, task definitions | Administrative permissions and injection scope |
| Cloud metadata | Workload identity, instance metadata | SSRF or out-of-scope metadata access |
| CI/CD pipeline | Build variables, deployment variables | Pipeline permissions, logs, and untrusted pull requests |
| Runtime defaults | `HOME`, `PATH`, `TMPDIR` | Values inherited from parent processes or hosts |

Do not lump all sources into one vague concept. Each source has distinct trust boundaries, access permissions, lifecycles, and verification methods.

## 2. Where does environment input sit in the attack surface?

Environment input can affect multiple layers of an application:

~~~mermaid
flowchart TD
  admin["Operator / deployment"] --> platform["Host / cloud / orchestrator"]
  pipeline["CI/CD pipeline"] --> platform
  secret["Secret manager"] --> platform
  platform --> process["Process environment / mounted config"]
  process --> startup["Application startup"]
  startup --> config["Configuration parsing and validation"]
  config --> runtime["Runtime behavior"]
  runtime --> db["Database / cache / message broker"]
  runtime --> child["Child processes / workers"]
  runtime --> external["External services / network"]
~~~

An environment value can influence:

- Endpoints and protocols the application connects to.
- Identities or credentials used to access services.
- Directories the application reads from or writes to.
- Modules, libraries, or executables loaded.
- Enabled privileges and features.
- Behavior of shells, runtimes, and child processes.
- Logs, telemetry, and outbound data.

Therefore, attack surface inventories must record both configuration sources and consumption points, rather than cataloging only hostnames or API endpoints.

## 3. Provenance and trust boundaries

Before consuming an environment variable, determine who can set or alter it.

### 3.1. Sources capable of controlling the environment

- Host operators or accounts with administrative privileges.
- Init systems, service managers, or schedulers.
- Docker images, entrypoints, and container runtimes.
- Kubernetes manifests, `ConfigMap`, `Secret`, and admission policies.
- CI/CD workflows, runners, and deployment environments.
- Serverless platforms or managed runtimes.
- Parent processes spawning the application.
- Startup scripts or shell wrappers.
- Users authorized to invoke configuration-changing features.

An application may work properly when launched from a developer's terminal yet behave differently inside a service manager or container because the inherited environment differs.

### 3.2. Never assume production environments are inherently trusted

A variable such as `APP_ENV=production` is merely data. If someone with deployment modification access can change it, the application must not treat that value as proof of identity or administrative privilege.

Similarly, variables like `IS_ADMIN=true`, `TENANT_ID=...`, `USER_ROLE=admin`, or `TRUSTED_PROXY=true` cannot replace authentication and authorization mechanisms. Such values can serve only as startup configuration within a governed and controlled scope.

### 3.3. Separating configuration from user data

Some environment values are set by administrators yet subsequently combined with user data. For example, `UPLOAD_ROOT` holds a trusted root directory while file names arrive from requests. Applications must preserve the boundary between the two sources: root configuration must never be overridden by clients, and file names must never select directories outside the root.

If an environment variable is derived from user or partner data, it retains the trust level of its original source. Passing data through a pipeline or config file does not make it trusted.

## 4. Configuration management and precedence

Applications typically combine multiple configuration sources simultaneously. For instance, a value may be defined in defaults, environment files, environment variables, command-line arguments, and remote configuration.

If precedence is unclear, a value can be overridden unexpectedly.

### 4.1. Define precedence

Every application should publish its configuration precedence order, for example:

1. Safe in-application defaults.
2. Managed, permission-controlled configuration files.
3. Deployment environment variables.
4. Approved startup arguments.
5. Remote configuration if backed by dedicated authentication and auditing.

Actual order may vary. What matters is that it is documented, tested, and visible in configuration status without exposing secrets.

### 4.2. Avoid dangerous fallbacks

If a mandatory variable is missing or malformed, the application should fail startup with a safe message instead of silently falling back to weak defaults.

Examples:

- Never default silently to a production database when `DATABASE_HOST` is missing.
- Never automatically enable debug mode when `APP_ENV` is unrecognized.
- Never skip TLS verification when the CA bundle cannot be read.
- Never grant broad privileges when a role-mapping config variable is absent.
- Never use sample secrets or default passwords in production.

Fallbacks are appropriate only when default values are safe, explicitly documented, and do not alter security boundaries.

### 4.3. Data types and value domains

Environment variables are typically passed as strings. Applications must parse and validate them before use:

- Booleans must follow explicit rules; avoid treating any non-empty string as `true`.
- Integers must enforce minimum and maximum bounds.
- URLs must verify permitted schemes, hosts, ports, and paths.
- Environment names must belong to a defined list.
- Paths must be normalized and bounded within a trusted root.
- Lists of scopes or roles must use allowlists.
- Timeouts and worker counts need bounds preventing resource-exhaustion configs.

Never let an arbitrary string control the syntax of a sensitive component.

## 5. Environment variable poisoning

Environment variable poisoning occurs when an attacker can control one or more environment variables and use them to alter how the application, runtime, or child processes behave.

Impact depends on the privileges of the party controlling the variables, how processes are launched, and which variables the runtime or libraries inspect.

### 5.1. PATH and executable selection

`PATH` governs where the system searches for executables when a program invokes a command by name rather than explicit path. If `PATH` contains untrusted or user-writable directories, the process may execute the wrong binary.

Controls:

- Use absolute paths to approved executables.
- When `PATH` is required, construct a minimal value from trusted administrative directories.
- Never include upload, temporary, or user working directories in `PATH`.
- Check write permissions on every directory listed in `PATH`.
- Never allow request data to choose executable names.

### 5.2. Variables affecting runtimes and libraries

Certain environment variables can alter how runtimes load modules, libraries, or startup options. Examples by platform and runtime:

| Variable | Potential effect | Risk |
|---|---|---|
| `LD_PRELOAD` | Preloads shared libraries on some Unix systems | Can alter process behavior |
| `DYLD_INSERT_LIBRARIES` | Loads dynamic libraries in some Apple environments | Can affect loaded code depending on OS protections |
| `PYTHONPATH` | Changes Python module search paths | Can load unintended modules |
| `NODE_OPTIONS` | Adds options for the Node.js runtime | Can alter startup or debug behavior |
| `JAVA_TOOL_OPTIONS` | Supplies options to the JVM | Can alter runtime configuration |
| `RUBYOPT` | Supplies Ruby startup options | Can load or configure unintended components |

This list does not imply every variable is exploitable in every environment. Actual impact depends on runtime, version, process privileges, and OS protections. Always control variable sources and verify the target environment.

### 5.3. Proxy and certificate variables

Variables such as `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, or CA bundle pointers can alter traffic routing and how the application verifies TLS.

If altered, requests may traverse unauthorized proxies or bypass inspecting proxies. Untrusted CA configurations can cause applications to accept unwanted certificates or fail service connections.

Controls:

- Manage proxy and CA settings from controlled deployment sources.
- Verify host and scheme of critical endpoints.
- Never disable TLS verification to work around certificate errors.
- Scope `NO_PROXY` to an explicit list.
- Monitor outbound configuration changes.

### 5.4. Directory and temporary file variables

`HOME`, `TMPDIR`, `TEMP`, `TMP`, and similar variables can determine where an application stores configs, caches, or temporary files.

If the selected directory has overly broad permissions, is writable by other users, or sits on an untrusted filesystem, the application may read wrong files, overwrite files, or execute unintended artifacts. Use dedicated temporary directories, restricted permissions, and safe file-creation APIs.

## 6. Shells and child processes

An application may invoke external programs to process images, compress files, generate reports, or run administrative tasks. When spawning a child process, the parent environment is normally inherited.

### 6.1. Risk of inheriting the entire environment

If an application receives many unnecessary environment variables and passes the full environment to child processes, children may receive:

- Database or cloud credentials.
- Proxy or CA configurations.
- Runtime variables affecting module loading.
- Temporary or executable directory paths.
- Unrelated tenant or environment details.

Child processes may run different code, libraries, or privileges than the parent. Never pass the entire environment by default.

### 6.2. Use a minimal environment allowlist

When spawning a child process:

- Specify an approved executable by absolute path.
- Pass an allowlist of only required environment variables.
- Strip secrets and unrelated runtime variables.
- Set a fixed working directory with appropriate permissions.
- Pass data via arguments or stdin using safe APIs.
- Never concatenate user data into shell command strings.
- Restrict child process timeout, CPU, memory, and privileges.

Pseudocode example:

~~~text
child_environment = {
    "LANG": "C.UTF-8",
    "APP_MODE": "image-convert",
    "TMPDIR": "/srv/app/tmp/worker-42"
}

spawn(
    executable = "/usr/bin/approved-converter",
    arguments = ["--input", trusted_input_path],
    environment = child_environment,
    shell = false
)
~~~

This is a design illustration. Exact variable names, paths, and APIs depend on the platform. The key principle is specifying executable, arguments, working directory, and environment explicitly.

### 6.3. Shell expansion and command injection

Environment values can be expanded by shells or startup scripts. If a script interpolates variables into commands without proper handling, special characters can be interpreted as shell syntax.

Controls:

- Avoid invoking shells when direct process-creation APIs exist.
- Pass individual arguments separately.
- Never use `eval` or mechanisms executing dynamically constructed command strings.
- Use allowlists for program and mode selections.
- Never treat quoting a string as a substitute for safe argument design.
- Audit entrypoint scripts and startup wrappers.

## 7. Secrets in the environment

Many platforms inject secrets as environment variables. While convenient, this does not guarantee secrets remain confidential in all scenarios.

### 7.1. Where secrets can leak

- Application logs or startup logs.
- Debug endpoints and environment-inspection pages.
- Process inspection or diagnostic tools.
- Crash dumps, core dumps, and memory dumps.
- CI/CD job logs and artifacts.
- Container `inspect` or `exec` privileges held by administrators.
- Child processes inheriting the environment.
- Telemetry, error reporting, or support bundles.
- Configuration files generated from environment variables.

Ability to read process environments depends on the OS, user, container boundary, and administrative privileges. You should not assume every user can read them, nor should you treat process environments as dedicated secret vaults.

### 7.2. Secret management principles

- Prefer workload identities or secret managers issuing short-lived credentials.
- Inject secrets only into processes that genuinely need them.
- Isolate secrets by application, environment, and privilege.
- Never commit secrets to source code, images, or public config files.
- Never print entire environments in logs or error messages.
- Restrict access to processes, containers, and debug tooling.
- Rotate secrets and maintain emergency revocation procedures.
- Delete or disable secrets when workloads are decommissioned.

### 7.3. Secret files and secret managers

Some platforms mount secrets as restricted-read files or let apps fetch secrets via a secret manager API. This reduces secret exposure in process environments or command lines, though files, volumes, API credentials, and memory still require protection while secrets are in use.

No single secret storage pattern fits every system. Choose based on threat model, rotation capability, auditing, access boundaries, and how the application actually consumes credentials.

## 8. Environment input in containers and orchestrators

Containers and orchestrators streamline deployment consistency while introducing additional configuration and privilege layers.

### 8.1. Docker and container runtimes

Environments can be passed at container creation, baked into images, or set via entrypoints. Values can also be overridden at runtime.

Risks to consider:

- Secrets placed directly inside Dockerfiles or image layers.
- Sensitive values printed into build logs.
- Users with container `inspect` or `exec` rights viewing configurations.
- Containers running with overly broad privileges or mounting host filesystems.
- Shell entrypoints passing the entire environment to child processes.
- A misconfigured variable causing the app to bind an unintended interface or port.

Use secret-free images, managed runtime configuration, non-privileged users, read-only filesystems when suitable, and minimal mounts.

### 8.2. Kubernetes

Kubernetes can inject configuration into containers via environment variables, `ConfigMap`, `Secret`, Downward API, or volume mounts.

Items to review:

- RBAC: who can read or modify `ConfigMap`, `Secret`, and Pod specifications?
- Namespaces: can workloads access secrets in other namespaces?
- Service accounts: are tokens mounted when workloads do not need them?
- Admission policies: do they block privileged configurations or unapproved images?
- Secret encryption: is secret data encrypted at rest per cluster configuration?
- Pod access: who can `exec` into containers or spin up ephemeral containers?
- Rollouts: do `ConfigMap` or `Secret` updates cause applications to reload values cleanly?
- Logging: do init containers and entrypoints print sensitive values?

Kubernetes `Secret` objects do not automatically solve secret management. You must still control read permissions, encryption at rest, auditing, rotation, and workload privileges.

### 8.3. Serverless and managed runtimes

Serverless platforms typically provide environment variables for functions or services. Administrators managing functions can modify configurations and sometimes read configured values.

Separate deployment rights, configuration editing rights, and secret viewing rights; scope function roles; avoid sharing one broad set of secrets across many functions; and monitor configuration changes.

## 9. Environment input in CI/CD

Pipelines may provide registry tokens, cloud credentials, signing keys, deploy keys, and variables steering build or release stages. This is a sensitive part of the attack surface.

### 9.1. Pipeline risks

- Untrusted pull request workflows accessing secrets if grant policies are misconfigured.
- Build scripts printing environment variables to logs.
- Shared runners leaving residual data across jobs.
- Artifacts or caches containing config files rendered with secrets.
- Branch or tag environment variables altering deployment targets.
- Pipeline tokens having overly broad permissions or long lifetimes.

### 9.2. Pipeline controls

- Isolate jobs running untrusted code from jobs holding production secrets.
- Use isolated or ephemeral runners for sensitive work.
- Grant per-job permissions with the shortest viable lifetimes.
- Use OIDC/workload identity to obtain short-lived credentials where supported.
- Treat log masking as defense in depth; avoid printing secrets in the first place.
- Never embed secrets inside artifacts, caches, or images.
- Require approvals for production deployments and trust changes.
- Control sources of build scripts and invoked actions/plugins.
- Audit changes to environments, variable groups, and protected environments.

## 10. Configuration must never serve as authorization

Environment input can decide how an application connects or boots, but should never replace per-request permission checks.

For example, variables like these are not authorization proof:

- `DEFAULT_ROLE=admin`.
- `IS_TRUSTED=true`.
- `CURRENT_TENANT=tenant-a`.
- `DISABLE_AUTH=true`.
- `INTERNAL_REQUEST=true`.

If configuration allows disabling authentication or enabling debug mode, restrict who can change it and ensure external requests can never toggle those modes.

Access permissions should come from authenticated identities, trusted-source claims or policies, current memberships, and resource permissions. Environments can only establish initial policies or mappings within an explicit governance boundary.

## 11. Designing secure configuration

### 11.1. Maintain a configuration schema

Define for every variable:

- Name and purpose.
- Data type.
- Whether required.
- Safe default value.
- Value domain or allowlist.
- Sensitivity classification.
- Authorized setting sources.
- Consuming components.
- Owner and change workflow.

### 11.2. Validate on startup

Parse and verify all critical configuration before opening ports or accepting requests. If configuration is invalid, fail startup with a message identifying the variable name and error type without printing sensitive values.

Examples:

~~~text
APP_ENV must be one of: development, staging, production
APP_PORT must be an integer between 1 and 65535
DATABASE_URL must use an approved scheme and host
UPLOAD_ROOT must resolve within the configured storage boundary
APP_DEBUG must be disabled in production
~~~

Error messages must never contain passwords, tokens, private keys, or full connection strings.

### 11.3. Keep configuration immutable over the process lifetime

Whenever possible, read configuration once at startup and treat it as immutable for the life of the process. If runtime updates are required, use authenticated, audited, versioned mechanisms with rollback procedures.

Avoid having one part of a system re-read environment variables at runtime while another part holds stale values, as this can create inconsistent state.

### 11.4. Separate configuration from secrets

Do not store everything in one file or variable group. Ordinary configuration and secrets have different access requirements. Reference secrets by identifier, fetch values over protected channels, and retain them in memory only as needed.

## 12. Inventory for environment input

A strong inventory links configuration sources to processes and the behaviors they govern.

Fields to record:

| Field | Purpose |
|---|---|
| Variable/config key | Variable name or configuration key |
| Description | Intended purpose |
| Source | CI/CD, orchestrator, secret manager, host, or file |
| Trust owner | Team or principal authorized to modify |
| Data type | Boolean, integer, URL, path, list, or secret reference |
| Sensitivity | Public, internal, confidential, or secret |
| Required/default | Mandatory status and default value |
| Validation | Schema, allowlist, range, and normalization |
| Consumer | Process, library, worker, or child process |
| Security impact | Endpoint, identity, filesystem, network, or feature |
| Propagation | Whether inherited by child processes/containers |
| Rotation/update | How changed and revoked |
| Audit | Change logs and evidence |
| Owner/review | Accountable team and review date |

Example:

| Key | Source | Consumer | Impact | Controls |
|---|---|---|---|---|
| `APP_ENV` | Deployment | Application startup | Selects configuration profile | Allowlist and auditing |
| `DATABASE_HOST` | Deployment config | Database client | Connection destination | Host allowlist and TLS |
| `DATABASE_SECRET_REF` | Secret manager | Database client | Data-access credential | Workload identity and rotation |
| `UPLOAD_ROOT` | Runtime config | File service | File read/write zone | Fixed root and containment |
| `HTTPS_PROXY` | Platform config | HTTP client | Outbound traffic path | Approved proxy and auditing |
| `PATH` | Process launcher | Runtime / child process | Executable lookup | Minimal value, non-writable directories |
| `PYTHONPATH` | Runtime launcher | Python process | Module lookup | Never accept from untrusted sources |

Never record secret values in the inventory. Record references to the secret manager, owners, and access policies.

## 13. Testing environment input

Testing must cover valid values, missing values, wrong types, out-of-range values, and tampering via deployment sources.

### 13.1. Test matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Missing config | Mandatory variable absent | Startup fails safely |
| Type validation | Malformed boolean or integer | Rejected without ambiguous coercion |
| Range | Port, timeout, or worker count exceeds bounds | Rejected or capped per spec |
| URL | Scheme or host outside allowlist | Refuses connection |
| Path | Root resolves outside storage boundary | Configuration rejected |
| Precedence | Multiple sources define the same key | Precedence matches documentation |
| Debug | Debug enabled in production | Startup fails or blocked per policy |
| Secret | Secret missing or expired | No fallback to default credentials |
| Child process | Parent environment holds extraneous variables | Child receives allowlist only |
| `PATH` | Untrusted directory present in `PATH` | Does not invoke executable from that directory |
| Runtime options | Runtime variable outside allowlist | Stripped or startup fails |
| Proxy/TLS | Proxy or CA altered | Detected and TLS verification never downgraded |
| Container | Unauthorized user edits config/secret | RBAC denies |
| CI/CD | Untrusted pull request requests production secret | Secret withheld |
| Logging | Startup fails while secret is present | Logs contain no secret values |
| Reload | Config changes mid-runtime | Applied only through controlled mechanism |

### 13.2. Child process testing

Create a test process that logs only the names of received environment variables without printing sensitive values. Verify child processes receive only the allowlist and do not inherit credentials or unnecessary runtime variables.

### 13.3. Deployment configuration testing

Review manifests, task definitions, service units, pipelines, and secret references. Verify configuration edit rights are restricted and critical changes generate audit logs.

## 14. Logging and monitoring

Never dump the entire environment for debugging. Logs should reflect only necessary configuration state while masking sensitive values.

Log:

- Verified application name, version, and environment.
- Configuration version or deployment revision.
- Names of missing or mis-typed variables without secret values.
- Configuration source or identity that modified settings.
- Changes to endpoints, proxies, trust anchors, debug mode, or storage roots.
- Secret issuance, rotation, or revocation events.
- Processes spawning child processes and the variable groups passed per policy.
- Validation outcomes and safe rejection reasons.

Signals to monitor:

- `APP_DEBUG` or equivalent modes enabled unexpectedly.
- Unusual changes to databases, proxies, or outbound endpoints.
- `PATH` or runtime options modified outside approved deployments.
- Secrets accessed by workloads or pipelines outside the owning team.
- A new process receiving sensitive privileges or environment variables.
- CI/CD variable groups or protected environments altered.
- Containers or functions created with configurations differing from baseline.
- Secrets appearing in logs, artifacts, or crash reports.

## 15. Incident handling for environment input

When tampered environment config or leaked secrets are detected:

1. Identify affected workloads, processes, deployment revisions, and config sources.
2. Identify who or which principal could set variables and when the change occurred.
3. Compare current configuration against the approved baseline.
4. Identify variables affecting identity, networking, filesystem, runtime, or child processes.
5. If secrets show signs of exposure, revoke and rotate them per procedure.
6. If endpoints or proxies were altered, determine where traffic was routed.
7. Inspect child processes, modules, executables, and directories used by the application.
8. Restore verified configurations and redeploy as needed.
9. Check logs, artifacts, dumps, and diagnostic systems for secret exposure.
10. Confirm configuration and pipeline modification permissions have been tightened.
11. Update inventory, owners, evidence, and preventive actions.

Do not merely revert the wrong variable. Determine which path allowed the change, whether credentials were used, and whether copies of secrets exist elsewhere.

## 16. Common mistakes

- **Treating environment variables as inherently trusted:** failing to identify who can set or inherit variables.
- **Storing secrets directly in the environment:** overlooking logs, process inspection, dumps, and child processes.
- **Passing the full environment to child processes:** leaking credentials and unneeded config.
- **Using environment variables to grant permissions:** turning roles or tenants into untrusted authorization sources.
- **Skipping type and domain validation:** invalid values alter endpoints, timeouts, or resources.
- **Falling back to weak configurations:** applications continuing with default secrets or debug mode.
- **Trusting `PATH` and temporary directories:** executables or files may be substituted.
- **Leaving runtime options uncontrolled:** unintended modules or startup flags get loaded.
- **Printing the entire environment while debugging:** creating secret copies in logs.
- **Sharing one secret set across many workloads:** complicates containment and revocation if one workload is compromised.
- **Assuming `ConfigMap`/`Secret` is secure by default:** ignoring RBAC, encryption, auditing, and `exec` access.
- **Failing to audit CI/CD variables:** pipelines can alter deployment environments undetected.

## 17. Design and operations checklist

Before deploying an application or workload, verify:

- [ ] Environment variables and runtime configuration sources are inventoried.
- [ ] Every key has an owner, purpose, type, sensitivity level, and consumer.
- [ ] Sources authorized to modify configuration are identified and restricted.
- [ ] Configuration precedence order is documented.
- [ ] Values are validated against schemas, allowlists, and ranges.
- [ ] Missing or invalid mandatory configuration causes safe startup failure.
- [ ] Debug, authentication, and TLS cannot be downgraded by untrusted sources.
- [ ] Environment settings do not substitute for request authorization.
- [ ] Child processes receive a minimal environment allowlist.
- [ ] Executables and working directories derive from trusted sources.
- [ ] Secrets use workload identity or a secret manager where appropriate.
- [ ] Secrets are never printed to logs, artifacts, dumps, or command history.
- [ ] Containers, orchestrators, and CI/CD enforce RBAC, auditing, and isolation.
- [ ] Secret rotation and revocation workflows exist.
- [ ] Configuration baselines and change monitoring are active.
- [ ] Tests cover missing config, invalid values, precedence, and propagation.

## 18. Practical example: configuring a file-processing service

Suppose a service receives files via an API, saves them to object storage, and invokes a document conversion binary.

Configuration design:

~~~text
APP_ENV=production
APP_PORT=8080
APP_LOG_LEVEL=info
UPLOAD_ROOT=/srv/app/uploads
OBJECT_STORE_BUCKET=customer-files
OBJECT_STORE_CREDENTIAL_REF=secret://prod/file-worker
CONVERTER_PATH=/usr/bin/approved-converter
~~~

Workflow:

1. Deployment supplies approved configuration values.
2. Application parses `APP_ENV`, `APP_PORT`, and `APP_LOG_LEVEL` against allowlists.
3. `UPLOAD_ROOT` is resolved and verified within the defined storage boundary.
4. Credentials are retrieved from the secret manager using workload identity.
5. Object store host and bucket are verified against permitted settings.
6. When converting documents, the worker spawns a child process using the absolute executable path.
7. The child process receives only required environment variables, omitting object storage credentials if unneeded.
8. Logs record deployment revision, validation results, and file IDs; secrets and full environments are omitted.
9. Configuration changes traverse an approved and audited pipeline.

Testing:

- Missing secret reference causes the service not to fall back to default credentials.
- Upload root outside boundary causes the service to refuse startup.
- Modified `PATH` does not cause the program to invoke a different executable.
- Child process does not receive storage secrets.
- `APP_DEBUG` cannot be enabled in production.
- Object storage endpoints outside the allowlist are rejected.
- Logs and crash reports contain no secret values.

This example demonstrates that environment input must be managed from provisioning source down to each consumer rather than checked once at deployment.

## 19. Self-check

1. What sources of environment input exist beyond environment variables?
2. Why should `APP_ENV` or `IS_ADMIN` not be treated as proof of authorization?
3. How can `PATH` and runtime variables influence a process?
4. Why should child processes receive only an environment allowlist?
5. Where can secrets injected via environment variables leak?
6. How must CI/CD and orchestrators restrict configuration modification privileges?
7. Why must validation and precedence be clearly established at startup?

Environment input is part of the attack surface because it governs how an application boots, connects, and performs work. When organizations establish trusted origins, manage precedence, validate configuration, restrict inherited environments, protect secrets, and audit changes, runtime values operate within controlled boundaries.
