# Retrying to Another Replica and Request Idempotency

> Chapter: Load Balancing — Module: SPRING_CLOUD_KUBERNETES.

When a request to Pod A fails, retrying against Pod B can help the application survive a localized error. However, the client not receiving a response does not mean Pod A never processed the request. If A already created an inventory reservation and then the connection dropped, resending to B can create another reservation and deduct stock a second time.

Therefore, retries must answer two questions at once: where the next attempt goes, and whether repeating the operation causes unintended business side effects. Spring Cloud LoadBalancer supports instance selection and policy-based retries; the application must still design idempotency for business operations.

This lesson uses `order-service` calling `inventory` in the `shop` namespace. The retry config section illustrates a **read-only GET** path. The reservation section uses POST to analyze deduplication design, without assuming POST is safe under the same config.

## 1. Distinguishing one operation from multiple attempts

A logical operation is what the caller intends to perform, such as “reserve two items for order O-128.” An attempt is one request transmission made to carry out that operation.

```text
Logical operation: reserve inventory for O-128
    attempt 1 → Pod A → client times out
    attempt 2 → Pod B → client receives result
```

Two attempts must not be interpreted as two independent reservation intents. If the server does not recognize they belong to the same operation, it may quite legitimately process both under existing logic.

Distinguish further:

| Mechanism | What it does |
| --- | --- |
| Retry | Performs another attempt after selected error conditions |
| Load balancing | Picks a target from the candidate instance set |
| Avoiding previous instance | Prefers another candidate in retry context when available |
| Circuit breaker | Controls continued calling based on error state per policy |
| Idempotency | Keeps the business effect of repeated operations within defined bounds |

Retry does not permanently mark a Pod as broken, does not replace Kubernetes readiness, and does not provide an “exactly-once processing” guarantee by itself.

## 2. The dangerous scenario: committed yet response lost

```mermaid
sequenceDiagram
    participant C as order-service
    participant A as inventory Pod A
    participant DB as Shared data store
    participant B as inventory Pod B
    C->>A: POST reserve inventory, operation O-128
    A->>DB: Create reservation R-1 and update stock
    DB-->>A: Commit succeeds
    A--xC: Response fails to reach client
    Note over C: Client only knows it timed out
    C->>B: Retry same reservation intent
    Note over B,DB: Without deduplication, may create R-2
```

A client has at least three possibilities to consider upon timeout:

1. The server never received the request.
2. The server is still processing it.
3. The server finished processing, yet the response failed to reach the client.

Switching Pods does not help the client distinguish those three states. Canceling the wait on the client also does not roll back a committed transaction or guarantee the server stopped processing.

This is why write operations require a result-recovery or deduplication protocol. Increasing replica count only increases places that can receive requests; it does not solve uniqueness of business side effects.

## 3. What does “another instance” mean in Kubernetes?

According to [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html), POD and SERVICE modes have different target sets.

### 3.1. POD

On the POD path, DiscoveryClient supplies endpoint instances. With a typical backend, the client may select `10.244.1.10:8080` first and `10.244.2.11:8080` next.

In this context, changing `ServiceInstance` can correspond to changing the actual Pod. Inspect endpoint addresses and Pod identities to confirm.

If the candidate set holds only one instance, there is no other replica to shift to. If the discovery cache holds stale data, a retry may also pick a failed or terminating target.

### 3.2. SERVICE

On the SERVICE path, the instance chosen on the Spring side can be the DNS address of a Kubernetes Service:

```text
inventory.shop.svc.cluster.local:80
```

Behind that address, Kubernetes networking selects the backend for the connection. Re-selecting a ServiceInstance is not a guarantee of picking a different Pod.

When only one Service candidate exists, Spring has no Pod list to directly exclude the Pod that just failed. Connection reuse, session affinity, and dataplane behavior can also send subsequent calls to the same backend.

| What must be proved | POD | SERVICE |
| --- | --- | --- |
| Spring side picked a different target | Compare selected endpoints/instances | Compare selected Services |
| Final backend is a different Pod | Can cross-check with endpoint | Must observe actual backend |
| No duplicate business side effects | Requires idempotency mechanism | Still requires idempotency mechanism |

Do not treat switching from POD to SERVICE as a duplicate-execution safeguard.

## 4. Same-instance retry vs. next-instance retry

Spring Cloud LoadBalancer distinguishes two limits:

- `max-retries-on-same-service-instance`: retries on the already selected instance.
- `max-retries-on-next-service-instance`: retries going through a subsequent instance selection.

These numbers count retries, not the initial request. With a policy of zero same-instance retries and one next-instance selection:

```text
Initial request: 1
Same-instance retries: 0
Next-selection retries: max 1

→ max 2 attempts at this LoadBalancer retry layer
```

The limit above excludes retries in gateways, service meshes, HTTP transports, SDKs, or external callers. When those layers exist, account for and observe them separately.

The [Retrying Failed Requests](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#retrying-failed-requests) documentation describes `RetryAwareServiceInstanceListSupplier` to avoid the previously selected instance when other candidates exist. The relevant property is:

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        avoid-previous-instance: true
```

This operates within the retry context, not as a shared blocklist across all requests. Nor does it guarantee every attempt in a long chain hits a never-before-tried Pod: after A then B, a later selection may return to A depending on policy and candidate set.

When using a custom supplier, verify the supplier chain receives the request context and still preserves previous-instance avoidance.

## 5. Sample configuration for a read-only GET path

Example using reactive WebClient and the Fabric8 starter in a Spring Boot project with a compatible Spring Cloud BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

The illustrative application uses this policy solely to read `inventory` data. Cross-check properties against the documentation branch matching your project's version suite before deploying:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        primary-port-name: http
        include-not-ready-addresses: false
      loadbalancer:
        mode: POD
    loadbalancer:
      retry:
        enabled: true
        max-retries-on-same-service-instance: 0
        max-retries-on-next-service-instance: 1
        avoid-previous-instance: true
        retry-on-all-operations: false
        retry-on-all-exceptions: false
        retryable-status-codes:
          - 503
        backoff:
          enabled: true
          min-backoff: 50ms
          max-backoff: 200ms
          jitter: 0.5
```

Values are lab choices, not universal recommendations for every system.

### Meaning of the decisions

| Configuration | Purpose in the example |
| --- | --- |
| `mode: POD` | Provides endpoint-level visibility when trying another replica |
| Same-instance retries = 0 | Does not proactively spend retry attempts on the same target |
| Next-selection retries = 1 | Keeps attempt count at the LoadBalancer layer small |
| `avoid-previous-instance: true` | Avoids the just-chosen target when another candidate exists |
| `retryable-status-codes: [503]` | Illustrates an intentionally selected transient status code |
| Bounded backoff with jitter | Spaces out retries and reduces synchronized bursts across callers |
| Do not retry all exceptions | Avoids turning config, programming, or business errors into retry triggers |

HTTP 503 does not guarantee a write operation did not occur. In a truly read-only GET example, repeating requests is easier to control; for POST, evaluate its own contract.

### Scope and implementation nuances

The example uses global configuration for the lab application. In applications with multiple service IDs, evaluate and scope per client, such as the `spring.cloud.loadbalancer.clients.<serviceId>.retry` prefix on supported versions.

Retry enablement differs between reactive WebClient and blocking RestTemplate. With WebClient, this lesson explicitly enables retry properties; do not add Spring Retry and assume it drives the same reactive path. Nor should you assume every HTTP client uses this policy.

`retry-on-all-operations: false` avoids broadly extending retries across methods. Do not treat this property as an ironclad guard against repeating POST across every error branch. For instance, the [reactive implementation in Spring Cloud Commons 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-commons/src/main/java/org/springframework/cloud/client/loadbalancer/reactive/RetryableLoadBalancerExchangeFilterFunction.java) checks the HTTP method in the status-code branch and filters exceptions in a separate branch.

Therefore, for write operations without a deduplication contract, use a controlled client path that does not auto-retry that operation; verify both the status-code branch and exception branch against the actual implementation. Do not inspect a single boolean and conclude POST is protected.

Backoff is enabled with `true` in the example; the property structure and backoff application appear in [Commons 5.1.0 LoadBalancerProperties](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-commons/src/main/java/org/springframework/cloud/client/loadbalancer/LoadBalancerProperties.java).

## 6. WebClient exposing only read operations

Declare a LoadBalancer-integrated builder and configure connect and response timeouts:

```java
package example.retry;

import java.time.Duration;

import io.netty.channel.ChannelOption;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

@Configuration(proxyBeanMethods = false)
public class InventoryReadConfiguration {

    @Bean
    @LoadBalanced
    WebClient.Builder inventoryReadWebClientBuilder() {
        HttpClient transport = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 200)
                .responseTimeout(Duration.ofMillis(500));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(transport));
    }
}
```

Client with only a GET method:

```java
package example.retry;

import java.time.Duration;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public class InventoryReadClient {

    private final WebClient client;

    public InventoryReadClient(
            @LoadBalanced WebClient.Builder inventoryReadWebClientBuilder) {
        this.client = inventoryReadWebClientBuilder
                .baseUrl("http://inventory")
                .build();
    }

    public Mono<String> stock(String sku) {
        return client.get()
                .uri("/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofMillis(1500));
    }
}
```

These classes sit within the component scan scope of a Spring Boot application configured for discovery. The backend must expose `GET /stocks/{sku}`, valid Service and endpoints, plus proper discovery read permissions and network connectivity.

The address `http://inventory` is the service ID for the integrated builder. If replaced with a previously selected Pod IP and pinned to that URL, an external HTTP retry mechanism lacks the information needed to switch replicas.

Do not wrap the example in `.retry()` or `.retryWhen(...)` just “to make sure retries happen.” That can add an independent retry loop, pushing total attempts above the limit configured in LoadBalancer.

Per [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html#_timeout_configuration), connect timeout, response timeout, and whole-chain timeout have different scopes. `responseTimeout` should not be treated as a bound on an entire attempt including pool wait, DNS resolution, and other stages.

`.timeout(1500ms)` at the end of the example bounds the wait time of this result chain, including retries inside it. It does not guarantee every timeout triggers a retry in the LoadBalancer filter, nor does it guarantee the server stops processing when the client stops waiting.

An error occurring while reading the body after the filter already received the response may fall outside the filter's retry scope. Confirm the actual exception location and type before widening policies.

## 7. Choosing which errors are worth retrying

| Situation | How to weigh it |
| --- | --- |
| Connection to an endpoint cannot be established | May be a local fault; consider bounded retry if targets and time remain |
| Transient 503 on one replica | Can retry per endpoint contract; still evaluate idempotency |
| Response timeout | Processing outcome may be unknown; writes need deduplication or status query |
| 400 due to invalid input | Fix the request; repeating the identical request usually does not help |
| 401/403 due to credentials or permissions | Fix auth/authz configuration; do not sweep across Pods |
| 404/409 per business rules | Handle per API contract; do not assume infrastructure error |
| 429 or shared dependency failure | Consider load limits, server directives, and retry budget |
| Decode error or response schema mismatch | Check compatibility; switching Pods may just hide deployment skew |

Do not retry all 5xx responses uniformly. If both A and B depend on the same overloaded database, switching Pods does not remove the cause and adds load to the database.

If an API supplies `Retry-After`, the policy must understand that directive and remaining deadline. Merely adding 429 or 503 to the retryable status list does not prove the client automatically waits for `Retry-After`.

Exceptions must also be classified per actual client: transport errors may be wrapped inside another exception. When retries are exhausted, the surfaced error may also be a wrapper exception. Never convert every exception into default success data, because the caller loses information about uncertain outcomes.

## 8. Idempotency is a property of the intended effect

Per [HTTP Semantics, RFC 9110 section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2), idempotency means multiple identical requests have the same intended effect on the server as a single request. It does not require byte-for-byte identical responses.

Examples:

| Operation | Idempotency analysis |
| --- | --- |
| GET reading stock | Has idempotent semantics when the API truly only reads per contract |
| PUT setting resource state to a definite value | Can repeat the same intent without compounding effects |
| DELETE the same resource | Has idempotent semantics even though later calls may return a different status |
| POST creating a new inventory reservation | By default risks creating another reservation per call |
| PATCH “increment quantity by 1” | Repeating can add multiple times; not inherently idempotent |

A GET coded to “read and decrement stock” is still unsafe to repeat despite its GET method name. Conversely, a POST can be made deduplicating via an application-level protocol; changing the method name alone does not create that protocol.

For PUT or DELETE in systems with concurrent updates, also determine whether an older request may overwrite a newer update. Versions or preconditions like `If-Match` provide concurrency control; this is an extra concern beyond re-sending the same request.

### Idempotency does not mean identical responses

The first DELETE may return 204 and the next 404, while the desired final state remains that the resource is deleted.

For a reservation-creation API that replays prior results, the contract can specify replaying the same reservation ID and business payload. Headers such as processing timestamp or trace metadata may differ. Specify what stays invariant instead of demanding “two strictly identical HTTP responses.”

## 9. Designing POST with a shared idempotency key

Example application API convention:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: op-6ef56488-42f4-4f40-a664-b0ac85645233

{
  "orderId": "O-128",
  "sku": "SKU-42",
  "quantity": 2
}
```

`Idempotency-Key` here is an application-designed API contract. Spring Cloud Kubernetes does not automatically store keys or prevent duplicate records when it sees this header.

### 9.1. Generating a key once per logical operation

The caller generates the key when initiating the reservation intent and keeps that same key across attempts, including re-submissions after caller process recovery while the operation is still tracked.

```text
Start operation O-128
    key = generated once
    payload = fixed for the operation

attempt 1 → same key, same payload
attempt 2 → same key, same payload
recovery query → references the same operation
```

If a fresh UUID is generated inside each retry iteration, the server sees distinct operations. If the user genuinely requests an additional independent reservation, the caller needs a new key for the new intent.

A key does not replace access control. The server still authenticates the caller and checks whether the caller is authorized to execute the operation or read its result.

### 9.2. Scoping the key

A deduplication record can be keyed by:

```text
(tenant or valid principal, operation type, idempotency key)
```

For example, operation type `CREATE_RESERVATION_V1`. Never use global keys in a way that allows different tenants to accidentally collide on or guess each other's results.

The server stores a fingerprint of meaningful payload fields: order ID, SKU, quantity, and fields affecting business semantics. Data canonicalization and fingerprint versioning must be explicit; do not hash raw JSON with arbitrary key ordering and treat equivalent representations as different.

Same key with a semantically different payload must be rejected or handled per a documented conflict contract. Never replay the old result as if the new request had been executed.

### 9.3. Every Pod must see the same deduplication state

```mermaid
flowchart LR
    C["Caller keeps same key"] --> A["Pod A"]
    C --> B["Pod B"]
    A --> S["Shared data store with unique constraint"]
    B --> S
```

A `ConcurrentHashMap` in Pod A will not help Pod B recognize the earlier request. In-memory caches are also lost on Pod restarts or replica scaling.

You need a storage and coordination mechanism aligned with business boundaries. When reservations live inside a transactional database, placing the deduplication record and stock changes in the same database provides atomicity.

ConfigMap is not a store for per-request idempotency keys. Secret is not a transaction store for operation outcomes either. Configuration Watcher serves configuration updates, not coordinating two Pods handling the same intent.

## 10. Server-side deduplication transaction example

Illustrative PostgreSQL schema:

```sql
CREATE TABLE reservation_idempotency (
    tenant_id       varchar(100) NOT NULL,
    operation       varchar(80) NOT NULL,
    idempotency_key  varchar(160) NOT NULL,
    request_hash    varchar(64) NOT NULL,
    state           varchar(20) NOT NULL,
    reservation_id  uuid,
    response_status integer,
    response_body   jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, operation, idempotency_key),
    CHECK (state IN ('IN_PROGRESS', 'COMPLETED'))
);
```

This schema illustrates only the deduplication table; it omits stock tables, reservation tables, and full business constraints.

Enforce a unique key in the database to handle concurrency. Application-level “SELECT if missing, then INSERT” is insufficient: A and B can both observe no existing row.

A key-claim operation can use:

```sql
INSERT INTO reservation_idempotency (
    tenant_id, operation, idempotency_key, request_hash,
    state, expires_at
)
VALUES (
    :tenant_id, 'CREATE_RESERVATION_V1', :idempotency_key,
    :request_hash, 'IN_PROGRESS', :expires_at
)
ON CONFLICT (tenant_id, operation, idempotency_key)
DO NOTHING
RETURNING idempotency_key;
```

Values prefixed with `:` are data-access bind parameters, not strings to interpolate into SQL. [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html) describes unique conflicts and `ON CONFLICT` behavior; that mechanism is only one part of the business transaction.

### 10.1. Simple flow when all changes live in the same database

```text
Authenticate caller, identify tenant, and canonicalize payload
Begin transaction

Attempt to insert deduplication row using unique key

If inserted:
    Check and update stock
    Create reservation R-1
    Save reservation_id, response, and state = COMPLETED
    Commit the same transaction
    Return committed result

If key already exists:
    Read committed result for that key
    Verify request_hash
    If same intent and COMPLETED:
        Return corresponding result R-1
    If payload differs:
        Return conflict error per contract
    If result cannot be determined yet:
        Wait boundedly or return in-progress status per contract
```

In this model, do not commit an `IN_PROGRESS` row separately before starting stock updates in another transaction. The goal is for business changes and the deduplication outcome to commit together or roll back together.

When A and B contend on the same key, unique/locking mechanics may block one transaction. Choose isolation levels, wait timeouts, and re-read logic carefully. If a transaction aborts due to concurrency conflict, perform recovery reads inside a valid transaction context; never keep using an aborted transaction.

If the row cannot be read after a conflict under current conditions, do not assume permission to execute the business operation again. Resolve the observed state or report an indeterminate outcome per contract.

### 10.2. Failure windows to close

| Failure point | Desired behavior in single-transaction model |
| --- | --- |
| Before commit | Business changes and incomplete record roll back together |
| After commit but before response | Retry reads saved result and returns the same reservation |
| Two Pods receive same key concurrently | Only one owns execution; the other follows duplicate flow |
| Same key, different payload | Never executes new operation using old payload's outcome |
| Processing Pod crashes after commit | Another Pod recovers from shared data store |

Specifically avoid this sequence:

```text
Commit stock deduction
    → Pod dies
    → deduplication result not yet saved
    → another Pod sees missing result and deducts again
```

This is the gap created when recording “done” only after the business transaction.

### 10.3. When external systems sit outside the transaction

If the operation also emits events, calls another service, or triggers external side effects, a local database transaction does not span everything automatically.

You may need an outbox, shared operation IDs in downstream systems, and consumer-side deduplication. If committing `IN_PROGRESS` for long or async processing, design ownership, crash recovery, and fencing so stale workers cannot keep writing after losing ownership.

Never claim “exactly once” for an entire pipeline merely because a deduplication table has a unique key. Real guarantees must be stated per storage boundary and participating system.

## 11. Result retention period and recovery

An idempotency key has a supported retention window. If the server deletes records too early, a late retry can be misread as a new operation.

Agree on:

- How long the caller may resubmit, including after restarts or extended disconnects.
- How long the server retains keys and results.
- Which outcomes are stored, such as success or completed business rejections.
- How to query status when deadlines expire with an unclear outcome.
- Behavior when a key expires or the same key is reused.

Keeping a TTL slightly longer than one HTTP timeout is not enough. Recovery windows may also involve background jobs, queues, or user retries.

For creation operations, provide an authenticated lookup API by operation ID. When a caller does not know whether an earlier POST succeeded, querying the outcome is safer than sending a fresh create request with a new key.

Once all retries are exhausted, the caller should receive an appropriate error or an “outcome unknown” state per contract. Never report “not created” unless the system has proved it.

## 12. Time budgets and load amplification

Retries help only when time remains and the system retains capacity to serve.

A simple budget model:

```text
Total wait time
    = duration of attempts
    + backoff duration
    + discovery, pool, and related overhead
```

For instance, designing a read operation with a 1500 ms deadline. You might allocate up to 500 ms per attempt per enforced limits, a retry backoff interval, and headroom for remaining stages. This is a design allocation; do not assume setting a 500 ms response timeout alone caps every stage at 500 ms.

Do not start another retry if remaining budget is too small for a meaningful attempt. Once the overall deadline expires, continuing background retries only adds load whose results the caller can no longer use.

### Stacked retry layers multiply request counts

Suppose a gateway retries a request up to two times. Each attempt reaching the application is retried up to twice by LoadBalancer, and a downstream SDK retries twice more:

```text
Calls at the deepest layer can reach:
    2 × 2 × 2 = 8
```

This illustrates nested retry loops all active together, not a default formula for every library. Know which layer truly owns retries, what remaining layers do, and what total load is acceptable.

Backoff and jitter reduce synchronized spikes, yet create no extra database capacity. Combine attempt caps, timeouts, concurrency limits, and circuit-breaking suited to the failure mode.

## 13. Observing attempts and business side effects separately

Proving retry to another replica works requires more than a final 200 response.

| Data to observe | Purpose |
| --- | --- |
| Stable logical operation ID | Correlates attempts belonging to the same intent |
| Attempt number or per-attempt span | Shows how many calls actually occurred |
| Service ID, selected instance | Shows which target LoadBalancer selected |
| Pod actually receiving request | Confirms backend switch in the deployed path |
| Exception type, status code, and timing | Identifies what triggered the retry |
| Deduplication outcome and reservation ID | Shows fresh execution vs. replayed result |
| Actual stock change | Verifies business side effects matched the contract |

Separate the “operation success rate” metric from the “per-attempt error rate” metric. Looking only at final responses allows retries to hide a broken replica or a lagging discovery cache.

Do not put individual idempotency keys into metric labels because cardinality grows per request. Logs and traces must protect sensitive data and can use safe references instead of printing full keys, tokens, or payloads.

A Trace ID correlates telemetry; it does not automatically act as a database unique constraint. Likewise, a request ID header carries no deduplication semantics unless the server implements that contract.

## 14. Practice scenarios by failure type

The scenarios below are for a test environment with at least two backends. Use fault injection or controlled test mechanisms, never an open fault-triggering endpoint in real deployments.

### 14.1. Transient GET failure before returning data

Prepare a read endpoint so Pod A returns 503 under test conditions while Pod B returns 200. Keep the service ID constant and record LoadBalancer selections.

Observe whether the first attempt hits A and the next selection hits B. Do not rely on round-robin definitely picking A first; the test setup must control initial targeting or record enough telemetry to interpret runs.

Compare LoadBalancer-layer attempt counts against configuration. If the server receives more requests than expected, inspect retries in transport, proxies, and other layers.

### 14.2. Only one instance remains

Leave one backend candidate. Trigger the configured error and observe the outcome.

The goal is verifying the system handles having no fallback replica. `avoid-previous-instance` does not spawn a new Pod and does not replace scaling or readiness workflows.

### 14.3. POST commits then loses response

Use the deduplication-enabled reservation API. After the transaction commits, simulate the response failing to reach the caller. Resend the same key and payload to another Pod through an authorized test path.

What must be proved:

```text
Multiple attempts occurred
Multiple Pods may have handled requests
Only one reservation exists for the operation
Stock changed only once per contract
Caller receives back the same created reservation ID
```

If you only check that two responses contain matching JSON while stock dropped twice, the mechanism fails the requirement.

### 14.4. Two concurrent requests with the same key

Send two requests for the same operation to two Pods nearly simultaneously. Verify the unique constraint and transaction handle contention, not just the case where the second request arrives after the first finished.

Next, test the same key with a different quantity. The result must follow the conflict contract, never creating an extra reservation or misreturning an old result as if the new payload were accepted.

### 14.5. Deadline expiry and result recovery

Create a scenario where the caller's deadline expires while the server may have completed. Use the operation lookup mechanism rather than immediately creating a new key.

Document what the caller can conclude. “Client timed out” and “server did not create reservation” must be represented as two distinct facts.

### 14.6. Shared dependency failure

Make all replicas hit a shared dependency failure in the test environment. Observe retry counts, traffic volume, and latency.

If switching Pods does not improve outcomes while increasing request load, reduce or stop retries per appropriate policy. Do not treat a high Pod-switching rate as a standalone success metric.

## 15. Keeping responsibility boundaries clear in deployment

Business request retries belong in the HTTP client and application resilience policies. Kubernetes client retries when reading APIs, ConfigMap/Secret updates, or Configuration Watcher are separate paths; do not alter them expecting reservation requests to become safer on their own.

A concrete retry policy should document:

| Decision | Example in this lesson |
| --- | --- |
| Which operations auto-retry | Stock-reading GET; POST only after dedicated contract exists |
| Which errors trigger retry | Chosen status codes and exceptions, verified per client |
| Layer where target switches | ServiceInstance endpoint in POD mode |
| Attempt cap | Initial request plus at most one retry at example's LoadBalancer layer |
| Time budget | Total deadline, per-stage timeouts, and bounded backoff |
| Write deduplication method | Stable key, shared store, and appropriate transaction |
| When outcome is unclear | Query status or report indeterminate state per contract |
| Operational evidence | Attempts, selected instances, receiving Pods, and real business effect |

Enable an extra retry only when you know repeating helps that specific error class, fits within the budget, and preserves the caller's business intent.
