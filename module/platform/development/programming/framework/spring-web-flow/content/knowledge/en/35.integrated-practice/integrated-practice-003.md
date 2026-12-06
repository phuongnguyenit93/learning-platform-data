# Data Editing with a Review Step and Cancellation Branch in Spring Web Flow

A **user profile editing** feature typically has three deceptively simple requirements: allowing new information to be entered, displaying a review summary before saving, and allowing **all unconfirmed changes to be cancelled**. If you update the database every time the user leaves a form, the *Cancel* button loses its true meaning. If you scatter logic across multiple controllers and manually managed session attributes, navigating back from the review page can easily lose data or accidentally overwrite changes from another session.

In **Spring Web Flow (SWF)**, you can express that journey using `view-state`s, events, and transitions; keep the **edit draft** in `flowScope`; use an `action-state` exclusively to persist data after user confirmation; and define separate `end-state`s for completion and cancellation. This **Integrated Practice** exercise combines form binding, validation, scope/session management, Spring MVC integration, testing, and error recovery.

The goal of this exercise is to build a flow with a clear contract:

- **Editing** only modifies the flow's draft, without updating persisted data.
- **Reviewing** displays the exact values the user just entered, without automatically saving data.
- **Going back** allows further edits without losing the draft.
- **Cancelling** from either the edit or review screen ends the flow without invoking the save action.
- **Confirming** invokes the service to re-verify permissions and data version, and then commits the transaction.
- **Conflicts or errors** are handled distinctly from an intentional cancellation outcome.

## 1. Requirements Analysis and Defining Data Boundaries

We build a feature to edit the contact details of a **logged-in user**: full name (`fullName`) and phone number (`phoneNumber`). This is a training example; specific fields and validation rules can be adapted for a real application.

| State | What the User Sees | Is Data Written to the Database? |
|---|---|---|
| `editProfile` | Form with initial values or edited draft | No |
| `reviewProfile` | Summary of values about to be saved | No |
| `saveProfile` | Action that validates and saves data | **Yes, if conditions are valid** |
| `conflictProfile` | Notice that data was modified elsewhere | Does not overwrite newer data |
| `completed` | Update success message | Save step already completed |
| `cancelled` | Cancellation notice | Draft is not saved |

**The most important rule:** a successful binding is not a persist operation. The `ProfileDraft` in `flowScope` must be independent of any JPA-managed entity. If you place a managed entity directly into the flow and modify its fields, a transaction could inadvertently flush changes to the DB before the user clicks *Confirm*.

### 1.1. Journey Diagram

~~~mermaid
flowchart TD
    A["GET /profileEdit: start flow"] --> B["on-start: load ProfileDraft"]
    B --> C["editProfile (view-state)"]
    C -->|"review: binding/validation OK"| D["reviewProfile (view-state)"]
    C -->|"validation error"| C
    C -->|"cancel; skip binding"| X(["cancelled (end-state)"])
    D -->|"back"| C
    D -->|"cancel"| X
    D -->|"confirm"| E["saveProfile (action-state)"]
    E -->|"saved"| S(["completed (end-state)"])
    E -->|"invalid"| C
    E -->|"conflict"| F["conflictProfile (view-state)"]
    F -->|"cancel"| X
~~~

The flow can be extended with a dedicated infrastructure error branch, but you should not turn every exception into an `invalid` or `conflict` business event. If the system cannot tell whether a transaction committed, do not automatically re-invoke the save action.

### 1.2. Event Table

| Current State | Event | Target State | Condition |
|---|---|---|---|
| `editProfile` | `review` | `reviewProfile` | Binding and validation succeed |
| `editProfile` | `cancel` | `cancelled` | Skips binding so partially entered forms can still cancel |
| `reviewProfile` | `back` | `editProfile` | Does not perform save |
| `reviewProfile` | `cancel` | `cancelled` | Does not perform save |
| `reviewProfile` | `confirm` | `saveProfile` | Fires event only; service must still check permissions and data |
| `saveProfile` | `saved` | `completed` | Service committed successfully |
| `saveProfile` | `invalid` | `editProfile` | Data invalid at final check |
| `saveProfile` | `conflict` | `conflictProfile` | Database record version has changed |
| `conflictProfile` | `cancel` | `cancelled` | Discards stale draft, allowing a fresh flow to start elsewhere |

In SWF, `review`, `back`, `cancel`, and `confirm` are **event IDs** submitted by the UI. Meanwhile, `saved`, `invalid`, and `conflict` are **outcome events** returned by the action. Both groups can be referenced via a transition's `on` attribute, though their origin and meaning differ.

## 2. Model Design: Draft Independent of Managed Entities

Create a DTO containing only the fields needed for editing plus a version field for conflict detection. The Java snippet below illustrates the idea; getters/setters are required for Spring Form binding to work.

~~~java
package com.example.profile;

import java.io.Serializable;

public class ProfileDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String phoneNumber;

    // Populated by the server when loading the draft; not client-bindable.
    private Long originalVersion;

    public ProfileDraft() {
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getPhoneNumber() {
        return phoneNumber;
    }

    public void setPhoneNumber(String phoneNumber) {
        this.phoneNumber = phoneNumber;
    }

    public Long getOriginalVersion() {
        return originalVersion;
    }

    public void setOriginalVersion(Long originalVersion) {
        this.originalVersion = originalVersion;
    }
}
~~~

At the start of the flow, the service creates `ProfileDraft` **by copying** the necessary fields from the currently logged-in account's stored record. Keep `originalVersion` as server-managed data for optimistic locking checks. Do not put `userId` into the form and never trust a client-supplied `ownerId`.

The example assumes these Spring beans exist:

| Bean | Contract |
|---|---|
| `profileDraftService` | `loadForCurrentUser()` reads the current profile and creates an independent `ProfileDraft` |
| `profileSaveAction` | Java Action accepting `RequestContext`, calls the save service, and returns an explicit outcome |
| `profileService` | `saveForCurrentUser(ProfileDraft)` verifies ownership, validation, version, and transaction |

When using JPA, the service layer can load a fresh entity inside the transaction at `confirm` time, compare versions, and update only allowed fields; avoid keeping an attached entity in `flowScope` across multiple HTTP requests.

## 3. Complete Flow XML Declaration

Place the flow definition at the sample path `/WEB-INF/flows/profile-edit/profile-edit-flow.xml` and register flow ID `profileEdit`. This example uses Spring Web Flow 2 XML style; use compatible framework and web library versions when deploying.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Initialize a draft independent from JPA-managed entities. -->
    <on-start>
        <evaluate expression="profileDraftService.loadForCurrentUser()"
                  result="flowScope.profileDraft" />
    </on-start>

    <!-- User edits and only binds the two allowed properties. -->
    <view-state id="editProfile"
                view="profile/edit"
                model="profileDraft">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="phoneNumber" />
        </binder>

        <transition on="review" to="reviewProfile"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <!-- Read-only display: no re-binding, no save service call. -->
    <view-state id="reviewProfile" view="profile/review">
        <transition on="back" to="editProfile"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
        <transition on="confirm" to="saveProfile"
                    bind="false" validate="false" />
    </view-state>

    <!-- Only this state performs durable changes. -->
    <action-state id="saveProfile">
        <evaluate expression="profileSaveAction.execute(flowRequestContext)" />
        <transition on="saved" to="completed" />
        <transition on="invalid" to="editProfile" />
        <transition on="conflict" to="conflictProfile" />
    </action-state>

    <view-state id="conflictProfile" view="profile/conflict">
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="completed" view="profile/completed" />
    <end-state id="cancelled" view="profile/cancelled" />
</flow>
~~~

These views can be JSPs resolved to `/WEB-INF/views/profile/edit.jsp`, `review.jsp`, `conflict.jsp`, `completed.jsp`, and `cancelled.jsp` if the application configures an `InternalResourceViewResolver` with the appropriate prefix/suffix. The beans `profileDraftService` and `profileSaveAction` must be available in the context so the flow can resolve them.

### 3.1. Why Use `<on-start>` Instead of an Entity Stored in Session?

`<on-start>` runs when the flow execution starts and places the DTO into `flowScope`. This value persists across both `view-state`s within the same flow session. It does **not** automatically become persisted database state; only the `saveProfile` action is responsible for writing.

This is also why you should not reload the draft from the database **every time `editProfile` is entered**. If the user goes back from the review page, reloading would wipe out their unsaved edits. When starting a completely fresh edit attempt after a conflict, start a new flow execution or provide an explicitly designed reload action.

### 3.2. Why Use `<binder>`?

`<binder>` inside a `view-state` restricts which properties are accepted from the request. In this example, only `fullName` and `phoneNumber` can be bound from the form. The `originalVersion` field is omitted because it is server-managed.

Restricting binding reduces **mass assignment** risk, though you must still perform validation and business checks in the service. Never treat omitting a field from HTML as a security control: a client can add extra fields to the HTTP request directly.

### 3.3. When Is a Validator Needed?

`validate="true"` triggers validation using SWF's mechanism, **it does not invent validation rules on its own**. The project must configure a validator compatible with the model, for example enforcing:

- `fullName` is non-empty after trimming and at most 80 characters.
- `phoneNumber` does not exceed the maximum length and contains only accepted characters.
- If rules depend on product policy, the service re-validates before saving.

You can use a Spring validator or Bean Validation matching your version and configuration. For implementations using a `profileDraftValidator` bean and SWF's validation conventions/hooks, verify the exact method signatures and registration requirements for your version. Never assume `validate="true"` alone makes input safe.

## 4. Input Page: Sending the Review or Cancel Event

JSP example using Spring Form tags:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h2>Edit Contact Information</h2>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="profileDraft">

    <label for="fullName">Full Name</label>
    <form:input path="fullName" id="fullName" />
    <form:errors path="fullName" cssClass="error" />

    <label for="phoneNumber">Phone Number</label>
    <form:input path="phoneNumber" id="phoneNumber" />
    <form:errors path="phoneNumber" cssClass="error" />

    <button type="submit" name="_eventId_review">
        Review
    </button>

    <button type="submit" name="_eventId_cancel" formnovalidate>
        Cancel
    </button>
</form:form>
~~~

`${flowExecutionUrl}` is the execution URL provided to the view by SWF; this URL ensures the request returns to **the exact flow execution**. Do not replace it with a static `/profileEdit` path while continuing a flow.

The `_eventId_review` button emits the `review` event. SWF binds the two allowed properties onto `profileDraft` and runs validation. If the data is invalid, it keeps the user on the input view and displays error messages.

The `_eventId_cancel` button emits the `cancel` event; its transition sets `bind="false"` and `validate="false"` so the user can cancel even if they just cleared their full name or entered invalid values. `formnovalidate` only bypasses **HTML5 browser validation** on the client; it does not replace server-side transition configuration.

If your application uses Spring Security CSRF protection, include a valid CSRF token in POST requests per your configuration; the form above focuses on demonstrating SWF form binding and events.

## 5. Review Page: Disallowing Implicit Updates

In the `reviewProfile` state, the UI displays the values currently stored in `flowScope.profileDraft`, i.e., the draft that just passed binding. JSP example using JSTL to escape values during rendering:

~~~jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h2>Review Before Saving</h2>

<p>Full Name: <c:out value="${profileDraft.fullName}" /></p>
<p>Phone Number: <c:out value="${profileDraft.phoneNumber}" /></p>

<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Keep Editing</button>
    <button type="submit" name="_eventId_confirm">Confirm Save</button>
    <button type="submit" name="_eventId_cancel">Cancel Changes</button>
</form>
~~~

In a real JSP, `${profileDraft.fullName}` and `${profileDraft.phoneNumber}` are EL expressions reading from `profileDraft`, and `${flowExecutionUrl}` is the execution URL rendered by SWF. `<c:out>` escapes HTML output to reduce the risk of user data executing as markup/script when rendered. If using another view technology (such as Thymeleaf), apply its corresponding escaping mechanism.

To prevent the review page from mutating the model when the user clicks a button, all three transitions set `bind="false"`. This also stops a client from submitting a new `fullName` field directly inside the `confirm` request to bypass the review step. Nonetheless, **the service must still re-validate** data and permissions when handling confirmation.

### 5.1. Clicking Back Preserves Values

When `reviewProfile` emits the `back` event, the flow transitions back to `editProfile` with the same `profileDraft` in `flowScope`. Spring Form renders the fields from the current model; there is no need to copy data between controllers or re-read from the database.

If you want a *Restore Original Values* button, that is **a separate event and rule**, such as a service action reloading data in a controlled manner. Do not conflate *Back* with *Restore* or *Cancel*.

### 5.2. Cancel Differs from Back

- **Back (`back`):** keeps the execution active, retains the draft, and allows continued editing.
- **Cancel (`cancel`):** transitions to `end-state cancelled`, discarding this edit session's draft.
- **Confirm (`confirm`):** transitions to the save action; succeeds only when the service returns a definite outcome.

The `cancelled` page should only report that the unsaved draft was discarded. If a business write had already committed in an earlier step, ending the flow cannot **roll back** that operation. That is why this design intentionally performs no data writes before `confirm`.

## 6. Save Action: Checking Permissions and Conflicts Before Commit

At the final step, the Java action reads `ProfileDraft` from flow scope and calls the service. The service must operate on the **currently authenticated user**, never inferring authorization from a hidden form field.

~~~java
package com.example.profile;

import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class ProfileSaveAction implements Action {

    private final ProfileService profileService;

    public ProfileSaveAction(ProfileService profileService) {
        this.profileService = profileService;
    }

    @Override
    public Event execute(RequestContext context) {
        ProfileDraft draft =
            (ProfileDraft) context.getFlowScope().get("profileDraft");

        if (draft == null) {
            context.getFlashScope().put(
                "profileError", "Draft to save was not found.");
            return new Event(this, "invalid");
        }

        ProfileSaveOutcome outcome =
            profileService.saveForCurrentUser(draft);

        switch (outcome) {
            case SAVED:
                return new Event(this, "saved");
            case CONFLICT:
                return new Event(this, "conflict");
            case INVALID:
                context.getFlashScope().put(
                    "profileError", "Data is no longer valid.");
                return new Event(this, "invalid");
            default:
                throw new IllegalStateException(
                    "Unsupported profile save outcome.");
        }
    }
}
~~~

`ProfileService` and the `ProfileSaveOutcome` enum (containing `SAVED`, `CONFLICT`, and `INVALID`) are application-defined components. The example illustrates how to **normalize business outcomes**, rather than depicting the full service/repository layers of a production system.

The service layer must perform at minimum:

1. Obtain the current account identity from a trusted security context.
2. Verify that the user has permission to update the target profile.
3. Re-validate `ProfileDraft` at save time.
4. Read the persisted record inside a transaction and compare `originalVersion` against the current version (or use an equivalent optimistic locking mechanism).
5. Update only `fullName`, `phoneNumber`, and permitted fields; commit consistently.
6. Return `SAVED` when the operation is **known** to have succeeded; return `CONFLICT` or `INVALID` when the corresponding condition is definitively established.

A system error, timeout, or service exception **does not automatically become** an `invalid` or `conflict` outcome. Dedicated exception handling is required; if it is unknown whether the write completed, never blindly retry the save action without idempotency or status verification from a trusted source.

### 6.1. Optimistic Locking Prevents Overwriting Newer Data

Suppose the initial version is `7`. User A opens the flow and holds `originalVersion=7`, then user B/another window updates the profile, advancing the record to version `8`. When A confirms, the service must detect that the draft based on version `7` is stale and return `CONFLICT` instead of overwriting newer changes.

The `conflictProfile` screen explains that the data changed elsewhere and advises the user to end the stale edit session and reopen the edit feature to load fresh data. Never allow infinite blind re-confirmations of a conflicted draft without an explicit reconciliation or reload step.

### 6.2. Cancelling Is Not Rolling Back a Committed Transaction

Because `profileService.saveForCurrentUser(...)` was never called, the `cancelled` branch simply terminates the flow execution; **no database rollback command is needed** to discard a draft living in flow scope.

Conversely, if poorly designed so the DB is updated on `transition on="review"`, a subsequent `cancel` will not automatically undo it. Transactions normally wrap a single server-side operation and cannot safely stay open while a user pauses on a review page.

## 7. Registering the Flow in a Spring MVC Application

A Spring MVC application uses `DispatcherServlet` to receive requests. When integrating SWF, `FlowHandlerMapping` resolves the matching flow by path, `FlowHandlerAdapter` dispatches the request to `FlowExecutor`, and the engine manages states, transitions, and flow sessions.

Abbreviated XML configuration example (placed inside an MVC/Web Flow context with the proper namespaces):

~~~xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="profileEdit"
                           path="/WEB-INF/flows/profile-edit/profile-edit-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

This snippet is an **excerpt**, assuming `flowBuilderServices`, the view factory, `ViewResolver`, and servlet mappings are already declared. The illustrative browser path `GET /profileEdit` only matches when the context path, servlet mapping, and handler mapping align.

Example of a continuation POST form request:

~~~http
POST /profileEdit?execution=e1s1 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId_review=&fullName=Nguyen+An&phoneNumber=0900000000
~~~

`e1s1` is an example execution key; always use the actual URL rendered by SWF instead of constructing hardcoded keys. The `review` button transitions away from the form after binding and validation. There is no need to write separate `@Controller` methods for `editProfile` or `reviewProfile`.

### 7.1. Protecting Requests, States, and Services

If profile editing is restricted to authenticated users, Spring Security must protect **both the initial GET and continuation POST** requests of the flow URL. Enable CSRF protection for POST forms. A user can manually submit `_eventId_confirm` or probe an old execution URL, so never treat a hidden UI button as an access control barrier.

The service must always re-verify identity and permissions at write time. If the user logs out or switches accounts while the flow is still open, the confirm operation must be rejected or follow a safe recovery policy.

## 8. End-to-End Branch Testing

You can combine Spring Web Flow's flow testing tools with `MockMvc` or Spring MVC Servlet integration tests. Preserve cookies/session and pass the **actual execution URL** between requests when running HTTP tests.

| Case | Test Action | Expected State or Outcome |
|---|---|---|
| Startup | `GET /profileEdit` | `editProfile` populated with original server data |
| Valid input | Edit full name, click `review` | `reviewProfile` displays new value |
| Invalid input | Empty full name, click `review` | Remains in `editProfile`, displays validation error |
| Go back | From `reviewProfile`, click `back` | `editProfile` retains entered draft |
| Edit after back | Click `back`, change phone number, `review` | Review displays newly edited value |
| Cancel on invalid form | Enter invalid form, click `cancel` | `cancelled`; save not called |
| Cancel from review | Review then click `cancel` | `cancelled`; database retains old data |
| Confirm succeeds | Review then click `confirm` | `completed`; new data persisted exactly once |
| Client spoofs fields | Submit extra `originalVersion` or `isAdmin` | Fields outside allowlist are not bound |
| Send confirm directly from edit | POST `_eventId_confirm` while in `editProfile` | Save is not executed via undeclared transition |
| Version conflict | Record updated prior to `confirm` | `conflictProfile`; no overwrite |
| Invalidated data | Service returns `INVALID` | Returns to `editProfile` with appropriate message |
| Two tabs sharing execution | Copy execution URL and send different events | Old snapshot/request handled per repository policy |
| Two executions for same user | Open two flows editing the same profile | Service prevents lost updates via version check |
| Session expired | POST using stale execution URL | Handled with recovery; save not triggered |
| Duplicate submit | Send `confirm` twice | Does not perform two unintended writes |

### 8.1. Testing "Cancel Does Not Call Save" Is Critical

Using a fake/mock `ProfileService` in a flow test:

1. Start the flow; initialize the draft from original data.
2. Submit `review` with valid data.
3. Submit `cancel` at `reviewProfile`.
4. Assert the final state is `cancelled`.
5. Assert `saveForCurrentUser(...)` **was never called** and original repository data is unchanged.

Repeat with the cancel button directly from `editProfile` after invalid input is entered: thanks to `bind="false"`, the flow must still permit cancellation without being blocked by the validator.

### 8.2. Testing "Back Preserves Data" and "Confirm Saves Only Once"

On the happy path, compare `ProfileDraft` values after `review` with the data received at `confirm`; verify the review page binds no additional fields, the save action executes only in the target state, and database records change only after confirmation.

Do not stop at testing HTTP 200. If you use `MockMvcBuilders.standaloneSetup(...)` with plain controllers, that test setup **does not initialize** `FlowHandlerMapping`/`FlowExecutor` to execute Web Flow. For integration tests, use an application context with real SWF configuration.

## 9. Common Integration Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Clicking Cancel still triggers validation errors | Transition doesn't skip binding/validation or browser validation blocks it | `bind="false"`, `validate="false"`, `formnovalidate` |
| Going back loses entered data | Model recreated on every view entry or stored only in request scope | Initialize once and store in `flowScope` |
| Database changes before confirm | Managed entity stored in flow or save called during review | Use detached DTO, commit only in `saveProfile` |
| Review displays stale data | Wrong form model/field binding or validation failed | Check `model`, `binder`, view resolver |
| Confirm mutates unexpected fields | Review permits unintended binding | `bind="false"` on review transitions and service validation |
| Update overwrites changes from another tab | Missing version/concurrency control | Optimistic locking or reconciliation mechanism |
| Flow saves twice | Replayed event or timeout with unknown commit status | Idempotency / versioning, no blind retries |
| Confirm lacks proper authorization | Trusting form IDs or securing only the entry URL | Secure all URLs and re-check in service |
| 404 on flow path | Flow ID not registered or wrong servlet mapping | Check `FlowHandlerMapping`, registry, and context path |
| Continuation POST fails | Stale execution key, session timeout, missing CSRF | Use `flowExecutionUrl`, CSRF token, and proper recovery |
| Service throws exception instead of entering `invalid` | Exceptions are not outcome events | Add dedicated error handling, do not assume fallback |

## 10. Extended Exercises and Completion Criteria

Once you have the profile edit example running, try adding one of these variations:

1. **Multi-screen input:** split `editProfile` into `editPersonalInfo` and `editContactInfo`; both share `flowScope.profileDraft`, and from review the user can jump back to the specific step to edit.
2. **Confirmed cancellation branch:** replace `cancel` going straight to `cancelled` with a `view-state confirmCancel`; a "Keep Editing" button returns to the prior screen while "Confirm Cancel" terminates, still strictly never persisting before save confirmation.
3. **Audited updates:** after a successful commit, the service writes an audit log recording actor, timestamp, and changed fields (no secrets). Audits must not be written on `review` or `cancel` events.
4. **Error recovery:** implement an expired execution key page, a conflict page, and an action to start a fresh edit session after re-verification. Never auto-resubmit mutating POST requests.
5. **Security testing:** send `confirm` in the wrong state, inject disallowed properties, simulate losing permissions between requests, replay confirmation, and verify the service rejects or safely handles duplicates.

The exercise is complete when you can prove through both diagrams and tests that **the draft lives in flowScope, review does not write data, Back preserves the draft, Cancel ends without saving, Confirm calls a single write point verifying permissions/validation/version, and major errors have dedicated handling paths**. That is the core strength of Spring Web Flow: a multi-step journey expressed consistently via states, events, and transitions rather than scattering navigation rules across controllers.
