# Protecting Sensitive Information in Sampled Error Data

When a JSON request fails deserialization or business processing, development teams often want to save a data sample to reproduce the bug. This sample can help locate malformed fields, problematic payloads, or differences between client versions. However, real-world requests often contain personal information, account details, access tokens, cookies, payment data, or integration secrets. Saving raw payloads directly to logs, error files, dead-letter queues, or error-tracking systems can accidentally create another store of sensitive data with looser access controls and longer retention than the primary system.

With Jackson, you can parse JSON into a `JsonNode`, create a copy with sensitive data masked, and only then store the diagnostic sample. Yet masking by field name alone is just one layer of defense: secrets can reside in unfamiliar field names, free-text strings, URLs, messages, or deeply nested structures. Therefore, a safe design should prioritize an **allowlist of fields genuinely needed for diagnostics**, cap sample size, omit unparseable payloads rather than storing raw fragments, and store only controlled error metadata.

## 1. Why Can Error Samples Become a Data Leak Source?

An application may store failed requests in multiple places:

- Application logs when catching `JsonProcessingException`.
- Temporary files or quarantine directories for engineers to reproduce issues.
- A message broker's dead-letter queue (DLQ).
- Database tables storing failed requests.
- APM, error-tracking, or tracing systems.
- Automated error reports and ticket attachments.
- Fixture/test datasets copied from production.

If all of these locations receive raw JSON, sensitive data gets replicated. An access token appearing in a request may remain in logs for months, get backed up, indexed, and become visible to a wider group of users than originally authorized for the business data.

Example payload:

```json
{
  "requestId": "REQ-1001",
  "customer": {
    "name": "Nguyen Van An",
    "email": "an@example.com",
    "phone": "+84900000000"
  },
  "authorization": "Bearer eyJhbGciOi...",
  "payment": {
    "cardNumber": "4111111111111111",
    "cvv": "123",
    "amount": 1250000
  }
}
```

To diagnose a mapping error, an engineer may only need to know:

- The request contained `customer`, `authorization`, and `payment` fields.
- `payment.amount` is a number.
- `payment.cardNumber` was present but masked.
- The parser failed at a specific location, or `payment.amount` could not be converted to the target type.

They usually do not need the real name, email, phone number, token, or card number. Error samples should preserve enough structure to reproduce the failure class while stripping unnecessary values.

## 2. Principle: Minimize Data Before Storing

A safe error-sample retention policy should follow this order of priority:

1. **Do not store raw payloads by default.** Store only error codes, exception types, request correlation IDs, and error locations if that metadata suffices for investigation.
2. **Store only necessary data.** If a JSON sample is needed, retain only allowlisted fields needed to reproduce the error.
3. **Redact before writing.** Redaction must complete before invoking any logger, database, queue, or file writer.
4. **Limit size and depth.** Error samples must not become unbounded copies of large requests.
5. **Restrict access and retention.** Error samples require narrow permissions, auditing, and short retention.
6. **Use synthetic data whenever possible.** A synthetic fixture typically reproduces the bug without production data.

Redaction is a risk-reduction measure, not a license to store everything. If you cannot verify that a value is safe, drop that value or drop the entire sample.

## 3. Distinguishing Sensitive Data from Diagnostic Data

Fields that commonly need masking or exclusion include:

| Category | Example Field Names or Data | Default Handling |
|---|---|---|
| Authentication | `password`, `accessToken`, `refreshToken`, `authorization`, `cookie` | Remove or replace with marker |
| Integration secrets | `apiKey`, `clientSecret`, `privateKey`, `credential` | Remove completely |
| Payment | `cardNumber`, `cvv`, `cvc`, `iban`, `bankAccount` | Remove; keep status/type only if needed |
| Personal identifiers | `ssn`, `passport`, `taxId`, ID document numbers | Remove or tokenize per policy |
| Contact info | `email`, `phone`, `address`, date of birth | Mask or replace with synthetic data |
| Health data | Record IDs, diagnoses, lab results | Exclude from standard diagnostic logs |
| Free-form text | `message`, `description`, `notes`, comments | Do not assume safe by default; may contain secrets/PII |
| Internal identifiers | user ID, tenant ID, order ID | Consider pseudonymization or retain only when needed |

Do not rely solely on field names. For instance, `metadata`, `payload`, `value`, `data`, or `extra` might hold another JSON object or free text containing a token. A field named `note` might accidentally hold card info or a password pasted by a user.

Therefore, a field-name denylist is a useful safeguard, not sufficient for high-sensitivity data. An allowlist means writing only fields verified as safe; all other fields are dropped or masked.

## 4. Choosing an Appropriate Redaction Strategy

Common strategies include:

| Strategy | Approach | Pros | Cons |
|---|---|---|---|
| Drop field | Omit sensitive property entirely | Stores neither original value nor its length | Can be hard to tell whether the field was present |
| Replace marker | Replace with `"[REDACTED]"` | Preserves structure and shows field presence | Marker changes the original JSON type |
| Partial mask | E.g., keep only last four digits | Useful when matching identifiers | May still identify individuals; unsuitable for secrets |
| Tokenization | Replace value with a stable pseudo-token | Links multiple samples without exposing raw value | Requires managing token mappings and anti-reidentification |
| Synthetic replacement | Replace with fake data of same type/format | Good for reproducing mapping and tests | Must avoid fake values accidentally matching real data |
| Allowlist | Keep only approved fields | Reduces risk from unknown fields | Requires maintaining schemas and field lists |

For access tokens, passwords, CVVs, and private keys, drop or replace them completely; do not leave trailing characters since the value remains an authentication secret. For emails or phone numbers, synthetic data or pseudonymization may be used if linking samples is necessary, but assess re-identification risk.

## 5. Redacting Valid JSON with `JsonNode`

If the request is valid JSON, the Tree Model lets you traverse objects/arrays and build a redacted copy before serializing the error sample.

Example field-name redactor:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.Iterator;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class JsonRedactor {
    private static final Set<String> SENSITIVE_PARTS = Set.of(
            "password", "passwd", "secret", "token", "apikey",
            "authorization", "cookie", "privatekey", "credential",
            "cvv", "cvc", "cardnumber", "bankaccount", "iban",
            "ssn", "passport", "taxid", "email", "phone",
            "address", "dateofbirth", "birthdate", "otp"
    );

    private JsonRedactor() {
    }

    private static String canonicalName(String name) {
        return name.replaceAll("[^A-Za-z0-9]", "")
                .toLowerCase(Locale.ROOT);
    }

    private static boolean isSensitiveName(String name) {
        String canonical = canonicalName(name);
        return SENSITIVE_PARTS.stream().anyMatch(canonical::contains);
    }

    public static JsonNode redact(JsonNode input) {
        if (input == null || input.isValueNode()) {
            return input == null ? JsonNodeFactory.instance.nullNode() : input.deepCopy();
        }

        if (input.isObject()) {
            ObjectNode output = JsonNodeFactory.instance.objectNode();
            Iterator<Map.Entry<String, JsonNode>> fields = input.fields();

            while (fields.hasNext()) {
                Map.Entry<String, JsonNode> field = fields.next();
                if (isSensitiveName(field.getKey())) {
                    output.put(field.getKey(), "[REDACTED]");
                } else {
                    output.set(field.getKey(), redact(field.getValue()));
                }
            }
            return output;
        }

        if (input.isArray()) {
            ArrayNode output = JsonNodeFactory.instance.arrayNode();
            for (JsonNode element : input) {
                output.add(redact(element));
            }
            return output;
        }

        return input.deepCopy();
    }
}
```

This function:

- Recursively traverses objects and arrays.
- Normalizes field names to match variants like `access_token`, `accessToken`, or `ACCESS-TOKEN`.
- Replaces sensitive field values with a marker.
- Preserves other scalars by deep-copying nodes.

This is a denylist example to illustrate the technique, not a complete secret detector. It does not catch tokens inside `comment` fields, URLs, free text, Base64 content, or fields with unpredictable names. For production error-sample storage, complement it with schema-based allowlists and content-inspection rules.

## 6. Allowlists Are Safer Than Denylists

A denylist tries to enumerate every dangerous field name. When schemas are open or clients can send arbitrary fields, that list will always risk missing something.

An allowlist starts from the opposite assumption: write no field unless it has been approved. For example, an error sample for an order-creation endpoint might retain only:

```text
request.version
order.currency
order.itemCount
order.items[*].productType
order.total
```

Fields such as `customer.name`, `customer.email`, `payment.cardNumber`, `authorization`, and any unlisted fields are dropped or replaced with a marker.

An allowlist design should specify rules by **path**, not just field name. For instance, `id` might be safe at `order.items[*].id` yet sensitive at `customer.id` or `session.id`. Similarly, `value` in one property may be a quantity, while in another it may be a token.

You can organize policies by endpoint/schema version:

```java
record SamplePolicy(
        Set<String> allowedPaths,
        Set<String> maskedPaths,
        int maxBytes,
        int maxDepth
) {
}
```

While traversing the tree, construct paths like `order.items[*].productType`, keeping values only if the path is allowlisted; remaining paths are dropped or masked. Policies should be versioned alongside the API schema so newly added fields do not appear in error samples by default until reviewed.

## 7. Serialize Only the Redacted Copy, Never the Original Tree

A common implementation bug is building a redacted copy yet still logging the raw request or an exception containing the raw value:

```java
JsonNode safeTree = JsonRedactor.redact(mapper.readTree(rawJson));
logger.warn("Invalid request: {}", rawJson); // Wrong: logs raw data.
```

Pass only the redacted copy to the sink:

```java
JsonNode safeTree = JsonRedactor.redact(mapper.readTree(rawJson));
String safeSample = mapper.writeValueAsString(safeTree);

logger.warn("Request rejected; sample={}", safeSample);
```

In real code, enforce size limits before writing, and retain only fields within the approved policy. Never keep raw JSON in log context variables, MDC, tracing baggage, or attachments that might accidentally be written on another branch.

A key rule: redaction must occur before every storage sink. Do not write raw data to logs and rely on a cleanup job to scrub it later; the raw version may already have been shipped to collectors, replicas, backups, or alerting systems.

## 8. Generating Safe Samples with Size Limits

Even a redacted copy can be huge. A request containing hundreds of thousands of items still produces an enormous sample if the entire structure is kept.

Simple helper example for valid JSON:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.nio.charset.StandardCharsets;

public final class SafeSampleFactory {
    private static final int MAX_SAMPLE_BYTES = 16 * 1024;

    private SafeSampleFactory() {
    }

    public static String create(String rawJson, ObjectMapper mapper) {
        if (rawJson == null || rawJson.isBlank()) {
            return null;
        }

        try {
            JsonNode input = mapper.reader()
                    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
                    .readTree(rawJson);

            JsonNode redacted = JsonRedactor.redact(input);
            byte[] safeBytes = mapper.writeValueAsBytes(redacted);

            if (safeBytes.length > MAX_SAMPLE_BYTES) {
                return "{\"sampleStatus\":\"OMITTED_TOO_LARGE\"}";
            }

            return new String(safeBytes, StandardCharsets.UTF_8);
        } catch (JsonProcessingException exception) {
            // Do not store rawJson or exception.getMessage() in this branch.
            return "{\"sampleStatus\":\"OMITTED_INVALID_JSON\"}";
        }
    }
}
```

The example returns a valid JSON marker instead of truncating the JSON string mid-stream. If a sample is too large, do not use `substring()` on the JSON string, as that can produce an invalid fragment and inadvertently slice right across sensitive data.

This illustrative code has several constraints to address in production:

- Limit raw body size before parsing, since `rawJson` is already in memory.
- Configure `StreamReadConstraints` to cap nesting depth, strings, and numbers.
- Replace the denylist with an endpoint-appropriate allowlist policy.
- Cap element/field counts when needed, because the output byte check runs after the tree is built.
- Consider omitting samples altogether if the payload is too large or has no diagnostic value.

## 9. Do Not Store Raw Fragments When JSON Fails to Parse

This is the case requiring the greatest care. If JSON is malformed or truncated, `readTree()` may throw `JsonProcessingException` before constructing a complete tree. You cannot assume a safe `JsonNode` is available for redaction.

For example:

```json
{
  "username": "an",
  "password": "secret-value",
  "profile": {
```

If the parser hits EOF mid-object, the catch block may be tempted to save `rawJson.substring(0, 500)` to see the start. That is dangerous because the first 500 characters can contain the intact password or token.

For unparseable input, store metadata only by default:

```json
{
  "sampleStatus": "OMITTED_INVALID_JSON",
  "errorCode": "JSON_PARSE_ERROR",
  "line": 4,
  "column": 18
}
```

If syntax error reproduction is needed, construct a synthetic fixture from the schema and error location—for instance, an object missing a closing brace using dummy values. Store raw bodies in a special quarantine area only with an approved operational justification, encryption, restricted access, auditing, and short expiration.

## 10. Be Careful with Exception Messages and `JsonLocation`

Do not assume `exception.getMessage()` or `exception.toString()` is safe. Some mapping errors include input values in the message—for example, a string that could not be converted to a number or enum. Exceptions can also retain a source reference or location tied to parser contents.

Risky logging example:

```java
catch (JsonProcessingException exception) {
    logger.error("Cannot parse request: {}", exception.getMessage());
    logger.error("Full exception", exception);
}
```

Logging the entire exception can emit the message, cause, and stack trace. Depending on exception type and Jackson configuration, source information or fragments of input data may appear.

Instead, log selected metadata:

```java
catch (JsonProcessingException exception) {
    JsonLocation location = exception.getLocation();

    logger.warn(
            "Request JSON rejected; errorType={}, line={}, column={}, requestId={}",
            exception.getClass().getSimpleName(),
            location == null ? null : location.getLineNr(),
            location == null ? null : location.getColumnNr(),
            requestId
    );
}
```

Do not call `location.toString()` unnecessarily, as its string representation may include a source description. Extract only the needed line/column/offset.

With `JsonMappingException`, `getPathReference()` can help identify the failing property. However, paths sometimes contain user-supplied keys in dynamic maps; consider masking or truncating paths before logging. Do not put invalid values into logs just to aid debugging.

## 11. Disabling Source Inclusion in Parser Locations When Appropriate

Supported Jackson Core versions provide `StreamReadFeature.INCLUDE_SOURCE_IN_LOCATION` to control whether source references are included in location objects. For sensitive inputs, disable this feature on `JsonFactory`:

```java
JsonFactory factory = JsonFactory.builder()
        .disable(StreamReadFeature.INCLUDE_SOURCE_IN_LOCATION)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

When disabled, locations do not retain/display the source reference under the feature's default behavior. This reduces the risk of an error message or location inadvertently containing source content.

Verify that the feature exists in your project's `jackson-core` version. Even with source inclusion disabled, the application must still avoid logging raw requests, exception messages containing invalid values, or data stored in other variables. This is an additional defense layer, not a replacement for redaction and logging policies.

## 12. Path-Based Redaction Rather Than Field Name Alone

A field can be safe in one context yet sensitive in another. For example:

```json
{
  "order": {"id": "ORD-1001"},
  "customer": {"id": "CUST-9001"}
}
```

You may need to keep `order.id` for correlation while masking `customer.id`. A path-based policy can express:

```text
Allowed:
  order.id
  order.currency
  order.itemCount

Masked:
  customer.id
  customer.email
  customer.phone
  payment.cardNumber
  payment.authorization
```

For arrays, use wildcard paths such as `order.items[*].productCode`. Do not use fixed indices if the policy should apply to every element.

If payloads have dynamic keys—such as maps using emails or customer names as keys—the keys themselves can be sensitive data. In that case, redact the field names as well or replace the entire map with a marker/summary; masking values alone is insufficient.

## 13. Partial Masking Can Still Reveal Identity

Masking is often used to retain part of a value to help identify a record:

```text
email: a***@example.com
phone: ******0000
card: ************1111
```

However, masking is not anonymization. If a viewer has external context, a few remaining characters can suffice to identify a person or account. Some values have a small search space and can be brute-forced.

For authentication secrets such as passwords, bearer tokens, refresh tokens, API keys, CVVs, and private keys, never retain partial characters. Replace the whole value with a marker or omit it.

For identifiers needed to correlate multiple errors, consider pseudonymization using HMAC with a separately managed secret key:

```text
customerId = HMAC-SHA-256(logKey, originalCustomerId)
```

Do not use plain hashes for low-entropy values like phone numbers or short codes; an attacker can enumerate all possibilities. HMAC with a secret key mitigates reversal, though stable tokens remain linkable data and require access controls.

## 14. Not Just JSON: Sensitive Data Can Live in Messages, URLs, and Headers

A failed request is more than its body. Logging systems often also record:

- Request URLs with query parameters containing tokens or emails.
- HTTP headers `Authorization`, `Cookie`, `Set-Cookie`.
- Query strings like `?access_token=...`.
- Exception messages produced by third-party libraries.
- Message broker headers or metadata.
- Trace span attributes and baggage.
- Filenames or paths containing user information.

`JsonNode` redaction protects only the processed JSON tree. It does not automatically scrub HTTP headers, URLs, form data, multipart filenames, or trace attributes.

Apply dedicated redaction policies per logging channel. For headers, use an allowlist of safe headers instead of logging all headers and trying to enumerate sensitive ones. For URLs, strip query parameters or record only the route template rather than raw query strings unless necessary.

## 15. Dead-Letter Queues and Quarantine Storage

DLQs are commonly used to retain unprocessable messages for retry or investigation. If messages contain sensitive data, the DLQ is another production data store and must be protected at least as strictly as the primary store.

A policy should specify:

- Whether raw messages are needed or redacted copies suffice.
- If raw is needed for replay, who may read it and under what conditions.
- Whether raw messages are encrypted in transit and at rest.
- How encryption keys are managed and rotated.
- How long messages are retained before automatic deletion.
- Whether reads, exports, and replays are audited.
- On replay, whether secrets are still valid or need revocation/rotation.
- Whether DLQs may ever be copied to dev/test environments.

Do not use a DLQ as an indefinite archive with no retention limit. If the goal is solely error diagnosis, redacted copies usually suffice. If exact replay is required, raw messages need special access workflows and short TTLs.

## 16. Encryption, Access Control, and Retention

Redaction is not the only line of defense. Masked error samples may still contain identifiers, business data, or linkable information.

Operational safeguards:

1. **Encryption at rest:** encrypt files, databases, object storage, and queues per platform policy.
2. **Encryption in transit:** use TLS between applications, log collectors, brokers, and storage.
3. **Least privilege:** grant read access to error samples only to teams who genuinely need it.
4. **Audit:** record who views, exports, replays, or deletes samples.
5. **Retention:** set automatic TTLs; delete copies, indexes, and backups under appropriate policies.
6. **Environment separation:** do not copy raw production payloads to laptops, CI, sandboxes, or dev environments.
7. **Key management:** never store encryption keys or HMAC keys alongside the data.
8. **Incident response:** maintain a procedure for when a secret is discovered in logs.

If an access token has appeared in logs, deleting the log does not guarantee it was never copied. Consider revoking/rotating the token and handling copies under your security incident process.

## 17. Designing `ErrorSample` with Only Safe Metadata

Instead of storing an arbitrary object holding the full request and exception, define a dedicated data type for error samples:

```java
public record ErrorSample(
        String requestId,
        String errorCode,
        String exceptionType,
        Integer line,
        Integer column,
        String propertyPath,
        String sanitizedPayload,
        String sampleStatus
) {
}
```

Fields should have clear meanings:

- `requestId`: server-generated or validated/normalized correlation ID.
- `errorCode`: stable internal error code containing no input.
- `exceptionType`: exception class name only, not the full message.
- `line`, `column`: parser position if available.
- `propertyPath`: validated/masked path.
- `sanitizedPayload`: only the JSON after allowlisting/redaction and size limits.
- `sampleStatus`: `STORED`, `OMITTED_INVALID_JSON`, `OMITTED_TOO_LARGE`, or similar status.

Do not include `rawPayload`, `exceptionMessage`, or `stackTrace` in this record without a specific operational requirement. If stack traces are needed, store them in an error-tracking system with its own scrubbing policy.

## 18. A Safe Error-Handling Flow

A sample pipeline:

```text
HTTP/message input
       │
       ▼
Enforce body/decompression limits
       │
       ▼
Jackson parse + deserialize
       │
       ├── Success ──> validation/domain processing
       │
       └── Failure
              │
              ▼
       Collect safe metadata
       (error code, type, line/column)
              │
              ▼
       Is input valid JSON?
          │             │
         Yes            No
          │             │
          ▼             ▼
   Apply allowlist/    Omit raw sample;
   redaction policy    keep metadata only
          │             │
          └──────┬──────┘
                 ▼
        Enforce sample size/TTL
                 │
                 ▼
       Store in restricted sink
```

The key point is that every branch passes through the same policy before storage. Do not let a separate catch block write raw bodies while another branch redacts them.

## 19. Example of Handling Exceptions Without Saving Raw Data

```java
public ErrorSample handleJsonFailure(
        String requestId,
        String rawJson,
        JsonProcessingException exception,
        ObjectMapper mapper
) {
    JsonLocation location = exception.getLocation();

    String safeSample = SafeSampleFactory.create(rawJson, mapper);
    String status = safeSample == null
            ? "OMITTED_EMPTY"
            : safeSample.contains("OMITTED_")
                    ? "OMITTED"
                    : "STORED";

    String safePath = null;
    if (exception instanceof JsonMappingException mappingException) {
        // In real systems, scrub/allowlist the path before storing.
        safePath = sanitizePropertyPath(mappingException.getPathReference());
    }

    return new ErrorSample(
            requestId,
            classifyError(exception),
            exception.getClass().getSimpleName(),
            location == null ? null : location.getLineNr(),
            location == null ? null : location.getColumnNr(),
            safePath,
            safeSample,
            status
    );
}
```

`sanitizePropertyPath()` and `classifyError()` must return controlled values without copying input messages. For instance, `classifyError()` can map exception types to `JSON_SYNTAX_ERROR`, `JSON_MAPPING_ERROR`, or `INVALID_FORMAT`, rather than saving `exception.getMessage()`.

This is an illustrative skeleton; in production, use a dedicated result type for `SafeSampleFactory` rather than checking marker strings with `contains()`. The aim is to make sample status explicit and avoid misinterpreting a valid payload whose content happens to contain the text `OMITTED_`.

## 20. Error Samples for Invalid JSON: Metadata-Only or Synthetic Fixtures

If the parser fails before building a tree, there is no generally safe way to grab a raw slice and redact by field name. A text slice can cut across a key/value or contain a secret token without enough structure to recognize it.

Two safe approaches:

### 20.1. Metadata-Only

Store:

```json
{
  "requestId": "REQ-1001",
  "errorCode": "JSON_UNEXPECTED_EOF",
  "exceptionType": "JsonEOFException",
  "line": 12,
  "column": 4,
  "sampleStatus": "OMITTED_INVALID_JSON"
}
```

### 20.2. Synthetic Reproduction

Create a new fixture with a similar structure using fake data:

```json
{
  "customer": {
    "name": "Synthetic User",
    "email": "user@example.invalid"
  },
  "items": [
    {"quantity": "NOT_A_NUMBER"}
  ]
```

The fixture above intentionally omits closing brackets to reproduce an unexpected EOF; the values are fake data. Never copy raw prefixes from production requests into fixtures.

## 21. Preventing Leaks via Logging Frameworks and Tracing

Even when error-handling code does not log raw payloads, frameworks can record request bodies or exceptions via filters, interceptors, or APM agents. Check:

- Whether HTTP request/response logging filters record bodies.
- Whether Spring `CommonsRequestLoggingFilter` or similar middleware includes payloads.
- Whether APM agents capture request bodies, headers, or exception local variables.
- Whether OpenTelemetry spans attach `http.request.body` or custom attributes.
- Whether error trackers send local variables, breadcrumbs, or attachments.
- Whether message listeners log full messages when retries fail.

Place scrubbers/allowlists where data is captured, not just in a controller catch block. With tracing, record only route template, method, status, and correlation ID; do not put bodies or credentials in span attributes unless governed by an explicit policy.

## 22. Controlling Samples in Development and CI

Production error samples are often copied into issues, pull requests, chats, or test fixtures to reproduce bugs. Treat every export as a new data sharing event:

- Use synthetic fixtures first.
- Verify fixtures contain no real emails, phone numbers, tokens, cookies, or identifiers.
- Do not store secrets in repositories, even in private test files.
- Run secret scanners in CI to catch accidentally committed credentials.
- Do not put raw payloads into snapshot tests if snapshots are readable by people without production access.
- If realistic format tests are needed, generate dummy data with the same JSON shape and types.
- Delete ticket attachments/exports according to retention policy.

Even a redacted sample should be reviewed before committing. Field-name redaction can miss secrets inside free text or newly introduced fields.

## 23. Access Controls and Auditing for Error Samples

Not every engineer needs permission to read every failed payload. Access can be tiered:

| Role | Appropriate Permissions |
|---|---|
| On-call operations | View error code, timestamp, location, and redacted sample |
| Service developer | View redacted samples for assigned services |
| Security/privacy team | Investigate special requests under an audited workflow |
| Storage administrator | Manage systems/backups; no default permission to read contents |
| Automated replay worker | Read only required queues/topics and only during processing |

Audits should record who read/exported/replayed/deleted, when, for what purpose, and the ticket ID if required by process. Do not log sample contents inside the audit record itself.

## 24. When Is Keeping Raw Payloads for Replay Necessary?

Occasionally raw messages are required for exact replay—for example, bugs tied to byte encoding, signatures, field ordering, or parser-breaking inputs. However, this is an operational exception requiring separate evaluation.

If retaining raw data is unavoidable:

1. Store only in dedicated quarantine storage, never in regular logs.
2. Encrypt in transit and at rest; manage keys separately.
3. Restrict who can access it, requiring approval or break-glass if needed.
4. Audit every read/export/replay.
5. Enforce a short TTL and automatic deletion; check backups/replicas as well.
6. Never copy to dev/test; create synthetic or redacted versions for reproduction.
7. Revoke/rotate secrets potentially exposed in the payload.

Without these safeguards, retain only metadata and redacted copies. Replay convenience must not automatically override data minimization.

## 25. Common Design Mistakes

| Practice | Risk | Alternative |
|---|---|---|
| Logging entire `rawJson` in catch | Leaks PII/secrets on deserialization failure | Log only metadata and safe samples |
| Logging `exception.getMessage()` or full exception | Message may contain invalid values/source | Log exception type, error code, and selected location |
| Saving first 500 characters of failed body | Prefix may contain tokens/passwords | Omit raw sample when JSON fails to parse |
| Redacting only `password` and `token` | Misses aliases, nested values, free text | Path/schema allowlists supplemented by denylists |
| Redacting after logs are sent | Raw data already reached collectors/backups | Redact before every sink |
| Only encrypting files | Authorized readers still see raw data | Combine minimization, access control, auditing, and TTL |
| Storing DLQ indefinitely | Creates a long-lived production data store | Enforce TTL, encryption, and access reviews |
| Masking tokens to last four chars | Secret may still be usable or guessable | Redact entire credentials |
| Using `@JsonIgnore` to fix raw request logging | Does not stop loggers recording raw HTTP bodies | Scrub at the logging/capture layer |
| Checking samples only visually | Secrets may hide in unfamiliar fields or free text | Automated policy + review + secret scanning |

## 26. Testing Redaction Policies

Redaction policies must be tested like data-processing code, not verified with a single trivial payload.

Cases to include:

- Sensitive fields at the root object.
- Sensitive fields nested multiple levels deep.
- Sensitive fields inside arrays.
- Name variants such as `access_token`, `accessToken`, `ACCESS-TOKEN`.
- Secrets inside generic fields such as `message`, `metadata`, or `value`.
- Maps with dynamic keys containing sensitive data.
- JSON `null`, root scalars, root arrays, and empty objects.
- Syntactically invalid or truncated JSON: no raw fragment stored.
- JSON with multiple root tokens: rejected if policy requires a single document.
- Oversized payloads: sample omitted with a clear status.
- Exception messages containing invalid values: log output does not contain those values.

A basic test for the redactor:

```java
@Test
void redactsSensitiveFieldsAtEveryNestedLevel() throws Exception {
    String json = """
            {
              "name": "Synthetic User",
              "access_token": "secret-token",
              "items": [
                {"cardNumber": "4111111111111111"}
              ]
            }
            """;

    JsonNode input = mapper.readTree(json);
    JsonNode safe = JsonRedactor.redact(input);
    String output = mapper.writeValueAsString(safe);

    assertFalse(output.contains("secret-token"));
    assertFalse(output.contains("4111111111111111"));
    assertTrue(output.contains("[REDACTED]"));
}
```

This test covers only the illustrative denylist. With an allowlist, test that unapproved fields are excluded by default, even if those fields never appeared in prior tests.

## 27. Safe Error-Sample Handling Workflow

An implementation workflow may include:

1. Read requests within configured byte/decompression limits.
2. Parse and bind using an `ObjectMapper` with appropriate `StreamReadConstraints`.
3. On error, classify the exception without logging the raw message.
4. Extract safe metadata such as request ID, exception type, line, and column.
5. If JSON parses completely, build a separate tree and apply path-based allowlist/redaction.
6. If JSON fails to parse, do not store raw prefixes or fragments; use metadata-only or synthetic fixtures.
7. Check size limits on the redacted sample; omit if exceeded.
8. Write samples to a sink with access control, encryption, auditing, and TTL.
9. Scrub headers, URLs, tracing attributes, and error trackers independently of the body.
10. Test both error paths and framework auto-capture paths.

## 28. Key Takeaways

- Failed requests can contain PII, credentials, payment data, and secrets; logs/DLQs/error samples are copies of data that must be protected.
- Do not store raw JSON or full exception messages by default.
- Prefer metadata-only; if samples are required, apply path-based allowlists and redaction before writing.
- Field-name denylists help but are insufficient to detect secrets in unfamiliar fields, free text, URLs, or dynamic keys.
- `JsonNode` lets you traverse objects/arrays and create redacted copies for valid JSON.
- Do not serialize/log the original tree after creating a redacted copy; every sink must receive only scrubbed data.
- If JSON is syntactically invalid or truncated, do not store raw fragments/prefixes because safe general redaction is impossible; keep metadata or create synthetic fixtures.
- Do not log `exception.getMessage()`, `exception.toString()`, `location.toString()`, or full stack traces by default.
- `StreamReadFeature.INCLUDE_SOURCE_IN_LOCATION` can be disabled in supported Jackson versions to reduce source data in locations; this is an extra defense layer only.
- Enforce size/depth limits on requests and samples; never truncate JSON strings arbitrarily mid-stream.
- Masking is not anonymization; never leave usable portions of credentials.
- DLQs/quarantines require encryption, least privilege, auditing, TTLs, and dedicated replay procedures.
- Scrub headers, URLs, traces, APM, message brokers, and error trackers; a JSON body redactor does not protect other channels.
- Use synthetic data for fixtures/tests; scan for secrets before committing or sharing samples.

When storing error samples, the goal is to retain enough information to understand and reproduce the error category without needlessly duplicating production data. Prioritize metadata and allowlists, redact before every storage sink, omit samples that cannot be safely parsed, and protect remaining data with narrow access controls, auditing, and clear retention limits.
