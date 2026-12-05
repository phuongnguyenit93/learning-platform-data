# Spring Data REST and HATEOAS

Spring Data REST exposes Spring Data repositories as REST resources without requiring you to write CRUD controllers for each aggregate. The framework generates collection endpoints and item endpoints, and supports pagination, search, resource relationships, and hypermedia representations. Spring Data REST integrates with Spring HATEOAS so clients can discover the API through links; the common default format is HAL JSON.

This fits APIs whose resource structure closely mirrors repositories and that need a fast, consistent way to expose CRUD operations. However, repository exporting does not automatically create a complete business API. You still need to decide which repositories are exposed, which fields are displayed, which operations are allowed, how to secure endpoints, and when custom controllers are needed.

## 1. What is Spring Data REST?

Spring Data REST is part of the Spring Data ecosystem, responsible for publishing repositories as REST APIs. Instead of writing controllers for every read, create, update, and delete operation, you declare a repository and configure how the framework publishes it.

For example, a repository managing `Person` can automatically provide:

- A collection resource to list and create people.
- An item resource to read, update, or delete a person.
- Search resources for exported query methods.
- Links to association resources.
- Pagination links and page metadata when the repository supports paging.

Spring Data REST uses Spring HATEOAS to represent resources as hypermedia. Clients can start from the root endpoint, read links to find collections, and then follow relations to access items, searches, or associations.

## 2. Adding Dependencies

For a Spring Boot application using Spring Data JPA, dependencies typically include the JPA starter and the Data REST starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-rest</artifactId>
    </dependency>
</dependencies>
```

Spring Boot manages compatible versions through dependency management. The application still needs datasource configuration and the appropriate driver dependency for the database in use.

Spring Data REST does not replace Spring Data JPA or MongoDB repository modules. It uses the repositories provided by the corresponding storage module and publishes them over HTTP.

## 3. Creating a Repository and Exposing Resources

Suppose the application has a simple entity:

```java
@Entity
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String firstName;
    private String lastName;

    protected Person() {
    }

    public Person(String firstName, String lastName) {
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

Declare the repository:

```java
@RepositoryRestResource(
        collectionResourceRel = "people",
        path = "people"
)
public interface PersonRepository extends JpaRepository<Person, Long> {
}
```

When the repository is discovered and exported, Spring Data REST creates a collection resource at `/people` and an item resource at `/people/{id}`. `path` specifies the URI path; `collectionResourceRel` specifies the collection relation in HAL.

If unspecified, the framework derives the path and relation from the domain/repository type. For APIs used long-term by clients, name them explicitly to avoid unintended changes when refactoring class names.

## 4. Collection Resources and Item Resources

With the repository above, the basic endpoints typically take the form:

| Resource | URI | Purpose |
| --- | --- | --- |
| Collection | `GET /people` | Read the list of people. |
| Collection | `POST /people` | Create a new person from the request body. |
| Item | `GET /people/{id}` | Read a single person. |
| Item | `PUT /people/{id}` | Replace the representation according to supported semantics. |
| Item | `PATCH /people/{id}` | Perform a partial update if supported/configured. |
| Item | `DELETE /people/{id}` | Delete a person. |

The exported HTTP methods depend on the available repository methods and exposure configuration. For example, if the repository does not provide a delete operation or that method is hidden, the corresponding DELETE endpoint will not be provided.

Spring Data REST generates resources from the repository contract. Verify the actual exposed methods rather than assuming every repository always has full CRUD.

## 5. Discovering the API from the Root with HAL

Clients can start by sending a GET request to the root of the Spring Data REST application:

```http
GET / HTTP/1.1
Accept: application/hal+json
```

The root response typically contains links to exported repository resources, for example:

```json
{
  "_links": {
    "people": {
      "href": "http://localhost:8080/people"
    },
    "profile": {
      "href": "http://localhost:8080/profile"
    }
  }
}
```

From the `people` link, the client sends a GET request to read the collection. HAL typically places items inside `_embedded` and navigation links inside `_links`:

```json
{
  "_embedded": {
    "people": [
      {
        "firstName": "An",
        "lastName": "Nguyen",
        "_links": {
          "self": {
            "href": "http://localhost:8080/people/1"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/people"
    }
  }
}
```

The abbreviated example above illustrates the HAL structure; an actual response may also include `profile`, `search`, page metadata, and association relations. Clients should read relations from the response rather than constructing URIs from entity names.

## 6. Built-in Pagination and Sorting

If the repository supports `PagingAndSortingRepository` or `JpaRepository`, the collection resource can accept pagination and sorting query parameters:

```http
GET /people?page=0&size=20&sort=lastName,asc
Accept: application/hal+json
```

Commonly used parameters:

| Parameter | Meaning |
| --- | --- |
| `page` | Page index, starting at `0` by default. |
| `size` | Requested number of elements per page. |
| `sort` | Property and sort direction, e.g., `lastName,asc`. |

The HAL response may contain `_embedded`, `first`, `prev`, `self`, and `next`/`last` links when applicable, and a `page` object with `size`, `number`, `totalElements`, and `totalPages`.

Configure appropriate default and maximum page sizes in Spring Data REST/Web configuration to limit resource usage. Do not rely on the client UI to prevent requests with excessively large sizes. Test both the page metadata and the next link URI.

## 7. Exporting Query Methods as Search Resources

Spring Data REST can publish repository query methods as search endpoints. For example:

```java
public interface PersonRepository extends JpaRepository<Person, Long> {

    @RestResource(path = "by-last-name", rel = "byLastName")
    Page<Person> findByLastName(
            @Param("name") String lastName,
            Pageable pageable);
}
```

Clients can discover the search link in the collection and call:

```http
GET /people/search/by-last-name?name=Nguyen&page=0&size=10
Accept: application/hal+json
```

`path` customizes the search method's URI; `rel` sets the link relation; `@Param` specifies the query parameter name. If not customized, Spring Data REST can derive the path and relation from the query method name.

Not every method in a repository should be exposed. A query method should only be exported if clients actually need that capability and its inputs have been designed as part of the API contract.

## 8. Associations Represented as Links

Suppose a person has an address:

```java
@Entity
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne
    private Address address;

    // Other properties and accessors.
}
```

If `Address` is exported as an appropriate repository resource, the `Person` representation can expose an `address` association link:

```json
{
  "firstName": "An",
  "_links": {
    "self": {
      "href": "/people/1"
    },
    "address": {
      "href": "/people/1/address"
    }
  }
}
```

Clients follow the `address` link to read or interact with the association resource using the HTTP methods supported by Spring Data REST for the corresponding cardinality and configuration. This avoids serializing the entire bidirectional object graph into a single response.

An association link does not necessarily mean the related data is embedded. If clients need the address data directly in the response, consider a projection/excerpt rather than assuming every JPA relationship will be inlined automatically.

## 9. Projections and Excerpt Projections

By default, Spring Data REST exposes the properties of the exported domain type. If a more compact view is needed, you can declare a projection:

```java
@Projection(name = "summary", types = Person.class)
public interface PersonSummary {

    String getFirstName();

    String getLastName();
}
```

Clients can request a projection via a query parameter:

```http
GET /people/1?projection=summary
Accept: application/hal+json
```

The projection interface must be discovered by Spring Data REST, typically by placing it in the same package as the domain type or a subpackage; it can also be registered explicitly via projection configuration.

An excerpt projection is a projection applied by default to items when they are displayed inside a collection or related resource. It can be declared on the repository:

```java
@RepositoryRestResource(excerptProjection = PersonSummary.class)
public interface PersonRepository extends JpaRepository<Person, Long> {
}
```

Excerpt projections are designed for collection previews; they are not automatically applied to item resources when calling `/people/{id}`. Clients can request a specific projection on an item resource using the query parameter.

Changing an excerpt projection can change the collection payload that clients consume. Treat it as a contract change and test compatibility before release.

## 10. Customizing Path and Collection Relation

`@RepositoryRestResource` lets you customize the path and relation:

```java
@RepositoryRestResource(
        collectionResourceRel = "customers",
        path = "customers"
)
public interface CustomerRepository extends JpaRepository<Customer, UUID> {
}
```

Where:

- `path = "customers"` creates the `/customers` collection path.
- `collectionResourceRel = "customers"` defines the collection relation in HAL.
- The item resource typically resides under `/customers/{id}`.

Keep relations stable even when renaming repositories or entity classes. Hypermedia clients should depend on relations and `href` values, not on Java class names.

## 11. Changing the Base Path and Configuring RepositoryRestConfigurer

You can set the base path via Spring Boot configuration:

```yaml
spring:
  data:
    rest:
      base-path: /api
```

Repository resources are then placed under `/api`, for example `/api/people`. Clients should still start from the published root endpoint and follow links instead of hardcoding the prefix.

If Java configuration is needed, you can register a `RepositoryRestConfigurer`:

```java
@Configuration
class DataRestConfiguration implements RepositoryRestConfigurer {

    @Override
    public void configureRepositoryRestConfiguration(
            RepositoryRestConfiguration config,
            CorsRegistry cors) {
        config.setBasePath("/api");
    }
}
```

The configurer provides hooks to customize repository detection, exposure, conversion, CORS, and other aspects of Spring Data REST. Only enable the changes you need and test the actual URIs after configuring.

## 12. Hiding Repository Methods or Entire Repositories

Not every repository method should become an endpoint. You can hide a query method:

```java
public interface PersonRepository extends JpaRepository<Person, Long> {

    @RestResource(exported = false)
    List<Person> findByInternalFlag(boolean internalFlag);
}
```

You can disable exporting an entire repository:

```java
@RepositoryRestResource(exported = false)
public interface InternalAuditRepository
        extends JpaRepository<InternalAudit, UUID> {
}
```

This helps limit the API surface. However, hiding a link or endpoint does not replace Spring Security. Every request to an exported resource must still be authenticated, authorized, and validated on the server.

Review default CRUD methods, search methods, association resources, and auto-discovered repositories alike. An internal repository should not accidentally become a public API simply because it lives in a scanned package.

## 13. Adding Shared Links with RepresentationModelProcessor

Spring Data REST integrates with Spring HATEOAS and can apply `RepresentationModelProcessor` beans to add links to exported representations.

Example of adding a documentation link for `Person`:

```java
@Component
class PersonModelProcessor
        implements RepresentationModelProcessor<EntityModel<Person>> {

    @Override
    public EntityModel<Person> process(EntityModel<Person> model) {
        model.add(Link.of("/docs/people", "help"));
        return model;
    }
}
```

In a real application, build URIs from controller mappings using `WebMvcLinkBuilder` rather than hardcoding hosts or paths. Processors are suitable for links shared across all representations of a targeted model type; endpoint-specific links can be created in a custom controller or assembler.

If a processor is applied automatically, test the Spring Data REST response over HTTP to confirm the link appears properly. Calling `process(...)` directly only tests the processor logic and does not prove the exporter applied the bean in the response.

## 14. Adding Business Endpoints with Custom Controllers

Spring Data REST fits repository-aligned CRUD resources. When you need an endpoint that does not map directly to a repository method, you can add a dedicated controller.

For example, using `@RepositoryRestController` to create an endpoint attached to the Spring Data REST base path:

```java
@RepositoryRestController
class PersonSummaryController {

    private final PersonRepository repository;

    PersonSummaryController(PersonRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/people/{id}/summary")
    @ResponseBody
    ResponseEntity<PersonSummaryView> summary(@PathVariable Long id) {
        return repository.findById(id)
                .map(person -> ResponseEntity.ok(
                        new PersonSummaryView(
                                person.getFirstName(),
                                person.getLastName())))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

`@RepositoryRestController` integrates the controller with the Spring Data REST infrastructure and base path. With a standard MVC controller, routes and message converters may fall outside the exporter's configuration scope. Choose the annotation suited to your integration goal and test the final path.

If the endpoint returns a plain DTO, consider adding hypermedia links with `EntityModel` or `RepresentationModel` so clients can continue navigating in the same API style.

## 15. Validation and Repository Events

Spring Data REST supports integration with Bean Validation. You can place annotations such as `@NotBlank`, `@Email`, and `@Size` on properties or use custom validators to validate data before saving.

```java
@Entity
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @NotBlank
    @Size(max = 80)
    private String firstName;

    @Email
    private String email;
}
```

Spring Data REST also provides repository event handlers to handle lifecycle stages such as before/after create, save, or delete. Use event handlers for logic suited to the repository lifecycle, but avoid stuffing complex business rules into listeners. Processes requiring transaction orchestration or multiple steps should live in a service and be exposed through a custom endpoint.

Validation metadata and returned errors should be tested through real HTTP requests. Do not rely on the client to enforce validation annotations.

## 16. Securing Exported Repository APIs

Repository exporting makes repository methods accessible over HTTP. That does not mean every user should be allowed to invoke every method.

When introducing Spring Data REST into an application, you should:

- Enable authentication and authorization with Spring Security.
- Restrict HTTP methods and repository resources by user role.
- Enforce per-record or per-tenant access control, not just URL-level checks.
- Hide internal repositories and query methods using appropriate export configuration.
- Review association resources because they can also allow reading or modifying relationships.
- Avoid exposing sensitive fields simply because an entity has getters.
- Test direct requests to endpoints even when links are not rendered.

HATEOAS helps clients discover published capabilities, but links are not an authorization mechanism. The server must protect every endpoint independently of any previous response.

## 17. Testing Spring Data REST with MockMvc

You can use `@SpringBootTest` and `@AutoConfigureMockMvc` to test the exporter alongside the real repository:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PersonRepositoryRestTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    PersonRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();
        repository.save(new Person("An", "Nguyen"));
    }

    @Test
    void exposesPeopleCollectionAsHal() throws Exception {
        mockMvc.perform(get("/people")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.people").isArray());
    }
}
```

The example assumes the collection relation is set to `people`. If the application has a base path, call `/api/people`. If security is enabled, tests must configure an appropriate user or authentication.

You should also test:

- The root endpoint includes links to exported repositories.
- The item resource includes a self link.
- Search methods appear under the `search` relation and return expected results.
- Pagination links and `page` metadata are accurate.
- Association links point to the right resources.
- Projections and excerpt projections expose only the intended fields.
- Repositories or methods with `exported = false` do not appear.
- Unauthorized requests are rejected even when calling the URI directly.

## 18. When Should You Use Spring Data REST?

Spring Data REST is a good fit when:

- The API closely matches the aggregate and repository model.
- CRUD makes up the majority of operations to expose.
- You need to quickly build a consistent hypermedia API.
- Clients can consume HAL and discover resources via links.
- Data can be shaped using projections, excerpts, and repository configuration.

Custom Spring MVC controllers with Spring HATEOAS may be a better fit when:

- Endpoints represent business use cases rather than direct CRUD.
- A single operation coordinates multiple aggregates or multiple services.
- Requests/responses require dedicated DTOs and custom semantics.
- Access permissions and state transition rules are complex.
- Tight control over the HTTP contract, status codes, or workflows is required.

Both approaches can coexist. Spring Data REST exposes stable CRUD resources; custom controllers provide business operations and can still use Spring HATEOAS to link back to repository resources.

## 19. Common Mistakes

**Assuming every repository should be exported.** Review repository detection and expose only the interfaces that are needed.

**Treating Spring Data REST as CRUD controllers without API design.** Paths, relations, projections, associations, and exposure are all part of the contract that must be decided.

**Returning entities with all default fields.** Check what data is exposed; use projections or custom representations when fields need to be restricted.

**Confusing association links with embedded resources.** Links point to association endpoints; projections/excerpts can bring related data into the response.

**Assuming excerpt projections apply automatically to item resources.** Excerpts primarily apply when an item appears inside a collection or related resource; item endpoints require an explicitly requested projection.

**Hiding links and thinking endpoints are secured.** Security must validate direct requests on the server.

**Using Spring Data REST for multi-step workflows.** Move complex business processes into services and custom controllers.

**Hardcoding URIs in processors.** Use link builders based on controller mappings and test URIs behind base paths/proxies.

**Failing to test excerpt or relation changes.** These are contract changes that can break running clients.

## 20. Hands-on Exercise and Completion Criteria

Build a user management API with Spring Data REST:

1. Create a `Person` entity and a `PersonRepository` extending `JpaRepository`.
2. Use `@RepositoryRestResource` to set the path `people` and collection relation `people`.
3. Call the root endpoint with HAL JSON and discover the link to the collection.
4. Read the collection, read an item, and create an item using the appropriate requests.
5. Add a `findByLastName` query method with `@RestResource` and `@Param`.
6. Verify the search link and filtering results.
7. Add an association to `Address` and confirm the association link.
8. Create a `PersonSummary` projection and an excerpt projection for the collection.
9. Configure the `/api` base path and confirm links are updated.
10. Hide an internal repository method and secure endpoints with Spring Security.
11. Add a `RepresentationModelProcessor` to expose a help link.
12. Write MockMvc tests for root, collection, item, search, projection, and security.

You understand Spring Data REST and HATEOAS when you can explain how repositories become REST resources, discover the API from the HAL root, use search and association links, control representations with projections, configure exports, add processors/custom controllers, and secure endpoints. Choose Spring Data REST for suitable CRUD resources and combine it with custom controllers when business use cases need to be expressed clearly.

## Official References

- [Spring Data REST Reference Documentation](https://docs.spring.io/spring-data/rest/reference/)
- [Spring Data REST – Repository resources and discoverability](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST – Projections and excerpts](https://docs.spring.io/spring-data/rest/reference/projections-excerpts.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
