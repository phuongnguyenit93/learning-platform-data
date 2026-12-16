# Designing Input Domains to Represent Valid Conditions

In programming, a function often only makes sense on a **subset** of the values allowed by general-purpose data types. For example: a discount calculation requires a rate from `0` to `100`; taking the first element requires a non-empty list; placing an order requires a positive integer quantity; taking the real square root requires a non-negative input. If we simply write `number -> number` or `string -> Order`, those requirements get buried in `if` checks, comments, exceptions, or caller assumptions.

A key perspective in functional programming is: **validity conditions are not just check statements inside a function; they are part of the input domain model**. When the input domain is described with appropriate types, pure functions can focus on the core transformation while untrusted data is validated at the boundaries.

This lesson is in the **Functions and Expressions** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will examine function domains, input contracts, product and sum types, *refinement* types, *smart constructors*, distinguishing `Option` and `Result`, totality, and organizing pure pipelines. Examples use TypeScript for illustration; the principles apply similarly when designing functions in other languages.

After this lesson, learners will be able to choose between the two designs `A -> Result<B, E>` and `ValidA -> B`, prevent invalid states directly in data structures, and clearly understand the limits of static types: **data coming from the network or users still requires runtime checks**.

## 1. The Domain Is Part of a Function's Meaning

A mathematical function has a **domain** (the accepted input values) and a **codomain** for outputs. We typically write:

\[
f : A \rightarrow B.
\]

However, not every value in a programming data type is a meaningful input for a business computation.

Consider real division:

\[
\operatorname{divide}(a,b)=\frac{a}{b},
\qquad b\neq 0.
\]

If we denote ordinary numbers by `Number`, the signature `divide: Number × Number -> Number` **fails to expose the condition** `b != 0`. Mathematically, the valid domain is:

\[
D=\{(a,b)\in\mathbb{R}^{2}\mid b\neq 0\}.
\]

In software, we have two broad options:

- **Keep the input domain wide**, and describe possible failure in the return type: `divide: Number × Number -> Result<Number, Error>`.
- **Narrow the input domain with a type**, such as `NonZeroDivisor`: `divide: Number × NonZeroDivisor -> Number`.

Neither choice fits everywhere. What matters is that **callers can tell which data the function accepts and how invalid data is handled**.

### Preconditions, Postconditions, and Invariants

| Concept | Meaning | Example |
| --- | --- | --- |
| Precondition | What must hold before execution | Quantity must be an integer from 1 to 99 |
| Postcondition | What is guaranteed upon success | Total is non-negative if all components are non-negative |
| Invariant | What always holds for every valid value of the model | A `CartLine` always has a well-formed SKU and valid quantity |

These conditions are related, yet distinct. We use the **input domain** to express as many preconditions as possible; constructors or sum types to preserve invariants; and tests, reasoning, or the type system to check postconditions.

## 2. Partial Functions and Total Functions

A **partial function** may fail to return a valid value for some inputs of its declared type. For example:

~~~ts
function firstUnsafe<T>(items: readonly T[]): T {
  // Type assertion hides the empty-array case.
  return items[0] as T;
}

const head = firstUnsafe<number>([]);
// head has type number, yet at runtime it is undefined.
~~~

In the empty-array case, `firstUnsafe` violates what readers expect from type `T`. `as T` merely asks TypeScript to trust an assertion; it does not conjure up the missing element.

We can make the computation **total over its domain** in two ways.

**Option 1 — wide input, result includes a missing case:**

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  return items.length === 0
    ? { kind: "none" }
    : { kind: "some", value: items[0]! };
}
~~~

`firstOption` explicitly models the empty case. Here `!` only lets the type checker recognize what we already checked with `length`; correctness still relies on the array not being mutated concurrently while being read.

**Option 2 — accept only non-empty lists:**

~~~ts
type NonEmptyArray<T> = readonly [T, ...T[]];

function headOf<T>(items: NonEmptyArray<T>): T {
  return items[0];
}

const names: NonEmptyArray<string> = ["Lan", "Minh"];
console.log(headOf(names)); // "Lan"

// headOf([]); // Does not match NonEmptyArray<...>.
~~~

In option 2, the "empty array" state is no longer inside the input domain allowed by `headOf`'s signature. However, data must be validated before turning an arbitrary array into `NonEmptyArray<T>`; never cast `[] as unknown as NonEmptyArray<T>` and treat it as proof an element exists.

**Totality in real programs also has limits:** a valid signature does not automatically guarantee a program always terminates or avoids resource errors, stack overflow, runtime errors, or out-of-model failures. Here, we mean that **valid input cases are explicitly defined**, not a proof that every process terminates.

## 3. Why Scattered `if` Checks Are Not Good Domain Design

Consider a function setting order quantity:

~~~ts
function calculateSubtotal(
  unitPriceCents: number,
  quantity: number
): number {
  if (
    !Number.isSafeInteger(unitPriceCents) ||
    unitPriceCents < 0 ||
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 99
  ) {
    throw new Error("Invalid price or quantity data");
  }

  return unitPriceCents * quantity;
}
~~~

The function has checks, yet the type `(number, number) => number` does not say:

- Is `unitPriceCents` a non-negative integer, or in VND, cents, or percent?
- Is `quantity` a positive count, or a delta that can be negative?
- If data is invalid, what error does the function throw?
- Must other business functions **repeat** the exact same checks?

Repeated checks risk **inconsistency**: one function accepts `0`, another rejects it; one place uses `Number.isInteger`, another forgets to check `NaN`.

The domain-oriented approach:

~~~text
Raw data
  string | number | unknown
          |
          | Validate and construct domain values
          v
  UnitPriceCents, Quantity
          |
          | Pure business function
          v
       Subtotal
          |
          | Formatting / I/O
          v
     UI, HTTP, database
~~~

The business core can assume **values have already been properly validated**, instead of re-parsing the same conditions at every step.

## 4. Designing Types by Meaning, Not Just Representation

In TypeScript, many values with different meanings share the `number` representation: price, quantity, age, percentage, duration. If treated identically, callers can accidentally swap arguments:

~~~ts
function subtotalUnsafe(
  priceCents: number,
  quantity: number
): number {
  return priceCents * quantity;
}

// Compiles, yet semantically nonsensical:
subtotalUnsafe(3, 250_000);
~~~

In this example, `3` is quantity and `250_000` is unit price; swapping them still type-checks. A signature using `number` everywhere does not catch the mistake.

For important domains, we can use **named types** and smart constructors. One TypeScript option is *branded types*, where a `number` or `string` is tagged at the **type level** so it is harder to misuse.

### 4.1. Defining Domain Types

~~~ts
declare const quantityBrand: unique symbol;
declare const centsBrand: unique symbol;
declare const skuBrand: unique symbol;

type Quantity = number & {
  readonly [quantityBrand]: "Quantity";
};

type UnitPriceCents = number & {
  readonly [centsBrand]: "UnitPriceCents";
};

type Sku = string & {
  readonly [skuBrand]: "Sku";
};

type DomainError = Readonly<{
  field: string;
  code: string;
  message: string;
}>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
~~~

The three `brand` symbols serve to **distinguish meaning at compile time**, while the runtime representation remains a number or string. They do not run any validation by themselves.

**Note:** `declare const ...: unique symbol` here is used solely to create type tags; the symbols do not need to exist in runtime values. TypeScript erases types when compiling to JavaScript.

### 4.2. Smart Constructors as the Domain's "Gateway"

Instead of letting callers construct `Quantity` directly from `number`, we centralize validation in one function:

~~~ts
function makeQuantity(raw: unknown): Result<Quantity, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 1 ||
    raw > 99
  ) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "INVALID_QUANTITY",
        message: "Quantity must be an integer from 1 to 99"
      }
    };
  }

  return { ok: true, value: raw as Quantity };
}

function makeUnitPriceCents(
  raw: unknown
): Result<UnitPriceCents, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0
  ) {
    return {
      ok: false,
      error: {
        field: "unitPriceCents",
        code: "INVALID_PRICE",
        message: "Unit price must be a non-negative safe integer"
      }
    };
  }

  return { ok: true, value: raw as UnitPriceCents };
}

function makeSku(raw: unknown): Result<Sku, DomainError> {
  if (typeof raw !== "string") {
    return {
      ok: false,
      error: {
        field: "sku",
        code: "INVALID_SKU",
        message: "SKU must be a string"
      }
    };
  }

  const normalized = raw.trim().toUpperCase();

  if (!/^[A-Z0-9-]{3,20}$/.test(normalized)) {
    return {
      ok: false,
      error: {
        field: "sku",
        code: "INVALID_SKU",
        message: "SKU must be 3–20 characters of A–Z, 0–9, or -"
      }
    };
  }

  return { ok: true, value: normalized as Sku };
}
~~~

The `Quantity` domain is a subset of `number`: only safe integers from `1` to `99`. The `UnitPriceCents` domain is non-negative safe integers. `Sku` is a normalized string matching the specified pattern.

The limits `99`, `3–20`, and SKU characters are **illustrative business choices**, not universal standards for every system. What to learn is how to **turn a repeated condition into a named domain concept**.

### 4.3. Business Functions Accept Validated Values

~~~ts
function lineSubtotalCents(
  price: UnitPriceCents,
  quantity: Quantity
): bigint {
  return BigInt(price) * BigInt(quantity);
}
~~~

This function does not need to repeat `Number.isSafeInteger`, `quantity > 0`, or `price >= 0`. Given two inputs constructed per contract, it computes the subtotal using `bigint` so precision is not lost when multiplication exceeds `number`'s safe integer range.

We intentionally return `bigint` and **do not cast back** to `UnitPriceCents`, because "unit price" and "line subtotal" are two different concepts. If the business wants a dedicated `SubtotalCents` type, that result type's domain must be defined and enforced. JavaScript `bigint` also has its own serialization rules: `JSON.stringify` does not support `bigint` by default, so the I/O layer must have a defined conversion scheme.

Usage example:

~~~ts
const price = makeUnitPriceCents(250_000);
const count = makeQuantity(3);

if (price.ok && count.ok) {
  const total = lineSubtotalCents(price.value, count.value);
  console.log(total); // 750000n
}

console.log(makeQuantity(0).ok);     // false
console.log(makeQuantity(3.5).ok);   // false
console.log(makeQuantity(NaN).ok);   // false
console.log(makeQuantity(12).ok);    // true
~~~

A system could use `bigint` from the start to represent monetary amounts instead of restricting to `number`. Choosing numeric types is a decision about domain and resources, not merely syntax.

## 5. Validity Conditions Include Structure and Cross-Field Relationships

Creating valid `Sku` and `Quantity` values only validates individual **fields**. An entity can also have **cross-field** rules.

For example, creating a cart line:

~~~ts
type CartLine = Readonly<{
  sku: Sku;
  quantity: Quantity;
}>;

function makeCartLine(
  sku: Sku,
  quantity: Quantity
): CartLine {
  return { sku, quantity };
}
~~~

In this domain, each field is already verified, so `makeCartLine` can be a simple pure function. However, raw form data cannot call it directly under static typing. We need a **conversion layer**.

### 5.1. Validating Multiple Fields and Accumulating Independent Errors

If each field can fail independently, returning errors for both fields helps users fix a form in one pass.

~~~ts
function parseCartLine(
  rawSku: unknown,
  rawQuantity: unknown
): Result<CartLine, readonly DomainError[]> {
  const sku = makeSku(rawSku);
  const quantity = makeQuantity(rawQuantity);

  if (!sku.ok || !quantity.ok) {
    const errors: DomainError[] = [];
    if (!sku.ok) errors.push(sku.error);
    if (!quantity.ok) errors.push(quantity.error);
    return { ok: false, error: errors };
  }

  // TypeScript narrows both values in the remaining branch
  // because the error case has already returned above.
  return {
    ok: true,
    value: makeCartLine(sku.value, quantity.value)
  };
}

const validLine = parseCartLine(" sku-123 ", 2);
const invalidLine = parseCartLine("!", -1);

console.log(validLine);
// { ok: true, value: { sku: "SKU-123", quantity: 2 } }

console.log(invalidLine);
// { ok: false, error: [SKU error, quantity error] }
~~~

The two checks `makeSku` and `makeQuantity` do not need each other's results. This style of collecting multiple errors relates to **Applicative Validation**: multiple independent checks are executed and their errors combined. The example above uses clear statements instead of building a generic Applicative abstraction.

When one condition **depends** on the result of a prior condition (for example, needing the product category to determine the quantity limit), process in stages: validate the product category first, then run the category-specific check. Never assume every validation check is independent.

### 5.2. Type-Valid Does Not Mean Valid for the Current State

Suppose `quantity = 3` is a valid `Quantity`. Yet the warehouse only has `2` items left, so requesting `3` is **invalid in the current inventory state**.

~~~ts
type Inventory = Readonly<{
  available: number;
}>;

type Reservation = Readonly<{
  remaining: number;
  reserved: Quantity;
}>;

function reserve(
  inventory: Inventory,
  requested: Quantity
): Result<Reservation, DomainError> {
  if (
    !Number.isSafeInteger(inventory.available) ||
    inventory.available < 0
  ) {
    return {
      ok: false,
      error: {
        field: "inventory",
        code: "INVALID_INVENTORY",
        message: "Invalid inventory snapshot"
      }
    };
  }

  if (requested > inventory.available) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "OUT_OF_STOCK",
        message: "Requested quantity exceeds available stock"
      }
    };
  }

  return {
    ok: true,
    value: {
      remaining: inventory.available - requested,
      reserved: requested
    }
  };
}
~~~

`Quantity` proves a condition **independent of inventory state**: a positive integer within bounds. It does not prove "the product is currently in stock." The stock rule depends on an **external snapshot**, so it must be checked during business processing and also requires transactional/concurrency mechanisms when actually deducting inventory.

This is the practical limit of the slogan "make illegal states unrepresentable": we can eliminate many *structural* mismatches, yet we cannot encode every time-varying fact into a simple static type.

## 6. Product Types: Grouping Co-Occurring Conditions

If a computation always requires **both** price and quantity, we can use a *product type*. In TypeScript, an object with multiple required fields is a form of product type:

~~~ts
type PriceRequest = Readonly<{
  unitPrice: UnitPriceCents;
  quantity: Quantity;
}>;

function subtotal(request: PriceRequest): bigint {
  return lineSubtotalCents(
    request.unitPrice,
    request.quantity
  );
}
~~~

The signature `PriceRequest -> bigint` shows the function needs a price–quantity pair with clear field names. This reduces argument-swapping errors and makes it easier to evolve data as requirements grow.

However, do not stuff dozens of **unnecessary** fields into `PriceRequest` and force every function to accept all of them. Good domain design also means **requiring only the exact information needed for the computation**.

## 7. Sum Types: Representing Mutually Exclusive Valid Cases

A common source of bugs is an object containing Boolean flags and multiple optional fields that can contradict each other:

~~~ts
type ShippingBad = {
  isPickup: boolean;
  storeId?: string;
  address?: string;
};

// This structure allows:
// { isPickup: true, address: "..." } without storeId,
// or { isPickup: false } without any address.
~~~

The real problem has **two modes**: store pickup or delivery to an address. We should represent them with a *sum type*, where a value is **one of the valid cases** carrying its corresponding data:

~~~ts
type Pickup = Readonly<{
  kind: "pickup";
  storeId: string;
}>;

type Delivery = Readonly<{
  kind: "delivery";
  address: string;
}>;

type Shipping = Pickup | Delivery;

function describeShipping(shipping: Shipping): string {
  switch (shipping.kind) {
    case "pickup":
      return "Pick up at store " + shipping.storeId;
    case "delivery":
      return "Deliver to " + shipping.address;
  }
}
~~~

In the `pickup` branch, TypeScript knows `storeId` is present; in the `delivery` branch, it knows `address` is present. There is no need to check a set of potentially conflicting flags. For raw data, we still must verify `storeId` or `address` is **non-empty** before constructing `Pickup` or `Delivery`; `string` alone does not guarantee this.

### 7.1. Variant-Dependent Validity Conditions

If delivery requires both an address and a zone code while pickup requires a store code, the model extends cleanly:

~~~ts
type ShippingChoice =
  | Readonly<{
      kind: "pickup";
      storeId: string;
    }>
  | Readonly<{
      kind: "delivery";
      address: string;
      zoneCode: string;
    }>;
~~~

Instead of one type with optional fields `storeId?`, `address?`, `zoneCode?` and tangled cross-field rules, we let **each variant carry its exact required fields**.

Not all invalid states vanish: `address: ""` still satisfies `string`. Therefore, sum types and smart constructors **complement one another** rather than replacing each other.

## 8. Distinguishing Missing Data, Invalid Data, and Valid Inputs

Three situations must be kept separate:

1. **No value provided** as a normal domain case, such as no coupon code entered.
2. **A value was provided but is invalid**, such as a code with forbidden characters.
3. **A valid value**, such as a normalized code.

`Option<T>` fits when there are only two possibilities ("present/absent"). `Result<T,E>` fits when failure causes must be preserved.

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function optionalSku(
  raw: unknown
): Result<Option<Sku>, DomainError> {
  if (raw === null || raw === undefined || raw === "") {
    return {
      ok: true,
      value: { kind: "none" }
    };
  }

  const parsed = makeSku(raw);

  if (!parsed.ok) {
    return { ok: false, error: parsed.error };
  }

  return {
    ok: true,
    value: { kind: "some", value: parsed.value }
  };
}
~~~

In the example, an exact empty string `""` is treated as **no code entered**; meanwhile, a whitespace-only string passes through `makeSku`, gets trimmed, and reports an error. This is an **intentional policy**: if the product wants whitespace-only strings to mean "not entered," it must normalize and state that rule explicitly.

Invalid data **should not silently turn into `none`** if errors need to be shown. If every error is collapsed into "no code," the system cannot distinguish a user who left the field blank from one who entered invalid input.

## 9. Separating Parsing, Validation, and Business Processing

We often see a function that "does everything":

~~~ts
function submitUnsafe(input: any) {
  // Reads input, converts strings to numbers, checks rules,
  // computes totals, calls API, and displays errors in one block.
}
~~~

Functions like this have too many responsibilities and use `any`, allowing bugs to slip past type checking. It is better to split the pipeline clearly:

~~~text
HTTP/Form/JSON
   |
   |  unknown (untrusted)
   v
Parse raw data
   |
   |  Typed structure
   v
Validate and create domain values
   |
   |  Sku, Quantity, UnitPriceCents
   v
Pure domain function
   |
   |  Result<Result value, Business error>
   v
Adapter: persist, log, return HTTP
~~~

### Parsing Differs from Validation

**Parsing** turns syntax into structured data: from string `"12"` to number `12`; from JSON to an object with properly typed fields. **Validation** checks domain rules: is quantity an integer from `1` to `99`, is the SKU supported? In practice, the two steps can be combined in a domain parser as long as the contract is clear.

~~~ts
function parseQuantityText(
  raw: unknown
): Result<Quantity, DomainError> {
  if (typeof raw !== "string" || !/^[1-9]\d*$/.test(raw)) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "INVALID_FORMAT",
        message: "Quantity must be a positive digit string"
      }
    };
  }

  return makeQuantity(Number(raw));
}

console.log(parseQuantityText("12").ok);  // true
console.log(parseQuantityText("0").ok);   // false
console.log(parseQuantityText("12x").ok); // false
console.log(parseQuantityText(" 12").ok); // false
~~~

This example **intentionally does not trim** the input. An application might choose to accept `" 12 "` and normalize it; in that case, update the rule at the boundary and test it. Regardless of policy, `makeQuantity` still checks the final numeric domain. Very long strings that make `Number(raw)` unsafe or infinite are also rejected by `makeQuantity`.

### Do Not Use Default Values to Hide Invalid Data

~~~ts
const rawQuantity = "not-a-number";

const wrongDefault = Number(rawQuantity) || 1;
// 1, even though the user actually entered an invalid value.

console.log(wrongDefault);
~~~

Defaulting to `1` may be valid **when the field was left blank** and the business specifies it. Silently turning an invalid string into `1` can result in unintended orders. Clearly distinguish "blank," "malformed," and "valid," applying defaults only where permitted.

## 10. Pure Functions with Narrow Domains Compose Better

When internal computations share the same validated input model, we can compose them without repeating checks.

Suppose:

~~~ts
function addHandlingFee(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  return subtotalCents + feeCents;
}

function applyPercentDiscount(
  totalCents: bigint,
  percent: number
): bigint {
  // Internal-scope example only:
  // caller is responsible for ensuring percent is an integer 0..100.
  return totalCents * BigInt(100 - percent) / 100n;
}
~~~

`applyPercentDiscount` **still has an implicit precondition**. If multiple parts of the system use it, name the rate domain and create a boundary validator:

~~~ts
declare const percentBrand: unique symbol;

type DiscountPercent = number & {
  readonly [percentBrand]: "DiscountPercent";
};

function makeDiscountPercent(
  raw: unknown
): Result<DiscountPercent, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0 ||
    raw > 100
  ) {
    return {
      ok: false,
      error: {
        field: "discount",
        code: "INVALID_DISCOUNT",
        message: "Discount must be an integer from 0 to 100"
      }
    };
  }

  return { ok: true, value: raw as DiscountPercent };
}

function discount(
  totalCents: bigint,
  percent: DiscountPercent
): bigint {
  return totalCents * BigInt(100 - percent) / 100n;
}
~~~

Now the signature `discount(totalCents, percent: DiscountPercent)` exposes the domain condition much better. Rounding here is **integer division truncating toward 0** for non-negative numbers; the monetary rounding policy in a real system must be specified separately, not inferred from purity.

This is also a lesson in **composition**: when each function has a clear input contract, pipelines are easier to verify; conversely, if every function carries vague assumptions, composing them accumulates risk.

## 11. Substitution Laws and Valid Values

A pure function permits reasoning by substituting a call with its result when **inputs are meaningful**:

~~~ts
const multiply = (a: bigint, b: bigint): bigint => a * b;

const x = multiply(2n, 3n);
const y = multiply(2n, 3n);

// Same arguments, no side effects -> same value.
console.log(x === y); // true
~~~

However, if a function takes raw data and calls `Date.now()`, `Math.random()`, or reads shared state, results can change even with identical inputs. Tight input-domain design eliminates one class of **data** ambiguity, yet **does not guarantee purity**. We still must control hidden dependencies and side effects.

In mathematics, algebraic substitution rules apply only on the **domain where operations are defined**. Likewise, reasoning such as:

\[
f(g(x)) = (f\circ g)(x)
\]

requires knowing `g(x)` lies in `f`'s valid domain. If `g` can fail, we cannot chain the two functions as ordinary functions while ignoring the error context.

### Composing Fallible Steps with `Result`

~~~ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : { ok: false, error: input.error };
}

function parseAndPrice(
  quantityText: unknown,
  unitPriceRaw: unknown
): Result<bigint, DomainError> {
  return flatMapResult(
    parseQuantityText(quantityText),
    quantity => flatMapResult(
      makeUnitPriceCents(unitPriceRaw),
      price => ({
        ok: true,
        value: lineSubtotalCents(price, quantity)
      })
    )
  );
}
~~~

This is the composition model when a step can proceed **only if the previous step succeeds**. `flatMapResult` stops at the first error. If two fields are validated independently and the UI wants to display all errors, use the error-accumulation strategy in section 5 instead of forcing steps into an early-abort chain.

The connection to **Monad** lies in chaining `A -> Result<B,E>` without producing `Result<Result<B,E>,E>`. You do not need to install a generic Monad library to learn how to separate valid domains from raw data.

## 12. Static Types Are Not Enough: Runtime Boundaries and Forgery

TypeScript branded types are **not unbreakable runtime proof**.

~~~ts
const forged = 0 as Quantity; // Cast compiles, yet violates the domain.

// Never use type assertions as a substitute for makeQuantity.
~~~

Running JavaScript carries no brand metadata; calls from JavaScript, JSON data, `as` casts, `any`, and untrusted libraries can produce invalid values. Therefore:

- Treat data from networks, files, URLs, UI, and external databases as **`unknown` at the boundary**, unless already verified by a trusted mechanism.
- Place smart constructors in the domain module; export only the types and constructors, discouraging other code from forging values with assertions via conventions and code review.
- Re-validate when decoding or reconstructing values from serialized data: JSON does not preserve brands.
- Do not treat `Readonly` as deep runtime immutability; shared objects or arrays can still be mutated through another reference.
- For rules depending on external state (inventory, current quotas, permissions), perform **business checks and synchronization at action time**.

If an application requires stricter guarantees, you can use classes with private constructors and validating factory methods, schema validation, deep immutability models, or refinement/dependent type features in other languages. Each choice carries its own design costs and trade-offs.

### Preventing Valid State from Being Broken After Creation

Suppose a valid `CartLine` holds a reference to a mutable internal object. After creation, other code mutates that object, breaking the invariant; the smart constructor is no longer sufficient. Thus, invariants **must also be preserved after initialization** by keeping data immutable, making defensive copies, encapsulating state, or controlling mutation rights.

With `Sku` as a string and `Quantity` as a number in the example, primitive values cannot be mutated in place. With nested arrays or objects, greater care is needed.

## 13. Limits of the Slogan "Make Illegal States Unrepresentable"

Type design helps reduce invalid cases, yet it does not mean **every risk can be solved with types**.

| Condition | Expressible via Input Types? | Additional Handling Needed? |
| --- | --- | --- |
| Must have at least one element | Yes: `NonEmptyArray<T>` | Validate raw array at creation |
| Quantity 1..99 | Yes: `Quantity` with smart constructor | Runtime validation; prevent unsafe casts |
| Mode is pickup **or** delivery | Yes: discriminated union | Validate each branch's fields |
| Non-negative fee with exact unit | Can define a dedicated type | Choose numeric domain, rounding, and serialization rules |
| Product currently in stock | No, not from static `Quantity` alone | Check snapshot, concurrency control, or transaction |
| User currently has permission | No, not from a contextless simple type | Check authorization at request time |
| Email actually exists and receives mail | No, not from regex/brand | Verify via external system |
| Program never runs out of memory | No | Requires architecture, resource limits, profiling |

The practical goal is to **encode stable domain conditions in the data model**, while checking dynamic conditions where the required information is available. Over-complicating types can make an API harder to understand than the benefits it brings.

## 14. Criteria for Choosing Between Broad and Refined Data

| Context | Suggested Design | Reason |
| --- | --- | --- |
| Function receiving HTTP/JSON | `unknown -> Result<DomainInput, Error>` | Do not trust external data types |
| Multi-step business core | `DomainInput -> Output` or `DomainInput -> Result<Output,E>` | Avoid repeating structural checks |
| Function where a result may normally be absent | `A -> Option<B>` | Distinguish present vs. absent |
| Function validating multiple fields independently | `RawFields -> Validation<ValidFields, Errors>` | Collects multiple errors |
| Function choosing next step from previous result | `A -> Result<B,E>`, composed with `flatMap` | Explicit data dependency |
| Very small locally scoped function | Use simple types and clear guards | Avoid premature abstraction |
| Value with mutually exclusive variants | Discriminated union | Eliminate invalid combinations of flags and optional fields |

A practical guideline: **do not brand every number in your program**. Prioritize meaningful domain rules reused across many functions, or cases where mixing values up has serious consequences. For a single local step, a clear `if` can be better than an abstract type scaffold.

## 15. Testing Domain Gateways

Smart constructors are the central choke point for validity rules. Tests should therefore cover both **valid values** and **rejected boundaries**:

| Function | Valid Values | Invalid Values |
| --- | --- | --- |
| `makeQuantity` | `1`, `50`, `99` | `0`, `-1`, `100`, `1.5`, `NaN`, `"3"` |
| `makeUnitPriceCents` | `0`, `25_000` | `-1`, `Infinity`, `2.5`, unsafe integers |
| `makeSku` | `"SKU-123"`, `" ab1 "` | `""`, `"!"`, `null`, strings exceeding length limit |
| `parseQuantityText` | `"1"`, `"99"` | `"0"`, `"1.5"`, `" 2"`, `"-4"` |

Framework-free test example:

~~~ts
const q1 = makeQuantity(1);
const q99 = makeQuantity(99);
const q100 = makeQuantity(100);
const wrongType = makeQuantity("2");

console.log(q1.ok);       // true
console.log(q99.ok);      // true
console.log(q100.ok);     // false
console.log(wrongType.ok);// false

const sku = makeSku(" ab1 ");
console.log(sku.ok && sku.value === "AB1"); // true
~~~

Beyond example-based tests, **property-based testing** can generate many inputs and verify invariants:

- Every successfully created `Quantity` is a safe integer in `[1, 99]`.
- Every successfully created `Sku` is a normalized string matching the rules.
- Given valid `Quantity` and `UnitPriceCents`, `lineSubtotalCents` returns a non-negative result.
- A failed action must not mutate input snapshots if the contract requires a pure function.

Testing alone does not prove types cannot be forged with `as` or external data. Module contracts, code reviews, and runtime validation remain necessary.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "With `number`, every number is a valid input." | Numeric types are usually broader than business domains, including edge and special values. |
| "Just put `if` in every function; no need to design types." | Guards are necessary, yet clear domains eliminate duplication and reduce inconsistency. |
| "Brands make it impossible for invalid values to enter at runtime." | Brands are compile-time constraints; assertions, JavaScript, and JSON can bypass them. |
| "A smart constructor guarantees all dynamic relationships hold." | Inventory, permissions, and external state must be checked at usage time. |
| "`Readonly` means deep immutability." | It does not freeze nested objects at runtime. |
| "`Option` and `Result` are the same." | `Option` expresses presence/absence; `Result` distinguishes success from failure with a reason. |
| "Total functions never hit exceptions or non-termination." | Totality over a domain requires stating its scope clearly; runtimes still have limits. |
| "Valid state should use multiple Boolean flags." | Mutually exclusive cases should usually be represented with sum types. |
| "Every condition belongs in complex types." | Add abstractions only when they bring clear benefits. |
| "Using pure functions removes the need to validate external data." | Pure functions only support reasoning once inputs satisfy the contract. |

## 17. Applied Exercises

**Exercise 1 — Define the domain.** State the domain of `average(values)` if the list must be non-empty. Propose two signatures: one taking an arbitrary list and one taking `NonEmptyArray<number>`. How is the empty-list case handled?

**Exercise 2 — Design a quantity type.** Create a `Quantity` type representing integers from `1` to `99`. Why must the smart constructor check `Number.isSafeInteger` instead of only `raw > 0`? What happens with `NaN` and `Infinity`?

**Exercise 3 — Sum types instead of flags.** A payment slip has two modes: cash (`cash`) or bank transfer (`transfer`, requiring a bank code). Write a discriminated union and a `describePayment` function so the cash branch does not require a bank code.

**Exercise 4 — Independent validation.** Product input has `sku` and `quantity`. If both are invalid, which design returns all errors in one pass? If the maximum quantity depends on the product category looked up from SKU, which step must wait for the previous result?

**Exercise 5 — Valid data vs. disallowed state.** `Quantity = 5` is type-valid, yet stock only has `3`. Should we modify the `Quantity` type to always satisfy `quantity <= stock`, or validate when placing the order? Explain the effect of concurrent updates.

**Exercise 6 — Distinguishing missing and invalid.** A form has an optional coupon code. Design a return type that distinguishes three outcomes: no code entered, invalid code entered, valid code entered. Why is `Option<Sku>` alone insufficient if an error message is needed for invalid input?

**Exercise 7 — Applying domains in a pipeline.** Write the flow `rawQuantity -> parseQuantityText -> Quantity -> lineSubtotalCents`, combined with `makeUnitPriceCents`. Point out where `Result` handles errors and where computations remain pure functions accepting validated values.

**Exercise 8 — Preserving invariants.** An `Order` object contains an `items` array. The smart constructor verifies the array is non-empty, yet external code retains a reference to the array and calls `splice`. Which invariant can be broken? Propose a way to protect the snapshot.

**Exercise 9 — Choosing the level of abstraction.** An internal helper used once computes `a + b` for two already-validated numbers. Do we need brands `AddendA` and `AddendB`? State decision criteria instead of following slogans.

**Comparison Hints:** Exercise 1: `readonly number[] -> Option<number>` or `NonEmptyArray<number> -> number`, assuming suitable numbers and addition. Exercise 2: check safe integer and range; `NaN`, `Infinity`, and decimals must be rejected. Exercise 3: union `{kind:"cash"} | {kind:"transfer"; bankCode:string}` and validate `bankCode` at the boundary. Exercise 4: accumulate independent errors; product-specific limits run only once the product is known. Exercise 5: check inventory at action time with concurrency control/transactions. Exercise 6: `Result<Option<ValidCoupon>, CouponError>`. Exercise 7: `Result` handles raw inputs; subtotal calculation accepts domain types. Exercise 8: defensive copy or deeply immutable data is needed. Exercise 9: prefer simplicity when there is no meaningful risk of mix-up.

---

**Takeaway:** Good function design is not just about writing the right expressions; it is also about **defining the input domain where those expressions make sense**. Whenever possible, encode stable preconditions into types via `NonEmptyArray`, sum types, brands, and smart constructors; use `Result`/`Option` at boundaries to represent invalid or missing data. Keep business functions pure, accepting validated values, and verify context-dependent rules at usage time. **Types help express contracts, while external data, dynamic state, and side effects still require runtime validation and sound architecture.**
