# Tagging by Tenant, Request, and Business Data

In a Spring Boot application organized into **application modules** with Spring Modulith, telemetry often needs to answer three questions simultaneously: **which module** is processing, **which request** is slow, and **which customer/business segment** is impacted? Micrometer metric tags (labels) are very useful for grouping measurements along dimensions like `application.module`, `tenant.tier`, or `http.route`. However, if you add `tenantId`, `requestId`, or `orderId` directly into tags, time series counts can grow with customer and request volume, consuming memory, increasing storage costs, and making dashboards hard to use.

This lesson belongs to the **Cardinality** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. We will select tags for **tenant, request, and business data**, determine when attributes belong in traces/logs for investigation rather than metrics, and verify with Spring Boot Actuator and a Prometheus backend. The goal is not “adding as many labels as possible,” but **producing signals useful enough to verify the module graph, module interactions, and event processing while keeping observability costs under control**.

> **Version scope:** Illustrative code uses Spring Boot 3.x, Micrometer Observation, and compatible Spring Modulith versions. Meter/span names or automatic library tags may differ by version and configuration. Names such as `tenant.tier` and `shop.order.process` are **conventions chosen for the example**, not defaults guaranteed to be produced by Spring Modulith.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **cardinality** of a label, label combinations, and **time series** counts.
2. Classify tenant, request, and business fields by safety for use as metric tags.
3. Choose **finite cohort** tenant labels instead of uncontrolled tenant IDs.
4. Use **HTTP route templates** rather than raw URLs containing IDs in metrics.
5. Distinguish low-cardinality metric labels from high-cardinality trace attributes, logs, and business identifiers.
6. Estimate a series budget based on per-dimension value counts and instance count.
7. Write observations with normalized tags, add Micrometer guardrails, and verify results via Actuator/Prometheus.
8. Identify the impact of asynchronous events, retries, and context propagation on labels and data interpretation.

## 2. Tags, Cardinality, and Time Series

In Micrometer, a meter is distinguished by its **meter name** and **key–value tag set**. Two meters with the same name but one differing tag value normally correspond to two separate series when exported to a metrics backend.

Example of a timer measuring order processing duration:

~~~text
shop.order.process{application.module="order", tenant.tier="standard"}
shop.order.process{application.module="order", tenant.tier="premium"}
shop.order.process{application.module="order", tenant.tier="enterprise"}
~~~

This is a **conceptual** notation, not literal Prometheus exposition text. Micrometer and Prometheus typically normalize dots, timer suffixes, and label names.

**The cardinality of a tag** is the number of distinct values that can appear in that tag within the data scope under examination.

| Tag | Example Value Set | Cardinality | Assessment |
| --- | --- | ---: | --- |
| `application.module` | `order`, `inventory`, `billing` | 3 | Low, when architecture is governed |
| `tenant.tier` | `standard`, `premium`, `enterprise` | 3 | Low, when tiers are normalized |
| `order.channel` | `web`, `mobile`, `partner` | 3 | Low |
| `outcome` | `success`, `business_error`, `technical_error` | 3 | Low |
| `http.route` | `/orders/{id}`, `/inventory/{sku}`, ... | Depends on routes | Can be low if route templates are finite |
| `tenant.id` | ID of each organization using the system | Potentially tens of thousands | High in multi-tenant SaaS |
| `request.id` | UUID per HTTP request | Tracks request volume | Very high |
| `order.id` | UUID/order code | Tracks order volume | Very high |
| `exception.message` | Free-form error text | Hard to bound | High, unstable |

**Low cardinality does not depend on string length.** Even a four-character ID is dangerous if it has thousands of variants; a long group name with only three values can still be safe.

### Why Do Multiple Low-Value Tags Still Produce Many Series?

Suppose a metric has:

- 3 values for `tenant.tier`;
- 5 HTTP route templates;
- 3 `outcome` kinds;
- 4 application instances.

Maximum combinations if dimensions are independent and all combinations occur:

\[
N_{\text{series}} \leq 3 \times 5 \times 3 \times 4 = 180.
\]

This is a **ceiling estimate for one metric name and the considered dimensions**, not a guarantee of always having exactly 180 series. The backend may add labels like `job`, `instance`, `environment`; timers/histograms also emit multiple component series. Across dozens of metric names and multiple deployed versions, the total budget grows further.

Replacing `tenant.tier` with `tenant.id` having 20,000 values raises the ceiling to:

\[
20{,}000 \times 5 \times 3 \times 4 = 1{,}200{,}000.
\]

The difference does not lie in how many requests hit the system, but in each new tag value **defining a new meter/series**. One counter with a billion increments can still be one series; one million tag combinations can create one million series even if each records only once.

~~~mermaid
flowchart LR
    Event["Request volume grows"] --> Counter["Counter value increases"]
    Label["Label contains tenantId/requestId"] --> Values["Tag value count grows"]
    Values --> Meters["Meter/time series count grows"]
    Meters --> Cost["High RAM, scrape, storage, and query cost"]
~~~

## 3. Tagging by Tenant: Distinguishing Tenant ID from Tenant Group

In a multi-tenant system, a **tenant** typically represents an organization or customer using the application. Tenant IDs are useful for authorization, data isolation, and per-customer troubleshooting; however, they are not automatically suitable as metric tags.

### Three Tiers of Tenant Observability Needs

| Need | Suitable Design | What to Avoid |
| --- | --- | --- |
| Know which customer tier has elevated error rates | Metrics with `tenant.tier`, `tenant.segment`, or a controlled small cohort | Putting every tenant ID on every metric |
| Know what error a specific tenant encountered | Traces/logs and business data with per-tenant access control | Putting raw tenant ID on every timer/counter |
| Measure dedicated SLAs for a special set of contracted tenants | Dedicated pipeline/metric with a **finite tenant list**, clear quotas, and access control | Auto-expanding the allowlist on every new tenant |

In a SaaS with a few dozen fixed tenants and mandatory per-tenant SLAs, a tenant ID label **may** be acceptable once budget, security, and growth plans are accounted for. The rule is not “all tenant IDs are forever forbidden,” rather **do not use an unboundedly growing ID as a default label across all metrics**.

### Which Trusted Source Should Supply the Label?

Suppose the system defines tiers `standard`, `premium`, and `enterprise`. The tier name must come from **server-side mapping** after authenticating the tenant, never straight from a client-supplied HTTP header or query parameter.

**Wrong:**

~~~java
// Do not use arbitrary client-supplied input directly as a metric tag.
String tenantTag = request.getHeader("X-Tenant-Id");
counter.tag("tenant.id", tenantTag);
~~~

This snippet creates uncontrolled cardinality while letting clients spoof tenant labels. In a multi-tenant system, it can also corrupt operational reports and leak information across customers.

**Right direction:** derive tenant identity from trusted authentication/authorization; map it to a **finite group** via server-side config; place only that group into metrics. When needed for specific investigation, query tenant ID in logs/traces/business data with proper authorization.

## 4. Tagging by Request: Route Template, Method, and Status

A request typically carries fields such as:

~~~text
GET /orders/8e53b48f-0f0d-4f75-b985-1a1c5c36d419?customer=42
X-Request-Id: 7a92...
X-Tenant-Id: t_10283
~~~

Treating all raw paths/queries/headers as metric tags can produce a new combination on every request. Instead, for HTTP server metrics, prefer **normalized** fields:

| Field | Safe Example | Avoid |
| --- | --- | --- |
| HTTP method | `GET`, `POST`, `PUT` | Unnormalized free-form values |
| Route template | `/orders/{id}` | `/orders/8e53b...` containing actual IDs |
| Status code/family | `200`, `404`, `5xx` | Body message as a label |
| Outcome | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` | Exception message or request ID |
| Server endpoint/group | Finite route groups | Full URL with query string |
| Request ID | **Do not use as metric tag** | Each request ID becomes a label value |

In Spring Boot/Micrometer, an HTTP server observation can typically use the **framework-matched route** rather than the raw request URI. Exact attribute keys, unmatched-route handling, and exceptions vary by version: always **inspect real meters** at `/actuator/metrics`. When manually instrumenting HTTP requests, avoid breaking the framework's route-template rules.

Example:

~~~text
Two real requests:
GET /orders/111
GET /orders/222

One route template:
/orders/{id}
~~~

Both requests increment the same metric group rather than creating two series by order code.

### A Warning About 404s and Fallbacks

Not every URL matches a controller. In those cases, instrumentation may use a shared value like `UNKNOWN` or an unmatched bucket, depending on version. Do not replace it with the raw URL of the 404 request to be “more complete”: bots or scanners can send endless random paths, causing sudden cardinality spikes.

To investigate specific URLs causing 404s, use access-controlled logs or tracing; logs must apply security policies and redact sensitive data.

## 5. Tagging by Business Data: Outcome Groups, Not Record IDs

Spring Modulith applications often emit events such as `OrderPlaced`, `PaymentAuthorized`, or `InventoryReservationFailed`. These events carry many business fields; not every field makes a good metric label.

| Business Field | Purpose | Measurement Approach to Consider |
| --- | --- | --- |
| `order.type` | Distinguish standard vs. express orders | Finite enum: `normal`, `express` |
| `order.channel` | Track origination channel | `web`, `mobile`, `partner` |
| `payment.method` | Payment method share | Small set: `card`, `transfer`, `wallet` |
| `result` | Success/failure rate | Normalize into `success`, `business_rejected`, `technical_failure` |
| `order.amount` | Transaction amount distribution | Use DistributionSummary or finite range buckets when needed |
| `order.id` | Look up a specific order | Do not use as metric tag; use logs/traces/business data |
| `customer.id` | Look up customer or business link | Do not use as metric tag |
| `sku` | Look up product | Usually very many values; use finite product groups only if appropriate |
| `exception.message` | Analyze a specific failure | Do not use as metric tag; attach a controlled `error.category` |

For attributes like `product.category` or country codes, the value set is **theoretically finite** yet can still be quite large or continue expanding. Calculate total combinations with other dimensions before adding them.

### Do Not Distort Data Just to Reduce Tags

If a particular error has business significance and the `other` bucket grows too large, revisit your business taxonomy, enrich logs/traces, or create a dedicated metric. Do not emit hundreds of `error.message` values to “replace” log investigation.

## 6. Choosing Where to Store Information: Metric, Trace, Log, or Business Data?

Each signal fits a different kind of query:

| Question | Suitable Data Source | Why |
| --- | --- | --- |
| P95 latency by module and tenant tier? | Metrics with finite tags and appropriate histograms | Trend/aggregation queries |
| Which modules did one specific request traverse? | Distributed trace, spans, trace ID | Path analysis of a single execution |
| Was event `E-123` processed after commit? | Publication state, logs with correlation ID, business data | Status of one specific event |
| Which error did tenant `T-918` hit at 10:12? | Logs/traces with per-tenant access control; business data | Detailed investigation, not aggregate metrics |
| Which orders failed inventory reservation? | Order state data + events and logs | Business record/evidence |
| Since when did error rate rise for all premium tenants? | Metrics by `tenant.tier=premium` | Small group, suitable for alerting |

Micrometer Observation distinguishes **low-cardinality key values** — generally suited for metric labels — from **high-cardinality key values** — usable in tracing when appropriate. This distinction does not mean every ID should be recorded into traces. Customer, tenant, and order IDs must be evaluated against **privacy, retention, encryption, authorization, sampling, and contractual requirements**.

In particular, a trace ID used to link spans is not an idempotency key, and a tenant ID used for authorization is not a mandatory metric label.

## 7. Observability Flow in Spring Modulith

Consider a retail modular monolith with `order`, `inventory`, and `billing` modules:

~~~mermaid
flowchart LR
    Client["Client / tenant"] --> HTTP["HTTP GET /orders/{id}"]
    HTTP --> Order["Application module: order"]
    Order --> Inv["API module: inventory"]
    Order --> Event["Publish OrderPlaced"]
    Event --> Billing["Async listener: billing"]
    Order -. "Observation" .-> Meter["Metric: module + tier + outcome"]
    Inv -. "Observation" .-> Meter
    Billing -. "Consumer metrics" .-> Meter
    Order -. "Tracing" .-> Trace["Span + traceId"]
    Billing -. "If context propagation exists" .-> Trace
~~~

The **module graph** describes static dependencies. **Module spans** and metrics describe work **actually instrumented** at runtime. Tenant tier metadata helps group performance by customer tier without exploding series count. However:

- `order`, `inventory`, and `billing` modules typically live in one Spring Boot application, so do not assume each module has a different `service.name`.
- An HTTP span reflects the HTTP request; a module span reflects module work when integration supports it. Spans can nest: **do not sum their durations directly**.
- An event consumer running after commit may fail even though HTTP returned `201`. Publication counters are not equivalent to consumer success counts.
- Context propagation links telemetry branches; it **does not** propagate transactions or guarantee exactly-once delivery.

### Each Metric Type Should Have Its Own Tag Set

| Logical Metric | Useful Tags | Should Not Attach |
| --- | --- | --- |
| HTTP latency | method, route template, status/outcome | Raw URL, request ID, uncontrolled tenant ID |
| Module operation latency | module identifier, bounded operation, verified tenant tier | Order ID, user ID, exception message |
| Event publication count | module, event type, normalized channel | Event ID, order ID |
| Event consumer attempts | consumer module, event type, success/failure | Trace ID, per-retry unique ID |
| Job queue depth | bounded queue/group set | Per-job generated task ID |

There is no need for “one tag set for every meter.” Each metric needs tags serving **a specific operational question**.

## 8. Java Example: Attaching Bounded Tier and Business Channel

Suppose the system defines fixed enums:

~~~java
package com.example.shop.order;

public enum TenantTier {
    STANDARD("standard"),
    PREMIUM("premium"),
    ENTERPRISE("enterprise");

    private final String metricValue;

    TenantTier(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}
~~~

~~~java
package com.example.shop.order;

public enum OrderChannel {
    WEB("web"),
    MOBILE("mobile"),
    PARTNER("partner");

    private final String metricValue;

    OrderChannel(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}
~~~

Then the `order` module creates an observation at the business point to measure:

~~~java
package com.example.shop.order;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

import java.util.Objects;
import java.util.UUID;

@Service
public class OrderProcessingService {

    private final ObservationRegistry observations;

    public OrderProcessingService(ObservationRegistry observations) {
        this.observations = observations;
    }

    public void process(
            UUID orderId,
            TenantTier trustedTenantTier,
            OrderChannel channel) {

        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(trustedTenantTier, "trustedTenantTier");
        Objects.requireNonNull(channel, "channel");

        Observation.createNotStarted("shop.order.process", observations)
                .lowCardinalityKeyValue("application.module", "order")
                .lowCardinalityKeyValue(
                        "tenant.tier", trustedTenantTier.metricValue())
                .lowCardinalityKeyValue(
                        "order.channel", channel.metricValue())
                .observe(() -> persistOrder(orderId));
    }

    private void persistOrder(UUID orderId) {
        // Replace with actual order persistence, transaction, and business logic.
    }
}
~~~

**Key points in this snippet:**

1. `trustedTenantTier` must be resolved from an authenticated tenant **server-side**. Never read a raw client-asserted tier and trust it.
2. `TenantTier` has only three values; `OrderChannel` also has only three values. One observation has at most **9 combinations** of these two tags before other dimensions.
3. `orderId` is used in business logic but **excluded from metric tags**.
4. `application.module=order` is an **example-defined label**. If Spring Modulith or another convention already provides equivalent module metadata, avoid creating redundant or inconsistently named tags.
5. `observe(...)` wraps the work. Timers/spans only appear if corresponding observation handlers are configured and instrumentation runs.

Some Spring Modulith integrations already create observations for module interactions. **Do not wrap every method redundantly**: inspect existing traces and meters first before deciding where a dedicated business observation is needed.

### What If You Want to Measure Failures?

Do not attach raw exception messages. You can create a dedicated counter for bounded outcome groups such as `business_rejected`, `technical_failure`, `success`, or rely on existing conventions/handlers. When retries exist, distinguish **attempts** from **unique transactions**, avoiding one ambiguous metric name for both meanings.

## 9. Observing Tenant Across Events: Watch the Authentication Source

Suppose the `order` module publishes `OrderPlaced` and `billing` handles it via an after-commit listener:

~~~text
HTTP request from tenant T-123
    ↓ (authentication/authorization)
order: tier=premium
    ↓ publish OrderPlaced
billing: listener runs on another executor
~~~

On an HTTP call, tier can be derived from a **verified principal/token** or server-side tenant store. Yet inside an asynchronous listener, the HTTP request context may no longer exist; **do not assume thread-local tenant context automatically propagates**.

Safe implementation path:

- Clearly define which event data is needed for business processing and who is the source of truth for that data.
- If a listener needs tier for metrics, read it from server-controlled event metadata or look up an authorized tenant store; never use an unverified free-form tenant string from a request.
- If tier can change over time, define whether the metric reflects tier **at publish time** or **at consume time**; avoid mixing the two semantics.
- If context propagation is enabled for tracing, separately verify propagation of **security/tenant context** and transactions; tracing context does not prove tenant authorization.
- Do not put arbitrary tenant IDs into listener tags merely to link events back to the original request. Use event ID/correlation ID in controlled logs/traces alongside publication/business state.

Spring Modulith's publication counter, when enabled, mainly reflects **published events**. Custom listener counters reflect **consumer executions**; retries can make consumer executions exceed publications. When a customizer adds tags to event publications, apply the same low-cardinality rules as for business observations.

## 10. Solutions for “Per-Tenant Metrics” Requirements

“We want to see latency per tenant” is a valid requirement in many SaaS systems, yet how to implement it depends on tenant count and granularity:

| Scenario | Architectural Consideration |
| --- | --- |
| 10 fixed tenants, custom SLAs, mandatory per-tenant metrics | Per-tenant labels can work if **series count is budgeted**, naming is stable, and access is controlled |
| 20,000 tenants and growing | Do not put `tenant.id` as a default label on every HTTP/module timer |
| Only need to watch enterprise tenants | Group by `tenant.tier=enterprise` or a small allowlist with clear lifecycle |
| Need to look up requests for one specific tenant | Query logs/traces with tenant correlation and access control |
| Need per-tenant SLA reporting at large scale | Consider a separate aggregation pipeline, data partitioning, batch jobs, or a dedicated multi-tenant query backend |
| System requires tenant data isolation | Enforce RBAC/ABAC and namespace/tenancy separation in the backend; do not treat metric labels as a security boundary |

If using a `tenant.id` allowlist for a few tenants, **never auto-add newly seen tenants from requests**. Map unlisted tenants to a clearly defined `other` bucket, or route detailed records to an appropriate channel. Make clear that `other` aggregates multiple tenants, so **individual tenant results cannot be inferred** from that aggregate metric.

### Avoid Leaking Tenant IDs via Dashboards

Even when tenant counts are still small, tenant identifiers in labels can reveal account structures, organization names, or business activity. Shared dashboards, query APIs, and alert payloads can copy labels elsewhere. A “low-cardinality” tag **is not automatically privacy-safe**.

## 11. Guardrails with Micrometer MeterFilter

A second line of defense is capping the number of accepted tag values for a meter group. Micrometer provides `MeterFilter.maximumAllowableTags(...)` to enforce a cap:

~~~java
package com.example.shop;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricGuardrailConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> limitTenantTierSeries() {
        return registry -> registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                        "shop.order.process",
                        "tenant.tier",
                        4,
                        MeterFilter.deny()));
    }
}
~~~

Meaning: for meters whose names start with `shop.order.process`, the filter caps the number of **distinct values** of the `tenant.tier` tag at 4. In this example, the enum has only three values, leaving one slot to catch unexpected additions.

**Guardrail limitations:**

- `MeterFilter.deny()` can cause new meters to be **denied**, losing part of your observability data. Do not treat this limit as an “auto-bucket into `other`” for extra tenants.
- Capping **one tag** does not cap the product across other tags. If `tenant.tier` has 3 values while `order.id` still grows unboundedly, series can still explode.
- The filter must be registered early enough before target meters are created. Verify initialization order and write tests confirming behavior on your Micrometer/Spring Boot versions.
- The primary solution remains **controlling data at the source**, normalizing tag values, and tracking total active series.

## 12. Verifying Tags and Series Counts via Actuator/Prometheus

In development, you can enable the endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
~~~

For `/actuator/prometheus` to work, a Prometheus `MeterRegistry` (such as artifact `micrometer-registry-prometheus`) must be present and the endpoint exposed. Secure management endpoints in real deployments; never expose them publicly just for debugging.

### Step 1 — Confirm the Meter Appears

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/shop.order.process
~~~

The third command only returns data after `OrderProcessingService.process(...)` has executed and an appropriate metric handler is registered. If it returns `404`, the meter may not have been created yet, has another name, lacks a handler, is not exposed, or the URL is wrong.

Query values by tag, if the endpoint supports this syntax:

~~~bash
curl -G --data-urlencode "tag=tenant.tier:premium" \
  http://localhost:8080/actuator/metrics/shop.order.process
~~~

The goal is verifying measurements change for `premium` after invoking logic with `trustedTenantTier=PREMIUM`. If the tag name in the response differs due to version/convention, use the actual name recorded by the application.

### Step 2 — Inspect Prometheus Format

~~~bash
curl -i http://localhost:8080/actuator/prometheus
~~~

Prometheus typically scrapes (pulls) this endpoint periodically. The logical timer name `shop.order.process` may be converted into series with suffixes like `_seconds_count` and `_seconds_sum`; dot-separated tag names are usually normalized to Prometheus conventions. **Do not guess exact series names** before checking real exposition output.

Assuming actual output includes `shop_order_process_seconds_count` and label `tenant_tier`, you can query processing rate:

~~~promql
sum by (tenant_tier) (
  rate(shop_order_process_seconds_count[5m])
)
~~~

The PromQL snippet above is **illustrative**; metric name and label must be replaced with actual names from exposition. Computing p95 with `histogram_quantile` requires enabling histogram buckets; a plain timer does not necessarily emit buckets.

### Step 3 — Verify Actual Cardinality

Send 100 requests with different order IDs while keeping the same tier, route, and operation. Once meters are initialized, **the series count for that tag set must stay flat**, while the timer count value increases.

Observe three aspects:

| Check | Expected Result |
| --- | --- |
| Request count increases | Counter/timer count increments |
| Add a new order ID | No new `order.id` tag value created, as ID is omitted from metrics |
| Add a tenant in the same tier | No new `tenant.id` series created |
| Add another defined tier | Adds at most a finite series combination |
| Call URL with different ID on the same route template | Still grouped under the route template |

Metrics backends like Prometheus offer tools to inspect active series and labels. Exact queries and cardinality features vary by backend. With `/actuator/metrics`, `availableTags` confirms label values are valid and **contain no dynamic IDs**; do not rely on the Actuator endpoint alone to assess cluster-wide cardinality.

## 13. Testing Guardrails and Cost Before Deployment

A solid test plan should verify both **measurement correctness** and **series budget**:

1. Repeat the same operation with 100 different order IDs.
2. Inspect meter/tag lists after the first and last calls; combination counts must not grow with order IDs.
3. Send valid `tenant.tier` values; compare label values against the enum.
4. Send invalid tenant data across the auth boundary; confirm the request is rejected or normalized by rule, **never** creating free-form tags.
5. Send HTTP requests with different IDs sharing a route template; metrics must not split by dynamic path.
6. Trigger controlled business errors; `outcome` values must remain within the defined set without exception messages.
7. Verify that when `MeterFilter` blocks a new meter, dashboards show incomplete data—a signal to fix the label source, not a normal steady state.
8. For asynchronous listeners, verify the consumer gets tenant tier from a trusted source without relying on lost HTTP thread-local context.

### Checking Series Count in the Registry

In an integration test with an injected `MeterRegistry registry`, you can inspect meters in a metric family:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;

// registry is the MeterRegistry from the Spring test context.
long uniqueOrderMeters = registry.getMeters().stream()
        .map(Meter::getId)
        .filter(id -> id.getName().equals("shop.order.process"))
        .count();

boolean hasUnsafeTag = registry.getMeters().stream()
        .map(Meter::getId)
        .filter(id -> id.getName().equals("shop.order.process"))
        .anyMatch(id -> id.getTag("order.id") != null
                || id.getTag("tenant.id") != null
                || id.getTag("request.id") != null);

System.out.println("Order meter IDs: " + uniqueOrderMeters);
System.out.println("Unsafe ID tag present: " + hasUnsafeTag);
~~~

This is a **test diagnostic snippet**, not a standalone program. It checks registry cardinality inside **one application instance**, excluding `instance`, `job`, or backend-added metadata. Good tests should exercise real metric handlers, since observations do not become meters without an active meter handler.

## 14. Real-World Scenario: Dashboard Costs Spike After Adding Tenant ID

A team ships a “latency per tenant” feature by attaching `tenant.id` to all HTTP timers. Weeks later, tenant count grows sharply. Although error rates stay flat, metrics cost and query latency climb significantly.

### Investigation

1. Identify which metric family has the sharpest series growth.
2. Inspect new tag keys from recent deployments; look for `tenant.id` or raw `http.path`.
3. Compare distinct `tenant.id` values against newly onboarded tenants.
4. Check whether cardinality growth happened **inside the application's MeterRegistry** or only when the backend added labels.
5. Evaluate whether dashboards genuinely need per-tenant breakdown, or just `tenant.tier` and business segments.

### Remediation

- Replace dynamic ID labels with `tenant.tier` or a small controlled set of SLA groups.
- If contracts mandate per-tenant SLAs, consider a separate reporting pipeline or bounded metrics for explicitly governed tenants.
- Update dashboards/alerts for the new tag names, accounting for the transition window carrying both old and new labels.
- Verify the backend stops receiving new tenant-ID series. **Historical data does not vanish immediately** after code changes.
- Add tests to prevent ID tags from creeping back in future refactors.

Worth remembering: do not try capping cardinality by “just changing the metric name.” If each metric name embeds a tenant ID, you still create many series—merely shifting the cause from **tag values** to **meter names**.

## 15. Distinguishing Missing Metrics from Business Failures

In a modular observability setup, missing metrics or gaps in data can stem from:

| Symptom | Possible Cause |
| --- | --- |
| Business bean runs yet no meter exists | Missing instrumentation, Observation handler not registered, or execution bypassed observation point |
| Meter exists in app yet Prometheus lacks it | Endpoint not exposed, missing registry, scrape target error, or wrong query name |
| Timer exists yet lacks series for a new tenant tier | Value never occurred yet, denied by filter, or normalized into another bucket |
| HTTP span exists yet module span is missing | Spring Modulith Insight did not instrument that call site, module discovery mismatch, or sampling/export |
| Event publication metric increments yet consumer fails | Publication and consumption are separate stages; inspect consumer metrics/logs/state |
| Listener logs lack tenant context | Async executor did not propagate security/business context or event lacks needed metadata |
| Tracing backend is empty while metrics grow | Missing tracing bridge/exporter, sampler dropped trace, or backend/Collector error |

When investigating, trace the chain **source → instrumentation → MeterRegistry → endpoint/exporter → collector/backend → dashboard**. A `MeterFilter` dropping series to protect the system can make dashboards look “healthier” than reality; check for dropped telemetry before concluding the system is fine.

## 16. Practice Exercise: Designing Tags for a 1,000-Tenant System

Suppose a Spring Boot/Modulith app has 1,000 tenants, 4 application modules, 10 routes, 3 tenant tiers, 3 outcomes, and 5 application instances. A team wants to add `tenant.id` to timers on every route.

**Tasks:**

1. Compute the maximum series combinations if using `tenant.id` across route, module, outcome, and instance. Compare against using `tenant.tier` instead.
2. Choose one tag set for HTTP latency, one for module operation latency, and one for event consumer attempts.
3. Explain why `request.id`, `order.id`, and `tenant.id` are unsuitable as blanket labels.
4. Use `OrderProcessingService` from Section 8 to send 100 requests with distinct order IDs and verify meter counts do not grow with IDs.
5. Trigger an asynchronously handled event, check tier resolution at the consumer, and propose how to validate the data source.
6. Write a PromQL query for processing rate by `tenant.tier` using actual exported series names.
7. Propose an investigation workflow for one specific tenant without creating per-tenant metrics everywhere.
8. Document the series budget, observed active series count, and new-tag detection policy.

### Calculation Hints

Assuming **every combination occurs**, and considering a single metric name:

\[
\begin{aligned}
N_{\text{tenant-id}} &\leq 1000 \times 4 \times 10 \times 3 \times 5
= 600{,}000,\\
N_{\text{tenant-tier}} &\leq 3 \times 4 \times 10 \times 3 \times 5
= 1{,}800.
\end{aligned}
\]

This is a **hypothetical ceiling**, excluding histogram buckets or backend-added labels. Not every route is served by every module, so actual active series may be lower. Still, the gap between ceilings shows why tag selection must be designed upfront.

### Sample Decision Table

| Metric | Tag Key | Expected Values | Purpose | Decision |
| --- | --- | ---: | --- | --- |
| HTTP latency | `http.route` | 10 | Identify slow endpoints | Keep route template |
| Module latency | `application.module` | 4 | Compare latency across modules | Keep |
| Module latency | `tenant.tier` | 3 | Spot impacted SLA tier | Keep after verifying tier source |
| Module latency | `tenant.id` | 1,000+ | Customer-level drilldown | Do not attach broadly |
| Event attempts | `outcome` | 3 | Retry/failure rate | Keep bounded outcome set |
| Event attempts | `event.id` | Scales with events | Investigate one event | Move to logs/traces/publication state |

### Self-Check Questions

1. Why might `tenant.id` work in a fixed 10-tenant system yet be a bad default label in a SaaS with tens of thousands of tenants?
2. Under which route label should `/orders/1` and `/orders/2` be grouped?
3. If you add a three-value `tenant.tier` tag to a metric that already has 40 combinations, what can the theoretical combination count become?
4. Does attaching `request.id` to a counter make request counting more accurate? Why or why not?
5. Why do `exception.message` and raw SKUs also carry high-cardinality risk?
6. Where should an `OrderPlaced` listener running on another thread obtain tenant tier to label safely and accurately?
7. Does `MeterFilter.maximumAllowableTags` automatically group blocked values into `other`?
8. What does a metric tagged `tenant.tier=premium` prove? Which details about a specific tenant can it not provide?
9. Why do module labels help verify interactions in Spring Modulith without turning each module into a microservice?
10. An order creation request returns `201` yet the listener fails after commit. Which signals must be combined instead of checking only the HTTP timer?

## 17. Summary

When instrumenting a multi-tenant Spring Modulith application, **tags must describe finite, stable value groups useful for aggregation**. For tenants, prefer tier/segment; for requests, prefer method, route template, and status/outcome; for business data, prefer event type, channel, and outcome groups. Tenant ID, request ID, order ID, email, or exception messages are unsuitable as blanket metric labels.

Micrometer Observation, Actuator, and Prometheus help verify metrics change properly with operations, while **traces, logs, publication state, and business data** provide detail when investigating a single request or event. By budgeting series, normalizing tags from verified data, and checking context propagation in async listeners, you preserve modular architecture observability without sacrificing operational stability.

## References

- [Micrometer — Concepts: Meters and naming](https://docs.micrometer.io/micrometer/reference/concepts.html).
- [Micrometer — Observation: Low and high cardinality](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Modulith — Production-ready Features and Observability](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Prometheus — Data model and labels](https://prometheus.io/docs/concepts/data_model/).
