# Page Size Limits, Page Indexing Conventions, and Invalid Parameters

## 1. Lesson Objectives

In the **Web Parameters** chapter of the **Spring Data Commons** module, parameters such as `page` and `size` are inputs for building a `Pageable`. They determine which slice of data is requested, while directly impacting query cost and the application's HTTP contract.

After this lesson, you should be able to:

- Explicitly configure the default page size and maximum limit.
- Distinguish the page number sent by the client from the internal page index.
- Explain why an invalid parameter does not necessarily produce HTTP 400.
- Choose between normalizing input and rejecting invalid input.
- Validate limits before creating a `PageRequest` and before calling the data layer.
- Keep response metadata consistent with the page that was actually executed.

Spring Data Commons provides abstractions such as `Pageable`, `PageRequest`, `Page`, `Slice`, and web integration infrastructure. Query execution capability, efficient pagination, and count queries still belong to the specific storage module. A controller receiving `Pageable` does not guarantee every store supports every form of pagination.

The web examples below use **Spring MVC**, Spring Data Web integration, and Java 17 or later. Property-based configuration examples assume Spring Boot is auto-configuring this integration.

## 2. Define the Contract Before Configuring

Suppose the book search API chooses this policy:

| Rule | Example value |
| --- | --- |
| Page parameter | `page` |
| Size parameter | `size` |
| Page indexing convention | 0-based |
| Default page | 0 |
| Default size | 20 |
| Maximum size | 100 |
| Default order | `id` ascending |

Then:

~~~http
GET /books
GET /books?page=0&size=20
GET /books?page=2&size=20
~~~

The first two requests ask for the same data window. The third request asks for the window starting at offset 40.

However, the table above does not yet answer: if a client sends `size=1000`, will the server cap it to 100 or return an error? Nor does it specify whether `size=abc` uses the default or gets rejected. These are decisions that must be documented in the API contract.

Do not use the word "bounded" to implicitly mean "every out-of-bounds input is rejected".

## 3. Pageable Internally Always Uses 0-Based Page Indexing

With a `PageRequest`:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable first = PageRequest.of(0, 20);
Pageable third = PageRequest.of(2, 20);

long firstOffset = first.getOffset(); // 0
long thirdOffset = third.getOffset(); // 40
~~~

The basic constraints when creating a `PageRequest` are:

- Page index is non-negative.
- Page size is greater than 0.

~~~java
PageRequest.of(-1, 20); // IllegalArgumentException
PageRequest.of(0, 0);   // IllegalArgumentException
~~~

These two constraints do not form a resource protection policy. A very large yet still positive integer size can be passed to `PageRequest.of`. The maximum limit must be enforced by configuration or application logic.

The offset for this pagination style is calculated as:

~~~text
offset = pageNumber × pageSize
~~~

When calculating the offset yourself, multiply using `long`:

~~~java
long offset = (long) pageNumber * pageSize;
~~~

If you multiply two `int` variables and only assign the result to `long` afterward, the multiplication may already have overflowed before the assignment.

Do not use `size=0` or `size=-1` as a shortcut to fetch all data. If business requirements call for exporting all results, design a dedicated data export flow with its own resource limits.

## 4. Configuring Limits and Defaults via Spring Boot

For a Spring Boot application using auto-configuration for Spring Data Web, you can declare:

~~~yaml
spring:
  data:
    web:
      pageable:
        page-parameter: page
        size-parameter: size
        default-page-size: 20
        max-page-size: 100
        one-indexed-parameters: false
~~~

This configuration makes the contract explicit instead of leaving the application dependent on defaults that readers must memorize.

Meaning of the two easily confused properties:

| Property | Role |
| --- | --- |
| `default-page-size` | Size used when a default value is needed |
| `max-page-size` | Size ceiling the resolver allows when creating from web parameters |

The default size should stay within the maximum limit. Avoid configuring a default larger than the ceiling and letting the capping behavior become a surprise.

These properties control the corresponding web parameter resolution path; they do not create a global limit on every `PageRequest.of` call in code.

For example, an internal job still needs its own input validation if constructed manually:

~~~java
PageRequest.of(0, requestedBatchSize);
~~~

If the application actively replaces the Spring Data Web infrastructure or enables manual configuration, do not assume all Boot properties still apply. Verify which resolver is actually registered in the application.

## 5. Customizing the Resolver in Code

In an application that supports Spring Data Web customizer beans, you can use:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config
    .PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PagingWebConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pagingCustomizer() {
        return resolver -> {
            resolver.setPageParameterName("page");
            resolver.setSizeParameterName("size");
            resolver.setOneIndexedParameters(false);
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
        };
    }
}
~~~

This is the code equivalent of expressing the policy when the infrastructure in use applies that customizer. Do not duplicate both this approach and properties for the same purpose.

If the project manually instantiates a resolver and registers it via custom MVC configuration, apply the policy to the exact instance being registered. Merely declaring a bean whose name suggests "paging configuration" does not prove requests go through that resolver.

`setMaxPageSize(100)` caps the resolved size. It does not instruct the resolver to return HTTP 400 for `size=101`. The standard resolver flow normalizes the size down to the ceiling.

## 6. Endpoint-Level Defaults with @PageableDefault

An endpoint can declare its own default:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/books")
class BookController {

    private final BookSearchService service;

    BookController(BookSearchService service) {
        this.service = service;
    }

    @GetMapping
    PageEnvelope<BookSummary> list(
            @PageableDefault(size = 20, sort = "id") Pageable pageable) {

        return PageEnvelope.from(service.find(pageable));
    }
}
~~~

`@PageableDefault` supplies default values for the endpoint parameter. It does not define a maximum page size specific to that endpoint.

Clients can still request a different size within the resolver's policy:

~~~http
GET /books?size=50
~~~

Do not use `@PageableDefault(size = 20)` expecting every request to have size 20.

When multiple configuration sources exist, distinguish:

- The resolver's global default.
- The default attached to the controller parameter.
- The value sent by the client.
- The final size ceiling applied by the resolver.

A default other than 20 at the endpoint changes the corresponding fallback examples. When verifying, use the exact annotation and resolver of that endpoint.

## 7. Standard Resolvers Often Tolerate Invalid Parameters

Consider the endpoint above with default page 0, default size 20, ceiling 100, and 0-based input indexing.

With the standard Spring MVC resolver of Spring Data Web on its normal processing path, the following situations do not automatically become HTTP 400 just by occurring:

| Query | Commonly resolved `Pageable` |
| --- | --- |
| Missing `page`, `size` | `page=0, size=20` |
| `page=2&size=50` | `page=2, size=50` |
| `page=-3&size=20` | Page normalized to 0 |
| `page=abc&size=20` | Page normalized to 0 |
| `page=0&size=0` | Size falls back to default 20 |
| `page=0&size=-5` | Size falls back to default 20 |
| `page=0&size=abc` | Size falls back to default 20 |
| `page=0&size=101` | Size capped at 100 |

This table describes the resolver's permissive policy, not a guarantee that every request will ultimately succeed. Authorization, business rules, or store queries can still raise their own errors.

A numeric string exceeding the `int` range should also not be treated simply as "a very large number that will always be capped to the ceiling". Converting the string to a number can fail before applying the cap and enter the resolver's fallback branch.

Actual behavior depends on the resolver, annotations, and configuration of the application's version. When the HTTP contract needs to be exact, test at the MVC layer rather than inferring from property names.

Writing:

~~~java
PageRequest.of(-3, 20);
~~~

throws an exception, whereas a request `?page=-3` going through the resolver can be normalized before `PageRequest` is created. Those are two different paths.

## 8. When HTTP 400 Is Needed, Validate Input Before It Is Normalized

An internal admin API might accept fallback behavior. A public API requiring clients to follow the contract strictly might choose to reject:

- Values that are not decimal integers.
- `page < 0`.
- `size < 1` or `size > 100`.
- Parameters appearing multiple times.
- Pages that are too deep or offsets exceeding a limit.
- Parameters outside the endpoint contract.

You cannot accurately recover the original string from an already normalized `Pageable`. For example, both `size=abc` and omitting `size` can result in size 20.

Therefore, if you want to distinguish those two requests, inspect raw query parameters beforehand or use a dedicated argument resolver with a strict contract.

Placing `@Valid` on `Pageable` does not automatically generate all of those checks. Bean validation also cannot tell whether size 20 came from the client or from a fallback.

## 9. Strict Parser Example for page and size

The following example chooses a dedicated contract for the `/strict-books` endpoint:

| Rule | Policy |
| --- | --- |
| Page index | 0-based |
| Missing page | Use 0 |
| Missing size | Use 20 |
| Page range | From 0 to 10,000 |
| Size range | From 1 to 100 |
| Max offset | 100,000 |
| Number syntax | ASCII digits only, no sign, no whitespace |
| Repeated parameters | Reject |
| Other parameters | Reject |
| Sorting | Fixed by `id` ascending |

The page and offset limits here are illustrative application choices, not default limits imposed by Spring Data.

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.server.ResponseStatusException;

final class StrictPaging {

    private static final int DEFAULT_SIZE = 20;
    private static final int MAX_SIZE = 100;
    private static final int MAX_PAGE = 10_000;
    private static final long MAX_OFFSET = 100_000L;

    private static final Set<String> ALLOWED_PARAMETERS =
            Set.of("page", "size");

    private StrictPaging() {
    }

    static Pageable parse(MultiValueMap<String, String> parameters) {
        for (String name : parameters.keySet()) {
            if (!ALLOWED_PARAMETERS.contains(name)) {
                throw badRequest("Unsupported parameter: " + name);
            }
        }

        int page = parseUnsignedInt(
                "page", single(parameters, "page"), 0);
        int size = parseUnsignedInt(
                "size", single(parameters, "size"), DEFAULT_SIZE);

        if (page > MAX_PAGE) {
            throw badRequest("page must be between 0..10000");
        }

        if (size < 1 || size > MAX_SIZE) {
            throw badRequest("size must be between 1..100");
        }

        long offset = (long) page * size;
        if (offset > MAX_OFFSET) {
            throw badRequest("Requested offset exceeds allowed limit");
        }

        return PageRequest.of(
                page, size, Sort.by("id").ascending());
    }

    private static String single(
            MultiValueMap<String, String> parameters, String name) {

        List<String> values = parameters.get(name);
        if (values == null) {
            return null;
        }

        if (values.size() != 1 || values.get(0) == null) {
            throw badRequest(
                    "Parameter " + name + " must appear exactly once");
        }

        return values.get(0);
    }

    private static int parseUnsignedInt(
            String name, String raw, int fallback) {

        if (raw == null) {
            return fallback;
        }

        if (!raw.matches("[0-9]+")) {
            throw badRequest(
                    "Parameter " + name + " must be a non-negative integer");
        }

        try {
            return Integer.parseInt(raw);
        } catch (NumberFormatException exception) {
            throw badRequest(
                    "Parameter " + name + " exceeds supported integer range");
        }
    }

    private static ResponseStatusException badRequest(String message) {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, message);
    }
}
~~~

The parser does not silently trim strings and does not accept `+1`. That is the example's HTTP syntax decision. Another contract might allow those forms, provided it implements and tests them consistently.

Leading zeros are still accepted as long as the whole string converts to an `int`. Do not advertise this as a parser that accepts only a single canonical numeric representation.

The syntax check branch and the numeric range check branch serve different roles. A string consisting only of digits can still be too large to convert to an `int`.

### 9.1. Controller Using the Parser

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class StrictBookController {

    private final BookSearchService service;

    StrictBookController(BookSearchService service) {
        this.service = service;
    }

    @GetMapping("/strict-books")
    PageEnvelope<BookSummary> list(
            @RequestParam MultiValueMap<String, String> parameters) {

        Pageable pageable = StrictPaging.parse(parameters);
        return PageEnvelope.from(service.find(pageable));
    }
}
~~~

Using `MultiValueMap` preserves repeated values of the same query parameter for inspection:

~~~http
GET /strict-books?page=0&page=1
~~~

A `Map<String, String>` represents only one value per key, so it is unsuitable if the contract must reliably detect this case at that processing step.

The strict endpoint in the example only supports `page` and `size`; it intentionally rejects `sort` or other filters. If expanding search features, update the parameter allowlist and per-parameter validation rather than removing all checks just to "let the request through".

### 9.2. Query Service and Response Metadata

Supporting types for the two controllers:

~~~java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

record BookSummary(Long id, String title) {
}

interface BookSearchService {
    Page<BookSummary> find(Pageable pageable);
}

record PageEnvelope<T>(
        List<T> content,
        int page,
        int size,
        int numberOfElements,
        boolean hasNext,
        long totalElements) {

    static <T> PageEnvelope<T> from(Page<T> result) {
        return new PageEnvelope<>(
                result.getContent(),
                result.getNumber(),
                result.getSize(),
                result.getNumberOfElements(),
                result.hasNext(),
                result.getTotalElements());
    }
}
~~~

`BookSearchService` is an application contract in this lesson. Its implementation must choose a repository or template actually supported by the storage module; it is not a built-in service provided by Spring Data Commons.

The envelope explicitly selects HTTP fields instead of making the response contract directly depend on how a `Page` implementation gets serialized.

`size` is the requested page size of the result, whereas `numberOfElements` is the actual number of elements present in that page. On the last page, the two values usually differ.

Do not take the raw `size` string sent by the client and echo it into metadata after the resolver has capped it. For example, a request with size 1000 normalized to 100 must reflect the corresponding effective size.

The example uses `Page`, so the service must be able to provide total count information per the contract. If totals are not needed and the store supports the appropriate query path, you can choose `Slice` and design the envelope accordingly; in that case, do not fabricate `totalElements`.

## 10. 1-Based Input Indexing Is a Conversion at the Web Boundary

An API can choose to have clients send:

~~~http
GET /books?page=1&size=20
~~~

to mean the first page. With the standard resolver, the corresponding configuration is:

~~~yaml
spring:
  data:
    web:
      pageable:
        one-indexed-parameters: true
~~~

Conversion table for that contract:

| Client sends | Index in `Pageable` | Offset if size 20 |
| --- | --- | --- |
| `page=1` | 0 | 0 |
| `page=2` | 1 | 20 |
| `page=3` | 2 | 40 |

This property does not turn `PageRequest` into a 1-based type. Do not subtract 1 again in the service after the resolver has already converted it.

Similarly, `Page.getNumber()` still reflects the internal index. If the HTTP response is designed to also be 1-based, convert at the DTO layer:

~~~java
long externalPage = (long) result.getNumber() + 1L;
~~~

Using `long` in the addition avoids relying on `int` addition at large boundaries. The API should still limit page depth according to practical needs.

If using a strict parser instead of the resolver, validate `externalPage >= 1` yourself and convert exactly once before creating `PageRequest`. Do not enable properties and expect them to change the logic of a hand-written parser.

A permissive resolver may coerce values that are too low to the first page. Therefore, enabling 1-based mode alone is not enough to guarantee `page=0` returns HTTP 400.

Keep the same convention aligned across requests, responses, navigation links, UI, and API documentation.

## 11. Capping Size Does Not Solve All Pagination Costs

The following request asks for only 20 items:

~~~http
GET /books?page=500000&size=20
~~~

Yet with offset-based pagination, the store may have to scan through a very deep range of data before returning results.

Additional limits may be necessary:

- A page or offset ceiling suitable for the business case.
- Selective filters and appropriate store indexes.
- An allowlist of permitted sort properties.
- Query timeouts and endpoint rate/usage limits.
- How totals are obtained when the API requires `Page`.
- Scrolling or cursor APIs if the module and data model support them.

These options must be evaluated per store. Do not claim every repository has keyset pagination simply because Commons has scrolling-related abstractions.

A stable order makes data windows meaningful. For example, sorting by `title` should consider adding `id` as a tie-breaker when titles match. That still does not create a fixed snapshot if data changes between two requests.

Input limits at HTTP also do not replace constraints at the application layer if the service can be invoked via other paths such as background jobs or another API.

## 12. Distinguishing Empty Pages from Invalid Parameters

Two requests may need different handling:

~~~http
GET /books?page=3&size=20
GET /books?page=abc&size=20
~~~

If page 3 is valid but there is no data in that window yet, the API can normally return an empty page per the contract. This is not automatically a syntax error.

If the API chooses a strict parser, `page=abc` yields HTTP 400 before invoking the service.

Do not use the number of returned results to conclude whether parameters were valid or invalid. Conversely, do not apply HTTP 404 to every empty page unless the API contract specifies it.

If a stable error format is needed, standardize it via the application's exception handling mechanism. `ResponseStatusException` in the example sets the status code; body shape and exposing the reason depend on error handling configuration. Do not require clients to rely on an uncommitted free-form message string.

## 13. Necessary Verification Matrix

For permissive endpoints, verify the `Pageable` actually passed into the service. Checking only HTTP 200 does not prove the size was capped.

| Input | What to verify with the example configuration |
| --- | --- |
| No parameters | Page 0, size 20 |
| `page=2&size=50` | Page 2, size 50, offset 100 |
| `size=101` | Effective size is 100 |
| `size=0`, `size=-1`, `size=abc` | Fallback matches resolver policy |
| `page=-1`, `page=abc` | Do not assume HTTP 400; verify effective page |
| Last page with only a few items | `size` validly differs from `numberOfElements` |
| 1-based input mode | Client page 1 becomes `Pageable` page 0 |

For the `/strict-books` endpoint:

| Input | Expected result |
| --- | --- |
| No parameters | Page 0, size 20 |
| `page=2&size=50` | Accepted |
| `size=100` | Accepted |
| `size=101` | HTTP 400 |
| `size=0` | HTTP 400 |
| `page=-1` | HTTP 400 |
| `page=abc` | HTTP 400 |
| `page=` | HTTP 400 |
| `page=2147483648` | HTTP 400 due to exceeding `int` range |
| `page=10001&size=1` | HTTP 400 due to exceeding page ceiling |
| `page=2000&size=100` | HTTP 400 due to offset 200,000 |
| `page=0&page=1` | HTTP 400 due to repeated parameter |
| `limit=20` | HTTP 400 due to out-of-contract parameter |
| Valid page with no results | Empty page response per contract |

An MVC check for the rejection branch looks like:

~~~java
mockMvc.perform(get("/strict-books")
        .param("size", "101"))
    .andExpect(status().isBadRequest());

verifyNoInteractions(service);
~~~

The snippet assumes the test has set up the controller, `MockMvc`, and a mocked `service`, along with static imports from the corresponding test libraries. This illustrates how to prove invalid input is blocked before querying; it is not a complete test class.

When testing the automatic resolver, use an MVC configuration that registers the proper Spring Data argument resolvers. A standalone test missing the resolvers may not represent the real application.

Parser tests prove conversion rules; MVC tests prove the HTTP path uses those rules; store integration tests prove queries properly support `Pageable`. Do not use one kind of test to infer all remaining layers.

## 14. Common Mistakes

| Practice | Consequence | How to handle |
| --- | --- | --- |
| Setting only default size | Clients can still request larger sizes | Set a ceiling or explicit validation |
| Thinking max size means HTTP 400 | Clients receive success with a capped size | Document normalization policy or write strict validation |
| Validating only when only `Pageable` remains | Loses track of the original invalid string | Validate raw query before normalization |
| Subtracting 1 in both resolver and service | Fetches the wrong page | Convert the index exactly once |
| Returning internal index for a 1-based API contract | Request and response are inconsistent | Convert at the web-boundary DTO |
| Treating size 0 or -1 as fetch-all | Unclear policy or `PageRequest` creation error | Design a dedicated data export flow |
| Multiplying page and size as `int` | Can overflow | Cast to `long` before multiplying |
| Capping size while allowing very deep pages | Queries remain expensive | Consider offset ceilings and suitable scrolling APIs |
| Using a single-value `Map` to detect duplicate params | Loses full input | Use `MultiValueMap` or equivalent request API |
| Echoing client's raw size | Metadata does not reflect applied cap | Return info from the effective result |

## 15. Practice Exercises

1. Pick a book search endpoint in an application and clearly describe `page`, `size`, indexing convention, and default order.
2. Configure default size 20 and ceiling 100 on the resolver actually used by the application.
3. Observe the effective size when sending 101, 0, an empty string, and a non-numeric string.
4. Build a strict endpoint that returns HTTP 400 for invalid input before invoking the service.
5. Add checks for repeated parameters and numeric strings exceeding the `int` range.
6. Set a meaningful depth limit for the application while computing offset using `long`.
7. Inspect metadata on the first page, last page, and an empty page.
8. If switching the contract to 1-based indexing, update requests, responses, and navigation links together.

The practice is satisfactory when you can explain that **defaults**, **size ceilings**, **normalization**, **input rejection**, and **page index conversion** are separate decisions—and prove the endpoint enforces the exact policy it publishes.
