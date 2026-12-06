# Controlling Redirects, Expressions, and Rendered Data

In the **Flow Security** chapter, this lesson focuses on three boundaries prone to vulnerabilities in Spring Web Flow applications: request-controlled redirect URLs, expressions evaluated within the flow, and data rendered to views. A multi-step flow can retain state across requests, receive inputs from browsers or external systems, and use that data to invoke services and generate HTML pages. Every step must define which data is trusted, who is authorized to perform actions, and what data must be encoded before rendering.

Spring Web Flow models journeys with states, events, transitions, and subflows; Spring MVC handles requests and view rendering. Flow XML definitions and SpEL expressions are server-side configuration code, whereas query parameters, form fields, callbacks, and user inputs are untrusted input. Never let untrusted input dictate where redirects go, what expression code executes, or what raw HTML is injected into pages.

## 1. Identifying the Trust Boundaries of a Flow

A booking workflow may receive `bookingId` from the URL, receive guest name and notes from a form, call a service to check permissions, and display booking details. Data can be classified by source:

| Data | Source | How to Handle |
| --- | --- | --- |
| Flow definitions and SpEL in XML | Deployed application code | Review like source code; restrict beans and permissions expressions can invoke. |
| Query parameters and form fields | Browser | Treat as untrusted data; validate type, size, format, and business rules. |
| Callbacks from external systems | External providers or clients | Verify signatures/status via service; never trust a standalone `status` parameter. |
| Data in flow scope | Retained across multiple execution states | Control lifecycle, access rights, and stored content; stored data is not automatically safe. |
| Content displayed in views | Model, request, or service | Encode according to HTML/attribute/URL/JavaScript context before rendering. |
| Redirect targets | Configuration or request selection | Use only server-approved destinations; never redirect directly to arbitrary URLs. |

An overarching principle is **validate where data is consumed**. The fact that a value is already stored in `flowScope` does not prove it is valid; it may have originated from an earlier request. Similarly, passing through one view state does not prove the user has permission to execute an action in the next state.

## 2. Controlling Redirect Targets with an Allowlist

An open redirect vulnerability occurs when an application takes a URL from a request and redirects the browser to it without validation. Example:

```text
/booking/complete?returnUrl=https://fake-login.example.invalid
```

If the flow uses `requestParameters.returnUrl` directly, an attacker can craft a link bearing the application's trusted domain that sends users to a phishing site once clicked.

Map a selection key to server-managed destinations instead:

```java
public class RedirectTargetService {

    private static final Map<String, String> TARGETS = Map.of(
            "summary", "/booking/summary",
            "home", "/home"
    );

    public String resolve(String destination) {
        return TARGETS.getOrDefault(destination, "/booking/complete");
    }
}
```

The flow accepts only a key such as `summary` or `home`, then uses the mapped destination:

```xml
<action-state id="resolveReturnTarget">
    <evaluate expression="redirectTargetService.resolve(requestParameters.destination)"
              result="flowScope.returnPath" />
    <transition to="leaveFlow" />
</action-state>

<end-state id="leaveFlow"
           view="externalRedirect:#{flowScope.returnPath}" />
```

In this example, `returnPath` only accepts internal paths from a fixed map. If business requirements demand redirecting to an external domain, parse the URI and check scheme, host, and port against an exact allowlist. Reject protocol-relative URLs like `//host`, dangerous schemes like `javascript:` or `data:`, user-info segments, spoofed hostnames, and encodings that could skew validation. Never use naive string checks like `startsWith("https://trusted.example")` to validate hostnames.

For internal paths, normalize the path and verify the destination stays within allowed bounds. If the parameter is missing or invalid, use a safe fallback target. Never feed a user-supplied `returnUrl` directly into `externalRedirect:` or `flowRedirect:`.

## 3. Separating Data from SpEL Expressions

Spring Web Flow uses expressions to read scopes, invoke beans, and decide transitions. A valid example is an expression statically written in the flow definition:

```xml
<decision-state id="checkBooking">
    <if test="bookingAccessService.canView(flowScope.bookingId, currentUser.id)"
        then="showBooking"
        else="accessDenied" />
</decision-state>
```

`bookingAccessService` is an application-controlled bean; the expression calls a narrow method to check permissions. The request supplies only `bookingId` as an input value. Never turn request input into part of expression code.

**Never evaluate a user-submitted string as a SpEL expression.** Avoid practices such as:

```java
// Unsafe: user data is treated as expression code.
Expression expression = parser.parseExpression(request.getParameter("rule"));
Object result = expression.getValue(evaluationContext);
```

When users can control an expression string, they may access properties or invoke unintended methods depending on the evaluation context configuration. Instead, accept a selection code with a fixed set of values and map it to permitted behavior:

```java
public enum BookingAction {
    REVIEW, CANCEL, RESTART
}

public BookingAction parseAction(String value) {
    try {
        return BookingAction.valueOf(value);
    } catch (IllegalArgumentException | NullPointerException ex) {
        return BookingAction.REVIEW;
    }
}
```

If an application lets administrators configure conditions, define a constrained DSL or typed condition model; never allow end users to submit arbitrary SpEL. Expression configurations stored in a database must also be treated as high-risk input if users allowed to edit data are not simultaneously authorized to execute code.

## 4. Restricting Beans and Methods a Flow Can Call

Flow expressions typically call beans by name, such as `bookingService.confirm(...)`. Expose only necessary beans to the context and keep methods narrowly scoped. Never create a utility bean with access to the entire application context, filesystem, shell, or administrative operations and let flows invoke it freely.

Example service enforcing server-side authorization:

```java
public class BookingService {

    public Booking confirm(Long bookingId, UserPrincipal actor) {
        Booking booking = repository.findById(bookingId)
                .orElseThrow(BookingNotFoundException::new);

        if (!authorizationService.canConfirm(actor, booking)) {
            throw new AccessDeniedException("Not authorized to confirm booking.");
        }

        return confirmationService.confirm(booking);
    }
}
```

The flow may invoke this method in an action state, yet the service must still validate permissions and business state. Never accept a request-supplied `actorId` in place of the authenticated principal. Never rely on the **Confirm** button being hidden in the view to protect an action; users can send requests directly.

Methods invoked from SpEL should have explicit parameter types, validate inputs, return domain results, and avoid unexpected side effects when used solely for condition checks. Avoid calling data-mutating methods inside `decision-state` or rendering expressions, since expressions may be evaluated at unpredictable times and cause hard-to-test behavior changes.

## 5. Protecting Data in Scopes and Flow Executions

`flowScope` retains data across states in a flow execution; `conversationScope` can share data between parent flows and subflows. Data stored in scopes is typically managed by the application's execution/session mechanism. That does not automatically mean the data is encrypted, properly access-controlled, or safe to retain indefinitely.

Key principles:

- Store only fields needed for upcoming steps; prefer IDs or compact DTOs over large entities with many attributes.
- Never store passwords, OTP codes, access tokens, refresh tokens, or sensitive payment data in flow scope longer than necessary.
- Never place secrets in query strings, hidden fields, or browser-rendered output.
- Re-check ownership and execution permissions in services at every sensitive action; never assume an execution key equals access permission.
- Define behavior for session expiration, resubmitted stale flow executions, and multi-tab usage.
- Never dump entire flow scopes or request parameters into debug logs.

The flow execution key resumes a specific execution. It is not a CSRF token, not an access token, and does not replace authentication/authorization. Protect session cookies with appropriate flags such as `HttpOnly`, `Secure` over HTTPS, and `SameSite` per app needs; use Spring Security session management to handle session fixation and logout.

## 6. Protecting State-Changing Requests with CSRF

Events such as `confirm`, `cancel`, `delete`, or `pay` mutate business state. They must be sent via POST and protected by CSRF tokens when using Spring Security. Never use GET to perform data-modifying operations.

Example JSP form with Spring Security taglib:

```jsp
<%@ taglib prefix="sec" uri="http://www.springframework.org/security/tags" %>

<form method="post">
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <sec:csrfInput />
    <button type="submit" name="_eventId_confirm" value="true">
        Confirm
    </button>
</form>
```

The `csrfInput` tag renders the token per Spring Security configuration. If your app uses another form rendering mechanism, ensure tokens travel with requests under the exact parameter/header name expected by the CSRF filter. Test real requests through Spring MVC and Spring Web Flow to ensure the filter chain does not unexpectedly bypass flow endpoints.

Never disable CSRF just to get a flow event working. Fix the HTTP method, token, matchers, and filter ordering instead. For payment gateway callbacks or server-to-server webhooks, verify provider signatures and callback protocols; never apply broad CSRF exemptions across all endpoints.

## 7. Encoding Data Before Rendering

Cross-site scripting (XSS) occurs when untrusted data is rendered as executable HTML or JavaScript. For example, a user enters a note:

```text
<img src=x onerror=alert(1)>
```

If the view prints that string as raw HTML, the browser can execute the event handler. Encode according to context:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<p class="booking-note">
    <c:out value="${booking.note}" />
</p>
```

`c:out` escapes basic XML/HTML characters by default when outputting content. For values placed inside HTML attributes, URLs, or JavaScript, use encoding specific to that context; never treat HTML escaping as a universal solution for all contexts. Prefer placing data in text nodes, avoid generating inline JavaScript from dynamic data, and use appropriate encoder libraries such as OWASP Java Encoder when needed.

Never render user data via raw HTML output features such as `escapeXml="false"`, `innerHTML`, or unescaped template modes unless the content has been sanitized by a dedicated allowlist HTML sanitizer. If rich text is permitted, explicitly define allowed tags/attributes, strip scripts, event handlers, and dangerous URL schemes, and test with real payloads.

## 8. Protecting URLs and Displayed Data from Leaks

Query strings can appear in browser history, access logs, proxy logs, analytics, and `Referer` headers. Never pass passwords, OTPs, tokens, card numbers, or sensitive personal data through URLs. For post-completion redirects, pass only non-sensitive reference IDs and load data through a permission-checking service.

When displaying error details or flow status:

- Never expose stack traces, internal class names, SQL, filesystem paths, or configuration details in views.
- Never display tokens or hidden field values inside error messages.
- Use message codes and friendly messages; write technical details to controlled logs.
- Set `Cache-Control: no-store` on pages containing sensitive data when appropriate for app policy.
- Use HTTPS for all sessions and redirects involving credentials.

Error messages should tell users what to do next without revealing whether an account, order, or private resource exists if doing so poses an enumeration risk.

## 9. Security Testing for Flows

Tests must cover both normal flows and manually crafted requests:

| Scenario | Expected Result |
| --- | --- |
| `returnUrl` points to domain outside allowlist | Flow uses safe fallback destination; never redirects to user-chosen domain. |
| `returnUrl` like `//attacker.example` or `javascript:` | Rejected. |
| Request submits arbitrary SpEL string | Treated as plain data; never parsed/evaluated. |
| Request swaps `bookingId` to another user's resource | Service denies access; no data leaked. |
| State-changing event sent without CSRF token | Spring Security rejects request per config. |
| GET sent to confirmation endpoint | No side effect occurs. |
| Note contains HTML/script tags | Content encoded or sanitized per policy; never executes in browser. |
| Expired session or stale execution key | User receives safe expiration handling; cannot access stale data. |
| Payment callback forges `success` | Payment not confirmed if signature/status invalid. |
| Service error or exception | View exposes no stack trace, token, or sensitive data. |

For redirects, check both status codes and `Location` headers in MVC integration tests. For CSRF, test missing, invalid, and valid tokens. For authorization, swap the request ID for another user's ID. For XSS, submit payloads in displayed fields and verify the browser renders them as text without creating elements or running scripts.

Also test scenarios where a user opens two tabs or resubmits the `confirm` event. Services must enforce valid business state and idempotency for operations with side effects; a valid flow execution alone does not prevent duplicate requests.

## 10. Pre-Production Checklist

- Redirect targets come from a server-side allowlist with a safe fallback.
- Request parameters are never concatenated into SpEL or executable code.
- Beans callable from expression contexts have narrow scope and explicit input validation.
- Services check permissions at every sensitive operation rather than relying on UI state.
- Flow scope holds only essential data and never retains secrets unnecessarily.
- Execution keys are never treated as CSRF tokens or authorization proof.
- Data-modifying events use POST and are CSRF-protected per Spring Security config.
- Displayed data is contextually encoded; rich text is sanitized via an allowlist.
- URLs and logs contain no tokens or sensitive personal data.
- Tested for open redirect, expression injection, IDOR, CSRF, XSS, session expiry, and duplicate requests.

When these boundaries are protected, Spring Web Flow can orchestrate multi-step journeys without letting untrusted input dictate expression code, redirect targets, or executable HTML content. The flow handles states and transitions; services verify permissions and business logic; views display validated and contextually encoded data.
