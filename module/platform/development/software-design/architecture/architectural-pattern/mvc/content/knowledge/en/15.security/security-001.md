# Trust Boundaries from Input to Rendered Data

In the Model–View–Controller (MVC) architecture, data passes through many components before becoming content visible to the user. A value may originate from a URL, form, cookie, header, or an external system; pass through the Controller, application service, Model, and database; and then be queried, transformed into a ViewModel, and rendered as HTML or JSON. At each stage, the application must determine where the data came from, who is allowed to use it, and how to represent it safely.

A **trust boundary** is the point where data or an action crosses from a zone of one trust level to another. In a web application, the browser and all data sent by the client lie outside the server's control. The fact that a field is hidden in the UI, has the right data type, or was previously sent down by the server does not make the value sent back trustworthy.

A secure MVC design keeps checks at the right layers: the Controller validates request structure, the security layer handles authentication and authorization, the Model protects business invariants, the persistence layer uses parameterized queries, and the View encodes data according to the output context. No single step replaces the others.

## 1. Identifying Trust Boundaries

Common input sources include:

- Client-controlled path parameters and query parameters; fragments exist only on the browser side, are not sent in the HTTP request, but can affect UI logic.
- Form fields, JSON bodies, multipart file uploads, and rich text content.
- HTTP headers, cookies, user agent, origin, and referer.
- Hidden values, data in localStorage, sessionStorage, or JavaScript state.
- Webhooks, message queues, CSV/Excel imports, and integrated systems.
- Data read from the database if it was previously created from untrusted input.

Even data retrieved from the database is not automatically safe. A customer name may contain a malicious HTML string stored from an earlier request. When displayed again, this is still untrusted data and needs to be handled according to the output context.

```mermaid
flowchart TD
    U[Browser / external system] -->|Untrusted data| F[Security filters]
    F -->|Verified identity| C[Controller + Request DTO]
    C -->|Structural validation| A[Application service]
    A -->|Resource-level authorization| D[Domain Model / Policy]
    D -->|Business invariants| R[Repository / Database]
    R --> Q[Query result]
    Q --> P[Presenter / ViewModel]
    P -->|Context-aware encoding| V[HTML / JSON / View]
    V --> B[Browser]
```

The diagram illustrates common control layers. The exact order may vary by framework: security filters typically run before the Controller; validation may be triggered by the framework; transactions wrap the application service. What matters is not letting data cross a boundary without appropriate checks.

### Untrusted Data Does Not Mean Bad Data

An email address, display name, or note entered by a user can be completely valid. Calling data "untrusted" simply means the application cannot assume it is safe or authorized for use. It must be verified for its intended purpose before use.

| Data | What needs verification |
|---|---|
| orderId from URL | Whether the format is valid, the order exists, and the user has access permission |
| quantity from form | Whether it is an integer within the allowed range, and stock and ordering rules are satisfied |
| role from request | Whether the client is allowed to change this role; normally must not be accepted from the client |
| returnUrl | Whether it is an allowed internal navigation destination |
| comment stored in database | Whether it is encoded when rendered in HTML |
| Uploaded filename | Whether it complies with allowed file type, size, and content policies |

## 2. Distinguishing Authentication, Authorization, and Validation

These three activities address three different questions:

- **Authentication:** Who is the request coming from? For example, does the session or token identify the user?
- **Authorization:** Is that user allowed to perform the action on the specific resource?
- **Validation:** Does the data have the right structure, type, format, and acceptable bounds?

A request can pass one step yet fail another. A logged-in user can still submit a nonexistent UUID; a form with properly formatted data can still attempt to modify someone else's order; someone authorized to view an order still cannot confirm a canceled order.

| Question | Example | Common mechanism |
|---|---|---|
| Who is sending? | Logged-in user | Session, auth cookie, token |
| Authorized for resource? | User is order owner or authorized staff | Policy, permission check, method security |
| Data well-formed? | Note at most 300 characters | Bean Validation, parser, allowlist |
| Action valid per business rules? | Only DRAFT orders can be confirmed | Domain Model / application service |

Do not collapse all three into a single check in the UI. The client can be modified or bypassed completely; security and business decisions must be verified on the server.

## 3. Receiving Input with a Request DTO/Form

The Controller is the boundary receiving HTTP requests. Data should be bound into a DTO or form containing only the fields the client is permitted to send for that action. Do not bind the request directly to an entity that has many internal fields.

For example, the user may only enter a note when confirming an order:

```java
public record ConfirmOrderForm(
    @NotBlank
    @Size(max = 300)
    String note
) {}
```

The Controller validates the input structure and then passes permitted data to the application service:

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderController {
    private final OrderApplicationService orderService;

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

        orderService.confirm(new ConfirmOrderCommand(
            id, principal.userId(), form.note()
        ));

        redirectAttributes.addFlashAttribute(
            "message", "Order has been confirmed"
        );
        return "redirect:/orders/" + id;
    }
}
```

In Spring MVC, `BindingResult` is placed immediately after the validated parameter so the Controller can read binding and validation errors. `principal.userId()` obtains the identity authenticated by the security layer rather than accepting a `userId` supplied by the client.

### Why Not Bind Entities Directly?

Suppose `Order` has the following fields:

```java
public class Order {
    private UUID id;
    private UUID ownerId;
    private OrderStatus status;
    private BigDecimal total;
    private boolean approved;
    private String internalNote;
}
```

If the Controller binds directly to the entity, the client can add `ownerId`, `status`, `total`, or `approved` fields to the request even though the UI does not display them. This is a mass assignment / over-posting vulnerability. A narrow DTO limits what the request can propose; the Model still decides the final state according to business rules.

### Validation Needs Practical Bounds

You should define:

- Required fields, maximum lengths, and data types.
- Value ranges for quantities, prices, dates, and allowed input statuses.
- Identifier, email, or phone number formats per business requirements.
- Number of elements in collections and payload size.
- Which fields are permitted to appear in each command.

Client-side validation provides quick feedback, but the server must re-validate. Avoid relying solely on massive regexes or trying to "sanitize" every string; clearly specify allowed formats and the intended use of each field.

## 4. Normalizing Data Before Checking and Using It

Some data can have multiple representations for the same value. For instance, leading/trailing spaces in emails, Unicode normalization, file paths, or URLs can produce inconsistent comparisons.

A workflow to consider:

1. Decode the request according to the protocol's proper encoding and parser.
2. Normalize according to deterministic rules for that data field.
3. Validate format and value range.
4. Check permissions and business rules.
5. Store data in the agreed canonical form.
6. Encode on output for the exact target context.

Do not decode or encode arbitrarily multiple times. Double decoding can turn an apparently harmless string into control characters or delimiters in a subsequent step. Let the framework handle protocol parsing and normalize only values with clear rules.

### Allowlist vs. Denylist

An **allowlist** describes the permitted values or formats; a **denylist** attempts to enumerate forbidden values. For data with a finite domain such as sort fields, statuses, or report types, an allowlist is usually easier to control.

For example:

```java
public enum OrderSort {
    CREATED_DESC,
    CREATED_ASC,
    TOTAL_DESC
}
```

The Controller converts the query parameter to a known enum instead of concatenating a client-supplied column name directly into SQL. For dynamic field names, sort directions, or template types, map from an allowed choice to a fixed expression in code.

## 5. Authorizing at the Right Resource

Authenticating a user does not mean they can access every ID. If an endpoint accepts `/orders/{id}`, the server must verify permissions on that exact order. Do not rely on UUIDs being hard to guess or on action links only appearing for the order owner.

Application service example:

```java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    @Transactional
    public void confirm(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(command.note());
        orders.save(order);
    }
}
```

`OrderAccessPolicy` checks the relationship between the user and the resource, such as whether the user is the order owner or has appropriate staff permissions. Then `Order.confirm()` enforces domain invariants like the current status and confirmation preconditions.

Method security such as `@PreAuthorize` can be used for method-level or role-based permissions. However, checking a general role like `ROLE_USER` does not replace per-resource authorization checks. For list queries, restrict data directly in the query by the permitted user or organization scope.

### IDOR and BOLA

Insecure Direct Object Reference (IDOR), also referred to in API contexts as Broken Object Level Authorization (BOLA), occurs when a client can swap an ID to read or modify someone else's resource. Prevention requires server-side authorization checks on every read and write operation, not just on the detail page.

For example, having the list page show only the current user's orders is not enough. The `GET /orders/{id}`, `POST /orders/{id}/confirm`, `PATCH /orders/{id}`, and attachment download endpoints must all enforce their respective permissions.

## 6. Keeping Business Rules in the Model

The Controller should not decide valid states based on data sent from the browser. Rules must be protected inside the Model or domain policies so all access channels comply.

```java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;

    public void confirm(String note) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException();
        }
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        status = OrderStatus.CONFIRMED;
    }
}
```

Hiding the confirm button in the View is only a UX aid. Users can call the endpoint directly, edit the HTML, or send requests with another tool. The Model must still reject invalid state transitions.

For operations spanning multiple records, use appropriate transactions and concurrency controls. If data can change between read and write, consider optimistic locking or appropriate locks to avoid race conditions.

## 7. Preventing SQL Injection and Query-Layer Injection

SQL injection occurs when untrusted data is concatenated directly into an SQL statement as part of its syntax. Never concatenate strings to build query conditions:

```java
// Unsafe: client data becomes part of the SQL statement.
String sql = "SELECT * FROM orders WHERE order_number = '" + orderNumber + "'";
```

Use prepared statements or parameterized query APIs:

```java
String sql = "SELECT * FROM orders WHERE order_number = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, orderNumber);
ResultSet result = statement.executeQuery();
```

With Spring Data JPA:

```java
@Query("select o from Order o where o.orderNumber = :number")
Optional<Order> findByOrderNumber(@Param("number") String number);
```

Parameterization protects data values from being interpreted as SQL syntax. It does not automatically protect syntactic parts that cannot be bound, such as column names, table names, or sort directions. For those parts, use an enum or allowlist and map to fixed expressions.

Similarly, avoid concatenating untrusted strings into JPQL, HQL, Mongo queries, LDAP filters, or shell commands. Each system has its own parameterized APIs and escaping rules; do not use a single generic sanitize function for every kind of injection.

## 8. Preventing CSRF on State-Changing Requests

For applications using cookies/sessions for authentication, the browser automatically sends cookies according to its rules. An attacker can trick a logged-in user into opening another page and cause the browser to send a request to the application. Without Cross-Site Request Forgery (CSRF) protection, the request may be processed under the user's valid session.

Core principles:

- Do not use GET for state-changing actions.
- Enable CSRF protection for cookie/session authentication flows.
- Include the CSRF token in forms or headers using the mechanism supported by the framework.
- Verify the token on the server for state-changing requests.
- Do not disable CSRF protection simply because an endpoint is AJAX or because a form is built with JavaScript.
- Configure `Secure`, `HttpOnly`, and `SameSite` cookie attributes appropriately; these attributes complement rather than replace full CSRF defense.

In Spring Security, CSRF protection is typically enabled by default for session-based web configurations. When building stateless APIs or using bearer tokens not automatically sent by the browser, evaluate the specific authentication model and CSRF risk before configuring. Never disable protection out of habit without understanding how credentials are sent by the browser.

## 9. Output Encoding and Preventing Cross-Site Scripting (XSS)

XSS occurs when untrusted data is interpreted by the browser as executable code rather than content. Dangerous data can come directly from a request or be stored in the database and displayed later (stored XSS).

**Input validation does not replace output encoding.** A string can be valid as a display name and still contain special characters that must be encoded when placed into HTML. Output encoding must match the context:

- HTML text node.
- HTML attribute.
- JavaScript string or JSON.
- URL component.
- CSS value.

There is no single escape function that is safe for all contexts.

### Using Template Escaping Mechanisms

With Thymeleaf, `th:text` escapes content for the HTML context:

```html
<p th:text="${order.customerName}">Customer name</p>
```

If the customer name is `<script>alert(1)</script>`, it is displayed as plain text rather than executed as a script.

Avoid using `th:utext` with data supplied by users or external systems:

```html
<!-- Unsafe if comment has not been cleaned by an appropriate HTML sanitizer pipeline. -->
<div th:utext="${order.customerComment}"></div>
```

`th:utext` inserts unescaped content. Only use it when you genuinely need to render HTML controlled by a trusted HTML sanitizer with an explicit tag and attribute allowlist. Never write custom regexes to filter HTML.

### Do Not Concatenate Data into Raw JavaScript or HTML

Avoid building scripts by string concatenation from user data. If you need to pass data from the server to JavaScript, use the framework's safe JSON serialization or load data via a JSON endpoint and parse with `response.json()`. When placing data into HTML attributes, use escaping template bindings and avoid inline event handlers containing data.

Content Security Policy (CSP) can reduce the impact of some XSS by restricting script sources and blocking unauthorized inline scripts. CSP is a defense-in-depth layer; it does not replace context-aware escaping and eliminating dangerous sinks.

## 10. Limiting Data Passed to the View

A ViewModel should contain only the fields the current user is permitted to see. Do not send the entire entity and rely on CSS or template conditionals to hide data.

For example, an order entity may contain `internalNote`, `paymentReference`, and customer details. The customer page may only receive:

```java
public record CustomerOrderView(
    String orderNumber,
    String statusLabel,
    String totalText
) {}
```

An admin page can have a separate ViewModel containing internal notes if the viewer is authorized. Permissions must be verified before querying or constructing presentation data. Hiding an HTML element does not protect data if that field remains in the response or JavaScript state.

Beyond access permissions, apply the principle of least data:

- Do not put passwords, tokens, secrets, or authentication data into the ViewModel.
- Do not return internal fields simply because the entity already has them.
- Do not expose stack traces, SQL, or infrastructure details in error messages.
- Limit record counts, content lengths, and response sizes.
- For large lists, use paginated queries instead of loading all data.

## 11. Handling URLs, Redirects, and External Resources

A user-supplied URL is not always safe to redirect to or for the server to fetch on its own.

### Open Redirect

If a login endpoint accepts `returnUrl=https://example-attacker.invalid` and redirects directly to that value, the user can be sent to a spoofed page after logging in. Allow only internal paths or use a route allowlist. Do not rely on naive string checks such as "the URL contains my domain name" because they are easily bypassed using different hostnames or encodings.

### Server-Side Request Forgery (SSRF)

If the application accepts a URL and fetches content from it, a user can make the server access internal addresses, metadata services, or non-public systems. If a feature must fetch URLs:

- Allow only necessary schemes and hosts.
- Block loopback, private, link-local, and internal addresses per network policy.
- Re-check resolved IP addresses after DNS resolution and handle redirects safely.
- Set timeouts, response size limits, and content type restrictions.
- Use egress network policies to restrict reachable destinations.

Never use a client-supplied URL as a file path or network destination without clear rules.

## 12. Treating File Uploads as Untrusted Data

Filenames, extensions, MIME types, and file contents can all be spoofed. Do not check only the extension sent by the client.

An upload pipeline should consider:

1. Requiring the user to have permission to upload to the target resource.
2. Limiting file size, file count, and processing time.
3. Validating content type by combining extension allowlists, MIME types, and file signatures when appropriate.
4. Generating random server-side storage names; never use the original filename directly as a path.
5. Storing files outside the web root or in a non-executable location.
6. Scanning for malware or quarantining if required by system policy.
7. Checking file permissions on download and setting appropriate `Content-Disposition` / `Content-Type` headers.

Do not serve files by concatenating a client-sent path onto the filesystem. Prevent path traversal by mapping a file ID to a server-side storage location and verifying permissions before returning content.

## 13. Errors, Messages, and Logging

User-facing responses must be helpful without leaking internal details. For example, when an order cannot be confirmed, display "The order cannot currently be confirmed. Please refresh to view its latest status." Server-side logs can record the exception type, correlation ID, and necessary diagnostic information per policy.

Do not log:

- Passwords, access tokens, refresh tokens, session IDs, or CSRF tokens.
- Full cookies or authorization headers.
- Payment data or unnecessary personal information.
- Confidential content from request bodies without justification and appropriate safeguards.

Logs are also a sink that needs protection. User-supplied strings can contain newlines or control characters to forge log structure. Use structured logging, encode/escape fields appropriately, and limit lengths.

An API exception handler can map business errors to stable responses:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(InvalidOrderStateException.class)
    public ResponseEntity<ApiError> invalidOrderState() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "INVALID_ORDER_STATE",
                "This action cannot currently be performed on the order"
            ));
    }
}
```

Do not mechanically return `exception.getMessage()` if the message might contain SQL, internal paths, or client-controlled data. Map errors to pre-designed error codes and public messages.

## 14. A Secure MVC Flow from Input to View

Consider updating a shipping address:

1. The browser sends `POST /orders/{id}/shipping-address` along with the form DTO and CSRF token.
2. Security filters validate the session and check CSRF.
3. The Controller binds the request into `UpdateShippingAddressForm`; Bean Validation checks required fields, lengths, and formats.
4. The Controller obtains the user ID from the authenticated principal rather than accepting an actor ID from the body.
5. The application service loads the order, checks access permission on that specific order, and verifies whether its state allows changing the address.
6. The Model checks invariants and updates the address if valid.
7. The repository persists changes within a transaction.
8. The query service fetches permitted display data and the presenter builds the ViewModel.
9. The Controller returns a redirect or JSON response according to the contract.
10. The View escapes data for the HTML context; subsequent actions are still verified on the server.

This flow shows that security does not reside in a single security layer. Each component has its own responsibility and must preserve trust boundaries when passing data.

## 15. Testing Trust Boundaries

Tests must verify that invalid data is rejected at the right time and cannot slip through by bypassing the UI.

| Test category | Scenario | Expected outcome |
|---|---|---|
| Request validation | Send an overly long or malformed string | Returns validation error; business logic is not invoked |
| Mass assignment | Add `ownerId`, `status`, or `approved` to body | Fields outside DTO are ignored or request rejected; permissions/state unchanged |
| Authentication | Send request without valid session/token | Security layer rejects |
| Authorization | User A accesses User B's ID | Cannot read or modify resource |
| Domain invariant | Confirm a canceled order | Model rejects state transition |
| SQL injection | Send payload with quotes and SQL syntax in parameter | Value treated as data; query structure unchanged |
| CSRF | Send state-changing request missing valid token | Request rejected |
| XSS | Name or comment contains markup/script | Content rendered as text, not executed |
| Data exposure | User without permission views internal notes | Sensitive fields absent from response |
| File upload | Upload wrong type, oversized file, or filename with path traversal | Rejected or quarantined per policy |
| Redirect | Send external return URL | Redirects only to allowed internal destination |
| Logging | Request contains token or control characters | Secrets omitted; logs remain safely structured |

With Spring MVC, you can use `MockMvc` to test request binding, status codes, response bodies, and CSRF. Use Spring Security Test to simulate users and authorities. Template tests should verify escaped output. Integration tests should verify database state remains unchanged when validation, authorization, or domain rules fail.

## 16. MVC Security Checklist

- Are all input sources from clients and external systems treated as untrusted?
- Does the Request DTO/Form contain only fields the client is allowed to propose?
- Does validation check types, lengths, value ranges, and payload sizes?
- Is identity obtained from the security context rather than a client-supplied field?
- Are permissions checked per resource and per action?
- Does the Model enforce invariants even if a request bypasses the View or comes from another Controller?
- Do queries use parameterization; do dynamic column names and sort directions use allowlists?
- Does CSRF protection match how the browser sends credentials?
- Is output data encoded according to the exact output context?
- Does the ViewModel contain only necessary and authorized fields?
- Are redirects, server-fetched URLs, and file uploads restricted by policy?
- Do error responses and logs avoid exposing secrets or internal details?
- Are there tests for mass assignment, IDOR/BOLA, SQL injection, CSRF, XSS, and data exposure?

## Conclusion

Trust boundaries in MVC span from the moment a request enters until data is rendered or returned to the client. The Controller constrains and validates input shape; the security layer authenticates; the application service and policy authorize per resource; the Model protects business rules; the repository parameterizes queries; the presenter builds minimal data; and the View encodes by context. When every layer upholds its responsibility, data cannot silently elevate its trust level merely by passing through an internal component, and the application protects both read and write flows consistently.
