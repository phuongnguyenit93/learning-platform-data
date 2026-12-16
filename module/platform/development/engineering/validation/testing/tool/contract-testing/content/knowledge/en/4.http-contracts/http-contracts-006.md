# Numeric Types, Precision, and Monetary Representation

## 1. Why Are Numeric Types Important in HTTP Contracts?

In HTTP/JSON communication, values like item quantity, tax percentage, and monetary amount all look like "numbers." Yet they carry very different constraints. Item quantities are normally non-negative integers; rates may contain many decimal digits; monetary amounts require consistent currency units, precision, and rounding rules. If consumer and provider interpret these rules differently, both sides can still pass their own unit tests while real integration produces wrong results.

For example, `checkout-service` reads a price quote supplied by `pricing-service`. The provider returns `19.99 USD`, and the consumer multiplies by quantity `3` to compute `59.97 USD`. If one side represents money as binary floating point, another treats amounts as integer cents, or the provider switches `amount` from a JSON string to a JSON number, the consumer may round incorrectly, fail to decode, or miscalculate totals.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, the **HTTP Contracts** section focuses on representing these values in Java/Spring requests and responses, expressing expectations with Pact or Spring Cloud Contract, preparing provider state, and catching breaking changes in CI/CD. The objective of this lesson is designing a contract whose **data type, unit, precision, and business meaning** are unambiguous.

## 2. A JSON Number Does Not Mean One Specific Java Numeric Type

JSON has a `number` type, without separate declarations for `int`, `long`, `float`, `double`, or `BigDecimal`. In JSON payloads, all of these are valid numbers:

~~~json
{
  "quantity": 3,
  "taxRate": 0.075,
  "unitPrice": 19.99,
  "sampleDecimal": 1.0,
  "scientificNotation": 1e3
}
~~~

Each language's parser decides how to map these JSON tokens to internal types. For instance, Java may use `Integer`, `Long`, `Double`, or `BigDecimal` depending on configuration and DTO fields; JavaScript normally reads JSON numbers as `Number`, using binary floating point. Thus, writing `unitPrice: 19.99` in a contract does not by itself prove all consumers will handle the monetary value accurately.

| Concept | Meaning | Risk if contract is unclear |
|---|---|---|
| JSON type | `number`, `string`, `null`, ... | Changing `19.99` to `"19.99"` breaks client type decoding |
| Application type | Java `int`, `long`, `BigDecimal`; JavaScript `Number` | Overflow, lost digits, or altered rounding |
| Mathematical value | Nineteen point nine nine | May differ from in-memory or wire representation |
| Precision | Number of significant digits stored/represented | Exceeds DB or numeric type limits |
| Scale | Number of digits after the decimal point in decimal form | `19.9` and `19.90` share value yet differ in representation/scale |
| Unit | USD, VND, cents, or other minor unit | `1999` might be mistaken for 1,999 major units instead of 19.99 |

Do not design contracts with vague descriptions like "this field is a number." Know whether the consumer treats the value as a **count**, **rate**, **monetary amount**, or **identifier**. A digit-only order code should still usually be a string, because arithmetic is disallowed and leading zeros may exist.

### Integers and representation bounds

For `quantity`, an integer JSON number such as `3` can work well. However, define the value domain explicitly: e.g., `0 ≤ quantity ≤ 1_000_000` and whether `0` is valid in the operation. Do not rely solely on an "integer" matcher without bounds, as it may still accept negative numbers or huge integers the consumer cannot handle.

A note for polyglot integrations: Java `long` can hold integers outside the exact safe integer range of JavaScript `Number` (safe integers span `-(2^53 - 1)` to `2^53 - 1`). If an ID field or minor-unit monetary amount can exceed this range, transmitting it as a JSON number and reading it in JavaScript risks losing precision. In such cases, agree on another representation, typically a validated decimal string.

## 3. Why Are `double` and `float` Unsuitable for Money?

`float` and `double` normally represent numbers in binary. Many familiar decimal fractions such as `0.1` or `0.2` have no finite binary representation. Arithmetic can introduce representation error:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // Often prints 0.30000000000000004
~~~

Such error may stay hidden when displaying two decimal places, yet when summing many line items, comparing exact equality, allocating money, or multiplying rates, results may violate agreed accounting rules.

In Java, `BigDecimal` supports base-10 decimal arithmetic with arbitrary precision within resource bounds and chosen operations/rounding modes. Construct it from strings or exact decimal sources:

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.30

BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(3));
System.out.println(total.toPlainString()); // 59.97
~~~

Avoid `new BigDecimal(0.1)` when intending exact decimal `0.1`: the `double` constructor preserves the approximated binary value. You can use `new BigDecimal("0.1")` or `BigDecimal.valueOf(0.1)` when an input can only come from a `double` and you want the canonical decimal string representation of that value; for monetary data, the better option is avoiding `double` altogether from the start.

### Precision, scale, and comparisons

In Java:

~~~java
BigDecimal first  = new BigDecimal("19.90");
BigDecimal second = new BigDecimal("19.9");

System.out.println(first.scale());            // 2
System.out.println(second.scale());           // 1
System.out.println(first.compareTo(second));  // 0: same mathematical value
System.out.println(first.equals(second));     // false: different scale
~~~

Therefore, separate two requirements:

1. **Mathematical equality:** `19.90` and `19.9` are the same monetary amount if units and display rules match.
2. **Fixed contract formatting:** if the API commits to money strings with exactly two decimal places, `"19.90"` is valid whereas `"19.9"` is malformed, even though both share the same value.

In databases, a type like `DECIMAL(19, 4)` specifies up to 19 total digits and 4 digits after the decimal point, per the specific DBMS syntax/limits. Do not infer that a `DECIMAL(19, 4)` column dictates the API must return four fractional digits: external contracts should be defined independently of internal storage choices.

## 4. Three Ways to Represent Monetary Values in APIs

No single format fits every system. Choose one representation, publish it in the API, and keep it stable between consumer and provider.

### Option A: Decimal JSON number

~~~json
{
  "amount": 19.99,
  "currency": "USD"
}
~~~

Pros: compact and maps naturally to `BigDecimal` in Java if parsers/DTOs are configured appropriately. Risks: consumers using `double`/`Number` can suffer binary error; receivers do not necessarily preserve `19.90` vs `19.9`. A JSON number carries no fixed scale rule merely because a dot appears in the example.

### Option B: Decimal number string with currency

~~~json
{
  "amount": "19.99",
  "currency": "USD"
}
~~~

Pros: preserves exact digit representation on the wire; languages can parse with decimal libraries or enforce format contracts. You can require canonical formatting such as two decimal places, no thousands separators, and no comma decimal marks. Trade-off: consumers must validate format and parse to exact numeric types; never use string concatenation or cast to `double` for money calculations.

### Option C: Integer in minor currency units

~~~json
{
  "amountMinor": 1999,
  "currency": "USD"
}
~~~

With USD's two-decimal convention, `1999` minor units equals `19.99 USD`. Integers avoid binary fraction issues for addition/subtraction in the same unit within safe integer bounds. However, you must specify **minor units and conversion scale per currency**, prevent overflow on large values, and account for JavaScript consumer safe-integer limits.

| Option | Wire clarity | What the consumer must ensure | Key risk |
|---|---|---|---|
| JSON number `19.99` | Number type; no guarantee of preserving digit text | Use exact decimal parser, bypass floating point | Type-coercion error and parser differences |
| JSON string `"19.99"` | Preserves digit sequence and decimal point | Validate format, parse with exact decimal | Malformed format or converting to float |
| Minor-unit integer `1999` | Unambiguous integer unit if contract states exponent | Map currency ↔ minor unit, validate bounds | Unit confusion, overflow, cross-currency mismatch |

**Switching between these three options is a contract change.** Changing `amount: "19.99"` to `amount: 19.99` can break consumers mapping to `String` or running regex checks. Renaming `amount` to `amountMinor` also changes field name and unit, even though the underlying monetary value stays identical.

## 5. Currency Is Part of the Value, Not Decoration

`19.99` does not express "money" without knowing the unit. A money object should include `currency`, or the contract must specify the unit unambiguously at a higher level.

Examples using common ISO 4217 conventions:

| Currency | Common major-unit decimal digits | Example string amount | Example minor units |
|---|---:|---|---:|
| USD | 2 | `"19.99"` | `1999` |
| JPY | 0 | `"1200"` | `1200` |
| VND | 0 | `"125000"` | `125000` |
| KWD | 3 | `"1.250"` | `1250` |

These numbers illustrate conversion using standard currency decimal digits. Some payment processors or business domains follow technical rules differing from standard exponents—for example, for FX rates, discounts, intermediate figures, or specific payment gateways. Contracts must state the **rules of the integrated system**, without assuming every USD calculation allows only two decimal places at every intermediate step.

Conditions to agree upon:

- Currency codes are sent as codes like `"USD"`, `"VND"`, `"JPY"`, rather than ambiguous symbols like `$`.
- `"19.99"` in `"USD"` differs semantically from `"19.99"` in `"EUR"`. Never add different currencies without converting first.
- If the API supports multiple currencies, consumers need to know the scale for each code; do not hard-code two decimal places for all currencies.
- If the contract supports only one currency, state that constraint clearly and test behavior on unsupported currencies.
- When FX conversion applies, specify units, rate timestamp, intermediate precision, rounding point, and post-conversion rules.

If `amount` is a string, you can pick a canonical form such as `"0.00"` for USD. `"0"`, `"0.0"`, and `"0.00"` share mathematical value yet differ in format. Requiring exactly two decimal digits is a **contract design decision**, not a rule imposed by JSON.

## 6. Rounding: Business Rules Belong in the Contract

Even when both consumer and provider use `BigDecimal`, results can still diverge if the two sides pick different **rounding points** or **RoundingModes**.

For example, rounding `2.345` to two decimal places:

~~~java
BigDecimal value = new BigDecimal("2.345");

System.out.println(value.setScale(2, RoundingMode.HALF_UP));   // 2.35
System.out.println(value.setScale(2, RoundingMode.HALF_EVEN)); // 2.34
~~~

`HALF_UP` rounds halves away from zero; `HALF_EVEN` rounds exact ties toward the even last digit. Both methods have valid contexts. The right method cannot be inferred solely from a field named `amount`.

Suppose a quote has unit price `19.99 USD`, quantity `3`, and tax rate `0.075`. The consumer needs to know:

1. Is price multiplied by quantity before or after discounts?
2. Is tax calculated per line item or on the invoice subtotal?
3. Are individual lines rounded before summing, or summed unrounded and rounded once?
4. Is `HALF_UP`, `HALF_EVEN`, or another rule used?
5. For FX rates or percentages, how many intermediate digits are retained?

An invoice model may define `unitPrice`, `lineSubtotal`, `taxAmount`, and `totalAmount` all as decimal strings + currency. If the consumer only displays totals calculated by the provider, the contract must protect **type, currency, and total formatting**, and where needed verify business values in provider tests. If the consumer recalculates totals itself, both sides must agree on reproducible algorithms and rounding.

Do not encode a new rounding rule into tests based on observing a single response. Confirm the business rule with the API owners before putting it in the contract. A contract test matching only "two-decimal string" does not prove tax calculations are right.

## 7. Designing a Quote API with Clear Monetary Rules

In the example below, `checkout-service` consumes quotes from `pricing-service`. Both sides agree **amounts are decimal strings**, `currency` uses code `"USD"`, and quantity is an integer.

~~~http
GET /v1/quotes/Q-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "Q-42",
  "currency": "USD",
  "quantity": 3,
  "unitPrice": "19.99",
  "subtotal": "59.97"
}
~~~

Minimal contract specification:

| Field | JSON type | Rules to agree on | Why consumer depends on it |
|---|---|---|---|
| `quoteId` | string | Non-empty quote ID matching API format | Identify the fetched quote |
| `currency` | string | `"USD"` for this interaction | Know unit for display and processing |
| `quantity` | number with integer semantics | `3` per provider state, non-negative | Determine applied quantity |
| `unitPrice` | string | `"19.99"` or decimal-string matcher per policy | Read unit price accurately |
| `subtotal` | string | `"59.97"` under defined provider state | Consumer displays or verifies total |

For an interaction whose provider state fixes "Q-42 has price 19.99 USD, quantity 3", provider verification should check critical values **exactly as agreed** if the consumer makes business decisions on them. For endpoints whose prices legitimately vary, use type/format matchers on flexible fields while verifying multiplication/totals in appropriate provider/component tests.

### Do not treat "zero," "null," and "missing field" alike

Three responses carry different meanings:

~~~json
{"amount": "0.00", "currency": "USD"}
~~~

~~~json
{"amount": null, "currency": "USD"}
~~~

~~~json
{"currency": "USD"}
~~~

`"0.00"` may be a valid price for a free item or fully discounted total, depending on business logic. `null` may signify an undetermined price if permitted by the API; omitting `amount` may be malformed data. Contracts must clarify requiredness, nullability, and when zero is allowed. Never silently convert missing values into zero when the consumer processes payments.

Similarly, refunds or ledger adjustments may require negative amounts, whereas new payment charges may require positive amounts. Do not reuse a single regex or validation helper across every money endpoint if business semantics differ.

## 8. Decimal String Formatting Constraints and Value Bounds

For an endpoint **supporting only USD, non-negative amounts, at most two decimal places, and requiring exact two fractional digits**, canonical format can be:

~~~text
0.00
19.99
1250.50
~~~

Invalid representations under **this illustrative contract**:

~~~text
19,99      # uses comma
1,299.00   # includes thousands separator
19.9       # missing one fractional digit
019.99     # non-canonical leading zero
19.999     # extra fractional digit
USD 19.99  # merges unit into amount
~~~

Illustrative regex for a non-negative USD string with exact two fractional digits:

~~~regex
^(0|[1-9][0-9]*)\.[0-9]{2}$
~~~

This regex **checks syntax only**; it does not cap maximum magnitude, prove arithmetic correctness, or apply unchanged to JPY/KWD or negative refunds. The contract must supplement it with domain bounds (e.g., maximum allowed amount per business rules), currency rules, and interaction semantics.

If the API uses JSON number `19.99` instead, enforcing exact two trailing fractional digits at the text level may be unstable across parse/serialize round-trips. When **digit formatting is a public requirement**, string representation typically enables more direct verification.

## 9. Representing Money in Java/Spring with `BigDecimal`

DTO example when the contract chooses decimal strings:

~~~java
record QuoteResponse(
    String quoteId,
    String currency,
    int quantity,
    String unitPrice,
    String subtotal
) {}
~~~

In the business layer, parse and compute using `BigDecimal` instead of `double`:

~~~java
BigDecimal parseUsdAmount(String raw) {
    if (raw == null || !raw.matches("^(0|[1-9][0-9]*)\\.[0-9]{2}$")) {
        throw new IllegalArgumentException("Invalid USD amount format");
    }

    BigDecimal value = new BigDecimal(raw);
    // Illustrative limit; define according to actual business requirements.
    BigDecimal maximum = new BigDecimal("999999999.99");
    if (value.compareTo(maximum) > 0) {
        throw new IllegalArgumentException("Amount exceeds allowed range");
    }
    return value;
}

BigDecimal price = parseUsdAmount("19.99");
BigDecimal subtotal = price.multiply(BigDecimal.valueOf(3));
String serializedSubtotal = subtotal.setScale(2, RoundingMode.UNNECESSARY)
                                    .toPlainString(); // "59.97"
~~~

`RoundingMode.UNNECESSARY` requires reaching the target scale without rounding; if any discarded digits are non-zero, the operation throws. This is appropriate for **verifying results already properly rounded earlier**, rather than for every tax calculation.

When converting an amount to integer minor units under USD's two-decimal rule:

~~~java
BigDecimal amount = new BigDecimal("19.99");
long cents = amount.movePointRight(2).longValueExact(); // 1999
~~~

`longValueExact()` detects cases where the shifted value is not an integer in the target unit or overflows `long`. Never use `longValue()` if silent truncation or overflow could lose money. For multi-currency systems, obtain the exponent from agreed currency/processor rules instead of hard-coding 2 everywhere.

If an endpoint returns JSON numbers and the app uses Jackson, DTO fields can be declared as `BigDecimal`. Still, trace the actual data path: if the response is previously parsed as `double` or passes through a floating-point object, constructing `BigDecimal` later cannot recover original digits. In particular, check serializer/deserializer settings, scale, and the JSON formatting published by the provider.

## 10. Describing Contracts with Pact

With Pact, the consumer describes needed HTTP interactions, runs the real HTTP client against the Pact mock server, and publishes the pact for provider verification. Example interaction with a quote **fixed by provider state**:

~~~java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteWithUsdAmount(PactDslWithProvider builder) {
    return builder
        .given("quote Q-42 has USD price 19.99 and quantity 3")
        .uponReceiving("a request for quote Q-42")
        .path("/v1/quotes/Q-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("quoteId", "Q-42")
            .stringValue("currency", "USD")
            .integerType("quantity", 3)
            .stringValue("unitPrice", "19.99")
            .stringValue("subtotal", "59.97"))
        .toPact();
}
~~~

This is an illustrative interaction declaration; place it in a Pact/JUnit test class using project-matching dependency versions. The accompanying test must invoke the **real `checkout-service` client** pointed at the mock server URL, then assert that the client parses `unitPrice`, `subtotal`, and `currency` accurately. Declaring a pact without invoking client code does not prove the consumer handles money correctly.

In the illustrative DSL:

- `.integerType("quantity", 3)` checks integer type; if business rules require **exactly quantity = 3** in the response, use an exact-value match instead of a type matcher.
- `.stringValue("unitPrice", "19.99")` and `.stringValue("subtotal", "59.97")` state expected values under the defined state.
- `.stringValue("currency", "USD")` catches currency unit changes in the interaction used by the consumer.
- `given(...)` names the provider state prepared when provider verification runs—it is **not** data sent over HTTP.

If the contract only needs to protect decimal string format because valid amounts vary, a matcher can be declared along these lines:

~~~java
// Illustrating one field on PactDslJsonBody for DSL versions supporting stringMatcher:
.stringMatcher("unitPrice",
    "^(0|[1-9][0-9]*)\\.[0-9]{2}$",
    "19.99")
~~~

A regex matcher verifies **string format**, not `unitPrice * quantity == subtotal`. If multiplication accuracy is a provider obligation, add component/provider tests for that invariant or interactions with fixed expected values. Do not loosen matchers to the point where a provider returns wrong monetary amounts and verification still stays green.

Pact Broker stores contracts tagged with versions/branches alongside verification results, supporting compatibility checks at deployment time. The Broker cannot infer currency exponents, rounding rules, or tax formulas unless they are encoded into conventions and corresponding tests.

## 11. Equivalent Scenario with Spring Cloud Contract

With Spring Cloud Contract, YAML/DSL contracts can reside with the provider and generate provider tests and consumer stubs. Illustrative contract for the same quote:

~~~yaml
name: quote-q42-usd
request:
  method: GET
  url: /v1/quotes/Q-42
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    quoteId: Q-42
    currency: USD
    quantity: 3
    unitPrice: "19.99"
    subtotal: "59.97"
~~~

In this example:

- `quantity: 3` is declared as a numeric value in YAML.
- `unitPrice: "19.99"` and `subtotal: "59.97"` are kept as strings.
- `currency: USD` specifies the currency of the amount fields.

In a real project, use contract directory structures, plugins, test base classes, and matcher rules matching your Spring Cloud Contract version. Verify that generated stubs preserve the exact JSON types agreed with the consumer; **never let an intermediate serialization step turn decimal strings into JSON numbers**.

Spring Cloud Contract generates request/response tests and stubs, yet price calculation, tax allocation, rounding, and invoice total validation still require testing at an appropriate business level. The consumer also needs tests that actually call the stub using its HTTP client, rather than merely checking that the stub artifact was built.

## 12. Designing Edge Cases and Monetary Input Error Scenarios

Contract tests should cover branches **meaningful to the consumer**, without enumerating random numbers exhaustively.

| Scenario | Illustrative data | Consumer/provider expectation to agree on |
|---|---|---|
| Valid amount | `"19.99"` and `"USD"` | Consumer parses decimal accurately, provider returns right type |
| Zero value | `"0.00"` | Valid or error per business rules; distinct from null/missing |
| Wrong fractional digit count | `"19.999"` | Provider rejects or handles per published rules; never silently truncate |
| Wrong decimal mark | `"19,99"` | Do not interpret by locale if contract uses decimal point |
| Wrong JSON type | `19.99` instead of `"19.99"` | Contract verification catches it when consumer expects string |
| Missing currency | `{"amount":"19.99"}` | Request/response missing required field, error per convention |
| Unsupported currency | `"XXX"` when endpoint accepts only USD | Deterministic error code/response if consumer handles it |
| Negative value | `"-1.00"` | Accept or reject by semantics: new charge, refund, adjustment |
| Out of bounds | Too many digits | Validation, avoiding overflow in DB/client |
| Non-integer quantity | `quantity: 1.5` | Reject if quantity must be integer |
| Minor units exceeding safe bound | Integer exceeding safe consumer limit | Alternative representation/cap or explicit error |

Suppose `POST /v1/payments` accepts only USD amounts as positive strings with exact two fractional digits. Invalid request:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{
  "amount": "19.999",
  "currency": "USD"
}
~~~

Suppose both sides agree on the response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "INVALID_AMOUNT_PRECISION"
}
~~~

The status `422` and `INVALID_AMOUNT_PRECISION` are an **illustrative convention**, not a universal default for every API. Consumers may use this error code to prompt callers to fix the amount, whereas a `500` error response must not be equated with invalid input. Provider verification should run with the concrete invalid request and confirm the agreed response.

### Provider states for monetary tests

| Interaction | State to prepare | Expected evidence |
|---|---|---|
| Successful quote | Quote `Q-42` has unit price `19.99 USD`, quantity 3 | `unitPrice="19.99"`, `subtotal="59.97"` |
| Fully discounted order | Quote with valid zero total per policy | Distinguish `"0.00"` from null |
| Request amount with three decimal digits | Allow validation to run before recording payment | Return agreed precision error code |
| Unsupported currency | Configured test currency whitelist | Return error per rules; never silently default to USD |
| Amount over limit | Controlled input value, no real transaction persisted | Return validation error, no overflow or wrong persistence |

Do not rely on pricing tables in a shared environment that can change while tests run. Use fixtures, repository setup, or Testcontainers for Spring apps so prices and currencies are reproducible. With Pact, `@State` handlers prepare matching state; with Spring Cloud Contract, base tests/fixtures support generated tests.

## 13. Which Changes Are Considered Contract-Breaking?

Suppose active consumers read:

~~~json
{"amount": "19.99", "currency": "USD"}
~~~

The changes below carry different impacts:

| Provider change | Compatibility risk | How to catch |
|---|---|---|
| `"19.99"` → `19.99` | Changes JSON string to number; consumer DTO may fail to decode | Contract test checking type |
| `"19.90"` → `"19.9"` | Same value, breaks exact two-decimal string rule if committed | Format matcher or exact expectation |
| `"USD"` → `"EUR"` | Changes currency unit; can corrupt business values | Currency constraint in contract and business tests |
| `amount` → `amountMinor` | Renames field and changes unit | Contract test detects missing old field |
| `"0.00"` → `null` | Replaces valid value with absence of value | Nullability checks and consumer branch tests |
| `1999` cents → `1999` USD | Keeps numeric type yet changes unit meaning—extremely dangerous | Contract must state unit and related invariants |
| `59.97` → `59.96` due to rounding change | Wrong monetary value despite unchanged JSON types | Calculation provider/component tests and fixed-value interactions |

**Key distinction:** contract tests verify declared rules; they do not automatically detect semantic changes if a contract merely states "any number." When exact values, domain bounds, currencies, or summation formulas must be protected, turn them into testable conditions at the proper layer. Overly broad matchers can produce false greens.

Do not mechanically update pacts or stubs to match a new provider without assessing deployed consumers. Changing monetary representations may require a new API version, supporting old and new fields simultaneously during transition, or coordinated release ordering, verified per version.

## 14. Bringing Monetary Tests into CI/CD and Version Tracking

A typical Pact workflow includes:

1. **Consumer CI:** runs monetary logic unit tests and contract tests against the mock server verifying decimal string bodies, currency, and meaningful error codes. Publishes pacts with build version/branch.
2. **Provider CI:** fetches relevant pacts from Pact Broker, seeds provider states with deterministic quotes/currencies, runs verification against the real Spring app, and publishes results.
3. **Pre-deploy:** evaluates compatibility between the new provider version and relevant consumers using verification and deployment data in the Broker; if using `can-i-deploy`, ensure full version configuration and recording.
4. **Post-deploy:** record deployed versions so future decisions reflect actual runtime state.

With Spring Cloud Contract, the provider build generates tests and stubs from the same contract DSL; consumer CI consumes the exact stub artifact/version to test its client and money logic. In both approaches, provider tests for **calculation correctness** should complement tests for **contract structure/types**.

The test flow can be diagrammed as:

~~~mermaid
flowchart TD
    A[Consumer defines amount/currency] --> B[Consumer test with mock/stub]
    B --> C[Share versioned contract]
    C --> D[Provider prepares price and currency state]
    D --> E[Provider verification]
    E --> F{Types, format, and contracted values pass?}
    F -->|No| G[Block change and report failing interaction]
    F -->|Yes| H[Run price/rounding business tests]
    H --> I{Business rules pass?}
    I -->|No| G
    I -->|Yes| J[Evaluate deployability]
~~~

A green provider verification does not guarantee every order total across all orders is accurate; a green calculation unit test does not guarantee the API kept the JSON types consumers expect. Combine both signals in your test strategy.

## 15. Common Design Mistakes

**Using `double` for prices because the JSON field is a number.** This mixes wire representation with arithmetic type and introduces unintended errors. Use exact decimal representation or clearly defined minor units.

**Matching only "number" while ignoring units.** `1999` could mean 1999 USD or 1999 cents. Contracts need explicit field names and currency/units.

**Allowing arbitrary decimals when the consumer reads only two digits.** If precision is required, test scale/format and rounding policy.

**Hard-coding two decimal places for all currencies.** USD, JPY, and KWD have different minor-unit conventions; intermediate business steps may also require different scales.

**Treating `0.00`, `null`, and missing fields as equivalent.** This can cause unintended zero payments or silently mask data errors.

**Putting rounding in multiple services without sharing rules.** Divergent totals can occur even when both sides use `BigDecimal`.

**Using regex matchers for prices and assuming monetary accuracy is verified.** Regex validates only form; arithmetic, currency, and business limits require appropriate tests.

**Switching string to number or major units to minor units without versioning.** This breaks contracts or corrupts semantics for older consumer versions.

## 16. Applied Exercise

A Java/Spring system has `cart-service` calling `pricing-service` to calculate cart totals. The API currently returns:

~~~json
{
  "currency": "USD",
  "quantity": 2,
  "unitPrice": "12.35",
  "subtotal": "24.70"
}
~~~

The provider team proposes switching `unitPrice` and `subtotal` to JSON numbers for "easier calculation"; another team proposes switching to `unitPriceMinor=1235` and `subtotalMinor=2470`. Do the following:

1. Identify JSON type, unit, scale, and business constraints for each field in the current interface.
2. Explain why both proposals must be treated as contract changes despite preserving the mathematical monetary value.
3. Write a success interaction with fixed provider state and an error interaction for amounts with three decimal places if the payment API forbids them.
4. Decide which matchers must be exact, which can stay flexible, and which tests verify `unitPrice × quantity = subtotal`.
5. Explain how to test that a Java client using `BigDecimal` and a JavaScript client do not lose digits at the boundary.
6. Propose a verifiable migration plan with Pact Broker or versioned stubs so older consumers are not broken abruptly.

There is no single monetary representation "right for every project"; a solid answer keeps **unit rules, data types, value domains, rounding policy, and compatibility evidence** consistent.

## 17. Takeaways

- JSON `number` is a wire type; it does not implicitly mean `BigDecimal`, `long`, or an already-rounded amount.
- For money, avoid `float`/`double` arithmetic when decimal precision is required; use `BigDecimal` or explicitly defined minor units.
- Three common representations are JSON number, decimal string, and minor-unit integer. They are **not drop-in interchangeable** once consumers depend on one representation.
- Monetary values require currency, domain bounds, scale, and rounding rules; do not infer them from DB storage or UI formatting.
- `19.9` and `19.90` are mathematically equal yet differ in format contracts; `0.00` does not mean null or missing.
- Pact and Spring Cloud Contract protect boundary types and responses; calculations, taxes, and rounding rules require supplemental business tests.
- Provider state data must be reproducible; contracts and verification results must be tied to exact versions to catch breaking changes in CI/CD.

Designing HTTP contracts for monetary values is not merely choosing between numbers and strings. It is agreeing on **how values are interpreted** between consumer and provider—across currency units, valid numeric ranges, precision, rounding, representation, and versioning. Only when those conditions are automatically verified can a team trust that API changes will not silently corrupt user money.
