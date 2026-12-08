# Environment Profiles

In a configuration DSL, the same application typically needs to run across multiple environments such as `development`, `test`, `staging`, and `production`. Each environment may use different endpoints, databases, resource limits, logging levels, or feature flags. An **environment profile** is a named set of configurations describing the values and policies to apply when the application runs in a specific environment.

Profiles keep shared configuration in one place while separating environment-specific differences into clearly selectable layers. Rather than duplicating the entire configuration for every environment, DSL authors can define a base configuration and override selected fields within `development`, `staging`, or `production` profiles.

For example, a base configuration may define port, timeout, and service name; the `production` profile changes only the endpoint, enables TLS, increases replicas, and disables debug mode. During deployment, the system selects the appropriate profile, merges configuration layers, substitutes environment parameters, validates the schema, and produces the effective configuration.

## 1. What Is an Environment Profile?

An environment profile is a named group of settings representing how an application or service is configured within a specific operational context. A profile may include:

- External service and database endpoints.
- Database names, connection pools, and timeouts.
- Logging levels, tracing, and metrics.
- Feature flags and capability limits.
- Worker counts, replicas, concurrency, and resource allocations.
- Retry, cache, and circuit breaker policies.
- TLS, authentication, and access permissions.
- References to secrets or credentials.
- Environment-specific limits and policies.

Profiles do not necessarily map one-to-one with physical infrastructure. A team may have profiles for different purposes such as `local`, `ci`, `integration`, `staging`, and `production`; an environment may also activate multiple profiles along independent configuration dimensions if the DSL supports composition.

### 1.1. Base Configuration vs. Environment Configuration

The base configuration contains values valid across most environments. Profiles describe only the necessary differences.

```text
config service {
    port = 8080
    requestTimeout = 30s
    logging.level = INFO
}

profile development {
    logging.level = DEBUG
}

profile production {
    requestTimeout = 10s
    logging.level = WARN
}
```

When `development` is selected, the system retains `port` and `requestTimeout` from the base configuration while changing the logging level to `DEBUG`. When `production` is selected, the timeout becomes `10s` and the logging level becomes `WARN`.

### 1.2. A Profile Is Not a Full Copy of Configuration

If every environment keeps a complete copy, shared values tend to drift apart as the application evolves. Base plus overlay reduces duplication and highlights the exact differences.

### 1.3. Profiles Do Not Replace Validation

Profiles only describe values. The system still needs to validate types, required fields, cross-field relationships, and security policies before using the configuration. Naming a profile `production` does not automatically make a configuration safe.

## 2. Why Separate Environment Profiles?

Environments serve different goals. Development needs fast feedback and debug visibility; test needs deterministic data and mock services; staging needs to resemble production to test deployments; production needs availability, security, and observability.

| Environment | Common Goal | Configuration Differences |
|---|---|---|
| Local/development | Fast iteration, debugging | Debug logging, mock services, local database |
| Test/CI | Repeatable, automated runs | Temporary database, fake clocks, short retries |
| Integration | Testing system connectivity | Sandbox endpoints, test credentials |
| Staging | Simulating production | Smaller scale, test data, full telemetry |
| Production | Serving real users | TLS, real secrets, strict limits, replicas and monitoring |

Separating profiles helps:

- Avoid hardcoding endpoints and credentials into source code.
- Clarify which settings vary by environment.
- Prevent tests from accidentally using production resources.
- Produce configurations that can be checked and reviewed before deployment.
- Support running the same artifact across multiple environments.
- Reduce the risk of development settings accidentally deploying to production.

### 2.1. Configuration Is Part of the Deployment Contract

An application does not depend solely on code. It also depends on databases, endpoints, permissions, timeouts, and feature flags. Profiles form part of the contract between the application, runtime, and deployment environment.

### 2.2. Avoid Branching Logic by Environment in Code

If code contains scattered conditionals like `if production` or `if development`, configuration logic becomes fragmented. Let profiles supply the required values or capabilities while business logic uses a unified interface. Genuinely distinct behaviors may still require dedicated policies, but those should be modeled explicitly.

## 3. Structure of a Profile

A profile typically has a name, optional metadata, and a set of configuration entries. A DSL may use block syntax:

```text
profile staging {
    application {
        debug = false
        requestTimeout = 20s
    }

    database {
        url = env("STAGING_DB_URL")
        pool.maxSize = 10
    }

    observability {
        logging.level = INFO
        tracing.enabled = true
    }
}
```

Common components:

| Component | Role |
|---|---|
| Profile name | Identifier used to activate the profile |
| Base/parent | Inherited configuration source |
| Sections | Groupings by service or domain |
| Overrides | Values replacing prior configuration |
| Parameters | Values supplied at deployment time |
| Secret references | References to a secret store |
| Constraints | Conditions the profile must satisfy |
| Metadata | Description, owner, version, or purpose |

### 3.1. Profile Names

Names should be stable, understandable, and independent of personal machines. Use consistent conventions such as lowercase with hyphens: `development`, `test`, `staging`, `production`.

Avoid vague names like `new`, `temp`, or `latest` for critical deployment profiles. If profiles are organized by customer or region, reflect that dimension explicitly, such as `production-eu`.

### 3.2. Sections

Sections group related fields such as `database`, `logging`, `http`, `cache`, or `security`. Grouping improves schema validation and ownership management.

### 3.3. Metadata

Metadata can describe purpose, owner, expiration date, or scope of use. Metadata should not replace runtime configuration or contain secrets.

## 4. Base Profiles and Inheritance

A profile can inherit configuration from a base or parent profile. The child profile only needs to specify differing fields.

For example:

```text
profile base {
    http.port = 8080
    http.compression = true
    database.pool.min = 2
    database.pool.max = 20
    logging.level = INFO
}

profile development extends base {
    logging.level = DEBUG
    database.url = "jdbc:postgresql://localhost/dev"
}

profile production extends base {
    http.compression = true
    database.pool.max = 80
    logging.level = WARN
}
```

When `development` is selected, values from `base` are inherited and then `development`'s values are applied. `production` also inherits from `base`, with its own overrides.

### 4.1. Single-Level vs. Multi-Level Inheritance

Profiles can inherit directly from one parent or form a multi-level chain:

```text
base -> cloud -> production -> production-eu
```

Long chains reduce duplication but make it harder to trace where final values came from. Limit nesting depth or provide tooling to display the effective configuration alongside each field's provenance.

### 4.2. Detecting Inheritance Cycles

For example, `A extends B`, `B extends C`, `C extends A` forms a cycle. The resolver must detect cycles and report an error before merging. Never let results depend on traversal order.

### 4.3. Multiple Parent Profiles

Some systems allow composing multiple profiles, such as combining `cloud`, `region-eu`, and `production`. In such cases, precedence among parents must be defined. If two parents define the same field with different values, the system must report a conflict or apply a declared priority order.

### 4.4. Inheritance Is Not Copying

A child profile references the parent configuration via a composition model. When the base changes, the child profile's effective configuration can change as well. This must be accounted for during change reviews and version management.

## 5. Overlays and Precedence Order

Beyond inheritance, configuration is commonly assembled from multiple layers (overlays). A typical ordering:

```text
Built-in defaults
       |
       v
Application base
       |
       v
Environment profile
       |
       v
Deployment-specific values
       |
       v
Runtime environment variables
       |
       v
Effective configuration
```

This is only an example. A system may place secret resolution before or after overlays, or separate it into a distinct step. What matters is that precedence is clearly defined and tested.

### 5.1. Precedence Rules

Later sources can be defined to override earlier sources:

```text
defaults < base < profile < deployment < runtime
```

For example, base sets `logging.level = INFO`, the `production` profile sets `WARN`, and a runtime environment variable sets `ERROR`. The final result is `ERROR` if policy permits runtime overrides for that field.

### 5.2. Avoid Implicit Precedence

If precedence depends only on file read order, outcomes can vary by environment or filesystem ordering. Declare source lists and ordering explicitly.

### 5.3. Field-Level Precedence

Not every source has permission to override every field. For instance, the deployment layer may change endpoints without being allowed to change `security.requireTls`. Override permissions can be defined per section or per field.

### 5.4. Conflicts When Two Layers Define the Same Field

For security-sensitive fields or critical invariants, rather than silently picking the last source, the system can require explicit override declarations or report a conflict.

## 6. Activating Profiles

The runtime or deployment system must know which profile to apply. Activation mechanisms may include:

- Command-line flags such as `--profile production`.
- Environment variables such as `APP_PROFILE=staging`.
- JVM properties or runtime arguments.
- Settings in a deployment manifest.
- Application API or bootstrap code.
- Profiles selected by an orchestrator or hosting platform.

### 6.1. Explicit Profile Selection

For critical environments, select profiles explicitly rather than guessing from hostnames or IP addresses. Guessing breaks easily when applications run in containers, behind proxies, or in dynamic cloud topologies.

### 6.2. Default Profiles

A local default profile like `development` can be convenient during local runs. However, production should require explicit profile or deployment mode selection to avoid accidentally running with development settings.

### 6.3. One or Multiple Active Profiles?

Some applications allow only one primary environment profile; others allow composing multiple independent profiles, such as `production` together with `region-eu` and `feature-preview`.

If multiple profiles are permitted, define ordering, compatibility rules, and conflict handling. Never treat an active profile list as an unordered set if order affects the outcome.

### 6.4. Checking Non-Existent Profiles

If activating `prodution` is requested due to a typo, the runtime must not silently fall back to default. Report that the profile does not exist and list close matches if available.

## 7. Environment Variables and Deployment Parameters

Profiles often contain placeholders or expressions reading values from the runtime environment.

For example:

```text
profile production {
    database.url = env("DATABASE_URL")
    http.port = envInt("PORT", default = 8080)
    service.region = env("REGION", required = true)
}
```

Environment variables are useful for supplying deployment-time configuration without editing DSL files.

### 7.1. Required vs. Optional Parameters

A required parameter must have a value before the application starts. Optional parameters can have defaults.

```text
parameter DATABASE_URL: String required
parameter HTTP_PORT: Integer default 8080
```

Validation should detect missing required parameters before opening connections or producing side effects.

### 7.2. Type Conversion

Environment variables are typically strings. If the schema requires an integer, boolean, duration, or URI, the resolver must convert them and report errors on invalid values.

For example, `HTTP_PORT=abc` should generate a diagnostic identifying the parameter and expected type, rather than failing later in the networking layer.

### 7.3. Placeholders and Interpolation

A DSL may support referencing values inside strings:

```text
service.url = "https://${HOST}:${PORT}/api"
```

Specify whether interpolation runs during parsing, profile resolution, or runtime. If nested expressions are permitted, guard against reference cycles and support escaping literal `${...}` when plain text is intended.

### 7.4. Never Arbitrarily Log Environment Values

Environment variables may hold credentials or sensitive information. Diagnostics should report the missing or malformed variable name without printing secret values to logs.

## 8. Secrets and Sensitive Information

Production profiles may require database passwords, API tokens, private keys, or credentials. These values should never be written directly into DSL files stored in a repository.

Instead, profiles store references to a secret store:

```text
profile production {
    database.username = secret("prod/database/username")
    database.password = secret("prod/database/password")
    payment.apiKey = secret("prod/payment/api-key")
}
```

The runtime fetches values from a secret manager or deployment platform when authorized.

### 8.1. Secret References vs. Secret Values

DSL files hold only secret identifiers. Actual values are supplied at runtime or during a secure provisioning step. This allows reviewing configurations without exposing credentials.

### 8.2. Per-Environment Access Control

Production credentials should only be granted to production workloads. A development profile should never be able to access production secrets merely because they share the same configuration file.

### 8.3. Rotation

Secrets can be rotated. Runtimes need to specify whether secrets are fetched once at startup or refreshed periodically, how revocations are handled, and whether service restarts are needed.

### 8.4. Redaction

When displaying effective configuration, logs, or diagnostics, secret fields must be masked. Display `****` or simply report that the secret source resolved successfully.

### 8.5. Never Commit Secrets into Profiles

Even files named `production.local` or `secrets.yml` can be committed by mistake. Use a secret store, securely mounted files, or the platform's credential mechanism.

## 9. Profile Schemas and Validation

Profiles are structured configuration data and therefore need a schema. A schema describes allowed fields, types, cardinality, defaults, valid values, and cross-field relationships.

Conceptual schema example:

```text
ServiceConfig {
    port: Integer where 1 <= port <= 65535
    debug: Boolean
    requestTimeout: Duration
    database: DatabaseConfig
}

DatabaseConfig {
    url: URI
    poolSize: Integer where poolSize > 0
    username: String
    password: SecretReference
}
```

### 9.1. Type Checking

Values must match the required type. `poolSize = "ten"` must be rejected if the schema expects an Integer.

### 9.2. Required Fields

A production profile may require a database URL, TLS, and secret references. If a required field remains missing after merging all layers, validation must fail.

### 9.3. Ranges and Enums

Ports must fall within valid bounds; logging level might only accept `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`. Checks must run after placeholder resolution and merging.

### 9.4. Cross-Field Constraints

Some conditions span multiple fields:

- If `tls.enabled = true`, a certificate or certificate reference must be present.
- If `replicas > 1`, storage/session state must support sharing or replication.
- If `debug = true`, the production profile may forbid it.
- If retries are enabled, `maxAttempts` and `backoff` must lie within bounds.

These conditions should be expressed as validation rules rather than relying solely on documentation.

### 9.5. Unknown Fields

When a profile contains a field outside the schema, the system can reject it to catch typos, or allow an extension namespace. Silently ignoring unknown fields can mislead users into thinking a setting took effect when the runtime ignores it.

## 10. Effective Configuration

Effective configuration is the final result after:

1. Loading defaults and base configuration.
2. Selecting active profiles.
3. Applying parent profiles or overlays.
4. Resolving parameters and environment variables.
5. Resolving secret references according to permissions.
6. Converting types.
7. Validating schemas and invariants.

For example:

```text
base:       logging.level = INFO
production: logging.level = WARN
runtime:    LOG_LEVEL = ERROR

effective:  logging.level = ERROR
```

The result can be represented as an immutable configuration object for the application. If the runtime supports dynamic configuration updates, specify which parts can update and when changes take effect.

### 10.1. Inspecting Effective Configuration

CLI or IDE tools can display the final merged configuration. This helps verify why a particular value was chosen.

### 10.2. Value Provenance

Besides values, tools should display provenance:

```text
http.port = 8080
  source: base.dsl

logging.level = WARN
  source: profile production
  overrides: base.dsl
```

For secrets, show only the secret reference name or resolved status, never the contents.

### 10.3. Do Not Edit Effective Output Directly

Effective configuration is typically a computed artifact. When changes are needed, edit the base, profile, deployment parameter, or corresponding source and regenerate the result.

## 11. Profiles and Multi-Layered Configuration

Real-world systems may require more dimensions than just an environment name.

For example:

```text
environment = production
region = eu-west
tenant = acme
deployment = blue
```

These can be organized as layers:

- Base application profile.
- Environment profile such as `production`.
- Region profile such as `eu-west`.
- Tenant profile such as `acme`.
- Deployment slot such as `blue` or `green`.

### 11.1. Avoid Combinatorial Profile Explosion

Creating a separate profile for every combination of `environment × region × tenant × feature` causes the number of profiles to grow rapidly. Composition separates independent dimensions.

### 11.2. Compatibility Across Dimensions

Not every combination is valid. For example, `production` may disallow `debug-preview`; a region may not support a specific database engine. Declare constraints over profile combinations.

### 11.3. Multi-Dimensional Precedence

When multiple profiles provide the same field, an ordering rule is needed. You might specify environment before tenant, or tenant before region, depending on data ownership. Use a published rule inspectable in effective configuration.

## 12. Profiles and Feature Flags

Feature flags toggle functionality on or off. Profiles can provide per-environment defaults for flags:

```text
profile development {
    features.newCheckout = true
}

profile production {
    features.newCheckout = false
}
```

Feature flags differ from profiles: a profile selects a configuration group, whereas a flag is a value controlling a feature. Flags may be managed dynamically by a separate service and changed while the application runs.

### 12.1. Static Flags vs. Dynamic Flags

Static flags are determined at startup or deployment. Dynamic flags can be updated via a service without redeploying. The DSL must distinguish the two and never assume all flags reside in profile files.

### 12.2. Do Not Use Profiles to Replace Authorization

Disabling a feature in production is not a sufficient security control. Access rights must be enforced by runtime authorization policies. Feature flags only control intended visibility or execution of features.

## 13. Profiles and Deployment Environments

Profiles are used in deployment pipelines to produce configurations suited to the target environment.

Typical workflow:

```text
DSL source + profile files
          |
          v
Parse and validate
          |
          v
Select environment profile
          |
          v
Merge base and overlays
          |
          v
Resolve parameters/secrets
          |
          v
Validate effective configuration
          |
          v
Generate deployment artifacts
          |
          v
Deploy to target environment
```

### 13.1. Build Once, Configure per Environment

A helpful principle is building a single application artifact and supplying environment-specific configuration at deployment time. This minimizes differences between binaries tested in staging and run in production.

Not every system can completely separate build-time and runtime configuration. Some values must be compiled into artifacts; when so, document them clearly because they couple the artifact to the environment.

### 13.2. Promotion Across Environments

The same artifact can be promoted from test to staging to production. Profiles are selected at each step; avoid rebuilding different artifacts if the goal is validating the exact artifact bound for production.

### 13.3. Staging Parity

Staging should mirror key production characteristics such as service versions, database engines, TLS, and observability. Scale can be smaller, but differences should be documented.

### 13.4. Drift Detection

Configuration drift happens when actual running configuration diverges from the profile or desired declaration. Systems can compare desired configuration against runtime state and report differences. Distinguish permitted drift (such as autoscaling) from out-of-policy drift.

## 14. Profiles in Containers and Orchestration

In container environments, profiles can be activated via environment variables, command arguments, or manifests. Actual values are typically supplied through ConfigMaps, mounted files, or secret managers.

Conceptual manifest example:

```yaml
containers:
  - name: order-service
    image: example/order-service:1.4.0
    env:
      - name: APP_PROFILE
        value: production
      - name: PORT
        value: "8080"
```

The `production` profile is selected when the container starts. `PORT` can override the port if permitted by schema and policy.

### 14.1. ConfigMaps and Secrets

ConfigMaps or equivalent constructs fit non-sensitive settings. Secret resources or secret managers fit credentials. Never bake secrets into images or broadly shared plain-text manifests.

### 14.2. Read-Only Configuration

Applications should know which configuration sources are mounted read-only. If the runtime modifies profile files inside a container, changes can be lost when the container is recreated and make desired state hard to control.

### 14.3. Configuration Reloading

Profiles can be reloaded when files or secrets change. Define which components support reloading, how validation runs before applying, and behavior if the new configuration is invalid. Generally keep the old configuration if reload fails.

## 15. Security of Environment Profiles

Production profiles can control permissions, networking, credentials, and security behavior. Consequently, selecting and merging profiles represents a security boundary.

### 15.1. Least Privilege

Workloads should receive only the secrets and permissions needed for their tasks. Development profiles must not have access to production resources.

### 15.2. Forbid Dangerous Settings in Production

Policies can enforce rules such as:

- `debug` must be `false`.
- TLS is mandatory for external endpoints.
- Anonymous access is disallowed.
- Wildcard CORS is forbidden unless explicitly accepted by policy.
- Secrets must come from an approved secret manager.
- Logging must not record sensitive data.

These conditions should be validated automatically.

### 15.3. Profile Activation Must Be Protected

Users or services must not arbitrarily activate higher-privilege profiles. Permission to select the `production` profile or profiles with special capabilities must be governed by deployment pipelines and access policies.

### 15.4. Do Not Trust Profiles from Unverified Sources

Profiles fetched from external repositories, artifact stores, or APIs require source and version verification. If profiles can contain resolvers or code-executing expressions, allow only registered components with restricted permissions.

### 15.5. Auditing

Record which profile was activated, which version was used, who or which pipeline selected it, and the hash of the effective configuration. Never write secret values to audit logs.

## 16. Profile Changes and Runtime Reloading

Not every configuration field can be changed while an application is running.

Fields can be categorized as:

- **Startup-only:** ports, database pools, thread models, or runtime structures requiring a restart.
- **Reloadable:** logging levels, selected feature flags, or endpoint lists.
- **Dynamic external:** values queried from a configuration service or secret manager.

### 16.1. Classifying Reloadability

Schemas can mark fields as `startupOnly` or `reloadable`. If a profile changes a startup-only field, the deployment system must perform a restart or rolling update.

### 16.2. Validate Before Applying

The runtime should construct the new effective configuration, fully resolve it, and validate it beforehand. Transition to the new state only when the entire configuration is valid.

### 16.3. Atomic Swap

Create an immutable configuration snapshot and atomically swap the active reference. In-flight requests can continue using the old snapshot, while new requests use the new snapshot. This avoids reading a partially updated configuration.

### 16.4. Rollback

If a new configuration causes failures, the system can restore the prior snapshot or revert to a known-good profile version. Store versions/hashes to identify the exact state being restored.

## 17. Versioning and Managing Profiles

Profiles evolve alongside applications, schemas, and infrastructure. Manage versions or revisions so you know precisely which configuration was deployed.

### 17.1. Profile Versions

Attach version or revision IDs to profiles. When schemas change, older profiles may require migration or be marked incompatible.

### 17.2. Schema Compatibility

When renaming fields, changing types, or altering defaults, review existing profiles. CI can validate all sample profiles against new schemas to catch errors before deployment.

### 17.3. Immutable Release Configuration

For critical deployments, produce an immutable configuration artifact or snapshot per release. Subsequent changes create new revisions rather than silently altering the contents of an already-deployed revision.

### 17.4. Deprecation

Older profiles or fields can be marked deprecated with warnings and removal timelines. Avoid removing them immediately while live environments still depend on them.

## 18. Testing and Validating Profiles

Profiles should be tested both independently and in realistic configuration combinations.

Useful checks:

1. Parse and syntax validation of all profile files.
2. Schema validation for each profile.
3. Verifying parent profiles exist and have no inheritance cycles.
4. Checking conflicts across multiple parents or overlays.
5. Resolving all required parameters.
6. Verifying secret references have valid formats and permissions.
7. Validating cross-field constraints.
8. Checking that production profiles contain no dangerous debug settings.
9. Snapshot-testing effective configuration for each environment.
10. Verifying profile composition validity.
11. Testing reload and rollback if supported by the runtime.
12. Verifying the same artifact runs under target profiles.

### 18.1. Unit Tests for Merging

Verify that `base` plus `profile` yields the expected effective values. Tests should assert both inherited values and overridden values.

### 18.2. Profile Matrices

Across dimensions like environment, region, and tenant, build a matrix of supported combinations. You do not need to test every combination if the space is large; test individual dimensions and critical combinations, while enforcing validation against forbidden combinations.

### 18.3. Snapshot Tests

Effective configuration snapshots help catch unintended changes. Redact secrets before snapshotting so credentials are never saved in test artifacts.

### 18.4. Integration Tests

Start the service with a test profile, temporary database, and mock endpoints to confirm the application actually reads the right configuration and connects to the right resources.

### 18.5. Never Use Production Data in Tests

Tests should use dedicated secrets and data. Test profiles must never accidentally point to production databases or APIs.

## 19. Diagnostics for Profile Errors

When a profile is invalid, messages should pinpoint the profile name, field, source, and cause.

For example:

```text
Invalid value for profile "production":
  database.pool.max = "many"
Expected: Integer greater than 0
Source: profiles/production.dsl:12
```

Or:

```text
Cannot resolve required parameter "DATABASE_URL"
Profile: staging
Source: environment parameter declaration
```

Useful diagnostics should include:

- Relevant profile and field.
- Expected value or violated constraint.
- Configuration source that supplied the value.
- Any source that overrode an earlier value.
- Fix suggestions if applicable.

For secrets, never print the actual value. For conflicts, clearly show the sources providing differing values and which policy applied or was missing.

## 20. Comprehensive Example: Configuring an Application by Environment

Base profile:

```text
config orderService {
    http.port = 8080
    http.requestTimeout = 30s
    logging.level = INFO
    database.pool.min = 2
    database.pool.max = 20
    security.tlsRequired = true
    features.newCheckout = false
}
```

Development:

```text
profile development extends orderService {
    logging.level = DEBUG
    database.url = "jdbc:postgresql://localhost/orders_dev"
    database.pool.max = 5
    features.newCheckout = true
}
```

Staging:

```text
profile staging extends orderService {
    logging.level = INFO
    database.url = env("STAGING_DATABASE_URL", required = true)
    database.pool.max = 10
    observability.tracing = true
}
```

Production:

```text
profile production extends orderService {
    logging.level = WARN
    database.url = env("DATABASE_URL", required = true)
    database.username = secret("prod/orders/username")
    database.password = secret("prod/orders/password")
    database.pool.max = 80
    features.newCheckout = false
    security.tlsRequired = true
    security.debugEndpoints = false
}
```

When activating `production`, the system merges base with the profile, resolves the database URL and secret references, converts types, and validates constraints. Only upon success does it produce the effective configuration and start the service.

### 20.1. Example Invariants

- `http.port` must lie between `1` and `65535`.
- `database.pool.min` must not exceed `database.pool.max`.
- `database.url` must be a valid URI.
- Production must enable TLS.
- `security.debugEndpoints` must be `false` in production.
- Secrets must originate from approved sources.

If any invariant fails, the application should refuse to start or the deployment pipeline must halt before deploying.

## 21. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Duplicating full config per environment | Shared values gradually diverge | Use base profiles and overlays |
| Undefined precedence | Final values depend on accidental load order | Declare ordering and explicit policies |
| Defaulting to development in production | Services may run debug mode or wrong resources | Require explicit production profile |
| Writing secrets directly in files | Credentials may be committed or leaked in logs | Use secret references and secret stores |
| Skipping post-merge validation | Individual profiles valid, merged result broken | Validate effective configuration |
| Treating absent and null identically | Values unexpectedly cleared or retained | Define clear missing/null semantics |
| Allowing every field to be overridden | Less trusted layers can weaken security | Field-level policies and protected settings |
| Ignoring profile cycles | Resolver can loop infinitely or return unclear results | Validate the inheritance graph |
| Combinatorial profile explosion | Hard to understand and test | Compose across independent dimensions |
| No version management | Cannot reproduce deployed configurations | Store revisions and schema versions |
| Non-atomic reloads | Requests may see half-old, half-new config | Use snapshots and atomic swaps |
| Not tracking drift | Runtime diverges from desired state unnoticed | Compare effective profiles against runtime state |

## 22. Design Principles for Environment Profiles in a DSL

When designing a profile mechanism, apply the following principles:

1. **Separate base from environment differences.** Override only values that genuinely differ.
2. **Use stable profile names.** Clearly describe purpose and scope.
3. **Define inheritance and overlays.** Specify cycles, multiple parents, and precedence.
4. **Activate explicitly.** Never guess `production` from hostnames or unstable conditions.
5. **Distinguish absent, null, and default.** Each state must have clear semantics.
6. **Use typed parameters.** Convert and validate environment variables before runtime consumption.
7. **Reference secrets safely.** Never store credentials directly in repositories.
8. **Validate effective configuration.** Check both individual fields and cross-field invariants.
9. **Protect sensitive fields.** Do not let less-trusted overlays override security policies.
10. **Maintain provenance.** Trace final values back to their file, profile, or runtime parameter.
11. **Manage versions and drift.** Reproduce deployed configurations and detect divergence.
12. **Design controlled reloads.** Validate first, apply atomically, and support rollback when needed.
13. **Test the profile matrix.** Cover environments and supported combinations.
14. **Keep artifacts and configuration separate when possible.** The same binary can be configured differently at deployment.

## 23. Conclusion

Environment profiles are named configuration sets used to adapt an application to `development`, `test`, `staging`, `production`, or other deployment dimensions. In configuration DSLs, profiles commonly combine with base configurations, inheritance, and overlays to avoid duplicating full setups.

A reliable profile system clearly specifies activation, precedence ordering, missing/`null` value semantics, environment parameters, secret references, and post-merge validation. Effective configurations should be inspectable, traceable to their origins, versioned, and validated before the application or deployment system consumes them.

When profiles are managed as part of the deployment contract, teams can promote the same artifact across environments, prevent misconfigurations, protect credentials, and accurately reproduce released states. Crucially, every environment difference should be declared intentionally, validated automatically, and remain explainable.
