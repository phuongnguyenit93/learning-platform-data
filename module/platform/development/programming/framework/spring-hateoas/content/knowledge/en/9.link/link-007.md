# Link profile

In Spring HATEOAS, `Link` does not only contain a URI and a relation. A link can also carry metadata that helps the client better understand the target resource. One such attribute is `profile`: it provides a URI identifying the semantic profile of the resource the link points to.

A profile describes additional conventions, constraints, or extensions that apply to a resource representation. For example, an API may publish book resources under a `book` profile, defining the meaning of the `isbn` field, rules for normalizing author names, and how to interpret publication status. Clients that understand the profile can process the representation using those additional conventions; clients unfamiliar with the profile can still process the resource using the base semantics of the media type.

Spring HATEOAS provides `Link.withProfile(String)` to attach a profile to a link and `Link.getProfile()` to read this value. When serialized as HAL, the link's profile is represented by the `profile` property inside the Link Object. Distinguish this attribute from the link relation named `profile`: the two mechanisms are related, but they answer different questions.

After this lesson, you will be able to:

- Explain what a semantic profile is and what it adds to a media type.
- Distinguish `Link.profile` from the `profile` link relation.
- Attach a profile to a link using `withProfile(...)` and read it using `getProfile()`.
- Create links with profiles in Spring HATEOAS and verify the HAL output.
- Design stable profile URIs, document contracts clearly, and support clients unfamiliar with the profile.
- Avoid using profiles as a substitute for relations, media types, or authorization mechanisms.

## 1. What is a profile in hypermedia?

A media type describes the format and basic semantics of a representation. For example:

- `application/json`: JSON data.
- `application/hal+json`: JSON following HAL hypermedia conventions.

However, a media type does not define all the rules of each business domain. Two APIs both returning HAL JSON may use different fields and conventions. A profile helps identify those additional semantics without creating a new media type for every variant.

For example, a library API can publish a book representation under a profile:

~~~text
https://api.example.com/profiles/book
~~~

The profile document can describe:

- `isbn` is a normalized ISBN-13 code.
- `publicationDate` uses ISO 8601 dates.
- `status` only accepts the values DRAFT, PUBLISHED, or ARCHIVED.
- `author` is a relation to the author representation.
- Additional rules when clients display or process book data.

A profile does not change the base meaning of the media type. It adds conventions that profile-aware clients can use to process the representation more accurately. A client that does not understand the profile must still be able to process the representation according to the media type's base contract.

### 1.1. Profiles are identified by URI

A profile is identified by a URI. That URI acts as an identifier; it does not have to be an HTTP-accessible page. However, for APIs with external clients, it is good practice to provide documentation at the profile URI so developers can learn the conventions.

A profile URI should:

- Be stable over the long term.
- Have a clear meaning and not be reused for another contract.
- Describe the additional conventions concretely.
- Optionally be documented in HTML, JSON, or a machine-readable format.
- Be managed as part of the API contract.

Do not use a profile URI as the URI of an individual record. For example, the profile URI `https://api.example.com/profiles/book` identifies the contract of a book representation; the URI `https://api.example.com/books/42` identifies a specific book.

### 1.2. A profile does not replace the media type

Media type and profile have distinct roles:

| Attribute | Question answered | Example |
|---|---|---|
| Media type | In what format is the representation encoded? | `application/hal+json` |
| Profile | Which additional semantic conventions apply? | `https://api.example.com/profiles/book` |
| Relation | How does the target resource relate to the current resource? | `author`, `self`, `reviews` |
| href | Which URI does the client access? | `/books/42` |

Do not use a profile to state that content is JSON or HAL. That is the media type's responsibility. Nor should you use a profile to replace a relation: a relation tells why the link exists, whereas a profile describes the semantics of the representation at the link target.

## 2. The profile attribute of a Link

Spring HATEOAS represents links with the `org.springframework.hateoas.Link` class. In addition to `href` and `rel`, this class supports metadata such as:

- `type`: media type hint for the representation at the target URI.
- `title`: human-readable label for the link.
- `hreflang`: language of the target resource.
- `name`: additional name to distinguish links with the same relation.
- `deprecation`: URI providing information that the link will stop being supported.
- `profile`: URI identifying the profile of the target resource.

For example, a link to an author can indicate that the target is HAL JSON following the author profile:

~~~json
{
  "_links": {
    "author": {
      "href": "https://api.example.com/authors/17",
      "type": "application/hal+json",
      "profile": "https://api.example.com/profiles/author",
      "title": "Author of the book"
    }
  }
}
~~~

Clients can read the metadata before accessing the URI. `type` hints at the expected representation format; `profile` hints at the additional conventions applying to the author representation.

### 2.1. A link's profile describes the target resource

This is the most important point: the `profile` attribute in a Link Object describes the profile of the resource at `href`.

Example:

~~~json
{
  "id": "42",
  "title": "REST in Practice",
  "_links": {
    "author": {
      "href": "/authors/17",
      "profile": "https://api.example.com/profiles/author"
    }
  }
}
~~~

The `author` profile applies to the representation at `/authors/17`. It does not mean the current book resource conforms to the author profile. The current resource is a book; the `author` link points to an author resource.

Similarly, if the `self` link has a profile:

~~~json
{
  "id": "42",
  "title": "REST in Practice",
  "_links": {
    "self": {
      "href": "/books/42",
      "profile": "https://api.example.com/profiles/book"
    }
  }
}
~~~

Then that profile describes the representation of the book resource itself at the `self` URI.

### 2.2. Profile is optional metadata

Not every link needs a profile. Add a profile only when it helps clients understand the contract of the target resource. A link to a simple help page may not need a profile. A link to a business resource with specific structure and conventions can benefit from a profile.

Do not attach a profile merely because the API defines a profile URI. Ensure that the profile actually applies to the link's target representation.

## 3. Attaching profile with Spring HATEOAS

Spring HATEOAS provides the method:

~~~java
Link withProfile(@Nullable String profile)
~~~

The method takes a profile URI string and returns a new `Link` with the updated profile attribute. `Link` is a value object; the `with...` methods create a copy with new metadata. Therefore, assign the returned result to a variable or chain the next call.

### 3.1. Creating a Link with a profile

~~~java
private static final String AUTHOR_PROFILE =
    "https://api.example.com/profiles/author";

Link authorLink = Link.of("/authors/17", "author")
    .withType("application/hal+json")
    .withProfile(AUTHOR_PROFILE)
    .withTitle("Author of the book");
~~~

In the example:

- `Link.of(..., "author")` creates a link with the `author` relation.
- `withType(...)` describes the expected media type of the target resource.
- `withProfile(...)` attaches the profile of the target resource.
- `withTitle(...)` adds a human-readable label.

You can generate links from controller mappings instead of writing URIs manually:

~~~java
private static final String BOOK_PROFILE =
    "https://api.example.com/profiles/book";

Link selfLink = linkTo(
    methodOn(BookController.class).one(bookId)
).withSelfRel()
 .withType("application/hal+json")
 .withProfile(BOOK_PROFILE);
~~~

Main imports:

~~~java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

The `methodOn` call describes the controller method and arguments so Spring HATEOAS can construct the URI from the mapping. It does not execute the controller's business logic.

### 3.2. Reading profile from a Link

You can retrieve the attached profile using `getProfile()`:

~~~java
String profile = authorLink.getProfile();
~~~

The value may be `null` if the link has no profile. Therefore, when handling links from sources not fully under the application's control, check the value before using it:

~~~java
String profile = authorLink.getProfile();

if (profile != null) {
    profileRegistry.lookup(profile)
        .ifPresent(profileDefinition -> process(authorLink, profileDefinition));
}
~~~

The example assumes the application has a `profileRegistry` to look up profiles known to the client. Do not arbitrarily download and execute every profile URI received from an API. A profile URI is contract data; the client can match it against a list of supported profiles or read documentation according to application policy.

### 3.3. Updating or removing a profile

Because `withProfile` returns a new `Link`, you can replace the profile with another value:

~~~java
Link revised = authorLink.withProfile(
    "https://api.example.com/profiles/author-v2"
);
~~~

To clear the profile, the API allows passing `null`:

~~~java
Link withoutProfile = authorLink.withProfile(null);
~~~

When changing the profile of a published link, treat it as a contract change. Clients may rely on the old profile URI to apply processing rules. Maintain the old profile or provide a migration path if clients are using it.

## 4. Distinguishing Link.profile and the profile relation

Spring HATEOAS allows creating a link with any relation, including the relation named `profile`. This relates to RFC 6906, which defines the `profile` link relation type. RFC 6906 is an Informational document of the RFC Series, not an Internet Standards Track specification.

The following two cases have different meanings.

### 4.1. The profile attribute of a link

Use `withProfile(...)` when you want to state that the resource at `href` conforms to a profile:

~~~java
Link author = Link.of("/authors/17", "author")
    .withProfile("https://api.example.com/profiles/author");
~~~

HAL:

~~~json
{
  "_links": {
    "author": {
      "href": "/authors/17",
      "profile": "https://api.example.com/profiles/author"
    }
  }
}
~~~

Here, `author` is the relation; the `profile` attribute describes the representation at the target URI.

### 4.2. The relation named profile

Use the `profile` relation when the current representation wants to advertise that it conforms to a profile:

~~~java
Link profileDocumentation = Link.of(
    "https://api.example.com/profiles/book",
    "profile"
).withTitle("Book representation conventions");

model.add(profileDocumentation);
~~~

HAL:

~~~json
{
  "id": "42",
  "title": "REST in Practice",
  "_links": {
    "self": {
      "href": "/books/42"
    },
    "profile": {
      "href": "https://api.example.com/profiles/book",
      "title": "Book representation conventions"
    }
  }
}
~~~

The `profile` relation indicates that the current representation conforms to the profile identified by the target URI. According to RFC 6906, this URI is primarily an identifier; it may point to an accessible document, though it is not required to be dereferenceable.

### 4.3. Quick comparison

| Declaration | Question answered | Profile scope |
|---|---|---|
| `link.withProfile(uri)` | Which profile does the resource at `href` conform to? | The link's target resource |
| `Link.of(profileUri, "profile")` | Which profile does the current representation conform to? | The representation containing the link |
| `link.withRel("author")` | What is the target resource relative to the source? | Does not declare a profile |
| `link.withType("application/hal+json")` | What format is expected at the target? | Does not declare a profile |

Do not replace `withProfile(uri)` with `withRel("profile")` out of habit. Determine whether you are describing the profile of the target resource or advertising the profile of the current representation.

## 5. Integrating profile into an assembler

Suppose a library API has book and author DTOs. Book and author profiles are defined separately:

~~~java
public record BookRepresentation(
    UUID id,
    String title,
    String isbn,
    String status
) {}

public record AuthorRepresentation(
    UUID id,
    String displayName
) {}
~~~

The assembler creates a `self` link for the book and an `author` link with its own profile:

~~~java
@Component
public class BookModelAssembler
        implements RepresentationModelAssembler<Book, EntityModel<BookRepresentation>> {

    private static final String BOOK_PROFILE =
        "https://api.example.com/profiles/book";

    private static final String AUTHOR_PROFILE =
        "https://api.example.com/profiles/author";

    @Override
    public EntityModel<BookRepresentation> toModel(Book book) {
        UUID id = book.getId();
        UUID authorId = book.getAuthor().getId();

        Link self = linkTo(
            methodOn(BookController.class).one(id)
        ).withSelfRel()
         .withType("application/hal+json")
         .withProfile(BOOK_PROFILE);

        Link author = linkTo(
            methodOn(AuthorController.class).one(authorId)
        ).withRel("author")
         .withType("application/hal+json")
         .withProfile(AUTHOR_PROFILE);

        return EntityModel.of(
            new BookRepresentation(
                id,
                book.getTitle(),
                book.getIsbn(),
                book.getStatus().name()
            ),
            self,
            author
        );
    }
}
~~~

When serialized as HAL, each link carries the profile corresponding to the representation type at its target:

~~~json
{
  "id": "42",
  "title": "REST in Practice",
  "isbn": "9780132350884",
  "status": "PUBLISHED",
  "_links": {
    "self": {
      "href": "/books/42",
      "type": "application/hal+json",
      "profile": "https://api.example.com/profiles/book"
    },
    "author": {
      "href": "/authors/17",
      "type": "application/hal+json",
      "profile": "https://api.example.com/profiles/author"
    }
  }
}
~~~

The profile on the `self` link describes the book representation; the profile on the `author` link describes the author representation. Do not use the book profile on the author link just because that link appears inside the book representation.

The `Book`, `BookController`, `AuthorController`, and DTO types are domain components of the example. In a real project, substitute your corresponding types and mappings.

## 6. Designing profile documentation

A useful profile should state the additional conventions that clients can apply. For example, documentation at `https://api.example.com/profiles/book` might describe:

| Element | Convention |
|---|---|
| `id` | Book identifier, UUID format |
| `isbn` | Normalized ISBN-13, without separators |
| `title` | Display title, non-empty |
| `status` | DRAFT, PUBLISHED, or ARCHIVED |
| `author` | Link relation to the author resource |
| `reviews` | Link relation to the review collection |

Profiles can be published as HTML documentation for developers, JSON Schema, or another machine-readable document. The document format is an API decision; RFC 6906 does not prescribe a specific schema for profile content.

### 6.1. Profile is not automatic schema validation

Attaching a profile URI to a link does not cause Spring to automatically validate whether the content conforms to the profile. Spring HATEOAS only stores the metadata and serializes it. Data validation must be performed at the appropriate layers:

- Bean Validation validates input data constraints.
- Service or domain layers validate business rules.
- JSON Schema or contract tools can describe the representation structure.
- Contract tests verify that actual responses match the published profile.

A profile helps clients recognize conventions. It does not enforce those conventions itself.

### 6.2. Multiple profiles can be combined

A representation can conform to multiple additional profiles. For example, a book resource might follow a base `book` profile and a `digital-publication` profile for fields related to electronic publishing.

Choose a way to advertise multiple profiles consistent with the media type and hypermedia format in use. RFC 6906 allows expressing links to multiple profiles. Meanwhile, `Link.withProfile(String)` accepts a single string for a link's `profile` attribute. Do not manually concatenate multiple URIs into this string unless the media type contract explicitly defines how to parse lists.

## 7. Profile and API evolution

Profiles are useful when an API wants to add conventions while keeping the media type and core semantics stable. However, a profile is also part of the contract that clients may depend on.

Some design principles:

1. Use distinct URIs for profiles with different meanings.
2. Do not silently change the semantics of a published profile URI.
3. If conventions change incompatibly, create a new profile and define a migration path.
4. Maintain baseline processing capability for clients that do not understand the profile.
5. Do not use profiles as an authorization or authentication mechanism.
6. Ensure a profile attached to a link accurately describes the target resource.
7. Document how profiles relate to relations and media types.

For example, when the `book-v1` profile specifies that `status` only has three values, adding a new status can affect clients that implemented logic based on that profile. If a change is breaking, release a `book-v2` profile or clearly define extensibility rules so older clients ignore unknown values.

Do not change the profile documentation content at the same URI in a way that causes older clients to interpret it differently. A profile URI should remain stable as a contract identifier.

## 8. Testing profile in HAL responses

Tests should verify that profiles are attached to the right links, not only check URIs and relations.

Example testing `self` and `author` links:

~~~java
@WebMvcTest(BookController.class)
@Import(BookModelAssembler.class)
class BookControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    BookService service;

    @Test
    void publishesProfilesForLinkTargets() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(bookWithAuthor(id));

        mvc.perform(get("/books/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.profile")
                .value("https://api.example.com/profiles/book"))
            .andExpect(jsonPath("$._links.author.profile")
                .value("https://api.example.com/profiles/author"));
    }
}
~~~

Main imports:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

The fixture `bookWithAuthor(id)` is a test-data helper function of the application. Beyond the example above, you should check:

- Links without a profile do not emit a `profile` field in HAL.
- The `self` link's profile accurately describes the current resource's representation.
- A relational link's profile accurately describes the target resource type.
- The `profile` relation is serialized separately when the API advertises the profile of the current representation.
- The profile URI is not confused with the `href` of a specific resource.
- Profile changes are treated as contract changes and covered by compatibility tests.

You can test the value object directly without running HTTP:

~~~java
Link link = Link.of("/authors/17", "author")
    .withProfile("https://api.example.com/profiles/author");

assertEquals(
    "https://api.example.com/profiles/author",
    link.getProfile()
);
~~~

MockMvc verifies link serialization in a Spring MVC application. Value object tests verify that metadata is created properly before serialization. The two kinds of tests complement each other.

## 9. Common mistakes when using profile

| Mistake | Consequence | Resolution |
|---|---|---|
| Confusing `profile` with `relation` | Clients cannot identify the link's meaning | Distinguish the roles of `rel` and `profile` |
| Attaching the source profile to every link | Profile does not match the target resource | Choose the profile according to the representation type at `href` |
| Using `profile` instead of media type | Clients do not know the data format | Declare `type` and `profile` separately |
| Assuming a profile URI must always be downloaded | Clients may make unnecessary requests | Treat the URI primarily as an identifier |
| Assuming Spring validates profiles automatically | Non-conforming data can still be returned | Use validation and contract tests |
| Silently changing an old profile's content | Older clients may misprocess representations | Keep profiles stable or publish a new profile |
| Using `profile` as access control | Creates security misconceptions | Perform authentication and authorization on the server |
| Attaching the same profile to different target types | Misleading metadata | Verify the profile per target resource |

## 10. Workflow for applying profile to a Link

When adding profiles to a Spring HATEOAS API, you can follow this sequence:

1. Identify the additional semantic conventions that clients need to know.
2. Define a stable profile URI and write documentation for it.
3. Determine whether the profile describes the current representation or a link's target resource.
4. If describing the target, use `Link.withProfile(uri)`.
5. If advertising the current representation's profile, add a link with the `profile` relation.
6. Use `withType(...)` separately if you need to describe the target's media type.
7. Verify that the profile does not alter the base semantics of the media type.
8. Test the profile at the `Link` level and in HAL responses.
9. Manage profile changes as API contract changes.

## 11. Conclusion

The `profile` attribute of a Spring HATEOAS `Link` provides a URI identifying additional semantic conventions of the resource at `href`. The API uses `withProfile(...)` to set the metadata and `getProfile()` to read that value. When serialized as HAL, the `profile` attribute appears inside the Link Object and helps clients identify the target resource's profile.

Clearly distinguish the `Link.profile` attribute from the RFC 6906 `profile` relation. The `profile` attribute describes the link's target resource; the `profile` relation advertises the profile that the representation containing the link conforms to. When profile URIs are stable, documented, and applied with the proper scope, Spring HATEOAS helps APIs publish clearer semantic contracts while preserving media types and baseline compatibility.

## References

- [Spring HATEOAS — Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html): `withProfile` and `getProfile` methods.
- [RFC 6906 — The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906): profile concepts and the `profile` relation.
- [JSON Hypertext Application Language — HAL draft](https://datatracker.ietf.org/doc/html/draft-kelly-json-hal-09): the `profile` attribute of a HAL Link Object.
