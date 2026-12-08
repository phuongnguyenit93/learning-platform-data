# Qualified Names

During **name resolution** in a DSL (*Domain-Specific Language*), tooling must determine which declaration each name in the program refers to. A short name such as `Customer`, `create`, or `status` may appear in multiple modules, namespaces, or scopes. Relying only on the final name segment, the tool might not know which component the author intends to use.

A **fully qualified name** (*FQN*) is a name that identifies a component by combining its name with the path of its containing namespace, module, package, or scope. Qualified names clearly indicate a component's identity, reduce dependence on the current context, and minimize name conflicts.

For example, two modules might both define a `Customer` type:

```text
sales.Customer
support.Customer
```

The standalone name `Customer` can be ambiguous if both modules are in the lookup scope. The two qualified names clearly show which type is referenced.

In a DSL, qualified names can be used to reference types, functions, resources, rules, data tables, workflows, modules, or any namespaced symbol. Specific syntax varies by language: it may use dots, `::`, slashes, or another hierarchical structure.

## 1. Simple Names and Qualified Names

A name can be written at different levels of qualification:

- **Simple/unqualified name:** contains only the symbol's name, such as `Customer`.
- **Partially qualified name:** includes part of the path, such as `sales.Customer` when the `sales` module resides inside a larger namespace.
- **Fully qualified name:** contains the complete path according to the system's rules to uniquely identify the symbol, such as `com.example.sales.Customer`.

Suppose a project has the following structure:

```text
company
└── commerce
    ├── sales
    │   └── Customer
    └── support
        └── Customer
```

The forms can be understood as follows:

| Form | Name Kind | Meaning |
|---|---|---|
| `Customer` | Simple name | Requires context to locate the symbol |
| `sales.Customer` | Partially qualified | Specifies the `sales` module within a known namespace |
| `company.commerce.sales.Customer` | Fully qualified name | Specifies the path to the type from the root namespace |

A fully qualified name can usually identify a symbol without relying on imports or the current namespace, provided the name is written according to the DSL's global rules.

### 1.1. Simple Names Depend on Context

In a module with the declaration:

```text
module sales {
    model Customer {
        id: CustomerId
    }
}
```

The name `CustomerId` can be looked up in the current module, parent namespaces, or imports permitted by the DSL. Readers need to know the name resolution environment to identify the symbol.

In another module, the same name `CustomerId` might refer to a different type. Therefore, simple names are convenient when context is clear, but they are not always sufficient to determine identity.

### 1.2. Qualified Names Reduce Context Dependence

If written as:

```text
field customer: company.commerce.sales.Customer
```

tooling can identify the `Customer` type in the `sales` module without guessing from declarations with the same name in other modules.

Qualified names are especially useful in:

- Public API declarations or schemas shared across multiple modules.
- Standalone configuration files without a clear current namespace.
- References to types or resources from multiple packages.
- Error messages and navigation tooling.
- Serialization, metadata, or storage formats that need to preserve symbol identity.

## 2. Namespaces, Modules, and Packages

Qualified names are typically constructed from hierarchical components. The concepts of namespace, module, and package are related, though not entirely identical in every system.

### 2.1. Namespace

A **namespace** is a naming space used to group symbols and avoid name collisions. A namespace can contain types, functions, constants, resources, or child namespaces.

For example:

```text
namespace commerce.sales {
    model Customer { }
    model Order { }
}
```

The qualified names can be:

```text
commerce.sales.Customer
commerce.sales.Order
```

A namespace creates a logical path. It does not necessarily correspond to a physical directory or file.

### 2.2. Module

A **module** is an organizational and packaging unit for program components. A module can specify what is public and what is internal-only, along with dependencies or access permissions.

For example:

```text
module billing {
    public model Invoice { }
    internal model InvoiceDraft { }
}
```

The qualified name of `Invoice` can be used from another module if it is exported. Even when a name is fully qualified, access can still be denied if the symbol is not public or the module dependency has not been declared.

### 2.3. Package

In some languages, a package is a unit that groups types and namespaces. For instance, Java uses hierarchical package names:

```java
package com.example.sales;

public class Customer {
}
```

The fully qualified name of the type is:

```java
com.example.sales.Customer
```

A DSL may use packages, modules, or namespaces as segments of a qualified name. One must read the exact concepts defined by the specific language rather than assuming they are always identical.

### 2.4. Name Hierarchy

A qualified name is usually formed by joining segments in order from the outermost scope to the final symbol:

```text
root.namespace.module.symbol
```

For example:

```text
acme.platform.deploy.Resource
```

Where:

- `acme` is the root namespace.
- `platform` is a child namespace.
- `deploy` is a module or child namespace.
- `Resource` is the referenced symbol.

A qualified name must conform to the DSL's grammar. The separator may be `.` or `::`, and some languages have dedicated syntax for global names.

## 3. Syntax of Qualified Names

A DSL must define how qualified names are written. Common choices include:

### 3.1. Using Dots

```text
company.sales.Customer
```

This syntax is concise and familiar across many languages. However, if dots are also used for property access (`order.customer.name`), the parser or semantic analysis must distinguish hierarchical names from property-access chains by context.

### 3.2. Using `::`

```text
company::sales::Customer
```

The `::` operator is often used to separate namespaces or scopes. It separates name paths from the dot operator used for property access.

For example, in Rust:

```rust
std::collections::HashMap
```

This is the path to the `HashMap` type in the `collections` module belonging to `std`.

### 3.3. Using Slashes or Paths

A resource-management DSL might use:

```text
organizations/acme/projects/commerce/resources/catalog
```

This path can serve as a resource's qualified name according to the domain structure. Logical names must be distinguished from operating-system file paths; both may use `/` yet follow different normalization rules.

### 3.4. Global Names

Some languages allow a special symbol to indicate starting lookup from the root namespace, avoiding influence from the current namespace.

Illustrative hypothetical syntax:

```text
::company::sales::Customer
```

The `::` prefix can denote lookup from the root namespace. This is only an illustrative convention; a specific DSL must clearly define the symbol that starts a global path.

### 3.5. Names with Type Parameters

If a DSL supports generic types, qualified names can combine with type parameters:

```text
collections.List<company.sales.Customer>
```

Here `List` is qualified, and the element type `Customer` is also qualified. Some languages represent generics with square brackets or other syntax.

## 4. Resolving Qualified Names

Name resolution is the process of turning a name written in a program into a reference to a declared symbol. With qualified names, tooling can usually walk each segment of the path instead of searching multiple scopes simultaneously.

Suppose the declarations are:

```text
namespace acme.crm {
    model Customer { }
}

namespace acme.billing {
    model Invoice {
        customer: acme.crm.Customer
    }
}
```

When resolving `acme.crm.Customer`, tooling can perform:

1. Find the root namespace `acme`.
2. Find the child namespace `crm` inside `acme`.
3. Find the symbol `Customer` inside `acme.crm`.
4. Check whether the symbol is accessible from the current module.
5. Attach the resolved reference to the AST or symbol table.

The result is not merely a text string. Tooling should store a symbol identity or symbol reference pointing to the actual declaration.

### 4.1. Segment-by-Segment Resolution

For a name `a.b.c`, an algorithm can:

- Resolve `a` in the root scope or designated scope.
- From symbol `a`, look up child segment `b`.
- From symbol `b`, look up child segment `c`.
- Check symbol kind and access permissions at each step.

If `a` does not exist, tooling can report an error immediately at the first segment. If `a` exists but does not contain `b`, the error should clearly indicate that the path breaks at `b`.

### 4.2. Accessibility Checking

Qualified names do not automatically bypass visibility rules. If `internal.Customer` is an internal symbol of module `internal`, another module cannot access it merely by writing the full path.

Name resolution typically needs to check:

- Does the symbol exist?
- Is the module containing the symbol referenced by current dependencies?
- Is the symbol exported or public?
- Are there friend-module rules or special permissions?
- Is the module version compatible?

Thus, "fully qualified" describes the qualification level of a name, whereas "accessible" is a separate condition.

## 5. Qualified Names and Imports

Imports allow bringing symbols or namespaces from other modules into the current scope to use shorter names.

For example:

```text
import acme.crm.Customer

model Invoice {
    customer: Customer
}
```

If the import is valid, the name `Customer` can resolve to `acme.crm.Customer`.

Qualified names remain useful even when imports exist:

```text
model Invoice {
    customer: acme.crm.Customer
}
```

The second style clarifies the type's origin right at the usage site and avoids depending on an import at the top of the file.

### 5.1. Importing a Single Symbol

```text
import acme.crm.Customer
```

Importing a single symbol usually brings the final name `Customer` into the current scope.

### 5.2. Importing a Namespace or Module

```text
import acme.crm
```

Afterward, the author can write:

```text
crm.Customer
```

or the corresponding syntax defined by the DSL. Importing a namespace can increase the risk of name collisions if multiple namespaces have identically named segments.

### 5.3. Wildcard Imports

```text
import acme.crm.*
```

Wildcard imports can bring many symbols into scope. They reduce import lines but make the origin of simple names harder to see and can cause conflicts when modules add new symbols.

A DSL may forbid wildcard imports, restrict them to certain modules, or define a clear precedence order.

### 5.4. Aliased Imports

If two modules have colliding names, an alias helps distinguish them:

```text
import acme.crm as crm
import acme.support as support

model Ticket {
    requester: crm.Customer
    assignedAgent: support.Customer
}
```

Aliases produce shorter paths while still preserving origin. When a reference independent of local aliases is needed, a fully qualified name can be used.

## 6. Qualified Names and Relative Names

A **relative name** is resolved based on the current namespace, module, or scope. A fully qualified name usually starts from a root determined by DSL rules.

For example, inside namespace `acme.sales.eu`:

```text
model Order {
    customer: Customer
    address: common.Address
}
```

`Customer` can be found in the current namespace or imports. `common.Address` can be looked up relative to a parent namespace or a declared alias. The fully qualified names might be:

```text
acme.sales.Customer
acme.common.Address
```

### 6.1. Path-Starting Rules

The DSL must specify where a partially qualified name is looked up from:

- From the current namespace.
- From the nearest parent namespace.
- From imports or aliases.
- From the root namespace.

Without clear rules, the same name `common.Address` might be interpreted differently in two modules.

### 6.2. Absolute and Relative Paths

Some languages use a prefix to distinguish absolute paths from relative paths. Others always treat names with separators as relative first before trying global lookup. The handling must be specified rather than letting implicit trial order become unpredictable behavior.

### 6.3. Relative Names Can Be Convenient, Qualified Names Can Be Stable

Relative names are concise and make code easier to read within a module. Qualified names are useful at module boundaries, in public APIs, or in configurations that need to stand alone. Many DSLs support both to balance readability and explicitness.

## 7. Name Conflicts and Ambiguity

Name conflicts occur when multiple symbols share the same name across scopes that can be searched simultaneously.

For example:

```text
import acme.crm.Customer
import acme.support.Customer

model Case {
    owner: Customer
}
```

The name `Customer` could refer to two different types. If the DSL lacks a clear precedence rule, tooling should report an ambiguity error instead of choosing arbitrarily.

### 7.1. Using Qualified Names to Resolve Ambiguity

```text
model Case {
    requester: acme.crm.Customer
    agent: acme.support.Customer
}
```

Both references are fully qualified, so there is no longer a conflict at the final name.

### 7.2. Precedence Rules When Resolving Short Names

A DSL may define a lookup order, such as:

1. Local scope.
2. Enclosing declaration scope.
3. Current namespace.
4. Explicit imports.
5. Wildcard imports.
6. Root namespace or standard library.

The order above is only an example. Languages may choose another order. If two symbols at the same priority level both match, tooling should report an ambiguity error.

### 7.3. Do Not Rely on Import Order to Pick Symbols

If two imports both introduce `Customer` into scope, picking the later import can cause reordering import lines to change program semantics. That behavior is unpredictable and error-prone.

A clear design can:

- Report an error when names collide.
- Require an alias for at least one import.
- Require a qualified name at the usage site.

## 8. Qualified Names and Symbol Identity

A qualified name is a human-readable representation of a symbol, but inside a compiler or DSL engine, a symbol's internal identity does not have to be just a name string.

A symbol can be represented by:

- A unique Symbol ID within an analysis run.
- A module ID plus a local name.
- A namespace path and declaration ID.
- A URI or stable resource identifier.

For example:

```text
Symbol {
    id: 8f31...
    module: acme.crm
    name: Customer
    kind: Model
}
```

The qualified name `acme.crm.Customer` can be used for display, while `id` serves as the internal key to link references to the exact declaration.

### 8.1. Why Not Store Only Name Strings?

If only strings are stored, subsequent stages may have to re-resolve names and risk interpreting them differently if imports or namespaces change. Symbol references keep the AST, IR, validator, and code generator all pointing to one resolved declaration.

### 8.2. Qualified Names Can Change

If a module is moved to another namespace or renamed, the FQN can change even though the symbol remains the same business component. If the system needs stable identifiers across renames, a symbol ID or migration mapping should be maintained.

## 9. Canonicalizing Qualified Names

**Canonicalization** is converting equivalent representations into a single standard form. Qualified names often require canonicalization for comparison, storage, caching, or exchange between tools.

Decisions to specify:

- Are names case-sensitive?
- Is Unicode normalized?
- Are aliases allowed in stored names or only when writing code?
- Is there a single canonical separator?
- Are whitespace or special escapes stripped?
- Does the name include module or namespace versions?

For example, if the DSL is case-insensitive, `Sales.Customer` and `sales.customer` can be canonicalized to the same name. If the DSL is case-sensitive, they are two distinct names.

### 9.1. Unicode Normalization

Two Unicode strings may look identical while having different code-point representations. If the DSL permits Unicode in identifiers, it must decide whether to normalize to a Unicode form such as NFC.

Normalization must be consistent across the lexer, symbol table, imports, filesystem, and integrated tools. Do not normalize arbitrarily if external systems treat those two strings as different.

### 9.2. Escaping Special Characters

If a namespace name can contain characters that coincide with the separator, the DSL needs escape syntax or character restrictions for identifiers.

For example, if `.` is the separator, a segment name containing a dot inside must be escaped or quoted according to clear rules. Otherwise, the parser cannot tell whether the dot belongs to the name or separates namespaces.

## 10. Qualified Names Across Symbol Kinds

Qualified names do not apply solely to data types. Depending on the DSL, many symbol kinds can be qualified.

### 10.1. Types and Models

```text
field customer: acme.crm.Customer
```

References a type or model defined in another namespace.

### 10.2. Functions and Operations

```text
result = acme.math.statistics.mean(values)
```

The path indicates the `mean` function belonging to the `statistics` module in namespace `acme.math`.

### 10.3. Resources

```text
dependsOn: cloud.compute.Instance
```

An infrastructure DSL may use qualified names to specify resource kinds or providers.

### 10.4. Tables and Data Schemas

```text
from analytics.sales.Orders
```

A qualified name can distinguish the `Orders` table in the `sales` schema of the `analytics` database or catalog from an identically named table elsewhere.

### 10.5. Rules and Workflows

```text
apply acme.compliance.rules.VerifyCustomer
run acme.fulfillment.workflow.DispatchOrder
```

Qualified names enable accurately referencing rules or workflows managed across multiple modules.

## 11. Example of Name Resolution in a Modeling DSL

Suppose a project has two namespaces:

```text
namespace acme.crm {
    model Customer {
        id: String
        name: String
    }
}

namespace acme.support {
    model Customer {
        id: String
        supportLevel: Integer
    }

    model Ticket {
        requester: acme.crm.Customer
        assignedAgent: acme.support.Customer
    }
}
```

In `Ticket`, both fields reference a model whose final name is `Customer`, yet each field has a different FQN.

A compiler can build a symbol table:

| Qualified Name | Symbol Kind | Declaration |
|---|---|---|
| `acme.crm.Customer` | Model | CRM customer model |
| `acme.support.Customer` | Model | Support department user model |
| `acme.support.Ticket` | Model | Support ticket model |

When analyzing `requester`, the compiler stores a symbol reference to `acme.crm.Customer`. When analyzing `assignedAgent`, the compiler stores a reference to `acme.support.Customer`.

After resolution, the code generator does not need to guess from the name `Customer`; it can use the resolved symbol identity.

## 12. Java Example: Qualified Names and Imports

Java is a familiar example of packages and fully qualified names.

Suppose there are two classes:

```java
package com.example.crm;

public class Customer {
}
```

```java
package com.example.support;

public class Customer {
}
```

In another class, fully qualified names can be used:

```java
public class TicketService {
    com.example.crm.Customer requester;
    com.example.support.Customer agent;
}
```

Or import one type and use its simple name:

```java
import com.example.crm.Customer;

public class InvoiceService {
    Customer customer;
}
```

If two classes with the same simple name are imported in a conflicting way, the fully qualified name must be used at the declaration site or imports reorganized. Java does not support general import aliasing like some other languages.

This example shows that a fully qualified name and a simple name are two ways of referencing the same type, while the qualified name makes the containing package explicit.

## 13. Qualified Names and Module Versions

In systems with multiple library or schema versions, a qualified name alone may not be enough to determine the exact definition to use. It is necessary to distinguish:

- Namespace or module path.
- Module or package version.
- Schema or API version.
- Runtime or provider version if it affects meaning.

For example, two versions of a schema might both define `Customer` but differ in fields or rules:

```text
acme.crm.v1.Customer
acme.crm.v2.Customer
```

Another approach is keeping the FQN stable and managing versions in dependency declarations:

```text
dependency acme.crm version "2.1"
```

Then the FQN is resolved within the context of the selected dependency version. The DSL needs to specify how to handle cases where two dependencies require incompatible versions.

### 13.1. Version in the Name or in Metadata?

Putting the version in the FQN makes the version explicit in the name, but can require changing many lines of source code during upgrades. Managing versions in metadata or dependencies usually keeps logical names more stable, though it requires clear dependency-resolution tooling.

There is no single approach suited to every DSL. Choose based on whether versions are distinct coexisting types or releases of the same API.

## 14. Qualified Names in Error Messages and Developer Tooling

Qualified names make error messages clearer when multiple symbols share the same name.

For example:

```text
Ambiguous type 'Customer'. Candidates:
  - acme.crm.Customer
  - acme.support.Customer
Use a fully qualified name or import one type with an alias.
```

An IDE can also display:

- The FQN in tooltips or hover popups.
- The module and package containing the symbol.
- The path to the declaration.
- Simple names in code but FQNs in suggestion lists.
- Code actions to automatically add imports or full qualification.

When renaming a symbol, tooling should update references resolved to that exact symbol identity. It should not replace every string with the same simple name, because some strings may refer to a different symbol or simply be text data.

## 15. Qualified Names and Serialization

Some DSLs store references to types or resources in configuration files, databases, or network messages. In such cases, the fully qualified name can serve as a storable identifier.

For example:

```json
{
  "type": "acme.crm.Customer",
  "id": "C-1024"
}
```

When reloading, the system uses the type name to locate the corresponding model. This practice requires considering:

- Is the FQN stable across renames or module moves?
- Is a registry needed to map old names to new names?
- Is untrusted data allowed to specify arbitrary type names?
- Is an allowlist of loadable types needed?
- Is the schema version stored alongside the data?

Do not automatically instantiate or load arbitrary types simply because input data contains an FQN. The system must check permissions and valid type lists to avoid loading unintended components.

## 16. Strategies for Using Qualified Names in a DSL

A DSL can specify when FQNs are mandatory and when short names are allowed.

### 16.1. Require FQNs at Module Boundaries

In public APIs, shared schemas, or long-lived stored configurations, qualified names keep references stable and less dependent on local imports.

### 16.2. Allow Simple Names in Local Scope

Within the same module or namespace, short names make programs easier to read. Tooling can resolve them automatically based on the current scope.

### 16.3. Use Aliases for Long Dependencies

Aliases avoid repeating long paths:

```text
import acme.platform.observability.metrics as metrics

metrics.Counter
metrics.Timer
```

Aliases should have a clear scope and must not alter symbol identity.

### 16.4. Use FQNs on Conflicts

If a short name has multiple candidates, tooling can require qualification instead of silently picking one symbol.

### 16.5. Keep Display Names and Canonical Names Separate

A **display name** can be user-friendly, contain spaces, or be translated. An FQN should be a stable technical identifier with clear character and canonicalization rules.

For example, a resource may have the display name `Northern Warehouse`, while its FQN is `acme.inventory.warehouses.north`. The two names serve two different purposes.

## 17. Common Mistakes

**Assuming qualified names always bypass all access rules.** An FQN identifies a symbol, yet module visibility and dependencies can still prevent access.

**Confusing qualified names with file paths.** Logical namespaces do not necessarily match physical directories; changing folder layout does not always change FQNs.

**Assuming any name with multiple dots is an FQN.** A DSL may use dots for properties or other expressions. Rely on grammar and context.

**Relying on import order to resolve conflicts.** This makes program meaning depend on how import lines are ordered and makes maintenance harder.

**Storing only name strings instead of symbol references.** Later stages may re-resolve and accidentally point to a different symbol when context changes.

**Failing to canonicalize names consistently.** Differences in casing, Unicode, or separators can cause the same symbol to be recognized as multiple names.

**Embedding versions in names without a migration policy.** When versions change, stored references can become obsolete.

**Using FQNs from untrusted data to load arbitrary types.** Check registries, allowlists, and access permissions before creating objects.

## 18. Key Takeaways

- A **fully qualified name** identifies a symbol by the path of its containing namespace, module, package, or scope.
- Simple names are concise but context-dependent; qualified names eliminate ambiguity and reduce dependence on imports.
- Namespaces, modules, and packages are related name-organization concepts but are not necessarily synonymous.
- FQNs can be used for types, functions, resources, tables, schemas, rules, and workflows.
- Resolving qualified names requires checking existence, dependencies, and access permissions.
- Imports and aliases enable shorter names; on conflict, tooling should require an alias or explicit qualification.
- Internal symbol identity can be more stable than FQN strings, especially when modules are renamed or moved.
- Name canonicalization needs defined rules for case sensitivity, Unicode, separators, and escaping.
- FQNs in serialization require policies for versioning, migration, and controlling loadable types.

## 19. Self-Check Questions

1. How does a fully qualified name differ from a simple name?
2. Why can two modules both define `Customer` without causing a conflict when FQNs are used?
3. What roles do namespaces, modules, and packages play in forming qualified names?
4. What steps can be taken to resolve `acme.crm.Customer`?
5. Does a qualified name automatically grant access to an `internal` symbol? Explain.
6. How do import aliases solve name collision issues?
7. Distinguish a relative name from a name starting from the root namespace.
8. Why should a compiler store symbol references instead of keeping only FQN strings?
9. What rules must be defined when normalizing Unicode names?
10. When should FQNs be stored in serialized data, and what risks must be controlled?
11. Why should import order not silently decide which symbol is selected?
12. In a DSL with two `Customer` types, write an example referencing both types using qualified names and explain how the compiler resolves them.
