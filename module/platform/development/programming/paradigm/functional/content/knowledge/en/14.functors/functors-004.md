# Mapping Over Lists, Optional Values, and Failable Results

In **FUNCTIONAL_PROGRAMMING**, a recurring need is transforming data with a function while **preserving the context** that contains the data. A list holds multiple elements, an optional value may be present or absent, and a computation result may succeed or carry error information. All three can support the **map** operation: when an appropriate value is present, apply the transformation function; at the same time, preserve the rules of the enclosing structure.

This lesson belongs to the **Functor** chapter and focuses on three concrete mapping forms: **lists (List/Array)**, **optional values (Option)**, and **failable results (Result)**. Through them, we build intuition for Functor as a language model, connecting it to higher-order functions, immutable data, purity, function composition, and algebraic laws. We will also see when **map** is sufficient, when **flatMap** is required, and what trade-offs arise when applying functional style to real TypeScript code.

## Learning Objectives

After this lesson, you will be able to:

1. Describe **map** as a transformation from **A** to **B** while preserving the context shape **F**.
2. Use **Array.map**, and write **mapOption** and **mapResult** with generic types and easily verifiable examples.
3. Explain why **None** does not invoke the transformation function and why **Err** is propagated without being replaced by a success value.
4. State the two Functor laws—**identity** and **composition**—and test them across the three structures.
5. Distinguish map from **filter, flatMap, error handling**, and performing side effects.
6. Choose the appropriate data context for a business workflow, identifying edge cases and implementation costs.

## 1. Why Does the Same Kind of Transformation Appear in Many Contexts?

Suppose we have a pure function that turns a product quantity into a label:

~~~ts
const quantityLabel = (quantity: number): string =>
  quantity + " items";
~~~

We may need to apply that function to three kinds of data:

- **List:** there are 0, 1, or many quantities; each quantity needs to become a label.
- **Optional value:** the quantity may not be known yet; if missing, preserve the missing state.
- **Failable result:** the quantity was parsed successfully, or parsing failed with a reason; if failed, preserve the error.

What they have in common is not the number operation itself, but **how the function is brought inside the context** to act on the value part.

| Context | Input example | Result when mapping quantityLabel | What is preserved |
| --- | --- | --- | --- |
| Array | [2, 5] | ["2 items", "5 items"] | List shape, element positions, and count |
| Option | Some(2) | Some("2 items") | Some/None state |
| Option | None | None | Absence |
| Result | Ok(2) | Ok("2 items") | Success state |
| Result | Err("Invalid data") | Err("Invalid data") | Error state and error details |

The conceptual signature of map is:

~~~text
map : F<A> × (A -> B) -> F<B>
~~~

Here **F** is not a data-processing function; it denotes the **shape of the structure containing the value**, such as Array, Option, or Result with its error type held fixed. **A -> B** is the function transforming the inner value. The result changes the value part from A to B while keeping **the same structure shape F**.

Not every API named map is a valid Functor. Beyond the type signature, the mapping must also satisfy **two laws**, which we analyze in section 6.

## 2. Mapping Over Lists: Array.map

### 2.1. Applying a Function to Each Element

JavaScript/TypeScript already provides **Array.prototype.map**:

~~~ts
const quantities = [2, 5, 1];

const labels = quantities.map(
  quantity => quantity + " items",
);

console.log(labels);
// ["2 items", "5 items", "1 items"]
console.log(quantities);
// [2, 5, 1] — the source array still holds its original values.
~~~

For a normal array of present elements, map calls the transformation function on each element in turn and builds a result array. The function takes **element A** and returns **element B**; the number of positions in the array is preserved.

~~~text
[A1, A2, A3] --map(f)--> [f(A1), f(A2), f(A3)]

[]           --map(f)--> []
~~~

This differs from **filter**: filter decides which elements are kept, so it can produce an array with fewer elements. Map expresses an **element transformation**.

### 2.2. Map Is a Higher-Order Function

~~~ts
type Product = Readonly<{
  sku: string;
  unitPrice: number;
}>;

const products: readonly Product[] = [
  { sku: "A", unitPrice: 120 },
  { sku: "B", unitPrice: 80 },
];

const skus = products.map(product => product.sku);
// ["A", "B"]

const displayPrices = products.map(
  product => product.unitPrice + " currency units",
);
// ["120 currency units", "80 currency units"]
~~~

The map function takes **another function** as an argument, making it a **higher-order function**. The same data source can be mapped through different functions without rewriting the traversal loop.

### 2.3. Guarantees and Limitations

Array.map creates a new array; however, if the callback mutates an argument object or an external variable, that operation still causes side effects. **Map does not automatically turn a side-effectful callback into a pure computation**.

~~~ts
const mutable = [{ count: 1 }];

const mapped = mutable.map(item => {
  item.count += 1; // Mutates the object inside the original array.
  return item.count;
});

console.log(mapped);           // [2]
console.log(mutable[0].count); // 2: source data has been mutated.
~~~

Additionally, Array.map handles **sparse arrays** according to JavaScript rules: empty slots do not trigger the callback and remain empty slots in the resulting array. The model "calls the function exactly N times" holds only when N elements are actually present.

For an array with N present elements, the callback is invoked N times, typically costing **O(N)** plus callback cost and memory for the result array. If you do not need to keep a new array, consider an appropriate traversal or fold instead.

## 3. Mapping Over Optional Values: Option

A list can hold multiple values, whereas **Option<A>** expresses **a single value of type A that may be present or absent**. In this model there are two branches:

~~~text
Option<A> = Some(A) | None
~~~

This is a *sum type*, also called a *discriminated union* in TypeScript when each variant has a distinguishing tag field.

### 3.1. Self-Contained Option Implementation

~~~ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<T>(value: T): Option<T> {
  return { tag: "some", value };
}

function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none;
}
~~~

If **Some(value)**, mapOption calls transform once and wraps the result in **Some**. If **None**, it returns None **without calling transform**.

~~~ts
const knownQuantity = some(3);
const missingQuantity: Option<number> = none;

const knownLabel = mapOption(
  knownQuantity,
  n => n + " items",
);
// { tag: "some", value: "3 items" }

const missingLabel = mapOption(
  missingQuantity,
  n => n + " items",
);
// { tag: "none" }
~~~

This pattern represents "data not yet available" without placing null checks at every transformation step. However, at the **display or business boundary**, we still need to handle the None branch explicitly.

### 3.2. None Differs from Values That Look Empty

Some(0), Some(false), Some(""), and even Some(undefined) are all **Some** if the programmer explicitly constructs them that way. **None** is a distinct variant:

~~~ts
const zero = some(0);
const blank = some("");
const explicitUndefined = some(undefined);

console.log(mapOption(zero, n => n + 1));
// Some(1)

console.log(mapOption(blank, s => s.length));
// Some(0)

console.log(explicitUndefined.tag); // "some"
~~~

Do not use **if (value)** to decide between Some and None: it will mistake 0, false, and empty strings for missing values.

If you need to convert nullable inputs to Option, define the rule explicitly:

~~~ts
function fromNullable<T>(
  value: T | null | undefined,
): Option<T> {
  return value == null ? none : some(value);
}

fromNullable(null);      // None
fromNullable(undefined); // None
fromNullable(0);         // Some(0)
fromNullable("");        // Some("")
~~~

The **value == null** check here is intentional: in JavaScript, it checks both null and undefined without catching other falsy values.

### 3.3. Business Example: Optional Promo Code

~~~ts
type Cart = Readonly<{
  id: string;
  couponCode: string | null;
}>;

const cart: Cart = {
  id: "C-001",
  couponCode: " save10 ",
};

const normalizedCoupon: Option<string> = mapOption(
  fromNullable(cart.couponCode),
  code => code.trim().toUpperCase(),
);

console.log(normalizedCoupon);
// Some("SAVE10")
~~~

Suppose couponCode = null; the result is None. If couponCode is a whitespace-only string, this example produces **Some("")** because trim only transforms the value; it **does not decide** whether an empty string is valid. To discard invalid values, you need a validation step or an appropriate context-combining operation, usually **flatMap** or a validator function.

## 4. Mapping Over Failable Results: Result

**Result<E, A>** represents a computation that can **succeed with value A** or **fail with error E**:

~~~text
Result<E, A> = Ok(A) | Err(E)
~~~

Unlike Option, which only states "present or absent," Result also preserves the **reason for failure**. Here E can be a string, error code, error-descriptor object, or a custom error type.

### 4.1. Defining Result and mapResult

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return input.tag === "ok"
    ? ok(transform(input.value))
    : input;
}
~~~

mapResult invokes transform only on an **Ok** value. On **Err**, it keeps the error object unchanged, without turning an error into a success or discarding error information.

~~~ts
const successful: Result<string, number> = ok(4);
const failed: Result<string, number> = err("Missing quantity");

console.log(mapResult(successful, n => n + " items"));
// Ok("4 items")

console.log(mapResult(failed, n => n + " items"));
// Err("Missing quantity")
~~~

Note that type **E remains unchanged** in mapResult; we only transform the success value from A to B. When transforming the error value is desired, a separate function such as **mapError** is needed rather than mixing the two responsibilities.

### 4.2. Example: Parsing Quantity and Formatting

~~~ts
function parsePositiveInteger(raw: string): Result<string, number> {
  if (raw.trim().length === 0) {
    return err("Quantity is empty");
  }

  const number = Number(raw);
  if (!Number.isSafeInteger(number) || number <= 0) {
    return err("Quantity must be a safe positive integer");
  }
  return ok(number);
}

const displayQuantity = (raw: string): Result<string, string> =>
  mapResult(
    parsePositiveInteger(raw),
    quantity => quantity + " items",
  );

console.log(displayQuantity("3"));
// Ok("3 items")

console.log(displayQuantity("abc"));
// Err("Quantity must be a safe positive integer")

console.log(displayQuantity(""));
// Err("Quantity is empty")
~~~

**parsePositiveInteger** in this example accepts certain strings that Number converts to a positive integer, such as "3.0". If business rules require input characters to **consist solely of digits**, string syntax must be checked before calling Number; checking whether the resulting number is an integer is not enough to enforce text formatting.

The final mapResult only converts a **valid quantity** into a label. On failure, it **does not call** the formatting function and passes the error back to the caller.

### 4.3. Map Does Not Automatically Catch Exceptions

~~~ts
const result: Result<string, number> = ok(5);

// This callback will throw an exception when mapResult runs.
// It does NOT automatically convert the exception into Err.
//
// mapResult(result, () => {
//   throw new Error("Unexpected failure");
// });
~~~

Result is a value holding **a represented success result or error**. It does not automatically catch every exception thrown inside a callback. If you need to convert an API's exception into Err, do so at the appropriate boundary using **try/catch**, then feed the Result into the transformation pipeline; distinguish anticipated business failures from programming bugs that should not be swallowed.

## 5. Three Contexts, One Mapping Principle

Observe the same function **f(n) = n × 10** across three data forms:

~~~text
Array:
  [1, 2, 3]  --map(f)--> [10, 20, 30]
  []         --map(f)--> []

Option:
  Some(2)    --map(f)--> Some(20)
  None       --map(f)--> None

Result:
  Ok(2)      --map(f)--> Ok(20)
  Err("X")   --map(f)--> Err("X")
~~~

| Question | Array | Option | Result |
| --- | --- | --- | --- |
| What does the data represent? | Multiple elements | Presence or absence of a value | Success or error |
| When does the callback run? | On present elements | Only on Some | Only on Ok |
| What is preserved? | Order and list shape | Some/None | Ok/Err and the error on Err |
| Can an element have value 0? | Yes | Some(0) | Ok(0) |
| Want to remove/add context branches? | Use filter/flatMap or another operation | Use flatMap or branch check | Use flatMap/error recovery per contract |

The core idea of Functor is **transforming the inside while preserving the enclosing structure**. We can focus on the pure function **A -> B** and let each data type decide **how many values** are transformed and **when to skip** that function.

## 6. The Two Functor Laws

A function of type **F<A> × (A -> B) -> F<B>** is not enough to guarantee that a structure is a true Functor. The map operation must also satisfy two laws: **identity** and **composition**. They enable reasoning about and refactoring pipelines.

### 6.1. Identity Law

If we do not change the inner value, the mapped result must be **equivalent** to the original structure:

~~~text
identity(x) = x

map(context, identity) = context
~~~

Examples:

~~~ts
const identity = <T>(x: T): T => x;

const values = [1, 2];
console.log(values.map(identity));            // [1, 2]
console.log(mapOption(some(7), identity));    // Some(7)
console.log(mapOption(none, identity));       // None
console.log(mapResult(ok(7), identity));      // Ok(7)
console.log(mapResult(err("Bad"), identity)); // Err("Bad")
~~~

Both results are **equivalent in observable value** under the structure's contract; they do not necessarily share the same reference. For example, Array.map always creates a new result array, so **values.map(identity) === values** returns false even though the arrays contain the same elements.

### 6.2. Composition Law

Given two pure functions **f: A -> B** and **g: B -> C**, mapping sequentially with f then g must be equivalent to mapping **once** with the composed function **g ∘ f**:

~~~text
map(map(context, f), g)
    =
map(context, x => g(f(x)))
~~~

Example with lists:

~~~ts
const f = (n: number): number => n + 2;
const g = (n: number): string => "Result: " + (n * 3);

const input = [1, 2, 3];

const twoMaps = input.map(f).map(g);
const oneMap = input.map(n => g(f(n)));

console.log(twoMaps);
// ["Result: 9", "Result: 12", "Result: 15"]
console.log(oneMap);
// ["Result: 9", "Result: 12", "Result: 15"]
~~~

With Option:

~~~ts
const optional: Option<number> = some(4);

const optionTwo = mapOption(mapOption(optional, f), g);
const optionOne = mapOption(optional, x => g(f(x)));
// Both are Some("Result: 18")

const absent: Option<number> = none;
// Both approaches return None and do not call f or g.
~~~

With Result:

~~~ts
const success: Result<string, number> = ok(4);
const failure: Result<string, number> = err("Missing input");

const resultTwo = mapResult(mapResult(success, f), g);
const resultOne = mapResult(success, x => g(f(x)));
// Both are Ok("Result: 18").

const failureTwo = mapResult(mapResult(failure, f), g);
const failureOne = mapResult(failure, x => g(f(x)));
// Both are Err("Missing input").
~~~

These two laws clarify why we can optimize or refactor map steps **when the transformation functions are pure and have stable semantics**. They do **not** mean every refactoring preserves call counts, allocations, log order, error timing, or side effects.

### 6.3. Why Be Careful with Side-Effectful Callbacks?

~~~ts
const seen: number[] = [];
const addOne = (x: number): number => {
  seen.push(x); // Writes to an external variable.
  return x + 1;
};

const double = (x: number): number => {
  seen.push(-x);
  return x * 2;
};

// [1, 2].map(addOne).map(double)
// and [1, 2].map(x => double(addOne(x)))
// may produce the same array of values, yet the write order into seen differs.
~~~

Two separate map calls run addOne on **all elements first**, and then run double on all elements. When fused into one map call, addOne and double run back-to-back per element. With logging or external state, the behavior can differ markedly. **Functor laws are reasoning rules for mapping**, whereas refactoring real programs must account for purity and what is observed.

## 7. How Does Map Differ from flatMap?

Map requires the callback to return only a **value B**. If the callback returns **a context structure F<B>**, map keeps that result inside another context, producing a nested type:

~~~text
map :     F<A> × (A -> B)    -> F<B>
flatMap : F<A> × (A -> F<B>) -> F<B>
~~~

FlatMap both applies the context-returning function and **flattens one layer of the same context** according to that structure's rules. This is an important transition toward Monad-style combinators, though we can see the need immediately through concrete examples.

### 7.1. Lists: Each Element Produces Multiple New Elements

~~~ts
const nested = [1, 2].map(n => [n, n * 10]);
// [[1, 10], [2, 20]]

const flattened = [1, 2].flatMap(n => [n, n * 10]);
// [1, 10, 2, 20]
~~~

**Array.map** keeps the sub-arrays returned by the callback at their corresponding element positions. **Array.flatMap** concatenates the sub-arrays in order into a single result array. If the callback returns an empty array, that element may contribute no result elements.

### 7.2. Option: A Check Can Lose the Value

Suppose a parsing function returns Some only when the string represents a positive integer:

~~~ts
function readPositive(raw: string): Option<number> {
  if (raw.trim() === "") return none;

  const n = Number(raw);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none;
}

const source: Option<string> = some("12");

const nestedOption = mapOption(source, readPositive);
// Option<Option<number>> = Some(Some(12))
~~~

If the goal is **Option<number>**, not Option<Option<number>>, we need flatMap:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

const quantity = flatMapOption(source, readPositive);
// Some(12)

const invalid = flatMapOption(some("xyz"), readPositive);
// None
~~~

From **Some("xyz")**, readPositive returns None. FlatMap properly keeps "no valid result," whereas map returns **Some(None)**—meaning there is still a value, and that value is an empty Option.

### 7.3. Result: The Next Step Can Also Fail

~~~ts
function ensureSmallQuantity(
  quantity: number,
): Result<string, number> {
  return quantity <= 10
    ? ok(quantity)
    : err("Exceeds limit of 10 items");
}

function flatMapResult<E, A, B>(
  input: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

const checked = flatMapResult(
  parsePositiveInteger("12"),
  ensureSmallQuantity,
);
// Err("Exceeds limit of 10 items")

const valid = flatMapResult(
  parsePositiveInteger("3"),
  ensureSmallQuantity,
);
// Ok(3)
~~~

If we used **mapResult(parsePositiveInteger("12"), ensureSmallQuantity)**, we would get **Ok(Err(...))**, because the transformation returns a new Result while map just wraps it inside Ok. FlatMap lets the next step **transition into Err** and return a Result at the same level.

In the example, the functions share the same error type **string**, so flatMapResult can hold E fixed. When steps return errors of different types, the application needs to design a common error type or explicitly unify the error types.

**Key takeaway:** map is for **changing an existing value**; flatMap is for **chaining a step that can change the context itself**, such as missing data, returning multiple elements, or failing.

## 8. Combining Option and Result in a Practical Workflow

An order form has:

- **quantityText**: required and must be a valid quantity; if wrong, we need to know the reason.
- **note**: optional information; a missing note is not an error.

These two requirements have different semantics, so we use **Result** for quantity and **Option** for note.

~~~ts
type OrderInput = Readonly<{
  quantityText: string;
  note: string | null;
}>;

type OrderView = Readonly<{
  quantityLabel: string;
  formattedNote: Option<string>;
}>;

function toOrderView(
  input: OrderInput,
): Result<string, OrderView> {
  return mapResult(
    parsePositiveInteger(input.quantityText),
    quantity => ({
      quantityLabel: quantity + " items",
      formattedNote: mapOption(
        fromNullable(input.note),
        text => text.trim(),
      ),
    }),
  );
}

const firstOrder = toOrderView({
  quantityText: "2",
  note: " Pack carefully ",
});
// Ok({ quantityLabel: "2 items",
//      formattedNote: Some("Pack carefully") })

const secondOrder = toOrderView({
  quantityText: "4",
  note: null,
});
// Ok({ quantityLabel: "4 items",
//      formattedNote: None })

const thirdOrder = toOrderView({
  quantityText: "abc",
  note: null,
});
// Err("Quantity must be a safe positive integer")
~~~

Here **Result<string, OrderView>** represents the success/failure of the overall conversion step. Inside **OrderView**, the **formattedNote** field carries Option because a valid record can still lack a note. There is no need to treat a missing note as an error just to use the same type for every field.

If a whitespace-only note must be treated as **missing**, you can add a separate check or use flatMapOption to return None when text.trim() is empty. If a **note error** message is needed instead of absence, represent that rule with Result rather than silently discarding error information.

## 9. Mapping Across Multiple Context Layers

When one structure sits inside another, transforming the **deep inner value** requires mapping through each layer.

~~~ts
const nestedInput: Result<string, Option<number>> =
  ok(some(10));

const mappedNested = mapResult(
  nestedInput,
  optional => mapOption(optional, value => value * 2),
);

// Result<string, Option<number>>
// = Ok(Some(20))
~~~

Path of the transformation:

~~~mermaid
flowchart LR
    A["Result: Ok"] --> B["Option: Some"]
    B --> C["Number 10"]
    C -->|"Doubling function"| D["Number 20"]
    D --> E["Option: Some"]
    E --> F["Result: Ok"]
~~~

If the outer layer is Err, mapResult does not run the inner function. If the outer layer is Ok but the inner Option is None, mapOption does not run the doubling function. Thus, the rule "only transform data that exists and is valid" is cleanly distributed across each layer.

For this reason, multiple data types having a map operation **does not mean** they are always interchangeable. A Result containing an Option can distinguish **error**, **success with missing data**, and **success with data**; swapping the order or flattening contexts requires an explicit conversion rule.

## 10. Testing the Laws and Catching Mistakes

The identity and composition laws can be checked with deterministic examples or **property-based testing** across many inputs. The following example illustrates comparing results on **simple values**:

~~~ts
const addThree = (x: number): number => x + 3;
const toText = (x: number): string => "Number " + x;
const id = <T>(value: T): T => value;

function sameSimpleValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

const samples: readonly Option<number>[] = [
  none,
  some(0),
  some(5),
];

for (const item of samples) {
  // Identity
  console.assert(
    sameSimpleValue(mapOption(item, id), item),
  );

  // Composition
  console.assert(
    sameSimpleValue(
      mapOption(mapOption(item, addThree), toText),
      mapOption(item, x => toText(addThree(x))),
    ),
  );
}
~~~

To test **Result**, test **both Ok and Err**; to test **Array**, test **empty, single-element, and multi-element arrays**. The same test pattern can be applied using their respective map functions.

This is an illustrative test, **not a mathematical proof**. JSON.stringify is not a general equality relation: it is unsuitable for all object types, Maps, Sets, functions, cyclic references, or cases where distinct data representations must be distinguished. In real test suites, use a **structural and semantic comparator** suited to the data type.

### 10.1. Incorrect Implementations to Avoid

**Mistake 1: turning None into a default value directly inside map.**

~~~ts
// Incorrect Option map semantics:
function badMapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
  fallback: B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : some(fallback); // None is turned into Some.
}
~~~

The result of **mapOption(None, identity)** must be None under the identity law. Supplying a fallback value is a **different** operation needing a different name and contract (such as getOrElse or UI-boundary handling).

**Mistake 2: swallowing errors or turning Err into Ok.** A mapResult that silently replaces Err with a default value both loses the error reason and can violate the identity law. To recover from errors, use a dedicated API that clearly expresses the recovery policy.

**Mistake 3: using map to perform side effects.** If you only want to log or update state, map allocates an often unnecessary result structure and makes subsequent transformations harder to reason about.

**Mistake 4: confusing map and flatMap.** If a callback returns a new Option or Result, map preserves the nesting; choose flatMap when continuing a computation within the **same kind of context**.

**Mistake 5: equating Array map with lazy evaluation.** In JavaScript, Array.map runs the callback immediately when called on an existing array. Only a generator with a custom map defers processing each element; that is a different evaluation strategy, not a universal property of the word "map."

## 11. Design Trade-offs

| Aspect | Benefit of map/Functor | Consideration |
| --- | --- | --- |
| Readability | Transformation functions focus on values A → B | Too many context layers can make types hard to read |
| Reusability | One pure function works across Array, Option, and Result | Each structure still needs its own mapping helper |
| Correctness | Keeps None and Err explicit throughout the pipeline | Missing/error branches still need handling at boundaries |
| Testing | Identity/composition laws provide testable properties | TypeScript types do not automatically prove the laws |
| Performance | Eliminates repetitive manual loops | Array map allocates a new array; chained maps create intermediate arrays |
| Side effects | Encourages separating pure transformations | Callbacks can still mutate external data or throw exceptions |
| Data types | Option and Result surface state in the type | API boundary conversions require clear policies |

A pipeline like **items.map(f).map(g)** is often readable because each step has a clear meaning. With very large datasets, a fused map **items.map(x => g(f(x)))** can avoid intermediate arrays **if f and g are pure** and error/execution-order behavior does not require otherwise. Iterators/generators can also be used to defer result generation if the application consumes items incrementally.

Using Option or Result does not automatically guarantee performance or safety. It clarifies state within type contracts; the program still needs to manage mutable data, I/O errors, and business rules beyond the scope of map.

## 12. Practice Exercises

### Exercise 1 — Identifying map Results

Given **f(x) = x + 1**, predict:

1. Array.map on [2, 4] and [].
2. mapOption on Some(2), Some(0), and None.
3. mapResult on Ok(2) and Err("Invalid").

Explain in which cases f is called and in which it is not.

### Exercise 2 — Writing mapOption and mapResult

Rewrite both functions using **discriminated unions**. Keep the Result error type unchanged when mapping from A to B. Test with a callback converting number to string and ensure **value** is never accessed in the Err branch.

### Exercise 3 — Checking Functor Laws

With f(x) = 2x and g(x) = "Number " + x, test both identity and composition on:

- Array [1, 2, 3], empty array.
- Some(1), None.
- Ok(1), Err("Missing value").

Distinguish **value equality** from **same reference**.

### Exercise 4 — Distinguishing map and flatMap

Given readPositive(raw) returning **Option<number>**, predict the type and result of **mapOption(Some("12"), readPositive)** versus **flatMapOption(Some("12"), readPositive)**. Repeat with "xyz" and explain the difference between Some(None) and None.

### Exercise 5 — Optional Input and Errors

A form has a required **email** and an optional **nickname**. Design a return type that distinguishes:

- Invalid email with a reason.
- Valid email, no nickname.
- Valid email, nickname present and normalized.

Indicate where to use **Option**, **Result**, **map**, and when **flatMap** is needed.

### Exercise 6 — Side Effects and Composition

Two callbacks f and g both log to an external array. Predict the log order of **[1, 2].map(f).map(g)** and **[1, 2].map(x => g(f(x)))**. Why is returning the same values not enough to conclude the two programs are equivalent?

### Suggested Answers

- **Exercise 1:** [3, 5] and []; Some(3), Some(1), None; Ok(3) and Err("Invalid"). The callback runs only on present elements, Some, or Ok.
- **Exercise 2:** mapOption preserves None; mapResult preserves Err and error type E; the callback processes only Some/Ok.
- **Exercise 3:** Mapping identity does not change the context's value; mapping f then g equals mapping g ∘ f by value. A new array or new Some does not need to share the same reference.
- **Exercise 4:** Map produces Some(Some(12)) or Some(None); flatMap produces Some(12) or None. The nested and non-nested types represent different states.
- **Exercise 5:** You can return **Result<EmailError, Profile>**, where Profile contains **nickname: Option<string>**. Email validation can use Result; nickname normalization can use mapOption. If a subsequent validation step can fail, use flatMapResult.
- **Exercise 6:** With two maps, all f calls run before all g calls. With the composed map, each f is followed immediately by g for the same element. External logging causes the side-effect order to differ.

## Key Takeaways

- **Functor** is a model for the ability to **map a function A → B inside F<A> to get F<B>** while preserving the context shape F.
- **Array.map** transforms elements; **mapOption** transforms only Some; **mapResult** transforms only Ok and propagates Err.
- The two required laws are **identity** and **composition**. They help us reason about mappings, especially with pure functions and stable data.
- **Map does not handle errors automatically**, does not eliminate side effects, and does not make computations lazy. When a callback returns a context of the same type, **flatMap** is usually the tool to combine steps.
- Choose **Option** when you only need to express presence/absence; choose **Result** when failure details must be preserved; combine them when business logic needs to distinguish both **missing data** and **errors**.

Once you understand how the same transformation operates across lists, Option, and Result, you will see **Functor** as a unified way to describe transforming values **inside a context**. This provides the foundation for deeper study of composition and contextual computation patterns in functional programming.
