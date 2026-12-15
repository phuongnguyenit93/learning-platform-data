# Allowlist validation

## 1. From "filtering dangerous data" to defining accepted data

Allowlist validation is an approach to checking input by explicitly describing the allowed value domain and rejecting values outside that domain. The valid domain can be a finite set such as `CSV`, `JSON`; a structured format such as an order ID; or a combined set of conditions on type, length, value range, and business relationships.

In security requirements design, the goal is not merely choosing a regular expression. Risks at a trust boundary must be translated into an implementable and verifiable contract: which data the system accepts, how it interprets that data, who decides the valid values, and what happens when input fails requirements.

For example, "check the report export format" is not clear enough. A better specification is:

> The report export API accepts only the `format` field of JSON string type, with the exact value `CSV` or `JSON`. This field is required and case-sensitive; do not auto-trim whitespace or coerce types. Any other value causes the request to be rejected before creating an export job.

This specification produces both processing branches and test evidence. `CSV` is accepted, while `csv`, ` CSV`, `null`, number `1`, and empty string each have a deterministic outcome.

After this lesson, learners should be able to define an input's valid domain, distinguish validation layers, write measurable allowlist requirements, and identify the limits of this mechanism in security architecture.

## 2. What does an allowlist actually check?

### 2.1. Valid domain model

Let `x` be the value parsed into an internal representation and `c` be the processing context. The acceptance rule can be expressed as:

```text
Accept(x, c) =
    correct type
    AND valid structure
    AND within resource limits
    AND valid syntax
    AND valid field semantics
    AND satisfies cross-field relationships
    AND complies with policy applicable to context c
```

Not every field needs every condition. For `format`, a set of two values suffices for the field rule. For a report date range, each date must be valid and the relationship between the two dates must also be valid.

Context `c` must come from a trusted source. If an allowlist depends on the tenant, the system must obtain the tenant from authenticated identity and server-side authorization data rather than trusting a self-declared `tenantId` in the request.

### 2.2. Finite sets and structured domains

| Input type | How to describe the allowlist | Example requirement |
| --- | --- | --- |
| Finite choice | Exact list of values | `sortDirection` accepts only `ASC` or `DESC` |
| System-defined identifier | Alphabet, length, structure | Warehouse code consists of 3 uppercase ASCII letters, `-`, and 4 ASCII digits |
| Quantity | Numeric type and allowed range | `pageSize` is an integer from 1 to 100 |
| Date | Syntax and calendar parser | Date in `yyyy-MM-dd`, must exist in the calendar |
| List | Element type, value domain, limits, and relationships | At most 10 columns, no duplicates, each column in the report's column set |
| Free-form text | Text domain with appropriate constraints | Feedback content has explicit size limits, Unicode policy, and storage rules |

"Allowlist" is not synonymous with "alphanumeric only." A machine code policy can be very narrow, whereas a person-name policy must support accents, spaces, and multiple scripts according to product needs.

### 2.3. Relationship with denylist

A denylist enumerates values or patterns to reject. An allowlist describes values that are accepted. When the valid domain is small and clear, an allowlist typically makes specifications easier to verify because unknown values are not accepted by default.

For example, merely blocking `;` in `sortBy` does not define a valid sort field. Requiring "accept only `createdAt`, `amount`, `status`" defines the complete set of options supported by the API.

Denylists still have a complementary role, such as blocking an account confirmed to be abused. It does not replace the input data contract, just as a syntactic allowlist does not replace abuse controls.

## 3. Placing checks at the right trust boundary

Input does not come solely from browser forms. A service can receive data via APIs, message brokers, webhooks, file imports, command-line, scheduled jobs, or databases already holding data created by another party.

Requirements must clearly identify the boundary at which data begins to be treated as validated application data. UI checks help users fix mistakes quickly, but the server side must enforce the contract itself. Clients, scripts, or integrated services can bypass the UI.

A typical processing flow is:

```mermaid
flowchart TD
    A[Receive data outside trust boundary] --> B[Enforce size and read cost limits]
    B --> C[Parse per published protocol]
    C --> D[Check structure and types]
    D --> E[Normalize per policy if applicable]
    E --> F[Check allowlist and field relationships]
    F --> G[Check permissions by resource and context]
    G --> H[Execute business logic]
    B --> X[Reject and return controlled error]
    C --> X
    D --> X
    E --> X
    F --> X
    G --> X
```

The diagram illustrates responsibilities, not a mandate for every system to have this exact physical order. For example, authentication and rate limiting may occur before reading the entire body; preliminary access checks may occur before business parsing. What must be guaranteed is that non-compliant data is never used to produce business effects.

If decompression or file processing is involved, limits must also apply to decompressed data and resource-intensive stages. Limiting string length only after reading, decompressing, and parsing the entire request is too late to protect those steps.

## 4. Writing verifiable allowlist requirements

A requirement for each field should answer the following questions:

1. Where does the field appear: path, query, header, body, file, or message?
2. What is the exact data type? Is type coercion permitted?
3. Is the field required or optional? How are missing, `null`, and empty distinguished?
4. What is the value domain? Is it case-, whitespace-, and Unicode-sensitive?
5. Are size limits measured in bytes, code points, or another unit?
6. Is there any normalization step before comparison? Which representation is stored and used downstream?
7. Are there relationships with other fields, resources, tenants, or business states?
8. On failure, what code does the system return, what does it record, and what guarantees ensure no side effects occurred?

Example of a complete requirement for a sort field:

```text
ID: SEC-VAL-SORT-01
Source: query parameter sortBy of the transaction list API.
Type: single string value; duplicate parameters are rejected.
Valid domain: createdAt, amount, status; exact match.
Missing value: use createdAt per API contract.
Empty value or string "null": rejected.
Normalization: no trimming, no case folding, no second decoding.
Execution: map the valid key to a server-defined query expression.
Error: return code INVALID_SORT_FIELD; do not send list query to data store.
Evidence: test each valid value and out-of-domain cases.
```

The mapping step is an important architectural decision. After receiving `createdAt`, the system selects a predefined sort expression. It does not turn checking the string into an excuse to concatenate raw user strings into an arbitrary statement.

Default values apply only to specified cases, such as a missing field. Invalid input should not silently turn into a default option because that hides integration bugs and can cause the system to perform an action different from the caller's intent.

## 5. Validation layers frequently overlooked

### 5.1. Request structure

Allowlists can also apply to property names. A report export request API may allow only the five published fields. Fields like `isAdmin`, `ownerId`, `approved`, or `tenantId` must not be bound automatically onto an entity just because a mapper finds matching setters.

The specification must decide explicitly how unknown fields are handled: rejected, or ignored under an evaluated compatibility contract. On endpoints with sensitive effects, rejecting out-of-schema fields generally makes integration errors and attempts to inject extra properties easier to detect.

If the policy rejects duplicate JSON keys, it must be enforced during parsing. Once JSON has been converted into a map keeping one value per key, information about duplicate keys may already be lost. Likewise, the policy for duplicate query parameters must be consistent across gateway, framework, and application.

### 5.2. Data types

Representations `1`, `"1"`, `1.0`, `true`, `null` are not implicitly equivalent. Frameworks may coerce types automatically if configured permissively. Security requirements must state whether those conversions are permitted and check where the source data type is still preserved.

For integer fields, define the value domain and overflow handling. Do not cast an oversized number to a narrower type before checking the range. For monetary amounts, specify currency unit, decimal places, and business rounding rules; a simple character regex cannot replace that specification.

### 5.3. Syntax and semantics

The string `2026-02-31` may match a pattern of four digits, hyphen, two digits, hyphen, two digits. It is still not a valid date.

Similarly, two dates may be individually valid while the range `[from, to)` is negative, empty, or exceeds the allowed query span. Structure should be checked with appropriate tools and relationships with explicit business rules.

### 5.4. Authorization and resource state

A well-formed ID does not prove the caller is allowed to access the resource with that ID. A report column allowlist also does not prove the user may export every tenant's data.

If a requirement depends on mutable state, such as an active promo code or an allowed destination list, specify check timing and consistency at time of use. A job running several hours later may need to re-check permissions and sensitive policies before reading data, rather than relying solely on the result at job creation time.

## 6. Normalization, Unicode, and length units

### 6.1. Normalization must serve a specific purpose

Trimming whitespace, changing case, and Unicode normalization all alter how the system identifies values. They can be permitted, but must be stated explicitly in the contract.

For example, if a status code accepts exact ASCII tokens only, `CSV`, `csv`, and `ＣＳＶ` are three different strings. Automatically transforming tokens can widen the accepted domain beyond what the designer intended.

For Vietnamese display names, a different Unicode policy makes sense. An accented character can be represented by a precomposed code point or by multiple combining code points. If the product chooses NFC normalization, specify the normalization step, pre- and post-normalization limits, and which representation is stored, compared, and checked for duplicates.

No single normalization policy is right for every field. Passwords, signed tokens, verification codes, and identity data can have preservation requirements quite different from display names. Do not apply a single "generic sanitizer" across the entire request.

### 6.2. Do not validate one representation and use another

A common design flaw is validating an initial string, then continuing to decode or transform it and using the new result in a sensitive operation. A value accepted initially does not guarantee the transformed value remains within the valid domain.

For each protocol, define which component decodes, how many times it decodes, and which component determines the final representation. Do not URL-decode a value a second time after the framework has already decoded it merely because `%` still appears in the string.

The enforcement principle is: validate the representation the business logic will use, while capping costs and sizes at earlier stages. If the business logic transforms it further into another structure, that structure needs its own appropriate contract.

### 6.3. "Maximum 100 characters" is not clear enough

In Java, `String.length()` counts UTF-16 code units. It does not always equal the number of Unicode code points, UTF-8 bytes, or user-perceived characters.

A specification can separate the limits:

- Incoming body at most a specified number of bytes at the HTTP layer.
- Post-normalization display name at most a specified number of code points per product policy.
- Machine codes use ASCII only, so UTF-8 bytes and code units coincide within the valid domain.
- Storage columns must support the accepted representation and have compatible limits.

Numbers must come from real requirements. Do not pick an overly narrow limit for personal names just to make writing a regex convenient, nor treat a database column limit as a substitute for input resource bounds.

## 7. Specification example: report export request API

Suppose a service lets users request account activity or payment summary reports. Risks include sending unsupported options, requesting oversized data spans, selecting columns belonging to another report type, and attempting to assign server-managed attributes.

Values in the example below are illustrative product decisions, not universal limits applicable to every system.

### 7.1. Input contract

```json
{
  "reportType": "ACCOUNT_ACTIVITY",
  "from": "2026-11-01",
  "to": "2026-11-08",
  "format": "CSV",
  "columns": ["EVENT_TIME", "ACTION"]
}
```

| Component | Valid domain and policy |
| --- | --- |
| Body | JSON object; exactly the five properties above; no duplicate keys |
| `reportType` | Exact string: `ACCOUNT_ACTIVITY` or `PAYMENT_SUMMARY` |
| `from`, `to` | ASCII string matching `yyyy-MM-dd`, valid calendar date; four-digit year from `0001` to `9999` only |
| Time range | `[from, to)` in UTC days, containing 1 to 31 days |
| `format` | Exact string: `CSV` or `JSON` |
| `columns` | JSON array of 1 to 10 string elements; no duplicates |
| Columns for `ACCOUNT_ACTIVITY` | `EVENT_TIME`, `ACTION`, `ACTOR_ID` |
| Columns for `PAYMENT_SUMMARY` | `PAYMENT_DATE`, `CURRENCY`, `TOTAL_AMOUNT` |
| Required fields | All five fields; `null` rejected |
| Token normalization | No trim, no case folding, no type coercion |
| Server-managed attributes | Owner, tenant, and job status derived from trusted context or generated server-side |

The UTC date range rule must be implemented consistently when converting to query timestamps. The two dates correspond to the starts of UTC days; the `to` boundary is excluded from results. If the product requires a different business timezone, the contract and conversion must be updated together.

### 7.2. Risk-derived security requirements

```text
SEC-EXP-01: Backend enforces schema and allowlist before creating a job.
SEC-EXP-02: Do not bind request data directly onto persistence entities.
SEC-EXP-03: Report types, formats, and columns outside the domain are rejected.
SEC-EXP-04: Report span must be 1..31 days under the specified half-open interval.
SEC-EXP-05: Valid columns must belong to the specific report type being requested.
SEC-EXP-06: Tenant and owner must not be taken from client-declared attributes.
SEC-EXP-07: Failed requests create no job and emit no data export request messages.
SEC-EXP-08: Invalid input data must not be echoed verbatim in public errors.
```

These requirements must be linked to responsible components: the HTTP adapter controls body and parser, the validator checks business domains, the authorization service checks permissions, and the application service orchestrates job creation. An annotation on a DTO does not automatically cover all those responsibilities.

## 8. Java illustration: turning raw data into a valid command

The following example illustrates value checks after the JSON adapter has enforced source data types, property names, duplicate keys, and body limits. The raw record does not preserve all information from the original JSON; therefore, this snippet alone cannot prove that parser-layer requirements are satisfied.

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

public final class ExportRequestValidator {
    private static final Pattern DATE_TEXT =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");

    private static final Set<String> ACTIVITY_COLUMNS =
            Set.of("EVENT_TIME", "ACTION", "ACTOR_ID");

    private static final Set<String> PAYMENT_COLUMNS =
            Set.of("PAYMENT_DATE", "CURRENCY", "TOTAL_AMOUNT");

    public enum ReportType {
        ACCOUNT_ACTIVITY, PAYMENT_SUMMARY
    }

    public enum OutputFormat {
        CSV, JSON
    }

    public record RawRequest(
            String reportType,
            String from,
            String to,
            String format,
            List<String> columns) {
    }

    public record ExportCommand(
            ReportType reportType,
            LocalDate fromInclusive,
            LocalDate toExclusive,
            OutputFormat format,
            List<String> columns) {
        public ExportCommand {
            columns = List.copyOf(columns);
        }
    }

    public static final class InvalidInput extends RuntimeException {
        private final String code;

        public InvalidInput(String code) {
            super(code);
            this.code = code;
        }

        public String code() {
            return code;
        }
    }

    public ExportCommand validate(RawRequest raw) {
        if (raw == null) {
            throw new InvalidInput("INVALID_BODY");
        }

        ReportType reportType = parseReportType(raw.reportType());
        OutputFormat format = parseFormat(raw.format());
        LocalDate from = parseDate(raw.from());
        LocalDate to = parseDate(raw.to());

        long days = ChronoUnit.DAYS.between(from, to);
        if (days < 1 || days > 31) {
            throw new InvalidInput("INVALID_DATE_RANGE");
        }

        Set<String> allowedColumns = switch (reportType) {
            case ACCOUNT_ACTIVITY -> ACTIVITY_COLUMNS;
            case PAYMENT_SUMMARY -> PAYMENT_COLUMNS;
        };

        List<String> columns = raw.columns();
        if (columns == null || columns.isEmpty() || columns.size() > 10) {
            throw new InvalidInput("INVALID_COLUMNS");
        }

        Set<String> seen = new HashSet<>();
        List<String> accepted = new ArrayList<>(columns.size());
        for (String column : columns) {
            if (column == null
                    || !allowedColumns.contains(column)
                    || !seen.add(column)) {
                throw new InvalidInput("INVALID_COLUMNS");
            }
            accepted.add(column);
        }

        return new ExportCommand(reportType, from, to, format, accepted);
    }

    private ReportType parseReportType(String value) {
        if (value == null) {
            throw new InvalidInput("INVALID_REPORT_TYPE");
        }
        return switch (value) {
            case "ACCOUNT_ACTIVITY" -> ReportType.ACCOUNT_ACTIVITY;
            case "PAYMENT_SUMMARY" -> ReportType.PAYMENT_SUMMARY;
            default -> throw new InvalidInput("INVALID_REPORT_TYPE");
        };
    }

    private OutputFormat parseFormat(String value) {
        if (value == null) {
            throw new InvalidInput("INVALID_FORMAT");
        }
        return switch (value) {
            case "CSV" -> OutputFormat.CSV;
            case "JSON" -> OutputFormat.JSON;
            default -> throw new InvalidInput("INVALID_FORMAT");
        };
    }

    private LocalDate parseDate(String value) {
        if (value == null
                || value.length() != 10
                || !DATE_TEXT.matcher(value).matches()) {
            throw new InvalidInput("INVALID_DATE");
        }

        try {
            LocalDate date = LocalDate.parse(
                    value, DateTimeFormatter.ISO_LOCAL_DATE);
            if (date.getYear() < 1 || date.getYear() > 9999) {
                throw new InvalidInput("INVALID_DATE");
            }
            return date;
        } catch (DateTimeParseException ex) {
            throw new InvalidInput("INVALID_DATE");
        }
    }
}
```

Security decisions in this example lie in specific details:

- Use exact selection for tokens rather than accepting arbitrary future enum constants.
- Use `matches()` to validate the entire date string, then a calendar parser to verify the date exists.
- Bound date length before running the pattern; the pattern is fixed and simple.
- Select the column allowlist by report type rather than using the union of all columns in the system.
- Reject duplicate elements rather than silently deduplicating.
- Copy the list so the command does not share a mutable list with the request.
- Use stable error codes and do not put raw invalid values into the exception.

`ExportCommand` is a convenient representation for the application flow, not proof of authorization. Its public constructor also does not prevent an internal call path from constructing a command bypassing the validator. The architecture must control entry paths into the application service and enforce invariants at the appropriate layer, including for consumers and batch jobs.

If the column list built by the HTTP adapter could be mutated concurrently, clear snapshot or ownership rules are needed at the adapter. The illustration assumes request data belongs to a single processing thread during validation.

## 9. Allowlists do not replace controls at the point of use

Input valid in the business domain may still need safe handling when entering another technical context.

| Point of use | Control to maintain |
| --- | --- |
| Database queries | Bind parameters for values; map dynamic choices like sort columns to predefined expressions |
| HTML rendering | Context-appropriate output encoding; if active HTML is supported, an appropriate sanitization policy is required |
| CSV generation | Serialization rules and handling for data that spreadsheets might interpret as formulas |
| File access | Storage path containment, ID-to-resource mapping, permissions, and filesystem behavior controls |
| Server-side URL calls | Destination policy, DNS/IP checks, redirects, connection, and network controls |
| Resource access by ID | Authentication and authorization checks on the specific resource |

For example, a valid customer name may contain a single quote. There is no need to ban that name to avoid SQL injection if the query layer uses bind parameters properly. Likewise, permitting a hostname syntactically is not enough to prove every connection to that hostname meets network policy.

What must be specified is each layer's responsibility. Allowlists bound the data the application accepts; controls at the point of use ensure data is not interpreted as unintended instructions.

## 10. Designing test criteria from the contract

This section describes the evidence the requirement needs; it does not substitute for implementing and running the project's test suite.

### 10.1. Valid domain and boundary testing

| Report API scenario | Expected outcome |
| --- | --- |
| Type `ACCOUNT_ACTIVITY`, column `EVENT_TIME`, 7-day span | Passes value validation; proceeds to authorization check |
| `format = "csv"` or `"CSV "` | Rejected with `INVALID_FORMAT` |
| `format` is a number instead of a string | Rejected at schema/parser layer; not coerced to string |
| `from = "2026-02-31"` | Rejected with `INVALID_DATE` |
| `from = "0000-01-01"` | Rejected because outside specified year domain |
| `from = to` | Rejected with `INVALID_DATE_RANGE` |
| Span of exactly 31 days | Passes span-length rule |
| Span of 32 days | Rejected with `INVALID_DATE_RANGE` |
| Empty column list or containing `null` | Rejected with `INVALID_COLUMNS` |
| Same column appearing twice | Rejected with `INVALID_COLUMNS` |
| Column `TOTAL_AMOUNT` for `ACCOUNT_ACTIVITY` | Rejected even though column exists on another report type |
| Body with extra `tenantId` or `approved` | Rejected as outside endpoint schema |
| Body with duplicate `format` keys | Rejected at parser per duplicate-key policy |
| Valid request from tenant A requesting tenant B resource | Rejected at authorization control; syntactic validation does not decide permissions |

For finite allowlists, every allowed value can be covered. For large domains, select equivalence classes and boundaries: just below, at, and just above limits; characters from other scripts; different Unicode representations; missing, empty, and `null` fields; and combinations that are individually valid but violate relationships.

In the example, each report type has only three valid columns and duplicates are disallowed, so a list of four columns is already invalid. The 10-element limit remains a defensive cap and part of the shared contract, though it does not create seven more usable columns. Tests should reflect both structural bounds and actual value domains.

### 10.2. Testing paths and side effects

Do not only test that the validator method throws an exception. Prove the same policy is enforced across every real entry path and that rejected requests leave no out-of-contract side effects.

For the report example, integration criteria might be: no new job created, no message emitted, and no export query executed. If the endpoint logs a rejection event for observability, that is an allowed effect and must be specified separately.

For resource limits, evidence must be gathered where the control actually operates. A validator test with a long string does not prove the reverse proxy, HTTP server, or parser limits body size and JSON depth.

### 10.3. Automatically verifiable properties

For closed token sets, a useful property is that every accepted value belongs strictly to the published set. For date ranges, every generated command must have a day count in `[1, 31]`. For column lists, the column set must be a subset of the allowlist matching the report type and contain no duplicate elements.

Property-based testing can help uncover unexpected cases, yet concrete valid examples, boundary values, and regression cases remain necessary to protect the product contract.

## 11. Governing allowlist changes and error handling

### 11.1. Who can expand the valid domain?

Adding a value is not always a pure data change. Adding a report type can open access to more sensitive data; adding a column can change disclosure scope; adding an integration target can open a new network path.

If an allowlist lives in configuration, define the owner, edit permissions, pre-activation config validation, and version tracking. Never allow a request to supply its own allowed-value set and then use that set to validate the request.

If the policy source fails to load, failure behavior must be defined. For sensitive operations, the system must not accept all values by default. It can reject requests, or use a verified still-valid policy copy if the architecture explicitly defines its validity window and scope of use.

### 11.2. Compatibility across components

Allowlists at the client, gateway, and backend can differ in version during rollout. The backend remains the enforcer of its own contract; the client only advertises options supported by the backend. New values should roll out under a compatibility plan rather than changing the validator to "accept any future token."

If messages are versioned, value domains must be tied to the corresponding version. Do not automatically accept unknown tokens merely to avoid consumer errors, because the consumer may not understand the business meaning of that token.

### 11.3. Errors and observability

Error responses should contain a stable code, relevant field if appropriate, and enough information for callers to fix the request. Do not return stack traces or echo raw source data, especially tokens, personal data, or very long strings.

Observability events may record route, rule ID, error code, correlation ID, and approved metadata. Bound sizes, prevent control characters from corrupting log structure, and manage event volume so failed requests do not become a way to flood logging systems.

A sudden spike in rejection rates may indicate an attack, a client bug, or a contract change. Rule IDs and policy versions help distinguish these causes without storing every raw input verbatim.

## 12. Mistakes to spot when reviewing requirements

"Accept safe characters only" fails to define the alphabet, Unicode, length, or usage context. "Block special characters" can break valid data without addressing how data is interpreted at the point of use.

"The frontend has a dropdown" ignores other clients. "The DTO only has the required fields" does not prove the parser rejects unknown fields or duplicate keys. "The regex is right" does not prove dates exist, resource permissions hold, or processing costs are bounded.

"The data is already in the database" also does not prove it meets current policy. Storage may contain data from an old version or another import path. Re-establish the contract wherever data enters a new trust context.

A good allowlist specification clearly states the valid domain, the representation compared, the enforcement point, failure behavior, and required evidence. When these parts are tied to specific risks and processing flows, security requirements can travel intact from design through implementation and testing.
