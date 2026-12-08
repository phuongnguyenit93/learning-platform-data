# Namespaces and Imports

## 1. Namespaces and Imports in Name Resolution

In a DSL (Domain-Specific Language), programs are often divided into multiple files, modules, or packages. Each part can declare variables, functions, data types, rules, schemas, or configuration components. When one part of the program uses a name declared elsewhere, the compiler must determine precisely which declaration that name points to.

Two mechanisms commonly used to organize this are **namespaces** and **imports**:

- A **namespace** creates a naming space to group declarations and avoid name collisions between independent components.
- An **import** brings one or more names from another module or namespace into the current scope, making them more convenient to use.

For example, a sales system can have two functions with the same name:

~~~text
namespace billing {
    function calculateFee(order) { ... }
}

namespace shipping {
    function calculateFee(order) { ... }
}
~~~

Both functions are named `calculateFee` but belong to two different namespaces. When calling them, the program can specify:

~~~text
billing.calculateFee(order)
shipping.calculateFee(order)
~~~

Namespaces provide context so names are not ambiguous. Imports allow selecting the declarations needed without writing full namespace paths everywhere.

## 2. Why Does a DSL Need Namespaces?

In a small program, names can be managed in a single scope. However, as the system expands, multiple teams may create components with naturally similar names:

- Both the `billing` module and the `shipping` module have an `Address` type.
- Multiple teams might define `validate` or `normalize` functions.
- Different rules might both use the names `active` or `eligible`.
- A library uses the name `Order` while the application has its own `Order` type.

If all declarations reside in one global namespace, the system easily suffers from name conflicts. Users have to create long and awkward names like `BillingOrderAddress` or `ShippingOrderAddress` to distinguish them.

Namespaces solve this problem by dividing names into groups:

~~~text
billing.Address
shipping.Address
sales.Order
warehouse.Order
~~~

This brings the following benefits:

1. **Avoiding conflicts:** modules can use the same short names while remaining distinguishable.
2. **Expressing ownership:** the path indicates which domain or module a component belongs to.
3. **Organizing APIs:** users find functions, types, and rules by functional group.
4. **Supporting extensibility:** new libraries can add declarations with minimal impact on existing names.
5. **Improving readability:** qualified names provide context when reading large programs.
6. **Supporting access control and governance:** the system can apply policies by module or namespace.

A namespace is a name-organization mechanism. It does not necessarily correspond one-to-one with directories, files, physical packages, or deployed services. One namespace can span multiple files; one file can declare multiple namespaces if the DSL permits.

## 3. How Do Namespaces, Modules, Packages, and Scopes Differ?

These concepts are related but not synonymous:

| Concept | Primary Role | Example |
|---|---|---|
| Namespace | Groups names and creates qualified identifiers | sales.Order |
| Module | Unit of source code or compilation with an interface and dependencies | module sales.orders |
| Package | Unit of distribution or library organization by ecosystem convention | com.example.sales |
| Scope | Determines where a declaration is effective | A local variable inside a function |
| File | Physical storage unit | orders.dsl |

A module can declare one or more namespaces. A namespace can contain multiple modules or be extended across multiple files, depending on the language design. Scope is usually smaller and tied to program constructs such as blocks, functions, or rules.

For example:

~~~text
module sales.orders {
    namespace sales.ordering {
        type Order { ... }
        function submit(order: Order) { ... }
    }
}
~~~

In this example, `module sales.orders` is the source or compilation unit; `namespace sales.ordering` is the naming space into which declarations are placed. Local variables inside `submit` still have their own scope.

When designing a DSL, the relationship between modules and namespaces should be clearly stated. If the two concepts are used interchangeably without rules, users will struggle to understand imports, dependency management, and access control.

## 4. Simple Names and Qualified Names

An identifier can be written as a simple name or a qualified name:

- **Simple name:** a name without a namespace path, such as `Order` or `calculateFee`.
- **Qualified name:** a name accompanied by a namespace or module, such as `sales.orders.Order` or `billing.calculateFee`.

For example:

~~~text
namespace sales.orders {
    type Order { ... }
}

let current: sales.orders.Order;
~~~

A qualified name always clearly indicates the origin of the declaration if namespace rules are unique. A simple name is shorter but must be resolved based on imports and the current scope.

A DSL can also support relative names, interpreted based on the current namespace:

~~~text
namespace sales.checkout {
    import sales.orders.Order;

    function createOrder(): Order {
        ...
    }
}
~~~

Here `Order` is a simple name imported from `sales.orders`. Without an import, the DSL can require a qualified name or search in the current namespace according to defined rules.

## 5. Declaring Namespaces

A DSL can use a namespace block:

~~~text
namespace inventory {
    type Product {
        id: ProductId;
        name: String;
        availableQuantity: Integer;
    }

    function canFulfill(product: Product, quantity: Integer): Boolean {
        return product.availableQuantity >= quantity;
    }
}
~~~

Declarations inside belong to the `inventory` namespace. The qualified name of the `Product` type is `inventory.Product`; the qualified name of the `canFulfill` function is `inventory.canFulfill`.

Another syntax uses a namespace declaration at the top of the file:

~~~text
namespace inventory;

type Product { ... }
function canFulfill(product: Product, quantity: Integer): Boolean { ... }
~~~

In this style, all file-level declarations belong to the `inventory` namespace. Which style is appropriate depends on the DSL, but it is necessary to specify:

- Are namespaces case-sensitive?
- Are namespace segments separated by dots, slashes, or another symbol?
- Can namespaces be nested?
- Can a single namespace be declared across multiple files?
- Is a default or global namespace allowed?
- Can a module export multiple namespaces?

### 5.1. Nested Namespaces

Namespaces can be hierarchical to reflect domains and capabilities:

~~~text
namespace commerce.orders {
    type Order { ... }
}

namespace commerce.payments {
    type Payment { ... }
}
~~~

The qualified names are `commerce.orders.Order` and `commerce.payments.Payment`, respectively. Namespace hierarchies should reflect a structure meaningful to users, rather than necessarily mirroring the entire directory structure.

### 5.2. Namespaces Spanning Multiple Files

Some languages allow multiple files to contribute declarations to the same namespace:

~~~text
// orders.dsl
namespace commerce.orders;
type Order { ... }
~~~

~~~text
// order-functions.dsl
namespace commerce.orders;
function calculateTotal(order: Order): Money { ... }
~~~

If this organization is supported, the compiler must merge declarations and detect duplicate names across the entire namespace after loading the relevant files. Results should not depend on file reading order unless the language explicitly publishes such a rule.

## 6. Importing a Specific Declaration

An import enables using the simple name of a declaration belonging to another namespace:

~~~text
import sales.orders.Order;
import billing.money.Money;

function invoice(order: Order): Money {
    ...
}
~~~

The compiler records imports in the name resolution environment. When encountering `Order`, it finds the corresponding declaration according to import rules. Specific imports help readers see which components a program depends on.

An import can point to:

- Data types or classes.
- Module-level functions or methods.
- Constants or enums.
- Rules, policies, or schemas.
- Submodules or namespaces.

Not every DSL allows importing all kinds of declarations. For instance, a configuration DSL might only import schemas and permitted functions, disallowing arbitrary executable code imports.

## 7. Namespace Imports and Wildcard Imports

Some DSLs allow importing all exported declarations from a namespace:

~~~text
import sales.orders.*;

let order: Order;
let result = calculateTotal(order);
~~~

Wildcard imports reduce the number of import lines when using many declarations from the same namespace. However, they also make the origin of names less obvious. If the namespace later adds a declaration whose name collides with a name imported from elsewhere, the program can become ambiguous.

For example:

~~~text
import billing.*;
import shipping.*;

let address: Address;
~~~

If both namespaces export `Address`, the compiler needs to detect the conflict. It should not silently pick one declaration based on import order unless such a precedence rule is explicitly designed and documented.

In DSLs used for critical configurations, explicit imports are usually easier to control than wildcard imports. Wildcard imports can be restricted to certain contexts or unsupported altogether.

## 8. Import Aliases

An alias assigns an alternative name to an imported declaration or namespace. It is useful when names are long or collide:

~~~text
import billing.Address as BillingAddress;
import shipping.Address as ShippingAddress;

let invoiceAddress: BillingAddress;
let deliveryAddress: ShippingAddress;
~~~

Aliases can also be given to an entire namespace:

~~~text
import commerce.orders as orders;
import commerce.payments as payments;

let current: orders.Order;
let payment: payments.Payment;
~~~

Aliases keep names short while still showing their origin. A DSL must decide:

- Must an alias be unique within the current scope?
- Can an alias collide with a locally declared name?
- Is it allowed to import multiple names with the same alias?
- Can an alias be re-exported to other modules?
- Is the original qualified name still accessible after aliasing?

Typically, an alias is effective only in the file or module containing the import. It does not automatically rename the declaration in the source module.

## 9. Selective Imports and Renaming Multiple Declarations

A selective import syntax can group declarations from the same namespace:

~~~text
from sales.orders import Order, OrderStatus, calculateTotal;
~~~

Some DSLs allow aliasing individual names:

~~~text
from billing.money import Money as CurrencyAmount;
~~~

Selective imports make the dependency list clear. Reading the top of the file, maintainers know which components the module uses. It also helps compilers or analysis tools determine precisely which names can appear in scope.

If the syntax supports importing multiple names, it must specify how to handle cases where a name does not exist or is not exported. Usually, this is a name resolution error at the import site, accompanied by suggestions of similar names if the compiler can find them.

## 10. Visibility: Public, Private, and Protected

Namespaces define name groups; visibility defines where a declaration may be used.

For example:

~~~text
namespace billing {
    public type Money { ... }

    public function calculateTax(invoice: Invoice): Money {
        return internalTaxFormula(invoice);
    }

    private function internalTaxFormula(invoice: Invoice): Money {
        ...
    }
}
~~~

Another module can import `Money` and `calculateTax` if they are exported. It cannot import `internalTaxFormula` if that declaration is private.

Common access levels:

| Access Level | Typical Scope |
|---|---|
| public/exported | Other modules are allowed to use it |
| internal/module | Only components within the same module |
| private | Only within the current declaration or module per DSL rules |
| protected | Accessible in the current type and extending types if the DSL supports inheritance |

Actual access-level names and scopes depend on the language. A DSL may need only `public` and `private` to keep the model simple. Importantly, imports must not bypass visibility: knowing a qualified name does not imply having permission to use that declaration.

## 11. Name Resolution Rules with Multiple Sources

When the compiler encounters a simple name, it needs to find the right declaration in a deterministic order. An illustrative strategy:

1. Search local variables or declarations in the nearest scope.
2. Search parent scopes in nesting order.
3. Search declarations in the current namespace.
4. Search explicitly imported names.
5. Search names from wildcard imports if the DSL supports them.
6. Search declarations from the default namespace or standard library if specified.
7. If still not found, report an undefined name error.

This is only an example policy. The DSL must publish its exact order, especially when the same name can appear in multiple sources. If multiple candidates exist at the same priority level, the compiler should report an ambiguity error instead of choosing arbitrarily.

For example:

~~~text
namespace sales {
    type Order { ... }
}

namespace shipping {
    type Order { ... }
}

namespace checkout {
    import sales.Order;

    function submit(order: Order) { ... }
}
~~~

In `checkout`, `Order` is explicitly imported from `sales`. If `shipping.Order` is also imported without an alias, the name `Order` has two candidates and must be treated as a conflict under the import policy.

### 11.1. Local Names and Imported Names

If a local variable collides with an imported name, the DSL needs to determine which name takes precedence. Some languages allow local declarations to shadow imports; others report an error to avoid confusion.

For example:

~~~text
import sales.Order;

function process() {
    let Order = "draft";
    ...
}
~~~

If shadowing is allowed, inside the function `Order` might be a string variable instead of the type `sales.Order`. This easily causes confusion. In business-domain DSLs, local declarations can be forbidden from shadowing imported types or functions.

## 12. Symbol Table and Import Graph

To resolve names in a multi-module program, the compiler typically maintains a symbol table and a dependency graph.

The **symbol table** stores information about declarations:

- Simple name and qualified name.
- Symbol kind: type, function, variable, rule, or module.
- Owning namespace.
- Visibility and export status.
- Declaration location.
- Type or signature.

The **import graph** describes dependency relationships between modules. If module A imports B, the graph has an edge A -> B.

For example:

~~~mermaid
flowchart TD
    A["checkout"] --> B["sales.orders"]
    A --> C["billing.money"]
    B --> D["common.types"]
    C --> D
~~~

The compiler can use the graph to determine loading and compilation order. In the example, `checkout` depends on `sales.orders` and `billing.money`; both depend on `common.types`.

If there is a dependency cycle:

~~~mermaid
flowchart LR
    A["module A"] --> B["module B"]
    B --> C["module C"]
    C --> A
~~~

The DSL must decide whether circular imports are allowed. If not, the compiler must detect the cycle and report an error. If allowed, rules are needed to handle forward declarations, initialization, and symbol linking to avoid incomplete states.

## 13. Circular Imports and Dependency Management

Circular imports can complicate name resolution and compilation:

~~~text
// a.dsl
module a;
import b.B;
type A { value: B; }
~~~

~~~text
// b.dsl
module b;
import a.A;
type B { value: A; }
~~~

Some languages allow mutual type references if only the name needs to be known and the structure can be linked later. Some languages forbid dependency cycles to keep compilation order simple.

Common strategies:

- **Forbid cycles:** the import graph must be a DAG (directed acyclic graph). The compiler reports cycles and shows the path causing the cycle.
- **Allow forward references:** names can be registered first, and full definitions analyzed afterward.
- **Separate interface and implementation:** modules expose signatures or schemas first, while implementations are linked later.
- **Use a foundational module:** move shared types to an independent module to reduce circular dependencies.

Circular imports should not be resolved by ignoring errors or loading modules in an arbitrary order. Doing so can make results depend on the build environment.

## 14. Imports and the Standard Library

A DSL typically has a set of standard declarations such as numeric types, strings, dates/times, conversion functions, or collection operations. They can be provided in a standard namespace:

~~~text
import std.time.Date;
import std.money.Money;
import std.collections.List;
~~~

A DSL can also automatically bring certain standard names into scope without requiring imports. This is convenient for authors, but can make name origins less clear and cause conflicts when the standard library adds new names.

If there is a default namespace, it is necessary to specify:

- Which names are brought in automatically?
- Which standard library version is used?
- Can users shadow standard names?
- Can the default namespace be disabled?
- Could new names in the standard library make older programs ambiguous?

For reproducible programs, the DSL version and standard library should be pinned to the compilation environment or dependency manifest.

## 15. Conditional Imports and Dynamic Imports

Some DSLs may allow environment-dependent imports:

~~~text
if environment == "production" {
    import config.production;
} else {
    import config.development;
}
~~~

This syntax is only an illustrative example; many compilers do not allow imports inside runtime branches because imports typically need to be resolved before execution.

If an import depends on a condition, it must be determined whether the condition is known at compile time or runtime. Static imports are normally processed at compile time, allowing the compiler to fully check names and types. Dynamic imports can load modules at runtime, but missing module or version mismatch errors may only surface at runtime.

For critical configuration and rule DSLs, static imports are usually easier to control. If dynamic module loading is needed, use a registry API or loader with a clear contract, source verification, version checking, and permission restrictions.

## 16. Namespaces and Imports in Security

Namespaces and imports do not by themselves create security boundaries. They primarily organize identifiers and dependencies. However, the system can combine them with visibility and capabilities to restrict what a program is allowed to use.

For example:

~~~text
import std.math.*;
import approved.reporting.generateReport;

// Do not allow direct import of the system.files namespace
// in policies running in an untrusted environment.
~~~

A secure runtime needs to control:

- Which namespaces are allowed to be imported in each environment.
- Which trusted registries packages or modules come from.
- Which functions or capabilities are exported.
- Package versions and signatures.
- Permissions of modules to read data, access files, or access the network.
- How imported modules and invoked functions are audited.

Hiding a name with `private` should not be treated as a complete security measure. Resource access permissions must be controlled at runtime or at an authoritative execution boundary.

## 17. Versioning Namespaces, Modules, and Imports

As libraries evolve, the same qualified name can behave differently across versions. For example, `sales.orders.Order` in version 1 might have a `status` field, while in version 2 it adds new states or changes structure.

A DSL can manage versions via packages:

~~~text
dependency sales.orders version "2.3.1";
import sales.orders.Order;
~~~

Or via versioned aliases:

~~~text
import sales.orders.v2 as orders;
~~~

These are illustrative syntax styles. Whichever approach is chosen, the system should:

- Explicitly record dependency versions.
- Lock versions in reproducible build environments.
- Detect imports to non-existent or incompatible packages.
- Maintain compatibility and deprecation policies.
- Avoid having names in the same namespace point to different contents without version metadata.

Importing a name should not silently pull the latest version if doing so changes the behavior of deployed programs without review.

## 18. Diagnosing Namespace and Import Errors

The compiler should provide specific error messages rather than merely reporting that a name could not be found.

Some common errors:

| Illustrative Error Code | Cause | Resolution Hint |
|---|---|---|
| NS001 | Namespace does not exist | Check module or package name |
| NS002 | Name is not exported | Check visibility |
| NS003 | Ambiguous simple name | Use a qualified name or alias |
| IM001 | Imported module does not exist | Check dependencies and registry |
| IM002 | Circular import is forbidden | Split modules or move shared types |
| IM003 | Incompatible module version | Choose a supported version |
| IM004 | Duplicate import or conflicting alias | Remove redundant import or rename alias |

Diagnostic example:

~~~text
ERROR NS003: Ambiguous name 'Address'.
  Imported candidates:
    billing.Address
    shipping.Address
  Hint: Use a qualified name or import one candidate with an alias.
~~~

This message indicates which name is ambiguous and lists the candidates. The author can fix it with:

~~~text
import billing.Address as BillingAddress;
import shipping.Address as ShippingAddress;
~~~

The compiler should also report the location of the invalid import statement and related declarations if available. That speeds up error resolution in multi-module projects.

## 19. Complete Example: Organizing a Sales DSL

Suppose a system has three modules: orders, payments, and shipping.

Orders declaration file:

~~~text
namespace commerce.orders;

public type Order {
    id: OrderId;
    customerId: CustomerId;
    total: Money<VND>;
}

public function calculateTotal(order: Order): Money<VND> {
    ...
}
~~~

Payments declaration file:

~~~text
namespace commerce.payments;

public type Payment {
    orderId: OrderId;
    amount: Money<VND>;
}

public function authorize(payment: Payment): AuthorizationResult {
    ...
}
~~~

Shipping declaration file:

~~~text
namespace commerce.shipping;

public type Address { ... }
public function estimate(address: Address): Duration { ... }
~~~

The `checkout` module uses these declarations:

~~~text
namespace commerce.checkout;

import commerce.orders.Order;
import commerce.orders.calculateTotal;
import commerce.payments.Payment;
import commerce.payments.authorize;
import commerce.shipping.Address as ShippingAddress;
import commerce.shipping.estimate;

function checkout(order: Order, address: ShippingAddress) {
    let amount = calculateTotal(order);
    let payment = Payment(order.id, amount);
    let authorization = authorize(payment);
    let deliveryTime = estimate(address);

    return CheckoutResult(authorization, deliveryTime);
}
~~~

The compiler processes the program through the following high-level steps:

1. Read the namespace of the `checkout` module.
2. Load and verify the imported modules.
3. Check the visibility of `Order`, `calculateTotal`, `Payment`, `authorize`, `Address`, and `estimate`.
4. Register imported names along with the alias `ShippingAddress` into the current environment.
5. Resolve names in the `checkout` function signature and function body.
6. Check argument types, return types, and accessed properties.
7. Report errors if there are missing names, conflicts, or invalid dependencies.

The example shows that namespaces keep qualified names structured, while imports let the `checkout` code use needed names without repeating the full path.

## 20. Practical Design of Namespaces and Imports

When designing a new DSL or reorganizing an existing one, the following points should be decided:

1. **Choose naming conventions.** What hierarchy do namespaces use, are they case-sensitive, and how are qualified names written?
2. **Define the module unit.** Does a module correspond to a file, a package, or an independent compilation unit?
3. **Specify visibility.** Which declarations are exported and which are internal only?
4. **Choose import forms.** Are single-name imports, namespace imports, aliases, and wildcards supported?
5. **Define resolution order.** How are local scope, current namespace, and imports prioritized?
6. **Handle conflicts.** Do duplicate names or conflicting aliases produce errors or follow a precedence rule?
7. **Manage dependencies.** Are cycles allowed in the import graph, and how are they detected?
8. **Manage versions.** How are packages and the standard library version-pinned?
9. **Design diagnostics.** Errors for missing namespaces, missing exports, ambiguity, and dependency cycles need specific messages.
10. **Integrate security.** Only allow importing packages, capabilities, and release sources that are trusted.

Some practical guidelines:

- Prefer qualified names when needed to eliminate ambiguity.
- Use explicit imports for critical dependencies.
- Use aliases when two declarations share the same name or namespaces are overly long.
- Limit wildcard imports in large modules.
- Keep namespaces reflecting a stable business domain; avoid changing them merely due to directory refactoring.
- Avoid circular dependencies; move shared types or contracts to a foundational module.
- Record dependency versions so builds and runtimes are reproducible.

## 21. Conclusion

Namespaces and imports are two core mechanisms for organizing names in a multi-module DSL. Namespaces create qualified identifiers and prevent collisions between declaration groups. Imports allow selectively using names exported from other modules, with options such as explicit imports, wildcards, or aliases.

For predictable name resolution, a DSL must clearly define the relationships between namespaces, modules, and scopes; visibility rules; name lookup order; conflict handling; and circular dependency policies. Compilers typically use a symbol table together with an import graph to load modules, check access permissions, and bind declarations.

When designing, keep qualified names stable, use intentional imports, report ambiguity errors clearly, and lock library versions. These rules keep DSL programs readable, extensible, and less prone to name conflicts as the system grows.
