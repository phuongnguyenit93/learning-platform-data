# Customizing Argument Resolvers and Application Policies

## 1. Purpose and Scope

In the **Web Parameters** chapter of the **Spring Data Commons** module, argument resolvers bridge HTTP data and abstractions such as `Pageable` and `Sort`. Customizing this bridge allows the application to enforce a consistent web contract before querying data.

After this lesson, you should be able to:

- Explain how Spring MVC chooses a resolver for a controller parameter.
- Distinguish modifying built-in resolver configuration from writing a new resolver.
- Apply defaults, limits, and sort rules appropriate for the application.
- Scope a custom resolver to avoid affecting other endpoints.
- Turn invalid inputs into clear HTTP errors.
- Verify that requests actually pass through the configured resolver.

The examples use **Spring MVC** and Java 17 or later. `HandlerMethodArgumentResolver`, `NativeWebRequest`, and `WebMvcConfigurer` belong to MVC infrastructure; `Pageable`, `PageRequest`, and `Sort` belong to Spring Data Commons.

This lesson does not assume a specific database. Whether a repository or template executes `Pageable`, count queries, or scrolling must be confirmed per the storage module in use.

## 2. Where Does an Argument Resolver Sit in the Flow?

A controller can accept directly:

~~~java
@GetMapping("/books")
Object list(Pageable pageable) {
    // Use pageable to invoke the service.
    return null;
}
~~~

This is only an illustrative signature shape, not a complete endpoint. Spring MVC needs the appropriate infrastructure to produce a value for the `pageable` parameter.

Conceptual flow:

~~~text
HTTP query parameters
        |
        v
Spring MVC resolves controller method
        |
        v
Selects resolver supporting each parameter
        |
        v
Conversion + defaults + policy validation
        |
        v
Java parameter value
        |
        v
Controller -> service -> repository/template -> store
~~~

Two key methods of a resolver:

~~~java
boolean supportsParameter(MethodParameter parameter);

Object resolveArgument(
        MethodParameter parameter,
        ModelAndViewContainer container,
        NativeWebRequest request,
        WebDataBinderFactory binderFactory) throws Exception;
~~~

`supportsParameter` decides which parameters belong to the resolver's responsibility. `resolveArgument` produces the corresponding value for the current request.

MVC picks a supporting resolver from the registered resolver chain; the existence of a resolver bean alone does not prove it is used. When multiple resolvers support the same parameter, ordering in the chain must be controlled.

Do not put database query logic inside a resolver just to build a `Pageable`. Parameter parsing can finish before calling the data layer.

## 3. Choosing the Minimal Level of Customization That Satisfies the Policy

| Need | Suitable approach |
| --- | --- |
| Rename page/size, change default size, or cap size | Boot properties or customizer for the standard resolver |
| Per-endpoint defaults | `@PageableDefault`, `@SortDefault` when appropriate |
| Two pagination sets in one method | Qualifiers along with parameter naming configuration |
| Public sort keys differing from domain properties | Controlled mapping before constructing `Sort` |
| Must reject invalid input instead of fallback | Raw input validation or a dedicated resolver |
| One endpoint group with a bespoke contract | Dedicated annotation and parameter type |
| Replace the entire `Pageable` resolution mechanism | Deliberate infrastructure setup and verifying actual resolver chain |

There is no need to rewrite an entire parser just to rename `page` to `p`.

Conversely, renaming parameters or setting `maxPageSize` is not enough to create a strict API. The standard resolver may normalize or fall back on some invalid inputs; a contract requiring HTTP 400 must be implemented explicitly.

## 4. Customizing the Standard Resolver

### 4.1. Properties When Spring Boot Auto-Configures Spring Data Web

~~~yaml
spring:
  data:
    web:
      pageable:
        page-parameter: page
        size-parameter: size
        default-page-size: 25
        max-page-size: 100
        one-indexed-parameters: false
~~~

This is the simplest choice when the policy only needs these settings and auto-configuration is active.

These properties do not change `PageRequest.of` calls constructed manually in background jobs or other services.

If the project replaces Spring Data Web configuration manually, confirm the properties are still applied by the active infrastructure. Do not look solely at a YAML block and conclude requests are bounded.

### 4.2. Customizers for pageable and sort

In an application whose Spring Data Web integration applies customizer beans:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;
import org.springframework.data.web.config.SortHandlerMethodArgumentResolverCustomizer;

@Configuration(proxyBeanMethods = false)
class StandardPagingConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageablePolicy() {
        return resolver -> {
            resolver.setPageParameterName("page");
            resolver.setSizeParameterName("size");
            resolver.setOneIndexedParameters(false);
            resolver.setFallbackPageable(
                    PageRequest.of(0, 25));
            resolver.setMaxPageSize(100);
        };
    }

    @Bean
    SortHandlerMethodArgumentResolverCustomizer sortPolicy() {
        return resolver -> {
            resolver.setSortParameter("sort");
            resolver.setFallbackSort(
                    Sort.by(Sort.Order.asc("id")));
        };
    }
}
~~~

This is a code-based configuration option; do not duplicate the same policy across both properties and multiple independent customizers.

Several extension points to distinguish:

| Setting | Effect |
| --- | --- |
| Page/size names | Query parameters read by the resolver |
| Fallback `Pageable` | Fallback value when no other suitable default is present |
| Max page size | Size ceiling produced by the standard resolver |
| One-indexed parameters | Input index conversion at the HTTP boundary |
| Prefix | Prepends a prefix to pagination parameter names |
| Qualifier delimiter | Rule for joining qualifier with parameter name |
| Sort parameter | Parameter name holding sort instructions |
| Fallback `Sort` | Fallback order of the sort resolver |

The pageable prefix and the sort parameter name are not the same setting. When creating multiple qualified pagination sets, check `page`, `size`, and `sort` rather than renaming only one.

For example, an endpoint with `@Qualifier("books") Pageable` and `@Qualifier("authors") Pageable` typically uses parameter groups named `books_page`, `books_size`, `books_sort`; exact rules depend on configured names and delimiter.

Qualifiers separate parameter sets; they do not determine access permissions for a dataset.

### 4.3. Default Annotations Are Not Mandatory Constraints

~~~java
@GetMapping("/books")
Object list(
        @PageableDefault(size = 25, sort = "id") Pageable pageable) {
    return null;
}
~~~

The snippet only illustrates the annotation. Parameter-level defaults can be used instead of the global fallback. Clients can still send a different size per the resolver's policy.

If an endpoint needs a different maximum size or sorting restricted to an allowlist, do not treat the default annotation as having performed those checks.

## 5. Application Policies Must Be Written Explicitly

Suppose a group of catalog endpoints chooses a bespoke contract:

| Component | Policy |
| --- | --- |
| Public page number | `p`, 1-based |
| Page size | `limit`, default 25, max 100 |
| Sort instruction | `order`, repeatable |
| Order syntax | `publicName,asc` or `publicName,desc` |
| Public sort names | `name`, `created`, `id` |
| Default sort | `created` descending, then `id` ascending |
| Out-of-range page, malformed number, invalid repeated params | HTTP 400 |
| Out-of-contract parameters | HTTP 400 |
| Max offset | 100,000 |

Valid examples:

~~~http
GET /catalog/books
GET /catalog/books?p=2&limit=25
GET /catalog/books?order=name,asc&order=created,desc
~~~

Public names are mapped to domain properties:

| Name in HTTP | Property passed to `Sort` |
| --- | --- |
| `name` | `title` |
| `created` | `createdAt` |
| `id` | `id` |

This is a mapping to query model properties, not a place to splice column names or SQL expressions from client strings.

The contract in this lesson intentionally has only three parameters `p`, `limit`, and `order`. If an endpoint needs filters, add the corresponding parameter names and policies.

## 6. Using a Dedicated Parameter Type to Scope the Resolver

You could have a new resolver handle `Pageable` directly, but doing so risks competing with the standard resolver. A clear choice for a specialized endpoint group is using a wrapper type:

~~~java
import java.util.Objects;

import org.springframework.data.domain.Pageable;

public record CatalogPage(Pageable pageable) {

    public CatalogPage {
        Objects.requireNonNull(pageable, "pageable");
    }
}
~~~

And a marker annotation:

~~~java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@Documented
public @interface CatalogPaging {
}
~~~

Each `public` type goes into its own Java file in real implementation. The code snippets in this lesson are documentation learning examples and do not require creating those files at this writing step.

The controller will accept:

~~~java
@CatalogPaging CatalogPage paging
~~~

The resolver supports only this exact combination of annotation and type. Standard `Pageable` in other endpoints remains under the standard infrastructure.

A custom annotation has no effect if the resolver has not been registered. Conversely, do not write `supportsParameter` checking only the annotation and then return an object incompatible with the parameter type.

## 7. Resolver Implementation Following the Catalog Policy

The resolver below holds no per-request state in fields. All request data lives in local variables; constants and mapping sets are immutable.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.core.MethodParameter;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.support.WebDataBinderFactory;
import org.springframework.web.context.request.NativeWebRequest;
import org.springframework.web.method.support.HandlerMethodArgumentResolver;
import org.springframework.web.method.support.ModelAndViewContainer;
import org.springframework.web.server.ResponseStatusException;

public final class CatalogPageResolver
        implements HandlerMethodArgumentResolver {

    private static final int DEFAULT_LIMIT = 25;
    private static final int MAX_LIMIT = 100;
    private static final int MAX_EXTERNAL_PAGE = 10_001;
    private static final long MAX_OFFSET = 100_000L;
    private static final int MAX_SORT_RULES = 3;

    private static final Set<String> QUERY_PARAMETERS =
            Set.of("p", "limit", "order");

    private static final Map<String, String> SORT_PROPERTIES =
            Map.of(
                    "name", "title",
                    "created", "createdAt",
                    "id", "id");

    @Override
    public boolean supportsParameter(MethodParameter parameter) {
        return parameter.getParameterType() == CatalogPage.class
                && parameter.hasParameterAnnotation(CatalogPaging.class);
    }

    @Override
    public CatalogPage resolveArgument(
            MethodParameter parameter,
            ModelAndViewContainer container,
            NativeWebRequest request,
            WebDataBinderFactory binderFactory) {

        rejectUnknownParameters(request);

        int externalPage = positiveInt(
                "p", single(request, "p"), 1);
        int limit = positiveInt(
                "limit", single(request, "limit"), DEFAULT_LIMIT);

        if (externalPage > MAX_EXTERNAL_PAGE) {
            throw badRequest("p exceeds allowed page limit");
        }

        if (limit > MAX_LIMIT) {
            throw badRequest("limit must be between 1..100");
        }

        int internalPage = externalPage - 1;
        long offset = (long) internalPage * limit;
        if (offset > MAX_OFFSET) {
            throw badRequest("Requested offset exceeds limit");
        }

        Sort sort = parseSort(request.getParameterValues("order"));

        return new CatalogPage(
                PageRequest.of(internalPage, limit, sort));
    }

    private static void rejectUnknownParameters(
            NativeWebRequest request) {

        for (String name : request.getParameterMap().keySet()) {
            if (!QUERY_PARAMETERS.contains(name)) {
                throw badRequest("Unsupported parameter: " + name);
            }
        }
    }

    private static String single(
            NativeWebRequest request, String name) {

        String[] values = request.getParameterValues(name);
        if (values == null) {
            return null;
        }

        if (values.length != 1 || values[0] == null) {
            throw badRequest(
                    "Parameter " + name + " must have exactly one value");
        }

        return values[0];
    }

    private static int positiveInt(
            String name, String raw, int fallback) {

        if (raw == null) {
            return fallback;
        }

        if (!raw.matches("[0-9]+")) {
            throw badRequest(
                    "Parameter " + name + " must be a positive integer");
        }

        final int value;
        try {
            value = Integer.parseInt(raw);
        } catch (NumberFormatException exception) {
            throw badRequest(
                    "Parameter " + name + " exceeds supported integer range");
        }

        if (value < 1) {
            throw badRequest(
                    "Parameter " + name + " must be greater than or equal to 1");
        }

        return value;
    }

    private static Sort parseSort(String[] rawRules) {
        if (rawRules == null) {
            return Sort.by(
                    Sort.Order.desc("createdAt"),
                    Sort.Order.asc("id"));
        }

        if (rawRules.length < 1 || rawRules.length > MAX_SORT_RULES) {
            throw badRequest("order may contain at most 3 rules");
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seenProperties = new HashSet<>();

        for (String rawRule : rawRules) {
            if (rawRule == null) {
                throw badRequest("order must not be empty");
            }

            String[] parts = rawRule.split(",", -1);
            if (parts.length != 2) {
                throw badRequest(
                        "order must follow the format propertyName,asc|desc");
            }

            String property = SORT_PROPERTIES.get(parts[0]);
            if (property == null) {
                throw badRequest(
                        "Unsupported sort name: " + parts[0]);
            }

            Sort.Direction direction;
            if ("asc".equals(parts[1])) {
                direction = Sort.Direction.ASC;
            } else if ("desc".equals(parts[1])) {
                direction = Sort.Direction.DESC;
            } else {
                throw badRequest("Sort direction must be asc or desc");
            }

            if (!seenProperties.add(property)) {
                throw badRequest(
                        "Duplicate sort property is not allowed");
            }

            orders.add(new Sort.Order(direction, property));
        }

        if (!seenProperties.contains("id")) {
            orders.add(Sort.Order.asc("id"));
        }

        return Sort.by(orders);
    }

    private static ResponseStatusException badRequest(String message) {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, message);
    }
}
~~~

### 7.1. Why Validate Before Creating PageRequest?

`PageRequest` protects basic invariants such as non-negative page and size greater than 0. It knows nothing about the ceiling of 100, the 1-based `p` convention, or the application's `name` alias.

The resolver enforces policy first, then creates a valid Commons value.

The offset formula multiplies using `long` from the start. External page bounds are checked before conversion, so error detection does not rely on subtracting from an out-of-range number.

### 7.2. Why Not Query the Database Inside supportsParameter?

`supportsParameter` only needs to inspect parameter metadata. Querying data there causes unrelated cost and side effects during resolver selection.

Even inside `resolveArgument`, the example only converts input. Determining which books a user may view belongs to authorization and the application layer.

### 7.3. Why Append id to the End of Sort?

Multiple books can share the same `title` or `createdAt`. A secondary `id` criterion produces more deterministic ordering if `id` is unique within the dataset.

If the client already sent `order=id,desc`, the resolver preserves that choice and does not append a conflicting `id` order.

This is not a snapshot mechanism. When data changes between requests, offset pagination can still observe shifting items.

### 7.4. Strict Syntax Is an Intentional Choice

The example does not trim strings, does not accept plus signs, and only accepts lowercase directions. Values like `limit= 25` or `order=name,ASC` are rejected.

An application may choose a more lenient syntax, but must update the parser alongside documentation and tests accordingly.

The three-rule limit applies to `order` inputs. When the client omits `id`, the resolver can append a secondary `id` criterion to the effective result.

## 8. Registering Properly in the MVC Chain

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.method.support.HandlerMethodArgumentResolver;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration(proxyBeanMethods = false)
class CatalogWebConfiguration implements WebMvcConfigurer {

    @Override
    public void addArgumentResolvers(
            List<HandlerMethodArgumentResolver> resolvers) {

        resolvers.add(new CatalogPageResolver());
    }
}
~~~

The example resolver has no dependencies so it can be instantiated directly in configuration. If it needs a policy object or a pure mapping service, inject that dependency and register the proper instance.

Simply annotating a resolver with `@Component` does not mean every MVC configuration will automatically add it to the argument resolver list.

In a Boot application, do not add `@EnableWebMvc` just to register this resolver. That annotation affects MVC configuration ownership and can alter auto-configuration beyond the intended goal. `WebMvcConfigurer` is the extension point to use in the example.

A specialized resolver does not need to compete for priority with the standard pageable resolver, because the input type is `CatalogPage`. If another part of the project also has a resolver supporting this type, still verify the actual chain.

## 9. Controller Acts as Coordinator

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record BookRow(Long id, String title, Instant createdAt) {
}

interface CatalogSearchService {
    Slice<BookRow> find(Pageable pageable);
}

record CatalogSlice<T>(
        List<T> content,
        long page,
        int size,
        int numberOfElements,
        boolean hasNext) {

    static <T> CatalogSlice<T> from(Slice<T> result) {
        return new CatalogSlice<>(
                result.getContent(),
                (long) result.getNumber() + 1L,
                result.getSize(),
                result.getNumberOfElements(),
                result.hasNext());
    }
}

@RestController
@RequestMapping("/catalog/books")
class CatalogBookController {

    private final CatalogSearchService service;

    CatalogBookController(CatalogSearchService service) {
        this.service = service;
    }

    @GetMapping
    CatalogSlice<BookRow> list(
            @CatalogPaging CatalogPage paging) {

        return CatalogSlice.from(
                service.find(paging.pageable()));
    }
}
~~~

`CatalogSearchService` is an application-defined contract; an implementation using a repository or template appropriate for the store is required.

The example chooses `Slice` because it only needs to know whether more data follows, without exposing total element counts. Do not add `totalElements` by guessing from page size.

Indexes in `Pageable` and `Slice` are 0-based. The DTO converts to a 1-based public index exactly once when creating the response.

The controller does not duplicate the parser. Invalid requests are rejected before calling the service; business rules such as catalog scope or read permissions are still handled by the application layer.

## 10. If Keeping the Pageable Signature Is Required

Some projects want controllers to continue accepting:

~~~java
@GetMapping("/books")
Object list(@ApplicationPaging Pageable pageable) {
    return null;
}
~~~

This is a different design, not the annotation implemented above.

If writing a resolver for the combination of an annotation and `Pageable`, the standard resolver may also support the same parameter by type `Pageable`. Then you must resolve:

1. Which resolver appears earlier in the actual chain.
2. Which annotation defines the policy scope.
3. Which resolver endpoints without the annotation go through.
4. Whether defaults and qualifiers are still preserved.
5. Tests proving the application resolver is chosen.

Do not treat `@Order` on the resolver class itself as sufficient guarantee that it gets the desired order in every registration mechanism. How configurers add resolvers and the final ordering in the handler adapter determine behavior.

If you want to replace the standard resolver entirely, use the Spring Data Web configuration extension point matching your version and active integrations. In particular, applications using pagination links or Spring HATEOAS must keep parameter parsing and link generation consistent.

In most cases with a dedicated contract for an endpoint group, a specialized wrapper type avoids that competition and makes the policy visible directly in the signature.

## 11. Separating HTTP Policy from Business Logic and Security

A resolver can validate syntax and input bounds, but should not become a dumping ground for all logic.

| Rule | Appropriate place |
| --- | --- |
| Do query parameters have the right names | HTTP/resolver boundary |
| Do `p` and `limit` have valid syntax and range | Resolver or contract parser |
| Which sort aliases are permitted | Endpoint or endpoint-group policy |
| Which tenant may the user access | Authorization and application layer |
| Does the query support that `Sort` | Storage module query implementation |
| Indexes, timeouts, execution plans | Store design and configuration |
| Batch limits for background jobs | Application layer of that call path |

Do not take `tenantId` from the query and treat it as proof that the user is allowed to access that tenant.

A sort allowlist restricts the contract and supported queries. It does not replace parameter binding or injection defenses on the query path.

Similarly, a small limit does not guarantee every query is cheap. Deep offsets, joins, filters, and how the store produces results can dominate cost.

If a service is called from both HTTP and background jobs, necessary business constraints must live in the shared layer. Resolvers only guard HTTP paths configured through them.

## 12. Error Design and Consistency

`ResponseStatusException` in the example represents HTTP 400. The error body depends on the application's exception handling mechanism; do not assume `reason` is always serialized into a specific field.

For APIs needing a stable format, use a dedicated policy exception and `@RestControllerAdvice` to map to a uniform error structure.

An error contract should help clients distinguish:

- Invalid numeric syntax.
- Out-of-bounds values.
- Repeated parameters.
- Unsupported sort names.
- Duplicate sort properties.
- Exceeding page depth limits.

Do not return stack traces or query infrastructure details to clients just to explain an input error.

Success metadata must also reflect the applied policy. If code adds `id` to `Sort` or converts `p` to an internal index, downstream layers must receive normalized values; the response should not contradict how pagination actually ran.

When renaming parameters or changing indexing conventions in an API that already has clients, treat it as a breaking HTTP contract change. Version or provide an appropriate migration path instead of changing silently.

## 13. Testing the Resolver and HTTP Path

### 13.1. Testing Support Scope

| Controller parameter | Example resolver `supportsParameter` |
| --- | --- |
| `@CatalogPaging CatalogPage` | true |
| `CatalogPage` without annotation | false |
| `@CatalogPaging Pageable` | false |
| Standard `Pageable` | false |
| Standard `String` | false |

Returning `false` for an invalid combination does not mean the application will always produce an intuitive configuration error. Check endpoint signatures to avoid misplaced annotations.

### 13.2. Testing Generated Values

| Query | Result to verify |
| --- | --- |
| No parameters | Internal page 0, size 25, sort `createdAt DESC` and `id ASC` |
| `p=2&limit=25` | Internal page 1, offset 25 |
| `order=name,asc` | `title ASC`, then `id ASC` |
| `order=id,desc` | `id DESC`, without extra `id ASC` |
| `order=name,asc&order=created,desc` | Preserves order of both rules and appends `id ASC` |

A direct resolver test can build a request as follows:

~~~java
MockHttpServletRequest servletRequest =
        new MockHttpServletRequest();
servletRequest.addParameter("p", "2");
servletRequest.addParameter("limit", "25");

CatalogPage resolved = new CatalogPageResolver().resolveArgument(
        methodParameter,
        null,
        new ServletWebRequest(servletRequest),
        null);

assertEquals(1, resolved.pageable().getPageNumber());
assertEquals(25, resolved.pageable().getPageSize());
assertEquals(25L, resolved.pageable().getOffset());
~~~

The snippet assumes `methodParameter` represents `@CatalogPaging CatalogPage`, along with imports from Spring Test, Spring Web, and an assertion library. It illustrates testing the parser and resulting values; it does not prove MVC configuration has registered the resolver.

### 13.3. Testing HTTP 400 Branches

| Query | Rejection reason |
| --- | --- |
| `p=0` or `p=-1` | Outside positive `p` domain |
| `p=abc` or `p=` | Syntax error |
| `p=2147483648` | Exceeds `int` range |
| `p=10002` | Exceeds external page ceiling |
| `p=2001&limit=100` | Offset 200,000 exceeds limit |
| `limit=0` or `limit=101` | Size out of bounds |
| `p=1&p=2` | `p` appears multiple times |
| `order=price,asc` | Sort outside allowlist |
| `order=name,ASC` | Direction does not match chosen syntax |
| `order=name` | Missing direction |
| `order=name,asc&order=name,desc` | Duplicate property |
| Four `order` values | Exceeds input rule limit |
| `page=1` | Parameter name outside catalog contract |

With MockMvc properly configured with controller and resolver:

~~~java
mockMvc.perform(get("/catalog/books")
        .param("limit", "101"))
    .andExpect(status().isBadRequest());

verifyNoInteractions(service);
~~~

The snippet assumes a clean mock service at the start of the test and corresponding static imports. The key point is proving the service is never called when input is invalid.

### 13.4. Testing Real Wiring

You can use a standalone test with:

~~~java
MockMvcBuilders.standaloneSetup(controller)
    .setCustomArgumentResolvers(new CatalogPageResolver())
    .build();
~~~

This tests the controller and resolver provided in the test, but does not prove the application's configuration class was scanned.

Additional MVC tests with the appropriate application context are needed to verify:

- The resolver is registered via real configuration.
- Catalog endpoints receive the right policy.
- Standard `Pageable` endpoints still work under standard configuration.
- Exceptions are mapped to the published error format.
- Response indexes and navigation links match the public convention.

Do not use a test calling `resolveArgument` directly to conclude resolver ordering or auto-configuration is correct.

## 14. Common Implementation Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Only creating a resolver bean | MVC may not use it | Register via appropriate MVC configuration |
| `supportsParameter` accepts any `Pageable` | Policy leaks to unintended endpoints | Scope by annotation/type or deliberate replacement config |
| Assuming `maxPageSize` always returns 400 | Contract differs from fallback/capping behavior | Write raw input validation when strictness is needed |
| Customizing pageable while forgetting sort | Parameter names and policies fall out of sync | Configure and verify both |
| Enabling `@EnableWebMvc` just to add a resolver | May alter Boot config more broadly than intended | Use the `WebMvcConfigurer` extension point |
| Storing request data in mutable fields | Concurrent requests can interfere with each other | Use local variables and immutable policy |
| Querying the database in `supportsParameter` | Resolver selection causes unnecessary I/O | Only inspect parameter metadata |
| Accepting any sort name directly | Unsupported queries or exposing internal structure | Use an allowlist and mapping |
| Converting 1-based index twice | Fetches the wrong data window | Convert in one single place |
| Only testing the parser | Misses MVC wiring bugs | Also test the HTTP path with context |

## 15. Practice Exercises

1. Identify an existing pagination contract and list which parts can be handled by the standard resolver.
2. Configure defaults and size cap via properties or a customizer, avoiding overlapping declarations.
3. Design an endpoint group with a bespoke policy using a dedicated annotation and parameter type.
4. Map at least two public sort names to domain properties.
5. Reject invalid numbers, repeated parameters, unsupported sorts, and excessive offsets before calling the service.
6. Keep the controller purely coordinating and return metadata consistent with the indexing convention.
7. Test `supportsParameter` scope, resolved values, and MVC wiring.
8. Explain which rules must still be enforced at the application layer and storage module.

The practice is complete when the resolver becomes a clear conversion boundary: **the HTTP contract is applied with defined scope**, **invalid input produces deterministic outcomes**, and **Spring Data Commons abstractions are passed down to the query layer with the right semantics**.
