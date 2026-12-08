# Schemas and Validation

In a configuration DSL (*configuration Domain-Specific Language*), a **schema** describes the structure and rules of configuration data; **validation** is the process of checking whether concrete data conforms to the schema and domain rules. Together, these two concepts ensure that a configuration is not only syntactically valid, but also carries valid types, values, and relationships so the system can safely consume it.

For example, a service configuration DSL might allow:

~~~text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
    image = "registry.example.com/catalog:v2"
}
~~~

The service schema may specify:

- `replicas` is an integer, required, and greater than `0`.
- `region` is a string belonging to a supported set of regions.
- `image` is a string matching a valid image reference format.
- Service names must be unique across the project.

The parser can accept the characters and block structure of the example, while validation determines whether `replicas` equal to `0` is valid, whether the region is supported, and whether the image name has a valid format.

Schemas and validation form the backbone of configuration DSLs because they catch errors early, produce clear messages, power editor tooling, generate documentation, and keep configuration data consistent across environments.

## 1. What Is a Schema?

A schema is a structured description of permitted data. A schema typically defines:

- Names and kinds of objects or resources.
- Attributes and data types.
- Required vs. optional attributes.
- Default values.
- Bounds and constraints.
- Nested types and collections.
- Enums or sets of permitted values.
- Reference relationships between objects.
- Versioning and extensibility rules.

Conceptual schema example:

~~~text
schema Service {
    name: String required
    replicas: Integer required min(1) max(100)
    region: Region required
    image: ImageReference required
    enabled: Boolean default(true)
}
~~~

This schema describes the data shape of a `Service`. A concrete configuration is an instance of the schema:

~~~text
Service {
    name = "catalog"
    replicas = 3
    region = "asia-southeast1"
    image = "registry.example.com/catalog:v2"
}
~~~

### 1.1. Schema as a Contract

A schema is a contract between configuration authors and the systems reading configuration. Authors know which attributes are permitted, while the compiler or runtime knows which data can be trusted once validation succeeds.

This contract can be shared across multiple places:

- Parser and semantic analyzer.
- CLI validation commands.
- IDE completion, hover, and diagnostics.
- Code generators.
- Runtime configuration loaders.
- Documentation generators.
- Schema registries and migration tools.

If each component defines its own rules independently, the same configuration might appear valid in the IDE yet fail at runtime. A single shared schema model eliminates this discrepancy.

### 1.2. Schema vs. Syntax

Syntax describes how a program is written; schema describes permitted data and constraints.

For example, the grammar may accept:

~~~text
replicas = "many"
~~~

Because it is syntactically a valid assignment. However, if the schema requires `replicas` to be an `Integer`, validation reports a type error.

### 1.3. Schema vs. Data

Schema is the specification; data is the concrete values. One schema can govern multiple configuration files or multiple environments:

~~~text
config/
├── service.dev.dsl
├── service.staging.dsl
└── service.prod.dsl
~~~

All three files can conform to the same `Service` schema while holding different values.

## 2. What Is Validation?

Validation is the process of checking input data against the schema and domain rules. The output is typically a set of diagnostics, a validity status, and potentially a normalized data structure.

For example:

~~~text
service "catalog" {
    replicas = 0
    region = "moon-base"
}
~~~

The validator can detect:

~~~text
error: replicas must be greater than or equal to 1
error: region "moon-base" is not supported
~~~

Validation checks more than isolated values. It can verify relationships across attributes, references to other resources, project-wide uniqueness, or environment-dependent conditions.

### 2.1. Validation vs. Parsing

Parsing checks whether text follows the grammar and constructs an AST. Validation checks whether the AST or parsed data satisfies schema and domain rules.

~~~text
Source text
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Schema validation
    |
    v
Validated model
~~~

For instance, an assignment missing a right-hand value is a syntax error. Assigning a string to an `Integer` field parses cleanly but fails type validation. Assigning `0` to a field with minimum `1` has the right type yet violates a constraint.

### 2.2. Validation vs. Execution

Validation normally runs before configuration is applied. A system may refuse execution while severe errors remain. Warnings may still permit execution if policy allows.

### 2.3. Validation Does Not Silently Rewrite Data

A validator should report issues and optionally suggest fixes. Modifying values is a separate operation, typically called normalization, migration, or autofix. Keep checking clearly separated from mutating.

## 3. Layers of Validation

A DSL system typically validates data across multiple layers, each catching a different class of errors.

~~~text
Raw source
   |
   v
1. Syntax validation
   |
   v
2. Structural validation
   |
   v
3. Type validation
   |
   v
4. Constraint validation
   |
   v
5. Reference validation
   |
   v
6. Cross-field / domain validation
   |
   v
7. Environment / runtime preflight
~~~

Not every DSL needs all steps above. Ordering may also vary depending on how the compiler structures its pipeline.

### 3.1. Syntax Validation

Checks tokens, braces, blocks, assignments, and grammar.

~~~text
service "catalog" {
    replicas = 3
~~~

If a closing brace is missing, the parser reports a syntax error.

### 3.2. Structural Validation

Checks whether objects have valid kinds, fields are permitted in context, and nesting is valid.

For example, `replicas` cannot appear at root if the schema permits it only inside `service`.

### 3.3. Type Validation

Checks whether value types are compatible with schema types.

~~~text
replicas = "three"
~~~

If the schema requires `Integer`, the string `"three"` is invalid.

### 3.4. Constraint Validation

Checks bounds such as min/max, patterns, lengths, ranges, formats, or allowed value sets.

~~~text
replicas = 0
~~~

The value is of type `Integer` yet violates a minimum of `1`.

### 3.5. Reference Validation

Checks whether referenced resources, modules, secrets, networks, or other symbols exist and are accessible.

~~~text
service "catalog" {
    network = ref("network.private")
}
~~~

If `network.private` does not exist or is not exported, the validator emits a diagnostic.

### 3.6. Cross-Field Validation

Checks relationships across fields. For instance, if `tls` is `true`, a `certificate` attribute must be declared. If `mode` is `managed`, the user must not simultaneously supply `manualAddress`.

### 3.7. Domain Validation

Checks domain-specific business rules. For example, database replica count cannot exceed a service tier limit, or a resource type cannot be provisioned in a certain region.

### 3.8. Environment Validation

Some conditions can only be verified in the live environment: whether credentials have permissions, endpoints are reachable, or quotas suffice. These checks belong in preflight or runtime validation rather than being mixed into the parser.

## 4. Data Types in Schemas

Schemas need a clear type system so validators know which values are permitted.

### 4.1. Primitive Types

Common basic types include:

| Type | Example | Meaning |
|---|---|---|
| String | "catalog" | Text |
| Integer | 3 | Whole number |
| Decimal | 12.50 | Decimal number |
| Boolean | true | True or false |
| Duration | 30s | Time interval |
| Size | 512MB | Capacity/size |
| Date | 2026-11-15 | Calendar date |
| Timestamp | 2026-11-15T10:00:00Z | Point in time |
| Identifier | service.catalog | Identifier |

A DSL may add domain types such as `IPAddress`, `URL`, `ImageReference`, `Port`, `CPU`, or `Memory`.

### 4.2. Integer and Decimal

Do not arbitrarily convert `Decimal` to `Integer` if doing so truncates fractional parts. If the schema requires `Integer`, `3.5` should be rejected or converted only under explicit rules.

For financial values, `Decimal` is usually more suitable than binary floating point to avoid representation inaccuracies.

### 4.3. Boolean

Booleans should clearly distinguish `true` and `false`. Do not automatically treat the string `"false"` as `false` unless the DSL defines such coercion.

### 4.4. Unit-Bearing Types

A type like `Duration` may allow:

~~~text
timeout = 30s
retryDelay = 500ms
~~~

Validators must check unit syntax, negative values, bounds, and conversion compatibility. `30s` and `30000ms` may be equivalent in value while needing normalization into a single canonical representation.

### 4.5. Domain Types

Domain types encapsulate concept-specific rules:

~~~text
type Port = Integer where value >= 1 and value <= 65535
type EmailAddress = String where matches(EMAIL_PATTERN)
~~~

Domain types make validations reusable and allow schemas to express intent more clearly than generic primitives.

## 5. Required, Optional, and Nullable

These three concepts must be distinguished.

- **Required:** the attribute must appear.
- **Optional:** the attribute may be omitted.
- **Nullable:** the attribute may appear with the value `null`.

For example:

~~~text
schema User {
    id: String required
    nickname: String optional
    middleName: String nullable
}
~~~

Exact semantics of optional and nullable depend on the DSL. A field can be both optional and nullable.

### 5.1. Absent vs. Null

In an object configuration:

~~~json
{}
~~~

does not contain the `middleName` attribute.

~~~json
{ "middleName": null }
~~~

contains the attribute with value `null`.

The validator needs to know which cases the schema allows. Defaults usually apply when a field is absent and may not apply when a field is explicitly `null`.

### 5.2. Required with Default

A field with a default may not need to appear in source:

~~~text
enabled: Boolean default(true)
~~~

After applying defaults, the validated model can contain `enabled = true` even when omitted from source.

However, the schema must define whether defaults are materialized into outputs or serve only as implicit values when reading.

### 5.3. Optional Fields in APIs

For configurations passed through APIs, `absent` may mean keeping the current value while `null` means clearing it. These two states carry different effects and must not be merged when the API relies on the distinction.

## 6. Objects and Nested Schemas

Schemas typically describe objects composed of multiple attributes.

~~~text
schema Database {
    name: String required
    engine: String required
    storage: StorageConfig required
}

schema StorageConfig {
    size: Size required
    encrypted: Boolean default(true)
}
~~~

Configuration:

~~~text
database "orders" {
    engine = "postgres"
    storage {
        size = 100GB
    }
}
~~~

The validator must descend into nested objects and attach errors to the exact location of the offending attribute.

### 6.1. Nested Objects

Nested objects group related attributes:

~~~text
service "api" {
    resources {
        cpu = 2
        memory = 4GB
    }
}
~~~

The schema can require `resources` to be an object containing `cpu` and `memory`, each with its own type and constraints.

### 6.2. Lists

~~~text
ports = [8080, 8443]
~~~

The schema can specify:

~~~text
ports: List<Port> minItems(1) uniqueItems
~~~

The validator checks each element, item count, and uniqueness.

### 6.3. Maps

~~~text
labels = {
    team = "platform"
    environment = "production"
}
~~~

The schema can require keys to be `String` and values to be `String`, or enforce a pattern on keys.

### 6.4. Tuples

Tuples have fixed element counts and positional types:

~~~text
coordinates: Tuple<Decimal, Decimal>
~~~

Unlike homogeneous lists, tuples can require the first and second elements to carry distinct types or meanings.

## 7. Enums and Allowed Value Sets

Enums restrict an attribute to a set of known values.

~~~text
enum Environment {
    DEVELOPMENT
    STAGING
    PRODUCTION
}

schema Deployment {
    environment: Environment required
}
~~~

Configuration:

~~~text
environment = PRODUCTION
~~~

The value `TESTING` will be invalid if the enum does not define that member.

### 7.1. String-Backed Enums

A DSL may allow:

~~~text
environment = "production"
~~~

The schema must define casing, aliases, and case-sensitivity rules.

### 7.2. Unknown Enum Values

For data coming from external systems, newer enum values may appear. The validator needs a policy: reject, preserve the raw value, map to `UNKNOWN`, or warn. The choice depends on safety and compatibility requirements.

### 7.3. Enums with Metadata

Enum members can carry descriptions, aliases, or deprecation status:

~~~text
enum Environment {
    DEVELOPMENT
    STAGING
    PRODUCTION
    @deprecated("Use STAGING")
    PRE_RELEASE
}
~~~

This metadata supports validation, completion, and documentation.

## 8. Constraints

Constraints are additional conditions a value must satisfy beyond its data type.

### 8.1. Minimum and Maximum

~~~text
replicas: Integer min(1) max(100)
~~~

The validator verifies that the value falls within the permitted interval.

### 8.2. Length

~~~text
name: String minLength(1) maxLength(64)
~~~

Length may be measured in code points, grapheme clusters, or another unit. The DSL should specify clearly if length limits matter for Unicode.

### 8.3. Pattern

~~~text
resourceName: String pattern("^[a-z][a-z0-9-]*$")
~~~

Patterns typically use regular expressions. Specify the regex dialect, Unicode handling, and complexity limits to guard against excessive backtracking.

### 8.4. Format

~~~text
endpoint: URL
email: EmailAddress
createdAt: Timestamp
~~~

Format validators check structural shape. A syntactically valid URL does not guarantee the endpoint is reachable; that is a separate check.

### 8.5. Unique

~~~text
ports: List<Port> uniqueItems
~~~

The `unique` constraint requires elements not to repeat under a defined equality rule.

### 8.6. Multiple-Of

~~~text
memory: Size multipleOf(256MB)
~~~

This constraint can require capacities to be multiples of an allocation unit.

### 8.7. Allowed and Forbidden Values

~~~text
region: String allowed("asia-east1", "asia-southeast1")
~~~

`forbidden` or `not` can exclude specific value sets. Avoid overlapping negative constraints that become hard to reason about.

## 9. Default Values

A default is the value used when the author does not supply an attribute according to schema rules.

~~~text
schema Service {
    replicas: Integer default(1)
    enabled: Boolean default(true)
    restartPolicy: String default("on-failure")
}
~~~

### 9.1. When Defaults Apply

Defaults may be applied during object parsing, schema normalization, validated model construction, or runtime reads. Timing must be consistent because it affects diagnostics, serialization, and distinguishing source values from effective values.

### 9.2. Static vs. Dynamic Defaults

Static defaults are fixed values like `1` or `true`. Dynamic defaults may depend on the environment or other variables.

~~~text
region: Region default(environment.defaultRegion)
~~~

Dynamic defaults must have controlled dependencies and evaluation timing. If they depend on networking or secret stores, validation may need to separate static checks from preflight checks.

### 9.3. Defaults Do Not Bypass Constraints

If `replicas` defaults to `0` while its constraint requires minimum `1`, the schema is self-contradictory. Schema compilers should catch this design error.

### 9.4. Displaying Effective Values

A CLI can provide an inspect command to show configuration after defaults are applied:

~~~bash
dsl config show --effective project.dslproj
~~~

Distinguish values written in source from values derived from defaults.

## 10. Unknown Fields and Strictness

When configuration contains an attribute absent from the schema, the validator needs a clear policy.

~~~text
service "catalog" {
    replica = 3
}
~~~

If the schema defines `replicas`, the attribute `replica` may be a typo.

### 10.1. Strict Mode

In strict mode, unknown fields are typically errors:

~~~bash
dsl check --strict project.dslproj
~~~

### 10.2. Permissive Mode

In extensible DSLs, unknown fields may be retained or ignored to support plugins. However, silently ignoring them easily masks typos.

### 10.3. Extension Namespaces

A balanced approach requires extension fields to use an explicit namespace:

~~~text
service "catalog" {
    replicas = 3
    x-monitoring.scrape = true
}
~~~

Schemas can permit an `x-` prefix or registered plugin namespaces while still rejecting typos on standard attributes.

### 10.4. Suggesting Close Names

When encountering `replica`, the validator can suggest `replicas` if similarity is high. Suggestions should not auto-edit data without user request.

## 11. References and Relationships Between Resources

Configurations often define multiple interconnected resources.

~~~text
network "private" {
    cidr = "10.0.0.0/16"
}

service "catalog" {
    network = ref("private")
}
~~~

The validator must confirm that the referenced resource exists, has the right type, lies within visible scope, is authorized if the DSL enforces access control, and does not create forbidden dependency cycles.

### 11.1. Name Resolution

Reference names can be local names, qualified names, or imported symbols. The validator should reuse the same name-resolution mechanism as the rest of the compiler.

### 11.2. Type-Safe References

If an attribute expects a `Network`, referencing a `Database` must be rejected even if that resource exists.

### 11.3. Dependency Graphs

References can form a dependency graph:

~~~text
service.catalog ---> network.private
service.catalog ---> secret.api-key
database.orders ---> network.private
~~~

The graph helps detect missing references, cycles, and resource creation order.

### 11.4. Circular References

Certain circular relationships may be valid, though most DSLs forbid a resource from depending directly or indirectly on itself. Validators must specify which edge types are permitted to form cycles.

## 12. Cross-Field Validation

An attribute may be valid in isolation yet invalid in combination with another attribute.

For example:

~~~text
database "orders" {
    encryption = true
    encryptionKey = "secret.orders"
}
~~~

Rules may require `encryptionKey` whenever `encryption` is `true`.

### 12.1. Required-If

~~~text
if tls == true then certificate is required
~~~

### 12.2. Mutually Exclusive

~~~text
exactlyOne(publicEndpoint, privateEndpoint)
~~~

Or:

~~~text
notBoth(manualAddress, automaticAddress)
~~~

### 12.3. Dependent Ranges

For instance, `maxReplicas` must be greater than or equal to `minReplicas`.

~~~text
scaling {
    minReplicas = 2
    maxReplicas = 10
}
~~~

### 12.4. Object-Level Validation

An object validator can inspect the whole object rather than a single value:

~~~text
validateScaling(config):
    require config.minReplicas >= 1
    require config.maxReplicas >= config.minReplicas
~~~

Diagnostics should attach to the offending field or both related fields.

## 13. Domain Validation

Domain validation enforces domain-specific rules that generic types and primitive constraints cannot adequately express.

Examples in a service deployment DSL:

- A region does not support the chosen instance type.
- Replicas exceed the subscription quota.
- A storage class does not support the encryption mode.
- Two resources request the same IP address.
- A policy forbids public endpoints in production.

### 13.1. Separating Static Rules from Environment Rules

Static rules can be checked from the schema and project alone, such as prohibiting `debug` in production. Environment rules require querying external state, such as remaining quota.

Separate static validation from network-dependent preflight checks so `check` stays fast and runs offline.

### 13.2. Per-Environment Policies

~~~text
policy production {
    require encryption = true
    forbid publicEndpoint
    require replicas >= 2
}
~~~

The validator must determine which environment is active and which policies apply.

### 13.3. Policy Conflicts

If two policies impose contradictory requirements, the compiler or policy engine should report a policy configuration error rather than arbitrarily picking one side.

## 14. Schema Composition and Reuse

Large schemas are usually built from smaller reusable parts.

### 14.1. Reusable Schemas

~~~text
schema Metadata {
    labels: Map<String, String>
    annotations: Map<String, String>
}

schema Service {
    metadata: Metadata
    replicas: Integer min(1)
}
~~~

### 14.2. Composition

A schema can compose multiple schemas:

~~~text
schema Deployable = Metadata + NetworkConfig + ResourceLimits
~~~

Composition must specify how to handle duplicate field names, conflicting constraints, and differing defaults.

### 14.3. Inheritance

A DSL may support schema inheritance:

~~~text
schema BaseService {
    name: String required
    replicas: Integer default(1)
}

schema WebService extends BaseService {
    port: Port required
}
~~~

When inheriting, specify whether subclasses may relax base constraints. Generally, child schemas should not weaken guarantees relied upon by consumers of the parent schema.

### 14.4. Unions and Discriminated Unions

An attribute may accept one of several structures:

~~~text
storage =
    LocalStorage { path = "/data" }
  | CloudStorage { bucket = "catalog-data" }
~~~

A discriminator such as `kind = local` helps the validator determine which schema branch applies.

### 14.5. Composition Conflicts

If two schemas both declare `timeout` with different types or defaults, report a conflict or require an explicit override. Never silently take whichever definition loaded last.

## 15. Schemas and JSON Schema

JSON Schema is a widely used format for describing and validating JSON data. A configuration DSL can maintain an internal schema and generate JSON Schema to integrate with editors or external tools.

JSON Schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["name", "replicas"],
  "properties": {
    "name": {
      "type": "string",
      "minLength": 1
    },
    "replicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "enabled": {
      "type": "boolean",
      "default": true
    }
  },
  "additionalProperties": false
}
~~~

### 15.1. Mapping DSL Schemas to JSON Schema

Concepts like objects, `required`, types, `enum`, `minimum`, and `pattern` usually map fairly directly.

Complex domain rules such as resource references, quota checks, or environment queries cannot be fully expressed in JSON Schema. A custom validator is required for those.

### 15.2. Schema Dialects

JSON Schema has multiple dialects/versions. Generators must declare the target dialect and emit only supported keywords.

### 15.3. `additionalProperties`

This setting controls undeclared properties. `false` catches typos; open schemas may allow extensions. The choice depends on DSL design.

### 15.4. Defaults in JSON Schema

The `default` keyword is primarily descriptive metadata; validators do not automatically populate values. If the DSL needs materialized defaults, a separate normalization pass is required.

## 16. Validation Pipeline in a Compiler

A typical pipeline:

~~~text
Source files
    |
    v
Lexing and parsing
    |
    v
AST construction
    |
    v
Schema loading and resolution
    |
    v
Name and reference resolution
    |
    v
Type checking
    |
    v
Constraint validation
    |
    v
Cross-resource and domain validation
    |
    v
Normalized validated model
    |
    v
Code generation / execution
~~~

### 16.1. Load Schema

Schemas may be built in, imported from modules, or fetched from packages. Resolve versions and dependencies before validating.

### 16.2. Build Model

The parser produces an AST. The compiler can transform the AST into a strongly typed model for the validator to inspect.

### 16.3. Resolve References

Resource names and symbols resolve to concrete identities. This step needs scope, module, and visibility information.

### 16.4. Type Check

Check that values and expressions match attribute types. Type inference or coercion may occur if permitted by the DSL.

### 16.5. Constraints and Domain Rules

Run predicates, cross-field rules, and policies.

### 16.6. Normalization

Apply defaults, standardize units, canonicalize names, or build a uniform representation. Preserve source provenance so diagnostics and tooling know which values were authored vs. synthesized.

### 16.7. Produce Validated Model

Only once severe errors are cleared should the compiler produce a model marked `validated` for downstream stages. Never pass half-valid objects to code generators without explicit status tracking.

## 17. Validation Diagnostics

A helpful validator clearly states what is wrong, where, why, and how to fix it.

~~~text
service.dsl:4:16: error DSL-SCHEMA-0012:
replicas must be at least 1; found 0

  replicas = 0
              ^
Hint: set replicas to a positive integer.
~~~

### 17.1. Components of a Diagnostic

A diagnostic may contain:

- Stable code.
- Severity.
- Message.
- Source range.
- Related locations.
- Hint or documentation link.
- Additional payload for code actions.

### 17.2. Severity

Common levels:

- Error: configuration cannot be accepted.
- Warning: configuration can run but carries risk or uses deprecated features.
- Information: helpful informational note.
- Hint: improvement suggestion.

### 17.3. Stable Error Codes

Codes like `DSL-SCHEMA-0012` help users look up documentation, filter diagnostics, and write tests. Never change codes arbitrarily if scripts or editors rely on them.

### 17.4. Source Ranges

Attach errors to the specific field or value involved. When an error spans two fields, use a primary location plus a related location pointing to both.

### 17.5. Fix Suggestions

Hints should be concrete without guessing unknown business data. Suggesting `replicas` must be at least `1` is clear; guessing `3` might not fit business requirements.

### 17.6. Error Grouping and Cascading Suppression

One error can trigger many cascading errors. Validators should avoid emitting hundreds of unhelpful diagnostics after a root schema or reference fails to resolve.

## 18. Validation on Incomplete Source

In an editor, users are frequently mid-typing. Validators must distinguish definite errors from transient errors caused by incomplete source.

For example:

~~~text
service "catalog" {
    replicas =
}
~~~

The parser can emit an error node. The semantic analyzer should not emit extra speculative type errors like "`replicas` has unknown type" when the root cause is simply a missing expression.

### 18.1. Error Recovery

Parsers can construct a partial AST and keep analyzing subsequent regions. Validators should skip or downgrade severity on checks depending on error nodes.

### 18.2. Incomplete Values

When a field has a partial value, the editor can surface completion or hints rather than a final validation error.

### 18.3. Snapshot-Scoped Validation

Validation results should be tied to a document/workspace version. When source changes, stale diagnostics must be replaced or invalidated.

## 19. Validation in CLI and IDE

Schemas and validators can serve both the command line and editors.

### 19.1. CLI Validation

~~~bash
dsl check project.dslproj
~~~

The CLI typically checks the entire project and returns an exit code. It may output JSON or SARIF for CI.

### 19.2. IDE Validation

IDEs typically validate open files via incremental updates. Diagnostics appear as the user types.

### 19.3. Sharing Validation Services

CLI and IDE should share the exact same schema resolver, type checker, and domain validator. Differences should be limited to input delivery, execution timing, and presentation.

### 19.4. Full Validation vs. Incremental Validation

Full validation checks the whole project. Incremental validation recomputes only areas affected by edits using dependency graphs and snapshots.

Incremental results must match full validation for the same source version.

## 20. Validation and External Dependencies

Schemas may depend on external modules or packages outside the project.

~~~text
import cloud.compute.v2

service "catalog" {
    machineType = ComputeType.MEDIUM
}
~~~

The validator needs to know whether dependencies resolved, which version is active, whether the schema package is compiler-compatible, whether symbols are exported, and whether the package is trusted by policy.

### 20.1. Lockfiles

Lockfiles pin dependency versions so validation yields reproducible results.

### 20.2. Offline Validation

If dependencies are cached, the validator can run offline. If a schema package is missing, report it explicitly rather than silently skipping rules.

### 20.3. Remote Schemas

If schemas are fetched from a remote registry, require caching, version pinning, timeouts, and source verification. Never re-download schemas uncontrollably on every keystroke or every validation run.

## 21. Schema Evolution and Versioning

Schemas evolve over time as DSLs add attributes or revise rules. Compatibility policies are essential.

### 21.1. Adding Optional Fields

~~~text
schema Service {
    name: String
    replicas: Integer
    description: String?
}
~~~

Adding optional fields is usually backward compatible if newer readers accept older configs omitting `description`.

### 21.2. Adding Required Fields

Adding required fields can invalidate existing configurations. Meaningful defaults, migrations, or transition periods are needed.

### 21.3. Renaming Fields

Renaming a field effectively deletes the old field and adds a new one for persisted data. Aliases or migrations may be required.

### 21.4. Changing Types

Changing types requires checking existing data, convertibility, and semantics. Parseability alone does not guarantee preserved meaning.

### 21.5. Deprecation

A field can be marked deprecated prior to removal:

~~~text
@deprecated(since = "2.1", replacement = "replicas")
instanceCount: Integer
~~~

The validator can emit warnings and document the planned removal timeline.

### 21.6. Schema Versions

Schemas or projects can carry explicit version numbers:

~~~text
schema Service version 2 {
    name: String
    replicas: Integer default(1)
}
~~~

The compiler must know which schema versions are supported and how older data is upgraded.

## 22. Schema Migration and Normalization

Migration converts data from an older schema to a newer schema. Normalization transforms valid data into a canonical representation.

### 22.1. Migration

For example, renaming `instanceCount` to `replicas`:

~~~text
migration Service_v1_to_v2 {
    rename instanceCount -> replicas
}
~~~

Migrations must specify behavior when both fields appear or when legacy data lacks the field.

### 22.2. Normalization

For example, normalizing `region` to lowercase:

~~~text
region = "ASIA-SOUTHEAST1"
~~~

The validated model can store canonical `asia-southeast1` if the DSL specifies case-insensitivity. Retain source mappings so editors still point back to the original text.

### 22.3. Pre- and Post-Migration Validation

Migrations should validate input against the old schema, transform it, and then validate against the new schema. If any record cannot be migrated, report it under an explicit continue/abort policy.

### 22.4. Never Silently Fix Errors

Normalization should not rewrite invalid data into different data without a published rule. Automatically trimming strings or changing units can silently alter meaning unless authorized by schema.

## 23. Validation and Security

Configuration can govern resources, access permissions, networking, secrets, and processes. Validation is an important defense layer, though it does not replace authorization or runtime security.

### 23.1. Path Traversal

~~~text
output = "../../sensitive"
~~~

If a command may write only inside the project root, resolve canonical paths and check boundaries before writing. Simple checks for `../` substrings can fail when symlinks exist.

### 23.2. URLs and Network Targets

Syntax-checking a URL does not guarantee an endpoint is safe. If the DSL fetches URLs, enforce scheme, host, redirect, and network boundary policies at execution time.

### 23.3. Secret Values

~~~text
apiKey: Secret required
~~~

Validators must never print raw secrets in diagnostics, logs, or normalized config output. Report declared/missing status without disclosing values.

### 23.4. Regex and Expression Constraints

If schemas allow user-supplied validation expressions, bound execution time, complexity, and privileges to prevent denial of service or unintended code execution.

### 23.5. Resource Limits

Schema validation should also cap file size, object depth, element counts, and string lengths when validating untrusted inputs.

## 24. Validation Performance

Large projects may contain thousands of resources and complex dependencies. Validation must stay fast while preserving accuracy.

### 24.1. Tiered Validation

Run cheap checks first—syntax, field presence, and primitive types. Run expensive checks like network preflight only when requested or via dedicated commands.

### 24.2. Schema Caching

Resolved schema packages can be cached by version and content hash.

### 24.3. Result Caching

Validation results can be cached by input hash, schema version, dependency graph, and policy configuration. Missing any dependency in the cache key causes stale results.

### 24.4. Incremental Validation

When one field changes, recompute only rules depending on that field and related resources. Track dependencies between values and validation rules.

### 24.5. Diagnostic Caps

One root error can trigger many downstream errors. You may cap total diagnostics, provided the output warns that results were truncated and validation is incomplete.

## 25. Testing Schemas and Validators

Schemas and validation must be tested with both valid and invalid inputs.

### 25.1. Positive Cases

~~~text
service "catalog" {
    replicas = 3
    enabled = true
}
~~~

Schema-compliant configurations must be accepted.

### 25.2. Negative Cases

~~~text
service "catalog" {
    replicas = "three"
    unknownOption = true
}
~~~

Test type errors, missing fields, unknown fields, and constraints.

### 25.3. Boundary Tests

If `replicas` has range `1..100`, test:

- `0`: below minimum.
- `1`: exact minimum.
- `100`: exact maximum.
- `101`: above maximum.

### 25.4. Cross-Field Tests

Test field combinations, not just individual fields—such as TLS enabled without a certificate, or `minReplicas` exceeding `maxReplicas`.

### 25.5. Reference Tests

Test valid references, wrong-type references, invisible references, cyclic references, and unresolved dependencies.

### 25.6. Property-Based Tests

Generate randomized inputs matching the schema and verify the validator accepts valid inputs and rejects invariant violations.

### 25.7. Diagnostic Snapshots

Snapshot tests capture diagnostic outputs to detect unintended regressions in messages, error codes, and source ranges. Understand every change before updating snapshots.

### 25.8. Compatibility Tests

Test new schema versions against legacy configuration fixtures to confirm migrations and backward compatibility adhere to policy.

## 26. Comprehensive Example: Service Schema

Suppose a DSL defines the schema:

~~~text
enum Region {
    ASIA_SOUTHEAST1
    US_CENTRAL1
}

schema Resources {
    cpu: Decimal min(0.25) max(64)
    memory: Size min(256MB)
}

schema Service {
    name: String required pattern("^[a-z][a-z0-9-]*$")
    replicas: Integer default(1) min(1) max(50)
    region: Region required
    image: ImageReference required
    enabled: Boolean default(true)
    resources: Resources required
}
~~~

Valid configuration:

~~~text
service "catalog" {
    name = "catalog"
    replicas = 3
    region = ASIA_SOUTHEAST1
    image = "registry.example.com/catalog:v2"
    resources {
        cpu = 2
        memory = 4GB
    }
}
~~~

Invalid configuration:

~~~text
service "Catalog API" {
    name = "Catalog API"
    replicas = 0
    region = MOON_BASE
    image = "not a valid image"
    resources {
        cpu = 0
        memory = 64MB
    }
}
~~~

The validator detects the pattern mismatch on `name`, `replicas` below minimum, non-existent `region` enum value, malformed image reference, `cpu` below minimum, and `memory` below minimum.

Because `resources` is a required object, omitting that block is also an error. After validation, the compiler can apply defaults for `enabled` and `replicas` if omitted in source.

## 27. Example Schema for a Database

~~~text
enum DatabaseEngine {
    POSTGRES
    MYSQL
}

schema Database {
    engine: DatabaseEngine required
    version: String required
    storage: Size min(10GB) max(10TB)
    encrypted: Boolean default(true)
    backupRetentionDays: Integer min(1) max(365) default(7)
}

validate Database {
    if engine == MYSQL then version must be supportedMysqlVersion(version)
    if engine == POSTGRES then version must be supportedPostgresVersion(version)
    if environment == PRODUCTION then encrypted must be true
}
~~~

Configuration example:

~~~text
database "orders" {
    engine = POSTGRES
    version = "16"
    storage = 100GB
}
~~~

The schema validator checks types and ranges. The domain validator verifies the version is supported and production policy is satisfied. `encrypted` and `backupRetentionDays` receive their defaults.

## 28. Validation Results and Validated Models

A clean architecture separates validation results from the source AST:

~~~text
ValidationResult {
    status: Valid | Invalid
    diagnostics: List<Diagnostic>
    model: Optional<ValidatedModel>
}
~~~

When no errors occur, `ValidatedModel` holds resolved and normalized values. For example:

~~~text
Source:
    replicas = 3
    enabled omitted

Validated model:
    replicas = 3
    enabled = true
~~~

### 28.1. Provenance

Each value in the validated model can retain its provenance: authored directly, derived from a default, migrated, or computed from an expression. Provenance enables diagnostics and inspection tools to explain effective values.

### 28.2. Never Treat Invalid Models as Valid

If validation fails, downstream stages must know the status. Code generators should never assume all attributes are populated or all references are resolved.

### 28.3. Partial Results

Editors may need a partial semantic model to provide completion and hover even while files contain errors. Mark partial results explicitly to distinguish them from validated models used for execution.

## 29. Integrating Schemas with Editors

Schemas power rich authoring experiences:

- Completion suggesting valid fields in context.
- Hover showing types, defaults, and descriptions.
- Diagnostics flagging unknown fields or invalid values.
- Go to definition jumping to schema declarations.
- Rename updating references by symbol identity.
- Documentation generators producing reference guides.

### 29.1. Schema-Driven Completion

Inside an empty `service` block, the editor can suggest `name`, `replicas`, `region`, `image`, and `resources`, while excluding already-declared fields if the schema forbids duplicates.

### 29.2. Hover Metadata

Hovering over `replicas` can display type `Integer`, default `1`, range `1..50`, and description.

### 29.3. Consistent Diagnostics

IDEs and CLIs should share validation and error codes so the same configuration never yields conflicting outcomes.

## 30. Common Mistakes

**Equating parsing with validation.** A syntactically valid structure can still fail type checking or domain rules.

**Checking only primitive types.** Configurations also involve constraints, references, cross-field rules, and domain semantics.

**Confusing absent with null.** Those two states can carry distinct meanings and affect defaults.

**Permitting unknown fields without policy.** This hides typos and allows broken configurations through.

**Applying defaults inconsistently.** CLI, IDE, and runtime may interpret the same configuration differently.

**Using static validation to assert external state.** A well-formed URL does not prove the service is reachable or the user has access.

**Failing to attach diagnostics to source ranges.** Users struggle to locate the offending field.

**Emitting excessive cascading errors.** A single unresolved reference can flood users with unhelpful secondary errors.

**Fetching remote schemas without control.** Builds slow down or yield varying results over time.

**Ignoring schema versioning.** Legacy configurations may be parsed under new rules without migrations.

**Mutating data inside validation.** Value changes belong in explicit normalization or migration steps.

**Feeding unvalidated data to code generation without status tracking.** Backends may generate broken artifacts or fail obscurely.

## 31. Key Takeaways

- Schemas describe the structure, types, attributes, defaults, and constraints of configuration data.
- Validation verifies whether data conforms to the schema and domain rules.
- Parsing checks grammar; validation checks structure, types, constraints, references, and semantics.
- Primitive types, domain types, collections, enums, and nested objects model data clearly.
- Required, optional, nullable, absent, and default require explicit semantics.
- Constraints verify ranges, lengths, patterns, formats, uniqueness, and allowed values.
- Cross-field and domain validation enforce relationships across attributes or resources.
- Reference validation requires name resolution, visibility checks, and dependency graphs.
- Validation pipelines should separate static checks from environment- or network-dependent preflight checks.
- Diagnostics need stable codes, severities, messages, source ranges, and helpful hints.
- CLIs and IDEs should share the same schema resolver and validation service.
- Schema versioning, migrations, and deprecation allow controlled evolution.
- Validated models should be kept distinct from source ASTs and editor partial models.
- Validation is a defensive layer; security and authorization must still be enforced at execution time.

## 32. Self-Check Questions

1. What is a schema and how does it serve as a contract in a configuration DSL?
2. Distinguish schema, data, grammar, and validation.
3. Why can a program parse successfully yet fail validation?
4. Distinguish syntax, structural, type, constraint, reference, and domain validation.
5. How do required, optional, and nullable differ?
6. How do absent and explicit `null` affect default values?
7. Give examples of range, pattern, uniqueness, and allowed-value constraints.
8. Which relationships does cross-field validation inspect?
9. Why does reference validation require symbol resolution and dependency graphs?
10. How do strict mode and permissive mode handle unknown fields differently?
11. Which rules can JSON Schema express, and which require a custom validator?
12. What steps make up a typical validation pipeline?
13. Why do IDEs need partial validation on incomplete source?
14. How do you ensure consistent validation outcomes between CLI and IDE?
15. How do schema migration and normalization differ?
16. Why should validators never silently mutate input data?
17. What security risks relate to paths, URLs, secrets, and expression constraints?
18. Design a schema and cross-field rules for a service with TLS, replicas, region, and a certificate.
