# Name Resolution, References, and Variable Scoping

A DSL often allows authors to name data sources, fields, variables, functions, rules, types, resources, or modules and then reference them elsewhere. For example, a query might reference `orders`, access `customerId`, use a variable `minTotal`, and call a function `isPaid`. Before the executor can check types or build a plan, the system must determine which declaration each name refers to.

That process is called **name resolution**. It links an occurrence of an identifier to a concrete symbol in an appropriate *scope* and namespace. Resolution rules determine which names are visible, which names shadow others, in what order imports are searched, how undeclared references are handled, and how errors are reported when multiple candidates exist.

In a declarative DSL, name resolution is the foundation of semantics. The same string `status` could be a table column, a local variable, a resource property, or an enum name. Without clear rules, the same specification could be interpreted differently across the parser, validator, and executor. A solid implementation builds an explicit symbol table and scope graph, resolves before execution, and preserves symbol bindings through type checking, optimization, and diagnostics.

## 1. Identifier, Declaration, Reference, and Symbol

Four concepts must be distinguished:

- **Identifier:** a character string used as a name, such as `minTotal`.
- **Declaration:** where a name and its meaning are defined, such as `let minTotal: Money = ...`.
- **Reference:** where a declared name is used, such as `total >= minTotal`.
- **Symbol:** an internal object representing the declared entity, carrying information such as kind, type, visibility, scope, and source location.

DSL example:

```text
let minimum = 100_000

query orders {
  where total >= minimum
}
```

`minimum` on the first line is a declaration; `minimum` in the predicate is a reference. The parser may produce two AST nodes containing the same spelling, but the resolver must link the second reference to the symbol created from the first declaration.

### 1.1. Names Are Not Always Variables

In a DSL, an identifier can belong to many kinds:

| Kind | Example | Meaning |
|---|---|---|
| Variable | `minimum` | A value in a scope |
| Parameter | `customerId` | A value passed at runtime |
| Field/column | `orders.total` | A field of a record or data source |
| Function | `isPaid(order)` | A function or operator with a signature |
| Type | `Money` | A data type |
| Rule | `eligibleCustomer` | A referenced rule specification |
| Resource | `deployment.api` | A managed object or resource |
| Module/namespace | `billing` | A namespace containing other declarations |

The resolver must know the syntactic context and the namespace being searched. Not every identifier should be treated as a readable variable.

## 2. Why Separate Name Resolution Is Necessary

The parser can only determine syntactic structure. When the parser encounters:

```text
where total >= minimum
```

it may create `Compare(GreaterOrEqual, Name("total"), Name("minimum"))`. The parser does not necessarily know which column `total` is, whether `minimum` is a variable or parameter, or whether the two names exist in the schema.

Name resolution answers:

- Is `total` declared in the row type of `orders`?
- Is `minimum` in the current scope or an enclosing scope?
- If both a field and a variable share the same name, which namespace does this syntax prioritize?
- Is the symbol exported/imported and does it have appropriate visibility?
- Are there multiple declarations with the same name causing ambiguity?

Only after the resolver binds names can the type checker verify whether the comparison is valid. Successful resolution does not imply type compatibility or that the caller has permission to access the data.

## 3. Pipeline from Parse to Bound Reference

A typical pipeline separates these steps:

```mermaid
flowchart TD
    A[Source text] --> B[Lexer and parser]
    B --> C[AST with unresolved names]
    C --> D[Collect declarations]
    D --> E[Build scope and symbol tables]
    E --> F[Resolve references]
    F --> G[Type and semantic checking]
    G --> H[Validated specification]
    H --> I[Plan and execute]
```

In some compilers, declaration collection and reference resolution happen across multiple passes. This supports forward references and mutual recursion. For a small DSL, the resolver can run in a single AST traversal if the language forbids forward references.

### 3.1. AST Before and After Resolution

Before resolution:

```text
NameReference("minimum")
```

After resolution:

```text
BoundReference(
  symbolId = "symbol-42",
  name = "minimum",
  type = Decimal
)
```

The executor does not need to look up the name from scratch. It can use the symbol ID or slot/index assigned in the scope layout. This prevents semantics from shifting if the name environment changes after validation.

## 4. What Does a Symbol Table Store?

A symbol table is a data structure mapping names and namespaces to their corresponding declarations. A symbol may contain:

```text
Symbol {
  id: stable identifier
  name: "minimum"
  kind: VARIABLE
  type: Decimal
  mutability: IMMUTABLE
  visibility: MODULE
  declaringScope: scope-17
  source: policy.yml#/variables/minimum
}
```

Information typically needed:

- Normalized name according to language rules.
- Stable symbol ID within the compilation unit or revision.
- Kind: variable, function, field, type, rule, resource, etc.
- Type or type scheme.
- Declaring scope and visibility.
- Mutability or effects if applicable.
- Source range and origin metadata.
- Module/export status.
- Overload signatures if the symbol is a function.

### 4.1. Stable Symbol ID and Spelling Are Two Different Things

Two declarations can share the same spelling in two different scopes yet be two distinct symbols. Conversely, a single symbol can be referenced by a short name and a qualified name. Therefore, do not use the name string as the sole internal identifier.

### 4.2. Scope Tables Can Nest

A scope typically holds:

- A map from namespace and normalized name to a symbol or overload set.
- A link to the parent scope.
- A list of declarations belonging to the scope.
- Import and visibility rules.
- Metadata about the module or lexical owner.

Looking up a name not found in the current scope can continue up to the parent scope according to lexical lookup rules.

## 5. Lexical Scope: Names Visible by Program Structure

Lexical scope (also called static scope) determines name visibility based on declaration position in the textual/AST structure, not based on the runtime call stack.

Example:

```text
let threshold = 100

rule isLarge(order) {
  order.total >= threshold
}
```

`threshold` resides in an outer scope and can be referenced inside the rule if the DSL allows capturing from parent scopes. The resolver determines the binding from the declaration structure.

Lexical scope is easy to analyze statically: the compiler can tell which declaration a reference points to before running. This is a common choice for DSLs that need static checking, optimization, or execution across multiple environments.

### 5.1. Nested Scopes

```text
let region = "APAC"

rule report(customer) {
  let minimum = 100

  if customer.active {
    customer.region == region
      and customer.score >= minimum
  }
}
```

The `if` scope can be a child scope of the rule; the rule scope is a child of the module. `region` is found in the module scope, `minimum` in the rule scope, and `customer` is a rule parameter.

### 5.2. Scopes Do Not Necessarily Match Runtime Blocks

A DSL may stipulate that a block only groups syntax without creating a new scope. Conversely, a block may introduce a new scope even if the executor does not allocate a separate stack frame. Scoping is a language rule, not an automatic consequence of braces.

## 6. Name Lookup Order in the Scope Chain

With lexical scoping, the resolver typically searches from the innermost scope outward:

1. Search in the scope containing the reference.
2. If not found, search the parent scope.
3. Continue to the module or global scope per DSL rules.
4. Consider imported symbols or the built-in namespace at the specified position.
5. If no candidate exists, report `UNRESOLVED_NAME`.

Example:

```text
let mode = "module"

rule calculate() {
  let mode = "rule"
  return mode
}
```

If the DSL uses nearest-scope-wins, `return mode` references the variable in the rule scope. The module variable still exists but is shadowed within this region.

The exact precedence among local, import, built-in, and global scopes must be published by the language. Lookup order must not depend on map iteration order or file-loading order.

## 7. Shadowing: Inner Declarations Hide Outer Names

Shadowing occurs when a child scope declares a name that matches a name in a parent scope:

```text
let limit = 100

rule discount(order) {
  let limit = 20
  order.total > limit
}
```

Inside the rule, `limit` references the local variable with value `20`. After leaving the rule scope, `limit` in the module scope remains `100`.

### 7.1. Should Shadowing Be Allowed?

Allowing shadowing enables reusing names in local scopes, but it can confuse readers. A DSL can choose to:

- Allow it completely via nearest-scope-wins.
- Allow it while emitting a warning when shadowing an outer variable.
- Forbid shadowing within the same namespace.
- Allow shadowing only with an explicit declaration such as `override`.

The rule must be consistent, and warnings should point to both the new declaration and the shadowed declaration.

### 7.2. Shadowing Across Different Namespaces

A variable named `sum` and a function named `sum` can coexist if the DSL separates namespaces. If it does not separate them, the language must define how function-call syntax or variable-access syntax distinguishes the two cases.

## 8. Namespaces: Separating Name Categories and Avoiding Collisions

A namespace is a name space dedicated to a group of symbols. A DSL can separate:

- Value namespace: variables and constants.
- Type namespace: types and schemas.
- Function namespace: functions and operators.
- Resource namespace: tables, topics, services, or resources.
- Module namespace: modules/packages.

Example:

```text
type Money = Decimal
let Money = 100
function Money(value: Decimal): Money { ... }
```

This snippet is valid only if the language permits separate namespaces and the syntax unambiguously determines how each is referenced. Otherwise, duplicate declarations must be rejected.

### 8.1. Built-in Namespaces

Built-in functions can be placed in namespaces such as `math.sum`, `string.trim`, `date.today`. Explicit namespaces avoid collisions with user-defined functions and clarify the source of capabilities.

### 8.2. Do Not Silently Prioritize Built-ins

If a user defines their own `sum`, having the resolver silently prefer the built-in or the user function can be surprising. Specify shadowing, qualification, and import precedence explicitly. For security-sensitive or effectful functions, qualified names may be required.

## 9. Qualified Names and Reference Paths

Qualified names identify symbols through a namespace/module path:

```text
billing.tax.calculate
common.money.Currency
resources.production.database
```

The short name `calculate` can only resolve if the current scope has an appropriate import or declaration. Fully qualified names avoid ambiguity and can be used in configurations that require stability.

### 9.1. Dotted Paths Can Carry Multiple Semantics

`customer.address.city` could be:

- Nested field access.
- Namespace/module qualification.
- Resource path.
- Property lookup in an object.

The grammar and resolver must distinguish these contexts. Do not assume every dot is a module separator.

### 9.2. Optional Paths and Missing Fields

If the DSL has optional access such as `customer?.address?.city`, semantics must be defined when a segment of the path is null or missing: return `null`/`None`, return `Option`, short-circuit, or report an error. This is a type/semantic concern after the name components have been resolved.

## 10. Imports, Exports, and Module Visibility

Modules allow splitting specifications into reusable parts. A module can export public symbols while keeping internal declarations private.

```text
module billing.tax {
  export function calculate(amount: Money): Money { ... }
  private let internalRate = 0.08
}

import billing.tax.calculate

calculate(order.total)
```

The resolver needs to know:

- Which modules are imported.
- Which symbols are exported.
- Whether imports bring in full names or aliases.
- Whether wildcard imports are supported.
- Whether imports re-export symbols.
- How conflicts are handled when two modules export the same name.

### 10.1. Direct Imports vs. Wildcards

Direct imports make dependencies explicit:

```text
import billing.tax.calculate
```

Wildcard imports can be convenient:

```text
import billing.tax.*
```

However, wildcards increase the risk of ambiguity when a module adds new symbols. For configuration and policy DSLs, explicit imports are usually easier to audit.

### 10.2. Import Aliases

```text
import billing.tax as tax

tax.calculate(order.total)
```

An alias creates a local namespace name. The resolver must check that the alias does not conflict with other declarations or aliases in the scope.

### 10.3. Visibility Does Not Equal Authorization

`private`/`public` are typically module-level symbol access rules. Authorization decides whether a caller has permission to read/write data or perform an action at runtime. A public function can still reject a request if the caller lacks permission.

## 11. Resolving Fields in Row Context

In query DSLs, an identifier may be interpreted as a column of the current row:

```text
from orders
where status == "PAID"
select orderId, total
```

The resolver needs a row scope containing fields from the `orders` schema. `status`, `orderId`, and `total` resolve to field symbols, not module variables.

### 11.1. Row Scope and Lexical Scope

A DSL may have multiple name environments active simultaneously:

- Lexical scope containing variables, parameters, and functions.
- Row scope containing fields of the current record.
- Module scope containing declarations and imports.
- Built-in scope containing standard functions/operators.

The language must define lookup precedence or qualification syntax. For instance, `row.status` can explicitly denote a field, while `vars.status` denotes a variable. This prevents a same-named variable from accidentally shadowing a column or vice versa.

### 11.2. Aliases in Joins

```text
from orders as o
join customers as c on o.customerId == c.id
select o.orderId, c.name
```

`o` and `c` are relation aliases. The resolver creates symbols for aliases and binds each field reference to the corresponding schema. If aliases are omitted and both sources have an `id` field, an unqualified reference `id` can be ambiguous.

### 11.3. Correlated References

In a subquery, a reference can find a field in an outer row scope. For example:

```sql
SELECT c.id
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM orders o
  WHERE o.customer_id = c.id
);
```

`c.id` inside the subquery is a correlated reference to the outer scope. The resolver must retain the link to the outer scope and distinguish it from `o.customer_id`, which belongs to the inner scope.

## 12. Aliases and Per-Clause Visibility Rules

A query DSL may support aliases for expressions:

```text
select total * taxRate as taxAmount
```

The alias `taxAmount` may be referenced in `orderBy`, whereas whether it can be used immediately in `where` depends on the DSL semantics and the SQL dialect it models. SQL does not have a single uniform rule across all clauses and all dialects; for example, many DBMSs forbid using a select-list alias in `WHERE` of the same query block because `WHERE` is evaluated before projection under their semantics.

If the DSL aims to be portable, define explicit clause scopes:

- `FROM` creates the relation scope.
- `WHERE` sees relation fields and valid outer references.
- `SELECT` creates projection aliases.
- `ORDER BY` may see projection aliases per the DSL contract.
- `GROUP BY` and `HAVING` have their own rules.

Do not let resolution order depend on builder-call order if the DSL has declarative semantics independent of writing order. Define scopes according to query structure.

## 13. Forward References and Two-Pass Resolution

Some DSLs allow referencing declarations that appear later:

```text
rule canApprove(order) {
  hasFinanceRole() and withinLimit(order)
}

rule hasFinanceRole() { ... }
rule withinLimit(order) { ... }
```

If forward references are allowed, the resolver cannot only look among declarations already encountered in a top-down scan. A common strategy is two passes:

1. **Declaration pass:** collect symbols and register names, signatures, and scopes.
2. **Resolution pass:** traverse references and bind them to the collected symbols.

Afterward, the type checker validates signatures and function/rule bodies.

### 13.1. Mutual Recursion

Two rules might call each other. The language must decide whether to permit this and how to bound recursion. For logic DSLs, recursion may require termination conditions or stratification. The resolver can establish that symbols exist, while the semantic checker must verify that recursion fits the execution model.

### 13.2. Import Cycles Differ from Rule-Call Cycles

An import cycle can make module initialization or export resolution ambiguous. Rule recursion may be a valid feature. The two kinds of cycles must be analyzed separately, and diagnostics should identify the edge forming the cycle.

## 14. Overload Resolution for Functions

A function name can have multiple signatures:

```text
function sum(values: List<Integer>): Integer
function sum(values: List<Decimal>): Decimal
```

When encountering `sum(items)`, the resolver finds the set of symbols with that name in the function namespace. The type checker/overload resolver uses argument types to select the matching signature.

A selection order might be:

1. Exact type match.
2. Explicitly permitted conversion.
3. Widening conversion per defined rules.
4. If no candidate matches, report `NO_MATCHING_OVERLOAD`.
5. If multiple candidates tie in fitness, report `AMBIGUOUS_OVERLOAD`.

Do not arbitrarily pick the first candidate in the symbol table. Module registration order is not a stable overload resolution rule.

### 14.1. Name Resolution and Overload Resolution Are Related but Distinct

Name resolution determines the set of declarations a name may refer to. Overload resolution picks a single signature from the function candidate set based on types and conversions. Merging the two steps makes diagnostics struggle to distinguish "function not found" from "function exists, but no signature matches."

## 15. Compile-Time vs. Runtime Binding

Not every reference is resolved at the same time.

| Binding mode | Timing | Example |
|---|---|---|
| Static/compile-time | When compiling or validating a spec | Functions, types, fields in a known schema |
| Link/deploy-time | When linking modules or deploying | Resource references resolved against an environment registry |
| Runtime/dynamic | During execution | Field names selected from a map or dynamic context |

Static binding enables early error detection and optimization. Dynamic binding is flexible when schemas or keys are only known at runtime, but it can push errors late and limit optimizations.

### 15.1. Dynamic Lookups Need a Clear Contract

Example:

```text
value = context.lookup(parameterName)
```

The resolver cannot bind `parameterName` to a fixed declaration if the name value only exists at runtime. The API must define behavior when the key is missing, when the type is wrong, and when the caller lacks permission. If dynamic lookup is used in policies or queries, whitelist namespaces and restrict access.

### 15.2. Avoid Implicitly Mixing Static and Dynamic Binding

If `customerId` is sometimes a static parameter and sometimes read from a runtime context depending on whether a declaration exists, semantics become unpredictable. Use distinct syntax such as `$customerId`, `context.customerId`, or `param("customerId")` to express the binding mode.

## 16. Variable Scope, Lifetime, and Closure Capture

Scope determines where a name is visible; lifetime determines how long a value exists. The two concepts are related but not identical.

A lexical variable can be captured by a lambda or rule closure:

```text
let threshold = 100

let predicate = order => order.total >= threshold
```

If the DSL supports closures, specify whether capture is by value or by reference, whether variables can be mutated, and whether closures can be serialized.

### 16.1. Capture by Value

The closure captures the value at creation time. If `threshold` later changes in the outer scope, the closure still uses the captured value. This approach is easier to reproduce when values are immutable.

### 16.2. Capture by Reference

The closure holds a reference to the outer binding. If the binding changes, subsequent invocations may see the new value. This can be surprising when a specification is stored and run later or shipped to another executor.

For declarative DSLs that need serialization or distribution, capture by value or explicit parameters are usually easier to manage. If capturing by reference, define lifetime and concurrency semantics.

### 16.3. Scope Is Not a Security Boundary

Not seeing a variable in lexical scope does not mean a caller cannot access the corresponding data through another resource. Authorization must be checked at the executor/resource boundary, not based on whether a name is in scope.

## 17. Macros, Templates, and Hygienic Name Resolution

Macros can generate new declarations and references. If a macro generates a temporary name like `temp`, that name could accidentally collide with a user-declared name.

Non-hygienic macro example:

```text
macro withTemporary(expr) {
  let temp = expr
  use(temp)
}
```

If the caller already has `temp`, expansion may accidentally capture or shadow the wrong binding.

### 17.1. Hygienic Macros

Macro hygiene ensures macro-generated identifiers do not accidentally capture caller identifiers and vice versa, unless the macro explicitly requests capture. One implementation strategy is attaching scope marks or unique symbol IDs to generated identifiers instead of relying solely on spelling.

### 17.2. Intentional Capture Must Be Explicit

A macro occasionally needs to reference a name from the call site. If allowed, the DSL should have explicit syntax or APIs to distinguish definition-site identifiers from call-site identifiers. Do not rely on coincidental string matching.

### 17.3. Template Substitution and Origin

When a template substitutes parameters, references inside the template and arguments at the call site have different origins. The resolver must preserve both definition scope and call scope to report errors in the right place.

## 18. Name Normalization: Case, Unicode, and Special Characters

Name comparison rules must be defined in the grammar. A DSL can be case-sensitive (`CustomerId` differs from `customerId`) or case-insensitive.

With Unicode, two strings can appear identical yet have different encodings. For example, an accented character can be represented by a precomposed code point or a base character plus a combining mark. If the language normalizes Unicode, choose a normalization form (commonly NFC) and apply it consistently before comparing identifiers.

Notes:

- Do not use the machine's locale to lowercase identifiers if semantics must remain stable across environments.
- Decide whether Unicode characters are permitted in names.
- Avoid identifiers with visually confusable characters across code points if there is risk of confusion.
- Preserve the original spelling for displaying diagnostics, while using the normalized form for lookups.
- Do not change the normalization policy between versions without a migration or compatibility rule.

For DSLs whose resource or field names come from external systems, separate quoting/escaping rules may be needed instead of applying general identifier normalization.

## 19. Ambiguity and Diagnostics When Resolution Fails

A reference can result in:

- No candidates: unresolved name.
- One candidate: resolved successfully.
- Multiple candidates: ambiguous name.
- Candidate exists but is not visible: inaccessible symbol.
- Symbol has the right name but wrong kind: expected function, found variable.

Error messages should distinguish these cases.

Example:

```text
AMBIGUOUS_NAME: 'status' refers to more than one field

Candidates:
  orders.status       declared by relation alias 'o'
  payments.status     declared by relation alias 'p'

Use a qualified reference:
  o.status or p.status
```

A good `UNRESOLVED_NAME` diagnostic can state:

- The name not found and the namespace searched.
- The current scope or module.
- Similar names (suggestions) if safe.
- Possibly missing imports.
- The source range of the reference.

Do not automatically pick a candidate just because it was imported first or appeared in an earlier-loaded file, unless that ordering is published semantics.

## 20. Symbol Resolution and Type Checking

The two stages must collaborate without replacing each other.

```text
Reference: amount + taxRate

Resolution:
  amount  -> field Order.amount : Money
  taxRate -> variable taxRate  : Decimal

Type checking:
  Money + Decimal -> invalid
```

The resolver found both symbols, yet the expression is still type-invalid. Conversely, if `taxRate` does not exist, the type checker cannot check the addition.

### 20.1. Type-Directed Name Resolution

Some languages allow overloads or field lookups that depend on the receiver's type. The resolver and type checker may then need to iterate or exchange information. For example, `value.format()` needs the type of `value` to pick the method set.

To prevent uncontrolled loops, the language must specify an algorithm: resolve the receiver first, infer its type, then look up method candidates. If the type is not yet determined, hold a candidate set and resolve later via type inference.

### 20.2. Name Binding Is Not Authorization

The resolver may confirm that `payroll.salary` is a valid field in the schema. However, the caller may still not be permitted to read that field. Type correctness and access control are separate checks; authorization must be enforced before or during execution at the trust boundary.

## 21. Incremental Resolution When Specifications Change

In an IDE or large compilation system, there is no need to re-resolve every name after every keystroke. Dependencies from references to symbols and scopes can be tracked.

When a declaration changes:

1. Identify affected symbols or scopes.
2. Find references depending on those symbols.
3. Invalidate corresponding binding/type results.
4. Re-resolve affected nodes.
5. Update diagnostics and the dependency graph.

For example, renaming the field `customerId` to `accountId` must invalidate references pointing to the old field symbol. Comparing only text spelling may miss references accessed through aliases or imports.

### 21.1. Binding Caches Must Be Keyed by Revision

Resolution results depend on source revision, import graph, schema version, and symbol table. Caching solely by reference name is insufficient. If a module is updated while a cache holds stale bindings, the compiler could link to deleted declarations.

### 21.2. Rename Refactoring Requires Symbol Identity

IDEs should rename by symbol ID and resolved references, not replace every string with the same spelling. Renaming `status` on the `orders` table must not accidentally rename `status` on the `payments` table or a same-named local variable.

## 22. Designing Scopes for Different DSL Types

### 22.1. Query DSL

Scopes include relation aliases, column symbols, select aliases, and outer correlated scopes. Clause visibility and ambiguity when multiple relations share a field must be defined.

### 22.2. Logic/Rule DSL

Scopes include predicates, rule variables, fact schemas, and built-in predicates. Some logic languages have rules requiring variables to appear in positive literals or specific safety rules; that is semantic validation after names are resolved.

### 22.3. Constraint DSL

Scopes include decision variables, parameters, constraint names, and objectives. Decision variables must be distinguished from intermediate variables, alongside the scope of constraint groups and how variables are referenced across groups.

### 22.4. Configuration/Desired-State DSL

Scopes can hold resource names, namespaces, references to other resources, and template variables. A reference such as `service.database.endpoint` may resolve via a resource registry or schema rather than as a lexical variable. Distinguish structurally valid references from whether a resource actually exists in the target deployment environment.

## 23. Minimal Resolver Example

The Java snippet below illustrates a lexical scope chain. This is simplified code for a DSL with a single value namespace; a production resolver needs separate namespaces, imports, types, visibility, and full diagnostics. The example uses Java 16+ because of `record`; required imports are listed in the snippet.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

record Symbol(String id, String name, String type) {}

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> values = new HashMap<>();

    Scope(Scope parent) {
        this.parent = parent;
    }

    void declare(Symbol symbol) {
        Symbol previous = values.putIfAbsent(symbol.name(), symbol);
        if (previous != null) {
            throw new IllegalArgumentException(
                "duplicate declaration: " + symbol.name()
            );
        }
    }

    Optional<Symbol> resolve(String name) {
        Symbol local = values.get(name);
        if (local != null) {
            return Optional.of(local);
        }
        return parent == null
            ? Optional.empty()
            : parent.resolve(name);
    }
}
```

Usage:

```java
Scope moduleScope = new Scope(null);
moduleScope.declare(new Symbol("s1", "threshold", "Decimal"));

Scope ruleScope = new Scope(moduleScope);
ruleScope.declare(new Symbol("s2", "threshold", "Integer"));

Symbol resolved = ruleScope.resolve("threshold").orElseThrow();
// resolved is symbol s2 under the nearest-scope-wins rule.
```

This example demonstrates shadowing. It does not yet support qualified names, overloads, Unicode normalization, imports, immutable scopes, concurrent access, or source locations. In a real compiler, return a `ResolutionResult` with status `Resolved`, `Unresolved`, `Ambiguous`, or `Inaccessible`, rather than throwing a generic exception for every error.

## 24. Testing Name Resolution

The resolver must be tested for semantics, not merely that a single lookup succeeds.

| Test group | Cases to verify |
|---|---|
| Local lookup | Finding declarations in the current scope |
| Parent lookup | Finding declarations in parent scopes |
| Shadowing | Inner scope wins according to the chosen rule |
| Duplicate declaration | Rejecting duplicate names in the same namespace/scope if disallowed |
| Namespace | Same spelling in different namespaces handled properly |
| Qualification | Fully qualified names resolve to the right module/symbol |
| Import | Explicit, alias, wildcard, and conflict semantics match spec |
| Visibility | Private/inaccessible symbols do not resolve as public |
| Forward reference | Accepted or rejected per language rules |
| Recursion | Mutual recursion and import cycles distinguished |
| Overload | Exact match, conversion, no-match, and ambiguity behave correctly |
| Row scope | Fields, aliases, and correlated references resolve properly |
| Dynamic binding | Missing keys, type mismatches, and permissions handled clearly |
| Unicode | Normalization and case sensitivity are stable |
| Incremental | Declaration edits invalidate the right references |
| Refactoring | Rename updates only references to the target symbol |

### 24.1. Property-Based Tests

You can randomly generate scope trees with declarations and references and verify invariants:

- A resolved reference points to an existing symbol.
- The symbol belongs to a scope visible under lookup rules.
- Shadowing always picks the nearest declaration if the DSL uses nearest-scope-wins.
- No ambiguity is resolved arbitrarily by map order.
- Resolving the same source/import/schema revision produces stable results.

### 24.2. Golden Diagnostics

Store fixtures for unresolved, ambiguous, inaccessible, and duplicate declarations. Check error codes, primary source ranges, related declaration locations, and candidate lists. Avoid comparing only message strings since text may be localized.

## 25. Name Resolution and Variable Scoping Design Checklist

1. What symbol kinds can an identifier represent?
2. Are there separate namespaces for values, types, functions, fields, rules, and resources?
3. Which constructs create scopes: modules, functions, rules, blocks, query clauses?
4. In what order does lookup traverse from the current scope to parent scopes?
5. Is shadowing permitted, warned, or forbidden?
6. Are qualified names, aliases, imports, and re-exports supported?
7. How are wildcard imports and name collisions handled?
8. Are field lookups in row scope separated from lexical variables?
9. What is alias visibility within each query clause?
10. Are forward references or mutual recursion permitted?
11. How is overload resolution separated from name resolution?
12. Does binding occur at compile-time, deploy-time, or runtime?
13. Do closures capture by value or by reference?
14. Do macros have hygiene and scope marks to prevent accidental capture?
15. Are case sensitivity and Unicode normalization specified?
16. Are symbol IDs, source origins, and revisions preserved across the compiler pipeline?
17. How does incremental resolution invalidate references when declarations/imports/schemas change?
18. Is authorization checked separately from name visibility?
19. Do diagnostics distinguish unresolved, ambiguous, inaccessible, wrong-kind, and no-overload?
20. Are scope chains, imports, row aliases, Unicode, refactoring, and incremental resolution tested?

Name resolution turns an identifier string into a concrete link to a declaration within a namespace and scope. The symbol table records a declaration's identity, type, and origin; the scope graph governs where names are visible; imports and qualification extend reference reach; shadowing and overloads require deterministic rules; and type checking and authorization continue verifying other conditions after resolution. When bindings are made explicit and kept stable throughout the pipeline, a DSL can catch errors early, optimize safely, and explain precisely which name is referenced in every specification.
