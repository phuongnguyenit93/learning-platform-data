# Environment variable

## Learning objectives

After this lesson, you can:

- Explain how environment variables are attached to processes and inherited by child processes.
- Build an inventory of variable names, sources, owners, scopes, lifetimes, and sensitivity levels.
- Distinguish regular configuration, secrets, temporary credentials, and runtime metadata.
- Assess leakage risks via process environments, logs, crash dumps, container images, CI runners, and control planes.
- Detect risks when environment variable values are passed into shells, commands, paths, URLs, SQL, templates, or dynamic loaders.
- Control precedence among defaults, config files, environment variables, command lines, and secret managers.
- Protect environment variables across Linux, Windows, containers, Kubernetes, cloud, and CI/CD.
- Design secret injection, rotation, redaction, access reviews, and audits following least privilege.
- Test permission boundaries, masking, and untrusted value handling within an approved scope.

## 1. What is an environment variable?

**An environment variable** is a name-and-value pair that a process receives upon startup. Applications and libraries can read these variables to determine configuration, paths, execution modes, locales, proxies, endpoints, or credentials.

Common variable examples:
- `APP_ENV` or `NODE_ENV`: distinguishes execution environments.
- `PORT` and `HOST`: configures listeners.
- `LOG_LEVEL`: logging verbosity level.
- `DATABASE_URL`: database connection details.
- `API_TOKEN`: credential for API access.
- `HTTP_PROXY` and `HTTPS_PROXY`: outbound proxies.
- `PATH`: search path for executables.
- `HOME` or `USERPROFILE`: user home directory.
- `JAVA_TOOL_OPTIONS` or `NODE_OPTIONS`: runtime options.

Variable names and meanings depend on the application, framework, operating system, and runtime. A variable without a sensitive value can still reveal internal structure; a variable that appears to be mere configuration may contain passwords, tokens, or private endpoints.

Environment variables are part of runtime configuration, not an encrypted secret vault. Placing a secret in an environment variable does not automatically protect it from other processes, diagnostic tools, logs, crash dumps, or personnel with environment administration privileges.

## 2. Why do environment variables belong to the attack surface?

Environment variables are commonly used to connect applications with databases, cloud services, APIs, proxies, and deployment systems. Many systems inject variables via CI/CD, container orchestrators, or control planes. If a principal can modify values or read a process's environment, they can alter application behavior or obtain credentials.

Risks typically arise when:
- Secrets reside in the environment of a process with multiple child processes.
- CI jobs print the entire environment to logs.
- Container images contain secrets in `ENV` or build arguments.
- Pods receive Secrets via `env` while Kubernetes Secret read permissions are overly broad.
- Environment files have inappropriate filesystem permissions.
- Untrusted values are concatenated into shell commands.
- `PATH` or dynamic loader variables are controlled by an attacker.
- Configuration variables redirect endpoints to unexpected hosts.
- Debug endpoints or crash dumps expose the environment.
- Configuration differences between staging and production cause security drift.

### 2.1. Assets to inventory

- Variable name and description.
- Source: OS, service manager, container, orchestrator, CI, or secret manager.
- Process, container, job, or workload receiving the variable.
- Environment scope and namespace.
- Business owner and technical owner.
- Classification: public, internal, confidential, or secret.
- Read access and write access.
- Default value and configuration precedence.
- Rotation, expiry, and lifecycle.
- Logs, dumps, telemetry, and artifacts that may store values.
- Child processes or plugins inheriting the environment.
- Affected dependencies and downstream endpoints.

### 2.2. Minimum inventory

| Field | Content |
|---|---|
| Variable name | Name of the variable |
| Purpose | Intended use |
| Classification | Public, internal, confidential, or secret |
| Source | OS, file, secret manager, CI, container, or orchestrator |
| Scope | User, process, job, container, pod, or host |
| Consumer | Application, library, or child process |
| Owner | Responsible team |
| Read access | Principals able to read the value |
| Write access | Principals able to set or modify |
| Precedence | Priority order when multiple sources exist |
| Lifetime | Lifespan and rotation method |
| Exposure path | Logs, dumps, inspect APIs, files, or telemetry |
| Validation | Type, format, allowlist, and limits |
| Audit | Change and access events |
| Review | Evidence, exceptions, and review date |

The inventory should record both non-sensitive variable names and secret-holding variables. For secrets, store metadata and a reference to the secret manager; never copy actual values into inventories or tickets.

## 3. Process environment and inheritance mechanisms

When a process starts, it receives an environment block or environment map. Child processes usually inherit the environment from their parent process unless the spawning program supplies a different environment.

~~~mermaid
flowchart TD
    A[OS / Service manager] --> B[Parent process]
    C[Container / Pod specification] --> B
    D[CI job variables] --> B
    E[Secret manager injection] --> B
    B --> F[Application process]
    F --> G[Child process / plugin]
    F --> H[Crash handler / diagnostics]
    F --> I[Application logs / telemetry]
    G --> J[External command or tool]
~~~

The diagram illustrates paths that can receive or observe the environment. Inheritance behavior and read permissions depend on the OS, process boundaries, container runtime, and security policies.

### 3.1. Inheritance to child processes

An application invoking a compiler, shell, test runner, or helper process can inadvertently pass its entire environment. A child process might receive database passwords or cloud credentials even though it only needs a few configuration variables.

Prefer constructing an environment allowlist for child processes. Pass only strictly required variables and strip unrelated secrets.

### 3.2. Environment snapshots

Many runtimes read the environment at startup or during initial configuration loading. Control plane changes typically do not automatically update running processes; a restart, rollout, or explicitly designed reload mechanism is needed.

Do not assume rotation has taken effect simply because the value in the secret manager changed. Verify that old processes have stopped using previous credentials.

### 3.3. Process boundaries

Permissions to read another process's environment depend on the OS, user identity, namespaces, container runtime, and policies. Do not treat the environment as strictly private against all other processes on the same host.

### 3.4. Child processes and plugins

Plugins, extensions, shell scripts, and test frameworks can inherit variables from the application or CI runner. Restrict loaded plugins and pass minimal environments to each step.

## 4. Classifying environment variables

Not every variable is a secret. Classification helps select appropriate safeguards.

| Group | Example | Risk |
|---|---|---|
| Runtime behavior | APP_ENV, NODE_ENV | Enabling debug or altering policies |
| Listener | HOST, PORT | Binding wrong interface or port |
| Logging | LOG_LEVEL | Data leakage when debug is enabled |
| Database | DATABASE_URL | Passwords, hosts, and database metadata |
| Cloud identity | AWS_ROLE_ARN, workload metadata | Cloud permissions if identity is abused |
| API credential | API_TOKEN, CLIENT_SECRET | Access to external systems |
| Proxy | HTTPS_PROXY, NO_PROXY | Traffic routing or proxy bypass |
| Loader/runtime | PATH, LD_PRELOAD, NODE_OPTIONS | Altering executables or runtime behavior |
| TLS | SSL_CERT_FILE, REQUESTS_CA_BUNDLE | Altering trust store or certificate path |
| Feature flag | FEATURE_X_ENABLED | Enabling unapproved functionality |
| Tenant/context | TENANT_ID, REGION | Changing data scope or endpoints |

### 4.1. Public configuration

Values such as port or locale may not need confidentiality, yet still require integrity. An attacker modifying `PORT`, `HOST`, or an endpoint can render the application unavailable or expose listeners.

### 4.2. Confidential configuration

Internal hostnames, regions, account IDs, database names, and topology can aid reconnaissance. Restrict logging and exposing them on public endpoints.

### 4.3. Secrets

Passwords, tokens, private keys, and client secrets must be stored in a secret manager or controlled credential issuance mechanism. Only provide them to required processes for the required duration.

### 4.4. Temporary credentials

Short-lived credentials reduce the window of abuse, yet still require scope, audience, expiry, and rotation. Do not log temporary tokens simply because they expire soon.

## 5. Sources and configuration precedence

A variable can be set from multiple sources:
- Defaults in code or frameworks.
- Configuration files.
- `.env` files or environment files.
- Environment provided by OS/service managers.
- Container images or runtime options.
- Kubernetes ConfigMaps/Secrets.
- Cloud task definitions or workload configurations.
- CI/CD variables.
- Command-line arguments.
- Secret managers or dynamic configuration services.

There is no universal precedence order across all frameworks. Some applications prioritize the command line, while others prioritize environment variables or config files; dotenv loaders may overwrite or only supplement values depending on options.

### 5.1. Define precedence explicitly

Document the source order for each application. Avoid having two sources manage the same variable without clear rules.

### 5.2. Duplicate variables

If the same name appears in multiple sources, the effective value may differ from what operators expect. Inspect effective configuration at runtime without printing secrets.

### 5.3. Default values

Do not use weak defaults for production such as debug enabled, wildcard host, anonymous access, or default credentials. If a required variable is missing, the application should fail closed with a message containing no secrets.

### 5.4. Environment-specific configuration

Separate configurations for dev, test, staging, and production. Do not share secrets, cloud accounts, database credentials, or signing keys across environments.

### 5.5. Configuration drift

Compare configuration values by metadata and policy. Do not include secret values in diff reports; compare references, versions, protected hashes, or rotation states where appropriate.

## 6. Environment variables as a secret delivery channel

Environment variables are widely used to inject secrets because they are convenient and supported by many runtimes. However, they have limitations.

### 6.1. Potential secret exposure paths

- Environments of processes and child processes.
- Diagnostic endpoints or debug consoles.
- Crash dumps, core dumps, and memory dumps.
- Process inspection with sufficiently high privileges.
- Container inspect or orchestrator APIs.
- CI logs, debug traces, and test reports.
- Error messages and exceptions.
- Application logs or telemetry.
- Shell commands, process arguments, and temporary scripts.
- Backups or snapshots of host/container metadata.

### 6.2. Do not print the entire environment

Avoid commands or code that dump the entire environment into terminals, CI logs, or support tickets. Log only variable names or redacted status when diagnostics are needed.

### 6.3. Environment variables are not encryption

Values are typically provided in plaintext to processes. The fact that the control plane encrypts data at rest does not mean the process environment is encrypted when read by the application.

### 6.4. Secret references

If the platform supports it, provision secrets directly from a secret manager or protected file descriptors/volumes. This still requires permissions, lifecycle, and cleanup; no mechanism automatically eliminates risk if the process itself is compromised.

### 6.5. File-based secrets

Secret files can reduce exposure via environment dumps, but require strict permissions, appropriate filesystems, exclusion from images, and removal or unmounting according to lifecycle.

## 7. Environment variables affecting executables and runtimes

Certain variables can change how a process locates executables, loads libraries, or initializes the runtime. If an attacker controls them, they can alter which code gets executed.

Examples requiring control:
- `PATH` and `PATHEXT` on Windows.
- `LD_PRELOAD` and `LD_LIBRARY_PATH` on Linux.
- `DYLD_*` on macOS, subject to OS protection constraints.
- `PYTHONPATH` and `PYTHONHOME`.
- `NODE_OPTIONS`.
- `JAVA_TOOL_OPTIONS` and `CLASSPATH`.
- `RUBYOPT` and `PERL5OPT`.
- `GIT_CONFIG_*` and tool configuration variables.
- `COMSPEC` and `PSModulePath` on Windows.

### 7.1. PATH hijacking

If a directory writable by untrusted users precedes trusted executable directories in `PATH`, a process may run a malicious binary of the same name. Use absolute paths for critical executables or a minimal controlled `PATH`.

### 7.2. Dynamic loaders

Loader variables can influence which libraries are loaded into a process. Never accept `LD_PRELOAD` or `LD_LIBRARY_PATH` from requests, file uploads, webhooks, or user data. Run sensitive processes with a clean environment.

### 7.3. Runtime options

`NODE_OPTIONS` or `JAVA_TOOL_OPTIONS` can inject flags, agents, or preloads depending on the runtime. Never allow end users to control these variables in service processes.

### 7.4. Build and test tools

Compilers, test runners, and package managers also read environment variables. A variable can change registries, proxies, plugin paths, or build script behavior.

### 7.5. Secure environment construction

When spawning child processes, set `PATH` and runtime options from trusted configuration rather than inheriting arbitrarily. Record executable paths and tool versions in build provenance.

## 8. Injection when using environment variable values

Environment variables can contain data supplied by users, CI inputs, or control planes. Risk arises when values are passed to another interpreter or parser.

### 8.1. Shell injection

Do not concatenate variable values into shell commands via string interpolation. Prefer process execution APIs taking an explicit argument list without a shell. If a shell is strictly necessary, validate against an allowlist and quote properly for the specific shell.

### 8.2. SQL injection

Do not concatenate `DATABASE_FILTER` or similar variables into SQL. Use parameterized queries; dynamic identifiers must be allowlisted and quoted per the database engine.

### 8.3. Path traversal

Do not use variables like `EXPORT_DIR`, `LOG_PATH`, or `UPLOAD_DIR` to write files unless values are canonicalized and confined within an allowed root. Handle symlinks and junctions.

### 8.4. URLs and SSRF

Endpoint, webhook URL, or proxy variables can be modified to send requests to unintended hosts. Allowlist scheme/host/port and validate redirects, DNS resolution, and private/link-local destinations.

### 8.5. Templates and expressions

Do not interpret untrusted variables as template sources or expressions. Pass them as data and escape according to the output context.

### 8.6. Command option injection

Even without a shell, a value starting with a dash can be interpreted as an option by the target program. Use APIs or programs supporting end-of-options markers where appropriate and validate arguments.

## 9. Environment variables in web applications and APIs

Web applications commonly use environment variables to configure listeners, databases, sessions, CORS, OAuth, proxies, logging, and feature flags.

Must control:
- `APP_ENV` or runtime profile.
- `HOST`, `PORT`, and bind address.
- `DATABASE_URL` and cache endpoints.
- `SESSION_SECRET`, `JWT_SECRET`, and cookie policies.
- `CORS_ORIGINS` and trusted proxies.
- `OAUTH_CLIENT_ID`/`SECRET` and callback URLs.
- `LOG_LEVEL` and debug mode.
- `FEATURE_FLAG` and admin mode.
- TLS certificate paths and trust stores.
- External API endpoints.

### 9.1. Debug mode

Do not enable debug or verbose errors in production due to misconfigured variables. Debug responses can disclose stack traces, paths, environments, or queries.

### 9.2. Trusted proxies

Trusted proxy or forwarded header configuration variables can affect source IP, scheme, and host trusted by the application. Do not trust all proxies if network paths are unrestricted.

### 9.3. CORS and origins

Do not pull CORS allowlists from user-controllable variables. Parse origins into a valid list; avoid wildcards with credentials.

### 9.4. Feature flags

Feature flags can enable admin, beta, or bypass functionality. Attach owners, scopes, expirations, and audits; do not treat flags as authorization.

## 10. Linux and Unix process environments

On Linux/Unix, environments are passed when a process is created. Some systems allow sufficiently privileged processes to read information of other processes; exact permissions depend on users, ptrace policies, procfs mount options, namespaces, and hardening.

### 10.1. Process privileges

Run services under dedicated users with restricted shells and file read permissions. Do not run applications as root unless necessary.

### 10.2. Procfs

Certain process information can be exposed via procfs. Configuring `hidepid` or equivalent mechanisms can reduce other users' ability to observe process metadata, though it does not replace isolation and privilege separation.

### 10.3. Core dumps

Core dumps can contain the environment and data in memory. Control who can generate, read, upload, and store dumps; encrypt storage and enforce retention.

### 10.4. systemd

Environments can originate from `Environment=`, `EnvironmentFile=`, drop-ins, or manager configurations. Protect unit files and environment files with appropriate permissions; avoid placing secrets directly in unit files or broadly readable files.

### 10.5. Shell startup

Do not use shell profiles to provision secrets for services. Service managers and application runtimes should have dedicated configurations that are easy to inspect and audit.

## 11. Windows process environments

Windows processes receive an environment block at creation. Read or write permissions depend on process access, tokens, user context, service configuration, and administrative privileges.

### 11.1. User and machine scope

Variables can be set at user scope or machine scope. Machine-level variables can affect multiple services and processes. Restrict write permissions and inspect inheritance.

### 11.2. Windows Services

Services can receive environments from service hosts, service wrappers, or launchers. Protect service configurations, registry keys, and config files used to supply environments.

### 11.3. PATH and executable resolution

Control directories in `PATH`, write permissions, and resolution order. Never place user-writable directories before trusted service executables.

### 11.4. PowerShell and scripts

Avoid printing all of `Env:` into transcripts or CI output. Do not concatenate variables into `Invoke-Expression` or command strings; pass arguments safely and validate inputs.

### 11.5. Dumps and diagnostics

WER, crash dumps, diagnostic bundles, and support tools can contain process memory. Protect files, access permissions, retention, and sharing procedures.

## 12. Container images and runtime environments

Container runtimes typically combine variables from images, container creation options, orchestrators, and secret injection.

### 12.1. Do not bake secrets into images

`ENV` in a Dockerfile becomes image configuration metadata. `ARG` may appear in build metadata or layers depending on how builds execute. Do not use `ENV`/`ARG` to store long-lived secrets.

### 12.2. Runtime injection

Provision configuration and secrets at runtime via the orchestrator or secret manager. Use dedicated identities per container and supply only necessary variables.

### 12.3. Image layers and cache

Deleting a secret in a subsequent layer does not necessarily remove it from prior layers. If a secret was ever placed in an image or build cache, treat it as potentially exposed and rotate it.

### 12.4. Container inspect

Anyone with access to the Docker/container runtime API can inspect configuration metadata and environments. Protect sockets/runtime APIs like host administrative privileges.

### 12.5. Multi-container pods

Containers within the same Pod often share certain namespaces and networking. Do not assume each container can maintain absolute secret isolation if sharing Pod access or volumes.

## 13. Kubernetes ConfigMaps and Secrets

Kubernetes supplies environments via `env`, `envFrom`, ConfigMaps, and Secrets. Variable provisioning must be managed alongside RBAC and Pod security.

### 13.1. ConfigMaps

Use ConfigMaps for non-secret configuration. Never store passwords, tokens, or private keys in a ConfigMap simply because a namespace is private.

### 13.2. Secrets

Kubernetes Secrets are represented as API objects; base64 encoding is not encryption. Protect with:
- RBAC restricting `get`/`list`/`watch`.
- Encryption at rest for etcd per cluster configuration.
- Network and API server access controls.
- Secret scoping by namespace and workload.
- External secret providers where appropriate.
- Rotation and auditing.

### 13.3. envFrom

`envFrom` can inject many keys into a process at once. This is convenient but easily over-provisions variables and exposes unnecessary secrets. Prefer declaring specific keys whenever possible.

### 13.4. Pod specifications

Anyone authorized to read Pod specs can see Secret/ConfigMap names and key references; permission to read Secret objects can expose values. Review permissions for both workload metadata and secret data.

### 13.5. Secret updates

Environment variables inside a container do not automatically update when a Secret changes. A rollout/restart or supported reload mechanism is required. Verify old Pods have been replaced and old credentials revoked.

## 14. Cloud workloads and managed runtimes

Cloud services can inject environments via task definitions, function configurations, app settings, or deployment descriptors.

Review:
- Cloud account/project/subscription.
- IAM role or workload identity.
- Secret manager references.
- Task/function configuration.
- Deployment revisions and rollbacks.
- Control plane API permissions.
- Runtime diagnostics and crash logs.
- Cross-account access and regions.

### 14.1. Environment configuration APIs

Anyone authorized to modify function/task/app configurations can change environments and impact runtimes. Restrict configuration update permissions and separate deploy permissions from secret read permissions.

### 14.2. Workload identity

Prefer short-lived credentials from workload identities or IAM roles over static access keys in environments. Restrict audience, role scope, and resources.

### 14.3. Metadata services

Do not store static cloud keys if temporary identity mechanisms exist. Protect metadata endpoints against SSRF and restrict permissions of roles attached to workloads.

### 14.4. Secret references

If a cloud runtime supports secret references, verify whether the runtime fetches values at startup or refreshes periodically, which principal reads the secret, and whether values appear in diagnostics.

## 15. CI/CD variables and build runners

CI/CD frequently uses environment variables to pass tokens, package credentials, signing keys, and deployment parameters. Runners execute code from repositories and can thus be controlled by source changes or pull requests.

### 15.1. Variable scope

Separate variables by:
- Organization/group.
- Repository/project.
- Pipeline/workflow.
- Job/step.
- Environment such as staging or production.
- Protected branches/tags and deployment environments.

Only provide variables to jobs that need them.

### 15.2. Forks and untrusted pull requests

Code from forks or untrusted contributors must not receive production secrets or tokens with broad write permissions. Separate source-checking jobs that need no secrets from publish/deploy jobs.

### 15.3. Masking

Masking helps reduce accidental leakage but is not a sandbox. Scripts can encode, split, or transform secrets before printing; therefore never expose secrets to untrusted code.

### 15.4. Debug logging

Enabling debug can expose variable expansions, commands, request headers, or environments. Do not leave debug enabled persistently; restrict log access and inspect artifacts after jobs.

### 15.5. Runner isolation

Use ephemeral runners or clean workspaces. Separate test runners from release runners, and do not share processes, caches, or credentials across different trust domains.

### 15.6. Deployment environments

Production variables require protected environments, approvals, and branch restrictions. Separate permissions to edit variables from permissions to view secret values when supported by the platform.

## 16. .env files and environment files

`.env` files are commonly used in local development or dotenv tools. Syntax and precedence depend on the library; not all `.env` files share shell semantics.

### 16.1. Permissions

Set least-privilege permissions on files containing secrets. Never place files in web roots, shared directories, or source control.

### 16.2. Ignore and history

`.gitignore` prevents adding new files but does not delete already-tracked files or secrets in Git history. If a secret was committed, revoke/rotate it before cleaning history.

### 16.3. Sample files

Use `.env.example` with clear placeholders. Do not copy a production secret and alter a few characters to create a sample.

### 16.4. Parser differences

Some dotenv parsers handle quotes, comments, multiline values, and expansion differently from shells. Verify the parser in use; do not arbitrarily `source` files as shell scripts.

### 16.5. Shared environment files

Do not share one environment file across multiple services if they do not need the exact same secrets. Split files by workload and owner.

## 17. Proxy, TLS, and trust configuration

Some environment variables control proxies, CA bundles, or TLS behavior.

Examples:
- `HTTP_PROXY`, `HTTPS_PROXY`, and `ALL_PROXY`.
- `NO_PROXY`.
- `SSL_CERT_FILE` and `SSL_CERT_DIR`.
- `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE`.
- `NODE_EXTRA_CA_CERTS`.
- Certain runtime- or cloud-SDK-specific variables.

### 17.1. Proxy redirection

If an attacker alters proxy variables, traffic can flow through an untrusted proxy. Verify proxy endpoints, authentication, and TLS trust.

### 17.2. NO_PROXY bypass

Misconfigured `NO_PROXY` can allow requests to sensitive endpoints to bypass controlled proxies. Check domain suffixes, IP ranges, and how libraries parse the variable.

### 17.3. CA bundles

Custom CA bundles can add unapproved trust anchors or cause applications to trust spoofed certificates. Protect files, owners, and update processes.

### 17.4. TLS verification

Do not disable certificate verification via environment variables to "fix" connection errors. Verify chains, hostnames, time, and trust stores instead of skipping checks.

## 18. Logging, diagnostics, and telemetry

Environments can be exposed when applications or operational tools collect configuration for debugging.

Channels to inspect:
- Startup logs and configuration dumps.
- Debug endpoints or admin consoles.
- Crash/core dumps.
- Heap/memory dumps.
- CI job logs and test reports.
- APM agents and telemetry.
- Support bundles.
- Container/orchestrator inspect APIs.
- Process monitoring and endpoint detection.

### 18.1. Redaction

Redact by variable name and classification, but do not rely solely on suffixes like `PASSWORD` or `TOKEN`. Secrets can carry custom names or reside inside URLs, JSON, and nested configs.

### 18.2. Log allowlists

Prefer logging allowlisted non-sensitive values. When secret configuration verification is needed, log presence status, version, or reference ID rather than the value.

### 18.3. Diagnostic bundles

Before sharing a bundle, scan environments, command lines, config files, dumps, and logs. Remove or redact secrets; record recipients and retention.

### 18.4. Telemetry

Do not include secrets or personal data in span attributes, metric labels, or event properties. Restrict access and retention of telemetry.

## 19. Read access, write access, and process isolation

Protecting environments requires controlling both who can read and who can alter values.

### 19.1. Read access

Anyone able to read can obtain credentials or metadata. Restrict host admins, container runtime APIs, Kubernetes Secret access, CI logs, and diagnostics.

### 19.2. Write access

Anyone able to set variables can alter endpoints, enable debug, change `PATH`, or alter identity configuration. Protect deployment manifests, service definitions, pipeline variables, and control plane APIs.

### 19.3. Separation of duties

Separate secret managers from job runners when needed. Separate deploy permissions from secret read permissions and branch/workflow modification permissions.

### 19.4. Process users

Run applications under dedicated, unprivileged users. Restrict shells, ptrace/debug permissions, and file access from other processes according to platform capabilities.

### 19.5. Child process allowlists

Construct a dedicated environment for child processes. Do not pass all parent variables if the child only needs `PATH`, locale, and specific configs.

## 20. Validation and fail-safe behavior

Environment variable values can be malformed, missing, out of bounds, or deliberately manipulated.

Must validate:
- Data type and format.
- Port within valid range.
- URL against scheme/host/port allowlist.
- File path within allowed root.
- Boolean with defined representations.
- Numeric value with min/max.
- Enum accepting only valid values.
- Secret reference pointing to authorized resources.
- Feature flags not bypassing authorization.

### 20.1. Fail closed

If a required variable for authentication, TLS, or authorization is missing or invalid, the application should abort startup or deny sensitive functionality. Never fall back to anonymous mode or insecure fallbacks.

### 20.2. Safe defaults

Defaults must be secure and appropriate for production. For example, do not enable debug, bind publicly, trust arbitrary proxies, or disable TLS verification.

### 20.3. Error handling

Error messages may state the variable name and validation reason, but never print the value. Avoid placing secrets into exceptions, stack traces, or support logs.

### 20.4. Unicode and normalization

Define rules for variable names and values. Avoid lookalike names, Unicode confusable characters, or inconsistent normalization across platforms.

## 21. Environment variables and configuration drift

Environment variables can change across deployments, hosts, runners, or operators. Drift can create differing behavior despite identical images or source commits.

### 21.1. Configuration comparison

Compare variable names, sources, versions, policies, and secret references. Never export secret values for diffing.

### 21.2. Baselines

Maintain schemas or manifests describing allowed variables, required/optional status, types, owners, and classifications.

### 21.3. Unknown variables

An application may ignore unknown variables while another library reads them. Review unfamiliar variables and lookalike names; do not assume a variable unread by the main application is harmless.

### 21.4. Drift alerts

Alert when sensitive variables are added, deleted, or modified; when debug is enabled; when endpoints switch to public; or when identities/roles change.

### 21.5. Rollback

Rollbacks must restore both configuration and compatible secret references. Never restore a revoked credential just to make an application run again.

## 22. Secret rotation and lifecycle

Secrets in environments have a lifecycle from creation, provisioning, usage, rotation, through revocation.

### 22.1. Short-lived credentials

Prefer short-lived credentials or workload identities. Scope by resource and audience; avoid static keys with broad permissions.

### 22.2. Rotation

When rotating:
1. Create a new credential.
2. Provision it to the workload via a secure mechanism.
3. Roll out processes to pick up the new value.
4. Verify connectivity and behavior.
5. Revoke the old credential.
6. Inspect logs/dumps/caches per policy.

### 22.3. Overlap windows

Some systems require a period where both credentials are valid for rollout. Limit the overlap window and monitor usage of the old credential.

### 22.4. Revocation

When exposure is suspected, revoke immediately per incident procedures; do not wait for the rotation schedule. Identify downstream services that may have received the credential.

### 22.5. Cleanup

Remove secrets from environment files, CI variables, deployment revisions, runner caches, and backups per retention policies. Verify old processes have stopped.

## 23. Testing and security validation

Testing environment variables must verify sources, scopes, behavior, and data leakage paths.

### 23.1. Inventory verification

Reconcile declared variables with variables actually in use. Identify required variables, orphaned variables without owners, and variables with multiple sources.

### 23.2. Permission testing

Use test principals to verify who can read or modify environments, service definitions, Secret objects, and CI variables.

### 23.3. Redaction testing

Use non-sensitive canary values to verify logs, errors, and reports are masked. Do not use production secrets to test redaction.

### 23.4. Inheritance testing

Use child process fixtures to verify only allowlisted variables are passed. Do not dump real environments into test output.

### 23.5. Validation testing

Test missing values, wrong types, non-allowlisted URLs, path boundaries, and overly long values in test environments. Confirm the application fails closed.

### 23.6. Rotation testing

Use test credentials to verify rollout, overlap, and revocation. Check that old processes do not continue using expired credentials.

### 23.7. Drift testing

Compare effective configuration against baselines, including CI, containers, Kubernetes, and cloud control planes.

## 24. Monitoring and auditing

Monitor who creates, reads, modifies, and uses sensitive environment variables.

### 24.1. Events to collect

- Environment variable create/update/delete.
- Secret manager access and version changes.
- CI variable scope and permission changes.
- Container image/configuration changes.
- Kubernetes ConfigMap/Secret/Pod spec changes.
- Service manager unit/environment file changes.
- Cloud task/function configuration updates.
- Process restarts and deployment revisions.
- Debug mode or logging level changes.
- Unexpected outbound proxy/endpoint changes.
- Access to diagnostic bundles or crash dumps.

### 24.2. Anomaly signals

- Secret read by an unfamiliar principal or job.
- `PATH` or loader variables changed out of schedule.
- Debug mode enabled in production.
- `DATABASE_URL` or API endpoints pointing to unfamiliar hosts.
- Production secrets appearing in test runners.
- Environment dumps created or uploaded.
- CI jobs printing masked values.
- Pods receiving `envFrom` from Secrets not belonging to the workload.
- Old credentials still used after rotation.
- Configuration variables changed without deployment/change records.

### 24.3. Audits do not store secret values

Record actor, resource, variable name, source, version, and timestamp. Avoid recording full values. With secret managers, use version/reference IDs and event metadata.

### 24.4. Centralized logging

Ship audits to a centralized system with independent permissions and retention. Anyone authorized to modify deployments should not be able to delete audit evidence.

## 25. Responding to exposed or modified environment variable incidents

When secret exposure or runtime configuration tampering is suspected:

### Step 1: Identify scope

Record application, host, container, Pod, CI job, variable name, source, process, principal, and timestamp. Do not copy secret values into tickets.

### Step 2: Preserve evidence

Collect audit logs, deployment revisions, secret versions, redacted CI logs, process metadata, and network events. Protect dumps or bundles if needed for investigation.

### Step 3: Containment

Per the incident commander:
- Revoke or rotate suspected compromised credentials.
- Stop compromised jobs or processes.
- Block abnormal network routes or endpoints.
- Revoke principals authorized to modify environments.
- Isolate runners/containers/hosts if necessary.
- Pause deployments using suspected tampered configs.

### Step 4: Assess exposure

Determine whether the secret appeared in child processes, logs, dumps, images, CI artifacts, or diagnostics. Identify which systems the credential could access and whether it was used.

### Step 5: Restore configuration

Restore from a baseline or verified version. Fix precedence, scope, permissions, and validation. Rebuild images if secrets were ever baked into layers.

### Step 6: Roll out and verify

Restart/roll out workloads to pick up new config. Verify old credentials are revoked, endpoints are correct, debug is off, and the application operates per policy.

### Step 7: Lessons learned

Update inventories, secret lifecycles, CI scopes, process isolation, redaction, and drift alerts. Add tests to prevent recurrence.

## 26. Controlled environment variable testing procedure

### Step 1: Confirm scope

Record hosts, applications, processes, containers/Pods, CI jobs, environments, principals, and variables authorized for testing. Exclude production secrets or unauthorized data.

### Step 2: Collect read-only metadata

Gather variable names, sources, owners, scopes, types, classifications, and consumers. Do not read or export secret values unnecessarily.

### Step 3: Check read/write permissions

Verify permissions on service definitions, environment files, secret managers, CI variables, Pod specs, and control planes.

### Step 4: Check precedence

Use non-sensitive fixture variables to confirm higher-priority sources and effective values. Record behavior per framework/version.

### Step 5: Check process inheritance

Run a test process without real secrets and verify child processes only receive allowlisted variables.

### Step 6: Check injection and validation

Use fixtures containing special characters, test URLs, path boundaries, and wrong types. Confirm no commands execute, no files are written outside roots, and no out-of-scope endpoints are called.

### Step 7: Check redaction

Confirm logs, errors, CI reports, and telemetry do not contain full canary values.

### Step 8: Check rotation

Use test secrets to verify processes receive new versions and old credentials are revoked as planned.

### Step 9: Check container/orchestrator

Verify images contain no secrets, Pods only receive needed keys, RBAC is restricted, and cleanup works.

### Step 10: Record evidence

Record variable name, source, principal, policy, result, and timestamp. Do not record secret values or full environments.

## 27. Example principled secure configuration

Illustrative YAML describing a schema for an application. This is not universal syntax for every framework:

~~~yaml
environment:
  APP_ENV:
    required: true
    type: enum
    allowed:
      - development
      - test
      - staging
      - production
    classification: internal
    owner: application-platform
  LOG_LEVEL:
    required: false
    type: enum
    allowed:
      - INFO
      - WARN
      - ERROR
    production_default: INFO
    classification: internal
  DATABASE_URL:
    required: true
    type: secret_reference
    source: secret-manager
    scope: application-database-only
    rotation: managed
    classification: secret
  HTTPS_PROXY:
    required: false
    type: url
    allowed_hosts:
      - approved-egress-proxy.internal
    classification: confidential
  DEBUG:
    required: false
    type: boolean
    production_allowed: false
    classification: internal
  PATH:
    source: trusted-runtime
    writable_by_application_user: false
    classification: internal
process:
  child_environment: allowlist
  dump_environment: prohibited
  log_secret_values: prohibited
~~~

The schema must be translated into real validation in the framework or deployment platform. Do not merely document policies; verify effective configuration at runtime.

## 28. Read-only inspection command examples

The commands below illustrate viewing variable names or metadata without printing secret values.

PowerShell: list variable names of the current process:

~~~powershell
Get-ChildItem Env: | Select-Object -ExpandProperty Name
~~~

PowerShell: check if a variable exists without printing its value:

~~~powershell
if (Test-Path Env:APP_ENV) { "APP_ENV is present" } else { "APP_ENV is missing" }
~~~

Bash: list variable names in the current shell:

~~~bash
compgen -e
~~~

Kubernetes: list variable names declared directly in a Pod's containers:

~~~bash
kubectl get pod POD_NAME -n NAMESPACE -o jsonpath='{range .spec.containers[*].env[*]}{.name}{"\n"}{end}'
~~~

Kubernetes: check current principal's permissions on the Secret API without reading secrets:

~~~bash
kubectl auth can-i get secrets -n NAMESPACE
~~~

Linux: view listening processes without dumping environments:

~~~bash
ss -lntp
~~~

Commands can reveal variable names, namespaces, or process metadata. Use approved contexts and principals. Avoid commands that dump entire environments, process command lines, or Secret objects into terminals/logs.

## 29. Practical example: API service on Kubernetes

An API service runs in Kubernetes, requiring `DATABASE_URL`, an API endpoint, log level, and cloud identity. CI deploys Pods from signed images.

Assessment flow:

1. **Inventory:** identify variable names, purposes, classifications, sources, owners, and consumers.
2. **Secret source:** `DATABASE_URL` is provisioned via secret manager integration; not stored literally in Dockerfiles or ConfigMaps.
3. **Identity:** the Pod uses a dedicated workload identity accessing only required databases and secrets.
4. **Pod spec:** `env` declares specific keys, not `envFrom` across an entire Secret unnecessarily.
5. **RBAC:** developers lack `get`/`list`/`watch` on production Secrets; deployment identities hold only necessary permissions.
6. **Network:** the Pod only connects to approved database endpoints; egress is restricted.
7. **Process:** the application runs non-root and does not pass secrets to unnecessary child processes.
8. **Logging:** startup logs only record variable presence and configuration version; values are not printed.
9. **Debug:** production profile prevents enabling debug via out-of-policy variables.
10. **Rotation:** new Secret versions trigger rollouts; old credentials are revoked after verification.
11. **CI:** fork pull requests do not receive production secrets; release jobs use protected environments.
12. **Audit:** Pod spec, Secret reference, and IAM policy changes are recorded.
13. **Recovery:** if an environment dump leaks, rotate credentials, rebuild Pods, and inspect downstream access.

The desired outcome is that processes only receive necessary configuration, secrets never enter images/logs, and environment changes remain traceable.

## 30. Inventory template for environment variables

Illustrative metadata example containing no secret values:

~~~yaml
application_id: ORDER-API-01
environment: production
owner: order-platform
variables:
  - name: APP_ENV
    purpose: runtime_profile
    classification: internal
    source: deployment_config
    scope: application_process
    writable_by: release_pipeline
    allowed_values:
      - production
    audit: enabled
  - name: DATABASE_URL
    purpose: database_connection
    classification: secret
    source: secret_manager_reference
    scope: order-api-database
    consumer: application_process
    rotation: managed
    value_in_inventory: prohibited
  - name: LOG_LEVEL
    purpose: application_logging
    classification: internal
    source: deployment_config
    allowed_values:
      - INFO
      - WARN
      - ERROR
    production_default: INFO
  - name: HTTPS_PROXY
    purpose: outbound_proxy
    classification: confidential
    source: platform_config
    allowed_hosts:
      - approved-egress-proxy.internal
process_controls:
  child_environment: allowlist
  dump_environment: restricted
  debug_mode: disabled
  run_as_non_root: true
monitoring:
  variable_changes: audited
  secret_access: monitored
  debug_enablement: alerted
  configuration_drift: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Real inventories store only names, metadata, and secret references. Never store secret values, tokens, or private keys.

## 31. Common mistakes

**Treating the environment as a secret store:** processes and tools with appropriate privileges can read values.

**Dumping the entire environment for debugging:** logs or support bundles may contain credentials.

**Placing secrets in Dockerfile `ENV`/`ARG`:** image metadata, layers, or build caches can retain values.

**Sharing secrets across environments:** test runners can open paths into production.

**Letting child processes inherit every variable:** compilers or plugins can receive unnecessary secrets.

**Trusting CI masking:** scripts can transform secrets before logging them.

**Using `PATH` or loader variables from untrusted input:** can alter executables or loaded libraries.

**Concatenating variables into shell commands:** can lead to command injection.

**Using unvalidated URLs from environment variables:** can redirect traffic to unintended endpoints or cause SSRF.

**Relying on `.gitignore`:** tracked files and Git history can still contain secrets.

**Putting secrets in ConfigMaps:** ConfigMaps are not meant for confidential data.

**Assuming base64 is encryption:** Kubernetes Secrets need appropriate RBAC and encryption at rest.

**Not checking configuration precedence:** effective values may differ from operator expectations.

**Rotating secrets without restarting processes:** old processes may continue using stale credentials.

**Not auditing variable changes:** attackers can enable debug or change endpoints undetected.

**Not cleaning up temporary environments:** secrets and tokens remain after jobs finish.

## 32. Environment variable review checklist

- [ ] Inventoried variable names, purposes, owners, sources, and consumers.
- [ ] Variables classified as public, internal, confidential, or secret.
- [ ] Secret values excluded from inventories, source, and tickets.
- [ ] Configuration precedence documented and verified.
- [ ] Production defaults are secure and fail closed on missing required variables.
- [ ] Secrets provisioned via secret manager or appropriate runtime mechanism.
- [ ] Credentials segregated by environment and workload.
- [ ] Read/write access to environments and secrets restricted.
- [ ] Child processes receive only an environment allowlist.
- [ ] `PATH`, loader, and runtime options controlled.
- [ ] Values validated against types, ranges, paths, and URL allowlists.
- [ ] Untrusted variables never concatenated into shells, SQL, or templates.
- [ ] Debug mode and verbose logging restricted in production.
- [ ] Logs, dumps, reports, and telemetry redacted.
- [ ] Container images and build caches free of secrets.
- [ ] Kubernetes ConfigMaps contain no secrets; Secrets protected by RBAC and encryption at rest.
- [ ] CI variables have appropriate scopes, protected environments, and masking.
- [ ] Forks/untrusted jobs do not receive production credentials.
- [ ] Cloud workloads prefer short-lived identities over static keys.
- [ ] Proxies, `NO_PROXY`, and CA bundles have owners and allowlists.
- [ ] Rotation includes rollout, revocation, and verification of old processes.
- [ ] Configuration drift and unknown variables monitored.
- [ ] Audits record actor, variable name, source, version, and timestamp without recording values.
- [ ] Alerts configured for abnormal secret access, debug enablement, and endpoint changes.
- [ ] Crash dumps, support bundles, and diagnostic APIs have access/retention controls.
- [ ] Ephemeral jobs/environments revoke secrets upon completion.
- [ ] Incident response procedure exists for leaked or unauthorized environment changes.
- [ ] Owners, exception expiries, and review schedules updated.

## 33. Conclusion

Environment variables are a universal configuration interface across operating systems, runtimes, applications, containers, cloud, and CI/CD. Their attack surface spans provisioning sources, precedence, process inheritance, child processes, read/write permissions, secret injection, runtime loaders, proxies, logs, dumps, image metadata, and control planes.

Secure design requires classifying variables, controlling sources and precedence, provisioning secrets by least privilege, restricting inheritance, validating values in context, and never writing secrets to logs or artifacts. Environment variables do not replace secret managers and are not automatically encrypted in processes. Across containers, Kubernetes, cloud, and CI, both configuration write permissions and value read permissions must be controlled. Rotation is only complete when workloads receive new credentials and old credentials are revoked. Inventories, audits, and testing with canary fixtures help detect leaks and drift without exposing real secrets.

## Key terms to remember

- **Environment variable:** a name/value pair provided to a process at startup.
- **Process environment:** the set of variables a process can read.
- **Environment inheritance:** the mechanism by which a child process receives variables from its parent process.
- **Configuration precedence:** priority order when multiple sources supply the same configuration.
- **Secret manager:** service that manages, issues, and rotates secrets.
- **Secret injection:** delivering secrets to a workload at runtime.
- **Redaction:** masking or removing sensitive values from logs/output.
- **PATH hijacking:** exploiting executable search order to run an unintended binary.
- **Dynamic loader:** component that loads libraries into a process.
- **SSRF:** Server-Side Request Forgery, causing a server to send requests to unintended destinations.
- **Configuration drift:** divergence between runtime configuration and baseline.
- **Workload identity:** identity bound to an application or workload.
- **Short-lived credential:** credential with a short lifetime.
- **ConfigMap:** Kubernetes resource storing non-secret configuration.
- **Kubernetes Secret:** Kubernetes resource managing sensitive data; requires additional RBAC and encryption.
- **Ephemeral runner:** temporary runner created and cleaned up after a job.
- **Fail closed:** refusing operation when security conditions cannot be verified.
- **Allowlist:** explicit list of permitted values or sources.
- **Crash dump:** record of process state at the time of a failure.
- **Least privilege:** granting only the minimum required permissions.
