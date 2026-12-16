# Schema Validation and Pre-Execution Configuration Error Reporting

In declarative systems, configuration files describe the desired state or behavior: which service name to run, how many replicas, which image, which ports to open, and which policies to apply. The engine or application reads the configuration and interprets it to carry out work. If the configuration is wrong, errors may surface only after the application has started, resources have been partially created, or a job has already begun.

Pre-execution configuration checks catch errors early, return clear messages, and prevent invalid specifications from entering execution. A solid workflow distinguishes syntax, schema, business rules, and environmental conditions. Each layer answers a different question; successful YAML parsing alone should never be taken as proof that configuration is valid.

## 1. Why Validate Configuration Before Execution?

Consider a service configuration:

```yaml
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
  strategy: RollingUpdate
```

The application may expect `replicas` to be an integer from 1 to 20, `port` within the valid port range, and `strategy` to accept only supported values. If an author enters `replicas: three`, a YAML parser can still read `three` as a string. The YAML syntax is valid, yet the data type violates the application's contract.

Without early validation, errors can surface at inconvenient times:

- The application boots and only later discovers a missing required field.
- A controller provisions partial resources and then fails on an invalid field.
- A deployment pipeline updates some environments while failing on another.
- A background task runs with an unintended default value.
- Operators receive generic messages like "invalid configuration" without knowing which field failed.

Pre-execution checks establish a validation gate: only configurations passing all required rules proceed to initialization, deployment, or mutating external state.

## 2. Layers of Configuration Validation

A validation workflow typically has multiple layers, each catching a distinct class of errors.

| Layer | Question to answer | Example errors |
| --- | --- | --- |
| Parsing | Can the file be read into a data structure? | Invalid YAML indentation, missing comma in JSON. |
| Schema | Do structure, fields, types, and values match the contract? | Missing `image`, `replicas` is a string, unknown field `repilcas`. |
| Business semantics | Are fields mutually consistent and valid under application rules? | `minReplicas` greater than `maxReplicas`, TLS enabled without certificate. |
| Environment policy | Is the configuration permitted in the target environment? | Production enabling debug mode, image from an unapproved registry. |
| Runtime checks | Are external dependencies available and usable? | Cannot connect to database, missing permissions, or quota exhausted. |

Schema validation usually focuses on data shape and types. Rules spanning multiple fields, environments, or external resources often require additional validation layers.

### 2.1. Parsing is not schema validation

A YAML or JSON parser only checks whether text conforms to the format's grammar and turns it into a data structure. The parser does not know the application needs `replicas`, what the maximum replica count is, or whether `RollingUpdate` is a supported strategy.

For example, the following YAML is syntactically valid:

```yaml
service:
  name: catalog
  replicas: "three"
  repilcas: 3
```

Yet it has two schema errors: `replicas` has type string instead of integer, and `repilcas` is likely a typo for an undeclared field.

### 2.2. Schemas do not replace business rules

A schema can verify that `minReplicas` and `maxReplicas` are both positive integers. However, standard JSON Schema has no general keyword to directly compare the values of two arbitrary properties such as `minReplicas <= maxReplicas`. Such cross-field arithmetic relationships usually require a custom business validator or tooling extension.

For example, both fields have valid types yet the configuration still conflicts:

```yaml
autoscaling:
  enabled: true
  minReplicas: 12
  maxReplicas: 4
```

The application must report that the minimum limit cannot exceed the maximum limit. That is a relational error between values, not a YAML syntax error.

## 3. Schemas Describe the Configuration Contract

A schema is a structured description of accepted data. Depending on the ecosystem, a schema can define:

- Data types: object, array, string, number, integer, boolean, or null.
- Required and optional fields.
- Allowed value sets (`enum`, `const`).
- Numeric bounds, string lengths, and element counts.
- String patterns (`pattern`) and validator-supported formats.
- Nested structures and element types.
- Whether additional fields are permitted.
- Conditional rules across fields and references to other definitions.

Schemas can be used in IDEs for autocompletion and authoring checks, in CI to block invalid configs, or at application startup to validate configuration before use.

### 3.1. JSON Schema example

YAML is a text format; once parsed, configuration can be validated against JSON Schema if the parser and validator convert it into a compatible data model. The schema below uses JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/schemas/service-config.json",
  "type": "object",
  "properties": {
    "service": {
      "type": "object",
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1
        },
        "image": {
          "type": "string",
          "minLength": 1
        },
        "replicas": {
          "type": "integer",
          "minimum": 1,
          "maximum": 20
        },
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        },
        "strategy": {
          "enum": ["RollingUpdate", "Recreate"]
        }
      },
      "required": ["name", "image", "replicas", "port", "strategy"],
      "additionalProperties": false
    }
  },
  "required": ["service"],
  "additionalProperties": false
}
```

The schema specifies that configuration must contain a `service` object; that object must have all five fields; `replicas` and `port` must be integers within bounds; `strategy` may take only one of two values; and undeclared fields are rejected.

The YAML file at the start of the lesson satisfies these conditions. Changing `replicas` to `0`, adding `repilcas`, or omitting `image` will make the validator return corresponding errors.

### 3.2. `required` and `additionalProperties`

`required` lists properties that must be present. It does not specify property types; types are described inside `properties`.

`additionalProperties: false` rejects fields absent from the schema within that object's scope. This is useful for catching typos such as `repilcas`. However, when schemas are composed across branches or use keywords like `allOf`, understand the evaluation scope of `additionalProperties`; in JSON Schema Draft 2019-09 and later, `unevaluatedProperties` may be more appropriate for composed schemas.

Do not turn on strict rejection of all unknown fields without a versioning plan. Newer configuration sent to an older validator could be rejected even though the new field is valid in the newer application version. Ensure the schema and application agree on the configuration version.

### 3.3. Data types must be explicitly specified

In YAML, values can be parsed into different types depending on quoting and formatting rules. Example:

```yaml
replicas: 3       # integer
enabled: true     # boolean
timeout: "30"    # string
```

If the application expects `timeout` to be an integer, the quoted value may be rejected by the validator as a string. Write configuration with explicit types and avoid relying on implicit framework coercion.

### 3.4. `format` and validation strictness

JSON Schema provides the `format` keyword for values like email, URI, or date-time. Depending on the validator and its settings, `format` may act purely as annotation or be enabled as an assertion check. If format validity matters to the contract, verify that the validator enables the corresponding assertion behavior.

A string shaped like a URL does not prove the address is reachable. Format checking is structural; connectivity checking belongs to the runtime layer.

## 4. Validating Conditions Across Fields

Many configurations have fields valid only in combination. For instance, if TLS is enabled, certificate and key paths must be supplied; if TLS is disabled, those fields may be unnecessary.

```yaml
service:
  name: catalog
  tls:
    enabled: true
    certificateFile: /etc/service/tls.crt
    privateKeyFile: /etc/service/tls.key
```

A schema can use `if`/`then` conditionals to require both fields when `enabled` is `true`. Below is an illustrative schema fragment for the `tls` object:

```json
{
  "type": "object",
  "properties": {
    "enabled": { "type": "boolean" },
    "certificateFile": { "type": "string", "minLength": 1 },
    "privateKeyFile": { "type": "string", "minLength": 1 }
  },
  "required": ["enabled"],
  "if": {
    "properties": {
      "enabled": { "const": true }
    },
    "required": ["enabled"]
  },
  "then": {
    "required": ["certificateFile", "privateKeyFile"]
  },
  "additionalProperties": false
}
```

This schema checks the presence of both fields when TLS is enabled. It does not verify that the files exist, have valid read permissions, or that the certificate is unexpired; those checks belong in the appropriate layer while avoiding exposing private key contents in logs.

### 4.1. When is a business validator needed?

Some rules are difficult or unsuitable to express purely in schema:

- `startTime` must precede `endTime` in the business time zone.
- Two time ranges must not overlap.
- Allocation percentages must sum to 100%.
- A resource name must be unique within an existing namespace.
- Configuration values must fit the quota or capacity of the target environment.

These rules may require dedicated validation functions, reference-data lookups, or policy checks. Place them in the business validation layer and attach errors to the relevant field or field group.

## 5. Normalizing Default Values Before Use

A schema may annotate defaults with the `default` keyword, yet per the JSON Schema specification, `default` is an annotation; validators are not required to inject that value into the data automatically.

For example, a schema might state:

```json
{
  "type": "object",
  "properties": {
    "replicas": {
      "type": "integer",
      "minimum": 1,
      "default": 2
    }
  }
}
```

An application wishing to use 2 replicas by default needs an explicit defaulting step. This can be done by:

1. Parsing configuration into a data structure.
2. Normalizing and filling defaults per application rules.
3. Validating the normalized configuration.
4. Converting into an immutable internal configuration type for consumption.

The exact order may vary if the schema marks fields required and the system applies defaults prior to validation. What matters is that defaults are applied deterministically, documented, and tested. Never assume every JSON Schema validator populates `default` automatically.

## 6. Error Messages Must Help Users Fix Configuration

A validator can detect errors accurately yet still provide a poor experience if it only returns "validation failed." Messages should indicate location, the violated value or rule, and how to fix it.

Example invalid configuration:

```yaml
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: "three"
  port: 70000
  stratgey: RollingUpdate
```

Errors can be presented as:

```text
service.replicas: expected integer, received string "three".
  Fix: set replicas to an integer between 1 and 20.

service.port: value 70000 is greater than the maximum 65535.
  Fix: choose a port between 1 and 65535.

service.strategy: required property is missing.
  Fix: add strategy with an allowed value.

service.stratgey: unknown property.
  Possible correction: strategy.
```

This is an illustrative presentation; concrete validators may use JSON Pointers such as `/service/replicas`, error codes, or different structures. Applications can translate technical errors into friendly messages while retaining the original error code and location for debugging.

### 6.1. Components of a useful error

- **Location:** file, field path, line, and column if supplied by the parser.
- **Rule:** violated type, bound, allowed values, or relationship.
- **Relevant value:** displayed only when it contains no secrets.
- **Remediation:** suggested valid values or constraints.
- **Stable error code:** helps IDEs, CI, and applications handle errors consistently.

### 6.2. Reporting multiple errors in a single validation pass

When safe and feasible, a validator should collect multiple independent errors so users can fix them in one pass. For instance, a single file might have a wrong type for `replicas`, an out-of-range `port`, and a missing `image`.

However, continuing after an error is not always appropriate. If the parser cannot construct a data structure or an error renders subsequent checks meaningless, stop at that layer. The principle is reporting all errors that can be determined reliably without generating cascading false errors from corrupted data.

### 6.3. Never expose secrets in error messages

Configuration may contain tokens, passwords, private keys, or connection strings. Never write raw sensitive values into logs, CI output, or user-facing error reports. Report only the field path and error kind, such as `database.password: must be provided`, and mask values when necessary.

## 7. Java Configuration Validation Example

After parsing YAML/JSON into Java objects, Bean Validation can verify constraints on data types.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record ServiceConfig(
    @NotBlank String name,
    @NotBlank String image,
    @Min(1) @Max(20) int replicas,
    @Min(1) @Max(65535) int port
) {}
```

Validating the object:

```java
ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();

Set<ConstraintViolation<ServiceConfig>> violations =
    validator.validate(config);

if (!violations.isEmpty()) {
    throw new ConfigurationException(formatErrors(violations));
}
```

This example assumes a Bean Validation provider is present and `config` has been constructed from parsed data. `formatErrors` is an application helper converting violations into a suitable message. Close `ValidatorFactory` when the application lifecycle requires; in long-lived applications, the validator is typically initialized and managed by the container lifecycle.

Bean Validation fits property constraints and some cross-property rules via class-level constraints. It does not fully replace a format schema: a schema also describes which fields may appear, nested structures, and IDE assistance before the application runs.

## 8. Environment-Specific Policy Checks

A configuration can be schema-valid yet forbidden in a specific environment.

Examples:

- `debug: true` may be allowed in development but forbidden in production.
- Images must come from an approved registry.
- Production requires at least two replicas.
- Services must not expose administrative ports to public networks.
- A feature may only be enabled if the environment has its dependent component installed.

These rules belong to policy validation. A dedicated policy checker or policy engine can describe allowed conditions. When policies depend on the environment, clearly state the target environment and applied policy version.

Avoid cramming every environment rule into one shared schema if doing so makes the schema hard to understand or non-reusable. Schemas define valid structure; policies define which configurations are allowed in a specific context.

## 9. Validating Before Applying Desired State

In desired-state systems, configuration is the specification of the target state. Controllers typically compare current state with desired state and perform changes to converge toward the target.

The workflow should separate validation from application:

```text
Configuration file
     |
     v
Parse YAML / JSON
     |
     v
Normalize and apply defaults
     |
     v
Schema validation
     |
     v
Semantic validation
     |
     v
Policy validation
     |
     v
Check required dependencies
     |
     v
Accept specification
     |
     v
Apply / Reconcile desired state
```

If any validation layer fails, do not pass the configuration to steps that produce side effects. This avoids half-updated states caused by errors that could have been caught beforehand.

### 9.1. Validation does not equal readiness

A configuration passing schema and policy checks can still fail to deploy. For example, the image name has valid syntax yet the registry is unreachable; the database name is valid yet the server is down; the port is in range yet already bound by another process.

Therefore, distinguish:

- **Valid:** configuration obeys the data contract and checked rules.
- **Accepted:** the system accepts the specification for processing.
- **Applied:** changes have been submitted or executed.
- **Ready/Converged:** actual state has reached readiness or target state.

A controller may keep running its reconciliation loop after configuration is accepted. That the controller is still running does not mean the configuration is invalid; it may be waiting on resources or continuing to monitor drift.

### 9.2. Dry-run and preflight

Where supported by the platform, dry-run or preflight modes can validate configuration and preview changes without applying them. This is valuable in CI and review workflows. However, dry-run only verifies what the tool can check at that moment; it does not guarantee every dependency will be ready during real deployment.

## 10. Schema Version Management

A schema is part of the contract between configuration authors and the application. As configuration evolves, compatibility must be managed.

### 10.1. Configuration version and schema version

A version field can be included in configuration:

```yaml
apiVersion: platform.example/v1
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
  strategy: RollingUpdate
```

`apiVersion` describes the configuration contract version understood by the application. It differs from `$schema` in JSON Schema, which identifies the JSON Schema specification version used to interpret the schema file itself.

### 10.2. Compatible and incompatible changes

Changes that are generally easier to keep compatible:

- Adding an optional field with a sensible default.
- Adding a new enum value if all consumers can handle it safely.
- Relaxing a limit that older applications still handle properly.

Changes that can break compatibility:

- Renaming or removing a field.
- Changing type from string to integer.
- Adding a required field missing from older configs.
- Narrowing a value range or removing an enum value in active use.
- Changing the meaning of a default.

Compatibility also depends on how consumers handle unknown fields and unrecognized values. Test both the schema and application code.

### 10.3. Upgrade strategy

A safe upgrade workflow may include:

1. Introduce the new schema and a converter from the old version if needed.
2. Allow the application to read supported configuration versions.
3. Emit deprecation warnings for legacy config before dropping support.
4. Convert configuration and validate output against the new schema.
5. Remove the compatibility path only after consumers have migrated.

Never silently reinterpret a legacy field with a new meaning; that can alter system state without raising a clear error.

## 11. Integrating Schema Checks into CI and Development Workflows

Configuration checks should run as close as possible to where authors create or modify configuration.

Common integration points:

- **IDE/editor:** use schemas for autocompletion of fields, types, and allowed values while authoring.
- **Pre-commit:** check syntax and schema before committing.
- **CI:** validate every modified config file, blocking merges or releases on error.
- **Startup validation:** application checks final configuration before opening ports, spawning workers, or connecting to external systems.
- **Deployment preflight:** verify schema, policies, and environment conditions before applying.

Specific commands depend on the chosen tooling. Whether using a JSON Schema validator, YAML linter, or platform validator, the pipeline should return a non-zero exit code on invalid configuration and surface actionable error locations.

### 11.1. Validate against the right schema version

CI must know which version each configuration file belongs to and apply the matching schema. Using the latest schema blindly across all files without inspecting `apiVersion` can reject valid legacy files or accept fields the target application does not understand.

### 11.2. Validate across multiple environments

When using a base configuration plus overrides for development, staging, and production, validate configuration after merging according to the exact precedence order. Validating source files individually is insufficient when the merged result is what the application actually receives.

### 11.3. Avoid dependence on the author's local machine

Use the same validator version, schema, and normalization rules in IDE, CI, and runtime. If each environment applies defaults or type coercion differently, a configuration may pass locally yet fail in deployment.

## 12. Testing Schemas and Validators

Schemas are code and can contain bugs. Test both schemas and configurations.

### 12.1. Valid configuration suite

Prepare representative configurations covering supported modes: minimal, full, optional toggles enabled/disabled, and compatible versions. Verify the validator accepts them.

### 12.2. Invalid configuration suite

Every critical rule should have at least one violating example:

- Missing required field.
- Wrong data type.
- Value out of bounds.
- Value outside enum.
- Unknown field.
- Cross-field rule violation.
- Environment policy violation.

Verify the validator rejects the configuration and its message points to the exact path and rule.

### 12.3. Schema compatibility tests

When changing a schema, re-run old and new configuration suites. Confirm changes do not accidentally reject supported configurations. If a migration step exists, verify migration output passes the target schema and preserves business meaning.

### 12.4. Testing that errors prevent side effects

In integration tests, supply invalid configuration and confirm the application halts before provisioning resources, opening listeners, or performing external updates. This is an essential check for the "report configuration errors before running" requirement.

## 13. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| Successful YAML parsing means configuration is valid. | Parsers only check syntax; schemas and subsequent layers check the contract. |
| Schemas validate all business rules. | Cross-field, environment, and external-resource rules often require separate validators. |
| `default` in JSON Schema always fills in values automatically. | `default` is an annotation; only an explicitly configured app or validator applies it. |
| Unknown fields should always be ignored. | Rejecting unknown fields catches typos; manage versions to avoid breaking compatibility. |
| Valid configuration guarantees deployment will succeed. | Schemas do not prove external dependencies are ready or permissions are sufficient. |
| Dry-run guarantees real deployment succeeds. | Dry-run only checks what the tool can verify at execution time. |
| Returning "invalid config" on errors is enough. | Messages need location, rule, and actionable fix guidance. |
| Logging full configuration makes debugging easier. | Configuration may contain secrets; mask or omit sensitive values. |

## 14. Process for Designing Configuration Validation

When building a system that reads declarative configuration, clearly define:

1. **Format and parser:** YAML, JSON, TOML, or another format; how are duplicate keys and syntax errors handled?
2. **Schema:** which fields are required, what types, what value ranges, and are unknown fields allowed?
3. **Defaults and normalization:** where are defaults applied, and is this deterministic and testable?
4. **Cross-field semantics:** which conditions require validation beyond schema?
5. **Policies:** which rules depend on environment or authorization?
6. **Runtime preflight:** which external dependencies must be checked before applying?
7. **Error reporting:** how are paths, error codes, messages, fix hints, and secret protection handled?
8. **Versioning:** which schema applies to each configuration and how are upgrades handled?
9. **Integration:** do IDE, CI, startup, and deployment enforce the same rules?
10. **Side-effect boundary:** does validation failure reliably block applying or launching?

## Conclusion

Pre-execution schema validation turns configuration into a verifiable contract rather than a text file the application merely hopes to read properly. Parsers verify syntax; schemas check structure, types, and bounds; business validators verify cross-field relationships; policies check environment rules; and runtime preflight checks required dependencies.

Error messages must point to locations and remedies while protecting secret values. Schemas and applications must be versioned together, and default values must be applied explicitly. When all validation layers complete prior to applying or launching, the system can reject bad configuration early, avoid unnecessary side effects, and help operators fix the exact problem.
