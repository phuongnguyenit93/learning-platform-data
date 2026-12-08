# Type Inference

## 1. What Is Type Inference in a DSL?

Type inference is the ability of a compiler or type checker to automatically determine the type of an expression, variable, or parameter from context and the rules of the type system, rather than requiring the author to declare types everywhere.

For example, a DSL might allow writing:

~~~text
let quantity = 3;
let unitPrice = money(120000, VND);
let total = quantity * unitPrice;
~~~

The author does not declare a type for each variable. The checker can infer:

- quantity has type Integer from the literal 3.
- unitPrice has type Money<VND> from the money call.
- total has type Money<VND> because multiplying Integer by Money<VND> is defined to return Money<VND>.

If the DSL required explicit declarations, the program might be written as:

~~~text
let quantity: Integer = 3;
let unitPrice: Money<VND> = money(120000, VND);
let total: Money<VND> = quantity * unitPrice;
~~~

Both ways of writing can have the same meaning. Type inference reduces repetitive declarations, makes programs shorter, and keeps the author's attention on business logic.

Type inference is not guessing types based on variable names or the author's intent. It is a rule-based process: the compiler gathers information from literals, declarations, operators, function calls, and context; then solves constraints to find suitable types. If a unique type cannot be determined or no type fits, the compiler must request more information or report an error.

## 2. Why Does a DSL Need Type Inference?

DSLs often aim to express business logic concisely. If users are forced to declare types on every intermediate expression, code can become verbose and hard to read:

~~~text
let activeOrders: List<Order> =
    filterOrders(orders, (order: Order) -> Boolean {
        return order.status == OrderStatus.ACTIVE;
    });
~~~

If filterOrders already specifies that its second parameter is a function taking Order and returning Boolean, the compiler can infer the type of order and the return type of the lambda:

~~~text
let activeOrders = filterOrders(orders, order ->
    order.status == OrderStatus.ACTIVE
);
~~~

Type inference brings several benefits:

- Reduces repetitive declarations and keeps DSL expressions concise.
- Helps authors focus on business concepts rather than type details.
- Improves readability when types are already clear from context.
- Allows the DSL to support lambdas, generics, and composite expressions more naturally.
- Preserves many benefits of static type checking when the compiler infers and verifies before execution.

However, type inference also makes the compiler more complex. If rules are inconsistent, users struggle to understand why an expression is inferred as one type instead of another. A good DSL must balance conciseness with predictability.

## 3. Explicit Declarations and Type Inference

Explicit type declarations state directly the type the author intends:

~~~text
let retryCount: Integer = 3;
let customerName: String = "An";
~~~

Type inference allows omitting the type annotation when the compiler has enough information:

~~~text
let retryCount = 3;
let customerName = "An";
~~~

The two approaches can be combined. Authors can declare types at important boundaries and let the compiler infer intermediate variables:

~~~text
let orders: List<Order> = loadOrders();
let unpaid = orders.filter(order -> order.status == UNPAID);
let totalDue = unpaid.map(order -> order.total).sum();
~~~

Here, the type of orders is explicitly written because it is important input data. The type of order in the lambda, the filter result, and intermediate expressions can be inferred from the signatures of List and its corresponding methods.

| Criterion | Explicit Typing | Type Inference |
|---|---|---|
| Readability | States the type contract directly | Concise when context is clear enough |
| Code length | May repeat types multiple times | Reduces redundant declarations |
| Author control | Can specify the desired type | Depends on compiler rules |
| Error diagnostics | Easy to point out expected type | May need to explain the inference chain |
| Suitability | Public APIs, data boundaries, key domain types | Local expressions, lambdas, intermediate values |

There is no rule that every variable must be inferred or every variable must be declared. A good policy usually allows both and specifies where explicit types should be preferred.

## 4. Typing Environment and Input Information

To infer types, the compiler needs an environment containing the declarations visible at the position being analyzed. This environment is commonly denoted Γ (Gamma), called the typing environment.

Γ may contain:

- Types of variables and constants.
- Function and method signatures.
- Data types and generic parameters.
- Object property types.
- Return types of functions or lambdas.
- Subtype, trait, or interface constraints.
- Information about namespaces and imported modules.

For example:

~~~text
let quantity: Integer = 4;
let unitPrice: Money<VND> = money(25000, VND);
let total = quantity * unitPrice;
~~~

At the expression quantity * unitPrice, the typing environment provides:

~~~text
Γ(quantity) = Integer
Γ(unitPrice) = Money<VND>
~~~

The typing rule for multiplication can infer:

~~~text
Integer × Money<VND> -> Money<VND>
~~~

Therefore, total has type Money<VND>.

The typing environment changes by scope. Upon entering a function or block, the compiler adds the types of parameters and local variables. Upon leaving the scope, those declarations are no longer used to resolve outer expressions.

## 5. Basic Inference Rules

A type inferrer works by applying rules to each kind of expression. The rules below are simplified examples for a statically typed DSL.

### 5.1. Literals

Literals usually have types determined directly from syntax:

| Literal | Inferable Type |
|---|---|
| 42 | Integer |
| 3.14 | Decimal |
| "hello" | String |
| true | Boolean |
| 2026-11-15 | Date |
| null | Dedicated null type or undetermined type requiring context |

The exact type depends on DSL design. For instance, a DSL might treat integers as Int64 by default, or use a general integer type and choose bit width from context.

Numeric literals may need context to determine their type:

~~~text
let price: Decimal = 120;
~~~

If the DSL allows integer literals to be converted to Decimal in an assignment context, the compiler can infer or convert the type according to published rules. Otherwise, the author must use a Decimal literal or an explicit conversion.

### 5.2. Variable Declarations

For a declaration:

~~~text
let name = expression;
~~~

the compiler infers the type of expression and assigns that type to name, unless the language specifies a wider variable type or there is a type annotation on the left.

If the expression has no determinate type, the compiler cannot produce a valid declaration:

~~~text
let value = empty();
~~~

If empty() can create a list of any element type, the compiler needs more information:

~~~text
let value: List<Order> = empty();
~~~

### 5.3. Operators

The result type of an operator is inferred from operand types and the operator's rules.

| Expression | Illustrative Rule | Result Type |
|---|---|---|
| Integer + Integer | Add two integers | Integer |
| Decimal + Decimal | Add two decimals | Decimal |
| String + String | Concatenate strings if DSL supports | String |
| Money<VND> + Money<VND> | Add same currency | Money<VND> |
| Money<VND> + Money<USD> | Invalid without conversion | Type error |
| Integer > Integer | Compare integers | Boolean |

The compiler should not infer types based solely on operator names. Every operator must have clearly defined rules, especially for domain types such as currency, date/time, measurement units, and status.

### 5.4. Function Calls

For a function call, the result type is usually taken from the return type of the selected signature:

~~~text
function calculateTax(order: Order): Money<VND>;

let tax = calculateTax(currentOrder);
~~~

If the call resolves to a signature returning Money<VND>, the compiler infers tax has that type. If there are overloads, the compiler must identify the matching overload before inferring the result.

## 6. Type Inference for Functions and Generics

Generics allow a function or data type to work with multiple different types while preserving type checking.

For example:

~~~text
function first<T>(items: List<T>): T {
    return items[0];
}

let firstOrder = first(orders);
let firstName = first(customerNames);
~~~

If orders has type List<Order>, the compiler infers T is Order and firstOrder has type Order. If customerNames has type List<String>, T is String and firstName has type String.

In this example, the user does not need to write:

~~~text
let firstOrder: Order = first<Order>(orders);
~~~

because the input parameter types provide enough information to infer T.

### 6.1. Inferring Multiple Type Parameters

A function can have multiple type parameters:

~~~text
function pair<A, B>(left: A, right: B): Pair<A, B>;

let result = pair("order-42", 42);
~~~

The compiler infers A is String, B is Integer, and the result has type Pair<String, Integer>.

If the same type parameter appears in multiple positions, the argument types must satisfy the constraint rules:

~~~text
function sameType<T>(left: T, right: T): T;

let result = sameType(10, 20);
~~~

Both arguments are Integer, so T can be inferred as Integer. However, the call sameType(10, "ten") does not have a single T if the DSL requires both arguments to share the same type and has no suitable unification rule.

### 6.2. Generic Constraints

Generics can be bounded by interfaces, traits, or base classes:

~~~text
function sort<T: Comparable<T>>(items: List<T>): List<T>;
~~~

The constraint T: Comparable<T> means type T must satisfy the Comparable<T> contract. When calling sort, the compiler both infers T from the input list and checks that T satisfies the constraint.

If a type does not support comparison under that contract, the call is rejected before execution. This makes generics safer than using Object and casting at runtime.

### 6.3. Return Type Inference

The compiler can infer return types from return branches:

~~~text
function displayName(customer) {
    if customer.nickname != null {
        return customer.nickname;
    }
    return customer.fullName;
}
~~~

If both nickname and fullName are String, the return type can be inferred as String. If one branch returns String and another returns Integer, the compiler needs a valid common type or reports an error depending on the DSL's rules.

Some languages require explicit return type declarations for public functions or recursive functions. This avoids hard-to-solve inference cycles and keeps API contracts more stable.

## 7. Type Inference for Lambdas and Function Expressions

Lambdas often omit parameter types because the types can be inferred from where the lambda is passed.

~~~text
let paidOrders = orders.filter(order -> order.status == PAID);
~~~

If filter accepts a predicate of type Order -> Boolean, the compiler infers:

- order has type Order.
- order.status has the order status type.
- Comparing with PAID returns Boolean.
- The filter result has type List<Order>.

If a lambda lacks an expected context, the compiler may be unable to infer parameter types:

~~~text
let transform = value -> value;
~~~

This expression could be a function T -> T with a generic type, or require a type annotation depending on the DSL's capabilities. A simpler DSL might require:

~~~text
let transform = (value: String) -> value;
~~~

### 7.1. Parameter Types from Context

For a call:

~~~text
orders.map(order -> order.customer.name)
~~~

If the type of orders is List<Order>, the compiler knows order is Order. It can look up the customer property, then look up name, and infer the result type as List<String>.

If orders has no type yet or has a type that is too general like List<Any>, the compiler may not know whether customer exists. The author must declare the input type or provide a schema.

### 7.2. Lambdas with Multiple Branches

The return type of a lambda must be consistent across branches:

~~~text
let label = order ->
    if order.isPaid then "Paid"
    else "Pending";
~~~

Both branches return String, so the lambda has type Order -> String.

If one branch returns String and the other returns null, the result type could be Nullable<String> or Option<String>, depending on the DSL's nullability model. This rule must be defined consistently to prevent unexpected null values.

## 8. Bidirectional Type Checking

Some compilers use bidirectional type checking. Instead of only inferring types bottom-up from subexpressions, the compiler also propagates expected types top-down from context into subexpressions.

The two directions are commonly described as:

- **Synthesis (inferring):** from an expression, determine its type.
- **Checking (verifying against expected):** knowing the required type and verifying that the expression matches it.

For example:

~~~text
let amount: Money<VND> = money(500000, VND);
~~~

The money call can synthesize Money<VND> on its own. But with a lambda:

~~~text
let isLarge: Order -> Boolean =
    order -> order.total > money(1000000, VND);
~~~

The expected type Order -> Boolean is pushed into the lambda. The compiler uses it to assign type Order to order and check that the lambda body returns Boolean.

Bidirectional inference often helps handle lambdas, empty literals, generic expressions, and context-dependent constructs without having to solve the entire typing problem globally.

## 9. Type Constraints and Constraint Solving

When analyzing an expression, the compiler may not know the final type immediately. It creates type variables and constraints, then solves them.

For example:

~~~text
let result = choose(condition, 10, 20);
~~~

Suppose choose has signature:

~~~text
function choose<T>(condition: Boolean, left: T, right: T): T;
~~~

From the first argument, the compiler verifies condition has type Boolean. From the remaining two arguments, the compiler generates constraints:

- T is compatible with the type of literal 10.
- T is compatible with the type of literal 20.

If both literals have type Integer, the solution is T = Integer and result has type Integer.

General process:

1. Create unknown type variables for undetermined parts.
2. Traverse the expression and generate constraints from operators, function calls, assignments, and context.
3. Unify types when equivalence constraints exist.
4. Check subtype or interface bounds.
5. Solve for the type variables.
6. Substitute type variables with resolved types and report errors if constraints conflict.

Example of conflicting constraints:

~~~text
function sameType<T>(left: T, right: T): T;
let result = sameType(10, "ten");
~~~

If no common type is permitted, the compiler cannot find a solution for T. Diagnostics should clearly point out the two arguments causing the conflict.

## 10. Unification and Common Types

Unification is the process of finding a way to make two type expressions compatible by substituting unknown type variables with suitable types.

For example, if the compiler has:

~~~text
List<T> = List<Order>
~~~

it can unify T with Order.

With two conditional branches:

~~~text
let result =
    if condition then 10
    else 20;
~~~

the compiler needs to find a common type for both branches. If both are Integer, the result type is Integer.

If one branch is Integer and the other is Decimal, the DSL can:

- Choose Decimal if there is a rule promoting integers to decimals.
- Require an explicit conversion.
- Report an error if the two types have no valid common type.

A common type should not be chosen arbitrarily just to make a program compile. For instance, unifying Money<VND> and Money<USD> into a generic Money could lose currency unit information and lead to incorrect calculations.

### 10.1. Subtyping and Variance

If the DSL has a subtype relation, a value of a subtype can be used where a supertype is needed according to language rules. For example, CardPayment can be a subtype of PaymentMethod.

Generics also need variance rules:

- Covariant: List<Dog> can be used where List<Animal> is needed if read-only under the appropriate contract.
- Contravariant: a handler accepting Animal can be used where a handler accepting Dog is needed.
- Invariant: two generic types are compatible only when their type parameters match.

Variance affects how common types are inferred and safety when passing collections or functions. A DSL does not have to support all forms of variance; if it does, it must clearly state the rules and how the checker applies them.

## 11. Type Inference Algorithms

No single algorithm fits every type system. Several common approaches exist:

### 11.1. Hindley-Milner

Hindley-Milner is the foundation of many type inference systems in functional languages. It supports polymorphic type inference for functions without requiring type annotations everywhere.

An important feature is generalization: after inferring the type of a declaration, type variables not constrained by the environment can be generalized for use with many different types.

For example, an identity function:

~~~text
function identity(value) {
    return value;
}
~~~

can be inferred to have the general type T -> T. It can be used with Integer, String, or Order without writing multiple copies.

Hindley-Milner fits some functional type systems well, but requires adaptation when a DSL has complex subtyping, overloading, effects, or dependent type features.

### 11.2. Local Type Inference

Local type inference restricts inference to nearby expressions or declarations. The compiler does not need to infer the types of the entire program in one step.

This approach is often more predictable when the type system has subtyping, overloading, or object-oriented APIs. Authors may need to declare types at certain boundaries such as function parameters, return types, or generic arguments.

### 11.3. Constraint-Based Inference

Constraint-based inference generates a set of type constraints from the program and solves them using unification or a solver. This approach is flexible and often used in compilers with many kinds of constraints.

In return, when errors occur, constraint chains can be long. The compiler needs to record the origin of each constraint to explain why two types are incompatible.

### 11.4. Bidirectional Type Checking

Bidirectional checking combines synthesizing types from expressions and checking against expected types. It is especially useful for lambdas, generics, empty literals, and expressions with multiple choices.

A DSL can combine multiple techniques: local inference for variables, constraint solving for generics, and bidirectional checking for lambdas or nested structures.

## 12. Limitations and Ambiguous Cases

Type inference cannot always find a single answer. Some common situations:

### 12.1. Insufficient Information

~~~text
let values = empty();
~~~

The compiler does not know what type of elements the list has. This can be solved with a type annotation or passing context:

~~~text
let values: List<Customer> = empty();
~~~

### 12.2. Multiple Matching Types

~~~text
format(null);
~~~

If there are format(String) and format(Date), the null value could match both. The compiler needs clear priority rules or requires the author to cast explicitly.

### 12.3. Conflicting Constraints

~~~text
function same<T>(left: T, right: T): T;
let result = same(1, "one");
~~~

If Integer and String have no permitted common type for T, the call is invalid.

### 12.4. Recursion

~~~text
function countDown(value) {
    if value == 0 then 0
    else countDown(value - 1)
}
~~~

To infer the type of a recursive function, the compiler may need a provisional type for the function while analyzing its body. Some languages require explicit return type declarations for recursive functions to avoid unsolvable inference cycles.

### 12.5. Overloads and Lambdas

If multiple overloads accept different function types, an unannotated lambda may not provide enough information to select an overload. The compiler may require writing lambda parameter types or specifying generic arguments.

## 13. Nullability and Special Types

Type inference must consistently handle types that can lack a value:

~~~text
let nickname = customer.nickname;
~~~

If nickname can be null, the inferred type may be Nullable<String>, Option<String>, or an equivalent union form.

When used:

~~~text
let length = customer.nickname.length;
~~~

the compiler should report an error if accessing a property on a nullable value without checking. The author can use a null check:

~~~text
if customer.nickname != null {
    let length = customer.nickname.length;
}
~~~

Some type systems have flow-sensitive typing: after checking that nickname is not null, the compiler narrows its type within the conditional branch to non-nullable String.

Other special types also need clear rules:

- Never or Nothing: an expression that never returns normally.
- Unit or Void: an expression that carries no useful value.
- Option or Maybe: represents a value that may be absent.
- Union type: a value that can belong to one of several types.
- Tuple: the type of each component is inferred by position.

## 14. Type Inference for Business Domain DSLs

In business DSLs, data types often carry more meaning than primitive types. Several concepts must be distinguished:

| Domain Type | Meaning | Inference Rules to Watch |
|---|---|---|
| Money<VND> | Vietnamese Dong currency | Do not automatically mix with Money<USD> |
| Percentage | Percentage rate | Do not add directly to Money |
| Duration | Time interval | Add/subtract according to time units |
| LocalDate | Calendar date without timezone | Do not automatically convert to instant |
| CustomerId | Customer identifier | Do not confuse with OrderId despite both being string-backed |
| Quantity<Product> | Quantity by product type | Addition requires the same unit kind |

For example:

~~~text
let subtotal = item.quantity * item.unitPrice;
let discount = subtotal * item.discountRate;
let payable = subtotal - discount;
~~~

If quantity has type Quantity<Item>, unitPrice has type Money<VND>/Item, and discountRate has type Percentage, the type system can infer:

- subtotal has type Money<VND>.
- discount has type Money<VND>.
- payable has type Money<VND>.

This requires the DSL to clearly define multiplication, subtraction, and how rates are represented. If the type were just Decimal for every value, the compiler could hardly catch multiplying incompatible units.

Domain type inference keeps a DSL concise while preserving business meaning. It is especially useful in finance, pricing, measurement, workflows, and configurations with many kinds of identifiers.

## 15. Diagnostics When Type Inference Fails

Error messages should help the author understand:

- Which expression could not be inferred.
- Which type was expected.
- Which types or constraints conflict.
- Which context generated those constraints.
- How to add an annotation or conversion to resolve it.

Example of a poor message:

~~~text
Type inference failed.
~~~

A more helpful message:

~~~text
ERROR TYPE-021: Cannot infer the element type of empty().
  at rules/discount.dsl:8:14
  Expected context: List<T>
  No element or annotation constrains T.
  Hint: Declare the variable as List<Order> or provide a typed empty list.
~~~

For a conflict:

~~~text
ERROR TYPE-034: Conflicting type constraints for T.
  at rules/identity.dsl:4:20
  First argument: Integer
  Second argument: String
  Hint: Use two separate type parameters or convert both values to a common type.
~~~

The compiler should preserve the origin of constraints to point out where the conflict arose. If an error is reported only at the end of a large expression, the author struggles to identify which part needs fixing.

## 16. Designing Type Inference for a New DSL

When building a type system for a DSL, implementation can follow this sequence:

1. **Identify core domain types.** List primitive types, value types, identifier types, and business data types.
2. **Specify literals.** Define default types for numbers, strings, dates, Booleans, and null.
3. **Define operator rules.** State input types, output types, and permitted conversions.
4. **Design function types.** Specify parameters, return types, generics, and overloads.
5. **Choose inference scope.** Decide between global, local, contextual, or hybrid inference.
6. **Specify type annotations.** Allow users to supply types when information is insufficient or when clarifying a contract.
7. **Design constraints.** Determine how type constraints are generated, unified, and solved.
8. **Specify nullability and subtyping.** State types that can be absent and inheritance relationships.
9. **Design diagnostics.** Record constraint origins and provide meaningful fix hints.
10. **Test edge cases.** Include literals, lambdas, generics, overloads, recursion, and domain types.

Do not start with a complex algorithm if the DSL only needs a small rule set. Local inference for literals, variables, and function calls can be implemented first, then extended with generics or bidirectional checking as needs emerge.

## 17. Testing the Type Inferrer

A type inferrer needs to be tested with both passing and failing examples.

### 17.1. Testing Successful Inference

~~~text
let count = 3;
let label = "ready";
let active = true;
~~~

Expected types are Integer, String, and Boolean respectively.

### 17.2. Testing Contextual Typing

~~~text
let orders: List<Order> = empty();
let names = orders.map(order -> order.customer.name);
~~~

Expected type of names is List<String>, if customer.name has type String.

### 17.3. Testing Generics

~~~text
let number = first([1, 2, 3]);
let text = first(["a", "b"]);
~~~

Expected types are Integer and String respectively.

### 17.4. Testing Errors

~~~text
let total = money(100, VND) + money(20, USD);
~~~

If the DSL has no cross-currency addition, the compiler must report a type error.

Test groups that should exist:

- Unit tests for typing rules of each expression.
- Unification and constraint-solving tests.
- Tests for generics, lambdas, overloads, and return type inference.
- Scope and typing environment tests.
- Golden tests for diagnostics and source locations.
- Regression tests for programs previously inferred incorrectly.
- Performance tests with large expressions or many generic constraints.

## 18. Common Design Mistakes

### Inferring too much, making types unpredictable

If the compiler tries to infer everything across many modules and overloads, error messages can become very confusing. Limit inference scope and allow type annotations at key boundaries.

### Having no way to write explicit types

When inference fails, users need a way to supply additional information. Support clear type annotations or generic arguments at appropriate positions.

### Choosing a common type that loses domain meaning

Unifying Money<VND> and Money<USD> into a generic currency type can lose the unit. Do not sacrifice domain safety just to find a result type.

### Unclear implicit conversions

Automatically converting Decimal to Integer or converting between measurement units can cause data loss. Every conversion must have published rules and safety guarantees.

### Overloads causing ambiguous inference

Multiple overloads accepting similar types or lambdas without explicit parameter types can prevent the compiler from picking a function. Design distinct overloads and provide ways to specify types.

### Diagnostics not explaining constraint sources

Merely reporting that two types are incompatible is not enough for large expressions. The checker must keep locations and contexts of constraints to point out where the conflict originated.

### Using inference in place of runtime checks

Type inference determines expression types; it does not prove external data is always valid. Runtime validation is still needed for data and environments known only at execution time.

## 19. Conclusion

Type inference allows the compiler to determine the types of variables and expressions from literals, declarations, operators, function signatures, and usage context. It makes a DSL more concise while preserving the benefits of static type checking. For inference to be reliable, the language needs a clear typing environment, rules for each kind of expression, a constraint-solving mechanism, and handling for missing or ambiguous information.

Techniques such as local inference, constraint solving, Hindley-Milner, and bidirectional checking suit different scopes. A DSL does not need to adopt all of them; complexity should match the data types, generics, lambdas, and user needs. For domain types like currency, measurement units, and identifiers, inference must preserve meaning rather than pick an unsafe common type.

When designing a DSL, let the compiler infer types when context is sufficiently clear, allow explicit declarations at key boundaries, and provide diagnostics that explain why inference succeeded or failed. This approach keeps programs concise and readable while maintaining checkable and predictable type contracts.
