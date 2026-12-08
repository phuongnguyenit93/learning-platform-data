# Property Default Values

In the abstract model of a Domain-Specific Language (DSL), a **property default value** is the value that the system uses for a property when the user does not provide an explicit value at object creation or configuration time.

For example, an order model may have a `currency` property with a default value of `"VND"`. When a user creates an order without specifying a currency, the execution engine can assign `"VND"` to that property. If the user supplies `"USD"`, the supplied value is used according to the DSL's precedence rules.

Default values keep models concise, reduce repetitive effort, and capture common domain assumptions. However, if poorly defined, defaults can cause unexpected behavior, mask missing data, or change the meaning of a model across versions.

When designing a property with a default value, you must determine what type that value has, when it is applied, whether it can be overridden, how it is inherited, and how to distinguish omitting a value from intentionally supplying an empty value.

## 1. The Concept of Property Default Values

A property describes a characteristic of a concept in a domain model. A property can have a name, data type, multiplicity, requiredness, mutability, and other constraints.

Example:

~~~text
entity Order {
  property id: OrderId
  property currency: String = "VND"
  property status: OrderStatus = PENDING
  property note: String?
}
~~~

In this hypothetical model:

- `id` is an identifier property and has no declared default.
- `currency` defaults to the string `"VND"`.
- `status` defaults to the enum value `PENDING`.
- `note` may have no value; the `?` notation indicates optional absence according to this DSL's convention.

When creating an `Order` without passing `currency` or `status`, the system can apply the declared default values. The `note` property can remain absent without needing a substitute value.

The syntax above is purely illustrative. Each DSL must clearly define its notation, application timing, and how default values are stored.

### 1.1. Defaults as Fallback Behavior for Missing Values

A default value is normally used when no explicit value is present. The basic rule can be expressed as:

~~~text
effectiveValue =
  explicitValue, if an explicit value is supplied
  defaultValue,  otherwise, if a default exists
  absent,        otherwise
~~~

Example:

| Input | Default value | Effective value |
| --- | --- | --- |
| `currency` not declared | `"VND"` | `"VND"` |
| `currency = "USD"` | `"VND"` | `"USD"` |
| `currency = ""` | `"VND"` | Empty string if allowed by the DSL |
| `currency = null` | `"VND"` | `null` if allowed by the DSL and `null` is defined as an explicit value |

The key point is that **not supplying a value** and **supplying an empty or null value** can carry different meanings. The DSL must specify this distinction rather than automatically treating all of them as "no value yet."

### 1.2. Defaults in the Abstract Model

An abstract model describes the structure and semantics of a DSL without depending entirely on how users write syntax. A property in the model can be represented by metadata such as:

- Property name.
- Data type.
- Default value, if any.
- Multiplicity or optionality.
- Validity constraints.
- Inheritance rules.
- Source and evaluation timing of the default.

For example, the abstract model can store a `currency` property with type `String` and a value specification representing the string `"VND"`. A parser translates DSL syntax into this structure; a semantic checker verifies that the value matches the type; an object builder or runtime applies the value according to defined rules.

In UML, a `Property` can have a `defaultValue` in the form of a `ValueSpecification`. That value describes the value used when no other value is provided under the model's semantics. Whether a DSL uses UML's exact terminology or mechanism depends on its metamodel.

## 2. Distinguishing Default Values from Similar Concepts

Default values are frequently confused with initial values, empty values, required values, or constraints. These concepts are related, but they are not synonymous.

### 2.1. Default Values vs. Explicit Values

An explicit value is a value supplied directly by the user in configuration or at object creation. A default value is only considered when no explicit value exists according to the DSL's rules.

Example:

~~~text
entity Report {
  property format: String = "CSV"
}

report MonthlySales {
  format = "PDF"
}
~~~

The `format` property has default `"CSV"`, yet the `MonthlySales` declaration supplies `"PDF"`. The effective value of the property in this instance is `"PDF"` if the DSL allows overriding defaults at the instance level.

### 2.2. Default Values vs. Initial Values

The two terms may be used closely together, but must be defined precisely in the DSL:

- **Default value:** the value chosen when the user supplies no value.
- **Initial value:** the value a property or object has at a specific starting point.
- **Current value:** the value currently held after update operations.

For example, the default `status` of a new order is `PENDING`. After payment, the current status can be `PAID`. Having a default value does not mean the property must keep that value throughout the object's entire lifecycle.

A DSL may apply defaults when instantiating objects and then allow business logic to mutate the property. If the DSL only describes immutable configurations, the default value may persist throughout the configuration's lifecycle. This semantics must be stated explicitly.

### 2.3. Default Values vs. Null Values

`null` typically denotes the absence of a value, though not every DSL supports `null` or uses it in the same way.

Consider the property:

~~~text
property description: String? = "No description"
~~~

There can be three situations:

1. The user omits `description`: the system uses `"No description"`.
2. The user supplies `"Seasonal report"`: the system uses that string.
3. The user supplies `null`: the outcome depends on whether the DSL allows explicit `null` and treats `null` as an overriding value.

If the DSL allows nullable fields and distinguishes `null` from absence, the third case may retain `null` rather than falling back to the default. This is a design choice and should not be left for the runtime to guess.

### 2.4. Default Values and Requiredness

Requiredness specifies whether the user must provide the property. Default value specifies what the system uses when the property is not provided.

The two concepts can combine in several ways:

| Declaration | Possible meaning |
| --- | --- |
| Required, no default | The user must provide a value |
| Optional, no default | The value may be absent |
| Required, with default | The property can be treated as always present after defaults are applied; decide whether user input is waived |
| Optional, with default | When omitted, the default is used; depending on the DSL, the user may still leave the property absent via dedicated syntax |

For example, `id` is usually required and should not have an arbitrary default generated if the DSL lacks a well-defined identifier generation mechanism. Conversely, `currency` can have a default to reduce data entry.

Do not infer that a property with a default is automatically optional at every stage. A form may require users to confirm a field even when the system suggests a value; an API may omit a field because the runtime will apply the default.

### 2.5. Default Values and Constraints

Constraints specify conditions that values must satisfy. A default merely supplies a candidate value; that value must still be valid.

~~~text
property retryCount: Integer = 3
constraint retryCount >= 0
constraint retryCount <= 10
~~~

The default value `3` satisfies both constraints. If a model sets the default to `20`, the parser may still accept the syntax, but semantic checking must report that the default violates the upper bound.

A valid default does not make every overriding value valid. Every explicit value must also be validated.

## 3. Common Kinds of Default Values

A DSL can support multiple kinds of defaults, from simple literals to context-dependent expressions.

### 3.1. Literal Defaults

A literal is a value written directly in syntax, such as a string, number, boolean, or enum.

~~~text
entity ServiceConfig {
  property enabled: Boolean = true
  property port: Integer = 8080
  property protocol: String = "HTTPS"
  property mode: ServiceMode = STANDARD
}
~~~

Advantages of literals:

- Easy to read and parse.
- Can be type-checked immediately when analyzing the model.
- Deterministic if the value does not depend on environment.
- Easy to display in documentation and editing tools.

Literals are usually a fitting choice for stable defaults such as retry counts, initial states, or default formats.

### 3.2. Expression Defaults

Some DSLs allow default values to be computed from expressions:

~~~text
entity Invoice {
  property quantity: Integer = 1
  property unitPrice: Decimal
  property total: Decimal = quantity * unitPrice
}
~~~

In this example, `total` is computed from two other properties. However, the DSL must clarify whether this is a default evaluated once at instance creation or a derived property recomputed whenever inputs change.

Two distinct interpretations:

- **Expression default:** uses the expression result only if no explicit value is supplied; the result may be stored as an initial value.
- **Derived property:** the value is computed from other properties according to rules; it may not be stored independently and can change when source data changes.

Do not use default-value syntax to represent derived properties if those two semantics differ in the model.

### 3.3. Context-Dependent Defaults

A value can be determined from the instantiation context, such as current user, current date, organization, or environment:

~~~text
entity AuditRecord {
  property createdAt: Instant = currentTime()
  property createdBy: UserId = currentUser()
}
~~~

The functions `currentTime()` and `currentUser()` are hypothetical examples. The DSL must specify whether they are allowed, where context comes from, and when they are evaluated.

Context-dependent defaults can cause the same configuration to yield different results at different times or in different environments. That may suit record creation timestamps, but not values requiring exact reproducibility.

### 3.4. Collection Defaults

For list or set properties, the DSL must define default values. A common choice is an empty collection:

~~~text
entity Project {
  property members: List<UserId> = []
  property labels: Set<String> = {}
}
~~~

An empty collection means the property is present with zero elements. It differs from an absent property or a `null` value.

Specify whether a default collection is a shared object or freshly created for each instance. If a mutable collection is shared, modifying the list on one instance could accidentally affect another instance. Normally, each instance should receive an independent collection or an immutable collection.

### 3.5. Defaults Referenced from a Constant

To avoid repeating values, a DSL can allow declaring constants:

~~~text
constant DEFAULT_CURRENCY = "VND"
constant DEFAULT_RETRY_COUNT = 3

entity PaymentConfig {
  property currency: String = DEFAULT_CURRENCY
  property retryCount: Integer = DEFAULT_RETRY_COUNT
}
~~~

This enables sharing a value and centralizing changes. However, constant scope, declaration order, cross-module referencing, and dependency-cycle detection must be specified.

## 4. Default Values in Abstract Models and Metamodels

In DSL design, syntax is only one representation layer. Default values must be stored in the abstract model so other components can validate and execute them consistently.

### 4.1. Describing Properties in a Metamodel

A property in a metamodel can have the following general structure:

~~~text
Property
  name: Identifier
  type: TypeReference
  multiplicity: Multiplicity
  isOptional: Boolean
  defaultValue: ValueSpecification?
  constraints: List<Constraint>
~~~

Where:

- `name` is the property name.
- `type` specifies the data type.
- `multiplicity` regulates value counts.
- `isOptional` indicates whether the property can be absent according to model rules.
- `defaultValue` holds a specification of the default value, or none if no default exists.
- `constraints` holds additional conditions.

`ValueSpecification` can be a literal, constant reference, or expression. If expressions are supported, the model should preserve expression structure rather than storing plain text so type and reference checking remain possible.

### 4.2. Separating Declarations from Applied Values

Distinguish property metadata from the concrete value on an instance.

For example, the declaration:

~~~text
property currency: String = "VND"
~~~

is property metadata. When creating two instances:

~~~text
orderA = Order()
orderB = Order(currency = "USD")
~~~

the effective values may be:

| Instance | Explicit value | Model default | Effective value |
| --- | --- | --- | --- |
| orderA | None | `"VND"` | `"VND"` |
| orderB | `"USD"` | `"VND"` | `"USD"` |

Do not mutate the class's default metadata to `"USD"` just because one instance overrides it. Each instance has its own state; the property definition retains its original default.

### 4.3. Defaults in UML

In UML, a `Property` can declare a `defaultValue` as a `ValueSpecification`. This enables the model to express property defaults at the model level instead of only hardcoding a value in source code.

Conceptual example:

~~~text
Property: retryCount
Type: Integer
DefaultValue: LiteralInteger(3)
~~~

When translating a UML model or similar metamodel to a DSL, preserve the type and semantics of `ValueSpecification`. A numeric default should not be turned into the text string `"3"` if the property type is `Integer`.

UML supplies general modeling concepts; each DSL must still specify how defaults are applied at runtime, especially for expressions, collections, and context-dependent values.

## 5. When Default Values Are Applied

One of the most important decisions is determining when the system evaluates and applies defaults. Several timings can be chosen.

### 5.1. During Parsing

A parser can fill in default values immediately while reading configuration. This is simple for static configurations, but loses information about whether the user omitted the property or explicitly supplied the value.

For example, if the parser fills in `retryCount = 3`, later stages can no longer tell whether the field came from the file or from a default. That makes it difficult to re-render configurations, emit warnings, or distinguish explicit values from inferred ones.

Therefore, parsers should usually preserve the "not provided" state in the syntax model or input model, leaving default resolution to a subsequent step.

### 5.2. During Model Validation and Normalization

After parsing, a normalization step can apply defaults and produce a completed model (normalized model). This is an appropriate choice when downstream checks need to work with effective values.

Workflow:

~~~text
DSL text
    |
    v
Parser
    |
    v
Input model (retains absent marker)
    |
    v
Type and reference checking
    |
    v
Apply default values
    |
    v
Constraint validation
    |
    v
Normalized model
~~~

The order of checking and default application must be defined. For example, the parser must determine whether a field was provided; once applied, the default value must undergo type and constraint checking like any normal value.

### 5.3. During Instantiation

For DSLs describing object models, defaults can be applied when creating an instance.

~~~text
customer = Customer(name = "Lan")
~~~

If `active` defaults to `true`, the instance can be created with `active = true`. This suits cases where defaults are part of an object's initial state.

If the default depends on context, the runtime needs the instantiation context available at that time.

### 5.4. On Property Read

A system may avoid storing defaults in data and instead return the default when reading an unset property. This is a read-time fallback style.

For example, if a configuration does not store `theme`, the UI can return `"light"` when read.

This can be useful for layered configurations, though stored values must be distinguished from effective values. When a user updates the default, every object without an explicit value may immediately see the new result. That differs from assigning the default into the instance at creation time.

### 5.5. Comparing Application Timings

| Timing | Characteristics | Considerations |
| --- | --- | --- |
| Parse | Can simplify the input model | Easily loses the absent-value marker |
| Model normalization | Decouples parser from default policy | Requires defining checking order |
| Instantiation | Defaults become initial state | Requires managing timing and context |
| On read | Values can vary with live configuration | Must distinguish stored values from effective values |

No single timing fits every DSL. Choose based on the model's goals and ensure the same configuration behaves predictably.

## 6. Precedence Rules with Multiple Value Sources

In a large system, a property's value can come from several sources:

- Explicit value on the instance.
- Value declared on the type or class.
- Model default value.
- Environment configuration.
- Built-in runtime default.

Without defined precedence rules, the same property may receive different values depending on the execution path.

An illustrative precedence order:

~~~text
Explicit instance value
        >
Configuration value applied at instance scope
        >
Model default value
        >
Built-in runtime default
~~~

This ordering is just an example. Another DSL might place environment configuration above model values, or forbid the runtime from adding defaults on its own.

### 6.1. Precedence Example

Suppose `timeout` has a runtime default of 30 seconds, the model declares 20 seconds, and the instance explicitly specifies 5 seconds.

| Source | Value |
| --- | --- |
| Runtime | 30 seconds |
| Model | 20 seconds |
| Instance | 5 seconds |

If precedence puts instance above model and model above runtime, the effective value is 5 seconds.

If the instance omits the value, the effective value is 20 seconds. If the model also omits it, the runtime may use 30 seconds if the specification permits.

### 6.2. Avoiding Unclear Multi-Layer Defaults

Too many configuration layers can make it hard for users to know where the actual value came from. Tools should be able to explain value provenance, for example:

~~~text
timeout = 5s
source = instance override
overrode = model default (20s)
~~~

This information is helpful when debugging, auditing configurations, and explaining why an instance behaves differently from the shared default.

## 7. Static Defaults and Dynamic Defaults

A property can have a fixed default value or one computed at runtime.

### 7.1. Static Defaults

A static default is a literal or an expression depending only on constants with a predetermined result.

~~~text
property maxRetries: Integer = 3
property encoding: String = "UTF-8"
property enabled: Boolean = true
~~~

Advantages:

- Easy to type-check and constraint-check before running.
- Can be displayed clearly in documentation.
- Easy to diff models and reproduce results.
- Minimal environment dependence.

### 7.2. Dynamic Defaults

A dynamic default is computed when creating or using an instance, typically based on time, user, environment configuration, or other data.

~~~text
property createdAt: Instant = now()
property owner: UserId = currentUser()
~~~

Must specify:

- Allowed functions.
- Context data provided.
- Evaluation timing.
- Whether evaluated once or repeatedly.
- Whether the result is persisted.
- How to test and reproduce results.

### 7.3. Restricting Side Effects in Default Expressions

Default expressions should have clear, predictable semantics. If expressions are allowed to call network services, write files, or mutate state, instantiating an object can cause unexpected side effects.

For example, a default like:

~~~text
property customerId: CustomerId = createCustomer()
~~~

could create a new customer merely because someone read or initialized a configuration. That is usually hard to control.

A safer design is to allow only pure expressions in defaults, or require side effects to be modeled as a separate execution step with clear permissions and error handling.

## 8. Type and Constraint Checking for Default Values

A default value is a value of the property, so it must obey the same data type and domain rules as explicit values.

### 8.1. Data Type Checking

Example:

~~~text
property retryCount: Integer = 3
property enabled: Boolean = true
property name: String = "Default"
~~~

These defaults match their respective types.

A mismatched declaration:

~~~text
property retryCount: Integer = "three"
~~~

If the DSL has no rule converting strings to numbers, the parser or type-checking step must report an error. Do not silently coerce `"three"` into a number or replace it with `0`.

### 8.2. Value-Domain Checking

A value can have the right type yet violate a constraint:

~~~text
property retryCount: Integer = -1
constraint retryCount >= 0
~~~

`-1` is a valid `Integer` by type, yet violates the domain condition. The model must be rejected or emit a warning per defined policy; it should not execute with an invalid default.

### 8.3. Multiplicity and Collection Checking

If a property has a minimum multiplicity of one element, an empty collection default is invalid.

~~~text
property approvers: List<UserId> [1..*] = []
~~~

The default `[]` contains zero elements, whereas multiplicity requires at least one. Semantic checking must detect this conflict.

If a property has multiplicity `0..*`, an empty collection can be valid. Clarify whether `null`, absence, and an empty collection carry different meanings.

### 8.4. Checking Dependencies Between Properties

If a default references another property, determine whether the source property already has a value and the evaluation order.

~~~text
property unitPrice: Decimal
property quantity: Integer = 1
property total: Decimal = quantity * unitPrice
~~~

If `unitPrice` is not provided, the `total` expression cannot be computed. The DSL must specify whether this produces an error, an absent value, or follows an initialization order. Results must not depend on an accidental property iteration order at runtime.

## 9. Defaults in Inheritance and Model Reuse

When a DSL supports inheritance, mixins, or type reuse, a property can inherit a default from a parent type or be overridden by a child type.

Example:

~~~text
entity Document {
  property format: String = "PDF"
}

entity Spreadsheet extends Document {
  property format: String = "XLSX"
}
~~~

If the DSL allows property overriding, `Spreadsheet` instances can use `"XLSX"`, while ordinary `Document` instances use `"PDF"`.

### 9.1. Overriding Rules

Define:

- Is a child type allowed to change the default?
- Is a child type allowed to change the property's type?
- Can requiredness or multiplicity be changed?
- If the child type does not redeclare the property, does it inherit the parent's default?
- If multiple mixins provide the same property, how are conflicts resolved?

A simple rule might be: an unoverridden property inherits the default from the parent type; if the child type redeclares the default, the new value applies to instances of the child type. Type and constraint compatibility must still be preserved.

### 9.2. Conflicts Across Multiple Inheritance Sources

Suppose two mixins both define `timeout` with different defaults. The DSL needs clear rules:

- Forbid conflicts and require the child type to redeclare it.
- Prioritize mixins in their declaration order.
- Require explicit configuration at the composition site.
- Allow inheritance only if values are equivalent.

Never rely on file load order or arbitrary plugin order to select a default.

## 10. Defaults in Hierarchical and Environment Configurations

Configuration DSLs often have multiple layers such as system defaults, project defaults, environment, and instance.

Example:

~~~text
defaults {
  timeout = 30s
  retryCount = 2
}

environment production {
  timeout = 10s
}

service payment {
  retryCount = 5
}
~~~

If precedence puts service configuration above environment, and environment above defaults, the effective values of service `payment` in `production` may be:

| Property | Effective value | Source |
| --- | --- | --- |
| `timeout` | `10s` | production |
| `retryCount` | `5` | service payment |

If a service omits `retryCount`, it receives `2` from defaults. The DSL must clearly define configuration merging, especially for collections, maps, and `null` values.

### 10.1. Replace or Merge Collections?

For scalars, overriding is usually straightforward. For collections, two common policies exist:

- **Replace:** the later layer's collection replaces the entire previous collection.
- **Merge:** elements from the layers are combined.

Example:

~~~text
defaults {
  tags = ["managed", "internal"]
}

service payment {
  tags = ["critical"]
}
~~~

Under replace, effective `tags` is `["critical"]`. Under merge, `tags` might be `["managed", "internal", "critical"]`.

The two results differ. The DSL must specify the behavior per property kind or provide syntax indicating replace/merge explicitly.

## 11. Default Values and Persisted Data

An important decision is whether to persist default values into instances or only compute effective values on read.

### 11.1. Writing Defaults at Creation Time

When creating an instance, the runtime can write default values into the persisted data.

For example, a saved record:

~~~json
{
  "id": 42,
  "currency": "VND",
  "status": "PENDING"
}
~~~

The advantage is that data clearly captures state at creation time. When the model's default changes, old records retain their saved values.

On the other hand, data may repeat default values frequently and require migration when old data needs updating.

### 11.2. Applying Defaults Only on Read

The system can store:

~~~json
{
  "id": 42
}
~~~

On read, the runtime returns `currency = "VND"` because the current model specifies it.

The advantage is compact storage and that changing defaults applies to records lacking explicit values. The drawback is that the same historical data may be interpreted differently after the model changes its default.

### 11.3. Comparing the Two Approaches

| Persistence approach | When default changes | Considerations |
| --- | --- | --- |
| Write defaults into instances | Old values are usually preserved | May require data migration |
| Fallback only on read | Records missing the field receive the new default | Historical data meaning can shift |
| Store both value and provenance | Can distinguish explicit from default | More complex storage model |

For critical business data such as currency, tax rates, or fee policies, consider storing effective values at transaction time to preserve historical meaning.

## 12. Changing Defaults and Version Compatibility

Changing a default value can be a semantic change even without changing syntax.

Suppose version 1 has:

~~~text
property retryCount: Integer = 2
~~~

Version 2 changes it to:

~~~text
property retryCount: Integer = 5
~~~

A configuration omitting `retryCount` may perform a different number of retries than before. This can increase processing time, system load, or cost.

### 12.1. Changes Requiring Evaluation

- Changing a default literal.
- Changing a default expression.
- Changing source precedence order.
- Changing application timing.
- Changing handling of `null` or absent fields.
- Changing collection merge policy.
- Changing defaults inherited from parent types or mixins.

All of these can alter outcomes even when DSL files remain untouched.

### 12.2. Change Management Strategies

Measures to consider:

1. Tie defaults to a model or schema version.
2. Record applied defaults in data when historical reproducibility is needed.
3. Emit warnings when default values change.
4. Require explicit configuration for high-impact properties.
5. Provide migration tools for legacy configurations or data.
6. Store value provenance to explain behavior.

Do not change sensitive defaults without evaluating the impact on existing configurations.

## 13. Representing and Implementing Defaults in a DSL

There are several ways to express defaults in syntax. Choose the style matching your DSL's declarative conventions.

### 13.1. Using the Equals Sign

~~~text
property enabled: Boolean = true
property retryCount: Integer = 3
~~~

This syntax is concise, familiar, and readable. However, if the DSL uses `=` for assignment in executable statements, disambiguate contexts to avoid ambiguity.

### 13.2. Using the `default` Keyword

~~~text
property currency: String default "VND"
property retryCount: Integer default 3
~~~

This makes the default semantics explicit and can extend naturally to expressions or policies:

~~~text
property createdAt: Instant default now()
~~~

On the flip side, the syntax is more verbose. Keep the position of the `default` keyword consistent across declarations.

### 13.3. Using a Defaults Block

~~~text
defaults {
  currency = "VND"
  retryCount = 3
}

entity Payment {
  property currency: String
  property retryCount: Integer
}
~~~

This is useful when multiple properties share a set of defaults. The DSL must define the scope of application and behavior when a property is not in the `defaults` block.

### 13.4. Parser and Default Resolver

A processing architecture might consist of:

~~~text
Parser
  |
  v
Property Declaration
  |
  v
Type Checker
  |
  v
Default Resolver
  |
  v
Constraint Validator
  |
  v
Normalized Model
~~~

- The Parser recognizes syntax and preserves whether a property was supplied.
- The Type Checker verifies the type of default literals or expressions.
- The Default Resolver determines the source and effective value.
- The Constraint Validator checks values after defaults are applied.
- The Normalized Model provides a uniform structure for the execution engine or code generator.

Do not let the parser directly invoke side-effecting runtime functions just to obtain defaults. Parsing and expression evaluation should have a clear boundary.

## 14. Java Implementation Example

A simple Java representation can use a property descriptor object and a default resolver.

~~~java
import java.util.Optional;

record PropertyDefinition<T>(
    String name,
    Class<T> type,
    Optional<T> defaultValue
) {}

static <T> T resolve(
    PropertyDefinition<T> definition,
    Optional<T> suppliedValue
) {
    return suppliedValue
        .or(() -> definition.defaultValue())
        .orElseThrow(() ->
            new IllegalArgumentException(
                "Missing required property: " + definition.name()
            )
        );
}
~~~

Usage example:

~~~java
var currency = new PropertyDefinition<>(
    "currency",
    String.class,
    Optional.of("VND")
);

String effectiveCurrency = resolve(
    currency,
    Optional.empty()
);
~~~

`effectiveCurrency` receives `"VND"`.

This is a minimal example. In a real system, `Optional.empty()` only expresses that no value was passed; if you need to distinguish "not provided" from "explicitly provided `null`," use a dedicated input-state representation. In addition, checking `Class<T>` is insufficient for generic types or complex domain types; an appropriate type-descriptor system is needed.

### 14.1. Distinguishing `absent`, `null`, and `value`

An explicit input model can use three states:

~~~java
sealed interface InputValue<T> {
    record Absent<T>() implements InputValue<T> {}
    record ExplicitNull<T>() implements InputValue<T> {}
    record Present<T>(T value) implements InputValue<T> {}
}
~~~

The resolver can specify:

- `Absent`: use the default if one exists; otherwise report missing or keep absent.
- `ExplicitNull`: retain `null` if the type and policy permit; do not automatically apply the default unless the specification states so.
- `Present`: use the supplied value after type and constraint checking.

This representation prevents information loss when reading JSON, YAML, or other configuration sources.

## 15. Testing Default Values

Defaults are part of DSL semantics, so testing is needed at multiple levels.

### 15.1. Parsing Tests

Verify that the parser accurately recognizes:

- Properties with literal defaults.
- Properties without defaults.
- Enum, collection, or expression defaults.
- Malformed default syntax.
- Missing default values or invalid tokens.

### 15.2. Type and Constraint Tests

Verify:

- Validly typed default values pass.
- Wrongly typed default values are rejected.
- Default values satisfy constraints.
- Default collections satisfy multiplicity.
- Default expressions reference valid properties.
- Dependency cycles among default expressions are detected.

### 15.3. Precedence and Input-State Tests

For each property, include cases for:

| Case | Outcome to verify |
| --- | --- |
| Not provided | Is the default applied? |
| Normal value provided | Which value wins? |
| Empty string provided | Is it treated as an explicit value? |
| `null` provided | Keep `null`, apply default, or report error? |
| Wrong type provided | At which step is the error reported? |
| Value overridden at another layer | Which source has higher precedence? |

### 15.4. Compatibility Tests

When changing a default, add tests for legacy configurations that omit the property. Verify effective values, runtime behavior, and persisted data.

For dynamic defaults, fix the clock, user, or environment in tests so results are reproducible. Automated tests must not depend on real wall-clock time or live user accounts.

## 16. Common Design Mistakes

**Failing to distinguish absence from `null`.** This prevents users from requesting a null/empty state when the runtime always replaces it with a default. Define separate input states.

**Setting wrongly typed defaults.** Default values must obey the type system. Do not silently coerce types or substitute another value when invalid.

**Using defaults to hide missing required data.** Identifiers, permissions, or critical transaction details normally need to be supplied or generated through a mechanism with clear semantics.

**Evaluating default expressions unexpectedly multiple times.** A time-based expression can yield a different result on each read. Clearly specify once-only vs. per-access evaluation.

**Allowing side effects in defaults.** Creating resources or calling external services during initialization complicates testing and recovery. Separate side effects into explicit execution steps.

**Using shared mutable default collections.** Instances can accidentally share state. Create fresh collections per instance or use immutable structures.

**Failing to specify precedence order.** Values from instance, model, environment, and runtime can collide. A clear merge rule is required.

**Changing defaults without considering legacy data.** Legacy configurations may change behavior when run on a new version. Use versioning, migration, or record applied values where appropriate.

**Confusing defaults with derived properties.** A value recomputed from other properties may be a derived property rather than a default. Choose the concept that matches the data's lifecycle and semantics.

## 17. Process for Designing Property Default Values

When defining a property in a metamodel or DSL, follow these steps:

### Step 1: Identify Business Meaning

Ask why the property needs a default. Is it a common value, a safe value, an initial value, or an environment convention? Without a clear reason, requiring the user to provide the value may be better.

### Step 2: Determine Type and Optionality

Choose the data type, multiplicity, and whether absence is allowed. Clarify whether a required property can be satisfied by a default or must be entered by the user.

### Step 3: Choose the Default Kind

Decide between literal, constant, pure expression, or context-dependent value. Avoid side-effecting expressions.

### Step 4: Determine Application Timing

Choose between normalization, instantiation, or property read. This decision affects storage, reproducibility, and future default changes.

### Step 5: Define Precedence and Overriding

Specify how explicit values, model defaults, environment configuration, and runtime defaults take precedence. Clarify `null`, empty strings, and omitted fields.

### Step 6: Validate Types and Constraints

Ensure the default is valid with respect to type, multiplicity, invariants, and domain conditions. Detect nonexistent references or circular dependencies.

### Step 7: Review Inheritance and Compatibility

Determine whether defaults are inherited, overridden, or merged. Assess the impact of changing defaults in future versions.

### Step 8: Document and Test

Document the default, source, application timing, overriding rules, and missing-value behavior. Write tests for `absent`, `null`, explicit values, and configuration layers.

## 18. Comprehensive Example: Service Configuration Model

Suppose a DSL is used to describe application services:

~~~text
entity ServiceConfig {
  property enabled: Boolean = true
  property port: Integer = 8080
  property timeout: Duration = 30s
  property retryCount: Integer = 2
  property labels: List<String> = []
}

constraint ValidPort {
  require ServiceConfig.port >= 1
  require ServiceConfig.port <= 65535
}

constraint ValidRetryCount {
  require ServiceConfig.retryCount >= 0
}
~~~

A user writes a configuration:

~~~text
service payment {
  port = 9090
  timeout = 10s
}
~~~

After applying defaults, the effective model may be:

| Property | Effective value | Source |
| --- | --- | --- |
| `enabled` | `true` | `ServiceConfig` default |
| `port` | `9090` | Explicit value on service |
| `timeout` | `10s` | Explicit value on service |
| `retryCount` | `2` | `ServiceConfig` default |
| `labels` | `[]` | `ServiceConfig` default |

The validator then verifies that `port` is within the valid range and `retryCount` is non-negative. If the user sets `port = 70000`, the explicit value overrides the default yet is still rejected for violating the constraint.

If the `production` environment configuration specifies `timeout = 15s`, the final result depends on the published precedence rules. Tools should explain which source provided the effective value so operators understand the live configuration.

## 19. Conclusion

Property default values describe the value used when the user does not supply an explicit value according to DSL rules. In an abstract model, defaults are part of property metadata and can be represented as literals, constants, or `ValueSpecification`s. The runtime or normalization step applies them at the specified timing.

When designing defaults, distinguish them from initial values, `null`, requiredness, derived values, and constraints. Define evaluation timing, precedence order, overridability, inheritance behavior, collection handling, and the impact of default changes on legacy data.

Well-chosen defaults make models concise and ergonomic while preserving predictable behavior. Only add defaults when there is a clear domain reason, validate them like any other value, and make it easy for users to trace where effective values originate.
