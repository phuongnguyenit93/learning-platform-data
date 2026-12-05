# Pagination JSON or HTTP binding differences after a version upgrade

## 1. The same repository can still have a changed HTTP contract

In the **Errors and diagnostics** chapter of **SPRING_DATA_COMMONS**, a post-upgrade regression can appear at the web layer even while repository queries still run fine.

For example:

- Clients no longer find `totalElements` at the old path.
- The same `page=1` makes the server return a different slice of data.
- `size` no longer has the previous default value.
- `Sort` is parsed differently due to parameter syntax.
- A `PathVariable` no longer converts into a domain object.
- Responses gain extra internal metadata or switch to a linked representation.

Separate the two directions of transformation:

~~~text
HTTP request
  → Argument resolver / conversion
    → Pageable, Sort, ID, or domain object
      → Service and repository
        → Page, Slice, or domain result
          → Message converter / JSON serialization
            → HTTP response
~~~

An input binding change must not be patched in the serializer. A JSON layout change must not be patched by altering queries if queries already return the right data.

The goal of this lesson is to locate the boundary of change, restore the contract to preserve, and verify with concrete requests and responses.

## 2. Classify symptoms before fixing

| Symptom | Layer to inspect first |
| --- | --- |
| Records are right, yet JSON metadata changed | Pagination result serialization |
| Same URI returns a different page of data | Binding of `page`, `size`, `sort`, and numbering convention |
| Previously accepted request now fails | Conversion, argument resolver, validation |
| Field missing at old JSON path | DTO, naming strategy, module, or representation |
| `_links` or a different embedded shape appears | HATEOAS and content negotiation |
| URL ID fails to convert to entity | `DomainClassConverter`, repository discovery, ID conversion |
| Only one controller behaves differently | Local annotations/defaults or resolver configuration |
| Slice test differs from running application | Different context, auto-configuration, or loaded beans |

Do not start by assuming "Spring Data changed the query." First compare the bound parameters and the objects returned by the service.

A useful check should answer:

~~~text
Is the request identical?
Are the post-binding values identical?
Is the business result identical?
Are the JSON and media type identical?
~~~

## 3. `Page` is a Java abstraction, not automatically a fixed JSON schema

`Page` describes paginated content and metadata such as page number, page size, total elements, and total pages. An implementation such as `PageImpl` also has structure and accessors serving a Java API.

If a controller returns `Page` or `PageImpl` directly, the JSON can depend on:

- The actual implementation class.
- The library version.
- Registered JSON modules.
- Naming strategy, mixins, or custom serializers.
- Web and message converter configuration.
- HATEOAS mechanisms, if present.

Details such as `pageable`, `sort`, `first`, `last`, or `empty` should not automatically be treated as a stable public contract just because they once appeared in responses.

### Example of differing metadata placement

Two illustrative responses can express the same result with different schemas:

~~~json
{
  "content": [],
  "number": 0,
  "size": 20,
  "totalElements": 0,
  "totalPages": 0
}
~~~

~~~json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 0,
    "totalPages": 0
  }
}
~~~

This illustrates a structural difference, not a claim that every version upgrade automatically switches from the first form to the second.

If the client reads `response.totalElements` while the server returns `response.page.totalElements`, a working repository still cannot prevent client-side failures.

Changing JSON field ordering also differs from renaming or moving fields. Do not use raw JSON string comparisons to decide whether a contract-breaking change occurred.

## 4. Choose a pagination representation intentionally

There are three common approaches:

| Approach | Meaning | What to control |
| --- | --- | --- |
| Returning `Page` directly | Depends on active serialization mechanism | Actual structure and contract stability |
| Using a Spring Data-supported representation | Decouples responses from many `PageImpl` details | API availability in the active version and configuration |
| Application-owned DTO | Application explicitly defines fields and conventions | Mapping, documentation, and contract tests |

### Spring Data's DTO representation

In supported versions, Spring Data provides `PagedModel` in package `org.springframework.data.web` and serialization mode `VIA_DTO`.

A configuration option looks like:

~~~java
import org.springframework.data.web.config.EnableSpringDataWebSupport;
import org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode;

@EnableSpringDataWebSupport(
        pageSerializationMode = PageSerializationMode.VIA_DTO)
class DataWebConfiguration {
}
~~~

Use the API present in the project's actual version. Do not copy this annotation into every application without checking how web infrastructure is configured.

When an environment already uses auto-configuration, adding explicit web configuration can affect active beans or customizers. Inspect the context after the change.

Another option in supported versions is returning `PagedModel` explicitly:

~~~java
return new org.springframework.data.web.PagedModel<>(page);
~~~

This representation avoids coupling clients directly to many internal details of `PageImpl`. Even so, contract tests are still needed for the schema the application chooses to expose.

### Distinguish the two `PagedModel` classes

`org.springframework.data.web.PagedModel` and `org.springframework.hateoas.PagedModel` are not the same type.

HATEOAS representations can include links and different structure depending on media type and assembler. Do not swap imports just to make code compile without inspecting the response.

Check both `Content-Type` and `Accept`. Plain JSON and HAL are not interchangeable responses without client changes.

## 5. Application DTOs clarify the contract

Example where the application chooses a schema with `content` and `page`:

~~~java
import java.util.List;
import org.springframework.data.domain.Page;

public record PageResponse<T>(
        List<T> content,
        PageMetadata page) {

    public static <T> PageResponse<T> from(Page<T> source) {
        return new PageResponse<>(
                List.copyOf(source.getContent()),
                new PageMetadata(
                        source.getNumber(),
                        source.getSize(),
                        source.getTotalElements(),
                        source.getTotalPages()));
    }

    public record PageMetadata(
            int number,
            int size,
            long totalElements,
            int totalPages) {
    }
}
~~~

This example uses Java 17 and a JSON serializer configured for records. The application contract must define clearly:

- `number` is the 0-based internal page index in this example.
- `size` is the requested page size, not the actual element count on the last page.
- `totalElements` is the total matching the query criteria.
- `totalPages` is the metadata taken from `Page`.
- `content` holds the business DTOs.

If an older API also promised `sort`, `first`, `last`, or links, the new DTO must preserve or replace them according to a compatibility plan. The DTO above does not automatically retain every field previously exposed by `PageImpl`.

Nor should you take a `PageResponse` with `totalElements` and fill in a fake value when the service only returns a `Slice`. If no total exists under the contract, expose a matching response instead of making metadata look complete while wrong.

## 6. Controller example with clear boundaries

Business DTO:

~~~java
import java.math.BigDecimal;

public record InvoiceDto(
        Long id,
        String invoiceNumber,
        BigDecimal total) {
}
~~~

Application service:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface InvoiceQueryService {
    Page<InvoiceDto> find(String tenantId, Pageable pageable);
}
~~~

Controller:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/invoices")
public class InvoiceController {

    private final InvoiceQueryService invoices;

    public InvoiceController(InvoiceQueryService invoices) {
        this.invoices = invoices;
    }

    @GetMapping
    public PageResponse<InvoiceDto> list(
            @RequestParam("tenantId") String tenantId,
            @PageableDefault(
                    size = 20,
                    sort = {"createdAt", "id"},
                    direction = Sort.Direction.DESC)
            Pageable pageable) {

        return PageResponse.from(invoices.find(tenantId, pageable));
    }
}
~~~

This controller separates two contracts:

~~~text
Argument resolver is responsible for HTTP → Pageable.
PageResponse is responsible for Page → public response.
~~~

Even so, default annotations do not replace full resolver configuration, page-size caps, or product validation rules. Those parts must still be specified and tested.

## 7. `Pageable` binding: the same `page` string can mean different things

Spring Data Web infrastructure typically uses parameters such as `page`, `size`, and `sort` according to configuration. Parameter names, prefixes, delimiters, fallbacks, and limits can all be customized.

A common source of errors is 0-based vs. 1-based numbering conventions.

### 0-based input

~~~text
HTTP page=0 → Pageable.getPageNumber() = 0.
HTTP page=1 → Pageable.getPageNumber() = 1.
~~~

### 1-based input when configured that way

~~~text
HTTP page=1 → Pageable.getPageNumber() = 0.
HTTP page=2 → Pageable.getPageNumber() = 1.
~~~

Input convention does not automatically change `Page`'s internal numbering. If the response wants 1-based page numbers, the response adapter must convert per contract and verify it does not add 1 twice.

### Post-upgrade symptom

Previously the application had a customizer enabling one-indexed input. After upgrading, the customizer is no longer loaded due to context or configuration changes.

The same `page=1` can shift from the first page to the second page. JSON serialization may not have changed at all.

The check is to inspect `Pageable` after binding, not only the URI and final response.

Do not assume every page-numbering shift comes from a new framework default. An old configuration may simply no longer be active.

## 8. Defaults, fallbacks, max size, and invalid input

Multiple configuration sources can affect `Pageable` at once:

- Method-level annotations such as `PageableDefault`.
- Resolver fallbacks.
- Parameter names and prefixes.
- One-indexed configuration.
- Page size limits.
- Customizer beans.
- Auto-configuration mechanisms.
- Custom resolvers.

Know which source takes effect for the specific controller.

| Request | Question to answer |
| --- | --- |
| Neither `page` nor `size` passed | What are the actual defaults? |
| Only `size` passed | Where do `page` and `sort` come from? |
| `size` exceeds limit | Is it capped, fallen back, or rejected per policy? |
| Negative or non-numeric `page` | How does the resolver handle it and what status does the app return? |
| `size` equals `0` | Is it valid, and what validates it? |
| Multiple `Pageable` parameters | How are parameter names disambiguated? |

Do not assume every invalid input automatically returns HTTP 400. Resolvers and validation may normalize, fall back, or reject depending on configuration.

If the API requires explicitly rejecting a value range, design checks at the right HTTP boundary. An internal resolver cap does not automatically equate to the error schema clients expect.

### Avoid testing the wrong binding path

A method taking `RequestParam int page` uses a different conversion path from a method taking `Pageable`. A test result on one does not represent the other.

## 9. `Sort` binding requires preserving parameter structure

An illustrative request:

~~~text
/invoices?tenantId=t-1&page=0&size=20
&sort=createdAt,desc
&sort=id,asc
~~~

In configurations supporting that syntax, each `sort` parameter expresses one criterion. Do not treat every way of merging multiple properties and directions into one string as equivalent.

Check:

- Received property name.
- Direction of each property.
- Order of `Sort.Order` entries.
- Delimiter and parameter name.
- Default sort when no `sort` request parameter is sent.
- Behavior when an explicit `sort` request parameter is present.

For instance, renaming a JSON field from `createdAt` to `created_at` does not make the repository understand `created_at` as a valid domain property.

Public sort names and domain properties need a clear contract. If the API uses aliases, a translation layer must perform that mapping rather than expecting the serializer to rename parameters backward for the resolver.

Explicit queries or native queries also have module-specific sorting rules. Test the real query path once HTTP binding is right.

## 10. Multiple `Pageable` parameters and qualifiers

If a controller accepts multiple sets of pagination parameters, qualifiers can distinguish them:

~~~java
public Response list(
        @Qualifier("invoices") Pageable invoicePage,
        @Qualifier("customers") Pageable customerPage) {
    // ...
}
~~~

`Qualifier` here is Spring beans' annotation. With a matching delimiter configuration, parameter names can take the form:

~~~text
invoices_page
invoices_size
customers_page
customers_size
~~~

Exact names depend on configuration. Do not infer prefixes or delimiters from a single example alone.

After an upgrade, if a custom resolver is no longer registered, prefixed parameters may stop being processed as before or fall back to defaults. Tests must send requests with multiple parameter sets and inspect each `Pageable` separately.

Also use the resolver/customizer mechanism matching the application's MVC or WebFlux stack. An MVC configuration does not automatically affect reactive resolvers.

## 11. `DomainClassConverter` is another binding path

Spring Data Web can convert a URL value into a domain object when enabled and backed by a suitable repository.

For example:

~~~java
@GetMapping("/{id}")
public InvoiceDto detail(
        @PathVariable("id") Invoice invoice) {
    return toDto(invoice);
}
~~~

The processing path can include:

~~~text
ID string in URL
  → Conversion to ID type
    → Repository looks up object
      → Bind to controller parameter
~~~

If this path changes after an upgrade, check:

- Is web support infrastructure loaded?
- Is the repository discovered and eligible for the conversion mechanism?
- Conversion from `String` to the ID type.
- Domain and ID types of the repository.
- Active resolver and exception handler.
- Whether the record actually exists.

In this discovery mechanism, a matching CRUD repository is one factor to verify; an interface merely extending `Repository` does not guarantee every conversion integration applies.

### Distinguish malformed IDs from missing records

These two situations differ:

~~~text
ID cannot be converted to the required type.
ID is valid, yet no entity was found.
~~~

Actual status codes and error bodies depend on the resolver and application error handling. Do not assume both cases automatically turn into the exact same 404.

If strict control over the contract is needed, accept the ID explicitly and let the service handle lookup and errors per application rules.

Switching to explicit IDs is a binding design change, not a pagination JSON fix.

## 12. Diagnostic workflow before and after an upgrade

### Step 1: Fix the request and data

Keep the exact URI, query parameters, `Accept` header, and deterministically ordered data. If data changes, you cannot attribute content differences solely to binding.

### Step 2: Record old and new responses

Compare:

~~~text
HTTP status.
Content-Type.
JSON structure and data types.
Metadata paths.
Element counts and IDs inside content.
Links or embedded structures, if any.
~~~

Do not compare only `content` items while ignoring metadata consumed by clients.

### Step 3: Inspect bound values

Check `pageNumber`, `pageSize`, and each `Sort.Order` right at the service boundary.

If those already differ, focus on resolvers/configuration before touching queries.

### Step 4: Compare service output before serialization

If `Page` already has the right content, total elements, and page count, yet HTTP JSON differs, focus on DTOs, serializers, modules, and media types.

If the service already received the wrong `Pageable` or returned wrong data, the serializer is not the root cause.

### Step 5: Check active configuration

Verify versions and loading of Spring Data Web, JSON modules, `ObjectMapper`, HATEOAS, and customizers.

A manually constructed `ObjectMapper` can differ from an auto-configured bean. Manual configuration can also cause auto-configuration to back off compared to before.

### Step 6: Decide the contract to preserve

Decide whether to preserve the old schema, adopt the new representation, or offer a new API version. Do not leave clients guessing from internal implementations.

### Step 7: Add tests at the exact boundary of change

Keep HTTP tests with a context reflecting real configuration, alongside repository integration tests when query verification is needed.

## 13. Test binding and JSON in the same request

The following example assumes an MVC test environment with `MockMvc`, the real controller, the web/JSON configuration under test, and a mocked `InvoiceQueryService` registered via a mechanism appropriate for the project version.

The service is mocked to isolate the HTTP contract; this test does not verify database queries.

~~~java
@Test
void bindsPageAndSortAndReturnsTheChosenSchema() throws Exception {
    InvoiceDto first =
            new InvoiceDto(101L, "INV-101", new BigDecimal("100.00"));
    InvoiceDto second =
            new InvoiceDto(102L, "INV-102", new BigDecimal("200.00"));

    when(invoices.find(eq("tenant-1"), any(Pageable.class)))
            .thenAnswer(invocation -> {
                Pageable bound = invocation.getArgument(1);
                return new PageImpl<>(
                        List.of(first, second), bound, 3);
            });

    mockMvc.perform(get("/invoices")
                    .param("tenantId", "tenant-1")
                    .param("page", "0")
                    .param("size", "2")
                    .param("sort", "createdAt,desc", "id,asc")
                    .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(2))
            .andExpect(jsonPath("$.content[0].id").value(101))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.size").value(2))
            .andExpect(jsonPath("$.page.totalElements").value(3))
            .andExpect(jsonPath("$.page.totalPages").value(2));

    ArgumentCaptor<Pageable> captor =
            ArgumentCaptor.forClass(Pageable.class);

    verify(invoices).find(eq("tenant-1"), captor.capture());

    Pageable bound = captor.getValue();
    assertThat(bound.getPageNumber()).isZero();
    assertThat(bound.getPageSize()).isEqualTo(2);

    assertThat(bound.getSort().stream().toList()).containsExactly(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id"));
}
~~~

This test uses JUnit Jupiter, Mockito, AssertJ, and corresponding `MockMvc` APIs. The illustrative setup expects 0-based input; if the product uses 1-based input, adjust both the request and assertions to match that contract.

Asserting the service argument catches binding bugs even when the response happens to look right.

Do not build a controller test using default resolvers different from the application and treat it as proof that production configuration is valid.

## 14. Contract test matrix to maintain across upgrades

| Case | What to verify |
| --- | --- |
| No `page`/`size`/`sort` | Defaults and fallbacks |
| Explicit first page | 0-based or 1-based convention |
| Next page | Conversion without off-by-one shift |
| Partial last page | `size` differs from `content` element count by definition |
| Empty results | Metadata schema matches contract |
| Out-of-range page | Status, content, and metadata per policy |
| Multiple `sort` parameters | Properties, directions, and order |
| `size` exceeding limit | Capped or rejected per rules |
| Invalid input type | Status and error schema |
| Multiple `Pageable`s | Correct prefix/qualifier |
| Different `Accept` headers | Representation and `Content-Type` |
| `DomainClassConverter` | Malformed ID vs. nonexistent entity |
| Custom JSON naming/modules | Fields unchanged unintentionally |

JSONPath or structural assertions are usually better than locking field ordering in raw JSON strings.

If using response snapshots, keep fixtures stable and review snapshot diffs against intentional contract changes. Never blindly regenerate all snapshots just to turn tests green.

## 15. Choose fixes by layer

| Cause | Handling direction |
| --- | --- |
| JSON changed due to `PageImpl` changes | Choose an explicit representation/DTO and test it |
| Client expects old metadata path | Keep a compatibility adapter or migrate clients per plan |
| One-indexed config lost effect | Restore the right resolver/customizer and test |
| Different fallback/default | Configure explicitly in the proper scope |
| Invalid `sort` parameter syntax | Fix parameter contract and test multiple criteria |
| JSON naming used mistakenly as sort property | Map HTTP aliases to domain properties explicitly |
| Different HATEOAS or media type | Configure representation and content negotiation intentionally |
| `ObjectMapper` differs from expected config | Align modules/serializers with the real bean in use |
| `DomainClassConverter` stopped working | Fix web support, discovery, or accept explicit IDs |
| Test context differs from application | Load configuration matching the boundary being verified |

Do not alter query lookup strategy, entity mapping, or indexes if evidence shows the change lies purely in HTTP serialization.

Do not enable a global serializer or annotation just to fix one endpoint without reviewing its impact on other endpoints also returning `Page`.

## 16. Conclusions to avoid

- "Upgrading Spring Data automatically changes every `Page` response to the same shape."
- "Enabling 1-based input automatically makes JSON `number` 1-based too."
- "`PageableDefault` guarantees every invalid input is rejected."
- "JSON field names can always be used as `Sort` properties."
- "Two `PagedModel` classes with the same simple name are the same representation."
- "Green repository tests mean HTTP binding is also right."
- "`MockMvc` tests with a mocked service prove the database paginated properly."
- "If a domain object fails to bind, the record definitely does not exist."
- "A different field order in JSON means the schema changed."

Draw conclusions from the actual request, post-binding values, business results, and responses produced by the running configuration.

## 17. Practice exercises

1. Capture a pagination request containing `page`, `size`, and two sort criteria.
2. Inspect the `Pageable` received by the service before and after a configuration change.
3. Choose an explicit response schema and define both input and output page numbering conventions.
4. Write JSON metadata tests rather than relying on `PageImpl` internals.
5. Test missing parameters, invalid inputs, and sizes exceeding limits.
6. If using HATEOAS, test corresponding `Accept` and `Content-Type` headers.
7. If using domain binding, distinguish malformed IDs from nonexistent entities.
8. Describe how to maintain compatibility for clients using the old contract.

Diagnosing post-upgrade changes requires tracking inbound HTTP binding and outbound JSON serialization separately. Once binding, representation, and public contracts are clearly defined, you can fix the exact layer and prevent regressions with contract tests.
