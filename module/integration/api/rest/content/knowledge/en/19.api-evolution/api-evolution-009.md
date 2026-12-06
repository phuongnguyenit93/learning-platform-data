# Detecting Consumers Still Dependent on Legacy Contracts

## 1. Why Does an API Still Have "Users" After Publishing a New Version?

The Orders API team wants to retire **GET /v1/orders** and replace it with **GET /v2/orders**. Docs, SDKs, and internal admin consoles already use v2; dashboards report minimal v1 requests. Yet immediately after turning off v1, a logistics partner stops syncing overnight orders. The partner did not call the API directly from a web app: an old batch job only runs on the last day of each month and still relies on the **customerCode response field**, which was renamed to **customerId**.

This incident shows that **observing zero recent requests does not mean zero consumers remain**. Consumers can be apps, SDKs, legacy mobile clients, scheduled jobs, partners, webhook receivers, or middleware services. A client might also move to the new URI while **still relying on old behavior**: error codes, sort ordering, nullability, pagination, caching, or conditional requests.

The goal of this lesson in module **INTEGRATION_API_REST** is to build **trustworthy evidence before retiring a REST API contract**, combining HTTP traffic, consumer identity, application-layer telemetry, contract testing, and transition plans. It does not cover choosing every versioning strategy; the focus is **finding who still depends on legacy parts, where, how, and what evidence is still missing**.

### After This Lesson, You Will Be Able To

- Define what makes a **consumer genuinely dependent on a legacy contract**, versus merely calling a legacy URI.
- Gather usage evidence across gateways, servers, SDKs, and batch workflows without leaking data.
- Distinguish **request counts**, **distinct consumers**, **response-field dependencies**, and **observability blind spots**.
- Design HTTP and OpenAPI deprecation signals without mistaking them for proof that clients upgraded.
- Instrument safe telemetry in Java/Spring, write contract/integration tests, and use metrics to drive retirement decisions.

## 2. What Forms Can "Legacy Contract Dependency" Take?

A **consumer** is software or an organization calling the API to complete a task. A **contract** covers URIs, HTTP methods, media types, request/response schemas, status codes, headers, and application semantics that the API published or stably established.

| Dependency form | Example | Detectable from access logs alone? |
|---|---|---|
| **URI/version** | GET /v1/orders, Accept: application/vnd.shop.v1+json | **Usually yes**, when method, route, and allowed headers are logged |
| **Request field/parameter** | ?page=3 instead of cursor; JSON containing legacyCustomerCode | **Possibly**, when parsers record field presence or contract branch |
| **Response field** | Client still reads customerCode or expects totalPages | **Uncertain**: server knows it sent the field, not whether the client uses it |
| **HTTP status/header** | Client only handles 200, fails on 202 or 304; relies on X-Next-Page | **Insufficient** from request observation alone |
| **Behavioral semantics** | Expects default GET sort or 404 on empty sets | **Requires tests/telemetry** plus consumer outreach |
| **Background/external jobs** | Offline mobile sync, month-end cron, webhook callbacks | **Easily missed** in short measurement windows |

### 2.1. Distinguishing "Using" from "Needing"

An SDK might call **/v1/orders** by default configuration even though the consumer never reads the field slated for removal; that is **legacy route usage** without proving dependency on **every detail** of the v1 response. Conversely, a consumer calling **/v2/orders** while still reading **legacyCustomerCode** kept for compatibility **still depends on legacy semantics**.

Therefore, maintain a list of **contract elements to retire**, such as:

1. Remove route **GET /v1/orders**.
2. Remove compatibility query parameter **page**.
3. Remove property **customerCode** from the v2 representation.
4. Migrate custom error codes to **application/problem+json**.

Each item needs its **own detection signal** and retirement criteria. Never use one blanket threshold like "v1 requests under 1%" to justify dropping every legacy field.

## 3. Select Evidence, Not Just Massive Logs

### 3.1. Four Tiers of Evidence

| Source | What it tells you | What it cannot prove alone |
|---|---|---|
| **Gateway/access logs** | Who calls which route/method/version, frequency, status/latency | Whether the client actually reads a legacy property in the body |
| **Server field telemetry** | Whether requests include legacy params/fields or hit compatibility branches | Whether clients read a property **appearing only in responses** |
| **SDK/client instrumentation** | SDK/app version, which features read/parse fields, migration flags | Coverage of custom-built or offline clients |
| **Consumer-owned contract tests/partner confirmation** | Which integration workflows depend on schemas/statuses/behaviors; upgrade timeline | Guarantees no unregistered hidden client exists |

Combine multiple sources into **triangulated evidence**: server telemetry for live traffic, app/SDK signals for read-side dependencies, and direct confirmation from consumer owners. Never rely solely on a verbal "we upgraded" without observing test transactions on v2.

### 3.2. Which Fields Should Telemetry Record?

A legacy-route usage event might look like:

~~~json
{
  "event": "api.legacy_contract_used",
  "contract": "orders-v1",
  "route": "GET /v1/orders",
  "consumerId": "registered-client-27",
  "tenantScope": "tenant-group-3",
  "detectedSignals": ["legacy_route", "page_parameter"],
  "statusCode": 200,
  "timestamp": "2026-11-18T09:00:00Z",
  "correlationId": "c4e5b0d8-8eb6-4a2b-9181-1eb91065c319"
}
~~~

This is an **illustrative** event. **consumerId** must come from trusted registration/authentication data and be protected under privacy policies. If one-way hashing is used for analytics, apply secret keys and access controls; never put detailed identities into metric labels. Use **route templates** such as **/orders/{id}** rather than paths with raw IDs. Avoid storing **Authorization**, Cookies, full bodies, PII-bearing query strings, tokens, or order contents.

### 3.3. Not Every Request Passes Through the Same Point

~~~mermaid
flowchart LR
    WEB[Web/Mobile SDK] --> GW[API Gateway]
    PARTNER[Partner / cron] --> GW
    LEGACY[Internal batch / service] --> API[REST API]
    GW --> API
    API --> DATA[(Orders DB)]
    GW -. route/status metrics .-> OBS[(Observability)]
    API -. field/branch events .-> OBS
    WEB -. opt-in client telemetry .-> OBS
    PARTNER -. owner confirmation .-> INV[(Consumer inventory)]
    OBS --> INV
~~~

If internal services call the origin directly, CDN logs **miss part of the traffic**. If CDNs serve cached responses, application logs **miss cache hits**. If clients stay offline, a 7-day window misses the next sync. Map **all actual traffic paths**—including staging, batch, and partners—before interpreting metrics.

## 4. Building an Actionable Consumer Inventory

A table used for migration planning:

| Consumer | Trusted identity | Legacy contract still used | Last seen | Cadence | Owner / status |
|---|---|---|---|---|---|
| Web Shop | OAuth client web-shop | /v1/orders, page | 2026-11-18 | Daily | Web team, migrating |
| Mobile 4.x | app build + client registration | customerCode response | 2026-11-17 | Offline, irregular | Mobile, legacy builds active |
| Logistics Batch | service principal logistics-batch | /v1/orders | 2026-10-31 | Month-end | Partner, v2 test scheduled |
| Unknown Client | Unidentified | /v1/orders | 2026-11-01 | Unknown | Needs investigation |

**User-Agent** and **X-Client-Version** help group cooperative clients, yet are **self-reported** and insufficient to prove identity. Prioritize **registered OAuth client_id / service principal / mTLS identity** first, then reported app versions, request metadata, or partner contacts. One token can represent many users/devices; **`client_id` does not equate to a single user**.

Additional inventory fields to maintain: target version, traffic over time, contract-element dependencies, owner/contact, release schedule, agreed deadlines, contract-test status, exceptions, and risk level.

### 4.1. Never Equate "Not Observed" with "Does Not Exist"

A traffic graph dropping to 0 can result from:

- Offline devices, or monthly/quarterly batch jobs.
- Gateway sampling changes, routing shifts, or broken log pipelines.
- Cached responses served at the CDN without reaching origin.
- A new client sharing credentials and blending into another client's traffic.
- Transactions triggered only by rare events, incidents, or emergency workflows.

Define **observation windows aligned with usage cadences** and report **coverage**: unidentifiable traffic share, uninstrumented routes, log drop rates, and unowned consumers. Never declare "zero consumers" based solely on "zero requests in 7 days."

## 5. Signaling Deprecation via HTTP and OpenAPI

Consumer discovery should run alongside **clear transition notices**. Partners should never first learn they depended on v1 when the server returns 404.

### 5.1. What Do `Deprecation` and `Sunset` Do?

**Deprecation** per RFC 9745 is an HTTP header indicating that a resource or API context is or will no longer be recommended. Its value is a Structured Field Date representing the deprecation timestamp, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1767225600
Sunset: Fri, 31 Dec 2027 23:59:59 GMT
Link: <https://api.example.test/docs/migrate-orders-v2>; rel="deprecation"
Cache-Control: private, no-store

{"items":[]}
~~~

In this example, **@1767225600** corresponds to **2026-01-01 UTC**; **Sunset** (RFC 8594) states when the resource/context is expected to become unavailable. **Deprecation does not mean the API is off**, and **Sunset does not automatically disable routes**. When emitting them, ensure timestamps, notices, migration guides, and rollout schedules agree.

**Link** with relation **deprecation** points to the migration guide. It can list replacements, v2 request/response examples, and support contacts; never blindly redirect POST/PATCH to new endpoints where semantics, auth, or side effects differ.

### 5.2. Marking Legacy Elements Properly in OpenAPI

~~~yaml
paths:
  /v1/orders:
    get:
      deprecated: true
      summary: List orders v1, retiring soon
      externalDocs:
        description: How to migrate to v2
        url: https://api.example.test/docs/migrate-orders-v2
      responses:
        "200":
          description: Legacy compatibility response
          headers:
            Deprecation:
              description: HTTP Structured Field Date
              schema: {type: string}
            Sunset:
              description: Planned HTTP-date end of support
              schema: {type: string}
            Link:
              description: Link to deprecation documentation
              schema: {type: string}
~~~

**deprecated: true** on the right operation, parameter, or property prompts doc tools and code generators inline. It **does not emit the `Deprecation` HTTP header**, does not contact consumers, and does not prove old SDKs are gone. If only **customerCode** is being removed, mark **that property deprecated** rather than marking all of v2 deprecated.

## 6. Detecting Legacy Request Usage and Limitations on Observing Responses

### 6.1. Legacy Routes and Version Headers

Signals collectible at the gateway/server:

- **Method + route template + API version** such as `GET /v1/orders`, avoiding raw IDs/paths in metrics.
- Versioned media types in **Accept** or **Content-Type** if content negotiation is actually used.
- **Legacy query parameters** such as `page`, `offset`, or `legacySort`, recording whether accepted or rejected.
- **Legacy custom headers** still supported, such as `X-Api-Version`.
- **200/4xx/5xx** status, authenticated client identity, timestamp, and outcome.

If a request sends both legacy and new parameters, define precedence in the contract. Never silently ignore a legacy parameter and count the call as "migrated" merely because it hit a v2 URI.

### 6.2. JSON Requests: Detect at the Decoder or Adapter Boundary

For example, an API previously accepted **customerCode** and now uses **customerId**:

~~~json
{"customerCode":"C-100","amount":250000}
~~~

While maintaining a compatibility adapter, emit a **"legacy field present" event** when the decoder sees `customerCode` before mapping to the new DTO. Never log entire request bodies. Field presence **does not prove valid or used content**: distinguish **present**, **validated**, **converted**, and **rejected**.

In Java, binding straight to a DTO and dropping old fields may hide whether a client sent the deprecated property. Controlled **JsonNode** parsing, a custom deserializer, or an adapter can record telemetry right where the field is read. Avoid building a raw `InputStream` filter inspecting every JSON body that forgets multipart, streaming, encoding, and body-size limits.

### 6.3. Response Fields: Why the Server Cannot Know If Clients Read Them

Server emits:

~~~json
{
  "customerCode": "C-100",
  "customerId": "cust-100"
}
~~~

Access logs only confirm whether the response included the field; HTTP **has no built-in way to know which fields consumers parsed or used**. Detecting response dependencies requires combining:

1. **Consented, purpose-built client/SDK telemetry**: e.g., an event when a deprecated getter is called, without transmitting field values.
2. **Consumer contract tests** owned by partners/clients verifying behavior when the field is removed.
3. **Controlled canary/opt-in releases** watching for schema parsing errors and business regressions, with rollback ready.
4. **Owner outreach** and audits of legacy pipelines/crons outside telemetry reach.

Never conclude "zero remaining `customerCode` dependency" just because incoming requests omit **customerCode**—it is a **response property**, absent from requests.

### 6.4. Behaviors Difficult to Detect via Schema

Consumers can depend on:

- **200 with `[]`** instead of **204**, or stable error **`code`** strings.
- Default record ordering, offset/cursor pagination, or `totalItems` calculation.
- **ETag/If-Match/If-None-Match** and the distinction between **304/412/428**.
- POST retries/idempotency and duplicate request handling.
- Cache lifetimes, **Cache-Control**, or error body structure.

These dependencies require **contract scenarios** and negative tests, not merely OpenAPI diffs assuming schema compatibility equals full semantic compatibility.

## 7. Measuring Usage and Gauging Confidence

### 7.1. Never Use Request Count as a Proxy for Consumer Count

Suppose last week saw **60,000 v1 requests**, all from **one cron job**, while **three other partners** did not run that week. Multiple metrics are useful because each answers a different question:

| Metric | Question answered | Caveat |
|---|---|---|
| **Request volume per legacy contract** | How heavily is the old route/field called? | One client can generate huge volume |
| **Distinct registered consumers** | How many trusted client identities still call? | Shared credentials can hide multiple apps |
| **Last seen + frequency** | When and on what cadence do consumers run? | Insufficient for rare/offline batch jobs |
| **Unknown identity percentage** | How much traffic lacks an identifiable owner? | High share lowers confidence |
| **Coverage of routes/edges** | Which paths lack instrumentation? | Gateways and origins see different traffic |
| **Contract test adoption** | How many consumers proved they run on v2? | Tests must represent real workflows |
| **Error rate on v2 canary** | Does migration cause parse/business errors? | Check both statuses and business outcomes |

### 7.2. An Illustrative Go/No-Go Table

| Group | Signal | Action |
|---|---|---|
| **Migrated** | Zero v1 calls over an appropriate window, v2 tests pass, owner confirmed | Keep monitoring until sunset completes |
| **Still dependent** | Still calling old route/field or field-removal tests fail | Contact owner, set deadline, do not shut down unexpectedly |
| **Unknown** | Shared credentials, missing logs, or long offline intervals | Expand observability, identify owners, defer risky cutover |
| **Cannot migrate yet** | Vendor/hardware constraints block updates | Evaluate exceptions and time-boxed compatibility shims |

Set thresholds by **specific risk** rather than one universal number. On a payment endpoint, "1 rare consumer" can matter more than "1 million successful v2 requests." Reports must distinguish **measured zero** from **unmeasured**.

## 8. Java/Spring: Controlled Telemetry for Legacy Contract Usage

Spring Boot 3 / Spring MVC example using a **HandlerInterceptor** to count requests:

- Calls to **GET /v1/orders** — deprecated route.
- Calls to **GET /orders?page=...** — legacy query parameter still served by a compatibility adapter.

Use only **fixed route templates and bounded-cardinality signal values** to avoid metric cardinality explosions. Limitation of this example: errors rejected by CDNs/gateways or Spring Security filters before reaching MVC **will not appear** in this interceptor.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
final class LegacyContractInterceptor implements HandlerInterceptor {
    private final MeterRegistry meterRegistry;

    LegacyContractInterceptor(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler, Exception exception) {

        Object matched = request.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        if (!(matched instanceof String route)) {
            return;
        }

        // One contract may span multiple compatibility branches.
        if ("GET".equals(request.getMethod())
                && "/v1/orders".equals(route)) {
            count("legacy-route", "GET /v1/orders");
        }

        if ("GET".equals(request.getMethod())
                && "/orders".equals(route)
                && request.getParameterMap().containsKey("page")) {
            count("legacy-page", "GET /orders");
        }
    }

    private void count(String signal, String route) {
        meterRegistry.counter(
            "api.legacy.usage",
            "contract", "orders-v1",
            "signal", signal,
            "route", route
        ).increment();
    }
}
~~~

Registering the interceptor:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class LegacyTelemetryConfig implements WebMvcConfigurer {
    private final LegacyContractInterceptor interceptor;

    LegacyTelemetryConfig(LegacyContractInterceptor interceptor) {
        this.interceptor = interceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(interceptor)
            .addPathPatterns("/v1/orders", "/orders");
    }
}
~~~

**Micrometer counters only measure totals**; they do not yield a per-client inventory. To attribute consumers, the app needs an **access-controlled event/audit stream** recording **verified** registered `client_id`/service principals—never self-asserted headers like `X-Client-ID` as default identity. **Never** put `consumerId`, `tenantId`, tokens, raw URIs, query values, order IDs, or correlation IDs into metric tags due to leakage and cardinality risks.

### 8.1. Recording Legacy Fields Right at the Adapter Boundary

When an endpoint still accepts legacy JSON requests:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

void adaptRequest(JsonNode payload, TrustedClientContext caller) {
    boolean legacyFieldPresent = payload.has("customerCode");

    if (legacyFieldPresent) {
        // Event contains only signal + verified, protected identity,
        // NEVER customerCode or raw payload.
        legacyUsageRecorder.record(
            "orders.customerCode.request", caller.registeredClientId());
    }

    // Validate, authorize, then convert legacy field
    // into the new model per published rules.
}
~~~

**legacyUsageRecorder** and **TrustedClientContext** are hypothetical application abstractions. This snippet uses `has` to detect property presence even when the JSON value is null; separately track **used after validation/conversion** to gauge real dependency. Adapters must reject conflicting field combinations per contract rather than silently preferring old or new fields.

### 8.2. Emitting Deprecation Headers from the Legacy Endpoint

~~~java
import java.time.Instant;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

ResponseEntity<OrderPage> legacyList(OrderPage page) {
    String deprecatedAt = "@" +
        Instant.parse("2026-01-01T00:00:00Z").getEpochSecond();

    return ResponseEntity.ok()
        .header("Deprecation", deprecatedAt)
        .header("Sunset", "Fri, 31 Dec 2027 23:59:59 GMT")
        .header(HttpHeaders.LINK,
            "<https://api.example.test/docs/migrate-orders-v2>;" +
            " rel=\"deprecation\"")
        .cacheControl(CacheControl.noStore())
        .body(page);
}
~~~

This is an **illustrative method**, not a full controller class. Dates, cache policies, and URLs should come from **reviewed versioning configuration** rather than being hardcoded across controllers. If gateways rewrite routes/caches or security filters respond early, tests must verify headers **on the final client-visible response**.

## 9. Testing and Reconciling Metrics Before Turning Off v1

### 9.1. MockMvc for Route and Field Signals

HTTP tests can assert status/headers and counters:

~~~java
// Assumes MockMvc, Orders fixtures, SimpleMeterRegistry,
// and an authorized principal are configured.
mockMvc.perform(get("/v1/orders")
        .with(user("partner-test")))
    .andExpect(status().isOk())
    .andExpect(header().exists("Deprecation"))
    .andExpect(header().exists("Sunset"))
    .andExpect(header().string(
        "Link", org.hamcrest.Matchers.containsString(
            "rel=\"deprecation\"")));

double legacyRouteCount = meterRegistry
    .get("api.legacy.usage")
    .tag("contract", "orders-v1")
    .tag("signal", "legacy-route")
    .tag("route", "GET /v1/orders")
    .counter().count();
assertEquals(1.0, legacyRouteCount);
~~~

In real tests, use a **fresh `MeterRegistry` per fixture/test** or assert deltas rather than asserting `1.0` when prior tests incremented the counter. MockMvc, JUnit, Hamcrest, and Spring Security Test imports are omitted; this is a **snippet inside a test method**, not a standalone Java class.

Also test:

- `GET /orders?page=2` emits `legacy-page`; `GET /orders?cursor=...` does not.
- POST JSON containing `customerCode` triggers adapter telemetry; an identical payload with only `customerId` does not.
- 401/403 rejections from security filters are not counted as **successful v1 consumer usage**.
- Gateways/CDNs preserve Deprecation/Sunset/Link without leaking private responses.

### 9.2. Consumer Contract Tests Provide Crucial Evidence

Not every dependency is measurable server-side. A pragmatic partner contract test can:

1. Point the SDK or HTTP client at **v2**.
2. Remove **customerCode** from response fixtures, keeping only **customerId**.
3. Replace **page/totalPages** with the published **cursor/hasNext** contract.
4. Replay **400/404/409/412** with the new Problem Details format to verify error handling.
5. Run end-to-end **order sync, label creation, and cancellation workflows**, not just JSON parse assertions.
6. Report results tagged by **consumer version + test suite version** for comparison against live traffic.

**Schema diffs catch only part of the risk.** Removing an optional field can still break real clients whose code accesses it. Conversely, adding a field may be fine for tolerant clients yet break parsers configured to reject unknown fields; verify actual behavior.

### 9.3. A QA Matrix Combining Telemetry and Migration

| Test | What to prove |
|---|---|
| v1 client sends request | Usage signal recorded; compatible response returned during support window |
| v2 client sends valid request | Zero legacy signals emitted; v2 response contract honored |
| Legacy field in request | Adapter detects accurately without logging sensitive values |
| Legacy field only in response | Backed by test/SDK evidence, not inferred from server access logs |
| Same route via CDN and direct to origin | Log sources neither undercount nor double-count inexplicably |
| Unauthorized consumer | Leaks neither data nor version/ETag; logged safely |
| v2 canary fails | Rollback works and affected consumers are known |
| Batch consumer outside 7-day window | Periodic test schedule and owner sign-off exist |

## 10. Decision Process for Retiring a Legacy Contract

A controlled migration typically spans five steps:

1. **Scope the retirement:** pinpoint which route, field, status/header, or behavior is ending; note dates and risks.
2. **Measure and identify owners:** enable route/field telemetry, classify client identities, audit coverage, and update the consumer inventory.
3. **Announce and support:** publish Deprecation, Sunset, migration docs, and direct outreach; provide v2 and test fixtures.
4. **Migrate and test under control:** consumers run contract tests on v2, shift live traffic via canary/opt-in, and monitor errors and business outcomes.
5. **Make an evidence-based decision:** review remaining usage, unknown clients, long-cadence batches, exceptions, security posture, and rollback readiness. Retire only once approved criteria pass.

When removing a route causes old clients to keep calling, **410 Gone** communicates intentional removal when the API wishes to disclose it; **404 Not Found** may fit policies avoiding resource disclosure. Never use **426 Upgrade Required** merely to ask JSON API clients to upgrade versions: 426 refers to HTTP transport protocol upgrades, not general v1 retirement.

### 10.1. Case Study: Month-End Sync Failure

The Orders API team observed 30 days: v1 still saw minor traffic, though daily dashboards read near zero. Checking the inventory revealed **logistics-batch** scheduled for **month-end**; fixture testing showed the partner still parsed **customerCode**. The team took three actions:

- Kept v1 alive until the batch completed one full test cycle on v2; agreed on an owner and migration deadline.
- Added contract tests removing `customerCode`, switching to cursor pagination, and validating status/error handlers.
- After canary passed, tracked route usage, **business outcomes** (all orders synced), and rollback readiness—not just 2xx rates.

**Lesson:** request history helps locate consumers; **workflows and contract tests** prove they no longer rely on legacy data.

## 11. Practice Exercise

An Invoices API plans to remove **GET /v1/invoices**, response field **legacyTaxCode**, and query param **page** in favor of cursors. The organization has a web app, an offline mobile app, and a partner running a cron job on the 1st of every month.

**Tasks:** (1) propose two server/gateway telemetry signals and one consumer-side proof; (2) pick trusted client identities and list fields that must never be logged; (3) write Deprecation/Sunset/Link headers for v1 and OpenAPI annotations; (4) design 3 contract tests covering pagination, errors, and `legacyTaxCode`; (5) decide whether v1 can shut down after 14 days with zero requests.

**Hints:** measure **method + route template + version**, `page` presence at the adapter, and verified client identities; response fields require **client tests/SDK telemetry**. Logs must omit tokens, raw invoice payloads, IPs, or sensitive account details. Test **200 `items: []`**, cursor continuation, Problem Details, and fixtures **omitting `legacyTaxCode`**. **Do not turn off v1 solely after 14 days at zero**, because monthly crons and offline mobile clients fall outside that window; obtain owner confirmation, observe a full business cycle, and keep rollback ready.

## 12. Checklist and References

- [ ] Explicit list of **contract elements** slated for removal: routes, parameters, fields, statuses, headers, behaviors.
- [ ] Server/gateway telemetry, coverage audit, unknown-client ratio, and windows covering **batch/offline** cycles.
- [ ] Consumer inventory records **verified identity, owner, last seen, cadence, version, and plan**.
- [ ] Never confuse **request-side legacy field usage** with **consumer reads of response fields**.
- [ ] Deprecation/Sunset and OpenAPI published accurately; migration docs include real HTTP examples.
- [ ] Low-cardinality metric labels; logs/audits and retention protect PII, tokens, and tenant data.
- [ ] Java/Spring instrumentation never alters transactions or availability if telemetry fails.
- [ ] Contract/consumer tests prove v2 works for both **schema and business behavior**.
- [ ] Canary, rollback, go/no-go criteria, and exceptions approved by owners prior to sunset.

References: [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745); [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html); [Spring MVC Interceptors](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/interceptors.html); [Micrometer](https://docs.micrometer.io/micrometer/reference/).

**Remember:** To retire a legacy REST contract safely, identify **the specific consumers and exact contract parts they rely on**, evaluate telemetry blind spots, verify behavior through testing, and decide based on risk. **Observing no requests does not mean no consumers remain.**
