# Mapping Data at the Controller and Service Boundary

In an MVC application, the Controller receives data from an HTTP request and passes that request to the application processing layer. The application service executes the use case and returns a result for the Controller to build an HTML or JSON response. Both sides have different purposes: the Controller works with the web protocol and client input structures; the service works with the meaning of the operation inside the application. Therefore, data crossing this boundary needs intentional mapping.

Data mapping is the process of converting one data representation into another while preserving the meaning of the information. For example, the Controller receives `CreateOrderRequest` from JSON, retrieves the customer's identity from the authentication context, creates a `CreateOrderCommand`, and calls `CreateOrderService`. The service returns `CreateOrderResult`; the Controller converts the result into a `CreateOrderResponse` or View Model to return to the client.

Clear boundaries prevent the service from depending on `HttpServletRequest`, binding annotations, or template structures. They also keep the Controller from needing to know how entities are stored in the database. In MVC, separating input contracts, application data, and output data keeps each part able to change and be tested for its own purpose.

## 1. Why Map at the Boundary?

An order creation request might contain a recipient name, shipping address, product list, and quantities. The application service, however, needs a command expressing the intent to place an order, the authenticated customer identifier, and normalized values. After processing, the service may return an order ID, status, and creation timestamp; the API response or HTML page may need different naming, formatting, and level of detail.

If the same object is used across all steps, the UI's structure binds the service and Model. A JSON field rename could force edits to business logic. An ORM entity could accidentally be returned from the API. A form could submit extra sensitive fields that the user is not authorized to change.

Mapping separates data representations by boundary:

- **Request/Form Model:** describes data the client is permitted to send and input constraints at the web layer.
- **Command or Query:** describes a request at the application level; a command expresses intent to mutate state, while a query expresses a need to read data.
- **Business Model:** represents domain state, concepts, and rules.
- **Application Result:** represents the outcome of a use case for external adapters to handle.
- **Response DTO or View Model:** describes data permitted to return via an API or present on a View.

Not every application needs a separate class for each type. For small features, a request DTO may match a command in structure. What matters is knowing which contract they represent and not letting details from one boundary leak across into another.

## 2. Data Flow Across Controller and Service

A typical request flow can be described as follows:

```mermaid
flowchart LR
    H[HTTP Request] --> B[Binding and validation]
    B --> R[Request Model]
    R --> M[Mapper at Controller boundary]
    A[Authentication Context] --> M
    M --> C[Command / Query]
    C --> S[Application Service]
    S --> D[Business Model and repository]
    D --> S
    S --> O[Application Result]
    O --> P[Response Mapper]
    P --> V[Response DTO / View Model]
    V --> H2[HTTP Response or View]
```

Inbound, the Controller receives the request, the framework binds data into an input type, checks structure and appropriate constraints, and maps it into a command or query. The application service executes the use case using business and infrastructure components supplied via contracts.

Outbound, the service returns an application-level result. The Controller or presenter converts the result into a response DTO, View Model, redirect, or an appropriate HTTP status code. The service does not need to know whether the client requested JSON, HTML, or a specific UI type.

| Stage | Common Data Types | Question to Answer |
|---|---|---|
| HTTP inbound | JSON, query parameter, path variable, form field | What data is the client sending? |
| Binding | Request DTO or Form Model | Does the data match the right type and structure? |
| Application boundary | Command or Query | Which use case is the client requesting? |
| Inside application | Entity, Value Object, repository contract | Which rules and state need to be applied? |
| Application outcome | Result or query projection | With what outcome did the use case complete? |
| HTTP outbound | Response DTO or View Model | What data is the client authorized to receive and view? |

## 3. Distinguishing Data Types at the Boundary

### 3.1. Request Model or Form Model

A Request Model represents data sent by the client. It usually has validation annotations, field names, and data types suited to the protocol or form.

Example:

```java
public record CreateOrderRequest(
    @NotBlank String shippingName,
    @NotBlank String shippingAddress,
    @NotEmpty List<@Valid CreateOrderLineRequest> lines
) {}

public record CreateOrderLineRequest(
    @Positive long productId,
    @Positive int quantity
) {}
```

This request only contains fields the client is allowed to supply for creating an order. It does not accept `orderId`, `status`, `totalAmount`, `approvedBy`, or `customerId` if those values must be determined by the server.

A Form Model may be close to a Request DTO but is designed around the input needs of an HTML form. For example, a form might hold a date string, an email confirmation field, or checkbox values. A JSON API and an HTML form may need two separate input types even when invoking the same use case.

### 3.2. Command and Query

A Command expresses intent to perform an operation that mutates state or produces a side effect in the application. A Query expresses a need to read data. Both belong to the application layer contract, not a verbatim copy of the HTTP request.

```java
public record CreateOrderCommand(
    CustomerId customerId,
    ShippingAddress shippingAddress,
    List<RequestedOrderLine> lines
) {}

public record RequestedOrderLine(long productId, int quantity) {}

public record GetOrderDetailQuery(OrderId orderId, CustomerId requesterId) {}
```

`customerId` is taken from the server's authenticated identity. The Command can use `CustomerId` or `ShippingAddress` as domain types to convey clearer meaning than arbitrary strings. A Query can carry requester context so the service applies appropriate access permissions.

Not every project needs to separate commands and request models. If structure and change lifecycles are identical, sharing them temporarily is fine. When the API is versioned independently, serves multiple clients, or business logic evolves separately, splitting them protects the application contract.

### 3.3. Business Model and Persistence Model

The Business Model embodies domain rules and state, such as `Order`, `Money`, `OrderStatus`. The Persistence Model or ORM entity reflects how data is stored and mapped to the database. In small applications, both can be combined; in complex applications, they can be separated using persistence mappers.

The Controller should not construct ORM entities directly from all request fields or return entities directly in HTTP responses. Doing so couples the UI to storage structure and may expose internal fields or unnecessary relationships.

### 3.4. Application Result, Response DTO, and View Model

An Application Result represents the outcome of a use case, such as a created order ID or information needed for the next step. A Response DTO is the data contract returned over an API. A View Model organizes data according to the needs of a page or UI area.

Example:

```java
public record CreateOrderResult(
    OrderId orderId,
    String orderNumber,
    OrderStatus status
) {}

public record CreateOrderResponse(
    String id,
    String orderNumber,
    String status
) {}

public record OrderDetailViewModel(
    String orderNumber,
    String customerName,
    String statusLabel,
    String formattedTotal
) {}
```

A Response DTO and a View Model can differ even when derived from the same application result. An API may return a stable enum or status code for clients to handle programmatically; a View Model may convert status into a translated label and format the total by locale.

## 4. Mapping Input Data

### 4.1. Binding and Validation at the Controller Boundary

Web frameworks usually help convert HTTP data into Java objects. In Spring MVC, `@RequestBody` reads a JSON body, `@ModelAttribute` typically binds query parameters or form fields, and `@PathVariable` and `@RequestParam` extract data from the URL.

Example Controller receiving an order creation request:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final CreateOrderService createOrder;

    public OrderController(CreateOrderService createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    public ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        CreateOrderCommand command = new CreateOrderCommand(
            principal.customerId(),
            ShippingAddress.of(
                request.shippingName(),
                request.shippingAddress()
            ),
            request.lines().stream()
                .map(line -> new RequestedOrderLine(
                    line.productId(), line.quantity()
                ))
                .toList()
        );

        CreateOrderResult result = createOrder.execute(command);
        CreateOrderResponse response = new CreateOrderResponse(
            result.orderId().value().toString(),
            result.orderNumber(),
            result.status().name()
        );

        return ResponseEntity
            .created(URI.create("/api/orders/" + response.id()))
            .body(response);
    }
}
```

This example illustrates mapping at the boundary; types `AppPrincipal`, `CustomerId`, `ShippingAddress`, `CreateOrderService`, and `OrderId` are separately defined application/domain types. In a real project, you must check permissions, handle errors, and build URIs according to appropriate routing configuration.

The Controller performs the following tasks:

1. Receives JSON and binds it into `CreateOrderRequest`.
2. Requests the framework to validate constraints declared via `@Valid`.
3. Retrieves customer identity from the authenticated principal.
4. Converts request data into an application-meaningful command.
5. Invokes the service and maps the result to a response DTO.
6. Returns status code and body per the HTTP contract.

The Controller does not take `customerId` from the body to determine the buyer. If a client sends extra disallowed fields, the application must have a clear policy on rejecting or ignoring them; never bind directly into an entity containing sensitive fields.

### 4.2. Structural Validation and Business Validation

Boundary validation usually checks data that can be determined from the request alone:

- Are required fields provided?
- Do strings exceed allowed lengths?
- Is quantity greater than 0?
- Are emails or dates properly formatted?
- Does a list have a valid number of items?

Business validation requires application context or domain data:

- Is the customer permitted to place an order?
- Is the product still for sale with sufficient stock?
- Can the order transition to the new state?
- Is the account's credit limit sufficient for the transaction?

Business rules should not be checked solely in the Controller because a use case might be called from another API, background job, or another adapter. Conditions protecting domain validity must be enforced in the application service or Business Model on the server side.

### 4.3. Normalization Before Creating a Command

Mapping can include format normalization if that rule belongs to the communication boundary, such as stripping extraneous whitespace in reference codes or converting offset timestamps into a standard time type. However, distinguish technical normalization from altering business meaning.

Several decisions must be clearly specified:

- Is an empty string treated as `null` or as an invalid value?
- How is the time zone of a client-sent timestamp interpreted?
- In what decimal format and currency are monetary amounts accepted?
- Are unrecognized enum codes rejected or mapped to a default value?
- Are duplicate list elements retained, merged, or rejected?

Do not silently replace invalid data with a default value if doing so could alter the user's intent. The contract must define how it is handled.

### 4.4. Selective Mapping to Prevent Mass Assignment

Mass assignment happens when an application binds all request fields into an object with more attributes than the client is authorized to change. For example, if a request binds directly into `OrderEntity`, a client might try sending extra `status`, `total`, `customerId`, or `approved` even if the form omits them.

Use a request model containing only permitted fields, then construct the command explicitly. Server-determined values such as owner, initial status, current price, and creation time must be fetched or computed on the server. Hiding fields from HTML is not a security mechanism.

## 5. Mapping Output Data

### 5.1. From Application Result to Response DTO

The service returns a result per the application contract. The Controller or response mapper converts the result to the HTTP format:

```java
public record CreateOrderResult(
    OrderId orderId,
    String orderNumber,
    OrderStatus status
) {}

public record CreateOrderResponse(
    String id,
    String orderNumber,
    String status
) {}

public final class CreateOrderResponseMapper {
    public CreateOrderResponse toResponse(CreateOrderResult result) {
        return new CreateOrderResponse(
            result.orderId().value().toString(),
            result.orderNumber(),
            result.status().name()
        );
    }
}
```

The response mapper selects only the fields to expose. It does not directly return entities or objects carrying persistence relationships. When an API needs a format more stable than internal enums, it can map to public status codes managed as part of the API contract.

### 5.2. From Query Result to View Model

An HTML page may need formatted or aggregated data. Example View Model containing status label, display date, and formatted total:

```java
public record OrderDetailViewModel(
    String orderNumber,
    String statusLabel,
    String createdAt,
    String formattedTotal
) {}

public final class OrderDetailViewMapper {
    private final MessageSource messages;

    public OrderDetailViewMapper(MessageSource messages) {
        this.messages = messages;
    }

    public OrderDetailViewModel toViewModel(
            OrderDetailData data,
            Locale locale) {

        NumberFormat currencyFormat = NumberFormat.getCurrencyInstance(locale);
        currencyFormat.setCurrency(
            Currency.getInstance(data.total().currencyCode())
        );

        return new OrderDetailViewModel(
            data.orderNumber(),
            statusLabel(data.status(), locale),
            DateTimeFormatter
                .ofLocalizedDateTime(FormatStyle.MEDIUM)
                .withLocale(locale)
                .format(data.createdAt()),
            currencyFormat.format(data.total().amount())
        );
    }

    private String statusLabel(OrderStatus status, Locale locale) {
        return messages.getMessage(
            "order.status." + status.name().toLowerCase(Locale.ROOT),
            null,
            locale
        );
    }
}
```

This abridged example assumes `createdAt` has an appropriate time type and `total` carries an ISO 4217 currency code. `MessageSource` retrieves labels from a message bundle by locale; the formatter uses the locale for display conventions while taking the currency unit from the transaction data. The presentation time zone also needs to be clearly defined.

A View Model serving a detail page is not necessarily usable for an API. An API may need an ISO-8601 timestamp and status code; HTML needs human-readable strings. Separating the two mappers lets each contract evolve independently.

## 6. Boundaries of Mapper and Service

A Mapper converts data representations. An application service executes use cases. These two responsibilities should not be mixed.

A Mapper is suitable for:

- Renaming fields between request and command.
- Converting data types, e.g. `String` to `OrderId` after format checking.
- Converting a list of DTOs into a list of value objects or command items.
- Selecting fields to include in a response DTO or View Model.
- Formatting presentation data according to locale and time zone.

A Mapper should not:

- Query repositories or call external APIs.
- Decide on its own whether a customer has permission to place an order.
- Calculate prices, taxes, or limits by duplicating business rules.
- Save entities or open transactions.
- Hide errors by arbitrarily replacing invalid data with a valid value.

If mapping needs data from a repository, let the application service fetch the data first and supply it to the mapper. If a conversion involves a meaningful domain rule, place that rule in the Business Model or domain service and invoke it from the use case.

### 6.1. Mapping in the Controller or in a Separate Class?

For a request with just a few fields, explicit mapping right inside the Controller can be readable and avoid creating unnecessary classes. When mapping becomes lengthy, repeats across endpoints, involves formatting rules, or needs isolated testing, extract it into a dedicated mapper.

| Situation | Appropriate Approach |
|---|---|
| Converting 2–3 simple fields in one endpoint | Map directly in Controller |
| Multiple endpoints sharing the same conversion rules | Use a clearly scoped shared mapper |
| Responses differ across HTML and JSON | Separate View Model mapper and response mapper |
| Mapping needs data queries or permission checks | Put fetching/checking in service; mapper receives ready data |
| Mapping contains domain rules | Put rules in Model or domain service |

Avoid using one giant general-purpose mapper with dozens of conditional branches for every object type. Small mappers whose names express source and target are generally easier to test and maintain.

## 7. Keeping Service Contracts Independent of HTTP

Application services should accept application or domain data types. Avoid letting service signatures include types directly dependent on the web framework:

```java
// Avoid: service depends on HTTP and Spring's binding mechanism.
public interface CreateOrderService {
    ResponseEntity<?> create(
        HttpServletRequest request,
        BindingResult bindingResult
    );
}
```

A more suitable contract:

```java
public interface CreateOrderService {
    CreateOrderResult execute(CreateOrderCommand command);
}
```

The Controller converts web data into a command and the service returns an application result. The web adapter decides status codes, headers, redirects, or template names. As a result, the same use case can be invoked from an HTML Controller, an API Controller, a background job, or another adapter without fabricating mock HTTP requests.

Similarly, avoid returning `ModelAndView`, `BindingResult`, `HttpStatus`, or `ResponseEntity` from an application service. Those types belong to the web adapter. The service can return meaningful outcomes such as `OrderCreated`, `OrderNotFound`, or `OrderCannotBeCancelled`; the Controller maps them to the protocol.

## 8. Mapping Errors Across Boundaries

Web-layer errors and application-layer errors have different meanings. Binding errors may occur before the service is called; business errors arise during use case execution; infrastructure errors can come from the database or external services.

| Error Type | Example | Primary Handler | Typical Response |
|---|---|---|---|
| Binding / request structure | String cannot convert to number | Web adapter | `400 Bad Request` or form field error |
| Input validation | Missing shipping name, non-positive quantity | Controller boundary | `400` or re-render form with errors |
| Business rule | Order cannot be cancelled in current state | Application/domain | `409 Conflict` or business notice |
| Not found | No matching order exists | Application/query | `404 Not Found` if matching contract |
| Insufficient permission | Caller cannot view order | Security/application | `403 Forbidden` or `404` per resource disclosure policy |
| Infrastructure error | Database timeout | Infrastructure/application boundary | `5xx` with safe message |

The application layer should express errors in application language, such as `OrderNotFound` or `OrderCannotBeCancelled`. Persistence adapters convert technical exceptions into suitable errors; the Controller or `@ControllerAdvice` maps application errors into HTTP statuses, API error DTOs, or error Views.

Example API error type:

```java
public record ApiError(
    String code,
    String message,
    Map<String, String> fieldErrors,
    String traceId
) {}
```

`code` is a stable error code for clients to handle; `message` is safe text for users; `fieldErrors` contains field-level errors; `traceId` helps operations look up logs if needed. Do not include stack traces, SQL statements, table names, server addresses, or secrets in responses.

### 8.1. Validation Errors in Spring MVC

With `@Valid @RequestBody`, Spring can reject the request when constraints fail and throw a validation exception before calling the Controller method. With `@ModelAttribute`, `BindingResult` is typically placed right after the validated parameter so the Controller can inspect it and return the form. Choose a consistent handling style across endpoints and define a shared error response if the API serves multiple clients.

Do not turn every exception into `400`. System failures are not input errors; permission failures are not validation errors. Mapping error types accurately tells clients whether to fix input data, log in again, request permissions, or retry later.

## 9. Mapping Edge Cases Deserving Special Attention

### 9.1. Null, Missing Fields, and Default Values

For creation operations, missing required fields are typically validation errors. For partial update operations, distinguish:

- Absent field: the client is not requesting a change to that field.
- Field present with `null`: the client wants to clear the value or sent invalid data, depending on the contract.
- Field present with empty string: can be a valid empty value or a validation error.

If using Java primitives like `int` or `boolean`, the framework may assign defaults when fields are missing. That destroys the ability to distinguish "not sent" from "sent 0/false". For partial updates, use wrapper types, `Optional` under an explicit convention, or a representation carrying separate presence state.

### 9.2. Enums and Unrecognized Values

Do not silently map an unknown enum string to a default like `PENDING` if doing so alters client intent. Reject it with a validation error or use extensible public status codes and handle unknown values per the contract.

### 9.3. Dates, Times, Time Zones, and Currencies

Birthdates, delivery dates, and event timestamps have different meanings. A calendar date should not automatically be interpreted as a UTC instant. An event timestamp should have an explicit offset or time zone convention. Similarly, monetary amounts must carry their currency; do not map a lone `BigDecimal` while losing the currency unit.

### 9.4. Collections and Nested Relationships

Requests may contain nested order lines or addresses. Specify whether ordering matters, whether duplicates are allowed, list size limits, and recursive validation. Avoid binding a deep ORM entity graph directly from JSON because it can create invalid associations or let clients modify objects they do not own.

### 9.5. PATCH and Partial Updates

For `PATCH`, mapping must preserve the distinction between missing fields and fields with `null`. If a DTO only uses nullable fields without presence information, the mapper could accidentally erase data when the client only meant to update another field. Choose an update format with clear semantics, such as JSON Merge Patch/JSON Patch or a command explicitly representing fields to modify.

## 10. Security and Data Ownership

Data mapping is a critical security control point. The Controller must treat requests as untrusted data, even when the UI form only shows certain fields.

- Do not bind requests directly into entities with internal or authorization fields.
- Take user/customer ID from the authenticated security context when it represents the caller's identity.
- Verify the caller has permission to act on the specific resource in the application service or policy.
- Select response fields by permission and purpose; do not return all entity attributes.
- Limit string lengths, list sizes, file sizes, and nesting depth to reduce resource abuse risk.
- Escape data when Views render HTML; JSON serialization does not automatically make data safe if later inserted into the DOM.

Do not rely on `canEdit`, `isOwner`, or `showDeleteButton` in a View Model to enforce execution permissions. Those fields only help the View present actions. The server must still check permissions on every request.

## 11. Contract Versioning

Request and response DTOs are contracts between client and server. When serving multiple clients or a public API, changing field names, data types, null meanings, or status codes can break older clients.

Guidelines:

- Adding optional fields is generally less disruptive than removing or changing meanings of existing fields, though clients still need to tolerate unknown properties.
- Do not reuse an old field name for a different meaning.
- Maintain consistent error codes and status conventions.
- For breaking changes, consider API versioning or a deprecation window.
- Keep public DTOs independent of entities and table structures so internal changes do not alter external contracts.

Not every internal application needs complex versioning. If the Controller and service deploy in the same application at the same pace, commands can change in lockstep. When multiple clients or teams depend on an API, however, the contract must be managed like a versioned product.

## 12. Testing Mapping at Boundaries

Mapping should be tested independently because conversion bugs can corrupt data even when the Model and services work properly.

| Scope | What to Test | Example |
|---|---|---|
| Request binding | JSON/form converts into right input type | Invalid string quantity is rejected |
| Input validation | Structural constraints and required fields | Empty list or negative quantity rejected |
| Request-to-command mapper | Maps all fields and uses trusted sources | `customerId` comes from principal, not body |
| Application service | Command leads to right behavior and outcome | Customer cannot order discontinued product |
| Result-to-response mapper | Exposes only permitted fields and encodes types properly | Does not return internal entity fields |
| View Model mapper | Labels, date-time, currency, and locale match | Status renders with appropriate label |
| Controller test | Status, headers, redirect, and body match contract | Successful POST returns `201 Created` and proper Location |

Example mapper unit test:

```java
class CreateOrderResponseMapperTest {
    private final CreateOrderResponseMapper mapper =
        new CreateOrderResponseMapper();

    @Test
    void mapsApplicationResultToPublicResponse() {
        CreateOrderResult result = new CreateOrderResult(
            new OrderId(new UUID(0L, 42L)),
            "ORD-1042",
            OrderStatus.PENDING
        );

        CreateOrderResponse response = mapper.toResponse(result);

        assertEquals("00000000-0000-0000-0000-00000000002a", response.id());
        assertEquals("ORD-1042", response.orderNumber());
        assertEquals("PENDING", response.status());
    }
}
```

This is an illustrative example; constructors and `OrderId` representations depend on project definitions. Mapper unit tests do not require a database or Spring context. Controller tests should mock services to verify proper request translation and HTTP responses; application services and repository adapters have their own dedicated tests.

## 13. Common Pitfalls

**Using one entity for request, business logic, and response.** This ties clients to internal structure, risks exposing sensitive fields, and creates mass assignment hazards. Create input/output types matching contracts when purposes differ.

**Leaking HTTP types into application services.** If a service takes `HttpServletRequest` or returns `ResponseEntity`, the use case becomes coupled to the web framework. Convert data to commands/queries and return application results.

**Putting business rules in mappers.** Mappers only convert representations. Pricing, authorization, or state transition rules belong in application/domain layers so all callers follow them.

**Mappers querying the database.** This creates hidden side effects and makes mapping hard to test. Have the service fetch data first and pass it into the mapper.

**Duplicating near-identical mapping code.** Conversion rules can drift across endpoints. When mapping repeats with shared semantics, extract a mapper clearly named after its source and target.

**Using one giant DTO for every screen.** Different Views or APIs may require different fields and detail levels. Create response DTOs or View Models matching actual contracts while reusing small mappers where fitting.

**Ignoring nulls and default values.** Mapping can turn omitted fields into `0`, `false`, or erase data unintentionally. Explicitly define presence, null, and empty semantics for each operation.

**Validating only on the frontend.** Clients can be modified or bypassed. All critical constraints must be re-validated on the server; client-side validation only improves user experience.

**Returning technical exceptions to clients.** Stack traces and database details do not belong in response contracts. Map errors into safe codes and messages, logging details internally.

## 14. Contract and Mapping Design Checklist

When adding an endpoint or MVC flow, ask yourself:

1. Does the Request Model contain only fields the client is allowed to send?
2. Are identity and server-determined data taken from trusted sources?
3. Are structural validation and business validation placed in the right layers?
4. Do Commands or Queries express application intent rather than copying HTTP requests?
5. Is the application service independent of web framework data types?
6. Does the Mapper only convert data without querying or executing business rules?
7. Does the Response DTO or View Model expose only necessary data?
8. Do null, omitted fields, enums, date-times, currencies, and collections have explicit semantics?
9. Are errors translated into a consistent and safe response contract?
10. Can Mapping and Controllers be tested independently?
11. Does a contract change affect existing clients or require a new version?

## Conclusion

Mapping data at the Controller and service boundary separates the HTTP contract from application contracts and the Business Model. The Controller receives Request/Form Models, validates data at the boundary, adds trusted context, and converts it into a command or query. The service executes the use case and returns an application result; the web adapter maps the result into an appropriate Response DTO or View Model. When mapping is placed properly, selective, and tested, MVC applications reduce coupling across clients, protocols, business logic, and storage mechanisms, while gaining tighter control over validation, security, and contract evolution.
