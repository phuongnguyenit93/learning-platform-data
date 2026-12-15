# Length validation — Input length limit specification

## 1. Why is "maximum 100 characters" not a complete requirement?

An API states that display names may be at most 100 characters long. The UI counts visible characters, the Java service uses `String.length()`, and the storage system limits byte count. The same string can be accepted by the UI, rejected by the API, or fail only when written to storage.

This mismatch does more than cause UX bugs. Oversized inputs can consume memory, prolong parsing time, spike regular expression costs, bloat queues, or trigger silent truncation. If a value serves as an identifier, silent truncation can even collapse two distinct inputs into the same value.

In the Input Validation chapter, **length validation** checks input size according to a specified unit and processing stage. The goal is to translate risk into measurable and verifiable requirements: accepting valid business data, capping processing costs, and rejecting over-threshold input before unintended effects occur.

A length specification should state:

- Target measured: whole request, single field, each element, or total of a list.
- Measurement unit: byte, UTF-16 code unit, Unicode code point, or grapheme cluster.
- Measurement timing: before decoding, after decoding, after normalization, or before writing to destination.
- Lower and upper bounds, and whether boundary values are inclusive.
- Rules for missing fields, `null`, empty strings, and whitespace.
- Behavior on overflow and evidence showing no business effects occurred.

Thresholds in this lesson are design examples, not mandatory standard values for every application.

## 2. Length must be tied to a concrete unit

### 2.1. Byte

Bytes suit limits on wire data, buffer sizes, files, messages, or storage targets with byte constraints. For text, specify the encoding.

For instance, a string's UTF-8 byte length cannot be inferred by multiplying character count by a constant and treating that as actual bytes. The system must measure or compute according to the agreed encoding.

Also distinguish:

- Bytes of the still-compressed HTTP body.
- Bytes after decompression.
- Bytes of JSON, including braces, quotes, and escapes.
- Bytes of the string value after parsing and re-encoding as UTF-8.

These four quantities are not the same. A limit on the first does not replace limits on the other three.

### 2.2. UTF-16 code unit

Java's `String.length()` returns the number of UTF-16 code units. A supplementary character outside the Basic Multilingual Plane is represented as a surrogate pair, taking two code units. This is not necessarily the number of user-perceived characters. This behavior is documented in the [Java String API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html).

Limiting by code units is still valid when chosen intentionally, such as bounding work early on a Java string. The problem is calling it "characters" and letting parties implement different counting methods.

### 2.3. Unicode code point

A code point is a unit of Unicode representation. An accented character can be represented as a precomposed code point or as a base letter plus combining mark. Therefore, code point count also does not always equal user-perceived character count.

A string containing unpaired surrogates must be handled per the input contract. Counting code points does not prove a string is well-formed Unicode: Java can still count an unpaired surrogate as a code point. If the requirement accepts valid Unicode only, verify that separately.

### 2.4. Grapheme cluster

An extended grapheme cluster is a segmentation unit close to user-perceived characters. A letter with accents or an emoji sequence may span multiple code points yet fall within a single cluster.

If choosing this unit, the specification must state the algorithm or library, Unicode version, and any customizations. "Count visible characters" is too vague for two systems to implement independently. Refer to the definition in [Unicode UAX #29](https://www.unicode.org/reports/tr29/).

A cluster can contain many code points. Thus, cluster limits for UX must be paired with data-size limits to protect resources; cluster count alone should not serve as a memory cap.

### 2.5. Comparison examples

The table below measures strings exactly as represented, prior to any separate normalization policy:

| String | Code point representation | UTF-16 code units | Code points | UTF-8 bytes | Grapheme clusters under default segmentation |
|---|---|---:|---:|---:|---:|
| `A` | U+0041 | 1 | 1 | 1 | 1 |
| Precomposed `é` | U+00E9 | 1 | 1 | 2 | 1 |
| `e` + combining acute accent | U+0065 U+0301 | 2 | 2 | 3 | 1 |
| `😀` | U+1F600 | 2 | 1 | 4 | 1 |
| `🇻🇳` | U+1F1FB U+1F1F3 | 4 | 2 | 8 | 1 |

When a specification says "maximum length 1," both the unit and normalization step determine acceptance. This is why ASCII-only test suites often miss inconsistencies.

## 3. Separating business limits from resource limits

These two limit types solve different problems.

**Business limits** define what data makes sense for the product. For example, a public description has at most 2,000 code points after normalization, or a display name has at most 40 grapheme clusters.

**Resource limits** define how much work the system permits itself to do. For example, a decompressed request body is at most 16 KiB, each list has at most 50 elements, and each string has a size cap before running complex processing.

An input can be valid for UX yet exceed resource budgets. A letter stacked with many combining marks is an example: cluster count is small while code points and bytes can be large.

Conversely, a small request can still violate business rules. An empty description takes very few bytes yet fails a minimum-one-code-point requirement.

A text field's policy can be expressed as simultaneous conditions:

```text
required(value)
AND well_formed_unicode(value)
AND min_points <= code_point_count(canonical_value) <= max_points
AND utf8_bytes(canonical_value) <= max_field_bytes
AND request_budgets_are_satisfied
```

These conditions do not replace content checks, authorization, parameterized queries, or output encoding. Short attack strings can still fit completely within length limits.

## 4. Placing checks at the right processing stage

An illustrative pipeline:

```text
Read data with actual byte cap
          |
          v
Bounded decompression, if protocol supports it
          |
          v
Decode and parse with size / depth budgets
          |
          v
Validate types, required fields, and well-formed Unicode
          |
          v
Contract-permitted normalization
          |
          v
Check min / max in business units and target bytes
          |
          v
Use the exact validated value for business logic
```

### 4.1. Block before large allocations

If the application reads the entire body into memory before checking length, that limit does not protect the read phase. Enforce limits right at the receiving layer or via bounded reading with an actual budget.

Do not trust `Content-Length` alone. Limits must apply to actual bytes received or processed, including when the transport does not provide a reliable upfront length. When compressed data is supported, apply a separate cap to decompressed data along with appropriate time and resource bounds.

Request caps, field counts, structural depth, and element counts complement one another. An object containing many short fields can still create high overhead even if each individual field is valid.

### 4.2. Check semantics on the representation that will be used

Suppose the system specifies storing descriptions in NFC form. Business limit checks must apply to the NFC value that will be stored, not check one variable and write another.

Normalization can change representation and unit counts. Do not assume normalization always shortens strings. At the same time, pre-normalization input still needs a technical cap so the system does not process an enormous string only to learn the final result is short enough.

Java provides normalization forms via the [Normalizer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html). Choosing NFC, NFKC, or raw preservation is a data contract decision, not a hygiene step applied blindly to every field.

### 4.3. Do not arbitrarily normalize credentials and opaque identifiers

Passwords, tokens, signatures, opaque identifiers, and signed data must follow their protocols. Auto-trimming, case folding, or normalizing before checking can alter the value the sender intended to verify.

If a protocol specifies credential length in bytes or a concrete ASCII format, use that exact rule. Do not reuse a free-text description validator to handle credentials.

### 4.4. Check destination compatibility after transformations

Data may be serialized to a message, encoded for another protocol, or placed in storage with different limits. Those steps can add overhead or change size.

A field meeting UTF-8 limits in the API does not prove the full serialized message meets the broker's limits. The contract needs a budget for the full target representation, or proof that input limits guarantee it.

Do not decode repeatedly until a string "stops changing." Each decoding layer must carry protocol-defined responsibilities, avoiding situations where the validator and downstream consumer see two different values.

## 5. Specifying fields as contracts

A contract table is more useful than "text max 2,000 characters":

| Attribute | Illustrative policy for `description` |
|---|---|
| Type | JSON string |
| Missing field | Reject on create; PATCH rules defined separately |
| `null` | Reject |
| Empty string | Reject |
| Whitespace | Do not auto-trim; "not whitespace-only" is a separate rule if needed |
| Malformed Unicode | Reject; do not silently substitute bad data and continue |
| Business normalization | NFC |
| Business length unit | Unicode code points after NFC |
| Business bounds | 1 to 2,000, inclusive |
| Field size cap | 6,000 UTF-8 bytes after NFC |
| Pre-normalization technical cap | 8,192 UTF-16 code units for parsed Java input |
| Illustrative request cap | 16 KiB after decompression; other pre-parse caps defined by endpoint |
| On violation | Return stable error code, no silent truncation, no business state writes |
| Value passed to business logic | The exact NFC value that passed checks |

The 8,192 code-unit cap is an additional technical limit, not another phrasing of the 2,000 code-point limit. A request can be rejected for exceeding the technical cap even if a subsequent transformation could produce a shorter value. This behavior must be documented clearly for clients.

For PATCH cases, distinguish "field omitted" from "empty string sent" and "`null` sent to clear." Do not let the validator decide update semantics by collapsing all three into the same value.

For display names using grapheme clusters, another contract might specify at most 40 clusters alongside separate code-point and byte caps. Do not apply the `description` table by default to every field.

## 6. Verifiable security requirement set

The codes below illustrate how to turn policy into requirements and evidence. They must be tied to specific endpoints, fields, and owners.

### LEN-01 — Publish measurement units and representation

Every length-limited field must specify measurement unit, processing stage, inclusive or exclusive bounds, and rules for missing/null/empty. If using grapheme clusters, specify the segmentation method.

**Evidence:** API contract, field specification, and shared test vectors between client and server.

### LEN-02 — Server enforces independently of UI

The server must enforce limits across all untrusted data entry paths. Client-side validation assists early feedback only; requirements remain active when calling APIs directly or tampering with requests.

**Evidence:** UI-bypass tests, plus the same scenarios through relevant APIs, imports, and consumers.

### LEN-03 — Limit before resource-intensive processing

The system must enforce actual size limits before unbounded reads or parsing, and before resource-heavy operations. Parsers, decompression, nested structures, and lists must have appropriate budgets.

**Evidence:** Ingress/parser configurations and over-limit tests proving requests are blocked at the intended layer.

### LEN-04 — Validate and act on the same normalized value

If the contract permits normalization, the system must perform the defined transformation, validate the transformed value, and use that exact value for business logic or storage.

**Evidence:** Unicode equivalence test vectors; inspect the value actually persisted and passed downstream.

### LEN-05 — Reject over-limit input, no silent truncation

Inputs exceeding limits must be rejected per contract. Never use substring, byte slicing, database column behavior, or serializers to silently turn them into accepted values.

**Evidence:** Over-boundary tests; no truncated data, identifier collisions, or partial business writes.

If the product has a preview truncation feature, treat that as a separate function: define truncation unit, truncation indicator, where original data stays, and which outputs allow truncation. Never use previews as identifiers or credentials.

### LEN-06 — Cover total size and element count

For collections or batches, enforce element count limits, per-element limits, and an appropriate total budget. Account for nested structures within the input scope.

**Evidence:** Test many short fields, many near-boundary elements, and nested objects; not just a single long string.

### LEN-07 — Stable errors, no payload echo

Validation errors should indicate field, limit type, and unit when appropriate, without echoing full user data into responses or logs. Infrastructure layers may return their own errors while preserving rejection semantics and zero business effects.

**Evidence:** Responses and observability events for long or sensitive inputs; bounded error sizes.

### LEN-08 — Storage targets do not silently loosen or alter the contract

Database, message broker, and downstream constraints must be compatible with the validated representation. Configuration, encoding, or library updates affecting counting must undergo review and compatibility tests.

**Evidence:** Boundary integration tests with real configurations; verify no unintended truncation or transcoding.

OWASP recommends per-field limits and request limits prior to buffering or parsing. The requirement IDs in this lesson illustrate a specification for a hypothetical system, not requirement names defined by OWASP. See [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## 7. Java example: checking code points and bytes after NFC

The example below validates the `description` field after the request has been parsed under appropriate bounds. It does not replace upstream body limits, decompression limits, or parser configuration.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public final class DescriptionLengthValidator {
    private static final int RAW_MAX_UTF16_UNITS = 8_192;
    private static final int MIN_CODE_POINTS = 1;
    private static final int MAX_CODE_POINTS = 2_000;
    private static final int MAX_UTF8_BYTES = 6_000;

    public static final class ValidatedDescription {
        private final String value;

        private ValidatedDescription(String value) {
            this.value = value;
        }

        public String value() {
            return value;
        }
    }

    public static final class ValidationFailure
            extends IllegalArgumentException {
        private final String code;

        private ValidationFailure(String code) {
            super(code);
            this.code = code;
        }

        public String code() {
            return code;
        }
    }

    public static ValidatedDescription validate(String raw) {
        if (raw == null) {
            throw failure("DESCRIPTION_REQUIRED");
        }

        // Work cap on already-parsed String, not request cap.
        if (raw.length() > RAW_MAX_UTF16_UNITS) {
            throw failure("DESCRIPTION_RAW_TOO_LARGE");
        }

        requireWellFormedUtf16(raw);

        String canonical = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        int points = canonical.codePointCount(
                0, canonical.length());

        if (points < MIN_CODE_POINTS) {
            throw failure("DESCRIPTION_TOO_SHORT");
        }

        if (points > MAX_CODE_POINTS) {
            throw failure("DESCRIPTION_TOO_LONG_CODE_POINTS");
        }

        int bytes = canonical.getBytes(
                StandardCharsets.UTF_8).length;

        if (bytes > MAX_UTF8_BYTES) {
            throw failure("DESCRIPTION_TOO_LARGE_UTF8");
        }

        return new ValidatedDescription(canonical);
    }

    private static void requireWellFormedUtf16(String value) {
        for (int i = 0; i < value.length(); i++) {
            char current = value.charAt(i);

            if (Character.isHighSurrogate(current)) {
                if (i + 1 >= value.length()
                        || !Character.isLowSurrogate(
                                value.charAt(i + 1))) {
                    throw failure("DESCRIPTION_INVALID_UNICODE");
                }
                i++;
            } else if (Character.isLowSurrogate(current)) {
                throw failure("DESCRIPTION_INVALID_UNICODE");
            }
        }
    }

    private static ValidationFailure failure(String code) {
        return new ValidationFailure(code);
    }
}
```

A caller uses the result as follows:

```java
DescriptionLengthValidator.ValidatedDescription checked =
        DescriptionLengthValidator.validate(requestDescription);

// Forward only the validated value; do not reuse requestDescription.
profileService.updateDescription(profileId, checked.value());
```

Design points to understand:

- `raw.length()` is a work cap in code units, not mislabeled as business character count.
- Invalid surrogates are rejected before normalization and encoding.
- Business length is measured in code points on the NFC value.
- UTF-8 bytes are checked separately because 2,000 code points can exceed 6,000 bytes.
- Exceptions carry only fixed error codes, without input data.
- The returned result is the exact validated value; callers do not repeat the transformation.

Measuring bytes via `getBytes` allocates an additional byte array. In the example, work is already bounded by prior caps. For large data or binary streams, use bounded processing that does not allocate the entire payload just to check length.

This is not a checker for all description content. A whitespace-only string or a short string with dangerous content can pass length validation. Content rules and point-of-use protections still require separate design.

## 8. Do not use silent truncation instead of validation

The following approach mutates data rather than rejecting it:

```java
// Anti-pattern: caller does not know the value was altered.
String shortened = input.substring(0, Math.min(input.length(), 100));
repository.save(shortened);
```

Besides failing the rejection contract, slicing by code units can split a surrogate pair. Slicing a UTF-8 byte array at an arbitrary offset can corrupt character encoding. Even slicing at code-point boundaries can split a grapheme cluster.

For identifiers, truncation is especially dangerous. Two long names sharing a prefix may be stored as the same name. If one component checks uniqueness on the original input while storage truncates data, the check result and stored result no longer mean the same thing.

When a product genuinely wants previews, treat that as a separate feature: specify truncation unit, truncation marker, where original data is preserved, and which outputs allow truncation. Never use previews as identifiers or credentials.

Likewise, do not catch a "data too long" database error, truncate, and retry. Doing so turns a destination safety constraint into silent data corruption.

## 9. Designing boundary and Unicode test matrices

Given lower bound `m` and upper bound `M`, test values around the boundaries:

```text
m - 1, m, m + 1, M - 1, M, M + 1
```

Each case must use the exact contract unit. If `M` is in code points, construct a string of `M` code points; do not construct `M` code units and assume the two counts match.

For the `description` contract in this lesson:

| Data | What must be proven |
|---|---|
| Missing field or null | Rejected per required rule |
| Empty string | Fails minimum of one code point |
| ASCII of length 1, 2,000, and 2,001 | Bounds inclusive; rejects over code-point bound |
| 1,500 emoji `😀` | 1,500 code points, 6,000 bytes: meets both relevant bounds |
| 1,501 emoji `😀` | Under 2,000 code points yet exceeds 6,000 bytes |
| 2,000 emoji `😀` | Demonstrates code-point limit does not replace byte limit |
| `e` + combining U+0301 and precomposed `é` | Same NFC value is validated and forwarded |
| String with many combining marks | Cluster count not confused with data size |
| Lone surrogate | Rejected per well-formed Unicode policy |
| Input exceeding 8,192 code units before normalization | Blocked at technical cap |
| JSON payload exceeding whole-request limit | Blocked before field-processing stage |

These cases test distinct constraints. A test exceeding code points that also exceeds bytes is insufficient to prove the byte-limit branch works independently.

When testing the 6,000-byte cap specifically, build samples of 5,999, 6,000, and 6,001 bytes that still fit within the code-point limit. Combine ASCII characters with emoji to hit exact byte counts rather than repeating only one 4-byte character type.

For policies based on grapheme clusters, include tests with combining marks, flags, zero-width-joiner emoji sequences, and strings relevant to supported languages. Record the segmentation library version so upgrades do not silently shift boundary outcomes.

## 10. Test the processing path, not just the counting function

A correct validator function does not prove the endpoint is protected. Verify it actually sits on every path that creates or modifies data.

### 10.1. Bypassing the client

Send requests directly with over-limit fields instead of entering them only through UI inputs. Verify the server rejects them even when the client runs no checks.

If the UI uses a counter with a different unit than the server, fix the contract or display the corresponding limit clearly. Do not use the frontend as the source of truth for security decisions.

### 10.2. Import, batch, and message paths

CSV imports, admin tools, sync jobs, and queue consumers can also feed data into the same business logic. They need appropriate limits at their boundaries and semantic checks before writing.

An internal queue does not automatically make message content trustworthy. The source might be another service, a replay, or data built from external input.

### 10.3. Storage targets and downstream

For values right on the boundary, verify stored and read-back data is not truncated or altered outside prescribed normalization. Forward to downstream systems in actual representations to verify overhead and encoding constraints.

Do not infer from a column type name that limits are always measured in the same unit. Data type semantics, charsets, collations, and error modes must be verified against the actual database system.

### 10.4. Business effects

When input is invalid, create no partial records, send no business emails, and emit no success messages before detecting the error. For batches, define clearly whether to reject the whole batch or return per-item results.

An error response is insufficient evidence if the system performed side effects beforehand. Tests must observe post-request state and emitted effects.

## 11. List limits and total data limits

Suppose an endpoint allows at most 50 labels, each at most 40 code points. Checking only each label does not stop a caller from sending one million labels. Checking only the label count also does not stop one label from being millions of code points long.

Specify simultaneously:

```text
item count <= 50
length of each label <= 40 code points
UTF-8 bytes of each label <= field threshold
total decoded data <= request budget
structure depth and node count <= parser budget
```

When summing sizes of multiple elements in a finite integer type, addition must not overflow and produce a falsely small sum. Check by subtracting from remaining budget before adding, or use overflow-checking addition.

Do not wait to collect an entire collection before checking item count if the parser or protocol permits early cutoff. For streams, enforce limits while reading.

Caps must align with product needs. If each element is allowed at the max boundary yet a whole batch cannot hold every element at that boundary, the contract must state the total budget clearly; clients should not have to guess from random failures.

## 12. Error responses and operational observability

An illustrative error:

```json
{
  "code": "FIELD_LENGTH_EXCEEDED",
  "field": "description",
  "unit": "unicode_code_points_after_nfc",
  "max": 2000,
  "requestId": "req-demo-731"
}
```

The response need not copy back the rejected field. For secret data, even echoing a prefix or exact length must be evaluated by purpose; information returned to the client should be only what is necessary.

The endpoint must define HTTP codes or equivalent protocol error mechanisms. A whole-body error at the gateway may differ from a post-parse field-length error. Different layers do not have to emit identical payloads, yet callers must be able to distinguish invalid input from internal errors.

Logs or metrics should use rule codes, normalized endpoints, and outcomes. Never use input values as metric labels; doing so both leaks data and inflates time-series cardinality.

Also limit the number of errors returned per request. An object with thousands of invalid fields should not produce an error response larger than the budget set for the request itself.

If monitoring processing time, memory usage, or bytes read before rejection, define thresholds from real budgets. Do not pick a universal millisecond number and treat it as a security standard for every system.

## 13. Confusions to avoid

| Confusion | Consequence | Clearer specification |
|---|---|---|
| Undefined "characters" | Client and server reject differently | Specify unit, encoding, and representation |
| Limiting only in the UI | Direct API calls bypass completely | Server validates every entry path |
| Checking after reading full body | Memory already consumed before rejection | Enforce bounds during reading and parsing |
| Measuring pre-normalization, storing post-normalization | Validated value differs from used value | Validate and use the same canonical value |
| Cluster limit replacing all caps | Low-cluster strings can still be huge | Add byte/code-point and request caps |
| Silent truncation to fit column | Data loss or identifier collisions | Reject explicitly and run integration tests |
| Checking only individual elements | Total collection remains unbounded | Limit item count and total budget |
| Valid length means safe content | Short strings can still cause injection | Keep context-appropriate usage controls |
| Logging raw input on validation failure | Turns error path into data leak | Log error codes and minimal metadata |
| Using prose validator for tokens | Alters opaque credentials | Apply protocol-specific contracts |

## 14. Requirement-authoring exercise

A profile service receives `displayName`, `description`, and a `tags` list. The UI currently uses a character counter, the Java backend uses `String.length()`, and the search system has a per-message byte limit.

Create a verifiable specification:

1. Choose the business unit for each field and justify it based on user needs.
2. Define technical caps before parsing, before normalization, and at the message destination.
3. Specify missing, null, empty, and whitespace rules for create and update operations.
4. State which normalizations are permitted and how to ensure the exact validated value is used.
5. Write boundary tests using ASCII, accented Vietnamese, emoji, and combining marks.
6. Test tag count, individual tag length, and total request size with separate cases.
7. Specify evidence proving rejected requests cause no business side effects.
8. Design errors clear enough for clients to fix data without echoing sensitive payloads.

The deliverable should be a contract with units, stages, thresholds, and evidence. Picking an annotation named "Size" or a UI attribute named "max" is merely an implementation step after that contract is clear.

## 15. References

- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): per-field limits and pre-processing input controls.
- [Java String API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): semantics of UTF-16 code units and code point APIs.
- [Java Normalizer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms.
- [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters and segmentation rules.

When incorporating length validation into security requirements, what matters is specifying what the system measures, where it measures it, and what it does when limits are exceeded. A clear contract allows development, testing, and operations teams to verify the same behavior across the entire data path.
