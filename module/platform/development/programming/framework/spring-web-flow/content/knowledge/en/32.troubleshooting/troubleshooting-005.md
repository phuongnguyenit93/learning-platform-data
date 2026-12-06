# Data Loss Due to Wrong Scope or Mismatched Variable Names

A multi-step form can display data properly on the first screen yet turn blank when advancing to the next step, navigating back to edit, or firing an Ajax request. In Spring Web Flow, the cause usually falls into one of two groups: **data is stored in a scope with a shorter lifetime than needed**, or **views, models, binders, and expressions reference different names**.

For example, a course registration flow has steps **enter details → search and select course → review → confirm**. If the draft sits in the `viewScope` of the details screen, it disappears when the flow moves to the course-search screen. If a variable is declared as `registrationDraft` while the JSP binds to `registration`, the form fails to read or update the right object. If `on-render` recreates the object on every render, newly entered data gets wiped right when validation fails.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module. The goal is to trace root causes along data lifetimes rather than randomly renaming variables or dumping everything into the HTTP session. It connects states, events, transitions, form binding, validation, scopes, Spring MVC, subflows, Ajax, and flow execution restoration.

After this lesson, you will be able to pinpoint when data disappears; choose the right scope; cross-check variable names across XML, Java, and views; detect objects being re-initialized; separate scope bugs from binding, execution URL, and subflow output bugs; and write tests proving data lifetimes.

## 1. Start from the Symptom, Do Not Guess Scope Immediately

The single symptom "the form lost data" can come from several layers. Before editing anything, record **where the value was last valid** and **the first request/state showing the wrong value**.

| Symptom | Primary Cause Group to Check First |
| --- | --- |
| Data lost immediately upon form submit | Wrong path/property name, field not submitted, binder whitelist, conversion error |
| Data lost after moving to another `view-state` | Data placed in `viewScope` or `requestScope` when needed across multiple states |
| Data lost after re-rendering the same screen | Object recreated in `on-render`, request hit wrong execution, binding did not run |
| Data lost when returning to a previous screen | View-local variable recreated upon re-entering state; data not copied to flow scope |
| Data lost after opening a new URL | Request launched a new flow execution instead of resuming the current execution |
| Data lost when parent flow receives child flow result | Output not declared on `end-state` or parent reads wrong event attribute |
| Only a few fields are lost | Binder whitelist, property names, data types, or HTML form field setup |
| Lost only in Ajax requests | Client sends stale execution URL, responses arrive out of order, renderer omits new action URL |
| Lost only across browser tabs | Tabs use separate executions or unexpectedly collide on the same execution/snapshot |
| Lost after timeout/restart | Data lived only in an expired execution/session without persistent draft storage |

A useful rule: **identify the first boundary where the value disappears**. If the object is still intact before a transition yet gone after entering the next state, inspect scopes and initialization actions. If the object is wrong immediately after binding, check property names, the binder, and request payloads before changing scopes.

## 2. Understand Scopes Properly Before Fixing Anything

Spring Web Flow provides several data scopes. They are not arbitrarily interchangeable.

| Scope | Conceptual Lifetime | Appropriate Data |
| --- | --- | --- |
| `requestScope` | Single request processing cycle | Temporary values for handling the current event |
| `flashScope` | Short-lived across the next transition/render in Web Flow | Newly generated messages, short-lived transition handoff data |
| `viewScope` | One entry into and interaction within a single `view-state` | Filters, pagination state, data used solely to render the current screen |
| `flowScope` | Throughout a single flow execution | Drafts spanning multiple `view-state` steps |
| `conversationScope` | Conversation scope, shared across parent/child flow structure | Data genuinely shared across related flows |
| HTTP session | HTTP session lifetime, broader than a single flow execution | Security/session context and intentional session-level state |
| Database | Independent of requests, views, flows, and sessions | Committed registrations, long-lived recoverable drafts |

`requestScope` cannot hold a name or email across the next request. `viewScope` cannot keep a draft needed across multiple `view-state` steps. `flowScope` is the natural choice for a wizard's data. `conversationScope` helps with parent/child flows, provided you explicitly define what is shared.

**HTTP session is not synonymous with flow scope.** A session outlives individual executions; storing a fixed attribute like `sessionMap.registration` lets two browser tabs overwrite each other's data. Prefer Web Flow scopes for execution-scoped data, and reserve session storage for truly session-level state.

## 3. Map Out the Lifetime Data Actually Needs

Before picking a scope, map which milestones the data must survive.

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> chooseCourse: next
    chooseCourse --> chooseCourse: search / page
    chooseCourse --> review: choose
    review --> chooseCourse: editCourse
    review --> confirmRegistration: confirm
    confirmRegistration --> completed: success
    confirmRegistration --> unavailable: courseUnavailable
    unavailable --> chooseCourse: chooseAgain
    completed --> [*]
```

| Data | Where Entered? | Where Needed? | Scope / Storage |
| --- | --- | --- | --- |
| `fullName`, `email` | `enterDetails` | `chooseCourse`, `review`, `confirmRegistration` | `flowScope` |
| `keyword`, `pageIndex` | `chooseCourse` | Search screen only; optionally preserved if UX requires | `viewScope` or part of `flowScope` |
| `searchResults` | Search service | Only rendering `chooseCourse` | `viewScope`, typically re-queryable |
| `selectedCourseId` | `chooseCourse` | `review`, `confirmRegistration` | `flowScope` |
| `validationMessage` | Current request/state | Render corresponding feedback | Message context/flash or target view |
| `registrationId` after commit | Service | Result page, post-flow lookup | Database |

If a value must cross multiple `view-state` steps, never put it in the first state's view scope. Conversely, if data only renders a table on one screen, avoid storing large result lists in flow scope when they can be re-queried.

## 4. Common Bug: Placing a Multi-Step Draft in viewScope

### Symptom

The user enters name and email in `enterDetails`, clicks Continue to `review`, and the review screen shows empty fields.

Bug-prone configuration:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <var name="registration"
             class="com.example.registration.RegistrationDraft"/>
        <transition on="next" to="review"
                    bind="true" validate="true"/>
    </view-state>

    <view-state id="review" view="registration/review"/>
</flow>
```

Because `registration` is declared inside `view-state`, it belongs to `enterDetails`'s view scope. Once the flow leaves that state, that view scope is no longer available to `review`. A review view trying to read the previous screen's object receives null, default values, or an expression error.

### Fix

If the draft must live across multiple states, declare the variable at the flow level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <transition on="next" to="review"
                    bind="true" validate="true"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="submitRegistration"/>
    </view-state>
</flow>
```

A flow-level variable lives in flow scope, so both `view-state` steps share it within the execution. Do not fix this by moving everything to HTTP session; that keeps data alive too long and risks mixing executions.

## 5. The Opposite Bug: Keeping Single-Screen Data Around Too Long

A course-search screen can declare `filter` and `results` in view scope:

```xml
<view-state id="chooseCourse"
            view="catalog/choose"
            model="filter">
    <var name="filter"
         class="com.example.catalog.CourseFilter"/>

    <on-render>
        <evaluate expression="catalogService.search(filter)"
                  result="viewScope.results"/>
    </on-render>

    <transition on="search"/>
    <transition on="choose" to="review"/>
</view-state>
```

If `filter` only serves searching and paging on this screen, view scope fits well. When the user selects a course, only `selectedCourseId` needs to move into flow scope:

```xml
<transition on="choose" to="review"
            bind="true" validate="true">
    <set name="flowScope.registration.selectedCourseId"
         value="filter.selectedCourseId"/>
</transition>
```

If `review` also needs the search keyword, copy that single property into a flow-scope variable. Never dump the whole search result list into flow scope just to carry one ID.

## 6. Cross-Checking Variable Names Across Every Layer

A very common failure is using a different name at each layer:

| Layer | Example Name |
| --- | --- |
| Variable declared in XML | `registrationDraft` |
| `view-state` model | `registration` |
| Spring Form Tags | `modelAttribute="registration"` |
| Form field path | `path="emailAddress"` |
| JavaBean | `getEmail()` / `setEmail()` |
| Action expression | `registrationDraft.email` |

If the declared variable is `registrationDraft`, `view-state` must point to that exact variable. If the JavaBean exposes property `email`, the form must bind `email`. Variable names and property names live at two different levels.

### Consistent Reference Table

| Component | Consistent Name |
| --- | --- |
| `<var name="registrationDraft" .../>` | `registrationDraft` |
| `model="registrationDraft"` | `registrationDraft` |
| `modelAttribute="registrationDraft"` | `registrationDraft` |
| `path="email"` | Property `email` |
| JavaBean | `getEmail()` and `setEmail(...)` |
| EL/XML | `registrationDraft.email` or appropriately scope-qualified |

Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">
    <var name="registrationDraft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="registration/details"
                model="registrationDraft">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
        </binder>
        <transition on="next" to="review"
                    bind="true" validate="true"/>
    </view-state>
</flow>
```

JSP:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="registrationDraft"
           action="${flowExecutionUrl}"
           method="post">
    <form:input path="fullName"/>
    <form:input path="email"/>
    <form:errors path="email"/>
    <button type="submit" name="_eventId_next">Continue</button>
</form:form>
```

JavaBean:

```java
public class RegistrationDraft implements Serializable {
    private String fullName;
    private String email;

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }
}
```

Here `registrationDraft` is the model object; `email` is a property of that object. They do not need identical names, yet every reference at each layer must match.

## 7. Checking JavaBean Properties and the Binder

Even with the right model name, data still fails to update if the JavaBean does not expose the property requested by the form.

Broken example:

```java
public class RegistrationDraft {
    private String email;

    public String getEmail() {
        return email;
    }

    // Missing setEmail(...)
}
```

A form using `path="email"` on an object missing a setter can cause binding errors or silently fail to update the value depending on the binding mechanism. For mutable form models, provide matching getters/setters or use an explicitly supported binding type.

A binder whitelist can also drop fields:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registrationDraft">
    <binder>
        <binding property="fullName"/>
        <binding property="email"/>
    </binder>
</view-state>
```

If the form also submits `phoneNumber` without declaring it in `<binder>`, it is ignored per the whitelist. Check:

1. Does `model` match the variable name?
2. Does `modelAttribute` in the JSP match the model name?
3. Does `path` match a JavaBean property?
4. Does `<binder>` allow that property?
5. Does the JavaBean have matching getter/setter and compatible type?
6. Did the request actually submit that field?
7. Are there conversion/validation errors in the binding result?

Browsers omit certain form controls on submit, such as `disabled` inputs (`readonly` inputs usually submit, while unchecked checkboxes usually send no value). Always inspect the **Network request payload** before altering scopes or JavaBeans.

## 8. Wrong Names in Expressions and Scope Shadowing

Variable names in expressions must match declared names. When variables share names across scopes, use explicit scope qualifiers.

Example with two `filter` variables:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="filter"
         class="com.example.catalog.PersistentFilter"/>

    <view-state id="browse" view="catalog/browse">
        <var name="filter"
             class="com.example.catalog.ViewFilter"/>
    </view-state>
</flow>
```

This configuration hurts readability and invites referencing the wrong object. Prefer distinct names like `savedFilter` and `viewFilter`. When explicitly accessing scopes, use scope-qualified expressions:

```xml
<set name="flowScope.savedFilter.keyword"
     value="viewScope.viewFilter.keyword"/>
```

Do not rely on unqualified lookup rules when shadowing exists. When logging or debugging, write the scope alongside the variable name:

```text
flowScope.registrationDraft.email
viewScope.courseFilter.keyword
viewScope.searchResults
```

Exact expression syntax depends on your application's EL/parser setup. The XML snippets follow standard Spring Web Flow/EL syntax; verify your parser and version before applying.

## 9. Object Re-Initialized in `on-entry` or `on-render`

Another failure unrelated to scope placement: the object sits in the right scope yet gets **overwritten with a fresh instance**.

### Re-Initializing the Flow Draft on State Entry

```xml
<view-state id="review" view="registration/review">
    <on-entry>
        <evaluate expression="registrationService.newDraft()"
                  result="flowScope.registrationDraft"/>
    </on-entry>
</view-state>
```

Every time `review` is entered, this expression replaces the flow-scope object with a blank draft. If the user returns to review, prior data disappears. Create the draft once at flow level or initialize conditionally—never unconditionally on screen entry.

### Reassigning the Model in `on-render`

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registrationDraft">
    <on-render>
        <evaluate expression="registrationService.newDraft()"
                  result="flowScope.registrationDraft"/>
    </on-render>
</view-state>
```

`on-render` runs repeatedly, including re-renders after validation errors or Ajax updates. Recreating the draft on every render wipes out what the user just submitted.

Keep responsibilities distinct:

- Creating the model: once at the appropriate flow lifecycle point.
- Loading reference data for rendering: suitable for `on-entry` or `on-render` depending on refresh needs.
- Updating the model from form input: handled by binding on transitions.
- Business writes: inside controlled actions/services, never inside render hooks.

Safer example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">
    <var name="registrationDraft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="registration/details"
                model="registrationDraft">
        <on-render>
            <evaluate expression="referenceDataService.getCountries()"
                      result="viewScope.countries"/>
        </on-render>
    </view-state>
</flow>
```

Here `registrationDraft` is never overwritten; `countries` is reference data for rendering and can safely reload.

## 10. Transition Does Not Bind or Validate as Intended

A form may show user input while the server object keeps stale values. Inspect the transition's attributes:

```xml
<transition on="back"
            to="previousStep"
            bind="false"
            validate="false"/>
```

- `bind="false"`: skips binding request fields into the model on this transition.
- `validate="false"`: skips model validation on this transition.
- The two attributes are independent; disabling validation does not disable binding.

If a **Back** button sets `bind="false"`, unsaved edits on the current screen are not stored. That may be intentional when escaping an invalid screen, whereas if UX requires keeping partial edits, design binding appropriately and handle conversion errors.

Conversely, if a search event should not trigger final-step validation, keep binding enabled for the filter while skipping validation:

```xml
<transition on="search"
            bind="true"
            validate="false">
    <evaluate expression="catalogService.search(filter)"
              result="viewScope.results"/>
    <render fragments="resultsPanel"/>
</transition>
```

Do not put `bind="false"` on every event and wonder why the model stays unchanged. Verify binding settings on the exact event fired.

## 11. Model Names in JSP, Facelets, and View Resolvers

### JSP with Spring Form Tags

```jsp
<form:form modelAttribute="registrationDraft"
           action="${flowExecutionUrl}"
           method="post">
    <form:input path="email"/>
</form:form>
```

`modelAttribute` must point to the object the view actually receives. If XML sets `model="booking"` while JSP uses `modelAttribute="registrationDraft"`, align them.

### Facelets/JSF

In JSF, EL typically writes `#{registrationDraft.email}`. How Web Flow variables are exposed to JSF EL depends on Spring Faces/JSF integration. Never copy JSP `modelAttribute` assumptions blindly into JSF without checking the EL resolver and lifecycle.

### View Resolver

A view may render the right template while missing a model attribute because the resolver/adapter does not expose variables as expected. When debugging:

- Check `view-state`'s `model`.
- Confirm the variable exists in scope at render time.
- Confirm the adapter passes the model into the view.
- Verify the exact variable name in JSP/Facelets.
- Use HTTP/render tests or a debugger to verify the actual model rather than guessing from view filenames.

## 12. Data Lost After Launching a New Flow Execution

A form posting to the flow's launch URL instead of its execution URL starts a brand-new journey.

Incorrect pattern for continuing a flow:

```jsp
<form action="/registration" method="post">
    <input name="email">
    <button type="submit" name="_eventId_next">Continue</button>
</form>
```

If `/registration` is the flow launch URL, submitting starts a fresh execution rather than resuming the current one. The old draft remains in the abandoned execution while the screen displays a fresh empty object.

Always use the URL provided by Web Flow in views:

```jsp
<form action="${flowExecutionUrl}" method="post">
    ...
</form>
```

With Spring Form Tags:

```jsp
<form:form modelAttribute="registrationDraft"
           action="${flowExecutionUrl}"
           method="post">
    ...
</form:form>
```

Never hardcode `?execution=...` or cache an old execution key in long-lived JavaScript. After every render, use the latest URL provided by Web Flow.

Clues of an unintended new execution: Network shows POST to the flow entry URL; logs show a new execution launching; flow scope resets to initial values; the response URL holds a different execution key; old data still exists in the previous execution yet disappears from the new screen. If recovery is required, use a persistent draft ID, verify permissions, and reload from storage.

## 13. Subflows: Child Data Does Not Automatically Appear in Parent Flow

When a parent flow invokes a subflow, each maintains its own context and flow scope. If the child sets `flowScope.paymentResult`, the parent cannot read that internal variable directly after the child ends.

The child must expose output on its `end-state`:

```xml
<end-state id="approved">
    <output name="paymentReference"
            value="flowScope.paymentResult.reference"/>
</end-state>
```

The parent reads the output from the resulting event:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="orderId" value="flowScope.orderId"/>

    <transition on="approved" to="completeOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference"/>
    </transition>
</subflow-state>
```

If data disappears after a subflow ends, check:

1. Did the child actually reach `end-state` `approved`?
2. Does that `end-state` declare `<output>` with the exact name?
3. Does the parent transition `on` match the child's `end-state` ID?
4. Does the parent read `currentEvent.attributes.paymentReference` accurately?
5. Does the parent store the output into its own scope if later states need it?

Inputs must likewise match between child `<input>` and parent mapping. Never assume child flow-scope variables automatically merge into the parent.

## 14. Ajax, Browser Back, and Multiple Tabs

### Ajax Requests

If Ajax posts to a stale execution URL, it can hit an invalid snapshot or mutate another execution. Verify that the form action/Ajax URL matches the current `flowExecutionUrl`; that the request sends the right event and CSRF token; whether the response returns a redirect instruction or login/error page instead of a fragment; whether client code updates the action URL after renders/transitions; and whether concurrent requests mutate one execution simultaneously.

Ajax changes transport and rendering only; it does not alter Web Flow scope lifetimes.

### Browser Back

Browser Back may display cached HTML or submit an old execution URL/snapshot. That does not prove data still lives in active scope. Model explicit `edit`/`back` events in the flow, and handle expired executions via clear messaging or authorized draft recovery.

### Multiple Tabs

When each tab starts its own execution, each has an isolated flow scope. If a user duplicates an active tab with the same execution URL, both tabs can act on the same execution/snapshots. Never store drafts for all tabs under a single fixed session attribute. If multi-tab editing of a shared draft is required, design a persistent draft ID, version/concurrency control, and explicit overwrite rules.

## 15. Binding/Conversion Symptoms Often Mistaken for Scope Loss

| Symptom | Check |
| --- | --- |
| Only numeric fields disappear | Can the request string convert to `int`, `long`, or `BigDecimal`? |
| Nested field fails to update | Does a path like `address.postalCode` have a non-null `address` and valid setter? |
| Only fields omitted from `<binder>` are skipped | Does `<binder>` whitelist that field? |
| Disabled input is missing | HTML `disabled` excludes controls from form submission |
| Unchecked checkbox value absent | HTML checkbox semantics and Spring Form Tag hidden markers |
| Validation fails and reverts to old value | Did binding run; did an action recreate the object? |
| Property has getter but no setter | Standard mutable-bean binding cannot update it |
| `emailAddress` vs. `email` mismatch | Match `path` against JavaBean properties |
| Value gets trimmed/normalized | Check whether a converter, formatter, or setter transforms data |
| Field lost only in Ajax | Inspect `FormData`, submitter, event name, and request payload |

Conversion error example:

```java
public class BookingDraft {
    private Integer seats;

    public Integer getSeats() { return seats; }
    public void setSeats(Integer seats) {
        this.seats = seats;
    }
}
```

If the request submits `seats=abc`, a conversion error records a field error in binding results and leaves the model property unchanged. That is not evidence that `flowScope` was cleared. Render field errors accurately, fix the input, and avoid overwriting the object during error re-renders.

## 16. Checkpoint-by-Checkpoint Diagnostic Process

When investigating a "data disappeared" report, follow this order:

```mermaid
flowchart TD
    A["Record state, event, and missing field"] --> B{"Did request send the field?"}
    B -->|No| C["Check HTML form, disabled, name, FormData"]
    B -->|Yes| D{"Did binding update model?"}
    D -->|No| E["Check model name, path, binder, setter, conversion"]
    D -->|Yes| F{"Still valid after transition?"}
    F -->|No| G["Check scope and state lifecycle"]
    F -->|Yes| H{"Lost after re-render?"}
    H -->|Yes| I["Check on-entry/on-render overwrites"]
    H -->|No| J{"Resuming right execution?"}
    J -->|No| K["Use flowExecutionUrl, check execution key"]
    J -->|Yes| L{"Through a subflow?"}
    L -->|Yes| M["Check end-state output and currentEvent.attributes"]
    L -->|No| N["Check view resolver, EL, and client response"]
```

### Step 1: Capture State Before and After the Event

Record the flow ID and active execution; state IDs before/after the event; fired event; variable name, scope, and tracked value; request payload and response; and which actions/hooks ran. Never log passwords, access tokens, sensitive payment details, or full execution tokens in insecure environments.

### Step 2: Inspect the Request Payload

In Network tools, confirm the field was transmitted. If not, fix HTML/JavaScript or form rendering before touching XML scopes.

### Step 3: Inspect the Model Immediately After Binding

Use a debugger or flow test to check the property right after Web Flow binds it. If unchanged, inspect model name, binder, JavaBean, and conversion errors.

### Step 4: Inspect After the Transition

If the model is intact before the transition yet wrong in the next state, check which scope holds the variable, whether the transition left the state, and whether any action overwrote it.

### Step 5: Inspect the Next Render

Look for `<set>`, `<evaluate result="...">`, `on-entry`, `on-render`, actions, and listeners that might instantiate a fresh object or reset properties.

### Step 6: Verify the Execution

Compare the form URL against `flowExecutionUrl` and confirm the request resumes the intended execution. If expired, restart or recover drafts through authorized workflows.

### Step 7: Check Subflow/View Boundaries

Across a subflow, inspect inputs, outputs, and outcomes. In JSP/JSF rendering, check the view resolver and the model name the template actually receives.

## 17. Complete Example: Fixing a Registration Flow Losing Data

### Broken Configuration

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="details">

    <view-state id="details" view="registration/details"
                model="draft">
        <var name="draft"
             class="com.example.RegistrationDraft"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <on-render>
            <evaluate expression="registrationService.newDraft()"
                      result="flowScope.draft"/>
        </on-render>
    </view-state>
</flow>
```

Two bugs exist: `draft` is declared inside `view-state` `details`, so it only lives in that screen's view scope; `on-render` in `review` creates a fresh draft in flow scope instead of reading the object bound on the first screen.

### Fixed Configuration

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="details">

    <var name="draft"
         class="com.example.RegistrationDraft"/>

    <view-state id="details" view="registration/details"
                model="draft">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
        </binder>
        <transition on="next" to="review"
                    bind="true" validate="true"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="edit" to="details"/>
        <transition on="confirm" to="submit"/>
    </view-state>

    <action-state id="submit">
        <evaluate expression="registrationService.submit(draft)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="registration/completed"/>
</flow>
```

The fix places `draft` in flow scope, removes draft recreation from `review`'s `on-render`, and passes the bound object into `submit`. In a real application, also define service outcomes, validators, exception handling, and transactions appropriately.

JSP must use the same model name:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="draft"
           action="${flowExecutionUrl}"
           method="post">
    <form:input path="fullName"/>
    <form:errors path="fullName"/>
    <form:input path="email"/>
    <form:errors path="email"/>
    <button type="submit" name="_eventId_next">Continue</button>
</form:form>
```

Here XML root declares `<var name="draft">`, `view-state` sets `model="draft"`, and JSP sets `modelAttribute="draft"`; properties `fullName`/`email` must exist on the JavaBean; and `action` uses `flowExecutionUrl` to resume the active execution.

## 18. Testing to Prevent Scope and Variable Name Bugs from Returning

A test suite must verify both **values** and **how long** those values persist.

| ID | Scenario | Expectation |
| --- | --- | --- |
| T1 | Start flow | Flow-scope draft is created once |
| T2 | Submit valid form | Properties bind onto the right model |
| T3 | Submit field excluded from binder | Field is not unexpectedly updated |
| T4 | Submit invalid data type | Field binding error recorded, not misread as lost scope |
| T5 | Validation fails | Already-bound draft is not reset when re-rendering errors |
| T6 | Transition to another `view-state` | Cross-step data remains in flow scope |
| T7 | View-scope-only data | Not assumed to survive leaving the state |
| T8 | Re-enter a `view-state` | View-local variables follow a fresh lifecycle |
| T9 | Event with `bind="false"` | Request fields do not update the model |
| T10 | Event with `validate="false"` | Binding can still run if `bind="true"` |
| T11 | Re-render same state | `on-render` does not reset the draft |
| T12 | Open flow launch URL | New execution does not inherit old draft unless restored |
| T13 | Resume via `flowExecutionUrl` | Same execution continues with intact data |
| T14 | Subflow completes | Parent receives declared outputs |
| T15 | Missing output | Parent detects broken contract |
| T16 | Two independent executions | No data leakage between executions |
| T17 | Expired execution | Prompts restart/recovery rather than using stale state |
| T18 | Browser refresh after confirm | Does not create duplicate registration |

Test pseudocode:

```text
startFlow("registration")
  -> assertState("details")
  -> assertFlowScope("draft.email", null)

submit("next", fullName="Lan", email="lan@example.com")
  -> assertState("review")
  -> assertFlowScope("draft.fullName", "Lan")
  -> assertFlowScope("draft.email", "lan@example.com")

submit("edit")
  -> assertState("details")
  -> assertFlowScope("draft.email", "lan@example.com")

submit("next", fullName="Lan", email="lan@example.com")
  -> assertState("review")

submit("confirm")
  -> assertState("completed")
  -> assertRegistrationCreatedExactlyOnce()
```

This is illustrative assertion pseudocode, not a directly runnable test API. Use Spring Web Flow test support to start flows, signal events, and inspect scopes, alongside mock services to verify invocation counts. Model binding/views and HTML action URLs require HTTP or browser tests to verify end-to-end wiring.

### Test to Catch `on-render` Overwrites

Create a draft, submit a field, trigger a validation failure, and assert the bound value remains on the model. Also assert how many times `newDraft()` was called. If the method executes on every render, the test catches the object replacement immediately.

### Test to Catch Mismatched Variable Names

Maintain a consistency check across your tests or integration fixtures covering `<var>`, `model`, `modelAttribute`, `path`, and JavaBean properties. A JSP rendering test catches `modelAttribute` mismatches before users hit them in the browser.

## 19. Quick Diagnostic Checklist

- [ ] Identify the exact state and event where data disappears.
- [ ] Verify the request actually transmitted the field.
- [ ] Cross-check `<var>`, `model`, `modelAttribute`, and expression names.
- [ ] Cross-check `path` against JavaBean properties/getters/setters.
- [ ] Verify the binder whitelist permits the property.
- [ ] Inspect binding/conversion errors before blaming scope loss.
- [ ] Pick scopes by lifetime: request, view, flow, conversation, or persistent storage.
- [ ] Check whether `<var>` is declared at the root flow or inside a `view-state`.
- [ ] Search for any `<set>`, `<evaluate result>`, `on-entry`, or `on-render` that might overwrite the object.
- [ ] Check `bind="false"` and `validate="false"` independently.
- [ ] Confirm forms/Ajax use the current execution's `flowExecutionUrl`.
- [ ] If crossing a subflow, inspect inputs, `end-state` outputs, and `currentEvent.attributes`.
- [ ] Do not rely on browser Back, cache, or shared session attributes to preserve drafts.
- [ ] Maintain tests for state transitions, navigating back, validation failures, Ajax, multiple tabs, and expired executions.
- [ ] Re-check authorization/input in services and guard writes with transactions and idempotency.

**Conclusion:** When data disappears in Spring Web Flow, trace **request → binding → model → scope → transition → render → execution**. Choose scopes based on actual data lifetimes; keep variable and property names consistent across XML, Java, and views; avoid re-creating drafts in render hooks; and pass only necessary data across state/subflow boundaries. Following these checkpoints isolates the exact cause while keeping multi-step flows predictable and easy to test.
