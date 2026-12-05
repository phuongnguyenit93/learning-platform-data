# Building links from controllers

In a REST API using hypermedia, the server should advertise links so clients can discover resources and next interaction steps. With Spring HATEOAS and Spring MVC, `WebMvcLinkBuilder` helps generate URIs based on controller and handler method mappings. As a result, representation-building code does not need to manually concatenate URL strings based on endpoint structure.

The two most commonly used APIs are `linkTo(...)` and `methodOn(...)`. `linkTo(...)` starts building a link from a controller or a handler invocation; `methodOn(...)` creates a proxy describing a handler call so Spring HATEOAS can resolve the mapping and path values. After creating a link builder, the application attaches a relation using `withSelfRel()` or `withRel(...)`, then adds the link to a `RepresentationModel`, `EntityModel`, or `CollectionModel`.

## 1. Why build links from controllers?

Suppose an API has an employee detail endpoint:

```java
@RestController
@RequestMapping("/employees")
class EmployeeController {

    @GetMapping("/{id}")
    EmployeeRepresentation one(@PathVariable Long id) {
        // Fetch employee by id
    }
}
```

If URIs were constructed with strings, the response-building code might write:

```java
String href = "/employees/" + employee.getId();
```

This tightly couples code to the current path. When a class-level mapping, path variable, or context path changes, some string concatenation sites can easily be missed. Moreover, manual string concatenation does not properly handle encoding URI components.

Spring HATEOAS allows referencing the controller mapping directly:

```java
linkTo(methodOn(EmployeeController.class)
        .one(employee.getId()))
        .withSelfRel();
```

URIs are built from the application's mappings. When a mapping changes, the link is generated from the new mapping, reducing dependence on URL structures duplicated across the codebase.

## 2. WebMvcLinkBuilder, linkTo, and methodOn

With Spring MVC, the commonly used class is `WebMvcLinkBuilder` in the `org.springframework.hateoas.server.mvc` package:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

Two basic ways to create links:

| Call | Meaning | When to use |
| --- | --- | --- |
| `linkTo(EmployeeController.class)` | Starts from the controller's mapping | Creating a link to the controller root or appending path segments |
| `linkTo(methodOn(EmployeeController.class).one(id))` | Starts from a specific handler's mapping | Creating a link to an endpoint with path variables or a specific mapping |

`methodOn(...)` does not execute the controller method body. It creates a proxy to record the referenced method and arguments, from which Spring HATEOAS reads mapping annotations and constructs the corresponding URI. Therefore, do not place business logic, data queries, or side effects inside expressions used to build links.

For example, when calling:

```java
linkTo(methodOn(EmployeeController.class).one(42L)).withSelfRel();
```

Spring HATEOAS uses `@RequestMapping("/employees")`, `@GetMapping("/{id}")`, and the `@PathVariable` value `42` to build a link to the employee resource with ID `42`.

## 3. Creating links with methodOn

This is usually the preferred approach because it ties the link to a specific handler method:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(EmployeeController.class)
        .one(employee.getId()))
        .withSelfRel();
```

What happens step by step:

1. `methodOn(EmployeeController.class)` creates a proxy for the controller.
2. `.one(employee.getId())` describes the target handler and passes the path variable value.
3. `linkTo(...)` reads the handler's mapping to create a link builder.
4. `withSelfRel()` attaches the standard `self` relation to the link.

If the controller has this mapping:

```java
@RestController
@RequestMapping("/employees")
class EmployeeController {

    @GetMapping("/{id}")
    EntityModel<EmployeeRepresentation> one(@PathVariable("id") Long id) {
        // ...
    }
}
```

Then calling `one(42L)` produces a link with path `/employees/42` (plus any configured context path). Host and scheme are determined by the request context or the link-building mechanism in use.

## 4. Creating links from class-level mappings and slash

When you only need the controller's root mapping, you can use `linkTo(Controller.class)`:

```java
Link employees = linkTo(EmployeeController.class)
        .withRel("employees");
```

If you need to append a segment to the root mapping, use `slash(...)`:

```java
Link self = linkTo(EmployeeController.class)
        .slash(employee.getId())
        .withSelfRel();
```

For a controller with `@RequestMapping("/employees")`, the link above builds a detail path from the class mapping and the ID. `slash(...)` is useful for simple URIs with a straightforward structure. When an endpoint already has a dedicated handler method, `methodOn(...)` usually expresses intent better because Spring HATEOAS can derive the path mapping and parameters directly from that handler.

Avoid chaining `slash(...)` arbitrarily multiple times to mimic a complex endpoint when a corresponding handler method already exists. Referencing the handler mapping keeps links aligned when the endpoint changes.

## 5. Attaching relations to links

After creating a link builder, specify a relation (*link relation*) so clients understand what the link represents:

```java
Link self = linkTo(methodOn(EmployeeController.class)
        .one(employee.getId())).withSelfRel();

Link department = linkTo(methodOn(DepartmentController.class)
        .one(employee.getDepartmentId())).withRel("department");

Link collection = linkTo(methodOn(EmployeeController.class)
        .all()).withRel("employees");
```

| Method | Result |
| --- | --- |
| `withSelfRel()` | Attaches the `self` relation |
| `withRel("department")` | Attaches the custom relation `department` |
| `withRel(IanaLinkRelations.NEXT)` | Attaches the standard relation `next` |

For standard relations, you can use constants from `IanaLinkRelations` instead of typing raw strings:

```java
import org.springframework.hateoas.IanaLinkRelations;

Link next = linkTo(methodOn(EmployeeController.class)
        .all()).withRel(IanaLinkRelations.NEXT);
```

Relations are part of the API contract. Use stable, consistent names; clients should rely on relations to understand link semantics rather than parsing URI strings.

## 6. Integrating link builders into RepresentationModelAssembler

In real-world applications, link-building logic is typically placed in an assembler so controllers do not duplicate data conversion and link creation across multiple endpoints.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class EmployeeModelAssembler implements
        RepresentationModelAssembler<Employee, EntityModel<EmployeeRepresentation>> {

    @Override
    public EntityModel<EmployeeRepresentation> toModel(Employee employee) {
        return EntityModel.of(
                EmployeeRepresentation.from(employee),
                linkTo(methodOn(EmployeeController.class)
                        .one(employee.getId())).withSelfRel(),
                linkTo(methodOn(DepartmentController.class)
                        .one(employee.getDepartmentId())).withRel("department"));
    }
}
```

The assembler receives an `Employee` object, converts public fields into `EmployeeRepresentation`, and attaches `self` and `department` links. `Employee`, `EmployeeRepresentation`, `EmployeeController`, and `DepartmentController` are illustrative application types; referenced handlers must have matching mappings.

Controller using the assembler:

```java
@RestController
@RequestMapping("/employees")
class EmployeeController {

    private final EmployeeService employeeService;
    private final EmployeeModelAssembler assembler;

    EmployeeController(EmployeeService employeeService,
                       EmployeeModelAssembler assembler) {
        this.employeeService = employeeService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<EmployeeRepresentation> one(@PathVariable Long id) {
        return assembler.toModel(employeeService.getRequired(id));
    }
}
```

The controller only queries the service and returns the representation produced by the assembler. URI construction still relies on the controller's mappings, so the assembler can reference `EmployeeController.class` without concatenating paths manually.

## 7. Creating links for collections

A list endpoint typically returns a `CollectionModel` with a `self` link at the collection level and a `self` link on each element:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

@GetMapping
CollectionModel<EntityModel<EmployeeRepresentation>> all() {
    List<EntityModel<EmployeeRepresentation>> employees =
            employeeService.findAll().stream()
                    .map(assembler::toModel)
                    .toList();

    return CollectionModel.of(employees,
            linkTo(methodOn(EmployeeController.class).all()).withSelfRel());
}
```

The root `self` link points to the `/employees` collection; each `EntityModel` has a `self` link to `/employees/{id}`. These are two distinct resource levels and therefore require two separate links.

For paginated collections, you can use `PagedResourcesAssembler` to build a `PagedModel` and navigation links. The link builder references the collection handler; preserving filters, sort order, and pagination parameters should be verified against how the endpoint handles requests.

## 8. Path variables and request parameters

When a handler has `@PathVariable`, pass the corresponding values into `methodOn(...)` so Spring HATEOAS constructs the concrete URI:

```java
@GetMapping("/{employeeId}/projects/{projectId}")
ProjectRepresentation project(
        @PathVariable Long employeeId,
        @PathVariable Long projectId) {
    // ...
}
```

Creating the link:

```java
Link projectLink = linkTo(methodOn(EmployeeController.class)
        .project(employee.getId(), project.getId()))
        .withRel("project");
```

For query parameters such as `@RequestParam`, make sure the necessary values are retained in the link. You can reference a handler with matching parameters using `methodOn(...)`; for complex queries or separately constructed URIs, you can use `UriComponentsBuilder` to add query parameters and encode values properly. Do not assume every Java parameter automatically becomes a query parameter; mapping annotations determine how Spring MVC interprets them.

Search handler example:

```java
@GetMapping("/search")
CollectionModel<EntityModel<EmployeeRepresentation>> search(
        @RequestParam String department,
        @RequestParam(required = false) String status) {
    // ...
}
```

A link to search results can reference the handler with query values:

```java
Link searchLink = linkTo(methodOn(EmployeeController.class)
        .search("engineering", "ACTIVE"))
        .withRel("search");
```

When testing, verify that the actual link contains the expected parameters and does not drop filters or sorting.

## 9. Absolute links and request context

Inside a Spring MVC request, `WebMvcLinkBuilder` can use current request information to construct URIs with the appropriate scheme, host, port, and context path. This ensures links reflect the address clients use to call the API.

When an application runs behind a reverse proxy or API gateway, the external address may differ from the internal address. For example, a client calls `https://api.example.test/platform/employees`, while the proxy forwards to the application at `http://employee-service:8080/employees`. If the server does not properly recognize forwarded headers, generated links may include the internal host, HTTP scheme, or miss the `/platform` prefix.

Configure forwarded headers according to your infrastructure and only trust them when requests come from a managed proxy. Do not take hosts from arbitrary client-supplied headers to build public URIs. For background tasks without a request context, use a public base URI from application configuration and construct links appropriately.

## 10. Link builders do not fully describe HTTP actions by themselves

`linkTo(...)` and `methodOn(...)` focus on generating URIs from controller mappings. `withRel(...)` attaches meaning to the link. From a basic `Link` alone, a client does not necessarily know the HTTP method, request body schema, or required input fields for an action.

For instance, an `approve` relation may point to an approval endpoint, but clients need an additional contract to know the endpoint expects `POST`, which fields are required, and what preconditions apply. If you want to describe richer interaction capabilities, Spring HATEOAS provides affordances paired with media types that support such metadata. Do not assume every basic HAL link is fully self-descriptive for requests.

Moreover, a link only advertises navigation or action availability at the time the representation is generated. The server must still enforce authentication, authorization, and business rules when a request arrives at the link.

## 11. Testing links generated from controllers

Integration tests with `MockMvc` verify that URIs are generated accurately from mappings and serialized into HAL:

```java
mockMvc.perform(get("/employees/{id}", 42L)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith("/employees/42")))
    .andExpect(jsonPath("$._links.department.href").exists());
```

For a collection endpoint:

```java
mockMvc.perform(get("/employees")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith("/employees")))
    .andExpect(jsonPath("$._embedded.employees[0]._links.self.href")
            .exists());
```

These are illustrative examples; real tests require appropriate services, test data, and HAL converters. The `_embedded.employees` key depends on the relation configured for the model type, such as via `@Relation`. If a test has a specific host or context path, assert the full URI; otherwise, check the path and query to avoid environment coupling.

Scenarios worth testing:

- Both class-level and method-level mappings are included in the URI.
- Path variables are substituted with the correct values.
- Required query parameters are preserved and properly encoded.
- `self` and relation links point to the intended handlers.
- Collections include both a collection-level link and individual element links.
- URIs accurately reflect the host, scheme, and context path when running behind a proxy.
- Relations remain stable as part of the published API contract.

## 12. Common Mistakes

**Manual URI string concatenation:** mapping changes easily break links or omit the context path. Prefer `linkTo(methodOn(...))` when a corresponding handler exists.

**Calling the wrong handler with methodOn:** passing wrong arguments or referencing the wrong method can produce URIs that do not match the intended endpoint. Cross-check calls against actual mappings.

**Assuming methodOn executes the controller:** `methodOn` creates a proxy describing the call to build links. Do not use it to execute business logic or queries.

**Confusing relations with paths:** a relation describes the link's meaning; the URI is the target address. Clients should rely on relations rather than parsing paths.

**Omitting query parameters:** search or pagination links may lose filters and return a different result set. Inspect the actual serialized URI.

**Trusting forwarded headers from any source:** spoofed hosts could appear in absolute links. Only trust headers forwarded by managed proxies.

**Treating links as an authorization mechanism:** clients can save or craft URIs directly. Endpoints must still enforce permissions and business state checks.

## 13. Checklist for building links from controllers

- Use `WebMvcLinkBuilder` from the `org.springframework.hateoas.server.mvc` package.
- Prefer `linkTo(methodOn(Controller.class).handler(...))` when referencing a specific endpoint.
- Use `linkTo(Controller.class)` and `slash(...)` when starting from a class-level mapping.
- Pass accurate path variable values and preserve necessary query parameters.
- Attach explicit relations using `withSelfRel()` or `withRel(...)`.
- Centralize representation-building logic in an assembler when reused.
- Never put business logic or side effects inside `methodOn(...)` expressions.
- Configure request context and forwarded headers properly for reverse proxies.
- Test `href`, relation, path, query, and context path in responses.
- Keep authentication, authorization, and state validation in endpoints/services.

Spring HATEOAS enables resource links to be generated from actual controller mappings. By consistently using `linkTo(...)`, `methodOn(...)`, and stable relations, an application can publish reliable hypermedia links, reduce manual URI concatenation, and help clients navigate via the API contract rather than hardcoded URL structures.
