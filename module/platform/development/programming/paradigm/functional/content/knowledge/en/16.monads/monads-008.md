# The `Reader` Context for Read-Only Configuration and Dependencies

A pricing feature may need a tax rate, a free-shipping threshold, and currency formatting rules. Another feature needs locale configuration, authorization policies, or a lookup service. If every function reads global variables directly, they become hard to test and unpredictable when configuration changes. If every step accepts multiple identical extra parameters, function signatures grow long and passing dependencies across many layers becomes repetitive.

In functional programming, **`Reader`** models a computation that **requires an environment to produce a result**. This environment typically holds configuration and dependencies shared by the inner steps. We can construct, compose, and test `Reader` computations first, then supply the concrete environment at the application boundary.

This lesson belongs to the **Monad** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is understanding `Reader` at the language-model level: pure functions, immutable data, higher-order functions, composition, reasoning about side effects, and trade-offs when using function abstractions in software design.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the type `Reader<R, A>` in plain terms: **a computation taking an environment `R` and producing a value `A`**.
2. Distinguish explicit configuration passing, using global variables, and placing the environment into `Reader`.
3. Implement and use `of`, `map`, `flatMap`, `ask`, `asks`, and `local` in TypeScript.
4. Explain why `flatMap` allows dependent steps to read the same environment without the caller re-passing it at every step.
5. Recognize the three Monad laws of `Reader` and the conditions required to reason with them.
6. Use `Reader` for testable dependency injection, scoped configuration overrides, and organizing business rules.
7. Distinguish pure `Reader` from dependencies that perform I/O, and know when to combine `Reader` with `Promise` or another effect model.
8. Evaluate the cost of `Reader`, avoiding turning the environment into an unwieldy global service locator.

## 2. Opening Problem: The Same Configuration Appears Across Many Steps

Suppose an order has tax and shipping fees calculated. Written with ordinary parameter passing:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

function calculateTax(subtotalVnd: number, config: PricingConfig): number {
  return Math.round(subtotalVnd * config.vatRate);
}

function calculateShipping(
  subtotalVnd: number,
  config: PricingConfig,
): number {
  return subtotalVnd >= config.freeShippingThresholdVnd
    ? 0
    : config.standardShippingFeeVnd;
}

function calculateTotal(
  subtotalVnd: number,
  config: PricingConfig,
): number {
  const tax = calculateTax(subtotalVnd, config);
  const shipping = calculateShipping(subtotalVnd, config);
  return subtotalVnd + tax + shipping;
}

const productionConfig: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

calculateTotal(200_000, productionConfig); // 250_000
```

This snippet **already has a good design**: functions take explicit inputs, do not read global variables themselves, and can be tested with different configurations. `Reader` is not a prerequisite for writing pure functions.

However, when a multi-step computation needs the same configuration throughout, we may want to **build composable computations** and supply the environment in only one place:

```text
                        PricingConfig Configuration
                                   |
                                   v
            calculateTotalReader(200_000)  -- run --> 250_000
                  /                  \
           tax computation     shipping computation
                  \                  /
                   read the same environment
```

`Reader` organizes this dependency-passing pattern as a function value and provides combinators with clear laws.

## 3. `Reader` Is Actually a Function

Minimal definition in TypeScript:

```ts
type Reader<R, A> = (environment: R) => A;
```

In plain words:

- `R` is the **environment type**: configuration, shared data, or a set of dependencies.
- `A` is the **result type**.
- A `Reader<R, A>` value is a **function waiting for an environment `R` to compute `A`**.

Example:

```ts
type AppConfig = Readonly<{
  greeting: string;
  siteName: string;
}>;

const welcome: Reader<AppConfig, string> = (config) =>
  config.greeting + " từ " + config.siteName;

const config: AppConfig = {
  greeting: "Xin chào",
  siteName: "Học lập trình hàm",
};

const message = welcome(config);
// "Xin chào từ Học lập trình hàm"
```

Calling `welcome(config)` is often called **running the Reader**. Before that, `welcome` is already a complete computation in function form; it does not yet have a concrete string result because it has not received the configuration.

### The Environment Is an Input, Not Mutated State

In a pure `Reader` design, multiple computations **read the same environment** without altering it. We can picture:

\[
\operatorname{Reader}(R,A) \cong R \to A
\]

`Reader` is not a hidden global variable. The caller **still decides** which environment is used when running the computation.

In TypeScript, `Readonly<T>` is a **type-level and shallow** constraint: it neither freezes objects at runtime nor forbids passed-in functions from causing side effects. Later sections clarify this limitation.

### `Reader` Is Not Automatically a `Promise`

`Reader<R,A>` is normally a synchronous function. It does not automatically run asynchronously, memoize, cache, or handle errors. If the environment contains a network-access function returning a `Promise`, the computation type must explicitly model that asynchrony.

## 4. From Ordinary Functions to `Reader` Computations

Returning to the product pricing example. Instead of taking `subtotalVnd` and `config` together, we can **fix the business data first**, returning a `Reader` that only awaits configuration:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

type Reader<R, A> = (environment: R) => A;

function taxFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) => Math.round(subtotalVnd * config.vatRate);
}

function shippingFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) =>
    subtotalVnd >= config.freeShippingThresholdVnd
      ? 0
      : config.standardShippingFeeVnd;
}

function totalFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) =>
    subtotalVnd
    + taxFor(subtotalVnd)(config)
    + shippingFor(subtotalVnd)(config);
}

const config: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

const calculateOrder = totalFor(200_000); // Reader<PricingConfig, number>
const result = calculateOrder(config);    // 250_000
```

What changed is the **order of supplying parameters**:

1. `totalFor(200_000)` creates a computation parameterized by the order amount.
2. `calculateOrder(config)` supplies the environment and obtains the result.

At its core, this is intentional **currying/partial application**. The benefits of the `Reader` model emerge more clearly when many computations must be composed and we can share common combinators.

**Do not convert every two-parameter function to `Reader` by default.** The `calculateTotal(subtotal, config)` function earlier remains very readable. `Reader` is an option for organizing dependencies when scale and composition depth make it worthwhile.

## 5. Minimal `Reader` Toolkit

We implement the common operations using TypeScript functions. These functions serve as the foundation for the following examples; in real projects, a library providing equivalent APIs may be used.

```ts
export type Reader<R, A> = (environment: R) => A;

// Lift a value into the Reader context: result does not depend on environment.
export function ofReader<R, A>(value: A): Reader<R, A> {
  return (_environment) => value;
}

// Transform result A into B, keeping the same environment R.
export function mapReader<R, A, B>(
  source: Reader<R, A>,
  transform: (value: A) => B,
): Reader<R, B> {
  return (environment) => transform(source(environment));
}

// Next step depends on previous step's result and still uses environment R.
export function flatMapReader<R, A, B>(
  source: Reader<R, A>,
  next: (value: A) => Reader<R, B>,
): Reader<R, B> {
  return (environment) =>
    next(source(environment))(environment);
}

// Retrieve the entire environment.
export function askReader<R>(): Reader<R, R> {
  return (environment) => environment;
}

// Extract one piece of information from the environment.
export function asksReader<R, A>(
  select: (environment: R) => A,
): Reader<R, A> {
  return select;
}

// Run a Reader needing Inner environment by adapting from Outer.
export function localReader<Outer, Inner, A>(
  source: Reader<Inner, A>,
  adapt: (outer: Outer) => Inner,
): Reader<Outer, A> {
  return (outer) => source(adapt(outer));
}
```

These functions are written using **function values** and **closures**:

- `ofReader` creates a computation that always returns the given value.
- `mapReader` transforms the **result** without changing the environment.
- `flatMapReader` allows the next step to construct **a new Reader** based on the previous step's result, then runs that new Reader with the **same environment**.
- `askReader` and `asksReader` read all or part of the environment.
- `localReader` adapts the environment for the scope of a single computation.

None of these operations require global variables, mutable objects, or special runtime launch mechanisms.

## 6. `map`: Transform the Result, Keep the Environment

Suppose the environment holds pricing configuration. We want to read the tax rate and convert it into a display string:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

// Assuming Reader, asksReader, and mapReader are already defined.
const readVatRate = asksReader(
  (config: PricingConfig) => config.vatRate,
);

const vatLabel = mapReader(
  readVatRate,
  (rate) => "VAT: " + Math.round(rate * 100) + "%",
);

const environment: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

console.log(vatLabel(environment)); // "VAT: 10%"
```

`mapReader` can be interpreted by type:

\[
\operatorname{map}:
\operatorname{Reader}(R,A)
\times (A\to B)
\to\operatorname{Reader}(R,B)
\]

It **does not** change how the environment is read; it only applies `A → B` to the value produced by the source Reader.

If the transformation only needs one piece of data from the environment, `asksReader` is often shorter than writing `askReader` followed by `mapReader`:

```ts
const vatLabelDirect = asksReader(
  (config: PricingConfig) =>
    "VAT: " + Math.round(config.vatRate * 100) + "%",
);
```

This is an example of picking an API matching intent. Not every step needs to be expressed as a long combinator chain.

## 7. `flatMap`: Previous Step's Result Affects the Next Step

This is where **Monad** has its clearest significance. Given a `Reader` computation returning `A`, if from `A` we can construct another `Reader` returning `B`, `flatMapReader` combines them into a single `Reader`:

\[
\operatorname{flatMap}:
\operatorname{Reader}(R,A)
\times (A\to\operatorname{Reader}(R,B))
\to\operatorname{Reader}(R,B)
\]

The next step may need both simultaneously:

- **The result of the previous step**.
- **The same environment `R`** supplied to the entire computation.

Cost calculation example:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

type Invoice = Readonly<{
  subtotalVnd: number;
  taxVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

// Assuming the Reader helpers from section 5 are used.
function invoiceFor(subtotalVnd: number): Reader<PricingConfig, Invoice> {
  const tax = asksReader(
    (config: PricingConfig) =>
      Math.round(subtotalVnd * config.vatRate),
  );

  return flatMapReader(tax, (taxVnd) =>
    mapReader(askReader<PricingConfig>(), (config): Invoice => {
      const shippingVnd =
        subtotalVnd >= config.freeShippingThresholdVnd
          ? 0
          : config.standardShippingFeeVnd;

      return {
        subtotalVnd,
        taxVnd,
        shippingVnd,
        totalVnd: subtotalVnd + taxVnd + shippingVnd,
      };
    }),
  );
}

const config: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

console.log(invoiceFor(200_000)(config));
// {
//   subtotalVnd: 200000,
//   taxVnd: 20000,
//   shippingVnd: 30000,
//   totalVnd: 250000
// }
```

**Observation:** `flatMapReader` automatically passes the **same `config`** to the tax-calculating Reader and the invoice-building Reader. Inside the callback, `taxVnd` arrives from the previous result; the environment remains available via `askReader`.

### Why Not Just Use `map`?

If `mapReader`'s callback returns **a `Reader`**, the type becomes nested:

\[
\operatorname{Reader}(R,\operatorname{Reader}(R,B))
\]

`flatMapReader` executes and flattens one context layer, returning:

\[
\operatorname{Reader}(R,B)
\]

This is the general difference between `map` and `flatMap` across many Monads like Option, Result, and List. With Reader, the context layer is a **function taking an environment**, rather than a wrapper object with a mandatory `map` method.

### Avoid Roundabout Expression

The example above illustrates `flatMap`. For simple rules, this version can be easier to read:

```ts
const invoiceSimple = (subtotalVnd: number): Reader<PricingConfig, Invoice> =>
  (config) => {
    const taxVnd = Math.round(subtotalVnd * config.vatRate);
    const shippingVnd =
      subtotalVnd >= config.freeShippingThresholdVnd
        ? 0
        : config.standardShippingFeeVnd;

    return {
      subtotalVnd,
      taxVnd,
      shippingVnd,
      totalVnd: subtotalVnd + taxVnd + shippingVnd,
    };
  };
```

Both fit the Reader model. Use `flatMap` when composing dependent steps brings clear benefits—such as steps coming from multiple modules, needing reuse, or needing independent replacement.

## 8. `ask` and `asks`: Reading Only the Needed Part of the Environment

`askReader` returns the environment, while `asksReader` retrieves only the needed information:

```ts
type Environment = Readonly<{
  appName: string;
  locale: string;
  featureFlags: Readonly<{
    showDiscounts: boolean;
  }>;
}>;

const all = askReader<Environment>();
const locale = asksReader(
  (env: Environment) => env.locale,
);
const canShowDiscounts = asksReader(
  (env: Environment) => env.featureFlags.showDiscounts,
);

const env: Environment = {
  appName: "Learning Platform",
  locale: "vi-VN",
  featureFlags: { showDiscounts: true },
};

console.log(all(env).appName);          // "Learning Platform"
console.log(locale(env));               // "vi-VN"
console.log(canShowDiscounts(env));     // true
```

Why is `asksReader` useful?

- Extracts named, typed, reusable configuration.
- Shows which fields a computation actually needs.
- Easy to test with a mock configuration.
- Reduces repeating long property accesses across many functions.

However, if you have to create dozens of Readers just to read properties that appear once, accessing `env.locale` directly inside a Reader function can be simpler to understand.

## 9. `local`: Swapping the Environment for a Scope Without Mutating the Original Config

A feature might need a **temporary configuration**: using another language when generating an email, applying a special tax rate for testing, or choosing a different namespace when generating a report.

`localReader` lets you create a new Reader from an existing Reader by transforming the environment **before running the original Reader**.

```ts
type LanguageConfig = Readonly<{
  locale: string;
  prefix: string;
}>;

const greet = asksReader(
  (env: LanguageConfig) =>
    env.prefix + " (" + env.locale + ")",
);

const original: LanguageConfig = {
  locale: "vi-VN",
  prefix: "Xin chào",
};

const englishGreeting = localReader(
  greet,
  (env: LanguageConfig): LanguageConfig => ({
    ...env,
    locale: "en-US",
    prefix: "Hello",
  }),
);

console.log(greet(original));            // "Xin chào (vi-VN)"
console.log(englishGreeting(original));   // "Hello (en-US)"
console.log(original.locale);             // "vi-VN"
```

This approach creates a **new environment object** for that specific computation branch. The `original` object remains unchanged; other Reader computations continue receiving the original environment when called with `original`.

### Adapting a Large Environment for a Small Reader

`localReader` is also used to **narrow dependency interfaces**:

```ts
type MailConfig = Readonly<{
  fromAddress: string;
}>;

type AppEnvironment = Readonly<{
  mail: MailConfig;
  appName: string;
  releaseVersion: string;
}>;

const getSender: Reader<MailConfig, string> =
  (mail) => mail.fromAddress;

const senderFromApp: Reader<AppEnvironment, string> =
  localReader(getSender, (env: AppEnvironment) => env.mail);

const appEnv: AppEnvironment = {
  mail: { fromAddress: "noreply@example.test" },
  appName: "Learning Platform",
  releaseVersion: "1.0",
};

console.log(senderFromApp(appEnv)); // "noreply@example.test"
```

The `getSender` function only depends on `MailConfig`, even though the application has more configuration. This helps modules keep **narrow dependency contracts**, instead of pulling the entire large environment object into every feature.

## 10. `Reader` with Dependency Injection

**Dependency Injection (DI)** is the technique of supplying dependencies from outside rather than letting a feature create or look them up itself. `Reader` is a functional-style way of expressing DI.

Suppose we want to display an order. The feature needs:

- A display-prefix configuration.
- A function to find an order by ID.
- A currency formatting function.

```ts
type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

type OrderDependencies = Readonly<{
  findById: (id: string) => Order | undefined;
  formatAmount: (amountVnd: number) => string;
}>;

type AppEnvironment = Readonly<{
  labelPrefix: string;
  dependencies: OrderDependencies;
}>;

type Reader<R, A> = (environment: R) => A;

function orderLabelFor(id: string): Reader<AppEnvironment, string | undefined> {
  return (env) => {
    const order = env.dependencies.findById(id);

    if (order === undefined) {
      return undefined;
    }

    return env.labelPrefix + order.id
      + ": " + env.dependencies.formatAmount(order.totalVnd);
  };
}
```

At the application boundary, create the real environment:

```ts
const orders: readonly Order[] = [
  { id: "A01", totalVnd: 125_000 },
  { id: "A02", totalVnd: 90_000 },
];

const application: AppEnvironment = {
  labelPrefix: "Đơn ",
  dependencies: {
    findById: (id) => orders.find((order) => order.id === id),
    formatAmount: (n) => n.toLocaleString("vi-VN") + " đ",
  },
};

const label = orderLabelFor("A01")(application);
// "Đơn A01: 125.000 đ"
```

In tests, swap the environment with a small predictable version:

```ts
const fakeEnvironment: AppEnvironment = {
  labelPrefix: "TEST-",
  dependencies: {
    findById: (id) =>
      id === "X" ? { id: "X", totalVnd: 1_000 } : undefined,
    formatAmount: (amount) => String(amount) + " VND",
  },
};

console.log(orderLabelFor("X")(fakeEnvironment));
// "TEST-X: 1000 VND"

console.log(orderLabelFor("missing")(fakeEnvironment));
// undefined
```

**Valuable point:** No need to read real config, hit a real database, or mutate global variables to test display formatting. `Reader` makes passing dependencies explicit through the type system.

However, because `findById` is **a function passed in from outside**, `Reader` **does not automatically prove** it is pure. If the real version accesses a database, results can depend on external state and trigger I/O. Effects, errors, and asynchrony must be modeled under separate contracts.

## 11. `Reader` and the Monad Laws

`Reader` can be regarded as a Monad when equipped with a context-lifting operation (`ofReader`) and dependent-step composition (`flatMapReader`) obeying appropriate laws.

Let:

\[
\operatorname{pure}(a) = \lambda r.a
\]

and:

\[
(m \mathbin{>>=} f)(r)=f(m(r))(r)
\]

where `m: Reader<R,A>` and `f: A → Reader<R,B>`. The symbol `>>=` denotes `flatMap`/`bind`.

### 11.1. Left Identity

\[
\operatorname{flatMap}(\operatorname{pure}(a), f)=f(a)
\]

When run with the same environment `r`:

\[
\begin{aligned}
\operatorname{flatMap}(\operatorname{pure}(a),f)(r)
&=f(\operatorname{pure}(a)(r))(r)\\
&=f(a)(r).
\end{aligned}
\]

This means lifting a value `a` into a `Reader` and immediately passing it to step `f` is equivalent to calling `f(a)`.

### 11.2. Right Identity

\[
\operatorname{flatMap}(m,\operatorname{pure})=m
\]

With environment `r`:

\[
\begin{aligned}
\operatorname{flatMap}(m,\operatorname{pure})(r)
&=\operatorname{pure}(m(r))(r)\\
&=m(r).
\end{aligned}
\]

After a `Reader` computation, merely wrapping the result back into `Reader` does not alter the observable value.

### 11.3. Associativity

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
=
\operatorname{flatMap}
\bigl(m,\ a\mapsto\operatorname{flatMap}(f(a),g)\bigr)
\]

Both sides, when run with `r`, yield:

\[
g\bigl(f(m(r))(r)\bigr)(r).
\]

This allows regrouping sequential steps without changing the logic of individual steps, because **every step receives the same environment `r`**.

### Conditions for Applying the Laws

These equations concern **value equivalence of functions**: given the same environment input, two Readers produce equivalent results. To use them as behavior-preserving refactorings, computations in the model must be sufficiently pure and well-defined.

If inner functions log, read mutable state, or throw exceptions, regrouping may change evaluation counts or order under certain transformations. Monad laws should not be treated as a blanket license to reorder arbitrary I/O.

## 12. Where Does `Reader` Differ from `State`, `Writer`, `Option`, and `Result`?

Several Monad contexts may look similar because they all have `map` and `flatMap`, yet each context expresses **a different need**.

| Context | Simplified model | Primary responsibility |
| --- | --- | --- |
| **Reader** | `R → A` | Read a shared environment without re-passing it at every step |
| **State** | `S → (A, S)` | Thread a value **and a new state** across steps |
| **Writer** | `(A, W)`, with a combiner for `W` | Accumulate auxiliary info such as pure logs |
| **Option** | `Some(A) / None` | Presence or absence of a value |
| **Result** | `Ok(A) / Err(E)` | Success or failure with error data |
| **ReaderTask** | `R → Promise<A>` | Read environment then perform an asynchronous computation |

An example showing the difference:

- With `Reader`, two steps reading `config.locale` both receive the same value from the supplied environment, unless we explicitly apply `local`.
- With `State`, the first step can update the state, and the second step receives the updated state.
- With `Result`, if an earlier step fails, the next step can be skipped and the error forwarded.
- With `Writer`, the result is accompanied by an accumulated record combined according to a defined rule.

These types can be **combined** when the problem genuinely requires it—for example, read-only dependencies plus an error path. Yet not every stacking of two structures automatically yields a new Monad without its own rules.

## 13. Pure `Reader` and I/O: Limits of "Read-Only Dependencies"

An easy point of confusion is: **an interface that prevents mutating configuration does not mean the program creates no side effects**.

```ts
type Env = Readonly<{
  now: () => number;
  log: (message: string) => void;
}>;

type Reader<R, A> = (environment: R) => A;

const reportTime: Reader<Env, string> = (env) => {
  const time = env.now();       // Reading clock: result changes.
  env.log("Đã đọc giờ");        // Logging: side effect.
  return String(time);
};
```

The `Env` object has `readonly` properties, yet `now()` and `log()` remain executable functions. Similarly, a database connection allowing only `SELECT` still performs I/O and can fail or return data that changes over time.

Therefore, when saying `Reader` represents **read-only configuration and dependencies**, understand that:

1. `Reader` **does not thread a new state** like `State`.
2. An environment contract can be designed to disallow updating configuration fields.
3. The **purity** of the computation still depends on the nature of the functions and data used by `Reader`.
4. Execution timing, errors, cancellation, and I/O must be explicitly modeled if the environment supplies external services.

Good practice is to keep the **pure computational core** as explicit functions taking data; at the program boundary, `Reader` helps supply configuration and dependency ports.

### `Readonly` Is Not Deep Freeze

```ts
type Config = Readonly<{
  options: { locale: string };
}>;

const cfg: Config = {
  options: { locale: "vi-VN" },
};

// cfg.options = { locale: "en-US" }; // TypeScript reports an error.
cfg.options.locale = "en-US"; // Nested properties can still be mutated.
```

To restrict deeper in the type system, mark nested types `readonly` or use corresponding immutable data models. Even then, TypeScript types are erased at runtime, so runtime immutability is a separate requirement.

## 14. `ReaderTask`: Asynchronous Data-Reading Dependencies

In practice, many dependencies provide data asynchronously: reading config files, loading user info, or querying services. If a dependency function returns a `Promise`, a simple model can be used:

```ts
type ReaderTask<R, A> = (environment: R) => Promise<A>;

function mapReaderTask<R, A, B>(
  source: ReaderTask<R, A>,
  transform: (value: A) => B,
): ReaderTask<R, B> {
  return async (env) => transform(await source(env));
}

function flatMapReaderTask<R, A, B>(
  source: ReaderTask<R, A>,
  next: (value: A) => ReaderTask<R, B>,
): ReaderTask<R, B> {
  return async (env) => next(await source(env))(env);
}
```

`ReaderTask<R,A>` **is merely a name for a Promise-returning function**. This declaration does not automatically supply a library for error handling, task cancellation, or concurrency limits.

### Example: Looking Up a User and Formatting the Result

```ts
type User = Readonly<{
  id: string;
  name: string;
}>;

type UserEnvironment = Readonly<{
  labelPrefix: string;
  findUserById: (id: string) => Promise<User | undefined>;
}>;

type ReaderTask<R, A> = (environment: R) => Promise<A>;

function userLabelFor(
  id: string,
): ReaderTask<UserEnvironment, string | undefined> {
  return async (env) => {
    const user = await env.findUserById(id);
    return user === undefined
      ? undefined
      : env.labelPrefix + user.name;
  };
}

const fakeEnvironment: UserEnvironment = {
  labelPrefix: "Người dùng: ",
  findUserById: async (id) =>
    id === "u1" ? { id: "u1", name: "Minh" } : undefined,
};

const label = await userLabelFor("u1")(fakeEnvironment);
// "Người dùng: Minh"
```

**Start timing:** Merely creating `userLabelFor("u1")` does not call `findUserById`. Asynchronous work starts when running the `ReaderTask` function with `(fakeEnvironment)`.

`ReaderTask` separates **building a computation dependent on an environment** from **supplying the environment and starting it**. Even so, once a `Promise` is created, it has typically already started work; omitting `await` does not mean the work is cancelled.

### Errors, Cancellation, and Timeouts

For a computation that actually makes network calls, the `Promise` can reject. When errors need to be brought into the type system, you can use:

\[
R \to Promise<Result<A,E>>
\]

or a library with appropriate `Reader + Task + Either` abstractions. However, this increases the number of context layers and learning cost; choose it only when clarity of error handling, composition, and testing actually improves.

Task cancellation requires API support, such as passing an `AbortSignal` inside the environment or execution parameters; one cannot assume `ReaderTask` or `Promise` has built-in cancellation.

## 15. Narrow Environments Make Modules Easier to Maintain

A risk of `Reader` is creating an overly large environment:

```ts
type Everything = Readonly<{
  db: unknown;
  mailer: unknown;
  logger: unknown;
  cache: unknown;
  search: unknown;
  locale: string;
  payment: unknown;
  featureFlags: unknown;
}>;
```

If every `Reader` accepts `Everything`, modules can quietly depend on arbitrary fields, making actual dependencies hard to determine. This design easily degrades into a **service locator** hidden behind a type.

Better: define small configurations tailored to each need:

```ts
type LocaleEnv = Readonly<{ locale: string }>;
type TaxEnv = Readonly<{ vatRate: number }>;

type AppEnv = Readonly<{
  locale: string;
  pricing: TaxEnv;
  applicationName: string;
}>;

const language: Reader<LocaleEnv, string> =
  (env) => env.locale;

const taxRate: Reader<TaxEnv, number> =
  (env) => env.vatRate;

// Adapt narrow Readers into the application environment at the boundary.
const appLanguage: Reader<AppEnv, string> =
  localReader(language, (app: AppEnv) => ({ locale: app.locale }));

const appTaxRate: Reader<AppEnv, number> =
  localReader(taxRate, (app: AppEnv) => app.pricing);
```

**Benefit:** Reading the signature `Reader<TaxEnv, number>` tells you immediately that the computation only needs `vatRate`. Tests can pass a tiny object, modules have bounded dependencies, and the overall application structure can evolve without exposing every detail.

For a large system, you can build the needed ways of combining environments; still, prefer clear types and small operations over a highly complex type-level abstraction layer.

## 16. Costs and Trade-offs of Using `Reader`

`Reader` fits when **multiple composed steps share an environment**, yet not every function needs to be represented as a `Reader`.

| Situation | Usually suitable approach | Reason |
| --- | --- | --- |
| One function needs one configuration parameter | Pass parameter directly | Easiest to read, fewest abstraction layers |
| Many functions share configuration and need step composition | `Reader` or named closures | Can use the same environment across all steps |
| Feature depends on a service needing fakes in tests | Pass dependency interface / `Reader` | Dependencies are explicit and swappable |
| Each step must update state for the next step | `State` or explicit new-state passing | `Reader` does not carry updated state |
| Need typed failure and skipping next steps | `Result` / `Either`, optionally combined with `Reader` | `Reader` alone does not model errors |
| Need asynchronous network tasks | `ReaderTask` or dependency-taking function returning `Promise` | Explicitly shows when environment is provided and work runs |
| Need logging or strictly ordered operations | Explicit effects at boundary | `Readonly` does not control I/O |
| Small app with only a few functions | Plain functions, objects, and simple DI | Avoid cognitive overhead of combinators |

Some practical costs to weigh:

- **Indirection:** You must remember that `f(x)` returns a function waiting for `env`; errors might only surface when running the computation.
- **Extra function layers:** `map`/`flatMap` can make code longer than a simple `(env) => ...`.
- **Type boundaries:** TypeScript lacks direct higher-kinded types; writing a generic typeclass system for all Monads can introduce heavy boilerplate.
- **Environment bloat:** An oversized environment obscures real dependency relationships.
- **Side effects:** Putting services into the environment does not control service calls or guarantee repeatable results.
- **Performance:** Closures and nested call layers have overhead; usually negligible, yet worth measuring on hot paths.

`Reader` can reduce **repetitive parameter passing** in a large computation, but can also make answering "what does this function actually need?" harder if the environment is poorly designed.

## 17. Workflow for Adopting `Reader` in a Codebase

When introducing `Reader` into part of an application, proceed step by step:

**Step 1 — Identify repeated config/dependencies.** Which functions take the same group of parameters, or quietly access global variables?

**Step 2 — Separate the business core into pure functions.** For example, tax and shipping calculations should accept numbers and resolved config; if possible, they should not perform I/O.

**Step 3 — Declare narrow environments.** Include only the properties and dependency ports the feature needs; mark `readonly` appropriately.

**Step 4 — Start with simple `Reader` functions.** Write `(env) => result` before considering `flatMap` or libraries.

**Step 5 — Add combinators only when composition demands them.** `asks` suits config access; `map` transforms results; `flatMap` applies when the next step depends on the previous result and still needs the environment; `local` swaps or adapts the environment for a scope.

**Step 6 — Run `Reader` at the boundary.** Supply the real environment at the entry point or orchestration layer; in tests, supply fakes.

**Step 7 — Verify the behavior of dependency ports.** If there is I/O, exceptions, `Promise`, timeouts, or cancellation, add corresponding models and operational handling.

**Step 8 — Evaluate clarity and cost.** If readers must step through too many layers to understand a simple calculation, keeping ordinary parameter passing may be better.

### Data Flow Illustration

```mermaid
flowchart TB
  A["Application bootstrap layer"] --> B["Configuration and dependencies"]
  C["Create Reader for business logic"] --> D["Compose Reader"]
  D --> E["Run Reader with environment"]
  B --> E
  E --> F["Value or asynchronous result"]
  G["Test suite"] --> H["Fake environment"]
  H --> E
```

The key point is that **the same computation** can run against a production environment or a test environment. This helps control dependencies without altering business formulas.

## 18. Exercises and Suggested Answers

### Exercise 1 — Identifying the `Reader` Type

Given:

```ts
type Config = { locale: string; retries: number };

const showLocale = (config: Config): string => config.locale;
```

What `Reader` type can `showLocale` be viewed as? What does calling `showLocale` with an environment mean?

**Answer:** `Reader<Config, string>`. The function takes a `Config` environment and returns a locale string. Running the `Reader` is simply calling `showLocale(config)`.

### Exercise 2 — `map` Without Changing the Environment

Given a `Reader` reading the VAT rate:

```ts
const vatRate: Reader<{ vatRate: number }, number> =
  (env) => env.vatRate;
```

Write a new `Reader` returning the percentage as a string using `mapReader`.

**Reference answer:**

```ts
const vatLabel = mapReader(
  vatRate,
  (rate) => String(Math.round(rate * 100)) + "%",
);

console.log(vatLabel({ vatRate: 0.10 })); // "10%"
```

The environment still has type `{ vatRate: number }`; only the result type changes from `number` to `string`.

### Exercise 3 — `flatMap` and Shared Environment

`flatMapReader(source, next)` calls `source` with environment `env1` and then calls the `Reader` produced by `next` with `env2`. Does this match the `Reader` Monad definition? Which environment should be used?

**Answer:** In the standard `Reader` Monad, **both steps use the same environment**. With `flatMapReader` as defined, both receive the single `env` supplied by the caller. Silently switching to another environment can alter semantics and is no longer the stated `Reader` `bind`.

### Exercise 4 — `local` and Test Configuration

Given a `Reader` reading `locale`, where the initial environment is `{ locale: "vi-VN" }`. Create another `Reader` that always uses `"en-US"` without mutating the original object.

**Reference answer:**

```ts
const locale: Reader<{ locale: string }, string> =
  (env) => env.locale;

const english = localReader(
  locale,
  (env: { locale: string }) => ({ ...env, locale: "en-US" }),
);

const original = { locale: "vi-VN" };

console.log(locale(original));  // "vi-VN"
console.log(english(original)); // "en-US"
console.log(original.locale);   // "vi-VN"
```

### Exercise 5 — `Readonly` and Side Effects

An environment has type `Readonly<{ fetchUser: (id: string) => Promise<User> }>`. Is calling `fetchUser` inside a `Reader` guaranteed to be a pure computation just because the `fetchUser` property is marked `readonly`?

**Answer:** No. `readonly` restricts property reassignment at the type level; the function itself can read the network, throw errors, mutate a cache, or return different data over time. In this case, consider `ReaderTask` and appropriate error/cancellation contracts.

### Exercise 6 — Checking the Monad Laws

Suppose `m: Reader<R,A>` and `f: A → Reader<R,B>`. Why is `flatMapReader(ofReader(a), f)` equivalent to `f(a)`?

**Answer:** For every environment `r`, `ofReader(a)(r) = a`; by the definition of `flatMapReader`, the result is `f(a)(r)`. The two Readers are equivalent as functions by their observed results in the pure model.

### Exercise 7 — Choosing the Right Tool

There is a function taking two numbers and returning their sum, using no configuration. A team proposes forcing it to return `Reader<AppEnvironment, number>` for "architectural uniformity." Should you do that?

**Suggested answer:** Usually no. A direct, pure `add(a,b)` function is enough. You can lift a value into `Reader` with `ofReader` when combining into a `Reader` pipeline, but do not force every function to carry an environment it does not need.

### Exercise 8 — Starting the Task Only After Supplying the Environment

Given `loadUser: ReaderTask<Env, User>`. When merely declaring `const job = loadUser;`, has the task started yet? When does it start?

**Answer:** Not yet, if `loadUser` is just a constructed function not yet invoked. The task starts when calling `job(env)` (the service port itself might behave differently if resources were created earlier elsewhere). Once a `Promise` is created, do not assume omitting `await` cancels the task.

## 19. Key Takeaways

**`Reader` is a way to represent an environment-dependent computation as a function `R → A`.** It is especially useful when many steps share configuration and read-only dependencies, while the caller wants to **choose the environment at the application boundary**. The operations `ask`, `asks`, `map`, `flatMap`, and `local` let you read, transform, compose, and scope environments under clear laws.

`Reader` does not automatically prove functions pure, make data immutable at runtime, or handle errors or I/O for the programmer. When asynchronous tasks are involved, `ReaderTask<R,A> = R → Promise<A>` helps express both the environment and start timing, though errors and cancellation still require dedicated contracts. Start from plain functions, introduce `Reader` when it makes **dependencies clearer, computations easier to compose, and testing simpler**; keep environments small and choose code that maintainers can read directly.
