# Compatibility Limits When Directly Serializing PageImpl

Having a repository return `Page<Article>` and a controller return that exact object to the client is convenient to write. The resulting JSON may contain `content`, page number, total elements, along with `pageable` and `sort` information. However, the structure appearing today does not mean Spring Data has committed to keeping it unchanged as a public REST contract across upgrades.

In the **Web Result Representation** chapter of **Spring Data Commons**, this lesson distinguishes the pagination abstraction at the Java layer from the JSON representation at the HTTP boundary. The goal is to use Repositories, pagination, projections, and shared Spring Data capabilities in their proper roles, while keeping the web contract independent of implementation details and individual store module capabilities.

## 1. Page and PageImpl Serve the Java Layer

`Page<T>` describes a page of results consisting of content and metadata, for example:

```java
page.getContent();
page.getNumber();
page.getSize();
page.getNumberOfElements();
page.getTotalElements();
page.getTotalPages();
page.hasNext();
```

`PageImpl<T>` is a common implementation class of that abstraction. You can instantiate it in Java code:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;

Page<String> page = new PageImpl<>(
        List.of("Article A", "Article B"),
        PageRequest.of(0, 2),
        5);
```

The object above describes the first page, requested size 2, two content elements, and a total of 5 elements. The corresponding total number of pages is 3.

The Java contract allows services to call those methods without manually handling offsets or total counts everywhere. It does not by itself decide that an HTTP API should expose every getter of the implementation class.

A valid change in the Java class—such as adding a property with a getter or adjusting an inner nested type—can change the JSON if the serializer infers structure directly from the runtime object.

## 2. What Happens When a Controller Directly Returns Page?

Spring MVC example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ArticleController {

    private final ArticleQueryService service;

    ArticleController(ArticleQueryService service) {
        this.service = service;
    }

    @GetMapping("/api/articles")
    Page<ArticleSummary> list(Pageable pageable) {
        return service.findAll(pageable);
    }
}
```

`ArticleQueryService` is an application service and `ArticleSummary` is the public data type for each element. The example assumes Spring Data Web infrastructure resolves `Pageable` and the persistence module in use supports the corresponding paginated query.

If the runtime result is `PageImpl` and the application uses direct serialization, the JSON may be formed from the properties Jackson sees on the implementation class and related objects.

Conceptual flow:

```text
Module repository
    → Page<Article> or Page<ArticleSummary>
    → implementation object, usually PageImpl
    → configured HttpMessageConverter and ObjectMapper
    → JSON sent to client
```

Declaring the return type as `Page` does not eliminate the `PageImpl` object at runtime. Jackson is still governed by serialization configuration, modules, mixins, and the actual runtime type.

If the application has registered a custom serializer or conversion mechanism with its own contract, the JSON can be controlled through that mechanism. The issue addressed in this lesson is treating the default direct representation of `PageImpl` as a contract without an explicit control layer.

## 3. An Observed JSON Is Not a Committed Schema

A directly serialized response may contain groups of fields such as:

```json
{
  "content": [
    {"id": 101, "title": "Article A"},
    {"id": 102, "title": "Article B"}
  ],
  "number": 0,
  "size": 2,
  "totalElements": 5,
  "totalPages": 3,
  "first": true,
  "last": false,
  "numberOfElements": 2,
  "empty": false,
  "pageable": {
    "pageNumber": 0,
    "pageSize": 2
  },
  "sort": {
    "sorted": false,
    "unsorted": true,
    "empty": true
  }
}
```

This is an **illustrative snapshot of fields that may appear**, condensed for explanation. It is not a mandatory JSON template for every version or every Jackson configuration. Nested objects may have additional fields, different structures, or be handled by registered serializers.

If the frontend directly reads paths like `response.pageable.pageNumber` or relies on the entire `sort` structure, it is coupled to the current implementation. A library upgrade can break the client even though repository queries still return the exact right data.

Do not copy the observed response verbatim into API documentation and treat it as proof of a Spring Data compatibility commitment. API documentation only becomes a controllable contract when the application also actively protects that representation.

## 4. Java Compatibility Differs from JSON Compatibility

There are at least three compatibility layers to distinguish:

| Layer | Evaluation question |
|---|---|
| Repository and Page contract | Can the service still call the API and interpret paginated results correctly? |
| Application Java code | Does source code or bytecode still work with the upgraded library? |
| HTTP contract | Do clients still receive the published schema and field semantics? |

An application can pass the first two layers while still breaking the third. For instance, the service continues calling `getTotalElements()` as before, while the metadata structure read by clients has changed due to serialization.

JSON compatibility is also not just about keeping field names identical. It also includes:

- Data types and nullability.
- Meaning of page number and page size.
- How empty lists are represented.
- Whether fields are required or optional.
- How sort criteria, navigation links, and other metadata are represented.

Property order inside a JSON object is typically not part of contract semantics. Conversely, the order of elements in `content` and the precedence order of sort criteria often carry explicit business meaning.

## 5. What Does Spring Data's Warning Tell Us?

Spring Data versions that emit warnings about direct `PageImpl` serialization emphasize that this JSON structure is not guaranteed to be stable like a dedicated web representation.

The warning does not mean the query failed, `Page` is unusable, or page data is necessarily wrong. It points out a design boundary: an implementation class serving the Java API is being exposed directly as an HTTP contract.

Do not handle the issue merely by silencing the logger and continuing to treat that JSON as a library-guaranteed schema. Silencing logs neither introduces a translation layer nor reduces client coupling to the runtime structure.

Nor do you need to rewrite every repository just to resolve the warning. You can keep the data access path unchanged and add an appropriate representation at the web boundary.

## 6. Changes That Do Not Solve the Problem by Themselves

### 6.1. Changing the Declared Type from PageImpl to Page

```java
Page<ArticleSummary> result = service.findAll(pageable);
return result;
```

The static type becomes more abstract, but the runtime object and how the serializer handles it may remain unchanged.

### 6.2. Wrapping with ResponseEntity

```java
return ResponseEntity.ok(service.findAll(pageable));
```

`ResponseEntity` controls status, headers, and body. If the body is still a directly serialized `PageImpl`, the JSON structure of the body still has the exact same coupling.

### 6.3. Only Mapping Entities to Element DTOs

```java
Page<ArticleSummary> summaries = articles.map(article ->
        new ArticleSummary(article.getId(), article.getTitle()));
```

`Page.map(...)` is useful for changing content types while preserving pagination info. It does not automatically turn the result wrapper into an application-owned JSON schema.

After mapping, the application has better control over each element's fields. The surrounding metadata envelope still needs to be addressed separately.

### 6.4. Relying on Configuration to Drop a Few Fields

A mixin or ignore-property configuration can shorten the JSON. However, merely hiding unwanted getters does not necessarily define the remaining schema, nested object representations, and upgrade policy.

If using a custom serializer, treat it as a real contract-maintaining component: define the schema, registration scope, and verification tests. Stability then comes from the serializer the application manages, not from directly returning the implementation class.

## 7. Option 1: Application-Owned Page DTO

For APIs needing a custom schema, you can define a wrapper containing only public fields:

```java
import java.util.List;

import org.springframework.data.domain.Page;

record PageEnvelope<T>(List<T> content, PageMetadata page) {

    static <T> PageEnvelope<T> from(Page<T> source) {
        return new PageEnvelope<>(
                List.copyOf(source.getContent()),
                new PageMetadata(
                        source.getNumber(),
                        source.getSize(),
                        source.getTotalElements(),
                        source.getTotalPages(),
                        source.hasNext()));
    }
}

record PageMetadata(
        int number,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext) {
}

record ArticleSummary(Long id, String title) {
}
```

The example uses Java records on a Java version and Jackson configuration that supports records. `List.copyOf` assumes content elements contain no `null` values; if the application's data contract allows `null` elements, choose an appropriate copy/validation approach.

The controller performs an explicit conversion:

```java
@GetMapping("/api/articles")
PageEnvelope<ArticleSummary> list(Pageable pageable) {
    Page<ArticleSummary> page = service.findAll(pageable);
    return PageEnvelope.from(page);
}
```

This is a replacement for the direct-return method in Section 2, not an additional mapping on the same path.

The application-designed response looks like:

```json
{
  "content": [
    {"id": 101, "title": "Article A"},
    {"id": 102, "title": "Article B"}
  ],
  "page": {
    "number": 0,
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "hasNext": true
  }
}
```

This schema does not expose `Pageable`, internal `Sort` flags, or every getter of `PageImpl`. The development team is responsible for maintaining the records, related serializer settings, and published field meanings.

A custom DTO does not automatically guarantee eternal compatibility. It creates a concrete place for the application to decide and control contract changes.

## 8. Option 2: Spring Data Web's PagedModel

In Spring Data versions providing this type, `org.springframework.data.web.PagedModel` is a page representation designed for the web boundary instead of relying on direct `PageImpl` JSON.

You can wrap explicitly:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/articles")
PagedModel<ArticleSummary> list(Pageable pageable) {
    Page<ArticleSummary> page = service.findAll(pageable);
    return new PagedModel<>(page);
}
```

This snippet belongs inside a controller that already has an appropriate service. The conceptual structure of the Spring Data Web representation includes content and page metadata:

```json
{
  "content": [
    {"id": 101, "title": "Article A"},
    {"id": 102, "title": "Article B"}
  ],
  "page": {
    "size": 2,
    "number": 0,
    "totalElements": 5,
    "totalPages": 3
  }
}
```

The example does not require a fixed JSON property order. Unlike the custom DTO in Section 7, this template does not add `hasNext` to the illustrative schema.

The wrapper adopts a representation purposefully designed for the web. The data within each element is still determined by `ArticleSummary` and the application's serialization configuration.

Do not assume this simple representation includes `self`, `next`, `prev` links or uses HAL. If the contract requires hypermedia, select components suited for that goal.

## 9. Option 3: VIA_DTO Mode

In versions supporting `PageSerializationMode`, you can configure Spring Data Web to convert `PageImpl` representations via a web DTO:

```java
import static org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class DataWebConfiguration {
}
```

When the relevant serialization infrastructure is registered and active, this mode allows rendering `PageImpl` through Spring Data Web's DTO model. Controllers can continue declaring a return type of `Page<ArticleSummary>` while JSON no longer relies on directly dumping the full `PageImpl` structure as before.

Points to distinguish:

| Component | What changes |
|---|---|
| Repository | Still returns the pagination abstraction per its contract |
| Service | Can continue working with `Page<T>` |
| Serialization at the web boundary | Uses the DTO representation instead of the configured direct form |
| Client | Must understand the corresponding JSON schema |

This configuration does not add element DTOs, restrict sensitive data, fix queries, or change how the data store counts totals.

The scope of impact can extend beyond a single endpoint. Before using it on an API with existing clients, identify all affected `PageImpl` responses. Do not assume that every custom `Page` implementation or custom `ObjectMapper` is automatically handled identically.

In a Spring Boot application, also understand the relationship between auto-configuration and explicit Spring Data Web configuration. Adding `@EnableSpringDataWebSupport` just to enable one property can affect how infrastructure is configured in a specific application; consolidate configurations intentionally instead of stacking multiple configurations with unclear scopes.

## 10. Spring Data's PagedModel Differs from Spring HATEOAS's PagedModel

Two types share the same name but belong to different packages:

| Type | Purpose |
|---|---|
| `org.springframework.data.web.PagedModel` | Simple page representation for the web |
| `org.springframework.hateoas.PagedModel` | Pagination model in Spring HATEOAS's hypermedia ecosystem |

If using Spring HATEOAS, Spring Data's `PagedResourcesAssembler` can convert a `Page` into a model with metadata and appropriate navigation links:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/articles")
PagedModel<EntityModel<ArticleSummary>> list(
        Pageable pageable,
        PagedResourcesAssembler<ArticleSummary> assembler) {

    Page<ArticleSummary> page = service.findAll(pageable);
    return assembler.toModel(page);
}
```

The example assumes dependencies, web infrastructure, and the corresponding assembler are configured. Again, this is an alternative endpoint approach, not code to combine with all previous options.

When using HAL, the representation may include elements such as `_embedded`, `_links`, and `page` metadata, depending on configuration and resource relations. Relation names, empty page contents, and link types should not be inferred from a JSON example of a different DTO.

Publish a media type and schema suitable for the hypermedia choice. Importing the wrong `PagedModel` between the two packages can cause misunderstandings in both return types and the structure clients must read.

## 11. Choosing a Representation Based on the API Contract

| Need | Potentially suitable option |
|---|---|
| API with custom schema, custom field names, business metadata | Application-owned page DTO |
| Simple page representation provided by Spring Data Web | Wrap with `org.springframework.data.web.PagedModel` |
| Apply DTO representation to `PageImpl` instances within configuration scope | `VIA_DTO`, if supported by version and infrastructure |
| Clients navigate via hypermedia links | Spring HATEOAS and appropriate assembler |
| Legacy API with many clients depending on direct JSON | Plan a contract migration before switching representations |

An API should not arbitrarily switch between schemas simply because controllers were written at different times. Multiple representations can coexist if they belong to clearly published contracts or media types.

If the project does not yet support `VIA_DTO`, a custom DTO remains a solid choice for schema control. Do not try to use annotations or classes absent in the running version.

## 12. Metadata Also Needs Stable Semantics

### 12.1. Page Index in Requests and Responses

`Page.getNumber()` uses zero-based indexing. Web configuration accepting 1-based page parameters does not change this underlying nature of the `Page` object.

If an API wants 1-based page numbers in responses, convert explicitly in a custom DTO and publish the convention. Do not return a 0-based number while documenting it as if it were a 1-based UI page number.

### 12.2. Page Size Differs from Actual Element Count

On the last page, `size` might be 20 while `content` has only 3 elements. `size` describes the page size; the actual element count is the content length or `getNumberOfElements()` if the contract exposes that field.

If the server applies a size limit, metadata must reflect the actual generated page rather than copying an uncapped raw query parameter.

### 12.3. Total Elements Belong to the Query Scope

`totalElements` must be interpreted according to the dataset described by the query: filters, tenant, status, and applicable access permissions. It is not by default the total records of the entire table or collection.

Counting can carry a cost and may be optimized by modules in certain cases. Changing the serializer does not remove the need to compute totals if the application still uses a `Page` contract with total counts.

### 12.4. Empty Pages and Out-of-Range Pages

An endpoint may choose to return HTTP 200 with `content: []` when no elements exist. You must define corresponding metadata for queries with zero results and for requested pages beyond the available range.

These two cases do not necessarily share the same total element count. An out-of-range requested page can be empty while the overall result set still contains data.

Do not reset total to 0 just because the current page's `content` is empty. Conversely, when constructing `PageImpl` manually, provide consistent values; the implementation class may adjust the total in certain cases to reduce inconsistency with the last page's content.

### 12.5. Sort and Content Stability

A stable DTO does not automatically make data ordering stable. With offset pagination, when multiple elements tie on the sort field, an appropriate tie-breaker such as a unique ID is needed.

Even with deterministic ordering, data can still change between requests. Stable JSON and data snapshots are two requirements that must be handled at different layers.

## 13. Boundary with Repositories, Projections, and Storage Modules

A useful division of responsibilities:

```text
Repository/module
    Select queries, filter data, apply pagination, and return results.

Service
    Apply business logic, access control, transactions, and content transformation.

Web representation
    Decide schema, field names, metadata, and public links.

Serializer
    Encode the chosen representation according to the application's HTTP configuration.
```

Derived queries or repository fragments can return `Page` according to module capabilities. Projections can trim or shape element data as supported by the module. Those choices do not by themselves determine the schema of the HTTP wrapper.

Likewise, a web DTO does not make a module support additional query types, sorting on arbitrary properties, or identical pagination behavior across all data stores.

If the application actually only needs to know whether a next page exists, consider `Slice` and an appropriate response contract. Do not fabricate a `totalElements` value to force count-less results into a `Page` schema.

If switching to scrolling/cursor, publish the corresponding cursor contract. Wrapping `PageImpl` in a DTO does not turn offset pagination into keyset pagination.

## 14. Migrating an API with Existing Clients

Suppose a legacy client reads:

```javascript
const pageNumber = response.number;
const rows = response.content;
```

After switching to a web DTO, metadata may live under `response.page.number`. Even if the server only changed one configuration annotation, the client still has to update its access paths.

A migration plan should identify:

1. The schema actually used by clients, including nested fields.
2. Target schema, page numbering convention, and empty page handling.
3. Scope of endpoints affected by serialization configuration.
4. How to coordinate client updates, API versioning, or media types when needed.
5. Verification criteria for responses after dependency upgrades and migration.

If the old schema must be kept during a transition period, use an explicit DTO or serializer to maintain the exact portion of the legacy contract the application chooses to support. Intentionally reproducing a schema is an API maintenance decision; it differs from continuing to rely on an implementation class without an equivalent JSON commitment.

Do not treat the disappearance of warnings as the completion criterion for migration. The criterion should be that clients receive the agreed-upon schema and data semantics.

## 15. Representation Verification Scenarios

| Scenario | What to verify |
|---|---|
| First page with data | Content, page number, size, and total match the contract |
| Partial last page | Distinguish page size from actual number of elements |
| Query with no results | Empty list and metadata are represented consistently |
| Out-of-range requested page | Do not infer the entire dataset has a total of 0 |
| Server caps size | Metadata reflects the effective value |
| Request uses 1-based page numbers | Response still follows the published convention |
| Content uses DTO/projection | Do not confuse element schema with metadata schema |
| `VIA_DTO` enabled | Endpoints in scope receive the expected new representation |
| Using HAL | Media type, resource relations, and links are appropriate |
| Spring Data/Jackson upgrade | HTTP contract is preserved per the application's choices |

Verification should follow the schema and field semantics published by the API. Comparing raw JSON strings can introduce noise from property order, whereas ignoring metadata altogether fails to catch changes that break clients.

If clients only accept a fixed set of fields, publish a policy regarding additional fields. Do not assume all clients ignore unknown fields or that every field addition is safe in practice.

## 16. Self-Check Exercises

### Scenario 1: Controller declares Page and assumes JSON is abstracted

At runtime it still returns `PageImpl` and Jackson uses direct serialization.

**Analysis:** abstraction in the Java declared type does not automatically create an HTTP DTO. You need to choose an intentional web representation or configure an appropriate conversion mechanism.

### Scenario 2: Entities mapped to ArticleSummary, yet warnings persist

The service returns `Page<ArticleSummary>` after `Page.map(...)`.

**Analysis:** the schema of each element is better controlled, but the page wrapper may still be a directly serialized `PageImpl`. Metadata representation still needs to be addressed separately.

### Scenario 3: VIA_DTO enabled and frontend can no longer find response.number

The old frontend reads metadata at the root level, while the new representation places metadata under `page`.

**Analysis:** a server configuration can alter the HTTP contract across multiple endpoints. Coordinate schema migration or contract versioning with clients.

### Scenario 4: Imported Spring HATEOAS PagedModel while expecting simple JSON

The development team confused two classes with the same name.

**Analysis:** check the package and representation goal. `org.springframework.data.web.PagedModel` and `org.springframework.hateoas.PagedModel` serve different models; media type configuration must also match.

### Scenario 5: Page has empty content so DTO sets totalElements to 0

The request asked for a page beyond the range of a non-empty result set.

**Analysis:** empty content on the current page does not prove the overall result set total is 0. Metadata must be obtained and interpreted from query results, not inferred solely from `content` length.

### Scenario 6: Silenced logger to prepare for an upgrade

Warnings no longer appear, yet clients still depend directly on the `pageable` and `sort` structures.

**Analysis:** changing logging does not protect the schema. You must proactively choose and maintain an HTTP representation, then verify the data access paths clients actually use.

`Page` and `PageImpl` are useful for working with paginated results in Java. For a web API with a controllable contract, place an explicit representation at the serialization boundary, publish metadata semantics, and maintain that representation's compatibility alongside your clients.
