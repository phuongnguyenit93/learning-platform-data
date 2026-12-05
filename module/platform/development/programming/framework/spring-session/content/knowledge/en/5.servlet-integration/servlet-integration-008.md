# Saving Sessions at Request Completion or Before Response Commit

In a Servlet application using Spring Session, session data is stored through a SessionRepository such as Redis or JDBC. The application continues interacting with HttpSession via the Servlet API, while Spring Session is responsible for synchronizing session state with the repository. A critical aspect of this integration is save timing: session changes are typically written when the request finishes or right before the response is committed, so session cookies and session data are updated in time before the response leaves the server.

Understanding this timing helps prevent bugs such as redirecting to the next page only to find the newly added data missing, sending a response without setting the session cookie, or mutating session attributes after the processing flow has already ended.

## 1. Two Moments to Understand: Request Completion and Response Commit

**Request completion** is when the filter chain and servlet finish processing the current request. At this stage, Spring Session can save a session created or modified during the request.

**Response commit** is when the container begins sending the response status, headers, and body to the client in a way that can no longer be arbitrarily altered. Before this moment, the application can add headers, cookies, or adjust status codes. After the response has committed, adding a session ID cookie or modifying headers may have no effect.

These two moments can occur in different orders. For small responses, the application may finish processing before the container commits the response. For redirects, sendError, flushBuffer, or writing enough content to fill the buffer, the response can commit while the request is still executing. Therefore, Spring Session needs a mechanism to save the session before the response is committed, in addition to saving when the processing chain ends.

For example, an endpoint adds an item to the cart and redirects:

~~~java
@PostMapping("/cart/items")
public String addItem(HttpServletRequest request) {
    HttpSession session = request.getSession();
    Cart cart = (Cart) session.getAttribute("cart");

    if (cart == null) {
        cart = new Cart();
    }

    cart.add("BOOK-01");
    session.setAttribute("cart", cart);

    return "redirect:/cart";
}
~~~

When Spring MVC processes the redirect result, the response may be sent via sendRedirect. Spring Session must save the cart data and set the session cookie before the redirect response commits. The browser receives the redirect and sends a new GET request with the cookie; the new request can load the session and read the updated cart.

If session data were only written after the response had already committed, the next request could arrive before the new data was saved, or the client might not receive the necessary cookie. This is why the integration mechanism monitors the response commit process as well.

## 2. How Does Spring Session Intercept the Servlet Request?

In a Servlet application, the central component is SessionRepositoryFilter. This filter wraps HttpServletRequest and HttpServletResponse with Servlet API-compatible wrappers. When a controller or Spring Security calls request.getSession(), the wrapper returns a session managed by Spring Session instead of letting the application interact directly with the container's local session.

High-level flow:

    Browser
        |
        | Request with session ID cookie
        v
    SessionRepositoryFilter
        |
        | Read ID and load session from repository
        v
    Spring Security and other filters
        |
        v
    DispatcherServlet / Controller
        |
        | Create or modify HttpSession
        v
    Response wrapper monitors commit operations
        |
        | Save session and write cookie if needed
        v
    Servlet container commits response
        |
        v
    Browser receives response and cookie

The filter has two important control points:

1. It holds a reference to the session loaded or created during the request and tracks change state.
2. It can trigger saving the session when the response is about to commit and when the filter chain finishes.

Saving the session and writing the cookie are closely related, yet they are two distinct operations. The repository stores session data on the server; the cookie sends the session ID back to the browser so subsequent requests find the session again. If a new session was created, the response needs the corresponding cookie. If an existing session keeps its ID, the response normally does not need to generate a new ID unless an ID-rotation or cookie-renewal strategy is active.

Spring Session keeps familiar Servlet API calls working, but that does not mean all response operations are deferred. When the response is about to commit, the filter must save the session before handing commit control back to the container.

## 3. Saving the Session Before Response Commit

A response can commit via multiple paths, not only when a controller method returns. Operations that commonly trigger a commit include:

- Calling HttpServletResponse.sendRedirect().
- Calling HttpServletResponse.sendError().
- Calling ServletResponse.flushBuffer().
- Writing response data that fills the container's buffer.
- Closing the writer or output stream in scenarios where the container completes the response.

Spring Session's response wrapper intercepts relevant commit operations. Before delegating the commit operation to the underlying response, the wrapper asks the request wrapper to complete saving the session. Afterward, any necessary session ID cookie is written to headers before the container sends headers and body.

Example of the desired order:

1. Controller obtains the current session.
2. Controller modifies the cart attribute.
3. Controller returns a redirect.
4. Redirect handling calls sendRedirect.
5. Spring Session saves the session and updates any required cookie.
6. The underlying response commits.
7. The browser receives the redirect and the new or existing cookie.

This also explains why you should not write or flush the response too early and then create a session afterward. Once the response has committed, the server cannot guarantee the cookie can be added to that response. Create or modify the session before any operation capable of committing the response.

## 4. Saving the Session When the Request Processing Chain Finishes

Not every request commits the response early. For normal responses, Spring Session can also save the session when filter chain execution finishes. This serves as the final checkpoint for changes produced by controllers or filters throughout the request.

A simple example:

~~~java
@GetMapping("/preferences/theme")
public String chooseTheme(
        @RequestParam String theme,
        HttpServletRequest request) {

    HttpSession session = request.getSession();
    session.setAttribute("theme", theme);

    return "Theme updated";
}
~~~

If the response did not commit while the controller was running, the session can be saved when the filter finishes processing the request. Then the next request carrying the session cookie loads the theme attribute.

Saving at the end of the request creates a natural boundary: the application performs session reads/writes during processing, and then Spring Session synchronizes the final state to the repository. This avoids writing to the data store on every single setAttribute call when the repository uses flush-on-save mode.

However, the end of a request is not a cross-system business transaction. If a controller writes data to a business database and saving the session later fails, the two operations do not automatically roll back together. The application must design error handling and consistency according to business requirements.

## 5. Distinguishing FlushMode and SaveMode

Spring Session has two configuration groups related to how sessions are written. They answer two different questions.

**FlushMode** determines when session changes are pushed to the data store:

| Mode | Meaning | Common impact |
|---|---|---|
| ON_SAVE | Writes changes when the repository is instructed to save the session | Reduces write operations; changes are batched until the save point |
| IMMEDIATE | Writes changes as early as possible when they occur | Data is pushed earlier, though write operations may increase |

With Servlet integration, ON_SAVE is usually appropriate when you want to batch changes and save at request completion or before response commit. IMMEDIATE is useful when changes need to be written earlier, though I/O cost and concurrent update behavior must be weighed.

**SaveMode** determines which attributes are written when saving a session:

| Mode | Meaning |
|---|---|
| ON_SET_ATTRIBUTE | Writes attributes that were set or updated in the session per the repository's tracking mechanism |
| ON_GET_ATTRIBUTE | Also writes attributes that were read, in addition to attributes that were set |
| ALWAYS | Writes all session attributes on save |

SaveMode is particularly useful when an object stored in the session can mutate internally without calling setAttribute again. For example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add("BOOK-02");
~~~

The snippet above modifies the Cart object inside the session without calling session.setAttribute("cart", cart). With a mode that only tracks attributes passed to setAttribute, the repository might miss internal object mutations. You can re-assign the attribute after modifying it:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add("BOOK-02");
session.setAttribute("cart", cart);
~~~

Or choose a SaveMode suited to your requirements and repository. Writing all attributes can increase serialization and I/O overhead, so prefer explicit, easy-to-track update patterns.

Configuration values and support scope can vary by repository and Spring Session version. Do not assume every data store shares the same set of specialized configuration properties. Verify the configuration options for the module you are using.

## 6. Example Redis Configuration with ON_SAVE

With Spring Boot and Spring Session Redis, flush timing and attribute tracking can be configured in application.yml. The example below illustrates common settings on Boot versions that support these properties:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      flush-mode: on-save
      save-mode: on-set-attribute
      namespace: shop:session
~~~

With ON_SAVE configured, Spring Session holds changes in the active session object and writes them when the repository is told to save. In Servlet integration, the save point is typically at request completion or before response commit.

It can also be configured in Java when enabling the repository manually. Conceptual example:

~~~java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE,
    maxInactiveIntervalInSeconds = 1800
)
class SessionConfiguration {
}
~~~

If the application already uses Boot's auto-configuration, do not add a manual repository-enabling annotation just to set a property Boot already supports. Choose one consistent configuration mechanism and avoid creating two competing repository configurations.

## 7. What Happens When the Response Commits Early?

Early response commits typically appear in redirect, error, streaming, or direct output writing flows. Understand the impact in each case.

### 7.1. Redirecting After Updating the Session

This is a common case. The controller updates the session and returns a redirect. When the framework calls sendRedirect, Spring Session saves the session before the response commits. The browser receives the cookie and sends it in the subsequent request.

If the redirect happens before the controller updates the session, the new data cannot magically appear in the target request. The order of business operations still matters.

### 7.2. Sending Errors with sendError

A filter or servlet may call sendError to terminate the request with an error status. Before the underlying response commits, Spring Session needs to handle saving the session under its commit mechanism. Consequently, session attributes modified before sending the error may still be saved.

Do not treat sendError as a session rollback. If a business operation fails and the application does not want to keep prior session modifications, proactively revert the session data or design updates to apply only after business logic succeeds.

### 7.3. Streaming and flushBuffer

For endpoints returning large files or streaming data, the application may flush output so data is sent immediately. Once the response commits, headers and cookies can no longer be easily changed. Therefore, finish creating or updating the session before starting to stream or flushing the response.

Do not use the session as a place for continuous state updates during a long-running stream. If you need progress tracking, task status, or large payloads, use an appropriate state store and expose a dedicated query API.

### 7.4. Exceptions and Error Handling

If a controller throws an exception, the filter may still pass through request completion logic. Whether the session is saved or discarded depends on whether the session was created, whether it was invalidated, whether the response already committed, or whether the repository encountered an error. Exceptions do not automatically roll back modified session attributes.

If an exception is handled by @ControllerAdvice or an error page, the final response may commit through a different path. Test real error flows, especially when handlers modify sessions or redirect after errors.

## 8. Filter Order and Integration with Spring Security

SessionRepositoryFilter must run before filters or components that need to access HttpSession. If Spring Security runs before the Spring Session filter, Security may read or create a session through the container's default mechanism before Spring Session's wrapper is applied. As a result, authentication state may not reside in the shared repository as intended.

In a Spring Boot application, auto-configuration usually registers the filter in the right order. If registering filters manually or customizing ordering, ensure SessionRepositoryFilter precedes the Spring Security filter chain and every filter that needs the session.

A few notes:

- Do not register SessionRepositoryFilter twice.
- Avoid creating sessions inside filters that run before SessionRepositoryFilter.
- If a custom filter reads SecurityContext or HttpSession, check its order.
- When an application has multiple FilterRegistrationBean beans, verify the final order in the Servlet container.
- Test login requests, authenticated requests, and logout to catch accidental use of container sessions.

Filter ordering issues can make an application appear logged in on one instance while requests to another instance lose state. When encountering that symptom, check cookies, the repository, and filter order before concluding Redis/JDBC data was lost.

## 9. Session Invalidation and Cookies

Saving sessions on response commit does not mean every session is saved. When the application calls session.invalidate(), the session is marked invalid and the repository must delete the session per its contract. The filter must also avoid re-saving an invalidated session.

Logout example in a Servlet application:

~~~java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

    return "redirect:/login";
}
~~~

With Spring Security, use Spring Security's logout mechanism to coordinate clearing SecurityContext, invalidating the session, and handling cookies per configuration. Do not build a custom logout endpoint that only deletes the browser cookie while skipping repository session revocation.

When a session is invalidated, the response may need to delete the session ID cookie or send an expired cookie according to application configuration. Deleting the client-side cookie and deleting the server-side record are two separate operations; verify both in logout tests.

## 10. Async Cases and Concurrent Requests

Servlet async allows processing to continue after the initial thread exits. The response lifecycle and commit timing are therefore more complex than in normal synchronous requests. Session operations should occur within a request/dispatch scope supported by the filter and before the response commits. Avoid holding onto an HttpSession object and mutating it arbitrarily from a background thread after the request has completed.

If background processing is required, pass a business identifier or task ID to the worker, store progress in a suitable store, and let a fresh request read that status. If updating the session inside an async flow is unavoidable, verify how the filter is mapped for async dispatches, when the response completes, and how the repository handles concurrent updates.

Two concurrent requests from the same browser can load the same session and modify different attributes. Not every repository locks the entire session for the duration of a request. Two saves can occur close together; if both write snapshots containing stale state, one update can be overwritten.

To reduce risk:

- Avoid using a session attribute as a counter updated concurrently by multiple requests without synchronization.
- Do not rely on sessions to perform financial or business updates requiring atomicity.
- Use transactions, optimistic locking, or atomic operations in a business database when needed.
- Keep session data small and avoid storing large, frequently mutated objects.
- Test with concurrent requests sharing the same cookie, not only sequential requests.

## 11. How to Test Save Timing

You can build a test endpoint that writes an attribute to the session and returns a redirect. Then send the next request with the cookie received from the redirect response. If the repository is configured properly, the second request reads the new value.

A test suite should include:

1. First request creates a session and sets an attribute.
2. Verify the response contains a session ID cookie when a new session is created.
3. Send a follow-up request with that cookie and read the saved value.
4. Call sendRedirect after modifying the session and verify the data at the target endpoint.
5. Call sendError after modifying the session and verify save behavior matches application policy.
6. Flush the response in a test endpoint, then confirm the cookie was set before commit.
7. Mutate a mutable object in the session without calling setAttribute to test SaveMode.
8. Send multiple concurrent requests on the same session to detect overwritten updates.
9. Log out, resend the old cookie, and confirm the session is no longer restored.

When using MockMvc, remember that certain Servlet container commit behaviors may not completely match a real runtime environment. For testing streaming, async, redirects, or filter ordering, integration tests with an embedded server verify realistic behavior much better.

## 12. Operational Checklist

| Question | Expected outcome |
|---|---|
| Does SessionRepositoryFilter run before Spring Security? | All security components use the session managed by Spring Session |
| Is the session saved when the response commits early? | Session changes and needed cookies are handled before the underlying response commits |
| Is the session saved when the filter chain finishes? | Changes during the request are synchronized according to flush mode |
| Is FlushMode appropriate? | ON_SAVE batches writes at save time; IMMEDIATE writes earlier per repository support |
| Is SaveMode suited to the session object types? | Necessary attribute changes are detected and saved |
| Does logout delete the session on the server side? | The repository no longer restores invalidated sessions |
| Have async and streaming been tested? | Session is not mutated after response or request lifecycle completion |
| Have concurrent requests been checked? | Important updates are not silently overwritten |

## Conclusion

Spring Session in a Servlet environment saves sessions at the end of request processing and can save earlier right before the response is committed. This mechanism ensures session data and session ID cookies are updated before redirects, sendError, or response flushes send data to the client. FlushMode determines when repository writes occur, while SaveMode determines which attributes are saved. For predictable behavior, place SessionRepositoryFilter in the right order, modify sessions before response commit, handle invalidation properly, and test redirect, error, streaming, async, and concurrent request flows.
