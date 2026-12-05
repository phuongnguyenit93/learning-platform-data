# Redirects, Early Response Writes, and Creating Sessions After Commit

In Servlet applications, browsers receive the session ID via a cookie, while Spring Session stores session data in a repository such as Redis or JDBC. For a new session to be usable on the next request, the server must save the session and send the `Set-Cookie` header before the response is committed. Once the response has already sent headers or part of the body to the client, the application cannot add cookies, change status codes, or turn the response into a different redirect.

This issue frequently arises in post-redirect-get flows, early response writes, file downloads, streaming, asynchronous processing, or filters calling `flushBuffer()`. Understanding commit timing properly prevents errors when creating sessions after response commit and prevents the next request from failing to restore the newly created session.

## 1. What Is Response Commit?

Servlet containers typically hold the status, headers, and part of the body in a response buffer. When the response is committed, the container has started sending that data to the client. From that moment on, the application can no longer freely alter status or headers—such as adding `Set-Cookie`, changing `Location`, or changing an error code.

Common operations that can commit the response:

- Calling `HttpServletResponse.flushBuffer()`.
- Calling `flush()` on the writer or output stream; writing enough data to fill the buffer can also trigger automatic container flushing.
- Calling `sendRedirect()` to send a redirect status and `Location` header.
- Calling `sendError()` to send an error response.
- Certain streaming or async flows that write and flush the body before other processing completes.

Checking `response.isCommitted()` reports whether the response has committed at the moment of the check. A `false` result does not guarantee the response remains uncommitted on the next line of code: another body write or a downstream filter can still fill the buffer.

Illustrative example:

```java
response.getWriter().write("Processing...");
response.flushBuffer();

// From here on the response is committed.
// Cannot add Set-Cookie or convert the response into a new redirect.
```

`flushBuffer()` not only pushes data out early, it also locks header modification. While the response is uncommitted, the application can set status and headers. After commit, calling header-modifying methods may be ignored or have no effect depending on the Servlet API and container.

## 2. Why Commit Timing Matters for Spring Session

When an application calls `request.getSession(true)` and no valid session exists, Spring Session creates a session in the repository. The session ID must be placed in the response as a cookie, for example:

```http
HTTP/1.1 302 Found
Location: /orders/123
Set-Cookie: SESSION=opaque-session-id; Path=/; HttpOnly; Secure; SameSite=Lax
```

The browser receives the redirect response, stores the cookie, and sends it back on the next request to the same application. If the session was created but the response commits before the cookie is set, the browser never receives the new session ID. Session data may have been written to the store, yet the client lacks the cookie to find it again; or the session may not have been saved successfully depending on when the failure occurred and the repository used.

In standard Servlet integration, `SessionRepositoryFilter` wraps the request and response. Spring Session's response wrapper intercepts common commit points and triggers saving the session before forwarding the commit operation down to the Servlet container. There is also a save step at the end of the request. This mechanism ensures operations like `sendRedirect`, `sendError`, and `flushBuffer` save session changes before the response actually commits, provided the filter is properly installed and the response wrapper has not been bypassed.

Typical redirect flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant C as Controller
    participant R as SessionRepository
    participant S as Redis/JDBC
    B->>F: POST /orders
    F->>C: Wrapped request
    C->>F: Create HttpSession, set attributes
    C->>F: sendRedirect or return redirect view
    F->>R: Save session before commit
    R->>S: Write session and attributes
    S-->>R: Save succeeded
    F-->>B: 302 + Location + Set-Cookie
    B->>F: GET /orders/123 with cookie
    F->>R: Restore session by ID
    R-->>F: Saved session
```

The key takeaway is that the repository must be invoked before the container emits the committed response. Do not assume that simply calling `setAttribute()` means both cookie and data have safely reached storage; write timing depends on the repository, flush mode, and response lifecycle.

## 3. Creating or Updating a Session Before Redirecting

With the Servlet API, obtain the session and finish all required modifications before calling `sendRedirect()`:

```java
@PostMapping("/orders")
public void createOrder(HttpServletRequest request,
                       HttpServletResponse response) throws IOException {
    Order order = orderService.createOrder();

    HttpSession session = request.getSession(true);
    session.setAttribute("lastOrderId", order.getId());

    response.sendRedirect(
            request.getContextPath() + "/orders/" + order.getId());
    return;
}
```

`getSession(true)` creates a session if none exists. `setAttribute()` updates session data. `sendRedirect()` then initiates committing the response; Spring Session can save the session via the response wrapper before the container sends the redirect. The `return` statement ends the processing path at the redirect point, preventing subsequent body writes or session edits.

If you only want to read a session without creating a new one, use `getSession(false)`:

```java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendRedirect(request.getContextPath() + "/login");
    return;
}

Object orderId = session.getAttribute("lastOrderId");
```

This is useful for endpoints that only check existing state. Calling no-arg `getSession()` is equivalent to requesting session creation when absent; therefore, never call it casually in a filter or controller just to check whether the user already has a session.

With Spring MVC, you can return a redirect view name:

```java
@PostMapping("/profile/save")
public String saveProfile(HttpServletRequest request,
                          RedirectAttributes redirectAttributes) {
    Profile profile = profileService.saveCurrentProfile();

    request.getSession(true).setAttribute("profileId", profile.getId());
    redirectAttributes.addFlashAttribute("notice", "Profile saved");

    return "redirect:/profile";
}
```

Spring MVC handles the redirect after the controller returns. Flash attributes are normally stored temporarily in the session by `SessionFlashMapManager` to display on the next request. Consequently, `addFlashAttribute()` can cause the application to require a session even when the controller does not call `getSession()` directly. If an endpoint must stay stateless, consider a sessionless notification mechanism; do not put sensitive information in query strings.

## 4. A Redirect Is Not a Place to Keep Writing Response Content

After calling `sendRedirect()`, do not continue writing content to the writer or output stream. `sendRedirect()` has already set up the redirect response and committed it per the Servlet contract. Writing additional body afterward does not produce a second response; the content may be ignored or cause unpredictable container-dependent behavior.

Do not write code like:

```java
response.sendRedirect("/login");
response.getWriter().write("Please log in"); // Wrong processing order
```

Terminate the processing branch immediately after redirecting, or return a redirect view from the controller. If you need to notify the user, use a flash attribute, the target page, or an appropriate API status code.

In APIs not driven by browser navigation, it is usually better to return an appropriate status code and JSON body rather than an HTML redirect. That decision must be made before writing the body. Once a response has committed, a partial JSON response cannot be turned into a clean 302 or 401.

## 5. Writing the Response Early and Creating Sessions Late

A common mistake is a filter or controller writing data and flushing first, followed by another component calling `getSession(true)`:

```java
@GetMapping("/report")
public void report(HttpServletRequest request,
                  HttpServletResponse response) throws IOException {
    response.setContentType("text/plain;charset=UTF-8");
    response.getWriter().write("Generating report\n");
    response.flushBuffer();

    // Too late if a new session needs to be created and a new cookie sent.
    request.getSession(true).setAttribute("reportStarted", true);
}
```

Depending on the Servlet container and active wrappers, creating a session after commit may throw `IllegalStateException` with a message like `Cannot create a session after the response has been committed`. Even if an implementation permits creating an internal session object, the application cannot rely on sending an additional cookie after the response has committed. Do not depend on behavioral differences across Tomcat, Jetty, or other containers.

Fix the order by creating the session and saving state before writing or flushing the response:

```java
@GetMapping("/report")
public void report(HttpServletRequest request,
                  HttpServletResponse response) throws IOException {
    HttpSession session = request.getSession(true);
    session.setAttribute("reportStarted", true);

    response.setContentType("text/plain;charset=UTF-8");
    response.getWriter().write("Generating report\n");
    response.flushBuffer();
}
```

If creating a session is unnecessary, avoid calling `getSession(true)`. Eliminating the need for a session is usually better than creating sessions on every request, especially on static resource, health-check, streaming, or stateless API endpoints.

## 6. Hidden Commit Points in Filters and Libraries

Application code does not always call `flushBuffer()` directly. A response can be committed by:

- A filter writing diagnostic content or a banner and flushing the writer.
- A compression or logging filter wrapping the output stream and closing/flushing early.
- An error-handling component calling `sendError()`.
- The framework sending a redirect or completing the response when handling an exception.
- A response body larger than the buffer, causing the container to flush automatically before the controller finishes.
- File download, streaming, server-sent events, or async callback code writing data continuously.

`SessionRepositoryFilter` must be registered early enough to wrap the request/response before other filters that might access `HttpSession` or commit the response. In Spring Boot, auto-configuration normally manages filter order. If registering filters manually, check ordering and avoid having a filter run before Spring Session create a native container session or commit the response before the session wrapper is applied.

Do not unwrap the underlying response or use container-specific APIs to write directly to the socket. Bypassing the wrapper can prevent Spring Session from detecting the commit point and saving the session in time. For third-party libraries, verify that they retain and use the filter-wrapped `HttpServletRequest`/`HttpServletResponse`.

## 7. Redirects and Flash Attributes in Spring MVC

Spring MVC provides two common ways to pass redirect data:

| Passing mechanism | How it works | Uses session? | Notes |
|---|---|---|---|
| `RedirectAttributes.addAttribute()` | Places values into the URL as path/query parameters | Does not need a session just for this value | URLs can appear in history, logs, and referrers; only pass non-sensitive data |
| `RedirectAttributes.addFlashAttribute()` | Stored temporarily in `FlashMap` for the next request | Default `SessionFlashMapManager` normally uses the session | Suitable for short-lived notices; account for session creation |

Example:

```java
@PostMapping("/settings")
public String updateSettings(RedirectAttributes attributes) {
    settingsService.update();
    attributes.addFlashAttribute("message", "Settings updated");
    return "redirect:/settings";
}
```

Flash messages are consumed on the subsequent redirected request and are not meant for long-term storage. Avoid putting tokens, personal information, or secrets into the flash map; the data still sits in the session repository briefly.

If you do not want an endpoint to create a session, you can redirect with a non-sensitive identifier in the URL and let the target page load state from a service. Never use query strings to pass secrets or large payloads. If one-time state is needed, use a dedicated server-side store with a random key, short TTL, and atomic consumption.

## 8. Streaming, File Downloads, and Asynchronous Processing

Streaming endpoints often commit responses early because they send data continuously. For instance, `StreamingResponseBody`, `ResponseBodyEmitter`, `SseEmitter`, or Servlet async may start writing the body before another callback executes. If a later callback creates a session or modifies attributes that need saving, the response may already be committed and cookies cannot be added.

With streaming, finish session-related work before starting the stream:

1. Authenticate the user and verify authorization.
2. Read or create the session while the response is uncommitted.
3. Extract any values needed for the task and save session changes.
4. Only then begin writing the response or handing control to the streaming callback.

Conceptual example:

```java
@GetMapping("/export")
public StreamingResponseBody export(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    String userId = (String) session.getAttribute("userId");
    if (userId == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    return outputStream -> exportService.writeForUser(userId, outputStream);
}
```

The callback receives only the already-verified `userId` and does not create a session after streaming begins. In real applications, use the authenticated principal and enforce authorization in the service layer; this example only illustrates the boundary between session handling and stream writing.

For long-running async tasks, do not retain an `HttpSession` object to mutate arbitrarily across multiple threads. The session can be accessed concurrently by other requests; updates to mutable attributes can be overwritten. Extract required data before starting async work, use a business store for long-lived task status, and enforce access control when users query results.

## 9. Flush Mode and Repository Write Timing

Spring Session includes `FlushMode` to control when changes are written to the data store. Repositories supporting this mode commonly distinguish:

- `ON_SAVE`: changes are written when Spring Session invokes the session save operation, typically at the save point managed by the filter.
- `IMMEDIATE`: changes are written earlier when the session is created or updated, depending on the implementation.

`IMMEDIATE` can surface data store write errors closer to the mutation call, but may increase I/O count and latency. It does not allow a committed response to attach additional cookies, does not replace proper filter configuration, and does not turn a request into an atomic transaction.

With `ON_SAVE`, write errors may appear near the end of the request or when the response wrapper prepares to commit. Therefore, inspect how the specific repository implements `save`, retry policies, and error handling. Never catch a session save exception and still return a successful redirect, because the next request may fail to restore the newly created state.

`FlushMode` and `SaveMode` are two distinct concepts: flush mode controls when saving occurs; save mode controls which parts of session data are written during a save. Specific option names, defaults, and support depend on the Spring Session version and repository in use. Read the documentation for your exact version before changing settings.

## 10. Handling Session Save Errors Before and After Commit

Errors can be categorized by timing:

| Error timing | Handling capability | How to handle |
|---|---|---|
| Repository error before response commit | Response may not have been sent to the client yet | Log the error, return an appropriate error if the response can still be modified; do not redirect as success |
| Repository error when wrapper prepares to commit | Commit may be interrupted by the session save exception | Route the error into exception handling and check response status before building an error response |
| Response already committed when discovering a session is needed | Cannot add cookies or change status/headers | Do not attempt to redirect or call `sendError`; finish handling and log the error safely |
| Session saved, but cookie did not reach the client | Client cannot locate the session by the new ID | Check commit order, wrappers, proxies, and `Set-Cookie` header; treat the next request as having no session |
| Cookie reached the client, but session store failed to save data | Next request has an ID, but the repository cannot restore the session | Check exceptions, flush mode, connectivity, and repository write capability |

If the response has not committed yet, an exception handler can set an error status and appropriate body. Before calling `sendError()` or writing an error body, check `response.isCommitted()`. Once committed, `reset()` or `sendError()` cannot revert to the initial state; those operations may throw `IllegalStateException` or have no effect.

Do not hide repository errors to proceed with a redirect as if the operation succeeded. For critical business operations, determine whether the business action already committed and whether it is safe to retry. Creating an order successfully while saving the session fails are two separate outcomes; do not automatically re-create the order merely because the redirect/session failed. Use idempotency keys or business-state query mechanisms to prevent duplicate transactions.

## 11. Diagnosing `Cannot create a session after the response has been committed`

When encountering this error, investigate in order:

1. Find the first call to `getSession()` or `getSession(true)` in the request.
2. Find commit operations that ran earlier: `sendRedirect`, `sendError`, `flushBuffer`, `flush()`, or writing a large enough response.
3. Inspect filter order; confirm `SessionRepositoryFilter` wrapped the request/response before filters that could commit.
4. Inspect async, streaming, and callback code; confirm sessions are not created or mutated after the response has been sent.
5. Check whether redirect views and flash attributes implicitly create sessions.
6. Check whether the response wrapper was bypassed by code using the raw response or container-specific APIs.
7. Review repository logs to distinguish session creation errors, data save errors, and cookie-header emission errors.

Do not log session IDs, cookies, or sensitive attributes when diagnosing. Logging a request correlation ID, endpoint, filter name, instance, commit timing, repository type, and `isCommitted()` status is sufficient to pinpoint most issues.

## 12. Testing Redirects and Commits

Test both HTTP behavior and repository state:

| Test case | How to execute | What to confirm |
|---|---|---|
| Redirect creating a new session | Send POST that creates a session and redirects | Response has redirect and session cookie per configuration |
| Restoration after redirect | Send next request with the cookie received from the previous response | Session attributes are restored |
| Flash attribute | Add a flash attribute and redirect | Target request receives the notice; flash is consumed per configured behavior |
| `flushBuffer()` after creating session | Create session, set attribute, then flush | Spring Session saves the session before response commits |
| Creating session after commit | Flush response first, then attempt to create a session in a separate test | Application does not rely on adding cookies after commit; exception behavior recorded per container |
| Repository failure | Use a repository simulating a save failure | Request does not report false success; error handling checks commit state |
| Multiple instances | Create session on A, redirect, use cookie to call B | B reads the session from the shared store |
| Streaming | Create/read session before starting stream | Callback does not need to create a session after response commit |

A MockMvc example can verify redirects and cookies:

```java
MvcResult result = mockMvc.perform(post("/orders"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

Cookie sessionCookie = result.getResponse().getCookie("SESSION");
assertThat(sessionCookie).isNotNull();

mockMvc.perform(get("/orders/current").cookie(sessionCookie))
        .andExpect(status().isOk())
        .andExpect(content().string("order-123"));
```

The cookie name and endpoints in the example must match your application's configuration. With real Spring Session, integration tests should use Redis or a test database to confirm data is written to the repository. In-memory mock sessions can test controllers, but do not prove that cookies, filters, and the repository cooperate properly.

The exact error when creating a session after commit may depend on the Servlet container, so do not couple tests to literal exception message strings. Verify the condition that triggers the error and ensure code does not try to add headers after commit. Include at least one test running on a container matching production if the application uses streaming or custom filters.

## 13. Implementation Principles

- Create or obtain the session before calling `sendRedirect`, `sendError`, `flushBuffer`, or starting streaming if the request needs a session.
- Use `getSession(false)` when you only want to check an existing session.
- Let `SessionRepositoryFilter` wrap the request and response before filters that access the session or commit the response.
- Do not write additional body content after redirecting, and do not continue mutating the session after completing the response.
- Account for flash attributes because they can use the session implicitly.
- With async/streaming, complete session changes before the response starts sending and do not mutate the session arbitrarily across multiple threads.
- Watch for exceptions when the repository saves sessions; do not return a success result if required state has not been saved.
- Test cookies, redirects, flushes, repository errors, and session restoration across multiple instances.

In Spring Session, redirects and early response writes are critical points in the session lifecycle because they dictate when headers can be sent. When a session is created and updated before the commit point, the response wrapper has the opportunity to save the session and add the cookie. Once the response has committed, the application must treat already-sent headers and body as immutable; every flow requiring a session must be designed to finish that work before this point.
