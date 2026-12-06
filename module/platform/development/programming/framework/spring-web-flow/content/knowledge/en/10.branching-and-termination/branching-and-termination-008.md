# Rendering Final Views and Redirecting After Termination

In the **Branching and Termination** chapter, a flow needs to clearly define what happens after a user completes or cancels a journey. With **SPRING_WEB_FLOW**, an `end-state` marks a termination outcome of the flow. You can configure an `end-state` to render a final confirmation view, redirect to an application URL, or redirect to another flow. As a result, ending a multi-step journey is modeled inside the flow definition rather than scattering navigation logic across controllers.

This lesson uses a booking process as an example. After confirming, the user can view a completion page, be redirected to an MVC page, or start a subsequent flow.

## 1. `end-state` and Final Views

A `view-state` represents a screen that still participates in interaction: it can receive events and advance along transitions. An `end-state` represents a termination outcome; once the flow reaches this state, the flow no longer accepts further events as an active screen.

The `view` attribute of `end-state` specifies which final response to display or where to navigate. The simplest example is rendering a confirmation view:

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="completed" />
</view-state>

<end-state id="completed" view="booking/confirmation" />
```

When the `confirm` event is emitted, the flow transitions from `reviewBooking` to `completed`. Web Flow terminates the flow and renders the view named `booking/confirmation` via the application's view resolver configuration. This name is a logical view name, not necessarily a URL path seen by the browser.

If the final view needs to display data still held in flow scope, ensure the view can access that data and that it remains available at render time. For example, with a `booking` variable in flow scope, JSP can read its properties through the scope variable provided by Web Flow:

```jsp
<h1>Booking successful</h1>
<p>Confirmation code: ${flowScope.booking.reference}</p>
```

The final view only presents the result. If the user needs to perform further event-driven actions—such as modifying a booking or submitting a refund request—navigate to a screen in another flow or an appropriate endpoint. An `end-state` does not act like a `view-state` that continues accepting events.

## 2. Redirecting to an Application URL

Sometimes the completion page is managed by Spring MVC or another application. In that case, use the `externalRedirect:` view factory in the `view` attribute of `end-state`:

```xml
<end-state id="completed"
           view="externalRedirect:/booking/confirmation" />
```

When the flow terminates, the browser is redirected to `/booking/confirmation`. This URL can be handled by a Spring MVC controller, for example:

```java
@Controller
public class BookingPageController {

    @GetMapping("/booking/confirmation")
    public String confirmation() {
        return "booking/confirmation";
    }
}
```

In this example, the controller returns the `booking/confirmation` view through normal Spring MVC mechanisms. Adjust the URL according to your application's context path and deployment layout; when the app runs under a dedicated context path, ensure the redirect URL points to the right location after deployment.

`externalRedirect:` can also navigate to external addresses, such as a support page or a payment gateway. Only redirect to destinations controlled or validated by the application. Never take an arbitrary URL from the request and pass it straight into a redirect, as that can create an open redirect vulnerability.

## 3. Redirecting to Another Flow

If the next journey is also modeled with Spring Web Flow, you can use the `flowRedirect:` view factory. For example, after completing a booking, the user is routed to the `accountOverview` flow:

```xml
<end-state id="completed"
           view="flowRedirect:accountOverview" />
```

`accountOverview` must be a flow that the application can locate according to the registry configuration. This redirect asks Web Flow to start or navigate to the target flow by the declared flow ID. It is a fitting choice when the next page has its own states, events, and navigation rules.

The three common termination approaches compare as follows:

| `view` Configuration | Behavior | When to Use |
|---|---|---|
| `booking/confirmation` | Renders a final logical view via the view resolver. | Simple result page where result data is still available in the flow. |
| `externalRedirect:/booking/confirmation` | Redirects the browser to an application URL or external address. | Target page is managed by Spring MVC, another app, or an external service. |
| `flowRedirect:accountOverview` | Transitions to another Spring Web Flow flow. | Next journey requires its own states, events, and transitions. |

Choose the termination approach based on what is responsible for rendering the result and the next journey. There is no need to create a new flow just to render a static page; conversely, if the next step involves multiple screens and states, a separate flow keeps management clear.

## 4. Complete Example: Confirm Then Display Result Page

A booking flow has a review screen. When the user confirms, the flow transitions to end state `completed` and displays the confirmation page:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.BookingForm" />

    <view-state id="reviewBooking" model="booking">
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="booking/confirmation" />
    <end-state id="cancelled" view="booking/cancelled" />
</flow>
```

Two end states represent two distinct outcomes. `completed` displays successful confirmation; `cancelled` displays the cancellation outcome. Naming states after their outcomes makes the flow definition easy to read and test.

If you want to send both outcomes to an MVC page, configure both end states to use `externalRedirect:` with their corresponding target URLs. If a shared page is needed, pass a non-sensitive result code or have the MVC page look up the status from persisted data. Do not rely on flow scope after the flow has ended and the browser has left the flow.

## 5. Using Redirect After POST

In a multi-step process, users often submit the form via `POST` at the final step. If the final response renders a view directly, refreshing the page may cause the browser to prompt to resend the previous request, depending on how requests and responses are handled.

Redirecting to a result page with `externalRedirect:` is one way to apply the Post/Redirect/Get (PRG) pattern:

```xml
<end-state id="completed"
           view="externalRedirect:/booking/confirmation" />
```

High-level sequence:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Flow as Spring Web Flow
    participant MVC as Spring MVC
    User->>Browser: Confirm booking
    Browser->>Flow: POST event confirm
    Flow->>Flow: Process business logic and end flow
    Flow-->>Browser: Redirect to /booking/confirmation
    Browser->>MVC: GET /booking/confirmation
    MVC-->>Browser: Result page
```

After the redirect, a normal refresh resends a `GET` to the result page instead of resending the confirmation `POST`. PRG helps reduce the risk of duplicate submissions when users reload the page, but it does not replace duplicate-prevention mechanisms in the business layer. For critical operations like creating orders or charging money, the service still needs idempotency controls or state checks to avoid recording twice.

## 6. Data Needed After the Flow Terminates

Flow scope is suitable for holding data throughout a flow execution. Once the flow ends and the browser is redirected to a new request, do not assume variables in flow scope will remain available in the target request.

If an MVC page needs to display booking details after a redirect, persist the result to storage with an appropriate lifecycle—such as a database—before ending the flow. The target page can look it up using a non-sensitive reference code while verifying that the current user is authorized to view that record.

Never put secrets, session tokens, personal data, or entire business objects into query strings. URLs can appear in browser history, server logs, and referrer headers. If URL parameters are necessary, pass only minimal, properly encoded, non-sensitive values.

## 7. Ending a Subflow and Returning Results to the Parent Flow

An end state can also terminate a subflow and return data to the parent flow. In this case, the parent flow usually decides the final screen or next redirect. For example, a payment subflow returns a transaction reference upon completion:

```xml
<!-- Inside the payment flow -->
<end-state id="paid">
    <output name="paymentReference" value="payment.reference" />
</end-state>
```

The parent flow invokes the subflow and declares transitions matching the end state IDs returned by the subflow:

```xml
<subflow-state id="payment" subflow="payment">
    <transition on="paid" to="bookingCompleted" />
    <transition on="cancelled" to="bookingCancelled" />
</subflow-state>

<end-state id="bookingCompleted" view="booking/confirmation" />
<end-state id="bookingCancelled" view="booking/cancelled" />
```

The IDs `paid` and `cancelled` are outcomes of the subflow. Outputs declared on the end state allow the parent flow to receive result data per the subflow's mapping configuration. The parent flow can use that result to update its model or decide the next step before terminating itself.

Normally, a subflow should return results to the parent flow rather than redirecting the browser directly to the final page of the whole journey. This keeps orchestration control in the parent flow, which knows the broader process.

## 8. Common Mistakes When Rendering or Redirecting at Flow End

| Symptom | Causes to Check |
|---|---|
| Confirmation page not found | Wrong logical view name, misconfigured view resolver, or template file is not in the location searched by the resolver. |
| Redirect goes to wrong URL after deploy | URL does not account for context path or deployment environment path. |
| Redirect to another flow fails to find flow | Wrong flow ID or target flow is not registered in the flow registry. |
| Target page lacks flow data | A redirect request is a new request; flow scope data does not automatically become target controller data. Persist and look up results through an appropriate mechanism. |
| Users can reload and repeat business operations | Review the POST/redirect/GET flow and add idempotency checks in the service. |
| Subflow ends but parent takes wrong branch | `on` value in `subflow-state`'s transition does not match the subflow's end state ID. |

When debugging, inspect in sequence: the selected end state, the `view` value, the view resolver or flow registry, the final redirect URL, and the data required by the target page. These checks help separate flow termination bugs from routing or data-retrieval bugs in the subsequent request.

## 9. Practice

Complete a booking flow with two outcomes: confirmed success and cancellation.

1. Create a `view-state` `reviewBooking` with events `confirm` and `cancel`.
2. Declare end state `completed` rendering logical view `booking/confirmation` and end state `cancelled` rendering `booking/cancelled`.
3. Run the flow, confirm a booking, and verify the final view renders properly.
4. Switch `completed` to `externalRedirect:/booking/confirmation`; create a Spring MVC route handling the target URL and verify the post-redirect request is `GET`.
5. Save booking information before ending the flow; have the confirmation controller look it up by reference code and check access permissions.
6. Try reloading the result page and confirm the service does not create an extra booking.
7. If booking invokes a payment subflow, return the outcome along with a reference code from the subflow's end state and let the parent flow decide the final result page.

You have completed this lesson when you can explain the difference between rendering a final view, `externalRedirect:`, and `flowRedirect:`, know when to let a parent flow handle subflow results, and ensure the post-redirect page retrieves data from a source with an appropriate lifecycle.
