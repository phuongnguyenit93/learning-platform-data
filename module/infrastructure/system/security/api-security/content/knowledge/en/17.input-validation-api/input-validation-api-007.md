# Validation errors without leaking implementation details

Validation errors must be clear enough for clients to fix requests, yet they must never turn into a channel exposing internal API structure. Returning `Invalid request` for every failure makes integration painful; conversely, returning raw exceptions, SQL, table names, file paths, class names, stack traces, or sensitive client-supplied values helps attackers map how the system works and locate further weaknesses.

The goal is designing an error contract with business-useful information: stable error codes, public fixable fields, and safe messages. Technical debugging details belong in access-controlled internal logs, tied to a correlation ID so operations teams can investigate.

Within `SECURITY_API_SECURITY`, validation must be designed per endpoint, object, and business flow. The API must validate inputs before executing side effects, bound untrusted data, and return consistent errors without exposing secrets, other users' data, or internal implementation details.

## 1. What can validation errors leak?

Error messages returned externally are part of the attack surface. If an API returns raw internal details in responses, attackers can gather the following clues:

| Leaked information | Unsafe example | Risk |
|---|---|---|
| Stack traces | Package, class, method names, line numbers | Exposes application structure and execution paths |
| Database details | Table/column names, SQL, constraint names | Exposes schema and query patterns |
| Framework details | `MethodArgumentNotValidException`, Hibernate/Jackson messages | Fingerprints framework, versions, and configuration |
| Filesystem/paths | `C:\app\secrets\...`, `/srv/app/uploads/...` | Exposes server layout and file locations |
| Rejected values | Tokens, passwords, emails, card numbers, or full payloads | Leaks secrets and personal data |
| Internal fields/properties | `isRootAdmin`, `passwordHash`, `tenantSecret` | Exposes internal models and sensitive fields |
| Upstream responses | Raw error bodies from payment/OCR/providers | Leaks dependency details or credentials |
| Resource existence | Error differences between real IDs and non-existent IDs | Enables object or account enumeration |
| Internal policies | Rule names, abuse detection thresholds, expressions | Helps attackers tune requests to evade controls |

Example response that must never be returned:

```json
{
  "error": "org.hibernate.exception.ConstraintViolationException",
  "message": "duplicate key violates constraint uk_users_email at users.email",
  "sql": "insert into users(email, password_hash, tenant_id) ...",
  "stackTrace": "com.example.identity.UserRepository.save(UserRepository.java:87)"
}
```

Clients do not need exception names, SQL statements, or constraint names to fix their requests. Those details belong in protected internal logs linked by a request ID.

## 2. Principles for safe yet useful errors

A well-designed validation response should follow these principles:

1. **Contract-aligned information:** return only fields and rules clients are permitted to know.
2. **Stable error codes:** clients branch on `code`, independent of message wording or language.
3. **Never reflect sensitive data:** never return passwords, tokens, rejected values, or entire payloads.
4. **No implementation leakage:** never return exception classes, stack traces, SQL, paths, internal table/column names, or raw dependency responses.
5. **Do not reveal out-of-scope resources:** validation errors must never confirm whether objects, users, or tenants exist.
6. **Separate external and internal information:** clients receive safe messages; internal logs retain debugging details.
7. **Cross-endpoint consistency:** identical error categories share the same schema and semantics.
8. **No side effects on invalid requests:** validation and authorization must run before sensitive actions.

Not every error has to be vague. If `pageSize` exceeds the published limit, the response can state the maximum allowed limit. If `email` is malformed, returning `INVALID_FORMAT` is appropriate. What must be avoided is revealing internal limits, storage internals, or data outside the caller's permissions.

## 3. Distinguishing validation, authentication, authorization, and conflict

Different error types must be represented with accurate semantics. Using one validation error code for every scenario can mask security failures or mislead clients.

| Error category | Question | Typical HTTP status |
|---|---|---|
| Syntax/parse error | Can the request be read in the API's format? | `400 Bad Request` |
| Validation error | Do values satisfy the input contract? | `400` or `422`, per API convention |
| Authentication error | Does the caller have valid credentials? | `401 Unauthorized` |
| Function/object authorization | Is the caller allowed to perform the action on the object? | `403 Forbidden` or `404` to hide objects |
| State conflict | Is the data valid yet disallowed by current state? | `409 Conflict` |
| Rate limit/quota | Has the caller exceeded usage limits? | `429 Too Many Requests` |
| Unexpected server failure | Did an unexpected internal error occur? | `500 Internal Server Error` |

For example: `quantity` as a string instead of a number can be `400`; `quantity=-5` can be `422` if the API distinguishes semantic validation; a user lacking permission to edit an invoice is `403`; an invoice already paid and immutable is `409`. An invalid token is not a body validation error.

Choosing `400` for both syntax and validation errors is also acceptable if specified by the API contract. If `422` is used for syntactically valid content that violates domain rules, apply it consistently and document it clearly in the API documentation.

## 4. Standardizing responses with Problem Details

A common format is Problem Details for HTTP APIs using media type `application/problem+json`. Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/api/v1/profiles",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "displayName",
      "code": "INVALID_LENGTH",
      "message": "Display name must contain between 1 and 80 characters."
    },
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Enter a valid email address."
    }
  ],
  "traceId": "01J..."
}
```

The fields `type`, `title`, `status`, `detail`, and `instance` belong to the Problem Details structure. APIs can add documented extensions such as `code`, `errors`, and `traceId`.

### 4.1. Meaning of each field

- `type`: public URI identifying the error category; never use internal URLs or admin endpoints.
- `title`: short, stable title for the error category.
- `status`: must match the actual HTTP status code.
- `detail`: concise explanation actionable by the client.
- `instance`: URI referencing the request; never include query strings or sensitive data.
- `code`: stable error code for programmatic client handling.
- `errors`: list of field-level errors filtered against the public schema.
- `traceId`: log lookup identifier, not a token or authorization proof.

`detail` and `message` must not contain raw exception messages. `traceId` should be unpredictable and used only to correlate with support/logs; never allow clients to use it to fetch log entries or internal state.

### 4.2. Never include query strings in instance

Unsafe example:

```text
/api/reset-password?email=alice@example.com&token=secret-value
```

Putting this raw URI into `instance` exposes the email or reset token in responses and logs. Store only the normalized path or a request reference without query/body data. Never echo upload URLs, callback URLs, or URLs with signed query parameters.

### 4.3. Caching and headers

Error responses can contain user- or request-related information. For sensitive endpoints, generally include `Cache-Control: no-store`. Never let proxies or CDNs cache responses carrying personal data or authentication details. Set `Content-Type` properly and never return HTML debug pages for APIs.

## 5. Field-level errors: returning just what the client needs

Per-field errors help clients display feedback and correct input. However, internal field paths can expose internal property names, classes, or object hierarchies the API should not publish.

Helpful response example:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be greater than zero."
    }
  ]
}
```

Response that must not be returned:

```json
{
  "field": "userEntity.credentials.passwordHash",
  "rejectedValue": "$2a$12$...",
  "message": "must match internal password policy validator PasswordRulesV4"
}
```

### 5.1. Use field names from the API contract

Returned field names must belong to the public request schema. If a validator fails on an internal property or a field outside the allowlist, map it to a safe public field name or a generic `request` error.

For nested objects, paths like `addresses[0].postalCode` may be returned if the path belongs to the public schema, indexes are bounded, and no internal class/property names appear. Never reflect arbitrary paths straight from exceptions into responses.

### 5.2. Return only controlled error codes and messages

Map internal validator errors to public codes:

| Internal validator | Public error code | Safe message |
|---|---|---|
| `NotBlank` | `REQUIRED` | This field is required. |
| `Email` | `INVALID_FORMAT` | Enter a valid email address. |
| `Size` | `INVALID_LENGTH` | The value has an invalid length. |
| `Positive` | `OUT_OF_RANGE` | Enter a value greater than zero. |
| `Pattern` | `INVALID_FORMAT` | The value has an invalid format. |
| Unknown/internal validator | `INVALID` | The supplied value is invalid. |

Messages can be more specific when the rule is part of the API contract. Do not return annotation names, validator class names, internal regexes, or full policy expressions.

### 5.3. Never return rejected values

Do not include `FieldError.getRejectedValue()` or similar values in responses. That value could be a password, API key, token, card number, personal data, or an oversized payload. Even when a field is not secret, reflecting untrusted values can enable client-side XSS, log injection, or bloated responses.

To help clients identify which field failed, return only the public field name and error code. If debugging input values is necessary, log a masked or controlled fingerprint only with legitimate justification and never record secrets.

## 6. Do not turn validation into a data enumeration oracle

Overly specific error messages can help attackers distinguish internal states or probe for resources.

### 6.1. Account enumeration

Registration, login, or password reset endpoints must not return clear differences between existing and non-existing emails when security policy requires concealment.

Unsafe example:

```json
{ "code": "EMAIL_NOT_REGISTERED", "message": "No user row found for alice@example.com" }
```

A more appropriate response is a generic message such as `If an account matches the submitted information, further instructions will be sent.` The system can still log the exact reason internally under access control.

### 6.2. Object/tenant enumeration

If an endpoint accepts `orderId`, do not let validation responses reveal whether the object exists in another tenant. Returning `403` for a real ID and `404` for a non-existent ID can create an oracle. Depending on policy, return the same `404` response for both non-existent and out-of-scope objects.

Similarly, never return `tenant not found`, `user belongs to another tenant`, or owner names if the caller is not permitted to know. Enforcing object authorization before returning field-level validation details prevents leaking schemas or states of unauthorized resources.

### 6.3. Do not expose internal constraints

Databases can reject writes due to unique constraints, foreign keys, or check constraints. Never return constraint names or column names. When a conflict is part of the business contract, map it to a public error such as `EMAIL_ALREADY_IN_USE` or `STATE_CONFLICT` without confirming unnecessary details.

Not every `DataIntegrityViolationException` is a client error. It can also signal a bug, race condition, or inconsistent internal data. Map only known constraints to business errors; treat unknown cases as server errors and log them securely.

## 7. Validate before side effects and at the right trust boundaries

Validation must execute on the server even when the frontend validates inputs. Clients can be modified, bypassed, or skipped altogether.

A typical sequence:

1. Check request size, content type, and syntax.
2. Authenticate the caller.
3. Determine tenant/principal from a trusted source.
4. Check object/action permissions and object hiding policies.
5. Validate DTOs and pre-action business rules.
6. Execute transactions/side effects once all conditions pass.
7. Write audit logs and return responses matching actual outcomes.

Exact ordering can vary by endpoint to prevent object or account leakage. Regardless, side effects must never run before discovering an invalid request or unauthorized actor. For conditions depending on database state, guard checks and updates using appropriate transactions, locks, or optimistic versioning to prevent race conditions.

### 7.1. DTO allowlists instead of entity binding

Accept only fields clients are permitted to send. For instance, a profile update endpoint should use an `UpdateProfileRequest` containing only `displayName` and `phoneNumber`, never binding directly to an entity containing `role`, `tenantId`, `passwordHash`, or `isVerified`.

Validation checks types, lengths, formats, and business rules; authorization decides whether the actor may modify that field. A valid field value can still be forbidden to change. Never use validation errors as a substitute for property-level authorization.

### 7.2. Unknown fields and mass assignment

The API contract must specify whether unknown fields are rejected or ignored. For sensitive endpoints, rejecting requests with out-of-schema fields catches client mistakes and reduces mass assignment risk. Responses can use `UNKNOWN_FIELD` or `INVALID_REQUEST`, yet must not confirm that internal fields exist.

If returning the unsupported field name, echo only a length-bounded name stripped of control characters and verified not to match sensitive internal property names. A safer option for administrative endpoints is returning a generic unknown-field error.

## 8. Handling parser and framework errors

Errors can occur before DTO validation runs: malformed JSON, invalid enums, date parsing failures, mismatched media types, or unconvertible fields. Frameworks often attach technical messages, tokens near the error location, or class names. Never return those raw details.

Parser error that must not be returned:

```text
Cannot deserialize value of type java.time.LocalDate from String "yesterday"
at [Source: (InputStream); line: 1, column: 42] through reference chain: Request["birthDate"]
```

Instead, return:

```json
{
  "code": "INVALID_REQUEST_FORMAT",
  "detail": "The request body is not in the expected format."
}
```

If the field path belongs safely to the public schema, you may return that field with code `INVALID_FORMAT`. Never return raw parser locations, class names, or fragments of the offending body.

## 9. Spring Boot implementation example

### 9.1. DTO and validation contract

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    @Size(max = 254)
    String email
) {}
```

The public DTO constrains input fields. Limits `80` and `254` are examples; align them with your product contract. Never place `role`, `tenantId`, `passwordHash`, or server-managed fields in this DTO.

### 9.2. Mapping errors to public codes

The example below returns only allowlisted fields, server-defined error codes, and controlled messages. It never returns rejected values or exception messages:

```java
@RestControllerAdvice
class ApiValidationExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {

        List<Map<String, String>> errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                "field", publicField(error.getField()),
                "code", publicCode(error.getCode()),
                "message", publicMessage(error.getCode())
            ))
            .toList();

        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.BAD_REQUEST);
        problem.setTitle("Request validation failed");
        problem.setDetail("One or more request fields are invalid.");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("errors", errors);

        return ResponseEntity.badRequest()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }

    private String publicField(String field) {
        return switch (field) {
            case "displayName" -> "displayName";
            case "email" -> "email";
            default -> "request";
        };
    }

    private String publicCode(String validatorCode) {
        if (validatorCode == null) return "INVALID";
        return switch (validatorCode) {
            case "NotBlank", "NotNull" -> "REQUIRED";
            case "Email", "Pattern" -> "INVALID_FORMAT";
            case "Size" -> "INVALID_LENGTH";
            case "Positive", "PositiveOrZero", "Min", "Max" -> "OUT_OF_RANGE";
            default -> "INVALID";
        };
    }

    private String publicMessage(String validatorCode) {
        return switch (publicCode(validatorCode)) {
            case "REQUIRED" -> "This field is required.";
            case "INVALID_FORMAT" -> "The value has an invalid format.";
            case "INVALID_LENGTH" -> "The value has an invalid length.";
            case "OUT_OF_RANGE" -> "The value is outside the allowed range.";
            default -> "The supplied value is invalid.";
        };
    }
}
```

This is a simplified example. In real applications, `publicField` should be scoped per request DTO or API schema rather than using one global allowlist across all endpoints. If field paths contain nested indexes, normalize and bound indexes before returning them. Deduplicate errors, cap maximum error count, and apply localization per contract.

`HttpStatus.BAD_REQUEST` is used here for illustration. If the API uses `422` for semantic validation, update both documentation and tests consistently. `ProblemDetail` is available in compatible Spring Framework versions; match the implementation to your project's framework version.

### 9.3. JSON parse errors

```java
@ExceptionHandler(HttpMessageNotReadableException.class)
ResponseEntity<ProblemDetail> handleUnreadableBody() {
    ProblemDetail problem = ProblemDetail.forStatus(
        HttpStatus.BAD_REQUEST);
    problem.setTitle("Invalid request format");
    problem.setDetail("The request body could not be parsed.");
    problem.setProperty("code", "INVALID_REQUEST_FORMAT");

    return ResponseEntity.badRequest()
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .cacheControl(CacheControl.noStore())
        .body(problem);
}
```

Do not include `exception.getMessage()`, `getMostSpecificCause()`, or raw JSON fragments in the response. If an error location is needed for debugging, write it to filtered logs with a correlation ID.

### 9.4. Unexpected errors

Unexpected failures need a generic response:

```json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed.",
  "code": "INTERNAL_ERROR",
  "traceId": "01J..."
}
```

Stack traces and exception causes belong in internal logs with restricted access. Never return `exception.getMessage()` merely because an API is internal; internal networks do not make every caller trustworthy.

## 10. Internal logs: detailed enough to debug without creating a second secret store

Separate client responses from technical logs. Logs may hold more detail, yet they must still follow data minimization and access control.

### 10.1. What to log

- Timestamp, service, environment, and endpoint/method.
- Correlation ID/trace ID and request ID.
- Internal error code and corresponding public error code.
- Exception type and stack trace when needed for investigation.
- Actor/service identity and tenant scope in permitted form.
- Normalized field name, validator code, and allow/deny outcome.
- Processing result, duration, and transaction status.

### 10.2. What not to log

- Passwords, access tokens, refresh tokens, API keys, cookies, private keys, and secrets.
- Full request bodies or rejected values unless specifically justified.
- Card numbers, CVVs, payment credentials, or sensitive personal data.
- Raw query strings containing tokens or private data.
- Uploaded file contents or sensitive data solely to reproduce errors.

If inspecting a value is necessary, consider masking, truncating, tokenizing, or computing a keyed HMAC fingerprint with a protected key. Plain hashes of emails or phone numbers can be dictionary-attacked due to predictable value domains.

### 10.3. Preventing log injection

Attackers can inject newlines, tabs, control characters, or forged log lines into logged fields. Use structured logging, safe serializers, and control-character normalization. Never concatenate raw input into log lines. Bound field lengths and never let callers supply arbitrary `traceId` values to spoof events of other requests.

## 11. Database and external service errors

### 11.1. Database constraints

Database errors frequently include constraint names, tables, columns, SQL statements, or offending values. Translate known cases into domain/public codes.

Examples:

```text
Unique email conflict -> EMAIL_ALREADY_IN_USE
Invalid workflow transition -> STATE_CONFLICT
Unknown integrity failure -> INTERNAL_ERROR
```

Map a specific constraint only when business semantics are well defined. If a unique conflict could reveal whether an account exists, return a generic response per enumeration policy. Race conditions can still happen despite pre-write validation; database constraints are the final safety net, and responses must map them safely.

### 11.2. Upstream/provider errors

Never forward raw error bodies from payment providers, cloud storage, email services, or OCR providers. Upstream responses may leak internal request IDs, URLs, buckets, account references, or configuration details. Map them to stable public errors like `UPSTREAM_UNAVAILABLE`, `OPERATION_REJECTED`, or `INTERNAL_ERROR` per contract.

If an upstream returns an error actionable by the client, expose only an approved mapping. Store provider details and raw responses in protected logs along with the provider request ID for troubleshooting.

### 11.3. Do not treat every error as validation

Database timeouts, network errors, mapping bugs, or unavailable dependencies are not client data errors. Returning `422` for internal failures misleads clients into retrying futile payload edits and skews monitoring metrics. Keep `4xx` and `5xx` categories distinct and monitor error rates per service/endpoint.

## 12. Protecting error responses from caching and client-side injection

JSON responses may still be rendered in web apps or log consoles. Never reflect uncontrolled user-supplied strings in `message`. When clients render messages inside HTML, they must render as plain text or escape per context; never insert directly into `innerHTML`.

Principles:

- Use standard JSON serializers; never manually concatenate JSON strings.
- Never return HTML error pages containing exception details.
- Set `Cache-Control: no-store` on responses involving private or authentication data.
- Prevent CDNs from caching `401`, `403`, or user-specific validation errors unless cache keys guarantee isolation.
- Exclude tokens/PII from URLs, `instance`, redirect locations, or debug headers.
- Bound the number of field errors and total response size so invalid requests cannot generate huge responses.

## 13. Versioning and stability of the error contract

Clients can depend on error codes for a long time. Therefore:

- Keep `code` values stable across releases when semantics remain unchanged.
- Never require clients to parse `message` text to decide behavior.
- Add new fields in a backward-compatible manner.
- Do not arbitrarily switch status codes between `400` and `422`.
- When public validation rules change, update API documentation and versioning policies.
- Message wording can be localized; codes must stay stable.
- Never expose validator/framework names in public codes.

For example, clients should handle `EMAIL_ALREADY_IN_USE` or `INVALID_LENGTH` rather than checking whether the message contains the word `email` or annotation name `Size`.

## 14. Testing that validation errors do not leak

Tests must verify both usefulness and non-disclosure. Send payloads containing synthetic sensitive data to confirm it never appears in responses or unauthorized logs.

| Scenario | Expected outcome |
|---|---|
| Required field left blank | Public code `REQUIRED`, public field, and safe message |
| Malformed email | `INVALID_FORMAT`; do not echo full value unnecessarily |
| Malformed JSON | `400` with generic message; no parser trace |
| Sending internal fields like `passwordHash` or `isAdmin` | Rejected per schema; internal model not exposed |
| Sending invalid password/token format | Rejected value or secret not returned |
| Database unique constraint | Public domain code; SQL, table, and constraint names hidden |
| Upstream returns stack trace/sensitive body | API does not forward raw body |
| Unexpected failure | Generic `500` with trace ID; stack trace only in protected logs |
| Cross-tenant object ID | Does not reveal object existence or tenant owner |
| Non-existent password reset email | Response prevents account enumeration |
| Values with newlines/control characters | No log injection |
| Oversized values/many invalid fields | Response and log sizes bounded |
| Validation response | Body `status` matches HTTP status; proper content type and cache policy |
| Validation failure | No database writes, messages, emails, or unintended side effects |
| Client retry after timeout | No duplicate side effects if operation is idempotent |

### 14.1. Checking responses with sensitive sentinels

In tests, submit sentinel values such as `TEST_SECRET_9f3...`, `FAKE_PASSWORD_...`, or a synthetic path, then assert they do not appear anywhere in the response. Check nested fields, `detail`, `instance`, headers, and error extensions.

Do not search only for keywords like `password` or `token`; assert against the exact synthetic secret value sent. A response might omit the field name while still echoing the value.

### 14.2. Testing logs separately

A safe response does not prove logs are safe. Use test loggers/appenders or pipeline tests to confirm secrets are redacted and control characters are encoded. Verify log access permissions and retention in operations.

### 14.3. Testing enumeration resistance

Send requests for both existing and non-existing accounts/objects and compare status codes, schemas, messages, and observable signals. When policy requires concealment, responses must remain uniform as needed. Avoid introducing obvious timing differences, without promising that every branch runs in identical wall-clock time.

## 15. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning raw `exception.getMessage()` | Leaks framework, SQL, paths, or data | Map to public error codes/messages |
| Returning stack traces in responses | Exposes classes, methods, and line numbers | Log stack traces only in protected logs |
| Echoing rejected values | Leaks passwords, tokens, PII, or payloads | Never return input values |
| Returning internal field paths | Exposes entities/models and sensitive fields | Allowlist public field paths |
| Forwarding database/upstream errors | Leaks schemas, provider details, or secrets | Map to domain/public errors |
| Using one generic error for auth and validation | Clients misbehave; can leak objects | Separate `400/422`, `401`, `403/404`, `409` |
| Response differences revealing accounts/objects | Enumeration | Apply response masking per policy |
| Validating only on the frontend | Direct requests bypass checks | Enforce validation on the server |
| Validating after side effects | Invalid requests still mutate state | Validate/authorize first and use transactions |
| Logging full payloads | Creates a second secret store | Data minimization, masking, and access control |
| Not bounding error counts | Huge responses and resource waste | Bound error count and response size |

## 16. Validation error review checklist

- [ ] API uses a consistent, documented error schema.
- [ ] HTTP statuses accurately distinguish syntax, validation, authentication, authorization, conflict, and rate limits.
- [ ] `code` is stable; clients do not parse messages or exception names.
- [ ] Field paths belong strictly to the public schema and are allowlisted.
- [ ] Rejected values, passwords, tokens, cookies, secrets, and sensitive payloads are never returned.
- [ ] Stack traces, SQL, table/column/constraint names, filesystem paths, and framework details are never returned.
- [ ] Parser/database/upstream errors are mapped safely.
- [ ] `instance`, trace IDs, and headers exclude query/body data or credentials.
- [ ] Account/object enumeration is handled per concealment policy.
- [ ] Validation and authorization run before side effects; transactions protect state checks.
- [ ] DTO allowlists prevent mass assignment; validation never replaces authorization.
- [ ] Internal logs include correlation IDs, redaction, structured logging, access controls, and retention.
- [ ] Responses bound error counts/sizes, set proper content types, and apply suitable cache policies.
- [ ] Tests confirm synthetic secret sentinels never appear in responses or logs.
- [ ] Tests cover parser errors, DB/upstream errors, enumeration, and zero side effects on validation failure.

Safe validation errors do not require hiding everything from clients. An API should clearly indicate which public fields need correction and return stable error codes clients can handle, while keeping stack traces, SQL, rejected values, framework internals, and sensitive data inside protected logging systems. When error contracts are standardized, fields are allowlisted, errors are mapped semantically, and both responses and logs are tested, the API becomes easier to integrate while minimizing the risk of turning error messages into system reconnaissance channels.
