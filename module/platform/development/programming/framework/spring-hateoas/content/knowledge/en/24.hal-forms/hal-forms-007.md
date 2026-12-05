# Required property

In HAL-FORMS, the `required` attribute indicates whether a client must supply a value for a property when submitting a form. Spring HATEOAS can infer this metadata from the affordance's input type. The standard way to mark a property as required is to place Bean Validation's `@NotNull` on the corresponding property.

`required` is metadata that guides the client when building forms and preparing requests. It does not enforce validation on the server by itself. To reject requests with missing data, the controller still needs to use `@Valid` or an equivalent validation mechanism and declare constraints on the input model.

## Objectives

After this lesson, you can:

- Explain the meaning of `required` in a HAL-FORMS template.
- Use `@NotNull` to generate `required: true` metadata.
- Combine `@NotBlank`, `@Email`, `@Pattern`, `@Min`, and `@Max` to describe data.
- Distinguish form metadata from actual server-side validation.
- Understand why properties in a `PATCH` template are treated as optional.
- Design separate input models for `POST`, `PUT`, and `PATCH`.
- Test required properties in `application/prs.hal-forms+json` responses.

## What Is a Required property in HAL-FORMS?

HAL-FORMS describes API actions using templates inside `_templates`. Each template can contain a `properties` list. A property describes a field the client can or must send when performing the action.

```json
{
  "_templates": {
    "default": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        { "name": "reference", "required": true, "type": "text" },
        { "name": "deliveryAddress", "required": true, "type": "text" },
        { "name": "contactEmail", "type": "email" }
      ]
    }
  }
}
```

In this example, `reference` and `deliveryAddress` are marked required. `contactEmail` has no `required` attribute, so it defaults to optional. `method` tells the client to send `POST`, and `contentType` tells it the body format accepted by the endpoint.

According to HAL-FORMS, `required` defaults to `false`. Spring HATEOAS usually omits attributes with this default value during serialization. Therefore, a property without `required` is understood as optional; `"required": false` does not need to appear in JSON.

## How Does Spring HATEOAS Infer required?

Spring HATEOAS inspects the input type declared in the controller method referenced by the affordance. Bean Validation metadata on the properties is used to generate the form description.

| Annotation or rule | Related HAL-FORMS metadata |
|---|---|
| `@NotNull` | `required: true` |
| No required constraint | Defaults to `required: false`, usually omitted |
| Template using HTTP method `PATCH` | All properties are automatically treated as optional |
| `@Pattern` | `regex` |
| `@Min`, `@DecimalMin` | `min` |
| `@Max`, `@DecimalMax` | `max` |
| `@Size` | `min` and `max` bound metadata depending on property type |
| `@Email` | Can infer `type: email` |
| `@InputType` | Explicitly specifies input type when needed |
| Property with no setter | Can be marked `readOnly: true` |

For `required`, the key annotation is `@NotNull`. `@NotBlank` and `@NotEmpty` have their own validation semantics. If you want Spring HATEOAS to explicitly publish `required: true`, declare `@NotNull` as well instead of relying on inference from other annotations.

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

class CreateOrderInput {
    @NotNull
    @NotBlank
    private String reference;

    // getters and setters
}
```

`@NotNull` supplies the required metadata for HAL-FORMS. `@NotBlank` adds the rule rejecting empty or whitespace-only strings when validation runs.

## Declaring an Input Model for Creation

Do not use a JPA entity directly as a request model. Create a dedicated input model for the API containing only the fields clients are allowed to send and appropriate constraints.

```java
import java.time.LocalDate;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

class CreateOrderInput {
    @NotNull @NotBlank
    private String reference;

    @NotNull @NotBlank
    private String deliveryAddress;

    @NotNull
    private LocalDate requestedDate;

    @Email
    private String contactEmail;

    @Pattern(regexp = "[A-Z]{2}-[0-9]{6}")
    private String customerCode;

    public String getReference() { return reference; }
    public void setReference(String reference) { this.reference = reference; }
    public String getDeliveryAddress() { return deliveryAddress; }
    public void setDeliveryAddress(String deliveryAddress) { this.deliveryAddress = deliveryAddress; }
    public LocalDate getRequestedDate() { return requestedDate; }
    public void setRequestedDate(LocalDate requestedDate) { this.requestedDate = requestedDate; }
    public String getContactEmail() { return contactEmail; }
    public void setContactEmail(String contactEmail) { this.contactEmail = contactEmail; }
    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) { this.customerCode = customerCode; }
}
```

Expected metadata:

| Property | Annotation | Notable metadata |
|---|---|---|
| `reference` | `@NotNull`, `@NotBlank` | `required: true`, `type: text` |
| `deliveryAddress` | `@NotNull`, `@NotBlank` | `required: true`, `type: text` |
| `requestedDate` | `@NotNull` | `required: true`, `type: date` |
| `contactEmail` | `@Email` | `type: email`, optional |
| `customerCode` | `@Pattern` | `regex`, optional |

`@Email` and `@Pattern` describe format when a value is provided; they do not make a field required by themselves. A property that must be required needs `@NotNull`.

## Attaching the Input Model to an Affordance

Spring HATEOAS retrieves the input model from the `@RequestBody` parameter of the controller method. Use `afford(methodOn(...))` to attach the creation action description to the collection link:

```java
import java.util.List;
import jakarta.validation.Valid;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record OrderView(long id, String reference, String status) {
}

interface OrderService {
    List<OrderView> findAll();
    OrderView create(CreateOrderInput input);
}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<OrderView> all() {
        Link self = linkTo(methodOn(OrderController.class).all())
            .withSelfRel()
            .andAffordance(afford(methodOn(OrderController.class).create(null)));

        return CollectionModel.of(orders.findAll(), self);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    OrderView create(@Valid @RequestBody CreateOrderInput input) {
        return orders.create(input);
    }
}
```

`methodOn(OrderController.class).create(null)` is a proxy call so Spring HATEOAS can inspect the `create` method signature. It does not invoke the real controller and does not create an order. The `CreateOrderInput` type serves as the source of property metadata; `@NotNull` on the fields produces `required: true`.

`@Valid` has a different role: it tells Spring to run Bean Validation when a `POST` request arrives. The same input model thus both describes the form for the client and provides data-checking rules on the server.

If the endpoint declares `consumes = application/json`, HAL-FORMS can include `contentType: application/json` in the template. If `consumes` is not declared, this attribute might not appear.

## Example HAL-FORMS Response

The client requests a HAL-FORMS representation with the media type:

```http
GET /orders HTTP/1.1
Host: api.example.test
Accept: application/prs.hal-forms+json
```

Illustrative response:

```json
{
  "_links": {
    "self": { "href": "https://api.example.test/orders" }
  },
  "_embedded": {
    "orders": []
  },
  "_templates": {
    "default": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        { "name": "reference", "required": true, "type": "text" },
        { "name": "deliveryAddress", "required": true, "type": "text" },
        { "name": "requestedDate", "required": true, "type": "date" },
        { "name": "contactEmail", "type": "email" },
        { "name": "customerCode", "regex": "[A-Z]{2}-[0-9]{6}", "type": "text" }
      ]
    }
  }
}
```

The collection name in `_embedded` depends on the representation type's relation and the relation provider configuration; `orders` here is an illustrative name. The key point is that the three properties with `@NotNull` are published with `required: true`, while the two optional properties omit the `required` attribute because the default value is `false`.

If there is only one affordance in the representation, HAL-FORMS usually names the template `default`. When there are multiple affordances, templates are named after the corresponding affordance or method name unless customized.

## Required Properties vs. Server-Side Validation

These two mechanisms are related but not identical:

| Mechanism | Role | Example |
|---|---|---|
| HAL-FORMS `required` | Guides the client on which fields must be entered | `"required": true` |
| Bean Validation `@NotNull` | Checks non-null value on the server when validation runs | `@NotNull String reference` |
| `@Valid` on `@RequestBody` | Triggers constraint checks on the input object | `create(@Valid @RequestBody CreateOrderInput input)` |
| Business logic | Checks conditions depending on state or other data | Delivery date is not in the past |

If only `required: true` metadata is present while the endpoint does not run validation, the server can still receive incomplete data. Conversely, the server can validate data even if the client never displays a HAL-FORMS form. Therefore, never use form metadata as a security boundary or a replacement for validation.

To make Bean Validation work in Spring Boot, add the validation starter matching your project version:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
```

If the application manages dependencies manually, you need the Jakarta Validation API and a compatible validation provider.

## Distinguishing @NotNull, @NotBlank, and @NotEmpty

The three annotations have different meanings:

| Annotation | `null` | Empty string `""` | Whitespace-only string |
|---|---:|---:|---:|
| `@NotNull` | Invalid | Valid | Valid |
| `@NotEmpty` | Invalid | Invalid | Valid |
| `@NotBlank` | Invalid | Invalid | Invalid |

For a required string that must not be blank, both `@NotNull` and `@NotBlank` are typically used when you want Spring HATEOAS to publish `required: true` based on `@NotNull` while the server checks whitespace strings with `@NotBlank`.

For collections or strings that merely need to be non-empty, `@NotEmpty` expresses that validation rule. However, if you want HAL-FORMS metadata to include `required: true`, add `@NotNull` as well.

For numeric or date fields, `@NotNull` is the standard way to express a required field. Avoid primitive types like `int` or `long` for fields the client might omit, because primitives always have a default value and cannot represent `null`. Use `Integer` or `Long` if you need to distinguish an omitted field from `0`.

## PATCH Automatically Treats Properties as Optional

A template using the HTTP method `PATCH` is handled specially by Spring HATEOAS: all properties in the template are treated as optional. This matches partial updates, where the client only sends the fields it wants to change.

```java
class PatchOrderInput {
    private String deliveryAddress;
    private String deliveryNote;

    public String getDeliveryAddress() { return deliveryAddress; }
    public void setDeliveryAddress(String deliveryAddress) { this.deliveryAddress = deliveryAddress; }
    public String getDeliveryNote() { return deliveryNote; }
    public void setDeliveryNote(String deliveryNote) { this.deliveryNote = deliveryNote; }
}
```

Affordance for `PATCH`:

```java
Link self = linkTo(methodOn(OrderController.class).one(id))
    .withSelfRel()
    .andAffordance(afford(methodOn(OrderController.class)
        .patch(null, id)));
```

Corresponding HAL-FORMS template:

```json
{
  "_templates": {
    "patch": {
      "method": "patch",
      "properties": [
        { "name": "deliveryAddress", "type": "text" },
        { "name": "deliveryNote", "type": "text" }
      ]
    }
  }
}
```

Omitting `required` means false. Even if the `PATCH` input model has `@NotNull`, Spring HATEOAS still marks properties in a PATCH template as optional. That does not mean `@NotNull` is disabled when the server runs Bean Validation. If a field is omitted from the request and the deserialized object still has `null`, validation can fail.

Therefore, the DTO for `PATCH` should generally be separated from `PUT` or `POST` DTOs, without placing `@NotNull` constraints on fields that may be omitted. If you need to distinguish "field not sent" from "field sent with value null", define partial-update semantics clearly and use appropriate data types/JSON bindings.

## PUT and POST Typically Use Required Properties

For creation (`POST`) or full-representation replacement (`PUT`), required fields are typically annotated with `@NotNull` on the input model. Example `PUT` template:

```json
{
  "_templates": {
    "replace": {
      "method": "put",
      "properties": [
        { "name": "reference", "required": true, "type": "text" },
        { "name": "deliveryAddress", "required": true, "type": "text" },
        { "name": "deliveryNote", "type": "text" }
      ]
    }
  }
}
```

`PUT` typically replaces the entire representation, so required fields should be clearly defined on the input model. If your API uses different semantics, document them and place constraints matching the actual contract; the HTTP method alone does not dictate all business rules.

## Read-Only Properties vs. Required Properties

`required` and `readOnly` describe two different aspects:

- `required: true`: the client must provide a value when submitting the template.
- `readOnly: true`: the client must not modify that property through the template.

A property should not be both required from the client and read-only. Spring HATEOAS can infer `readOnly: true` when a property has no setter. To mark it explicitly with Jackson, use `@JsonProperty(access = JsonProperty.Access.READ_ONLY)` on the appropriate field or accessor.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotNull;

class OrderInputView {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private Long id;

    @NotNull
    private String reference;

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public void setReference(String reference) { this.reference = reference; }
}
```

`id` is server-managed and marked read-only; `reference` is a field the client must supply if an affordance uses this model and is not a PATCH template. In practice, separate response models from request models to avoid putting server-managed fields into input payloads.

## Customizing Property Types and Bounds

Required is just one piece of property metadata. You can combine other annotations to describe formats or value ranges:

```java
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

class PaymentInput {
    @NotNull
    @DecimalMin("1.00")
    @DecimalMax("500000.00")
    private java.math.BigDecimal amount;

    @NotNull
    @Pattern(regexp = "VND|USD|EUR")
    private String currency;

    public java.math.BigDecimal getAmount() { return amount; }
    public void setAmount(java.math.BigDecimal amount) { this.amount = amount; }
    public String getCurrency() { return currency; }
    public void setCurrency(String currency) { this.currency = currency; }
}
```

HAL-FORMS can describe `amount` using `required`, `min`, `max`, and an appropriate numeric type; `currency` can have `required` and `regex`. `@Pattern` describes a matching expression, though if the client needs a selectable list of choices, consider `options` instead of relying only on a regex.

For custom data types that cannot be annotated directly, `HalFormsConfiguration` lets you register a pattern for that type. For example, the current API provides `withPattern(Class<?>, String)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.forms.HalFormsConfiguration;

@Configuration
class HalFormsMetadataConfiguration {
    @Bean
    HalFormsConfiguration halFormsConfiguration() {
        return new HalFormsConfiguration()
            .withPattern(CustomerCode.class, "[A-Z]{2}-[0-9]{6}");
    }
}
```

In this example, `CustomerCode` is an application-defined value object type. When this type appears in an input model, property metadata can receive `regex` from the configuration. Exact customization options depend on the Spring HATEOAS version and media type configuration in use.

## Testing Required Properties in HAL-FORMS

Endpoint tests should verify both the media type and that required properties actually appear with `required: true`. The example below assumes the controller has a list endpoint attaching a `create` affordance as in the previous section:

```java
import static org.hamcrest.Matchers.contains;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(HalFormsTestConfiguration.class)
class OrderRequiredPropertyTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void exposesRequiredPropertiesInHalFormsTemplate() throws Exception {
        given(orders.findAll()).willReturn(List.of());

        mockMvc.perform(get("/orders").accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
            .andExpect(jsonPath(
                "$._templates.default.properties[?(@.name == 'reference')].required"
            ).value(contains(true)))
            .andExpect(jsonPath(
                "$._templates.default.properties[?(@.name == 'deliveryAddress')].required"
            ).value(contains(true)));
    }
}

@TestConfiguration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HalFormsTestConfiguration {
}
```

In this example, `HalFormsTestConfiguration` enables message conversion for HAL-FORMS inside the test slice. In a Spring Boot application, use auto-configuration if media types are already configured; if managing hypermedia manually, you can enable `@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)` in the application configuration.

You should also test:

- Properties with `@NotNull` are emitted with `required: true` in `POST` or `PUT` templates.
- Properties without `@NotNull` omit the `required` attribute.
- `PATCH` templates do not publish any property as required.
- `@Valid` actually rejects requests missing required fields.
- Properties with `@JsonProperty(Access.READ_ONLY)` are not presented as fields for the client to enter.
- Validation constraints and `regex`, `min`, `max`, and `type` metadata are consistent.

## Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using only `@NotBlank` and expecting `required: true` | Required metadata might not be inferred as expected | Add `@NotNull` to publish required explicitly |
| Thinking `required: true` validates the request automatically | Server can still receive incomplete data | Use `@Valid` and Bean Validation on the input model |
| Marking every property of a PATCH as required | Client cannot perform partial updates properly | Use a separate PATCH input model and keep properties optional |
| Putting `@NotNull` on a PATCH DTO field that can be omitted | Validation may reject requests that omit the field | Only apply constraints compatible with PATCH semantics |
| Using primitives for optional fields | Cannot tell an omitted field apart from a default value | Use wrappers like `Integer`, `Long`, or suitable nullable types |
| Omitting `consumes` while expecting a specific `contentType` | Template might lack `contentType` | Declare `consumes` or media type metadata on the affordance |
| Using an entity as the input model | Exposes internal fields and mixes request with persistence | Create a dedicated DTO/input model for the API |
| Treating an omitted `required` attribute as a serialization bug | Misunderstands HAL-FORMS default values | `required` defaults to false and is usually omitted |

## Key Takeaways

In Spring HATEOAS, `@NotNull` on an input model property is the standard way to generate `required: true` metadata in HAL-FORMS. `@NotBlank`, `@Email`, `@Pattern`, `@Min`, `@Max`, and other constraints add validation rules or data types, but do not replace `@NotNull` when a field must be marked required. Metadata only guides clients; `@Valid` and Bean Validation are what check requests on the server. `PATCH` templates automatically treat all properties as optional, so use a separate input model for partial updates and avoid `@NotNull` constraints on fields that can be omitted.

## References

- [Spring HATEOAS – Defining HAL-FORMS metadata](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [HalFormsConfiguration API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsConfiguration.html)
- [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/)
