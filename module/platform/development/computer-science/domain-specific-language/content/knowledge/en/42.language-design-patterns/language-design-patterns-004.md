# Convention-Based Declaration

## 1. What Is Convention-Based Declaration in a DSL?

A Domain-Specific Language (DSL) often has many declarations repeating the same shape: service names, endpoints, schemas, fields, rules, tasks, events, modules, or handlers. If every declaration had to explicitly write out all metadata, configurations, and bindings, source files would become verbose and hard to maintain.

**Convention-based declaration** is a DSL design approach that lets the compiler or runtime infer part of the configuration from predefined rules. Authors declare only what differs; the remaining details are determined by convention.

This approach is often called *convention over configuration*: favoring consistent defaults to cut repetitive configuration while still allowing overrides when a specific case genuinely deviates from the norm.

For example, if schema names and file names follow a rule:

~~~text
schema Customer {
    id: UUID
    name: String
}
~~~

The compiler might infer:
- The schema is named `Customer`.
- The default resource key is `customers` if the convention defines pluralization that way.
- The corresponding file could be `Customer.dsl` or `customer.schema` under the configured file mapping.
- The exported type name is `Customer` if default visibility allows it.

This is only an illustrative example. A concrete DSL must publish exactly which conventions exist and how results are inferred. Different compilers, plugins, or IDEs must never guess independently.

Convention-based declaration helps:
- Reduce boilerplate.
- Keep source consistent across modules.
- Speed up authoring common declarations.
- Support code generation and discovery.
- Reduce errors caused by forgetting default configurations.
- Keep workflows simple for ordinary cases.

However, conventions are only useful when they are easy to understand, deterministic, checkable, and do not create unexpected behavior.

## 2. Convention over Configuration

Convention over configuration is a design principle where the system selects default behavior according to general rules. Users only need to declare what differs from the defaults.

For example, in a workflow DSL:

~~~text
workflow OrderApproval {
    task ValidateOrder
    task ReserveInventory
    task NotifyCustomer
}
~~~

If the DSL has a naming convention, the compiler can infer operation IDs from task names, infer handlers by namespace, or assign tasks to a default group.

Instead of writing:

~~~text
workflow OrderApproval {
    task ValidateOrder {
        id: "validateOrder"
        handler: "handlers.ValidateOrder"
        retry: 0
        timeout: 30s
        enabled: true
    }
}
~~~

users only write what needs to change:

~~~text
workflow OrderApproval {
    task ValidateOrder {
        timeout: 10s
    }
}
~~~

Remaining values come from conventions or default profiles.

### 2.1. Goals of a Convention

A good convention:
- Fits the majority of cases.
- Relies on information already present in the source or project model.
- Produces stable results.
- Does not depend on random environment conditions.
- Is easy to look up in documentation.
- Can be overridden explicitly.
- Produces diagnostics when it cannot be applied.

### 2.2. Configuration Is Still Needed

Convention does not eliminate configuration. It reduces duplicate configuration by providing defaults.

A system typically has three layers:

1. Convention: default rules of the DSL or framework.
2. Configuration: values specified by the project or module.
3. Explicit declaration: values declared directly on the construct.

Precedence must be specified. A common model is that explicit declarations beat project configuration, and project configuration beats convention defaults, though not every DSL chooses this exact order.

### 2.3. Convention Is Not Guessing

The compiler should not guess arbitrarily from similar names or structures. If a convention does not yield a unique result, the compiler must report ambiguity or require an explicit declaration.

For example, a class named `User` might correspond to a `users` table, a `/users` endpoint, a `user-events` topic, or a `UserLifecycle` workflow. All of those resources should not be inferred solely from the class name if the DSL has not defined explicit mappings.

## 3. Common Types of Conventions

Conventions can apply across multiple layers of a DSL.

| Convention Type | Example | Inferred Result |
|---|---|---|
| Naming | CustomerProfile | Identifier or operation ID |
| File layout | models/Customer.dsl | Module or namespace |
| Declaration shape | Field named `id` | Default primary key |
| Type mapping | String | Storage data type |
| Resource mapping | Customer | Resource path or table |
| Handler binding | CreateOrder | Handler by naming pattern |
| Visibility | Declaration in public module | Default export |
| Lifecycle | Task without retry declared | Default retry policy |
| Serialization | Object schema | JSON field mapping |
| Validation | Field typed `Email` | Default validator |
| Documentation | Declaration with doc comment | Generated description |
| Dependency | Import by namespace | Module resolution |
| Testing | File with `Test` suffix | Test discovery |
| Deployment | Module in `functions` folder | Deployment unit |

Not every convention should be enabled. An infrastructure configuration DSL may prefer explicit declarations because incorrect inference carries high risk. A CRUD or simple workflow DSL can benefit significantly from naming and structure conventions.

## 4. Naming Conventions

Naming conventions standardize how names are derived from declarations.

### 4.1. Identifier Conventions

A DSL may choose `camelCase` for fields and operations, `PascalCase` for types, `kebab-case` for files, or `snake_case` for database columns.

For example:

~~~text
type CustomerProfile {
    firstName: String
    lastName: String
}

operation createCustomerProfile
~~~

Conventions can infer wire field names or database columns, provided the conversion algorithm is documented.

### 4.2. Singular and Plural

Resources often have singular names in the model and plural names in collection routes:

~~~text
resource Customer {
    collectionPath: "/customers"
    itemPath: "/customers/{customerId}"
}
~~~

To infer `collectionPath` from `Customer`, the DSL needs pluralization rules. Irregular words like `Person`, `Child`, or `Category` can trip up naive pluralization.

Overrides should be allowed:

~~~text
resource Person {
    collectionPath: "/people"
}
~~~

### 4.3. Prefixes and Suffixes

Conventions can add suffixes or prefixes:
- `CreateOrderHandler`.
- `OrderRepository`.
- `CustomerSchema`.
- `PaymentValidator`.
- `OrderEvents`.

Clarify whether the suffix is part of the logical name or merely an implementation discovery convention.

### 4.4. Case Sensitivity

Documentation must state whether names are case-sensitive. A system might use case-sensitive identifiers in the DSL while mapping to case-insensitive paths on another platform; the mapping must be specified.

### 4.5. Collisions

Two distinct names can collapse to the same name after normalization. For example, `firstName` and `first_name` might both map to `first_name`.

The compiler should detect collisions after applying conventions, not only check initial source names.

### 4.6. Reserved Names

Conventions may reserve default names such as `id`, `createdAt`, `updatedAt`, or `default`. If those names are already used, clear precedence rules or diagnostics are needed.

## 5. File Layout and Module Discovery Conventions

A DSL can infer modules from file locations in a project.

Example structure:

~~~text
project/
  dsl/
    models/
      Customer.dsl
      Order.dsl
    workflows/
      OrderApproval.dsl
    services/
      PaymentService.dsl
~~~

Conventions can map:
- The `models` directory to the `models` namespace.
- The `workflows` directory to the `workflows` namespace.
- File names to module names.
- Files ending in `.test.dsl` to test modules.
- Files in `migrations` to migration artifacts.

### 5.1. Root Directory

Define which root is used to compute relative paths. A single file must not resolve to different module identities depending on the current working directory.

### 5.2. Directory-to-Namespace Mapping

Path segments can map to namespace segments:

~~~text
dsl/models/customer/Address.dsl
    -> models.customer.Address
~~~

Specify:
- Whether segments may contain hyphens.
- How Unicode is normalized.
- How casing is handled.
- Hidden directories.
- Symlinks.
- Duplicate filenames on case-insensitive filesystems.

### 5.3. Discovery Boundaries

Module discovery needs root boundaries. It must not scan the entire filesystem or follow symlinks outside the project unless policy permits.

### 5.4. Explicit Module Declarations

A file can declare its module name explicitly:

~~~text
module commerce.orders
~~~

When an explicit module declaration differs from the path-derived name, the DSL needs a clear rule: reject, allow an alias, or treat the explicit name as the authoritative identity.

### 5.5. Stable Identity

Avoid using file location as the sole identity if files can move. Use stable module IDs and treat file path as a discovery attribute.

## 6. Declaration Shape Conventions

Conventions can infer metadata from declaration structure.

For example:

~~~text
entity Customer {
    id: UUID
    name: String
    email: Email
}
~~~

A DSL may define that:
- Field `id` is the default identifier.
- Fields of type `Email` are validated as email addresses.
- Fields annotated with `required` are mandatory.
- Fields without visibility modifiers take the default visibility.
- Collection-typed fields serialize as arrays.

These rules must be published explicitly. Do not expect users to deduce them from names or types without documentation.

### 6.1. Conventional Primary Keys

A convention can treat a field named `id` as the primary key:

~~~text
entity Product {
    id: UUID
    name: String
}
~~~

If an entity uses `productId` instead of `id`, allow explicit specification:

~~~text
entity Product {
    @key
    productId: UUID
    name: String
}
~~~

State clearly whether composite keys are supported and how the convention handles multiple fields marked as keys.

### 6.2. Timestamps

A convention may recognize `createdAt` and `updatedAt` as lifecycle fields. Specify who generates the values, timezone, precision, and whether users can write them directly.

### 6.3. Soft Delete

Do not automatically infer `deletedAt` or `isDeleted` from field names alone. Soft delete affects queries, uniqueness, retention, and auditing, so it usually requires an explicit annotation or policy.

### 6.4. Type-Based Conventions

An `Email` type can default to an email validator; `Money` can carry currency semantics; `URL` can use a URI parser. These mappings must be part of the type contract.

## 7. Conventions for Handler and Dependency Binding

A DSL can locate implementations automatically from operation or declaration names.

For example:

~~~text
operation CreateOrder {
    input: CreateOrderRequest
    output: Order
}
~~~

If a convention maps handlers by name:

~~~text
CreateOrder -> handlers.CreateOrderHandler
~~~

then the compiler or runtime can resolve implementations without declaring a handler path on every operation.

### 7.1. Handler Discovery

Define:
- Searched namespaces.
- Naming transformations.
- Visibility.
- Overload behavior.
- Module dependencies.
- Version compatibility.
- How missing handlers are handled.

### 7.2. Ambiguous Binding

If two implementations match equally well, the compiler must not pick one by unstable filesystem or classpath order. Report ambiguity and require an explicit binding.

### 7.3. Explicit Binding Override

Allow:

~~~text
operation CreateOrder {
    handler: commerce.handlers.CustomCreateOrder
}
~~~

Explicit bindings must take precedence per published rules and be type-checked against the operation signature.

### 7.4. Dependency Injection

Conventions can map parameter types to service registrations. Distinguish:
- Injected dependencies.
- Self-instantiated dependencies.
- Singleton, scoped, or transient lifetimes.
- Dependency lifetimes.
- Disposal behavior.

Do not instantiate arbitrary dependencies just because a class with a matching name was found.

### 7.5. Runtime Discovery vs. Build-Time Binding

Build-time binding catches errors early and produces deterministic artifacts. Runtime discovery is more flexible but can fail at deployment or depend on the classpath. Documentation should state which approach the DSL uses.

## 8. Conventions for API and Resource Mapping

An API DSL can infer routes, methods, or schema mappings from resource declarations.

For example:

~~~text
resource Customer {
    fields {
        id: UUID
        name: String
    }
}
~~~

A CRUD convention might generate:
- `GET /customers`.
- `GET /customers/{id}`.
- `POST /customers`.
- `PATCH /customers/{id}`.
- `DELETE /customers/{id}`.

However, not every resource should expose full CRUD operations. Endpoint generation must account for authorization, lifecycle, validation, and domain rules.

### 8.1. Opt-In Resource Generation

Require resources to declare a profile:

~~~text
resource Customer {
    api: crud
}
~~~

The profile determines which operations are generated. This is an explicit opt-in even though route details still follow convention.

### 8.2. Method Inference

Certain action names can map to methods:
- `list`/`read` -> `GET`.
- `create` -> `POST`.
- `replace` -> `PUT`.
- `update` -> `PATCH`.
- `delete` -> `DELETE`.

Do not infer HTTP methods solely from names if operations have different semantics. For example, an action named `recalculate` might be read-only, create side effects, or launch a job.

### 8.3. Route Parameter Conventions

An `id` field can map to a path parameter. Define type, encoding, route collisions, and behavior when an ID does not exist.

### 8.4. Request/Response Schema Conventions

`CreateCustomerRequest` can be used for the request body and `Customer` for the response. When multiple representations exist, require explicit schema selection.

### 8.5. Security Defaults

Never open endpoints publicly just because a declaration omits security settings. Safe conventions require authentication by default, allowing public access only through an explicit, reviewed policy.

## 9. Conventions for Validation and Serialization

Conventions can attach default validators or serializers based on types and field metadata.

For example:

~~~text
schema Registration {
    email: Email
    age: Integer
    displayName: String
}
~~~

The `Email` type can check format; `Integer` can check type; `displayName` can apply length limits per profile.

### 9.1. Type-to-Validator Mapping

State which validator attaches to each type:
- `Email`.
- `URL`.
- `UUID`.
- `Date`.
- `Duration`.
- `Money`.
- `CountryCode`.

Validators must have deterministic, versioned semantics. A validator changing behavior can reject previously valid inputs.

### 9.2. Required Fields

Some DSLs treat non-null fields as required; others distinguish required from nullable. Do not infer requiredness solely from type unless language semantics specify it.

### 9.3. Naming-Based Validation

Do not automatically attach sensitive validators just because a field is named `password`, `email`, or `phone` without trustworthy types or annotations. Names cause false positives and cannot replace data classification.

### 9.4. Serialization Naming

Conventions can transform field names:
- `camelCase` to `snake_case`.
- `PascalCase` to `camelCase`.
- DSL name to JSON property.

Clarify whether mappings apply to wire format, database schema, or both. Explicit renames need clear precedence.

### 9.5. Null, Absent, and Default

Serialization must distinguish:
- Field absent.
- Field present with `null`.
- Field present with default.
- Field omitted during serialization.

These states can carry different semantics for `PATCH` operations and schema evolution.

## 10. Conventions for Workflows, Rules, and Events

In a workflow DSL, conventions reduce repetitive metadata for tasks, transitions, and event handlers.

### 10.1. Task Defaults

Tasks can receive default timeout, retry, queue, or owner from a workflow profile.

~~~text
workflow OrderFlow {
    defaults {
        timeout: 30s
        retry: 2
    }

    task ValidateOrder
    task ReserveStock {
        retry: 0
    }
}
~~~

`ReserveStock` overrides the default retry count. The DSL must explain how defaults are inherited and merged.

### 10.2. Transition Naming

Transition names can be inferred from source/target states:

~~~text
transition Pending -> Approved
~~~

The compiler can generate an ID like `Pending_to_Approved`. If multiple transitions share the same state pair with different triggers, require an explicit ID.

### 10.3. Event Handler Discovery

Handler names can map from event names by convention. However, event version, payload schema, and delivery semantics still need explicit declaration or resolution.

### 10.4. Retry and Idempotency

Do not infer high retry counts for all tasks. Retrying side effects can produce duplicate actions if handlers are not idempotent. Conventions need safe defaults and per-task overrides.

### 10.5. Transaction Boundaries

Transactions should not be inferred merely because multiple tasks appear in the same block. Require an explicit rule for transaction scope or a very clear convention tied to operation type.

## 11. Convention Resolution and Precedence

When multiple sources supply values, the DSL must define which source wins.

A precedence model could be:

~~~text
Platform policy
      |
      v
Project configuration
      |
      v
Module configuration
      |
      v
Declaration-level setting
      |
      v
Convention default
~~~

This is an example precedence order; some platform policies cannot be overridden by source code.

### 11.1. Resolution Stages

A pipeline may:
1. Parse declarations.
2. Resolve module identities.
3. Apply naming conventions.
4. Load project/module configuration.
5. Merge explicit declaration values.
6. Validate the final model.
7. Generate the effective declaration model.

Maintain an intermediate representation holding both original and effective values.

### 11.2. Default vs. Inherited Value

A default is used when no other value is provided. An inherited value comes from a parent scope. These differ when the parent changes.

For example, a task with no timeout declared might:
- Use a convention default of `30s`.
- Inherit the workflow's timeout.
- Use the platform default.

Documentation must state the order and how undeclared settings are represented.

### 11.3. Merge Semantics

For scalars, overrides usually replace values. For lists, maps, or nested objects, you can:
- Replace entirely.
- Merge by key.
- Append.
- Deduplicate.
- Reject conflicts.

Do not let merge behavior depend on implementation details.

### 11.4. Null and Reset

Distinguish an omitted field from explicit `null` or reset-to-default. For example, `null` may be a valid value, whereas a `reset` keyword may drop overrides and revert to convention.

### 11.5. Explaining Effective Configuration

Tooling should display:
- Effective value.
- Source value if present.
- Providing source.
- Applied convention rule.
- Winning override.
- Convention profile version.

This helps debug why the runtime received a value different from what appears directly in source.

## 12. Determinism and Predictability

Conventions must be deterministic: identical source, configuration, language version, and environment inputs must produce the same effective model.

### 12.1. Independent of Filesystem Order

If discovery finds multiple files, do not choose the first implementation by directory listing order. Filesystem enumeration varies across platforms.

### 12.2. Independent of Current Directory

Module resolution should rely on project root or configured roots, never on the directory from which a process happens to start.

### 12.3. Independent of Current Time

Conventions should not select behavior based on current time or build date unless time is an explicit, versioned/recorded input.

### 12.4. Independent of Implicit Environment

Environment variables, locales, operating systems, and classpaths can affect resolution. Declare such inputs explicitly or fix them in build/runtime profiles.

### 12.5. Stable Generated Names

Auto-generated names must remain stable when declarations do not change. Avoid random IDs or absolute paths if they create spurious diffs between developer machines and CI.

### 12.6. Reproducible Builds

Build artifacts should record:
- DSL version.
- Convention profile/version.
- Project config hash.
- Dependency versions.
- Compiler version.
- Relevant environment inputs.

This allows reconstructing effective declarations and tracing changes.

## 13. Ambiguity, Conflicts, and Diagnostics

Convention resolution can fail when multiple candidates match or data is missing.

### 13.1. Ambiguous Discovery

For example, two handlers match a naming convention:

~~~text
handlers.CreateOrder
plugins.CreateOrder
~~~

The compiler must report both candidates and require an explicit binding. Never pick one by import order.

### 13.2. Convention Collisions

Two declarations may produce the same route, operation ID, table name, or generated symbol. Collisions must be detected after normalization.

### 13.3. Missing Convention Targets

If a convention expects a handler but finds none, diagnostics should clearly state:
- Which operation lacks a binding.
- Which namespaces were searched.
- Which naming pattern was used.
- How to declare an explicit binding.

### 13.4. Unsupported Shapes

A declaration may resemble a convention but lack a field or have an incompatible type. The compiler should explain why it was not recognized rather than silently ignoring it.

### 13.5. Diagnostic Severities

Use:
- Error: model cannot resolve or creates undefined behavior.
- Warning: convention works but carries risk or is nearing deprecation.
- Info: compiler applied a default.
- Hint: declaration can be simplified using a convention.

### 13.6. Explainability

Diagnostics should point to the source location and the convention source. An `explain` command or panel can show the resolution trace from declaration to effective value.

## 14. Explicit Overrides and Escape Hatches

Conventions cannot cover every case. A DSL needs clear override mechanisms.

For example:

~~~text
resource Customer {
    path: "/people"
    table: "crm_person"
}
~~~

Explicit values replace inferred values according to precedence rules.

### 14.1. Per-Field Overrides

Allow overriding a single field while preserving other conventions. This is usually less surprising than disabling all conventions.

### 14.2. Disabling Conventions

Allow disabling specific conventions:

~~~text
resource LegacyRecord {
    conventions: none
}
~~~

If supported, clarify which conventions are disabled: naming, route generation, schema mapping, or all of them.

### 14.3. Custom Mappings

Allow declaring typed mapping functions or annotations. Avoid running arbitrary scripts during the compile phase just to transform names.

### 14.4. Explicitness for Sensitive Behavior

Behaviors affecting security, data retention, public exposure, payments, or deletion should generally require explicit declarations or opt-in. Safe conventions can choose deny/disabled as the default.

### 14.5. Override Validation

Explicit overrides must still be validated. For example, a handler path must resolve and its signature must match the operation.

## 15. Convention Profiles and Project Configuration

A project can choose a profile to apply a group of conventions.

For example:

~~~text
conventionProfile "standard-api" {
    naming: camelCase
    routeStyle: plural-kebab-case
    defaultAuthentication: required
    requestValidation: strict
}
~~~

### 15.1. Built-In Profiles

Can provide:
- Minimal.
- Standard.
- Strict.
- Legacy compatibility.
- Framework-specific.

Each profile must document its exact accompanying rules and defaults.

### 15.2. Custom Profiles

Projects can define custom profiles. Use a schema and version rather than an uncontrolled bag of settings.

### 15.3. Profile Inheritance

Profiles can inherit from other profiles, provided cycle detection and clear merge rules exist.

### 15.4. Profile Selection

Profiles are selected at project or module scope. Specify whether per-declaration overrides are allowed.

### 15.5. Environment-Specific Profiles

Development and production may differ in logging, timeouts, or external endpoints. However, source semantics should never silently change across environments.

Separating compile-time convention profiles from runtime deployment configuration keeps builds reproducible.

## 16. Conventions and Schema Evolution

When conventions change, the same source can produce a different effective model.

For example, pluralization rules change from suffix-based to dictionary-based. `Customer` may map identically, while `Person` changes from `/persons` to `/people`.

### 16.1. Versioning Conventions

Convention profiles should be versioned. Build records should store the version used.

### 16.2. Breaking Convention Changes

Potentially breaking changes include:
- Changing naming transformations.
- Changing route generation.
- Changing serialized field names.
- Changing handler discovery precedence.
- Changing default visibility.
- Changing default security.
- Changing type mappings.
- Changing merge semantics.

### 16.3. Migration Reports

Tooling can compare the effective model before and after upgrading a convention version:
- Generated name changed.
- Route changed.
- Handler binding changed.
- Schema changed.
- Default policy changed.
- Declaration became ambiguous.

### 16.4. Pinning

Projects can pin convention profile versions to avoid unintended changes when upgrading the compiler.

### 16.5. Deprecation

An older convention can be deprecated with warnings, a migration guide, and a clear removal timeline.

## 17. Conventions in IDE and Developer Tooling

The IDE must clarify what the user wrote versus what was generated by convention.

### 17.1. Completion

Autocomplete can suggest minimal declarations and show default values. Suggestions must match the current language version and profile.

### 17.2. Go to Definition

When a handler or schema is resolved by convention, Go to Definition should open the exact target and show which rule resolved it.

### 17.3. Find Usages

Generated symbols must link back to their originating declarations. Otherwise, users struggle to find where routes, operation IDs, or handler bindings originate.

### 17.4. Hover and Effective Values

Hover can display:
- Effective value.
- Convention source.
- Explicit override.
- Inherited configuration.
- Profile version.

### 17.5. Refactoring

Renaming a declaration can alter generated names. The IDE should preview affected symbols, routes, and tables before applying changes.

### 17.6. Quick Fixes

Tooling can:
- Add an explicit override.
- Resolve an ambiguous binding.
- Disable a convention for a field.
- Rename a declaration to avoid collisions.
- Materialize a generated value into an explicit value.

## 18. Testing Convention Resolution

Conventions are compiler logic and must be tested independently.

### 18.1. Unit Tests

Test each rule:
- Naming transformations.
- File-to-module mapping.
- Type-to-validator mapping.
- Handler discovery.
- Default values.
- Merge behavior.
- Explicit overrides.

### 18.2. Precedence Tests

Create tests where multiple sources specify the same field and verify the winning source matches specification.

### 18.3. Ambiguity Tests

Test:
- Two handlers with the same name.
- Two routes normalizing to the same path.
- Two declarations generating the same symbol.
- Import resolution with multiple candidates.

### 18.4. Determinism Tests

Run the same project with:
- Different file ordering.
- Different operating systems.
- Different current directories.
- Cache enabled/disabled.
- Clean and incremental builds.

The effective model must match whenever inputs are equivalent by specification.

### 18.5. Golden Tests

Save effective models or generated artifacts as golden outputs. When conventions change, diffs reveal exactly which generated values changed.

### 18.6. Migration Tests

Test older projects when upgrading convention profiles and confirm migration reports reflect breaking changes.

## 19. Performance and Caching

Convention resolution may require scanning modules, resolving symbols, and generating declarations.

### 19.1. Avoid Repeated Discovery

Do not scan the entire project for each declaration. Build indexes by namespace, type, or naming pattern.

### 19.2. Incremental Resolution

When a handler is added or renamed, only re-resolve operations depending on that convention if the dependency graph permits.

### 19.3. Cache Invalidation

Cache keys should include:
- Source/module identity.
- Convention profile version.
- Project configuration.
- Dependency graph version.
- Compiler version.
- Relevant environment inputs.

### 19.4. Discovery Boundaries

Limit the number of modules and directories scanned. Do not let convention discovery turn into an unbounded filesystem search.

### 19.5. Explain Trace Cost

Resolution traces are very helpful when debugging, though they do not need to be fully materialized for every production build. Detail levels can be toggled in diagnostic or debug modes.

## 20. Security and Trust Boundaries

Conventions can automatically discover implementations or generate operations. That makes discovery part of the security boundary.

### 20.1. Do Not Expose Declarations Automatically

Finding a declaration does not mean it should be public. Visibility and API exposure require clear policies.

### 20.2. Do Not Grant Permissions Automatically

Handlers bound by convention do not automatically gain rights to read databases, make network calls, or access other tenants.

### 20.3. Trusted Roots

Module discovery must stay within trusted project roots and handle symlinks and path traversal safely.

### 20.4. Plugin Discovery

Never automatically load plugins merely because a filename or class matches a convention. Require registries, trust verification, and permission policies.

### 20.5. Secrets and Environment Configuration

Never put secrets into generated defaults or documentation. Environment-specific configurations require proper secret management and access control.

### 20.6. Supply Chain

If conventions locate implementations via dependency packages, pin versions, verify integrity, and prevent resolving untrusted dependencies unintentionally.

## 21. Common Mistakes

1. **Undocumented conventions:** users do not know what the compiler inferred.
2. **Overly broad name-based inference:** a single name is used to generate unrelated behaviors.
3. **No explicit overrides:** exceptions require hacking source structure.
4. **Unclear precedence:** unclear whether defaults, project config, or declarations win.
5. **Picking candidates by filesystem order:** non-deterministic builds.
6. **Missing post-normalization collision detection:** two declarations generate the same symbol.
7. **Auto-exposing public endpoints:** discovery unintentionally expands the attack surface.
8. **Conventions with side effects:** the compile phase makes network calls or mutates state.
9. **Unversioned conventions:** compiler upgrades unexpectedly alter behavior.
10. **Not explaining effective values:** debugging requires reading compiler code.
11. **Unbounded filesystem scanning:** slow compiles and crossing trust boundaries.
12. **Not checking handler signatures:** bindings resolve but fail at runtime.
13. **Unclear collection merging:** lists/maps get replaced or appended unexpectedly.
14. **Inferring security from field names:** a field named `password` is not automatically protected.
15. **Caches missing profile versions:** builds serve stale resolution results.
16. **No migration reports:** generated routes or schemas change unnoticed.

## 22. Process for Designing Conventions in a DSL

A practical process:

1. **Identify repetitive boilerplate:** find common declarations users write with identical structure.
2. **Choose high-value conventions:** prioritize rules that are easy to understand with few exceptions.
3. **Define convention inputs:** which names, paths, types, scopes, or profiles are used.
4. **Write exact transformation rules:** specify casing, pluralization, normalization, and collisions.
5. **Define precedence:** platform, project, module, declaration, and default.
6. **Design explicit overrides:** support field overrides and controlled disabling of conventions.
7. **Guarantee determinism:** avoid filesystem order, current directory, or implicit environment state.
8. **Define diagnostics:** ambiguity, missing targets, collisions, and unsupported shapes.
9. **Version convention profiles:** record versions in build/execution metadata.
10. **Integrate with IDEs:** effective values, Go to Definition, completion, and refactor previews.
11. **Test thoroughly:** precedence, collisions, ambiguity, deterministic builds, and migrations.
12. **Review security:** discovery roots, plugin trust, exposure, and permissions.
13. **Measure performance:** indexing, incremental resolution, and cache invalidation.
14. **Document thoroughly:** example defaults, overrides, non-inferred behavior, and explain tooling.
15. **Roll out gradually:** enable conventions via profiles or opt-in, monitoring diagnostics and migration impact.

## 23. Conclusion

Convention-based declaration keeps DSLs concise by inferring common values from naming, file layout, declaration shape, types, or project profiles. It reduces boilerplate and creates consistency, yet it is reliable only when rules are clearly specified, follow stable precedence, remain deterministic, and allow overrides.

The compiler must distinguish explicit, inherited, and convention-derived values; detect ambiguities and collisions; display effective configurations; and tie results to convention profile versions. Sensitive behaviors such as public exposure, authorization, plugin loading, and side effects require explicit policies. When conventions have strong diagnostics, tooling, tests, and migration support, DSL authors get convenient defaults while knowing precisely how their programs will resolve.
