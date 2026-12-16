# Separating Decoding, Validation, Transformation, and Encoding

An API receives a JSON request to price an order. After receiving the JSON string, the program must answer four **distinct** questions:

1. **Decode:** Does this string have the expected syntax and data shape?
2. **Validate:** Do the parsed values satisfy business rules?
3. **Transform:** Given valid data, what business outcome must be computed?
4. **Encode:** How must that outcome be formatted into a transport representation for another system?

Combining all four tasks into one function that parses JSON, calculates prices, mutates the database, and writes responses may look short, yet makes it hard to tell where errors originate, hard to test, and hard to change protocols. In **Functional Programming**, we prefer **small functions with clear input/output types**, passing data through transformation steps and keeping I/O at system boundaries.

~~~text
               EXTERNAL DATA (untrusted)
                                |
                                v
                     +-------------------+
           String -->| 1. DECODE         |--> Structured data
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 2. VALIDATE       |--> Valid domain data
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 3. TRANSFORM      |--> Business result
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 4. ENCODE         |--> JSON/bytes/events
                     +-------------------+
                                |
                                v
                        OUTPUT DATA

Failure branches in decode/validate must be handled explicitly.
Receiving/sending I/O and persistence sit outside the pure pipeline.
~~~

This lesson belongs to the **Functional Design** chapter of the **FUNCTIONAL_PROGRAMMING** module. Here principles like **pure functions**, **immutable data**, **higher-order functions**, **composition**, **reasoning about side effects**, and **Functor/Monad** become concrete design choices.

After this lesson, you will be able to:

- Distinguish **boundary syntax/shape**, **domain invariants**, **business calculations**, and **output data contracts**.
- Design a pipeline with intermediate types and separated errors, instead of relying on `any`, `null`, or generic exceptions everywhere.
- Write pure steps in TypeScript and read corresponding architectures in Haskell.
- Choose appropriately between `map`, `flatMap`/`bind`, `Either`/`Result`, or Applicative validation.
- Handle practical concerns: schema versioning, money, sensitive data, payload sizes, database writes, testing, and API compatibility.

## 1. Each Stage Has One Responsibility

The key difference lies not in function names, but in **the input preconditions a function may assume and the guarantees it makes on output**.

| Stage | Accepts | Returns | Question Answered |
| --- | --- | --- | --- |
| **Decode** | Bytes, text, or `unknown` structure | Structured input type; or `DecodeError` | Can it be parsed and does it have the right shape? |
| **Validate** | Decoded data | Valid domain data; or `ValidationError` | Are these values acceptable to the business? |
| **Transform** | Validated domain values | Business result or domain decision | What needs to be computed and inferred? |
| **Encode** | Domain result | DTO/JSON/bytes per protocol | How is the result published externally? |

Sample request:

~~~json
{
  "customerId": "C-41",
  "quantity": 2,
  "unitPriceDong": "125000",
  "currency": "VND"
}
~~~

- **Decode** confirms `customerId` is a string, `quantity` is a number, `unitPriceDong` is a string, and `currency` is a string. Syntactically valid JSON with `quantity: []` still fails **shape**.
- **Validate** confirms the customer ID follows convention, quantity is a positive integer within limits, unit price is valid, and currency is supported.
- **Transform** calculates the total: `2 × 125000 = 250000` VND, without reading clocks or accessing payment systems directly.
- **Encode** converts the result into a public structure and JSON, e.g., using **digit strings** for large totals to avoid JSON number limits.

The boundary between **shape decoding** and **value validation** is a **design convention**; a schema library may combine both. What matters is preserving **error semantics and types after each step**, rather than forcing every codebase to have strictly four separate files.

## 2. Decode: Turning Untrusted Data into Typed Structure

### 2.1. `JSON.parse` Is Not Type Checking

In TypeScript:

~~~typescript
const value = JSON.parse('{"quantity":"hai"}');
~~~

`JSON.parse` reads JSON syntax yet **understands nothing** about business schemas. It can return an object, array, string, `null`, number, or boolean. An `as Order` assertion after `JSON.parse` only **tells the compiler to trust the programmer**, performing zero runtime validation.

~~~typescript
type IncomingOrder = {
  quantity: number;
};

// Unsafe: type assertion performs no runtime check.
const order = JSON.parse('{"quantity":"hai"}') as IncomingOrder;
console.log(order.quantity + 1); // "hai1", not arithmetic
~~~

In systems accepting inputs from HTTP, files, message queues, or third-party tools, treat the parsed value as **`unknown`** and inspect it before converting to internal types.

### 2.2. Separating Syntax Errors from Structural Errors

~~~text
'{"quantity":'          -- malformed JSON syntax
'{"quantity":"hai"}'    -- valid JSON syntax, wrong field type
'{"quantity":-2}'       -- valid JSON, valid number type, violates business rule
~~~

The first two belong to **decode errors** if decode handles structural checking. The third is a **validation error**, provided the contract allows `quantity` to pass decode as `number` before checking value bounds.

This classification enables precise messages: `"Invalid JSON body"` differs from `"Field quantity must be a number"` and `"Quantity must be greater than 0"`.

### 2.3. Do Not Pass Unchecked Objects Straight into Domain Models

A safe principle is to **project only declared fields**:

~~~typescript
type WireInput = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: string;
  currency: string;
}>;
~~~

If a JSON object includes extra fields like `role`, `isAdmin`, or `discountOverride`, decode must not blindly *spread* that entire object into a privileged domain object.

~~~typescript
// Prone to mass assignment without explicit policy:
// const domain = { ...untrustedJson, status: "approved" };

// Safer: pick only accepted fields explicitly.
const selected = {
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
};
~~~

Whether to **allow or reject unknown fields** should also be an explicit schema policy. Rejecting catches contract mismatches early; ignoring can aid forward compatibility. Whichever policy you choose, never let unknown fields silently alter permissions or domain data.

## 3. Validate: Turning Typed Data into Business Invariants

**Right type does not mean valid.** A `quantity` can be a `number` yet equal `NaN`, `2.5`, `0`, or a huge number. A customer ID can be a `string` yet malformed. A price string might contain negative signs, separators, or out-of-range values.

Illustrative rules for this lesson:

| Field | Shape After Decode | Validation Rule |
| --- | --- | --- |
| `customerId` | `string` | Format `C-` followed by 1–8 digits, first digit 1–9 |
| `quantity` | `number` | Safe integer from 1 to 100 |
| `unitPriceDong` | `string` | Standard decimal digit sequence, price > 0 and <= 100 billion VND |
| `currency` | `string` | Strictly `VND` |

These conditions are **example rules**, not universal standards. A real product might allow quantity 0 in draft carts, support multiple currencies, or use different customer ID formats.

### 3.1. Use Domain Types to Express Verified Assumptions

~~~typescript
type ValidOrder = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: bigint;
  currency: "VND";
}>;
~~~

Differences from `WireInput`:

- `unitPriceDong` has been converted from a decimal string into **`bigint`**.
- `currency` is narrowed to the literal type **`"VND"`**.
- A `ValidOrder` produced by a **tested validate function** can be consumed by downstream business steps under agreed assumptions.

TypeScript uses **structural typing**: a developer can still hand-craft a matching `ValidOrder` object or misuse casts. Thus this is an **architectural and module-discipline boundary**, not an unforgeable runtime proof. When invariants are critical, use unexported constructors/factories, opaque/branded types, or modules restricting value creation.

### 3.2. Validating Multiple Independent Fields: Accumulate or Fail Fast?

Suppose a customer enters both an invalid ID and a negative quantity.

- **Fail-fast:** return the first error, the natural behavior of `Either`/`Result` chained with `bind`.
- **Error accumulation:** return both errors so the user can fix everything in one pass, suited to Applicative-style `Validation`.

Fields verifiable **independently** can have errors accumulated. Dependent fields—such as `"postal code is valid only for the selected country"`—require defined check order and dependency handling; purely independent accumulation does not always fit.

### 3.3. Validation Must Rely on Available Data

A pure `validate` function does not call a database, read the clock, or fetch live exchange rates. If a rule requires external information—such as `"is this customer allowed to purchase?"`—the I/O layer must **supply the required data/snapshot** for checking, or isolate a clearly named effectful check step.

~~~text
Read customer from DB  -- effect
       |
       v
validateWithCustomer(request, customerSnapshot) -- pure
       |
       v
Business decision
~~~

If customer state can change concurrently, a valid decision on a snapshot **does not guarantee** the subsequent write remains valid. Transactions or version checks are needed at the storage boundary.

## 4. Transform: Domain Computation on Trusted Data

After receiving `ValidOrder`, the business function does not need to re-check `typeof quantity` or parse JSON strings. It operates on the **domain model**:

~~~typescript
type Quote = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: bigint;
  currency: "VND";
}>;

function calculateQuote(order: ValidOrder): Quote {
  return {
    customerId: order.customerId,
    quantity: order.quantity,
    totalDong: BigInt(order.quantity) * order.unitPriceDong,
    currency: order.currency
  };
}
~~~

`calculateQuote` is a **pure function** assuming inputs belong to the validated domain: identical `ValidOrder` yields identical `Quote`; it mutates no inputs and calls no external systems.

Using `bigint` gives **exact integer addition and multiplication** free from binary64 rounding errors. However, `bigint` has no fractional part: if business rules require taxes, discounts, or currency conversion, you must specify **units, rates, rounding modes, and when rounding occurs**. Choosing `bigint` alone does not solve all monetary arithmetic.

### 4.1. Distinguishing Transform from Side Effects

~~~typescript
// Pure transformation: returns a new record.
function withStatus(quote: Quote) {
  return { ...quote, status: "quoted" as const };
}

// No longer a pure transformation:
// async function calculateAndSave(order: ValidOrder) {
//   const quote = calculateQuote(order);
//   await database.save(quote);
//   return quote;
// }
~~~

The second version performs I/O and can fail due to connectivity, transactions, or permissions. Put persistence in an **application handler** or adapter; keep price calculation as an independent, easily tested function.

### 4.2. Transformation Need Not Be a Single Function

In larger business pipelines, several small functions can be composed:

~~~text
ValidOrder
    |
 normalizeBusinessFields
    |
 calculateSubtotal
    |
 applyKnownRules
    |
 deriveQuote
    v
  Quote
~~~

Each function should have input/output types stating its preconditions. Avoid splitting so finely that readers jump across dozens of functions carrying no business meaning, and likewise avoid one huge function knowing every detail of parsing, validation, math, storage, and presentation.

## 5. Encode: Turning Domain Models into Public Contracts

`Quote` contains `totalDong: bigint`. Standard JSON **has no native BigInt syntax**, and calling `JSON.stringify` directly on an object holding a `bigint` throws a `TypeError` in standard JavaScript.

~~~typescript
// Fails when stringifying BigInt:
// JSON.stringify({ totalDong: 250000n });
~~~

Instead of converting `bigint` to `number` (which risks precision loss for large numbers), define an **output DTO** (*data transfer object*) with a numeric string:

~~~typescript
type QuoteDto = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: string;
  currency: "VND";
}>;

function toQuoteDto(quote: Quote): QuoteDto {
  return {
    customerId: quote.customerId,
    quantity: quote.quantity,
    totalDong: quote.totalDong.toString(),
    currency: quote.currency
  };
}

function encodeQuote(quote: Quote): string {
  return JSON.stringify(toQuoteDto(quote));
}
~~~

Sample response:

~~~json
{
  "customerId": "C-41",
  "quantity": 2,
  "totalDong": "250000",
  "currency": "VND"
}
~~~

**Encode is more than `JSON.stringify`.** It is also the step that **selects which data may be published**, chooses field names, formats numbers/dates/enums, specifies schema versions, and strips internal details.

### 5.1. Do Not Accidentally Leak Internal Data

If `Quote` or a real domain object has internal fields such as operational IDs, audit info, tokens, or personal data, never serialize everything via `{ ...domain }` by default.

~~~typescript
type PrivateAccount = Readonly<{
  id: string;
  name: string;
  internalRiskScore: number;
}>;

type PublicAccount = Readonly<{ id: string; name: string }>;

function toPublicAccount(input: PrivateAccount): PublicAccount {
  return { id: input.id, name: input.name };
}
~~~

The encode function selects **the exact fields** permitted by the public contract. This is a data protection principle, not merely formatting.

### 5.2. Separating Output DTOs from Domain Models

The domain model serves **invariants and computations**. The DTO serves the **transport protocol**. A domain enum may be encoded as an external string; an exact integer as a digit string; a timestamp as an ISO 8601 string in an agreed timezone.

Do not force domain models to carry protocol-only concerns such as JSON key names, localized messages, or legacy-compatibility `null` values.

## 6. End-to-End TypeScript Example: All Four Steps

This is a **self-contained** educational implementation. It takes JSON input, validates shape, enforces business rules, computes totals with `bigint`, and encodes the result as JSON. No real database or HTTP requests appear inside the core functions.

~~~typescript
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DecodeIssue = Readonly<{
  kind: "syntax" | "shape";
  code: string;
  field?: string;
}>;

type ValidationIssue = Readonly<{
  field: "customerId" | "quantity" | "unitPriceDong" | "currency";
  code: string;
}>;

type WireInput = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: string;
  currency: string;
}>;

type ValidOrder = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: bigint;
  currency: "VND";
}>;

type Quote = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: bigint;
  currency: "VND";
}>;

type ProcessIssue =
  | Readonly<{ stage: "decode"; issue: DecodeIssue }>
  | Readonly<{ stage: "validate"; issues: readonly ValidationIssue[] }>;

// (1) DECODE: only checks syntax and structural types.
function decodeOrder(rawJson: string): Result<WireInput, DecodeIssue> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(rawJson) as unknown;
  } catch {
    return {
      ok: false,
      error: { kind: "syntax", code: "invalid-json" }
    };
  }

  if (
    typeof parsed !== "object" ||
    parsed === null ||
    Array.isArray(parsed)
  ) {
    return {
      ok: false,
      error: { kind: "shape", code: "expected-object" }
    };
  }

  const data = parsed as Record<string, unknown>;
  const expectedTypes: readonly [keyof WireInput, string][] = [
    ["customerId", "string"],
    ["quantity", "number"],
    ["unitPriceDong", "string"],
    ["currency", "string"]
  ];

  for (const [field, expected] of expectedTypes) {
    if (typeof data[field] !== expected) {
      return {
        ok: false,
        error: { kind: "shape", code: "wrong-type", field }
      };
    }
  }

  // Pick only defined fields, ignoring extras
  // per example policy; do not spread untrusted objects.
  return {
    ok: true,
    value: {
      customerId: data.customerId as string,
      quantity: data.quantity as number,
      unitPriceDong: data.unitPriceDong as string,
      currency: data.currency as string
    }
  };
}

// (2) VALIDATE: checks business rules and accumulates independent errors.
function validateOrder(
  input: WireInput
): Result<ValidOrder, readonly ValidationIssue[]> {
  const issues: ValidationIssue[] = [];

  if (!/^C-[1-9][0-9]{0,7}$/.test(input.customerId)) {
    issues.push({ field: "customerId", code: "invalid-id" });
  }
  if (
    !Number.isSafeInteger(input.quantity) ||
    input.quantity < 1 ||
    input.quantity > 100
  ) {
    issues.push({ field: "quantity", code: "out-of-range" });
  }
  if (input.currency !== "VND") {
    issues.push({ field: "currency", code: "unsupported" });
  }

  let price: bigint | undefined;
  // Bound digit count before calling BigInt on external data.
  if (
    /^(0|[1-9][0-9]*)$/.test(input.unitPriceDong) &&
    input.unitPriceDong.length <= 12
  ) {
    price = BigInt(input.unitPriceDong);
    if (price < 1n || price > 100_000_000_000n) {
      issues.push({ field: "unitPriceDong", code: "out-of-range" });
    }
  } else {
    issues.push({ field: "unitPriceDong", code: "invalid-money" });
  }

  if (issues.length > 0 || price === undefined) {
    return { ok: false, error: issues };
  }

  return {
    ok: true,
    value: {
      customerId: input.customerId,
      quantity: input.quantity,
      unitPriceDong: price,
      currency: "VND"
    }
  };
}

// (3) TRANSFORM: pure computation on valid data only.
function calculateQuote(order: ValidOrder): Quote {
  return {
    customerId: order.customerId,
    quantity: order.quantity,
    totalDong: BigInt(order.quantity) * order.unitPriceDong,
    currency: order.currency
  };
}

// (4) ENCODE: publish schema-compliant DTO, converting BigInt to string.
function encodeQuote(quote: Quote): string {
  const dto = {
    customerId: quote.customerId,
    quantity: quote.quantity,
    totalDong: quote.totalDong.toString(),
    currency: quote.currency
  };
  return JSON.stringify(dto);
}

// Composition: separate decode errors from validate errors.
function processQuote(rawJson: string): Result<string, ProcessIssue> {
  const decoded = decodeOrder(rawJson);
  if (!decoded.ok) {
    return {
      ok: false,
      error: { stage: "decode", issue: decoded.error }
    };
  }

  const validated = validateOrder(decoded.value);
  if (!validated.ok) {
    return {
      ok: false,
      error: { stage: "validate", issues: validated.error }
    };
  }

  return {
    ok: true,
    value: encodeQuote(calculateQuote(validated.value))
  };
}

const sample = JSON.stringify({
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
});
console.log(processQuote(sample));
// { ok: true, value:
//   '{"customerId":"C-41","quantity":2,"totalDong":"250000","currency":"VND"}'
// }

console.log(processQuote("{"));
// { ok: false, error: { stage: "decode",
//   issue: { kind: "syntax", code: "invalid-json" } } }

console.log(processQuote(JSON.stringify({
  customerId: "wrong",
  quantity: -3,
  unitPriceDong: "0",
  currency: "USD"
})));
// Validate branch with four errors in check order.
~~~

### 6.1. Deliberate Design Decisions in the Example

**Decode does not arbitrarily coerce types:** if `quantity` is `"2"`, the function returns a shape error instead of converting the string to a number. If an application permits coercion, define a named conversion step with explicit rules.

**Validate decides valid ranges:** `quantity: -3` has type `number` yet lies outside the accepted domain. `Number.isSafeInteger` rejects decimals, infinities, `NaN`, and integers beyond the safe range.

**Monetary amounts as strings:** preserves exact integer VND values over JSON rather than relying on `number` precision. Validation also bounds string length before constructing `bigint`.

**Return error codes instead of echoing input:** `DecodeIssue` and `ValidationIssue` use stable codes without echoing sensitive payloads into messages. In production, you can add safe error locations, compatibility requirements, and internationalization support.

**Ignoring extra fields is an example policy:** you may choose to reject unknown fields, especially in strict internal APIs. What is essential is that unknown fields **are never automatically copied into the domain model**.

**Dedicated output modeling:** `Quote` holds `bigint` for arithmetic; output JSON uses strings. That is a legitimate difference between the **domain model** and the **wire format**.

## 7. Can Decoding and Validation Swap Order?

Normally, **no**. Validation needs data that already has the right types to reason over. A function expecting `quantity: number` must not directly read arbitrary raw JSON text before shape checking.

~~~text
raw JSON text
   |
   v
decode syntax/shape
   |
   v
WireInput
   |
   v
validate business invariants
   |
   v
ValidOrder
~~~

However, **normalization** sometimes sits between decode and validate:

~~~text
decode -> normalize -> validate -> transform -> encode
~~~

For example, an API may **allow stripping whitespace around customer IDs**. If so, write `normalizeCustomerId` with explicit rules and validate the normalized value. Never silently trim whitespace, lowercase text, strip accents, or shift timezones when the contract forbids it: arbitrary normalization can unintentionally collide two distinct identifiers.

### 7.1. Distinguishing Parse Errors, Schema Errors, and Domain Errors

~~~text
'{"quantity":'             -> malformed JSON syntax
'{"quantity":"2"}'         -> wrong type if schema requires number
'{"quantity":-2}'          -> right type, violates business rule
'{"quantity":2}'           -> valid quantity field value
~~~

Concluding the **entire request** is valid also requires checking all other required fields. Do not treat one valid field as sufficient to accept the whole payload.

### 7.2. Clarifying the Role of Schema Libraries

A validator library can parse JSON, check types, coerce values, apply defaults, and run custom rules all at once. Using such a library is fine, provided you clarify:

- Which errors mean **protocol unreadable**?
- Which errors mean **structural contract mismatch**?
- Which errors mean **business rules unsatisfied**?
- Where do default values or coercions take place?
- Is post-validation output **guaranteed at runtime**, or merely a type assertion?

Separating responsibilities **semantically** remains useful even when steps are implemented together in one library call.

## 8. Designing Errors by Stage and Composing Them

A processing pipeline can fail at multiple points:

~~~text
raw
 |--decode failure---> DecodeIssue
 |
 WireInput
 |--validation failure---> [ValidationIssue]
 |
 ValidOrder
 |--business failure---> DomainIssue (if business rules have failure paths)
 |
 Quote
 |--encoding failure---> EncodeIssue (if a general encoder can fail)
 |
 encoded output
~~~

In section 6's example, `calculateQuote` and `encodeQuote` are built on **narrowly controlled inputs and formats**, so the simplified model treats them as total functions within the permitted domain. For a general encoder accepting arbitrary objects, `JSON.stringify` **can throw** (e.g., circular references or unconverted `bigint`), so `Result<Bytes, EncodeIssue>` or boundary error catching may be needed.

### 8.1. `Result/Either` Keeps Errors as Data

Functions typed as:

~~~text
decode   : Raw -> Result<WireInput, DecodeIssue>
validate : WireInput -> Result<ValidOrder, ValidationIssue[]>
compute  : ValidOrder -> Quote
encode   : Quote -> RawResponse
~~~

need not throw exceptions for every bad field. For expected failures, callers receive a **type with success/failure branches**, making error handling explicit in signatures.

**Unexpected runtime failures** such as programming bugs, environment corruption, or resource exhaustion require a different policy and must not be disguised as `"quantity invalid"`.

### 8.2. Where Do `map`, `flatMap`, and `Applicative` Appear?

Visualize the types:

~~~text
map       : (A -> B) -> Result<A,E> -> Result<B,E>
flatMap   : Result<A,E> -> (A -> Result<B,E>) -> Result<B,E>
~~~

- **`map`** fits when the next step is a pure function `A -> B`, like `calculateQuote`.
- **`flatMap`/`bind`** fits when the next step can also fail, like validate, once error types are unified or intentionally widened.
- **Applicative validation** fits when you want to **accumulate multiple independent errors** instead of stopping at the first error.

Algebraic example:

~~~haskell
fmap calculateQuote validatedOrder
-- Either ValidationError Quote
~~~

If `calculateQuote :: ValidOrder -> Quote`, `fmap` suffices. If a checking step also returns `Either Error ...`, they can be chained with `>>=`. However, when stages have **different error types**, you must map errors into a shared sum type or use compatible composition; you cannot chain two `Either` values with mismatched error types and expect the compiler to guess conversions.

## 9. Haskell: Types and Processing Pipelines

In Haskell, an analogous design can be described with **architectural signatures**:

~~~haskell
-- Illustrative signatures; types must be defined in the application.

decodeOrder  :: ByteString -> Either DecodeError WireInput
validate    :: WireInput -> Either [ValidationIssue] ValidOrder
calculate   :: ValidOrder -> Quote
encodeQuote :: Quote -> ByteString

process :: ByteString -> Either ProcessError ByteString
~~~

With these functions, the program can map errors step by step:

~~~haskell
process raw = do
  wire  <- mapLeft FromDecode (decodeOrder raw)
  order <- mapLeft FromValidation (validate wire)
  pure (encodeQuote (calculate order))
~~~

Here, `mapLeft` and the constructors `FromDecode`/`FromValidation` are **illustrative notation** for lifting error types into `ProcessError`; they are not built-in Haskell APIs with those exact names. They can be implemented with `either`, `first` from `Data.Bifunctor`, or an appropriate helper.

### 9.1. `do` Notation Does Not Imply Running I/O

When `process` uses `Either`, the `do` block is simply syntax for chaining `>>=` over **pure computations that may fail**. It does not open files or make API calls by itself.

If the program needs to read real data:

~~~haskell
main :: IO ()
main = do
  raw <- readFile "order.json"
  -- Convert String to appropriate representation before calling parser.
  -- Handle the pure step's Either, then decide how to write the response.
  pure ()
~~~

This snippet illustrates only the **`IO` boundary**, not a complete implementation of `process` with `ByteString`. With real files or HTTP, the application must handle text encodings, input sizes, and I/O exceptions.

### 9.2. Notes on Practical Libraries

JSON libraries like **aeson** can combine parsing and shape validation via typed decoders. Conceptual example:

~~~haskell
-- In an application using a JSON library:
-- eitherDecodeStrict' :: FromJSON a => ByteString -> Either String a
~~~

`FromJSON a` defines how input data is decoded into `a`. Clarify **what counts as structural error** inside the parser and **which business rules are validated separately**. Never write a decoder instance that queries a database or sends emails just to "validate" an object.

## 10. Functional Core and Imperative Shell

In application architecture:

~~~text
                        IMPERATIVE SHELL
HTTP / File / Queue ---> read bytes
                              |
                              v
                        FUNCTIONAL CORE
                          decode
                            |
                          validate
                            |
                         transform
                            |
                          encode
                              |
                              v
                        IMPERATIVE SHELL
                      send response / save
~~~

The **pure core** provides:

- **Deterministic** computations: same input gives same output.
- Fast testing with examples and property-based testing.
- Easy swapping of HTTP for files or message queues without editing pricing rules.
- Clear explanation of where errors arise and where side effects live.

The **boundary shell** handles:

- Reading bytes, decompressing, character decoding, authenticating identity, and enforcing resource limits.
- Calling databases, reading snapshots, clocks, exchange rates, or configuration.
- Persisting state in transactions, publishing messages, logging, and returning HTTP responses.
- Managing timeouts, retries, cancellation, error observability, and concurrency.

This is a **guideline**, not a rule that all decode/encode operations are always pure. For example, a decoder reading straight from a socket or an encoder streaming bytes out has an I/O part; you can still separate **conversion rules** from **read/write mechanics** when worthwhile.

### 10.1. Persistence Errors Are Not Validation Errors

Suppose a user submits a valid order and the domain produces a `Quote`. That **does not mean** the order was saved successfully. If the database times out, that is an **execution failure or unconfirmed transaction status**, not `InvalidQuantity`.

A realistic handler often follows:

~~~text
decode -> validate -> read needed snapshot -> transform
     -> atomic check and commit -> encode response -> send
~~~

Exact ordering depends on requirements. For instance, you may authenticate identity and enforce payload size limits **even before decode**, or fetch domain snapshots **after** cheap input checks succeed. What matters is that every step has a clear contract and I/O operations do not leak into functions presumed pure.

## 11. Common Pitfalls When Designing JSON APIs

### 11.1. `null`, Missing Fields, and Valid Values

~~~json
{}
~~~

~~~json
{"discountCode": null}
~~~

~~~json
{"discountCode": ""}
~~~

These three payloads can carry different meanings: **field omitted**, **null value sent**, or **empty string sent**. In partial-update APIs, they might mean *unchanged*, *clear value*, and *set empty string*, respectively; this is a **convention to specify explicitly**, not an inherent rule of JSON.

For numbers and booleans, `0` and `false` do not mean absent. In TypeScript, `value ?? fallback` defaults only on `null` or `undefined`, whereas `value || fallback` also replaces falsy values like `0`, `false`, and `""`.

### 11.2. Field Names Need Not Match Across All Three Models

~~~text
Incoming DTO:  customer_id, unit_price_dong
Domain model:  customerId, unitPriceDong
Outgoing DTO:  customerId, totalDong
~~~

This can be a helpful decision:

- Decouples the application from a partner's naming choices.
- Keeps the domain model stable when incoming protocols evolve.
- Prevents accidentally exposing all internal fields.

However, mapping too many layers with no meaningful differences creates development overhead. Design just enough layers so models stay **expressive and easy to evolve**, not simply to maximize layer count.

### 11.3. Normalizing Dates, Currencies, Identifiers, and Text

- **Dates and times:** specify UTC/timezones, formats, precision, and handling of nonexistent local times during DST shifts.
- **Money:** define units and rounding rules, avoiding assuming JSON number `1.5` always means "1.5 VND".
- **Identifiers:** do not strip leading zeros if they are part of an ID; do not coerce every ID into a `number`.
- **Unicode:** establish policies on normalization, case sensitivity, and length limits; never mutate identifiers arbitrarily.
- **Default values:** distinguish a missing field from a user intentionally selecting a valid value like `false`.

All normalization should be **defined and tested** at the appropriate stage rather than appearing haphazardly across unrelated functions.

## 12. Schema Evolution and Compatibility

A wire format often outlives the first version of code. For example, API v1 has only `customerId`, `quantity`, `unitPriceDong`, while API v2 adds `couponCode`.

Options:

| Change | Considerations |
| --- | --- |
| Add optional field | Backward compatible if old decoders allow unknown fields |
| Add required field | Can break old clients; needs defaults, versioning, or migration |
| Change `quantity` from number to string | Breaks schema unless intentionally supported |
| Change semantics of `totalDong` | Changes business contract, requires versioning and tests |
| Rename output field | Can break old clients reading responses |
| Add enum value | Clients doing exhaustive matching may need updates |

One way to organize:

~~~text
decodeV1 ----+
             +--> CanonicalOrder --> validate --> transform --> encodeV2
decodeV2 ----+
~~~

At the input boundary, each version is **lifted to a canonical domain model**. That way business rules do not multiply by protocol version count. At the output boundary, multiple DTO versions can be emitted if compatibility requires.

**Limitation:** if two versions carry **genuinely different business semantics**, do not pretend they are identical and force them into one lossy model.

### 12.1. Round-Trip Does Not Mean Byte-for-Byte Equality

Sometimes we want the law:

~~~text
decode(encode(value)) == value
~~~

Yet this law makes sense only when **encode and decode share compatible types** and `value` lies within the representable domain. In this lesson, `decodeOrder` accepts a **request** while `encodeQuote` produces a **response**: feeding `encodeQuote` straight into `decodeOrder` is **not** a valid round-trip.

Even with an encoder/decoder pair for **the same type**, before-and-after JSON text can differ in whitespace, field order, numeric formatting, or normalization. The useful property is usually **semantic equivalence**, not byte-for-byte identity.

## 13. Processing Large Streams and Partial Data

For huge JSON files or unbounded event streams, decoding everything into an in-memory array can exhaust RAM. We can use streaming parsers and iterators to process record by record:

~~~text
read one record
    -> decode
    -> validate
    -> transform
    -> encode
    -> write result
    -> read next record
~~~

This combines **lazy evaluation / streaming** ideas with functional pipelines. Still, distinguish:

1. **Unit of atomicity:** can each record be processed independently, or must whole-file invariants be verified?
2. **Error policy:** on one bad record, halt the entire file, skip and log, or return an error list?
3. **Ordering:** can transforms run in parallel? Must output preserve record order?
4. **Memory:** are producer and consumer regulated via backpressure?
5. **Data consistency:** if a failure occurs near the end of the file after many writes, do you need transactions or compensation?

A pipeline of **pure** functions is easier to parallelize at the computation level, yet **does not automatically ensure** write-effect ordering, floating-point summation accuracy, or rollback capability. Those belong to the execution strategy.

### 13.1. Beware Global Aggregations

Suppose you only want the total monetary value of valid records. A `fold` or bounded accumulator works without keeping all records unless later retrieval is required.

However, if requirements forbid **duplicate IDs across the entire file**, per-record validation is insufficient; you need **state tracking** seen IDs, or an appropriate store/index. Modeling that state transition purely as `S -> Input -> Result<(Output,S), Error>` remains helpful, though memory cost and concurrency must still be managed.

## 14. Security at Data Boundaries

Separating decode/validate/encode also places security controls where they belong.

**Before or during decode:**

- Limit request size and structural depth; prevent huge payloads from exhausting memory or CPU.
- Verify content type, character encoding, compression, and parsing limits per contract.
- Never assume network or file data already has the right type simply because the client uses TypeScript.
- Never spread untrusted objects into domain entities or privilege objects.

**During validate and transform:**

- Enforce business constraints and operation permissions against authenticated snapshots/identities.
- Never pass decoded values straight into SQL queries or file paths without proper parameterization and checks.
- Never trust client-sent totals when totals must be recomputed from server-trusted data.

**During encode:**

- Export only public fields; never include tokens, stack traces, SQL, secret keys, or unnecessary personal data in DTOs.
- Explicitly define escaping/serialization and content types.
- Map internal errors to safe responses, avoiding leaking exploitable details.

**Separating stages does not automatically prevent attacks**: it creates clear checkpoints where appropriate defenses, authorization limits, and security tests can be applied.

## 15. Testing Individual Steps vs. Testing the Whole Pipeline

A major benefit of pure functions is fast, deterministic case testing without setting up a database.

| Step | Case to Test | Assertion Needed |
| --- | --- | --- |
| Decode | Malformed JSON syntax | Returns syntax `DecodeIssue` |
| Decode | Wrong object shape, missing fields, wrong field types | Returns shape `DecodeIssue`, creates no fake `WireInput` |
| Validate | Quantity 0, decimal, out of range | Returns quantity error |
| Validate | Bad ID, huge price, unsupported currency | Preserves field errors; can accumulate multiple errors |
| Transform | Valid input | Total computed accurately, input not mutated |
| Encode | Valid `bigint` | JSON contains total **as string**, throws no error |
| Pipeline | Valid JSON satisfying all rules | Success outcome matching expected schema |
| Pipeline | Decode/validate failure | Downstream steps do not run when preconditions fail |

### 15.1. TypeScript Test Example

The following examples use the functions **already defined in the self-contained code block in section 6**:

~~~typescript
import assert from "node:assert/strict";

const malformed = processQuote("{");
assert.equal(malformed.ok, false);
if (!malformed.ok) {
  assert.equal(malformed.error.stage, "decode");
}

const invalid = processQuote(JSON.stringify({
  customerId: "bad",
  quantity: -2,
  unitPriceDong: "0",
  currency: "USD"
}));
assert.equal(invalid.ok, false);
if (!invalid.ok && invalid.error.stage === "validate") {
  assert.equal(invalid.error.issues.length, 4);
}

const valid = processQuote(JSON.stringify({
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
}));
assert.equal(valid.ok, true);
if (valid.ok) {
  assert.deepEqual(JSON.parse(valid.value), {
    customerId: "C-41",
    quantity: 2,
    totalDong: "250000",
    currency: "VND"
  });
}
~~~

If using Node.js with ESM and TypeScript, import syntax and test execution must match your project setup. These tests illustrate **observable criteria** of the pipeline; they do not replace HTTP/database integration tests.

### 15.2. Properties Worth Checking

- For every `ValidOrder` in the valid domain: `quote.totalDong === BigInt(quantity) * unitPriceDong`.
- Given identical `ValidOrder` input, `calculateQuote` returns identical output.
- The `ValidOrder` input is never mutated after calculation.
- Output JSON values never expose internal fields outside the permitted schema.
- When decode/validate fails, the pipeline **never produces a successful business outcome**.
- Large monetary values do not lose precision by passing through `number`.

With property-based testing, generate inputs inside the **valid input domain** or generate intentionally invalid inputs to test error paths. Never apply invariants that hold only for `ValidOrder` to claim arbitrary JSON is valid.

## 16. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "`JSON.parse` already means the data is valid." | It mainly checks JSON syntax, not types or domain rules. |
| "Casting `as Order` counts as validation." | Type assertions perform no runtime checks. |
| "Decode and validate differ only in name." | Decode checks representation/shape; validate enforces domain invariants, even if a library combines them. |
| "`quantity` is a `number`, so it must be valid." | It could be negative, fractional, infinite, or outside safe integer bounds. |
| "Monetary results as `number` are always accurate enough." | Binary64 has limits; discrete money often needs exact integers and rounding policies. |
| "Encode just stringifies the whole domain object." | You must select a DTO, convert non-JSON types, and control public exposure. |
| "Every exception is a validation error." | I/O failures, bugs, and out-of-contract serialization errors need separate policies. |
| "Using `Either` automatically collects all errors." | `Either` with bind typically fails fast; accumulating independent errors needs a suitable structure. |
| "`decode(encode(x))` always returns x byte-for-byte." | Only meaningful for compatible schema pairs; usually means semantic equivalence, not identical bytes. |
| "Pure functions mean no need to worry about transactions." | Pure logic never replaces atomic storage or concurrency control. |
| "Splitting into four functions makes it automatically secure." | You still need size limits, access checks, sensitive-data control, and runtime error handling. |
| "All unknown fields must be ignored." | Allowing or rejecting unknown fields is a schema and compatibility policy, not a universal truth. |

## 17. Practice Exercises with Solutions

### Exercise 1 — Classify Errors into the Right Stage

Given three payloads:

~~~text
A. '{"quantity":'
B. '{"quantity":"hai"}'
C. '{"quantity":-5}'
~~~

Assume `quantity` must be a positive integer and remaining fields are valid. Classify them.

**Solution:** A is a **syntax error in decode**. B is a **shape/type error in decode** if the schema requires `number`. C has the right `number` type yet violates the positive integer domain, so it is a **validation error**.

### Exercise 2 — Why Is `as` Insufficient?

~~~typescript
type Request = { quantity: number };
const request = JSON.parse('{"quantity":"2"}') as Request;
~~~

Solution: TypeScript only checks static types; it does not verify `request.quantity` is truly a number at runtime. Decode to `unknown`, verify types, and only then construct `Request`.

### Exercise 3 — Extract Four Functions from a Monolithic One

Suppose `handleOrder(rawJson)` currently parses JSON, checks `quantity > 0`, computes total price, and sends an email inside the same function. Propose a design.

**Hint:**

~~~text
decodeOrder(raw)       -> Result<WireInput, DecodeIssue>
validateOrder(wire)    -> Result<ValidOrder, ValidationIssue[]>
calculateQuote(order)  -> Quote
encodeQuote(quote)     -> JSON string
sendEmail(quote)       -> Effect   (placed at boundary layer)
~~~

`sendEmail` **does not belong in pure transform**. If the business requires sending only after persistence succeeds, place it after commit or use an event-publishing mechanism with appropriate guarantees.

### Exercise 4 — Large Amounts in JSON

An order has `quantity = 2`, `unitPriceDong = "125000"`. Why might the output choose `"totalDong":"250000"` instead of `"totalDong":250000`?

**Solution:** for small numbers, a JSON number still works, yet a string contract for **monetary integers** preserves exactness even when values exceed JavaScript's safe integer range. Both sides must agree on the schema and avoid calling `Number(...)` on oversized values.

### Exercise 5 — Should Validation Errors Be Accumulated?

A customer sends a bad `customerId`, `quantity = -3`, and `currency = "USD"` to an API supporting only VND. Why might returning all errors at once be better?

**Solution:** three independent conditions can be evaluated and **accumulated into messages** so the user fixes them in one pass. `ValidationIssue[]` enables this. If conditions depend on each other or involve I/O, preserve ordering and do not run invalid actions just to collect errors.

### Exercise 6 — Spot the Risk When Spreading Data

~~~typescript
const domain = {
  ...JSON.parse(rawJson),
  status: "quoted"
};
~~~

**Solution:** external data lacking a strict schema can inject unintended fields into the domain model, causing **mass assignment** or corrupting logic. Parse to `unknown`, decode/validate, and construct the domain object using an allowlist of fields.

### Exercise 7 — Testing the Transformation

Given `ValidOrder` with `quantity = 3` and `unitPriceDong = 7000n`, what `totalDong` must `calculateQuote` return, and should the input variable be mutated?

**Answer:** `totalDong = 21000n`. A pure function does not mutate `ValidOrder`; it returns a new `Quote` object containing the derived value.

### Exercise 8 — Schema Evolution Across Versions

API v2 adds `couponCode`, while v1 lacks it. What should you do to avoid scattering `"if v2"` checks throughout pricing functions?

**Hint:** write `decodeV1` and `decodeV2` translating into a canonical input model with **unified semantics**, then share one validate/transform pipeline. If coupons substantially change business rules, update the domain model and version intentionally rather than hiding the change.

## 18. Pre-Implementation Pipeline Checklist

1. **Is the boundary defined?** Is input raw bytes/text/unknown or already a typed value?
2. **What does decode guarantee?** Syntax, shape, field types, extra fields, size limits?
3. **Which rules does validate enforce?** What are the domain rules, and what coercions or normalizations are permitted?
4. **Are intermediate types clear?** How do `WireInput`, `ValidOrder`, `Quote`, and `QuoteDto` differ?
5. **Are errors categorized by stage?** Are database errors ever disguised as input errors?
6. **Is transform pure?** Does it read time, call HTTP, mutate globals, or query hidden stores?
7. **Is immutability real?** Could nested shared objects/arrays be mutated inadvertently?
8. **Does encode publish the right fields and formats?** Are `bigint`, dates, enums, sensitive data, and schema versions handled?
9. **Are functional and safety tests sufficient?** Including syntax, shape, domain rules, large sizes, and happy paths.
10. **Does the boundary handle I/O properly?** Timeouts, cancellation, logs, transactions, retries, data protection, and concurrency control.
11. **Do compositions have clear contracts?** Using `map` for pure functions, `bind` for fallible steps, Applicative when accumulating independent errors.
12. **Are trade-offs proportional?** Avoid both extremes: one giant function hiding effects and excessive intermediate layers adding no clarity.

**Separating decoding, validation, transformation, and encoding** keeps a program's data flow understandable: **untrusted data becomes verified values, domain values are processed by pure functions, and results are formatted back into public protocols**. Intermediate types, `Result`/`Either`, immutable data, and FP composition clarify what can happen at each step; effects sit at boundaries to manage failures, transactions, and operational needs. It is a practical design technique, not merely splitting functions for aesthetics.
