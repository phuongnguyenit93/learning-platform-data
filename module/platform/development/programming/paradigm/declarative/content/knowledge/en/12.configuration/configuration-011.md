# When Configuration Evolves Into a Language Requiring a Clear Contract

A configuration file may start as a few name-value pairs. As a system grows, configuration acquires data types, nested structures, defaults, references, expressions, compatibility rules, and multiple deployment environments. At that point, configuration is no longer a simple note: it becomes a declarative language that the application must read, validate, interpret, and maintain under a clear contract.

A good configuration contract answers questions such as: which fields are permitted, what are their data types, which fields are required, which values are valid, when defaults apply, how two configuration sources combine, where errors are reported, and whether new versions can read old files.

This article treats configuration as a small language within declarative systems. We will distinguish syntax, schema, and semantics; design types and validation; handle defaults, merges, environments, and secrets; and discuss versioning, migration, testing, and the boundary between declaration and execution.

## 1. From Parameter File to Configuration Language

A simple configuration:

~~~yaml
service:
  name: catalog
  replicas: 3
  enabled: true
~~~

At first glance, this looks like plain data. Yet the application must know:

- Which fields belong to the `service` object.
- Whether `name` is a string and whether it may be empty.
- Whether `replicas` is a positive integer.
- Whether `enabled` is a Boolean.
- Which value applies if `replicas` is omitted.
- Whether undeclared fields are rejected or ignored.
- Whether configuration may reference environment variables or secret files.
- What meaning the values carry for the runtime.

These rules form the contract of the configuration language.

### 1.1. What does configuration describe?

In declarative programming, configuration typically describes one of the following types of information:

- **Parameters:** timeouts, ports, worker counts.
- **Structure:** which components exist and relationships between them.
- **Policies:** access limits, retries, retention.
- **Desired state:** replica counts, required resources, features to enable.
- **Processing rules:** conditions, mappings, or expressions interpreted by the system.

Authors declare values or conditions; the program reading configuration decides how to validate and execute them.

### 1.2. Why is a contract necessary?

Without a contract, the exact same file can be interpreted differently by two application versions. A misspelled field may be silently ignored; a string may be coerced into a number under unexpected rules; a default may be applied at multiple layers with unpredictable outcomes.

A contract helps:

- Define valid inputs.
- Detect errors early and pinpoint exact locations.
- Keep behavior consistent across environments.
- Separate configuration data from application logic.
- Manage changes and version compatibility.
- Generate documentation and tooling support from schemas.

## 2. Three Layers: Syntax, Schema, and Semantics

A configuration language should be examined across three distinct layers.

### 2.1. Syntax

Syntax specifies how text is written and parsed into a data structure.

YAML example:

~~~yaml
server:
  host: 127.0.0.1
  port: 8080
~~~

A YAML parser checks indentation, colons, strings, lists, and structures per YAML rules. A syntactically invalid file may fail to parse into an object.

### 2.2. Schema and data types

A schema defines structure and data constraints:

- `server` must be an object.
- `host` must be a string.
- `port` must be an integer.
- `port` falls within the valid range.
- Certain fields are required.
- Additional fields may be rejected.

A file with valid YAML syntax can still fail schema validation—for example, when `port` has a text string instead of an integer.

### 2.3. Semantics

Semantics explain what configuration values mean to the application.

Examples:

- `port = 8080` means the application listens on port 8080.
- `replicas = 3` means the system aims to maintain three replicas.
- `timeout = 5s` means an operation may wait at most five seconds as defined by the consuming component.

A schema can verify `timeout` is a valid string, yet only semantic documentation specifies units, scope of application, and timeout expiration behavior.

~~~mermaid
flowchart TD
    A["Configuration text"] --> B["Parser: syntax check"]
    B --> C["Structured data"]
    C --> D["Schema: type and shape check"]
    D --> E["Normalized values"]
    E --> F["Semantic validation"]
    F --> G["Effective configuration"]
    G --> H["Application / controller interpretation"]
~~~

Never collapse all three layers into one "config invalid" error. Each layer has different root causes and fixes.

## 3. Choosing a Format Does Not Mean Choosing Semantics

YAML, JSON, and TOML are data representation formats. They differ in syntax and features, yet a format itself does not define business meaning for fields.

| Format | Characteristics | Appropriate when |
|---|---|---|
| JSON | Clear structure, easy cross-system exchange, no comments in core JSON standard | APIs, machine-readable configuration files |
| YAML | Human-readable, supports nested structures and comments | Manifests, operational configuration |
| TOML | Clean syntax for sections and typed values | Application config, developer tools |
| HCL | Expressive syntax for config and expressions, supports blocks and arguments | Declarative infrastructure, configuration DSLs |

Format determines representation. Schema and contract documentation determine which data is valid. Runtime determines how that data is used.

### 3.1. A value can differ in type across formats

YAML example:

~~~yaml
enabled: true
port: 8080
name: catalog
~~~

In JSON:

~~~json
{
  "enabled": true,
  "port": 8080,
  "name": "catalog"
}
~~~

Both express Booleans, numbers, and strings. However, parsers and coercion rules vary across formats. Never rely on YAML's implicit scalar typing for ambiguous values; use schemas and explicit data types.

### 3.2. Formats may support features that alter the language surface

Some YAML parsers support anchors, aliases, or extended tags. Some configurations also introduce templates or custom expressions. These features increase expressiveness, yet also increase complexity in review, validation, and security.

Decide explicitly which features belong to the supported contract. Not every syntax construct accepted by a parser library should be accepted by the application.

## 4. Designing a Schema: Fields, Types, and Requiredness

A schema is a machine-readable description of data shape. It can define:

- Object, array, string, number, integer, Boolean, or null.
- Required fields.
- Minimum/maximum values.
- String lengths.
- Allowed value sets.
- Nested structures.
- Format patterns such as email, URI, or duration.
- Whether additional fields are permitted.

Basic JSON Schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["service"],
  "properties": {
    "service": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "replicas"],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1
        },
        "replicas": {
          "type": "integer",
          "minimum": 1,
          "maximum": 20
        },
        "enabled": {
          "type": "boolean",
          "default": true
        }
      }
    }
  }
}
~~~

This schema describes `service` as an object, requires `name` and `replicas`, bounds `replicas` from 1 to 20, and records `default: true` metadata for `enabled`. Per JSON Schema, the `default` keyword is an annotation; validators are not required to insert that value into data automatically. The application or a normalization step must explicitly materialize defaults if the runtime should receive `true` when the field is omitted.

### 4.1. Required differs from non-null

A field being required to appear does not automatically mean `null` is accepted (or vice versa—actually here: requiring appearance does not mean null is accepted as a string).

Example:

~~~json
{
  "type": "object",
  "required": ["region"],
  "properties": {
    "region": {
      "type": "string"
    }
  }
}
~~~

`region` must appear and must be a string. A `null` value is invalid because `null` is not a string. If a schema permits `null`, declare a union type or equivalent construct per the JSON Schema version.

### 4.2. Unknown fields: strict or permissive?

There are two common policies:

- **Strict:** reject fields not declared in the schema.
- **Permissive:** allow additional fields or ignore unrecognized fields.

Strict catches typos such as `replica` instead of `replicas`. Permissive helps when multiple versions or plugins extend configuration, yet can mask typing errors.

A balanced approach is keeping core fields strict while permitting extensions under an explicit namespace:

~~~yaml
service:
  name: catalog
extensions:
  monitoring.example.com:
    scrape_interval: 15s
~~~

The contract should define who may declare extensions, how extensions are validated, and how naming conflicts are avoided.

## 5. Defaults and Explicit Values

Defaults are values the system uses when authors omit a field. Defaults keep configuration concise, yet can surprise operators if applied inconsistently.

Example:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
~~~

If `timeout` is omitted, the application may use 5 seconds. Yet state clearly:

- Does the default live in the schema, parser, application, or controller?
- Are defaults applied before or after merging?
- Can users set `null` to suppress a default?
- When a default changes in a new version, does old configuration change behavior?

### 5.1. Distinguishing absent, `null`, and empty

These three states should not be collapsed into one:

| State | Example | Possible meaning |
|---|---|---|
| Absent | No `timeout` field | Use default or inherit |
| Null | `timeout: null` | Unconfigured, clear value, or invalid |
| Empty | `timeout: ""` or empty list | Empty value has dedicated meaning or is invalid |

Schemas and applications must define each field explicitly. For instance, an empty middleware list might mean disabling all middleware, whereas absent might mean using the default list.

### 5.2. Defaults can change behavior across versions

If version 1 defaults `timeout` to 5 seconds and version 2 changes it to 30 seconds, the configuration file has not changed yet runtime behavior changes.

Defaults are therefore part of the versioned contract. Changing a default should be reviewed like a behavior change, noted in release notes, and tested for compatibility.

### 5.3. Materialize defaults at one well-defined point

Especially with JSON Schema, the `default` keyword does not alter the validated instance automatically. It supplies metadata for docs or tooling; inserting values is the responsibility of the application or a separate processing step. Validators with extensions that auto-insert defaults exhibit tool-specific behavior; never assume every validator does this.

A controllable implementation:

1. Parse raw data.
2. Validate what the user explicitly declared.
3. Apply defaults under a single policy.
4. Produce normalized/effective configuration.
5. Re-validate required invariants.
6. Pass normalized configuration to the runtime.

Downstream components then never have to guess defaults independently.

## 6. Multi-Layered Validation

A configuration valid in syntax and schema can still violate business or environmental rules.

### 6.1. Syntax validation

Check whether text can be parsed:

- Does YAML have valid indentation?
- Does JSON have valid commas and braces?
- Does TOML have valid sections?

### 6.2. Schema validation

Check structure and types:

- Are required fields present?
- Are data types accurate?
- Are counts within bounds?
- Are enums within allowed sets?
- Are unknown fields rejected?

### 6.3. Semantic validation

Check meaning and relationships across fields:

- `min_workers` does not exceed `max_workers`.
- If TLS is enabled, certificate and key must be supplied.
- Read-only mode must not enable write endpoints.
- Two ports must not collide when binding on the same address.
- Retry count and backoff must be compatible.

Example:

~~~yaml
workers:
  min: 8
  max: 4
~~~

Both values are positive integers and may pass schema checks, yet the configuration is semantically invalid because `min` exceeds `max`.

### 6.4. Environment validation

Some conditions can only be checked once the environment is known:

- Does the region support the instance type?
- Does the certificate file exist and have read permissions?
- Is the port already bound by another process?
- Does the secret reference exist in the secret store?
- Does the deployment account hold required permissions?

Environment validation may require connecting to external systems. Therefore, distinguish pure configuration errors from access, service-health, or permission failures.

~~~mermaid
flowchart TD
    A["Raw configuration"] --> B["Parse"]
    B --> C["Schema validation"]
    C --> D["Apply defaults / normalize"]
    D --> E["Semantic validation"]
    E --> F["Environment checks"]
    F --> G["Effective configuration"]
    G --> H["Runtime"]
~~~

## 7. Cross-Field Constraints and Expressions

Schemas describe types and structure well, yet some conditions must inspect multiple fields together.

Example:

~~~yaml
database:
  mode: managed
  host: db.internal
  port: 5432
  tls:
    enabled: true
    ca_file: /etc/app/ca.pem
~~~

Business rules might be:

- If `mode` is `managed`, `host` must belong to an allowed domain.
- If `tls.enabled` is `true`, `ca_file` must exist.
- If `tls.enabled` is `false` in production, an approved exception is required.
- `port` must match the database engine type.

These rules can be expressed using JSON Schema conditionals, custom validation code, or a dedicated DSL.

### 7.1. Do not turn a schema into an entire program

Schemas should describe structure, types, and clearly expressible data constraints. Rules needing API calls, permission checks, or runtime state evaluation belong in the appropriate validation or policy layer.

Embedding too much logic inside schemas or templates makes the contract hard to read and test. Keep each rule at the layer that has sufficient data and responsibility to evaluate it.

### 7.2. Expressions make configuration stronger yet more complex

A DSL may permit:

~~~hcl
replicas = var.production ? 5 : 2
~~~

This example assumes `var.production` is a declared Boolean input. Expressions help reuse and compute values, yet they turn configuration from simple static data into something more complex. Define:

- When are expressions evaluated?
- Which variables or resources may they access?
- Are functions with side effects permitted?
- Are results deterministic?
- Are errors reported at the expression or the target field?
- Can evaluated values be inspected before applying?

## 8. Merging and Precedence Across Multiple Sources

Applications often receive configuration from multiple sources:

- Program defaults.
- Shared base config file.
- Environment-specific file.
- Environment variables.
- Command-line arguments.
- Secret stores or configuration management systems.

When multiple sources supply the same field, specify which source takes precedence.

Example precedence order:

\[
Default < BaseFile < EnvironmentFile < EnvironmentVariable < CLI
\]

This order is only an illustrative policy. Each application must publish its actual rules.

### 8.1. Merging objects and replacing lists

Suppose the shared file has:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
features:
  - search
  - export
~~~

The production file has:

~~~yaml
server:
  port: 8443
features:
  - search
  - audit
~~~

If objects merge recursively while lists are replaced, the result is:

~~~yaml
server:
  host: 0.0.0.0
  port: 8443
features:
  - search
  - audit
~~~

If lists are appended, the result could contain `search, export, search, audit`. Two policies produce different behaviors.

A merge contract must define rules separately for:

- Scalars: typically take the value from the higher-precedence source.
- Objects: full replacement or recursive merge.
- Lists: replace, append, prepend, or merge by key.
- `null`: delete, override, or reject.
- Keyed maps: how duplicate keys are handled.

### 8.2. Merging is not always commutative

Typically `A merge B` differs from `B merge A` because the later source has higher priority. Merging may also be non-associative when `null` or lists receive special handling.

Therefore, specify a clear source ordering and test final outputs. Never let arbitrary file-reading order decide effective configuration.

### 8.3. Displaying effective configuration

A good tool provides a way to inspect configuration after:

- Parsing.
- Applying defaults.
- Merging sources.
- Interpolating variables.
- Normalizing types.

Effective configuration shows operators what the runtime actually receives. When displaying it, mask secrets and distinguish user-supplied values from defaults or inherited values.

## 9. Environment Variables, Interpolation, and External Sources

Environment variables are commonly used to vary configuration per environment without editing files:

~~~text
APP_PORT=8080
APP_LOG_LEVEL=info
~~~

The application can map them to:

~~~yaml
server:
  port: 8080
logging:
  level: info
~~~

### 9.1. Mapping rules must be explicit

Define:

- Environment variable prefix.
- How names like `APP_SERVER_PORT` map to `server.port`.
- How numbers, Booleans, lists, and durations are parsed.
- How unset variables are handled.
- How empty strings are handled.
- Which sources take precedence over files.

Never rely on implicit coercion. The string `"false"` must parse as Boolean `false` by explicit rules, never treated as `true` simply because it is a non-empty string.

### 9.2. Interpolation

A configuration may reference variables:

~~~yaml
server:
  port: $APP_PORT
~~~

Interpolation clarifies taking values from the environment, yet must specify:

- Placeholder syntax.
- Whether fallback values are supported.
- Whether nested references are allowed.
- How circular references are handled.
- Whether values are interpolated before or after schema validation.
- Whether error messages reveal sensitive variable contents.

If environment variables return strings, the application must perform controlled type conversion before validating the final schema.

## 10. Secrets and Sensitive Data

Configuration files often hold endpoints, usernames, paths, or secret references. Never store plaintext passwords, tokens, or private keys in repositories.

Reference example:

~~~yaml
database:
  host: db.internal
  username: app
  password_ref: secret://production/catalog/database-password
~~~

The application or deployment system reads the secret from a secret manager when needed.

### 10.1. Distinguish secret references from secret values

- A secret reference is an identifier telling where to fetch the secret.
- A secret value is the actual sensitive content.

Schemas can validate reference syntax, whereas checking that the secret exists and is accessible typically requires environment validation.

### 10.2. Keep secrets out of diagnostics

When configuration is invalid, logs might print entire objects for debugging, easily leaking passwords or tokens.

Do the following:

- Mark sensitive fields in schemas or metadata.
- Redact values when printing effective configuration.
- Keep secrets out of exception messages.
- Restrict read permissions on configuration files and artifacts.
- Do not store secrets in plans, caches, or reports unless necessary.
- Prefer secret managers and short-lived credentials.

Hiding secrets in the UI does not replace encryption, access control, and secret lifecycle management.

## 11. Versioning and Configuration Compatibility

Once configuration becomes a contract, it needs a versioning strategy.

Example:

~~~yaml
apiVersion: platform.example/v2
service:
  name: catalog
  replicas: 3
~~~

The version indicates how structure and semantics should be interpreted. When versions change, parsers or migration layers can select the matching schema.

### 11.1. Compatible and incompatible changes

| Change | Potential impact |
|---|---|
| Add optional field with stable default | Usually compatible if older runtimes ignore the field |
| Add required field | Can break older files |
| Rename field | Can break existing configurations |
| Change type from string to integer | Can break older parsers/schemas |
| Change default | File unchanged, yet behavior changes |
| Change field semantics | Can break behavior even though schema passes |
| Remove enum value | Can render existing configurations invalid |

Syntactic compatibility does not guarantee semantic compatibility. A file may still parse cleanly yet be interpreted differently.

### 11.2. Deprecation

When retiring an old field:

1. Mark it deprecated and document the replacement field.
2. Warn when the legacy configuration is used.
3. Support both old and new forms during a transition window if needed.
4. Provide conversion tooling.
5. Remove support only after the published deadline.

Deprecation needs timelines and guidance, never silent behavioral shifts.

### 11.3. Migration

Migration converts configuration from an older version to a new structure.

A good migration should:

- Have clear source and target versions.
- Be testable on representative data.
- Fail with errors when safe conversion is impossible.
- Preserve business values and meaning.
- Offer a preview mode for operators to review results.
- Avoid overwriting original files without backups or approval.

## 12. Is Configuration Data or a DSL?

Not every configuration needs to become an expression language.

### 12.1. Data-only configuration

Permits only data structures such as objects, lists, and scalars.

Advantages:

- Easy to parse and validate.
- Easy to generate schemas and documentation.
- Easy to diff.
- Minimal risk from expression execution.

Limitations:

- Can repeat data.
- Complex conditional logic must live in the application or be generated at build time.

### 12.2. Configuration DSL

A DSL may add:

- Variables and references.
- Arithmetic or Boolean expressions.
- Built-in functions.
- Modules and imports.
- Conditionals or loops.
- Resource blocks and dependency relationships.

The advantage is expressing complex models and reducing repetition. In return, a DSL needs a parser, evaluator, error model, versioning, and explicit security boundaries.

### 12.3. The boundary between declaration and execution

A declarative configuration:

~~~yaml
replicas: 3
image: catalog:2.4
~~~

Describes the target state to achieve.

An imperative script:

~~~bash
create-replica
pull-image catalog:2.4
start-container
~~~

Describes execution steps.

A DSL can mix both styles. When permitting actions or functions with side effects, clearly document which parts only compute values and which actually mutate the system.

## 13. Determinism and Reproducibility

Good configuration should produce the same effective configuration given the same:

- Configuration content.
- Schema and evaluator versions.
- Input variables.
- Environment sources.
- Default and merge policies.

If outputs depend on current wall-clock time, nondeterministic file ordering, global variables, or external service calls, reproduction becomes difficult.

### 13.1. Pin versions and sources

For reproducibility:

- Pin module or provider versions.
- Record schema versions.
- Record configuration commits.
- Manage input variables in a controlled way.
- Avoid unpinned dependencies.
- Retain source metadata without storing secret values.

### 13.2. Avoid evaluating configuration against silently changing data

If configuration expressions call APIs to fetch prices or live state, the same file can yield different results across runs. That may fit certain workflows, yet evaluation output should be treated as a separate artifact with data sources recorded at evaluation time.

## 14. Error Model and User Experience

A configuration contract must specify how errors are reported.

Good error messages include:

- Configuration file or source.
- Field path, such as `service.replicas`.
- Received value and expected type when safe to display.
- Violated rule.
- Fix suggestion or documentation link.
- Severity level: error, warning, or deprecation.

Example:

~~~text
config.prod.yaml: service.replicas
Received value: -1
Required: integer in range 1..20
~~~

This message is more useful than "invalid configuration" because it identifies the exact field and bound.

### 14.1. Multiple errors in a single validation run

For large files, validators can collect multiple errors and return them together. However, a parse error may make determining subsequent structure impossible; in that case the parser may need to stop or recover.

Distinguish:

- Parse error: cannot construct a data structure.
- Schema error: structure exists, yet type or shape is wrong.
- Semantic error: cross-field relationship or business rule violated.
- Environment error: missing permission, file, secret, or external resource.

### 14.2. Warnings and errors

A deprecated field can emit a warning while remaining accepted during a transition window. A wrong type or violated mandatory invariant should be an error.

Do not turn every warning into an immediate error if doing so breaks compatibility without a migration path. Likewise, do not downgrade serious safety errors into warnings merely to keep deploying.

## 15. Effective Configuration and Provenance

When multiple sources merge, operators need to know where each value originated.

Effective config example:

| Field | Effective value | Source |
|---|---|---|
| `server.port` | `8443` | Environment variable |
| `server.host` | `0.0.0.0` | Base file |
| `logging.level` | `info` | Default |
| `database.password` | Redacted | Secret manager |

Provenance information helps:

- Explain why a value took effect.
- Locate unintended overrides.
- Review differences across environments.
- Investigate deployment failures.

When displaying provenance, never print secret values or sensitive access details.

## 16. Testing the Configuration Contract

Do not test only that a sample file parses cleanly. Test schema, semantics, defaults, and compatibility.

### 16.1. Schema tests

- Missing required fields.
- Wrong field types.
- Values outside min/max bounds.
- Invalid enums.
- Unrecognized fields.
- Empty or `null` objects/lists.

### 16.2. Semantic tests

- `min` greater than `max`.
- TLS enabled without certificate.
- Conflicting ports.
- Invalid retry/backoff combinations.
- Nonexistent resource references in the test model.

### 16.3. Defaults and merge tests

- Does absent receive defaults?
- Does `null` clear values or fail validation?
- Do environment variables override files?
- Are lists replaced or appended?
- Is merge order deterministic?
- Does effective config report accurate provenance?

### 16.4. Compatibility tests

- Can older file versions still be read?
- Do migrations preserve meaning?
- Do deprecated fields emit proper warnings?
- Do new defaults alter behavior unexpectedly?
- Are incompatible runtime/schema versions rejected clearly?

### 16.5. Golden tests

Store input configuration sets alongside expected effective configurations. When schemas, defaults, or merge logic change, compare outputs to catch behavioral shifts.

For secret-bearing data, golden fixtures should contain only placeholders or mock values.

## 17. Security When Reading and Interpreting Configuration

Configuration may come from users, repositories, or external systems. Do not trust every input blindly.

Risks:

- YAML tags or extended parser features triggering unintended behavior.
- File references reading paths outside permitted directories.
- Interpolation leaking environment variables.
- DSLs calling unauthorized functions or accessing forbidden resources.
- Oversized or deeply nested configurations exhausting resources.
- Secrets printed to logs, errors, or artifacts.

Mitigations:

- Select safe parsers and safe parsing modes.
- Limit size, depth, and element counts.
- Allowlist permitted functions and reference sources.
- Enforce read permissions on files and secret stores.
- Redact sensitive data.
- Validate prior to execution.
- Prevent untrusted configuration from invoking arbitrary shell commands or code.

## 18. Organizing Configuration by Environment

An application can use a base configuration and override layers:

~~~text
config/
  base.yaml
  development.yaml
  staging.yaml
  production.yaml
~~~

Base holds shared values. Environment files hold only necessary differences.

Example:

~~~yaml
# base.yaml
server:
  port: 8080
logging:
  level: info
~~~

~~~yaml
# production.yaml
logging:
  level: warn
~~~

Effective config after merging has port `8080` and logging level `warn` if the object merge policy is recursive.

### 18.1. Avoid duplicating entire configurations

If every environment copies the entire file, shared settings drift apart easily. Keep shared defaults in one place and override only differences.

However, avoid creating so many include/overlay layers that operators cannot trace final values. Limit and document layer count and ordering, and provide a command to inspect effective config.

### 18.2. Environments are not a place for arbitrary business logic

Avoid hiding differing business rules behind environment names when they should be managed as policies. Separate:

- Deployment values: endpoints, replicas, resource limits.
- Business policies: approval criteria, permission bounds.
- Secrets: sensitive data.

Separating these categories clarifies access control and ensures the right reviewers approve changes.

## 19. Process for Designing a Configuration Contract

A design workflow can follow this order:

1. List users and components consuming configuration.
2. Identify fields and data types.
3. Mark required, optional, nullable, and default behavior.
4. Define enums, min/max bounds, formats, and nested structures.
5. Define unknown-field policy and extension points.
6. Write semantic invariants across fields.
7. Specify config sources, precedence, and merge rules.
8. Define how environment variables and secrets are referenced.
9. Define versioning, deprecation, and migration.
10. Design the error model, diagnostics, and provenance.
11. Write tests for valid, invalid, defaults, merges, and compatibility.
12. Integrate validation into build, CI, and runtime.

~~~mermaid
flowchart TD
    A["Configuration needs"] --> B["Design fields and types"]
    B --> C["Schema"]
    C --> D["Semantic rules"]
    D --> E["Defaults, merge, sources"]
    E --> F["Versioning and migration"]
    F --> G["Tests and diagnostics"]
    G --> H["Validate in CI/runtime"]
    H --> I["Effective config with provenance"]
~~~

## 20. Comprehensive Example: Service Configuration Contract

A desired configuration:

~~~yaml
apiVersion: platform.example/v1
service:
  name: catalog
  enabled: true
  replicas: 3
  resources:
    cpu: 500m
    memory: 512Mi
  health:
    path: /health
    timeout: 3s
database:
  host: db.internal
  port: 5432
  username: catalog
  password_ref: secret://production/catalog/db-password
~~~

The contract may specify:

| Field | Type | Rules |
|---|---|---|
| `apiVersion` | String/enum | Must be a supported version |
| `service.name` | String | Required, non-empty |
| `service.enabled` | Boolean | Default `true` |
| `service.replicas` | Integer | From 1 to 20 |
| `resources.cpu` | Quantity | Must be positive and parseable |
| `resources.memory` | Quantity | Must be positive and parseable |
| `health.path` | String | Must be a valid path |
| `health.timeout` | Duration | Must be positive |
| `database.host` | String | Required if database is enabled |
| `database.port` | Integer | Within valid port range |
| `database.password_ref` | Secret reference | Must not be a literal secret value |

Semantic validation can add:

- If `service.enabled` is `true`, `replicas` must be greater than 0.
- CPU and memory must stay within environment limits.
- When database is enabled, `host`, `port`, `username`, and secret reference must be present.
- Health timeout must not exceed caller timeout if that violates policy.
- `apiVersion` must have a matching parser or migration.

Loading workflow:

1. Parse YAML.
2. Validate schema.
3. Apply default for `enabled`.
4. Normalize quantities and durations.
5. Validate relationships across fields.
6. Resolve secret references under the workload's identity.
7. Check required environmental conditions.
8. Build effective config with provenance and redaction.
9. Pass to the runtime or controller.

This is a testable, reviewable, versionable contract. The YAML file is simply one input representation of that contract.

## 21. Common Mistakes

- **Parsing without schema validation:** syntactically valid data with wrong types slips into runtime.
- **Implicit defaults at multiple layers:** effective values become hard to explain.
- **Ignoring unknown fields:** typos remain hidden.
- **Merging lists without explicit rules:** outcomes vary by library or source order.
- **Mixing secrets with ordinary configuration:** easily leaks via logs and artifacts.
- **Omitting versioning:** legacy files are misinterpreted when applications upgrade.
- **Putting too much logic into templates:** hard to test and hard to reproduce.
- **Letting config trigger arbitrary side effects:** config reviews can no longer predict impact.
- **Not surfacing effective config:** operators cannot tell what the runtime actually received.
- **Skipping migration tests:** schema changes can silently lose legacy data meaning.

## 22. Self-Check Exercises

### Exercise 1: Syntax, schema, and semantics

A YAML file parses cleanly, yet `port` is the string `"eight thousand"`. Identify which layer must catch the error and why.

### Exercise 2: Required, null, and absent

For a `timeout` field, define three behaviors when absent, `null`, and empty string. Choose a consistent policy and explain it.

### Exercise 3: Merge

Given a base config with two middlewares and a production config with one middleware, compute the results under replace-list and append-list policies. State which policy is more predictable for this case.

### Exercise 4: Semantic validation

Write at least three cross-field invariants for a database configuration with TLS, `host`, `port`, and credential reference.

### Exercise 5: Versioning

Version 1 uses `replicas`, while version 2 renames it to `instances` and changes the default from 2 to 4. Identify which changes affect syntax, schema, and semantics, and propose a migration path.

### Exercise 6: Secrets

A validator prints the entire effective config on error. Identify the risk and propose redaction, provenance, and testing safeguards.

### Exercise 7: Data-only or DSL?

A configuration needs to compute `replicas` by environment and reference other resources. Weigh data-only against a DSL, pointing out costs and limitations of each option.

## 23. Takeaways

Configuration becomes a language when it acquires syntax, types, schemas, semantics, defaults, combination rules, and a version lifecycle. A file that parses cleanly is not necessarily valid; a file passing schema is not necessarily business-correct; and a valid configuration is not necessarily fit for the environment.

Define the contract end to end from input to effective configuration: allowed types and fields, absent/null/default behavior, merge and precedence, variable sources, secret references, versioning, diagnostics, and testing. Keep interpretation reproducible, control side effects, and show operators the exact values the runtime will consume.
