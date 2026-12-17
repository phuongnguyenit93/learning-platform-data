# Dependencies on Bundled Data, Configuration Files, and External Services

A program can compile and package cleanly yet still fail when deployed. It may lack required data files, read the wrong configuration file, fail to locate certificates, or fail to connect to databases and external services. These resources are not necessarily source code or libraries bound by a linker, yet they remain **runtime dependencies**: the program requires them during startup or execution.

This lesson belongs to the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**. Within this module, runtime denotes the runtime of programs and software in general, not belonging to any single programming language. This lesson focuses on three common dependency categories: bundled data/resources, configuration controlling behavior, and external services. We will examine how the runtime locates and loads them, manages versions and lifecycles, handles absence or unavailability, and tests deployment packages to ensure operational readiness.

After this lesson, you will be able to:

- Distinguish build-time, link-time, and runtime dependencies.
- Identify data, resources, configuration, and services as operational dependencies.
- Explain how programs locate files using working directory, application directory, resource bundles, or mounts.
- Design configuration with clear schemas, defaults, precedence, and validation.
- Manage secrets, certificates, locales, timezones, and reference data.
- Describe dependency graphs and initialization/shutdown ordering.
- Handle timeouts, retries, circuit breakers, caches, and graceful degradation.
- Distinguish a started process from dependencies ready to serve.
- Test deployment packages in clean environments and observe dependencies at runtime.

## 1. What is a runtime dependency?

A **runtime dependency** is a resource or service that a program must access during startup or execution to deliver its designed behavior. It may reside inside the installation package, on the host machine, in a mounted volume, or on another system over a network.

Examples:

- Template files, schemas, dictionaries, models, images, fonts, or lookup datasets.
- Configuration files, environment variables, certificates, and secrets.
- Databases, message brokers, object storage, DNS, or identity providers.
- Licensing services, routing services, or partner APIs.
- Temporary directories, log directories, sockets, or devices requiring access permissions.

A dependency can be required or optional, local or remote, static or dynamic during execution. What matters is specifying the exact conditions each dependency requires rather than merely listing names.

### 1.1. Distinguishing dependencies across phases

| Phase | Typical dependencies | Question |
|---|---|---|
| Build time | Compiler, SDK, build tool, package sources, code generators | Can the artifact be built? |
| Link/load time | Shared libraries, runtime libraries, symbols, loader | Can the binary be loaded and linked? |
| Runtime | Data files, configs, secrets, databases, network services, writable directories | Can the program perform its work? |

Phases are related yet non-interchangeable. A binary can load successfully even when the database is unavailable. An application may connect to the database yet still fail because a bundled schema file is missing.

### 1.2. A dependency is an operational contract

Each dependency should be described by attributes such as:

- Name and purpose.
- Required vs. optional.
- Lookup mechanism or access address.
- Compatible version/protocol/schema.
- Required access permissions.
- Timing requirement: startup vs. specific operation.
- Timeouts and resource limits.
- Failure handling behavior.
- Health-checking and observability mechanisms.

Without this information, deployments often rely on implicit assumptions from the developer's machine.

## 2. Three dependency categories in this lesson

| Category | Examples | How the program uses it |
|---|---|---|
| **Bundled data and resources** | Templates, schemas, static assets, models, migrations, dictionaries | Read, parse, look up, or load into memory |
| **Configuration files and environment info** | YAML/JSON/TOML, environment variables, certificates, secrets | Select behavior, endpoints, limits, and permissions |
| **External services** | Databases, caches, brokers, HTTP APIs, identity providers | Send requests, fetch data, authenticate, or coordinate work |

A dependency can belong to multiple categories. For example, a certificate is a resource file yet also security configuration; a schema can be bundled with the application or fetched from a remote registry.

~~~mermaid
flowchart TD
    A["Program / Runtime"] --> B["Data and resources"]
    A --> C["Configuration and secrets"]
    A --> D["External services"]
    B --> E["Read / parse / cache"]
    C --> F["Load / validate / resolve"]
    D --> G["Connect / authenticate / request"]
    E --> H["Application operation"]
    F --> H
    G --> H
~~~

## 3. Bundled data and resources

Applications often need non-executable data. Such files may include:

- Email, report, or document templates.
- Validation schemas, migration scripts, and metadata.
- Localization files, dictionaries, and locale data.
- Fonts, icons, images, audio, and static UI assets.
- Models, lookup tables, rule sets, or reference datasets.
- Certificate authority bundles or trust stores distributed with the application.

### 3.1. Resources can be consumed in multiple ways

- Read directly from the filesystem on demand.
- Loaded once at startup and retained in memory.
- Lazily loaded on first use.
- Read in blocks/streams due to large size.
- Decompressed or converted into an internal representation.
- Version-loaded so data can update without changing code.

The right strategy depends on size, access frequency, mutability, and consistency requirements.

### 3.2. Code and data have different lifecycles

Program code is typically released by build version. Bundled data may:

- Update independently.
- Carry its own schema version.
- Be replaced without rebuilding the binary.
- Be fetched from external sources.
- Have a longer or shorter lifespan than the application release.

Thus, the application must verify compatibility between code and data rather than assuming a data file matches simply because it exists.

## 4. Locating resources and path resolution

A common deployment bug occurs when an application searches for resources relative to the current working directory. The working directory can differ when launched from a terminal, service manager, scheduler, container, or shortcut.

### 4.1. Location resolution sources

A program can locate resources via:

- Configured absolute paths.
- Installation/application directory.
- Internal resource bundles or packages.
- Mounted directories inside a container.
- Per-user or system-wide data directories.
- Remote resource URIs or endpoints.

Avoid relying on the current working directory unless doing so is an explicit part of the application's execution contract.

### 4.2. Relative paths can produce surprises

~~~text
open("config/settings.yaml")
~~~

This path is typically resolved relative to the process's working directory according to platform/API rules. It does not automatically mean next to the executable or next to source files.

A clearer design resolves the base directory first, then constructs resource paths from that base:

~~~text
application_dir = locate_application_directory()
config_path = join(application_dir, "config", "settings.yaml")
settings = load_config(config_path)
~~~

Function names here are pseudocode; how the application directory is located depends on the OS, runtime, and packaging.

### 4.3. Path traversal and symlinks

If paths originate from external input or configuration, check:

- Can the path escape the permitted directory?
- Does it contain `..` segments or special characters?
- Do symlinks point outside the intended boundary?
- Is there a race between validation and opening the file?
- Does the process hold appropriate read/write permissions?

Concatenating path strings and checking prefixes may be unsafe on some filesystems. Use platform-appropriate file-opening APIs and permission controls.

## 5. Packaging and distributing resources

Resources can be delivered in several ways:

| Packaging approach | Advantages | Trade-offs |
|---|---|---|
| Loose files next to app | Easy to replace and inspect | Must preserve directory structure |
| Separate data directory | Separates code from writable data | Requires path and permission setup |
| Embedded resource in binary | Simple single-artifact deployment | Hard to update independently; larger binary |
| Archive/package | Fewer files and supports compression | Needs loader and update rules |
| External volume/mount | Data decoupled from app image | Depends on mounts, permissions, and lifecycle |
| Remote resource service | Centralized updates | Adds network dependency, caching, and failure modes |

### 5.1. Distinguish immutable resources from writable data

Do not write runtime state into the installation directory if that directory is treated as immutable or non-writable by the process. Separate:

- Read-only resources distributed with the application.
- Configuration managed by administrators or deployments.
- User data or business data.
- Regenerable caches.
- Temporary files and logs.

This separation allows upgrading the application without accidentally overwriting user data or losing state.

### 5.2. Integrity verification

For critical resources, check:

- Does the file exist and is it readable?
- Is its size within bounds?
- Does its checksum/hash match the manifest?
- Are its signature or distribution source trusted?
- Are version and schema compatible?

Checksums detect unexpected content changes; digital signatures or source authentication verify origin. They solve different problems.

## 6. Configuration files controlling runtime behavior

Configuration enables the same artifact to run across different environments or policies without modifying source code.

Configuration examples:

- Database or service endpoints.
- Timeouts, retry limits, and concurrency limits.
- Resource paths and data directories.
- Log levels and telemetry exporters.
- Feature flags.
- Locale, timezone, and display formats.
- TLS modes, certificate references, and authentication modes.
- Cache sizes, retention, and quotas.

### 6.1. Configuration differs from business data

Configuration generally describes how the program should operate in an environment. Business data is the content the program processes. A single file could hold both, yet mixing them complicates access control, updates, and validation.

### 6.2. Defaults and explicit configuration

Defaults help a program run when optional settings are omitted. However, defaults must never mask a missing required setting such as a production database endpoint or authentication secret.

Classify settings as:

- Required: if missing, startup or operation must fail clearly.
- Optional with default: carries a safe default value.
- Optional disabled: feature remains inactive unless configured.
- Derived: computed from other settings or the environment.

### 6.3. Example of structured configuration

~~~yaml
service:
  name: report-api
  environment: production

resources:
  template_directory: /opt/report-api/templates
  schema_version: 3

dependencies:
  database:
    endpoint: db.internal.example
    connect_timeout_ms: 2000
    operation_timeout_ms: 5000

  object_store:
    endpoint: https://objects.internal.example
    required: true

limits:
  max_in_flight: 120
  cache_entries: 2000
~~~

This configuration is illustrative. Actual endpoints, paths, timeouts, and limits must fit the environment and dependency contracts.

## 7. Configuration sources and precedence

Configuration may originate from multiple sources:

- Built-in application defaults.
- Packaged configuration files.
- Environment-specific configuration files.
- Environment variables.
- Command-line arguments.
- Secret/configuration managers.
- Control planes or remote configuration services.

When multiple sources set the same key, the system must define clear precedence rules.

### 7.1. Precedence example

~~~text
built-in defaults
    < packaged config
    < environment-specific config
    < environment variables
    < command-line override
~~~

This is only an example policy. Actual precedence must be documented and consistent across environments.

### 7.2. Avoid silent configuration overrides

When multiple sources provide the same key, the application should be able to:

- Report which source won without exposing secrets.
- Detect unrecognized keys.
- Fail on conflicting sources where overrides are disallowed.
- Record the version/hash of loaded configuration.
- Distinguish default values from explicitly configured values.

### 7.3. Environment variables are not a secret manager

Environment variables are convenient for passing startup configuration, yet can leak via process inspection, dumps, logs, or operational tooling depending on the platform. Highly sensitive secrets should be retrieved via dedicated secret-management mechanisms with scoped permissions and lifecycles.

## 8. Parsing, validating, and applying configuration

Being able to read a file does not mean the configuration is valid. Configuration loading typically involves:

1. Locate configuration sources.
2. Read bytes and decode character encoding.
3. Parse syntax.
4. Map into a schema-defined structure.
5. Validate types, required fields, and values.
6. Validate cross-field relationships.
7. Resolve secrets/references.
8. Construct an immutable runtime configuration or snapshot.
9. Initialize consuming components.

### 8.1. Syntactic and semantic validation

Examples:

- Syntax: YAML file parses cleanly.
- Type: timeout is an integer.
- Range: timeout is greater than 0 and within upper bounds.
- Relationship: min pool size does not exceed max pool size.
- Environment semantics: production must not point to localhost unless explicitly permitted.
- Accessibility: certificate file exists and is readable by the process.

### 8.2. Fail fast on invalid required configuration

If an application starts with an empty endpoint or unsupported schema version, it may run briefly before failing on the first request. For essential settings, early detection and specific error reporting simplify operations.

Conversely, an optional dependency may be marked unavailable, affecting only features relying on it. Policies must reflect necessity.

### 8.3. Unknown keys and schema evolution

An application may reject unknown keys to catch typos, or ignore extension keys to support multiple versions. Whichever policy you choose, specify it explicitly and avoid silently dropping critical keys.

## 9. Secrets, certificates, and service identity

Secrets are sensitive configuration items such as passwords, API keys, tokens, private keys, or credentials. They carry distinct lifecycles and security requirements compared to ordinary configuration.

### 9.1. Management principles

- Avoid hardcoding secrets in source code or images whenever possible.
- Never commit secrets to repositories.
- Restrict read permissions by service identity.
- Never write secrets to logs or error messages.
- Support rotation and revocation.
- Define when secrets are loaded and refreshed.
- Limit how long secrets reside in memory where appropriate.

### 9.2. Certificates and trust

When establishing TLS connections, a program may depend on:

- The service's own certificate.
- Its corresponding private key.
- A CA/trust bundle.
- Matching hostname/SAN.
- Validity window and chain validation.
- A sufficiently accurate system clock to check validity periods.

The mere presence of a certificate file does not guarantee TLS succeeds; chain, hostname, expiry, and trust policies must all be valid.

### 9.3. Rotation while the program is running

If secrets/certificates rotate, determine:

- Does the process read new versions automatically or require a reload?
- Do existing connections continue using old credentials until closed?
- Is there an overlap window where both old and new credentials are valid?
- If reload fails, does the service retain the old snapshot or stop?
- Who verifies that rotation took effect?

Never assume replacing a file on disk automatically updates all connections or in-memory objects.

## 10. External services as runtime dependencies

An external service is a component invoked over a network or IPC. Examples:

- Databases and search engines.
- Caches.
- Message brokers or event streaming platforms.
- Object/file storage.
- Identity providers.
- Partner APIs.
- DNS, time services, or license servers.

### 10.1. Dependency graph

An application can depend directly and transitively on multiple services:

~~~mermaid
flowchart TD
    A["Report API"] --> B["Configuration service"]
    A --> C["Database"]
    A --> D["Object storage"]
    C --> E["DNS"]
    D --> E
    A --> F["Identity provider"]
    F --> G["Certificate / trust configuration"]
~~~

A dependency graph identifies failure domains. If DNS fails, multiple services appear broken simultaneously even though the database and object storage themselves are healthy.

### 10.2. Transitive dependencies

An application might not call DNS, an identity provider, or storage directly in business code, yet client libraries or intermediate services require them. These are runtime transitive dependencies.

When troubleshooting, trace indirect dependency paths as well. Package lists in build manifests do not capture all runtime services an application depends on.

### 10.3. Hard dependencies and soft dependencies

- **Hard dependency:** if missing or unavailable, a core capability cannot function.
- **Soft dependency:** affects only optional features or can be replaced by a fallback.

For example, a transactional database may be a hard dependency of an order-creation API; a recommendation service may be a soft dependency if the application still renders core content when recommendations are unavailable.

## 11. Startup, readiness, and dependency lifecycles

Starting a process does not mean all dependencies are ready. A server might open a listening port before its database pool is created or before resource indexes are loaded.

### 11.1. Initialization order

A typical sequence:

1. Read configuration and resolve secrets.
2. Verify required resources.
3. Initialize logging/telemetry.
4. Connect to core dependencies.
5. Create pools, caches, or workers.
6. Load required data/schemas.
7. Mark service ready.
8. Begin accepting traffic.

Actual order depends on the dependency graph. Independent components can initialize in parallel.

### 11.2. Startup checks and readiness checks

- **Startup check:** confirms the process finished required initialization steps.
- **Readiness check:** confirms the instance can currently serve defined traffic types.
- **Liveness check:** confirms the process is alive and not wedged according to check criteria.

A service can be live yet unready because the database is not yet connected. Do not use liveness checks to repeatedly restart a service over a transient network dependency outage when restarting will not fix it.

### 11.3. Dependency readiness is not necessarily permanent

A database can be ready at startup and disconnect later. Readiness should reflect current serving ability per policy, while operations must handle dependency failures throughout the lifecycle.

### 11.4. Shutdown in reverse order

When stopping the application:

1. Stop accepting new requests.
2. Await or cancel in-flight operations up to a deadline.
3. Stop consumers and workers.
4. Flush required data.
5. Close connection pools and clients.
6. Release resources/caches.
7. Terminate the process.

Dependencies are typically closed in reverse order of initialization so consumers never access already-closed providers.

## 12. Timeouts, retries, and circuit breakers

Remote dependencies can slow down, disconnect, or return errors. Applications must bound wait times and define reactions.

### 12.1. Timeouts

Distinguish:

- DNS lookup timeout.
- Connect timeout.
- TLS handshake timeout.
- Request/operation timeout.
- Read/write timeout.
- Overall business request deadline.

If each layer sets independent timeouts without propagating deadlines, total elapsed time can far exceed user expectations.

### 12.2. Controlled retries

Retries are appropriate only for likely transient errors and operations safe to repeat. Require:

- Maximum attempt limits.
- Exponential backoff.
- Jitter to prevent synchronized client retries.
- Retry budgets or overall deadlines.
- Classification of transient vs. permanent errors.
- Idempotency keys or duplicate side-effect protection.

Never retry validation errors or permission errors as if they will resolve on their own.

### 12.3. Circuit breakers

A circuit breaker tracks dependency errors and halts requests temporarily when failures persist. After a cooldown period, a few probe requests are permitted to test whether the dependency has recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Errors exceed threshold
    Open --> HalfOpen: Cooldown expires
    HalfOpen --> Closed: Probe request succeeds
    HalfOpen --> Open: Probe request keeps failing
~~~

Circuit breakers avoid hammering an unhealthy dependency and protect caller resources. They do not fix the dependency and require tuned thresholds, measurement windows, and half-open policies.

## 13. Caching and stale data

Caching can reduce reliance on external services during normal operation or temporary outages. However, caching introduces freshness and consistency trade-offs.

### 13.1. Cache-aside

The application checks the cache first, fetches from the dependency on a miss, and populates the cache. When the dependency fails and cached data exists, the application may:

- Return stale data within permitted bounds.
- Reject the request if freshness is strictly required.
- Return a degraded result tagged with status.

### 13.2. Stale data requires explicit policies

Not all data may safely be stale. Exchange rates, access permissions, inventory counts, and recommendations have vastly different freshness demands. Define:

- TTL.
- Version/ETag.
- Invalidation rules.
- Maximum stale age.
- Behavior on cache miss.
- Behavior when cached data is schema-incompatible.

### 13.3. A cache is not a backup

Caches are typically evictable or ephemeral. Never use a cache as the sole store for critical data lacking a durability contract.

## 14. Graceful degradation and fallbacks

When an optional dependency fails, an application can keep delivering the rest of its functionality. This is **graceful degradation**.

Examples:

- Recommendation service fails: display products without recommendations.
- Avatar service fails: serve a default image.
- Cache fails: read from the primary source with bounded concurrency.
- Analytics broker fails: buffer events in a durable local queue if architecture allows, or drop per policy.

### 14.1. Fallbacks must preserve semantics

Fallbacks must not silently return wrong data or pretend an operation succeeded when side effects did not occur. Distinguish:

- Full success.
- Partial success.
- Stale/degraded data.
- Disabled feature.
- Complete failure.

### 14.2. Avoid retry storms and fallback storms

If many instances detect a failing dependency simultaneously and retry or switch to a fallback source, the fallback source can be overwhelmed. Enforce concurrency limits, jitter, admission control, and monitor load on both primary and fallback paths.

### 14.3. Fallbacks are dependencies too

Fallback data sources, caches, or local snapshots must be checked for version, freshness, permissions, and capacity. Never treat a fallback as free or always available.

## 15. Observing and managing dependencies

A dependency should be observable from both caller and provider perspectives.

### 15.1. Useful metrics

| Metric | Meaning |
|---|---|
| Availability/success rate | Ratio of successful operations |
| Latency percentiles | Response times p50/p95/p99 |
| Timeout rate | Ratio of operations exceeding deadlines |
| Retry count | Retries per operation |
| Circuit state | Closed/open/half-open state |
| Connection pool usage | Active, idle, and waiting connections |
| Queue depth | Requests queued for processing |
| Cache hit/stale rate | Cache utilization and stale serves |
| Dependency version | Protocol/schema/server version in use |
| Startup/readiness duration | Time for instance to become ready |

### 15.2. Structured logs and traces

Logs/traces should capture:

- Dependency name and operation.
- Request/trace ID.
- Endpoint alias or resource category.
- Attempt number and timeout/deadline.
- Error category and status code.
- Duration and outcome.
- Client/config/schema version when relevant.

Never log credentials, tokens, or sensitive payloads. For network errors, avoid logging URLs containing userinfo or secrets in query strings.

### 15.3. Dependency inventory

A useful inventory records:

- Direct and transitive dependencies.
- Owning team/contact.
- Criticality level.
- Endpoints/namespaces per environment.
- Authentication and certificate requirements.
- Protocol/schema versions.
- Timeout, retry, and fallback policies.
- Dashboards/alerts/runbooks.

Keep the inventory updated alongside architectural and deployment changes.

## 16. Testing dependencies and deployment packages

Testing only on a developer workstation misses defects because workstations already contain local files, environment variables, credentials, and running services.

### 16.1. Testing packages in a clean environment

An essential test installs the artifact into a clean environment:

- No source tree present.
- Does not rely on the repository working directory.
- Only packaged or contracted mounted resources exist.
- Configuration supplied as in production.
- File and network permissions restricted like production.

This catches missing packaged resources or path lookups tied to developer machines.

### 16.2. Testing configuration

- Missing file or syntax errors.
- Missing required keys.
- Out-of-range values.
- Unrecognized keys.
- Expired or unreadable secrets.
- Precedence between files and environment variables.
- Configuration reloads on change.

### 16.3. Testing external dependencies

- Dependency unavailable at startup.
- Connection loss after service is ready.
- High latency and timeouts.
- Invalid or expired credentials.
- Incompatible schema/protocol version.
- Malformed or incomplete responses.
- Recovery once the dependency comes back online.
- Retries and circuit breakers do not amplify overload.

### 16.4. Contract tests and test doubles

Mocks/fakes verify caller logic yet do not prove compatibility with real services. Combine:

- Unit tests with fakes for logic branches.
- Contract tests for request/response schemas and error semantics.
- Integration tests against real dependencies or compatible environments.
- Failure injection to exercise timeouts, disconnects, and partial failures.

## 17. End-to-end example: deploying a reporting service

A reporting service needs templates, configuration, a database, and object storage.

### 17.1. Dependency inventory

| Dependency | Type | Required? | Conditions |
|---|---|---|---|
| Report templates | Bundled resource | Yes | Right version, readable |
| Database | External service | Yes | Valid credentials, compatible schema |
| Object storage | External service | Yes for export feature | Endpoint and write permissions |
| Default logo | Bundled resource | No | Placeholder usable |
| Recommendation API | External service | No | Recommendations can be omitted |
| Runtime config | Configuration | Yes | Parses and validates cleanly |

### 17.2. Startup flow

~~~mermaid
flowchart TD
    A["Process starts"] --> B["Load and validate config"]
    B --> C["Resolve secrets and certificates"]
    C --> D["Verify required templates"]
    D --> E["Connect database"]
    E --> F["Check schema compatibility"]
    F --> G["Initialize object storage client"]
    G --> H["Mark service ready"]
    H --> I["Accept requests"]
    I --> J["Recommendation API optional"]
~~~

If the recommendation API fails, the service can still mark itself ready provided core functionality does not depend on it. If the database or required templates fail, the service must not accept requests relying on those resources.

### 17.3. Runtime failure

If object storage disconnects after startup:

1. The client applies timeouts to write operations.
2. Retries occur only within deadlines and idempotency policies.
3. The circuit breaker opens if errors exceed thresholds.
4. The API returns an error or appropriate degraded status.
5. Metrics/traces record the affected dependency and operation.
6. When storage recovers, half-open probes confirm health before closing the circuit.

Never report "report exported" if the file was not durably persisted or acknowledged under the storage contract.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “If the binary runs, all dependencies are satisfied.” | Successful loading does not prove resources, configs, or external services are ready. |
| “Relative files always sit next to the executable.” | They are typically resolved against the working directory or specific API rules. |
| “All resources belong next to the binary.” | Immutable resources, writable data, configs, and caches have different lifecycles/permissions. |
| “A parseable config file is valid.” | Check schemas, value ranges, cross-field rules, and accessibility. |
| “Environment variables are completely secure for secrets.” | They can leak via process inspection, dumps, or logs depending on the environment. |
| “Once the process opens a port, the service is ready.” | Core dependencies and required data may still be unready. |
| “Health checks only need to ping the database.” | Readiness must reflect serving capabilities; liveness should not trigger restart loops over transient dependency issues. |
| “More retries always improve success rates.” | Unbounded retries amplify load and worsen dependency outages. |
| “Circuit breakers repair failing dependencies.” | They merely throttle requests and allow controlled probes. |
| “Caches can always replace the primary source.” | Caches may be stale, lose data, or lack durability guarantees. |
| “Fallbacks are always better than returning errors.” | Semantically invalid fallbacks can return stale data or report false success. |
| “Mock tests prove production integration.” | Contract/integration tests and compatible deployment environments are still required. |
| “Editing a config file updates running processes automatically.” | The runtime may hold a snapshot; reloads require explicit semantics and lifecycles. |

## 19. Key takeaways and application

When preparing to run a program in a new environment, verify:

1. **Resources:** Which data/files must accompany it? How are they packaged, mounted, or fetched?
2. **Paths:** How are base directory and working directory resolved? Are read/write permissions correct?
3. **Configuration:** Which source wins precedence? Are required keys, defaults, and validation explicit?
4. **Secrets:** How are credentials/certificates provisioned, rotated, and protected?
5. **External services:** Which direct/transitive dependencies are required? Which protocol/schema versions are supported?
6. **Lifecycle:** Do startup, readiness, reload, and shutdown follow the dependency graph?
7. **Failure policy:** Are timeouts, retries, circuit breakers, caches, and fallbacks clearly bounded?
8. **Observability:** Do logs, metrics, and traces identify which dependency failed, in which operation, and on which attempt?
9. **Verification:** Has the artifact run in a clean environment with production-like config, permissions, and dependencies?

**Bundled data** provides the content and resources a program processes. **Configuration files** govern how the program behaves in an environment. **External services** supply capabilities or data across process/network boundaries. All three can cause a program to fail after the binary starts, so they must be modeled as dependencies with versions, permissions, lifecycles, timeouts, and recovery policies.

In **RUNTIME_FUNDAMENTALS**, runtime does more than execute loaded code. It must locate the right resources, load valid configuration, establish connections, and manage dependency failures throughout the process lifecycle. Defining these contracts clearly enables reproducible deployments, proper startup checks, and safe operation when external components fail—independently of any programming language.
