# Breaking Reference Cycles by Designing DTOs or Ignoring Properties

In Java, objects can reference one another. A `User` has a list of `Post` objects, while each `Post` holds a reference to the `User` who created it. This model makes sense in memory, but when Jackson serializes the entire object graph into JSON, it can follow the references indefinitely:

~~~text
User
  |
  +-- posts
        |
        +-- Post
              |
              +-- author
                    |
                    +-- posts
                          |
                          +-- Post
                                |
                                +-- author
                                      ...
~~~

JSON is a tree structure, whereas an object graph in Java can be a cyclic graph. If bidirectional relationships are not controlled, Jackson can encounter reference cycle errors, excessive recursion depth, or produce huge payloads with duplicated data.

There are two common approaches:

- **Design DTOs from the API's perspective**: include only the necessary data in the response, typically replacing a back-referenced object with a summary DTO or an ID.
- **Ignore properties causing loops**: use annotations such as `@JsonIgnore` or `@JsonIgnoreProperties` to stop Jackson from following an unnecessary branch.

Jackson also has specialized mechanisms like `@JsonManagedReference`/`@JsonBackReference` and `@JsonIdentityInfo` when part of the object graph relationship must be preserved. Choosing a mechanism depends on the JSON shape the consumer expects, reverse deserialization requirements, and the API contract.

## 1. Why can an object graph create reference cycles?

A bidirectional relationship model frequently appears in data management applications:

~~~java
public class User {
    private Long id;
    private String name;
    private List<Post> posts;

    // constructors, getters, setters
}

public class Post {
    private Long id;
    private String title;
    private User author;

    // constructors, getters, setters
}
~~~

`User` holds a list of posts. Each `Post` holds its author, a `User`. If the user has a post and the post points back to that same user, the two objects form a cycle.

Object creation example:

~~~java
User user = new User(1L, "Linh");
Post post = new Post(10L, "Jackson basics", user);

user.setPosts(List.of(post));
~~~

In-memory relationship:

~~~text
user ──posts[0]──> post
  ^                  |
  |                  |
  +------author------+
~~~

When calling:

~~~java
String json = mapper.writeValueAsString(user);
~~~

Jackson begins writing `User`, enters `posts`, writes `Post`, continues into `author`, and encounters `User` again. Without reference management rules, the process can repeat.

This is not an input JSON syntax error. It is the problem of converting a cyclic object graph into the JSON format, which lacks direct object references.

You should distinguish:

- **True reference cycle**: an object can follow references and return to itself.
- **Deeply nested data without cycles**: each branch terminates, though it can still produce very large JSON.
- **Same object referenced from multiple places**: the graph has shared references without necessarily having cycles. Jackson may serialize the object repeatedly across branches if object identity is not used.

The handling approach should be based on the actual structure, not just seeing two classes reference each other.

## 2. Designing DTOs to cut the graph by response needs

For APIs, a response DTO is usually the easiest approach to control. The DTO describes the data consumers need to receive, rather than serializing raw entities or domain objects.

For instance, a response listing a user's posts might only need the ID and title of each post. There is no need to place the entire `author` back inside each `Post`.

~~~java
public record UserResponse(
    Long id,
    String name,
    List<PostSummaryResponse> posts
) {}

public record PostSummaryResponse(
    Long id,
    String title
) {}
~~~

Mapper converting from entity to DTO:

~~~java
public UserResponse toUserResponse(User user) {
    List<PostSummaryResponse> posts = user.getPosts().stream()
        .map(post -> new PostSummaryResponse(
            post.getId(),
            post.getTitle()
        ))
        .toList();

    return new UserResponse(
        user.getId(),
        user.getName(),
        posts
    );
}
~~~

Output JSON:

~~~json
{
  "id": 1,
  "name": "Linh",
  "posts": [
    {
      "id": 10,
      "title": "Jackson basics"
    }
  ]
}
~~~

There is no `author` property in `PostSummaryResponse`, so the graph is cut at the DTO boundary. Jackson only serializes the DTO's fields; it does not go back to the original `User` entity.

If an endpoint needs author information inside each post, use an author summary DTO:

~~~java
public record AuthorSummaryResponse(
    Long id,
    String name
) {}

public record PostResponse(
    Long id,
    String title,
    AuthorSummaryResponse author
) {}
~~~

`AuthorSummaryResponse` does not contain the `posts` list. Thus, the response still conveys the needed relationship without creating a cycle.

The design principle is that each DTO represents a bounded view. When a child object needs a back reference to its parent, decide whether the API truly needs the entire parent object, a few summary fields, or just an ID.

## 3. Breaking reference cycles with an ID DTO

In many APIs, a back reference only needs an ID:

~~~java
public record PostResponse(
    Long id,
    String title,
    Long authorId
) {}
~~~

Mapping:

~~~java
public PostResponse toPostResponse(Post post) {
    return new PostResponse(
        post.getId(),
        post.getTitle(),
        post.getAuthor().getId()
    );
}
~~~

JSON:

~~~json
{
  "id": 10,
  "title": "Jackson basics",
  "authorId": 1
}
~~~

This approach has several benefits:

- Smaller and easier-to-cache JSON.
- No repetition of `User` information in every `Post`.
- Does not create reference cycles.
- Consumers can call another endpoint if they need author details.
- The contract clearly expresses the relationship via an ID.

If the API needs both summary info and an ID, you can create a small `AuthorSummaryResponse`. Avoid reusing an overly large DTO that carries unnecessary backward relationships.

## 4. Using @JsonIgnore to exclude a loop-causing property

If you just need to remove a property from JSON, `@JsonIgnore` is straightforward:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Post {
    private Long id;
    private String title;

    @JsonIgnore
    private User author;

    // getters and setters
}
~~~

When serializing `Post`, Jackson skips `author`. As a result, traversal does not go back from `Post` to `User`.

Another way is placing the annotation on the getter:

~~~java
@JsonIgnore
public User getAuthor() {
    return author;
}
~~~

Jackson merges metadata from fields, getters, setters, and constructors into a single logical property. Therefore, place annotations consistently on the accessor/property used by your application and test both serialization and deserialization directions.

The output JSON becomes just:

~~~json
{
  "id": 10,
  "title": "Jackson basics"
}
~~~

`@JsonIgnore` normally affects both serialization and deserialization of the logical property. If the application needs to accept `author` when reading JSON without emitting `author` in the response, choose an explicit access policy instead of assuming `@JsonIgnore` only excludes the field on write.

## 5. Omitting a property from output while still allowing input

`@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)` lets Jackson accept a property during deserialization without writing it out to JSON:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public class PostRequest {
    private Long id;
    private String title;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private User author;

    // getters and setters
}
~~~

With `WRITE_ONLY`:

- Deserialization: Jackson can populate `author` from JSON.
- Serialization: Jackson excludes `author` from the output.

Conversely, `READ_ONLY` typically allows serializing the property while ignoring values from input JSON.

~~~java
@JsonProperty(access = JsonProperty.Access.READ_ONLY)
private Long calculatedScore;
~~~

Access control is useful when the same type is used in multiple directions, though separate request and response types are usually easier to understand. Do not use a single entity as both request and response model just to reduce class count when the two directions have different data policies.

Note: `WRITE_ONLY` only prevents the property from being serialized; it does not automatically sever other relationships in the object graph if they are still accessed through another branch.

## 6. Using @JsonIgnoreProperties for a group of properties

`@JsonIgnoreProperties` allows ignoring one or more property names:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties({"author", "internalNotes"})
public class Post {
    private Long id;
    private String title;
    private User author;
    private String internalNotes;

    // getters and setters
}
~~~

When serializing `Post`, the listed properties are ignored. The annotation can be placed at the class or property level depending on the desired scope.

Example ignoring properties on a nested property:

~~~java
public class PostContainer {
    @JsonIgnoreProperties({"posts"})
    private User author;
}
~~~

In this example, when serializing `author` through that property, Jackson skips `User`'s `posts`. This cuts the reference branch at a specific point.

`allowGetters` and `allowSetters` are also available to adjust access direction:

~~~java
@JsonIgnoreProperties(
    value = {"author"},
    allowSetters = true
)
public class Post {
    private User author;
}
~~~

`allowSetters = true` allows writing the property during deserialization while still ignoring it during serialization. This behaves similarly to a write-only input property.

Distinguish between `allowGetters` and `allowSetters`:

- `allowGetters = true`: allows reading the property for serialization even though its name is in the ignore list.
- `allowSetters = true`: allows setting the property during deserialization even though its name is in the ignore list.

If you only want to ignore a single property, `@JsonIgnore` or `@JsonProperty(access = ...)` is usually clearer. `@JsonIgnoreProperties` fits when you need to ignore multiple properties or apply a policy on a specific type/property.

## 7. Using @JsonManagedReference and @JsonBackReference for bidirectional relationships

Jackson provides an annotation pair for bidirectional parent/child relationships:

- `@JsonManagedReference` marks the forward/parent side that is serialized normally.
- `@JsonBackReference` marks the back-reference/child side pointing back to the parent; this side is not serialized.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonBackReference;
import com.fasterxml.jackson.annotation.JsonManagedReference;

public class User {
    private Long id;
    private String name;

    @JsonManagedReference
    private List<Post> posts;

    // getters and setters
}

public class Post {
    private Long id;
    private String title;

    @JsonBackReference
    private User author;

    // getters and setters
}
~~~

When serializing `User`:

~~~json
{
  "id": 1,
  "name": "Linh",
  "posts": [
    {
      "id": 10,
      "title": "Jackson basics"
    }
  ]
}
~~~

`posts` is still written, while `author` is not written, so the reference cycle is broken.

Unlike `@JsonIgnore`, the managed/back reference pair also supports restoring the reverse relationship on deserialization. When Jackson constructs `User` and `Post` instances from JSON, it can assign the containing `User` as the `author` of each corresponding `Post`.

Example:

~~~java
User user = mapper.readValue(json, User.class);

Post firstPost = user.getPosts().get(0);

assertSame(user, firstPost.getAuthor());
~~~

This is useful when JSON represents a parent/child tree and the back reference only exists in the Java model.

### Naming references when multiple relationships exist

If a class has multiple bidirectional relationships, name each reference pair so Jackson matches them properly:

~~~java
public class User {
    @JsonManagedReference("user-posts")
    private List<Post> posts;

    @JsonManagedReference("user-comments")
    private List<Comment> comments;
}

public class Post {
    @JsonBackReference("user-posts")
    private User author;
}

public class Comment {
    @JsonBackReference("user-comments")
    private User author;
}
~~~

Names in `@JsonManagedReference` and `@JsonBackReference` must match for the same pair. Different pairs need different names.

A back reference is designed for a single property referencing a parent, not a collection or `Map` holding multiple parents. Use managed/back references for suitable parent-child relationships; for more complex graphs, consider DTOs or object identity.

## 8. When are @JsonManagedReference/@JsonBackReference not suitable?

This annotation pair fits when there is one primary direction to serialize and one reverse direction that only needs restoration in Java objects. It is not a universal solution for all graphs.

Do not choose it mechanically when:

- A child can belong to multiple parents.
- The relationship is many-to-many and both sides must appear.
- Consumers need back references in JSON.
- The graph lacks a clear parent-child structure.
- Multiple paths lead to the same object and identity must be preserved.
- The API structure requires representing references by ID.

In such cases, DTOs with IDs or `@JsonIdentityInfo` are usually more appropriate.

Additionally, if using immutable objects or constructor creators, verify back-reference assignment support for your exact types and Jackson version. The annotation pair does not automatically enable relationship restoration for all immutable object types.

## 9. Using @JsonIdentityInfo when preserving object identity is needed

If consumers need to recognize that two branches reference the same object, you can use object identity instead of omitting the back reference.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class User {
    private Long id;
    private String name;
    private List<Post> posts;

    // getters and setters
}
~~~

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class Post {
    private Long id;
    private String title;
    private User author;

    // getters and setters
}
~~~

Jackson writes the full object the first time it is encountered, then can use the object ID to refer back to the already-written object. JSON can contain the ID instead of expanding `User` again at the `author` branch.

This mechanism preserves identity relationships but makes the wire format more complex. Consumers must understand object ID and reference rules; not all JSON systems automatically resolve these IDs into objects.

If the API only needs a simple response, DTOs remain easier to understand. Use `@JsonIdentityInfo` when preserving graph identity is a genuine requirement of the contract.

## 10. Using DTOs and annotations across different layers

You do not need to pick a single mechanism for the entire application. A common design uses:

- Entity/domain models retain bidirectional relationships because business logic or ORM needs them.
- DTOs decide what public data is allowed to be emitted.
- `@JsonIgnore` can guard an internal property from accidental serialization.
- `@JsonManagedReference`/`@JsonBackReference` fit certain parent-child binding flows.
- `@JsonIdentityInfo` is used only when consumers need object identity references.

Entity example:

~~~java
public class UserEntity {
    private Long id;
    private String name;
    private List<PostEntity> posts;
}

public class PostEntity {
    private Long id;
    private String title;
    private UserEntity author;
}
~~~

API DTO:

~~~java
public record UserDetailResponse(
    Long id,
    String name,
    List<PostDetailResponse> posts
) {}

public record PostDetailResponse(
    Long id,
    String title,
    Long authorId
) {}
~~~

Mapper:

~~~java
public UserDetailResponse toResponse(UserEntity user) {
    return new UserDetailResponse(
        user.getId(),
        user.getName(),
        user.getPosts().stream()
            .map(post -> new PostDetailResponse(
                post.getId(),
                post.getTitle(),
                post.getAuthor().getId()
            ))
            .toList()
    );
}
~~~

DTOs clearly define what the API needs. Entities can still retain bidirectional relationships for persistence or domain logic, while Jackson never serializes entities directly.

## 11. Considerations with JPA/Hibernate and lazy loading

In JPA/Hibernate applications, entities often have bidirectional relationships and lazy proxies. Serializing entities directly can trigger multiple issues simultaneously:

- Reference cycles due to bidirectional relationships.
- `LazyInitializationException` if the session is already closed when Jackson accesses a getter.
- N+1 queries as serialization triggers loading of individual relationships.
- Large payloads because Jackson traverses multiple relationships.
- Exposure of persistence fields or internal data outside the API.

`@JsonIgnore` can stop Jackson from accessing a specific property, but it does not solve the broader response design or querying issues. `@JsonManagedReference`/`@JsonBackReference` also do not control lazy loading or query counts.

DTO projections let the service fetch only the required data via queries or mappers. When building DTOs, control transactions and fetch plans so you do not accidentally query each element inside a loop.

If you use entities as API models for a special reason, explicitly define which properties are serialized, which relationships are fetched, and which data is allowed to be public.

## 12. Be careful with Lombok and recursive methods

Reference cycles do not affect Jackson alone. If you use Lombok `@Data` on entities with bidirectional relationships, generated `equals()`, `hashCode()`, or `toString()` methods can traverse relationships and recurse.

For instance, `User.toString()` prints `posts`, and each `Post.toString()` prints `author`, leading to a similar loop. This can occur even before Jackson serializes.

For entities with relationships, consider `@ToString.Exclude`, `@EqualsAndHashCode.Exclude`, or defining `equals`/`hashCode` manually around an appropriate key. Avoid including entire bidirectional relationships in `toString` or object equality comparisons.

`@JsonIgnore` only controls Jackson; it does not automatically exclude properties from `equals()`, `hashCode()`, or `toString()` generated by other libraries.

## 13. Testing cycle breaking

Tests should verify that JSON has the expected structure and does not repeat unnecessary branches.

Example DTO check:

~~~java
@Test
void userResponseDoesNotExpandAuthorBackReference() throws Exception {
    User user = new User(1L, "Linh");
    Post post = new Post(10L, "Jackson basics", user);
    user.setPosts(List.of(post));

    UserResponse response = mapper.toUserResponse(user);

    String json = mapper.writeValueAsString(response);
    JsonNode tree = mapper.readTree(json);

    assertEquals(1, tree.path("id").asLong());
    assertEquals(
        "Jackson basics",
        tree.path("posts").get(0).path("title").asText()
    );
    assertFalse(tree.path("posts").get(0).has("author"));
}
~~~

With `@JsonIgnore`, verify the property is excluded from output:

~~~java
String json = mapper.writeValueAsString(post);
JsonNode tree = mapper.readTree(json);

assertFalse(tree.has("author"));
~~~

With managed/back references, test both serialization and deserialization:

~~~java
String json = mapper.writeValueAsString(user);
User restored = mapper.readValue(json, User.class);

assertSame(restored, restored.getPosts().get(0).getAuthor());
~~~

The last test only applies to mutable parent-child models and matching reference configurations. If using multiple reference pairs, test each pair separately to make sure reference names are not mismatched.

Do not merely test that serialization does not throw an exception. Verify that the payload contains no out-of-contract data, required relationships are represented, and deserialization behaves as specified.

## 14. Choosing a mechanism by goal

| Need | Handling approach to consider |
|---|---|
| API needs only a subset of entity data | Design request/response DTOs. |
| Back-reference branch is unneeded in JSON | `@JsonIgnore`. |
| Exclude multiple properties from a type | `@JsonIgnoreProperties`. |
| Omit property on write but accept on read | `@JsonProperty(access = WRITE_ONLY)` or appropriate `allowSetters`. |
| Bidirectional parent-child needing back-reference restoration | `@JsonManagedReference`/`@JsonBackReference`. |
| Need to preserve identity and object references in graph | `@JsonIdentityInfo`. |
| Need references between API resources | Use IDs or URIs in DTOs. |
| JPA entities with lazy relations and loops | DTO projection with an explicit fetch plan. |

Before choosing, answer:

1. What data does the consumer need in each branch?
2. Does the back reference need to appear in JSON?
3. When deserializing, do Java relationships need to be restored?
4. Can an object be referenced from multiple branches?
5. Is the structure a simple parent-child relationship?
6. Can a DTO cut the graph cleanly per the contract without losing needed information?

## Conclusion

Reference cycles arise when a Java object graph contains references pointing back to previously visited objects. Because JSON is a tree structure, it cannot naturally represent object cycles directly; serializing raw entities can lead to errors or unnecessary repeated payloads.

For APIs, DTOs are usually the clearest way to cut the graph: include only necessary data and replace back references with IDs or summary DTOs. When a property needs to be omitted, use `@JsonIgnore`, `@JsonIgnoreProperties`, or `@JsonProperty` access modes. For parent-child relationships that must be restored on deserialization, consider `@JsonManagedReference`/`@JsonBackReference`; when object identity must be preserved, consider `@JsonIdentityInfo`. Test both directions—especially with JPA entities and lazy relationships—so JSON accurately reflects the contract without depending on the entire internal graph.