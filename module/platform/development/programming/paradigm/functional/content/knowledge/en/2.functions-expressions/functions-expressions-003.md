# Value-Producing Expressions and Execution-Controlling Statements

In **Functional Programming**, we typically describe a problem using computations that produce values, then combine them to obtain larger results. To read and write this style of code accurately, we need to distinguish an **expression** from a **statement**. This is a distinction in **language syntax and semantics**, whereas whether a piece of code is *pure* is a separate question.

This lesson is part of the **Functions and Expressions** chapter of the **FUNCTIONAL_PROGRAMMING** module, focusing on how expressions produce values, how statements direct execution, and how to choose suitable constructs when writing computations in a functional style.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Identify expressions and statements in a program snippet, even when they are nested inside one another.
- Explain why **producing a value** and **controlling execution flow** are two distinct roles.
- Write conditional branches as expressions when selecting a value; choose statements when orchestrating multiple steps.
- Distinguish a **value-producing expression** from a **pure expression without side effects**.
- Reason about evaluation order, *short-circuit* evaluation, and their impact on results.
- Combine expressions and higher-order functions to build clear computations, while recognizing when loops or statements are more readable.

## 2. What Are Expressions and Statements?

An **expression** is a construct that the language allows to be *evaluated* to obtain a value. For example, in JavaScript/TypeScript:

```ts
42                         // Numeric value
10 * 3 + 5                 // 35
"Xin chào".toUpperCase()   // "XIN CHÀO"
quantity > 0               // true or false
isMember ? 90_000 : 100_000
(x: number) => x * x       // A value that is a function
```

The resulting value can be stored in a variable, passed as an argument, returned from a function, or used as a component of a larger expression. An expression does not necessarily succeed in computing: a function call may throw an exception; a computation may also fail to terminate.

A **statement** is a construct used by the language to declare, organize, or control execution: declaring variables, branching, looping, returning control from a function, and so on. In JavaScript/TypeScript:

```ts
const quantity = 3;          // Declaration statement
if (quantity > 0) {          // if statement
  console.log("In stock");   // Statement containing a function call
}
```

In this example, `quantity > 0` is an expression that produces `true` or `false`. The entire `if (...) { ... }` structure is a statement that uses that result to decide which block of code runs.

| Aspect | Expression | Statement |
| --- | --- | --- |
| Primary role | Produces or represents a value | Declares, organizes, or directs execution |
| Typical usage | Assigned to a variable, passed as an argument, nested in another computation | Appears as a step inside a program block |
| Examples in TypeScript | `a + b`, `calculate(a)`, `ok ? x : y` | `const x = ...;`, `if`, `for`, `return` |
| Evaluate or execute | Typically "evaluate an expression" | Typically "execute a statement" |
| Can cause side effects? | **Yes** | **Yes** |

The key point is to **classify each construct according to the rules of the specific language**. You should not assume that "any line with `=` is an expression" or "any line that does work is a statement."

### A Single Line Can Contain Both

```ts
const lineTotal = unitPrice * quantity;
```

- `unitPrice * quantity` is an **expression** multiplying two numbers.
- `const lineTotal = ...;` is a **declaration statement** with an expression on the right-hand side.

Similarly:

```ts
function getShippingFee(total: number): number {
  return total >= 500_000 ? 0 : 30_000;
}
```

Inside the function body, `return` is a **statement**; `total >= 500_000` and the entire conditional operation `... ? ... : ...` are **expressions**. The `return` statement uses the expression's value to end the function call.

An **expression statement** also exists:

```ts
sendReceipt();  // The function call is an expression; the whole line is an expression statement
```

The return value of `sendReceipt()` is discarded at this position; the motivation is usually a side effect, such as sending data or writing a log.

## 3. Conditionals: Selecting a Value or Controlling Actions?

Suppose a store offers free shipping for orders of 500,000 VND or more. The same rule can be described with a statement:

```ts
let shippingFee: number;

if (total >= 500_000) {
  shippingFee = 0;
} else {
  shippingFee = 30_000;
}
```

Here, the `if` statement picks one of two branches to **assign** to a variable. If we only need to compute a single value, JavaScript/TypeScript provides the **conditional expression**:

```ts
const shippingFee = total >= 500_000 ? 0 : 30_000;
```

The expression after `=` is evaluated to produce exactly one fee amount. The `shippingFee` variable is initialized once, eliminating the need for a reassignable temporary variable. Avoiding reassignment narrows the number of states a reader must track.

This highlights an important difference:

- The `if` statement in JavaScript/TypeScript **is not itself a value**, so you cannot write `const fee = if (...) ...`.
- The expression `condition ? valueA : valueB` **produces a value**; only the selected branch is evaluated.

Do not overuse conditional expressions when multiple branches and multiple operations make the code hard to read. For validity checks followed by early returns, statements are often clearer:

```ts
function describeScore(score: number): string {
  if (score < 0 || score > 100) {
    return "Invalid score";
  }

  if (score >= 80) {
    return "Good";
  }

  return score >= 50 ? "Pass" : "Needs improvement";
}
```

### Expression-Oriented Languages Can Differ

This division varies by language. **Kotlin** allows using `if` as an expression:

```kotlin
val shippingFee = if (total >= 500_000) 0 else 30_000
```

**Rust** also allows `if` to be an expression; the branches must return compatible types:

```rust
let shipping_fee = if total >= 500_000 {
    0
} else {
    30_000
};
```

In Rust, a block can return the value of its final expression if no semicolon is placed after that expression:

```rust
let final_total = {
    let shipping_fee = 30_000;
    total + shipping_fee
};
```

Here, `let shipping_fee = 30_000;` is a statement, while `total + shipping_fee` at the end of the block is an expression that produces the value of the entire block. Writing `;` after the last line makes the block evaluate to `()` (*unit*) instead of the total amount.

**There is no universal rule that `if` is always a statement or always an expression.** Always check the syntax and value rules of the language you are using.

## 4. From Action Sequences to Value-Producing Computations

Consider summing the total amount of active items in a shopping cart. The input data is a list, and the desired output is a single monetary amount.

```ts
type CartItem = {
  priceVnd: number;
  quantity: number;
  active: boolean;
};

const cart: readonly CartItem[] = [
  { priceVnd: 120_000, quantity: 2, active: true },
  { priceVnd: 50_000, quantity: 1, active: false },
  { priceVnd: 80_000, quantity: 3, active: true },
];
```

Writing it step by step with execution control:

```ts
let totalVnd = 0;

for (const item of cart) {
  if (item.active) {
    totalVnd += item.priceVnd * item.quantity;
  }
}

// totalVnd = 480_000
```

To reason about this code, we trace how `totalVnd` mutates across each loop iteration. Another way is to express a **data transformation pipeline**:

```ts
const totalVnd = cart
  .filter((item) => item.active)
  .map((item) => item.priceVnd * item.quantity)
  .reduce((sum, amount) => sum + amount, 0);

// totalVnd = 480_000
```

Each function call contributes one transformation:

1. `filter` creates a list of elements matching the condition.
2. `map` creates a list of line amounts per product.
3. `reduce` folds the list of numbers into a single total, starting from `0`.

We can read this structure directly as a computation: **select valid products → compute line amounts → sum them up**. That is why functional thinking often favors functions that produce results and compositions of expressions.

However, remember that `filter` and `map` on JavaScript `Array` **run eagerly** and allocate intermediate arrays. For large data or when a single pass is desired, calling `reduce` directly is also a reasonable expression:

```ts
const totalVnd = cart.reduce(
  (sum, item) =>
    item.active ? sum + item.priceVnd * item.quantity : sum,
  0,
);
```

The `for` version remains completely valid and is sometimes easier to read or better optimized. **Functional programming is a way to organize computations and control side effects**, not a rule banning every statement.

## 5. Purity Is Not Synonymous with "Being an Expression"

An expression can produce a value **and simultaneously mutate the outside world**:

```ts
let counter = 0;

const a = ++counter;         // Expression with value 1 that mutates counter
const b = Date.now();        // Expression reading the system clock
const c = Math.random();     // Expression with a non-deterministic result
const d = console.log("Hi"); // Expression with a logging side effect; d is undefined
```

Therefore, writing a snippet concisely as an expression does not automatically make it pure. A **pure function** has two core characteristics: identical inputs yield the same observable result, and it produces no observable side effects beyond its return value.

```ts
const calculateLineTotal = (
  priceVnd: number,
  quantity: number,
): number => priceVnd * quantity;
```

Given the same arguments, the function above always returns the same result and mutates no external variables. A call `calculateLineTotal(80_000, 3)` can be replaced with `240_000` without changing the observable behavior of the program. That property is called **referential transparency**.

Conversely:

```ts
let calls = 0;

const calculateAndCount = (value: number): number => {
  calls += 1;
  return value * 2;
};
```

Even though `calculateAndCount(3)` always returns `6`, replacing the call with `6` would drop the increment to `calls`, so the function is **impure**.

An easy-to-reason-about design keeps computations pure and places I/O operations at program boundaries:

```ts
type Order = {
  id: string;
  priceVnd: number;
  quantity: number;
};

const makeReceipt = (order: Order) => ({
  orderId: order.id,
  totalVnd: order.priceVnd * order.quantity,
});

// The save function is passed in from the persistence or infrastructure layer.
async function processOrder(
  order: Order,
  save: (receipt: ReturnType<typeof makeReceipt>) => Promise<void>,
) {
  const receipt = makeReceipt(order); // Pure computation
  await save(receipt);                // Side-effect boundary
  return receipt;                     // Return value
}
```

The `await` keyword is part of an expression waiting for a result in JavaScript, yet calling `save` can still produce side effects. Syntax alone does not determine the purity of a computation.

## 6. Evaluation Order and Short-Circuit Evaluation

Composing expressions is only safe when you understand **which subexpressions are evaluated, and in what order**. In JavaScript, for ordinary operands and calls, evaluation proceeds from left to right:

```ts
const result = first() + second();
```

`first()` is called before `second()`. If both functions have side effects, swapping their order can alter behavior even though numeric addition is commutative. When functions are pure and return appropriate numeric values, reasoning about the result becomes much simpler.

Some operators **do not evaluate all of their operands**:

```ts
const fee = isMember ? memberFee : regularFee;
const title = providedTitle ?? "Untitled";
const showDetails = isVisible && renderDetails();
```

- With `condition ? a : b`, only `a` or `b` is evaluated after the condition.
- With `a && b`, if `a` is *falsy*, `b` is not evaluated.
- With `a || b`, if `a` is *truthy*, `b` is not evaluated.
- With `a ?? b`, `b` is evaluated only when `a` is `null` or `undefined`.

In JavaScript, `&&` and `||` **return one of their operands**, not necessarily a Boolean value. For example, `"" || "Default"` returns `"Default"`, while `0 ?? 10` returns `0`.

Consider:

```ts
let count = 0;
const answer = false && ++count;

// answer === false
// count === 0: the expression ++count is not evaluated
```

The code above shows that a side effect can be deferred or skipped depending on how an expression controls evaluation. Hiding side effects deep inside conditional expressions makes programs harder to read and test; when side effects matter, make the steps explicit.

### Eager Evaluation and Lazy Evaluation

**Eager evaluation** means a computation runs as soon as the expression is evaluated. For example, `cart.map(...)` in JavaScript applies the callback immediately to every element; it does not automatically become a lazy computation pipeline just because it is written in a functional style.

**Lazy evaluation** defers a computation until its result is needed. In JavaScript, you can defer work by passing a zero-argument function:

```ts
const expensiveValue = (): number => {
  console.log("Computing...");
  return 42;
};

const choose = (useValue: boolean, getValue: () => number) =>
  useValue ? getValue() : 0;

choose(false, expensiveValue); // Does not call expensiveValue
choose(true, expensiveValue);  // Performs the computation now
```

A function like `expensiveValue` passed to be called later is often called a *thunk*. JavaScript also has generators and iterators to produce sequences on demand; other languages may support lazy evaluation more broadly. **Expression syntax** and **evaluation strategy** are two distinct dimensions to separate.

## 7. Functions as Values: Expressions Can Produce Other Functions

In functional programming, a function can appear as a **value**: stored in a variable, passed as a parameter, or returned from a function. Thus, expressions can produce not only numbers or strings, but also computational behaviors to be combined later.

```ts
type Product = { name: string; priceVnd: number };

const minPrice = (threshold: number) =>
  (product: Product): boolean => product.priceVnd >= threshold;

const products: readonly Product[] = [
  { name: "Book", priceVnd: 90_000 },
  { name: "Keyboard", priceVnd: 350_000 },
  { name: "Pen", priceVnd: 15_000 },
];

const premium = products.filter(minPrice(100_000));
// [{ name: "Keyboard", priceVnd: 350_000 }]
```

`minPrice(100_000)` returns a function that can serve as a filter predicate. We do not need to mutate the original list or any external counter variable. This is a small example of a **higher-order function** and **computation composition**.

Another way to see this "value-producing" nature is when working with `map`:

```ts
const doubled = [1, 2, 3].map((n) => n * 2);
// [2, 4, 6]
```

The callback `(n) => n * 2` returns the expression `n * 2`. If switched to a function body with curly braces, `return` must be written explicitly:

```ts
const wrong = [1, 2, 3].map((n) => {
  n * 2; // The expression is evaluated, but its value is discarded
});
// [undefined, undefined, undefined]

const right = [1, 2, 3].map((n) => {
  return n * 2; // The return statement returns the value from the callback
});
// [2, 4, 6]
```

This mistake is common because the **expression body** of an arrow function returns implicitly, whereas a **block body** `{ ... }` does not automatically return its final expression like Rust does.

In deeper topics, structures like `Option`, `Result`, `Promise`, and `map`/`flatMap` operations show how to combine computations that may lack a result, fail, or run asynchronously. They pave the way to **Functor** and **Monad**, but the foundation remains the same: understanding what value each step produces, how combination works, and where side effects are managed.

## 8. Recursion Also Describes Computation Flow with Values

Loops typically use variables that mutate over time. Recursion can express a computation in terms of a **base case** and the **result of a smaller subproblem**:

```ts
function sum(values: readonly number[], index = 0): number {
  return index >= values.length
    ? 0
    : values[index] + sum(values, index + 1);
}

sum([2, 4, 6]); // 12
```

On each call, the conditional expression picks `0` or builds the total from the current element and the recursive call. There is no externally mutated accumulator variable.

However, recursion is not always better: JavaScript generally does not guarantee tail-call optimization, so a very long list can cause a stack overflow. For ordinary array summation, `reduce` or a loop is usually more practical. The takeaway here is how to **model results**, not to force every problem into recursion.

## 9. Choosing Appropriately in Software Design

| Situation | Typically Suitable Representation | Reason |
| --- | --- | --- |
| Computing taxes, fees, scores, formatting data from inputs | Pure expressions/functions | Easy to compose, test, and substitute with values |
| Picking one of two simple values | Conditional expression or value-returning `if` if supported by the language | Avoids reassignable variables used only to hold the result |
| Filtering, transforming, aggregating datasets | `filter`, `map`, `reduce`, or their counterparts | Expresses data-driven transformations |
| Checking conditions and exiting early | `if` and `return` statements | Clear exception flows and boundary conditions |
| Writing to databases, calling networks, logging, updating UI | Statements / explicit side-effect boundaries | Easy to pinpoint timing and execution order |
| Processing very large data, minimizing allocations | Single-pass `reduce`, iterators, generators, or loops | Balances time and memory costs |
| Many complex conditional branches | `switch`/`when`/`match` or well-named functions | Avoids deeply nested ternary operators that are hard to follow |

Practical guidelines:

1. **Ask "what is the result of this step?"** Before writing a chain of operations, identify the input type, output type, and conversion rule.
2. **Prefer explicitly passed data.** A function that reads global variables or mutates input objects obscures the relationship between expression and result.
3. **Do not confuse variable immutability with object immutability.** `const` in JavaScript prevents reassigning the variable binding; object properties can still be mutated without additional constraints.
4. **Keep value-selecting branches short and meaningful.** If nested expressions become hard to read, name subcomputations or use statements.
5. **Separate computation from I/O where possible.** This enables testing business rules without spinning up databases or networks.
6. **Verify language-specific rules.** `if`, blocks, assignments, semicolons, exceptions, and evaluation rules can differ across JavaScript, Rust, Kotlin, Haskell, or Python.

## 10. Self-Check

**Question 1.** In TypeScript, identify the expressions and statements:

```ts
const fee = isVip ? 0 : 20_000;
```

**Answer:** `isVip`, `0`, `20_000`, and the entire `isVip ? 0 : 20_000` are expressions; the whole line `const fee = ...;` is a declaration statement.

**Question 2.** What does the following snippet print and why?

```ts
let attempts = 0;
const result = true || ++attempts;
console.log(result, attempts);
```

**Answer:** It prints `true 0`. The `||` operator short-circuits, so the right-hand side `++attempts` never runs.

**Question 3.** Why are the results different?

```ts
const a = [1, 2].map((n) => n + 1);
const b = [1, 2].map((n) => { n + 1; });
```

**Answer:** `a` equals `[2, 3]` because the callback has an expression body with an implicit return. `b` equals `[undefined, undefined]` because the callback has a block body and no `return` statement.

**Question 4.** Is the call `Date.now()` an expression? Is it pure?

**Answer:** Yes, it is a function-call expression that produces a value. It is not pure because its result depends on system time, not solely on explicit inputs.

**Question 5.** When are loops and statements more appropriate than a `filter().map().reduce()` chain?

**Answer:** When you need early termination control, multiple side-effecting operations, or to avoid intermediate arrays on a hot path. Readability and runtime characteristics of the program guide the choice.

## 11. Takeaways

In a given language, **an expression is what gets evaluated to obtain a value**, whereas **a statement organizes and controls execution steps**. They frequently appear together inside a function and complement each other. Functional programming shines when most business rules are expressed as computations with clear inputs and outputs, easy to compose and with minimal side effects. Choose syntax based on clarity, correctness, and operational cost rather than the fewest number of statements.
