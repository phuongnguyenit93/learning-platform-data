# Synthetic Monitoring and User Journey Testing

> **Chapter:** System Observability  
> **Module:** CLOUD_PROVIDERS_ALIBABA — building and operating applications on Alibaba Cloud, from VPC/ECS/OSS/RDS infrastructure to secure deployment, scaling, monitoring, and cost control.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **synthetic monitoring** and why proactive external probing differs from monitoring CPU, RAM, logs, or real user traffic.
2. Distinguish **endpoint availability checks**, **multi-step business flows**, **browser experience checks**, and **Real User Monitoring (RUM)**.
3. Design a test journey with **execution steps, assertions, test data, timeouts, and state cleanup**.
4. Configure a scheduled probe task and analyze results by probe location, protocol, latency, and error type in Cloud Monitor.
5. Build actionable alerts, minimize false positives, and control side effects of synthetic flows.
6. Estimate run counts and cost drivers before enabling many probe locations or short intervals.

**Running problem:** An e-commerce storefront runs Spring Boot on ECS or ACK behind ALB, stores data in ApsaraDB RDS, stores images in OSS, and optionally uses CDN. Operations needs to know whether customers across regions can still **browse products → sign in with a test account → add to cart → confirm a simulated order**, even when infrastructure dashboards look completely green.

## 2. What Is Synthetic Monitoring?

**Synthetic monitoring** (simulated-traffic monitoring) proactively runs predefined tests from one or more **probe/detection points** on a schedule. The system sends HTTP requests, checks network connections, loads pages in a browser, or replays multi-step user actions.

The key distinction is that the tool **generates test traffic itself**. It catches outages at 3:00 AM before real customers log in. However, it reflects only configured locations, scripts, and browsers, and cannot represent every real user scenario.

A task typically defines:

| Concept | Meaning | Example |
| --- | --- | --- |
| Target | Endpoint or application to probe | `https://shop.example.com` |
| Probe location | Region/network originating the check | Probes in Singapore and Hong Kong |
| Schedule | Execution frequency | Every 5 minutes |
| Steps | Sequence of requests or actions | Open page → add item → view cart |
| Assertions | Conditions required for success | HTTP 200; business code `SUCCESS`; Checkout button visible |
| Timeout | Wait limit before declaring failure | 10 seconds for sample request |
| Metrics | Quantitative results | Pass/fail, latency, DNS/TCP/TLS, page timing |
| Notification | Reaction on failure | Alert by region, on-call group, and runbook |

Example values illustrate design only and are not default thresholds or guarantees across all Alibaba Cloud products.

### 2.1. Synthetic Monitoring, Infrastructure Monitoring, and RUM

| Tool | When does it collect? | What does it see? | Limitations |
| --- | --- | --- | --- |
| **CloudMonitor ECS/RDS/ALB metrics** | Periodically as resources emit telemetry | CPU, connections, disk, traffic, service metrics | Healthy servers do not guarantee checkout works |
| **Synthetic monitoring** | On schedule via generated probes | Availability from probes, failing steps, slow responses, DNS/TLS errors | Fixed scripts, synthetic data, does not cover all users |
| **Real User Monitoring (RUM)** | When real users open an SDK-instrumented app | Experience across real browsers, routes, and sessions | Zero traffic means few/no samples; requires SDK integration and privacy controls |
| **APM/tracing and logs** | When requests execute inside backend apps | Execution traces, stack traces, slow queries, service maps | Misses failures occurring before requests reach backends |

An effective operational model combines them: **synthetic monitoring catches external impact** → **RUM quantifies real-user scope** → **APM/logs and infrastructure metrics isolate root cause**.

### 2.2. Three Check Layers

1. **Service availability detection:** HTTP(S), TCP, ICMP, and supported protocols verify whether an endpoint or socket accepts connections, responds on time, and presents valid TLS certificates.
2. **Business flow detection:** chains multiple steps, passing extracted values from one step to the next to test business logic. HTTP 200 on a landing page does not prove orders succeed.
3. **Page performance/browser detection:** loads pages in a real browser, executes JavaScript, fetches assets, and tests UI interactions. Ideal for spotting missing buttons, broken third-party scripts, or blank renders.

Per **Cloud Monitor 2.0 — Site monitoring** docs, all three check types serve distinct purposes. Never rely on a single HTTP ping to declare a multi-step user journey healthy.

## 3. Illustrative Architecture on Alibaba Cloud

~~~mermaid
flowchart LR
    U["Simulated probe points\nSingapore / Hong Kong / other regions"] --> DNS["DNS / CDN"]
    DNS --> ALB["ALB / HTTPS"]
    ALB --> APP["Spring Boot application\nECS or ACK"]
    APP --> RDS["ApsaraDB RDS"]
    APP --> OSS["Object Storage Service"]
    U --> SYN["Cloud Monitor 2.0\nSynthetic Monitoring"]
    SYN --> ALERT["Alerts / on-call"]
    APP --> LOG["SLS: logs"]
    APP --> APM["ARMS: APM / traces"]
    SYN -. "correlate incident timestamps" .-> LOG
    SYN -. "investigate slow step" .-> APM
~~~

To simulate **Internet user experience**, probes must hit the real production hostname, traversing DNS, CDN/WAF, ALB, and application layers just like real customers. To monitor **internal VPC services**, select private/internal probe capabilities supported by the service; public Internet probes cannot reach private endpoints automatically.

**Observation-gap example:** if ALB gets misconfigured with an expired HTTPS certificate, ECS CPU stays low and application logs show zero errors. An external HTTPS synthetic probe immediately catches the TLS failure—proving why user-perspective probing matters.

## 4. Selecting Scenarios and Check Depth

A pragmatic strategy layers three tiers, each protecting a different objective:

| Tier | Sample task | Expectation | Example frequency |
| --- | --- | --- | --- |
| L0 — Availability | `GET /health/ready` via public hostname | HTTP 200, valid TLS, latency within limit | 1–5 minutes |
| L1 — Business correctness | Browse catalog → inspect product → query test cart | Valid data returned, no business error codes | 5–15 minutes |
| L2 — User journey | Sign in test account → add item → check totals → **simulated** order confirmation | UI/logic succeeds; triggers no real payments | 15–60 minutes |

Frequencies are illustrative designs. Tune based on criticality, cost, script stability, product limits, and detection-time requirements.

### 4.1. HTTP 200 Is Not Enough to Declare Success

Suppose an endpoint responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"errorCode":"OUT_OF_STOCK","data":null}
~~~

A check asserting only HTTP 200 marks this **PASS**, even though the purchase flow failed. Assert on **`success` field**, **`errorCode`**, **item count**, **currency**, or other domain conditions.

Conversely, HTTP 503 during checkout could stem from RDS, an API, ALB, or a payment sandbox. Synthetic probing provides the **detection signal**, which engineers then investigate via logs and traces.

### 4.2. Designing Low-Risk, High-Value Flows

Example journey tailored for **test/staging environments**:

| Step | Request / action | Minimum assertion | Cleanup required |
| --- | --- | --- | --- |
| 1 | `GET /api/health/ready` | HTTP 200, `status = UP` | None |
| 2 | `GET /api/products/sample` | HTTP 200, valid `productId` and price | None |
| 3 | Sign in synthetic account | HTTP 200, valid token/session | Logout/revoke session |
| 4 | Add sample item to cart | Succeeds; cart holds exact `productId` and quantity | Clear cart |
| 5 | Check quote/dry-run checkout | Correct total and currency, valid outcome | Cancel draft if created |
| 6 | Clean up test state | State restored to baseline | Confirm zero leftover test data |

These APIs are **illustrative application-defined endpoints**, not built-in Alibaba Cloud endpoints or mandatory signatures.

Never schedule tasks that **transfer money, place real orders, email real customers, deduct inventory, or issue legal invoices** just for monitoring. To exercise payment layers, use a **provider sandbox** or an explicit application-supported dry-run path tested separately.

### 4.3. Writing Strong Assertions

At every step, define expectations across four categories:

- **Protocol:** DNS/TCP/TLS succeed, expected HTTP status code.
- **Content:** JSON path/business fields valid, non-empty payload, expected UI elements present.
- **Timing:** total and per-step durations stay within team-defined budgets.
- **Consistency:** values extracted from earlier steps work in subsequent steps; never accept stale tokens or items from an earlier run.

For UI checks, prefer **stable** functional locators (such as ARIA roles or `data-testid`) over auto-generated CSS classes. Elements tied to animations, personalization, or A/B experiments make scripts brittle.

## 5. Creating Synthetic Tasks in Cloud Monitor 2.0

Alibaba Cloud exposes different screens across versions. For **Cloud Monitor 2.0**, Business Flow Detection docs outline:

1. Open **Cloud Monitor 2.0 Console** and select the right **workspace** and region.
2. Go to **Application Center → Synthetics Insights**.
3. Choose **Scheduled Probe Task → Create Task → Workflow Test**.
4. Name the task clearly, e.g., **shop-staging-checkout-flow**; set the interval and effective schedule if needed.
5. Under **Define Steps**, declare environment variables, click **Add Step** for each supported HTTP/service step, and insert wait steps only where business logic truly requires them. Specify validation assertions where supported by the step type and UI.
6. Select **detection points**, IP types, and regions; avoid enabling all regions at once during initial testing.
7. Finish creation; inspect execution history to see failing steps, timestamps, and probe locations. Next configure alert rules and recipients.

Documentation lists intervals such as **15 seconds, 1, 5, 15, 30, or 60 minutes** for Workflow Tests; availability, regional support, probe types, and billing must be checked on your live account. Menu labels may vary by console language.

For **single-endpoint checks**, use single-step site monitoring. For **interactive web pages**, check browser/page performance features under Synthetic Monitoring or Browser Tests for your version. If still using Cloud Monitor 1.0, entry points are typically **Network Analysis and Monitoring → Site Monitoring** or **Browser Tests**.

### 5.1. Passing Data Between Steps

Workflow Tests support environment variables and extracting response fields from one step for reuse in later steps. Per docs, the variable reference syntax is **`{{$.variable_name}}`**.

Expected logical flow example:

~~~text
Step 1: GET /api/products/sample
        Assert HTTP 200 and response.data.id is non-empty
        Extract response.data.id -> variable productId

Step 2: POST /api/synthetic/cart
        Body: { "productId": "{{$.productId}}", "quantity": 1 }
        Assert HTTP 200/201 and response.success = true
        Extract response.data.cartId -> variable cartId

Step 3: GET /api/synthetic/cart/{{$.cartId}}
        Assert response.data.totalAmount > 0 and quantity = 1

Step 4: DELETE /api/synthetic/cart/{{$.cartId}}
        Assert HTTP 200/204
~~~

This is a **journey specification**, not a JSON/YAML file to upload directly. Map JSON extraction, assertions, and HTTP methods into the console's step fields. If a step fails mid-flow, rely on backend TTL/idempotency cleanup—a final `DELETE` step will never run when an earlier step aborts.

### 5.2. Environment Variables and Secrets

- Separate **base URL**, **test product ID**, and **test user** by environment and region.
- Store passwords/tokens under **Encrypted Storage** when supported; use least-privilege, revocable accounts.
- Never embed secrets in URL query strings or shared documents; URLs appear in logs and run histories.
- For short-lived login tokens, extract a fresh token on every run instead of reusing expired tokens.

## 6. Browser Checks and UI Journeys

HTTP probes validate APIs well, yet miss JavaScript errors, broken selectors, unloaded product images, obscured buttons, or failing third-party scripts. **Browser tests** run inside a real browser to verify rendered results and asset load times.

**Cloud Monitor Browser Tests** docs describe creating tasks under **Network Analysis and Monitoring → Browser Tests**. Using PC script recording, users can record actions and add assertions such as "required element exists." Per documentation, **script recording** applies only to **PC browser tests**; do not assume identical support across all device types and browsers.

Illustrative UI journey:

~~~mermaid
stateDiagram-v2
    [*] --> HomePage
    HomePage --> SearchProduct: Search "sample book"
    SearchProduct --> ProductDetail: Open product
    ProductDetail --> Cart: Click "Add to Cart"
    Cart --> CheckoutReview: Verify item and total
    CheckoutReview --> [*]: Clean up test data

    HomePage --> Failed: Page fails to load
    SearchProduct --> Failed: Product missing
    ProductDetail --> Failed: Button unresponsive
    Cart --> Failed: Wrong quantity / price
~~~

**Example UI assertions:**

- Catalog page renders a heading and at least one product card.
- After searching, results include the prepared test item name/SKU.
- After clicking **Add to Cart**, the cart badge increments from 0 to 1 and the subtotal is non-zero.
- Navigation reaches confirmation review without placing a real order; if a sandbox checkout exists, verify simulated order status.
- Steps finish within agreed time budgets without unexpected errors.

Note: cookie banners, CAPTCHAs, WAFs, anti-bot gates, A/B layouts, and third-party ads can alter behavior. Coordinate with security teams to classify synthetic traffic, allowlist authorized probe IPs, or provide dedicated test routes rather than disabling protections for all users.

## 7. Key Metrics to Measure and How to Read Results

| Metric | Meaning | Example use |
| --- | --- | --- |
| Availability / success rate | Fraction of runs passing all assertions | Track regional availability |
| Response time | Endpoint or end-to-end flow latency | Spot hourly latency creep |
| DNS lookup time | Name resolution duration | Isolate DNS issues |
| TCP connection time | Socket handshake duration | Detect network/connection bottlenecks |
| TLS handshake | HTTPS negotiation health/cost | Catch certificate or protocol failures |
| HTTP status/error code | Response code or probe error code | Separate 5xx, timeouts, and DNS faults |
| Step duration | Duration of each individual step | Pinpoint workflow bottlenecks |
| Browser page metrics | Content load times, resource errors, render milestones where supported | Detect blank pages or slow images/scripts |
| Region/network | Probe location and network path | Distinguish regional vs. global outages |

**Illustrative availability formula** from synthetic data:

```text
availability (%) = (PASS runs / total runs with valid results) × 100
```

If 288 runs were scheduled, 285 returned valid results, and 282 passed, state the denominator explicitly when reporting:

- Over **285 valid results**: 282/285 ≈ **98.95%**.
- Over **288 scheduled runs** (counting three missing runs as failures): 282/288 ≈ **97.92%**.

Missing data requires investigation: schedules might be paused, probes down, permissions revoked, or collection broken. Never convert "missing" into "success." SLA/SLO policies must define missing-data handling and forbid mixing incompatible probe types arbitrarily.

### 7.1. Layer-by-Layer Error Interpretation

| Signal | Top hypothesis | Next checks |
| --- | --- | --- |
| DNS resolution fail | DNS records, probe resolver, regional resolution | DNS config, compare other probe locations |
| TCP timeout | Firewall/WAF, security group, routing, backend not listening | VPC/network, ALB, TCP probe results |
| TLS failure | Expired/mismatched cert, chain, protocol | Certificate Manager / TLS settings |
| HTTP 5xx | ALB/backend/app/dependency | ALB access logs, app logs, ARMS traces |
| HTTP 200 but assertion fail | Error returned in body, schema drift, stale test data | API contract, test data, logs via correlation ID |
| One region slow, others healthy | Regional DNS/CDN/routing/ISP issue | Breakdown by probe location |
| Browser fails while API probe passes | JS, HTML/CSS, static assets, third-party scripts | Browser test details, RUM, JS errors, SLS logs |

Probe error codes generated by CloudMonitor (e.g., DNS errors, timeouts, assertion failures) **are not necessarily server-returned HTTP status codes**. If DNS fails to resolve, no HTTP response exists. The product's "Error codes and status codes" reference clarifies both layers.

## 8. Impact-Based Alerting and Noise Reduction

Never send a Critical page on a single transient failure from one probe. Design rules around **persistence**, **blast radius**, and **actionability**.

Illustrative team-defined policy:

| Level | Illustrative condition | Response |
| --- | --- | --- |
| Warning | 2 consecutive slow runs from one probe within 10 minutes | Inspect trend and compare other regions |
| Critical | Checkout test fails 3 consecutive times across ≥ 2 probes | Immediately investigate purchase flow; cross-check RUM/logs |
| Operational | No probe results for 15 minutes when scheduled to run | Check scheduler, permissions, and probe points |
| Informational | Single transient error that auto-recovers | Log for noise analysis; do not page |

These are **rule templates**, not Alibaba Cloud defaults; multi-probe and multi-period condition support varies by alerting tool. If the console evaluates rules per metric series, implement grouping or cross-probe correlation in your incident management layer.

When configuring alerts, verify:

1. The rule targets the exact **task ID**, metric, region, probe scope, and schedule.
2. **Thresholds and persistence** match the task frequency; never configure "3 consecutive failures in 1 minute" on a task running every 15 minutes.
3. On-call groups/recipients are valid and reachable on the selected channels.
4. Titles/bodies specify **task, failing step, probe location, timestamp, impact, and runbook**.
5. Recovery logic, data lag, mute periods, and no-data handling are configured.
6. Safe alert testing in dev/test and delivery history verification are complete.

**Suggested runbook snippet:** "Synthetic checkout failed from Singapore/Hong Kong: check recent deployments, compare API health vs. browser tests, inspect ALB backend health, checkout traces, RDS logs, DNS/TLS, and test account data; initiate rollback only with evidence that a change caused the fault."

## 9. An End-to-End Incident Investigation

**Context:** A storefront runs on ECS behind ALB, storing sessions in Redis and order data in RDS. ECS CPU sits around 40%. After a deployment, `GET /` succeeds from all three probes, yet the "open product detail → add to cart" journey fails at step 2.

Observations:

1. Synthetic API probe gets HTTP 200 on the home page, while **`POST /cart/items`** returns body **`errorCode = SESSION_EXPIRED`**.
2. Browser tests show the test user redirected back to login after clicking Add to Cart. Since multiple regions see it, a local DNS glitch is unlikely.
3. ARMS traces for **`POST /cart/items`** point to session/auth rejection; SLS application logs reveal the cookie domain changed in the recent deploy.
4. Operations fixes the cookie configuration, verifies manually with the test account, and watches two to three consecutive synthetic runs pass.
5. Post-incident, the team adds explicit assertions for **session validity**, **cart item increment**, and dedicated alerts on that step.

This scenario reinforces a core rule: **an endpoint returning 200 does not prove users can complete a journey**. Synthetic probing detects customer-facing symptoms; confirming root cause still requires logs, traces, and change history.

## 10. Test Data, Access Control, and Safety

Multi-step synthetic scripts that **mutate state** change your system. Creating a cart, placing an order, or triggering an OTP every 5 minutes can distort inventory, pollute databases, rack up transaction fees, and trigger bogus alerts.

**Essential safety rules:**

- **Dedicated accounts:** create least-privilege synthetic users with no admin rights, synthetic data, and secret rotation.
- **Sandbox/dry-run:** execute payments only against sandboxes or backend-supported dry-run routes; never use real cards or bank accounts.
- **Idempotency:** tag every run with a unique ID so timeout retries never create duplicate transactions.
- **Cleanup:** purge test orders, carts, and sessions afterward, plus TTL cleanup when flows abort mid-run.
- **Traffic tagging:** mark synthetic requests/logs/traces—for example via an app-defined **`X-Synthetic-Test: 1`** header—and specify whether KPI dashboards exclude synthetic traffic.
- **Protect secrets:** use encrypted variables/secret managers where supported; never expose tokens in query strings, screenshots, or alert text.
- **Bound blast radius:** configure reasonable timeouts and retries so probes never accidentally launch stress tests, send real emails/SMS, or trigger paid APIs.
- **WAF coordination:** coordinate with security teams to allowlist authorized probe IPs rather than disabling protections globally.
- **Privacy compliance:** keep real PII out of test accounts and avoid logging sensitive request bodies.

### 10.1. Handling Retries Safely

A checkout request may succeed on the server while its response drops, prompting a probe retry. Without an **idempotency key**, retries risk duplicate orders. Where supported by your app, attach a unique key per probe cycle:

~~~text
Idempotency-Key: synthetic-<test-run-id>
X-Synthetic-Test: 1
~~~

This is an **application-implemented convention**. Alibaba Cloud does not automatically make `POST` APIs idempotent merely because this header is present.

## 11. Controlling Probe Counts and Cost

Run volume scales with task count, probe locations, and frequency. Rough estimate assuming one run per probe per interval:

~~~text
Runs/day ≈ tasks × probe_locations × (1,440 / interval_in_minutes)

Example:
1 workflow × 3 probes × (1,440 / 5 minutes)
= 864 runs/day
≈ 25,920 runs in 30 days
~~~

**Note:** this estimates **logical test runs**, not final billing units. Pricing varies by probe type, sub-steps, regions, plans/quotas, and timing. Browser tests generally cost more than simple HTTP checks. Review pricing and account usage before scaling out.

A balanced starting plan might run **L0 every 5 minutes from 2 regions**, **L1 every 15 minutes from 1–2 regions**, and **L2 every 30 minutes from 1 region**, later expanding to primary customer regions and shortening intervals for critical journeys. Adjust according to traffic and SLAs.

### 11.1. Note on Legacy ARMS Synthetic Monitoring

Alibaba Cloud documentation explicitly notes that starting **01/06/2024**, **ARMS Synthetic Monitoring** stopped allowing **new users** to activate pay-as-you-go or purchase subscription resources; existing enabled customers remain covered under service terms. The notice directs new customers to **CloudMonitor Network Analysis and Monitoring**.

Meanwhile, **Cloud Monitor 2.0** documentation covers **Synthetic Monitoring/Synthetics Insights** for proactive probing. For new deployments, verify the **exact product, region, activation availability, and billing plan on your account**—do not see the name "Synthetic Monitoring" and assume legacy **ARMS Synthetic Monitoring** can be activated. CloudMonitor 1.0/2.0 and legacy ARMS can differ in menus, permissions, and alerting pipelines.

## 12. Hands-On Lab: Designing and Verifying a Journey

**Context:** A storefront on Alibaba Cloud exposes a public HTTPS staging endpoint. Your account has permissions to view or create Synthetic Monitoring/Network Analysis and Monitoring tasks scoped to test environments.

**Task:** design 2 checks against the same app: a single HTTP check to verify API reachability and a business workflow verifying cart functionality.

### Part A — Design on Paper

1. Diagram **GET health → GET product → test login → add to cart → verify total → cleanup**.
2. Define PASS/FAIL criteria for every step, including at least one business-data assertion.
3. Distinguish shared reference data from per-run ephemeral test data.
4. Plan recovery for a disconnect between adding to cart and cleanup.
5. Pick at least two probe locations (if supported by product/account), e.g., near users and an external region; justify your choices.

### Part B — Safe Console Configuration

1. Verify availability and pricing for **Cloud Monitor 2.0 → Application Center → Synthetics Insights** or your account's active Network Analysis and Monitoring entry point.
2. Create a **single-step HTTP probe** targeting the staging endpoint with both status and body assertions where supported. Start with a gentle interval.
3. Create a **Workflow Test** with read-only steps (health + catalog) first to prove variable passing and assertions. Only add cart mutations once backend cleanup is verified.
4. Inspect run history; record **timestamps, probe locations, per-step statuses, response times, and error codes**.
5. Configure a Warning alert with a test recipient and runbook. Induce a controlled staging failure to verify both trigger and recovery.
6. Disable or delete the learning task afterward if no longer needed so it stops consuming probe runs.

### Part C — Learning Report

Include a concise summary table:

| Item | Example result |
| --- | --- |
| Journey | Health → Catalog → Cart test → Cleanup |
| Probes and interval | 2 probes; every 15 minutes (illustrative) |
| Key assertions | Status 200, matching `productId`, `totalAmount > 0` |
| Intentional fault test | Switched test `productId` to nonexistent ID |
| Observed outcome | Catalog/cart step FAIL; recorded response and timestamp |
| Remediation | Restored test data, reran, confirmed PASS |
| Remaining gaps | Does not cover real payments or every browser |

**Acceptance criteria:** Learner explains how an endpoint can appear healthy while a journey fails; builds a script with business assertions; reads results across probes; estimates run volume; and documents data/secret safety controls.

## 13. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Probing only `GET /` | Misses broken login, cart, and checkout | Add a workflow covering core business journeys |
| Checking only HTTP 200 | Error bodies still report PASS | Assert on JSON fields and app state |
| Using a single probe | Misses regional outages or false-alarms on probe network glitches | Use multiple representative probes when needed |
| Placing real orders every minute | Pollutes DB, incurs fees, drains stock, triggers false emails | Use sandboxes/dry-runs, idempotency, and cleanup |
| Retrying without unique keys | Creates duplicate records on lost responses | Pass run IDs and idempotent APIs |
| Browser locators tied to dynamic CSS classes | Tests break despite healthy UI | Pick stable locators; review after releases |
| Putting passwords in URLs | Leaks secrets in logs and history | Use encrypted variables and least privilege |
| Overly short intervals across too many regions | Inflates costs unnecessarily | Estimate runs; target key user regions |
| Equating synthetic probing with RUM | Misjudges real customer experience | Combine RUM, APM, and logs in investigations |
| Ignoring legacy ARMS activation cutoff | Plans fail on new accounts | Check current Cloud Monitor offerings and billing |

## 14. Self-Check Questions

1. Why can ECS CPU and HTTP health checks stay green while customers still cannot add items to their carts?
2. What distinguishes **HTTP site monitoring**, **workflow tests**, and **browser tests**?
3. With 2 probe locations running 1 task every 10 minutes, roughly how many runs occur per day?
4. How do you prevent recurring synthetic tests from creating duplicate real orders or emails?
5. Why must failures record the exact failing step, error type, timestamp, and probe region?
6. Will a bug affecting only real users on Safari necessarily be caught by a Chrome-based synthetic check?
7. When a scheduled run yields no result, why must it never be recorded as PASS?
8. Why must new users distinguish legacy ARMS Synthetic Monitoring from Cloud Monitor 2.0 Synthetic Monitoring?

**Hints:** (1) Health checks cover only part of the stack; business assertions are needed. (2) Single request, chained dependent requests, and real-browser UI checks. (3) 2 × 1,440 / 10 = **288 runs/day**. (4) Staging/sandboxes, dry-runs, idempotency keys, and cleanup. (5) Isolates faults and aligns with logs/traces. (6) No; coverage depends on browser/environment match. (7) Missing data requires separate investigation. (8) Activation rules and product surfaces differ.

## 15. Official References

Documentation below comes from the **Alibaba Cloud Documentation Center**. Some pages show CloudMonitor 1.0 and 2.0 paths side by side; verify against your console version, region, and account permissions:

1. [Cloud Monitor 2.0 — Site monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/site-monitoring/) — three probe types: availability, business flow, and page performance.
2. [Cloud Monitor 2.0 — Business Flow Detection](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/business-process-probing) — creating Workflow Tests, environment variables, and detection points.
3. [Cloud Monitor 2.0 — Synthetic Monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/synthetic-monitoring/) — feature overview in Cloud Monitor 2.0.
4. [Cloud Monitor — Public PC-based site monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-a-site-monitoring-task) — single-step HTTP(S), intervals, notifications, and detection points.
5. [Cloud Monitor — Assert business logic using script recording](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-a-browser-detection-task) — Browser Tests and UI assertions.
6. [Cloud Monitor — Site monitoring error codes and status codes](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/error-codes-and-status-codes) — distinguishing probe codes from HTTP responses.
7. [What is Cloud Monitor 2.0](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/what-is-cloud-monitor-2-0) — unified metrics, logs, traces, and events.
8. [ARMS — Discontinuation of Synthetic Monitoring Activation](https://www.alibabacloud.com/help/en/arms/product-overview/new-users-stop-opening-cloud-dial-test-announcement) — change affecting new users starting 01/06/2024.
9. [Cloud Monitor — Billing overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/billing-overview) — billing scopes for Network Analysis and Monitoring and Cloud Monitor.

---

**Takeaway:** Synthetic monitoring measures the ability to **complete critical tasks from a simulated user's perspective**, while RUM and APM/logs supply real-user and backend evidence. A probe's value comes from **meaningful assertions, representative coverage, actionable alerts, and safe test data**.
