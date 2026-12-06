# Mapping Input Data from HTTP Requests

## 1. What Types of Data Can an HTTP Request Carry?

A **Spring Web Flow** (`SPRING_WEB_FLOW`) application typically starts a journey at a URL like `/registration` and continues across multiple requests as the user fills out forms, reviews, and confirms. On each request, the client can send various kinds of data: a product code in the query string, an ID in the path, form fields, headers identifying the channel, cookies, uploaded files, or a JSON body.

To launch flows properly and bind forms safely, you need to understand **where data comes from, which component reads it, and how long it lives**.

Three mechanisms are commonly used in the same application:

- **Spring MVC argument binding:** Controllers receive data via `@RequestParam`, `@PathVariable`, `@RequestHeader`, `@ModelAttribute`, `@RequestBody`, and related annotations.
- **Spring Web Flow input mapping:** When a new flow is launched, `FlowHandlerAdapter` creates an input map; `<input>` elements declare the flow's input contract.
- **Web Flow request parameters and view binding:** During a flow request, the `requestParameters` expression reads current HTTP parameters; a `view-state` can bind form fields into the execution's model.

These mechanisms are related but not identical. For example, `@RequestParam("productId")` is how a controller method receives a parameter; `<input name="productId"/>` is how a flow declares an input; `requestParameters.productId` is how an expression inside a flow reads the current request parameter.

> **Rule of thumb:** Determine whether data is input to **launch a flow**, data submitted in **a view-state postback**, or data meant for **a dedicated controller**. Only then choose the mapping mechanism and scope.

This lesson belongs to the **Spring MVC Integration** chapter of the `SPRING_WEB_FLOW` module. The module covers modeling multi-step journeys with states, events, transitions, and subflows, while practicing form binding, validation, scopes/sessions, Spring MVC integration, testing, and error recovery. Accordingly, this lesson focuses on the HTTP → handler → flow input → model boundary.

### Learning Objectives

After this lesson, you will be able to:

1. Classify query parameters, path variables, form fields, headers, cookies, multipart uploads, and JSON bodies.
2. Choose the appropriate Spring MVC annotation for each data source.
3. Explain how `FlowHandlerMapping` and `FlowHandlerAdapter` pass requests into a flow.
4. Declare flow inputs using `<input>` and convert data types.
5. Read request parameters using `requestParameters` in expressions.
6. Customize `FlowHandler` to accept only allowlisted inputs.
7. Bind forms to a `view-state` model with converters, validators, and safe field allowlists.
8. Test request mapping, validation, security, and missing/invalid-type input cases.

## 2. Classifying Data in an HTTP Request

A request can carry data in several places:

| Data source | Example | Common Spring MVC mechanism | Meaning for Web Flow |
| --- | --- | --- | --- |
| Path segment | `/products/42` | `@PathVariable` in a controller | May be part of the path used to resolve the flow ID; does not automatically become a flow input |
| Query string | `?productId=42&campaign=email` | `@RequestParam` | Included in the input map by default when launching a flow |
| Form URL-encoded | `email=a%40b.test` | `@RequestParam` or `@ModelAttribute` | Can be bound to a `view-state` model |
| Request header | `X-Channel: mobile` | `@RequestHeader` | Requires a custom handler or controller to pass into flow input |
| Cookie | `locale=vi` | `@CookieValue` | Does not automatically become a flow input by default |
| JSON body | `{"email":"a@b.test"}` | `@RequestBody` + `HttpMessageConverter` | Not automatically parsed into flow inputs by default `FlowHandlerAdapter` |
| Multipart file | `multipart/form-data` | `MultipartFile`, `@RequestPart` | Requires `MultipartResolver` and appropriate flow/view binding |

In the Servlet API, query strings and form data are combined into the request parameter map. Thus Spring MVC's `@RequestParam` in Servlet MVC reads both query parameters and form fields; multipart fields are also supported when a resolver is configured. A JSON body is a separate source, typically read via `HttpMessageConverter` and `@RequestBody`.

**Not everything sent by a client is trustworthy.** Path IDs, prices, user IDs, roles, custom headers, and hidden fields must all be validated before being used in business logic.

## 3. Spring MVC: Mapping Requests to Controller Methods

Spring MVC uses `DispatcherServlet` to receive requests and pick a handler. When a request maps to a controller, argument resolvers extract data according to annotations on method parameters.

### 3.1. @RequestParam: Query Parameters and Form Fields

`@RequestParam` reads Servlet request parameters, including query strings and form data:

```java
@Controller
@RequestMapping("/products")
public class ProductController {

    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    public String show(
            @RequestParam("productId") long productId,
            @RequestParam(name = "campaign", required = false) String campaign,
            Model model) {

        model.addAttribute("product",
                productService.findRequired(productId));
        model.addAttribute("campaign", campaign);
        return "products/detail";
    }
}
```

Request:

```http
GET /products?productId=42&campaign=email HTTP/1.1
Host: shop.example.test
```

Spring converts `productId` to `long`. By default, `@RequestParam` is required; set `required=false` or use `Optional<T>` when the parameter may be absent.

When the same name appears multiple times, you can bind a list or array:

```java
@GetMapping("/compare")
public String compare(
        @RequestParam("id") List<Long> productIds,
        Model model) {
    model.addAttribute("products", productService.findAll(productIds));
    return "products/compare";
}
```

Example URL: `/products/compare?id=10&id=20`. Limit the number of items and verify access permissions for each ID before querying.

### 3.2. @PathVariable: Data in the Path

`@PathVariable` reads variables from a URI template:

```java
@GetMapping("/{productId}")
public String detail(@PathVariable("productId") long productId,
                     Model model) {
    model.addAttribute("product",
            productService.findRequired(productId));
    return "products/detail";
}
```

With URL `/products/42`, `productId` is `42`.

**In a controller**, Spring MVC recognizes `productId` as a path variable via `@GetMapping("/{productId}")`. **In a flow URL**, `FlowHandlerMapping` typically uses the path to locate the flow definition ID. There is no `@PathVariable` method parameter automatically injected into flow input. If you need a path ID as business data, use a custom handler or an appropriate controller/entry point to extract and pass it into the input map.

### 3.3. @RequestHeader and @CookieValue

Headers can carry locale, client type, or correlation IDs:

```java
@GetMapping("/channel")
public String channel(
        @RequestHeader(name = "X-Channel", required = false) String channel,
        @CookieValue(name = "locale", required = false) String locale,
        Model model) {

    model.addAttribute("channel", channel);
    model.addAttribute("locale", locale);
    return "channel/index";
}
```

Headers and cookies are client-supplied data. Never use `X-User-Id` or a custom cookie as proof of an authenticated user. Identity must come from an authenticated security context or principal.

### 3.4. @ModelAttribute: Binding Request Parameters to an Object

`@ModelAttribute` fits multi-field forms:

```java
public class ContactForm {
    @NotBlank
    private String fullName;

    @NotBlank
    @Email
    private String email;

    // getter/setter
}
```

```java
@Controller
@RequestMapping("/contact")
public class ContactController {

    @GetMapping
    public String form(Model model) {
        model.addAttribute("contactForm", new ContactForm());
        return "contact/form";
    }

    @PostMapping
    public String submit(
            @Valid @ModelAttribute("contactForm") ContactForm form,
            BindingResult bindingResult) {

        if (bindingResult.hasErrors()) {
            return "contact/form";
        }

        // Only call the service after form data passes validation.
        return "redirect:/contact/received";
    }
}
```

`BindingResult` must immediately follow the validated argument. `@ModelAttribute` creates or retrieves the object from the MVC model and binds request parameters to bindable properties. It is not the same mechanism as `model="contactForm"` in Web Flow; that mechanism is explained in section 9.

### 3.5. @RequestBody: Reading a JSON/XML Body

For REST APIs, the body is typically deserialized into a DTO via `HttpMessageConverter`:

```java
@RestController
@RequestMapping("/api/registrations")
public class RegistrationApiController {

    private final RegistrationService registrationService;

    public RegistrationApiController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public RegistrationReceipt create(
            @Valid @RequestBody RegistrationCommand command) {
        return registrationService.register(command);
    }
}
```

Example request:

```http
POST /api/registrations HTTP/1.1
Content-Type: application/json

{
  "fullName": "An Nguyen",
  "email": "an@example.test"
}
```

`@RequestBody` reads the request body; `@RequestParam` does not automatically deserialize JSON bodies. In Spring MVC 6.2, `@RequestBody` validation can raise `MethodArgumentNotValidException` or `HandlerMethodValidationException` depending on method signatures and constraint declarations. Controllers/APIs must handle these errors properly.

### 3.6. @RequestPart and Multipart

When a form submits files alongside structured data, use `multipart/form-data` and a `MultipartResolver`:

```java
@PostMapping(path = "/documents", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public String upload(
        @RequestPart("metadata") @Valid DocumentMetadata metadata,
        @RequestPart("file") MultipartFile file) {

    documentService.store(metadata, file);
    return "redirect:/documents";
}
```

`@RequestPart` reads one part of a multipart request and can apply a message converter to that part. If you only need a file upload in an MVC controller, `@RequestParam("file") MultipartFile` is also common.

## 4. Request Flow When a URL Is Handled by Web Flow

In an application combining Spring MVC and Web Flow, a flow acts as a handler coordinated by `DispatcherServlet`.

```mermaid
sequenceDiagram
    actor B as Browser
    participant D as DispatcherServlet
    participant M as FlowHandlerMapping
    participant A as FlowHandlerAdapter
    participant E as FlowExecutor
    participant R as FlowDefinitionRegistry
    participant F as FlowExecution

    B->>D: GET /spring/registration?productId=42
    D->>M: Find handler by request path
    M->>R: Look up flow ID registration
    R-->>M: Flow definition
    M-->>D: Flow handler
    D->>A: Handle flow request
    A->>A: Create execution input map
    A->>E: Launch flow
    E->>F: Initialize execution
    F-->>E: Enter view-state
    E-->>A: View / execution URL
    A-->>D: ModelAndView or redirect
    D-->>B: HTTP response
```

Components:

| Component | Responsibility |
| --- | --- |
| `DispatcherServlet` | Spring MVC entry point |
| `FlowHandlerMapping` | Maps request paths to flow definitions by ID |
| `FlowHandlerAdapter` | Executes flow handlers, decides launch vs. resume, and calls the executor |
| `FlowHandler` | Customizes flow ID, input map, outcomes, and exceptions |
| `FlowExecutor` | Coordinates flow executions |
| `FlowDefinitionRegistry` | Looks up flow definitions |
| `FlowExecutionRepository` | Saves/restores executions by key and persistence configuration |

For example, servlet mapping `/spring/*` with flow ID `registration` typically yields external URL `/spring/registration`. When a flow URL is recognized, `FlowHandlerMapping` looks up the corresponding definition ID in the registry. If no matching flow exists, MVC continues querying subsequent handler mappings in order.

**A flow's URL is not equivalent to a controller method.** State IDs such as `enterDetails` or `review` are managed inside the execution, whereas the path typically identifies the flow.

## 5. How Default FlowHandlerAdapter Maps Request Parameters

When a request starts **a new flow execution**, `FlowHandlerAdapter` builds an input map to pass into the flow.

Per Spring Web Flow 3.0.2, by default:

- The flow ID is derived from the matching path portion of the request URI via the flow URL handler.
- **All current request parameters** are placed into the flow execution input map upon launch.
- The flow definition declares which inputs it accepts using `<input>` elements.
- When an execution already exists, the adapter uses the execution key to resume instead of treating every request as a fresh launch.

Example:

```http
GET /spring/registration?productId=42&campaign=email HTTP/1.1
Host: shop.example.test
```

If the servlet mapping is `/spring/*`, the flow ID can be resolved as `registration`. By default, the launch input map contains request parameters `productId` and `campaign`. The flow definition decides which inputs belong to its contract.

### 5.1. The Request Parameter Map Is Not the Entire HTTP Request

The default input map above covers Servlet **request parameters**. It does not mean Web Flow automatically:

- Deserializes JSON bodies into objects.
- Copies all headers into flow inputs.
- Copies all cookies into flow inputs.
- Turns every URI segment into a named input.
- Verifies that client-sent values are valid or authorized.

When you need other data sources, use a custom `FlowHandler` or a clearly designed controller/entry point.

### 5.2. The Input Map Serves Only New Launches

Distinguish clearly:

- **Flow input:** data passed when launching a new execution, per the flow's contract.
- **`requestParameters`:** parameters of the HTTP request currently being processed. Readable during launch or any subsequent resume request.
- **`flowScope`:** data surviving across the flow session, suitable for values needed across multiple steps.
- **Event ID:** navigation signals such as `next`, `cancel`, `confirm`; not a business input.

If you need to preserve `campaign` across multiple view-states, declare a flow input so it is stored in flow scope rather than re-reading the query string at each step and assuming the parameter is still present.

## 6. Declaring Flow Inputs with `<input>`

`<input>` declares an input attribute in the flow's contract:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="productId" type="long" required="true" />
    <input name="campaign" />

    <!-- States declared below. -->
</flow>
```

Meaning:

| Attribute | Effect |
| --- | --- |
| `name` | Name of the input in the flow |
| `type` | Target type; Web Flow converts the value if needed |
| `required` | Requires the input not to be null/empty |
| `value` | Expression specifying where to assign the input value |

Input values are stored in flow scope under their names. Hence, in the flow above, expressions can read `productId` and `campaign` after launch.

### 6.1. Input Type Conversion

If the request sends `productId=42`, the initial HTTP value is usually a string. With `type="long"`, Web Flow converts it to the corresponding numeric type.

```xml
<input name="productId" type="long" required="true" />
<input name="pageSize" type="int" />
<input name="activeOnly" type="boolean" />
```

Type names can use basic type aliases supported by the conversion service. If you need a custom domain type, register an appropriate converter and verify it is wired into flow builder services.

If a user sends `productId=abc`, conversion fails. Never let a type conversion failure turn into a null ID and proceed to call a service; handle the input error/exception and respond clearly.

### 6.2. Mapping Inputs to Target Expressions via value

The `value` attribute specifies a target expression to receive the input:

```xml
<input name="productId"
       type="long"
       value="flowScope.requestContext.productId"
       required="true" />
```

This example assumes `flowScope.requestContext` already exists and has a writable `productId` property. When you do not need to assign onto another object, a plain input name is clearest:

```xml
<input name="productId" type="long" required="true" />
```

When using `value`, ensure the target object is already initialized and its property is writable. Do not confuse `value` with the query parameter name; it is a destination expression in the flow context.

### 6.3. Required vs. Optional Inputs

```xml
<input name="productId" type="long" required="true" />
<input name="campaign" />
<input name="referralCode" required="false" />
```

`productId` is required to launch. `campaign` and `referralCode` may be absent. For optional inputs, the flow must handle null/empty cases rather than assuming clients always send them.

**Being contractually required does not mean business-valid.** A `productId` that converts to `long` cleanly may still not exist, be discontinued, or be inaccessible to the user. Services must verify further.

## 7. Reading Request Parameters with requestParameters

Web Flow provides the special EL variable `requestParameters` to access HTTP parameters of the current request.

Example:

```xml
<view-state id="searchProducts" view="catalog/search">
    <transition on="sort">
        <set name="flowScope.searchCriteria.sortBy"
             value="requestParameters.sortBy" />
    </transition>
</view-state>
```

When the user submits `sortBy=price` alongside the `sort` event, the transition reads the current value and updates the search criteria.

### 7.1. requestParameters vs. Flow Inputs

| Criterion | Flow input | `requestParameters` |
| --- | --- | --- |
| Timing | When launching a new execution | Every request processed by the flow |
| Source | Input map passed at launch | Current request parameters |
| Lifecycle | Stored in flow scope by input name or expression mapping | Tied to the current request |
| Used for | IDs, initial context, startup parameters | Filters, sorting, pagination, or current submit values |
| After stepping forward | Can be read again from flow scope | Should not assume later requests resend it |

For example, `productId` identifying the product for the entire wizard should be a flow input. `sortBy` used for a single result filter can be read from `requestParameters` when the corresponding event is sent.

### 7.2. Saving a Request Parameter to a Scope When Persistence Is Needed

If you want to keep a value across subsequent requests, copy it into the appropriate scope:

```xml
<transition on="applyFilter">
    <set name="flowScope.searchCriteria.keyword"
         value="requestParameters.keyword" />
</transition>
```

`flowScope` fits when search criteria must survive across multiple states. If only needed for the current view, use `viewScope`. Do not use `requestScope` if the value must outlive the current HTTP request.

### 7.3. Accessing Multiple Values with the Same Name

A Servlet request can contain multiple parameter values under one name, such as checkboxes or `id=10&id=20`. If you need a list, use an appropriate mechanism to read **parameter values** in integration code or bind into a collection type supported by a converter. Do not assume accessing a single `requestParameters.id` property always yields the full array of values.

## 8. Event Parameters Are Not Business Data

Web Flow recognizes events from special parameters:

- `_eventId=next`: fires event `next`.
- `_eventId_next`: submit button whose name begins with `_eventId_`; the suffix is the event ID.
- `_eventId_cancel`: fires event `cancel`.

Form example:

```html
<form method="post" action="${flowExecutionUrl}">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

`flowExecutionUrl` is the current execution URL of the view-state. In JSP, Thymeleaf, or other template engines, render the URL safely according to the application's view technology.

**Event IDs are navigation signals, not trusted data.** A user can craft a request and send `_eventId_confirm` directly. The flow should only process an event if a valid transition exists on the current state; services must still verify permissions and business rules.

## 9. Form Binding in view-state vs. Flow Input Mapping

Flow inputs receive data at **launch**. Form binding updates the model when the user **submits a view-state**.

Example:

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft" />

<view-state id="enterDetails"
            view="registration/details"
            model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
    </binder>
    <transition on="next" to="review" />
    <transition on="cancel"
                to="cancelled"
                bind="false" />
</view-state>
```

When the user submits `next`:

1. Web Flow locates the execution and active `view-state`.
2. Form request parameters are bound onto the `registration` model per the binder.
3. The conversion service converts strings into required Java types.
4. Validation runs as configured.
5. If valid, the transition moves to `review`.
6. If invalid, the flow typically stays in the `view-state` to display errors.

### 9.1. Allowlisting Fields with binder

Web Flow documentation warns that without a `<binder>` declaration, all public properties of the model may be eligible for binding depending on configuration. That creates a mass assignment risk if the model contains sensitive fields such as `role`, `approved`, `accountBalance`, or `ownerId`.

Allow only properties meant to be edited by users:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
        <binding property="phone" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

Never place server-managed properties in the binder. Derive the current user's ID from the principal/security context, never from a hidden input.

### 9.2. Conversion and Validators

Web Flow can apply a conversion service to fields. For Bean Validation, configure a validator on `flow-builder-services`. Web Flow also supports convention-based validators named after the model and state.

Model example:

```java
public class RegistrationDraft implements Serializable {
    @NotBlank
    private String fullName;

    @NotBlank
    @Email
    private String email;

    // getter/setter
}
```

The flow must be configured with a compatible validator. Form validation does not replace domain validation in the service when saving the registration.

### 9.3. validate=false and bind=false

| Attribute on transition | Binding | Validation | When to use |
| --- | --- | --- | --- |
| Default | Yes | Yes | Advance when form is valid |
| `validate="false"` | Still runs | No | Back button allowing users to skip validation |
| `bind="false"` | No | No | Cancel button that does not need to read form inputs |

Example:

```xml
<transition on="back" to="previousStep" validate="false" />
<transition on="cancel" to="cancelled" bind="false" />
```

Choose according to intent: if you want to keep changes the user just typed when going back, `validate="false"` may fit; if you want to discard an invalid form completely when canceling, use `bind="false"`.

## 10. Custom FlowHandler to Map Headers or Allowlist Inputs

By default, when launching a flow, `FlowHandlerAdapter` copies all request parameters into the input map. If you only want a specific subset or need to extract headers, supply a custom `FlowHandler`.

Example:

```java
package com.example.webflow;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.stereotype.Component;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

@Component("registration")
public class RegistrationFlowHandler extends AbstractFlowHandler {

    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        MutableAttributeMap<Object> input = new LocalAttributeMap<>();

        String productId = request.getParameter("productId");
        if (productId != null) {
            input.put("productId", productId);
        }

        String campaign = request.getParameter("campaign");
        if (campaign != null) {
            input.put("campaign", campaign);
        }

        String channel = request.getHeader("X-Channel");
        if (channel != null) {
            input.put("channel", channel);
        }

        return input;
    }
}
```

Bean name `registration` matches flow ID `registration`. The handler constructs an allowlisted input map containing `productId`, `campaign`, and `channel`. The flow definition can declare:

```xml
<input name="productId" type="long" required="true" />
<input name="campaign" />
<input name="channel" />
```

If `createExecutionInputMap` returns a non-null map, that map is used as flow input. If it returns `null`, the adapter falls back to its default behavior of copying request parameters.

### 10.1. Why Allowlist Inputs?

Consider a request with extra parameters:

```http
GET /spring/registration?productId=42&campaign=email&isAdmin=true&approved=true
X-Channel: web
```

The custom handler passes only `productId`, `campaign`, and `channel` into flow inputs. All other parameters are excluded from the input map. This provides a useful input control layer, though it **does not replace authorization/validation**: a user could still pass a non-existent or unauthorized product ID.

### 10.2. Reading Path Segments, Headers, and Cookies

If data lives in headers, cookies, or paths, the handler can read from `HttpServletRequest` and populate the map per contract:

```java
String channel = request.getHeader("X-Channel");

String locale = request.getLocale().toLanguageTag();

String sessionHint = request.getParameter("sessionHint");
```

If you need cookies, inspect `request.getCookies()` and pick the exact cookie by name. Never dump all cookies or session data into the flow. Never trust client-set headers like `X-User-Id` to identify a principal.

### 10.3. When Should a Custom Handler Choose the Flow ID?

`FlowHandler` is also an extension point for customizing flow ID, outcome, and exception handling. By default, the flow ID is derived from the request path. Customize it only when the URL cannot map directly to a registry ID or the application requires a special routing rule.

Do not create a custom handler merely to turn a query parameter into a flow ID when standard URL mapping is already clear. Custom handlers should address concrete needs such as allowlisting inputs, injecting valid headers, or handling outcomes/exceptions.

## 11. JSON Request Bodies and Web Flow

This is one of the easiest boundaries to confuse:

- A Spring MVC controller can accept JSON using `@RequestBody` and deserialize it into a DTO via `HttpMessageConverter`.
- Default `FlowHandlerAdapter` builds the flow input map from **request parameters**. It does not automatically deserialize JSON bodies into flow input attributes.
- `requestParameters` is also the request parameter map, not a JSON body object.

If a client sends:

```http
POST /spring/registration HTTP/1.1
Content-Type: application/json

{
  "productId": 42,
  "fullName": "An Nguyen"
}
```

Do not assume the flow can read `requestParameters.productId` from that JSON body. Choose one of these approaches:

1. If this is a REST API, use `@RestController` + `@RequestBody` to deserialize, validate, and call an application service.
2. If you need to launch a flow from JSON, build dedicated integration using a configured message converter / `ObjectMapper` to read the body and construct an allowlisted flow input map.
3. If the data can be sent as form/query data, use standard request parameters and flow input mapping.

Never read the raw body stream manually multiple times. The request body is a stream; once a filter or handler consumes it, downstream components may not be able to read it again. Design a clear single place to deserialize, validate, and translate DTOs into the input contract.

### 11.1. Controller-as-Entry-Point Pattern

A controller can accept JSON and invoke a dedicated use case:

```java
@RestController
@RequestMapping("/api/registration-requests")
public class RegistrationRequestController {

    private final RegistrationService registrationService;

    public RegistrationRequestController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public RegistrationReceipt submit(
            @Valid @RequestBody RegistrationCommand command,
            Principal principal) {

        return registrationService.register(
                command,
                principal.getName());
    }
}
```

This example returns a business result directly via REST; it **does not automatically start a Web Flow**. If the requirement is to start a flow execution from a DTO, use appropriate integration/APIs to launch it with an input map rather than assuming `FlowHandlerAdapter` handles `@RequestBody`.

## 12. Multipart File Uploads

Spring Web Flow supports file uploads together with Spring MVC's `MultipartResolver`. Forms must set `enctype="multipart/form-data"`:

```html
<form method="post"
      enctype="multipart/form-data"
      action="${flowExecutionUrl}">
    <input type="file" name="document" />
    <button type="submit" name="_eventId_upload">Upload</button>
</form>
```

When `MultipartResolver` is configured properly, the field can bind to a model property of type `MultipartFile`. A transition action processes the file:

```xml
<view-state id="uploadDocument"
            view="registration/upload"
            model="uploadHandler">
    <transition on="upload" to="review">
        <evaluate expression="uploadHandler.processFile()" />
    </transition>
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

Illustrative model:

```java
public class UploadHandler implements Serializable {

    private static final long serialVersionUID = 1L;

    private transient MultipartFile document;

    public MultipartFile getDocument() {
        return document;
    }

    public void setDocument(MultipartFile document) {
        this.document = document;
    }

    public void processFile() {
        // Validate and persist the file via a service.
    }
}
```

Never keep a `MultipartFile` or upload stream long-term inside flow scope/snapshots. Process the file in the immediate request, verify size, MIME/content type, filename, and payload, then store the file in storage and keep only its durable ID/metadata in the flow.

## 13. Security When Mapping Input Data

HTTP data is untrusted, even when the URL was generated by the application.

### 13.1. Do Not Bind Entire Domain Objects from the Client

If a model contains `ownerId`, `role`, `approved`, or `totalAmount`, never allow the form to overwrite those fields. Use a form DTO and a binder allowlist:

```xml
<view-state id="enterDetails" model="registration">
    <binder>
        <binding property="fullName" />
        <binding property="email" />
        <binding property="phone" />
    </binder>
</view-state>
```

All other properties remain managed by the server/service.

### 13.2. Never Take User Identity from Request Parameters

Do not write:

```xml
<evaluate expression="registrationService.register(registration, requestParameters.userId)" />
```

Instead, use the authenticated principal:

```xml
<evaluate expression="registrationService.register(registration, currentUser.name)"
          result="flowScope.receipt" />
```

`currentUser` represents the current principal from the security context. The service must still verify resource access permissions.

### 13.3. Do Not Trust Arbitrary Headers or Cookies

An `X-Channel` header can be used for UI channel analytics, but never use arbitrary headers to grant privileges. A locale cookie can choose the display language, but must never replace secure session/authentication tokens.

### 13.4. CSRF and HTTP Methods

State-changing forms should use POST and be protected by CSRF per Spring Security configuration. Never use GET to perform writes or business confirmations. A flow event ID is not a CSRF token.

### 13.5. Validate at Both Web and Domain Layers

- Binding/conversion checks whether data converts to the target type.
- Validators check form/model constraints.
- Services/domain logic enforce invariants and permissions at execution time.
- Database constraints protect data invariants under concurrent requests.

No single layer replaces the others.

## 14. Complete Example: Launching a Flow with Query Inputs and Binding Forms

Requirement: a product page has a **Register for Consultation** button. Clicking it opens the `registration` flow with `productId` and `campaign`. The user enters full name/email, reviews, and submits the registration.

### 14.1. Launch Request

```http
GET /spring/registration?productId=42&campaign=email HTTP/1.1
Host: shop.example.test
```

`FlowHandlerMapping` resolves flow ID `registration`. `FlowHandlerAdapter` creates an input map from request parameters. The flow contract accepts the two declared inputs.

### 14.2. Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="productId" type="long" required="true" />
    <input name="campaign" />

    <on-start>
        <evaluate
            expression="registrationService.createDraft(productId, currentUser.name)"
            result="flowScope.registration" />
    </on-start>

    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="email" required="true" />
        </binder>
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enterDetails" validate="false" />
        <transition on="confirm" to="submitRegistration" />
    </view-state>

    <action-state id="submitRegistration">
        <evaluate
            expression="registrationService.submit(registration, campaign)"
            result="flowScope.receipt" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed">
        <output name="registrationId" value="receipt.registrationId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

`registrationService` and `RegistrationDraft` are application components. `createDraft` takes the product ID from flow input and the principal identity; the service must verify the product exists and the user is allowed to register. `submit` must re-validate data and guard against duplicate submissions using proper idempotency/transactions.

### 14.3. Form View

```html
<form method="post" action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <input id="fullName" name="fullName" type="text" required />

    <label for="email">Email</label>
    <input id="email" name="email" type="email" required />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

When the user submits, the request carries form fields and the event ID. Web Flow binds fields onto `registration` per the view-state's binder. `productId` and `campaign` were already stored at launch, so the browser does not need to resend them at every step.

### 14.4. Data Journey

```mermaid
flowchart TD
    A["GET /registration?productId=42&campaign=email"] --> B["FlowHandlerAdapter"]
    B --> C["Execution input map"]
    C --> D["Flow <input> contract"]
    D --> E["productId, campaign in flow scope"]
    E --> F["on-start: createDraft(productId, currentUser)"]
    F --> G["view-state enterDetails"]
    G --> H["POST form + _eventId_next"]
    H --> I["Bind/convert/validate registration"]
    I --> J["review"]
    J --> K["confirm"]
    K --> L["submit(registration, campaign)"]
    L --> M["end-state completed + registrationId"]
```

This data path contains three distinct types of input:

- `productId` and `campaign` are launch-time flow inputs.
- `fullName` and `email` are form values bound to the model in a `view-state`.
- `_eventId_next` and `_eventId_confirm` are navigation events.

## 15. Testing Request Mapping

Do not stop at verifying that the flow XML parses. Verify that data travels from the HTTP request to the exact contract and model.

### 15.1. Testing Flow Inputs

| Request/input | Expectation |
| --- | --- |
| `productId=42` | Input is converted to `long` and available in the flow |
| Missing `productId` | Required input fails; launch is rejected per configured error handling |
| `productId=abc` | Conversion fails; draft creation service is never called |
| `campaign=email` | Flow can read `campaign` after launch |
| Extra `isAdmin=true` | Not bound to sensitive attributes; custom handler can exclude it from input map |

### 15.2. Testing requestParameters

- Launch the flow with `campaign=email` and verify the flow input holds the value.
- Send a resume request with only the `next` event; do not assume query parameter `campaign` is resent.
- Send event `sort` with `sortBy=price`; expression `requestParameters.sortBy` reads that request's value.
- Omit `sortBy`; handle the missing value per contract without unexpected null errors.

### 15.3. Testing Form Binding and Validation

- Submit valid `fullName` and `email`; flow transitions to `review`.
- Submit missing email; flow stays in `enterDetails` and displays errors.
- Submit a property excluded from the binder such as `isAdmin`; confirm the model is unchanged.
- Submit event `cancel` when the form has errors; transition `bind="false"` still allows cancellation.
- Submit invalid number/date formats; verify conversion errors render cleanly.

### 15.4. Testing MVC Controller Mapping

For standalone controllers, use `MockMvc` or integration tests to verify:

- `@RequestParam` reads query/form fields and converts types properly.
- `@PathVariable` extracts the expected path segment.
- `@RequestHeader`/`@CookieValue` handle absent values safely.
- `@ModelAttribute` binds data and `BindingResult` captures errors.
- `@RequestBody` deserializes JSON and validation returns appropriate errors.
- `@RequestPart` receives multipart parts when a resolver is configured.

### 15.5. Testing Custom FlowHandler

- Handler bean name matches flow ID.
- Only allowlisted inputs are placed in the map.
- Missing headers/cookies are handled safely.
- Invalid input types do not invoke services.
- When the handler returns a map, excluded request parameters cannot accidentally slip in.
- When the handler returns null, verify the adapter's default input map behavior.

## 16. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Flow does not receive `productId` | Missing `<input>` declaration or URL omits query/form parameter | Request URL, input contract, flow ID |
| Wrong flow ID | Confused path variable with flow ID or servlet mapping | `FlowHandlerMapping`, `pathInfo`, registry ID |
| `productId` is String while service expects long | Missing `type` or converter | `<input type="long">`, conversion service |
| Required input missing | Client omitted it or custom handler filtered it out | Input map and `required` |
| `requestParameters.campaign` is null on next step | Current request did not resend parameter | Store `campaign` in flow input/`flowScope` |
| JSON fields missing inside flow | Default handler does not parse JSON bodies | Use `@RequestBody` controller or custom integration |
| Header not passed into flow | Default input map only reads request parameters | Custom `FlowHandler` |
| Sensitive field overwritten | Binder allows too many properties | Declare `<binder>` allowlist |
| Validation does not block transition | Validator not configured or transition disables validation | Flow builder services, `validate` |
| Submit button fails to trigger transition | Misnamed event parameter or state lacks transition | `_eventId`, current state, flow XML |
| Uploaded file is null | Missing `MultipartResolver` or wrong `enctype` | `multipart/form-data`, resolver, property name |
| Session/key expired on submit | Execution repository no longer has snapshot/session | Execution key, session, error handling |
| Client-supplied user ID trusted | Used request parameter instead of principal | `currentUser`/Spring Security, service authorization |
| Query values reused as trusted data | Skipped re-validation/authorization | Domain service and database |

## 17. Sequential Debugging Procedure

When a flow does not receive expected data, check layer by layer:

1. **HTTP request:** Are URL, method, query string, content type, form fields, headers, and cookies correct?
2. **Servlet mapping:** Does `DispatcherServlet` receive the request?
3. **Handler mapping:** Did the request hit a controller or `FlowHandlerMapping`?
4. **Flow ID:** Does the registry hold a definition matching the path?
5. **Input map:** Did the default adapter or a custom handler build the map? Which keys are present?
6. **Flow input contract:** Do `<input>` names, types, `required`, and `value` mappings match?
7. **Expressions:** Is `requestParameters` reading the current request as intended?
8. **Form binding:** Do the model, binder, and property names match the view?
9. **Conversion/validation:** Are type converters and validators active?
10. **Service:** Does business logic verify permissions, invariants, and latest state?

Log flow ID, state, event, input names, and conversion outcomes safely. Never log raw passwords, CSRF tokens, session IDs, or full request bodies containing sensitive data.

## 18. Design Checklist

Before adding an input to a flow:

1. Identify whether data comes from path, query, form, header, cookie, JSON, or multipart.
2. Decide whether the request belongs to an MVC controller or a `FlowHandler`.
3. For flow launch inputs, declare `<input>` with explicit type and `required`.
4. If allowlisting or headers are required, use a custom `FlowHandler` to build a controlled input map.
5. Use `requestParameters` for single-request parameters; store into scope if needed across requests.
6. Distinguish event IDs from business inputs.
7. Bind forms via `view-state` and allowlist properties in `<binder>`.
8. Configure conversion/validation and handle type mismatches and missing fields.
9. Never trust client-sent user IDs, roles, prices, or permissions.
10. Test request mapping, flow inputs, binder, validation, JSON/multipart, and stale executions.

### Self-Check Questions

1. Which request sources does `@RequestParam` in Spring MVC read?
2. Does `@PathVariable` in a controller automatically become a flow input?
3. How does `@RequestBody` differ from `requestParameters`?
4. From which data does default `FlowHandlerAdapter` construct the input map when launching a new execution?
5. Where does `<input name="productId" type="long"/>` store its value?
6. How does a flow input differ from `requestParameters` when the user submits the second step?
7. When do you need a custom `FlowHandler.createExecutionInputMap(...)`?
8. Why should you not rely on an `X-User-Id` header to identify the logged-in user?
9. Why should you declare `<binder>` with explicit allowed fields instead of binding all public properties?
10. How do `validate="false"` and `bind="false"` differ?
11. When uploading files, why should you not keep `MultipartFile` long-term in flow scope?
12. If a flow needs a JSON body, when should you choose a `@RequestBody` controller vs. a custom `FlowHandler`?
13. Why does an input that converts to `long` cleanly still need business validation in the service?
14. What should you test when a custom handler returns only an allowlisted set of inputs?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_input_output_mapping)
- [Spring Web Flow 3.0.2 Reference Guide — Special EL Variables: requestParameters](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_the_requestparameters_variable)
- [Spring Web Flow 3.0.2 Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_spring_mvc_integration)
- [Spring Web Flow 3.0.2 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_binding_to_a_model)
- [Spring Web Flow 3.0.2 Reference Guide — Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_specifying_bindings_explicitly)
- [Spring Web Flow 3.0.2 Reference Guide — Handling File Uploads](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_handling_file_uploads)
- [Spring Web Flow 3.0.1 Javadoc — FlowHandler](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandler.html)
- [Spring Framework 6.2 Reference — MVC Controller Method Arguments](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-methods/arguments.html)
- [Spring Framework 6.2 Reference — MVC Validation](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-validation.html)

Examples use Spring Web Flow 3.0.2 and Spring MVC on the Servlet stack. When applying them to a real project, verify your deployed Spring Framework version, servlet mapping, handler order, converters, validators, `MultipartResolver`, and security configuration.
