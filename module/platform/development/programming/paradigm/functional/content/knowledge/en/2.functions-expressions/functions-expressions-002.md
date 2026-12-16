# Distinguishing Mathematical Functions, Program Functions, and Methods

In **Functional Programming**, the word *function* appears in multiple contexts: functions in mathematics, programmer-defined functions, and methods called on an object or a data type. They are closely related yet not identical. Understanding the difference helps us recognize when a computation can be reasoned about like a mathematical formula, when results depend on state, and how placing behavior inside a class affects program design.

## Learning Objectives

After this lesson, you will be able to:

1. Interpret a mathematical function as a mapping from a domain to a codomain.
2. Distinguish a program function from a mathematical function, especially regarding execution and *side effects*.
3. Identify a *method*, its *receiver*, and the difference between instance methods and static methods.
4. Evaluate two separate questions independently: **where is behavior organized?** and **is the behavior *pure*?**

## 1. Mathematical Functions: A Mapping Rule

Given two sets \(A\) and \(B\), a **mathematical function** \(f: A \rightarrow B\) assigns to **each** element \(x \in A\) **exactly one** value \(f(x) \in B\).

For example, consider:

\[
f: \mathbb{Z} \rightarrow \mathbb{Z}, \qquad f(x) = x^2.
\]

Under this rule, \(f(3)=9\), \(f(-3)=9\), and whenever we consider the same input \(3\), the corresponding value remains \(9\). Two different inputs **can** yield the same output; the function requirement is only that one input cannot have two different outputs.

Three points must be kept separate:

- **Domain**: the set of inputs the function accepts; in the example above, \(\mathbb{Z}\).
- **Codomain**: the set to which the output is specified to belong; here also \(\mathbb{Z}\). The *set of values actually reached* (image/range) consists only of non-negative perfect squares.
- **Mapping rule**: describes the relationship between input and output; it can be written as a formula, a piecewise definition, or an abstract specification without needing an execution algorithm.

A mathematical function by itself says nothing about memory, clocks, files, networks, statement execution order, or updating variables. In this model, the expression \(f(3)\) can be replaced by \(9\) during reasoning without changing its meaning.

The requirement that **every input in the domain has a result** is also important. For instance, \(h(x)=1/x\) is undefined at \(x=0\) over the real numbers; to become a function \(h: A\to\mathbb{R}\), we choose \(A=\mathbb{R}\setminus\{0\}\) or explicitly define how \(0\) is handled. The domain is part of the function's definition, not a detail that can be omitted.

## 2. Program Functions: An Executable Unit of Behavior

In a programming language, a **program function** is an invocable unit of code that takes arguments, performs computational steps, and usually returns a value. For example, in TypeScript:

```ts
function square(x: number): number {
  return x * x;
}

const result = square(3); // 9
```

Here, `square` is the **function name/reference**, `x` is the **parameter** in the declaration, `3` is the **argument** at the call site, and `square(3)` is a function call expression evaluating to `9`.

The function `square` implements a rule close to \(f(x)=x^2\), but similarity does not mean the two concepts are completely the same:

| Aspect | Mathematical Function | Program Function |
|---|---|---|
| Nature | Abstract mapping specified on sets | Code executed in a runtime environment |
| Inputs | Elements of the stated domain | Arguments, and possibly implicitly read state/environment |
| Result | Each valid input has exactly one value | May return, throw an error, fail to terminate, or perform side effects |
| State | The mapping does not change across evaluations | May read/write variables, files, databases, objects, etc. |
| Limits | Depends on the mathematical definition | Depends on data types, numeric precision, memory, and execution capability |

For example, JavaScript/TypeScript's `number` type uses finite-precision floating-point numbers and cannot accurately represent every real number. Therefore, `square` is not a perfect implementation of the squaring function over all of \(\mathbb{R}\), even though the formula in code looks very similar.

### 2.1. Pure Functions and Expression Substitution

A **pure function** is commonly recognized by two properties:

1. **Same explicit inputs and same computational semantics yield the same result**, without depending on external mutable state.
2. **Produces no observable side effects**: does not mutate external state, write files, send network requests, print logs as part of the task, etc.

With a pure function, a call can be replaced by its result without altering the observable behavior of the program in the corresponding context. This property is called **referential transparency** and forms the foundation for reasoning, testing, *memoization*, and function composition.

The following example is **impure** even though it is a valid function in the programming language:

```ts
let ticketNumber = 0;

function nextTicket(prefix: string): string {
  ticketNumber += 1; // Mutates state outside the function
  return `${prefix}-${ticketNumber}`;
}

nextTicket("A"); // "A-1"
nextTicket("A"); // "A-2"
```

Two calls to `nextTicket("A")` receive the same argument yet produce different results because the function uses and mutates the variable `ticketNumber`. We cannot replace every call with a fixed string while preserving behavior.

State can be represented as **explicit input and output** to separate computation from state persistence:

```ts
type TicketState = Readonly<{
  number: number;
}>;

type TicketResult = Readonly<{
  ticket: string;
  nextState: TicketState;
}>;

function calculateNextTicket(
  prefix: string,
  state: TicketState
): TicketResult {
  const nextNumber = state.number + 1;
  return {
    ticket: `${prefix}-${nextNumber}`,
    nextState: { number: nextNumber }
  };
}

const state0: TicketState = { number: 0 };
const first = calculateNextTicket("A", state0);
// first.ticket === "A-1"
// first.nextState.number === 1; state0.number is still 0
```

`calculateNextTicket` does not mutate `state0`. The calling code decides whether to store `nextState` somewhere; that storage step itself is the side effect. This example illustrates how functional programming expresses state transitions as independently testable computations.

> **Note:** Not every program function is pure. `Date.now()`, reading files, sending HTTP requests, or incrementing a counter are all valid behaviors, yet they make the call's result and effect depend on the environment. To model them as a deterministic mapping, the relevant state or data sources must be accounted for in the model's inputs.

### 2.2. A Function Can Be a Value

In many languages that support functional programming, functions are **first-class values**: they can be assigned to variables, passed as arguments, and returned from another function.

```ts
const double = (n: number): number => n * 2;

function applyToFive(f: (n: number) => number): number {
  return f(5);
}

applyToFive(double); // 10
```

`applyToFive` is a **higher-order function** because it takes another function as an argument. This property does not require classes or objects; it is about treating functions as data to build larger computations.

## 3. Methods: Functions Attached to an Object or Type

A **method** is an invocable behavior defined or provided in the context of an **object, class, data type, or interface**, depending on the language. The primary difference from a standalone function is **how the behavior is attached to an object/type and how the call is resolved**; it is not the criterion for determining whether a function is pure.

In object-oriented programming, an *instance method* typically receives a **receiver** via `this` in TypeScript/JavaScript or `self` by convention in Python:

```ts
class Counter {
  private value = 0;

  increment(): number {
    this.value += 1;
    return this.value;
  }

  getValue(): number {
    return this.value;
  }
}

const counter = new Counter();
counter.increment(); // 1
counter.increment(); // 2
counter.getValue();  // 2
```

`counter.increment()` is a method call on the `counter` object. The `this` keyword inside the method refers to the receiver object, allowing the behavior to use that object's own data. The `increment` method has a side effect because it mutates `counter.value`. The `getValue` method does not directly mutate the object, yet it **reads mutable state**: if `value` changes, `counter.getValue()` can return a different result even with no extra arguments passed. Thus, merely checking for assignment statements is not enough to conclude purity.

### 3.1. The Receiver Is Part of the Computation's Context

Conceptually, the call:

```ts
counter.increment();
```

can be envisioned as an operation receiving `counter` as an input:

```text
increment(counter)
```

The second notation is only an **explanatory model**, not necessarily the language's actual syntax or call mechanism. In object-oriented systems, selecting the method implementation may also depend on the runtime type of the receiver (**dynamic dispatch / polymorphism**). Some languages bind the receiver automatically at call time; others allow extracting the function from the object while requiring attention to how `this` is bound.

### 3.2. Methods Can Still Be Pure

Being declared inside a class does not force a method to mutate state. Consider a point type with an operation that creates a new point:

```ts
class Point {
  constructor(
    readonly x: number,
    readonly y: number
  ) {}

  translate(dx: number, dy: number): Point {
    return new Point(this.x + dx, this.y + dy);
  }
}

const p = new Point(1, 2);
const q = p.translate(3, 4);

// p has coordinates (1, 2)
// q has coordinates (4, 6)
```

`translate` does not mutate `p`, reads no external data sources, and produces its result solely from the receiver's coordinates plus `dx` and `dy`. When the receiver is genuinely kept immutable, this is a **functional-style** method. TypeScript's `readonly` keyword prevents reassignment during type checking; by itself, it is **not a runtime object-freezing mechanism**. In systems requiring absolute immutability guarantees, data must also be protected at runtime.

The same behavior can be written as a standalone function:

```ts
function translatePoint(p: Point, dx: number, dy: number): Point {
  return new Point(p.x + dx, p.y + dy);
}

translatePoint(p, 3, 4); // Point(4, 6)
```

Both presentations can support functional reasoning. Choose a method when you want to expose a natural operation through the type's interface (`p.translate(...)`); choose a standalone function when you want to emphasize explicit dependencies or apply the same algorithm across multiple data types.

### 3.3. Static Methods Are Not Tied to an Instance

Many languages also have *static methods*, called via the class or type name without needing an instance of the class as a receiver:

```ts
class Geometry {
  static squareArea(side: number): number {
    return side * side;
  }
}

Geometry.squareArea(5); // 25
```

`Geometry.squareArea` is still called a method because it belongs to the interface of the `Geometry` class, even though it needs no `this` pointing to an individual `Geometry` object. A static method may be pure or impure; the label *static* does not guarantee either.

## 4. Quick Comparison Table

| Question | Mathematical Function | Program Function | Method |
|---|---|---|---|
| **What is it?** | Abstract mapping on sets | Invocable, executable unit of code | Invocable behavior attached to an object/type |
| **How is it written/called?** | \(f(x)=x^2\) | `square(3)` | `p.translate(3, 4)` or `Geometry.squareArea(5)` |
| **Where are the inputs?** | In the domain | Explicit arguments; sometimes implicit state | Arguments, possibly accompanied by a receiver and its state |
| **Always same result for same input?** | Yes, by definition on the domain | Only guaranteed if all dependencies are fully controlled | Only guaranteed if the receiver and all dependencies are controlled |
| **Can it cause side effects?** | The mapping concept carries no side effects | Yes | Yes |
| **Can it be written in functional style?** | Serves as the theoretical foundation | Yes, when pure and side effects are controlled | Yes, when behavior relies on immutable data and has no side effects |

A useful analytical approach is to separate **two independent axes**: (1) *standalone function or method attached to a type/object?* and (2) *pure or with side effects?* We can encounter all four combinations: pure functions, impure functions, pure methods, and impure methods.

## 5. Common Misconceptions

**Misconception 1: "If it's called a function, it always returns the same result."** This holds for mathematical mappings when inputs are completely specified, but fails for program functions that read clocks, generate random numbers, or update variables. `Date.now()` is a valid function call whose result depends on time.

**Misconception 2: "Methods cannot be functional programming."** Methods are purely about organization and invocation. `Point.translate` creates a new object from input data without mutating the old one, so it still fits functional style.

**Misconception 3: "Not mutating data inside a method means it is pure."** A method that only reads `this.balance`, while `balance` can be updated elsewhere, still depends on mutable state. Purity requires examining **all** observable dependencies.

**Misconception 4: "Mathematical functions and code functions share the exact same domain."** The formula \(x^2\) can be defined on arbitrary integers, whereas `number` in JavaScript/TypeScript has precision and representation limits. When proving correctness, one must consider both the types and the input domain the program actually handles.

**Misconception 5: "Named functions are methods, anonymous functions are not."** Named versus anonymous is a different criterion. Methods are identified by how they are attached to a type/object; anonymous functions can be passed into methods. For example:

```ts
const values = [1, 2, 3];

const doubled = values.map(x => x * 2);
// doubled = [2, 4, 6]
// values is still [1, 2, 3]
```

`map` is an array **method**; `x => x * 2` is an **anonymous function** passed to `map`; this transformation does not mutate the input array. However, `map` does not automatically guarantee the whole snippet is pure: the callback can still read/write external state if the programmer writes it to do so.

## 6. Applying This to Software Design

Suppose we need to calculate the discounted amount for an order. Mathematically, this can be described as:

\[
T(p,r)=p(1-r),\qquad p\ge 0,\quad 0\le r\le 1.
\]

In code, we can implement it as a function with explicit inputs:

```ts
function totalAfterDiscount(price: number, rate: number): number {
  return price * (1 - rate);
}

totalAfterDiscount(200_000, 0.1); // 180000
```

If `price` and `rate` are valid within the agreed domain, the function does not need to know where the order is stored, who is logged in, or how the database has changed. This makes business calculations easy to test and compose. In a real application, domain validation and proper currency rounding rules must be added; floating-point arithmetic here is only meant to illustrate the conceptual distinction.

Conversely, the operation of **saving the result** to a database has a side effect:

```ts
async function saveDiscountedTotal(
  orderId: string,
  total: number,
  repository: {
    updateTotal(id: string, value: number): Promise<void>;
  }
): Promise<void> {
  await repository.updateTotal(orderId, total);
}
```

`saveDiscountedTotal` is still a program function, yet its behavior interacts with the external environment. In functional-style design, we typically **separate pure computation steps from side-effecting steps**. Exposing storage via a method `repository.updateTotal` is an interface organization decision; it does not change the side-effecting nature of the save operation.

When choosing how to represent behavior, ask yourself:

- Can this rule be described solely by input and output data? If yes, prefer a pure, easily testable computation.
- Is the behavior a natural part of a data type's interface? If yes, a method can make call sites clearer, even when that method is pure.
- Does it depend on mutable state, clocks, networks, or devices? If yes, make those dependencies explicit and isolate side effects in an appropriate boundary.

## 7. Self-Check

**Question 1.** Given \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(x)=x^2\), does \(f(2)=f(-2)=4\) violate the definition of a function?

**Question 2.** Is the `nextTicket("A")` function above pure? Why or why not?

**Question 3.** Is `p.translate(3, 4)` a method or a standalone function? Does it necessarily cause a side effect?

**Question 4.** In `[1, 2, 3].map(x => x * 2)`, identify which part is a method and which part is a function passed as an argument.

**Question 5.** Can a `getPrice()` method that only reads an object's `price` field be considered pure in every case?

<details>
<summary>Suggested Answers</summary>

1. No. A function can map multiple inputs to the same output; it only requires each input to have exactly one output.
2. No. It reads and mutates `ticketNumber`, causing calls with the same argument to return different results.
3. It is an instance method on `Point`. In the example, it creates a new point without mutating `p`, so it can be pure if the receiver is kept immutable.
4. `map` is a method on the array; `x => x * 2` is an anonymous function passed to the method.
5. No. If `price` can be mutated externally, the result still depends on the object's current state. It can be reasoned about as pure when the data is guaranteed immutable and there are no hidden dependencies.

</details>

## Takeaways

- A **mathematical function** describes a mapping: one input in the domain corresponds to exactly one output.
- A **program function** is executable code: it can implement a pure computation or interact with state and the environment.
- A **method** is behavior attached to a type or object: this organizational form alone does not determine purity.
- In functional programming, what matters is making **inputs, outputs, immutable data, and side effects** explicit so that reasoning about programs closely mirrors reasoning about mathematical functions.
