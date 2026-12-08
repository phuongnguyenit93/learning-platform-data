# Reference Binding

## 1. Reference Binding in Name Resolution

A Domain-Specific Language (DSL) typically allows authors to name variables, data fields, functions, rules, pipelines, resources, or configuration components. Once a name is declared, other places in the program can use that name to reference the declared component. DSL tooling must determine precisely which declaration each occurrence of a name refers to.

The process of determining that association is called **reference binding**. It is an important part of **name resolution**. Instead of merely keeping a character string like `customerId`, tooling identifies the declaration object that the name represents in the specific context.

Illustrative hypothetical DSL example:

~~~text
let taxRate = 0.08

rule "calculate-tax" {
    let subtotal = order.subtotal
    let tax = subtotal * taxRate
    output tax
}
~~~

In this example:

- `taxRate` on the declaration line is the defined name.
- `taxRate` in the multiplication expression is a reference to the declaration above.
- `subtotal` in the multiplication expression references the `subtotal` declaration inside the rule block.
- `order` may be an object pre-supplied by the environment or a name declared in an outer scope.

If tooling only stores the string `taxRate` in both places, subsequent phases must look up the declaration again every time it is needed. If binding is performed during the name resolution phase, the reference node can point to an identified symbol. This makes type checking, permission checking, dependency analysis, code generation, and execution more accurate.

Reference binding is not simply finding strings spelled the same way. The same name can appear in multiple scopes, be shadowed by a closer declaration, be imported from another module, or have multiple function versions distinguished by parameter types. The result depends on the DSL's naming rules.

## 2. Declarations, References, and Symbols

Three concepts must be distinguished:

- **Declaration:** the location that creates a name and introduces a component into the naming environment. For example, declaring a variable, function, rule, or module.
- **Reference:** the location that uses a name that has already been declared or supplied by the environment.
- **Symbol:** an internal record representing the declared component, usually containing name, kind, type, scope, source location, and other metadata.

For example:

~~~text
let discount = 15
let finalPrice = price - discount
~~~

In this snippet, two declarations create two symbols: `discount` and `finalPrice`. The name `price` is a reference; if there is no `price` declaration in the current scope or permitted environment, tooling will report an unresolved name error.

A symbol typically contains information such as:

| Field | Purpose |
|---|---|
| Symbol ID | Stable identifier within an analysis run or program version |
| Name | Declared name |
| Kind | Component kind: variable, function, type, rule, module, field... |
| Type | Data type or signature type, if applicable |
| Declaration location | Declaration position in source |
| Scope | Scope in which the symbol is effective |
| Visibility | Access rules: local, module, public, or private |
| Owner | Module, domain class, or block containing the declaration |
| Metadata | Additional attributes for the compiler or runtime |

Not every DSL needs all of these fields. A small configuration DSL may need only name, kind, location, and scope. A DSL with modules, data types, plugins, or access control will need a richer symbol model.

### 2.1. Declared Names and Referenced Names in the AST

The AST should distinguish name-definition nodes from name-usage nodes if the two positions have different responsibilities:

~~~text
VariableDeclaration
├── DeclaredName("discount")
└── NumberLiteral(15)

VariableDeclaration
├── DeclaredName("finalPrice")
└── Subtract
    ├── NameReference("price")
    └── NameReference("discount")
~~~

After name resolution, the `NameReference("discount")` node can be attached with the symbol ID pointing to the `discount` declaration. The text name is still kept for display, while analysis operations can use the resolved binding.

### 2.2. Display Names and Internal Identifiers

User-written names are not necessarily the best identifiers to use throughout the compiler. Two different scopes can have variables with the same name `x`. Therefore, the compiler usually generates distinct symbol IDs:

~~~text
Scope A: x -> symbol-101
Scope B: x -> symbol-205
~~~

Two display names look identical yet represent two different symbols. This keeps the compiler from confusing expressions located in different scopes.

## 3. At Which Phase Does Reference Binding Occur?

A DSL processing pipeline can consist of the following stages:

~~~text
Source text
    |
    v
Lexer / Tokenizer
    |
    v
Parser
    |
    v
AST construction
    |
    v
Name resolution
    |
    v
Type and semantic analysis
    |
    v
IR / Execution plan
    |
    v
Interpreter or code generation
~~~

The parser determines that a position is an identifier name according to the grammar. The parser can create a `NameReference` node, but usually does not yet know which declaration it points to. The name resolver looks up the name across scopes, identifies the matching symbol, and attaches the binding to the reference node.

After binding, the type checker can use the symbol to retrieve the data type or function signature. The semantic analyzer can verify whether the symbol is permitted to be used at that location. The code generator or interpreter can use the symbol ID to access the right variable or function.

Some small DSLs combine parsing and name resolution in a single pass. This can be simple when the syntax only allows declaration before use. However, separating the two stages is often helpful when supporting forward references, modules, imports, multiple namespaces, or incremental analysis.

## 4. Name Scope and Lookup Environment

Scope determines where a declaration can be seen. Each reference is resolved in a name environment appropriate to its position.

For example:

~~~text
let region = "global"

rule "north-report" {
    let limit = 100
    filter amount > limit
    output region
}
~~~

If the DSL uses lexical scoping, the `limit` reference is found in the rule's scope; `region` is not in that scope, so the resolver walks up to the parent scope and finds the outer-level declaration.

### 4.1. Lexical Scope

With lexical scope, where a name is declared in the source structure determines which locations can see it. The resolver typically starts at the scope containing the reference, then sequentially looks up parent scopes until the name is found or the root scope is reached.

~~~text
Global Scope
  ├── region
  └── Rule Scope
        ├── limit
        └── Step Scope
              └── threshold
~~~

A reference in `Step Scope` can search for names in the order:

1. Step Scope.
2. Rule Scope.
3. Global Scope.
4. Additional environments specified by the DSL, such as built-in symbols.

This order must be defined in the specification. If imports or built-ins have precedence at another point, the resolver must follow the published order.

### 4.2. Dynamic Scope

With dynamic scope, finding a name can depend on the runtime call chain rather than the declaration structure in source. This approach is less common in modern DSLs because it makes results depend on execution context and harder to analyze statically.

Illustrative example:

~~~text
let rate = 0.05

function calculate() {
    return amount * rate
}

function run() {
    let rate = 0.10
    calculate()
}
~~~

With lexical scope, `calculate` references `rate` where the function is defined. With dynamic scope, some languages may look up `rate` along the call chain and take the value in `run`. The DSL must clearly state its policy if a similar mechanism is supported.

### 4.3. Nested Scopes and Block Scopes

A block can create a new scope:

~~~text
rule "discount" {
    let rate = 0.10

    if customer.isMember {
        let rate = 0.15
        apply_discount rate
    }

    apply_discount rate
}
~~~

Inside the `if` block, the name `rate` can point to the nearest declaration inside the `if` block. After leaving the block, the `rate` reference points back to the declaration in the rule. This is shadowing, which will be explained later.

Not every syntactic block must create a scope. The DSL must specify which blocks create a new name environment, which blocks merely group statements, and which blocks inherit or share scope.

## 5. Symbol Tables and Lookup

A symbol table is a data structure storing declarations that can be looked up. Each scope usually has its own symbol table and a link to its parent scope.

Conceptual model:

~~~text
Scope
  parent: Scope?
  symbols: Map<Name, Symbol>
  children: List<Scope>
~~~

When resolving a name reference:

1. Look up the name in the current scope's symbol table.
2. If found, check whether the symbol kind suits the usage.
3. If not found, look up parent scopes according to DSL rules.
4. Continue until found or the lookup environment is exhausted.
5. If not found, create an unresolved reference diagnostic.

Pseudocode example:

~~~text
resolve(name, scope):
    current = scope
    while current is not null:
        if current.symbols contains name:
            return current.symbols[name]
        current = current.parent
    return UNRESOLVED
~~~

This is basic lookup for a single name in lexical scope. Languages with namespaces, imports, overloading, or hierarchical names need corresponding additional resolution steps.

### 5.1. Checking Symbol Kind

Finding a name does not yet mean the reference is valid. For example:

~~~text
let retries = 3
call retries()
~~~

If `retries` is an integer variable, it cannot be called as a function. The resolver can determine that the name exists but has the wrong kind; the type checker or semantic analyzer will report an appropriate error.

Therefore, distinguish:

- Unresolved: no symbol found.
- Resolved but wrong kind: name found, but not the required kind.
- Resolved and valid: symbol found that matches the context.
- Ambiguous: multiple symbols match equally well without a unique selection rule.

### 5.2. Lookup Keys and Case Sensitivity

The DSL must determine whether names are case-sensitive. If so, `Customer` and `customer` are two different names. If not, the resolver must normalize names before lookup and handle cases where two declarations differ only by casing.

Do not arbitrarily normalize Unicode or strip Vietnamese diacritics. Name comparison rules must be explicitly specified so the parser, compiler, formatter, and IDE tools produce identical results.

## 6. Reference Binding by Name Kind

Not every name is looked up in the same namespace. A DSL can have multiple name kinds:

| Name Kind | Example | Typical Lookup Place |
|---|---|---|
| Variable | total, region | Variable scope |
| Data field | customer_id, amount | Data schema or type |
| Function | sum, normalize | Function or module namespace |
| Type | Customer, Money | Type namespace |
| Rule | eligible-customer | Rule registry or module |
| Pipeline | daily-report | Pipeline registry |
| Resource | warehouse.main | Resource namespace |
| Module | billing.tax | Module/import resolver |

A DSL can share a single namespace for all names. This is simple but easily causes conflicts. Another DSL can separate namespaces for variables, functions, types, and resources so identical names can still exist in different groups.

### 6.1. Data Fields and Variables

In the expression:

~~~text
filter customer.status == "ACTIVE"
~~~

`customer` may be a variable or data object; `status` may be a field of the `Customer` type. The resolver needs to know which scope `customer` belongs to and whether its schema has a `status` field. Finding fields is typically a member resolution step, distinct from simple variable lookup.

### 6.2. Members and Access Chains

With the expression:

~~~text
order.customer.address.city
~~~

The process can proceed step by step:

1. Resolve `order` to a symbol or typed value.
2. Based on the type of `order`, look up member `customer`.
3. Based on the type of `customer`, look up `address`.
4. Based on the type of `address`, look up `city`.

If a member does not exist or the type in the preceding step does not have the requested member, tooling reports an error at the corresponding segment. Do not merely report the entire access chain as invalid if the exact failing segment can be identified.

## 7. Qualified Names and Namespaces

Qualified names use multiple segments to clearly pinpoint a symbol's location:

~~~text
module.submodule.function
domain.customer.status
~~~

Qualified names prevent conflicts across modules or conceptual groups. The resolver can trace namespaces from left to right.

For example:

~~~text
module billing {
    function calculateTax(amount) {
        return amount * 0.08
    }
}

module shipping {
    function calculateTax(amount) {
        return amount * 0.02
    }
}

use billing.calculateTax(100)
use shipping.calculateTax(100)
~~~

The two functions share the same simple name but have different namespaces. The qualified name identifies the exact function referenced.

### 7.1. Nested Namespaces

Namespaces can be organized as a tree:

~~~text
Root
├── billing
│   ├── invoice
│   └── tax
└── shipping
    ├── parcel
    └── tax
~~~

The resolver follows the segments of the qualified name and reports an error at the first non-existent segment. It is necessary to specify the namespace separator, how to escape if a name contains that character, and rules distinguishing namespaces from object member access.

### 7.2. Short Names and Qualified Names

A DSL may allow using short names when a namespace has been imported:

~~~text
import billing.tax

calculateTax(100)
~~~

If multiple modules export `calculateTax`, the short name can become ambiguous. Then the author must use a qualified name or an alias supported by the DSL. Imports should not silently change lookup results in an unstable order.

## 8. Imports and Cross-Module Linking

In DSLs with multiple files or modules, references can point to declarations outside the current file. Imports provide the ability to bring symbols from another module into the current name environment.

For example:

~~~text
// module: billing
export function calculateTax(amount) {
    return amount * 0.08
}
~~~

~~~text
// module: monthly-report
import billing.calculateTax

let tax = calculateTax(250)
~~~

The resolver needs to:

1. Locate the `billing` module.
2. Find the exported symbol `calculateTax`.
3. Check whether the symbol is accessible from the current module.
4. Bring the symbol into the import environment or create an alias per rules.
5. Bind the `calculateTax` call to the found symbol.

### 8.1. Full Imports and Selective Imports

Full (wildcard) imports bring a group of public names into scope:

~~~text
import billing.tax.*
~~~

Selective imports bring only the needed names:

~~~text
import billing.tax.calculateTax
import billing.tax.TaxPolicy
~~~

Selective imports usually make name origins clearer and reduce conflict risk. Wildcard imports are convenient when a module has many components often used together, but require clear rules if multiple modules export identical names.

### 8.2. Import Aliases

Some DSLs allow renaming on import:

~~~text
import billing.tax as taxModule

taxModule.calculateTax(250)
~~~

Aliases help avoid namespace collisions and shorten long names. The resolver must record the alias as a link to the original module; it should not create an independent copy of the symbol because that can distort the declaration's identity and metadata.

### 8.3. Visibility and Exports

Not every declaration is accessible to other modules. A DSL can support:

- `private`: used only within the specified module or scope.
- `internal`: used within a group of modules.
- `public`/`export`: can be imported by other modules.

The resolver needs to distinguish a name that exists but is not permitted to be accessed from a name that does not exist at all. The error message can state that the symbol is not exported or lacks suitable visibility without exposing unnecessary internal details.

### 8.4. Circular Dependencies Between Modules

If module A imports B and B imports A, the system has a circular dependency. The DSL must specify whether that is allowed. If allowed, the resolver may need to separate registering declarations from analyzing function bodies, or use multiple passes so names are known before analyzing references.

If disallowed, the module loader should detect the cycle and report the path forming the dependency cycle, such as `A -> B -> C -> A`.

## 9. Forward References and Declaration Order

A DSL must decide whether a reference is allowed to appear before its declaration site.

For example:

~~~text
rule "report" {
    output total
}

let total = 125
~~~

There are two common policies:

- **Declare before use:** a name is effective only after its declaration site. The example above is invalid.
- **Scope-wide resolution:** the compiler collects declarations first, then binds references. The example can be valid if scoping rules allow it.

### 9.1. Single-Pass Resolution

In a single-pass model, the parser or resolver processes in source order. When encountering a declaration, the symbol is added to the table; when encountering a reference, the resolver checks the existing table.

The advantage is simplicity and suitability for streaming processing. The limitation is difficulty supporting forward references or mutually dependent declarations.

### 9.2. Multi-Pass Resolution

In a multi-pass model:

1. Collect modules and declarations.
2. Create symbols for declared names.
3. Build scopes and import relationships.
4. Traverse references to bind them to symbols.
5. Check types and semantic rules.

This approach supports forward references and more dependency kinds, but needs to handle duplicate declarations, circular modules, and conditional declarations.

### 9.3. Recursive Functions and Mutual References

A function can call itself:

~~~text
function factorial(n) {
    if n <= 1 {
        return 1
    }
    return n * factorial(n - 1)
}
~~~

When analyzing the function body, the symbol `factorial` must be available in scope so the recursive call can be bound. For two mutually calling functions, the compiler may need to register both declarations before analyzing their bodies.

## 10. Shadowing and Name Conflicts

Shadowing occurs when a child scope declares a name identical to a name in a parent scope. Within the child scope, the nearest name usually hides the outer name.

~~~text
let mode = "production"

rule "test" {
    let mode = "debug"
    use mode
}

use mode
~~~

If the DSL allows shadowing:

- `mode` inside rule `test` binds to the `debug` declaration.
- `mode` outside the rule binds to the `production` declaration.

### 10.1. When Should Shadowing Be Allowed?

Allowing shadowing lets child scopes use natural names without creating long names. However, it can also make it hard for readers to tell which value a reference uses.

A DSL can choose to:

- Allow shadowing in all scopes.
- Allow shadowing only between certain declaration kinds.
- Emit a warning when a name is shadowed.
- Forbid declaring duplicate names across nested scopes.

The policy must be consistent and reflected in error or warning messages.

### 10.2. Duplicate Declarations in the Same Scope

Two declarations with the same name in the same scope can be an error:

~~~text
let limit = 10
let limit = 20
~~~

If the DSL does not support redeclaration, the resolver reports a duplicate declaration. If updating variables is supported, a new declaration must be distinguished from an assignment:

~~~text
let limit = 10
limit = 20
~~~

A declaration creates a symbol; an assignment references an existing symbol. Both should not be processed as the same operation.

### 10.3. Ambiguous References

An ambiguous reference occurs when multiple symbols match equally well and resolution rules cannot select a unique one:

~~~text
import billing.*
import shipping.*

calculateTax(100)
~~~

If both modules export `calculateTax` with matching signatures and the DSL lacks a precedence rule, tooling must report an ambiguous reference. The author can fix it using a qualified name:

~~~text
billing.calculateTax(100)
~~~

Do not silently pick the symbol imported earlier or later if the result depends on unspecified file order.

## 11. Overloading and Function Call Binding

Some DSLs allow multiple functions with the same name but different signatures (overloading). In that case, binding relies not only on the name, but also on argument types and expected context.

For example:

~~~text
function format(value: Date) { ... }
function format(value: Decimal) { ... }

format(orderDate)
format(totalAmount)
~~~

The resolver or overload resolver performs these steps:

1. Find the set of functions named `format` in the appropriate namespace.
2. Determine the type of each argument.
3. Eliminate signatures that cannot accept the argument types.
4. Apply type conversion rules or generics if supported by the DSL.
5. Select the best-fitting candidate or report an error if there is no unique candidate.

### 11.1. No Matching Overload Found

If no function accepts the argument types, tooling reports a `no applicable overload` error and can list the supported signatures.

### 11.2. Multiple Overloads Match Equally

If multiple signatures have equal priority, the call is ambiguous. The DSL needs to define overload selection rules, such as preferring exact types over widening conversions, or requiring the user to cast explicitly.

### 11.3. Generics and Type Inference

For generic functions, the resolver may need to infer type parameters from arguments and the expected return type. If the DSL has generics, inference rules must clearly specify cases where types cannot be inferred or where multiple solutions exist.

Overload resolution should not depend on function registration order unless explicitly specified. Determinism keeps compilation results stable across environments.

## 12. Binding References to Fields and Data Schemas

In query or data-processing DSLs, field names are usually resolved against the source's schema:

~~~text
source orders as o
filter o.status == "PAID"
aggregate total = sum(o.amount)
~~~

The resolver needs to know that alias `o` represents the `orders` source. Then the member resolver checks whether `status` and `amount` exist in the `orders` schema.

### 12.1. Source Aliases

Aliases create a short name for a source or relation:

~~~text
source customers as c
source orders as o

join c and o on c.id == o.customer_id
~~~

In the expression `c.id`, `c` must bind to the `customers` source alias; `id` is looked up in the corresponding schema. If both sources have an `id` field, the alias prefix disambiguates them.

### 12.2. Unknown Fields

If written as:

~~~text
filter customer_status == "ACTIVE"
~~~

yet the schema lacks `customer_status`, the resolver reports an unknown field. A helpful diagnostic can name the referenced source and similar names if suggestions are reliable.

### 12.3. Colliding Field Names

When joining two sources that share a field name, the DSL can require qualified fields:

~~~text
filter c.id == o.customer_id
~~~

If the DSL allows using `id` without an alias, it must specify how to handle cases where multiple sources contain that field. Reporting an ambiguous field is generally safer than arbitrarily picking one source.

### 12.4. Dynamic Schemas

Some sources provide schemas only at runtime. In that case, the resolver may bind field names at a provisional symbolic level or defer checking until reading the source. Error messages must distinguish names that cannot be statically verified from names that have been verified.

If schemas change over time, binding results may need to be tied to the schema version or source metadata so runs remain reproducible.

## 13. Reference Bindings in AST and IR

After resolution, tooling must store the results in a stable and usable form.

### 13.1. Attaching Symbols Directly to Reference Nodes

One approach is for reference nodes to hold the symbol:

~~~text
NameReference
    name = "taxRate"
    symbolId = 205
~~~

The advantage is that visitors can access the symbol directly from the node. The drawback is that the AST can become mutable or tied to the current compilation's symbol table.

### 13.2. Using a Separate Binding Table

Another approach keeps the AST largely immutable and stores bindings externally:

~~~text
ReferenceBindingTable
    node-42 -> symbol-205
    node-57 -> symbol-205
    node-61 -> symbol-310
~~~

This separates syntax from analysis results. It is useful when a single source AST needs to be used across multiple different configurations or environments.

### 13.3. Converting References to Symbol References in IR

The IR can replace textual names with symbol IDs or assigned slots:

~~~text
LoadSymbol(symbol-205)
Multiply
    LoadField("subtotal")
    LoadConstant(0.08)
~~~

Then the runtime does not need to look up names by string on every execution. Using symbol IDs or slots also distinguishes variables with the same name in different scopes.

### 13.4. Preserving Source Information

Even when using symbol IDs in the IR, tooling should still retain source spans or source maps for error reporting and debugging. An error occurring when reading `symbol-205` must map back to the reference in the DSL file that the user wrote.

## 14. Reference Binding and Execution

Once a program is resolved, the runtime can access symbols through appropriate mechanisms:

- Local variables are mapped to slots in an activation frame.
- Environment variables are stored in an environment object.
- Functions are bound to implementations or function handles.
- Data fields are mapped to columns or record positions.
- Resource names are bound to permission-checked handles.

For example:

~~~text
let threshold = 100
filter amount > threshold
~~~

After binding, the `threshold` reference can point to slot 0 in the current frame. When the interpreter evaluates the expression, it reads the value from the slot instead of searching for the string `"threshold"` in a general map.

However, not all references are completely fixed at compile time. DSLs supporting dynamic plugins, environment variables, or runtime schemas may require a lookup step at runtime. Such cases should be clearly identified and have separate error policies.

### 14.1. Static Binding

Static binding determines the reference target prior to execution. Benefits:

- Early detection of non-existent names.
- Supports static type and permission checking.
- Reduces string lookups at runtime.
- Produces a stable and analyzable execution plan.

### 14.2. Dynamic Lookup

Dynamic lookup locates the reference target at runtime. It may be necessary when names depend on data, lazily loaded plugins, or the execution environment. In return, errors may surface only when the operation executes, and results can depend on runtime configuration.

If dynamic lookup is used, namespaces and access permissions should be restricted. User-supplied data strings should not freely access arbitrary functions or resources in the engine.

## 15. Reference Binding, Access Permissions, and Safety

Finding a symbol does not mean the user is permitted to use it. The resolver can identify the name, yet visibility or authorization checks must confirm appropriate permissions.

For example:

~~~text
import finance.internal.calculatePayroll
~~~

The module may exist and export a symbol, yet the current user lacks permission to call it. Tooling needs to distinguish:

- Module or symbol not found.
- Symbol exists but is not exported.
- Symbol is exported, but the caller lacks permission.
- Symbol is permitted, yet arguments or context are invalid.

Permissions can be checked statically based on known roles, or checked at runtime if dependent on session identity and dynamic policies.

Especially in DSLs that allow calling functions or accessing resources, name resolution must not be treated as a security mechanism. Name binding must be paired with permission checks at execution boundaries, because permissions can change after the program is compiled.

## 16. Error Messages When Reference Binding Fails

Common binding errors:

| Error Kind | Situation | Appropriate Diagnostic |
|---|---|---|
| Unresolved reference | Name not found in scopes | Name is undeclared or not imported |
| Duplicate declaration | Two declarations with the same name in a disallowing scope | Indicate both first and duplicate declaration locations |
| Ambiguous reference | Multiple symbols match equally | List candidates and request a qualified name |
| Wrong symbol kind | Using a variable as a function or a type as a value | State actual symbol kind and expected kind |
| Inaccessible symbol | Symbol exists but access is disallowed | State violated visibility or permission rule |
| Unknown member | Member does not exist on type or schema | Indicate receiver and missing member |
| Invalid overload | No matching overload or multiple matching overloads | Show related signatures and argument types |
| Import cycle | Modules form a forbidden dependency cycle | Show the module cycle |

### 16.1. Unresolved Reference Example

~~~text
rule "report" {
    output totalAmount
}
~~~

If there is no `totalAmount` declaration in visible scopes, tooling can report:

~~~text
report.dsl:2:12: error DSL-NAME-001
Name "totalAmount" not found in the current scope.
Check the corresponding declaration or import.
~~~

### 16.2. Ambiguous Reference Example

~~~text
import billing.*
import shipping.*

calculateTax(100)
~~~

The message should name both candidates `billing.calculateTax` and `shipping.calculateTax`, then suggest using a qualified name or alias.

### 16.3. Suggesting Similar Names

A resolver can suggest similar names if edit distance is small and the namespace is clear enough. For instance, writing `cusotmerId` might trigger a suggestion for `customerId`. Suggestions are only an aid; never automatically bind to another name if doing so could alter meaning.

## 17. Implementing a Name Resolver in Java

A simple implementation can use a `Scope` class holding a symbol table and a reference to a parent scope.

~~~java
final class Symbol {
    private final String name;
    private final SymbolKind kind;
    private final Object type;

    Symbol(String name, SymbolKind kind, Object type) {
        this.name = name;
        this.kind = kind;
        this.type = type;
    }

    String name() {
        return name;
    }

    SymbolKind kind() {
        return kind;
    }

    Object type() {
        return type;
    }
}

enum SymbolKind {
    VARIABLE,
    FUNCTION,
    TYPE,
    RULE
}
~~~

Scope:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> symbols = new HashMap<>();

    Scope(Scope parent) {
        this.parent = parent;
    }

    boolean declare(Symbol symbol) {
        if (symbols.containsKey(symbol.name())) {
            return false;
        }
        symbols.put(symbol.name(), symbol);
        return true;
    }

    Optional<Symbol> resolve(String name) {
        Symbol local = symbols.get(name);
        if (local != null) {
            return Optional.of(local);
        }
        return parent == null
            ? Optional.empty()
            : parent.resolve(name);
    }
}
~~~

In this example, `declare` rejects duplicate declarations in the same scope. `resolve` searches the current scope first and then walks up to parent scopes, thereby supporting lexical-scope shadowing. This is an illustrative foundation; a real implementation must add source locations, namespaces, visibility, overloading, imports, and diagnostics.

### 17.1. Attaching Results to the AST

After resolution, a reference node can hold the symbol:

~~~java
final class NameReference {
    private final String name;
    private Symbol resolvedSymbol;

    NameReference(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    void bind(Symbol symbol) {
        this.resolvedSymbol = symbol;
    }

    Symbol resolvedSymbol() {
        return resolvedSymbol;
    }
}
~~~

In a large compiler, an immutable AST with bindings stored in a separate table may be preferred over mutating nodes directly. If using a mutable approach, ensure each reference is bound only once per analysis session and do not reuse a bound AST for another environment without refreshing results.

### 17.2. Distinguishing Duplicate Declarations from Shadowing

When adding a symbol, the resolver needs to know the current scope and parent scopes. If the name already exists in the current scope, it may be a duplicate declaration. If the name exists only in a parent scope, the DSL can allow or forbid shadowing according to policy.

Do not use a simple `put` call that overwrites the old symbol without checking. Doing so loses information about the prior declaration and makes duplicate or shadowing diagnostics inaccurate.

## 18. Incremental Resolution and Program Edits

In an IDE or live-editing environment, users may modify parts of a DSL continuously. Re-analyzing the entire project after every character can be costly. Incremental name resolution updates bindings affected by changes.

For example, if the user renames the variable `discount` to `rebate`, tooling needs to:

1. Update the declaration's symbol.
2. Find references bound to that symbol.
3. Update or mark references that need re-resolution.
4. Report errors at sites still using the old name.
5. Update completion suggestions and navigation in the IDE.

### 18.1. Stable Symbol IDs

If every re-parse generates completely new IDs for all symbols, IDE tools struggle to preserve state such as selection, diagnostics, or caches. A system can maintain stable IDs across edits when a declaration is still recognized as the same component.

However, stable IDs must be managed carefully when moving or copying declarations. Two new declarations must never accidentally share an ID.

### 18.2. Caching Resolution Results

A resolver can cache results for references based on:

- Node ID or source span.
- Scope ID.
- Symbol table version.
- Module and import versions.
- Schema or environment metadata.

When a declaration or import changes, caches depending on it must be invalidated. Otherwise, references may continue pointing to stale symbols.

### 18.3. Rename Refactoring

A safe rename feature should rely on symbol bindings. When renaming a declaration, tooling updates only the references bound to that symbol. It should not replace every string with the same characters, because a string might be a name in another scope, an independent field name, or literal content.

## 19. General Reference-Binding Workflow

A workflow applicable to DSLs with scopes and modules:

1. **Build the AST structure.** Keep declaration nodes and name-reference nodes distinct.
2. **Create namespaces and scopes.** Define program-level, module, rule, function, and block scopes.
3. **Register declarations.** Create symbols and detect duplicate declarations in the same scope.
4. **Process imports and exports.** Determine which symbols are brought into the current module and which symbols are accessible.
5. **Resolve simple names.** Look up according to the defined scope and namespace order.
6. **Resolve qualified names.** Traverse namespaces or members segment by segment.
7. **Select overloads.** If a name references a group of functions, use argument types and overload rules to select one symbol.
8. **Check visibility and symbol kind.** Confirm the reference is permitted and fits the context.
9. **Attach bindings.** Store the symbol ID or result in the binding table.
10. **Report errors and warnings.** Handle unresolved, duplicate, ambiguous, inaccessible, and shadowing cases.
11. **Proceed to type analysis or IR.** Subsequent stages use the resolved bindings.

For small DSLs, some steps can be merged. For multi-module DSLs or dynamic schemas, separating them helps manage dependencies and re-analysis better.

## 20. Design Decisions to Specify Explicitly

When specifying reference binding, the DSL design team should answer:

- Are names case-sensitive?
- Which declaration kinds share a namespace?
- Which scopes are created by blocks, functions, rules, or modules?
- In what order does name lookup proceed from inner scopes outward?
- Is shadowing allowed?
- Can declarations appear after references?
- Are wildcard imports, selective imports, and aliases supported?
- Are qualified names and nested namespaces supported?
- Do functions have overloading or generics?
- Are data fields resolved from static schemas or runtime schemas?
- Do symbols have visibility or access permissions?
- Are bindings stored directly in the AST or in a separate table?
- When modules or schemas change, how are binding results updated?
- Does the runtime allow dynamic lookup, and within what scope?

These rules are part of the language's semantics. Without specification, the same program may be interpreted differently by different tools.

## 21. Common Mistakes

### 21.1. Comparing Only Name Strings

Two identical names are not necessarily the same symbol. Scope, namespace, and declaration location determine the relationship. Using strings as unique identifiers causes bugs when shadowing or modules exist.

### 21.2. Conflating Declarations and References

A declaration creates a symbol; a reference uses a symbol. Without distinguishing the two roles, the compiler struggles to check duplicate declarations, find all usages, and perform safe renames.

### 21.3. Failing to Define Lookup Order

If it is unclear how locals, parents, imports, and built-ins are prioritized, the resolver may pick different results. Define a deterministic order and never rely on arbitrary file traversal order.

### 21.4. Allowing Shadowing Without Warnings

Shadowing can be valid, yet it also easily misleads readers about values. Consider emitting warnings or requiring sufficiently clear names in sensitive domains.

### 21.5. Arbitrarily Choosing an Ambiguous Reference

Picking the first symbol found can make the program depend on import order. When there is no clear precedence rule, report an ambiguous reference.

### 21.6. Treating Imports as Copies of Declarations

An import should provide access to the original symbol or an alias of it. Creating an independent symbol without a link to the original declaration can break navigation, permissions, and metadata.

### 21.7. Ignoring Access Permissions

Successful resolution does not mean an operation is allowed. Visibility and authorization must be checked according to DSL and runtime policies.

### 21.8. Failing to Update Bindings After Edits

IDEs or incremental compilers may keep stale bindings after declarations, imports, or schemas change. Version scopes and invalidate dependent caches.

## 22. Self-Check Questions

1. What is reference binding? Distinguish declarations, references, and symbols.
2. Why can two identical names bind to two different symbols?
3. Describe how a resolver finds a name in lexical scope.
4. Distinguish lexical scope and dynamic scope.
5. How do qualified names and namespaces help resolve name conflicts?
6. How do selective imports, wildcard imports, and aliased imports differ?
7. When is multi-pass resolution needed instead of single-pass resolution?
8. How does shadowing differ from duplicate declaration?
9. Why does overload resolution need to examine argument types in addition to function names?
10. In a query DSL, how are field names bound to schemas and source aliases?
11. Compare attaching symbols directly to the AST with storing bindings in a separate table.
12. Why should rename refactoring rely on symbol bindings instead of string replacement?
13. Propose name resolution rules for a DSL with modules, local variables, built-in functions, and imports.
14. List the kinds of errors to report when a reference cannot be uniquely bound.
