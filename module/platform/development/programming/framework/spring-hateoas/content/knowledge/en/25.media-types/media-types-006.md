# HAL-FORMS media type

HAL-FORMS is a hypermedia media type that extends the HAL representation with the ability to describe operations executable at runtime. In addition to resource data, links, and embedded resources, a HAL-FORMS document can contain a `_templates` section to advertise operation templates. Each template describes the HTTP method, target, content type, and properties that the client sends when performing the operation.

In Spring HATEOAS, this media type has the identifier `application/prs.hal-forms+json`. The client requests it via the HTTP `Accept` header; the server returns the representation with the corresponding `Content-Type`. Templates are generated from affordances attached to links and input model metadata. As a result, clients can discover how to create or update resources without having to infer every endpoint and request field from source code.

This lesson focuses on the HTTP and JSON level contract: media type identifier, content negotiation, document structure, meaning of `_templates`, Spring HATEOAS configuration, how controllers expose affordances, property metadata, options, internationalization, and testing the serialized representation.

After this lesson, you can:

- Recognize the `application/prs.hal-forms+json` identifier and distinguish it from `application/hal+json`.
- Distinguish the roles of `Accept`, response `Content-Type`, and `contentType` inside a template.
- Read a HAL-FORMS structure consisting of resource data, `_links`, and `_templates`.
- Explain the `method`, `target`, `contentType`, `title`, and `properties` attributes.
- Enable HAL-FORMS in Spring HATEOAS.
- Attach affordances to controller links to generate templates.
- Understand how input models and validation annotations generate property metadata.
- Configure options, prompts, placeholders, and template titles.
- Test media types, templates, and described requests using MockMvc.

## 1. The HAL-FORMS identifier

The media type identifier used by HAL-FORMS is:

~~~http
application/prs.hal-forms+json
~~~

Spring HATEOAS provides corresponding constants in `MediaTypes`:

~~~java
MediaTypes.HAL_FORMS_JSON
MediaTypes.HAL_FORMS_JSON_VALUE
~~~

`HAL_FORMS_JSON` has type `org.springframework.http.MediaType`; `HAL_FORMS_JSON_VALUE` is the corresponding string, convenient for annotations or configuration.

~~~java
import org.springframework.hateoas.MediaTypes;
~~~

Example usage in tests:

~~~java
mvc.perform(get("/customers")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_FORMS_JSON
    ));
~~~

The `+json` portion indicates the representation syntax is JSON-based. However, HAL-FORMS should not be treated merely as plain JSON with a few arbitrary extra fields. Reserved names such as `_links` and `_templates` carry semantics defined by the media type, and clients must understand those rules to navigate and submit requests properly.

### 1.1. HAL-FORMS and HAL are two distinct media types

HAL uses the identifier:

~~~http
application/hal+json
~~~

HAL-FORMS uses:

~~~http
application/prs.hal-forms+json
~~~

HAL focuses on resources, link relations, and embedded resources. HAL-FORMS retains a similar resource representation to HAL, while adding `_templates` to describe submittable operations.

Although the two media types look similar, they cannot be substituted arbitrarily. A client requesting HAL must not assume the response will contain form templates. A client requesting HAL-FORMS needs to know how to read `_templates`, identify the method and properties, and submit requests per the template.

| Capability | HAL | HAL-FORMS |
|---|---|---|
| Resource data | Yes | Yes |
| `_links` | Yes | Yes |
| `_embedded` | Yes | Yes |
| `_templates` | Not part of basic HAL structure | Yes |
| Describing operation HTTP method | Not via form template | Yes |
| Describing input properties | Not via form template | Yes |
| Client must support | HAL | HAL-FORMS |

HAL-FORMS does not replace links. Templates are typically tied to a link and extend the semantics of the operations a client can perform at that target.

## 2. Content negotiation over HTTP

The media type is selected through HTTP content negotiation. The client uses `Accept` to tell the server which kind of representation it wants to receive.

Requesting a HAL-FORMS document:

~~~http
GET /customers HTTP/1.1
Host: api.example.com
Accept: application/prs.hal-forms+json
~~~

If the server supports and selects HAL-FORMS, the response looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json
~~~

When the client requests HAL:

~~~http
GET /customers HTTP/1.1
Host: api.example.com
Accept: application/hal+json
~~~

the server can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

### 2.1. Distinguishing Accept and Content-Type

The following three places have different meanings:

| Header or property | Data direction | Meaning |
|---|---|---|
| `Accept` | Client to server | Which representation the client wants to receive |
| Response `Content-Type` | Server to client | Actual media type of the representation |
| `contentType` in `_templates` | Metadata advertised by server | Media type the client needs to send when submitting the template |

For example, a client reads a collection as HAL-FORMS while the customer-creation template requires JSON:

~~~http
GET /customers
Accept: application/prs.hal-forms+json
~~~

The response may contain:

~~~json
{
  "_templates": {
    "default": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "name",
          "required": true
        }
      ]
    }
  }
}
~~~

When submitting the template, the client sends a JSON request body:

~~~http
POST /customers
Content-Type: application/json
Accept: application/hal+json
~~~

The POST request's `Content-Type` is guided by `contentType` in the template. It is not `application/prs.hal-forms+json`, because the client is sending a customer creation payload rather than sending back the form description document.

### 2.2. Do not confuse template contentType with produces

`@RequestMapping(consumes = "...")` describes the media type the endpoint accepts as a request body. This information can be populated into the template's `contentType` property.

`produces` describes the media types the endpoint can return. The client's `Accept` participates in selecting the response representation. These two mechanisms serve distinct roles:

~~~java
@PostMapping(
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaTypes.HAL_JSON_VALUE
)
public EntityModel<CustomerRepresentation> create(
        @RequestBody CreateCustomerRequest request) {
    // ...
}
~~~

Imports for the example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
~~~

In the example, JSON is the request body format. HAL JSON is the response format advertised by the endpoint. Another GET request can ask for a HAL-FORMS representation to discover the POST template.

## 3. Structure of a HAL-FORMS document

A HAL-FORMS document can contain three groups of components:

1. Data properties of the resource.
2. `_links` containing link relations and hrefs.
3. `_templates` containing operation templates.

Example:

~~~json
{
  "id": "42",
  "firstName": "Frodo",
  "lastName": "Baggins",
  "role": "ring bearer",
  "_links": {
    "self": {
      "href": "https://api.example.com/employees/42"
    },
    "employees": {
      "href": "https://api.example.com/employees"
    }
  },
  "_templates": {
    "default": {
      "method": "put",
      "properties": [
        {
          "name": "firstName",
          "required": true
        },
        {
          "name": "lastName",
          "required": true
        },
        {
          "name": "role",
          "required": true
        }
      ]
    },
    "partiallyUpdateEmployee": {
      "method": "patch",
      "properties": [
        {
          "name": "firstName"
        },
        {
          "name": "lastName"
        },
        {
          "name": "role"
        }
      ]
    }
  }
}
~~~

In this document:

- Top-level data describes the current employee.
- `self` points to the employee.
- `employees` points to the collection.
- `default` describes the PUT operation replacing the employee.
- `partiallyUpdateEmployee` describes the PATCH operation.

The client can use the current data to prefill fields, use `self` as the target when a template specifies no separate target, and send the request using the described method.

### 3.1. _links retains HAL semantics

HAL-FORMS does not remove link relations. `_links` remains the place to advertise navigational relationships between the current resource and related resources.

Example:

~~~json
"_links": {
  "self": {
    "href": "/employees/42"
  },
  "employees": {
    "href": "/employees"
  }
}
~~~

The `self` link can carry PUT and PATCH affordances. The `employees` link can carry a POST affordance to create a new employee. Clients should read relations and hrefs rather than assembling URLs from IDs or controller names.

### 3.2. _templates is a map keyed by operation name

`_templates` is a JSON object in which each key is a template name and the value is the form description.

If there is only one template, the name used is `default` per HAL-FORMS convention. When multiple affordances exist, templates can be named after the affordance name or the target method name. You can assign explicit names when building affordances so clients have a stable identifier.

Example:

~~~json
"_templates": {
  "default": {
    "method": "post",
    "properties": []
  },
  "cancelOrder": {
    "method": "post",
    "properties": []
  }
}
~~~

A template name is neither an HTTP method nor a link relation. It identifies an operation template within the document.

## 4. Template properties

A HAL-FORMS template can contain the following properties:

| Property | Meaning |
|---|---|
| `method` | HTTP method used when submitting the template |
| `target` | URI receiving the request |
| `contentType` | Media type of the request body |
| `title` | Display title for the template |
| `properties` | List of fields the client sends |

### 4.1. method

`method` indicates which HTTP method the client needs to use when performing the operation.

Example:

~~~json
{
  "method": "put",
  "properties": []
}
~~~

This value is usually inferred from the controller method mapping, such as `@PostMapping`, `@PutMapping`, `@PatchMapping`, or `@DeleteMapping`.

Clients should not replace the method with another value because doing so can alter operation semantics and fail to match the endpoint.

### 4.2. target

`target` indicates the URI to which the client sends the form. If the affordance's target matches the link to which the affordance is attached, this property can be omitted. In that case, the client uses the link's href.

If the affordance points to a different URI, `target` is included in the template to specify the submission address.

Example:

~~~json
{
  "method": "post",
  "target": "/orders/42/cancellation",
  "properties": []
}
~~~

This allows an order representation to advertise a cancellation operation at a separate endpoint while the order's `self` link still points to `/orders/42`.

### 4.3. contentType

`contentType` indicates the media type the server expects in the request body when the client submits the template.

This property is included when the controller method declares `consumes`, or when the input media type is explicitly configured while building the affordance.

Example:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public EntityModel<CustomerRepresentation> create(
        @RequestBody CreateCustomerRequest request) {
    // ...
}
~~~

A template generated from this method may contain:

~~~json
{
  "method": "post",
  "contentType": "application/json"
}
~~~

If the endpoint does not declare `consumes` and the affordance does not configure an explicit input media type, the template may omit the `contentType` property. The client must then follow the endpoint contract or other advertised metadata.

### 4.4. title

`title` is a user-friendly name that the client can display when rendering a UI. The value can be declared through the `rest-messages` resource bundle.

Example:

~~~json
{
  "title": "Create customer",
  "method": "post",
  "properties": []
}
~~~

Title does not replace the template name. The template name is the key in `_templates`; title is a human-facing label.

### 4.5. properties

`properties` is the list of fields the client can send when submitting the template. Each element describes a property of the input model.

Example:

~~~json
{
  "properties": [
    {
      "name": "email",
      "required": true,
      "type": "email"
    },
    {
      "name": "displayName",
      "required": true,
      "type": "text"
    }
  ]
}
~~~

Property names must match the request contract accepted by the endpoint. Clients use this metadata to construct outgoing data. The server must still validate requests independently.

## 5. Property metadata

Spring HATEOAS can generate property metadata from Java types, validation annotations, Jackson annotations, and HAL-FORMS configuration.

Common attributes:

| Metadata | Meaning | Possible source in Spring HATEOAS |
|---|---|---|
| `name` | Property name | Input model property name |
| `readOnly` | Read-only field | No setter or Jackson `READ_ONLY` |
| `regex` | Format pattern | `@Pattern` |
| `required` | Required field | `@NotNull` |
| `min`, `max` | Value bounds | `@Size`, `@Range`, `@Min`, `@Max`, `@DecimalMin`, `@DecimalMax` |
| `minLength`, `maxLength` | String length bounds | Hibernate Validator `@Length` |
| `options` | List of choices | `HalFormsConfiguration` |
| `prompt` | Label or guidance | `rest-messages` resource bundle |
| `placeholder` | Format example | `rest-messages` resource bundle |
| `type` | Input control type | `@InputType`, validation annotation, or Java type |

Some attributes have default values per the specification and are omitted during serialization. For instance, `required` defaults to `false`; Spring HATEOAS does not need to emit `required: false` on every property. For PATCH templates, properties are treated as optional per template interpretation rules.

### 5.1. readOnly

`readOnly` indicates the property should not be sent by the client as an editable value. Spring HATEOAS can detect properties without setters. Jackson's `@JsonProperty(access = JsonProperty.Access.READ_ONLY)` can be used to mark this explicitly.

Example:

~~~java
public class CustomerInput {

    private UUID id;
    private String name;

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Imports:

~~~java
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonProperty;
~~~

Do not include server-managed fields such as ID, creation timestamp, or internal status in a request model merely to show them in a form. It is better to separate the input model from the response representation.

### 5.2. required and validation

Spring HATEOAS can infer `required` from `@NotNull`.

~~~java
public class CreateCustomerRequest {

    @NotNull
    private String name;

    @NotNull
    @Email
    private String email;

    // getters and setters
}
~~~

Validation imports:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotNull;
~~~

The template can describe:

~~~json
{
  "name": "email",
  "required": true,
  "type": "email"
}
~~~

Metadata helps clients perform preliminary checks before sending requests. It does not replace Bean Validation, authorization checks, or business rules on the server.

### 5.3. regex and bounds

`@Pattern` can provide `regex`:

~~~java
@Pattern(regexp = "[A-Z]{2}[0-9]{6}")
private String customerCode;
~~~

Import:

~~~java
import jakarta.validation.constraints.Pattern;
~~~

Numeric or size bounds can be inferred from corresponding validation annotations. Examples include `@Min`, `@Max`, `@DecimalMin`, `@DecimalMax`, `@Size`, or Hibernate Validator's `@Range`.

For strings, Hibernate Validator's `@Length` can provide `minLength` and `maxLength`. Check the actual serialized metadata for the validation provider version your application uses.

### 5.4. type and @InputType

The input type can be inferred from the Java type or validation annotations. For example, `String` usually becomes `text`, `LocalDate` can become `date`, and `@Email` can be interpreted as type `email`.

When you need to explicitly specify the control type, use `@InputType`:

~~~java
@InputType("email")
private String email;
~~~

Import:

~~~java
import org.springframework.hateoas.InputType;
~~~

`@InputType` allows overriding the automatically inferred type. This value guides the client on how to render the input; it does not alter the Java type and does not replace validation.

## 6. Generating templates from controller affordances

In Spring HATEOAS, HAL-FORMS templates are usually created from affordances attached to links. An affordance describes an operation supported by an endpoint. When serialized with HAL-FORMS, the affordance is transformed into a template.

Example customer management controller:

~~~java
@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;
    private final CustomerModelAssembler assembler;

    public CustomerController(
            CustomerService service,
            CustomerModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<CustomerRepresentation>> all() {

        var customers = service.findAll().stream()
            .map(assembler::toModel)
            .toList();

        Link self = linkTo(methodOn(CustomerController.class).all())
            .withSelfRel()
            .andAffordance(
                afford(methodOn(CustomerController.class).create(null))
            );

        return CollectionModel.of(customers, self);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public EntityModel<CustomerRepresentation> create(
            @Valid @RequestBody CreateCustomerRequest request) {

        return assembler.toModel(service.create(request));
    }
}
~~~

In the example:

- `GET /customers` returns the collection.
- The collection's self link is built from the `all()` mapping.
- `andAffordance(...)` attaches the create-customer operation to the self link.
- `create(...)` is mapped with POST.
- `@RequestBody` informs Spring HATEOAS of the input model type.
- `consumes` supplies the media type of the request body.

The call `methodOn(...).create(null)` only describes the controller method to the link builder; it does not execute customer creation logic.

Key imports:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 6.1. Separating input models from response models

The input model defines the data the client is permitted to send:

~~~java
public class CreateCustomerRequest {

    @NotNull
    @Size(min = 2, max = 80)
    private String name;

    @NotNull
    @Email
    private String email;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

The response representation can have a different structure:

~~~java
public record CustomerRepresentation(
    UUID id,
    String name,
    String email,
    String status
) {}
~~~

Validation and identifier imports:

~~~java
import java.util.UUID;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
~~~

Separating the two types ensures templates only expose valid request fields. Server-managed IDs and statuses do not need to appear in the creation form.

### 6.2. A single link can carry multiple affordances

An employee representation can attach PUT and PATCH to its self link:

~~~java
Link self = linkTo(
    methodOn(EmployeeController.class).one(id)
).withSelfRel()
 .andAffordance(
    afford(methodOn(EmployeeController.class).update(null, id))
 )
 .andAffordance(
    afford(methodOn(EmployeeController.class).partiallyUpdate(null, id))
 );
~~~

When returning HAL-FORMS, each affordance can become a separate template. The client can pick the PUT template to replace the resource or PATCH for a partial update.

If stable operation names are needed, specify affordance names explicitly during construction rather than relying entirely on Java method names.

## 7. Configuring HAL-FORMS in Spring HATEOAS

With Spring MVC, enable HAL-FORMS using `@EnableHypermediaSupport`:

~~~java
@Configuration
@EnableHypermediaSupport(
    type = EnableHypermediaSupport.HypermediaType.HAL_FORMS
)
public class HypermediaConfiguration {
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
~~~

This annotation registers the infrastructure needed to serialize representation models in the selected media type, including the corresponding Jackson modules and link discovery support when required dependencies are on the classpath.

In a Spring Boot application, inspect existing hypermedia configuration before adding another configuration class. Avoid duplicate registration of unnecessary converters or modules.

### 7.1. MediaTypes and converters

Spring HATEOAS includes related components:

- `MediaTypes.HAL_FORMS_JSON` and `HAL_FORMS_JSON_VALUE`: media type identifiers.
- `HalFormsJacksonModule`: serializes and deserializes HAL-FORMS elements.
- `HalFormsHttpMessageConverter`: HTTP converter for HAL-FORMS.
- `HalFormsLinkDiscoverer`: finds links in HAL-FORMS documents.
- `HalFormsConfiguration`: customizes metadata and options.

The HAL-FORMS converter inspects the returned representation. If no templates are registered, it may switch the rendered media type back to HAL JSON. Therefore, merely enabling HAL-FORMS or sending HAL-FORMS `Accept` does not guarantee every response will contain `_templates`; the representation must have affordances to generate templates.

### 7.2. Do not force produces if you want content negotiation

If you want an endpoint to support multiple representation formats, let `Accept` participate in selecting the media type. Fixing `produces` to a single media type can prevent clients from requesting other formats.

HAL-FORMS client example:

~~~http
GET /customers
Accept: application/prs.hal-forms+json
~~~

HAL client:

~~~http
GET /customers
Accept: application/hal+json
~~~

Converter configuration and hypermedia support determine which representations can be returned.

## 8. Options for properties

A property with a set of valid values can advertise `options`. For example, an order allows only two shipping methods: STANDARD and EXPRESS.

Configuration:

~~~java
@Configuration
public class HalFormsOptionsConfiguration {

    @Bean
    HalFormsConfiguration halFormsConfiguration() {

        HalFormsConfiguration configuration =
            new HalFormsConfiguration();

        configuration.withOptions(
            CreateOrderRequest.class,
            "shippingMethod",
            metadata -> HalFormsOptions.inline("STANDARD", "EXPRESS")
        );

        return configuration;
    }
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.forms.HalFormsConfiguration;
import org.springframework.hateoas.mediatype.hal.forms.HalFormsOptions;
~~~

Inline options can serialize into a structure like:

~~~json
{
  "name": "shippingMethod",
  "type": "text",
  "options": {
    "inline": [
      "STANDARD",
      "EXPRESS"
    ]
  }
}
~~~

### 8.1. Options from a remote resource

When the list of choices changes dynamically with data, you can reference a resource containing the options:

~~~java
configuration.withOptions(
    CreateOrderRequest.class,
    "shippingMethod",
    metadata -> HalFormsOptions.remote(
        Link.of("/shipping-methods")
    )
);
~~~

Import:

~~~java
import org.springframework.hateoas.Link;
~~~

Clients can read the options source to obtain the list of values and labels. The data structure of the options resource should follow conventions supported by HAL-FORMS clients.

Options help clients display valid choices, yet the server must still verify that the submitted value is valid in the current request context.

## 9. Internationalizing title, prompt, and placeholder

Several HAL-FORMS attributes are designed for user-facing display. Spring HATEOAS supports the `rest-messages` resource bundle to define and internationalize these values.

### 9.1. Template title

A title can be set for templates by key:

~~~properties
_templates.default.title=Create customer
_templates.createCustomer.title=Create customer
~~~

If there is only one template, the template name is `default`. If there are multiple templates, keys can use the affordance name. Keys matching the affordance name take precedence.

### 9.2. Property prompt and placeholder

Example:

~~~properties
CreateCustomerRequest.name._prompt=Customer name
CreateCustomerRequest.email._prompt=Email address
CreateCustomerRequest.email._placeholder=name@example.com
~~~

`_prompt` provides a label or instruction for the field; `_placeholder` provides a format example. Keys can be defined globally, by simple type name, or by fully qualified type name.

If the request includes `Accept-Language`, Spring can select messages according to the configured locale. When caching responses by language, account for this header so you do not return the wrong locale's prompt or title.

## 10. Client-server interaction flow

A HAL-FORMS client typically follows these steps:

1. Send GET with `Accept: application/prs.hal-forms+json`.
2. Read resource data and `_links`.
3. Read `_templates` to locate the appropriate operation.
4. Select a template by name or UI context.
5. Determine the target from the `target` attribute; if absent, use the href of the link carrying the affordance.
6. Build input data according to `properties`, `required`, `type`, `options`, and other constraints.
7. Send the request using the described `method` and `contentType`.
8. Read the new response and continue navigating via advertised links.

Example HTTP sequence:

~~~http
GET /customers HTTP/1.1
Accept: application/prs.hal-forms+json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json
~~~

The client picks the `default` template, fills in data, and sends:

~~~http
POST /customers HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "name": "Nguyễn An",
  "email": "an@example.com"
}
~~~

The server processes the request through its controller, validation, and business rules. The response can return the newly created resource along with its self link.

### 10.1. Templates are not HTML forms

HAL-FORMS describes operations and properties. It does not contain page layout, colors, field group ordering, or JavaScript code. Clients can render HTML forms from metadata, but that is the client's responsibility.

Clients must also be able to send the described HTTP method. Plain HTML forms only support GET and POST; PUT, PATCH, or DELETE typically require JavaScript or an HTTP client.

### 10.2. Templates do not grant permissions

The server can advertise an affordance only when the operation is available for the current resource state or user. That helps the client display only actionable operations.

However, hiding a template does not secure an endpoint. Clients can still send requests directly. The server must always enforce authorization, validate data, and apply business rules upon receiving requests.

## 11. Testing the HAL-FORMS media type

Tests should verify both HTTP headers and template content.

Example:

~~~java
@WebMvcTest(CustomerController.class)
@Import({
    CustomerModelAssembler.class,
    HypermediaConfiguration.class
})
class CustomerControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    CustomerService service;

    @Test
    void returnsHalFormsWithCreateTemplate() throws Exception {

        given(service.findAll()).willReturn(List.of());

        mvc.perform(get("/customers")
                .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_FORMS_JSON
            ))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/customers")))
            .andExpect(jsonPath("$._templates.default.method")
                .value("post"))
            .andExpect(jsonPath("$._templates.default.contentType")
                .value("application/json"))
            .andExpect(jsonPath("$._templates.default.properties").isArray());
    }
}
~~~

The example assumes the controller exposes the POST affordance as in section 6. Depending on the Spring Boot version, `@MockitoBean` may be used instead of `@MockBean`.

Common imports:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

### 11.1. Testing HAL and HAL-FORMS separately

If the endpoint supports both media types, test HAL:

~~~java
mvc.perform(get("/customers")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates").doesNotExist());
~~~

Test HAL-FORMS:

~~~java
mvc.perform(get("/customers")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_FORMS_JSON
    ))
    .andExpect(jsonPath("$._templates.default.method").exists());
~~~

If the representation has no affordances, the HAL-FORMS converter may fall back to HAL JSON. Therefore, tests must prepare a model that actually contains affordances and check both `Content-Type` and `_templates`.

### 11.2. Testing the described request

A template only describes an operation. Separately test the endpoint receiving the request:

~~~java
mvc.perform(post("/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaTypes.HAL_JSON)
        .content("""
            {
              "name": "Nguyễn An",
              "email": "an@example.com"
            }
            """))
    .andExpect(status().isCreated());
~~~

This test confirms the endpoint handles the actual request. The HAL-FORMS test confirms the template accurately describes the endpoint. Both parts should be tested independently to avoid situations where a template advertises the wrong method or fields.

## 12. Caching and compatibility

A URI can return HAL or HAL-FORMS depending on the `Accept` header. If titles and prompts are internationalized, the response also depends on `Accept-Language`.

When using shared caches, ensure representation variants are distinguished by the relevant headers. For responses varying by `Accept`, configure caching and `Vary` properly so caches do not serve HAL to a client requesting HAL-FORMS or vice versa. If responses vary by locale, also account for `Accept-Language`.

Templates are part of the API contract. The following changes can affect clients:

- Renaming a template.
- Renaming a property.
- Changing the HTTP method or target.
- Changing the request content type.
- Changing `required`, `type`, `options`, or field constraints.
- Removing an affordance clients rely on.

Test critical templates just as you test response bodies, and manage compatibility changes as with any public API contract.

## 13. Common mistakes when working with HAL-FORMS

| Mistake | Consequence | Remedy |
|---|---|---|
| Using `application/hal+json` while expecting `_templates` | Client does not receive form metadata | Request `application/prs.hal-forms+json` |
| Thinking HAL and HAL-FORMS are interchangeable | Client misinterprets the representation | Handle the two media types separately |
| Confusing `contentType` in a template with response Content-Type | Client sends body in the wrong format | Distinguish response media type from request body media type |
| Not attaching affordances to links | No templates to serialize | Use `andAffordance(...)` or the corresponding affordance API |
| Using a response DTO as an input model | Form exposes server-managed fields | Create a dedicated request DTO |
| Thinking `required` replaces validation | Invalid requests can still reach the server | Validate on the server |
| Treating templates as HTML | Client does not know how to build UI | Build a HAL-FORMS-aware client |
| Assuming the converter always returns HAL-FORMS | May receive HAL when there are no templates | Verify affordances and `Content-Type` |
| Ignoring `Accept-Language` in cache | Prompts or titles have the wrong locale | Cache by locale |
| Hiding affordances to secure an endpoint | Direct requests can still be sent | Enforce authorization on the server |

## 14. Workflow for adopting HAL-FORMS

When adding HAL-FORMS to a Spring HATEOAS API, you can follow this sequence:

1. Identify clients that need HAL-FORMS and support this media type.
2. Enable `HypermediaType.HAL_FORMS` in configuration.
3. Create a separate request DTO for each operation that accepts data.
4. Declare mappings and `consumes` matching the request body.
5. Attach controller method affordances to appropriate links.
6. Add validation annotations or `@InputType` for properties to describe.
7. Configure options, prompts, placeholders, and titles if needed.
8. Request the representation with `Accept: application/prs.hal-forms+json`.
9. Verify `Content-Type`, `_links`, and `_templates` in the response.
10. Test actual requests, permissions, and validation on the server.
11. Verify caching behavior for `Accept` and `Accept-Language`.
12. Manage template changes as API contract changes.

## 15. Conclusion

HAL-FORMS is the `application/prs.hal-forms+json` media type, extending the HAL representation with `_templates`. Templates describe the HTTP method, target, content type, and properties the client submits. Spring HATEOAS generates templates from affordances attached to links and input model metadata, then serializes them via HAL-FORMS infrastructure when clients request the appropriate media type.

Distinguish the client's `Accept`, the response representation's `Content-Type`, and `contentType` within a template. HAL-FORMS still uses `_links` for navigation; `_templates` adds operation descriptions. Metadata helps clients prepare requests but does not replace UI rendering, validation, or authorization. When content negotiation is properly configured, affordances are clearly declared, and both templates and actual requests are tested, the API can offer a much more discoverable hypermedia contract.

## References

- [Spring HATEOAS Reference — HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): media type identifier, configuration, document structure, and templates.
- [Spring HATEOAS Reference — Defining HAL-FORMS metadata](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms.metadata): template, property, options metadata, and internationalization.
- [Spring HATEOAS API — MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html): `HAL_FORMS_JSON` and `HAL_FORMS_JSON_VALUE` constants.
- [Spring HATEOAS API — HalFormsOptions](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsOptions.html): inline and remote options.
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/): media type structure and `_templates`.
