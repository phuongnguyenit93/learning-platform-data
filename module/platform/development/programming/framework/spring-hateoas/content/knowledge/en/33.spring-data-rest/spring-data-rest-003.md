# Repository Collection Resources

## Objectives

After this lesson, you will be able to explain the collection resource that Spring Data REST generates from a repository, distinguish a collection resource from an item resource, configure URI paths and relations with `@RepositoryRestResource`, expose search queries with `@RestResource`, read HAL structures with embedded items and links, and control pagination, sorting, and the scope of exported repositories.

## 1. Spring Data REST Turns Repositories into HTTP Resources

Spring Data REST builds REST APIs on top of Spring Data repositories. When a repository is exported, the framework automatically creates endpoints for the collection and individual items, and publishes hypermedia links so clients can discover resources.

For example, a repository managing `Person` can automatically provide:

| Request | Resource or Action |
|---|---|
| `GET /people` | Read the people collection |
| `POST /people` | Create a new person |
| `GET /people/{id}` | Read a single person |
| `PUT /people/{id}` | Replace person data |
| `PATCH /people/{id}` | Partially update a person |
| `DELETE /people/{id}` | Delete a person |
| `GET /people/search` | Discover exported search queries |

The exact paths depend on repository configuration, the base path, and the ID type. Spring Data REST generates these endpoints from repository metadata; you do not need to manually write CRUD controllers for basic operations.

A **collection resource** represents a set of resources along with related navigation capabilities. An **item resource** represents a specific element in the collection. The two resource types have different structures and purposes.

## 2. Declaring an Exported Repository

Suppose an application manages a directory. The `Person` entity has an ID, first name, and last name:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "people")
public class Person {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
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

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    public void setLastName(String lastName) {
        this.lastName = lastName;
    }
}
```

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
        collectionResourceRel = "people",
        path = "people"
)
public interface PersonRepository
        extends JpaRepository<Person, Long> {
}
```

The two attributes in `@RepositoryRestResource` serve distinct roles:

- `path = "people"` sets the path segment of the collection resource, so the collection endpoint is `/people`.
- `collectionResourceRel = "people"` sets the relation used when linking to the collection and when placing items inside `_embedded`.

If omitted, Spring Data REST derives the path and relation from the domain type using default rules. For public APIs, declaring them explicitly keeps URLs and relations insulated from Java class renames.

The repository must reside within the package scope scanned by Spring Data. The application also needs Spring Data REST and the matching repository module configured, such as Spring Data JPA along with the Spring Data REST starter in a Spring Boot application.

## 3. Collection Resource vs. Item Resource

When a client calls `GET /people`, Spring Data REST returns the collection representation. When a client calls `GET /people/42`, the framework returns the representation of a specific item.

A collection resource may contain:

- `_embedded`: the items belonging to the collection.
- `_links.self`: link to the current collection.
- `_links.profile`: link to the profile describing the structure or semantics of the resource.
- `_links.search`: link to exported search queries.
- `page`: pagination metadata when results are paginated.

An item resource typically contains the data of a single `Person` along with links such as `self` and links related to the collection.

Illustrative HAL response for `GET /people`:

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
      },
      {
        "firstName": "Binh",
        "lastName": "Tran",
        "_links": {
          "self": {
            "href": "http://localhost:8080/people/2"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/people{?page,size,sort}",
      "templated": true
    },
    "profile": {
      "href": "http://localhost:8080/profile/people"
    },
    "search": {
      "href": "http://localhost:8080/people/search"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 2,
    "totalPages": 1,
    "number": 0
  }
}
```

This is an illustrative response; the actual host, number of links, and metadata depend on configuration, data, and the Spring Data REST version.

The key point is that a collection is not represented as a bare JSON array. HAL wraps items inside `_embedded` and provides `_links` at the collection level. Clients can discover the next page or search endpoint from the response without guessing URLs.

## 4. Discovering Repositories from the API Root

Spring Data REST can publish exported repositories at the API root. With the repository above, the request:

```http
GET /
Accept: application/hal+json
```

can return a link to the collection:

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

The `people` relation comes from `collectionResourceRel`. Clients start at the root, locate the required relation, and follow `href` to reach the collection resource.

If the application sets a base path:

```yaml
spring:
  data:
    rest:
      base-path: /api
```

then the collection can reside at `/api/people`. Links generated by Spring Data REST will reflect the configured base path. Clients should follow links in responses rather than hardcoding `/people`.

## 5. Customizing Path and Relation

`path` and relation are two separate parts of the contract:

| Configuration | Effect |
|---|---|
| `path` | URI path of the collection resource |
| `collectionResourceRel` | Relation used to discover the collection and place the collection in HAL |
| `exported` | Determines whether the repository is published |

For example, if the domain class is named `Person` but the API should use the name `contacts`:

```java
@RepositoryRestResource(
        path = "contacts",
        collectionResourceRel = "contacts"
)
public interface PersonRepository
        extends JpaRepository<Person, Long> {
}
```

The collection is accessed via `/contacts`, and the collection relation is `contacts`. Changing the path does not rename the Java class or database table.

Do not confuse a relation with an endpoint path. `contacts` in `_links` is the semantics of the link; `/contacts` is the concrete URI the server uses. The two values may look identical, but they serve different purposes.

## 6. Exposing Repository Search Queries

Spring Data REST can export repository query methods under a search resource. For example, finding people by last name:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.query.Param;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(
        collectionResourceRel = "people",
        path = "people"
)
public interface PersonRepository
        extends JpaRepository<Person, Long> {

    @RestResource(
            path = "by-last-name",
            rel = "byLastName"
    )
    Page<Person> findByLastName(
            @Param("name") String lastName,
            Pageable pageable
    );
}
```

Spring Data REST publishes this query under the search resource:

```http
GET /people/search
Accept: application/hal+json
```

The search resource lists exported query methods. Clients can see the `byLastName` relation and follow the link to the corresponding query.

Request to find people by last name:

```http
GET /people/search/by-last-name?name=Nguyen&page=0&size=20
Accept: application/hal+json
```

Annotation meanings:

- `@RestResource(path = "by-last-name")` sets the path of the query endpoint.
- `rel = "byLastName"` sets the relation name published by the search resource.
- `@Param("name")` specifies the query parameter name receiving the last name value.
- `Pageable` enables the query to return paginated results.

If not customized with `@RestResource`, Spring Data REST derives the path and relation from the repository method name. Set explicit names when clients need a stable, easy-to-understand relation.

## 7. Collection Pagination and Sorting

Collection resources can be paginated. Common default query parameters:

- `page`: page index, starting from 0 by default.
- `size`: maximum number of elements in a page.
- `sort`: property and sort direction.

Example:

```http
GET /people?page=0&size=20&sort=lastName,asc
Accept: application/hal+json
```

Spring Data REST returns the items of the current page along with metadata:

```json
{
  "_embedded": {
    "people": []
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/people?page=0&size=20&sort=lastName,asc"
    },
    "next": {
      "href": "http://localhost:8080/people?page=1&size=20&sort=lastName,asc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 85,
    "totalPages": 5,
    "number": 0
  }
}
```

The `first`, `prev`, `self`, `next`, and `last` relations appear depending on the page position. Clients should follow the href values provided by the server; do not assemble URLs manually or calculate the next page number yourself.

You can adjust the pagination policy in Spring Boot configuration:

```yaml
spring:
  data:
    rest:
      default-page-size: 20
      max-page-size: 100
```

`default-page-size` is used when the client omits `size`. `max-page-size` caps the maximum number of elements the server accepts for a single request. Defaults and limits should be chosen based on query cost, representation size, and client capabilities.

If you change the names of the page, size, or sort parameters, update the API documentation and test the generated links. Never assume clients will always use the default query parameter names if the application has customized the configuration.

## 8. Collection Resources and Embedded Data

The collection relation determines the key name inside `_embedded`. With:

```java
@RepositoryRestResource(
        collectionResourceRel = "people",
        path = "people"
)
public interface PersonRepository
        extends JpaRepository<Person, Long> {
}
```

items are embedded under `_embedded.people`.

This is part of the hypermedia contract. If you change the relation to `contacts`, clients reading `_embedded.people` will no longer find the collection even though the entity data has not changed.

Do not embed all entity relationships just because Spring Data REST can discover associations. Consider which data is allowed to be published, response size, and client access permissions. For relationships requiring separate navigation, Spring Data REST typically publishes links to related resources; clients can follow those links when needed.

Association links and embedded data are also affected by repository configuration, projections, Jackson, and access permissions. Test actual responses rather than assuming all JPA relationships will appear directly inside `_embedded`.

## 9. Controlling Which Repositories Are Exported

Not every repository in an application should become a public API. You can disable exporting at the repository level:

```java
@RepositoryRestResource(exported = false)
public interface InternalAuditRepository
        extends JpaRepository<AuditRecord, Long> {
}
```

You can hide an individual query method:

```java
@RestResource(exported = false)
List<Person> findByInternalFlagTrue();
```

When a method is not exported, clients cannot call it through the corresponding repository endpoint. This helps limit the API surface, though it does not replace authorization.

If a repository is exported, configure Spring Security to control who can read the collection, create items, update, or delete resources. Do not rely on whether a link appears to protect data; the server must check permissions on every request.

Also consider methods inherited from `CrudRepository` or `JpaRepository`. Spring Data REST has default export rules for repository operations. If an operation does not fit the contract or security policy, configure it explicitly instead of assuming clients will not find the endpoint.

## 10. Projections and Item Shape in Collections

By default, an item's representation reflects the properties exposed by Spring Data REST from the domain object. If the collection needs a leaner view, you can use a projection to expose a specific set of fields.

Example projection:

```java
import org.springframework.data.rest.core.config.Projection;

@Projection(name = "summary", types = Person.class)
public interface PersonSummary {

    String getFirstName();

    String getLastName();
}
```

Clients can request a registered projection:

```http
GET /people?projection=summary
Accept: application/hal+json
```

The projection changes the shape of item data in the representation; the collection resource keeps its role as a container along with links and pagination metadata.

Projections are not an authorization mechanism. If a sensitive field must not be accessible, control exposure at the domain/API and authorization layers rather than relying on clients not selecting a projection containing that field.

## 11. Testing Collection Resources

You can test Spring Data REST endpoints with MockMvc in a test context that has the repository and Spring Data REST configuration.

Example testing a HAL collection:

```java
mockMvc.perform(get("/people")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._embedded.people").isArray())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.search.href").exists())
    .andExpect(jsonPath("$.page.number").value(0));
```

Testing the search resource:

```java
mockMvc.perform(get("/people/search")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.byLastName.href").exists());
```

Testing a query endpoint:

```java
mockMvc.perform(get("/people/search/by-last-name")
        .param("name", "Nguyen")
        .param("page", "0")
        .param("size", "10")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.people").isArray())
    .andExpect(jsonPath("$._links.self.href")
            .value(containsString("name=Nguyen")));
```

The assertions above assume the repository method is exported with the `byLastName` relation, the collection relation is `people`, and the application uses HAL. Adjust them for your project's base path, relation configuration, and actual responses.

You should also verify:

1. The API root has the `people` relation pointing to the collection.
2. An empty collection still preserves the contract's structure and relations.
3. Items in `_embedded.people` have valid self links.
4. `page`, `size`, and `sort` are applied accurately.
5. Navigation links preserve search query parameters when appropriate.
6. Query methods marked `exported = false` do not appear in the search resource.
7. Repositories with export disabled are not published at the API root.
8. Unauthorized users receive the appropriate status when accessing the collection or items.

## 12. Common Mistakes

**Confusing a collection resource with a JSON array.** Spring Data REST returns a hypermedia resource containing `_embedded`, `_links`, and potentially pagination metadata. Clients need to parse the HAL structure.

**Confusing path with relation.** `path` determines the URI; `collectionResourceRel` determines the relation name. Changing one does not necessarily change the other.

**Renaming repositories or domain classes and breaking the contract.** If relying solely on derived names, Java refactoring can alter default paths or relations. Declare them explicitly for public APIs.

**Assuming the search resource automatically publishes every service method.** Only eligible repository query methods are published. Use `@RestResource` to customize path, relation, or disable export.

**Exposing internal repositories.** Scanned repositories can become endpoints. Audit which repositories are exported and restrict methods not intended for clients.

**Treating projections as security.** Projections only shape representations. Authorization must still enforce data access rights.

**Constructing pagination URLs manually.** Clients may drop sort or filter parameters. Follow the links provided by the collection resource.

**Creating CRUD controllers that duplicate repository resources.** This can cause mapping conflicts or produce two different contracts for the same data. Use custom controllers when specific business requirements exist and define clear boundaries with repository endpoints.

## 13. Design Principles

- Use Spring Data REST when you want to expose repositories as REST resources with minimal CRUD controller boilerplate.
- Use `@RepositoryRestResource` to set paths and collection relations explicitly.
- Distinguish collection resources from item resources.
- Treat `_embedded`, `_links`, and `page` as parts of the HAL contract.
- Expose query methods intentionally using `@RestResource`.
- Limit page sizes and allow sorting on appropriate properties.
- Use `exported = false` to exclude repositories or methods from the API surface when needed.
- Use projections to shape data while enforcing authorization independently.
- Test the API root, collections, search resources, pagination, and access control with MockMvc.
- Keep paths and relations stable so clients can discover the API via hypermedia.

## Conclusion

Spring Data REST turns exported repositories into REST resources. A collection resource represents a set of entities, containing items in `_embedded`, links in `_links`, and pagination metadata when needed; an item resource represents a specific entity. `@RepositoryRestResource` controls the path and collection relation, while `@RestResource` adjusts query endpoints. Restrict exported repositories and methods, keep relations stable, configure sensible pagination, and test real HAL responses to protect the hypermedia contract.

## References

- [Spring Data REST Reference – Repository resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST Reference – Excerpt projections and projections](https://docs.spring.io/spring-data/rest/reference/projections-excerpts.html)
- [Spring Data REST Reference – Customizing the REST API](https://docs.spring.io/spring-data/rest/reference/customizing-sdr.html)
- [Spring Data REST Reference – Paging and sorting](https://docs.spring.io/spring-data/rest/reference/paging-and-sorting.html)
