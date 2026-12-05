# Information Leakage Through Links

A customer management API might return links to profiles, transaction history, or refund operations. If a URI contains an email address, phone number, sensitive identifier, access token, or private search parameter, those values can end up in access logs, browser history, analytics systems, caches, and HTTP `Referer` headers. Even when the API uses HTTPS, data in the URL can still be stored by endpoints and intermediaries.

In Spring HATEOAS, a link is part of the representation and is also data exposed to the client. Leakage can happen in `href`, query templates, relation names, titles, embedded resources, or an improperly generated host. Treat the entire hypermedia response as a data-publishing surface: include only information the current client is allowed to know, never place secrets in URLs, and always enforce authorization at the target endpoint.

## What can be leaked through links?

A link has several components, and each can expose a different kind of information:

| Component | Example | Risk |
| --- | --- | --- |
| Path | `/api/users/mai.nguyen@example.com` | Exposes personal information or internal identifiers. |
| Query | `?phone=090...&status=REVIEW` | Exposes search criteria, personal information, or business status. |
| Token | `?access_token=...` | Exposes bearer credentials; anyone holding the URL can use the token's permissions. |
| Capability URL | `/download?signature=...` | The link itself can act as a key granting resource access. |
| Host/port | `http://orders-db-02.internal:8080/...` | Reveals internal topology, hostnames, or environments. |
| Relation/title | `acme:fraud-investigation`, title `Account locked` | Reveals workflows, status, or the existence of sensitive data. |
| Embedded resource | `_embedded.customer` containing email and address | Data can leak even if the client never follows any link. |

Leakage does not happen only when a link is opened. A URL can be logged or copied the moment the response is produced, rendered in a UI, written to logs, or forwarded through intermediate systems.

## Why URLs easily leak data

URIs are designed to identify resources and can appear in many places during HTTP processing. A request like:

```http
GET /api/customers/search?email=mai.nguyen@example.com&status=REVIEW HTTP/1.1
Host: api.example.com
```

can be recorded in:

- Access logs of the application, reverse proxy, API gateway, WAF, or CDN.
- APM, distributed tracing, request diagnostics, and error reports.
- Browser history, bookmarks, clipboards, screenshots, or support tickets.
- HTTP `Referer` headers when the browser navigates to another resource, depending on Referrer Policy.
- Cache keys and cached data in browsers, proxies, and CDNs.
- Analytics or link-click tracking systems.

HTTPS encrypts data in transit between TLS endpoints, but it does not prevent servers, TLS-terminating proxies, browsers, or logging systems from seeing the URI after decryption. URL encoding, Base64, or renaming query parameters is not a security measure either.

## Do not place credentials in URLs

Never put bearer access tokens, session IDs, API keys, passwords, or reset tokens in paths or query parameters. The following example poses a serious risk:

```http
GET /api/orders?access_token=eyJhbGciOi... HTTP/1.1
```

A bearer token is a credential: anyone holding the token can exercise the permissions it grants. RFC 6750 recommends transmitting bearer tokens in the HTTP `Authorization` header; passing tokens in URIs is discouraged because URIs are frequently logged.

Use:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/hal+json
```

In Spring HATEOAS, `href` should contain only the URI needed to locate the resource or action. Authentication credentials are sent by the client in headers per the API's security policy, not embedded into individual links.

Do not use URL fragments such as `#token=...` as a substitute for a secure credential transport mechanism. Fragments are not sent in the HTTP request target, yet they can still be stored in browser history, read by scripts on the page, or exposed via client-side tools.

## Paths and query parameters can also contain sensitive data

Tokens are not the only values to keep out of URLs. Emails, phone numbers, ID numbers, addresses, private search terms, medical record numbers, or account statuses can also be sensitive data.

Examples to avoid:

```text
/api/customers/mai.nguyen@example.com
/api/identity-checks?nationalId=079xxxxxxxxx
/api/orders?search=high-risk-customers
```

Prefer resource identifiers that do not directly carry PII, while never treating hard-to-guess IDs as an authorization mechanism. UUIDs or random IDs can still be shared, logged, or exposed in responses; endpoints must always enforce authorization.

For queries with sensitive or overly long criteria, consider a search operation using `POST` with a request body that returns a search resource or results with navigation links:

```http
POST /api/order-searches HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "customerEmail": "mai.nguyen@example.com",
  "riskStatus": "REVIEW"
}
```

The server can return `201 Created` with `Location` or a representation linking to the search resource. This is an application design choice; `POST` does not have the safe semantics of `GET` and requires clear rules for search resource creation, retention, access permissions, idempotency, and caching. Body data can also be recorded by logging middleware, so request body redaction must still be configured.

## Capability URLs are a form of credential

Some links are intentionally designed so whoever holds the URL can perform an action without logging in again, such as:

- Password reset links.
- Email confirmation or invitation links.
- Signed download links for private documents.
- Temporary file-sharing links.

These are *capability URLs*: access permission is carried by the URL itself. If used, the entire URL must be treated as a secret equivalent to a credential. An unintended recipient or a system logging the URL can exercise that capability.

Mitigate the risk by:

1. Generating random tokens with a cryptographically secure random number generator with sufficient entropy.
2. Scoping the token to the exact resource and a single specific action.
3. Setting a short expiration, supporting revocation, and making tokens single-use when appropriate.
4. Storing a hash of the token on the server rather than plaintext when the architecture permits.
5. Never forwarding capabilities to other hosts or redirecting to arbitrary user-supplied URLs.
6. Avoiding third-party content on the landing page carrying the token; setting `Referrer-Policy: no-referrer`.
7. Redacting tokens from access logs, proxy logs, tracing, analytics, and error reports.
8. Never caching responses containing capabilities; using `Cache-Control: no-store`.
9. After validating a capability, considering exchanging it for a short-lived session and redirecting to a clean URL without the token.

Object-storage signed URLs are also bearer capabilities. A signature does not make a URL harmless; restrict the object, HTTP method, expiration, and permissions. Never log signed URLs or send them to third parties.

## Links can reveal state and capabilities

In hypermedia, the presence or absence of a relation can reveal business state. For example:

```json
{
  "id": "ord-1042",
  "status": "PENDING_APPROVAL",
  "_links": {
    "self": { "href": "/api/orders/ord-1042" },
    "acme:approve": { "href": "/api/orders/ord-1042/approval" },
    "acme:fraud-review": { "href": "/api/orders/ord-1042/fraud-review" }
  }
}
```

Even if the response omits the `status` field, relations such as `approve` or `fraud-review` can still disclose internal state or workflows. `title`, `name`, CURIEs, URI templates, and other link attributes can likewise expose metadata.

Advertise only the links the current principal is allowed to know. If a relation name discloses too many internal details, consider a less sensitive capability relation or expose the capability through a strictly authorized representation. However, do not alter relation meanings just to hide data; preserve a clear contract for clients authorized to use them.

Hiding links is not authorization. A client may retain an old response or craft a request directly to the target. The target endpoint must authenticate, authorize, and check the latest state upon receiving the request.

## Controlling data in HAL and embedded resources

A HAL response can expose data in several places:

- `_links.*.href`: path, query, token, or host.
- `_links.*.title`: sensitive descriptions or internal states.
- `_links.curies`: namespaces and private relation names.
- `_embedded.*`: data from related resources.
- `page` and URI templates: filters, sorting, or query structure.

Do not assume only `href` needs inspection. Embedded resources must be serialized from DTOs/projections cleared for publication, never by serializing full JPA entities or domain objects containing sensitive fields.

For example, an order item only needs to display a recipient name the caller is allowed to view. Do not embed login emails, ID numbers, or full addresses if the client does not need them. Creating DTOs such as `OrderSummary` or `CustomerReference` lets you control exactly which fields appear in the response.

URI templates can also disclose search capabilities and filter names. That is usually helpful contract metadata, yet sensitive default values must not be placed into templates or query strings. If a template supports private filters, the endpoint must still enforce authorization and protect logs.

## Do not let links reveal internal infrastructure

An application behind a reverse proxy might receive internal requests at `http://orders-service:8080` while clients access `https://api.example.com/shop`. If the link builder uses the wrong request context, responses can expose internal hostnames, ports, or deployment paths.

Example link that should not be advertised:

```text
http://orders-service.internal:8080/api/orders/ord-1042
```

Public links should use the origin and prefix clients actually access:

```text
https://api.example.com/shop/api/orders/ord-1042
```

In Spring MVC, `WebMvcLinkBuilder` relies on the request context. When running behind a proxy, configure forwarded-header handling appropriately to generate public URIs. Trust `Forwarded` or `X-Forwarded-*` headers only when overwritten by a trusted proxy; never accept host values supplied arbitrarily by Internet clients to build links.

If links are generated in a batch job or without a current HTTP request, use a public base URI from trusted configuration rather than deriving hosts from user data.

## HTTP Referer and Referrer-Policy

When a browser navigates from one page to another resource, it may send a `Referer` header containing information about the source URL. The header's content depends on the page's `Referrer-Policy` and browser rules. Common modern defaults typically strip details on cross-origin navigations, yet can still send paths and queries under certain same-origin conditions.

If a URL might contain a capability or sensitive data, do not rely on browser defaults. You can send:

```http
Referrer-Policy: no-referrer
```

This header sets the referrer policy for the document/browser context created by the response. Place it on HTML landing pages or documents that display and follow capability links; with browser `fetch`, also inspect the referrer policy of the page and the request. Do not assume adding the header to a JSON API response alone protects every request originating from another page. `strict-origin` is another option when you only want to share the origin under appropriate conditions, though it does not protect against browser history, server logs, or the application's own analytics.

Setting `Referrer-Policy` is an additional mitigation layer. The primary defense remains keeping credentials and sensitive data out of URIs.

## Logging, tracing, and redaction

Logging systems routinely record request lines or full URLs to aid diagnostics. In hypermedia APIs, clicked links may also be collected by analytics or tracing.

Review the following layers:

- Reverse proxies, ingress, API gateways, and load balancers.
- Servlet container and application access logs.
- Spring request logging, filters, and interceptors.
- APM, distributed tracing, error tracking, and audit logs.
- Frontend analytics, session replay, and crash reporting.
- Support ticket, chat, or email systems containing user-submitted URLs.

Log only necessary fields. If URIs must be logged, strip queries or redact sensitive parameters such as `token`, `signature`, `code`, `email`, `phone`, and `nationalId`. Redaction lists should reflect the actual domain; do not rely solely on parameter names because sensitive data may appear under different keys.

Do not log entire request/response bodies of sensitive endpoints by default. When auditing is needed, record the verified actor, action, resource ID, and outcome rather than credentials or secret payloads.

## Caching and responses with user-specific links

A root resource or item representation can include links that depend on the user's permissions, tenant, or state. If that response is reused by a shared cache for another user, the links can leak capabilities or URIs belonging to the previous user's scope.

For responses containing personal data, capabilities, or principal-dependent links, consider:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
```

`no-store` instructs caches not to store the response; `private` can be used when allowing a user's private cache while forbidding shared caches from storing it. Choose the policy based on data sensitivity and actual caching behavior. Do not rely on `Vary: Authorization` as the sole safeguard for protecting data.

If a response is public and cacheable, ensure the links inside it are genuinely public and independent of session or tenant. Cache keys must reflect all variables affecting the representation, though keeping personalized responses out of shared caches altogether is safer unless you have an explicit, verified cache design.

## Controlling cross-origin behavior when clients follow links

A hypermedia link can point to a different host. Clients must not send `Authorization`, cookies, or internal headers to every origin simply because a response contains an `href`.

Clients should:

- Validate the target scheme and origin against a trust policy.
- Never send credentials to unapproved hosts.
- Limit redirects and re-check the origin after every redirect.
- Avoid automatically prefetching external links when unnecessary.
- Avoid exposing capability links in analytics, referrers, or third-party content.

For server-side clients, origin validation also reduces SSRF risk when target URIs come from untrusted data. Follow only allowed schemes and hosts; disallow arbitrary links to loopback, private networks, or infrastructure metadata endpoints.

## Building links safely in Spring HATEOAS

Construct URIs from controller mappings and validated data rather than concatenating URLs from arbitrary input. Add action links only when the current actor has permission and the resource state allows it:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final OrderAuthorization authorization;

    OrderModelAssembler(OrderAuthorization authorization) {
        this.authorization = authorization;
    }

    EntityModel<OrderView> toModel(Order order, CurrentUser actor) {
        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());

        if (order.canBeCancelled() && authorization.canCancel(actor, order)) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                .withRel(OrderRelations.CANCEL));
        }

        return model;
    }
}
```

The example assumes `CurrentUser`, `OrderAuthorization`, `OrderView`, `OrderRelations`, and controller action `cancel(UUID)` are application types. The assembler advertises the cancel link only when the actor is permitted and the order is in an eligible state. The `cancel` endpoint must still re-verify permissions and state immediately before modifying data.

Do not pass tokens, emails, ID numbers, or secrets as arguments to `methodOn(...)` just so they appear in `href`. When an endpoint requires sensitive input data, transmit it in the body of a protected request with controlled logging.

## Do not trust request-declared hosts or URLs

Avoid patterns like these:

```java
// Do not use untrusted Host/X-Forwarded-Host to build links.
String href = "https://" + request.getHeader("X-Forwarded-Host")
    + "/api/orders/" + orderId;

// Do not concatenate sensitive data into queries.
String searchHref = "/api/customers?email=" + customerEmail;
```

Use `WebMvcLinkBuilder` with forwarded headers configured through a trusted proxy, or use a fixed base URI from configuration when links are built outside a request context. For queries, include only non-sensitive filters needed by the client; URI encoding does not make data secret.

## Testing for information leakage in responses

Security-link testing should inspect the entire representation, not just one specific link. For instance, a response from an API handling sensitive data must not contain access tokens or private emails in the body, links, or headers:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

MvcResult result = mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON)
        .header("Authorization", "Bearer " + accessToken))
    .andExpect(status().isOk())
    .andReturn();

String body = result.getResponse().getContentAsString();

assertThat(body).doesNotContain(accessToken);
assertThat(body).doesNotContain(customerEmail);
assertThat(body).doesNotContain("access_token=");
```

The test assumes email is not allowed to appear in this representation. If email is a public field on another endpoint, define clear data contracts rather than applying a single assertion uniformly across every response.

### Checking action links by permission

For a user without order-cancellation permission, the response should omit the action link, and direct requests to the endpoint must still be rejected:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .with(user("reader"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['acme:cancel']").doesNotExist());

mockMvc.perform(post("/api/orders/{id}/cancellation", orderId)
        .with(user("reader")))
    .andExpect(status().isForbidden());
```

This test assumes Spring Security Test is configured, user `reader` lacks cancel permission, and the POST endpoint is protected. The second test is critical: hiding links only improves affordance, not the authorization barrier.

### Checking response headers

For responses containing capabilities or sensitive data, verify cache and referrer policies:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/password-resets/{token}", resetToken))
    .andExpect(status().isOk())
    .andExpect(header().string("Cache-Control", containsString("no-store")))
    .andExpect(header().string("Referrer-Policy", "no-referrer"));
```

This is an example for a capability endpoint and landing response; in real systems, the token does not necessarily need to appear in the path if a safer flow can be used. If the endpoint returns only JSON, verify `Cache-Control` at the endpoint and check `Referrer-Policy` on the actual document/landing page navigating to the link. Token values in tests must be dummy fixtures; never print real tokens into test reports.

### Checking host and proxy headers

In environments with a reverse proxy, send test requests with untrusted `Host` or forwarded headers and confirm links use only the configured public host. Tests should reflect real proxy behavior: the proxy must overwrite client-supplied forwarded headers, and the application must trust only proxies inside the trust boundary.

### Checking logs and telemetry

Unit-testing responses is not enough to prove tokens are redacted from access logs, tracing, or analytics. Verify logging configurations at the gateway, servlet container, application, and APM; integration tests can confirm sensitive fields do not appear in recorded events. Never write actual secrets into test reports or CI output.

## Common pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Putting access tokens in query strings | Tokens can be recorded in logs, history, referrers, and caches. | Use the `Authorization` header. |
| Putting PII in paths/queries | Personal data gets copied across multiple systems. | Use non-PII identifiers; use request bodies for sensitive searches when appropriate. |
| Assuming HTTPS hides URLs from logs | Proxies and TLS-terminating servers still see the URI. | Redact at every logging layer and keep secrets out of URLs. |
| Treating UUIDs as a security mechanism | IDs can still be leaked or shared. | Enforce authorization at every endpoint. |
| Treating capability URLs like ordinary links | Anyone holding the URL can exercise its permissions. | Narrow scope, short TTL, one-time/revocable, no-store, and redaction. |
| Inspecting `_links` while ignoring `_embedded` | PII can still leak inside embedded representations. | Use DTOs/projections and test the entire response. |
| Advertising action links to every user | Leaks capabilities or internal state. | Condition links on permissions/state and protect endpoints. |
| Relying on hidden links for security | Clients can call targets directly. | Enforce authorization at the endpoint. |
| Trusting `X-Forwarded-Host` from clients | Links can point to forged hosts. | Trust only trusted proxies and overwrite headers. |
| Caching user-specific responses in shared caches | Private links can be served to another user. | Use `private` or `no-store` by sensitivity; design cache keys properly. |
| Ignoring Referer controls | Capability URLs can be sent to other pages. | Set `Referrer-Policy: no-referrer` and remove secrets from URLs. |

## Key takeaways

- Every part of a hypermedia response can disclose data: `href`, relations, titles, CURIEs, URI templates, and `_embedded`.
- Never place bearer tokens, session IDs, passwords, or API keys in paths/queries; use the `Authorization` header.
- PII and sensitive filters can also leak via URLs; consider POST search with a body when appropriate and still redact body logs.
- Capability URLs are bearer credentials; limit scope, lifetime, usage count, and revocability.
- HTTPS protects data in transit, yet does not hide URLs from browsers, proxies, server logs, tracing, or caches.
- Advertise action links only by permission/state; endpoints must still authorize every request.
- Control data inside `_embedded`, relation names, titles, and URI templates.
- Do not let links expose internal hosts/ports; configure forwarded headers and trust only trusted proxies.
- Use appropriate `Referrer-Policy` and `Cache-Control` for sensitive responses; redact logs at every layer.
- Clients should send credentials only to trusted origins when following links; server-side clients must guard against SSRF.
- Test responses, headers, permissions, hosts, logs, and telemetry; do not check only a single `href`.

## References

- [RFC 6750 – OAuth 2.0 Bearer Token Usage, Section 2.3](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.3)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [W3C – Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [OWASP – Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url)
- [OWASP – REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Framework – ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)
