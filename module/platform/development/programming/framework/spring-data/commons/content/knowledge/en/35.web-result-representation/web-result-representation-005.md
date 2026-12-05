# Distinguishing Spring Data's PagedModel from Spring HATEOAS's PagedModel

## 1. Why Must Two Classes with the Same Name Be Distinguished?

In the **Web Result Representation** chapter of the **Spring Data Commons** module, repository results must be converted into an appropriate HTTP contract. A common mistake is picking the wrong `PagedModel` because an IDE auto-imports the same-named class from another library.

Two fully qualified names to remember:

~~~java
org.springframework.data.web.PagedModel
org.springframework.hateoas.PagedModel
~~~

Both can represent a page's content and metadata. However, they serve two different purposes:

- **Spring Data PagedModel** provides a DTO representation for a `Page` result, suited when you need clean paginated JSON with content and metadata.
- **Spring HATEOAS PagedModel** is a representation model capable of holding links; it fits when an API publishes relations and navigation links according to hypermedia design.

Sharing a name does not mean sharing the same type, constructors, or JSON contract.

After this lesson, you should be able to pick the right class, read its generics correctly, convert a `Page<T>` to the desired representation, and verify the actual response.

## 2. Placing Page and Both PagedModels in the Right Layer

~~~text
Store repository or template
                |
                v
             Page<T>
                |
        Map content to DTO
                |
                v
          Page<BookView>
                |
       +--------+---------+
       |                  |
       v                  v
Spring Data          Spring HATEOAS
PagedModel           PagedModel
       |                  |
       v                  v
content + page       content + metadata
                     + links if added
~~~

`Page`, `Pageable`, and `Sort` are abstractions belonging to Spring Data Commons. The storage module's repository or template is responsible for fetching data according to the store's capabilities.

Both `PagedModel` classes sit on the result representation side. They do not replace repositories, run queries themselves, or synthesize an exact total from data lacking total count information.

Changing the response class does not make a slow query faster. Costs of offsets, mapping, counting, and transactions must still be addressed in the appropriate layer.

## 3. Key Comparison Table

| Criterion | Spring Data PagedModel | Spring HATEOAS PagedModel |
| --- | --- | --- |
| Full name | `org.springframework.data.web.PagedModel<T>` | `org.springframework.hateoas.PagedModel<T>` |
| Providing library | Spring Data Commons | Spring HATEOAS |
| Primary role | DTO representing a page | Representation model for paginated collections capable of carrying links |
| Common construction | `new PagedModel<>(page)` | Assembler or factories like `PagedModel.of(...)` |
| Common generics | `PagedModel<BookView>` | `PagedModel<EntityModel<BookView>>` or `PagedModel<BookModel>` |
| Typical JSON content | `content` | Depends on media type; HAL typically uses `_embedded` |
| Typical metadata | `page` | Has pagination metadata; representation depends on media type |
| Ability to hold links via HATEOAS RepresentationModel | Not the purpose of this class | Yes |
| Auto-generates links just by instantiating model | No | Also no; requires an assembler or adding links |
| Requires Spring HATEOAS | No | Yes |
| Contract focus | Page content and metadata | Representation with relations and navigation |

Do not turn this table into a rule claiming every HATEOAS API produces the exact same JSON. Wire format also depends on media type, serializer, relations, and configuration.

## 4. Spring Data PagedModel: DTO-Based Page Representation

### 4.1. Data and Service Example

Example snippets use Java 17 or later. A public DTO:

~~~java
public record BookView(long id, String title) {
}
~~~

Service contract used in this lesson:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface BookQueryService {
    Page<BookView> search(Pageable pageable);
    BookView required(long id);
}
~~~

This is an application interface, not a built-in Spring Data service. Implementations need to use a repository or template suited to the store.

You can map entities to DTOs before building the response:

~~~java
Page<BookView> views = entities.map(
        book -> new BookView(book.getId(), book.getTitle()));
~~~

The snippet assumes `entities` is a `Page<Book>`. `Page.map` transforms content and preserves corresponding page information; it does not automatically issue a new projection query in the database.

### 4.2. Controller Returning Spring Data PagedModel

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/plain/books")
public class PlainBookController {

    private final BookQueryService service;

    public PlainBookController(BookQueryService service) {
        this.service = service;
    }

    @GetMapping
    public PagedModel<BookView> list(Pageable pageable) {
        return new PagedModel<>(service.search(pageable));
    }
}
~~~

The decisive line is the import:

~~~java
import org.springframework.data.web.PagedModel;
~~~

The example requires Spring MVC and Spring Data Web infrastructure configured to resolve `Pageable`, plus Jackson to generate JSON.

This DTO class is present in Spring Data Commons lines that support the corresponding page representation mechanism, starting from Spring Data Commons 3.3. When applying the example to older projects, verify dependency versions before use.

### 4.3. Expected JSON

Suppose the first page has size 2, with 5 total elements:

~~~json
{
  "content": [
    {
      "id": 101,
      "title": "Repository Fundamentals"
    },
    {
      "id": 102,
      "title": "Data Pagination"
    }
  ],
  "page": {
    "size": 2,
    "number": 0,
    "totalElements": 5,
    "totalPages": 3
  }
}
~~~

This is the typical shape under standard serialization settings. It does not include `self` or `next` links merely because the content is paginated.

Each number has a specific meaning:

- `size` is the page size.
- `number` is the internal zero-based page index.
- `totalElements` is the total number of elements according to the `Page` result.
- `totalPages` is the total number of pages provided by that result.

On the last page, the number of elements in `content` may be smaller than `size`.

### 4.4. Relationship with VIA_DTO Mode

An application can configure Spring Data Web's page serialization mechanism:

~~~java
import static org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration(proxyBeanMethods = false)
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class PageRepresentationConfiguration {
}
~~~

This mechanism supports rendering page results via a DTO instead of relying directly on `PageImpl`'s serialization structure.

Within supported configuration paths, controllers can retain the `Page<BookView>` signature and let infrastructure convert the representation when serializing matching page results. Check carefully if the application uses a custom `Page` implementation or custom serializer.

Points not to infer:

- `VIA_DTO` does not turn the response into HAL.
- `VIA_DTO` does not automatically add Spring HATEOAS navigation links.
- It does not change how queries fetch data or count totals.
- Customizing web configuration must be coordinated with existing auto-configuration.

Returning `new org.springframework.data.web.PagedModel<>(page)` is the explicit approach at the endpoint. You do not need to enable a global mechanism just to understand the controller example above.

## 5. Spring HATEOAS PagedModel: Model for Hypermedia

### 5.1. Generics Indicate What Elements Are Actually Contained

A common result type is:

~~~java
org.springframework.hateoas.PagedModel<
        org.springframework.hateoas.EntityModel<BookView>>
~~~

How to read from inside out:

1. `BookView` is the public book data.
2. `EntityModel<BookView>` can hold book data alongside item-level links.
3. `PagedModel<EntityModel<BookView>>` holds those items, page metadata, and collection-level links.

HATEOAS `PagedModel<T>` does not automatically wrap every `T` into `EntityModel<T>`. Type `T` depends on how you construct the model or which assembler you use.

If a project defines `BookModel extends RepresentationModel<BookModel>`, the result can be `PagedModel<BookModel>`. Not every design has to use `EntityModel`.

### 5.2. PagedResourcesAssembler Is the Bridge from Page

The assembler class name is still:

~~~java
org.springframework.data.web.PagedResourcesAssembler
~~~

A common point of confusion is that the assembler's package belongs to Spring Data Web, yet the result it creates is **Spring HATEOAS PagedModel**.

Two important forms:

~~~java
// Elements are wrapped into EntityModel.
assembler.toModel(page);

// How each element model is created is defined by itemAssembler.
assembler.toModel(page, itemAssembler);
~~~

The assembler can use `Page` information and the web context to build metadata and appropriate navigation links. Item links need to be designed via an item assembler if the API requires them.

Do not pick Spring Data `PagedModel` as the return type for an assembler call that produces a HATEOAS model.

### 5.3. Item Assembler for Books

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class BookViewAssembler
        implements RepresentationModelAssembler<
                BookView, EntityModel<BookView>> {

    @Override
    public EntityModel<BookView> toModel(BookView book) {
        return EntityModel.of(
                book,
                linkTo(methodOn(HypermediaBookController.class)
                        .one(book.id()))
                        .withSelfRel());
    }
}
~~~

Here a book's `self` points to the detail endpoint. It differs from the page-level `self`, which points to the collection resource at the current window.

`methodOn` is used to describe the invocation for link building; it does not actually invoke the service to fetch the book at link-creation time.

### 5.4. Controller Using HATEOAS PagedModel

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/hypermedia/books")
public class HypermediaBookController {

    private final BookQueryService service;
    private final BookViewAssembler itemAssembler;

    public HypermediaBookController(
            BookQueryService service,
            BookViewAssembler itemAssembler) {

        this.service = service;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public PagedModel<EntityModel<BookView>> list(
            Pageable pageable,
            PagedResourcesAssembler<BookView> assembler) {

        return assembler.toModel(
                service.search(pageable),
                itemAssembler);
    }

    @GetMapping(
            value = "/{id}",
            produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<BookView> one(
            @PathVariable("id") long id) {

        return itemAssembler.toModel(service.required(id));
    }
}
~~~

The decisive import this time is:

~~~java
import org.springframework.hateoas.PagedModel;
~~~

This example requires Spring HATEOAS, corresponding media-type/serialization support, and Spring Data Web integration capable of resolving `PagedResourcesAssembler`. Having only `spring-data-commons` does not guarantee all HAL infrastructure is registered.

Each public type goes in its own Java file in real implementations. Together, the snippets describe the example rather than a single Java file.

### 5.5. HAL JSON and Collection Relation

With HAL and the collection relation named `books`, a response may take the following shape. The example trims the link set to focus on `self` and `next`:

~~~json
{
  "_embedded": {
    "books": [
      {
        "id": 101,
        "title": "Repository Fundamentals",
        "_links": {
          "self": {
            "href": "https://api.example.test/hypermedia/books/101"
          }
        }
      },
      {
        "id": 102,
        "title": "Data Pagination",
        "_links": {
          "self": {
            "href": "https://api.example.test/hypermedia/books/102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/hypermedia/books?page=0&size=2"
    },
    "next": {
      "href": "https://api.example.test/hypermedia/books?page=1&size=2"
    }
  },
  "page": {
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "number": 0
  }
}
~~~

To make the name `books` an explicit decision rather than relying on an inferred name, the hypermedia variant can declare the DTO as:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "book", collectionRelation = "books")
public record BookView(long id, String title) {
}
~~~

This replaces the earlier `BookView` record declaration in the HATEOAS variant, rather than creating a second same-named type in the same package.

If you want data DTOs free of HATEOAS annotations, the application can use a representation model or a dedicated relation mechanism at the representation layer.

Do not hardcode `_embedded.books` in clients based solely on the Java class name without verifying the API's relation. The relation is part of the contract that must be tested.

## 6. Manually Creating HATEOAS PagedModel Does Not Generate Navigation Links

You can create the model from content and metadata:

~~~java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

Page<BookView> result = service.search(pageable);

List<EntityModel<BookView>> items = result.getContent().stream()
        .map(itemAssembler::toModel)
        .toList();

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        result.getSize(),
        result.getNumber(),
        result.getTotalElements(),
        result.getTotalPages());

PagedModel<EntityModel<BookView>> model =
        PagedModel.of(items, metadata);
~~~

The snippet assumes `service`, `pageable`, and `itemAssembler` from the earlier example.

This creates the HATEOAS model and item models via the element assembler. It does not automatically add `self`, `next`, or `prev` at the collection level.

To have navigation links, use `PagedResourcesAssembler` or build links yourself following API policy.

If building manually, the application is responsible for:

- Base URL and endpoint path.
- `page`, `size`, `sort`, and filter parameters to preserve.
- Page indexing convention.
- Conditions under which `next` or `prev` links exist.
- Consistency across links, metadata, and returned data.

Do not concatenate URLs by replacing the entire query string with `page=...` and dropping active filters.

## 7. The Two Types Cannot Be Converted via Casting or Swapping Imports

Java does not treat two classes sharing a simple name as compatible.

These two imports cannot simultaneously provide the same simple name in one compilation unit:

~~~java
import org.springframework.data.web.PagedModel;
import org.springframework.hateoas.PagedModel;
~~~

If you need to reference both in one piece of code, use the fully qualified name for at least one class:

~~~java
org.springframework.data.web.PagedModel<BookView> simple =
        new org.springframework.data.web.PagedModel<>(page);

org.springframework.hateoas.PagedModel<
        org.springframework.hateoas.EntityModel<BookView>> hypermedia =
        assembler.toModel(page);
~~~

The snippet assumes `page` is `Page<BookView>` and `assembler` is `PagedResourcesAssembler<BookView>`.

Common mistakes:

~~~java
// Wrong idea: you cannot cast two incompatible models
// to turn one response contract into the other.

// Wrong import: the constructor taking Page on Spring Data's model
// is not a shared constructor for every class named PagedModel.
~~~

Proper conversion starts from a data source with content and metadata, such as `Page<BookView>`, and builds the target representation.

Changing a controller's import without adjusting model creation, generics, and serialization configuration can cause compilation errors or unintended response changes.

## 8. Distinguishing Page Metadata from Hypermedia

Both models may expose:

~~~text
size
number
totalElements
totalPages
~~~

That does not mean clients consume both APIs the same way.

With a content-and-metadata representation, clients actively compute the next page parameters using a known contract.

With a hypermedia API, clients can follow the `next` relation to continue iterating instead of assembling URLs themselves. That is the value of links when the server designs them meaningfully.

However:

- Having the HATEOAS class does not guarantee the API includes all necessary links.
- Having links does not guarantee clients actually follow them.
- Having `page` metadata does not mean the response is HAL.
- A JSON object having a `_links` field is also insufficient proof that the entire media type and contract are correct.

Verify the Java type, media type configuration, and actual wire response together.

## 9. Things Neither Model Solves on Its Own

### 9.1. Total Count and Store Capabilities

Both models are typically constructed from results carrying total info such as `Page`. They do not prove that counting is cheap or exact per business rules.

A `Slice` only provides window info and whether subsequent results exist; do not fabricate `totalElements` to force it into a contract demanding a total count.

Similarly, a `List` does not prove the total of the entire dataset. Metadata can be built manually, but the application must have a valid basis for published values.

Choosing `Page`, `Slice`, or a cursor representation is a query and contract decision. It is not decided simply because an IDE suggested a `PagedModel` class.

### 9.2. Page Indexing Conventions

Examples in this lesson use internal zero-based indexing.

Configuring the resolver to accept 1-based input does not make `PageRequest` switch to 1-based numbering. With a HATEOAS assembler integrated with the resolver, verify both metadata and links under the actual configuration; do not add or subtract one again by guesswork.

The Spring Data DTO reads values from the passed `Page`; do not assume a request parsing property automatically changes every response DTO class.

If the contract requires a specific convention, choose a clear conversion point and test requests, responses, links, and documentation together.

### 9.3. Mapping and Sensitive Data

Wrapping `Page<Entity>` in either `PagedModel` does not automatically strip sensitive fields.

Select an appropriate public DTO or projection before creating the model. Links also do not replace authorization checks on target endpoints.

A detail link sent to a client is not proof that every user is permitted to read that resource.

### 9.4. Deployment Environment and Public URLs

Links generated behind a reverse proxy must reflect the properly configured public scheme, host, and path prefix.

Do not treat an internal container URL as the API URL clients must call. At the same time, trusting forwarded headers must follow the application's infrastructure security settings.

The guidance here is to verify actual link URLs in the deployed environment; switching `PagedModel` does not fix proxy configuration.

### 9.5. Empty Pages

The Spring Data DTO can still represent empty content alongside the page result's metadata.

On the HAL side, an empty collection's relation may require extra type info or configuration because no element exists from which to infer the content type. Do not assume `_embedded.books` is always present with an empty array across every model creation approach.

When a specific contract is needed for empty pages, use the appropriate empty-model/fallback type mechanism of your HATEOAS version and assembler, then verify the actual JSON.

## 10. Choosing a Representation Based on API Needs

| Need | Option to consider |
| --- | --- |
| JSON with content and page metadata | Spring Data PagedModel |
| Standardize `PageImpl` serialization via Spring Data Web | `VIA_DTO`, with compatible config and version |
| API publishing navigation links and relations | Spring HATEOAS PagedModel with assembler |
| Links for individual items and collection | Item assembler combined with PagedResourcesAssembler |
| Schema must match an existing custom contract | Self-defined application DTO |
| Total count not needed | Design a suitable Slice or cursor contract |

Spring Data `PagedModel` is not a "misconfigured" HATEOAS `PagedModel`. It has its own dedicated purpose of DTO-based page representation.

Conversely, do not pick HATEOAS just to get a `totalPages` field; page metadata can exist in a simpler representation as well.

There is no requirement to rewrite every endpoint in an application to use the same class simply because both dependencies sit on the classpath. Each endpoint needs a clear contract, and clients must know which media types are supported.

## 11. Testing the Contract Instead of Only Checking Java Types

### 11.1. Testing an Endpoint Using Spring Data PagedModel

With a first-page fixture of size 2 and total 5 elements:

~~~java
mockMvc.perform(get("/plain/books")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.content[0].id").value(101))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$.page.totalElements").value(5))
    .andExpect(jsonPath("$.page.totalPages").value(3))
    .andExpect(jsonPath("$._links").doesNotExist());
~~~

The snippet assumes `MockMvc`, service fixtures, and static imports are configured properly. This illustrates what to verify, not a complete test class.

If the API intentionally adds an outer envelope, JSON paths must follow that envelope contract.

### 11.2. Testing a HAL Endpoint

With the `books` relation configured:

~~~java
mockMvc.perform(get("/hypermedia/books")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.books[0].id").value(101))
    .andExpect(jsonPath("$._embedded.books[0]._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$.page.totalElements").value(5));
~~~

Beyond existence, verify that `href` points to the right endpoint and preserves necessary parameters. A link that exists yet points to the wrong host or wrong page still violates the contract.

Also verify the actual response `Content-Type` is HAL. Sending `Accept` HAL alone does not prove serialization configuration is correct.

### 11.3. Scenario Matrix

| Scenario | What to verify |
| --- | --- |
| First page with following results | Metadata accurate; HAL has appropriate `next` |
| Last page | Does not advertise a nonexistent `next` |
| Middle page | Navigation links preserve needed filters and sorting |
| Empty result | `content`/`_embedded` shape matches contract |
| DTO has fewer fields than entity | Response does not leak out-of-contract fields |
| Renamed query parameters | Links and resolvers use the same rules |
| 1-based input index | Requests, metadata, and links are not off by one page |
| Reverse proxy | Public URLs use the right scheme, host, and prefix |
| Both libraries present | Imports and generics per endpoint remain correct |
| Dependency upgrade | JSON shape and media type do not change unintentionally |

A test calling `new PagedModel<>(page)` directly only proves object instantiation. HTTP testing with real Jackson and media type configuration is what evaluates the wire contract.

## 12. Common Mistakes

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| Constructor does not accept `Page` | Imported HATEOAS `PagedModel` by mistake | Check the fully qualified class name |
| `toModel` returns an unassignable type | Declared variable with Spring Data `PagedModel` | Use the proper HATEOAS generic type |
| Enabled `VIA_DTO` yet no links appear | Confused DTO serialization with hypermedia | Use HATEOAS and an assembler when links are needed |
| Have HATEOAS model yet missing `next` | Built model manually without adding navigation | Use an assembler or build links carefully |
| Client looks for `content` in HAL | Used schema from a different endpoint | Read the correct media type and relation |
| `_embedded` key changes unexpectedly | Relied on inferred relation name | Define explicit relations and contract-test them |
| Empty page lacks expected `_embedded` | Missing type info or empty-model config | Design and test empty pages explicitly |
| Total set to current page element count | Lacked an actual total source | Change the contract or obtain a valid total |
| Public links contain internal addresses | Incorrect URL/proxy configuration | Verify links in the deployed environment |
| Cast used to convert between the two models | Treated two same-named classes as identical types | Build target representation from `Page`/metadata source |

## 13. Hands-On Exercise

1. Create a service returning `Page<BookView>` and identify how the storage module provides both data and total counts.
2. Create an endpoint returning `org.springframework.data.web.PagedModel<BookView>`.
3. Create another endpoint returning `org.springframework.hateoas.PagedModel<EntityModel<BookView>>` via an assembler.
4. Declare public relations for the collection in the HAL variant.
5. Compare `content`, `_embedded`, `page`, and `_links` in actual responses.
6. Test the first page, last page, and empty page.
7. Examine how item links differ from collection links and which resources they target.
8. Explain why swapping imports or enabling `VIA_DTO` is no substitute for designing a hypermedia API.

The exercise is successful when you choose the right **package**, read **generics** accurately, distinguish a **page DTO** from a **linked representation**, and prove the HTTP contract with real JSON and media types.
