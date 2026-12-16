# The Problem of Mutable State and Hard-to-Observe Dependencies

In Functional Programming, an important starting point is learning to view programs as data transformations that can be reasoned about. The biggest obstacle to this way of reasoning usually lies not in syntax, but in **mutable state** and **factors that govern the result without appearing in the function call** (hidden dependencies). These two issues make reading code, testing, and finding the root cause of bugs difficult even when each individual function is very short.

This lesson belongs to the **Mental Model** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content focuses on identifying the problem before applying tools such as pure functions, immutable data, higher-order functions, or function composition. It also forms the foundation for understanding why functional programming cares about side effects and the boundary between computation and external interaction.

## Learning Objectives

After this lesson, you can:

1. Distinguish between **mutable state**, **side effects**, and **hard-to-observe dependencies**, and explain how they relate to one another.
2. Analyze why the same function call can produce different results depending on timing, execution order, or other actors.
3. Recognize bugs caused by shared references, global variable dependencies, time dependencies, and interleaved state updates in asynchronous processing.
4. Turn a hard-to-reason-about operation into a computation that takes explicit inputs, returns a result or new state, and places I/O at an appropriate boundary.
5. Evaluate when an immutable approach helps and when mechanisms for state management, transactions, or synchronization are still necessary.

## 1. Why Are Visible Inputs Not Enough to Explain the Result?

Consider the familiar question: "What does this function return?". For a pure computation, we can answer by inspecting its parameters and function body. But in a program with mutable state, actual behavior can depend on:

- Values of variables modified during previous runs.
- An object referenced simultaneously by multiple parts of the program.
- Configuration, environment variables, caches, or singletons that can change.
- Current time, random numbers, or data from an API/database.
- The order of asynchronous operations or requests running concurrently.

We can picture an actual computation as:

**Result at time t = f(explicit inputs, state at t, environment at t).**

If the function signature only shows "explicit inputs", the reader lacks the remaining factors needed to explain the result. They must then trace program history: who modified what, when they modified it, and which operation ran first. This coupling to history and call order is often called **temporal coupling**.

For example, an action to "calculate order total" might seem to need only a list of products. If the function also reads a tax rate from a global variable and silently mutates prices in the cart, the total can no longer be explained solely by the list passed in.

## 2. Mutable State Makes Reasoning Depend on History

**State** is information maintained across multiple execution steps: inventory counts, shopping carts, login sessions, counters, UI state. **Mutable state** means that the value can be modified after it is created. Storing state itself is necessary in many systems; difficulty arises when where changes are made and where they are read become unclear.

### 2.1. Example: Applying a Discount Directly to Input Data

The following TypeScript snippet looks simple:

~~~ts
type LineItem = {
  sku: string;
  unitPrice: number;
  quantity: number;
};

function discountInPlace(items: LineItem[], rate: number): void {
  for (const item of items) {
    item.unitPrice = item.unitPrice * (1 - rate);
  }
}

const cart: LineItem[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];

const cartOnAnotherScreen = cart;

discountInPlace(cart, 0.1);
console.log(cart[0].unitPrice);                // 90_000

discountInPlace(cart, 0.1);
console.log(cart[0].unitPrice);                // 81_000
console.log(cartOnAnotherScreen[0].unitPrice); // 81_000
~~~

There are three problems:

1. **Parameters are mutated:** the function name suggests applying a discount, yet the operation simultaneously modifies data owned by the caller. Every piece of code using the same object sees the new price.
2. **Call order determines the result:** applying a 10% discount twice yields 81,000, instead of two independent calculations based on the original price of 100,000. If the operation is called repeatedly due to a re-render or retry, the result changes.
3. **An apparent copy is not a data copy:** assigning to the variable `cartOnAnotherScreen` only copies the **reference** to the same array; the elements inside are not cloned.

In JavaScript/TypeScript, declaring a variable with `const` prevents reassigning that variable, **it does not make the referenced object immutable**. Similarly, copying an array with the spread operator only creates a new outer array; nested objects inside can still share references.

### 2.2. Why Is Aliasing Hard to Detect?

**Aliasing** occurs when multiple names or paths point to the same mutable data region. Bugs often surface far away from where the data was modified: one screen only reads product prices, yet the price has already been mutated by discount logic on another screen.

~~~mermaid
flowchart LR
    A["cart"] --> C["Same LineItem array"]
    B["cartOnAnotherScreen"] --> C
    D["discountInPlace"] -->|mutates unitPrice| C
    C --> E["Both places read the same new price"]
~~~

When reading a property access statement, you cannot conclude its value from that code alone: you have to find **every** place that might write to the shared object. The more write sites there are, the larger the scope you must inspect when debugging.

### 2.3. Distinguishing Value Mutation from Creating New Values

The following snippet computes the discounted total without mutating the original prices:

~~~ts
type ReadonlyItem = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
}>;

function discountedTotal(
  items: readonly ReadonlyItem[],
  rate: number,
): number {
  return items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity * (1 - rate),
    0,
  );
}

const original: readonly ReadonlyItem[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];

console.log(discountedTotal(original, 0.1)); // 90_000
console.log(discountedTotal(original, 0.1)); // 90_000
console.log(original[0].unitPrice);          // 100_000
~~~

Here the result is **computed from the data**, rather than overwriting the data with the result. The `readonly` modifier in TypeScript helps the compiler catch certain invalid writes; it **does not freeze objects at runtime**. True immutability also requires conventions for data ownership, API design, and sometimes immutable data structures.

## 3. Hard-to-Observe Dependencies: What Does a Function Use Without Declaring?

A **dependency** is any piece of data or service required for an operation to execute. Dependencies can be healthy when expressed explicitly via parameters or an API contract. They become hard to observe when they sit outside the function signature and the caller cannot see how they affect the result.

### 3.1. Reading Global Variables

~~~ts
let taxRate = 0.1;

function totalWithTax(subtotal: number): number {
  return subtotal * (1 + taxRate);
}

console.log(totalWithTax(100)); // 110
taxRate = 0.08;
console.log(totalWithTax(100)); // 108
~~~

The exact same call `totalWithTax(100)` yields two different results. What changed is **taxRate** outside the parameters. To reproduce a billing bug, we must know what value the tax rate had at the exact moment the function ran.

If we turn the tax rate into an input:

~~~ts
function totalWithTax(subtotal: number, taxRate: number): number {
  return subtotal * (1 + taxRate);
}

totalWithTax(100, 0.1);  // 110
totalWithTax(100, 0.08); // 108
~~~

then the cause of the difference is present right in the call itself. Modifying the tax rate elsewhere cannot silently change the result of a call that already has all its parameters.

*The tax rate here is only a hypothetical number for illustration, not an actual tax rule.*

### 3.2. Dependencies on Clocks, Randomness, I/O, and Closures

Common signs include:

| Sign in the Function | Hidden Dependency | Consequence for Reasoning |
| --- | --- | --- |
| Reading a global variable or mutable configuration | Values modified elsewhere | Same arguments can produce different results |
| Reading current time | System clock and time zone | Results vary with time, hard to reproduce |
| Generating random numbers | RNG / system entropy state | Hard to repeat an exact failure case |
| Reading a database or calling an API | External data, network errors, latency | Results also depend on environment and I/O order |
| Reading a variable captured in a closure | History of previous calls | Behavior is governed by hidden private state |

Example of a closure with hidden state:

~~~ts
function makeCounter() {
  let count = 0;

  return function next(): number {
    count += 1;
    return count;
  };
}

const next = makeCounter();
next(); // 1
next(); // 2, even though the call still passes no arguments
~~~

Closures are not inherently bad; they are a useful language feature. However, when a closure **reads and writes a variable that persists across multiple calls**, subsequent calls depend on prior history. Data has been "hidden" inside the function, so we need to understand the lifecycle of that function object to inspect it.

### 3.3. Mutable State, Hidden Dependencies, and Side Effects Are Not Synonyms

These three concepts are related but need to be kept separate:

- **Mutable state:** a stored value that can change over time.
- **Hidden dependency:** a factor on which the result/behavior depends that the caller cannot clearly see in the function's contract; it may be a mutable value, time, or an external service.
- **Side effect:** an action with an observable impact outside the return value, such as writing a file, sending a network request, mutating an external object, updating a database, or writing logs.

A function can **read** a global variable without writing anything: it still depends on external state and may not be pure. A function can **write a log** while always returning the same result: repeated return values do not erase the side effect. Conversely, a pure function neither mutates external data nor fails to produce the same output for the same inputs.

## 4. Why Do These Two Problems Increase Development Cost?

**Hard to reason locally.** When reading a function in isolation, you lack sufficient information about actual state and data sources. Maintainers must reconstruct the dependency graph and execution sequence; a bug in function A can originate from an action performed by B earlier.

**Hard to test in isolation.** Tests need to set up and tear down global variables, databases, or time; tests can interfere with one another. A test might pass when run alone yet fail when run as part of the full suite due to leftover state.

**Hard to reproduce and log incidents.** Knowing "the customer submitted cart X" is not enough if pricing also depends on runtime policies, inventory data, timestamps, config versions, and prior actions.

**Caching is error-prone.** If the result actually depends on both the parameters and a global tax rate, a cache keyed only by parameters will return stale results after the tax rate changes. To cache correctly, you must know and represent every fact affecting the result, or have an appropriate invalidation mechanism.

**Asynchrony can cause order-dependent bugs.** Consider a simplified example:

~~~ts
let available = 1;

async function reserve(itemId: string): Promise<boolean> {
  if (available < 1) return false;
  await saveReservation(itemId); // I/O: yields control to other tasks
  available -= 1;
  return true;
}
~~~

If two `reserve` calls start close together, both can see `available = 1` **before** the asynchronous save completes. Both then succeed, and `available` becomes `-1`. This is a bug caused by interleaved "check-then-update" steps. In real systems, atomic operations, transactions, or proper synchronization are required where state is stored. **Writing a pure computation function does not by itself solve race conditions on shared data updates.**

## 5. The Functional Programming Perspective: Making Data and Effects Explicit

Functional programming encourages turning computation into **pure functions**: return values are determined by inputs, producing no observable side effects. When an expression can be replaced by its value without changing program behavior, we have **referential transparency**. As a result, functions become easier to test, compose, and reason about independently.

We can make three shifts:

1. **Turn dependencies into explicit inputs:** pass pricing policies, time zones, or preloaded data into the computation instead of letting the computation fetch them on its own.
2. **Return new state instead of mutating received state:** data transformation functions produce new values and preserve old data for comparison when needed.
3. **Push I/O to the boundary:** an orchestration layer loads data, calls the pure computation, and then saves the result or sends notifications.

### 5.1. Complete Example: Computing a Quote from Data and Policy

Suppose an application needs to calculate an order total based on a hypothetical discount rate and tax rate. We define the computation's contract:

~~~ts
type Item = Readonly<{
  sku: string;
  unitPrice: number; // Smallest currency unit in the example
  quantity: number;
}>;

type PricingPolicy = Readonly<{
  discountRate: number;
  taxRate: number;
}>;

type Quote = Readonly<{
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
}>;

function quote(
  items: readonly Item[],
  policy: PricingPolicy,
): Quote {
  const subtotal = items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0,
  );
  const discount = Math.round(subtotal * policy.discountRate);
  const taxableAmount = subtotal - discount;
  const tax = Math.round(taxableAmount * policy.taxRate);

  return {
    subtotal,
    discount,
    tax,
    total: taxableAmount + tax,
  };
}

const items: readonly Item[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];
const policy: PricingPolicy = {
  discountRate: 0.1,
  taxRate: 0.08,
};

console.log(quote(items, policy));
// { subtotal: 100000, discount: 10000, tax: 7200, total: 97200 }
~~~

**What can be verified directly:**

- The `quote` function does not read the clock, global variables, or network data; nor does it mutate `items` or `policy`.
- The same `items` and `policy` always yield the same four output fields.
- To know why the total is 97,200, we only need the line item data, the policy, and the calculation rules right inside the function.
- Applying `quote` again does not discount the original price a second time: discounting is a **computation on inputs**, not an operation that "repeatedly deducts from the cart".

If we need to change a quantity, we can create a new version of the cart:

~~~ts
function changeQuantity(
  items: readonly Item[],
  sku: string,
  quantity: number,
): Item[] {
  return items.map(item =>
    item.sku === sku ? { ...item, quantity } : item
  );
}

const updated = changeQuantity(items, "BOOK", 2);
console.log(items[0].quantity);   // 1
console.log(updated[0].quantity); // 2
~~~

The function creates a new array, creates a new object only for the modified element, and can reuse references to the remaining elements. This is a simple example of **structural sharing**; immutability does not mean always copying the entire data tree. However, if elements still contain mutable nested objects, immutability rules must be designed for those levels as well.

### 5.2. Keeping Side Effects in the Orchestration Layer

Place I/O around the `quote` function:

~~~ts
type SavedPolicy = PricingPolicy & Readonly<{ version: string }>;

type CheckoutDeps = Readonly<{
  loadItems: (orderId: string) => Promise<readonly Item[]>;
  loadPolicy: () => Promise<SavedPolicy>;
  saveInvoice: (record: {
    orderId: string;
    policyVersion: string;
    total: number;
  }) => Promise<void>;
}>;

async function createInvoice(
  orderId: string,
  deps: CheckoutDeps,
): Promise<Quote> {
  const items = await deps.loadItems(orderId);
  const policy = await deps.loadPolicy();
  const result = quote(items, policy);

  await deps.saveInvoice({
    orderId,
    policyVersion: policy.version,
    total: result.total,
  });

  return result;
}
~~~

Here `createInvoice` **is not pure**: it performs I/O and its result can be affected by external data. However, the I/O dependencies are declared in `deps`, while the `quote` computation can be tested independently with plain data. This pattern is often called **functional core, imperative shell**: a pure computational core wrapped by a boundary layer that orchestrates side effects.

Passing `deps` in facilitates testing with stubs/mocks; **it does not turn an I/O call into a pure function**. To ensure invoices use consistent data and policies, a real system still needs rules for snapshots, policy versioning, input validation, monetary rounding, transactions when saving, and handling network errors. The example above only illustrates how to organize dependencies; it is not a complete tax specification or payment workflow.

## 6. Asking the Right Questions When Reading Stateful Code

When encountering a hard-to-understand function, check it against the following table:

| Question | If the Answer Is "Yes" | Direction for Improvement |
| --- | --- | --- |
| Does the function mutate parameters or shared objects? | Results depend on previous calls and anyone holding references | Create new values; restrict write access |
| Does the function read values not revealed by its signature? | The call does not contain enough facts to reproduce | Pass as inputs or declare dependencies |
| Does the function read time, randomness, dynamic config, or DB? | Results depend on environment/timing | Read at the boundary and pass fetched values into computation |
| Does the function both read and update state across `await`? | Two tasks can interleave and break system invariants | Use atomic updates/transactions/appropriate synchronization |
| Does the function send data externally or emit logs? | Behavior goes beyond the return value | Make side effects explicit; test with mocks/stubs where appropriate |

A practical rule of thumb: for each expression **y = f(x)**, ask yourself "if I call `f` again with the exact same `x`, in the same program, will `y` always be the same and will anything else be changed?". If you cannot be certain, identify the **hidden facts** or **side effects** that broke that ability to reason.

### When Should Not Every Mutation Be Forbidden?

Real-world programming always involves state: inventory must decrease, data must be saved, UIs must respond, events must be recorded. The key is not to eliminate every mutation, but to **make where mutation happens clear, narrow, and controllable**. A local variable mutated inside a function without being observable from outside is sometimes an easy-to-understand and efficient implementation. For very large arrays or high-throughput data streams, frequent copying also carries time and memory costs.

Evaluate based on data ownership boundaries: who is allowed to write, who is allowed to read, when is old state needed, and what does the system guarantee when multiple tasks run? Immutability eliminates a whole class of bugs from shared mutation; it does not by itself replace business rules, concurrency control, or transaction mechanisms.

## 7. Self-Check Exercises

**Exercise 1 — Predict and explain.** With `discountInPlace` in section 2, why does calling it twice with a 10% rate not yield 90,000 the second time? If another screen also uses the `cart` array, what price does it see and why?

**Exercise 2 — Find hidden dependencies.** Given the function:

~~~ts
let currencyRate = 25_000;
function toVnd(usd: number) {
  return usd * currencyRate;
}
~~~

Identify the explicit input, the hidden input, and rewrite the function so that an exchange-rate calculation can be reproduced independently:

~~~ts
function toVnd(usd: number, rate: number) {
  return usd * rate;
}
~~~

**Exercise 3 — Identify boundaries.** An order-placement workflow needs to load the cart, calculate the total, check inventory, save the invoice, and send an email. Identify which operations can be pure computations and which must create/read external effects. Explain why a pure total calculation does not prevent two requests from ordering the last item at the same time.

**Exercise 4 — Find a reproducible bug.** A unit test for `totalWithTax` passes when run alone, yet fails when run after a test that modifies `taxRate`. Describe the cause and two ways to fix it: passing the policy into the calculation function, or isolating and restoring shared state in tests that still depend on it.

## Key Takeaways

- **Mutable state** makes current values potentially depend on prior operations; when multiple places hold references, the impact of writes becomes even harder to track.
- **Hidden dependencies** cause a function signature not to reflect all factors determining its result; identical arguments do not necessarily produce identical results.
- **Pure functions** turn computations into clear relationships between inputs and outputs. Immutable data keeps old values stable for comparison, testing, and composition.
- **Side effects** are still necessary for programs to interact with the outside world. Placing them at clear boundaries improves control and testability; transactions and synchronization are still needed when updating shared state.

Mastering these two foundational issues will help you understand why functional programming prioritizes purity, immutability, and composition: they reduce the number of invisible factors you have to keep in mind when reasoning about a piece of code.
