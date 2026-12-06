# Internationalizing Messages Without Changing Error Identity

An e-commerce app serves Vietnamese and English users. When inventory is insufficient, the API returns the Vietnamese message **“Số lượng sản phẩm không đủ”** or the English **“Insufficient stock”** depending on the requested language. If a mobile app recognizes errors by matching the message text verbatim, simply having a user switch languages can break the cart-adjustment button. Even editing a translation can accidentally break the error-handling flow.

The solution is **separating stable machine-readable error identity** from **locale-varying human-facing messages**. In a REST API, HTTP status codes, problem types, application error codes, and structured data fields must keep identical semantics; titles, descriptions, and guidance are localized as needed.

This lesson belongs to the **API Errors** chapter of the **INTEGRATION_API_REST** module. Learners practice designing error contracts with HTTP and **Problem Details (RFC 9457)** using **Accept-Language**, **Content-Language**, translation catalogs, Java/Spring, and OpenAPI—while checking impacts on caching, security, logging, retries, and client compatibility.

## 1. Learning Objectives

After this lesson, you can:

1. Clearly distinguish **error identity**, **HTTP status**, **structured content**, and **user-facing messages**.
2. Explain why a business error must keep the same **problem type** and **application error code** across all locales.
3. Design language content negotiation with **Accept-Language**, declare response language with **Content-Language**, and handle fallbacks consistently.
4. Produce **application/problem+json** responses containing standard fields and machine-processable extensions.
5. Implement message catalogs, locale resolvers, and exception handlers in **Spring Boot 3 / Spring Framework 6**.
6. Internationalize validation errors, cross-microservice error flows, and client tests without depending on translated prose.

## 2. What Is “Error Identity”?

An error can be described across several layers:

| Layer | Example | Changes with language? | Who uses it? |
|---|---|---|---|
| **HTTP status** | 409 Conflict | **No** | HTTP clients, retry policies, observability |
| **Problem type URI** | https://api.example.test/problems/stock-conflict | **No** | Clients classifying problem types per RFC 9457 |
| **Application error code** | STOCK_CONFLICT | **No** | Web/mobile SDKs, business rules, support |
| **Structured data fields** | availableQuantity: 2 | Field names and semantics **no**; display formatting may differ | UI, workflows, automation |
| **Problem title** | Không đủ hàng / Insufficient stock | **Yes** | User interfaces, support |
| **Problem detail** | Chỉ còn 2 sản phẩm / Only 2 items remain | **Yes** | End users and incident handlers |
| **HTTP reason phrase** | Conflict | Do not use as app identity | Tools/debugging; not a business contract classifier |
| **Trace/request ID** | 01HZX... | **No** | Correlating logs, traces, and support tickets |

**Principle:** clients branch on stable data like **status + type + code**, and only then render text. Vietnamese or English descriptions must never dictate what the client does.

For example, the same **stock conflict** scenario can trigger “reduce quantity or pick another store”. The client should rely on **STOCK_CONFLICT**, structured counts, and allowed permissions—never searching for “hàng” or “stock” inside prose strings.

### 2.1. Three concepts commonly conflated into one

- **HTTP status:** conveys the broad protocol outcome—for example, **400** invalid request, **404** resource not found, **409** current-state conflict, **422** syntactically valid content unprocessable under semantic conditions, **429** rate limited, **503** temporarily unavailable.
- **Application error identity:** distinguishes situations that may share an HTTP status, such as **ORDER_VERSION_CONFLICT** and **STOCK_CONFLICT**, both of which may be designed to use 409.
- **Message:** an explanation of the error for a particular user in clear prose. Wording can be refined for friendliness or cultural fit while the machine contract stays unchanged.

There is no need to invent a new HTTP status for each business error; nor should you lump everything into HTTP 200 and force clients to inspect a message field to tell whether an error occurred.

### 2.2. Stable identity does not mean keeping a code forever in every circumstance

An error code is a **public contract** once clients depend on it. If business semantics shift so much that the old code no longer holds true, add a new code, update docs, and provide a compatibility plan. **Never reuse the same code for a different error** merely because the old name seems handy. Rewording a translation is **not** a reason to mint a new code.

## 3. RFC 9457: Problem Details and What May Be Translated

**RFC 9457 — Problem Details for HTTP APIs** standardizes an error payload format, typically served as **application/problem+json**. Common standard members:

| Member | Meaning | i18n rule |
|---|---|---|
| **type** | URI identifying the **problem type** | Keep one stable URI across locales |
| **title** | Short, readable description of the problem type | Translatable; per the RFC should stay stable across occurrences of the same type, **except for localization** |
| **status** | Numeric HTTP status matching the response status | Do not translate; keep synchronized with actual status |
| **detail** | Readable description of the specific occurrence | Translatable and may interpolate publicly permitted data |
| **instance** | URI identifying a specific occurrence or related location | URI/identifier stays invariant across wording edits; avoid leaks |

Fields like **code**, **traceId**, **violations**, and **currentVersion** are **extension members**, which must be clearly specified in the API's own contract. A response does not have to contain every standard member; do not assume all fields above are mandated by the RFC.

### 3.1. Same error, two language representations

Client requests Vietnamese:

~~~http
POST /v1/reservations HTTP/1.1
Host: api.example.test
Accept: application/problem+json, application/json
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
Content-Type: application/json

{"productId":"p-42","quantity":3}
~~~

Suppose the product hits a reservation stock conflict; the response can be:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store
Vary: Accept-Language

{
  "type": "https://api.example.test/problems/stock-conflict",
  "title": "Không đủ hàng",
  "status": 409,
  "detail": "Số lượng còn lại không đáp ứng yêu cầu.",
  "code": "STOCK_CONFLICT",
  "availableQuantity": 2,
  "traceId": "trace-7c91"
}
~~~

Same error for a user choosing English:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store
Vary: Accept-Language

{
  "type": "https://api.example.test/problems/stock-conflict",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "The remaining quantity cannot fulfill this request.",
  "code": "STOCK_CONFLICT",
  "availableQuantity": 2,
  "traceId": "trace-7c91"
}
~~~

**What stays unchanged:** 409, error type URI, code, JSON key names, quantity 2, and business semantics. **What changes:** title, detail, Content-Language. The two responses illustrate the **same error condition**; they do not imply that in production the exact same trace ID would ever be reused across separate requests.

### 3.2. Why not translate the problem type URI?

URIs like:

~~~text
https://api.example.test/problems/stock-conflict
https://api.example.test/vi/loi/khong-du-hang
https://api.example.test/en/errors/insufficient-stock
~~~

if used as **type**, would look like **three distinct identities** to clients. Use one canonical type URI, such as the first one. **The documentation page at that URI** can serve Vietnamese or English via content negotiation, or link to localized docs. Changing the language of the explanatory page must never alter the **type** value in the API contract.

Never let **title** text become a machine key: editing “Không đủ số lượng hàng” instead of “Không đủ hàng” must not affect application correctness.

## 4. Selecting Message Language with HTTP

### 4.1. Accept-Language is a language preference, not error identity

A client can send:

~~~http
Accept-Language: vi-VN,vi;q=0.9,en-US;q=0.7,en;q=0.5
~~~

This is a preference list with **quality values (q)**; higher q values normally take priority. Languages use **BCP 47** tags such as **vi**, **vi-VN**, **en**, **en-US**. The server should have a clear matching/fallback policy; never guess language from IP addresses and treat that as a hard contract.

A hypothetical API policy:

1. The catalog supports Vietnamese (**vi**) and English (**en**).
2. If the client asks for **vi-VN**, pick **vi** translations; if **en-US** or **en-GB**, pick **en** when appropriate.
3. If the header is absent or nothing matches, return the published default language, such as **vi**.
4. If a specific translation key is missing, use a controlled fallback; record missing translations in internal logs/metrics, never returning raw translation keys to callers.
5. Send **Content-Language** reflecting the language actually used, even when it differs from the caller's initial preference.

This is an **application policy**, not a single algorithm mandated by the RFC. Locale scopes, ties across equal q values, wildcard handling, and regional fallbacks must be agreed upon and tested.

### 4.2. Distinguishing Accept, Accept-Language, and Content-Language

| HTTP field | What do client/server use it for? | Example |
|---|---|---|
| **Accept** | Client states desired media types | application/problem+json |
| **Accept-Language** | Client states preferred representation languages | vi-VN,vi;q=0.9 |
| **Content-Type** | Server indicates response data type | application/problem+json |
| **Content-Language** | Server indicates target audience language of the returned content | vi |
| **Vary** | Tells caches which request headers affect representation selection | Accept-Language |

**Accept-Language does not replace Accept.** A client wanting English that only accepts XML still requires **media type negotiation** or an appropriate error if the requested format is unavailable. Never turn JSON into HTML just because the title was translated.

### 4.3. Vary and protecting private data

If a response is cacheable and content varies by Accept-Language, **Vary: Accept-Language** prevents caches from accidentally serving a Vietnamese response to an English requester. However, Vary **is not a privacy protection mechanism**.

For errors tied to accounts, order inventory, or access rights, the simplest and safest policy is usually **Cache-Control: no-store**. If an API genuinely caches publicly translated responses, design cache keys and Vary properly across **CDNs/gateways/application caches**, including checking custom caches that may not follow standard HTTP mechanics.

### 4.4. Do not abuse language headers and parameters

Client-supplied **Accept-Language** headers can be overly long, malformed, or list dozens of tags. The server must bound input and pick only from a supported allowlist; never concatenate raw header strings into translation file paths or unbounded metric labels.

If a product has both an **account language** and a **device language**, define an explicit precedence—for instance, app settings follow the account language while clients send matching Accept-Language. Avoid conflicting implicit precedence rules that give web and mobile users inconsistent messages.

## 5. Designing Error Code Sets and Translation Catalogs

### 5.1. Stable error code set

Example contract table:

| Stable code | Stable type | HTTP | Business meaning |
|---|---|---:|---|
| **STOCK_CONFLICT** | /problems/stock-conflict | 409 | Available quantity cannot satisfy the request |
| **ORDER_VERSION_CONFLICT** | /problems/order-version-conflict | 409 | Order state changed while the user was updating |
| **ORDER_NOT_FOUND** | /problems/order-not-found | 404 | Order not found within accessible scope |
| **VALIDATION_FAILED** | /problems/validation-failed | 400 | Request data violates input constraints |
| **RATE_LIMITED** | /problems/rate-limited | 429 | Defined request quota exceeded |
| **SERVICE_TEMPORARILY_UNAVAILABLE** | /problems/temporarily-unavailable | 503 | Service temporarily unable to serve |

In practice, choose status codes based on **exact semantics**: an “out of stock” failure may be 409 when conflicting with the orderable resource's state, or another code if the domain/contract defines different conditions. This table illustrates one consistent design to learn from, not a rule that all stockouts must be 409.

With **ORDER_NOT_FOUND**, consider security: avoid letting callers distinguish “someone else's order” from “nonexistent order” if policy requires hiding resource existence.

### 5.2. Message catalog decoupled from code

Store translations under organized keys rather than hardcoding Vietnamese strings in error enums:

~~~properties
# i18n/api-errors_vi.properties
errors.stock.title=Không đủ hàng
errors.stock.detail=Số lượng còn lại không đáp ứng yêu cầu.
errors.orderVersion.title=Đơn hàng đã thay đổi
errors.orderVersion.detail=Vui lòng tải lại đơn hàng và thử lại.
errors.notFound.title=Không tìm thấy đơn hàng
errors.notFound.detail=Không tìm thấy đơn hàng trong phạm vi được phép truy cập.
errors.validation.title=Dữ liệu yêu cầu không hợp lệ
errors.validation.detail=Vui lòng kiểm tra các trường được đánh dấu.
errors.unavailable.title=Dịch vụ tạm thời không khả dụng
errors.unavailable.detail=Vui lòng thử lại sau.
validation.NotBlank=Trường này không được để trống.
validation.Size=Độ dài của trường không hợp lệ.
validation.default=Giá trị không hợp lệ.
~~~

~~~properties
# i18n/api-errors_en.properties
errors.stock.title=Insufficient stock
errors.stock.detail=The remaining quantity cannot fulfill this request.
errors.orderVersion.title=The order has changed
errors.orderVersion.detail=Reload the order and try again.
errors.notFound.title=Order not found
errors.notFound.detail=The order was not found within your access scope.
errors.validation.title=Invalid request data
errors.validation.detail=Review the highlighted fields.
errors.unavailable.title=Service temporarily unavailable
errors.unavailable.detail=Please try again later.
validation.NotBlank=This field must not be blank.
validation.Size=This field has an invalid length.
validation.default=Invalid value.
~~~

These are Spring **UTF-8 .properties** examples. In Java/Spring, configure the message source appropriately and verify encoding during build/deploy. Never change **STOCK_CONFLICT** when editing Vietnamese prose; internal translation keys can be renamed during catalog refactoring as long as the **public contract** stays intact.

### 5.3. Interpolating parameters without corrupting data

Messages can take parameters using the **same message key** across locale files:

~~~properties
# In vi catalog
errors.stock.quantity=Chỉ còn {0} sản phẩm.

# In en catalog
errors.stock.quantity=Only {0} items remain.
~~~

**availableQuantity** should still appear as a separate **numeric JSON field** so clients can render it themselves when needed. When messages include numbers, dates, currencies, or complex plural rules, use proper locale-aware formatting rather than manual string concatenation. Java's **MessageFormat** has specific single-quote escaping rules; test long messages and plural rules across every locale.

Never interpolate exception messages, SQL, tokens, other people's emails, or unvalidated data into public templates. i18n messages are **user-facing UI**, not technical logs.

## 6. Keeping the Same Error Across the API Lifecycle

### 6.1. Do not mint a new code when wording changes

Suppose v1 displays **“The order was updated”** and later changes to **“Order just changed. Please reload to continue.”** Both messages represent **ORDER_VERSION_CONFLICT** with **409** and the same type URI. SDKs do not need a version bump just because copy changed.

### 6.2. Do not reuse a code to mask new business behavior

If the system changes from “out of stock” to “buyer age verification required”, client behavior must change. Do not reuse **STOCK_CONFLICT** with new wording just to save an enum entry. Add a separate code/type and pick the right status; preserve old handling for clients still on the legacy contract if needed.

### 6.3. One error type has many occurrences

Different occurrences may vary in **instance**, **traceId**, or numeric quantities, yet still share **type** and **code**. This is the key RFC 9457 distinction between **problem type** and **problem occurrence**.

### 6.4. Do not turn translations into routing rules

Clients should react like this:

~~~text
if problem.code == "ORDER_VERSION_CONFLICT":
    reloadOrder()
    showLocalizedConflictGuidance()
else if problem.code == "STOCK_CONFLICT":
    refreshStock()
    offerQuantityAdjustment()
else:
    showGenericError()
~~~

Never match strings like **“Không đủ hàng”**, **“Insufficient stock”**, or search keywords in detail. If a client sees an unrecognized new code, it must still safely display a generic error based on HTTP status and server-provided human text.

## 7. Spring Boot 3 Implementation: Resolving Locale and Translations

This example uses **Spring MVC**, **Spring Framework 6**, **ProblemDetail**, and **MessageSource**. Illustrative classes share a package; persistence, security, retries, and observability are simplified to focus on i18n of the error contract.

### 7.1. Declaring locale resolver and message source

~~~java
import java.util.List;
import java.util.Locale;
import org.springframework.context.MessageSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.support.ReloadableResourceBundleMessageSource;
import org.springframework.web.servlet.LocaleResolver;
import org.springframework.web.servlet.i18n.AcceptHeaderLocaleResolver;

@Configuration
class ApiLocaleConfig {
    @Bean
    LocaleResolver localeResolver() {
        AcceptHeaderLocaleResolver resolver =
                new AcceptHeaderLocaleResolver();

        resolver.setSupportedLocales(List.of(
                Locale.forLanguageTag("vi"),
                Locale.ENGLISH
        ));
        resolver.setDefaultLocale(Locale.forLanguageTag("vi"));
        return resolver;
    }

    @Bean
    MessageSource messageSource() {
        ReloadableResourceBundleMessageSource source =
                new ReloadableResourceBundleMessageSource();
        source.setBasename("classpath:i18n/api-errors");
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);
        return source;
    }
}
~~~

Place **api-errors_vi.properties** and **api-errors_en.properties** from section 5 under **src/main/resources/i18n/**. You may add **api-errors.properties** as a default fallback. When registering a bean named **messageSource**, keep in mind Spring Boot has its own MessageSource auto-configuration; projects should pick one unified catalog management strategy to avoid conflicting message sources.

**AcceptHeaderLocaleResolver** relies on Accept-Language and the supported locale list. Here **vi** is the default language and **en** is supported, while regional variants should be tested to verify fallback under your Spring version and policy. This resolver is not meant for mutating request locales via server-side setLocale; clients send Accept-Language or the system implements another explicit locale selection policy.

If using account language preferences, never let one request mutate a global system locale. The chosen response language must be **request-scoped**, never a shared mutable singleton across concurrent users.

### 7.2. Error enum holding type, status, and message key

~~~java
import org.springframework.http.HttpStatus;

enum PublicApiError {
    STOCK_CONFLICT(
        HttpStatus.CONFLICT,
        "stock-conflict",
        "errors.stock"
    ),
    ORDER_VERSION_CONFLICT(
        HttpStatus.CONFLICT,
        "order-version-conflict",
        "errors.orderVersion"
    ),
    ORDER_NOT_FOUND(
        HttpStatus.NOT_FOUND,
        "order-not-found",
        "errors.notFound"
    ),
    VALIDATION_FAILED(
        HttpStatus.BAD_REQUEST,
        "validation-failed",
        "errors.validation"
    ),
    SERVICE_TEMPORARILY_UNAVAILABLE(
        HttpStatus.SERVICE_UNAVAILABLE,
        "temporarily-unavailable",
        "errors.unavailable"
    );

    final HttpStatus status;
    final String slug;
    final String messagePrefix;

    PublicApiError(
            HttpStatus status,
            String slug,
            String messagePrefix) {
        this.status = status;
        this.slug = slug;
        this.messagePrefix = messagePrefix;
    }
}

class ApiException extends RuntimeException {
    private final PublicApiError error;

    ApiException(PublicApiError error) {
        super(error.name());
        this.error = error;
    }

    PublicApiError error() {
        return error;
    }
}
~~~

Enum values **STOCK_CONFLICT** and **ORDER_VERSION_CONFLICT**, status, and type URI slug belong to the **public contract**. Conversely, **messagePrefix** is an internal translation lookup key that can change without affecting error identity.

For example, a reservation service can throw:

~~~java
if (availableQuantity < requestedQuantity) {
    throw new ApiException(PublicApiError.STOCK_CONFLICT);
}
~~~

Business logic determines whether stock is genuinely insufficient. An unexpected runtime failure **must never be arbitrarily mapped to STOCK_CONFLICT** just to show a nicer message; misclassification causes clients to take wrong business actions.

### 7.3. RestControllerAdvice producing translated Problem Details

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import java.util.Locale;
import org.springframework.context.MessageSource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {
    private final MessageSource messages;

    ApiErrorHandler(MessageSource messages) {
        this.messages = messages;
    }

    @ExceptionHandler(ApiException.class)
    ResponseEntity<ProblemDetail> onApiException(
            ApiException exception,
            HttpServletRequest request,
            Locale locale) {

        PublicApiError error = exception.error();
        ProblemDetail problem = createProblem(error, locale);

        // Only place the path in instance when permitted by security policy.
        problem.setInstance(URI.create(request.getRequestURI()));

        Object traceId = request.getAttribute("trustedTraceId");
        if (traceId instanceof String id && !id.isBlank()) {
            problem.setProperty("traceId", id);
        }

        return response(problem, error, locale);
    }

    ProblemDetail createProblem(PublicApiError error, Locale locale) {
        String title = messages.getMessage(
                error.messagePrefix + ".title",
                null,
                "Request could not be completed",
                locale
        );
        String detail = messages.getMessage(
                error.messagePrefix + ".detail",
                null,
                "The request could not be completed.",
                locale
        );

        ProblemDetail problem =
                ProblemDetail.forStatusAndDetail(error.status, detail);
        problem.setType(URI.create(
                "https://api.example.test/problems/" + error.slug
        ));
        problem.setTitle(title);
        problem.setProperty("code", error.name());
        return problem;
    }

    ResponseEntity<ProblemDetail> response(
            ProblemDetail problem,
            PublicApiError error,
            Locale locale) {

        return ResponseEntity.status(error.status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .header(
                        HttpHeaders.CONTENT_LANGUAGE,
                        locale.toLanguageTag()
                )
                .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }
}
~~~

This handler keeps **status/type/code** in one central place and fetches only **title/detail** from MessageSource. **trustedTraceId** is an illustrative attribute placed on the request by a trusted tracing filter/middleware; if absent, the field can be omitted. Never treat a client-sent trace ID string as verified.

In a real application, clarify:

- **Chosen locale:** reflects the translation actually used, even when falling back due to missing files.
- **Missing translations:** never let clients see raw keys like **errors.stock.title**; emit internal logs/metrics and fall back to approved safe prose.
- **Instance URI safety:** request paths may hold sensitive IDs; consider normalizing or omitting the field per policy.
- **Accurate status:** do not let another exception handler wrap the response and alter the HTTP status while keeping the old body status.
- **Error origin:** gateways/WAFs can emit 4xx/5xx before reaching Spring, requiring edge standardization or separate error contracts if uniformity is required.

**Important limitation of this example:** injecting Locale in the handler uses Spring MVC's resolved request locale. When falling back **per key** to another language's catalog, the Content-Language header in this example still reflects the request locale; to report the exact language of the text, verify catalog completeness or have a translation service return both **text + effectiveLocale**. The simplest production rule is **never shipping incomplete catalogs** and checking completeness at build/test time.

### 7.4. Returning validation errors with per-violation identifiers

When a request has multiple invalid fields, a shared **VALIDATION_FAILED** code identifies the error category while a **violations** list specifies field errors. **Field name** and **reason code** must remain stable; **message** is translated.

~~~json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 400,
  "detail": "Vui lòng kiểm tra các trường được đánh dấu.",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "shippingAddress",
      "reason": "REQUIRED",
      "message": "Trường này không được để trống."
    },
    {
      "field": "contactName",
      "reason": "INVALID_LENGTH",
      "message": "Độ dài của trường không hợp lệ."
    }
  ]
}
~~~

The English version **keeps identical field/reason/code**, translating only title/detail/message. To attach errors to the right form inputs, the frontend uses **field**; to pick icons/actions, it uses **reason**. Never extract field names by parsing sentences like “Contact name must not be blank”.

Illustrative handler method to add inside **ApiErrorHandler** above:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.MethodArgumentNotValidException;

@ExceptionHandler(MethodArgumentNotValidException.class)
ResponseEntity<ProblemDetail> onValidation(
        MethodArgumentNotValidException exception,
        Locale locale) {

    PublicApiError error = PublicApiError.VALIDATION_FAILED;
    ProblemDetail problem = createProblem(error, locale);

    List<Map<String, String>> violations =
            exception.getBindingResult().getFieldErrors().stream()
                    .map(fieldError -> {
                        String constraint = fieldError.getCode() == null
                                ? "Unknown"
                                : fieldError.getCode();
                        String reason = switch (constraint) {
                            case "NotBlank", "NotNull" -> "REQUIRED";
                            case "Size" -> "INVALID_LENGTH";
                            default -> "INVALID";
                        };
                        String translationKey = switch (reason) {
                            case "REQUIRED" -> "validation.NotBlank";
                            case "INVALID_LENGTH" -> "validation.Size";
                            default -> "validation.default";
                        };
                        String message = messages.getMessage(
                                translationKey,
                                null,
                                "Invalid value.",
                                locale
                        );
                        return Map.of(
                                "field", fieldError.getField(),
                                "reason", reason,
                                "message", message
                        );
                    })
                    .toList();

    problem.setProperty("violations", violations);
    return response(problem, error, locale);
}
~~~

The code above is **a method placed inside the ApiErrorHandler class**, not a standalone Java file. For real use, add imports to the class and extend coverage to other validation failures such as **HandlerMethodValidationException**, unreadable JSON, path/query type mismatches, object-level constraints, and business validation.

Remember **never to return rejectedValue by default** in responses, as it may contain passwords, tokens, PII, or large payloads. When **min/max bounds** are needed by the UI, output approved **structured data** with proper data types.

### 7.5. Checking multiple errors without mixing translation languages

If a user sets an English locale, default library validation messages running in a Vietnamese server environment might not match the title language. For consistency, **select a controlled translation source** for public errors and map validation constraints to public codes instead of passing **exception.getMessage()** or **FieldError.getDefaultMessage()** straight to clients.

For sentences with pluralization or grammatical gender variations, ensure the catalog can express them rather than stitching fixed Vietnamese/English strings onto field names. Sometimes UIs need translated **field labels**, yet JSON field names themselves must remain invariant.

## 8. OpenAPI: Documenting Machine Structure and Translation Examples

OpenAPI should document **one shared response schema** across all languages. Vietnamese/English versions are examples of the same structure, never two separate error types.

~~~yaml
openapi: 3.0.3
info:
  title: Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      summary: Reserve inventory
      parameters:
        - in: header
          name: Accept-Language
          required: false
          description: Preferred response language (vi or en)
          schema:
            type: string
            example: vi-VN,vi;q=0.9,en;q=0.5
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
      responses:
        '201':
          description: Reservation created
        '409':
          description: Inventory cannot satisfy request
          headers:
            Content-Language:
              description: Language of response text
              schema:
                type: string
                example: vi
            Vary:
              description: Representation may vary by language
              schema:
                type: string
                example: Accept-Language
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
              examples:
                vi:
                  value:
                    type: https://api.example.test/problems/stock-conflict
                    title: Không đủ hàng
                    status: 409
                    detail: Số lượng còn lại không đáp ứng yêu cầu.
                    code: STOCK_CONFLICT
                en:
                  value:
                    type: https://api.example.test/problems/stock-conflict
                    title: Insufficient stock
                    status: 409
                    detail: The remaining quantity cannot fulfill this request.
                    code: STOCK_CONFLICT
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Stable application error identifier
        traceId:
          type: string
~~~

The **required** fields in the schema are **this example API's decision**, not an RFC 9457 rule mandating every member. Under OpenAPI 3.0, verify whether your validator or generator supports **uri-reference**; fall back to plain string descriptions if tooling rejects the format. The goal is a unified contract, not reliance on untested generator features.

**Never create schemas named per translation** like VietnameseError or EnglishError when they differ only in title/detail. SDKs need one **ApiProblem** type and a stable **code/type** table. APIs with varying extensions can use oneOf/discriminator by **code** when needed, never by **locale** to classify business errors.

### 8.1. Versionable error code documentation

A public table should cover:

- HTTP status, problem type URI, application code, structured fields, and triggering conditions.
- Valid client behaviors: display, reload resource, reduce quantity, wait, or contact support.
- Retry policy if any, idempotency, and possibility of uncertain outcomes.
- Supported locales and fallbacks; handling when Accept-Language is omitted.
- Compatibility policy for adding new codes, rewording prose, or changing structures.

Translating documentation follows the same principle: English and Vietnamese pages may be phrased differently while specifying the exact same contract.

## 9. Who Is Responsible for Translating Errors: Server, Client, or Gateway?

In systems spanning web, mobile, server-to-server, and microservices, an important architectural question is **which component selects the language and renders the final message**. There is no universal best answer for every product, yet there must be **clear responsibility boundaries**.

### 9.1. Approach A: server returns translated title/detail

**Flow:** client sends Accept-Language → REST API selects locale → MessageSource produces title/detail → client displays.

Fits well when multiple clients need unified wording, third parties lack internal catalogs, or the app wants centralized support copy management. The server must ensure complete catalogs and fallbacks; multilingual web apps still manage their own UI chrome.

Pros: API publishes localized response examples; simpler clients; partners can display returned detail directly. Cons: server must deploy, test, and release translations; copy edits require server coordination.

### 9.2. Approach B: server returns code + data, client translates locally

**Flow:** REST API returns code/type and structured variables; web/mobile consults its own catalog, picks the UI locale, and renders the message.

Fits well when the UI needs full control over phrasing, layout, and complex grammar. The server should still return **valid Problem Details** with safe, meaningful fallback title/detail; clients can prioritize UI translations keyed by code.

Pros: product teams control language UX and support offline mode. Cons: every client must synchronize catalogs, handle new codes, and copy can drift across client versions. Never return an **internal translation key** and call it a public contract unless the organization deliberately governs those keys as a stable API contract.

### 9.3. Approach C: combining both models

In many REST APIs, a pragmatic setup is:

1. Server returns **HTTP status + type + code + machine-readable fields + localized title/detail**.
2. Web/mobile prefers product-managed UX copy for specific codes while falling back to server detail.
3. Partners/CLIs can display server-returned text without duplicating the entire catalog.
4. **All clients drive logic from stable codes**, regardless of who renders the message.

This decouples **operability and compatibility** from **presentation choices**.

### 9.4. Microservices should not propagate each other's prose as a contract

Consider:

~~~mermaid
sequenceDiagram
    actor U as Customer
    participant G as Public API / BFF
    participant O as Order Service
    participant I as Inventory Service
    U->>G: POST /orders + Accept-Language: vi
    G->>O: Order command + trace context
    O->>I: Reserve stock
    I-->>O: code=STOCK_CONFLICT, available=2
    O-->>G: code=STOCK_CONFLICT, available=2
    G-->>U: 409 + Vietnamese Problem Details
~~~

Internally, Inventory Service can communicate via **error codes and structured parameters**. The Public API/BFF selects the final language and representation per product policy. If each microservice independently picks a locale, the client could receive mixed English, Vietnamese, or other fragments in a single response.

**When downstream is an external partner:** partners may return only a status and unstable prose. The adapter must **map understood situations** into stable internal error codes—never copying partner prose as a **code** or passing it straight to public responses unchecked. When evidence is insufficient to classify, return an appropriate generic dependency error and record technical details in internal logs.

### 9.5. Handling asynchronous tasks

A background job or webhook arriving hours later typically **no longer has the original HTTP request's Accept-Language**. Never infer locale from the current thread. If a later notification (email, push, event history) needs localization, you can:

- Store the **error code and structured parameters** in the job/event, then render in the recipient's current language.
- Or persist the **locale chosen by the user at request time**, when business rules fix language per record/receipt.
- For emails sent to multiple recipients, pick locale **per recipient**, never baking one translated string into a shared business event.

In all cases, **event records and audits must retain stable error codes** so analytics work across languages and translation updates.

## 10. Security and Privacy in Multilingual Messages

A properly translated sentence can still be a security bug if it discloses information that should stay private.

### 10.1. Classify before translating

| Information type | Include in public detail? | Explanation |
|---|---|---|
| General description of request failure | Usually yes | Helps users fix the request |
| Editable field names | Allowed | Avoid exposing internal fields or unauthorized fields |
| Remaining purchasable stock | Only when business policy permits | May be sensitive per store/customer |
| Stack traces, classes, SQL, connection URLs | **No** | Internal info that leaks infrastructure |
| Tokens, passwords, keys, cookies | **No** | Must never appear in errors/logs |
| Other users' email, phone numbers | **No** | Violates data access boundaries |
| Controlled request/trace ID | Allowed | Aids investigation without exposing sensitive IDs |
| Existence state of unauthorized resources | Per hiding policy | May intentionally return a consistent 404 |

For example, a login API must not return two distinct errors **“Account does not exist”** and **“Wrong password”** if that allows user enumeration. Switching to English does not alter this security requirement: both languages must guarantee identical **information disclosure** boundaries.

### 10.2. Never pass exception messages into translations

Common mistake:

~~~java
// Do not pass unchecked exception messages to the public API.
problem.setDetail(exception.getMessage());
~~~

Instead, use an approved **public error category**:

~~~java
// Only public codes and catalog-selected messages.
problem.setProperty("code", error.name());
problem.setDetail(safeLocalizedDetail);
// Stack traces, upstream responses, SQL... stay only in authorized logs.
~~~

**Message injection / XSS:** if detail contains a product name or user-entered value, bound its length and sanitize scope. Frontends must render it as **plain text**, never inserting raw HTML into the DOM. Translation must not convert user input into trusted HTML.

### 10.3. Locale is untrusted input

Never construct file paths by concatenating raw **Accept-Language** strings from requests. Select only from an allowlisted set of locales, limit header length/entry count, and never execute special logic from arbitrary tags. Never treat locale as an access right or identity verification signal.

### 10.4. Never mechanically translate values used for logic

Avoid translating:

- Application codes, reason codes, HTTP statuses, and JSON property names.
- Business enums in payloads acting as **machine data** (e.g., **PENDING**, **PAID**).
- Order IDs, transaction IDs, trace IDs, idempotency keys.
- ISO timestamps in machine fields or quantities represented as JSON numbers.

The UI can apply **locale-aware formatting** when displaying currency, dates, status labels, or decimals; this never alters the API field's data type or meaning. Never turn **availableQuantity: 2** into the Vietnamese string **“2 sản phẩm”** if clients need that value for arithmetic.

## 11. Observability: Tracking Errors Across Locales

Separating technical logs/metrics from display copy is an operational necessity, not just a UX preference.

### 11.1. Logs should rely on stable codes

A condensed log event:

~~~json
{
  "timestamp": "2026-11-18T10:50:00Z",
  "route": "POST /v1/reservations",
  "httpStatus": 409,
  "problemType": "https://api.example.test/problems/stock-conflict",
  "errorCode": "STOCK_CONFLICT",
  "locale": "vi",
  "traceId": "trace-7c91"
}
~~~

If an English user encounters the same error, the metric **errorCode=STOCK_CONFLICT** stays identical. This lets teams count stockout failures without summing across multiple translations and copy revisions.

### 11.2. Never use title/detail as metric labels

Low-cardinality, controlled labels are usually appropriate:

- HTTP status, method, route template.
- Published application error code.
- A small set of normalized locale groups if analysis genuinely needs them.

**Never attach interpolated detail**, emails, user IDs, URLs with individual IDs, or raw Accept-Language strings as labels. They cause **very high cardinality**, raise costs, leak data, and clutter dashboards.

### 11.3. Shared codes help measure translation effectiveness

You can measure:

- Error rate by **code**, independent of language.
- Rate of responses falling back due to missing keys, per known locale.
- Rate of clients failing to recognize new codes (if appropriate telemetry exists).
- Rate of users successfully fixing requests after viewing a message.
- Frequency of copy edits or UI line-wrapping issues in translations.

Improving wording for clarity is a **presentation change**. Evaluate it through user behavior; it must not alter code counts or silently modify retry policies.

## 12. Testing Contracts and Internationalization

Tests must prove **both conditions** simultaneously: messages can differ across locales, while **error identity and machine structure remain intact**.

### 12.1. Test matrix

| Scenario | Input | Expected result |
|---|---|---|
| Vietnamese | Accept-Language: vi | Vietnamese title/detail, matching Content-Language |
| English | Accept-Language: en | English title/detail, matching Content-Language |
| Regional variants | Accept-Language: vi-VN or en-US | Picks supported locale per policy, unchanged code/type |
| q priority | vi;q=0.4,en;q=0.9 | Picks English when supported and negotiation matches |
| Missing header | No Accept-Language sent | Uses published default language |
| Unsupported locale | Accept-Language: fr | Safe fallback, never returns raw translation key |
| Missing key | Intentionally omit a translation in test | Build/test flags missing key or falls back per policy; no key leak |
| Multi-field validation | Submit request missing fields | Stable field/reason/code; only message changes |
| 401/403/404 | Access unauthorized resource | Neither locale leaks additional info |
| Cache | Call same URI with vi then en via gateway | Never serves wrong language or another user's data |
| New error code | Old client lacks code | Falls back to generic display, does not crash |
| Concurrent multi-user | Parallel vi/en requests | No cross-request locale leakage |
| Async job | Email/push hours later | Selects locale per persisted job or recipient policy |

With this table, real requirements need **test data, build version, owner, PASS/FAIL criteria, and evidence**; the matrix guides test authoring and does not imply tests have already run.

### 12.2. MockMvc example testing two languages

Given a controller test able to trigger **ApiException(STOCK_CONFLICT)**:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ErrorLocalizationTest {
    @Autowired
    MockMvc mvc;

    @Test
    void sameIdentityForVietnameseAndEnglish() throws Exception {
        String input = """
                {"productId":"p-42","quantity":3}
                """;

        mvc.perform(post("/v1/reservations")
                .header("Accept-Language", "vi")
                .contentType(MediaType.APPLICATION_JSON)
                .content(input))
           .andExpect(status().isConflict())
           .andExpect(header().string("Content-Language", "vi"))
           .andExpect(jsonPath("$.code").value("STOCK_CONFLICT"))
           .andExpect(jsonPath("$.status").value(409))
           .andExpect(jsonPath("$.type").value(
                "https://api.example.test/problems/stock-conflict"))
           .andExpect(jsonPath("$.title").value("Không đủ hàng"));

        mvc.perform(post("/v1/reservations")
                .header("Accept-Language", "en")
                .contentType(MediaType.APPLICATION_JSON)
                .content(input))
           .andExpect(status().isConflict())
           .andExpect(header().string("Content-Language", "en"))
           .andExpect(jsonPath("$.code").value("STOCK_CONFLICT"))
           .andExpect(jsonPath("$.status").value(409))
           .andExpect(jsonPath("$.type").value(
                "https://api.example.test/problems/stock-conflict"))
           .andExpect(jsonPath("$.title").value("Insufficient stock"));
    }
}
~~~

**Conditions to run this test:** an endpoint **POST /v1/reservations** with a service/stub prepared to return STOCK_CONFLICT for the sample payload, plus LocaleResolver, MessageSource, and ApiErrorHandler configured as shown earlier. This is a **template test**, omitting the controller/service/stub so it will not run standalone. In a real project, add concurrent multi-locale tests and fallback/missing-key tests.

Tests **must not** treat title differences as implying two distinct error types. Assertions on title verify translation, while assertions on **code/type/status** verify contract compatibility.

### 12.3. Checking for missing keys before deployment

A build quality gate can:

1. Derive required **message keys** from the public error code catalog.
2. Verify presence of every key in each supported locale.
3. Verify placeholders match in **count, order, and parameter types**; never let English have `{1}` when only `{0}` is passed.
4. Check UTF-8 encoding, special characters, accented Vietnamese characters, and MessageFormat quoting rules.
5. Run contract tests covering translations and fallbacks, including responses generated by **gateways**.

Never wait until a customer picks an underused language in production to discover missing keys. For partially translated locales, publish the fallback policy explicitly and avoid emitting misleading Content-Language headers.

### 12.4. Testing through gateways and CDNs

`@RestControllerAdvice` only handles errors **that reach Spring**. For instance, an API gateway may directly emit **401**, **403**, **429**, **502**, **503**, or **504**. If the platform requires a consistent Problem Details format, test gateway-generated errors:

- Does the gateway preserve **stable code/type** across locales?
- Are gateway-originated errors mapped to the shared catalog or an appropriate public code?
- Are **Content-Language** and **Cache-Control** headers accurate?
- Do **401/403** responses avoid disclosing whether users or resources exist?
- Do clients handle an unfamiliar edge error with a safe fallback?

This is **integration testing**. A unit test on MessageSource does not prove a CDN or WAF obeys the same contract.

## 13. Migrating Legacy APIs Without Breaking Clients

Suppose a legacy API version only returns:

~~~json
{
  "error": "Sản phẩm không đủ số lượng",
  "message": "Vui lòng giảm số lượng trong giỏ hàng"
}
~~~

Some clients match the **error** string to classify errors, while others display **message**. Immediately translating both into English based on Accept-Language can break legacy clients expecting the Vietnamese strings.

### 13.1. Recommended migration path

**Phase 1 — Add stable identity:** add **code** and **type**, retaining legacy error fields during a published compatibility window; document that legacy fields must no longer be used for classification. Select accurate HTTP statuses for each case.

**Phase 2 — Upgrade SDKs/clients:** move all error-handling branches to **code/type/status**. Implement fallbacks for unknown codes. If the UI needs localized strings, use title/detail or a client-side catalog.

**Phase 3 — Enable language negotiation:** activate only once the contract is announced and old clients no longer rely on default Vietnamese strings, or introduce a separate compatible version/endpoint. Test translations and monitor client versions.

**Phase 4 — Standardize Problem Details:** serve **application/problem+json** for errors under a versioned contract. If changing media types or schemas breaks old parsers, apply explicit compatibility measures rather than assuming all clients treat every JSON media type identically.

**Phase 5 — Retire legacy fields after deadline:** remove old fields only when telemetry proves clients migrated or support windows expired; record an ADR and announce the breaking change.

An early transitional response might look like:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store

{
  "error": "Sản phẩm không đủ số lượng",
  "message": "Vui lòng giảm số lượng trong giỏ hàng",
  "code": "STOCK_CONFLICT",
  "type": "https://api.example.test/problems/stock-conflict"
}
~~~

Do not claim this is **RFC 9457 Problem Details** if media type and structure do not yet conform to the new contract. Once migration completes, enforce one documented and tested public contract, avoiding long-term maintenance of too many parallel shapes.

### 13.2. Which changes are breaking?

| Change | Typical compatibility impact |
|---|---|
| Editing title/detail wording in one locale | **Should not** affect compliant client logic; still review UX |
| Adding a new locale while keeping old fallback | Usually compatible, though negotiation/cache must be checked |
| Adding a new error code for a new scenario | Clients need fallbacks; may affect allowlist-only clients |
| Renaming **STOCK_CONFLICT** | **Breaking** if clients depend on the old code |
| Changing type URI for the same error | **Breaking** for clients identifying via type |
| Changing 409 to 200 or 422 | Potentially **breaking** for retries, exception handling, and SDKs |
| Changing **availableQuantity** type from number to localized string | **Breaking** for machine data consumers |
| Changing media type/schema unsupported by clients | Potentially **breaking** even if messages remain Vietnamese |

Therefore, safe i18n requires drawing the **boundary between presentation and contract** before translating anything. “Just fixing a message” becomes a breaking change if the legacy system used the message as a business key.

## 14. Anti-Patterns to Avoid

### 14.1. Comparing message strings to handle errors

~~~javascript
// Fragile: changing a translation stops this branch from running.
if (error.message === "Không đủ hàng") {
  showAdjustCartDialog();
}

// Stable: handle via public code.
if (error.code === "STOCK_CONFLICT") {
  showAdjustCartDialog();
}
~~~

Proactively add new errors to the code table or docs; never run regexes matching words like **invalid**, **expired**, or **không hợp lệ** inside detail.

### 14.2. Translating the error code itself

Wrong:

~~~json
{"code":"KHONG_DU_HANG","message":"Không đủ hàng"}
~~~

If the same failure returns **INSUFFICIENT_STOCK** for English users, identity is unstable. Choose one consistent public code and keep it identical across every locale:

~~~json
{"code":"STOCK_CONFLICT","message":"Không đủ hàng"}
~~~

### 14.3. Creating a new type URI per translation

Problem type classifies the error. Language-specific URIs split one error type into many and fragment SDKs/analytics. Documentation at the type URI can be localized, while **the type URI in responses stays unchanged**.

### 14.4. Passing translated internal error messages outward

A database error like **Duplicate key value violates unique constraint** is neither helpful to users for fixing inputs nor safe from exposing schemas. Map to a clear public error like **ORDER_VERSION_CONFLICT**, or a safe generic error when unknown.

### 14.5. Incomplete translations leaking keys

If a locale lacks **errors.orderVersion.detail**, never return that raw key inside detail. Configure safe-prose fallbacks and check catalogs pre-release. For mixed-language fallback responses, set Content-Language carefully and fix the catalog.

### 14.6. Storing locale in a shared global variable across requests

When Vietnamese and English requests run concurrently, a mutable global causes users to receive each other's languages. Bind locale strictly to the **request context** or notification recipient; never store it as an application-wide mutable value.

### 14.7. Using Vary as an authorization control

**Vary: Accept-Language** only helps compliant caches pick representations by language. It does not substitute for **Cache-Control: private/no-store**, authorization checks, tenant isolation, or PII protection.

### 14.8. Tying error codes to presentation rather than action

Do not name codes **DISPLAY_RED_TOAST**, **MESSAGE_FOR_VIETNAMESE**, or **PLEASE_TRY_AGAIN**. They describe UI widgets or prose instead of error nature. Good codes express **the recognizable condition, required handling behavior, and business scope**.

### 14.9. Internationalizing only Spring errors

Errors emitted by **API gateways, WAFs, and proxies** can reach clients directly without touching **@RestControllerAdvice**. If the platform requires a uniform error contract, standardize across every layer returning HTTP responses or document exceptions clearly.

## 15. Exercise: Designing a Multilingual Order Error API

A delivery app supports **vi**, **en**, and plans to add a third language. The system has three scenarios:

- Customer updates an order using a stale version.
- User enters a blank shipping address.
- Shipping quote service is temporarily unavailable.

The team currently returns:

~~~json
{"error": "Đơn đã thay đổi", "message": "Hãy tải lại đơn"}
~~~

Legacy Android apps inspect the **error** string to decide whether to reload the order; iOS only displays **message**. The system uses a Spring API, an API gateway returning 503 when no upstream is available, and an email worker notifying users after order placement.

### 15.1. Tasks

1. Specify **HTTP status, problem type URI, and stable code** for all three scenarios.
2. Write two **application/problem+json** payloads for the order-update conflict in Vietnamese and English; specify which fields change.
3. Design **Accept-Language**, **Content-Language**, **Cache-Control**, and **Vary** headers; state the policy when a locale is unsupported.
4. Design validation **violations** so the frontend highlights **shippingAddress** accurately without parsing translations.
5. Propose how to handle gateway-generated **503** errors so clients still get stable error identities.
6. Plan Android/iOS upgrades without breaking legacy apps; describe when translating the legacy `error` field becomes safe.
7. For the email worker running hours later, what determines locale selection? What must be persisted in the event to preserve error identity?
8. List at least five tests proving two languages differ in wording while preserving identical business logic.

### 15.2. Reference solution

| Scenario | HTTP | Type URI | Code |
|---|---:|---|---|
| Updating order with stale version | **409** | /problems/order-version-conflict | ORDER_VERSION_CONFLICT |
| Blank shipping address | **400** | /problems/validation-failed | VALIDATION_FAILED |
| Quote service temporarily unavailable | **503** per chosen contract | /problems/temporarily-unavailable | SERVICE_TEMPORARILY_UNAVAILABLE |

For version conflict, a Vietnamese response:

~~~json
{
  "type": "https://api.example.test/problems/order-version-conflict",
  "title": "Đơn hàng đã thay đổi",
  "status": 409,
  "detail": "Vui lòng tải lại đơn hàng và thử lại.",
  "code": "ORDER_VERSION_CONFLICT",
  "currentVersion": 12
}
~~~

English version:

~~~json
{
  "type": "https://api.example.test/problems/order-version-conflict",
  "title": "The order has changed",
  "status": 409,
  "detail": "Reload the order and try again.",
  "code": "ORDER_VERSION_CONFLICT",
  "currentVersion": 12
}
~~~

The server returns **currentVersion** only if the caller is authorized to view that version. **409, type, code, currentVersion** are never translated. If using ETag and If-Match per HTTP contract, precondition failure may fit **412 Precondition Failed** better; the exercise chooses 409 for a **business-level version conflict** as an example, without contradicting 412 for HTTP conditional requests.

For validation, the list can be:

~~~json
{
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "shippingAddress",
      "reason": "REQUIRED",
      "message": "Trường này không được để trống."
    }
  ]
}
~~~

This is an **extension-field excerpt**, not a full Problem Details object; real responses must include status/type/title and the contracted media type.

For gateway 503s, configure the gateway to emit a public **errorCode/type** if supported, or use a tested gateway error-response mapping; do not expect Spring to handle requests that never reach it. Translation can occur at the gateway or a unified error layer while keeping the exact same code.

Legacy Android must upgrade to read **code** first; keep legacy **error** unchanged during the compatibility window. Display-only iOS can accept translated messages provided parsing and rendering are safe, though screens/flows still require testing. Only after adoption metrics confirm old versions migrated do you set a retirement date for legacy fields.

The worker persists **event type/error code, structured parameters, recipient, and locale choice per policy**; never store a single Vietnamese message for all recipients. Verify fallbacks if a user changes language after placing the order.

Representative tests: vi/en on the same error; Accept-Language q-value priority; unsupported locale; missing header; concurrent requests; validation preserving field/reason; gateway-emitted 503; cache avoiding language/data leaks; old and new clients handling the same error.

## 16. Pre-Release Checklist for Multilingual APIs

- [ ] Every error has published **HTTP status**, **problem type URI**, **application code**, and client behavior.
- [ ] **Type/code/status** and JSON property names **do not vary** by locale.
- [ ] **Title/detail/violation.message** are translatable; **field/reason/ID/numeric fields** keep their semantics and types.
- [ ] **Accept-Language**, supported locales, and fallback policies are explicit; **Content-Language** reflects actual content.
- [ ] **Accept** and **Content-Type** are negotiated independently of language choice.
- [ ] **Cache-Control**, **Vary**, and cache keys are verified across CDN/gateway paths; private sensitive errors are not inadvertently cached.
- [ ] Translation catalogs share identical keys, placeholders, and formatting rules; missing keys never leak to clients.
- [ ] Translations and interpolated values never leak internals, PII, tokens, or unauthorized resources.
- [ ] Spring exception handlers do not collapse all exceptions into one code or distort HTTP statuses.
- [ ] Validation returns stable **field/reason** pairs so frontends act independently of prose.
- [ ] Gateway-generated errors are tested; never assume every failing request reaches Spring.
- [ ] Logs/traces/metrics group by **error code and route template**, never using localized detail as metric labels.
- [ ] Tests cover **vi/en, fallbacks, missing keys, concurrent requests, legacy clients, caches, validation, and gateways**.
- [ ] OpenAPI documents one stable error schema with multilingual examples; SDKs include fallbacks for new codes.
- [ ] When updating translation copy, teams verify UX and security while **keeping error identity unchanged**.

## 17. References

- **RFC 9457 — Problem Details for HTTP APIs**: standardizes type, title, status, detail, instance, and extension members; https://www.rfc-editor.org/rfc/rfc9457.html
- **RFC 9110 — HTTP Semantics**: status codes, content negotiation, Accept-Language, and Content-Language; https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 4647 — Matching of Language Tags**: language-tag matching methods; https://www.rfc-editor.org/rfc/rfc4647.html
- **RFC 5646 — Tags for Identifying Languages**: structure of language tags / BCP 47; https://www.rfc-editor.org/rfc/rfc5646.html
- **RFC 9111 — HTTP Caching**: cache keys, Vary, and caching behavior; https://www.rfc-editor.org/rfc/rfc9111.html
- **Spring Framework — MessageSource**: locale-based message lookup and formatting; https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html
- **Spring Framework — Web MVC**: locale resolution, exception handling, and ProblemDetail; https://docs.spring.io/spring-framework/reference/web/webmvc.html
- **OpenAPI Specification**: describing responses, schemas, examples, and parameters; https://spec.openapis.org/oas/latest.html

**Core principle:** internationalization only changes **how an error is phrased for human readers**, never **what the error is to machines**. By keeping HTTP statuses, problem types, application error codes, schemas, and structured data constant, an API can serve multiple languages, refine copy, upgrade UIs, and expand markets without breaking client logic, tests, operational analytics, or integration contracts.
