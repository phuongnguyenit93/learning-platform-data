# Startup Arguments, Environment Variables, Configuration Files, and Defaults

When a program starts running, it needs to know what to do, where to connect, what limits to use, and which features to enable. These values can come from command-line arguments, environment variables, configuration files, deployment metadata, or defaults defined in the software.

Multiple configuration sources can coexist and even specify different values for the same property. If the program lacks clear rules, the outcome can depend on how it was launched, the working directory, the service manager, the container, the user, or the deployment environment. A service may run properly when launched from a terminal yet behave differently when started by a scheduler or process management system.

To understand the effective configuration, four questions need to be answered:

- **Where do values come from?** Startup arguments, environment variables, files, a secret store, or defaults?
- **Which source takes precedence?** When multiple sources set the same key, what are the override and merge rules?
- **Are the values valid?** How are data types, ranges, formats, and cross-field relationships checked?
- **When do values take effect?** At startup, on reload, after restart, or per operation?

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding runtime independently of programming languages**. Here, runtime refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to executables, services, workers, containers, desktop applications, and distributed systems; how arguments, environment variables, and files are read depends on the OS, runtime, and deployment platform.

## 1. What is environment configuration?

Environment configuration is the set of values that controls a program's behavior during a single run or throughout the process lifecycle. Examples include:

- Addresses and ports that a service listens on.
- Endpoints for databases, caches, or APIs.
- Timeouts, retry limits, and concurrency limits.
- Directories for data, logs, and temporary files.
- Feature flags and operational modes.
- Language, timezone, and locale.
- Log levels, sampling rates, and telemetry endpoints.
- Credentials, certificates, and secret paths.
- Limits for memory, workers, or connection pools.

Configuration allows the same artifact to be used across multiple environments. The binary can remain unchanged while endpoints, logging levels, or resource limits vary across development, test, staging, and production.

Configuration is also part of the runtime contract: it defines how the program starts up and interacts with its surrounding environment.

## 2. Common configuration sources

A program can read configuration from multiple sources:

| Source | Example | Characteristics |
| --- | --- | --- |
| Default values | Default timeout in the program | Always present unless replaced by another source |
| Startup arguments | --port 8080 | Tied to a specific launch |
| Environment variables | APP_PORT=8080 | Inherited by the process from its parent environment or set at launch |
| Configuration files | app.yaml, settings.json | Can contain structured data and multiple groups of values |
| Secret/config store | Secret manager, deployment config | Can be provisioned dynamically by identity or environment |
| Platform metadata | Container/VM/service metadata | Depends on the execution environment |
| Remote configuration | Config service or control plane | Can change while the process is running |

Not every application supports every source. Some values may only be read from files, while others only from the command line or an administrative API. You must consult the contract of the program itself.

## 3. Startup arguments (command-line arguments)

Startup arguments are values passed to a process at process creation time. They are commonly used to specify mode, input, configuration file, port, or certain overrides for a specific run.

Conceptual example:

~~~text
service --config /etc/service/app.yaml --port 8080 --log-level info
~~~

Common argument forms:

- **Flag:** enables/disables a behavior, e.g., --verbose.
- **Option with value:** a key followed by a value, e.g., --port 8080.
- **Key=value option:** e.g., --port=8080.
- **Positional argument:** a value determined by position, e.g., a filename or subcommand.
- **Subcommand:** selects a group of behaviors, e.g., serve, migrate, or inspect.
- **Repeated option:** an option appearing multiple times to build a list, if supported by the parser.

The command line is useful when an explicit override is needed for a single run, but quoting, escaping, validation, and visibility in process lists must be managed.

## 4. Command-line parsing and quoting

OSes do not necessarily pass the command line to a process using the same model. On many Unix-like systems, a process receives an argument array already split by the shell before invoking the executable. On Windows, a process typically receives a command-line string, and the runtime/CRT applies parsing rules to build the argument list.

Therefore, the same command displayed in a terminal can be parsed differently depending on the shell and OS. Whitespace, quotation marks, backslashes, special characters, and Unicode can all have an effect.

Conceptual example:

~~~text
--label "primary worker"
--path "C:\Program Files\Service"
--message "hello world"
~~~

When passing arguments through scripts, schedulers, or process launchers, use safe argument-list APIs rather than arbitrary string concatenation. Avoid interpolating untrusted data into a command string because it can cause command injection or alter argument boundaries.

## 5. Environment variables

Environment variables are name/value pairs attached to a process's environment. They are commonly used to configure a process without modifying the command line or files inside an image.

Example:

~~~text
APP_MODE=production
APP_PORT=8080
APP_LOG_LEVEL=info
DATABASE_URL=...
~~~

Important characteristics:

- Values are typically represented as strings.
- A process typically receives a copy of its environment at launch time.
- Child processes typically inherit the environment from the parent process, unless the launcher alters it.
- Changing a process's environment does not automatically change the environment already copied into a running child process.
- Variable names may be case-sensitive depending on the OS and API.
- Environment size and name/value lengths may be subject to system limits.

Environment variables are convenient for deployment and container configuration, but they are not a completely secure secret store. Values can be exposed through diagnostics, dumps, process inspection, or logs if left uncontrolled.

## 6. Environment inheritance and the process tree

When a process creates a child process, it can pass the entire environment, a subset of the environment, or a new environment constructed by the launcher.

~~~mermaid
flowchart TD
    S["Service manager / shell"]
    A["Process A"]
    B["Child process B"]
    C["Child process C"]
    S -->|"environment"| A
    A -->|"inherit or override"| B
    A -->|"filtered environment"| C
~~~

This creates several situations:

- Child processes receive endpoints or credentials from their parent.
- If the parent changes its environment after launch, newly spawned children receive the new values while older children keep their old snapshot.
- A launcher filters out a required environment variable.
- A process has a different PATH and therefore resolves a different executable.
- A service manager provides different variables than an interactive terminal.

When debugging, inspect the environment of the actual failing process. The environment of your current shell does not prove that a running service process has the same values.

## 7. Configuration files and data structures

Configuration files are well-suited when there are many properties, nested structures, or lists. Common formats include:

- INI or key-value format.
- JSON.
- YAML.
- TOML.
- XML.
- Application-specific configuration files.

Example of tree-structured configuration:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
  read_timeout: 5s

logging:
  level: info
  format: json

worker:
  count: 8
  queue_limit: 500
~~~

The format only defines how data is represented. Key semantics, data types, defaults, merging, and validation are still defined by the application or schema.

A file that parses successfully is not necessarily a valid configuration. For example, a port may be an integer yet out of range; worker count may be negative; a timeout may be 0 while the API rejects it.

## 8. Configuration file paths and working directory

Relative paths are usually interpreted relative to the process's working directory or according to application-specific rules. The working directory can differ across:

- Running from a terminal.
- Being launched by a service manager.
- Running inside a container.
- Running from an IDE.
- Running via a scheduler or test runner.

For example, the same path settings/app.yaml can point to different files if the current working directory differs.

You must clearly define the base path:

- Relative to the current working directory.
- Relative to the executable directory.
- Relative to the config file location.
- Absolute path.
- Path resolved via an environment variable or platform-specific directory.

For critical configuration, log the resolved canonical path. Avoid silently falling back to a same-named file in another directory if doing so could cause the process to use the wrong production configuration.

## 9. Default values (defaults)

A default is the value used when no configuration source provides a value for a property.

Defaults can reside in:

- Constants or code within the program.
- Schema/default annotations.
- A default config file packaged with the application.
- The runtime/framework.
- Deployment charts or templates.
- The service manager or container entrypoint.

Defaults should be treated as part of the contract. If a default changes between two versions, behavior can change even if nobody modifies a configuration file.

Document defaults explicitly for critical properties, especially timeouts, retries, concurrency, network bindings, logging, and security modes. Safe defaults should prefer failing closed for sensitive access permissions and setting reasonable resource limits.

## 10. Precedence order across configuration sources

When multiple sources set the same key, the application must define which source has higher priority.

An example ordering:

~~~text
Built-in defaults
    < Config file
    < Environment variables
    < Command-line arguments
~~~

This is merely a common convention, not a mandatory rule. Another application may place remote configuration or command-line arguments at a different position.

What matters is that:

- The ordering must be documented.
- Each key must have clear override semantics.
- The ordering must not depend accidentally on file loading order.
- Diagnostics need to show which source won.
- Secrets may have separate policies and should not be merged arbitrarily.

An effective value needs provenance: the final value and the source that provided it.

## 11. Merge, override, and replace

When two sources provide configuration structures, the application must define how to combine them.

There are three common semantics:

- **Override:** the value from the higher-priority source replaces the old value.
- **Merge:** combines fields; fields absent in the new source retain their old values.
- **Replace:** the entire object/list is replaced by the new object/list.

Example:

~~~yaml
# Base configuration
worker:
  count: 4
  queue_limit: 100
  mode: balanced

# Environment override
worker:
  count: 8
~~~

If merged per field, the result can be count 8, queue_limit 100, and mode balanced. If the entire object is replaced, the latter two fields may disappear or revert to defaults.

Lists can also be merged by appending, replacing, or merging by key. There is no universal semantics across all parsers. You must verify the implementation and write tests for multi-layered configuration cases.

## 12. Absent, empty, null, and default values

A common configuration bug is treating the following states as identical:

- Key does not appear.
- Key appears with an empty string.
- Key has a null value.
- Key has the value 0.
- Key has the value false.
- Key has an explicit default value.

They can carry different meanings. For example, an undeclared timeout might use a 30-second default; a timeout of 0 might mean no waiting; an empty string might be a misconfiguration or a request to disable an endpoint.

When parsing, preserve the ability to distinguish "not provided" from "provided with an empty/false/zero value" if business logic requires it. Do not use a simple truthy check to decide whether to override.

## 13. Data types and configuration conversion

Environment variables and command-line arguments are usually strings, whereas the program needs booleans, integers, durations, lists, or enums.

Conversion examples:

~~~text
"8080"       -> integer port
"true"       -> boolean
"5s"         -> duration
"read,write" -> list of permissions
"production" -> environment enum
~~~

The parser must clearly specify:

- Does boolean accept true/false, 1/0, or yes/no?
- Does integer allow plus signs, minus signs, or whitespace?
- What units does duration use?
- Do comma-separated lists support escaping?
- Are enums case-sensitive?
- Is Unicode normalization applied?
- Are invalid values rejected or fallen back?

Avoid overly broad implicit conversions. For example, the string "false" must not be interpreted as true simply because it is non-empty.

## 14. Validation: valid syntax is not enough

Validation must run after parsing and before the configuration is used.

Validation layers:

1. **Syntax:** can the file or arguments be parsed?
2. **Type:** do fields have the correct types?
3. **Range:** are ports, timeouts, and worker counts within bounds?
4. **Required:** are all required fields present?
5. **Cross-field:** are two or more fields compatible with each other?
6. **Environment:** do paths, permissions, endpoints, and certificates exist and remain accessible?
7. **Capability:** does the runtime or OS support the selected option?
8. **Security policy:** does the value violate any policy?

Examples: TLS enabled while certificate path is empty; worker count exceeding the resource budget; port outside the valid range; log directory not writable. These cases should be detected before the service accepts traffic.

## 15. Fail-fast and fallback

When configuration is invalid, the program must decide whether to halt startup or use a fallback.

**Fail-fast** is appropriate when a required value is missing or a misconfiguration could cause a security flaw, data loss, or undefined behavior.

**Fallback** is appropriate when a safe, documented alternative exists—for example, an optional cache can be disabled if its backend is unavailable.

Never silently fall back on sensitive values such as authentication mode, TLS verification, access policies, or database endpoints. Falling back allows the service to "keep running" while potentially operating in the wrong environment.

Error messages should specify the key, source, validation error, and remediation, without printing secrets or the entire config containing sensitive information.

## 16. Environment-specific configuration

An application may have separate configurations for development, test, staging, and production. These configurations typically differ in endpoints, logging, resource limits, feature flags, and credentials.

Avoid creating too many nearly identical config copies because they easily drift. A common pattern:

- Base config holds shared values.
- Environment overlay holds only necessary differences.
- Secrets are supplied through a separate channel.
- Schema and validation are shared.
- Each deployment records its config version or fingerprint.

Do not infer a security policy automatically from an environment name without verifying it. For instance, `APP_ENV=production` does not automatically guarantee that TLS verification is enabled or debug endpoints are disabled.

## 17. Configuration provenance: knowing where values come from

When investigating behavior, knowing only the final value may not be enough. You need to know which source provided it.

An effective configuration report might look like:

~~~text
server.port:
  effective_value: 8080
  source: command_line
  overridden_sources:
    - environment: APP_PORT
    - file: server.port
  default: 8000
~~~

Provenance helps explain why a value differs from expectations. It also helps detect unintended overrides, such as a leftover environment variable from a service manager overriding a new file.

For secrets, do not display the value; display only the source name, presence status, and non-sensitive metadata if policy permits. Configuration fingerprints should strip or hash secrets appropriately.

## 18. Startup arguments and environment variables can be exposed

The command line and environment are not secret stores.

They can appear in:

- Process inspection or process lists.
- Crash dumps and diagnostic bundles.
- Launcher or service manager logs.
- CI job output.
- Shell history.
- Monitoring agents or process supervisors.
- Child processes inheriting the environment.
- Unfiltered support bundles or telemetry.

Avoid passing passwords, private keys, or sensitive tokens via command-line arguments. Environment variables also carry risk and can be inherited unexpectedly. Prefer a secret manager, restricted-permission files/handles, or platform credential mechanisms, depending on the deployment model.

Do not log the entire command line or environment in production without redacting sensitive data.

## 19. Secrets and regular configuration should be managed separately

Regular configuration can be stored in version-controlled files or deployment manifests. Secrets require separate lifecycle management, access controls, and rotation mechanisms.

Principles:

- Supply secrets only to processes that need them.
- Use identity/roles to fetch secrets when appropriate.
- Restrict permissions on secret files or mounts.
- Do not embed secrets in immutable images or source repositories.
- Do not log secrets during parsing/validation.
- Maintain a rotation workflow and handling for expired credentials.
- Define whether secrets are read at startup or refreshed periodically.
- Avoid letting child processes inherit unnecessary secrets.

If a secret is updated in a secret store, a running process does not automatically pick up the new value unless there is a refresh mechanism, file mount update, or restart.

## 20. Startup configuration and runtime configuration

Not all configuration can change while a process is running.

- **Startup-only:** read only during initialization, e.g., listen port or runtime mode.
- **Reloadable:** can be updated via reload signal, API, or file watcher.
- **Per-operation:** passed with each request/task.
- **Dynamic remote config:** updated from a control plane or config service.

If a startup-only field changes, a restart or new instance is required. If reloadable, there must be rules for applying, rolling back, and synchronizing across workers.

Do not assume that editing a configuration file on disk will alter a running process's behavior. Software must actively watch for and apply changes according to its contract.

## 21. Safe configuration reloading

Reloading can create races if some threads read the old configuration while another thread updates fields individually.

A safe strategy is:

1. Read the entire new configuration into a temporary object.
2. Parse and validate thoroughly.
3. Verify required resources can be created/allocated.
4. Create an immutable configuration snapshot.
5. Atomically publish the new snapshot to readers.
6. Allow in-flight operations to finish with the old snapshot if semantics require it.
7. Release the old snapshot once no readers reference it.

~~~mermaid
flowchart TD
    F["Config file / remote source changes"]
    F --> P["Parse into temporary snapshot"]
    P --> V{"Validation passes?"}
    V -->|"No"| E["Keep old config, report error"]
    V -->|"Yes"| A["Publish new snapshot"]
    A --> R["Readers use new snapshot"]
~~~

Do not update global variables piecemeal if fields have dependencies. For example, an endpoint and its credentials must be swapped together to avoid requests using the new endpoint with old credentials.

## 22. File watchers and reload triggers

Some programs use file watchers or signals to detect configuration changes. Notifications can be coalesced or lost, and file writers may write contents in multiple steps.

To avoid reading a partially written file:

- Write the new file to a temporary path.
- Flush data according to durability requirements.
- Atomically rename/replace if supported by the filesystem.
- When the watcher receives a notification, re-read the entire file.
- Parse/validate before publishing.
- Implement periodic reconciliation in case notifications are lost.

Do not treat each watcher event as a complete configuration revision. A notification only signals that the source may need to be re-read.

## 23. Restarts, rolling updates, and config drift

Some changes only take effect after a restart. Restarting many instances simultaneously can cause connection storms or downtime; rolling updates replace groups incrementally to preserve capacity.

When restarting, determine:

- Which config version the new instance uses.
- Whether secrets are refreshed.
- How resource pools are warmed up.
- How old instances drain requests.
- Whether rollback occurs if startup validation fails.
- Whether the new config is compatible with the current schema/database/API.

Config drift occurs when instances of the same service unexpectedly run with different values. Observe config versions/fingerprints and effective settings per instance without exposing secrets.

## 24. Configuration and security

Configuration can open or close attack surfaces. Values requiring special attention include:

- Bind address: listening on localhost vs. all interfaces.
- TLS verification and certificate validation.
- Authentication/authorization mode.
- Debug/admin endpoints.
- CORS, allowed origins, and trusted proxies.
- File paths and permissions.
- Plugin/module search paths.
- Permitted commands or scripts for execution.
- Maximum body size, request limits, and timeouts.
- Secret sources and credential rotation.

Safe defaults should restrict privileges and exposure. If mandatory security configuration is missing, failing startup is usually better than automatically switching to a less secure mode.

Treat configuration as untrusted input: validate paths, URLs, enums, sizes, and references; do not allow arbitrary configuration to construct shell commands or load modules from untrusted sources.

## 25. Observability for effective configuration

To know which configuration a process is using, provide a safe observation mechanism:

- Config schema/version.
- Config source/provenance.
- Config fingerprint with secrets stripped.
- Runtime mode and feature flags.
- Effective non-secret values.
- Timestamp of the last successful reload.
- Reload failure count and validation errors.
- Instance ID and deployment/image version.

Do not expose configuration endpoints to arbitrary users. Require authentication, authorization, and redaction. A fingerprint is only meaningful if canonicalization and secret stripping are defined consistently.

## 26. Diagnosing configuration errors by symptom

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Runs from terminal, fails as service | Different environment, working directory, or identity | Process args, env allowlist, current directory |
| Uses wrong port/endpoint | Precedence or environment variable overrides file | Effective value and provenance |
| Config file not found | Relative path or different launcher directory | Canonical path, working directory |
| Parses successfully but fails startup | Type/range/cross-field validation | Schema, validation details |
| Config edited but process unchanged | Startup-only field or reload did not run | Reload contract, applied version |
| Some instances use different values | Config drift or uneven rollout | Config fingerprint per instance |
| Feature enabled unexpectedly | Different default/override/flag source | Feature flag provenance |
| Old credentials after rotation | Secret read only at startup | Refresh mechanism, restart |
| Child process connects to wrong service | Environment inheritance or different PATH | Child args/env, executable path |
| Service opens unexpected endpoint | Default bind address or override | Effective bind address, security policy |

When investigating, collect redacted command lines, environment allowlists, config paths, file hashes/versions, provenance, and validation results. You do not need to dump raw secrets to find the root cause.

## 27. Configuration design workflow

1. List properties that can vary across environments.
2. Classify fields as startup-only, reloadable, or per-operation.
3. Choose the appropriate source for each type: arguments, environment, files, secret store, or remote config.
4. Define defaults and precedence order.
5. Define merge/replace semantics for objects and lists.
6. Distinguish absent, empty, null, false, and zero.
7. Define type conversions, units, and validation.
8. Choose fail-fast or documented fallback.
9. Define path bases and working directory resolution.
10. Separate secrets from regular configuration.
11. Design provenance and redacted diagnostics.
12. If reloading is supported, use snapshots and atomic publishing.
13. Define restart/rolling update and rollback behavior.
14. Test shell quoting, process inheritance, and multiple OSes.
15. Monitor drift across instances and record config versions/fingerprints.

## 28. Common misconceptions to avoid

**"Environment variables are global across all processes."** No. Processes typically receive their own environment at launch, and child processes may receive an inherited or filtered copy.

**"Changing the shell's environment changes a running service's config."** No. A running process does not automatically receive new environment values.

**"The command line is parsed the same way on every OS."** No. Shells, launchers, and OSes have different argument rules.

**"A file that parses cleanly is a valid configuration."** No. Type, range, required, cross-field, environment, and security validations are still needed.

**"0, false, and absent mean the same thing."** No. They can carry different semantics.

**"Defaults are just an implementation detail."** No. Changing a default can alter production behavior even if nobody touches deployment configs.

**"The highest-precedence source is always environment variables."** No. Precedence is an application contract, not a universal rule.

**"Merging objects and lists always works the same way."** No. Lists may append, replace, or merge by key; this must be defined explicitly.

**"Editing a file makes the process reload automatically."** No. A supported reload mechanism and safe application logic are required.

**"Command lines and environments are safe places to store passwords."** No. They can appear in diagnostics, process inspection, or child processes.

**"All instances using the same config file definitely have the same configuration."** No. Mounts, versions, timing, environments, and caches may differ.

## 29. Key takeaways

Startup arguments, environment variables, configuration files, and defaults are the inputs that govern process behavior. When multiple sources exist, the application must define precedence, merge semantics, validation, and when values take effect.

Remember:

1. **Know your sources:** command line, environment, files, secret stores, remote config, and defaults.
2. **Define precedence:** specify which source wins and record provenance.
3. **Distinguish value states:** absent, empty, null, zero, and false are not implicitly identical.
4. **Parse then validate:** check types, ranges, field relationships, paths, capabilities, and security.
5. **Isolate secrets:** do not place credentials in command lines, logs, or immutable images.
6. **Understand process inheritance:** child processes may receive a different environment from their parent or current shell.
7. **Classify effective timing:** startup-only, reloadable, and per-operation.
8. **Reload via snapshots:** parse/validate completely before publishing consistently; retain old config if the new one is invalid.
9. **Observe effective configuration:** versions, sources, and redacted fingerprints explain differences across instances.
10. **Control drift:** record deployment configurations and verify consistency during rollouts.

A reliable configuration system lets you explain accurately why a process uses a specific value, where that value came from, and when it took effect. When command lines, environments, files, defaults, and secrets are managed under clear contracts, the same software can run consistently across diverse environments while preserving customizability, security, and operability, independently of programming language.
