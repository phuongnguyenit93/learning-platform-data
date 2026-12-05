# Redirects, Error Responses, Early Commits, and Async Requests

In a Servlet application using Spring Session, the session is typically saved when the response is about to be committed or when request processing finishes according to the filter/repository mechanism. This becomes noticeable when a controller sends a redirect, calls `sendError`, flushes the response early, or starts asynchronous processing. These operations affect when headers/cookies are sent, when the session is saved, and whether the response can be modified afterward.

Tests that only invoke controller methods directly usually miss these lifecycle bugs. You must test requests through the filter chain, observe `Set-Cookie`, inspect session state in the repository, and check behavior once the response has committed. With Servlet async, you must test the initial request, async dispatch, completion, timeouts, and errors, while avoiding assuming `HttpSession` is safe when mutated concurrently by multiple threads.

## 1. What is a response commit?

A Servlet response has a status, headers, and a body buffer. Before the response is committed, the application can still change the status, headers, and cookies. Once the response commits, the status/headers are transmitted and the body begins streaming to the client; after that point, the application cannot alter headers or turn the response into a different redirect.

Operations that commonly lead to commit:

- Calling `flushBuffer()`.
- Filling the buffer so the container flushes automatically.
- Writing the response and completing the request per container mechanics.
- Certain operations such as `sendRedirect()` or `sendError()` take over the response and may commit/complete it depending on the Servlet container.
- An async request calling `AsyncContext.complete()` or completing its async lifecycle.

You can check the state with:

```java
if (response.isCommitted()) {
    // Cannot modify status/header/cookie of a response already sent.
}
```

Do not use `isCommitted()` as a substitute for proper control-flow design. If the response is already committed, the appropriate handling is typically to record logs/metrics and return, rather than trying to send another redirect or JSON error body.

## 2. Spring Session saves the session around response commit time

`SessionRepositoryFilter` wraps the request/response to replace the container's `HttpSession` with a session managed by the Spring Session repository. In the Servlet stack, Spring Session's response wrapper can save the session before the response commits. This ensures the session ID cookie and session data are synchronized before the response leaves the application.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant A as Controller / Security filters
    participant R as SessionRepository
    C->>F: Request + session cookie
    F->>R: Load session if ID present
    R-->>F: Session or not found
    F->>A: Wrapped request/response
    A->>A: Modify HttpSession
    A->>F: sendRedirect / sendError / flushBuffer
    F->>R: Commit/save session before response commit
    R-->>F: Save complete or error
    F-->>C: Committed response
```

This is a high-level model. The exact save timing depends on `FlushMode`, repository implementation, response wrapper, and Spring Session version. Do not assume every setter call always writes immediately to Redis/JDBC.

With `FlushMode.ON_SAVE`, changes are usually batched and written when the session is saved during the request/commit lifecycle. With `FlushMode.IMMEDIATE`, the repository may push changes earlier as the session is modified. Both must be tested against the actual repository.

## 3. Redirects and new sessions

A form-login flow typically creates or updates a session and then redirects the user to the original page. The session may hold `SecurityContext`, a saved request, a CSRF token, or business state. When sending a redirect, Spring Session must save the session and emit the proper session ID cookie so the next request can retrieve the data.

Example controller:

```java
@PostMapping("/preferences")
String updatePreference(HttpSession session) {
    session.setAttribute("locale", "vi-VN");
    return "redirect:/profile";
}
```

With Spring MVC, the `redirect:` string is handled by the view resolver and produces a redirect response. When using the Servlet API directly, code may call `response.sendRedirect(...)`. In both cases, check the response status, `Location`, and session cookie.

### What to verify

- Whether the redirect status matches the method and flow semantics (e.g., 302/303 per framework/container).
- `Location` points to the expected URL and does not create an open redirect.
- Modified session state is saved before the response commits.
- `Set-Cookie` is emitted when a session is created or the session ID rotates.
- The next request sends the cookie and reads back the saved attribute.
- If redirecting after logout, the old cookie is expired and the session is invalidated.

Do not check only for a 3xx status. A redirect response with the right status, where the session was not saved or the cookie has the wrong scope, still causes users to lose state on the next request.

## 4. Testing redirects with MockMvc

Example testing an endpoint that modifies the session and redirects:

```java
mockMvc.perform(post("/preferences")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string("Location", "/profile"));
```

To confirm the session persists into the next request, use the same client/session cookie or a `MockHttpSession` appropriate to your test setup:

```java
MvcResult updateResult = mockMvc.perform(post("/preferences")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session = (MockHttpSession)
        updateResult.getRequest().getSession(false);

mockMvc.perform(get("/profile").session(session))
    .andExpect(status().isOk());
```

The example above uses `MockHttpSession` to illustrate a MockMvc-level test. When testing a real Spring Session repository, ensure the test actually goes through `SessionRepositoryFilter` and uses the cookie ID issued by the filter; plain `MockHttpSession` can bypass the repository, serializer, and cookie resolver.

### Checking cookies across redirects

If the test creates a new session, inspect the `Set-Cookie` header for the configured cookie name. Do not hardcode `JSESSIONID` if the application uses `APPSESSION` or another name. Cookies may not be re-emitted on every request if the session ID already exists and has not changed; assertions should match the specific scenario.

## 5. `sendError` and error dispatch

`HttpServletResponse.sendError(status)` tells the container to handle the response as an HTTP error. The container may perform an `ERROR` dispatch to a configured error page or error handler. Exact behavior depends on the Servlet container and application configuration.

Example:

```java
@GetMapping("/reports/private")
void privateReport(HttpServletResponse response) throws IOException {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
}
```

Unlike merely setting a status and writing a body, `sendError` triggers container error-handling semantics. If an application needs consistent error JSON for a REST API, it is usually better to use `@ExceptionHandler`, `ResponseEntity`, or an appropriate `AuthenticationEntryPoint`/`AccessDeniedHandler` rather than calling `sendError` and expecting the container to generate JSON.

### Sessions in error handlers

An error page or `ERROR` dispatch may need to read session info to display a message or correlation data. Avoid unnecessarily creating a new session just to render an error. If you only want to read an existing session, use a non-creating call when appropriate (`request.getSession(false)`).

Do not place sensitive data such as stack traces, access tokens, or the full `SecurityContext` into the session for error pages to read. Error responses should contain minimal information and never disclose internals.

## 6. Testing HTTP errors and exceptions

MockMvc can verify the status/body produced by Spring MVC exception handling:

```java
mockMvc.perform(get("/reports/private"))
    .andExpect(status().isForbidden());
```

If a test needs to confirm that `sendError` triggers the actual error page, MockMvc has limitations because it does not run the full error-page dispatch of a real Servlet container. Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` or test against a production-equivalent container to verify:

- The final status received by the client.
- Whether the `ERROR` dispatch runs.
- Whether the right error controller/page is invoked.
- Whether cookies/sessions are saved before the error completes.
- That the response is not already committed before the error handler needs to alter status/headers.

Distinguish errors where a controller explicitly returns 4xx/5xx from unhandled exceptions. The two cases may flow through different handlers.

## 7. `flushBuffer()` and early commits

`flushBuffer()` flushes buffered content to the client and commits the response. Once called, the application cannot change the status or add new cookies. Risky example:

```java
response.getWriter().write("processing");
response.flushBuffer();

session.setAttribute("jobId", jobId); // Too late to modify headers/cookies
```

If modifying the session creates a new session ID or requires updating a cookie, an already-committed response can prevent the cookie from being sent. Depending on Spring Session and `FlushMode`, session data might still be saved via its own mechanism, but you cannot rely on emitting headers after commit.

A safer order is to complete required session updates before committing the response:

```java
session.setAttribute("jobId", jobId);
response.getWriter().write("processing");
response.flushBuffer();
```

Even if the session is saved before commit, avoid performing multiple session writes after the response has started streaming. Define a clear cutoff point where the application is allowed to mutate the session and cookies.

## 8. Response wrappers and commit paths

Spring Session must handle many ways a response can commit, not just `sendRedirect`. Paths commonly worth testing:

- `sendRedirect(location)`.
- `sendError(status)` and `sendError(status, message)`.
- `flushBuffer()`.
- Writing beyond the buffer limit, causing the container to auto-flush.
- Completing an async response.

If the application wraps `HttpServletResponse` itself, filter wrappers must preserve the semantics of preceding wrappers. A custom wrapper can accidentally skip `flushBuffer`, fail to forward `sendRedirect`, or commit the response before the Spring Session wrapper can save the session.

Filter order matters. The Spring Session filter must wrap the request/response before components that use `HttpSession`, typically before the Spring Security filter chain. Do not register the filter twice through multiple mechanisms, which leaves the request with inconsistent wrappers. When customizing filter registration, check both order and dispatcher types.

## 9. Distinguishing session save from response commit

Response commit is an HTTP event; session save is writing state to the repository. They are coordinated via the response wrapper, but they are not the same concept.

| Event | Meaning |
|---|---|
| Calling `session.setAttribute` | Modifies the session object within the request |
| Repository `save(session)` | Requests writing the session to the store |
| `FlushMode.IMMEDIATE` | May write changes eagerly per repository semantics |
| `response.flushBuffer()` | Commits the HTTP response; headers can no longer be changed |
| `sendRedirect` | Sets up a redirect and moves the response to a completed/committed state per container |
| Async completion | Ends asynchronous processing and completes the response if not already committed |

Do not use `response.isCommitted()` as proof that the session was saved successfully. Conversely, a successful repository save does not mean the cookie was sent if response headers already committed before the cookie was added.

## 10. What is a Servlet async request?

Servlet async lets a request start asynchronous processing so the initial container thread can be released while work continues. Spring MVC can use `Callable`, `DeferredResult`, `WebAsyncTask`, or Servlet `AsyncContext`.

Example controller returning `Callable`:

```java
@GetMapping("/async/profile")
Callable<String> asyncProfile(HttpSession session) {
    String locale = (String) session.getAttribute("locale");
    return () -> "locale=" + locale;
}
```

In this example, the session attribute is read on the request thread before constructing the `Callable`; the background task only uses the captured value. This is generally safer than holding onto `HttpSession` and mutating it from a background thread after the request thread has left the filter chain.

### Servlet `AsyncContext`

The Servlet API allows starting async explicitly:

```java
AsyncContext asyncContext = request.startAsync();
asyncContext.start(() -> {
    try {
        // Perform background work
        asyncContext.getResponse().getWriter().write("done");
    }
    catch (IOException ex) {
        // Record error; do not write to the response again if already committed
    }
    finally {
        asyncContext.complete();
    }
});
```

This is a condensed example to illustrate the lifecycle; real applications must handle timeouts, errors, closing writers, and response access according to the Servlet API. Do not retain the response to write to it after the async context has completed.

## 11. Async dispatch and filter lifecycle

Servlet async can span multiple phases:

1. Initial request with dispatcher type `REQUEST`.
2. Controller/filter calls `startAsync()` and returns control to the container.
3. Background task completes or calls `AsyncContext.dispatch()` to resume processing on a container thread.
4. Async dispatch runs with dispatcher type `ASYNC`.
5. Response is finalized via `complete()` or the end of the dispatch.

Filters can be registered for different dispatcher types (`REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, `INCLUDE`). A filter that skips async dispatches will not re-run during the `ASYNC` phase; a filter that does re-run may need to avoid running the same logic twice. `OncePerRequestFilter` has specific rules for async/error dispatches, and subclasses can customize that behavior.

With Spring Session, verify that `SessionRepositoryFilter` is registered properly and preserves the wrapper/session across the async lifecycle of your container. Do not manually add a second filter instance to "re-run" the session filter on `ASYNC` without understanding auto-registration configuration.

## 12. Accessing `HttpSession` from asynchronous threads

`HttpSession` is not a thread-safe object for arbitrary sequences of business operations. Multiple requests or async tasks can read/modify the same session concurrently. Individual attribute `set`/`remove` calls do not automatically form a transaction across a multi-attribute update sequence.

Risky example:

```java
asyncContext.start(() -> {
    Cart cart = (Cart) session.getAttribute("cart");
    cart.add(item);
    session.setAttribute("cart", cart);
});
```

While this task runs, another request could read the same cart, mutate it, or log out the session. A stale snapshot can overwrite newer updates or resurrect a deleted session.

Recommendations:

- Read required values on the request thread and pass immutable DTOs/IDs to the background task.
- Do not pass `HttpServletRequest` or `HttpServletResponse` freely to worker threads.
- If the session must be updated, define explicit synchronization or optimistic locking at the data layer.
- Avoid keeping large mutable objects in the session and mutating them from multiple threads.
- Verify the session is still valid before applying task results.
- Do not treat `synchronized(session)` as a distributed lock; it only applies within a single JVM and does not protect other nodes.

## 13. Async completion, timeout, and error

An async request can finish successfully, time out, or error out. Each branch must close out the lifecycle properly and avoid writing to the response after it has committed/completed.

With the Servlet API, `AsyncListener` provides callbacks:

```java
asyncContext.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        // Track completion; do not assume the response can be modified.
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        // Record timeout; verify the response is not committed before writing an error.
    }

    @Override
    public void onError(AsyncEvent event) {
        // Record error and release resources.
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Re-register the listener if the application starts a new async cycle.
    }
});
```

Imports and detailed handling are omitted. `onTimeout`/`onError` must coordinate with the framework/controller to produce a valid response; do not call `sendError` if the response is already committed. Listeners should release resources, emit metrics, and avoid running session logic twice.

If an async task must update the session before finishing, do so before `complete()` and ensure the repository gets a chance to save changes. If the session was invalidated while the task was running, do not recreate the session by calling `getSession(true)` unless that is intentional behavior.

## 14. Testing async with MockMvc

Spring MVC async tests typically have two steps: assert the request started async processing, then dispatch the result to inspect the final response.

Example:

```java
MvcResult result = mockMvc.perform(get("/async/profile"))
    .andExpect(request().asyncStarted())
    .andReturn();

mockMvc.perform(asyncDispatch(result))
    .andExpect(status().isOk())
    .andExpect(content().string("locale=vi-VN"));
```

In real tests, supply the session or cookie as configured. If the controller returns `DeferredResult`, you can complete the deferred result in the test and then call `asyncDispatch`. When using `Callable`, wait for the async result with a reasonable timeout and avoid hardcoded sleeps.

### Verifying the session after async completion

Do not check only the body. If an async task updates the session, send a second request with the same session cookie after the async response finishes and verify the repository contains the change. With real Spring Session, test through the filter and a real store or Testcontainers to verify serialization, flushing, and cookies.

MockMvc `asyncDispatch` simulates most of the Spring MVC async flow, but does not fully replace an embedded Servlet container. Dispatcher mappings, error pages, response buffers, and socket commits must be verified by integration tests running in a container.

## 15. Testing early response commits

To test `flushBuffer()`:

1. Create a new session or load an existing session.
2. Modify the attribute to be saved.
3. Call `flushBuffer()` or write enough data to trigger container auto-flush.
4. Check that the response is committed.
5. Verify the session was saved according to `FlushMode` and the response cookie was sent before commit if needed.
6. Attempt to alter session/cookies after commit and verify the application does not rely on modifying headers post-commit.
7. Send a follow-up request and read back the session from the repository.

Do not rely on a simple mock response to conclude the container auto-flushes correctly at production buffer sizes. Use an embedded container test with a response body large enough to exceed the buffer if that scenario occurs in practice.

## 16. Testing redirects and errors with the Spring Session filter

An integration test suite should cover:

- Redirect after creating a new session and inspecting `Set-Cookie`.
- Redirect after updating an attribute on an existing session.
- Redirect after login and verifying `SecurityContext` is present on the next request.
- Logout followed by redirect, verifying the session is deleted and the cookie expires.
- `sendError` with `ERROR` dispatch and an error page both with and without session access.
- Exceptions handled by `@ControllerAdvice` returning a JSON response.
- Response committed before code tries to add a cookie.
- Custom response wrappers not dropping the session save operation.

Tests must distinguish cookies emitted for a new session from cookies emitted due to session ID rotation. Do not demand `Set-Cookie` on every request, since a stable existing session ID may not need to be re-sent.

## 17. Common pitfalls

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Redirect succeeds but next request loses attributes | Session was not saved or cookie was not sent | Check filter, repository, `Set-Cookie`, and the next request |
| `Set-Cookie` missing after `flushBuffer()` | Response committed before cookie was added | Order session updates before commit; inspect wrappers |
| `sendError` called but error page does not run in MockMvc | MockMvc does not fully emulate container `ERROR` dispatch | Use an embedded container integration test |
| Async response returns body but session update is lost | Session saved before async task mutated it, or task failed to complete lifecycle cleanly | Check save/complete timing and async dispatch |
| Async timeout writes error response twice | Both callback and framework attempt to write the response | Give one component response ownership; check `isCommitted()` |
| Session attribute disappears randomly during async | Multiple threads writing the same session or stale snapshot | Use immutable DTOs, proper synchronization/versioning |
| Async task recreates session after logout | Stale task calls `getSession(true)` or saves an old snapshot | Check session validity, cancellation, and fencing/revocation |
| Filter runs twice during async/error dispatch | Incorrect dispatcher type mapping or wrapper lifecycle | Inspect filter registration and `OncePerRequestFilter` behavior |
| Cookie present in response but session absent from repository | Save error, transaction rollback, or unexpected flush mode | Check repository exceptions and the actual store |

## 18. Implementation and testing checklist

- Register `SessionRepositoryFilter` in the right order before filters that use `HttpSession`.
- Test redirects, `sendError`, `flushBuffer`, and auto-committing response buffers.
- Verify the session is saved before response commit when issuing cookies or persisting state is required.
- Distinguish HTTP response commit from repository save.
- Verify `FlushMode` and repository implementation for your version.
- Never modify headers/cookies after the response has committed.
- Test error dispatches with an embedded Servlet container when real container semantics are needed.
- For async, check `REQUEST`/`ASYNC`/`ERROR` dispatcher mappings and filter lifecycle.
- Read needed session data before handing off to a worker thread; avoid sharing mutable `HttpSession` across threads.
- Handle async completion, timeout, error, and cancellation exactly once.
- Verify sessions are not re-written after logout by stale async tasks.
- Test follow-up requests with the same cookie against a real repository.
- Monitor save failures, pool timeouts, response commits, and async timeouts with metrics/correlation IDs; never log session IDs.

Redirects, error responses, early commits, and async requests all change when a response finishes and when a session is saved. Spring Session integrates via filters and response wrappers to save the session around commit time, yet application code must still perform session changes before the response becomes immutable, handle error/async lifecycles cleanly, and avoid concurrent threads overwriting stale snapshots. Testing through the filter chain, a real repository, and a Servlet container catches cookie, session-save, and async-dispatch bugs that controller unit tests do not expose.
