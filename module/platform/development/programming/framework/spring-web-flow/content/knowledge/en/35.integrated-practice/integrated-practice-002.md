# Booking Flow with Search, Service Selection, and Confirmation

A booking application has multiple steps: the user **searches for services**, **selects a service**, **reviews the details**, and **confirms**. Meanwhile, the price may change, the last available slot may be booked by someone else, the user may navigate back to a previous screen, or they may submit the confirmation button twice. This is a realistic scenario for combining **Spring Web Flow (SWF)** with **Spring MVC, form binding, validation, scopes, sessions, security, and transactions**.

This exercise belongs to the **Integrated Practice** chapter of the `SPRING_WEB_FLOW` module. We build a booking flow for scheduled services such as workshops, consultations, or day experiences. The guide uses **Java 17 + Spring Framework 6.x + Spring Web Flow 3.x + Spring MVC/Thymeleaf** as the illustrative environment. The principles transfer to Web Flow 4.x/Spring 7 when using a compatible dependency set and Servlet API.

> **Scope:** This guide provides the structure, flow XML, Java contracts, screen templates, and test scenarios. To run it as a complete application, you need to implement the catalog/repository, create the mentioned classes, configure the database/Spring Security, add complete templates, and test against your actual dependency set. Do not treat isolated snippets as an already compiled, packaged, and deployed application.

## 1. Objectives and Deliverables

After completing this exercise, you will be able to:

1. Translate a booking journey into **states, events, transitions, and end-states**.
2. Use `view-state` for form input, `action-state` for service calls, and `flowScope` to retain the draft across steps.
3. Integrate `FlowRegistry`, `FlowExecutor`, and Web Flow handlers into Spring MVC's `DispatcherServlet`.
4. Bind and validate **only the fields the user is permitted to edit** on each screen; convert `String` request values into `LocalDate` or `Long`.
5. Re-query the catalog, display server-computed quotes, and perform final price/availability verification at commit time.
6. Orchestrate confirmation inside a transaction with authorization, concurrency control, and **idempotency**.
7. Test the happy path, invalid inputs, price changes, sold-out scenarios, cancellation, back navigation, timeouts, and duplicate submissions.

**Expected outcome:** after entering a keyword and date, the user sees matching services, selects one, reviews the price and contact information, and receives a booking confirmation code upon confirmation. No booking is created upon cancellation or when business checks fail.

## 2. Business Requirements and Trust Boundaries

| Step | Client-Entered Data | Server-Controlled Data | Success Condition |
| --- | --- | --- | --- |
| Search | `keyword`, `visitDate` | List of services, available dates | Returns matching list |
| Select | `serviceId` | View/select permissions, service info, reference availability | Valid ID, advances to quote |
| Review | `fullName`, `email` | Price, currency, policies, and service info | Valid contact information |
| Confirm | `confirm` event | Identity, permissions, price, remaining slots, transaction | Durable booking created exactly once |
| Cancel/Back | `cancel`/`back` event | Execution lifecycle and persisted state | Correct navigation, no transaction created |

Requirements that must be demonstrated upon completion:

- A `serviceId` not present in the catalog or not authorized for the user **cannot be confirmed** merely because the client submitted the parameter.
- Both the displayed price and the persisted price come from the server. If the new price differs from what the user reviewed, the flow must **require re-review and consent**.
- If the last slot has been taken, the service rejects booking creation; the flow routes the user to an updated list.
- Resubmitting the same business request does not create two bookings. Two concurrent transactions cannot exceed remaining capacity.
- The flow execution key, HTTP session cookie, hidden fields, and client events **are not proof of authorization**.

## 3. State Machine Decomposition

~~~mermaid
stateDiagram-v2
    [*] --> search
    search --> loadResults: find + validate
    loadResults --> choose: success
    choose --> search: back
    choose --> loadQuote: next + validate
    loadQuote --> review: success
    review --> choose: back
    review --> commitBooking: confirm + validate
    commitBooking --> completed: success
    commitBooking --> loadResults: unavailable
    commitBooking --> loadQuote: priceChanged
    search --> cancelled: cancel
    choose --> cancelled: cancel
    review --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
~~~

| State | Type | Responsibility | Related Data |
| --- | --- | --- | --- |
| `search` | `view-state` | Enter keyword and date | `draft.keyword`, `draft.visitDate` |
| `loadResults` | `action-state` | Fetch matching services from catalog | `flowScope.options` |
| `choose` | `view-state` | Select one result | `draft.serviceId` |
| `loadQuote` | `action-state` | Fetch latest price before review | `flowScope.quote` |
| `review` | `view-state` | Review price, enter contact info | `draft.fullName`, `draft.email` |
| `commitBooking` | `action-state` | Persist booking and return outcome | `draft.confirmationCode` |
| `completed` | `end-state` | End successfully | Confirmation code |
| `cancelled` | `end-state` | End without booking | No transaction |

Separating `loadResults` and `loadQuote` from the screens keeps queries explicit and mockable during flow testing. They are **read** actions that can return updated data. `commitBooking` is a **write** action, so business constraints must be re-verified there.

## 4. Component Diagram and Directory Structure

~~~mermaid
flowchart TD
    Browser["Browser: form + event"] --> Security["Spring Security filter chain"]
    Security --> MVC["DispatcherServlet / FlowHandlerAdapter"]
    MVC --> Flow["FlowExecutor / state machine"]
    Flow --> Actions["BookingFlowActions"]
    Flow --> Catalog["ServiceCatalog"]
    Actions --> Catalog
    Actions --> Reservation["ReservationService @Transactional"]
    Reservation --> DB["Database: slots + bookings + unique constraint"]
    Flow --> View["Thymeleaf ViewResolver"]
    View --> Browser
~~~

Suggested layout:

~~~text
src/main/java/com/example/booking/
  config/BookingWebFlowConfig.java
  flow/BookingDraft.java
  flow/BookingFlowActions.java
  catalog/ServiceCatalog.java
  catalog/ServiceOption.java
  catalog/PriceQuote.java
  reservation/ReservationCommand.java
  reservation/ConfirmationReceipt.java
  reservation/ReservationService.java
  reservation/ReservationRepository.java
src/main/resources/
  flows/booking/booking-flow.xml
  templates/booking/search.html
  templates/booking/choose.html
  templates/booking/review.html
  templates/booking/completed.html
  templates/booking/cancelled.html
  messages_vi.properties
~~~

Spring Web Flow manages the journey; `BookingFlowActions` handles form-bound actions; `ServiceCatalog` provides lookup data; `ReservationService` is the enforcement gate for permissions, pricing, capacity, and transactions. Never store per-user data in mutable fields of singleton controllers or services.

### 4.1. Reference Dependencies

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.webflow:spring-webflow:3.0.2'
    runtimeOnly 'org.postgresql:postgresql'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

This is an illustrative `dependencies` block for a Spring Boot 3.x project and omits plugins, Java toolchain, repositories, and database configuration. If targeting Spring 7/Boot 4, use the SWF 4.x branch and a compatible Servlet container. In real deployments, verify SWF patches, Spring Security, and the dependency tree.

## 5. Draft Model in flowScope

Users may only modify fields exposed in the corresponding form; all remaining fields are server-controlled:

| Property | Type | Source | Client-Bindable? |
| --- | --- | --- | --- |
| `keyword` | `String` | `search` form | Yes, at `search` |
| `visitDate` | `LocalDate` | `search` form | Yes, at `search` |
| `serviceId` | `Long` | `choose` form | Yes, at `choose` |
| `fullName`, `email` | `String` | `review` form | Yes, at `review` |
| `requestId` | `String` | Generated by server when flow starts | No |
| `confirmationCode`, `notice` | `String` | Updated by server | No |
| `quote` and `options` | DTO/collection from catalog | Server actions | No |

~~~java
package com.example.booking.flow;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.format.annotation.DateTimeFormat;

public class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;
    private String keyword;
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate visitDate;
    private Long serviceId;
    private String fullName;
    private String email;
    private final String requestId = UUID.randomUUID().toString();
    private String confirmationCode;
    private String notice;

    public String getKeyword() { return keyword; }
    public void setKeyword(String value) { keyword = value; }
    public LocalDate getVisitDate() { return visitDate; }
    public void setVisitDate(LocalDate value) { visitDate = value; }
    public Long getServiceId() { return serviceId; }
    public void setServiceId(Long value) { serviceId = value; }
    public String getFullName() { return fullName; }
    public void setFullName(String value) { fullName = value; }
    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }
    public String getRequestId() { return requestId; }
    public String getConfirmationCode() { return confirmationCode; }
    public void setConfirmationCode(String value) { confirmationCode = value; }
    public String getNotice() { return notice; }
    public void setNotice(String value) { notice = value; }
}
~~~

`BookingDraft` is instantiated **per execution**, so the idempotency key is generated once in the constructor/initializer. Objects placed into the flow execution repository must comply with snapshot/serialization policies; do not put an `EntityManager`, database connections, HTTP requests, or service beans into the draft.

A single HTTP session can hold multiple flow executions. To prevent mixing data across two tabs, rely on each execution's `flowScope` and never store selections in a singleton:

~~~java
@Controller
class UnsafeController {
    private Long selectedServiceId; // Wrong: shared mutable field
}
~~~

### 5.1. Catalog Contract

~~~java
// Place each public top-level type in its own .java file in a real project.
public record ServiceOption(
    Long id, String title, int remaining, BigDecimal displayPrice) {}

public record PriceQuote(
    Long serviceId, LocalDate visitDate,
    BigDecimal amount, String currency) {}

public interface ServiceCatalog {
    List<ServiceOption> search(String keyword, LocalDate visitDate);
    Optional<ServiceOption> find(Long id, LocalDate visitDate);
    PriceQuote quote(Long id, LocalDate visitDate);
}
~~~

These record classes are server-constructed DTOs. `remaining` and `displayPrice` are strictly **informational snapshots at search time**. The confirmation service must re-verify available slots and current prices in the database; the client must never send `displayPrice` or `amount` and expect the server to persist it blindly.

## 6. Main Flow XML

File `src/main/resources/flows/booking/booking-flow.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.booking.flow.BookingDraft"/>

    <view-state id="search" view="booking/search" model="draft">
        <binder>
            <binding property="keyword" required="true"/>
            <binding property="visitDate" required="true"/>
        </binder>
        <transition on="find" to="loadResults">
            <evaluate expression="bookingActions.validateSearch(draft, messageContext)"/>
        </transition>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="loadResults">
        <evaluate expression="bookingCatalog.search(draft.keyword, draft.visitDate)"
                  result="flowScope.options"/>
        <transition on="success" to="choose"/>
    </action-state>

    <view-state id="choose" view="booking/choose" model="draft">
        <binder>
            <binding property="serviceId" required="true"/>
        </binder>
        <transition on="next" to="loadQuote">
            <evaluate expression="bookingActions.validateSelection(draft, messageContext)"/>
        </transition>
        <transition on="back" to="search" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="loadQuote">
        <evaluate expression="bookingCatalog.quote(draft.serviceId, draft.visitDate)"
                  result="flowScope.quote"/>
        <transition on="success" to="review"/>
    </action-state>

    <view-state id="review" view="booking/review" model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="confirm" to="commitBooking">
            <evaluate expression="bookingActions.validateContact(draft, messageContext)"/>
        </transition>
        <transition on="back" to="choose" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="commitBooking">
        <evaluate expression="bookingActions.commit(draft, quote)"/>
        <transition on="success" to="completed" history="invalidate"/>
        <transition on="unavailable" to="loadResults"/>
        <transition on="priceChanged" to="loadQuote"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

Explanation of details:

- `<var name="draft">` creates the draft in flow scope when an execution starts.
- `model="draft"` binds the form to the Java object. `<binder>` creates an **allowed field whitelist** specific to that state; `requestId`, `price`, and `confirmationCode` are excluded.
- `validateSearch`, `validateSelection`, and `validateContact` return `boolean`; returning `false` in a transition action blocks the transition and lets errors from `messageContext` render.
- `loadResults`/`loadQuote` store server-fetched data in `flowScope`; no client-submitted price is read.
- `commitBooking` receives a String outcome: `success`, `unavailable`, or `priceChanged`. These events have explicit transitions.
- `back`/`cancel` events use `bind="false"` so the user is not forced to complete a form when leaving a step.
- Both `end-state`s terminate the execution. Long-term receipt access should read from the database via a separate authorized endpoint.

**Error branch to add:** When `catalog.quote` cannot find the service, use an action wrapper that returns an `unavailable` event and transitions to `loadResults`; do not let a valid business condition turn into an unhandled server error. When search criteria change, clear stale `draft.serviceId` and `quote` before using the new selection; on the sold-out branch, also clear the no-longer-valid selection.

## 7. Configuring Web Flow with Spring MVC and Thymeleaf

The flow XML must be registered so `DispatcherServlet` handles requests. Integration steps:

1. `FlowDefinitionRegistry` loads `booking-flow.xml` under flow ID `booking`.
2. `FlowExecutor` manages starting, pausing, and resuming executions.
3. `FlowHandlerMapping` maps requests to the flow ID, e.g. `GET /booking`.
4. `FlowHandlerAdapter` bridges Spring MVC to `FlowExecutor`.
5. `MvcViewFactoryCreator` uses `ThymeleafViewResolver` to render logical view IDs `booking/search`, `booking/choose`, and `booking/review`.

Java Config example based on Spring Web Flow 3:

~~~java
package com.example.booking.config;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class BookingWebFlowConfig extends AbstractFlowConfiguration {
    private final ViewResolver thymeleafResolver;

    public BookingWebFlowConfig(
        @Qualifier("thymeleafViewResolver") ViewResolver thymeleafResolver) {
        this.thymeleafResolver = thymeleafResolver;
    }

    @Bean
    public MvcViewFactoryCreator bookingViewFactoryCreator() {
        MvcViewFactoryCreator factory = new MvcViewFactoryCreator();
        factory.setViewResolvers(List.of(thymeleafResolver));
        factory.setUseSpringBeanBinding(true);
        return factory;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
            .setViewFactoryCreator(bookingViewFactoryCreator())
            .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices())
            .addFlowLocation(
                "classpath:/flows/booking/booking-flow.xml", "booking")
            .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry());
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
~~~

This example assumes Spring Boot already created a `thymeleafViewResolver` bean via the starter. If your project has multiple `ViewResolver`s, match the actual bean name/`@Qualifier` and check resolver ordering. For Web Flow Ajax fragments, Thymeleaf provides dedicated configuration for `AjaxThymeleafViewResolver`/`FlowAjaxThymeleafView`; this foundational exercise uses full-page forms.

**Do not accidentally declare another controller mapped to `/booking` colliding with the flow.** The primary route should be handled by the Web Flow handler unless the application deliberately uses a `FlowHandler` or coordinating route. At startup, if flow beans fail to load, check Spring/SWF versions, resource paths, view resolvers, and bean types.

### 7.1. Execution Continuation URL

An illustrative request sequence:

~~~http
GET /booking HTTP/1.1

POST /booking?execution=e1s1 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId_find=Search&keyword=workshop&visitDate=2027-01-15
~~~

`execution=e1s1` is an example execution key; actual formatting depends on the repository and `FlowUrlHandler`. Templates should use **`flowExecutionUrl` provided by Web Flow**, rather than constructing URLs manually or treating the execution key as proof of authorization.

In the standard model, Web Flow redirects when entering a new view-state following the **Post/Redirect/Get** pattern. A browser refresh usually does not replay the user's POST, yet you must still guard against duplicate submissions in the service because concurrent requests or client retries can occur.

## 8. Wiring Thymeleaf Forms to Flow Events

The HTML snippets below focus on **forms and events**. Before deployment, add layout, `MessageContext` error rendering, accessibility support, loading states, price formatting, and proper UI components.

### 8.1. `booking/search.html` — Search Criteria Input

~~~html
<h1>Search Available Services</h1>
<form method="post" th:action="${flowExecutionUrl}" th:object="${draft}">
    <label for="keyword">Keyword</label>
    <input id="keyword" type="text" th:field="*{keyword}"
           maxlength="100" required>

    <label for="visitDate">Visit Date</label>
    <input id="visitDate" type="date" th:field="*{visitDate}" required>

    <input th:if="${_csrf != null}" type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">

    <button type="submit" name="_eventId_find">Search</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form>
~~~

`th:field="*{visitDate}"` binds the value to `LocalDate` via Spring's `FormattingConversionService` and `@DateTimeFormat(iso = ISO.DATE)` on the model. HTML attributes like `required` or `maxlength` do not replace server-side validation.

When using Spring Security with Thymeleaf, `th:action` can run through `RequestDataValueProcessor` to automatically inject the CSRF token. If the view integration already emits the token, do not add a duplicate hidden field; inspect the rendered HTML. Requests missing or presenting an invalid token must be rejected per security policy.

### 8.2. `booking/choose.html` — Selecting a Search Result

~~~html
<h1>Select a Service</h1>
<p th:if="${#lists.isEmpty(options)}">
    No matching services found; go back to change your keyword or date.
</p>
<form method="post" th:action="${flowExecutionUrl}" th:object="${draft}">
    <div th:each="offer : ${options}">
        <label>
            <input type="radio" th:field="*{serviceId}"
                   th:value="${offer.id}">
            <span th:text="${offer.title}">Service Name</span>
            <span th:text="${offer.displayPrice}">Price</span>
            <span th:text="${offer.remaining}">0</span> slots left
        </label>
    </div>
    <input th:if="${_csrf != null}" type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_back" formnovalidate>Back</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form>
~~~

The radio button submits only the **ID**, while the name/price/slots come from the catalog. If a client deliberately submits an ID outside the result list, `validateSelection` must catch it; the confirmation service still re-checks permissions, existence, and actual availability.

### 8.3. `booking/review.html` — Reviewing Quote and Entering Contact Info

~~~html
<h1>Review Booking</h1>
<p>Service ID: <span th:text="${quote.serviceId}"></span></p>
<p>Date: <span th:text="${quote.visitDate}"></span></p>
<p>Quoted Price:
    <strong th:text="${quote.amount}"></strong>
    <span th:text="${quote.currency}"></span>
</p>

<form method="post" th:action="${flowExecutionUrl}" th:object="${draft}">
    <label for="fullName">Full Name</label>
    <input id="fullName" type="text" th:field="*{fullName}"
           maxlength="120" required>

    <label for="email">Email</label>
    <input id="email" type="email" th:field="*{email}"
           maxlength="200" required>

    <input th:if="${_csrf != null}" type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit" name="_eventId_confirm">Confirm Booking</button>
    <button type="submit" name="_eventId_back" formnovalidate>Change Service</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form>
~~~

Users need to see the **name, date, price, currency, and key terms** before confirming. This snippet displays only the ID to stay concise; a real project should render the server-resolved service title. The price comes from `quote` in flow scope, with no client-editable `price` input.

### 8.4. `booking/completed.html` and `booking/cancelled.html`

~~~html
<!-- In completed.html -->
<h1>Booking Confirmed</h1>
<p>Booking Code: <strong th:text="${draft.confirmationCode}">CODE</strong></p>

<!-- In cancelled.html, a separate template -->
<h1>Operation Cancelled</h1>
<p>No new booking was created.</p>
~~~

These are two **fragments representing two separate templates**—do not paste them into a single file in your project. Once the flow ends, the execution may no longer exist. Receipts meant to be reopened later should be a dedicated resource like `GET /reservations/{id}` that reads from the database and checks user authorization.

## 9. BookingFlowActions: Validating Before Transitioning

`BookingFlowActions` is a Spring service typically shared across requests; all methods accept `draft` from the flow and never store session state in fields of the bean itself.

~~~java
package com.example.booking.flow;

import java.time.Clock;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import com.example.booking.catalog.ServiceCatalog;
import com.example.booking.catalog.ServiceOption;
import com.example.booking.catalog.PriceQuote;
import com.example.booking.reservation.ReservationCommand;
import com.example.booking.reservation.ReservationService;
import com.example.booking.reservation.ConfirmationReceipt;
import com.example.booking.reservation.NoAvailabilityException;
import com.example.booking.reservation.PriceChangedException;

@Service("bookingActions")
public class BookingFlowActions {
    private final ServiceCatalog catalog;
    private final ReservationService reservationService;
    private final Clock clock;

    public BookingFlowActions(ServiceCatalog catalog,
                              ReservationService reservationService,
                              Clock clock) {
        this.catalog = catalog;
        this.reservationService = reservationService;
        this.clock = clock;
    }

    public boolean validateSearch(BookingDraft draft, MessageContext messages) {
        boolean valid = true;
        if (!StringUtils.hasText(draft.getKeyword())) {
            messages.addMessage(new MessageBuilder().error()
                .source("keyword").defaultText("Enter a search keyword").build());
            valid = false;
        }
        LocalDate date = draft.getVisitDate();
        if (date == null || date.isBefore(LocalDate.now(clock))) {
            messages.addMessage(new MessageBuilder().error()
                .source("visitDate").defaultText("Select a valid date").build());
            valid = false;
        }
        return valid;
    }

    public boolean validateSelection(BookingDraft draft, MessageContext messages) {
        Long id = draft.getServiceId();
        List<ServiceOption> options =
            catalog.search(draft.getKeyword(), draft.getVisitDate());
        boolean valid = id != null && options.stream()
            .anyMatch(option -> Objects.equals(option.id(), id));
        if (!valid) {
            messages.addMessage(new MessageBuilder().error()
                .source("serviceId")
                .defaultText("Service is no longer eligible").build());
        }
        return valid;
    }

    public boolean validateContact(BookingDraft draft, MessageContext messages) {
        boolean nameOk = StringUtils.hasText(draft.getFullName());
        boolean emailOk = StringUtils.hasText(draft.getEmail())
            && draft.getEmail().contains("@");
        if (!nameOk) {
            messages.addMessage(new MessageBuilder().error()
                .source("fullName").defaultText("Enter full name").build());
        }
        if (!emailOk) {
            messages.addMessage(new MessageBuilder().error()
                .source("email").defaultText("Email is invalid").build());
        }
        return nameOk && emailOk;
    }

    public String commit(BookingDraft draft, PriceQuote quote) {
        try {
            ReservationCommand command = new ReservationCommand(
                draft.getRequestId(), draft.getServiceId(),
                draft.getVisitDate(), draft.getFullName(),
                draft.getEmail(), quote.amount());
            ConfirmationReceipt receipt = reservationService.confirm(command);
            draft.setConfirmationCode(receipt.code());
            return "success";
        } catch (NoAvailabilityException expected) {
            draft.setNotice("The service just sold out, please choose another");
            draft.setServiceId(null);
            return "unavailable";
        } catch (PriceChangedException expected) {
            draft.setNotice("The price has changed, please review again");
            return "priceChanged";
        }
    }
}
~~~

To use this snippet, you need a `ServiceCatalog` implementation, `ReservationService`, `ReservationCommand`, `ConfirmationReceipt`, and the two corresponding business exception classes. Checking email with `contains("@")` is **simplified for illustration** and not production-grade validation; use `@Email`/`@NotBlank` and enforce length limits, encoding, and proper PII handling.

Here, `Clock` is injected so future-date tests can use a fixed clock. Example registration:

~~~java
@Bean
public Clock clock() {
    return Clock.systemUTC();
}
~~~

If service dates follow a local timezone (e.g., open only in Vietnam's timezone), use a `Clock` and `ZoneId` consistent with business rules. Avoid calling `LocalDate.now()` across layers with mismatched timezones.

### 9.1. MessageContext Mechanism and Returning boolean

`messageContext` is the API for recording per-field/severity messages that can survive flow redirects. When `validateSearch` returns `false` inside a transition, Web Flow stays in the `view-state` and renders error messages. If parsing `visitDate` fails directly at the binder, the transition does not run; you must display **both auto-generated binding errors and validation errors**.

Do not collapse every error into a generic unfielded banner: `visitDate` errors should appear near the date input, `serviceId` errors near the options, and email errors near the email field. With Thymeleaf, how messages are accessed depends on `MvcViewFactoryCreator` and binding setup, so verify the rendered HTML.

### 9.2. Additions Needed in a Real Application

- When the user changes `keyword`/`visitDate` criteria, clear the old `serviceId`, quote, and notice. You can do this inside an action on the `find` transition.
- When `quote(...)` becomes invalid because the service disappeared, convert the business error into a safe navigation outcome rather than letting an unhandled exception surface on screen.
- If the catalog is restricted by role or region, enforce authorization both in catalog queries and in the confirmation service.
- Do not catch broad `Exception` or `RuntimeException` and return `success`; database errors, access-denied errors, and programming bugs must preserve their semantics.

## 10. Confirmation Service with Transactions and Idempotency

The system needs a contract decoupled from Web Flow to ensure a booking is persisted only when all final conditions hold. Define the types:

~~~java
// Place each public record/interface below in its own .java file.
public record ReservationCommand(
    String requestId,
    Long serviceId,
    LocalDate visitDate,
    String fullName,
    String email,
    BigDecimal acceptedPrice) {}

public record ConfirmationReceipt(String code) {}

public interface ReservationService {
    ConfirmationReceipt confirm(ReservationCommand command);
}
~~~

`acceptedPrice` is passed from `flowScope.quote` generated **server-side** by the catalog. It is still not unconditionally trusted: `ReservationService` must read the current price at commit time and compare. In addition, the service must ensure the quote corresponds to the **exact service and date** in the command so stale quotes are never reused.

### 10.1. Suggested Database Schema

| Table | Key Columns | Required Constraints |
| --- | --- | --- |
| `service` | `id`, `title`, `status` | Unique ID, valid status |
| `service_slot` | `service_id`, `visit_date`, `capacity`, `reserved`, `current_price`, `version` | Unique slot per service/date; `reserved <= capacity` |
| `reservation` | `id`, `user_id`, `request_id`, `service_id`, `visit_date`, `price`, `status` | `UNIQUE(user_id, request_id)` |

Suppose two users pick the last slot simultaneously: a `search()` query cannot guarantee exclusive access while they fill out the form. Only the **transaction at confirmation time** decides who succeeds.

### 10.2. Business Algorithm

~~~text
confirm(command) inside transaction:
  userId = authenticated identity from Spring Security
  verify user is authorized for the selected service and date
  if (userId, requestId) already has a reservation:
      return the same confirmationCode, do not decrement slots again
  read service_slot and lock or check version accordingly
  if slot has no remaining capacity: throw NoAvailability
  read current price from database
  if price does not match acceptedPrice: throw PriceChanged
  re-validate contact info, service status, and date
  increment reserved by 1, insert reservation in the same transaction
  commit succeeds
  return confirmationCode from database
~~~

A **skeleton** Java example; repositories, principal provider, exceptions, and entity builders are left for you to implement:

~~~java
@Transactional
public ConfirmationReceipt confirm(ReservationCommand command) {
    String userId = currentPrincipal.requireUserId();

    var existing = reservationRepository.findByUserIdAndRequestId(
        userId, command.requestId());
    if (existing.isPresent()) {
        return new ConfirmationReceipt(existing.get().getConfirmationCode());
    }

    var slot = slotRepository.findForUpdate(
        command.serviceId(), command.visitDate())
        .orElseThrow(NoAvailabilityException::new);

    authorization.checkBookingAllowed(userId, slot);
    if (slot.getReserved() >= slot.getCapacity()) {
        throw new NoAvailabilityException();
    }
    if (slot.getCurrentPrice().compareTo(command.acceptedPrice()) != 0) {
        throw new PriceChangedException();
    }

    validateContact(command.fullName(), command.email());
    slot.setReserved(slot.getReserved() + 1);
    Reservation saved = reservationRepository.save(
        createReservation(userId, slot, command));
    return new ConfirmationReceipt(saved.getConfirmationCode());
}
~~~

**Concurrency note:** checking `findByUserIdAndRequestId` followed by `save` is **insufficient** to stop two concurrent transactions that both miss the uncommitted row. The database must enforce the corresponding unique constraint; when one transaction fails on key collision, roll back the failed transaction, query the committed booking, and return the receipt per your idempotency policy. For slots, `findForUpdate` suggests pessimistic locking; if you choose optimistic locking with `@Version`, handle version conflicts explicitly.

Never wrap an entire multi-step web journey in **one long-running database transaction spanning multiple HTTP requests**. Each lookup is a short operation, while the write transaction opens only at the commit step. If you need pre-payment holds, design a timed hold state, release mechanism, and separate timeout handling.

### 10.3. Booking Committed but Response Lost

Suppose the database commits, yet the connection to the browser drops before the `completed` page arrives. The user resubmits `confirm`. The service must receive the same `requestId`, locate the already-created booking, and **return the existing receipt**. Generating a new request ID on every retry easily leads to duplicate bookings.

If the booking committed and the flow execution is completely gone, the user may need a **Lookup Bookings** page scoped by their account and booking code. That is why durable business state belongs in the database rather than depending on `flowScope` lifetime.

## 11. Handling Sold-Out and Price-Changed Branches

A multi-step exercise succeeds only when failure branches are part of the design.

### 11.1. Sold Out at Confirmation

Example:

1. `search` returns workshop A with **1 slot**.
2. The user selects A and moves to `review`.
3. Another user books the last slot.
4. The first user sends `confirm`.
5. `ReservationService.confirm` sees zero remaining slots and throws `NoAvailabilityException`.
6. `BookingFlowActions.commit` returns `unavailable`, Web Flow runs `loadResults`, and returns to `choose` with the updated list.

At step 6, if A no longer exists in `options`, clear `draft.serviceId` and display "The service just sold out, please choose another". Never auto-select another service on the user's behalf.

### 11.2. Price Changed After Quote Review

Suppose the user views service B at **300,000 VND**, but the database price updates to **350,000 VND** before `confirm` is sent.

| Moment | Amount | Handling |
| --- | --- | --- |
| `loadQuote` | 300,000 VND | Display known quote |
| `commitBooking` | 350,000 VND | Reject commit with `priceChanged` |
| Return to `loadQuote` | 350,000 VND | Fetch new quote, re-render `review` |
| Next `confirm` | 350,000 VND if unchanged | Service re-verifies before committing |

**Do not silently charge the new price** when the user only agreed to the old price. If your system offers a price-lock window, model a quote entity with ID, expiry, version, and server validation policy; a bare `BigDecimal` in `flowScope` does not guarantee an immutable price lock.

### 11.3. Unknown Errors

Database connection drops, payment gateway timeouts, or programming bugs do not belong to `unavailable`/`priceChanged`. Never catch all exceptions and turn them into `success` or "sold out". Classify errors, ensure rollback, and display a safe recovery message. If the commit outcome is **uncertain**, verify status via the idempotency key before retrying a write.

## 12. Data Scopes and Execution Lifecycle

| Data | Recommended Scope | Why |
| --- | --- | --- |
| `draft` | `flowScope` | One draft spanning screens of the same execution |
| `options` | `flowScope` here; or `viewScope` if loaded via `on-render` | Reference list, reloadable |
| `quote` | `flowScope` | Needed on `review` and at commit; still verified on server |
| Field errors | `messageContext` | Binding/validation messages |
| Transition notices | `flashScope` or `messageContext` | Short-lived across steps |
| `confirmationCode` | Draft for immediate render; database for official storage | Long-term receipt independent of flow |
| `userId` and permissions | Spring Security/service | Never read from hidden fields or flow events |
| `ServiceCatalog` and `ReservationService` | Stateless Spring beans | Shared via injection, hold no personal choices |

### 12.1. Back Navigation and Multiple Tabs

Spring Web Flow can save snapshots to support returning to earlier states. However, an old snapshot can contain stale prices and selections. When the user returns from `review` to `choose` and selects again, fetch a fresh quote; at confirmation, the service re-checks conditions inside the transaction. Browser Back **must never become a way to reuse expired permissions**.

One HTTP session can contain multiple executions. If two tabs open two separate flows, each tab gets its own `draft`. Also test the case where two tabs **deliberately share the same execution URL**: concurrent mutations to the same execution must be handled by snapshot/flow repository policies and service-level checks.

### 12.2. When a Session or Execution Expires

Flows can expire due to session timeout, repository limits on executions/snapshots, or application restarts. Never assume an old `execution` URL stays valid. When an execution is gone:

1. Never attempt to create a booking from unverified values left in the browser.
2. Inform the user the flow expired and provide a clear path to start over.
3. If a booking already committed, allow looking it up from the database after authentication.
4. Never display a previous user's data if the session switched accounts.

Parameters like `max-executions` and `max-execution-snapshots` must be tuned for load, multi-tab usage, and memory; raising them without bound inflates session memory. In multi-instance deployments, check HTTP session/flow execution storage and failover behavior across nodes.

## 13. Spring Security, CSRF, and Data Boundaries

This application handles user data and write operations, so security must apply at every layer:

- **HTTP/URL:** `SecurityFilterChain` governs `/booking` and flow continuation URLs. If login is required before commit, enforce that policy on the server.
- **CSRF:** POST forms carrying `_eventId_find`, `_eventId_next`, `_eventId_confirm`, `_eventId_back`, and `_eventId_cancel` must include a valid token when using cookie-based sessions with CSRF protection.
- **Authorization:** `ReservationService` reads the principal from Spring Security and verifies permission to book the selected service/date; never trust a client-sent `userId`.
- **Binding whitelist:** `search` accepts only `keyword`/`visitDate`, `choose` accepts only `serviceId`, and `review` accepts only `fullName`/`email`.
- **Output encoding:** use `th:text` to escape service titles and customer names; avoid injecting untrusted HTML/JS onto the review page.
- **Transaction:** the database is the source of truth for verifying prices, capacity, status, unique keys, and committing.
- **Logs:** avoid logging session IDs, execution keys, CSRF tokens, raw emails, or sensitive personal data.

None of these controls can be replaced by hiding UI buttons. Users can craft a `confirm` event or a different `serviceId` directly in an HTTP request. Web Flow only executes transitions valid for the current state; **a valid transition does not imply transaction authorization**.

## 14. Testing Every Branch of the State Machine

An integrated exercise must verify both navigation logic and business invariants. Use unit tests for actions/validators, flow tests via `org.springframework.webflow.test.execution`, HTTP integration tests for MVC/security, and database tests for real concurrency.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | GET `/booking` | Enters `search`, creates new execution |
| T02 | Valid `keyword` and `visitDate`, `find` event | Enters `choose`, returns matching options |
| T03 | Invalid date | Stays in `search`, shows field error |
| T04 | No results | Empty list, user has a path back |
| T05 | Submit service ID not in results | Stays in `choose`, does not reach quote |
| T06 | Valid service ID | Enters `review`, price computed by catalog |
| T07 | Blank or invalid email | Stays in `review`, commit not called |
| T08 | Valid booking, available slot, matching price | One booking created, enters `completed` |
| T09 | Sold out before confirm | Returns `unavailable`, reloads options |
| T10 | Price changed before confirm | Returns `priceChanged`, shows updated quote |
| T11 | `back` event | Returns to expected state, no booking created |
| T12 | `cancel` event on all three screens | Ends in `cancelled`, no booking created |
| T13 | Two confirm requests with same idempotency key | Single booking, consistent retry response |
| T14 | Two concurrent requests racing for last slot | Capacity not exceeded, one request may be rejected |
| T15 | Client tampers with `requestId` or `price` | Server-only fields not bound, real price unaffected |
| T16 | POST missing CSRF token | Security filter blocks request |
| T17 | Logout/session expired before confirm | Transaction denied under expired credentials |
| T18 | Two flows open in two tabs | Drafts and quotes stay isolated |
| T19 | Service throws unexpected error | No false success returned, transaction rolls back |
| T20 | View receipt after flow ends | Reads from DB via authorized endpoint |

### 14.1. Unit Testing the Sold-Out Outcome

A JUnit Jupiter/Mockito example where `actions` and `reservationService` are configured in the test:

~~~java
@Test
void commitReturnsUnavailableWhenCapacityIsGone() {
    BookingDraft draft = new BookingDraft();
    draft.setServiceId(21L);
    draft.setVisitDate(LocalDate.of(2027, 1, 15));
    draft.setFullName("An");
    draft.setEmail("an@example.test");

    when(reservationService.confirm(any(ReservationCommand.class)))
        .thenThrow(new NoAvailabilityException());

    String event = actions.commit(
        draft,
        new PriceQuote(21L, draft.getVisitDate(),
                       new BigDecimal("300000"), "VND"));

    assertEquals("unavailable", event);
    assertNull(draft.getConfirmationCode());
    assertNull(draft.getServiceId());
}
~~~

This is a test method excerpt; add the corresponding imports, mocks, and fixture setup. With `Clock.fixed(...)`, `validateSearch` tests do not depend on the wall-clock date. `validateSelection` tests should mock the catalog returning two options, then test both a valid ID and a forged ID. These tests verify action logic, **not database concurrency**.

### 14.2. Flow Tests

In flow tests, provide mock `bookingActions` and `bookingCatalog` beans, then fire events sequentially:

~~~text
startFlow() -> search
find      -> loadResults -> choose
next      -> loadQuote   -> review
back      -> choose
next      -> review
confirm   -> commitBooking -> completed
~~~

Also test `cancel`, `unavailable`, and `priceChanged` branches; verify that an event invalid for the current state cannot jump straight to `completed`. Use the flow testing support classes matching your Web Flow version. When actions are mocked, do not cite flow test results as proof that the service is concurrency-safe.

### 14.3. HTTP and Database Integration

Send requests via `MockMvc` or live HTTP tests to verify `FlowHandlerMapping`, `FlowHandlerAdapter`, view resolvers, `_eventId_*`, CSRF, and cookies. For the database, run two concurrent transactions racing for the last slot and verify the resulting reservation count and slot counter. If production uses PostgreSQL, run integration tests on PostgreSQL or an engine with equivalent locking/transaction semantics.

## 15. End-to-End Manual Walkthrough

1. Prepare at least two services with available slots on a future date and one sold-out service. Start with an empty bookings table.
2. Boot the application, verify `FlowRegistry` loads the flow XML, and confirm `/booking` routes properly.
3. Open `/booking`, test submitting a missing date, then enter a valid keyword/date and click **Search**.
4. In `choose`, select service A, click **Continue**, and confirm the expected quote renders.
5. Go back, select service B, and proceed to `review`; verify both draft and quote updated.
6. Enter an invalid email, verify you stay on `review` and no booking is created.
7. Enter valid details and click **Confirm**; verify `completed`, the booking code, and exactly one database row.
8. Replay the same business request and confirm no second booking is created.
9. Make the service sell out in another transaction before confirm; verify the flow returns to selection.
10. Change the price before confirm; verify the user sees the new price and must confirm again.
11. Test `cancel`, Back navigation, multiple tabs, session timeout, logout, tampered `serviceId`/`requestId`, and missing CSRF tokens.

When inspecting logs, record only correlation ID, flow ID, state, event, business outcome, and duration as needed; never log secrets or full personal details.

## 16. Common Issues and Diagnostics

| Symptom | What to Check |
| --- | --- |
| GET `/booking` returns 404 | Flow ID, XML path, `FlowHandlerMapping`, handler order |
| POST `find` stays on the form | Binding/validation errors, unresolved event, action returning `false` |
| Template not found | `MvcViewFactoryCreator`, `ThymeleafViewResolver`, logical view ID |
| Date field fails parsing | `@DateTimeFormat`, `ConversionService`, submitted HTTP string |
| Selected service A but shows quote B | Stale `serviceId`/`quote`, shared mutable state, multi-tab test |
| Screen shows new price but DB saves old price | Service not verifying price inside transaction |
| Overbooked capacity | Missing database locking/version/constraint |
| Two bookings from one click | Missing idempotency key, `UNIQUE` constraint, or retry logic |
| Form cleared on back navigation | Flow scope, snapshot policy, or buggy draft-clearing code |
| Old execution URL fails | Flow ended, timed out, or snapshot evicted |
| CSRF blocks form | Token not rendered or missing in POST |
| Service exception treated as success | Overly broad catch block or wrong outcome mapping |

Routing errors usually live in MVC config; state transition issues in flow XML; data type errors in binders/converters; authorization, pricing, or duplicate bookings in the service/database. Add logging/tracing at the appropriate layer without cluttering business logic.

## 17. Extended Exercises

### Exercise A — Add Time-Slot Selection

Add a `chooseTime` state after `choose`, a `timeSlotId` field, and its own binder whitelist. Replace per-date service slots with date + time slots. Test Back navigation and the case where the time slot is taken before commit.

### Exercise B — Extract Contact Details into a Subflow

Create a `subflow-state` invoking `contact-details`, passing required input and receiving output upon completion. Test both `completed` and `cancelled` outcomes, verifying `conversationScope`, access control, and that no leftover data leaks across flows.

### Exercise C — Filter Results with Ajax

Let users filter by price, sort, and paginate inside `choose`. Explore `on-render` and `<render fragments="..."/>`, using a Thymeleaf ViewResolver that supports Ajax/fragments. Preserve the selected `serviceId` across page changes.

### Exercise D — Add Payment

After `review`, add a payment step with pending, paid, failed, and expired states. Never treat a payment gateway return URL as proof of payment; verify callbacks and idempotency server-side, and release holds when reservations expire.

### Exercise E — Operations and Observability

Propose metrics: flows started, flows reaching `choose`/`review`, confirmation rate, `unavailable`/`priceChanged` rates, catalog query latency, commit latency, and expired executions. Prefer aggregated metrics and avoid placing PII in metric labels.

## 18. Practice Completion Checklist

- [ ] Documentation includes a state/event/transition diagram covering back and cancel paths.
- [ ] `search` binds keyword and date with proper types and server-side validation.
- [ ] `loadResults` queries the catalog and handles empty results.
- [ ] `choose` binds only `serviceId` and validates allowed IDs.
- [ ] `loadQuote` retrieves a server-side quote before review.
- [ ] `review` displays date, service, price, contact details, and per-field errors.
- [ ] `commitBooking` defines `success`/`unavailable`/`priceChanged` outcomes.
- [ ] `ReservationService` enforces permissions, pricing, capacity, status, and transactions.
- [ ] Unique constraint + idempotency protect against duplicate requests.
- [ ] Per-flow scopes never leak across executions; session timeouts are handled.
- [ ] Security/CSRF/output encoding are verified at HTTP and view layers.
- [ ] Unit tests cover actions, flow tests cover states, and integration tests hit a real database.
- [ ] Cancellation or errors create zero bookings; successful commit creates exactly one.
- [ ] A database-backed receipt endpoint exists with authorization checks.

## 19. Self-Check Questions

**1. Why must availability be re-checked at commit time?** Because search results and quotes are point-in-time snapshots that can become stale before the user finishes the form.

**2. Why bind only `serviceId` at `choose`?** Because service name, price, and privileged fields must be server-controlled; a binder whitelist prevents clients from modifying them.

**3. Why not hold a single database transaction open across all screens?** Because users may pause, abandon the page, or time out; long transactions hold locks and exhaust resources. Open a short transaction only at the decisive business step.

**4. If the price changes after review, should the system auto-confirm at the new price?** No. It must display the updated price and obtain fresh agreement per policy.

**5. Does a flow execution key authorize access to a booking?** No. The key identifies an execution/snapshot; the service must verify identity and object-level permissions.

**6. Does Web Flow alone prevent two concurrent confirm requests?** Not enough to protect database invariants; you need an idempotency key, unique constraint, locking/versioning, and proper transactions.

**7. Why aren't flow tests alone sufficient?** Flow tests verify navigation; service/database tests verify no duplicate bookings, no overbooking, accurate pricing, and authorization even under concurrent requests.

## 20. References

1. [Spring Web Flow 3.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — state/event/transition, flow variables, scopes, binding, validation, action-state, engine and MVC configuration.
2. [Spring Web Flow API](https://docs.spring.io/spring-webflow/docs/3.0.2/api/) — `FlowDefinitionRegistry`, `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, testing support.
3. [Thymeleaf + Spring — Web Flow Integration](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html#spring-webflow-integration) — view factory, Thymeleaf resolver, and fragment rendering.
4. [Spring Framework — Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) and [Validation](https://docs.spring.io/spring-framework/reference/core/validation/validator.html).
5. [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — protecting POST forms.
6. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object-level authorization and deny-by-default.

**Key takeaway:** Spring Web Flow helps express the **search → select service → review → confirm** journey via states, events, and transitions while keeping drafts properly scoped. **Booking correctness** is still guaranteed by the service and database: re-verifying price, permissions, availability, transactions, and idempotency at confirmation time. A complete exercise must demonstrate both the happy path and recovery paths when data changes mid-flow.
