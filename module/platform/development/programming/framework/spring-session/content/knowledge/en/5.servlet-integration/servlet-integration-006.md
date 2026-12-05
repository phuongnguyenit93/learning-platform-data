# request.getSession(), getSession(false), and When Sessions Are Created

In Servlet applications, `HttpServletRequest.getSession()` is the standard way to obtain the session for the current request. However, this method can create a new session if the request is not yet associated with a valid session. If an endpoint only needs to read optional state, accidentally creating a session can inflate the number of sessions in Redis or JDBC, issue unnecessary cookies, and make session lifecycles harder to control.

Spring Session replaces the Servlet container's local session storage with a shared repository such as Redis or JDBC. Applications can continue using the familiar `HttpSession` API, but you need to understand clearly when a request looks up an existing session, when it creates a new one, and when the session is saved to the repository.

## Objectives

After this lesson, you will be able to:

- Distinguish between `getSession()`, `getSession(true)`, and `getSession(false)`.
- Choose the appropriate access method when reading or writing session state.
- Explain when a session is created, saved to the repository, and when the session ID is sent back to the browser.
- Identify components that can trigger session creation indirectly.
- Avoid unintended session creation and test this behavior in applications using Spring Session.

## 1. Three Ways to Call It and What They Mean

The Servlet API provides two method signatures:

~~~java
HttpSession getSession();
HttpSession getSession(boolean create);
~~~

`getSession()` is equivalent to `getSession(true)`. The `create` parameter determines whether to create a new session if the request does not already have a valid one.

| Call | When request already has a valid session | When request has no valid session |
|---|---|---|
| `request.getSession()` | Returns current session | Creates and returns a new session |
| `request.getSession(true)` | Returns current session | Creates and returns a new session |
| `request.getSession(false)` | Returns current session | Returns `null`, does not create a session |

Example:

~~~java
HttpSession session = request.getSession();       // May create a session
HttpSession same = request.getSession(true);      // May create a session
HttpSession existing = request.getSession(false); // Does not create a session
~~~

In application code, treat `getSession()` as an operation capable of writing state. Even if the code only intends to read an attribute, it can still create a session when none exists yet. `getSession(false)` is appropriate when a session is optional and the code only wants to read if the session already exists.

`getSession(false)` can return a session already found from the repository by the request wrapper. It does not mean "never access the data store"; if the request carries a valid session ID, Spring Session may need to look up the corresponding session. What is guaranteed is that this call will not request creating a new session when none is found.

## 2. How Does a Request Look Up and Create a Session?

Conceptually, the processing flow in a Servlet application using Spring Session proceeds as follows:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant A as Controller or Filter
    participant R as Redis or JDBC
    B->>F: HTTP request, possibly with session ID
    F->>F: Wrap request/response
    F->>A: Forward wrapped request
    A->>F: getSession(false) or getSession()
    alt Valid session ID exists
        F->>R: Look up session by ID when needed
        R-->>F: Existing session
        F-->>A: Return HttpSession
    else No session and create=false
        F-->>A: Return null
    else No session and create=true
        F->>F: Create new session in request
        F-->>A: Return new HttpSession
    end
    A->>F: Write attributes or continue processing
    F->>R: Save session before response commits
    F-->>B: Response, possibly with session ID cookie
~~~

The diagram shows the overall flow. Specific details of loading, saving, and issuing the session ID depend on the repository, configuration, and `HttpSessionIdResolver`.

With Spring Session, `SessionRepositoryFilter` wraps the request and response to map the Servlet API onto the repository. This filter provides the `HttpSession` object managed by Spring Session. When the application calls `getSession(false)` or `getSession()`, the request wrapper checks the session attached to the request and may look up the session by the ID obtained by the resolver.

If no session is found:

- With `getSession(false)`, the result is `null`.
- With `getSession()` or `getSession(true)`, the request wrapper creates a new session within the request context.

A new session can exist in the request wrapper's memory before being written to Redis or JDBC. Spring Session typically saves changes when the response is committed; the response wrapper may perform the save operation right before the response is actually sent. Therefore, the moment `getSession()` is called and the moment session data is durably persisted to the repository are two distinct points in time.

## 3. Session Creation Time Differs from Session Save Time

There are three points in time to distinguish:

1. **Creating the session object:** occurs when the application or framework requests a session, usually via `getSession()` or `getSession(true)` when no valid session exists.
2. **Saving the session to the repository:** Spring Session saves the session according to the request/response commit mechanism and the repository's save policy. Saving can happen just before the response is committed.
3. **Browser receiving the session ID:** the resolver writes the session ID to the response, typically as a cookie. The browser can only send the ID back if the response actually reaches the client and the cookie is accepted.

Consequently, calling `getSession()` does not mean a durable record immediately exists in Redis or JDBC on that exact line, nor does it guarantee the browser has received the cookie. If the request fails before the response completes, or if the response already committed before the application created the session, saving and sending the cookie may not happen as expected.

Do not create a session late after writing the response body or committing the response. Determine session needs before the response is flushed or committed. With Spring Session, the response wrapper coordinates saving the session before the response commits in normal flows, but applications must still avoid custom flows that create sessions after response headers can no longer be modified.

### 3.1. Creation Time and creationTime

Once a session is created, its creation timestamp can be read via `session.getCreationTime()`. The returned value is Unix epoch time in milliseconds. This is the time the session was created, not when it was first saved to the data store or when the cookie reached the browser.

~~~java
HttpSession session = request.getSession();
long createdAtMillis = session.getCreationTime();
Instant createdAt = Instant.ofEpochMilli(createdAtMillis);
~~~

Only call the code above when business logic truly needs a session. If you only want to render a public page and do not need session state, do not create a session just to record an access timestamp.

## 4. Using getSession(false) When Reading Optional Session State

Suppose a product page displays the item count in a cart if the user already has a cart. New visitors should still be able to view the page without creating a session.

~~~java
@GetMapping("/products/{id}")
public String product(
        @PathVariable long id,
        HttpServletRequest request,
        Model model) {

    Product product = productService.findById(id);
    model.addAttribute("product", product);

    HttpSession session = request.getSession(false);
    if (session != null) {
        Object cart = session.getAttribute("cart");
        model.addAttribute("cart", cart);
    }

    return "products/detail";
}
~~~

This code does not create a session merely because a visitor views a product detail page. If the request already carries a valid session ID, the code can read attributes from that session. If there is no session, the UI still displays the product details and skips the cart information.

For shared logic, you can extract optional reads:

~~~java
public Optional<Object> findSessionAttribute(
        HttpServletRequest request, String attributeName) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return Optional.empty();
    }
    return Optional.ofNullable(session.getAttribute(attributeName));
}
~~~

Do not use `getSession()` inside a helper meant solely for reading attributes. If the helper is called from multiple endpoints, a hidden session-creation call can inflate session counts without callers noticing.

## 5. Using getSession() When Business Logic Needs to Start Session State

When a user performs an action requiring persistent state, such as adding an item to a shopping cart, the application can proactively create a session:

~~~java
@PostMapping("/cart/items")
public String addToCart(
        @RequestParam long productId,
        HttpServletRequest request) {

    HttpSession session = request.getSession(true);
    Cart cart = (Cart) session.getAttribute("cart");
    if (cart == null) {
        cart = new Cart();
    }

    cart.add(productId);
    session.setAttribute("cart", cart);
    return "redirect:/cart";
}
~~~

In this example, session creation is tied to a clear business action. If a session already exists, the code retrieves it; if not, Spring Session creates a new session and the cart attribute is stored in it.

An important point is not to create a session merely to store data that can be handled within the current request. For example, search parameters used only to return results in the same request usually belong in local variables or the request model, not in `HttpSession`.

## 6. Inspecting Sessions and Session IDs Without Creating a New Session

The Servlet API provides helper methods to inspect a request's session ID:

~~~java
String requestedId = request.getRequestedSessionId();
boolean fromCookie = request.isRequestedSessionIdFromCookie();
boolean valid = request.isRequestedSessionIdValid();

HttpSession session = request.getSession(false);
boolean hasSession = session != null;
~~~

These methods answer different questions:

| Method | Meaning |
|---|---|
| `getRequestedSessionId()` | Gets the session ID carried by the request under the configured session-identification mechanism; may be `null` |
| `isRequestedSessionIdFromCookie()` | Indicates whether the ID was sent by the request via a cookie per the Servlet API |
| `isRequestedSessionIdValid()` | Indicates whether the requested session ID is valid according to the container/repository at the time of checking |
| `getSession(false)` | Gets the existing session attached to the request; returns `null` if none exists, without creating a new session |

`requestedId != null` does not prove the session still exists. A cookie may contain an expired ID, a logged-out ID, or one no longer in the repository. In that case, `getSession(false)` can return `null` and `isRequestedSessionIdValid()` returns `false`.

Applications can use this information for diagnostics, but should not log full session IDs. If log correlation is needed, use a hashed or safely processed identifier, and avoid logging sensitive tokens or cookies.

Do not use the presence of a session as proof that the user is logged in. A session may have been created for an anonymous cart, a CSRF token, flash attributes, or another feature. Authentication state must be checked via Spring Security or the authentication mechanism used by the application.

## 7. Components That Can Create Sessions Indirectly

An application can create sessions even when controllers never call `getSession()` directly. Common culprits include:

| Component | Why it may create or use a session |
|---|---|
| Spring Security | Some configurations store `SecurityContext`, saved requests to resume after login, or CSRF tokens in `HttpSession` |
| Spring MVC `@SessionAttributes` | Promotes specified model attributes to the session for use across multiple requests |
| Flash attributes | Temporary storage across a redirect and the subsequent request typically uses a session-backed `FlashMap` |
| JSP | JSPs by default can reference the session via the implicit object; pages not needing sessions can configure `session="false"` |
| Third-party libraries or custom filters | May call `request.getSession()` during request processing |

Actual behavior depends on version and configuration. For instance, Spring Security can defer session creation until a feature needing state persistence is triggered. A public page can still create a session if a filter, template, or library accesses the session during rendering.

When you observe session cookies appearing on endpoints that should not need sessions, inspect the entire chain of filters, interceptors, controllers, views, and invoked libraries. Look for calls to `getSession()`, `getSession(true)`, `setAttribute`, or features that store state indirectly.

### 7.1. Checking JSPs That Do Not Need Sessions

If a JSP only renders public content and does not use the session implicit object, you can disable sessions for that page:

~~~jsp
<%@ page session="false" %>
~~~

This prevents the JSP from requesting a session solely because of its default page directive. Only set `session="false"` when the page genuinely does not need a session; if JSP code or tag libraries depend on the session, adjust them first.

## 8. Impact on Spring Session and Shared Repositories

With Spring Session, the number of sessions created directly impacts Redis or JDBC. A public request accidentally calling `getSession()` can create a new session and force the repository to persist data, issue a session ID, track TTL, and clean up expired sessions.

For example, if the home page is loaded by 100,000 unauthenticated visitors and every render creates a session, the system can generate huge numbers of sessions even though most users never use stateful features. The impacts include:

- Increasing the number of session keys or records in Redis/JDBC.
- Increasing write, update, and cleanup operations.
- Increasing cookie traffic in requests and responses.
- Making active-session metrics no longer approximate the number of users who actually need state.
- Increasing storage costs and making anomalous session investigations harder.

With Redis, each session can create a set of keys/fields and metadata depending on repository structure. With JDBC, sessions and attributes can create corresponding rows in Spring Session tables. Specifics depend on the repository and configuration, but the general principle is that reducing unnecessary session creation reduces storage workload.

Spring Session enables multiple instances to share a repository, but that does not mean every request needs a session. Create sessions only in business flows that require state across multiple requests.

## 9. Filter Order and When HttpSession Is Accessed

`SessionRepositoryFilter` must run before other filters that need to use `HttpSession`. Once this filter wraps the request/response, session calls in downstream filters are routed to the Spring Session repository.

With Spring Boot auto-configuration, filter registration order is usually configured automatically. If you register filters manually or configure Spring Session manually, verify the actual order. A filter running before `SessionRepositoryFilter` may access the Servlet container's local session, while a downstream controller accesses the session managed by Spring Session. This leads to inconsistent state or unexpected session IDs.

In a typical chain:

1. The request enters the Servlet container.
2. `SessionRepositoryFilter` wraps the request and response.
3. Security filters, application filters, and `DispatcherServlet` process the wrapped request.
4. Controllers or frameworks access `HttpSession`.
5. The response commits; Spring Session finishes saving the session and handles the session ID via the resolver.

If a filter needs to inspect an existing session without creating a new one, use `request.getSession(false)`. If a filter needs to create a session for a specific reason, document that reason in the design and test its behavior across all instances.

## 10. Combining with Login, Logout, and Session Fixation

Do not use `getSession()` to decide whether a user is logged in. Having a session only proves the request has a working session. A session could have been created before login or belong to an anonymous visitor.

In a Spring Security application, use `SecurityContextHolder`, `Authentication`, or configured authorization mechanisms to determine identity and access rights. Spring Security may store `SecurityContext` in the session depending on the persistence policy. Upon successful login, session fixation protection strategies may rotate the session ID or migrate the session; this is part of the security flow and should not be replaced by ad-hoc session creation.

On logout, Spring Security typically clears `SecurityContext` and invalidates the session per logout configuration. If code needs to access the session before logout, use `getSession(false)` to avoid creating a new session just to delete it:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

In an application integrated with Spring Security, prefer Spring Security's logout configuration so handlers, repositories, and related cleanup mechanisms run in the right order. The snippet above only illustrates a simple Servlet app managing logout manually.

## 11. Testing When Sessions Are Created

There should be tests proving that public endpoints do not create sessions, while business endpoints create sessions at the right time.

### 11.1. Unit Testing with MockHttpServletRequest

A mock Servlet request can verify API semantics:

~~~java
@Test
void getSessionFalseDoesNotCreateSession() {
    MockHttpServletRequest request = new MockHttpServletRequest();

    assertNull(request.getSession(false));
    assertNull(request.getSession(false));
}

@Test
void getSessionCreatesSessionWhenMissing() {
    MockHttpServletRequest request = new MockHttpServletRequest();

    HttpSession session = request.getSession();

    assertNotNull(session);
    assertSame(session, request.getSession(false));
    assertSame(session, request.getSession(true));
}
~~~

This unit test verifies the behavior of the mock request. It does not prove that a session was saved to Redis/JDBC or that a cookie was sent over HTTP.

### 11.2. Integration Testing with Spring Session

To verify the repository, run the application with the proper Spring Session configuration and a test store:

1. Send a request without a cookie to a public endpoint; confirm the response does not issue a session cookie if the endpoint and all filters/views do not need a session.
2. Send a request to an endpoint that only calls `getSession(false)`; confirm no session exists and no new session is created in the repository.
3. Send a request to an endpoint that creates a session and writes an attribute; confirm the response issues a session ID per the active resolver.
4. Send a follow-up request with the session ID; confirm the endpoint reads the saved attribute.
5. Send a request with an invalid ID or an expired-TTL session; confirm the application treats it as having no session.
6. Test across two instances sharing Redis/JDBC to confirm a new session can be read from the other instance.

When checking cookies, do not look only at the `Set-Cookie` header of a single response. Track both the client cookie jar and the follow-up request to verify the client actually sends back the session ID. If the application uses a header resolver or custom resolver, check the corresponding mechanism instead of assuming cookies.

### 11.3. Monitoring in Development Environments

In test or staging environments, you can add temporary logging to record:

- Which endpoint triggers session creation.
- Whether an existing session was present before processing.
- Whether the session ID was recognized by the resolver, while avoiding logging raw ID values.
- Whether the response issued a session cookie or session header.
- When the repository writes the new session.

Do not leave verbose session logging enabled long-term in production if unnecessary. Never log attribute contents, tokens, credentials, or complete cookies.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Public pages always issue a session cookie | Controller, JSP, filter, or framework triggers session creation | Locate indirect session access points; switch to `getSession(false)` if reading optionally |
| Repository holds many sessions despite few logged-in users | Sessions created by anonymous requests, CSRF, flash attributes, or request caches | Identify features needing sessions; create sessions only in stateful flows |
| `getSession(false)` returns `null` even though the browser sends a cookie | Session ID expired, logged out, wrong namespace, or repository cannot find session | Check resolver, TTL, repository, and cookie; handle as a non-existent session |
| Session is created, but the next request cannot reuse it | Response failed to send session ID, cookie blocked, or resolver config differs across instances | Check `Set-Cookie`, domain/path/SameSite/Secure, and resolver on every instance |
| A filter sees a different session from controllers | Filter runs before `SessionRepositoryFilter` or a parallel local session configuration exists | Fix filter order and verify only one session management mechanism is active |
| After logout, the next request immediately gets a new session | A downstream filter or framework creates a new session after the old one is invalidated | Check logout ordering and downstream components accessing the session |

## 13. Checklist When Using getSession in Code

- [ ] Use `getSession(false)` when a session is optional and you only need to read existing state.
- [ ] Only use `getSession()` or `getSession(true)` when business logic genuinely needs to create session state.
- [ ] Do not use the existence of a session to conclude that a user is logged in.
- [ ] Inspect filters, interceptors, JSPs, flash attributes, and frameworks that can create sessions indirectly.
- [ ] Ensure `SessionRepositoryFilter` runs before filters that need `HttpSession`.
- [ ] Understand that creating the session object, saving to the repository, and sending the session ID happen at different times.
- [ ] Do not create sessions after the response has committed.
- [ ] Test requests without cookies, with valid cookies, with expired cookies, and across multiple instances.
- [ ] Do not log session IDs or sensitive data.

In a Spring Session application, choosing between `getSession()` and `getSession(false)` decides whether a request is allowed to create new state. Using `getSession(false)` for optional reads, creating sessions intentionally in stateful business flows, and testing both repository save timing and session ID delivery keeps session counts, cookies, and multi-instance application behavior under control.
