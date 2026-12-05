# The HAL-FORMS Media Type

HAL-FORMS is a hypermedia media type designed to add runtime form and action description capabilities to HAL resources. A standard HAL response publishes data and links inside the **_links** property. HAL-FORMS preserves that representation while adding **_templates** to describe how a client can submit an action: which HTTP method to use, which URI to target, which content type to send, and which data fields are required.

In Spring HATEOAS, HAL-FORMS is generated from a representation model together with affordances attached to links. Affordances are typically derived from controller mappings, request body types, and validation metadata. When a client requests the HAL-FORMS media type, Spring HATEOAS can convert that metadata into a template that the client uses to build a form or prepare a request.

This lesson focuses on the HAL-FORMS media type, HTTP content negotiation, the **_templates** structure, how Spring HATEOAS enables HAL-FORMS support, how to declare affordances from controller methods, how to describe form properties, and how to test responses.

## 1. What Need Does HAL-FORMS Solve?

A basic HAL link tells the client where it can navigate. For example:

~~~json
{
  "id": "EMP-42",
  "firstName": "An",
  "lastName": "Nguyen",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    }
  }
}
~~~

The client knows the employee's URI, but from the self link alone it does not yet know:

- Can the resource be updated with PUT or PATCH?
- Which URI should the request be sent to?
- Which fields belong in the request body?
- Which fields are required and which are read-only?
- What format must the email conform to?
- What are the valid values for a selection field?

The client could hardcode those rules, but then it would have to know many API details in advance. HAL-FORMS allows the server to publish part of the action description alongside the representation:

~~~json
{
  "id": "EMP-42",
  "firstName": "An",
  "lastName": "Nguyen",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    }
  },
  "_templates": {
    "updateEmployee": {
      "title": "Update employee",
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "required": true,
          "type": "text"
        },
        {
          "name": "lastName",
          "required": true,
          "type": "text"
        }
      ]
    }
  }
}
~~~

The client can read the template and build an input UI or prepare a request without having to guess the method and field names. The server remains responsible for executing business logic and validating data when the request is sent.

HAL-FORMS does not generate an HTML page by itself. It publishes metadata so that a client capable of interpreting templates can choose how to render or interact with them appropriately.

## 2. The HAL-FORMS Media Type

The HAL-FORMS media type is:

~~~http
application/prs.hal-forms+json
~~~

The media type name includes the **prs** segment, distinguishing it from HAL's **application/hal+json**. In Spring HATEOAS, you can use the following constants:

- **MediaTypes.HAL_FORMS_JSON**: the MediaType object.
- **MediaTypes.HAL_FORMS_JSON_VALUE**: the media type string for use in annotations or headers.
- **EnableHypermediaSupport.HypermediaType.HAL_FORMS**: the hypermedia type used when enabling configuration.

Example request:

~~~http
GET /employees/EMP-42 HTTP/1.1
Host: api.example.com
Accept: application/prs.hal-forms+json
~~~

If the server can produce a HAL-FORMS template for the representation, the response may contain:

~~~http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json
~~~

Distinguish between these two headers:

| Header | Meaning |
|---|---|
| Accept | The client indicates which media type it wants to receive |
| Content-Type | The server indicates the actual media type of the response |

The client requests HAL-FORMS using Accept. The client must inspect the response's Content-Type to know whether the server actually returned HAL-FORMS or another format.

## 3. HAL and HAL-FORMS Are Not Arbitrarily Interchangeable

HAL-FORMS looks similar to HAL because it still uses JSON links and representations. However, the two media types are not identical and should not be treated as interchangeable in all situations.

| Aspect | HAL | HAL-FORMS |
|---|---|---|
| Media type | application/hal+json | application/prs.hal-forms+json |
| Links | Has _links | Has _links |
| Embedded resources | Can use _embedded | Can use _embedded |
| Action description | Links and basic metadata | Adds _templates |
| Form HTTP method | Not fully described by basic links | Can be described via method |
| Request fields | Client usually learns from another contract | Can be described in properties |
| Goal | Navigation between resources | Navigation and runtime action description |

HAL fits well when a client only needs to discover resources and follow links. HAL-FORMS is useful when a client needs to know how to submit an action with input data, such as creating, updating, or searching.

HAL-FORMS can still contain resource data and links just like HAL. Its main extension is describing action templates inside **_templates**.

## 4. HAL-FORMS Document Structure

A HAL-FORMS document typically contains:

- The resource's data properties.
- **_links**: links to the resource itself or related resources.
- **_templates**: a set of templates describing actions the client can submit.

Example:

~~~json
{
  "id": "EMP-42",
  "firstName": "An",
  "lastName": "Nguyen",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    },
    "employees": {
      "href": "/employees"
    }
  },
  "_templates": {
    "updateEmployee": {
      "title": "Update employee",
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "prompt": "First name",
          "required": true,
          "type": "text"
        },
        {
          "name": "lastName",
          "prompt": "Last name",
          "required": true,
          "type": "text"
        }
      ]
    }
  }
}
~~~

Each key in **_templates** is the name of a template. The client selects the appropriate template, reads method and properties, and then sends the data to the corresponding target. If the template does not declare its own target, the client uses the URI of the link to which the affordance is attached.

### 4.1. Template Attributes

| Attribute | Meaning |
|---|---|
| method | HTTP method to use when submitting the action, such as post, put, patch, or delete |
| contentType | Media type of the request body sent to the server |
| target | Target URI if different from the URI of the link holding the affordance |
| title | Human-friendly title for display to the user |
| properties | List of fields the client can send |

**method** is the core component telling the client how to send the request. For example, a template for full resource replacement might use put; a template for partial update might use patch.

**contentType** indicates the request body format. Spring HATEOAS can infer this value from the consumes attribute on the controller mapping or from affordance configuration. If omitted, per HAL-FORMS rules the client treats it as application/json by default.

**target** is only needed when the action submits to a URI different from the link the template is attached to. For example, a POST affordance to create a resource may be attached to a collection's self link; if the creation endpoint has a distinct URI, target specifies where to send the request.

### 4.2. Property Attributes

Each element in properties describes an input field:

| Attribute | Meaning |
|---|---|
| name | Property name in the outgoing data |
| prompt | Human-friendly label for the user |
| type | Input type the client can use, such as text, email, date |
| required | Indicates whether the field is required |
| readOnly | Indicates that the field is read-only |
| regex | Regular expression for format validation |
| min, max | Numeric value bounds |
| minLength, maxLength | String length bounds |
| placeholder | Hint for format or sample value |
| options | List of choices or link to an options source |

Not every response contains all attributes. HAL-FORMS defines default values; for instance, required defaults to false and may be omitted from JSON. Clients should interpret absent attributes according to the specification rather than assuming every field is explicitly spelled out.

For PATCH templates, properties are typically treated as optional because the action only sends the fields being changed. Spring HATEOAS handles PATCH metadata in this way as well.

## 5. Enabling HAL-FORMS Support in Spring HATEOAS

Spring HATEOAS supports HAL-FORMS through hypermedia configuration. In a Spring MVC application, you can enable it as follows:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(
    type = EnableHypermediaSupport.HypermediaType.HAL_FORMS
)
public class HypermediaConfiguration {
}
~~~

This configuration registers the infrastructure needed to serialize representation models as HAL-FORMS and convert affordances into template metadata.

In a Spring Boot application, check existing auto-configuration and hypermedia configuration before adding manual configuration. Avoid registering duplicate converters or Jackson modules.

Spring HATEOAS provides a HAL-FORMS converter and a dedicated Jackson module. The converter checks whether the representation model has any affordances that convert into templates. If no templates are registered, the converter may fall back to returning the HAL JSON media type. Therefore, sending Accept for HAL-FORMS from the client does not guarantee the response will always have Content-Type HAL-FORMS.

This behavior is important to keep in mind when testing content negotiation: create an actual affordance if your goal is to receive a HAL-FORMS template, and then assert both Content-Type and the contents of _templates.

## 6. Affordances as the Source of Templates

HAL-FORMS does not guess all actions from links alone. Spring HATEOAS needs to know which handler methods can be invoked on a resource. That information is supplied via affordances.

An affordance associates an HTTP action with a link. From the controller mapping, Spring HATEOAS can read:

- HTTP method.
- Target URI.
- Request body type.
- Response type.
- Properties and metadata of the input data type.

Then, the HAL-FORMS media type converts the affordance metadata into templates inside _templates.

For example, an employee resource has a self link. That link can publish two actions: PUT for a full update and PATCH for a partial update.

~~~java
Link self = linkTo(
        methodOn(EmployeeController.class).one(id)
    )
    .withSelfRel()
    .andAffordance(afford(
        methodOn(EmployeeController.class).update(null, id)
    ))
    .andAffordance(afford(
        methodOn(EmployeeController.class).partiallyUpdate(null, id)
    ));
~~~

In this example:

- The call to one(id) defines the self link.
- update(null, id) references the PUT handler.
- partiallyUpdate(null, id) references the PATCH handler.
- null is a placeholder for the request body when recording the mapping; it does not cause the controller to execute the update action.

You need to import the following helpers:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

methodOn creates a proxy that records the handler method invocation. This expression is used to read mapping and metadata, not to execute the controller's business logic.

## 7. Example Controller Publishing PUT and PATCH Affordances

Suppose an employee management API has the following handlers:

~~~java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

public record EmployeeRepresentation(
    UUID id,
    String firstName,
    String lastName
) {}

@RestController
@RequestMapping("/employees")
public class EmployeeController {

    private final EmployeeService service;

    public EmployeeController(EmployeeService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public EntityModel<EmployeeRepresentation> one(
            @PathVariable UUID id) {
        Employee employee = service.findById(id);

        Link self = linkTo(
                methodOn(EmployeeController.class).one(id)
            )
            .withSelfRel()
            .andAffordance(afford(
                methodOn(EmployeeController.class).update(null, id)
            ))
            .andAffordance(afford(
                methodOn(EmployeeController.class)
                    .partiallyUpdate(null, id)
            ));

        return EntityModel.of(
            new EmployeeRepresentation(
                employee.getId(),
                employee.getFirstName(),
                employee.getLastName()
            ),
            self
        );
    }

    @PutMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> update(
            @Valid @RequestBody EmployeeInput input,
            @PathVariable UUID id) {
        service.update(id, input);
        return ResponseEntity.noContent().build();
    }

    @PatchMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> partiallyUpdate(
            @Valid @RequestBody EmployeePatchInput input,
            @PathVariable UUID id) {
        service.partiallyUpdate(id, input);
        return ResponseEntity.noContent().build();
    }
}
~~~

The self link attaches two affordances. When a client requests HAL-FORMS, the response can include two templates corresponding to the two update actions.

Abbreviated JSON example:

~~~json
{
  "id": "EMP-42",
  "firstName": "An",
  "lastName": "Nguyen",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    }
  },
  "_templates": {
    "update": {
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "required": true,
          "type": "text"
        },
        {
          "name": "lastName",
          "required": true,
          "type": "text"
        }
      ]
    },
    "partiallyUpdate": {
      "method": "patch",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "type": "text"
        },
        {
          "name": "lastName",
          "type": "text"
        }
      ]
    }
  }
}
~~~

Template names depend on affordance names and configuration. When there is only one template, the key default is commonly used according to HAL-FORMS convention. When multiple affordances exist, templates are usually named after their corresponding actions. Spring HATEOAS provides the withDefaultSingleTemplate(...) configuration to adjust single-template naming behavior in versions that support this option.

## 8. Describing Input Properties with Bean Validation

Spring HATEOAS can use metadata from the request type to generate HAL-FORMS properties. Therefore, the input type should accurately describe the data the client is allowed to send.

Example:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public class EmployeeInput {

    @NotNull
    private String firstName;

    @NotNull
    private String lastName;

    @Email
    private String email;

    @Pattern(regexp = "[A-Z0-9]{6}")
    private String employeeCode;

    private String department;

    public String getFirstName() {
        return firstName;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public void setLastName(String lastName) {
        this.lastName = lastName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public void setEmployeeCode(String employeeCode) {
        this.employeeCode = employeeCode;
    }

    public String getDepartment() {
        return department;
    }

    public void setDepartment(String department) {
        this.department = department;
    }
}
~~~

EmployeePatchInput is a separate DTO for partial updates, where fields can be omitted and are not annotated with @NotNull across the board. Separating input types for PUT and PATCH ensures template metadata accurately reflects each operation's rules; server-side validation must still match partial-update semantics.

Minimal PATCH input type example:

~~~java
public class EmployeePatchInput {

    private String firstName;
    private String lastName;

    public String getFirstName() { return firstName; }
    public void setFirstName(String firstName) { this.firstName = firstName; }
    public String getLastName() { return lastName; }
    public void setLastName(String lastName) { this.lastName = lastName; }
}
~~~

Metadata that can be converted into template properties:

- @NotNull can set required to true.
- @Pattern provides regex.
- @Email helps determine the email input type.
- Java types such as String or LocalDate can be mapped to the appropriate type.
- Numeric and length constraints can be converted to min, max, minLength, or maxLength depending on supported annotations and providers.

Corresponding properties section example:

~~~json
{
  "properties": [
    {
      "name": "firstName",
      "required": true,
      "type": "text"
    },
    {
      "name": "email",
      "type": "email"
    },
    {
      "name": "employeeCode",
      "regex": "[A-Z0-9]{6}",
      "type": "text"
    }
  ]
}
~~~

HAL-FORMS metadata helps the client present inputs and assist users with data entry. It does not replace Bean Validation or business checks on the server. Incoming requests must still be validated in the controller/service before modifying data.

## 9. Read-Only Fields and Input Types

A property can be described as read-only via the readOnly attribute. Spring HATEOAS can infer this state from property structure, such as the absence of a setter. You can use a Jackson annotation to explicitly declare access permissions:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonProperty(access = JsonProperty.Access.READ_ONLY)
private UUID id;
~~~

For type, Spring HATEOAS infers it from the Java type and validation metadata. For example, String typically becomes text, LocalDate can become date, and email is recognized as email when the corresponding annotation is present.

If a custom data type requires a specific regex, you can register a pattern in HalFormsConfiguration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.forms.HalFormsConfiguration;
import org.springframework.hateoas.mediatype.hal.forms.HalFormsOptions;

@Configuration
public class HalFormsMetadataConfiguration {

    @Bean
    HalFormsConfiguration halFormsConfiguration() {
        return new HalFormsConfiguration()
            .withPattern(CreditCardNumber.class, "[0-9]{16}")
            .withOptions(
                EmployeeInput.class,
                "department",
                metadata -> HalFormsOptions.inline(
                    "ENGINEERING", "FINANCE", "OPERATIONS"
                )
            );
    }
}
~~~

In this example, a property of type CreditCardNumber will be described with the corresponding regex. Use this configuration when a data type cannot be annotated directly or when you want to centralize metadata for custom types.

## 10. Providing Choices for Properties Using options

Some fields should not allow arbitrary free-text input from clients. For instance, a shipping method must only be chosen from a server-supported list.

HAL-FORMS has an options attribute to publish choices. The configuration example in the previous section uses **HalFormsOptions.inline(...)** to include the list of values directly within the template. Combine options and custom patterns into a single HalFormsConfiguration bean to avoid multiple beans of the same type causing injection ambiguity.

Options data can be represented in the template as:

~~~json
{
  "name": "department",
  "options": {
    "inline": [
      "ENGINEERING",
      "FINANCE",
      "OPERATIONS"
    ]
  }
}
~~~

If the option list is large or changes frequently, you can use remote options to point to a resource that supplies the values:

~~~java
.withOptions(
    EmployeeInput.class,
    "department",
    metadata -> HalFormsOptions.remote("/departments")
)
~~~

The client can fetch the list of choices from that URI. Regardless of whether options are published inline or remotely, the server must still verify that the submitted value is valid and that the user is authorized to select it.

## 11. Setting Titles and Prompts with Resource Bundles

A template can have a title for the client to display to the user. A property can have a prompt and placeholder. Spring HATEOAS supports localizing these strings via a resource bundle named **rest-messages**.

Example file:

~~~properties
EmployeeInput._templates.update.title=Update employee
EmployeeInput._templates.partiallyUpdate.title=Update employee details
EmployeeInput.firstName._prompt=First name
EmployeeInput.firstName._placeholder=Enter first name
EmployeeInput.lastName._prompt=Last name
EmployeeInput.email._prompt=Email address
~~~

You can provide language-specific files, such as:

~~~text
rest-messages.properties
rest-messages_vi.properties
rest-messages_en.properties
~~~

The client sends Accept-Language to request the desired language. Spring HATEOAS uses the resource bundle to populate title, prompt, and placeholder when serializing the template.

Use clear, concise, and consistent instructional strings. Prompt is content intended for end users, whereas name is the technical property name sent in the request body.

## 12. Creating an Affordance for a POST Action on a Collection

HAL-FORMS does not only describe updates to a single resource. A collection resource can also publish a template for creating a new resource.

For example, the employees collection's self link attaches a POST affordance:

~~~java
@GetMapping
public CollectionModel<EntityModel<EmployeeRepresentation>> all() {
    var employees = service.findAll()
        .stream()
        .map(assembler::toModel)
        .toList();

    Link self = linkTo(
            methodOn(EmployeeController.class).all()
        )
        .withSelfRel()
        .andAffordance(afford(
            methodOn(EmployeeController.class).create(null)
        ));

    return CollectionModel.of(employees, self);
}

@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<?> create(
        @RequestBody EmployeeInput input) {
    Employee created = service.create(input);
    return ResponseEntity.created(
        URI.create("/employees/" + created.getId())
    ).build();
}
~~~

A client requesting HAL-FORMS from the collection resource can receive a POST template containing the properties of EmployeeInput. The client does not need to guess the request body structure from a database entity.

This is one way to publish a creation action. An API can also provide a link to a dedicated resource for a creation workflow if the workflow requires multiple steps or intermediate states.

## 13. Template target and contentType

When an affordance is attached to a link, the template usually uses the link's URI as the request destination. If the action endpoint has a different URI, HAL-FORMS can publish a target attribute.

Conceptual example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    }
  },
  "_templates": {
    "submitPayment": {
      "method": "post",
      "target": "/payments",
      "contentType": "application/json",
      "properties": [
        {
          "name": "orderId",
          "required": true,
          "type": "text"
        },
        {
          "name": "amount",
          "required": true,
          "type": "number"
        }
      ]
    }
  }
}
~~~

In this example, the template is published on the order representation, but the request goes to /payments. target tells the client that the destination URI differs from the self link.

contentType describes the body format the client needs to send. Spring HATEOAS can infer it from consumes in @PostMapping, @PutMapping, or @RequestMapping. If the endpoint accepts JSON, declare consumes explicitly so the template metadata accurately reflects the request contract.

The client must follow the method, target, and contentType published by the template. The server still processes the request according to its actual mapping and returns the appropriate status.

## 14. Client Workflow Using HAL-FORMS

A client can interact with the API in the following sequence:

~~~text
GET resource
    |
    | Accept: application/prs.hal-forms+json
    v
Read HAL-FORMS document
    |
    +-- Read resource data
    |
    +-- Find relation in _links
    |
    +-- Choose template in _templates
             |
             +-- Read method
             +-- Read target or link href
             +-- Read contentType
             +-- Render properties
             |
             v
       Collect user input
             |
             v
       Submit HTTP request
             |
             v
       Handle response and follow links
~~~

The client performs these steps:

1. Send a request with Accept HAL-FORMS.
2. Read the resource data and links in _links.
3. Choose the appropriate template in _templates.
4. Build a form or input UI from properties.
5. Collect values according to each property's name.
6. Send the request to target or the associated href, using the published method and contentType.
7. Handle the response and continue navigating along new links.

A client may not fully support all options or type attributes. Per the specification, a client can ignore metadata it does not understand and still handle properties in a basic manner. Therefore, an API should not rely on a single optional feature to guarantee business correctness.

## 15. HAL-FORMS Does Not Replace Security and Validation

A template publishes an action described by the server at response-generation time. It is neither an access permission nor a guarantee that a subsequent request will succeed.

For example, a response might publish a cancel affordance while an order is in the PROCESSING state. Before the client sends the request, the order may have transitioned to DELIVERED. The endpoint must still verify the latest state.

Similarly, required or regex on a property helps the client assist with input, but a client can send requests directly without using a form. The server still needs to:

- Authenticate the user.
- Verify permission to perform the action.
- Validate the request body with Bean Validation.
- Check business rules.
- Check resource state at processing time.
- Return appropriate HTTP status codes and error information.

HAL-FORMS helps clients understand how to use the API. Executing the action and deciding whether to allow it remain with the server.

## 16. Testing the HAL-FORMS Media Type with MockMvc

Tests should verify both content negotiation and the generated templates. For example:

~~~java
mockMvc.perform(get("/employees/{id}", employeeId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_FORMS_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.update.method")
        .value("put"))
    .andExpect(jsonPath("$._templates.partiallyUpdate.method")
        .value("patch"));
~~~

Template key names in tests must match the actual affordance names and the application's HAL-FORMS configuration. When there is only one affordance, the key may be default according to the single-template convention.

Checking properties:

~~~java
mockMvc.perform(get("/employees/{id}", employeeId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._templates.update.properties[?(@.name=='firstName')].required"
    ).value(contains(true)));
~~~

You can add checks for contentType, target, regex, type, and options if those metadata items are part of the API contract.

## 17. Testing Fallback to HAL JSON

Spring HATEOAS may fall back to HAL JSON if the representation model has no affordances that produce a template. This avoids returning a HAL-FORMS document with no useful form content.

Therefore, in addition to tests with affordances, include tests for endpoints that do not publish templates:

~~~java
mockMvc.perform(get("/employees/{id}/summary", employeeId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

This test should reflect the application's actual configuration and converters. If the contract requires every response to be HAL-FORMS, ensure representations always have at least one suitable affordance or redesign how templates are published.

Do not check only the request's Accept header. The response's Content-Type is what indicates which media type the server actually chose.

## 18. Common Pitfalls When Using HAL-FORMS

| Mistake | Consequence | Resolution |
|---|---|---|
| Using application/hal+json when the client needs templates | Response only has links, no _templates | Request application/prs.hal-forms+json |
| Assuming HAL and HAL-FORMS are the same media type | Client mishandles structure and action capabilities | Check Content-Type and support each media type |
| Creating a Link without declaring affordances | No action metadata to generate templates | Attach affordances from controller methods |
| Attaching an affordance to the wrong handler | Method, URI, or request body is misdescribed | Verify the handler's mapping and request type |
| Thinking the server automatically renders HTML forms | No client-side form UI appears | Treat _templates as metadata for the client to interpret |
| Thinking required or regex replaces validation | Direct requests can bypass metadata | Re-validate on the server |
| Omitting consumes | Template may lack the expected contentType | Declare appropriate consumes on the handler |
| Not checking converter fallback | Client requests HAL-FORMS but receives HAL JSON | Assert both Content-Type and _templates |
| Using unstable template names in tests | Tests break when affordance names or config change | Treat affordance names as part of the contract |
| Treating affordances as access permissions | Requests may still be rejected or sent without authorization | Enforce authentication and authorization at the endpoint |

## 19. Workflow for Adopting HAL-FORMS

When you want to publish action forms using Spring HATEOAS, you can follow this sequence:

1. Identify the resources and actions the client needs to perform.
2. Enable HAL-FORMS support with HypermediaType.HAL_FORMS.
3. Build a representation model with appropriate links.
4. Attach affordances to POST, PUT, PATCH, or corresponding action controller methods.
5. Use dedicated request input types to describe the fields clients need to send.
6. Add Bean Validation and type metadata to describe required, regex, type, and bounds.
7. Use HalFormsConfiguration to declare options or patterns for custom types.
8. Use rest-messages to set localized title, prompt, and placeholder values.
9. Request the application/prs.hal-forms+json media type from the client.
10. Test _templates, properties, target, method, contentType, and the actual Content-Type.
11. Keep validation, authorization, and business rules on the server when receiving requests.

HAL-FORMS adds runtime action description capabilities to hypermedia APIs. Spring HATEOAS connects affordances to controller mappings and request types to produce templates that clients can interpret. When media types, methods, targets, and property metadata are published clearly, clients can discover how to interact with resources without hardcoding the entire form structure. The server retains final control over validation, state, and security for every action.

## References

- [HAL-FORMS Specification](https://rwcbook.com/hal-forms/)
- [Spring HATEOAS Reference Documentation – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [EnableHypermediaSupport.HypermediaType API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/EnableHypermediaSupport.HypermediaType.html)
- [HalFormsConfiguration API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsConfiguration.html)
- [HalFormsOptions API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsOptions.html)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
