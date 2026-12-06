# Assigning and Updating Data with set

In a Spring Web Flow journey, data is created at multiple points: when the flow starts, when the user selects a row from results, when transitioning states, or when a business step completes. You often need to store a value in a scope for subsequent states to use, or update a property on an object already in the flow. The **`<set>`** tag provides a concise way to do this directly inside the flow definition.

For example, the user selects a hotel from a list of results. The flow needs to save the selected hotel so the next screen displays its details. Or the user changes the sort order; the flow updates the `sortBy` property of an existing search criteria object. Both operations can be expressed with `<set>`, provided the **assignment target**, **scope**, and **execution timing** are specified accurately.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the role of `<set name="..." value="..."/>` in Spring Web Flow.
2. Distinguish the target expression `name` from the source expression `value`.
3. Create new variables in `flowScope`, `viewScope`, `requestScope`, `flashScope`, and `conversationScope`.
4. Update properties on an existing variable/object without creating a new variable.
5. Convert value types using the `type` attribute.
6. Choose the right execution timing across `on-start`, `on-entry`, `on-render`, and `transition`.
7. Distinguish `<set>` from `<evaluate>`, avoiding overwriting data or blindly trusting request parameters.
8. Test assigning and updating data across states.

## 2. Basic syntax of set

Common syntax:

```xml
<set name="flowScope.sortMode" value="'recommended'" />
```

The `<set>` tag evaluates the expression in `value` and assigns the result to the target expression in `name`. You can read it as:

```text
Target (name)          Source value (value)
flowScope.sortMode  <-  'recommended'
```

The attributes serve distinct roles:

| Attribute | Role | Example |
| --- | --- | --- |
| `name` | Expression identifying the variable or property to assign | `flowScope.sortMode` |
| `value` | Expression providing the new value | `'recommended'` |
| `type` | Desired target type for value conversion if needed | `type="long"` |

`name` is not always a plain variable name string. It can be a property path to an existing object, such as `searchCriteria.sortBy`. Nor must `value` be a literal; it can read request parameters, scope variables, call properties, or access another result in the flow.

### 2.1. String literals require quotes inside EL

If you want to assign a fixed string, wrap it in single quotes inside the XML attribute:

```xml
<set name="flashScope.statusMessage"
     value="'Your selection has been saved'" />
```

If you write `value="Your selection has been saved"`, the expression may be interpreted as a variable/property reference rather than a string literal. Conversely, when reading a value from a variable, do not wrap the variable name in quotes:

```xml
<!-- Read a request parameter property. -->
<set name="requestScope.sortMode"
     value="requestParameters.sort" />
```

### 2.2. set always returns the success event

In Spring Web Flow, `SetAction` is an action that sets an attribute in scope and **always returns the `success` event** when execution completes normally. If `<set>` is placed somewhere requiring an action outcome, the transition can use `on="success"`.

This does not mean the assigned value is "business-valid." `success` merely indicates the assignment action finished; authorization checks, value constraints, and database persistence remain the application's responsibility.

## 3. Assigning a new variable to a scope

When creating a new variable, specify the scope explicitly in `name`. Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <set name="flowScope.sortMode" value="'recommended'" />
        <set name="flowScope.pageNumber" value="1" />
        <set name="flowScope.showArchived" value="false" />
    </on-start>

    <view-state id="searchResults" />
</flow>
```

When the flow starts, three variables are created in flow scope. Later states can read `sortMode`, `pageNumber`, and `showArchived`.

If you omit the scope when assigning a new variable, Web Flow cannot know which scope to create it in. So the rule of thumb is:

- **Creating a new variable:** use a scope prefix, e.g., `flowScope.selectedHotel`.
- **Updating a property of an existing variable:** use the variable's property path, e.g., `searchCriteria.sortBy`.

### 3.1. Assigning the result of an expression

The value can come from a variable or a Spring bean:

```xml
<set name="flowScope.selectedHotel"
     value="hotels.selectedRow" />
```

Here `hotels.selectedRow` is the source value, and `flowScope.selectedHotel` is the new variable in flow scope. This pattern is common when a user selects a row from a results table.

If the source expression evaluates to an object, `<set>` assigns **a reference to that object**. It does not deep-copy the object, nor convert an entity into a DTO. If two variables reference the same mutable object, changes through one path can be observed through the other.

## 4. Updating a property on an existing variable

This is an important case to distinguish from creating a new variable. Suppose the flow has declared `searchCriteria`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="searchCriteria"
         class="com.example.search.SearchCriteria" />

    <view-state id="reviewHotels">
        <transition on="sort">
            <set name="searchCriteria.sortBy"
                 value="requestParameters.sortBy" />
        </transition>
    </view-state>
</flow>
```

`<var>` creates `searchCriteria` in flow scope. When updating this object's `sortBy` property, `name` can simply be `searchCriteria.sortBy`. You do not need to write `flowScope.searchCriteria.sortBy` because Web Flow resolves existing variables via its scope search algorithm.

Still, writing the scope explicitly can help readers see where the variable lives:

```xml
<set name="flowScope.searchCriteria.sortBy"
     value="requestParameters.sortBy" />
```

What matters is that `searchCriteria` exists and the `sortBy` property is writable. `<set>` neither creates a `null` parent object automatically nor supplies a missing Java setter.

### 4.1. Updating a nested property

Suppose `booking` and `customer` have already been created:

```xml
<set name="booking.customer.preferredLanguage"
     value="requestParameters.language" />
```

The target is the nested property `preferredLanguage`. For this to succeed, `booking` and `booking.customer` must hold valid non-null values, and the property path must be readable/writable by EL.

If `booking.customer` is `null`, resolving the property path can fail. Initialize child objects when constructing the model or use a service to prepare a valid structure before updating.

### 4.2. Replacing an object vs. modifying a property

| Assignment | Meaning |
| --- | --- |
| `name="flowScope.selectedHotel"` | Assign/reassign the `selectedHotel` variable in flow scope |
| `name="searchCriteria.sortBy"` | Modify the `sortBy` property on the existing `searchCriteria` object |
| `name="flowScope.searchCriteria"` | Replace the `searchCriteria` variable in flow scope with the source object |
| `name="booking.customer.preferredLanguage"` | Modify a nested property on an existing object |

When replacing the entire object, other states will see the new object instead of the old one. Consider whether you need to update one field or swap out the whole model.

## 5. Choosing a scope for the assigned value

Spring Web Flow provides several scopes. The prefix is placed in the `name` target expression:

| Scope | Approximate lifecycle | When to use |
| --- | --- | --- |
| `flowScope` | From flow start to flow end | Models and selections needed across multiple states |
| `viewScope` | From entering a view-state until leaving it | Data serving only a single screen |
| `requestScope` | Within a single flow request turn | Intermediate values needed only for the current request |
| `flashScope` | Kept until after the next view render, then cleared | Short messages after an action |
| `conversationScope` | From top-level flow start to end; shared with subflows | Data genuinely shared across the entire conversation |

### 5.1. Flow scope

`flowScope` suits data spanning a journey:

```xml
<set name="flowScope.booking"
     value="bookingService.createBooking(hotelId, currentUser.name)" />
```

Subsequent states can read `booking` to show details, update options, or confirm. With the default flow execution storage mechanism, objects in flow scope must satisfy serialization requirements; prefer serializable DTOs/objects.

### 5.2. View scope

`viewScope` exists only for the lifetime of the current view-state:

```xml
<view-state id="reviewHotels">
    <on-entry>
        <set name="viewScope.highlightedHotelId"
             value="flowScope.selectedHotel.id" />
    </on-entry>
</view-state>
```

Upon leaving `reviewHotels`, view scope is released. Do not use it for data that must persist when the flow transitions to another state.

### 5.3. Request scope

Example reading a request parameter and converting it to a number:

```xml
<set name="requestScope.hotelId"
     value="requestParameters.id"
     type="long" />
```

This value is only needed for the current processing turn. If the next state or next request needs it, assign it to a longer-lived scope after validating it.

### 5.4. Flash scope

Flash scope is useful for one-time display messages:

```xml
<set name="flashScope.statusMessage"
     value="resourceBundle.bookingConfirmed" />
```

Flash scope is cleared after the view renders. If you set a message too early and another view render happens in between, the message may no longer be there on the intended screen.

### 5.5. Conversation scope

Conversation scope is shared between a top-level flow and its subflows:

```xml
<set name="conversationScope.localeChoice"
     value="requestParameters.locale" />
```

Use it only when data genuinely needs to be shared across multiple related flows. Conversation scope is not a dumping ground for application-wide globals; objects stored in the session must be serializable and have their permissions/sources validated just like other scopes.

## 6. Reading source data from requests and type conversion

HTTP request values typically arrive as strings. The `type` attribute on `<set>` lets you request conversion to a target type:

```xml
<set name="requestScope.hotelId"
     value="requestParameters.id"
     type="long" />

<set name="flowScope.pageSize"
     value="requestParameters.size"
     type="int" />
```

The first example requests converting `requestParameters.id` to `long`; the second converts to `int`. If the value cannot be converted, the action can raise a type conversion error instead of assigning an invalid value.

**Type conversion is not business validation.** `hotelId=999999` might convert to `long` cleanly even though that hotel does not exist or the user lacks permission to access it. Validate data in a service before using it to alter business state.

### 6.1. Restricting allowed values

Suppose the user selects a sort mode:

```xml
<transition on="sort">
    <set name="searchCriteria.sortBy"
         value="requestParameters.sortBy" />
</transition>
```

Never accept an arbitrary string from the request if it could drive queries or dynamic expressions. Restrict values to an allowlist, such as `price`, `rating`, or `name`. Allowlisting can be done in an action/service before updating the model, or by an appropriate validator.

A clean separation of responsibilities:

```xml
<transition on="sort">
    <evaluate expression="searchService.validateSort(requestParameters.sortBy)" />
    <set name="searchCriteria.sortBy"
         value="requestParameters.sortBy" />
</transition>
```

This example only works properly if `validateSort` has a clear contract and aborts the transition via the application's error/validation mechanism when invalid. If validation does not halt subsequent actions, use a single action to validate and update together, or split into separate states/events.

## 7. Choosing the right execution timing for set

The same `<set>` tag placed in different locations produces different behavior. Common locations:

| Location | When it runs | Appropriate use cases |
| --- | --- | --- |
| `<on-start>` | When the flow starts | Initialize default options or starting data |
| `<on-entry>` | Each time the flow enters a state | Prepare data associated with the state |
| `<on-render>` | Each time the view renders | Compute data solely for the current render |
| Inside `<transition>` | When an event matches that transition | Update the model based on user selection |
| `<on-exit>` | When leaving a state | Capture data needing handling upon exit |
| `<on-end>` | When the flow ends | Set summary data or prepare outputs if needed |

### 7.1. Initializing defaults once

```xml
<on-start>
    <set name="flowScope.sortMode" value="'recommended'" />
    <set name="flowScope.pageNumber" value="1" />
</on-start>
```

When the user moves across states multiple times, `on-start` does not re-run on each view visit. This is the right place for flow-wide defaults.

### 7.2. Updating on an event

```xml
<view-state id="reviewHotels">
    <transition on="sortByPrice">
        <set name="searchCriteria.sortBy" value="'price'" />
    </transition>
    <transition on="sortByRating">
        <set name="searchCriteria.sortBy" value="'rating'" />
    </transition>
</view-state>
```

Each transition updates a different choice. If navigation is needed after setting, specify `to` on the transition:

```xml
<transition on="select" to="reviewHotel">
    <set name="flowScope.selectedHotel"
         value="hotels.selectedRow" />
</transition>
```

In this example, selecting a row stores the chosen object in flow scope before transitioning to the `reviewHotel` state.

### 7.3. Be careful placing set in on-render

```xml
<view-state id="editSearch">
    <on-render>
        <set name="viewScope.sortMode"
             value="flowScope.sortMode" />
    </on-render>
</view-state>
```

`on-render` can re-run whenever the view is rendered repeatedly—such as after a validation error or an Ajax refresh. If every render resets data the user is editing, newly entered values can be overwritten. Place `<set>` here only when recalculating/re-assigning genuinely must happen on **every render**.

## 8. Complete example: searching hotels and storing the selection

The flow below illustrates a hotel search journey:

1. Receive `city` when the flow starts.
2. Create `searchCriteria` and set default sorting.
3. Display the list.
4. User changes sort order or selects a hotel.
5. Store the selected hotel in flow scope for the details screen.

### 8.1. Flow definition

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="city" required="true" />

    <var name="searchCriteria"
         class="com.example.hotel.SearchCriteria" />

    <on-start>
        <set name="searchCriteria.city" value="city" />
        <set name="searchCriteria.sortBy" value="'recommended'" />
        <set name="flowScope.pageNumber" value="1" />
    </on-start>

    <view-state id="reviewHotels">
        <on-render>
            <evaluate
                expression="hotelService.findHotels(searchCriteria)"
                result="viewScope.hotels"
                result-type="dataModel" />
        </on-render>

        <transition on="sortByPrice">
            <set name="searchCriteria.sortBy" value="'price'" />
        </transition>

        <transition on="sortByRating">
            <set name="searchCriteria.sortBy" value="'rating'" />
        </transition>

        <transition on="select" to="reviewHotel">
            <set name="flowScope.selectedHotel"
                 value="hotels.selectedRow" />
        </transition>
    </view-state>

    <view-state id="reviewHotel">
        <transition on="back" to="reviewHotels" />
        <transition on="book" to="booking">
            <set name="flowScope.bookingHotelId"
                 value="selectedHotel.id" />
        </transition>
    </view-state>

    <end-state id="booking" />
</flow>
```

`<var>` creates `searchCriteria` in the declaring flow's flow scope. The `set` statements in `on-start` update two properties on the existing object and create a new `pageNumber` variable. When the user selects a hotel, `hotels.selectedRow` is stored in `flowScope.selectedHotel`; when clicking book, the hotel's ID is copied into `bookingHotelId` for the next step.

This example assumes `hotelService.findHotels` returns a `dataModel`-compatible object and the view emits the `sortByPrice`, `sortByRating`, and `select` events. Returning to `reviewHotels` causes `on-render` to reload the list with the latest `searchCriteria`.

### 8.2. Data flow over time

| Moment | Target `name` | Source `value` | Result |
| --- | --- | --- | --- |
| Flow start | `searchCriteria.city` | `city` | Updates city criterion |
| Flow start | `searchCriteria.sortBy` | `'recommended'` | Sets default sort order |
| Flow start | `flowScope.pageNumber` | `1` | Creates new page variable |
| `sortByPrice` event | `searchCriteria.sortBy` | `'price'` | Updates existing object |
| `select` event | `flowScope.selectedHotel` | `hotels.selectedRow` | Stores selected object |
| `book` event | `flowScope.bookingHotelId` | `selectedHotel.id` | Sets ID value for next step |

### 8.3. Why is the hotels list in view scope?

The results list is loaded to render `reviewHotels`. Upon leaving that state, `viewScope.hotels` is no longer needed; the flow keeps only `searchCriteria` and `selectedHotel` in flow scope. This clarifies the split:

- Data serving a single render/state: `viewScope`.
- Data needed across multiple states: `flowScope`.

## 9. set vs. evaluate: choosing the right tool

Both tags evaluate EL expressions, but their primary purposes differ.

| Criterion | `<set>` | `<evaluate>` |
| --- | --- | --- |
| Primary purpose | Assign an expression result to a target variable/property | Evaluate an expression, usually calling a method/action |
| Target attribute | `name` | `result` if storing the result |
| Source expression | `value` | `expression` |
| Example | `<set name="flowScope.page" value="1"/>` | `<evaluate expression="hotelService.findHotels(criteria)" result="viewScope.hotels"/>` |
| Outcome when run as action | `success` | Depends on result/action outcome |

### 9.1. Use set when the operation is an assignment

```xml
<set name="flowScope.pageNumber" value="1" />
<set name="searchCriteria.sortBy" value="'price'" />
<set name="flashScope.message" value="resourceBundle.saved" />
```

All these examples express "take this value and assign it to that target."

### 9.2. Use evaluate when calling a service

```xml
<evaluate expression="hotelService.findHotels(searchCriteria)"
          result="viewScope.hotels"
          result-type="dataModel" />
```

Here the main goal is calling `hotelService.findHotels` to retrieve the list. The result is stored in `viewScope.hotels`. While `set` with a bean-call expression could also evaluate a value, `<evaluate>` clearly communicates a service invocation and provides action options like `result-type`.

### 9.3. Do not use set to replace business operations

```xml
<!-- Not a substitute for a booking transaction. -->
<set name="flowScope.bookingConfirmed" value="true" />
```

Setting a flag to `true` does not mean the database has recorded a booking. Saving, checking room availability, locking resources, and managing transactions must occur in a service. Only after the service confirms success should the flow set a flag or display result if actually needed.

## 10. Updating collections and selected items

`<set>` can assign an item retrieved from a collection—such as `hotels.selectedRow`—into another variable:

```xml
<transition on="select" to="reviewHotel">
    <set name="flowScope.selectedHotel"
         value="hotels.selectedRow" />
</transition>
```

This saves the selected item for the next state. However, `<set>` does not mean "append an item to a List" or "copy a collection." If you need to invoke a method that mutates a collection, use `<evaluate>` to express that operation:

```xml
<transition on="addGuest">
    <evaluate expression="booking.guests.add(currentEvent.attributes.guest)" />
</transition>
```

The added item above is an object passed in the event. Validate type, permissions, and item count limits before adding. If you only want to keep a temporary selection, assigning the item to a scoped variable is usually clearer than mutating the original collection.

### 10.1. Watch object references

If `selectedHotel` and an element in `hotels` are the same object instance, modifying a property through `selectedHotel` modifies the object inside the list as well. `<set>` does not make an independent copy.

When you need a snapshot of a selection, have the service build a DTO or immutable value object containing only the fields you need to retain. Do not store an entire large object graph just to display a few fields in the next state.

## 11. Common mistakes when using set

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `EvaluationException` assigning a new variable | `name` lacks a scope prefix | Use `flowScope.foo` or an appropriate scope |
| Cannot update `searchCriteria.sortBy` | `searchCriteria` does not exist or property is not writable | Check `<var>`/model initialization and setter |
| Error assigning nested property | Parent/child object is `null` | Initialize object structure before setting |
| Value stored as String instead of number | Missing/wrong `type` or conversion config | Specify `type` and check converters |
| Type conversion error from request | Invalid user-supplied value | Validate request, show message, never use unvalidated data |
| Value resets after render | `set` is inside `on-render` or `on-entry` re-running | Reconsider execution timing |
| Next state cannot see variable | Assigned to short-lived `viewScope` or `requestScope` | Move to `flowScope` if needed across states |
| Message disappears before display | `flashScope` set too early with an intervening render | Set closer to the target render |
| Data mutates in multiple places at once | `set` assigned shared mutable object reference | Use DTO/snapshot if independence is needed |
| Request value corrupts business state | Trusted request parameter without validation | Allowlist and verify in service |

### 11.1. Missing scope prefix

Wrong:

```xml
<set name="selectedHotel" value="hotels.selectedRow" />
```

If `selectedHotel` does not yet exist in any scope, Web Flow does not know where to create it. Fix:

```xml
<set name="flowScope.selectedHotel"
     value="hotels.selectedRow" />
```

### 11.2. Using too short a scope

Wrong if needed in the next state:

```xml
<set name="viewScope.selectedHotel"
     value="hotels.selectedRow" />
```

Upon leaving the view-state, `viewScope` is cleared. If a later state needs this object, use:

```xml
<set name="flowScope.selectedHotel"
     value="hotels.selectedRow" />
```

### 11.3. Assigning a property on a non-existent object

If `booking.customer` is `null`, the statement below cannot guarantee creating the child object automatically:

```xml
<set name="booking.customer.preferredLanguage"
     value="'vi'" />
```

Initialize `customer` in a service or during model creation before updating:

```java
if (booking.getCustomer() == null) {
    booking.setCustomer(new Customer());
}
```

## 12. Data safety and service responsibilities

`<set>` mutates state. If `value` comes from a request, users may try submitting unexpected values. Therefore:

1. Allow only values from a valid set—for instance, `sortBy` accepting only `price`, `rating`, or `name`.
2. Never assign request parameters directly to properties controlling prices, permissions, payment status, or ownership.
3. Use a service to verify the resource belongs to the current user before saving a selection.
4. Avoid storing secrets/tokens or sensitive data in scopes merely for convenient EL access.
5. Use `flowScope` for data spanning multiple states, but never treat it as durable business storage.
6. If an action updates the database, place transactions on the service and design idempotency for operations that could be resubmitted.

For example, never write:

```xml
<set name="flowScope.order.total"
     value="requestParameters.total" />
```

The total price must be computed from order items and trusted server-side prices, never accepted from the browser.

## 13. Testing assignment operations

Spring Web Flow supports flow testing via `AbstractXmlFlowExecutionTests`. You can start the flow, fire events, and assert states/outcomes; to verify scoped values, inspect the context in tests using your framework version's API.

### 13.1. Test matrix

| Test case | Action | Expectation |
| --- | --- | --- |
| Flow initialization | `on-start` sets `flowScope.pageNumber=1` | Default value present in flow scope |
| Object update | `sortByPrice` event | `searchCriteria.sortBy` is `price` |
| Item selection | `select` event | `selectedHotel` is the chosen item |
| Typed request parameter | `id="42"` and `type="long"` | Target value is a `Long` |
| Bad request type | `id="abc"` | Controlled conversion failure |
| Short scope | Assign to `viewScope` and exit state | Variable not expected to exist in other states |
| Flash message | Set before target view render | Message persists until target render |
| Null nested object | Parent property uninitialized | Test catches error and confirms initialization step |
| Non-allowlisted value | `sortBy=sqlFragment` | Service/validation rejects it |
| Mutable object assignment | Two variables share same object reference | Test confirms reference-sharing behavior is understood |

### 13.2. Flow test example

The snippet below illustrates the test structure; your project's XML resources and test dependencies must be configured:

```java
public class HotelSearchFlowTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected String getResourceLocation() {
        return "classpath:flows/hotel-search.xml";
    }

    public void testSelectHotelMovesToReview() {
        startFlow(new LocalAttributeMap("city", "Hanoi"),
                  new MockExternalContext());

        assertCurrentStateEquals("reviewHotels");

        // Test fixture must supply a DataModel with an appropriate selectedRow.
        signalEvent("select");

        assertCurrentStateEquals("reviewHotel");
    }
}
```

Testing state transitions is step one; to prove `<set>` assigned the right value, inspect the flow execution context or verify the data in the next state with appropriate test API assertions. Never merely assert that the new view opened and conclude the data is right.

### 13.3. Testing repeated behavior

If `<set>` sits in `on-render` or `on-entry`, test rendering/re-entering the state multiple times and check whether it overwrites values. That is how you catch "user just picked a value, then it snapped back to default" bugs.

## 14. Practice exercise

Build the `hotel-search` flow:

1. Accept input `city` on start.
2. Create `SearchCriteria` in flow scope.
3. Use `<set>` to set `city`, `sortBy='recommended'`, and `pageNumber=1`.
4. In `reviewHotels`, allow `sortByPrice` and `sortByRating` events to update the `sortBy` property.
5. When the user selects a hotel, save `hotels.selectedRow` into `flowScope.selectedHotel`.
6. In the details state, set `flashScope.statusMessage` to display a message upon successful booking.
7. Write tests for default values, changing sort order, selecting a hotel, mistyped request parameters, and the flash message.

**Self-check questions:**

- Why is `<set name="selectedHotel" .../>` not a clear way to create a new variable?
- When should you use `searchCriteria.sortBy` versus `flowScope.searchCriteria`?
- If `set` is inside `on-render`, what happens when the view re-renders after a validation error?
- Why is assigning `requestParameters.total` to `flowScope.order.total` an unsafe design?
- If `selectedHotel` and `hotels.selectedRow` reference the same object, how can mutating the object in one place affect the other?

## 15. Key takeaways

- `<set>` evaluates the `value` expression and assigns the result to the `name` target expression.
- Creating a new variable must specify the scope in `name`, e.g., `flowScope.selectedHotel`; updating a property of an existing variable can use a direct property path, e.g., `searchCriteria.sortBy`.
- `type` helps convert the source value's type, but does not replace validation or business authorization checks.
- `on-start` suits flow-wide defaults; transitions suit event-driven updates; `on-render` can run repeatedly and easily overwrites user data if misplaced.
- `viewScope` and `requestScope` have short lifecycles; `flowScope` retains data across states; `conversationScope` is shared across top-level flow and subflows; `flashScope` holds temporary data until the next render.
- `<set>` does not deep-copy objects and does not persist to a database. When you need to call a service or mutate a collection via methods, `<evaluate>` usually expresses intent more clearly.
- Validate request data, restrict allowed values, and enforce business rules in services before trusting assigned data.

### References

- [Spring Web Flow 3.0 Reference Guide — Special EL Variables and Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_special_el_variables)
- [Spring Web Flow 3.0 Reference Guide — Actions and Action Execution Points](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_actions)
- [Spring Web Flow 3.0 Reference Guide — Rendering Views, on-render, and Transition Actions](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_rendering_views)
- [SetAction Javadoc — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/action/SetAction.html)
- [Action Javadoc — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/Action.html)
