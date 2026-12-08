# Configuration Declarations

In many software systems, application behavior is not determined solely by source code. It also depends on the runtime environment, provisioned resources, service connections, security policies, business rules, and operational parameters. A **Configuration Domain-Specific Language (Configuration DSL)** provides a specialized language to describe that information in a clear structure.

An important part of a configuration DSL is the **configuration declaration**: how an author declares an object, attribute, resource, component, or rule along with its values and relationships. Declarations help describe the desired state of the system so tools can analyze, validate, merge, deploy, or transform it into a format the target platform understands.

For example, an infrastructure DSL might describe a service:

~~~text
service "orders-api" {
    image = "example/orders:2.4"
    replicas = 3

    resources {
        cpu = "500m"
        memory = "512Mi"
    }

    network = network.backend
}
~~~

This declaration describes a service with a name, image, replica count, resources, and a referenced network. The author focuses on the desired state. The DSL tooling can type-check, verify that the network exists, apply defaults, and then generate manifests for the deployment platform.

Configuration declarations are not merely syntax for assigning values. A good design needs to specify which names are valid, what types values belong to, which attributes are required, which blocks can be nested, the scope of references, how default values are handled, and the precedence order when multiple configuration sources exist.

## 1. What Is a Configuration Declaration?

A **configuration declaration** is a construct in a DSL used to describe a configuration component and its characteristics. That component may be:

- An application or service.
- A database, network, queue, or storage.
- An environment such as development, staging, or production.
- A rule or policy.
- A workflow or task.
- A schema, module, or package.
- A group of parameters for another component.

A declaration typically has the following parts:

1. An object kind or opening keyword.
2. An identifier name if the object needs to be referenced.
3. Attributes and values.
4. Child blocks describing nested structure.
5. References to other objects.
6. Metadata or annotations if the DSL supports them.

For example:

~~~text
database "orders" {
    engine = "postgres"
    version = "16"
    storage = storage.ordersData
}
~~~

Here, `database` is the object kind, `orders` is the name, `engine` and `version` are attributes, and `storage.ordersData` is a reference to another declaration.

### 1.1. Declaration vs. Value Assignment

In many DSLs, attribute syntax has the form:

~~~text
replicas = 3
~~~

It looks like an assignment statement in a programming language, but its meaning is usually declaring a configuration value in a declarative model. It is not necessarily a statement that mutates a variable at execution time.

This distinction is important:

- An assignment in an imperative language can mutate state according to execution order.
- A configuration attribute describes the desired value of a field in an object.
- Tooling can read all declarations, validate them, and decide how to apply them.

### 1.2. Declaration vs. Definition

Some DSLs distinguish a declaration from a definition:

- A declaration introduces the name and kind of a component.
- A definition provides the full body or configuration.

A small DSL may use the same construct for both. If forward references, modules, or partial declarations exist, it is necessary to clearly specify how declarations and definitions are combined.

## 2. Declarative Thinking vs. Imperative Thinking

Configuration DSLs are typically **declarative**: the author describes what state the system needs to reach, while the tooling decides how to create or update that state.

Declarative example:

~~~text
service "catalog" {
    replicas = 4
}
~~~

Imperative example:

~~~text
createService("catalog")
setReplicaCount("catalog", 4)
~~~

Both approaches can lead to similar outcomes, but the processing model differs. With declarations, the engine can compare the desired state against the current state and generate a change plan. With imperative commands, the execution order of statements usually dictates behavior directly.

### 2.1. Desired State

Configuration declarations typically describe **desired state**. For example, `replicas = 4` means the service should have four running instances. If only three currently exist, the orchestration system can create one more.

Desired state can be used in many ways:

- Generating configuration for a target system.
- Creating a change plan.
- Comparing desired configuration with current configuration.
- Detecting drift.
- Periodically synchronizing state.

### 2.2. Idempotent Application

If the engine applies the same declaration multiple times without creating unintended duplicate resources, the operation is idempotent according to the engine's contract.

The declaration:

~~~text
queue "orders" {
    durable = true
}
~~~

Should not be interpreted as creating another new queue with a different name on every run. The engine typically identifies resources by identity and updates state if needed.

### 2.3. When Are Imperative Statements Needed?

A configuration DSL may still contain expressions, functions, or actions. However, it is necessary to define the boundary between:

- Describing state.
- Computing configuration values.
- Executing side effects.

Keeping configuration declarations low in side effects makes analysis, review, and result reproducibility easier.

## 3. Basic Structure of a Declaration

A DSL may choose syntax close to JSON, YAML, HCL, or a custom design. For example:

~~~text
service "payment-api" {
    replicas = 2
    public = false
    image = "payment:1.8"
}
~~~

Components:

| Component | Example | Role |
|---|---|---|
| Keyword | service | Identifies the declaration kind |
| Identifier | payment-api | Identifies the object |
| Block | { ... } | Groups content belonging to the object |
| Attribute | replicas | Configuration field name |
| Expression | 2 | Value or expression |
| Reference | network.backend | Link to another object |

### 3.1. Declaration Keywords

Keywords indicate what kind of object is being defined. For example:

~~~text
service "api" { ... }
database "main" { ... }
network "private" { ... }
environment "production" { ... }
~~~

The DSL needs to specify which keywords are allowed at the module level, environment level, or inside a specific block.

### 3.2. Identifier Names

Names are often used to reference a declaration from elsewhere. A DSL needs to specify:

- Valid characters.
- Whether names are case-sensitive or case-insensitive.
- Whether hyphens are allowed.
- Whether names are unique within a module or across the entire project.
- Whether namespaces are allowed.
- Whether duplicate names are allowed in different scopes.

For example:

~~~text
network "backend" { ... }
service "orders" {
    network = network.backend
}
~~~

The name `backend` is used as the resource's identity within the appropriate scope.

### 3.3. Attributes

An attribute describes a single field or a structured value:

~~~text
replicas = 3
enabled = true
region = "ap-southeast-1"
~~~

The checker needs to know whether the attribute is allowed in the current object kind, which data type is accepted, and whether the value satisfies constraints.

### 3.4. Nested Blocks

Blocks group attributes that belong to the same concept:

~~~text
service "api" {
    resources {
        cpu = "500m"
        memory = "512Mi"
    }

    healthCheck {
        path = "/health"
        interval = 10s
    }
}
~~~

Nested blocks help the model reflect the domain structure, though block types, nesting depth, and occurrence counts must be constrained if the schema requires it.

## 4. Data Types in Configuration Declarations

Configuration values are not just strings. A DSL should have a clear type system for accurate validation and conversion.

Common types:

| Type | Example | Meaning |
|---|---|---|
| Boolean | true | On/off toggle |
| Integer | 3 | Whole number |
| Decimal | 0.75 | Decimal number |
| String | "production" | Text |
| Duration | 30s, 5m | Time duration |
| Size | 512Mi, 2Gi | Storage/memory capacity |
| List | ["a", "b"] | List |
| Map | { key = "value" } | Key-value mapping |
| Object | Block with fields | Structured object |
| Enum | "read-only" | A value from a finite set |
| Reference | network.backend | Reference to another declaration |
| Optional | null or absent | Value that may not exist |

### 4.1. Boolean

Booleans are suitable for on/off options:

~~~text
enabled = true
public = false
~~~

The DSL needs to decide whether forms like `yes`/`no` or `1`/`0` are accepted. Limiting multiple ways to write the same value keeps configuration consistent.

### 4.2. Integers and Decimals

Integers are commonly used for counts, limits, or ports:

~~~text
replicas = 3
port = 8080
~~~

Decimals are used for ratios or weights:

~~~text
trafficWeight = 0.25
~~~

The checker needs to define ranges, overflow behavior, and rounding rules. For currency or values requiring decimal precision, binary floating-point should not be the default.

### 4.3. Strings and Escaping

Strings may contain quotes, newlines, or special characters:

~~~text
description = "Public API for order management"
message = "Line one\nLine two"
~~~

The grammar must define escape sequences and encoding. When generating configuration for a target, the emitter must re-encode literals according to the target format's rules.

### 4.4. Duration and Size

Explicit units help prevent confusion:

~~~text
timeout = 30s
cacheTtl = 5m
memory = 512Mi
disk = 20Gi
~~~

The checker can verify supported units, non-negative values, and reasonable bounds. If unitless numbers are allowed, a clear default unit must be defined.

### 4.5. Lists and Maps

Lists are used when order matters or multiple values are needed:

~~~text
allowedOrigins = [
    "https://app.example",
    "https://admin.example"
]
~~~

Maps are used when key-value mappings are needed:

~~~text
labels = {
    team = "commerce"
    tier = "backend"
}
~~~

The DSL needs to specify whether maps preserve order, whether keys are unique, and how duplicate keys are handled.

### 4.6. Enum

Enums restrict valid values:

~~~text
access = "read-only"
~~~

If only `read-only`, `read-write`, and `admin` are accepted, the checker can report an error when encountering another value. Enums reduce typos and make documentation clearer.

### 4.7. Reference

A reference links one declaration to another object:

~~~text
network "backend" { ... }

service "api" {
    network = network.backend
}
~~~

References have their own type and must be resolved. Any string with the same text should not be treated as equivalent to a validated reference.

## 5. Declaration Schemas

A **schema** describes the shape and validity rules of a declaration kind. It defines attributes, types, child blocks, requiredness, default values, and constraints.

Conceptual schema example:

~~~yaml
type: Service
attributes:
  image:
    type: String
    required: true
  replicas:
    type: Integer
    required: false
    default: 1
    minimum: 1
    maximum: 100
  public:
    type: Boolean
    default: false
blocks:
  resources:
    required: false
    maxOccurrences: 1
    attributes:
      cpu:
        type: CpuQuantity
      memory:
        type: MemorySize
~~~

Schemas help the parser or checker understand what content is valid in each context.

### 5.1. Allowed Attributes

If a `service` declaration contains an unknown attribute:

~~~text
service "api" {
    repilcas = 3
}
~~~

The checker can detect that `repilcas` does not exist and suggest `replicas` if the name edit distance is close enough.

### 5.2. Required Attributes

Some fields are mandatory:

~~~text
service "api" {
    replicas = 2
}
~~~

If `image` is required, the checker reports a missing `image`. A missing field must be distinguished from a field with a `null` value; the two cases may have different semantics.

### 5.3. Block Cardinality

A schema can specify that a block is:

- Optional.
- Required exactly once.
- Allowed to appear multiple times.
- Subject to a minimum or maximum occurrence count.

For example:

~~~text
service "api" {
    port {
        name = "http"
        number = 8080
    }

    port {
        name = "metrics"
        number = 9090
    }
}
~~~

If the schema allows multiple `port` blocks, this structure is valid. If only one block is permitted, the checker must report a duplicate block.

### 5.4. Conditional Schemas

An attribute may become required when another option is enabled:

~~~text
service "api" {
    tls = true
    certificate = secret.apiCertificate
}
~~~

When `tls = true`, `certificate` may be required. When `tls = false`, that field may be disallowed or unnecessary. This is a cross-attribute constraint, typically requiring domain validation.

## 6. Default Values

Default values are used when an author does not declare an optional attribute. They make configurations shorter and provide consistent behavior.

For example:

~~~text
service "api" {
    image = "api:1.0"
}
~~~

If the schema specifies `replicas` defaults to `1` and `public` defaults to `false`, the model after applying defaults is equivalent to:

~~~text
service "api" {
    image = "api:1.0"
    replicas = 1
    public = false
}
~~~

### 6.1. Schema Defaults vs. Environment Defaults

There may be multiple sources of defaults:

- Language or schema defaults.
- Module defaults.
- Environment defaults.
- Defaults provided by the host application.

Precedence order and evaluation timing must be specified. Users should never have to guess where the final value came from.

### 6.2. Static Defaults vs. Computed Defaults

Static default:

~~~text
replicas = 1
~~~

Computed defaults may depend on the environment:

~~~text
region = environment.defaultRegion
~~~

Dynamic defaults must specify their context and evaluation time. If a value changes with environment or time, configuration results may not be reproducible unless the context is recorded.

### 6.3. Do Not Confuse Absent with Null

`Absent` means the author did not supply the field. `Null` is an explicitly declared value if the DSL supports `null`.

For example:

~~~text
description = null
~~~

This might mean clearing `description` or setting it to empty, whereas omitting the `description` line altogether might apply a default. The schema must define this distinction.

### 6.4. Materializing Defaults

Some engines only apply defaults in the semantic model without writing them back to source. Some tools provide a render command to display configuration after defaults are applied. Keeping the original source intact helps distinguish user-declared values from inferred values.

## 7. Required, Optional, and Empty Declarations

A field can have the following states:

- Declared with a valid value.
- Undeclared (absent).
- Declared as `null`.
- Declared, but the expression cannot be evaluated.
- Inherited from another configuration source.

For example:

~~~text
service "api" {
    description = null
}
~~~

The checker needs to distinguish these states when applying requiredness, defaults, and merges.

### 7.1. Optional Fields

An optional field may be omitted. If there is no default, the semantic model may preserve the absent state.

### 7.2. Required Fields

A required field must have a valid value after applying allowed sources. If a valid default is provided by the schema, the field may not need to appear in source while still having a value in the effective configuration.

### 7.3. Nullable Fields

A nullable field permits the `null` value. Nullable is not synonymous with optional: a field can be required to appear while allowing `null` as its value.

### 7.4. Empty Collections

An empty list and an absent field can differ:

~~~text
allowedOrigins = []
~~~

This may mean no origins are allowed. Omitting the field may apply a default, such as a default list of origins. The checker and merge engine must preserve this distinction.

## 8. Scope and Namespaces of Declarations

A DSL needs to define where declared names are visible and how they are referenced.

Common scopes:

- Entire project.
- Module or package.
- Environment.
- A parent block.
- A document.
- A local expression or template.

For example:

~~~text
module commerce {
    network "backend" { ... }

    service "orders" {
        network = network.backend
    }
}
~~~

`network.backend` can be resolved within the `commerce` module.

### 8.1. Namespaces

Namespaces help avoid name collisions:

~~~text
network "backend" { ... }
network "monitoring.backend" { ... }
~~~

Or using fully qualified names:

~~~text
network = commerce.network.backend
~~~

The DSL needs to define separators, aliases, and how ambiguous names are handled.

### 8.2. Nested Scopes

Child blocks may inherit parent scope. For example, a service in the `production` environment might see the environment's default region. However, it must be clearly specified which attributes are inherited and which must be referenced explicitly.

### 8.3. Shadowing

If a child scope declares the same name as a parent scope, the DSL must decide whether shadowing is permitted. Shadowing can be convenient, but it can also cause confusion when configuration values are implicitly inherited.

### 8.4. Visibility

A module may export certain declarations and keep others private. The checker must verify access permissions when resolving references, not just whether the name exists.

## 9. References Between Declarations

Configuration declarations are rarely completely independent. A service may reference a network, database, secret, storage, or policy.

For example:

~~~text
secret "dbPassword" {
    source = vault("production/database/password")
}

database "orders" {
    engine = "postgres"
    password = secret.dbPassword
}

service "orders-api" {
    database = database.orders
}
~~~

References establish relationships between objects. The checker can verify:

- The reference target exists.
- The target is of a compatible type.
- The target is accessible from the current scope.
- Versions or schemas are compatible.
- No prohibited dependency cycles exist.

### 9.1. Forward References

A declaration may reference an object that appears later in the file:

~~~text
service "api" {
    network = network.backend
}

network "backend" {
    cidr = "10.20.0.0/16"
}
~~~

If the DSL allows forward references, the parser only creates a reference node, and semantic analysis resolves it after collecting declarations. If the DSL requires declare-before-use, the checker must report that the reference appears too early.

### 9.2. Dependency Graphs

References can form a dependency graph. The engine can use this graph to:

- Determine resource creation order.
- Detect cycles.
- Identify components that need updating when a declaration changes.
- Build deployment plans.

### 9.3. References vs. String Literals

The following two values may have different semantics:

~~~text
network = network.backend
networkName = "backend"
~~~

The first value is a reference that can be resolved and type-checked. The second is just a string; the engine should not automatically treat it as a reference unless the DSL defines a conversion rule.

## 10. Expressions in Configuration Values

A DSL may allow expressions to compute values:

~~~text
replicas = baseReplicas + 2
memory = 256Mi * 2
region = environment.region
~~~

Allowing expressions enables reuse and avoids repetition. However, it is necessary to determine:

- Which operators are allowed.
- Whether function calls are supported.
- Whether expressions are allowed to produce side effects.
- Whether values are computed at compile time or runtime.
- Whether environment variables or secrets can be referenced.
- How evaluation errors are handled.

### 10.1. Constant Expressions

Expressions using only literals and constants can be evaluated statically:

~~~text
workerCount = 2 * 4
~~~

The checker can infer `8` and check range constraints immediately.

### 10.2. Environment-Dependent Expressions

~~~text
region = environment.defaultRegion
~~~

The value is only known when an environment is selected. The checker can statically verify types and references, then evaluate within the specific context.

### 10.3. Pure Expressions

A safe design choice is to allow only pure expressions in declarations. Pure expressions do not mutate external state and produce the same output for the same input. This allows checkers, formatters, previews, and plan engines to evaluate configurations without side effects.

### 10.4. Expression Restrictions

If the DSL allows arbitrary function calls, validating configuration could inadvertently execute code. Allowed functions, timeouts, memory limits, and access permissions must be restricted. A configuration file should never be assumed harmless just because it has a `.config` or `.dsl` extension.

## 11. Declaration Order and Processing Order

Declarations may appear in any order if relationships are resolved globally. However, source order may still affect:

- How repeated attributes are merged.
- List processing order.
- Block declaration order.
- Override precedence.
- Output generation order.

For example:

~~~text
firewall "web" {
    allow "https"
    deny "all"
}
~~~

If firewall rules are applied sequentially, swapping those two lines changes semantics. If the DSL treats rules as an unordered set, source order must not affect the outcome.

### 11.1. Duplicate Attributes

For example:

~~~text
service "api" {
    replicas = 2
    replicas = 4
}
~~~

The DSL needs to decide whether to:

- Report a duplicate attribute error.
- Allow the last value to override.
- Merge according to a specific rule.

For critical configurations, reporting a duplicate error is usually clearer because it prevents order from accidentally determining the value.

### 11.2. Repeated Blocks

Multiple blocks of the same kind may form a valid list:

~~~text
service "api" {
    port {
        name = "http"
        number = 8080
    }
    port {
        name = "metrics"
        number = 9090
    }
}
~~~

The schema must specify whether repeated blocks are permitted and how each element is identified.

### 11.3. Dependency Order

Resource creation order may differ from source order. If a database depends on a network, the engine can create the network first even if the database declaration appears earlier in the file. A dependency graph is a better basis for scheduling.

## 12. Merging and Overriding Configuration

In practice, configuration can come from many sources:

- Schema defaults.
- Base configuration files.
- Environment-specific files.
- Developer local files.
- Environment variables.
- Command-line arguments.
- Configuration passed by the host application.

The engine needs clear precedence and merge rules.

For example:

~~~text
base configuration:
    replicas = 2
    logLevel = "info"

production override:
    replicas = 5
    logLevel = "warn"
~~~

Effective result:

~~~text
replicas = 5
logLevel = "warn"
~~~

### 12.1. Precedence

An illustrative order:

1. Schema defaults.
2. Base project configuration.
3. Environment-specific configuration.
4. Local override.
5. Environment variables.
6. Explicit CLI arguments.

The actual order depends on the product. It must be clearly documented which sources have higher priority and whether lower-priority sources are allowed to override mandatory policy sources.

### 12.2. Merging Objects

When two sources declare the same object, the engine can merge field by field:

~~~text
base:
    resources:
        cpu = "250m"
        memory = "256Mi"

override:
    resources:
        memory = "512Mi"
~~~

The result can retain `cpu = "250m"` and update `memory` to `"512Mi"`. This is a field-level deep merge.

### 12.3. Merging Lists

Lists have several possible policies:

- Replace the entire list.
- Append elements.
- Merge by element key.
- Union and deduplicate.

For example, overriding `allowedOrigins` might replace the entire list or add one origin. There is no single right rule for every list type; the schema should define the merge strategy per attribute.

### 12.4. Removing Inherited Values

An override may need to remove a field declared in the base. This can use `null`, tombstones, or `unset` syntax. Removing a value, setting `null`, and omitting a field to use the default must all be distinguished.

### 12.5. Value Provenance

When the final configuration is merged, tooling can record the source of each value: default, which file, which line, or which environment variable. Provenance helps explain why the effective value differs from the source currently being viewed.

## 13. Environments and Profiles

An application can run across multiple environments with the same structure but different parameters:

- `development`.
- `test`.
- `staging`.
- `production`.

A DSL can define profiles:

~~~text
environment "development" {
    replicas = 1
    logLevel = "debug"
}

environment "production" {
    replicas = 4
    logLevel = "warn"
}
~~~

### 13.1. Base and Override

To avoid repetition, a base can be declared:

~~~text
service "api" {
    image = "api:2.0"
    port = 8080

    profile "development" {
        replicas = 1
    }

    profile "production" {
        replicas = 4
    }
}
~~~

The engine selects the corresponding profile and then applies merge rules.

### 13.2. Profiles Should Not Obscure Identity

A service should maintain a stable identity across profiles. Profiles modify configuration attributes unless the DSL explicitly defines resource creation or omission.

### 13.3. Validate All Profiles

CI can validate all profiles, not just the one currently being deployed. This helps catch broken production configuration early even though developers usually run development locally.

### 13.4. Profile Inheritance

A profile may inherit from a parent profile. Inheritance cycles must be detected, and it must be specified which fields are merged and which must be explicitly overridden.

## 14. Environment Variables and External Parameters

A DSL can read environment variables to bring configuration from the deployment environment into the model:

~~~text
port = env("PORT", default = 8080)
region = env("REGION")
~~~

### 14.1. Type Conversion

Environment variables are typically strings. The checker or runtime must convert them according to the expected type:

- `"8080"` to Integer.
- `"true"` to Boolean according to defined parsing rules.
- `"30s"` to Duration.
- `"512Mi"` to MemorySize.

If conversion fails, diagnostics must indicate the variable name and expected type, without necessarily printing sensitive values.

### 14.2. Required Environment Variables

If `REGION` is required and does not exist, configuration cannot complete. The checker can verify that the variable name is declared, though only the runtime or CI environment knows whether the variable is actually provided.

### 14.3. Reproducibility

If configuration depends on environment variables, variable names and resolved values should be recorded in secure metadata or deployment records when reproducibility is needed. Never log secrets.

### 14.4. Avoid Arbitrary Environment Access

Allowing any expression to read any environment variable can make configuration dependent on the host machine. Declaring an explicit list of allowed variables can improve transparency and testability.

## 15. Secrets and Sensitive Data

Secrets such as passwords, tokens, and private keys should not be written directly into committed configuration files.

Bad example:

~~~text
database "orders" {
    username = "app"
    password = "plain-text-password"
}
~~~

Instead, the DSL can reference a secret provider:

~~~text
database "orders" {
    username = "app"
    password = secret("production/orders/password")
}
~~~

### 15.1. Secret References

A secret reference only stores an identifier or path to the secret. The actual value is resolved in an environment with appropriate permissions.

### 15.2. Do Not Print Secrets When Rendering

Commands that display effective configuration must apply redaction:

~~~text
database.password = ********
~~~

### 15.3. Permission Checks

The checker can verify that a secret reference is valid against the schema or policy. The runtime/secret manager must still enforce actual access permissions.

### 15.4. Rotation

If a secret is rotated, resources may need to reload or restart. The DSL should distinguish secrets resolved at startup from secrets read dynamically on each use.

## 16. Validating Configuration Declarations

Validation confirms that declarations comply with the schema and domain rules.

Validation layers:

1. Syntax validation: valid source structure.
2. Schema validation: valid fields, blocks, and types.
3. Reference validation: referenced names and resources exist.
4. Constraint validation: ranges, patterns, and cardinality.
5. Cross-field validation: attributes are mutually compatible.
6. Domain validation: business rules.
7. Environment validation: resources and capabilities are available in the target environment.

For example:

~~~text
service "api" {
    replicas = 0
    public = true
    authentication = "none"
    port = 70000
}
~~~

The checker can detect:

- `replicas` must be greater than 0.
- A public service must enable authentication.
- `port` is outside the allowed range.

### 16.1. Static Validation vs. Environment-Dependent Validation

Some errors can be detected from source:

- Type mismatches.
- Missing required fields.
- Invalid enums.
- Dependency cycles.

Some errors require the environment:

- Does the network exist in the cloud account?
- Can the image be pulled?
- Is access to the secret granted?
- Is actual quota sufficient?

The checker should distinguish `invalid`, `valid`, and `unknown`/`incomplete` rather than treating anything unverifiable as valid.

### 16.2. Validation Should Not Produce Side Effects

Check or plan commands should avoid creating real resources. If an API call is needed to verify metadata, it must be clearly documented as a query and restricted in permissions. Separating validation from apply helps users review safely.

## 17. Declarations and Configuration Inheritance

Inheritance allows a declaration to reuse configuration from a template or parent object.

For example:

~~~text
template "small-service" {
    replicas = 1
    resources {
        cpu = "250m"
        memory = "256Mi"
    }
}

service "catalog" extends template.small-service {
    image = "catalog:3.1"
}
~~~

### 17.1. Inheritance and Composition

Inheritance typically describes one declaration based on another declaration. Composition combines multiple components:

~~~text
service "catalog" {
    use common.logging
    use common.healthChecks
    image = "catalog:3.1"
}
~~~

Composition can be more flexible, but it requires conflict resolution rules when two components declare the same field.

### 17.2. Conflict Resolution

If both a template and a service set `replicas`, the DSL must specify which value wins. Explicit override syntax can be required:

~~~text
service "catalog" extends template.small-service {
    override replicas = 3
}
~~~

### 17.3. Inheritance Cycles

The checker must detect when template A inherits B and B inherits A. Cyclic inheritance prevents configuration from being expanded in a deterministic order.

### 17.4. Controlled Inheritance

Not all attributes should be overridable. Fields such as security policies or owners may be locked by organizational policy. Schemas can mark fields as `final`, `immutable`, or `restricted`.

## 18. Modules and Configuration Reuse

Modules group related declarations into an importable or versionable unit.

For example:

~~~text
module shared.networking {
    network "backend" {
        cidr = "10.20.0.0/16"
    }
}

module application.orders {
    import shared.networking

    service "api" {
        network = shared.networking.network.backend
    }
}
~~~

Modules help:

- Partition configuration by responsibility.
- Reuse resources.
- Manage namespaces.
- Control dependencies.
- Publish shared templates or modules.

### 18.1. Module Inputs and Outputs

A module can accept inputs:

~~~text
module "service" {
    input name: String
    input image: String
    input replicas: Integer = 1

    service name {
        image = image
        replicas = replicas
    }
}
~~~

A module can export outputs or references for use by other modules. Types, defaults, requiredness, and visibility of inputs/outputs must be defined.

### 18.2. Module Versioning

If modules are distributed via a registry, projects should pin versions or use a lockfile. Module changes can alter effective configuration even if the application's own source files have not changed.

## 19. Variables and Parameters in Configuration

To avoid repeating values, a DSL may allow variable declarations:

~~~text
let defaultPort = 8080
let serviceName = "orders"

service serviceName {
    port = defaultPort
}
~~~

Configuration variables differ from resource attributes:

- Variables provide reusable values within a scope.
- Attributes bind values to fields of an object.
- Module inputs are parameters passed by a caller.
- Module outputs are values exported from a module.

### 19.1. Types and Scope

Variables should have inferred or explicitly declared types. Scope must be defined to avoid global names making configurations hard to understand.

### 19.2. Immutable Configuration Values

Configuration variables should generally be immutable within a single evaluation. This ensures the same expression always uses the same value and avoids dependence on execution order.

### 19.3. Variables and Secrets

Variables should not be treated as a secret protection mechanism. If a variable holds a secret, checker/renderer metadata and outputs must mark it sensitive so its value is not printed.

## 20. Annotations and Metadata

Declarations can contain metadata for documentation, ownership, versioning, or external tooling:

~~~text
@owner("team-commerce")
@documentation("Public API for orders")
service "orders-api" {
    replicas = 3
}
~~~

Annotations can be used for:

- Ownership.
- Documentation.
- Deprecation.
- Versioning.
- Policies.
- Code generation.
- Tooling and dashboards.

### 20.1. Annotations Do Not Replace Schemas

Annotations enrich declarations, but they should not be the sole mechanism for defining field types and validity. Schemas must still define the core structure.

### 20.2. Scoped Annotations

An annotation may apply to a module, resource, attribute, or block. The DSL needs to specify valid placement and whether annotations are inherited.

### 20.3. Unrecognized Annotations

If the compiler or checker does not recognize an annotation, clear rules are needed: reject it, ignore with a warning, or preserve it for another tool to process. Silently ignoring unrecognized annotations can drop important policies.

## 21. Comments and Documentation

Comments explain the rationale behind a configuration:

~~~text
# Keep two replicas during the regional migration.
service "orders-api" {
    replicas = 2
}
~~~

Some DSLs support documentation blocks or structured metadata. Tools can extract this content into documentation or catalogs.

Comments generally do not affect semantics. However, directive comments such as suppressions or formatter instructions can influence tooling behavior and must be parsed according to explicit rules.

## 22. Rendering and Representing Effective Configuration

Configuration source may contain defaults, variables, references, profiles, and overrides. **Rendered configuration** is the model after resolving those elements within a specific context.

Example source:

~~~text
let baseReplicas = 2

service "api" {
    replicas = baseReplicas
}
~~~

After evaluation:

~~~json
{
  "service": "api",
  "replicas": 2
}
~~~

### 22.1. Rendering by Environment

The same source can produce different output depending on the profile:

~~~text
render --environment development
render --environment production
~~~

### 22.2. Rendering and Provenance

Useful output can indicate:

| Field | Effective Value | Source |
|---|---|---|
| replicas | 4 | production.dsl:12 |
| logLevel | warn | environment default |
| memory | 512Mi | service schema default |

Provenance helps debug precedence and understand why the final value differs from the original source.

### 22.3. Redaction

Rendered configuration must not expose secrets. It can display the reference, resolved status, or masked values.

### 22.4. Render Is Not Apply

Render only computes or serializes configuration. Apply creates or updates real resources. Separating the two operations enables review before any side effects occur.

## 23. Diff, Plan, and Drift Detection

Given a desired configuration and the current state, the engine can compare them.

### 23.1. Diff

Diff shows which fields changed:

~~~text
service.orders-api:
    replicas: 2 -> 4
    memory: 256Mi -> 512Mi
~~~

### 23.2. Plan

Plan can classify actions:

- Create resource.
- Update field.
- Replace resource.
- Delete resource.
- No change.

Plan helps users review impact before applying.

### 23.3. Drift

Drift is the difference between desired state and actual state caused by external changes or manual actions.

A checker or plan engine can report drift, but it must distinguish:

- Invalid source.
- Valid effective configuration that differs from current state.
- Insufficient permissions or data to observe state.

Drift detection typically requires environment access and can be read-only. It should not mutate state automatically unless the user requests apply or reconciliation.

## 24. Generating Configuration for Target Platforms

Configuration DSLs are often an abstraction layer over one or more target formats.

Example source:

~~~text
service "web" {
    image = "web:2.0"
    replicas = 3
    port = 8080
}
~~~

Tooling can generate JSON/YAML or platform manifests. Pipeline:

~~~mermaid
flowchart TD
    A[Configuration DSL] --> B[Parse]
    B --> C[Typed configuration model]
    C --> D[Apply defaults and overrides]
    D --> E[Validate references and policies]
    E --> F[Target model]
    F --> G[Serializer / generator]
    G --> H[Target configuration]
~~~

### 24.1. Target Model

Raw YAML strings should not be emitted directly from tokens if the DSL has schemas and references. An intermediate typed model helps validate values before serialization.

### 24.2. Serializer

The serializer needs to:

- Encode strings in the proper format.
- Preserve numeric and boolean types.
- Handle `null` and `absent` according to semantics.
- Sort output deterministically if needed.
- Avoid data or precision loss.
- Handle escaping and Unicode.

### 24.3. Multiple Targets

A DSL may generate Kubernetes manifests, a Terraform-like model, or application-specific configs. Each backend must publish its capabilities and limitations. Not every DSL concept has an equivalent representation on every platform.

## 25. Schema and Configuration Versioning

Schemas and configuration languages evolve over time. A field may be added, change type, be deprecated, or be removed.

For example:

~~~text
configurationVersion = 2
~~~

### 25.1. Schema Version

Schema version indicates how fields and constraints are interpreted. The checker must select the right schema based on the manifest or declaration version.

### 25.2. Deprecated Fields

When an old field is still supported but discouraged, the checker can emit a warning and suggest a replacement field.

### 25.3. Migration

Migration tools can convert older configurations to newer structures. Semantics must be preserved, especially when defaults or merge behavior change.

### 25.4. Forward Compatibility

When encountering an unknown field, a DSL can:

- Report a strict error.
- Allow extension namespaces.
- Preserve metadata for other tools.

Unknown fields should not be silently ignored if they could affect security or deployment behavior.

## 26. Security in Configuration Declarations

Configuration files can result in resource creation, permission grants, or action execution. Therefore, declarations must be validated as untrusted inputs capable of affecting the system.

Principles:

- Do not hardcode secrets.
- Restrict capabilities and permissions.
- Validate URIs, paths, and resource references.
- Use allowlists for images, packages, or endpoints when necessary.
- Do not execute arbitrary expressions during check-only runs.
- Separate render, plan, and apply.
- Audit impactful changes.
- Redact sensitive data in diagnostics and logs.

### 26.1. Executable Configuration

A DSL with function calls or plugins can produce side effects. The checker must distinguish pure commands from those that can access the environment. A `validate` command must never inadvertently run actions that create or delete resources.

### 26.2. Path Traversal

If configuration references files:

~~~text
template = file("../../secrets/private.key")
~~~

The engine must check paths after canonicalization, symlinks, and workspace boundaries. Simply checking whether the string contains two consecutive dots is insufficient.

### 26.3. Supply Chain

If declaring packages or modules from a registry, pin versions, verify checksums or signatures per policy, and record resolved dependencies.

## 27. Diagnostics for Configuration Declarations

A checker needs to report errors in terms close to the configuration model.

Unknown attribute example:

~~~text
service "api" {
    repilcas = 3
}
~~~

Diagnostic:

~~~text
services/api.dsl:2:5
error CFG101: Unknown attribute 'repilcas' in Service.
Did you mean 'replicas'?
~~~

Missing required field example:

~~~text
services/api.dsl:1:1
error CFG110: Required attribute 'image' is missing.
~~~

Invalid reference example:

~~~text
services/api.dsl:4:15
error CFG203: Network 'backend' was not found in module 'application'.
~~~

Deprecated field example:

~~~text
services/api.dsl:7:5
warning CFG310: Attribute 'legacyPort' is deprecated.
Use 'port' instead.
~~~

Diagnostics should include:

- Stable rule ID.
- Severity.
- Source range.
- Declaration kind and related object name.
- Current value if safe to display.
- Fix suggestions when well-founded.
- Related locations for relevant declarations or schemas.

## 28. Testing Configuration Declarations

Configuration declarations should be tested at multiple levels.

### 28.1. Parser Tests

- Simple declarations.
- Nested blocks.
- String escaping.
- Lists and maps.
- Reference syntax.
- Comments and annotations.

### 28.2. Schema Tests

- Valid fields.
- Non-existent fields.
- Missing required fields.
- Type mismatches.
- Out-of-range values.
- Blocks exceeding occurrence limits.

### 28.3. Resolution Tests

- Valid references.
- Non-existent references.
- Wrong-type references.
- Ambiguous namespaces.
- Forward references per policy.
- Dependency cycles.

### 28.4. Default and Merge Tests

- Defaults applied properly.
- Explicit values override defaults.
- Absent vs. null distinction.
- Deep object merge.
- List replace/append/merge per schema.
- Precedence across base, profile, and environment.

### 28.5. Environment Tests

- Valid profiles.
- Missing required environment variables.
- Type conversion failures.
- Secret redaction.
- Configuration reproducibility under the same context.

### 28.6. Serialization Tests

- Output parseable by target.
- Correct Unicode and escaping.
- Data types preserved.
- Deterministic output.
- No secret leakage.

### 28.7. Integration Tests

Run the entire pipeline from DSL source through validation, rendering, and target parsing. Tests must also confirm that check/render commands produce no out-of-contract side effects.

## 29. Common Design Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Treating attributes as runtime variables | Users misunderstand declarative nature | Clearly define declaration semantics |
| Missing schema | Unclear fields, types, and required rules | Build a schema for each declaration kind |
| Using strings for all values | Hard to validate and convert | Use a type system with units and references |
| Confusing absent with null | Defaults and merges yield unexpected results | Define explicit presence semantics |
| Undocumented precedence | Effective values hard to explain | Define source ordering and provenance |
| Inconsistent list merging | Overrides may unintentionally add or delete | Choose merge strategy per field |
| Allowing ambiguous duplicate attributes | Result depends on order | Report errors or require explicit overrides |
| References as plain strings | Bypasses type and existence checking | Use typed reference nodes |
| No dependency cycle checks | Engine cannot determine processing order | Build graphs and detect cycles |
| Uncontrolled dynamic defaults | Configurations hard to reproduce | Record context and evaluation time |
| Leaking secrets to output | Sensitive data exposure | Redaction and secret references |
| Mixing validation with apply | Checks may produce side effects | Separate check, render, plan, and apply |
| Ignoring schema versions | Same source interpreted differently | Pin schemas and provide migrations |
| Not storing provenance | Hard to explain effective values | Attach source metadata to each field |

## 30. Process for Designing a Configuration Declaration DSL

When building a configuration DSL, you can follow these steps:

1. **Define the domain model:** what resources, environments, rules, and modules need to be described?
2. **Design declaration forms:** keywords, identifiers, attributes, blocks, and references.
3. **Define the type system:** booleans, numbers, strings, durations, sizes, collections, enums, and domain types.
4. **Build schemas:** required, optional, defaults, cardinality, ranges, and cross-field constraints.
5. **Define scopes and namespaces:** where declarations take effect and how references resolve.
6. **Choose an expression model:** literal-only, pure expressions, or controlled computation.
7. **Define duplicates and ordering:** duplicate attributes, repeated blocks, and processing order.
8. **Design merge/precedence:** base, profiles, environments, variables, and CLI overrides.
9. **Manage sensitive data:** secret references, redaction, and capabilities.
10. **Build the semantic model:** preserve types, bindings, defaults, provenance, and dependencies.
11. **Design validation:** syntax, schema, reference, domain, policy, and environment checks.
12. **Build renderers/backends:** translate the validated model to target formats.
13. **Design tooling:** formatter, checker, plan, diff, and Language Server.
14. **Manage versioning:** schemas, modules, dependencies, and migrations.
15. **Test:** parser, semantics, merges, environments, serialization, and side-effect boundaries.

Each declaration kind should have documentation describing its purpose, fields, types, defaults, references, valid examples, and common diagnostics. This helps DSL authors understand the configuration contract without reading compiler implementation code.

## 31. Comprehensive Example: Declaring a Multi-Environment Application

Consider the configuration:

~~~text
module commerce {
    let appImage = "registry.example/commerce:4.2"

    network "backend" {
        cidr = "10.30.0.0/16"
    }

    database "orders" {
        engine = "postgres"
        version = "16"
        storage = "100Gi"
        password = secret("commerce/orders/password")
    }

    service "orders-api" {
        image = appImage
        replicas = 2
        port = 8080
        network = network.backend
        database = database.orders

        resources {
            cpu = "500m"
            memory = "512Mi"
        }
    }

    profile "production" {
        service.orders-api.replicas = 5
        service.orders-api.resources.memory = "1Gi"
    }
}
~~~

An engine can process this as follows:

1. Parse module, network, database, service, and profile.
2. Collect declarations and establish scopes.
3. Resolve `appImage`, secret reference, `network`, and `database`.
4. Check types of `replicas`, `port`, `cpu`, `memory`, and `storage`.
5. Apply defaults from the schema.
6. Apply the `production` profile according to merge rules.
7. Check policies such as secret references, network ranges, and replica limits.
8. Build the dependency graph.
9. Render effective configuration for the target.
10. Generate a plan or diff if current state exists.

### 31.1. Effective Configuration

When selecting the `production` profile, the service can have:

~~~text
image = "registry.example/commerce:4.2"
replicas = 5
port = 8080
resources.cpu = "500m"
resources.memory = "1Gi"
~~~

The values for `replicas` and `memory` come from the profile; the remaining fields come from the base declarations or defaults. Provenance helps tools explain the origin of each value.

### 31.2. Dependency Order

The engine can determine that the database and network must be ready before the service. This order is inferred from references, not necessarily from source order.

### 31.3. Pre-Apply Checks

The checker can validate static configuration. The plan engine can query the environment to verify images, quotas, and resource availability. Only apply executes actual changes according to granted permissions.

## 32. Criteria for Good Configuration Declarations

A good configuration DSL makes desired state easy to read, verify, and reproduce. Every declaration has clear identity, schema, data types, scope, and reference rules. Default and override sources have deterministic ordering; tools can explain effective values and trace them back to the original source.

Key questions:

- Where are declaration kinds and allowed attributes defined?
- Which fields are required, optional, nullable, or defaulted?
- Do values use specific types or just strings?
- What cardinality and scope do nested blocks have?
- How are references resolved and type-checked?
- Are expressions pure and statically evaluable?
- How are duplicate attributes and declaration order handled?
- By what precedence are configuration sources merged?
- Which fields can profiles and environments override?
- How are secrets referenced, resolved, and redacted?
- How does the checker distinguish static errors from environment-dependent conditions?
- Do render, plan, and apply have clear side-effect boundaries?
- How are schema and module versions managed?
- Can provenance of the final values be traced?

Configuration declarations form the foundation for a DSL to describe systems using a structured model rather than loose parameter strings. When syntax, schemas, types, scopes, references, defaults, merges, and validation are clearly specified, tools can turn declarations into reliable, explainable effective configurations suited for multiple deployment environments.
