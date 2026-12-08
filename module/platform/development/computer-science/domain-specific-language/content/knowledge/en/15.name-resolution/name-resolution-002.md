# Symbol Tables

During the analysis of a Domain-Specific Language (DSL), the parser can recognize a piece of text as the name of an entity, property, variable, data type, or action. However, recognizing a name is not enough to know which declaration that name refers to, whether it exists in the current scope, or whether it is permitted to be used at that location.

A **symbol table** is the data structure that a compiler or DSL analyzer uses to store information about declared names and look them up when encountering a reference. The symbol table supports name resolution, scope checking, duplicate declaration detection, type determination, and semantic rule verification.

For example, in a domain-modeling DSL:

~~~text
entity Customer {
  property id: CustomerId
  property name: String
}

query activeCustomers {
  from Customer
  where Customer.active == true
}
~~~

When processing this snippet, the system needs to know which entity `Customer` is, that `id` and `name` are properties declared inside that entity, which types `String` and `CustomerId` are, and whether `Customer.active` points to an existing property. The symbol table stores declaration information and provides lookup rules to answer those questions.

The symbol table is a component of semantic analysis. How it is organized depends on the syntax, scoping model, and requirements of the DSL; there is no single structure that fits every language.

## 1. What Is a Symbol Table?

A symbol table is a structure that maps names to information describing the corresponding symbols. A symbol can represent:

- An entity, class, or data type.
- A property, field, or variable.
- A function, operation, or action.
- A parameter of a function or workflow step.
- An alias in a query.
- A namespace, module, or imported resource.

A symbol record typically contains the name and declaration kind, and may also store data type, scope, declaration location, access permissions, and other metadata.

For example, after parsing the declaration:

~~~text
entity Customer {
  property id: CustomerId
  property name: String
}
~~~

the system can store high-level information:

| Name | Symbol Kind | Type or Related Information | Scope |
| --- | --- | --- | --- |
| Customer | Entity | Entity type Customer | Current module |
| id | Property | CustomerId | Inside Customer |
| name | Property | String | Inside Customer |
| CustomerId | Type | Identifier type | Declared module or namespace |

The table above is illustrative only. An implementation may store property symbols in a subtable of `Customer`, or use a shared table with a scope key. What matters is that the system preserves the relationship between a declaration and the scope in which the declaration is effective.

### 1.1. Symbols and Identifiers Are Not the Same

An **identifier** is a token string used for naming in DSL text. A **symbol** is a semantic object representing a declaration after the system has recognized and processed it.

For example, the two occurrences of `Customer` in:

~~~text
entity Customer {
  property name: String
}

query customers {
  from Customer
}
~~~

are two identifier tokens at two textual locations. During name resolution, the reference `Customer` in the query is bound to the symbol of the `entity Customer` declaration.

The parser may create an AST node containing the name `Customer` as a string, but the name resolution step needs to find the corresponding symbol and attach that reference to the node. From then on, subsequent steps can use the same symbol identity instead of repeatedly comparing strings.

### 1.2. A Symbol Table Stores More Than Names

If the table only stores that `Customer` exists, the system still lacks sufficient information to check operations. It typically needs to know whether `Customer` is an entity or a function, what type the `name` property has, whether the symbol is accessible at the current location, and where the declaration resides.

A general symbol structure might include:

~~~text
Symbol
  name
  kind
  declaredType
  scope
  visibility
  declarationLocation
  metadata
~~~

Not every symbol has every field. For example, an alias in a query may have its type inferred from a data source; a function may have a list of parameter types and a return type; an entity may point to a list of properties.

## 2. Role of the Symbol Table in Name Resolution

Name resolution is the process of determining which declaration a name used in a program refers to. The symbol table is the central lookup mechanism of this process.

Consider an example:

~~~text
entity Product {
  property price: Decimal
}

query expensiveProducts {
  from Product
  where price > 100
}
~~~

The parser can recognize `Product` and `price` as identifiers. The name resolver needs to perform these steps:

1. Look up `Product` in accessible scopes.
2. Confirm that the found symbol is an entity or data type usable after `from`.
3. Create a query scope containing properties accessible from the `Product` source.
4. Look up `price` in the query scope.
5. Bind the reference `price` to the `Product.price` property.
6. Pass the `Decimal` type information to the checking step for the expression `price > 100`.

If `Product` is not found, the system reports an undeclared or inaccessible name. If `Product` is found but does not have `price`, the system reports a non-existent property. If `price` has a type that does not support comparison with `100`, that is a type error after the name has been resolved.

### 2.1. Pipeline from Text to Symbols

A simple pipeline:

~~~text
DSL text
    |
    v
Lexer
    |
    v
Tokens
    |
    v
Parser
    |
    v
AST (names may still be strings)
    |
    v
Declaration collection
    |
    v
Symbol table / Scope
    |
    v
Reference resolution
    |
    v
Type and semantic checking
    |
    v
Bound model
~~~

The exact order may vary. A parser can simultaneously build the symbol table for simple languages; another compiler completely separates parsing and semantic analysis. Regardless of how it is organized, syntactic recognition must be distinguished from determining which declaration a name refers to.

### 2.2. Name Resolution and Type Checking

These two tasks often happen close together but are not synonymous:

- **Name resolution:** determines which name binds to which declaration.
- **Type checking:** determines the type of a symbol and checks whether its usage is compatible.

For example:

~~~text
property retryCount: Integer
retryCount = "many"
~~~

If `retryCount` has been resolved to a property of type `Integer`, assigning the string `"many"` is a type error. If `retryCount` has not been declared, the error occurs in the earlier name resolution step.

The symbol table provides information used by both steps, but a successful name lookup does not mean the expression is type-valid.

## 3. Scopes and Nested Symbol Tables

A DSL typically has multiple scopes. A name declared in one scope may only be usable inside that scope, while some other names can be accessed from many places.

For example:

~~~text
entity Order {
  property id: OrderId

  operation calculateTotal {
    variable taxRate: Decimal
  }
}
~~~

`Order` has module-level scope. `id` belongs to the scope of entity `Order`. `taxRate` can only be used inside the `calculateTotal` operation, if the DSL applies standard nested scoping rules.

The structure can be visualized as:

~~~text
ModuleScope
  └── OrderScope
        └── calculateTotalScope
              └── taxRate
~~~

Each scope can have its own symbol table and a link to its parent scope.

### 3.1. Global or Module Scope

The top-level scope usually holds declarations that can be referenced from other parts of the same module:

- Entities and types.
- Named queries or workflows.
- Constants.
- Publicly exposed functions or actions.
- Namespaces and imports.

For example:

~~~text
constant DEFAULT_CURRENCY = "VND"

entity Customer { ... }
entity Order { ... }

workflow processOrder { ... }
~~~

When a query references `Order`, the resolver looks it up in the module scope or imported scopes.

### 3.2. Type or Entity Scope

An entity can create a scope containing its properties and operations:

~~~text
entity Customer {
  property id: CustomerId
  property name: String

  operation displayName {
    ...
  }
}
~~~

The names `id`, `name`, and `displayName` are looked up in the `Customer` scope, depending on the DSL's access rules.

Members of an entity must be distinguished from module-level names. A `name` property in `Customer` does not automatically become a global name usable everywhere.

### 3.3. Block Scope and Local Scope

A workflow or expression can create its own scope for variables, parameters, and aliases:

~~~text
workflow processOrder {
  step validate {
    variable isValid: Boolean
  }

  step charge {
    variable paymentId: PaymentId
  }
}
~~~

If each step is a separate scope, `isValid` cannot be directly referenced inside `charge`. To pass data between steps, the DSL needs output/input syntax or a well-defined sharing mechanism.

Scope is a language rule, not an automatic consequence of indentation or how braces are written. Which constructs create a new scope must be explicitly documented.

### 3.4. Inner-to-Outer Scope Lookup

A common rule is to look up a name in the current scope first, then sequentially search in parent scopes until found or scopes are exhausted.

For example:

~~~text
ModuleScope:
  timeout = 30

WorkflowScope:
  timeout = 10

StepScope:
  action = "send"
~~~

In `StepScope`:

- `action` is found in `StepScope`.
- `timeout` is not in `StepScope`, so it is looked up in `WorkflowScope`; the result is `10`.
- If `WorkflowScope` did not declare `timeout`, the resolver continues searching in `ModuleScope`; the result is `30`.

This rule is commonly called lexical scope lookup or lexical name resolution when scopes are determined by textual structure.

## 4. Shadowing and Duplicate Declarations

When scopes are nested, a name in a child scope can hide the same name in a parent scope. This phenomenon is called **shadowing**.

For example:

~~~text
constant timeout = 30

workflow processOrder {
  variable timeout = 10

  step send {
    use timeout
  }
}
~~~

If the DSL allows shadowing, `timeout` inside the workflow references the local variable with value `10`. The module-level constant with value `30` still exists but is hidden within that scope.

### 4.1. Shadowing Differs from Duplicate Declarations

- **Shadowing:** two declarations with the same name reside in different nested scopes; the closer declaration is selected by lookup rules.
- **Duplicate declaration:** two declarations with the same name appear in the same scope where the DSL forbids it.

Example of a duplicate declaration:

~~~text
entity Customer {
  property id: CustomerId
  property id: Integer
}
~~~

If an entity does not allow two properties with the same name, the resolver or declaration checker must report an error at the second declaration.

A DSL may allow overloading or multiple separate namespaces, so "duplicate name" must be defined according to symbol kind and namespace. Two functions with the same name but different parameter lists may be valid if the language supports overloading; two properties with the same name in an entity are usually invalid.

### 4.2. Should Shadowing Be Allowed?

Shadowing can make local naming feel more natural, but it can also make it hard for readers to tell which declaration a name refers to.

A DSL can choose one of the following policies:

- Forbid shadowing completely.
- Allow shadowing across nested scopes.
- Allow shadowing only for certain symbol kinds.
- Allow it but emit a warning when a local name hides an important name.

Whichever policy is chosen, error messages and editor tools should help users identify the referenced declaration.

## 5. Contents of a Symbol Record

A useful symbol table needs to store enough information to carry out subsequent analysis steps. The specific structure should reflect the concepts the DSL supports.

For example, a general symbol record:

~~~java
record Symbol(
    String name,
    SymbolKind kind,
    TypeRef type,
    Scope declaringScope,
    SourceLocation location,
    Visibility visibility
) {}
~~~

The fields can be understood as follows:

| Field | Role |
| --- | --- |
| name | Declared name |
| kind | Symbol kind: entity, property, variable, function... |
| type | Data type or return type, if applicable |
| declaringScope | Scope containing the declaration |
| location | Source location for error reporting or navigation |
| visibility | Access rule if supported by the DSL |

Some symbols require additional metadata:

- Function: list of parameter types, return type, overload information.
- Entity: member list, parent type, identifier key.
- Property: multiplicity, default value, constraints, writability.
- Action: execution permissions, parameter schema, side effects.
- Alias: data source or named expression.
- Module: namespace, source path, and imports.

Do not force all metadata into one giant record with many null fields. Separate symbol types per kind or a common structure combined with specialized data can be used.

### 5.1. Symbol Kind

The symbol kind helps the resolver and checker know where a name is allowed to appear.

| Symbol Kind | Can Appear In Positions For |
| --- | --- |
| Entity | Data sources, reference types, relations |
| Property | Property access expressions |
| Type | Type declarations and type annotations |
| Function | Function call expressions |
| Workflow | Process references |
| Action | Execution steps or action calls |
| Variable | Expressions within declaration scope |
| Constant | Value expressions |

If the DSL encounters `Customer` in a position requiring an entity but looks up a function named `Customer`, the system should report an incorrect symbol kind rather than treating the name as non-existent.

### 5.2. Declaration Location

Storing the source location of a declaration makes error messages helpful:

~~~text
entity Customer {
  property id: CustomerId
  property id: Integer
}
~~~

The message can point to the line of the second declaration as a duplicate and link back to the first declaration. A location can include file, line, column, or character span in the source.

When the DSL supports multiple files, source locations also enable navigating from a reference to the corresponding definition.

## 6. Data Structures for Implementing Symbol Tables

A symbol table can be implemented with several data structures. The choice depends on model size, lookup requirements, scoping, and mutability.

### 6.1. Hash Map

A common option is mapping from name to symbol using a hash map:

~~~java
Map<String, Symbol> symbols = new HashMap<>();
~~~

Average lookup typically has complexity close to O(1), suitable for most DSLs with relatively large sets of names.

Advantages:

- Simple to implement.
- Fast lookup in the common case.
- Easy to check if a name already exists before adding a new declaration.

Limitations:

- Does not inherently represent nested scopes.
- Cannot store multiple symbols with the same name without designing additional namespaces or overload sets.
- Does not inherently provide lookup precedence order.

Therefore, a hash map is usually an internal component inside a `Scope` rather than the entire solution.

### 6.2. Stack of Scopes

A straightforward implementation maintains a stack of symbol tables. When entering a block, a new scope is created and pushed onto the stack; when leaving the block, that scope is popped.

~~~text
push ModuleScope
  declare Customer

  push EntityScope(Customer)
    declare id
    declare name
  pop EntityScope(Customer)

  push WorkflowScope
    declare orderId
  pop WorkflowScope
pop ModuleScope
~~~

Lookup starts at the top scope and walks down the scopes beneath it from nearest to farthest.

This approach suits single-pass parsers and languages with structurally nested scopes. However, if references to declarations appearing later must be resolved or multiple scopes need to be retained for an editor, a more persistent structure may be required.

### 6.3. Scope with Parent Scope Link

A common model is that each scope holds a local map and a reference to its parent scope:

~~~text
Scope
  parent: Scope?
  symbols: Map<Name, Symbol>
~~~

Lookup method:

1. Search for the name in the current scope's map.
2. If found, return the symbol.
3. Otherwise, call lookup on the parent scope.
4. If there is no parent scope left, report not found.

This structure clearly represents lexical scope and makes it easy to create independent child scopes.

### 6.4. Namespace Tree or Graph

When a DSL supports nested namespaces, packages, or modules, scopes can be organized as a tree:

~~~text
root
 ├── sales
 │    ├── Customer
 │    └── Order
 └── billing
      ├── Invoice
      └── Payment
~~~

The qualified name of a symbol can be `sales.Customer` or `billing.Payment`. A namespace structure prevents name collisions across modules.

A system with inter-module dependencies may form a reference graph rather than a pure tree. In that case, import rules, visibility, and dependency cycle detection must be defined separately.

## 7. Scope-Based Name Resolution

A resolver needs rules specifying where lookup begins, the lookup order, and how to handle multiple results.

### 7.1. Simple Name Lookup

For unqualified names, the common rule is to search from the nearest scope outward:

~~~text
Module
  constant region = "VN"

Workflow
  variable region = "APAC"

Step
  use region
~~~

In `Step`, `region` resolves to the `Workflow` variable if there is no declaration with the same name in `Step`.

### 7.2. Qualified Name Lookup

A qualified name explicitly specifies the path to a member:

~~~text
Customer.address.city
sales.Order.status
~~~

The resolver can process it segment by segment:

1. Resolve `Customer` or the `sales` namespace.
2. Check whether that symbol allows member access.
3. Look up `address` or `Order`.
4. Continue resolving `city` or `status` within the type of the preceding segment.

For `Customer.address.city`, if `address` has type `Address`, the next step looks up `city` in the member scope of `Address`.

If a segment does not exist or is not a type with members, report the error at that exact segment of the reference. Avoid simply returning an error saying "full name not found", as that makes identifying the cause difficult.

### 7.3. Relative Names and Qualified Names

A DSL may allow using relative names inside the current namespace and qualified names when disambiguation is needed.

For example:

~~~text
namespace sales {
  entity Customer { ... }
}

namespace support {
  entity Customer { ... }

  query allSalesCustomers {
    from sales.Customer
  }
}
~~~

`Customer` may be ambiguous in the root namespace or in a scope importing multiple modules. The qualified name `sales.Customer` specifies the exact symbol to reference.

The namespace separator, alias rules, and whether qualified names bypass imports must be defined.

## 8. Imports, Namespaces, and Visibility

Multi-module DSLs need a way to use declarations from elsewhere. The symbol table usually works together with the import and namespace system to resolve names across files.

For example:

~~~text
import sales.Customer
import billing.Payment as PaymentRecord

workflow registerPayment {
  step verifyCustomer {
    action = sales.verifyCustomer
  }
}
~~~

The statements above use hypothetical syntax. The system needs to determine:

- Whether an import brings in a single symbol or an entire namespace.
- Which scope aliases are added to.
- How duplicate-name imports are handled.
- Whether circular imports between modules exist.
- Whether symbols are exported or public.
- Whether private names can be referenced from other modules.

### 8.1. Visibility

Visibility defines where a symbol is permitted to be used:

- Public: accessible by other modules if imported.
- Internal or module-private: used only within the module.
- Private: used only within the declaring scope or containing type.
- Protected: usable within an inheritance hierarchy if the DSL supports it.

Not every DSL needs all visibility levels. If a DSL describes simple configuration, module scope and block scope may suffice.

The resolver needs to distinguish a symbol that exists but is inaccessible from a symbol that does not exist at all. Appropriate messages help users know to export or import rather than rename.

### 8.2. Aliases and Import Conflicts

Suppose two modules both have an entity `Customer`:

~~~text
import retail.Customer
import crm.Customer
~~~

If the DSL places both into the same namespace, the name `Customer` becomes ambiguous. A qualified name or alias can be required:

~~~text
import retail.Customer as RetailCustomer
import crm.Customer as CRMCustomer
~~~

Then, the symbol table in the current scope can contain `RetailCustomer` and `CRMCustomer`, each bound to its respective original symbol.

An alias usually does not create a new domain declaration. It creates an additional name pointing to an existing symbol. The original identity must be preserved for error reporting and navigating to the right definition.

## 9. Forward References and Multi-Pass Analysis

An important question is whether the DSL allows referencing a declaration that appears later.

For example:

~~~text
relation places {
  from Customer
  to Order
}

entity Customer { ... }
entity Order { ... }
~~~

If the DSL allows forward references, the resolver cannot merely look up previously encountered declarations in a single simple pass. A multi-pass workflow can be used.

### 9.1. Basic Two-Pass Approach

**Pass 1 — Collect declarations:** traverse top-level declarations, creating symbols for entities, types, workflows, and modules. Member references do not all need to be resolved yet.

**Pass 2 — Resolve and check:** process references in relations, properties, expressions, and workflow bodies using the populated symbol table.

Flow:

~~~text
Source files
    |
    v
Parse AST
    |
    v
Pass 1: Collect declarations
    |
    v
Module / scope symbol tables
    |
    v
Pass 2: Resolve references
    |
    v
Type checking and validation
~~~

This approach supports forward references and helps detect duplicate declarations before checking references.

### 9.2. Dependency Cycles

If declarations reference one another, such as two types with mutual relations, the DSL needs to decide which cycles are permitted.

For example:

~~~text
entity Employee {
  property manager: Employee?
}

entity Department {
  property head: Employee
}
~~~

These can be valid references because types were collected beforehand. However, if default values or initialization expressions of two properties mutually depend on each other, the runtime may not be able to evaluate them.

Type-reference cycles must be distinguished from computation-dependency cycles. The symbol table helps identify links; a dependency graph checking step determines which cycles are valid.

## 10. Overloading and Multiple Symbols with the Same Name

Some DSLs allow multiple functions or actions with the same name but different signatures. This is overloading.

For example:

~~~text
function format(value: Date): String
function format(value: Decimal): String
~~~

A simple symbol table mapping the name `format` to a single symbol will not suffice. Instead, the symbol table can store an overload set containing multiple functions.

When encountering a call:

~~~text
format(order.total)
~~~

the resolver first locates the set of `format` functions, then uses the argument type to select the appropriate overload. This is overload resolution, which can combine with type inference and type checking.

It is necessary to define:

- Are two functions considered distinct based on name, parameter count, or parameter types?
- Are default parameters or named parameters supported?
- Are implicit type conversions performed?
- If multiple overloads match equally well, by what rule is one chosen?
- If no overload matches, which signatures should the error message list?

Overloading should not be confused with shadowing. Overloading usually involves multiple valid declarations in the same name set; shadowing is a declaration in a nearer scope hiding a declaration in an outer scope.

## 11. Example Symbol Table Implementation in Java

A simple implementation creates a `Scope` class holding a local map and a reference to a parent scope.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

record Symbol(String name, String kind, String type) {}

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> symbols = new HashMap<>();

    Scope(Scope parent) {
        this.parent = parent;
    }

    boolean define(Symbol symbol) {
        if (symbols.containsKey(symbol.name())) {
            return false;
        }
        symbols.put(symbol.name(), symbol);
        return true;
    }

    Optional<Symbol> lookup(String name) {
        Symbol local = symbols.get(name);

        if (local != null) {
            return Optional.of(local);
        }

        if (parent != null) {
            return parent.lookup(name);
        }

        return Optional.empty();
    }
}
~~~

Usage example:

~~~java
Scope moduleScope = new Scope(null);
moduleScope.define(new Symbol("Customer", "ENTITY", "Customer"));

Scope queryScope = new Scope(moduleScope);
queryScope.define(new Symbol("customer", "ALIAS", "Customer"));

Optional<Symbol> result = queryScope.lookup("Customer");
~~~

`lookup("Customer")` does not find the name in `queryScope`, so it continues looking up in `moduleScope` and receives the symbol for the `Customer` entity.

This is a foundational example. A practical implementation needs to add source location, namespace, visibility, typed symbol kinds, overloading, imports, and duplicate declaration reporting. Additionally, names may need to be normalized according to the DSL's case-sensitivity rules.

### 11.1. Detecting Duplicate Declarations

The `define` method above only checks the local map. This is usually the desired behavior if the DSL allows a child scope to shadow a parent scope.

If the DSL forbids shadowing, before adding a new symbol the entire parent scope chain must be searched. If an existing name is found, the system can reject the declaration or emit a warning according to policy.

The first declaration's location should be retained so the message can point to both places:

~~~text
Duplicate property 'id'.
First declared at Customer.dsl:4:12.
Declared again at Customer.dsl:7:12.
~~~

### 11.2. Do Not Use Strings as Long-Term Identity

The example above uses the name as a lookup key for clarity. In a larger compiler, a Symbol ID should be generated or an object reference kept to the resolved symbol. This helps handle renaming, multiple modules, overloading, and duplicate names across different scopes.

Once the resolver binds an AST node to a symbol, subsequent passes should use that binding instead of looking up by string again.

## 12. Symbol Tables in Domain-Modeling DSLs

For domain-modeling DSLs, the symbol table typically needs to support multiple kinds of declarations and the relationships between them.

For example:

~~~text
entity Customer {
  property id: CustomerId
  property name: String
}

entity Order {
  property id: OrderId
  property customer: Customer
  property total: Decimal
}

relation places {
  from Customer [1]
  to Order [0..*]
}
~~~

The symbol table can be organized into scopes:

- Module scope contains `Customer`, `Order`, and `places`.
- `Customer` scope contains `id` and `name`.
- `Order` scope contains `id`, `customer`, and `total`.
- Relation scope or relation record contains both the `from` and `to` ends.

When checking `property customer: Customer`, the resolver looks up `Customer` in the type namespace. When checking the `places` relation, the resolver verifies that both ends point to valid entities and that multiplicity has valid syntax.

### 12.1. Namespaces by Symbol Kind

A DSL can have separate namespaces for types, variables, and actions. Then the same name can appear in multiple namespaces:

~~~text
entity Report { ... }
function Report() { ... }
~~~

Whether this is valid depends on language rules. If namespaces are separated, lookup needs to know which symbol kind the position requires:

- Type lookup finds entities or types.
- Value lookup finds variables, constants, or properties.
- Callable lookup finds functions or actions.

This approach can reduce conflicts, though it increases complexity. It should only be used when clearly needed and with documented resolution rules.

### 12.2. Aliases in Queries

A query can assign aliases to data sources:

~~~text
query orderCustomers {
  from Order as o
  join Customer as c on o.customerId == c.id
  select c.name, o.total
}
~~~

Within the query scope, `o` and `c` are aliases. The symbol table needs to bind them to the corresponding data sources and source types. When resolving `o.total`, the resolver looks up `total` in the `Order` type; when resolving `c.name`, the resolver looks up `name` in the `Customer` type.

If two aliases have the same name in the same scope, the system must report an error. If aliases reside in subqueries with their own scopes, names can be shadowed according to defined rules.

## 13. Diagnostics from the Symbol Table

The symbol table supports generating many kinds of semantic diagnostics.

### 13.1. Undeclared Name

~~~text
query orders {
  from Order
  select customerName
}
~~~

If `customerName` does not exist in the query scope, the resolver reports an undeclared name or a property that does not exist on the source type.

### 13.2. Duplicate Declaration

~~~text
entity Customer {
  property id: CustomerId
  property id: Integer
}
~~~

The resolver detects that `id` already exists in the same scope and reports the location of the first declaration.

### 13.3. Wrong Symbol Kind

~~~text
function calculateTotal() { ... }

entity Order {
  property customer: calculateTotal
}
~~~

If a type position requires a `Type` but the name resolves to a `Function`, the system should report an incorrect symbol kind. This is not simply a case of a non-existent name.

### 13.4. Insufficient Access Permissions

If a property is `private` but referenced from another module, the resolver may find the symbol yet deny access. The message should state clearly that the name exists but is unavailable in the current scope.

### 13.5. Ambiguous Name

If two imports introduce the same name `Customer`, the resolver may find multiple candidates. The system needs to report ambiguity and suggest a qualified name or alias.

Useful error messages should include the reference location, the looked-up name, the scope under consideration, and related declarations when possible.

## 14. Symbol Tables and IDE Tooling

The symbol table is not only useful during compilation. Editors and Language Servers can use the same information to provide authoring assistance for DSL users.

Some features:

- **Go to definition:** from a reference, navigate to the declaration linked by the resolver.
- **Find references:** locate every place referencing a symbol.
- **Rename:** rename a declaration and update references to the exact same symbol.
- **Autocomplete:** suggest accessible names in the current scope.
- **Hover information:** display the symbol's kind, type, and documentation.
- **Diagnostics:** underline undeclared names, duplicate names, or insufficient permissions.
- **Refactoring:** move declarations, change namespaces, or extract into modules.

To support these features, the system must preserve source locations and AST-to-symbol bindings. If names are stored only as strings without preserving identity and origin, a rename operation may mistakenly alter colliding names in other scopes.

### 14.1. Incremental Updates

In an editor, users may edit a single line in a large file. Re-analyzing the entire project after every keystroke can be expensive.

An incremental analysis system can:

1. Identify affected modules or scopes.
2. Update changed declarations in the symbol table.
3. Re-resolve dependent references.
4. Retain unaffected analysis results.
5. Update diagnostics and suggestions in the editor.

This is an advanced requirement; small DSLs running in batch mode may not need this optimization. However, designing symbol identity and dependencies from the start makes tooling easier to extend later.

## 15. Considerations When Designing a Symbol Table

**Distinguish scope from namespace.** Scope defines where a name is effective; namespace organizes and identifies groups of names. They may be related but are not necessarily the same concept.

**Do not equate names with symbols.** Two declarations can have the same name in two different scopes. Each declaration needs its own identity.

**Define shadowing rules clearly.** Without explicit rules, the resolver may pick a declaration unexpected by users.

**Handle forward references deliberately.** If forward references are allowed, collect declarations before resolving references or use an appropriate deferral mechanism.

**Distinguish non-existent names from inaccessible names.** The two errors have different causes and different fixes.

**Handle overloading separately.** A name may map to a group of callables rather than a single symbol.

**Preserve source locations.** Location information aids error reporting, navigation, and refactoring.

**Do not let file traversal order determine semantics outside the specification.** If multiple modules declare the same name, import and namespace rules must determine the result deterministically.

**Limit lookup scope.** Do not search across all symbols globally when the DSL requires a name to be effective only within one scope. Overly broad lookups can inadvertently allow unintended references.

## 16. Process for Building and Using a Symbol Table

When implementing name resolution for a DSL, the following sequence can be used:

### Step 1: Identify declaration kinds

List entities, types, properties, variables, functions, actions, workflows, aliases, and other name kinds supported by the DSL.

### Step 2: Define scoping rules

Decide which constructs create new scopes, which scopes nest, which declarations are exported, and how imports work.

### Step 3: Design the symbol record

Choose what information to store such as name, kind, type, declaration location, scope, and symbol-kind-specific metadata.

### Step 4: Choose storage structures

Use maps for local lookup; combine parent scopes, stacks, or namespace trees as needed. If overloading is needed, store a candidate set for the same name.

### Step 5: Collect declarations

Traverse the AST, create symbols, and detect duplicate declarations within a scope. If forward references are supported, collect all declarations before resolving references.

### Step 6: Resolve references

For each identifier in a reference position, look it up according to scope, namespace, import, and visibility rules. Bind the AST reference to the found symbol.

### Step 7: Check kind and type

Verify that the symbol fits the usage position; then check types, parameters, relations, and domain constraints.

### Step 8: Report errors and store bindings

Keep source locations, declaration info, and related candidates to generate actionable diagnostics. Store symbol bindings for code generation, execution, and IDE tools.

## 17. Comprehensive Example: Name Resolution in an Order DSL

Consider the DSL:

~~~text
namespace sales {
  entity Customer {
    property id: CustomerId
    property name: String
  }

  entity Order {
    property id: OrderId
    property customer: Customer
    property total: Decimal
  }

  workflow createOrder {
    variable currency: String

    step validate {
      action = validateCustomer
    }

    step calculate {
      variable taxRate: Decimal
      action = calculateTotal
    }
  }
}
~~~

When building the symbol table, the scopes can be:

~~~text
RootScope
  └── sales
       ├── Customer
       │    ├── id
       │    └── name
       ├── Order
       │    ├── id
       │    ├── customer
       │    └── total
       └── createOrder
            ├── currency
            ├── validate
            └── calculate
                 └── taxRate
~~~

When resolving `Customer` in the type of `Order.customer`, the resolver looks it up in the `sales` namespace and finds the `Customer` entity.

When processing `taxRate` in the `calculate` step, the name is found only within that step's scope. If the `validate` step references `taxRate`, the resolver does not find it in a valid scope unless the DSL defines a separate data-passing mechanism.

If two entities in the same namespace both declare `id`, that is valid because each `id` belongs to a separate entity scope. If `Order` declares `property id` twice, that is a duplicate declaration in the same scope and must produce an error.

If a `validateCustomer` action is imported from another module, the resolver needs to verify that the import created an alias or brought that action into accessible scope. If the name exists but the action is not exported, the error is a visibility error rather than an undeclared name.

This example shows how the symbol table connects names to the domain model structure, supports relationship checking, and preserves boundaries between scopes.

## 18. Conclusion

A symbol table is the structure that stores information about declarations so the system can resolve names and check DSL semantics. It typically stores name, symbol kind, type, scope, declaration location, and metadata needed by subsequent phases.

A useful symbol table must work alongside the scope model, namespaces, imports, and visibility rules. With nested scopes, the resolver usually looks up from the nearest scope outward; with forward references, declarations may need to be collected first before resolving references. Shadowing, duplicate declarations, overloading, and ambiguous names must be handled according to clearly specified rules.

When designing a DSL, start from the name kinds the language supports and define precisely where each name is effective. Then choose appropriate storage structures, preserve links between the AST and symbols, and provide error messages with locations and causes. A well-designed symbol table helps the parser, type checker, runtime, and IDE tools interpret a name with one consistent meaning.
