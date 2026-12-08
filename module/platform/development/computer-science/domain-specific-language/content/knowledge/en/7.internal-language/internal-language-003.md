# Lambdas and Closures

Lambdas and closures are two important concepts in functional programming and internal DSL design. They allow a program to pass a piece of behavior as a value, store it for later use, or supply an expression block for a library to process. As a result, APIs can be written closer to how tasks are described in a domain—such as filtering orders, declaring workflows, defining conditions, or building configurations.

A **lambda** is typically an expression that creates a function without needing a separate named declaration. A **closure** is a function paired with the lexical environment it needs to operate, including external variables referenced by the function. In many languages, a lambda becomes a closure when it uses variables from an enclosing scope. The two terms are closely related, yet not completely synonymous.

## 1. What Is a Lambda?

A lambda expression is a way to write a function inline where it is needed, usually without giving the function a name. A lambda can accept parameters, execute an expression or statement block, and return a result according to the language's rules.

Example in JavaScript:

```javascript
const double = x => x * 2;
const isPositive = number => number > 0;

console.log(double(5));       // 10
console.log(isPositive(-3));  // false
```

`x => x * 2` is a lambda that takes one parameter and returns the doubled result. Lambdas can be assigned to variables, passed into other functions, or returned from a function.

### 1.1. Named Functions and Lambdas

The same behavior can be written as a named function or a lambda:

```javascript
function isExpensive(product) {
  return product.price > 1_000_000;
}

const isExpensiveLambda = product => product.price > 1_000_000;
```

Named functions fit well when behavior is widely reused or needs a name that clearly describes its purpose. Lambdas are useful when behavior is short, tied to a specific operation, or passed as an argument to an API.

Do not assume a lambda is always short or always a single line. Many languages allow lambdas with multi-statement blocks. What matters is that the expression creates a function value according to the language's syntax.

### 1.2. Functions as First-Class Values

In languages supporting first-class functions, functions can be treated like other values: assigned to variables, passed as parameters, returned from functions, or stored in data structures.

Example:

```javascript
function apply(value, operation) {
  return operation(value);
}

const result = apply(7, number => number * number);
console.log(result); // 49
```

`apply` does not need to know the details of the operation. It accepts a function `operation` and calls it with the input value. This separation allows a general function to work with many different behaviors.

## 2. Function Types and Passing Lambdas

A lambda has a type determined by its parameters and return type. For instance, a function taking an integer and returning a Boolean can be described abstractly as:

```text
(Integer) -> Boolean
```

Function types help an API state clearly what behavior it expects to receive. Several common forms include:

| Function Type | Meaning | Usage Example |
|---|---|---|
| `() -> Unit` | Takes no parameters, returns no meaningful value | Completion callback |
| `(Order) -> Boolean` | Takes an order and returns a true/false condition | Filtering orders |
| `(Product, Integer) -> Money` | Takes a product and quantity, returns money | Computing line total |
| `(Request) -> Response` | Transforms a request into a response | Request handling |
| `() -> T` | Produces a value of type `T` when invoked | Lazy initialization |

Example in Kotlin:

```kotlin
val isPaid: (Order) -> Boolean = { order ->
    order.status == OrderStatus.PAID
}

val paidOrders = orders.filter(isPaid)
```

The variable `isPaid` holds a function that takes an `Order` and returns a `Boolean`. The `filter` function uses this predicate to decide which elements to keep.

Lambdas can also take multiple parameters or no parameters:

```kotlin
val add: (Int, Int) -> Int = { a, b -> a + b }
val onComplete: () -> Unit = { println("Completed") }
```

## 3. What Is a Closure?

A function can use variables declared outside its own body. When the function continues to use those variables after the original declaring scope has exited, the function must carry the appropriate environment along with it. The combination of a function and the lexical environment it references is called a **closure**.

JavaScript example:

```javascript
function makeMinimumRule(minimum) {
  return order => order.total >= minimum;
}

const atLeastOneMillion = makeMinimumRule(1_000_000);

console.log(atLeastOneMillion({ total: 1_200_000 })); // true
console.log(atLeastOneMillion({ total: 800_000 }));   // false
```

The lambda `order => order.total >= minimum` uses the variable `minimum` declared in `makeMinimumRule`. Once `makeMinimumRule` finishes, the returned function can still read the `minimum` value corresponding to that closure creation. This environment is preserved so the function can operate later.

`atLeastOneMillion` can be called multiple times with different orders. Each call still uses the threshold recorded when the closure was created.

### 3.1. Lexical Environment

Lexical scope is determined by where a piece of code is written in the program. A closure resolves external variables according to that lexical environment, rather than simply by where the function is called.

```javascript
const message = "Xin chào";

function createGreeter() {
  const name = "Lan";
  return () => `${message}, ${name}!`;
}

const greetLan = createGreeter();
console.log(greetLan()); // Xin chào, Lan!
```

The closure uses `message` from the outer scope and `name` from the `createGreeter` invocation. Even though the function is called after `createGreeter` has returned, it can still access the required bindings.

### 3.2. Closures Can Be Returned or Stored

Closures are not only passed immediately into another function. They can be stored in variables, object properties, callback lists, or returned from another function. This makes it possible to create behavior configured with data at creation time.

Example creating independent counters:

```javascript
function makeCounter() {
  let count = 0;

  return () => {
    count += 1;
    return count;
  };
}

const firstCounter = makeCounter();
const secondCounter = makeCounter();

console.log(firstCounter());  // 1
console.log(firstCounter());  // 2
console.log(secondCounter()); // 1
```

Each call to `makeCounter` creates a separate environment. `firstCounter` and `secondCounter` maintain independent count state. This is an example of a closure encapsulating both behavior and state.

## 4. How Do Lambdas and Closures Differ?

A lambda refers to **how a function is created or expressed**; a closure refers to **the relationship between a function and the environment it requires**. In some languages, a lambda that references no external variables does not need to capture an environment. In many other languages, a lambda that references external variables is implemented as a closure.

| Aspect | Lambda | Closure |
|---|---|---|
| Focus | Expression creating a function, usually unnamed | Function together with its captured lexical environment |
| External variables | May not use any external variables | Retains access to required external bindings |
| State | Can be pure, holding no own state | Can retain and use state from the environment |
| Lifecycle | Depends on how the function is created and stored | Needed environment may outlive the original scope |
| Relationship | A lambda can produce a closure | A closure can be created by a lambda or a nested named function |

Terminology is not used identically across all languages and documentation. Some ecosystems refer to capturing lambdas as closures; some languages consider every nested function that can access its outer environment a closure. Therefore, when reading documentation for a specific language, check that language's exact definition and capture rules.

## 5. How Does Capturing External Variables Work?

**Capture** is the mechanism by which a function retains access to variables outside its local scope. Capture semantics differ across languages: some capture bindings, some require specifying capture by value or by reference, and some restrict which variables may be captured.

### 5.1. JavaScript: Accessing Bindings by Lexical Scope

JavaScript uses lexical scoping. Nested functions can read outer bindings and can modify them if scoping rules allow.

```javascript
function makeSequence(start) {
  let current = start;

  return () => {
    current += 1;
    return current;
  };
}

const nextNumber = makeSequence(10);
console.log(nextNumber()); // 11
console.log(nextNumber()); // 12
```

The closure holds the `current` binding, so subsequent calls observe the updated value. Creating another sequence gives it its own binding.

### 5.2. Java: Captured Local Variables Must Be `final` or Effectively `final`

A Java lambda can reference an enclosing local variable if that variable is `final` or effectively `final` (assigned once and never reassigned afterward).

```java
int minimum = 1_000_000;

Predicate<Order> isLargeOrder = order ->
    order.total() >= minimum;
```

The variable `minimum` is captured inside the lambda. Java does not allow reassigning the local variable `minimum` after it has been captured this way. This does not mean the referenced object is always immutable: if the variable holds a reference to a mutable object, the object's internal state can still change according to the object's rules.

### 5.3. Kotlin: Lambdas Can Access External Variables

Kotlin allows lambdas to reference variables in enclosing scopes:

```kotlin
fun makeThresholdPredicate(threshold: Int): (Int) -> Boolean {
    return { value -> value >= threshold }
}

val atLeastTen = makeThresholdPredicate(10)
println(atLeastTen(12)) // true
```

The returned lambda still uses `threshold` after the factory function has finished. Kotlin also allows lambdas to access mutable local variables according to the language's capture rules.

### 5.4. C++: Capture Lists Explicitly Specify Capture Mode

C++ uses a capture list to specify which external variables a lambda uses and how they are captured:

```cpp
int minimum = 100;

auto isLarge = [minimum](int value) {
    return value >= minimum;
};

auto isLargeByReference = [&minimum](int value) {
    return value >= minimum;
};
```

`[minimum]` captures the variable by value; `[&minimum]` captures by reference. Capture by reference requires careful lifetime management: the reference must not be used after the original object's lifetime has ended. Explicit capture lists help readers see the lambda's dependencies.

### 5.5. Ruby: Blocks, `Proc`s, and Lambdas Can Retain Bindings

Ruby has blocks, `Proc`, and `lambda` to express behavior. They can access local variables declared in the enclosing scope:

```ruby
minimum = 1_000_000
is_large_order = ->(order) { order.total >= minimum }

puts is_large_order.call(order)
```

The lambda retains access to `minimum` via its lexical environment. Ruby also has differences in how `lambda` and `Proc` handle argument counts and `return`/`break`; they should not be treated as completely identical.

## 6. Capture by Value, Capture by Reference, and Mutable State

When a closure uses external data, you need to understand what it holds and how later calls observe changes. This matters greatly for callbacks, asynchronous processing, and DSLs executed at a different time than declaration.

### 6.1. Capture by Value

With capture by value, the lambda holds a copy of the value at the time of capture according to the language's rules. Later changes to the original variable do not necessarily affect the copy used by the lambda.

```cpp
int threshold = 50;
auto predicate = [threshold](int value) {
    return value > threshold;
};
threshold = 100;
// predicate still uses the captured threshold value of 50
```

This is capture-by-value behavior in C++. For complex data types, consider the cost of copying and whether the copy contains references to other mutable data.

### 6.2. Capture by Reference or Shared Binding

With capture by reference, the closure accesses the original object or binding. Changes can be observed through the closure and vice versa. This is useful when shared state must be updated, but error-prone if multiple places mutate the same data.

```cpp
int count = 0;
auto increment = [&count]() {
    ++count;
};

increment();
// count is now 1
```

In JavaScript, the `makeCounter` example above shows repeated closure invocations accessing the same `count` binding. This is one way to manage local state without exposing the variable externally.

### 6.3. Reference Capture and Lifetimes

A closure can outlive the function or block that created it. Some languages automatically manage the required environment; other languages allow non-owning references and require the programmer to ensure the object stays alive.

Common risks include:

- Returning a lambda that references a local variable whose lifetime has ended in C++.
- Retaining callbacks too long, causing closures to hold large objects and increase memory usage.
- Closures holding references to UI objects or services longer than expected, creating reference cycles or resource leaks depending on the environment.
- Asynchronous callbacks running after the state they depend on has been modified or freed.

### 6.4. Mutable State and Concurrency

If multiple threads or asynchronous tasks invoke a closure with mutable state simultaneously, updates can conflict. Synchronization, thread-safe data structures, or pure closures that do not mutate shared state are needed.

Closures encapsulate state, but do not automatically make that state safe for concurrent access.

## 7. Lambdas and Closures in Internal DSLs

Lambdas are especially useful for internal DSLs because a library can accept an expression block supplied by the user. Closures allow that expression block to use data and parameters already present in the enclosing context.

Instead of providing separate functions for every case, a DSL can offer a general structure such as:

```text
filter { <condition> }
where { <condition> }
when { <condition> }
then { <action> }
```

The author places an expression inside the lambda; the library decides when and in what context the lambda is invoked.

### 7.1. Using Lambdas to Pass Conditions

Kotlin example:

```kotlin
data class Order(val total: Long, val paid: Boolean)

fun selectOrders(
    orders: List<Order>,
    condition: Order.() -> Boolean
): List<Order> = orders.filter { order -> order.condition() }

val selected = selectOrders(orders) {
    total >= 1_000_000 && paid
}
```

`condition` is a lambda with a receiver of type `Order`. Inside the block, `total` and `paid` are accessed directly as properties of `Order`. The `selectOrders` function invokes the lambda for each order to decide whether to keep it.

This creates syntax close to the domain: the author focuses on the order condition, while the library handles iteration and building the result list.

### 7.2. Using Closures to Configure Rules

A DSL can construct rules based on an external parameter:

```javascript
function minimumOrderValueRule(minimum) {
  return order => order.total >= minimum;
}

const premiumOrderRule = minimumOrderValueRule(2_000_000);
const eligibleOrders = orders.filter(premiumOrderRule);
```

`premiumOrderRule` is a function configured with a threshold of 2,000,000. The closure retains that threshold for filtering each order. The library can let users create many distinct rules from the same factory function.

### 7.3. Using Lambdas with Receivers to Build Declarative DSLs in Kotlin

Kotlin supports function types with receivers, commonly used to create nested DSLs. Example:

```kotlin
class OrderRuleBuilder {
    var minimumTotal: Long = 0
    var mustBePaid: Boolean = false
}

fun orderRule(block: OrderRuleBuilder.() -> Unit): OrderRuleBuilder {
    val builder = OrderRuleBuilder()
    builder.block()
    return builder
}

val rule = orderRule {
    minimumTotal = 1_000_000
    mustBePaid = true
}
```

The lambda `OrderRuleBuilder.() -> Unit` executes with `OrderRuleBuilder` as its receiver. Thus, inside the block you can assign `minimumTotal` and `mustBePaid` without writing `builder.` before every property. The `orderRule` function creates the builder, executes the block on it, and returns the configuration.

This example illustrates a builder DSL. In a production system, values should be validated after configuration, and an immutable rule object should ideally be returned rather than leaving a mutable builder in circulation.

### 7.4. Closures Enable Context-Aware Callbacks

A DSL can accept a callback invoked when an event occurs:

```javascript
function onStatusChange(expectedStatus, callback) {
  return order => {
    if (order.status === expectedStatus) {
      callback(order);
    }
  };
}

const notifyPaidOrder = onStatusChange("PAID", order => {
  console.log(`Order ${order.id} has been paid`);
});
```

The callback can use both `expectedStatus` and the `order` parameter. The closure preserves the configured condition so the event handler can be invoked later.

## 8. Eager or Deferred Lambda Execution?

When passing a lambda to a DSL, you must know whether the library invokes it immediately or stores it to run later. This difference affects when data is read, side effects, and which values the closure observes.

### 8.1. Eager Execution

For example, a standard `filter` invokes the predicate while iterating the list and returns the computed result. If the lambda captures a mutable variable, the value is read at the time the lambda is called.

### 8.2. Lazy or Deferred Execution

A query builder may store a predicate to execute only when the user requests results. A callback may be invoked after configuration has completed. At that point, a variable captured by the closure may have changed since declaration.

```javascript
let minimum = 100;
const predicate = item => item.value >= minimum;

minimum = 500;
// If predicate is called here, it reads the current minimum binding.
console.log(predicate({ value: 300 })); // false
```

The lambda was created when `minimum` was 100, yet it references the `minimum` binding. When invoked after the variable changed to 500, the expression uses the current value per JavaScript semantics.

For deferred DSLs, decide deliberately whether a rule uses a snapshot of configuration at declaration time or reads fresh state at execution time. If a snapshot is needed, capture an immutable value or copy the configuration appropriately.

## 9. Side Effects and Purity

A lambda may only compute and return a result, or it may mutate state, write logs, make network calls, and perform other effects. For declarative DSLs, pure lambdas are usually easier to test and optimize.

A **pure function** has two main properties: the same inputs produce the same output, and it causes no observable side effects. Example:

```kotlin
val isLargeOrder: (Order) -> Boolean = { order ->
    order.total >= 1_000_000
}
```

This lambda only reads order data and returns a Boolean. Conversely:

```kotlin
val processOrder: (Order) -> Unit = { order ->
    database.save(order)
    emailService.sendReceipt(order)
}
```

The second lambda produces side effects. If the DSL stores it for later execution, it must clearly specify timing, invocation count, error handling, and retry behavior. A callback might be called multiple times during a retry workflow; if sending email lacks idempotency, users could receive duplicate emails.

In DSLs describing rules or queries, pure conditions should be separated from side-effecting actions whenever doing so improves control and testability.

## 10. Nested Lambda Scope and Shadowing

When a DSL uses multiple nested lambdas, parameters or receivers with the same name can appear. This makes expressions harder to read or causes authors to accidentally reference the wrong object.

JavaScript example:

```javascript
orders.forEach(order => {
  order.lines.forEach(line => {
    console.log(order.id, line.quantity);
  });
});
```

Explicitly naming `order` and `line` helps distinguish the two scopes. In DSLs with nested receivers, the problem can be harder to spot because property names are resolved implicitly.

Kotlin allows labels to reference an outer receiver explicitly:

```kotlin
orders.forEach { order ->
    order.lines.forEach { line ->
        println("${order.id}: ${line.quantity}")
    }
}
```

When using nested lambdas with receivers, you can name labels and qualify references explicitly like `this@orderBlock`, or use explicit parameters. Avoid excessive nesting depth if readers must constantly infer the active receiver.

## 11. Common Mistakes When Using Lambdas and Closures

| Mistake | Cause | How to Mitigate |
|---|---|---|
| Capturing mutable variables that change unexpectedly | Closure reads shared binding at execution time | Use immutable snapshots or pass data explicitly |
| Closures retaining objects for too long | Callbacks stored beyond expected lifetimes | Unregister callbacks and restrict references |
| Capturing references past their lifetime | Common with capture by reference in C++ | Ensure object outlives closure or capture by value appropriately |
| Sharing mutable state across threads | Concurrent invocations mutate shared bindings or objects | Synchronize or eliminate shared mutable state |
| Overly long lambdas | Mixing multiple business steps in one expression | Extract named functions and keep lambdas concise |
| Confusing nested lambdas | Multiple receivers or variables sharing names | Use clear parameter names, labels, and limit nesting depth |
| Unpredictable side effects | DSL stores lambda and runs it multiple times or late | Clearly define timing, call count, and retry policy |
| Confusing lambdas with closures | Not distinguishing function expressions from captured environments | Identify which external variables the function needs |

## 12. Principles for Designing Lambda APIs for DSLs

When building an internal DSL, lambda APIs should have a clear contract so users can predict behavior.

1. **Specify clear function types.** State what object the lambda receives, what it returns, and whether returning no value is allowed.
2. **Define execution timing.** State clearly whether the lambda runs immediately, during data traversal, or when a task triggers later.
3. **Specify invocation count.** A predicate may be called once per element; a callback may be called once or multiple times depending on event flow.
4. **Clarify capture semantics.** Explain whether configuration is read as a snapshot or as live state when the lambda runs.
5. **Restrict side effects when appropriate.** For declarative DSLs, favor pure predicates and separate side-effecting actions.
6. **Avoid ambiguous receivers.** Use explicit parameter names or labels when nesting multiple lambdas.
7. **Provide clear error messages.** When an expression is invalid, identify the input type, condition, or context causing the error.
8. **Test edge cases.** Test variable-capturing lambdas, deferred callbacks, repeated calls, exceptions inside callbacks, and concurrent access.

## 13. When to Use Lambdas, Closures, or Named Functions?

| Situation | Usually Suitable Expression |
|---|---|
| A short operation used at a single call site | Inline lambda |
| A condition passed to `filter`, `map`, or similar APIs | Lambda with explicit parameters |
| Behavior that needs to remember previously supplied configuration | Closure capturing configuration |
| Long behavior with many steps or broad reuse | Named function |
| Maintaining private state across invocations | Stateful closure or dedicated object |
| Strict control over complex types and state | Explicit class or interface |

Do not use a closure merely to hide a large amount of state. If behavior has many dependencies, lifecycle rules, or side effects, a named class or object with a clear API is often easier to maintain.

## 14. Conclusion

A lambda is an expression that creates a function, allowing behavior to be passed as a value. A closure is a function paired with the lexical environment it needs, allowing it to keep using external variables after the creating scope has ended. A lambda can form a closure when it captures variables, though closures can also be formed by nested named functions.

In internal DSLs, lambdas let libraries accept user-declared conditions, actions, and structures; closures allow those expressions to carry necessary configuration or context. To design safely and clearly, explicitly specify function types, captured variables, lifetimes, execution timing, side effects, and how shared state is handled.
