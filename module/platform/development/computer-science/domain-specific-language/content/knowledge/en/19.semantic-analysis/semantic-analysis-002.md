# Required Attributes

## 1. Required attributes in semantic analysis

A Domain-Specific Language (DSL) often allows users to declare objects, resources, workflows, or rules using attributes. For example, a service declaration might have a name, image, replica count, and network port. A connection declaration might need a server host, database name, and authentication method.

Not every attribute can be omitted. Some attributes are necessary for an object to make sense or for the engine to execute an operation. A **required attribute** is an attribute that a declaration must provide according to the DSL's rules before it can be accepted by the corresponding analysis stage.

Hypothetical DSL example:

~~~text
service "billing" {
    image "billing:2.1"
    replicas 3
    port 8080
}
~~~

If the service schema requires `image`, the declaration above is valid. If a user writes:

~~~text
service "billing" {
    replicas 3
    port 8080
}
~~~

the parser can still parse the block. Valid syntax does not guarantee a complete declaration. The semantic analyzer must know which attributes a `service` requires and detect the missing `image`.

Required attributes are part of the semantic contract between the DSL author and the execution system. They prevent configurations missing critical data from reaching runtime, reduce obscure failures, and make a declaration's intent clearer.

## 2. Distinguishing attributes, fields, parameters, and values

These terms are often used closely in DSL documentation, so they should be clearly defined:

- **Attribute/property:** a characteristic or setting attached to a DSL object, such as `image`, `replicas`, or `timeout`.
- **Field:** an element in a record or data schema, such as `customer_id` or `amount`.
- **Parameter:** an input value to a function, operation, or workflow call.
- **Value:** the concrete content assigned to an attribute, field, or parameter.
- **Declaration:** a construct that introduces an object or name into a program.

In this article, the term "required attribute" primarily refers to attributes of a DSL declaration. The same principles apply to required parameters and required fields in schemas, though the specific rules for each category may differ.

Example:

~~~text
database "analytics" {
    host "db.internal"
    database_name "warehouse"
    username "reporter"
}
~~~

`host`, `database_name`, and `username` are attributes. The string `"db.internal"` is the value of `host`. If the DSL specifies that `host` and `database_name` are required, omitting either one must be caught when validating the `database` declaration.

## 3. Why does a DSL need required attributes?

Required attributes provide several important benefits:

1. **Guarantee sufficient object information.** The engine does not have to guess essential values from an incomplete declaration.
2. **Detect errors early.** Authors receive diagnostics before deployment or execution.
3. **Clarify the domain contract.** Users know what data each kind of object needs.
4. **Reduce invalid states.** Downstream stages can rely on already-verified preconditions.
5. **Support developer tooling.** IDEs can suggest missing attributes and display schema-driven documentation.
6. **Improve consistency.** Different DSL files adhere to the same rules for the same declaration kind.

Not every attribute should be marked required. An attribute should only be required when the domain genuinely needs it or when omitting it leaves the outcome undefined, unsafe, or impossible to execute.

## 4. How does required differ from optional?

An attribute can be classified by its degree of requirement:

| Kind | Meaning | Example |
|---|---|---|
| Required | Must be provided or must have an effective value per policy | `image` of a service |
| Optional | May be omitted; engine can use default behavior or skip the related part | `description` |
| Optional with default | May be omitted; if missing, a default value is used | `timeout` defaulting to 30 seconds |
| Conditional required | Required only when another condition is satisfied | `certificate` when TLS is enabled |
| Derived | Computed from other attributes or context | `endpoint` formed from `host` and `port` |

Example:

~~~text
service "billing" {
    image "billing:2.1"
    replicas 2
    timeout 45s
    description "Billing API"
}
~~~

Suppose `image` is required, `replicas` defaults to 1, `timeout` defaults to 30s, and `description` is optional. When the user omits `replicas`, the engine can use 1. When `image` is omitted, the declaration is invalid unless another default source is permitted by the DSL.

### 4.1. Required does not necessarily mean explicitly written

This is an important semantic decision. There are two interpretations:

- **Explicitly required:** the user must write the attribute directly in the declaration.
- **Effectively required:** after applying defaults, inheritance, or environment configuration, the object must have a valid value.

For example, if `image` can come from a deployment profile, a `service` declaration that omits `image` may still be valid under an effectively required policy. If the rule mandates that `image` appear directly in each block, a profile cannot substitute for it.

The DSL specification should state clearly whether required attributes are checked against the source text or against the effective configuration after merging sources.

## 5. Distinguishing missing, null, empty, and default values

A common source of bugs is treating all cases without a value identically. In practice, at least four states must be distinguished:

1. The attribute does not appear.
2. The attribute appears with a `null` value.
3. The attribute appears with an empty value.
4. The attribute has a concrete value.

Example:

~~~text
service "api" {
    image "api:1.0"
}
~~~

The `description` attribute does not appear.

~~~text
service "api" {
    image "api:1.0"
    description null
}
~~~

`description` appears and is assigned `null`, if the DSL supports `null`.

~~~text
service "api" {
    image "api:1.0"
    description ""
}
~~~

`description` has an empty string value.

These three cases can carry different meanings. Absence may trigger a default; `null` may request clearing an inherited value; an empty string may be a valid value or be rejected by a constraint.

### 5.1. Required and nullable are two separate rules

Required answers whether an attribute must be present. Nullable answers whether a `null` value is accepted.

| Required | Nullable | Meaning |
|---|---|---|
| Yes | No | The attribute must be present and its value must not be `null` |
| Yes | Yes | The attribute must be present, but its value may be `null` |
| No | No | May be omitted; if present, must not be `null` |
| No | Yes | May be omitted or provided as `null` |

For instance, a `note` attribute might be optional and nullable, whereas `image` is required and non-nullable. Nullability should never be inferred merely from an attribute being optional.

### 5.2. Empty values

An empty string, empty list, or empty map is not always a missing value:

- An empty string may be valid for a `label` attribute, yet invalid for `host`.
- An empty list may be valid for an `exclude` list, yet invalid for an `endpoints` list requiring at least one item.
- An empty map may be valid if all settings use defaults, yet invalid if at least one rule must exist.

Therefore, `required` should be kept separate from constraints such as `non-empty`, `minItems`, or `minLength`.

## 6. Declaring attribute schemas

To validate required attributes, the compiler must know the schema for each declaration kind. A schema describes which attributes are allowed, which are required, their data types, and accompanying constraints.

Conceptual schema example for `service`:

| Attribute | Type | Required | Default | Constraints |
|---|---|---:|---|---|
| `image` | String | Yes | None | Non-empty |
| `replicas` | Integer | No | 1 | Greater than or equal to 1 |
| `port` | Integer | No | None | From 1 to 65535 |
| `timeout` | Duration | No | 30s | Greater than 0 |
| `description` | String | No | None | Optional |

Schemas may be defined in compiler source code, metadata files, plugins, or the DSL itself. Wherever they are stored, the compiler needs a unified model to perform validation.

### 6.1. Metadata for an attribute

An attribute descriptor may include:

- Canonical name.
- Value type.
- Required status.
- Nullable status.
- Default value or default expression.
- Additional validation rules.
- User-facing description.
- Schema location or version.
- Inheritance and override policy.

Illustrative metadata example:

~~~yaml
service:
  attributes:
    image:
      type: string
      required: true
      nullable: false
      minLength: 1
    replicas:
      type: integer
      required: false
      default: 1
      minimum: 1
    timeout:
      type: duration
      required: false
      default: 30s
      exclusiveMinimum: 0
~~~

This is an illustrative schema, not a mandatory format for all DSLs. If YAML or JSON is used to store schemas, rules should exist to validate the schema itself so malformed metadata is caught.

### 6.2. List of allowed attributes

In addition to checking for missing required attributes, the semantic analyzer usually needs to catch unrecognized attributes:

~~~text
service "billing" {
    image "billing:2.1"
    replica_count 3
}
~~~

If the canonical name is `replicas`, `replica_count` may be an unknown-attribute error. Tooling should not silently ignore misspelled names, because users may assume the setting took effect.

Time-limited aliases can be supported for compatibility:

~~~text
replica_count -> replicas
~~~

When an alias is used, the tool can emit a warning recommending migration to the canonical name.

## 7. Validating required attributes in the semantic pipeline

Checking required attributes is usually part of semantic analysis, after the parser has determined the declaration structure.

A general pipeline:

~~~text
Source text
    |
    v
Lexer and parser
    |
    v
AST with attribute presence
    |
    v
Resolve declaration type
    |
    v
Load attribute schema
    |
    v
Apply defaults and inheritance
    |
    v
Validate required attributes
    |
    v
Validate types and constraints
    |
    v
Cross-attribute validation
    |
    v
Valid configuration / diagnostics
~~~

The exact order depends on the DSL. If `required` means explicitly written, presence validation must happen before defaults are materialized. If `required` means having an effective value, defaults and inheritance can be applied first, followed by validation.

### 7.1. Parser records presence

The parser or AST builder must preserve whether an attribute appeared in the source. If the AST fills in default values right away, the compiler may be unable to distinguish whether the user actually wrote the attribute.

Example:

~~~text
ServiceDeclaration
    name = "billing"
    attributes:
        image = Missing
        replicas = Present(3)
        timeout = Missing
~~~

`Missing` and `Present` states must be explicitly represented whenever requiredness or default policies depend on presence.

### 7.2. Resolving declaration type

Attribute schemas depend on the object kind. Required attributes for a `service` can differ from those for a `database`, `pipeline`, or `rule`. The resolver must determine which declaration kind is being checked before looking up its schema.

### 7.3. Applying defaults and inheritance

If the DSL supports profiles, templates, or environment configurations, the compiler can merge those sources. Precedence order must be clearly defined, for example:

1. Schema default values.
2. Values from a profile.
3. Values inherited from a template.
4. Explicit values in the declaration.

This is only an illustrative order. Another DSL might prioritize templates over profiles. What matters is that merge rules are deterministic and predictable.

### 7.4. Validating requiredness

Once the effective attribute set is determined, the validator iterates through the schema. For each required attribute, it checks conditions according to policy:

- Did it appear in the source?
- Does it have a value after defaults are applied?
- Is the value `null`?
- Does the value satisfy non-empty constraints?

### 7.5. Validating types and constraints

An attribute may be present yet have the wrong type or an out-of-range value. Requiredness is only one condition; it does not replace type checking or constraint validation.

Example:

~~~text
service "billing" {
    image "billing:2.1"
    replicas "three"
}
~~~

`image` is present, but `replicas` has a string type instead of an integer. This is a type error, not a missing-attribute error.

## 8. Conditionally required attributes

Some attributes are required only when another attribute or state is selected. This is conditional requiredness.

Example:

~~~text
service "public-api" {
    tls true
    certificate "certs/api.pem"
    private_key "secrets/api-key.pem"
}
~~~

If `tls` is `true`, `certificate` and `private_key` may be required. If `tls` is `false`, these two attributes may be unnecessary or even forbidden.

The rule can be expressed as:

~~~text
if tls == true:
    require certificate
    require private_key
~~~

### 8.1. Value-based conditions

Example:

~~~text
database "warehouse" {
    authentication "password"
    username "reporter"
    password secret("warehouse-password")
}
~~~

If `authentication` is `"password"`, `username` and `password` must be present. If `authentication` is `"workload_identity"`, the DSL might require `identity_provider` and disallow `password`.

### 8.2. Object-variant conditions

A declaration may have variants:

~~~text
storage "archive" {
    kind "object"
    bucket "monthly-archive"
}
~~~

If `kind` is `"object"`, `bucket` is required. If `kind` is `"filesystem"`, `root_path` may be required. The validator must identify the variant before checking the corresponding schema.

### 8.3. Environment-based conditions

An attribute may be required in production yet optional in development environments:

~~~text
deployment "billing" {
    environment "production"
    replicas 3
    health_check "/health"
}
~~~

For example, `production` may require `health_check` whereas `development` does not. If the environment is only known at runtime, requiredness checking may have to be deferred or use an environment profile resolved prior to execution.

### 8.4. Avoiding ambiguous conditions

If multiple conditions affect the same attribute, how AND/OR and precedence combine must be defined. Avoid letting the validator apply different rules depending on attribute traversal order.

## 9. Multi-attribute constraints

There are rules that cannot be expressed by individual requiredness flags. They involve the presence or values of multiple attributes together.

### 9.1. Co-required attributes

If `username` is present, `password` must also be present, or vice versa:

~~~text
if username is present:
    require password
if password is present:
    require username
~~~

### 9.2. Mutually exclusive / exactly one

A configuration may require the user to pick exactly one of two ways to supply credentials:

~~~text
authentication {
    password secret("db-password")
}
~~~

Or:

~~~text
authentication {
    identity_file "keys/worker.json"
}
~~~

An XOR rule requires exactly one choice. If neither is provided, information is missing. If both are provided, the configuration is ambiguous or violates policy.

### 9.3. At least one attribute

An endpoint may need at least one address form:

~~~text
endpoint "orders" {
    url "https://orders.internal"
}
~~~

The rule may allow `url`, `host`, and `port`, while requiring at least one valid connection form. This is a group constraint (at-least-one), distinct from requiring each attribute individually.

### 9.4. Ordering or value relationships

Example:

~~~text
retention {
    minimum_days 7
    maximum_days 90
}
~~~

Both attributes may be required, while `minimum_days` must be less than or equal to `maximum_days`. Checking presence individually is not enough to guarantee a valid configuration.

### 9.5. Compound constraints

An attribute may be required when a compound expression involving multiple values evaluates to true:

~~~text
if region == "restricted" and external_access == true:
    require approval_reference
~~~

Complex constraints should be named and clearly described. That makes error messages far more helpful than an opaque, lengthy Boolean expression.

## 10. Default values and required attributes

A default is a value used when the author does not provide an attribute. Requiredness and defaults can coexist, provided their interaction is clearly specified.

### 10.1. Required without default

~~~text
database "warehouse" {
    host "db.internal"
}
~~~

If `database_name` is required and has no default, the declaration above is invalid.

### 10.2. Optional with default

~~~text
service "billing" {
    image "billing:2.1"
}
~~~

If `replicas` is optional with a default of `1`, the effective configuration will have `replicas` equal to `1` even though the source omitted it.

### 10.3. Required with default

A schema might mark an attribute as required while supplying a default. This only makes sense if requiredness applies to the effective configuration: a value must exist after defaults are applied. If `required` means explicitly written in source, a default cannot satisfy that requirement.

Therefore, schemas should avoid a single `required` flag if the language needs to distinguish explicit presence from effective value. Separate metadata properties such as `explicitRequired` and `effectiveRequired` can be used.

### 10.4. Context-dependent defaults

A default may be computed from the environment:

~~~text
service "billing" {
    region current_environment.default_region
}
~~~

When a default depends on environment or runtime data, the validator needs to know when the value can be resolved. If it cannot be determined before running, tooling can mark the attribute for deferred validation and check it prior to any operation that needs it.

### 10.5. Null does not necessarily trigger a default

One policy applies defaults only when the attribute is absent; if the user writes `null`, that is treated as an explicit value governed by nullability rules. Another policy treats `null` the same as missing. Either approach works, provided it is specified and applied consistently.

## 11. Inheritance, templates, and configuration merging

A DSL may let an object inherit attributes from a template or profile:

~~~text
template "standard-service" {
    replicas 2
    timeout 45s
}

service "billing" extends "standard-service" {
    image "billing:2.1"
}
~~~

If `image` is required and absent from the template, the `service` declaration must provide `image`. `replicas` and `timeout` are inherited.

### 11.1. Validate before or after merging?

There are two policies:

- Validate each block independently: every block must contain all required attributes on its own.
- Validate the effective configuration: merge templates, profiles, defaults, and specific declarations first, then check requiredness.

The second policy suits configuration DSLs with inheritance, but value provenance should be tracked for diagnostics. If an attribute is inherited, tooling should point out which template supplied it.

### 11.2. Override rules

When multiple sources set the same attribute, the DSL must define:

- Which source has highest precedence.
- Whether overriding immutable attributes is allowed.
- Whether overriding with `null` is permitted.
- Whether overridden values emit warnings.
- Whether two incompatible values produce an error.

### 11.3. Clearing inherited values

If a user wants to remove an inherited attribute, the DSL might provide an `unset` syntax or give `null` a special clearing meaning. This differs from omitting the attribute. The validator must retain enough state to tell them apart.

## 12. Requiredness in lists, maps, and nested structures

Requiredness does not apply solely to scalar attributes. It can also apply to elements of data structures.

### 12.1. Non-empty lists

~~~text
cluster "main" {
    nodes [
        "node-a",
        "node-b"
    ]
}
~~~

The `nodes` attribute may be required and must contain at least one item. These two conditions are distinct:

- `required`: the `nodes` attribute must appear.
- `minItems = 1`: the list must not be empty.

### 12.2. Required entries in maps

~~~text
labels {
    team "finance"
    environment "production"
}
~~~

A schema might require the `team` key in the `labels` map while leaving other keys optional. The validator must verify the set of required keys and distinguish a missing key from a key with an empty value.

### 12.3. Nested structures

~~~text
database "warehouse" {
    connection {
        host "db.internal"
        port 5432
    }
}
~~~

`connection` may be a required attribute of `database`. Inside `connection`, `host` is required while `port` has a default. If `connection` is missing altogether, the validator should report at the `database` level. If `connection` is present but lacks `host`, report at the `connection` level.

### 12.4. Cardinality

A collection-typed attribute may have rules such as:

- `minItems`: minimum number of elements.
- `maxItems`: maximum number of elements.
- `uniqueItems`: elements must be distinct.
- `itemRequired`: each element must possess certain fields.

These rules complement the requiredness of the collection attribute itself.

## 13. Required attributes in DSLs with dynamic schemas

Some DSLs interact with data sources or plugins whose schemas are known only after connecting to an external system. In those cases, not every attribute can be verified at compile time.

Example:

~~~text
source "customer-api" using connector "crm"
filter customer.status == "ACTIVE"
~~~

If the connector provides its schema only when initializing the runtime connection, tooling may not know whether `customer` has a `status` field during parsing.

### 13.1. Static vs. deferred checking

Constraints can be classified into:

- Statically verifiable: known from the grammar, loaded schemas, or module metadata.
- Environment-dependent: dependent on profiles, permissions, or deployment settings.
- Runtime-dependent: known only after reading data or calling a service.

Required attributes of a DSL declaration itself should normally be checked statically if the schema is available. Constraints tied to external systems can be marked as deferred and must be verified before performing risky operations.

### 13.2. Do not skip validation because of dynamic schemas

A dynamic schema does not mean the validator should accept anything blindly. Known conditions can be checked upfront, and the rest verified once the connector returns metadata. If metadata fails to load, that is an initialization or environment error that should be reported clearly.

### 13.3. Schema versioning

If an external schema changes, a previously optional attribute may become required or vice versa. For reproducibility, execution logs should record the schema version or metadata snapshot used during validation.

## 14. Designing error messages for required attributes

A good requiredness error should indicate:

- The declaration kind being validated.
- The name of the missing attribute.
- The location of the declaration or enclosing block.
- Why the attribute is required.
- The triggering condition if it is conditionally required.
- Alternative ways to supply the value if the DSL supports templates or profiles.

Source example:

~~~text
service "billing" {
    replicas 2
}
~~~

Error message:

~~~text
billing.dsl:1:1: error DSL-REQUIRED-001
Missing required attribute "image" in service declaration "billing".
Provide "image" in the service or in an inherited template.
~~~

### 14.1. Stable error codes

Error codes should be decoupled from message text. Example:

| Code | Meaning |
|---|---|
| `DSL-REQUIRED-001` | Missing required attribute |
| `DSL-REQUIRED-002` | Missing conditionally required attribute |
| `DSL-REQUIRED-003` | No option selected in required group |
| `DSL-REQUIRED-004` | Multiple options selected in mutually exclusive group |
| `DSL-ATTRIBUTE-001` | Unrecognized attribute |
| `DSL-ATTRIBUTE-002` | Disallowed null attribute value |
| `DSL-ATTRIBUTE-003` | Invalid empty attribute value |

This is an illustrative code set. A project should maintain a registry to avoid reusing the same code for two different meanings.

### 14.2. Source locations

When an attribute is missing, there is no specific token to highlight. Tooling can point to:

- The start of the declaration.
- The object name.
- The opening brace of the block.
- The conventional position where attributes are placed.

If an attribute is missing inside a nested structure, point to the nearest enclosing block responsible for providing it.

### 14.3. Grouping errors

If a declaration is missing multiple attributes, the validator can report all of them in a single pass:

~~~text
service "billing" {
    replicas 2
}
~~~

~~~text
service "billing":
  - missing required attribute: image
  - missing required attribute: region
~~~

Grouping helps users fix multiple issues at once. However, if one error renders subsequent checks unreliable, the validator should avoid emitting cascading messages.

## 15. Checking requiredness in Java

A Java implementation can model attribute schemas using descriptors and apply a shared validator across multiple declaration types.

### 15.1. Attribute descriptor

Simplified example:

~~~java
record AttributeDescriptor(
    String name,
    boolean required,
    boolean nullable,
    Object defaultValue
) {
}
~~~

The descriptor models a single attribute. In a real system, it can be extended with type descriptors, validators, source documentation, conditional rules, and schema declaration locations.

### 15.2. Representing presence

Do not rely solely on `null` to represent both missing and explicit `null`. A dedicated type can be used:

~~~java
sealed interface AttributeValue {
    record Missing() implements AttributeValue {}
    record ExplicitNull() implements AttributeValue {}
    record Present(Object value) implements AttributeValue {}
}
~~~

This allows the validator to distinguish:

- Attribute absent.
- Attribute present and set to `null`.
- Attribute present with a concrete value.

### 15.3. Basic validator

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record Diagnostic(String code, String message) {
}

final class RequiredAttributeValidator {
    List<Diagnostic> validate(
        Map<String, AttributeValue> values,
        List<AttributeDescriptor> schema
    ) {
        List<Diagnostic> diagnostics = new ArrayList<>();

        for (AttributeDescriptor descriptor : schema) {
            AttributeValue value = values.getOrDefault(
                descriptor.name(),
                new AttributeValue.Missing()
            );

            if (descriptor.required()
                    && value instanceof AttributeValue.Missing) {
                diagnostics.add(new Diagnostic(
                    "DSL-REQUIRED-001",
                    "Missing required attribute: " + descriptor.name()
                ));
                continue;
            }

            if (!descriptor.nullable()
                    && value instanceof AttributeValue.ExplicitNull) {
                diagnostics.add(new Diagnostic(
                    "DSL-ATTRIBUTE-002",
                    "Attribute cannot be null: " + descriptor.name()
                ));
            }
        }

        return List.copyOf(diagnostics);
    }
}
~~~

This is a foundational example that does not yet apply defaults, conditional rules, data types, or source spans. The key point is that the validator checks every descriptor and collects diagnostics rather than stopping at the first missing attribute.

### 15.4. Applying defaults at the right time

If defaults satisfy requiredness under an effective-value policy, a normalization step can be introduced:

~~~java
Object effectiveValue(
    AttributeValue supplied,
    AttributeDescriptor descriptor
) {
    if (supplied instanceof AttributeValue.Missing
            && descriptor.defaultValue() != null) {
        return descriptor.defaultValue();
    }
    if (supplied instanceof AttributeValue.Present present) {
        return present.value();
    }
    return null;
}
~~~

In a full implementation, a `null` default value must be distinguished from having no default. `Optional` or a dedicated `DefaultValue` type can be used instead of treating `null` as an absence sentinel.

### 15.5. Conditional validator

Conditional rules can be modeled separately:

~~~java
record ConditionalRequirement(
    String controllingAttribute,
    Object expectedValue,
    List<String> requiredAttributes
) {
}
~~~

The validator reads the effective value of `controllingAttribute`. If it equals `expectedValue`, the validator requires every attribute in `requiredAttributes` to have a value according to policy.

In a large DSL, conditions should be represented using a typed rule model rather than arbitrary expression strings. That enables type checking and clearer error reporting.

## 16. Required attributes and builder API design

If a DSL provides a Java API for building configurations rather than only reading text, builders can make required attributes explicit.

Example:

~~~java
ServiceConfig config = ServiceConfig.builder()
    .name("billing")
    .image("billing:2.1")
    .replicas(3)
    .build();
~~~

A builder can enforce `image` before `build()` is callable, or construct the object and let a validator check it. There are two strategies:

- **Compile-time API constraint:** design multi-stage builder types so `build()` cannot be invoked before required fields are supplied.
- **Runtime validation:** allow flexible construction, but perform full validation inside `build()`.

Compile-time constraints can be safer, though they complicate the API. Runtime validation is easier to extend and works well when schemas are only known at runtime.

### 16.1. Constructors requiring essential parameters

If an object has few required attributes, the constructor can accept them directly:

~~~java
record ServiceConfig(String name, String image, int replicas) {
    ServiceConfig {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        if (image == null || image.isBlank()) {
            throw new IllegalArgumentException("image is required");
        }
        if (replicas < 1) {
            throw new IllegalArgumentException("replicas must be positive");
        }
    }
}
~~~

For configurations with many attributes or dynamic schemas, large constructors are impractical. A builder paired with a validator keeps the model extensible.

## 17. Schema version compatibility

As a DSL evolves, an optional attribute can become required. This change may render existing files invalid.

Version 1 example:

~~~text
service "billing" {
    image "billing:1.0"
}
~~~

In version 2, the schema requires `region`. Legacy files lacking `region` will raise errors when validated against the new schema.

### 17.1. Transition strategies

Options include:

- Keeping a sensible default during a transition period.
- Emitting warnings before promoting the attribute to required.
- Requiring explicit declaration of the DSL or schema version.
- Providing a migration tool to insert the new attribute.
- Rejecting old configurations if essential data is missing and no safe default exists.

### 17.2. Versioned validation

The validator should know which schema version is active. The same text may be valid under schema v1 yet invalid under schema v2. Diagnostics should mention the version or profile used if that helps the user resolve the issue.

### 17.3. Never fill in arbitrary values

Migration may add a required attribute only when a domain-approved default exists. Never guess `region`, permissions, credentials, or values affecting security and operations.

## 18. Validator performance and consistency

Requiredness checks usually have low cost, but large DSLs can have many objects, schemas, and conditional rules.

Implementation guidelines:

- Load and cache schemas by version.
- Normalize attribute names once according to DSL rules.
- Iterate over attributes in a deterministic order so diagnostics are consistent.
- Avoid evaluating the same conditional expression multiple times when results can be safely cached.
- Separate static validation from environment-dependent validation.
- Cap the number of diagnostics on massive inputs while noting that results were truncated.
- Never let the validator mutate the source AST in ways that erase which attributes were explicitly provided.

If the validator applies defaults or merges templates, it should build a separate effective configuration or retain provenance for each value. This reveals where a value originated and explains why an attribute was considered present.

## 19. Security and authorization when checking required attributes

Required attributes sometimes contain sensitive data or control access permissions:

- Secrets or credentials.
- File paths.
- Account names and roles.
- Internal endpoints.
- Network policies.
- Privileged resource references.

The validator must verify attribute presence and shape without logging sensitive values into diagnostics or logs. For secrets, it can report a missing secret by reference name rather than printing contents.

An attribute's presence does not prove its value is safe. A `path` field still needs access-scope validation; an `endpoint` still needs network-policy checks; a `role` still needs authorization checks. Requiredness validation ensures completeness, not comprehensive security.

## 20. Process for designing and implementing required attributes

When adding requiredness rules for a DSL declaration kind, you can follow this sequence:

1. **Identify the domain object.** Clarify the declaration kind and its purpose.
2. **List attributes.** Classify attributes as essential, optional, defaulted, or derived.
3. **Define requiredness.** Specify explicit source requirement versus effective configuration requirement.
4. **Define null and empty semantics.** Distinguish missing, `null`, empty strings, and empty collections.
5. **Define the schema.** Declare types, defaults, bounds, and metadata for each attribute.
6. **Specify conditions.** State relationships between attributes, variants, and environments.
7. **Define merging rules.** Specify precedence among defaults, profiles, templates, and explicit values.
8. **Integrate into the semantic analyzer.** Check presence before or after normalization per policy.
9. **Design diagnostics.** Use stable codes, source locations, and attribute names.
10. **Preserve provenance.** Record the source of effective values to explain validation results.
11. **Consider compatibility.** Assess impact when schema or DSL versions change.
12. **Document the contract.** Describe which attributes are required and how users can satisfy them.

These steps are part of semantic design. They must be agreed upon by the DSL designer, compiler implementer, and domain users.

## 21. Common mistakes

### 21.1. Treating missing, null, and empty as one state

This prevents the validator from applying defaults or nullability rules properly. Explicitly represent presence whenever these states carry distinct meanings.

### 21.2. Using requiredness in place of all constraints

An attribute may be present yet have the wrong type, be empty, or fall outside valid bounds. Requiredness only verifies presence per policy; separate validators are needed for types and bounds.

### 21.3. Failing to clarify whether defaults satisfy requiredness

If an attribute is both required and defaulted, users and the compiler may interpret it differently. Specify whether requiredness applies to the source text or the effective configuration.

### 21.4. Validating individual blocks before merging

In a DSL with templates or profiles, checking each block in isolation can flag missing attributes that are validly inherited. Align validation timing with the configuration model.

### 21.5. Ignoring unrecognized attributes

Misspelled names can cause settings to be silently ignored while giving the impression that they took effect. Report unknown attributes or use explicitly managed aliases.

### 21.6. Stopping at the first requiredness error

When multiple attributes are missing, reporting one error at a time makes fixing tedious. Group independent errors within the same declaration, while avoiding cascading errors when underlying data is unreliable.

### 21.7. Writing overly complex requiredness conditions

A long, unnamed conditional expression makes it difficult to understand why an attribute is required. Break rules into domain-meaningful conditions and produce diagnostics explaining the trigger.

### 21.8. Synthesizing values for essential attributes

Not every attribute has a safe default. Guessing endpoints, credentials, or deployment regions creates faulty or risky configurations. Use defaults only when clearly justified.

### 21.9. Validating only in the user interface

Configurations may be created via CLI, API, files, or plugins. Requiredness validation must live in the shared semantic layer or system trust boundary, not solely in the UI.

## 22. Self-check questions

1. What is a required attribute, and which stage of DSL processing does it belong to?
2. Distinguish between `required`, `optional`, `optional with default`, and `conditional required` attributes.
3. Why must missing, `null`, and empty values be distinguished?
4. How are `required` and `nullable` two separate rules?
5. What metadata should an attribute schema describe besides the attribute name?
6. Outline the steps for validating required attributes during semantic analysis.
7. When can a default satisfy a requiredness rule? When does a default not count as an explicit value?
8. Explain conditional requiredness using a TLS or authentication method example.
9. Distinguish between the `exactly-one` and `at-least-one` rules.
10. In a DSL with templates and profiles, should requiredness be checked before or after merging? Give reasons and conditions.
11. Why might required attributes in dynamic schemas need deferred validation?
12. What information should a missing-attribute error message provide?
13. Describe how a Java validator distinguishes `Missing`, `ExplicitNull`, and `Present`.
14. When bumping a schema version and adding a required attribute, what compatibility strategies exist?
15. Why does requiredness validation not replace type checking, range constraints, or authorization?
