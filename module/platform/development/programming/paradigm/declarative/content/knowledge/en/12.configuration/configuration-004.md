# Defaults, Overrides, and Precedence Across Sources

An application often receives configuration from many places: defaults in code, bundled configuration files, environment-specific files, environment variables, command-line arguments, or a remote configuration service. Each source may supply a different value for the same property. Without clear rules, the final value is hard to predict and even harder to explain when observing system behavior.

In declarative configuration, users describe the desired values of properties. The system combines sources, applies precedence order, validates types and value domains, and produces the effective configuration. Default values allow the application to operate when users omit settings; overrides allow a higher-authority source to adjust values coming from a lower source.

Three distinct questions must be clarified: which value is used when no configuration is provided, which source wins when multiple values exist, and how composite structures are combined. Precedence alone does not determine how maps, lists, or `null` values are merged.

## 1. Default Values Are the Starting Point

A default value is the value the system uses when no configuration source provides a specific value for a property. For instance, a payment service might use a default timeout of 3 seconds, a default retry count of 2, and a default log level of `INFO`.

```yaml
payment:
  timeout: 3s
  retry:
    maxAttempts: 2
    backoff: 500ms
logging:
  level: INFO
```

These values are illustrative examples. They may live in a default file, a configuration library, or initialization code. Where defaults are stored matters less than the contract clearly specifying when defaults are applied.

Defaults reduce the configuration users have to write and create consistent behavior across environments. However, an inappropriate default can introduce risk: overly long timeouts hold resources, excessive retries overload downstream dependencies, or enabling debug logs exposes sensitive data.

A good default has a clear rationale, scope, and safe value. For required properties such as a payment gateway endpoint or encryption key, omitting a default may be preferable so the deployment environment is forced to supply a value.

## 2. Distinguishing Default, Explicit Value, and Override

Three concepts are often mixed up:

- **Default:** fallback value when no source declares the property.
- **Explicit value:** value explicitly specified by a user or a configuration source.
- **Override:** value from a higher-priority source that replaces or adjusts a value from a lower-priority source.

For example, the default file declares `payment.timeout: 3s`; the staging environment file declares `payment.timeout: 5s`; and the deployment environment variable sets `PAYMENT_TIMEOUT=8s`. If precedence places environment variables above files, the effective value is 8 seconds.

| Source | `payment.timeout` value |
|---|---:|
| Default | 3 seconds |
| Staging file | 5 seconds |
| Environment variable | 8 seconds |
| Effective value | **8 seconds** |

The 3-second value is not deleted from the default definition; it is simply not selected in this run's effective configuration. If the environment variable is removed, the system falls back to 5 seconds. If the staging file also omits it, it falls back to 3 seconds.

## 3. Precedence Order Is Part of the System Contract

An application can receive configuration from multiple sources in an example order such as, from lowest to highest:

1. Built-in application defaults.
2. Shared configuration file packaged with the application.
3. Environment-specific configuration file, such as `staging.yml`.
4. Process environment variables.
5. Command-line arguments.
6. Values supplied by a remote configuration service with highest authority.

This is only an illustrative order, not a universal rule across frameworks. Some frameworks rank command-line arguments above environment variables; some place remote config differently; some allow certain sources to manage only a subset of properties. Always check framework documentation or explicitly define the order in your application.

Suppose our system's order is:

```text
default < application.yml < profile.yml < environment < command line
```

When multiple sources declare the same scalar property, the value from the higher source wins. If command-line arguments omit that property, the system takes the value from the next highest source that declares it.

Do not infer precedence from file names, alphabetical order, or the order files happen to be read. Precedence must be defined and observable.

## 4. Example of Combining Multiple Configuration Sources

Suppose the shared configuration file contains:

```yaml
server:
  port: 8080
  shutdown: graceful

payment:
  timeout: 3s
  retry:
    maxAttempts: 2
    backoff: 500ms

feature:
  invoiceExport: false
  newCheckout: false
```

The `staging.yml` file overrides several values:

```yaml
server:
  port: 8081

payment:
  timeout: 5s

feature:
  newCheckout: true
```

The deployment environment further sets:

```text
PAYMENT_TIMEOUT=8s
FEATURE_INVOICE_EXPORT=true
```

Assuming maps are merged by key and higher-priority sources only override keys they supply, the effective configuration could be:

```yaml
server:
  port: 8081
  shutdown: graceful

payment:
  timeout: 8s
  retry:
    maxAttempts: 2
    backoff: 500ms

feature:
  invoiceExport: true
  newCheckout: true
```

This result relies on the assumed merge rule. A different library might replace the entire `payment` object when a source provides a new object, causing `retry` to be lost. Therefore, when reading multi-layered configuration, you must know both the precedence order and the merge rules per data type.

## 5. Precedence and Merge Semantics Are Two Separate Decisions

Precedence answers: which source takes authority when multiple supply the same property? Merge semantics answer: when two sources supply multi-element structures, how are they combined?

| Data type | Possible merge rule | Questions to settle |
|---|---|---|
| Scalar (`port`, `timeout`) | Higher source replaces lower value | Does the new value completely replace the old one? |
| Map/object | Merge recursively by key | Are unmentioned keys preserved? |
| List/array | Replace whole list, append, or merge by key | How are duplicate elements handled? |
| Set | Union, intersection, or replace | Must duplicates be removed and order preserved? |
| Secret/reference | Usually replace reference or pick authoritative source | Can real values ever be logged? |

A simple system might apply "a higher source replaces the entire value at that path." Another system merges maps recursively while replacing lists completely. Both are valid if clearly documented and applied consistently.

## 6. Maps Usually Merge by Key, But Not Always

For example, a lower source declares:

```yaml
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 10
```

A higher source only declares:

```yaml
database:
  pool:
    max: 20
```

With key-based deep merge, the result is:

```yaml
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 20
```

Keys absent from the higher source are preserved. However, if the engine uses shallow replacement for the `database` object, the result could retain only `pool.max`, losing `host` and `port`. Verify whether deep merge or object replacement occurs at each level.

Recursive merging also needs a rule for type mismatches between sources. For example, the lower source provides map `pool`, while the higher source provides scalar `pool: disabled`. The system should reject the type conflict or state clearly that the new value replaces the entire map, rather than silently producing confusing output.

## 7. Lists and Arrays Need Dedicated Rules

Lists are a common source of surprises because multiple merge strategies seem plausible.

Lower source:

```yaml
security:
  allowedOrigins:
    - https://app.example
    - https://admin.example
```

Higher source:

```yaml
security:
  allowedOrigins:
    - https://staging.example
```

If lists use replace, the result contains only `https://staging.example`. If append is used, the result contains all three origins. If merging by an identifier key, the engine must know which key identifies elements and how duplicates are handled.

For access-control lists, append can leave behind an old permission that operators thought they removed. For middleware lists, append can cause a middleware to run twice. Thus, replace is usually more predictable for order-sensitive lists; append should only be used when its semantics are explicitly designed.

Avoid using one blanket list-merge rule for all properties. One field may require full replacement, another appending, and another merging by `name` or `id`.

## 8. Missing, Null, Empty, and Default Are Not Synonymous

A property can exist in several states:

| State | Possible meaning |
|---|---|
| Missing | This source does not supply the property |
| Explicit null | Source explicitly sets `null` or requests deletion |
| Empty string | String value present with length 0 |
| Empty list/map | Explicit empty collection/object declared |
| Defaulted | System selects fallback value |
| Explicit value | Source supplies a concrete value |

Example:

```yaml
proxy:
  host: null
  bypassHosts: []
  username: ""
```

Depending on the contract, `host: null` may clear an inherited host, request auto-detection, or be rejected. `bypassHosts: []` typically expresses explicitly that no hosts are bypassed. `username: ""` is an empty string, distinct from omitting `username`.

During merging, missing typically means "this source makes no change"; `null` may mean "clear inherited value." Yet some formats or libraries treat `null` like missing. Define semantics across parser, binder, and update APIs. Never automatically replace `null` with a default if doing so discards an intent to delete or disable an inherited value.

## 9. Defaults Can Be Applied at Many Stages

Defaults can appear across different layers:

- **Code default:** initial value in a class or constructor.
- **Schema default:** default value declared in the configuration schema.
- **Framework default:** value provided automatically by a library or platform.
- **Deployment default:** value set by a chart, manifest, or deployment system.
- **Environment default:** value preset by startup scripts or the environment.

If multiple layers define defaults, know which layer runs first and which values count as explicit. For example, a constructor sets `timeout = 3s`; a binder reads a file omitting `timeout` and leaves that value untouched. Another framework might bind a new object with `null` and apply schema defaults afterward.

A controllable design uses a single synthesis step:

1. Read configuration sources in the published order.
2. Apply merge semantics.
3. Apply defaults to fields that still have no value.
4. Convert to target data types.
5. Validate schema and business rules.
6. Emit an immutable effective configuration for consumers.

This sequence is an illustrative design. A framework may apply defaults during binding or validation; when using a specific framework, understand its actual lifecycle.

## 10. Environment Variables and Command-Line Arguments

Environment variables are convenient for deployment because configuration can change without editing packaged files. A common naming convention converts property paths to uppercase with underscores:

```text
payment.timeout       -> PAYMENT_TIMEOUT
payment.retry.maxAttempts -> PAYMENT_RETRY_MAX_ATTEMPTS
feature.newCheckout   -> FEATURE_NEW_CHECKOUT
```

This is only an example convention. Frameworks may use hyphens, dots, or different name mappings. Check official binding rules to avoid two environment names mapping to the same property.

Command-line arguments can override values for a single run:

```text
app --payment.timeout=10s --feature.newCheckout=true
```

Not every application lets CLI beat environment variables. Define precedence explicitly, especially when configuration is generated by automated deployment systems.

Values from environment variables and CLI typically arrive as strings. The binder must parse them into target types such as integers, booleans, durations, enums, or URIs. If conversion fails, the application should fail startup with the property name and source rather than silently falling back to an unrelated default.

## 11. Profiles and Environment-Specific Configuration

Profiles allow selecting a group of settings per environment or run purpose. Example:

```yaml
# application.yml
logging:
  level: INFO
payment:
  endpoint: https://payments.example
  timeout: 3s
```

```yaml
# application-dev.yml
logging:
  level: DEBUG
payment:
  endpoint: http://localhost:9000
```

```yaml
# application-prod.yml
logging:
  level: WARN
payment:
  timeout: 5s
```

If the `prod` profile is active and files merge by key, effective configuration retains the shared endpoint, takes the 5-second timeout from `prod`, and sets log level to `WARN`. However, how profiles are loaded, the order among multiple active profiles, and merge behavior depend on the framework.

Do not assume a file named `prod` is loaded automatically. Profiles must be activated via an explicit mechanism and logged at startup so operations can verify which configuration the application is running.

## 12. Placeholders and Cross-Property References

One property can reference values from another property:

```yaml
server:
  host: 0.0.0.0
  port: 8080
  baseUrl: "http://${server.host}:${server.port}"
```

Placeholders avoid repeating the same value. However, the system must define:

- Are references to properties in other sources permitted?
- Are placeholders resolved before or after defaults and overrides?
- How are circular references detected?
- Does a missing property raise an error or use a fallback?
- Is the resolved value re-checked for type validity?

If `server.baseUrl` depends on `server.host` and `server.port`, resolution must use effective values after necessary overrides have been applied. Resolving too early could leave `baseUrl` with the old port even when a higher source overrode the port.

A well-designed system detects cycles like `a -> b -> a` and reports the cycle path rather than looping indefinitely or returning unresolved strings.

## 13. Secrets Should Not Be Managed Like Regular Configuration

Database passwords, API tokens, private keys, and credentials need dedicated protection. Do not place secrets directly into configuration files committed to source control.

Common options:

- Dedicated secret managers or vaults.
- Secrets mounted as files with restricted permissions.
- Environment variables injected by a controlled deployment platform, if aligned with the threat model.
- Secret references by name and version instead of embedding raw values in specs.

When multiple sources can provide a secret, precedence must still be clear, while logs must mask values. Diagnostic tools can show the secret's source and version without showing its content. Avoid printing the full effective configuration if it contains credentials.

Secret rotation is also part of the configuration lifecycle: can the application reload, does it require a restart, which secret version is active, and how do you roll back if a new secret fails?

## 14. Provenance: Knowing Where Each Effective Value Came From

When a property has an unexpected value, viewing only the effective value is not enough. The system should record or display provenance (origin) for each value:

| Property | Effective value | Source |
|---|---|---|
| `server.port` | `8081` | `application-staging.yml` |
| `payment.timeout` | `8s` | `PAYMENT_TIMEOUT` |
| `payment.retry.maxAttempts` | `2` | `application.yml` |
| `feature.invoiceExport` | `true` | `FEATURE_INVOICE_EXPORT` |

Provenance explains why a default was not used, which source is overriding it, and where to make a fix. A good configuration debugger supports inspecting effective values, sources, precedence order, and change history if tracked.

When merging maps, provenance may be needed at the leaf-property level rather than only the parent object. If `payment.timeout` comes from the environment while `payment.retry.maxAttempts` comes from the shared file, saying only "`payment` came from environment" is insufficiently precise.

## 15. Validation After Synthesizing Configuration

A configuration that parses cleanly is not guaranteed to be valid. Example:

```yaml
payment:
  timeout: -2s
  retry:
    maxAttempts: 1000
```

YAML may parse normally, and the binder may convert `-2s` into a duration and `1000` into an integer, yet the values violate policy. Validation must check:

- Data types: numbers, booleans, enums, durations, URLs.
- Value ranges: positive timeouts, bounded retries.
- Required fields: endpoint must exist when integration is enabled.
- Cross-field relationships: `minPool <= maxPool`.
- Cross-source consistency: no two mutually exclusive sources setting conflicting values.
- Permissions: a user or workload may only alter authorized properties.

Distinguish parse errors, bind/type errors, validation errors, and runtime connectivity errors. A generic "configuration invalid" message makes operations much harder.

## 16. Immutable Configuration and Runtime Reload

A predictable implementation synthesizes configuration at startup, validates everything, and supplies an immutable snapshot to application components. All components read the same configuration version throughout the snapshot's lifetime.

Some applications need to change configuration without restarting. In that case, the system can build a new snapshot, validate it, and swap the reference from old snapshot to new snapshot. Define clearly:

- Which components support hot reload and which require restart.
- Whether updates are atomic: can components observe half-old, half-new state?
- If validation or apply fails, does the old snapshot stay active?
- Do in-flight requests using the old snapshot run to completion?
- Are versions or events needed to notify components of config changes?

Never let individual components independently read files and merge in their own ways; doing so can leave a single process with multiple views of effective configuration.

## 17. When Multiple Configuration Sources Conflict

Conflicts can involve two different values for a scalar, two maps with conflicting keys, or two sources attempting to own the same property. The system must choose a policy:

- **Precedence override:** higher source wins.
- **Reject on conflict:** reject when multiple sources declare an exclusive property.
- **Schema-driven merge:** combine according to per-type rules.
- **Explicit ownership:** each source may only manage a specific subset of properties.

Not every setting should follow "last write wins." For safety or security properties, conflicts should be rejected so an untrusted source cannot override critical policies. For example, an application config file should not be able to downgrade TLS requirements enforced by platform security.

A system can partition configuration into namespaces: application-managed, operations-managed, and security-policy-managed. Precedence only operates within allowed bounds; it should never permit a lower-privilege source to bypass a security invariant.

## 18. Comparing Multi-Source Configuration with Desired State

Multi-source configuration typically determines the values an application uses: timeouts, endpoints, log levels, feature flags. Desired state typically describes the resource state to maintain: replica counts, versions, networking, permissions, or dependency relationships.

The two concepts can work together. A controller can read effective configuration to learn deployment policies, then maintain resources according to desired state. Still, avoid confusing "configuration value read" with "system state converged." Successfully parsing `replicas: 3` does not prove three healthy replicas exist.

| Mechanism | Primary output | Lifecycle |
|---|---|---|
| Configuration resolution | Merged and validated effective configuration | Typically at startup or on each reload |
| SQL query | Result row set or scalar | Single query execution |
| Java Stream | Pipeline result over a data source | When terminal operation is invoked |
| Logic/constraints | Assignments or solutions satisfying the model | Within an inference/search pass |
| Desired state | Resource state to maintain | Repeated reconciliation over time |

## 19. Testing Precedence and Merge Semantics

Configuration tests must verify not just default values but also interactions across sources:

| Case | What to verify |
|---|---|
| No override sources | Defaults are applied properly |
| Single override source | That source's value becomes the effective value |
| Multiple sources set same scalar | Higher-precedence source wins or conflict is rejected per policy |
| Maps across sources | Keys merge or replace according to rules |
| Lists across sources | Replace/append/merge-by-key matches contract |
| Missing and null | "Unset" is not confused with "delete/empty" |
| Placeholders | Resolved after relevant sources have merged |
| Invalid type or out-of-range | Startup/reload fails with message naming property and source |
| Secrets | Values never appear in logs or normal diagnostics |
| Profiles | Only active profiles are applied |
| Reload | New snapshot applies atomically or rolls back to old snapshot |
| Provenance | Source of each effective property can be identified |

A useful test suite builds a data matrix of various sources and values, then asserts the effective configuration. For composite settings, test preserved keys, replaced keys, list duplicates, and type conflicts. Also verify that changing input load order does not alter outcomes when precedence is defined independently.

## 20. How to Diagnose an Unexpected Configuration Value

When an application uses an unexpected value, follow this sequence:

1. Identify the exact property name and target type.
2. Check where the property's default lives and whether it was applied.
3. List active sources: shared file, profiles, environment, CLI, remote config.
4. Check precedence among sources in the framework or application.
5. Check merge semantics at scalar, object, and list levels.
6. Check placeholders, environment variables, and type conversions.
7. Inspect provenance to identify which source actually won.
8. Check whether validation or policy rejected or normalized the value.
9. If reload is used, confirm the component received the new snapshot.

Do not change the default merely because one environment is overriding it; likewise, do not add yet another override before knowing which source is currently winning. Find the true origin of the effective value before editing configuration.

## 21. Design Principles for Declarative Configuration

- Choose safe, well-documented defaults; avoid fake defaults for required fields.
- Publish source precedence order and keep it stable.
- Separate precedence from merge semantics; explicitly define behavior for scalars, maps, lists, and `null`.
- Distinguish missing, `null`, empty, defaulted, and explicit values.
- Use profiles to separate environment settings, but activate them transparently.
- Use typed parameter binding or configuration APIs; avoid unsafe string concatenation.
- Protect secrets and mask sensitive values in logs.
- Preserve provenance to explain effective values.
- Validate the entire configuration after synthesis and before serving traffic.
- When reloading, use consistent snapshots and explicit rollback rules.
- Restrict override authority for security properties or properties owned by other components.

## 22. Questions to Ask When Reading a Multi-Source Configuration

When examining an application or configuration platform, ask:

1. Where does each property's default come from?
2. Which sources can supply overrides?
3. Which source has higher precedence, and is that order documented?
4. Are maps merged recursively or replaced wholesale? Are lists replaced or appended?
5. What do missing, `null`, and empty collections mean?
6. At what stage are placeholders resolved?
7. How are wrong types or out-of-range values handled?
8. Can you determine which source each effective value came from?
9. How are secrets fetched, rotated, and masked in logs?
10. Is configuration fixed at startup or reloadable? What happens if a reload fails?

Defaults, overrides, and precedence form the foundation for predictable effective configuration. Declarers only need to supply values that differ from defaults, while the system combines sources according to an explicit contract. When merge semantics, null handling, validation, and provenance are also defined, configuration becomes a testable, explainable specification rather than a set of files whose outcome depends on unpredictable load order.
