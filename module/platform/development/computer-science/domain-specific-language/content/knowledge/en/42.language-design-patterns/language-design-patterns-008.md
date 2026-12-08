# Model Reuse

In a Domain-Specific Language (DSL), multiple projects or modules often need the same concepts: `Money`, `Address`, `Customer`, `Workflow`, `Policy`, `Event`, `API Resource`, or a shared set of business rules. If every place redefines these structures independently, the system accumulates nearly identical variants that drift out of sync and cause compatibility bugs. **Model reuse** is the practice of organizing models, types, schemas, grammars, and language components so multiple DSL documents or modules can share a single definition in a controlled way.

Model reuse is more than copying a block of declarations. It involves establishing ownership, module boundaries, import/export, versioning, dependencies, extension points, and composition semantics when models combine. Good design lets users leverage existing models, reduce duplication, maintain a single source of truth, and still allow individual domains to extend models without breaking shared contracts.

## 1. What Is Model Reuse?

A model is a structured representation of concepts in a domain. Depending on the DSL, a model can be:

- Entities and value objects.
- Types, enums, and function signatures.
- Request/response or event schemas.
- Workflows, state machines, and policies.
- Configuration profiles.
- AST/metamodels and grammar fragments.
- Templates or code generation rules.
- Constraints, validation rules, and reusable expressions.

Model reuse allows one definition to be referenced or extended in multiple places rather than duplicated.

Example shared module:

~~~text
module common.money {
    type CurrencyCode
    type Money {
        amount: Decimal
        currency: CurrencyCode
    }
}
~~~

A sales module can use it:

~~~text
module sales.order {
    import common.money.Money

    entity Order {
        total: Money
    }
}
~~~

An invoicing module uses the same `Money` type. Both modules reference a single shared definition, keeping amount and currency semantics managed in one place.

### 1.1. Reuse vs. Copy-Paste

Copy-paste creates independent copies. When the original model changes, every copy must be updated manually. Reuse establishes a dependency or composition pointing to a shared definition, enabling changes to be governed by versioning and compatibility policies.

### 1.2. Reuse vs. Inheritance

Inheritance is one mechanism for reusing and specializing models, though not the only one. Composition, imports, delegation, generic types, and schema references also support reuse.

### 1.3. Reuse Must Preserve Clear Ownership

A module must have an owner responsible for public models. If multiple modules edit a shared definition without rules, reuse becomes a source of conflict.

## 2. Why Is Model Reuse Needed?

Reusing models yields benefits across multiple layers:

- Reduces duplicate definitions.
- Unifies semantics and validation.
- Shares schemas across APIs, events, and runtime.
- Reduces the number of models requiring testing.
- Helps teams integrate against shared contracts.
- Supports consistent generated code and documentation.
- Simplifies version and migration management.
- Improves discoverability of existing domain concepts.

### 2.1. Avoiding Model Drift

If two modules define `Money` separately, one might use `Decimal` while another uses `Float`; one permits negatives while another forbids them. Despite sharing a name, semantics diverge. Shared models curb this drift.

### 2.2. Increasing Consistency

A reusable type can bundle consistent constraints, formatting, and serialization rules. Consumers using it exhibit more consistent behavior.

### 2.3. Lowering Maintenance Costs

Fixing validation or documentation on a shared model improves all consuming modules. However, changing a public model also carries a wider blast radius, so strict versioning and review are essential.

### 2.4. Improving Interoperability

Shared models create a common language between bounded contexts or service teams. Be careful not to force different domains onto one abstraction when their underlying semantics genuinely differ.

## 3. Levels of Reuse

Reuse can happen at multiple levels:

| Level | Reused Elements | Example |
|---|---|---|
| Syntax | Grammar fragments, parser rules | `QualifiedName`, expression syntax |
| Metamodel | `EClass`, `EAttribute`, `EReference` | Common model package |
| Type system | Primitive/domain types | `Money`, `Instant`, `Identifier` |
| Schema | Request, response, event | `Address`, `ErrorEnvelope` |
| Domain model | Entity, value object, policy | `Customer`, `OrderStatus` |
| Behavior | Function, rule, workflow step | `RetryPolicy`, validation function |
| Template | Code generation templates | Common DTO mapping |
| Documentation | Reusable concept/reference page | Pagination guide |
| Test assets | Fixtures, assertion helpers | Shared parser test corpus |

### 3.1. Syntax Reuse

Shared grammar fragments give multiple DSLs consistent syntax for identifiers, literals, or expressions. However, syntax reuse must avoid tight coupling between grammars of unrelated domains.

### 3.2. Metamodel Reuse

Multiple language modules can reference the same Ecore package or metamodel. Maintain stable namespace URIs, package versions, and class identities.

### 3.3. Type/Schema Reuse

A type such as `Money` or `Address` can appear across many operations, events, and entities. Schema reuse must specify nullability, serialization, and compatibility.

### 3.4. Behavioral Reuse

Functions or rules can be reused via libraries or modules. Specify purity, side effects, authorization, and runtime dependencies.

## 4. Module and Package Boundaries

Model reuse is commonly organized through modules or packages. A module is the unit of naming, versioning, exports, and dependencies.

For example:

~~~text
workspace/
├── common/
│   ├── identifiers.dsl
│   ├── money.dsl
│   └── address.dsl
├── sales/
│   └── order.dsl
└── billing/
    └── invoice.dsl
~~~

### 4.1. Cohesion

Models inside a module should have clear domain cohesion. A module holding everything shared can grow into a monolithic package that is hard to version and review.

### 4.2. Coupling

Consumers should depend only on the public models they need. Importing a huge module increases coupling and lets internal changes affect many places.

### 4.3. Public vs. Internal Models

Modules can distinguish exported/public declarations from internal implementation details. Public models require a compatibility policy; internal models can evolve more freely within module boundaries.

### 4.4. Bounded Contexts

In domain-driven design, the same term can mean different things across bounded contexts. Never force `Sales.Order` and `Shipping.Order` into a single model if lifecycles, invariants, and ownership differ. You can share primitives or identifiers while keeping domain models separate.

### 4.5. Shared Kernel

A shared kernel is a small set of models jointly owned and evolved collaboratively by multiple domains. It needs clear governance because changes affect multiple teams at once.

## 5. Import, Export, and Namespaces

A DSL needs syntax allowing one module to use models from another.

For example:

~~~text
module sales.order

import common.money.Money
import common.address.Address

entity Order {
    total: Money
    shippingAddress: Address
}
~~~

### 5.1. Explicit Imports

Explicit imports let readers see dependencies clearly and prevent flooding the scope with unneeded names.

### 5.2. Wildcard Imports

Wildcard imports are convenient when a module exports many types, but they can cause name collisions and obscure symbol origins. Limit them or ensure tooling displays symbol origins.

### 5.3. Aliases

Aliases resolve conflicts:

~~~text
import crm.Customer as CRMCustomer
import billing.Customer as BillingCustomer
~~~

An alias is a local name; the underlying symbol identity still points to the original declaration.

### 5.4. Re-Export

A module can re-export types from a dependency to present a facade API. Document origins clearly and avoid accidentally exposing dependency internals as part of your public contract.

### 5.5. Qualified Names

Qualified names such as `common.money.Money` provide stable identifiers. Naming conventions should be consistent and avoid depending on file paths if files can move.

### 5.6. Name Collisions

If two modules export the same name, the resolver needs clear rules: require qualified names, require aliases, or report ambiguity. Never choose arbitrarily based on dependency order.

## 6. Composition Instead of Inheritance

Composition combines models by containing or referencing other components.

For example:

~~~text
type ContactInfo {
    email: EmailAddress
    phone: PhoneNumber?
}

entity Customer {
    id: CustomerId
    contact: ContactInfo
}
~~~

### 6.1. Advantages of Composition

- Keeps constituent models independent.
- Allows reusing a value object across multiple entities.
- Avoids deep hierarchies.
- Reduces coupling between domains.
- Easy to extend by adding components.

### 6.2. Composition and Containment

Containment means a parent model owns the child object. Reference means linking to another object with an independent identity. The DSL must distinguish the two because serialization and lifecycles differ.

### 6.3. Optional Components

A component can be optional. Distinguish an absent component, an empty component, and a component holding `null`.

### 6.4. Composition Conflicts

If two components define identically named fields or conflicting constraints, the DSL needs resolution rules or separate namespaces.

## 7. Inheritance and Model Specialization

Inheritance allows a child model to inherit attributes and behavior from a parent model.

For example:

~~~text
entity Person {
    id: PersonId
    name: String
}

entity Employee extends Person {
    employeeNumber: String
    department: Department
}
~~~

### 7.1. When Is Inheritance Appropriate?

Use inheritance when the child model truly is a specialized form of the parent model and can substitute for it in every context permitted by the contract.

### 7.2. Liskov Substitution

If the DSL supports subtyping, consumers expecting the base type must not break when given a subtype. Subtype constraints must not invalidate valid assumptions of the base contract.

### 7.3. Multiple Inheritance

Multiple inheritance can create the diamond problem when two parents define the same field or behavior. Specify precedence, conflict resolution, or restrict to single inheritance.

### 7.4. Abstract Models

A base model can be abstract and not directly instantiable. Documentation and validators must state the rules clearly.

### 7.5. Inherited Constraints

Parent constraints generally apply to children. Children may tighten constraints; loosening or replacing constraints requires clear semantics to preserve substitutability.

### 7.6. Avoid Overusing Inheritance

When the relationship is merely "has-a" or sharing a few fields, composition is usually simpler and more flexible. Deep hierarchies make models and migrations harder to understand.

## 8. Generic Types and Reusable Templates

Generics allow defining generalized models parameterized by types.

For example:

~~~text
type Page<T> {
    items: T[]
    nextCursor: String?
}

type Result<T, E> {
    value: T?
    error: E?
}
~~~

Consumers can use `Page<Order>`, `Page<Customer>`, or `Result<Invoice, ApiError>`.

### 8.1. Type Parameters

Generic parameters need their own scope and identity. Never confuse a generic parameter with a type of the same name in an outer module.

### 8.2. Constraints

Type parameters can be bounded:

~~~text
type Repository<T where T extends Entity> {
    findById(id: T.Id): T?
}
~~~

Constraints indicate which operations are valid on `T`.

### 8.3. Variance

If the DSL supports generic subtyping, specify covariance, contravariance, or invariance. For instance, whether `List<Dog>` is usable where `List<Animal>` is expected depends on the variance contract.

### 8.4. Type Inference

Generic arguments can be inferred from context. Documentation and diagnostics should state when inference succeeds and how to specify types explicitly if ambiguous.

### 8.5. Template Instantiation

Generators can emit dedicated code per type argument or target language generics. Check output size, caching, and naming collisions.

## 9. Reusable Functions, Rules, and Behaviors

Beyond data models, a DSL can reuse functions, validators, or policies.

For example:

~~~text
library common.validation {
    function isNonBlank(value: String): Boolean {
        return trim(value) != ""
    }

    rule validEmail(email: EmailAddress) {
        require matches(email, EMAIL_PATTERN)
    }
}
~~~

### 9.1. Pure Functions

Pure functions have no side effects and yield identical outputs for identical inputs. They are easy to reuse, cache, and test.

### 9.2. Stateful Behavior

Behavior with state or side effects must declare dependencies and lifecycles. Never treat a library function as pure if it calls the network or updates a database.

### 9.3. Rule Composition

Multiple rules can compose with `all`/`any`/`not` or imports. Define short-circuit behavior and evaluation order if rules emit diagnostics.

### 9.4. Policy Reuse

Policies like `requireMfa` or `restrictExport` can be reused, though they need context parameters and versioning. Security-critical policies should not be arbitrarily overridable by consumers.

### 9.5. Runtime Dependencies

Reusable behaviors can depend on services or capabilities. Module metadata should declare dependencies so compilers and deployment tools can verify them.

## 10. Reusing Grammar and Parser Components

Multiple DSLs often share basic syntax such as qualified names, literals, annotations, or expressions.

### 10.1. Grammar Composition

Parser rules can be imported or extended from shared grammar modules. Ensure rule names and terminal rules do not conflict.

### 10.2. Terminal Rules

Terminals such as identifiers, integers, and strings can be shared. Changing identifier rules can affect every consuming DSL, so version them carefully.

### 10.3. Expression Grammar

Expression grammars have intricate precedence and associativity. Reusing expression fragments must preserve identical semantics and diagnostics.

### 10.4. Extension Points

A base grammar can expose extension points so domain DSLs can add keywords or statements. Constrain extensions to prevent ambiguity.

### 10.5. Parser Compatibility

When a base grammar changes, parsers of child DSLs must be regenerated and run through compatibility tests. Never update grammar fragments without checking downstream language modules.

## 11. Reusing Metamodels and Ecore

In modeling frameworks, metamodels can be split into independent packages and linked via `EReference`.

Conceptual example:

~~~text
common.ecore
├── Identifier
├── Money
└── Address

sales.ecore
└── Order
    ├── id: Identifier
    ├── total: Money
    └── shippingAddress: Address
~~~

### 11.1. Namespace URIs

An `EPackage` typically has a namespace URI. URIs and classifier identities must stay stable so serialized resources load reliably.

### 11.2. EReference

Cross-package `EReference` links classifiers across packages. Define containment, proxy resolution, and resource loading rules.

### 11.3. Package Versioning

Modifying an `EClass`, `EAttribute`, or multiplicity can break compatibility with legacy XMI data. Metamodel versions and migration strategies must be managed.

### 11.4. Generated Model Code

If Ecore generates Java classes, consumers must use matching generated package versions. Never edit generated classes manually; edit the source metamodel and regenerate.

### 11.5. ResourceSet and Package Registry

The runtime must register used packages and resolve resources accurately. Multi-module tests should check package registries, URI mappings, and proxy resolution.

## 12. Reusable Schemas for APIs and Events

A type can be shared across request, response, and event schemas.

For example:

~~~text
schema Address {
    line1: String
    city: String
    postalCode: String?
}

operation createCustomer {
    request {
        name: String
        address: Address
    }
}

event CustomerCreated {
    customerId: CustomerId
    address: Address
}
~~~

### 12.1. Shared Schema Ownership

Shared schemas require clear owners and versions. Changing one field can impact numerous API and event consumers.

### 12.2. Read/Write Models

APIs can use a command model for inputs and a read model for outputs. You do not have to force one entity model to serve both if their semantics differ.

### 12.3. Schema References

Generated OpenAPI/AsyncAPI specs can use component references to reuse schemas. Verify that references are not dangling and do not create unsupported cycles.

### 12.4. Event Payload Compatibility

Published events may be retained for a long time. Shared schemas need compatibility rules so older consumers can still read legacy events or vice versa.

### 12.5. Serialization

The same model may serialize to JSON, XML, or binary formats. Specify naming, nullability, defaults, and unknown-field handling for each format.

## 13. Model Libraries and Package Management

When models are shared across repositories, you need mechanisms for distributing and versioning dependencies.

### 13.1. Package Identity

Each package needs a unique name, owner, version, source repository, and metadata. Never identify packages solely by local file paths.

### 13.2. Semantic Versioning

Use `MAJOR.MINOR.PATCH`:

- `MAJOR`: incompatible changes.
- `MINOR`: backward-compatible model or capability additions.
- `PATCH`: fixes without breaking contracts.

For DSL models, removing a field, changing a type, narrowing an enum, or tightening constraints can all be breaking changes.

### 13.3. Version Ranges

Consumers can declare exact versions or ranges. Overly broad ranges yield non-reproducible builds; overly narrow ranges complicate upgrades. Use lockfiles or dependency resolution reports.

### 13.4. Dependency Locks

Lockfiles record resolved package versions so local and CI environments use identical models. When updating dependencies, review diffs and run compatibility tests.

### 13.5. Private Registries

Internal models can be distributed via private registries. Access tokens and package signing must be managed securely.

### 13.6. Reproducible Resolution

Identical manifests and registry states must resolve identical dependency sets. Avoid unlocked dynamic versions in release builds.

## 14. Dependency Graphs and Cycles

Model modules form a dependency graph.

~~~text
common.types
    ^       ^
    |       |
sales.order billing.invoice
    ^       ^
    |       |
fulfillment shipping
~~~

### 14.1. Directed Dependencies

If module A imports B, A depends on B. The dependency graph determines build order, impact analysis, and package closure.

### 14.2. Circular Dependencies

A importing B and B importing A complicates loading, versioning, and compilation. Extract shared abstractions into a third module or introduce interface boundaries.

### 14.3. Dependency Inversion

Domain modules should not depend directly on infrastructure implementation details. Define contracts in a stable module and let adapters implement them.

### 14.4. Transitive Dependencies

If A uses B and B uses C, decide whether A can see C or must import it directly. Explicit dependencies clarify ownership and compatibility.

### 14.5. Dependency Minimization

Importing a large package just for one small type increases coupling. Extract small core-type packages, though avoid fragmenting modules so finely that management becomes painful.

## 15. Conflict Resolution and Diamond Dependencies

When multiple modules supply the same name or different versions of a model, the compiler needs clear rules.

### 15.1. Name Collisions

Two packages may both export a `Customer` type. Consumers must use qualified imports or aliases.

### 15.2. Diamond Dependencies

Modules A and B both depend on package C, yet require different versions. The package manager must resolve a compatible version or report a conflict.

### 15.3. Multiple Definitions

If two models with identical qualified names load from different artifacts, never silently pick one. The compiler must report duplicate identities or require explicit dependency resolution.

### 15.4. Override Policies

Some DSLs allow modules to override default models or configurations. Distinguish intentional overrides from accidental duplicate declarations.

### 15.5. Deterministic Resolution

Resolution outcomes must not depend on file ordering or filesystem scan order. Resolution must be deterministic for reproducible builds.

## 16. Extension and Customization

Shared models occasionally need extension for a specific domain without editing the original package.

### 16.1. Extension Fields

Extension models or metadata can be used:

~~~text
extend Customer with SalesCustomerInfo {
    salesRegion: Region
}
~~~

Clarify whether extensions are stored on the original model or in a sidecar model, and how they serialize.

### 16.2. Annotations

Annotations can attach metadata such as display labels, validation hints, or generation options without changing core structure.

### 16.3. Decorator Pattern

A model wrapper can add behavior or metadata around an original model. Tooling must show the true origin and avoid confusing wrappers with original identities.

### 16.4. Extension Compatibility

Extensions can break when base models change. APIs must define stable extension points and test extension consumers.

### 16.5. Do Not Modify Shared Models Directly

If one domain needs different semantics, create a specialization or adapter instead of modifying the shared model for a local need.

## 17. Model Transformations and Mapping

Domains can use separate models and convert between them via adapters or mappings.

For example:

~~~text
CRM.Customer
      |
      v
CustomerMapping
      |
      v
Sales.CustomerProfile
~~~

### 17.1. Anti-Corruption Layer

A mapping layer shields the domain from external model semantics. This is useful when integrating legacy systems or third-party packages.

### 17.2. Explicit Mapping

Mappings should state source fields, target fields, conversions, and missing-data behavior. Avoid implicit mappings based solely on field names if that risks subtle bugs.

### 17.3. Lossy Transformations

If the target model cannot represent the full source model, document dropped data or store it as extension metadata. Never treat a mapping as lossless if it is not.

### 17.4. Mapping Validation

Verify every required target field receives a value, enums map exhaustively, and conversions do not lose precision.

### 17.5. Round-Trip Mapping

If bidirectional conversion is required, test whether source -> target -> source preserves information. Not every mapping is round-trip capable.

## 18. Versioning and Evolution of Shared Models

Shared models have many consumers, so changes require planning.

### 18.1. Additive Changes

Adding optional fields is usually safer than removing or retyping fields. Still, consumers with strict schema validation may reject new fields; check real compatibility.

### 18.2. Renaming

Renaming may require temporary aliases, deprecated fields, or migration tools that update references. Never rename without providing a migration path.

### 18.3. Type Changes

Changing `String` to `Identifier` or `Integer` to `Decimal` requires conversion rules, validation, and data migration.

### 18.4. Constraint Changes

Raising a minimum length, narrowing an enum, or adding a `required` constraint can invalidate legacy data even when schema shape appears unchanged.

### 18.5. Deprecation Lifecycle

Models or fields can progress through supported, deprecated, migration-available, and removed states. Diagnostics should name replacements and removal versions.

### 18.6. Compatibility Matrices

When compilers, runtimes, and model packages version independently, publish supported combinations. Package managers can verify compatibility before building.

## 19. Documenting Reusable Models

Shared models need documentation explaining ownership, semantics, and usage.

A model reference page should include:

- Name and qualified name.
- Package/module and owner.
- Domain purpose.
- Fields, types, requiredness, and constraints.
- Invariants and lifecycle.
- Examples.
- Serialization behavior.
- Dependencies.
- Version and compatibility.
- Deprecated members and migration paths.

### 19.1. Example-Driven Docs

Examples showing a model across multiple contexts help consumers understand how it is used and where its limits lie.

### 19.2. Ownership Metadata

Record owner teams, contacts, or repositories. When issues arise with a model, users know where to report them.

### 19.3. Generated References

Documentation generators can build field tables and type references from metamodels. Prose is still needed to explain semantics not derivable from structure alone.

### 19.4. Discoverability

IDE completion, hover, symbol search, and catalogs help users find existing models before inventing new ones.

## 20. Testing for Model Reuse

Reuse widens impact radius, so tests must cover both origin models and consumers.

Test categories:

1. Standalone parsing and validation of model packages.
2. Import/export and qualified name resolution.
3. Shared types used across multiple modules.
4. Inheritance and composition.
5. Generic constraints and variance if supported.
6. Dependency resolution and version conflicts.
7. Cycle detection.
8. Extension compatibility.
9. Schema serialization/deserialization.
10. Model migration across versions.
11. Mapping and lossless/lossy transformations.
12. Compilation of generated code.
13. Documentation examples.
14. Incremental builds and cache invalidation.

### 20.1. Consumer Contract Tests

A shared package should include representative consumer tests confirming public models are sufficient and do not leak internal details.

### 20.2. Compatibility Tests

Run old consumer fixtures against new packages to catch breaking changes. Use schema diffs or compiler diagnostics.

### 20.3. Dependency Graph Tests

Check that there are no circular dependencies, version conflicts, or policy-violating transitive dependencies.

### 20.4. Serialization Tests

Save models using older versions and load them with newer versions to verify migration/upcasting. Test unknown fields and optional fields as well.

### 20.5. Performance Tests

A large shared model graph can slow down loading and linking. Benchmark resource counts, resolution times, and memory when needed.

## 21. Security and Trust Boundaries

Model packages can contain metadata, code generation templates, or plugins. Never treat every dependency as trusted simply because it was imported.

Safeguards:

- Use only approved registries/sources.
- Pin versions and verify checksums/signatures.
- Review executable generator/template code.
- Restrict plugin and extension privileges.
- Never embed secrets in model packages.
- Control external schema references.
- Validate package metadata and dependency graphs.
- Track dependency vulnerabilities and licenses.
- Audit changes to critical public models.

### 21.1. Untrusted Model Definitions

Parsers should treat model source as data. If the DSL supports macros/plugins, execution requires sandboxing and explicit permissions.

### 21.2. Supply Chain

Shared model packages can affect multiple products. Signing, provenance, and immutable releases verify package origin and integrity.

### 21.3. Data Exposure

A shared model can accidentally expose sensitive fields in APIs or logs. Enforce schema classification and serialization policies at boundaries.

## 22. Comprehensive Example: Shared Models Across Domains

A workspace has three modules (across four namespaces):

~~~text
common.identity
common.money
sales.orders
billing.invoices
~~~

Shared identity:

~~~text
module common.identity {
    type CustomerId = Identifier
    type Address {
        line1: String
        city: String
        postalCode: String?
    }
}
~~~

Shared money:

~~~text
module common.money {
    type CurrencyCode
    type Money {
        amount: Decimal
        currency: CurrencyCode
    }
}
~~~

Sales:

~~~text
module sales.orders {
    import common.identity.CustomerId
    import common.identity.Address
    import common.money.Money

    entity Order {
        id: OrderId
        customerId: CustomerId
        shippingAddress: Address
        total: Money
    }
}
~~~

Billing:

~~~text
module billing.invoices {
    import common.identity.CustomerId
    import common.money.Money

    entity Invoice {
        customerId: CustomerId
        amountDue: Money
    }
}
~~~

### 22.1. Benefits

Sales and Billing use identical definitions of `CustomerId` and `Money`. Validation, serialization, and documentation can be managed centrally.

### 22.2. Domain Boundaries

`Sales.Order` and `Billing.Invoice` remain separate models because their lifecycles and invariants differ. Reuse applies only to genuinely shared concepts.

### 22.3. Changing Shared Models

If `Money` adds a currency precision rule, both consumers must run compatibility tests. If a change is breaking, `common.money` v2 can be published so consumers upgrade on independent schedules.

## 23. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Copying models across modules | Model drift and duplicate fixes | Use owned shared packages |
| Creating one giant `common` module | High coupling and wide release blast radius | Split by domain cohesion |
| Reusing models with differing semantics | Consumers misinterpret invariants | Keep bounded contexts separate |
| Using inheritance for all reuse | Deep, rigid hierarchies | Prefer composition where appropriate |
| Overly broad wildcard imports | Name collisions and unclear origins | Explicit imports and aliases |
| Unversioned shared packages | Non-reproducible consumer builds | Semantic versioning and lockfiles |
| Allowing circular imports | Unpredictable loading and builds | Extract abstractions and check graph |
| Ignoring diamond conflicts | Type resolution depends on order | Deterministic dependency resolution |
| Arbitrarily overriding original models | Other consumers see altered behavior | Extension points and ownership |
| Skipping serialization compatibility tests | Legacy data fails to load | Versioned schema tests |
| Testing models in isolation only | Consumer integrations break | Consumer contract tests |
| Exporting internal details | Public API hard to change | Public/internal visibility |

## 24. Principles of Model Reuse Design

When building model reuse for a DSL, apply the following principles:

1. **Share genuinely common concepts.** Never force bounded contexts onto one model just because names match.
2. **Place module boundaries by domain cohesion.** Packages need clear responsibilities and owners.
3. **Use explicit imports/exports.** Qualified names and aliases make resolution understandable.
4. **Prefer composition for has-a relationships.** Use inheritance when subtypes can substitute for the base contract.
5. **Support generics in a controlled manner.** Type constraints and variance need clear semantics.
6. **Keep public models small and stable.** Do not export implementation details.
7. **Manage the dependency graph.** Detect cycles, conflicts, and unnecessary dependencies.
8. **Version packages.** Pin dependencies and publish compatibility.
9. **Provide extension points.** Allow domain specialization without editing shared source.
10. **Use mappings when domains differ.** Anti-corruption layers protect semantics.
11. **Test serialization and migration.** Reused models often outlive a single release.
12. **Test consumers too.** Public models must be verified through consuming modules.
13. **Document ownership and semantics.** Users need to know what to import and who maintains it.
14. **Protect the supply chain.** Verify package origins, signatures, and plugin permissions.
15. **Track impact scope.** Changes to shared models require impact analysis.

## 25. Conclusion

Model reuse enables multiple DSL modules to share types, schemas, entities, behaviors, and metamodels without maintaining independent copies. Reuse can be achieved via import/export, composition, inheritance, generic types, library functions, grammar fragments, and package dependencies. Each mechanism carries its own semantics and trade-offs.

A sustainable design requires sensible module boundaries, clear ownership, acyclic dependency graphs, deterministic resolution, versioning, and compatibility policies. For public shared models, verify consumers, serialization, migrations, and generated outputs before releasing changes. When domains carry differing semantics, mappings or adapters are usually safer than forcing them into a single shared model.

When model reuse is managed as a versioned and tested contract, a DSL cuts duplication, improves consistency, and lets teams develop independently on a shared conceptual foundation.
