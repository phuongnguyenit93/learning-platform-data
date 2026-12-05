# Prompt and type

## Objectives

HAL-FORMS describes the actions a client can perform and the data fields required when performing an action. Each property in a template has a machine-readable name, but user interfaces usually also need a human-friendly label and a hint for the appropriate control type.

Two key attributes are:

- **prompt**: a human-readable label when displaying the input field, such as "Full name".
- **type**: the input type a client can use to render the field, such as text, email, date, or tel.

Spring HATEOAS can infer type from the Java type or validation annotations, lets you override it with @InputType, and looks up prompt from the rest-messages resource bundle. This allows the server to describe forms with clear labels tailored to the data the endpoint expects.

After this lesson, you can:

- Distinguish name, prompt, placeholder, and type in HAL-FORMS.
- Understand how Spring HATEOAS derives type from Java types and validation annotations.
- Override the input type with @InputType.
- Define prompt and placeholder via rest-messages.properties.
- Localize prompts according to the request locale.
- Test prompt and type inside _templates.

## Prompt and type in a Property

In HAL-FORMS, templates live inside _templates. Each element of properties describes a value the client can send when performing an action:

~~~json
{
  "_templates": {
    "default": {
      "title": "Create customer",
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "prompt": "First name",
          "type": "text",
          "required": true
        },
        {
          "name": "birthdate",
          "prompt": "Date of birth",
          "type": "date",
          "required": true
        },
        {
          "name": "email",
          "prompt": "Email address",
          "type": "email",
          "required": true
        },
        {
          "name": "phone",
          "prompt": "Phone number",
          "placeholder": "+84 912 345 678",
          "type": "tel"
        }
      ]
    }
  }
}
~~~

Each attribute serves a distinct role:

| Attribute | Role | Example |
|---|---|---|
| name | Property name so the client sends data to the exact field the server expects. | firstName |
| prompt | Human-readable label displayed next to the input field. | First name |
| placeholder | Short hint inside the field, usually a format example. | +84 912 345 678 |
| type | Hint for the input or control type the client should render. | text, email, date, tel |
| required | Indicates whether the property is required in the template. | true |

name serves the data contract between client and server; prompt serves the user. Do not rename a property just to get a nicer display label. Keep name stable and use prompt to phrase it in the UI language.

prompt is optional according to HAL-FORMS. If prompt is absent, the client can fall back to using name as the default label. Spring HATEOAS only includes prompt in the response when corresponding metadata is available, such as a value configured in a resource bundle.

placeholder does not replace prompt. A placeholder is only a format hint or example; it should not be the field's sole label because some UIs hide the placeholder once the user starts typing.

## How Does Spring HATEOAS Generate type?

The type attribute describes the input type following HTML semantics. Spring HATEOAS can infer this value from:

1. The @InputType annotation declared directly on the property.
2. Validation annotations such as @Email.
3. The property's Java type, such as String, LocalDate, or numeric types.

Common examples of inferred results:

| Property declaration | Generated type |
|---|---|
| String firstName | text |
| LocalDate birthdate | date |
| Integer quantity | number |
| @Email String email | email |
| @InputType("tel") String phone | tel |

Spring HATEOAS supports input types such as text, email, date, number, tel, url, password, checkbox, radio, textarea, time, and file. These are hints for the client when building a UI; the client may choose another presentation if the platform does not support a specific input type.

### Using Java Types and Validation Annotations

Define a dedicated input representation for requests rather than using persistence entities directly. For example:

~~~java
import java.time.LocalDate;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public class CustomerInput {

    @NotNull
    private String firstName;

    private LocalDate birthdate;

    @Email
    private String email;

    @Pattern(regexp = "^[0-9+ -]{8,20}$")
    private String phone;

    // Constructors, getters, and setters.
}
~~~

From this model, Spring HATEOAS can infer:

- firstName is a text input; @NotNull can mark the property as required.
- birthdate is a date input because its Java type is LocalDate.
- email is an email input thanks to @Email.
- phone is a text input based on String; @Pattern is expressed via regex metadata.

Validation annotations supply information about valid data, not only for UI rendering. For instance, @Email both helps infer the email input type and acts as a validation constraint when the server checks the request. However, clients can ignore metadata; the server must still execute validation upon receiving data.

### Overriding type with @InputType

When the Java type is not enough to infer the desired input, use @InputType to declare the input type explicitly:

~~~java
import org.springframework.hateoas.InputType;

public class CustomerInput {

    private String firstName;

    @InputType("tel")
    private String phone;

    // Getters and setters.
}
~~~

phone remains a String in Java, but HAL-FORMS can publish type: tel so the client picks a telephone input control. @InputType can be placed on a field or getter. This annotation overrides the type inferred from the property type or validation annotations.

Only use type values whose semantics make sense for the client. For example, do not assign number to a phone number just because the data contains digits; a phone number can contain a plus sign, spaces, or leading zeros and is not a quantity used for arithmetic.

## Defining prompt with rest-messages

Spring HATEOAS uses the rest-messages resource bundle to look up display strings in HAL-FORMS. To define a prompt, append the ._prompt suffix to the property name.

Example rest-messages.properties file:

~~~properties
CustomerInput.firstName._prompt=First name
CustomerInput.birthdate._prompt=Date of birth
CustomerInput.email._prompt=Email address
CustomerInput.phone._prompt=Phone number
~~~

Keys can be declared at different scopes:

~~~properties
# Applies to properties named firstName across all types.
firstName._prompt=First name

# Applies to the firstName property in types named CustomerInput.
CustomerInput.firstName._prompt=Customer first name

# Applies to the exact fully qualified type com.example.api.CustomerInput.
com.example.api.CustomerInput.firstName._prompt=Customer's legal name
~~~

Global scope is helpful when a property carries the same label across many models. Scoping by class name or fully qualified name lets you assign distinct labels when the same property name has different meanings in different models.

You do not need to add prompt fields to your DTO just for UI purposes. Prompts are resolved from the resource bundle and inserted into HAL-FORMS metadata when the representation is serialized.

## Placeholders Are Also Configured via the Resource Bundle

Placeholders use the ._placeholder suffix:

~~~properties
CustomerInput.phone._prompt=Phone number
CustomerInput.phone._placeholder=+84 912 345 678
CustomerInput.email._prompt=Email address
CustomerInput.email._placeholder=name@example.com
~~~

Example serialized property:

~~~json
{
  "name": "phone",
  "prompt": "Phone number",
  "placeholder": "+84 912 345 678",
  "type": "tel"
}
~~~

Prompts should be concise and describe what data to enter. Placeholders should illustrate the format or provide a sample value. Never put real personal data into a placeholder.

## Localizing Prompts by Locale

Prompts and placeholders are user-facing text, so they can be localized using locale-specific resource bundles. For example:

rest-messages.properties:

~~~properties
CustomerInput.firstName._prompt=First name
CustomerInput.birthdate._prompt=Date of birth
CustomerInput.email._prompt=Email address
CustomerInput.phone._prompt=Phone number
CustomerInput.phone._placeholder=+1 555 010 2000
~~~

rest-messages_vi.properties:

~~~properties
CustomerInput.firstName._prompt=Họ và tên
CustomerInput.birthdate._prompt=Ngày sinh
CustomerInput.email._prompt=Địa chỉ email
CustomerInput.phone._prompt=Số điện thoại
CustomerInput.phone._placeholder=+84 912 345 678
~~~

The client sends Accept-Language to request a locale:

~~~http
GET /api/customers
Accept: application/prs.hal-forms+json
Accept-Language: vi
~~~

Spring HATEOAS uses Spring's resource bundle mechanism to resolve strings according to the current locale. When a matching translation exists, the prompt and placeholder in the response use the selected language. If no translation matches, the resource bundle falls back to default values in rest-messages.properties.

A property's prompt differs from a template's title:

- _templates.default.title sets the title for the entire form, such as "Create customer".
- CustomerInput.firstName._prompt sets the label for a single field, such as "First name".
- CustomerInput.firstName._placeholder sets the hint inside the field.

When a template is the sole affordance, its name in HAL-FORMS is default. When there are multiple affordances, template names are typically inferred from method names or configured affordance names. Use the exact template name when configuring title; property prompts are still resolved by input type.

## Combining prompt and type with Affordances

For Spring HATEOAS to generate property metadata, the input model must be declared as the request body type of the controller method referenced by an affordance. For example:

~~~java
import jakarta.validation.Valid;

import org.springframework.http.MediaType;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
class CustomerController {

    @GetMapping("/api/customers")
    CollectionModel<EntityModel<CustomerSummary>> findAll() {
        CollectionModel<EntityModel<CustomerSummary>> model =
                loadCustomers();

        model.add(linkTo(methodOn(CustomerController.class)
                .findAll())
                .withSelfRel()
                .andAffordance(afford(methodOn(CustomerController.class)
                        .create(null))));

        return model;
    }

    @PostMapping(
            path = "/api/customers",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<CustomerSummary> create(
            @Valid @RequestBody CustomerInput input) {
        // Validate input, create customer, and return representation.
        return null;
    }
}
~~~

The controller publishes a POST affordance on the collection's self link. Spring HATEOAS inspects the CustomerInput type, validation annotations, and @InputType metadata to build properties in the template. Because the mapping specifies consumes = application/json, the template can publish the corresponding contentType.

Enable HAL-FORMS via configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
~~~

The client requests the application/prs.hal-forms+json media type to receive _templates. HAL JSON and HAL-FORMS are two distinct media types; do not assume a client that only supports HAL JSON will display prompt or type.

## Testing prompt and type

MockMvc can verify the metadata published by the server. Assuming the property order in the input model is firstName, birthdate, email, phone:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/customers")
                .header("Accept-Language", "vi")
                .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._templates.default.properties[0].name")
                .value("firstName"))
        .andExpect(jsonPath("$._templates.default.properties[0].prompt")
                .value("Họ và tên"))
        .andExpect(jsonPath("$._templates.default.properties[1].type")
                .value("date"))
        .andExpect(jsonPath("$._templates.default.properties[2].type")
                .value("email"))
        .andExpect(jsonPath("$._templates.default.properties[3].type")
                .value("tel"))
        .andExpect(jsonPath("$._templates.default.properties[3].placeholder")
                .value("+84 912 345 678"));
~~~

This example uses array indices for illustration; in real application tests, locate properties by name to avoid depending on declaration order. If there are multiple templates, replace default with the actual template name.

You should test these cases:

- Prompts appear in the right language when Accept-Language is sent.
- Placeholders are not mistakenly used as prompts.
- String, LocalDate, and numeric types produce the expected type.
- @Email produces type email and @InputType overrides the type as configured.
- @NotNull and validation annotations produce appropriate constraint metadata.
- PATCH templates do not mark all properties as required.
- When a translation is missing, the default resource bundle is used.

## Common Pitfalls

- **Using prompt instead of name:** prompt is for users; name is the property key in the payload. Keep name stable and localize prompt.
- **Using placeholder as the sole label:** placeholders can disappear when typing; provide a separate prompt.
- **Assuming type performs validation:** type: email suggests an email input but does not replace @Email and server-side validation.
- **Relying on Java types for every input control:** String defaults to text; use @InputType when tel, search, or a more specific type is needed.
- **Using a persistence entity as the input model:** entities may contain fields clients should not submit. Create a separate request representation.
- **Misconfiguring resource bundle keys:** the suffix must be ._prompt or ._placeholder, and the class/property name must match the input model.
- **Confusing template title with property prompt:** title names the form; prompt labels a single field.
- **Assuming every client interprets type identically:** type is metadata for clients; actual rendering depends on client capabilities.
- **Relying solely on metadata to protect data:** the server must still validate and check permissions when requests arrive.

## Workflow for Designing prompt and type

1. Create a dedicated input representation describing the exact data clients are allowed to submit.
2. Assign stable property names so the server binds payloads to the right fields.
3. Use Java types and validation annotations to supply basic types and constraints.
4. Use @InputType when you want to override the inferred input type.
5. Define prompt and placeholder in rest-messages.properties using the corresponding suffixes.
6. Add locale-specific resource bundles and test Accept-Language.
7. Associate the input model with the controller method referenced by the affordance.
8. Test _templates to guard prompt, type, placeholder, and validation metadata.

prompt helps users understand what data to enter; type helps clients choose an appropriate input control. When Spring HATEOAS infers type from models and validation while prompts are managed via resource bundles, HAL-FORMS can describe forms that have both machine-readable structure and user-friendly localized labels.

## References

- Spring HATEOAS Reference Documentation, HAL-FORMS metadata: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms
- Spring HATEOAS Reference Documentation, internationalization of form attributes: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms.i18n
- Spring HATEOAS API, @InputType: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/InputType.html
- HAL-FORMS media type specification: https://rwcbook.com/hal-forms/
# Prompt and type

In HAL-FORMS, each element in the `properties` array describes a data field that a client can display or send when executing an affordance. Two key metadata attributes are **prompt** and **type**. `prompt` provides a human-friendly label for the user; `type` suggests the kind of input control the client should use, such as text, email, date, or number.

Spring HATEOAS generates HAL-FORMS metadata from the controller's input model and lets you customize it with annotations and resource bundles. Consequently, property names in the data contract can stay stable while display labels are translated into the user's language and control types are inferred from Java types, validation annotations, or explicit declarations.

In the SPRING_HATEOAS module, prompt and type are part of describing available actions in a hypermedia REST API. This lesson focuses on the meaning of each attribute, how Spring HATEOAS generates them, how to configure multilingual labels with `rest-messages`, and how to use `@InputType` to adjust input controls.

After this lesson, you can:

- Distinguish `name`, `prompt`, `placeholder`, and `type` in HAL-FORMS.
- Understand how clients use prompt as a field label.
- Customize prompts using the `rest-messages` resource bundle.
- Serve prompts according to locale and `Accept-Language`.
- Understand how Spring HATEOAS infers type from Java types and validation annotations.
- Override type using `@InputType`.
- Distinguish type from the request's media type and from the `options` choice list.
- Test prompt, type, and compatibility behavior of HAL-FORMS responses.

## Where Do prompt and type Live in HAL-FORMS?

HAL-FORMS extends HAL with the `_templates` attribute. Each template describes an executable action, including its HTTP method, target, and list of input fields. A property can contain `name`, `prompt`, `type`, `required`, `readOnly`, `placeholder`, and other validation metadata.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/customers"
    }
  },
  "_templates": {
    "default": {
      "title": "Create customer",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "fullName",
          "prompt": "Customer name",
          "type": "text",
          "required": true
        },
        {
          "name": "email",
          "prompt": "Email address",
          "type": "email",
          "required": true,
          "placeholder": "name@example.com"
        },
        {
          "name": "birthDate",
          "prompt": "Date of birth",
          "type": "date"
        }
      ]
    }
  }
}
~~~

The client reads the template to build a form. For the `email` property, the client can use `name` as the field name sent to the server, `prompt` as the display label, `type` to select an email input, and `placeholder` as a format hint.

`prompt` and `type` do not stand alone. They only have meaning when attached to a property in a template generated from an affordance. If the controller does not publish an appropriate affordance or the client requests a different media type, the response may omit `_templates`.

## Distinguishing name, prompt, placeholder, and type

These four attributes serve different purposes:

| Attribute | Role | Example |
| --- | --- | --- |
| `name` | Property name in the payload or parameter | `email` |
| `prompt` | Readable label displayed to the user | `Email address` |
| `placeholder` | Short hint for format or sample value | `name@example.com` |
| `type` | Hint for the input control type and data kind | `email` |

For example, a form can send the `email` property while displaying the label `Contact email address`. Changing prompt does not change the field name in the JSON request. Changing type also does not rename the property or automatically alter the JSON contract.

### name Is the Data Field Name

`name` binds a template property to an input field. The client must preserve this name when serializing data sent to the server.

Example:

~~~json
{
  "name": "phoneNumber",
  "prompt": "Contact phone number",
  "type": "tel"
}
~~~

The request still uses the key `phoneNumber`:

~~~json
{
  "phoneNumber": "+84901234567"
}
~~~

The client must not replace the key with `Contact phone number` just because that is the prompt. Prompt is UI metadata, not the data field name.

### prompt Is the Display Label

`prompt` is a human-oriented string, usually shown beside or above the input control. According to HAL-FORMS, this attribute is optional. If prompt is missing, the client can use `name` as the default label.

Because prompt targets end users, you should:

- Use clear, concise, and consistent wording.
- Avoid exposing technical names like `cust_eml_addr` in the UI.
- Use consistent terminology for fields with the same meaning.
- Provide locale-specific translations when the API serves multiple languages.

Prompt does not replace long business descriptions, error messages, or validation rules. When users need format examples, use placeholder; when data restrictions are needed, publish validation metadata and still validate on the server.

### placeholder Is a Hint, Not a Label

`placeholder` provides a short example or hint inside the input. It does not replace prompt because a placeholder can disappear once the user types and may not be accessible enough for assistive technologies.

Example:

~~~json
{
  "name": "email",
  "prompt": "Email address",
  "placeholder": "name@example.com",
  "type": "email"
}
~~~

Prompt explains what the field is; placeholder illustrates a properly formatted value. Both attributes can be localized independently.

### type Is an Input Type Hint

`type` indicates the kind of input control or data type the client can use to render the property. This value usually aligns with HTML input types such as `text`, `email`, `date`, or `number`.

Type is not the media type of the whole request. `contentType` at the template level is what describes the media type the server expects, such as `application/json`. A template can have `contentType: application/json` while individual properties have `type: email` or `type: date`.

## Prompt in Spring HATEOAS

Spring HATEOAS allows defining prompts via a resource bundle named `rest-messages`. This bundle is configured so Spring HATEOAS looks up display strings when generating HAL-FORMS metadata.

The key naming convention for prompts is:

~~~properties
<property>._prompt=<display label>
~~~

Keys can be declared in three scopes:

~~~properties
# Applies to any property named email
email._prompt=Email address

# Applies to the email property in the CustomerInput type
CustomerInput.email._prompt=Customer email

# Applies to the email property in com.example.api.CustomerInput
com.example.api.CustomerInput.email._prompt=Customer email address
~~~

Global scope works well when the same property name always has the same meaning. Type scope lets you provide specific labels for a given DTO. Fully qualified name scope helps when multiple packages have types with the same simple name.

### Configuring Vietnamese Labels

Place the resource bundle on the classpath, typically under `src/main/resources`:

`rest-messages.properties` can hold the default labels:

~~~properties
CustomerInput.fullName._prompt=Customer name
CustomerInput.email._prompt=Email address
CustomerInput.phoneNumber._prompt=Phone number
CustomerInput.birthDate._prompt=Date of birth
~~~

`rest-messages_vi.properties` holds the Vietnamese translations:

~~~properties
CustomerInput.fullName._prompt=Họ và tên
CustomerInput.email._prompt=Địa chỉ email
CustomerInput.phoneNumber._prompt=Số điện thoại
CustomerInput.birthDate._prompt=Ngày sinh
~~~

When a client sends `Accept-Language: vi`, Spring HATEOAS can pick the Vietnamese messages if the corresponding bundle is available. If no matching translation exists, Spring's MessageSource mechanism applies fallback rules according to locale configuration and the default bundle.

Example request:

~~~http
GET /customers HTTP/1.1
Accept: application/prs.hal-forms+json
Accept-Language: vi
~~~

The response may contain:

~~~json
{
  "_templates": {
    "default": {
      "method": "POST",
      "properties": [
        {
          "name": "fullName",
          "prompt": "Họ và tên",
          "type": "text"
        },
        {
          "name": "email",
          "prompt": "Địa chỉ email",
          "type": "email"
        }
      ]
    }
  }
}
~~~

### Defining placeholder via Resource Bundle

Placeholders use the same lookup mechanism with the `._placeholder` suffix:

~~~properties
CustomerInput.email._prompt=Địa chỉ email
CustomerInput.email._placeholder=ten@example.com
CustomerInput.phoneNumber._prompt=Số điện thoại
CustomerInput.phoneNumber._placeholder=+84 90 123 4567
~~~

Prompts and placeholders can be translated separately. Never put sensitive information or real user data into placeholders.

### Template title vs. Property prompt

A template can have its own `title` describing the whole action, such as `Create customer`. Property prompts describe individual fields inside the form.

In the resource bundle, template titles use keys based on the affordance name:

~~~properties
_templates.createCustomer.title=Create customer
CustomerInput._template.createCustomer.title=Create new customer
~~~

The template name may be `default` when there is only one template. When multiple affordances exist, template names are typically inferred from method names or explicitly configured. Do not use template title keys in place of property prompt keys.

## Type in Spring HATEOAS

Spring HATEOAS builds type metadata based on the input model referenced by an affordance. The precedence of sources can include:

1. The `@InputType` annotation explicitly declaring a type on a field or accessor.
2. Validation annotations with relevant semantics, such as `@Email`.
3. The property's Java type, such as `String` or `LocalDate`.

If no matching type exists or the client does not recognize the published type, HAL-FORMS allows the client to fall back to plain text input per the specification. Therefore, type should be treated as a compatibility hint, not the sole condition for server acceptance.

### Type Inferred from Java Types

Spring HATEOAS can infer several input types from property types. For example:

| Type or metadata | Commonly generated type |
| --- | --- |
| `String` | `text` |
| `LocalDate` | `date` |
| Numeric types such as `Integer`, `Long`, or `BigDecimal` | `number` |
| `@Email` | `email` |

These are common examples; exact output depends on data types, validation metadata, and the Spring HATEOAS version. Verify the actual response when introducing custom domain types or wrapper types.

Example input model:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class CustomerInput {

    @NotBlank
    private String fullName;

    @NotBlank
    @Email
    private String email;

    private LocalDate birthDate;

    @NotNull
    private BigDecimal monthlyBudget;

    // Getters and setters
}
~~~

Spring HATEOAS can generate properties with corresponding types such as `text`, `email`, `date`, and `number`. Validation annotations can also contribute other metadata such as `required`, `min`, `max`, or `regex` depending on supported annotations.

Note: `@Pattern` typically supplies regex metadata. It does not mean any string with a pattern automatically turns into a specialized input type.

### Overriding type with @InputType

When the Java type does not accurately convey the desired input type, use `@InputType`:

~~~java
import org.springframework.hateoas.InputType;

public class CustomerInput {

    private String fullName;

    @InputType("tel")
    private String phoneNumber;

    @InputType("textarea")
    private String note;

    @InputType("password")
    private String temporaryPassword;

    // Getters and setters
}
~~~

`@InputType` belongs to the `org.springframework.hateoas` package and can be placed on a field or method. The annotation accepts a type string. It is used to override the type inferred from Java types or validation metadata.

In this example, both `phoneNumber` and `note` have the Java type `String`. Relying solely on Java types would infer them as `text`. The annotation lets you publish `tel` for a phone number and `textarea` for multi-line text. A password field can use `password` so the client displays a password input control.

### Common Types

Spring HATEOAS provides input type values aligned with standard HTML categories:

| Type | Common purpose |
| --- | --- |
| `text` | Single-line text |
| `textarea` | Multi-line text |
| `email` | Email address |
| `tel` | Telephone number |
| `url` | URL |
| `password` | Password |
| `number` | Numeric value |
| `range` | Value within a range |
| `date` | Date |
| `datetime-local` | Local date and time |
| `month`, `week`, `time` | Month, week, or time |
| `checkbox`, `radio` | Selection controls |
| `color`, `search`, `hidden` | Specialized input types |

Spring HATEOAS provides constants in `HtmlInputType` for supported types. The HAL-FORMS specification and specific clients may support different subsets. Clients that do not recognize a type can fall back to a default text input or another fallback behavior.

For choices with a fixed set of values, `type` does not replace `options` metadata. For example, a list of shipping methods should publish selectable values using `options`; type only hints at how to display the control, such as radio or checkbox when suitable.

## Combining prompt and type with Affordances

Prompt and type are only generated when Spring HATEOAS has information about the affordance's input model. A common pattern is attaching a POST affordance to a collection link or self link:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/customers")
class CustomerController {

    @GetMapping
    CollectionModel<EntityModel<CustomerResponse>> all() {
        var collection = CollectionModel.of(customerService.findAll().stream()
            .map(customerAssembler::toModel)
            .toList());

        collection.add(linkTo(methodOn(CustomerController.class).all())
            .withSelfRel()
            .andAffordance(afford(methodOn(CustomerController.class)
                .create(null))));

        return collection;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<CustomerResponse> create(@RequestBody CustomerInput input) {
        Customer customer = customerService.create(input);
        return customerAssembler.toModel(customer);
    }
}
~~~

This example assumes the service and assembler dependencies are constructor-injected, and that the Customer, CustomerInput, and CustomerResponse types are defined. When Spring HATEOAS inspects the affordance pointing to `create`, it reads the `CustomerInput` input model to generate property metadata.

If the client sends:

~~~http
GET /customers HTTP/1.1
Accept: application/prs.hal-forms+json
Accept-Language: vi
~~~

the HAL-FORMS response may contain a template similar to:

~~~json
{
  "_templates": {
    "default": {
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "fullName",
          "prompt": "Họ và tên",
          "type": "text",
          "required": true
        },
        {
          "name": "email",
          "prompt": "Địa chỉ email",
          "type": "email",
          "required": true
        },
        {
          "name": "phoneNumber",
          "prompt": "Số điện thoại",
          "type": "tel"
        },
        {
          "name": "birthDate",
          "prompt": "Ngày sinh",
          "type": "date"
        }
      ]
    }
  }
}
~~~

This response is an illustrative example. Property order, required values, and other metadata depend on the input model, annotations, affordances, and library version. Spring HATEOAS may omit metadata attributes when they match specification defaults; do not expect every property to explicitly include `required: false` or `readOnly: false`.

## Type Does Not Replace Server-Side Validation

Type helps the client choose an input control and can help browsers run basic format checks. It does not guarantee that submitted data is valid.

For instance, `type: email` may cause a browser to render an email input, yet the server must still check:

- Does the email conform to the application's formatting rules?
- Is the email already in use?
- Does the caller have permission to register that email?
- Does the value exceed length limits?

Similarly, `type: number` does not determine minimum or maximum values by itself. When bounds apply, publish metadata like `min` and `max` where possible while validating with annotations or business logic on the server.

`prompt` is not an error message either. Prompt describes the field; validation failures should be returned via an appropriate error response, such as Problem Details or the application's designated API error structure.

## Separating Input Models from Domain Models

HAL-FORMS describes the fields clients are permitted to send. Do not use persistence entities as input models by default, because entities can contain IDs, internal state, foreign keys, or attributes clients must not modify.

Create a separate input DTO:

~~~java
public class CustomerInput {

    @NotBlank
    private String fullName;

    @Email
    @NotBlank
    private String email;

    @InputType("tel")
    private String phoneNumber;

    // Getters and setters
}
~~~

This DTO exposes only the allowed input fields. The service accepts the DTO, validates it, and maps it to domain objects. This separation ensures HAL-FORMS metadata accurately reflects the request contract and avoids accidentally exposing internal fields.

If the same domain type is used across multiple actions, each affordance can point to a dedicated input model. For instance, creating a customer requires name and email, while updating an address only requires the address. Prompt and type are generated according to each affordance's input model.

## Testing prompt and type

Tests should verify that the HAL-FORMS response has the expected prompt, type, and media type. Do not check only for template existence.

Example with MockMvc:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CustomerHalFormsMetadataTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesVietnamesePromptAndInputType() throws Exception {
        mockMvc.perform(get("/customers")
                .header("Accept", "application/prs.hal-forms+json")
                .header("Accept-Language", "vi"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                "application/prs.hal-forms+json"))
            .andExpect(jsonPath("$._templates.default.properties").isArray())
            .andExpect(jsonPath(
                "$._templates.default.properties[?(@.name == 'email')].prompt")
                .exists())
            .andExpect(jsonPath(
                "$._templates.default.properties[?(@.name == 'phoneNumber')].type")
                .exists());
    }
}
~~~

This test assumes the endpoint publishes a customer-creation affordance, the Vietnamese bundle is loaded, and the sole template is named `default`. If the response has multiple templates or a different template name, update the JSONPath to match the actual contract.

In thorough integration tests, assert specific values rather than merely checking field existence. You can use JsonPath predicates or parse the JSON to look up properties by `name`, then compare the expected prompt and type. Looking up by property name is more resilient than relying on array index ordering.

Cases to test:

1. Properties with customized prompts render properly.
2. Properties without prompts can still fall back to name as a client label.
3. Prompts are translated according to `Accept-Language`.
4. Placeholders use the `._placeholder` key and translate independently.
5. Java types produce the expected types.
6. `@Email` produces type email when applicable.
7. `@InputType` overrides the type inferred from Java types.
8. Type metadata does not alter the property name in the request body.
9. Server-side validation still rejects invalid data.
10. Clients requesting the HAL-FORMS media type receive the matching Content-Type.

## Common Mistakes

**Using prompt as the JSON property name.** Prompt is a display label. `name` is the key the client sends to the server.

**Using placeholder instead of prompt.** Placeholders are hints inside the input and can disappear when the user types. Always provide a distinct prompt label.

**Thinking type is the request media type.** Type belongs to each property; `contentType` belongs to the template and describes the payload's media type.

**Thinking type validates data automatically.** Type is only metadata for client control rendering. The server must still validate requests.

**Trying to use Java types to describe every input control.** A String field could be a phone number, password, or multi-line text. Use `@InputType` when default inference does not fit.

**Using @Pattern hoping for a special input type.** Pattern usually produces regex metadata. Use `@InputType` to override the input type.

**Putting UI labels inside DTOs or domain objects.** Prompts and placeholders belong in resource bundles so they can be localized without changing the data contract.

**Testing only one locale.** If the API supports multiple languages, test the default locale, supported locales, and fallback behavior.

**Treating HAL-FORMS metadata as mandatory for all clients.** Clients may ignore unfamiliar types or prompts. The server should keep validation and request semantics independent of the UI.

## Conclusion

In HAL-FORMS, `prompt` is a user-facing label, while `type` suggests the appropriate input control for a property. `name` remains the data field name in the request; `placeholder` is only a format hint; `contentType` is what defines the payload media type. Spring HATEOAS generates prompt and type from input models, validation metadata, Java types, and custom annotations.

Use `rest-messages` to manage prompts and placeholders per locale, use `@InputType` when the inferred type does not match the field's semantics, and design separate input DTOs for each action. Test HAL-FORMS responses with different locales and types, and always validate data on the server because UI metadata never replaces business rules.

References:

- [Spring HATEOAS Reference — Defining HAL-FORMS metadata and property prompts](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms).
- [Spring HATEOAS 3.1.2 Javadoc — InputType](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/InputType.html).
- [Spring HATEOAS 3.1.2 Javadoc — HtmlInputType](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/html/HtmlInputType.html).
