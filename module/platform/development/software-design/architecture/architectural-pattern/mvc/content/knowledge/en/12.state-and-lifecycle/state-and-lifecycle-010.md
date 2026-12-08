# Session Expiration, Page Reloads, and Back Navigation

In a web application using Model–View–Controller (MVC), a screen can stay open for a long time, be reloaded multiple times, or be restored when the user clicks the browser's Back button. During that time, the login session may expire, the data on the page may become stale, and a form may have already been submitted before the user received a response. If the application does not handle these situations explicitly, users can lose data, submit an action multiple times, or see state that no longer matches the server.

Lifecycle design must define which state lives in the browser, which state lives on the server, when to re-query, and how to handle requests that are no longer authenticated. The Controller coordinates responses for each scenario; the Model continues enforcing rules and consistency; the View clearly communicates the current state so users know what to do next.

## 1. Concepts to Distinguish

A web application usually has several types of state with different lifetimes:

| Type of State | Common Storage | Lifecycle |
|---|---|---|
| Business state | Database / Model | Follows business data lifecycle |
| Login session | Server-side session, cookie, or token mechanism | Follows authentication policy and lifetime |
| UI state | DOM, JavaScript state, form state | Follows page or component lifecycle |
| Cached data | Browser memory, HTTP cache, proxy | Follows cache policy and expiration mechanism |
| Ephemeral request data | Request attributes, flash attributes | Within one request or the next redirect |
| Unsaved form data | Form in the browser, controlled temporary store | May be lost on reload or page close |

Do not treat all of the above as a single category. For instance, a page still displaying a username does not mean the login session is still valid. A form still holding values after clicking Back does not mean that data was saved. A page restored from browser memory does not mean the data inside is still up to date.

### Session and Authentication Timeout

A **session** is usually a server-side state area linked to a session identifier, typically sent back by the browser via a cookie. **Authentication timeout** is the point when credentials are no longer accepted under the application's policy. These two concepts are related but not necessarily identical: an application may enforce idle timeouts, absolute timeouts, token expirations, or re-authentication requirements for sensitive actions.

- **Idle timeout:** the session expires after a period without valid activity.
- **Absolute timeout:** the session expires after a maximum total duration since creation, even if the user remains active.
- **Token expiry:** an access token expires per its expiration field; the client may need a refresh token or re-authentication depending on design.
- **Session invalidation:** the server explicitly invalidates the session, such as on logout or privilege revocation.

Exact lifetimes depend on security policy and configuration. Never assume every application has the same session duration or that every interaction on a page extends the session.

## 2. Overall Flow When a Session Expires

Suppose a user opens an order details page, leaves the tab open for a while, and then clicks confirm. The browser sends the request, but the session cookie has expired. The server must recognize that the request is no longer authenticated, return an appropriate response, and perform no business mutations.

```mermaid
flowchart TD
    U[User interacts with View] --> B[Browser sends request]
    B --> S{Session / credentials still valid?}
    S -->|Yes| C[Controller receives request]
    C --> M[Model processes and validates rules]
    M --> R[Success or business error response]
    S -->|No| E[Security layer rejects request]
    E --> F{Client type}
    F -->|Server-side HTML| L[Redirect to login or session-expired page]
    F -->|API / SPA| A[401 or authentication error code]
    R --> V[View displays result]
    L --> V
    A --> V
```

In Spring Security, security filters typically verify authentication before a request reaches the Controller. Therefore, not every expired-session request is handled by a specific Controller method. Configure the entry point, access denied handler, or exception handler appropriate for each interface type.

### Key Principles

- Unauthenticated requests must never execute business actions.
- Never treat data displayed in the browser as proof that the session is still valid.
- Session-expired responses must be distinct from validation errors, business errors, and server errors.
- After the user logs back in, the application must decide whether the action can proceed or requires reloading and reconfirming data.
- Never redirect blindly to a client-supplied URL without validating the destination.

## 3. Handling Session Expiration for Server-Rendered HTML Pages

In server-rendered HTML applications, a common approach is redirecting the user to the login page or a session-expired notice page. The destination page can explain that the session is no longer valid and prompt the user to log in again.

Illustrative flow:

1. User sends a request from an open page.
2. The security layer detects the request is unauthenticated.
3. The application saves a safe return destination if policy allows.
4. The browser is redirected to the login page.
5. After successful login, the application validates the return destination and reloads the resource.
6. The user reconfirms the action if data or preconditions could have changed.

Do not automatically replay a state-mutating POST merely because the user just logged back in. The old request might have reached the server before a connection drop, or business state may have changed in the meantime. For critical actions, reload the current state and let the user confirm again.

### Keeping a Safe Return Destination

If the application wants to bring the user back to their pre-login page, store only a validated internal path. Never use an arbitrary URL from a query parameter as a redirect target, as it can introduce an open redirect vulnerability.

- Accept only relative paths belonging to the application.
- Use an allowlist of valid routes.
- Strip schemes, hosts, and unwanted URL forms.
- If no safe destination can be determined, redirect to a default post-login page.

The return destination should only assist navigation. It is never trusted data to bypass permission checks or business rules.

## 4. Handling Session Expiration for APIs and SPAs

For JavaScript UIs or mobile apps, an HTML redirect response can be hard to handle. The client expects JSON, yet receives an HTML login page, sometimes with status `200 OK` after following redirects. The UI code may then try to parse HTML as JSON and display a confusing error.

An API contract should return a consistent status and error structure:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Authentication required",
  "status": 401,
  "code": "SESSION_EXPIRED",
  "detail": "Your session has expired. Please sign in again."
}
```

The client can handle `401` in a centralized place:

- Stop subsequent operations that require authentication.
- Display a session-expired message.
- Navigate to the login flow or open a re-authentication dialog.
- After re-authenticating, reload required data.
- Never automatically replay arbitrary `POST`/`PUT`/`PATCH`/`DELETE` requests.

`401 Unauthorized` indicates the request lacks valid authentication credentials. `403 Forbidden` indicates the user is authenticated but not permitted to perform the action. Never use these two codes interchangeably, because the client needs to know whether to prompt for re-login or show an insufficient-permissions message.

### Client-Side Response Handling Example

```javascript
async function loadOrder(orderId) {
  const response = await fetch("/api/orders/" + orderId, {
    headers: { "Accept": "application/json" }
  });

  if (response.status === 401) {
    authState.markExpired();
    showSessionExpiredMessage();
    return;
  }

  if (response.status === 403) {
    showAccessDeniedMessage();
    return;
  }

  if (!response.ok) {
    showLoadError();
    return;
  }

  const order = await response.json();
  renderOrder(order);
}
```

This is an illustrative example; in a real application, authentication error handling should be centralized in an HTTP client or middleware so every screen behaves consistently. Never expose tokens, cookies, or credentials in displayed messages or browser logs.

## 5. Page Reloads and the Post/Redirect/Get Pattern

A user may click Refresh while viewing a page or right after submitting a form. If the final response came directly from a POST, the browser may ask whether to resubmit the form. If the user confirms, the action can be sent a second time.

The **Post/Redirect/Get (PRG)** pattern addresses most of this scenario:

1. Browser sends a POST to create or modify data.
2. Server authenticates, validates, and processes business logic.
3. On success, the Controller returns a redirect to a GET URL.
4. Browser sends a GET and receives the result page.
5. Refreshing the result page merely resends the GET.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller
    participant Service as Application service
    participant Model
    User->>Browser: Submit form
    Browser->>Controller: POST /orders/42/confirm
    Controller->>Service: confirm(command)
    Service->>Model: Validate and update state
    Model-->>Service: Saved successfully
    Service-->>Controller: Completed after transaction
    Controller-->>Browser: 303 See Other /orders/42
    Browser->>Controller: GET /orders/42
    Controller-->>Browser: 200 OK + HTML
    Browser-->>User: Display result page
```

Spring MVC Controller example:

```java
@PostMapping("/{id}/confirm")
public String confirm(
        @PathVariable UUID id,
        @Valid @ModelAttribute("form") ConfirmOrderForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "orders/confirm";
    }

    orderApplicationService.confirm(
        new ConfirmOrderCommand(id, principal.userId(), form.note())
    );

    redirectAttributes.addFlashAttribute(
        "message", "Order has been confirmed"
    );
    return "redirect:/orders/" + id;
}
```

Spring MVC typically performs a redirect when a Controller returns a `redirect:` string; you can configure or choose the redirect status matching your HTTP contract. With PRG, `303 See Other` explicitly conveys that the browser should fetch the target URL via GET after a POST. Verify the actual status in configuration and Controller tests.

### PRG Does Not Guarantee Exactly-Once Execution

PRG stops refreshing the result page from resending the POST in the normal flow. It does not solve every duplicate-submission scenario:

- The user clicks the button multiple times before the redirect arrives.
- The client resends the request due to a timeout.
- A proxy or application retries a request.
- The user opens multiple tabs and submits the same action.
- The server committed the change, but the connection dropped before the client received the response.

For high-impact actions like creating orders, payments, or reservations, add business-level protection such as idempotency keys, unique transaction IDs, or valid state-transition checks.

## 6. Idempotency and Preventing Duplicate Actions

An operation is **idempotent** when executing it multiple times under the same conditions yields the same final result as executing it once. `GET` is defined as safe and idempotent in HTTP semantics; `PUT` and `DELETE` also carry idempotent semantics by standard, though implementations must still honor the contract. `POST` is not inherently idempotent.

For example, an order confirmation command can be designed to:

- Transition the order from `DRAFT` to `CONFIRMED` the first time.
- On subsequent calls, detect the order is already confirmed and return an appropriate result without triggering side effects again.

If every incoming POST creates a new charge or dispatches a new shipping request, relying solely on disabling the UI button is insufficient.

### Idempotency Keys

The client can generate a unique key for a single submission intent and send it with the request. The server stores the key alongside the processing result within an appropriate scope. If the same key arrives again, the server returns the recorded result instead of repeating the action.

A simple contract:

```http
POST /api/payments
Idempotency-Key: 8f6b1e2a-...
Content-Type: application/json
```

The server must define key scope, retention duration, behavior when the same key is sent with a different payload, and atomicity between recording the key and applying the business effect. Keys are not an authentication or authorization mechanism; requests still must be authenticated and authorized.

### State Checks in the Model

Even without an idempotency key, the Model must protect state transitions:

```java
public void confirm(Instant now) {
    if (status == OrderStatus.CONFIRMED) {
        return; // If business rules define repeated confirmation as a no-op.
    }

    if (status != OrderStatus.DRAFT) {
        throw new InvalidOrderStateException();
    }

    status = OrderStatus.CONFIRMED;
    confirmedAt = now;
}
```

Repeated behavior must be decided by business requirements. Some systems should return `409 Conflict` when an order is already confirmed; others return the current state to support safe retries. If the action causes external side effects like charging money, sending notifications, or creating shipments, ensure those side effects are also deduplicated.

## 7. Back Button, Browser Cache, and Stale Data

When the user clicks Back, the browser can retrieve the page from several sources:

- **HTTP cache:** caches responses per cache policy and may reuse or revalidate with the server.
- **Back/Forward Cache (BFCache):** saves a live snapshot of the page, including DOM and JavaScript state, for instant restoration during Back/Forward navigation.
- **Reload from server:** the browser sends a fresh request if it cannot or chooses not to restore a cached snapshot.

These mechanisms differ. Never assume Back always sends a fresh request or always restores exact prior state. BFCache can restore a page that is stale compared to server data; HTTP cache follows its own rules driven by headers.

### Data on the Page May Already Be Stale

Example:

1. A user opens an order page while its status is `DRAFT`.
2. Someone else confirms the order.
3. The first user switches to another tab or navigates to another page.
4. The user clicks Back, and the browser restores the old page, still showing the confirm button.
5. The user clicks the button and sends a POST.

The UI may display stale data, so the server must load the current state and re-verify rules before processing. Never trust state stored in the DOM, hidden inputs, or JavaScript state.

### Synchronizing When a Page Is Restored

You can use the `pageshow` event to detect when a page is displayed, including restoration from BFCache. `event.persisted` indicates whether the page was restored from BFCache in supporting browsers:

```javascript
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    refreshVisibleData();
  }
});
```

In SPAs, you can refresh data when a route is reactivated or when a tab becomes visible. Refreshing should be controlled to avoid unnecessary API calls every time a user switches tabs.

Never rely on `pageshow` as a security boundary. It is only a UI sync mechanism; the server must always authenticate and verify state when receiving actions.

## 8. Cache Policies for Pages with Sensitive Data

Cache headers determine how browsers and proxies store or reuse responses. Choose policies based on sensitivity and tolerance for stale data.

| Directive | General Meaning | Typical Use Cases |
|---|---|---|
| `no-store` | Do not store response in any cache | Pages containing sensitive data where storage must be avoided |
| `no-cache` | May store, but must revalidate before reuse | Content needing freshness verification with the server |
| `private` | Cacheable only by client, not shared caches | Personalized pages that must not be cached on shared proxies |
| `max-age` | Duration response remains fresh in cache | Content reusable for a bounded time window |

Example header for a sensitive page:

```http
Cache-Control: no-store
```

For less sensitive personalized content requiring revalidation, `private, no-cache` can be considered. Understand accurately that `no-cache` does not mean "do not store"; if the goal is prohibiting storage, `no-store` is the right directive. Actual behavior should be verified across target browsers and proxies in your deployment environment.

Do not apply `no-store` mechanically to every resource. Versioned/hashed CSS, JavaScript, and public images benefit from long-term caching. Distinguish public static assets from personalized pages or sensitive responses.

Certain headers can affect BFCache eligibility depending on browser and context. Do not try to force BFCache off solely as a substitute for server-side validation. If a page is restored, refresh needed data and still validate every operation on the server.

## 9. Unsaved Forms and Back-Navigation Behavior

A user may fill out a long form, navigate to another page, or have their session expire. When returning, data may remain in form memory, be restored by the browser, or be lost. The application must decide explicitly which data should be recoverable.

### Options for Retaining Form Data

| Storage Option | Advantages | Limitations & Notes |
|---|---|---|
| Keep in DOM / BFCache | No extra storage needed, fast restore | Not guaranteed to be used; may be lost on tab close or reload |
| Server-side session | Restorable across requests and devices per session | Must limit duration, size, and handle session expiration |
| `sessionStorage` | Keeps data within one tab across reloads | Not shared across tabs; still client-side data |
| `localStorage` | Survives closing and reopening the browser | Long-lived, readable by same-origin scripts; unsuitable for sensitive data |
| Server-side persisted draft | Reliable restore and cross-device sync | Needs authorization, expiration, draft deletion, and conflict handling |

Never store passwords, tokens, payment details, or sensitive info in Web Storage to restore forms. If drafts must be saved, model a draft as its own business resource with authentication, authorization, expiration, and cleanup rules.

### Distinguishing a Draft from Submitted Data

A form currently being edited is not saved data yet. The View should clearly reflect its state:

- Unsaved changes present.
- Submitting.
- Saved successfully.
- Submission failed and needs retry.
- Session expired; user must re-authenticate.
- Draft is stale or modified by someone else.

When appropriate, the application can warn before the user leaves a page with unsaved changes. Browser leave warnings only assist UX; they do not replace draft saving if business requirements guarantee zero data loss.

## 10. Flash Messages and Data Across Redirects

In Spring MVC applications, `RedirectAttributes.addFlashAttribute()` can store temporary data to display after a redirect. Flash attributes typically pass through one subsequent navigation and are not a long-term state store.

Example:

```java
redirectAttributes.addFlashAttribute(
    "message", "Information has been saved"
);
return "redirect:/profile";
```

Flash messages suit brief notifications after a successful POST. Never store entire entities or sensitive data in flash scope. With multiple tabs or concurrent redirects, understand how the framework stores and consumes flash attributes; a notification may get attached to a different next request than expected if multiple navigations occur simultaneously.

If information must persist longer, store the appropriate state in the Model or database and reload it via GET. A flash message is only a temporary notification, not a business source of truth.

## 11. Handling CSRF and Session Timeouts

For applications using cookies for authentication, the browser automatically sends cookies with matching requests. Therefore, state-changing endpoints require Cross-Site Request Forgery (CSRF) protection per the security architecture.

When a session expires, the CSRF token bound to the old session may also become invalid. Users can encounter a CSRF error when submitting a form from a long-open page.

How to handle this:

- Ensure all state-changing requests use appropriate HTTP methods; never use GET to perform actions.
- Keep CSRF protection enabled for cookie/session-authenticated flows per security configuration.
- When a token expires, return a clear message prompting the user to reload the form to obtain a fresh token.
- Never silently skip CSRF validation merely because a request originates from a page within the same application.
- After re-authenticating, generate a new form/request with the current token.

A CSRF token is not a session identifier and does not replace authentication. Protect session cookies with appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite` per deployment setup, while still checking permissions and business rules.

## 12. Concurrent State and Stale Data

Even when a session remains valid, page data can become stale because another user or a background job modified the Model. This is a data consistency issue, not purely a browser issue.

A common approach is optimistic locking with a version field:

```java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;
}
```

When displaying data to the client, include the version in a form field or response if the contract requires version checks. On update, the application service or repository must ensure the version still matches. On conflict, return `409 Conflict` or display a message prompting the user to reload the data.

A client-sent version is not trusted proof of permissions or state; it is strictly a condition to detect stale data. The server must still load current state and enforce invariants. For sensitive forms, you can offer two options: reload and retry, or copy the user's entered input into a safe draft.

## 13. Testing Lifecycle Scenarios

Do not test only the happy path. Simulate session expiration, duplicate requests, refreshes, and navigating back to old pages.

| Scenario | What to Verify |
|---|---|
| GET with valid session | Controller loads data and renders the right View |
| GET with expired session | HTML client redirects to login or session-expired page |
| API request with expired session | Returns `401` per JSON contract; does not return a login HTML page disguised as success |
| Authenticated user lacking permissions | Returns `403` or matching response |
| Successful POST followed by refresh | PRG makes browser reload GET without resending the normal POST |
| Duplicate POST submission | Model or idempotency mechanism prevents duplicate effects per policy |
| Back restores old page | Visible data refreshes when needed; actions are still validated on the server |
| Expired CSRF token | Request is rejected and user receives instructions to reload the form |
| Data updated in another tab | Optimistic locking or business rules detect the conflict |
| Form with unsaved changes | User is warned or can restore draft as designed |
| Re-login after timeout | Navigates to a safe destination; does not auto-replay sensitive actions |

With Spring MVC, `MockMvc` can verify statuses, redirects, sessions, and error responses. Security tests can use Spring Security test utilities to simulate authenticated, unauthenticated, or unauthorized users. Real browser tests should verify Back/Forward Cache behavior across supported browsers.

## 14. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Believing a visible page means the session is still valid | Actions may be attempted in an unauthenticated state | Verify authentication on every server request |
| Expired API returning HTML login with status `200` | Client cannot distinguish authentication failure | Return `401` with a stable API error structure |
| Auto-replaying POST after re-login | Can cause duplicate or untimely business effects | Reload data and ask for reconfirmation |
| Relying only on PRG against duplicate submissions | Does not protect against retries or multiple tabs | Use idempotency or server-side state rules |
| Assuming Back always fetches a fresh page | View may display a stale snapshot | Refresh data as needed and always verify on the server |
| Using `no-cache` expecting zero storage | Response can still be cached and only revalidated | Use `no-store` when storage must genuinely be prevented |
| Storing sensitive forms in `localStorage` | Data persists long-term and is readable by same-origin scripts | Use server-side drafts with permissions and expiration |
| Using unvalidated return URLs | Can introduce open redirects | Allow only internal paths or an allowlist |
| Treating CSRF token and session as identical | Can mishandle lifecycles and security mechanisms | Manage authentication, sessions, and CSRF separately |
| Not checking concurrent data | Overwrites newer state with a stale form | Apply versioning or appropriate locking |

## 15. MVC Page Lifecycle Design Checklist

- Are sessions, tokens, and UI data given distinct lifecycles?
- Is every request authenticated and authorized on the server?
- Do HTML and API endpoints have session-expiration contracts suited to each client type?
- Are post-login redirects restricted to safe internal destinations?
- Do successful POSTs use PRG where appropriate?
- Do retryable actions have idempotency or state checks?
- Could Views be restored from BFCache or HTTP cache displaying stale data?
- Are cache policies aligned with response sensitivity?
- Are unsaved forms handled proportionally to data criticality?
- Is CSRF protection maintained properly for state-mutating requests?
- Is concurrent data protected from stale updates?
- Are session timeouts, refreshes, Back navigation, retries, CSRF, and data conflicts tested?

## Conclusion

Session expiration, page reloads, and back navigation are normal occurrences in a web application's lifecycle. An MVC application must authenticate every request on the server, separate HTML responses from API contracts, use PRG for appropriate forms, protect repeated actions with idempotency or business rules, and refresh data when the browser restores an old page. Cache policies, draft persistence, and CSRF handling must match data sensitivity. When these boundaries are clear, users can continue working safely without confusing displayed state with the application's real state.
