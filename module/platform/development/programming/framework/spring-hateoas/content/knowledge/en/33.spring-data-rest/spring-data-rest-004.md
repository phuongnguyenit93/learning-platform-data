# Association Resources

Spring Data REST can automatically expose a sub-resource for each association of an item resource. This sub-resource is called an **association resource**. It allows clients to read or modify the relationship between two resources via dedicated HTTP requests, rather than resubmitting the entire parent entity.

For example, an employee has a direct manager and multiple roles. When the `Employee` repository is exported, Spring Data REST can expose `manager` and `roles` links on the employee representation. Clients follow a link to read the association, assign a manager, or add a role using the target resource's URI.

This lesson explains the structure and lifecycle of association resources, how Spring Data REST generates links, the difference between single-valued and collection associations, how to use `GET`, `PUT`, `POST`, and `DELETE` with the `text/uri-list` media type, how to customize or hide associations, and how to test the contract over HTTP.

## 1. What is an Association Resource?

In a domain model, an entity often references other entities. For example:

- An employee belongs to a department.
- An employee has a direct manager.
- An employee has multiple roles.
- An order has multiple line items.

Spring Data REST detects associations declared on the exported domain type and creates association resources under the corresponding item resource. The default path is built from the item path and the association property name.

For example:

~~~text
GET /employees/1
    |
    +-- self     -> /employees/1
    +-- manager  -> /employees/1/manager
    +-- roles    -> /employees/1/roles
~~~

Where:

- `/employees/1` is the employee item resource.
- `/employees/1/manager` is the association resource for the manager relationship.
- `/employees/1/roles` is the association resource for the roles collection.

An association resource represents **the relationship from a parent entity to a related entity or collection of entities**. It is neither a copy of the target resource nor an endpoint for deleting the target resource.

Spring Data REST publishes association resources for associations of exported domain types. Default paths and relations come from the property names; they can be customized using `@RestResource` on the property.

## 2. Example Model: Employee and Role

Suppose an application manages employees. Each employee can have a direct manager and multiple roles.

Employee entity:

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.FetchType;

import org.springframework.data.rest.core.annotation.RestResource;

@Entity
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "manager_id")
    private Employee manager;

    @ManyToMany
    @JoinTable(
        name = "employee_role",
        joinColumns = @JoinColumn(name = "employee_id"),
        inverseJoinColumns = @JoinColumn(name = "role_id")
    )
    @RestResource(path = "roles", rel = "roles")
    private Set<Role> roles = new LinkedHashSet<>();

    protected Employee() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Employee getManager() {
        return manager;
    }

    public void setManager(Employee manager) {
        this.manager = manager;
    }

    public Set<Role> getRoles() {
        return roles;
    }
}
~~~

Role entity:

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToMany;

@Entity
public class Role {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @ManyToMany(mappedBy = "roles")
    private Set<Employee> employees = new LinkedHashSet<>();

    protected Role() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

In this example:

- `Employee.manager` is a to-one association because each employee has at most one manager.
- `Employee.roles` is a to-many association because an employee can have multiple roles.
- `Employee.roles` is the owning side of the many-to-many relationship since it declares `@JoinTable`.
- `Role.employees` is the inverse side because it uses `mappedBy = "roles"`.

Spring Data REST does not decide business rules for relationships on its own. JPA mappings still determine how associations are persisted in the database; domain constraints and action permissions must still be enforced on the server.

## 3. Exporting Repositories so Spring Data REST Generates Resources

Repositories for both domain types can be exported as follows:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
    path = "employees",
    collectionResourceRel = "employees"
)
public interface EmployeeRepository
        extends JpaRepository<Employee, Long> {
}
~~~

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
    path = "roles",
    collectionResourceRel = "roles"
)
public interface RoleRepository
        extends JpaRepository<Role, Long> {
}
~~~

With default configuration, Spring Data REST exports collection resources and item resources for eligible repositories. For example:

~~~text
/employees
/employees/{id}
/roles
/roles/{id}
~~~

If the application sets a base path:

~~~properties
spring.data.rest.base-path=/api
~~~

the public paths will look like:

~~~text
/api/employees
/api/employees/{id}
/api/roles
/api/roles/{id}
~~~

Subsequent examples assume a base path of `/api`. When running the application, discover the root resource and follow the returned links instead of assuming a host or base path.

## 4. Association Links Appearing on Item Resources

When a client reads an employee:

~~~http
GET /api/employees/1
Accept: application/hal+json
~~~

The HAL response may include employee data and association links:

~~~json
{
  "id": 1,
  "name": "Nguyen An",
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/employees/1"
    },
    "employee": {
      "href": "http://localhost:8080/api/employees/1"
    },
    "manager": {
      "href": "http://localhost:8080/api/employees/1/manager"
    },
    "roles": {
      "href": "http://localhost:8080/api/employees/1/roles"
    }
  }
}
~~~

The `manager` and `roles` relations lead to the association resources. Clients do not need to know Java property names or construct URIs manually; they read the relation in `_links` and follow `href`.

Relation names in the response depend on export metadata and configuration. In the example, `@RestResource(path = "roles", rel = "roles")` explicitly sets both the path and the relation for the roles association.

An association link can appear even before the client loads the association data. This is intentional: the item representation provides discoverability, while the client decides when to call the association resource.

## 5. Distinguishing Association Resources from Embedded Resources

Association resources and embedded resources solve two different needs.

| Representation | Meaning | How Clients Fetch Data |
|---|---|---|
| Association link | Publishes a URI to access the relationship | Send a request to the association resource |
| Embedded resource | Includes the representation of the related resource in the current response | Read the data directly in the response |
| ID field in JSON | Identifier data per application contract | Clients still need a URI or link to navigate |

Example item response with only an association link:

~~~json
{
  "id": 1,
  "name": "Nguyen An",
  "_links": {
    "manager": {
      "href": "/api/employees/1/manager"
    }
  }
}
~~~

The client calls the manager link when it needs to read the manager. If an association is embedded via a projection or representation configuration, the data may appear directly inside `_embedded` or under a corresponding property. Embedding does not negate the association resource if the link is still published.

Do not confuse an association resource with a custom endpoint written by the application. Association resources are an automatic export mechanism of Spring Data REST based on domain mappings and repositories.

## 6. Supported HTTP Methods

Association resources support `GET`, `PUT`, `POST`, and `DELETE`. Each method has distinct semantics:

| Method | Scope | Request Media Type | Effect |
|---|---|---|---|
| GET | To-one and collection | No body required | Read the association state |
| PUT | To-one or collection | `text/uri-list` | Bind the resource pointed to by the URI to the association |
| POST | Collection associations only | `text/uri-list` | Add new elements to the collection association |
| DELETE | Association resource | No body required | Unbind the association link |

Key points to remember:

- `GET` returns the relationship state; the response can be `application/hal+json` or `application/json`.
- `PUT` and `POST` accept target resource URIs via `text/uri-list`, not an arbitrary JSON entity.
- `POST` is supported only for collection associations and is used to add elements.
- `DELETE` removes the association; it does not mean deleting the target resource's entity from its repository.
- Sending multiple URIs to a to-one association returns `400 Bad Request`.
- Non-optional associations may reject unbinding with `405 Method Not Allowed`.

Treat an association resource as an endpoint for managing relationships. Creating, updating, or deleting the target entity still belongs to that entity's own collection/item resource.

## 7. Reading a To-One Association with GET

For the manager relationship, the client follows the link from the item resource:

~~~http
GET /api/employees/1/manager
Accept: application/hal+json
~~~

The association resource returns the current relationship state. If employee 1 has employee 7 as manager, the returned representation describes the manager resource according to export configuration.

Example response format:

~~~json
{
  "id": 7,
  "name": "Tran Binh",
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/employees/7"
    }
  }
}
~~~

The important point is that the response describes the currently linked object. Clients can follow the manager's self link to access the full item resource.

If the relationship is unset, the response may indicate an empty state depending on how the serializer and Spring Data REST version handle it. Clients must handle unset associations rather than assuming a manager is always present.

## 8. Assigning or Replacing a Manager with PUT

To assign a manager to an employee, send the manager resource's URI to the association resource:

~~~http
PUT /api/employees/1/manager
Content-Type: text/uri-list

http://localhost:8080/api/employees/7
~~~

Example with curl:

~~~bash
curl -i -X PUT \
  -H "Content-Type: text/uri-list" \
  --data-binary "http://localhost:8080/api/employees/7" \
  http://localhost:8080/api/employees/1/manager
~~~

Spring Data REST reads the URI, resolves the target resource, and binds it to employee 1's manager association.

This is a relationship update request. The body is not JSON:

~~~json
{
  "id": 7
}
~~~

If you send JSON instead of `text/uri-list`, the request does not match the media type required by the association resource.

Because manager is a to-one association, send only one URI. If multiple URIs are sent, Spring Data REST returns `400 Bad Request`. To clear the current manager, use DELETE on the association resource when the mapping allows a nullable association.

## 9. Reading a Collection Association with GET

To read an employee's roles:

~~~http
GET /api/employees/1/roles
Accept: application/hal+json
~~~

The response may contain a collection representation:

~~~json
{
  "_embedded": {
    "roles": [
      {
        "id": 2,
        "name": "REVIEWER",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/roles/2"
          }
        }
      },
      {
        "id": 3,
        "name": "APPROVER",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/roles/3"
          }
        }
      }
    ]
  }
}
~~~

The relation name in `_embedded` can be customized using resource or repository relation metadata. Read actual responses and follow links rather than hardcoding key names or URIs in clients.

If the collection is large, consider pagination or dedicated query design. Association resources read current association state; they do not automatically turn every collection into an arbitrary filtered search API.

## 10. Adding Elements to a Collection with POST

To add the APPROVER role to employee 1, send the role's URI to the association resource:

~~~http
POST /api/employees/1/roles
Content-Type: text/uri-list

http://localhost:8080/api/roles/3
~~~

Curl example:

~~~bash
curl -i -X POST \
  -H "Content-Type: text/uri-list" \
  --data-binary "http://localhost:8080/api/roles/3" \
  http://localhost:8080/api/employees/1/roles
~~~

`POST` is supported for collection associations and appends new elements to the collection. Multiple URIs can be sent, one per line:

~~~text
http://localhost:8080/api/roles/3
http://localhost:8080/api/roles/4
~~~

This attaches existing resources to the collection. It does not create a new role. If a new role is needed, the client must use the roles repository's collection resource, then follow the created resource's URI and link it to the employee.

For collection associations, use POST when the goal is adding elements without resubmitting the entire parent entity.

## 11. Removing an Association with DELETE

DELETE on an association resource removes the link between the parent resource and the related resource:

~~~http
DELETE /api/employees/1/manager
~~~

For an optional manager, this clears the manager reference from employee 1. It does not delete employee 7 from the employees repository.

For a collection association resource, DELETE acts on the association represented by that endpoint. Do not assume that DELETE on an association resource deletes the item resources of the individual related elements. If a use case requires removing a specific member from a collection, verify the semantics of your version and endpoint contract; when custom semantics are needed, create an explicit command/controller.

If the association is non-optional, Spring Data REST may return `405 Method Not Allowed` when a client attempts to remove it. For instance, a relationship that is mandatory in the domain model cannot be removed from the parent entity via the association resource.

## 12. Customizing Path and Relation with @RestResource

By default, an association's path and relation come from its property name. The `@RestResource` annotation lets you change them:

~~~java
import org.springframework.data.rest.core.annotation.RestResource;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "manager_id")
@RestResource(
    path = "supervisor",
    rel = "manager"
)
private Employee manager;
~~~

In the example:

- The association resource path becomes `/employees/{id}/supervisor`.
- The relation in HAL remains `manager`.

This decouples public URI names from Java property names. You can refactor internal field names while keeping public paths and relations stable.

You can use `exported = false` to avoid publishing an association resource:

~~~java
@ManyToMany
@RestResource(exported = false)
private Set<Role> internalRoles = new LinkedHashSet<>();
~~~

Hiding an association resource removes public access through Spring Data REST's export mechanism. If the application has projections or other serializers exposing association data, inspect those output paths separately.

## 13. Association Resources and JPA Relationship Ownership

Spring Data REST handles HTTP requests, but how relationships are persisted is still governed by JPA mappings.

For a `@ManyToOne` relationship, the side holding the foreign key is typically the owning side. In the example, `Employee.manager` owns the `manager_id` column.

For `@ManyToMany`, the side declaring `@JoinTable` is the owning side; the side with `mappedBy` is the inverse side. When modifying relationships in Java code, you must update the owning side for changes to be written to the database.

When maintaining bidirectional relationships, provide a domain helper to synchronize both sides:

~~~java
public void assignManager(Employee newManager) {
    this.manager = newManager;
}
~~~

This example only updates the owning side of the manager relationship. If the domain model also has a `subordinates` collection on the manager side, the helper should update that collection as well according to the application's domain rules.

For many-to-many relationships, do not carelessly enable cascade remove. A role can be shared across many employees; unlinking it from one employee does not mean deleting the shared role from the system.

Distinguish three operations:

1. Removing the relationship between two entities.
2. Deleting the target entity from its repository.
3. Deleting the parent entity from its repository.

An association resource performs the first operation.

## 14. Repository Exposure and API Boundaries

Association resources are just one part of the API surface exported by Spring Data REST. Explicitly decide which repositories and associations are published.

You can hide an entire repository:

~~~java
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.jpa.repository.JpaRepository;

@RepositoryRestResource(exported = false)
public interface InternalAuditRepository
        extends JpaRepository<AuditRecord, Long> {
}
~~~

Or hide only an association property:

~~~java
import java.util.List;

import jakarta.persistence.OneToMany;
import org.springframework.data.rest.core.annotation.RestResource;

@OneToMany(mappedBy = "employee")
@RestResource(exported = false)
private List<AuditRecord> auditRecords;
~~~

Never treat the absence of a link as the sole security mechanism. Clients can send requests directly to a URI if they know or guess it. Configure Spring Security for association resource paths and check action permissions on the server.

For example, a policy may require HR management privileges to PUT a manager or POST roles. Read permissions on an association may also differ from update permissions. Never assume that permission to GET an item automatically grants permission to modify all of its associations.

## 15. Validation and Events When Modifying Associations

A syntactically valid URI is not necessarily a business-valid relationship. For example:

- An employee must not be their own manager.
- A manager from a different organizational unit must not be assigned.
- Inactive roles must not be added.
- Terminated employees must not receive new roles.
- Cycles must not be created in the management hierarchy.

These rules must be checked on the server. Spring Data REST provides repository events and validation integration so applications can react before or after entities and associations are saved. You can use listeners or validators appropriate for your version to check invariants before changes are committed.

Do not rely solely on the client UI or whether an association link is published. Manual PUT/POST requests can still be sent.

If linking rules are complex, have side effects, or need structured business errors, a custom controller/application service may fit better than the default association resource. In that case, keep the logic in the domain/service layer and let the controller only coordinate the request.

## 16. Testing Association Resources with MockMvc

Integration tests should verify association links on the item resource first, and then test requests manipulating the association.

Example verifying that an item resource publishes links:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/employees/{id}", 1L)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.manager.href").exists())
    .andExpect(jsonPath("$._links.roles.href").exists());
~~~

Testing GET on an association:

~~~java
mockMvc.perform(get("/api/employees/{id}/manager", 1L)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());
~~~

Testing PUT on an association with a URI list:

~~~java
mockMvc.perform(put("/api/employees/{id}/manager", 1L)
        .contentType("text/uri-list")
        .content("http://localhost/api/employees/7"))
    .andExpect(status().is2xxSuccessful());
~~~

Testing POST on a collection association:

~~~java
mockMvc.perform(post("/api/employees/{id}/roles", 1L)
        .contentType("text/uri-list")
        .content("http://localhost/api/roles/3"))
    .andExpect(status().is2xxSuccessful());
~~~

These tests assume the application has matching employee and role fixtures, the base path is `/api`, the repositories and associations are exported, and security configuration permits the requests. If the application requires CSRF, tests must include the appropriate token.

After a PUT or POST operation, issue another GET to the association resource to confirm the relationship changed properly. Checking only a 2xx status is not enough to prove the JPA mapping updated the owning side correctly.

## 17. Error Cases to Test

Beyond the happy path, verify these scenarios:

| Scenario | Result to Verify |
|---|---|
| Sending multiple URIs to a to-one association | `400 Bad Request` |
| POST to a to-one association | Method not supported |
| DELETE on a non-optional association | `405 Method Not Allowed` |
| Sending a JSON body instead of `text/uri-list` | Request does not match association media type |
| Non-existent target URI | Request rejected by resource resolution |
| Target repository not exported or unresolvable | Verify export behavior and URI mapping |
| User lacks permission to modify the association | Rejected by security policy |
| Association hidden via `exported = false` | Link/resource not published by the exporter |

Exact status codes for error cases may depend on configuration, version, and how the application handles exceptions. Check actual responses in integration tests rather than relying on client assumptions.

## 18. When Default Association Resources Are Not Enough

Association resources work well when the operation is primarily binding or unbinding references between existing resources. They are especially useful for simple CRUD APIs where clients need to link entities by URI.

However, some use cases require dedicated business workflows:

- Assigning a manager must validate organizational hierarchy and permissions.
- Adding a member to a group must check quotas.
- Linking a product to an order must recalculate pricing or check inventory.
- Transferring a relationship must write audit logs or emit domain events.
- One operation must update multiple aggregates within the same transaction.

In such cases, do not force all business logic into automatic association resources. Create an application service and an explicit command endpoint, such as `POST /employees/1/manager-assignment`, and let the service enforce invariants and run the transaction.

Association resources can still be kept for simple linking operations if the contract permits. Choose based on business semantics, not merely because the framework can auto-export an endpoint.

## 19. Workflow for Designing Association Resources

When designing an association resource in Spring Data REST, follow this order:

1. Determine whether the association is to-one or collection-valued.
2. Declare JPA mappings with the proper owning side and inverse side.
3. Export repositories for the parent resource and target resources that need to be accessed.
4. Read the item resource to discover association links.
5. Use `@RestResource` to stabilize paths and relations if needed.
6. Use GET to read association state.
7. Use PUT with `text/uri-list` to bind URIs to the association.
8. Use POST with `text/uri-list` to add elements to a collection association.
9. Use DELETE to remove the association when the mapping permits.
10. Enforce validation, access permissions, and business invariants on the server.
11. Test links, media types, methods, and post-operation relationship state.
12. Use custom controllers/application services when linking involves complex business workflows.

Association resources are a key part of how Spring Data REST turns a domain model into a discoverable API. They give clients a dedicated URI to read and manage relationships while keeping parent and target entity URIs independent. By understanding GET, PUT, POST, and DELETE semantics, using `text/uri-list` properly, controlling JPA mappings, and protecting invariants, an application can publish a consistent association API without turning relationship linking into full-entity updates.

## References

- [Spring Data REST Reference – Repository resources, Association Resource](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST Reference – Customizing exposure](https://docs.spring.io/spring-data/rest/reference/customizing-sdr.html)
- [Spring Data REST API – Repository event types](https://docs.spring.io/spring-data/rest/docs/current/api/allclasses-index.html)
- [Spring Data JPA Reference – Defining repository interfaces](https://docs.spring.io/spring-data/jpa/reference/repositories/definition.html)
- [Spring Data REST Reference – Events](https://docs.spring.io/spring-data/rest/docs/current/reference/html/#events)
