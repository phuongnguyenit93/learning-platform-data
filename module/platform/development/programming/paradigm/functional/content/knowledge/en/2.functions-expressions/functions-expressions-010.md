# Lexical Scope and Variable Lookup Rules

In **Functional Programming**, a function can be passed as an argument, returned from another function, or stored to be called later. To understand which values such a function will use, we must answer a foundational question: **when encountering a variable name inside a function body, where does the program look up the corresponding binding?**

**Lexical scope (also called static scope)** is the rule where linking a **variable name to its declaration** is primarily determined by the **nesting structure of the source code**, not by whichever function happens to call another at runtime.

Look at this TypeScript/JavaScript example:

~~~typescript
const language = "vi";

function greeting(): string {
  return language;
}

function caller(): string {
  const language = "en";
  return greeting();
}

console.log(caller()); // "vi", not "en"
~~~

`greeting` is **defined in the scope** containing the binding `language = "vi"`. Even though `caller` declares a variable with the same name, calling `greeting()` still resolves `language` using the **environment where `greeting` was defined**. This is the difference between **lexical scope** and the misconception that "wherever a function is called from, it grabs variables from there."

This lesson belongs to the **Functions and Expressions** chapter of the **FUNCTIONAL_PROGRAMMING** module. Mastering lexical scope supports reasoning about **pure functions, immutable data, higher-order functions, composition, closures, recursion, and lazy evaluation**. It also prepares the ground for reading Functor/Monad structures: callbacks passed to `map`, `bind`, or `fmap` still look up variables in the scope where they were defined, without switching to the caller's environment.

After this lesson, you will be able to:

- Describe **scope**, **binding**, **lexical environment**, and the inner-to-outer variable lookup algorithm.
- Correctly predict results when **nested scopes**, **shadowing**, callbacks, and functions returning functions are present.
- Distinguish lexical scope from **dynamic scope**, **value lifetime**, **call stack**, and **prototype lookup**.
- Accurately explain that closures hold links to **bindings**, not always snapshots of values at definition time.
- Use `let`, `const`, `var`, lambdas, `let ... in`, and `where` in accordance with language semantics.
- Spot side-effect risks from closure-shared state; design pure functions and tests based on explicit environment inputs.

## 1. Core Vocabulary: Name, Binding, Scope, and Value

Before asking whether "a variable is inside or outside," we must separate the things often lumped together as **variable**:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identifier (name)** | Symbol appearing in code | `price`, `rate`, `calculate` |
| **Declaration** | Place introducing a name into a scope | `const rate = 10` |
| **Binding** | Association between a name and its storage/value per language semantics | Name `rate` is bound to its declaration |
| **Scope** | Region of source code where a binding is active for lookup | Function body, block, module |
| **Value** | Data currently provided by the binding | Number `10`, object, or function |
| **Lexical environment** | Model of a scope's bindings and link to the enclosing environment | `{rate ↦ 10, parent ↦ ...}` |

Example:

~~~typescript
const rate = 10;

function total(amount: number): number {
  const tax = amount * rate / 100;
  return amount + tax;
}
~~~

Inside `total`'s body:

- `amount` is a parameter, having a binding in the scope of the function call.
- `tax` is declared inside `total`'s body, so it is a local name.
- `rate` is **not declared inside `total`'s body**, yet is found in the enclosing environment.
- `number`, `return`, and `const` are syntactic/type elements, not business variables looked up like `rate`.

**A value can change while the binding remains the same binding.** JavaScript allows `let` to be reassigned; with `const`, the binding cannot be reassigned, yet the object it references **can still be mutated** unless another immutability mechanism is present.

## 2. Variable Lookup Rule: Searching Inner-to-Outer

Under standard lexical scoping, when a program resolves a name `x`, we can picture the rule as:

1. Check whether the **current scope** has a binding named `x`.
2. If yes, use that binding according to the language's initialization/access rules.
3. If not, move to the **enclosing lexical scope**.
4. Repeat up to the appropriate module/global environment.
5. If no valid binding exists, accessing the name usually fails; error details depend on the language and syntax.

**Important:** If a binding `x` is found yet is currently **uninitialized**, do not "skip it to look for an outer `x`." JavaScript's `let` *temporal dead zone* example will be shown later.

### 2.1. Environment Chain Diagram

~~~text
Source code:

const x = "global";
function outer() {
  const y = "outer";
  return function inner() {
    const z = "inner";
    return `${x}-${y}-${z}`;
  };
}

Environment chain of inner:

┌──────────────────────────────┐
│ inner: z = "inner"           │
└──────────────┬───────────────┘
               │ parent
               v
┌──────────────────────────────┐
│ outer: y = "outer"           │
└──────────────┬───────────────┘
               │ parent
               v
┌──────────────────────────────┐
│ module: x = "global"         │
└──────────────────────────────┘
~~~

When `inner` uses `z`, it is found immediately in the innermost environment. For `y`, lookup moves one layer outward. For `x`, lookup continues to the module environment.

This is a **semantic model**; the runtime is not forced to allocate literally three environment objects in memory. Compilers can optimize with registers, stack slots, or closure cells as long as observable behavior matches the semantics.

### 2.2. When Multiple Variables Share a Name, Pick the Nearest Binding

~~~typescript
const value = "module";

function outer(): string {
  const value = "outer";

  function inner(): string {
    const value = "inner";
    return value;
  }

  return inner();
}

console.log(outer()); // "inner"
~~~

`inner` does not need to look outside because it already has a `value` binding in the nearest scope. This is called **shadowing**; it does not delete or mutate bindings with the same name in outer scopes.

## 3. Common Scope Kinds

Not every language draws scope boundaries identically. In modern JavaScript/TypeScript, familiar examples include:

| Scope | Characteristics | Example |
| --- | --- | --- |
| **Module** | Module-level declarations can be imported/exported per module contract | `const exchangeRate = ...` at top of module file |
| **Function** | Parameters and declarations inside a function have their own scope | `function f(x) { ... }` |
| **Block** | `let`, `const`, `class` are typically confined to `{ ... }` blocks | `if (...) { const x = 1; }` |
| **Nested lexical scope** | Inner functions or blocks can access names from enclosing scopes | Function `inner` uses `outer` variable |

Block scope example:

~~~typescript
const count = 5;

if (count > 0) {
  const message = "Data available";
  console.log(message); // valid
}

// console.log(message); // ReferenceError: out of scope
~~~

Function scope example:

~~~typescript
function sum(a: number, b: number): number {
  const result = a + b;
  return result;
}

// console.log(result); // no result binding here
~~~

**Global scope** and **module scope** are not necessarily the same. In JavaScript/TypeScript module environments, top-level file declarations **do not by default become properties** of `globalThis`. Module loading, import/export, and runtime scoping determine which names are visible where.

## 4. Shadowing and the Limits of "Reusing the Same Name"

Shadowing happens when a declaration in an inner scope uses the **same name** as a declaration in an outer scope.

~~~typescript
const threshold = 100;

function withinLimit(amount: number): boolean {
  const threshold = 50;
  return amount <= threshold;
}

console.log(withinLimit(70)); // false
console.log(threshold);       // 100
~~~

Inside `withinLimit`, `threshold` is **50**, not **100**. The outer variable still exists with value 100 and is untouched.

### 4.1. Shadowing Does Not Mean "Overwriting a Global Variable"

~~~typescript
let counter = 10;

function example(): number {
  let counter = 1;
  counter += 1;
  return counter;
}

console.log(example()); // 2
console.log(counter);   // 10
~~~

`counter` inside the function is a **different binding** from `counter` outside. Incrementing the inner binding does not update the outer variable.

### 4.2. Repeated Names Can Be Technically Valid Yet Hard to Read

~~~typescript
const order = { id: "A" };

function mapOrders(orders: readonly { id: string }[]) {
  return orders.map((order) => order.id);
}
~~~

The `order` in the callback and the `order` at module scope are two distinct bindings. This code can run fine, yet across longer scopes repeated names create confusion; prefer role-reflecting names like `selectedOrder` or `currentOrder`.

Design advice: **intentional shadowing in short scopes** is usually acceptable; unintentional shadowing across distant layers can hide bugs during refactoring.

## 5. How Does Lexical Scope Differ from Dynamic Scope?

The two models are separated by one question: **where do we start searching for non-local variables?**

| Lexical/static scope | Dynamic scope |
| --- | --- |
| Searches scopes **nested in source code where the function is defined** | Searches the **active runtime call chain** |
| Bindings can be predicted from source structure | Bindings can depend on which function calls at runtime |
| Standard lookup mechanism of JavaScript/TypeScript, Haskell, and many FP languages | Appears in certain systems with dynamic parameters, dynamic context variables, or similar mechanisms |

Example of JavaScript/TypeScript with lexical scope:

~~~typescript
const mode = "production";

function describeMode(): string {
  return mode;
}

function runLocally(): string {
  const mode = "development";
  return describeMode();
}

console.log(runLocally()); // "production"
~~~

In a **hypothetical language with pure dynamic scoping**, `describeMode` might see the `mode = "development"` binding from the `runLocally` call. However, that is **not** the name-lookup semantics of the JavaScript code above.

**Avoid confusion:** a function can *read dynamic values* such as a clock, environment variables, or passed-in data while **still having lexical scope**. Dynamic scope refers to the **rule determining a name's binding**, not whether data changes over time.

### 5.1. `this` Syntax Does Not Negate Lexical Scope

In JavaScript, `this` in a **regular function** is determined through function invocation / `this`-binding rules, separate from lexical name lookup:

~~~typescript
const first = {
  label: "A",
  readLabel() {
    return this.label;
  }
};

const second = { label: "B", readLabel: first.readLabel };

console.log(first.readLabel());  // "A"
console.log(second.readLabel()); // "B"
~~~

Here `this` depends on the receiver when calling the method. That **does not make ordinary variables like `label` or `taxRate` dynamically scoped**.

JavaScript arrow functions **have no own `this` binding** in the way regular functions do: they use `this` from the surrounding environment. This is a special rule for `this`, not a reason to assume a closure always "snapshots values" of all variables.

## 6. Closures: Functions Carrying the Needed Lexical Environment

A **closure** is the combination of a **function** and **links to the lexical environment it needs to resolve names outside its parameters and local body**.

Example:

~~~typescript
function makeAdder(increment: number) {
  return (value: number): number => value + increment;
}

const addThree = makeAdder(3);
const addTen = makeAdder(10);

console.log(addThree(7)); // 10
console.log(addTen(7));   // 17
~~~

When `makeAdder(3)` returns, that call has finished. Yet `addThree` can still locate the **`increment` binding from that call**. `addTen` was created from another call and thus has its own environment.

~~~text
makeAdder(3) -> closure A ----> increment of call A = 3

makeAdder(10)-> closure B ----> increment of call B = 10

addThree(7)  -> 7 + 3  = 10
addTen(7)    -> 7 + 10 = 17
~~~

Closures are an essential tool for creating **higher-order functions** and **functions specialized with part of their arguments** (*partial application*).

### 6.1. Closures Do Not Always Snapshot Values at Creation Time

Distinguish the **binding** from the **current value of the binding**:

~~~typescript
function makeCounter() {
  let count = 0;

  return {
    increment(): number {
      count += 1;
      return count;
    },
    read(): number {
      return count;
    }
  };
}

const counter = makeCounter();
console.log(counter.read());      // 0
console.log(counter.increment()); // 1
console.log(counter.increment()); // 2
console.log(counter.read());      // 2
~~~

Both methods access **the same `count` binding** from the `makeCounter` call. When `increment` reassigns `count`, `read` observes the new value. Closures **retain links to the environment**, not necessarily copying values into immutable snapshots.

This is a **stateful closure**, suitable for many practical tasks yet not an example of a pure function: `increment()` mutates state across calls.

### 6.2. `const` Does Not Make Nested Objects Immutable

~~~typescript
function makeReader() {
  const config = { rate: 5 };

  return {
    getRate: () => config.rate,
    updateRate: (next: number) => {
      config.rate = next;
    }
  };
}

const reader = makeReader();
console.log(reader.getRate()); // 5
reader.updateRate(8);
console.log(reader.getRate()); // 8
~~~

`const config` cannot be reassigned to another object, yet **`config.rate` can still be mutated**. If you want pure functions, restrict or eliminate shared mutation paths like this.

## 7. From Lexical Scope to Currying and Partial Application

A useful application of closures is building specialized functions:

~~~typescript
const multiply =
  (factor: number) =>
  (value: number): number =>
    factor * value;

const double = multiply(2);
const triple = multiply(3);

console.log(double(9)); // 18
console.log(triple(9)); // 27
~~~

`factor` is not a parameter of the inner function, yet it is found in the lexical environment where the inner function was created. Thus, the result of `multiply(2)` is a new function with `factor = 2`.

We can use it directly with `map`:

~~~typescript
const input = [1, 2, 3, 4] as const;

const doubled = input.map(multiply(2));
// [2, 4, 6, 8]
~~~

The dependency on the environment is **fixed via a parameter** instead of reading a mutable global variable. `multiply` and the resulting functions are **pure** for ordinary finite numeric inputs, provided there are no external effects; differences between closures are explained by the `factor` argument each received upon creation.

### 7.1. Function Composition and Free Names

~~~typescript
function compose<A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B
): (a: A) => C {
  return (a) => f(g(a));
}

const addOne = (n: number) => n + 1;
const square = (n: number) => n * n;
const squareAfterAdding = compose(square, addOne);

console.log(squareAfterAdding(3)); // 16
~~~

The arrow function returned from `compose` looks up `f` and `g` in the scope of the `compose` call. They are **free names relative to the inner arrow body**, yet already bound in the enclosing environment. Composition reasoning does not need to know where the function is called; it only needs `f`, `g`, `a`, and appropriate purity assumptions.

## 8. Lexical Scope in Haskell: `let`, `where`, and Lambdas

Haskell uses **lexical scope**, yet its syntax differs from JavaScript and is much more expression-oriented.

### 8.1. `let ... in`

~~~haskell
calculate :: Int
calculate =
  let base = 100
      tax  = 10
  in base + tax

-- calculate = 110
~~~

`base` and `tax` are bound inside the `let ... in` expression. They do not automatically become global names outside that expression.

Shadowing:

~~~haskell
example :: Int
example =
  let x = 10
      f y = x + y
  in let x = 99
     in f 1

-- example = 11, not 100
~~~

`f` is defined in a scope where `x = 10` is bound; a nested `let x = 99` **at the call site** does not alter the binding used in `f`'s body.

### 8.2. `where`

~~~haskell
finalPrice :: Int -> Int
finalPrice price = price + fee
  where
    fee = price `div` 10

finalPrice 200
-- 220
~~~

The `fee` binding in `where` serves its corresponding function equation. It can access the `price` parameter under Haskell's scoping rules.

### 8.3. Lambdas and Functions Returning Functions

~~~haskell
makeAdder :: Int -> (Int -> Int)
makeAdder increment =
  \value -> value + increment

addThree :: Int -> Int
addThree = makeAdder 3

addThree 7
-- 10
~~~

In the lambda `\value -> value + increment`, `value` is bound by the lambda; `increment` comes from the outer function's parameter. The semantics match the idea of JavaScript closures, though Haskell uses non-strict evaluation and immutable bindings by default.

**Note:** In Haskell, `let`/`where` allow recursive definitions by language semantics; when mutually dependent or self-referential without a stopping base case, evaluation may fail to terminate. Lexical scope tells which declaration a name binds to; **it does not guarantee the expression has a finite value**.

## 9. Free Variables and Bound Variables in Lambda Calculus

Scope has a formal counterpart in **lambda calculus**:

\[
M ::= x \mid (M\,N) \mid (\lambda x.M).
\]

A lambda `λx.M` **binds** appropriate occurrences of `x` in the body `M`. An occurrence not bound by any enclosing lambda is a **free variable**.

Examples:

~~~text
λx.x             -- x is bound
λx.x y           -- x is bound, y is free
λx.λy.x y        -- both x and y are bound
λx.λx.x          -- inner x is bound by inner λx
(λx.x) y         -- y is free in the whole expression
~~~

The set of free variables is defined by:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\,N) &= FV(M)\cup FV(N),\\
FV(\lambda x.M) &= FV(M)\setminus\{x\}.
\end{aligned}
\]

Example:

\[
FV(\lambda x.x\,y)=\{y\}.
\]

In real programs, a name that is **free inside a small function body** may be found in an **enclosing environment**; it is not necessarily undefined across the entire program.

### 9.1. Beta-Reduction Must Respect Lexical Binding

Reduction rule:

\[
(\lambda x.M)\,N \longrightarrow_\beta M[x:=N],
\]

with **capture-avoiding substitution**. If naive substitution lets a free variable in the argument get captured by a lambda in the body, the result is wrong.

~~~text
(λx.λy.x) y
  -- MUST NOT reduce to λy.y, because free y gets captured.

≡α (λx.λz.x) y
→β λz.y
~~~

**Alpha-conversion** renames the bound variable `y` to a fresh name `z` before substitution. Scope and name bindings must be preserved; swapping identical symbols without considering scope can change an expression's meaning.

### 9.2. Different Names Can Express the Same Meaning

~~~text
λx.x  ≡α  λy.y
~~~

Both expressions represent the identity function. Parameter names matter less than **binding structure**. This underpins how compilers rename local variables and how programmers safely refactor parameter names without capturing free variables.

## 10. Lexical Scope Differs from Lifetime and Call Stack

Three questions are frequently mixed up:

| Question | Concept |
| --- | --- |
| Which binding does the name `x` in code **refer to**? | **Scope / lexical name resolution** |
| **How long** must a value or environment survive? | **Lifetime / reachability / garbage collection** |
| Which function is currently running and where will it return? | **Call stack / execution context** |

Example of a closure outliving the call that created it:

~~~typescript
function createFormatter(prefix: string) {
  return (name: string): string => `${prefix}: ${name}`;
}

const formatError = createFormatter("ERROR");
console.log(formatError("Not found")); // "ERROR: Not found"
~~~

The `createFormatter` call has finished before `formatError` runs. Yet the closure can still use the `prefix` binding from its defining environment. Thus, you cannot equate **finishing a stack frame** with **all local data immediately vanishing**.

The runtime can retain the needed portion of the environment while the closure remains callable. When no reachable references to the closure and related data remain, the garbage collector can reclaim them per runtime policy; coders do not need to assume exact allocation locations.

### 10.1. Recursive Calls Create Parameter Environments Per Invocation

~~~typescript
function factorial(n: number): number {
  if (n <= 1) return 1;
  return n * factorial(n - 1);
}

console.log(factorial(4)); // 24
~~~

Each invocation has its own `n` parameter value, while the name `factorial` binds to the function declared in its defining scope. Calls do not search for `factorial` in the caller's scope.

**Recursion** can consume significant stack space and fail to halt without a base case. Lexical scope explains **name binding**, not stack depth or termination automatically.

## 11. JavaScript: `let`, `const`, `var`, Hoisting, and TDZ

Modern JavaScript's scoping mechanics have subtle error-prone details.

### 11.1. `let` and `const` Are Block-Scoped

~~~typescript
const threshold = 100;

if (threshold > 0) {
  let message = "Valid";
  const limit = threshold / 2;
  console.log(message, limit); // "Valid" 50
}

// message and limit are out of scope outside the block.
~~~

`let` allows **reassigning** the binding. `const` disallows reassigning the binding after initialization, yet as seen earlier, an object referenced by `const` can still be mutated.

### 11.2. `var` Is Typically Function-Scoped, Not Block-Scoped

~~~typescript
function exampleVar() {
  if (true) {
    var message = "seen";
  }
  return message;
}

console.log(exampleVar()); // "seen"
~~~

Here the `message` binding belongs to the **function** scope, not confined to the `if` block. That differs from `let` or `const`.

### 11.3. Temporal Dead Zone: Binding Exists Yet Is Uninitialized

~~~typescript
const value = "outer";

function demonstrate(): string {
  // return value; // ReferenceError if accessed before `let value` is initialized
  let value = "inner";
  return value;
}
~~~

Even before the line `let value = "inner"`, that declaration creates a **`value` binding in the function/block scope**. Accessing it before initialization throws **ReferenceError (TDZ)**; JavaScript **does not skip the inner binding to fetch `value = "outer"`**.

In TypeScript files, the type checker typically flags using a variable before declaration; the example above explains **JavaScript semantics**, not recommending deliberately accessing the TDZ.

With `var`, the binding is hoisted and typically initialized to `undefined` before the assignment statement:

~~~javascript
function exampleHoist() {
  console.log(value); // undefined
  var value = 10;
  return value;
}
~~~

**Hoisting is not an algorithm that "moves lines of code to the top."** It describes how bindings are established during scope initialization; behavior when accessing before initialization differs among `var`, `let`, `const`, and function declarations.

### 11.4. Closures in Loops: `var` vs. `let`

~~~javascript
const oldCallbacks = [];
for (var i = 0; i < 3; i++) {
  oldCallbacks.push(() => i);
}
console.log(oldCallbacks.map(fn => fn())); // [3, 3, 3]

const newCallbacks = [];
for (let j = 0; j < 3; j++) {
  newCallbacks.push(() => j);
}
console.log(newCallbacks.map(fn => fn())); // [0, 1, 2]
~~~

With `var i`, all closures share the **same binding** of `i`, updated to 3 after the loop. With `let j` in a standard `for` loop, JavaScript creates a **per-iteration** binding for these callbacks, so each function sees its own value.

Do not explain `let` closures as "always copying values": this outcome comes from **per-iteration binding creation semantics**, a specific rule of scope and environments.

## 12. Variable Lookup Differs from Object Property Lookup

These two expressions:

~~~typescript
const user = { name: "Lan" };
console.log(user.name);
~~~

perform **two distinct kinds of lookup**:

1. **`user`** is resolved by lexical scope rules to find a binding.
2. **`.name`** accesses a property on the object referenced by `user`, following JavaScript's property lookup rules.

If the object uses prototypes, property lookup can traverse the **prototype chain**. That is **not** the lexical scope chain.

~~~javascript
const parent = { role: "reader" };
const child = Object.create(parent);
child.name = "Lan";

console.log(child.name); // "Lan": own property
console.log(child.role); // "reader": looked up via prototype
~~~

In `child.role`, `child` is a variable name resolved in the lexical environment; `role` is a property looked up on the object. Separating the two prevents false reasoning when mixing object-oriented and functional JavaScript in the same codebase.

Features like legacy `with` in JavaScript or **direct `eval`** can complicate name resolution and optimization. Avoid using them as default models when learning lexical scope; in strict mode, `with` is disallowed.

## 13. Callbacks, Async Code, and "Stale" Values

Closures are helpful when passing callbacks to `map`, `filter`, `Promise`, or event handlers:

~~~typescript
function filterAbove(
  threshold: number,
  values: readonly number[]
): number[] {
  return values.filter((value) => value > threshold);
}

console.log(filterAbove(5, [3, 6, 9])); // [6, 9]
~~~

The callback inside `filter` uses `threshold` from the `filterAbove` call. It does not search for a `threshold` binding inside `filter`'s implementation or at the callback's invocation site.

### 13.1. Mutable Variables Can Make Callbacks Observe New Values

~~~typescript
let status = "idle";
const reportStatus = () => status;

status = "running";
console.log(reportStatus()); // "running"
~~~

`reportStatus` looks up the same `status` binding that existed at definition time. When the binding's value changes, the result upon calling changes too.

Here we must distinguish:

- **The binding** is determined by source code location.
- **The current value** of the binding can be changed by code allowed to assign to it.
- **When the callback runs** determines which state it observes, when state is mutable.

### 13.2. "Stale Closures" Are Usually a New-Environment Issue

~~~typescript
function makeMessage(count: number) {
  const message = `Count = ${count}`;
  return () => message;
}

const oldMessage = makeMessage(1);
const newMessage = makeMessage(2);

console.log(oldMessage()); // "Count = 1"
console.log(newMessage()); // "Count = 2"
~~~

Two closures are created in **two separate calls**, each with its own `message` binding/value. If an application retains a callback from an older call, it still references the old environment. In frameworks with render lifecycles or event handlers, this phenomenon is commonly called a **stale closure**, yet it is not a bug in lexical scoping.

Environment-dependent fixes include passing fresh data into functions, recreating callbacks at the right time, managing state through a controlled source, or using framework APIs to read updated values. Avoid fixing it by carelessly mutating global variables, which destroys input explicitness.

## 14. Lexical Scope Does Not Automatically Guarantee Pure Functions

A lexically scoped function can still have side effects:

~~~typescript
let totalCalls = 0;

function doubleAndCount(value: number): number {
  totalCalls += 1;
  return value * 2;
}

doubleAndCount(3); // returns 6, yet mutates totalCalls
~~~

The name `totalCalls` is resolved by lexical scope, yet the assignment inside is a **side effect** on state outside the function.

Conversely:

~~~typescript
function double(value: number): number {
  return value * 2;
}
~~~

`double` can be considered a pure function: same input yields same output, no external state mutated. Lexical scope supplies **name resolution rules**, while **purity** additionally requires deterministic results and no observable effects.

### 14.1. Closures with Immutable Configuration Aid Reasoning

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => factor * value;
}

const byTen = makeMultiplier(10);

console.log(byTen(2)); // 20
console.log(byTen(2)); // 20
~~~

`factor` is a parameter supplied once, never mutated, and participates only in pure arithmetic. Such a closure works cleanly with `map`, `reduce`, `compose`, or `fmap`.

**Note:** If `factor` were an object stored outside and mutable, using `const config` or `Readonly<T>` is not enough to make the computation pure over time. You must control **captured data** and actual mutation paths.

## 15. Turning Hidden Dependencies into Explicit Inputs

A common design smell:

~~~typescript
let currentRate = 10;

function addFee(amount: number): number {
  return amount + amount * currentRate / 100;
}
~~~

`addFee` depends on a mutable external binding. Tests must manage `currentRate` before each call; calling code cannot see this dependency in the signature.

Approach 1 — **pass the dependency directly**:

~~~typescript
function addFee(
  amount: number,
  ratePercent: number
): number {
  return amount + amount * ratePercent / 100;
}

console.log(addFee(200, 10)); // 220
~~~

Approach 2 — **create a specialized function with supplied configuration**:

~~~typescript
function createFeeCalculator(ratePercent: number) {
  return (amount: number): number =>
    amount + amount * ratePercent / 100;
}

const fee10 = createFeeCalculator(10);
console.log(fee10(200)); // 220
~~~

Both ensure the dependency is **supplied intentionally**. In approach 2, the closure still uses lexical scope, yet `ratePercent` is the parameter value passed when constructing the calculator.

**Choice:** pass directly when the dependency varies per call; build a factory when many calls share one configuration and grouping them under a new function clarifies the API.

### 15.1. With Clocks, Randomness, or I/O

~~~typescript
// Hidden dependency:
function isExpiredHidden(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

// Pure core:
function isExpired(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}
~~~

If the boundary layer calls `Date.now()` and passes the result to `isExpired`, the check becomes easy to test: identical `expiresAtMs` and `nowMs` always give the same result.

This mindset also applies to side effects modeled with `IO`, `Task`, or `Effect`: **resolving bindings via lexical scope** does not make accessing external resources pure. Data sources and effectful actions must be separated by contract.

## 16. Case Study: Quote Factory with a Fixed Lexical Environment

Suppose business logic needs to compute a total in the smallest currency unit, given a validated tax rate and a list of items. The goal is to build a **quote function** using the chosen configuration without reading a global tax-rate variable on every call.

~~~typescript
type PricingOptions = Readonly<{
  taxBasisPoints: number;
}>;

type OrderLine = Readonly<{
  quantity: number;
  unitPriceCents: bigint;
}>;

type Quote = Readonly<{
  subtotalCents: bigint;
  taxCents: bigint;
  totalCents: bigint;
}>;

// Precondition: taxBasisPoints is an integer in [0, 10000];
// each quantity is a positive safe integer and unitPriceCents >= 0n.
function createQuoteCalculator(options: PricingOptions) {
  // Capture the primitive value explicitly;
  // do not retain a reference to the external options object.
  const taxBasisPoints = options.taxBasisPoints;

  return (lines: readonly OrderLine[]): Quote => {
    const subtotalCents = lines.reduce(
      (sum, line) =>
        sum + line.unitPriceCents * BigInt(line.quantity),
      0n
    );

    // Half-up rounding model for non-negative amounts.
    const taxCents = (
      subtotalCents * BigInt(taxBasisPoints) + 5_000n
    ) / 10_000n;

    return {
      subtotalCents,
      taxCents,
      totalCents: subtotalCents + taxCents
    };
  };
}

const options = { taxBasisPoints: 1_000 }; // 10%
const quoteWith10Percent = createQuoteCalculator(options);

const lines: readonly OrderLine[] = [
  { quantity: 2, unitPriceCents: 5_000n },
  { quantity: 1, unitPriceCents: 3_000n }
];

console.log(quoteWith10Percent(lines));
// { subtotalCents: 13000n, taxCents: 1300n, totalCents: 14300n }

options.taxBasisPoints = 2_000;
console.log(quoteWith10Percent(lines));
// Still { subtotalCents: 13000n, taxCents: 1300n, totalCents: 14300n }
~~~

The result **does not change** because the returned function captures the **local binding `taxBasisPoints`** holding the primitive value read at creation time. It **does not** read `options.taxBasisPoints` on every call. To use a new tax rate, create a new calculator or pass the tax rate into each calculation.

In this example, configuration and order lines are assumed already **validated**. A real application should pass JSON/HTTP data through decode and validation steps before calling `createQuoteCalculator`, and handle result encoding or database writes at the boundary layer.

### 16.1. A Reference-Retaining Version Behaves Differently

~~~typescript
function createLiveCalculator(options: { rate: number }) {
  return (amount: number) => amount * options.rate;
}

const settings = { rate: 2 };
const live = createLiveCalculator(settings);

console.log(live(10)); // 20
settings.rate = 3;
console.log(live(10)); // 30
~~~

`live` still obeys lexical scope, yet its environment holds a **reference to the `options` object**, and that object is mutated. **Lexical scope answers "which name?"**, while **immutability/purity answers "can the value change and are there effects?"**

### 16.2. Testing Without Touching Globals

~~~typescript
const calculate = createQuoteCalculator({
  taxBasisPoints: 500
});

const simple: readonly OrderLine[] = [
  { quantity: 1, unitPriceCents: 10_000n }
];

console.log(calculate(simple));
// { subtotalCents: 10000n, taxCents: 500n, totalCents: 10500n }
~~~

No need to mutate global configuration, mock clocks, or restart a server. That is a practical benefit of **supplying the environment via parameters** and keeping computations pure.

## 17. Debugging Variable Lookup and Testing Behavior

When code has nested functions or callbacks, follow this procedure:

1. **Isolate the expression reading the variable**, e.g., `return rate * amount`.
2. **Find the nearest local binding** with that name in the function's scope.
3. **Walk enclosing source scopes**, not the runtime call stack.
4. **Check shadowing** and initialization rules (`let`/`const` TDZ, `var`).
5. **Identify when the closure was created** and the scope of **the call that created the closure**.
6. **Check whether the binding or related object was mutated** before the callback ran.
7. **Distinguish variable names from properties** (`config` vs. `config.rate`) and from `this`.
8. **Test both results and observable state** if the code involves mutation/effects.

Reasoning example:

~~~typescript
const x = 1;

function build(x: number) {
  const y = x * 2;

  return function calc(z: number) {
    const x = z + 1;
    return x + y;
  };
}

const f = build(3);
console.log(f(4)); // 11
~~~

Explanation:

- `build(3)` creates parameter binding `x = 3`, yielding `y = 6`.
- `calc(4)` creates parameter `z = 4` and a **new** binding `x = 5`.
- In `return x + y`, `x` is found in `calc`'s scope and equals 5; `y` is found in the enclosing environment of **the `build(3)` call**, and equals 6.
- Result is **11**; module variable `x = 1` is unused in the addition.

### 17.1. Testing Stability and Independence of Closures

~~~typescript
const plus1 = makeAdder(1);
const plus10 = makeAdder(10);

console.assert(plus1(5) === 6);
console.assert(plus10(5) === 15);
console.assert(plus1(5) === 6);
~~~

Calls in this example pass identical inputs to each closure and produce identical outputs. If a closure updates external variables, tests must also examine **state changes**. Never treat a few passing `console.assert` checks as proof an arbitrary function is pure under all conditions.

## 18. Practical Limits: Memory, Security, and Module Design

### 18.1. Holding Closures Too Long Can Retain Data Too Long

~~~typescript
function createHandler(largeData: readonly number[]) {
  const total = largeData.reduce((a, b) => a + b, 0);
  return () => total;
}
~~~

The returned function only needs `total` when called, so an optimizing compiler/runtime **may** avoid retaining all of `largeData`. However, never assume every runtime optimizes every closure the way you expect. If a callback retains a reference to a large object or a listener is never unregistered, related data can stay alive longer than necessary.

In systems with caches or events, you should:

- Avoid capturing an entire request, database client, or large array when only a small value is needed.
- Unregister callbacks/listeners when no longer needed.
- Use profiling to verify memory retention in the actual runtime.
- Never rely on closures as an automatic guarantee against memory leaks.

### 18.2. Closures Do Not Automatically Create Security Boundaries

~~~typescript
function createChecker(secret: string) {
  return (guess: string): boolean => guess === secret;
}
~~~

`secret` is not exported directly in the function signature, yet **hiding inside a closure is not an absolute security guarantee**. Code in the same environment can observe behavior, and putting secrets on the client or in untrusted code is the wrong security model. Security requires proper authorization, storing secrets on the appropriate side, access controls, and proper comparison/authentication algorithms.

### 18.3. Do Not Overuse Global Names

A module can import shared constants and pure functions. Yet if functions depend on **mutable module variables** everywhere, calls become hard to test and sensitive to execution order.

A balanced design:

- Use **explicit immutable constants** for truly shared values.
- Pass **per-request varying data** as parameters.
- Use closure factories to configure groups of functions sharing a value.
- Keep **I/O, randomness, clocks, and loggers** at boundaries or explicitly declared dependencies.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Wherever a function is called, it uses variables from there." | Lexical scope looks up by **definition scope**, not caller scope. |
| "If an inner binding is uninitialized, lookup falls back outside." | TDZ blocks accessing the inner binding; it does not fall back outward. |
| "Shadowing modified or deleted the outer variable." | Two declarations in different scopes are **two separate bindings**. |
| "Closures always copy all values at creation time." | Closures keep links to needed environments/bindings; `let` and object properties can change. |
| "`const obj` means `obj.value` cannot be mutated." | `const` forbids reassigning the binding; the object can still be mutated. |
| "Lexical scope makes a function automatically pure." | A function can still mutate outer variables, perform I/O, or read the clock. |
| "Once a local function finishes its scope, the closure is inaccessible." | A closure can retain its needed environment after the creating function returns. |
| "Scope chain is the same as prototype chain." | One resolves lexical names; the other looks up object properties. |
| "`this` in all functions has lexical binding like normal variables." | Regular function `this` has its own rules; arrow functions inherit `this` from the enclosing environment. |
| "`var` inside `if` is block-scoped." | `var` is function-scoped in normal examples. |
| "Higher-order functions calling a callback make the callback use the caller's variables." | Callbacks still use the lexical environment where they were created. |
| "Binding scope and stack lifetime are the same thing." | Closures can keep environments alive even after the creating stack frame has exited. |
| "`return f` from an outer function always causes a memory leak." | Data is retained while reachable; only holding too much or failing to release references becomes an issue. |

## 20. Practice Exercises with Solutions

### Exercise 1 — Where Does a Function Look Up Its Name?

~~~typescript
const value = 10;

function read(): number {
  return value;
}

function caller(): number {
  const value = 100;
  return read();
}

console.log(caller());
~~~

**Answer:** `10`. `read` is defined in the scope where `value` is 10; `value = 100` in `caller` does not alter the binding `read` looks up.

### Exercise 2 — Multi-Layer Shadowing

~~~typescript
const x = 1;

function outer(x: number) {
  return (y: number) => {
    const x = y * 2;
    return x + y;
  };
}

console.log(outer(10)(3));
~~~

**Answer:** `9`. Inside the arrow function, local `x` equals `3 * 2 = 6` and `y = 3`; the bindings `x = 10` in `outer` and `x = 1` at module scope are both shadowed in the addition expression.

### Exercise 3 — Closures with Separate Values

~~~typescript
function makePower(exponent: number) {
  return (base: number) => base ** exponent;
}

const squared = makePower(2);
const cubed = makePower(3);

console.log(squared(3), cubed(3));
~~~

**Answer:** `9 27`. Two closures are created in two separate calls, each accessing the `exponent` binding from the call that created it.

### Exercise 4 — Closure with Mutable `let`

~~~typescript
function makeReaders() {
  let x = 0;
  return {
    read: () => x,
    increase: () => { x += 1; }
  };
}

const state = makeReaders();
console.log(state.read());
state.increase();
console.log(state.read());
~~~

**Answer:** `0`, then `1`. Both closures access the same binding `x`; `increase` mutates that binding. `read` does not return a snapshot from creation time.

### Exercise 5 — `var` and `let` in Loops

Why can callbacks capturing `var i` after a `for` loop all return 3, whereas callbacks capturing `let j` return 0, 1, 2 in turn?

**Suggested Solution:** `var i` has a single function-scoped binding updated across iterations. With `for (let j = ...)`, JavaScript creates a separate binding per iteration, so each closure references a different environment.

### Exercise 6 — TDZ Does Not Fall Back to Outer Variable

~~~javascript
const title = "outside";

function printTitle() {
  console.log(title);
  let title = "inside";
}
~~~

**Answer:** Calling `printTitle()` throws **ReferenceError** due to accessing the inner lexical binding `title` **before initialization**. Even though `title = "outside"` exists outside, name resolution does not skip the inner binding.

### Exercise 7 — Haskell and Definition Scope

~~~haskell
result =
  let x = 4
      f y = x * y
  in let x = 100
     in f 3
~~~

**Answer:** `12`. `f` uses `x = 4` from its definition scope. `x = 100` is declared in an inner scope where `f 3` is called and does not alter `f`'s binding.

### Exercise 8 — Distinguishing `map` and Hidden Mutation

~~~typescript
let offset = 1;
const addOffset = (x: number) => x + offset;
const values = [1, 2];

const a = values.map(addOffset);
offset = 10;
const b = values.map(addOffset);
~~~

**Answer:** `a = [2,3]`, `b = [11,12]`. The callback uses an outer mutable `offset` binding. `Array.map` itself does not cause impurity; **the mutable dependency used by the closure** causes results to differ between the two calls.

For a stable transformation, you can use:

~~~typescript
const addWith = (offset: number) =>
  (x: number) => x + offset;

const stable = values.map(addWith(1)); // [2,3]
~~~

### Exercise 9 — Separating Pure Function from Clock

A function `checkExpiry(expiresAt)` calls `Date.now()` internally. Rewrite it so test outcomes are predictable.

**Solution:**

~~~typescript
const isExpired = (expiresAtMs: number, nowMs: number) =>
  nowMs >= expiresAtMs;

console.log(isExpired(1_000, 999));   // false
console.log(isExpired(1_000, 1_000)); // true
~~~

The boundary layer can call `Date.now()` and pass the timestamp into `isExpired`. Thus, the changing environment is moved into an **explicit argument**.

### Exercise 10 — Distinguishing Binding and Property

~~~typescript
const settings = { rate: 2 };
const calculate = (x: number) => x * settings.rate;

settings.rate = 4;
console.log(calculate(3));
~~~

**Answer:** `12`. The name `settings` still points to the old lexical binding; however, the object that binding references had its `rate` property mutated from 2 to 4.

If the calculator should use a fixed value from creation time, read `rate` into a **parameter or primitive binding** in a factory:

~~~typescript
const makeCalculator = (rate: number) =>
  (x: number) => x * rate;

const fixed = makeCalculator(settings.rate);
console.log(fixed(3)); // 12 with rate passed as 4
~~~

## 21. Checklist When Reasoning About a Variable Name

Before concluding which value a function will use, check:

1. **Where is the name declared?** Identify the declaration and binding, not just the call site.
2. **Is there a binding with the same name in a closer scope?** If so, it shadows the outer binding.
3. **How are scopes nested in source code?** Follow the lexical parent, not the call stack.
4. **Has the binding been initialized?** Check TDZ and language-specific differences among `let`/`const`/`var`.
5. **Is the function a returned or passed closure?** Identify which invocation created its environment.
6. **Can the binding be reassigned?** Check `let`, module state, or mutable objects.
7. **Is the access a variable name, object property, or `this`?** They follow different rules.
8. **Does callback timing vary?** Could the environment or related object have changed before the callback ran?
9. **Can dependencies become explicit parameters?** Especially clocks, mutable config, randomness, and I/O.
10. **Does the design support testing purity and behavior?** Do identical inputs/conditions yield expected results and state?

**Lexical scope** explains a simple yet profound truth: **variable names are looked up according to the structure where code is written**, not chasing where functions are called. From that rule, we understand shadowing, closures, currying, function composition, and how callbacks retain environments over time. At the same time, remember **scope does not equal immutability or purity**: a closure can use the exact lexical binding yet observe changing values. Effective FP design means **controlling captured dependencies**, turning mutable environment into explicit inputs, and isolating effects at appropriate boundaries.
