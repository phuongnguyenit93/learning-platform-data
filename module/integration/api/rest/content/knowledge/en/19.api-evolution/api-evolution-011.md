# Transition Roadmap, Support Lifecycle, and Confirming Version End-of-Life

## 1. Why Shipping API v2 Does Not Mean Transition Is Done

After releasing **/v2/orders**, partners still call **/v1/orders** nightly, legacy mobile builds stay offline for weeks, and cron jobs run only at quarter-end. Deleting v1 as soon as traffic nears zero breaks infrequent callers. Conversely, maintaining legacy code forever drives up costs and security exposure. **API evolution requires a roadmap and proof of completion**, not just shipping a new version.

This lesson belongs to the **API Evolution** chapter of module **INTEGRATION_API_REST**, connecting resources/URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, security, and Java/Spring. Its focus is **transition roadmaps, support tiers, version retirement, and EOL sign-off**.

After this lesson, you will be able to:

- Distinguish **deprecated**, **supported**, **security-only**, **sunset**, **retired**, and **archived**.
- Build a plan with **milestones, owners, forward/rollback gates, and communication channels**.
- Properly apply **Deprecation**, **Sunset**, and **Link** HTTP headers to announce transitions.
- Design v1/v2 adapters, data migrations, permission parity, and bounded rollbacks.
- Combine telemetry, consumer confirmation, contract tests, and runbooks to authorize shutting down v1.
- Confirm end-of-life using **technical evidence + business sign-off**, rather than merely "seeing no traffic."

## 2. Terminology Must Be Aligned Before Announcing

| State / Milestone | Practical meaning | Impact on consumers |
| --- | --- | --- |
| **Active / GA** | Officially released version with full committed support and enhancements. | Open for new integrations per policy. |
| **Deprecated** | Provider advises **against new integrations** and publishes a migration path. | Existing clients should plan migration; keeps running for now. |
| **Feature freeze** | No new features added to the old version; bug/security fixes may continue. | Do not expect new capabilities on v1. |
| **Security-only support** | Only security vulnerabilities or severe defects fixed within published scope. | Requires a clear end date and emergency channel. |
| **Sunset date** | Planned timestamp when the version/resource **stops serving under legacy terms**. | Must complete migration ahead of date and prepare fallbacks. |
| **Retired / disabled** | v1 routing or runtime is turned off; post-retirement responses are enforced. | v1 requests no longer execute business operations. |
| **End of support (EoS)** | Contractual/policy support obligations terminate. | Do not expect provider troubleshooting on the old release. |
| **Archived** | Docs, test evidence, or historical records retained per allowed retention rules. | Does not mean the endpoint remains live. |

**Deprecated is not retired:** endpoints may continue returning 200/201 per contract. **Sunset** signals planned unavailability, while **EoS** ends support obligations and can occur on a different date from technical shutdown. Notices must specify **scope, UTC dates, replacement, guide, support channel, and post-milestone behavior**.

## 3. Lock Down Transition Scope and Baseline

Prior to setting a timeline, establish:

1. **Scope:** only `/v1/orders`, all of `/v1`, or a specific media type?
2. **Changes:** methods, schemas, errors, OAuth scopes, pagination, idempotency, caching, webhooks?
3. **Consumers:** B2B partners, mobile, batch/cron jobs, anonymous integrations?
4. **v2 readiness:** business logic, security, SLOs, data, quotas, docs/SDKs, recovery?
5. **Constraints:** contracts, reconciliation, data retention, resilience, and legal requirements?

Breaking changes also include shifting pagination defaults, turning 404 into an empty 200, or changing idempotency semantics, scopes, `Location`, or timeouts—even if JSON shapes look nearly unchanged.

### 3.1. Minimum Version Profile

~~~text
Version: Orders API v1
Scope: /v1/orders/** (excluding /v1/payments/**)
Replacement: Orders API v2 (/v2/orders/**)
Owner: API Platform + Orders Domain
Customer success: Partner Integrations
Compatibility: v1 maintained until sunset per policy
Security: critical vulnerabilities patched until v1 shutdown
Support: ticketing, incident channel, escalation, and agreed SLAs
Migration guide: https://docs.example.com/migration/orders-v1-v2
Rollback authority: Release lead + Security + Domain owner
~~~

EOL documentation must clearly assign **who decides, who communicates, who approves risk**, and support channels.

## 4. Evidence-Based Consumer Inventory, Not Verbal Promises

Manual lists easily miss scripts, shared credentials, and rare jobs; combine multiple data sources:

| Source | What it captures | Limitations |
| --- | --- | --- |
| **API gateway/access logs** | Version, route template, client credential/app ID, status, volume, last seen. | Sampling or NAT/proxies can obscure callers; User-Agent is untrustworthy. |
| **OAuth client registry / API key registry** | App owners, scopes, partner contacts. | Shared keys do not distinguish individual programs. |
| **Distributed tracing/metrics** | Latency, errors, live v1 call paths, background jobs. | Sampling may miss very infrequent traffic. |
| **Contract/CSM/support systems** | Support commitments and partner upgrade dates. | Can go stale; requires re-verification. |
| **Repos/CI and mobile release matrix** | Clients/libraries calling v1, release schedules. | Cannot see every compiled binary in the wild. |
| **Consumer sign-off** | Who tested/migrated, with success evidence. | Must be reconciled against live telemetry. |

Record **owner, criticality, auth, cadence, version, deadline, v2 test status, and sign-off** per consumer.

Sample tracking record:

~~~yaml
consumer: partner-shipping-app
owner: partner-integrations
criticality: high
currentVersion: v1
targetVersion: v2
lastObservedV1: 2027-06-30T00:20:00Z
migrationTest: passed
productionCutover: scheduled
signoff: pending
~~~

**One week with zero requests does not prove zero consumers**: quarterly batches, offline mobile apps, and retries can arrive later. Match observation windows to **business cycles** and obtain sign-offs from infrequent callers.

### 4.1. Useful Telemetry Without Leaking Personal Data

Track metrics such as:

- **api_requests_total{version, route_template, method, status_family, client_class}**.
- Active consumers on v1 by **issued app/client ID**, not solely IP addresses.
- 4xx/5xx error rates, p95 latency, and request success across both v1 and v2.
- High-risk endpoints: payment POSTs, cancellations, webhooks, exports, side-effecting commands.
- Failures caused by new schemas, auth scopes, idempotency, timeouts, and retries.

Never embed tokens, keys, bodies, or order IDs in metric labels; detailed audit logs must enforce access controls and redaction.

## 5. Sample Roadmap with Milestones and Decision Criteria

Dates below are **illustrative 2027 UTC planning examples**, not a schedule for any real API.

| UTC Date | Milestone | Deliverables / completion criteria |
| --- | --- | --- |
| **2027-01-15** | **v2 GA** | Contracts, docs, SDKs, mocks, migration guide; v2 SLO and security tests pass. |
| **2027-02-15** | **v1 Deprecation notice** | Email/portal/changelog, Deprecation headers; consumer and owner inventory. |
| **2027-04-15** | **Close new v1 onboarding** | New integrations use v2; exceptions require formal approval. |
| **2027-07-15** | **v1 security-only support** | Feature freeze; on-call covers security patches and severe incidents. |
| **2027-09-15** | **Go/no-go review** | Consumer sign-offs, rare-traffic check, EOL test, rollback, and legal review. |
| **2027-10-15** | **v1 Sunset/retirement** | Stop v1 business traffic per runbook; post-cutover monitoring and support. |
| **2027-11-15** | **Confirm EOL completion** | Sign technical/business closeout, close exceptions, archive evidence per policy. |

Between **July 15 and October 15**, v1 still needs a process to patch critical vulnerabilities within committed support scope—never create an "unpatched yet handling sensitive data" gap. If support terms differ from this sample, update the timeline and notify consumers.

### 5.1. Phase 1 — Preparation

Lock down v1 baseline, consumers, owners, schema diffs, and v2 SDK trials; define **SLOs and rollback thresholds**.

### 5.2. Phase 2 — Parallel Run and Migration

Keep v1 faithful to its contract, provide v2/adapters and guides; each consumer tests in staging, verifies permissions and data, then shifts production traffic under monitoring.

### 5.3. Phase 3 — Controlled Support Wind-Down

Close new v1 registrations; maintain critical patching, track **still-active consumers**, and escalate missing sign-offs.

### 5.4. Phase 4 — Decision and Cutover

Conduct the **go/no-go** review. Extensions require a new date, rationale, scope, and owner; if forced to shut down early for security or legal reasons, publish alternative steps.

### 5.5. Phase 5 — Confirming End-of-Life

Post-shutdown, monitor v1 traffic/errors, v2 health, support tickets, and data integrity; sign **EOL completed** only with sufficient evidence.

## 6. HTTP Signals: `Deprecation`, `Sunset`, and `Link`

For resources with published retirement timelines, include metadata directly in v1 responses so consumers and monitoring tools detect it. Two key standards:

- **Deprecation** per **RFC 9745**: date the resource is/was deprecated, formatted as a **Structured Fields Date**, e.g., **@1802649600** for **2027-02-15 00:00:00 UTC**.
- **Sunset** per **RFC 8594**: planned time the resource stops responding, formatted as an **HTTP-date**, e.g., **Fri, 15 Oct 2027 00:00:00 GMT**.

~~~http
GET /v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1802649600
Sunset: Fri, 15 Oct 2027 00:00:00 GMT
Link: <https://docs.example.com/migration/orders-v1-v2>; rel="deprecation"; type="text/html"
Link: <https://docs.example.com/policies/orders-v1-sunset>; rel="sunset"; type="text/html"

{"id":"11111111-1111-4111-8111-111111111111","status":"CREATED"}
~~~

**Design notes:**

1. **Deprecation** and **Sunset** use **different date formats**; never pass an HTTP-date to Deprecation or an `@epoch` to Sunset. Sunset must never be **earlier** than Deprecation.
2. Headers apply to **the resource in the response**. If declaring a broader scope (all of `/v1/orders/**` or all of v1), document that scope explicitly. Never assume a header on one endpoint implies every endpoint.
3. **Link rel="deprecation"** leads to deprecation/migration guidance; **rel="sunset"** leads to retirement policy. Links are not redirects and grant no permissions.
4. **Sunset is an expected date**, not a guarantee clients will receive 200 before or 410 after. Official schedules must also be communicated out-of-band and updated if changed.
5. During deprecation, **existing HTTP 200/201 responses must honor the v1 contract**; never invent status 299 or inject warning errors into JSON bodies just to nudge upgrades.
6. If cross-origin browser JavaScript reads headers, configure CORS **Access-Control-Expose-Headers: Deprecation, Sunset, Link** per origin policy without broadening data access.

For exact semantics: [RFC 9745 – Deprecation](https://www.rfc-editor.org/rfc/rfc9745.html), [RFC 8594 – Sunset](https://www.rfc-editor.org/rfc/rfc8594.html), [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).

### 6.1. Can `410 Gone` Be Used After Retirement?

Yes. When the provider knows a legacy resource/endpoint **is permanently unavailable**, **410 Gone** conveys permanence compared to **404 Not Found**, which may not indicate whether removal is permanent. Choosing **410 vs. 404** also depends on what state the server retains and resource non-disclosure policies. **410 is not mandated by the Sunset RFC.**

~~~http
GET /v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store
Link: <https://docs.example.com/migration/orders-v1-v2>; rel="deprecation"

{
  "type": "https://api.example.com/problems/api-version-retired",
  "title": "API version retired",
  "status": 410,
  "detail": "Orders API v1 has ended; please migrate to v2.",
  "code": "API_VERSION_RETIRED"
}
~~~

**Cache-Control: no-store** here illustrates preventing caches from holding 410s in case of rollback; 410 has specific HTTP caching rules, so never assume caches bypass it automatically. For unauthenticated or forbidden callers, gateways/security may return **401/403/404** first to prevent leaking data or unauthorized metadata.

**Never automatically 301/308 redirect all v1 requests to v2 when contracts break compatibility.** Differing POST/PATCH bodies or idempotency rules can cause unintended side effects on blind redirects; even GETs can shift query or response meanings. Use adapters or verified consumer migrations rather than raw URL redirection.

## 7. Transition Mapping: From v1 Contract to v2

Suppose the new version standardizes monetary values and order statuses:

| Aspect | v1 | v2 | Conversion rule |
| --- | --- | --- | --- |
| URL | **/v1/orders/{id}** | **/v2/orders/{id}** | Clients update routes and SDKs. |
| Money | Decimal **totalAmount** | Integer **totalMinorUnit** | Requires currency, scale, and **controlled** rounding—never cast from floats. |
| Status | **state: NEW** | **status: CREATED** | Define a tested mapping table; never guess by name. |
| ID | String UUID | String UUID | Never alter identifiers solely for a version bump. |
| Validation errors | Legacy body | **application/problem+json** | Clients update parsers and status handling. |
| Pagination | offset/page | cursor/nextCursor | Never mechanically translate `page=5` into a cursor if the API offers no mapping. |
| Security | Legacy scope | Granular new scopes | Migrate tokens/consent and verify object-level authorization. |

Example v1 GET:

~~~http
GET /v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1802649600
Sunset: Fri, 15 Oct 2027 00:00:00 GMT

{
  "id":"11111111-1111-4111-8111-111111111111",
  "state":"NEW",
  "currency":"USD",
  "totalAmount":1250.00
}
~~~

Corresponding v2 GET:

~~~http
GET /v2/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"11111111-1111-4111-8111-111111111111",
  "status":"CREATED",
  "currency":"USD",
  "totalMinorUnit":125000
}
~~~

**1250.00 USD = 125000 cents** for USD with 2 fractional digits in this example. Never hardcode multiplying by 100 across all currencies; currencies can have 0 or 3 decimal places, and products may apply custom rules. For financial values, verify overflow, rounding, field semantics, and reconciliation before switching types.

### 7.1. Define Mappings as Testable Contracts

~~~text
V1 state NEW        <-> V2 status CREATED
V1 state PAID       <-> V2 status PAID
V1 state CANCELLED  <-> V2 status CANCELLED
V1 totalAmount USD  -> V2 totalMinorUnit = exact(amount * 100)
~~~

If v2 introduces **PARTIALLY_REFUNDED** that v1 cannot express, decide explicitly: add an approved mapping, restrict v1 usage, or communicate that the capability is v2-only. **Never force a new state into `PAID`** just to satisfy an old enum when doing so misrepresents business reality.

### 7.2. Schema Compatibility Is Not Enough

A v2 SDK that deserializes cleanly can still fail if the backend shifts timestamp meanings, nulls, totals, ETags, retries, or security checks. **Mapping suites must include semantic parity cases**, comparing business outcomes for the same order across both versions on authorized data rather than just checking field names.

When migrating idempotency keys, define scoping by consumer, operation, and version. If both v1 and v2 create orders, calls using distinct route-scoped keys could **create duplicate orders** unless the server deduplicates at the business layer.

## 8. Parallel Deployment and Traffic Shifting Strategies

### 8.1. Prefer One Business Core, Two Contract Layers

~~~mermaid
flowchart LR
    C1["v1 Client"] --> A1["/v1 Adapter"]
    C2["v2 Client"] --> A2["/v2 Controller"]
    A1 --> S["Shared business service"]
    A2 --> S
    S --> DB[("Canonical data")]
~~~

This architecture is generally safer than maintaining **two separate business implementations and dual-writing two databases** just to serve two HTTP versions. The v1 adapter preserves legacy JSON, status codes, and headers while delegating to the same service enforcing transactions, authorization, auditing, and data rules. Never keep v1 alive by opening an unauthenticated or weakly authorized bypass path.

### 8.2. Deployment Options

| Approach | When appropriate | Caveats |
| --- | --- | --- |
| **Expand–migrate–contract** | Schemas/handlers can expand first, clients migrate, and legacy contracts drop last. | Contract only with evidence consumers left v1. |
| **Adapter/anti-corruption layer** | v1 format differs from the new v2 model. | Mappings must cover errors, states, and authorization accurately. |
| **Client-ID canary** | Migrate user/partner cohorts incrementally. | Account for sessions, quotas, tokens, idempotency, and stickiness. |
| **Shadow read / response comparison** | Compare v1/v2 GET outputs without affecting clients. | Never shadow side-effecting writes or expose private data. |
| **Gateway route cutover** | v1/v2 share a gateway needing controlled legacy shutdown. | Gateways do not automatically translate JSON/logic across incompatible contracts. |

During shadow reads, secondary results can touch sensitive records or consume rate limits; isolate environments, redact data, and sample carefully. For payment or cancellation POSTs, **never execute two live commands in parallel just to "compare."**

### 8.3. Rollback Plans Must Have Clear Boundaries

Safe rollbacks typically include:

- Halting v2 rollout for a cohort and reverting clients/SDKs if data has not diverged incompatibly.
- Keeping the v1 adapter intact during transition; never delete code/configs before go/no-go.
- Controlled, owner-operated feature flags or route configs that have been rehearsed.
- Verifying **expand-phase schemas** let v1 read data newly written by v2; otherwise rolling back routes cannot restore correctness.
- Explicit **no-rollback conditions**: critical vulnerabilities, compliance mandates, or data already unrepresentable in v1.

Rollback **does not** imply all data changes are reversible. Migrations that drop fields, merge states, or trigger external side effects need tested backup/restore, controlled dual-read, or forward-recovery plans.

## 9. Java/Spring: Serving v1 During Transition

Example using **Spring Boot 3 / Spring MVC**. The goal is preserving the **v1 contract** atop the v2 domain model while emitting standards-compliant retirement warnings. Classes below are illustrative and omit full security/DB wiring.

### 9.1. v1 Adapter Reading Canonical Data

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CanonicalOrder(
        UUID id, long totalMinorUnit, String currency, String status) {}
record LegacyOrder(
        String id, String state, String currency, BigDecimal totalAmount) {}

interface OrderQueryService {
    CanonicalOrder findAuthorized(UUID id);
}

@RestController
@RequestMapping("/v1/orders")
class LegacyOrdersController {
    private final OrderQueryService orders;

    LegacyOrdersController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<LegacyOrder> get(@PathVariable UUID id) {
        // findAuthorized verifies identity and tenant server-side.
        CanonicalOrder order = orders.findAuthorized(id);
        int digits = Currency.getInstance(order.currency())
                .getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalStateException(
                    "Currency needs explicit minor-unit policy");
        }
        BigDecimal amount =
                BigDecimal.valueOf(order.totalMinorUnit(), digits);
        String state = switch (order.status()) {
            case "CREATED" -> "NEW";
            case "PAID" -> "PAID";
            case "CANCELLED" -> "CANCELLED";
            default -> throw new IllegalStateException(
                    "V1 cannot represent this order state");
        };
        return ResponseEntity.ok(
                new LegacyOrder(
                        order.id().toString(),
                        state, order.currency(), amount));
    }
}
~~~

**Limitations:** this covers only an illustrative GET and mapping. A real v1 surface must preserve statuses, caches, pagination, error bodies, and every committed contract detail. Currency minor units follow USD here; business rules may need custom tables. **Never use `Double` for money conversions**, and withhold v2-only statuses while v1 lacks safe representation.

### 9.2. Attaching `Deprecation`/`Sunset` to v1 Responses

~~~java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
class LegacyLifecycleFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String path = request.getRequestURI();
        String prefix = request.getContextPath() + "/v1/orders";
        if (path.equals(prefix) || path.startsWith(prefix + "/")) {
            response.setHeader("Deprecation", "@1802649600");
            response.setHeader(
                    "Sunset", "Fri, 15 Oct 2027 00:00:00 GMT");
            response.addHeader(
                    "Link",
                    "<https://docs.example.com/migration/orders-v1-v2>"
                    + "; rel=\"deprecation\"; type=\"text/html\"");
        }
        chain.doFilter(request, response);
    }
}
~~~

This filter merely illustrates route-scoped header emission. Production code should pull dates/URLs from **managed, reviewed configuration**, not hardcoded strings. Spring Security or gateway ordering can cause some responses to short-circuit before the filter; **test live behavior through the gateway including 401/403/404s**, rather than assuming every error carries headers. Every request still requires authorization prior to returning data; lifecycle headers never grant access.

**Avoid:** this filter selects only `/v1/orders`; do not treat it as an automatic notice for all `/v1` routes if the policy covers only one resource group. v2 must not carry warnings about v1's retirement.

### 9.3. Post-Retirement: Never Invoke the Business Service

At cutover, the v1 gateway/controller can attach a **retirement handler** returning **410 + Problem Details + Link to the guide** instead of routing v1 requests into write services. Security policies still apply. For **POST/PATCH/DELETE**, never execute business logic before deciding to return 410; tests must verify **zero side effects**.

A safe practice is maintaining a **time-boxed tombstone route at the gateway or controller**, counting remaining v1 attempts and serving migration links. Removing the route completely returns 404 without guidance. Document this choice in the runbook, and ensure a retired-endpoint 410 is never misinterpreted as "that specific order was deleted."

## 10. Security and Support Obligations Throughout the Lifecycle

A deprecated v1 still handling real data remains **an active attack surface**. Transition governance must cover:

- **Authentication/authorization parity:** JWT validation, OAuth scopes, tenant isolation, and object-level checks on v1 must never be weaker than v2 just because it is an adapter.
- **Libraries and vulnerabilities:** live v1 code needs a patching plan. If unpatchable, escalate risk, move up sunset with clear outreach, and offer consumer mitigations.
- **Replay/duplicate prevention:** clients may retry across v1/v2; enforce idempotency by **business operation**, not route alone.
- **Logs/metrics:** omit access tokens, sensitive bodies, and client secrets; restrict access to consumer dashboards.
- **Data migration:** backfill and reconcile per tenant; never purge business data or audit trails solely because an endpoint stopped.
- **Docs/mocks/SDKs:** mark legacy artifacts clearly, block new integrations, and never embed live credentials in examples.
- **Post-EOL credentials:** revoke v1-only credentials/scopes per procedure without accidentally breaking v2 if both versions share a client credential.

If v1 carries security-only support through October 15, 2027, establish an **owner, vulnerability intake channel, emergency SLA, and deployable patch pipeline** for that entire window. Never claim "unsupported" while processing sensitive data without explicit risk acceptance.

## 11. Transition Testing Before and After Turning Off v1

| Test | What to prove |
| --- | --- |
| **v1 contract** | During support, legacy statuses, schemas, headers, and errors remain accurate. |
| **v2 contract** | New clients/SDKs work across valid requests and errors. |
| **Data mapping** | Monetary amounts, statuses, IDs, nulls, and timestamps preserve semantics. |
| **Security** | Zero cross-tenant bypasses; both v1 and v2 protect all operations. |
| **Side effects** | Retries and route switches never duplicate orders or payments. |
| **Lifecycle metadata** | Deprecation/Sunset/Link match target routes, timestamps, and guide URLs. |
| **Retirement** | v1 returns 410/404 per policy; zero writes execute. |
| **Rollback** | Allowed routes restore cleanly without corrupting data. |

Example **Spring MockMvc** check for transition metadata:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/v1/orders/{id}", orderId))
    .andExpect(status().isOk())
    .andExpect(header().string("Deprecation", "@1802649600"))
    .andExpect(header().string(
        "Sunset", "Fri, 15 Oct 2027 00:00:00 GMT"))
    .andExpect(jsonPath("$.state").value("NEW"));
~~~

This snippet requires a configured principal/service mock or security context. In integration environments, run **legacy v1 clients** and **v2 SDKs** against identical test data through the gateway to verify permissions and mappings; compare GET outputs by ID, while never shadowing side-effecting writes.

## 12. Go/No-Go and End-of-Life Closeout Record

**Zero dashboard traffic is not enough to declare EOL.** Before sunset day, the owner completes a decision gate:

| Decision gate | Passing evidence |
| --- | --- |
| Consumer coverage | All critical consumers migrated, or remaining exceptions/risks formally approved. |
| Telemetry | v1 traffic analyzed across daily/monthly/quarterly cycles; unknown clients investigated. |
| v2 readiness | Contract/security/performance tests pass; SLOs and on-call staffed. |
| Cutover | Runbook, rollback boundary, incident channel, and comms rehearsed. |
| Compliance | Contracts, retention, and data access rights verified. |

After executing retirement, gather **operational evidence**, not just checkboxes: route/config diffs applied, probe requests to v1 return expected status, write operations confirmed inactive, remaining v1 calls and tickets resolved, and v2 meets quality thresholds. Re-verify at **D+0, D+7, and D+30** as a suggested operational cadence.

The closeout record captures: **version/scope, actual retirement date, approvers, test results, consumer sign-offs, open exceptions, residual issues, archive locations for logs/docs, and deletion policy**. Only afterward clean up legacy routes, v1-only credentials, and dead code via change control.

If a critical consumer has not migrated and no mandate forces shutdown, a **no-go** decision requires a revised date, owner, risk mitigations, and renewed notices. Never extend silently so different teams hold conflicting dates.

## 13. Exercise: Retiring Orders API v1

A partner calls **POST /v1/orders** nightly; older mobile clients can stay offline for 60 days; financial reporting runs once per quarter. Operations plans to shut off v1 after dashboards show a 99% drop in requests. v2 renames **totalAmount** to **totalMinorUnit**, enforces a different OAuth2 scope, and replaces offset with cursor pagination.

**Tasks:** (1) List at-risk consumers and data to gather. (2) Propose announcement/support/sunset milestones. (3) Write HTTP headers on v1 GET during deprecation. (4) Specify three tests proving v2 preserves business behavior and authorization. (5) Select evidence required before signing off EOL.

**Hints:** a 99% traffic drop is insufficient because quarterly batches and offline mobile builds still hit v1. Combine registries, logs, sign-offs, and longer observation windows. Emit **Deprecation `@date`, Sunset HTTP-date, and Link** to the guide; keep v1 faithful to its contract until sunset. Test exact monetary conversion, scope/tenant isolation, and idempotency; sign EOL only after confirming legacy routes execute zero writes, key consumers signed off, and post-cutover monitoring is active.

## 14. Checklist and Conclusion

- [ ] Defined **version scope**, owner, deadlines, and support terms accurately.
- [ ] Built consumer inventory with last-seen, cadence, risk, and sign-offs.
- [ ] v2 passes functional/security checks; migration guide, docs, SDKs, mocks, and tests ready.
- [ ] Deprecation/Sunset headers use valid standards, scopes, timestamps, and guide Links.
- [ ] Parallel run neither corrupts data nor duplicates side effects.
- [ ] Go/no-go gate, rollback rehearsal, and incident communications exist.
- [ ] Post-sunset, v1 executes zero business writes; 410/404 follows policy.
- [ ] Evidence collected, D+0/D+7/D+30 monitored, and EOL record archived.

**Conclusion:** API evolution is a **governed transition program**, not merely shipping v2. **Deprecation** signals time to migrate, **Sunset** sets the expected target date, and **actual end-of-life** must be proven through consumer readiness, testing, telemetry, security parity, and formal post-cutover verification.
