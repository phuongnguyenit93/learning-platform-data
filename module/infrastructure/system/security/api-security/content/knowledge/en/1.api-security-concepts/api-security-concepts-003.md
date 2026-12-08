# How does API security differ from UI security?

Imagine an order management application with a **Cancel order** button. The UI shows this button only to the order creator and hides it from other users. That makes the screen intuitive, yet it does not protect the order: a user can still open Developer Tools, edit JavaScript, or send `DELETE /api/orders/123` directly using an HTTP tool.

If the API only verifies that the sender is logged in without checking whether they are authorized to cancel order `123` specifically, data can still be accessed or modified without authorization. That is the core distinction: **UI security controls presentation and behavior inside the browser; API security protects operations and data at the server-side boundary, even when requests are crafted outside the official interface.**

Both security layers are necessary in a product. Good UI security reduces accidental actions and mitigates certain browser-side attacks. A secure API guarantees that every client—web, mobile, partner integration, script, or CLI tool—is held to the same security policy.

## 1. Distinguishing protection scope

### UI security

UI security focuses on the environment where users interact with the application, typically the browser. It protects displayed content, how JavaScript manipulates the page, user sessions, and interactions between the web page and the browser.

Common issues include:

- **Cross-Site Scripting (XSS):** untrusted data enters the page as executable code, allowing an attacker to run JavaScript within the website's context.
- **Clickjacking:** users are tricked into clicking hidden or embedded elements overlaid by another page.
- **Client-side secret exposure:** tokens, secret keys, or sensitive data bundled into JavaScript, source maps, frontend environment variables, or browser storage.
- **Insecure session storage:** credentials stored where malicious scripts can read them, or cookies missing proper protective attributes.
- **Unsafe DOM manipulation:** the application injects unsanitized HTML or handles URLs improperly.

Measures such as output encoding, sanitization, Content Security Policy (CSP), secure cookie attributes, and framing controls mitigate risks in the browser environment.

### API security

API security focuses on the endpoints, data, and business flows exposed by the server. Because an API may be invoked by many kinds of clients, the server must independently verify every request against defined policies.

Common issues include:

- **Weak or broken authentication:** tokens are inadequately validated, expired sessions remain accepted, or credentials are handled insecurely.
- **Missing object-level authorization:** an authenticated user can read or modify resources belonging to someone else (Broken Object Level Authorization — BOLA, often referred to as IDOR in some contexts).
- **Missing function-level authorization:** regular users can invoke administrative endpoints even though the UI hides those functions (Broken Function Level Authorization — BFLA).
- **Missing property-level authorization:** the API returns sensitive fields or allows clients to update fields they are not permitted to modify.
- **Insufficient validation:** input data triggers injection, violates business rules, or causes unintended processing.
- **SSRF:** the API is tricked into sending requests to internal servers or prohibited addresses.
- **Resource abuse:** requests consume CPU, memory, bandwidth, connections, or service costs beyond reasonable limits.
- **Business flow abuse:** automating or repeating legitimate actions in harmful ways, such as brute-forcing promo codes or bulk booking.

API security therefore goes beyond enabling HTTPS or requiring login. It must enforce controls on every endpoint, data object, property, and business flow.

## 2. Which boundaries does a request cross?

In a typical web application, the user interacts with the UI; the UI sends requests to the API; the API authenticates identity, verifies permissions, validates input, and only then executes business logic and accesses data.

```mermaid
flowchart LR
    U[User] --> UI[Browser / UI]
    UI -->|HTTPS request| API[API endpoint]
    API --> AUTH[Authentication]
    AUTH --> PERM[Function, object, property authorization]
    PERM --> VAL[Validation and business rules]
    VAL --> DATA[(Database / service)]
    DATA --> API
    API -->|Filtered response| UI
```

Each step has a distinct responsibility:

1. **UI** governs presentation, guides the user, and exposes actions appropriate to the current state. The UI can hide buttons or disable forms to prevent invalid interactions.
2. **API** receives requests across an untrusted boundary. The server verifies credentials, identifies the principal (user or service account), and enforces permissions for the specific action and resource.
3. **Validation and business logic** verify types, formats, sizes, value ranges, and business conditions. A syntactically valid request may still be invalid under business rules.
4. **Data layer** executes queries scoped to the resolved tenant or owner while returning only fields allowed to be exposed.

The critical boundary sits at the API: any data arriving from the browser can be tampered with by the user. UI state, hidden fields, disabled buttons, or JavaScript variables must never be treated as proof of authorization.

## 3. Differences across key dimensions

| Dimension | UI security | API security |
|---|---|---|
| Protected target | Pages, DOM, scripts, sessions, and browser interactions | Server-side endpoints, data, operations, and business flows |
| Trust boundary | Page content, script origins, and data rendered into the browser | Every request, header, query, path, and body from clients is untrusted until verified |
| Authentication | Displays login state, navigation, and session UX | Verifies credentials, signatures, issuer, audience, expiration, and session state server-side |
| Authorization | Shows/hides controls, restricts actions within the UX | Enforces function, object, property, and tenant permissions on every relevant request |
| Validation | Early checks to guide users toward valid input | Mandatory server-side validation before processing or persisting data |
| Data | Prevents XSS and leaks in the DOM, memory, or storage | Minimizes returned data, protects sensitive fields, controls updates and queries |
| Abuse | Reduces accidental mistakes and basic UI automation | Limits call rates, sizes, concurrency, cost, and business-flow velocity |
| Testing | Browser, DOM, cookie, CSP, navigation, and interaction tests | Direct endpoint calls across different identities, roles, object IDs, and payloads |

Note that some defenses span both layers. For example, session cookies are transmitted by the browser yet still validated by the server; CSRF involves both automatic browser cookie transmission and server-side request verification; XSS occurs in the UI yet can cause API calls using the victim's session.

## 4. Example: hiding a button does not replace API authorization

Suppose a system exposes an order retrieval endpoint:

```http
GET /api/orders/order-1001
Authorization: Bearer <access-token>
```

The UI may display links only to the current user's orders. However, a user can replace `order-1001` with `order-1002` and resend the request. If the endpoint only verifies the token and queries by ID, the user can read someone else's order.

### Insecure implementation

```pseudo
principal = authenticate(request.authorization)
if principal is invalid:
    return 401

order = database.orders.findById(request.path.orderId)
return order
```

This handler confirms the caller is logged in, yet fails to check whether they are authorized to read that `order` object. This is an object-level authorization flaw.

### Safer implementation

```pseudo
principal = authenticateAndValidate(request.authorization)
if principal is invalid:
    return 401

order = database.orders.findById(request.path.orderId)
if order does not exist:
    return 404

if not authorization.can(principal, "order:read", order):
    return 404  // or 403 depending on resource-existence disclosure policy

response = serializeOrder(order, allowedFieldsFor(principal, order))
return 200 with response
```

In multi-tenant systems, the tenant constraint must be enforced directly in the query or via an equivalent policy. Never accept `tenantId` or `ownerId` from a client-sent body as ground truth. The server must derive identity and access scope from the verified principal and check them against the resource.

Returning `404` versus `403` depends on policy: `403` reveals that the resource exists while the caller lacks permission; `404` may be chosen to avoid revealing resource existence. Either way, the authorization check must still be enforced.

## 5. Three API authorization layers to enforce

### Function-level authorization

Function-level authorization answers: **is the caller permitted to perform this type of operation?**

For example, only administrators should be allowed to call:

```http
POST /api/admin/users/user-42/disable
```

Hiding **User Administration** from a standard user's menu only improves the UI. The endpoint must still enforce the corresponding permission or role on the server. Authorization should be checked at the business execution point so it applies across all paths invoking that function.

### Object-level authorization

Object-level authorization answers: **is the caller permitted to perform the operation on this specific resource?**

An employee may be allowed to view orders in general, yet only orders belonging to their assigned store or tenant. Checking the `employee` role alone is therefore insufficient; the API must verify the relationship between the principal and the targeted object.

Never rely on hard-to-guess IDs such as UUIDs as a substitute for authorization. Unpredictable IDs may reduce enumeration, but they do not prove the caller has permission.

### Property-level authorization

Property-level authorization answers: **which fields of the resource is the caller allowed to read or modify?**

For example, a user profile response might include `id`, `displayName`, `email`, `role`, `isLocked`, and `internalNotes`. A user might be permitted to read `displayName` and `email` while prohibited from reading `internalNotes`; nor should they be allowed to submit `role: "admin"` in a profile update request.

APIs should use schemas/DTOs that explicitly allowlist readable and writable fields, map permitted fields into internal models, and build responses from an allowlist of output fields. Avoid binding the entire request body directly to an entity or returning raw database entities. This mitigates mass assignment and excessive data exposure risks.

## 6. UI validation and API validation serve different roles

Client-side UI validation helps users catch mistakes early: malformed email addresses, empty required fields, or quantities exceeding displayed limits. It improves UX and cuts unnecessary requests.

However, users can bypass UI validation entirely by crafting raw requests. Consequently, the API must independently check:

- Data types, formats, lengths, and payload sizes.
- Value ranges; for instance, quantities must be positive and within allowed quotas.
- Permitted request fields; fields disallowed for update must be ignored or rejected per the API contract.
- Cross-field relationships and business preconditions; for instance, a delivered order cannot be canceled and state transitions cannot proceed until criteria are met.
- Data before passing it into queries, system commands, templates, or URLs. Use parameterized queries and safe library APIs instead of string concatenation.

Validation does not replace authorization. A request with completely valid JSON can still attempt to read someone else's data or invoke a function the caller is not authorized to use.

## 7. Overlapping concerns between UI and API

### XSS and login sessions

XSS typically stems from how the UI inserts data into the DOM or executes scripts. If malicious script executes inside the application's origin, it can read page-accessible data, send requests on the user's behalf, or steal tokens readable from JavaScript.

The UI must apply context-aware output encoding, sanitize HTML when rich text rendering is truly needed, avoid dangerous sinks, and enforce an appropriate CSP. For session cookies, evaluate `HttpOnly`, `Secure`, and `SameSite` according to your architecture. `HttpOnly` prevents JavaScript from reading cookies, yet it does not stop XSS scripts from issuing requests using cookies automatically attached by the browser. The API still requires per-operation authorization.

### CSRF and CORS

CSRF can occur when a browser automatically sends authentication cookies to a target site while the user is logged in. With cookie-based authentication, applications need appropriate CSRF mitigations such as anti-CSRF tokens, `Origin`/`Referer` checks where suitable, and `SameSite` attributes aligned with user flows.

CORS is a browser mechanism controlling whether JavaScript from another origin may read a response. CORS does not authenticate callers, grant data access, or block non-browser clients from calling the API directly. Therefore, never treat a CORS origin allowlist as an authorization mechanism.

### HTTPS and credential management

HTTPS protects data in transit and authenticates the server via TLS; it does not prove the caller has permission for an endpoint or data object. The API still needs application-layer authentication and authorization.

Never embed shared server-to-server secrets inside JavaScript downloaded to browsers. Any secret shipped to the client can be extracted. With OAuth/OIDC or access tokens, the API must fully verify the signature or equivalent verification mechanism, issuer, audience, expiration, and required scopes/claims—never simply decode the token and trust its contents.

## 8. API controls that the UI cannot replace

Beyond authentication and authorization, APIs require controls tied to how endpoints operate:

### Preventing SSRF

If an API accepts URLs to fetch images, pull data, or invoke webhooks, users might supply URLs pointing to `localhost`, internal networks, cloud metadata services, or unintended destinations. The UI can validate URL syntax to guide users, but security enforcement must reside on the server.

The API should restrict schemes and hosts via an allowlist wherever possible; block loopback, private, link-local, and prohibited internal ranges; verify DNS resolution results and resolved destination IPs; handle redirects safely; enforce timeouts, response size caps, and network-layer egress policies. Validating the initial URL string alone is insufficient because DNS, redirects, and address normalization can alter the final connection target.

### Preventing resource and business-flow abuse

Even a legitimate endpoint can be abused. For instance, a search API allowing `pageSize=100000`, a report export endpoint generating heavy queries, or an OTP delivery flow invoked repeatedly to drive up costs.

Common safeguards include:

- Capping request and response sizes, batch element counts, query depth, and page size.
- Setting timeouts, concurrency limits, and budgets for resource-intensive jobs.
- Rate limiting or enforcing quotas across appropriate dimensions such as user, API key, tenant, IP, and operation type; avoid relying solely on IP since multiple users can share NAT.
- Designing idempotency for operations that may be retried on network failure; preventing duplicate processing for payments, orders, or transaction creation.
- Detecting anomalous behavior in sensitive flows such as registration, login, password recovery, checkout, or point redemption.

Rate limiting is a protective layer, not a substitute for authorization and business rules. A user authorized to call an endpoint still must not be permitted to execute an action at unlimited frequency or scale.

### Protecting data and external integrations

APIs must return only the minimum data needed for the task, avoiding internal information in responses or error messages. Logs must suffice for investigation while masking or stripping access tokens, passwords, API keys, personal data, and sensitive payloads.

When an API calls external services, responses from those services must likewise be treated as untrusted data. Validate schemas, bound sizes and timeouts, handle errors cleanly, and never forward external content blindly into queries, HTML, or system commands.

## 9. How to test to prove the API is truly protected

Testing solely through the UI often misses authorization flaws because the UI already hides unauthorized actions. Call the API directly, bypassing the UI completely, and test across multiple identities and states.

A baseline test matrix for order read/update endpoints:

| Scenario | Expected behavior to verify |
|---|---|
| No credentials | Rejected; no data disclosed |
| Invalid, expired, or wrong-audience token | Authentication rejected |
| User A accesses User A's order | Only permitted actions succeed |
| User A swaps ID to User B's order | Cannot read or modify User B's order |
| User in Tenant A accesses Tenant B | Blocked across all related endpoints |
| Regular user calls an admin endpoint | Denied at the API layer |
| Extra `role`, `ownerId`, or `isAdmin` fields sent | Cannot escalate privileges or change ownership |
| Oversized payload or rapid call bursts | Throttled or rejected per resource policy |
| Internal URL supplied to data-fetch feature | Server prevented from reaching prohibited targets |

When reviewing an endpoint, answer in sequence:

1. What action does the endpoint perform and what data types does it affect?
2. Who is permitted to call this function? Where does the API verify identity and function-level permissions?
3. Which objects may the caller access? Are permissions checked per object and per tenant?
4. Which properties may the caller read or update? Are sensitive fields stripped from responses?
5. How are inputs, outputs, sizes, processing times, and outbound network calls bounded?
6. Are logs and alerts adequate to detect unauthorized access, resource enumeration, business-flow abuse, or abnormal errors?

Combine negative testing, automated authorization tests built around a role/object/property matrix, dynamic security testing, and production monitoring. Every new endpoint or API contract change should be re-reviewed, because a minor change in a response or query can open a new data-access path.

## 10. When does an issue belong to the UI, the API, or both?

Use the following questions to determine where fixes are needed:

- If the issue is that users see an inappropriate button, field, or datum, inspect both the UI and the data returned by the API.
- If the issue is that users can craft requests to read, edit, or delete unauthorized resources, fix authorization and data handling in the API.
- If the issue is malicious script executing in the browser, fix XSS in the UI while also evaluating the impact on sessions and APIs the script could invoke.
- If the browser automatically sends cookies on unintended requests, review CSRF in both client configuration and server-side request verification.
- If requests pass authorization checks yet consume excessive resources or abuse workflows, enforce limits and business controls in the API.

A practical rule of thumb: **the UI can help users see and select only what they ought to do; the API must guarantee they can only execute what they are permitted to do.** If an unauthorized action still succeeds when calling the endpoint via `curl`, Postman, or a custom client, server-side security is incomplete.

## References

- OWASP API Security Top 10 (2023): risk categories including BOLA, broken authentication, broken object property level authorization, unrestricted resource consumption, broken function level authorization, and SSRF.
- OWASP Cheat Sheet Series: guides on Authorization, Input Validation, Cross-Site Request Forgery Prevention, Cross-Site Scripting Prevention, and Server Side Request Forgery Prevention.
- MDN Web Security: foundational guidance on browser security, same-origin policy, CORS, CSP, cookies, and related web mechanisms.
