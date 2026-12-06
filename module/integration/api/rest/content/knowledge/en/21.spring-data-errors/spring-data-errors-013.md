# Internationalizing Messages Alongside Stable Error Codes

## 1. One Error, Multiple Languages, Yet One Single Business Meaning

A customer creation API serves two client groups: a Vietnamese app and an English-speaking partner. When an email already belongs to a customer in the same tenant, both clients must recognize the **exact same business condition** to display a warning, stop retrying, or switch to a recovery flow. Yet human-facing text should match the user's language.

~~~http
POST /api/customers HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json, application/problem+json
Accept-Language: vi-VN,vi;q=0.9,en;q=0.7
Content-Type: application/json

{"email":"existing@example.test","displayName":"Nguyễn An"}
~~~

The server returns **409 Conflict** with `code: CUSTOMER_ALREADY_EXISTS` regardless of language. If a client sends `Accept-Language: en`, the server can switch `title/detail` to English while **never changing the error code, HTTP status, or problem type identifier**.

In the **Spring Data and Errors** chapter of **INTEGRATION_API_REST**, this lesson combines resource/URI design, HTTP methods/statuses, data contracts, Problem Details, validation, authentication/authorization, OpenAPI, and testing with Java/Spring Boot.

After this lesson, you will be able to:

1. Design stable error codes so clients branch like a **state machine** instead of parsing prose.
2. Internationalize `title`, `detail`, and field-level messages via **`MessageSource`**.
3. Negotiate languages with **`Accept-Language`**, return `Content-Language`, and apply predictable fallbacks.
4. Map Spring MVC, Bean Validation, data constraints, and security errors to semantically accurate HTTP statuses/Problem Details.
5. Publish OpenAPI docs, test across locales, protect sensitive data, and govern the error code lifecycle.

> **Principle:** **Error codes are contracts for programs; messages are content for humans.** Changing a language or improving an explanation must never route a client down a different business branch.

## 2. Error Contract: Stable Elements vs Translations

| Field | Example | When Locale Changes |
|---|---|---|
| **HTTP status** | `409` | **Unchanged** |
| **`type`** | `.../customer-already-exists` | **Unchanged** |
| **`code`** *(API extension)* | `CUSTOMER_ALREADY_EXISTS` | **Unchanged** |
| **`title/detail`** | “Khách hàng đã tồn tại” | **Translated** |
| **`violations[].field/code`** | `displayName/FIELD_REQUIRED` | **Unchanged** |
| **`violations[].message`** | “Trường bắt buộc.” | **Translated** |
| `traceId` if present | Correlation ID | Unchanged, used for log lookup |

**RFC 9457** defines `type/title/status/detail/instance` for `application/problem+json`; **`code/violations` are non-standard extensions** added by the API and must appear in OpenAPI. `title` summarizes the problem type and should only vary across occurrences for **localization**; `detail` may describe the specific circumstance.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi-VN
Cache-Control: no-store

{"type":"https://api.example.test/problems/customer-already-exists",
 "title":"Khách hàng đã tồn tại","status":409,
 "detail":"Đã có khách hàng với thông tin định danh này.",
 "code":"CUSTOMER_ALREADY_EXISTS"}
~~~

With `Accept-Language: en`, status/type/code stay identical, while `title="Customer already exists"` and `detail="A customer with this identifier already exists."`. **SDKs must never branch by comparing translated `title`/`detail` strings**.

## 3. HTTP Statuses and Business Error Codes Must Be Consistent

| HTTP | When | Reference Code |
|---|---|---|
| **400** | Invalid body/fields per policy | `REQUEST_VALIDATION_FAILED` |
| **401/403** | Missing credentials / insufficient permissions | `AUTHENTICATION_REQUIRED` / `ACCESS_DENIED` |
| **404** | Resource absent or not disclosed | `RESOURCE_NOT_FOUND` |
| **409** | State conflict / unique business rule violation | `CUSTOMER_ALREADY_EXISTS` |
| **412** | `If-Match` unsatisfied | `PRECONDITION_FAILED` |
| **422** | Syntactically valid content unprocessable per policy | `BUSINESS_RULE_VIOLATION` |
| **429/503** | Quota exceeded / temporarily unavailable | `RATE_LIMIT_EXCEEDED` / `SERVICE_UNAVAILABLE` |
| **500** | Unexpected failure | `INTERNAL_ERROR` |

Choosing **400 vs 422** for semantic validation must stay consistent across the contract. **401 must keep the `WWW-Authenticate` challenge** when required by the auth scheme; 429 may include `Retry-After`. Never return **200 OK** with an `ERROR` code for a failed request, and never turn every database exception into 409: classify the true root cause.

## 4. `Accept-Language`, `Content-Language`, and Fallback

~~~http
Accept-Language: vi-VN,vi;q=0.9,en;q=0.6
~~~

Suppose the API supports `vi-VN/vi/en`, defaulting to `vi-VN`:

| Request | Response Language |
|---|---|
| `vi-VN` | `vi-VN` |
| `en` | `en` |
| Unsupported `fr-FR` or omitted | `vi-VN` |

Use **`Content-Language`** to declare the actual language returned. Cacheable localized responses need **`Vary: Accept-Language`**; for private errors, choose **`Cache-Control: no-store`**. `Accept-Language` never determines permissions, tenant, business state, or pricing. Never place raw header values in metric labels.

**Do not translate machine data:** JSON `amountMinor:150000`, `currency:"VND"`, UTC/ISO 8601 timestamps, and enums/error codes must keep contract formatting. Human-facing messages may format numbers/dates per locale using only curated parameters, avoiding echoing sensitive input, tokens, or SQL. Unsupported locales must fall back **predictably** without causing 500s.

## 5. Message Catalogs Differ from Public Error Codes

~~~text
CUSTOMER_ALREADY_EXISTS                  # public stable machine code
  HTTP 409, type: .../customer-already-exists
  title key: error.customer.exists.title
  detail key: error.customer.exists.detail
    vi: Khách hàng đã tồn tại
    en: Customer already exists
~~~

**`error.customer.exists.title`** is an **internal bundle** key whose structure can change during refactoring. **`CUSTOMER_ALREADY_EXISTS`** belongs to the public contract and must retain stable semantics.

Maintain a registry `(code, HTTP status, type URI, message keys, client action)`. For instance, `REQUEST_VALIDATION_FAILED` asks to fix input; `VERSION_CONFLICT` asks to re-read the resource; `RATE_LIMIT_EXCEEDED` triggers backoff/`Retry-After`; `INTERNAL_ERROR` returns only safe details. **Never reuse a code for a different meaning**, and never use class names or `Exception.getMessage()` as public codes.

## 6. Spring Boot 3: `MessageSource` and `LocaleResolver`

Place resource bundles under `src/main/resources/i18n/`. `errors.properties` serves as the default English catalog, while `errors_vi.properties` holds Vietnamese translations:

~~~yaml
spring:
  messages:
    basename: i18n/errors
    encoding: UTF-8
~~~

~~~properties
# errors.properties (fallback English)
error.customer.exists.title=Customer already exists
error.customer.exists.detail=A customer with this identifier already exists.
error.validation.title=Invalid request
error.validation.detail=Please correct the indicated fields.
error.field.required=This field is required.
error.field.format=Invalid field format.
error.field.length=Invalid field length.
error.field.invalid=Invalid field value.
~~~

~~~properties
# errors_vi.properties
error.customer.exists.title=Khách hàng đã tồn tại
error.customer.exists.detail=Đã có khách hàng với thông tin định danh này.
error.validation.title=Yêu cầu không hợp lệ
error.validation.detail=Hãy sửa các trường được chỉ ra.
error.field.required=Trường bắt buộc.
error.field.format=Định dạng trường không hợp lệ.
error.field.length=Độ dài trường không hợp lệ.
error.field.invalid=Giá trị trường không hợp lệ.
~~~

REST APIs typically use `AcceptHeaderLocaleResolver` instead of sessions/cookies:

~~~java
import java.util.List;
import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.LocaleResolver;
import org.springframework.web.servlet.i18n.AcceptHeaderLocaleResolver;

@Configuration
class ApiLocaleConfiguration {
    @Bean
    LocaleResolver localeResolver() {
        var resolver = new AcceptHeaderLocaleResolver();
        resolver.setSupportedLocales(List.of(
            Locale.forLanguageTag("vi-VN"),
            Locale.forLanguageTag("vi"),
            Locale.ENGLISH));
        resolver.setDefaultLocale(Locale.forLanguageTag("vi-VN"));
        return resolver;
    }
}
~~~

In advice, `messages.getMessage(key, null, locale)` looks up by locale. When a key is missing, it can throw `NoSuchMessageException`; **check catalog/placeholders in CI** and add a safe runtime fallback so raw keys or stack traces never leak. `MessageFormat` placeholders like `{0}` require attention to quoting and locale, and must never receive dangerous inputs.

`AcceptHeaderLocaleResolver` does not allow changing locale via `setLocale`; avoid pairing it with a query-parameter `LocaleChangeInterceptor` unless switching resolver strategies.

## 7. Domain Exceptions Must Not Embed Translations

~~~java
import java.net.URI;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateCustomerRequest(
    @NotBlank @Email String email,
    @NotBlank String displayName) {}
record CustomerView(UUID id, String displayName) {}

class CustomerAlreadyExistsException extends RuntimeException {}

interface CustomerService {
    CustomerView createForCaller(
        Authentication caller, CreateCustomerRequest request);
}

@RestController
@RequestMapping("/api/customers")
class CustomerController {
    private final CustomerService service;
    CustomerController(CustomerService service) { this.service = service; }

    @PostMapping
    ResponseEntity<CustomerView> create(
        Authentication principal,
        @Valid @RequestBody CreateCustomerRequest request) {
        CustomerView customer = service.createForCaller(principal, request);
        return ResponseEntity.created(
            URI.create("/api/customers/" + customer.id())).body(customer);
    }
}
~~~

**Service** checks business rules scoped to the tenant from the authenticated principal and throws **stable domain exceptions**; **advice** determines HTTP status, code, and translation. Domain/service layers should not depend on `Locale` or construct human-readable messages. This is a skeleton without DB/security config and is not runnable code.

## 8. `@RestControllerAdvice`: Mapping Domain Errors and Bean Validation

The example below illustrates Spring 6 / Spring Boot 3. `ProblemDetail` supports RFC 9457, while `code`/`violations` are **application extensions**.

~~~java
import java.net.URI;
import java.util.List;
import java.util.Locale;
import org.springframework.context.MessageSource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record Violation(String field, String code, String message) {}

@RestControllerAdvice
class ApiProblemAdvice {
    private static final String BASE =
        "https://api.example.test/problems/";
    private final MessageSource messages;

    ApiProblemAdvice(MessageSource messages) {
        this.messages = messages;
    }

    @ExceptionHandler(CustomerAlreadyExistsException.class)
    ResponseEntity<ProblemDetail> customerExists(
            CustomerAlreadyExistsException ex, Locale locale) {
        return problem(HttpStatus.CONFLICT,
            "customer-already-exists", "CUSTOMER_ALREADY_EXISTS",
            "error.customer.exists.title",
            "error.customer.exists.detail", locale);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> requestInvalid(
            MethodArgumentNotValidException ex, Locale locale) {
        ResponseEntity<ProblemDetail> response = problem(
            HttpStatus.BAD_REQUEST,
            "request-validation-failed", "REQUEST_VALIDATION_FAILED",
            "error.validation.title", "error.validation.detail", locale);

        List<Violation> violations = ex.getBindingResult()
            .getFieldErrors().stream()
            .map(error -> violation(error, locale))
            .toList();
        response.getBody().setProperty("violations", violations);
        return response;
    }

    private Violation violation(FieldError error, Locale locale) {
        // Spring validation codes may follow the order:
        // NotBlank.createCustomerRequest.displayName, ... , NotBlank
        String[] codes = error.getCodes();
        String rule = (codes == null || codes.length == 0)
            ? "Invalid" : codes[codes.length - 1];
        String code = switch (rule) {
            case "NotBlank", "NotNull", "NotEmpty" -> "FIELD_REQUIRED";
            case "Email", "Pattern" -> "FIELD_FORMAT_INVALID";
            case "Size" -> "FIELD_LENGTH_INVALID";
            default -> "FIELD_INVALID";
        };
        String messageKey = switch (code) {
            case "FIELD_REQUIRED" -> "error.field.required";
            case "FIELD_FORMAT_INVALID" -> "error.field.format";
            case "FIELD_LENGTH_INVALID" -> "error.field.length";
            default -> "error.field.invalid";
        };

        // Use only public field names from the request DTO.
        String field = switch (error.getField()) {
            case "email", "displayName" -> error.getField();
            default -> "request";
        };
        return new Violation(field, code,
            messages.getMessage(messageKey, null, locale));
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus httpStatus, String typeSuffix, String code,
            String titleKey, String detailKey, Locale locale) {
        ProblemDetail body = ProblemDetail.forStatus(httpStatus);
        body.setType(URI.create(BASE + typeSuffix));
        body.setTitle(messages.getMessage(titleKey, null, locale));
        body.setDetail(messages.getMessage(detailKey, null, locale));
        body.setProperty("code", code);
        return ResponseEntity.status(httpStatus)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .header(HttpHeaders.CONTENT_LANGUAGE, locale.toLanguageTag())
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

### What This Code Guarantees and What It Does Not

- **`CUSTOMER_ALREADY_EXISTS`** is always paired with HTTP 409 and a fixed type, even when `title/detail` change by locale.
- With `@Valid @RequestBody`, Bean Validation failures normally produce **`MethodArgumentNotValidException`**; `violations` uses **stable field/code values** and translated messages.
- **Never returns `rejectedValue`**, raw exception messages, or internal property paths. `FieldError.getCodes()` contains multiple specificity levels; the example reads the last element per Spring convention and **falls back** to `FIELD_INVALID` for unmapped custom constraints.
- Only handles **two illustrative exception types**. JSON parse errors, query/path type conversions, method parameter validation, 404, 405, and security errors follow **separate paths**; never assume they all pass through these methods.
- Lacks a shared logger, trace ID, missing-key catalog fallback, and translation tests. Production code needs correlation-ID logging, error mapping at every boundary, and safe exception handling.

Example validation JSON with empty `displayName`:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Content-Language: vi-VN

{
  "type": "https://api.example.test/problems/request-validation-failed",
  "title": "Yêu cầu không hợp lệ",
  "status": 400,
  "detail": "Hãy sửa các trường được chỉ ra.",
  "code": "REQUEST_VALIDATION_FAILED",
  "violations": [
    {"field":"displayName","code":"FIELD_REQUIRED","message":"Trường bắt buộc."}
  ]
}
~~~

**Bean Validation note:** `@NotBlank`, `@Email`, and `@Size` check different things; DTO constraints must match the contract. In Spring Framework 6.1+, method parameter validation can produce `HandlerMethodValidationException`, and wrong-type `@RequestParam` can produce `MethodArgumentTypeMismatchException`. For API-wide consistency, build dedicated mappings/handlers for these exceptions rather than handling `MethodArgumentNotValidException` alone.

## 9. Spring Data Errors: Classify Before Translating

Example database enforcing unique email **within a tenant**:

~~~sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_customer_tenant_email
        UNIQUE (tenant_id, normalized_email)
);
~~~

Two concurrent requests can both read “does not exist yet,” yet one `INSERT` violates the constraint. Spring Data/JPA may report `DataIntegrityViolationException`; **never map every instance of this exception to `CUSTOMER_ALREADY_EXISTS`** because it also covers foreign-key, CHECK, and not-null violations.

**Workflow:** identify the exact `uq_customer_tenant_email` via a DB-appropriate mechanism → throw domain `CustomerAlreadyExistsException` → advice returns **409 + stable code + localized text**. If the cause cannot be proven, return a **safe** server error with a correlation ID without exposing SQL, table names, or rejected values. Constraint failures can occur at **flush/commit**, so place exception translation at the right transaction boundary rather than wrapping only `repository.save`.

## 10. Security: 401/403 Errors Can Occur Before MVC Advice

Spring Security normally handles missing credentials and denied access **in the filter chain** before reaching controllers. Standardize localized schemas via `AuthenticationEntryPoint` and `AccessDeniedHandler`, not `@RestControllerAdvice` alone:

~~~java
// Partial HttpSecurity configuration snippet, not a full SecurityFilterChain.
http.exceptionHandling(errors -> errors
    .authenticationEntryPoint((request, response, ex) ->
        securityProblemWriter.write(request, response,
            401, "AUTHENTICATION_REQUIRED"))
    .accessDeniedHandler((request, response, ex) ->
        securityProblemWriter.write(request, response,
            403, "ACCESS_DENIED")));
~~~

`securityProblemWriter` is an application component using the same registry, `MessageSource`, **supported-locale resolver**, Problem Details, `Content-Language`, and safe serializer. **Bearer 401 responses must keep the `WWW-Authenticate` challenge matching the auth mechanism**; never replace OAuth2 Resource Server's entry point and drop that critical header.

- **Account enumeration:** public registration endpoints should not leak detailed “email already exists” errors; the customer-management example assumes callers are authorized within a tenant.
- **BOLA:** 403/404 errors must never accidentally reveal another tenant's resource through translations.
- **No echoing:** avoid passwords, tokens, SQL, stack traces, `rejectedValue`, and PII in `detail`/`violations`.
- **Client rendering:** treat title/detail as plain text and escape when rendering in UI; never inject as raw HTML.
- **Locale and codes do not grant authorization:** the backend still authenticates and authorizes every request.

## 11. OpenAPI 3.1: Publishing Codes and Localization

~~~yaml
openapi: 3.1.0
info: {title: Customers API, version: 1.0.0}
paths:
  /api/customers:
    post:
      security:
        - BearerAuth: []
      parameters:
        - name: Accept-Language
          in: header
          description: Supports vi-VN, vi, en; fallback vi-VN
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [email, displayName]
              properties:
                email: {type: string, format: email}
                displayName: {type: string, minLength: 1}
      responses:
        '201': {description: Customer created}
        '400':
          description: Invalid validation
          headers:
            Content-Language:
              schema: {type: string}
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/ApiProblem'}
        '401':
          description: Missing valid credentials
          headers:
            WWW-Authenticate:
              schema: {type: string}
        '403': {description: Forbidden}
        '409':
          description: Customer already exists
          headers:
            Content-Language:
              schema: {type: string}
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/ApiProblem'}
components:
  securitySchemes:
    BearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        code: {type: string, description: Untranslated machine code}
        violations:
          type: array
          items: {$ref: '#/components/schemas/Violation'}
    Violation:
      type: object
      required: [field, code, message]
      properties:
        field: {type: string}
        code: {type: string}
        message: {type: string}
~~~

**`code` and `violations` are custom extensions** not guaranteed by RFC 9457; `required` here also reflects a stricter API profile than the general spec. In production, add Problem schemas for 401/403/404/422/429/500, `Retry-After` on 429, `Vary: Accept-Language` when caching by locale, and a **code/type/client-action registry table**. OpenAPI only documents behavior; it does not enforce security or translate text.

## 12. Testing Locales and the Error Contract

### MockMvc: Text Changes While Machine Codes Stay Constant

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiErrorI18nTest {
    @Autowired MockMvc mvc;
    private static final String INVALID_BODY =
        "{\"email\":\"valid@example.test\",\"displayName\":\"\"}";

    @Test @WithMockUser
    void viValidation() throws Exception {
        mvc.perform(post("/api/customers")
                .header(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN")
                .contentType(MediaType.APPLICATION_JSON)
                .content(INVALID_BODY))
            .andExpect(status().isBadRequest())
            .andExpect(header().string(HttpHeaders.CONTENT_LANGUAGE, "vi-VN"))
            .andExpect(jsonPath("$.code").value("REQUEST_VALIDATION_FAILED"))
            .andExpect(jsonPath("$.violations[0].code").value("FIELD_REQUIRED"))
            .andExpect(jsonPath("$.violations[0].message")
                .value("Trường bắt buộc."));
    }

    @Test @WithMockUser
    void enValidationKeepsCode() throws Exception {
        mvc.perform(post("/api/customers")
                .header(HttpHeaders.ACCEPT_LANGUAGE, "en")
                .contentType(MediaType.APPLICATION_JSON)
                .content(INVALID_BODY))
            .andExpect(status().isBadRequest())
            .andExpect(header().string(HttpHeaders.CONTENT_LANGUAGE, "en"))
            .andExpect(jsonPath("$.code").value("REQUEST_VALIDATION_FAILED"))
            .andExpect(jsonPath("$.violations[0].code").value("FIELD_REQUIRED"))
            .andExpect(jsonPath("$.violations[0].message")
                .value("This field is required."));
    }
}
~~~

This is a **skeleton** requiring the controller/advice, bundles, authorized principal, and `spring-security-test`; do not assume it was run as-is. `@NotBlank` rejects before calling the service, whereas business 409 requires a service fixture or real DB.

| Additional Tests Needed | Invariant |
|---|---|
| Missing header / `fr-FR` | Falls back to `vi-VN`, no missing-bundle error |
| q-values | Selects supported locale per policy |
| `@Email/@Size`, malformed JSON, query type mismatch | Stable codes, Problem Details, no input leaked |
| Duplicate insert under concurrency | DB unique index protects; mapped 409 per business rule |
| Bearer 401, cross-tenant 403/404 | Accurate challenge; no PII/resources leaked |
| 429, 500 | Retry-After/HTTP semantics; safe 500 details |
| Missing catalog key / broken placeholder | CI fails or safe fallback triggers |
| OpenAPI/schema/client SDK | `status/type/code` match runtime |

**Prioritize asserting status/type/code**, spot-checking translations and `Content-Language`, and avoid turning minor punctuation edits into breaking changes. Test **catalog completeness** and placeholders in a dedicated unit test. MockMvc does not replace database-concurrency or security integration tests.

## 13. Governing Errors and Observing with Stable Codes

- **Editing Vietnamese/English wording** or adding a locale must never change `status/type/code`.
- **Never reuse an old code for a new meaning.** Splitting one error into multiple codes requires a compatibility plan, SDK tests, and a changelog.
- Changing an HTTP status, Problem schema, `violations` extension, or public type URI is a **contract change**, not a translation tweak.
- Catalogs need owners/reviews, key and placeholder checks; problem-type documentation URIs should remain stable.
- Record metrics by **code + HTTP status + route template** and correlation/trace IDs with proper access controls; **never use localized detail, tokens, emails, or rejected values as labels**.

When investigating incidents, internal logs keep controlled stack/constraint context while client responses contain only safe text and an allowed trace ID. No Spring feature governs public error code lifecycles automatically—your organization must maintain that registry.

## 14. Practice Exercise: Same Error, Three Languages

API **`POST /api/members`** accepts `email`, `displayName`, and `inviteCode`, callable only by tenant admins. Client A selects `vi-VN`, B selects `en`, and C selects `ja-JP` (unsupported). Email must be unique per tenant; invalid `inviteCode` is rejected before writing to the DB.

**Tasks:** (1) choose status/type/code/text for duplicate email on A/B; (2) handle C; (3) describe validation for empty `displayName`; (4) explain why raw DB exceptions must not be translated directly; (5) handle 401; (6) propose six tests including concurrency/security.

### Suggested Answers

1. Both A/B receive **409 + `type=.../member-already-exists` + `MEMBER_ALREADY_EXISTS`**; only title/detail change language. Public sign-up endpoints must prevent account enumeration.
2. C falls back to **`vi-VN`** with response header `Content-Language: vi-VN`.
3. **400 `REQUEST_VALIDATION_FAILED`**, `violations: [{field:"displayName",code:"FIELD_REQUIRED",message:"Trường bắt buộc."}]`. Invalid invite code can use 400/422 with `INVITE_CODE_INVALID` per contract without disclosing other tenants' details.
4. DB errors can contain SQL/PII and vary across DBs/versions; identify the exact constraint first and map to a domain code.
5. 401 can originate in Spring Security Filters; requires an entry point and standard **`WWW-Authenticate`**.
6. Test vi/en/fallback, catalog completeness, validation, unique constraint under two concurrent requests, 401 challenge, cross-tenant 403/404, zero PII leaks, and OpenAPI schema.

## 15. Production Checklist

- [ ] HTTP status, `type`, `code`, field names, and machine enums are **never translated**; title/detail/field messages have clear locales.
- [ ] `Accept-Language` has a supported list/fallback; responses emit `Content-Language`; caching/privacy align with policy.
- [ ] `MessageSource` bundles use UTF-8, keys/placeholders are verified; never return raw keys on missing translations.
- [ ] Domain + Spring Data constraints are **classified accurately before translating**; never map all DB exceptions to conflict.
- [ ] `@Valid`/request body, type conversion, method validation, and business exceptions share consistent mappings.
- [ ] Security 401/403 from the filter chain follow the error contract, **401 preserves auth challenges**, no resources/tenants leaked.
- [ ] RFC 9457 and `code/violations` extensions are in OpenAPI; SDKs branch on codes rather than parsing prose.
- [ ] MockMvc and integration tests cover locales, concurrency, fallback, auth, 429/500, schemas, and sensitive data.
- [ ] Dashboards group by error code/status without prose or PII in metric labels; codes have owners and compatibility plans.

**Conclusion:** multilingual REST APIs require **a stable machine error-code layer** and **a localizable human message layer**. `MessageSource`, `LocaleResolver`, `ProblemDetail`, and `@RestControllerAdvice` in Spring support implementation; correctness relies on **domain classification, DB constraints, security, and contract tests**.

### Foundational References

- **RFC 9457, RFC 9110:** Problem Details, HTTP statuses, language negotiation, and authentication challenges.
- **Spring Framework/Boot:** `MessageSource`, `AcceptHeaderLocaleResolver`, Bean Validation, `ProblemDetail`, MVC Advice.
- **Spring Data, Spring Security, Jakarta Validation:** constraint translation, authentication, and validation.
- **OpenAPI 3.1:** `application/problem+json` schemas and security schemes.
