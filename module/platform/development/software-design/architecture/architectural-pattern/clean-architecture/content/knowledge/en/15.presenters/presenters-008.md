# Testing Presentation Mapping and Changing the UI Without Modifying the Use Case

## 1. Why Separate Presentation from the Use Case?

An e-commerce application has a feature to view order details. Initially, the web UI only needs to show the order ID, status, total amount, and creation timestamp. A use case might return a result like this:

```java
// Anti-pattern: use case directly returns formatted UI strings.
public String getOrderDetails(String id) {
    Order order = repository.findById(id).orElseThrow();
    return "Đơn " + order.id()
            + " - " + order.totalVnd() + " ₫"
            + " - " + order.status();
}
```

Once the application needs another interface, problems emerge:

- Web wants Vietnamese status labels, currency formatting, and dates in the user's time zone.
- Mobile API wants statuses as stable codes, amounts as numbers, and timestamps in ISO-8601.
- CLI wants a compact single line of text.
- An admin screen wants to add a `"Cancel order"` button if the status permits it.

If the use case concatenates strings or chooses JSON field names itself, **application policy gets locked to one presentation style**. Changing the UI language, date/time format, or API structure can force edits to the use case even though business rules have not changed.

Clean Architecture solves this by separating the **use case's response model** from the **presenter's view model**. The use case returns data with application semantics; the presenter converts that data into a form suited to a particular interface. Presenters can be tested independently using fixed responses.

This lesson belongs to the **Presenter** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module aims to separate business policy from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to evolve.

**After this lesson, you will be able to:**

1. Distinguish an application response model from a UI view model / DTO.
2. Explain the presenter as an output adapter and where the output boundary contract lives.
3. Test mappings for status, money, time, labels, and action availability without starting a web server.
4. Add a presenter for a new interface without modifying the use case.
5. Avoid pitfalls involving sensitive data, locale/time zones, presenter lifetimes, and API compatibility.

## 2. What Does a Presenter Do in Clean Architecture?

A **Presenter** is an **output adapter** that transforms a use case's result into data suited to a presentation mechanism. It can produce:

- A view model for a web page or desktop application.
- A response DTO for a REST API.
- Text lines or tables for a CLI.
- Data structures for PDF export, emails, or notifications.

The presenter decides **how to represent** things: labels, number formatting, dates/times, field grouping, visual status states, and message text. It never decides on behalf of the domain whether a transaction is permitted.

### 2.1. Distinguishing Three Data Models

| Model | Owner | Question It Answers | Example |
| --- | --- | --- | --- |
| **Domain model** | Domain | Which business objects and rules hold? | `Order`, `Money`, `OrderStatus` |
| **Use-case response model** | Application | What outcome did the application action just produce? | `OrderDetailsResponse` |
| **Presentation/view model** | Presenter / output adapter | What shape does a specific interface need? | `OrderDetailsViewModel`, `OrderDetailsApiResponse` |

The response model can hold `Instant`, status enums, and integer money in explicit units. The view model can hold `"Đã xác nhận"`, `"1.234.567 ₫"`, or a timestamp formatted in Vietnam time. **Never push interface-specific strings back into the use case.**

### 2.2. Data Flow and Dependency Direction

```mermaid
flowchart TB
    subgraph Outer["Interface Adapters / Frameworks & Drivers"]
      WEB["Web Controller"]
      PRES["Web Presenter"]
      API["API Presenter"]
      JSON["JSON / HTML / CLI response"]
      ROOT["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
      INPUT["GetOrderDetailsInputPort"]
      UC["GetOrderDetailsInteractor"]
      RESPONSE["OrderDetailsResponse"]
      READER["OrderReader (output port)"]
    end
    subgraph Domain["Domain"]
      ORDER["Order / OrderStatus"]
    end
    WEB --> INPUT
    UC -.->|"implements"| INPUT
    UC --> READER
    UC --> ORDER
    UC --> RESPONSE
    READER -.->|"implemented by"| DB["Persistence Adapter"]
    WEB --> PRES
    PRES --> RESPONSE
    API --> RESPONSE
    PRES --> JSON
    API --> JSON
    ROOT --> UC
    ROOT --> DB
```

The diagram shows a variant where **the input port returns a response model**, and the controller calls the presenter to build the view model. Another variant has the interactor call an application-defined **output boundary** implemented by the presenter. Both can follow the Dependency Rule if data types point inward and keep frameworks out of the use case.

## 3. Response Model Is Not View Model

Suppose a use case reads an order. The data needed by the application might be:

```java
// example/application/OrderDetailsResponse.java
package example.application;

import example.domain.Order;
import java.time.Instant;
import java.util.Objects;

public record OrderDetailsResponse(
        String orderId,
        Order.Status status,
        long totalVnd,
        Instant createdAt,
        boolean cancellationAllowed) {

    public OrderDetailsResponse {
        if (orderId == null || orderId.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid order result");
        }
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(createdAt, "createdAt");
    }
}
```

The response model expresses:

- Order ID as a stable value.
- Status as a domain enum, not a localized label.
- Money as integer VND, not a string with grouping separators.
- Time as an `Instant`, not bound to a display time zone.
- `cancellationAllowed` as the outcome of an already-evaluated application/domain policy, not a presenter decision guessed from status text.

The web presenter can transform that response into:

```java
// example/adapter/web/OrderDetailsViewModel.java
package example.adapter.web;

public record OrderDetailsViewModel(
        String heading,
        String orderNumber,
        String statusText,
        String totalText,
        String createdAtText,
        boolean cancelButtonVisible) {}
```

This is a **view model** for a specific presentation. If the website switches from a `"Cancel order"` button to an action menu, or updates status labels, the presenter/view model can change without forcing the use case to change.

### 3.1. Who Decides Action Eligibility?

The presenter may **show or hide** the button based on `cancellationAllowed`. Yet it is not what enforces cancellation rights. When the user clicks the button, the cancel-order use case must still verify permissions and current state.

A hidden button is not an authorization mechanism. Clients can send HTTP requests directly, use a CLI, or call another input adapter. **The policy for whether an order can be cancelled must be enforced in domain/use case; the presenter only depicts that policy outcome to the user.**

## 4. Two Ways to Organize an Output Boundary

In Clean Architecture designs, there are two common ways to connect an interactor to a presenter.

### 4.1. Approach A: Use Case Returns Response Model, Adapter Calls Presenter

```java
OrderDetailsResponse response =
        getOrderDetails.execute(new OrderDetailsQuery(orderId));
OrderDetailsViewModel view = presenter.present(response);
```

Characteristics:

- The input port returns the **application's response model**.
- The presenter is an adapter invoked by the controller or another outer component.
- The presenter can be a stateless function/class returning an immutable view model.
- Easy to test and easy to follow for synchronous use cases.
- The controller knows both the input port and the presenter, while **the use case does not know the presenter**.

This is the approach used throughout the running example in this lesson.

### 4.2. Approach B: Interactor Calls an Output Boundary

Some Clean Architecture styles place an **output boundary** in application:

```java
// example/application/OrderDetailsOutputBoundary.java
package example.application;

public interface OrderDetailsOutputBoundary {
    void present(OrderDetailsResponse response);
}
```

The interactor receives or is supplied an output boundary and calls `present(response)`. An adapter presenter implements that interface and builds the view model.

Characteristics:

- The use case does not return a view model; it calls an application-owned output contract.
- The presenter is an implementation of the output boundary.
- Can fit well when you want the interactor to control the output step explicitly.
- If the presenter stores the view model in a field, **instances must be scoped per request** or use a request-safe return mechanism; never share a mutable presenter singleton across requests.

Neither variant is mandatory for every project. **What stays invariant:** the response model belongs on the policy side; the presenter belongs on the outside; application never imports HTML, JSON, Spring MVC, or UI framework types.

## 5. Running Example: Viewing Order Details

We adopt these business assumptions:

1. An order has an ID, status, total in VND, and creation timestamp.
2. Orders in `DRAFT` status can be requested for cancellation; other statuses cannot in this example.
3. The use case reads the order and returns an interface-neutral response model.
4. The web presenter displays Vietnamese labels, VND money, and time in the `Asia/Ho_Chi_Minh` time zone.
5. The API presenter returns a stable status code, numeric total, and ISO-8601 timestamp.

This is a **Java 17 example**. Each code block is a logical file by package; domain and application know nothing of Spring, JSON serializers, or template engines.

### 5.1. Domain Entity Supplies Data and Rules

```java
// example/domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record Order(
        String id, Status status, long totalVnd, Instant createdAt) {

    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    public Order {
        if (id == null || id.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(createdAt, "createdAt");
    }

    public boolean canCancel() {
        return status == Status.DRAFT;
    }
}
```

`Order.canCancel()` is a status rule within the scope of this example. In a real product, cancellation eligibility may depend on payment, shipping, user permissions, or deadlines; in that case the entity/domain policy/use case must guard the full condition. The presenter receives only **the settled outcome**.

### 5.2. Application Query and Data-Reading Output Port

```java
// example/application/OrderDetailsQuery.java
package example.application;

public record OrderDetailsQuery(String orderId) {
    public OrderDetailsQuery {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

`OrderReader` is an output/gateway port owned by application because the use case needs to load orders. A JDBC or HTTP adapter implements it. `Optional.empty()` means no order exists; timeouts or read failures must be handled separately rather than disguised as "not found".

### 5.3. Input Port and Interactor Returning the Response Model

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

@FunctionalInterface
public interface GetOrderDetailsInputPort {
    OrderDetailsResponse execute(OrderDetailsQuery query);
}
```

```java
// example/application/GetOrderDetails.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class GetOrderDetails implements GetOrderDetailsInputPort {
    private final OrderReader orders;

    public GetOrderDetails(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public OrderDetailsResponse execute(OrderDetailsQuery query) {
        Objects.requireNonNull(query, "query");
        Order order = orders.findById(query.orderId())
                .orElseThrow(() -> new OrderNotFound(query.orderId()));

        return new OrderDetailsResponse(
                order.id(),
                order.status(),
                order.totalVnd(),
                order.createdAt(),
                order.canCancel());
    }

    public static final class OrderNotFound extends RuntimeException {
        public OrderNotFound(String id) {
            super("Order not found: " + id);
        }
    }
}
```

The interactor does not call `NumberFormat`, does not know the label `"Đã xác nhận"`, does not shift time to Vietnam hours, and builds no JSON. It returns data meaningful to the application: **which order, which business status, how much money, which instant, and whether cancellation may be requested under policy**.

### 5.4. Web Presenter Maps to a Vietnamese View Model

```java
// example/adapter/web/OrderDetailsViewModel.java
package example.adapter.web;

public record OrderDetailsViewModel(
        String heading,
        String orderNumber,
        String statusText,
        String totalText,
        String createdAtText,
        boolean cancelButtonVisible) {}
```

```java
// example/adapter/web/WebOrderDetailsPresenter.java
package example.adapter.web;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

public final class WebOrderDetailsPresenter {
    private final Locale locale;
    private final ZoneId zoneId;

    public WebOrderDetailsPresenter(Locale locale, ZoneId zoneId) {
        this.locale = Objects.requireNonNull(locale, "locale");
        this.zoneId = Objects.requireNonNull(zoneId, "zoneId");
    }

    public OrderDetailsViewModel present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");

        String statusText = switch (response.status()) {
            case DRAFT -> "Chờ xác nhận";
            case CONFIRMED -> "Đã xác nhận";
            case CANCELLED -> "Đã hủy";
        };

        // Create formatter locally: DecimalFormat is not thread-safe.
        DecimalFormat money = new DecimalFormat(
                "#,##0", DecimalFormatSymbols.getInstance(locale));
        String totalText = money.format(response.totalVnd()) + " ₫";

        DateTimeFormatter dateTime = DateTimeFormatter
                .ofPattern("dd/MM/yyyy HH:mm", locale)
                .withZone(zoneId);
        String createdAtText = dateTime.format(response.createdAt());

        return new OrderDetailsViewModel(
                "Chi tiết đơn hàng",
                "Mã đơn: " + response.orderId(),
                statusText,
                totalText,
                createdAtText,
                response.cancellationAllowed());
    }
}
```

The presenter:

- Converts enums into Vietnamese labels.
- Formats numbers by locale and appends the VND currency symbol.
- Converts `Instant` into a date/time string in the configured time zone.
- Translates the policy flag `cancellationAllowed` into the UI's `cancelButtonVisible`.
- Never calls the database, re-checks cancellation authority, or mutates entities.

`DecimalFormat` is not thread-safe, so the example constructs a local formatter per call. `DateTimeFormatter` is immutable and thread-safe, so it can be reused when safely configured. If a presenter serves concurrent requests, **never store a shared mutable `DecimalFormat` in a singleton field**.

### 5.5. API Presenter Has a Different Representation

A mobile API may need stable status codes and structured data instead of translated labels:

```java
// example/adapter/api/OrderDetailsApiResponse.java
package example.adapter.api;

public record OrderDetailsApiResponse(
        String orderId,
        String status,
        long totalVnd,
        String currency,
        String createdAt,
        boolean cancellationAllowed) {}
```

```java
// example/adapter/api/ApiOrderDetailsPresenter.java
package example.adapter.api;

import example.application.OrderDetailsResponse;
import java.util.Objects;

public final class ApiOrderDetailsPresenter {
    public OrderDetailsApiResponse present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");
        return new OrderDetailsApiResponse(
                response.orderId(),
                response.status().name(),
                response.totalVnd(),
                "VND",
                response.createdAt().toString(),
                response.cancellationAllowed());
    }
}
```

Two presenters consume the same `OrderDetailsResponse` yet produce two different contracts:

| Field / Aspect | Web Presenter | API Presenter |
| --- | --- | --- |
| Status | `"Đã xác nhận"` | `"CONFIRMED"` |
| Money | `"1.234.567 ₫"` | `1234567` and `"VND"` |
| Time | `"10/12/2026 09:00"` | `"2026-12-10T02:00:00Z"` |
| Action | `cancelButtonVisible` | `cancellationAllowed` |
| Language | Per web locale | Stable code for clients to translate |

When the website changes labels or formatting, only the web presenter needs edits. When API v2 changes JSON structure, the API presenter/response DTO can change per version. **There is no need to edit `GetOrderDetails` as long as use case semantics remain the same.**

Note: `totalVnd` is kept as integer VND in this example. To support multiple currencies or differing minor units, move to a domain `Money` Value Object and carry both amount and currency in the response model; never just swap currency labels in the presenter.

### 5.6. Controller Calls the Use Case and Then the Presenter

```java
// example/adapter/web/OrderDetailsController.java
package example.adapter.web;

import example.application.GetOrderDetailsInputPort;
import example.application.OrderDetailsQuery;
import example.application.OrderDetailsResponse;
import java.util.Objects;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
public final class OrderDetailsController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final WebOrderDetailsPresenter presenter;

    public OrderDetailsController(
            GetOrderDetailsInputPort getOrderDetails,
            WebOrderDetailsPresenter presenter) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.presenter = Objects.requireNonNull(presenter);
    }

    @GetMapping("/{id}")
    public OrderDetailsViewModel details(@PathVariable("id") String id) {
        OrderDetailsResponse response =
                getOrderDetails.execute(new OrderDetailsQuery(id));
        return presenter.present(response);
    }
}
```

The Controller is an HTTP input adapter, so it is allowed to know `@GetMapping` and `@PathVariable`. It receives the input port and presenter via its constructor, converts the path variable into a query, and asks the presenter to build the view model. **The use case knows neither the controller nor the concrete presenter.**

If you add another API controller, it can call the same input port and use `ApiOrderDetailsPresenter`. No order-reading policy needs duplication.

### 5.7. Mapping Errors in the HTTP Adapter

```java
// example/adapter/web/OrderDetailsHttpErrors.java
package example.adapter.web;

import example.application.GetOrderDetails;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class OrderDetailsHttpErrors {
    public record ErrorResponse(String code) {}

    @ExceptionHandler(GetOrderDetails.OrderNotFound.class)
    public ResponseEntity<ErrorResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorResponse("ORDER_NOT_FOUND"));
    }
}
```

Here the presenter handles **successful outcomes**. The exception handler is part of the HTTP output adapter, translating an application error into HTTP 404. The use case never throws `ResponseStatusException` and knows no status codes. A real product also needs safe contract handling for bad input, authorization, timeouts, and infrastructure failures without returning stack traces or SQL statements to clients.

### 5.8. Composition Root Wires Implementations Together

```java
// example/bootstrap/OrderDetailsConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.adapter.web.WebOrderDetailsPresenter;
import example.application.GetOrderDetails;
import example.application.GetOrderDetailsInputPort;
import example.application.OrderReader;
import java.time.ZoneId;
import java.util.Locale;
import javax.sql.DataSource;
import org.springframework.context.annotation.*;

@Configuration
public class OrderDetailsConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public GetOrderDetailsInputPort getOrderDetails(OrderReader orders) {
        return new GetOrderDetails(orders);
    }

    @Bean
    public WebOrderDetailsPresenter webOrderDetailsPresenter() {
        return new WebOrderDetailsPresenter(
                Locale.forLanguageTag("vi-VN"),
                ZoneId.of("Asia/Ho_Chi_Minh"));
    }
}
```

The composition root is allowed to know the JDBC adapter, use case, and web presenter in order to wire them. Spring instantiates the controller and injects dependencies via its constructor. You can swap `JdbcOrderReader` for another adapter implementing `OrderReader`; **do not put UI formatting logic into the composition root**.

## 6. Testing the Presenter: Verify Mapping with Fixed Inputs

Because the presenter is usually a pure class, testing its mapping requires no database, HTTP server, or Spring context. Construct a fixed response model and assert the view model.

### 6.1. Unit Testing the Web Presenter

```java
// example/adapter/web/WebOrderDetailsPresenterTest.java — JUnit 5
package example.adapter.web;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebOrderDetailsPresenterTest {
    private final WebOrderDetailsPresenter presenter =
            new WebOrderDetailsPresenter(
                    Locale.forLanguageTag("vi-VN"),
                    ZoneId.of("Asia/Ho_Chi_Minh"));

    @Test
    void mapsStatusMoneyAndInstantToVietnameseView() {
        var response = new OrderDetailsResponse(
                "O-42",
                Order.Status.CONFIRMED,
                1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"),
                false);

        OrderDetailsViewModel view = presenter.present(response);

        assertEquals("Chi tiết đơn hàng", view.heading());
        assertEquals("Mã đơn: O-42", view.orderNumber());
        assertEquals("Đã xác nhận", view.statusText());
        assertEquals("10/12/2026 09:00", view.createdAtText());
        assertFalse(view.cancelButtonVisible());
        assertTrue(view.totalText().endsWith(" ₫"));
        assertEquals("1234567",
                view.totalText().replaceAll("\\D", ""));
    }

    @Test
    void showsCancelActionOnlyWhenUseCaseAllowsIt() {
        var draft = new OrderDetailsResponse(
                "O-43",
                Order.Status.DRAFT,
                200_000L,
                Instant.parse("2026-12-10T02:00:00Z"),
                true);
        var confirmed = new OrderDetailsResponse(
                "O-44",
                Order.Status.CONFIRMED,
                200_000L,
                Instant.parse("2026-12-10T02:00:00Z"),
                false);

        assertTrue(presenter.present(draft).cancelButtonVisible());
        assertFalse(presenter.present(confirmed).cancelButtonVisible());
    }

    @Test
    void mapsEveryDomainStatusToAUserLabel() {
        assertEquals("Chờ xác nhận",
                presenter.present(response(Order.Status.DRAFT)).statusText());
        assertEquals("Đã xác nhận",
                presenter.present(response(Order.Status.CONFIRMED)).statusText());
        assertEquals("Đã hủy",
                presenter.present(response(Order.Status.CANCELLED)).statusText());
    }

    private OrderDetailsResponse response(Order.Status status) {
        return new OrderDetailsResponse(
                "O-1", status, 10_000L,
                Instant.parse("2026-12-10T02:00:00Z"), false);
    }
}
```

The test verifies what belongs to the presenter:

- Status labels map accurately.
- Money is represented as grouped digits and currency unit.
- `Instant` converts accurately into the configured local time zone.
- Policy flags map to view button visibility.
- The presenter does not need to read a clock or database to build its output.

The test uses a fixed timestamp, so it does not depend on the day it runs. Checking money via digits and unit suffix avoids coupling to exact grouping characters of one JDK version; if separator formatting is part of the product contract, add dedicated tests for the supported locale and runtime.

### 6.2. Unit Testing the API Presenter

```java
// example/adapter/api/ApiOrderDetailsPresenterTest.java — JUnit 5
package example.adapter.api;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ApiOrderDetailsPresenterTest {
    @Test
    void keepsMachineReadableStatusAmountAndUtcTimestamp() {
        var response = new OrderDetailsResponse(
                "O-42", Order.Status.CONFIRMED, 1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"), false);

        var api = new ApiOrderDetailsPresenter().present(response);

        assertEquals("O-42", api.orderId());
        assertEquals("CONFIRMED", api.status());
        assertEquals(1_234_567L, api.totalVnd());
        assertEquals("VND", api.currency());
        assertEquals("2026-12-10T02:00:00Z", api.createdAt());
        assertFalse(api.cancellationAllowed());
    }
}
```

This test guards the **machine-readable contract**. If API v2 renames fields or changes timestamp formatting, evaluate that via API versioning and contract tests—never rewrite use case tests just because JSON changed.

## 7. Testing the Use Case Independently of the Presenter

The use case must return the right **response model** without knowing UI labels. Test it using a fake repository:

```java
// example/application/GetOrderDetailsTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsTest {
    @Test
    void returnsApplicationResponseWithoutPresentationFormatting() {
        Order order = new Order(
                "O-42", Order.Status.CONFIRMED, 1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"));
        OrderReader fake = id -> Optional.of(order);
        var useCase = new GetOrderDetails(fake);

        OrderDetailsResponse response =
                useCase.execute(new OrderDetailsQuery("O-42"));

        assertEquals("O-42", response.orderId());
        assertEquals(Order.Status.CONFIRMED, response.status());
        assertEquals(1_234_567L, response.totalVnd());
        assertEquals(Instant.parse("2026-12-10T02:00:00Z"),
                response.createdAt());
        assertFalse(response.cancellationAllowed());
    }

    @Test
    void reportsMissingOrderAsApplicationOutcome() {
        OrderReader fake = id -> Optional.empty();
        var useCase = new GetOrderDetails(fake);

        assertThrows(GetOrderDetails.OrderNotFound.class,
                () -> useCase.execute(new OrderDetailsQuery("missing")));
    }
}
```

The test never asserts `"Đã xác nhận"`, `"1.234.567 ₫"`, or `"10/12/2026 09:00"` because those are **presenter decisions**. Thanks to this split:

- When `canCancel` policy changes, domain/use case tests update.
- When web language switches from Vietnamese to English, web presenter tests update.
- When API timestamp format changes, API presenter/contract tests update.
- When the database changes, persistence adapter tests update.

## 8. Changing the UI Without Editing the Use Case

### 8.1. Adding a CLI Presenter

A command-line interface might want a single-line summary:

```java
// example/adapter/cli/CliOrderDetailsPresenter.java
package example.adapter.cli;

import example.application.OrderDetailsResponse;
import java.util.Objects;

public final class CliOrderDetailsPresenter {
    public String present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");
        return "ORDER " + response.orderId()
                + " | " + response.status().name()
                + " | " + response.totalVnd() + " VND"
                + " | created=" + response.createdAt();
    }
}
```

The CLI adapter invokes the exact same `GetOrderDetailsInputPort` and then calls `CliOrderDetailsPresenter`. No queries or business logic need duplication. If the CLI needs friendlier formatting, change only the presenter and its tests.

### 8.2. Changing Web Locale and Time Zone

If the website begins serving users in other time zones, `WebOrderDetailsPresenter` can be configured with a different `Locale` and `ZoneId`. The use case continues returning `Instant`; it does not care whether the timestamp will render in Hanoi or Tokyo time.

Never infer a time zone solely from language: Vietnamese speakers can live in many countries. The adapter must obtain the zone from **trusted configuration/preferences** and apply an explicit default policy.

### 8.3. Changing the API Structure

API v1 might return:

```json
{
  "orderId": "O-42",
  "status": "CONFIRMED",
  "totalVnd": 1234567,
  "currency": "VND",
  "createdAt": "2026-12-10T02:00:00Z"
}
```

API v2 might group money into an object:

```json
{
  "id": "O-42",
  "state": "CONFIRMED",
  "amount": {
    "value": 1234567,
    "currency": "VND"
  },
  "createdAtUtc": "2026-12-10T02:00:00Z"
}
```

Two presenters or two mappers can transform the same response model into two schemas. If the API has independently released clients, keep v1 intact via compatibility commitments, versioning, contract tests, and deprecation processes. **Changing an interface without editing the use case does not give permission to break that interface's existing consumers.**

### 8.4. Comparing Scope of Change

| Change | Components Typically Edited | Must the Use Case Change? |
| --- | --- | --- |
| Change web status label | Web presenter and its tests | No |
| Change digit grouping/display currency symbol | Web presenter and its tests | No, if money semantics stay the same |
| Change display time zone | Config/presenter and its tests | No |
| Add a mobile API presenter | API adapter/presenter and contract tests | No |
| Change JSON field from `totalVnd` to `amount.value` | API presenter/DTO and versioning | No, if the response model still suffices |
| Order cancellation policy changes | Domain/use case and business tests | Possibly yes |
| Use case must expose an additional business fact for UI | Application response model/use case and tests | Yes |
| Add a new data source | Gateway port/adapter and integration tests | Usually no, if contract holds |

Good boundaries do not guarantee you will **never** edit a use case. When business requirements change or the response model lacks enough facts to represent the application outcome, application must be updated. The goal is avoiding policy edits for purely presentational changes.

## 9. Output Boundary: Controlling Presenter Lifecycle

If you pick the variant where the interactor calls `OrderDetailsOutputBoundary`, the presenter might hold the view model after receiving the response:

```java
// Example of a stateful presenter for a single execution.
public final class CapturingOrderDetailsPresenter
        implements OrderDetailsOutputBoundary {

    private OrderDetailsViewModel viewModel;

    @Override
    public void present(OrderDetailsResponse response) {
        viewModel = /* map response to view model */;
    }

    public OrderDetailsViewModel viewModel() {
        if (viewModel == null) {
            throw new IllegalStateException("No result yet");
        }
        return viewModel;
    }
}
```

This presenter has mutable state. If shared as a Spring singleton, two requests can overwrite each other's `viewModel`. When using this pattern, you can:

- Create a fresh presenter per execution/use case call.
- Use request scope with proper framework configuration.
- Design the output boundary with a request-safe return mechanism.
- Choose the variant where the use case returns the response model and the presenter is stateless, as in this lesson's main example.

**Never inject a mutable singleton presenter into a singleton interactor** and assume it is safe merely because the interface is called an output port. Audit lifetime and concurrency like any other dependency.

### 9.1. Do Not Pass View Models Back into the Use Case

An application-defined output boundary can take `OrderDetailsResponse`, yet must never take `ModelAndView`, `ResponseEntity`, `JsonNode`, or UI toolkit classes. If its signature includes those types, the inner layer is forced to know the presentation framework.

Right dependency direction:

```text
application:
  OrderDetailsOutputBoundary
  OrderDetailsResponse

adapter.web:
  WebOrderDetailsPresenter implements OrderDetailsOutputBoundary
  OrderDetailsViewModel
  Spring MVC / template / JSON serializer

adapter.cli:
  CliOrderDetailsPresenter implements OutputBoundary
  Cli output format
```

Adapters import application to implement the contract; application never imports adapters.

## 10. What a Presenter Should and Should Not Do

### 10.1. Tasks Fitting a Presenter

- Map enums/status codes to locale-appropriate labels.
- Format dates/times according to time zone and UI conventions.
- Format monetary amounts/quantities per output contract, once domain provides clear units and values.
- Reshape a response model into a view model or API DTO.
- Choose which fields appear on a given screen/response within the allowlist of exposed data.
- Prepare text/labels for empty states, successes, or use-case-determined business notices.

### 10.2. Tasks That Should Not Be Pushed into a Presenter

- Deciding on its own whether an order can be cancelled or a customer qualifies for a refund.
- Reading databases, calling APIs, checking inventory, or sending emails directly.
- Mutating entity state or executing transactions.
- Skipping authorization checks because a UI button was hidden.
- Calling `Instant.now()` itself to evaluate business validity.
- Guessing formatting rules on monetary amounts lacking explicit units.
- Returning an entire entity/ORM graph and letting a serializer pick which fields go out.

A presenter can **represent** an existing outcome; it should never invent new business truth.

### 10.3. Do Not Turn the Presenter into a "Second Controller"

If a presenter starts reading repositories, calling external services, checking permissions, and calculating prices, it has stepped beyond mapping. Move data retrieval and orchestration back to the use case; move policy to entities/domain services; keep the presenter focused on turning response models into outputs.

## 11. Testing the Presenter in Depth

### 11.1. Testing the Enum Mapping Table

Every domain status needs an explicit presentation outcome. Tests should cover **every enum branch**, preventing a new status from falling into an ambiguous default label.

```java
@Test
void mapsAllStatuses() {
    assertEquals("Chờ xác nhận",
            presenter.present(response(Order.Status.DRAFT)).statusText());
    assertEquals("Đã xác nhận",
            presenter.present(response(Order.Status.CONFIRMED)).statusText());
    assertEquals("Đã hủy",
            presenter.present(response(Order.Status.CANCELLED)).statusText());
}
```

If a `REFUNDED` status is added, the compiler can flag switch expressions needing updates. Tests must add the product-specified label; never let a new status display as `null` or an obscure internal code.

### 11.2. Testing Dates and Times at Time-Zone Boundaries

A UTC instant can render as a different calendar date locally. Tests should use a fixed `Instant` and specific `ZoneId`:

```java
Instant utc = Instant.parse("2026-12-10T17:30:00Z");
ZoneId tokyo = ZoneId.of("Asia/Tokyo");
// In Tokyo, this instant is 11/12/2026 02:30.
```

Never test with `LocalDateTime.now()` or the CI machine's default zone; results become environment-dependent. When the product supports daylight saving time, test instants around DST transitions and distinguish instants from user-entered local times.

### 11.3. Testing That Sensitive Data Does Not Appear

A view model should contain only the fields the UI needs. Test schemas/serialization to ensure you never accidentally expose:

- Full account numbers, access tokens, sensitive payment info.
- Internal notes or customer details unauthorized for viewing.
- ORM lazy proxies or internal relationships.
- Stack traces, SQL queries, hostnames, or provider error codes.

Do not test only the presenter class; an HTTP adapter integration/contract test should confirm the final JSON payload. Logging also needs a separate redaction policy because `record.toString()` can dump every field into logs.

### 11.4. Golden/Snapshot Tests: Use Selectively

Snapshot tests can be useful for HTML, email templates, or complex JSON, yet easily turn noisy on whitespace or trivial attribute shifts. Follow these guidelines:

- Assert key fields, labels, and semantics explicitly.
- Use snapshots when large structures are hard to specify with individual assertions.
- Review snapshot diffs as contract changes rather than auto-approving them.
- Keep formatter tests small, deterministic, and pinned to fixed locales/zones.

## 12. Common Mistakes

### 12.1. Use Case Returning Pre-Translated Strings

```java
// Not good: application depends on Vietnamese and currency display rules.
return new Result("Đã xác nhận", "1.234.567 ₫");
```

Return enums/statuses, money with units, and meaningful instants; let the presenter turn them into strings. If a notice is **fixed business content** (such as a policy rejection reason), the response model can carry a neutral business code/reason while the presenter translates/formats it for the interface.

### 12.2. Presenter Calling Use Cases or Repositories

If the presenter has to fetch more data, check whether the response model lacks info the UI needs. The use case can load it through a port and return an intentional projection. Never turn the presenter into a second use-case orchestrator.

### 12.3. Using One Response DTO for Every Channel

Web wants labels; API wants enum codes; CLI wants one line; PDF wants grouped fields. Sharing a single DTO packed with optional fields across all channels invites ambiguous states. Split view models by interface when they have **different reasons to change**, while avoiding mechanical copying if channels genuinely share one contract.

### 12.4. Stateful Presenter Shared Across Requests

A presenter holding `currentViewModel` or `StringBuilder` in a singleton field can leak data across users. Use a stateless presenter or guarantee per-request lifetimes; mutable formatters should be constructed locally or managed safely.

### 12.5. Inferring Action Permissions from Display Labels

Never write `statusText.equals("Chờ xác nhận")` to decide whether cancellation is allowed. That is a presentation string whose language can change. Base decisions on domain state and use-case-enforced policy.

### 12.6. Conflating Locale with Currency

A `vi-VN` UI language does not prove every amount is in VND. Vietnamese users can view USD transactions; money formatting must rely on the **value's currency**, while locale governs separators and symbol placement. If only VND exists under a lesson assumption, state the unit explicitly instead of over-generalizing wrongly.

### 12.7. Changing a Presenter and Accidentally Breaking the API Contract

Editing a JSON presenter can rename fields, change enums, or shift timestamp formats so older clients fail to parse. Changes that do not touch the use case still require versioning, compatibility policies, and consumer contract tests.

## 13. Refactoring When a Use Case Knows About the Interface

Suppose `GetOrderDetails` currently returns `String` or `ResponseEntity`. Refactor step by step:

1. **List the truly needed business facts.** Order ID, status, total amount, creation instant, action-policy outcome.
2. **Create a neutral application response model.** Use domain/standard types with explicit units and semantics.
3. **Update the use case to return the response model or call an output boundary.** Strip labels, money/date formatting, and framework types from application.
4. **Create a presenter for the current interface.** Map the response to a view model/DTO and write unit tests.
5. **Thin the controller into an input adapter.** Call the input port, invoke the presenter or receive the output boundary result, and map protocol errors.
6. **Add a second presenter.** E.g., CLI or API to prove the response model is not locked to one interface.
7. **Write contract/integration tests.** Verify final JSON/HTML, sensitive fields, and versioning.
8. **Audit import direction.** Application must never import web frameworks, JSON serializers, template engines, or concrete presenter classes.

There is no requirement to introduce an output boundary interface if returning a response model already meets your needs. When using an output boundary, design presenter lifetimes and interface types upfront.

## 14. Presenter Review Checklist

Before approving a change:

1. Does the presenter take an **application response model** or implement an output boundary in the right layer?
2. Does the view model belong to a **specific interface** and contain only fields that must be exposed?
3. Does the presenter avoid calling databases, networks, clocks, or mutating entities?
4. Are statuses and action permissions decided in domain/use case, rather than guessed by the presenter from labels?
5. Does money have an explicit currency/unit? Do timestamps have explicit configured zones and locales?
6. Are mutable formatters constructed per call or managed in a thread-safe manner?
7. Is the presenter stateful? Does its lifetime match requests and concurrency properly?
8. Do tests cover all enum variants, missing-data cases, time zones, and currency formatting?
9. Are there tests proving the use case holds no labels, JSON, HTML, or framework types?
10. Do API/HTML contracts have compatibility tests and sensitive-data safeguards?
11. Can a new presenter reuse the same response model without editing the use case?

## 15. Self-Assessment Exercises

### Exercise A — Separating Response Model from Display Strings

A use case returns:

```java
return "Đơn " + order.id() + " đã xác nhận lúc "
        + order.createdAt() + " với tổng tiền "
        + order.totalVnd() + " ₫";
```

**Task:** Design `OrderDetailsResponse` with status, monetary amount, and `Instant`; write a Vietnamese presenter producing labels and formatted time strings.

*Hint:* Keep the enum, integer with unit, and `Instant` in the response. Pass `Locale`/`ZoneId` to the presenter; the use case imports neither `DateTimeFormatter` nor `DecimalFormat`.

### Exercise B — Testing Status Mapping

A domain enum has `DRAFT`, `CONFIRMED`, and `CANCELLED`. Web shows Vietnamese labels; API returns enum codes.

**Task:** Write both presenters and test all statuses. Explain which tests change when `REFUNDED` is added.

*Hint:* Both presenter test suites must add the new mapping; use case tests change only if response model semantics or application policy changed.

### Exercise C — Changing the Interface While Keeping the Use Case

The web presenter returns `OrderDetailsViewModel` with formatted money strings and a cancel button; a mobile app wants `totalVnd` as a number and `createdAt` as ISO.

**Task:** Create `ApiOrderDetailsPresenter` and a dedicated output DTO. Identify which files change and which stay untouched.

*Hint:* Add the adapter/presenter/API DTO and contract tests; leave the input port, interactor, and response model untouched if existing data suffices.

### Exercise D — Distinguishing Presentation from Authorization

The presenter hides the cancel button when `cancellationAllowed == false`. A user still submits a cancel request using an HTTP client.

**Task:** Explain why hiding the button does not protect business rules and identify which layer must reject the request.

*Hint:* The use case/domain must re-verify current state, permissions, and preconditions; the presenter merely helps the UI depict action eligibility.

### Exercise E — Controlling Output Boundary State

An `OrderDetailsPresenter` stores `currentViewModel` in a field and is configured as a singleton.

**Task:** Describe the race condition that can occur, then choose one of three fixes: a stateless presenter returning a model, per-request instances, or passing a fresh output boundary per execution.

*Hint:* Never share mutable state across requests; audit lifetimes in the composition root / DI container and test two independent concurrent requests.

## 16. Key Takeaways

**A presenter transforms a use case's response model into the shape an interface needs.** The use case should return application-meaningful data such as IDs, statuses, money with explicit units, and instants; the presenter decides labels, formatting, locales, time zones, and view model or JSON structures.

In Clean Architecture, the presenter is an **output adapter**; when an output boundary is used, application owns the contract and the presenter implements it outside. Testing the presenter with fixed inputs protects presentation mappings, while testing the use case separately protects business policy. When adding web, mobile, CLI, or a new API version, you can swap presenters and interface contracts **without modifying the use case as long as business semantics stay unchanged**.
