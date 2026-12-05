# Describing Filters in Affordances

In REST APIs, clients often need to filter a collection by criteria such as name, status, department, or date range. An endpoint can accept those criteria as query parameters, for example `GET /employees/search?name=Frodo&role=developer`. With Spring HATEOAS, the server can describe this search operation as an **affordance** attached to a collection resource link.

An affordance tells clients which HTTP operations a link supports, what the target of each operation is, what input/output data types apply, and which query parameters are available. Spring HATEOAS represents query metadata with `QueryParameter`; each parameter has a name, an optional value, and a required flag. Metadata can be derived from a controller method or declared manually through the `Affordances` API.

In the `SPRING_HATEOAS` module, describing filters in affordances helps clients discover a collection's search capabilities without guessing query parameter names or building URLs manually. This lesson focuses on `QueryParameter`, attaching search affordances to links, distinguishing query filters from payload bodies, and considerations when combining filtering with sorting, pagination, and content negotiation.

After this lesson, you will be able to:

- Explain affordances and the role of filter metadata.
- Distinguish query parameters from POST/PATCH input payloads.
- Use `QueryParameter.required`, `optional`, `of`, and `withValue`.
- Build affordances from Spring MVC controller methods.
- Build affordances manually using `Affordances` and `ConfigurableAffordance`.
- Understand the difference between `addParameters` and `withParameters`.
- Combine filters with sorting, pagination, and multi-valued query parameters.
- Test filter behavior and hypermedia metadata.

## Filters and Affordances in REST

A filter is a criterion used to restrict a collection's result set. For example, an employees collection might support:

| Query parameter | Meaning | Example |
| --- | --- | --- |
| name | Search by full or partial name | name=Frodo |
| role | Filter by role | role=developer |
| department | Filter by department | department=engineering |
| status | Filter by status | status=ACTIVE |
| createdAfter | Filter from a point in time | createdAfter=2026-01-01 |

Clients can call a known URL directly, but that forces them to know parameter names and endpoint structure in advance. Hypermedia lets the server advertise search capabilities via links and affordances:

~~~text
GET /employees
  |
  +-- self
  |
  +-- search affordance
        method: GET
        target: /employees/search
        query parameters:
          name (optional)
          role (optional)
~~~

Clients follow the `search` relation, inspect the affordance metadata, and then send a request with the appropriate query parameters. If the server changes the target URI while keeping the relation and semantics, clients can continue discovering the operation from the new response.

### Affordances Describe Operations, Not Execute Them

An affordance is metadata attached to a link. It describes an operation the client can perform, such as:

- HTTP method such as GET, POST, PUT, PATCH, or DELETE.
- Target URI of the operation.
- Input payload and media type if the operation sends a body.
- Output model that the operation can return.
- Query parameters accepted by the operation.
- Affordance name so clients can identify the operation.

Affordances do not run queries themselves and do not replace controllers. When a client sends a request, the server still executes the endpoint, checks permissions, validates data, and applies business rules.

## What Is QueryParameter?

`org.springframework.hateoas.QueryParameter` is a value object describing a request query parameter. A query parameter holds three main pieces of information:

| Information | API | Meaning |
| --- | --- | --- |
| Parameter name | getName() | Key appearing in the query string |
| Value | getValue() | Current value if provided; may be null |
| Required | isRequired() | Whether the client must supply the parameter |

Spring HATEOAS provides factory methods:

- `QueryParameter.required("page")` creates a required parameter.
- `QueryParameter.optional("status")` creates an optional parameter.
- `QueryParameter.of(methodParameter)` creates metadata from a Spring `MethodParameter`.
- `withValue("ACTIVE")` returns a copy with an assigned value.

Example:

~~~java
import org.springframework.hateoas.QueryParameter;

QueryParameter name = QueryParameter.optional("name");
QueryParameter page = QueryParameter.required("page");
QueryParameter activeStatus =
    QueryParameter.optional("status").withValue("ACTIVE");
~~~

For collection filtering, most criteria are optional. If the client omits `status`, the server can return all statuses; if it sends `status=ACTIVE`, the server limits results to that status. Parameters such as `tenant` or `accountId` may be required in certain contracts, though sensitive identity or authorization scope should normally come from the security context rather than being supplied by clients.

### Required and Optional

These two states describe the query contract:

~~~java
QueryParameter.required("fromDate");
QueryParameter.optional("toDate");
~~~

For example, a report may require `fromDate` while allowing `toDate` to be omitted to mean up to the present. Clients can use this metadata to know which fields must be filled in before sending a request.

Do not mark every filter as required. If an optional parameter is marked required, clients may refuse to submit a request even though the endpoint handles requests without that filter.

### Assigning a Value to a Query Parameter

`withValue` returns a new `QueryParameter` with an updated value:

~~~java
QueryParameter currentStatus =
    QueryParameter.optional("status").withValue("ACTIVE");
~~~

This value can be useful when describing a contextual query or a default parameter. It is not a server-side filter state mechanism. The server still reads actual values from the incoming request when the client calls the endpoint.

## Distinguishing Query Filters from Input Payloads

An affordance can describe query parameters and input payloads. These two kinds of data have different locations and semantics:

| Characteristic | Query parameter | Input payload |
| --- | --- | --- |
| Location | URI query string | HTTP request body |
| Example | ?status=ACTIVE&page=0 | JSON containing fields to create/update |
| Spring HATEOAS API | QueryParameter | withInput(...) or withInputAndOutput(...) |
| Commonly used with | GET search/filter, pagination | POST, PUT, PATCH |

Filter example:

~~~http
GET /employees/search?name=Frodo&role=developer
Accept: application/hal+json
~~~

The request has no body. `name` and `role` are query parameters.

Employee creation example:

~~~http
POST /employees
Content-Type: application/json

{
  "name": "Frodo",
  "role": "developer"
}
~~~

Here, `name` and `role` belong to the JSON payload. Do not describe them with `QueryParameter` simply because they share names with filters.

This distinction is especially important when using HAL-FORMS. Elements inside template `properties` describe fields belonging to the payload body; `QueryParameter` is metadata for query method parameters. Do not assume every query parameter automatically becomes a property inside a HAL-FORMS form body.

## Building Affordances from Controller Methods

The natural approach in Spring MVC is to define a search endpoint with `@RequestParam` parameters, and then attach an affordance pointing to that method onto a collection link.

Controller example:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/employees")
class EmployeeController {

    private final EmployeeService employeeService;
    private final EmployeeModelAssembler assembler;

    EmployeeController(
            EmployeeService employeeService,
            EmployeeModelAssembler assembler) {
        this.employeeService = employeeService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EmployeeModel> all() {
        var employees = assembler.toCollectionModel(employeeService.findAll());

        Link search = linkTo(methodOn(EmployeeController.class)
                .search(null, null))
            .withRel("search")
            .andAffordance(afford(methodOn(EmployeeController.class)
                .search(null, null)));

        return employees.add(
            linkTo(methodOn(EmployeeController.class).all()).withSelfRel(),
            search);
    }

    @GetMapping("/search")
    CollectionModel<EmployeeModel> search(
            @RequestParam(name = "name", required = false) String name,
            @RequestParam(name = "role", required = false) String role) {

        var result = employeeService.search(name, role);
        return assembler.toCollectionModel(result);
    }
}
~~~

This example assumes `EmployeeService.search(name, role)` applies the corresponding filters and the assembler converts results into `EmployeeModel`. Dependencies are injected via the constructor.

The key part is:

~~~java
andAffordance(afford(methodOn(EmployeeController.class)
    .search(null, null)))
~~~

Spring HATEOAS inspects the referenced controller method to collect mapping information, HTTP method, input/output types, and query method parameters. `@RequestParam` parameters help determine filter names and whether they are required. Passing `null` in the proxy call builds a descriptive method invocation; it does not execute the `search` method and does not run any data query.

The `search` link tells clients where to discover the search operation. The affordance attached to the link describes that the operation uses GET and accepts the declared filters.

### Naming Query Parameters Explicitly

Declare `@RequestParam` names explicitly:

~~~java
@RequestParam(name = "createdAfter", required = false)
LocalDate createdAfter
~~~

This decouples the API contract from Java variable names or compiler settings that retain parameter names. When internal variable names change, public query parameter names remain stable.

### Using Appropriate Data Types

Filters can accept various data types:

~~~java
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;

@GetMapping("/search")
CollectionModel<EmployeeModel> search(
        @RequestParam(name = "status", required = false) EmployeeStatus status,
        @RequestParam(name = "departmentId", required = false) Long departmentId,
        @RequestParam(name = "createdAfter", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdAfter) {
    // Validate and apply filters.
}
~~~

Spring MVC converts query strings into the corresponding Java types when suitable converters exist. The affordance describes the name and properties of the query parameter; it does not replace server-side conversion or validation rules.

## Building Affordances Manually with the Affordances API

In some cases, an affordance does not originate directly from a controller method, or metadata must be declared explicitly. Spring HATEOAS provides the `Affordances` API:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

Link collection = Link.of("/employees").withSelfRel();

Link search = Affordances.of(collection)
    .afford(HttpMethod.GET)
    .withOutput(Employee.class)
    .addParameters(
        QueryParameter.optional("name"),
        QueryParameter.optional("role"),
        QueryParameter.optional("department"))
    .withName("search")
    .toLink();
~~~

This example builds a GET affordance with output model `Employee` and three optional query parameters. The affordance name `search` helps clients distinguish this operation from other affordances attached to the same link.

Main steps:

1. `Affordances.of(collection)` starts building an affordance from an existing link.
2. `afford(HttpMethod.GET)` declares the HTTP method.
3. `withOutput(Employee.class)` describes the returned data type.
4. `addParameters(...)` adds query parameter metadata.
5. `withName("search")` names the affordance.
6. `toLink()` returns the link with the newly created affordance.

If the affordance needs to describe a request body, use `withInput(...)` or `withInputAndOutput(...)`. For GET collection filtering operations, usually only the output model and query parameters are needed.

### addParameters and withParameters

These two methods have different semantics:

| Method | Behavior |
| --- | --- |
| addParameters(...) | Appends parameters to the existing list |
| withParameters(...) | Replaces the entire existing parameter list |

Example:

~~~java
var searchLink = Affordances.of(collection)
    .afford(HttpMethod.GET)
    .withOutput(Employee.class)
    .addParameters(QueryParameter.optional("name"))
    .addParameters(QueryParameter.optional("role"))
    .withName("search")
    .toLink();
~~~

After two `addParameters` calls, the affordance has both `name` and `role`.

If you call:

~~~java
var affordance = Affordances.of(collection)
    .afford(HttpMethod.GET)
    .withOutput(Employee.class)
    .addParameters(QueryParameter.optional("name"))
    .withParameters(QueryParameter.optional("role"))
    .toLink();
~~~

The final list only contains `role`, because `withParameters` replaces the previous list.

### Using QueryParameter.of(MethodParameter)

When you already have Spring method metadata, you can create a `QueryParameter` from a `MethodParameter`:

~~~java
import java.lang.reflect.Method;

import org.springframework.core.MethodParameter;
import org.springframework.hateoas.QueryParameter;

Method searchMethod = EmployeeController.class.getDeclaredMethod(
    "search", String.class, String.class);

MethodParameter nameParameter = new MethodParameter(searchMethod, 0);
QueryParameter nameFilter = QueryParameter.of(nameParameter);
~~~

`QueryParameter.of(...)` builds metadata from a method parameter. This is useful when building affordances via reflection or reusing metadata declared on a controller method. In typical cases, building an affordance from `methodOn(...)` is simpler because Spring HATEOAS already inspects the method mapping.

## QueryParameter and URI Templates

Query parameters can appear in URI templates:

~~~java
Link searchTemplate =
    Link.of("/employees/search{?name,role,department}")
        .withRel("search");
~~~

Clients can expand the template with values:

~~~java
import java.util.Map;

Link filtered = searchTemplate.expand(Map.of(
    "name", "Frodo",
    "role", "developer"));
~~~

URI templates and `QueryParameter` complement each other, but they are not the same thing:

- A URI template specifies which variables can be substituted to build a URI.
- `QueryParameter` describes an affordance's query parameter, including its name, value, and required status.
- An affordance also describes the method, target, input/output, and other metadata.

A URI template containing only variable names does not necessarily express all required or optional rules. Conversely, query parameter metadata alone does not ensure clients can expand a URI if the link lacks the right target or template. Keep URI template variable names synchronized with `QueryParameter` names.

## Multi-Valued Filters

A filter may accept multiple values, for example:

~~~http
GET /employees/search?role=developer&role=designer
~~~

Spring MVC can bind repeated query parameters into a collection:

~~~java
@GetMapping("/search")
CollectionModel<EmployeeModel> search(
        @RequestParam(name = "role", required = false) List<String> roles) {
    // Filter by any of the supplied roles.
}
~~~

Another representation is a comma-separated list:

~~~http
GET /employees/search?role=developer,designer
~~~

Spring HATEOAS lets you control how collection-valued request parameters are rendered via `@NonComposite`. By default, URI builders use composite form, repeating the parameter name for each value. With `@NonComposite`, values are joined with commas:

~~~java
import org.springframework.hateoas.NonComposite;

@GetMapping("/search")
CollectionModel<EmployeeModel> search(
        @NonComposite
        @RequestParam(name = "role", required = false)
        Collection<String> roles) {
    // ...
}
~~~

`@NonComposite` affects how URIs are generated when building links from a method invocation. Standardize on one list encoding style and test both link generation and request binding. Do not force clients to guess whether the server accepts commas, repeated parameters, or both.

## Combining Filters with Sorting and Pagination

A collection endpoint often supports multiple query parameter groups:

| Group | Example | Purpose |
| --- | --- | --- |
| Filter | status=ACTIVE, department=engineering | Select the result set |
| Sorting | sort=lastName,asc | Order the result set |
| Pagination | page=0&size=20 | Split results into pages |

Request example:

~~~http
GET /employees/search?status=ACTIVE&department=engineering&sort=lastName,asc&page=0&size=20
~~~

When building an affordance manually, you can describe all query parameters:

~~~java
Link search = Affordances.of(Link.of("/employees/search").withRel("search"))
    .afford(HttpMethod.GET)
    .withOutput(Employee.class)
    .addParameters(
        QueryParameter.optional("status"),
        QueryParameter.optional("department"),
        QueryParameter.optional("sort"),
        QueryParameter.optional("page"),
        QueryParameter.optional("size"))
    .withName("search")
    .toLink();
~~~

In real APIs, `page` and `size` typically have defaults. If they are not required, describe them as optional and document the defaults clearly in your API documentation, profile, or appropriate metadata. `QueryParameter` does not automatically express rules such as maximum page size, allowed sort fields, or default ordering.

### Preserving Filters During Page Navigation

When a client moves from the first page to the next page, active filters and sorting must be preserved:

~~~text
First page:
/employees/search?status=ACTIVE&sort=lastName,asc&page=0&size=20

Next page:
/employees/search?status=ACTIVE&sort=lastName,asc&page=1&size=20
~~~

If the server returns a `next` link, clients should follow that link rather than assembling the URL themselves. The server is responsible for generating the next page link with the current filter and sort state. This prevents losing filter criteria while clients navigate.

## Media Types Determine How Affordances Are Represented

`Affordances` and `QueryParameter` are generic Spring HATEOAS metadata abstractions. Specific media types can render that metadata into their own representation structures.

### HAL and HAL-FORMS

HAL JSON focuses on links and embedded resources. HAL itself does not define a standard structure for fully describing affordance methods and inputs.

HAL-FORMS extends HAL with `_templates` to describe operations and request payload fields. In HAL-FORMS:

- A template has `method`, `target`, `contentType`, `title`, and `properties`.
- `properties` describes fields belonging to the payload body.
- Query method parameters are separate metadata in the generic affordance model.

Therefore, do not equate query filters with body properties. For a GET search, filters live in the query string. For a POST search accepting JSON, criteria can live in the input payload and be described with an input model.

Clients should read representations according to the media type advertised by the server. When you need to confirm how query metadata is serialized for a specific media type, inspect the actual response and that media type's specification; do not assume every `QueryParameter` will appear under `_templates.properties`.

### Content Negotiation

Clients can request HAL-FORMS:

~~~http
GET /employees
Accept: application/prs.hal-forms+json
~~~

If the application enables HAL-FORMS and the link has a matching affordance, the response may contain `_templates`. If the client requests `application/hal+json`, the HAL response focuses on links; clients should not expect HAL-FORMS form metadata.

## Designing Safe and Evolvable Filters

Query parameters are client-controlled input. Publishing filters in an affordance does not mean the server can trust values sent by clients.

Keep in mind:

- **Whitelist filters:** only support documented business fields.
- **Whitelist sort fields:** never pass column names from the query string straight into SQL or JPQL.
- **Validate types and value ranges:** dates, enums, counts, and bounds must be validated.
- **Limit collections:** enforce a maximum page size and cap the number of values in multi-valued filters.
- **Protect data:** do not expose filters on internal attributes or sensitive data.
- **Authorization:** users may only filter within datasets they are permitted to view.
- **Keep semantics stable:** renaming query parameters can break integrated clients.

If a filter is retired, plan compatibility or versioning appropriately. Never silently change the meaning of `status=ACTIVE` or `createdAfter` while keeping the same parameter name.

### Do Not Turn Affordances into Access Control Guarantees

An affordance describes an operation the server can offer in the current representation. Permission to execute the request must still be checked at the endpoint. Links or affordances may be omitted based on state and user, but hiding metadata does not replace authorization.

For example, a user may only view employees in their own department. Even if the client sends `department=finance`, the server must still enforce the current user's access scope. Never let query parameters expand data visibility.

## Testing Filters and Affordances

Test two layers separately:

1. **Endpoint behavior:** query parameters actually filter results accurately.
2. **Hypermedia contract:** responses expose the expected relations and affordances for the negotiated media type.

### Testing QueryParameter

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.QueryParameter;

class QueryParameterTest {

    @Test
    void describesOptionalAndRequiredFilters() {
        QueryParameter status = QueryParameter.optional("status");
        QueryParameter fromDate = QueryParameter.required("fromDate");

        assertThat(status.getName()).isEqualTo("status");
        assertThat(status.isRequired()).isFalse();
        assertThat(fromDate.getName()).isEqualTo("fromDate");
        assertThat(fromDate.isRequired()).isTrue();
    }

    @Test
    void canAttachAValueToAQueryParameter() {
        QueryParameter status =
            QueryParameter.optional("status").withValue("ACTIVE");

        assertThat(status.getValue()).isEqualTo("ACTIVE");
    }
}
~~~

This test verifies the basic semantics of the value object. It does not check how a specific media type serializes the affordance.

### Testing Filter Endpoint Behavior

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class EmployeeSearchTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void filtersEmployeesByRole() throws Exception {
        mockMvc.perform(get("/employees/search")
                .accept("application/hal+json")
                .param("role", "developer"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._embedded.employees").isArray());
    }
}
~~~

This test assumes the endpoint returns a HAL collection and test data is prepared beforehand. In thorough tests, verify that every item in the collection matches the `role` condition, and also test empty-result scenarios.

### Testing Affordances by Media Type

When testing metadata, send an `Accept` header matching the media type supported by your application. With HAL-FORMS, you can verify that the response contains a template for the search operation:

~~~java
mockMvc.perform(get("/employees")
        .accept("application/prs.hal-forms+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.href").exists());
~~~

If the application configures HAL-FORMS to render affordances as templates, verify the template name, method, and target against the actual JSON. Query parameters can be represented differently depending on the media type and how the affordance was built; do not hardcode a JSONPath for query metadata without confirming the output contract.

Cases to test:

1. The `search` relation appears on the collection resource.
2. The affordance uses the right HTTP method and target.
3. Query parameter names match what the endpoint actually accepts.
4. Optional and required parameters are declared accurately.
5. Valid filter values produce the expected result set.
6. Invalid filters receive proper validation errors.
7. Multi-valued filters are parsed in the documented format.
8. Sorting and pagination preserve active filters.
9. Unauthorized users cannot expand the dataset via query parameters.
10. HAL and HAL-FORMS return representations matching `Accept`.

## Common Pitfalls

**Confusing query filters with request bodies.** GET filters typically live in the query string and are described with `QueryParameter`; POST/PATCH input payloads are described with an input model.

**Creating only a URI template without describing affordances.** URI templates indicate expandable variables; affordances add the method, target, and query metadata.

**Marking all filters as required.** Filters are usually optional. Use `required` only when the endpoint genuinely requires the parameter.

**Using withParameters when you intend to append.** That method replaces the existing list. Use `addParameters` to append parameters.

**Assuming QueryParameter executes filters by itself.** It only describes the contract. Controllers and services must still read and apply filter criteria.

**Treating QueryParameter as a HAL-FORMS property.** Query parameters and body properties are separate metadata groups. Serialization format depends on the media type.

**Letting QueryParameter names drift from URI templates.** Clients can build broken URIs if metadata and template variables do not match.

**Letting clients assemble next-page URLs manually.** Follow server-provided pagination links to preserve filters and sorting.

**Trusting query parameters just because the server advertised the affordance.** All values must still be validated and authorized on the server.

**Not testing representations by Accept header.** HAL and HAL-FORMS have different affordance capabilities; test the exact media types your clients use.

## Conclusion

Describing filters in affordances lets the server publish the query parameters supported by collection search or filter operations. Spring HATEOAS uses `QueryParameter` to represent a parameter's name, value, and required status; `Affordances` and `ConfigurableAffordance` allow attaching that metadata to links manually. When building affordances from controller methods, Spring HATEOAS can inspect mappings and method parameters to gather this information.

Keep query filters separate from input payloads, keep parameter names stable, use `addParameters` to append and `withParameters` to replace lists. Combine filters with sorting and pagination through server-generated links, test output per media type, and always validate and authorize values on the server. Affordances help clients discover the contract; the endpoint remains where search rules are enforced.

References:

- [Spring HATEOAS Reference — Affordances and manual construction](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.affordances).
- [Spring HATEOAS API — QueryParameter](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html).
- [Spring HATEOAS API — ConfigurableAffordance](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/ConfigurableAffordance.html).
- [Spring HATEOAS API — Affordances](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html).
- [Spring Framework Reference — @RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html).
