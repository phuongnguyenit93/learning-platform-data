# Deprecation Header and Links to Migration Documentation

A REST API already offers **/v2/orders/{id}**, yet many apps still call **/v1/orders/{id}**. Announcing changes only via email risks mobile clients or partners missing the notice and failing once v1 shuts down.

HTTP can carry lifecycle signals **directly in responses**: **Deprecation** announces when an endpoint is no longer recommended, **Link rel="deprecation"** points to migration guides, and **Sunset** gives the planned end-of-service date. These headers assist communication; they do not replace a migration process.

This lesson belongs to the **API Evolution** chapter of **INTEGRATION_API_REST**, combining HTTP, Java/Spring, OpenAPI, security, and transition testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **deprecated**, **sunset**, **removed**, and compatible vs. breaking changes.
2. Write valid **Deprecation response headers** per **RFC 9745** and documentation links using the **deprecation link relation** per Web Linking.
3. Distinguish the timestamp formats of **Deprecation** and **Sunset** (RFC 8594), along with their operational meaning.
4. Design a migration page covering endpoint/payload/status mapping, permissions, pagination, caching, idempotency, and rollback guidance.
5. Use Spring MVC to emit headers strictly on transitioning resources/operations without attaching them to actively supported APIs.
6. Ensure headers traverse gateways/CDNs/CORS safely without leaking tokens or internal data or breaking legacy clients.
7. Test header emission, migration links, schedule updates, 304/caching behavior, and version cutover scenarios.

## 2. API Lifecycle Signals: Advisory vs. Availability Change

**Deprecation** indicates that a resource or API surface **is or will no longer be recommended for new integrations**. Existing clients **can still be served** during transition. **Sunset** is the timestamp after which the provider expects the resource to **become unavailable**. Actually returning **404, 410, or contract errors** afterward depends on rollout execution—it does not happen automatically just by adding headers.

| State | HTTP signal | How clients should interpret it |
|---|---|---|
| Active, recommended | Deprecation not needed | Use per current contract |
| Scheduled for deprecation | Deprecation with a future timestamp | Plan migration before that date |
| Deprecated, still served | Deprecation with a past timestamp | Stop new integrations; prioritize upgrade |
| Planned retirement | Sunset may be added | Complete migration before retirement date |
| Retired | Returns actual policy status (e.g., 410/404) | Switch to replacement resource |

**Deprecation is not an HTTP error:** v1 GET can still return 200 and v1 POST can still return 201. The header does not alter authorization, validation, or business status codes.

Not every change needs deprecation. Adding optional fields can be compatible; removing required fields, changing types, or altering status/idempotency semantics are typically **breaking changes**.

## 3. Deprecation Header per RFC 9745

### 3.1. Correct Syntax: Structured Field Date

**Deprecation** is an HTTP response header field standardized in **RFC 9745**. Its value is a **Structured Field Date**, written as **@** followed by Unix epoch seconds, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1811808000

{"id":"o-918","totalAmount":359000,"currency":"VND"}
~~~

**@1811808000** represents **2027-06-01T00:00:00Z**, when the resource enters deprecated status; requests can continue succeeding afterward until sunset.

The following values are **invalid under RFC 9745**:

~~~http
Deprecation: true
Deprecation: 2027-06-01
Deprecation: Tue, 01 Jun 2027 00:00:00 GMT
~~~

Deprecation uses **Structured Field Date @epoch** (UTC), not Sunset's HTTP-date or JSON's RFC 3339 string.

### 3.2. Scope and Responses

Under the RFC model, a deprecation signal applies to **the resource in HTTP context**, not automatically declaring the entire **api.example.test** domain dead. Typical scopes:

- Only **/v1/orders/{id}** and the **/v1/orders** collection are replaced: tag that specific resource group.
- Only one business POST operation transitions while GET stays supported: **publish operation scope** clearly in policy and examples; avoid emitting headers that imply the entire API is retiring.
- An entire API version is sunsetting: configure consistently across routes of that version while keeping supported endpoints distinct.

When responses return 304 on conditional GET, caches and clients may need updated headers to observe deprecation. Test **200/304 paths and cached paths**—not just controller output without ETags. For state-changing APIs, also verify headers on relevant **2xx** and error policies so clients receive warnings as expected.

### 3.3. Deprecation Does Not Mean Immediate Removal

Adding:

~~~http
Deprecation: @1811808000
~~~

does not automatically turn every request after June 1, 2027 into 410 Gone. Changing availability still requires routing updates, a sunset plan, partner communications, rollback support, and error monitoring.

If the provider postpones deprecation, update headers, documentation, and changelogs together. **HTTP signals do not override partner SLAs or legal contracts.**

## 4. Link Relation `deprecation`: Delivering Migration Guides in Responses

**Link** is an HTTP header defined by **RFC 8288**. Using the **deprecation** relation, a response can point to a resource describing the policy, changes, and migration steps:

~~~http
HTTP/1.1 200 OK
Deprecation: @1811808000
Link: <https://developers.example.test/migrations/orders-v1-to-v2>; rel="deprecation"; type="text/html"
Content-Type: application/json

{"id":"o-918","totalAmount":359000,"currency":"VND"}
~~~

Clients can look up **Link** with relation `deprecation` and surface the guide instead of displaying an unactionable warning. The link **need not** be the v2 API URL; it is typically a **migration guide**. That page should link onward to v2 OpenAPI specs, SDKs, changelogs, and support contacts.

You can also include the successor relation:

~~~http
Link: <https://developers.example.test/migrations/orders-v1-to-v2>; rel="deprecation"
Link: <https://api.example.test/v2/orders/o-918>; rel="successor-version"
~~~

**successor-version** should point to the v2 order only when **the corresponding resource and permissions actually exist**; never assume 1:1 ID mapping. If unsure, link only to documentation.

### 4.1. Minimum Contents of a Deprecation/Migration Page

The documentation page should answer:

1. **Scope:** which operations/routes/media types/versions are affected; which client types; UTC deprecation and sunset timestamps.
2. **Rationale:** issues with the old approach (e.g., monetary fields lacking explicit units, unclear permissions), plus benefits/caveats of the new one.
3. **Replacement:** corresponding URIs, HTTP methods, schemas, auth scopes, error formats, pagination/caching/idempotency.
4. **Mapping:** field and response mapping tables from v1 → v2; before/after request/response examples and data migration steps.
5. **Compatibility:** dual-read/dual-write if truly required and safe, supported SDK versions, and non-automatic changes.
6. **Testing:** contract tests, staging/sandbox details, how to verify zero remaining v1 traffic, and rollout/cutover criteria.
7. **Support:** owner, bug-report channel, changelog, update schedule, and time-boxed exception process.

Documentation can serve HTML for humans while linking machine-readable OpenAPI/JSON schemas. **Ensure the URL is stable, HTTPS, never 404s**, and remains accessible to legacy integrators. Never host migration docs only on an internal network unreachable by partners.

### 4.2. Pairing Human Documentation with Machine-Readable Contracts

~~~mermaid
flowchart LR
    A["GET /v1/orders/{id}"] --> B["200 + Deprecation + Link"]
    B --> C["Client/SDK detects warning"]
    C --> D["Reads migration guide"]
    D --> E["OpenAPI v2 + examples"]
    E --> F["Upgrades client/tests"]
    F --> G["Calls v2 and monitors errors"]
~~~

**Link rel=deprecation** is a discovery signal for docs; it does not automatically reroute GET/POST to v2 or upgrade SDKs. Treat the header as a **runtime communication channel**, while the migration guide and tests form the **actual transition plan**.

## 5. Sunset: Do Not Confuse with the Deprecation Timestamp

**Sunset** per **RFC 8594** advertises when a resource **is expected to become unavailable**, formatted as an **HTTP-date**, for example:

~~~http
HTTP/1.1 200 OK
Deprecation: @1811808000
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://developers.example.test/migrations/orders-v1-to-v2>; rel="deprecation"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"o-918","totalAmount":359000,"currency":"VND"}
~~~

In this example:

| Milestone | Timestamp | Recommended action |
|---|---|---|
| Plan announced | Before 2027-06-01 | Update docs, notify directly, measure v1 traffic |
| **Deprecation** | **2027-06-01 UTC** | Halt new v1 integrations, move clients to v2 |
| **Planned Sunset** | **2028-01-01 UTC** | Complete cutover, remove v1 dependencies |
| Post-sunset | Per live rollout decision | Monitor official status codes, address leftover traffic |

**Sunset is a forecast of unavailability**, not an automated timer deleting resources. If deadlines shift, headers and the migration page must stay synchronized. Once stopped, return an HTTP status reflecting the real route/resource state; keep docs and retirement notices available through transition.

**Syntax difference:** Deprecation uses **@Unix-seconds**; Sunset uses **HTTP-date**. Never write `Sunset: @1830297600` or `Deprecation: Sat, 01 Jan 2028 00:00:00 GMT`.

### 5.1. Combining HTTP Status Codes Semantically

| HTTP status | True meaning | Relation to deprecation |
|---|---|---|
| **200 OK** | Read request succeeded | Can still emit Deprecation/Link |
| **201 Created** | New resource created | Can emit warnings while v1 POST operates |
| **204 No Content** | Success with no body | Headers can still convey migration info |
| **301/308 redirect** | Redirect address per redirect rules | **Do not auto-use** to replace v1 with v2 when semantics change |
| **404 Not Found** | Resource absent/current representation not found | Do not infer as "deprecated" |
| **410 Gone** | Resource is gone and likely permanently | Suitable when retiring a route/resource per policy; does not replace deprecation headers |

In particular, **308 Permanent Redirect** preserves method and body during redirection yet still **does not resolve** request schema, auth scope, semantic, or idempotency changes. When v2 is breaking, migrate deliberately rather than blindly redirecting v1 POSTs.

## 6. Designing Migration Docs from a Concrete Example

Suppose v1 GET order returns an integer total and currency as two separate fields:

~~~http
GET /v1/orders/o-918 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~json
{
  "id": "o-918",
  "status": "PAID",
  "totalAmount": 359000,
  "currency": "VND"
}
~~~

In v2, the total becomes an object whose field name states **the currency's minor unit** explicitly:

~~~http
GET /v2/orders/o-918 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~json
{
  "id": "o-918",
  "status": "PAID",
  "total": {
    "amountMinor": 359000,
    "currency": "VND"
  }
}
~~~

A strong migration guide does more than say "use `/v2`." It documents **semantics**, for instance:

| Aspect | V1 | V2 | Client changes needed |
|---|---|---|---|
| Detail path | GET /v1/orders/{id} | GET /v2/orders/{id} | Switch entrypoint after verifying permissions/compatibility |
| Total amount | Separate totalAmount and currency | total.amountMinor and total.currency | Update DTOs, parsers, and arithmetic |
| Status | PAID | PAID | Keep status mapping if semantics are unchanged |
| 404/403 | Per v1 contract | Per v2 contract | Do not confuse permission errors with non-existence |
| Collection pagination | page/size | cursor/limit per change example | Follow provided next link/cursor; do not increment page manually |
| Security | Token with orders:read | May require new scopes | Register permissions; never place tokens in URLs |
| Caching | Per v1 policy | Published v2 policy | Do not mix cached responses/ETags across versions |
| Write requests | v1 PUT/POST | Per v2 operation | Verify If-Match and Idempotency-Key; never replay blindly |

Example client mapping code change:

~~~java
// v1: totalAmount is a root-level field.
record OrderV1(String id, String status,
               long totalAmount, String currency) {}

// v2: total is an object with an explicit unit.
record MoneyV2(long amountMinor, String currency) {}
record OrderV2(String id, String status, MoneyV2 total) {}

// Business logic must understand currency/rounding policy.
long payableMinor = orderV2.total().amountMinor();
~~~

Do not assume **359000** represents the same major-unit value across every currency. If v2 changes **units or rounding**, document conversion formulas and boundary-amount tests; renaming fields alone is insufficient.

### 6.1. Content Must Match Real-World Scenarios

An effective transition page can flow as: **"Are you affected?" → "Schedule" → "What must change?" → "Where to test?" → "When does v1 end?"** Address **pagination, ETag/conditional requests, POST idempotency, authorization, and Problem Details errors** wherever they change. Where unchanged, explicitly state **unchanged** so readers do not guess.

Include **realistic HTTP request examples** for v1 and v2, linking to OpenAPI v2 and compatible SDKs. Never embed real API keys, JWTs, or customer data in sample snippets. If multiple migration tracks exist (mobile, partners, internal), use anchors/subsections within one canonical document linked from the header.

### 6.2. Version Transitions Must Never Lose Data

While two versions run concurrently, the backend can share the underlying data store while ensuring:

- **Resource identity** maps accurately; never substitute v1 IDs into v2 if identifiers differ.
- If **dual-write** exists, prevent duplicates and conflicts: a client retry must never create two orders or transactions.
- **Backward compatibility** of schemas and old clients is verified; never delete v1 fields before sunset merely because v2 shipped.
- v2 **authorization** does not broaden beyond v1 due to flawed role mappings, and caches never mix representations across users or versions.

A migration guide is a **transition contract**, not a marketing announcement.

## 7. Rollout Plan: Signal, Measure Migration Readiness, Then Sunset

Sample timeline—not a mandatory schedule:

~~~mermaid
flowchart LR
    A["Publish v2 + guide"] --> B["Emit Deprecation + Link"]
    B --> C["Direct notices + measure v1 traffic"]
    C --> D["Client migration + contract tests"]
    D --> E{"Cutover criteria met?"}
    E -->|No| F["Controlled extension / support"]
    F --> C
    E -->|Yes| G["Sunset v1 per plan"]
    G --> H["Monitor errors and keep docs live"]
~~~

**Preparation phase:** define owner, v1 operation inventory, replacement version, rationale, impact, deadlines, and exception criteria. Have **live v2 running** before asking partners to migrate, complete with sandbox/test data and time for mobile release cycles.

**Notification phase:** emit Deprecation and Link on the right routes, adding Sunset once dates are finalized. Email/portal/changelog key partners directly, since not every client inspects response headers. Build dashboards by **version/operation/consumer** to verify traffic drops.

**Cutover phase:** confirm most traffic migrated and critical clients passed contract tests. For remaining v1 traffic, review account owners, risk, support deadlines, and exceptions; **never treat near-zero request volume as sole proof**.

**Retirement phase:** update routers/services per approved policy, return clear statuses, keep the migration page up for a reasonable window, and track errors on both v1 and v2. Maintain a **rollback plan** in case cutover causes unacceptable disruption.

### 7.1. Metrics Worth Tracking

| Metric | Why it matters |
|---|---|
| v1 requests by route/method/client class | Shows which surfaces still depend on v1 |
| Weekly drop rate of v1 requests | Measures migration momentum |
| Confirmed consumers using v2 | Adds context request counts alone miss |
| v2 4xx/5xx errors and latency | Verifies v2 stability before stopping v1 |
| v1 responses carrying Deprecation/Link | Verifies signal coverage |
| v1 304 and cache-hit ratio | Catches clients missing new warnings due to caching |
| Support tickets, deadline exceptions | Gauges operational and legal risk |

**Consumer IDs** from API keys/accounts aid outreach but must be **minimized and protected**. Never put JWTs, raw API keys, token-bearing URLs, or user IDs into high-cardinality metric labels; measure with pseudonymized identifiers and appropriate access controls. **User-Agent** is unreliable as a sole identifier since clients share or spoof it.

### 7.2. What If Sunset Is Postponed?

Do not update origin headers while forgetting CDNs, OpenAPI specs, changelogs, or customer emails. Update the **UTC date in one shared configuration source**, verify live responses through the gateway, revise the migration guide, and send change notices. If an extension applies only to one partner, clarify **the exception's scope** so others do not assume v1 stays open for everyone.

## 8. Java/Spring: Emitting Headers Strictly on Transitioning Routes

Example using **Spring Boot 3 / Java 17**. Dates reflect an illustrative policy: deprecated starting **2027-06-01 UTC**, planned sunset **2028-01-01 UTC**. Do not tie dates to application startup time; headers are static metadata until policy updates.

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record OrderV1View(String id, String status,
                   long totalAmount, String currency) {}

interface OrdersReadService {
    // Verify tenant, principal, and read permission before returning data.
    OrderV1View findVisibleOrder(String id);
}

@RestController
@RequestMapping("/v1/orders")
class LegacyOrdersController {
    private static final Instant DEPRECATED_AT =
            Instant.parse("2027-06-01T00:00:00Z");
    private static final Instant SUNSET_AT =
            Instant.parse("2028-01-01T00:00:00Z");
    private static final String MIGRATION_GUIDE =
            "https://developers.example.test/migrations/orders-v1-to-v2";

    private final OrdersReadService service;

    LegacyOrdersController(OrdersReadService service) {
        this.service = service;
    }

    @GetMapping(value = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderV1View> get(@PathVariable String id) {
        OrderV1View order = service.findVisibleOrder(id);

        String deprecation = "@" + DEPRECATED_AT.getEpochSecond();
        String sunset = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(SUNSET_AT.atZone(ZoneOffset.UTC));
        String link = "<" + MIGRATION_GUIDE
                + ">; rel=\"deprecation\"; type=\"text/html\"";

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .header("Deprecation", deprecation)
                .header("Sunset", sunset)
                .header(HttpHeaders.LINK, link)
                .cacheControl(CacheControl.noStore())
                .body(order);
    }
}
~~~

Expected result for a successful v1 GET:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1811808000
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://developers.example.test/migrations/orders-v1-to-v2>; rel="deprecation"; type="text/html"
Cache-Control: no-store
~~~

**Why not `@Deprecated`?** Java's **@Deprecated** annotation warns code authors about Java APIs; it **does not automatically add HTTP response headers**. Headers must be emitted via `ResponseEntity`, an appropriate filter/interceptor/advice, or gateway configuration.

**Why `no-store`?** Personal orders may contain sensitive data; in this example, responses must not be stored by HTTP caches. **Public catalogs** can choose different `Cache-Control` settings after weighing stale data, CDN rules, and header rollout timing. Never enable public caching just to make `Deprecation` visible at the edge.

### 8.1. Attaching Headers in Controllers vs. Gateways

- **Controller/response advice:** precise per-operation scoping close to the business contract; ensure error branches and 304s also comply if required by contract.
- **Gateway:** convenient across many routes, yet prone to mis-tagging new routes, missing gateway-generated responses, or overwriting `Link`/`Cache-Control`.
- **Shared policy configuration:** centralize operation lists, deprecation/sunset timestamps, and guide URLs; test consistency across backend, gateway, and docs.

Avoid a global filter adding **Deprecation** to every response simply because the path contains **/api/**. When upstream already emits **Location, Link, or Sunset**, define syntactically valid **append/merge** rules instead of blind overwrites.

The sample code assumes service and security layers exist; **it will not run standalone** without implementations, `SecurityFilterChain`, exception handlers, and test data. Never put live tokens or customer records in migration guides or response-header logs.

## 9. OpenAPI and Client-Inspectable Contracts

OpenAPI declares **Deprecation, Sunset, and Link** under response headers; **deprecated: true** is a static documentation flag, whereas headers deliver runtime signals.

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{id}:
    get:
      deprecated: true
      summary: Read order (migrate to v2)
      description: >
        See https://developers.example.test/migrations/orders-v1-to-v2
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Legacy order representation
          headers:
            Deprecation:
              description: Structured Field Date, RFC 9745
              schema:
                type: string
                example: '@1811808000'
            Sunset:
              description: HTTP-date of planned retirement
              schema:
                type: string
                example: 'Sat, 01 Jan 2028 00:00:00 GMT'
            Link:
              description: Link relation deprecation
              schema:
                type: string
                example: '<https://developers.example.test/migrations/orders-v1-to-v2>; rel="deprecation"'
          content:
            application/json:
              schema:
                type: object
        '404':
          description: Order not found or not disclosed
~~~

OpenAPI **does not automatically inject headers** at runtime, nor does it author migration guides. Once sunset takes effect, update specs to match reality—never keep OpenAPI promising GET 200 when the route returns 410. Even if SDK generators only read **deprecated: true** at build time, runtime headers still benefit older SDK builds that inspect and log them via telemetry.

## 10. Security, CORS, and Caching of Transition Notices

- **HTTPS docs, trusted URLs:** never construct `Link` from user-controlled hosts, headers, or queries without validation; prevent open redirects, header injection, and phishing to fake migration pages.
- **No data leakage:** links normally target generic guides without embedding tokens, sensitive order IDs, emails, or personal error details. If docs are partner-private, enforce access control **on the documentation itself**.
- **Cross-origin browsers:** JavaScript cannot read arbitrary response headers across CORS by default. If a cross-origin frontend needs to read warnings, configure **Access-Control-Expose-Headers: Deprecation, Sunset, Link** in CORS policy alongside strict Origin/credentials policies—never enable uncontrolled wildcards.
- **Cache/CDN:** stale cached responses may lack Deprecation/Link even after origin updates. Plan invalidation/revalidation, ETag/304, `Age`, and TTLs; keep **private/no-store** for personal data.
- **Never weaken permissions during migration:** v2 must still verify tenant/resource ownership. Following a guide link grants no extra permissions; cross-host redirects must never forward API `Authorization` headers.

In particular, when CDNs or API gateways synthesize **304, 429, or 502/503** responses, verify whether lifecycle headers belong on those paths. Never mix sensitive data into **publicly cached deprecation responses** merely to improve visibility.

## 11. Testing Lifecycle Notices

| Scenario | Expected result |
|---|---|
| Successful v1 GET | 200, Deprecation has right timestamp, Link deprecation and Sunset match schedule |
| Corresponding v2 GET | Not marked deprecated while v2 stays active |
| Active v1 write API | Headers match operation; 201/204 business statuses are not turned into errors |
| Conditional GET | 304 and cache updates comply with contract without losing warnings after revalidation |
| Through gateway/CDN | Link and Sunset preserved; timezone/format remain valid |
| Cross-origin client | Browser reads headers under valid CORS; tokens never leak |
| Opening guide page | HTTPS, accurate content, OpenAPI/SDK links intact |
| Client ignores headers | v1 keeps working during support window; legacy JSON unbroken |
| Sunset schedule shifts | Headers, docs, and partner notices updated together |
| After v1 retirement | Route returns approved status; never silently redirects incompatible POSTs |

Illustrative MockMvc test for a success path (requires fixtures, principal, and service stub):

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.containsString;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LegacyOrderDeprecationTest {
    @Autowired MockMvc mvc;

    @Test
    void v1ResponseExposesMigrationContract() throws Exception {
        mvc.perform(get("/v1/orders/o-918"))
            .andExpect(status().isOk())
            .andExpect(header().string("Deprecation", "@1811808000"))
            .andExpect(header().string("Sunset",
                    "Sat, 01 Jan 2028 00:00:00 GMT"))
            .andExpect(header().string("Link",
                    containsString("rel=\"deprecation\"")))
            .andExpect(header().string("Cache-Control",
                    containsString("no-store")));
    }
}
~~~

When Spring Security is enabled, configure an authorized principal or Spring Security test support. **Controller tests do not prove CDN/CORS compliance**: run integration tests across real network layers, especially to catch caches still serving pre-header responses.

## 12. Exercise: Upgrading a Partner Orders API

A platform wants to migrate GET/POST **/v1/orders** to **/v2/orders**. v1 uses **totalAmount**, v2 uses **total.amountMinor**; v2 POST adds a required **Idempotency-Key**. Deprecation date is **2027-06-01**, planned sunset **2028-01-01**. Fifteen partners and three mobile apps still send 18% of traffic to v1.

Tasks: **(1)** write an HTTP v1 response containing Deprecation, Sunset, and Link; **(2)** outline a migration guide covering at least five contract changes; **(3)** propose a measurement and partner outreach plan; **(4)** explain why blindly redirecting v1 POST to v2 fails; **(5)** list at least six test cases including security and caching; **(6)** write go/no-go criteria for sunset day.

**Suggested answers:** emit Deprecation **@1811808000** and HTTP-date Sunset as in section 5; Link points to an HTTPS page detailing field mappings, POST payload/idempotency, authentication, pagination/status/errors, SDK examples, and sandbox access. Measure authorized v1 consumers/routes, alert mobile/partner owners directly, and run live GET/POST tests on v2. **Go** only when key clients confirm, v2 is stable, 4xx/5xx sit within SLO, and rollback is rehearsed; otherwise announce an extension and synchronize headers and docs.

## 13. Checklist and References

- [ ] Deprecation uses **Structured Field Date @epoch**, never HTTP-date.
- [ ] Link uses **rel="deprecation"** pointing to an accessible, accurately scoped HTTPS guide.
- [ ] Sunset uses **HTTP-date**, distinct from deprecation timestamp; UTC schedule and docs stay aligned.
- [ ] Exact routes/operations are tagged; business status codes remain unchanged.
- [ ] Migration guide covers endpoints/schemas, auth, caching, pagination, idempotency, errors, SDKs, and tests.
- [ ] CORS/CDN/cache/304 tested from real clients; zero token or data leaks.
- [ ] v1 traffic dashboard, cutover criteria, rollback plan, and support owner exist.

References: **RFC 9745 — The Deprecation HTTP Response Header Field**, https://www.rfc-editor.org/rfc/rfc9745.html; **RFC 8594 — The Sunset HTTP Header Field**, https://www.rfc-editor.org/rfc/rfc8594.html; **RFC 8288 — Web Linking**, https://www.rfc-editor.org/rfc/rfc8288.html; **RFC 9110 — HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **OpenAPI Specification**, https://spec.openapis.org/oas/latest.html; **Spring MVC ResponseEntity**, https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html.

**Conclusion:** Deprecation tells clients **when a resource is no longer recommended**, Link deprecation helps them find **how to upgrade**, and Sunset announces the **planned unavailability date**. All three signals only deliver value alongside a clear v2 contract, security parity, thorough testing, and a measurable transition plan.
