# Analysis Phases

In a **Domain-Specific Language (DSL)**, a parser verifies that the source conforms to the grammar and produces a structure such as an Abstract Syntax Tree (AST). However, a syntactically valid program can still be semantically invalid: a resource name may not exist, a variable may be used with the wrong type, a workflow step may depend on itself, or a configuration may violate business domain rules.

**Semantic analysis** is the set of analysis steps that determine whether a program is semantically valid according to the DSL's rules. This work is typically divided into multiple **analysis phases**. Each phase focuses on a specific group of questions, uses the results of earlier phases, and enriches the program model with additional information.

For example, a DSL describing a pipeline might have the following source:

~~~text
pipeline "release" {
    step deploy {
        command "deploy.sh"
        after package
    }

    step package {
        command "package.sh"
        after test
    }

    step test {
        command "test.sh"
        after compile
    }

    step compile {
        command "compile.sh"
    }
}
~~~

The parser can build an AST for this snippet because the tokens and block structures are valid. Semantic analysis continues by checking step names, dependency relationships, graph validity, parameter types, access permissions, and workflow-specific rules. Only after these analysis phases can the compiler or runtime use the resolved model.

## 1. Why split semantic analysis into phases?

A DSL program can contain many interrelated kinds of information. Checking everything in a single pass often makes the logic hard to organize, hard to explain, and hard to extend.

Splitting into phases provides several benefits:

- **Separation of concerns:** each phase addresses a specific group of issues, such as name scoping, data types, or control flow.
- **Explicit dependency ordering:** type checking needs to know which symbol a name refers to; dependency checking needs to know which steps have been collected.
- **Result reuse:** the symbol table, type information, and source spans are shared across multiple phases.
- **Clear diagnostics:** errors can be categorized by stage and reported at the appropriate location.
- **Domain extensibility:** a DSL can add business-rule validation phases without requiring the parser to know every constraint.
- **Tooling support:** IDEs, formatters, validators, and compilers can share parts of the same analysis model.

There is no single phase ordering that fits every DSL. A simple configuration DSL may only require name resolution, type checking, and constraint validation. A complex programming or workflow DSL may also need control-flow analysis, data-flow analysis, dependency analysis, effect checking, and execution feasibility checks.

## 2. Position of semantic analysis in the pipeline

A DSL processing pipeline typically consists of the following major stages:

1. Reading source input and handling encoding.
2. Lexical analysis: converting characters into tokens.
3. Parsing: checking the grammar and building an AST.
4. Semantic analysis: resolving names, checking types, and validating constraints.
5. Lowering or building an intermediate representation (IR).
6. Optimization, code generation, or execution.

Overall diagram:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Lexer]
    B --> C[Parser]
    C --> D[AST]
    D --> E[Semantic analysis]
    E --> F{Valid semantics?}
    F -->|No| G[Diagnostics]
    F -->|Yes| H[Typed AST / Semantic model]
    H --> I[IR or domain model]
    I --> J[Optimize / Generate / Execute]
~~~

The parser usually does not need to know whether a variable has been declared or whether a resource exists. It only needs to recognize name and expression structures according to the grammar. Semantic analysis uses information across the entire scope or module to determine the actual meaning of names and enforce higher-level rules.

The boundaries between phases can vary by technology. Some parser generators support semantic actions; some compilers combine name resolution with type checking. Regardless of whether they are implemented together or separately, the logical responsibilities still need to be clearly defined.

## 3. Inputs and outputs of the phases

The common input to semantic analysis is the AST along with source location information. The phases may create or update:

- Scope tree: a tree of name scopes.
- Symbol table: a table of declared symbols.
- Binding: links between reference nodes and symbols.
- Type information: types of expressions, variables, and functions.
- Dependency graph: a graph of relationships between entities.
- Control-flow graph: a graph of control flow.
- Data-flow facts: initialization information, nullability, or known values.
- Diagnostics: errors, warnings, and notes.
- Semantic model or typed AST: an enriched model for downstream stages to consume.

An initial AST node might only contain a name:

~~~text
NameReference("compile")
~~~

After name resolution, the node is bound to a symbol:

~~~text
NameReference
    name: "compile"
    binding: Symbol(id = 17, kind = Step)
~~~

After subsequent checking steps, the semantic model may know which pipeline that symbol belongs to, what type it has, and whether its dependency relationships are valid. This added information prevents the compiler from having to look up names repeatedly in every later stage.

## 4. Phase 1 — Creating scopes and collecting declarations

Before checking a reference, the system needs to know which names are declared and which scopes contain them. The first phase typically builds scopes and collects declarations.

### 4.1. Building the scope tree

A scope is a region in which a group of names is visible and valid. A DSL can have scopes for:

- An entire program or module.
- A pipeline, service, schema, or rule group.
- Functions and parameters.
- Nested blocks.
- Namespaces or packages.

Example:

~~~text
module billing {
    let taxRate = 0.1

    function total(price: Decimal): Decimal {
        let fee = 2
        return price * (1 + taxRate) + fee
    }
}
~~~

This can produce the scope tree:

~~~text
ModuleScope(billing)
├── taxRate
└── FunctionScope(total)
    ├── price
    └── fee
~~~

The function scope can look up names in its parent module scope via lexical scoping. However, the module scope cannot automatically see the `fee` variable, which exists only inside the function.

### 4.2. Collecting symbols

Each declaration is entered into the symbol table with appropriate metadata:

| Field | Purpose |
|---|---|
| Name | Identifier name |
| Kind | Variable, function, type, step, resource, or rule |
| Scope | Scope containing the name |
| Type/signature | Type or signature if already known |
| Source span | Declaration location |
| Visibility | Public, private, or access scope |
| State | Declared, defined, or incomplete state |

For a DSL that supports forward references, this phase can collect all declarations in a scope before resolving references. For a DSL that requires declaration-before-use, the compiler can still build the scope tree, but must retain ordering information to determine from which position a name is in effect.

### 4.3. Checking duplicate declarations

Example:

~~~text
let timeout = 10
let timeout = 20
~~~

If the DSL does not allow redeclaration within the same scope, the declaration collection phase can report a duplicate declaration error. If shadowing is permitted in child scopes, having the same name in a different scope is not necessarily an error.

This phase typically outputs the scope tree and the initial symbol table.

## 5. Phase 2 — Name resolution and reference binding

**Name resolution** determines which symbol each name in the source points to. This step turns textual names into concrete bindings in the semantic model.

Example:

~~~text
let subtotal: Decimal = 100
let taxRate: Decimal = 0.1
let total = subtotal * (1 + taxRate)
~~~

The `subtotal` and `taxRate` nodes in the expression are resolved to their corresponding symbols.

### 5.1. Lookup rules

With lexical scoping, the resolver typically searches from the innermost scope outward to parent scopes:

1. Search for the name in the current scope.
2. If not found, search in the parent scope.
3. Continue up to the module or global scope.
4. If still not found, report an undefined name error.

If namespaces or modules exist, the resolver must also consider imports, aliases, visibility, and qualified names.

### 5.2. Checking symbol kind

Finding a name does not mean it is being used properly. A function call expression requires a callable symbol; an annotation requires a type symbol; a dependency requires an appropriate step or resource.

Example:

~~~text
let retries: Integer = 3
let result = retries()
~~~

The name `retries` exists, but it is an `Integer` variable, not a function. The semantic analyzer needs to report an error for calling a non-callable value.

### 5.3. Forward references

If the DSL allows referencing before declaration, name resolution generally needs to collect declarations first and resolve references afterward. If the DSL forbids it, the resolver must check source order or when a symbol becomes active.

### 5.4. Missing or ambiguous references

Common errors:

- Undefined name: no matching symbol exists.
- Ambiguous reference: multiple symbols match equally.
- Inaccessible symbol: the symbol exists, but access is not permitted.
- Wrong symbol kind: the name exists, but is the wrong kind for the usage site.
- Missing definition: a declaration exists, but a required definition is missing.

The output of this phase is bindings from reference nodes to symbols, or diagnostics if resolution fails.

## 6. Phase 3 — Type resolution and type checking

Once the system knows which symbol each name points to, it can verify whether expressions use types according to the rules.

### 6.1. Assigning types to expressions

Given the expression:

~~~text
let quantity: Integer = 3
let unitPrice: Decimal = 12.5
let total: Decimal = quantity * unitPrice
~~~

The type checker determines:

- `quantity` has type `Integer`.
- `unitPrice` has type `Decimal`.
- Multiplying `Integer` by `Decimal` is allowed via numeric promotion if the DSL defines that rule.
- The result has type `Decimal` and is compatible with the type of `total`.

A typing judgment is commonly notated as:

\[
\Gamma \vdash e : T
\]

Where \(\Gamma\) is the type environment, \(e\) is the expression, and \(T\) is the inferred type.

### 6.2. Checking operators

Each operator has rules for operand types and result type. For example:

| Operator | Operand types | Result type |
|---|---|---|
| Arithmetic `+` | `Integer`, `Decimal` per promotion | Numeric type per rules |
| `and` | `Boolean`, `Boolean` | `Boolean` |
| `<` | Two comparable types | `Boolean` |
| `contains` | `Collection<T>` and `T` | `Boolean` |
| `*` | Supported numeric types | Numeric type per promotion |

If an author applies `and` to an integer, the checker should reject it rather than implicitly converting an integer to a boolean if the DSL does not define that coercion.

### 6.3. Checking function calls

Given the call:

~~~text
calculateTax(order.total, customer.region)
~~~

The type checker needs to confirm:

- The name `calculateTax` resolved to a function symbol.
- The argument count is correct.
- Each argument's type is compatible with the corresponding parameter.
- The result type matches the usage context.
- Any generic constraints or overloads are resolved unambiguously.

### 6.4. Type inference

A DSL may allow omitting explicit type annotations:

~~~text
let count = 3
let label = "ready"
~~~

The compiler infers `count` as `Integer` and `label` as `String`. Type inference often needs to coordinate with expression checking and may have to iterate if the type of one declaration depends on another.

### 6.5. Checking generic types and variance

For `List<T>`, `Map<K,V>`, or `Function<A,B>`, the checker must apply generic compatibility rules. If the DSL supports covariance, contravariance, or invariance, those rules must be applied consistently across variable assignments, parameter passing, and return values.

The output of the type checking phase consists of types assigned to expression nodes, solved type constraints, and diagnostics for incompatible cases.

## 7. Phase 4 — Checking declarations, signatures, and structural constraints

Some rules are not just about expression types, but about declaration structure or contracts between components.

Examples:

- Does a declared function have exactly one definition?
- Does the definition signature match its forward declaration?
- Does an implemented interface provide all required members?
- Does a schema declare duplicate field names?
- Does a resource have a unique name within its namespace?
- Does a rule have all required conditions and actions?

DSL example:

~~~text
declare function calculate(value: Decimal): Decimal

function calculate(value: Integer): Integer {
    return value
}
~~~

The function names match, but the signatures do not. The declaration/definition checking phase must report this inconsistency. Successful name resolution alone does not guarantee that declaration contracts are satisfied.

## 8. Phase 5 — Checking scope, access permissions, and visibility

Name resolution determines whether a symbol can be found via lookup rules. Access checking determines whether the current location is allowed to use that symbol.

Example:

~~~text
module payment {
    private let secretKey = "..."

    public function charge() {
        ...
    }
}

module report {
    import payment
    use payment.secretKey
}
~~~

If `secretKey` is `private`, the `report` module cannot access it even though the name can be found in module metadata. Conversely, `charge` is `public` and can be used according to the import policy.

Common visibility levels:

- Private: usable only within the declaring scope.
- Internal/module: usable within the module or package.
- Public/exported: usable from other modules.
- Protected: usable in subtypes or inheritance scopes if the DSL has that model.

A configuration DSL might not need a complex visibility system, yet still have rules such as a resource only being referenced within its project, a secret only being usable in authorized environments, or a variable only being valid in the current pipeline.

## 9. Phase 6 — Checking constants and static expressions

Some expressions can be evaluated before execution because they depend only on literals and known constant values. **Constant evaluation** computes such expressions to detect errors early or satisfy constraints requiring static values.

Example:

~~~text
const MAX_RETRIES = 3
const BUFFER_SIZE = 1024 * 8
~~~

The compiler can evaluate `BUFFER_SIZE` to `8192`.

### 9.1. Checking literal values

Some constraints require specific values:

~~~text
array size = 10
port = 8080
timeout = 30s
~~~

If the DSL requires `port` to be a constant in the range 1 to 65535, the compiler can validate this as soon as the value is known.

### 9.2. Expressions that cannot be evaluated statically

~~~text
let port = readEnvironment("PORT")
~~~

This value depends on the runtime environment and therefore cannot be computed at compile time unless the compiler has the corresponding data source. The DSL should distinguish a "not a constant expression" error from a "constant value out of range" error.

### 9.3. Limits and safety

A constant evaluator should bound evaluation depth, execution time, and result size. A recursive expression or massive computation should not cause the compiler to consume unbounded resources. Division by zero, overflow, or invalid type conversions should produce diagnostics according to the DSL's arithmetic policy.

The output can be the computed constant value, static expression metadata, or an error if a context requires a compile-time value that cannot be evaluated.

## 10. Phase 7 — Control-flow checking

For DSLs with functions, conditionals, loops, or branching constructs, semantic analysis may need to analyze execution paths through the program.

Example:

~~~text
function getDiscount(active: Boolean): Decimal {
    if active {
        return 0.1
    }
}
~~~

If the function is required to return a `Decimal` on every path, the `active = false` branch has no return. Control-flow analysis can detect paths that terminate without returning a result.

### 10.1. Control-flow graph

A control-flow graph (CFG) represents basic blocks and possible transition edges:

~~~mermaid
flowchart TD
    A[Entry] --> B{active?}
    B -->|true| C[return 0.1]
    B -->|false| D[Exit without return]
    C --> E[Exit]
    D --> E
~~~

A CFG helps verify:

- Does the function return on all paths?
- Are there any unreachable statements?
- Are `break` or `continue` statements inside valid loops?
- Can one branch fall through into another?
- Does a block have a path that cannot terminate?

### 10.2. Reachability

Example:

~~~text
return 1
log("unreachable")
~~~

If `return` terminates the function, the `log` call afterward can never be executed. The compiler can emit an unreachable code warning.

### 10.3. Return, break, and continue

The DSL must define which contexts allow control-flow statements. `return` can only appear inside a function or designated block; `break` must reside inside a loop or switch; `continue` must have an enclosing loop.

Syntactic checking alone cannot enforce these contextual rules. The parser can recognize the `return` token, but only the semantic analyzer knows whether it appears inside a valid function body.

## 11. Phase 8 — Data-flow analysis

**Data-flow analysis** tracks information about variable values or states across program points. It can determine whether a variable has been initialized before being read, whether a value may be null, or whether a value is still used.

Example:

~~~text
let result: Integer

if condition {
    result = 10
}

print(result)
~~~

If `condition` is false, `result` has not been assigned before being read. Definite-assignment analysis can detect this.

### 11.1. Definite assignment

Definite-assignment analysis checks whether a variable has been assigned on every path leading to a usage point.

~~~mermaid
flowchart TD
    A[Declare result] --> B{condition?}
    B -->|true| C[Assign result = 10]
    B -->|false| D[Skip assignment]
    C --> E[Merge paths]
    D --> E
    E --> F[Read result]
    F --> G[May be uninitialized]
~~~

If the DSL has default initialization, the outcome may differ. Therefore, data-flow analysis must follow the exact initialization rules of the language.

### 11.2. Nullability analysis

A variable with an optional type may hold null:

~~~text
let customer: Customer?
if customer != null {
    print(customer.name)
}
~~~

In the true branch, the analyzer can infer that `customer` is non-null. If `customer.name` is accessed outside the conditional, the system must check again because the value may be null.

### 11.3. Constant propagation and liveness

Data-flow analysis can also track known constant values or which variables are still needed:

~~~text
let limit = 10
let next = limit + 1
~~~

If `limit` does not change, the compiler can propagate the value `10` into the subsequent expression. Liveness analysis determines where variables are still used, supporting optimization or unused-variable warnings.

These analyses may belong to extended semantic analysis or later optimization passes, depending on compiler architecture. It is important to distinguish checks required for program validity from analyses intended for optimization.

## 12. Phase 9 — Checking domain relationships and dependencies

This phase is especially important for DSLs because many domain constraints cannot be fully expressed via grammar or general-purpose data types.

### 12.1. Checking the dependency graph

Given a workflow:

~~~text
step deploy { after package }
step package { after test }
step test { after compile }
step compile { }
~~~

The semantic analyzer builds a dependency graph and checks:

- Does every referenced step name exist?
- Does any step depend on itself?
- Are there any cycles?
- Is there a dependency on a step belonging to another pipeline?
- Are there any relationships forbidden by domain policy?

If the workflow requires a DAG, topological sort can determine execution order. If a cycle exists, the analyzer should report the cycle path.

### 12.2. Checking resources

An infrastructure DSL might describe:

~~~text
service "api" {
    replicas = 3
    memory = "512Mi"
    network = "backend"
}
~~~

Domain checks may include:

- `replicas` must be greater than 0.
- `memory` must be within supported limits.
- The `backend` network must exist and have an appropriate type.
- A service must not reference resources in another project without permission.
- Total resources must not exceed the configured budget if the DSL enforces such a rule.

### 12.3. Checking business rules

An order-pricing DSL might require:

~~~text
discountRate >= 0 and discountRate <= 1
quantity > 0
currency == order.currency
~~~

These expressions may parse and type-check cleanly, yet still must be evaluated against business rules. The domain validation phase confirms that the model satisfies these invariants.

## 13. Phase 10 — Checking executability and effects

A program can be valid in syntax, names, and types yet still be unexecutable under the DSL's policies.

Examples:

- A workflow requires a secret that has not been provided.
- A rule invokes a capability disallowed by the environment.
- A service requests an unsupported deployment region.
- A file-writing action targets a path outside the sandbox.
- A transaction contains an operation disallowed in read-only mode.

These checks may require information from runtime configuration, the deployment environment, or a capability registry. Therefore, it is necessary to distinguish:

- **Static semantic validation:** checkable from source, schemas, and known metadata.
- **Environment validation:** requires knowledge of the target environment or deployment configuration.
- **Runtime validation:** can only be confirmed when the program runs or when actual data arrives.

A runtime error should never be mislabeled as a parser error. Diagnostics should indicate the phase and condition under which the error was detected.

## 14. Phase 11 — Building a typed AST or semantic model

After all required checks complete, the compiler can construct a model richer than the original AST.

Example AST:

~~~text
BinaryExpression(
    NameReference("quantity"),
    "*",
    NameReference("unitPrice")
)
~~~

Typed AST:

~~~text
BinaryExpression
    operator: Multiply
    left:
        NameReference
            symbol: quantity#12
            type: Integer
    right:
        NameReference
            symbol: unitPrice#13
            type: Decimal
    resultType: Decimal
~~~

A typed AST can contain:

- Resolved symbol bindings.
- Types of each node.
- Operator result types.
- Implicitly inserted type conversions.
- Evaluated constant values.
- Source spans and diagnostics.
- Dependency or control-flow metadata.

Lowering and code generation steps can use this information to avoid repeating name and type analysis.

Modifying the original AST is not mandatory. Some architectures build a separate semantic model or store annotations externally to keep the syntax tree immutable.

## 15. Dependency ordering between phases

A typical phase sequence:

1. Build scopes and collect declarations.
2. Resolve imports, namespaces, and names.
3. Check declarations/definitions and visibility.
4. Perform type checking and type inference.
5. Perform constant evaluation and compile-time constraint checks.
6. Perform control-flow and data-flow analysis.
7. Perform domain-specific validation.
8. Perform environment-based executability checks.
9. Produce a typed AST or semantic model for lowering.

Illustrative dependency diagram:

~~~mermaid
flowchart TD
    A[AST] --> B[Scope and declaration collection]
    B --> C[Name resolution]
    C --> D[Visibility and declaration checks]
    C --> E[Type checking]
    D --> E
    E --> F[Constant evaluation]
    E --> G[Control-flow analysis]
    E --> H[Data-flow analysis]
    F --> I[Domain validation]
    G --> I
    H --> I
    I --> J[Environment checks]
    J --> K[Typed AST / Semantic model]
~~~

This is a reference model, not a rigid schedule. For instance, some domain checks must run before type inference; some constant expressions require known types; data-flow analysis requires a CFG; a configuration DSL might not have a CFG at all. The compiler can merge, split, or iterate phases depending on data dependencies.

## 16. Single-pass, multi-pass, and iterative processing

### 16.1. Single-pass

Single-pass is suitable when:

- Declarations must appear before use.
- There are no complex mutual dependencies.
- Types and semantics can be determined immediately at the point of reading.
- No global analysis is required.

Its advantages are simplicity and memory efficiency. Its disadvantage is difficulty supporting forward references, mutually dependent inference, or relationship graphs.

### 16.2. Multi-pass

Multi-pass is commonly used when the compiler needs to know all declarations before resolving or type-checking:

~~~text
pass 1: buildScopes()
pass 2: collectDeclarations()
pass 3: resolveReferences()
pass 4: inferAndCheckTypes()
pass 5: validateControlAndDataFlow()
pass 6: validateDomainRules()
~~~

Each pass has clear inputs and outputs, making testing and debugging easier. In exchange, node state, symbols, and diagnostics must be managed across passes.

### 16.3. Iterative or fixed-point analysis

Some information stabilizes only after multiple propagation rounds. For example, type inference across mutually dependent declarations or data-flow analysis on a CFG may need to iterate until no further changes occur.

Data-flow pseudocode:

~~~text
initializeFacts()
changed = true

while changed:
    changed = false

    for block in controlFlowGraph:
        newFacts = transfer(block, incomingFacts(block))

        if newFacts != oldFacts(block):
            updateFacts(block, newFacts)
            changed = true
~~~

The termination condition is that the fact set remains unchanged across an entire pass. To guarantee termination, the data domain and fact-merging operations must have suitable mathematical properties; in practice, widening or iteration bounds may be needed for complex analyses.

## 17. Diagnostics and error management across phases

A useful semantic analyzer must produce understandable errors and continue analyzing whenever possible. If one phase fails, subsequent phases need to know which nodes lack reliable information.

### 17.1. Categorizing diagnostics

| Phase | Example error or warning |
|---|---|
| Declaration collection | Duplicate declared name |
| Name resolution | Undefined or ambiguous name |
| Type checking | Assigning `Decimal` to `Boolean` |
| Visibility | Accessing a `private` symbol |
| Constant evaluation | Division by zero in constant expression |
| Control flow | Function missing `return` on a branch |
| Data flow | Reading a possibly uninitialized variable |
| Domain validation | Workflow contains a dependency cycle |
| Environment validation | Missing capability or secret |

### 17.2. Error types and error nodes

When name resolution fails, the compiler can assign an `ErrorType` or `ErrorSymbol` to the node so later phases can continue without generating a cascade of spurious errors.

Example:

~~~text
let result = missingName + 1
~~~

The name resolution phase reports that `missingName` does not exist. The type checker can mark that node as `ErrorType` and avoid emitting redundant errors like "cannot add `ErrorType` and `Integer`" when the second error adds no new insight.

### 17.3. Source locations and error linking

Diagnostics should retain the source span of the referencing node and may include the related declaration's location. A duplicate declaration error can point to the second declaration and note the location of the first declaration.

### 17.4. Severity levels

The compiler can classify diagnostics as:

- Error: the program cannot be accepted.
- Warning: the program is valid, but likely erroneous or hard to maintain.
- Info/Hint: helpful guidance for the user.

A DSL may allow configuring warning levels, but should not downgrade errors that violate safety invariants into warnings if doing so causes the runtime to receive an invalid model.

## 18. Comprehensive example: analysis phases for a workflow DSL

Consider the source:

~~~text
pipeline "release" {
    variable retries: Integer = 3

    step deploy {
        command "deploy.sh"
        after package
        retry retries
    }

    step package {
        command "package.sh"
        after test
    }

    step test {
        command "test.sh"
        after compile
    }

    step compile {
        command "compile.sh"
    }
}
~~~

### Phase 1: Declaration collection

Create the pipeline `release` scope and register the variable `retries` along with the four steps `deploy`, `package`, `test`, and `compile`.

### Phase 2: Name resolution

Resolve `retries` in `retry retries` to the variable symbol. Resolve `package`, `test`, and `compile` in the `after` clauses to their corresponding step symbols.

### Phase 3: Type checking

Verify that `retries` is an `Integer` and that the `retry` parameter requires a positive `Integer`. Verify that `command` receives a `String` if the DSL defines `command` as taking a string.

### Phase 4: Domain relationship checking

Build the edges:

~~~text
compile -> test
test -> package
package -> deploy
~~~

Confirm that all steps exist, there are no self-dependencies, and the graph contains no cycles.

### Phase 5: Static value checking

`retries` has the constant value `3`. If `retry` requires a value between 0 and 10, the condition is satisfied.

### Phase 6: Building the semantic model

The final model can contain the resolved `Step` objects, dependency graph, retry count, and commands. The runtime does not need to look up `package` or `compile` by name in the source again.

If `after package` is changed to `after publish`, an undefined step error is caught during name resolution. If the names are kept valid but a dependency cycle is introduced, the error is caught during domain validation. Even though both relate to dependencies, they belong to different phases.

## 19. Comprehensive example: checking a service configuration DSL

Consider:

~~~text
environment "production" {
    service "orders-api" {
        image = "orders:2.4"
        replicas = 3
        memory = "512Mi"
        network = "backend"
    }

    network "backend" {
        cidr = "10.20.0.0/16"
    }
}
~~~

The phases executed may include:

- **Declaration collection:** register the environment, service, and network.
- **Name resolution:** resolve the `backend` network in the service attribute.
- **Type checking:** verify `replicas` is `Integer`, `memory` is `MemorySize` per the DSL type system, and `image` is `String`.
- **Constant evaluation:** compute static values such as `replicas`.
- **Domain validation:** `replicas` must be greater than 0; `memory` must be within limits; CIDR must be valid; `network` must belong to the same environment.
- **Environment validation:** check whether the image can be pulled from the registry and whether the environment has the corresponding deployment capability if that information is available.

Source code may parse successfully yet fail in a later phase. For example, `replicas = 0` has a valid `Integer` type but violates a service invariant. Similarly, `network` may have a valid name yet lie outside the environment the service is permitted to use.

## 20. Optimizing and organizing phase performance

For large programs, semantic analysis can be time-consuming. Several organizational principles apply:

- Use symbol tables and scope trees with efficient lookup structures.
- Store resolved bindings to avoid repeated name lookups.
- Cache module type information and metadata whenever dependency invalidation can be tracked.
- Run only the phases dependent on changed source regions when supporting incremental analysis.
- Use stable source spans and node identities to update diagnostics.
- Separate mandatory checks from optional analyses meant for optimization.
- Bound resources for constant evaluation and graph analysis.

### 20.1. Incremental semantic analysis

IDEs frequently re-analyze while the user types. Instead of re-running every phase across the entire project, a language server can determine which scopes, symbols, or modules are affected by an edit.

Examples:

- Editing a literal inside a function body may only require type checking and related analysis within that function.
- Renaming an exported symbol may affect every module that imports that symbol.
- Changing a function parameter type may require re-type-checking calls across multiple files.
- Changing a dependency in a workflow may require rebuilding only the affected subgraph.

Incremental analysis requires a dependency graph between analysis results for accurate invalidation. If caches are not refreshed when related inputs change, the IDE may display stale results.

## 21. Testing semantic analysis phases

Each phase should have isolated tests as well as integration tests spanning the entire pipeline.

### 21.1. Testing scopes and declarations

- Valid declarations in the same scope.
- Duplicate names in the same scope.
- Shadowing in child scopes.
- Accessing private names from outside.
- Forward references according to the DSL's policy.

### 21.2. Testing name resolution

- Existing names resolved to the correct symbol.
- Non-existent names.
- Ambiguous names caused by imports.
- Wrong symbol kinds.
- Out-of-scope references.

### 21.3. Testing type checking

- Compatible and incompatible assignments.
- Numeric promotion.
- Function calls with wrong argument counts or types.
- Generic variance.
- Nullable and non-nullable types.
- Overload resolution.

### 21.4. Testing control-flow and data-flow

- Functions returning on all paths.
- Unreachable branches.
- `break`/`continue` outside loops.
- Variables assigned on all paths.
- Accessing potentially null values.

### 21.5. Testing domain validation

- Resources existing and having the right kind.
- Acyclic dependency graphs.
- Satisfied cardinality and range constraints.
- Environment and capability rules.

### 21.6. Integration testing

An integration test should verify that valid source passes through all phases and yields the expected semantic model. Error tests should assert that diagnostics appear in the appropriate phase, rather than merely checking that some error occurred.

## 22. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Packing all checks into the parser | Grammar becomes coupled to symbols and domain rules | Separate syntactic structure from semantic analysis |
| Type-checking before resolving names | Types of referenced variables or functions are unknown | Resolve symbols first or use controlled placeholders |
| Checking only types while ignoring domain invariants | Model is well-typed but invalid for the business domain | Add domain validation |
| Not distinguishing errors from warnings | Users do not know which issues block execution | Define clear severity levels and policies |
| Letting one error trigger cascading errors | Noisy diagnostics that are hard to fix | Use error symbols/types to recover analysis |
| Not retaining source spans | Cannot point to exact error locations | Attach source locations to AST nodes and symbols |
| Running flow-dependent checks before building a CFG | Control-flow results lack a solid basis | Build the CFG before analyses that need it |
| Failing to invalidate caches | IDE/compiler uses stale semantic information | Track dependencies between phases |
| Assuming every DSL needs every phase | Unnecessary architectural complexity | Choose phases based on domain capabilities and rules |
| Mixing static checks with runtime checks | Reporting errors at the wrong time or relying on unavailable environments | Separate static, environment, and runtime validation |

## 23. Process for designing analysis phases for a DSL

When designing a compiler or validator for a DSL, you can start with these steps:

1. **List semantic rules:** names, types, scopes, structure, control flow, dependencies, and domain invariants.
2. **Identify data needed per rule:** AST, scope, symbol, type, CFG, dependency graph, or environment metadata.
3. **Determine dependencies between checks:** which phase needs the output of which phase?
4. **Group into phases with clear responsibilities:** avoid one monolithic phase or too many trivial micro-phases.
5. **Define inputs and outputs:** what does each phase receive, update, and emit as diagnostics?
6. **Define an error-handling strategy:** how far can later phases proceed when an earlier phase fails?
7. **Choose single-pass or multi-pass:** consider forward references, inference, dependencies, and flow analysis.
8. **Define the static and runtime boundary:** which rules can be verified before execution?
9. **Design phase-based tests:** include isolated tests and integration tests for critical paths.
10. **Consider incremental analysis:** if the DSL is used in an IDE or with large files, know which edits invalidate prior results.

A phase design document should clearly describe each phase's goal, inputs, outputs, possible errors, preconditions, and dependent phases. This enables implementers to modify one step without inadvertently breaking another step's contract.

## 24. Criteria for a sound semantic analysis pipeline

A sound semantic analysis pipeline determines whether a program is valid under the DSL's rules, produces sufficient information for the compiler or runtime, and explains errors at the right locations. Phases should have clear responsibilities, sound dependency ordering, and error-recovery mechanisms.

Key questions:

- In which phase are names and scopes collected and resolved?
- Does type checking use resolved bindings?
- Which constraints require constant values?
- Does the DSL need control-flow or data-flow analysis?
- Where are domain relationships such as the dependency graph checked?
- Which checks are static, and which require environment or runtime information?
- When one phase fails, how do subsequent phases continue?
- What annotations does the final semantic model contain?
- How are caches and incremental analyses invalidated by dependencies?

Analysis phases transform an AST from a syntactic structure into a meaningful model that can be used safely. When scoping, name resolution, type checking, flow analysis, and domain validation are clearly organized, a DSL can catch errors early, deliver actionable diagnostics, and provide a reliable foundation for lowering, code generation, or execution.
