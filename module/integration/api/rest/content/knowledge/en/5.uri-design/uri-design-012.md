# Changing URIs, Redirects, and Keeping Legacy Links Working

## 1. Objectives and Running Scenario

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on changing resource addresses while keeping existing integrations working on old addresses. The goal is designing a migration process with a clear HTTP contract, implementable in Java/Spring or an equivalent stack.

After this lesson, you will be able to:

- Distinguish changing a resource's address from changing the data contract or changing resource identity.
- Choose among maintaining aliases, internal rewrites/proxying, and returning redirects.
- Select appropriate status codes based on HTTP methods and client capabilities.
- Preserve identifiers, queries, pagination, access control, and write behavior during URI transitions.
- Publish migration roadmaps via documentation, OpenAPI, and lifecycle headers.
- Identify checks required before rolling a transition into production.

Suppose a sales system has published:

```http
GET /purchases/8427
POST /purchases
GET /purchases?customerId=27&page=2&size=20
```

The development team wants to standardize on the noun `orders`:

```http
GET /orders/8427
POST /orders
GET /orders?customerId=27&page=2&size=20
```

In this scenario, `purchases/8427` and `orders/8427` refer to the same order with identifier `8427`. Data schemas, business semantics, permissions, and pagination conventions are initially kept equivalent. If those conditions do not hold, changing URIs requires an added compatibility layer or a data-contract migration plan.

An old SDK may keep calling `/purchases` months after the server supports `/orders`. A partner system may also store order URIs in its database. Thus, the job does not end with editing controller annotations.

## 2. Treat Published URIs as Part of the Contract

### 2.1. Internal Refactoring Does Not Force Changing Public URIs

Renaming `PurchaseController` to `OrderController`, splitting a service, or changing database tables does not automatically create a need to change URIs. You can keep public URIs stable while replacing the entire implementation behind them.

Before changing a URI, identify a concrete benefit: resolving misleading terminology, unifying the resource model, migrating hostnames, or removing path structures tightly coupled to a legacy system.

If you merely want cleaner source code names, keeping the URI is usually much cheaper operationally.

### 2.2. Three Kinds of Changes Require Different Handling

| Change type | Example | Initial approach |
| --- | --- | --- |
| Same resource, same contract, different address | `/purchases/8427` → `/orders/8427` | Controlled alias or redirect |
| Same domain concept, different contract | `/v1/orders` uses decimal amounts; `/v2/orders` uses integer minor units | Versioning or data adapter, client upgrade plan |
| Resource no longer exists or has no equivalent target | A deleted report with no replacement | Contracted error response, possibly `410` when permanent removal is known |

Never redirect all vanished URIs to a generic endpoint just to avoid errors. Redirecting `/purchases/8427` to `/orders` can cause clients to receive a list instead of order details. Such a successful HTTP status still breaks the integration.

Never reuse an old URI for a different business entity. Clients may retain that address longer than expected.

## 3. Three Ways to Maintain Legacy Paths

### 3.1. Alias: Both URIs Are Handled by the Server

```text
GET /purchases/8427 ──┐
                     ├──> OrderApplicationService ──> same order
GET /orders/8427 ─────┘
```

Legacy clients continue receiving business responses directly. The server can emit deprecation notices discouraging use of the old path.

Aliases fit when:

- Clients do not auto-follow redirects or cannot update HTTP configuration.
- Endpoints receive webhooks from partners whose redirect handling is unverified.
- Write requests use signatures tied to the path or bodies that cannot be replayed.
- Output must preserve the legacy data contract while the new path evolves separately.

Both controllers should call a shared application service or a purposeful adapter. Duplicating full business logic causes the two paths to drift apart over time.

### 3.2. Rewrite or Proxy: Internal Routing Inside Infrastructure

The gateway can receive `/purchases/8427` and forward it to the backend at `/orders/8427`. Clients still send one request to the old address and receive the final response.

Define clearly where authentication occurs, where signatures are verified, and which path the backend uses to generate links. A rewrite that modifies only the incoming request can leak `Location` pointing to an internal hostname or generate broken pagination links.

If the gateway forwards to another system, keep timeouts, body size limits, authorization, and error observability consistent. This is a compatibility route responsibility, not just string substitution.

### 3.3. Redirect: Asking the Client to Issue a Follow-Up Request

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Legacy URI
    participant N as Canonical URI
    C->>L: GET /purchases/8427
    L-->>C: 308 + Location: /orders/8427
    Note over C: Check redirect policy
    C->>N: GET /orders/8427
    N-->>C: 200 + order representation
```

The server returns a redirect status with `Location`; issuing the follow-up request belongs to the client. A library may do this automatically, require enabling an option, or return the raw redirect response to application code. Test actual clients instead of assuming browser behavior. See [MDN: Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections).

Redirects add an extra round trip while clients still use the old path. The benefit is telling clients which address to use going forward without running two independent business-processing paths.

## 4. Choosing the Right Status Code

Two questions must be answered: is the new address permanent, and must the follow-up request preserve the method and body?

| Code | Primary meaning | Key point during API transitions |
| --- | --- | --- |
| [301 Moved Permanently](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/301) | Permanent new address | Do not rely on it to preserve `POST` |
| [302 Found](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/302) | Temporary alternate address | Clients may switch `POST` to `GET` |
| [303 See Other](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303) | View another resource to retrieve a result | Fits reading results, not replaying a write |
| [307 Temporary Redirect](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/307) | Temporary move | Preserves method and body when following |
| [308 Permanent Redirect](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/308) | Permanent move | Preserves method and body when following |

### 4.1. When to Choose 301 or 302?

For read-only endpoints, `301` can express a permanent move; `302` can express a temporary move. However, for `POST`, HTTP permits clients to switch to `GET` when following these two codes. Never design write flows assuming every client preserves the method. This behavior is also explained in MDN's documentation for [301](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/301) and [302](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/302).

For example, avoid:

```text
POST /purchases
    -> 302 Location: /orders
    -> client sends GET /orders
    -> receives orders list, no order created
```

An operator might see only the final `200` and assume order creation succeeded. Therefore, migration tests must verify both the method and the business outcome.

### 4.2. When to Choose 307 or 308?

Use `307` for temporary alternate routes; use `308` once the new address is committed permanently. With both codes, the follow-up request preserves method and body. That does not mean clients are forced to auto-follow redirects or can always replay streaming bodies. See [307](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/307) and [308](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/308).

In the sales example, a permanent redirect response for a read request can be:

```http
HTTP/1.1 308 Permanent Redirect
Location: /orders/8427
Cache-Control: no-store
Content-Length: 0
```

This illustrates a contract committed to a permanent move while opting not to cache the redirect response during the initial rollout.

### 4.3. Use 303 to Read Results, Not to Forward a Write Command

A report-generation API might do:

```text
POST /report-requests
    -> 303 Location: /reports/519
    -> GET /reports/519
```

`303` directs the client to retrieve another resource, typically via `GET`; `HEAD` is also an appropriate metadata-retrieval method in HTTP. This is a pattern for reading an operation's result, distinct from preserving a `POST` to a new URI. See [RFC 9110, Section 15.4.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.4).

Similarly, `201 Created` with `Location` is a successful resource-creation response. Having `Location` in `201` does not turn it into a redirect response.

## 5. Designing the Mapping Between Old and New URIs

Never write a routing rule before defining exactly what must be preserved. For the running example, build a contract table:

| Component | Example's transition rule |
| --- | --- |
| Identifier `8427` | Preserved intact; do not generate a new order |
| Tenant and customer | Keep original data scope |
| Method | Preserved on redirect routes that retain the operation |
| Queries `customerId`, `page`, `size` | Preserve values and meanings |
| JSON body | Keep compatibility with legacy schema |
| Conditional headers | Re-evaluate compatibility of `If-Match`, `If-None-Match` |
| Idempotency key | Shared business operation across both routes |
| Server-returned links | New paths for links under the new contract |

### 5.1. Queries Are Not Details You Can Drop

For the request:

```http
GET /purchases?customerId=27&page=2&size=20
```

the corresponding target under the example contract is:

```http
Location: /orders?customerId=27&page=2&size=20
```

If `Location` is only `/orders`, the client cannot know how to restore the filter or page. Results could return far broader data than intended.

Do not copy all queries blindly. List supported parameters, rules for repeated keys, empty values, and error handling for invalid parameters. When renaming query parameters, document the mapping explicitly—for example, `customer_id` to `customerId`.

Never concatenate unencoded values manually. A value containing `&` must stay inside a single query value rather than accidentally becoming another parameter.

### 5.2. Pagination Must Preserve Semantics, Not Just Parameter Names

If the old URI uses `page=1` for the first page while the new URI uses `page=0`, copying the query verbatim breaks compatibility. You need an adapter or a dedicated versioned contract.

Cursors may encode filters, sort orders, or format versions. Never assume a pagination token issued by the old route is valid on the new route. You can maintain the legacy decoder during transition or let the old route continue handling legacy cursors via an alias.

Test `next`, `prev`, and `self` links alongside page data. Clients often navigate using those links rather than building URIs by hand.

### 5.3. Identifiers and Slugs

If migrating:

```text
/articles/huong-dan-rest
    -> /articles/912
```

you need a deterministic mapping from old slugs to articles. If titles continue changing, every still-supported old slug should point directly to the current canonical URI.

Durable identifiers reduce how often links break. Still, never silently drop old slugs already embedded in emails, docs, or partner data.

### 5.4. ETag and Conditional Requests

Suppose a client reads `/purchases/8427`, gets an ETag, and sends `If-Match` when updating. If the new route computes representations or ETags differently, the old value may no longer match.

Clarify which representation validators represent and how optimistic locking works. Never drop `If-Match` just to bypass errors during transition; doing so lets stale updates overwrite newer data. If conditional contracts cannot be preserved, use a compatibility layer instead of promising a fully transparent address change.

## 6. Write Requests: Redirects Do Not Replace Idempotency

Consider the request:

```http
POST /purchases HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-27-0042

{"customerId":27,"items":[{"productId":501,"quantity":2}]}
```

If the old route's sole role is redirecting, it must return the redirect **before executing order creation**. Only the new route executes the business operation.

A flawed design creates the order at `/purchases`, returns `308` to `/orders`, and lets the client replay `POST`. A single call could then create two orders.

Even a design that performs no work on the old route must handle retries caused by timeouts: for instance, the new route created the order, the client missed the response, and retried via the old route.

In the illustrative contract, `Idempotency-Key` is an API-defined mechanism. It works only when the server stores and checks corresponding state. You can design a business key such as:

```text
(tenantId, operation="CREATE_ORDER", idempotencyKey)
```

Do not partition the deduplication store into separate `POST /purchases` and `POST /orders` buckets if both paths represent the same order-creation command. The same key across both paths must resolve under the same business rule.

Also specify:

- How the same key with a different body is rejected.
- Retention lifetime of deduplication results.
- Behavior when two requests with the same key arrive concurrently.
- How responses are returned while the first attempt is in flight or completed.

These are API decisions, not guarantees automatically provided by `307` or `308`.

If clients cannot replay large bodies or signatures include the request path, a compatibility alias or proxy usually fits write routes better than redirects. When signatures must change, clients must understand and re-sign requests per the agreed protocol.

## 7. Caching and Rollback Readiness

`301` and `308` are heuristically cacheable when conditions are met; `307` does not forbid caching outright either. Check specific methods and headers. See [RFC 9110, Section 15.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4).

During a transition requiring tight control, you can return:

```http
Cache-Control: no-store
```

Once GET mappings stabilize and are completely user-independent, a bounded cache lifetime per system policy can be considered, for example:

```http
Cache-Control: public, max-age=300
```

`no-store` forbids caches from storing the response; `no-cache` permits storage while requiring revalidation before reuse. `public` must be weighed carefully against authenticated data or tenant/user-dependent targets. Directives are specified in [RFC 9111, Section 5.2.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

`300` is merely an operational example, not an HTTP-recommended TTL for all systems.

A rollback plan must account for clients that already learned the new URI:

1. Keep the new URI operational even if you pause emitting redirects from the old URI.
2. Retain the ability to purge caches at CDNs/gateways under your control.
3. Do not expect changing headers today to immediately revoke redirects cached earlier on every client.
4. Monitor errors on both old and new addresses so migrated clients are not overlooked.

Choose temporary codes when the routing change is inherently temporary. Even when a permanent move is finalized, permanent codes still need an explicit cache strategy.

## 8. Authentication, Authorization, and `Location` Safety

### 8.1. Permissions on the New URI Must Be Complete

Suppose a user may view only orders for customer `27`. Knowing `/orders/8427` grants no extra permission. The new endpoint must enforce resource, tenant, and scope checks per API policy.

Also check security matchers on the old path. Changing controllers can miss protecting `/orders/**` or leave overly broad rules on `/purchases/**`.

If `Location` would disclose the existence of a resource the caller cannot know about, enforce authorization before returning the redirect. Never apply a blanket public redirect rule to sensitive resources.

### 8.2. Cross-Origin Redirects Need a Separate Plan

Moving from `https://api.example.com` to `https://api2.example.com` affects more than a path:

- Tokens may have an audience incompatible with the new service.
- Cookies may not be sent to the new domain.
- Clients may withhold credentials when following cross-host redirects.
- Browsers may require updated CORS configuration and preflight handling.
- Request signatures and allowed-hostname lists may need updates.

For example, curl does not forward credentials to different hosts during redirects by default; `--location-trusted` changes this behavior and can leak secrets if used carelessly. See [curl documentation on --location](https://curl.se/docs/manpage.html#-L) and [--location-trusted](https://curl.se/docs/manpage.html#--location-trusted).

Thus, an unauthenticated GET test in a browser is not enough to prove changing hostnames is safe for partner integrations.

### 8.3. Generate Targets Only from Server-Controlled Rules

Avoid designs like:

```text
GET /purchases/8427?redirectTo=https://untrusted.example
    -> Location taken directly from redirectTo
```

This can become an open redirect. Prefer fixed templates and validated identifier data. If external destinations are needed, validate parsed URI components against an allowlist; never rely on substring searches for hostnames. See [OWASP: Unvalidated Redirects and Forwards](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).

In a same-origin example, `Location: /orders/8427` avoids constructing hostnames from untrusted request data. However, if the API is published behind a prefix such as `/api`, the public target may need to be `/api/orders/8427`. Align prefixes across the gateway and application.

Never read arbitrary `Host` or `X-Forwarded-Host` headers to build absolute URIs. When absolute URIs are truly required, use a configured base URL or explicit trusted-proxy setup.

Never downgrade from HTTPS to HTTP during a migration.

## 9. Spring MVC Example Implementing a Read Redirect

The following example redirects only the order-detail URI. It assumes the API is published at the root of the same origin, `/orders/{id}` is already operational, and security policies for both paths are configured.

```java
import java.net.URI;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

@RestController
public class LegacyPurchaseController {

    @GetMapping("/purchases/{id}")
    public ResponseEntity<Void> redirectOrder(
            @PathVariable("id") long id) {

        if (id <= 0) {
            return ResponseEntity.badRequest().build();
        }

        URI target = UriComponentsBuilder
                .fromPath("/orders/{id}")
                .buildAndExpand(id)
                .toUri();

        return ResponseEntity
                .status(HttpStatus.PERMANENT_REDIRECT)
                .location(target)
                .cacheControl(CacheControl.noStore())
                .build();
    }
}
```

`ResponseEntity` lets you express response status codes and headers clearly. `UriComponentsBuilder` supports component-based URI assembly and template expansion. See Spring docs for [ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html) and [UriComponentsBuilder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html).

In this example:

- The legacy controller never creates or updates orders.
- `id` is parsed as a number, not accepted as an arbitrary URL.
- The target comes from a fixed template, never from caller-supplied query params.
- The rule is declared only for read requests; never generalize it blindly to all methods.
- `no-store` is the initial-phase policy chosen for this example.

The controller does not check whether the order exists. It only publishes the address mapping; the new endpoint decides the final business outcome. If security policy requires authorization checks or existence hiding before redirecting, add appropriate checks before generating `Location`.

The example also does not handle collection queries. You can build a collection URI separately with the builder after validating parameters:

```java
String customerId = "27";
int page = 2;
int size = 20;

URI target = UriComponentsBuilder
        .fromPath("/orders")
        .queryParam("customerId", "{customerId}")
        .queryParam("page", page)
        .queryParam("size", size)
        .encode()
        .buildAndExpand(customerId)
        .toUri();
```

This snippet illustrates URI construction; it does not replace validating customer permissions, `size` bounds, and `page` conventions.

If legacy clients that do not follow redirects must be kept working, instead of the controller above, have the old route call the shared service:

```text
LegacyPurchaseController -> legacy contract adapter ──┐
                                                    ├-> OrderApplicationService
OrderController -> current contract ────────────────┘
```

When both contracts are identical, the adapter layer can be very thin. When they differ, define data and error translations explicitly; avoid turning it into an undocumented silent data-patching layer.

## 10. Announcing Deprecation and Sunset Dates

### 10.1. Distinguish the Two Lifecycle Messages

**Deprecation** announces that a resource is or will no longer be recommended for use. It does not change endpoint behavior by itself. Per RFC 9745, the `Deprecation` header value is a Structured Fields date formatted as `@` followed by Unix seconds. For example, `@1798761600` corresponds to 00:00:00 UTC on 2027-01-01. See [RFC 9745, Section 2](https://www.rfc-editor.org/rfc/rfc9745.html#section-2).

**Sunset** announces the expected time after which the resource will become unresponsive. Its value is an HTTP-date. Publish a sunset date only when an actual retirement plan exists. See [RFC 8594, Section 3](https://www.rfc-editor.org/rfc/rfc8594.html#section-3).

An illustrative response from a legacy alias could be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Deprecation: @1798761600
Sunset: Thu, 01 Jul 2027 00:00:00 GMT
Link: <https://docs.example.com/migrations/purchases-to-orders>; rel="deprecation"; type="text/html"

{"id":8427,"status":"CONFIRMED"}
```

These timestamps are hypothetical lesson examples. `Deprecation` and `Sunset` use two different formats; never write `Deprecation: true` as if it were RFC 9745 date syntax.

The `Link` header with relation `deprecation` points to migration docs. Docs should list affected endpoints and their replacements. See [RFC 9745, Section 3](https://www.rfc-editor.org/rfc/rfc9745.html#section-3).

### 10.2. Notices Must Help Clients Take Action

A useful notice for this scenario should include:

1. Affected legacy paths: which collections, details, and child resources.
2. Mapping to new paths, including query and path parameters.
3. What remains unchanged and what changes in schemas, errors, pagination, and permissions.
4. Actual legacy route behavior: returning data via alias or returning which redirect code.
5. Deprecation start date and sunset date, if any.
6. How to update SDKs, configs, and test integrations.
7. Support channels and feedback process if a client cannot migrate yet.

Never rely solely on headers: some clients never read or surface them. Coordinate with integrator docs and agreed notification processes.

If you commit to keeping the old URI long-term via redirects, you can announce deprecation to encourage migration without setting a Sunset date. Never invent a shutdown date solely because an endpoint was marked deprecated.

### 10.3. After Retiring the Legacy Route

Once a URI has been permanently retired and is no longer forwarded, `410 Gone` can communicate that removal is known to be permanent; `404` also has its role depending on resource-disclosure policy. See [RFC 9110, Sections 15.5.10 and 15.5.11](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10).

The contract can return an `application/problem+json` error guiding migration, such as:

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.com/problems/legacy-uri-retired",
  "title": "Legacy path is no longer served",
  "status": 410,
  "detail": "Use /orders/8427 per the migration guide.",
  "instance": "/purchases/8427"
}
```

This response is an error notice; it no longer allows legacy clients to read orders. If the goal is still keeping links functional, continue serving via alias or redirecting to a working target.

Never turn authentication failures or temporary backend outages into `410`; doing so misrepresents the resource lifecycle.

## 11. Publishing Transition Behavior in OpenAPI and Data Links

Do not delete legacy paths from the API spec the moment migration begins. Clients need contracts for both routes during the parallel support phase.

In OpenAPI, `deprecated: true` marks an operation as no longer recommended. It does not implement redirects, set a retirement deadline, or guarantee generated SDKs will follow `308`. Document responses and headers in the Responses Object. See [OpenAPI 3.0.3: Operation Object](https://spec.openapis.org/oas/v3.0.3.html#operation-object).

The following example is an **excerpt** to place inside an existing OpenAPI 3.0.3 document:

```yaml
paths:
  /purchases/{id}:
    get:
      operationId: getLegacyPurchase
      deprecated: true
      summary: Read an order via legacy path
      description: >
        This path permanently redirects to /orders/{id}.
        Clients should verify 308 support and migrate to the new URI.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
            minimum: 1
      responses:
        '308':
          description: Use canonical URI in Location
          headers:
            Location:
              description: Same-origin target under the API's public path
              schema:
                type: string
                example: /orders/8427
            Cache-Control:
              schema:
                type: string
                example: no-store
        '400':
          description: Invalid identifier

  /orders/{id}:
    get:
      operationId: getOrder
      summary: Read an order
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
            minimum: 1
      responses:
        '200':
          description: Order representation
        '404':
          description: Order not found per API policy
```

When integrating into a real contract, add payload schemas, security, and responses such as `401`, `403`, and `429` if part of the API policy. Excerpts do not replace complete production documentation.

At the same time, update where URIs are **generated**:

- The `Location` header after creating an order on the new route.
- `self` link fields in returned payloads if the API includes them.
- Pagination links and child-resource links.
- Examples in documentation, SDKs, and sample integration configs.

If maintaining a legacy contract adapter, check whether changing returned links stays compatible with legacy clients. A client might follow links without supporting the new path or redirects; in that case, the adapter must continue honoring the promised contract.

Redirects act as a safety net for old references, while new responses and documentation steer clients toward the canonical address along the published roadmap.

## 12. Testing Transition Behavior

The snippets below are examples for learners to run in an environment with a matching API. They are not claims that an API is deployed or that tests were run here.

### 12.1. Inspecting Only the Legacy URI's Response

Single-line command compatible with `curl.exe` on Windows; on other environments use `curl`:

```shell
curl.exe --silent --show-error --dump-header - --output NUL "https://api.example.com/purchases/8427"
```

Without `--location`, the check observes the first response directly. With the illustrative controller, expect `308` and `Location: /orders/8427`. `NUL` discards output on Windows; replace with `/dev/null` on Linux/macOS.

Then test the full chain:

```shell
curl.exe --silent --show-error --location --max-redirs 3 --proto-redir =https --dump-header - "https://api.example.com/purchases/8427"
```

The second command follows redirects, bounds hops, and permits only HTTPS on redirect targets. See [curl documentation](https://curl.se/docs/manpage.html#-L).

For authenticated systems, add test-environment credentials via the supported mechanism. Never use production tokens in shared examples.

Do not inspect only the final status code: inspect the header chain for loops or unexpected hostname shifts.

### 12.2. Testing Write Requests Without Masking Method-Switch Bugs

In an isolated test environment, you can run:

```shell
curl.exe --location --max-redirs 3 --proto-redir =https --header "Content-Type: application/json" --header "Idempotency-Key: migration-lab-0042" --data-raw '{"customerId":27,"items":[{"productId":501,"quantity":2}]}' "https://api.example.com/purchases"
```

`--data-raw` makes curl send `POST`. Intentionally omit `-X POST`, because `--request` can override how curl picks methods after redirects and hide bugs when a server uses `301/302`. Option behavior is explained in [curl's --location docs](https://curl.se/docs/manpage.html#-L).

This is illustrative shell syntax; passing quotes to native programs depends on the shell and PowerShell version. Load JSON from a lab file if the shell alters the body. Final verification must inspect the request received by the server and the resulting business state.

Verify on the server:

- The old route did not perform creation before returning the redirect.
- The new route received the exact method, body, and required credentials.
- Exactly one order was created.
- Resending the same key to both old and new URIs produces outcomes per the same deduplication contract.
- Sending the same key with a different body is handled per published policy.

Never use `--location-trusted` to silence authentication errors before identifying and trusting the redirect destination.

### 12.3. Testing the Controller with MockMvc

The following JUnit 5 example tests the read controller's response from Section 9:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class LegacyPurchaseControllerTest {

    private final MockMvc mvc = MockMvcBuilders
            .standaloneSetup(new LegacyPurchaseController())
            .build();

    @Test
    void redirectsOldDetailUriToCanonicalOrderUri() throws Exception {
        mvc.perform(get("/purchases/8427"))
                .andExpect(status().is(308))
                .andExpect(header().string("Location", "/orders/8427"))
                .andExpect(header().string("Cache-Control", "no-store"));
    }

    @Test
    void rejectsNonPositiveIdInsteadOfBuildingRedirect() throws Exception {
        mvc.perform(get("/purchases/0"))
                .andExpect(status().isBadRequest())
                .andExpect(header().doesNotExist("Location"));
    }
}
```

`standaloneSetup` in the example does not load the full gateway or Spring Security configuration. These two tests verify only the controller's response rules. Permissions, tenants, prefixes, and redirect chains must be verified in matching integration contexts.

### 12.4. Minimal Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| GET legacy URI, not following redirects | Status code and `Location` match contract |
| GET and HEAD following redirects | Correct resource; HEAD returns no business body |
| Collection with filters and pagination | No loss of filters, page, sort order, or cursor |
| Write via legacy URI | No lost body, no unexpected method switch |
| Retry across both URIs | No duplicates per idempotency contract |
| Client without redirect support | Alias or clear upgrade path exists |
| Unauthorized or wrong-tenant request | No privilege escalation or policy-violating disclosure |
| Deployment URL with prefix | `Location` uses the exact public address |
| Cached redirect and rollback | Does not send clients to a disabled target |
| URI with no equivalent target | Meaningful error; never blindly redirected to a collection |
| Links inside responses | Stops emitting legacy URIs outside compatibility commitments |

## 13. Rollout Roadmap and Operational Observability

The example migration can roll out across these phases.

### Phase 1: Inventory Dependencies

Catalog affected detail paths, collections, child resources, pagination links, callbacks, and SDKs. Record each client group, redirect capability, write-method support, and release cadence.

Base the inventory on both live traffic and integration records. A month-end batch client might not appear during a few days of observation.

### Phase 2: Bring the New URI Live First

Deploy `/orders` with complete business logic, authorization, error handling, and observability. During parallel support, maintain the old route as an alias until there is sufficient evidence that clients follow redirects safely.

Issue redirects only after the target is ready. Deploying the legacy redirect first can send all clients to a nonexistent path.

### Phase 3: Stop Creating New Dependencies on the Legacy URI

Update documentation and SDKs, pointing new links to the canonical URI. Publish deprecation notices with an explicit scope.

If serving both aliases and redirects to different client groups, make routing criteria explicit and testable. Avoid guessing client capabilities solely from an unreliable `User-Agent`.

### Phase 4: Migrate Eligible Routes

Select status codes based on permanence and method, applying the chosen cache policy. Update legacy rules to point straight to the canonical target.

For example, where you once had:

```text
/purchases/8427 -> /sales-orders/8427 -> /orders/8427
```

point both legacy URIs directly to `/orders/8427` if contracts and permissions allow. Avoid accumulating redirect chains across multiple renames.

Check specifically for conflicting configurations: a gateway stripping trailing slashes while the application forces them back creates an infinite loop. Every layer must agree on one canonical URI rule.

### Phase 5: Decide Whether to Keep or Retire the Legacy Route

Retirement criteria can be based on:

- Supported clients have confirmed migration.
- Remaining traffic has been classified rather than looking only at totals.
- Observation has covered at least meaningful business usage cycles.
- The committed support period has ended.
- A handling plan for straggling clients and needed rollback readiness is in place.

No HTTP rule forces removing a redirect after a fixed number of days. If maintenance cost is low and old links retain value, mappings can stay active long-term.

### Signals to Monitor

| Signal | Operational meaning |
| --- | --- |
| Legacy URI traffic by client and method | Which groups still depend on the old route |
| Redirect count and errors at target | Whether routing actually reaches a working resource |
| `401/403` after redirect | Possible token, scope, cookie, or tenant issues |
| `404/405` at new URI | Possible wrong resource mapping or dropped method |
| Latency and hop count | Impact of forwarding on response times |
| Duplicate business creations | Anomalies in write handling or deduplication |
| Legacy URI share over time | Migration progress and when outreach is needed |

Falling request counts on the legacy route do not prove all clients upgraded: cached redirects can send them straight to the new URI. Combine target-endpoint traffic, SDK versions, and integrator updates.

Use route templates for metric labels—such as `/purchases/{id}`—instead of putting per-identifier URIs in labels. Never log credentials or sensitive data just to trace a migration. If calls across a redirect chain need linking, use a client-compatible correlation mechanism; never assume separate requests share a trace automatically.

A complete migration preserves paths for legacy clients, guides new integrations to the canonical URI, and maintains resource semantics, HTTP operations, data, and access control throughout the transition.
