# Mapping outputs from expressions or scoped data

## 1. Output mapping lets a flow return the exact data needed

In **Spring Web Flow**, a flow does more than manage states and transitions. It also invokes services, builds intermediate data, stores data in scopes, and returns results to the caller upon completion. When a flow is invoked as a business unit, the caller generally needs to know **which outcome occurred** and **what data was produced**.

For example, in a hotel booking workflow:

- **Confirmation succeeds:** the flow returns the booking ID and confirmation number.
- **User cancels:** the flow returns a cancel outcome and needs no booking ID.
- **Add guest:** a subflow returns the newly created guest object so the parent flow can add it to the list.

Spring Web Flow has three related mapping mechanisms that serve distinct roles:

1. **`result` on `evaluate`:** stores an expression's return value into a scoped variable or property.
2. **`output` inside `end-state`:** exposes an output attribute as part of the flow's final outcome; its value can come from a same-named variable in `flowScope` or from a specified expression.
3. **`currentEvent.attributes` in the parent flow:** reads outputs returned by a subflow inside the transition handling the subflow's outcome.

These three mechanisms often appear in sequence: a service returns a result, an action saves it into a scope, an `end-state` exports part of that data, and the parent or caller receives the data per the output contract.

```mermaid
flowchart TD
    A["Service / EL expression returns a value"] --> B["evaluate result=..."]
    B --> C["Store in flowScope or appropriate scope"]
    C --> D["Flow reaches end-state"]
    D --> E["output name=... value=..."]
    E --> F["FlowOutcome: outcome ID + output attributes"]
    F --> G["Caller or parent flow reads result"]
```

## 2. Distinguishing `result`, `output`, and `outcome`

| Element | Where declared | Role | Example |
| --- | --- | --- | --- |
| `expression` | `evaluate` | Computes a value or calls a method | `bookingService.confirm(booking)` |
| `result` | `evaluate` | Destination receiving the expression's return value | `flowScope.confirmation` |
| `name` | `output` | Public attribute name in the output map | `bookingId` |
| `value` | `output` | Expression providing the output value | `flowScope.booking.id` |
| End-state ID | `end-state` | Outcome name when the flow finishes | `bookingConfirmed` |
| `currentEvent.attributes` | Parent transition | Reads subflow outputs for the received outcome | `currentEvent.attributes.guest` |

Example:

```xml
<action-state id="confirmBooking">
    <evaluate expression="bookingService.confirm(flowScope.booking)"
              result="flowScope.confirmation"/>
    <transition on="success" to="bookingConfirmed"/>
</action-state>

<end-state id="bookingConfirmed">
    <output name="bookingId" value="flowScope.confirmation.bookingId"/>
</end-state>
```

In this snippet, `bookingService.confirm(...)` is the executed expression; its return value is saved into `flowScope.confirmation`; when the flow enters `bookingConfirmed`, the `bookingId` output reads the `bookingId` property of `confirmation`. `bookingConfirmed` is the outcome ID, whereas `bookingId` is an output attribute inside that outcome.

**Outcome and output do not replace one another.** Outcome answers "which branch did the flow finish on"; output answers "what extra data did that branch return".

## 3. Mapping `evaluate` results into a scope

### 3.1. `expression` is the source, `result` is the target

The `evaluate` element evaluates an EL expression when the action runs. The expression can invoke a Spring bean, call a method on an object in the flow, or read a value. If the flow needs to retain the return value, use the `result` attribute.

```xml
<evaluate expression="catalogService.findProducts(flowScope.criteria)"
          result="flowScope.products"/>
```

In the example above, `catalogService.findProducts(...)` is the data source; `flowScope.products` is the target receiving the result; `products` can then be used in later states of the same flow execution.

If you only invoke a method for its side effect and do not need to save the return value, you can omit `result`:

```xml
<evaluate expression="auditService.recordSearch(flowScope.criteria)"/>
```

In this case, the return value is not assigned to any flow variable. Use this form only when the method is called for its side effect and no result is needed in subsequent steps.

### 3.2. New variables must specify their scope

When creating a new variable in the flow data model, specify the scope explicitly in the `result` attribute:

```xml
<evaluate expression="bookingService.createBooking(flowScope.hotelId)"
          result="flowScope.booking"/>

<evaluate expression="pricingService.calculate(flowScope.booking)"
          result="flowScope.priceQuote"/>
```

The `booking` and `priceQuote` variables are created in flow scope. Explicitly writing the scope tells readers how long the data lives and prevents accidentally creating variables in the wrong scope.

Commonly used scopes:

| Scope | Lifecycle | When appropriate for storing results |
| --- | --- | --- |
| `flowScope` | From flow session start to end | Data needed across requests/states, e.g., booking, dossier, business results |
| `viewScope` | From entering a `view-state` until leaving it | Data serving only the current screen |
| `requestScope` | Within a single flow request | Intermediate values used only during the active request |
| `flashScope` | Kept until the next view render, then cleared | Short-lived notices or data passed to the next view |
| `conversationScope` | From top-level flow start to end; shared with subflows | Data that must be shared between parent flow and subflows |

For results that must be exported in an `end-state`, `flowScope` is usually the clearest choice because the data survives as the flow moves across different states. Do not store single-screen objects in `flowScope` when `viewScope` suffices.

### 3.3. Writing to a property of an existing variable

You do not always create a new variable. If you need to update a property on an existing object, target that property directly:

```xml
<evaluate expression="requestParameters.sortBy"
          result="searchCriteria.sortBy"/>
```

Here `searchCriteria` already exists in flow scope; the result is assigned to its `sortBy` property. Because you are updating an existing variable, the target expression can reference `searchCriteria.sortBy` directly. When creating a new variable, specify the scope explicitly such as `flowScope.newValue`.

Another option is `<set>` for simple assignments:

```xml
<set name="flowScope.searchCriteria.sortBy"
     value="requestParameters.sortBy"/>
```

Choose the assignment expression that matches your intent. `result` is neither an event name nor an output name returned to the caller; it is the target where the expression's value is written.

### 3.4. Converting the type of an `evaluate` result

If the return value needs conversion to another type, you can use `result-type`:

```xml
<evaluate expression="bookingService.findHotels(flowScope.criteria)"
          result="viewScope.hotels"
          result-type="dataModel"/>
```

For example, `dataModel` converts the result into a data model type suitable for rendering a list in a view. This converts the value before writing it to the `result` target.

Do not use `result-type` as an arbitrary cast to hide contract mismatches. If a service returns the wrong type or incomplete data, fix the service contract or conversion service configuration; if conversion cannot succeed, errors should be handled cleanly.

## 4. `output` defaults to reading from `flowScope`

### 4.1. Shorthand when variable name matches output name

Output attributes are declared inside `end-state`:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId"/>
</end-state>
```

When `value` is omitted, Web Flow looks up the value from `flowScope` using the exact output attribute name. With the declaration above, the value of `flowScope.bookingId` is placed into the output map under the key `bookingId`.

Example:

```xml
<evaluate expression="bookingService.confirm(flowScope.booking)"
          result="flowScope.bookingId"/>

<end-state id="bookingConfirmed">
    <output name="bookingId"/>
</end-state>
```

This is short and readable when the internal variable name is identical to the attribute name to return.

### 4.2. Specifying the source with the `value` attribute

In practice, internal variable names often differ from public output names. Use `value` to specify the source expression:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="flowScope.booking.id"/>
    <output name="confirmationNumber"
            value="flowScope.booking.confirmationNumber"/>
</end-state>
```

Here the flow keeps the `booking` object, while the caller receives only the two required attributes:

- `bookingId` read from `flowScope.booking.id`.
- `confirmationNumber` read from `flowScope.booking.confirmationNumber`.

The output name and source path do not have to match. This keeps the flow's internal structure decoupled from the contract consumed by callers.

### 4.3. Use standard expressions without arbitrary delimiters

Expression attributes such as `value` on `output` accept standard EL expressions:

```xml
<output name="bookingId" value="flowScope.booking.id"/>
```

You do not need to wrap this expression in template syntax. Inside flow definitions, standard expressions are evaluated directly. Delimited template expression syntax is only for attributes that combine static text with expressions, not a default wrapper for all EL expressions.

### 4.4. Outputs are returned only from the declared `end-state`

Not everything in `flowScope` is exported automatically. Only outputs declared in the `end-state` being entered belong to that outcome's output map.

Example:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="flowScope.booking.id"/>
</end-state>

<end-state id="bookingCancelled"/>
```

When ending at `bookingConfirmed`, the caller receives `bookingId`. When ending at `bookingCancelled`, the flow declares no corresponding output. Callers should branch on the outcome rather than assuming every branch carries the same data.

## 5. Complete example: hotel booking flow returning outputs to caller

Suppose the `hotelBooking` flow receives `hotelId`, creates a booking, lets the user enter details and confirm. On success, the flow returns the booking ID and confirmation number. On cancellation, it returns the cancel outcome without exporting booking data.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="hotelId" type="long" required="true"/>

    <on-start>
        <evaluate
            expression="bookingService.createBooking(flowScope.hotelId)"
            result="flowScope.booking"/>
    </on-start>

    <view-state id="enterBookingDetails"
                view="booking/details"
                model="booking">
        <transition on="review" to="reviewBooking"/>
        <transition on="cancel" to="bookingCancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="confirmBooking"/>
        <transition on="revise" to="enterBookingDetails"/>
        <transition on="cancel" to="bookingCancelled"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="confirmBooking">
        <evaluate
            expression="bookingService.confirm(flowScope.booking)"
            result="flowScope.confirmation"/>
        <transition on="success" to="bookingConfirmed"/>
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId"
                value="flowScope.confirmation.bookingId"/>
        <output name="confirmationNumber"
                value="flowScope.confirmation.confirmationNumber"/>
    </end-state>

    <end-state id="bookingCancelled"/>
</flow>
```

Components such as `bookingService`, `Booking`, and `Confirmation` are supplied by the application. The flow expresses the data contract:

1. `hotelId` is a flow input and is stored in flow scope under the input name.
2. `createBooking(...)` returns a booking object; `result` stores it in `flowScope.booking`.
3. When the user confirms, `confirm(...)` returns a confirmation result; `result` stores it in `flowScope.confirmation`.
4. The `bookingConfirmed` end-state exports two fields from the `confirmation` object.
5. The `bookingCancelled` end-state returns only the cancel outcome and exposes no booking ID.

In a real application, the service must verify pricing, room availability, and access permissions server-side. Never trust form data to decide whether a booking is confirmed. Transaction commits and notifications must also honor the service's transaction boundaries.

## 6. Mapping outputs from a subflow back to the parent flow

### 6.1. The subflow's `end-state` defines the outputs

Suppose the `createGuest` flow creates a new guest. On success, the child flow ends at `guestCreated` and returns the guest object:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="guest" class="com.example.booking.Guest"/>

    <view-state id="enterGuest" view="guest/details"
                model="guest">
        <transition on="save" to="saveGuest"/>
        <transition on="cancel" to="creationCancelled"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="saveGuest">
        <evaluate expression="guestService.create(flowScope.guest)"
                  result="flowScope.guest"/>
        <transition on="success" to="guestCreated"/>
    </action-state>

    <end-state id="guestCreated">
        <output name="guest" value="flowScope.guest"/>
        <output name="guestId" value="flowScope.guest.id"/>
    </end-state>

    <end-state id="creationCancelled"/>
</flow>
```

When the child flow ends:

- The outcome ID is `guestCreated`.
- The output map contains `guest` and `guestId`.
- If the user cancels, the outcome ID is `creationCancelled` and those outputs are absent.

Outputs can be objects or scalars. If the parent only needs an ID, returning `guestId` reduces coupling to entity structures. If the parent needs to manipulate the newly created record right after the subflow returns, you can return a `GuestSummary` DTO instead of a persistence entity.

### 6.2. The parent flow reads outputs via `currentEvent.attributes`

The parent flow calls the subflow using `subflow-state`:

```xml
<subflow-state id="addGuest" subflow="createGuest">
    <input name="booking"/>

    <transition on="guestCreated" to="reviewBooking">
        <evaluate
            expression="flowScope.booking.guests.add(currentEvent.attributes.guest)"/>
    </transition>

    <transition on="creationCancelled" to="reviewBooking"/>
</subflow-state>
```

When the child flow returns the `guestCreated` outcome, the parent receives an event with ID `guestCreated`. Outputs of that outcome are accessed through `currentEvent.attributes`:

- `currentEvent.id` is the subflow's outcome ID.
- `currentEvent.attributes.guest` is the `guest` output.
- `currentEvent.attributes.guestId` is the `guestId` output.

Outputs are valid only inside the transition handling that outcome. Do not read `currentEvent.attributes.guest` in an arbitrary later state if the parent did not save it into its own scope.

If the parent needs to retain the output across subsequent requests, map it into the parent's scope:

```xml
<transition on="guestCreated" to="reviewBooking">
    <evaluate expression="currentEvent.attributes.guest"
              result="flowScope.newGuest"/>
    <evaluate expression="flowScope.booking.guests.add(flowScope.newGuest)"/>
</transition>
```

Here `newGuest` is saved into the parent's flow scope before being used in later states.

### 6.3. Output mapping vs. sharing `conversationScope`

| Exchange method | Meaning | When appropriate |
| --- | --- | --- |
| Subflow output | Returns explicit data per outcome | Parent flow only needs specific results from the child flow |
| `currentEvent.attributes` | Reads outputs immediately inside parent transition | Processing results right when the subflow ends |
| `conversationScope` | Data shared across top-level flow and subflows | Multiple flows genuinely need shared access throughout the conversation |
| Service/database | Durable business data outside the flow | Results must outlive the flow or be used by other requests |

Output mapping makes the contract between two flows explicit: the child declares what it exports, and the parent receives those fields. Avoid using `conversationScope` solely to skip declaring outputs; that makes the parent implicitly depend on the child flow's internal variables.

## 7. Root flow returning outputs to callers

When a root flow completes, the result can be modeled as a `FlowOutcome`:

```java
public interface FlowOutcome {
    String getName();
    Map<String, Object> getOutputAttributes();
}
```

Two parts of the result:

- `getName()` returns the outcome ID, matching the `end-state` the flow entered.
- `getOutputAttributes()` returns the map of output attributes declared in that `end-state`.

Example caller handling:

```java
String outcomeName = outcome.getName();
Map<String, Object> attributes = outcome.getOutputAttributes();

if ("bookingConfirmed".equals(outcomeName)) {
    Long bookingId = (Long) attributes.get("bookingId");
    String confirmationNumber =
            (String) attributes.get("confirmationNumber");
}
```

This illustrates reading the `FlowOutcome` contract; how you obtain the outcome depends on the integration point invoking the flow (`FlowExecutor`, subflow, or Spring MVC handler). For subflows, the parent typically handles the event and `currentEvent.attributes` directly as shown earlier.

When a root flow is integrated with Spring MVC, the application can use `FlowHandler` or end-state navigation to choose the response. Only declared outputs are returned with the outcome; never assume MVC automatically copies all of `flowScope` into the model or flash scope.

## 8. Choosing the right output source and scope

### 8.1. Prefer `flowScope` for final results

Results produced by an action that must be exported in an `end-state` should typically be stored in `flowScope`:

```xml
<evaluate expression="paymentService.authorize(flowScope.order)"
          result="flowScope.paymentResult"/>

<end-state id="paymentAuthorized">
    <output name="authorizationCode"
            value="flowScope.paymentResult.authorizationCode"/>
</end-state>
```

`flowScope` lives for the flow session, so data remains available as the flow traverses multiple states and requests. Under default repository configurations, objects in flow scope may need to be serializable so execution snapshots can be saved/restored.

### 8.2. Avoid exporting view-only or request-only data directly unless needed

`viewScope` exists only within a single `view-state`; `requestScope` exists only for a single request; `flashScope` is cleared after the next view render. These scopes are useful for UI or transient state, but usually unsuitable for holding business results needed at flow completion.

If a value starts in `viewScope` yet must be exported at an `end-state` after leaving that `view-state`, promote it into `flowScope` before exiting the state:

```xml
<view-state id="review" view="booking/review">
    <transition on="confirm" to="confirmBooking">
        <evaluate expression="viewScope.selectedOption"
                  result="flowScope.selectedOption"/>
    </transition>
</view-state>
```

Then the `end-state` reads `flowScope.selectedOption`. This makes it clear that the data was promoted from view scope to flow scope.

### 8.3. Avoid keeping inappropriate entities or resources in outputs

The output map may hold object references rather than automatic deep copies. Therefore:

- Never return an `EntityManager`, Hibernate `Session`, JDBC connection, stream, or request/response object.
- Be cautious when returning entities with lazy associations; callers may touch them after the persistence context closes.
- Prefer small DTOs, IDs, or scalar values that callers actually need.
- Never return tokens, passwords, secrets, or entire form models if callers do not need them.
- If output objects may be serialized with the execution or stored in session, ensure their types fit the application's persistence configuration.

## 9. EL and scope lookup when mapping data

In EL expressions, when **writing a new variable** into a scope, specify the scope explicitly:

```xml
<evaluate expression="bookingService.createBooking(flowScope.hotelId)"
          result="flowScope.booking"/>
```

When **reading an existing variable**, writing the scope prefix may be optional because Web Flow searches across scopes. However, if multiple scopes share the same name or the expression is part of an important output contract, write it explicitly:

```xml
<output name="bookingId" value="flowScope.booking.id"/>
```

Default lookup order when reading an unscoped variable name:

1. `requestScope`
2. `flashScope`
3. `viewScope`
4. `flowScope`
5. `conversationScope`

If no variable is found, EL throws an evaluation error. Therefore, avoid relying on implicit scope lookup for critical outputs: two variables with the same name in request scope and flow scope can cause an expression to read the wrong value.

Expressions in `expression`, `result`, and `value` must follow the EL syntax configured on the flow builder. Spring EL is the default in modern setups; if your application uses Unified EL or a custom expression parser, check the corresponding conversion service and syntax.

## 10. Null values, missing outputs, and type conversion

When designing an output contract, clarify which fields are guaranteed and which are optional:

| Scenario | Design guideline |
| --- | --- |
| Output must always exist after success | Enter `end-state` only after the service produces the value; assert invariants before finishing |
| Output may be absent on an outcome | Omit it from end-states that do not need it; callers branch on outcome |
| Source expression may return null | Callers check for null; never assume the object is always non-null |
| Need a specific type for `evaluate` result | Use `result-type` or configure the conversion service |
| Output would be a large or lazy entity | Return a DTO/ID/scalar instead of an entity graph |
| Same data needed across multiple flows | Define explicit output contracts or use a service/database; avoid implicit variable names |

Avoid using a single generic `result` output across success, rejection, and cancellation if the data semantics differ. Put outputs inside the right `end-state` so callers never have to guess from an ambiguous map.

## 11. Common errors when mapping outputs

| Symptom | Cause | Fix |
| --- | --- | --- |
| `evaluate` runs but variable stays empty | Missing `result` or wrote to wrong scope | Declare `result="flowScope.name"` or the intended scope |
| `result` overwrites wrong same-named variable | Implicit scope lookup when multiple scopes share a name | Specify scopes explicitly on both source and target |
| Caller does not see output | `end-state` omits `<output>` | Add `<output>` to the appropriate `end-state` |
| Output is always null | `value` points to wrong property or action never ran | Check expression and state/action ordering |
| Output reads wrong same-named object | Output name relies on default `flowScope` lookup hitting another variable | Specify `value="flowScope.object.property"` explicitly |
| Parent cannot read subflow output | Wrong outcome ID or wrong output name in `currentEvent.attributes` | Match child's `end-state` ID and output `name` |
| Output disappears after leaving view | Data to export stored in `viewScope` before state exited | Promote data to `flowScope` before leaving the view |
| `ClassCastException` in caller | Caller assumes a different type than the service returned | Standardize DTO/scalar types and test conversion |
| Caller receives entity and hits lazy loading failure | Persistence context is closed | Return a DTO or ID, loading needed data before ending |
| Output contains excessive data | Exporting an entire model or entity graph | Export only the fields callers truly need |

When debugging, trace the path step by step:

1. Did the expression run?
2. Is the return value non-null and of the expected type?
3. Which scope did `result` write to?
4. Which `end-state` was actually entered?
5. Is `<output>` declared in that `end-state`?
6. Does `value` point to the right source or fall back to a same-named variable in `flowScope`?
7. Did the caller check the right outcome ID and output key?

## 12. Testing output mapping

Test both the **outcome ID** and **output attributes**. Simply checking that a flow ended is not enough to prove mapping works.

| Scenario | What to verify |
| --- | --- |
| Action creates booking | `flowScope.booking` holds the expected object from the service |
| Action computes confirmation | `flowScope.confirmation` has booking ID and confirmation number |
| Root flow completes successfully | Outcome is `bookingConfirmed`, output has exact two keys |
| Root flow cancelled | Outcome is `bookingCancelled`, no booking outputs expected |
| Default output | `output name="bookingId"` reads from `flowScope.bookingId` |
| Expression output | `output value="flowScope.booking.id"` reads the right property |
| Subflow creates guest | Child returns `guestCreated` outcome with `guest` output |
| Parent handles subflow | `currentEvent.attributes.guest` is added to booking |
| Subflow cancelled | Parent receives `creationCancelled` and does not add a guest |
| Data types | Caller receives expected ID/DTO types with no cast errors |
| Optional outputs | Caller handles null or missing keys per contract |

### Testing XML flows

`AbstractXmlFlowExecutionTests` lets you run flow definitions, send events, and assert states/outcomes without a browser. A test should:

1. Start the flow with required inputs.
2. Stub services to return objects with deterministic IDs and data.
3. Send events to traverse action-states.
4. Assert the flow enters the expected `end-state`.
5. Assert the flow result's output map, or assert the parent transition receives the right `currentEvent.attributes`.

For subflows, you can test a parent flow using a child flow fixture that returns known outputs. This verifies both sides of the contract: end-state name, output name, and where the parent reads the data.

Do not test only the happy path. Add tests for cancel/reject, null outputs, service failures, missing outputs, and cases where a child returns an outcome with no matching parent transition.

## 13. Practice exercise

Build two flows:

**Flow `createOrder`:**

- Accepts `customerId` as input.
- Creates an `OrderDraft` in `flowScope.order`.
- On confirm, invokes `orderService.submit(...)` and saves the result to `flowScope.submission`.
- End-state `orderSubmitted` returns `orderId` and `trackingCode` via `value` expressions.
- End-state `orderCancelled` returns no outputs.

**Subflow `addOrderItem`:**

- Accepts `order` as input.
- Creates a new item.
- End-state `itemAdded` returns output `item`.
- End-state `itemCancelled` returns no `item`.

**Parent flow `createOrder`:**

- Calls `addOrderItem` via a `subflow-state`.
- On `itemAdded`, reads `currentEvent.attributes.item` and adds the item to `flowScope.order`.
- On `itemCancelled`, returns to the review screen without modifying the item list.

Testing requirements:

1. The result of `orderService.submit` is stored properly in `flowScope.submission`.
2. `orderSubmitted` exports the expected `orderId` and `trackingCode`.
3. `orderCancelled` returns no order placement data.
4. Subflow output is read by the parent under the exact key.
5. The parent saves the output into its own scope if needed on subsequent requests.
6. No entity graphs or unnecessary sensitive data are exported.

**Completion criteria:** be able to explain the difference between `result` and `output`, know when to use default output lookup by variable name in `flowScope` versus an explicit `value`, and read subflow outputs cleanly via `currentEvent.attributes`.

## 14. Key takeaways

- `result` on `evaluate` is the **target** where an expression's return value is written; new variables should specify their scope explicitly.
- `output` lives inside `end-state` and defines the attributes returned for that outcome.
- If `output` has no `value`, Web Flow reads from `flowScope` under the same `name`.
- `value` lets you map another expression or property onto a public output name.
- End-state ID is the outcome; output `name` is a key in the output map. These two concepts are independent.
- A subflow returns outputs on its outcome; the parent flow reads data via `currentEvent.attributes` in the matching transition.
- Data needed across multiple states generally belongs in `flowScope`; data needed only within a view or request belongs in shorter-lived scopes.
- Prefer small, clear outputs with stable types; avoid returning lazy entities, runtime resources, or secrets.
- Test outcomes, output keys, values, data types, and branches without outputs.

### References

- [Spring Web Flow 3.0 Reference Guide – Actions](https://docs.spring.io/spring-webflow/docs/3.0.0-SNAPSHOT/reference/#actions): `evaluate`, assigning results, and `result-type`.
- [Spring Web Flow 3.0 Reference Guide – Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.0-SNAPSHOT/reference/#flow-input-output): flow inputs, outputs, defaulting from flow scope, and the `value` attribute.
- [Spring Web Flow 3.0 Reference Guide – Calling Sub-flows](https://docs.spring.io/spring-webflow/docs/3.0.0-SNAPSHOT/reference/#calling-sub-flows): subflow outcomes and `currentEvent.attributes`.
- [Spring Web Flow 3.0 Reference Guide – Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0-SNAPSHOT/reference/#variable-scopes): lifecycles of flow, view, request, flash, and conversation scopes.
- [Spring Web Flow 3.0 Reference Guide – Expression Language](https://docs.spring.io/spring-webflow/docs/3.0.0-SNAPSHOT/reference/#expression-language): standard expressions, special variables, and scope search order.
