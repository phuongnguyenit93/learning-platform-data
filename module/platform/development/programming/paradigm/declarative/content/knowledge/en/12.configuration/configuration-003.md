# Configuration Keys, Value Types, Scope, and Semantics

A configuration file often looks like a collection of key-value pairs. However, for a system to interpret configuration properly, key names and values alone are not enough. We must also know which namespace a key belongs to, what type its value has, in what scope the configuration applies, how default values are selected, and how each option alters system behavior.

In declarative programming, configuration is a form of specification: the operator describes the desired state or policy, while the program reads, validates, and interprets that specification. A key like `server.port` may control the listening port; `database.pool.max-size` limits resources; `logging.level` determines the logging level. If a key is misspelled, a value has the wrong type, or the scope is misunderstood, the system may fail to start, behave unexpectedly, or produce hard-to-detect side effects.

This lesson focuses on four aspects that must be designed together: **configuration keys**, **value types**, **application scope**, and **configuration semantics**. Examples use YAML and Java for illustration, but the principles also apply to JSON, TOML, environment variables, command-line arguments, DSLs, and desired-state systems.

## 1. Configuration Is a Data Contract

Suppose a web service requires the following information:

```yaml
server:
  host: 0.0.0.0
  port: 8080
  request-timeout: 5s

database:
  url: jdbc:postgresql://db.internal:5432/app
  pool:
    min-size: 2
    max-size: 12

logging:
  level: INFO
```

This configuration snippet describes several choices the program needs to operate. It forms a contract between the configuration provider and the consuming component:

- The provider must use the exact key names and supply values of accepted types.
- The consumer must know which keys are supported, which keys are required, and which default values apply.
- The system must define the scope in which the configuration takes effect and when configuration is read or updated.
- Every key must have clear enough semantics that operators can predict its impact.

Therefore, configuration should be treated like a data API with a schema and versioning. Changing key names, value types, defaults, or interpretation can break compatibility just like changing a software API.

## 2. Configuration Keys: Identification and Namespace Organization

A key identifies a configuration option. A good key should be stable, readable, unambiguous, and reflect the subject it controls.

### 2.1. Simple keys and hierarchical keys

Simple keys:

```yaml
port: 8080
timeout: 5
```

These two keys are overly generic if a single application has multiple ports and timeouts. Hierarchical keys provide context:

```yaml
server:
  port: 8080
  request-timeout: 5s

database:
  connection-timeout: 2s
```

In a system, key paths can be represented as `server.port`, `server.request-timeout`, and `database.connection-timeout`. Namespaces prevent naming collisions and clarify which component owns each key.

### 2.2. Naming conventions

A set of conventions should define:

- Whether keys are lowercase or case-sensitive.
- Whether dots, hyphens, or underscores separate hierarchy levels or words.
- Whether key names use nouns, verbs, or descriptive property phrases.
- Whether units belong in the key name or in the value format.
- How long legacy names remain compatible after renaming.

For example, choosing `request-timeout` and requiring unit-suffixed values such as `5s` is clearer than `timeout: 5`, because readers do not have to guess whether 5 means milliseconds, seconds, or minutes.

Avoid creating near-synonymous keys like `timeout`, `request-timeout`, and `read-timeout` without explaining their relationship. If multiple timeout layers exist, define where each applies and their precedence order.

### 2.3. Unknown keys and typos

A typo such as `server.prt` can be silently ignored if the program allows unknown keys. This is dangerous because operators believe they configured a new port while the application continues using the default.

For application-controlled configuration, consider rejecting unrecognized keys or at least emitting a clear warning. Some systems intentionally support extensibility via plugins or custom namespaces; in that case, define which key regions are extensible and which component is responsible for validating them.

## 3. Value Types: Don't Let Everything Become a String

Value types define how parsers read data, how programs validate it, and how values are used. A configuration schema typically includes the following types:

| Type | Example | Semantics to define |
|---|---|---|
| String | `host: "api.internal"` | Character sequence, encoding, and normalization rules |
| Integer | `port: 8080` | Valid integer domain and bounds |
| Decimal | `ratio: 0.75` | Precision and rounding rules |
| Boolean | `enabled: true` | Accepts only `true`/`false` or additional aliases |
| Duration | `timeout: 5s` | Units, precision, and invalid values |
| Timestamp | `expires-at: "2026-12-31T23:59:59Z"` | Time zone and timestamp format |
| Enum | `level: INFO` | Allowed value set and case sensitivity |
| List | `allowed-origins: ["a", "b"]` | Ordering, duplicates, and merge behavior |
| Map/Object | `pool: {min-size: 2, max-size: 12}` | Sub-schema and required fields |

### 3.1. Strings and numbers

Do not store numbers as strings if the program needs to perform arithmetic or numeric comparisons:

```yaml
port: 8080       # integer
max-retries: 3   # integer
service-name: "8080" # string, different type from port
```

Some parsers may coerce strings to numbers in certain contexts, but you should not rely on implicit conversion. The schema must define explicit types and report errors when a value does not match.

### 3.2. Booleans and ambiguous values

Use explicit boolean values:

```yaml
feature-enabled: true
maintenance-mode: false
```

Words like `yes`, `no`, `on`, and `off` may be interpreted differently across YAML versions or parsers. Using `true` and `false` makes configuration more portable and less dialect-dependent.

### 3.3. Durations and units

An integer `5000` does not indicate whether it is milliseconds or seconds. You can choose a fixed unit in the schema or use a suffixed format:

```yaml
connect-timeout: 5000ms
request-timeout: 5s
cache-ttl: 15m
```

The schema must specify supported units, rounding, and limits. For instance, does `0s` mean disable timeout, immediate timeout, or use default? There is no universal convention; the meaning must be defined per key.

### 3.4. Enums instead of free-form strings

If only a fixed set of choices is valid, use an enum:

```yaml
logging:
  level: INFO
```

Allowed values might be `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`. A value like `VERBOSE` outside the allowed set should be flagged as an error or handled according to the published compatibility policy.

## 4. Distinguishing Missing Keys, Null, Empty, and Default Values

These four states are frequently conflated, yet they can carry distinct meanings:

| State | YAML example | Semantic question |
|---|---|---|
| Missing key | `proxy` omitted | Should a default be used? |
| Null | `proxy: null` | Does it mean delete, unconfigured, or invalid? |
| Empty value | `proxy: ""` or `allowed: []` | Does it mean empty string/list or fall back to default? |
| Explicit default value | `retries: 3` | Did the operator explicitly choose 3? |

For example, with `allowed-origins`:

- Missing key may use the default list.
- `allowed-origins: []` may mean allow no origins.
- `allowed-origins: null` may be rejected or defined as unconfigured.

If the program treats all three cases identically, operators cannot express the required policy. The schema and documentation must state the exact behavior.

A useful rule is avoiding `null` as a delete or inherit signal without an explicit contract. For hierarchical configuration, a dedicated sentinel such as `inherit`, `unset`, or an explicit delete operation may be preferable to relying on how a parser happens to treat `null`.

## 5. Configuration Scope: Who and Where Does It Apply To?

Scope defines which part of the system a value takes effect on. A key can apply at multiple levels:

- **Global / system-wide:** affects the entire process or service cluster.
- **Environment:** configuration specific to `development`, `staging`, or `production`.
- **Tenant / organization:** each customer or organization has its own settings.
- **Resource:** configuration for a specific service, job, worker, topic, or object.
- **Request / session:** temporary options for a single request or session, if the architecture allows.

Example:

```yaml
global:
  logging:
    level: INFO

environments:
  production:
    logging:
      level: WARN

tenants:
  tenant-a:
    report-format: csv
```

In this example, the default log level applies system-wide, production overrides the log level, and tenant A has its own report format. This is an illustrative model; each application must clearly define its structure and effective configuration resolution algorithm.

### 5.1. Do narrower scopes override broader scopes?

A common rule is that more specific configuration overrides more general configuration:

\[
\text{global} \rightarrow \text{environment} \rightarrow \text{tenant} \rightarrow \text{resource}
\]

However, this is not an automatic rule of every format. The system must define precedence order and combination rules. For instance, resource config may override a tenant's `timeout`, while being forbidden from overriding a global security policy.

Some properties cannot be overridden at lower scopes, such as maximum connection caps or encryption requirements. Thus, scope and override permission are two separate attributes of a key.

### 5.2. Data scope differs from configuration permission scope

Tenant A may own its report format setting without necessarily being allowed to change database connection strings or authentication policies. Define clearly:

- Who may read the key?
- Who may modify the key?
- Which scopes are permitted to override it?
- Which values are secrets or sensitive?
- Do changes require approval or auditing?

Placing configuration under a `tenant-a` namespace should not be assumed sufficient for access control. Permissions must be enforced at the storage layer and configuration update API.

## 6. Precedence Order Across Multiple Configuration Sources

An application may receive configuration from multiple sources:

1. Built-in defaults in the program.
2. Default configuration file.
3. Environment-specific file.
4. Environment variables.
5. Command-line arguments.
6. Remote configuration source or centralized config store.

For example, `server.port` might be `8080` in the default file, `8081` in the staging file, and `9000` in a container environment variable. The effective value depends on the precedence order defined by the application.

A simple rule might be "the higher-priority source overrides the lower-priority source":

\[
V_{effective}(k) = \operatorname{highestPriorityValue}(k)
\]

Still, additional rules must be defined:

- Which source is read first and which has higher priority?
- Does a missing value preserve the previous value or delete it?
- Does `null` override an older value?
- Are maps merged recursively or replaced wholesale?
- Are lists replaced, appended, or merged by key?
- How are conflicts handled between two sources of equal priority?

### 6.1. Map and list merge example

Default source:

```yaml
server:
  port: 8080
  compression: true

features:
  - search
  - export
```

Production source:

```yaml
server:
  port: 8443

features:
  - search
  - audit
```

If maps merge by child key, the result can be `server.port = 8443` and `server.compression = true`. However, the `features` list could either be completely replaced as `[search, audit]`, or appended into `[search, export, search, audit]` if the system chooses append. Those two outcomes differ significantly.

Thus, no single merge strategy fits all types. Specify behavior explicitly by data type or per key. For security policies, append versus replace can create major differences in granted permissions; never rely on implicit merge behavior.

## 7. Configuration Semantics: Each Key Must Describe Its Impact

Data types describe how a value is represented; semantics describe what the program does with that value.

Example:

```yaml
cache:
  enabled: true
  ttl: 10m
  max-entries: 5000
```

A schema can verify that `enabled` is a Boolean, `ttl` is a Duration, and `max-entries` is a positive integer. Yet operators still need to know:

- Does `enabled: false` disable the cache completely or only stop writing new entries?
- Is `ttl` measured from write time or last access time?
- Is `max-entries` a hard limit or an approximate target?
- When the limit is exceeded, does the system reject writes, evict old items, or use a specific eviction policy?
- Does changing `ttl` affect already stored items or only new ones?

Complete configuration documentation should describe units, valid ranges, defaults, scope, precedence, when changes take effect, side effects, and behavior on invalid values.

### 7.1. Is a value a hard limit or a hint?

Keys like `max-connections`, `max-memory`, or `replicas` can have different semantics:

- **Hard limit:** the system must never exceed the value.
- **Target/desired value:** a controller works toward the value, though actual state may temporarily differ.
- **Hint:** the engine may consider it an optimization suggestion rather than a guarantee.

Do not reuse similar key names for these distinct meanings without stating them explicitly. A desired-state setting like `replicas: 3` is usually a target continuously reconciled by a controller; it does not guarantee three ready replicas instantaneously.

### 7.2. Static values and evaluated expressions

Some systems allow configuration to contain references or expressions:

```yaml
database:
  password: ${DB_PASSWORD}
server:
  port: ${SERVER_PORT:8080}
```

These are no longer plain static values. The resolver must define reference syntax, lookup sources, missing-value defaults, and error reporting. Avoid evaluating arbitrary expressions or executing code from configuration files without sandboxing and an appropriate security model.

## 8. Schemas and Validation

A schema describes the valid structure of configuration. It can specify:

- Required and optional keys.
- Data type of each key.
- Default values.
- Value ranges, min/max limits, or patterns.
- Accepted enums.
- Relationships between keys.
- Deprecated or unsupported keys.
- Scope and override rules.

Simplified JSON Schema example:

```json
{
  "type": "object",
  "properties": {
    "server": {
      "type": "object",
      "properties": {
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        },
        "request-timeout-seconds": {
          "type": "number",
          "exclusiveMinimum": 0
        }
      },
      "required": ["port"],
      "additionalProperties": false
    }
  },
  "required": ["server"]
}
```

This schema checks types and structural limits. In real systems, cross-field validation may also be needed, such as `pool.min-size <= pool.max-size`, or requiring a certificate and private key when `tls.enabled` is true.

### 8.1. Layered validation

Validation can be divided into:

1. **Syntax validation:** Is the YAML/JSON file syntactically valid?
2. **Shape validation:** Do objects, lists, and keys match the expected structure?
3. **Type validation:** Do values have the right types?
4. **Range validation:** Are numbers, durations, or strings within allowed domains?
5. **Cross-field validation:** Are related keys mutually consistent?
6. **Context validation:** Are values valid in the current environment, tenant, or resource?
7. **Operational validation:** Are referenced resources, endpoints, or certificates actually available?

Not every check belongs at parse time. For instance, syntax and type checks can run right when loading configuration; database connectivity checks may run at startup or in health checks depending on availability requirements.

### 8.2. Reject or ignore unknown keys?

For applications with a closed schema, rejecting unknown keys catches typos and stale config. For plugin-based systems, extensible namespaces can be allowed, provided ownership of each namespace by its respective plugin is clearly separated.

If only warning, messages should include the key path and configuration source. Avoid logging entire values, which can expose passwords or tokens.

## 9. From Raw Configuration to Effective Configuration

A system typically does not consume the raw parsed YAML tree directly. Instead, it may run a pipeline:

```mermaid
flowchart TD
    A[Read configuration sources] --> B[Parse into typed structure]
    B --> C[Normalize names and units]
    C --> D[Merge by precedence order]
    D --> E[Apply defaults]
    E --> F[Validate schema and key relationships]
    F --> G[Resolve references and secrets]
    G --> H[Produce effective configuration]
    H --> I[Initialize or update components]
```

The exact ordering can vary. For example, one system may apply defaults before merging; another only applies defaults to keys still unset after merging. What matters is that the pipeline has stable, testable rules.

**Effective configuration** is the final configuration a component actually uses after resolving sources, defaults, types, scopes, and overrides. When troubleshooting errors, there should be a way to inspect effective values along with their provenance without exposing secrets.

### 9.1. Tracking value provenance

Suppose `server.port` is `8080` in defaults, `8443` in the production file, and `9443` in an environment variable. Diagnostic tooling should report:

```text
server.port = 9443
source = environment variable SERVER_PORT
overrode = application-production.yml
```

Provenance explains why an effective value differs from the configuration file an operator is inspecting. For secret keys, show only the source name or loaded status, never the secret content.

## 10. Static Configuration, Dynamic Configuration, and Effective Timing

Not every key can be changed while the application is running.

- **Startup-only:** read only at startup, such as a listening port or pool structures created during initialization.
- **Reloadable:** can be reloaded when files or configuration sources change.
- **Per-request:** selected per request from validated context or policy.
- **Controller-managed:** continuously observed and reconciled by a controller against desired state.

Key documentation should specify when changes take effect. If `server.port` changes and the application does not support reload, operators must restart. If `logging.level` supports hot reload, the system can apply it immediately.

### 10.1. Atomic updates

When reloading configuration, prevent threads from seeing a half-old, half-new state. One design parses, merges, and validates the entire new configuration into an immutable object, and only when valid swaps the effective configuration reference via an atomic operation.

If validation fails, the system can continue running on the old configuration and report a clear error. This policy suits many applications, though not every change is safe to roll back; some operations with external side effects cannot be undone automatically.

### 10.2. Configuration changes can produce side effects

A configuration value can cause a system to:

- Open or close network listeners.
- Create or close connection pools.
- Change access permissions.
- Flush caches or change eviction policies.
- Provision or scale down resources.
- Send requests to external services.

Therefore, updating configuration is not merely changing an in-memory value. Classify which keys only affect computation, which alter resources or external state, and whether prepare/commit/rollback steps are required.

## 11. Representing Configuration in Java with Data Types

One way to reduce errors is converting raw configuration into typed, immutable objects after validation:

```java
record PoolConfig(int minSize, int maxSize) {
    PoolConfig {
        if (minSize < 0) {
            throw new IllegalArgumentException("minSize must be >= 0");
        }
        if (maxSize < 1 || minSize > maxSize) {
            throw new IllegalArgumentException("invalid pool size range");
        }
    }
}

record ServerConfig(String host, int port, Duration requestTimeout) {
    ServerConfig {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("port out of range");
        }
        if (requestTimeout.isNegative() || requestTimeout.isZero()) {
            throw new IllegalArgumentException("requestTimeout must be positive");
        }
    }
}
```

Here, the constructors enforce object invariants. Once `ServerConfig` has been constructed successfully, consumers can rely on those guarantees instead of re-checking them everywhere.

A large configuration can be split into namespace-aligned records such as `DatabaseConfig`, `LoggingConfig`, and `CacheConfig`. This division reflects ownership and the blast radius of each component.

## 12. Versioning, Renaming, and Configuration Compatibility

Configuration schemas evolve over time. A key may be added, renamed, retyped, or removed. Without a compatibility policy, a new release may prevent old configurations from starting or silently alter behavior.

A safe change lifecycle usually includes:

1. Add the new key with a compatible default.
2. When renaming, support the legacy key during a transition period.
3. If both legacy and new keys appear, explicitly define which takes precedence or reject the conflict.
4. Emit warnings with the key path and migration instructions.
5. Update examples and schema.
6. Remove the legacy key only after the published deprecation window.

### 12.1. Changing value types

Changing `timeout` from an integer number of milliseconds to a duration string such as `5s` is a potentially breaking change. An integer `5` previously meant 5 milliseconds; if a new version interprets it as 5 seconds, behavior changes by a factor of a thousand.

A solution is introducing a new key `request-timeout`, keeping the legacy key during transition, and requiring explicit migration. Do not silently guess units from numeric magnitude.

### 12.2. Defaults are also part of the API

Even without renaming or retyping, changing the default `max-connections` from 10 to 100 can substantially increase database load. Changing default `feature-enabled` from `false` to `true` can enable new behavior across all deployments.

Consequently, every default change should be reviewed like a behavior change, documented in release notes, and tested for load or compatibility where appropriate.

## 13. Security and Secrets in Configuration

Not every configuration value can be stored or displayed as plain text. Passwords, API keys, tokens, private keys, and connection strings containing credentials require protection.

Key principles:

- Separate secrets from regular configuration files; reference a secret manager or controlled secret provisioning mechanism.
- Never commit real secrets to source control.
- Restrict read and write permissions according to least privilege.
- Never write secret values into logs, exceptions, metric labels, or diagnostic pages.
- Establish procedures for rotation, revocation, and expiration checks.
- When printing effective configuration, mark sensitive keys and mask their values.
- Enforce authorization on both the config source and the consuming component.

Reference example:

```yaml
database:
  username: app_user
  password: ${SECRET_STORE:database/app/password}
```

The syntax above only illustrates the reference concept; the actual resolver must define the secret source, access permissions, behavior when the secret is missing, and reload handling when secrets rotate.

## 14. Testing Configuration

A syntactically valid configuration is not necessarily business-valid. Test across layers:

| Test category | Example | Goal |
|---|---|---|
| Parse | YAML missing `:` | Catch syntax errors |
| Type | `port: "eight thousand"` | Catch type mismatches |
| Range | `port: 70000` | Catch out-of-range values |
| Required | Missing `database.url` | Catch missing required keys |
| Cross-field | `min-size > max-size` | Verify relationships between keys |
| Scope | Tenant B must not receive tenant A's config | Prevent scope leakage |
| Precedence | Env var overrides file per rules | Verify effective values |
| Merge | Lists replaced or appended per spec | Avoid unintended merges |
| Compatibility | Legacy configuration file | Verify migration and warnings |
| Reload | Invalid new configuration | Avoid partial/half-applied state |
| Secret handling | Diagnostic/log output | Prevent secret exposure |

### 14.1. Case-matrix testing

For every critical key, include test cases for:

- Key omitted.
- Explicit default value provided.
- Minimum and maximum boundary values.
- Wrong type or invalid enum value.
- `null`, empty string, or empty list if allowed by schema.
- Value provided by multiple sources simultaneously.
- Value overridden at a narrower scope.
- Changes made while the system is running.

For configurations with side effects, test both outcomes and state transitions: which resources are created, which are closed, whether rollback is feasible, and how the system reacts when an apply step fails.

## 15. Checklist for Designing Configuration Keys and Semantics

1. Are keys stably named, cleanly namespaced, and unambiguous?
2. Are value types, units, and formats explicitly declared?
3. Are missing, `null`, empty, and default meanings individually documented?
4. Is application scope system-wide, environment, tenant, resource, or request?
5. Who has permission to edit, and which scopes may override?
6. What is the precedence order among files, environment, command line, and remote sources?
7. By what rules are maps, lists, and scalars merged?
8. Is a value a hard limit, a desired value, or a hint?
9. Does configuration have schema, type, range, and cross-field validation?
10. How are unknown or deprecated keys handled?
11. Do changes take effect at startup, on reload, or via controller reconciliation?
12. Are side effects, rollback capability, and state observability defined?
13. Are secrets referenced, access-controlled, and masked in logs?
14. Do schema, key name, type, and default changes have a compatibility policy?
15. Have precedence, scope, merge, boundary values, and reload been tested?

Keys tell us what we are configuring; value types tell us how data is interpreted; scope tells us where configuration applies and who can override it; semantics tell us what the system will do upon receiving that value. When these four aspects are defined as a coherent contract, configuration becomes a declarative specification that can be validated, explained, modified, and operated safely.
