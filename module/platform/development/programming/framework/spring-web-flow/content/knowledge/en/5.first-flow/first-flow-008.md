# Declaring Data Needed in a Minimal Example

## 1. What data does a minimal flow need?

A flow is more than states and transitions. Even the first example needs data to know which entity the user is working with, store entered values, call a service to produce results, and return information when the flow finishes.

In Spring Web Flow, a journey's data typically comes from four places:

1. **Flow input:** data passed in when launching the flow, such as a hotel ID.
2. **Flow variable:** an object the flow retains across multiple states, such as a booking draft.
3. **Action result:** a value returned by a service or expression and stored in a scope for later use.
4. **View model:** an object a view-state uses for form binding and rendering.

When the flow terminates, an **output attribute** can return results to the caller. These concepts are related, yet each has its own creation point and lifecycle.

Booking example:

- The browser launches the flow with `hotelId`.
- The flow creates a `booking` draft.
- The user enters guest name and email into the draft.
- The flow returns `bookingId` after confirmation.

```mermaid
flowchart TD
    A["Flow input: hotelId"] --> B["on-start"]
    B --> C["Service creates BookingDraft"]
    C --> D["flowScope.booking"]
    D --> E["view-state: enter details"]
    E --> F["Model binding updates booking"]
    F --> G["view-state: review"]
    G --> H["end-state"]
    H --> I["Output: bookingId"]
```

This lesson belongs to the **First Flow** chapter of the `SPRING_WEB_FLOW` module. The module covers modeling multi-step journeys with states, events, transitions, and subflows, along with form binding, validation, scopes, sessions, Spring MVC integration, testing, and error recovery. This lesson focuses on the minimal amount of data required for a flow to run end to end.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish flow input, flow variable, action result, view model, and output.
2. Declare inputs with `<input>` and understand type conversion and `required` checks.
3. Declare an object instantiated at flow startup with `<var>`.
4. Store service results into `flowScope` using `<evaluate result="...">`.
5. Choose the right scope for a piece of data's lifecycle.
6. Use an object as the model for a `view-state`.
7. Return data with `<output>` inside an `end-state`.
8. Verify serialization readiness and avoid placing unsuitable objects into flow scope.

## 2. Flow input: data passed in at startup

A flow input is external data passed into a flow when a new execution starts. It forms the flow's input contract, much like parameters to a function call.

For example, a booking flow needs to know which hotel is being booked:

```xml
<input name="hotelId" />
```

The input value is stored in flow scope under the name `hotelId`. Subsequent states and actions can read this variable.

### 2.1. Declaring data types

If the hotel ID is a long integer, declare its type:

```xml
<input name="hotelId" type="long" />
```

Web Flow attempts to convert the incoming value to the declared type. When `type` is omitted, the input value may be kept in whatever type the caller supplied.

Examples:

```xml
<input name="hotelId" type="long" required="true" />
<input name="pageSize" type="int" />
<input name="includeBreakfast" type="boolean" />
<input name="campaign" />
```

Type names must be supported by the conversion service. For custom domain types, the application must register an appropriate converter.

### 2.2. Marking required inputs

The `required="true"` attribute requires the input to be non-null and non-empty:

```xml
<input name="hotelId" type="long" required="true" />
```

If `hotelId` is missing, the flow does not satisfy its input contract. If the value is a string that cannot convert to `long`, conversion can also fail.

`required` only checks value presence and type conversion preconditions. It does not prove the hotel exists, has rooms available, or that the user is authorized to book. Those checks belong to the service and domain logic.

### 2.3. Optional inputs

An input without `required="true"` may be absent:

```xml
<input name="campaign" />
```

The flow must handle the case where `campaign` is null or unset. Never write expressions assuming every client sends optional parameters.

### 2.4. Mapping an input into an object property

The `value` attribute specifies an expression that receives the input value:

```xml
<input name="hotelId"
       type="long"
       value="flowScope.requestContext.hotelId"
       required="true" />
```

This example assumes `flowScope.requestContext` has already been created and its `hotelId` property is writable. When only a simple variable is needed, use the direct input name:

```xml
<input name="hotelId" type="long" required="true" />
```

Do not confuse `value` with a query parameter name. It is the destination expression in the flow context.

## 3. Flow variable: an object owned by the journey

A flow variable is an object instantiated by Web Flow when the flow begins. Use it for structured data that multiple states read or update, such as `SearchCriteria`, `RegistrationDraft`, or `BookingDraft`.

Declare it with `<var>`:

```xml
<var name="searchCriteria"
     class="com.example.search.SearchCriteria" />
```

`name` is the variable name inside the flow. `class` is the fully qualified name of the Java class to instantiate.

### 3.1. Class for a flow variable

Example search criteria class:

```java
import java.io.Serializable;

public class SearchCriteria implements Serializable {

    private static final long serialVersionUID = 1L;

    private String destination;
    private Integer guestCount;

    public String getDestination() {
        return destination;
    }

    public void setDestination(String destination) {
        this.destination = destination;
    }

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }
}
```

With the default implementation, objects stored in flow scope must support serialization because flow state is saved between requests. Therefore, a flow variable class should implement `Serializable` and any referenced objects must also satisfy the corresponding storage requirements.

### 3.2. When to use var?

Use `<var>` when the flow owns an object that can be instantiated directly:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="searchCriteria"
         class="com.example.search.SearchCriteria" />

    <view-state id="enterSearch">
        <transition on="search" to="showResults" />
    </view-state>
</flow>
```

The `searchCriteria` object is created when the flow starts and can be used across states.

You do not need `<var>` for every temporary variable. Computed values that only need to live in flow scope can be produced as action results.

### 3.3. Do not declare var for a variable also created by an action result

The two approaches below are distinct initialization mechanisms.

**Approach A — Web Flow instantiates the object by class:**

```xml
<var name="booking"
     class="com.example.booking.BookingDraft" />
```

**Approach B — A service creates and returns the object:**

```xml
<evaluate expression="bookingService.createDraft(hotelId)"
          result="flowScope.booking" />
```

If a service constructs the object with initial business data, use Approach B. Do not simultaneously declare `<var name="booking">` only to overwrite it with another object without a clear reason.

## 4. Action result: saving values returned by a service

The `<evaluate>` element evaluates an expression. Expressions can invoke methods on Spring beans or methods on flow variables.

Example creating a draft:

```xml
<evaluate expression="bookingService.createDraft(hotelId, currentUser.name)"
          result="flowScope.booking" />
```

When the expression returns an object, the `result` attribute specifies where to store that object. Here, Web Flow assigns the object to `flowScope.booking`.

### 4.1. Creating data when the flow starts

Place an action inside `on-start` if data must be prepared once when the flow begins:

```xml
<on-start>
    <evaluate expression="bookingService.createDraft(hotelId, currentUser.name)"
              result="flowScope.booking" />
</on-start>
```

`hotelId` is a flow input. `currentUser.name` reads the authenticated principal name from the security context. The service creates the draft and returns the object for later steps in the flow.

`on-start` suits journey-wide initialization. If a query meant for a single screen is placed in `on-render`, that query may rerun whenever the view re-renders.

### 4.2. Storing results for a single view-state

If data is only needed on one screen, store the result in view scope:

```xml
<view-state id="chooseRoom" view="booking/rooms">
    <on-render>
        <evaluate expression="roomService.findAvailableRooms(hotelId)"
                  result="viewScope.availableRooms" />
    </on-render>
    <transition on="next" to="review" />
</view-state>
```

`availableRooms` is available inside the `chooseRoom` view-state. Upon leaving the state, that state's view scope ends.

Do not store data in `viewScope` if subsequent states still need to read it. When data spans multiple steps, use `flowScope` or recompute it in the next state.

### 4.3. Actions that do not need to save a result

If a method simply performs an action and returns no object needed later, omit `result`:

```xml
<evaluate expression="auditService.recordFlowStarted(hotelId)" />
```

Do not assign `result` for a `void` method. If the flow must branch based on an outcome, the service should return a meaningful type such as a DTO, enum, or Boolean according to a clear contract.

## 5. Initializing data with set

`<set>` assigns an expression to a writable target. It is a straightforward way to initialize a default value or update a property.

Example creating a new variable in flow scope:

```xml
<on-start>
    <set name="flowScope.source"
         value="'hotel-detail-page'" />
</on-start>
```

The scope name is explicitly written in `name` because this creates a new variable. String literals in SpEL are wrapped in single quotes inside XML.

### 5.1. Assigning literals

```xml
<set name="flowScope.status" value="'DRAFT'" />
<set name="flowScope.retryCount" value="0" />
<set name="flowScope.requiresReview" value="true" />
```

Strings require single quotes inside the expression. Numbers and Booleans use their respective literals.

### 5.2. Updating an existing variable

When updating a property on an existing object, reference the variable directly:

```xml
<set name="booking.status" value="'READY_FOR_REVIEW'" />
```

`booking` already exists in flow scope. `booking.status` updates the property on that object without reassigning the entire object.

### 5.3. Scope rules for reading and writing

When creating a new variable, specify the target scope explicitly, such as `flowScope.booking` or `viewScope.availableRooms`.

When accessing an existing variable, you can refer to it directly, such as `booking` or `booking.status`. Web Flow resolves variables using its scope search algorithm. Still, in complex expressions or when names could collide across scopes, qualifying the scope keeps code readable and avoids ambiguity.

## 6. Choosing scopes by data lifecycle

Web Flow provides five primary scopes. Choose the scope based on how long the data needs to live.

| Scope | Lifetime | Example usage |
| --- | --- | --- |
| `requestScope` | Duration of the current flow request | Temporary values needed only for one request |
| `flashScope` | Retained until the next view render, then cleared | Short-lived success or error notices |
| `viewScope` | From entering to exiting a single view-state | Option lists used only on one screen |
| `flowScope` | From flow start to flow termination | Booking draft, search criteria |
| `conversationScope` | From top-level flow start to end; shared with subflows | Shared context between parent flow and subflows |

### 6.1. Flow scope

Flow scope is created when the flow starts and destroyed when the flow ends. It is the right place for objects that must survive across multiple states.

```xml
<evaluate expression="bookingService.createDraft(hotelId, currentUser.name)"
          result="flowScope.booking" />
```

In this example, `booking` remains alive as the user moves from `enterDetails` to `review`.

Under the default implementation, objects in flow scope must be serializable.

### 6.2. View scope

View scope is created upon entering a `view-state` and destroyed upon leaving it. Only reference view scope inside that view-state.

```xml
<on-render>
    <evaluate expression="roomService.findAvailableRooms(hotelId)"
              result="viewScope.availableRooms" />
</on-render>
```

A room list shown solely on the room selection screen fits view scope. Once the user leaves that screen, do not rely on `availableRooms` in another state.

### 6.3. Request scope

Request scope holds short-lived data for a single request execution. Example:

```xml
<set name="requestScope.requestLabel"
     value="'booking-submit'" />
```

Do not use request scope to hold a draft across multiple submissions. Once the next request arrives, prior request data is no longer retained.

### 6.4. Flash scope

Flash scope begins with the flow, clears after each view render, and ends with the flow. Use it for short-lived messages:

```xml
<set name="flashScope.notice"
     value="'Draft has been saved'" />
```

Do not use flash scope for business data needed across multiple steps.

### 6.5. Conversation scope

Conversation scope starts with the top-level flow and ends when the top-level flow ends. It is shared across the parent flow and any subflows.

```xml
<set name="conversationScope.customerContext"
     value="customerService.loadContext(currentUser.name)" />
```

Use this scope only when multiple related flows genuinely need shared data. For objects used by a single flow, `flowScope` has a tighter, easier-to-control boundary.

Conversation-scoped objects are stored in the HTTP session by default and should be serializable to support session replication.

## 7. Distinguishing flow input from requestParameters

Flow input is passed when launching a new execution. Once received, the input is stored in flow scope under the attribute name.

Example:

```xml
<input name="hotelId" type="long" required="true" />
```

Subsequent requests do not need to resend `hotelId` for the flow to keep reading it.

`requestParameters` represents the HTTP parameters of the current request. Example:

```xml
<transition on="sort">
    <set name="booking.sortBy"
         value="requestParameters.sortBy" />
</transition>
```

`sortBy` is present only if the current request submits that parameter. If you need the value across steps, copy it into a scope with an appropriate lifetime.

| Question | Flow input | `requestParameters` |
| --- | --- | --- |
| When is it received? | When launching a new execution | On each request processed by the flow |
| What is it for? | Passing initial context into the flow | Reading parameters of the current request |
| Does it persist across states? | Yes, stored in flow scope | Do not assume future requests still send it |
| Example | `hotelId` | `sortBy`, `page` |

Do not treat every query parameter or form field as a flow input. Flow inputs belong to the launch contract; `requestParameters` belong to the current request.

## 8. Using an object as a view-state model

A `view-state` can declare the model that its view binds to:

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="email" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

`booking` is the object created in `on-start` and kept in flow scope. The binder allows only the properties the form needs to update.

### 8.1. The model needs bindable properties

Example DTO:

```java
import java.io.Serializable;

public class BookingDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long id;
    private Long hotelId;
    private String guestName;
    private String email;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getHotelId() {
        return hotelId;
    }

    public void setHotelId(Long hotelId) {
        this.hotelId = hotelId;
    }

    public String getGuestName() {
        return guestName;
    }

    public void setGuestName(String guestName) {
        this.guestName = guestName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

The model provides getters/setters for the bound properties. Exclude server-managed fields such as `hotelId`, `status`, or `id` from the binder if users are not allowed to modify them.

### 8.2. Form binding mutates the existing object

When the user submits the form, Web Flow binds values into the view-state's model. Here, `guestName` and `email` are updated directly on the `booking` object.

You do not need to create a new object per field, nor do you need `<set>` to manually copy each request parameter when the binder handles binding.

### 8.3. Binding does not replace validation

`required="true"` on a binding requires a non-empty value. A validator can check email formatting and other data constraints.

The service must still verify business rules when confirming the booking—for example, that the hotel exists, still has capacity, and the user has permission to act.

## 9. Returning data when a flow ends

A flow can return output attributes via `end-state`. Outputs form part of the contract between the flow and its caller.

Example:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
</end-state>
```

When the flow ends at `bookingConfirmed`, the expression `booking.id` supplies the value for the output named `bookingId`.

If the `value` attribute is omitted, Web Flow looks up a variable with the same name as the output in flow scope:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" />
</end-state>
```

In this case, the flow must already hold a `bookingId` variable in flow scope.

### 9.1. Outputs depend on the outcome

Each end-state can represent a different result. For example, `bookingConfirmed` returns `bookingId`, whereas `bookingCancelled` needs no ID.

Do not place outputs in intermediate active states. Outputs are declared in end-states to represent what is returned when the flow finishes with that outcome.

### 9.2. Output is not database persistence

Returning `bookingId` does not save the record on its own. The service must perform the required persistence before the flow ends. Outputs only pass result data back to the caller.

## 10. Complete example: minimal booking flow

The example below combines flow input, action results, model binding, and outputs. The `bookingService` bean and `BookingDraft` class are supplied by the application.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Context passed in when launching the flow. -->
    <input name="hotelId" type="long" required="true" />

    <!-- Initialize data for the entire journey. -->
    <on-start>
        <evaluate
            expression="bookingService.createDraft(hotelId, currentUser.name)"
            result="flowScope.booking" />
        <set name="flowScope.source"
             value="'hotel-detail-page'" />
    </on-start>

    <!-- This model stays in flow scope across steps. -->
    <view-state id="enterDetails"
                view="booking/details"
                model="booking">
        <binder>
            <binding property="guestName" required="true" />
            <binding property="email" required="true" />
        </binder>
        <transition on="next" to="review" />
        <transition on="cancel"
                    to="bookingCancelled"
                    bind="false" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back"
                    to="enterDetails"
                    validate="false" />
        <transition on="confirm" to="confirmBooking" />
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingService.confirm(booking)"
                  result="flowScope.booking" />
        <transition on="success" to="bookingConfirmed" />
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id" />
    </end-state>

    <end-state id="bookingCancelled" />
</flow>
```

### 10.1. Reading each piece of data

| Element | Data | Role |
| --- | --- | --- |
| `<input name="hotelId">` | `hotelId` | Receives the hotel ID at launch |
| `<evaluate ... result="flowScope.booking">` | `booking` | Stores the draft created by the service |
| `<set name="flowScope.source">` | `source` | Stores the launch origin |
| `model="booking"` | `booking` | Uses the draft as the form model |
| `<binding property="guestName">` | `guestName` | Allows the form to update guest name |
| `<binding property="email">` | `email` | Allows the form to update email |
| `<action-state id="confirmBooking">` | `booking` | Calls service to confirm draft before finishing |
| `<output name="bookingId">` | `bookingId` | Returns the ID upon confirmation |

### 10.2. Input view

The `booking/details` view renders the two fields matching the binder:

```html
<form method="post" action="${flowExecutionUrl}">
    <label for="guestName">Guest Name</label>
    <input id="guestName" name="guestName" type="text" />

    <label for="email">Email</label>
    <input id="email" name="email" type="email" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

`${flowExecutionUrl}` is a Web Flow template variable pointing to the current flow execution URL. The view engine must render this expression via the application's integration mechanism. Field names must match the properties declared in the binder.

### 10.3. Service creating the draft

Illustrative service contract:

```java
public interface BookingService {
    BookingDraft createDraft(long hotelId, String username);
    BookingDraft confirm(BookingDraft draft);
}
```

When creating the draft, the service should verify the hotel exists and the user has permission to book. It returns a `BookingDraft` with an appropriate initial state. The `confirm` method re-validates data and business rules, saves the booking within a short transaction, and returns the confirmed booking with its assigned ID.

Never take the username from a request parameter or hidden field. The example uses `currentUser.name`, the authenticated principal from the security context.

### 10.4. What happens as the user moves through the states?

1. The flow receives `hotelId` at launch.
2. `on-start` calls the service and stores the draft in `flowScope.booking`.
3. View-state `enterDetails` binds guest name and email into the draft.
4. Event `next` transitions to `review`.
5. Event `back` returns to the form to edit data.
6. Event `confirm` moves to action-state `confirmBooking`.
7. The action-state calls the service to verify and confirm the booking, storing the updated result in flow scope.
8. End-state `bookingConfirmed` returns `bookingId` to the caller.

The flow keeps the draft throughout the journey. The service should persist the official booking only when the business confirmation occurs; a wizard should never keep a database transaction open across the user's input time.

## 11. Objects not to store in flow scope

Flow scope can span multiple HTTP requests and be serialized into execution snapshots. Therefore, store data suited for serialization and the flow's lifecycle.

Good to store:

- Small, well-structured DTOs or draft objects.
- IDs of entities that can be reloaded.
- User selections needed across multiple states.
- Computed values reusable across the journey.

Avoid storing directly:

- `HttpServletRequest` or `HttpServletResponse`.
- JDBC connections or transaction manager resources.
- `EntityManager` or open persistence contexts.
- File streams, sockets, or threads.
- Multipart upload objects meant for processing in the current request.
- Large object graphs filled with unnecessary associations.

With the default implementation, objects in flow scope and view scope must be serializable. Conversation scope should also use serializable objects to support session replication. When unsure whether an object can be safely stored, store only its ID and reload it via a service in the state that needs it.

## 12. Common mistakes when declaring data

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Flow does not receive `hotelId` | Caller omitted input or names mismatch | Check the input contract and input mapping |
| Input type conversion fails | Value cannot convert to declared type | Check `type` and converters |
| Null input causes failure later | Missing `required` or unhandled optional input | Declare `required` or handle nulls |
| `booking` does not exist | Action result missing or assigned to wrong scope | Check `on-start` and `flowScope.booking` |
| Object instantiated twice | Using both `<var>` and action result for the same name | Pick a single initialization mechanism |
| View fails to bind fields | Wrong `model` or binder property name | Compare model name and getters/setters |
| Data disappears on next state | Stored in too-short view/request scope | Use flow scope |
| Notice vanishes too early or lingers | Wrong scope chosen for messages | Use flash scope for short-lived notices |
| Flow fails when saving snapshot | Non-serializable object or unserializable resource | Use proper DTOs/IDs |
| Output is empty | End-state points to wrong expression or missing variable | Check output value expression and flow scope |
| Client alters sensitive fields | Binder exposes too many properties | Whitelist only user-editable fields |
| Service cannot find entity | Trusting input without business checks | Verify existence and permissions in service |

## 13. Testing the data contract

When testing a minimal example, verify data at each milestone of the flow.

### 13.1. Testing inputs

- Launch with a valid `hotelId`.
- Launch with a missing `hotelId`.
- Pass a `hotelId` that cannot convert to `long`.
- Pass a non-existent ID to verify the service handles the business error.

### 13.2. Testing initialization

- Verify `on-start` invokes the draft creation service.
- Verify `flowScope.booking` exists.
- Verify `source` is assigned properly.
- Verify flow variables have the expected types and initial values.

### 13.3. Testing binding

- Submit valid `guestName` and `email`.
- Verify both properties on `booking` are updated.
- Submit a property absent from the binder and verify the model is not unexpectedly modified.
- Go back from `review` and verify draft data is preserved.

### 13.4. Testing outputs

- Verify the flow ends at the expected end-state.
- Verify output `bookingId` comes from `booking.id`.
- Verify the cancel outcome does not return a booking confirmation result.
- Verify the service performed the required business operation before the flow returned its output.

## 14. Process for choosing where to declare data

Before adding a field or object to a flow, answer these questions:

1. Is the data passed from the caller at launch? Use `<input>`.
2. Does the flow instantiate a class directly? Use `<var>`.
3. Does a service construct and return the object? Use `<evaluate result="flowScope...">`.
4. Do you only need a default value? Use `<set>` with an explicit scope.
5. Does only one view-state need the data? Consider `viewScope`.
6. Do multiple states share the same draft? Use `flowScope`.
7. Must a parent flow and subflow share context? Consider `conversationScope`.
8. Does the caller need a return value when the flow ends? Use `<output>` in `end-state`.

Do not create variables just because you can. Every variable should have a clear name, appropriate type, and defined lifetime.

## 15. Checklist and self-study questions

### Checklist

- [ ] Distinguished flow inputs from request parameters.
- [ ] Inputs have appropriate names and types.
- [ ] Mandatory inputs declare `required`.
- [ ] Chose clearly between `<var>` and action result for object creation.
- [ ] Service results are stored in the proper scope.
- [ ] View-state models point to existing objects.
- [ ] Binders permit only user-editable fields.
- [ ] Scopes match data lifetimes.
- [ ] Objects retained across requests satisfy serialization requirements.
- [ ] Outputs are declared in the appropriate end-states.
- [ ] Services validate data and permissions before persisting business changes.

### Self-study questions

1. Where is a flow input stored after launch?
2. What does `type="long"` on `<input>` do?
3. Does `required="true"` prove an ID exists in the database?
4. How does `<var>` differ from `result="flowScope.booking"`?
5. When should an object be created by a service instead of `<var>`?
6. Why must `result` specify a scope when creating a new variable?
7. When updating a property on an existing variable, is a scope prefix required?
8. Why is `flowScope` well suited for multi-step drafts?
9. When should `viewScope` be used instead of `flowScope`?
10. What kind of data fits flash scope?
11. Between which flows is `conversationScope` shared?
12. Why must objects in flow scope be serializable?
13. What role does the binder play for a view-state's model?
14. How does an output in an end-state differ from a flow-scope variable?
15. Why does outputting `bookingId` not automatically save the booking to the database?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Essential Language Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_essential_language_elements)
- [Spring Web Flow 3.0.2 Reference Guide — Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_actions)
- [Spring Web Flow 3.0.2 Reference Guide — Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_input_output_mapping)
- [Spring Web Flow 3.0.2 Reference Guide — Variables](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_variables)
- [Spring Web Flow 3.0.2 Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_variable_scopes)
- [Spring Web Flow 3.0.2 Reference Guide — Special EL Variables](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_special_el_variables)
- [Spring Web Flow 3.0.2 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_binding_to_a_model)
- [Spring Web Flow 3.0.2 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_testing_flows)

Examples use the XML Flow Definition Language and Spring EL according to Spring Web Flow 3.0.2. When applying them to a project, verify your converters, validators, model binding, and execution repository configuration.
