# Sunset Header and Version Retirement Schedule

## 1. The Problem: v1 Still Works Today, But When Will It Stop?

A REST API exposes `/api/v1/orders` and `/api/v2/orders`. Many legacy clients still call v1 even after v2 ships. Turning v1 off abruptly breaks consumers; keeping it forever inflates security, testing, and operational costs. Therefore, an API needs **a warning schedule, transition guide, and evidence-backed retirement decision**.

Within the **API Evolution** chapter of module **INTEGRATION_API_REST**, this lesson connects resources/URIs, HTTP methods/status codes, caching, idempotency, OpenAPI, authentication/authorization, and Java/Spring testing. The focus is **`Sunset` per RFC 8594**, contrasted with **`Deprecation` per RFC 9745**.

You will learn how to emit headers with valid syntax and scope; schedule announce–migrate–sunset–retire; execute cutover, spot remaining dependent clients, and avoid corrupting transactions.

> **`Sunset` signals when a resource is expected to stop responding after a point in time**—it is not an automatic route-kill switch, a cache TTL, or a guarantee that the server will return a specific HTTP code.

## 2. Four Lifecycle Milestones Not to Conflate

~~~mermaid
flowchart LR
    A["Announcement"] --> B["Deprecated"]
    B --> C["Migration window"]
    C --> D["Planned Sunset"]
    D --> E["Actual Retirement"]
~~~

| Milestone | Meaning |
|---|---|
| **Announcement** | Publish v2, contract-change docs, and support schedule |
| **Deprecation** | Discourage new integrations depending on v1; v1 can still run |
| **Sunset** | **Expected** timestamp when v1/resource stops responding |
| **Retirement/EOL** | Operational decision actually shutting off the route/support |

Per **RFC 9745**, deprecation **does not automatically alter resource behavior**. **RFC 8594** treats Sunset as a **hint**, neither guaranteeing the resource stays alive until that timestamp nor guaranteeing immediate shutdown at that exact moment. Support end dates, write cutoffs, route removal, and **data retention** can differ; document each explicitly rather than lumping everything under "EOL."

## 3. `Sunset` per RFC 8594: Syntax, Meaning, and Limits

`Sunset` is a **response header field** whose value is an **HTTP-date**:

~~~http
GET /api/v1/orders/913 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://developer.example.test/migrations/v1-to-v2>; rel="sunset"; type="text/html"

{"id":"913","status":"PAID"}
~~~

In this example, v1 **is expected to become unavailable starting 00:00:00 UTC on January 1, 2028**. The `Sunset` header uses **HTTP-date**, not ISO 8601 or Unix timestamps:

| Value | Valid for `Sunset`? | Reason |
|---|---|---|
| `Sat, 01 Jan 2028 00:00:00 GMT` | **Yes** | HTTP-date with explicit GMT/UTC |
| `2028-01-01T00:00:00Z` | **No** | ISO 8601 is not valid Sunset syntax |
| `@1830297600` | **No** | Structured Field Date, not HTTP-date |
| `2028-01-01` | **No** | Missing time and HTTP-date syntax |

RFC 8594 recommends setting Sunset timestamps **in the future**. When a client sees a Sunset date in the past, the safe interpretation is that the resource **may become unavailable at any moment**, rather than assuming the server has already shut down.

### `Sunset` Is Metadata Only; It Changes No Other Contract Rules

- Does not make **GET/POST/PATCH** requests fail automatically.
- Does not change **media types**, JSON schemas, or the semantics of HTTP 200/201/204.
- Does not force clients to switch to v2 automatically.
- Does not set `Cache-Control`, TTL, CORS, or disable a route in Spring or a gateway.
- Does not imply every URI sharing `/api/v1/` will stop unless the API explicitly publishes that scope.

### What Does the `sunset` Link Relation Provide?

**RFC 8594** registers the **`sunset`** link relation to point toward **retirement policy** and migration documentation:

~~~http
Link: <https://developer.example.test/migrations/v1-to-v2>; rel="sunset"; type="text/html"
~~~

The `Link` URI typically leads to a guide listing cutover dates, affected endpoints, v1→v2 mappings, and support contacts; it is **not a replacement endpoint for the resource**. Never automatically POST to the documentation URL.

## 4. `Deprecation` per RFC 9745: Knowing When Not to Add New Dependencies

Many teams previously used custom headers like `X-Deprecated: true`. **RFC 9745 (2025)** standardizes the `Deprecation` response header. Its value is a **Structured Field Date**, formatted as **`@<Unix-seconds>`**:

~~~http
Deprecation: @1798761600
~~~

This value equals **2027-01-01 00:00:00 UTC**. It indicates **when deprecation takes effect** (past or future), **not when the server stops serving responses**.

A response carrying both headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://developer.example.test/deprecations/v1>; rel="deprecation"; type="text/html"
Link: <https://developer.example.test/migrations/v1-to-v2>; rel="sunset"; type="text/html"

{"id":"913","status":"PAID"}
~~~

**How to read it:** v1 is deprecated as of **2027-01-01**, with planned sunset on **2028-01-01**. Per RFC 9745, when emitting both `Deprecation` and `Sunset`, **the Sunset timestamp MUST NOT precede Deprecation**. Because the two headers use different formats, testing tools must parse each per its own standard.

| Criterion | `Deprecation` | `Sunset` |
|---|---|---|
| Standard | RFC 9745 | RFC 8594 |
| Data format | Structured Field Date, e.g., `@1798761600` | HTTP-date, e.g., `Sat, 01 Jan 2028 00:00:00 GMT` |
| Meaning | Resource will be / has been deprecated | Resource is expected to stop responding |
| Alters runtime behavior? | **No** | **No** |
| Companion link relation | `rel="deprecation"` | `rel="sunset"` |
| Documentation purpose | Deprecation reason, replacement, policy | Retirement schedule, scope, and migration |

`Link rel="deprecation"` may provide **policy documentation even prior to the deprecation date**. Publishing that link **does not mean the resource is already deprecated** if the schedule/conditions state a future date.

**Do not** write `Deprecation: true` or `Deprecation: Fri, 01 Jan 2027 ... GMT` if aiming for RFC 9745 compliance. Likewise, never write `Sunset: @1830297600`: the two specs use distinct date syntaxes.

## 5. Scope: Sunsetting One Resource Does Not Cover All of v1 Automatically

By default, `Sunset`/`Deprecation` apply to **the resource identified by the response**. An API may define a wider scope if **explicitly published**:

- **By route:** only `/api/v1/reports` is retiring.
- **By group:** all methods under `/api/v1/orders/**`.
- **By version:** all resources listed in the v1 policy share a retirement schedule.

A header on `GET /api/v1` **does not automatically schedule every child URI**. Clients unaware of custom scoping rules interpret the header strictly for the current resource.

In practice, verify **GET/POST/PATCH/DELETE**, 200/201/204 responses, and **errors from security filters/gateways**; check across regions/representations and avoid leaking v1 dates onto v2. Never confuse an API **version Sunset** with the expiration of a token, profile, or user resource.

## 6. Illustrative Retirement Schedule and Migration Docs

A sample roadmap announced on **December 15, 2026** (illustrative, not an RFC-mandated timeline):

| UTC Milestone | Action |
|---|---|
| **2026-12-15** | Announce v2, changelog, and migration guide |
| **2027-01-01** | Deprecation begins; emit `Deprecation: @1798761600` |
| **2027-03-01** | Measure v1 clients, contact partners, support SDK upgrades |
| **2027-07-01** | Contract tests, canaries, and review of critical clients |
| **2027-11-01** | Final notice; confirm go/no-go plan |
| **2028-01-01 00:00 UTC** | Planned Sunset; **retire via policy/gateway decision** |
| **Afterward** | Monitor v1 errors, support reconciliation, archive docs |

You can emit a **future Deprecation date alongside Sunset** so clients can plan ahead. Notice periods must factor in **mobile release cycles, slow-moving partners, SLA obligations, and breaking-change complexity**.

At minimum, a migration guide must specify **route/method/version scope; v1→v2 mappings (URI, payload, enums, errors/statuses, pagination); OAuth scopes and secret rotation; retry/idempotency; SDK/sandbox; support/sunset dates; owner and support channels**. A bare "v1 will be removed" notice with no dates or migration path is inadequate.

## 7. Migrating v1 to v2: Changing the URI Is Not the Whole Migration

Compare a v1 and v2 contract:

~~~http
GET /api/v1/orders/913 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT

{"id":"913","total":150000,"status":"PAID"}
~~~

~~~http
GET /api/v2/orders/913 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "913",
  "total": {"amountMinor": 150000, "currency": "VND"},
  "state": "PAID"
}
~~~

If a client merely replaces `/v1/` with `/v2/` while still reading `total` at root, the migration **will break**. Also verify:

| Dimension | Migration questions |
|---|---|
| **Resource/URI** | Do resource IDs stay identical? Do link relations, `Location`, or URI templates change? |
| **HTTP method** | Do POST/PUT/PATCH keep the same effect? Does any switch to an async `202` job? |
| **Payload** | How do requiredness/nullability, enums, money/timezone/decimal semantics change? |
| **Pagination** | Offset to cursor? How do clients handle `next` links and final pages? |
| **Caching** | Do cache keys, ETag, `Last-Modified`, and `Vary` stay intact? |
| **Error contract** | Do 400/409/412/422/429 and Problem Details differ? |
| **Security** | Did OAuth scopes, resource authorization, or token audience change? |
| **Retry** | Is `Idempotency-Key` scoped per version? Can v1 and v2 writes execute twice? |

**Never automatically redirect all v1 POSTs to v2** without proving method, body, permissions, and idempotency compatibility. HTTP 301/302 historically caused some clients to change methods in certain cases; 307/308 preserve the method, yet **cannot** make request bodies, tokens, v2 schemas, or business semantics compatible. Cross-origin redirects also risk leaking credentials. Side-effecting operations should normally **update clients to the new contract** rather than relying on transparent redirects.

## 8. Actual Retirement: 410, 404, or Another Error?

Once an organization **decides to retire** v1, the gateway/server must implement explicit behavior; `Sunset` alone will not do it. One option when a URI **is known to have existed and is permanently unavailable** is **410 Gone**:

~~~http
GET /api/v1/orders/913 HTTP/1.1
Host: api.example.test

HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store
Link: <https://developer.example.test/migrations/v1-to-v2>; rel="sunset"; type="text/html"

{
  "type": "https://api.example.test/problems/api-version-retired",
  "title": "API version retired",
  "status": 410,
  "detail": "Version v1 has been retired. Please migrate to the v2 contract.",
  "code": "API_VERSION_RETIRED"
}
~~~

**410** fits when the server knows the URI is no longer available and the condition is likely permanent. **404 Not Found** may be preferable if the server drops knowledge of old resources or avoids disclosing existence; align with security policy. **503** indicates temporary unavailability and is not a permanent sunset equivalent. **426 Upgrade Required** pertains to HTTP transport protocol upgrades, **not a default code for forcing JSON API clients from v1 to v2**.

After retirement, do not arbitrarily purge databases or block **lawful accounting/reconciliation queries**: data retention, audit access, exports, legal holds, and privacy policies follow their own lifecycles.

### Distinguish Cutover/Rollback from Sunset Notices

During migration, you can canary cohort by cohort, migrate reads before writes, run both APIs concurrently within limits, and roll back on errors. However, once **side effects occur on v2** (payments, refunds, events), rolling back code or routes **does not undo** those side effects. Plan business reconciliation and ID/idempotency mapping prior to cutover.

## 9. Spring Boot 3: Attaching Headers Strictly to v1 Scope

One implementation is a **Servlet Filter** attaching metadata to `/api/v1` and `/api/v1/**` responses. This example fits **Spring Boot 3 / Jakarta Servlet** and assumes a uniform v1 policy:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class V1LifecycleHeadersFilter extends OncePerRequestFilter {
    private static final Instant DEPRECATION =
            Instant.parse("2027-01-01T00:00:00Z");
    private static final Instant SUNSET =
            Instant.parse("2028-01-01T00:00:00Z");
    // IMF-fixdate requires two-digit dd (RFC 9110).
    private static final DateTimeFormatter HTTP_DATE =
            DateTimeFormatter.ofPattern(
                    "EEE, dd MMM yyyy HH:mm:ss 'GMT'", Locale.US)
                    .withZone(ZoneOffset.UTC);

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getServletPath();
        return !(path.equals("/api/v1") || path.startsWith("/api/v1/"));
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // RFC 9745: Structured Field Date = @ + Unix epoch seconds.
        response.setHeader("Deprecation",
                "@" + DEPRECATION.getEpochSecond());

        // RFC 8594: HTTP-date in GMT.
        response.setHeader("Sunset",
                HTTP_DATE.format(SUNSET));

        response.addHeader("Link",
                "<https://developer.example.test/deprecations/v1>"
                + "; rel=\"deprecation\"; type=\"text/html\"");
        response.addHeader("Link",
                "<https://developer.example.test/migrations/v1-to-v2>"
                + "; rel=\"sunset\"; type=\"text/html\"");

        chain.doFilter(request, response);
    }
}
~~~

**Production caveats to keep in mind:**

1. The filter only **adds metadata**; it **does not retire** `/api/v1/**`. Changing routes/gateways to return 410/404 must be a separate deployment decision.
2. Hardcoded dates in code are for learning only. Production systems should use **reviewed configuration**, validate `sunset >= deprecation`, and keep nodes/regions in sync.
   Note that Java's `DateTimeFormatter.RFC_1123_DATE_TIME` can output **single-digit** day numbers; this example uses an IMF-fixdate formatter with `dd` to produce `Sat, 01 Jan ... GMT`.
3. `request.getServletPath()` suits apps mapped by servlet path; with **context paths, gateway rewrites, or forward/error dispatches**, test actual public routes and security/gateway responses.
4. A `@Component` filter registers on the servlet chain, yet a **401/403 from a security filter** or a gateway error response may bypass or overwrite headers depending on filter ordering. Verify via real integration tests—never claim all errors carry the headers solely from this snippet.
5. Using `addHeader("Link", ...)` preserves multiple relations, but if a proxy already adds `Link`, verify you do not emit duplicates or conflicts. Never overwrite cache or security headers unintentionally.

### CORS When Frontends Need to Read Headers

For cross-origin browser JavaScript needing lifecycle headers, the server may need:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Deprecation, Sunset, Link
Vary: Origin
~~~

Apply proper **allowed-origins/credentials** policies; CORS does not replace authorization and must not expose personal responses to arbitrary origins. If responses also vary by `Accept` or `Accept-Language`, `Vary` must reflect them accurately per cache semantics.

## 10. Cache/CDN and Notice Reliability

`Sunset` is **not `Expires`, `Cache-Control: max-age`, or a validator**. It describes only **availability lifecycle**. A response with:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "orders-913-v6"
Sunset: Sat, 01 Jan 2028 00:00:00 GMT

{"id":"913","status":"PAID"}
~~~

Caches can still reuse the response based on **freshness** under HTTP caching rules. Adding Sunset **does not change TTL**. When a Sunset date is updated, caches holding stale responses may continue serving the **old schedule** until revalidation or invalidation occurs.

Therefore:

- Choose TTLs based on **business data and schedule-change frequency**; shorten TTL or purge caches when updating dates if fast propagation is needed.
- Ensure **CDNs, gateways, WAFs, and reverse proxies** do not strip `Sunset`, `Deprecation`, or `Link`.
- If representations vary by `Accept`/`Accept-Language`/`Origin`, maintain accurate `Vary` headers to prevent mix-ups.
- For private responses, apply `private` or `no-store` per data classification—**never use Sunset to determine cache privacy**.
- When an endpoint retires, ensure gateway 410/404 responses are not cached under conditions that break a rollback.

Keep `Date`/UTC, system clocks, and regional schedules synchronized. Never format `Sunset` from a local timezone without converting to GMT; a shift of a few hours can break partner batch jobs.

## 11. OpenAPI: `deprecated: true` Does Not Replace Sunset

OpenAPI provides **`deprecated: true`** on an **Operation Object** to document that an operation should not be used for new integrations:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders/{orderId}:
    get:
      operationId: getLegacyOrder
      deprecated: true
      summary: Read order via v1 (retiring soon)
      description: >
        Migrate to GET /api/v2/orders/{orderId}.
        Deprecated since 2027-01-01T00:00:00Z,
        planned Sunset 2028-01-01T00:00:00Z.
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: v1 order
          headers:
            Deprecation:
              description: RFC 9745 Structured Field Date
              schema: {type: string}
              example: '@1798761600'
            Sunset:
              description: RFC 8594 HTTP-date
              schema: {type: string}
              example: 'Sat, 01 Jan 2028 00:00:00 GMT'
            Link:
              description: rel=deprecation and rel=sunset
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: {type: string}
                  status: {type: string}
        '410':
          description: v1 URI no longer available after retirement
          content:
            application/problem+json:
              schema:
                type: object
~~~

**OpenAPI limitations:**

- `deprecated: true` **carries no standardized API-wide Sunset date**.
- Header definitions on a response document **what may appear**; they do not cause the runtime to emit headers.
- A multi-operation v1 must keep its **scope, dates, and legacy schemas** accurate; never overwrite v1 docs with v2 schemas just to reduce files.
- If the gateway also emits headers on 401/403/404 errors, document them on those responses rather than listing them only under 200.
- Organizations may use **vendor extensions** for internal tooling, but extensions do not replace RFC 8594/9745.

During API evolution, pipelines should **diff OpenAPI v1/v2** to detect breaking changes in methods, paths, schemas, statuses, validation, and security, and align migration guides/SDKs accordingly.

## 12. Security and Governance of Retirement Schedules

- **Auth stays intact despite deprecation:** v1 must continue enforcing bearer tokens, tenants, object-level authorization, rate limits, and auditing until retirement.
- **Migration links:** use HTTPS and trusted domains; clients must never send `Authorization`, payment details, or tokens to unknown URLs.
- **Private responses:** headers can expose lifecycle metadata about sensitive objects; choose scoping carefully.
- **Redirecting unsafe methods:** redirecting POST across hosts or schemas risks leaking credentials or duplicating side effects; never auto-follow without allowlists and idempotency.
- **Schedule configuration:** manage via change review, auditing, and synchronized rollouts across gateways, apps, docs, caches, and regions.
- **Retirement:** still respect privacy/BOLA; 410/404 must not leak the existence of another tenant's resources.

If a critical vulnerability is discovered, retirement may have to occur ahead of Sunset, since the header does not guarantee absolute availability. Treat that as an **incident/exception requiring communication**, never as license to shorten published schedules arbitrarily.

## 13. Spring/HTTP Testing and Pre-Cutover Pipeline

Testing aims not just to confirm headers exist, but to verify **syntax, scope, timestamps, and post-retirement behavior**.

### MockMvc: v1 Has Sunset, v2 Does Not Inherit v1's Schedule

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiLifecycleHeadersTest {
    @Autowired MockMvc mvc;

    @Test
    void v1AdvertisesDatesAndLinks() throws Exception {
        // Fixture: v1 endpoint and authorized principal.
        mvc.perform(get("/api/v1/orders/913"))
           .andExpect(status().isOk())
           .andExpect(header().string("Deprecation", "@1798761600"))
           .andExpect(header().string(
                   "Sunset", "Sat, 01 Jan 2028 00:00:00 GMT"))
           .andExpect(header().stringValues("Link",
                   "<https://developer.example.test/deprecations/v1>"
                   + "; rel=\"deprecation\"; type=\"text/html\"",
                   "<https://developer.example.test/migrations/v1-to-v2>"
                   + "; rel=\"sunset\"; type=\"text/html\""));
    }

    @Test
    void v2DoesNotInheritV1Sunset() throws Exception {
        mvc.perform(get("/api/v2/orders/913"))
           .andExpect(status().isOk())
           .andExpect(header().doesNotExist("Sunset"))
           .andExpect(header().doesNotExist("Deprecation"));
    }
}
~~~

This test is an **illustrative skeleton** needing controllers, fixtures, authentication, and real filter ordering; it has not been executed as-is. `header().stringValues("Link", ...)` assumes the filter emits **two header field values** as observed by MockMvc; proxies may fold them into a single comma-separated header per HTTP, so gateway tests should **parse the `Link` header syntactically** rather than matching raw header bytes.

### Recommended Test Matrix

| Case | Invariant to prove |
|---|---|
| **RFC syntax** | `Sunset` parses as HTTP-date; `Deprecation` parses as Structured Field Date |
| **Ordering** | Sunset is not earlier than Deprecation; invalid config fails deployment/check |
| **Resource scope** | v1 routes carry metadata; v2 is never mis-tagged |
| **Methods/statuses** | GET/POST/PATCH/DELETE and 200/201/204/4xx handled per policy |
| **Gateway/WAF** | Headers not stripped; dates and links match across regions |
| **Caching** | Date/policy changes propagate after purge or TTL expiration |
| **CORS** | Frontend origin is permitted to read Deprecation/Sunset/Link |
| **Authorization** | 401/403 and object-level access are never bypassed by the filter |
| **Before Sunset** | v1 continues honoring its contract during the support window |
| **After retirement** | 410/404 applied to target routes; v2, health, and docs unaffected |
| **Unsafe migration** | Retrying POST with an idempotency key does not duplicate effects during overlap |
| **OpenAPI drift** | `deprecated: true`, documented dates, and response headers match runtime |

Use **clock injection** in retirement-gating code to test **before/after** milestones without shifting CI machine clocks. Never `Thread.sleep` until January 1, 2028. Because the filter above only writes metadata, testing 410 requires a separate **router/gateway policy** in the test environment.

## 14. Measuring Adoption and Making the Go/No-Go Decision

Do not look solely at calendar dates. Prior to cutover, measure:

| Metric | Meaning |
|---|---|
| **v1/v2 requests by route/method/region** | Which flows have not migrated? |
| **Client/partner/SDK versions still on v1** | Who needs outreach; who has long release cycles? |
| **v1 POST/PATCH/DELETE and transaction volume** | Are sensitive side effects still running? |
| **4xx/5xx, latency, security failures on v2** | Is migration stable enough? |
| **Post-retire: v1 410/404 and support tickets** | Was any client left behind? |

Never use raw access tokens, idempotency keys, or user IDs as metric labels. Partner identifiers used for migration outreach require appropriate access control and auditing.

**Go/no-go:** API owner, SRE, security, and customer support jointly verify OpenAPI/SDK/sandbox readiness, unmigrated consumer counts, canary/rollback tests, data retention needs, and rollout halt thresholds. If postponing Sunset, synchronize **headers + policy + docs + OpenAPI + gateway/CDN** and notify clients again.

## 15. Exercise: Retiring Payments API v1

Suppose `POST /api/v1/payments` and `POST /api/v2/payments` have different payloads: v1 uses decimal `amount`, v2 uses integer `amountMinor` and a new OAuth scope. Three partners still call v1, and one partner releases app updates only twice a year. The team announces **Deprecation 2027-01-01**, **Sunset 2028-01-01 UTC**, yet has only added `deprecated: true` to OpenAPI v1.

**Questions:** (1) Write standard headers and links; (2) explain why OpenAPI alone is insufficient; (3) list five essential migration-guide items; (4) does Sunset automatically return 410; (5) state the risks of redirecting POST; (6) propose tests and metrics.

### Suggested Answers

**1.** 
~~~http
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://developer.example.test/migrations/payments-v1-to-v2>; rel="sunset"; type="text/html"
~~~

You can also add `Link rel="deprecation"`. **2.** `deprecated: true` is OAS metadata—it emits no headers, defines no dates, and does not shut down routes. **3.** Must include money/conversion schemas, OAuth scopes, status/Problem Details, ID mapping, idempotency/reconciliation, dates, and partner support. **4.** No: the organization must explicitly implement **410 Gone/404 per policy** upon deciding to retire. **5.** Redirects do not translate schemas or scopes, can leak tokens, and risk double charges on timeouts/retries. **6.** Test syntax/dates, v1/v2 scoping, 401/403, retirement behavior, POST idempotency, and CDN; measure requests by client/version, unsafe operations, adoption, 410 rates, and payment mismatches.

## 16. Anti-Patterns and Implementation Checklist

| Anti-pattern | Correct fix |
|---|---|
| `Sunset: 2028-01-01`, `Deprecation: true` | Use HTTP-date for Sunset, Structured Field Date `@...` for Deprecation |
| Sunset earlier than Deprecation | Validate ordering per RFC 9745 before deployment |
| Treating Sunset as a route kill switch | Separate notice headers from retirement policy/gateway routing |
| Tagging only GET 200, ignoring errors | Test all methods/statuses, security filters, and gateways |
| Setting only `deprecated: true` | Add HTTP headers, policies, and migration guides |
| Redirecting v1 POST to v2 | Migrate clients per contract; protect credentials and idempotency |
| Delaying schedule while CDN holds old headers | Synchronize notices and purge/revalidate caches |
| Disabling routes without knowing active clients | Track metrics, owners, and run go/no-go |
| Deleting business data at retirement time | Keep data retention and audit lifecycles separate |

**Checklist:**

- [ ] Clear version/route/method scope; `Sunset` and `Deprecation` use valid formats and ordering.
- [ ] `Link` `rel="sunset"`/`rel="deprecation"` point to owned HTTPS documentation.
- [ ] Dates defined for announcement, deprecation, final notice, sunset, retirement, and extension policy.
- [ ] Migration guide covers URIs/schemas, auth, retry/idempotency, error contracts, and SDK/sandbox.
- [ ] Tested Spring/gateway, HTTP statuses, CORS, CDN, and zero v1/v2 header mixing.
- [ ] 410/404 retirement implemented separately without impacting v2.
- [ ] Monitoring covers v1 consumers, unsafe operations, go/no-go, and post-cutover health.
- [ ] API retirement kept separate from business data retention/deletion.

**Conclusion:** `Sunset` announces when a resource is **expected** to stop responding, while `Deprecation` signals when new dependencies should stop. Safe retirement demands **compliant headers, migration guides, adoption tracking, testing, and transparent operational decisions**—not merely adding a date to HTTP responses.

### Background References

- **RFC 8594:** Sunset HTTP-date, scope, `sunset` link relation.
- **RFC 9745:** Deprecation Structured Field Date, `deprecation` link relation.
- **RFC 9110, RFC 8288, RFC 9457:** HTTP semantics, Web Linking, Problem Details.
- **OpenAPI Specification 3.1 / Spring Framework:** deprecation annotations, implementation, and testing.
