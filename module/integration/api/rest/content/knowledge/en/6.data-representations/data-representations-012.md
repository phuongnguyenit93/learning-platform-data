# Multilingual Support, Accept-Language, and Content-Language

A resource can keep the same identifier and business data while having multiple natural-language representations. For example, `GET /products/42` still accesses product `42` whether its name and description are presented in Vietnamese or English.

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on the language contract between client and server: the client states preferences, the server picks an available representation, and then announces the actual language of the result. The design must keep data integration-friendly, cache variants properly, and handle cases with no matching translation cleanly.

After this lesson, learners will be able to interpret language headers, design selection and fallback policies, implement a Java/Spring example, and identify scenarios to test at the HTTP layer.

## 1. Resource and translation are two distinct concepts

Consider a public catalog API with product `42`. The product's ID, commercial status, and price do not depend on language; its name and description can be translated.

| Component | Vietnamese version | English version |
| --- | --- | --- |
| URI | `/products/42` | `/products/42` |
| `id` | `"42"` | `"42"` |
| `name` | Cốc sứ | Ceramic mug |
| `status` | `ACTIVE` | `ACTIVE` |
| `statusLabel` | Đang bán | Available |
| `price` | `129000.00` | `129000.00` |
| `currency` | `VND` | `VND` |

Keep JSON field names and business status codes stable for machine processing. Display labels can vary by language. Never translate `ACTIVE` into another code simply because the client requested Vietnamese.

Language also does not determine currency, timezone, or market. An English reader can still purchase in VND in Vietnam. If the API needs those dimensions, model and validate them separately.

## 2. Distinguishing the headers

| Header | Role |
| --- | --- |
| `Accept` | Which representation format the client wants, such as JSON |
| `Accept-Language` | Which natural languages the client prefers for the response |
| `Content-Type` | Describes the content format of the message being sent |
| `Content-Language` | Describes the intended audience language of the content |
| `Vary` | Lists request headers affecting representation selection, for caching |

Example request:

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi-VN, vi;q=0.9, en;q=0.6
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=60

{
  "id": "42",
  "name": "Cốc sứ",
  "status": "ACTIVE",
  "statusLabel": "Đang bán",
  "price": 129000.00,
  "currency": "VND"
}
```

`Content-Language: vi` reflects the Vietnamese result being returned. The server does not copy the raw list `vi-VN, vi;q=0.9, en;q=0.6` into this header. See definitions of [Accept-Language](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.4) and [Content-Language in RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.5).

### 2.1. Language tags and language ranges

Common values:

| Value | Meaning |
| --- | --- |
| `vi` | Vietnamese |
| `vi-VN` | Vietnamese with Vietnam region subtag |
| `en` | English |
| `en-GB` | English with United Kingdom region subtag |
| `zh-Hans` | Chinese written in Simplified script |
| `zh-Hant` | Chinese written in Traditional script |

Language tags use hyphens. `vi_VN` can appear in configuration or internal formats of some libraries, not as the tag format to emit over HTTP. Tag matching is case-insensitive; casing like `vi-VN`, `en-GB`, `zh-Hant` helps human readers recognize subtags. Tag structure is defined in [RFC 5646](https://www.rfc-editor.org/rfc/rfc5646.html).

`Accept-Language` holds **language ranges**, which may include `*`. `Content-Language` holds **language tags**; never place `*` or `q` weights here.

## 3. Reading Accept-Language by preference weight

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.6, *;q=0.1
```

Interpretation:

1. Prefer `vi-VN`, with default weight `1`.
2. Next is `vi`, weight `0.9`.
3. Next is `en`, weight `0.6`.
4. Accept any other choice via `*`, at low priority.

Quality values `q` range from `0` to `1`, with up to three decimal places. `q=0` indicates that the corresponding option is unacceptable. For items sharing equal weights, clients should not rely on every server prioritizing by appearance order. See [RFC 9110, Quality Values](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.4.2).

Example:

```http
Accept-Language: en;q=1, vi;q=0
```

If the API claims to honor language preferences, the server should not return Vietnamese as an arbitrary fallback. Dropping `q=0` entries and forgetting them is a design bug: the remaining list no longer captures what the client explicitly rejected.

A wildcard is not an automatic translation command. It only selects among languages the server actually provides.

## 4. Publishing selection and fallback policies

Headers are only inputs. The API must also decide supported languages, matching rules, and behavior when no match is found.

The running example throughout this lesson uses the following contract:

- The resource has two complete translations: `vi` and `en`.
- When no language preference is given, choose `vi`.
- For valid positive-weight preferences, use lookup to find an available version; for instance, `en-GB` can resolve to `en`.
- Entries with `q=0` exclude forbidden choices. `*;q=0` does not override a more specific positive-weight entry like `en;q=1`.
- A wildcard with positive weight picks an allowed available version; server selection order is `vi`, then `en`.
- If the header is valid yet no version can be selected, return `406 Not Acceptable`.
- Syntactically invalid headers are handled with `400 Bad Request` under the example's convention.

This is the **illustrative API's policy**, not a requirement that every REST API return `406` when a translation is missing. HTTP allows servers to ignore negotiation preferences and serve a default representation; that decision must be clearly communicated to integrators. See [RFC 9110, Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.4.1).

### 4.1. Lookup differs from filtering

Filtering finds all tags matching a range; lookup selects a single tag by falling back from specific to general. Therefore, do not use exact string equality and conclude `en-GB` is completely unrelated to `en`.

Conversely, not all variants sharing a base language are interchangeable. `zh-Hant` and `zh-Hans` differ in script; blindly stripping everything past the language code can destroy product meaning that must be preserved. Matching mechanisms and defaults are described in [RFC 4647](https://www.rfc-editor.org/rfc/rfc4647.html#section-3).

### 4.2. Behavior table for the illustrative API

| Accept-Language | Outcome | Reason |
| --- | --- | --- |
| Omitted | `200`, `Content-Language: vi` | Published default |
| `en` | `200`, `Content-Language: en` | Matching translation exists |
| `en-GB, vi;q=0.5` | `200`, `Content-Language: en` | Lookup maps `en-GB` to `en` |
| `fr, en;q=0.8` | `200`, `Content-Language: en` | Proceeds to next preference after `fr` |
| `fr` | `406` | Requested translation unavailable under strict API policy |
| `vi;q=0, en;q=1` | `200`, `Content-Language: en` | Vietnamese is excluded |
| `vi;q=0, *;q=0.5` | `200`, `Content-Language: en` | Wildcard selects remaining permitted version |
| `*;q=0, en;q=1` | `200`, `Content-Language: en` | Explicit acceptable preference present |
| `vi;q=0, en;q=0` | `406` | No valid translation remains |
| `*;q=0` | `406` | No positive preference to select |
| `en;q=1.5` | `400` | Quality weight out of range |
| `vi_VN` | `400` | Invalid range syntax in this example |

The default applies only in the exact contract branch permitting it. It is not an escape hatch to always return Vietnamese after any failure.

### 4.3. Select from versions that actually exist

The system's global supported-language list is not enough when picking a translation for a specific resource. If the system supports `vi` and `en` yet product `99` has only `en`, the selector must receive that product's available set.

Two common designs exist:

- **Whole-representation selection:** select a language only when required fields have complete translations. This is easy to explain and cache.
- **Per-field fallback:** name appears in Vietnamese while description temporarily falls back to English. This requires a contract detailing which fields can fall back and how clients detect it.

This lesson chooses whole-representation selection. Never set `Content-Language: vi` merely because the client requested Vietnamese when the returned content is actually English.

## 5. Content-Language describes the selected content

### 5.1. The header does not perform translation

Setting `Content-Language: en` does not turn a Vietnamese body into English. The header must be populated after knowing the actual content.

A controllable workflow:

```text
Request
  -> read and validate language preferences
  -> find available translations for the resource
  -> select language per contract
  -> build DTO from selected translation
  -> attach matching Content-Language
  -> return response and cache metadata
```

DTO and header should receive the same selection result. If a controller uses one locale to fetch data while an interceptor re-reads the header to attach labels, the two parts easily diverge during fallback.

### 5.2. Content targeting multiple language audiences

A document intentionally serving both Vietnamese and English readers simultaneously may carry:

```http
Content-Language: vi, en
```

This describes the target audience of **one** multilingual payload. Including proper nouns or a single English quote in a Vietnamese document does not automatically require adding `en`; base the tag on the intended readership. See [RFC 9110, Content-Language](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.5).

If an administrative API returns multiple distinct translations together, tag each entry inline:

```json
{
  "id": "42",
  "translations": [
    { "language": "vi", "name": "Cốc sứ" },
    { "language": "en", "name": "Ceramic mug" }
  ]
}
```

This is a different contract from a catalog endpoint returning a single selected translation.

## 6. Language headers in requests with bodies

`Accept-Language` states preferences for the response; it does not describe the language of data the client is sending.

Example of posting a Vietnamese review while wanting an English response:

```http
POST /products/42/reviews HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Language: vi
Accept-Language: en

{
  "rating": 5,
  "comment": "Cốc đẹp, đóng gói cẩn thận."
}
```

Two different values make complete sense. The API can store the review's language as `vi` and return a confirmation message in `en`. Clients cannot alter the stored comment text simply by sending a different `Accept-Language` on a subsequent read.

When a body contains multiple fields in different languages, model per-field or per-item metadata if the domain must track each precisely. A single message-level header cannot replace that data model.

## 7. Illustrating language selection in Java 17

The JDK provides `Locale.LanguageRange.parse` to parse preference lists and `Locale.lookupTag` for tag lookup. You must layer the application's HTTP policy on top rather than treating a `null` result as a reason to return the default language automatically. See [LanguageRange](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.LanguageRange.html) and [Locale.lookupTag](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html#lookupTag(java.util.List,java.util.Collection)).

The class below illustrates supporting **two base tags `vi`, `en`**, assuming both translations exist. Size limits and duplicate handling are conventions of this example:

- Maximum 1,024 characters and 20 comma-separated elements.
- Ignore blank elements; a list with no remaining elements is treated as having no preference.
- Reject duplicate ranges after case normalization.
- When ranges share equal `q`, sort alphabetically for deterministic results in this example.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Locale.LanguageRange;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class CatalogLanguages {
    private static final List<String> SUPPORTED = List.of("vi", "en");
    private static final Pattern ITEM = Pattern.compile(
        "(?i)([a-z]{1,8}(?:-[a-z0-9]{1,8})*|\\*)"
        + "(?:[ \\t]*;[ \\t]*q=(0(?:\\.[0-9]{0,3})?|1(?:\\.0{0,3})?))?"
    );

    private CatalogLanguages() {}

    public static Optional<String> select(String header) {
        if (header == null || header.isBlank()) {
            return Optional.of("vi");
        }
        if (header.length() > 1024) {
            throw new IllegalArgumentException("Accept-Language too long");
        }

        String[] items = header.split(",", -1);
        if (items.length > 20) {
            throw new IllegalArgumentException("Too many language ranges");
        }

        Set<String> seen = new HashSet<>();
        List<String> normalized = new ArrayList<>();
        for (String item : items) {
            if (item.isBlank()) {
                continue;
            }
            Matcher matcher = ITEM.matcher(item.strip());
            if (!matcher.matches()) {
                throw new IllegalArgumentException("Invalid language range");
            }
            String range = matcher.group(1).toLowerCase(Locale.ROOT);
            if (!seen.add(range)) {
                throw new IllegalArgumentException("Repeated language range");
            }
            String weight = matcher.group(2);
            normalized.add(range + (weight == null ? "" : ";q=" + weight));
        }
        if (normalized.isEmpty()) {
            return Optional.of("vi");
        }

        List<LanguageRange> ranges = LanguageRange.parse(
            String.join(",", normalized)
        ).stream().sorted(
            Comparator.comparingDouble(LanguageRange::getWeight)
                .reversed()
                .thenComparing(LanguageRange::getRange)
        ).toList();

        // Exclude forbidden versions before lookup or wildcard evaluation.
        List<String> candidates = SUPPORTED.stream().filter(tag ->
            ranges.stream().noneMatch(range ->
                range.getWeight() == 0
                && !range.getRange().equals("*")
                && basicMatches(range.getRange(), tag)
            )
        ).toList();

        for (LanguageRange range : ranges) {
            if (range.getWeight() == 0) {
                continue;
            }
            if (range.getRange().equals("*")) {
                return candidates.stream().findFirst();
            }
            String selected = Locale.lookupTag(List.of(range), candidates);
            if (selected != null) {
                return Optional.of(selected);
            }
        }
        return Optional.empty();
    }

    private static boolean basicMatches(String range, String tag) {
        String normalizedTag = tag.toLowerCase(Locale.ROOT);
        return normalizedTag.equals(range)
            || normalizedTag.startsWith(range + "-");
    }
}
```

Outputs to understand when reading the code:

```java
CatalogLanguages.select(null);                  // Optional[vi]
CatalogLanguages.select("en-GB, vi;q=0.5");      // Optional[en]
CatalogLanguages.select("vi;q=0, *;q=0.5");      // Optional[en]
CatalogLanguages.select("*;q=0, en;q=1");        // Optional[en]
CatalogLanguages.select("vi;q=0, en;q=0");       // Optional.empty
CatalogLanguages.select("fr");                 // Optional.empty
CatalogLanguages.select("en;q=1.5");            // IllegalArgumentException
```

`Optional.empty()` indicates no version could be selected per contract, letting the HTTP layer return `406`. Syntax errors follow a separate branch; never overload one return value to express both scenarios.

This class's scope is intentionally narrow. If adding regional variants like `en-US`, `en-GB`, or script tags, design and test rules governing general ranges, specific ranges, and exclusions. Do not assume adding another tag to `SUPPORTED` produces a general-purpose negotiator for every system. When translations can be missing per product, pass the product's available set to the selector instead of a static list.

## 8. Returning consistent body and headers in Spring MVC

The controller below serves only product `42` to focus on representation. This catalog is public, has both translations, and does not vary by account; that assumption permits `Cache-Control: public`.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    public record ProductView(
        String id,
        String name,
        String status,
        String statusLabel,
        BigDecimal price,
        String currency
    ) {}

    @GetMapping(value = "/products/42", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<?> getProduct(
        @RequestHeader(value = "Accept-Language", required = false) String header
    ) {
        final Optional<String> selected;
        try {
            selected = CatalogLanguages.select(header);
        } catch (IllegalArgumentException exception) {
            return languageError(HttpStatus.BAD_REQUEST, "INVALID_ACCEPT_LANGUAGE");
        }
        if (selected.isEmpty()) {
            return languageError(
                HttpStatus.NOT_ACCEPTABLE, "LANGUAGE_NOT_ACCEPTABLE"
            );
        }

        String language = selected.orElseThrow();
        ProductView body = language.equals("vi")
            ? new ProductView("42", "Cốc sứ", "ACTIVE", "Đang bán",
                new BigDecimal("129000.00"), "VND")
            : new ProductView("42", "Ceramic mug", "ACTIVE", "Available",
                new BigDecimal("129000.00"), "VND");

        return ResponseEntity.ok()
            .header("Content-Language", language)
            .header("Vary", "Accept-Language")
            .header("Cache-Control", "public, max-age=60")
            .body(body);
    }

    private ResponseEntity<?> languageError(HttpStatus status, String code) {
        return ResponseEntity.status(status)
            .header("Vary", "Accept-Language")
            .header("Cache-Control", "no-store")
            .body(Map.of(
                "code", code,
                "availableLanguages", List.of("vi", "en")
            ));
    }
}
```

`ResponseEntity` lets you return status, headers, and body together; see [Spring MVC documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html).

Negotiation errors in the example use stable codes and a tag list so clients can react without parsing translated prose. When adding human-readable messages, define an error-language policy with a clear termination condition. An error handler must never re-invoke the failed negotiation step in a way that causes a loop.

In multi-endpoint applications, place language selection in a shared component and pass the result to services. When using Spring's `LocaleResolver`, interceptors, or message bundles, check actual behavior against the contract—especially for `q=0`, wildcards, and fallbacks. A framework-resolved locale does not guarantee the corresponding translated data exists.

Never call `Locale.setDefault(...)` per request. The default locale is shared JVM state; changing it for one user affects other concurrent requests. For async execution, pass the chosen language explicitly or propagate context appropriately.

## 9. Caches must identify language variants

Suppose two clients request the same URI:

```text
Client A: GET /products/42, Accept-Language: vi
Client B: GET /products/42, Accept-Language: en
```

If a cache keys solely on URI and ignores language, B may receive the Vietnamese body cached from A. Under header negotiation, cacheable responses must declare the selection dimension:

```http
Vary: Accept-Language
```

The role of this header in response reuse is described in [RFC 9110, Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5).

Four implementation details to keep consistent:

1. **Include the header on the default response too.** A request omitting `Accept-Language` is still an input case to the selection mechanism.
2. **Preserve other `Vary` dimensions.** If compression adds `Accept-Encoding`, the final response must keep both, e.g. `Vary: Accept-Language, Accept-Encoding`.
3. **Verify real cache behavior.** Sending the header from the origin is not enough if a CDN is configured to ignore it or key only on URI.
4. **Separate public data from personalized data.** If language comes from a user profile and the body also depends on identity, `Vary: Accept-Language` alone does not isolate accounts. Use policies like `private` or `no-store` as appropriate.

Different header strings can resolve to the same translation:

```http
Accept-Language: vi-VN, vi;q=0.9
```

```http
Accept-Language: vi
```

Caching by raw header strings can create multiple cache entries for identical content. If normalizing at a gateway or CDN, match the origin's exact selection policy and ensure cache keys form after proper resolution. Do not blindly strip all quality weights just to boost cache hit rates.

### 9.1. ETags belong to the selected representation

If adding ETags, distinguish variants whose bodies differ. Example:

```http
Content-Language: vi
ETag: "product-42-vi-r7"
```

```http
Content-Language: en
ETag: "product-42-en-r4"
```

These strings illustrate identification; the system must ensure validators change whenever the corresponding representation changes. Sharing only the product database row version is insufficient if translations can be updated independently.

When receiving `If-None-Match`, select the target variant first and then compare against its validator. Never return `304` because the client holds the English validator while the current request asks for Vietnamese with different content. `304` responses must retain required cache metadata of the corresponding result, including `Vary` and ETag when applicable.

The controller in the previous section does not implement ETags or `304`; when adding them, bind them to the same language-selection result.

## 10. When should language be selected via URI?

Header negotiation keeps resource URIs concise:

```http
GET /products/42
Accept-Language: vi
```

Another option is an explicit selector:

```http
GET /products/42?lang=vi
```

Or modeling translations as independently manageable resources:

```http
GET /products/42/translations/vi
```

| Selection approach | Suitable scenario | What must be published |
| --- | --- | --- |
| Header | Integrations wanting one URI per product | Negotiation algorithm, fallback, `Vary` |
| Query parameter | Need shareable URLs carrying chosen language | Valid value set, cache key rules |
| Translation resource | Need reading, editing, and permissions per translation | Translation identifier and lifecycle |

If accepting both `lang` and `Accept-Language`, state precedence or conflict-resolution rules. For instance, you may specify that the URI selector dictates language and the header is consulted only when the selector is absent. In that case, do not attach `Vary: Accept-Language` mechanically if the header did not participate in selection.

Language headers do not grant permission to view translations. Read or write access must still rely on caller identity and resource access policy. Never treat `vi-VN` as proof that the caller belongs to a specific country or user group.

## 11. OpenAPI contract and error messages

In OpenAPI, describe `Accept-Language` as a string header with weighted-list examples and an explanation of the algorithm. Do not constrain the entire header value with `enum: [vi, en]` if the API actually accepts range lists and weights: that enum would reject valid requests under your own contract.

Document `Content-Language` on success responses and include `400` and `406` responses if adopting this lesson's policy. The language of OpenAPI prose does not have to match the returned data language.

Human-facing error messages may be localized; error codes must stay stable:

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product not found.",
  "traceId": "request-7f2a"
}
```

Clients branch on `code` and display `message`. Never compare Vietnamese or English sentences to decide whether to retry a request.

When recording language information in logs or operational metrics, prefer the selected tag and fallback reason. Avoid using unbounded raw header strings as metric labels because cardinality grows excessively. Log detailed preferences only when needed and permitted by data policy.

## 12. Valuable test scenarios

The table in Section 4 is a starting point for contract tests. Verify **body, status, and headers** together; seeing HTTP `200` alone does not prove the right language was selected.

Manual observation:

```bash
curl -i "http://localhost:8080/products/42" \
  -H "Accept: application/json" \
  -H "Accept-Language: en-GB, vi;q=0.5"
```

Expected under the illustrative contract: `200`, `Content-Language: en`, `Vary` containing `Accept-Language`, `name` as `Ceramic mug`, `status` still `ACTIVE`.

```bash
curl -i "http://localhost:8080/products/42" \
  -H "Accept-Language: vi;q=0, en;q=0"
```

Expected: `406`, code `LANGUAGE_NOT_ACCEPTABLE`, no product body arbitrarily labeled with a language.

```bash
curl -i "http://localhost:8080/products/42" \
  -H "Accept-Language: en;q=1.5"
```

Expected: `400`, code `INVALID_ACCEPT_LANGUAGE`.

These commands use Bash syntax; on PowerShell, use `curl.exe` and keep flags on one line.

Beyond single requests, verify:

| Scenario | What to verify |
| --- | --- |
| Sequential `vi` and `en` requests through a cache | Bodies and headers do not mix across variants |
| Request without header after a request with header | Default applies cleanly, unaffected by prior request |
| Bodies across languages | ID, status codes, price type, and currency remain unchanged |
| A required translation is missing | Follows whole-representation or fallback policy |
| Concurrent requests in two languages | No shared mutable locale across requests |
| Business error after language selection | Stable error code, localized message matches policy |
| `en` validator sent when requesting `vi` | Does not erroneously return `304` when selected body differs |
| Overlong header or too many items | Controlled rejection without reflecting the raw header into errors |

These are test targets for implementers, not a claim that the illustrative snippets were executed inside a complete Spring project.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking the first entry via `split(",")[0]` | Ignores weights and remaining preferences | Parse ranges, weights, and selection rules |
| Using the server's default OS/JVM locale | Behavior varies across environments | Define default explicitly in the contract |
| Always falling back to `vi` | Can return a rejected option | Respect exclusions and publish fallback rules |
| Setting header before selecting translation | Header mismatches body | Share the single selection result |
| Translating JSON field names or business codes | Breaks client integrations | Translate only content and display labels |
| Omitting `Vary` during header negotiation | Cache serves wrong variant | Synchronize origin and cache |
| Using language as authorization evidence | Access decisions untrustworthy | Authenticate and authorize per resource |
| Mutating global locale per request | Concurrent requests interfere | Pass per-request context explicitly |

When designing a new endpoint, define which fields require translation, which translations actually exist, and the actual language of the result before setting headers. A clear contract makes behavior predictable even when client preferences do not match available translations exactly.
