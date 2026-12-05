# Affordances for PUT

In a hypermedia-enabled REST API, a regular link tells the client which resource or endpoint can be accessed via `href`. An affordance adds a description of an operation that can be performed at that link, such as the HTTP method, content type, and input fields. For updating a resource with `PUT`, Spring HATEOAS can infer metadata from the controller mapping and request body type, and then advertise that metadata in an affordance-supporting format such as HAL-FORMS.

Affordances help clients discover how to update a resource from the current response. A client can read the `self` link, inspect the advertised PUT template, and construct a request with the right method and described data fields. The server remains responsible for authentication, authorization, and data validation when the actual PUT request arrives.

## How Do PUT and Affordances Differ?

`PUT` is an HTTP method used to create or replace the state of a resource at the target URI. In a REST contract, PUT is idempotent: sending the same request multiple times must produce the same target state as sending it once. For an update endpoint, the API typically requires the client to send a full representation according to the resource's convention.

An affordance is not a new HTTP method. It is metadata attached to a link, describing an operation that can be performed at that URI. A `self` link can simultaneously provide an affordance for `PUT`, while `href` remains the resource's URI.

| Component | Role | Example |
|---|---|---|
| `rel` | Meaning of the link | `self` |
| `href` | Target URI | `/api/employees/42` |
| Affordance | Description of the operation that can be performed | `PUT` to the employee's URI |
| Input metadata | Description of the data the client needs to send | `displayName`, `email`, `department` |

If the API only returns a `self` link, the client knows where to read the resource, yet must know ahead of time how to update it. When the link includes a PUT affordance and the response uses HAL-FORMS, the client has additional information to build the update request.

## Declaring the PUT Endpoint

First, the controller needs a PUT endpoint with an explicit mapping, path variable, and request body. For example, an API replacing an employee's public information:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PutMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<Void> replace(
        @PathVariable UUID id,
        @Valid @RequestBody ReplaceEmployeeRequest request
) {
    employeeService.replace(id, request);
    return ResponseEntity.noContent().build();
}
```

`ReplaceEmployeeRequest` describes the input the client sends to PUT:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record ReplaceEmployeeRequest(
        @NotBlank String displayName,
        @Email @NotBlank String email,
        @NotBlank String department
) {}
```

`@Valid` instructs Spring to trigger Bean Validation on the request body when receiving a request. Constraints such as `@NotBlank` and `@Email` are checked on the server; having an affordance describe the input does not replace this validation. Be sure to define clearly what representation PUT replaces, which fields are required, and how omitted values are handled.

If the endpoint only updates part of a resource, consider `PATCH` with the appropriate semantics and media type. Do not use PUT as a field-by-field partial update if the API contract defines PUT as replacing the entire editable state.

## Attaching a PUT Affordance to the self Link

Spring HATEOAS lets you create an affordance from a controller call described by `methodOn(...)`. Then attach the affordance to the link using `andAffordance(...)`.

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class EmployeeModelAssembler implements
        RepresentationModelAssembler<Employee, EntityModel<EmployeeResponse>> {

    @Override
    public EntityModel<EmployeeResponse> toModel(Employee employee) {
        UUID id = employee.getId();

        Link self = linkTo(methodOn(EmployeeController.class).one(id))
                .withSelfRel()
                .andAffordance(afford(
                        methodOn(EmployeeController.class).replace(id, null)
                ));

        EmployeeResponse content = new EmployeeResponse(
                id, employee.getDisplayName(), employee.getEmail());
        return EntityModel.of(content, self);
    }
}
```

`methodOn(EmployeeController.class).replace(id, null)` is how Spring HATEOAS reads the mapping and signature of the PUT endpoint. A controller proxy is used to gather metadata; the `replace(...)` method is not executed and no data is updated during affordance creation. `null` is a placeholder for the request body parameter; the `ReplaceEmployeeRequest` type is determined from the method signature.

`andAffordance(...)` attaches the PUT operation to the `self` link. The link still has the `self` relation and the URI of the resource-reading endpoint; the affordance describes the PUT operation at that URI. When a controller has multiple operations at the same URI, additional corresponding affordances can be attached to the same link.

## Integrating the Assembler and Controller

For the GET endpoint's response to advertise the PUT affordance, the assembler builds the content and the self link. The controller only needs to fetch the data and return the model:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/employees")
public class EmployeeController {

    private final EmployeeService employeeService;
    private final EmployeeModelAssembler assembler;

    public EmployeeController(
            EmployeeService employeeService,
            EmployeeModelAssembler assembler
    ) {
        this.employeeService = employeeService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<EmployeeResponse> one(@PathVariable UUID id) {
        return assembler.toModel(employeeService.findRequired(id));
    }

    @PutMapping(value = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Void> replace(
            @PathVariable UUID id,
            @Valid @RequestBody ReplaceEmployeeRequest request
    ) {
        employeeService.replace(id, request);
        return ResponseEntity.noContent().build();
    }
}
```

`one(...)` and `replace(...)` both map to `/api/employees/{id}`. The assembler references the exact PUT method to describe the update operation; the controller does not need to build JSON templates manually.

## HAL-FORMS Representation of PUT Affordances

Basic HAL represents relations and `href` in `_links`, yet has no standard structure to fully describe an input template for a PUT operation. HAL-FORMS adds `_templates`, where each template describes the method, target, content type, and input properties.

The client requests HAL-FORMS with the media type:

```http
GET /api/employees/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

An illustrative response might contain:

```json
{
  "id": "42",
  "displayName": "Nguyen An",
  "email": "an@example.com",
  "department": "Engineering",
  "_links": {
    "self": {
      "href": "/api/employees/42"
    }
  },
  "_templates": {
    "default": {
      "method": "PUT",
      "target": "/api/employees/42",
      "contentType": "application/json",
      "properties": [
        { "name": "displayName", "required": true },
        { "name": "email", "required": true },
        { "name": "department", "required": true }
      ]
    }
  }
}
```

This is an illustrative response to explain the HAL-FORMS structure. Actual properties and metadata are generated based on the endpoint signature, request body type, Jackson mapping, and Spring HATEOAS configuration. Check the actual response from the library version you are using instead of assuming every validation annotation translates into identical template attributes.

With the `default` template, the client knows the method is `PUT`, the target is the update URI, and the content type is JSON. The properties describe the input fields advertised by the template. The client can use that metadata to build an update form without having to guess field names from the GET response.

## Configuring and Negotiating the HAL-FORMS Media Type

Spring HATEOAS supports HAL-FORMS as a hypermedia media type. Spring Boot provides auto-configuration for Spring HATEOAS integration; when HAL-FORMS is needed, verify that the corresponding media type and converter are enabled in the application configuration. With self-managed Spring MVC configuration, the hypermedia type can be enabled explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
public class HypermediaConfiguration {
}
```

The endpoint returning the representation needs to allow the HAL-FORMS media type. You can declare `produces` if you want to restrict the endpoint:

```java
@GetMapping(
        value = "/{id}",
        produces = "application/prs.hal-forms+json"
)
public EntityModel<EmployeeResponse> one(@PathVariable UUID id) {
    return assembler.toModel(employeeService.findRequired(id));
}
```

If the application needs to support multiple response formats, configure converters and media types to handle the `Accept` values sent by clients. When a client requests `application/hal+json`, the server can return regular HAL without rendering HAL-FORMS input templates. Clients must request the right media type if they want to read `_templates`.

## Using an Input DTO to Describe PUT Fields

An affordance is inferred from the endpoint it references. Therefore, the PUT method signature needs to reflect the exact request body type. A dedicated DTO helps control which fields the client is allowed to send:

```java
public record ReplaceEmployeeRequest(
        String displayName,
        String email,
        String department
) {}
```

Do not use a persistence entity directly as the request body if the entity contains internal fields such as `id`, `createdAt`, `salaryGrade`, or administrative flags that the client must not modify. The update DTO defines the data boundary that the endpoint permits receiving.

Jackson annotations such as `@JsonProperty` and `@JsonIgnore` affect property names and serializability. Whenever you change the DTO or Jackson configuration, re-check the HAL-FORMS template because the advertised property list may change according to introspected metadata.

Bean Validation annotations such as `@NotBlank`, `@Email`, and `@Size` still carry the responsibility of validating requests on the server. The affordance template helps clients understand the input, yet does not guarantee a valid request. The server must return an appropriate validation error if submitted data violates the rules.

## Distinguishing PUT Affordances and PATCH Affordances

PUT typically describes replacing resource state according to the published contract. PATCH typically describes a partial update and requires clearly defining the patch format, such as JSON Merge Patch or JSON Patch. Do not assume the two methods share the same list of fields or the same handling of omitted fields.

| Criterion | PUT | PATCH |
|---|---|---|
| Common meaning | Replace the editable representation | Apply partial changes |
| Idempotency | Yes according to HTTP semantics | Not guaranteed for every patch format |
| Input | Usually the replacement representation | Documents the operations or fields to change |
| Affordance | Template with method `PUT` | Template with method `PATCH` and corresponding patch content type |

An affordance only describes the published endpoint. Choosing PUT or PATCH must come from the API's semantics and how the server processes the request body.

## Testing PUT Affordances

Tests should verify that the response contains the `self` link, the PUT template, and the expected input properties. With MockMvc, request HAL-FORMS:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;

mockMvc.perform(get("/api/employees/{id}", employeeId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.default.method").value("PUT"))
    .andExpect(jsonPath("$._templates.default.properties[0].name")
            .value("displayName"));
```

Template names and property ordering in the response may depend on configuration and version. For long-term contract tests, look up properties by name or check the set of properties rather than relying on array order if order is not an API requirement.

You can verify that the actual PUT request is handled and validation works:

```java
mockMvc.perform(put("/api/employees/{id}", employeeId)
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {
                  "displayName": "Nguyen An",
                  "email": "an@example.com",
                  "department": "Engineering"
                }
                """))
    .andExpect(status().isNoContent());
```

The first test verifies that the affordance is advertised in the response; the second test verifies that the PUT endpoint actually works. Add tests for invalid data as well to verify that Bean Validation and the exception handler return errors matching the contract.

## Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Returning only the `self` link | Client knows the URI but not how to update | Attach a PUT affordance to the link |
| Attaching the affordance to the wrong mapping | Template points to an incorrect method or URI | Use `methodOn(...)` with the exact PUT method |
| Using an entity as the request body | May expose internal fields or fields that must not be edited | Create a dedicated input DTO |
| Using PUT for partial updates without defining semantics | Client and server disagree on omitted fields | Choose full-replacement PUT or PATCH with clear semantics |
| Checking only `_links` | Misses missing templates or input properties | Request HAL-FORMS and assert `_templates` |
| Client requesting only HAL JSON | Does not receive HAL-FORMS template metadata | Negotiate `application/prs.hal-forms+json` |
| Treating affordances as an authorization mechanism | Clients can call endpoints directly | Authenticate and authorize on the PUT endpoint |
| Assuming templates replace validation | Requests can still contain invalid data | Use Bean Validation and test error cases |

## Workflow for Implementing PUT Affordances

1. Identify the resource and shared URI for GET and PUT.
2. Declare the `@PutMapping` endpoint with a request DTO expressing the updatable input.
3. Define clear PUT semantics, including required fields and how data is replaced.
4. Build the self link using `linkTo(methodOn(...).one(id))`.
5. Attach the affordance with `andAffordance(afford(methodOn(...).replace(id, null)))`.
6. Return the representation through the GET endpoint and configure HAL-FORMS when templates need to be advertised.
7. Test `_links`, `_templates`, method, content type, and input properties.
8. Test the PUT endpoint separately for valid cases, validation errors, and access permissions.

## Conclusion

Affordances for PUT let a hypermedia response describe the resource-replacement operation along with its URI, method, and required input data. Spring HATEOAS creates the affordance from the `@PutMapping` signature using `afford(methodOn(...))`, and attaches it to the self link. When the response is serialized as HAL-FORMS, clients can discover the PUT template in `_templates` and build appropriate requests. A dedicated input DTO, clear PUT semantics, server-side validation, and tests for both templates and endpoints make the resource-update contract discoverable and reliable.
