# Avoiding Secrets or Sensitive Data in URIs

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on identifying resources without turning API addresses into carriers for passwords, tokens, or personal information. The examples connect URI design with HTTP methods, data contracts, authentication, authorization, pagination, caching, and testing in a Java/Spring API.

After this lesson, you will be able to:

- Identify secrets and sensitive data in the path, query, and other URL components.
- Choose the appropriate location for data: URI, header, or request body.
- Redesign endpoints that currently place emails, passwords, or tokens in the address.
- Specify requirements for logging, error messages, API documentation, and flows using signed links.

All addresses, emails, IDs, and tokens in this lesson are illustrative placeholder data. HTTP messages are abbreviated and omit full message-framing headers. All requests must be sent over HTTPS.

## 1. What Data Should a URI Use to Identify a Resource?

URIs frequently get copied, saved, or surfaced in operational tools. Design addresses assuming more people and more components than expected will see them. RFC 9110 specifically warns that personal information and sensitive data in URIs can appear on screens, in bookmarks, and in logs. [RFC 9110, Section 17.9](https://www.rfc-editor.org/rfc/rfc9110.html#section-17.9).

Example:

```text
https://api.example.test/v1/customers/cus_demo_73?view=summary#details
                        └──────── path ─────────┘ └─ query ─┘└fragment┘
```

In an HTTP request sent to the server, the request target normally contains the path and query:

```http
GET /v1/customers/cus_demo_73?view=summary HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_DEMO
```

Fragments are not sent in the HTTP request target. However, fragments can still exist in browser URLs and be read by JavaScript. Moving a secret after `#` does not turn it into a safe storage location for an application. [RFC 9110, Section 17.11](https://www.rfc-editor.org/rfc/rfc9110.html#section-17.11).

### 1.1. Distinguish Secrets from Sensitive Data

A **secret** is a value that must stay confidential because possessing it enables authentication, access, or performing an action. **Sensitive data** is broader: disclosing it can harm privacy or organizational operations even if the value itself is not a login credential.

| Category | Examples | Issue if placed in a URI |
| --- | --- | --- |
| Credentials | Password, API key, access token, refresh token | Anyone reading the address can obtain access credentials |
| Recovery or verification values | Password reset token, one-time code | Can be redeemed before the legitimate owner |
| Personal data | Email, phone number, government ID number | Ties an activity to a specific individual |
| Protected business data | Health record contents, private pricing terms | Exposes business content via addresses and operational tools |
| Internal identifiers | Customer code, order ID | Can enable data correlation; evaluate by context |

A value does not automatically become a secret merely because it is an ID. Conversely, even a hard-to-guess ID can still be data requiring protection if it links to an individual or sensitive activity.

For example, `/v1/orders/ord_demo_73` contains no password, yet permission to read that order must still be enforced. Never use ID unpredictability as an authorization mechanism.

### 1.2. Encodings That Do Not Hide Data

All of the following addresses need redesigning:

```text
/v1/orders?access_token=TOKEN_DEMO
/v1/partners?apiKey=KEY_DEMO
/v1/users/an.demo%40example.test
/v1/accounts/reset/TOKEN_DEMO
https://user_demo:password_demo@api.example.test/v1/orders
```

Moving a token from the query into the path still leaves the token in the URI. Renaming `access_token` to `q`, `data`, or `session` does not change the underlying risk.

Percent-encoding—such as `%40` for `@`—is for character representation. Base64 is also a reversible encoding format. Neither is cryptographic protection.

Standard signed JWTs protect payload integrity, not payload confidentiality. Never assume a long dot-separated string or an attached signature makes it safe to put in a URL.

## 2. HTTPS Does Not Stop URI Data from Appearing Elsewhere

HTTPS protects traffic on each TLS hop between participants. It does not keep URIs confidential from TLS-terminating components or the request-handling application.

Consider a deployment like this:

```text
Client application
    |
    | HTTPS
    v
TLS-terminating gateway -----> access logs / event collectors
    |
    | protected internal connection
    v
Java/Spring application -----> application logs / tracing / error reports
```

In this model, the gateway sees the request target after terminating TLS. If the gateway writes raw URIs to access logs, a token in the query has already entered the logging system before any Java controller runs. A redaction filter inside the controller cannot erase logs already written at the gateway.

Scenarios to evaluate during API design:

| Location | Illustrative scenario | Design consequence |
| --- | --- | --- |
| Gateway, reverse proxy | Logs request targets for debugging | Never put secrets in path or query from the client |
| APM, distributed tracing | Attaches URLs to span attributes | Configure collection by route template and allowlisted fields |
| Browser | User navigates to a URL containing personal data | URL can persist in history, bookmarks, or screenshots |
| Support tools | User pastes a URL into a support ticket | Data moves into systems with different viewers and retention policies |
| Web pages and analytics scripts | Client-side code collects page URLs | Limit URL data and collection scope |
| Redirect mechanisms | Server builds `Location` from input address | Never copy sensitive parameters into generated links |

A `fetch` request to an API does not mean that request's URL is automatically added to browser navigation history. Distinguish background API calls from page navigation. Even so, background requests can still be observed via developer tools, telemetry, or server layers.

The `Referer` header can disclose the referring page's URI when permitted by the referrer policy. Not every request sends the full source URL; behavior depends on policies and context. The design lesson remains keeping sensitive data out of addresses rather than counting on referrers being stripped. [RFC 9110, Section 17.9](https://www.rfc-editor.org/rfc/rfc9110.html#section-17.9).

## 3. Choose URI, Header, or Body According to Data Role

| Data | Suitable location in illustrative design | Notes |
| --- | --- | --- |
| Resource ID permitted in addresses | Path | Verify permissions on that exact resource |
| Low-sensitivity filter like order status | Query | Evaluate context; an ordinary filter in one domain may be sensitive in another |
| Bearer access token | `Authorization` header | Send over HTTPS and never log raw header values |
| Integration API key | Contract-defined header, e.g., `X-API-Key` | Still a secret; control logging, revocation, and lifecycle |
| Email used to look up a customer | Body of a search POST | Authorize the searcher and limit returned results |
| New password or private update fields | Body of appropriate operation | Do not log request bodies by default |
| Business deduplication key | `Idempotency-Key` header per contract | Use an independent value, not derived from email or ID numbers |
| Pagination cursor | Query if designed to appear safely there | Never pack Base64-encoded personal data into cursors |

Moving credentials out of URLs into headers or bodies aligns with OWASP REST design recommendations. This does not replace protecting those headers and bodies themselves. [OWASP REST Security Cheat Sheet, Sensitive information in HTTP requests](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#sensitive-information-in-http-requests).

Do not arbitrarily dump all personal information into custom headers. Authentication headers have specific semantics; query inputs or update payloads normally belong in the body. For cookie-based browser sessions, configure cookie attributes and CSRF defenses properly; never replace cookies with query tokens just to simplify clients.

### 3.1. Fixing an Endpoint Passing Access Tokens via Query

Problematic design:

```http
GET /v1/orders?status=PAID&access_token=TOKEN_DEMO HTTP/1.1
Host: api.example.test
```

Replacement design:

```http
GET /v1/orders?status=PAID&page=0&size=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_DEMO
Accept: application/json
```

The resource and low-sensitivity filter stay in the URI. Credentials move to the header. The server validates the token and restricts the orders set according to the authenticated subject's permissions.

For OAuth, do not copy query-parameter examples from older specifications when designing new APIs. RFC 9700 mandates that clients **must not pass access tokens in URI query parameters**, updating practices described in RFC 6750. [RFC 9700, Section 4.3.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.3.2).

Sending bearer tokens in `Authorization` is specified in [RFC 6750, Section 2.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1).

The API contract should reject tokens passed in the query even if the client also sends a valid header. For new APIs, you can specify that requests containing forbidden credential parameters receive `400 Bad Request`. Never silently prefer one token and ignore the other, as doing so preserves leaky client behavior and causes confusion during investigations.

### 3.2. Use Independent IDs Instead of Personal Data

Initial design:

```text
GET /v1/customers/an.demo%40example.test
```

Replacement design:

```text
GET /v1/customers/cus_demo_73
```

Public IDs should be independent of emails or government ID numbers and contain no confidential business info. Never construct IDs by Base64-encoding an email or directly hashing a phone number and treating it as anonymized data. The input space can be small enough to allow correlation or guessing.

Two requirements still apply after changing the ID:

1. Verify whether the caller is authorized to read `cus_demo_73` in the current organization or data scope.
2. Restrict returning unnecessary private fields in responses.

If a feature needs only the logged-in user's own data, a resource like `/v1/me` avoids having clients put emails into addresses. The server must derive the subject from the verified authentication context.

## 4. Searching with Sensitive Data: Use POST with a Clear Contract

Suppose authorized staff need to search customers by email.

Exposing design:

```http
GET /v1/customers?email=an.demo%40example.test&page=0&size=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_DEMO
```

One approach is handling the search via POST:

```http
POST /v1/customer-searches HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_DEMO
Content-Type: application/json
Accept: application/json

{
  "email": "an.demo@example.test",
  "page": 0,
  "size": 20
}
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items": [
    { "customerId": "cus_demo_73" }
  ],
  "page": 0,
  "hasNext": false
}
```

Decisions in this contract:

- The URI describes only the search processing capability.
- Email and pagination parameters travel in the body and are never placed into next-page URLs.
- The server searches only within the customer set the caller is authorized to access.
- The response returns only the ID needed for the next step without echoing the searched email.
- `200 OK` fits when processing and returning results immediately without creating a persisted search resource.
- Sensitive responses instruct caches not to store them via `Cache-Control: no-store`.

If you need to create a search resource accessible later, the contract can use `201 Created` and `Location: /v1/customer-searches/{searchId}`. In that case, define ownership, retention TTL, and deletion. Every read of the results must verify permissions; knowing `searchId` does not automatically grant access.

### 4.1. Accepting HTTP Trade-offs

POST is not classified by HTTP as safe or idempotent by default, even when a specific search operation does not mutate data. Therefore:

- Do not assume clients or proxies can automatically retry every POST safely.
- If the search is designed without business side effects, document retry safety explicitly in the contract.
- Do not expect GET caching and URL bookmarking to work the same way.
- If using cursor pagination, keep sensitive filters in the body; evaluate cursors for contents, permission scope, and expiration as well.
- Never solve this by sending a body in GET: GET body semantics are not supported consistently across HTTP components.

Choosing POST here is a decision about data placement and processing contracts. It does not make responses confidential by itself and does not turn POST into a safe method under HTTP definitions.

### 4.2. `no-store` Does Not Erase All Traces

`Cache-Control: no-store` is a directive for HTTP cache storage. It does not automatically delete access logs, trace records, screenshots, browsing histories, or previously created copies.

Configure the gateway, application, and observability stack as well. Moving an email into the body while leaving full request-body logging enabled in APM merely moves the leak.

## 5. Java/Spring Controller Illustration

The following example uses Spring MVC, Spring Security, and Jakarta Bean Validation in a Java application supporting `record`. It illustrates the body-receiving endpoint and response construction; it is not a standalone runnable application.

Assume the security filter chain already validates bearer tokens, rejects anonymous access, and checks permission to call the search feature. `CustomerSearchService` is a business bean that must be implemented to restrict data by caller subject and organization.

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/customer-searches")
public class CustomerSearchController {

    private final CustomerSearchService searchService;

    public CustomerSearchController(CustomerSearchService searchService) {
        this.searchService = searchService;
    }

    @PostMapping(
        consumes = "application/json",
        produces = "application/json"
    )
    public ResponseEntity<SearchResult> search(
            @Valid @RequestBody SearchRequest request,
            Authentication authentication) {

        SearchResult result = searchService.searchVisibleTo(
            authentication.getName(),
            request
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(result);
    }

    public record SearchRequest(
        @NotBlank @Email @Size(max = 254) String email,
        @NotNull @Min(0) Integer page,
        @NotNull @Min(1) @Max(100) Integer size
    ) {}

    public record CustomerHit(String customerId) {}

    public record SearchResult(
        List<CustomerHit> items,
        int page,
        boolean hasNext
    ) {}

    public interface CustomerSearchService {
        SearchResult searchVisibleTo(
            String authenticatedSubject,
            SearchRequest request
        );
    }
}
```

`@RequestBody` binds JSON through Spring's HTTP message converters. `@Valid` triggers Bean Validation; default configuration maps validation failures here to a 400 response. A Bean Validation implementation must be present in the application. [Spring Framework, @RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html).

Implementation details to maintain carefully:

- The controller does not accept email via `@PathVariable` or `@RequestParam`.
- The subject comes from `Authentication` created by the security chain, never from a client-supplied header like `X-User-Id`.
- The subject name must be interpreted within the right authentication-system context. With multiple token issuers, the security layer and service must resolve identity and organization scope consistently.
- `@Email` validates syntax per the validator; it does not verify email ownership or grant read access.
- Do not log `request`: a record's generated `toString()` can contain the email.
- Having no `@RequestParam` does not mean Spring rejects all query parameters automatically. Blocking parameters like `access_token`, `apiKey`, or out-of-contract parameters must be implemented separately at an appropriate layer.

This code also does not automatically redact bodies in gateways or APM. Observability policies must be configured on the layers actually collecting data.

## 6. Documenting Data Placement in OpenAPI

The OpenAPI snippet below reflects the search endpoint's design choices. Sample values must be synthetic placeholder data; never copy real production tokens or emails.

```yaml
openapi: 3.0.3
info:
  title: Customer Search API
  version: '1.0.0'
servers:
  - url: https://api.example.test
paths:
  /v1/customer-searches:
    post:
      summary: Search customers within authorized scope
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [email, page, size]
              properties:
                email:
                  type: string
                  format: email
                  minLength: 1
                  maxLength: 254
                  example: an.demo@example.test
                page:
                  type: integer
                  minimum: 0
                  example: 0
                size:
                  type: integer
                  minimum: 1
                  maximum: 100
                  example: 20
      responses:
        '200':
          description: Results within caller's permitted access scope
          headers:
            Cache-Control:
              schema:
                type: string
              example: no-store
          content:
            application/json:
              schema:
                type: object
                required: [items, page, hasNext]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [customerId]
                      properties:
                        customerId:
                          type: string
                          example: cus_demo_73
                  page:
                    type: integer
                    minimum: 0
                  hasNext:
                    type: boolean
        '400':
          description: Invalid request body or parameters
        '401':
          description: Missing or invalid authentication credentials
          headers:
            WWW-Authenticate:
              schema:
                type: string
              example: 'Bearer realm="rest-api"'
        '403':
          description: Authenticated but lacks search permission
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Never declare access tokens as `in: query` parameters. Declaring security schemes helps docs and clients understand the authentication mechanism, but does not configure server authorization by itself.

Similarly, schemas do not automatically guarantee logs are redacted. Tie the API contract to actual security configuration and system behavior.

## 7. Do Not Re-Introduce Sensitive Data via Logs, Errors, or Links

Even after fixing the request, sensitive data can accidentally creep back into URIs through outputs:

```text
Location: /v1/customer-searches?email=an.demo%40example.test
next: /v1/customers?email=an.demo%40example.test&page=1
error.instance: /v1/orders?access_token=TOKEN_DEMO
```

Never build `Location`, `next`, `self`, or error fields by copying the raw incoming query string.

For validation errors, return enough info for clients to fix requests without echoing the submitted value. Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 400,
  "detail": "The email field has an invalid format.",
  "requestId": "req_demo_42"
}
```

This is an application-designed error response; the controller above does not yet include an exception handler to produce this format. Never place rejected values, bearer tokens, or full URLs into error messages.

A minimal operational log record might look like:

```json
{
  "event": "customer_search_completed",
  "method": "POST",
  "route": "/v1/customer-searches",
  "status": 200,
  "durationMs": 18,
  "requestId": "req_demo_42"
}
```

If actor identity must be recorded for audit logs, restrict stored fields, authorized readers, and retention periods. A log record with a user ID can still link back to an individual; never treat it as anonymous data.

You can use route templates like `/v1/customers/{customerId}` in metric logs to avoid recording raw path values. However, verify whether the gateway also logs raw request targets separately.

Prefer an allowlist of loggable fields instead of trying to catch every secret name with a regular expression. Masking `token` while missing `refresh_token`, mixed-case names, or paths carrying secrets still leaves leaks behind.

## 8. Special Cases: Password Reset Links and Signed URLs

Some flows intentionally carry an authorization-granting capability inside a link: signed file-download URLs or account-recovery links. In these flows, the link itself is sensitive data.

This does not justify putting OAuth access tokens in queries of ordinary APIs. Distinguish purpose-built capability mechanisms from reusing system-wide authentication tokens.

### 8.1. Prefer Flows Without Secrets in URIs When Feasible

For authenticated apps supporting auth headers, files can be downloaded via:

```http
GET /v1/files/file_demo_91/content HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_DEMO
```

If storage infrastructure requires signed URLs, define the signature's exact scope: which file, which action, and when it expires. Anyone holding the link can use it within that scope; never include extra emails or unnecessarily broad permissions inside the link.

Requirements to decide per flow:

- Short expiration sufficient for the use case, plus restrictions on allowed resource and method.
- How to revoke or invalidate early if supported by the system.
- Single-use capability where appropriate; range downloads or retries may require multiple requests.
- Redaction rules for URLs in logs, tickets, analytics, and documentation.
- Cache behavior aligned with access rules and content sensitivity.
- For HTML pages handling sensitive links, consider `Referrer-Policy: no-referrer` and restrict third-party resources.

### 8.2. Account Recovery Links Need Extra Safeguards

A landing page receiving a recovery token from a link can redirect the user to a clean URL after capturing the value. That reduces downstream propagation; it does not erase the initial request from logs.

Never let a GET from an email automatically complete a password change or consume a critical action merely upon opening the link. Mail scanners can visit links before the user does. The flow should have an explicit confirmation step and process the change via a dedicated request, typically POST with data in the body.

An authorization code appearing in an OAuth callback is a protocol-specific case distinct from an access token used to call resource APIs. Never alter authentication protocols by putting access tokens into URLs; use standard flows and libraries along with safeguards such as PKCE as required by the flow.

## 9. If a Legacy API Already Put Secrets in URIs

Redesigning the endpoint is not enough if old values remain valid and already logged. A migration plan must address both the new contract and already-exposed data.

1. **Stop new occurrences:** add proper delivery via headers or bodies; update clients and limit the legacy support window.
2. **Reduce collection at ingress:** adjust gateway access logs and telemetry, not just application loggers.
3. **Handle potentially exposed secrets:** revoke or rotate tokens/API keys per system procedures, and assess impact scope.
4. **Handle stored copies:** locate affected logs, traces, tickets, and exports; restrict access and handle per organizational retention and incident policies.
5. **End support for forbidden locations:** reject requests still passing secrets in URIs and track counts using sanitized metrics.

Never redirect from an old URL containing a token to a new URL and consider the issue solved. The old URL already reached the server; furthermore, redirects do not automatically move a query token into an `Authorization` header on the client.

## 10. Test Criteria for Implementation

The following scenarios use synthetic placeholder data and apply to this lesson's illustrative contract. Inspect both requests/responses and all participating observability layers.

| Scenario | Outcome to observe |
| --- | --- |
| Valid token in `Authorization` | Request authenticates and proceeds to permission checks |
| Token in query | Request rejected per contract; token not echoed in error |
| Token in both header and query | Rejected due to forbidden location; query not ignored |
| Missing credentials | Returns 401 with appropriate challenge; no private data |
| Authenticated but lacks search permission | Returns 403 per functional contract |
| Search email outside caller's data scope | Returns no out-of-scope data; does not reveal out-of-scope existence |
| Malformed email or size > 100 | Returns 400 without placing sensitive value in error |
| Successful search | Returns 200, includes `Cache-Control: no-store`, does not repeat email in URIs or links |
| Direct call to customer ID in another org | Denied per policy; hard-to-guess IDs do not alter this requirement |
| Synthetic canary string used as token or email | String never appears in gateway logs, app logs, traces, or error reports |

Unit-testing a controller alone does not prove the entire path is safe. For example, an MVC test can verify the controller does not log emails, yet cannot observe gateway access logs. Integration tests are needed at the actual boundaries where URIs, headers, and bodies are processed.

When finalizing a design, check three things: **URIs contain only data permitted in addresses; credentials and private data travel in the right places; and every data-collecting layer follows the data-protection contract.**
