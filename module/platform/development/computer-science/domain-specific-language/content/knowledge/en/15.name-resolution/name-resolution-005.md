# Name Shadowing

In a Domain-Specific Language (DSL), users name variables, entities, properties, data types, rules, functions, and other components. When multiple declarations share the same name across different scopes, the name resolver must determine which declaration a reference points to. A common situation is **name shadowing**: a declaration in a closer scope has the same name as a declaration in an outer scope, causing references in the closer scope to bind to the new declaration instead of the outer one.

For example, a DSL allows declaring a global variable `discountRate` and a local variable with the same name inside a rule:

~~~text
let discountRate = 0.05;

rule "special customer" {
    let discountRate = 0.10;
    applyDiscount(order.total * discountRate);
}
~~~

If the DSL uses nested lexical scopes and a nearest-match lookup rule, the `discountRate` reference in the rule body points to the local variable with value `0.10`. The outer declaration still exists, but is shadowed within the inner scope.

Name shadowing is part of scope and name resolution design. It can help reuse familiar names in a narrow context, yet it can also confuse readers, change meaning when adding a new declaration, or hide an important function, type, or built-in component. Therefore, the DSL specification must clearly define which names can be shadowed, which scopes allow it, how to reference outer names, and how tooling warns when there is a risk of confusion.

## 1. Concept of Name Shadowing

### Scopes and Declarations

A **declaration** introduces a name into the language environment. Depending on the DSL, a declaration can create a variable, constant, parameter, type, entity, function, action, policy, or module.

A **scope** is the program region in which a declaration can be referenced according to name resolution rules. A scope can be created by a module, block, function, rule, loop, `let` expression, match pattern, or a DSL-specific construct.

For example:

~~~text
let taxRate = 0.08;

policy InvoicePolicy {
    let taxRate = 0.10;
    calculate invoice.total * taxRate;
}
~~~

In this example, `taxRate` at the policy level can shadow `taxRate` at the module level. Names are looked up in the nearest scope first; if not found, the resolver continues searching in enclosing scopes.

### Definition of Name Shadowing

A declaration `D_inner` shadows a declaration `D_outer` if:

1. Both declarations have the same name according to the DSL's name-comparison rules.
2. `D_inner` resides in a scope nested inside `D_outer`'s scope, or has higher lookup precedence under DSL rules.
3. A reference in the affected region resolves to `D_inner` instead of `D_outer`.

Conceptual example:

~~~text
outer scope:
    name -> declaration A

    inner scope:
        name -> declaration B
        reference name -> declaration B
~~~

Declaration B shadows A for references in the inner scope where B is visible. Upon leaving the inner scope, a reference `name` can once again resolve to A.

### Does Shadowing Erase the Outer Declaration?

No. Shadowing is a rule for selecting a declaration when resolving a reference in a context. It does not necessarily delete, overwrite, or alter the outer declaration. The outer declaration can still be used in other scopes, or referenced by a qualified name if the DSL supports qualified names.

For example:

~~~text
let mode = "production";

workflow Deployment {
    let mode = "dry-run";
    log(mode);          // "dry-run"
    log(root.mode);     // "production", if root is the root namespace
}
~~~

The syntax `root.mode` is only an illustrative example. A DSL must clearly define the mechanism for accessing shadowed names; one cannot assume every language has a `root` keyword or similar syntax.

## 2. How Names Resolve in Nested Scopes

Shadowing is typically tied to **lexical scope**. When encountering a reference, the resolver starts from the scope containing the reference and walks outward through enclosing scopes.

### Nearest-Name Lookup Rule

A common algorithm:

1. Determine the current scope of the reference.
2. Search for a matching declaration in the current scope.
3. If there is a single valid declaration, select that declaration.
4. If none, move to the parent scope.
5. Repeat until the root scope or permitted lookup namespace is reached.
6. If not found, report an undeclared name error.
7. If there are multiple indistinguishable declarations at the same priority level, report an ambiguity error instead of choosing arbitrarily.

For example:

~~~text
module Orders {
    let limit = 100;

    workflow ProcessOrder {
        let limit = 50;

        step Validate {
            let limit = 20;
            require order.quantity <= limit;
        }
    }
}
~~~

In `Validate`, `limit` resolves to `20`. If the reference appears in `ProcessOrder` outside `Validate`, it resolves to `50`. If the reference appears at the `Orders` module level, it resolves to `100`.

### Scope Model

~~~mermaid
flowchart TD
    A[Module Orders: limit = 100]
    B[Workflow ProcessOrder: limit = 50]
    C[Step Validate: limit = 20]
    A --> B
    B --> C
    C --> D[Reference limit]
    D --> E[Select nearest declaration: 20]
~~~

The diagram shows the search path from the innermost scope outward. If the current scope has a declaration with the same name, outer declarations are not selected for that reference under the nearest-name rule.

### Scope Boundaries

The DSL must specify which constructs create a new scope. For example, curly braces may create a block scope; a `rule` may create its own scope; lambda parameters may be effective only inside the lambda body; loop variables may be effective only inside the loop body.

Do not assume every pair of parentheses or braces creates a scope. Parentheses merely grouping an expression may not create a scope. For example:

~~~text
let rate = 0.1;
let total = (subtotal + tax) * rate;
~~~

Parentheses around an expression only change how operations are grouped, without necessarily creating a new scope. The specification must distinguish grouping syntax from scope-forming constructs.

## 3. Kinds of Names That Can Be Shadowed

Shadowing does not apply solely to variables. Depending on how the DSL organizes namespaces, many declaration kinds can share names or have separate precedence rules.

| Name Kind | Example | Design Question |
|---|---|---|
| Variables and constants | `let amount = ...` | Can a local variable shadow a module variable? |
| Parameters | `rule(order) { ... }` | Does a parameter shadow an outer variable with the same name? |
| Functions or actions | `approveOrder()` | Can a local function shadow a built-in function? |
| Types and entities | `entity Customer` | Can a local type shadow an imported type? |
| Properties | `order.status` | Are properties looked up in a separate namespace? |
| Rules or policies | `rule Discount` | Does a same-named rule in a child module shadow a parent module rule? |
| Modules or namespaces | `module Billing` | Can a module alias shadow another module name? |
| Event names | `event OrderCreated` | Does a local event take precedence over an imported event? |
| Built-ins | `now()`, `currentUser()` | Can users declare names colliding with built-ins? |

A DSL can use multiple independent namespaces: variable namespace, type namespace, action namespace, and module namespace. In that case, the same name string can be valid in different namespaces. For example, `Customer` can simultaneously be a type name and a variable name if the language defines two separate namespaces. If the DSL has only one shared namespace, this case may be a duplicate declaration or shadowing.

## 4. Distinguishing Shadowing, Hiding, Overloading, and Overriding

These terms are often used interchangeably in programming language literature. Specific terminology can vary across languages, but they should be distinguished by nature to make the DSL specification clear.

### Shadowing

Shadowing occurs when a declaration in a closer scope has the same name as a declaration in an enclosing scope, causing references in the closer scope to select the nearest declaration.

~~~text
let status = "global";

rule Process {
    let status = "local";
    log(status); // references the local status
}
~~~

### Hiding

Hiding is often used to describe a declaration obscuring or making a name in another scope invisible through normal lookup. In some object-oriented languages, a member name in a subclass can hide a member of the same name in a superclass, especially when signatures are incompatible or the member is not an overridden method.

Conceptual example:

~~~text
type Base {
    field code: String;
}

type Derived extends Base {
    field code: Integer;
}
~~~

If the DSL supports model inheritance and allows subclass members to hide superclass members, it must specify how to access the original member, type checking, and compatibility impact.

### Overloading

Overloading is having multiple declarations with the same name but different signatures, typically distinguished by parameter count or types. The resolver chooses the matching version based on argument types and overload resolution rules.

~~~text
function format(value: Money): Text;
function format(value: Date): Text;

format(order.total);
format(order.createdAt);
~~~

The two `format` functions do not necessarily shadow each other. They are overloads in the same candidate set. If no overload fits or multiple overloads fit equally well without a precedence rule, the resolver must report an ambiguity error.

### Overriding

Overriding is when a subtype provides a replacement implementation for an overridable method of a supertype, usually preserving the signature contract and participating in dynamic dispatch.

~~~text
type BaseNotifier {
    method send(message: Text) { ... }
}

type EmailNotifier extends BaseNotifier {
    override method send(message: Text) { ... }
}
~~~

Here, `EmailNotifier.send` replaces the parent method's behavior when dispatched on an object whose actual type is `EmailNotifier`. This is a polymorphism mechanism, different from a local variable shadowing an outer variable.

### Comparison Table

| Concept | Typical Condition | Selection or Behavior |
|---|---|---|
| Shadowing | Same name in nested scopes. | Reference selects the declaration with the highest scope priority. |
| Hiding | One declaration makes another name/member invisible via normal lookup. | Depends on the language's scoping or inheritance rules. |
| Overloading | Same name in one declaration set, different signatures. | Selected by types and overload resolution rules. |
| Overriding | Subtype re-implements an overridable method of supertype. | Dispatched according to the object's runtime type. |

A DSL might not support inheritance, overloading, or overriding. There is no need to introduce these mechanisms merely because they exist in the host language. Use terminology that matches the actual features the DSL provides.

## 5. Shadowing of Variables, Parameters, and Loop Variables

Variables and parameters are the most common cases of shadowing in DSLs expressing expressions, rules, and workflows.

### Local Variable Shadowing an Outer Variable

~~~text
let threshold = 100;

rule LargeOrder {
    let threshold = 500;
    require order.total >= threshold;
}
~~~

Inside `LargeOrder`, the threshold `500` is used. If the author wants to use the global threshold `100`, the DSL needs to provide a qualified name or an explicit access mechanism.

### Parameter Shadowing an Outer Variable

~~~text
let customer = defaultCustomer;

function calculateDiscount(customer: Customer) {
    return customer.discountRate;
}
~~~

Inside the function body, `customer` references only the parameter. The outer variable with the same name is not selected by unqualified name lookup.

### Loop Variables

~~~text
let item = defaultItem;

for each item in order.items {
    process(item);
}

process(item); // outer variable if loop scope has ended
~~~

If the loop variable is effective only inside the loop body, it shadows the outer variable inside the body without modifying the outer variable. The DSL must determine whether the loop variable persists after the loop and whether each iteration creates a new binding or reuses the same binding.

### Pattern Binding

A pattern-matching construct can create new variables:

~~~text
match payment {
    Accepted(amount) => approve(amount),
    Rejected(reason) => reject(reason)
}
~~~

The names `amount` and `reason` are effective only in their respective branches. If an outer variable is also named `amount`, the pattern binding can shadow it within the branch. Exact scope must be specified to prevent unintended references.

## 6. Shadowing in Nested Expressions and Lambdas

Embedded DSLs or DSLs with function expressions often create many small scopes. Lambdas, closures, and query expressions can declare parameters with the same names as outer variables.

For example:

~~~text
let threshold = 100;

orders.filter(order => {
    let threshold = order.minimumTotal;
    order.total >= threshold
});
~~~

Inside the lambda, the local `threshold` shadows the outer variable. This can be valid, but if readers fail to notice the nested scope, they may think the condition uses the `100` threshold.

### Capture and Closures

A closure can reference a variable from an outer scope if there is no declaration with the same name in the inner scope.

~~~text
let minimum = 100;

let predicate = order => order.total >= minimum;
~~~

`minimum` is captured from the enclosing scope. If the lambda declares a local variable also named `minimum`, the reference inside the lambda can be shadowed and no longer capture the outer variable.

~~~text
let minimum = 100;

let predicate = order => {
    let minimum = order.specialThreshold;
    order.total >= minimum
};
~~~

Here, `minimum` in the final expression is a local variable of the lambda. When designing a DSL, distinguish capture from shadowing and determine whether captured variables are read by value at closure creation time or via a mutable binding.

### Shadowing and Binding Lifetime

Scope determines where a name can be used; lifetime determines how long a binding or value exists. The two concepts are related but not identical. A variable may no longer be visible by name after leaving a scope while its value still persists because a closure holds a reference to that binding.

A DSL with closures needs to specify:

- Are local variables captured by value or by reference?
- Can a binding be mutated after the closure is created?
- If a name is shadowed in a child scope, is a previously created closure affected?
- Is capturing uninitialized variables or variables shorter-lived than the closure allowed?

## 7. Shadowing Across Namespaces, Modules, and Imports

A DSL may support modules, packages, or namespaces to organize declarations. When multiple modules have components with the same name, the resolver needs precedence rules and qualified identifier syntax.

### Imports and Local Names

~~~text
import Finance.Payment;

module Checkout {
    entity Payment { ... }

    let payment: Payment;
}
~~~

In this example, `Payment` may refer to the local type `Checkout.Payment` instead of the imported type `Finance.Payment`, if the DSL prioritizes local declarations. To prevent this behavior from causing surprises, the DSL can report a conflict error or require a qualified name.

### Qualified Names

Qualified names can eliminate ambiguity:

~~~text
let localPayment: Checkout.Payment;
let externalPayment: Finance.Payment;
~~~

Qualified names are also useful when users want to access a declaration that has been shadowed. The DSL needs to specify the root namespace, aliases, segment separators, and segment-by-segment resolution rules.

### Import Aliases

~~~text
import Finance.Payment as ExternalPayment;

let payment: ExternalPayment;
~~~

An alias creates a new name in the module scope. If an alias collides with a local declaration, the DSL must define whether that is a duplicate-name error or follows a precedence order. File processing order must never determine which alias is chosen.

### Suggested Lookup Precedence

A DSL may choose a lookup order such as:

1. Local bindings in the current expression or block.
2. Parameters of the function, lambda, or rule.
3. Declarations in the current module.
4. Explicitly imported declarations.
5. Declarations in parent namespaces per published rules.
6. Built-ins or the standard library.

This is only an illustrative order. Some DSLs prioritize imports, some require qualified names, and some separate namespaces by name kind. The specification must publish the actual order and avoid hidden precedence tiers.

## 8. Shadowing Built-In Names and Built-In Functions

DSLs often provide built-in functions or values such as `now`, `currentUser`, `sum`, `min`, `max`, `emit`, or `log`. If users are permitted to declare the same names, built-ins can be shadowed.

For example:

~~~text
let now = "not-a-time";

rule Expiration {
    require promotion.endsAt > now;
}
~~~

If `now` is normally a built-in returning the current time, the local declaration can turn the reference inside the rule into a text string. This can be a subtle bug because the syntax remains valid.

### Possible Policy Choices

- **Forbid shadowing built-ins:** reserved names cannot be redeclared.
- **Allow with warning:** the program is valid, yet the compiler emits a warning.
- **Allow with namespace:** built-ins must be called via a namespace such as `std.now()`.
- **Local takes precedence:** local declarations are chosen; built-ins are accessed only via qualified names.
- **Separate namespaces:** variables and functions can use the same lexeme if the DSL specifies two separate namespaces.

For built-in functions with security or access-control effects, silent shadowing that alters meaning should be avoided. For instance, shadowing an `authorize` or `audit` function could prevent a critical rule from performing its intended behavior.

## 9. Shadowing in Model Inheritance

Some DSLs model types, entities, or components with inheritance relationships. Then, a member name of a child type can coincide with a member name of a parent type.

~~~text
type BaseOrder {
    field status: Text;
    method total(): Money;
}

type SpecialOrder extends BaseOrder {
    field status: SpecialOrderStatus;
}
~~~

If the DSL allows `SpecialOrder.status` to shadow `BaseOrder.status`, it must answer:

- What type does accessing `specialOrder.status` return?
- Can the original field be accessed using qualified syntax or `super`?
- Is shadowing compatible with the parent type?
- When using a `SpecialOrder` object through a `BaseOrder` reference, which field is seen?
- If a member has the same name but a different type, must it be forbidden to avoid breaking the contract?

### Data Fields and Methods

In many languages, data fields do not have dynamic dispatch like methods. A same-named field in a child type may hide the parent field, while a method can override and be selected according to runtime type. If the DSL supports both, do not use the same resolution rule for every member kind.

### Static Members and Instance Members

Static member names can be looked up by type or namespace; instance members are looked up on the object's type. Having the same name in both places can create ambiguity if syntax does not distinguish them. Lookup and type-checking rules must be clearly specified.

## 10. Shadowing in Lexical Scope vs. Dynamic Scope

In **lexical scoping**, name resolution is determined by source structure and enclosing scopes at the declaration site. This is the common model in modern languages.

In **dynamic scoping**, variable lookup can depend on the active call chain at runtime. Then the same expression can see different bindings depending on the call path.

Conceptual example:

~~~text
let rate = 0.05;

function calculate() {
    return rate;
}

function execute() {
    let rate = 0.10;
    return calculate();
}
~~~

With lexical scoping, `calculate` sees `rate` in the scope where it was defined, so it returns `0.05`. With dynamic scoping, if lookup follows the call chain, it might see the local `rate` inside `execute` and return `0.10`.

A DSL must publish its scoping model. With lexical scoping, shadowing can usually be determined during static resolution. With dynamic scoping, determining bindings may require execution context and is harder to analyze ahead of time.

## 11. Rules for Declarations Before and After References

An important question is whether a declaration must appear before its usage site.

### Declaration-Before-Use

A DSL may require declarations to appear before references:

~~~text
let threshold = 100;
require order.total >= threshold;
~~~

If a reference appears before its declaration, the resolver reports an error. This rule simplifies sequential reading and limits certain confusing shadowing cases.

### Forward References

Another DSL may allow referencing declarations appearing later:

~~~text
rule First {
    call Second;
}

rule Second {
    approveOrder;
}
~~~

To support forward references, the compiler typically needs to collect declarations first, build the symbol table, and then resolve references. When multiple scopes share the same name, it must determine which declaration is effective at the reference site.

### Shadowing Declaration Appearing Mid-Scope

For example:

~~~text
let mode = "outer";
log(mode);

let mode = "inner";
log(mode);
~~~

The DSL needs to specify whether the second declaration is allowed to shadow the name for the remainder of the block. Some languages allow positional shadowing; some forbid duplicate declarations in the same scope; some allow new declarations only in child blocks. If allowed, references before and after the declaration may resolve differently.

## 12. Symbol Tables and Representing Shadowing

A **symbol table** is the data structure a compiler or interpreter uses to manage declarations and related information. It is a core component of name resolution.

A symbol can store:

- Name and symbol kind.
- Data type or signature.
- Declaring scope.
- Declaration source location.
- Stable symbol ID.
- Access permissions or visibility.
- Parent symbol or containing namespace.
- Initialization state and other metadata.

### Scope Tree

A common implementation creates a scope tree. Each scope has its own symbol table and a link to its parent scope.

~~~text
Scope(Module)
  symbols:
    limit -> Symbol#1
  parent: none

  Scope(Workflow)
    symbols:
      limit -> Symbol#2
    parent: Module

    Scope(Step)
      symbols:
        limit -> Symbol#3
      parent: Workflow
~~~

When resolving `limit` in `Step`, the resolver finds `Symbol#3` first. If absent, it proceeds to `Workflow`, then `Module`.

### Name Resolution Pseudocode

~~~text
resolve(name, currentScope):
    scope = currentScope

    while scope is not null:
        candidates = scope.lookupLocal(name)

        if candidates is not empty:
            return chooseCandidateOrReportAmbiguity(candidates)

        scope = scope.parent

    report UnknownName(name)
~~~

For DSLs with multiple namespaces, `lookupLocal` also needs the name kind or namespace. For overloading, the candidate-selection function also needs argument types and overload resolution rules.

### Do Not Store Only the Resolved Name

After resolution, the AST should link the reference to a symbol identity rather than holding only a name string. For example, `NameReference("limit")` can be attached to `Symbol#3`. This prevents subsequent passes from re-resolving textually and avoids confusing two same-named declarations in different scopes.

## 13. Modeling Resolution Outcomes

A name reference can be in one of the following states:

- **Resolved:** exactly one matching symbol is found.
- **Unresolved:** no matching symbol exists.
- **Ambiguous:** multiple candidates have equal priority and there is no unique selection rule.
- **Inaccessible:** a symbol exists, but the reference is disallowed due to visibility or permissions.
- **Wrong kind:** a name exists, yet its symbol kind is unsuitable, such as using a type name where a value is needed.
- **Shadowed:** a same-named declaration exists in another scope, yet the reference is selected according to a closer declaration.

`Shadowed` is usually supplementary information about relationships between declarations, not necessarily an error state. The compiler can record shadowed declarations to generate warnings or support IDE features.

### Shadowing Information in the Symbol Graph

A symbol can store a link to the symbol it shadows:

~~~text
Symbol#3
  name: limit
  scope: Step
  shadows: Symbol#2

Symbol#2
  name: limit
  scope: Workflow
  shadows: Symbol#1

Symbol#1
  name: limit
  scope: Module
  shadows: none
~~~

This link is not strictly required for name resolution, yet it is useful for warnings, navigation, and explaining why a reference selects a specific symbol.

## 14. Impact of Shadowing on Types and Semantic Checking

When a name is shadowed, the type of a reference can change according to the selected declaration. This can turn a previously valid expression into a type error or alter behavior while the syntax remains unchanged.

For example:

~~~text
let status: OrderStatus = PAID;

rule Review {
    let status: Text = "manual-review";
    require status == PAID;
}
~~~

Within the `Review` scope, `status` is `Text`. The expression `status == PAID` can be a type error if `PAID` is a value of `OrderStatus`. If the author thought they were using the outer variable, this error is very easy to misdiagnose.

### Type Checking After Name Resolution

A typical pipeline:

1. Collect declarations and create scopes.
2. Resolve each reference to a concrete symbol.
3. Assign or look up the symbol's type.
4. Check operations, arguments, and result types.

Do not type-check a name based on its lexeme string before resolving its symbol. Two declarations with the same name can have different types.

### Shadowing and Type Inference

If the DSL infers types, a new declaration may have its type inferred from an initialization expression. The resolver must determine scopes and bindings before inferring expressions that reference that name. For recursive declarations or forward references, creating provisional symbols and resolving types across multiple passes may be necessary.

## 15. When Should Shadowing Be Allowed?

Allowing shadowing can keep local names concise and make nested structures feel more natural. However, the benefit depends on the audience and the complexity of the DSL.

### Benefits

- Allows using familiar names in a narrow context without creating many long names.
- Supports lambda parameters such as `order`, `item`, or `customer` in nested expressions.
- Makes child blocks more independent of outer naming details.
- Supports nested structures with distinct domain meaning, such as a `status` variable in each workflow step.
- Allows specialized modules or rules to redefine a name within a limited scope.

### Risks

- Readers may mistake which declaration a reference uses.
- Adding a local declaration can silently alter program meaning.
- A built-in function or standard name might be shadowed.
- Refactoring or moving code snippets can change scopes and bindings.
- Type errors can surface far from the shadowing declaration.
- Deeply nested structures make locating the actual declaration difficult.

### Policy Choices

A DSL can choose one of these directions:

| Policy | Description | Trade-off |
|---|---|---|
| Allow shadowing freely | Names in closer scopes can always shadow outer names. | Flexible but prone to accidental shadowing. |
| Allow only in child blocks | Forbid duplicate declarations in the same scope, allow in nested scopes. | Limits same-level conflicts while keeping convenience. |
| Forbid shadowing | No name can repeat across mutually visible scopes. | Easy to read with few surprises, but may force longer names. |
| Allow with warnings | Valid program, yet emits warnings when shadowing another name. | Balances flexibility with risk detection. |
| Allow only for certain kinds | E.g., variables may be shadowed, built-ins and types may not. | Good control, though requires detailed rules. |

For DSLs aimed at business specialists, simple rules and clear warnings are often more important than maximum expressiveness. For DSLs aimed at programmers, shadowing may feel more familiar, yet still requires consistency.

## 16. Designing Warnings and Errors Related to Shadowing

Not every case of shadowing is an error. The compiler should distinguish valid cases from suspicious ones.

### Warning When Shadowing an Outer Variable

For example:

~~~text
let amount = order.total;

rule Discount {
    let amount = order.discount;
    apply(amount);
}
~~~

The compiler can warn:

~~~text
Warning DSL-W102: 'amount' shadows a declaration in an outer scope.
  Local declaration: policies/discount.dsl:4
  Shadowed declaration: policies/discount.dsl:1
  Consider using a more specific name such as 'discountAmount'.
~~~

Warnings should provide both the new declaration location and the shadowed declaration location. Users can navigate to both to decide whether renaming is needed.

### Warning When Shadowing Built-Ins

If `now()` or `currentUser()` are standard functions, declaring a colliding name is more suspicious. The DSL can forbid it completely or emit a high-severity warning.

### Error When Resolution Is Not Unique

If multiple declarations with the same name appear in the same namespace at the same priority level, do not choose based on file order or traversal order. Report an ambiguity error and require a qualified name or renaming.

### Diagnostics Should Explain the Chosen Binding

When complex shadowing occurs, a message might state:

~~~text
Reference 'limit' resolves to the declaration in scope 'Validate'.
The outer declaration in scope 'ProcessOrder' is shadowed here.
~~~

This information is helpful in an IDE, especially when hovering over a name or asking for a resolution explanation.

## 17. Shadowing, Macros, and Hygiene

A DSL with macros or templates can generate additional names and constructs. If a macro creates a variable named `temp` in the caller's scope, a user variable with the same name can be shadowed or accidentally referenced. This is the **variable capture** problem.

### Unhygienic Macros

Suppose a macro:

~~~text
macro withTemporary(value, body) {
    let temp = value;
    body(temp);
}
~~~

The user invokes the macro in a scope that already has a `temp` variable. If the macro performs simple textual expansion using the same namespace, the binding created by the macro can collide with the user's binding.

### Macro Hygiene

Hygienic macros preserve name boundaries between macro code and caller code. Auto-generated identifiers can be tagged with distinct marks or symbol identities to avoid unintended capture.

Common techniques:

- Generate unique internal names (*gensym*) for temporary variables.
- Preserve origin and identifier context of macros.
- Resolve names in the definition environment or call environment according to clear rules.
- Perform macro expansion on the AST rather than string text substitution.
- Distinguish macro-generated identifiers from user-written identifiers.

### Call-Site and Definition-Site

Macros can be designed so some names resolve at the macro definition site while others resolve at the call site. This is an important semantic decision. If left undefined, the same macro may behave differently depending on the calling scope and cause hard-to-reproduce bugs.

DSLs without macros can still encounter similar issues with templates, snippets, or shorthand syntax expanded into temporary declarations.

## 18. Shadowing and Security

Name shadowing can pose risks if a DSL allows users to define names coinciding with built-in functions or sensitive operations.

For example, an access-control policy might use:

~~~text
require authorize(currentUser, resource);
~~~

If `authorize` or `currentUser` can be shadowed by a user-declared function or variable, the meaning of the rule can change. If a checker verifies only syntax without checking symbol identity, a policy appearing to call the standard security function might invoke a different component.

Design safeguards:

- Place sensitive built-ins in a dedicated namespace.
- Forbid shadowing names related to authorization, auditing, or sandboxing.
- Require qualified names for critical security APIs.
- Attach resolved references to symbol identities and check permissions on that symbol.
- Clearly display the origin of called functions in IDEs and diagnostics.
- Test that local declarations cannot unintentionally replace privilege-control mechanisms.

Renaming or shadowing a function should never be treated as proof of authorization. Permissions must be verified based on actual identity and security policies, not display names.

## 19. Comprehensive Example: Order-Processing DSL

Suppose a DSL allows declaring policies at the module level, local variables inside workflows, and parameters in a rule.

~~~text
module OrderProcessing {
    let approvalLimit = 10000000;

    workflow ReviewOrder(order: Order) {
        let approvalLimit = 5000000;

        rule CheckHighValue(order: Order) {
            let approvalLimit = 2000000;

            require order.total <= approvalLimit
                or order.hasManagerApproval;
        }
    }
}
~~~

In `CheckHighValue`, the `approvalLimit` reference resolves to the declaration in the rule scope with value `2,000,000`. The declarations in the workflow (`5,000,000`) and module (`10,000,000`) are shadowed at this location.

In addition, the rule's `order` parameter shadows the workflow's `order` parameter. If the two objects are not identical, references inside the rule use the object passed into `CheckHighValue`.

### Resolution Table

| Reference | Current Scope | Candidates Along Search Path | Result |
|---|---|---|---|
| `approvalLimit` in `CheckHighValue` | Rule | Rule → Workflow → Module | Declaration in Rule. |
| `approvalLimit` elsewhere in Workflow | Workflow | Workflow → Module | Declaration in Workflow. |
| `approvalLimit` at module level | Module | Module | Declaration in Module. |
| `order` in `CheckHighValue` | Rule | Rule parameter → Workflow parameter | Rule's parameter. |

### Accessing Outer Declarations

If the DSL needs to use the module threshold inside the rule, it can require a qualified name:

~~~text
require order.total <= OrderProcessing.approvalLimit;
~~~

Or use a defined parent-scope access mechanism. Explicit access helps readers know which binding is used and reduces reliance on shadowing.

### Suggested Diagnostics

The compiler can emit warnings for the two `approvalLimit` declarations in child scopes:

~~~text
Warning DSL-W102: 'approvalLimit' shadows a declaration in Workflow.
Warning DSL-W102: 'approvalLimit' shadows a declaration in Module.
~~~

If project policy permits shadowing yet requires readable code, users can rename them to `ruleApprovalLimit`, `workflowApprovalLimit`, and `moduleApprovalLimit`.

## 20. Name Resolution Workflow Accounting for Shadowing

A compiler pipeline can execute the following steps:

1. **Identify scope-creating constructs:** module, block, function, rule, lambda, loop, pattern, or namespace.
2. **Collect declarations:** create symbols for each variable, type, action, module, and declared component.
3. **Build the scope tree:** link child scopes to parent scopes and determine visible namespaces.
4. **Detect duplicate declarations:** distinguish duplicates within the same scope from shadowing across scopes.
5. **Resolve each reference:** search from the nearest scope outward according to the defined precedence order.
6. **Handle overloads and symbol kinds:** if multiple candidates exist, apply signature, type, and namespace rules; report ambiguity if a unique match cannot be chosen.
7. **Attach symbol identity:** link the AST reference node to the chosen declaration.
8. **Record shadowing relationships:** identify shadowed outer declarations if needed for warnings and IDEs.
9. **Check types and visibility:** verify that the symbol is used with the right kind and has access permissions.
10. **Generate diagnostics:** report undeclared names, duplicate declarations, suspicious shadowing, or ambiguous references.

Some DSLs need to collect all declarations in a module before resolving because they support forward references. Other DSLs process sequentially in textual order. Whichever is chosen, results should not depend on unspecified file order or traversal order.

## 21. Testing Name Shadowing Behavior

Tests should verify not only which name is chosen, but also the scope, type, and source location of the selected symbol.

### Testing Nested Scopes

~~~text
Input:
    let rate = 0.05;
    block {
        let rate = 0.10;
        use(rate);
    }

Expected:
    use(rate) resolves to inner declaration.
~~~

### Testing Outer Declaration Restoration

~~~text
Input:
    let rate = 0.05;
    block {
        let rate = 0.10;
        use(rate);
    }
    use(rate);

Expected:
    reference inside block resolves to inner declaration.
    reference after block resolves to outer declaration.
~~~

### Testing Parameter Shadowing a Variable

~~~text
Input:
    let order = defaultOrder;
    function process(order) { use(order); }

Expected:
    reference inside function resolves to parameter.
~~~

### Testing Built-Ins

~~~text
Input:
    let now = "text";
    use(now());

Expected:
    Either reject declaration, report shadowing, or resolve according to the documented namespace policy.
~~~

### Testing Ambiguity and Duplicates

Create two declarations with the same name in a single scope, or two imports with equal precedence. Verify that the compiler reports a clear error instead of selecting by processing order.

### Testing Macro Hygiene

Create a macro using a temporary variable whose name matches a variable at the call site. Verify that expansion does not alter bindings of user-written references.

### Testing Refactoring

Rename a shadowed symbol and verify that only references bound to that symbol are updated. Do not replace all strings sharing the same name.

## 22. IDE Support for Shadowing

An IDE can help users clearly understand which declaration a reference binds to.

Useful features:

- **Go to Definition:** jump the cursor to the exact resolved declaration.
- **Hover:** display name, kind, type, scope, and declaration location.
- **Find References:** list references by symbol identity, not merely by text.
- **Highlight shadowed declaration:** highlight both the shadowed declaration and the shadowing declaration.
- **Rename:** rename the exact symbol and its corresponding references.
- **Warning:** warn when shadowing notable variables, parameters, or built-ins.
- **Quick fix:** suggest a more specific name or qualified name.
- **Explain resolution:** explain the search path and why a declaration was chosen.

For example, when hovering over `limit`, the IDE can display:

~~~text
limit: Integer
Declared in: Rule CheckHighValue
Shadows: Workflow.approvalLimit
~~~

This information reduces the time needed to understand a reference in programs with many nested scopes.

## 23. Common Design Mistakes

**Failing to define scopes clearly.** If users do not know which blocks, rules, or lambdas create a new scope, they cannot predict which names will be shadowed.

**Allowing duplicate declarations in the same scope and treating them as shadowing.** Two declarations in the same namespace and same scope usually need to be treated as duplicates or overloads by signature, rather than silently picking the last declaration.

**Letting file order determine bindings.** If imports or declarations are processed in an accidental order, the same project may resolve differently across builds or module loads.

**Failing to separate namespaces.** Variables, types, actions, and modules can have different lookup rules. Merging them without specification creates ambiguity errors.

**Allowing silent shadowing of sensitive built-ins.** Names related to permissions, auditing, or system time can have their meaning altered unintentionally.

**Storing only name strings in the AST.** Subsequent passes may re-resolve to the wrong symbol when multiple declarations share the same name. Bind to symbol identity instead.

**Confusing shadowing with overriding or overloading.** These mechanisms have different rules regarding scope, signatures, and dispatch. Misusing terms makes the specification hard to understand.

**Ignoring capture in closures and macros.** Generating or moving code can cause references to bind to a different variable if bindings are not protected.

**Providing no way to access shadowed names.** If a DSL allows shadowing without qualified names or an equivalent mechanism, users may be unable to access an outer declaration when needed.

**Warning too much or too little.** Warning on every valid case creates noise; failing to warn on shadowing built-ins or critical variables makes bugs hard to spot.

## 24. Guide to Designing a DSL Shadowing Policy

When defining the language, the team should clearly decide the following points:

1. **Scope model:** which constructs create scopes and which scopes nest?
2. **Namespaces:** do all names share one space, or are they separated by symbol kind?
3. **Lookup rules:** in what order does lookup proceed from the current scope outward?
4. **Allowed shadowing:** which declaration kinds can shadow which?
5. **Duplicates:** how are duplicate declarations in the same scope handled?
6. **Built-ins:** can standard names be shadowed?
7. **Imports and qualified names:** how are out-of-scope names or cross-module collisions accessed?
8. **Overloads:** if multiple functions share a name, how is selection performed by signature and type?
9. **Inheritance:** can child-type members hide or override parent-type members?
10. **Closures and macros:** how are captured bindings and hygiene guaranteed?
11. **Diagnostics:** when to warn, when to error, and what information to display?
12. **IDE:** how to navigate and rename by symbol identity?

### A Default Policy to Consider

For business-domain DSLs, a relatively easy-to-understand policy might be:

- Allow variables or parameters in child scopes to shadow variables in parent scopes.
- Forbid two declarations of the same kind and name within one scope, except for clearly defined overloads.
- Forbid or strongly warn when shadowing important built-ins.
- Use qualified names to access declarations in other modules or namespaces.
- Resolve names by lexical scope, independent of runtime order.
- Attach every reference to a symbol identity after resolution.
- Warn when a local name shadows an outer name in a potentially confusing way.

This is a design option, not a mandatory rule. A DSL can choose to forbid shadowing altogether if its users are non-programmers or if confusion carries high business risk.

## 25. Deliverables When Specifying Name Shadowing

A complete name resolution specification should provide:

- **Scope model:** list of scope-forming constructs and parent–child relationships.
- **Lookup rules:** search order, namespaces, imports, and qualified names.
- **Shadowing policy:** allowed name kinds, forbidden cases, and duplicate declaration handling.
- **Distinction of name mechanisms:** separate rules for shadowing, hiding, overloading, and overriding if supported by the DSL.
- **Symbol model:** how declarations, types, scopes, source locations, symbol identities, and shadowed relationships are stored.
- **Closure/macro rules:** capture, expansion, and preventing variable capture.
- **Diagnostics:** error codes, warnings, declaration locations, and fix suggestions.
- **Tooling support:** go-to-definition, find-references, rename, and resolution explanation.
- **Test suite:** nested scopes, parameters, loops, imports, built-ins, ambiguity, macros, and refactoring.

Name shadowing is a direct consequence of how a DSL organizes scopes and name resolution. When rules are clearly defined, users can predict which declaration a reference binds to, while the compiler can check types, detect conflicts, and provide helpful information to IDEs. A good shadowing policy must balance the convenience of local names with the readability, safety, and stability of DSL programs.
