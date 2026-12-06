# Connecting Steps with Transitions

In **Spring Web Flow (SWF)**, a multi-screen journey is connected using **transitions**. When the user clicks Continue, Back, Confirm, or Cancel, the browser submits an **event**. Web Flow receives the event in the current state, finds a matching transition, and determines the next state. As a result, the application's navigation path is clearly declared instead of scattered across multiple controllers.

This lesson belongs to the **First Flow** chapter of the **SPRING_WEB_FLOW** module. We will connect the steps of a simple registration workflow: enter details → review → complete, while adding back and cancel branches. You will learn how to name events, declare transitions in XML, use transition actions to check conditions, define global transitions, handle events without changing state, and control browser history.

Examples are based on **Java 17 + Spring Framework 6.x + Spring Web Flow 3.x + Spring MVC**. XML snippets follow the Web Flow definition language; UI parts use HTML/Thymeleaf for illustration. For SWF 2.5/Spring 5 or SWF 4/Spring 7, match the schema/API of your version.

> **Scope:** This lesson focuses on connecting states with transitions. Business actions are illustrative examples; if a transition creates a real booking or payment, the service must still independently verify permissions, transactions, data state, and idempotency.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the relationship between **state**, **event**, **transition**, and **target state**.
2. Send events from HTML using named buttons, hidden fields, or links.
3. Write multiple transitions on a single state and understand why an event must be declared on the current state.
4. Distinguish **bind="false"** from **validate="false"**.
5. Invoke an action in a transition and keep the user on the current view when a condition fails.
6. Create transitions without a **to** attribute to handle events in place or update fragments via Ajax.
7. Declare **global-transitions** for shared events.
8. Navigate to **action-state**, **decision-state**, **subflow-state**, or **end-state**.
9. Choose an appropriate history policy when the user clicks Back.
10. Test happy paths, invalid events, validation errors, and failed business branches.

The desired outcome is a flow with a clear path:

~~~mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next
    enterDetails --> cancelled: cancel
    review --> enterDetails: back
    review --> completed: finish
    completed --> [*]
    cancelled --> [*]
~~~

## 2. How do state, event, and transition relate?

A flow is a state machine governing a journey. **State** indicates which step the user is on; **event** describes what the user or an action just requested; **transition** is the rule for responding to that event in that state.

| Component | Question to answer | Example |
| --- | --- | --- |
| State | Which step is the flow in? | **enterDetails**, **review** |
| Event | What just happened? | **next**, **back**, **cancel**, **finish** |
| Transition | What should happen on this event? | **on="next" to="review"** |
| Target state | Where does it go after the transition? | **review**, **completed** |

Example:

~~~xml
<view-state id="enterDetails">
    <transition on="next" to="review"/>
</view-state>
~~~

When the flow is in **enterDetails** and receives event **next**, Web Flow looks for a transition with **on="next"** and moves to state **review**. If the flow is in another state, this transition does not apply.

**A transition is not a redirect URL written in HTML.** HTML only submits an event; the server-side flow definition decides the target state. That is why a user cannot simply send a **to=completed** parameter to skip states that XML does not permit.

### 2.1. One state can have multiple transitions

An input screen typically offers multiple actions:

~~~xml
<view-state id="enterDetails">
    <transition on="next" to="review"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

Event **next** moves forward; event **cancel** terminates the current branch. Each transition needs a clear event ID. Do not place two transitions with the same event ID on the same state and expect the framework to guess your intent.

### 2.2. Target state must exist in the flow

The **to** values reference the ID of another state within the same flow definition:

~~~xml
<view-state id="review">
    <transition on="finish" to="completed"/>
</view-state>

<end-state id="completed"/>
~~~

If you mistype **to="complete"** when no state ID **complete** exists, the flow definition may fail to initialize or error when building/parsing the flow. Treat IDs as state-machine identifiers, not template names.

## 3. Sending events from views

Web Flow reads events from requests via special parameters. For HTML forms, the two common approaches are **named submit buttons** and **hidden event parameters**.

### 3.1. Named submit button — best when a form has multiple buttons

~~~html
<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="cancel"
            formnovalidate>
        Cancel
    </button>
</form>
~~~

When the user clicks Continue, the request includes a parameter named **_eventId_next**; Web Flow extracts the part after **_eventId_** as event ID **next**. If Cancel is clicked, the event ID is **cancel**.

This is easy to read when multiple buttons submit the same form, because only the clicked button submits its parameter.

### 3.2. Hidden event parameter — best when a form has a single event

~~~html
<form method="post" th:action="${flowExecutionUrl}">
    <input type="hidden" name="_eventId" value="next">
    <button type="submit">Continue</button>
</form>
~~~

Web Flow reads the value of **_eventId** as **next**. Use this style only when the form has one event; if there are multiple distinct buttons, named buttons are clearer.

### 3.3. Events from links

For navigation actions that do not require submitting a form, views can send events via links using the URL mechanism provided by Web Flow. Exact URL syntax depends on the view technology and integration. With Thymeleaf/Spring MVC, never stitch execution keys together in JavaScript; use the flow URL variable or integration helpers/tags appropriate to your setup to build valid requests.

### 3.4. Do not confuse event IDs with state IDs

| Request event | XML transition | Target state |
| --- | --- | --- |
| **_eventId_next** | **on="next"** | **review** |
| **_eventId_back** | **on="back"** | **enterDetails** |
| **_eventId_finish** | **on="finish"** | **completed** |
| **_eventId_cancel** | **on="cancel"** | **cancelled** |

The event name sent by the view must match **on**. The target state is specified by **to**. Renaming an event in HTML while forgetting to update XML causes the transition not to match.

## 4. Complete flow: enter → review → finish

We use a small registration flow with two view-states and two end-states. Each screen emits events to move forward or go back.

Create **src/main/resources/flows/signup/signup-flow.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="signup" class="com.example.signup.SignupDraft"/>

    <view-state id="enterDetails"
                view="signup/details"
                model="signup">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="signup/review" model="signup">
        <transition on="back" to="enterDetails" validate="false"/>
        <transition on="finish" to="completed"/>
    </view-state>

    <end-state id="completed" view="signup/completed"/>
    <end-state id="cancelled" view="signup/cancelled"/>
</flow>
~~~

The flow above reads like a map:

| Current state | Event | Target | Meaning |
| --- | --- | --- | --- |
| **enterDetails** | **next** | **review** | Accept input and proceed to review |
| **enterDetails** | **cancel** | **cancelled** | Cancel without binding the form |
| **review** | **back** | **enterDetails** | Return to edit |
| **review** | **finish** | **completed** | Complete the flow |

**enterDetails** is the first state declared in the flow. **signup** is the Java object created per flow execution; **model="signup"** lets the binder update the declared properties. Templates **signup/details** and **signup/review** are resolved via the view factory/ViewResolver.

### 4.1. Creating the Java model

~~~java
package com.example.signup;

import java.io.Serializable;

public class SignupDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

A JavaBean lets the binder update fields across postbacks. The flow variable isolates the object per execution; never place it in a mutable field of a singleton service or controller.

### 4.2. Templates emitting events

In **details.html**:

~~~html
<form method="post" th:action="${flowExecutionUrl}" th:object="${signup}">
    <label for="fullName">Full Name</label>
    <input id="fullName" type="text" th:field="*{fullName}">

    <label for="email">Email</label>
    <input id="email" type="email" th:field="*{email}">

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form>
~~~

In **review.html**:

~~~html
<p>Full Name: <span th:text="${signup.fullName}"></span></p>
<p>Email: <span th:text="${signup.email}"></span></p>

<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_finish">Finish</button>
</form>
~~~

**flowExecutionUrl** ensures requests resume the right active execution. When Spring Security has CSRF enabled, POST forms must include a valid token; Thymeleaf/Spring Security integration can inject the token via the request data value processor—inspect the rendered HTML to confirm.

### 4.3. How each transition executes

1. GET flow start URL: Web Flow creates an execution and enters **enterDetails**.
2. The user fills the form and submits **next**.
3. Web Flow binds allowed properties, runs validation if configured, and processes the **next** transition.
4. The flow enters **review**, rendering the data stored in **signup**.
5. If **back** is sent, the flow returns to **enterDetails**; if **finish** is sent, the flow terminates at **completed**.

This is a navigation flow. If **finish** needs to write to a database, add an appropriate action/service and finish only after the service confirms success.

## 5. Controlling binding and validation per transition

When a view-state has a **model** attribute, Web Flow binds form data into the model upon receiving a view event. After binding, the framework runs validation if the model/flow has a configured validator. If binding or validation fails, the current view is re-rendered for the user to correct.

The **bind** and **validate** attributes alter behavior per event:

| Transition setting | Binding | Validation | When to use |
| --- | --- | --- | --- |
| Default | Yes | Yes | Proceeding with newly entered data |
| `bind="false"` | No | No | Cancelling the form, discarding in-progress input |
| `validate="false"` | Yes | No | Going back while preserving edits made by the user |

### 5.1. Using bind=false for Cancel

~~~xml
<view-state id="enterDetails" model="signup">
    <transition on="next" to="review"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

The user can cancel even when required fields are missing. The transition neither binds postback data nor runs validation for that event.

### 5.2. Using validate=false for Back

~~~xml
<view-state id="review" model="signup">
    <transition on="back" to="enterDetails" validate="false"/>
    <transition on="finish" to="completed"/>
</view-state>
~~~

With the **back** event, data is bound to the model while validation is skipped. This helps when the user is on a later screen and wants to go back to fix an incomplete field. If **bind="false"** were used instead, recent form edits would not be saved into the model.

### 5.3. Matching behavior to button intent

- **Continue:** usually needs both binding and validation.
- **Back:** usually wants to preserve edits without requiring full validity; consider `validate="false"`.
- **Cancel:** usually does not need incomplete input; consider `bind="false"`.
- **Preview/recalculate:** may bind and validate a subset of fields, or use a dedicated validator.

Never use bind/validate as an authorization mechanism. They only govern the model lifecycle when handling view events.

## 6. Transition actions: checking conditions before leaving a view

A transition can contain one or more actions. Actions run before the transition leaves the current state. If an action returns an error outcome, Web Flow can **keep the user in the current view-state** to display messages.

For example, the user clicks Confirm; a service checks whether the registration email is still acceptable:

~~~xml
<view-state id="review" view="signup/review" model="signup">
    <transition on="back" to="enterDetails" validate="false"/>
    <transition on="finish" to="completed">
        <evaluate expression="signupActions.checkBeforeFinish(signup, messageContext)"/>
    </transition>
</view-state>
~~~

A POJO action can return a boolean:

~~~java
package com.example.signup;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;

@Component("signupActions")
public class SignupActions {
    public boolean checkBeforeFinish(
            SignupDraft signup, MessageContext messages) {
        if (signup.getEmail() == null ||
                !signup.getEmail().contains("@")) {
            messages.addMessage(new MessageBuilder()
                .error()
                .source("email")
                .defaultText("Invalid email; please go back and fix it.")
                .build());
            return false;
        }
        return true;
    }
}
~~~

When a Java method is invoked directly from a transition action:

- **true** allows the transition to proceed to the target state.
- **false** prevents the transition from leaving the view-state; the view re-renders and can display messages.
- If the method returns a String, values **success**, **yes**, or **true** allow the transition; other values prevent it.

This is a clean way to handle small event-scoped business checks. As logic grows complex, extract it into a service and keep the action as a thin adapter.

### 6.1. Transition action vs. action-state

| Aspect | Action inside transition | action-state |
| --- | --- | --- |
| Execution point | When an event occurs in the current state | A standalone state in the flow |
| Has its own view? | No | Not necessarily; it is a processing state |
| Result | Allows/blocks the current transition | Result event selects the next transition |
| Best for | Pre-exit validation before leaving a screen | Computing or calling services to decide the next step |

If you only need to check form conditions before advancing to review, a transition action fits well. If you need to query state, branch dynamically, or execute an independent workflow step, an `action-state` is usually clearer.

### 6.2. Never perform non-repeatable side effects without idempotency

A transition action can be invoked again due to retries, duplicate requests, or browser history. If an action charges money, creates bookings, deducts stock, or sends email, protect the operation in the service/database using transactions and idempotency. Never rely on a button appearing only once on screen.

## 7. Targetless transitions: handling events in place

Not every event needs to move to another state. A transition **without a `to` attribute** acts as an event handler: it executes actions and re-renders the current view or part of it.

For example, the user clicks Load More to paginate search results while staying in the search state:

~~~xml
<view-state id="search" view="catalog/search">
    <on-render>
        <evaluate expression="catalogService.find(searchCriteria)"
                  result="viewScope.results"/>
    </on-render>

    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()"/>
        <render fragments="resultsPanel"/>
    </transition>

    <transition on="previousPage">
        <evaluate expression="searchCriteria.previousPage()"/>
        <render fragments="resultsPanel"/>
    </transition>

    <transition on="select" to="review"/>
</view-state>
~~~

Both **nextPage** and **previousPage** have no target. They update criteria and request re-rendering the fragment with ID **resultsPanel**; the flow remains in **search**. The **select** event has a target, so it transitions to **review**.

### 7.1. Event handler vs. self-transition

| Configuration | Meaning |
| --- | --- |
| Transition with only **on="refresh"** | Handle the event inside the current state without changing state |
| **on="next" to="review"** | Move to a different state |
| **on="retry" to="search"** | Exit and re-enter the search state |

Targetless event handlers fit Ajax, pagination, or lightweight interactions on the same screen. If you need the full state-entry lifecycle to rerun, consider a transition with a target and review its effects on `viewScope`/`on-entry`/`on-render`.

### 7.2. Rendering fragments with Ajax

The **render** element references the ID of the view element to refresh:

~~~html
<section id="resultsPanel">
    <!-- results list -->
</section>
~~~

~~~xml
<transition on="nextPage">
    <evaluate expression="searchCriteria.nextPage()"/>
    <render fragments="resultsPanel"/>
</transition>
~~~

For this to work, the view factory and Ajax integration must support fragment rendering; merely adding `<render>` to XML does not automatically make requests Ajax. With Thymeleaf or another view technology, verify how the adapter detects Ajax requests and how templates render fragments.

## 8. Global transitions: events shared across views

If multiple view-states need to handle the same event, you can declare **global-transitions** at the flow level:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <global-transitions>
        <transition on="logout" to="logout"/>
        <transition on="help" to="help"/>
    </global-transitions>

    <view-state id="enterDetails" view="signup/details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="signup/review">
        <transition on="back" to="enterDetails"/>
    </view-state>

    <end-state id="logout"/>
    <end-state id="help"/>
</flow>
~~~

Global transitions are useful for shared menus or navigation events appearing across many screens. For example, a Logout button in the page layout can emit **logout** without duplicating that transition in every view-state.

### 8.1. When should you use local transitions?

If an event means different things in different states, declare local transitions:

- **cancel** on the input screen might end the entire flow.
- **cancel** on the service selection screen might return to search.
- **cancel** on the confirmation screen might return to editing.

Do not move an event into `global-transitions` merely because the event name is identical. Use global transitions only when the same action carries the same meaning and target across the whole flow.

### 8.2. Global transitions do not replace security

A **logout** event inside a flow does not replace Spring Security logout. It is purely state-machine navigation. If the application needs to clear authentication, invalidate sessions, delete cookies, or enforce logout policies, configure Spring Security accordingly and ensure the flow retains no sensitive data.

## 9. Connecting transitions to action-states and decision-states

Transitions do not only link one view-state to another. Targets can be processing states or termination points. When you need to call a service or branch on a result, separate that step into an **action-state** or **decision-state**.

### 9.1. Action-state: letting action outcomes pick the next step

For example, after the user enters details, the system checks eligibility:

~~~xml
<view-state id="enterDetails" view="signup/details" model="signup">
    <transition on="next" to="checkEligibility"/>
</view-state>

<action-state id="checkEligibility">
    <evaluate expression="signupPolicy.isEligible(signup)"/>
    <transition on="yes" to="review"/>
    <transition on="no" to="notEligible"/>
</action-state>

<view-state id="review" view="signup/review"/>
<view-state id="notEligible" view="signup/not-eligible"/>
~~~

The action returns a boolean; Web Flow maps **true** to event **yes** and **false** to event **no**. For methods returning a String, that String becomes the event ID, such as **approved** or **rejected**. From the action-state, the flow picks the transition matching the outcome.

Common outcome mappings:

| Action return type | Event ID |
| --- | --- |
| String | The returned string itself |
| Boolean true/false | **yes** / **no** |
| Enum | The enum name |
| Other types | **success** |

### 9.2. Decision-state: conditional branching

If you only need an if/else check, a decision-state is often more concise:

~~~xml
<decision-state id="routeByType">
    <if test="signup.businessAccount"
        then="businessReview"
        else="personalReview"/>
</decision-state>
~~~

The flow can route to a decision-state from a transition:

~~~xml
<view-state id="enterDetails" view="signup/details" model="signup">
    <transition on="next" to="routeByType"/>
</view-state>
~~~

A decision-state does not wait for a button event; it evaluates a condition and chooses the target. Use `action-state` when invoking an operation with outcomes; use `decision-state` for simple routing logic.

### 9.3. Choosing the right target state type

| Target | When to use | Next transition driven by |
| --- | --- | --- |
| view-state | Need to display a screen | User-submitted event |
| action-state | Need to run an action | Action outcome event |
| decision-state | Need conditional branching | if/else expression |
| subflow-state | Invoke a child flow | Subflow outcome |
| end-state | Finish the flow | No further steps in that flow |

Name states after their action or responsibility, such as **checkEligibility**, **loadQuote**, or **commitBooking**. Clear names let you read the flow diagram without opening every Java method.

## 10. Connecting to a subflow-state

When part of a workflow is reusable, a parent flow can invoke a child flow via **subflow-state**. Transitions on a subflow-state are typically chosen by the outcome returned when the child flow reaches an end-state.

Example of a parent flow calling an address collection flow:

~~~xml
<view-state id="enterDetails" view="signup/details">
    <transition on="next" to="collectAddress"/>
</view-state>

<subflow-state id="collectAddress" subflow="address">
    <input name="customerName" value="signup.fullName"/>
    <transition on="completed" to="review"/>
    <transition on="cancelled" to="enterDetails"/>
</subflow-state>

<view-state id="review" view="signup/review"/>
~~~

The child flow can terminate at end-states with IDs **completed** or **cancelled**. That outcome becomes the event used by the parent flow to select its transition. Input/output contracts should be clearly defined; the example passes the customer name into the child flow, though it does not yet show outputs.

**Do not confuse a parent state ID with a child flow outcome.** The **on="completed"** transition inside `subflow-state` reacts to the outcome returned by the child flow; it is not an event from an HTML button in the parent flow.

## 11. Browser history and transition history policies

By default, when a flow moves from one view-state to another, the user can use the browser's Back button to revisit the previous view as long as history/snapshots remain available. You can adjust this behavior per transition using the **history** attribute.

| Value | Effect |
| --- | --- |
| Default | Allows returning to the prior view via flow history |
| **history="discard"** | Disallows returning to the view just left |
| **history="invalidate"** | Disallows returning to that view and all previously displayed views |

### 11.1. Discard history

~~~xml
<view-state id="review" view="signup/review">
    <transition on="cancel"
                to="cancelled"
                history="discard"/>
</view-state>
~~~

This example removes the review view from backtracking under the transition's policy. It fits steps where going back no longer makes sense.

### 11.2. Invalidate history

~~~xml
<view-state id="review" view="signup/review">
    <transition on="confirm"
                to="completed"
                history="invalidate"/>
</view-state>
~~~

Invalidate prevents returning to the current view as well as all earlier views. Consider it after a final confirmation step, keeping in mind that **history policy is neither transaction rollback nor data security**. Once a booking has committed, the service must still block re-confirmation and handle duplicate requests.

### 11.3. Browser Back button vs. back event

- The **Back** button inside the form sends the **back** event and executes the declared XML transition.
- The **browser Back button** navigates according to browser history and flow snapshots.
- The two behaviors can differ; test both explicitly.

Never assume historical URLs remain valid indefinitely. Session timeouts, snapshot limits, or completed executions can render old URLs unusable.

## 12. Processing order of a view event

When a view-state with a model receives an event, the general processing pipeline looks like this:

~~~mermaid
flowchart TD
    A["HTTP request with event ID"] --> B["Web Flow identifies current state"]
    B --> C["Find transition matching event"]
    C --> D{"Does transition have bind=false?"}
    D -->|"No"| E["Bind request values into model"]
    D -->|"Yes"| H["Skip binding and validation"]
    E --> F{"Is validation enabled?"}
    F -->|"Yes"| G["Run validation"]
    F -->|"No"| I["Skip validation"]
    G --> J{"Any binding/validation errors?"}
    J -->|"Yes"| K["Re-render current view"]
    J -->|"No"| L["Run transition actions"]
    I --> L
    H --> L
    L --> M{"Do actions allow transition?"}
    M -->|"No"| K
    M -->|"Yes"| N{"Is there a target state?"}
    N -->|"Yes"| O["Exit state and enter target"]
    N -->|"No"| P["Stay in state, re-render view/fragment"]
~~~

This is a general mental model of the lifecycle, not a replacement for specifics of each view technology or custom action. Key points to remember:

1. The event must be decoded and matched to a transition on the current state.
2. If the transition permits binding, request values are bound to the model.
3. Validation executes if enabled and a matching validator is configured.
4. Transition actions can prevent leaving the state by returning a failure outcome.
5. With a target, the flow switches states; without a target, the event is handled in the current view.

### 12.1. Binding errors vs. transition errors

If the user types letters into a numeric property, binding/conversion fails before the transition runs. The current view re-renders with errors. By contrast, if the event has no matching transition, that is an event/state definition issue rather than a conversion error.

### 12.2. Action errors vs. validation errors

Validation checks the model before advancing; a transition action can call a service or check an extra business rule. If the service reports no seats left, the action can add a message and return `false` to keep the user on the current view. Never turn every technical exception into a validation error; classify errors appropriately for recovery.

## 13. Common mistakes when connecting steps

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| Clicking Continue stays on view | Event name does not match `on` attribute | Compare button name with transition |
| Flow reports no matching transition | Event sent in a state that does not declare it | Check current state and its child transitions |
| Flow fails to initialize | `to` attribute points to wrong state ID or invalid XML | Check IDs, schema, and startup logs |
| Clicking Cancel still reports missing fields | Transition lacks `bind=false` or button blocked by HTML validation | Check binder, `bind`, and `formnovalidate` |
| Going back loses entered data | Transition uses `bind=false` or view doesn't bind the same model | Check model, flow variable, and `bind` |
| Going back still triggers validation errors | Transition lacks `validate=false` | Check `validate` and validator |
| Action returns `false` yet flow advances | Method does not return a type/value Web Flow interprets as blocking | Check method signature and actual return value |
| Action returns String not matching transition | Outcome has no corresponding transition | Check String/enum outcome mapping |
| Global event fails to fire | `global-transitions` missing or wrong target | Check flow-level definition |
| Ajax event reloads the whole page | Request not recognized as Ajax or view factory lacks fragment support | Check Ajax handler and fragment ID |
| Browser Back returns to confirmed step | History policy still permits backtracking | Check `history` discard/invalidate |
| Old button event submitted in new state | Tab/history holding stale URL or snapshot | Check execution URL and repository |
| Finish event runs multiple times | Non-idempotent side effect | Check service/database |
| Validation fails but no message appears | View does not render `MessageContext`/`BindingResult` | Check message source and template |

### 13.1. Step-by-step diagnosis order

When a transition fails to run, check in this order:

1. **Current state:** which state is the flow actually in? Do not judge only by the screen, since two states can share a template.
2. **Submitted event:** does the request include parameters like `_eventId_next` or `_eventId`?
3. **Transition matching:** does the current state define a transition with that exact event ID?
4. **Binding/validation:** did model binding or validation fail and re-render the view?
5. **Transition action:** did an action return `false` or an outcome preventing state exit?
6. **Target:** does the target state ID exist and match in spelling?
7. **Render:** did the flow enter the target state, only for the view resolver to miss the template?

If logs show the state changed while the UI still errors, focus on view resolution. If the state did not change, inspect events, binding, validation, and actions first.

### 13.2. Never use event names as business data

Event IDs should be stable identifiers like **next**, **back**, **confirm**, and **cancel**. Never accept an arbitrary user-supplied string as an event ID or target state name. These values form the navigation protocol between views and flow definitions, not free-form input data.

## 14. Testing transitions with Spring Web Flow

Spring Web Flow provides test support classes for XML flows, such as **AbstractXmlFlowExecutionTests**. You can assert the current state after launching the flow and after signaling events, while registering stubs/mocks for beans called by the flow.

### 14.1. Testing flow startup

A test class can point to the flow file under test:

~~~java
public class SignupFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
            "src/main/resources/flows/signup/signup-flow.xml");
    }

    public void testStartFlow() {
        MockExternalContext context = new MockExternalContext();
        startFlow(context);

        assertCurrentStateEquals("enterDetails");
    }
}
~~~

This is a test skeleton using Web Flow's testing API. Add imports, test runner setup, and build configuration appropriate to your version. If the flow references external action beans, override **configureFlowBuilderContext** to register stubs/mocks for those beans.

### 14.2. Testing event handling

Event tests can set the state under test, prepare the model in flow scope, signal an event via `MockExternalContext`, and assert the target state:

~~~java
public void testBackFromReview() {
    setCurrentState("review");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("back");
    resumeFlow(context);

    assertCurrentStateEquals("enterDetails");
}

public void testFinishFromReview() {
    setCurrentState("review");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("finish");
    resumeFlow(context);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("completed");
}
~~~

These test methods assume the test harness initialized the execution and required flow variables. For transitions involving model binding or required fields, supply the matching request parameters and model fixtures; otherwise the test may fail during binding before the transition executes.

### 14.3. Path test matrix

| ID | Initial state | Event | Result to verify |
| --- | --- | --- | --- |
| TR01 | Not started | Start flow | Enters initial state |
| TR02 | enterDetails | next | Moves to review |
| TR03 | enterDetails | cancel | Ends at cancelled |
| TR04 | review | back | Returns to enterDetails |
| TR05 | review | finish | Ends at completed |
| TR06 | enterDetails | finish | Does not skip review |
| TR07 | enterDetails | Undeclared event | Does not transition unexpectedly |
| TR08 | enterDetails | next with missing field | Binding/validation keeps view if field required |
| TR09 | enterDetails | cancel on incomplete form | Cancel succeeds when bind=false |
| TR10 | review | back with invalid model | Returns cleanly when validate=false |
| TR11 | review | finish, transition action returns true | Allowed to reach completed |
| TR12 | review | finish, transition action returns false | Stays in review with message |
| TR13 | search | nextPage | Stays in search, updates fragment |
| TR14 | Multiple view-states | logout | Global transition executes properly |
| TR15 | checkEligibility | Outcome yes | Routes to yes branch |
| TR16 | checkEligibility | Outcome no | Routes to no branch |
| TR17 | collectAddress | Subflow completed | Parent flow moves to review |
| TR18 | review | Browser Back after invalidate | Cannot backtrack into invalidated history |
| TR19 | review | Two rapid confirm requests | Service does not create duplicate business records |
| TR20 | Any state | Invalid target ID in XML | Flow definition test catches the error |

### 14.4. Flow tests do not replace HTTP integration tests

Flow tests verify the state machine and event handling. To confirm HTML actually submits the right events, add MVC/HTTP integration tests:

- GET the start URL and confirm the first page renders.
- Verify the form action points to the right execution URL.
- Verify named buttons generate the right event parameters.
- POST through the CSRF filter if Spring Security is enabled.
- Verify redirects/renders and real error messages.
- Test browser Back, refresh, and expired execution keys.

## 15. Hands-on exercises

### Exercise A — add a back branch

A flow has two states **enterDetails** and **review**. Add a Back button in the review template, emit event **back**, and declare a transition to `enterDetails`. Verify edited data is preserved and validation does not block going back.

**Done when:** event and target match, model keeps data, and tests verify the state returns.

### Exercise B — add a cancel branch

Add a Cancel button on the input screen. Declare a transition to end-state `cancelled` with `bind="false"`. Test cancelling when all fields are empty.

**Done when:** the cancel request is not blocked by required binding/validation.

### Exercise C — check a condition before finishing

Add a transition action for the `finish` event. If the email is invalid, record an error in `MessageContext` and return `false`; if valid, return `true`.

**Done when:** a failing action keeps the user on `review`; only a succeeding action transitions to `completed`.

### Exercise D — use an action-state for branching

Add a `checkEligibility` state. Have the action return `true`/`false` based on account type and declare `yes`/`no` transitions to two different views. Test both cases.

**Done when:** tests prove the action outcome determines the target.

### Exercise E — add a global transition

Add a Logout menu item across views and a global `logout` transition. Integrate real Spring Security logout if authentication is enabled; do not merely end the flow and treat the user as logged out.

**Done when:** the event is accepted from multiple views and the security session is handled per policy.

### Exercise F — add an Ajax event handler

In a search view, add a Load More button. A targetless transition calls `nextPage` and renders the results fragment. Test with an Ajax request and verify the state stays unchanged.

**Done when:** only the results area updates and the flow remains in `search`.

### Exercise G — control browser history

Add `history="discard"` to the cancel branch and `history="invalidate"` to the final confirmation branch. Test browser Back and note the difference.

**Done when:** you understand that history policies only control flow backtracking, not database rollback.

## 16. Pre-completion checklist

- [ ] Each view-state has a clear list of supported events.
- [ ] Event names in forms match transition `on` attributes.
- [ ] Every target state exists with the exact ID.
- [ ] Continue buttons bind/validate required data.
- [ ] Back buttons preserve data without forcing validation when intended.
- [ ] Cancel buttons are not blocked by binding/validation on incomplete forms.
- [ ] Transition actions handle error outcomes clearly and record appropriate messages.
- [ ] Actions with side effects are protected by transactions and idempotency.
- [ ] Targetless event handlers are used only when staying in the same state is intended.
- [ ] Fragment IDs match templates and Ajax integration is configured.
- [ ] Global transitions contain only truly shared behavior.
- [ ] Action-state and decision-state are chosen for their proper purposes.
- [ ] Subflow outcomes match parent flow transitions.
- [ ] History policies match which steps may be revisited.
- [ ] Every event, error branch, and target state has been tested.
- [ ] Real HTTP requests, CSRF, and browser history have been tested.

## 17. Self-check questions

**1. How do events and transitions differ?** An event is the signal sent to the flow; a transition is the rule in the current state responding to that signal.

**2. Why can the same `next` event work in one state and fail in another?** Because transitions are declared per state; an event only matches transitions available in the current state.

**3. How does `bind=false` differ from `validate=false`?** `bind=false` skips both binding and validation; `validate=false` still binds data while skipping validation.

**4. What happens when a transition action returns `false`?** The transition is blocked and the current view-state re-renders to show messages or let the user retry.

**5. When is a transition without `to` used?** When you want to handle an event and re-render the current view or a fragment without changing state.

**6. What events fit global transitions?** Events with the same meaning and target across many views, such as a shared menu action.

**7. How does an `action-state` differ from a `decision-state`?** An `action-state` executes an action and transitions by its outcome; a `decision-state` evaluates an if/else condition to pick a target.

**8. What drives transitions out of a `subflow-state`?** The outcome returned by the child flow when it terminates.

**9. Does `history=invalidate` delete database records?** No. It only invalidates the ability to backtrack through views in flow history.

**10. Does PRG guarantee an action never runs twice?** No. The service/database still needs idempotency and transactions for duplicate or concurrent requests.

## 18. References

1. [Spring Web Flow 3.0.2 Reference Guide — Defining Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — flows, view-states, transitions, and end-states.
2. [Spring Web Flow 3.0.2 Reference Guide — Binding and Validation](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — model binding, bind/validate, binders, and validation lifecycle.
3. [Spring Web Flow 3.0.2 Reference Guide — Defining View Transitions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — transition actions, global transitions, event handlers, and fragment rendering.
4. [Spring Web Flow 3.0.2 Reference Guide — Executing Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — action-states, decision-states, and action outcome mapping.
5. [Spring Web Flow 3.0.2 Reference Guide — View Backtracking](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — history discard and invalidate.
6. [Spring Web Flow 3.0.2 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — `AbstractXmlFlowExecutionTests` and testing event handling.

**Key takeaway:** Transitions connect states by mapping **current event → action/target state**. Choosing the right event submission mechanism, binding/validation flags, and action outcomes keeps the flow on the intended path; event handlers, global transitions, action-states, decision-states, and subflows extend navigation capability. When a flow triggers side effects, history policies and transitions only direct the journey; the service and database must still guard business correctness.
