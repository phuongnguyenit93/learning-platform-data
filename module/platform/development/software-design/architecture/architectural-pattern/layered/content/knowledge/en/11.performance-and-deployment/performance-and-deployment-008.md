# Evaluating Network Latency, Partial Failures, and Security When Splitting Into Multiple Tiers

When an application is deployed across multiple servers or services, components must communicate over the network. Splitting tiers can enable independent scaling, fault isolation, and separate security zones, yet every network call adds latency and a potential failure point. A slow database, an unresponsive inventory service, or a timed-out connection can fail an entire use case even while the remaining components stay healthy.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on organizing software with layered architecture. In the **Performance and Deployment** chapter, we examine how to evaluate network latency, design behavior under partial failures, and protect trust boundaries when deploying across multiple tiers.

## Distinguishing logical layers from deployment tiers

A layer is a logical separation of responsibilities in code, such as presentation, application, domain, and data access. A tier is a deployment boundary or separate process, typically communicating with other tiers over the network. A Spring Boot application can host controllers, application services, domain models, and repositories inside one process; that is multiple logical layers in a single application tier.

When deployment is split, the same system might be deployed as follows:

```mermaid
flowchart TD
    U[Browser / Mobile client] --> G[Gateway / Web tier]
    G --> A[Application tier]
    A --> D[(Database tier)]
    A --> I[Inventory service tier]
    A --> P[Payment service tier]
```

The gateway can authenticate incoming requests, apply rate limits, and route traffic. The application tier executes use cases and business rules. The database tier stores durable state. Inventory and Payment can be independently deployed services. Layers inside the application tier can still remain separated even though they run in one process.

Splitting tiers introduces network hops, serialization/deserialization, connection management, and inter-process authentication. Therefore, do not extract a layer into a separate service merely because a logical diagram draws it as a separate box. Deployment decisions should be grounded in scaling needs, ownership, fault isolation, security, operability, and communication cost.

## How does network latency accumulate?

End-to-end latency is the duration a caller waits from sending a request until receiving a result. In a service call, this time can include:

- DNS lookup or target address resolution.
- TCP, TLS, or mTLS handshake when no pooled connection is reused.
- Waiting in queues, connection pools, or schedulers.
- Network transit time and server-side handling time.
- Serialization on the sender and deserialization on the receiver.
- Business processing, database queries, and downstream dependency calls.

An order-creation request may pass through the gateway, application service, inventory service, and database. If calls run sequentially, total time roughly equals the sum of individual steps plus network and layer overhead. If independent calls execute in parallel, wait time is usually governed by the slowest branch plus coordination overhead. Parallelism cuts wait time in some scenarios while raising concurrent load on dependencies.

Illustrative time budget example:

| Component | Target budget |
|---|---:|
| Gateway and request authentication | 30 ms |
| Application logic | 40 ms |
| Inventory service | 100 ms |
| Database operations | 80 ms |
| Network, serialization, and buffer | 50 ms |
| **Target total** | **300 ms** |

These numbers merely illustrate how to allocate a budget. Development teams must measure in a production-like environment under realistic load and percentiles. The mean can hide very slow outliers; monitor p50, p95, and p99 alongside timeout and error rates.

### Measure both at entry and per dependency

Measuring total time at the API shows what users experience. Measuring each span or dependency call separately shows where time is spent. Distinguish:

- **Latency:** time to complete an operation.
- **Throughput:** operations completed per unit of time.
- **Queue time:** time spent waiting before processing starts.
- **Saturation:** utilization of resources such as CPU, thread pools, connection pools, or queues.

As throughput nears capacity and queues build up, latency rises sharply. Merely raising timeouts can cause more requests to wait longer, tie up threads or connections longer, and worsen overload. Inspect latency alongside throughput, saturation, and error rates to pinpoint bottlenecks.

## Allocating timeouts within an end-to-end budget

Every network call should have a finite timeout. If the gateway waits 2 seconds while the application tier waits 5 seconds on the inventory service, the client or gateway may have canceled the request long before the application tier notices. A long inner timeout does not buy extra time for the outer request.

Establish a deadline or time budget for the full use case, then allocate remaining time across dependencies. For example, if the API must respond within 800 ms, the application tier might budget at most 250 ms for inventory, 250 ms for payment, and reserve the rest for the database, internal work, and margin. Include connection setup, retries, and error handling inside that budget.

In Java/Spring, timeouts are configured on the HTTP client or underlying transport library. For example, with Reactor Netty:

```java
HttpClient httpClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 200)
    .responseTimeout(Duration.ofMillis(400));

WebClient inventoryClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .baseUrl("https://inventory.internal")
    .build();
```

This snippet illustrates connection setup timeout and response wait timeout; in production systems, also check read/write timeouts, connection pool acquisition timeouts, overall request timeouts, and deadlines propagated from callers. API names and settings vary by Spring/Reactor Netty version. Do not treat a single response timeout as an end-to-end deadline covering every step of a use case.

When a request times out, the caller stops waiting while the receiver may keep executing. Thus, a timeout does not guarantee the remote action was canceled. For writes or payments, design idempotency and status lookup mechanisms to avoid duplicate effects on retry.

## Handling partial failures

In a distributed system, one component can fail while others stay healthy. This is a **partial failure**. For example:

- The gateway is healthy, yet the application tier cannot reach the database.
- The application tier still serves order views, yet the inventory service temporarily fails to respond.
- The payment service received the request, yet the response was lost in transit.
- One replica is slow or disconnected while other replicas remain operational.

Not all failures can be handled uniformly. Identify which operations are mandatory to complete the use case, which can be deferred, and what state must be surfaced clearly to users.

For instance, a product detail page can display stored description and price when the recommendations service is down; recommendations are optional and can be omitted. Conversely, when confirming a payment whose transaction outcome cannot be verified, the system must not guess success or failure. It needs a state such as `PENDING_CONFIRMATION` and a reconciliation or status-polling workflow.

## Retries: retry only with justification

Retries help when failures are transient, such as a connection reset or an overload response signaling to try again. Yet retries do not suit every failure:

- Validation or business-rule errors generally do not change when resending identical data.
- Immediate aggressive retries can overwhelm an already overloaded dependency further.
- Retrying writes can create duplicates if the prior attempt succeeded and the response was lost.
- Retrying at multiple layers simultaneously multiplies call volume exponentially.

When retries are warranted, cap attempt counts, use exponential backoff with jitter, respect the remaining deadline, and retry only explicitly transient errors. Never retry infinitely, and do not stack retries across every layer at once.

For write commands, pass an idempotency key or stable request identifier so the server recognizes retried submissions as the same operation. For example, the client sends an `Idempotency-Key` when creating a payment; the payment service stores the outcome keyed by that token and returns the prior result if the same key arrives again. This mechanism must be durable and have clear expiration rules.

## Circuit breakers, bulkheads, and fallbacks

Three common mechanisms limit the blast radius of a failing dependency:

| Mechanism | How it works | When useful |
|---|---|---|
| Circuit breaker | Stops calling a dependency for a cooldown period after error rate exceeds a threshold; then probes in a controlled way | Avoids flooding an already broken or severely slow service |
| Bulkhead | Caps concurrent requests/connections/threads dedicated to a dependency | Prevents one slow dependency from exhausting all application-tier resources |
| Fallback | Provides a predefined degraded behavior when a dependency is unavailable | Only when business semantics permit a safe degraded result |

Example using Resilience4j Circuit Breaker in Spring:

```java
@Service
class InventoryGateway {
    private final InventoryClient client;

    InventoryGateway(InventoryClient client) {
        this.client = client;
    }

    @CircuitBreaker(name = "inventory", fallbackMethod = "unavailable")
    public InventoryResult check(ProductId productId) {
        return client.check(productId);
    }

    private InventoryResult unavailable(ProductId productId, Throwable cause) {
        return InventoryResult.unknown();
    }
}
```

`InventoryResult.unknown()` indicates inventory availability could not be determined. It must not be treated as either in stock or out of stock. The application service must decide whether to proceed or return a temporary unknown state. Fallbacks are safe only when business contracts explicitly define degraded behavior; never use fallbacks to hide failures or fabricate fake success.

A circuit breaker does not replace timeouts. Timeouts bound how long a single call waits; circuit breakers stop initiating new calls while a dependency is unhealthy. Bulkheads can be configured using concurrency limits, semaphores, or isolated thread pools. When using Spring proxy-based annotations, keep proxy and self-invocation rules in mind just like other Spring annotations.

## Designing consistency when a network call outcome is ambiguous

A tricky scenario occurs when a payment request is processed by the payment service, yet the response is lost. The application tier only observes a timeout; it does not know whether the charge was captured. Immediately retrying with a brand-new request risks double-charging the customer.

A safer workflow typically includes:

1. Send the command with a stable operation ID or idempotency key.
2. On timeout, mark internal state as indeterminate or pending confirmation.
3. Query status using the same operation ID or wait for a verified callback/event.
4. Complete or compensate only after an authoritative outcome is known.
5. Record every state transition for reconciliation and replay.

When a use case spans multiple services and cannot use a distributed transaction, a Saga may be needed: each step commits locally and defines a compensating action if the workflow aborts. A compensating action is a new business operation, not a physical rollback of the previous transaction; it too can fail and require separate retries or reconciliation.

## Security when splitting into multiple tiers

Every network boundary is a trust boundary that must be defended. Two services residing on the same internal network does not mean requests between them are inherently trustworthy. A host may be compromised, misconfigured, or used as a pivot to reach other components.

A common network segmentation layout:

```mermaid
flowchart TD
    U[Internet clients] --> W[Public edge / WAF / Gateway]
    W --> A[Private application network]
    A --> D[(Private database subnet)]
    A --> S[Private service endpoints]
    X[Admin access] --> B[Bastion / identity-aware access]
    B --> A
```

The gateway serves as the public entry point; applications and databases sit inside private networks, opening only required communication paths. Databases must not be exposed directly to browsers or external clients. Administrative paths need dedicated access mechanisms with strong authentication and auditing.

### Encryption and authentication between tiers

- Use TLS for network traffic, including internal service-to-service calls where data sensitivity or risk requires it.
- Use mTLS when mutual identity verification of both client and server is required at the connection level.
- Use OAuth2 client credentials, workload identity, or equivalent mechanisms to issue service identities and tokens with scoped permissions and audiences.
- Authenticate end users at the edge; when propagating user identity or roles downstream, use signed tokens/claims and validate issuer, audience, expiry, and scopes.
- Never trust client-supplied headers such as `X-User-Id`, `X-Role`, or `X-Tenant-Id`. Only a gateway may set/overwrite trusted headers after authentication, and receiving services must still verify origin and policies.

TLS protects data in transit and authenticates endpoints according to certificate configuration; it does not replace per-service authorization. A connection-authenticated request may still lack permission to read a specific order.

### Least privilege and network flow restrictions

Each service should access only the exact databases, schemas, queues, and endpoints it requires. Use dedicated database accounts for applications with least-privilege read/write grants, separating migration privileges from day-to-day runtime accounts. Enforce firewalls or network policies via allowlisted flows; restrict egress to lower the risk of compromised servers calling unintended targets.

Manage secrets with a secrets manager or secure provisioning, rotate credentials regularly, and never embed secrets in source code, container images, or logs. Maintain procedures to revoke certificates/tokens when a service is compromised or decommissioned.

Authorization must still be enforced in the application layer against resources and business rules. A gateway can validate tokens and filter requests, yet the application service must verify the actor is authorized on the specific target entity. Never rely on the client hiding a UI button to protect data.

## Observability and operations in multi-tier environments

Across multiple tiers, logs, metrics, and distributed traces become even more critical because a single request traverses multiple processes and operational owners. Propagate trace context via HTTP headers or message metadata, standardize `service.name`, environment, and version tags, and measure per-dependency latency.

Metrics to track include:

- Request rate, error rate, and p95/p99 latency per API.
- Timeout, retry, circuit breaker open/half-open transitions, and fallback counts per dependency.
- Connection pool usage, queue depth, thread pool saturation, and database connection waits.
- Authentication/authorization rejection rates and anomalous access errors.
- Duplicate processing counts, idempotency conflicts, and transactions pending reconciliation.

Keep metric tags low-cardinality; never put user IDs or request IDs into metric tags. Logs and traces may carry identifiers for investigation when data policies allow, yet sensitive data must be masked and access controlled. Never log access tokens, session cookies, passwords, or payment credentials.

## Evaluating trade-offs before splitting tiers

Splitting tiers can enable independent scaling of web, application, or data tiers; isolate databases in private subnets; limit blast radius; and allow different teams to deploy independently. In exchange, the system must manage networking, service identity, timeouts, retries, observability, deployment automation, and partial failures. An in-process call is typically cheaper and simpler than a network call.

Before splitting, answer:

1. Is there a strong enough need for independent scaling, security, fault isolation, or deployment ownership?
2. Which calls will become network hops, and can the use case's latency budget absorb them?
3. If a dependency times out or returns an unknown outcome, how will the system represent and recover state?
4. Are write commands idempotent; are outboxes, reconciliation, or compensating actions needed?
5. How are service identity, TLS, authorization, network policies, and secret rotation managed?
6. Are metrics, logs, and traces sufficient to detect and isolate failures across tiers?

There is no single optimal number of tiers for every system. A well-structured Spring Boot application running in one process can remain suitable long-term. When deployment needs genuinely require separation, keep logical boundaries clear, measure communication costs, define failure behavior for dependencies, and defend each trust boundary. Doing so ensures the benefits of multi-tier deployment outweigh its cost and complexity.
