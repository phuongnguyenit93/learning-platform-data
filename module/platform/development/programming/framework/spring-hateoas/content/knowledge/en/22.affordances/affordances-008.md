# Input Payload Metadata in Spring HATEOAS

An affordance describes an operation that a client can perform on a resource, such as creating an employee, updating an order, or searching for products. For operations that accept a request body, the client needs to know which fields the payload must include, what their data types are, which fields are required, and what validation limits apply. Spring HATEOAS represents that information using input payload metadata.

Input payload metadata is the portion of an affordance that describes the input payload. Spring HATEOAS can infer this metadata from the `@RequestBody` parameter type in the controller method attached to the affordance, and then translate that information into a specific hypermedia format. With HAL-FORMS, this metadata is rendered as template attributes and individual form properties. As a result, clients can build appropriate forms or requests without guessing the payload structure.

## 1. What Is Input Payload Metadata?

`AffordanceModel.InputPayloadMetadata` is the Spring HATEOAS abstraction describing a payload sent to the server. It extends `AffordanceModel.PayloadMetadata`, so it holds information about the payload type and its properties, while also adding the media type information of the incoming request.

In the API, distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| Input payload type | The class or data type accepted by the controller from the request body, typically an input DTO. |
| Input payload metadata | Structured description of the payload type, properties, and media types that the affordance expects. |
| Output payload metadata | Description of the data that the operation can return to the client. |

For example, an employee creation operation accepts `EmployeeInput` and returns `EmployeeView`. Input metadata describes the fields of `EmployeeInput`; output metadata describes the `EmployeeView` representation. These two types can differ because the data a client is allowed to send does not necessarily match the data the server returns.

Input payload metadata is not the actual request body, not a DTO, and not a validator. It is descriptive information attached to an affordance so that a media type can advertise how to invoke the operation.

## 2. Where Does Spring HATEOAS Get Input Payloads From?

When creating an affordance by referencing a controller method, Spring HATEOAS inspects the mapping and method signature. If the method has a `@RequestBody` parameter, that parameter's type is used as the input payload model.

Controller example:

```java
@RestController
@RequestMapping("/employees")
class EmployeeController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<EmployeeView> createEmployee(
            @Valid @RequestBody EmployeeInput payload) {
        // Create the employee from the payload and return the representation.
    }

    @GetMapping
    CollectionModel<EntityModel<EmployeeView>> getEmployees() {
        // Return the employee collection.
    }
}
```

Here, `EmployeeInput` is the input type because it is annotated with `@RequestBody`. `EmployeeView` is the output data type. `@Valid` instructs Spring MVC to apply Bean Validation to the payload when a real request is sent to the method; this annotation also gives clear meaning to constraints on the input model in the contract.

Spring HATEOAS does not need to call the `createEmployee` method to obtain metadata. When building an affordance, it inspects the method information and parameter types. Therefore, `null` is usually passed into the `methodOn(...)` mock call for the request body parameter.

## 3. Attaching an Affordance with an Input Payload to a Link

A common pattern is creating a self link for a collection and attaching the affordance of the resource-creating POST method:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping
CollectionModel<EntityModel<EmployeeView>> getEmployees() {
    CollectionModel<EntityModel<EmployeeView>> model =
            employeeAssembler.toCollectionModel(employeeService.findAll());

    Link employees = linkTo(methodOn(EmployeeController.class).getEmployees())
            .withSelfRel()
            .andAffordance(afford(
                    methodOn(EmployeeController.class).createEmployee(null)
            ));

    model.add(employees);
    return model;
}
```

The `self` link points to the employee collection. The affordance attached to the link references the `createEmployee(...)` method; from this method, Spring HATEOAS infers the HTTP method POST, target, input type `EmployeeInput`, and output type `EmployeeView`.

When the client requests HAL-FORMS, the serializer can turn the affordance into a template in `_templates`. If the client only requests HAL JSON, the link is still rendered in HAL; basic HAL does not display full form property metadata like HAL-FORMS.

## 4. How Input Payload Metadata Appears in HAL-FORMS

To enable HAL-FORMS, the application can be configured as:

```java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

The client sends a request with the header:

```http
GET /employees HTTP/1.1
Accept: application/prs.hal-forms+json
```

The HAL-FORMS response can contain `_templates` describing the employee creation operation:

```json
{
  "_links": {
    "self": {
      "href": "/employees"
    }
  },
  "_templates": {
    "createEmployee": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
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

This is an abbreviated example. The actual template is generated from the affordance and input model metadata. Attributes such as `contentType`, `method`, `target`, `title`, and `properties` describe how to send the request and which payload fields the client can supply.

HAL-FORMS is a distinct media type built on top of HAL. Do not treat HAL JSON and HAL-FORMS as interchangeable names: HAL-FORMS adds templates to describe operations and inputs.

## 5. Declaring a Dedicated Input DTO for the Payload

The input model should reflect the fields the client is allowed to send. It is not necessary to use the domain entity or output representation as the input type.

Example:

```java
public class EmployeeInput {

    @NotNull
    @NotBlank
    @Length(min = 2, max = 80)
    private String firstName;

    @NotNull
    @Email
    private String email;

    @Pattern(regexp = "[A-Z]{2}-[0-9]{6}")
    private String employeeCode;

    // Getters and setters.
}
```

This DTO defines three input properties. Spring HATEOAS can inspect property types and annotations to build appropriate metadata for the media type. For example, `@NotNull` can be used to mark a property as required, `@Email` suggests an email input type, and `@Pattern` provides a regular expression.

Using a dedicated DTO helps clearly control the payload a client is allowed to send. Fields such as `id`, `createdAt`, `approvedBy`, or server-managed internal data should not appear as editable fields if the client is not allowed to change them.

## 6. Metadata for required and readOnly

HAL-FORMS can describe whether a property is required to be sent or whether it is editable.

**required** is typically inferred from Bean Validation `@NotNull`. If the template uses HTTP PATCH, Spring HATEOAS automatically marks properties as not required, fitting a partial-update operation. Default values are usually omitted during serialization to keep the response concise.

**readOnly** is set to `true` if a property has no setter. It can be marked explicitly using Jackson `@JsonProperty(access = JsonProperty.Access.READ_ONLY)` on a field or accessor:

```java
public class EmployeeInput {

    private UUID id;

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public UUID getId() {
        return id;
    }

    // Do not provide a setter for id.
}
```

If a property is read-only, the client should not send it in a state-changing payload. However, read-only metadata in a form only guides the client; the server must still control data binding and reject or ignore disallowed fields according to application policy.

## 7. Metadata for regex, min, max, and Length

Validation constraints can be converted into form property attributes. Common mappings include:

| Annotation or metadata source | HAL-FORMS attribute | Meaning |
| --- | --- | --- |
| `@Pattern` | `regex` | Value must match the regular expression. |
| `@NotNull` | `required` | Property must have a value in the payload. |
| `@Min`, `@DecimalMin` | `min` | Minimum numeric bound. |
| `@Max`, `@DecimalMax` | `max` | Maximum numeric bound. |
| Hibernate Validator `@Length` | `minLength`, `maxLength` | String length bounds. |
| JSR-303 `@Size` and Hibernate Validator `@Range` | Bounds suited to the property type | Describes size or value range limits. |

Example:

```java
public class EmployeeInput {

    @NotNull
    @Min(18)
    @Max(70)
    private Integer age;

    @Pattern(regexp = "[A-Z]{2}-[0-9]{6}")
    private String employeeCode;

    @Length(min = 2, max = 80)
    private String firstName;
}
```

HAL-FORMS can advertise these constraints so clients can validate and build convenient input UIs. The server still needs Bean Validation and actual error handling; a client can send requests that ignore metadata or intentionally bypass forms.

## 8. Metadata for type and InputType

The input type can be inferred from the Java type or validation annotations. For instance, `String` is usually rendered as text, `LocalDate` can become date, and `@Email` can suggest email input.

If you want to specify the input type explicitly, Spring HATEOAS provides the `@InputType` annotation:

```java
public class EmployeeInput {

    @InputType("email")
    private String contactAddress;

    @InputType("date")
    private LocalDate startDate;
}
```

`@InputType` lets you override the automatically inferred input type. The value usually corresponds to an HTML input type that a media type can represent, though the annotation does not restrict how a custom media type uses this value.

Specifying an explicit type is useful when the Java type alone is not enough to infer the right input control. Choose an input type compatible with your clients and the media type advertised by the API.

## 9. Input Payload Media Type Metadata

Input payload metadata also describes the media type the server expects to receive. In HAL-FORMS, a template's `contentType` attribute appears only when the controller mapping declares `consumes` or the affordance is explicitly configured with an input media type.

Controller example:

```java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
EntityModel<EmployeeView> createEmployee(
        @RequestBody EmployeeInput payload) {
    // Process the JSON payload.
}
```

The `consumes` mapping states that the operation accepts `application/json`. When creating an affordance from this method, Spring HATEOAS can include the content type in the template's metadata.

If creating an affordance manually, you can set the input type and media type:

```java
Link createEmployee = Affordances.of(Link.of("/employees", "employees"))
        .afford(HttpMethod.POST)
        .withInput(EmployeeInput.class)
        .withInputMediaType(MediaType.APPLICATION_JSON)
        .withName("createEmployee")
        .toLink();
```

`withInput(...)` registers the input payload type; `withInputMediaType(...)` declares the expected media type. You can use `withInputMediaTypes(...)` if the operation accepts multiple media types. Manual construction is useful when an affordance cannot be inferred directly from a controller method or when you want explicit control over metadata.

## 10. Distinguishing Input Payloads from Query Parameters and Output Payloads

Not every controller parameter is an input payload property:

| Controller parameter | Role in request | Where described in affordance |
| --- | --- | --- |
| `@PathVariable` | URI component identifying a resource or target. | URI of the link/affordance. |
| `@RequestParam` | Request query parameter. | Query parameter metadata. |
| `@RequestBody` | Body content sent to the server. | Input payload metadata. |
| Method return type | Data returned by the server. | Output payload metadata. |

For example, a search method may take `@RequestParam String name` without a request body. In that case, the search name is a query parameter rather than a property in the input payload. Conversely, a POST method taking `@RequestBody EmployeeInput` generates metadata for the fields of `EmployeeInput`.

If an operation has no request body, input payload metadata can be `NONE`; the affordance can still have query parameters. If an operation takes path variables, query parameters, and a body, each part must be described in its proper place.

## 11. Customizing Options, Prompts, and Placeholders

Beyond types and constraints, HAL-FORMS can advertise lists of choices, guidance labels, and placeholders for properties.

For a property with a finite set of values, `HalFormsConfiguration` can be used to declare options:

```java
@Configuration
class HalFormsOptionsConfiguration {

    @Bean
    HalFormsConfiguration halFormsConfiguration() {
        HalFormsConfiguration configuration = new HalFormsConfiguration();
        configuration.withOptions(EmployeeInput.class, "department",
                metadata -> HalFormsOptions.inline("Engineering", "Finance", "Sales"));
        return configuration;
    }
}
```

In this example, the `department` property can be displayed as a selection from a list. For lists that vary with server data, `HalFormsOptions.remote(...)` can point to a resource providing the options.

User-facing attributes such as title, prompt, and placeholder can be internationalized using the `rest-messages` resource bundle configured by default in Spring HATEOAS. Example:

```properties
createEmployee._template.title=Create employee
EmployeeInput.firstName._prompt=First name
EmployeeInput.firstName._placeholder=Enter the employee's first name
```

Exact key names must match the affordance name and input model type used by the application. You can use fully qualified type-name keys if multiple models have properties with the same name.

## 12. InputPayloadMetadata in the Media Type Extension API

In typical applications, you rarely need to implement `AffordanceModel.InputPayloadMetadata` yourself. Usually you declare controller methods, input DTOs, and annotations; Spring HATEOAS builds the metadata for media types to consume.

However, if you are developing a custom media type, this abstraction is critical. `ConfiguredAffordance` provides `getInputMetadata()` for a media type implementation to read input metadata; `getOutputMetadata()` provides output metadata separately.

Key APIs on input metadata:

| API | Meaning |
| --- | --- |
| `getType()` | Payload type, inherited from `PayloadMetadata`. |
| `stream()` | Iterate over the payload's property metadata. |
| `getMediaTypes()` | List of supported or expected input media types. |
| `getPrimaryMediaType()` | The first media type if present; may be empty. |
| `getI18nCodes()` | Codes used to look up payload names via internationalization. |
| `withMediaTypes(...)` | Create new metadata with the specified list of media types. |

`AffordanceModel.PropertyMetadata` describes each property, including name, type, input type, required, read-only, pattern, min/max, and length. A media type implementation can use this information to translate into that format's specific structure.

When building a custom media type, do not assume every input is a regular Java class. The metadata API is designed so media types work with payload and property abstractions rather than depending directly on `ResolvableType` alone.

## 13. Input Metadata Does Not Replace Validation and Security

Metadata helps clients know how to build payloads, yet it is not a mechanism for enforcing business rules. A client can ignore `required`, send values failing a regex, or add unadvertised fields.

The server still needs to:

- Use an input DTO containing only writable fields.
- Trigger Bean Validation with `@Valid` when needed.
- Check permissions and business state in the service.
- Never trust identifier or audit fields sent by the client if they are managed by the server.
- Return validation errors per the API contract, such as an appropriate status code and Problem Details if supported by the application.
- Test requests with invalid data, missing required fields, and out-of-bounds values.

Hiding a property from HAL-FORMS does not guarantee a client cannot send that property. Similarly, `readOnly` is UI-guidance metadata; the server must control which data gets bound and updated.

## 14. Testing Input Payload Metadata

You should test two parts: that the affordance is created from the right controller method, and that metadata is serialized properly according to the media type.

With MockMvc, call the collection endpoint with HAL-FORMS:

```java
mockMvc.perform(get("/employees")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._templates.createEmployee.method").value("post"))
    .andExpect(jsonPath("$._templates.createEmployee.contentType")
            .value(MediaType.APPLICATION_JSON_VALUE))
    .andExpect(jsonPath("$._templates.createEmployee.properties[?(@.name == 'firstName')]")
            .exists());
```

The template name can be `default` when there is only one affordance, or derived from the method name/configured name. Use the exact template name appearing in your application's response.

Also verify:

- `required` is generated per `@NotNull` and PATCH rules.
- `readOnly` is generated for properties without a setter or marked with Jackson READ_ONLY.
- `regex`, min/max, and length bounds reflect annotations on the input model.
- `type` reflects the property type or `@InputType`.
- `contentType` reflects `consumes` or explicit input media type configuration.
- Query parameters are not confused with request body properties.
- Output payload metadata is not confused with input payload metadata.
- Actual requests are still rejected by the server when violating validation or access permissions.

## 15. Common Mistakes

**Using the output DTO as the input model.** The return type is not necessarily the request body type. Check the `@RequestBody` parameter of the method attached to the affordance.

**Assuming input metadata is an actual request body.** It is only a description for media types to build affordances; the actual payload is sent in a subsequent request.

**Forgetting to declare `consumes`.** HAL-FORMS may omit `contentType` if the mapping does not declare an accepted media type and the affordance does not set an explicit media type either.

**Confusing query parameters with payload properties.** `@RequestParam` is described as a query parameter; `@RequestBody` produces input payload metadata.

**Using a domain entity as the input model.** This can expose internal fields and let clients send data they are not permitted to change. Create a dedicated input DTO.

**Assuming metadata validates requests automatically.** `@Valid`, Bean Validation, and business checks on the server are still required.

**Not testing HAL-FORMS.** Regular HAL JSON does not prove input metadata is serialized correctly. Send `Accept: application/prs.hal-forms+json` in tests.

**Manually creating InputPayloadMetadata unnecessarily.** In ordinary applications, let Spring HATEOAS infer metadata from controllers and input DTOs. Work directly with this abstraction only when building custom media types or affordances.

## 16. Practice Exercise and Completion Criteria

Build an employee management API with create and update affordances:

1. Create a dedicated `EmployeeInput` for the request body, without using a domain entity as the payload.
2. Declare `POST /employees` accepting `@Valid @RequestBody EmployeeInput` and `consumes = application/json`.
3. Define `@NotNull`, `@Email`, `@Pattern`, length bounds, and `@InputType` appropriately on properties.
4. Attach the POST method's affordance to the collection self link using `andAffordance(afford(methodOn(...)))`.
5. Request HAL-FORMS and verify `_templates`, `method`, `contentType`, and `properties`.
6. Add a PATCH affordance with the same or an appropriate input model, then verify properties are optional according to PATCH rules.
7. Experiment with configuring options, prompt, and placeholder for a property.
8. Write tests sending payloads with missing fields or invalid formats and confirm the server still runs validation.
9. Distinguish input metadata, output metadata, and query parameters in the affordance response.

You understand input payload metadata when you can identify the exact request body type from a controller, create affordances attached to operations that take payloads, describe properties via validation and input types, advertise media types, read HAL-FORMS structures, and distinguish client-guiding metadata from actual server-side validation. This is the foundation for an API to describe operations clearly enough for clients to construct valid requests without guessing payloads.

## Official References

- [Spring HATEOAS Reference Documentation – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference Documentation – Defining HAL-FORMS metadata](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms.metadata)
- [AffordanceModel.InputPayloadMetadata API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/AffordanceModel.InputPayloadMetadata.html)
- [AffordanceModel.PropertyMetadata API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/AffordanceModel.PropertyMetadata.html)
- [InputType API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/InputType.html)
