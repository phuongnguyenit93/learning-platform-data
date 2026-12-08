# Validating Assumptions When Depending on External Systems

Code can pass every local test flawlessly yet fail when talking to a database, payment service, partner API, or message queue. The cause is often not just "flaky networks" but **implicit assumptions**: the service always responds fast, results always match the schema, data is never stale, repeated calls cause no side effects, or error statuses mean the same thing across every system.

In the **Reliability** chapter of **CODE_QUALITY_FUNDAMENTALS**, the goal is learning how to write source code that is **reliable, understandable, and easy to change**. This lesson focuses on surfacing, testing, and documenting assumptions whenever code depends on components the team does not fully control.

## 1. What Counts as an "External System"?

An external dependency is any component our code interacts with across an independent boundary—such as process, network, organizational, permission, or deployment-lifecycle boundaries:

- Partner APIs for payments, shipping, identity, or notifications.
- Other services inside the same company, even in the same repository if deployed independently.
- Databases, shared caches, object storage, and search engines.
- Message brokers, queues, and event-processing platforms.
- Identity providers, DNS, secret managers, and cloud platforms.
- Input files from another system or library packages with independent interfaces, versions, and release lifecycles.

"External" **does not necessarily mean third-party**. A microservice run by another team in the same company can still slow down, change schemas, drop connections, or deploy an unexpected version unknown to callers.

End-to-end reliability is constrained by how **dependencies coordinate**. An API returning HTTP 200 with wrong prices or outdated-version payloads can be just as damaging as a timeout.

## 2. Categories of Assumptions to Verify

| Category | Commonly overlooked assumption | Questions to verify |
| --- | --- | --- |
| **Availability** | Dependency is always up | During maintenance, regional outages, or disconnects, how does the flow behave? |
| **Latency** | Calls always return fast | Are per-call timeouts and an end-to-end time budget enforced? |
| **Communication contract** | Every response matches expected structure | Are API version, status codes, required fields, and unknown values clear? |
| **Business semantics** | "Success" means business work finished | How do "accepted," "processing," and "completed" differ? |
| **Consistency, freshness** | Data is always up to date | Are caching, async sync, and replication lag acceptable? |
| **Ordering and duplicates** | Events arrive once, in order | Can duplicates, delayed arrivals, or out-of-order events occur? |
| **Retries** | Resending a request is always safe | Does the call have side effects? Is there an idempotency key or dedup? |
| **Access control** | Tokens, permissions, and configs always work | What happens on expired tokens, permission changes, or cert rotation? |
| **Resource limits** | No rate or size caps | Are there rate limits, quotas, payload limits, and load controls? |
| **Time** | Clocks and time zones match | How do timestamps, TTLs, expirations, or clock skew affect behavior? |
| **Observability** | Causes are always diagnosable on failure | Are correlation IDs, metrics, and error codes available for reconciliation? |

Even **a single false assumption** can trigger failures in the caller. Verification is not about predicting every outage, but about identifying critical assumptions, gathering evidence, and defining safe behavior when they stop holding.

## 3. Distinguishing Known Facts from Assumptions

Consider the requirement: "Call the inventory service to check whether a product is in stock before continuing checkout."

There are at least four distinct statements:

1. **Requirement:** do not confirm a stock reservation without executing a valid reservation operation.
2. **Contract fact:** the stock-check API returns **IN_STOCK** or **OUT_OF_STOCK** on success.
3. **Assumption to verify:** stock-check data reflects a fresh enough state to display to customers.
4. **Unsafe assumption:** returning **IN_STOCK** means the order's stock is reserved and cannot be sold to someone else.

The fourth statement is wrong in many designs: **checking stock** and **reserving stock** are two separate operations. Right after checking availability, another order may reserve the unit first. A reservation protocol or conditional update is required to enforce the business invariant.

A verifiable assumption template:

> In [environment and timeframe], we assume [specific condition], based on [contract or measurements]. If [signal changes], review [handling] because [risk].

Example: "The inventory service is expected to respond within 2 seconds for 99% of requests during business hours per agreed SLO. If timeout rate exceeds alert thresholds for 15 minutes, evaluate capacity and apply load shedding." These numbers are illustrative; real thresholds must come from your system's agreements and measurements.

## 4. Contract Verification: Beyond Checking HTTP Status

Suppose an illustrative inventory API has this contract:

- `GET /v1/availability?sku=...` returns **200** with body `IN_STOCK` or `OUT_OF_STOCK`.
- **429** indicates rate limiting; may include `Retry-After`.
- **503** indicates temporary unavailability.
- **401/403** relates to authentication or authorization.
- Timeouts or connection errors provide no reliable answer about product availability.

This is a **hypothetical contract for the lesson**, not a universal standard for all APIs. In real integrations, read vendor docs and confirm behavior, especially for **404**, **202**, or payload structure.

### What to check for every endpoint

- **Inputs:** data types, character encoding, required fields, length limits, validity rules.
- **Outputs:** data types, optional fields, new enum values, cross-field constraints.
- **Status codes:** success, caller errors, rate limits, transient errors, non-retryable errors.
- **Versioning:** upgrade paths, deprecated fields, backward compatibility, migration windows.
- **Freshness:** point in time represented, caches or async propagation.
- **Side effects:** whether re-calling writes data, charges money, creates orders, or sends notifications twice.
- **Limits:** timeouts, rate limits, response sizes, quotas, concurrency caps.
- **Security:** auth issuance, key rotation, TLS verification, what may be logged.

Never treat "syntactically valid response" as "semantically right." The string `IN_STOCK` can parse cleanly yet does not confirm inventory was reserved.

## 5. Java Example: Turning Dependencies into Explicit Behavioral Boundaries

The goal is never conflating "out of stock" with "do not know if stock is available." When calling the service fails, the system should represent **UNKNOWN** and then apply the appropriate business policy.

The example below uses Java 11+ and the illustrative API above. The endpoint comes from config, has a complete path, and **no query or fragment**.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

enum Availability {
    IN_STOCK,
    OUT_OF_STOCK,
    UNKNOWN
}

final class InventoryClient {
    private final HttpClient httpClient;
    private final URI endpoint;

    InventoryClient(URI endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint, "endpoint");
        if (!endpoint.isAbsolute() || endpoint.getRawQuery() != null
                || endpoint.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "endpoint must be an absolute URI without query or fragment");
        }

        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
    }

    Availability lookup(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        String encodedSku =
                URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(endpoint + "?sku=" + encodedSku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "text/plain")
                .GET()
                .build();

        try {
            HttpResponse<String> response = httpClient.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            return decode(response.statusCode(), response.body());
        } catch (IOException e) {
            // Do not deduce OUT_OF_STOCK from connection errors.
            // Production code should emit appropriate metrics/logs.
            return Availability.UNKNOWN;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Stop the canceled thread instead of continuing the workflow.
            throw new IllegalStateException(
                    "Inventory lookup was interrupted", e);
        }
    }

    static Availability decode(int statusCode, String body) {
        if (statusCode != 200 || body == null) {
            return Availability.UNKNOWN;
        }

        switch (body.trim()) {
            case "IN_STOCK":
                return Availability.IN_STOCK;
            case "OUT_OF_STOCK":
                return Availability.OUT_OF_STOCK;
            default:
                // 200 with unexpected body is still an untrustworthy response.
                return Availability.UNKNOWN;
        }
    }
}
~~~

Notes on choices in the example:

- **Connect timeout** bounds establishing the TCP connection; **request timeout** bounds one HTTP request in the Java API. Neither automatically sets a budget for the whole business workflow.
- **UNKNOWN** represents missing reliable evidence; it differs from **OUT_OF_STOCK**, which is a definite business conclusion.
- **200 with an unexpected body** is still a contract anomaly. Production systems need controlled logs, metrics, and alerts if frequent.
- **401/403, 429, and 503** all map to UNKNOWN at this simplified boundary, yet **causes must be classified separately in observability and orchestration layers**. Auth/permission errors typically should not be retried like transient network errors.
- The snippet omits response-size caps, advanced connection management, monitoring, and retries. Production adoption requires adding controls matched to risk.

### Why not turn UNKNOWN into OUT_OF_STOCK or IN_STOCK?

Returning **OUT_OF_STOCK** on timeout falsely tells customers the item is gone. Returning **IN_STOCK** on timeout lets the workflow proceed without evidence. A UI might display "Unable to verify stock, please try again" or keep the order pending. Exact rules belong to the domain; the key is **preserving uncertainty** up to the layer authorized to decide.

Even **IN_STOCK** only communicates probable availability, never substituting for a concurrency-controlled **reservation** at checkout.

## 6. Testing Assumptions with Deliberate Failure Cases

Testing only "API returns 200 with valid data" skips most situations that affect reliability.

| Simulated scenario | Assumption tested | Expected behavior |
| --- | --- | --- |
| **200, IN_STOCK** | Valid response contract | Returns IN_STOCK |
| **200, OUT_OF_STOCK** | Full business values | Returns OUT_OF_STOCK |
| **200, empty/unknown body** | Tolerates bad schema or new enum version? | Returns UNKNOWN, records contract violation |
| **429 with Retry-After** | Honors rate limits? | Stops hammering; coordinates retry per policy |
| **503, 502** | Handles transient faults? | Controlled response; retries only if safe |
| **401, 403** | Credentials and permissions always valid? | Classifies config/auth error; no infinite retries |
| **Timeout / DNS / TLS error** | Connections always succeed? | UNKNOWN or controlled error, never hangs forever |
| **Oversized response** | Input size bounded? | Bounds read/memory and rejects per policy |
| **Stale values** | Can data freshness be trusted blindly? | Displays timestamp/version or refreshes per contract |
| **Concurrent requests** | Resource contention or load caps? | Remains business-accurate, no overwrites or overload |
| **Resending write after timeout** | Do retries duplicate side effects? | Deduplicates or reconciles before deciding |
| **Duplicate and out-of-order events** | Queue guarantees exactly-once and order? | Idempotent handling, versioning, or ordering logic |

### Unit-testing contract decoding

You can test decoding without network calls. These tests use JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class InventoryClientTest {
    @Test
    void acceptsKnownBusinessResponses() {
        assertEquals(
                Availability.IN_STOCK,
                InventoryClient.decode(200, "IN_STOCK"));

        assertEquals(
                Availability.OUT_OF_STOCK,
                InventoryClient.decode(200, "OUT_OF_STOCK"));
    }

    @Test
    void doesNotTreatUnknownPayloadAsStock() {
        assertEquals(
                Availability.UNKNOWN,
                InventoryClient.decode(200, "MAYBE"));
        assertEquals(
                Availability.UNKNOWN,
                InventoryClient.decode(200, ""));
    }

    @Test
    void doesNotTurnHttpFailuresIntoBusinessFacts() {
        assertEquals(
                Availability.UNKNOWN,
                InventoryClient.decode(429, "IN_STOCK"));
        assertEquals(
                Availability.UNKNOWN,
                InventoryClient.decode(503, "OUT_OF_STOCK"));
    }
}
~~~

This suite tests **response decoding** only; it does not verify timeouts, TLS, DNS, or `HttpClient` behavior. For integration testing, use stub/mock HTTP servers to return error codes, delay responses, or drop connections. Contract tests with providers catch schema drift; production-like environments catch limit and config mismatches.

Also test **caller behavior**: when stock is UNKNOWN, does ordering stop cleanly, how does the UI notify users, are partial writes avoided, and are useful metrics emitted?

## 7. Extra Caution with Retries and Side Effects

A common yet dangerous assumption is: "If no response came back, the request wasn't processed."

For **write** operations, timeouts can happen **after the server completed the side effect** yet before the response reached the caller. Example:

1. Order service sends a payment-creation request.
2. Payment system records the transaction successfully.
3. Network drops before Order service receives the response.
4. Order service retries with a new request lacking deduplication.
5. Risk of creating a duplicate transaction if the API lacks idempotency.

Therefore, distinguish:

- **Success:** reliable evidence the operation completed.
- **Definite failure:** evidence the operation was rejected with no side effects per contract.
- **Undetermined outcome:** insufficient information to claim success or failure.

For side-effecting tasks, verify the **idempotency contract**, unique request keys, retry policies, transaction-status queries, and reconciliation processes. Never assume all POST calls are safe to retry. For read-only GET calls, retries are easier to justify yet still require attention to load, quotas, timeouts, and provider overload.

### What a retry policy must answer

- **Which errors are retried?** Timeouts, 503, or 429 may qualify depending on the API; 400 from bad data usually does not.
- **How many max attempts?** Avoid infinite loops and retry storms.
- **How long to wait?** Use exponential backoff with jitter; honor `Retry-After` when required by contract.
- **What is the overall deadline?** Combined retries must not blow the caller's acceptable budget.
- **Are side effects deduplicated?** Payments, order creation, and notifications require explicit safeguards.
- **What happens when attempts run out?** Return undetermined state, route to reconciliation, or fail per contract.

Illustrative decision diagram:

~~~mermaid
flowchart TD
    A[Call external dependency] --> B{Reliable response received?}
    B -- Yes --> C{Matches contract and semantics?}
    C -- Yes --> D[Apply business result]
    C -- No --> E[Log contract error and handle safely]
    B -- No --> F{Does call have side effects?}
    F -- Yes --> G[Check idempotency or reconcile]
    F -- No --> H{Transient error and deadline left?}
    G --> I{Retry confirmed safe?}
    I -- Yes --> H
    I -- No --> J[Keep undetermined state]
    H -- Yes --> K[Backoff, bound retries, then retry]
    H -- No --> J
    K --> A
~~~

This diagram serves as a thinking guide; for errors unfixable by retries—such as incompatible schemas or denied access—investigate the root cause instead of resending.

## 8. Checking Assumptions About Data and Time

External services can return **validly formatted data that is not what you assumed**.

### 8.1. Freshness and consistency

If an API uses caching, an "in stock" record may reflect a snapshot from seconds ago. Clarify:

- What maximum update lag is acceptable?
- Do responses include timestamps, versions, or ETags to spot stale data?
- Are `read-your-writes`, consistent reads, or transactions required?
- Must a business decision re-verify state at commit time?

If freshness only serves display, "at most 30 seconds stale" might be acceptable. If used to finalize payments or reserve stock, correctness may demand stricter protocols.

### 8.2. Clocks, time zones, and ordering

Timestamps from different systems may use different time zones or skewed clocks. Never use event-receipt time as definite proof one event occurred after another. When business ordering matters, define sequence numbers, versions, or proper synchronization.

A message broker may guarantee ordering **within each partition**, not necessarily across all partitions. Delivery guarantees like "at least once" and "at most once" change how duplicates, message loss, and retries are handled. Read the exact contract of the broker in use.

### 8.3. Missing fields, unknown values, and new versions

Services can add new business states, make fields optional, or change units. Code must not default every unknown value to an existing valid value.

For example, when an API adds status `RESERVED`, older clients cannot silently treat it as `IN_STOCK` unless the contract specifies that. You may need controlled rejection, version upgrades, or updated handling based on confirmed business rules.

## 9. Limiting Blast Radius When Dependencies Fail

You cannot control every external service's uptime, yet you can control **how far failures spread**:

| Measure | Purpose | Attention points |
| --- | --- | --- |
| Per-call timeout and flow deadline | Never wait forever | Too short causes false failures; too long causes stalls |
| Bounded retry with backoff | Recover from transient faults | Avoid overloading the dependency further; protect side effects |
| Bulkhead / concurrency limit | Stop one dependency from exhausting threads/connections | Limits must be backed by load evidence |
| Circuit breaker | Stop sending traffic when repeated errors exceed threshold | Requires open/close rules and monitoring |
| Conditional cache or fallback | Maintain partial functionality on failure | Never serve stale data where immediate accuracy is required |
| Queues and async processing | Decouple acceptance from execution | Track state, duplicates, and dead letters |
| Idempotency / reconciliation | Limit duplicate side effects and ambiguous outcomes | Bind to proper keys, scopes, and state retention |
| Config, cert, permission hygiene | Avoid environment-change outages | Rotate and audit before expiration |

**Fallbacks must fit semantics.** When recommendations fail, hide recommendations. When quota or auth checks fail, never default to permitting the action just to keep the UI "working."

Stacking multiple mechanisms simultaneously also adds complexity. For example, retrying at three separate layers can multiply calls into a load storm even though each layer caps at "max three." Establish a **single orchestration point** or coordinate retries cleanly across layers.

## 10. Evidence to Gather When Validating Assumptions

Never rely solely on "the partner promised high stability." Assumptions can be checked via multiple sources:

1. **Formal contracts:** endpoint docs, SLA/SLO, rate-limit policies, versioning, and state rules.
2. **Contract and integration tests:** valid responses, new enum values, missing fields, 4xx/5xx errors, timeouts.
3. **Operational metrics:** success rates, p95/p99 latency, timeout frequency, retry counts, and contract errors.
4. **Controlled fault injection:** disconnect links, inject latency, lower quotas, send duplicate or out-of-order messages.
5. **Change notices:** provider advisories, version deprecation schedules, certificate rotations, and API governance.
6. **Business evidence:** reconciliation of orders, payments, inventory states, and real discrepancies.

When measuring, separate:

- **Application error rate** vs **dependency error rate**.
- **Technical failures** vs **valid business rejections** (e.g., out of stock).
- **Single-call latency** vs **end-to-end flow latency**.
- **Failure detectability** vs **business recoverability**.

A metric like `external_inventory_unknown_total` helps spot trends; categorize reasons such as timeout, HTTP status, and invalid payload without placing sensitive data in metric labels. For transaction errors, logs with proper correlation IDs and reconciliation tables beat dumping full requests containing personal info.

## 11. Template for Recording Assumptions and Review Triggers

A brief record tells incoming engineers what has been verified, what remains uncertain, and when to revisit.

~~~markdown
### Dependency: <API/system name>
- Purpose and business flow:
- Caller-side owner or team:
- Active contract/version:
- Assumption A1: <statement, scope, timeframe>
- Evidence: <docs, tests, metrics, verification date>
- Confidence: <verified / estimated / unconfirmed>
- Impact if A1 fails:
- Behavior on timeout, contract violation, insufficient data:
- Retry: <conditions, cap, deadline, idempotency>
- Mitigation and recovery capability:
- Review trigger signals: <metrics/thresholds/events>
- Monitor owner and review cadence:
- Decisions requiring change when trigger fires:
~~~

Applied to the inventory API:

> **Assumption:** the stock-status endpoint returns either `IN_STOCK` or `OUT_OF_STOCK` on HTTP 200. **Evidence:** active API contract version and contract tests. **Impact if wrong:** client misinterprets state, misleading customers. **Behavior:** unknown values map to `UNKNOWN`, and reservations must never finalize on this output. **Review trigger:** partner adds statuses, bumps API version, or invalid-response metric spikes. **Action:** verify updated contract, extend state model, and test before changing checkout flow.

When assumptions change, **update the primary record** and link old decisions to new ones; avoid patching one code branch without documenting the semantic change.

## 12. Common Pitfalls

**"HTTP 200 means it's trustworthy."** False. Check schema, business meaning, freshness, and consistency conditions as needed.

**"If it timed out, the operation didn't run."** You cannot conclude that for requests with side effects; status lookup or reconciliation may be necessary.

**"More retries always improve reliability."** False. Unbounded retries trigger load storms and duplicate side effects; some errors cannot be fixed by retrying at all.

**"Mocks returned right data, so integration is safe."** Mocks test logic against simulated payloads. They do not prove real contracts, TLS, auth, quotas, latency, or version changes behave as expected.

**"Using a cache keeps the app running so it's always good."** Caches aid availability, yet stale data can break correctness. Fallbacks need clear acceptance criteria.

**"An internal company dependency needs no contract."** Whenever two components deploy independently, changes on one side can break the other. Maintain contracts, versioning, and compatibility tests.

**"Having metrics means errors are handled."** Metrics enable detection, yet without thresholds, owners, and recovery workflows, incidents still linger.

**"UNKNOWN is the same as OUT_OF_STOCK."** False. One is a business fact; the other is missing evidence. Merging them destroys critical error-handling context.

## 13. Applied Exercise

An ordering service calls a payment API. After 2 seconds with no response, the software creates a brand-new payment request with a different transaction ID. The team says: "No response means the previous one failed."

Analyze:

1. Which unproven assumption is being relied upon?
2. What is the worst-case consequence if that assumption is false?
3. What evidence and safeguards should be added?
4. Which business status should be returned while the outcome remains unknown?

**Hints:**

- The assumption "timeout equals transaction not recorded" **is unproven**.
- Risk of double-charging or creating two transactions for the same intent.
- Verify the payment provider's idempotency contract, use a stable transaction key tied to the payment intent, query status or reconcile; retry only per confirmed safe policy.
- While unknown, hold a **pending verification / undetermined** status instead of asserting failure and issuing a new transaction. Exact completion steps depend on the payment gateway contract and business rules.

## 14. Pre-Production Checklist

Before launching any external dependency integration, answer:

- **Contract:** are inputs, outputs, status codes, versions, and business meanings clear?
- **Timing:** do per-call timeouts and end-to-end deadlines match user expectations?
- **Failures:** on 429, 503, timeouts, malformed data, or lost permissions, what does the system do?
- **Retries:** does the operation have side effects, idempotency, and retry caps?
- **Data:** are freshness, duplicates, ordering, and consistency requirements confirmed?
- **Safety:** could fallbacks distort results, leak data, or bypass authorization?
- **Evidence:** are contract tests, fault tests, and measurements in place?
- **Operations:** do metrics, logs, owners, and reconciliation/recovery plans exist?
- **Future:** what signals trigger re-evaluating assumptions or upgrading contracts?

Reliability does not come from believing external systems **will always behave properly**. It comes from knowing **what you rely on, what evidence backs it, where the limits lie, and how the system reacts when assumptions break**. That is also how code in **CODE_QUALITY_FUNDAMENTALS** becomes reliable at runtime, clear to read, and easy to adapt when dependencies or business rules evolve.
