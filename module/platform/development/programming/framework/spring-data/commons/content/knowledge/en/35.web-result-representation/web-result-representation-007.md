# SlicedResourcesAssembler and SlicedModel for Slice Where Supported

A screen with a "Load more" button typically needs to know whether more data follows, without needing to know how many total elements or total pages exist across the entire result set. If a repository returns `Slice<T>`, the HTTP representation should preserve that exact level of information instead of fabricating a total count to make the response look like a `Page<T>`.

In the **Web Result Representation** chapter of **Spring Data Commons**, this lesson presents how to transform a `Slice` result into a web resource with content, metadata, and navigation links. In supporting version sets, `SlicedResourcesAssembler` and the `SlicedModel` model handle slice representation in the Spring Data Web and Spring HATEOAS ecosystem. Query capabilities, projections, how extra records are probed, and actual pagination mechanics still depend on the storage module.

## 1. What Does Slice Express?

`Slice<T>` provides the content of a slice of results along with navigation information, such as:

```java
slice.getContent();
slice.getNumber();
slice.getSize();
slice.getNumberOfElements();
slice.hasNext();
slice.hasPrevious();
slice.isFirst();
slice.isLast();
```

Unlike `Page<T>`, the `Slice<T>` contract does not require providing `getTotalElements()` or `getTotalPages()`.

| Need | Slice | Page |
|---|---|---|
| Current content | Yes | Yes |
| Position and size per Pageable | Yes | Yes |
| Know if a next slice exists | Yes | Yes |
| Total elements in result set | Not part of contract | Yes |
| Total number of pages | Not part of contract | Yes |

`Page` extends `Slice`'s capabilities. However, a result only known as a `Slice` does not inherently have a reliable total count to expose.

Distinguish `getSize()` from `getNumberOfElements()`: the requested size may be 20, while the last slice contains only 3 elements. Do not use the current element count as the total of the entire query.

## 2. Roles of the Assembler and Model

A processing pipeline can be organized as follows:

```text
Request with filters and Pageable
    → service checks business scope
    → store-module repository returns Slice
    → map each element to public DTO
    → SlicedResourcesAssembler builds resource representation
    → media type serializer produces HTTP response
```

Components carry distinct responsibilities:

| Component | Responsibility |
|---|---|
| Repository | Executes scoped queries and returns a genuine Slice result |
| Service | Enforces permissions, tenant, transactions, and transforms content as needed |
| Element assembler | Builds the representation and links for a single element |
| `SlicedResourcesAssembler` | Converts Slice into a resource model with corresponding navigation |
| `SlicedModel` | Holds the slice representation at the web/hypermedia layer per supporting library |
| HTTP serializer | Encodes the model according to the active media type and configuration |

The assembler does not re-run queries to find totals, authenticate users, or make a backend without pagination support suddenly handle every page operation.

Nor is the model a repository. Using a web model type does not change drivers, query statements, or derived query capabilities.

## 3. Support Conditions Must Be Verified First

Do not assume every version of Spring Data Commons or Spring HATEOAS has identical classes and overloads for slices.

Confirm all of the following conditions in the real application:

1. The persistence module supports the `Slice`-returning query type the application needs.
2. The Spring Data Web version in use provides `SlicedResourcesAssembler` and its corresponding integration mechanism.
3. Spring HATEOAS and required web/serialization infrastructure are compatibly configured.
4. Controllers use resolvers and assemblers suited to the running web stack.
5. Media types and response schemas are published consistently with the chosen model.

The assembler examples below apply to **Spring MVC with a library set providing the corresponding APIs**. If your version does not yet provide the class or assembler resolution support, do not invent imaginary imports, cast from `Page`'s assembler, or mix incompatible library versions.

In applications with dependency management, upgrade across the managed bill of materials. If a slice assembler cannot yet be used, you can still define an application slice DTO; Section 11 illustrates this without fabricating totals.

Do not assume an MVC example can be copied verbatim to WebFlux or a coroutine access path. Resolver registration, async return types, and link creation must match the respective stack.

## 4. The Repository Must Actually Return a Slice Result

An illustrative repository contract:

```java
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

interface ArticleReadRepository extends Repository<Article, Long> {

    Slice<Article> findByStatusAndTenantId(
            ArticleStatus status,
            UUID tenantId,
            Pageable pageable);
}
```

The example assumes `Article` has `status`, `tenantId`, and valid mappings, and the storage module supports derived queries with this return type. Application domain types might include:

```java
enum ArticleStatus {
    DRAFT,
    PUBLISHED,
    ARCHIVED
}

record ArticleSummary(Long id, String title) {
}
```

The service can transform content while preserving navigation semantics:

```java
Slice<Article> articles = repository.findByStatusAndTenantId(
        status,
        verifiedTenantId,
        pageable);

Slice<ArticleSummary> summaries = articles.map(article ->
        new ArticleSummary(article.getId(), article.getTitle()));
```

`verifiedTenantId` must come from the application's tenant resolution mechanism. Receiving a tenant ID from a request does not by itself prove permission to access that tenant.

This illustrates how to use the abstraction. Some modules have specific requirements or restrictions around pagination, queries, projections, and sorting. Do not treat the signature above as proof that every module executes it identically.

If using a projection returning `ArticleSummary` directly, verify that the module and query type support that projection. Mapping to DTOs and building a slice wrapper are two separate decisions.

## 5. Why Can Slice Avoid Total Count Queries?

A common strategy is requesting up to `size + 1` elements under the same filters and ordering:

```text
Public size: 20
Max probe elements: 21

If 21 elements found:
    return 20 elements
    hasNext = true

If at most 20 elements found:
    return found elements
    hasNext = false
```

This is a common strategy, not a mandatory specification for every driver or module. A backend may have its own continuation mechanism.

If implementing a custom repository fragment using the probing strategy, you can construct `SliceImpl` from the queried results:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

static <T> Slice<T> fromProbe(List<T> fetched, Pageable pageable) {
    if (pageable.isUnpaged()) {
        throw new IllegalArgumentException("This example requires a paged Pageable");
    }

    int size = pageable.getPageSize();
    boolean hasNext = fetched.size() > size;
    int visibleCount = Math.min(fetched.size(), size);

    List<T> visible = new ArrayList<>(fetched.subList(0, visibleCount));
    return new SliceImpl<>(visible, pageable, hasNext);
}
```

The function above only converts probe results into a slice. The preceding query must actually fetch data at the right offset/continuation point, in the right order, and sufficient to determine `hasNext`; it also needs an appropriate size cap.

Fetching exactly 20 elements and setting `hasNext = true` just because 20 came back is an unsupported inference: those 20 could be the very last elements. Conversely, never include the 21st probe element in `content` when the public contract specifies size 20.

## 6. Attaching an Element Assembler

With hypermedia, each element can be wrapped in `EntityModel` with its own detail link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class ArticleSummaryAssembler implements
        RepresentationModelAssembler<ArticleSummary, EntityModel<ArticleSummary>> {

    @Override
    public EntityModel<ArticleSummary> toModel(ArticleSummary article) {
        return EntityModel.of(
                article,
                Link.of("/api/articles/" + article.id()).withSelfRel());
    }
}
```

The example assumes a `Long` ID and a corresponding detail endpoint in the application. The link here is a relative URI for illustration. Applications should choose an appropriate URI construction approach when dealing with context paths, reverse proxies, or absolute link requirements.

An element assembler only builds representations. Do not add a repository query per element just to construct a link from an ID you already have; that can make cost scale with element count.

The presence of a link does not replace authorization checks on the target endpoint. Clients must still be authenticated and scope-checked when following links.

## 7. Using SlicedResourcesAssembler in a Controller

With slice assembler APIs and resolvers supported by the library set, a controller can look like:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.SlicedResourcesAssembler;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/articles")
class ArticleController {

    private final ArticleQueryService service;
    private final ArticleSummaryAssembler itemAssembler;

    ArticleController(
            ArticleQueryService service,
            ArticleSummaryAssembler itemAssembler) {
        this.service = service;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping(produces = "application/hal+json")
    RepresentationModel<?> list(
            @RequestParam(defaultValue = "PUBLISHED") ArticleStatus status,
            @PageableDefault(
                    size = 20,
                    sort = {"publishedAt", "id"},
                    direction = Sort.Direction.DESC)
            Pageable pageable,
            SlicedResourcesAssembler<ArticleSummary> assembler) {

        Slice<ArticleSummary> slice = service.findVisible(status, pageable);
        return assembler.toModel(slice, itemAssembler);
    }
}
```

`ArticleQueryService.findVisible(...)` is the example's business contract: it resolves tenant/access permissions, calls the right repository, and returns `Slice<ArticleSummary>`. The example assumes the domain has `publishedAt`, `id`, and that the module supports the chosen ordering.

`RepresentationModel<?>` is the supertype of hypermedia representations. The concrete result is built by the slice assembler according to the supporting version's API. When declaring `SlicedModel` directly in a project, use the exact type and generics provided by that Spring Data/Spring HATEOAS release.

Using the supertype in the signature does not make the schema disappear: the HTTP contract remains the representation produced by the assembler, model, media type, and serializer in use.

Declaring `produces = "application/hal+json"` must be paired with configured HAL infrastructure. Writing a media type on an annotation alone does not install libraries or register all required serialization modules.

## 8. SlicedModel Preserves Slice Navigation Semantics

The slice model must express current content and appropriate navigation without assuming a total count. When using hypermedia, clients should read relevant relations rather than inferring every URL from internal structure.

| Relation/concept | Semantics to establish |
|---|---|
| `self` | Current result resource, including necessary query context |
| `next` | Next slice when results indicate more data exists |
| `prev` | Previous slice when backward navigation applies |
| First page | Can be represented if supported by model/assembler and backend |
| Last page | Cannot be determined solely from a Slice lacking a total count |

A HAL representation **condensed to illustrate relations** might look like:

```json
{
  "_embedded": {
    "articles": [
      {"id": 101, "title": "Article A"},
      {"id": 102, "title": "Article B"}
    ]
  },
  "_links": {
    "self": {
      "href": "/api/articles?status=PUBLISHED&page=0&size=2"
    },
    "next": {
      "href": "/api/articles?status=PUBLISHED&page=1&size=2"
    }
  }
}
```

The example intentionally shows only content and links. Collection relation names, slice metadata, extra links, and full structure must follow your actual model, serializer, and configuration; do not treat this condensed JSON as a mandatory schema across all versions.

Do not add `totalElements` or `totalPages` just to pad fields in the response. If clients need an exact total, provide a separate query path and contract for it, or choose `Page` when appropriate.

## 9. Links Must Preserve Query Context

A pagination URL does not contain only `page` and `size`. It may also include:

```text
status=PUBLISHED
category=engineering
sort=publishedAt,desc
sort=id,desc
```

If `next` drops `status` or `category`, the client shifts to a different dataset. If a sort criterion is lost, ordering can change between reads.

Ensure links preserve filters, sorting, size, and parameter naming conventions used by the endpoint. When a custom base link is needed, use the link-building API supported by your assembler version rather than concatenating query strings uncontrollably.

Key points to watch:

- A query parameter like `sort` can appear multiple times; structures keeping only one value drop criteria.
- If requests use 1-based page numbers, HTTP links must follow that convention even when internal page numbers remain zero-based.
- When using qualifiers for multiple `Pageable` groups, configure assemblers/resolvers bound to the right group; do not assume `page` is always the parameter name to emit.
- Reverse proxies or context paths can affect public URIs clients must follow.
- A base link passed by the application must contain the published query context.

Do not promise that every custom filter is automatically preserved in every configuration. Inspect actual endpoint links and verify them against the API contract.

## 10. Casting Page to Slice at the Web Layer Does Not Make the Query Lighter

Because `Page` is also a `Slice`, the following code can hide a query decision:

```java
Slice<Article> slice = pagingRepository.findAll(pageable);
```

If `findAll(pageable)` actually returns `Page<Article>`, the repository still runs the query path of the `Page` contract. Assigning the result to a `Slice` variable does not undo total calculation work that already ran or may execute.

Similarly, using a slice assembler to represent a `Page` object only changes how results are exposed on the web. It does not reach back and alter the query.

If the goal is to avoid total count queries, select a repository method or fragment that genuinely returns a slice per module capabilities. Nor should you claim every `Page` always runs a separate count query: modules may optimize in some situations. What must be controlled is the contract and actual data access path.

The true relationship is:

```text
Want to change JSON:
    choose the appropriate web representation.

Want to change query work:
    choose the appropriate repository method and access strategy.
```

## 11. DTO Option When No Suitable Assembler Is Available

If your current version or infrastructure does not support a slice assembler, you can preserve the exact semantics with a custom DTO:

```java
import java.util.List;

import org.springframework.data.domain.Slice;

record SliceResponse<T>(List<T> content, SliceMetadata slice) {

    static <T> SliceResponse<T> from(Slice<T> source) {
        return new SliceResponse<>(
                List.copyOf(source.getContent()),
                new SliceMetadata(
                        source.getNumber(),
                        source.getSize(),
                        source.getNumberOfElements(),
                        source.hasNext(),
                        source.hasPrevious()));
    }
}

record SliceMetadata(
        int number,
        int size,
        int numberOfElements,
        boolean hasNext,
        boolean hasPrevious) {
}
```

The example uses Java records and assumes content contains no `null` elements to match `List.copyOf`. If the content contract allows `null`, choose appropriate validation or copying.

The controller can return:

```java
@GetMapping("/api/articles")
SliceResponse<ArticleSummary> list(Pageable pageable) {
    return SliceResponse.from(service.findVisible(ArticleStatus.PUBLISHED, pageable));
}
```

This is an alternative endpoint approach; do not register a duplicate mapping alongside the HAL example. The application-owned response might look like:

```json
{
  "content": [
    {"id": 101, "title": "Article A"},
    {"id": 102, "title": "Article B"}
  ],
  "slice": {
    "number": 0,
    "size": 2,
    "numberOfElements": 2,
    "hasNext": true,
    "hasPrevious": false
  }
}
```

This DTO does not automatically include hypermedia links. If the contract requires links, the application must construct them with the proper context or use appropriate hypermedia infrastructure.

Nor is this the committed default JSON of every `SlicedModel`. It is a custom schema whose field names and policies are maintained by the application.

Do not use `new PageImpl<>(content, pageable, content.size())` to turn a slice into a page just because an older assembler demands `Page`. Current content length is not the total count, so doing that produces wrong metadata and navigation links.

## 12. Slice Is Not Automatically a Cursor or Snapshot

A `Slice` accepting `Pageable` can still be offset-based depending on the module. Lacking a total count does not automatically turn it into keyset pagination or cursor pagination.

Suppose ordering is `publishedAt DESC, id DESC`. The `id` tie-breaker makes ordering more deterministic when records share the same timestamp, yet new records can still be inserted ahead of the read slice. The next offset can shift.

If avoiding drift or reading large datasets via a continuation key is required, consider scrolling/cursors per module capabilities and design the corresponding contract. Do not stuff a cursor into the `page` parameter and expect `SlicedResourcesAssembler` to understand it.

Similarly, `hasNext = true` reflects the current query result. When the client follows the link later, data may have changed; there is no guarantee the next slice still holds the exact items from the earlier point in time.

The assembler does not provide snapshots or transactions spanning multiple HTTP requests. If business logic needs snapshots, implement an appropriate read and snapshot-identification mechanism.

## 13. Keeping Filters and Permissions Inside Queries

A common mistake is querying a wide slice and filtering out unauthorized records in memory:

```java
// Pattern whose design needs review.
var visible = source.getContent().stream()
        .filter(accessPolicy::canRead)
        .toList();
```

If you then keep `hasNext` and metadata from `source`, responses can have underfilled pages, empty slices, or navigation that fails to reflect the dataset the user is allowed to see.

Push tenant, status, and permission conditions into the query or appropriate data access mechanism whenever possible. If business rules force post-query filtering, redesign the strategy for gathering sufficient content and determining navigation; do not simply swap `content` and keep old metadata.

`Slice.map(...)` is an element-by-element transformation suited when one source element produces one target element. It is no substitute for filtering that changes the result set.

If a target link requires specific permissions, the target endpoint must still enforce them. Hypermedia models can guide clients, but they are not the authority granting access.

## 14. Empty Pages and Last Slices

Distinguish the following situations:

| Situation | Content | Semantics |
|---|---|---|
| No data within query scope | Empty | No current content, no inherent total count |
| Last slice with only a few elements | Fewer than size | Result indicates no further slice follows |
| Slice filled to size yet no probe element left | Full size | Can still be the last slice |
| Client requests position beyond current data | May be empty | Does not prove the entire result set is always empty |
| Data changes before following `next` | May differ from expectation | Maintain the published consistency policy |

With hypermedia, empty collections may need type/relation info to produce the shape clients expect. Use the empty-result API provided by your version's model/assembler, or publish a DTO with an explicit empty array.

Do not assume every serializer outputs the exact same `_embedded` for an empty collection. Clients and schemas must agree on this representation.

Also do not generate a `next` link just because the current slice has `size` elements. The decision source must be properly determined query navigation info.

## 15. Integration Verification Scenarios

| Case | What to observe |
|---|---|
| First slice with remaining data | Accurate content and appropriate next navigation |
| Partial last slice | No spurious `next` generated |
| Full-size last slice | Do not infer `hasNext` from content length alone |
| Empty result | Collection and metadata follow contract |
| `status`/`category` filters | `next` link keeps the same query scope |
| Multiple sort criteria | Preserves exact precedence of sort criteria |
| 1-based page requests | HTTP links match configured web convention |
| Multiple qualified Pageables | Assembler manages the right parameter group |
| Reverse proxy/context path | Public URIs are usable by external clients |
| Module lacks desired Slice query | Use an appropriate strategy rather than hiding errors with casts |
| Version set lacks slice assembler | Use a DTO or upgrade the library set intentionally |
| Repository actually returns Page | Do not conclude count work was eliminated |

Verification must inspect both queried data and HTTP representation. Syntactically valid JSON does not prove `hasNext` is accurate, links preserve all filters, or the repository avoided total counting work.

## 16. Self-Check Exercises

### Scenario 1: Have a Slice, but the project's assembler only supports Page

The team plans to wrap content into `PageImpl` with total equal to the current element count.

**Analysis:** that total count has no valid basis. Use a slice assembler supported by the version set or a custom slice DTO; if a total is genuinely needed, query and publish it truthfully.

### Scenario 2: Assigning Page to a Slice variable to avoid counting

The repository method still returns `Page`, while the controller only exposes a `next` link.

**Analysis:** changing the variable type and web representation does not alter the query path executed. Pick a repository method that truly returns a slice per module capabilities if the goal is changing query work.

### Scenario 3: Fetching exactly size elements and setting hasNext when the list is full

The query returned 20 elements with no extra probe info.

**Analysis:** there is insufficient evidence to know whether a 21st element exists. Use a probing strategy or backend continuation mechanism, depending on the module.

### Scenario 4: next link drops status=PUBLISHED

Client follows `next` and receives draft articles too.

**Analysis:** navigation altered the query scope. Keep filters and permission policies on subsequent requests rather than merely incrementing `page`.

### Scenario 5: next link exists, yet subsequent request returns empty

Records were deleted between the two requests.

**Analysis:** navigation info belongs to the prior result, not a persistent snapshot across requests. Accept and handle this according to the application's consistency contract.

### Scenario 6: HAL annotation is present, yet response does not match expected model

The application has not fully configured hypermedia modules or the version set lacks the corresponding slice API.

**Analysis:** a media type on a mapping does not set up the entire infrastructure. Verify library capabilities, resolvers, models, and serializers; a custom DTO is a viable option when suitable assembler support is unavailable.

A sound slice representation preserves content, continuation semantics, and links within the same query scope. Use `SlicedResourcesAssembler`/`SlicedModel` when fully supported by your version set; otherwise, a clear DTO can still preserve `Slice` semantics without fabricating totals or altering the storage module's query nature.
