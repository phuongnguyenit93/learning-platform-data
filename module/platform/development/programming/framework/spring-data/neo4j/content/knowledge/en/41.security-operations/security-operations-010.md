# DTO Serialization to Prevent Cycles, Data Leakage, and Oversized Payloads

An entity in Spring Data Neo4j models the graph for persistence and querying; a JSON response, by contrast, is a data contract for clients. If you return an entity with bidirectional relationships directly, Jackson can traverse from `Person` to `Movie`, back to `Person`, and recurse indefinitely until throwing a `StackOverflowError`. If the entity also holds internal emails, password hashes, tokens, or operational attributes, those fields can accidentally appear in the response. If the entity carries many relationships, the API can return a massive graph even when the screen needs only a few fields. The right way to control this is to design output DTOs per use case, fetch only the needed data with appropriate projections/queries, and enforce authorization before building the response.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to understand object graph cycles, distinguish entities from DTOs, choose SDN projections, control Jackson serialization, protect sensitive fields, and bound payloads.

## 1. Entity Graphs Are Not JSON Contracts

An entity can hold many details needed for persistence:

```java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;
    private String email;
    private String passwordHash;
    private String tenantId;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Movie> movies = new ArrayList<>();
}

@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    private String title;
    private Integer released;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private List<Person> actors = new ArrayList<>();
}
```

In the graph, `Person` connects to `Movie` via `ACTED_IN`; the `Movie` side can also reference back to `Person`. Bidirectional modeling makes graph navigation convenient in domain code. However, when Jackson serializes `Person`, it walks `movies`, then for each `Movie` walks `actors`, and circles back to `Person`.

```mermaid
flowchart LR
    P[Person] -->|movies / ACTED_IN| M[Movie]
    M -->|actors / ACTED_IN| P
    P -->|movies / ACTED_IN| M
```

Jackson does not automatically recognize that this is the same visited graph node. By default, it serializes along the object tree reached via getters/fields. With circular references, this process can loop endlessly and throw `StackOverflowError`.

Object graph cycles can also affect logging and equality if entities use Lombok `@Data` or generated `toString()`, `equals()`, and `hashCode()` methods that include bidirectional relationships. For graph entities, implement these methods intentionally or exclude relationships from `toString`/`equals`/`hashCode`; never dump the full graph into debug logs.

Even without cycles, returning entities directly can expose internal properties and expand the response across every relationship visible to Jackson. Treat entities as persistence/domain models, and DTOs as API request/response models.

## 2. Designing DTOs Around Endpoint Needs

DTOs should contain only the fields a use case needs to return. For example, a person detail page may need only the business ID, name, and a concise list of movies:

```java
public record MovieItemResponse(
        String movieId,
        String title,
        Integer released) {
}

public record PersonDetailResponse(
        String personId,
        String name,
        List<MovieItemResponse> movies) {
}
```

The DTO omits `passwordHash`, private emails, internal tenant metadata, full actor lists, and back-references from `Movie` to `Person`. The response has a bounded shape:

```json
{
  "personId": "P-100",
  "name": "An Nguyen",
  "movies": [
    {
      "movieId": "M-10",
      "title": "The Graph",
      "released": 2025
    }
  ]
}
```

The service maps the entity to the DTO:

The mapping example below assumes the `movies` collection was already bounded by an appropriate projection/query. If `person.getMovies()` holds thousands of preloaded elements, mapping to a DTO only shrinks the JSON; it does not reduce graph read costs. The next section shows how to bound data directly in SDN.

```java
public PersonDetailResponse toResponse(Person person) {
    List<MovieItemResponse> movies = person.getMovies().stream()
        .map(movie -> new MovieItemResponse(
            movie.getMovieId(),
            movie.getTitle(),
            movie.getReleased()
        ))
        .toList();

    return new PersonDetailResponse(
        person.getPersonId(),
        person.getName(),
        movies
    );
}
```

The controller returns only DTOs:

```java
@RestController
@RequestMapping("/api/people")
public class PersonController {

    private final PersonService personService;

    public PersonController(PersonService personService) {
        this.personService = personService;
    }

    @GetMapping("/{personId}")
    public PersonDetailResponse getPerson(@PathVariable String personId) {
        return personService.findDetail(personId);
    }
}
```

Spring MVC/WebFlux uses a message converter to serialize the controller's return value into the response body. Returning DTOs makes the JSON shape an explicit contract independent of future persistence properties or relationships added to the entity.

## 3. Separating Input DTOs from Output DTOs

Do not reuse one class for both request bodies and responses. Clients may send fields for creation or updates, yet must never set internal fields such as `tenantId`, roles, moderation status, or `passwordHash`.

```java
public record CreatePersonRequest(
        String name,
        String email,
        String password) {
}

public record PersonResponse(
        String personId,
        String name) {
}
```

The service hashes the password itself and resolves the tenant from the authenticated security context:

```java
public PersonResponse create(CreatePersonRequest request) {
    Person person = new Person();
    person.setPersonId(idGenerator.nextPersonId());
    person.setName(request.name());
    person.setEmail(request.email());
    person.setPasswordHash(passwordEncoder.encode(request.password()));
    person.setTenantId(currentTenant.requireTenantId());

    Person saved = personRepository.save(person);
    return new PersonResponse(saved.getPersonId(), saved.getName());
}
```

Never accept `passwordHash` from the request and never return passwords or password hashes in the response. An input DTO contains only writable fields; an output DTO contains only readable fields. This explicit allow-list is clearer and safer than accepting an entire entity and trying to strip unwanted fields.

## 4. Using SDN Projections to Limit Data Fetched from the Graph

Converting entities to DTOs in the service prevents data leaks in JSON, yet if the repository loaded a large graph, the application still pays the cost of reading, mapping, and holding objects on the heap. Spring Data Neo4j supports interface-based and DTO-based projections. Both directly shape which properties and relationships are queried and transferred, reducing the volume of data fetched from the database.

Example interface projection reading only fields needed for the screen:

```java
public interface PersonSummaryProjection {

    String getPersonId();

    String getName();

    List<MovieSummaryProjection> getMovies();

    interface MovieSummaryProjection {
        String getMovieId();
        String getTitle();
        Integer getReleased();
    }
}
```

Repository:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<PersonSummaryProjection> findByPersonId(String personId);
}
```

Accessors in the projection must match entity properties: `personId`, `name`, `movies`, `movieId`, `title`, `released`. Nested projections bound the relationship depth needed by the use case. Here the response does not need `Movie.actors`, so the projection does not request the reverse path.

SDN supports multi-level projections, and projection generation avoids infinite cyclic queries. Still, design nesting depth deliberately; a three- or four-level projection can still yield huge payloads if each node has many relationships.

## 5. DTO Projections with Custom Cypher

For endpoints needing only a few properties and aggregated data, a custom query can return a DTO projection directly:

```java
public record PersonMovieTitles(
        String personId,
        String name,
        List<String> movieTitles) {
}
```

```java
import org.springframework.data.repository.query.Param;

// Separate repository example for DTO projection.
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
        RETURN p.personId AS personId,
               p.name AS name,
               collect(m.title) AS movieTitles
        """)
    Optional<PersonMovieTitles> findMovieTitles(@Param("personId") String personId);
}
```

If combining with the repository interface from the previous projection section, add `findMovieTitles` to the same interface instead of creating two interfaces with the same name in one package.

In DTO projections, SDN uses properties of the domain type to populate matching data; additional properties can be populated from custom query records if names match exactly. Additional property types must be simple types or known persistent entities; collections are supported, whereas `Map` is not a supported additional property type in this mechanism. Name Cypher aliases identically to the DTO constructor parameter names.

The example above returns a list of titles rather than full `Movie` nodes and their relationships. If an endpoint also needs `movieId` and `released`, return an appropriate row DTO or nested projection. Avoid returning entire graph nodes when the API needs only a string.

## 6. Using Row DTOs and Relationship Pagination

One person may have acted in thousands of movies. Never return every movie in a single response by default. Define a DTO for each movie row:

```java
public record MovieSummaryRow(
        String movieId,
        String title,
        Integer released) {
}
```

Query limiting row count with deterministic ordering:

```java
// Add this method to the PersonRepository from the previous section.
@Query("""
    MATCH (p:Person {personId: $personId})-[:ACTED_IN]->(m:Movie)
    RETURN m.movieId AS movieId,
           m.title AS title,
           m.released AS released
    ORDER BY m.released DESC, m.movieId ASC
    SKIP $skip
    LIMIT $pageSize
    """)
List<MovieSummaryRow> findMoviePage(
    @Param("personId") String personId,
    @Param("skip") long skip,
    @Param("pageSize") int pageSize
);
```

`movieId` is added as a tie-breaker so ordering stays deterministic when multiple movies share a release year. The query returns compact row DTOs rather than a nested object graph. The API can return `PersonResponse` separately alongside a paginated `movies` list and pagination metadata.

`LIMIT` in this query caps the relationship rows returned for one person. If the query spans multiple people, a top-level `LIMIT` does not mean a per-person cap. When per-parent pagination is required, design subqueries or dedicated endpoints suited to your Neo4j version's Cypher capabilities and inspect the query plan.

Do not run `collect()` over an unbounded relationship set and slice the list in Java afterward. That may shrink the HTTP payload, yet the server and application still process the oversized dataset. Bound data as close to the query as possible.

## 7. Distinguishing SDN Projections from API Response DTOs

These two DTO/projection forms share related goals yet sit at different architectural boundaries:

| Component | Purpose | What It Controls |
|---|---|---|
| SDN projection | Limits properties/relationships fetched from Neo4j | Query shape, mapping, and database read cost |
| API response DTO | Defines data serialized to the client | JSON contract, public fields, response shape |
| Request DTO | Defines data clients are allowed to submit | Input validation and mass-assignment boundary |
| Domain entity | Business and persistence model | State, relationships, and domain rules |

You can use a DTO projection as the repository return type and map it to an API response DTO in the service. This separates what the database reads from what the API exposes. For small applications, the two shapes may look identical; still, avoid coupling the HTTP contract accidentally to domain entities or graph schema.

## 8. Jackson Annotations for Handling Cycles

DTOs are the primary choice when designing responses. In legacy systems that must serialize entities directly, Jackson provides annotations to control references. These solve serialization issues—they do not replace proper API design.

### 8.1. `@JsonIgnore`

The simplest option is ignoring the property that creates a cycle or must not be serialized:

```java
@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    private String title;

    @JsonIgnore
    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private List<Person> actors = new ArrayList<>();
}
```

When Jackson serializes `Movie`, it skips `actors`, so it never loops back to `Person`. `@JsonIgnore` can also be applied to `passwordHash`, tokens, or internal fields if an entity must be serialized directly.

`@JsonIgnore` affects how Jackson processes the property; by default, ignoring it can affect both serialization and deserialization. If you need to accept a value on input without emitting it on output, use a dedicated request DTO or configure appropriate access such as `@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)` after verifying the contract.

### 8.2. `@JsonIgnoreProperties`

You can ignore one or more properties at the class or property level:

```java
@JsonIgnoreProperties({"actors"})
@Node("Movie")
public class Movie {
    // Properties and relationships.
}
```

On `Person`, if a legacy entity must still be serialized, you can ignore its own properties with `@JsonIgnoreProperties({"passwordHash", "tenantId"})`. Place the annotation on the exact class owning the ignored properties.

This annotation is handy for suppressing a group of properties on a legacy model. However, ignore lists can easily be forgotten when new fields are added to the entity. For security requirements, an allow-list DTO remains clearer and safer than block-list annotations.

### 8.3. `@JsonManagedReference` and `@JsonBackReference`

These two annotations model a parent/child pair: the managed side is serialized, while the back-reference side is omitted in the reverse direction.

```java
public class Department {

    @JsonManagedReference("department-employees")
    private List<Employee> employees;
}

public class Employee {

    @JsonBackReference("department-employees")
    private Department department;
}
```

This models a clear one-way parent-child hierarchy. Neo4j graphs are commonly many-to-many, with multiple relationship types and multiple paths between nodes. `@JsonManagedReference`/`@JsonBackReference` are not general-purpose tools for serializing arbitrary graphs; when used across multiple relationship pairs, assign distinct reference names and verify deserialization.

### 8.4. `@JsonIdentityInfo`

Jackson can represent object identity: the first occurrence serializes the full object with its ID, and subsequent references emit the ID instead of expanding the object again.

```java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "personId"
)
@Node("Person")
public class Person {
    @Id
    private String personId;
    // Other properties and relationships.
}
```

If used on `Movie`, pick an appropriate ID property such as `movieId`. The object ID must be stable and unique across the scope Jackson processes. The JSON output will contain reference values instead of repeated objects; clients must understand that format.

`@JsonIdentityInfo` prevents infinite recursion, but does not limit graph depth or the number of serialized nodes. The initial object can still be huge. Therefore, do not treat object identity as a substitute for DTOs/projections.

## 9. What Roles Do `@JsonView` and `@JsonInclude` Play?

Spring supports Jackson's `@JsonView` to render only a specific subset of properties:

```java
public class PersonViews {
    public interface Public {}
    public interface Internal extends Public {}
}

public class PersonResponseCandidate {

    private String personId;
    private String name;
    private String email;

    @JsonView(PersonViews.Public.class)
    public String getPersonId() { return personId; }

    @JsonView(PersonViews.Public.class)
    public String getName() { return name; }

    @JsonView(PersonViews.Internal.class)
    public String getEmail() { return email; }
}
```

The controller can choose the view:

```java
@GetMapping("/{personId}")
@JsonView(PersonViews.Public.class)
public PersonResponseCandidate getPerson(@PathVariable String personId) {
    return service.findCandidate(personId);
}
```

`@JsonView` is useful when one model has clearly defined serialization groups. However, views do not enforce caller permissions on their own. Choosing the wrong view or unexpected default inclusion settings can expose unintended data. For responses with different access levels, separate use-case DTOs are usually easier to audit and safer.

`@JsonInclude(JsonInclude.Include.NON_NULL)` omits null properties from JSON. It does not hide a non-null property, enforce permissions, or prevent data leaks. Never rely on hiding nulls as a security control.

## 10. Protecting Sensitive Information in Services and Queries

Serialization is only the final step. If a caller lacks permission to read a piece of data, the application should never load or place that data into the response model in the first place.

Fields to scrutinize carefully:

- `password`, `passwordHash`, API keys, refresh tokens, reset tokens.
- Personal emails, phone numbers, addresses, or identifying data.
- `tenantId`, internal database IDs, admin privileges, moderation flags.
- Internal notes, fraud/risk states, billing records.
- Internal-only relationship metadata such as `createdBy`, `reviewedBy`, `moderationReason`.

Service methods can be protected with method security:

```java
@Service
public class PersonQueryService {

    @PreAuthorize("hasAuthority('person:read')")
    public PersonDetailResponse findDetail(String personId) {
        // Load data matching permissions and map to response DTO.
    }
}
```

Method security must be enabled via `@EnableMethodSecurity` in application configuration. Service-level access checks do not replace owner/tenant data filtering. If a user may read only data within their own tenant, obtain the tenant from the authenticated principal and enforce it in the query predicate; never trust an arbitrary client-supplied `tenantId`.

Example tenant-scoped repository query:

```java
@Query("""
    MATCH (p:Person {personId: $personId, tenantId: $tenantId})
    RETURN p
    """)
Optional<Person> findInTenant(String personId, String tenantId);
```

The service retrieves `tenantId` from the authenticated context and calls the repository. Never let an endpoint accept `tenantId` from the request and use it directly as an authorization boundary without verifying access rights to that tenant.

## 11. Do Not Substitute Serialization Annotations for Authorization

Common mistakes:

- Adding `@JsonIgnore` to `passwordHash` while still returning an entity containing email, tenant, and admin flags.
- Using `@JsonView(Public.class)` and treating views as an authorization policy.
- Using `@JsonInclude(NON_NULL)` hoping sensitive fields will disappear.
- Hiding properties in JSON while the query still loads an oversized graph.
- Filtering relationships in the controller after loading another tenant's data.

Authorization must be enforced at the service and query/data-access layers. DTOs merely shape the data allowed to be returned after authorization succeeds.

## 12. Bounding Payloads by Depth and Relationship Count

An endpoint showing a person and a few recent movies does not need to serialize everyone connected to those movies and every other movie those people acted in. Set clear bounds:

- Choose the exact relationship depth needed by the UI.
- Cap collection sizes.
- Paginate relationships that can grow very large.
- Pick concise properties without returning unnecessary internal metadata.
- Avoid returning whole node/relationship objects when the DTO needs only a few fields.
- Use controlled aggregate queries; never run an unbounded `collect()` across the whole graph.

Example fetching one page of a person's movies:

```cypher
MATCH (p:Person {personId: $personId})-[:ACTED_IN]->(m:Movie)
RETURN m.movieId AS movieId,
       m.title AS title,
       m.released AS released
ORDER BY m.released DESC, m.movieId ASC
SKIP $skip
LIMIT $pageSize;
```

The query returns only columns required by `MovieSummaryRow`, omitting `Person`, `Movie.actors`, and other relationships. For endpoints needing a person header, fetch person details separately or design a query returning the header with page rows in a way compatible with result mapping.

Bounding the serialized payload and bounding database work are two different tasks. If the application loads the full entity graph and picks only three fields for the DTO, the response is small while database, network, and memory costs remain high. Use projections/queries to shrink data read and DTOs to shrink data serialized.

## 13. Verifying Actual JSON Responses

Do not inspect DTOs by eye alone. Serialize them using an `ObjectMapper` configured like your application:

```java
@SpringBootTest
class PersonResponseSerializationTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void responseContainsOnlyPublicFields() throws Exception {
        PersonDetailResponse response = new PersonDetailResponse(
            "P-100",
            "An Nguyen",
            List.of(new MovieItemResponse("M-10", "The Graph", 2025))
        );

        String json = objectMapper.writeValueAsString(response);

        assertThat(json)
            .contains("personId", "name", "movies", "movieId", "title")
            .doesNotContain("passwordHash", "tenantId", "actors", "email");
    }
}
```

For controller integration tests, use `MockMvc` or `WebTestClient` to inspect the actual response body. Verify HTTP status, property names, forbidden fields, nesting depth, and element limits.

If the API serves different permission levels, write tests for each role/authority. Public-response tests must prove unauthorized users cannot receive internal fields; privileged tests must confirm only authorized roles receive extended fields.

## 14. Testing for Cycles and Response Size

Useful assertions:

```java
String json = objectMapper.writeValueAsString(response);

assertThat(json).doesNotContain("actors");
assertThat(json).doesNotContain("passwordHash");
assertThat(response.movies()).hasSizeLessThanOrEqualTo(20);
assertThat(json.length()).isLessThan(20_000);
```

The 20,000-character threshold here is just an example for a compact response; set thresholds based on your API contract and real data. For production payloads, measure UTF-8 byte length after serialization or HTTP response size rather than treating character count as exact bytes.

For legacy entities that must still be serialized directly, maintain regression tests covering bidirectional relationships. Construct a small `Person -> Movie -> Person` graph and verify serialization does not throw `StackOverflowError`. Keep in mind this test only proves current annotations/config do not recurse endlessly; it does not prove the response is safe or compact.

## 15. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| `StackOverflowError` when returning an entity | Bidirectional relationships create an object cycle | Use DTOs/projections; or ignore one reference side when entity serialization is unavoidable |
| JSON contains `passwordHash` or `tenantId` | Returning the entity directly and Jackson discovers properties | Use an allow-list response DTO; verify actual JSON output |
| Response contains too many relationships | Entity/projection fetches a deep graph or unbounded collection | Bound projection depth, queries, and pagination |
| Added `@JsonIgnore` yet query stays slow | Annotation only affects serialization, not fetched data | Use SDN projections or custom queries |
| Used `@JsonIdentityInfo` yet JSON stays huge | First object still serializes fully and graph remains wide | Bound DTOs/projections and relationship counts |
| `@JsonManagedReference` fails on many-to-many graphs | Annotation targets parent/child pairs | Use DTOs or controlled object identity |
| DTO projection misses additional fields | Cypher alias does not match constructor property exactly | Align field/alias names and data types |
| DTO projection declares unsupported `Map` | SDN DTO projections do not support extra maps via this mechanism | Use scalar/collection DTOs or `Neo4jClient` with a manual mapper |
| `@JsonView` still exposes data | Unexpected active view or default inclusion setting | Use dedicated DTOs and test specific roles |
| API accepts client-supplied `tenantId` | Trusting input as an authorization boundary | Obtain tenant from authenticated principal and filter in queries |
| `collect()` creates oversized payloads | Unbounded collection before serialization | Bound queries, paginate, and select only needed fields |
| Adding an entity field alters JSON unexpectedly | API contract coupled to persistence model | Expose only explicitly designed response DTOs |

## 16. Checklist Before Returning Graph Data over REST

- Controllers return response DTOs instead of domain entities.
- Request DTOs and response DTOs are kept separate.
- DTOs contain only fields permitted to be exposed for the use case.
- Never return password hashes, tokens, secrets, tenant/internal metadata, or sensitive relationship metadata.
- Use SDN interface/DTO projections to limit fetched properties and relationships.
- Nested projections go only as deep as needed and avoid unnecessary back-references.
- Custom DTO queries use aliases matching property/constructor names exactly.
- Do not use `Map` as an additional property on SDN DTO projections.
- Relationship collections have pagination or explicit upper bounds.
- Never run an unbounded `collect()` and slice the payload in Java afterward.
- Authorization is enforced at the service/query layer; serialization is not an authorization layer.
- Tenant/owner filters come from the authenticated principal, never untrusted input.
- Jackson annotations are used only as deliberate serialization controls.
- Actual JSON responses are verified via `ObjectMapper` and controller integration tests.
- Tests cover cycles, sensitive fields, element counts, and payload sizes.

## 17. Hands-On Exercise

1. Create `Person` and `Movie` entities with a bidirectional relationship; return the entity directly and observe the cyclic serialization failure.
2. Create `PersonDetailResponse` and `MovieItemResponse`; map the entity to the DTO and confirm `actors` does not appear in JSON.
3. Add `passwordHash`, `tenantId`, and `adminNote` to the entity; write tests ensuring these fields never appear in responses.
4. Create an interface projection with a nested `MovieSummaryProjection`; verify the repository fetches only required properties.
5. Create a `PersonMovieTitles` DTO projection with custom Cypher aliases; intentionally mismatch an alias to observe the mapping error.
6. Create a query returning `MovieSummaryRow` with `SKIP`/`LIMIT`; verify page size and deterministic ordering.
7. Try `@JsonIgnore` on the reverse relationship side; compare JSON output and note that the annotation does not restrict query fetching on its own.
8. Build a parent/child example with `@JsonManagedReference` and `@JsonBackReference`; explain why it does not fit arbitrary many-to-many graphs.
9. Apply `@JsonIdentityInfo` to `Person` and `Movie`; inspect JSON reference IDs and compare payload size against DTOs.
10. Apply `@JsonView` for public/internal responses; write a test confirming views are not authorization.
11. Add `@PreAuthorize` and a principal-derived tenant filter; verify users from another tenant cannot read the data.
12. Measure UTF-8 JSON bytes of responses before and after switching to DTOs and relationship limits.
13. Write controller tests using `MockMvc` or `WebTestClient` checking status, field allow-lists, and payload shape.

Once finished, you should understand that entity graphs serve persistence while DTOs serve API contracts. Use DTOs to strictly control exposed fields, SDN projections/queries to avoid fetching excess graph data, authorization before serialization, and relationship bounds tailored to each endpoint. Jackson annotations can help manage references in legacy models, but they never replace DTOs, authorization, or payload size controls.

## References

- [Spring Data Neo4j 8.2 — Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j — Repository Projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Spring Framework 7.1 — Jackson JSON and @JsonView](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/jackson.html)
- [Spring Framework — @ResponseBody and message conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responsebody.html)
- [Spring Security 7.2 — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [FasterXML — Jackson Annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations)
- [FasterXML — Jackson Identity Info source](https://github.com/FasterXML/jackson-annotations/blob/2.x/src/main/java/com/fasterxml/jackson/annotation/JsonIdentityInfo.java)
