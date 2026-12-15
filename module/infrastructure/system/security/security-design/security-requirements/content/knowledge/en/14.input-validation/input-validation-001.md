# Input Validation Requirements — Input validation requirement

## 1. From "input checking" to a verifiable security requirement

A system that receives syntactically valid data can still perform an invalid operation. For example, JSON containing a purchase quantity of `-3` may be parsed successfully, yet must not be allowed to create an order. Conversely, a note containing a single quote can be completely valid; blocking that character does not prove the system is protected against SQL injection.

An **input validation requirement** precisely describes which data is accepted at a trust boundary, how validity is determined, and how the system behaves when data fails to meet the contract. The necessary output is a condition that developers can implement, testers can observe, and risk owners can sign off on.

In security requirements design, the statement "all input must be safe" is too vague. It fails to answer which input, safe for which operation, within what limits, and how it is rejected.

Compare:

> Vague requirement: The system must validate the quantity.

> Verifiable requirement: At the order creation API, the server must require `quantity` to be an integer from 1 to 100, inclusive. Missing fields, null values, strings, decimals, or out-of-range values must be rejected before creating an order, reserving inventory, or emitting business events.

The second sentence links four components: **checkpoint → valid domain → failure behavior → observable evidence**. This is the core of this lesson: turning data-related risks into concrete, measurable requirements tied to the processing architecture.

The endpoints, requirement IDs, parameters, and error codes below are an **illustrative design for an ordering service**, not default limits mandated by a security standard.

## 2. Identifying data and boundaries to control

Before writing rules for each field, you must know where data enters and who can modify it. "Internal data" is not enough to conclude data is trustworthy: a message might have been constructed from an external request, or a legacy record might have been imported before the current rules existed.

In the ordering example, the entry paths to identify include:

| Entry path | Typical data | Questions to answer in the specification |
| --- | --- | --- |
| HTTP body | Product ID, quantity, delivery note | Which exact types, which fields are required, are extra fields accepted? |
| Path and query | Order ID, filters, page number | Are duplicate parameters, negative values, or oversized ranges allowed? |
| Client-sent headers | Client tracking ID, version selection | Which headers are used, what are their limits, are they trusted identity data? |
| Messages from other systems | Partner order import requests | Which schema version applies, how are invalid messages handled? |
| Batch import files | Order line items | Limits on both the whole file and each line, how are partial errors handled? |

This table does not mean every entry path shares a single validator. An HTTP request can return a response immediately; an invalid message requires an acknowledgment, quarantine, or error-handling policy appropriate to the broker. Requirements must be tied to the actual path, rather than just citing a generic utility function.

For an order request, the processing sequence can be described as follows:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Enforce size and format limits]
    B --> C[Decode and parse per contract]
    C --> D[Validate structure and values]
    D --> E[Authorize and check business state]
    E --> F[Persist changes with consistency protection]
    B -->|Fail| R[Controlled rejection]
    C -->|Fail| R
    D -->|Fail| R
    E -->|Fail| R
~~~

The diagram illustrates the processing order for the **order payload**. Connection authentication, caller authentication, rate limiting, and header checks may occur earlier or interleave depending on the architecture. The diagram should not be interpreted as requiring the entire body to be parsed before any identity controls.

## 3. Types of conditions commonly needing specification

To avoid using the single word "validate" for different purposes, separate conditions by the question they answer:

| Condition type | Question | Example in the ordering service |
| --- | --- | --- |
| Structure | Does the payload have the supported shape? | Root must be an object, with no fields outside the contract |
| Type and syntax | Is the data represented in the right format? | `quantity` must be an integer JSON token, not string `"2"` |
| Value domain | Does the value belong to the allowed set? | `quantity` is in `[1, 100]` |
| Cross-field relationship | Are values consistent with one another? | If a date range is supported, end date is not before start date |
| Business state | Is the operation valid for the current state? | The product is still available for sale when creating the order |
| Access control | Is the caller allowed to act on the object? | The caller may order products in the current tenant's catalog |
| Resource limits | Can an input force excessive resource consumption? | Both body size and parse depth have bounds |

OWASP distinguishes syntactic validation from semantic validation and recommends defining the accepted input domain. Validating identifier format does not replace access control checks. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

A requirement may reference multiple condition types, yet each condition should have its own criteria. For instance, "valid product ID" has at least three distinct meanings:

- The string matches the ID format.
- The ID points to an existing product currently for sale.
- The caller is permitted to order that product in the current context.

Even if all three return the same external message to limit information disclosure, the system still needs to distinguish the internal root cause according to the logging policy. Returning the same response does not mean the three checks are the same check.

## 4. Structure of a sufficiently clear requirement

A useful specification should record both acceptance conditions and failure consequences. A template such as the following can be used:

~~~text
ID:
Risk addressed:
Scope and enforcement point:
Input source:
Acceptance criteria:
Representation/normalization rules:
Failure behavior:
Prohibited side effects:
Acceptance evidence:
Owner:
~~~

Not every project needs a lengthy form for every field. When multiple fields share an endpoint, a contract table can capture data domains; general requirements describe parsing, errors, and resource limits. What matters is that implementers do not have to guess decisions that affect security.

Frequently missed details include:

**Missing, null, and empty.** Omitting `deliveryNote`, sending `null`, and sending `""` are three different data states. The project must decide whether to unify them or preserve their distinct meanings.

**Units of limits.** "Maximum 500 characters" does not specify whether it counts UTF-8 bytes, UTF-16 code units, Unicode code points, or visible characters. Choosing different units can cause frontend, backend, and database to disagree.

**Ranges and inclusivity.** Write `[1, 100]` explicitly instead of "from 1 to 100" if the team risks interpreting the endpoints differently.

**Type coercion.** If a client sends `"2"` or `2.0`, does the server automatically convert it to an integer? Having an `Integer` in the final DTO does not prove the original input complied with the contract.

**Disallowed fields.** Decide explicitly how to handle `price`, `approved`, or `tenantId` when they do not belong in a public request. Hiding them from the UI form does not stop a client from sending them.

**Timing of checks.** Must a condition hold before writing data or before emitting any message? Writing only "before processing" allows implementers to validate after side effects have already occurred.

## 5. Illustrative contract for the order creation API

Suppose the service exposes `POST /orders`, accepting JSON to order one product type per order. Sale price and execution tenant are determined by the server from trusted context. Clients must not set those values in the body.

### 5.1. Field contract

| Field | Required | Acceptance contract |
| --- | --- | --- |
| `productId` | Yes | ASCII string, length 1–64; full match against `[A-Za-z0-9][A-Za-z0-9_-]{0,63}` |
| `quantity` | Yes | JSON number token in integer form without decimal fraction or exponent; value from 1 to 100 |
| `deliveryNote` | No | If present, must be a string; after NFC, at most 500 Unicode code points and 2,000 UTF-8 bytes; empty string accepted |
| Other fields | Not accepted | Any field name outside the three above causes the request to be rejected |

Additional rules for this contract:

1. Field names are case-sensitive: `productId` differs from `ProductId`.
2. Do not auto-trim, change case, or URL-decode `productId`.
3. `quantity` rejects string, boolean, null, array, or object; `2.0` and `2e0` are also rejected under this endpoint's representation policy.
4. Omitting `deliveryNote` means "no note"; `null` is not accepted.
5. Notes allow Vietnamese text, punctuation, and emoji; control code points in category Cc are disallowed, except tab U+0009 and newline U+000A.
6. Reject lone surrogates in Unicode strings after decoding. The decoder and parser must enforce this before field validators run.
7. Reject duplicate JSON field names, even when both occurrences have the same value.
8. Root must be a JSON object. Do not accept an array or scalar value instead.

The phrase "integer token" here is an API-specific policy, stricter than asking whether the mathematical value is an integer. It requires the JSON reading layer to still observe the token form; a mapper that silently turns `2.0` into `2` can erase the evidence needed for the check.

Example accepted for structure and values:

~~~json
{
  "productId": "BOOK_101",
  "quantity": 2,
  "deliveryNote": "Gọi trước khi giao, cảm ơn!"
}
~~~

Example that must be rejected:

~~~json
{
  "productId": "BOOK_101",
  "quantity": "2",
  "price": 1,
  "approved": true
}
~~~

The second payload violates both the type of `quantity` and the allowed set of field names. The error specification must decide whether to return one error or a bounded list of errors; do not let the number of returned errors grow unbounded with the payload.

### 5.2. Request-level limits

In this example, the design team chooses:

| Attribute | Illustrative limit |
| --- | --- |
| Media type | Accept `application/json` only per endpoint contract |
| Encoding | Valid UTF-8; do not silently replace malformed bytes with a replacement character |
| Content encoding | Compressed bodies are not supported on this endpoint; reject content encodings outside policy |
| Body size | Maximum 8,192 payload bytes before parsing, including JSON whitespace |
| JSON depth | Maximum 4 nested containers; root container counts as level 1 |
| Field errors in response | Maximum 3 entries |
| Duplicate JSON fields | Reject before mapping to a business object |

Body size limits must be enforced based on the actual amount of data read, not merely by trusting `Content-Length`. The system also needs a corresponding policy when the request is streamed without a known total length upfront.

These numbers must be revisited if the API changes to multi-line orders or richer data. "Having a limit" is not enough; limits must fit valid traffic and be placed on the component that actually reads or allocates the data.

RFC 8259 allows implementations to set limits on size, depth, and numeric range. The RFC also notes differences between implementations when an object contains duplicate member names. Therefore, do not assume every parser or gateway naturally behaves the same way. [RFC 8259, Sections 4 and 9](https://www.rfc-editor.org/rfc/rfc8259.html).

## 6. Security requirement set and risk traceability

The contract can be translated into independent requirements for assignment and sign-off:

| Illustrative ID | Risk | Requirement | Required evidence |
| --- | --- | --- | --- |
| IV-001 | Oversized body read or overly deep parse | Enforce body size and depth limits before business processing | Out-of-bounds requests are rejected; no order is created |
| IV-002 | Type coercion admits out-of-contract data | Reject unsupported types and representations | `"2"`, `2.0`, `2e0` never reach order creation |
| IV-003 | Client-injected control fields accepted | Map only the three public fields; extra fields fail the entire request | Injecting `price`, `approved`, or `tenantId` all fail |
| IV-004 | Two layers interpret the same field differently | Reject duplicate field names right at the parser | Payloads with two `quantity` fields do not produce a valid input object |
| IV-005 | Validation and storage use different representations | Enforce a consistent representation policy per field | Notes are stored and checked in the same NFC form |
| IV-006 | Out-of-domain values trigger invalid actions | Accept `quantity` only in `[1, 100]` | Cases 0, 1, 100, 101 match the contract |
| IV-007 | Invalid requests still cause partial state changes | Rejected requests create no orders, inventory holds, or order-created events | Inspect data store and events for the corresponding correlation ID |
| IV-008 | Error responses or logs leak data | Return bounded error codes; do not echo full body or note | Responses and logs contain no payloads, tokens, or stack traces |

The table above covers only the **input validation** requirements of the example. Overall system correctness also depends on separate requirements for authentication, authorization, concurrency control, auditing, and recovery.

For instance, if inventory stock is 2, two valid requests each ordering 2 units can cause overselling if the check and update are not properly protected. That is not a flaw that checking `quantity <= 100` can solve on its own.

Thus, the requirement "only create an order when stock is sufficient" requires a consistency-preserving state-update mechanism rather than reading stock once during validation. The IV-007 inventory management requirement can cross-reference it without collapsing everything into a single validator.

## 7. Representation, normalization, and data semantics

In the illustrative contract, `productId` is a system-issued ASCII identifier. The team chooses to reject whitespace and out-of-set characters rather than fixing them. If `" BOOK_101"` were accepted and auto-trimmed, the API would admit a representation that the contract declares invalid.

For `deliveryNote`, the team chooses NFC normalization before checking limits and storing. The goal of this choice is a stable representation for text content in the example; it does not make the content "safe in every context."

The order of operations for the note field is explicitly specified:

~~~text
Valid UTF-8 bytes
    → JSON parser produces a valid Unicode string
    → NFC normalization
    → check code points, byte count, and control characters
    → store the exact validated string
~~~

Body size limits must still precede these steps. A limit placed after normalization does not prevent reading an oversized input body.

In Java, `String.length()` counts UTF-16 code units; `codePointCount(0, length())` counts Unicode code points. An emoji outside the Basic Multilingual Plane can take two UTF-16 units. Code point count is also not the number of user-perceived graphemes. [Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html).

Therefore, the contract "500 code points and 2,000 UTF-8 bytes" must be implemented using those exact two measurements. Do not silently substitute `String.length() <= 500` and treat it as equivalent.

Normalization rules must be decided based on **field semantics**. Do not apply NFC, case folding, or trimming indiscriminately to secret tokens, signatures, passwords, or identifiers that another protocol requires keeping intact. If the system verifies signatures over raw bytes, the order of verification and transformation must follow that signature protocol, not be inferred from the example's note rule.

## 8. Illustrative translation of the field contract into Java

The following snippet illustrates value checks after the transport layer has enforced the JSON contract. It is not an HTTP server, JSON parser, or complete endpoint defense mechanism.

Preconditions of the snippet:

- The parser has already rejected duplicate field names, extra fields, and invalid Unicode.
- The parser maps `quantity` only from supported integer tokens, without type coercion.
- If `deliveryNote` appeared as null, the parser already rejected it; a Java `null` here represents only an omitted field.
- Body size and depth limits were enforced before constructing the DTO.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.regex.Pattern;

public final class PurchaseInputRules {
    private static final Pattern PRODUCT_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,63}");

    public record Incoming(
            String productId,
            Integer quantity,
            String deliveryNote) {
    }

    public record Accepted(
            String productId,
            int quantity,
            String deliveryNote) {
    }

    public static Accepted validate(Incoming input) {
        if (input == null) {
            throw invalid("body", "OBJECT_REQUIRED");
        }

        String productId = input.productId();
        if (productId == null
                || productId.length() < 1
                || productId.length() > 64
                || !PRODUCT_ID.matcher(productId).matches()) {
            throw invalid("productId", "INVALID_PRODUCT_ID");
        }

        Integer quantity = input.quantity();
        if (quantity == null || quantity < 1 || quantity > 100) {
            throw invalid("quantity", "INVALID_QUANTITY");
        }

        String note = input.deliveryNote();
        if (note != null) {
            note = Normalizer.normalize(note, Normalizer.Form.NFC);

            int codePoints = note.codePointCount(0, note.length());
            int utf8Bytes = note.getBytes(StandardCharsets.UTF_8).length;
            boolean forbiddenControl = note.codePoints().anyMatch(
                    cp -> Character.getType(cp) == Character.CONTROL
                            && cp != 0x0009
                            && cp != 0x000A);

            if (codePoints > 500 || utf8Bytes > 2000
                    || forbiddenControl) {
                throw invalid("deliveryNote", "INVALID_DELIVERY_NOTE");
            }
        }

        return new Accepted(productId, quantity, note);
    }

    private static IllegalArgumentException invalid(
            String field, String code) {
        return new IllegalArgumentException(field + ":" + code);
    }
}
~~~

`matches()` is used to validate the entire product ID; length bounds are checked before pattern matching. The `Accepted` object holds the exact NFC-normalized note that passed validation, reducing the risk of validating one string and storing another.

`IllegalArgumentException` merely illustrates reporting errors within the function scope. The API layer must translate structured errors into the agreed response contract rather than letting exceptions or stack traces reach the client by default. There is no need to include the rejected value in the exception message.

A critical distinction is that this snippet cannot tell whether `quantity = 2` in the DTO came from `2`, `"2"`, or `2.0` if an earlier mapper coerced types. Thus, reading DTO annotations or reviewing an isolated validator is insufficient to prove IV-002 is implemented.

Likewise, once a parser places JSON into an ordinary map, evidence of duplicate field names may already be lost. IV-004 must be enforced where individual object members are still observable.

For annotation-based validation in a framework, the specification must still state on which entry paths and when validation is triggered. Having annotations on a class does not prove a message ingestion path or internal call actually executes them.

## 9. Failure behavior must be part of the requirement

For this example, the team chooses the following response contract:

| Scenario | Illustrative HTTP status | Error code |
| --- | --- | --- |
| Body exceeds limit | 413 | `PAYLOAD_TOO_LARGE` |
| Unsupported media type or content encoding | 415 | `UNSUPPORTED_REPRESENTATION` |
| Unparseable JSON, invalid encoding, or forbidden structure | 400 | `INVALID_REQUEST` |
| Field fails value contract | 400 | `INVALID_INPUT` |

This is an illustrative API choice. A project may use another convention for semantic errors, provided the contract is finalized and consistent. Clients should not have to guess based on framework exception names.

Example response for `quantity = 101`:

~~~json
{
  "code": "INVALID_INPUT",
  "requestId": "server-generated-id",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE"
    }
  ]
}
~~~

In this example, `requestId` is generated by the server or accepted via a dedicated controlled mechanism. Do not unconditionally echo arbitrary client headers into responses and logs.

A failure requirement must also specify:

**No partial continuation.** If `quantity` is invalid, the system must not turn it into `1` and create an order. If a field is rejected, do not silently drop that field and continue unless the contract explicitly permits that behavior.

**No business side effects.** For a request rejected during validation, the number of orders created, inventory holds, and order-created events must be zero. Security telemetry may be emitted per policy; distinguish telemetry from business events.

**No implementation details returned.** Responses must not include stack traces, SQL statements, internal paths, or class names. User-facing messages may be localized, while error codes used for integration must remain stable.

**Do not use validation as a resource enumeration channel.** Once format checks pass, authorization or product-existence errors must follow a separate information-disclosure policy. Do not inadvertently let callers enumerate the entire product catalog via overly detailed error messages.

## 10. Logging and operations for invalid input

An invalid request is not necessarily an attack. It can come from an outdated client version, a user typo, a sync bug, or an actor probing the system. Therefore, logging must be sufficient to diagnose causes without capturing full user content.

For the illustrative service, a validation failure record may contain:

~~~json
{
  "event": "request_validation_failed",
  "route": "POST /orders",
  "ruleId": "IV-006",
  "field": "quantity",
  "reason": "OUT_OF_RANGE",
  "requestId": "server-generated-id",
  "contractVersion": "orders-v1"
}
~~~

There is no need to place the raw body, delivery note, credentials, or secrets into the log record. If sample data analysis is needed, it requires a separately approved collection mechanism, viewing permissions, retention period, and data masking.

Metrics should use a bounded label set such as route, rule ID, and reason code. Using raw `productId` or note content as labels makes label cardinality depend on arbitrary client data.

Operational specifications may require tracking failure rates by contract version. When deploying a change that causes `UNKNOWN_FIELD` rates to spike, the team has evidence to distinguish compatibility issues from probing behavior. Alert thresholds should be based on actual traffic, not copied from a single universal number across all services.

If logging fails, rejecting an invalid payload must never turn into accepting it. Telemetry reliability requirements and behavior when logging fails must be managed separately.

## 11. Layer-tied acceptance criteria

Acceptance criteria should specify **inputs, external outcomes, and observable internal state**. "Has validation tests" is insufficient to conclude a requirement is met.

The following matrix is a test case specification for the example, not a report that the cases have been executed:

| Case | Input or condition | Expected outcome |
| --- | --- | --- |
| T01 | `productId = "BOOK_101"`, `quantity = 1` | Passes validation; still subject to authorization and business checks |
| T02 | `quantity = 100` | Passes field bounds |
| T03 | `quantity = 0` or `101` | `INVALID_INPUT`; no business side effects |
| T04 | Missing `quantity` or `null` | Rejected |
| T05 | `quantity` is `"2"`, `true`, or `[]` | Rejected, no automatic coercion |
| T06 | `quantity = 2.0` or `2e0` | Rejected per endpoint token policy |
| T07 | `productId` of 64 and 65 valid ASCII characters | 64 passes bounds; 65 is rejected |
| T08 | `productId = " BOOK_101"` | Rejected; not trimmed into another ID |
| T09 | Extra `price`, `approved`, or `tenantId` | Rejected due to extra fields |
| T10 | Two `quantity` members in the same object | Rejected at parser |
| T11 | Note missing, empty string, null | Missing and empty accepted; null rejected |
| T12 | NFC note of exactly 500 and 501 code points | 500 accepted if other checks pass; 501 rejected |
| T13 | Note with valid emoji within limits | Accepted; code points not confused with UTF-16 units |
| T14 | Note containing U+0000 | Rejected, string not truncated at that character |
| T15 | Validly structured body of exactly 8,192 and 8,193 bytes | 8,192 passes size limit; 8,193 rejected |
| T16 | Invalid UTF-8, malformed JSON, or lone surrogate | Controlled rejection |
| T17 | Well-formed product ID outside permitted scope | Field validation may pass; authorization check must block the operation |
| T18 | Invalid request containing a sensitive note | Response and logs do not echo the note |

When constructing boundary-size payloads, JSON whitespace can be added to hit the exact byte count without altering object contents. If a case violates multiple conditions simultaneously, the specification must clarify whether any error takes precedence or if controlled rejection alone is required.

Depth limits need dedicated parser-layer test cases, even when the order object contract has no nested container fields. A nested payload may already violate the schema, yet the goal of the parse-limit case is to prove the parser does not keep reading structures beyond budget only to detect a schema error later.

For two notes with different representations that are NFC-equivalent, evidence must show that the validated string and stored string follow the same policy. For no-side-effects requirements, checking HTTP status alone is insufficient: inspect the order store, inventory, and event emitter in the test environment.

## 12. Responsibility assignment and evidence

A requirement may involve multiple components working together:

| Component | Responsibility in the example | Responsibility boundary |
| --- | --- | --- |
| Frontend | Input guidance, early error display | Not a sole basis for trusting requests |
| Gateway or HTTP server | Enforces body and assigned protocol limits | Does not know full product semantics on its own |
| JSON parser and mapper | Enforces token, field, Unicode, and parse-limit policies | Does not decide whether caller may place an order |
| Application validator | Enforces value domains and permitted normalization | Does not replace data protection when passed to SQL or HTML |
| Business service | Checks authorization, state, and executes consistent operations | Must not assume every internal caller validated enough |
| Database and eventing | Data constraints, transactions, or consistency mechanisms by design | Does not mean invalid requests may reach the write step |

An internal call path straight into the service is a path to examine during assignment. If the service accepts only a validated data type, constructing that type must be controlled; if anyone can construct the object with arbitrary values, the name `Accepted` alone provides no security guarantee.

Evidence may include the API contract, parser configuration, requirement-to-code mapping, and test results through real entry paths. Each type proves one part; do not replace all of them with a screenshot of annotations.

If the frontend limits to 500 code points while the database holds fewer bytes, the team must resolve the mismatch before sign-off. A late storage failure is not a contract-compliant validation response.

## 13. Limitations of validation and common specification mistakes

### Blocking "suspicious" strings instead of defining a valid domain

For structured product IDs, requiring a character set and length is appropriate. For free-form notes, banning words like `select`, `script`, or quotes breaks valid data and offers no safety guarantee when data is used in another system.

If a value is passed into an SQL query, a separate requirement for parameterized queries for data values is needed. Do not infer SQL injection resistance from a note passing validation. [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html).

If a note is rendered in a UI, use text-handling APIs or context-appropriate output protection. Accepting `<` in text does not mean inserting that string directly into interpreted HTML. [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

### Writing "use regex for all input"

A simple pattern fits `productId` but is not the solution for a JSON parser, numeric ranges, or all free-form text. A good requirement specifies the condition to satisfy; regex, parser, or validation function is an implementation choice that must meet that condition.

### Auto-correcting invalid values without a contract

Turning negative numbers into `1`, truncating oversized notes, or dropping unknown fields can hide client bugs and alter user intent. If the product wants to auto-correct certain data, explicitly specify which field, which transformation, and how it is communicated. Do not use the word "sanitize" to implicitly permit arbitrary mutations.

### Trusting data because it is stored or passed through a gateway

Evidence that data was stored only means a write happened once. It does not prove the data meets a new contract or suits the current operation. Similarly, a gateway passing a request through proves only that controls configured at the gateway allowed it; authorization and business state remain assigned to the application.

### Lumping all controls into "validate all"

This phrasing destroys ownership. When bugs occur, the team cannot tell whether the parser, validator, authorization, or transaction layer must handle them. Splitting into independent conditions helps pinpoint enforcement and attach concrete evidence to each risk.

## 14. Managing input contract changes

A small validation change can break active clients. For example, switching from accepting extra fields to rejecting them affects clients sending unused metadata. Adding a new field also requires coordination if existing consumers enforce a closed field set.

Therefore, contract changes should come with:

- A published version or compatibility mechanism for the API or message.
- Analysis of which callers are sending affected data.
- Updates to related limits, error codes, and acceptance criteria.
- Deployment ordering between producers and consumers.
- A plan for handling legacy data when read for a new operation.

Do not widen acceptance domains just to make error metrics disappear without knowing the root cause. Conversely, do not tighten rules merely because a new regex looks "safer" while breaking valid data and business goals.

A complete input validation specification lets the team answer: which data is accepted, at which boundary, under which representation, how it is rejected, and what evidence confirms the system performed no out-of-contract operations. When these are clear, security requirements become an implementable and verifiable part of system design.
