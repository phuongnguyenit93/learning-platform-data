# Resource Collection

A resource collection is a resource representing a group of member resources of the same type or role in the business domain. For example, `/books` can represent the collection of books in a library, while `/books/42` identifies a specific book. A collection has its own URI, representation, and operations; it is not merely a JSON array returned from a controller.

In REST, a collection is a resource that can be read, filtered, paginated, used to create new members, and provide links to its members. Spring HATEOAS supports modeling collections with `CollectionModel`, `PagedModel`, `EntityModel`, and `RepresentationModelAssembler`. These types help organize data, metadata, and navigation links within the same hypermedia representation.

This lesson focuses on collection architecture in Spring HATEOAS APIs: designing collection and member URIs, representing collections, adding links, pagination and filtering, handling empty collections, controlling write operations, and testing HAL contracts.

After this lesson, you will be able to:

- Distinguish a collection resource from a member resource and a plain data array.
- Design URIs and HTTP methods for reading, creating, updating, and deleting members.
- Use CollectionModel, EntityModel, and RepresentationModelAssembler to build representations.
- Generate navigation links for collections and their members.
- Design filtering, sorting, and pagination while preserving hypermedia semantics.
- Test HAL representations, link relations, and empty or paginated collection cases.

## 1. A Collection Is a Resource

Consider a library management application. Users need to browse a list of books, open details for a single book, filter by author, and add a new book. Resources can be organized as follows:

| URI | Identified resource |
|---|---|
| `/books` | Books collection |
| `/books/42` | A single book |
| `/authors/17` | An author |
| `/categories/fiction/books` | Collection of books in the fiction category |

The `/books` collection has its own identifier and representation. Its representation can include the list of members, total count, active filter criteria, and navigation links. Each member such as `/books/42` still has its own URI for direct client access.

A collection can contain all members or only a slice of the set. When data is large, the server typically returns one page of results and links to the next page. Thus, a collection response does not necessarily contain every record in the database.

### 1.1. Collection Resource and Member Resource

These two resource types serve different roles:

- A collection resource represents the set, providing collection-level operations such as querying, filtering, paginating, or creating members.
- A member resource represents a specific item, providing item-level operations such as viewing, updating, or deleting.

For example, `GET /books` reads the collection, while `GET /books/42` reads a single member. When a client sends `POST /books`, the server can create a new member in the collection and return that member's URI via the Location header.

A collection does not have to correspond to a database table. It can be aggregated from multiple sources, be a virtual set scoped by user permissions, or be a filtered view. Public URIs describe resources in the API contract; how the server queries or stores data is an implementation detail.

### 1.2. A Collection Representation Is More Than a List

A simple response might contain only raw data:

~~~json
[
  {
    "id": "42",
    "title": "REST in Practice"
  },
  {
    "id": "43",
    "title": "Designing Web APIs"
  }
]
~~~

The client sees the items but receives no semantic navigation metadata. It may have to construct URIs from IDs, hardcode the next-page path, or read static documentation to discover how to create a book.

A hypermedia representation describes the collection and its links:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/books"
    },
    "create": {
      "href": "https://api.example.com/books"
    }
  },
  "_embedded": {
    "books": [
      {
        "id": "42",
        "title": "REST in Practice",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/42"
          }
        }
      },
      {
        "id": "43",
        "title": "Designing Web APIs",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/43"
          }
        }
      }
    ]
  }
}
~~~

This is an illustrative HAL example. The relation name inside `_embedded` depends on the application's relation configuration. Each member can have its own self link; the collection also has a self link and collection-level action links.

## 2. Designing URIs and HTTP Operations for Collections

A common convention is using plural nouns for collection URIs and identifying members with a path segment:

~~~text
/books
/books/{bookId}
~~~

This convention is easy to read and distinguishes collections from members. More importantly, however, URIs must be stable and semantically consistent. Do not let clients depend on table names or Java class names.

### 2.1. Common Operations

| Request | Target resource | Meaning |
|---|---|---|
| `GET /books` | Collection | Read the collection or a page of the collection |
| `POST /books` | Collection | Request creation of a new member |
| `GET /books/42` | Member | Read a single book |
| `PUT /books/42` | Member | Replace the member representation |
| `PATCH /books/42` | Member | Partially update the member |
| `DELETE /books/42` | Member | Delete the member |

Not every collection supports every operation. A read-only collection may expose only GET. Some collections allow POST to create members but do not allow clients to update or delete directly.

### 2.2. Creating a Member Through a Collection

When a client sends POST to a collection, the server can create a new member:

~~~http
POST /books HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "title": "REST in Practice",
  "authorId": "17"
}
~~~

If creation succeeds, the response typically uses 201 Created and a Location header pointing to the new member:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.com/books/42
Content-Type: application/hal+json

{
  "id": "42",
  "title": "REST in Practice",
  "_links": {
    "self": {
      "href": "https://api.example.com/books/42"
    },
    "collection": {
      "href": "https://api.example.com/books"
    }
  }
}
~~~

The client can follow the URI in Location to read the full representation. If the response body already contains the member's hypermedia representation, the client can immediately use its self link.

POST is typically not idempotent by default. If a client retries the same request due to a timeout, the server could create two books. For creation operations that need retry support, the application can use an idempotency key or a client-supplied identifier under a clearly designed contract.

### 2.3. Collections and Members Can Have Different Permissions

Permission to read a collection does not mean the user has permission to read every member. Likewise, permission to view a member does not mean permission to update or delete it. The server can filter the collection by permissions and emit only links matching the current role.

For example, library staff may see `edit` and `delete` links, while a reader sees only `self` and `reviews`. Even when a link is not advertised, the endpoint must still verify permissions on the server when requests are sent directly.

## 3. Collection Models in Spring HATEOAS

Spring HATEOAS provides types for representing single resources and resource collections.

| Type | Purpose |
|---|---|
| `RepresentationModel<T>` | Base class for attaching links to a representation |
| `EntityModel<T>` | Wraps a content object along with links |
| `CollectionModel<T>` | Wraps a collection of representations along with collection-level links |
| `PagedModel<T>` | Represents a collection with pagination metadata |
| `Link` | Represents a URI along with a relation |
| `RepresentationModelAssembler<T, D>` | Converts a domain object or DTO into a hypermedia model |

Key point: `CollectionModel` represents the collection resource; each element inside can be a plain DTO or a linked model such as `EntityModel`. When each member needs its own links, `CollectionModel<EntityModel<BookRepresentation>>` is a clean choice.

### 3.1. Defining a Public DTO

Do not serialize JPA entities directly into API representations by default. DTOs let you control which fields are exposed and decouple the API contract from persistence structure.

~~~java
public record BookRepresentation(
    UUID id,
    String title,
    String authorName
) {}
~~~

A DTO can be annotated with a relation to define the name used in collection embedding:

~~~java
@Relation(value = "book", collectionRelation = "books")
public record BookRepresentation(
    UUID id,
    String title,
    String authorName
) {}
~~~

The `@Relation` annotation belongs to the `org.springframework.hateoas.server.core` package. Relation names should align with the contract used by clients. If the application uses a custom relation strategy, define it clearly and test the serialized relation names.

### 3.2. Creating Members with RepresentationModelAssembler

The assembler converts the domain object into an `EntityModel` and adds the self link and collection link:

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
            linkTo(methodOn(BookController.class).one(id)).withSelfRel(),
            linkTo(methodOn(BookController.class).all())
                .withRel(IanaLinkRelations.COLLECTION)
        );
    }
}
~~~

The assembler centralizes transformation and link building. Controllers do not need to repeat link-building logic everywhere a member is returned. If the member representation needs state-dependent links such as `publish` or `archive`, the assembler can add them based on business state.

### 3.3. Creating a CollectionModel

The controller can return a collection using `toCollectionModel`:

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
    public CollectionModel<EntityModel<BookRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(BookController.class).all()).withSelfRel());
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

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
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

`Book` and `BookService` are domain types in this example. In a real project, replace them with the corresponding models and services.

The `toCollectionModel` method invokes the assembler for each element and gathers the models into a collection. The self link is added at the collection level; each member's self link is created inside `toModel`. These two link levels serve distinct purposes.

If the controller returns only `CollectionModel<BookRepresentation>`, the collection can still carry collection-level links, but individual elements will not have their own links. Choose the return type based on client navigation needs.

## 4. Links at the Collection and Member Levels

A collection representation typically includes distinct groups of links:

- Collection navigation links: `self`, `next`, `prev`, `first`, `last`.
- Relationship links to other resources: `search`, `categories`, `authors`.
- Collection-level action links: `create`, `import`, or `bulk-update`, if supported by the business domain.
- Member-level links: `self`, `author`, `reviews`, `edit`, `delete`.

Not every link has to appear in every response. Links should reflect current capabilities and permissions. If a collection is read-only, omit the create link. If a member is archived, omit the edit link if business rules forbid modification.

### 4.1. Standard Relations and Custom Relations

Spring HATEOAS provides `IanaLinkRelations` for standard supported relations, for example:

~~~java
.withRel(IanaLinkRelations.SELF)
.withRel(IanaLinkRelations.COLLECTION)
~~~

Domain-specific relations such as `create`, `publish`, `archive`, or `reviews` are custom relations. Their semantics must be defined in the API contract. For public APIs, URI relations can define long-lived semantics, or CURIEs can shorten relation names in HAL.

Do not reuse the same relation for two different actions. Clients need to interpret `rel` independently of the concrete URI.

### 4.2. An Empty Collection Is Still a Resource

A collection does not cease to exist when it has no members. For example, `GET /books` can return an empty collection with a self link and a create link if the user is allowed to add books.

Clients should not assume a collection does not exist simply because the item list is empty. Distinguish:

- Collection exists with no members yet: typically returns 200 with an empty collection representation.
- Member does not exist: member endpoint typically returns 404.
- Collection does not exist or is not exposed: response depends on the API contract, potentially 404.

With HAL, the serializer can place members inside `_embedded`. When the collection is empty, the embedded section may be omitted or rendered as an empty array depending on serialization configuration. Clients should handle the case of zero members while still reading collection-level links.

## 5. Filtering and Sorting Collections

Collections often support query parameters so clients can select a subset or desired ordering:

~~~http
GET /books?author=17&sort=title,asc HTTP/1.1
Accept: application/hal+json
~~~

Query parameters are part of the URI representing the filtered collection. The self link in the response should point to the exact collection variant being returned, including active filter and sort criteria.

For example, the controller can accept parameters:

This is a variant of the `all()` method from the previous controller example: when supporting filtering, replace the parameterless signature with one accepting these query parameters.

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
public CollectionModel<EntityModel<BookRepresentation>> all(
        @RequestParam(required = false) UUID authorId,
        @RequestParam(defaultValue = "title") String sort) {

    List<Book> books = service.findBooks(authorId, sort);

    return assembler.toCollectionModel(books)
        .add(linkTo(methodOn(BookController.class).all(authorId, sort))
            .withSelfRel());
}
~~~

When generating the self link with `methodOn`, Spring HATEOAS derives the URI from the mapping and passed parameters. This avoids manual query string concatenation. When multiple optional parameters exist, maintain a consistent representation for default values and active criteria.

Validate and restrict filter/sort parameters on the server. Never accept arbitrary column names and concatenate them directly into SQL statements. Map public options such as `title` and `createdAt` to an allowlisted set of sortable properties.

## 6. Pagination with PagedModel

When a collection has many members, returning all of them in a single response increases latency, memory usage, and network traffic. Pagination limits how many items are read at once and lets clients step through the set page by page.

A request can use query parameters:

~~~http
GET /books?page=0&size=20&sort=title,asc HTTP/1.1
Accept: application/hal+json
~~~

A paginated response typically needs:

- The contents of the current page.
- Metadata such as current page number, page size, total elements, and total pages.
- Links to first, previous, current, next, and last pages where applicable.

### 6.1. Using Spring Data's PagedResourcesAssembler

If the application uses Spring Data, you can use `PagedResourcesAssembler` to convert a `Page<T>` into a `PagedModel<D>`. For example:

~~~java
@GetMapping
public PagedModel<EntityModel<BookRepresentation>> all(
        Pageable pageable,
        PagedResourcesAssembler<Book> pagedAssembler) {

    Page<Book> page = service.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
~~~

In this example, `assembler` is the `BookModelAssembler` defined earlier. `PagedResourcesAssembler` builds the paginated representation and navigation links based on the current request. This class comes from Spring Data Web, so the application requires the appropriate Spring Data dependency; it does not come from standalone Spring HATEOAS alone.

Commonly used imports:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
~~~

Spring Data can automatically integrate pagination with Spring MVC in a Spring Boot application with web support configured. Check your configuration if Pageable or PagedResourcesAssembler is not injected.

### 6.2. Understanding Pagination Links

A paginated HAL response may have an illustrative structure like this:

~~~json
{
  "_embedded": {
    "books": [
      {
        "id": "42",
        "title": "REST in Practice",
        "_links": {
          "self": {
            "href": "https://api.example.com/books/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/books?page=1&size=20"
    },
    "first": {
      "href": "https://api.example.com/books?page=0&size=20"
    },
    "prev": {
      "href": "https://api.example.com/books?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.com/books?page=2&size=20"
    },
    "last": {
      "href": "https://api.example.com/books?page=4&size=20"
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

This is an example structure, not a fixed response across every version or serializer configuration. The first page has no prev link; the last page has no next link. Clients should check for the presence of relations rather than calculating page numbers and constructing URIs manually.

If the set mutates while a client traverses pages, offset pagination can cause items to be duplicated or skipped. For continuously updated datasets, consider cursor/keyset pagination. In that case, the next link carries a server-generated cursor and the client simply follows that link.

## 7. Collections and Contract Evolvability

Collections often evolve over time: adding filters, changing pagination schemes, adding metadata, or changing internal paths. Hypermedia reduces client coupling to URI structure when clients rely on returned relations and hrefs.

Some guidelines:

1. Keep relations semantically stable. If `next` means the next page, do not repurpose it for another action.
2. Allow clients to ignore unknown relations. Older clients can continue using the links they understand.
3. Do not require clients to parse hrefs to extract page numbers, IDs, or filters. Treat hrefs as opaque URIs.
4. Preserve public data fields or establish a versioning strategy for breaking changes.
5. When changing URI structures, update links generated by controllers or configuration so clients still follow relations.
6. Verify that links use the proper public host, scheme, and context path when the API runs behind a proxy or gateway.

If clients rely on hardcoded query parameters, renaming `page` to `cursor` can break them. If clients follow the server-provided next link, the server can change how the next position is encoded without forcing clients to understand that encoding.

Hypermedia alone does not solve every compatibility problem. Renaming data fields, changing data types, or altering relation semantics can still break clients. Evaluate data and behavioral contracts together with links.

## 8. Testing Collections with MockMvc

Collection tests should verify both data and hypermedia structure. For the `GET /books` endpoint, you can verify status, media type, the collection self link, and member self links:

~~~java
@WebMvcTest(BookController.class)
@Import(BookModelAssembler.class)
class BookControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    BookService service;

    @Test
    void returnsCollectionWithNavigationLinks() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.findAll()).willReturn(List.of(book(id)));

        mvc.perform(get("/books").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.books[0]._links.self.href")
                .value(endsWith("/books/" + id)));
    }
}
~~~

The fixture `book(id)` is a test helper constructing a domain object. The name `books` in the JSON path depends on the configured collection relation, such as via `@Relation(collectionRelation = "books")`.

Commonly used test imports:

~~~java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

For an empty collection, verify that the response still has the expected status and self link. Do not automatically assume the serializer always emits `_embedded.books` as an empty array; verify the exact convention published by the application.

For paginated collections, verify page metadata and the corresponding navigation relations. On the first page, prev should be absent; on the last page, next should be absent. Additionally, test member creation requests to confirm 201 Created and a Location header pointing to the new member URI.

## 9. Common Mistakes When Designing Collections

| Mistake | Consequence | How to address |
|---|---|---|
| Returning a plain JSON array for a navigable collection | Clients cannot discover collection or member links | Use CollectionModel and EntityModel where appropriate |
| Having only a self link on the collection | Clients still have to build member URIs manually | Add a self link to each member |
| Using the collection link instead of member links | Clients do not know the URI of a specific item | Emit member links per representation |
| Returning unbounded datasets | Increased load and latency | Support pagination or cursors |
| Building next links via string concatenation | Risk of losing filters, sorting, or context path | Use assemblers or PagedResourcesAssembler |
| Treating an empty collection as nonexistent | Clients misinterpret resource state | Return an empty collection representation per contract |
| Emitting a create link to unauthorized users | Client UI displays invalid operations | Emit links per permissions and still enforce authorization on the server |
| Using inconsistent relations | Clients struggle to interpret links | Define and stabilize relations |
| Treating pagination metadata as navigation links | Clients have to construct the next page URI manually | Emit first, prev, next, and last relations |

## 10. Process for Designing a Collection Resource

When building a new collection, you can follow this sequence:

1. Identify which group of resources the collection represents and who can access it.
2. Choose stable collection and member URIs.
3. Determine which operations are supported at the collection and member levels.
4. Design public DTOs for members and collection metadata.
5. Use RepresentationModelAssembler to build member representations with self and related links.
6. Use CollectionModel to return the collection; use PagedModel when pagination is needed.
7. Define relations for collection, members, actions, and navigation.
8. Preserve filters, sorting, and pagination in self/next links so clients can follow links.
9. Test populated collections, empty collections, first/last pages, access permissions, and member creation.
10. Assess compatibility impact when changing relations, query parameters, or representation structure.

## 11. Conclusion

A resource collection is a resource with its own URI, representation, and collection-level operations. It connects member resources while retaining its own semantics: a collection can be read, filtered, paginated, and used to create new members. A hypermedia API should surface both collection-level and member-level links so clients can discover workflows.

Spring HATEOAS provides CollectionModel, EntityModel, PagedModel, and RepresentationModelAssembler to structure these representations. When relations are clear, links reflect state, and pagination links are generated accurately, clients can traverse collections without coupling to internal URI layouts. The server remains responsible for bounding queries, enforcing authorization, and protecting write operations.
