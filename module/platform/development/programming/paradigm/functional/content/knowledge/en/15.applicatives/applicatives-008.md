# Data Independence and Why Applicative Does Not Guarantee Parallel Execution

In functional programming, **Applicative** helps combine multiple computations whose structure is known in advance. We can describe producing a result from several inputs sitting in contexts like `Option`, `Validation`, `IO`, or asynchronous tasks without **needing to decide the next step based on the return value of the previous step**.

This is often stated concisely as "Applicative computations are independent." Yet that statement is easily misunderstood as: **using Applicative means the computations run in parallel**. Those are two very different concepts:

- **Independence in choosing computations:** the program can determine upfront which computations need to run, without reading one computation's result before selecting another.
- **Concurrent or parallel execution:** the runtime, library, and environment decide when to start computations, whether they overlap in time, or whether they genuinely run across multiple CPU cores.

Applicative primarily addresses **computation structure and combination rules**. It **makes no commitments about scheduling, thread allocation, I/O ordering, or hardware parallelism**. Separating these concepts is essential when designing data validation flows, reading from multiple services, aggregating results, and handling side effects.

## Learning Objectives

After this lesson, you will be able to:

1. Articulate the difference between independence in **data flow**, **side effects**, and **execution schedule**.
2. Explain `pure`, `map`, `ap`, and `liftA2`, and recognize Applicative structure in examples.
3. Distinguish cases where the set of computations is known upfront from cases where a later step genuinely depends on an earlier result.
4. Write both a **sequential** and a **concurrent** task combination from the same data diagram.
5. Accurately analyze the behavior of `Promise.all`, eager Promises, async I/O, and CPU-bound work.
6. Understand why Applicative enables collecting multiple input validation errors without requiring parallel execution.
7. Weigh effect ordering, shared state, errors, task cancellation, concurrency limits, and purity when choosing an execution strategy.

## 1. Applicative describes combining values in context

Given a contextual structure `F<A>`, **Functor** provides mapping a plain function:

\[
\mathrm{map} : (A \to B) \to F(A) \to F(B).
\]

**Applicative** additionally provides a way to put a value into the context and apply **a function also inside the context**:

\[
\begin{aligned}
\mathrm{pure}&: A \to F(A),\\
\mathrm{ap}&: F(A \to B) \to F(A) \to F(B).
\end{aligned}
\]

In Haskell, `ap` is usually written as the `<*>` operator, and `pure` is a method of the `Applicative` typeclass. In functional-style code, a familiar expression is:

```haskell
pure makeUser <*> validateName rawName <*> validateAge rawAge
```

`makeUser` is a curried two-parameter function, and `validateName` and `validateAge` produce values in the same validation context. Looking at the expression, we **know both validation checks upfront**; we do not need to see what the name check returns to know how to construct the age check.

A convenient operation defined from `map` and `ap` is `liftA2`:

\[
\mathrm{liftA2} : (A \to B \to C)
\to F(A) \to F(B) \to F(C).
\]

`liftA2(combine, fa, fb)` means: combine two contextual values using `combine`, while respecting the rules of context `F`. **How the context executes the computations** is part of the concrete implementation, not something deduced solely from the type of `liftA2`.

### Example with `Option`: combining potentially missing values

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

const some = <T>(value: T): Option<T> => ({ tag: 'some', value });
const none = <T>(): Option<T> => ({ tag: 'none' });

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === 'some'
    ? some(f(option.value))
    : none();
}

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === 'none') return none();
  if (wrappedValue.tag === 'none') return none();
  return some(wrappedFunction.value(wrappedValue.value));
}

const makeLabel = (name: string) => (age: number) =>
  name + ' (' + age + ')';

const name: Option<string> = some('An');
const age: Option<number> = some(25);

const label = apOption(
  mapOption(name, makeLabel),
  age,
);

// { tag: 'some', value: 'An (25)' }
```

Here `name` and `age` are already `Option` values. `apOption` combines them without knowing anything about I/O, threads, or Promises. The `Option` context represents **presence or absence of a value** and requires no parallel execution whatsoever.

**Key distinction:** an operation having the signature of `ap` or `liftA2` is not enough to guarantee a true Applicative; implementations must also satisfy the **Applicative laws** (identity, composition, homomorphism, and interchange under appropriate equivalence). Those laws allow refactoring expressions while preserving context semantics, not promises about execution scheduling.

## 2. What kind of "independence" are we talking about?

Consider an application building a user profile from three existing inputs:

```text
rawName ---------> validateName ---------+
                                         |
rawAge ----------> validateAge ----------+--> makeProfile
                                         |
rawEmail --------> validateEmail --------+
```

`validateAge(rawAge)` does not need to know which name `validateName(rawName)` returns in order to **specify the age check**. Likewise, `validateEmail(rawEmail)` is predetermined. We can describe the whole validation structure from the start.

Another case:

```text
userId ------> getUser
                  |
                  v
             user.address -----> getShippingFee
```

Here, to know the **argument to `getShippingFee`**, we must wait for `getUser` to return the address. This is a **true value dependency**: the second computation is constructed or parameterized from the first computation's result. The standard representation is a dependent chain using `flatMap`/`bind` (Monad), or sequential `await`.

| Scenario | Steps known upfront? | Depends on previous step's value? |
| --- | --- | --- |
| Validating existing name, age, email | Yes | No, for choosing each check |
| Reading UI config and reading independent catalog list | Yes | No, if the two calls do not need each other's results |
| Fetching user to get address for shipping fee calculation | Not completely | Yes |
| Fetching token before calling an API requiring that token | Not completely | Yes |
| Two operations writing to the same database table | Possibly yes | Possibly has **state/effect** dependency, even without passing return values directly |

**Distinguish three layers:**

1. **Data dependency:** is result `A` used to construct or decide `B`?
2. **Effect dependency:** do steps read/write a shared database, file, mutable variable, lock, or external resource?
3. **Schedule overlap capability:** does the runtime support and allow two tasks to progress during the same time window?

Applicative typically expresses **Layer 1**: the shape of the program is known before result values are known. That **does not rule out** Layer 2 dependencies and **does not determine** Layer 3.

## 3. Why data independence does not mean parallel

Two computations may not consume each other's outputs, yet an executor can still choose to run them **sequentially**:

```ts
type Task<A> = () => Promise<A>;

function liftA2Sequential<A, B, C>(
  combine: (a: A, b: B) => C,
  taskA: Task<A>,
  taskB: Task<B>,
): Task<C> {
  return async () => {
    const a = await taskA();
    const b = await taskB();
    return combine(a, b);
  };
}
```

Notice `taskB` is passed as an **asynchronous thunk** `() => Promise<B>`. This combinator does not read `a` to choose `taskB`: **the structure is predetermined**. However, the implementation deliberately **starts `taskB()` only after `taskA()` completes**.

With the exact same interface and input tasks, we can choose an overlapping execution implementation:

```ts
function liftA2Concurrent<A, B, C>(
  combine: (a: A, b: B) => C,
  taskA: Task<A>,
  taskB: Task<B>,
): Task<C> {
  return async () => {
    const promiseA = taskA();
    const promiseB = taskB();

    const [a, b] = await Promise.all([promiseA, promiseB]);
    return combine(a, b);
  };
}
```

In this version, both `taskA()` and `taskB()` are **started before awaiting** completion of both, assuming they follow the contract of returning a Promise without throwing synchronously upon invocation. If a function might throw synchronously, we must wrap/convert errors appropriately before applying the "start both" policy.

These are **two different execution policies for the same idea of combining statically shaped computations**. The type signature of the combinator does not force the runtime to pick the second policy.

### Illustration with two independent tasks

```ts
const getCurrencyRate: Task<number> = async () => {
  // Mock: could be replaced by a real service call.
  return 25000;
};

const getCatalogCount: Task<number> = async () => {
  return 120;
};

const toDashboard = (rate: number, count: number) => ({
  exchangeRate: rate,
  productCount: count,
});

const sequentialDashboard = liftA2Sequential(
  toDashboard,
  getCurrencyRate,
  getCatalogCount,
);

const concurrentDashboard = liftA2Concurrent(
  toDashboard,
  getCurrencyRate,
  getCatalogCount,
);

// Same result shape:
// { exchangeRate: 25000, productCount: 120 }
// But different task scheduling.
```

In this mock example where both tasks complete immediately, do not infer real-world runtime gains. For independent I/O with substantial latency, starting both before `await` can reduce latency; however, it **does not automatically create multi-core CPU parallelism**.

## 4. Same Applicative abstraction, different effect semantics

Applicative is an abstract class/interface, not a single data type. An `<*>` operation on one context can carry different semantics from `<*>` on another context:

| Context | Typical meaning of combination | What happens when combining? |
| --- | --- | --- |
| `Option` / `Maybe` | Value may be missing | Returns combined value when all inputs exist; none if missing |
| Fail-fast `Either<Error, A>` | Success value or error | Typically returns one error according to combination order |
| `Validation<Errors, A>` | Collect independent validation errors | Can **accumulate multiple errors** if errors have a suitable combiner |
| `List` | Multiple possible results | In the common Applicative version, combines to produce value combinations |
| Sequential `IO` | Program containing I/O operations | May run effects in a specified order |
| `Task` with concurrent policy | Predescribed async program | May start multiple tasks before awaiting all |

**Applicative does not force every context to use the same execution strategy.** You must read the **implementation** and effect contract of the library in use.

An important point in Haskell systems: expressing two tasks with `Applicative IO` **does not by default turn them into two parallel threads**. Scheduling and concurrency require an appropriate mechanism, such as a library or wrapper type with explicit concurrent/parallel semantics.

Conversely, in TypeScript, `Promise.all` is a coordination tool for multiple Promises; it does not mean every Applicative structure in the JavaScript ecosystem runs in parallel.

## 5. Applicative can accumulate errors without running in parallel

A notable benefit of Applicative is **validating multiple independent input fields and collecting all errors**. This depends on how the error-combining operation is defined, not on multithreading.

We define a `Validation<E, A>` type:

```ts
type Validation<E, A> =
  | Readonly<{ tag: 'valid'; value: A }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

const valid = <E, A>(value: A): Validation<E, A> => ({
  tag: 'valid',
  value,
});

const invalid = <E, A>(error: E): Validation<E, A> => ({
  tag: 'invalid',
  errors: [error],
});

function liftA2Validation<E, A, B, C>(
  combine: (a: A, b: B) => C,
  valueA: Validation<E, A>,
  valueB: Validation<E, B>,
): Validation<E, C> {
  if (valueA.tag === 'invalid' && valueB.tag === 'invalid') {
    return {
      tag: 'invalid',
      errors: [...valueA.errors, ...valueB.errors],
    };
  }

  if (valueA.tag === 'invalid') {
    return { tag: 'invalid', errors: valueA.errors };
  }

  if (valueB.tag === 'invalid') {
    return { tag: 'invalid', errors: valueB.errors };
  }

  return {
    tag: 'valid',
    value: combine(valueA.value, valueB.value),
  };
}
```

In this snippet, error data is combined via **list concatenation**. List concatenation is associative and has the empty list as identity; this is an appropriate **Monoid** for error accumulation, provided error order is preserved consistently.

We write two pure validation checks:

```ts
function checkName(raw: string): Validation<string, string> {
  const name = raw.trim();
  return name.length > 0
    ? valid<string, string>(name)
    : invalid<string, string>('Name cannot be empty');
}

function checkAge(raw: string): Validation<string, number> {
  const age = Number(raw);
  return Number.isInteger(age) && age >= 18 && age <= 120
    ? valid<string, number>(age)
    : invalid<string, number>('Age must be an integer from 18 to 120');
}

type Profile = Readonly<{ name: string; age: number }>;

function validateProfile(
  rawName: string,
  rawAge: string,
): Validation<string, Profile> {
  const nameV = checkName(rawName);
  const ageV = checkAge(rawAge);

  return liftA2Validation(
    (name, age): Profile => ({ name, age }),
    nameV,
    ageV,
  );
}

validateProfile('', 'abc');
// {
//   tag: 'invalid',
//   errors: [
//     'Name cannot be empty',
//     'Age must be an integer from 18 to 120'
//   ]
// }

validateProfile('An', '25');
// { tag: 'valid', value: { name: 'An', age: 25 } }
```

**There is no Promise, thread, or concurrency mechanism here.** `checkName` and `checkAge` can run sequentially on a single thread. What gives Applicative its value is **the rule combining two predetermined validation results** and **accumulating errors** when both fail.

This differs from fail-fast `Either` or `Result` typically composed with `flatMap`: a later step may not run when an earlier step fails. Both have valid use cases:

- **Collecting multiple errors** when users need to fix several form fields in one pass.
- **Fail-fast** when a later step makes no sense if the earlier step failed, such as parsing an identifier before looking up the corresponding resource.

**Correctness note:** if the age check **actually requires** the normalized name as input to determine its rule, we no longer have two structurally data-independent checks. Express that dependency explicitly rather than forcing it into `liftA2`.

## 6. Distinguishing Applicative and Monad by dependency shape

A simplified illustration of the two patterns:

**Applicative:**

```text
input
 ├── computationA(input) ──┐
 └── computationB(input) ──┼── combine(a, b)
```

**Monad / bind:**

```text
input ── computationA ── a ── chooseComputationB(a) ── b
```

In Applicative, computations are **specified before knowing the results**. In Monad, `a` can decide **what the next computation is**, including the number and kind of operations to perform.

For instance, this TypeScript example has a genuine dependency:

```ts
type User = Readonly<{ id: string; address: string }>;

async function shippingQuote(
  userId: string,
  getUser: (id: string) => Promise<User>,
  getShippingFee: (address: string) => Promise<number>,
): Promise<number> {
  const user = await getUser(userId);
  return getShippingFee(user.address);
}
```

We cannot start `getShippingFee(user.address)` before having `user.address`, unless the address is already known from an independent source. Therefore, simply using `Promise.all` for these two calls violates the data flow.

However, **Monad does not forbid concurrency**: within a Monadic program, one can still construct a group of independent tasks and coordinate them concurrently with an appropriate mechanism. The ability to express dynamic dependencies and execution policy are two orthogonal dimensions.

## 7. The nature of `Promise.all` in JavaScript

A common example:

```ts
const userPromise = fetchUser();
const configPromise = fetchConfig();

const [user, config] = await Promise.all([
  userPromise,
  configPromise,
]);
```

`fetchUser()` and `fetchConfig()` were **already called** before `Promise.all` runs. For functions that start I/O immediately upon invocation, the operations have already begun and can overlap in time.

**`Promise.all` is not a command that spawns CPU threads.** It returns a Promise tracking the results of the input values/Promises; if all inputs fulfill, it returns an array of results in input order. When I/O operations start is typically decided by **the call that creates the Promise**.

### 7.1. Difference in where `await` is placed

Two programs have the same output on success but different start schedules:

```ts
// Sequential: start B only after A has completed.
async function sequential(): Promise<[number, number]> {
  const a = await fetchA();
  const b = await fetchB();
  return [a, b];
}

// Can overlap: start both before awaiting.
async function overlapping(): Promise<[number, number]> {
  const aPromise = fetchA();
  const bPromise = fetchB();
  return Promise.all([aPromise, bPromise]);
}
```

If `fetchA` and `fetchB` are I/O-producing functions that do not need each other's results, the second approach can reduce total wait time. Yet that depends on the backend service, connection limits, infrastructure load, and how the two functions are implemented.

### 7.2. `Promise.all` fails fast, but does not auto-cancel other work

If one input Promise rejects, the combined Promise rejects with that reason without **waiting** for the other Promises to settle before rejecting. However:

- Already-started operations **do not stop automatically** just because the combined Promise rejected.
- Side effects of the other operations may continue to occur.
- If I/O cancellation is desired, you must use an API-provided cancellation mechanism such as `AbortController` when operations support `AbortSignal`.
- If you need to collect the fulfillment/rejection status of **all** tasks, consider `Promise.allSettled` and aggregate according to your own policy.

Nor does `Promise.allSettled` automatically turn errors into a domain-meaningful `Validation` structure. The program must decide how to attribute errors to tasks, how to combine them, and what result to return.

### 7.3. "Concurrent" is not necessarily "parallel"

Two network requests can wait **concurrently** for responses on the event loop, yet CPU-bound JavaScript callbacks do not automatically run across multiple cores just by being wrapped in Promises:

```ts
function expensiveCalculation(n: number): number {
  let total = 0;
  for (let i = 0; i < n; i++) total += i;
  return total;
}

async function cpuTask(n: number): Promise<number> {
  return expensiveCalculation(n);
}

// Both async functions still run the synchronous CPU loop
// when called on the current JavaScript thread.
const tasks = [cpuTask(1_000_000), cpuTask(1_000_000)];
const [a, b] = await Promise.all(tasks);
```

Both computations in `cpuTask` finish their CPU work **before** the function returns its Promise; `Promise.all` merely receives already-settled Promises. True multi-core CPU execution requires appropriate infrastructure such as worker threads, Web Workers, or separate processes (depending on the environment).

Therefore, we must distinguish:

- **Applicative:** structure for combining computations.
- **Concurrency:** operations that can make overlapping progress over time.
- **Parallelism:** computations genuinely executing simultaneously on distinct processing resources.

None of these three concepts automatically implies the other two in full.

## 8. Even structurally independent computations can have effect conflicts

Suppose two operations do not need each other's return value to start:

```ts
let counter = 0;

const incrementA = async (): Promise<number> => {
  const oldValue = counter;
  await Promise.resolve();
  counter = oldValue + 1;
  return counter;
};

const incrementB = async (): Promise<number> => {
  const oldValue = counter;
  await Promise.resolve();
  counter = oldValue + 1;
  return counter;
};

counter = 0;
await Promise.all([incrementA(), incrementB()]);
console.log(counter); // 1 under the illustrated execution schedule
```

Both operations **read the same old value before yielding via `await`**, then both write `oldValue + 1`. The result in this example is `1`, not `2`, due to a *lost update*. Even though the program can state both tasks before knowing any results, they are **not independent with respect to shared state**.

Execution order can also matter even without data races:

```ts
const events: string[] = [];

const first = async () => {
  events.push('start A');
  await Promise.resolve();
  events.push('end A');
};

const second = async () => {
  events.push('start B');
  await Promise.resolve();
  events.push('end B');
};

await Promise.all([first(), second()]);
// Possible trace: start A, start B, end A, end B
```

If the application requires `end A` to occur before `start B`, we need **synchronization or sequential execution**, regardless of whether the two functions can be written in an Applicative expression.

Real-world examples are often more complex: two operations updating the same database, acquiring locks, consuming API rate quotas, or creating financial transactions. In these cases, we must examine **effect independence**, transaction boundaries, race conditions, and consistency—not merely whether the functions pass return values to each other.

## 9. Applicative laws do not dictate an execution schedule

A proper Applicative must obey algebraic laws. In Haskell notation, the four classic laws are usually written as:

```haskell
pure id <*> v = v

pure (.) <*> u <*> v <*> w = u <*> (v <*> w)

pure f <*> pure x = pure (f x)

u <*> pure y = pure ($ y) <*> u
```

They are commonly called **identity**, **composition**, **homomorphism**, and **interchange**, respectively. The laws specify equivalences between **Applicative expressions under the semantics of the structure**:

- The identity law states that mapping the identity function does not change meaning.
- The composition law allows grouping/regrouping function applications consistently.
- The homomorphism law relates applying two pure values to the pure result.
- The interchange law relates applying a contextual function to a pure value in two corresponding ways.

**No law says "must spawn a thread for each operand."** The laws are constraints on the **meaning of results or modeled effects**, whereas choosing sequential, concurrent, or parallel execution belongs to the semantics of the concrete data type and executor.

When a library defines an Applicative with ordered effects, replacing it with concurrent execution can alter logs, error timing, service call counts, or read values. Therefore, one cannot arbitrarily assume "same `<*>` signature" means two execution modes are **completely equivalent across all effects**.

In libraries that explicitly support a *parallel applicative*, concurrent execution is an **additional choice of the execution context**, which must be documented in the library's contract.

## 10. Static independence enables optimization, but optimization needs preconditions

Knowing the computation graph upfront can bring several benefits:

1. **Ahead-of-time analysis:** determine the number of steps and expected resources needed.
2. **Aggregating multiple results:** e.g., combining three validators without waiting for one validator before knowing the next.
3. **Conditional optimization:** batching, caching, scheduling, or distributing computations where semantics allow.
4. **Separating logic and coordination:** describe *what to compute* in a pure structure, while the executor decides *when and how to compute it*.

However, performance cannot be deduced from the diagram shape alone. For example:

| Condition | Impact on concurrent execution |
| --- | --- |
| Two independent queries, service has capacity for multiple requests | Can reduce wait time |
| Two requests together exceed connection/API rate limits | May be queued or rejected |
| CPU tasks running on a single JavaScript thread | Does not create multi-core parallelism from `Promise.all` alone |
| Operations mutating shared state | Risk of conflicts or altered effect ordering |
| One operation genuinely needs the other's result | Must respect data dependency |
| Very large dataset, launching all tasks at once | Can put heavy pressure on memory, sockets, and resources |

With many independent tasks, **concurrency limits** are often more important than launching everything at once. For instance, an application allows at most five active network requests at a time; the appropriate implementation uses a bounded queue, even though the Applicative structure still describes the entire set of jobs upfront.

## 11. Architecture example: building a dashboard from two sources

Suppose a dashboard screen needs to display user info and system statistics. Both calls are known from the start and do not need each other's results:

```ts
type UserSummary = Readonly<{ displayName: string }>;
type SystemStats = Readonly<{ activeUsers: number }>;
type Dashboard = Readonly<{
  title: string;
  online: number;
}>;

const toDashboard = (
  user: UserSummary,
  stats: SystemStats,
): Dashboard => ({
  title: 'Hello ' + user.displayName,
  online: stats.activeUsers,
});

type Api = Readonly<{
  loadUser: () => Promise<UserSummary>;
  loadStats: () => Promise<SystemStats>;
}>;

async function buildDashboardSequential(api: Api): Promise<Dashboard> {
  const user = await api.loadUser();
  const stats = await api.loadStats();
  return toDashboard(user, stats);
}

async function buildDashboardConcurrent(api: Api): Promise<Dashboard> {
  const userPromise = api.loadUser();
  const statsPromise = api.loadStats();
  const [user, stats] = await Promise.all([userPromise, statsPromise]);
  return toDashboard(user, stats);
}
```

**Pure computation** lives in `toDashboard`: taking two available values and creating a new value. The two `buildDashboard...` functions decide the I/O policy.

When reading this code, answer two separate questions:

- **Can the two jobs be described as data-independent?** Yes: `loadUser` and `loadStats` are predetermined and do not use each other's results.
- **Should they run concurrently?** It depends on the API contract, load limits, latency, consistency requirements, and error handling.

If `loadStats` reads global state that must match the exact same data version returned by `loadUser`, calling them concurrently **may not guarantee a consistent snapshot**. In that case, a snapshot/transaction mechanism or a server endpoint guaranteeing a consistent version is required—not simply changing `await`.

### Separating description from execution

We can also lift the two calls into `Task` and choose an interpreter:

```ts
function makeDashboardTask(api: Api): Task<Dashboard> {
  return liftA2Sequential(
    toDashboard,
    api.loadUser,
    api.loadStats,
  );
}

function makeConcurrentDashboardTask(api: Api): Task<Dashboard> {
  return liftA2Concurrent(
    toDashboard,
    api.loadUser,
    api.loadStats,
  );
}
```

The goal here is to show that **the coordination choice can be encapsulated** while keeping the dashboard construction formula unchanged. This is not yet a full generic Applicative library with law proofs; a real library must clarify effect semantics, exceptions, and appropriate law tests.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Applicative means parallel execution." | Applicative describes combination and computation structure; parallel execution is an execution choice. |
| "No result dependency means no dependency at all." | Two computations can still share state, resources, effect ordering, or transaction requirements. |
| "`Promise.all` starts all tasks." | For standard eager Promises, tasks usually start when the Promise-creating function is called, before `Promise.all`. |
| "Two `async` functions automatically run CPU work on two cores." | `async`/`await` does not allocate worker threads by itself. |
| "Applicative always collects all errors." | The `Validation` context is designed to accumulate errors; `Option` or fail-fast `Either` behave differently. |
| "Combining two tasks with `liftA2` means they are safe to run concurrently." | Must examine effects, infrastructure load, errors, cancellation, ordering, and consistency. |
| "Monad cannot express concurrent operations." | Monad expresses dynamic dependencies; concurrency can still be introduced via an appropriate mechanism. |
| "When `Promise.all` rejects, remaining operations stop." | `Promise.all` does not automatically cancel already-started Promises or I/O. |
| "You can switch from sequential to concurrent without re-evaluating semantics." | Timing and order of side effects may differ, leading to different observable outcomes. |

## 13. Self-practice

### Exercise 1 — classifying dependencies

For each pair of operations, indicate whether **the second computation needs the value returned by the first**:

1. Validating email format and validating password length from user input.
2. Loading user profile, extracting the region code from the profile, and looking up shipping fee.
3. Reading CPU metrics and reading RAM capacity from two independent APIs.
4. Writing inventory and sending a notification that must reference the inventory write's transaction ID.

**Suggested answers:** (1) no; (2) yes; (3) no, assuming the two APIs are truly independent; (4) yes, because the notification needs the transaction ID. For (1) and (3), even without **output** dependency, one must check for effect or resource conflicts before deciding to run concurrently.

### Exercise 2 — Is Applicative parallel?

Given two predetermined tasks `taskA` and `taskB` that do not need each other's results, does `liftA2Sequential(f, taskA, taskB)` fit the Applicative pattern? Does it run concurrently?

**Answer:** the two-task structure and combining function are known upfront, so it fits the **Applicative combination pattern**. However, the `liftA2Sequential` implementation calls `taskB` **after** `taskA` completes, so it does not run concurrently. Confirming the entire structure is truly a proper Applicative instance also requires checking the corresponding laws under task semantics.

### Exercise 3 — validating data with two errors

Call `validateProfile('', 'abc')` with the `Validation` implementation from Section 5. How many error messages are returned? Are two threads needed to obtain them?

**Answer:** there are **two** messages: empty name and invalid age. Two threads are not needed; the error-accumulation mechanism lives in `liftA2Validation` and error-list concatenation.

### Exercise 4 — what happens to a failing Promise?

Two calls `fetchA()` and `fetchB()` have started and are passed to `Promise.all`. `fetchA` rejects before `fetchB` finishes. Is `fetchB` automatically canceled?

**Answer:** no. The combined Promise rejects on error, yet `fetchB` may still be running. Cancellation requires an API-provided mechanism; to collect outcomes of all tasks, `Promise.allSettled` can be used according to requirements.

### Exercise 5 — spotting state dependencies

Given two operations both performing `counter = counter + 1` via read, `await`, write-back. Do they use each other's results? Is it safe to run them overlapping?

**Answer:** they do not need each other's **return value** to start, yet they depend on **the same mutable state**. Overlapping execution can cause a *lost update*, as in Section 8. Synchronization, transactions, or safe update designs are needed.

### Exercise 6 — choosing a coordination model

You need to generate a report from three independent I/O data sources. Each source incurs network latency, and the service limits active requests to at most two concurrent calls. Should you run all with a single `Promise.all` or use a concurrency limit?

**Suggested answer:** the three-computation structure can be described in Applicative style since it is known upfront. However, you need a **coordinator limiting concurrency to at most two active requests** to respect the service constraint; for example, launch two tasks, wait for one to finish, then start the remaining task. Error handling, retries, and result ordering must also be specified.

## 14. Design principles when using Applicative

When considering Applicative in real-world software, check in order:

1. **Can all computations be stated completely before knowing their results?** If yes, the Applicative pattern typically expresses the structure cleanly.
2. **Are computations only data-independent or also effect-independent?** Check databases, files, shared memory, locks, event ordering, and transactions.
3. **What semantics does context `F` have?** `Option`, `Validation`, `IO`, `Task`, and `Promise` have different combination and error-handling behaviors.
4. **Does the library or interpreter promise concurrent execution?** Read the actual contract; do not infer from `ap` or `liftA2` signatures.
5. **If overlapping, when do tasks start and how do they stop?** For Promises, distinguish function call time, `await` time, rejection, and cancellation.
6. **Should concurrency be bounded?** Evaluate latency, CPU, memory, connection pools, rate limits, and downstream service pressure.
7. **Can pure computation be separated from I/O?** Model data combination with pure functions, leaving scheduling and error handling to the coordination layer.

In functional-style programs, **Applicative is especially valuable because it exposes the structure of predetermined computations**. That structure creates opportunities for optimization or scheduling, yet **parallel execution occurs only when the effect interpreter and runtime environment actually support, permit, and choose it**. Keeping these two concepts separate lets us leverage Applicative's strengths without misreasoning about latency, side-effect ordering, or system correctness.
