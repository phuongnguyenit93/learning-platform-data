# Model-to-Code Mapping

In a Domain-Specific Language (DSL), users typically describe systems using concepts close to the business domain: entities, attributes, relationships, workflows, rules, or events. The computer needs to translate these descriptions into structures that can be executed or integrated with existing software. **Model-to-code mapping** is the process of determining how each component of the model is represented in the target programming language or format.

For example, a DSL model declaring a Customer entity with id and name attributes can be transformed into a Java class. A one-to-many relationship between Customer and Order can be turned into a reference field or collection. A domain constraint can become a validation check, annotation, or framework metadata.

Mapping is not simply replacing model names with source code names. It must preserve the semantics of the model, handle data types, relationships, scopes, constraints, and dependencies, while generating readable, stable, and maintainable code.

This lesson presents the principles and techniques for building model-to-code mappings for DSLs, from choosing the target platform, defining mapping rules, and designing templates to traceability, code regeneration, testing, and change management.

## 1. What Is Model-to-Code Mapping?

A model is a structured representation of a system or business domain. The model can be created from a DSL after parsing, name resolution, and semantic checking. Target code is the output generated for a specific language or platform, such as Java, Kotlin, TypeScript, SQL, JSON Schema, or configuration for a framework.

Model-to-code mapping defines the relationship between the two sides:

- Which model element maps to which target element.
- How values and data types are converted.
- How relationships between elements are represented.
- Which constraints become check code, annotations, or metadata.
- Which elements exist only in the model and need no generated code.
- Which rules apply to names, packages, files, and directory structures.

For example, the model:

~~~text
entity Customer {
  property id: CustomerId
  property name: String
  property active: Boolean = true
}
~~~

can be mapped to Java:

~~~java
public class Customer {
    private CustomerId id;
    private String name;
    private boolean active = true;

    public CustomerId getId() {
        return id;
    }

    public void setId(CustomerId id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
~~~

This is an illustrative mapping policy. Another DSL might generate a Java record, Kotlin data class, TypeScript interface, or another structure. A model does not necessarily have only one code representation.

### 1.1. Mapping Differs from Syntax Translation

A parser transforms DSL text into an AST or model. Model-to-code mapping uses a semantically understood model to produce output.

~~~text
DSL Text
    |
    v
Lexer and Parser
    |
    v
AST
    |
    v
Name Resolution and Semantic Checking
    |
    v
Validated Model
    |
    v
Model-to-Code Mapping
    |
    v
Target Source Code or Resources
~~~

For example, the parser may recognize a property declaration named CustomerId. Name resolution determines which module declares the CustomerId type. Semantic checking verifies that this type exists and is used validly. Afterwards, the code generator decides the corresponding target type is the CustomerId class, UUID, or another type according to the mapping configuration.

If code is generated directly from a stream of tokens, the generator easily misses resolved information, produces wrong names, or generates invalid structures.

### 1.2. Source Model and Target Model

In model transformation, one can distinguish:

- **Source model:** the input DSL model, describing domain concepts.
- **Target model:** an intermediate model or representation closer to the target platform.
- **Target text:** the source code text emitted from the target model or directly from the source model.

A pipeline can transform through multiple stages:

~~~text
Domain Model
    |
    v
Platform-independent Model
    |
    v
Java-oriented Model
    |
    v
Java Source Files
~~~

For example, an Entity in the domain model is transformed into a Class in the Java-oriented model, and then rendered into a .java file. Staging separates business semantics from target-language details.

## 2. Goals of a Good Mapping

A mapping needs to generate code that meets technical requirements and preserves model semantics.

### 2.1. Preserving Semantics

If a model declares a required property, the target code must express or enforce that requirement appropriately. If a model declares a one-to-many relationship, the target code should not accidentally create a one-to-one relationship.

Preserving semantics may require multiple mechanisms:

- Corresponding data types.
- Constraints or validation.
- Relationships between classes or tables.
- Default values.
- Access rules.
- Execution order.
- Error behavior.

Not every model feature has a direct representation in the target language. In such cases, supporting code or metadata must be generated.

### 2.2. Valid and Compilable Target Code

The output must follow the syntax and rules of the target platform. For example, Java class names must be valid, packages must be correct, referenced types must exist, and imports must be generated appropriately.

A generator should not merely produce plausible-looking text. It must define an output contract: which files are generated, which namespaces are used, which runtime is required, and which configurations must be present.

### 2.3. Consistency

The same concept in the model should be mapped consistently. If a String type on one property is converted to java.lang.String, other String properties should follow the same policy.

Consistency also applies to:

- Naming conventions.
- Nullability.
- Collections.
- Visibility.
- Exception handling.
- Annotations.
- Constraint representation.

If the same construct is generated in two different ways depending on traversal order or runtime state, the output becomes difficult to understand and maintain.

### 2.4. Reproducibility

The same model, generator version, and configuration should produce the same output. This property is determinism.

Reproducibility helps:

- Compare changes via version control.
- Reproduce builds.
- Investigate bugs.
- Verify outputs across versions.
- Avoid unnecessary changes in pull requests.

Current timestamps, unstable element ordering, or local machine paths should not alter generated code without a clear reason.

### 2.5. Maintainability

Generated code is often read, debugged, or integrated with handwritten code by users. Generators should produce readable structures, meaningful names, stable formatting, and origin notices.

The shortest code is not always the best code. Extra lines of getters, setters, or validation may make the output longer, yet clearer and easier to debug.

## 3. Defining the Target Platform and Contract

Before writing mapping rules, it is necessary to determine what kind of output the generator creates and who will consume that output.

Common targets:

| Target Platform | Possible Generated Output |
| --- | --- |
| Java | Class, record, enum, annotation, package |
| Kotlin | Class, data class, enum class, extension |
| TypeScript | Interface, type, class, enum |
| SQL | Table, column, constraint, index, view |
| JSON Schema | Object schema, property, required, reference |
| OpenAPI | Schema, operation, parameter, response |
| Configuration | YAML, JSON, XML, or framework config files |

One DSL can support multiple targets. For example, the same Order model can generate Java domain classes and an SQL schema. However, the two targets have different representation rules; one should not assume Java mappings can be used verbatim for SQL.

### 3.1. Defining Code Generation Scope

It must be decided whether the generator creates:

- Only domain classes.
- DTOs and API models.
- Repositories or DAOs.
- Services or workflow handlers.
- Database schemas.
- Validation code.
- Serialization metadata.
- Configuration and documentation.

Do not generate everything merely because the model provides the information. Output scope should reflect practical goals and be controllable via configuration or profiles.

### 3.2. Determining Target Language Version

A Java generator needs to know the target Java version. Syntax such as record, sealed class, pattern matching, or certain APIs only exist in specific versions.

For example, a simple Entity can be generated as a traditional class for older Java or a record for newer versions. Mapping rules must check the target configuration and avoid emitting syntax beyond the requested version.

### 3.3. Defining the Runtime Contract

Some generated constructs require runtime libraries:

- Validation framework annotations.
- Common base classes or interfaces.
- Domain data types.
- Helpers for handling relationships.
- Serialization APIs.
- Runtime for workflows.

The generator must document required dependencies and how users integrate them. If generated code references a non-existent helper class, the output cannot be used standalone.

## 4. Designing Mapping Rules

A mapping rule describes how a kind of source element is transformed into one or more target elements.

A conceptual rule:

~~~text
Source element
    |
    | applicability condition
    v
Mapping rule
    |
    | transform properties and relationships
    v
Target element(s)
~~~

Example:

~~~text
Rule: EntityToJavaClass

Input:
  Entity(name, properties)

Output:
  Java class
  - class name from Entity.name
  - one field per Property
  - constructor or factory
  - accessors according to policy
~~~

A mapping rule should specify:

- Source element kind.
- Applicability condition.
- Information read from the model.
- How names and types are converted.
- Target elements produced.
- Required dependencies.
- Behavior when information is missing or unsupported.
- Source location for traceability.

### 4.1. One-to-One Mapping

One source element produces one target element.

Example:

~~~text
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
}
~~~

can produce a Java enum:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

### 4.2. One-to-Many Mapping

One source element can produce multiple target elements.

An Entity may generate:

- Java class file.
- Builder file.
- Repository interface file.
- Mapper file.
- Corresponding schema file.

Generating multiple files must be described in mapping rules or an explicit generator component. Avoid letting a template silently write multiple files to unmanaged paths.

### 4.3. Many-to-One Mapping

Multiple source elements can contribute to a single target element.

For example, multiple property declarations in an entity together make up the contents of one Java class. Multiple constraints may be aggregated into a single validation method or a set of annotations on the same field.

In this case, aggregation order must be stable and conflict resolution rules must be clear.

### 4.4. Non-Generating Elements

Not every model element needs to become target code. Descriptive comments, editor display groups, or documentation-only metadata might not generate executable code.

There are also elements converted into information in auxiliary files, such as manifests, schemas, or documentation. These should be clearly defined to avoid omissions or unnecessary code generation.

## 5. Data Type Mapping

Type mapping is one of the most important parts because the source type dictates the representation, checking, and behavior of target data.

Example basic mapping table to Java:

| DSL Type | Usable Java Type | Notes |
| --- | --- | --- |
| Boolean | boolean or Boolean | Primitives cannot hold null |
| Integer | int or Integer | Value range must be determined |
| Long | long or Long | Suitable for larger integers |
| Decimal | BigDecimal | Preserves decimal precision |
| String | String | Length limits can be added |
| Date | LocalDate | Contains no time or timezone |
| Instant | Instant | Represents an absolute point in time |
| UUID | UUID | Standard identifier |
| Binary | byte[] | Serialization rules needed |
| Enum | corresponding enum | Values must be generated or referenced |

This table is an illustrative policy only. A DSL can define its own domain types and platform-dependent mappings.

### 5.1. Primitives and Wrappers

In Java, boolean, int, and long are primitives, whereas Boolean, Integer, and Long are reference types.

Primitives generally have simple performance and default semantics, but cannot represent null. Wrappers can hold null and be used in generics.

If a DSL property allows absence or null, mapping to a primitive can lose semantics. The generator needs to consider nullability and multiplicity before selecting the Java type.

### 5.2. Decimals and Precision

If a DSL has a Decimal type for currency or values requiring precision, BigDecimal is usually more suitable than double.

Mapping Decimal to double can introduce floating-point inaccuracies. For example, a decimal number not exactly representable in binary can yield approximate calculation results.

If the model includes precision and scale, the generator can emit corresponding metadata or validation:

~~~text
property unitPrice: Decimal(precision = 12, scale = 2)
~~~

Mapping to BigDecimal needs to preserve precision and scale constraints in the validation layer or target schema.

### 5.3. Dates, Times, and Timezones

Not all temporal types should be mapped to a single type.

- Date can become LocalDate.
- Time can become LocalTime.
- LocalDateTime contains no timezone.
- Instant represents a point on the timeline.
- ZonedDateTime retains the timezone as well.

Choosing the wrong type can lose information or cause time shifts. The DSL should distinguish business dates from event timestamps.

### 5.4. Custom Domain Types

A CustomerId type can be mapped to UUID, String, or a dedicated value object:

~~~java
public record CustomerId(UUID value) {}
~~~

Value objects express domain meaning and avoid confusing CustomerId with OrderId even when both share the same underlying representation. In return, the generator needs to generate or reference wrapper types and establish serialization rules.

## 6. Mapping Properties, Nullability, and Default Values

A property in a model can have a name, type, optionality, multiplicity, default value, and constraints.

Example:

~~~text
entity Customer {
  property id: CustomerId required
  property nickname: String optional
  property active: Boolean = true
}
~~~

The generator must decide how to express each characteristic.

### 6.1. Requiredness and Optionality

Requiredness can be expressed via:

- Non-nullable reference types.
- Primitives if the type is appropriate.
- Validation annotations.
- Required constructor parameters.
- Schema or database constraints.

Do not assume a single annotation is sufficient. If the runtime does not run validation, an annotation may merely be metadata.

### 6.2. Nullability

If the DSL distinguishes absent, null, and present values, the mapping must preserve that distinction when supported by the target.

For example, an optional String property can map to a nullable String, Optional<String>, or a custom state wrapper. Each option has a different API.

Do not use Optional as a field type in every case without considering platform conventions. Optional can be used on return APIs while keeping nullable fields in the internal model.

### 6.3. Default Values

Static defaults can be generated as initializers:

~~~text
property active: Boolean = true
~~~

~~~java
private boolean active = true;
~~~

Dynamic defaults such as the current time may need to be evaluated when creating an instance:

~~~text
property createdAt: Instant = now()
~~~

The generator needs to determine whether the expression is evaluated at initialization, in the constructor, via a factory, or by the runtime. Do not turn a dynamic expression into a constant at code generation time.

### 6.4. Constraints and Validation

A property with domain bounds:

~~~text
property age: Integer
constraint age >= 0
constraint age <= 130
~~~

can generate annotations or validation code:

~~~java
if (age < 0 || age > 130) {
    throw new IllegalArgumentException("age is out of range");
}
~~~

Error messages and error codes can be generated from constraint metadata. If the DSL supports multiple locales, validation messages should use a unified diagnostic or message catalog mechanism.

## 7. Mapping Entities to Classes or Data Structures

Entities are typically the central elements of a domain-modeling DSL. An entity can be mapped to a class, record, struct, interface, or table depending on the target.

Example:

~~~text
entity Product {
  property sku: String
  property name: String
  property price: Decimal
}
~~~

Java class:

~~~java
public class Product {
    private String sku;
    private String name;
    private BigDecimal price;
}
~~~

TypeScript interface:

~~~typescript
export interface Product {
  sku: string;
  name: string;
  price: Decimal;
}
~~~

SQL table:

~~~sql
CREATE TABLE Product (
    sku VARCHAR(100),
    name VARCHAR(255),
    price DECIMAL(12, 2)
);
~~~

The same entity yields different target representations. Therefore, mapping must depend on the target profile and usage goal.

### 7.1. Class or Record?

A Java class supports mutable state, inheritance, flexible methods, and constructors. A Java record suits immutable data, with a canonical constructor and automatically generated accessors.

A DSL can use metadata to choose:

~~~text
entity Customer immutable {
  property id: CustomerId
  property name: String
}
~~~

If immutable, the generator can choose record when the target Java version supports it. If the entity has a lifecycle or mutable bidirectional relationships, a class may be more suitable.

### 7.2. Constructors and Factories

The generator needs to decide how objects are created:

- Constructor accepting all required properties.
- No-arg constructor combined with setters.
- Builder.
- Factory method.
- Static factory with validation.

This policy affects the generated API and compatibility across versions. If constructor signatures change when adding a required property, handwritten code calling the constructor may no longer compile.

### 7.3. Getters, Setters, and Encapsulation

A generator can generate getters/setters for all properties, only getters for immutable properties, or domain methods that allow state transitions.

Public setters should not be generated for every property by default. Writability rules, visibility, and model invariants must be reflected in the target API.

## 8. Mapping Relationships Between Entities

Relationships in models often need to be represented via references, collections, foreign keys, or join tables.

Example:

~~~text
entity Customer {
  property id: CustomerId
}

entity Order {
  property id: OrderId
  property customer: Customer
}

relation places {
  from Customer [1]
  to Order [0..*]
}
~~~

A one-to-many relationship can be represented in Java:

~~~java
public class Customer {
    private List<Order> orders;
}

public class Order {
    private Customer customer;
}
~~~

In SQL, it can become a foreign key in the Order table:

~~~sql
CREATE TABLE Customer (
    id UUID PRIMARY KEY
);

CREATE TABLE Orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customer(id)
);
~~~

### 8.1. Multiplicity

Multiplicity specifies the valid number of links:

| Multiplicity | Meaning | Possible Java Representation |
| --- | --- | --- |
| 1 | Exactly one | Non-nullable reference |
| 0..1 | Zero or one | Nullable reference or Optional in API |
| 0..* | Zero or more | List or Set |
| 1..* | At least one | Collection with validation |
| n..m | From n to m | Collection with size check |

Collection types do not automatically enforce multiplicity. A List can be empty even if the model requires at least one element. The generator needs to emit validation or use a controlled abstraction.

### 8.2. One-to-One Relationships

A reference field can be generated on both sides or only one side depending on model navigation.

If both sides are generated, synchronization of both references must be managed. Assigning A.b does not automatically ensure B.a is updated unless the runtime provides helpers or relationship management methods.

### 8.3. Many-to-Many Relationships

In Java, a many-to-many relationship can use Set or List on both sides. In SQL, a join table containing two foreign keys is usually needed.

If the relationship has its own attributes such as join date or role, it should be mapped as an intermediate entity rather than a simple collection.

~~~text
relation Membership {
  from User [0..*]
  to Group [0..*]
  property joinedAt: Instant
  property role: MembershipRole
}
~~~

A separate Membership class and Membership table can be generated to hold the data of the relationship itself.

### 8.4. Directed Relationships and Navigation

A relationship in the model may only allow navigation from source to target. Reverse fields should not be generated automatically if the model does not require them or the target profile does not specify them.

Bidirectional navigation makes the API convenient, but increases state complexity and serialization complexity. Rules must be clearly defined.

## 9. Mapping Inheritance, Interfaces, and Composition

If the model supports inheritance, the generator needs to decide how to translate generalization relationships to the target.

Example:

~~~text
entity Person {
  property name: String
}

entity Employee extends Person {
  property employeeCode: String
}
~~~

Java:

~~~java
public class Person {
    protected String name;
}

public class Employee extends Person {
    private String employeeCode;
}
~~~

### 9.1. Single Inheritance

If the target supports single inheritance, an entity can extend the class corresponding to its parent type. Visibility of inherited members, constructors, and methods must be specified.

### 9.2. Multiple Inheritance and Interfaces

If the model allows a type to inherit from multiple types, while a Java class has only one superclass, the generator can:

- Convert secondary supertypes into interfaces.
- Use composition.
- Create adapters.
- Reject models that cannot be directly represented.
- Apply a configured mapping strategy.

An inheritance relationship should not be silently dropped merely because the target does not support it.

### 9.3. Composition

A whole-part relationship can be represented by a field containing an object or collection. If the lifecycle of the part depends on the parent, the generator or runtime may need to manage cascading, ownership, and data deletion.

Composition in a model is not automatically equivalent to a plain Java field. Which lifecycle rules must be enforced needs to be specified.

## 10. Mapping Enums, Constraints, and Metadata

Non-entity elements also need their own mapping rules.

### 10.1. Enums

Model:

~~~text
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
}
~~~

Java:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

If the DSL allows display names distinct from technical names, the generator can add fields or annotations to retain both. Translated labels should not be used as stable enum values if data is stored or exchanged across systems.

### 10.2. Constraints

Constraints can be mapped to:

- Validation annotations.
- Check methods.
- Database CHECK constraints.
- Test assertions.
- Runtime metadata.

Example:

~~~text
constraint PositivePrice {
  require Product.price > 0
}
~~~

SQL can generate:

~~~sql
CHECK (price > 0)
~~~

Java can generate a validation method. Both outputs must express the same condition, though enforcement mechanisms and error messages may differ.

### 10.3. Metadata and Annotations

Some model information only needs to appear as metadata:

~~~text
entity Customer {
  annotation tableName = "customers"
  property id: CustomerId
}
~~~

Java can generate persistence framework annotations; the SQL generator can use tableName to name the table. Specific annotations depend on the target framework and should not be hardcoded into the domain model if multiple targets are to be supported.

## 11. Naming Rules and Namespaces

Names in a DSL may not follow target-language identifier rules. The generator needs a predictable name conversion policy.

Example:

| DSL Name | Java Class | Java Property | SQL Column |
| --- | --- | --- | --- |
| customer | Customer | customer | customer |
| order-item | OrderItem | orderItem | order_item |
| created_at | CreatedAt | createdAt | created_at |
| URLConfig | URLConfig | urlConfig | url_config |

This table is only an example. The policy must govern letter casing, hyphens, acronyms, and reserved keywords.

### 11.1. Name Normalization

Rules can be used such as:

- PascalCase for classes and enums.
- camelCase for fields and methods.
- snake_case for SQL tables or columns.
- Lowercase packages.
- Suffixes or prefixes for auto-generated names when avoiding collisions.

Names should not be transformed ad-hoc across multiple templates. Have a shared NameMapper component so all mapping rules produce consistent names.

### 11.2. Reserved Keywords

If a model has a property named class or package, the Java generator cannot use that name directly everywhere.

An escaping or suffixed renaming rule can be applied:

~~~text
property class: String
~~~

becomes:

~~~java
private String classValue;
~~~

However, renaming must be recorded so users understand it, and serialization mappings can still preserve the source name if needed.

### 11.3. Duplicate Names After Normalization

Two different source names can normalize to the same target name. For example, order-item and order_item can both become orderItem.

The generator must detect collisions after normalization. Do not let the target compiler be the first place to discover two fields with the same name.

### 11.4. Packages and Namespaces

DSL namespaces can be converted into Java packages or TypeScript modules. Path mapping and fully qualified name handling must be specified.

Example:

~~~text
namespace sales.orders {
  entity Order { ... }
}
~~~

can be generated into the package:

~~~text
com.example.sales.orders
~~~

The package prefix can be configured per project. Packages should not be inferred from local machine paths.

## 12. References, Imports, and Dependencies Between Elements

A target element may reference a type or element generated from another source element.

For example, Order has a customer property of type Customer. If the two entities are generated into two classes, Order.java needs to import or reference Customer.

The generator must:

1. Resolve references in the model.
2. Determine the target type of each reference.
3. Compute the target package and namespace.
4. Add required imports.
5. Detect circular dependencies or unsupported structures.
6. Sort imports deterministically.

### 12.1. Do Not Rely on Source Declaration Order

If Order is declared before Customer, the generator must still generate a valid reference to Customer. All symbols and target names should be collected before rendering dependent files.

### 12.2. Dependency Graphs

Dependencies can be modeled as a graph:

~~~text
Order.java
   |
   +----> Customer.java
   |
   +----> OrderStatus.java

Customer.java
   |
   +----> CustomerId.java
~~~

Topological sort helps determine generation or compilation order for one-way dependencies. Some languages allow circular references between classes; in those cases, file order does not necessarily have to break the cycle, though the generator still needs to detect problematic cycles such as circular static initialization.

### 12.3. Unused and Duplicate Imports

When multiple mapping rules add imports, the generator should deduplicate and sort them. Unused imports can clutter code or cause errors in some targets. The target model can track actually referenced types before rendering imports.

## 13. Mapping Behavior and Expressions

Beyond data structures, a DSL may describe behavior such as operations, workflows, rules, or expressions. These elements must be translated into methods, functions, control flow, or execution configurations.

Example:

~~~text
operation calculateTotal(order: Order): Decimal {
  return order.unitPrice * order.quantity
}
~~~

Java can be generated:

~~~java
public BigDecimal calculateTotal(Order order) {
    return order.getUnitPrice()
        .multiply(BigDecimal.valueOf(order.getQuantity()));
}
~~~

### 13.1. Expression Mapping

Each kind of expression needs its own mapping:

| DSL Expression | Possible Target Representation |
| --- | --- |
| Integer | Integer literal |
| String | Escaped string literal |
| Addition | + operator or type-appropriate method |
| Decimal multiplication | BigDecimal.multiply |
| Comparison | Operator or comparator |
| Property access | Getter or field depending on target |
| Action call | Method or runtime invocation |
| Conditional expression | Boolean expression |

Operations with the same symbol do not always share the same semantics across all types. For example, Decimal arithmetic in Java BigDecimal requires multiply/add methods instead of standard arithmetic operators.

### 13.2. Escaping Literals

Strings in a DSL must be escaped according to target-language rules. If a user provides a string containing quotes, newlines, or backslashes, the generator must emit a valid literal.

Do not concatenate source strings directly into target code. Use a dedicated literal serializer for each target.

### 13.3. Control Flow

A workflow with conditionals and loops can be translated into if, switch, loops, or a state machine. If the DSL has semantics differing from the target language, the generator needs to emit helpers or runtime support to preserve behavior.

For example, a retry step in a workflow might require backoff, attempt limits, and error handling. Converting it to a simple while loop can lose retry semantics.

### 13.4. Actions and Side Effects

Actions calling external services often require runtime adapters or dependency injection. Mappings should emit calls through defined interfaces rather than embedding URLs, credentials, or environment configs into auto-generated source code.

## 14. Intermediate Models and Transformation Stages

For large DSLs or multiple targets, translating directly from source model to text can make mapping rules complex. An intermediate model helps separate decisions.

Example:

~~~text
Domain Entity
    |
    v
Target-neutral Model
    |
    v
Java Target Model
    |
    v
Java Text Generator
~~~

### 14.1. Target-Neutral Model

A platform-independent intermediate model can normalize:

- Data types.
- Visibility.
- Relationships.
- Method signatures.
- Validation rules.
- Metadata.
- Source traces.

It can represent a class, field, or operation at a conceptual level without yet containing specific Java syntax.

### 14.2. Target-Specific Model

The target-specific step decides details:

- Class or record.
- Primitive or wrapper.
- Specific annotations.
- Packages and imports.
- How methods are generated.
- How nullability is represented.
- Which runtime helpers are used.

If supporting Java and TypeScript, each target can have its own transformer sharing the source model and target-neutral model.

### 14.3. When Is an Intermediate Model Needed?

Suitable when:

- There are multiple target languages.
- Mappings have many interdependent rules.
- Model optimization or normalization is needed before rendering.
- Dependency analysis and collision detection are required.
- Transformations need to be tested separately from templates.

For a small DSL generating only a simple config file, a direct mapping step may suffice. Do not introduce multiple layers just to increase abstraction count.

## 15. Template-Based Code Generation

A common way to generate code is using templates. A template contains target text structure and insertion points for data from the model.

Example Java class template:

~~~text
public class {{className}} {
{{#each properties}}
    private {{typeName}} {{propertyName}};
{{/each}}
}
~~~

With the Customer entity, the template can produce:

~~~java
public class Customer {
    private CustomerId id;
    private String name;
}
~~~

### 15.1. Separating Data from Templates

Templates should receive a prepared context:

~~~text
ClassTemplateContext
  packageName
  className
  imports
  properties
  methods
  annotations
~~~

Do not let templates resolve names, query the symbol table, or decide complex type policies. Those tasks belong to the mapping layer.

### 15.2. Template Loops and Conditionals

Template engines typically support:

- Iterating over property lists.
- Conditionals for annotations.
- Inserting imports.
- Rendering methods.
- Including sub-templates.

For example, only properties with default values generate initializers. Non-nullable properties can generate validation. Templates should retain just enough presentation logic; semantic decisions must be resolved beforehand.

### 15.3. Sub-Templates and Reuse

Templates can be split:

~~~text
templates/
  java/
    class
    field
    constructor
    accessor
    enum
    validation
~~~

Reuse keeps all classes consistently formatted. However, overly granular templates nested too deeply can make code generation flow hard to trace. Split along meaningful structural lines.

### 15.4. Output Escaping

Data inserted into templates must be escaped according to the target context:

- Java string literal.
- SQL string literal.
- JSON string.
- XML attribute.
- HTML text.

An escape function meant for Java cannot blindly be used for SQL or HTML. Dedicated serializers are needed for each target and context.

## 16. Code Generation Using Visitors or Transformers

Instead of direct templates, a generator can traverse the model using visitors or transformers.

For example, each node type has a method:

~~~java
interface ModelVisitor<R> {
    R visitEntity(Entity entity);
    R visitProperty(Property property);
    R visitEnum(EnumType enumType);
    R visitRelation(Relation relation);
}
~~~

The generator implements the visitor to create corresponding target elements.

### 16.1. Visitors

Visitors fit well when the set of node kinds is stable and there are multiple different operations over the same model, such as generating Java, producing documentation, and computing dependencies.

Advantages:

- Separates logic by node kind.
- Easy to add new operations.
- Traversal order can be controlled.

A limitation is that when adding a new node kind, many visitors may have to be updated.

### 16.2. Transformers

A transformer can convert one node or an entire model into another structure. For instance, EntityTransformer produces ClassModel; PropertyTransformer produces FieldModel.

Transformers are useful when wanting to test mappings independently without rendering text.

### 16.3. Combining Mapping and Templates

An often effective architecture:

1. Visitor reads the source model.
2. Mapping rules create the target model or template context.
3. Template engine renders the target model into text.
4. File writer writes output to the generated code directory.

This separation lets templates focus on formatting and mapping focus on semantics.

## 17. Traceability: Tracing Back from Code to Model

When a generator produces hundreds of files, users need to know which part of the DSL a class, field, or code snippet originated from. **Traceability** is the ability to maintain links between source elements and generated output.

For example, the Java field:

~~~java
private BigDecimal total;
~~~

may originate from:

~~~text
entity Order {
  property total: Decimal
}
~~~

The generator can record:

~~~text
GeneratedElement:
  targetFile = Order.java
  targetRange = lines 12..12
  sourceFile = sales.dsl
  sourceRange = lines 8..8
  sourceElement = Property(Order.total)
~~~

### 17.1. Benefits

- Navigating from generated code back to DSL declarations.
- Explaining why a field exists.
- Supporting diagnostics at the exact source.
- Assisting refactoring.
- Helping users avoid mistakenly editing generated regions.
- Assisting change inspection after model updates.

### 17.2. Source Maps and Metadata

A source map or separate metadata file can be created:

~~~json
{
  "target": "Order.java",
  "elements": [
    {
      "targetStartLine": 12,
      "targetEndLine": 12,
      "source": "sales.dsl",
      "sourceStartLine": 8,
      "sourceEndLine": 8,
      "element": "Order.total"
    }
  ]
}
~~~

Emitting a source map is not necessary for every generator. For DSLs used in editors or requiring debugging of generated code, traceability holds high value.

### 17.3. Preserving Source Locations Through Intermediate Steps

If the source model converts through multiple target models, each target element should retain its origin or set of origins. If a line of code is generated from multiple constraints, the trace can point to multiple source elements.

## 18. File Organization and Output Management

The generator must specify which files are created and their paths.

Example:

~~~text
generated/
  src/
    main/
      java/
        com/example/sales/
          Customer.java
          Order.java
          OrderStatus.java
  metadata/
    generation-map.json
~~~

### 18.1. One Element per File or Multiple Elements per File?

In Java, typically one public top-level class resides in a file of the same name. In SQL, multiple tables can be generated into one or more migration files. In TypeScript, multiple types can be grouped into one module.

The policy must depend on the target language and project conventions.

### 18.2. Deterministic Paths

Paths should be derived from namespaces, packages, and output root configuration. They should not depend on the process's current working directory or absolute paths on a developer's machine.

### 18.3. Directory Creation and Safe File Writing

The file writer needs to:

- Create parent directories when needed.
- Write using consistent encoding, typically UTF-8.
- Use stable newlines if reproducibility is required.
- Avoid writing partial files when rendering fails.
- Write only files under the generator's ownership.
- Detect path collisions.

Writing to a temporary file and replacing the target file upon completion avoids corrupted outputs if the process stops mid-way.

### 18.4. Output Manifest

The generator can store a manifest listing files created by the previous generation pass. The manifest helps identify stale files needing updates or deletion when source elements are removed.

Do not delete all files in the output directory if users might place manual files there. Restrict operations to files recorded by the generator.

## 19. Code Regeneration and Protecting Handwritten Code

A major challenge is that users may edit generated code. When the model changes, the generator needs to re-run. If the entire file is overwritten, manual edits can be lost.

### 19.1. Generated Code and Handwritten Code

They can be cleanly separated:

~~~text
src/
  main/
    dsl/
      sales.dsl
    generated/
      Order.java
    custom/
      OrderService.java
~~~

The generator owns the generated directory; handwritten code resides in custom. This is simple and safe.

### 19.2. Partial Classes or Extensions

Some languages support partial classes or extension methods. Structural parts can be generated while letting users extend them in separate files.

Java does not have partial classes in the C# sense, but can use composition, subclasses, interfaces, or helper classes for extension.

### 19.3. Protected Regions

Some generators use markers for regions users are permitted to edit:

~~~java
// <user-code id="custom-methods">
public void customOperation() {
    // User implementation
}
// </user-code>
~~~

Upon regeneration, the generator attempts to preserve content between markers. This approach needs careful handling if markers are deleted, duplicated, or nested. If a safe merge is not possible, report a conflict rather than silently discarding content.

### 19.4. Avoid Editing Generated Files Directly If Possible

A helpful convention is treating generated code as reproducible output. Customizations should be placed in supported extension points. This enables re-running the generator without losing changes.

## 20. Incremental Code Generation and Performance

For large models, regenerating all outputs after every change can be time-consuming. Incremental generation only updates affected parts.

### 20.1. Tracking Dependencies

If Order references Customer, changing the CustomerId type may affect both Customer and Order. The generator needs to know dependencies to determine which files must be regenerated.

### 20.2. Content Hashing or Fingerprinting

A fingerprint can be computed from:

- Source element.
- Dependent elements.
- Target configuration.
- Generator version.
- Template version.

If the fingerprint has not changed, the file can be kept as is.

Do not hash only the text of a single entity if output also depends on mapping rules or shared templates. A template change may require regenerating many files even when the model has not changed.

### 20.3. Removing Stale Outputs

If an entity is removed from the model, the corresponding file may become stale. The manifest helps know which files are owned by the generator and safe to remove.

Consider a dry-run mode to display the list of files to be created, updated, or deleted before executing.

### 20.4. Determinism and Incremental Generation

Incremental generation must produce the exact same result as full generation. This is a critical requirement: running incrementally multiple times must not yield different output from regenerating everything from the same final model.

## 21. Error Handling During Mapping

Not every valid model can be represented in every target. The generator needs to detect unsupported cases and explain them clearly.

Examples:

- The model has multiple inheritance, while target classes only support single inheritance.
- A domain type has no mapping.
- Two property names collide after normalization.
- A relationship has a multiplicity that cannot be directly represented.
- A DSL expression has no equivalent conversion in the target.
- The target version does not support required syntax.
- Package or output path collisions occur.

### 21.1. Distinguishing Model Errors and Mapping Errors

- **Model error:** the model violates DSL rules, such as referencing a non-existent type.
- **Mapping error:** the model is valid, yet the target profile does not know how to represent it.
- **Rendering error:** mapping created a target model, yet the template or file writer failed.
- **Target compilation error:** code was generated, yet the target compiler rejects it.

Distinguishing these error categories helps pinpoint where fixes are needed. Do not report all cases as a generic “Code generation failed” error.

### 21.2. Diagnostics with Source Trace

If mapping does not support a relationship, the diagnostic should point to the relationship declaration in the DSL, not merely to the ungenerated Java file.

Example:

~~~text
Cannot map multiple inheritance to the selected Java target.
Entity: PremiumAccount
Source: account.dsl, line 18
Target profile: java-single-inheritance
~~~

### 21.3. Avoid Producing Partial Output

If an essential mapping rule fails, the generator should define a transaction policy: abort completely, keep old files, or emit only independent parts. For build-time code generation, inconsistent partial updates without notice should generally be avoided.

## 22. Testing Mappings and Generated Code

Testing code generation involves multiple layers. The goal is to ensure mappings preserve meaning and outputs are usable.

### 22.1. Unit Tests for Mapping Rules

Verify that a source element produces the expected target model.

For example, Entity Customer with three properties must yield a ClassModel with three fields of appropriate types and visibility.

### 22.2. Golden File or Snapshot Tests

Expected outputs can be saved:

~~~text
Expected:
Customer.java

Actual:
Customer.java
~~~

Tests compare generated content against reference files. When formatting or mappings intentionally change, update golden files along with explanations.

Snapshot tests are useful, but do not replace semantic checks. A file can match a snapshot while still containing type errors caused by faulty mapping rules in other cases.

### 22.3. Compile Tests

Feed generated code into the target compiler. With Java, output can be compiled in a fixture project with required dependencies.

Compile tests catch:

- Missing imports.
- Invalid names.
- Non-existent types.
- Wrong method signatures.
- Syntax incompatible with the target version.

### 22.4. Runtime Tests

Some semantics can only be verified at runtime. For example, bidirectional relationships must stay synchronized; validation must reject invalid data; serialization must preserve names and values.

### 22.5. Determinism Testing

Run the generator twice with the same inputs and configuration. Compare the file sets and contents. If differences appear, determine whether they are intentional changes or unstable dependencies.

### 22.6. Testing Model Changes

Test adding, modifying, and removing elements:

- Adding a property.
- Changing a type.
- Renaming an entity.
- Changing multiplicity.
- Changing defaults.
- Removing an enum value.
- Moving an entity to another namespace.

Verify files update properly, dependencies regenerate, and handwritten code is not overwritten.

## 23. Mapping Versioning and Compatibility

Mapping rules are part of DSL semantics. Changing mappings can alter generated code even when the source model has not changed.

For example, a previous generator version mapped Decimal to double; a later version switches to BigDecimal. This is a change that can affect APIs, serialization, and operations.

### 23.1. Target Profile Versioning

Profiles can be defined:

~~~text
target java {
  version = 21
  mappingProfile = "domain-model-v2"
}
~~~

Profiles specify type policies, classes, nullability, annotations, and runtime dependencies.

### 23.2. Semantic Versioning for Generators

If a generator is a tool used across multiple projects, versions can be managed as:

- Patch: bug fixes that do not unintentionally alter the output contract.
- Minor: adding compatible mappings or options.
- Major: changing output contract or semantics.

Specific rules depend on the project, yet users need to know why the same DSL generates different code after a generator upgrade.

### 23.3. Migration and Diffs

When mappings change, the generator can provide diffs or reports:

- Changed field types.
- Changed method names.
- Added or removed annotations.
- New or deleted files.
- Changed runtime dependencies.

Reports help users evaluate impact before updating source code.

## 24. Example: Implementing Entity-to-Java Mapping

A simple organization separates source model, mapping context, and renderer.

Hypothetical model:

~~~text
entity Customer {
  property id: CustomerId
  property name: String
  property active: Boolean = true
}
~~~

Some Java data types:

~~~java
record PropertyModel(
    String name,
    String typeName,
    boolean required,
    String defaultExpression
) {}

record EntityModel(
    String name,
    List<PropertyModel> properties
) {}
~~~

Target model:

~~~java
record JavaField(
    String typeName,
    String name,
    String initializer
) {}

record JavaClass(
    String packageName,
    String name,
    List<JavaField> fields
) {}
~~~

Illustrative mapping function:

~~~java
JavaClass mapEntity(EntityModel entity, TypeMapper typeMapper) {
    List<JavaField> fields = entity.properties().stream()
        .map(property -> new JavaField(
            typeMapper.map(property.typeName()),
            toCamelCase(property.name()),
            property.defaultExpression()
        ))
        .toList();

    return new JavaClass(
        "com.example.domain",
        toPascalCase(entity.name()),
        fields
    );
}
~~~

Renderer:

~~~java
String render(JavaClass model) {
    StringBuilder out = new StringBuilder();

    out.append("package ")
       .append(model.packageName())
       .append(";\n\n");

    out.append("public class ")
       .append(model.name())
       .append(" {\n");

    for (JavaField field : model.fields()) {
        out.append("    private ")
           .append(field.typeName())
           .append(" ")
           .append(field.name());

        if (field.initializer() != null) {
            out.append(" = ").append(field.initializer());
        }

        out.append(";\n");
    }

    out.append("}\n");
    return out.toString();
}
~~~

This example merely illustrates the boundary between mapping and rendering. A production generator must handle escaping, imports, generic types, nullability, source traces, constructors, accessors, annotations, mapping errors, and code formatting.

### 24.1. Do Not Use Raw Strings for Everything

In the simple example, defaultExpression is a string. A complete implementation should preserve expressions as typed ASTs or ValueSpecifications. During rendering, a target expression generator converts that node into valid Java syntax.

This avoids directly inserting a DSL snippet into Java even though the two languages have different syntaxes.

### 24.2. Validate Before Writing Files

Before writing output, verify:

- Class and field names are valid.
- No duplicate names exist after normalization.
- Target types have been mapped.
- Imports and packages do not conflict.
- Every expression has a renderer.
- The target version supports the chosen syntax.

If errors occur, diagnostics should point to the source model and leave no half-finished file set behind.

## 25. Common Mapping Strategies

No single strategy fits every DSL. Several common approaches:

### 25.1. Direct Mapping

Converts source model directly to text. Suitable for small DSLs, single targets, and simple mappings.

Advantages are fewer layers and ease of starting. Limitation is that logic can become mixed with templates as the DSL grows.

### 25.2. Model-to-Model Then Model-to-Text

Converts the source model into a target model first, then renders text. Suitable for complex mappings or multiple targets.

Advantage is that the target model can be tested independently. Limitation is requiring extra abstractions and transformation rules.

### 25.3. Template-Driven

Uses templates to describe output structure. Suitable when target code is mainly structured text and the template engine supports loops and conditionals.

Keep semantic logic in the mapping layer so templates do not become the repository for every decision.

### 25.4. Visitor-Based

Traverses the model and produces output per node kind. Suitable for generators with many element kinds needing logic control.

Can be combined with target models and templates.

### 25.5. Rule-Based Mapping

Defines conditional rule sets configurable per target profile. Suitable when users need customizable mappings or multi-platform support.

Avoid overlapping rules or ambiguous ordering. When two rules apply to the same element, the generator must have precedence rules or report a conflict.

## 26. Common Design Mistakes

**Generating code directly from token streams.** This discards resolved semantic information. Use a validated model as input.

**Mixing mapping with templates.** Templates containing too much type and scope logic become hard to maintain. Prepare target contexts or target models before rendering.

**Not checking target expressiveness.** A valid model may not fit a specific target. Emit mapping diagnostics instead of silently dropping constructs.

**Overly simplistic type mapping.** Choosing wrong primitives, nullability, Decimal, or temporal types can lose semantics. Build a type mapper with clear policies.

**Not detecting name collisions after normalization.** Two distinct DSL names can become the same identifier in the target. Check before writing files.

**Relying on declaration order.** References to elements declared later still need to be handled. Collect symbols and dependencies before rendering.

**Overwriting handwritten code.** If generator file ownership is unclear, regeneration can lose edits. Separate generated code from handwritten code or use protected region mechanisms.

**Non-deterministic output.** Timestamps, map ordering, or machine paths can create unnecessary diffs. Stabilize ordering and metadata.

**Losing traceability.** When errors appear in generated code, users struggle to trace back to source declarations. Retain source locations and element links.

**Testing only text.** Files can match snapshots yet fail to compile or fail to preserve semantics. Combine mapping, compile, and runtime tests appropriately.

## 27. Workflow for Designing Model-to-Code Mapping

When building a generator for a DSL, proceed in sequence:

### Step 1: Define the Source Model

List entities, properties, types, relations, operations, constraints, workflows, and metadata. Define the meaning of each element.

### Step 2: Choose Targets and Output Contract

Choose languages, versions, runtime dependencies, output directories, and generated file kinds.

### Step 3: Build the Mapping Table

Define how each element kind, data type, relationship, nullability, default, and constraint is transformed. Document unsupported cases.

### Step 4: Define Naming and Namespace Rules

Normalize classes, fields, methods, packages, tables, and columns. Check reserved keywords and post-normalization collisions.

### Step 5: Handle References and Dependencies

Resolve all types and relationships. Build dependency graphs, imports, and required ordering before rendering.

### Step 6: Choose Transformation Architecture

Decide on direct mapping, target model, visitor, template, or a combination. Keep semantic logic separate from text formatting.

### Step 7: Produce Output with Traceability

Retain source locations for target elements, create manifests if needed, and determine which files the generator owns.

### Step 8: Manage Regeneration

Specify how files are updated, stale files removed, handwritten code protected, and conflicts handled.

### Step 9: Test

Test mapping rules, golden outputs, compilation, runtime, determinism, and model changes.

### Step 10: Manage Versioning

Track generator versions, target profiles, and mapping contracts. Provide diffs or migrations when output semantics change.

## 28. Comprehensive Example: From an Order Model to Java and SQL

Consider the DSL model:

~~~text
namespace sales {
  enum OrderStatus {
    PENDING
    PAID
    CANCELLED
  }

  entity Customer {
    property id: UUID required
    property name: String required
  }

  entity Order {
    property id: UUID required
    property status: OrderStatus = PENDING
    property total: Decimal
    property customer: Customer required
  }

  constraint PositiveTotal {
    require Order.total >= 0
  }
}
~~~

### 28.1. Model Analysis

Before generating code, the system needs to determine:

- OrderStatus is a valid enum.
- Customer and Order are two entities.
- Order.customer references Customer.
- total has type Decimal.
- status has default PENDING.
- PositiveTotal references the total property.
- Required properties must be represented in the target.

### 28.2. Mapping to Java

A Java target profile may choose:

- Entity to class.
- UUID to java.util.UUID.
- String to java.lang.String.
- Decimal to java.math.BigDecimal.
- Enum to Java enum.
- customer relationship to Customer field.
- Constraint to validation method or annotation.
- status default value to initializer.

Simplified Java output:

~~~java
package com.example.sales;

import java.math.BigDecimal;
import java.util.UUID;

public class Order {
    private UUID id;
    private OrderStatus status = OrderStatus.PENDING;
    private BigDecimal total;
    private Customer customer;

    public void validate() {
        if (total != null && total.signum() < 0) {
            throw new IllegalArgumentException(
                "Order.total must be non-negative"
            );
        }
    }
}
~~~

This is only one representation. If total is required, validation must check null; if the framework supports annotations, the generator can emit corresponding annotations.

### 28.3. Mapping to SQL

The SQL target can generate:

~~~sql
CREATE TABLE Customer (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE Orders (
    id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    total DECIMAL(12, 2),
    customer_id UUID NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES Customer(id),
    CONSTRAINT chk_order_total
        CHECK (total >= 0)
);
~~~

SQL needs its own policies for table names, UUID types, Decimal precision, constraint names, and enum representation. Do not take Java mappings verbatim and extrapolate SQL from them.

### 28.4. Traceability and Output Verification

Each field and constraint in the target code should be traceable back to its source element. After generation:

- Verify Java files compile with declared dependencies.
- Verify SQL conforms to the chosen dialect.
- Verify default values and constraints are preserved.
- Verify table and column names do not collide.
- Verify the same model and profile produce identical output.

This example shows that one domain model can generate multiple resource kinds, yet each target requires a clearly defined set of mapping rules.

## 29. Conclusion

Model-to-code mapping transforms DSL concepts and rules into structures in a target language or platform. A good mapping must preserve semantics, produce valid code, be consistent, reproducible, and maintainable.

To achieve that, clearly define the target contract, mapping rules, type mappings, relationship rules, inheritance, naming, namespaces, expressions, and constraints. For large generators, separate source models, target models, and template renderers; traceability links generated code with the source model; manifests and regeneration policies protect handwritten code and safely update outputs.

Treat mapping as part of DSL semantics, not merely text formatting. When each rule is clearly described and independently tested, the generator can produce stable output across multiple platforms while preserving the meaning of the domain model.
