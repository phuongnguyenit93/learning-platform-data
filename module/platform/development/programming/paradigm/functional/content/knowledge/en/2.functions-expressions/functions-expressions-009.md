# Anonymous Functions, Named Functions, and Choosing for Readability

In functional programming, **functions are values**: we can assign functions to variables, pass them to other functions, return functions from a function, and compose transformations out of small functions. JavaScript and TypeScript provide multiple ways to write functions, from named `function` declarations and anonymous function expressions to arrow functions. Any syntax can be useful; what governs the choice is **whether readers can understand the function's intent and contract at the point of use**.

This lesson is in the **Functions and Expressions** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We connect function naming to the broader goals of functional programming: writing pure functions, minimizing data mutation, using higher-order functions, composing processing steps, and separating side effects. Examples use TypeScript, yet the reasoning about naming and readability applies to many languages with first-class functions.

After this lesson, you will be able to:

- Distinguish **named function declarations**, **anonymous function expressions**, **named function expressions**, and **arrow functions**.
- Choose how to express a callback based on complexity, business-rule significance, and reusability.
- Explain key differences to remember regarding `hoisting`, name scope, `this`, closures, and recursion.
- Structure `filter`, `map`, and `reduce` chains so each step clearly conveys business intent.
- Avoid confusing "named function" with "pure function" or "anonymous function" with "hard-to-debug function."

## 1. Functions as Values in the Functional Programming Model

A program can treat a function as an argument to another function:

```ts
type Transformer = (value: number) => number;

const double: Transformer = (value) => value * 2;

const applyTwice = (
  operation: Transformer,
  value: number,
): number => operation(operation(value));

console.log(applyTwice(double, 3)); // 12
```

`double` is a **value of function type**. `applyTwice` is a **higher-order function** because it takes a function as an argument. We can swap `double` for another transformation without changing `applyTwice`'s structure.

Writing a function in named or anonymous form **does not change the principle that functions are values**. What to consider is whether the function's purpose needs its own name so readers recognize its meaning.

For example, this is a simple transformation recognizable right at the call site:

```ts
const doubled = [1, 2, 3].map((value) => value * 2);
// [2, 4, 6]
```

However, if a callback checks a lengthy policy repeated across several places, extracting it into a named function expresses the same rule using a shared domain term.

## 2. Four Common Ways to Write Functions

### 2.1. Named Function Declaration

```ts
function calculateSubtotal(
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
}

const subtotal = calculateSubtotal(25_000, 3); // 75000
```

The name `calculateSubtotal` is an identifier callable within its declaration scope. This form has clear structure, suitable for a reused operation or a rule with a stable domain name.

At standard module scope, a function declaration can be called **before its position in source code** due to JavaScript's hoisting mechanism. This does not mean functions should be arranged haphazardly; placing definitions where they are easy to find remains important.

### 2.2. Anonymous Function Expression

```ts
const calculateLineTotal = function (
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
};

const total = calculateLineTotal(25_000, 3); // 75000
```

There is no name immediately after the `function` keyword, making this an **anonymous function expression**. The expression evaluates to a function value assigned to `calculateLineTotal`. That variable is the name the rest of the program uses to call the function.

In modern JavaScript, the name `calculateLineTotal` can be **inferred** as the function's `name` property. Thus, "anonymous expression" does not mean the function's name is always blank in debugging tools.

### 2.3. Named Function Expression

```ts
const calculateLineTotalNamed = function lineTotal(
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
};

console.log(calculateLineTotalNamed(25_000, 3)); // 75000
```

This is still an **expression**, yet the function carries its own internal name `lineTotal`. That name is typically in scope **only inside the function body itself**, useful for recursion or displaying a name while debugging. Outside, callers use the variable `calculateLineTotalNamed`; `lineTotal(...)` cannot automatically be called in the outer scope.

Clearly distinguish the **outer identifier** from the **inner self-reference name**. In some situations, picking two different names adds confusion; use this form when the internal name genuinely helps.

### 2.4. Arrow Function

```ts
const calculateLineTotalArrow = (
  unitPriceVnd: number,
  quantity: number,
): number => unitPriceVnd * quantity;
```

Arrow functions are convenient for short transformations, especially when passed inline to `map`, `filter`, or other higher-order functions. Arrow syntax directly expresses the return value when using an expression body.

If multiple statements are needed, use a block body and `return`:

```ts
const calculateDiscount = (
  subtotalVnd: number,
): number => {
  if (subtotalVnd < 200_000) {
    return 0;
  }

  return Math.floor(subtotalVnd * 0.1);
};
```

In this case, the arrow function remains readable. Having a multi-line body **does not automatically require** switching to a `function` declaration; choose a style consistent with the codebase and the function's responsibility.

## 3. Comparing Syntax and Behavior

| Form | Short Example | Name Used by Callers | Key Characteristics |
| --- | --- | --- | --- |
| Named declaration | `function f(x) { return x; }` | `f` | Function declaration is hoisted in its enclosing scope |
| Anonymous function expression | `const f = function (x) { return x; };` | Variable `f` | `const` variable is usable only after initialization |
| Named function expression | `const f = function inner(x) { return x; };` | `f`; `inner` is in scope inside the body | Useful for self-reference |
| Arrow function | `const f = (x) => x;` | Variable `f` if assigned | Lexical `this` from enclosing scope; no own `arguments` |

All four forms can serve as functions that take inputs and return outputs. However, **arrow functions and regular functions are not always interchangeable**: `this` semantics, `arguments`, and usage with `new` differ. We will examine these closely in section 7.

### 3.1. Hoisting and Initialization Order

With a function declaration at module scope, the following call can work:

```ts
const result = triple(4); // 12

function triple(value: number): number {
  return value * 3;
}
```

By contrast, a `const` variable holding a function cannot be used before execution reaches its initialization:

```ts
// Error example; do not run in the same sample file above.
const result = tripleArrow(4); // ReferenceError at runtime

const tripleArrow = (value: number): number => value * 3;
```

At that point, `tripleArrow` sits in the **temporal dead zone** of the `const` declaration. TypeScript can also report a compile-time error for using a variable before its declaration. The difference lies in **how variables are declared and initialized**, not in the function's purity.

Organizing code for readability generally matters more than exploiting hoisting. Do not treat calling before definition as the sole reason to convert every arrow function into a function declaration.

## 4. When Anonymous Callbacks Make Code Easier to Read

An anonymous callback helps when it is **short, self-explanatory, and only needs to be understood right at the call site**.

```ts
const pricesVnd = [25_000, 40_000, 15_000];

const withTaxVnd = pricesVnd.map(
  (priceVnd) => Math.round(priceVnd * 1.08),
);
```

In this example, the assumed `8%` rate and rounding rule only illustrate mapping; this is not tax-calculation guidance. Readers can grasp the arithmetic right on the spot. If this were a real financial policy reused in multiple places, name the policy and place the rate or rounding rule in an explicit contract.

Another case is chaining simple transformations:

```ts
const names = ["  Lan  ", "  Minh  ", "  An  "];

const normalizedNames = names
  .map((name) => name.trim())
  .filter((name) => name.length >= 3);

// ["Lan", "Minh"]
```

The `map`-then-`filter` chain is enough for readers to follow the sequence. Extracting those two callbacks into `trimWhitespace` and `hasThreeCharacters` merely to obey a "no anonymous functions" rule can increase navigation hops without adding meaning.

However, if the "valid name" check involves more complex business rules (such as Unicode handling, length limits, or error reporting), turn it into a named function with dedicated test cases.

## 5. When Named Functions Reveal Business Intent

Suppose a ticketing application needs to select tickets **eligible for a refund**. Illustrative policy: ticket is paid, unused, and has at least `24` hours remaining before departure.

Writing the entire condition inline in a callback:

```ts
type Ticket = Readonly<{
  id: string;
  paid: boolean;
  used: boolean;
  departureEpochMs: number;
  priceVnd: number;
}>;

const nowEpochMs = 1_800_000_000_000;

const eligibleTickets = tickets.filter(
  (ticket) =>
    ticket.paid &&
    !ticket.used &&
    ticket.departureEpochMs - nowEpochMs >= 24 * 60 * 60 * 1000,
);
```

The snippet assumes an existing `tickets` variable. It is not overly long, yet there is a business concept worth identifying: **a ticket eligible for refund**. We can name it:

```ts
const HOURS_BEFORE_DEPARTURE = 24;
const MS_PER_HOUR = 60 * 60 * 1000;

function isRefundEligible(
  ticket: Ticket,
  nowEpochMs: number,
): boolean {
  const remainingMs = ticket.departureEpochMs - nowEpochMs;

  return (
    ticket.paid &&
    !ticket.used &&
    remainingMs >= HOURS_BEFORE_DEPARTURE * MS_PER_HOUR
  );
}

const eligibleTickets = tickets.filter(
  (ticket) => isRefundEligible(ticket, nowEpochMs),
);
```

The `filter` step now expresses *what criterion is being filtered*; `isRefundEligible` explains *which conditions make up that criterion*. If another API displays ticket status or validates refund requests, those places can share the same rule when the semantics truly match.

The name `isRefundEligible` also acts as a testable claim. When the rule changes from 24 to 48 hours, maintainers know where to look.

**Caution:** The timestamp variable is passed into the function rather than reading `Date.now()` directly inside the body. Consequently, `isRefundEligible` is pure with respect to its arguments: identical `ticket` and `nowEpochMs` yield the same result. Choosing a named function does not create purity by itself; **how data is obtained and internal behavior** decide that.

## 6. Named Callbacks When Reused or Needing Separate Explanation

You can pass a named function directly when signatures match:

```ts
type Product = Readonly<{
  sku: string;
  available: boolean;
  priceVnd: number;
}>;

const isAvailable = (product: Product): boolean => product.available;
const getPriceVnd = (product: Product): number => product.priceVnd;

const activePricesVnd = products
  .filter(isAvailable)
  .map(getPriceVnd);
```

This snippet assumes a `products` list is provided. The meaning of the pipeline is easy to read: keep available products, then extract prices.

When a function accepts extra customization arguments, be careful before passing it directly to APIs like `map` or `filter`. JavaScript array methods pass multiple arguments to callbacks: `(value, index, array)`. If your function's second parameter has a **different meaning** (such as a tax rate), passing it directly can cause subtle bugs.

Example to avoid:

```ts
const multiply = (value: number, factor: number): number =>
  value * factor;

// Wrong meaning: factor receives array indices 0, 1, 2...
const wrong = [10, 20, 30].map(multiply);
// [0, 20, 60]
```

A safer approach is to **fix the business-meaningful parameter** using an arrow function:

```ts
const factor = 2;

const correct = [10, 20, 30].map(
  (value) => multiply(value, factor),
);
// [20, 40, 60]
```

In this case, the anonymous callback clarifies how two different contracts connect. Writing an extra one-line callback is worthwhile because it prevents confusing `index` with `factor`.

## 7. Semantic Differences Not to Overlook

### 7.1. Arrow Function `this` Is Lexical

An arrow function **has no `this` of its own**; it captures `this` from the enclosing scope at creation time. Regular functions receive `this` based on how they are called (unless bound with `bind` or governed by another specific mechanism).

One case where an arrow function expresses intent well is returning a callback from a class method:

```ts
class PriceFormatter {
  constructor(private readonly currency: string) {}

  makeFormatter(): (value: number) => string {
    return (value) => this.currency + ": " + value.toString();
  }
}

const format = new PriceFormatter("VND").makeFormatter();
console.log(format(25000)); // "VND: 25000"
```

The arrow captures `this` from the `makeFormatter` call, so after returning it still accesses `currency` properly. Using `function (value) { return this.currency ... }` without binding could leave `this` pointing away from the `PriceFormatter` instance when invoked; TypeScript in strict mode may even report a `this` error.

**Do not** mechanically replace all object methods with arrow functions. Regular methods remain appropriate when `this` should reflect the receiver at call time; arrow class fields carry their own trade-offs in function allocation and inheritance behavior.

### 7.2. `arguments` and Use as a Constructor

Regular functions can access their call's `arguments` object; arrow functions have no `arguments` of their own. In TypeScript, prefer explicit parameters or rest parameters:

```ts
const sum = (...values: number[]): number =>
  values.reduce((total, value) => total + value, 0);

console.log(sum(1, 2, 3)); // 6
```

Arrow functions also **cannot be invoked with `new`** and have no `prototype` for constructor usage like regular functions. If you need to instantiate objects via classes or constructors, use the appropriate construct instead of changing syntax arbitrarily.

### 7.3. Arrow Functions Returning Object Literals

In expression-body form, returning an object literal directly requires wrapping it in parentheses:

```ts
const toLabel = (id: string) => ({ id, selected: false });

console.log(toLabel("A"));
// { id: "A", selected: false }
```

Writing `(id) => { id, selected: false }` causes the curly braces to be parsed as a **block body**, not a returned object literal. This is a small syntactic detail that easily causes bugs when transforming data with `map`.

### 7.4. Internal Names and Recursion

Named function expressions help when a function needs to **call itself** without depending on an outer variable name:

```ts
type TreeNode = Readonly<{
  value: string;
  children: readonly TreeNode[];
}>;

const countNodes = function countNodeRecursively(
  node: TreeNode,
): number {
  return 1 + node.children.reduce(
    (count, child) => count + countNodeRecursively(child),
    0,
  );
};

const tree: TreeNode = {
  value: "root",
  children: [
    { value: "left", children: [] },
    { value: "right", children: [] },
  ],
};

console.log(countNodes(tree)); // 3
```

The name `countNodeRecursively` is meaningful only inside the function body, while `countNodes` is how external callers invoke it. This self-reference capability illustrates the syntax; it does not mean every recursive function must use a named function expression. A named function declaration like `function countNodes(...)` is also a very readable option.

For deeply nested trees, direct recursion can hit call stack limits; iterating with an explicit stack or another strategy may fit better. Naming does not change that execution limit.

## 8. Function Names and Debuggability

A common reason given to avoid anonymous functions is "no name appears in stack traces." That claim is **not entirely true** in modern JavaScript. Runtimes typically infer names from variables or properties, for example:

```ts
const normalizeEmail = (email: string): string =>
  email.trim().toLowerCase();

console.log(normalizeEmail.name); // usually "normalizeEmail"
```

However, the name displayed in stack traces also depends on the runtime, compiler, minifier, source maps, and how the function was created. **Do not rely on `Function.name` as a stable business contract** after bundling.

Naming still matters in two ways:

1. **Code readability:** someone reading `filter(isRefundEligible)` knows the intent without opening the implementation.
2. **Locatability:** a function with a specific business-domain name is easy to search for, set breakpoints on, and discuss in code reviews.

For a callback doing only `x => x + 1`, a separate name rarely improves debugging enough to justify the fragmentation. For a multi-condition business rule, a name can significantly cut the time needed to understand behavior.

## 9. Clear Names Support Function Composition

A data transformation chain can move from anonymous expressions to named functions as semantic complexity grows. Consider a list of payments:

```ts
type Payment = Readonly<{
  id: string;
  status: "paid" | "pending" | "failed";
  amountVnd: number;
  refundedVnd: number;
}>;

const payments: readonly Payment[] = [
  { id: "P1", status: "paid", amountVnd: 100_000, refundedVnd: 20_000 },
  { id: "P2", status: "pending", amountVnd: 50_000, refundedVnd: 0 },
  { id: "P3", status: "paid", amountVnd: 80_000, refundedVnd: 0 },
];

const isSettled = (payment: Payment): boolean =>
  payment.status === "paid";

const netPaidAmountVnd = (payment: Payment): number =>
  payment.amountVnd - payment.refundedVnd;

const totalNetPaidVnd = payments
  .filter(isSettled)
  .map(netPaidAmountVnd)
  .reduce((total, amount) => total + amount, 0);

console.log(totalNetPaidVnd); // 160000
```

Here we choose:

- `isSettled` gets its own name because it defines **which transactions count**; the name reflects a domain decision.
- `netPaidAmountVnd` gets its own name because it defines **net amount**; if refund policy changes, where to look is clear.
- The callback `(total, amount) => total + amount` stays anonymous because it is just obvious addition with no independent policy.

The example assumes `refundedVnd` is valid and does not exceed `amountVnd`. In a real system, this invariant must be enforced at the boundary where `Payment` is created or validated. If "paid" status can include disputed transactions, the definition of `isSettled` must reflect the exact policy.

**Trade-off:** if the entire pipeline is used only once and extra names create too many jumps, keeping some expressions inline may be better. If rules are reused across places, naming prevents duplicated logic or silent variations.

## 10. Closures: Anonymous Functions Can Still Hold Hidden State

An anonymous function can **close over** variables from its enclosing scope. That is the closure mechanism, very useful for creating functions with pre-fixed parameters:

```ts
const minimumAmountVnd = 200_000;

const hasMinimumAmount = (
  amountVnd: number,
): boolean => amountVnd >= minimumAmountVnd;

console.log(hasMinimumAmount(250_000)); // true
```

If `minimumAmountVnd` is a `const` holding an immutable number and there are no other side effects, this function can be reasoned about as a comparison against a fixed configuration. Yet if a closure captures a **mutable variable**, behavior can vary over time for the same argument:

```ts
let thresholdVnd = 200_000;

const isAboveThreshold = (amountVnd: number): boolean =>
  amountVnd >= thresholdVnd;

console.log(isAboveThreshold(250_000)); // true
thresholdVnd = 300_000;
console.log(isAboveThreshold(250_000)); // false
```

A function name cannot guarantee purity here. Choose a clearer design with **explicit parameters**:

```ts
const meetsThreshold = (
  amountVnd: number,
  thresholdVnd: number,
): boolean => amountVnd >= thresholdVnd;

console.log(meetsThreshold(250_000, 200_000)); // true
console.log(meetsThreshold(250_000, 300_000)); // false
```

And if the same threshold is reused across many calls, a higher-order function can be built:

```ts
const makeMinimumAmountPredicate = (
  thresholdVnd: number,
): ((amountVnd: number) => boolean) =>
  (amountVnd) => meetsThreshold(amountVnd, thresholdVnd);

const qualifiesForPromotion = makeMinimumAmountPredicate(200_000);

console.log(qualifiesForPromotion(250_000)); // true
```

This combines a **named function as a policy boundary** with an **anonymous arrow function as an implementation detail**. Not every helper subfunction needs its own name.

## 11. Quick Readability Guidelines

| Situation | Usually Reasonable Choice | Reason |
| --- | --- | --- |
| One-line transformation, meaning clear in place | Inline arrow function | Fewer jumps, transformation visible immediately |
| Condition expressing a business rule | Clearly named function | Searchable, self-documenting, reusable, independently testable |
| Function exported as a module interface | Function declaration or explicitly named `const` | Stable contract and name for callers |
| Needs recursion or self-reference | Named declaration or named function expression | Clear self-calling identifier |
| Callback needing `this` from enclosing scope | Arrow function | Lexical `this` semantics fit |
| Method needing call-site `this` | Regular method or function | Avoids locking outer-scope `this` accidentally |
| Multiple callbacks sharing the same policy | Extract a named function | Reduces risk of updating one site and forgetting another |
| Function merely forwards an obvious operation | Keep inline if clear | Avoids meaningless layers of abstraction |

These are **starting points to weigh**, not absolute laws. Module structure, team style consistency, lint rules, and language characteristics also play a role. The goal is that readers neither chase pointless names nor decode long callbacks hiding critical decisions.

### A Quick Code-Review Litmus Test

Read the call line and ask yourself:

- **Reading this line alone, do I know what is being transformed or checked?**
- **If the rule changes, is there one clear place to update?**
- **Does the function name add meaning beyond the expression wrapped inside?**
- **Does the function need external data or cause side effects not reflected in its name?**
- **Does passing the callback directly cause parameter mismatches with `index`/`array` or `this`?**

If a callback is long enough that readers must pause to unpack multiple conditional branches, that is a signal to consider a named function. Still, do not extract a name solely because a tool warns "over three lines" without considering the code's responsibility.

## 12. Common Misconceptions

**"Anonymous functions are always hard to read."** False: a callback `(x) => x * 2` is often clearer than creating a single-use `double` function. Readability depends on context.

**"Named functions are always pure."** False: `function save() { ... }` can still write to a database or mutate globals. Purity is a property of **behavior**, not syntax or naming.

**"Use arrow functions everywhere for consistency."** Not quite: arrow functions have no own `this`, cannot act as constructors with `new`, and differ semantically from regular functions. Choose according to execution needs.

**"Name as many functions as possible."** Too many names for operations without distinct concepts fragment the code. A name should answer "why does this function exist?"

**"A named function expression makes its internal name visible in all scopes."** No: internal names like `inner` are scoped to the function body; `inner()` cannot automatically be called outside.

**"Arrow functions have no names in stack traces."** Not always: many runtimes infer names from variables or properties. Still, displayed names can change after bundling and minification.

**"`map` passes only one argument to its callback."** False: `map` also passes index and array; `filter` does too. Passing a function whose second parameter means something else can introduce subtle bugs.

**"Converting a function expression to a function declaration always preserves behavior."** Not in every context: initialization order, scope, `this`, and module rules can matter. Understand the intent before refactoring.

## 13. Applied Exercises

**Exercise 1 — Find a business name.** Given the order-filtering snippet:

```ts
const eligible = orders.filter(
  (order) =>
    order.status === "paid" &&
    !order.cancelled &&
    order.totalVnd >= 300_000,
);
```

Choose a name that expresses the policy, such as `qualifiesForLoyaltyPoints`, and rewrite the callback calling the named function. Explain why using the new name helps readers understand the purpose better. Assume `orders` and its fields have already been validated.

**Exercise 2 — Avoid useless extraction.** For `[1, 2, 3].map((n) => n + 1)`, explain when to keep it inline and when an `increment` function might carry real value, such as in a multi-step composition or under a clear contract.

**Exercise 3 — Spot the callback bug.** Trace mentally:

```ts
const multiplyBy = (value: number, factor: number): number =>
  value * factor;

const unexpected = [2, 4, 6].map(multiplyBy);
const intended = [2, 4, 6].map((value) => multiplyBy(value, 3));
```

Predict the two arrays. **Answer:** `unexpected` is `[0, 4, 12]` because `factor` receives indices `0, 1, 2`; `intended` is `[6, 12, 18]`. Here an arrow callback fixes the desired parameter.

**Exercise 4 — Purity and closures.** Write two versions checking a discount threshold: one reading an outer `let` variable, and one taking the threshold as an argument. Analyze testability and why results can change despite identical primary inputs.

**Exercise 5 — Names and scope.** Create a named function expression using recursion to sum from `1` to `n` for non-negative integer `n`. Call it via the outer variable, then explain why the name placed after `function` is usable only inside the body. Note call stack limits when `n` is very large.

**Self-Check Question:** A two-line callback computes a complex condition based on refund policy, while a four-line callback just normalizes a string through obvious steps. Must the four-line callback always be extracted first? **No.** The callback expressing the **refund policy** is likely worth naming more, because the name exposes and protects a business concept. Line count is only a secondary hint.

In function design, choosing between **anonymous and named** works best when driven by the meaning readers need to grasp. Use short expressions in place when the operation is obvious; name a function when it embodies a rule, invariant, contract, or intent worth recognizing. Also understanding differences in hoisting, `this`, name scope, and closures ensures those choices stay both readable and behaviorally sound.
