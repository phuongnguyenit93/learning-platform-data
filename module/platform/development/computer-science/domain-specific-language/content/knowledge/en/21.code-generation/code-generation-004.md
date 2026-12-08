# Import Management

In the **code generation** phase of a DSL (*Domain-Specific Language*), the compiler typically translates resolved symbols from the DSL program into type, function, module, or API names of the target language. When target code spans multiple packages or modules, the compiler must also generate and manage the corresponding `import` declarations.

**Import management** is the process of identifying which symbols the generated code needs to use, deciding how to reference them in the target language, detecting name collisions, producing valid import lists, and writing them at the appropriate position in the output file.

For example, a DSL might declare:

```text
service Catalog {
    items: List<Product>
    createdAt: Instant
}
```

If the backend generates Java, the output code may need:

```java
import java.time.Instant;
import java.util.List;

public class Catalog {
    private List<Product> items;
    private Instant createdAt;
}
```

Import lists should not be created by scanning the output string after code generation. A more reliable approach is having the code generation process record the target symbols it actually references, and then an import manager decides how to write and emit the imports.

Import management directly affects the correctness and compilability of generated code. A missing import can cause code to fail compilation; a wrong import can point to a different type with the same name; an unused import can clutter code or violate lint rules; unstable ordering can cause unnecessary diffs across code generation runs.

## 1. Imports in Target Source Code

An import is a declaration allowing source code to reference an element defined in another package, module, or namespace by a shorter name or according to the lookup rules of the target language.

Java example:

```java
import java.time.Instant;
import java.util.List;
```

Afterward, the code can write `Instant` and `List` instead of using the fully qualified names `java.time.Instant` and `java.util.List` everywhere.

Other languages have different syntax. Kotlin uses `import`, TypeScript uses `import ... from`, Python uses `import` or `from ... import`, and some languages use module declarations or namespace directives. Thus, the import manager must understand the rules of the **target language** instead of assuming every backend shares the same model.

### 1.1. Imports and Fully Qualified Names

A *fully qualified name* identifies a symbol via its entire namespace or module path. For example:

```text
java.time.Instant
```

Imports allow using the simple name:

```java
import java.time.Instant;

Instant createdAt;
```

Without an import, some languages still allow using the fully qualified name directly:

```java
java.time.Instant createdAt;
```

Therefore, an import is a way to organize name references, not necessarily an operation to load or link a library at runtime. Dependency resolution and module linking can be separate mechanisms.

### 1.2. Imports Are Not Equivalent to Dependency Declarations

A project may need to declare a dependency in a build configuration file while also importing symbols in each source file.

Example:

```text
build configuration:
    dependency "com.example:json-library:2.0"
```

```java
import com.example.json.JsonObject;
```

The dependency declaration tells the build system which library must exist on the classpath or module path. The import tells the target language compiler where `JsonObject` is referenced from. Having an import without a dependency can still fail compilation; having a dependency without an import can also fail to resolve simple names.

## 2. Why Does a Code Generator Need an Import Manager?

When a compiler generates code from a DSL, AST or IR nodes can reference many different types and APIs. If every visitor writes fully qualified names itself or adds imports manually, logic becomes scattered and easily inconsistent.

An import manager centralizes these responsibilities:

- Receiving symbol reference requests from parts of the code generator.
- Determining target names and corresponding import paths.
- Detecting multiple symbols sharing the same simple name.
- Choosing simple names, aliases, or fully qualified names according to target language capabilities.
- Removing duplicate and unused imports.
- Grouping and sorting imports by convention.
- Generating syntactically valid header/import sections.
- Keeping output deterministic across runs.

As a result, the code generator only needs to request “I need the `Instant` type from package `java.time`”, instead of deciding how to write import declarations in every backend.

## 3. Distinguishing DSL Symbols and Target Language Symbols

A symbol in a DSL does not necessarily map one-to-one to a symbol in the target language.

DSL example:

```text
field createdAt: Timestamp
```

The Java backend may map `Timestamp` to `java.time.Instant`, while the TypeScript backend may map it to `Date`.

Therefore, the import manager should work with **target symbols** after mapping, or receive an object describing the target symbol already determined by the backend.

A conceptual model:

```text
TargetSymbol {
    qualifiedName: "java.time.Instant"
    simpleName: "Instant"
    packageName: "java.time"
    kind: Type
    target: Java
}
```

This is only a structural example. A backend may need additional information such as module, nested type, generic arguments, static member, type-only status, or name escaping rules.

### 3.1. Do Not Infer Imports Solely from the Short Name

Two target symbols can share the same short name:

```text
java.util.Date
java.sql.Date
```

If only `Date` is stored, the import manager cannot know which symbol is used. Full identity or a `SymbolId` linked to the target symbol's metadata must be preserved.

### 3.2. Keep Mappings in the Backend

The DSL frontend can represent `Timestamp` as a domain type. The Java backend maps it to `Instant`, the TypeScript backend maps it to `Date`, and the Python backend may use `datetime.datetime`.

Each backend's import manager receives the chosen target symbol, because import rules and module syntaxes differ across these languages.

## 4. Import Management Workflow

A common workflow consists of these steps:

```text
DSL AST / IR
    |
    v
Target type and API mapping
    |
    v
Code generation requests target symbols
    |
    v
Import collection
    |
    v
Conflict and visibility analysis
    |
    v
Import normalization and ordering
    |
    v
Render import declarations
    |
    v
Generated source file
```

### 4.1. Collecting Import Requests

When generating a type, annotation, superclass, function, or expression, the generator asks the import manager to reference the corresponding target symbol.

Example:

```text
writer.writeType(imports.reference(java.time.Instant))
```

The `reference` method can return the name to be used in code while recording the symbol to emit imports later.

### 4.2. Conflict Analysis

After collecting symbols, the manager checks whether two distinct symbols share the same simple name. If so, it must select an alias or use the fully qualified name.

### 4.3. Normalization and Sorting

Equivalent imports are merged, then sorted according to project or formatter rules. This keeps output stable and readable.

### 4.4. Rendering

Finally, the backend generates import lines according to target language grammar and inserts them at the valid position in the file.

## 5. Data Model for an Import Manager

An import manager typically needs a structure to store requested target symbols and chosen reference forms.

Conceptual model example:

```text
ImportRequest {
    symbolId: SymbolId
    qualifiedName: "java.time.Instant"
    simpleName: "Instant"
    kind: Type
    usageSite: SourceLocation
}

ImportDecision {
    symbolId: SymbolId
    referenceText: "Instant"
    importDeclaration: "java.time.Instant"
    alias: None
}
```

`ImportRequest` records the need to use a symbol. `ImportDecision` is the outcome after the manager checks collisions and target language rules.

### 5.1. Symbol Identity

Do not use the short name string alone as a key. Keys can comprise target ID, module/package and qualified name, or a backend-assigned symbol identity.

### 5.2. Symbol Kind

The import manager may need to distinguish:

- Type or class.
- Function or method.
- Constant or value.
- Namespace or module.
- Annotation/decorator.
- Static member.
- Type-only symbol.
- Extension function.

Some languages import different symbol kinds with the same syntax; others distinguish them explicitly. Symbol kind metadata helps the backend render accurately.

### 5.3. Usage Sites

Usage sites are helpful for diagnostics when collisions occur. If `Date` is used in three places and two packages define `Date`, the manager can report the locations of the relevant usages or select a safe representation.

## 6. Simple Names, Fully Qualified Names, and Aliases

The import manager often has to choose how to reference a target symbol in generated code.

### 6.1. Using Simple Names

If there is no conflict and the target language supports normal imports, the manager can emit:

```java
import java.time.Instant;

Instant createdAt;
```

This is usually the concise and readable choice.

### 6.2. Using Fully Qualified Names

If there is a conflict, the manager can omit importing one or both symbols and use qualified names at reference sites:

```java
java.util.Date utilDate;
java.sql.Date sqlDate;
```

This avoids simple-name collisions. In Java, using a fully qualified name at a type reference site eliminates the need for a corresponding import.

### 6.3. Using Aliases

Some languages allow import aliases. Kotlin example:

```kotlin
import java.util.Date as UtilDate
import java.sql.Date as SqlDate

val created: UtilDate? = null
val persisted: SqlDate? = null
```

TypeScript also supports aliases:

```typescript
import { Date as CustomDate } from "./custom-date";
```

Not every target language supports aliases in the same way. The backend must know the alias syntax and scoping rules of the target language.

### 6.4. Rules for Choosing Reference Forms

A common strategy:

1. Use the simple name if it does not collide and can be imported.
2. If there is a collision, use an alias if the target language supports it and the alias is stable.
3. If aliases are unavailable or unsuitable, use the fully qualified name.
4. If the symbol cannot be referenced validly, emit a diagnostic instead of generating an invalid import.

Specific policies may prefer qualified names to avoid hard-to-read aliases, or prefer aliases to keep code concise. What matters is that decisions are consistent.

## 7. Detecting and Resolving Name Collisions

Collisions happen when two different target symbols share the same simple name within the same import scope.

Example:

```text
java.util.Date
java.sql.Date
```

If generated code needs both, the import manager cannot simultaneously generate:

```java
import java.util.Date;
import java.sql.Date;
```

and then use `Date` for both, because the name becomes ambiguous.

### 7.1. Simple-Name Tracking Table

The manager can maintain a mapping:

```text
simpleName -> set of target symbols
```

Example:

```text
Date -> { java.util.Date, java.sql.Date }
Instant -> { java.time.Instant }
List -> { java.util.List }
```

If a name has only one symbol, the short name can be used. If there are multiple symbols, the manager must apply its conflict policy.

### 7.2. Collisions with Declarations in the Current File

Imports do not only collide with each other. A type generated in the same file can also share a name with a target symbol:

```java
package generated;

class Date { }
```

If the file needs `java.util.Date`, the import manager cannot assume `Date` will always refer to the library type. It must apply Java's name resolution rules and potentially use the fully qualified `java.util.Date`.

### 7.3. Collisions with Names in the Same Package

Some languages automatically make types in the same package or module visible without an import. The import manager must account for those symbols, because importing a symbol with the same name from another package may be forbidden or cause ambiguity.

### 7.4. Alias Collisions

If two imports end up generating the same alias `Json`, the manager needs to generate distinct aliases or fall back to qualified names for one reference. Generated aliases should be stable and meaningful, e.g., `JsonCore` and `JsonSchema`, rather than appending random numbers.

### 7.5. Do Not Resolve Collisions by Arbitrary Choice

Picking the first symbol encountered can make results depend on AST traversal order. The same program could generate different code if traversal order changes. Conflict resolution must be based on the complete symbol set and a deterministic rule.

## 8. Duplicate Imports and Removing Unused Imports

During code generation, the same target symbol may be requested multiple times.

Example:

```text
field createdAt: Instant
field updatedAt: Instant
function now(): Instant
```

Three usages require only one import:

```java
import java.time.Instant;
```

The import manager should deduplicate based on symbol identity or a normalized import key.

### 8.1. Duplicate Imports

If the same import is requested multiple times, emit only one declaration. Do not rely on deduplicating identical strings at the end of the pipeline if two strings could differ in escaping or aliases while carrying the same meaning.

### 8.2. Unused Imports

If the generator collects imports before knowing the full generated body, a code branch might end up not using a symbol as expected. A finalize step may be needed to drop unreferenced imports.

A clean design is having `reference(symbol)` both record the request and return the handle/name to use; final imports only include symbols actually rendered.

### 8.3. Imports Dropped Due to Using Qualified Names

If the conflict resolver decides to use a qualified name instead of an import, the corresponding import request must be removed from the output list. Otherwise, the file may contain superfluous imports.

### 8.4. Do Not Remove Imports Solely by String Search

A name can appear inside a comment, string literal, or property name without being a symbol reference. Analyzing the AST or collected import requests is more accurate than searching strings in output text.

## 9. Grouped Imports and Stable Ordering

Import managers usually need to produce readable and stable import sections.

Java example:

```java
import java.time.Instant;
import java.util.List;

import com.acme.billing.Invoice;
import com.acme.crm.Customer;
```

Groups can be separated by blank lines:

- Platform or standard library imports.
- External library imports.
- Internal project imports.

This is a common convention, not a mandatory rule across all languages.

### 9.1. Alphabetical Sorting

Within each group, imports can be sorted by qualified name or module path. Rules must be consistent so two code generation runs from the same input produce identical import sections.

### 9.2. Grouping by Package

Some projects group by package or prefix:

```java
import java.time.*;
import java.util.*;

import org.example.json.JsonReader;

import com.acme.domain.Customer;
```

Wildcard imports carry their own trade-offs; do not automatically collapse to wildcards merely to reduce line count unless backend policy allows it.

### 9.3. Deterministic Output

*Deterministic output* means the same source, compiler version, target configuration, and dependency metadata yield the exact same import list and import order.

Do not depend on:

- Unordered map iteration order.
- Filesystem order.
- Completion timing of parallel tasks.
- Hash set iteration order.
- Unstable import request order from plugins.

Collect into a set and sort using an explicit comparator before rendering.

## 10. Wildcard and Namespace Imports

Some languages allow importing all symbols in a package or module.

Java example:

```java
import java.util.*;
```

Python:

```python
from package.module import *
```

TypeScript can import a namespace:

```typescript
import * as models from "./models";
```

These syntaxes are not completely equivalent. Wildcards bring many names directly into scope, whereas namespace imports typically bind a namespace object for member access.

### 10.1. Advantages

- Reduces import line count.
- Can be convenient when using many symbols from one module.
- Can align with project package or module conventions.

### 10.2. Disadvantages

- Origin of simple names is harder to see.
- Prone to collisions when packages add new symbols.
- Harder for tools to determine which imports are actually needed.
- Generated code can change meaning when dependencies are upgraded.

### 10.3. Wildcard Policy

The backend can provide configuration:

```text
imports {
    wildcard = never
    groupStandardLibraryFirst = true
    sort = qualifiedName
}
```

This is an illustrative configuration. Many generators should default to explicit imports because they make dependencies clear and produce predictable outputs. If wildcards are supported, set explicit rules for when they are allowed.

## 11. Static Imports and Member Imports

Some languages allow importing static members such as functions or constants instead of only types or modules.

Java:

```java
import static java.lang.Math.max;
```

Then code can call `max(a, b)` instead of `Math.max(a, b)`.

TypeScript:

```typescript
import { parse, stringify } from "./json-utils";
```

The import manager needs to know whether a target symbol is a type, function, or value to generate proper syntax. If two functions share the same name from two modules, the conflict resolver may need aliases or namespace imports.

### 11.1. Static Imports and Function Collisions

Two modules may export a function named `parse`. If both are imported into the same scope, calling `parse(...)` can be ambiguous or invalid. Using aliases or accessing through namespaces clarifies the origin.

### 11.2. Type-Only Imports

Some languages distinguish imports used only in the type system from imports required to exist at runtime. TypeScript supports:

```typescript
import type { Customer } from "./models";
```

If the generator only uses `Customer` in type annotations, it can emit a type-only import. If the symbol is used as a runtime value, an appropriate value import is needed.

This distinction is especially important when the target compiler erases types at runtime or when module loaders separate types from values.

## 12. Imports and Module Lifecycle

Imports can affect how a runtime loads modules, initializes components, and handles module cycles. This differs from compile-time-only imports.

### 12.1. Compile-Time Imports

An import may solely help the compiler resolve names or types. It may be completely stripped from runtime code if unnecessary.

### 12.2. Runtime Imports

An import may cause the runtime to load a module or evaluate initialization code. In that case, import order or module cycles can affect behavior.

### 12.3. Type-Only vs. Value Imports

In targets with a type/value distinction, the import manager needs to determine where symbols are used. An import serving only type checking may not need to emit a module-loading instruction.

### 12.4. Avoid Altering Semantics When Merging Imports

Do not merge or reorder imports if the target language specifies that imports trigger side effects when modules are evaluated. Alphabetical sorting is safe only when import order has no semantic impact or when the target/backend guarantees it.

## 13. Internal Imports and Symbols Generated in the Same Output

Not every target symbol needs an import. A type may be defined right in the file being generated or in the same package/module.

Example:

```java
package com.acme.generated;

public class Customer {
}

class CustomerService {
    Customer find() { ... }
}
```

`CustomerService` does not need to import `Customer` because the type resides in the same package and is accessible per Java rules.

The import manager needs to know the output file's context:

- Current package or module.
- Symbols defined in the same file.
- Symbols belonging to the same package.
- Nested symbols or symbols exported via namespaces.
- Symbols implicitly available by default in the target language.

### 13.1. Default Imports

Some languages or frameworks automatically bring certain packages/symbols into scope. The backend can mark them as implicit imports to avoid emitting redundant declarations.

### 13.2. Nested Types

A nested type may have a qualified name like `Outer.Inner`. The target language may allow importing the nested type directly or require referencing via the outer type. The import manager must follow backend metadata and rules.

### 13.3. Module-Local Symbols

If the output file resides in the same module, imports may be unnecessary, though visibility and name resolution must still be ensured.

## 14. Imports by Target Language

A general import manager should not hardcode a single syntax. Backends need to provide language-specific import strategies.

### 14.1. Java

Java imports classes or static members:

```java
import java.time.Instant;
import java.util.List;
import static java.util.Collections.emptyList;
```

Java does not support general import aliases. When two types share a simple name, a fully qualified name is typically needed for at least one of them. Same-package imports and certain default packages follow dedicated rules.

### 14.2. Kotlin

Kotlin supports aliases:

```kotlin
import java.util.Date as UtilDate
import java.sql.Date as SqlDate
```

Kotlin also imports top-level functions and properties, so the import manager must distinguish package members from class members.

### 14.3. TypeScript / JavaScript

TypeScript has named imports, default imports, namespace imports, and type-only imports:

```typescript
import DefaultClient from "./client";
import { Customer, Invoice as BillingInvoice } from "./models";
import type { RequestContext } from "./context";
import * as Validation from "./validation";
```

Module specifiers are typically relative paths, package names, or path aliases configured in the module resolver. The generator needs the output path to compute accurate relative imports.

### 14.4. Python

Python has:

```python
import datetime
from datetime import datetime as DateTime
from package.models import Customer
```

Imports can execute module loading logic at runtime. The generator must avoid creating circular imports or unexpected side effects, especially when modules initialize heavy state.

### 14.5. C#

C# uses `using`:

```csharp
using System;
using System.Collections.Generic;
using CustomerModel = Acme.Crm.Customer;
```

C# supports namespace and type aliases. Some versions support global using or using static, so the backend may offer options per target version.

### 14.6. Do Not Impose One Rule Across All Languages

One backend may support aliases while another does not. One target distinguishes type/value imports while another does not. The import manager should provide a common abstraction at the symbol-request level and let each backend decide specific syntax, capabilities, and constraints.

## 15. Relative and Absolute Import Paths

Some languages, notably JavaScript/TypeScript, commonly use relative module specifiers:

```typescript
import { Customer } from "../models/customer";
```

A module can also be referenced by package name or alias:

```typescript
import { Customer } from "@domain/customer";
```

### 15.1. Computing Paths from the Output File

The generator needs both the output file location and the target module location to compute relative paths. For example, if output is written to `src/generated/api.ts`, the path to `src/models/customer.ts` differs from when output is at `src/generated/v2/api.ts`.

### 15.2. Separator Normalization

Module specifiers typically use `/` regardless of OS. Do not directly take Windows paths with `\\` and write them into TypeScript imports if the target requires standard slashes.

### 15.3. File Extensions

Some configurations require imports with `.js` extensions, `.ts` extensions, or no extension. The generator must follow the module resolution strategy of the target project.

### 15.4. Path Aliases and Project Configuration

Aliases such as `@domain/*` are only valid if the compiler or bundler is configured accordingly. Code generators should not invent arbitrary aliases without updating or verifying project configuration.

## 16. Imports and Module Systems

Target languages use different module systems. The import manager must distinguish package paths, module names, and symbol paths.

### 16.1. Package-Based Systems

In Java, packages typically establish namespaces for classes. Importing a class uses its package and class name.

### 16.2. File-Based Module Systems

In JavaScript/TypeScript, modules are typically tied to files or package entry points. Import paths depend on output directory layout and resolver configuration.

### 16.3. Namespace-Based Systems

A DSL or target language can organize symbols in nested namespaces. Imports can reference namespaces, symbols, or groups of members.

### 16.4. Module Visibility and Exports

The import manager must verify whether a symbol is exported. Simply existing in a package does not mean other modules can import it.

## 17. Managing Imports Across Multiple Generated Files

A DSL can generate multiple files from the same model. Each file has its own set of imports.

Example:

```text
generated/
├── Customer.java
├── Invoice.java
└── InvoiceService.java
```

`Customer.java` might need `Instant`; `Invoice.java` needs `BigDecimal` and `Customer`; `InvoiceService.java` needs `Invoice` and `List`.

### 17.1. Per-Output-File Import Scope

Imports in Java or TypeScript are typically file-scoped. An import in `Invoice.java` does not automatically apply to `InvoiceService.java`.

Therefore, each output file needs an independent import manager or import context.

### 17.2. Share the Registry, Do Not Share the Import List

File generators can share a symbol registry or target mapping, yet the final import list must be computed from the symbols actually referenced in each file.

### 17.3. Generating in Any Order

If file generation runs in parallel, each file's import manager should not depend on the order in which other files are generated. This keeps results stable and avoids shared-state race conditions.

## 18. Import Managers and Template-Based Code Generation

Some generators use templates to produce code. Imports can be managed via part of the context accessed by templates.

Hypothetical template example:

```text
{{#each imports}}
import {{this}};
{{/each}}

public class {{className}} {
    {{#each fields}}
    private {{typeName}} {{name}};
    {{/each}}
}
```

The generator needs to collect imports before rendering the header, or use a writer that records symbols during body rendering and finalizes the header afterward.

### 18.1. Two-Pass Rendering

One strategy is:

1. Traverse the model to collect all required target symbols.
2. Compute import decisions and aliases.
3. Render both header and body using the same decision table.

This prevents situations where a template emits `Instant` while the import manager later decides to use a qualified name or different alias.

### 18.2. Symbol Handles Instead of Strings

Templates should receive a handle or target symbol object and invoke a resolver to get the reference string. If a template concatenates package and class names manually as strings, conflict resolution logic is bypassed.

## 19. Import Managers in Object-Oriented Code Generators

A simple API might look like:

```java
interface ImportManager {
    TypeReference reference(TargetType type);
    ExpressionReference reference(TargetSymbol symbol);
    List<ImportDeclaration> finalizeImports();
}
```

Generator usage:

```java
TypeReference instant = imports.reference(TargetTypes.INSTANT);
writer.write("private " + instant.render() + " createdAt;");
```

After generating the body:

```java
List<ImportDeclaration> declarations = imports.finalizeImports();
```

In a real implementation, `TypeReference` can be an object with a render method or a symbol handle resolved at render time. Avoid returning raw strings too early if conflict resolution can still change upon discovering colliding symbols.

### 19.1. Collect and Finalize States

An import manager typically has two phases:

- **Collecting:** receiving symbol requests.
- **Finalized:** reference text, aliases, and import list are decided.

After finalizing, new requests should not be accepted if they could invalidate decisions already applied in the body. Use two passes or deferred references to avoid this issue.

### 19.2. Resetting Per File

If an instance is reused across multiple output files, reset all state completely or create a fresh context per file. Otherwise, imports from a previous file can leak into the next.

## 20. Example Import Manager Algorithm

A conceptual algorithm:

```text
reference(targetSymbol):
    requests.add(targetSymbol)
    return ReferenceHandle(targetSymbol)

finalize(currentFileContext):
    grouped = group requests by simpleName

    for each group:
        if group has one symbol:
            choose simple name and import if needed
        else:
            resolve conflict using alias or qualified name

    remove implicit and same-package imports
    deduplicate imports
    sort imports deterministically

    return decisions and import declarations
```

In real systems, `reference` can be called before the complete symbol set is known. Therefore, `ReferenceHandle` should defer rendering the name until `finalize` has decided how to reference it.

### 20.1. More Detailed Pseudocode

```text
finalize(requests, fileContext, targetRules):
    unique = deduplicateBySymbolIdentity(requests)
    byName = groupBySimpleName(unique)
    decisions = emptyMap()
    imports = emptySet()

    for group in byName:
        if group.size == 1:
            symbol = group.onlyElement
            if targetRules.canUseSimpleName(symbol, fileContext):
                decisions[symbol] = simpleReference(symbol)
                if targetRules.requiresImport(symbol, fileContext):
                    imports.add(importFor(symbol))
            else:
                decisions[symbol] = qualifiedReference(symbol)
        else:
            resolveGroupConflict(group, fileContext, targetRules,
                decisions, imports)

    imports = removeImplicitImports(imports, fileContext)
    imports = normalizeAndSort(imports, targetRules)
    return ImportPlan(decisions, imports)
```

This is an illustrative algorithm. A target language may also need to handle overloads, extension methods, default exports, namespace imports, or separate type/value namespaces.

## 21. Handling Invalid Imports

An import manager does not merely render strings. It also needs to report errors if a target symbol cannot be validly referenced.

Common scenarios:

- Symbol does not exist in target mappings.
- Package or module is not exported.
- Target dependency is not declared.
- Alias is invalid under target grammar.
- Two symbols cannot be disambiguated in the target namespace.
- Relative path cannot be computed or points outside permitted regions.
- Target version does not support the required import syntax.

For example, the DSL requires generating an annotation available only in a newer Java version, while target configuration selects an older Java version. The backend should emit a clear diagnostic instead of emitting an import to a non-existent API.

### 21.1. Diagnostics at Usage Sites

If an import cannot be created because a symbol is not exported, the diagnostic should point to where the DSL uses that symbol or where the target mapping is declared.

### 21.2. Do Not Silently Drop Failing Imports

If a generator drops an invalid import yet still emits code referencing the short name, output will produce confusing errors at the subsequent compile step. Emit a diagnostic, or use the fully qualified name if that resolves the issue validly.

### 21.3. Target Configuration Errors

If the target language or module system is unspecified, the generator may not know how to render imports. Report a configuration error during backend preparation.

## 22. Optimizing Imports and Code Formatting

The import manager can coordinate with formatters or style configurations.

Options may include:

- Grouping standard library, external, and internal imports.
- Sorting alphabetically or by package.
- Enabling or forbidding wildcards.
- Thresholds for import counts before considering wildcards.
- Blank lines between groups.
- Static import ordering.
- Alias rules.
- Unused import removal rules.

### 22.1. Do Not Mix Style Logic with Symbol Resolution Logic

First and foremost, the import manager must pick the right symbol and valid reference form. Formatters or import organizers can sort and format results afterward. Never let style rules alter the identity of referenced symbols.

### 22.2. Idempotence

A good import organizer should be idempotent: running multiple times on the same content does not continue changing import ordering or grouping.

### 22.3. Reducing Unnecessary Diffs

If import ordering fluctuates randomly across builds, code reviews accumulate noisy diffs. Stable sorting and explicit grouping rules ensure diffs reflect real changes only.

## 23. Imports and Re-Runnable Generated Code

Code generation is frequently executed repeatedly. Import managers must produce identical results when source and configuration remain unchanged.

### 23.1. Do Not Retain Unintended State Across Runs

A manager instance should not keep imports from a previous file generation pass if the new file is an independent output. Each generation needs a clean context.

### 23.2. Do Not Depend on Traversal Order

If a visitor traverses fields in a different order, the import list must still normalize identically. Collecting into a set and sorting at the end is a common practice.

### 23.3. Stable Aliases

If aliases are generated based on encounter order, merely changing traversal alters aliases. Generate aliases from deterministic rules like package names, module prefixes, or config tables, then resolve collisions deterministically.

### 23.4. Caching Import Plans

If caching import plans, cache keys must incorporate target language version, package mapping, output file context, symbol set, and import style options. The same symbol set across two different output files may require different relative import paths.

## 24. Testing Import Management

Import managers must be tested at the unit level and against actual generated code.

### 24.1. Single Import Tests

For a non-conflicting target symbol, confirm the manager creates the right import and returns the right reference text.

Example:

```text
Request: java.time.Instant
Expected import: java.time.Instant
Expected reference: Instant
```

### 24.2. Duplicate Import Tests

Request the same symbol from multiple nodes and confirm only one import is emitted.

### 24.3. Name Collision Tests

Request both `java.util.Date` and `java.sql.Date`, and confirm the manager uses aliases or qualified names per the Java backend policy.

### 24.4. Same-Package and Default Import Tests

Ensure the manager does not emit redundant imports when symbols are accessible under target language defaults.

### 24.5. Type-Only vs. Runtime Import Tests

For TypeScript, confirm symbols used solely in type annotations emit type-only imports when configured, while symbols used at runtime emit value imports.

### 24.6. Relative Path Tests

Generate two files in different directories and confirm relative module specifiers are computed from each exact output location.

### 24.7. Determinism Tests

Run generation multiple times with the same inputs while varying internal traversal order. Import lists and output contents must remain stable.

### 24.8. Compiling Outputs

An integration test can pass generated code through the target language compiler to catch missing imports, wrong packages, invalid aliases, or broken module specifiers.

## 25. Comprehensive Example: Generating Java from a DSL

Suppose the DSL is:

```text
namespace shop {
    model Invoice {
        id: UUID
        createdAt: Timestamp
        total: Money
        customer: Customer
    }
}
```

The Java backend has mappings:

| DSL Type | Target Type |
|---|---|
| `UUID` | `java.util.UUID` |
| `Timestamp` | `java.time.Instant` |
| `Money` | `com.acme.money.Money` |
| `Customer` | `com.acme.crm.Customer` |

The import manager collects four target symbols. With no conflicts, the output can be:

```java
package com.acme.generated.shop;

import java.time.Instant;
import java.util.UUID;

import com.acme.crm.Customer;
import com.acme.money.Money;

public class Invoice {
    private UUID id;
    private Instant createdAt;
    private Money total;
    private Customer customer;
}
```

If the same file also needs both `java.sql.Timestamp` and another `Timestamp` type, the manager must handle the collision per Java rules. It can use the fully qualified name for one type, or adjust mappings to avoid colliding simple names.

General workflow:

1. Frontend resolves DSL types.
2. Java backend maps DSL types to target symbols.
3. Code generator requests references for each target symbol.
4. Import manager collects and resolves names.
5. Generator renders class body using decided references.
6. Import manager renders the import section.
7. Java compiler checks output code.

## 26. Comprehensive Example: Generating TypeScript from a DSL

Suppose the DSL declares:

```text
model Invoice {
    customer: Customer
    createdAt: Timestamp
}
```

TypeScript backend maps:

```text
Customer -> ./customer.Customer
Timestamp -> Date
```

Generated code can be:

```typescript
import type { Customer } from "./customer";

export interface Invoice {
    customer: Customer;
    createdAt: Date;
}
```

`Date` is a global type/value built into TypeScript/JavaScript environments, so no import is needed. `Customer` is used only as a type, so the backend can choose `import type`.

If `Customer` is used in runtime code:

```typescript
const customer = new Customer();
```

the backend needs a corresponding value import and cannot use a type-only import alone.

## 27. Common Pitfalls

**Creating imports by scanning output strings.** Strings resembling symbol names can appear in comments or literals. Collect references from AST/IR or generator APIs instead.

**Storing only simple names.** Two packages can have symbols with identical names. Preserve qualified names or symbol identities.

**Confusing imports with dependency declarations.** Source code imports do not automatically add libraries to build configurations.

**Adding imports immediately upon encountering a symbol without global conflict handling.** A symbol used early might be assigned a short name, yet later another symbol with the same name is discovered. Finalize after collecting all requests or use deferred reference handles.

**Using wildcards to mask conflicts.** Wildcards do not guarantee resolving ambiguities and can make code harder to maintain.

**Not distinguishing type-only from runtime imports.** This can cause module loaders or target compilers to error.

**Using relative paths from source directories instead of output directories.** Module specifiers must be computed from the generated file's location and target resolver rules.

**Ignoring same-package symbols or default imports.** This produces redundant or invalid imports.

**Sorting based on unstable collection order.** Build results can vary needlessly across runs.

**Sharing import lists across multiple output files.** Import scope is usually per-file; one file does not automatically inherit another file's imports.

**Generating aliases by traversal order.** Aliases can shift across builds. Deterministic alias generation rules are required.

## 28. Takeaways

- Import management identifies, resolves, and renders references to target-language symbols in generated code.
- Imports differ from dependency declarations: one serves source name resolution, while the other manages libraries or modules for build/runtime.
- Code generators should request target symbols via an import manager rather than manually concatenating package and class names.
- Import managers must retain qualified names or symbol identities to distinguish colliding names.
- Upon collisions, backends can use aliases or qualified names as supported by the target language.
- Duplicate imports must be deduplicated; unused or implicit imports must be handled per target rules.
- Stable grouping and sorting keep output readable and minimize unnecessary diffs.
- Wildcard, static, namespace, and type-only imports carry different semantics across languages.
- Each output file typically needs its own import context; relative paths must be computed from output file locations.
- Import plans must account for target version, module system, package mapping, and style options.
- Import managers must produce deterministic output, check conflicts, and emit diagnostics when symbols cannot be validly referenced.

## 29. Self-Check Questions

1. What problem does import management solve in code generation?
2. Distinguish source-code imports from build-system dependency declarations.
3. Why should an import manager work with target symbols rather than DSL type names alone?
4. Why must qualified names or symbol identities be stored rather than only simple names?
5. When two symbols share the same simple name, in what ways can the backend resolve the collision?
6. Why should an import manager collect requests before finalizing the import list?
7. How are duplicate imports and unused imports handled?
8. Why must import order remain stable across code generation runs?
9. What are the advantages and risks of wildcard imports?
10. Distinguish type-only imports from runtime imports in TypeScript.
11. When generating multiple TypeScript files, where must relative import paths be computed from?
12. Why does each output file usually require its own import manager or import context?
13. Which fields must be included in a cache key if caching an import plan?
14. Describe the steps an import manager takes when the Java backend needs both `java.util.Date` and `java.sql.Date`.
