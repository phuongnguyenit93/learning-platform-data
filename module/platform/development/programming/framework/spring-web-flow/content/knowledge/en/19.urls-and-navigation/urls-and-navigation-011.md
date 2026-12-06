# Return Parameters and Controlling Redirect Targets

In the **URLs and Navigation** chapter, this lesson explains how Spring Web Flow reads parameters from URLs, preserves required data inside a flow, and redirects users to the right destination when a workflow ends or needs to launch another flow. We will also handle return parameters from external systems, control redirect targets, and test to prevent navigation bugs, data exposure, or open redirects.

Spring Web Flow structures web journeys via states, events, and transitions. A request can launch a flow, resume an existing flow execution, or send an event to change state. URLs can carry input data, yet that data must be validated before influencing business logic or redirect decisions. A flow execution key is an identifier for a flow run; it is not a business identifier and should never replace `bookingId`, `orderId`, or confirmation tokens.

## 1. Distinguishing Parameter Types on a URL

In a multi-step application, URLs and requests can carry several kinds of information:

| Type | Example | Purpose |
| --- | --- | --- |
| Flow ID | `/flows/booking` | Selects which flow definition to launch. |
| Business query parameter | `?bookingId=B-1042` | Passes a reference ID so the flow loads business data. |
| Event parameter | `_eventId_submit` | Requests the current flow to handle the `submit` event. |
| Flow execution key | `_flowExecutionKey` | Identifies which flow execution to resume. |
| Redirect parameter | `?result=confirmed` | Passes an outcome or reference code to the next navigation destination. |

These parameters serve distinct roles. Never assemble `_flowExecutionKey` manually into a URL to create a new flow, never treat a `result=success` query parameter as proof of payment completion, and never treat browser-submitted values as pre-validated data.

With JSP, a flow continuation form typically submits the execution key along with the event:

```jsp
<form method="post">
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <button type="submit" name="_eventId_continue" value="true">
        Continue
    </button>
</form>
```

`_flowExecutionKey` lets Web Flow locate the exact running execution; `_eventId_continue` fires the `continue` event. In a real application, use Spring Web Flow's URL rendering tags or mechanisms to build execution URLs instead of manually maintaining these internal values in JavaScript.

## 2. Reading Flow Launch Parameters

When a user opens a flow launch URL, query parameters can be read through `requestParameters`. For example, a URL containing `bookingId`:

```text
/booking?bookingId=B-1042
```

The flow can use that parameter to load the record:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="bookingService.findAccessible(requestParameters.bookingId)"
                  result="flowScope.booking" />
    </on-start>

    <decision-state id="checkBooking">
        <if test="flowScope.booking != null"
            then="review"
            else="notFound" />
    </decision-state>

    <view-state id="review" view="booking/review" />
    <end-state id="notFound" view="booking/not-found" />
</flow>
```

`requestParameters.bookingId` reads the value from the current request. The `findAccessible` service in this example must verify both that the record exists and that the current user has permission to access it. Knowing an ID does not imply permission to view or edit that record.

Never place entire objects or sensitive data into query strings. URLs can be stored in browser history, access logs, analytics, proxy logs, and occasionally sent in the `Referer` header. Pass only a minimal reference code; load real data via a permission-checking service.

If a required parameter is missing or malformed, transition to an error/notification state or terminate the flow according to explicit rules. Never pass `null` to a service and let a runtime error dictate behavior.

## 3. Distinguishing Request Parameters from Flow-Lived Data

`requestParameters` reflects only the current request. When the user submits the next request, previous request parameters do not automatically persist as long-lived flow data. If a parameter is needed across multiple states, validate it and store it in a scope with an appropriate lifetime.

```xml
<on-start>
    <evaluate expression="requestParameters.bookingId"
              result="flowScope.bookingId" />
    <evaluate expression="bookingService.findAccessible(flowScope.bookingId)"
              result="flowScope.booking" />
</on-start>
```

In this example, `bookingId` is copied into `flowScope` so later states can use it. You can validate the value before calling the service via a decision state or a service facade that accepts and validates parameters. If a parameter is only needed in the current request, do not store it in `flowScope`.

Choose scopes by lifecycle:

- `requestScope`: used only within the current request.
- `flashScope`: short-lived data to display across the next request boundary.
- `viewScope`: data serving only the current view state.
- `flowScope`: data needed across multiple states of a single flow execution.
- `conversationScope`: data shared between a parent flow and subflows within the same conversation.

If data must be returned after the flow finishes, declare outputs on an `end-state` or persist durable data via a service before terminating. Never expect `requestParameters` to survive multiple state transitions.

## 4. Redirecting to External URLs with `externalRedirect`

When a flow completes a business task and needs to send the browser to another URL, you can use the special `externalRedirect:` view prefix. Example ending the flow after confirmation:

```xml
<end-state id="completed"
           view="externalRedirect:/booking/confirmation?bookingId=#{flowScope.booking.id}" />
```

The redirect destination is the application's confirmation page. The `#{...}` expression reads the booking ID from the flow context when constructing the redirect target. If multiple query parameters are needed in XML, `&` must be escaped as `&amp;`:

```xml
<end-state id="completed"
           view="externalRedirect:/booking/confirmation?bookingId=#{flowScope.booking.id}&amp;source=webflow" />
```

Put only necessary data into the query string. If values may contain spaces, `&`, `?`, `#`, accented characters, or special symbols, URL-encode each value. For complex URLs, build the URI using a dedicated Java component rather than manual string concatenation. Ensure expression template syntax and URL handling match the Spring Web Flow version in use.

`externalRedirect:` is suitable when redirecting the browser to a URL outside the current flow, such as a confirmation page, centralized login page, or payment gateway. For navigating between states of the same flow, use transitions. Never trigger an HTTP redirect just to move from one internal state to the next.

## 5. Switching to Another Flow with `flowRedirect`

When one workflow completes and needs to start an independent flow, you can use the special `flowRedirect:` view prefix to launch the target flow:

```xml
<end-state id="bookingCompleted"
           view="flowRedirect:bookingSummary?bookingId=#{flowScope.booking.id}" />
```

In this example, the `bookingSummary` flow is launched with the booking ID as a URL input parameter. The target flow reads `requestParameters.bookingId`, loads the record, and verifies access permissions just as with any normal launch request.

A flow redirect creates a new launch of the target flow; it does not continue the old execution. If the goal is to return results from a subflow back to a parent flow, use `subflow-state` and output mappings. If you only want to move to another state in the same execution, use a transition. Distinguishing these three cases avoids creating unnecessary executions or losing scoped data.

Flow names and URLs registered in the registry must match configuration. If the target flow does not exist or cannot be found in the registry, the redirect fails. Test actual URLs mapped by `FlowHandlerMapping`, especially when flows live in subdirectories or the application has a context path.

## 6. Controlling Redirect Targets with an Allowlist

A common security vulnerability is taking a browser-supplied URL directly and redirecting to it:

```text
/booking/finish?returnUrl=https://example-attacker.invalid
```

If a flow uses `returnUrl` without validation, an attacker can craft a link that redirects users to a phishing site. This is an open redirect vulnerability. Users often trust the application's domain before being sent onward to an untrusted site.

Decide redirect targets from server-side data or map a selection key against a fixed list of permitted destinations. For example, a service allowing only internal destinations:

```java
public class RedirectTargetService {

    public String resolve(String destination) {
        if ("summary".equals(destination)) {
            return "/booking/summary";
        }
        if ("home".equals(destination)) {
            return "/home";
        }
        return "/booking/complete";
    }
}
```

The flow receives a short key and calls the service to map it to an allowed destination:

```xml
<action-state id="resolveReturnTarget">
    <evaluate expression="redirectTargetService.resolve(requestParameters.destination)"
              result="flowScope.returnPath" />
    <transition to="leaveFlow" />
</action-state>

<end-state id="leaveFlow"
           view="externalRedirect:#{flowScope.returnPath}" />
```

This example assumes `returnPath` can only receive fixed paths returned by the service. If external domains must be supported, enforce an allowlist specifying permitted schemes, hosts, and ports; validate the URL after parsing and normalization, covering `//host`, user-info, encoded characters, and nested redirects. Never rely solely on `startsWith("https://trusted.example")`, as that can accept forged hostnames such as `trusted.example.attacker.invalid`.

Disallow redirects to `javascript:`, `data:`, or unnecessary schemes. For internal paths, normalize the path and block path traversal or URL forms that could escape the application context. The default fallback target must be safe when parameters are missing or invalid.

## 7. Receiving Return Parameters from External Systems

A payment workflow often leaves the application for a payment gateway and returns via a callback URL. The gateway may pass `orderId`, `transactionId`, `status`, or a signature in the query string/request. These values are untrusted inputs.

Example return URL:

```text
/payment/return?orderId=O-1042&transactionId=T-9081&status=success
```

The flow must not finalize payment merely because `status=success`. Instead, call a server-side service to verify the signature, match the transaction to the order, check the amount, and verify transaction status through the provider's trusted API:

```xml
<on-start>
    <evaluate expression="paymentReturnService.verify(requestParameters)"
              result="flowScope.paymentResult" />
</on-start>

<decision-state id="checkPaymentResult">
    <if test="flowScope.paymentResult.verified and flowScope.paymentResult.paid"
        then="paymentConfirmed"
        else="paymentNotConfirmed" />
</decision-state>
```

`paymentReturnService.verify` is an application-defined service. It must verify the signature according to the provider's protocol, confirm the transaction has not already been processed, and ensure the order belongs to the current user/business session. Only after verification succeeds should order status be updated. The `status` query parameter can assist display or lookup, but is never proof of confirmation.

If the provider requires a `returnUrl`, register a fixed callback URL server-side or generate a signed, time-limited URL. Never accept an arbitrary callback URL from a form and forward it to the payment gateway. For payment flows, add idempotency so repeated callback requests do not record the transaction multiple times.

## 8. Distinguishing Redirects from Forwards and Transitions

Navigation mechanisms differ on whether the browser issues a new request:

| Mechanism | Behavior | When to use |
| --- | --- | --- |
| Transition | Web Flow changes state within the same flow execution on an event. | Navigating between steps of the same workflow. |
| Subflow transition | Parent flow invokes child flow, then receives events/outputs when child terminates. | Sub-workflow has its own lifecycle but returns results to parent. |
| External redirect | Server returns a redirect telling the browser to open another URL. | Moving to a URL outside the flow or an allowed external domain. |
| Flow redirect | Launches another flow via its flow registry URL. | Starting a new independent workflow. |
| Internal forward | Server transfers processing within the same request via servlet/view mechanisms. | Traditional web integration cases where keeping the exact request is genuinely required. |

A redirect normally makes the browser send a new request; thus query parameters can appear in the target URL and remain in history. A forward does not change the browser URL. Internal transitions let Web Flow control states and execution. Do not use the word “redirect” loosely for every state change, as data handling and lifecycles differ.

## 9. Avoiding Repeated Requests and Redirect Loops

Improper navigation can create loops: page A redirects to B, and B redirects back to A. Common causes include:

- A callback URL points back to the same endpoint that issues the redirect.
- The target flow requires a mandatory parameter that the redirect URL omits.
- The redirect target requires login, while login logic redirects back to an invalid target.
- A flow terminates, yet a view or handler keeps relaunching the original flow.
- A callback request is retried and business logic issues a redirect as if the transaction were still pending.

To avoid loops:

1. Explicitly map source and destination of every redirect, including success, cancellation, and error cases.
2. Ensure the destination URL does not re-trigger the exact same redirect condition.
3. Use business state/idempotency keys to handle callbacks delivered multiple times.
4. Provide a safe fallback destination when return parameters are missing or invalid.
5. Log flow ID, state, normalized redirect target, and correlation ID for diagnostics; never log tokens or sensitive data.

With POST forms, consider POST/Redirect/Get behavior to avoid browsers resending operations on refresh. Still, redirects do not replace idempotency: clients, proxies, or external providers can still resend requests.

## 10. Testing Parameters and Redirect Targets

URL/navigation testing should cover input data, generated destinations, and browser behavior:

| Scenario | What to verify |
| --- | --- |
| Flow launches with valid `bookingId` | Service loads the right record and checks access permissions. |
| Missing `bookingId` | Flow moves to defined notification or fallback state. |
| Malformed `bookingId` | No unhandled runtime crash; data is intentionally rejected. |
| Redirect to confirmation page | Target URL has expected path and required query parameters. |
| `destination` parameter outside allowlist | Service returns a safe fallback target. |
| Redirect URL contains special characters | Query parameters are properly encoded without splitting into unintended params. |
| Forged payment callback `status=success` | Verification service fails; order is not marked paid. |
| Valid callback delivered repeatedly | Transaction is recorded only once. |
| Flow redirect to nonexistent flow | Test catches registry/URL mapping mismatch. |
| Redirect loop | Test or integration test verifies navigation sequence terminates. |

In flow execution tests, populate request parameters on `MockExternalContext`, start the flow, and assert states and scopes. For redirects, use MVC integration tests to verify status codes, `Location` headers, and encoded URLs. Do not only assert redirect strings in service unit tests; verify the handler actually produces the expected HTTP response.

For allowlists, test values such as `https://trusted.example.attacker.invalid`, `//attacker.invalid`, `javascript:alert(1)`, URLs with user-info, and paths containing encoded characters. All of them must be rejected or mapped to a safe destination. For callbacks, test invalid signatures, transactions mismatched to orders, mismatched amounts, and duplicate requests.

## 11. Pre-Release Checklist for Flows

- Have flow IDs, business query parameters, event parameters, and execution keys been clearly separated?
- Are URL parameters validated for format, access permissions, and business state?
- Is data needed across multiple states stored in an appropriate scope?
- Was transition, subflow, `flowRedirect:`, or `externalRedirect:` chosen intentionally for the purpose?
- Do redirect targets come from a server-side allowlist or trusted source?
- Are query parameters encoded and free of secrets or sensitive data?
- Are callbacks from external systems verified for signature and idempotency?
- Is there a fallback target for missing/invalid parameters or unavailable target flows?
- Have `Location` headers, URL mappings, redirect loops, and duplicate requests been tested?

When these conditions are met, URLs become a controlled navigation interface between the browser, flow executions, and connected systems. Spring Web Flow continues managing workflow states and events; services validate data and permissions; and redirects solely direct users to destinations permitted by the application.
