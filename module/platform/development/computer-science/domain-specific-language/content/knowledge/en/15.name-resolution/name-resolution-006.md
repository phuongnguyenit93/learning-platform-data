# Forward References

In a **Domain-Specific Language (DSL)**, authors often need to reference variables, functions, resources, workflow steps, or data types declared at another location in the program. Sometimes the usage appears before the declaration. This phenomenon is called a **forward reference**.

For example, a pipeline may declare a test step before the compile step it depends on:

~~~text
pipeline "build" {
    step test {
        command "gradle test"
        after compile
    }

    step compile {
        command "gradle build"
    }
}
~~~

Here, the name `compile` is used before the `compile` step appears. The DSL needs rules determining whether this reference is valid, how to find the corresponding declaration, and when checks occur. If the language only allows using previously declared names, the program above will be rejected. If the language supports forward references, the name resolver can locate the `compile` declaration later in the same pipeline.

Forward references are an issue of **name resolution** and program processing order. They are not merely a syntactic detail. This rule affects name scope, the ability to write recursive declarations, parser organization, symbol table design, dependency handling, and the quality of error messages.

## 1. What Is a Forward Reference?

A reference is the use of a name to point to an entity defined or declared in the program. A reference can appear in an expression, function call, data type, configuration, dependency relationship, or another declaration.

For example:

~~~text
let total = unitPrice * quantity
let quantity = 3
let unitPrice = 120000
~~~

The names `unitPrice` and `quantity` are referenced in the declaration of `total` before those two names are declared. If the DSL allows looking up names across the entire current scope, the program can be valid. If the DSL requires declaration before use, the program must be rewritten in the order:

~~~text
let quantity = 3
let unitPrice = 120000
let total = unitPrice * quantity
~~~

Forward references can apply to many kinds of names:

- Variables or constants.
- Functions or procedures.
- Data types, interfaces, or schemas.
- Resources and configuration components.
- Workflow steps and dependency relationships.
- Rules, event handlers, or tasks invoked from another declaration.
- Modules, packages, or imported identifiers.

Not every kind of name needs the same policy. A DSL can allow forward references for step names inside a pipeline while still requiring local variables to be declared before use.

## 2. Distinguishing Declaration, Definition, and Use

To understand forward references, three activities must be distinguished:

- **Declaration** introduces a name and information about the entity, such as a function name along with parameter types and return type.
- **Definition** provides the concrete content or behavior of the entity, such as a function body or an initialization value.
- **Use/Reference** uses an introduced name to call, read, write, or link to that entity.

Some languages separate declaration and definition into two steps. Then a function signature can be declared first and the function body defined later:

~~~text
declare function calculateTotal(items: List<Item>): Decimal

function calculateTotal(items: List<Item>): Decimal {
    return sum(items.price)
}
~~~

The initial declaration lets the resolver know the name `calculateTotal` and its type contract. The subsequent definition supplies the implementation. A reference to the function can be type-checked even before the function body is read.

In other DSLs, declaration and definition may be the same construct. For example, declaring a constant simultaneously supplies its value:

~~~text
let taxRate = 0.1
~~~

When designing a language, one must decide whether forward references are permitted only after a declaration exists, or even before both declaration and definition. These two policies differ in checkability and implementation.

## 3. Declare-Before-Use Policies

A DSL can choose one of three general policies.

### 3.1. Require Declaration Before Use

Under this policy, a name is effective only from its declaration point onward within the current scope.

~~~text
let count = 5
let next = count + 1
~~~

The snippet above is valid. The following snippet is invalid:

~~~text
let next = count + 1
let count = 5
~~~

Advantages:

- Names can be resolved in top-to-bottom reading order.
- Readers can easily locate where a name was introduced.
- Reduces certain circular dependencies and simplifies initialization rules.
- The parser or semantic analyzer can report errors immediately at the usage site.

Trade-offs:

- Authors must order declarations according to dependencies.
- Some mutually recursive structures or graph models are hard to express directly.
- Moving a declaration can invalidate many references.

This policy suits sequential configuration DSLs, simple scripting languages, or DSLs that want declaration order explicit.

### 3.2. Allow Forward References

Under this policy, a name can be used before its declaration site if the corresponding declaration exists within an allowed scope.

~~~text
let total = subtotal + tax
let tax = subtotal * taxRate
let subtotal = 100
let taxRate = 0.1
~~~

The resolver must examine the entire relevant declaration region or use a pre-declaration mechanism. Authors can organize programs by conceptual group instead of forcing source order to match dependency order.

Advantages:

- Allows structuring source in a way natural to the business domain.
- Supports mutually referencing relationships.
- Reduces manual ordering by dependency.
- Useful for DSLs describing graphs, schemas, workflows, or rules.

Trade-offs:

- Requires multi-step name resolution or a complete declaration table.
- Scope and duplicate-name rules must be clearly specified.
- Can create circular dependencies or invalid references only detected after collecting declarations.
- Readers need tooling support to jump to definitions.

### 3.3. Conditional Allowance by Declaration Kind

A DSL can combine both policies:

| Name Kind | Illustrative Policy |
|---|---|
| Local variables in a block | Must be declared before use |
| Module-level functions | Can be forward-referenced |
| Data types | Can be forward-declared to support recursive types |
| Workflow steps | Can be forward-referenced within the same pipeline |
| External resources | Must be imported or declared in scope |
| Environment variables | Must be declared in schema or provided by runtime |

A hybrid policy can accurately reflect the domain's nature, but it must be clearly documented. If two constructs look similar yet follow different rules, diagnostics and IDEs should help authors recognize the difference.

## 4. Name Resolution with Forward References

To handle forward references, the compiler or interpreter must know which entity a name refers to. A common workflow includes:

1. Read the source structure and build an AST.
2. Collect declarations in the necessary scopes.
3. Build a symbol table containing names, symbol kinds, types, and declaration locations.
4. Traverse nodes containing references and look up matching symbols.
5. Check scope, access permissions, symbol kind, and type compatibility.
6. Record bindings from reference nodes to symbols or definition nodes.
7. Report errors for non-existent, ambiguous, or disallowed references at that site.

High-level diagram:

~~~mermaid
flowchart TD
    A[DSL Source] --> B[Parser]
    B --> C[AST]
    C --> D[Collect declarations]
    D --> E[Symbol table]
    C --> F[Collect references]
    E --> G[Name resolution]
    F --> G
    G --> H{Matching symbol found?}
    H -->|Yes| I[Bind reference]
    H -->|No| J[Diagnostic]
    I --> K[Type checking and semantic analysis]
~~~

For example, with the pipeline:

~~~text
pipeline "build" {
    step test {
        after compile
    }

    step compile {
        command "gradle build"
    }
}
~~~

During declaration collection, the resolver adds `test` and `compile` to the symbol table. When processing the `after compile` relationship, `compile` is already in the table, so the reference is bound to the symbol for the `compile` step.

## 5. Symbol Table and Declaration Information

The **symbol table** is the data structure storing information about names declared in the program. A symbol entry typically includes:

- Identifier name.
- Symbol kind: variable, function, type, resource, step, or rule.
- Data type or signature, if applicable.
- Containing scope.
- Declaration location in source.
- Declaration and definition status.
- Link to the corresponding AST node or domain model.
- Visibility, module, or namespace information.

Example symbol table for a pipeline:

| Name | Kind | Scope | Declaration Location | Status |
|---|---|---|---|---|
| build | Step | pipeline build | line 7 | Defined |
| test | Step | pipeline build | line 2 | Defined |
| package | Step | pipeline build | line 11 | Defined |

When encountering a reference `compile`, the resolver searches for a symbol named `compile` in the `pipeline build` scope. If absent, it may search parent scopes under lexical scope rules or report an error if step names are looked up only within the current pipeline.

### 5.1. Distinguishing Symbols from Runtime Values

A symbol table used during semantic analysis does not necessarily hold runtime values. For example, given the declaration:

~~~text
let price: Decimal = loadPrice()
~~~

The symbol table can record that `price` has type `Decimal` and a declaration location, even though the actual value is computed only at runtime. Name resolution identifies the symbol; expression evaluation determines the value.

Separating these two layers allows handling forward references without executing the program during name analysis.

## 6. Single-Pass and Multi-Pass Resolution

### 6.1. Single-Pass Resolution

For a DSL requiring declaration before use, the compiler can traverse the source from top to bottom. When encountering a declaration, it adds the symbol to the table; when encountering a reference, it looks it up immediately.

Pseudocode:

~~~text
symbols = new SymbolTable()

for declaration in sourceOrder:
    registerDeclaration(declaration, symbols)

    for reference in referencesOf(declaration):
        resolveUsingVisibleSymbols(reference, symbols)
~~~

A concrete implementation might register a declaration before processing the body of that declaration itself. The essential point is that a reference sees only symbols already brought into scope by ordering rules.

The advantage is simplicity and early error detection. The limitation is awkwardness with forward references and mutual relationships.

### 6.2. Multi-Pass Resolution

With forward references, a common approach splits processing into multiple passes:

**Pass 1 — Collect declarations:** traverse scopes and register names, symbol kinds, signatures, or preliminary types.

**Pass 2 — Resolve references:** traverse the AST, look up each name in the symbol table, and create bindings.

**Pass 3 — Semantic checking:** check types, argument counts, domain rules, dependency validity, and other constraints.

Example pseudocode:

~~~text
symbols = new SymbolTable()

for declaration in allDeclarations:
    symbols.declare(
        name = declaration.name,
        kind = declaration.kind,
        signature = declaration.signature,
        sourceSpan = declaration.span
    )

for reference in allReferences:
    symbol = symbols.lookup(reference.name, reference.scope)
    if symbol is missing:
        reportUndefinedName(reference)
    else:
        reference.bindTo(symbol)

for node in semanticNodes:
    validateSemantics(node)
~~~

The first pass does not necessarily need to know every final type. For mutually dependent types, the compiler may need to create placeholder symbols and resolve types later. The number of passes depends on the complexity of the DSL.

### 6.3. Comparison

| Criterion | Single-Pass in Source Order | Multi-Pass |
|---|---|---|
| Forward references | Usually not directly supported | Conveniently supported |
| Implementation structure | Simpler | Additional phases and state |
| Error detection | Can report immediately | Some errors reported after declaration collection |
| Mutual relationships | Hard to express | Can be supported via placeholders and resolution |
| Applicability | Sequential DSLs, simple rules | DSLs with many references, modules, or graphs |

## 7. Hoisting and Forward Declarations

Two mechanisms often mentioned in connection with forward references are **hoisting** and **forward declarations**.

### 7.1. Hoisting

Hoisting is a language rule under which certain declarations are treated as effective from the beginning of their scope, even if written lower in the source. Depending on the language, this may apply to function declarations, types, or certain variable kinds.

Illustrative example:

~~~text
runReport()

function runReport() {
    print "Report ready"
}
~~~

If the DSL hoists function declarations within a module, the `runReport` call at the top of the file can resolve to the function defined below.

Hoisting does not mean every declaration body is executed early. It usually changes only when a name enters scope or how the compiler collects declarations. Value initialization still follows its own rules.

### 7.2. Forward Declaration

A forward declaration declares the name and contract of an entity before its full definition appears.

~~~text
declare function calculate(value: Decimal): Decimal

function run() {
    let result = calculate(10.5)
}

function calculate(value: Decimal): Decimal {
    return value * 1.1
}
~~~

The `calculate` call is checked against the declared signature. When the compiler encounters the definition, it checks whether the body matches the signature.

Forward declarations can be helpful when:

- Two functions call each other.
- Modules depend on each other's interfaces.
- A DSL needs to separate contracts from implementations.
- A type is referenced before its fields or methods are fully defined.

### 7.3. Distinction

| Mechanism | Nature |
|---|---|
| Forward reference | A usage site of a name appears before the declaration/definition site |
| Hoisting | A rule making a declaration effective earlier in its scope |
| Forward declaration | Declaring name and contract ahead of time, with the full definition placed later |

Hoisting is a language policy; a forward declaration is a specific declaration construct; a forward reference is the situation of using a name before its declaration location. They can work together, though they are not synonymous.

## 8. Forward References in Nested Scopes

Name resolution must consider both declaration order and scope. A name declared in one scope is not necessarily visible everywhere.

For example:

~~~text
let rate = 0.1

scope {
    let total = subtotal * rate
    let subtotal = 100
}
~~~

If the DSL allows forward references within a block, `subtotal` is found in that `scope`. `rate` is found in the parent scope if lexical scoping allows upward lookup.

However, referencing a name declared only inside a child block from the outside is usually invalid:

~~~text
scope {
    let internalLimit = 10
}

use internalLimit
~~~

Even if the DSL permits forward references, that does not automatically expand visibility outside the declaring scope. Ordering rules and scoping rules are two separate axes:

- **Ordering** determines whether a name can be used before its declaration site.
- **Scope** determines which locations have visibility to that name.

A resolver must enforce both. It must never find a symbol anywhere in a file and treat every reference to it as valid.

## 9. Cross-Module and Cross-Namespace References

Large DSLs can split programs into modules. One module can reference types, functions, or resources declared in another module.

For example:

~~~text
module billing {
    import customer.Customer

    function invoiceFor(customer: Customer): Invoice {
        ...
    }
}
~~~

If the `customer` module is processed after `billing`, the compiler can still resolve `Customer` if it collects module interfaces or exported symbols before checking program bodies.

A common workflow:

1. Identify modules and namespaces.
2. Read imports and exports.
3. Collect public symbols of each module.
4. Build the name environment for consuming modules.
5. Resolve references in module bodies.
6. Check visibility and access permissions.

### 9.1. Qualified Names and Short Names

If multiple modules export the same name `Customer`, the short name can be ambiguous. The DSL needs to specify:

- Are qualified names like `customer.Customer` mandatory?
- Can imports define aliases?
- Are importing two same-named symbols rejected?
- Does import order affect name selection?

Example with aliases:

~~~text
import customer.Customer as Buyer
import crm.Customer as CRMCustomer
~~~

Forward references must not bypass namespace rules. A name may only be resolved within the set of symbols the current module is permitted to see.

### 9.2. Module Dependency Cycles

If module A imports B and B imports A, the system has a dependency cycle. This is not necessarily always wrong, but it must be explicitly supported. Interface-level cycles might be allowed while value-initialization cycles are forbidden; or modules might be required to be reorganized to eliminate circular dependencies.

## 10. Recursive Functions and Mutual Definitions

Forward references play an important role when defining mutually calling functions.

Example of two functions checking even and odd numbers:

~~~text
function isEven(n: Integer): Boolean {
    if n == 0 {
        return true
    }
    return isOdd(n - 1)
}

function isOdd(n: Integer): Boolean {
    if n == 0 {
        return false
    }
    return isEven(n - 1)
}
~~~

Inside the body of `isEven`, the name `isOdd` appears before `isOdd` is defined. Conversely, `isOdd` also references `isEven`. This is **mutual recursion**.

If the DSL only allows calling previously defined functions, these two functions are hard to write directly as above. Forward declarations can be used:

~~~text
declare function isEven(n: Integer): Boolean
declare function isOdd(n: Integer): Boolean

function isEven(n: Integer): Boolean {
    ...
}

function isOdd(n: Integer): Boolean {
    ...
}
~~~

Alternatively, the compiler can collect signatures of all functions in the module before checking function bodies. Then both names already exist in the symbol table prior to the call resolution phase.

Allowing forward references does not mean all recursion is valid. The compiler still needs to check signatures, return types, termination if required by the DSL, and runtime resource limits.

## 11. Forward Type References

Data types can reference one another, especially in trees, graphs, or relationships between entities.

For example:

~~~text
type Employee {
    name: String
    manager: Employee?
    reports: List<Employee>
}
~~~

`Employee` references itself. This is a recursive type. A mutually recursive example:

~~~text
type Author {
    books: List<Book>
}

type Book {
    authors: List<Author>
}
~~~

`Author` references `Book` before `Book` is defined; `Book` references `Author` in turn. The DSL needs to allow types to be declared in the same group before fully checking fields.

One way to handle this:

1. Register the names `Author` and `Book` as incomplete type symbols.
2. Parse fields and record type references.
3. Resolve references to the corresponding symbols.
4. Check field types, nullability, generics, and constraints.
5. Finalize the type definitions.

In some DSLs, recursive types require an indirection such as a reference or collection. If a type has an infinite direct value size, the system may need to reject it or require a form of indirection.

## 12. Forward References in Configuration and Workflow DSLs

Forward references do not only appear in general-purpose programming languages. They are especially natural in DSLs describing relationships.

### 12.1. Pipeline Dependencies

~~~text
pipeline "release" {
    step deploy {
        command "deploy.sh"
        after package
    }

    step package {
        command "build-package.sh"
        after test
    }

    step test {
        command "run-tests.sh"
        after compile
    }

    step compile {
        command "compile.sh"
    }
}
~~~

Steps are written in groups or in an order of importance to the reader. The resolver collects all step names, then links dependencies. After resolution, the engine can construct the graph:

~~~mermaid
flowchart LR
    A[compile] --> B[test]
    B --> C[package]
    C --> D[deploy]
~~~

If `package` references a non-existent `test`, the error should be reported at the `after test` reference. If the graph has a cycle, that is a semantic error distinct from a non-existent name.

### 12.2. Resource References

An infrastructure DSL can allow a service to reference a network declared later:

~~~text
service "orders" {
    network = "backend"
}

network "backend" {
    cidr = "10.20.0.0/16"
}
~~~

If the DSL supports forward references within a file or module scope, the service can bind to the network after collecting resources. However, resource kind, visibility, unique names, and dependency rules must be checked.

### 12.3. Environment Variable References

A configuration DSL can reference a variable declared later:

~~~text
service "api" {
    port = API_PORT
}

variable API_PORT: Integer = 8080
~~~

Resolution rules may allow variables across the entire module or only previously declared variables. If a variable can be provided from the external environment, the compiler needs to distinguish internal symbols from external symbols and determine when actual values are supplied.

## 13. Circular Dependencies and Forward References

When forward references are permitted, a program can form a dependency graph. A single reference is not necessarily a problem; what must be examined is whether the overall graph contains a cycle.

For example:

~~~text
let a = b + 1
let b = c + 1
let c = 10
~~~

The dependency graph is `a -> b -> c`. If declarations are pure expressions and can be evaluated in dependency order, the compiler can compute `c` first, then `b` and `a`.

Cycle example:

~~~text
let a = b + 1
let b = a + 1
~~~

Here `a` depends on `b` and `b` depends on `a`. For ordinary value declarations, this can be a circular dependency or uninitialized value error. However, in languages supporting recursive definitions or lazy evaluation, cycles can have meaning if carefully specified.

### 13.1. Distinguishing Circular References from Valid Recursion

Not every cycle is an error:

- Two functions can call each other and be supported via mutual recursion.
- Two types can reference each other through references or collections.
- Two eager initialization values can be mutually dependent and uncomputable.
- Two modules can have an import cycle yet remain valid if interfaces are processed first.

Therefore, cycle checking must consider node kinds and edge kinds in the graph. A cycle between function symbols does not have the same meaning as a cycle between eager value initializers.

### 13.2. Detecting Cycles in a Dependency Graph

For a directed dependency graph, DFS or topological sorting algorithms can be used to detect cycles. If the graph is acyclic, a topological ordering provides a valid processing order.

~~~text
dependencies = buildDependencyGraph(declarations)

if hasCycle(dependencies):
    reportCircularDependency(cyclePath)
else:
    order = topologicalSort(dependencies)
    evaluateDeclarations(order)
~~~

A good message should display the cycle path, for example:

~~~text
Circular value dependency:
a -> b -> c -> a
~~~

For large graphs, diagnostics can point to each declaration and reference location forming the cycle.

## 14. Value Initialization and Evaluation Time

Allowing forward references does not by itself decide when initializer expressions are computed. Distinguish:

- **Name resolution time:** determines which symbol a reference points to.
- **Type checking time:** determines whether an expression is compatible with the required type.
- **Evaluation time:** computes the value of an expression.
- **Initialization time:** creates the actual runtime state or object.

For example:

~~~text
let result = calculate(input)
let input = loadInput()
~~~

The compiler can resolve the names `calculate` and `input` by pre-collecting declarations. Yet if the DSL uses eager initialization in source order, `result` could still be evaluated when `input` has not been initialized. This produces an error distinct from an undefined name error.

A DSL can choose to:

- Initialize in source order and reject reading uninitialized values.
- Compute in dependency graph order if initializers are pure and acyclic.
- Use lazy evaluation to compute only when the value is requested.
- Separate declaration and initialization phases so all symbols exist before evaluation.

The policy must be consistent and provide separate diagnostics for uninitialized values, circular dependencies, and undefined names.

## 15. Shadowing and Duplicate-Name Rules

Forward references can complicate name lookup when the same name appears across multiple scopes.

For example:

~~~text
let status = "global"

scope {
    use status
    let status = "local"
}
~~~

If the DSL allows forward references and applies lexical scope, the `status` reference inside the block may point to the local declaration even though it appears afterward. If the DSL applies a declare-before-use rule, the reference may point to `status` in the parent scope or be rejected depending on policy.

This is why it is necessary to specify clearly:

- Does a local name shadow a name in a parent scope?
- Is a local declaration effective from the beginning of the block or from the declaration site?
- Are two declarations with the same name in the same scope rejected?
- Does a name declared multiple times in conditional branches create the same symbol?

Example of duplicate declaration:

~~~text
let timeout = 10
let timeout = 20
~~~

If the DSL forbids redeclaration within the same scope, the resolver must report a duplicate declaration error, even if an earlier reference resolved to one of the two declarations.

## 16. Undefined Names and Ambiguous References

After collecting declarations, a reference can fall into one of these cases:

1. Exactly one matching symbol is found.
2. No symbol is found.
3. Multiple matching symbols are found.
4. A symbol is found, but of the wrong kind.
5. A symbol is found outside accessible scope.
6. A declaration is found, but the required definition is missing.

Example of a non-existent name:

~~~text
step deploy {
    after package
}
~~~

when there is no `package` step in the pipeline.

Example of ambiguity:

~~~text
import billing.Customer
import crm.Customer

let owner: Customer
~~~

If both modules export `Customer` and the DSL has no precedence rule, the name `Customer` is ambiguous. The author must use a qualified name or alias.

Example of wrong kind:

~~~text
let result = Customer
~~~

If `Customer` is a type name yet this position requires a value, finding the symbol is not enough. The resolver or semantic analyzer must check symbol kind.

## 17. Error Messages for Forward References

Diagnostics should distinguish different causes. A generic message like "Name error" does not help the author know whether a name is undeclared, out of scope, or declared without a definition.

Example message:

~~~text
pipeline.dsl:4:15
Unknown step 'package'.
No step named 'package' is declared in pipeline 'release'.
~~~

Case where a declaration exists but forward use is disallowed:

~~~text
config.dsl:2:14
Variable 'region' is used before its declaration.
Declare 'region' before this expression or move the declaration above this line.
~~~

Case where a declaration exists without a definition:

~~~text
rules.dsl:8:5
Function 'calculateTax' was declared but has no definition in this module.
~~~

Ambiguity case:

~~~text
module.dsl:12:10
Reference to 'Customer' is ambiguous.
Candidates:
  - billing.Customer
  - crm.Customer
Use a qualified name or import an alias.
~~~

A helpful diagnostic typically includes the reference location, the searched name, the lookup scope, the nearest declaration location if any, and an appropriate fix suggestion. If the name is declared below, an IDE can provide a navigation link to the declaration.

## 18. Designing a Name Resolution Algorithm

A name resolver for a DSL with forward references can be organized into the following phases:

### Step 1: Create Scopes

Create scopes for modules, classes, pipelines, functions, or blocks according to AST structure. Each scope has a link to its parent scope and its own symbol table.

### Step 2: Collect Declarations

Traverse declarations in scopes where forward references are allowed. For each declaration, create a symbol and check for name duplicates. If needed, create the symbol in a declared-but-not-defined state.

### Step 3: Process Namespaces and Imports

Bring exported or imported symbols into the appropriate name environments. Check aliases, visibility, and conflicts.

### Step 4: Resolve References

Traverse nodes that use names. Look up according to the specified scope order, such as local scope first and then parent scopes. For qualified names, resolve segment by segment according to namespaces.

### Step 5: Check Symbol Kind

Ensure the usage site requires the right kind: expressions need values, calls need callables, annotations need types, and dependencies need appropriate steps or resources.

### Step 6: Check Definitions and Dependencies

For symbols requiring a definition, verify that the definition exists. For initializers or dependency graphs, check cycles according to the DSL's policy.

### Step 7: Attach Bindings and Diagnostics

Store bindings from reference nodes to symbols. When resolution fails, create a diagnostic with a source span. When resolution succeeds, type checking and code generation phases can use this binding instead of re-looking up names from scratch.

General pseudocode:

~~~text
buildScopes(ast)

for scope in scopes:
    for declaration in scope.declarations:
        registerSymbol(scope, declaration)

for scope in scopes:
    resolveImports(scope)

for reference in ast.references:
    candidates = lookup(reference.name, reference.scope)
    symbol = selectUniqueCompatibleSymbol(candidates, reference)

    if symbol is missing:
        reportResolutionError(reference, candidates)
    else:
        reference.binding = symbol

validateDefinitions()
validateDependencyCycles()
typeCheck(ast)
~~~

This is a conceptual structure. A compiler can merge some steps or iterate them when types and namespaces depend on each other.

## 19. Considerations Between Parser and Name Resolver

Forward references usually do not require the parser to know whether a name has already been declared. The parser primarily determines syntactic structure and builds the AST. Whether a name exists in scope is the responsibility of semantic analysis.

For example, the parser can accept:

~~~text
after compile
~~~

because `compile` matches the grammar of an identifier. Afterward, the name resolver determines whether `compile` is a step in the current pipeline.

Separating these two responsibilities helps ensure:

- The grammar does not depend on the symbol table.
- The parser can process source when declarations appear later.
- Diagnostics distinguish syntax errors from name resolution errors.
- IDEs can build partial ASTs when source is still incomplete.
- Semantic analysis can apply scope and forward-reference policies without complicating the parser.

Some DSLs may use parsers supporting semantic predicates or symbol-aware parsing, but the cost must be weighed because symbol table changes can affect how parsing behaves. For most DSLs, having the parser build structure first and the name resolver handle bindings afterward is easier to control.

## 20. Type Checking After Name Resolution

Successful resolution only determines which symbol a name points to. It does not yet prove that using that symbol is type-valid.

For example:

~~~text
let retries: Integer = 3
let endpoint: String = "https://example.test"

let result = retries(endpoint)
~~~

If `retries` is an `Integer` variable rather than a function, the name is found yet calling it is the wrong symbol kind. If the name points to a function, the type checker proceeds to check parameter count and types.

With a function forward declaration:

~~~text
declare function calculate(value: Decimal): Decimal

let total = calculate(100)
~~~

The name resolver binds `calculate` to the function symbol. The type checker verifies that argument `100` can be used as `Decimal` according to literal conversion rules. When the definition appears, the compiler checks whether the signature and body are consistent.

Hence, the pipeline usually follows a logical order: resolve names, check symbol kind and type, and then generate code or execute.

## 21. Interaction with Imports, Modules, and Caching

For large DSLs, re-resolving an entire module every time can be time-consuming. A compiler or language server can cache a module's exported symbols. However, the cache must be refreshed whenever declaration files, imports, aliases, or namespace configurations change.

Information that may be needed in the cache:

- Module identifier and version.
- List of exported symbols.
- Symbol types and signatures.
- Visibility and namespace.
- Source locations or navigation metadata.
- Content hash or timestamp affecting the symbol table.

If only a function body changes without changing its signature, some consumers may not need to re-resolve the entire module. If an exported symbol name or type changes, referencing modules need to be re-analyzed.

In an IDE, source may be in an incomplete state. The resolver must be able to represent incomplete symbols or unresolved references without breaking the entire editing experience. As the user keeps typing, resolution results can be updated.

## 22. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Allowing forward references but resolving only in source order | Names appearing later are still reported as non-existent | Collect declarations before resolving |
| Treating every name in a file as visible everywhere | Violates scope and visibility | Resolve within the proper namespace and scope |
| Confusing declaration with definition | A symbol with a signature but no body is treated as complete | Track declared/defined status |
| Not checking duplicate declarations | One name has multiple unclear targets | Detect conflicts while building the symbol table |
| Not detecting dependency cycles | Initializers or workflows may be unprocessable | Analyze graphs by relationship kind |
| Forbidding all cycles | Disallows mutual recursion or valid recursive types | Distinguish valid and invalid cycles |
| Hoisting all declaration kinds | Variables can be read before initialization | Separate visibility timing from initialization timing |
| Letting the parser look up symbols in all cases | Tightly couples grammar and semantic analysis | Separate parsing from name resolution where appropriate |
| Reporting one generic error for all failed references | Hard to fix errors | Distinguish undefined, ambiguous, inaccessible, and undefined definition |
| Symbol table cache without invalidation | Resolver uses stale declaration info | Tie cache to content and dependencies |

## 23. Process for Designing a Forward-Reference Policy

When building a DSL, the policy can be decided in the following sequence:

1. **List symbol kinds:** variables, functions, types, resources, steps, rules, modules, and other name kinds.
2. **Choose policy per kind:** declare-before-use, forward reference, hoisting, or forward declaration.
3. **Define scopes:** which modules, blocks, pipelines, functions, or namespaces allow references.
4. **Determine effective timing:** is a name effective from the declaration site or from the start of the scope?
5. **Separate declaration and definition:** which symbol kinds require two stages?
6. **Design the symbol table:** store name, kind, type, scope, source span, and definition status.
7. **Choose analysis passes:** single-pass, two-pass, or multi-stage semantic analysis.
8. **Define cycles:** which dependency kinds are permitted to recurse and which must be acyclic graphs?
9. **Define initialization:** eager, lazy, source-order, or dependency-graph order?
10. **Define diagnostics:** undefined, ambiguous, inaccessible, duplicate, and declared-but-not-defined.
11. **Document examples:** include valid examples, invalid examples, and mutually referencing cases.

A clear policy helps authors know when they can organize declarations freely and when they must follow ordering. It also helps implementers determine the exact phase responsible for each kind of error.

## 24. Criteria for a Good Forward-Reference Mechanism

A good forward-reference mechanism must ensure authors can predict which names can be used ahead of time, in which scopes, and under what conditions. The compiler must resolve the right symbol, distinguish declarations from definitions, detect ambiguous names, and handle circular dependencies according to the semantics of each declaration kind.

Key questions:

- Which declaration kinds support forward references?
- Is a name effective from the declaration location or from the start of the scope?
- Do forward references cross module or namespace boundaries?
- Can a declaration exist without a definition?
- Can functions or types reference each other mutually?
- In what order are initial values computed?
- Which dependency cycles are valid and which are errors?
- How does the resolver report reference locations and declaration locations?

Forward references help DSLs express relationships and organize source more flexibly, especially for workflows, schemas, recursive functions, and multi-module models. To support them safely, the language must clearly specify scopes, symbol tables, resolution phases, initialization timing, and cycle policies. When those rules are consistent, forward references become a controlled capability of the language rather than a source of ambiguity in programs.
