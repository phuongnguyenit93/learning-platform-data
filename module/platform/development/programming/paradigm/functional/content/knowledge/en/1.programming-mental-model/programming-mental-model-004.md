# Glossary Map: Pure Functions, Immutability, Higher-Order Functions, and Composition

In functional programming (FP), a program is viewed as transformations from **input values into output values**. The four most frequently encountered terms are **pure function**, **immutability**, **higher-order function**, and **function composition**. They solve different problems yet support one another when designing programs that are easy to reason about, test, and change.

This lesson belongs to the **Mental Model** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand these concepts at the language-model level, recognize side effects, and know when to apply the functional style; the TypeScript examples are merely vehicles for illustration and do not require any specific framework.

## 1. Overview Map

| Concept | Core Question | Role | Common Signs |
| --- | --- | --- | --- |
| **Pure function** | Can calling this function alter the outside world or depend on hidden state? | Keeps computations predictable from inputs | Function only takes parameters, computes, and returns a result; does not mutate shared data |
| **Immutability** | After creating a value, do we mutate that value itself? | Reduces risk of unintended state changes | Creates a copy/new value instead of modifying an existing object |
| **Higher-order function** (HOF) | Does the function take a function or return another function? | Turns behavior into values that can be passed and reused | `map`, `filter`, `reduce`, predicate factory functions |
| **Composition** | Can we connect the output of this step to the input of the next step? | Builds larger processing from small transformations | `f(g(x))`, `compose(f, g)`, pipelines |

```mermaid
flowchart LR
    I[Input values] --> P[Pure function: compute]
    M[Immutable data: avoid mutating shared values] -. supports reasoning .-> P
    P --> H[Higher-order function: reuse transformation patterns]
    H --> C[Composition: combine steps]
    C --> O[Output values]
    E[Side effects: I/O, time, external state] -. handled at boundary .-> O
```

**Distinguish from the start:** these are four properties/techniques, not four names for the same thing. A function can be a higher-order function without being pure; a pure function can use ordinary operations without needing `map`; immutable data helps preserve purity, but it is not the sole condition for a function to be considered pure.

## 2. Pure Functions

A pure function has two essential characteristics:

1. **The result depends solely on the provided inputs**, within the same semantic context; identical inputs yield identical results.
2. **Causes no observable side effects outside the function**: does not modify global variables, shared objects, files, databases, UI, or send network requests while computing.

Because of this, a function call can be reasoned about like a value. This is the idea of **referential transparency**: if `double(4)` always yields `8` and does nothing else, we can replace that call with `8` without changing the meaning of the computation.

```ts
// Pure: inputs determine the entire result.
const double = (value: number): number => value * 2;

double(4); // 8
double(4); // still 8, does not modify external state
```

Compare this with a function relying on hidden state:

```ts
let taxRate = 0.1;

// Impure: result depends on external taxRate.
const calculateTotal = (price: number): number =>
  price * (1 + taxRate);

calculateTotal(100); // 110
taxRate = 0.2;
calculateTotal(100); // 120, even though the argument is still 100

// Pure version: all factors affecting the result become inputs.
const calculateTotalPure = (
  price: number,
  rate: number
): number => price * (1 + rate);

calculateTotalPure(100, 0.2); // 120
```

Common side effects include `console.log`, `Date.now()`, `Math.random()`, reading/writing files, network queries, and updating variables or objects observable elsewhere. They are not necessarily bad: real applications must communicate with the outside world. The design issue is **making clear where side effects take place**, so the inner computation remains easy to control.

A pure function can still use local variables, loops, or create and mutate a temporary structure **scoped strictly to the function call**, as long as that mutation does not leak out as a side effect and the result remains determined by the inputs. Hence, "pure function" speaks about **observable behavior**, not simply banning all assignment statements.

**Direct benefits:** easy to write input–output pair tests, easy to reuse, low sensitivity to call order, and convenient when separating computation from I/O operations. Purity does not automatically guarantee a faster program or the absence of logic bugs.

## 3. Immutability

**Immutability** means that when we want to represent a different state, we create a **new value** instead of mutating an existing one. This is especially useful when multiple parts of a program hold references to the same data structure.

```ts
const scores = [7, 8];

// Mutates the existing array; other places referencing scores will see the change.
scores.push(9);

// Immutable style: creates another array.
const originalScores: readonly number[] = [7, 8];
const nextScores = [...originalScores, 9];

// originalScores: [7, 8]
// nextScores:     [7, 8, 9]
```

Distinguish **variable reassignment** from **object mutation**. In JavaScript/TypeScript, `const` prevents reassigning the variable name, but **does not make the object or array immutable**:

```ts
const account = { name: "An" };
account.name = "Binh"; // Valid in JavaScript even though account is const.
```

TypeScript's `readonly` helps prevent certain modifications during type checking; it **does not freeze data at runtime**. `Object.freeze` acts at runtime, but only freezes **one level** unless nested objects are also handled. Likewise, spread syntax (`...`) performs only a *shallow copy*.

Example of safely updating a nested property:

```ts
type Settings = Readonly<{
  userId: string;
  preferences: Readonly<{
    theme: "light" | "dark";
    language: string;
  }>;
}>;

const changeTheme = (
  settings: Settings,
  theme: "light" | "dark"
): Settings => ({
  ...settings,
  preferences: {
    ...settings.preferences,
    theme
  }
});

const before: Settings = {
  userId: "u-1",
  preferences: { theme: "light", language: "vi" }
};

const after = changeTheme(before, "dark");
// before.preferences.theme === "light"
// after.preferences.theme  === "dark"
```

Here, `before` keeps its old value and `after` holds the new value; the `preferences` portion is copied explicitly. If we only copied the outer object and later mutated the nested object inside, both structures could still point to the same value and cause unintended mutations.

**Relationship to pure functions:** immutable data makes writing pure functions easier, because functions do not mutate inputs used by other parts of the program. However, `Object.freeze` does not turn a function calling an API into a pure function; conversely, a function can be pure even while using a mutable temporary structure that is never shared externally.

**Trade-offs:** copying large data can cost time and memory. When frequent updates are needed, you can use data structures that share unchanged parts (*structural sharing*), contain mutations within a local scope, or choose a strategy matching performance requirements.

## 4. Higher-Order Functions

In FP, **functions are also values**: we can store them in variables, pass them as parameters, or return them from another function. Any function that **takes a function as an argument or returns a function** is a higher-order function.

```ts
const atLeast = (minimum: number) =>
  (value: number): boolean => value >= minimum;

const numbers = [3, 12, 7, 20];
const largeNumbers = numbers.filter(atLeast(10));

// largeNumbers: [12, 20]
```

This example has two layers of higher-order functions:

- `atLeast` **returns a function** that checks a threshold; the returned function captures the `minimum` value via a *closure*.
- `filter` **takes a predicate function** and calls it for each element to build the result array.

Three common higher-order functions on arrays:

| Function | Purpose | Input → Output Example |
| --- | --- | --- |
| `map(transform)` | Transform each element, preserving element count | `[1, 2]` → `[2, 4]` with `x => x * 2` |
| `filter(predicate)` | Keep elements satisfying a condition | `[1, 2, 3]` → `[2, 3]` with `x => x > 1` |
| `reduce(reducer, initial)` | Combine elements into an accumulated result | `[1, 2, 3]` → `6` with addition, initial `0` |

```ts
const data = [1, 2, 3, 4];
const squares = data.map(n => n * n);              // [1, 4, 9, 16]
const even = data.filter(n => n % 2 === 0);        // [2, 4]
const total = data.reduce((sum, n) => sum + n, 0); // 10
```

`map`, `filter`, and `reduce` are only **tools for abstracting loops**. They do not automatically turn callbacks into pure functions. For instance, `data.map(n => { console.log(n); return n * 2; })` still performs a side effect. A closure can also read a mutable external variable, making the result depend on hidden state; for easier reasoning, prefer values fixed via parameters.

Higher-order functions help separate **traversal mechanics** from **business rules**: swap the filtering condition or transformation without rewriting the loop at every call site.

## 5. Function Composition

**Composition** is creating a larger function by chaining smaller functions together, provided that **the output type of the previous step matches the input type of the next step**.

Mathematically:

\[
(f \circ g)(x) = f(g(x))
\]

Read from right to left: apply `g` to `x`, then apply `f` to the result. In TypeScript this can be defined as:

```ts
const compose = <A, B, C>(
  outer: (value: B) => C,
  inner: (value: A) => B
): ((value: A) => C) =>
  (value: A) => outer(inner(value));

const trim = (text: string): string => text.trim();
const lowercase = (text: string): string => text.toLowerCase();

const normalizeTopic = compose(lowercase, trim);
normalizeTopic("  Functional Programming  ");
// "functional programming"
```

If you want to read steps in **left-to-right** order, the name `pipe` is commonly used:

```ts
const pipe = <A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): ((value: A) => C) =>
  (value: A) => second(first(value));

const normalize = pipe(trim, lowercase);
normalize("  PURE FUNCTION  "); // "pure function"
```

With pure functions, composition helps us reason step by step. If the first step takes a string and returns a number, the next step must accept a number (or a compatible type); TypeScript helps catch many mismatches. Long pipelines should have meaningful names rather than nesting functions to the point of illegibility.

### Example Combining All Four Concepts

Suppose a shopping cart has line items, each with a unit price, quantity, and selected status. We need to calculate the total of the selected lines; unit prices use hypothetical numeric units to focus on the computational model.

```ts
type CartLine = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
  selected: boolean;
}>;

// Small, pure transformations.
const isSelected = (line: CartLine): boolean => line.selected;
const amountOf = (line: CartLine): number =>
  line.unitPrice * line.quantity;
const sum = (values: readonly number[]): number =>
  values.reduce((acc, n) => acc + n, 0);

// Combine steps via filter -> map -> reduce.
const cartTotal = (lines: readonly CartLine[]): number =>
  sum(lines.filter(isSelected).map(amountOf));

const cart: readonly CartLine[] = [
  { sku: "A", unitPrice: 100, quantity: 2, selected: true },
  { sku: "B", unitPrice: 50, quantity: 1, selected: false },
  { sku: "C", unitPrice: 20, quantity: 3, selected: true }
];

cartTotal(cart); // 260 = 100 * 2 + 20 * 3
```

We can read this solution from four perspectives:

1. **Pure:** `cartTotal` depends on `lines`, without writing to external state.
2. **Immutable:** callbacks do not mutate elements; `filter` and `map` create new arrays, while `reduce` computes the accumulated result using the callback's local accumulator.
3. **Higher-order:** `filter`, `map`, and `reduce` accept functions describing what needs to be done.
4. **Composition:** the filtered output flows into the transformation step and then into the summation step.

In a real application, if the total needs to be saved to a database, the save operation belongs to the **side-effect orchestration** layer; the `cartTotal` computation does not need to know how the database works:

```ts
async function submitCart(
  lines: readonly CartLine[],
  saveAmount: (amount: number) => Promise<void>
): Promise<void> {
  const amount = cartTotal(lines); // Pure computation part.
  await saveAmount(amount);        // I/O boundary, has side effects.
}
```

Separating them this way allows testing the calculation solely with input data and expected results. When testing `submitCart`, we can also pass a fake `saveAmount` function to observe the save call.

## 6. Related Terms on the FP Map

The four concepts in the title form the foundation for understanding subsequent topics:

| Term | Relation to the Four Foundational Concepts | Misconceptions to Avoid |
| --- | --- | --- |
| **Side effect** | The boundary to separate from pure computation; e.g., I/O, mutating external state | FP does not eliminate I/O; it only seeks to represent and control it clearly |
| **Recursion** | A function calling itself to express repetition, often combined with immutable transformations | Not every FP algorithm needs recursion; in JavaScript deep recursion can overflow the stack |
| **Lazy evaluation** | Defers computation until the result is needed; can help build transformation chains | `Array.prototype.map` in JavaScript processes the array immediately when called, not lazily by default |
| **Functor** | Abstracts the idea of applying a function to a value **inside a context** via a `map`-style operation | Not synonymous with every higher-order function; there are also laws to preserve |
| **Monad** | Models chaining contextual computations via `flatMap`/`bind`-style operations | Not just chained method-call syntax or another name for `Promise`; requires understanding the corresponding structure and laws |

For example, `Array.map` gives an intuitive picture when starting to learn Functor; `Array.flatMap` helps visualize both mapping and flattening results when learning Monad. These are **introductory examples**, not formal definitions or proofs of laws. Those topics become much easier to grasp once you are comfortable treating functions as values and combining small transformations.

## 7. Misconceptions to Check

| Claim | Evaluation and Reason |
| --- | --- |
| "Using `const` gives immutable data." | **False.** Properties inside an object assigned to `const` can still be modified. |
| "Any function using `map` is pure." | **False.** A `map` callback can log, mutate external variables, or call APIs. |
| "A pure function cannot create temporary variables." | **False.** Temporary variables and local operations unobservable from outside can still be consistent with purity. |
| "A higher-order function is a function with many parameters." | **False.** The criterion is accepting a function or returning a function, not the number of parameters. |
| "Function composition means any two functions can be connected." | **False.** Data types and output–input semantics must be compatible. |
| "Writing FP means having no side effects." | **False.** Side effects are placed at clear boundaries; pure processing is kept independent whenever possible. |

When applied to software design, this organization fits especially well for **list processing, data transformation, business rules, calculations, and testing**. For large data structures, high-frequency update streams, or tasks requiring allocation optimization, benchmark performance and consider how data is represented. Functional style is a design tool, not a requirement to replace every loop or every object.

## 8. Quick Self-Check

**Scenario 1.** Is the following function pure? Why or why not?

```ts
let visits = 0;
const nextVisit = (): number => ++visits;
```

**Answer:** No. The function mutates an external variable and each call can return a different result even though it takes no parameters.

**Scenario 2.** Rewrite the score-boosting function so that it does not mutate the passed-in array.

```ts
const addBonus = (scores: number[]): number[] => {
  for (let i = 0; i < scores.length; i++) scores[i] += 1;
  return scores;
};
```

**One way to fix it:**

```ts
const addBonus = (scores: readonly number[]): number[] =>
  scores.map(score => score + 1);
```

**Scenario 3.** If `g: A → B` and `f: B → C`, what type does `compose(f, g)` accept, and what type does it return?

**Answer:** It is a function `A → C`: it takes `A`, runs `g` to produce `B`, and then runs `f` to produce `C`.

After this lesson, when reading a piece of code, ask yourself: **are the inputs explicit yet; is any shared data being mutated; can behavior be passed as a function; and can the steps be combined into a readable transformation?** Those four questions are a practical map for moving from syntax to functional programming thinking.
