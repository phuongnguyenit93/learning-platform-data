# Precedence Order Across Configuration Sources

## 1. Why can a configuration value appear in multiple places?

A program typically needs values such as listening ports, data paths, dependent service addresses, worker limits, log levels, timeouts, or feature flags. These values can come from many sources:

- Default values packaged with the program.
- Configuration files on the machine or in the deployment image.
- Files specific to development, staging, or production environments.
- Environment variables received by the process at launch.
- Command-line arguments passed by an operator.
- Configuration from a control plane or centralized management service.
- A secret store providing credentials and keys.
- Values derived from host, container, or execution platform metadata.

If the same key appears in multiple sources, the runtime needs a rule to decide which value takes effect. That rule is called **configuration precedence**. Without a clear definition, two machines running the same binary might behave differently because they receive configuration sources in different orders.

This lesson belongs to the **Environment Configuration** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independently of any specific programming language. The focus is on how to combine multiple sources, resolve conflicts per key, validate the outcome, and keep configuration consistent throughout the program lifecycle.

| Term | Meaning |
|---|---|
| **Configuration source** | A place that provides one or more configuration values |
| **Precedence** | The rule determining which source wins when multiple sources set the same key |
| **Overlay** | A configuration layer that supplements or overrides a base layer |
| **Merge** | Combining data from multiple sources according to defined rules |
| **Default** | Fallback value when no higher-precedence source provides the key |
| **Environment variable** | Value in the process environment, typically passed from a parent process or deployment system |
| **Profile** | A set of configurations tailored for an environment or execution purpose |
| **Provenance** | Information indicating which source an effective value came from |
| **Reload** | Re-reading and re-applying configuration while a process is running |
| **Configuration snapshot** | A consistent version of configuration used at a point in time |

## 2. Precedence and merge are two distinct decisions

### 2.1. Precedence: which key wins?

Suppose `request_timeout` appears in a configuration file, an environment variable, and the command line. If policy states that the command line has the highest precedence, the command-line value is selected.

~~~text
defaults:
    request_timeout = 10s

config file:
    request_timeout = 15s

environment:
    REQUEST_TIMEOUT = 20s

command line:
    --request-timeout=5s

effective:
    request_timeout = 5s
~~~

This is an example of a common order, not a mandatory rule for every application. Each system must publish its actual precedence.

### 2.2. Merge: how are structures combined?

Precedence answers which source wins when the same key has multiple values. Merge answers how to combine structures such as maps, lists, or nested objects.

Example:

~~~text
File A:
    server:
        port = 8080
        host = "0.0.0.0"

File B:
    server:
        port = 9090

Merged:
    server:
        port = 9090
        host = "0.0.0.0"
~~~

Here, the map is merged per key: `port` is overridden, while `host` is preserved from File A. Another system might replace the entire `server` object when File B defines it. Both approaches can be valid if clearly documented.

### 2.3. Do not assume all sources merge recursively

A file may be merged key-by-key, while lists may be replaced wholesale; an object may be shallow-merged; some sources may be treated as a complete document. Without explicit definitions, results can easily become surprising.

## 3. A common configuration precedence order

An application might choose an order from lowest to highest as follows:

~~~text
1. Built-in defaults
2. Packaged/base configuration
3. Host or system configuration
4. Application configuration
5. Environment-specific profile
6. Environment variables
7. Command-line arguments
8. Explicit runtime override / control-plane override
~~~

This ordering is solely an illustrative example. Not every system has all these sources, and some systems place remote config, command line, or secret stores in different positions.

### 3.1. Why do defaults usually have low precedence?

Defaults allow a program to run with minimal configuration. Deployers can change values without modifying the binary. If defaults had higher precedence than deployment configuration, custom values would have no effect.

### 3.2. Why does the command line usually have high precedence?

Command-line arguments are typically passed intentionally for a single run, such as changing a port or enabling diagnostic mode. Placing them at high precedence lets operators override base configuration for a single execution.

However, a platform might intentionally place centralized governance policies above the command line so users cannot bypass security limits. Precedence should reflect actual decision authority, not mere convenience.

### 3.3. Precedence must be published as part of the contract

Configuration documentation should state clearly:

- Which sources are supported.
- Which sources take higher precedence.
- Whether configurations are merged or replaced.
- Whether rules apply per key or across the whole document.
- How duplicate keys within the same source are handled.
- How unset, empty, and null values are represented.

## 4. Configuration sources and their scopes

| Source | Typical Scope | Points to Note |
|---|---|---|
| Built-in default | Every binary execution | Needs safe and reasonable values |
| Packaged config | A release/image | May change across package versions |
| System config | Host or node | Can affect multiple applications |
| Application config file | An application/instance | Requires access permissions and version management |
| Profile config | Development/staging/production | Must specify where the profile is selected from |
| Environment variables | A process and inherited child processes | Can be affected by parent process/container |
| Command line | A single launch | Can expose secrets in process lists or shell history |
| Remote configuration | An application, instance group, or tenant | Needs handling for versions, caching, outages, and reloads |
| Secret manager | Credentials/keys/tokens | Requires dedicated access and rotation policies |
| Runtime API override | A process or component | Must specify timing, concurrency, and lifetime |

A single source can contain both regular configuration values and secrets. Although both participate in resolution, the two categories of data should have different storage, access, logging, and audit policies.

## 5. Default configuration and packaged configuration

### 5.1. Built-in default

A default is the value used when no higher-precedence source supplies the key. Defaults should:

- Allow safe operation in common scenarios.
- Contain no credentials or secrets.
- Have reasonable resource limits.
- Have clear units and semantics.
- Not implicitly depend on the author's development machine.

For example, a default timeout might be 5 seconds rather than infinite. However, the right value depends on the workload and must be chosen deliberately.

### 5.2. Packaged/base configuration

A package or container image may include a base configuration file. This file defines defaults for a build, but should not contain deployment-specific information such as production passwords or internal addresses that vary by environment.

### 5.3. Defaults are not mandatory policies

If a value is a mandatory security limit, do not rely solely on placing it in a default that any other source can override. Distinguish between:

- **Default:** can be replaced.
- **Policy/constraint:** a condition that must always be obeyed.
- **Maximum/minimum bound:** bounds that every final value must satisfy.

For example, an operator can increase the worker count, but not exceed the maximum imposed by the platform. This is a validation constraint, not merely precedence.

## 6. Configuration files and environment profiles

### 6.1. Base file and overlays

An application might use a base file alongside overlay files:

~~~text
config/
    base.yaml
    development.yaml
    staging.yaml
    production.yaml
~~~

The runtime reads base first, then reads the selected profile and merges according to policy. A profile should contain only differences from base to avoid duplicating the entire configuration.

### 6.2. Profile selection is also configuration

The value selecting the profile, e.g., `APP_ENV=production`, itself needs a clear source and precedence. If a config file selects staging while the command line selects production, the runtime must know which source determines the profile before loading the corresponding overlay.

### 6.3. Do not guess the environment from hostname

Hostname, IP, or path can be useful as metadata, but inferring production/development from machine names easily leads to unexpected behavior. It is better to declare the profile explicitly via deployment metadata, environment variables, or controlled arguments.

### 6.4. Profiles are not a security mechanism

Setting `profile=production` does not automatically guarantee that production secrets are protected or debug endpoints are disabled. Security policies must be verified independently and must not rely on an easily spoofed environment label.

## 7. Environment variables

Environment variables are name/value pairs attached to a process's environment. A process usually receives them from its parent process, service manager, container runtime, shell, or deployment platform.

### 7.1. Advantages

- No need to modify configuration files inside an image.
- Easy to pass different configurations per deployment.
- Well-suited for containers and automatically launched processes.
- Useful for simple per-key overrides.

### 7.2. Limitations

- Usually strings, requiring parsing and type validation.
- Key names may undergo casing changes or different mappings across platforms.
- Can be inherited unintentionally by child processes.
- Can appear in diagnostic dumps, process inspection, or logs.
- Difficult to represent nested structures and complex lists without conventions.

### 7.3. Naming and mapping conventions

An application might adopt the convention:

~~~text
server.port          -> APP_SERVER_PORT
server.read_timeout  -> APP_SERVER_READ_TIMEOUT
logging.level        -> APP_LOGGING_LEVEL
~~~

Mappings must be stable, avoiding two distinct keys collapsing into the same environment variable name after normalization. Delimiters, casing, escaping, and list/index representations must be defined.

### 7.4. Absent vs. empty-string environment variables

These two states are not necessarily identical:

- Key does not exist: this source provides no value.
- Key exists with an empty string: the source explicitly provides an empty value.

If the runtime treats empty as unset, operators may be unable to clear a value that has a different default. If empty is a valid value, it must be parsed according to the key's type and semantics.

## 8. Command-line arguments

The command line is well-suited for intentional overrides in a single run:

~~~text
service --port 9000 --log-level debug --read-timeout 3s
~~~

### 8.1. Precedence and traceability

If the command line has high precedence, the effective value may differ from files and the environment. The runtime should provide a way to display the value's source so operators understand why editing a file had no effect.

### 8.2. Secrets should not be passed arbitrarily via the command line

Arguments can appear in process listings, shell history, job metadata, or monitoring systems. For secrets, use a secret manager, protected files, or dedicated credential mechanisms; the command line should only pass short-lived references/tokens if policy permits.

### 8.3. Boolean flags and negation

If both `--feature` and `--no-feature` exist, define precedence when both appear, as well as behavior when neither flag is passed. "Omitting the flag" should generally retain the value from lower-precedence sources rather than automatically setting it to false.

### 8.4. Repeating the same argument

For `--port 8000 --port 9000`, the parser must specify whether:

- The last value wins.
- The first value wins.
- An error is raised due to duplicate keys.
- Multiple values are allowed if the key is a list.

Do not let outcomes depend on undocumented parser details.

## 9. Remote configuration and control plane

Remote configuration enables changing settings without re-releasing binaries or modifying individual nodes. It is commonly used for feature flags, rollouts, endpoints, quotas, or policies.

### 9.1. Remote config can change while the process is running

Unlike files or environments typically read at startup, remote config can be updated continuously. The runtime needs to define:

- Do updates apply immediately or at the next reload?
- How long are values cached?
- When the remote service is unreachable, use the old version or fail closed?
- How are versions and validity checked?
- How to roll back to a previous version?

### 9.2. Version and freshness

Each config revision can carry a version, revision, or timestamp. The process should know which version is active and be able to detect out-of-order or stale updates. Timestamps from unsynchronized machines are not always sufficient to determine a newer version; monotonic revisions or control-plane-assigned versions are usually clearer.

### 9.3. Control plane and local overrides

If operators can override remote config using local files or the command line, precedence must be published. A governance policy may be designed to disallow local overrides from superseding it. This is an authority decision, not just a convenient ordering.

### 9.4. Outage and fail-safe behavior

When remote config is unavailable:

- Continue using the latest snapshot if still safe.
- Use safe defaults if no snapshot exists.
- Refuse startup if required configuration is missing.
- Switch a feature to fail-closed mode.

The right behavior depends on the key type. Routine timeouts may use cached values; sensitive access policies may require failing closed.

## 10. Secret stores as a special configuration source

A secret manager can supply passwords, API keys, certificates, private keys, or tokens. Secrets may be referenced from files/environments rather than embedded directly in config.

### 10.1. Do not treat secrets like ordinary strings

Secrets require:

- Least-privilege access.
- Access auditing and rotation.
- Keeping them out of logs/config dumps.
- Minimizing copying into environments or command lines when safer options exist.
- Clearing/zeroing memory when supported by the runtime and threat model.

### 10.2. Precedence must not accidentally expose or downgrade secrets

If the same secret key appears in a file, environment, and secret manager, determine which source is trusted. In a misconfigured setup, an environment variable might override the secret manager, causing the application to use stale or unmanaged credentials.

### 10.3. References and resolved secrets

Configuration can contain references such as `secret://service/database-password`; the runtime resolves the reference via the secret manager and keeps the value in memory according to policy. When diagnostics display provenance, show only the redacted source name/reference, never printing the resolved secret.

## 11. Resolving configuration per key

A simple algorithm iterates sources from highest to lowest priority and picks the first defined value:

~~~text
resolve(key, sources_high_to_low):
    for source in sources_high_to_low:
        if source explicitly defines key:
            return source.value
    return NOT_FOUND
~~~

Then apply defaults or report missing required configuration.

### 11.1. Distinguishing "undefined" from false/zero

The following values can all be valid:

- `false`
- `0`
- `""`
- `[]`
- `null` if permitted by the schema

Do not use truthiness to decide whether a key exists. For example, `worker.enabled=false` is an intentional override, not a reason to pull `true` from a lower-priority source.

### 11.2. Explicit unset or tombstone

Some systems need the ability to delete a value set by a lower-priority source. A tombstone or explicit unset marker can be used. The resolver must then distinguish:

- Key absent: continue searching lower sources.
- Key set to a value: select/merge the value.
- Key explicitly unset: block lower sources or revert to default according to contract.

Unset semantics must be explicitly defined; do not infer them from an empty string.

### 11.3. Required and optional keys

An optional key may use a default or be absent. A required key must be supplied after resolution; if missing, startup/reload should report a clear error rather than using an unsafe implicit value.

## 12. Merging maps, lists, and scalars

Different data types require clear merge semantics:

| Type | Selectable Rules | Example |
|---|---|---|
| Scalar | Value from higher-priority source wins | `port=9000` |
| Map/object | Recursive merge by key or replace entire object | `server.host`, `server.port` |
| List | Replace, append, prepend, or merge by ID | Allowed origins list |
| Set | Union, replace, or remove by element | Feature/capability set |
| Secret reference | Replace according to trusted source | Credential reference |

### 12.1. Lists do not have an obvious single merge rule

If the base file has:

~~~text
allowed_hosts = ["a.example", "b.example"]
~~~

and the overlay has:

~~~text
allowed_hosts = ["c.example"]
~~~

The result could be just `["c.example"]` (replace) or all three hosts (append/union). For a security allowlist, unintentional appending can widen access permissions. Therefore, replace is often easier to reason about unless explicit merge behavior is required.

### 12.2. Map merges can produce hybrid configurations

Recursive merging preserves fields absent from the overlay. While convenient, this can retain an old field that an operator thought was replaced as part of the whole object. For atomic-meaning objects such as a credential bundle or TLS identity, replacing the entire object may be necessary.

### 12.3. Deleting keys during merges

An overlay may need to delete a key from the base. Define a delete/tombstone syntax and how it interacts with defaults. Do not treat `null`, empty strings, or missing fields as deletion unless specified by the schema.

## 13. Data types, parsing, and post-merge validation

Environment variables and command lines are usually text; files may have types; remote config may be deserialized from a schema. Before the program uses values, normalize and validate them.

### 13.1. Schema-guided parsing

Examples:

~~~text
APP_PORT="8080"              -> integer 8080
APP_ENABLED="false"          -> boolean false
APP_TIMEOUT="250ms"          -> duration 250 milliseconds
APP_ALLOWED_HOSTS="a,b,c"    -> list according to declared delimiter
~~~

Do not guess types solely from strings. Durations need units; numbers need range bounds; booleans need accepted representations; lists need escaping rules if elements contain delimiters.

### 13.2. Validation on effective values

You can validate each source during parsing, but final validation must run after merging because constraints often span multiple keys:

- `min_workers` is not greater than `max_workers`.
- If TLS is enabled, certificate/key references must be present.
- Timeouts are non-negative and do not exceed policy maximums.
- Pool capacity does not exceed deployment quotas.
- Two endpoints do not collide if prohibited by contract.

### 13.3. Reject, clamp, or fallback?

When a value is out of range, the system can:

- **Reject:** report an error and refuse to start/reload.
- **Clamp:** bound to min/max if policy allows.
- **Fallback:** use the default value.

For security policies or required settings, rejecting is usually clearer than silently clamping/falling back. If fallback is used, log it so operators know the supplied value was not applied.

### 13.4. Unknown keys

Unknown keys may be typos or config meant for a different version. A system can reject unknown keys in strict mode or warn in compatibility mode. Do not silently ignore all unknown keys, because a typo can leave an important policy unapplied.

## 14. Load order and dependencies between configurations

Not every source can be read right at the beginning. For example, loading a profile file requires knowing which profile is selected; accessing remote config requires bootstrap endpoints and credentials.

A general sequence:

1. Read minimal bootstrap inputs.
2. Determine deployment/profile.
3. Load base and profile configurations.
4. Load environment/CLI overrides.
5. Resolve secret references.
6. Merge and parse the full configuration.
7. Validate schema and cross-field constraints.
8. Create a configuration snapshot.
9. Initialize subsystems from the snapshot.

### 14.1. Bootstrap configuration

Bootstrap config is the minimal set of values needed to load the rest of the configuration, such as control plane endpoint, tenant ID, or credential reference. It should have few keys, clear defaults/policies, and avoid circular dependencies.

### 14.2. Avoiding circular dependencies

You should not need remote config to discover the remote config address, or need the secret store to obtain credentials that the secret store itself requires before bootstrapping. Bootstrap values need an immediately available trusted source.

### 14.3. Load order is not subsystem initialization order

You can resolve the entire configuration first, then initialize subsystems according to their dependency graph. Do not let individual subsystems re-read sources independently in their own order, as that easily produces two different effective values inside the same process.

## 15. Configuration provenance: knowing where values come from

When an operator asks "why is the port 9000?", the runtime should be able to explain:

~~~text
key: server.port
effective_value: 9000
source: command-line
overrode:
    - defaults: 8080
    - config file: 8443
    - environment: 8500
~~~

This is provenance. It helps:

- Diagnose why editing a file had no effect.
- Detect unexpected overrides.
- Audit changes.
- Compare configurations across instances.
- Identify sources that are no longer used.

### 15.1. Redaction

Provenance must not leak secrets. You can display the source name, version, key reference, or "set" status while masking the value. Do not dump the entire environment or command line if it may contain credentials.

### 15.2. Effective configuration

The runtime can expose a resolved effective configuration for diagnostics. Protect access to this endpoint/file, redact secrets, and record the version/snapshot clearly. Effective config should not be used to store plaintext secrets long-term.

### 15.3. Config diff

During reload, diffing the old and new snapshots reveals which keys changed, which sources changed, and which subsystems need updating. Diffs should omit or redact secret values, showing fingerprints/versions where appropriate.

## 16. Startup snapshot and runtime reload

### 16.1. Startup snapshot

A process can read all sources once at startup, merge, validate, and create an immutable snapshot. Subsystems use the same snapshot so components never see mismatched combinations of values.

### 16.2. Reloading while running

Reloads can be triggered by:

- A file watcher or signal.
- An admin/API request.
- A remote config update.
- A secret rotation event.
- A scheduled refresh.

Not every key can be reloaded safely. Listen ports, memory layouts, or worker counts may require restarting/recreating subsystems; log levels can apply immediately.

### 16.3. Atomic configuration swap

A safe procedure:

1. Read all new sources into a temporary buffer/snapshot.
2. Parse and validate everything.
3. Check policies and dependencies.
4. Prepare new resources/subsystems if needed.
5. Switch pointers/references to the new snapshot synchronously.
6. Route new requests to the new snapshot.
7. Wait for old requests to finish with the old snapshot before reclaiming.

If validation fails, retain the old snapshot. Avoid applying half of a new configuration and leaving the process in a hybrid state.

### 16.4. Reloads may require rollback

If one subsystem fails to apply the new configuration after other subsystems have already switched, transaction-like orchestration or rollback is needed. You can prepare new resources beforehand and commit the switch once, or classify certain keys as restart-only.

## 17. Precedence and concurrency across multiple update sources

If a file watcher, remote config, and admin API all issue updates, the resolver needs to know which revision is newer and which source holds higher authority.

### 17.1. Priority is not timestamp

A higher-priority source may contain an older value and still win by policy. If the system wants "most recently updated value wins," that is a different rule requiring reliable versioning/ordering.

### 17.2. Do not rely solely on machine time for ordering

Clock skew can make timestamps from two sources incomparable. Use monotonic revisions, sequences, or control-plane-assigned versions when strict ordering is required.

### 17.3. Concurrent updates

If two updates modify the same key concurrently, use optimistic concurrency/version checks, locks, compare-and-swap, or control-plane transactions. Specify whether conflicting updates retry, reject, or merge.

## 18. Configuration drift across instances

Two instances with the same binary version can have different effective configurations due to:

- Different environment variables.
- Different mounted files or profiles.
- Different secret versions.
- Uneven remote config propagation.
- Different command-line or startup arguments.
- Reload succeeding on one instance while failing on another.

### 18.1. Comparing configurations safely

You can compare:

- Config schema/version.
- Effective non-secret values.
- Source provenance.
- Remote revisions.
- Secret versions/fingerprints without exposing secrets.
- Reload timestamps/revisions and apply statuses.

### 18.2. Drift is not always an error

A group of instances may be configured differently on purpose, such as canaries, regions, or tenants. Distinguish intended variations from unintended drift. Deployment/role labels help compare the right groups.

### 18.3. Reconciliation

A control plane can periodically compare desired configuration against observed configuration and drive instances toward the desired state. Reconciliation should avoid overwriting permitted local overrides and should report status when an instance fails to apply a config.

## 19. Security and configuration integrity

Configuration can govern network exposure, authentication, authorization, TLS, file paths, plugin loading, and resource limits. Thus, config is part of the security boundary.

Principles:

- Read configuration files only from trusted paths and owners.
- Check permissions and symlink/path behavior when required by the threat model.
- Do not let lower-priority sources override mandatory security policies.
- Redact secrets in logs, errors, and provenance.
- Authenticate remote config and control publish permissions.
- Audit who changed sensitive keys and which versions were applied.
- Validate URLs, paths, commands, plugins, and certificate references.
- Limit config size/nesting to prevent resource exhaustion.
- Have clear policies for unknown keys and deprecated keys.

### 19.1. Precedence does not replace authorization

If a user lacks permission to change a policy, placing the policy in a higher-precedence source alone is insufficient. Verify who is allowed to write to that source and whether the runtime verifies config integrity/signatures.

### 19.2. Configuration injection

If an untrusted source can set commands, paths, or module names, the runtime could be tricked into executing unintended code or accessing unauthorized resources. Use schema allowlists, validation, and capability restrictions.

## 20. Example: resolving configuration for a service

Suppose a service has the keys:

~~~text
server.port
server.host
database.pool_size
database.connect_timeout
logging.level
feature.new_checkout
~~~

Values come from defaults, base file, production file, environment, and CLI. The example policy sets precedence from lowest to highest:

~~~text
defaults < base file < production file < environment < command line
~~~

Inputs:

~~~text
defaults:
    server.port = 8080
    database.pool_size = 10
    logging.level = "info"

production file:
    server.port = 8443
    database.pool_size = 30
    feature.new_checkout = false

environment:
    SERVER_PORT = "9000"
    DATABASE_POOL_SIZE = "40"

command line:
    --logging-level=debug
~~~

Effective configuration:

~~~text
server.port = 9000                 # environment wins
server.host = default or base      # no higher source defines it
database.pool_size = 40            # environment wins
database.connect_timeout = default/base
logging.level = "debug"            # command line wins
feature.new_checkout = false       # production file supplies it
~~~

After resolution, the runtime must parse `SERVER_PORT` and `DATABASE_POOL_SIZE` from strings into integers, check ranges, and verify pool size does not exceed database/service quotas. If validation fails, do not start the service with partial values.

## 21. Example: allowlist and merge rules

Base file:

~~~text
allowed_origins:
    - https://app.example
    - https://admin.example
~~~

Production overlay:

~~~text
allowed_origins:
    - https://portal.example
~~~

If lists use replace, the result contains only `https://portal.example`. If using append, all three origins are permitted. With an allowlist, appending can accidentally broaden permissions; therefore, define semantics based on the key's meaning rather than choosing merge behavior out of implementation convenience.

A schema can specify that some lists replace and others perform a set union, or use explicit `add/remove` operations. What matters is that operators can predict the outcome.

## 22. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Environment variables always have the highest precedence." | Precedence is defined by the application/platform; command line or policy may be higher. |
| "The highest-priority source replaces the entire config." | It may only override defined keys; other keys come from lower sources. |
| "Precedence and merge are the same thing." | Precedence picks the value on conflict; merge combines maps/lists/objects. |
| "An absent key and an empty key are the same." | Absent and explicit empty have different semantics. |
| "False or 0 means unconfigured." | These can be valid override values; check key presence. |
| "Lists from overlays are always appended to the old list." | Lists may replace, append, union, or merge by ID depending on the schema. |
| "Defaults are mandatory limits." | Defaults can be overridden; hard constraints require separate validation/policy. |
| "A production profile automatically ensures security." | A profile is just a label/config; authorization and security policies must be checked independently. |
| "The command line is a safe place to pass secrets." | Arguments can appear in process inspection or history. |
| "A remote config outage must always stop the process." | Last-known-good or fail-closed can be used depending on key type. |
| "Editing a file means a running process uses the new values." | Reload/restart per contract is needed; a startup snapshot may still be held. |
| "Reloading one key at a time is always safe." | It can produce inconsistent config combinations; validate and swap snapshots atomically. |
| "Timestamps determine which config source is newer." | Priority, revision, and timestamp are distinct concepts. |
| "Dumping effective config helps debugging without risk." | Secrets and sensitive data must be redacted and access-controlled. |
| "Same binary means instances have the same config." | Environments, profiles, secret versions, and remote revisions can differ. |

## 23. How to think about configuration precedence

~~~text
          CONFIGURATION SOURCES
      DEFAULT / FILE / ENV / CLI
       REMOTE / SECRET / RUNTIME
                  |
          SOURCE PRECEDENCE
                  |
           PER-KEY RESOLUTION
                  |
          MERGE BY DATA TYPE
         SCALAR / MAP / LIST
                  |
           PARSE + VALIDATE
                  |
       EFFECTIVE CONFIG SNAPSHOT
                  |
        START / RELOAD ATOMICALLY
                  |
        PROVENANCE / AUDIT / DRIFT
~~~

Precedence determines which source wins when multiple sources set the same key; merging determines how non-conflicting parts or nested structures combine. After resolution, the runtime must still parse, validate constraints, and produce a consistent snapshot before subsystems use it.

When designing configuration, define **which sources are allowed to supply keys, which sources hold override authority, how empty/null/unset differ, how maps and lists merge, where secrets are resolved from, whether configs reload, and how to trace the source of effective values**. Clear precedence, post-merge validation, and controlled provenance enable predictable instance operation in general software runtimes, independently of any specific programming language.
