# When to Use HAL-FORMS in Spring HATEOAS?

HAL-FORMS is suitable when an API needs to let clients discover both resources and how to perform actions that take request input. This format is especially helpful for clients that can render UIs or build requests from metadata received at runtime, instead of knowing every payload field and action endpoint ahead of time.

However, not every API using Spring HATEOAS needs HAL-FORMS. If clients only need to follow links to resources, plain HAL may be sufficient. If all clients are fixed applications with pre-implemented request contracts, adding form templates may increase overhead while delivering little benefit. The decision should be based on how clients interact, how often workflows change, and how well payloads can be described with HAL-FORMS metadata.

## 1. The Goal of HAL-FORMS

HAL provides `_links` for clients to discover resources and `_embedded` to receive embedded data. A basic HAL link typically has `rel` and `href`; it does not fully describe the fields a client needs to send when performing a create or update action.

HAL-FORMS extends the representation with `_templates`. A template can describe:

- The HTTP method of the action.
- The target URI to which the request is sent.
- The content type of the request body.
- Input properties, input types, and certain constraints.
- Display names, prompts, placeholders, or options when configured.

The client reads this metadata to build a form or payload. Therefore, HAL-FORMS is useful when the server wants to publish interaction capabilities alongside data, rather than only publishing navigation targets.

## 2. Use HAL-FORMS When Clients Need to Discover Requests at Runtime

A typical scenario is a generic client not custom-built for each individual resource type. The client receives the response, reads the template, and renders a UI based on the metadata.

For example, an employee management API publishes a creation action:

```json
{
  "_links": {
    "self": { "href": "/employees" }
  },
  "_templates": {
    "createEmployee": {
      "method": "POST",
      "target": "/employees",
      "contentType": "application/json",
      "properties": [
        { "name": "name", "type": "text", "required": true },
        { "name": "email", "type": "email", "required": true },
        { "name": "department", "type": "text" }
      ]
    }
  }
}
```

The client can read `createEmployee`, display the appropriate fields, check published constraints, and send a POST to the target. When the server changes some input fields, the client can pick up the new metadata without inferring payloads from server class names or internal routes.

This is valuable for generic admin applications, internal portals, integration tools, or clients that must adapt across many resource types. The client still needs to understand HAL-FORMS and core business rules; the format does not turn an arbitrary client into an application that automatically understands every workflow.

## 3. Use When Available Actions Vary by Resource State

A resource may allow different actions depending on its state. For instance, a pending order can be cancelled; a delivered order can no longer be cancelled. The server can publish affordances matching the current state.

| Order state | Actions that can be published |
| --- | --- |
| `PENDING` | `cancel`, `update` |
| `PROCESSING` | Possibly only `cancel`, depending on policy |
| `SHIPPED` | `track`, `view-invoice` |
| `CANCELLED` | `view-details` |

Example assembler creating the self link and attaching the cancel affordance only when business rules allow it:

```java
EntityModel<OrderView> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId())).withSelfRel();

    if (order.canBeCancelled()) {
        self = self.andAffordance(afford(
                methodOn(OrderController.class).cancel(order.getId())
        ));
    }

    return EntityModel.of(toView(order), self);
}
```

When a client requests HAL-FORMS, the affordance can be rendered as the corresponding template. The client can display actions based on the state published by the server.

Omitting an affordance does not replace authorization. The `cancel` endpoint must still check permissions and state upon receiving a request, because a client might hold a stale response or call the URI directly.

## 4. Use When Actions Require Payloads That Clients Can Build from Metadata

HAL-FORMS is helpful when the request body has relatively clear fields and metadata can help clients construct forms. For example:

- Creating an employee with name, email, and department.
- Updating a shipping address with street, city, and postal code.
- Submitting a support ticket with subject, content, and priority level.
- Partially updating a resource using PATCH.
- Submitting an approval request with notes and a status choice.

Spring HATEOAS can infer input metadata from the `@RequestBody` parameter type, validation annotations, and controller mapping referenced by the affordance. Clients can use `required`, `readOnly`, `type`, `regex`, min/max bounds, or options to assist with data entry.

HAL-FORMS works best when metadata captures most of the input structure the client needs. If payload rules depend on deeply nested conditions, complex data types, or business logic difficult to express, templates alone may not suffice for a client to build valid requests without supplemental documentation.

## 5. Use When Reducing Client Coupling to Fixed URLs and Payloads

Hypermedia clients should obtain URIs from relations or templates published by the server. Combined with HAL-FORMS, clients can also obtain the method, target, and content type from the template instead of assembling endpoints and requests manually.

For example, a client can:

1. Call the API entry point.
2. Follow the `orders` relation to the collection.
3. Read the `createOrder` template.
4. Read `target`, `method`, and `contentType` from the template.
5. Build the payload according to the property list.
6. Send the request and read the returned representation.

If the server changes a mapping or adds payload fields while preserving relations and semantics, the client can keep discovering the action from new responses. This adaptability only materializes when the client genuinely reads and uses hypermedia; clients that hardcode URLs or ignore templates remain coupled to the old contract.

## 6. Example Affordance Integration in Spring HATEOAS

Suppose a controller has a GET collection endpoint and a POST order-creation endpoint:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        CollectionModel<EntityModel<OrderView>> model =
                assembler.toCollectionModel(orderService.findAll());

        Link collection = linkTo(methodOn(OrderController.class).all())
                .withSelfRel()
                .andAffordance(afford(
                        methodOn(OrderController.class).create(null)
                ));

        model.add(collection);
        return model;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<OrderView> create(@Valid @RequestBody CreateOrderInput input) {
        return assembler.toModel(orderService.create(input));
    }
}
```

The affordance references `create(...)`, so Spring HATEOAS can infer POST, the `CreateOrderInput` request body, and the content type from the `consumes` mapping. HAL-FORMS configuration lets the serializer publish the template inside `_templates` when clients request the matching media type.

This is an illustrative example. Applications must provide complete assembler, service, DTO, and hypermedia configurations as appropriate. `null` in `methodOn(...).create(null)` is just a placeholder to inspect the method signature, not a submitted request body.

## 7. When Is Plain HAL Already Enough?

Plain HAL is usually sufficient when clients only need to navigate between resources and do not need the server to describe form structures.

For example:

- The API only exposes read operations and `self`, `next`, and `prev` links.
- Clients already know payloads and update workflows in advance and only need URIs from the server.
- Actions take no body and link relations already give clients enough information to pick the next step under a known contract.
- The API has a single fixed client released in lockstep using separately managed request schemas.

In these cases, HAL-FORMS may add `_templates` that clients never consume. Prefer a simpler media type that satisfies real needs while keeping relations and URIs clear.

## 8. When Are OpenAPI or JSON Schema Better Suited?

HAL-FORMS describes actions within a hypermedia context along with a useful set of input metadata. It is not a general-purpose schema language for expressing every data structure and business constraint.

OpenAPI or JSON Schema may fit better when a team needs to:

- Describe the complete API contract for multiple client teams.
- Generate SDKs, endpoint documentation, or contract tests.
- Declare nested schemas, unions/discriminators, complex structures, and advanced constraints.
- Manage API versioning and centralized contract review processes.
- Describe security, error responses, parameters, and status codes in detail.

The two approaches are not mutually exclusive. OpenAPI can describe the overall contract, while HAL-FORMS can provide dynamic affordances in responses so hypermedia clients know which actions are currently available and how to send basic payloads.

## 9. When Is HAL-FORMS Not the Right Choice?

Consider another format or a complementary mechanism when:

- Payloads have deeply nested structures, complex conditional branches, or data types not adequately captured by HAL-FORMS metadata.
- Workflows involve complex multi-step interactions, large state machines, or real-time communication.
- Clients need detailed schemas for code generation or full pre-submission payload validation.
- The API primarily transfers large files, streams, or binary data that standard form properties cannot adequately describe.
- No clients consume templates, and maintaining metadata increases implementation and testing effort.
- Required clients do not understand HAL-FORMS and lack a fallback mechanism.

This is not an absolute prohibition list. An API can use HAL-FORMS for straightforward CRUD actions while using dedicated endpoints or contracts for uploads, complex workflows, or specialized schemas.

## 10. Quick Decision Table

| Need | Option to consider | Reason |
| --- | --- | --- |
| Only need resource navigation links | HAL | `_links` and `_embedded` cover the need. |
| Clients need to discover actions and build forms at runtime | HAL-FORMS | `_templates` describes method, target, and input properties. |
| Actions appear depending on resource state | HAL-FORMS affordances or conditional HAL links | Server publishes current capabilities. |
| Fixed clients, known payloads, templates unused | HAL or existing contract | Avoids unconsumed metadata. |
| Need complex schemas, SDKs, and full contract docs | OpenAPI/JSON Schema, optionally with HAL-FORMS | Broader schema description scope. |
| Multi-step workflows or specialized interactions | HAL-FORMS paired with workflow APIs or custom media types | Avoids forcing all logic into a single form template. |

## 11. Costs of Introducing HAL-FORMS to an API

HAL-FORMS brings benefits but also adds responsibilities for both server and client.

**Server side:** needs to create accurate affordances, design input DTOs, keep metadata synchronized with validation, configure media types, and test serialized templates. When actions depend on state or permissions, affordance-publishing logic must align with business rules.

**Client side:** needs to parse `_templates`, understand method, target, content type, and property metadata, and handle missing fields, unknown fields, or new metadata. Clients must also handle server errors since metadata cannot replace actual validation.

**Operations:** if the same URI returns different representations based on `Accept`, caches and proxies must handle content negotiation properly. When responses vary by media type, ensure appropriate cache headers—typically `Vary: Accept` per the application's HTTP configuration.

These costs are justified when clients actively leverage action discovery. If no client consumes templates, the practical payoff can be low.

## 12. Adopting Incrementally Instead of Converting the Entire API

You can adopt HAL-FORMS for one group of actions first:

1. Pick a collection with a simple creation action.
2. Separate the input DTO from entities and output representations.
3. Attach an affordance to the controller method accepting `@RequestBody`.
4. Enable HAL-FORMS and inspect the `_templates` response.
5. Build a pilot client that reads the template and sends requests.
6. Measure whether the client reduces hardcoded endpoint/payload configuration.
7. Expand to update actions or state-dependent actions if valuable.

Keep HAL or existing media types for clients that do not support HAL-FORMS. Adding a media type should be tested for content negotiation and must not unintentionally alter responses consumed by legacy clients.

## 13. Testing Whether HAL-FORMS Delivers Real Value

Do not just check that `_templates` appears. Also test that clients can actually use the template to construct valid requests.

With MockMvc, verify the response by media type:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates").exists());
```

Next, test client traversal:

1. Parse the HAL-FORMS response.
2. Select the `createOrder` template by its published name.
3. Extract target, method, content type, and properties.
4. Build a valid payload from the properties.
5. Send the request to the target.
6. Assert a successful response and that the new representation includes appropriate links.

Add cases where the template is not published when the action is unavailable, invalid validation payloads, unauthorized users, and clients requesting HAL JSON instead of HAL-FORMS. These tests verify both hypermedia behavior and fallback for different clients.

## 14. Common Mistakes When Deciding to Use HAL-FORMS

**Using HAL-FORMS just because the project already includes Spring HATEOAS.** Determine whether clients need action metadata or only links.

**Publishing templates that clients never use.** If clients still hardcode URLs and payloads, metadata maintenance yields no discovery benefit.

**Expecting HAL-FORMS to replace full schemas.** Templates only describe information supported by the media type; complex schemas may require OpenAPI or JSON Schema.

**Treating metadata as security or validation.** The server must still authenticate, authorize, and validate payloads when requests arrive.

**Not supporting a fallback media type.** Clients that do not understand HAL-FORMS need another suitable representation or an agreed contract.

**Overlooking caching.** The same URI can return HAL or HAL-FORMS depending on `Accept`; caches must distinguish response variants.

**Stuffing every action into a single template.** Each affordance should describe one clear action with matching inputs and semantics.

## 15. Practice Exercise and Completion Criteria

Evaluate and implement HAL-FORMS for an order management API:

1. Identify which clients need to build forms from metadata and which already know payloads.
2. Pick an order-creation action with a simple input DTO.
3. Attach a POST affordance to the collection link and publish the HAL-FORMS template.
4. Build a pilot client that reads the template rather than assembling fixed URLs and payloads.
5. Add a `cancel` affordance only when the order state permits it.
6. Verify the endpoint still enforces authentication, authorization, and state checks on real requests.
7. Compare HAL JSON and HAL-FORMS responses for the same resource.
8. Evaluate an action with a complex payload and decide whether OpenAPI/JSON Schema or a dedicated endpoint is needed.
9. Test `Accept`, `Content-Type`, cache variation, and fallback for clients without HAL-FORMS support.
10. Document why HAL-FORMS was chosen for each action group, weighing client needs and maintenance cost.

You know when to use HAL-FORMS when you can identify client action-discovery needs, recognize payloads expressible by templates, publish affordances based on state, distinguish when plain HAL suffices, and know when supplemental schemas or media types are needed. The goal is to choose HAL-FORMS where interactive metadata genuinely helps clients adapt while keeping the API contract clear and evolvable.
# When to Use HAL-FORMS

HAL-FORMS fits well when an API needs to describe the actions a client can perform directly within the representation, especially actions with input data such as creating, updating, or searching resources. Instead of requiring clients to know in advance which endpoint accepts POST, which accepts PUT, and which fields the body requires, the server publishes action templates (form templates) along with metadata for each field.

Spring HATEOAS constructs templates from affordances attached to links and metadata from input types. Clients that understand HAL-FORMS can read templates, generate input UIs, or prepare requests according to server-published information. This benefit is clearest when building generic clients, UIs that adapt to business state, or when multiple clients need to discover the capabilities of the same API.

HAL-FORMS also adds overhead: clients must understand the media type, and the server must maintain metadata and test template contracts. If an API is read-only or clients already have fixed forms under a dedicated contract, HAL with standard links may suffice. This lesson helps you decide when to use HAL-FORMS, how to enable it in Spring HATEOAS, how to create affordances, and how to test templates.

After this lesson, you can:

- Explain HAL-FORMS and its relationship to HAL.
- Identify scenarios that call for describing actions and form fields at runtime.
- Compare HAL, HAL-FORMS, and contract documentation such as OpenAPI.
- Enable HAL-FORMS using `@EnableHypermediaSupport`.
- Attach affordances to controller links to generate templates.
- Design input models with appropriate validation metadata.
- Use `Accept` to request HAL-FORMS representations.
- Recognize limitations around clients, security, caching, and UI complexity.
- Test `_templates`, HTTP methods, targets, and properties with MockMvc.

## 1. What Problem Does HAL-FORMS Solve?

HAL provides a consistent way to represent resources, links, and embedded resources. For example, a customer might be returned as follows:

~~~json
{
  "id": "42",
  "name": "Nguyen An",
  "_links": {
    "self": {
      "href": "/customers/42"
    },
    "customers": {
      "href": "/customers"
    }
  }
}
~~~

The client can follow the `self` link to read the customer or the `customers` link to return to the collection. However, from these links alone, the client does not yet know whether the resource supports PUT, whether the collection supports POST, which fields a request requires, which fields are mandatory, or what formats entered values must follow.

Clients written in a fixed style typically solve this by hardcoding endpoints, HTTP methods, and request structures. Whenever the contract changes, the client must be updated accordingly.

HAL-FORMS adds form descriptions to HAL representations via the `_templates` attribute. Templates indicate available actions, targets, HTTP methods, content types, and the properties the client needs to send.

Abbreviated example:

~~~json
{
  "_links": {
    "self": {
      "href": "/customers"
    }
  },
  "_templates": {
    "default": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "name",
          "required": true,
          "type": "text"
        },
        {
          "name": "email",
          "required": true,
          "type": "email"
        }
      ]
    }
  }
}
~~~

A HAL-FORMS-capable client can read the template to render a form for entering name and email, then submit a POST request to the collection's URI.

HAL-FORMS is not a pre-rendered HTML form from the server. It is a hypermedia media type describing action templates for clients to interpret.

## 2. How Do HAL and HAL-FORMS Differ?

HAL and HAL-FORMS are related, but they are not two formats that can be swapped arbitrarily.

| Aspect | HAL (application/hal+json) | HAL-FORMS (application/prs.hal-forms+json) |
|---|---|---|
| Resource data | Yes | Yes |
| Links and relations | Yes | Yes |
| Embedded resources | Yes | Yes |
| Action description | Primarily via links | Via affordances and `_templates` |
| Form HTTP method | No standard template | Yes |
| Request properties | Not described as form templates | Yes |
| Required, type, prompt, options | No standard form structure | Property metadata included |
| Required client support | HAL client | HAL-FORMS client |

HAL fits when clients only need to navigate between resources. HAL-FORMS is useful when clients need to discover actions and prepare requests based on server-published metadata.

HAL-FORMS is designed to add runtime form support to HAL. Even though its structure resembles HAL, the two media types have distinct formats and contracts. A client requesting HAL should not assume responses always contain `_templates`; a client requesting HAL-FORMS must know how to interpret templates.

## 3. When Should You Use HAL-FORMS?

### 3.1. Clients Need to Discover Actions at Runtime

An API may allow creating a customer, updating information, or changing state depending on the resource's current state. Clients need to know which actions are currently available and where to send requests.

Examples:

- An order in `DRAFT` state may allow updates.
- An order in `SUBMITTED` state may allow confirmation or cancellation.
- An incomplete profile may provide a template to supply missing information.
- A collection allows creating a new resource via POST.

The server can publish affordances corresponding to available actions. Clients do not need to infer all allowed actions solely from business state names. This is helpful for admin UIs, generic clients, or applications whose workflows vary by data.

### 3.2. Multiple Clients Share Form Descriptions

Suppose the same API is used by an internal web UI, a desktop application, a generic admin tool, and an automated integration client.

If each client maintains its own list of endpoints, methods, and request fields, details easily drift out of sync. HAL-FORMS lets the server publish form metadata directly in representations. Compatible clients can rely on a single source of truth.

This does not eliminate client development altogether. Each client still needs to know how to render fields, handle errors, authenticate users, and send HTTP requests.

### 3.3. Forms Have Model-Driven Metadata

Some forms need to describe required fields, minimum or maximum lengths, minimum or maximum values, regular expressions, input types, placeholders, and option lists.

Spring HATEOAS can extract part of this metadata from input types and validation annotations. When the input model changes, the server can update templates according to the new metadata. For instance, a customer registration form can require a valid email, a non-blank name, and a date-typed birthdate.

### 3.4. Form Choices Depend on Other Data

A field such as shipping method may have a choice list that varies by region or order type. HAL-FORMS supports `options` metadata, which can describe inline choices or reference a remote options source.

This is useful when clients need to display options without maintaining hardcoded lists. Logic determining valid choices must still be checked on the server when requests arrive.

### 3.5. APIs Can Evolve with Less Client Coupling to Fixed Structures

When clients read templates and follow links provided by the server, the server can change URIs, add actions, or adjust certain metadata without forcing clients to re-hardcode every endpoint.

However, this does not guarantee every change is backward compatible. Renaming properties, changing field meanings, altering data types, or changing relations that clients depend on can still break the contract. Manage versions and test compatibility just like any other public API.

## 4. When Is HAL-FORMS Unnecessary?

### 4.1. Read-Only Data APIs

If an API only provides GET, search, and resource navigation, HAL links usually satisfy the requirement. Without form-submission actions, `_templates` offers little meaningful benefit.

For example, a public API that only serves a list of locations, location details, and links to maps. HAL is a lighter choice if clients only need to discover resources.

### 4.2. Fixed-UI Clients with Separately Managed Contracts

An internal application might be developed alongside the server, sharing request/response DTOs and OpenAPI documentation managed in the same release pipeline. When forms and workflows are static and clients have no need for runtime metadata, HAL-FORMS can add complexity without commensurate value.

In that case, OpenAPI or JSON Schema may be a more suitable source of contract documentation. You can continue using HAL for resource navigation if helpful.

### 4.3. Clients Do Not Support HAL-FORMS

A client that only understands plain JSON or HAL will not automatically understand `_templates`. If clients cannot interpret templates and submit the corresponding HTTP methods, enabling HAL-FORMS will not let them use forms.

Before choosing the media type, confirm that key clients can read templates, process properties, and send requests using the described methods.

### 4.4. Forms Are Too Complex or Heavily UI-Driven

HAL-FORMS describes actions and field metadata, not a full UI design system. It does not replace frontend frameworks for multi-column or multi-tab layouts, multi-step wizards, cross-field conditional visibility logic, drag-and-drop interactions, multi-file uploads, or specialized rich editors.

If an application needs a rich interactive UI experience, you can use HAL-FORMS for basic actions and build custom client UI for advanced interaction logic.

### 4.5. APIs Do Not Model Actions as Forms

Some operations use binary uploads, streams, events, or custom protocols. Do not try to force them into JSON form templates just for uniformity. Choose protocols and media types suited to the nature of the operation.

## 5. Quick Decision Table

| Scenario | Suitable choice | Reason |
|---|---|---|
| Read-only and resource navigation | HAL | Links and embedded resources suffice |
| Clients need runtime POST/PUT/PATCH and field discovery | HAL-FORMS | Templates describe methods and input properties |
| Multiple generic clients share form metadata | HAL-FORMS | Server publishes action descriptions in responses |
| Fixed UI, schemas managed alongside clients | HAL and OpenAPI/JSON Schema | Little need for runtime form metadata |
| Forms with extensive custom UI interactions | Custom client UI, optionally paired with HAL-FORMS | Templates do not describe full layout and UI behavior |
| Clients do not support HAL-FORMS | HAL or client-supported media types | Avoid sending representations clients cannot parse |
| API with many state-dependent resource actions | HAL-FORMS if clients consume affordances | Server can publish currently available actions |

HAL and HAL-FORMS can be used side by side. Clients select the representation using an `Accept` header suited to their capabilities.

## 6. Enabling HAL-FORMS in Spring HATEOAS

With Spring MVC, enable HAL-FORMS support using `@EnableHypermediaSupport`:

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

A Spring Boot application may already have its own hypermedia configuration. Check how the application registers media types to avoid duplicate configuration.

When the client sends:

~~~http
Accept: application/prs.hal-forms+json
~~~

Spring HATEOAS can serialize representations with affordances into HAL-FORMS, including `_templates` if templates are registered.

If the client sends:

~~~http
Accept: application/hal+json
~~~

the server returns a standard HAL representation according to content negotiation configuration. Both media types can share resource data and links, while HAL-FORMS adds the template section.

## 7. Creating Affordances So the Server Publishes Forms

HAL-FORMS does not infer a form from a DTO alone. Spring HATEOAS needs to know which actions can be performed. The common approach is attaching an affordance to a link returned from a resource-reading endpoint.

Customer collection example:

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

Here:

- `GET /customers` returns the collection and self link.
- `andAffordance(...)` attaches the customer-creation action to the collection link.
- `create(...)` is mapped with POST.
- `@RequestBody CreateCustomerRequest` supplies the input type so Spring HATEOAS can read metadata.
- `consumes` indicates the request body media type.
- `@Valid` triggers validation checks when the server receives requests.

The `methodOn(...).create(null)` call uses a proxy to reference the controller mapping. It does not invoke customer-creation logic.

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

`CustomerModelAssembler`, `CustomerService`, and domain/representation types belong to the application. The example focuses on publishing the customer-creation action from the collection resource.

### 7.1. Using a Dedicated Input Model for the Form

The request model should represent the fields clients are permitted to send:

~~~java
public record CreateCustomerRequest(
    @NotBlank
    @Size(min = 2, max = 80)
    String name,

    @NotBlank
    @Email
    String email,

    @NotNull
    LocalDate birthdate
) {}
~~~

Imports:

~~~java
import java.time.LocalDate;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
~~~

Spring HATEOAS can use the input type and property metadata to build the template. For example:

- `@NotBlank` and `@NotNull` help describe required fields.
- `@Size` can provide length bounds.
- `@Email` helps identify the email field type.
- `LocalDate` can be converted to an appropriate date type.

Form metadata helps clients present and prepare data. The server must still perform validation and business checks upon receiving requests.

### 7.2. Illustrative HAL-FORMS Response

When a client requests HAL-FORMS, the collection response can contain a template like this:

~~~json
{
  "_links": {
    "self": {
      "href": "/customers"
    }
  },
  "_embedded": {
    "customers": [
      {
        "id": "42",
        "name": "Nguyen An",
        "_links": {
          "self": {
            "href": "/customers/42"
          }
        }
      }
    ]
  },
  "_templates": {
    "default": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "name",
          "required": true,
          "type": "text",
          "minLength": 2,
          "maxLength": 80
        },
        {
          "name": "email",
          "required": true,
          "type": "email"
        },
        {
          "name": "birthdate",
          "required": true,
          "type": "date"
        }
      ]
    }
  }
}
~~~

This example illustrates the structure. Actual fields and metadata values depend on the input model, annotations, configuration, and library version.

When there is only one template, the template name is usually `default`. When there are multiple affordances, templates can be named after the action or explicitly declared affordance name.

## 8. What Metadata Makes HAL-FORMS Useful?

A template describing an action has attributes such as:

| Attribute | Meaning |
|---|---|
| `method` | HTTP method for submitting the form |
| `target` | URI receiving the request if different from the link carrying the affordance |
| `contentType` | Request body media type |
| `title` | Display name of the template |
| `properties` | Fields the client needs to send |

Each property can contain metadata such as:

| Metadata | Meaning |
|---|---|
| `name` | Field name in the request |
| `required` | Required field |
| `readOnly` | Read-only field |
| `type` | Input type such as text, email, or date |
| `min`, `max` | Value bounds |
| `minLength`, `maxLength` | Length bounds |
| `regex` | Format-checking pattern |
| `prompt` | Label or guidance for the user |
| `placeholder` | Input format example |
| `options` | List of choices |

Not every piece of metadata appears in every template. Spring HATEOAS derives part of it from Java types, annotations, and HAL-FORMS configuration. Specification defaults may be omitted.

### 8.1. Options for Selection Fields

For fields with a fixed set of valid values, HAL-FORMS supports `options`. Spring HATEOAS lets you configure options via `HalFormsConfiguration`.

Example:

~~~java
@Configuration
public class HalFormsOptionsConfiguration {

    @Bean
    HalFormsConfiguration halFormsConfiguration() {

        HalFormsConfiguration configuration =
            new HalFormsConfiguration();

        configuration.withOptions(
            OrderRequest.class,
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

This example uses inline choices. For choice sets that change with server data, HAL-FORMS also supports options referencing a remote source. Choose a data source and caching policy appropriate to your business needs.

### 8.2. Prompt, Placeholder, and Language

HAL-FORMS includes user-facing attributes such as title, prompt, and placeholder. Spring HATEOAS supports the `rest-messages` resource bundle to define and internationalize them.

Example keys for prompt and placeholder:

~~~properties
CustomerRepresentation.email._prompt=Email address
CustomerRepresentation.email._placeholder=name@example.com
~~~

Template titles can be defined by affordance name. If a client sends `Accept-Language`, the server can select messages matching the configured locale.

Prompts and placeholders help clients create clearer UIs, but they do not replace business documentation or detailed validation error messages.

## 9. HAL-FORMS Works via Content Negotiation

Clients select a representation using the `Accept` header.

Example:

~~~http
GET /customers
Accept: application/prs.hal-forms+json
~~~

The server can return a HAL-FORMS representation with `_templates`.

If the client requests:

~~~http
GET /customers
Accept: application/hal+json
~~~

the server returns HAL according to the requested media type.

You can verify with curl:

~~~bash
curl -H "Accept: application/prs.hal-forms+json" http://localhost:8080/customers
~~~

And request HAL:

~~~bash
curl -H "Accept: application/hal+json" http://localhost:8080/customers
~~~

Check the application's message converter and hypermedia support configuration. In Spring HATEOAS, the HAL-FORMS converter can fall back to HAL JSON if the representation has no templates to publish. Therefore, sending `Accept` for HAL-FORMS does not mean every response is guaranteed to include `_templates`.

### 9.1. Clients Must Be Able to Execute the Template's HTTP Method

HAL-FORMS describes HTTP methods such as POST, PUT, PATCH, or DELETE. Native HTML forms only support GET and POST. A browser client wanting to send PUT or PATCH typically needs JavaScript or an HTTP client layer to execute the request.

A HAL-FORMS client needs to:

1. Read the template.
2. Select the action the user wants to perform.
3. Build controls appropriate for each property.
4. Collect and validate input data.
5. Send the request to target with the described HTTP method and content type.
6. Handle the response and follow subsequent links.

The server publishes the action description; the client is responsible for implementing the user experience and sending the request.

## 10. HAL-FORMS Compared to OpenAPI and JSON Schema

HAL-FORMS and OpenAPI solve related but distinct needs.

| Criterion | HAL-FORMS | OpenAPI / JSON Schema |
|---|---|---|
| Metadata location | Inside runtime representations | Inside contract documents |
| Action discovery | Attached to links and affordances | Through API docs or tooling |
| Form templates | Yes | Tooling can generate forms from schemas, though not a primary hypermedia goal |
| Runtime URIs and relations | Yes via HAL | Not the primary runtime navigation mechanism |
| Resource-state dependent | Can publish affordances by state | Documentation usually describes the API overall |
| Required client support | HAL-FORMS | OpenAPI/JSON Schema tooling |

Both approaches can complement each other:

- OpenAPI describes the API contract for development, testing, and integration.
- HAL-FORMS describes available actions within the runtime representation context.
- HAL provides links and embedded resources for client navigation.

You do not need to drop OpenAPI just because you use HAL-FORMS. Static API documentation remains helpful for developers, while runtime templates help clients discover actions based on the current resource.

## 11. Limitations to Consider

### 11.1. Metadata Does Not Replace Server-Side Validation

Clients can use `required`, `regex`, `minLength`, or `max` for preliminary checks. However, requests can still be modified manually or sent by clients that ignore templates.

The server must validate data, check permissions, and apply business rules independently.

### 11.2. Affordances Are Not an Authorization Mechanism

The server can publish an update affordance only when the user has suitable permissions. That keeps the UI from showing unavailable actions.

However, hiding links or templates does not stop a client from calling the endpoint directly. The controller or service must still verify permissions on every request.

### 11.3. Templates Do Not Describe the Full UI Experience

HAL-FORMS does not dictate layout, colors, field grouping order, complex interactions, or all UI behavior. Clients can apply their own rendering rules based on metadata.

### 11.4. Client Compatibility Must Be Managed

When renaming properties or relations, clients may no longer find fields. When changing HTTP methods or targets, clients may send invalid requests.

Treat templates as part of the public API contract. Test important templates and manage compatibility changes just as you would for response bodies.

### 11.5. Caching Must Account for Media Type and Locale

The same URI can return HAL or HAL-FORMS depending on the `Accept` header. If titles and prompts are internationalized, responses also depend on `Accept-Language`.

Therefore, when using shared caches, ensure cache keys or `Vary` policies distinguish the corresponding representation variants. Otherwise, a client might mistakenly receive HAL instead of HAL-FORMS or receive prompts in another language.

## 12. Testing HAL-FORMS with MockMvc

A test should confirm the response actually contains the required template and metadata.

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
    void exposesCreateCustomerTemplate() throws Exception {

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
                .value("application/json"));
    }
}
~~~

This example assumes the controller and assembler are configured as in section 7. Depending on the Spring Boot version, bean mocking may use `@MockitoBean` instead of `@MockBean`.

Common imports:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

If you need to inspect individual property metadata, parse the JSON response and locate elements by the `name` field instead of relying on array element order.

### 12.1. Testing HAL Representations

Also confirm that a client requesting HAL receives a response without HAL-FORMS templates:

~~~java
mvc.perform(get("/customers")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates").doesNotExist());
~~~

This test protects content negotiation and helps catch accidental responses with the wrong media type.

### 12.2. Testing Actual Requests

A template describes a request; it does not prove the endpoint handles the request properly. Write separate tests for the POST action:

~~~java
mvc.perform(post("/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaTypes.HAL_JSON)
        .content("""
            {
              "name": "Nguyen An",
              "email": "an@example.com",
              "birthdate": "1995-04-12"
            }
            """))
    .andExpect(status().isCreated());
~~~

Request tests confirm the endpoint enforces validation and business logic. Template tests confirm metadata accurately describes the action. Both kinds of tests protect different parts of the contract.

## 13. Common Pitfalls When Choosing HAL-FORMS

| Mistake | Consequence | Resolution |
|---|---|---|
| Using HAL-FORMS for a read-only API | Template metadata adds no value | Use HAL if only links are needed |
| Assuming every client understands `_templates` | Clients do not know how to submit forms | Verify media type support capabilities |
| Thinking HAL-FORMS renders HTML automatically | No real UI is produced | Build clients capable of interpreting templates |
| Using response DTOs as input models | Forms may include non-editable fields | Use dedicated request DTOs |
| Treating required and regex as security | Invalid requests can still be submitted | Validate and check permissions on the server |
| Publishing affordances to every user | Displays unavailable actions | Create affordances based on state and permissions |
| Assuming templates describe the entire UI | Lacks custom layout and behavior | Implement UI logic on the client |
| Not testing Accept | Returns the wrong representation | Test HAL and HAL-FORMS separately |
| Renaming properties without checking clients | Clients can no longer populate fields accurately | Manage templates as public contracts |
| Not distinguishing cache entries by locale | Prompts or titles appear in the wrong language | Configure caching with appropriate headers |

## 14. Decision and Implementation Workflow

When evaluating whether an API should use HAL-FORMS, follow this sequence:

1. Determine whether clients need runtime action discovery or only need to follow links.
2. Confirm there are actions accepting input payloads such as POST, PUT, or PATCH.
3. Verify clients can parse `application/prs.hal-forms+json` and send the corresponding HTTP methods.
4. If runtime forms are needed, design dedicated request DTOs for each action.
5. Add validation annotations and required metadata to input models.
6. Attach affordances to appropriate links in representations.
7. Enable HAL-FORMS and test content negotiation.
8. Add prompts, placeholders, options, and translations where beneficial.
9. Enforce authorization and validation on the server independently of metadata.
10. Test templates, actual requests, HAL fallback, and key clients.
11. Account for caching by `Accept` and `Accept-Language`.
12. Track template changes as API contract changes.

## 15. Conclusion

HAL-FORMS fits when an API needs to publish input-driven actions and form metadata at runtime. It is particularly useful for generic clients, UIs dependent on resource state, and systems where multiple clients share action descriptions. Spring HATEOAS combines controller affordances with input metadata to produce `_templates`, including HTTP method, target, content type, and properties.

For read-only APIs, fixed-UI clients, or clients without HAL-FORMS support, HAL and separate contract documentation can serve better. HAL-FORMS also does not replace frontends, validation, or authorization. Choose it when the benefits of action discovery and runtime form generation outweigh the cost, then test templates alongside real requests to keep the API contract consistent.

## References

- [Spring HATEOAS Reference — HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): HAL-FORMS characteristics, configuration, and templates.
- [Spring HATEOAS Reference — Defining HAL-FORMS metadata](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms.metadata): template attributes, property metadata, and options.
- [Spring HATEOAS Reference — Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances): attaching affordances to links from controller methods.
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/): media type structure and `_templates`.
