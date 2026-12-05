# Page Content

`PagedModel<T>` is Spring HATEOAS's hypermedia representation type for a page in a collection. It holds the elements of the current page, metadata describing the page position and size, and links allowing clients to navigate to the first, previous, next, or last page when those pages exist.

When an API returns a small list, a collection can be represented with `CollectionModel<T>`. When a dataset is large and needs to be split across multiple pages, `PagedModel<T>` adds pagination information. In Spring Data, `Page<T>` is typically the query result at the data layer; `PagedResourcesAssembler` converts that result into a `PagedModel<D>` suitable for publishing over an API.

This lesson focuses on the content of a page: which elements belong to the current page, what metadata means, how pagination links are generated, and how clients should consume them. You will also practice converting `Page<T>` into `PagedModel<D>`, creating a page manually, handling empty pages, and testing HAL responses.

After this lesson, you will be able to:

- Distinguish Spring Data's `Page<T>` from Spring HATEOAS's `PagedModel<T>`.
- Explain the three main parts of a page representation: content, page metadata, and links.
- Read the `size`, `number`, `totalElements`, and `totalPages` fields.
- Convert each page element into a representation with links using `RepresentationModelAssembler`.
- Use `PagedResourcesAssembler` to create a `PagedModel` from query results.
- Construct a `PagedModel` manually when not using Spring Data.
- Design stable, safe, and easy-to-navigate page content.
- Test the content, metadata, relations, and media type of paginated responses.

## 1. What does a page contain?

Suppose a book catalog API has 95 books. A client requests the second page with 20 elements per page:

~~~http
GET /books?page=1&size=20&sort=title,asc HTTP/1.1
Accept: application/hal+json
~~~

Spring Data uses zero-based page indices, so `page=1` is the second page. The server returns the content of that page along with metadata and navigation links.

An illustrative HAL response:

~~~json
{
  "_embedded": {
    "books": [
      {
        "id": "21",
        "title": "Designing Web APIs",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/21"
          }
        }
      },
      {
        "id": "22",
        "title": "REST in Practice",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/22"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/books?page=1&size=20&sort=title,asc"
    },
    "first": {
      "href": "https://api.example.com/books?page=0&size=20&sort=title,asc"
    },
    "prev": {
      "href": "https://api.example.com/books?page=0&size=20&sort=title,asc"
    },
    "next": {
      "href": "https://api.example.com/books?page=2&size=20&sort=title,asc"
    },
    "last": {
      "href": "https://api.example.com/books?page=4&size=20&sort=title,asc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 95,
    "totalPages": 5,
    "number": 1
  }
}
~~~

This is an illustrative structure. Actual content and links depend on data, relation configuration, the current request, and library version. Three parts to distinguish:

1. `_embedded`: the elements belonging to the current page. Each element can be a representation with its own links.
2. `page`: metadata describing the page, such as page size, total element count, and current page index.
3. `_links`: URIs for revisiting the current page or navigating to other pages.

Metadata answers the question "what is this page's position and size?". Links answer the question "where can the client go next?". Metadata alone is not enough for a client to navigate without constructing URIs itself; links alone do not tell the client the total number of elements or total pages.

## 2. Distinguishing Page and PagedModel

The two data types have similar names and roles but belong to two different architectural layers.

| Type | Library | Role |
|---|---|---|
| `Page<T>` | Spring Data | Query result containing page content and pagination info |
| `Pageable` | Spring Data | Describes requested page, size, and sorting |
| `PageMetadata` | Spring HATEOAS | Pagination metadata exposed in the representation |
| `PagedModel<T>` | Spring HATEOAS | Hypermedia model holding page content, metadata, and links |
| `PagedResourcesAssembler<T>` | Spring Data Web | Converts `Page<T>` into `PagedModel<D>` |

`Page<T>` is typically returned by a service or repository. It can provide:

- `getContent()`: list of elements in the page.
- `getNumber()`: current page index, starting from 0.
- `getSize()`: requested page size.
- `getNumberOfElements()`: actual number of elements in the current page.
- `getTotalElements()`: total number of elements matching the query.
- `getTotalPages()`: total number of pages.
- `hasNext()` and `hasPrevious()`: indicate whether a next or previous page exists.

`PagedModel<T>` does not execute database queries and does not split a list into pages itself. It is a representation model for serializing paginated results together with hypermedia links.

A typical processing flow:

~~~text
HTTP request
    |
    v
Controller receives Pageable
    |
    v
Service / Repository queries Page<Book>
    |
    v
PagedResourcesAssembler converts Page<Book>
    |        and BookModelAssembler
    v
PagedModel<EntityModel<BookRepresentation>>
    |
    v
HAL response
~~~

Separating responsibilities this way lets the data layer focus on querying, the assembler focus on transforming members, and the web layer return the hypermedia representation.

## 3. Page content and inner elements

The content of a `PagedModel<T>` is the collection of elements belonging to the current page. The type `T` determines the level of information and links included in each element.

### 3.1. Page containing plain DTOs

A page can contain DTOs:

~~~java
PagedModel<BookRepresentation> pageModel;
~~~

This approach fits when the client only needs each element's data and page-level links. However, if the client needs to open details for an individual book, it might have to rely on an ID to construct the URI itself.

### 3.2. Page containing EntityModel

When each member needs its own links, use:

~~~java
PagedModel<EntityModel<BookRepresentation>> pageModel;
~~~

Each element can contain `self`, `author`, `reviews`, or state-dependent action links. The page also has pagination links at the collection level.

Example structure:

~~~json
{
  "_embedded": {
    "books": [
      {
        "id": "21",
        "title": "Designing Web APIs",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/21"
          },
          "author": {
            "href": "https://api.example.com/authors/17"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/books?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.com/books?page=1&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 35,
    "totalPages": 2,
    "number": 0
  }
}
~~~

A member's `self` link points to a single book. The page's `self` link points to the collection with the active query parameters. Both links share the same relation name but reside at two different representation levels.

### 3.3. Choosing the relation for embedded content

HAL uses relations to name collections inside `_embedded`. You can declare the relation on the DTO:

~~~java
@Relation(value = "book", collectionRelation = "books")
public record BookRepresentation(
    UUID id,
    String title,
    String authorName
) {}
~~~

The `@Relation` annotation resides in the `org.springframework.hateoas.server.core` package. In this example, the expected collection relation is `books`. Relation names are part of the contract that clients read, so keep them consistent and test them after changing DTOs or relation configuration.

If not explicitly declared, Spring HATEOAS may infer relations from the data type or relation provider configuration. For public APIs, explicitly control relation names instead of letting clients depend on Java class names.

## 4. PagedModel Metadata

Page metadata is represented by the nested class `PagedModel.PageMetadata`. The four important fields are:

| Field | Meaning |
|---|---|
| `size` | Requested or capped page size |
| `number` | Current page index, zero-based in Spring's pagination model |
| `totalElements` | Total number of elements matching the query |
| `totalPages` | Total number of pages for the page size |

Example metadata:

~~~java
PagedModel.PageMetadata metadata =
    new PagedModel.PageMetadata(
        20,  // size
        1,   // number: second page
        95,  // totalElements
        5    // totalPages
    );
~~~

With 95 elements and a size of 20, the total number of pages is 5. Valid page indices are 0, 1, 2, 3, and 4. The final page may contain fewer than 20 elements.

### 4.1. Distinguishing size from actual element count

`size` does not necessarily equal the number of elements returned in the current page. For example, a client requests size 20, but the last page only has 15 elements left. In that case:

- `size` may be 20.
- `numberOfElements` on the `Page` object is 15.
- `totalElements` is the total number of records across the entire result.

Do not use `size` to assume the current page always contains that exact number of elements. Read the content list or `getNumberOfElements()` if you need the actual element count.

### 4.2. Total pages and empty collections

If total elements is 0, total pages is typically 0 in Spring Data results. In that case, there is no data page containing elements. An empty paginated response can still be a valid collection representation and carry a `self` link.

Do not manually set `totalPages = 1` just because the endpoint was called. Keep metadata consistent with the query result and the pagination convention advertised by the application.

### 4.3. Metadata does not replace links

From `number` and `totalPages`, a client could calculate the next page. However, if the client has to construct the URI itself, it must know the query parameter names, how to preserve filters, sorting, context path, and page numbering rules.

With hypermedia, the client should look for `next`, `prev`, `first`, or `last` relations in `_links` and follow the provided `href`. Metadata is useful for displaying "page 2 of 5", progress indicators, or result counts; links are used for navigation.

## 5. Creating PagedModel from Spring Data

In applications using Spring Data, the common approach is to have the repository or service return `Page<T>`, then use `PagedResourcesAssembler` to build the representation.

### 5.1. Declaring the DTO and assembler for members

Public DTO:

~~~java
@Relation(value = "book", collectionRelation = "books")
public record BookRepresentation(
    UUID id,
    String title,
    String authorName
) {}
~~~

Assembler creating `EntityModel<BookRepresentation>` for each book:

~~~java
@Component
public class BookModelAssembler
        implements RepresentationModelAssembler<Book, EntityModel<BookRepresentation>> {

    @Override
    public EntityModel<BookRepresentation> toModel(Book book) {
        UUID id = book.getId();

        return EntityModel.of(
            new BookRepresentation(
                id,
                book.getTitle(),
                book.getAuthor().getName()
            ),
            linkTo(methodOn(BookController.class).one(id)).withSelfRel()
        );
    }
}
~~~

`RepresentationModelAssembler` is responsible for converting each member and creating the member's `self` link. `PagedResourcesAssembler` is responsible for wrapping the page, creating metadata, and generating collection-level pagination links. If page-level business links are needed, add them after conversion while preserving the current filter/sort parameters.

### 5.2. Controller receiving Pageable

Spring MVC can bind query parameters such as `page`, `size`, and `sort` into `Pageable`. Example:

~~~java
@RestController
@RequestMapping("/books")
public class BookController {

    private final BookService service;
    private final BookModelAssembler assembler;

    public BookController(BookService service, BookModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    public PagedModel<EntityModel<BookRepresentation>> all(
            Pageable pageable,
            PagedResourcesAssembler<Book> pagedAssembler) {

        Page<Book> page = service.findAll(pageable);
        return pagedAssembler.toModel(page, assembler);
    }

    @GetMapping("/{id}")
    public EntityModel<BookRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }
}
~~~

Main imports:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.hateoas.server.core.Relation;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`PagedResourcesAssembler` belongs to Spring Data Web; `PagedModel` belongs to Spring HATEOAS. Therefore, the example requires the appropriate Spring Data dependency along with Spring HATEOAS, typically managed through Spring Boot starters and project dependency management.

### 5.3. Converting Page into PagedModel

The key line is:

~~~java
return pagedAssembler.toModel(page, assembler);
~~~

This operation:

1. Reads the elements in `Page<Book>`.
2. Invokes `BookModelAssembler` to convert each `Book` into `EntityModel<BookRepresentation>`.
3. Extracts pagination metadata from `Page`.
4. Builds pagination links based on the current request and web configuration.
5. Returns `PagedModel<EntityModel<BookRepresentation>>`.

If no assembler is passed, another overload can be used when the element type is already an appropriate representation. When member `self` links are needed, passing an assembler gives control over how representations are constructed.

### 5.4. Preserving filters and sorting in links

Suppose the endpoint supports filtering by author:

~~~http
GET /books?authorId=17&page=1&size=20&sort=title,asc
~~~

When generating the `next` link, the client needs to continue traversing the same filtered and sorted set. Links created by the assembler based on the current request can preserve those query parameters. If the application builds links manually, ensure query criteria remain intact across page transitions.

Clients should not take the `next` `href` and arbitrarily append query parameters via string concatenation. If filter conditions need to change, the client should start a new collection request with the updated criteria.

## 6. Creating PagedModel manually

Not every application uses Spring Data. When you already have a content list and know the metadata, you can construct a `PagedModel` directly.

Example:

~~~java
List<EntityModel<BookRepresentation>> content = List.of(
    bookAssembler.toModel(firstBook),
    bookAssembler.toModel(secondBook)
);

PagedModel.PageMetadata metadata =
    new PagedModel.PageMetadata(20, 1, 95, 5);

PagedModel<EntityModel<BookRepresentation>> model =
    PagedModel.of(content, metadata, selfLink, firstLink, prevLink, nextLink, lastLink);
~~~

`PagedModel.of(...)` accepts content, metadata, and the links to advertise. This approach is useful when data comes from an external API, an aggregation source, or a query engine that does not return `Page<T>`.

When building the model manually, the application is responsible for ensuring metadata and links are consistent:

- Content must match the page being described.
- `number` must be the exact page index.
- `size` must match the advertised page size convention.
- `totalElements` and `totalPages` must be computed from the same result set.
- The first page must not have a `prev` link.
- The last page must not have a `next` link.
- The `self` link must accurately represent the current query.
- The `first`, `prev`, `next`, and `last` links must preserve filters and sorting.

Do not generate a `next` link solely based on the current page being full. If the system does not know whether a next page exists, rely on metadata or a cursor from the data source to decide.

## 7. Navigating between pages

Commonly used pagination relations:

| Relation | Meaning |
|---|---|
| `self` | Current page |
| `first` | First page |
| `prev` | Immediately preceding page |
| `next` | Immediately following page |
| `last` | Last page |

For example, with 95 elements and size 20:

| Page index | Position | Typical links present |
|---:|---|---|
| 0 | First page | self, first, next, last |
| 1 | Middle page | self, first, prev, next, last |
| 2 | Middle page | self, first, prev, next, last |
| 3 | Middle page | self, first, prev, next, last |
| 4 | Last page | self, first, prev, last |

Actual relations may be omitted when the corresponding page does not exist. Clients should check for relation presence rather than assuming every page has all five links.

### 7.1. Client following href

A HAL client can follow this workflow:

1. Send GET to the entry point or known collection URI.
2. Read `_embedded.books` to display content.
3. Read `page` metadata to display position and total result count.
4. Look up `next` in `_links`.
5. If the link exists, send GET to that link's `href`.
6. Repeat until no `next` link remains.

The client does not need to know which query parameters the next page uses, or whether the server uses offsets, cursors, or another encoding. The client needs to understand the relations and hypermedia format advertised by the API.

### 7.2. First page and last page

On the first page, the `prev` relation is typically absent. On the last page, the `next` relation is typically absent. If the client is on the first page and there is no `prev` link, the UI can disable the "Previous" action. Similarly, no `next` link means the client cannot advance further along the current flow.

Do not emit a `next` link pointing back to the current page as a placeholder. That can trap clients in an infinite loop.

### 7.3. Data changes during page traversal

Offset pagination can cause duplicate or skipped elements if the collection changes while the client moves from one page to another. For example, a new record inserted at the beginning of the collection shifts element positions.

To reduce risk:

- Use a deterministic sort order with a unique tie-breaker such as ID.
- Avoid unstable sorting when elements share equal sort values.
- For continuously changing data, consider cursor or keyset pagination.
- If a consistent snapshot is required, design an appropriate snapshot or query token.

`PagedModel` represents page content and metadata; it does not automatically guarantee snapshot consistency across multiple requests.

## 8. Empty pages and out-of-range pages

A collection may have zero elements, or a client may request a page beyond the available range.

### 8.1. Empty collection

If a query finds no records, `Page<T>` may have:

- Empty content.
- `totalElements = 0`.
- `totalPages = 0`.

The server can still return `PagedModel` with a `self` link. Clients must distinguish an empty collection from a non-existent endpoint.

### 8.2. Out-of-range page

For example, a collection has 95 elements with size 20, yet the client requests `page=10`. The API contract needs to decide how to handle this:

- Return an empty page with metadata reflecting the requested page.
- Clamp to the last page and return the corresponding `self` link.
- Return an error if an out-of-range page is considered an invalid request.

There is no single right choice for every API. What matters is that the behavior is documented and tested. Avoid returning the content of the last page while reporting `number` as 10 in metadata, as clients will misinterpret the position of the content.

### 8.3. Capping page size

Clients should not be allowed to request an arbitrarily huge `size`. Configure default and maximum sizes to control query cost, memory, and response payload. If a client requests beyond the limit, the API can cap to the maximum value or return an error per contract.

## 9. Filtering, sorting, and preserving page consistency

A page is only meaningful when content, metadata, and links all describe the same result set.

Example request:

~~~http
GET /books?category=architecture&page=0&size=10&sort=publishedAt,desc
~~~

In this case:

- Content contains only books in the `architecture` category.
- `totalElements` and `totalPages` metadata are computed over the filtered set.
- The `self` link retains the current `category`, `page`, `size`, and `sort`.
- The `next` link changes `page` while preserving the remaining criteria.

If metadata is computed across all books while content is filtered by category, the client receives incorrect totals. Likewise, if the `next` link drops the filter, the client jumps to a different dataset during traversal.

Sort parameters should be restricted to an allowlist of public properties. Do not concatenate client-supplied column names directly into SQL or dynamic queries without validation.

## 10. Testing PagedModel content and metadata

Pagination tests should verify content elements, metadata, and navigation links.

Example with a controller using `PagedResourcesAssembler` where the service returns a `Page<Book>`:

~~~java
@WebMvcTest(BookController.class)
@Import(BookModelAssembler.class)
class BookControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    BookService service;

    @Test
    void returnsPageContentMetadataAndNavigationLinks() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        Page<Book> page = new PageImpl<>(
            List.of(book(id)),
            PageRequest.of(0, 20, Sort.by("title").ascending()),
            45
        );

        given(service.findAll(any(Pageable.class))).willReturn(page);

        mvc.perform(get("/books")
                .param("page", "0")
                .param("size", "20")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.page.size").value(20))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.totalElements").value(45))
            .andExpect(jsonPath("$.page.totalPages").value(3))
            .andExpect(jsonPath("$._embedded.books[0]._links.self.href")
                .value(endsWith("/books/" + id)))
            .andExpect(jsonPath("$._links.next.href").exists());
    }
}
~~~

The `book(id)` fixture and domain types are components defined by the test application. The `books` relation name must match the DTO's relation configuration.

Main imports for the test:

~~~java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

In real applications, test slices may need to import Spring Data Web configuration or assembler configuration depending on how the project registers beans. Keep the test setup aligned with the application's actual configuration.

### 10.1. Testing first and last pages

The first page should not have a `prev` link:

~~~java
.andExpect(jsonPath("$._links.prev").doesNotExist());
~~~

The last page should not have a `next` link:

~~~java
.andExpect(jsonPath("$._links.next").doesNotExist());
~~~

### 10.2. Testing empty collections

With an empty result, verify metadata and the `self` link:

~~~java
.andExpect(jsonPath("$.page.totalElements").value(0))
.andExpect(jsonPath("$.page.totalPages").value(0))
.andExpect(jsonPath("$._links.self.href").exists());
~~~

Do not assume `_embedded.books` is always present when content is empty. How empty collections are serialized can depend on relation and serializer configuration.

### 10.3. Testing filters and sorting in links

Send a request with filters and sorting, then verify that `self`/`next` links retain the query parameters according to contract. You can check the full URI or parse the query string to avoid depending on parameter ordering.

## 11. Common mistakes when designing PagedModel

| Mistake | Consequence | Remedy |
|---|---|---|
| Confusing Page with PagedModel | Using query result types directly as the API contract | Convert Page through PagedResourcesAssembler |
| Returning only content, omitting metadata | Client does not know position or total pages | Use PagedModel when pagination is needed |
| Returning only metadata, no links | Client must construct URIs manually | Emit appropriate navigation relations |
| Using 1-based number while Spring Data uses 0-based | Page and link mismatch | Standardize on zero-based indexing |
| Treating size as actual element count | Wrong element count shown on the last page | Use content size or numberOfElements |
| Metadata not matching filters | Incorrect total page count | Compute content and metadata over the same result set |
| Next link dropping filter or sort | Client jumps to a different result set | Preserve query parameters in links |
| Emitting next on the last page | Client can loop while navigating | Only emit link when a next page exists |
| Not capping size | Overly large queries and responses | Set default and maximum sizes |
| Unstable sort order | Elements may repeat or disappear between pages | Use sorting with a unique tie-breaker |

## 12. Workflow for building a PagedModel response

When building a paginated endpoint, you can proceed in this order:

1. Identify the collection and supported filter/sort parameters.
2. Accept `Pageable` from the request and cap page size.
3. Query data to obtain `Page<T>`.
4. Create a public DTO for each member.
5. Use `RepresentationModelAssembler` to generate links for each member.
6. Use `PagedResourcesAssembler` to convert Page into PagedModel.
7. Verify metadata accurately reflects the filtered result set.
8. Verify `self`, `first`, `prev`, `next`, and `last` links preserve queries properly.
9. Test the first page, middle pages, last page, empty page, and out-of-range page.
10. Check query performance, size limits, and sort stability.

## 13. Conclusion

`PagedModel<T>` represents a hypermedia page consisting of element content, pagination metadata, and navigation links. Content tells which members belong to the current page; metadata describes position, size, and total results; links let the client move to other pages without building URIs itself.

In Spring Data applications, `Page<T>` is the query result while `PagedResourcesAssembler` converts it into `PagedModel<D>`. Combining a per-member assembler gives each element its own links, while PagedResourcesAssembler creates page-level metadata and links. When content, metadata, and query parameters remain consistent, clients can browse collections over HAL reliably and adapt easily to implementation changes.
