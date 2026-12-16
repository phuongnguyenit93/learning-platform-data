# Applying Functions in Context and the Role of ap

When programming functionally, we often transform values by applying a function: `f(x)`. However, many real-world results do not appear as a plain value `x`. They may live inside a **context**: an optional value (`Option<A>`), a computation that can fail (`Result<A>`), multiple choices (`Array<A>`), or an asynchronous task (`Task<A>`).

For a value in a context, `map` lets us apply a **plain function** while preserving the context structure:

\[
\operatorname{map} : (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>
\]

But what if **the function itself is also in the context**? For example, we have `Option<(A \to B)>` and `Option<A>`; or we want to combine two independent validation results to build a complete profile. The central operation of **Applicative** handles this case:

\[
\operatorname{ap} : F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\]

The `ap` operation is also commonly written as `<*>` in Haskell documentation. An intuitive reading is **taking a function wrapped in a context, applying it to an argument also wrapped in that context, and preserving how that context handles the outcome**.

This lesson belongs to the **Applicative** chapter of the **FUNCTIONAL_PROGRAMMING** module. After this lesson, you will be able to distinguish `map` from `ap`, combine multiple inputs using `pure`/`ap`, implement a simple Applicative for `Option` and an error-accumulating validation model, explain the meaning of `ap` on lists or tasks, and use the Applicative laws to evaluate a refactoring.

## 1. What does "a value in context" mean?

The notation `F<A>` is not a concrete data type. It states that **there is a value of type `A` inside structure `F`**, and that structure governs how values are accessed or combined.

| Context | Type example | Meaning of "wrapped" |
| --- | --- | --- |
| Optional value | `Option<number>` | Has a number or has no number |
| Fallible computation | `Result<User>` | Has a user or error information |
| Multiple choices | `number[]` | Zero, one, or many numbers |
| Asynchronous computation | `Task<Product>` | A job that will produce a product when run |

In each case, **how the value can be used** depends on the context:

- `Option` must decide what to do when a value is missing.
- `Result` must decide whether subsequent transformations run when an error occurs.
- `Array` must decide how to apply the function to each element.
- `Task` must decide when to start computing, how to await results, and how to propagate failures.

Applicative provides a unified way to talk about **applying functions within such contexts**. Still, each context keeps its own interpretation; `ap` on arrays does not do the exact same thing as `ap` on `Option`.

### Three operations to distinguish

In a typical Applicative interface, we have:

\[
\begin{aligned}
\operatorname{pure} &: A\rightarrow F<A>\\
\operatorname{map} &: (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>\\
\operatorname{ap} &: F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\end{aligned}
\]

`pure` (sometimes called `of`) places a plain value into a context, `map` uses a plain function to transform a wrapped value, and `ap` applies a **wrapped function** to a **wrapped argument**.

The `map` operation can be derived from `pure` and `ap`:

\[
\operatorname{map}(f,fa)=\operatorname{ap}(\operatorname{pure}(f),fa)
\]

Depending on the library, parameter order may vary; in this lesson we use `ap(ff, fa)`, where `ff` is the context holding the function and `fa` is the context holding the argument.

## 2. Starting with Option: having a value or not

We represent `Option<A>` using a type with two explicit cases:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A>(): Option<A> =>
  ({ tag: "none" });

function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return option.tag === "some"
    ? some(transform(option.value))
    : none<B>();
}

console.assert(mapOption(some(3), (n) => n * 2).tag === "some");
console.assert(mapOption(none<number>(), (n) => n * 2).tag === "none");
~~~

`mapOption` **runs the callback only when a value is present**. If there is no value, we keep the `none` state. Now, instead of taking a plain function, we take a **function inside `Option`**:

~~~ts
function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>
): Option<B> {
  if (wrappedFunction.tag === "none") return none<B>();
  if (wrappedValue.tag === "none") return none<B>();

  return some(wrappedFunction.value(wrappedValue.value));
}

const double: Option<(n: number) => number> =
  some((n) => n * 2);

const present: Option<number> = some(7);
const absent: Option<number> = none<number>();

console.assert(JSON.stringify(apOption(double, present)) ===
  JSON.stringify(some(14)));
console.assert(apOption(double, absent).tag === "none");
console.assert(
  apOption(none<(n: number) => number>(), present).tag === "none"
);
~~~

`apOption` returns `none` if **either the function or the argument is missing**; only when both are `some` does it invoke `f(x)`. This is the new aspect compared to `mapOption`: **the wrapper around the function itself** also affects whether a result can be produced.

For `Option`, the `pure` operation is simply `some`:

~~~ts
const pureOption = <A>(value: A): Option<A> => some(value);

const mapThroughAp = <A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> => apOption(pureOption(transform), option);

console.assert(JSON.stringify(mapThroughAp(some(4), (n) => n + 1)) ===
  JSON.stringify(mapOption(some(4), (n) => n + 1)));
~~~

Thus, `ap` is not just another way of writing `map`. It extends the transformation pattern to the case where **the function also has a context**, and together with `pure` can reproduce `map` behavior.

## 3. Why curried functions make ap useful

Suppose we want to compute a line total from **unit price** and **quantity**, where either might be absent:

~~~ts
const unitPriceCents: Option<number> = some(12_000);
const quantity: Option<number> = some(3);

const calculateAmount =
  (price: number) => (count: number): number =>
    price * count;

const amount = apOption(
  apOption(pureOption(calculateAmount), unitPriceCents),
  quantity
);

console.assert(JSON.stringify(amount) ===
  JSON.stringify(some(36_000)));
~~~

What happens across the two `apOption` calls?

~~~text
pure(calculateAmount)
        │
        ▼
Option<(price) => (count) => total>
        │  ap(unitPriceCents)
        ▼
Option<(count) => total>
        │  ap(quantity)
        ▼
Option<total>
~~~

A **curried** function takes one parameter at a time: after the first call, the result is still a function waiting for the next parameter. Consequently, we can **apply one contextual argument at a time**, stepping from `Option<(A) => (B) => C>` to `Option<(B) => C>` and then to `Option<C>`.

If the quantity does not exist:

~~~ts
const missingQuantity: Option<number> = none<number>();

const missingAmount = apOption(
  apOption(pureOption(calculateAmount), unitPriceCents),
  missingQuantity
);

console.assert(missingAmount.tag === "none");
~~~

The rule for handling missing data is written **once inside `apOption`**. The business formula `calculateAmount` only knows about numbers and multiplication; it does not have to check `null` for each parameter.

This illustrates an advantage of the functional model: we can **separate the result-construction rule** from the **context-handling rule**.

## 4. Lifting multi-parameter functions into context: liftA2 and mapN

Writing repeated `ap` calls can get verbose when a function takes many arguments. A common helper is `liftA2`: lifting a regular two-parameter function into one that works with two contextual arguments.

\[
\operatorname{liftA2}(f,fa,fb)
= \operatorname{ap}(\operatorname{map}(\lambda a.\lambda b.f(a,b),fa),fb)
\]

In `Option`:

~~~ts
function liftOption2<A, B, C>(
  combine: (a: A, b: B) => C,
  first: Option<A>,
  second: Option<B>
): Option<C> {
  const curried = (a: A) => (b: B) => combine(a, b);
  return apOption(mapOption(first, curried), second);
}

const totalPrice = liftOption2(
  (price: number, count: number) => price * count,
  some(12_000),
  some(3)
);

console.assert(JSON.stringify(totalPrice) ===
  JSON.stringify(some(36_000)));
~~~

For three inputs, we can create a three-level curried function or write `liftA3` with one `map` and two `ap` calls. Libraries may name similar operations `map2`, `map3`, `mapN`, or `liftA2`.

Note that the following two function types are **two different forms**:

~~~ts
// Takes two parameters at once:
const sumTwo = (a: number, b: number): number => a + b;

// Takes a first and returns a function taking b:
const sumCurried = (a: number) => (b: number): number => a + b;
~~~

`ap` applies **one argument at a time**. Therefore, when multiple `ap` calls are needed, we must use the corresponding curried function form or a helper that converts a multi-parameter function into a chain of single-parameter functions.

## 5. ap on Result: stopping at the first error

`Option` only says "present/absent," without describing the **reason for failure**. With `Result<A>`, a transformation can return a success value or an error:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ok = <A>(value: A): Result<A> =>
  ({ ok: true, value });

const err = <A>(message: string): Result<A> =>
  ({ ok: false, error: message });

function apResult<A, B>(
  functionResult: Result<(value: A) => B>,
  valueResult: Result<A>
): Result<B> {
  if (!functionResult.ok) return functionResult;
  if (!valueResult.ok) return valueResult;
  return ok(functionResult.value(valueResult.value));
}
~~~

The `apResult` function above is a **fail-fast version by argument order**: if the context containing the function has an error, return that error; if the function is valid but the argument has an error, return the argument's error. If both have errors, we only pick `functionResult`'s error.

~~~ts
const buildTitle = (name: string) => (year: number): string =>
  name + " - " + year;

const title = apResult(
  apResult(ok(buildTitle), ok("Functional Programming")),
  ok(2026)
);

const missingName = apResult(
  apResult(ok(buildTitle), err<string>("Missing name")),
  ok(2026)
);

console.assert(JSON.stringify(title) ===
  JSON.stringify(ok("Functional Programming - 2026")));
console.assert(!missingName.ok);
~~~

In this example, combining results is pure and explicit: **a successful output is produced only when all required inputs succeed**.

However, there is an easy point of confusion: because JavaScript evaluates arguments **before calling `apResult`**, computing `valueResult` may have already happened even when `functionResult` carries an error. "Fail-fast" here means **picking the first error among the passed-in results**, not that every subsequent side effect or result-producing computation is automatically prevented. To control evaluation timing, you must use thunks, `Task`, or an appropriate coordination mechanism.

## 6. Validation: the same ap idea, but accumulating multiple errors

When processing forms, we often want to **know all independent errors in one validation pass**, rather than seeing just one error and having to resubmit the form repeatedly. This is an important example of Applicative's ability to **combine independent results**.

We define:

~~~ts
type Validation<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> =>
  ({ ok: true, value });

const invalid = <A>(...errors: string[]): Validation<A> =>
  ({ ok: false, errors });

function mapValidation<A, B>(
  input: Validation<A>,
  transform: (value: A) => B
): Validation<B> {
  return input.ok ? valid(transform(input.value)) : input;
}

function apValidation<A, B>(
  fn: Validation<(value: A) => B>,
  value: Validation<A>
): Validation<B> {
  if (!fn.ok && !value.ok) {
    return invalid<B>(...fn.errors, ...value.errors);
  }
  if (!fn.ok) return fn;
  if (!value.ok) return value;
  return valid(fn.value(value.value));
}
~~~

If both the context holding the function and the context holding the argument have errors, we **concatenate the two error lists**, preserving `fn.errors` before `value.errors`. When either side fails, there is no valid value with which to invoke the function.

We can model building a user profile from two independently validated fields:

~~~ts
type Profile = Readonly<{
  displayName: string;
  contactEmail: string;
}>;

function checkName(raw: string): Validation<string> {
  const name = raw.trim();
  return name.length >= 2
    ? valid(name)
    : invalid<string>("Name must have at least 2 characters");
}

function checkEmail(raw: string): Validation<string> {
  const email = raw.trim();
  return email.includes("@")
    ? valid(email)
    : invalid<string>("Email must contain @");
}

const buildProfile =
  (displayName: string) =>
  (contactEmail: string): Profile =>
    ({ displayName, contactEmail });

function validateProfile(
  nameInput: string,
  emailInput: string
): Validation<Profile> {
  const name = checkName(nameInput);
  const email = checkEmail(emailInput);
  return apValidation(
    apValidation(valid(buildProfile), name),
    email
  );
}

const passed = validateProfile("An Nguyen", "an@example.org");
const failed = validateProfile("A", "invalid");

console.assert(passed.ok);
console.assert(!failed.ok);
if (!failed.ok) {
  console.assert(failed.errors.length === 2);
}
~~~

Here the email check only illustrates how independent errors are produced; in a real system, format checking, normalization, and email verification require stricter rules. More importantly, **the two validation steps do not need each other's results**. We can run both and merge errors.

### Why does the error list need a lawful combination operation?

To merge an arbitrary number of fields consistently, the error part must have a suitable combination operation; error lists with list concatenation have **associativity** and `[]` as the identity element. That is a **Semigroup/Monoid** commonly seen in Applicative validation design.

However, error-accumulating `Validation` and fail-fast `Result` have **different semantics**, even though both use `ap` and both can return success or failure. Do not swap the two interchangeably just because the type structures look alike.

Also, error accumulation here is solely **the semantic design of the `apValidation` operation**. If a validation step **throws an exception**, ordinary error-value merging cannot automatically catch and accumulate that exception; an explicit step is needed to convert exceptions into error values.

## 7. ap on lists: combining functions and values

With the `Array` context, we have multiple functions and multiple values. A familiar way to define Applicative for lists is **applying every function to every value** (*Cartesian product*):

~~~ts
function apList<A, B>(
  functions: readonly ((value: A) => B)[],
  values: readonly A[]
): B[] {
  return functions.flatMap((fn) => values.map(fn));
}

const functions = [
  (n: number) => n + 1,
  (n: number) => n * 10,
];
const values = [2, 3];

const results = apList(functions, values);

console.assert(results.join(",") === "3,4,20,30");
~~~

In this example, `apList` produces four results from **2 functions × 2 values**. The order chosen in the implementation is "functions outer, values inner": apply the first function to all values, then move to the second function.

The `pure` operation for list Applicative under Cartesian product semantics creates a **single-element list**:

~~~ts
const pureList = <A>(value: A): A[] => [value];

const mapThroughApList = <A, B>(
  items: readonly A[],
  fn: (value: A) => B
): B[] => apList(pureList(fn), items);

console.assert(
  mapThroughApList([1, 2, 3], (n) => n * 2).join(",") === "2,4,6"
);
~~~

One use case is generating all combinations of options:

~~~ts
const sizes = ["S", "M"];
const colors = ["red", "blue"];

const combinations = apList(
  sizes.map((size) => (color: string) => size + "-" + color),
  colors
);

console.assert(combinations.join(",") ===
  "S-red,S-blue,M-red,M-blue");
~~~

**Note:** this is not "pairing corresponding elements by position" (*zip*). There are Applicatives with zip semantics, but to satisfy the laws generally, the definitions of `pure` and length handling must be designed differently (such as an infinite sequence repeating the same value). You cannot arbitrarily change `apList` from Cartesian product to zip and treat the two versions as equivalent.

With `m` functions and `n` values, the result can have `m \times n` elements. Thus, result size grows rapidly when chaining `ap` across multiple lists; consider limiting options and computing on demand.

## 8. Task: ap combining predetermined tasks

A **Task** can be represented simply as an **unrun function** that returns a Promise when called:

~~~ts
type Task<A> = () => Promise<A>;

const pureTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B
): Task<B> {
  return async () => transform(await task());
}

function apTask<A, B>(
  fnTask: Task<(value: A) => B>,
  valueTask: Task<A>
): Task<B> {
  return async () => {
    const [fn, value] = await Promise.all([
      fnTask(),
      valueTask(),
    ]);
    return fn(value);
  };
}
~~~

`pureTask` creates a Task that simply returns an already available value. `mapTask` describes how to transform a Task's result, while `apTask` needs the results of **the Task holding the function** and **the Task holding the argument**.

~~~ts
const events: string[] = [];

const fnTask: Task<(n: number) => string> = async () => {
  events.push("load template");
  return (n) => "Price: " + n;
};

const amountTask: Task<number> = async () => {
  events.push("load amount");
  return 250;
};

const formattedTask = apTask(fnTask, amountTask);

console.assert(events.length === 0); // Only described the Task so far.

async function runDemo(): Promise<void> {
  const text = await formattedTask();
  console.assert(text === "Price: 250");
  console.assert(events.length === 2);
}

void runDemo();
~~~

This definition is called a **cold Task**: creating `formattedTask` has not yet called `fnTask` or `amountTask`; only when `formattedTask()` is invoked do the child tasks begin. Do not confuse it with an **already created Promise**: the executor of `new Promise(...)` runs immediately upon Promise creation, and an `async` function runs its body when called up to the first suspending `await`.

### Why can two Tasks run without waiting for each other?

In `apTask`, both child Tasks are already described **before receiving each other's results**. Therefore, we can **start both** and wait for both results via `Promise.all`.

~~~text
                      formattedTask()
                             │
                 ┌───────────┴──────────┐
                 ▼                      ▼
              fnTask()              amountTask()
                 │                      │
                 └───────────┬──────────┘
                             ▼
                  receive function and number
                             │
                             ▼
                       apply f(value)
                             │
                             ▼
                        "Price: 250"
~~~

This is **the ability to organize independent computations**, not a guarantee that every Applicative executes in parallel. In JavaScript, `Promise.all` can allow I/O operations to overlap, but synchronous CPU computations still run on the same JavaScript thread unless moved to a worker or separate parallel environment.

Calling `fnTask()` and `valueTask()` still occurs in the order of the expressions in the input array; their **completion** order may differ. `Promise.all` returns the result array in the order of the input Promises when all succeed. If one Task rejects, the combined Promise rejects, but **the other Task is not automatically canceled**.

These behaviors are properties of **this specific `apTask` interpretation**, not guarantees from the mathematical type of `ap`. If Tasks write data, mutate resources, or require strict ordering, execution and error policies must be specified before using concurrent execution.

## 9. Applicative vs. Monad: independence vs. data dependency

A useful practical distinction is **does the next step need to know the value from the previous step to decide what to do?**

With Applicative, we can determine **the structure of computations to perform** before knowing concrete results. For example, loading a name and loading an email to build a contact card:

~~~ts
// Uses Task, mapTask, and apTask defined above.
const loadName: Task<string> = async () => "Minh";
const loadEmail: Task<string> = async () => "minh@example.org";

const contactTask = apTask(
  mapTask(loadName, (name) => (email: string) =>
    ({ name, email })
  ),
  loadEmail
);

async function showContact(): Promise<void> {
  const contact = await contactTask();
  console.assert(contact.name === "Minh");
  console.assert(contact.email === "minh@example.org");
}

void showContact();
~~~

We know **both required tasks** before running; each task supplies one part of the result.

With Monad, `flatMap` allows one step to **produce the next step based on the value just received**:

~~~ts
function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}

type Account = Readonly<{ id: string; region: string }>;

declare function loadAccount(): Promise<Account>;
declare function loadTaxRate(region: string): Promise<number>;

const accountTask: Task<Account> = () => loadAccount();

const rateTask: Task<number> = flatMapTask(
  accountTask,
  (account) => () => loadTaxRate(account.region)
);
~~~

Here we cannot pick **which region's tax rate to look up** before knowing which region the account belongs to. `flatMap` lets a computation return **a new Task** depending on the output data of the previous Task.

| Question | Applicative (`ap`) | Monad (`flatMap`) |
| --- | --- | --- |
| Can the next function depend on the **value** of the previous step to choose the computation structure? | No, via the `ap` interface alone | Yes |
| Can the inputs to combine be described before execution? | Yes | Possibly, though not required |
| Does it run in parallel automatically? | No | No |
| Can it model errors or missing data? | Yes, depending on the context | Yes, depending on the context |
| Typical fit | Combining independent validations or data fetches | Query chains dependent on previous results |

Every standard lawful Monad can also provide an Applicative, though the **effect execution strategy** of `ap` may vary by library. One should not deduce that "having `flatMap` means it can run in parallel" or that `ap` implicitly guarantees side-effect independence.

## 10. What do the Applicative laws guarantee?

Applicative is not just a name for a function of type `F<(A → B)> → F<A> → F<B>`. A proper implementation must also obey **behavioral laws**. Using `pure` and `<*>`, the four standard laws are:

### 10.1. Identity: applying the identity function does not change the value

\[
\operatorname{pure}(\operatorname{id})\ <*> \ v = v
\]

Here `id(x)=x`. This law states that putting the identity function into context and applying it to `v` must not alter the **meaning** of `v`.

### 10.2. Homomorphism: two pure values combine like an ordinary function call

\[
\operatorname{pure}(f)\ <*> \ \operatorname{pure}(x)
= \operatorname{pure}(f(x))
\]

If both the function and the argument come from `pure`, the result must match computing `f(x)` outside and then wrapping with `pure`.

### 10.3. Interchange: a pure value can be moved to the function side

\[
u\ <*> \ \operatorname{pure}(y)
= \operatorname{pure}(\lambda f.f(y))\ <*> \ u
\]

With `u : F<(A \rightarrow B)>`, both sides express applying **the function inside `u`** to the fixed value `y`, though the operations are grouped differently.

### 10.4. Composition: composing three parts is consistent

\[
\operatorname{pure}(\circ)\ <*> \ u\ <*> \ v\ <*> \ w
= u\ <*> \ (v\ <*> \ w)
\]

Where `(∘)` is **function composition**; assume `u:F<(B\rightarrow C)>`, `v:F<(A\rightarrow B)>`, and `w:F<A>`. The law states consistency when reassociating applications in a chain.

These are laws for **reasoning and refactoring**, not formulas guaranteeing performance. They are understood under an **equivalence relation appropriate for the context**: for `Option`, the same tag and same inner value; for an effect model, one must also specify which effects are observable.

### Checking a law with an Option example

~~~ts
const identity = <A>(x: A): A => x;
const input: Option<number> = some(8);

// Identity law:
console.assert(
  JSON.stringify(apOption(pureOption(identity), input)) ===
  JSON.stringify(input)
);

// Homomorphism law:
const increment = (n: number): number => n + 1;
console.assert(
  JSON.stringify(apOption(pureOption(increment), pureOption(8))) ===
  JSON.stringify(pureOption(increment(8)))
);
~~~

Checking a few examples is not enough to **prove** a law holds for all values. In real projects, property-based testing can generate many valid cases: `none`, `some`, identity functions, composed functions, negative numbers, empty arrays, or boundary data.

### Why don't laws automatically hold in every API named ap?

One can write an `ap` function with the right type signature that arbitrarily drops results, reverses order, or mutates shared state. TypeScript does not prove lawfulness for us. Subtle bugs may surface only when refactoring or changing execution strategies.

In particular, if **actual log ordering or side effects** are considered observable, an `apTask` implementation using `Promise.all` may need careful analysis: laws at the **final value** level are insufficient to guarantee that every composition or regrouping preserves the **temporal trace of effects**. Thus, an effect library must clearly specify its semantics, law scope, and execution strategy.

## 11. How to recognize a problem suited for ap

Imagine a quote-generation feature requiring three inputs:

1. `product`: validated product information.
2. `quantity`: validated quantity.
3. `shipping`: validated shipping rate.

If all three can be **validated independently**, we can express:

\[
\operatorname{pure}(\operatorname{createQuote})
<*>\ \operatorname{validateProduct}
<*>\ \operatorname{validateQuantity}
<*>\ \operatorname{validateShipping}
\]

In this formula, `createQuote` is curried to take one parameter at a time; the `validate...` steps produce values in the same context, such as `Validation<T>`.

The key point is that **the validations do not need to inspect each other's results to be defined**. Once all three valid inputs are available, we call the business function. If there are errors, `Validation` itself decides how to report them.

Conversely, if the shipping fee **can only be calculated once the delivery zone is known from an address lookup**, we have a data dependency. In that case, looking up the fee by zone may require `flatMap` or an explicit coordinator function, rather than forcing everything into independent operations.

### Short decision guide

- Use **`map`** when you already have `F<A>` and a pure function `A → B`.
- Use **`ap`** or **`liftA2`/`mapN`** when you need to combine `F<A>`, `F<B>`, ... to call a multi-input function whose computation structure is predetermined.
- Use **`flatMap`** when you need the result of one step to **decide the next computation**.
- Place database writes, notifications, clock reads, or ID generation behind a **managed effect boundary**; `ap` does not make those operations pure.

An application can use all three operations in different parts. Do not view "Applicative" as an absolute rival to "Monad"; they solve different levels of computation coordination.

## 12. Trade-offs of introducing Applicative into software design

| Aspect | How Applicative helps | Considerations |
| --- | --- | --- |
| Combining inputs | Keeps result construction pure, separates context rules | Long curried functions can be hard to read without `liftA2`/`mapN` |
| Data validation | Can collect all independent errors | Not directly suited when later checks depend on earlier validated data |
| Flow readability | Computation structure is described explicitly | Type `F<(A → B)>` may feel unfamiliar to beginners |
| Multiple choices | `apList` generates structured combinations | Cartesian product causes result counts to grow quickly |
| Asynchrony | Can launch independent Tasks overlapping in time | Does not guarantee CPU parallelism, completion order, or automatic cancellation |
| Refactoring | Laws support reasoning when regrouping/rewiring operations | Must check purity, errors, and observational equivalence |

In TypeScript, the type `F<A>` in formulas is a **conceptual notation**. The language does not have direct Higher-Kinded Types syntax like some other functional languages; many libraries use encoding techniques or structure-specific APIs. Therefore, writing small functions like `apOption` and `apValidation` yourself helps you understand **behavior first**, before adopting a generic abstraction library when there is a real need.

There is no need to replace every function call with `pure(...).ap(...).ap(...)`. If values are already plain and have no special context, a normal function call is usually clearer. Applicative brings value when **a context genuinely needs consistent handling**.

## 13. Practice exercises

The following exercises use the types and functions defined in the corresponding sections. For each exercise, check **successful output**, **missing-value cases**, and **effect behavior**, if any.

### Exercise 1 — Distinguishing map from ap

Given:

~~~ts
const xs: Option<number> = some(5);
const fn: Option<(n: number) => number> =
  some((n) => n * 3);
~~~

Use `mapOption` to double `xs`, then use `apOption` to apply `fn` to `xs`. Try replacing each value with `none`. Explain why `mapOption(xs, fn)` does not type-check: the second parameter of `mapOption` must be a **bare function**, whereas `fn` is an **Option containing a function**.

### Exercise 2 — Two parameters and curried functions

Write `addCents(price, shipping)` taking two integers representing cents and returning the sum. Create `Option<number>` for each value and compute the sum using **two `apOption` calls**. Then rewrite it using `liftOption2`. Both approaches must yield the same result for `some(10_000)` and `some(2_000)`: `some(12_000)`.

### Exercise 3 — Accumulating errors in a form

Add an `age` check to `validateProfile`. Use three `Validation` values and a curried function taking `displayName`, `contactEmail`, and `age` to build an object. Ensure invalid inputs for all three fields produce **three error messages** in the result. Explain why the fail-fast `Result` in Section 5 returns only one error according to the chosen order.

### Exercise 4 — Arrays are combinations, not zip

Given three colors and two sizes, use `apList` to generate all variant codes `"<size>-<color>"`. Predict the number of results before running. State why the result is not two or three elements paired by index.

### Exercise 5 — When can Tasks run concurrently?

Suppose you need `loadName()` and `loadCity()` to build display information. Write `apTask` to combine them. Then change the requirement: you need `loadCity(userId)`, but `userId` is only available from `loadUser()`. Explain why the latter computation structure is **data-dependent** and may require `flatMapTask`.

### Exercise 6 — Checking laws

For `Option`, test the **identity** and **homomorphism** laws on at least three inputs: `none<number>()`, `some(0)`, and `some(-3)`. For `Validation`, try combining three errors in two different groupings and identify the role of **associativity of error-list concatenation**. A few sample tests only help find counterexamples; explain why they do not constitute a formal proof.

### Exercise 7 — Analyzing deferred side effects

Write two Tasks that log when executed. Combine them with `apTask` and determine **when the first log appears**: when creating the combined Task or when invoking it? Try invoking the combined Task twice. Distinguish **start order** from **completion order** and explain why `Promise.all` does not guarantee that a write to an external service occurs only once.

## Key takeaways

**`ap` is the operation that applies a function inside a context to a value also inside that context.** Together with `pure` and `map`, Applicative lets us call multi-parameter functions on wrapped inputs while respecting how the context handles missing data, errors, multiple choices, or asynchronous work.

With `Option`, `ap` requires both function and argument to be present; with `Validation`, it can accumulate independent errors; with `Array` under Cartesian product, it generates all combinations; with `Task`, it can describe combining predetermined computations. **The Applicative laws** provide a basis for reasoning about composition, while **concrete effect semantics** determine execution order and timing. Choose `map` when simply transforming a value, `ap` when combining independent inputs, `flatMap` when the next step needs the previous result, and always keep side-effect boundaries clear.
