# Environment Defaults in Configuration DSLs

A DSL (*Domain-Specific Language*) used to configure systems typically needs to run across multiple environments such as development, test, staging, and production. These environments may share the same configuration structure while differing in endpoints, resource counts, log levels, timeouts, or enabled features. If authors had to redeclare every value for each environment, configurations would become verbose, hard to maintain, and prone to divergence.

**Environment defaults** are values used by the system when a configuration does not specify a concrete value for an attribute in a given environment. They keep configurations concise, provide sensible choices when declarations are omitted, and enable different policies per environment.

For example, a service declaration DSL might allow:

```text
service "catalog" {
    image = "catalog:v3"
}
```

If the schema specifies that `replicas` defaults to `1` in development and `3` in production, the system can complete the configuration once the environment is determined. The author does not need to repeat the value to use the default.

Default values must be designed clearly. Users must know which value is applied, where it comes from, when another value overrides it, and how to inspect the effective configuration before deployment.

## 1. Why Are Environment Defaults Needed?

A configuration typically contains both shared values and environment-dependent values.

For example:

- Development might enable debug logging and use a mock service.
- Test might use a temporary database, short timeouts, and fixture data.
- Staging might resemble production while using smaller resource allocations.
- Production might enforce strict security, restricted permissions, and redundancy settings.

If every value had to be declared explicitly, users would have to repeat many fields that do not genuinely differ. If a configuration lacks sensible defaults, users might accidentally run with empty or unsafe values.

Environment defaults help:

1. Reduce repetitive configuration.
2. Provide sensible initial values for each environment.
3. Establish consistency across projects.
4. Keep configurations concise and readable.
5. Separate shared values from per-environment differences.
6. Clarify policy when an attribute is undeclared.
7. Support checking and displaying effective configuration.

Defaults do not replace explicitly specifying critical values. For high-impact fields such as production endpoints, credentials, access permissions, or data deletion policies, the system may require explicit declaration rather than automatically choosing a default.

## 2. Distinguishing Environment, Profile, and Default

These three concepts are often used together, yet they have distinct meanings.

An **Environment** is the deployment or execution target, such as `development`, `test`, `staging`, or `production`. It typically determines which services, resources, and policies are in use.

A **Profile** is a named group of settings that can be enabled to alter behavior. For example, a `debug` profile may raise log verbosity; a `performance` profile may enable caching or adjust limits.

A **Default** is the value chosen when no more specific declaration exists according to configuration resolution rules.

An environment may activate multiple profiles. For example, `staging` may enable both the `observability` and `performance` profiles. Defaults may originate from the shared schema, an environment, or a profile.

| Concept | Question Answered | Example |
|---|---|---|
| Environment | Where is the configuration running? | staging |
| Profile | Which group of behaviors is enabled? | debug, performance |
| Default | Which value is used when undeclared? | timeout = 30s |

Profile names should not completely replace environments if the two concepts have different lifecycles and ownership permissions. Separating them keeps configuration extensible.

## 3. Sources of Default Values

Defaults can come from multiple places. The DSL must define which sources are allowed to supply values and how they are combined.

Common sources:

1. **Language built-in defaults:** default values defined directly in the language or runtime.
2. **Schema defaults:** values specified by a resource's or attribute's schema.
3. **Project defaults:** shared configuration for the repository or project.
4. **Environment defaults:** values specific to development, test, staging, or production.
5. **Profile defaults:** values supplied when a profile is activated.
6. **User defaults:** user or workspace preferences.
7. **Command-line overrides:** values passed when invoking the tool.
8. **Environment variables:** values injected from the process environment.
9. **External configuration:** configuration fetched from a service or configuration store.

Not every DSL needs all of these sources. The more sources there are, the stronger the need for clear precedence rules and tooling to explain effective values.

### Do Defaults Belong to Schema or Deployment?

A schema may define language-level defaults, such as an attribute `retryCount` defaulting to `0`. Deployment configuration may define environment-specific values, such as a production timeout of `45` seconds.

The two categories should be distinguished:

- Defaults representing the inherent meaning of an attribute in the DSL.
- Defaults depending on the deployment environment.

If they are merged without clear rules, a deployment change could inadvertently alter the semantics of a DSL program across all environments.

## 4. Precedence Rules – Which Source Wins?

When the same attribute is declared in multiple sources, the system must know which value takes precedence.

An example order from lowest to highest priority:

```text
Built-in default
    < Schema default
    < Project default
    < Environment default
    < Profile override
    < Explicit configuration
    < Command-line override
```

The order above is only one design choice, not a mandatory rule for all DSLs. Another system might place profiles before environments or forbid certain sources from overriding others. What matters is that the ordering is documented and consistent across the CLI, editor, CI, and runtime.

For example, if the schema specifies a default `timeout` of `20s`, the `staging` environment specifies `40s`, and the service-specific configuration specifies `60s`, the final value depends on precedence.

| Source | timeout |
|---|---:|
| Schema default | 20s |
| Staging default | 40s |
| Service config | 60s |
| Effective value under example order | 60s |

### Do Not Rely on File Read Order

If two configuration files both declare an attribute, the outcome should not depend on filesystem traversal order or arbitrary collection order. Sources and precedence must be explicitly represented in the configuration model.

### Conflicts Must Be Detected

Some systems prohibit overrides between specific sources. For example, a security policy may mandate TLS and prevent project config from disabling it. In this case, a value is not merely selected by order; the validator must report that the override violates policy.

## 5. Undeclared, Null, and Empty Values

One of the most important decisions in a configuration DSL is distinguishing the states of an attribute.

- **Absent:** the attribute does not appear.
- **Null:** the attribute is declared with the value `null`.
- **Empty:** the attribute has an empty value, such as an empty string or empty list.
- **Explicit value:** the attribute has a concrete value.

For example:

```text
service "catalog" {
    # replicas absent
}

service "worker" {
    description = null
}

service "batch" {
    tags = []
}

service "api" {
    replicas = 4
}
```

These states are not necessarily equivalent.

A common rule set:

- Absent: use default.
- Null: clear an inherited value or indicate absence of a value, if allowed by schema.
- Empty: preserve an intentional empty value.
- Explicit value: use the declared value.

If the DSL treats `null` the same as `absent`, users cannot intentionally clear an inherited value. If it treats `empty` the same as `absent`, users cannot declare an empty list to disable a group of options.

The schema must clearly define nullability and absent/empty handling for each attribute.

## 6. Shared Defaults vs. Environment-Specific Defaults

A configuration often defines shared values first, which specific environments then override.

Illustrative example:

```text
defaults {
    logLevel = "info"
    replicas = 1
    timeout = 30s
}

environment "development" {
    logLevel = "debug"
    replicas = 1
}

environment "production" {
    logLevel = "warn"
    replicas = 4
    timeout = 60s
}
```

When `development` is selected, the system combines the shared defaults with the `development` overrides. When `production` is selected, it combines the shared defaults with the `production` overrides.

| Attribute | Shared Default | Development | Production |
|---|---|---|---|
| logLevel | info | debug | warn |
| replicas | 1 | 1 | 4 |
| timeout | 30s | 30s | 60s |

This organization lets environments declare only differences. However, shared defaults should not contain production-specific endpoints or credentials. Sensitive values should be supplied by a secret manager or deployment system.

## 7. Configuration Inheritance and Merge Semantics

A DSL may allow an environment configuration to inherit from shared configuration or another environment.

For example:

```text
environment "staging" extends "production" {
    replicas = 2
    logLevel = "info"
}
```

If `staging` inherits from `production`, it receives production's values and overrides `replicas` and `logLevel`.

Inheritance requires merge rules for each data type.

### Scalar Values

For numbers, booleans, strings, or enums, the common approach is that the value in the higher-priority layer replaces the lower-priority one.

### Nested Objects

For nested objects, there are two common options:

- Replace the entire object.
- Deep merge each child attribute.

For example, if the parent declares `resources` containing `cpu` and `memory`, and the child specifies only `cpu`, deep merge retains `memory` from the parent. Replacing the entire object could leave `memory` absent or cause it to fall back to a different default.

The DSL must choose and document consistent semantics.

### Lists

Lists can be:

- Replaced completely.
- Appended to.
- Merged by key.
- Deduplicated by rule.
- Modified to remove items via dedicated syntax.

Do not default to appending merely because the data is a list. For allowlists or firewall rules, appending can inadvertently widen permissions.

### Merge Strategy per Field Type

A schema can declare a specific merge strategy for each attribute:

| Attribute Type | Example Strategy |
|---|---|
| String/number/boolean | Replace |
| Nested object | Deep merge |
| Ordered list | Replace or append as declared |
| Set | Union or replace |
| Map | Merge by key |
| Security policy | Restrict-only or explicit approval |

## 8. Detecting Inheritance Cycles

If environment A inherits from B and B inherits from A, resolution will never terminate.

For example:

```text
environment "development" extends "test" {}
environment "test" extends "staging" {}
environment "staging" extends "development" {}
```

The resolver must detect cycles in the inheritance graph and return a diagnostic identifying the cycle chain. It should never continue with a partial merge and return an indeterminate configuration.

If multiple parents are permitted, the merge order must be defined and cycle detection must cover the entire graph rather than a single branch.

## 9. Profiles and Configuration Composition

Profiles enable toggling a group of settings based on intended usage.

For example:

```text
profile "observability" {
    tracing = true
    metrics = true
    logLevel = "debug"
}

profile "performance" {
    cacheEnabled = true
    workerCount = 8
}
```

An environment can enable both profiles. If two profiles override the same attribute, the system must define an ordering or report a conflict.

Rules that can be applied include:

- Profiles are explicitly ordered.
- Profiles cannot override protected attributes.
- Conflicting profiles produce a diagnostic.
- A profile may require another profile.
- Profiles are only allowed in permitted environments.

Avoid letting profile order depend on non-deterministic set or map iteration order.

## 10. Environment Variables and External Overrides

Many systems use environment variables to pass configuration from the deployment platform into the runtime.

For example:

```text
APP_LOG_LEVEL=warn
APP_TIMEOUT=45s
APP_REGION=ap-southeast
```

A DSL can support mapping environment variables to attributes. However, reading environment variables directly from arbitrary places makes programs hard to reproduce and hard to test.

A cleaner design uses a configuration resolver step that reads environment variables according to the schema and converts them into typed values before DSL execution.

### Naming Conventions

Dedicated prefixes can prevent collisions with host variables. For example, `APP_TIMEOUT` maps to `service.timeout`.

### Controlling Override Sources

Not every environment variable should be allowed to override every attribute. Schemas can mark certain fields as configurable only by the deployment controller or secret provider.

### External Configuration Stores

If configuration comes from an external service, its version or revision must be recorded. If the store changes between resolution and execution, execution could end up with an inconsistent combination of values.

## 11. Type Checking and Converting Default Values

Defaults must match the data type of the attribute.

For example:

```text
schema Service {
    replicas: Integer = 1
    enabled: Boolean = true
    timeout: Duration = 30s
    region: String
}
```

If an environment default assigns `replicas = "three"`, the resolver must report a type error. Arbitrary strings should never be silently coerced into numbers.

### Typed Defaults

Values should be parsed into the schema's internal types before merging. This prevents comparing strings with numbers or handling units inconsistently.

For example, `30s` and `30000ms` may both represent the same Duration if the DSL defines that equivalence. The resolver should normalize them into a unified representation.

### Conversion Rules

Only perform explicitly specified conversions. Do not guess whether a raw number represents seconds or milliseconds, or assume the string `"false"` always means Boolean `false` in every context.

### Post-Merge Validation

Even if each individual source is valid, the merged result can violate constraints. For instance, `replicas` in development is `1`, in production is `4`, while a global policy requires a maximum of `3`. Effective configuration must be validated after all defaults and overrides are applied.

## 12. Safe Defaults and Security-Sensitive Settings

A convenient default can introduce risk if it grants overly broad permissions.

Examples:

- TLS disabled by default.
- Public access enabled.
- Logging containing sensitive data.
- Excessive retries overloading systems.
- Infinite timeouts.
- CORS allowing all origins.
- Service account running with administrative privileges.

For security-sensitive attributes, prefer safe defaults or require explicit declarations.

### Fail Closed

**Fail closed** means that when information is missing or cannot be verified, the system denies the operation rather than granting access.

For example, if a resource access policy cannot be determined, the runtime should deny access. It should not default to allowing access just so the configuration can run.

### No Defaults for Secrets

Passwords, API tokens, and private keys should never have default values stored in the DSL or source repository. They must be supplied from a secret manager or secure credential mechanism.

### Environment Defaults Do Not Relax Authorization Checks

Development may permit debug endpoints or mock services, but that does not mean production may bypass authorization or TLS.

## 13. Resolving Configuration into Effective Configuration

Runtimes typically require a **configuration resolution** step to combine sources into a final configuration.

The process may include:

1. Reading the DSL configuration and schema.
2. Identifying the selected environment.
3. Loading project defaults.
4. Loading environment defaults.
5. Loading enabled profiles in order.
6. Applying explicit values from the configuration.
7. Applying permitted overrides from CLI or deployment.
8. Parsing and normalizing data types.
9. Checking policies and constraints.
10. Creating an immutable effective configuration for execution.

This result is commonly called the **effective configuration** or resolved configuration.

### Why a Separate Resolution Step Is Needed

If each component looked up defaults on its own when reading an attribute, different parts of the runtime might use different values. One component might read an environment variable while another uses a schema default.

A centralized resolver ensures all consumers receive the same result, the same precedence, and the same source metadata.

## 14. Explaining Where Effective Values Originate

When users see `timeout = 60s`, they may need to know why that value was chosen.

The resolver should retain provenance or source metadata for each field:

```text
Effective value:
  service.timeout = 60s

Resolved from:
  source: environment "production"
  overridden by: service block
  schema default: 30s
```

Provenance information helps:

- Explain why a value differs from shared defaults.
- Track down unintended overrides.
- Investigate configurations across environments.
- Support reviews and audits.
- Detect values overridden without the user's knowledge.

A CLI can provide a command similar to:

```bash
dslc config explain service.timeout --environment production
```

The command name is illustrative. Real tooling should display the final value, source, precedence, and superseded overrides.

## 15. Validating Configuration Before Execution

Do not wait until runtime accesses a field to discover an invalid default value.

Supported modes can include:

- **Parse:** syntax checking.
- **Validate:** schema, type, and constraint checking.
- **Resolve:** computing the effective configuration.
- **Explain:** explaining the origin of each value.
- **Plan/Dry run:** displaying projected changes without executing side effects.

For example:

```text
dslc validate config.dsl --environment staging
dslc config resolve config.dsl --environment staging
dslc config explain replicas --environment staging
```

CI can run `validate` and `resolve` across every supported environment. This catches cases early where a default is valid in development but invalid in production.

## 16. Consistency and Reproducibility

Two DSL runs can produce different results if defaults change over time, by host environment, or by schema version.

To reproduce an execution, record:

- Environment name.
- Schema version.
- DSL version.
- Runtime version.
- Profile list and order.
- Configuration sources and revisions.
- Explicit overrides.
- Resolved effective values or their hash.
- Locale, timezone, and other influencing factors if applicable.

### Configuration Snapshots

One approach is creating an immutable snapshot when execution starts. Components within that run all read from the same snapshot instead of reloading defaults mid-run.

If an external configuration store updates while execution is running, the current run still uses the captured snapshot. Subsequent runs can pick up the new revision.

### Avoid Host Machine Dependencies

Do not use the running machine's hostname, user profile, or arbitrary environment variables as implicit defaults. If such a value affects the outcome, bring it into the execution context and record it explicitly.

## 17. Defaults and Immutable Configuration

After resolution and validation, the effective configuration should generally be frozen or treated as immutable throughout execution.

This ensures:

- All components read the exact same values.
- No thread mutates configuration while another thread uses it.
- Bugs are easier to reproduce.
- Auditing is straightforward.
- Defaults are not recalculated differently at different points in time.

If the application supports configuration reloading, create a new snapshot and route new executions to it. Never silently change values mid-transaction or mid-workflow unless semantics explicitly allow it.

## 18. Full Example: Configuring a Service by Environment

Suppose the DSL has the schema:

```text
schema Service {
    replicas: Integer = 1
    logLevel: LogLevel = "info"
    timeout: Duration = 30s
    tlsEnabled: Boolean = true
}
```

Shared and environment configurations:

```text
defaults {
    replicas = 1
    logLevel = "info"
    timeout = 30s
    tlsEnabled = true
}

environment "development" {
    logLevel = "debug"
    timeout = 10s
}

environment "production" {
    replicas = 4
    logLevel = "warn"
    timeout = 60s
}
```

Service declaration:

```text
service "catalog" {
    image = "catalog:v3"
    replicas = 6
}
```

If precedence allows the `service` block to override environment defaults, the result might be:

| Attribute | Development Value | Production Value |
|---|---|---|
| replicas | 1 | 6 |
| logLevel | debug | warn |
| timeout | 10s | 60s |
| tlsEnabled | true | true |

In this example, the `service` block overrides `replicas = 1` or `replicas = 4` with `6`. If production policy caps `replicas` at `5`, the validation step must reject the effective configuration. Precedence determines which value is chosen; policy determines whether that value is allowed.

## 19. Migration When Changing Defaults

Changing a default can alter program behavior even when users do not modify their DSL files.

For instance, a previous schema version had a default `timeout` of `30s`, and the new version changes it to `60s`. Configurations that omit `timeout` automatically receive the new value.

This change can affect production.

When changing defaults:

1. Identify configurations relying on implicit values.
2. Assess impacts on latency, cost, and semantics.
3. Clearly document the change in release notes.
4. Consider issuing deprecation warnings for upcoming default changes.
5. Potentially require users to declare an explicit value if existing behavior must be preserved.
6. Version the schema or configuration contract when needed.
7. Provide tooling to explain values before and after migration.

### Defaults and Backward Compatibility

If older programs omit a field, changing its default can alter their behavior. Therefore, backward compatibility must account for both explicit values and implicitly applied defaults.

## 20. Testing Environment Defaults

CI and test suites should verify defaults for each environment, not only configurations with explicit values.

Useful test categories:

- Field omitted: correct default is applied.
- Field declared: explicit value wins per precedence.
- Environment override: correct value per environment.
- Profile override: ordering and conflicts are handled.
- Null, absent, and empty: properly distinguished.
- Inheritance: scalars, objects, and lists merge per schema.
- Cycles: inheritance cycles are detected.
- Type mismatch: diagnostic is returned.
- Policy violation: unsafe values are rejected.
- External overrides: only permitted sources apply.
- Snapshot: a single execution uses a consistent resolved configuration.

Example test table:

| Input | Environment | Expected Effective Value |
|---|---|---|
| replicas omitted | development | 1 |
| replicas omitted | production | 4 |
| replicas = 2 | production | 2 if allowed by policy |
| replicas = 8 | production | Validation error if max is 5 |

Tests should verify both the effective value and its provenance when provenance is part of the contract.

## 21. Observing and Managing Effective Configuration

A well-operated system should provide a way to inspect resolved configuration without exposing secrets.

Displayable details include:

- Final values.
- Source of defaults or overrides.
- Selected environment and profiles.
- Schema version.
- Ignored or deprecated fields.
- Warnings about redundant overrides.
- Snapshot hash or revision.

For secrets, display only status such as "provided by secret provider" or an allowed reference name, never the raw content.

Auditing can record who changed a default, in which source, at what time, and at which revision. This is useful when production configuration changes unexpectedly.

## 22. Common Pitfalls

**Undefined precedence.** Users do not know which source wins when multiple files declare the same field. Publish the ordering and detect conflicts.

**Treating absent, null, and empty identically.** Users cannot intentionally clear inherited values or set an empty list. Define distinct semantics.

**Merging all objects and lists the same way.** Appending lists can unexpectedly widen permissions; replacing objects can drop other attributes. Tie merge strategies to the schema.

**Using unsafe security defaults.** For example, disabling TLS or enabling public access just to get a configuration running. Sensitive fields should fail closed or require explicit values.

**Putting secrets in source defaults.** Secrets can be committed, logged, or exposed in resolved configs. Use a secret provider and scoped credentials.

**Reading environment variables in scattered places.** Components may observe different values. Use a centralized resolver and snapshots.

**Skipping post-merge validation.** Individual sources may be valid while the merged result violates constraints. Validate the effective configuration.

**Inheritance without cycle detection.** The resolver may loop infinitely or return indeterminate results. Check the graph before merging.

**Changing defaults without compatibility review.** Legacy configurations can change behavior without modifying source. Version schemas and communicate migrations.

**Not recording value provenance.** Hard to investigate why production uses a value different from the schema. Store provenance and provide an `explain` command.

**Recomputing defaults mid-execution.** Components may read different snapshots. Resolve once and use immutable configuration.

## 23. Process for Designing Environment Defaults

When building a configuration DSL, you can proceed in this sequence:

1. List attributes and data types in the schema.
2. Classify which fields have defaults and which require explicit declaration.
3. Identify default sources: schema, project, environment, profile, or deployment.
4. Define precedence and non-overridable sources.
5. Specify semantics for `absent`, `null`, `empty`, and `explicit value`.
6. Define merge strategies for scalars, objects, maps, and lists.
7. Detect cycles in inheritance and profile dependencies.
8. Parse and normalize typed values before merging.
9. Resolve configuration into an effective configuration.
10. Validate constraints and security policies after merging.
11. Record provenance for each value.
12. Create an immutable snapshot for execution.
13. Provide `validate`, `resolve`, and `explain` commands.
14. Write tests for each environment and override scenario.
15. Manage migrations when defaults or schemas change.

## 24. Self-Check Questions

1. What are environment defaults and why do configuration DSLs need them?
2. How does an environment differ from a profile?
3. What sources can defaults come from?
4. What problem does precedence solve when multiple sources declare the same field?
5. Distinguish `absent`, `null`, `empty`, and `explicit value`.
6. Why should merge strategies differ across scalars, objects, and lists?
7. How do you detect cycles in environment inheritance?
8. In what ways can conflicting profiles be handled?
9. Why should environment variables be resolved through a schema instead of read ad hoc everywhere?
10. What roles do typed defaults and post-merge validation play?
11. Why do security-sensitive settings need safe defaults or explicit declarations?
12. How should secrets be supplied to the runtime?
13. How do effective configuration and provenance assist incident investigation?
14. How do immutable snapshots support reproducibility?
15. How can changing a default affect backward compatibility?
16. What tests should be written for environment defaults?
17. Why should defaults not be recomputed across multiple components during the same execution?
18. Design defaults for `development`, `staging`, and `production` of a service DSL, specifying precedence, merge strategies, validation, and how to explain effective values.

Environment defaults allow a configuration DSL to be reused across environments while still expressing necessary differences clearly. When precedence, inheritance, data types, validation, security, and provenance are defined consistently, users can understand exactly which configuration will apply before execution or deployment.
