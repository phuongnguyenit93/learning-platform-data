# Success Messages When a Flow Returns a Result

In the **Messages and Internationalization** chapter, success messages help users understand the outcome of a multi-step journey. With **SPRING_WEB_FLOW**, a flow can complete an operation, return an outcome from a subflow, or transition to a result view. We need to tie messages to confirmed business outcomes, pick the right scope to carry the message to the target screen, and use message codes to render in the active language.

This lesson uses a booking process as its example: after the service confirms the booking successfully, the flow displays the confirmation reference and corresponding message. If the user cancels or the operation fails, the flow must not emit a success message.

## 1. Messages Must Reflect Actual Business Outcomes

A message like "Booking confirmed" should only appear after the business operation has completed. Clicking the Confirm button only fires an event; it does not prove that data was saved or that an external service processed the request successfully.

A sound sequence is:

1. The flow receives the `confirm` event.
2. An action calls the service to confirm the booking.
3. The service returns a success result and a reference code.
4. The flow stores the result code alongside a message code.
5. The flow transitions to a confirmation view or returns an outcome to a parent flow.

If the service rejects the operation, raises a business error, or cannot finish the transaction, the flow must follow an appropriate error branch. Never set a success message before the service finishes, because users could see the wrong message when a transaction fails.

## 2. Storing the Message Code in Flow Scope

When the result view is part of the same flow, you can store the message code in `flowScope`. This preserves outcome information across states and allows the final view to read the message code.

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="confirmBooking" />
    <transition on="cancel" to="cancelled" />
</view-state>

<action-state id="confirmBooking">
    <evaluate expression="bookingService.confirm(booking)"
              result="flowScope.bookingResult" />
    <transition to="completed">
        <set name="flowScope.successMessageCode"
             value="'booking.confirmed'" />
    </transition>
</action-state>

<end-state id="completed" view="booking/confirmation" />
<end-state id="cancelled" view="booking/cancelled" />
```

In this example, `bookingService.confirm(booking)` must return only after confirmation succeeds; if it fails, the action must route the error to an error-handling mechanism or matching branch instead of continuing as if it succeeded. A transition without `on` is an unconditional transition after the action-state finishes normally.

`successMessageCode` is a stable code, such as `booking.confirmed`, not a sentence hardcoded in the flow. `bookingResult` can hold the reference returned by the service. The final view can render both the message and the result data:

```jsp
<%@ taglib prefix="spring" uri="http://www.springframework.org/tags" %>

<section class="booking-result" role="status">
    <h1><spring:message code="${flowScope.successMessageCode}" /></h1>
    <p>Confirmation code: ${flowScope.bookingResult.reference}</p>
</section>
```

The `booking/confirmation` view renders as the flow's ending view. Here, flow scope data is still available while rendering the final view. Do not assume that data will automatically appear in a brand-new request after the browser redirects out of the flow.

## 3. One-Time Notices When Moving to the Next View

If the flow continues after a successful operation, the notice usually only needs to appear on the next screen. Use `flashScope` to hold a message code until the next flow resume:

```xml
<action-state id="saveDraft">
    <evaluate expression="bookingService.saveDraft(booking)" />
    <transition to="editBooking">
        <set name="flashScope.noticeCode" value="'booking.draftSaved'" />
    </transition>
</action-state>
```

The `editBooking` view reads the notice from flash scope:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="spring" uri="http://www.springframework.org/tags" %>

<c:if test="${not empty flashScope.noticeCode}">
    <p class="notice" role="status">
        <spring:message code="${flashScope.noticeCode}" />
    </p>
</c:if>
```

`flashScope` fits short-lived notices that need to cross the next transition. After the flow resumes, flash data is consumed according to its lifecycle. Do not use flash scope to store confirmation codes or business data needed long-term.

If the result view is rendered directly by an `end-state`, store the information to display in flow scope before ending. Flash scope primarily fits cases where the flow continues and has a subsequent resume request to receive flash data.

## 4. Returning Results from a Subflow and Creating Messages in the Parent Flow

In a larger journey, a subflow should usually return only an outcome and result data; the parent flow decides the final message. For example, a payment subflow returns a transaction reference when payment succeeds:

```xml
<!-- Payment flow -->
<end-state id="paid">
    <output name="paymentReference" value="payment.reference" />
</end-state>

<end-state id="paymentFailed" />
```

The booking flow receives the `paid` outcome, stores the transaction reference, and sets the message for the result screen:

```xml
<subflow-state id="payment" subflow="payment">
    <transition on="paid" to="bookingCompleted">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference" />
        <set name="flowScope.successMessageCode"
             value="'booking.paymentReceived'" />
    </transition>
    <transition on="paymentFailed" to="paymentProblem" />
</subflow-state>

<end-state id="bookingCompleted" view="booking/confirmation" />
<view-state id="paymentProblem" />
```

Subflow outputs are exposed to the parent flow via event attributes; names and mappings must match the declared outputs. The `paymentFailed` branch sets no success message code. The parent flow can combine payment details with the booking code to present a complete message.

Keeping the message code in the parent flow ensures wording matches the outcome of the whole journey. A payment subflow might be reused across several processes, so it should not dictate the final summary wording for every parent workflow.

## 5. Organizing Message Codes by Language

Do not place full display sentences directly inside flow definitions or Java actions. Store message codes in message bundles so the same outcome can render in multiple languages.

For example, `messages_vi.properties`:

```properties
booking.confirmed=Đặt chỗ của bạn đã được xác nhận.
booking.draftSaved=Bản nháp đặt chỗ đã được lưu.
booking.paymentReceived=Đặt chỗ đã được xác nhận và thanh toán thành công.
booking.cancelled=Đặt chỗ đã được hủy.
```

File `messages_en.properties`:

```properties
booking.confirmed=Your booking has been confirmed.
booking.draftSaved=Your booking draft has been saved.
booking.paymentReceived=Your booking has been confirmed and paid.
booking.cancelled=Your booking has been cancelled.
```

Register a `MessageSource` so Spring can resolve message codes:

```xml
<bean id="messageSource"
      class="org.springframework.context.support.ResourceBundleMessageSource">
    <property name="basename" value="messages" />
    <property name="defaultEncoding" value="UTF-8" />
</bean>
```

Place bundles on the classpath, such as `src/main/resources/messages_vi.properties` and `src/main/resources/messages_en.properties`. Locale is selected by the application's locale configuration, such as Spring MVC's locale resolver or a locale determined from the request. Ensure Web Flow and Spring MVC share a consistent message-resolution setup so views render in the right language.

In JSP, `<spring:message>` accepts a message code and resolves content for the active locale. Arguments such as a recipient name or reference code can be passed via the tag's `arguments` attribute or bundle formatting. Only include non-sensitive data in message content.

## 6. Messages When a Flow Redirects to Spring MVC

When an `end-state` uses `externalRedirect:`, the browser issues a new request to the target URL. The finished flow's flow scope does not automatically become the target controller's model. Therefore, do not rely on `${flowScope.successMessageCode}` inside an MVC page after redirect.

A durable pattern is persisting the business outcome before ending the flow, then passing a non-sensitive reference code to the MVC page:

```xml
<end-state id="completed"
           view="externalRedirect:/booking/confirmation?reference=#{flowScope.bookingResult.reference}" />
```

The target controller looks up the result from the service and renders the corresponding message code:

```java
@Controller
public class BookingConfirmationController {

    private final BookingQueryService bookingQueryService;

    public BookingConfirmationController(BookingQueryService bookingQueryService) {
        this.bookingQueryService = bookingQueryService;
    }

    @GetMapping("/booking/confirmation")
    public String show(@RequestParam String reference, Model model) {
        BookingResult result = bookingQueryService.findVisibleResult(reference);
        model.addAttribute("bookingResult", result);
        model.addAttribute("successMessageCode", "booking.confirmed");
        return "booking/confirmation";
    }
}
```

`findVisibleResult` must verify that the current user has permission to view that result. A reference code in the URL must never be treated as proof of authentication or authorization. If the app wants a notice to appear only once after redirect, use a server-side one-time notice mechanism or Spring MVC flash attributes created by a controller during its own redirect request. There is no automatic mechanism that converts Web Flow's `flashScope` into Spring MVC `RedirectAttributes`.

## 7. Distinguishing Success Messages from Validation Messages

Success messages and validation messages serve different purposes:

| Message type | Timing | Example | Appropriate lifecycle |
|---|---|---|---|
| Validation error | Before a transition executes, when input is invalid. | "Email format is invalid." | Message context of the current view pass to re-render the form. |
| Business error | Service rejects the operation or a business rule fails. | "The room was just booked by someone else." | Error branch and message context or error view's message code. |
| Success notice | After the business operation completes. | "Your booking has been confirmed." | `flowScope` for ending view; `flashScope` for next view; durable state for post-redirect requests. |

Never use a success notice as a substitute for actual transaction state. If the operation runs asynchronously, announce only "request received" upon submission; announce "completed" only after receiving the final outcome from the processing system.

## 8. Testing Messages and Flow Outcomes

Tests should verify that messages are created at the right time and on the right branch:

- When the service confirms successfully, the flow stores message code `booking.confirmed` and moves to the result state.
- When the service returns a business error, the flow takes the error branch with no success code.
- When the subflow returns outcome `paid`, the parent flow receives the transaction reference and sets the matching message code.
- When using `flashScope`, the notice exists on the very next resume request and is not treated as long-lived data.
- When redirecting out to Spring MVC, the controller reloads the outcome from durable storage instead of reading an ended flow scope.
- Under Vietnamese or English locales, the same message code resolves to the corresponding wording.

Example test matrix:

| Scenario | Business outcome | Expected message code | Target state or page |
|---|---|---|---|
| Confirm booking | Success, with reference | `booking.confirmed` | `completed` |
| Save draft | Success | `booking.draftSaved` | Next edit view |
| Pay via subflow | Outcome `paid` | `booking.paymentReceived` | `bookingCompleted` |
| Cancel booking | Cancelled successfully | `booking.cancelled` | `cancelled` |
| Payment failed | Outcome `paymentFailed` | No success code | `paymentProblem` |

In flow tests, use `MockExternalContext` to send events and assert states/outcomes. You can register a probe bean in tests to record message codes or result data passed across transitions. Test message bundles separately via `MessageSource` across locales; flow tests and language-resolution tests should verify both parts independently.

## 9. Common Pitfalls

| Symptom | Cause to check |
|---|---|
| Success message appears even when saving failed | Message code was set before the service confirmed success, or an exception was swallowed and the flow kept advancing. |
| Result view shows no message | Message code was not stored in a scope still alive at render time; check attribute names and target state. |
| Message appears repeatedly | Used `flowScope` or `conversationScope` for a one-time notice; consider `flashScope` or clearing after display. |
| Message code missing after redirect | Flow scope has ended and is not shared with the new MVC request. Reload from durable storage or use a server-side one-time notice. |
| Always shows Vietnamese even when English is chosen | `LocaleResolver`, `MessageSource`, or bundle filenames are misconfigured. |
| Subflow succeeds but parent flow lacks transaction code | Output name, event outcome, or `subflow-state` mapping mismatch. |

When debugging, check in order: did the service finish, which outcome did the flow follow, which scope holds the message code, is the view reading the right key, and what is the active locale? This helps separate business bugs from rendering or localization bugs.

## 10. Practice

Complete a booking flow with two branches: confirm and cancel.

1. Create an `action-state` calling `bookingService.confirm(booking)` and set `booking.confirmed` only after the service returns success.
2. Render the message code in the ending view using `<spring:message>`.
3. Add Vietnamese and English message bundles for `booking.confirmed`, `booking.cancelled`, and `booking.draftSaved`.
4. Add a save-draft transition placing `booking.draftSaved` into `flashScope` and verify the notice appears only on the next view.
5. If a payment subflow is present, return an outcome with `paymentReference`; let the parent flow pick the message code for the overall booking result.
6. Test the payment-failed branch and verify no success message is shown.
7. Test redirecting to Spring MVC; save the outcome before ending the flow and have the controller look it up by reference with an authorization check.
8. Run tests with Vietnamese and English locales to verify the same message code produces the right language wording.

You complete this exercise when you can explain why success messages are created only after business outcomes, choose the right scope for ending views vs. one-time notices, and resolve message codes by locale without hardcoding wording in the flow.
