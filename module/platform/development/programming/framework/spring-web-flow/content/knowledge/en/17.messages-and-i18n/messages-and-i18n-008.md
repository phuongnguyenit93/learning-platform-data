# Message Lifecycle Across Render and Redirect

In a Spring Web Flow journey, a user can submit a form, receive validation errors, correct the data, and submit again. The application may also need to announce that an operation completed after the flow moves to the next screen. These messages must stay attached to the right flow execution and appear on the right render pass, even when Spring Web Flow routes requests through the POST–Redirect–GET pattern.

This lesson belongs to the **Messages and Internationalization** chapter of the `SPRING_WEB_FLOW` module. The focus is on message lifecycles across request processing, view rendering, and redirects; how to use **`MessageContext`**, **`flashScope`**, and internationalized message codes so information neither vanishes too early nor repeats on unrelated screens.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish view rendering from redirecting to a flow execution URL.
- Explain why a redirect after POST does not mean starting a brand-new flow.
- Create messages with **`MessageContext`** and **`MessageBuilder`** inside actions or transitions.
- Display global messages and messages attached to a specific form field.
- Choose between **`requestScope`**, **`flashScope`**, **`flowScope`**, and **`MessageContext`** based on required lifetime.
- Use message codes and `MessageSource` to render messages by locale.
- Test messages after redirects, after renders, and when users advance to another state.

## 1. Render and Redirect Are Two Distinct Steps

**Render** is when the application generates view content to return to the browser. **Redirect** is an HTTP response instructing the browser to issue a new request to a specified URL, typically via a 3xx status code and a **`Location`** header.

In a flow, users commonly submit a POST request to trigger an event. The flow handles the event, runs actions or transitions, and pauses at the next `view-state`. Under standard configuration, **`FlowHandlerAdapter`** sends the browser to the flow execution URL via a redirect. The browser sends a GET request to that URL, carrying the execution key to resume the exact existing flow execution.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant D as DispatcherServlet
    participant A as FlowHandlerAdapter
    participant F as FlowExecutor
    participant M as MessageContext
    participant V as View

    B->>D: POST execution URL + event
    D->>A: Dispatch request to flow
    A->>F: Resume flow execution
    F->>F: Run actions and transitions
    F->>M: Record messages
    F-->>A: Flow pauses at view-state
    A-->>B: 3xx Location with execution key
    B->>D: GET execution URL
    D->>A: Resume same flow execution
    A->>F: Restore flow state
    F->>V: Render view with message context
    V-->>B: HTML containing messages
~~~

The redirect in this sequence is part of the same flow execution. It does not restart the flow from scratch. The execution key in the URL lets Spring Web Flow locate the exact execution to render the next view. This implements POST–Redirect–GET (PRG), reducing the chance of browsers re-submitting POST forms when users reload the page.

Redirect behavior can be customized in the handler adapter configuration. When diagnosing issues, inspect the actual HTTP response, **`Location`** header, execution key, and application redirect settings rather than assuming every request returns the same status code.

## 2. Choosing Message Storage by Lifecycle

Spring Web Flow offers multiple places to store data. Each serves a different lifetime:

| Mechanism | Lifecycle | When to use |
|---|---|---|
| **`requestScope`** | Within the current HTTP request. | Data needed only during one request; not for keeping messages across a redirect. |
| **`flashScope`** | Temporarily until the next view rendered in the flow. | A one-time value that must appear on the next screen and then leave the flow. |
| **`flowScope`** | Throughout the entire flow execution. | Business state or data shared across multiple steps. |
| **`conversationScope`** | Throughout the conversation of the parent flow and related subflows. | Context shared across flow executions within the same conversation. |
| **`MessageContext`** | Flow execution's message context for adding, querying, and clearing messages. | Validation errors, warnings, and info to display in flow views. |

Do not use **`flowScope`** as a dumping ground for every message. If a message only makes sense on the very next screen, keep it as temporary data in **`flashScope`** or build a message for the target view. If you store a long-lived message string in flow scope without managing when it is cleared, stale messages can reappear when users go back or visit another screen.

**`MessageContext`** is built specifically for messages and can link a message to a source such as the **`email`** field. **`flashScope`** suits temporary values the next view needs to read, like a one-time flag or banner text. Both mechanisms have related goals, yet neither fully replaces the other.

## 3. Creating Messages with MessageContext

Inside a Spring Web Flow action, retrieve **`MessageContext`** from **`RequestContext`**. **`MessageBuilder`** constructs a message with severity, source, and message code:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.action.AbstractAction;
import com.example.booking.Booking;

public class SubmitBookingAction extends AbstractAction {

    @Override
    protected Event doExecute(RequestContext context) {
        MessageContext messages = context.getMessageContext();

        Booking booking = (Booking) context.getFlowScope().get("booking");

        if (booking == null || booking.getEmail() == null
                || booking.getEmail().isBlank()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .code("booking.email.required")
                    .defaultText("Please enter an email address.")
                    .build());

            return new Event(this, "error");
        }

        messages.addMessage(new MessageBuilder()
                .info()
                .code("booking.details.accepted")
                .defaultText("Your details have been received.")
                .build());

        return new Event(this, "success");
    }
}
~~~

Key parts:

- **`getMessageContext()`** retrieves the current request/flow message context.
- **`error()`** marks an error message; **`info()`** creates an informational message.
- **`source("email")`** links the error to the email field so the view can render it nearby.
- **`code(...)`** provides the lookup key in `MessageSource`.
- **`defaultText(...)`** provides fallback text if the key is missing from message bundles.
- **`addMessage(...)`** adds the message to `MessageContext`.

This example uses **`AbstractAction`** to return event **`error`** or **`success`** so the flow can choose the next state. In real applications, replace the illustrative check with full form object validation and invoke business services at the appropriate stage.

A success message should only be added after the business operation finishes. If the write service fails, emit an appropriate error message and return the user to a recoverable state rather than emitting success before knowing the outcome.

## 4. Wiring Actions to States and Transitions

A flow can route the `submit` event to an `action-state` to check data. If the action returns **`error`**, the flow goes back to the input screen; if it returns **`success`**, the flow moves to the review screen:

~~~xml
<var name="booking" class="com.example.booking.Booking"/>

<view-state id="edit" view="booking/edit" model="booking">
    <transition on="submit" to="validate"/>
</view-state>

<action-state id="validate">
    <evaluate expression="submitBookingAction"/>
    <transition on="success" to="review"/>
    <transition on="error" to="edit"/>
</action-state>

<view-state id="review" view="booking/review">
    <transition on="confirm" to="completed"/>
</view-state>

<end-state id="completed" view="booking/completed"/>
~~~

When the action returns **`error`**, the flow goes back to the **`edit`** view. The error message was added to `MessageContext` and the view can display it when re-rendered. When the action returns **`success`**, the info message can appear on the **`review`** view.

In this example, the **`submitBookingAction`** bean must be registered in the Spring context and reachable by flow expressions. If you use another bean name, update the expression accordingly. Transitioning to an `action-state` does not terminate the flow execution; subsequent requests continue the same execution once the flow pauses and the handler adapter redirects.

## 5. Displaying Messages in the View

In JSP, a view can read the message context from **`flowRequestContext`**. Illustrative example:

~~~jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<c:forEach
    items="${flowRequestContext.messageContext.allMessages}"
    var="message">

    <div class="message">
        <c:out value="${message.text}"/>
    </div>
</c:forEach>
~~~

This is a global message area. If you need to distinguish severities, the view can read each message's severity property to attach an appropriate CSS class. Check the severity type and message exposure API of your Spring Web Flow version when building concrete views.

Field-attached messages can be presented near their corresponding inputs. For instance, a message with source **`email`** explains why the email field is invalid. If the application uses Spring form tags and `BindingResult` for form binding/validation errors, **`form:errors`** can render those errors; messages added directly via `MessageContext` should be rendered via the message context as needed.

Never inject raw user input into HTML as markup. Always escape output, such as with **`c:out`**, to avoid interpreting untrusted input as HTML or script.

## 6. Messages Across Redirect and flashScope

When an action adds a message and the flow pauses at a `view-state`, a redirect can send the browser to the updated execution URL. Because the follow-up GET request resumes the same flow execution, the target view can read messages created while handling the event.

**`requestScope`** is unsuitable for messages that must survive a redirect: the subsequent request is a brand-new HTTP request, so data bound to the previous request is gone. For a one-time piece of information outside `MessageContext`, place the value in **`flashScope`**:

~~~xml
<set name="flashScope.notice"
     value="'Profile saved successfully.'"/>
~~~

The next view can read **`flashScope.notice`** to display it. Flash scope is meant for temporary data up to the next render; do not rely on it for multi-step business state. If data must persist across multiple steps, keep business state in flow scope and generate suitable messages on each screen.

If a flow redirects to an external MVC URL outside the flow, the flow's `MessageContext` does not automatically become a flash attribute on the target controller. When carrying a message across an MVC redirect, use Spring MVC's flash attribute mechanism, such as **`RedirectAttributes.addFlashAttribute(...)`**, or an explicitly designed message handoff mechanism.

## 7. Managing Messages So They Do Not Repeat

Messages should tie to a specific result and display moment. Validation errors may need to remain until the user sees and fixes the faulty field. Success messages usually matter only on the screen immediately after saving. Warnings might span several screens while a business condition remains true, in which case model the warning as explicit state rather than letting an old message linger indefinitely.

`MessageContext` offers query and cleanup operations. For example, check for errors with **`hasErrorMessages()`**, read all messages with **`getAllMessages()`**, filter by source with **`getMessagesBySource(...)`**, or clear messages with **`clearMessages()`** and **`clearMessagesBySource(...)`** when the application intentionally needs to refresh messages.

Do not clear messages too early before the view gets a chance to render them. Conversely, if an action reuses an execution and appends the exact same notice on every request, users may see duplicate messages. Clarify where messages are created, which view consumes them, and when they should be cleared or replaced.

Practical rules of thumb:

- Add validation errors when data checks fail and keep users on the view where they can edit inputs.
- Add success messages only after the business service confirms the operation completed.
- Use `flashScope` for one-time values needed on the very next view.
- Use `flowScope` for business state, never as a message inbox.
- Clear messages by source once the user fixes the field if your workflow requires dropping stale errors.
- When exiting a flow, never rely on an old execution's messages for display in a new flow.

## 8. Combining MessageSource and Locale

Message codes decouple display wording from processing logic. For instance, an action emits code **`booking.email.required`**; the exact sentence is looked up in message bundles for the active locale.

File **`messages.properties`**:

~~~properties
booking.email.required=Please enter an email address.
booking.details.accepted=Your details have been received.
~~~

File **`messages_vi.properties`**:

~~~properties
booking.email.required=Vui lòng nhập địa chỉ email.
booking.details.accepted=Thông tin của bạn đã được tiếp nhận.
~~~

Application configuration must provide a **`MessageSource`** so Spring can resolve message codes. Locale is chosen according to application strategy, such as request locale or a session-stored language preference. If a user changes languages mid-flow, check whether stored messages hold unresolved codes or already-resolved text to know whether they will re-render in the new locale.

With **`MessageBuilder`**, combine **`code(...)`** and **`defaultText(...)`** for fallback copy. That way, the app still produces sensible messages if a bundle lacks a key, while letting copy be translated without touching action code.

Messages should be concise, clearly explaining what happened and what the user can do next. Avoid putting personal data, tokens, secret keys, or internal details into messages sent to the browser.

## 9. Testing Message Lifecycles

Testing should not stop at verifying that an action called **`addMessage`**. Confirm that messages appear on the right view after redirects and do not repeat on unrelated screens.

| Scenario | Outcome to verify |
|---|---|
| POST submit with validation error | Flow returns to input view; error message appears on the right field or message area. |
| Valid POST submit | Flow moves to next view; info message appears in the expected place. |
| Redirect after transition | GET using execution key resumes the same flow and the view reads expected messages. |
| Reload view after display | One-time notices do not reappear unintentionally. |
| Advance to another state | Old messages do not cause confusion with the new state's outcome. |
| Using `flashScope` | Temporary value is read on the next render and not abused as long-lived data. |
| Switching locale | Message codes resolve using the locale currently applied by the app. |
| Redirecting out to an MVC controller | Messages transfer via flash attributes or a dedicated mechanism; never assume `MessageContext` tags along automatically. |

With **`MockMvc`**, you can POST to the execution URL, verify the redirect response, and follow up with a GET to the **`Location`** URL. Preserve the same session/cookies across the request chain. Assertions should check message wording, source if relevant, locale, and that messages do not leak into subsequent states unexpectedly.

Also test actions adding multiple messages, binding errors occurring alongside business errors, users double-submitting, and replayed requests. Those scenarios uncover duplicate messages, stale notices, or prematurely emitted success messages.

## 10. Long-Term Design Principles

Create messages where the business outcome is definitively known, attach errors to a source whenever possible, and let views handle presentation in the current locale. Use `MessageContext` for flow-execution errors and notices; use `flashScope` for one-time values on the next view; use `flowScope` for multi-step business state.

When a flow pauses and redirects, remember that the browser issues a new HTTP request while the execution key still points to the continuing flow execution. Test both the redirect response and the subsequent render to confirm messages arrive intact. When redirecting outside a flow, explicitly forward messages via Spring MVC's flash mechanism. This clear separation keeps messages from vanishing mid-journey, prevents them from overstaying their welcome, and lets them appear in the user's chosen language.
