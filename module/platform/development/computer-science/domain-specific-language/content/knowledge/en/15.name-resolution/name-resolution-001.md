# Name Scope

In a Domain-Specific Language (DSL), names are used to identify variables, properties, functions, types, services, rules, tasks, or other objects in the domain model. **Name scope** determines where a declaration can be seen and used. Clear scoping helps DSL authors organize programs into independent parts, avoid name conflicts, and ensure consistent name resolution results.

When a parser encounters a name such as `customer`, it only knows that it is an identifier token. The system must determine which declaration that name refers to, whether the declaration is visible at the current location, and whether it is the right kind of object required by the context. Scoping rules provide the foundation for this process. If a DSL does not clearly define scoping, a name could point to multiple objects, depend on file loading order, or inadvertently access unauthorized data.

## 1. Names, Declarations, and Name Binding

A name is a symbol that an author uses to refer to an object or component in a program. A declaration creates a name and associates that name with an entity, type, or value.

For example:

```text
workflow "release" {
    task "compile" {}
    task "test" {
        depends_on = ["compile"]
    }
}
```

In this example, `release`, `compile`, and `test` are names declared within a workflow structure. The string `"compile"` in the `depends_on` list is a reference to a declared task. The resolver must determine whether that name exists in the workflow scope and bind the reference to the right task.

Three concepts can be distinguished:

- **Declaration:** creates a name, such as the declaration `task "compile"`.
- **Scope:** determines where that name can be seen, for example only inside the workflow containing the task.
- **Binding:** connects a usage of a name to a specific declaration, for example binding the reference `"compile"` in `depends_on` to the declared task.

A name can be declared yet not visible from another location. Conversely, a name can be visible yet still invalid because of a wrong type or unsuitability for the usage context. Scope is a prerequisite for resolution, not a replacement for type checking and domain rules.

## 2. What Is a Name Scope?

A scope is the region of a program in which a declaration is effective by name. In a DSL, scopes can be created by:

- An entire document or program.
- A module or namespace.
- A block, workflow, or nested configuration.
- A function, lambda expression, or rule.
- A domain construct such as a service, schema, entity, or pipeline.
- An import scope from a library or another file.

For example:

```text
let region = "asia"

workflow "release" {
    let retries = 2

    task "compile" {
        timeout = 30
    }
}
```

If the DSL uses block-based lexical scoping, `region` is declared at the document level and can therefore be seen inside workflows and tasks. `retries` is only effective within the `release` workflow and its child scopes. `timeout` may belong only to the configuration scope of the `compile` task, depending on DSL rules.

Scope is not necessarily identical to the runtime lifetime of a value. A declaration can be visible throughout an entire module even if the object is only instantiated at runtime. Conversely, a runtime value can continue to exist after the name scope in which it was created has ended, such as a value captured in a closure. A DSL should distinguish name visibility from data lifetime if both concepts are relevant.

## 3. Lexical Scope and Dynamic Scope

Two commonly discussed scoping models are lexical scope and dynamic scope.

### 3.1. Lexical Scope

Lexical scope (or static scope) is determined by the textual structure of the program. A reference is typically resolved based on the declaration location and the enclosing scopes at the point where the reference appears.

For example:

```text
let environment = "production"

workflow "deploy" {
    task "publish" {
        target = environment
    }
}
```

If the DSL uses lexical scope, `environment` is found in the scope outside the workflow. The result does not depend on which task is running at evaluation time.

Lexical scope is usually easy to understand, easy to analyze statically, and well suited for declarative DSLs. An IDE can determine where a name is declared, find all references, and report errors before execution.

### 3.2. Dynamic Scope

Dynamic scope determines names based on the calling context or execution stack at runtime. A name may be looked up in the active environment rather than according to the textual structure where the expression was defined.

This model can be useful for certain template systems, rules, or expression evaluation environments, but it typically makes static analysis and predicting behavior harder. The same expression can receive different values depending on the call path.

If a DSL chooses dynamic scope, it must specify the environment search order, how to handle missing names, and how to avoid implicit dependencies on the caller. For configuration or business DSLs, lexical scope is generally easier to maintain because references can be understood from the document structure.

## 4. Common Types of Scope

### 4.1. Global Scope

Global scope contains names that can be used from many parts of a program. For example, a DSL can define shared constants:

```text
const DEFAULT_TIMEOUT = 30
const DEFAULT_REGION = "asia"
```

Global names are convenient for shared configuration, but if there are too many names at this level, they easily conflict and make the program hard to understand. The number of global declarations should be limited, and related names should be grouped into modules or namespaces.

### 4.2. Module Scope

Module scope limits names to a module or logical file. A module can expose some declarations publicly and keep other declarations internal.

```text
module billing {
    export rule "calculate-tax" { ... }
    private const TAX_TABLE_VERSION = "2026-01"
}
```

If another module imports `billing`, it can use `calculate-tax` but cannot directly reference `TAX_TABLE_VERSION`. Module scope helps split a large DSL into parts with separate responsibilities and control the public interface.

### 4.3. Block Scope

Block scope is created by a construct such as `{ ... }`, a `begin/end` block, or an indentation-based nested block.

```text
workflow "release" {
    let artifact = "app.jar"

    task "publish" {
        let destination = "registry"
        upload artifact to destination
    }
}
```

In the example, `destination` may be visible only within the `publish` task, while `artifact` is visible in child tasks if the DSL allows looking up names in parent scopes.

### 4.4. Function and Lambda Scope

Parameters and local variables of a function usually have scope within the function body. Lambdas can also create their own scopes:

```text
let eligibleOrders = orders.filter(order -> {
    let total = order.total
    return total >= 1000000
})
```

The name `order` is the lambda parameter; `total` is a local variable inside the lambda body. If the DSL supports closures, a lambda expression can use names from outer scopes according to defined capture rules.

### 4.5. Domain Scope

A DSL can create scopes around domain objects rather than only syntactic blocks. For example, inside `service "catalog"`, the name `port` might be a property of the current service. Inside a `database` block, the same name `port` might be a property of the database connection.

Domain scope brings syntax closer to domain terminology, but one must avoid giving a single name too many context-dependent meanings. It is necessary to specify how relative names are resolved and how to reference explicitly when multiple objects of the same kind exist.

## 5. Nested Scopes and Lookup Rules

Scopes can be nested. When a name is used, a common rule is to search in the current scope first, then sequentially in parent scopes up to the root scope.

```mermaid
flowchart TD
    A[Global scope] --> B[Module: deployment]
    B --> C[Workflow: release]
    C --> D[Task: publish]
```

Suppose `region` is declared in global scope, `timeout` in workflow scope, and `registry` in task scope. Within the `publish` task, the lookup process can be:

1. Search in the `publish` scope.
2. If not found, search in the `release` scope.
3. If still not found, search in the `deployment` module.
4. Finally, search in the global scope.
5. If not found anywhere, report an undeclared name error.

This is the lexical lookup rule along the parent scope chain. A DSL may use another model, but it must define a deterministic lookup order.

## 6. Name Shadowing

Shadowing occurs when a declaration in an inner scope has the same name as a declaration in an outer scope. When that happens, the name in the inner scope hides the outer name at locations within the inner scope.

For example:

```text
let region = "asia"

workflow "deploy" {
    let region = "europe"
    task "publish" {
        targetRegion = region
    }
}
```

If the DSL allows shadowing under lexical scope, `targetRegion` receives its value from the `region` declaration inside the workflow, namely `"europe"`.

Shadowing can be useful when a child scope needs a local value with the same name as an outer default value. However, it is also error-prone because readers may not realize which name is being used.

Design options:

- Allow shadowing and clearly specify that inner scopes always take precedence.
- Forbid duplicate names across nested scopes.
- Allow shadowing but require warnings or naming conventions.
- Provide explicit syntax to reference outer names, such as `outer.region` or `global.region`.

Shadowing behavior should not differ between the parser, IDE, and runtime. If the DSL forbids shadowing, errors should point to both the new declaration location and the conflicting declaration.

## 7. Distinguishing Duplicate Declarations and Shadowing

Duplicate declaration and shadowing are two different cases.

- **Duplicate declaration:** two declarations with the same name in a single scope where the DSL requires names to be unique.
- **Shadowing:** two declarations with the same name but located in nested scopes, where the inner declaration hides the outer declaration.

Example of a duplicate declaration:

```text
module inventory {
    let stockLimit = 100
    let stockLimit = 200  # duplicate in the same scope
}
```

Example of shadowing:

```text
let stockLimit = 100

workflow "restock" {
    let stockLimit = 50
}
```

A DSL may allow the second case while rejecting the first. The resolver needs to store the scope of each declaration to distinguish them accurately.

## 8. Namespaces and Qualified Names

A namespace is a mechanism for grouping names to avoid conflicts and organize interfaces. For example:

```text
module sales {
    export entity Customer { ... }
}

module support {
    export entity Customer { ... }
}
```

Both modules have `Customer`, but their qualified names differ:

```text
sales.Customer
support.Customer
```

Qualified names enable precise references when multiple declarations share the same name in different modules. The DSL must specify the namespace separator, how namespaces nest, and whether names are case-sensitive.

A short name can be used when there is only one candidate in the current scope. If there are multiple candidates, the parser or semantic analyzer should report ambiguity and require a qualified name, rather than automatically picking one module based on load order.

## 9. Imports and Import Scopes

Imports allow a module to use declarations exposed publicly by another module.

For example:

```text
import sales.Customer
import billing.Money

entity Invoice {
    customer: Customer
    total: Money
}
```

The DSL needs to define what forms of import exist:

- **Single-name import:** brings only one declaration into the current scope.
- **Namespace import:** allows using qualified names or shortened names according to rules.
- **Aliased import:** renames on import to avoid conflicts.
- **Selective import:** imports only the listed declarations.
- **Re-export:** the current module re-exposes an imported name publicly.

Example with aliases:

```text
import sales.Customer as SalesCustomer
import support.Customer as SupportCustomer

let buyer: SalesCustomer
let helpContact: SupportCustomer
```

Aliases help distinguish two types that share the same short name. It must be determined whether an alias is effective only in the current module or can be passed through dependent modules.

Imports also raise the issue of circular dependencies. If module A imports B and B imports A, the system must define whether that is allowed, and if so, at which phase names are resolved. For configuration DSLs, restricting circular dependencies usually makes loading and checking the model more predictable.

## 10. Scope and Visibility

Scope answers where a name can be found; visibility answers which declarations are allowed to be accessed from outside their owning structure. A DSL may use levels such as:

- `public` or `export`: can be imported and used by other modules.
- `internal`: used only within a module or package.
- `private`: used only within the declaring structure or owning scope.
- `protected`: used only within an inheritance or extension hierarchy, if the DSL supports it.

For example:

```text
module payments {
    export rule "calculate-fee" { ... }
    private const INTERNAL_RATE = 0.025
}
```

Other modules can invoke the public rule but cannot directly access the internal constant. This allows a module to change its implementation without breaking users who depend on the public interface.

Visibility should not be confused with runtime security. A name that is not visible in the DSL does not automatically protect data or prevent access to external systems. Resource access permissions must still be checked at the execution and integration layers.

## 11. Declaration Timing and Name Visibility Rules

A DSL must decide whether a name can be used before it is declared.

### 11.1. Declare-Before-Use

A simple rule is that a name must be declared before its usage site:

```text
let region = "asia"
use region
```

If `use region` is written before `let region`, the resolver reports an undeclared error. This approach is easy to implement and easy to understand, but inconvenient for mutually referencing structures.

### 11.2. Pre-Collected Declarations

Some DSLs collect all declarations in a module before resolving references. In that case, a task can depend on a task written below it:

```text
workflow "release" {
    task "publish" {
        depends_on = ["test"]
    }

    task "test" {}
}
```

This is useful for declarative specifications, where textual order is not necessarily execution order. However, the system must handle duplicate declarations and non-existent references after collecting all symbols.

### 11.3. Forward References

A forward reference is a reference to a declaration that appears after the usage site. A DSL may allow forward references within a module, but restrict them to certain kinds of declarations. For example, task names might be referenced forward, whereas local variables in expressions must be declared first.

Rules should be published per name kind to prevent users from assuming all names behave the same way.

## 12. Symbol Tables and Scope Representation

A resolver typically uses a symbol table to store declarations and scope relationships. A symbol can contain:

- Name and name kind.
- Type or domain object kind.
- Owning scope.
- Declaration location in the source file.
- Visibility and export status.
- Link to the AST node or domain object.
- Version or containing module information.

A simple implementation gives each scope its own name table and a link to its parent scope:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> symbols = new HashMap<>();

    Scope(Scope parent) {
        this.parent = parent;
    }

    void declare(String name, Symbol symbol) {
        if (symbols.containsKey(name)) {
            throw new IllegalArgumentException("Duplicate name: " + name);
        }
        symbols.put(name, symbol);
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
```

`Symbol` is an illustrative data type that can hold declaration information. `resolve` searches in the current scope first, then walks up to parent scopes. A real implementation must add name kind, visibility, namespaces, source location, imports, and shadowing policies.

For large DSLs, the symbol table can be structured as a scope graph, where relationships are not just parent-child but also include imports, exports, namespaces, and module links. A graph model helps represent more complex lookup rules.

## 13. Name Resolution by Symbol Kind

Not all names belong to the same namespace. A DSL may have name kinds such as:

- Variable or constant names.
- Type or entity names.
- Function or operation names.
- Module or namespace names.
- Domain field or property names.
- Event, state, rule, or task names.

There are two common ways to organize them:

1. **A single unified namespace:** every declaration must have a unique name within a scope, regardless of kind.
2. **Multiple namespaces:** type names, variable names, and function names can coincide because they are looked up according to their specific context.

For example, a DSL might allow a type `Order` and a variable `Order` to coexist if the parser and semantic analyzer know which positions require a type and which require a value. However, this can be confusing for authors. Regardless of which model is chosen, context-based lookup and error messages when multiple candidates exist must be defined.

## 14. Property Names and Domain Scopes

In domain-oriented DSLs, property access syntax such as `order.total` combines two steps: resolving the object name `order`, then looking up the property `total` on the object's type.

```text
let order = currentOrder
let amount = order.total
```

The resolver first looks up `order` in the current name scope. Once its type is known to be `Order`, the type checker confirms that `total` is a valid property of `Order` and returns the type `Money`.

A property name does not necessarily need to be placed into the symbol table in the same scope as local variables. It is usually resolved through the type model or object metadata. Separating these two mechanisms avoids confusing a variable named `total` with the `total` property of an entity.

If the DSL supports implicit access, such as writing simply `total` inside an `order` block, it must define the default object (`self`, `this`, or context object) and lookup order. Shorthand syntax should have an explicit reference form when names conflict or when multiple objects are in context.

## 15. Variable Scope and Closures

If a DSL supports functions or lambdas, it must determine how names from outer scopes are used inside functions.

For example:

```text
let minimum = 1000

let eligible = orders.filter(order -> {
    return order.total >= minimum
})
```

The lambda uses the parameter `order` in its own scope and references `minimum` from the outer scope. If the DSL uses lexical scope, the reference `minimum` is bound to the declaration where the lambda is written, independent of where the lambda is called.

A closure is a function together with an environment of captured variables. The DSL must specify whether variables are captured by value or by reference, whether they can be mutated inside the lambda, and what happens if the outer environment changes after the closure is created.

For declarative or business-rule DSLs, immutable capture is usually more predictable. If mutable variable capture is allowed, its impact on determinism and parallel execution capability must be considered.

## 16. Scopes Across Modules and Multiple Files

A DSL project can consist of multiple files. Module scopes and imports determine how names are shared across files.

Example project structure:

```text
project/
  modules/
    sales.dsl
    billing.dsl
    deployment.dsl
  main.dsl
```

The file `sales.dsl` may export `Customer`; `billing.dsl` imports that type to declare `Invoice`; `main.dsl` imports the required modules to assemble the workflow.

The module loader must determine:

- How to locate module files and how to identify modules.
- Whether exported names can be imported directly or require qualified names.
- How to handle duplicate imports or duplicate aliases.
- How to detect missing modules.
- How to handle circular dependencies.
- The order of parsing and name resolution across modules.
- Visibility and re-export rules.

Resolution should not depend on the operating system's file traversal order or the accidental order in which a user opens files. Resolution results must be deterministic from the declarations and import relationships described in the project.

## 17. Dynamic Names and String-Based Access

Some DSLs allow accessing names determined at runtime, for example:

```text
fieldName = input.selectedField
value = record[fieldName]
```

Accessing `record[fieldName]` differs from static access `record.total`: the field name is known only at runtime. This reduces static checking capability and can cause errors if the field does not exist.

If the DSL supports dynamic names, where they are permitted should be restricted, behavior when a field is not found must be defined, and safe checking APIs or functions should be provided. For important fields, static access is generally better because the parser and semantic analyzer can verify both the name and type before execution.

Dynamic names must also be controlled when data access permissions are involved. User-supplied strings should not automatically be allowed to access all internal properties or resources unless the DSL has an explicit allowance policy.

## 18. Name Resolution Error Messages

When a name is not found, the message should help the author determine the cause and how to fix it.

Unhelpful example:

```text
Unknown symbol
```

Better message:

```text
Task "test" not found in workflow "release".
Reference occurs at line 8, column 22.
Available tasks: "compile", "package".
```

Common error cases:

- Undeclared name.
- Name outside the current scope.
- Name not exported or lacking access permission.
- Import pointing to a non-existent module.
- Invalid alias or qualified name.
- Multiple declarations with the same name causing ambiguity.
- Unintentional declaration shadowing.
- Name exists but has the wrong kind, such as using a variable name where a type is required.

Messages should attach to the reference location and, when helpful, the declaration location. If similar names exist, the system can suggest matching names, but should not auto-fix if the change could give the program a different meaning.

## 19. Name Scope and Security

Name scope organizes declaration visibility, but it is not a complete security mechanism. A `private` declaration may not appear in the DSL interface, yet if the runtime still allows unrestricted external API calls, data can still be accessed.

When a DSL allows referencing resources such as files, databases, secrets, or services, separate:

- **Name visibility:** whether a name can be resolved from the current location.
- **Authorization:** whether the user or process has permission to perform the action on the resource.
- **Capability:** whether the execution environment provides the necessary permission or object.

For example, the name `productionDatabase` can be imported into a module, yet the runtime still needs to verify that the executor has permission to access the production database. Successful name resolution should not be treated as proof that an operation is authorized.

## 20. Design Principles for Name Scope

An understandable DSL should have consistent and explainable scoping rules. The following principles are often helpful:

- **Prefer lexical scope:** unless there are special requirements, text-structured scoping is easy to analyze and predict.
- **Limit global scope:** group related names into modules or namespaces.
- **Define shadowing clearly:** allow, forbid, or warn according to a consistent policy.
- **Distinguish duplicate declarations from shadowing:** these two errors need different messages.
- **Use qualified names when needed:** resolve conflicts between modules and same-named types.
- **Publish import/export rules:** define which names are shared and how aliases behave.
- **Specify forward references:** define which kinds of declarations can be referenced ahead of their definition.
- **Separate property names from variable names:** look up properties according to the object's type.
- **Preserve source information:** link symbols with declaration and reference locations to support IDE features and diagnostics.
- **Do not confuse scope with permissions:** check authorization at runtime for sensitive resources.
- **Ensure deterministic results:** the same project and same version must produce identical resolution results, independent of arbitrary load order.

## 21. Process for Building a Name Resolver

Name resolution can be implemented in the following steps:

1. **Create scope structures:** build scopes for the program, modules, blocks, functions, and domain constructs.
2. **Collect declarations:** record name, symbol kind, type, visibility, and source location.
3. **Check duplicate declarations:** detect conflicts within the same scope according to DSL policy.
4. **Establish scope relationships:** link child scopes to parent scopes, modules to namespaces, and imports to imported modules.
5. **Resolve references:** search names according to the defined lookup order.
6. **Handle shadowing and qualified names:** select the appropriate declaration or report ambiguity.
7. **Check symbol kind and type:** confirm the name is used in the right context.
8. **Record bindings in the AST/model:** references are linked to concrete symbols or domain objects.
9. **Emit diagnostics:** report errors at source locations and provide related declaration information.

Some DSLs require two passes: the first pass collects all declarations in a module; the second pass resolves references. This approach supports forward references. Simpler DSLs can resolve immediately during sequential reading if the rules require declare-before-use.

## 22. Comprehensive Example: Scope in a Deployment DSL

Consider a deployment project with a global constant, a module, and a workflow:

```text
const DEFAULT_REGION = "asia"

module deployment {
    export const DEFAULT_TIMEOUT = 30

    workflow "release" {
        let region = DEFAULT_REGION

        task "compile" {
            timeout = DEFAULT_TIMEOUT
        }

        task "publish" {
            let region = "europe"
            targetRegion = region
            depends_on = ["compile"]
        }
    }
}
```

If the DSL uses lexical scope and allows shadowing:

- `DEFAULT_REGION` is found in the global scope.
- `DEFAULT_TIMEOUT` is found in the `deployment` module from child constructs.
- `region` in the workflow has the default value `"asia"`.
- `region` in the `publish` task shadows the workflow's `region` within that task's scope.
- `targetRegion` in the `publish` task references the local `region`, namely `"europe"`.
- `"compile"` in `depends_on` resolves to the `compile` task in the same workflow.

If another module wants to use `DEFAULT_TIMEOUT`, it needs to import the `deployment` module and can only access the name if that declaration is exported. Successful access still does not automatically grant permission to deploy production resources; the runtime must check permissions separately.

## 23. Testing Scope and Name Resolution

The test suite should verify both valid cases and error cases:

- A name in the current scope takes precedence over a name in a parent scope.
- A name in a parent scope is found when there is no local declaration.
- A name in a child scope is not visible from an outer scope.
- Duplicate declarations in the same scope are handled according to policy.
- Shadowing is allowed, warned, or rejected as specified.
- Qualified names point to the correct module and symbol.
- Imports and aliases do not create unexpected conflicts.
- Forward references work properly for supported declaration kinds.
- Property names are checked against the object's type.
- Missing names or incorrect visibility produce messages with clear locations.
- Results do not change when the loading order of unrelated modules changes.

In addition to unit tests for the symbol table, there should be integration tests on complete DSL documents. These examples help confirm that the parser, name resolver, semantic analyzer, and IDE share the same scoping rules.

Name scope determines where a declaration can be seen and how a name usage is bound to that declaration. When a DSL clearly defines global, module, block, and domain scopes; parent-scope lookup; shadowing; namespaces; import/export; and forward references, name resolution becomes deterministic and explainable. Combining a symbol table with source information and type checking helps a DSL catch errors early, support developer tooling, and keep references within the domain model consistent.
