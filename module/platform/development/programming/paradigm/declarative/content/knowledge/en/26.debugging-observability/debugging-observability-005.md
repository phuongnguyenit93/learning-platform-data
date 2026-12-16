# Reconciling Effective Configuration Against Override Sources

In declarative systems, configuration often comes from many places: defaults in code, configuration files, environment-specific profiles, environment variables, command-line arguments, system properties, secret stores, or remote configuration services. Each source may declare the same key with a different value. Ultimately, the application uses a single effective value after the system resolves precedence order and merge rules.

When an application runs with the wrong configuration, simply opening a YAML or properties file is rarely enough. That file may have been overridden by a higher-precedence source. To debug accurately, you need to answer four questions:

1. What is the current effective value?
2. Which source did that value come from?
3. Which sources declared the same key, and which source won?
4. Which merge rules, profiles, placeholders, or type conversions produced the final result?

This lesson covers tracing configuration from declared sources to effective configuration, observing provenance (value origin), comparing configurations across environments, and testing override ordering without exposing secrets.

## 1. Why Can One Configuration Key Have Multiple Values?

Suppose an order-processing service configures a timeout:

~~~yaml
service:
  timeout: 5s
~~~

In production, operations sets an environment variable:

~~~text
SERVICE_TIMEOUT=12s
~~~

At startup, the application may receive 12 seconds instead of 5 seconds. The configuration file still shows 5 seconds; the environment variable won according to the system's precedence.

This behavior is intentional. Configuration sources serve different roles:

- Code defaults allow the application to run in simple setups.
- Configuration files hold shared settings that are easy to review.
- Profiles supply values per environment or deployment role.
- Environment variables fit values injected at deployment time.
- Command-line arguments serve specific runs or operational tasks.
- Secret stores supply sensitive data and can rotate independently.
- Remote configuration enables centralized updates without repackaging the application.

Problems begin when operators do not know which source wins, or when two sources merge differently than expected.

## 2. Distinguishing Configuration Sources, Keys, and Effective Values

A configuration source provides key-value pairs. Examples:

| Source | Example | Common Purpose |
|---|---|---|
| Code default | timeout = 5s | Safe default value |
| Base config file | application.yml | Shared configuration |
| Profile config | application-prod.yml | Environment-specific config |
| Environment | SERVICE_TIMEOUT=12s | Deployment-injected value |
| System property | -Dservice.timeout=15s | JVM control |
| Command line | --service.timeout=20s | Per-run override |
| Remote config | Config service | Centralized config |
| Secret provider | Secret manager | Passwords, tokens, keys |

A single key can be declared in multiple sources:

~~~text
service.timeout
  code-default       = 5s
  application.yml    = 8s
  application-prod   = 10s
  environment        = 12s
  command-line       = 20s
~~~

If the system's precedence puts command-line arguments above the other sources above, the effective value is 20 seconds. The remaining values still exist in their input sources, but are not used for that key.

Effective configuration is the result after the system has:

- Collected active sources.
- Determined precedence order.
- Applied profiles and activation conditions.
- Normalized key names.
- Resolved placeholders and references.
- Converted data types.
- Merged structures per merge policy.
- Validated constraints and built the configuration snapshot used by the application.

Never confuse effective configuration with the contents of a single file or the full list of declared values.

## 3. Precedence: Which Source Has Authority to Override?

Precedence is the priority order when multiple sources supply the same key. The higher-precedence source wins per the resolver's rules.

An illustrative order:

~~~text
Code defaults
    < Base configuration file
    < Environment-specific profile
    < Environment variables
    < JVM system properties
    < Command-line arguments
~~~

This is only an illustrative example. There is no universal order across all frameworks. Actual order depends on the framework, version, source type, profiles, bootstrap phase, and how the application registers custom property sources. Check the documentation for your exact version and the application's actual configuration before concluding which source wins.

### Rules to Clarify

- Are sources evaluated lowest-to-highest or highest-to-lowest?
- If two sources share the same precedence, does the earlier or later registered one win?
- Can a source be disabled by profiles or conditions?
- Is an empty value treated as a valid value or as undeclared?
- Are placeholders resolved before or after selecting the winning source?
- Can a remote source be refreshed while the application runs?
- Is configuration snapshotted at startup or read dynamically on each access?

If these questions lack clear answers, debugging turns into guesswork.

## 4. Modeling the Resolver for Observability

A simple resolver can store each value along with source metadata:

~~~java
record ConfigValue<T>(
    String key,
    T value,
    String source,
    int precedence,
    String version
) {}
~~~

In practice, also include load timestamp, active profile, file path and line/column if available, secret status, placeholder status, and original data type.

Resolution output should retain:

- Effective value.
- Winning source.
- List of sources declaring the same key.
- Overridden sources.
- Applied merge rules.
- Errors or warnings encountered during resolution.

Example provenance report:

~~~text
key: service.timeout
effective: 20s
winner: command-line
overridden:
  - code-default: 5s
  - application.yml: 8s
  - application-prod.yml: 10s
  - environment: 12s
~~~

This report helps operators see why the application uses 20 seconds without opening every file one by one.

## 5. Value Origin: Provenance

Provenance answers where an effective value came from and which transformation steps it passed through.

A value might not come directly from a literal. Example:

A reference model can be represented as follows:

~~~yaml
database:
  url:
    reference: DB_URL
  username:
    reference: DB_USER
  pool-size:
    reference: DB_POOL_SIZE
    default: 10
~~~

This structure illustrates dependencies rather than any specific framework's configuration syntax. In real files, these fields typically use a framework's placeholder syntax. The final value of database.url depends on the source supplying DB_URL, while database.pool-size can fall back to 10 if the placeholder has no value under the framework's rules.

Useful provenance should reveal:

- Original source: file, environment, command line, or remote provider.
- Original key before name normalization.
- Whether the value came from a default/fallback.
- Which key or variable a placeholder referenced.
- Type conversion from String to Duration, Integer, enum, or domain type.
- Profile or condition that activated the source.
- Overridden sources and the winning source.

Not every framework exposes full provenance out of the box. If a framework returns only the final value, you may need to construct a diagnostic view using its public metadata APIs.

## 6. Hierarchical Configuration and Merge Rules

A scalar key such as timeout can usually follow a simple rule: one source wins the entire value. Yet real configurations typically involve objects, maps, or lists.

Example:

~~~yaml
service:
  timeout: 5s
  retry:
    max-attempts: 3
    backoff: 1s
  features:
    audit: true
    export: false
~~~

The production profile declares only:

~~~yaml
service:
  retry:
    max-attempts: 5
  features:
    export: true
~~~

If the resolver deep-merges leaf by leaf, the result can be:

~~~yaml
service:
  timeout: 5s
  retry:
    max-attempts: 5
    backoff: 1s
  features:
    audit: true
    export: true
~~~

If the resolver replaces the entire service object when encountering a same-named object in a higher-precedence source, keys omitted in the profile may vanish or revert to defaults under a different design.

Thus, you cannot look at two YAML files and assume recursive merging. Merge policy is part of the configuration contract.

### Common Merge Strategies

| Data Type | Possible Strategies | Questions to Verify |
|---|---|---|
| Scalar | Replace with higher-precedence value | Are null/empty values accepted? |
| Object | Deep merge or full object replacement | Does it merge per leaf or per node? |
| Map | Merge by key or replace map | Are absent keys preserved? |
| List | Replace, append, prepend, or merge by identity | How are ordering and duplicates handled? |
| Set | Union or replace | How is equality defined? |
| Secret reference | Replace reference or resolve to secret | Is provenance kept without exposing values? |

### Lists Are a Frequent Source of Bugs

Base config:

~~~yaml
cors:
  allowed-origins:
    - https://app.example
    - https://admin.example
~~~

Profile:

~~~yaml
cors:
  allowed-origins:
    - https://preview.example
~~~

If lists use replacement, only the preview origin remains. If they append, all three origins are present. Those two behaviors have very different security and operational implications. Do not infer list merge policies from object merge behavior.

## 7. Null, Empty, and Absent Are Not the Same Value

A source may:

- Omit the key.
- Declare the key as null.
- Declare an empty string.
- Declare an empty list.
- Declare an explicit default value.

These states can carry different meanings:

| State | Possible Interpretation |
|---|---|
| Absent | Does not participate in overrides |
| Explicit null | Clears value, resets, or gets rejected |
| Empty string | Empty string value or validation error |
| Empty list | Replaces list with empty or adds no elements |
| Explicit default | Overrides lower sources with the declared default |

Example:

~~~yaml
features:
  allowed-origins: []
~~~

If an empty list means no origins are allowed, the resolver must retain it as an empty list. If the system treats an empty list like absent and preserves the lower-precedence list, the outcome changes completely.

Similarly, an environment variable set to an empty string is not necessarily equivalent to that variable being unset. Test both cases explicitly.

## 8. Key Normalization and Mapping Across Sources

Different sources may express the same key in multiple formats:

~~~text
service.timeout
SERVICE_TIMEOUT
service-timeout
service_timeout
~~~

A framework may apply relaxed binding or canonical naming rules. Those rules must be understood accurately to prevent two seemingly distinct names from colliding onto one property, or a valid name from failing to bind.

When debugging, identify:

- The canonical key after normalization.
- The original key name in each source.
- Rules for transforming dots, hyphens, underscores, and casing.
- Rules for transforming prefixes or namespaces.
- Whether two keys collide after normalization.

For instance, an environment variable may map to service.timeout, yet exact mapping depends on the framework's binding conventions. Never infer rules from a different application.

## 9. Profiles, Environments, and Source Activation Conditions

Profiles usually select a group of settings suited for an environment:

~~~text
local
test
staging
production
~~~

A profile file participates only if that profile is actually active. Situations can occur where:

- The app was meant to run production, yet the active profile is staging.
- Multiple profiles are active simultaneously, and profile order affects precedence.
- A profile is activated via environment variable or command line.
- A profile-specific file is imported or included from another source.
- A profile is chosen during bootstrap before remote config loads.

When values look wrong, verify active profiles before assuming a profile file was ignored or the resolver has a bug.

### Profile Checklist

| Check | Question |
|---|---|
| Active profiles | Which profiles are currently active? |
| Activation condition | What condition selected the profile? |
| Profile order | If multiple profiles declare a key, which order wins? |
| Imported config | Which files or remote sources were imported? |
| Runtime profile | Do profiles logged at startup match the intended deployment? |

Do not dump all environment variables just to locate profiles; the environment may contain secrets. Display only the required profile keys safely classified.

## 10. Placeholders, References, and Dependency Chains

A configuration value can reference another value:

~~~yaml
server:
  port: 8080
  base-url:
    scheme-source: PUBLIC_SCHEME
    host-source: PUBLIC_HOST
    port-source: server.port
~~~

This illustrates a dependency model; actual placeholder syntax depends on the framework. The default port is 8080 unless overridden per contract.

When debugging, inspect the dependency chain rather than only the final value:

~~~text
server.base-url
  -> PUBLIC_SCHEME (fallback: http)
  -> PUBLIC_HOST (fallback: localhost)
  -> server.port
       -> HTTP_PORT (fallback: 8080)
~~~

Common pitfalls:

- Missing placeholder value with no fallback.
- Circular references among keys.
- Normalized key differs from the referenced name.
- Placeholder resolves at a different lifecycle phase than when the source loaded.
- Referenced value has an incompatible type.
- A high-precedence source supplies an empty string, preventing the fallback from triggering as expected.

Diagnostics should report the failing key and dependency chain without exposing secret values in messages.

## 11. Type Conversion and Validation After Overrides

Environment variables and command lines usually pass values as text. The resolver or binder converts them into target types:

| Target Type | Text Example | What to Check |
|---|---|---|
| Boolean | true | Supported literals and case handling |
| Integer | 20 | Value range and overflow |
| Duration | 15s | Units and format |
| URI | https://api.example | Scheme, host, and syntax |
| Enum | READ_ONLY | Valid enum names |
| List | a,b,c | Splitting and escaping rules |
| Secret reference | vault://path/key | Provider and access permissions |

A config file might hold a properly typed value, while an environment override supplies a malformed string. Therefore, validation must run on the effective value after precedence and conversion.

### Distinguishing Parse Errors from Validation Errors

- Parse/binding error: cannot convert source text into the target type.
- Validation error: value has the right type yet violates business constraints.

For example, pool-size = -2 parses as an Integer yet violates the positive requirement. Conversely, pool-size = many fails type conversion before checking minimum value constraints.

## 12. Reading Effective Configuration Reports

A good diagnostic view can display per-key details:

~~~text
service.pool-size
  effective: 24
  type: Integer
  winner:
    source: environment
    original-key: SERVICE_POOL_SIZE
  overridden:
    application.yml: 8
    application-prod.yml: 16
  validation: PASS
~~~

For secrets:

~~~text
database.password
  effective: [REDACTED]
  source: secret-provider
  reference: secret://production/database/password
  version: 42
  validation: PASS
~~~

Never expose plaintext secrets in diagnostic endpoints, startup logs, exceptions, or support bundles. You may display source, reference, version, and resolution status without revealing the value.

### Recommended Information

- Canonical key.
- Target data type.
- Effective value, masked if sensitive.
- Winning source and original key name.
- Overridden sources.
- Active profile and activation conditions.
- Snapshot or refresh timestamp.
- Validation status.
- Warnings/errors if any.

## 13. Spring Boot: Inspecting PropertySources and Actuator

In Spring Boot, configuration can come from multiple property sources such as config data, environment variables, system properties, command-line arguments, and more. Actuator provides the env endpoint to inspect property sources and the configprops endpoint to inspect properties bound into ConfigurationProperties, depending on dependencies and security policy.

Example diagnostic endpoints:

~~~text
/actuator/env
/actuator/configprops
~~~

The two endpoints serve different purposes:

- env helps trace property sources and resolved property values.
- configprops shows the bound configuration objects, useful for verifying final types and structures.

When using them, ensure you:

- Expose them only on appropriate network/admin boundaries.
- Protect them with authentication and authorization.
- Verify sanitization/masking covers passwords, tokens, secrets, and sensitive keys; explicitly configure sensitive key patterns specific to your application.
- Never open administrative endpoints publicly merely for debugging convenience.
- Confirm available endpoints and fields match the running Spring Boot version.

Detailed Spring Boot precedence order can vary by version and property source type. Consult version-specific documentation and runtime metadata to identify the winning source rather than relying on a memorized list from another project.

## 14. Kubernetes and Container-Injected Configuration

In Kubernetes environments, application configuration may come from:

- ConfigMaps mounted as files.
- ConfigMaps injected as environment variables.
- Secrets mounted as files.
- Secrets injected as environment variables.
- Container args/command.
- Image defaults or files baked into the image.
- Remote configuration fetched by the application itself.

Kubernetes manages delivery of several sources, yet the application/framework still governs binding and precedence among sources once inside the process.

### File Mounts Differ from Environment Variables

ConfigMaps mounted as files can update according to volume mechanics; however, the application must re-read them or the framework must support reloading. Mounting via subPath has different update behavior, so do not assume files inside the container update automatically. Environment variables of a running container do not update merely because a ConfigMap changed. To apply new values, pods typically need to restart/recreate or use a dedicated reload mechanism.

When debugging, verify:

- Which image/version the pod is running.
- ConfigMap/Secret references and resource versions.
- Whether files are actually mounted.
- Whether environment variables were injected at container startup.
- Actual container command/args.
- Whether the app reloads configuration or reads only at startup.
- Whether different replicas are running different config versions.

Do not dump all env vars or Secrets to terminals/logs for comparison. Retrieve only the non-sensitive keys needed for diagnosis.

## 15. Debugging Workflow When Effective Values Are Unexpected

Follow a consistent sequence:

~~~mermaid
flowchart TD
    A[Expected value differs from runtime] --> B[Identify canonical key and target type]
    B --> C[Inspect effective value and provenance]
    C --> D[Confirm active profiles and loaded sources]
    D --> E[Compare precedence and merge policy]
    E --> F[Trace placeholders and type conversion]
    F --> G[Check validation and runtime snapshot]
    G --> H[Correct intended source]
    H --> I[Restart or refresh if required]
    I --> J[Verify effective value and behavior]
~~~

### Step 1: Identify the Exact Key

Find the canonical key that the component actually reads. Do not start by guessing an environment variable name from convention.

### Step 2: Confirm What Value the Component Actually Received

A binder might construct a configuration object at startup while code reads that object rather than querying Environment every time. Inspect both effective properties and the bound object.

### Step 3: Check the Winning Source

List every source declaring the key, active profiles, and precedence. Find the highest-precedence source holding a value.

### Step 4: Check Merging and Placeholders

If the key belongs to an object/list, verify the merge policy. If placeholders exist, trace the dependency chain down to the final source.

### Step 5: Check Conversion and Validation

Confirm text values bound cleanly to the target type without unintended fallbacks or coercion.

### Step 6: Check Effective Timing

The application might load configuration only at startup, or refresh only certain beans. Updating a source does not guarantee live objects already updated.

### Step 7: Fix the Intended Source and Re-Verify

Update the source meant to govern that key, restart/refresh via the supported mechanism, and then verify provenance and runtime behavior.

## 16. Distinguishing Declared, Resolved, and Runtime-Applied Configuration

At least three states must be separated:

1. **Declared configuration:** what the various sources declare.
2. **Resolved configuration:** the result after precedence, merging, placeholders, and conversion.
3. **Applied runtime configuration:** the value components actually applied.

These three states can diverge:

- A remote source updated, yet the application has not refreshed.
- Environment changed in a new deployment, yet old pods are still running.
- The binder created an immutable bean at startup; updated property sources do not mutate that bean.
- A component caches values internally.
- Some settings support reload while others do not.

Therefore, configuration dashboards should track both config versions/snapshots and application timestamps when supported.

### Example of the Three States

~~~text
Declared:
  remote-config.service.timeout = 8s

Resolved:
  service.timeout = 8s
  source = remote-config version 17

Applied:
  workerPool.timeout = 5s
  applied-config-version = 16
~~~

The application resolved the new value, yet the worker pool still holds the old snapshot. Inspecting resolved configuration alone will not explain runtime behavior.

## 17. Diffing Configuration Across Local, Staging, and Production

Comparing two files is insufficient when each environment introduces different override sources. Diff the normalized effective configuration:

| Key | Local | Staging | Production |
|---|---|---|---|
| service.timeout | 5s | 8s | 12s |
| service.pool-size | 4 | 12 | 24 |
| feature.audit | true | true | true |
| feature.export | false | true | false |

Diffs should display:

- Effective values.
- Winning sources.
- Profiles/versions.
- Data types.
- Masked secret state.
- Whether changes have operational impact.

Do not compare raw secrets. You can compare secret references/versions or presence state without exposing values.

### Classifying Differences

- Expected environmental differences: pool sizes or endpoints.
- Unintended differences: production falls back to defaults due to a missing env var.
- Dangerous differences: authentication disabled or overly broad authorization allow-lists.
- Version differences: pods running two different config revisions.

Diffs are meaningful only when schemas and canonical keys align. If two environments run different application versions, note versions before comparing.

## 18. Detecting Configuration Drift

Configuration drift occurs when running configuration diverges from the approved standard configuration.

Common sources of drift:

- A pod started with stale environment variables.
- A configuration file was manually edited inside an image or volume.
- A remote config changed outside review workflows.
- A replica missed a refresh.
- A secret reference rotated while one component retained the old secret.
- A partial deployment failure left multiple revisions running side by side.

To detect drift, you can:

- Emit config revision into startup logs/metrics.
- Compute an effective config fingerprint excluding secrets.
- Compare fingerprints across replicas in the same deployment.
- Alert when config revisions grow stale.
- Reconcile runtime config against approved desired config.

Fingerprints must not hash plaintext secrets in ways that enable guessing weak secrets. For sensitive configuration, fingerprint only non-secret fields or use safely managed digests considering exposure risks.

## 19. Observing Configuration Without Exposing Secrets

Configuration observability must balance diagnostic power with data protection.

Never log:

- Passwords.
- Access tokens or refresh tokens.
- Private keys.
- Client secrets.
- Connection strings containing credentials.
- Secret literals or secret file contents.

Safe to log or expose:

- Canonical key names.
- Sources/providers.
- Secret references/paths.
- Secret versions or rotation timestamps if safe.
- Resolved/missing/invalid status.
- Profiles and config revisions.
- Masked values or non-sensitive metadata.

### Masking Must Rely on Classification

Do not rely only on key names containing the word password. Secrets can be named signing-material, privatePem, credential, or domain-specific names. Ideally, configuration schemas attach sensitivity metadata:

~~~java
enum Sensitivity {
    PUBLIC,
    INTERNAL,
    SECRET
}
~~~

Diagnostic renderers must mask every field marked SECRET regardless of key name.

### Care with Support Bundles

Support bundles may be shared outside the core operations team. Before generating one:

- Strip secret values.
- Strip unnecessary personal data.
- Record config sources and versions instead of secret contents.
- Restrict access permissions and retention time.
- Record the environment and collection timestamp.

## 20. Testing Precedence and Merge Policies

Do not test only a single source in isolation. Create a test matrix where multiple sources declare the same key.

Example:

| Test | Default | File | Env | CLI | Expected |
|---|---:|---:|---:|---:|---:|
| Default only | 5 | absent | absent | absent | 5 |
| File override | 5 | 8 | absent | absent | 8 |
| Env override | 5 | 8 | 12 | absent | 12 |
| CLI override | 5 | 8 | 12 | 20 | 20 |
| Empty env | 5 | 8 | empty | absent | Per empty policy |
| Invalid env | 5 | 8 | many | absent | Binding error; fallback only if explicitly specified |

### Pairwise Source Testing

For each pair of sources that can be active together, test:

- Which source wins?
- When the winning source is removed, which source becomes the winner?
- Do empty values override lower sources?
- For sources with equal precedence, what is the tie-breaker?

### Structural Merge Testing

Build fixtures for:

- Two objects with disjoint keys.
- Same object with scalar conflicts.
- Maps with overlapping and unique keys.
- Lists with duplicate elements.
- Empty lists.
- Null at leaf level and null at object level.

Verify results against the published merge policy. Never extrapolate object or list merging from scalar tests. If the winning value fails to bind to the target type, prefer raising a clear error; ignore the faulty source and fall back to lower-precedence values only if the resolver has an explicit, observable, and tested fallback policy.

## 21. Testing Reloads and Snapshots

If the system supports dynamic refresh, tests should verify update boundaries:

1. Start the application with config revision A.
2. Verify components apply A.
3. Update the source to revision B.
4. Trigger refresh via the supported mechanism.
5. Verify property sources resolved B.
6. Verify reloadable components actually apply B.
7. Verify non-reloadable components are still marked as using A or requiring restart.

A successful refresh event does not prove every bean updated. Assert applied state on the actual target components.

### Avoiding Split-Brain Half-Old, Half-New States

If a group of settings must change together, apply snapshots atomically or by version. Otherwise, component A may point to a new endpoint while component B keeps old credentials.

Tests should simulate mid-refresh failures and verify the application retains the prior valid snapshot or reports not-ready status per contract.

## 22. Validating Configuration Correctness and Invariants

After resolution, validate configuration as a domain object:

- Timeouts must be positive and within bounds.
- Pool sizes must not exceed allocated resources.
- Max retries must be non-negative and backoff bounded.
- URLs must use allowed schemes.
- TLS must not be disabled in mandatory environments.
- Allow-lists must not be empty if the service requires at least one valid target.
- Two ports must not collide when bound on the same interface.
- Secret references must exist and principals must have read access.

Example:

~~~java
record WorkerConfig(
    Duration timeout,
    int poolSize,
    int maxAttempts
) {
    WorkerConfig {
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                "timeout must be positive");
        }
        if (poolSize < 1 || poolSize > 128) {
            throw new IllegalArgumentException(
                "poolSize must be between 1 and 128");
        }
        if (maxAttempts < 0 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                "maxAttempts must be between 0 and 10");
        }
    }
}
~~~

Validation must run after binding to catch overridden values. Do not validate only the base file and assume overrides are safe.

## 23. Distinguishing Valid Overrides from Configuration Bugs

Overrides are an intentional capability. Not every difference across sources is an error.

Examples:

- Production increases pool size to match machine capacity.
- Staging points to a sandbox endpoint.
- Command line temporarily raises log levels for investigation.

An override is suspicious when:

- It has no owner or rationale.
- It is absent from reviewed deployment manifests.
- Only a single replica holds a different value.
- It weakens a security setting.
- It falls back to a default because a required variable is missing.
- Secret version diverges from rotation policy.

You can maintain an allow-list of keys permitted for runtime overrides and require audit metadata for sensitive changes.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Config files show what the app uses | Higher-precedence sources may override them |
| Environment variables always beat everything | Precedence depends on framework and version |
| Two YAML files recursively merge by default | Objects and lists can have distinct merge policies |
| Empty and absent mean the same thing | They can have different semantics |
| Editing a ConfigMap updates the app right away | Check mounts, env injection, and reload behavior |
| Refreshing property sources updates every bean | Components may retain old snapshots |
| Config endpoints are safe because they are read-only | Returned values may contain credentials |
| Masking keys named password is enough | Secrets require classification metadata |
| Hashing the entire config is always safe | Digests can leak weak secret values |
| Diffing two files compares environments | Diff effective configs with schema/version |
| Validating the base file suffices | Validate values after overrides and conversion |
| Every override is drift | Some overrides are intentionally designed per environment |

## 25. Connection to Declarative Programming

Declarative configuration describes the state or behavior an application needs. Multiple sources let operators tailor that description by environment and deployment time. The resolver applies precedence and merge policies to yield effective configuration; the binder converts it into domain types; the validator checks invariants; components apply the resulting snapshot.

| Layer | Role | Observation Question |
|---|---|---|
| Source | Stores declared values | Who declared the key and where? |
| Precedence | Picks winning source | Why did this source override that one? |
| Merge | Combines objects/maps/lists | Which nodes were replaced or preserved? |
| Binding | Converts to domain types | How was the text value interpreted? |
| Validation | Checks invariants | Is the effective configuration valid? |
| Runtime application | Applies to components | Which revision is the component using? |
| Observability | Explains and detects drift | Where did the value come from and was it applied? |

When provenance, precedence, and merge semantics are explicit, effective configuration can be explained and reconciled instead of guessed from a single file. That keeps changes to configuration sources predictable and verifiable in operations.

## 26. Self-Check Questions

A service has timeout, retry policy, database credentials, and allowed origins. Configuration comes from code defaults, base YAML, a production profile, environment variables, command-line arguments, and a secret provider.

Design an investigation when production uses a 20-second timeout while the YAML file lists 8 seconds:

- Identify the canonical key and data type.
- List active sources.
- Identify precedence and the winning source.
- Check profiles and environment variables.
- Trace placeholders if timeout references another key.
- Verify the bound value and component-applied value.
- Generate a diagnostic report showing provenance without exposing secrets.
- Compare effective configs across replicas.

Then explain:

- Why can declared, resolved, and applied configurations differ?
- Why must list merging be tested separately?
- When do null, empty, and absent have different meanings?
- How do you distinguish binding errors from validation errors?
- Why can you not assume one universal precedence order across frameworks?
- How can you detect a replica running a stale config revision?
- How do you test reloads when components have different configuration lifecycles?
- Which information belongs in diagnostic views and which must be masked?

Debugging effective configuration means tracing a resolver's decision: which key was read, which sources participated, which source won, how data was merged and converted, and which component applied the result. When this chain is observable, discrepancies between expected and running configurations have concrete answers.
