# Projections in Data REST

Spring Data REST publishes repositories as REST resources and generates a default representation from the domain model. In many scenarios, clients only need a subset of properties: a list screen only needs name and email, a detail page needs the address as well, and an admin screen may need aggregated information. If every client receives the same large representation, responses can carry unnecessary data and contracts become harder to evolve.

Projections let you define different views over the same domain type. In Spring Data REST, a projection is typically a Java interface annotated with `@Projection`. Getters on the interface define which properties are included in the representation. Clients select a projection by its declared name using the `projection` query parameter. Another projection can be configured as an excerpt to be applied automatically when the resource appears in a collection.

Projections help control the structure of published data, but they do not replace authorization, do not alter the entity stored in the database, and do not guarantee that queries read only the projected columns. This lesson covers how to declare, register, select, and test projections in Spring Data REST; how to use excerpts and computed properties; and the risks around sensitive data, lazy relationships, and API compatibility.

After this lesson, you will be able to:

- Explain projections in Spring Data REST and why multiple representations are needed for the same entity.
- Create a projection interface using `@Projection`.
- Understand the roles of `name` and `types`.
- Register projections via package scanning or explicit configuration.
- Select a projection using the `projection` query parameter.
- Distinguish request-selected projections from excerpt projections.
- Configure excerpts using `@RepositoryRestResource(excerptProjection = ...)`.
- Create nested projections and computed properties using `@Value`.
- Discover projections via the ALPS profile.
- Identify the risk when projections access data marked with `@JsonIgnore`.
- Test representations with MockMvc and manage contract changes.

## 1. What Problem Do Projections Solve?

Suppose a customer management system has an entity:

~~~java
@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String firstName;
    private String lastName;
    private String email;
    private String phone;

    @OneToOne
    private Address address;

    // constructors, getters and setters
}
~~~

JPA imports for the entity:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
~~~

The repository published by Spring Data REST:

~~~java
@RepositoryRestResource(path = "customers")
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

Imports:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
~~~

A client displaying a customer list might only need the name and email. Another client on a detail page needs the phone number and address. Using the default representation for all of them forces the list client to receive extra data it does not use.

Two projections can be defined:

- `customerSummary`: display name and email.
- `customerDetails`: name, email, phone number, and address.

Both apply to `Customer`. The domain model and repository remain singular; projections simply create different views when Spring Data REST builds representations.

### 1.1. A Projection Is a Representation View

A projection determines which properties a representation is allowed to present. It does not create a new entity, change persisted data, or create a new repository.

| Component | Role |
|---|---|
| Entity | Domain model and persisted state |
| Repository | Accesses aggregate/domain objects |
| Projection interface | Declares the published view |
| Projection name | Name clients use to select the view |
| Representation | JSON/HAL returned to the client |

For example, the same customer can be represented as:

~~~json
{
  "firstName": "An",
  "lastName": "Nguyen",
  "email": "an@example.com"
}
~~~

Or:

~~~json
{
  "firstName": "An",
  "lastName": "Nguyen",
  "email": "an@example.com",
  "phone": "+84-900-123-456",
  "address": {
    "city": "Ho Chi Minh City",
    "country": "Vietnam"
  }
}
~~~

Which properties appear depends on the chosen projection and relationship configuration. Resource hypermedia links are still published by Spring Data REST according to repository configuration.

### 1.2. REST Projections Are Not Database Query Projections

Spring Data provides projection capabilities at the repository query layer, such as query methods returning interfaces or DTOs to fetch only part of the data. That is a related mechanism, yet distinct from the projections Spring Data REST uses to shape HTTP representations.

Spring Data REST projections are applied when building the representation from the domain object. Do not assume that declaring a REST projection causes the ORM to query only the columns with getters on the interface. If the goal is optimizing queries or reducing database read volume, inspect query projections, fetch plans, and relationship loading separately.

## 2. Declaring a Projection with @Projection

A projection is usually an interface with getters matching the properties to publish.

Example:

~~~java
@Projection(
    name = "customerSummary",
    types = Customer.class
)
public interface CustomerSummary {

    String getFirstName();

    String getLastName();

    String getEmail();
}
~~~

Import:

~~~java
import org.springframework.data.rest.core.config.Projection;
~~~

Explanation:

- `@Projection` marks the interface as a projection for Spring Data REST.
- `name` is the name clients pass in the `projection` query parameter.
- `types` specifies the domain type(s) the projection applies to.
- Getters declare the properties included in the representation.

In the example, the projection is named `customerSummary`. This name does not depend on the interface name `CustomerSummary`. Clients must use the exact `name` value.

### 2.1. Selecting a Projection via Query Parameter

Once the projection is registered, clients can request:

~~~http
GET /customers/42?projection=customerSummary
Accept: application/hal+json
~~~

Spring Data REST returns the representation according to the selected projection. Example:

~~~json
{
  "firstName": "An",
  "lastName": "Nguyen",
  "email": "an@example.com",
  "_links": {
    "self": {
      "href": "http://localhost:8080/customers/42?projection=customerSummary"
    }
  }
}
~~~

If the resource supports projections, the self link may be represented as a URI template with a `projection` variable:

~~~json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/customers/42{?projection}",
      "templated": true
    }
  }
}
~~~

Clients can discover representation options from hypermedia metadata and append the corresponding query parameter.

### 2.2. Projection Name Must Match the Annotation

Example:

~~~java
@Projection(name = "summary", types = Customer.class)
public interface CustomerNameAndEmail {
    String getFirstName();
    String getEmail();
}
~~~

Correct request:

~~~http
GET /customers/42?projection=summary
~~~

The query parameter value must be `summary` because that is the value of the `name` attribute, not the interface name `CustomerSummary`.

### 2.3. Multiple Projections Can Be Defined for the Same Type

Example:

~~~java
@Projection(name = "summary", types = Customer.class)
public interface CustomerSummary {
    String getFirstName();
    String getLastName();
    String getEmail();
}
~~~

~~~java
@Projection(name = "contact", types = Customer.class)
public interface CustomerContact {
    String getFirstName();
    String getLastName();
    String getEmail();
    String getPhone();
}
~~~

~~~java
@Projection(name = "details", types = Customer.class)
public interface CustomerDetails {
    String getFirstName();
    String getLastName();
    String getEmail();
    String getPhone();
    Address getAddress();
}
~~~

Clients can choose the view suited to the task:

| Request | Purpose |
|---|---|
| `?projection=summary` | Lists or search results |
| `?projection=contact` | Contact information screen |
| `?projection=details` | Detail screen |

Name projections after the representation's use case, keeping names short, stable, and meaningful to clients.

## 3. Where Does Spring Data REST Look for Projections?

Spring Data REST automatically discovers interfaces annotated with `@Projection` if they reside in the same package as the domain type or a subpackage of that package.

Example package layout:

~~~text
com.example.store
├── customer
│   ├── Customer.java
│   ├── CustomerSummary.java
│   ├── CustomerDetails.java
│   └── CustomerRepository.java
└── address
    ├── Address.java
    └── AddressRepository.java
~~~

Because the projections sit in `com.example.store.customer`, the same package as `Customer`, they are discovered under the package scan rule.

If you place a projection in a package outside that scope, Spring Data REST will not automatically find it merely because the interface has the annotation. In that case, you must register the projection explicitly.

### 3.1. Manual Registration with RepositoryRestConfiguration

Projections can be registered via `RepositoryRestConfiguration`:

~~~java
@Configuration
public class DataRestConfiguration
        implements RepositoryRestConfigurer {

    @Override
    public void configureRepositoryRestConfiguration(
            RepositoryRestConfiguration config,
            CorsRegistry cors) {

        config.getProjectionConfiguration()
            .addProjection(CustomerSummary.class);
    }
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.rest.core.config.RepositoryRestConfiguration;
import org.springframework.data.rest.webmvc.config.RepositoryRestConfigurer;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
~~~

The projection still must be annotated with `@Projection`. Manual configuration simply provides an explicit registration path when default package scanning does not fit.

### 3.2. Choosing a Consistent Registration Strategy

For small modules, placing projections next to the domain type is usually simple and easy to locate. For multi-module applications or packages organized by API layer, explicit registration can be used.

Whichever approach you pick, ensure projections belong to the right domain type and projection names are not confused across resources.

## 4. What is an Excerpt Projection?

An excerpt is a projection applied automatically when a resource appears in a collection or is embedded inside a related resource. It creates a preview representation for collections without forcing clients to send the `projection` query parameter for individual elements.

For example, a customer list typically needs only name and email. `CustomerSummary` can be used as an excerpt:

~~~java
@RepositoryRestResource(
    path = "customers",
    excerptProjection = CustomerSummary.class
)
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

When a client requests the collection:

~~~http
GET /customers
Accept: application/hal+json
~~~

customers embedded in the collection will use the excerpt projection. The representation might look like:

~~~json
{
  "_embedded": {
    "customers": [
      {
        "firstName": "An",
        "lastName": "Nguyen",
        "email": "an@example.com",
        "_links": {
          "self": {
            "href": "http://localhost:8080/customers/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/customers"
    }
  }
}
~~~

### 4.1. Excerpts Do Not Automatically Apply to Item Resources

This is an important point to remember when designing an API:

- `GET /customers` returns the collection; the excerpt projection is used for elements inside the collection.
- `GET /customers/42` returns the item resource; the excerpt does not automatically apply simply because the repository declared `excerptProjection`.
- Clients can select a projection for an item resource via `?projection=...` if that projection is registered.

Excerpts are designed to provide a default preview inside collections. When configuring an excerpt, test collection responses and item responses separately.

### 4.2. Excerpts Can Embed Relationship Data

Suppose a customer has a relationship to an address. If you want the collection to also show the city without requiring clients to make an extra call to the address endpoint for each customer, you can create a nested projection:

~~~java
@Projection(name = "summaryWithCity", types = Customer.class)
public interface CustomerSummaryWithCity {

    String getFirstName();

    String getLastName();

    String getEmail();

    AddressSummary getAddress();

    interface AddressSummary {
        String getCity();
        String getCountry();
    }
}
~~~

Then configure:

~~~java
@RepositoryRestResource(
    path = "customers",
    excerptProjection = CustomerSummaryWithCity.class
)
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

The address portion is rendered inline according to the getters in the nested projection. Relationship links may still be published so clients can navigate to the standalone address resource.

### 4.3. Considering Compatibility Impact of Excerpts

Configuring `excerptProjection` changes the default representation of the collection. If the API is already consumed by clients, adding or changing an excerpt can alter responses unexpectedly.

Before changing an excerpt in a released API, check:

- Whether clients depend on the current properties.
- Whether fields dropped from the collection representation are still needed by older clients.
- Whether embedded relationship data significantly increases response size.
- Whether versioning or a migration period is needed.

## 5. Nested Projections for Relationships

A projection can return another interface to limit the data of a relationship. This is helpful when an entity has a large association but clients only need a few properties.

Example:

~~~java
@Projection(name = "customerDetails", types = Customer.class)
public interface CustomerDetails {

    String getFirstName();

    String getLastName();

    AddressView getAddress();

    interface AddressView {
        String getCity();
        String getCountry();
    }
}
~~~

The projection does not force clients to receive the entire address object graph. Only properties declared in the nested interface are included in the view.

If the relationship is a collection, you can declare a collection of projection interfaces:

~~~java
@Projection(name = "orderSummary", types = Order.class)
public interface OrderSummary {

    String getOrderNumber();

    List<LineItemView> getItems();

    interface LineItemView {
        String getProductName();
        Integer getQuantity();
    }
}
~~~

Import:

~~~java
import java.util.List;
~~~

Verify how the serializer handles associations given your repository configuration and relationship type. An association managed by its own repository can still carry navigation links; nested projections can provide inline data according to the chosen view.

## 6. Computed Properties with @Value

Projections do more than select existing properties. They can also create read-only properties from entity data using Spring Expression Language (SpEL).

For example, an entity has `firstName` and `lastName`. A projection can produce `fullName`:

~~~java
@Projection(name = "withFullName", types = Customer.class)
public interface CustomerWithFullName {

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getFullName();

    String getEmail();
}
~~~

Imports:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.rest.core.config.Projection;
~~~

The representation can include:

~~~json
{
  "fullName": "An Nguyen",
  "email": "an@example.com"
}
~~~

`target` references the domain object being projected. The expression combines the two properties and returns a read-only value. There is no need to add a `fullName` field to the entity or store it in the database.

### 6.1. Using Computed Properties with Restraint

SpEL makes it easy to create convenient fields for clients, but complex expressions can make projections hard to test and maintain.

Use them for simple, easy-to-understand transformations such as:

- Concatenating first and last names.
- Building display labels from fields.
- Computing simple read-only descriptive values.

For complex business logic, consider a service or an explicitly constructed representation model.

## 7. Projections and @JsonIgnore Data

Projections can surface data that Jackson normally omits via `@JsonIgnore`. This is an important security risk.

Example entity:

~~~java
@Entity
public class Account {

    @Id
    @GeneratedValue
    private Long id;

    private String username;

    @JsonIgnore
    private String passwordHash;

    // getters and setters
}
~~~

Imports:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
~~~

`@JsonIgnore` prevents the `passwordHash` field from appearing in normal serialization. However, if a projection declares the corresponding getter:

~~~java
@Projection(name = "accountInternal", types = Account.class)
public interface AccountInternal {

    String getUsername();

    String getPasswordHash();
}
~~~

the projection can include that field in the representation. Spring Data REST cannot know on its own which properties are sensitive in your application's business domain.

Therefore:

- Never use projections to expose passwords, password hashes, tokens, secrets, or internal data.
- Never treat `@JsonIgnore` as an authorization boundary.
- Never publish sensitive projections assuming clients will not guess the projection name.
- Enforce access permissions and filter returned data on the server.
- Write tests verifying that sensitive fields never appear in any representation.

A projection is a data presentation contract, not a security mechanism.

## 8. Discovering Projections via ALPS

Spring Data REST publishes ALPS (Application-Level Profile Semantics) metadata to describe an API's descriptors and transitions. Clients can follow the `profile` link at the root resource to discover profiles.

For the `customers` repository, the corresponding ALPS document can be found at a path like:

~~~http
GET /alps/customers
Accept: application/alps+json
~~~

In ALPS, projections are listed under the `projection` descriptor of the GET transition. Each projection has a descriptor carrying the name declared in `@Projection(name = "...")` and child descriptors describing published properties.

Abbreviated example:

~~~json
{
  "id": "get-customer",
  "name": "customer",
  "type": "SAFE",
  "descriptors": [
    {
      "name": "projection",
      "type": "SEMANTIC",
      "descriptors": [
        {
          "name": "customerSummary",
          "type": "SEMANTIC",
          "descriptors": [
            {
              "name": "firstName",
              "type": "SEMANTIC"
            },
            {
              "name": "lastName",
              "type": "SEMANTIC"
            },
            {
              "name": "email",
              "type": "SEMANTIC"
            }
          ]
        }
      ]
    }
  ]
}
~~~

ALPS helps clients or tools discover the projection options published by the API. Clients still need to understand the query parameter conventions and how representations are returned.

## 9. Testing Projections with MockMvc

Tests must verify that the right projection is applied and that properties outside the projection do not appear.

With Spring Boot, you can use `@SpringBootTest` combined with `@AutoConfigureMockMvc` to test the full Spring Data REST configuration.

Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CustomerProjectionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void returnsCustomerSummaryProjection() throws Exception {

        mvc.perform(get("/customers/42")
                .param("projection", "customerSummary")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.firstName").value("An"))
            .andExpect(jsonPath("$.lastName").value("Nguyen"))
            .andExpect(jsonPath("$.email").value("an@example.com"))
            .andExpect(jsonPath("$.phone").doesNotExist())
            .andExpect(jsonPath("$.address").doesNotExist());
    }
}
~~~

The example assumes a customer with ID 42 has already been seeded before the test. In a real suite, create test data via the repository during setup or use an explicit fixture.

Key imports:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

### 9.1. Testing Excerpts on Collections

An excerpt projection is applied automatically to collections, so test it separately:

~~~java
mvc.perform(get("/customers")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.customers[0].firstName").exists())
    .andExpect(jsonPath("$._embedded.customers[0].email").exists())
    .andExpect(jsonPath("$._embedded.customers[0].phone").doesNotExist());
~~~

The relation name in `_embedded` depends on repository and resource rel configuration. Use the exact rel published by the application.

### 9.2. Testing That Item Resources Do Not Auto-Apply Excerpts

Even if a repository declares an excerpt, verify that the item resource returns its default contract representation or the explicitly requested projection:

~~~java
mvc.perform(get("/customers/42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.firstName").exists());
~~~

Then test the request with the projection query parameter to confirm the specific view. This prevents confusion between collection default excerpts and client-selected projections.

### 9.3. Testing Sensitive Data

If an entity has secret properties, verify they never appear in permitted representations:

~~~java
mvc.perform(get("/accounts/42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.passwordHash").doesNotExist());
~~~

Also audit all registered projections to make sure no projection accidentally includes sensitive fields in responses.

## 10. How Do Projections Affect Performance?

Projections generally produce slimmer responses because only declared getters are serialized into the representation. That can shrink JSON size and network transfer volume.

However, never equate a smaller response with a lighter database query.

Scenarios to examine:

- The entity is already loaded in full before the projection is applied.
- Getters for lazy associations can trigger extra queries.
- Nested projections can traverse multiple relationships.
- Collection excerpts can cause N+1 queries if each element loads its relationships separately.
- Computed properties can touch properties unexpectedly.

Use SQL logging, query metrics, and integration tests to observe actual fetch behavior. If database optimization is needed, use entity graphs, fetch joins, batch fetching, or appropriate query projections in Spring Data JPA.

## 11. How Do Projections Differ from DTOs and Custom Controllers?

Projections, DTOs, and custom controllers can all create representations distinct from the entity, yet they solve different problems.

| Mechanism | Best Fit When | Characteristics |
|---|---|---|
| Spring Data REST projection | Multiple views are declared on repository resources | Interfaces, getters, and query parameters |
| Excerpt projection | Collections need a default preview | Applied automatically when a resource appears in a collection |
| DTO projection in repository queries | You need return type control and query optimization | Can use interface or class-based query projections |
| Custom controller + DTO | Custom API logic or specialized response structure is needed | Full control over endpoints and representations |

If the requirement is simply a few different read views over repository resources, projections keep the API concise and aligned with Spring Data REST hypermedia.

If an endpoint needs to aggregate data from multiple aggregates, apply dedicated business logic, or expose a complex response contract, custom controllers and DTOs can be clearer.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using the interface name instead of `@Projection.name` | Query parameter fails to select the view | Use the exact `name` value |
| Placing projections outside scanned packages | Spring Data REST does not discover the projection | Place near the domain type or register manually |
| Forgetting `@Projection` | Interface is not recognized as a projection | Add the annotation and `types` |
| Assuming excerpts apply to item resources | Item response differs from expectations | Test collections and items separately |
| Using projections as an authorization mechanism | Sensitive data can be exposed | Enforce permissions and exposed fields on the server |
| Assuming `@JsonIgnore` always blocks projections | Projections can include ignored fields in responses | Do not declare sensitive fields in projections |
| Using overly deep nested projections | Large responses or extra queries | Limit the graph and measure actual queries |
| Treating projections as automatic SQL optimization | Wrong expectations about fetch plans | Use query projections/fetch plans when needed |
| Changing an excerpt after API release | Existing clients may break | Assess compatibility and run contract tests |
| Not testing property names | Responses change silently | Write JSONPath contract tests |

## 13. Workflow for Designing Projections

When adding projections to Spring Data REST, follow this sequence:

1. Identify the clients and tasks needing a different view of a domain resource.
2. List the exact properties to publish.
3. Strip sensitive data and internal fields from the projection.
4. Create an interface with `@Projection`, `name`, and `types`.
5. Place the interface in the domain type's package or a subpackage; otherwise register it manually.
6. Select the projection with `?projection=...` when clients need an explicit view.
7. Use `excerptProjection` when a collection needs a default preview.
8. Create nested projections or computed properties only when there is a clear need.
9. Check the ALPS profile to confirm the projection is published.
10. Test items, collections, nested data, and sensitive fields.
11. Measure query behavior if the projection accesses associations.
12. Evaluate compatibility before altering released excerpts or projections.

## 14. Conclusion

Projections in Spring Data REST provide multiple views over the same domain type through interfaces annotated with `@Projection`. Clients select a projection using the `name` value in the `projection` query parameter. For collection resources, `excerptProjection` lets you apply a default projection to generate previews for embedded elements; excerpts do not automatically apply to item resources.

Nested projections and `@Value` can tailor representations more closely to client needs, but every getter must be reviewed for sensitive data exposure and relationship-loading costs. Projections do not replace authorization and do not guarantee the database reads only declared fields. By placing projections in the right packages, publishing clear names, testing HAL representations, and monitoring query behavior, Spring Data REST can serve diverse read requirements while keeping the domain model and repositories unified.

## References

- [Spring Data REST Reference — Projections and Excerpts](https://docs.spring.io/spring-data/rest/reference/projections-excerpts.html): declaring projections, selecting via query parameters, registration, ALPS, and excerpt projections.
- [Spring Data Commons Reference — Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html): interface projections, nested projections, and repository-level projection forms.
- [Spring Data REST API — Projection](https://docs.spring.io/spring-data/rest/docs/current/api/org/springframework/data/rest/core/config/Projection.html): projection annotation and `name`, `types` attributes.
- [Spring Data REST API — RepositoryRestConfiguration](https://docs.spring.io/spring-data/rest/docs/current/api/org/springframework/data/rest/core/config/RepositoryRestConfiguration.html): configuring projections in Spring Data REST.
