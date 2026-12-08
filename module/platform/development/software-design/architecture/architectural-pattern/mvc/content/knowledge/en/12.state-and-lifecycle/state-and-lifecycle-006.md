# Cookies, Sessions, and Flash Data Across Redirects

HTTP is designed around a request/response model: each request is processed independently, and the server does not automatically remember previous requests coming from the same user. However, web applications often need to maintain login state, shopping carts, language preferences, or temporary data across a multi-step flow. Cookies, sessions, and flash data across redirects are the mechanisms commonly used to satisfy this need.

In the **Model–View–Controller (MVC)** pattern, the Controller receives requests and coordinates responses, the Model manages state and business rules, and the View presents data. Choosing where to store state directly affects the boundary between client and server, data lifecycle, security, and how the Controller handles redirects.

Cookies are stored in the browser and sent along with matching requests. Sessions typically store data on the server side and use an identifier to link requests. Flash attributes are short-lived data passed from one request to the next, commonly used with the Post/Redirect/Get (PRG) pattern. These three concepts are related, yet not interchangeable.

## 1. Why Do Web Applications Need to Maintain State?

Consider a user who logs in and opens their shopping cart page. When navigating to the checkout page, the application needs to know which user is acting and which cart to display. If each request had zero linking information, the application could not maintain a continuous experience.

Examples of state include:

- Authenticated user identity.
- Shopping cart ID or session ID.
- Language and UI preferences.
- Draft data in a multi-step workflow.
- A "Saved successfully" notification after a redirect.
- Filters or the current page of a list.

Not all data needs long-term storage. Some data needs to exist only for a single request, some for a single session, and some must be durably persisted in a database. Picking the wrong scope can cause data to vanish too early, linger too long, or be exposed.

## 2. What Is a Cookie?

A cookie is a small piece of data that the server asks the browser to store. The server sends a cookie in the `Set-Cookie` header; the browser stores the cookie according to the specified attributes and automatically sends it back in the `Cookie` header on matching requests.

For example, the server sends:

~~~http
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax
~~~

On subsequent requests matching the cookie's scope, the browser may send:

~~~http
Cookie: theme=dark
~~~

Cookies are stored on the client side. Therefore, users can delete or modify cookies via the browser or request-crafting tools. The application must treat cookie values as untrusted data unless protected by an appropriate verification mechanism. Even signed or encrypted cookies require checking expiration, purpose, and access permissions.

### 2.1. Important Attributes

| Attribute | Meaning | Notes |
|---|---|---|
| `Name=Value` | Cookie name and value | Should not contain plaintext secrets |
| `Expires` | Timestamp when the cookie expires | Based on an absolute date and time |
| `Max-Age` | Lifetime in seconds | Usually takes precedence when present alongside `Expires` |
| `Domain` | Host scope permitted to receive the cookie | Set only when sharing across subdomains is genuinely needed |
| `Path` | Request path scope | Limits where the browser sends the cookie; not a strong security boundary |
| `Secure` | Send cookie only over HTTPS connections | Required for session cookies in HTTPS environments |
| `HttpOnly` | Browser JavaScript cannot read the cookie via standard APIs | Reduces cookie theft via XSS, though does not prevent XSS from acting on the user's behalf |
| `SameSite` | Controls sending cookies in cross-site contexts | Helps mitigate CSRF risks; does not replace full CSRF protection |

Without `Expires` or `Max-Age`, a cookie is typically a browser session cookie and may be removed when the browser session ends. Browser session-restore behavior can make actual deletion timing vary; do not rely on this as a security expiration guarantee.

### 2.2. What Are Cookies Suitable For?

Cookies are usually suited for small, low-sensitivity data that needs to be sent automatically by the browser, such as:

- UI preferences such as theme.
- Display locale or language.
- A random session identifier.
- Minor convenience selections that can be restored.

Cookies are unsuitable for storing plaintext passwords, OTPs, card details, admin privileges, or business data that users could tamper with. Cookies also have size limits and are sent with matching requests, so storing large data inflates request size.

## 3. What Is a Session?

A session is a mechanism for an application to maintain server-side state across multiple requests. When a user begins a session, the server creates or uses a session and issues the browser an identifier. The browser typically stores this identifier in a cookie, such as `JSESSIONID` in Servlet applications.

Basic flow:

1. Browser sends a request without a session.
2. Server creates a session and stores data on the server side.
3. Server sends a cookie containing the session ID.
4. Browser sends the cookie back on matching requests.
5. Server uses the session ID to look up the corresponding session data.
6. When the session expires or is invalidated, session data is freed per the application/container mechanism.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Application Server
    participant Store as Session Store

    B->>S: GET /login
    S->>Store: Create session
    Store-->>S: Session ID + data
    S-->>B: Set-Cookie: JSESSIONID=...
    B->>S: POST /login + Cookie
    S->>Store: Look up session by ID
    Store-->>S: Current session
    S->>Store: Update authentication state
    S-->>B: Response
~~~

The session ID is a reference key to server-side state, not the entire session data itself. Users can see the cookie holding the ID, but must not be able to deduce session contents from that ID.

### 3.1. Sessions in Servlets

The Servlet API provides `HttpSession` to store data bound to a session:

~~~java
@WebServlet("/cart")
public class CartServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        HttpSession session = request.getSession();

        String cartId = (String) session.getAttribute("cartId");
        if (cartId == null) {
            cartId = UUID.randomUUID().toString();
            session.setAttribute("cartId", cartId);
        }

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Cart: " + cartId);
    }
}
~~~

`request.getSession()` creates a session if none exists. To obtain the current session without creating a new one, use `request.getSession(false)`; the result may be `null`.

Do not store overly large objects, connections, request/response objects, or non-safely-serializable data in the session. Sessions usually outlive a single request and may be shared across multiple requests or server nodes.

### 3.2. A Session Is Not a Business Database

Sessions suit temporary state tied to a working session and should not become the long-term store for all application data. For instance, a shopping cart can be referenced by a cart ID in the session, while cart data that must survive across devices or after logout should normally be stored in a persistent data store linked to the account.

If a session is lost due to expiration, restart, or cache eviction, the application should not lose already-confirmed business data. Clearly separate what is temporary from what must exist independently of the session.

## 4. Distinguishing Cookies and Sessions

| Criterion | Cookie | Session |
|---|---|---|
| Primary storage location | Browser | Server side or session store |
| Data sent over the network | Cookie value sent with matching requests | Usually only the session ID is sent in a cookie |
| Can the user modify directly? | Yes | Cannot modify server-side session data merely by editing the cookie ID |
| Capacity | Small, bounded by browser and server | Depends on store configuration, yet still needs bounds |
| Lifecycle | Per `Expires`/`Max-Age` or browser lifecycle | Per timeout, invalidation, and storage policy |
| Usage examples | Theme, locale, session ID | Session identity, short-lived draft, workflow state |
| Primary risks | Value tampering, theft, automatic transmission | Session hijacking, fixation, storing too much data, cross-scope sharing |

Cookies and sessions usually work together: the cookie carries the session ID, while the session store holds the state. Applications can also pass session IDs in URLs or other mechanisms; however, that is generally discouraged because the ID can leak via history, logs, or referrers.

## 5. What Is Flash Data Across Redirects?

In web applications, after successfully handling a POST, the Controller commonly redirects the browser to another URL. This pattern is called **Post/Redirect/Get (PRG)**:

1. Browser sends a POST.
2. Server processes the operation.
3. Server returns a redirect response.
4. Browser sends a GET to the target URL.
5. The result page is displayed.

PRG lets the user refresh the result page without resubmitting the POST they just performed. However, the GET request is a brand-new request. Model attributes from the POST request do not automatically carry over to the GET request.

Sometimes a small piece of data needs to move from POST to GET, such as a "Profile saved" message. That short-lived data is commonly called **flash data** or **flash attributes**.

~~~mermaid
sequenceDiagram
    actor User as User
    participant B as Browser
    participant C1 as POST Controller
    participant F as Flash Store
    participant C2 as GET Controller

    User->>B: Submit form
    B->>C1: POST /profile
    C1->>C1: Update profile
    C1->>F: Save temporary message
    C1-->>B: Redirect /profile
    B->>C2: GET /profile
    C2->>F: Retrieve flash data
    F-->>C2: Temporary message
    C2-->>B: HTML + message
    B-->>User: Display result
~~~

Flash data has a short lifecycle, usually intended only for the next matching request and discarded once consumed. It fits success notices, warnings, or brief errors after a redirect, not storage for entire forms or business data.

## 6. Flash Attributes in Spring MVC

Spring MVC provides `RedirectAttributes` to pass data across a redirect. Two usages should be distinguished:

- `addAttribute(...)`: appends attributes to the redirect URL, typically as path variables or query parameters.
- `addFlashAttribute(...)`: stores temporary data so the target request can receive it without putting that data in the URL.

Example:

~~~java
@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("form") ProfileForm form,
        BindingResult errors,
        RedirectAttributes redirectAttributes
) {
    if (errors.hasErrors()) {
        return "profile/edit";
    }

    profileService.update(form);
    redirectAttributes.addFlashAttribute(
            "successMessage",
            "Profile has been updated."
    );
    return "redirect:/profile";
}

@GetMapping("/profile")
public String profile() {
    return "profile/detail";
}
~~~

The target View can read the flash attribute:

~~~html
<div th:if="${successMessage}" th:text="${successMessage}"></div>
~~~

Spring typically stores flash attributes temporarily via `FlashMap`, usually backed by the session in standard web applications. A `FlashMap` can be bound to the target redirect path and parameters to reduce the chance of data being consumed by an unrelated request. Storage details and configuration may depend on the deployment environment.

Do not use flash attributes to pass passwords, OTPs, access tokens, or sensitive data. Nor should they be used to pass large objects or state that needs to survive across multiple steps.

## 7. Choosing Where to Store Data by Scope and Lifecycle

A key design question is: how long does the data need to exist, and where does it need to be shared?

| Scope | Appropriate Mechanism | Examples |
|---|---|---|
| Within one request execution | Request attribute or request model | Binding errors, data to render the current page |
| To the next GET request | Flash attribute | Notification after a successful save |
| Within a working session | Session | Login state, short-lived draft ID |
| Across sessions or devices | Database or durable store | Orders, account-bound cart, profile |
| Client needs to keep a small preference | Cookie | Theme, locale |
| Shared across systems | API, token, or appropriate data store | Reference IDs or service-managed state |

Do not choose the session merely because it is convenient to read data on the next request. Consider whether the data needs to survive when the user closes the browser, logs in on another device, or when the server restarts.

## 8. Sessions in Spring MVC

Spring MVC can work with `HttpSession` directly or use `@SessionAttributes` for model data that needs to persist across a single Controller workflow.

### 8.1. Using `HttpSession` Directly

~~~java
@PostMapping("/cart/items")
public String addItem(
        @RequestParam String productId,
        HttpSession session
) {
    CartDraft draft = (CartDraft) session.getAttribute("cartDraft");
    if (draft == null) {
        draft = new CartDraft();
    }

    draft.add(productId);
    session.setAttribute("cartDraft", draft);
    return "redirect:/cart";
}
~~~

This example illustrates keeping a short-lived draft. In a real application, clarify whether cart data should reside in the session or a persistent store; also verify product, price, and stock from a trusted source whenever performing business operations.

### 8.2. Using `@SessionAttributes` for a Controller Workflow

~~~java
@Controller
@RequestMapping("/checkout")
@SessionAttributes("checkoutDraft")
public class CheckoutController {

    @ModelAttribute("checkoutDraft")
    public CheckoutDraft checkoutDraft() {
        return new CheckoutDraft();
    }

    @PostMapping("/address")
    public String saveAddress(
            @ModelAttribute("checkoutDraft") CheckoutDraft draft,
            @Valid @ModelAttribute("addressForm") AddressForm form,
            BindingResult errors
    ) {
        if (errors.hasErrors()) {
            return "checkout/address";
        }

        draft.setAddress(form.toValue());
        return "redirect:/checkout/shipping";
    }

    @PostMapping("/complete")
    public String complete(
            @ModelAttribute("checkoutDraft") CheckoutDraft draft,
            SessionStatus sessionStatus
    ) {
        checkoutService.complete(draft);
        sessionStatus.setComplete();
        return "redirect:/orders/confirmation";
    }
}
~~~

`@SessionAttributes` instructs Spring to keep the specified model attributes in the session for the duration of the Controller workflow. When the workflow completes, `SessionStatus.setComplete()` tells Spring to stop retaining those attributes. It does not invalidate the entire HTTP session or log the user out.

The example above is simplified to demonstrate the mechanism. In a real application, you need draft validation, authorization checks, business error handling, and safeguards against using stale pricing or stock at final confirmation.

## 9. Session Lifecycle and Login Management

A session can end in several ways:

- The user logs out and the application explicitly invalidates the session.
- The session remains inactive past its timeout.
- An administrator or operations system revokes the session.
- The session store is cleared or the server loses state due to deployment configuration.

On logout, invalidate the current session and remove the session cookie according to application configuration. Servlet example:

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

The container or security framework typically manages the session cookie. If the application manages a cookie manually, deleting it requires sending a cookie with the exact same name, `Domain`, and `Path` as the original cookie, while setting its expiration in the past or `Max-Age` to `0`.

### 9.1. Session Timeout

Timeout limits how long a session can remain inactive. In Servlets, you can configure timeout in seconds (representing minutes of inactivity):

~~~java
session.setMaxInactiveInterval(20 * 60);
~~~

The value above illustrates 20 minutes of inactivity. Timeout must balance user experience against application sensitivity. Hitting a timeout does not mean persisted business data is deleted; only temporary session state is terminated.

### 9.2. Session Fixation

Session fixation occurs when an attacker tricks a victim into using a session ID known to the attacker. After login, if the application continues using the same ID, the attacker can exploit it.

After authentication or privilege escalation, the application should rotate the session ID or create a new session using the framework's protection mechanism. Spring Security provides session fixation protection strategies; use supported configuration rather than ad-hoc custom code.

## 10. Cookie and Session Security

A session ID is high-value information: anyone holding a valid ID may be able to hijack the user's session. Protect both the cookie and server-side state.

### 10.1. Use HTTPS and `Secure`

Session cookies should be sent over HTTPS and marked with the `Secure` attribute. If a cookie is transmitted over unencrypted HTTP, anyone observing the network can steal the session ID.

### 10.2. Use `HttpOnly`

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie` in standard browsers. It helps reduce cookie theft via certain forms of XSS, though it does not stop malicious scripts from making requests on the user's behalf within the compromised page. XSS prevention is still required.

### 10.3. Choose `SameSite` Appropriately

- `Strict`: restricts sending cookies in almost all cross-site navigation contexts; may affect flows coming from external links.
- `Lax`: generally allows cookies on certain safe top-level navigations while blocking many other cross-site requests.
- `None`: allows sending cookies in cross-site contexts and requires `Secure` in modern browsers.

The choice depends on login flows, third-party integrations, and application architecture. `SameSite` is one layer of CSRF defense, not a replacement for CSRF tokens or `Origin`/`Referer` checks where appropriate.

### 10.4. Do Not Store Sensitive Data in Plaintext Cookies

Do not store passwords, OTPs, card numbers, or admin roles directly in cookies. Even encrypted or signed cookies require proper key management, expiration, revocation, and replay protection. For authentication state, use a session or token mechanism designed for that purpose.

### 10.5. Protect the Session Store

The session store must have restricted access, network protection, and expiration policies. Do not store unnecessary sensitive data. If using Redis or a centralized store, ensure authentication, transport encryption, and proper access control.

## 11. Cookies in Jakarta Servlet and Attribute Configuration

With the Servlet API, a cookie can be created as follows:

~~~java
Cookie themeCookie = new Cookie("theme", "dark");
themeCookie.setPath("/");
themeCookie.setMaxAge(30 * 24 * 60 * 60);
themeCookie.setHttpOnly(true);
themeCookie.setSecure(true);
response.addCookie(themeCookie);
~~~

This example suits a UI preference cookie in an HTTPS application. `HttpOnly` may be omitted if the client must read the cookie via JavaScript; otherwise, enable it. For container-managed session cookies, configure attributes in the Servlet container or framework rather than creating session cookies manually.

Depending on the Servlet API version, configuring `SameSite` may vary. Newer versions support extended cookie attributes; on older versions, configuration at the container or reverse proxy may be needed. Avoid ad-hoc header string concatenation when the framework provides safe configuration APIs.

With Spring, `ResponseCookie` can be used to build application cookies:

~~~java
ResponseCookie cookie = ResponseCookie.from("theme", "dark")
        .path("/")
        .maxAge(Duration.ofDays(30))
        .secure(true)
        .httpOnly(true)
        .sameSite("Lax")
        .build();

response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
~~~

Do not use this theme cookie example to hand-roll session authentication. Authentication cookies must follow the configuration and lifecycle managed by the security framework.

## 12. How Do Flash Data, Query Parameters, and Session Drafts Differ?

Across a redirect, there are several ways to pass data to the next request. Choose based on sensitivity and required lifespan.

| Mechanism | Where Data Lives | Lifecycle | Best Suited For |
|---|---|---|---|
| Query parameter | URL | May persist in bookmarks, history, and logs | Search filters, page, tab, non-sensitive values |
| Flash attribute | Temporary server/framework store | Usually used on the next matching request | Success messages, brief warnings |
| Session attribute | Server-side session | Until removed, timed out, or invalidated | Multi-step drafts, session state |
| Database draft | Durable data store | Per business policy | Long flows, resumable across devices |
| Cookie | Browser | Per cookie expiration | Small client-held preferences |

Query parameter example:

~~~java
redirectAttributes.addAttribute("page", 2);
redirectAttributes.addAttribute("sort", "createdAt");
return "redirect:/orders";
~~~

The target URL may contain `?page=2&sort=createdAt`. This data is bookmarkable and shareable, so it must not contain secrets or sensitive personal data.

Flash attribute example:

~~~java
redirectAttributes.addFlashAttribute(
        "notice",
        "Order has been created."
);
return "redirect:/orders/" + orderId;
~~~

Session draft example:

~~~java
session.setAttribute("checkoutDraft", draft);
return "redirect:/checkout/shipping";
~~~

A draft may span multiple requests in a workflow, requiring control over ownership, timeout, size, and deletion timing.

## 13. Choosing Mechanisms by Scenario

### Scenario A: Remembering User Language

Locale is a small preference that can be stored in a cookie if the application wants to retain it across sessions. The server must validate the locale value against a supported allowlist and never use arbitrary strings as file paths or resource names.

### Scenario B: Showing a Notification After Saving a Profile

Use a flash attribute to show "Profile updated" after a redirect. There is no need to create a long-lived session draft for a one-time notification.

### Scenario C: Maintaining Login State

Use a properly configured session or security framework mechanism. The cookie should carry only a session ID or properly designed credential token; never store plaintext passwords.

### Scenario D: Multi-Step Checkout

Incomplete data can be stored in a server-side draft or database, bound to the user and given an expiration. Do not store CVVs, OTPs, or payment secrets in a session draft. Before final confirmation, reload and verify prices, inventory, and permissions from trusted sources.

### Scenario E: Preserving Order List Filters

If filters are non-sensitive and need bookmarking/sharing, query parameters are usually better than sessions. The URL describes search state clearly and can be reloaded.

## 14. Common Design Mistakes

### Storing Too Much Data in the Session

Sessions bloat when filled with entire entities, large lists, or duplicated data. This increases memory usage, replication overhead, and conflict risk across concurrent requests. Store only essential temporary data or reference IDs.

### Using Cookies to Store Business State

Cookies can be altered and come from the client. Do not use cookies to determine prices, roles, permissions, or order statuses without proper verification and design. Critical data must be determined on the server side.

### Putting Session IDs in URLs

Session IDs in URLs can appear in browser history, logs, bookmarks, and referrers. Use cookies with appropriate security flags for standard web applications.

### Using Flash Attributes for Long-Term Data

Flash data normally survives only until the matching target request. If users need to resume a workflow across multiple pages or days, use a lifecycle-managed session draft or a persistent draft.

### Using Sessions as a Replacement for a Database

Sessions can expire or be cleared. Confirmed orders, payments, and profiles must be persisted in durable storage per business requirements.

### Failing to Clear Session Data Upon Completion

Checkout drafts or temporary state can linger after completion, causing subsequent requests to reuse stale data. Remove attributes or mark `@SessionAttributes` status complete at the right time.

### Believing `SameSite` Alone Prevents CSRF

`SameSite` reduces certain cross-site requests but is not a complete defense on its own. Use CSRF tokens and security checks appropriate for the authentication method and application flows.

### Not Rotating Session IDs After Login

If the old session ID is kept after user privileges change, the application may be exposed to session fixation. Use the framework's session fixation protection.

## 15. Testing Cookies, Sessions, and Flash Data

### Cookie Testing

- Cookie is sent with the expected `Path`, `Domain`, and expiration.
- Authentication cookies carry `Secure`, `HttpOnly`, and `SameSite` per policy.
- Cookie deletion uses the exact same name and scope with which it was created.
- Invalid cookie values are safely rejected or ignored.

### Session Testing

- Subsequent requests with a valid session ID access the expected state.
- Missing or non-existent sessions are handled properly.
- Logout invalidates the session.
- Session timeout terminates temporary state.
- Session ID changes according to policy after authentication/privilege elevation.
- Draft data cannot be accessed by another user.

### Flash Attributes and PRG Testing

- Successful POST redirects to the correct URL.
- Subsequent GET receives the flash message.
- Message does not reappear after being consumed.
- Data is not leaked into the URL when using flash attributes.
- Refreshing the target page does not repeat the POST action.

### Integration Testing

Verify request flows through security filters, Controllers, and the session store. In multi-node environments, verify that sessions are shared or routed properly according to deployment configuration.

## 16. State and Lifecycle Review Checklist

- [ ] Every data type has a clearly defined scope and lifecycle.
- [ ] Cookies contain only small, non-sensitive data or properly designed tokens.
- [ ] Session cookies are configured with `Secure`, `HttpOnly`, and `SameSite` as required.
- [ ] Session IDs are never placed in URLs.
- [ ] Sessions do not hold connections, request/response objects, or unnecessary large objects.
- [ ] Durable business state is stored in an appropriate data store.
- [ ] Flash attributes are used only for short transitional data after redirects.
- [ ] Query parameters contain no secrets and can be bookmarked when needed.
- [ ] Multi-step drafts enforce authorization checks, timeouts, and cleanup mechanisms.
- [ ] Logout and session fixation protection are configured.
- [ ] CSRF is protected via appropriate mechanisms; `SameSite` is only an additional layer.
- [ ] Lifecycle, scope, and access control tests are in place.

## Conclusion

Cookies store small pieces of data in the browser and are automatically sent according to scope; sessions maintain server-side state via an identifier; flash attributes pass short-lived data to the next request, commonly after a PRG redirect. Choose a mechanism based on storage location, sensitivity, lifespan, and sharing needs. Cookies require appropriate security attributes, sessions require timeouts and lifecycle management, and flash data should carry only brief transitional information. When these scopes are clearly separated, the Controller can coordinate requests and redirects without turning cookies or sessions into an arbitrary dumping ground for all business state.
