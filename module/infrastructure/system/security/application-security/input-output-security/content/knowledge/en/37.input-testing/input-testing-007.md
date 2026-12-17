# Schema-aware and context-aware input fuzzing

Fuzzing is an automated testing approach that generates diverse inputs, feeds them through real parsers and processing flows, and observes errors, state changes, and outputs. For input/output security, fuzzing must answer two questions: does the data conform to the input contract, and when the data is used in a specific context, does the application preserve safety boundaries?

Schema-aware fuzzing focuses on data shape: types, required fields, boundary values, nested objects, item counts, encodings, and size limits. Context-aware fuzzing focuses on where data is interpreted or emitted: HTML text, HTML attributes, JavaScript, URLs, JSON, SQL, shells, file paths, or logs. The same string can be harmless in one context yet dangerous in another. Thus, verifying only that JSON parses or satisfies a schema is insufficient.

A strong strategy combines schema-generated valid data, intentionally malformed variants, a corpus of historical bugs, and sink-specific values. Each fuzz case needs a clear oracle: what is accepted, what must be rejected, and what must never occur regardless of whether input is valid or invalid.

## 1. Distinguishing schema-aware and context-aware fuzzing

These two fuzzing directions test different defensive layers:

| Testing focus | Primary emphasis | Example questions |
|---|---|---|
| Schema-aware fuzzing | Structure, types, value ranges, and request/message limits | Are missing required fields rejected? Do numbers above `maximum` reach business logic? |
| Parser/protocol fuzzing | Bytes, encoding, syntax, and parser behavior | Do bad UTF-8, broken JSON, duplicate keys, or excessive nesting fail safely in the parser? |
| Context-aware fuzzing | How data is embedded and interpreted at sinks | Can a string with quotes break out of an HTML attribute or JavaScript string? |
| Semantic fuzzing | Business rules and cross-field relationships | Is a syntactically valid ID belonging to another tenant blocked? |
| Differential fuzzing | Discrepancies across parsers, serializers, or intermediaries | Do the gateway and application interpret the same bytes identically? |

Schema-aware fuzzing does not generate only invalid data. It must also generate valid data to test whether the application handles normal and boundary cases properly. If only bad payloads are generated expecting universal rejection, bugs occurring when valid data enters business logic or rendering can be missed.

Context-aware fuzzing must know where data travels. A string rendered in HTML text needs HTML text rules; the same string placed inside an attribute, script block, or URL requires a different oracle. Never use one generic "malicious character" set to conclude every sink is safe.

## 2. Identifying boundaries and oracles before fuzzing

Before writing generators, map the data flow:

1. **Sources:** HTTP requests, message queues, webhooks, file imports, environment variables, configuration, or data from other services.
2. **Parsing and schema:** decoders, JSON/XML parsers, DTO binding, schema validators, and byte/token limits.
3. **Transformations:** canonicalization, type conversion, normalization, string formatting, mapping, and business rule application.
4. **Sinks:** HTML templates, DOM APIs, JavaScript, URLs, JSON responses, SQL, shells, filesystems, logs, or downstream APIs.
5. **Side effects:** database writes, message publishing, file creation, external service calls, permission changes, or state updates.

For each boundary, define an observable and verifiable oracle. For example:

- Schema-invalid input must return a controlled error and produce no records, events, or side effects.
- Valid input must retain its intended meaning after parsing and mapping, without silently dropping fields or altering types out of contract.
- Data rendered in HTML must appear as encoded text/attributes; fuzz markers must never introduce unexpected nodes or handlers.
- Values used in SQL must pass through parameter binding; varying input data must never alter statement structure.
- Values passed to shells must be supplied as separate arguments via process APIs without spawning additional commands.
- File paths after canonicalization must stay under the permitted root directory; no reads or writes outside that boundary.
- Logs must contain no secrets, never forge line boundaries, and never break log collection systems.
- Parsers and applications must finish within configured time/memory bounds, even on unusual inputs.

Oracles should not rely solely on HTTP status codes. A request might return 400 yet still emit an event before failing; or return 200 after silently ignoring a valid field. Inspect responses, storage state, emitted messages, logs, and execution times in the test environment.

## 3. Generating data from schemas

For JSON APIs or messages, use the schema as the generation source. Generators should understand constraints such as:

- `type`, `required`, `enum`, `const`, and `oneOf`/`anyOf`/`allOf` branches.
- `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`.
- `minLength`, `maxLength`, `pattern`, `format`.
- `minItems`, `maxItems`, `uniqueItems`, property count limits, and object nesting.
- Rules for undeclared properties and cross-field relationships.

For each constraint, generate at least three groups: typical valid values, near-boundary valid values, and near-boundary invalid values. For example, with `amount` as an integer from 1 to 1000:

| Group | Example value | Expectation |
|---|---:|---|
| Typical valid | `25` | Accepted by schema; business logic continues checks |
| Valid lower bound | `1` | Accepted by schema |
| Valid upper bound | `1000` | Accepted by schema |
| Below bound | `0` | Rejected |
| Above bound | `1001` | Rejected |
| Wrong type | `"25"`, `25.5`, `true`, `null` | Rejected if contract permits integers only |
| Unusual representations | very long numbers, scientific notation, negative sign, JSON-invalid leading zeros | Parser/schema handles per rules without hanging or unintended coercion |

For strings, test lengths 0, 1, exact limit, one character over, multi-byte Unicode, combining characters, emojis, control characters, and whitespace-only strings. For enums, test each allowed value, near-matches with different casing, empty strings, and unknown values. For objects, test omitting each required field, `null` fields, undeclared fields, duplicate keys, and deep nesting.

Schemas often omit business invariants. For instance, `accountId` may match the pattern yet not exist or belong to another tenant. Add generators for cross-field relationships: totals must match line items, end dates cannot precede start dates, event types must match payloads, and referenced IDs must belong to the caller. Use controlled fixtures or database state so the oracle can determine expected results.

### Keeping both valid and invalid inputs

An effective fuzz loop can run in two modes:

- **Valid-by-construction:** the generator produces requests satisfying the schema and known invariants, then mutates them slightly while keeping them valid to exercise rare business branches.
- **Invalid-by-mutation:** starts from a valid seed and alters one property, removes a field, changes a type, corrupts encoding, exceeds a bound, or injects an unknown field. Changing only one or a few traits per iteration makes root-cause identification easier.

If the generator produces too much invalid data upfront, most fuzz runs stop at the parser and never reach business logic or sinks. Maintain a substantial share of valid seeds to probe deeper processing paths.

## 4. Context-aware fuzzing by data sink

Context-aware fuzzing generates values tailored to the sink and verifies how the application represents or passes them. Test suites should build a source -> transformation -> sink matrix rather than probing strings at a single endpoint.

### HTML text and HTML attributes

For HTML text, the oracle requires input content to render strictly as text. For HTML attributes, the oracle requires the value to remain inside that attribute without creating new attributes or breaking out of quotes. Use harmless markers containing special characters such as:

```text
<fuzz-marker>&"'`=</fuzz-marker>
```

Test double-quoted attributes, single-quoted attributes, URL attributes, and dynamically templated attributes. In browser tests, parse the rendered DOM and verify the marker creates no unexpected elements, event handlers, or URL schemes. Check actual output after template engines; testing only encoding helpers in unit tests can miss downstream decoding or string concatenation.

### JavaScript and DOM sinks

When data is passed into JavaScript, verify script-context serialization/encoding. Test strings containing quotes, backslashes, newlines, special Unicode characters, and `script`-closing sequences. Never splice untrusted data into code via string concatenation, `eval`, or `new Function`.

In the DOM, examine sinks like `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and dynamic execution APIs. When only plain text is needed, the oracle should require `textContent` or an equivalent API. If rich text is permitted, test the sanitizer using structured HTML corpora and confirm only allowlisted tags, attributes, and URL schemes survive.

### URLs and redirects

Fuzz each URL component according to its position: scheme, host, path segment, query parameter, and fragment. Try delimiters, percent-encoding, double encoding, dot/relative paths, slashes/backslashes, Unicode, and URLs with userinfo. Verify canonicalization follows documented rules and policies run on the canonical value.

The oracle for redirects is that the final destination must belong to the allowed host/scheme list—not merely matching an easily spoofed prefix check. The oracle for paths is that the selected route or resource stays within the permitted area. Encode each URL component via proper APIs; do not blindly encode a full URL and expect parsers to understand it properly.

### JSON and downstream APIs

Verify serializers produce valid JSON, distinguish `null` from missing fields per contract, leak no internal fields, and avoid manual JSON string concatenation. If JSON is embedded inside HTML or scripts, test the outer context as well: JSON serialization alone does not guarantee safety inside HTML.

Also fuzz headers, content types, charsets, duplicate keys, trailing tokens, and cases where proxies and applications interpret bodies differently. When signatures cover raw bodies, verify signatures on the exact wire bytes specified by the protocol before any canonicalization step.

### SQL, shells, and filesystems

For SQL, the oracle should confirm queries use prepared statements/parameter binding. Varying inputs with quotes, comment markers, or operators must never alter query structure. When input selects table/column names or sort order, use a dedicated enum/allowlist because placeholders normally bind values only, not identifiers.

For shells, prefer process APIs that accept an executable and separate argument array rather than building command strings. Fuzz whitespace, quotes, leading dashes, control characters, and metacharacters; confirm they are passed strictly as data. Place `--` before positional arguments where supported so values starting with `-` are not interpreted as options.

For filesystems, test `..`, slashes, backslashes, percent-encoding, Unicode normalization, trailing dots, special device names, and symlinks in isolated test environments. Canonicalize paths under OS rules, verify the result remains beneath the permitted root directory, and address race conditions on file open. Never rely solely on string prefix checks: `/safe/root-evil` starts with `/safe/root` yet is outside that directory.

### Logs and sensitive data

Fuzz CR/LF newlines, tabs, control characters, and bidirectional Unicode characters to test for log injection or line forgery. Oracles must verify each log event retains proper structure, values are encoded/escaped per log format, and secret fields such as tokens, passwords, and session IDs are masked or omitted. Never send raw fuzz payloads into real logs; use a test log sink and cap corpus volume.

## 5. Testing canonicalization and multi-layer encoding

A common vulnerability occurs when the validator, router, and sink observe different representations of the same data. For example, one layer checks a string before percent-decoding, another decodes once, and a third decodes again. Attackers can exploit the mismatch to bypass allowlists or access unintended resources.

Fuzz equivalent representation variants:

- Single and multiple URL percent-encoding; uppercase/lowercase hex escapes.
- Composed/decomposed Unicode forms and visually similar characters.
- Slashes and backslashes, dots, trailing spaces, null bytes, or control characters.
- Letter casing variations for case-insensitive identifiers.
- Strings HTML-encoded, URL-encoded, or JSON-escaped and decoded at another layer.

Enforce the invariant that each field is canonicalized by one explicit rule at one intentional boundary. After canonicalization, validator and sink must use the same canonical representation. Do not decode repeatedly until a string "looks normal"; do not normalize every field identically, as that can alter IDs, signatures, or business semantics. For signed data, follow the exact order of verification and canonicalization defined by the protocol.

For multi-context output, define context layering order. For instance, a URL placed inside an `href` attribute must first be constructed and validated as a URL, then encoded for an HTML attribute. URL encoding does not replace HTML attribute encoding, and HTML encoding does not validate URL schemes. Fuzz nested context combinations to verify each layer is handled properly.

## 6. Building corpora, mutations, and coverage

A corpus is a reusable set of fuzzing seeds. A useful corpus should contain:

- Minimal and full valid examples for each schema version, message type, and discriminator branch.
- Boundary values for lengths, numbers, arrays, nesting depths, and enums.
- Single-field invalid payloads, broken JSON, malformed encodings, and duplicate keys.
- Sink-specific strings featuring delimiters, escapes, Unicode, and harmless markers.
- Inputs that previously triggered bugs, crashes, timeouts, or bad state; kept to prevent regressions.
- Samples representing older producer versions and supported compatibility variants.

Mutations can flip bytes, insert/delete slices, switch JSON types, reorder fields, repeat keys, deepen objects, or mutate a single field for a target sink. Grammar-aware mutators keep JSON/XML valid to reach deeper logic; byte-level mutators uncover encoding and parser bugs. Use both, as each surfaces different classes of defects.

Coverage measures whether fuzzing reaches new code. Coverage-guided fuzzers prioritize inputs expanding execution branches; schema-aware generators add valid paths and business branches. Do not optimize solely for line coverage: track branch coverage, invoked handlers, reached sinks, and tested business states. Millions of fuzz iterations hitting only parse-error branches do not prove sinks were tested.

Set budgets per run: time, memory, corpus size, worker count, and request limits. Run tests in isolated environments with synthetic data, test accounts, and mocked downstream services. Never let fuzz targets send emails, process payments, delete data, or call production systems. If integration testing is needed, use a resettable sandbox.

## 7. Property-based test examples for schema and context

The example below illustrates structuring tests with Java/JUnit and a property-based library such as jqwik. This is pseudocode close to real APIs; generator names and JSON mapper wiring should be adapted to your project's library versions:

```java
@Property
void validAmountIsAccepted(@ForAll("validAmounts") int amount) {
    PaymentRequest request = new PaymentRequest(amount, "VND");

    Set<ConstraintViolation<PaymentRequest>> violations =
        validator.validate(request);

    assertThat(violations).isEmpty();
}

@Provide
Arbitrary<Integer> validAmounts() {
    return Arbitraries.integers().between(1, 1_000);
}

@Property
void outOfRangeAmountIsRejected(@ForAll("invalidAmounts") int amount) {
    PaymentRequest request = new PaymentRequest(amount, "VND");

    Set<ConstraintViolation<PaymentRequest>> violations =
        validator.validate(request);

    assertThat(violations).isNotEmpty();
}

@Provide
Arbitrary<Integer> invalidAmounts() {
    return Arbitraries.integers()
        .lessOrEqual(0)
        .or(Arbitraries.integers().greaterOrEqual(1_001));
}
```

Property-based tests can generate hundreds or thousands of values per run, uncovering edge cases missed by manual examples. When a test fails, libraries can usually shrink the input to a minimal failing case for easy reproduction. Move failing seeds into the regression suite once the root cause is identified.

For coverage-guided fuzzing in Java, Jazzer can feed byte arrays into parsers/handlers inside a harness:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.io.IOException;
import java.util.Set;

public final class JsonFuzzTarget {
    public static void fuzzerTestOneInput(byte[] data) {
        if (data.length > 64 * 1024) {
            return;
        }

        try {
            PaymentRequest request = objectMapper.readValue(
                data,
                PaymentRequest.class
            );
            Set<ConstraintViolation<PaymentRequest>> violations =
                validator.validate(request);
            if (!violations.isEmpty()) {
                return;
            }

            // Invoke pure logic only; never trigger side effects in a fuzz harness.
            paymentRequestInvariant(request);
        } catch (IOException expected) {
            // Invalid input is a normal outcome during fuzzing.
        }
    }
}
```

The harness must distinguish expected input errors from real bugs. Never catch `Throwable` or swallow all `RuntimeException`s, as doing so hides bugs, assertion failures, or resource errors. In integration tests, do not call services with side effects; if business logic must be tested, use a fake repository and record calls to verify rejected input stops before mutations.

For context sinks, properties can verify invariants such as "the input string renders as text without creating new elements." Browser tests can build fixture pages, render fuzz values, parse the DOM, and compare nodes/attributes against expected structures. For SQL, verify query templates stay unchanged and values are bound separately. For shells, replace the executable with a test stub that logs received arguments.

## 8. Triaging bugs and handling fuzz results

When fuzzing uncovers a failure, record the minimized input, initial seed, code/library versions, configuration, environment, sanitized stack trace (with secrets stripped), and before/after state. Shrinking or corpus minimization strips unnecessary bytes while still reproducing the issue. A good report identifies the violated boundary, reproduction conditions, and observed impact.

Classify findings:

- **Unexpected crashes or exceptions:** inspect parsers, mappers, custom deserializers, and error handlers; determine whether they can cause denial of service or bypass validation.
- **Timeouts or abnormal resource spikes:** measure CPU, heap, allocations, query counts, and latency; verify limits are applied before expensive steps.
- **Wrong results or invalid state:** pinpoint which transformation, canonicalization, or mapping altered data meaning.
- **Context violations:** identify the sink, encoding type, or data path that allowed markers to escape context.
- **False positives:** confirm whether the oracle matches the contract; never relax a validator just to turn a test green without understanding the cause.

Do not treat every exception as a vulnerability. A parser rejecting malformed JSON is correct behavior; the issue is an unhandled exception leaking internal details, crashing an entire worker, or triggering side effects before rejecting. Conversely, do not treat a 4xx response as sufficient proof if the system still wrote data or emitted events.

Every confirmed bug should become a stable regression test. Re-run regression suites whenever changing parsers, serializers, frameworks, template engines, sanitizers, reverse proxies, or URL libraries. Such changes can alter input and output interpretation even when business code stays untouched.

## Input/output fuzzing design checklist

- [ ] Mapped data sources, parsers, validators, transformations, sinks, and side effects.
- [ ] Built generators for schema-valid data and near-boundary invalid data.
- [ ] Covered types, required fields, `null`, enums, lengths, numbers, collections, nesting, and unknown fields.
- [ ] Prepared corpora for HTML, attributes, JavaScript, URLs, JSON, SQL, shells, filesystems, and logs.
- [ ] Defined per-context oracles verifying responses as well as state and side effects.
- [ ] Fuzzed canonicalization, multi-layer encoding, duplicate keys, and parser differentials.
- [ ] Combined grammar-aware and byte-level mutations; kept valid seeds to reach deeper business logic.
- [ ] Bounded runtime, memory, body size, item counts, and side effects inside a sandboxed environment.
- [ ] Saved, minimized, and promoted bug-reproducing inputs into the regression suite.
- [ ] Re-ran fuzzing/regression suites when upgrading parsers, serializers, frameworks, or changing sinks.

Schema-aware fuzzing tests whether the application enforces its data contract and resource bounds. Context-aware fuzzing tests whether data remains safe when interpreted at its destination. Combining both approaches with clear oracles, controlled corpora, and regression tests uncovers bugs both at parse boundaries and across transformation and output steps.
