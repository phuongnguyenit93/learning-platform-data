# Input Format Validation — Format validation

## 1. Which question does format validation answer?

**Format validation** verifies whether a value conforms to the representation published by the system. For example, whether an order ID has the form `ORD-` followed by exactly eight ASCII digits, or whether a date is written in the specified year-month-day pattern.

This is one part of input validation requirements. It helps the system accept a clear set of representations, reduce interpretation differences between components, and reject data that cannot be processed per contract.

However, valid format does not mean permitted for use:

| Value | Format conclusion | What remains unproven |
| --- | --- | --- |
| `ORD-00004217` | Matches example order ID pattern | Whether the ID exists, has not been reused, or belongs to the caller |
| `2028-02-29` | Valid date under the example calendar contract | Whether that date falls inside an allowed transaction period |
| `0.00` | Valid two-decimal monetary representation | Whether business rules allow a zero total amount |
| `ZZZ` | Valid three uppercase ASCII letters | Whether this currency code is supported by the service |

A specification stating only "validate order ID" forces implementers to guess whether it checks format, existence, or access permissions. In security requirements design, separate these conclusions to assign the right enforcement point and acceptance evidence.

OWASP distinguishes syntactic validity from semantic validity and recommends defining the accepted input domain. Format rules form part of that domain. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

This lesson uses a partner order-ingestion API as an example. Requirement IDs, endpoints, formats, and limits illustrate specification practice; they are not mandatory default policies for every application.

## 2. Format is more than a regular expression

A string can pass a regex yet fail to produce a value the application can use.

For instance:

~~~text
[0-9]{4}-[0-9]{2}-[0-9]{2}
~~~

This pattern checks digit structure and hyphens. It still accepts `2027-02-31` when matching the whole string, even though February has no 31st day.

Therefore, distinguish three layers:

| Layer | Purpose | Example |
| --- | --- | --- |
| Representation | Locks character set, delimiters, length, and whitespace rules | Date has exactly 10 ASCII characters |
| Structure | Checks the whole string against a grammar or pattern | Four digits, `-`, two digits, `-`, two digits |
| Strict interpretation | Produces a typed value per chosen policy | Parse into an existing calendar date without auto-fixing invalid dates |

Different projects may label "date exists" as type validation or basic semantic validation. The label matters less than the contract stating the condition explicitly and assigning clear enforcement ownership.

Beyond these three layers, business checks remain—for example, "order date must not fall in a closed accounting period." Do not cram the entire calendar, accounting periods, and operation permissions into one giant regex.

A field's acceptance condition can be expressed as:

~~~text
Format accepted when:
    input type is valid
    AND length is within bounds
    AND entire value follows structure
    AND strict parser produces a value
    AND no implicit out-of-contract corrections occur.
~~~

For simple ASCII order IDs, pattern matching may suffice for format checks. For dates, numbers, or addresses with complex syntax, a dedicated parser is usually essential.

## 3. Writing a sufficiently clear format contract

A format requirement should answer at least these questions:

1. Where is the value checked: wire bytes, parser token, or decoded string?
2. What is the source data type: string, number, or another structure?
3. Is the field required; how are `null` and empty strings handled?
4. What character set and length are allowed?
5. Is it case-sensitive, trimmed, or Unicode-normalized?
6. Must the pattern match the full value or only a substring?
7. If parsing is needed, which calendar, locale, or numeric rules apply?
8. On failure, what error is returned and before which side effects must processing stop?

Compare two ways of writing:

> Vague: Date must follow ISO, order ID must match regex.

> Verifiable: The `orderDate` field must be a JSON-decoded string of exactly 10 ASCII characters in the form `uuuu-MM-dd`. Years `0001` through `9999` are allowed, and month and day must form a valid ISO calendar date. Time, timezone, whitespace, compact forms, or parser-adjusted dates are rejected.

The second wording does not force readers to guess whether "ISO" means date, timestamp, week date, or ordinal date. It also rules out representations a general-purpose library might support that the API rejects.

Requirements need not hardcode a library name. However, if behavior depends on parser configuration, state the configuration or mandatory property—such as "reject nonexistent dates rather than snapping to the nearest valid date."

## 4. Illustrative contract for partner orders

Suppose `POST /partner-orders` receives four required fields as JSON strings:

~~~json
{
  "externalOrderId": "ORD-00004217",
  "orderDate": "2028-02-29",
  "totalAmount": "1250.00",
  "currency": "USD"
}
~~~

`totalAmount` is designed as a string so the API tightly controls decimal representation. This is an example contract choice, not a rule that every API must represent money as a JSON string.

### 4.1. Per-field rules

| Field | Illustrative format rule | Typical rejected values |
| --- | --- | --- |
| `externalOrderId` | Exactly 12 ASCII characters; literal `ORD-` and eight `[0-9]` digits | `ord-00004217`, `ORD-4217`, `ORD-00004217 ` |
| `orderDate` | Exact `uuuu-MM-dd`, year 0001–9999, valid calendar date | `29/02/2028`, `2027-02-29`, `2028-2-29` |
| `totalAmount` | Integer part 1–9 digits; no leading zeros; dot; exactly two fractional digits | `01.00`, `1,00`, `1.0`, `1e2`, `+1.00` |
| `currency` | Exactly three uppercase ASCII letters `[A-Z]{3}` | `usd`, `US`, `USD ` |

Rules apply to **string values already decoded by the JSON parser**, not directly by running regexes across raw JSON text.

For example, these two JSON representations yield the same `externalOrderId` value:

~~~json
"ORD-00004217"
~~~

~~~json
"\u004FRD-00004217"
~~~

Under the example's value-level checking contract, both pass format validation because `\u004F` is decoded by JSON into `O`. This does not mean the raw bytes of the two requests are identical. If the system verifies signatures over raw bytes, follow a separate signature protocol rather than treating format checks as JSON document canonicalization.

Conversely, `"%4FRD-00004217"` is a string containing literal percent characters after JSON decoding. The API does not auto-URL-decode this field to turn it into an accepted ID.

### 4.2. General conditions

All four fields reject `null`, missing fields, empty strings, or non-string types. The server does not auto-convert JSON number `1250.00` into a string to satisfy the `totalAmount` contract.

Do not trim, change case, strip accents, or apply Unicode normalization to these four fields. Because the contract requires ASCII, full-width digits and lookalike letters from other scripts lie outside the accepted domain.

Length limits apply to the decoded strings:

| Field | Maximum length before regex or parse |
| --- | --- |
| `externalOrderId` | 12 |
| `orderDate` | 10 |
| `totalAmount` | 12 |
| `currency` | 3 |

Within ASCII, character count, code point count, and UTF-16 code unit count of a value are equal. That does not mean wire body size equals the sum of field lengths: JSON escapes, field names, and whitespace still consume bytes.

Body size, JSON depth, extra fields, and duplicate field names belong to the endpoint's structural contract. They must be enforced at the request-reading layer; field format validators do not replace those controls.

## 5. Full-string matching and differences across engines

A common mistake is asking "does the string contain a properly formatted segment?" when the requirement is "is the entire string properly formatted?"

In Java:

~~~java
Pattern orderId = Pattern.compile("ORD-[0-9]{8}");

boolean contains = orderId.matcher("prefix-ORD-00004217-suffix").find();
boolean complete = orderId.matcher("prefix-ORD-00004217-suffix").matches();
~~~

`contains` evaluates to true, whereas `complete` evaluates to false. For the example's order ID contract, the second result is required.

Per Java documentation, `matches()` matches against the matcher's entire current region; the default region is the entire input. `find()` searches for a subsequence, while `lookingAt()` matches from the start of the region without requiring the entire region to be consumed. [Java SE 21 — Matcher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Matcher.html).

Thus, an implementation requirement can state:

> The validator must inspect the entire decoded string. In the illustrative Java implementation, create a new matcher over the original string and call `matches()`, without narrowing the region or using `find()` as the acceptance criterion.

Do not copy a regex from Java to frontend, gateway, or schema and assume behavior stays identical:

- Engines may support different syntax subsets and flags.
- Line-start/end handling depends on engine, API, and mode.
- Shorthand character classes can change behavior under Unicode flags.
- Some environments search for matching substrings instead of requiring full-value matches.

In Java, the meaning of `\d` and `\w` relates to the `UNICODE_CHARACTER_CLASS` flag. If the contract requires ASCII digits, writing `[0-9]` directly expresses intent more clearly than making readers infer active flags. `Pattern` is reusable; `Matcher` is stateful and must not be shared arbitrarily across threads. [Java SE 21 — Pattern](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html).

JSON Schema also warrants care: the `pattern` keyword can match anywhere within a string. Translating a Java contract using `matches()` into a schema must preserve whole-string conditions, length bounds, and newline cases rather than merely copying pattern text. [JSON Schema — String, Regular Expressions](https://json-schema.org/understanding-json-schema/reference/string).

## 6. Strict parsing of dates and numbers

### 6.1. Dates: right shape is not enough

For `orderDate`, regex restricts shape only. Next, construct `LocalDate` under strict settings.

In Java, `DateTimeFormatter` distinguishes `u` (year), `y` (year-of-era), and `Y` (week-based-year). For the example's date contract, choose `uuuu-MM-dd`, not `YYYY-MM-dd`. [Java SE 21 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html).

Resolver mode is also part of behavior. `ResolverStyle.STRICT` rejects dates invalid for the month/year; `SMART` mode may adjust dates past the end of the month. Therefore, do not let default settings decide security requirements. [Java SE 21 — ResolverStyle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/ResolverStyle.html).

A date such as `2027-02-29` must fail. The validator must not turn it into the last day of the month and proceed, because that value no longer represents what was submitted.

This contract includes neither time nor timezone. Do not implicitly use server timezone to interpret a date as an instant. If business logic requires timestamps, define a separate contract covering offsets, precision, ranges, and accepted formats.

### 6.2. Numbers: parsers often accept more forms than the API

A general-purpose number parser may accept representations the API does not intend to allow. Hence, succeeding at `parse` does not always prove valid format.

For `totalAmount`, the illustrative grammar is:

~~~text
(?:0|[1-9][0-9]{0,8})\.[0-9]{2}
~~~

The pattern accepts `0.00`, `12.30`, and `999999999.99`. It rejects exponents, plus signs, minus signs, thousands separators, and decimal commas.

After confirming the entire string follows grammar and length bounds, the application can construct `BigDecimal` directly from the string. `BigDecimal` represents decimal values via unscaled value and scale, supporting string parsing; that parser itself accepts a broader syntax than the monetary contract just stated. [Java SE 21 — BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

Do not parse via `double` and convert to `BigDecimal` to re-check the original representation: such a step loses original string information and can alter the intended decimal value.

Similarly, do not round `"1.234"` to `"1.23"` and consider input compliant with "exactly two decimal digits." Rounding is a business policy needing its own specification; this example's format validation must reject the raw string.

## 7. Illustrative Java validator matching the contract

The following snippet uses types and APIs available in Java 21. It illustrates validating the four fields after a JSON parser has verified structure and string types. This is not an HTTP server and does not replace parser configuration at the entry point.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import java.util.regex.Pattern;

public final class PartnerOrderFormats {
    private static final Pattern ORDER_ID =
            Pattern.compile("ORD-[0-9]{8}");
    private static final Pattern DATE_SHAPE =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static final Pattern AMOUNT =
            Pattern.compile("(?:0|[1-9][0-9]{0,8})\\.[0-9]{2}");
    private static final Pattern CURRENCY =
            Pattern.compile("[A-Z]{3}");

    private static final DateTimeFormatter DATE =
            DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    public record Raw(
            String externalOrderId,
            String orderDate,
            String totalAmount,
            String currency) {
    }

    public record Parsed(
            String externalOrderId,
            LocalDate orderDate,
            BigDecimal totalAmount,
            String currency) {
    }

    public static Parsed validate(Raw raw) {
        if (raw == null) {
            throw invalid("body");
        }

        requireMatch(raw.externalOrderId(), 12, ORDER_ID,
                "externalOrderId");
        requireMatch(raw.orderDate(), 10, DATE_SHAPE, "orderDate");
        requireMatch(raw.totalAmount(), 12, AMOUNT, "totalAmount");
        requireMatch(raw.currency(), 3, CURRENCY, "currency");

        LocalDate date;
        try {
            date = LocalDate.parse(raw.orderDate(), DATE);
        } catch (DateTimeParseException ex) {
            throw invalid("orderDate");
        }
        if (date.getYear() < 1 || date.getYear() > 9999) {
            throw invalid("orderDate");
        }

        BigDecimal amount = new BigDecimal(raw.totalAmount());

        return new Parsed(
                raw.externalOrderId(), date, amount, raw.currency());
    }

    private static void requireMatch(
            String value, int maximumLength,
            Pattern pattern, String field) {
        if (value == null
                || value.isEmpty()
                || value.length() > maximumLength
                || !pattern.matcher(value).matches()) {
            throw invalid(field);
        }
    }

    private static IllegalArgumentException invalid(String field) {
        return new IllegalArgumentException("INVALID_FORMAT:" + field);
    }
}
~~~

Patterns and length bounds together enforce representation. The date parser handles calendar validity; the year check enforces the 0001–9999 policy rather than accepting year 0000 representable by the calendar type.

The amount pattern bounds syntax and length before constructing `BigDecimal`. The validator returns typed values so downstream code does not re-parse strings under another locale or library.

`IllegalArgumentException` merely illustrates reporting errors within the function scope. The API layer must translate errors into the endpoint's response contract rather than letting stack traces or uncontrolled exception messages reach clients by default.

More importantly, `validate` has not yet decided:

- Whether the order ID already exists or can be used by this partner.
- Whether the order date falls inside an allowed period.
- Whether the amount must exceed 0 or fit within transaction limits.
- Whether the currency code belongs to the set supported by the service and partner.

Those conditions must be handled in their respective responsible layers. Never name types like `Parsed` or validators in a way that misleads the team into thinking format-validated objects are already authorized.

## 8. Unicode, whitespace, and silent mutations

The ASCII rule in the example is unsuitable for blanket application to personal names, addresses, or notes. A service serving Vietnamese users should not turn "ASCII only" into a universal policy for every text field.

Select policies based on data semantics:

| Field kind | Reasonable specification choice to consider |
| --- | --- |
| Machine-issued protocol identifiers | ASCII set and fixed representation if protocol specifies it |
| Names or notes | Business-appropriate Unicode, resource limits, and control character policy |
| Secrets or signed data | Preserve exact representation per protocol; do not auto-trim or transform |
| User-typed codes that are case-insensitive | Publish normalization and comparison rules explicitly |

For example, `ORD-00004217` and `ＯＲＤ-00004217` look similar yet are not the same string. If the system auto-applies compatibility normalization before checking, it may widen the accepted input domain. That is appropriate only when permitted by contract, not as a harmless "cleanup" step.

Similarly, inserting U+200B inside an order ID must be rejected under the ASCII contract rather than silently stripped and accepted. Error responses need only indicate the malformed field; do not echo hard-to-see characters or the full string into logs.

For whitespace, requirements should state explicitly:

> Order IDs reject leading, trailing, or internal whitespace. Values containing whitespace must not be trimmed into another ID during validation.

If the product wants to help users pasting data with whitespace, design a UI helper or a contract version permitting normalization. Even then, keep displayed, submitted, validated, stored, and compared values consistent.

Decoding must also match context. A string in JSON does not become a URL just because it contains `%`; a filename must not be decoded repeatedly before each operation. Format requirements must specify which representation was checked so downstream components do not transform it into a different value.

## 9. Complex formats requiring dedicated contracts

Do not expand an order ID regex into a "safe regex for all fields." Certain formats require separate decisions:

| Field | What format checks can conclude | Other controls still needed |
| --- | --- | --- |
| Email | Syntax matches the address set supported by the service | Deliverability and ownership via verification workflow |
| URL | Parser produces a URL with allowed structure | Target access policy, redirects, and SSRF protection if server fetches URL |
| UUID | String follows the representation variant accepted by API | Version/variant if protocol requires, existence, and access control |
| Phone number | String follows agreed representation convention | Reachability, supported countries, and subscriber verification if needed |
| Filename | Name complies with character and length policy | Storage path, write permissions, file contents, and file serving method |

This table separates requirement boundaries rather than providing a complete validator for each type. When choosing a parser or library, reconcile the representations it accepts against the application contract.

For example, writing "valid URL" leaves unsaid whether relative URLs are allowed, whether HTTPS is mandatory, or whether userinfo is permitted. Those choices must be clarified before implementation.

For email, a regex checking only for `@` is insufficient to claim all required syntax is supported. Conversely, trying to write a regex covering every address form without considering the system's mail delivery capabilities also creates an unrealistic contract. Lock down the supported subset, bounds, and separate verification step.

For UUIDs, distinguish "library can parse" from "exact canonical form published by the API." If the API requires lowercase hex digits and hyphens at fixed positions, enforce that explicitly rather than relying solely on the parser not throwing an exception.

## 10. Processing cost is part of format design

A format validator running on externally controlled input is also part of the CPU and memory consumption surface. Specifications should not ask only for true or false outcomes.

For example, nested quantifiers on very long strings can trigger excessive matching cost in a backtracking engine. Contracts should place length bounds before regexes, keep patterns simple, and verify behavior on near-match inputs. OWASP notes these measures in regex validation guidance. [OWASP Input Validation — Regular Expressions](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

For the partner order example:

- Order ID has maximum length 12 and fixed structure.
- Date has exactly 10 characters before parsing.
- Amount has at most 12 characters before creating a numeric value.
- Currency code has exactly 3 characters.

These bounds derive from the intended data domain, not from how long a string a regex happens to tolerate.

Also bound requests before the parser creates strings. Calling `value.length()` after reading the entire body does not replace transport-layer body limits.

Never accept arbitrary regex patterns from clients to use as validation policies on this request path. If the product genuinely features configurable patterns, that is a separate capability needing its own permission scope, engine constraints, versioning, and execution budget.

If setting check-latency targets, state environment, payload size, and measurement method. "Regex must be fast" cannot be used for sign-off. Performance targets should align with service load requirements rather than treating one timing number as a universal guarantee across all servers.

## 11. Translating the contract into security requirements

The requirements below link format decisions to risks and verification methods:

| Illustrative ID | Risk addressed | Requirement | Acceptance evidence |
| --- | --- | --- | --- |
| FMT-001 | Accepting prefixes/suffixes around valid IDs | Match full `externalOrderId` string, not just a matching segment | Strings with prefixes or suffixes fail |
| FMT-002 | Systems interpret data types differently | Accept all four fields as strings only per contract | JSON numbers, booleans, arrays, and objects are not coerced to strings |
| FMT-003 | Parser auto-adjusts invalid dates | Parse dates strictly; do not adjust to another day | `2027-02-29` fails; no order created for Feb 28 |
| FMT-004 | Locale alters numeric meaning | Accept dot separator and exactly two fractional digits only | `1,00`, `1.0`, `1e2` are rejected |
| FMT-005 | Lookalike strings mistaken for identifiers | Do not trim, change case, or normalize ASCII IDs outside contract | Whitespace, full-width characters, and hidden chars are rejected |
| FMT-006 | Single field triggers unbounded parse cost | Bound lengths before regexes and value parsers | Oversized strings are rejected before field parsing |
| FMT-007 | Data validated then interpreted differently | Use parsed values or identical policy downstream | Numbers/dates are not re-parsed under another locale |
| FMT-008 | Invalid requests still mutate state | Stop before order creation and business event emission | Order records and order-created events for failed requests equal zero |

Assignment must match where conditions are observable. For instance, once a mapper turns a JSON number into a string, a downstream validator no longer knows the original type. FMT-002 must be guaranteed at the parser/mapper rather than re-checking string contents later.

Likewise, frontend format checks provide early feedback yet do not prove the endpoint complies when requests arrive directly. The server must enforce the API's acceptance conditions.

For message or file ingestion paths, map the same value contract onto the corresponding receiving mechanism. Never conclude all entry paths are protected just because an HTTP controller invokes a validator.

## 12. Error behavior and observability

In the illustrative API, the team chooses to return `400` with code `INVALID_FORMAT` when a field fails format checks. This is an example contract choice; projects should apply their own consistent error conventions.

~~~json
{
  "code": "INVALID_FORMAT",
  "requestId": "server-generated-id",
  "errors": [
    {
      "field": "orderDate",
      "expected": "DATE_YYYY_MM_DD"
    }
  ]
}
~~~

The code `DATE_YYYY_MM_DD` in the response is merely a display code for the date contract; it is not a Java pattern string for developers to copy. The example's Java pattern remains `uuuu-MM-dd`.

Responses should help clients correct errors without repeating raw rejected values. For fields that might contain sensitive data or control characters, echoing input also creates issues for logs or error-display UIs.

Operational records may contain:

~~~json
{
  "event": "format_validation_failed",
  "ruleId": "FMT-003",
  "field": "orderDate",
  "reason": "INVALID_CALENDAR_DATE",
  "contractVersion": "partner-orders-v1",
  "requestId": "server-generated-id"
}
~~~

Field names and reason codes come from the contract's finite set, never arbitrarily from clients. Do not use raw inputs as metric names or unbounded labels.

The specification must also decide whether to return the first error or a bounded set of errors. If returning the first error as in the Java snippet, never infer from error order that the request is valid on unevaluated steps. One bad field suffices to reject the request; remaining fields may not have been evaluated.

When localizing error messages, contract codes must remain stable for client integration. Do not expose raw parser exception messages as public APIs since their text can change across library upgrades.

## 13. Acceptance criteria and boundary cases

The table below describes cases required to sign off on the illustrative contract. It is a test specification, not a report of executed results.

| Case | Data | Expected outcome |
| --- | --- | --- |
| T01 | `ORD-00004217` | Passes ID format |
| T02 | `prefix-ORD-00004217` | Rejected; valid substring not used |
| T03 | `ORD-00004217-suffix` | Rejected |
| T04 | `ord-00004217` | Rejected; not implicitly uppercased |
| T05 | ID with trailing space, tab, or newline | Rejected |
| T06 | `ORD-` with 7 or 9 digits | Rejected |
| T07 | Full-width digits or U+200B inside ID | Rejected per ASCII domain |
| T08 | JSON escape `\u004F` instead of leading `O` | Passes decoded value format |
| T09 | Literal `%4F` instead of `O` in JSON string | Rejected; not URL-decoded |
| T10 | `2028-02-29` | Parsed as valid calendar date |
| T11 | `2027-02-29` or `2028-04-31` | Rejected; not auto-adjusted |
| T12 | `2028-2-9`, `29/02/2028` | Rejected due to different representation |
| T13 | `0000-01-01` | Rejected per year policy |
| T14 | `0001-01-01`, `9999-12-31` | Passes date format contract; business checks still apply |
| T15 | Date with appended time or offset | Rejected; field is not a timestamp |
| T16 | `0.00`, `1.00`, `999999999.99` | Passes amount format |
| T17 | `1000000000.00` | Rejected due to integer part exceeding limit |
| T18 | `01.00`, `+1.00`, `-1.00`, `1e2` | Rejected |
| T19 | `1,00`, `1.0`, `1.000` | Rejected; no locale swap or rounding |
| T20 | JSON number instead of amount string | Rejected at type-checking layer |
| T21 | `USD` and `usd` | `USD` passes format; `usd` rejected |
| T22 | `ZZZ` | Passes currency shape; supported set checked separately |
| T23 | Missing/null/empty on a required field | Rejected |
| T24 | Very long field with valid prefix | Rejected before field regex or parsing |
| T25 | Malformed payload containing sensitive data | No order record created; response/log do not echo raw value |

For dates, adding test cases across year transitions helps catch accidental use of week-based year. For numbers, testing under different deployment locales helps prove server settings do not alter the accepted domain.

To verify consistency, the team can check the property: for accepted values, re-formatting using **the exact agreed formatter and canonical contract** must yield the intended representation. Do not apply "original string always equals formatted string" to every parser without defining canonical forms first.

These cases must run through both unit validators and real entry paths as appropriate. For example, calling a Java method with a `String` alone does not verify whether the JSON mapper rejects numeric types in T20.

For FMT-008, checking HTTP status alone is insufficient. Evidence must observe the corresponding order store and business events in the test environment.

## 14. Change management and guardrails

Changing a regex can alter the accepted dataset just like a breaking API change. For example, expanding an ID from eight to ten digits affects producers, schemas, UI, databases, and places using the ID as a key. Tightening from "case-insensitive" to "uppercase only" can break existing clients.

A format change should specify:

- Which representations differ between old and new contracts.
- Who produces the affected representations.
- Rollout order between producers and consumers.
- How versions are distinguished if both forms coexist.
- How legacy data is compared, displayed, and queried.
- Which boundary cases protect the new decision.

Do not simultaneously accept all historical formats via an undocumented fallback chain. If an API must support two forms, specify clearly how to distinguish and prioritize them; avoid situations where the same string can be interpreted as two different dates or numbers.

Finally, format validation proves only that a value belongs to the agreed representation domain. It does not replace parameterized queries, output-context protection, object-level authorization, business validation, or consistency protections during data writes.

A good requirement states which formats are accepted, on which representation they are checked, whether whole-string matching or which parser applies, which transformations are permitted, and where execution must stop on failure. Those details help the team turn "input must have valid format" into an implementable, traceable, and verifiable control.
