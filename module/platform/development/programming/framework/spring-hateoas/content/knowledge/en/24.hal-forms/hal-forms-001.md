# What Is HAL-FORMS in Spring HATEOAS?

A hypermedia REST API does not only return data and URIs. The API can also describe the actions a client can perform next, such as creating an employee, updating an order, or submitting an approval request. When an action requires input data, the client needs to know the HTTP method, media type, payload fields, and certain constraints for each field. HAL-FORMS is a hypermedia format that helps the server publish that information alongside links.

Spring HATEOAS supports HAL-FORMS through affordances. The application associates an affordance with a controller method; the framework inspects the mapping, request body type, and property metadata, and then serializes them into a template in the HAL-FORMS response. The client can read the template to build a form or construct the appropriate request.

## 1. What Is HAL-FORMS?

HAL-FORMS is a hypermedia media type based on HAL that adds form templates to describe the actions a client can perform. The HAL-FORMS JSON media type is:

```http
application/prs.hal-forms+json
```

Standard HAL provides core sections such as:

- `_links`: links to related resources or next navigation steps.
- `_embedded`: resources embedded within the current representation.

HAL-FORMS preserves that representation and adds:

- `_templates`: templates describing actions, HTTP methods, content types, targets, and input properties.

For example, an employee collection response can publish a `self` link to the list and a template for creating an employee. The client reads the template, renders the corresponding form, and sends a POST request to the described target.

HAL-FORMS is useful when a client wants to discover how to interact with an API from the response. The client does not need to hardcode the entire request structure if the server already publishes the required affordances and metadata.

## 2. How Do HAL and HAL-FORMS Differ?

| Capability | HAL JSON | HAL-FORMS |
| --- | --- | --- |
| `_links` links | Yes | Yes |
| `_embedded` embedded resources | Yes | Yes |
| `_templates` action templates | Not part of core HAL | Yes |
| HTTP method description for an action | Not fully described by a basic HAL link | Included in template |
| Request content type description | Not fully described by a basic HAL link | Can be published in template |
| Input property description | No standard form structure in basic HAL | Yes, via `properties` |

A HAL link such as `cancel` can indicate the URI associated with a cancellation action, but the relation and `href` alone do not fully describe the payload or how to send the request. HAL-FORMS adds templates to express that interaction information.

HAL-FORMS does not replace HAL. It extends the hypermedia model with action descriptions. When a client requests `application/hal+json`, the server can return a standard HAL representation; when a client requests `application/prs.hal-forms+json`, the server can return a representation with `_templates` if the application has configured and published affordances.

## 3. Overall Structure of a HAL-FORMS Response

A HAL-FORMS response might look like this:

```json
{
  "_links": {
    "self": {
      "href": "/employees"
    }
  },
  "_embedded": {
    "employees": [
      {
        "id": "e-42",
        "name": "Nguyen An",
        "_links": {
          "self": {
            "href": "/employees/e-42"
          }
        }
      }
    ]
  },
  "_templates": {
    "default": {
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "name",
          "type": "text",
          "required": true
        },
        {
          "name": "email",
          "type": "email",
          "required": true
        }
      ]
    }
  }
}
```

This is a simplified example to illustrate the structure; the actual template name, target, and property list depend on the affordances the server creates. Each component has a specific role:

- `_links.self` points to the employee collection.
- `_embedded.employees` contains the embedded employee representations.
- `_templates.default` describes an action that can be performed on the collection.
- `method` indicates the HTTP method the client needs to use.
- `contentType` indicates the media type of the request body.
- `properties` describes the fields the client can send.

Clients should not assume a template is always named `default`. If an API publishes multiple templates or assigns custom names, the client must read the actual names and contents inside `_templates`.

## 4. Affordances as the Foundation for Generating HAL-FORMS Templates

In Spring HATEOAS, an affordance describes an action that can be performed on a resource or through a link. An affordance is typically created by referencing a controller method. From that method, Spring HATEOAS can inspect:

- The HTTP method via mappings such as `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, or `@DeleteMapping`.
- The target URI via class-level mappings, method-level mappings, and path/query parameters.
- The input payload type from the `@RequestBody` parameter.
- The output payload type from the method's return type.
- Property metadata from the data types and relevant annotations.

For example, a `createEmployee(...)` method takes `@RequestBody EmployeeInput` and is annotated with `@PostMapping`. When an affordance references that method, HAL-FORMS can generate a POST template with properties derived from `EmployeeInput`.

An affordance does not invoke the controller method to execute business logic. It uses the mapping and type information to describe the action to the client.

## 5. Declaring a Controller to Publish Actions

Suppose an employee management API has a GET collection endpoint and a POST creation endpoint:

```java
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
    CollectionModel<EntityModel<EmployeeView>> getEmployees() {
        CollectionModel<EntityModel<EmployeeView>> model =
                assembler.toCollectionModel(employeeService.findAll());

        Link collection = linkTo(methodOn(EmployeeController.class).getEmployees())
                .withSelfRel()
                .andAffordance(afford(
                        methodOn(EmployeeController.class).createEmployee(null)
                ));

        model.add(collection);
        return model;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<EmployeeView> createEmployee(
            @Valid @RequestBody EmployeeInput input) {
        Employee employee = employeeService.create(input);
        return assembler.toModel(employee);
    }
}
```

In this example:

1. `getEmployees()` returns the collection representation.
2. `linkTo(methodOn(...).getEmployees())` creates the self link for the collection.
3. `afford(methodOn(...).createEmployee(null))` references the POST method for creating an employee.
4. `andAffordance(...)` attaches the affordance to the collection link.
5. When serialized as HAL-FORMS, the affordance can become a template for creating an employee.

The `null` value in `methodOn(...).createEmployee(null)` is a placeholder so the framework can inspect the method signature. It is not an actual payload, and the method is not invoked to create an employee during the link-building step.

The `Employee`, `EmployeeInput`, `EmployeeView`, `EmployeeService`, and assembler types are illustrative application components. In a real project, you should separate input DTOs from domain entities and output representations.

## 6. Enabling HAL-FORMS Support

With explicit Spring HATEOAS configuration, you can register the HAL-FORMS media type using `@EnableHypermediaSupport`:

```java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

In a Spring Boot application using the HATEOAS starter, auto-configuration can set up the corresponding hypermedia components. Check the actual configuration if the application uses a custom MVC setup or only enables a specific set of media types.

The client requests HAL-FORMS via the `Accept` header:

```http
GET /employees HTTP/1.1
Accept: application/prs.hal-forms+json
```

The server needs the appropriate converter and configuration to return the right media type. If the application does not support the requested format, content negotiation may return `406 Not Acceptable` depending on the configuration.

## 7. Input Models and Property Metadata

A HAL-FORMS template can describe each input field. Spring HATEOAS infers metadata from the payload type and the annotations it supports.

Example input DTO:

```java
public class EmployeeInput {

    @NotBlank
    @Size(min = 2, max = 80)
    private String name;

    @NotNull
    @Email
    private String email;

    @Pattern(regexp = "[A-Z]{2}-[0-9]{6}")
    private String employeeCode;

    // Getters and setters.
}
```

Annotations that can contribute to form metadata:

| Annotation or property characteristic | Metadata that may be published |
| --- | --- |
| `@NotNull` | `required` |
| `@Pattern` | `regex` |
| `@Min`, `@DecimalMin` | `min` |
| `@Max`, `@DecimalMax` | `max` |
| `@Size`, `@Length` | Appropriate size or length limits |
| `@Email` | Email input type hint |
| No setter or Jackson READ_ONLY | `readOnly` |

Spring HATEOAS also provides `@InputType` to specify the input type when the Java type or validation annotations are not enough for inference:

```java
@InputType("date")
private LocalDate startDate;
```

Metadata helps the client render an appropriate input UI. It does not replace server-side Bean Validation or business rules.

## 8. What Can a Template Describe?

A HAL-FORMS template can contain the following attributes:

| Attribute | Role |
| --- | --- |
| `title` | Display name of the action. |
| `method` | HTTP method used to send the request. |
| `contentType` | Media type of the request body. |
| `target` | Target URI of the action when specified explicitly. |
| `properties` | List of input fields. |
| `name` | Property name in the payload. |
| `type` | Input type the client can use to render the field. |
| `required` | Indicates whether the property is required. |
| `readOnly` | Indicates that the property is read-only. |
| `regex`, `min`, `max` | Various data constraints. |
| `minLength`, `maxLength` | String length limits. |
| `prompt`, `placeholder` | Hints for the user when entering data. |
| `options` | List or source of options for the property. |

Not every template needs every attribute. The serializer only publishes metadata that can be inferred or is configured. Clients must handle cases where some metadata is absent.

## 9. How Do Clients Use HAL-FORMS?

A generic client can follow this workflow:

1. Send a request to an entry point or known endpoint and request `application/prs.hal-forms+json`.
2. Read `_links` to discover resources and relations.
3. Read `_templates` to find the action the client wants to perform.
4. Read `method`, `target`, `contentType`, and `properties` from the template.
5. Build a UI or payload according to the property metadata.
6. Send the request to the target using the described method and content type.
7. Read the new response and continue navigating via the published links/affordances.

For example, an employee creation template indicates `POST`, target `/employees`, content type `application/json`, and two required fields `name` and `email`. The client can display a form, collect the values, and send the corresponding JSON.

A client should not construct target URIs from controller names or Java class names. It should use the URI published in the template or related link. Property names and relations should also be read from the response rather than inferred from server-side code structure.

## 10. HAL-FORMS Is Neither an HTML Form Nor JSON Schema

HAL-FORMS describes interaction templates within a hypermedia representation. It is neither a server-rendered HTML form nor a full JSON Schema specification.

Key differences:

- HTML forms contain markup and are typically rendered directly by a browser.
- JSON Schema describes data structures, types, and constraints in a general-purpose schema language.
- HAL-FORMS describes hypermedia actions along with the properties needed for a client to build a request.

HAL-FORMS can publish helpful constraints, but it does not describe all business rules, authorization conditions, or complex constraints. The client still needs to handle errors returned by the server after submitting a request.

## 11. Content Negotiation and Compatibility

An API can support both HAL JSON and HAL-FORMS. The client selects the representation using `Accept`:

```http
Accept: application/hal+json
```

or:

```http
Accept: application/prs.hal-forms+json
```

With HAL JSON, the client receives links and embedded resources according to HAL. With HAL-FORMS, the client can additionally receive `_templates` describing actions. The same resource can be represented in both formats depending on the selected media type.

If a client does not support HAL-FORMS, it can still use HAL links if the server publishes that media type. When designing an API, decide which media types are supported, test content negotiation, and avoid assuming every client understands `_templates`.

## 12. Security and Validation Remain the Server's Responsibility

Affordances only describe interaction capabilities. Publishing a POST template does not grant every user permission to create employees. The endpoint must still perform authentication, authorization, and business rule checks when the actual request arrives.

Similarly, `required`, `regex`, `min`, or `max` in a template only help clients build more accurate requests. A client can still send an invalid payload, ignore metadata, or craft a request manually. The server needs to:

- Use an input DTO containing only writable fields.
- Enable Bean Validation with `@Valid` where appropriate.
- Check access permissions and business conditions in the service layer.
- Never trust client-submitted IDs, roles, statuses, or audit fields if they are managed by the server.
- Return structured errors according to the API contract when a payload is invalid.

If an action is only available in certain states, publish the affordance according to that state. However, the endpoint must still re-check the state to handle stale requests or requests sent directly.

## 13. Customizing Templates and Properties

Spring HATEOAS allows customizing HAL-FORMS metadata via `HalFormsConfiguration`. For example, a property can receive an inline list of options:

```java
@Configuration
class HalFormsConfigurationSetup {

    @Bean
    HalFormsConfiguration halFormsConfiguration() {
        HalFormsConfiguration configuration = new HalFormsConfiguration();
        configuration.withOptions(EmployeeInput.class, "department",
                metadata -> HalFormsOptions.inline(
                        "Engineering", "Finance", "Sales"));
        return configuration;
    }
}
```

For option lists that change based on server data, you can configure remote options pointing to a resource that provides the choices. This helps clients discover valid values without embedding the entire option list in every template.

Display labels, prompts, and placeholders can also be configured through Spring HATEOAS's message source/resource bundle mechanism. Keep display text separate from property names and relations so multiple languages can be supported.

## 14. Testing HAL-FORMS with MockMvc

Tests should verify that the response has the correct media type and that the template is serialized. For example:

```java
mockMvc.perform(get("/employees")
        .accept("application/prs.hal-forms+json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            "application/prs.hal-forms+json"))
    .andExpect(jsonPath("$._links.self.href").value("/employees"))
    .andExpect(jsonPath("$._templates").exists());
```

If the template has a known name, you can verify its method and properties:

```java
mockMvc.perform(get("/employees")
        .accept("application/prs.hal-forms+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.default.method").value("POST"))
    .andExpect(jsonPath("$._templates.default.contentType")
            .value(MediaType.APPLICATION_JSON_VALUE))
    .andExpect(jsonPath("$._templates.default.properties[?(@.name == 'email')]")
            .exists());
```

The actual template name depends on how the affordance is named and serialized. Inspect the response in your test before hardcoding JSONPath expressions. In addition, verify that:

- `target` or the target URI corresponds to the expected endpoint.
- `method` matches the controller mapping.
- `contentType` matches `consumes` or the configured input media type.
- Property `required`, `readOnly`, `type`, and validation metadata are accurate.
- The template does not appear when the action is not published.
- The endpoint rejects invalid payloads or unauthorized users.

## 15. Common Pitfalls

**Confusing HAL-FORMS with HAL JSON.** Basic HAL JSON does not provide form templates like HAL-FORMS does. The client must request the right media type.

**Forgetting to attach the affordance to a link.** Having a POST controller method does not mean a template will appear automatically. You must attach the affordance to a link in the representation.

**Using an output DTO as the input payload.** Input metadata is inferred from the `@RequestBody` parameter, not by default from the method's return type.

**Not declaring an input media type.** If the mapping lacks `consumes` and the affordance does not set an input media type, the template might not include `contentType` as expected.

**Assuming templates are server-side validation.** Metadata only guides the client; Bean Validation and business checks must still run at the endpoint.

**Assuming the template name is always default.** The name depends on how the affordance is named. Clients and tests should read the published template.

**Assuming affordances are an authorization mechanism.** The server must check permissions on every request, even when a client holds a template from an older response.

**Skipping content negotiation tests.** Verify the actual `Content-Type` and `_templates` structure when a client requests HAL-FORMS.

## 16. Practice Exercise and Completion Criteria

Extend the employee management API to publish a creation affordance:

1. Create a separate `EmployeeInput` with `name`, `email`, and `department` fields.
2. Declare `POST /employees` accepting `@Valid @RequestBody EmployeeInput` and `consumes = application/json`.
3. Create the self link for the employee collection using `WebMvcLinkBuilder`.
4. Attach the POST method's affordance to the link using `andAffordance(afford(methodOn(...)))`.
5. Enable HAL-FORMS and send a request with `Accept: application/prs.hal-forms+json`.
6. Verify that the response contains `_links`, `_embedded`, and `_templates` as configured.
7. Verify that the template describes the correct method, target, content type, and properties.
8. Add validation metadata and options for `department`.
9. Try sending an invalid payload to confirm the server still enforces validation.
10. Test with a user lacking permission to create employees to confirm that affordances do not replace endpoint security.

You understand HAL-FORMS when you can explain why this format extends HAL, read the `_templates` structure, create affordances from controller methods, describe input payloads for clients, and test content negotiation. HAL-FORMS helps an API publish interaction details more clearly so clients can discover actions and construct requests based on server-provided metadata.

## Official References

- [Spring HATEOAS Reference Documentation – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS Reference Documentation – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
