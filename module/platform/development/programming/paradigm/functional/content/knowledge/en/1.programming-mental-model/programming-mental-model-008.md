# Purely Functional Languages and Multi-Paradigm Languages

When learning **Functional Programming (FP)**, an easily confusing question is: if JavaScript, Python, Scala, or Kotlin can all write pure functions, what makes Haskell commonly called a *purely functional language*? The answer lies in **what the language guarantees** versus **what the programmer chooses**. This is a difference at the language-model level that directly affects how programs are designed, how side effects are reasoned about, and how tools are chosen for a project.

After this lesson, the learner can:

- Distinguish **pure functions**, **functional programming style**, and **purely functional languages**.
- Explain how Haskell/Elm control side effects and how multi-paradigm languages apply the same principles through program structure.
- Recognize the role of immutable data, higher-order functions, composition, recursion, lazy evaluation, and abstractions like Functor/Monad.
- Evaluate when to choose a purity-first language and when to apply FP within a language already in use.

## 1. Distinguishing Function Level, Style Level, and Language Level

A **pure function** is a computation whose result depends solely on its passed-in arguments and whose execution causes no externally observable side effects. We can replace a function call with its result without changing the program's meaning in the same context. This property is called **referential transparency**.

For example, consider two ways of calculating a total after shipping fee in TypeScript:

~~~typescript
let shippingFeeCents = 20_000;

function totalA(subtotalCents: number): number {
  return subtotalCents + shippingFeeCents;
}

function totalB(subtotalCents: number, feeCents: number): number {
  return subtotalCents + feeCents;
}
~~~

- **totalA** depends on a mutable variable outside its parameters. Given the same input, a later call can produce a different result; therefore, it is impure.
- **totalB** receives all necessary data through parameters. With no external operations, the result can be deduced solely from inputs; this is a pure function.

A function can create local variables, use temporary memory, and perform multiple computational steps while remaining pure if those mutations do not leak out as observable side effects. Conversely, calling the system clock, reading files, writing to a database, generating random numbers not passed in from outside, or mutating shared objects all make the computation depend on or affect the outside world.

Three levels to keep separate:

| Level | Question Under Consideration | Example |
| --- | --- | --- |
| **Function** | Can this call be replaced by its return value? | Addition function, pricing calculation from passed data |
| **Design style** | Does the program prioritize immutable data, composition, and isolating side effects? | Pure order-processing core, outer layer performing I/O |
| **Language** | Does the language enforce passing side effects through an explicit mechanism? | Haskell compared to TypeScript |

A language allowing you to write pure functions **is not synonymous** with the language guaranteeing purity for ordinary functions. And using lambda syntax or **map/filter/reduce** functions is not enough for a program to be pure if inside them they still read and mutate shared state.

## 2. Purely Functional Languages: Purity Is the Baseline Rule

In a purely functional language, ordinary computational expressions are structured so they **cannot arbitrarily perform side effects**. Actions like input/output, network communication, or state mutation are described and managed via dedicated mechanisms. This allows readers to rely on data types and program structure to separate computation from external interaction.

**Haskell** is a classic example. Consider calculating a subtotal in cents, using integers to avoid floating-point rounding issues:

~~~haskell
subtotal :: [(Integer, Integer)] -> Integer
subtotal = sum . map (\(price, quantity) -> price * quantity)

main :: IO ()
main = do
  let lines = [(12000, 2), (5000, 1)]
  print (subtotal lines)
~~~

The printed output is **29000**.

- **subtotal** takes a list of *(unit price, quantity)* pairs and returns an integer. The type **[(Integer, Integer)] -> Integer** expresses a pure computation; given these arguments, the function cannot arbitrarily read files or print to the screen.
- **map** applies the multiplication function to each line item; **sum** adds the results; the **(.)** operator composes the two computations. This uses higher-order functions and composition to describe *what to compute*.
- **main :: IO ()** represents a program with input/output actions. **print** sits at the I/O boundary, while **subtotal** retains its reasonability and reusability.

Key point: **purely functional languages can still perform side effects**. Haskell does not forbid programs from reading keyboard input, writing logs, or calling APIs; it requires those operations to be expressed via a managed mechanism, typically the **IO** type. A value of type **IO a** describes an action that can produce a value of type **a** when executed by the runtime; it cannot be treated like an ordinary pure **a** value.

**Elm** also prioritizes a pure model: **update/view** logic operates on data and produces results; requests to interact with the outside world are represented via **Cmd**, and incoming external data arrives from **Sub** in the Elm architecture. **PureScript** is another example with language and library designs for explicit effect management. Specific packaging differs, but the common goal is helping developers **see the side-effect boundary**.

These guarantees should not be misunderstood in an absolute sense as meaning every Haskell program terminates, cannot fail, or has no specialized mechanisms for manipulating state. Haskell still has non-terminating computations, bottom/undefined values, and specialized APIs for state/I/O; what is guaranteed in ordinary style is **separating pure computation from effects via types and program structure**.

## 3. Multi-Paradigm Languages: Purity Is a Design Choice

**Multi-paradigm languages** can combine functional programming, object-oriented programming, imperative programming, and other techniques. Languages such as **Scala, F#, OCaml, JavaScript/TypeScript, Kotlin, and Python** all support at least a subset of FP techniques. The degree to which FP is emphasized varies significantly: for instance, Scala and F# have rich FP ecosystems, whereas JavaScript commonly mixes FP with imperative constructs.

The same computation from the Haskell example can be written purely in TypeScript:

~~~typescript
type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function subtotalCents(lines: readonly OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
}

async function completeOrder(
  lines: readonly OrderLine[],
  charge: (amountCents: number) => Promise<void>
): Promise<void> {
  const amountCents = subtotalCents(lines);
  await charge(amountCents);
}

const lines: readonly OrderLine[] = [
  { unitPriceCents: 12000, quantity: 2 },
  { unitPriceCents: 5000, quantity: 1 }
];

console.log(subtotalCents(lines)); // 29000
~~~

**subtotalCents** is a pure computation with respect to the data passed in: it neither mutates the array nor calls out externally. In **completeOrder**, the **charge** operation is injected via a parameter and invoked in the orchestration layer; calling it is a side effect. This is the structure often called **functional core, imperative shell**: a pure business core surrounded by a layer handling reads/writes, I/O, and orchestration.

TypeScript lets you work this way, but does not by default guarantee that every function typed **number -> number** is pure. For example, a developer can still insert a logging statement, call an API, or read a global variable right inside **subtotalCents**. Conventions, code reviews, tests, lint rules, and some effect-management libraries can strengthen discipline, but they are not equivalent to the language itself enforcing purity on every function.

Furthermore, **readonly** in TypeScript is a type-checking-time constraint and is typically shallow: it **does not freeze objects at runtime** or guarantee that no other reference mutates the data. Similarly, **const** prevents variable reassignment but does not make every field of an object immutable.

~~~typescript
const order = { items: [{ quantity: 1 }] };
order.items[0].quantity = 2; // Valid in JavaScript
~~~

To design with immutable data, you need to check who owns references, whether operations create new data or mutate shared data, and whether boundaries receiving external data are controlled.

## 4. Comparing by Guarantees, Not by Labels

| Criterion | Purely Functional Languages | Multi-Paradigm Languages |
| --- | --- | --- |
| **Default mindset** | Pure computation; effects are represented explicitly | Allows mixing computations and effects in the same function body |
| **Language-level guarantees** | Type/structural mechanisms prevent pure expressions from arbitrarily performing I/O | Often must additionally rely on conventions, APIs, linters, and reviews |
| **Data and state** | Prioritizes transforming immutable values; state is managed via dedicated mechanisms | Can use immutability or in-place mutation |
| **Reasonability** | Easy to identify pure parts via types and composition | Still easy to reason about if boundaries are kept clear |
| **Integration with existing code** | Depends on ecosystem, runtime, and interop with other systems | Often convenient when the project already uses that language |
| **Trade-off** | Requires learning how to represent effects and type structures | Requires discipline to avoid hidden state and scattered effects |

These are **two ways of establishing boundaries**, not a quality ranking scale. A carefully designed TypeScript application can have a very easily testable pure core; a Haskell application can still become complex due to poorly designed I/O boundaries, domain models, or algorithms.

## 5. How Do FP Concepts Relate to Language Choice?

### 5.1. Immutable Data

Immutable data prevents a value from being unexpectedly modified as it passes through multiple functions. Instead of mutating the original item, a function returns a new version:

~~~typescript
type Item = Readonly<{ name: string; quantity: number }>;

function increaseQuantity(item: Item): Item {
  return { ...item, quantity: item.quantity + 1 };
}

const before: Item = { name: "Book", quantity: 1 };
const after = increaseQuantity(before);
// before.quantity = 1; after.quantity = 2
~~~

In a purely functional language, transforming into new values is the natural default and is usually well supported by data libraries. In a multi-paradigm language, we deliberately use immutable types, copying operations, and suitable data structures; keep in mind that shallow copies can still share nested objects.

### 5.2. Higher-Order Functions and Composition

Higher-order functions take functions as arguments or return functions as results. **map**, **filter**, **reduce/fold**, and composition help express data transformation chains:

~~~typescript
const payableCents = lines
  .filter((line) => line.quantity > 0)
  .map((line) => line.unitPriceCents * line.quantity)
  .reduce((sum, amount) => sum + amount, 0);
~~~

The same idea appears in both Haskell and TypeScript. However, purity depends on **the entire operation**: if a **map** callback mutates a global variable, the snippet using higher-order functions still has side effects.

### 5.3. Recursion

Recursion expresses a computation in terms of itself on a smaller subproblem, fitting lists, trees, and immutable structures particularly well. For example:

~~~haskell
sumList :: [Integer] -> Integer
sumList [] = 0
sumList (x:xs) = x + sumList xs
~~~

Recursion **is not a mandatory requirement** of FP. In practice, developers often use **map/fold**, loops over local data, or more optimal algorithms depending on the language. Support for *tail call optimization* also differs across runtimes, so deep recursion can cause stack overflow in some environments.

### 5.4. Lazy Evaluation Is an Independent Axis

**Lazy evaluation** defers computation until the result is needed. Haskell has *non-strict* evaluation semantics by default, so the following expression can take the first three elements from an infinite list:

~~~haskell
take 3 [1..]  -- [1,2,3]
~~~

Conversely, Elm evaluates mostly strictly (*strict/eager*) even though it follows a purely functional model. JavaScript evaluates ordinary expressions eagerly yet has **generators/iterators** to produce value streams on demand. Therefore:

- **Pure vs. impure** answers whether the computation has effects or hidden state.
- **Lazy vs. strict** answers when the computation is performed.

These two axes **do not determine each other**. Lazy evaluation can save work when only part of the data is used, but can also retain memory longer or make error timing harder to predict; you must measure and understand the specific execution model.

## 6. Controlling Side Effects: The Most Important Design Difference

Consider a requirement: get the current timestamp to check whether a voucher has expired.

An implementation that depends on the clock directly inside the computation:

~~~typescript
function expiredA(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}
~~~

**expiredA** is impure because **Date.now()** changes depending on when it is called. We can turn the time information into a parameter:

~~~typescript
function expiredB(expiresAtMs: number, nowMs: number): boolean {
  return nowMs >= expiresAtMs;
}

function checkExpiry(expiresAtMs: number): boolean {
  return expiredB(expiresAtMs, Date.now());
}
~~~

Now **expiredB** is a pure computational core, testable with any timestamp. **checkExpiry** is the boundary reading from the clock and is therefore impure. In Haskell, reading the time is placed in **IO**; afterward, the read timestamp is passed to a pure function.

Mental diagram:

~~~text
Outside world
  |  read time, HTTP, database, file
  v
[Side-effect boundary] ---> input data
                                |
                                v
                      [Pure business core]
                                |
                                v
                          result / intent
                                |
                                v
                      [Side-effect boundary]
                                |
                                v
                      write/save/send/display
~~~

In purely functional languages, **types and effect APIs** help maintain this boundary. In multi-paradigm languages, we can still implement the same architecture by separating modules, passing dependencies explicitly, and controlling calls to impure APIs. Separating boundaries this way lets you test business logic without fake clocks, real files, or a running server; the boundary layer still needs appropriate integration tests.

## 7. Where Do Functor and Monad Appear?

When you need to transform data **inside a context**—such as a potentially absent value, a computation that may fail, or an I/O action—FP uses abstractions to make composition more consistent.

**Functor** provides the idea of **mapping a pure function over a value inside a context**, preserving the context structure. In Haskell, **Maybe a** represents a value that may be present (**Just**) or absent (**Nothing**):

~~~haskell
fmap (+1) (Just 2)  -- Just 3
fmap (+1) Nothing   -- Nothing
~~~

**Monad** adds the ability to **chain steps where each step itself returns a value in a context** (typically via bind, denoted **>>=**). For instance, a function checking positive numbers returning **Maybe**:

~~~haskell
positiveDouble :: Integer -> Maybe Integer
positiveDouble x =
  if x > 0 then Just (x * 2) else Nothing

Just 3 >>= positiveDouble  -- Just 6
Just 0 >>= positiveDouble  -- Nothing
~~~

**Maybe** is a completely pure example; Monad **is not synonymous** with side effects. **IO** also has a Monad structure, enabling I/O actions to be sequenced while the effect boundary remains expressed in the type. In multi-paradigm languages, learners encounter closely related ideas via **map/flatMap**, **Option/Result**, or libraries that structure asynchronous tasks and effects.

What is worth learning here is not memorizing structure names, but asking: **when steps can lack data, fail, or require effects, what mechanism lets us compose them without scattering orchestration logic everywhere?**

## 8. Which Language Should You Choose, or How Far Should You Apply FP?

Choosing a language depends on practical constraints rather than slogans like "pure is better" or "multi-paradigm is more flexible".

| Context | Direction to Consider | Why |
| --- | --- | --- |
| Building a new system, team is familiar with FP and wants strict effect management | Consider Haskell, Elm, or a language with explicit effect mechanisms suited to the platform | Additional guarantees from the language model, advantageous when reasoning about the business core |
| Existing project running in TypeScript, Python, Kotlin, or Java | Keep the current language; introduce pure functions and immutable data into key flows | Leverages existing infrastructure and ecosystem, improves unit testability |
| Codebase mixes I/O with business rules making bugs hard to reproduce | Separate a functional core from the orchestration layer and pass explicit inputs | Narrows side effects, makes edge cases easy to test |
| Processing large data streams or needing very specific performance | Measure actual execution, data structures, and eager/lazy strategies | Performance depends on algorithms, allocation cost, runtime, and real workload, not just the FP label |

Several selection criteria should be evaluated together: application type (web, services, UI, embedded), available libraries, integration capabilities, build/debug tooling, team experience, latency requirements, and hiring/maintainability. Purely functional languages help eliminate certain classes of hidden state, yet still require domain modeling, error management, and I/O design skills.

In a multi-paradigm language, you can start from one business area with clear inputs/outputs: separate computation from data access; replace shared state updates with value transformations; pass time, configuration, or randomness in as parameters; then measure the impact on clarity, performance, and cost of change.

## 9. Misconceptions to Self-Check

| Claim | Accurate Understanding |
| --- | --- |
| "Purely functional languages cannot do I/O." | Programs still perform I/O; the language controls how those effects are represented and executed. |
| "Writing `map` and `filter` gives you pure functions." | Callbacks can still mutate external state or call effectful APIs. |
| "Using `const` or `readonly` means data is completely immutable." | `const` does not freeze objects; TypeScript's `readonly` is primarily a type-checking guarantee with depth limits. |
| "Pure functions are guaranteed to terminate and never throw errors." | Purity differs from *totality*; a computation can still diverge or be undefined for certain inputs. |
| "All functional languages are lazy." | Haskell has non-strict semantics; Elm is an example of a purely functional language that is primarily strict. |
| "Monads are only for doing I/O." | Monads also describe composing pure computations in contexts such as `Maybe`. |
| "Choosing Haskell will automatically make the app faster." | Performance must be measured on real algorithms and workloads; trade-offs around allocations, thunks, I/O, and runtime still exist. |

## 10. Reasoning Practice Exercise

Examine the following three code snippets and answer for yourself: **which values can be directly replaced by their results, where do effects live, and does the language guarantee that?**

~~~typescript
// A
const taxCents = (baseCents: number, ratePercent: number): number =>
  Math.round(baseCents * ratePercent / 100);

// B
let currentRatePercent = 10;
const currentTaxCents = (baseCents: number): number =>
  Math.round(baseCents * currentRatePercent / 100);

// C
const printTax = (baseCents: number, ratePercent: number): void => {
  console.log(taxCents(baseCents, ratePercent));
};
~~~

**Solution:** **A** is pure for valid finite numeric arguments; **B** is impure because it reads mutable state; **C** is impure because it writes to the console, even though it reuses the pure computation from **A**. TypeScript permits all three styles. A system emphasizing FP typically keeps **A** in the business core and places operations like **C** at the boundary layer; the tax rate value is passed explicitly rather than read from a global variable.

Whenever encountering a new function, ask four practical questions: **Do the inputs describe everything the function needs? Does the function mutate anything outside? Can the result be composed with other functions and tested independently? Through what mechanism does the language control those boundaries?** These questions help apply Functional Programming thinking consistently whether using a purely functional language or a multi-paradigm language.
