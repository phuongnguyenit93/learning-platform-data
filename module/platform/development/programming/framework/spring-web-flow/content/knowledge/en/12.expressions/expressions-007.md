# Reading `requestParameters` and Converting Input Data Types

## Lesson Objectives

When a flow is opened via a URL or receives a request from a browser, the application often needs to read values such as `productId`, `page`, `sort`, `keyword`, or a list of filters. In Spring Web Flow, the special EL variable **`requestParameters`** provides access to the current request's parameters directly inside the flow definition.

HTTP parameters usually arrive as strings. Therefore, reading a value does not mean you already have the right Java type. An ID needs to become a `Long`, a page number needs to become an `Integer`, an on/off flag needs to become a `Boolean`, and an application-specific type needs an appropriate converter.

This lesson focuses on reading request parameters, performing controlled type conversion, and placing validated data into the right scope. After this lesson, you will be able to:

1. Access `requestParameters` in Spring EL and use it in `<set>`, `<evaluate>`, or transition actions.
2. Distinguish request parameters from `flowScope`, `requestScope`, and flow inputs.
3. Read single values, optional values, and required parameters.
4. Convert strings to `Integer`, `Long`, `Boolean`, arrays, and application types.
5. Understand the difference between missing parameters, empty strings, and malformed values.
6. Handle requests with multiple values under the same parameter name.
7. Combine `requestParameters` with `ConversionService`, converters, formatters, and parser services.
8. Restrict accepted data, enforce authorization, and avoid mass-assigning properties from requests.

## 1. What Is `requestParameters`?

`requestParameters` is an **implicit EL variable** provided by Spring Web Flow. It lets a flow read the client parameters of the current request.

For example, the browser opens:

```text
/catalog?category=books&page=2
```

The flow can read:

```xml
<set name="requestScope.category"
     value="requestParameters.category" />

<set name="requestScope.page"
     value="requestParameters.page"
     type="int" />
```

In this example:

- `requestParameters.category` reads the string `books`.
- `requestParameters.page` reads the string `2`.
- `type="integer"` tells Web Flow to convert the value to an integer type before assigning it.
- The result is stored in `requestScope`, i.e., the scope of the current flow request.

Spring Web Flow documentation uses this exact pattern to convert a parameter to `long`:

```xml
<set name="requestScope.hotelId"
     value="requestParameters.id"
     type="long" />
```

This is a concise way to read a parameter and specify the target type directly in the flow definition.

### Where Do Request Parameters Come From?

In a Servlet environment, request parameters typically include:

- Parameters in the URL query string.
- Form fields submitted with a content type parsed by the Servlet container into request parameters, such as `application/x-www-form-urlencoded`.

Example:

```text
GET /catalog?keyword=spring&page=3

POST /booking
Content-Type: application/x-www-form-urlencoded

hotelId=42&guestCount=2
```

In the first request, the flow can read `keyword` and `page`. In the second request, the flow can read `hotelId` and `guestCount` if they are sent in the current request.

`requestParameters` reflects only the request currently being processed. It does not automatically retain data for subsequent requests in the same flow.

## 2. Distinguishing Request Parameters from Scopes

A common misconception is reading a parameter and assuming Web Flow will retain it throughout the entire journey. In reality, `requestParameters` is an **incoming request data source**, whereas scopes are **where the application stores data**.

| Component | Role | Lifecycle |
| --- | --- | --- |
| `requestParameters` | Reads client parameters sent in the current request | Current request being processed |
| `requestScope` | Stores temporary variables during a flow request | While the flow processes that request |
| `flowScope` | Stores data needed across multiple states/requests of a flow | From flow start until flow end |
| `viewScope` | Stores data for a `view-state` | From entering the state until leaving it |
| `conversationScope` | Shares data between root flow and subflows | Lifecycle of the top-level flow |

Example:

```xml
<on-start>
    <set name="flowScope.productId"
         value="requestParameters.productId"
         type="long" />
</on-start>
```

`requestParameters.productId` is data read from the flow-launching request. `flowScope.productId` is the retained copy for later states to use.

If a value is only needed for an action in the current request, store it in `requestScope`. If it must survive across multiple screens, copy it into `flowScope` or a model with an appropriate lifecycle.

### `requestParameters` Is Not a Flow Input

A flow input is part of the contract when a flow is invoked. Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="hotelId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.createBooking(hotelId)"
                  result="flowScope.booking" />
    </on-start>
</flow>
```

`hotelId` here is an input attribute supplied by the caller via Web Flow's input mapping mechanism. `requestParameters.hotelId` is an HTTP parameter read from the request. Both mechanisms may hold the same value, yet they have different sources and contracts.

Do not assume declaring `<input name="hotelId"/>` automatically means every query parameter `hotelId` is mapped identically across all integration styles. If you need HTTP parameters, inspect how `FlowHandler` or the flow caller builds the input map; if reading the request directly, use `requestParameters`.

## 3. Accessing Parameters with Spring EL

Spring Web Flow exposes `requestParameters` as a special EL variable. In attributes expecting a **standard expression**, write the expression directly:

```xml
<set name="flowScope.sortBy"
     value="requestParameters.sortBy" />
```

Do not wrap the expression in `#{...}` in the `value` attribute of `<set>`:

```xml
<!-- Standard expression: correct -->
<set name="flowScope.sortBy"
     value="requestParameters.sortBy" />
```

Template expressions have different rules: they use `#{...}` when mixing expressions with static text, such as a dynamically constructed view ID. Never apply template syntax to standard expressions in `<set>` or `<evaluate>`.

### Reading via Property Syntax

```xml
<set name="requestScope.keyword"
     value="requestParameters.keyword" />
```

This approach is concise and readable. The retrieved value is the parameter string.

### Calling `ParameterMap` Accessors

`requestParameters` is exposed as a `ParameterMap`. Beyond accessing by name, you can invoke its accessors:

```xml
<set name="flowScope.page"
     value="requestParameters.getInteger('page', 0)" />

<set name="flowScope.hotelId"
     value="requestParameters.getRequiredLong('hotelId')" />
```

Accessors are handy when you want type conversion or a default value right at read time.

## 4. `ParameterMap`: Structure and Key Accessors

`org.springframework.webflow.core.collection.ParameterMap` is the abstraction for accessing request parameters. A parameter map has string keys and string values; it also provides typed methods to convert values.

Common methods:

| Method | Result | When to Use |
| --- | --- | --- |
| `get(name)` | `String`, or `null` if absent | Reading raw value |
| `get(name, defaultValue)` | `String` or default if absent | Optional string value |
| `contains(name)` | `boolean` | Distinguishing absent parameter from present parameter |
| `getArray(name)` | `String[]`, or `null` if absent | Reading repeated parameters |
| `get(name, targetType)` | Target type `T`, or `null` if absent | General type conversion |
| `get(name, targetType, defaultValue)` | Type `T` or default if absent | Type conversion with default value |
| `getInteger(name)` | `Integer` | Reading optional integer |
| `getLong(name)` | `Long` | Reading optional long ID |
| `getBoolean(name)` | `Boolean` | Reading optional flag |
| `getNumber(name, targetType)` | Target numeric type | Reading specific numeric type |
| `getRequired(name)` | `String` | Requiring parameter to be present |
| `getRequired(name, targetType)` | Type `T` | Requiring parameter and converting type |
| `getRequiredArray(name)` | `String[]` | Requiring parameter array to be present |
| `getRequiredInteger(name)` | `Integer` | Requiring valid integer |
| `getRequiredLong(name)` | `Long` | Requiring valid `long` ID |
| `getRequiredBoolean(name)` | `Boolean` | Requiring valid boolean |
| `getMultipartFile(name)` | `MultipartFile` | Reading uploaded file via multipart |

A parameter map is **immutable**: it represents values received from the request and is not meant for mutating request parameters.

### Java Example

```java
import org.springframework.webflow.core.collection.ParameterMap;

public SearchCriteria parse(ParameterMap parameters) {
    String keyword = parameters.get("keyword", "");
    Integer page = parameters.getInteger("page", 0);
    Integer pageSize = parameters.getInteger("size", 20);
    Boolean includeArchived =
            parameters.getBoolean("archived", Boolean.FALSE);

    // Normalize and enforce limits before returning the result.
    return new SearchCriteria(
            keyword,
            page,
            pageSize,
            includeArchived);
}
```

`SearchCriteria` is an application-defined DTO. The example assumes typed accessors can convert basic types according to the active conversion service. Page limits and access checks are covered in later sections.

Because `SearchCriteria` is stored in `flowScope`, with the default repository this DTO needs to support serialization. Only place small, stable values inside it such as strings, numbers, and ID lists; never retain connections, `EntityManager`, request objects, or open resources.

## 5. Converting Types Directly in the Flow Using the `type` Attribute

The `<set>` action supports a `type` attribute to request converting the expression value to a target type before assignment.

```xml
<set name="requestScope.productId"
     value="requestParameters.productId"
     type="long" />

<set name="requestScope.page"
     value="requestParameters.page"
     type="integer" />

<set name="requestScope.includeArchived"
     value="requestParameters.archived"
     type="boolean" />
```

Common type aliases like `long`, `int`, and `boolean` let the flow definition declare target data types clearly.

### Use Wrapper Types When Parameters Can Be Absent

If a value may not be submitted, reference types like `Long` or `Integer` are usually better than primitives `long` or `int`, because the value can be `null`. When explicit behavior is needed, use typed accessors returning wrappers or accessors with defaults rather than forcing a potentially absent value into a primitive.

### Use Typed Accessors for Explicit Defaults

```xml
<set name="flowScope.page"
     value="requestParameters.getInteger('page', 0)" />

<set name="flowScope.pageSize"
     value="requestParameters.getInteger('size', 20)" />

<set name="flowScope.includeArchived"
     value="requestParameters.getBoolean('archived', false)" />
```

This means:

- If `page` is not sent, use `0`.
- If `size` is not sent, use `20`.
- If `archived` is not sent, use `false`.
- If the parameter is present yet cannot be converted to the target type, conversion can still fail; defaults only handle the absent-parameter case.

## 6. Distinguishing Missing, Empty, and Malformed Parameters

These three cases are not the same:

| Request | `contains("page")` | `get("page")` | Meaning |
| --- | --- | --- | --- |
| `page` not sent | `false` | `null` | Parameter does not exist |
| `page=` sent | `true` | `""` | Parameter present with empty string |
| `page=abc` sent | `true` | `"abc"` | String present but not an integer |
| `page=3` sent | `true` | `"3"` | String convertible to an integer |

### 6.1. Using `contains` When Presence Must Be Distinguished

```java
if (!parameters.contains("page")) {
    // page not provided: apply default.
} else {
    // page present: must handle empty or malformed values too.
}
```

`contains` only checks presence. It does not check whether the string has valid content.

### 6.2. `getRequired` Checks Presence, Not Business Validation

```java
String hotelId = parameters.getRequired("hotelId");
```

Required methods throw `IllegalArgumentException` if the parameter is not found. If type conversion is also needed:

```java
Long hotelId = parameters.getRequiredLong("hotelId");
```

Required typed accessors can throw:

- `IllegalArgumentException` if the parameter is missing.
- `ConversionExecutionException` if the value cannot be converted.

`getRequired` does not replace checking for blank strings, length, bounds, or business rules. If a non-blank string is mandatory, still check `isBlank()` or use a validator.

### 6.3. Do Not Silently Turn Invalid Input into Defaults

Example:

```text
?page=abc
```

If an application turns every parse failure into `page=0`, the user sees the first page and has no idea the request was invalid. For important fields, report a clear input error or return an appropriate response.

Defaults make sense when **a parameter is omitted**. They should not mask errors when a user supplies a malformed value.

## 7. Reading Multi-Valued Parameters

HTML can send multiple values under the same name, such as checkboxes or multi-select filters:

```html
<input type="checkbox" name="tag" value="spring">
<input type="checkbox" name="tag" value="java">
<input type="checkbox" name="tag" value="web">
```

The request may contain:

```text
tag=spring&tag=java&tag=web
```

Do not use a single-string accessor and assume it captures all values. Use `getArray(...)`:

```java
String[] tags = parameters.getArray("tag");

if (tags == null) {
    tags = new String[0];
}
```

To convert each element:

```java
Long[] selectedIds =
        parameters.getArray("selectedId", Long.class);
```

For a required parameter:

```java
String[] requiredTags =
        parameters.getRequiredArray("tag");
```

`getArray(name)` returns `null` if the parameter is absent. If only one value is present, it still returns a single-element array.

### Validating Counts and Elements

```java
String[] rawIds = parameters.getArray("selectedId");

if (rawIds == null || rawIds.length == 0) {
    return List.of();
}

if (rawIds.length > 50) {
    throw new InvalidSearchRequestException(
            "At most 50 items may be selected");
}

List<Long> ids = Arrays.stream(rawIds)
        .map(Long::valueOf)
        .toList();
```

The Java snippet above illustrates checking bounds before processing. In production code, use a conversion service or controlled parser so invalid-element errors map cleanly to user-friendly request errors.

### When a Parameter Must Only Have a Single Value

If business rules require `accountId` to appear exactly once, check the element count:

```java
String[] values = parameters.getArray("accountId");

if (values == null || values.length != 1) {
    throw new InvalidSearchRequestException(
            "accountId must appear exactly once");
}
```

This detects requests with duplicate parameter names instead of letting the application accidentally pick one value based on container or conversion-layer behavior.

## 8. Complete Example: Initializing Catalog Filters from a URL

Suppose a catalog flow supports the URL:

```text
/catalog?keyword=spring&page=2&size=20&tag=java&tag=web
```

The flow needs to:

- Read `keyword` as a string.
- Convert `page` to an integer.
- Convert `size` to an integer and cap the maximum.
- Read multiple `tag` values.
- Store criteria in flow scope for use across states.
- Use a service for querying and permission checks.

### 8.1. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="catalogRequestParser.parse(requestParameters)"
                  result="flowScope.searchCriteria" />
    </on-start>

    <view-state id="showCatalog" view="catalog/results">
        <on-render>
            <evaluate expression="catalogQueryService.search(searchCriteria)"
                      result="viewScope.searchResult" />
        </on-render>

        <transition on="nextPage">
            <evaluate expression="searchCriteria.nextPage()" />
            <render fragments="resultList,pagination" />
        </transition>

        <transition on="previousPage">
            <evaluate expression="searchCriteria.previousPage()" />
            <render fragments="resultList,pagination" />
        </transition>

        <transition on="clearFilters" to="clearSearch" bind="false" />
    </view-state>

    <action-state id="clearSearch">
        <evaluate expression="catalogRequestParser.emptyCriteria()"
                  result="flowScope.searchCriteria" />
        <transition to="showCatalog" />
    </action-state>
</flow>
```

The example uses `catalogRequestParser` to centralize parameter reading and validation. `searchCriteria` lives in `flowScope`, as it must survive across pagination requests. `searchResult` only serves the current view, so it lives in `viewScope`.

### 8.2. Parser Accepting `ParameterMap`

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.stereotype.Component;
import org.springframework.webflow.core.collection.ParameterMap;

@Component("catalogRequestParser")
public class CatalogRequestParser {

    public SearchCriteria parse(ParameterMap parameters) {
        String keyword = parameters.get("keyword", "").trim();
        Integer page = parameters.getInteger("page", 0);
        Integer requestedSize = parameters.getInteger("size", 20);
        String[] rawTags = parameters.getArray("tag");

        if (page < 0) {
            throw new InvalidSearchRequestException(
                    "page must not be negative");
        }

        int safeSize = Math.min(Math.max(requestedSize, 1), 50);

        List<String> tags = rawTags == null
                ? List.of()
                : Arrays.stream(rawTags)
                        .map(String::trim)
                        .filter(value -> !value.isEmpty())
                        .distinct()
                        .limit(20)
                        .toList();

        return new SearchCriteria(
                keyword,
                page,
                safeSize,
                tags);
    }

    public SearchCriteria emptyCriteria() {
        return new SearchCriteria("", 0, 20, List.of());
    }
}
```

`SearchCriteria` and `InvalidSearchRequestException` are application-defined types. The example assumes `getInteger` returns the default when missing, whereas present-but-malformed values cause conversion to fail. If the application wants to display a form error instead of throwing an exception, catch conversion errors in the parser/action adapter and translate them into user-facing input messages.

Because `SearchCriteria` is stored in `flowScope`, with the default repository this DTO needs to support serialization. Only store necessary criteria fields; never keep connections, `EntityManager`, request objects, or open resources.

### 8.3. Why Not Read Every Parameter and Assign It to the Model?

The parser reads only the four parameters the catalog feature needs. Parameters such as `role`, `ownerId`, `price`, `tenantId`, or `isAdmin` are never copied automatically into the DTO. This lowers mass-assignment risk and keeps the input contract explicit.

## 9. Converting to Application-Specific Types

`ParameterMap` supports common types like `String`, numeric classes, and `Boolean`, and offers a generic accessor:

```java
CustomerCode code =
        parameters.get("customerCode", CustomerCode.class);
```

To convert custom types, the conversion service used by the parameter map must register a matching converter. Example Spring Core converter:

```java
import org.springframework.core.convert.converter.Converter;

public class StringToCustomerCodeConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        return new CustomerCode(source.trim());
    }
}
```

Register the converter with the conversion service used by Web Flow. Calling `parameters.get("customerCode", CustomerCode.class)` lets `ParameterMap` ask the conversion service to convert the string to the target type.

### Not Every Type Should Be Converted Directly in EL

A `UUID` with a fixed format suits a converter. A date formatted per user locale may need a `Formatter`. A product code requiring a database lookup to confirm existence belongs in a business service, not a database query inside a converter.

Categorization:

| Data | Handling Approach |
| --- | --- |
| `Integer`, `Long`, `Boolean` | Typed `ParameterMap` accessors or `type` in `<set>` |
| `UUID` | Standard converter or registered converter |
| Enum | Converter/`ConversionService` per application rules |
| ISO `LocalDate` | Formatter/conversion service supporting `java.time` |
| Locale-dependent dates | Formatter or parser taking an explicit locale |
| IDs needing existence and permission checks | Query/authorization service |
| Currency amounts | Parser/formatter with explicit locale and currency; service checks business rules |

### Note on `@DateTimeFormat`

`@DateTimeFormat` attaches to field/property metadata when Web Flow binds a model. When calling directly:

```java
parameters.get("date", LocalDate.class)
```

there is no specific field for Spring to inspect annotations on. Therefore, do not assume annotations on an arbitrary DTO automatically determine formatting for `ParameterMap` accessors. For input parameters with custom formats, use a properly registered formatter/converter or a parser bean with explicit rules.

## 10. `requestParameters` and Automatic `view-state` Binding

`requestParameters` lets a flow read parameters directly. However, when a user submits a form tied to a model, Web Flow can usually bind automatically via `view-state model`.

Example:

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="booking">
    <binder>
        <binding property="guestCount" required="true" />
        <binding property="arrivalDate" required="true" />
    </binder>
    <transition on="review" to="reviewBooking" />
</view-state>
```

Here, Web Flow binds declared fields onto `booking` automatically. Do not additionally write:

```xml
<set name="booking.guestCount"
     value="requestParameters.guestCount"
     type="integer" />
```

for the same field when model binding already handles it. Manual reading creates two competing paths, causing duplicate conversion or validation.

### When Should You Read `requestParameters` Directly?

- Initializing filters from query string when starting a flow.
- Reading a navigation parameter outside the form model.
- Retrieving an event-specific value needed inside an action.
- Handling multi-valued parameters.
- Mapping input data through a dedicated parser before placing it into flow scope.

### When Should You Use Model Binding?

- Forms with multiple fields belonging to a DTO.
- Needing a binding whitelist via `<binder>`.
- Needing `view-state` validation.
- Needing field-level error messages.
- Preserving a model across steps so the user can edit it.

## 11. Scope of Request Parameters and Data Across Multiple Requests

A flow typically spans multiple HTTP requests. When the user clicks Next, Back, or paginates, each submission is a new request. Do not assume query parameters on the initial URL automatically reappear on every subsequent request.

Example:

```text
Request 1:
  /catalog?keyword=spring&page=2

Request 2:
  POST /catalog
  _eventId=nextPage
  _flowExecutionKey=...
```

The second request may not resend `keyword` or `page` as in the initial query string. If you still need them, copy them into `flowScope` at startup or bind them into the view model.

```xml
<on-start>
    <set name="flowScope.keyword"
         value="requestParameters.get('keyword', '')" />
    <set name="flowScope.page"
         value="requestParameters.getInteger('page', 0)" />
</on-start>
```

`on-start` runs only when the flow launches, making it the right place to capture initial values. Later requests use the data stored in flow scope.

If filters need updating when the user submits a form, bind the model or read parameters in the corresponding transition; do not re-run initial startup logic on every request.

## 12. Security When Reading Client-Supplied Data

`requestParameters` holds **untrusted** data. Users can edit URLs, send requests with other tools, or add parameters not shown in the UI.

### 12.1. Read Only Permitted Parameters

Never copy the entire map onto a model:

```java
// Do not: turn all client parameters into model properties.
bookingForm.setProperties(requestParameters.asMap());
```

Instead, extract only the exact fields needed:

```java
Long hotelId = parameters.getRequiredLong("hotelId");
Integer guestCount = parameters.getRequiredInteger("guestCount");
```

And use a service to verify the hotel exists, the user is authorized to book, guest count is within limits, and rooms remain available.

### 12.2. Do Not Trust an ID Merely Because It Converted to `Long`

`hotelId=42` converting successfully to `Long` only proves the string parses as a number. It does not prove:

- Hotel 42 exists.
- The user has permission to view or book that hotel.
- The hotel belongs to the user's tenant.
- The hotel is open for booking.
- Prices and capacity submitted by the client are accurate.

A valid data type does not equal valid business data.

### 12.3. Never Accept Roles or Permissions from Requests

Never treat parameters such as:

```text
?isAdmin=true
?role=ADMIN
?ownerId=another-user
?approved=true
```

as a trustworthy authorization source. Obtain the user from the security context (`currentUser`/`Principal`) and enforce permissions in the service.

### 12.4. Limit Lengths, Counts, and Value Ranges

- Bound keyword and input string lengths.
- Cap maximum `pageSize`.
- Reject unbounded ID arrays.
- Check for negative numbers, overflows, and out-of-range values.
- Validate enums/zones/locales against allowlists where needed.
- Prevent expensive queries with pagination and filter limits.

### 12.5. Request Parameters Do Not Replace CSRF Protection

Having an event or parameter present in `requestParameters` does not prove a request is legitimate. For state-changing operations, the application still needs CSRF protection and user authentication configured per Spring Security/Web Flow architecture.

### 12.6. Be Careful with Redirect URLs

If a flow accepts `returnUrl`, never redirect directly to an arbitrary value. Validate host/path against an allowlist or accept only an application-defined destination code to prevent open redirects.

## 13. Conversion Errors and How to Handle Them

Typed accessors can fail when a string cannot be converted:

```text
?page=two
```

When calling:

```java
Integer page = parameters.getInteger("page");
```

`ConversionExecutionException` may be thrown. With `getRequiredInteger`, `IllegalArgumentException` can also be thrown when the parameter is missing.

### Classifying Input Errors

| Scenario | Example | Appropriate Handling |
| --- | --- | --- |
| Missing optional parameter | No `page` | Use default |
| Missing required parameter | No `hotelId` | Return request error or error state |
| Empty string | `page=` | Handle as empty input per contract |
| Wrong type | `page=abc` | Report conversion error |
| Out of bounds | `page=-100` | Validation/rule checking bounds |
| Valid ID that does not exist | `hotelId=999999` | Service returns not-found |
| Existing ID without permission | `hotelId=42` | Service/security denies access |

### Creating a Parser to Consolidate Input Errors

When dealing with multiple parameters or complex formats, create a dedicated bean:

```java
@Component("bookingRequestParser")
public class BookingRequestParser {

    public BookingRequest parse(ParameterMap parameters) {
        try {
            Long hotelId =
                    parameters.getRequiredLong("hotelId");
            Integer guestCount =
                    parameters.getRequiredInteger("guestCount");

            if (guestCount < 1 || guestCount > 8) {
                throw new InvalidBookingRequestException(
                        "Guest count must be between 1 and 8");
            }

            return new BookingRequest(hotelId, guestCount);
        } catch (ConversionExecutionException ex) {
            throw new InvalidBookingRequestException(
                    "Parameter has an invalid format", ex);
        } catch (IllegalArgumentException ex) {
            throw new InvalidBookingRequestException(
                    "Missing required parameter", ex);
        }
    }
}
```

`BookingRequest` and `InvalidBookingRequestException` are application-defined types. In production code, separate the out-of-range `guestCount` exception from the missing-parameter exception so each produces a clear message.

In the example, `InvalidBookingRequestException` should extend `RuntimeException` rather than `IllegalArgumentException`, so the `guestCount` rule violation is not caught and mistaken for a missing parameter in the `catch` block.

Invoking the parser in the flow:

```xml
<on-start>
    <evaluate expression="bookingRequestParser.parse(requestParameters)"
              result="flowScope.bookingRequest" />
</on-start>
```

If the parser throws a business exception, configure appropriate exception handling or handle it in an action adapter to route to an error state. Never expose stack traces to end users.

## 14. Custom Type Conversion and `ConversionService`

`ParameterMap` can convert strings to target types through a conversion service. For application-specific types, register a Spring Core converter or formatter in the conversion service used by Web Flow.

Value object example:

```java
public record CustomerCode(String value) {
    public CustomerCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer code must not be blank");
        }
    }
}
```

Converter:

```java
import org.springframework.core.convert.converter.Converter;

public class StringToCustomerCodeConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        return new CustomerCode(source.trim());
    }
}
```

Once the converter is registered in the service used by Web Flow:

```java
CustomerCode code =
        parameters.get("customerCode", CustomerCode.class);
```

If the converter is not registered in the right service, calling typed accessors can fail. Check `flow-builder-services` and your application's conversion service when MVC converts properly yet Web Flow fails to convert.

### Using Formatters for Locale-Dependent Strings

For `LocalDate`, `BigDecimal`, or locale-formatted display data, `Formatter<T>` fits better than a one-way converter. However, `ParameterMap.get(name, targetType)` does not accept a `Locale` parameter directly. If formatting varies by locale, a parser bean can accept the current locale from `flowRequestContext`/`externalContext` and invoke a formatter explicitly, or use model binding with configured annotations/formatters.

Never guess a format from a raw string. For example, `03/04/2026` could mean April 3 or March 4 depending on convention. Define an explicit input contract.

## 15. Example: Accessing Parameters Inside a Transition

Besides flow startup, `requestParameters` can be read inside transition actions. For example, a list screen with links to open details:

```xml
<view-state id="showCatalog" view="catalog/results">
    <transition on="openProduct" to="showProduct">
        <set name="flowScope.selectedProductId"
             value="requestParameters.productId"
             type="long" />
    </transition>
</view-state>

<view-state id="showProduct" view="catalog/product">
    <on-render>
        <evaluate expression="productQueryService.findVisibleProduct(selectedProductId)"
                  result="viewScope.product" />
    </on-render>
    <transition on="back" to="showCatalog" />
</view-state>
```

The example assumes the request sends `productId` alongside the `openProduct` event. If using named HTML buttons or links to trigger events, how event parameters are sent depends on the view technology and Web Flow integration. Verify actual requests in integration tests.

`findVisibleProduct(...)` must check access permissions in the service. Converting `productId` to `long` does not prove the user is authorized to view the product.

### Use Event Values When Data Lives in `currentEvent`

If data is attached to event attributes by an action or custom event handler, the right source may be `currentEvent.attributes`, not `requestParameters`.

Example:

```xml
<evaluate expression="booking.guests.add(currentEvent.attributes.guest)" />
```

`requestParameters` reads client parameters of the request. `currentEvent.attributes` reads data attached to the current event. Choose the right source instead of assuming every button-related value sits in the same map.

## 16. Testing Request Reading and Type Conversion

Test the `ParameterMap` API, flow expressions, and real HTTP behavior.

| Scenario | Request | Expected Result |
| --- | --- | --- |
| String parameter | `?keyword=spring` | `requestParameters.keyword` is `spring` |
| Valid numeric parameter | `?page=2` | Converts to `Integer(2)` |
| Boolean parameter | `?archived=true` | Converts to `Boolean` via conversion service |
| Missing optional parameter | No `page` | Default accessor returns default value |
| Missing required parameter | No `hotelId` | Required accessor reports missing parameter |
| Empty string | `?page=` | Distinguished as present yet empty |
| Malformed number | `?page=abc` | Conversion error |
| Negative number | `?page=-1` | Parser/validator rejects per rule |
| Multiple values | `?tag=java&tag=web` | `getArray("tag")` returns both elements |
| Missing array | No `tag` | `getArray("tag")` returns `null` |
| Typed array | `?id=10&id=20` | Converts each element to target type |
| Duplicate scalar parameter | `?accountId=1&accountId=2` | Parser detects if business rules allow only one value |
| Custom type | `?customerCode=AB-123` | Converter registered and used by Web Flow |
| Flow launch query | `?keyword=spring` | Data copied into flow scope |
| Next request omits query | POST pagination event | Flow still uses criteria stored in flow scope |
| Unauthorized ID | `?productId=42` | Service denies access even though parsing succeeded |
| Oversized value | `?size=999999` | Parser caps or rejects |
| URL encoding | `?keyword=spring%20flow` | Receives properly decoded value |

### 16.1. Unit Testing the Parser

```java
@Test
void appliesDefaultsWhenOptionalParametersAreMissing() {
    ParameterMap parameters =
            new LocalParameterMap(Map.of("keyword", "spring"));

    SearchCriteria criteria = parser.parse(parameters);

    assertEquals("spring", criteria.keyword());
    assertEquals(0, criteria.page());
    assertEquals(20, criteria.pageSize());
}
```

This test is an example using `SearchCriteria` as a record. In a real project, build `ParameterMap` and parser fixtures matching real constructors; add tests for empty strings, wrong types, and multi-valued parameters.

### 16.2. Testing Typed Accessors

```java
@Test
void convertsIntegerParameter() {
    ParameterMap parameters =
            new LocalParameterMap(Map.of("page", "3"));

    assertEquals(Integer.valueOf(3),
            parameters.getInteger("page"));
}
```

Also test:

- `getRequiredLong` when the parameter is missing.
- `getInteger` when the string is non-numeric.
- `getArray` with single and multiple elements.
- `getArray(name, Long.class)` when an element is invalid.

### 16.3. Flow Integration Tests

Using Spring Web Flow's test support:

1. Start the flow via a request carrying query parameters.
2. Verify `on-start` reads `requestParameters` accurately.
3. Verify converted values are stored in `flowScope`.
4. Send a follow-up request without the initial query parameters.
5. Verify the flow still uses the stored data.
6. Submit wrong-type input and verify the proper exception/error path.
7. Verify events and request parameters are not confused.

Parser unit tests do not replace integration tests. Confirm that the EL parser, flow execution, and servlet integration actually supply the parameter map as expected.

## 17. Common Mistakes

### 17.1. Read a String When the Model Needs a Number

**Symptom:** model receives a `String` or an expression reports a type mismatch.

**Cause:** reading `requestParameters.id` without specifying a target type.

**Fix:** use `type="long"`, `getLong(...)`, `getRequiredLong(...)`, or a parser with an explicit return type.

### 17.2. Data Disappears on the Next Request

**Cause:** value was only read from the current request or saved in `requestScope`.

**Fix:** copy values that need retention into `flowScope` or an appropriate model.

### 17.3. Missing Parameter Treated as Empty String

**Cause:** failing to distinguish `contains`, `get`, and `""`.

**Fix:** check presence and content separately; apply defaults only per contract.

### 17.4. `getRequired` Still Accepts Empty Strings

**Cause:** required accessors check parameter existence, not non-blank content.

**Fix:** after retrieving the string, check `isBlank()` or use a validator.

### 17.5. Multi-Valued Parameter Read as Single Value

**Cause:** using a single-value accessor instead of `getArray`.

**Fix:** use `getArray`/`getRequiredArray`, validate count, and convert each element.

### 17.6. Conversion Errors Masked by Defaults

**Cause:** code catches every error and falls back to `0` or a default value.

**Fix:** apply defaults only when absent; report errors when present yet malformed.

### 17.7. Custom Converter Works in MVC but Not in Web Flow

**Cause:** the two components use different conversion services.

**Fix:** configure `flow-builder-services` so Web Flow uses the service containing the required converters.

### 17.8. `requestParameters` Used to Grant Permissions

**Cause:** trusting `role`, `ownerId`, `tenantId`, or `approved` sent by the client.

**Fix:** retrieve the principal from the security context and enforce permissions in the service.

### 17.9. Assigning Entire Request Map to Entity

**Cause:** using mass assignment without an allowlist.

**Fix:** read only permitted parameters or use `<binder>` whitelisting for model binding.

### 17.10. Confusing Flow Inputs with Query Parameters

**Cause:** assuming `<input name="id"/>` always equals `requestParameters.id`.

**Fix:** determine whether data arrives via flow input mapping or HTTP request; write explicit mapping if forwarding from the flow caller.

## 18. Practice Exercise

You are tasked with building a report-viewing flow:

```text
openReport → showReport → exportReport → completed
```

The launch request may include:

```text
?reportId=42&year=2026&month=5&format=csv&department=engineering
```

Requirements:

1. Read `reportId` as `Long`.
2. Read `year` and `month` as `Integer`.
3. Read `format` as an `ExportFormat` enum.
4. Read `department` as a string and verify it against the list of departments the user is allowed to view.
5. Copy values needing retention into `flowScope`.
6. Use a service to check that the report exists and the user is authorized to access it.
7. Bound year, month, and export format.
8. Do not trust `department` or `reportId` solely because conversion succeeded.
9. When exporting, never let a request parameter directly dictate an arbitrary file path.

**Tasks:**

- Write XML using `requestParameters` inside `<on-start>`.
- Write a parser taking `ParameterMap`.
- Register a converter for `ExportFormat` if needed.
- Write tests for missing `reportId`, `month=13`, `format=unknown`, unauthorized department, and a request with duplicate `reportId`.
- Explain which data belongs in `requestScope` and which must move into `flowScope`.

## 19. Takeaways

- `requestParameters` is an implicit EL variable for reading client parameters of the current request.
- Raw values are strings; use `<set type="...">` or typed accessors to convert types.
- `ParameterMap` provides `get`, `contains`, `getArray`, `getInteger`, `getLong`, `getBoolean`, `getRequired...`, and generic target-type accessors.
- `get` returns `null` when absent; `contains` distinguishes missing parameters; empty strings are a distinct case.
- `getRequired...` can error on missing parameters; typed accessors can throw `ConversionExecutionException` when conversion fails.
- Use `getArray` for multi-valued parameters and validate element counts when only one value is permitted.
- `requestParameters` is a data source; `requestScope`/`flowScope` are data storage locations. Copy to `flowScope` if needed across multiple requests.
- Flow inputs are a separate contract between caller and flow; do not equate them with HTTP request parameters.
- Model binding via `view-state` suits form DTOs and binder allowlists; avoid manually re-reading the same fields.
- All request parameters are client-controlled. Successful type conversion does not prove a value exists, is valid, or is authorized for access.

### References

- [Spring Web Flow 3.0.2 Reference Guide — The `requestParameters` Variable](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#requestParameters-variable): special EL variable for accessing request parameters.
- [Spring Web Flow 3.0.2 Reference Guide — Special EL Variables](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#special-el-variables): scope variables and variable usage rules inside flows.
- [Spring Web Flow 3.0.1 API — `ParameterMap`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/core/collection/ParameterMap.html): string, typed, required, and array accessors.
- [Spring Web Flow 3.0.1 API — `LocalParameterMap`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/core/collection/LocalParameterMap.html): immutable parameter map and type conversion via conversion service.
- [Spring Web Flow 3.0.2 Reference Guide — Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#input-output-mapping): distinguishing flow input/output from request parameters.
- [Spring Web Flow 3.0.2 Reference Guide — Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#specifying-bindings-explicitly): restricting fields bound onto models.
