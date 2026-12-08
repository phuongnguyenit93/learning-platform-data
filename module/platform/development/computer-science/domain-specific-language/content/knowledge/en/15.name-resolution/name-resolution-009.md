# Cross-File Name Resolution

A small DSL can be written in a single file. As the domain model grows, users often split declarations of entities, data types, rules, queries, and workflows into multiple files for easier organization and reuse. Then, a name used in one file may be declared in another file. The system must determine precisely which declaration that name refers to. This process is called **cross-file name resolution**.

Cross-file name resolution extends name lookup in a single scope to lookup across modules or compilation units. It must know which files belong to which module, which declarations are exported, which files are allowed to import, which names are visible, and how to handle duplicate names, circular references, or unloaded dependencies.

This is an important part of designing scalable DSLs. If import and resolution rules are unclear, the same name can be interpreted differently depending on file reading order or how tools are invoked. A good system should produce deterministic results, report errors with source locations, and support recompilation when only part of a project changes.

## 1. What Is Cross-File Name Resolution?

Name resolution is the process of binding a name used in a program to its corresponding declaration. For example, when an expression uses `Order`, the system looks up the `Order` type declaration in accessible scopes.

In a single file, finding a name may only require examining local scope, the current module, and known declarations. With multiple files, the system must also consider relationships between source units:

- Which files belong to the same module or package?
- Which files expose declarations externally?
- Which files import specific modules or names?
- Is the referenced name public?
- Are there multiple declarations with the same name across imported modules?
- Can a file reference a declaration in a file that has not yet been parsed?

For example, a project has the structure:

```text
project/
├── model/
│   ├── customer.dsl
│   └── order.dsl
├── rules/
│   └── shipping.dsl
└── main.dsl
```

`order.dsl` may declare `Order`; `shipping.dsl` uses `Order`; `main.dsl` combines rules. When analyzing `shipping.dsl`, the compiler must find `Order` in the module or file it imports, even though the declaration resides in another file.

## 2. Distinguishing Files, Modules, and Compilation Units

Cross-file resolution needs a clear model of how files are grouped and compiled. The following three concepts are related but not necessarily identical.

| Concept | Meaning |
|---|---|
| Source file | A storage unit of DSL text on a filesystem or virtual source |
| Module/package | A unit organizing names, access permissions, and reuse of declarations |
| Compilation unit | The scope that the compiler analyzes and processes as one compilation input; may be one file, one module, or multiple files |

A module can consist of multiple files. Conversely, a single file can contain multiple namespaces or submodules if the DSL permits. The compiler should not assume a filename is the module name unless the specification mandates it.

### 2.1. Files Are Storage, Modules Are Language Boundaries

For example, `customer.dsl` and `order.dsl` can both belong to the `sales` module. Then they can share a namespace or see internal declarations according to the module's policy.

```text
module sales

// customer.dsl
entity Customer {
    id: CustomerId
    name: String
}

// order.dsl
entity Order {
    id: OrderId
    customer: Customer
}
```

If the `sales` module groups both files, `Order` can reference `Customer` according to module-internal rules without needing separate per-declaration imports. This is just one model; other DSLs may require explicit imports between files.

### 2.2. Compilation Units Affect Forward Referencing

If the compiler processes each file independently in sequential order, declarations in unread files may not yet exist in the symbol table. To support forward references, the compiler typically needs to separate declaration collection from checking and processing declaration bodies.

## 3. Declarations, Exports, and Imports

For a name to be usable from another file, the DSL must define how a declaration is made public and how files use it.

### 3.1. Exporting Declarations

Declarations may be internal or public by default. For example:

```text
module sales

export entity Customer {
    id: CustomerId
    name: String
}

entity InternalDraft {
    createdAt: Instant
}
```

In this example, `Customer` is exported and can be referenced by other modules; `InternalDraft` can only be used within the scope allowed by the specification. A DSL may use keywords like `public`, `export`, modifiers, or a manifest file to describe access permissions.

Importantly, export must have clear semantics: does it expose the name, type, schema, or also child components? Does a public entity automatically expose its properties? Can a public function use an internal type in its signature? These rules must be defined.

### 3.2. Importing a Module

A file can import an entire module:

```text
import sales

rule notifyNewCustomer {
    when customer.status == ACTIVE
    then sales.sendWelcomeMessage(customer)
}
```

The syntax above is illustrative only. The DSL needs to determine whether importing a module brings all public names into the current scope or only allows access via the module name.

### 3.3. Importing Specific Names

To avoid bringing too many names into scope, a DSL may allow selective imports:

```text
from sales import Customer, Order
```

Then only the listed names are brought into the local name scope. The compiler must verify that each name exists and is exported.

### 3.4. Import Aliases

Aliases allow renaming a module or declaration when using it:

```text
import sales as s
from sales import Customer as Buyer
```

Aliases are useful when module names are long or when two modules have similar common names. However, alias rules must be consistent and must not lose traceability back to the original name in diagnostics.

### 3.5. Wildcard Imports

Some languages allow importing all public names:

```text
import sales.*
```

This form is concise, yet it can cause name conflicts and obscure file dependencies. If the DSL supports wildcard imports, it should clearly define how duplicate names are handled, lookup order, and how tooling displays the origin of names.

## 4. Namespaces and Qualified Names

Namespaces distinguish declarations that share the same name yet belong to different domains or modules.

For example, two modules might both define `Status`: one for orders and one for payments.

```text
module sales.orders
enum Status { DRAFT, PAID, SHIPPED }

module billing.payments
enum Status { PENDING, SETTLED, FAILED }
```

When both modules are imported, the reference `Status` can become ambiguous. Qualified names solve this by explicitly stating the namespace:

```text
sales.orders.Status
billing.payments.Status
```

### 4.1. Unqualified Name Resolution Rules

For short names like `Status`, the DSL must define a lookup order. A possible policy is:

1. Local scope of the expression or declaration.
2. Enclosing scopes, from nearest to farthest.
3. Declarations in the current module.
4. Explicitly imported names.
5. Default namespace or library published by the DSL.

This order is only an example. A DSL can choose not to allow bare names when multiple sources match, requiring authors to use qualified names.

Results should not depend on the order in which files are loaded or the order of elements in a map. If there are multiple candidates at the same priority level, the compiler should report an ambiguity error.

### 4.2. Shadowing and Name Conflicts

Shadowing occurs when a name in a closer scope hides the same name in an outer scope. For example, a local variable `Order` might shadow an imported `Order` type. The DSL must specify whether shadowing is allowed, and if so, in what order names are resolved.

For module, type, and function names, some DSLs choose separate namespaces to reduce conflicts. For example, `type.Order` and `module.Order` can be distinguished by name kind. If a single shared namespace is used, clear rules for duplicate declarations are required.

## 5. Project-Wide Symbol Table

A **symbol table** is a data structure storing information about declared names and enabling lookup. In a multi-file DSL, the compiler usually needs a multi-level symbol table:

- Local scope of a block or expression.
- Scope of declarations such as entities, rules, or workflows.
- Module scope.
- Public namespace across modules.
- Registry or package index of dependent libraries.

A symbol can store:

| Field | Purpose |
|---|---|
| Original name | Name declared in source |
| Qualified name | Full name with namespace/module |
| Symbol kind | Entity, type, function, rule, constant... |
| Source file | Declaration file location |
| Source span | Line, column, or offset of the declaration |
| Visibility | Private, module, public, or another access level |
| Signature/type | Property type, parameters, return type, or related metadata |
| Owning module | Module containing the declaration |
| Export state | Whether it is permitted to be referenced from other modules |

### 5.1. Separating Name Tables by Module

Example high-level structure:

```text
ProjectSymbolIndex
├── sales
│   ├── Customer -> customer.dsl:3
│   └── Order -> order.dsl:1
├── billing
│   └── Invoice -> invoice.dsl:1
└── shipping
    └── Shipment -> shipment.dsl:1
```

When `shipping` references `sales.Order`, the resolver looks up the `sales` module, checks whether `Order` is exported, and returns the symbol along with its source location.

### 5.2. Duplicate Declarations

If two files in the same module declare the same name where the DSL requires unique names, the compiler must detect the duplicate declaration. The diagnostic should point to both the first declaration location and the duplicate declaration location:

```text
Duplicate declaration: Customer
First declared at model/customer.dsl:4
Declared again at model/customer_extra.dsl:2
```

Do not silently let a later declaration overwrite an earlier one unless the DSL intentionally supports an override mechanism with clear rules.

### 5.3. Unresolved Names

When a name is not found, the error should indicate the requested name, the searched scope, and appropriate suggestions if available. For example:

```text
Unknown type: CustomerAdress
Did you mean: CustomerAddress?
The current module imports: sales, shipping
```

Similar-name suggestions should only assist the user; they must never automatically replace references in the program.

## 6. Cross-File Name Resolution Process

A compiler can use a multi-phase workflow to remain independent of file order.

```text
Input file list / project manifest
                |
                v
   Identify modules and packages
                |
                v
   Read imports and dependencies
                |
                v
    Collect all declarations
                |
                v
      Build symbol index
                |
                v
   Check exports / visibility
                |
                v
 Resolve imports and qualified names
                |
                v
   Resolve references in AST
                |
                v
  Type checking and semantics
```

### 6.1. Phase 1: Determine File Set and Modules

The compiler needs to know which files belong to the project or compilation unit. The file set can come from a manifest, build configuration, source paths, or a compile command accepting multiple inputs.

Do not automatically scan every file in a directory if that is not in the specification. The input file set must be deterministically defined so the same compile command always processes the same scope.

### 6.2. Phase 2: Read Imports and Build Dependency Graph

For each module, the compiler records which modules it depends on. For example:

```text
shipping -> sales
shipping -> inventory
sales -> common
inventory -> common
```

This graph indicates that `shipping` needs public information from `sales` and `inventory`; both in turn depend on `common`.

### 6.3. Phase 3: Collect Declarations Before Resolving Bodies

The compiler reads the top-level declarations of all files and builds the symbol table. This step allows one file to reference names declared in another file, even if the declaring file has not had its body processed first.

For example, `order.dsl` uses `Customer` while `customer.dsl` declares `Customer`. After collecting declarations, the resolver knows the `Customer` symbol exists; type checking can proceed once needed definitions are ready.

### 6.4. Phase 4: Resolve Imports and Visibility

The compiler checks that imported modules exist, imported names are exported, and aliases do not conflict. If a module does not expose a symbol publicly, another module cannot reference it merely by knowing its name.

### 6.5. Phase 5: Resolve References in the AST

Each identifier in the AST is bound to its corresponding symbol. After this step, reference nodes do not merely hold name strings, but can also hold symbol IDs or pointers to definitions.

### 6.6. Phase 6: Type and Semantic Checking

Once names are resolved, the compiler has enough information to check property types, function signatures, relationships between entities, and domain rules. An unresolved name should not have its type guessed from a similar-looking name.

## 7. Forward References and Declarations in Other Files

A **forward reference** is referencing a declaration that appears after the usage site or resides in a file processed later.

For example:

```text
// order.dsl
entity Order {
    customer: Customer
}

// customer.dsl
entity Customer {
    name: String
}
```

If `Order` is parsed before `Customer`, the compiler can still handle it in two passes: collect declaration names and signatures first, then analyze detailed types and declaration bodies.

### 7.1. Declaration Pass and Definition Pass

A common implementation:

1. **Declaration pass:** read names, declaration kinds, visibility, and signatures sufficient to create symbols.
2. **Definition pass:** parse properties, expressions, rule or function bodies, and check references.

For recursive types or cyclic entity relationships, the compiler can create incomplete symbols in the first pass and complete them in the later pass.

### 7.2. Signatures First, Bodies Later

For functions, names, parameters, and return types can be collected before checking function bodies. Thus, two functions can call each other if the DSL permits and signatures are known.

```text
// module a
function calculateA(x: Number): Number {
    return calculateB(x) + 1
}

// module b
function calculateB(x: Number): Number {
    return x * 2
}
```

Mutual calling capability also depends on import and module-cycle rules. Knowing signatures does not automatically mean all circular dependencies are allowed.

## 8. Dependency Graphs and Processing Order

Modules form a dependency graph. Each node is a module or compilation unit; an edge `A -> B` indicates that A depends on B.

### 8.1. Directed Acyclic Graph (DAG)

If the graph has no cycles, the compiler can process in topological order, typically processing depended-upon modules before modules that use them.

For example:

```text
        common
        /    \\
       v      v
     sales  inventory
       \\      /
        v    v
        shipping
```

A valid order is `common`, then `sales` and `inventory`, and finally `shipping`. If two modules do not depend on each other, the order between them can vary without affecting results, provided the compiler introduces no implicit dependence on processing order.

### 8.2. Cycle Detection

Example cycle:

```text
A -> B
B -> C
C -> A
```

The compiler needs to determine whether the cycle is valid. Some DSLs forbid all import cycles to simplify module initialization. Some DSLs allow cycles at the type-declaration level yet forbid cycles during execution or value initialization.

Do not simply report "circular dependency exists". A helpful diagnostic should show the path creating the cycle:

```text
Circular module dependency:
A imports B
B imports C
C imports A
```

### 8.3. Strongly Connected Components

If the DSL permits certain cycles, the compiler can find strongly connected components (SCCs). Each SCC is processed as a tightly coupled dependency group. The compiler can:

- Allow SCCs containing only type or signature declarations.
- Require all signatures in the group to be collected before checking bodies.
- Reject cyclic value initializers.
- Report errors if the cycle contains disallowed declaration kinds.

Rules must be defined according to the DSL's semantics. The SCC algorithm only detects and groups cycles; it does not itself decide which cycles are valid.

## 9. Cross-File Visibility and Access Permissions

Not every declaration should be accessible from every file. A DSL can have multiple visibility levels:

| Access Level | Reference Scope |
|---|---|
| Private/file-local | Only within the declaring file |
| Module/internal | Files belonging to the same module |
| Package | Permitted modules or namespaces in the package |
| Public/exported | Can be imported by other modules under public contract |

For example:

```text
module sales

private function normalizeAddress(value: String): String {
    ...
}

export entity Customer {
    id: CustomerId
    name: String
}
```

Other modules can use `Customer` if properly imported, yet cannot call `normalizeAddress` if that function is private. Hiding internal details allows a module to change implementations without forcing every consumer to update.

### 9.1. Public API and Implementation Details

Exported declarations form the contract a module provides. The compiler should check that public signatures do not depend on private types inaccessible from outside, unless the DSL has an opaque type or type abstraction mechanism permitting it.

### 9.2. Re-Exports

A module can re-export names from another module:

```text
module commerce
import sales.Customer
export Customer
```

Re-exports are useful for creating aggregate APIs, but symbol origin, access permissions, and handling when two modules re-export the same name must be specified.

## 10. Handling Ambiguous Names and Import Conflicts

Suppose a file imports two modules that both export `Status`:

```text
import sales.orders
import billing.payments

let current: Status
```

The compiler cannot pick one name automatically if two candidates have the same priority level. This can be resolved using qualified names:

```text
let orderStatus: sales.orders.Status
let paymentStatus: billing.payments.Status
```

Or import aliases:

```text
import sales.orders as Orders
import billing.payments as Payments

let current: Orders.Status
```

### 10.1. Import Precedence Rules

If the DSL allows bare-name imports, clearly specify:

- Do explicit imports take precedence over wildcard imports?
- Do names in the current module shadow imported names?
- Can an alias collide with a locally declared name?
- How are two wildcard imports containing the same name handled?
- Does re-exporting create an additional candidate or preserve the original identifier?

A safe option is rejecting ambiguous names and requiring authors to use qualified names or aliases. This makes reference origins explicit in code.

### 10.2. Independence from File Reading Order

Resolution results should not change merely because the operating system lists files in a different order or the user passes input lists in a different order. If there are precedence rules, they must be based on scope/import semantics, not on accidental processing order.

## 11. Import Paths and Module Resolution

The compiler needs to determine which module an import points to. A DSL can use logical module names, relative paths, or package identifiers.

For example:

```text
import sales.orders
import "../shared/money.dsl"
import package("company/common", version = "2.1")
```

These forms have different characteristics:

- **Logical module names:** stable with respect to directory layout, require a module resolver or manifest.
- **Relative paths:** easy to understand in small projects but sensitive to file location and directory organization.
- **Versioned packages:** support library reuse, yet require dependency management and version resolution.

### 11.1. Search Paths

If the compiler searches for modules in multiple directories, search path order must be specified. Two directories having the same module name should not result in arbitrary selection. Duplicate modules can produce an error or require explicit precedence configuration.

### 11.2. Canonical Paths and Loading the Same File Multiple Times

A single file may be referenced through multiple relative paths or symlinks. The compiler needs a way to determine source identity to avoid parsing and declaring the same module twice unintentionally.

Canonical paths, module identifiers, or package identities can be used. For remote builds and sandboxed environments, module identity should be independent of personal machine paths if reproducible results are required.

### 11.3. Dependency Versions

When importing external packages, the compiler needs to determine the version used. If two modules require incompatible versions of the same package, the system must have a policy to resolve conflicts, isolate versions, or report errors.

## 12. Recursive Name Resolution and Declaration-Level Circular Dependencies

Not every circular reference is an error. Two entities can reference each other:

```text
// customer.dsl
entity Customer {
    orders: List<Order>
}

// order.dsl
entity Order {
    customer: Customer
}
```

This can be a valid model if the references are type links rather than requiring immediate instantiation of both objects.

The compiler can handle this by creating symbols for both `Customer` and `Order` first, then finalizing property types. If types need sizes or initial values that depend directly on each other, separate rules are needed to detect unresolvable cycles.

### 12.1. Type References Differ from Value Initialization

`Customer` containing a list of `Order` is a type relationship. However, if constants `A = B` and `B = A` are declared, their values can never be determined. The DSL needs to distinguish permitted type-reference cycles from invalid value-initialization cycles.

### 12.2. Lazy Resolution

Some systems defer resolution or initialization until a name is actually used. This can support certain cycles, yet it also causes errors to surface later. Detection timing must be clearly defined, and results must be guaranteed not to depend on unintended execution paths.

## 13. Cross-File Error Diagnostics

When name resolution fails, useful information often spans multiple files: the reference site, candidate declaration sites, and import sites. Diagnostics should connect these locations.

Example of a non-exported name:

```text
Access error: sales.InternalDraft is not exported
Referenced from: shipping/rules.dsl:12:18
Declared at: sales/model.dsl:27:1
```

Example of an import unable to find a module:

```text
Cannot resolve module: inventory.stock
Imported from: shipping/shipping.dsl:1:1
Search locations checked:
  - project/modules
  - dependencies/company-common
```

A good diagnostic should include:

- The reference location in the file being analyzed.
- The qualified name being searched.
- The modules or scopes searched.
- The reason for failure: non-existent, not exported, wrong visibility, or ambiguous.
- Locations of candidate declarations if available.
- Fix suggestions such as imports, aliases, or qualified names.

Do not merely report "undefined name" if the actual cause is that the name exists yet is not exported. Distinguishing causes helps users fix the actual issue.

## 14. Incremental Compilation and Name Resolution Caching

In large projects, changing one file should not force the compiler to re-analyze every file unnecessarily. Incremental compilation uses dependency relationships and stored analysis results to process only affected parts.

### 14.1. Dependency Graph

The compiler can store dependency edges between modules or between used symbols and declared symbols. When a module changes, the system determines which consumers need re-checking.

For example, `shipping` imports `sales.Order`. If only the body of an internal rule in `sales` changes without changing the public API, recompiling all consumers may not be needed. If the public type or name of `Order` changes, modules referencing it may need to be re-checked.

### 14.2. API Fingerprint or Module Interface

To determine whether a change affects consumers, the compiler can compute a fingerprint from the public API:

- Names and qualified names of exported declarations.
- Type and parameter signatures.
- Visibility and modifiers.
- Publicly exposed domain types.
- Metadata affecting semantics.

If the fingerprint has not changed, some resolution or checking steps of consumers can be reused. The fingerprint must include all public information that affects results.

### 14.3. Caches Must Be Tied to Inputs and Versions

Name resolution results depend on file contents, import lists, search paths, package versions, the compiler, and language rules. Caches must be invalidated whenever any relevant factor changes.

Do not cache solely by filename or modification timestamp if high reliability is required. Content hashes and dependency fingerprints usually provide a more stable foundation.

### 14.4. Deterministic and Reproducible Builds

The same set of sources, dependencies, and configurations should produce identical resolution results. Search paths, precedence order, and version resolution must be controlled so builds on different machines or CI do not select different modules.

## 15. Name Resolution in Internal and External DSLs

Cross-file resolution appears in both types of DSLs, though integration differs.

- In **external DSLs**, the parser usually builds an AST per file, then a module resolver combines ASTs or symbol indices into a project model.
- In **internal DSLs**, the host language compiler typically handles imports and modules first; the DSL library can construct a domain symbol model or AST based on already bound types and APIs.

For example, a query DSL embedded in Kotlin can reference an `Order` type imported from a Kotlin package. Finding the class or symbol belongs to the Kotlin compiler; the DSL library can perform additional name resolution for fields, aliases, or dynamic schemas in the query model.

Therefore, boundaries must be defined: which names are managed by the host language resolver, and which belong to the DSL resolver. If both process a name without coordination rules, diagnostics and visibility can become confusing.

## 16. Designing Imports and Modules for a DSL

When designing a multi-file system, one can start from a small, clear set of rules:

1. Each file or group of files belongs to a defined module.
2. Modules have unique namespaces within a project or package.
3. Declarations must be exported to be accessible from other modules.
4. Imports can be by module or by specific name; aliases are supported to avoid conflicts.
5. Qualified names always provide an unambiguous way to reference.
6. Top-level declarations are collected before resolving bodies to support forward references.
7. Module cycles are detected; only specified cycle kinds are allowed.
8. Lookup order and search paths are defined, independent of file listing order.
9. All import or name resolution errors carry source locations and origin information.
10. Dependencies and API fingerprints are used to support incremental compilation if project scale demands it.

Not every DSL needs a package manager or complex dependency mechanism. A small configuration DSL may need only module names and relative imports. Choose mechanisms suited to the scale, while keeping semantics stable as the project expands.

## 17. Comprehensive Example: Name Resolution Across Three Modules

Suppose a project has three modules:

```text
common
  └── money.dsl

sales
  ├── customer.dsl
  └── order.dsl

shipping
  └── shipping-rule.dsl
```

Module `common` declares the money type:

```text
module common

export type Money {
    amount: Decimal
    currency: CurrencyCode
}
```

Module `sales` uses `Money` and exports `Order`:

```text
module sales
import common.Money

export entity Order {
    id: OrderId
    total: Money
    status: OrderStatus
}
```

Module `shipping` imports `Order` and defines a rule:

```text
module shipping
import sales.Order

rule freeShipping {
    when order.total.amount >= 1_000_000
    then shippingFee = Money(0, order.total.currency)
}
```

Resolver workflow:

1. Read the three modules and record dependencies `sales -> common`, `shipping -> sales`.
2. Collect exported symbols: `common.Money`, `sales.Order`.
3. Verify that `sales` is allowed to import `common.Money` and `shipping` is allowed to import `sales.Order`.
4. Resolve `Order` in `shipping` to the symbol `sales.Order`.
5. Resolve `order.total` to the `total` property of `sales.Order`, of type `common.Money`.
6. Resolve `amount` and `currency` according to the `common.Money` definition.
7. Check types of the condition and shipping-fee creation expression.

If `Money` is not exported, the error must indicate that `sales.Order.total` depends on an inaccessible type. If `Order` is not exported, the error must indicate that the reference from `shipping-rule.dsl` to `sales.Order` is rejected. If two modules export `Order`, the author must use a qualified name or alias per the DSL's policy.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Processing files in listing order | Valid references may fail when input order changes | Collect declarations first and use a dependency graph |
| Equating files with modules | Unable to organize multi-file modules or multiple namespaces | Define files, modules, and compilation units separately |
| Automatically importing all names | Increases conflicts and obscures name origins | Use explicit exports/imports and qualified names |
| Failing to distinguish public and private | External modules access implementation details | Define visibility and check exports |
| Picking duplicate names by import order | Unstable and unpredictable results | Report ambiguity or require aliases |
| Failing to detect dependency cycles | Compiler may loop infinitely or initialize wrongly | Analyze the graph and specify allowed cycle kinds |
| Reporting only "name does not exist" | Users cannot tell if a name is hidden or wrongly imported | Distinguish unknown, not exported, inaccessible, and ambiguous |
| Cache not tied to API dependencies | Uses stale symbols or types | Cache by content, version, and fingerprint |
| Resolver and type checker using two different name sources | A name accepted in one step is rejected in another | Share symbol model or unified resolution contract |

## 19. Testing Cross-File Name Resolution

Testing should cover normal and error scenarios at the project level:

- A file importing a public declaration from another module.
- Forward references to declarations in files processed later.
- Specific-name imports and aliased imports.
- Qualified names when two modules have colliding names.
- Private names referenced from external modules.
- Duplicate declarations within the same module.
- Two wildcard imports creating an ambiguous name.
- Non-existent modules or packages with wrong versions.
- Allowed import cycles and forbidden cycles.
- Two entities mutually referencing each other's types.
- Public API changes invalidating the right consumers.
- Internal body changes not causing excessive rebuilds.
- Different input file orders still yielding identical results.

For multi-pass compilers, both symbol tables and diagnostics should be tested. Small multi-file project fixtures can be used to verify that the resolver returns the exact symbols and source locations.

## 20. Conclusion

Cross-file resolution is the process of binding a name referenced in one file to a declaration residing in another file or module. To carry this out accurately, a DSL needs a module and namespace model, export/import rules, visibility, aliases, qualified names, symbol tables, and dependency handling.

A multi-phase pipeline — identifying the file set, reading dependencies, collecting declarations, building the symbol index, resolving imports, binding references, and then type checking — supports forward references without depending on file reading order. Dependency graphs enable detecting cycles, determining processing order, and supporting incremental compilation.

When designing a DSL, make the origin of each name predictable and traceable. Ambiguous names, unexported declarations, missing modules, and dependency cycles need clear diagnostics. These consistent rules allow a DSL project to grow from a single file into multiple modules while remaining readable, maintainable, and producing deterministic compilation results.
