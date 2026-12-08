# Multi-File Checking

In a DSL (*Domain-Specific Language*), a program can be split across multiple files to organize modules, reuse definitions, and manage parts of a large system. One file may declare data types, while another defines resources, rules, or workflows using those types. Therefore, analyzing a single file in isolation is often insufficient to determine whether a program is valid.

**Multi-file checking** (*multi-file semantic analysis*) is the process of semantic analysis that accounts for declarations, references, and dependencies across multiple files within the same project or workspace. Tooling must know which file belongs to which module, where symbols are declared, which files depend on which, which members are accessible, and which files are impacted when one file changes.

For example, a service deployment DSL project might contain three files:

```text
project/
├── models.dsl
├── database.dsl
└── service.dsl
```

`models.dsl` declares the `Customer` type; `database.dsl` defines a storage resource using that type; `service.dsl` declares a service and references the database resource. Each file may be syntactically valid on its own, yet the project remains semantically invalid if `service.dsl` references a non-existent resource or uses an incompatible type.

Multi-file checking detects issues that emerge only when definitions are combined, while providing the project-wide understanding needed by IDEs, compilers, and deployment tools.

## 1. Why is multi-file checking needed?

A single file represents only one part of a program. When a DSL supports modules, imports, cross-references, or shared schemas, tooling must aggregate information across multiple sources.

Issues typically detectable only at the multi-file level include:

- A name is referenced, yet declared only in another file without being imported.
- Two files declare duplicate names within the same namespace.
- A type is misused in another file.
- A module depends on a non-existent or undeclared module.
- Two modules form a forbidden dependency cycle.
- A member declared internal is accessed from an outside module.
- A schema change invalidates consuming files.
- Incompatible dependency versions.

Example:

```text
# models.dsl
namespace acme.crm {
    model Customer {
        id: String
        name: String
    }
}
```

```text
# service.dsl
namespace acme.api {
    model Registration {
        customer: acme.crm.Customer
    }
}
```

To check the type of the `customer` attribute, the analyzer must know that `acme.crm.Customer` is defined in `models.dsl` and is accessible from `service.dsl`.

## 2. Distinguishing single-file and multi-file checking

Single-file checking focuses on the contents of one file. Multi-file checking requires additional information about the project, modules, and cross-source relationships.

| Check aspect | Single-file | Multi-file |
|---|---|---|
| Syntax | Checks grammar of the current file | Checks syntax of each file in the source set |
| Local declarations | Detects duplicate declarations within file scope | Detects conflicts across files in the same namespace or module |
| Name references | May resolve only local names and known imports | Resolves references to symbols in other files or modules |
| Data types | Checks types within locally available scope | Checks type compatibility across cross-file definitions |
| Dependencies | Little or no project graph information | Builds and validates the dependency graph |
| Visibility | Checks current scope | Enforces access permissions across module boundaries |
| Source edits | Re-analyzes current file | Determines dependent files needing re-analysis |
| Diagnostics | Attached to the checked file | May point across multiple related files |

Multi-file checking does not replace per-file lexing and parsing. Typically, tooling still lexes and parses each file individually first, then combines the results to perform project-level semantic analysis.

## 3. Organizational units: file, module, package, and project

To analyze multiple files accurately, a DSL must clearly define its source organization units.

### 3.1. Source file

A source file is the textual storage unit. Each file should have a stable identifier, such as a URI or normalized path, so diagnostics can pinpoint exact locations.

A file may contain one or more namespaces, modules, or declarations depending on DSL rules. Never assume a one-to-one mapping between a file and a module unless the language explicitly mandates it.

### 3.2. Module

A module is the logical organizational unit and usually the unit of dependency. A module can expose public APIs, hide internal details, and declare dependencies on other modules.

Example:

```text
module crm {
    public model Customer { }
    internal model CustomerIndex { }
}
```

The `crm` module may span multiple files. If the DSL allows splitting a module across files, the analyzer must merge declarations belonging to the same module before validating cross-file references.

### 3.3. Package and namespace

Namespaces create naming scopes for symbols. Packages may serve as groupings of code or libraries. Relationships among packages, modules, and namespaces vary by DSL, so the specification must define how files map to each scope.

### 3.4. Project or workspace

A project or workspace is the set of modules, configuration files, dependencies, and resources treated by tooling as a single analysis unit. Multi-file checking typically needs a project context to determine which sources belong to the same program.

## 4. Multi-file semantic analysis pipeline

A general pipeline may include the following steps:

```text
Project configuration
        |
        v
Discover source files
        |
        v
Lex and parse each file
        |
        v
Collect declarations
        |
        v
Build module and dependency graph
        |
        v
Create project-wide symbol index
        |
        v
Resolve imports and references
        |
        v
Check types, visibility and domain rules
        |
        v
Publish diagnostics and semantic results
```

Steps can be organized differently depending on the compiler, but separating responsibilities prevents resolving references while the symbol index is still incomplete.

### 4.1. Source file discovery

Tooling identifies the project's file set from configuration, source directories, module lists, or include rules. It must specify:

- Which directories count as source roots.
- Which DSL file extensions are supported.
- Whether generated files are included in analysis.
- How excluded or out-of-workspace files are handled.
- Whether imports can reference files outside the project.

Avoid scanning the entire filesystem arbitrarily. The source set must have well-defined boundaries and deterministic rules so analysis results are reproducible.

### 4.2. Per-file parsing

The lexer and parser process each file, producing tokens, an AST, and syntax diagnostics. The AST should preserve source spans and file identifiers so downstream stages can trace back to the source.

A file with syntax errors may still yield a partial AST if the parser supports recovery. The analyzer must know which portions are reliable to avoid emitting cascading errors.

### 4.3. Declaration collection

After parsing, tooling traverses ASTs to collect symbols such as models, functions, resources, rules, workflows, and constants. Each symbol must be tagged with its module, namespace, visibility, symbol kind, and declaration location.

### 4.4. Building the project-wide index

Collected symbols are inserted into a shared symbol index or symbol table. This index enables looking up symbols from any file without re-reading every AST repeatedly.

### 4.5. Reference resolution and semantic checking

Once the index holds all required declarations, the analyzer processes imports, qualified names, type references, function calls, and domain constraints. Afterward, tooling aggregates diagnostics and semantic outputs.

## 5. Collecting symbols across multiple files

A **symbol** is the internal representation of a referencable declaration. For instance, `model Customer` creates a symbol with a name, kind, scope, and source location.

Illustrative symbol structure:

```text
Symbol {
    id: SymbolId
    name: "Customer"
    qualifiedName: "acme.crm.Customer"
    kind: Model
    module: "crm"
    visibility: Public
    source: "src/crm/models.dsl"
    declarationSpan: [120, 248)
}
```

These fields are a conceptual model. A real compiler may also store types, generic parameters, documentation, modifiers, versions, and inheritance relationships.

### 5.1. Why two passes are needed

If the analyzer resolves names immediately while reading the first file, it may encounter references to symbols declared in files not yet read. That leads to results dependent on file traversal order.

A common strategy is:

1. **Declaration pass:** read file ASTs and collect declarations into the index.
2. **Reference pass:** once the index holds all declarations, resolve references and run semantic checks.

For example, `service.dsl` might be parsed before `models.dsl`, yet `service.dsl` still resolves `Customer` once the declaration pass completes.

### 5.2. Duplicate declarations

Two files might accidentally declare the same symbol in one namespace:

```text
# customer-a.dsl
namespace acme.crm {
    model Customer { id: String }
}
```

```text
# customer-b.dsl
namespace acme.crm {
    model Customer { name: String }
}
```

If the DSL does not support partial declarations or extensions, this is a duplicate declaration error. Diagnostics should point to both the current declaration and the previous declaration.

### 5.3. Partial declarations

Some DSLs allow splitting a definition across multiple parts using keywords such as `partial` or `extend`:

```text
# customer-core.dsl
partial model Customer {
    id: String
}
```

```text
# customer-contact.dsl
partial model Customer {
    email: String
}
```

If supported, the analyzer must merge parts according to explicit rules and detect conflicts between members. Never assume every duplicate-named declaration is valid merely because it appears in a different file.

## 6. Imports and dependency graphs

Imports express that a file or module relies on definitions from elsewhere. Imports form a **dependency graph**.

Example:

```text
# service.dsl
import acme.crm.Customer
import acme.storage.Database
```

`service.dsl` depends on the CRM and storage modules. If `Database` in turn depends on the `config` module, the graph gains the corresponding edge.

### 6.1. Directed graphs

Each module can be represented as a vertex and each dependency as a directed edge:

```text
service ---> crm
    |
    +------> storage ---> config
```

Edge direction can be defined as "consuming module points to depended-on module". What matters is picking one convention and applying it consistently across algorithms, error messages, and documentation.

### 6.2. Validating dependencies

For every import or dependency, the analyzer must verify:

- Does the target module exist?
- Is the module name written with the right namespace?
- Is the dependency declared in the project configuration?
- Does the module version satisfy constraints?
- Is the imported symbol exported?
- Is the target module excluded or incompatible with the current target?

A module existing on disk outside the allowed dependency graph is not necessarily importable. Usage rights must obey project rules, not merely file discoverability.

### 6.3. Direct vs. transitive dependencies

If `A` depends on `B` and `B` depends on `C`, then `A` has a transitive dependency on `C`. A DSL may require declaring a direct dependency before referencing `C`'s symbols, or it may permit transitive usage.

This rule affects stability: if `A` compiles only because `B` happens to pull in `C`, changing `B`'s dependencies can break `A`. Many systems require explicitly declaring every module directly used by the source.

## 7. Detecting dependency cycles

A dependency cycle occurs when a module depends directly or indirectly on itself.

Example:

```text
module A imports B
module B imports C
module C imports A
```

The graph contains the cycle `A -> B -> C -> A`.

### 7.1. Why cycles can be problematic

Cycles complicate determining initialization, compilation, or module load orders. If modules require each other's symbols during initialization, the compiler may not know which definition must complete first.

Not every DSL bans every kind of cycle. Some systems support mutual type references or modules with forward declarations. Even then, explicit rules are needed specifying what may be forward-referenced and what must be initialized later.

### 7.2. Detection via DFS

A standard approach traverses the graph with DFS using three states:

- `UNVISITED`: not yet visited.
- `VISITING`: currently on the active traversal path.
- `VISITED`: completely processed.

Encountering a vertex in the `VISITING` state means a back edge to a node on the current path was found—indicating a cycle.

Pseudocode:

```text
visit(module):
    if state[module] == VISITING:
        reportCycle(currentPath + module)
        return

    if state[module] == VISITED:
        return

    state[module] = VISITING
    currentPath.push(module)

    for dependency in dependencies[module]:
        visit(dependency)

    currentPath.pop()
    state[module] = VISITED
```

This is illustrative pseudocode. A real implementation must avoid reporting the same cycle repeatedly and handle modules that fail to load.

### 7.3. Topological sorting

If the graph is acyclic, a **topological order** can be computed to process dependencies before dependent modules.

Example:

```text
config -> storage -> service
```

Under the "dependent points to dependency" edge convention, the proper processing order is `config`, then `storage`, then `service`. If the reverse edge convention is used, reverse the resulting order accordingly.

## 8. Cross-file name resolution

Once symbols are collected and imports validated, the analyzer can resolve references in the AST.

Example:

```text
# models.dsl
namespace acme.crm {
    public model Customer { id: String }
}
```

```text
# service.dsl
namespace acme.api {
    import acme.crm.Customer

    model Registration {
        customer: Customer
    }
}
```

The analyzer resolves `Customer` in the context of `service.dsl`, finds the imported symbol, and binds the reference to the declaration in `models.dsl`.

### 8.1. Simple names

A simple name such as `Customer` can be looked up in local scope, current namespace, explicit imports, or other scopes in the precedence order specified by the DSL.

### 8.2. Qualified names

A qualified name such as `acme.crm.Customer` reduces reliance on imports and explicitly names the containing namespace. The analyzer must still verify that the module exists and the symbol is accessible.

### 8.3. Ambiguous names

If two modules both export `Customer` and both are imported without aliases, the simple name becomes ambiguous. The analyzer should list the candidates and ask the user to use an alias or qualified name.

### 8.4. Unresolved references

If no symbol is found, diagnostics should point to the reference site and may suggest:

- Checking spelling.
- Adding an import.
- Declaring a dependency.
- Using a qualified name.
- Checking visibility or module version.

Avoid emitting a generic "unknown symbol" error when the analyzer has enough information to distinguish a non-existent symbol from an existing but inaccessible symbol.

## 9. Checking visibility across file and module boundaries

Visibility determines where a declaration can be used. Common levels include `public`, `internal`, `protected`, or `private`, though exact semantics depend on the DSL.

Example:

```text
# crm.dsl
module crm {
    public model Customer { }
    internal model CustomerIndex { }
}
```

```text
# api.dsl
module api {
    import crm.Customer
    import crm.CustomerIndex
}
```

`Customer` is accessible if module `crm` exports it. `CustomerIndex` is inaccessible from module `api` if `internal` restricts the symbol to module `crm`.

### 9.1. File-private vs. module-private

A DSL must distinguish file-scoped privacy from module-wide visibility. If `private` means current file only, another file in the same module cannot access it. If `internal` means module-wide, files in the same module may use it.

### 9.2. Explicit exports

A module may require explicit export declarations:

```text
module crm {
    export Customer
}
```

Explicit exports create a controlled public API. The analyzer must verify that exported symbols actually exist and obey visibility rules.

### 9.3. Checking permissions on both sides

To allow a cross-module reference, both conditions are typically needed:

- The current project/module declares a dependency on the target module.
- The target symbol is exported or has permissive visibility.

Satisfying only one condition is insufficient.

## 10. Cross-file type checking

When one file uses a type defined in another file, the analyzer must inspect that type and apply compatibility rules.

Example:

```text
# types.dsl
namespace acme.shared {
    type CustomerId = String
}
```

```text
# service.dsl
namespace acme.api {
    import acme.shared.CustomerId

    model Registration {
        customerId: CustomerId
    }
}
```

The analyzer must determine whether `CustomerId` is a transparent alias for `String` or a distinct nominal type, then validate values assigned or passed to the attribute.

### 10.1. Checking type compatibility

Suppose a function is declared in another module:

```text
# billing.dsl
public function charge(amount: Money): Receipt
```

Calling file:

```text
# checkout.dsl
receipt = billing.charge(order.total)
```

The analyzer must verify:

- Does `billing.charge` exist and is it exported?
- Is `order.total`'s type compatible with `Money`?
- Do arguments match in count and order?
- Is the return type `Receipt` used validly?

### 10.2. Type aliases vs. nominal types

If two files define:

```text
type CustomerId = String
type OrderId = String
```

the DSL might treat both as equivalent to `String` or as two distinct nominal types. With nominal types, `OrderId` cannot be passed where `CustomerId` is expected merely because both share the same underlying type.

This rule must apply uniformly across the entire project so one module does not type-check differently from another.

### 10.3. Generics and type constraints

If a module exposes a generic type:

```text
public model Repository<T> {
    get(id: Identifier): T
}
```

consuming modules must check type arguments and constraints. If `Repository<T>` requires `T` to be `Persistable`, a type passed from another file must satisfy that bound as well.

## 11. Cross-file inheritance and interface checking

Inheritance and interface implementation relationships can span file and module boundaries.

Example:

```text
# contracts.dsl
public interface Serializable {
    serialize(): String
}
```

```text
# models.dsl
import acme.contracts.Serializable

public model Customer implements Serializable {
    serialize(): String = ...
}
```

The analyzer must verify:

- The interface exists and is accessible.
- The model implements all required operations.
- Operation signatures are compatible.
- Return and parameter types satisfy the contract.
- No forbidden inheritance cycles exist.
- Substitution invariants and rules are preserved.

If the interface changes, implementing models in other files may need to be re-analyzed.

## 12. Cross-file domain constraint checking

DSLs often express business rules that do not fit inside a single file. For instance, a workflow may reference schemas, resources, and policies declared across separate modules.

```text
# schema.dsl
model Order {
    customerId: CustomerId
    total: Money
}
```

```text
# policy.dsl
rule positiveOrderTotal(order: Order) {
    order.total > 0
}
```

```text
# workflow.dsl
workflow submitOrder(order: Order) {
    validate positiveOrderTotal(order)
    persist order
}
```

The semantic analyzer must check symbols, types, and relationships across all components. If `Order.total` changes type or a policy alters its signature, the workflow may no longer be valid.

### 12.1. Cross-reference constraints

Rules may require:

- Every referenced resource must exist.
- Every invoked workflow must be exported.
- Column names in queries must exist in the schema.
- Relationships between two models must have compatible key types.
- Invoked rules must receive the expected input types.

### 12.2. Global rules

Some checks can run only after collecting the entire project—for example, ensuring resource names are unique in a global namespace or all public endpoints have distinct identifiers.

These rules must declare their scope: file, module, project, workspace, or deployment environment. The broader the scope, the more carefully tooling must manage source sets and caches.

## 13. Dependency versions and compatibility

A project may depend on multiple modules or packages at different versions.

Example:

```text
dependencies {
    acme.crm = "2.1"
    acme.billing = "1.4"
}
```

The analyzer or dependency resolver must determine the concrete version of each module, then analyze symbols against the exact API of that selected version.

### 13.1. Missing dependencies

If a requested module is absent from the registry or valid cache, tooling must report an error at the dependency declaration while avoiding flooding the user with "unknown symbol" errors for every reference relying on that module.

### 13.2. Version conflicts

If two modules demand incompatible versions of the same dependency, the resolver must apply version-constraint policies or report a conflict.

### 13.3. API compatibility

A newer dependency version might keep the same module name while removing or changing the type of a symbol. The analyzer must use metadata from the resolved version rather than relying solely on the module name.

### 13.4. Reproducible analysis

To keep analysis results reproducible, projects should lock or explicitly record resolved dependency versions. Automatically pulling "latest" on every run can cause the same source to yield different results over time.

## 14. Multi-file diagnostics

Cross-file errors often require context from multiple locations. A diagnostic can carry a primary location at the invalid reference and related information at the related declaration or definition.

Example of a duplicate declaration:

```text
# a.dsl
namespace acme.crm {
    model Customer { }
}
```

```text
# b.dsl
namespace acme.crm {
    model Customer { }
}
```

Diagnostic output:

```text
b.dsl:2:11: error DSL-NAME-0012: duplicate model 'Customer'
Related location: a.dsl:2:11: previous declaration is here
```

### 14.1. Primary and related locations

The primary location is typically where the user should take action, while related locations explain the origin or cause. For undeclared reference errors, the primary location is the usage site. For duplicate declarations, the primary location is usually the new declaration and the related location points to the earlier one.

### 14.2. Diagnostics for missing dependencies

If `service.dsl` imports `crm` and the module fails to resolve, tooling should report the error at the import or dependency declaration. Downstream references to `crm.Customer` can be marked as depending on an unresolved dependency without emitting repetitive diagnostics on every node unless they provide new information.

### 14.3. Stable diagnostics in IDEs

When multiple files are analyzed concurrently, the IDE must tie diagnostics to the corresponding document URI and version. If a file changes mid-analysis, stale results must never be applied to the newer content.

## 15. Incremental multi-file analysis

In large projects, re-analyzing every file after every edit can be slow. **Incremental analysis** updates only the parts affected by a change.

For instance, editing a local expression inside `service.dsl` may require re-analyzing only that file. Changing the signature of a public function in `billing.dsl` may require re-checking all files calling that function.

### 15.1. File-level and symbol-level dependency graphs

A module-level graph can be too coarse to pinpoint what needs re-analysis. Tooling can also track file-level or symbol-level dependencies:

```text
checkout.dsl -> billing.charge
report.dsl   -> billing.Receipt
admin.dsl    -> crm.Customer
```

If only `billing.charge` changes, the analyzer can prioritize `checkout.dsl` and callers of that signature instead of re-analyzing every file in the project.

### 15.2. Invalidation

When a symbol changes, tooling must determine which caches or results are stale. Edits causing invalidation include:

- Adding or deleting a declaration.
- Renaming a symbol or namespace.
- Changing a type or signature.
- Changing visibility or exports.
- Changing inheritance or interfaces.
- Changing imports or dependency versions.
- Changing domain rules consumed by another module.

### 15.3. Distinguishing body edits from symbol interface edits

A change inside a private function body may not impact other modules if its public signature and contract remain unchanged. Conversely, changing a public function's return type can impact every caller.

The compiler can use API fingerprints or semantic hashes to detect changes affecting consumers, narrowing the scope of re-analysis.

### 15.4. Consistent analysis results

In an IDE, multiple files can change nearly simultaneously. The analyzer must avoid combining a new-version AST from one file with a stale symbol index from another if doing so produces inconsistent results.

One strategy assigns a version or snapshot ID to each project analysis pass, publishing results only when all components belong to the same snapshot or after verifying dependent inputs remain valid.

## 16. Caching and performance

Multi-file analysis generally requires caching to avoid redundant parsing and checking.

### 16.1. AST cache

If file contents and grammar version are unchanged, the AST can be reused. The cache key should account for encoding, parser configuration, and any options affecting output.

### 16.2. Symbol index cache

The symbol index can be cached per module or project. When a declaration changes, only the affected index entries need updating if incremental updates are supported.

### 16.3. Dependency resolution cache

Module and version resolution results can be cached, but must be invalidated when project configuration, lockfiles, or registries change.

### 16.4. Semantic result cache

Type-checking and constraint results can be reused if inputs and all semantic dependencies remain unchanged. Hashing a single file's contents is insufficient when that file depends on symbols elsewhere.

### 16.5. Avoiding stale caches

Stale caches produce confusing errors: the user fixed a declaration, yet the analyzer still reports the old name or old type. Each cache entry should carry a key capturing all influencing dependencies, with mechanisms to clear or refresh caches when needed.

## 17. Multi-file checking in IDEs and Language Servers

IDEs must analyze projects while users are actively editing. Open files may hold unsaved buffers differing from disk contents.

A Language Server can manage:

- The list of open documents.
- Latest in-memory editor contents.
- Document versions.
- Corresponding ASTs and symbol indexes.
- The dependency graph.
- Per-file diagnostics.

### 17.1. Unsaved files

If `models.dsl` is open with unsaved edits, `service.dsl` should resolve against the latest in-memory buffer if both belong to the same workspace snapshot. Reading stale disk contents causes the IDE to show false errors.

### 17.2. Updating references

When renaming a symbol, the IDE must locate references bound to that exact symbol identity by the semantic analyzer. Pure text search risks modifying unrelated occurrences that happen to share the same spelling.

### 17.3. Go to definition and find references

These features rely on the cross-file symbol index:

- Go to definition jumps from a reference in `service.dsl` to its declaration in `models.dsl`.
- Find references locates every file using a declared symbol.
- Rename updates the declaration and every reference truly bound to that symbol.

### 17.4. Version-tagged diagnostics

Asynchronous analysis results may arrive after the user has made further edits. The server must check document versions before publishing diagnostics so squiggles do not appear at shifted positions.

## 18. Build and CI integration

Multi-file checking is commonly a step in building or validating a project. A CLI tool may offer modes such as:

```text
dsl check-file service.dsl
dsl check-project project.dslproj
dsl build project.dslproj
```

`check-file` may rely on already-resolved dependencies or limited scope. `check-project` checks all modules and cross-file references. `build` proceeds to code or artifact generation only after semantic analysis succeeds.

### 18.1. Local vs. whole-project checking

Tooling can offer a fast mode for checking the open file and a full mode for checking all dependencies. Clearly indicate which mode ran so users do not mistake a valid single file for a valid whole project.

### 18.2. Reproducible builds

CI should use the exact same project configuration and dependency lock as local development. If dependencies resolve differently between local machines and CI, semantic analysis can diverge.

### 18.3. Machine-readable diagnostics

Formats such as JSON or SARIF help CI aggregate errors across files, attach exact locations, and integrate with code review systems. Each diagnostic should preserve file URI, range, code, severity, and related information if available.

## 19. Comprehensive example: checking a multi-module project

Suppose a project has the following layout:

```text
shop/
├── project.dslproj
├── shared/
│   └── types.dsl
├── crm/
│   └── customer.dsl
├── billing/
│   └── invoice.dsl
└── api/
    └── registration.dsl
```

Contents:

```text
# shared/types.dsl
module shared {
    public type CustomerId = String
    public type Money = Decimal
}
```

```text
# crm/customer.dsl
module crm {
    import shared.CustomerId

    public model Customer {
        id: CustomerId
        name: String
    }
}
```

```text
# billing/invoice.dsl
module billing {
    import shared.Money
    import crm.Customer

    public model Invoice {
        customer: Customer
        total: Money
    }
}
```

```text
# api/registration.dsl
module api {
    import crm.Customer
    import billing.Invoice

    workflow register(customer: Customer): Invoice {
        ...
    }
}
```

The analyzer can execute:

1. Read `project.dslproj` to identify the four modules and their dependencies.
2. Parse each file, creating ASTs with source spans.
3. Collect `CustomerId`, `Money`, `Customer`, `Invoice`, and `register` into the symbol index.
4. Build the dependency graph: `crm` depends on `shared`; `billing` depends on `shared` and `crm`; `api` depends on `crm` and `billing`.
5. Verify the graph is acyclic per DSL policy.
6. Resolve each import and check visibility.
7. Type-check `Customer.id`, `Invoice.total`, and workflow parameters.
8. Emit diagnostics on the exact file whenever a symbol is missing or a type is incompatible.

If `shared.Money` is changed from `Decimal` to a distinct nominal type, the analyzer must check whether consumers remain compatible. `billing/invoice.dsl` and any file using `Invoice.total` may need re-validation.

## 20. Common mistakes

**Resolving references immediately while reading each file.** If the file declaring a symbol has not been read yet, outcomes depend on file traversal order. Always run a declaration collection pass before resolving cross-file references.

**Equating files with modules.** A module can span multiple files, or one file can declare multiple namespaces depending on the DSL. Follow the language's actual organizational model.

**Checking name existence without checking visibility.** A symbol may exist yet remain unexported or outside allowed dependencies.

**Missing duplicate declarations across files.** The symbol index must detect conflicts within the proper scope while respecting partial/extension rules if supported.

**Ignoring dependency cycles.** Cycles can make module loading, initialization, or compilation indeterminate. Detect cycles and report the offending path.

**Emitting floods of secondary errors on missing dependencies.** When a module fails to resolve, broken references inside it are often mere consequences. Focus diagnostics on the root cause and minimize noise.

**Caching semantic results solely by single-file content.** Results also depend on external symbols, module versions, and project configuration. Cache keys must capture semantic dependencies.

**Mixing ASTs from mismatched document versions.** IDEs must tie results to snapshots or document versions to avoid combining old and new contents.

**Assuming transitive dependencies are always permitted.** A symbol may originate from an indirect dependency, yet the project may mandate explicit direct dependencies.

## 21. Key takeaways

- Multi-file checking performs semantic analysis within project, module, and dependency context rather than per file alone.
- A typical pipeline covers source discovery, per-file parsing, declaration collection, symbol indexing, reference resolution, and type/domain checks.
- A declaration pass removes dependence on file read order; a reference pass resolves names against the completed index.
- Imports create dependency relationships; analyzers must verify module existence, versions, visibility, and access rights.
- Dependency graphs detect cycles and establish module processing order.
- Cross-file checks cover names, types, inheritance, interfaces, domain constraints, and declaration uniqueness.
- Diagnostics can span multiple files using a primary location and related information.
- Incremental analysis uses dependency graphs and invalidation to re-analyze only impacted portions.
- Caches must incorporate semantic dependencies and module versions, not just a single file's text.
- IDEs and CI rely on consistent workspace snapshots, dependency locks, and document versions.

## 22. Self-check questions

1. Why can a file be syntactically valid while the whole project remains semantically invalid?
2. Distinguish single-file checking from multi-file checking.
3. What are the responsibilities of the declaration pass and the reference pass?
4. What problem does a symbol index solve for the analyzer?
5. What relationships do imports create in a dependency graph?
6. Why must dependency cycles be detected? Outline one detection method using DFS.
7. Distinguish an existing but inaccessible symbol from a non-existent symbol.
8. When a type changes in a shared file, which consuming files may require re-analysis?
9. How should cross-file diagnostics use primary locations and related information?
10. How does incremental analysis use a dependency graph to reduce work?
11. Why must semantic result caches account for module versions and dependent symbols?
12. In the `shop` project example, describe a sound analysis order and the checks needed before building.
