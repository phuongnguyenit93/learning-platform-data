# Model Validation

In a Domain-Specific Language (DSL), the parser transforms text into a syntax tree (AST), after which name resolution and type checking produce a meaningful domain model. **Model validation** is the process of confirming that the model satisfies structural rules, relationship constraints, and business invariants before it is executed, used for code generation, or saved as an official configuration.

A DSL document can be syntactically valid yet still describe an invalid model. For example, a workflow might contain a task depending on a non-existent task; a service might request a negative replica count; a payment flow might transition directly from `DRAFT` to `SHIPPED`; or a task graph might contain a cycle making execution order impossible to determine. The parser does not necessarily catch these errors because they are not grammar errors. They belong to semantic analysis and model validation.

Model validation helps the system catch issues early, produce actionable diagnostics, and ensure the runtime receives only models that have passed all required conditions. To achieve this, one must clearly specify which model is validated, which rules apply, what input data is required, how errors are aggregated, and which conditions can only be verified at execution time.

## 1. What is a model in a DSL?

A **model** is a structured representation of the concepts belonging to the domain the DSL describes. It typically consists of objects, attributes, data types, relationships, and references between objects.

For example, a deployment DSL might describe:

```text
application "shop" {
    service "catalog" {
        replicas = 3
        port = 8080
    }

    service "checkout" {
        replicas = 2
        port = 8081
        depends_on = ["catalog"]
    }
}
```

After analysis, the model may contain an `Application` with two `Service` objects. Each service has a name, replica count, port, and dependency list. The `"catalog"` reference can be resolved into a direct link to the `catalog` service object.

A model differs from source text in that it focuses on meaning. A model normally does not need to retain whitespace, line breaks, or the order in which a user wrote attributes. It can carry derived information computed during analysis, such as resolved types, resolved references, or default values.

## 2. How does model validation differ from parsing and type checking?

A DSL pipeline typically includes multiple checking stages with distinct purposes:

```mermaid
flowchart TD
    A[Source text] --> B[Lexing and parsing]
    B --> C[AST]
    C --> D[Name resolution]
    D --> E[Type checking]
    E --> F[Domain model]
    F --> G[Model validation]
    G --> H[Execution or code generation]
    B --> X[Syntax diagnostics]
    D --> Y[Name diagnostics]
    E --> Z[Type diagnostics]
    G --> W[Model diagnostics]
```

- **Parsing:** confirms tokens and structure follow the grammar. For example, a `service` declaration missing `}` is a syntax error.
- **Name resolution:** determines which declaration a name refers to. For example, `depends_on = ["unknown"]` references an undeclared service.
- **Type checking:** confirms values and expressions have compatible types. For example, `replicas = "three"` is invalid if the field requires an integer.
- **Model validation:** confirms the entire model or groups of objects satisfy domain rules. For example, replica counts must be positive, ports must not collide within the same scope, or the dependency graph must be acyclic.

Boundaries between these steps can vary by architecture. Some simple model checks can happen right inside semantic analysis. Still, separating responsibilities helps organize diagnostics, testing, and rules spanning multiple objects.

## 3. Levels of validation

Model validation can be divided into levels ranging from local to global.

### 3.1. Single-attribute checks

Validating a single value independently of other objects:

- Quantity must be greater than 0.
- Name must not be empty.
- Network port falls within the permitted range.
- String length does not exceed limits.
- Timeout is non-negative.

For example, `replicas = -2` has a valid `Integer` type yet violates a domain rule.

### 3.2. Cross-attribute checks

Some rules depend on multiple fields of the same object:

- `startDate` must precede `endDate`.
- If `enabled = true`, `endpoint` must be supplied.
- If payment method is `BANK_TRANSFER`, bank account details must be present.
- `minReplicas` must not exceed `maxReplicas`.

These rules are often called cross-field constraints.

### 3.3. Cross-object relationship checks

Models commonly contain references and relationships across multiple objects:

- Every dependency must point to an existing task.
- Every order must reference a valid customer.
- A port or resource name must be unique within a defined scope.
- Parent–child relationships must obey specified cardinalities.

### 3.4. Whole-model checks

Some conditions can be evaluated only when viewing the entire model:

- The dependency graph contains no cycles.
- All required components are reachable from the entry point.
- No two resources claim the same unique identifier.
- Workflow steps can be ordered into a valid execution sequence.
- All cross-module references fall within permitted modules.

### 3.5. Execution-environment checks

Some rules depend on external context such as permissions, capacity, service versions, or system state. For example, whether a deployment account has permission to create a service can only be verified once runtime identity and target environment are known. These are typically runtime or preflight validation, not pure static checks.

## 4. Domain invariants

A **domain invariant** is a condition that must always hold true for an object or model within the scope it represents. If an invariant is violated, the model cannot be considered valid.

Order domain examples:

- Every line item quantity must be positive.
- Order total cannot be negative.
- A shipped order must have a shipping address.
- A paid order must have a corresponding payment transaction.
- Status `CANCELLED` must not coexist with shipping status `DELIVERED`.

Some invariants can be expressed directly in the DSL:

```text
entity Order {
    quantity: Integer
    total: Money
    status: OrderStatus

    invariant quantity > 0
    invariant total >= 0 VND
}
```

Exact syntax depends on the language. What matters is attaching invariants to the domain concepts they protect rather than scattering them across unclear responsibilities.

### 4.1. Local invariants vs. global invariants

A local invariant needs only one object's data, such as `quantity > 0`. A global invariant inspects multiple objects, such as ensuring every `service.port` in an application is unique.

Local invariants are easy to check upon object creation. Global invariants require a whole-model traversal or index. Avoid placing global checks inside individual object constructors if doing so forces objects to query global system state.

### 4.2. Where should invariants be enforced?

If models can be constructed from multiple inputs (DSL, API, forms, data imports), do not rely solely on the parser to enforce invariants. The domain model or a shared validation layer must enforce rules regardless of input channel.

The parser can catch errors early to pinpoint text locations, yet the model layer must still guard critical conditions before persistence or execution.

## 5. Structural constraints and cardinality

Structural constraints define which objects must exist, how many may exist, and how they nest.

Examples:

- An application must have at least one service.
- A service has exactly one name and one image.
- A task may have zero or more dependencies.
- Every workflow has exactly one entry task.
- A `parent` relation can point to at most one parent object.

Cardinality can be expressed using standard notation:

| Notation | Meaning | Example |
|---|---|---|
| `0..1` | Zero or one | A service may have a health check |
| `1` | Exactly one | Every task has one name |
| `0..*` | Zero or more | A workflow has a list of tasks |
| `1..*` | At least one | An application needs at least one service |

For example, if `Application.services` has cardinality `1..*`, an empty model must be rejected even if parsed from syntactically valid blocks.

## 6. Uniqueness and key constraints

Names or identifiers may have to be unique within a specific scope. Clearly define the scope of uniqueness:

- Unique within a block.
- Unique within a module.
- Unique across the entire application.
- Unique across a combination of fields.

For example, two services may share a name if they live in different namespaces, yet cannot share a name inside the same application if name serves as the lookup key.

A composite uniqueness constraint can apply to `(region, serviceName)`: identical service names are allowed in different regions, yet forbidden twice in the same region. The validator must construct composite keys rather than comparing fields individually.

## 7. Referential integrity

Referential integrity guarantees every relationship in the model points to a valid object.

Workflow DSL example:

```text
workflow "release" {
    task "compile" {}
    task "test" {
        depends_on = ["compile"]
    }
    task "publish" {
        depends_on = ["test"]
    }
}
```

The references `compile` and `test` must resolve to actual tasks. If `publish` depends on `package` while no `package` task exists, the model violates referential integrity.

Validation must confirm:

- The target object exists.
- The target object has the kind required by the relationship.
- The target object lies within a referencable scope.
- The relationship obeys cardinality and domain rules.
- If cyclic dependencies are forbidden, the relationship graph is acyclic.

Resolve names before running validators that inspect target attributes. If a reference remains unresolved, validators should avoid emitting cascading secondary errors such as "missing attribute on non-existent object".

## 8. Dependency graph validation

Many DSLs model workflows, pipelines, builds, or deployments as graphs. Each object is a vertex, and each dependency is an edge. A workflow can execute in topological order if the graph is a directed acyclic graph (DAG).

Example:

```mermaid
flowchart LR
    A[compile] --> B[test]
    B --> C[package]
    C --> D[publish]
```

This graph is acyclic and admits a valid execution order: `compile`, `test`, `package`, `publish`.

Adding `compile depends_on publish` creates a cycle:

```mermaid
flowchart LR
    A[compile] --> B[test]
    B --> C[package]
    C --> D[publish]
    D --> A
```

No execution order can satisfy all dependencies.

### 8.1. Cycle detection via DFS

A standard algorithm tracks three states per vertex:

- `WHITE`: unvisited.
- `GRAY`: currently on the active DFS path.
- `BLACK`: completely processed.

If DFS encounters a `GRAY` vertex, it has found a back edge to an ancestor and detected a cycle. Using adjacency lists, time complexity is `O(V + E)`, where `V` is vertices and `E` is edges.

### 8.2. Topological sort

Kahn's algorithm uses in-degrees. Starting from vertices with in-degree 0, enqueue them sequentially and decrement the in-degrees of dependent vertices. If all `V` vertices are processed, the graph is a DAG. If vertices remain unprocessed, the graph contains a cycle.

Topological sorting both validates acyclicity and produces an execution order. However, when multiple valid topological orders exist, the DSL must decide whether the runtime may pick any valid order or must follow a deterministic rule such as declaration order or name order.

## 9. Cross-field and conditional constraints

Some rules depend on combinations of multiple attributes.

Example:

```text
service "api" {
    exposure = PUBLIC
    tlsEnabled = true
    certificate = "api-cert"
}
```

If `exposure = PUBLIC`, `certificate` may be mandatory. If `exposure = INTERNAL`, it may be optional. This is a conditional constraint.

Expressed logically:

\[
exposure = PUBLIC \Rightarrow certificate \neq null
\]

Similarly, if `retryPolicy.enabled = false`, `maxAttempts` or `backoff` may be optional; if retries are enabled, they must hold valid values.

When designing validators, organize related rules into domain-named groups. Avoid one giant validation function stuffed with every conditional check, which becomes hard to test and explain.

## 10. State and state-transition constraints

A model may track the state of objects or processes. Belonging to a valid enum alone does not ensure a state is valid given transition history.

Order status example:

```text
DRAFT -> PENDING_PAYMENT -> PAID -> SHIPPED -> DELIVERED
   \                       \
    -> CANCELLED            -> CANCELLED
```

An order in `DRAFT` may transition to `PENDING_PAYMENT`; it should not jump straight to `DELIVERED`. Validators can check current states as well as modeled events/transitions.

Distinguish between:

- **State validity:** does the state belong to the valid state set?
- **Transition validity:** is moving from the previous state to the next state permitted?
- **Historical validity:** could the recorded event sequence yield the current state under the rules?

If the DSL models only desired target states, check state validity and current invariants. If the DSL models workflows or event histories, check transitions and event ordering as well.

## 11. Type and value-range constraints

Type checking confirms expressions have matching types; model validation can enforce value ranges and context-dependent rules.

Examples:

- `replicas` is an `Integer` in `[1, 100]`.
- `port` is an `Integer` in `[1, 65535]`.
- `timeout` is a `Duration` greater than 0.
- `percentage` is a `Decimal` in `[0, 100]`.
- `currency` belongs to the supported currency codes.

Simple bounds can be declared in a schema:

```text
field replicas: Integer {
    minimum = 1
    maximum = 100
}
```

However, bounds may depend on environment. For instance, `development` allows at most 5 replicas while `production` allows 50. The validator then needs an environment context or policy, and validation results should note which environment was checked.

## 12. Schema-based validation vs. custom rules

A DSL can use schemas to express structure and basic constraints:

- Required or optional fields.
- Data types.
- List cardinality.
- Default values.
- Numeric or string bounds.
- Enums and allowed value sets.
- Simple cross-field relationships.

Schema validators work well for repetitive declarative rules. However, complex rules—such as acyclic graphs, valid state transitions, or multi-object conditions—typically require specialized validators.

A common architecture separates:

1. Schema validation for structure and basic properties.
2. Reference validation for relationships and identifiers.
3. Domain validators for business invariants.
4. Environment validators for environment-dependent conditions.

This separation clarifies which validator runs in which stage and what inputs it needs.

## 13. Designing validators and validation results

A validator should take clear inputs and produce structured results. Rather than returning a single boolean, systems usually need a list of diagnostics explaining every detected issue.

Simplified Java example:

```java
record Diagnostic(
    String code,
    Severity severity,
    String message,
    SourceSpan span
) {}

enum Severity {
    ERROR,
    WARNING,
    INFO
}

interface ModelValidator<T> {
    List<Diagnostic> validate(T model, ValidationContext context);
}
```

A validator checking replica counts:

```java
final class ReplicaValidator implements ModelValidator<Service> {
    @Override
    public List<Diagnostic> validate(
            Service service,
            ValidationContext context) {
        if (service.replicas() < 1) {
            return List.of(new Diagnostic(
                "MODEL-REPLICAS-POSITIVE",
                Severity.ERROR,
                "replicas must be at least 1",
                service.replicasSpan()
            ));
        }
        return List.of();
    }
}
```

`Service`, `ValidationContext`, and `SourceSpan` are illustrative types. In practice, validators should avoid mutating the model during validation; outputs should describe issues rather than silently altering data.

### 13.1. Boolean or diagnostic list?

An `isValid(model)` helper is useful when callers only need a gate decision. Yet in tooling for DSL authors, returning `false` alone gives no guidance on how to fix errors. Richer results can include:

- Overall validity status.
- Lists of errors, warnings, and info notes.
- Source locations and related model objects.
- Violated rule codes.
- Expected values or fix suggestions.

Overall validity can be derived from diagnostics: a model is invalid if at least one `ERROR`-level diagnostic exists. Warnings do not necessarily block execution depending on application policy.

### 13.2. Validation context

Some validators require external information such as DSL version, deployment profile, platform capabilities, or organizational policies. Pass these through an immutable `ValidationContext` rather than reading global variables or calling external services arbitrarily inside validators.

The context should record the origin and version of dependent data. If policies change, cached validation outcomes may become stale.

## 14. Ordering validation steps

Validation order directly impacts diagnostic quality. For instance, if a validator inspects attributes of an unresolved target reference, it risks emitting unhelpful secondary errors.

A typical sequence:

1. Validate model structure and required fields.
2. Validate data types and local value ranges.
3. Resolve and validate references.
4. Check uniqueness and cardinality within appropriate scopes.
5. Check cross-object relationships and graphs.
6. Check whole-model invariants.
7. Run environment-dependent checks if context is available.
8. Aggregate diagnostics and decide whether to proceed.

Not every project needs this exact sequence. Some resolve names before type checking; some run schema validation immediately after parsing. What matters is that validators declare dependencies and avoid cascading errors when underlying data is already broken.

## 15. Full validation vs. incremental validation

### 15.1. Full validation

Full validation traverses the entire model and evaluates all required rules. It is straightforward and works well for CLIs, builds, configuration saves, or moderately sized models.

Its advantages are reproducible results and minimal cache-dependency management. Its drawback is latency on huge models or tiny single-field edits.

### 15.2. Incremental validation

Incremental validation re-runs only validators impacted by an edit. For instance, changing `replicas` may require re-running service-level validators and total-resource budget checks without re-validating the dependency graph if relationships stayed unchanged.

To achieve this, the system must track:

- Which fields or objects each validator depends on.
- Which relationships are affected when a declaration changes.
- Whether prior outcomes remain valid for the current revision.
- Whether objects referencing a modified object must be re-validated.

Incremental validation improves IDE responsiveness at the cost of dependency-tracking and cache-invalidation complexity. Missing dependencies can silently skip errors. For small DSLs, starting with full validation is usually best.

## 16. Validation vs. modifying the model

Validation should be observable and predictable. An ideal validator only reads the model and returns diagnostics. Mutating the model inside validation can subvert user intent or cause subsequent runs to yield different results.

Distinguish clearly among:

- **Validation:** detecting and reporting problems.
- **Normalization:** converting the model into a semantically equivalent canonical form, such as sorting attributes or materializing defaults.
- **Repair:** suggesting or applying edits to make an invalid model valid.

Quick fixes can be offered, provided they appear as separate previewable and confirmable operations. For instance, if `timeout` is missing, the IDE can suggest `timeout = 30s` from the published default. Users see what is added and choose to accept or reject it.

If automatic normalization runs, specify whether it happens before or after validation. A default may render a model valid post-normalization; diagnostics should make clear that the value was inferred rather than written in source.

## 17. Diagnosing model errors

Helpful diagnostics identify the violated rule, affected objects, and actionable remediation.

Insufficient message:

```text
Invalid model
```

Better message:

```text
workflow.dsl:12:9: error MODEL-UNKNOWN-DEPENDENCY
Task "publish" depends on task "package", but no task named "package" exists in workflow "release".
```

A diagnostic may include:

- Stable rule code.
- Severity: error, warning, or info.
- Message describing the violated condition.
- Source span of the relevant field or link.
- Model object or internal ID.
- Related locations if multiple objects participate.
- Fix suggestions or rule documentation.

Global errors such as dependency cycles lack a single unique location. Point to participating edges or tasks via multiple related locations so users can trace the faulty relationship.

## 18. Distinguishing errors, warnings, and info

Not every rule violation must block execution. A system can classify:

- **Error:** the model cannot execute or lacks semantic soundness.
- **Warning:** the model can run, yet carries risk, non-recommended settings, or low compatibility.
- **Info:** useful context such as applied defaults or upcoming deprecations.

For example, an unnamed service is an error; a service using an old image tag may be a warning; an omitted `timeout` receiving its default may be info.

Severity can depend on policy. A warning about an unsigned image may become an error in production. If severity varies by profile, diagnostics must record the active profile so results stay explainable and reproducible.

## 19. Validating models against external data and environments

Some conditions cannot be verified from a static model alone:

- Is a domain name or endpoint reachable?
- Does the account hold deployment permissions?
- Does the database contain the required schema?
- Do resources have sufficient capacity?
- Does the secret exist in the vault?
- Does the runtime version support declared features?

Preflight validation can run before deployment. However, environment checks depend on live state that can shift between check time and execution time. Consequently, the runtime must still handle failures and enforce permissions at execution time.

Distinguish clearly:

- **Static model validation:** uses only the model and known schemas/policies.
- **Environment validation:** uses supplied or queried environment metadata.
- **Runtime enforcement:** checks conditions right when executing actions.

Never let static validators make arbitrary network calls or resource queries, as that makes validation nondeterministic, slow, and hard to test.

## 20. Determinism and reproducibility

Identical models, rule versions, and validation contexts should produce identical validation outputs. If a validator depends on wall-clock time, unstable map iteration order, or unversioned external data, diagnostics can fluctuate across runs.

To ensure determinism:

- Sort diagnostics by source location and rule code.
- Never rely on unspecified collection iteration orders.
- Record schema, DSL, and policy versions.
- Pass required environment values explicitly via `ValidationContext`.
- Separate pure checks from external queries.
- Key caches by revision and all influencing dependencies.

Determinism is crucial for reproducible builds, CI, and configuration audits. Users must be able to see why a model was accepted or rejected.

## 21. Security validation and trust boundaries

A DSL model may specify filenames, URLs, plugins, scripts, cloud resources, or secret references. Never assume a structurally valid model is safe to execute.

Security checks may include:

- Allowing only allowlisted plugin or extension kinds.
- Confining file paths within permitted directories.
- Rejecting unsupported URLs or schemes.
- Checking resource permissions against runtime identity.
- Never logging raw secret values in diagnostics or logs.
- Bounding model size, object counts, and nesting depth.
- Confirming references never cross tenant or project boundaries.

Place checks in the right layer. Some can be verified statically on the model; live access control still demands runtime enforcement. Validation does not replace sandboxing or authorization.

## 22. Comprehensive example: validating a workflow

Consider the DSL:

```text
workflow "release" {
    task "compile" {
        retries = 2
    }
    task "test" {
        depends_on = ["compile"]
    }
    task "publish" {
        depends_on = ["test", "package"]
    }
    task "package" {
        depends_on = ["publish"]
    }
}
```

After parsing and name resolution, the model contains four tasks. The references `compile`, `test`, `package`, and `publish` all resolve because those names exist. However, whole-model validation detects a cycle between `publish` and `package`:

```mermaid
flowchart LR
    A[compile] --> B[test]
    B --> C[publish]
    C --> D[package]
    D --> C
```

A validator suite can run:

1. Check `retries` is a non-negative integer.
2. Check each task has a unique name within the workflow.
3. Check every dependency points to an existing task.
4. Build the dependency graph.
5. Run cycle detection.
6. Emit errors attached to the tasks or edges forming the cycle.

The model is invalid because no execution order satisfies all dependencies. The runtime must refuse to run this workflow until the user breaks the cycle.

## 23. Organizing multiple validators

In large DSLs, validators can be grouped by object kind or rule category:

```mermaid
flowchart TD
    A[Validated domain model] --> B[Local validators]
    A --> C[Reference validators]
    A --> D[Graph validators]
    A --> E[Policy validators]
    B --> F[Diagnostic collector]
    C --> F
    D --> F
    E --> F
    F --> G[Validation result]
```

Each validator should hold narrow responsibilities and declare its required inputs. A registry can register validators by model type or phase. The diagnostic collector aggregates outputs, deduplicates per defined rules, and sorts by source location.

If validators run in parallel, ensure they never mutate shared models and collect results in deterministic order. Any validator relying on another's results must run in a later phase or declare explicit dependencies.

## 24. Testing validation rules

Model validation tests must cover valid cases, violations, and interactions between rules.

### 24.1. Unit tests

Every validator should have cases satisfying and violating its rule. For example, `ReplicaValidator` tests `replicas = 1`, `replicas = 100`, and `replicas = 0` when bounds are 1 to 100.

### 24.2. Integration tests

Use complete DSL documents to verify that parsing, name resolution, type checking, and model validation work together properly. Verify diagnostics carry exact source spans and avoid cascading errors when references fail to resolve.

### 24.3. Graph tests

For dependency graphs, test:

- Empty or single-vertex graphs.
- Acyclic dependency chains.
- Multiple independent tasks.
- Cycles of two or more vertices.
- Self-dependencies.
- References to non-existent tasks.

### 24.4. Property-based tests

Generate random bounded models and verify the validator never hangs, never mutates the input model, and always returns structured results. For graph validators, generate random DAGs and inject cycle-closing edges to verify detection.

### 24.5. Reproducibility tests

Run the same model and context repeatedly to confirm identical diagnostics and stable ordering. When outcomes depend on policies or schema versions, test that changes reflect accurately.

## 25. Process for building model validation

Implementation can follow this sequence:

1. **Define the domain model:** list objects, attributes, relationships, and identifiers.
2. **Gather rules:** classify attribute, cross-field, reference, graph, state, and environment rules.
3. **Assign rules to layers:** parsing, name resolution, type checking, model validation, or runtime enforcement.
4. **Design small validators:** each with explicit inputs, dependencies, and outputs.
5. **Create `ValidationContext`:** supply schemas, policies, profiles, and versions.
6. **Define diagnostics:** error codes, severities, messages, source spans, and related locations.
7. **Determine execution order:** ensure validators never depend on unverified data.
8. **Choose full vs. incremental:** start with full validation unless clear latency demands dictate otherwise.
9. **Gate execution on valid models:** allow models across the execution boundary only when mandatory checks pass.
10. **Test and monitor:** test individual rules, full pipeline, performance, and reproducibility.

## 26. Design principles

- **Validate at the right layer:** grammar, types, references, and domain invariants carry distinct responsibilities.
- **Protect invariants in the model:** never rely solely on one parser or UI input path.
- **Keep validators modular:** small, named rules testable in isolation.
- **Never mutate silently:** validation reports issues; normalization and repair are separate actions.
- **Aggregate diagnostics:** let users fix multiple issues in one pass.
- **Preserve provenance:** link model errors back to DSL source spans and participating objects.
- **Manage dependencies:** run reference and global checks after underlying data is ready.
- **Separate static from runtime:** environment and permission conditions must run at the proper time.
- **Ensure determinism:** identical model, policy, and context yield identical output.
- **Execute only valid models:** partial ASTs or models with errors must never be treated as validated configurations.

Model validation is the step ensuring a DSL is not only syntactically well-formed, but describes a meaningful structure compliant with domain rules. By validating attributes, relationships, references, graphs, states, and policies across levels, organizing independent validators, anchoring diagnostics to source locations, and separating static checks from runtime conditions, a system catches errors early and passes only valid models downstream to execution or code generation.
