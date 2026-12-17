# Incremental Rollout, Metrics Monitoring, and Rollback Preparation

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, swapping an HTTP client library is never just switching from `RestTemplate` to `RestClient`, from `RestClient` to JDK `HttpClient`, or from blocking to `WebClient`. The same JSON request can pass through a different transport engine, request factory/connector, connection pool, TLS, proxy, serialization, status handling, retries, and observability. A change that passes unit tests can still increase timeouts, emit unexpected HTTP attempts, drop traces, or resend a POST already processed by the partner.

This lesson belongs to the **Client Migration** chapter, covering **Incremental rollout, metrics monitoring, and rollback preparation**. The goal is to build a controllable cutover strategy: run both implementations side by side behind an application port, route deterministically per operation/cohort via feature flags, validate pre-rollout, ramp canary percentages through predefined metric gates, prepare a switch back to the legacy implementation, and reconcile operations already sent.

Examples use Java 17+, Spring Framework 6.1+ when referencing `RestClient`, Spring Boot 3.2+ for bean wiring, JUnit 5, and an HTTP loopback test server. Class, metric, and config names in examples are design references and do not automatically exist in any given project.

> **Principle:** A safe migration must answer before deployment: **who gets migrated, what gets migrated, which numbers verify it, when to stop, and how to roll back**. Rollback only changes the route of subsequent calls; it **does not undo** requests that already reached the partner system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish deployment, activation, canary, shadow, dual-run, fallback, and rollback.
2. Select appropriate rollout units: downstream, operation, tenant, user group, instance, or region.
3. Design feature flags with safe defaults, kill switches, and consistent bucketing.
4. Decouple application ports from HTTP clients so two adapters can coexist.
5. Ensure a logical operation sticks consistently to one implementation and idempotency context across retries.
6. Know when shadowing GET is viable and why POST must never be duplicated blindly.
7. Establish baselines and guardrails for correctness, statuses, error categories, latency, CPU, memory, and pools.
8. Count logical operations and physical HTTP attempts separately to detect retry amplification.
9. Compare canary/control metrics without mistaking traffic-mix differences for regressions.
10. Set hold, ramp, stop, and rollback conditions for every phase.
11. Verify TLS/proxy/converter/timeout/retry/redirect/auth before flipping flags.
12. Write a rollback runbook with owners, execution commands, verification, recovery, and investigation.
13. Distinguish routing rollback from cancelling in-flight requests or rolling back remote side effects.
14. Test concurrency, cancellation, long-lived streaming, and shutdown lifecycles during client migration.
15. Execute tests and checklists to produce an auditable migration plan.

## 2. Illustrative Problem

An Orders service currently uses `LegacyOrdersAdapter` built on Spring `RestTemplate` and Apache HttpClient 5. The team wants to migrate to `CandidateOrdersAdapter` using `RestClient` with a new request factory or JDK HttpClient.

The application has two operations:

- `findOrder(orderId)`: GET `/v1/orders/{id}`, side-effect-free per contract.
- `createOrder(command, idempotencyKey)`: POST `/v1/orders`, creates a resource and **may retry only if the partner truly supports idempotency keys**.

Risks of flipping 100% of traffic at once:

- Candidate accidentally drops `Authorization` or correlation headers.
- Candidate uses a different JSON naming strategy, causing 400/422 errors.
- 404 responses map differently.
- Candidate connection pool is small, spiking pending acquires.
- Candidate alters timeout semantics or drops deadlines.
- Default retries emit extra requests, especially on POST.
- TLS truststore/proxy routing differs from staging.
- Candidate spans/Micrometer meters are unregistered.
- Application falls back to legacy after a POST timeout, creating duplicate side effects.

The goal is not "candidate works," but rather **candidate maintains behavioral parity on preserved contracts** with an immediate stop if metrics degrade.

## 3. Distinguishing Deployment, Activation, Canary, Shadow, and Rollback

| Concept | What It Really Means | Sends Requests via Candidate? | Primary Risk |
| --- | --- | --- | --- |
| Dark deploy | Ship code/beans into runtime without routing traffic | No | Startup/config footprint of new resources |
| Activation | Enable feature flag for defined traffic | Yes | Real regressions |
| Canary | A small share of **real requests** served by candidate | Yes | Canary cohort impacted |
| Progressive rollout | Increase percentage gradually across gates | Yes | Delayed signals / selection bias |
| Shadow / read mirror | Send copied request to compare, discard candidate result | Yes, usually reads only | Extra QPS/PII exposure/rate quota |
| Dual-run writes | Execute two write paths | Yes | Duplicate side effects; normally prohibited |
| Fallback | On candidate error, try legacy **inside the same logical operation** | Possibly | Duplicate POSTs, deadline amplification |
| Rollback | Revert routing/config/deploy to stable version | Blocks new calls once flag propagates | In-flight calls and residual state |

**Canary is not shadow.** In canary, real requests return candidate results to callers. In shadow, the app still returns legacy results while observing candidate outcomes; yet shadow still adds load, logs data, or risks side effects.

**Rollback is not fallback.** Rollback is a traffic-routing decision; fallback is per-call retry/failover. Never add blind POST fallback to mask regressions.

## 4. Rollout Boundaries: Migrate by Operation First, Percentage Second

Several grouping options exist:

| Unit | Pros | Cons |
| --- | --- | --- |
| Downstream | Isolates partner/pool/truststore | One downstream still has multiple operations |
| Operation | Migrate GET before POST | Router must distinguish operations |
| Tenant/cohort | Consistent experience for a customer group | Uneven traffic across tenants |
| Logical operation ID | Consistent within a single command | Same tenant may hit old/new across calls |
| User/account | Suits user-facing experience | Sensitive data, session consistency |
| Instance/pod | Easy replica-based canary deploy | Retries may land on a different pod |
| Region/zone | Infrastructure isolation | May not represent other regions |
| Random per request | Trivial to code | **Not sticky**; dangerous with retries and state |

Suggested approach for Orders:

1. Start with `findOrder`, as it is read-only per contract.
2. Use a tenant-based stable cohort, optionally restricted to an internal allowlist first.
3. Once GET has sufficient evidence, evaluate POST **separately** with idempotency and reconciliation.
4. Candidate percentage per operation is an **independent flag**.
5. The chosen route for a started operation must stay pinned across retries; long-running jobs need persisted decisions.

Never select canary via `Math.random() < percentage` on every attempt. A retry can jump from old to new, muddying metrics and risking duplicate side effects.

## 5. Invariants to Preserve During Rollout

**Invariants** must hold in every phase:

1. Application business contract does not depend on a specific HTTP library.
2. One logical POST has **one fixed idempotency key**.
3. Retry attempts for the same operation reuse the previously chosen route (or persisted route on resume).
4. Request bodies, tenants, auth audiences, and destinations match the contract.
5. Never double-submit writes merely to shadow the candidate.
6. Every attempt respects remaining deadline; total call deadline never multiplies per retry.
7. Error categories (`auth`, `validation`, `throttled`, `transient`, `outcome unknown`) never mix.
8. Candidate and legacy enforce safe concurrency/rate/pool caps.
9. New traffic can revert to legacy via a tested kill switch.
10. Rollback never deletes logical operation history or assumes remote side effects were cancelled.
11. Logs, metrics, and traces never place access tokens/idempotency keys/PII in labels.
12. If candidate fails, never switch an in-flight POST to legacy within the same operation while its outcome is undetermined.

### 5.1. Operation State Model

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ROUTE_SELECTED
    ROUTE_SELECTED --> IN_FLIGHT
    IN_FLIGHT --> SUCCEEDED: Accepted result
    IN_FLIGHT --> REJECTED: Deterministic business rejection
    IN_FLIGHT --> UNKNOWN_OUTCOME: Lost response / timeout after send
    IN_FLIGHT --> RETRY_WAIT: Retryable and safe
    RETRY_WAIT --> IN_FLIGHT: Same route + same key
    UNKNOWN_OUTCOME --> RECONCILING
    RECONCILING --> SUCCEEDED: Partner confirms commit
    RECONCILING --> REJECTED: Partner confirms no commit/rejected
    RECONCILING --> MANUAL_REVIEW: Unresolved
    SUCCEEDED --> [*]
    REJECTED --> [*]
    MANUAL_REVIEW --> [*]
~~~

Rollback changes **new** routing decisions; it does not automatically turn `UNKNOWN_OUTCOME` into `REJECTED`.

## 6. Ports-and-Adapters Architecture for Safe Migration

Keep the application interface stable:

~~~java
public record CallContext(
        String tenantId,
        String logicalOperationId,
        String idempotencyKey) {}

public record OrderView(String id, String status) {}

public record CreateOrderCommand(
        String customerId, long amountMinor) {}

public interface OrdersGateway {
    OrderView findOrder(String orderId, CallContext context);
    OrderView createOrder(
            CreateOrderCommand command,
            CallContext context);
}
~~~

Both adapters implement the same port:

~~~java
public final class LegacyOrdersAdapter implements OrdersGateway {
    // RestTemplate / Apache HC5 + converters + interceptors.
    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }
}

public final class CandidateOrdersAdapter implements OrdersGateway {
    // RestClient / JDK + equivalent application contract.
    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }
}
~~~

Both classes are **dependency-direction skeletons**, not runnable HTTP code; production adapters need full implementations and contract tests before rollout.

### 6.1. Dependency Direction

~~~mermaid
flowchart TD
    A["Application use case"] --> P["OrdersGateway port"]
    P --> R["RoutingOrdersGateway"]
    R --> F["RolloutPolicy / decision store"]
    R --> L["LegacyOrdersAdapter"]
    R --> N["CandidateOrdersAdapter"]
    L --> TL["RestTemplate + Apache HC5"]
    N --> TN["RestClient / JDK / WebClient"]
    L -.-> M["Common application metrics"]
    N -.-> M
~~~

The application is unaware whether `RestClient` or `HttpClient` runs underneath. HTTP-specific differences stay inside adapters and anti-corruption mappers.

### 6.2. Never Construct Two Clients per Request

Initialize both clients/transport resources once per application lifecycle, then let the router **select** an adapter per operation. Creating a new HTTP client/connection pool per request ruins connection reuse and makes rollback/metrics hard to manage.

Account for resource overhead while both engines coexist:

- Two connection pools can double max connections.
- Two event-loop resource sets if the candidate is `WebClient`/Reactor Netty.
- Two TLS contexts/truststores.
- Two sets of metrics, thread counts, and memory buffers.
- Graceful cleanup once candidate is fully stable and zero active legacy operations remain.

## 7. Feature Flags: Safe Defaults and Kill Switches

Design a configuration scoped by operation:

~~~java
public record RolloutSettings(
        int findOrderPercent,
        int createOrderPercent,
        boolean globallyEnabled,
        boolean emergencyDisable) {

    public RolloutSettings {
        if (findOrderPercent < 0 || findOrderPercent > 100
                || createOrderPercent < 0
                || createOrderPercent > 100) {
            throw new IllegalArgumentException(
                    "Rollout percentage must be 0..100");
        }
    }
}
~~~

This models policy state, not the dynamic config fetcher itself. A real service should read a monitored, thread-safe config snapshot provider.

**Safe defaults:**

- `findOrderPercent=0`.
- `createOrderPercent=0`.
- `globallyEnabled=false`.
- `emergencyDisable=false` normally; set `true` to halt candidate immediately.
- If the flag provider is unavailable, fall back to **legacy** per verified fail-safe policy, or frozen last-known-safe config if decided in advance.

Kill switches must be tested in both code and operations. A flag in source code is inadequate if toggling it requires minutes-long rebuilds and redeploys.

### 7.1. Kill Switch Precedence

When a new operation selects a route:

1. Emergency disable → legacy.
2. Global enabled `false` → legacy.
3. Is the operation eligible for canary?
4. Sticky assignment or cohort bucket.
5. Candidate if within allowed percentage, otherwise legacy.

**Never use a kill switch to switch routes mid-flight inside a POST.** Started commands must complete or reconcile under their recorded route/idempotency context; rollback affects only new operations.

## 8. Stable Cohort Selection

If every request picks a client randomly, metrics and behavior fluctuate. Use deterministic bucketing from a stable identifier like tenant ID (hashed, never logged raw), operation name, and a fixed salt.

Example helper:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class StableCohort {
    private StableCohort() {}

    public static int bucket10k(
            String tenantId,
            String operation,
            String rolloutSalt) {

        if (tenantId == null || tenantId.isBlank()
                || operation == null || operation.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant and operation are required");
        }

        String stableKey = rolloutSalt
                + ":" + operation + ":" + tenantId;

        try {
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(stableKey.getBytes(StandardCharsets.UTF_8));

            long unsigned = Integer.toUnsignedLong(
                    ByteBuffer.wrap(digest).getInt());

            // 0..9999; deterministic for same input.
            return (int) (unsigned % 10_000L);

        } catch (NoSuchAlgorithmException impossibleOnStandardJdk) {
            throw new IllegalStateException(
                    "SHA-256 unavailable",
                    impossibleOnStandardJdk);
        }
    }

    public static boolean candidate(
            int percent, int bucket10k) {

        if (percent < 0 || percent > 100
                || bucket10k < 0 || bucket10k >= 10_000) {
            throw new IllegalArgumentException(
                    "Invalid percentage or bucket");
        }

        return bucket10k < percent * 100;
    }
}
~~~

SHA-256 here provides deterministic distribution, **not a security authentication mechanism**. In production, use a clearly specified stable hashing scheme consistent across runtimes/languages, and do not change salt/encoding mid-rollout unless deliberately reshuffling cohorts. Modulo 10,000 introduces negligible bias over 32-bit values; pick another standard hash-to-bucket scheme if stricter uniformity is needed.

### 8.1. Cohort Stability Rules

- Same tenant and operation → same bucket given the same policy snapshot.
- Ramping 1% to 5% → original 1% stays on candidate, adding 4% more traffic.
- Never put raw tenant/order IDs in metric labels.
- If a huge tenant generates 50% of traffic, percentage of **tenants** does not equal percentage of **requests**.
- If load must be capped by request rate, measure actual traffic or use volume-aware allowlists/cohorts.
- For an in-flight operation, record/freeze the feature flag snapshot where applicable.

## 9. Route Decisions Must Be Pinned for POSTs

A retry decorator can invoke the router repeatedly. If percentages shift between attempts, the same operation could traverse both HTTP clients. This is especially dangerous for POSTs.

Recommended flow for write operations:

1. Application generates `logicalOperationId` and `idempotencyKey`.
2. Read rollout settings once.
3. Select legacy/candidate once.
4. Persist the chosen client version with the operation record before sending (if jobs can restart).
5. Execute retries **within the chosen route**, never re-invoking the router per attempt.
6. If the response is lost, keep the route/key and reconcile.
7. If rollout rolls back, new operations route to legacy; already-assigned operations proceed via persisted state or a controlled recovery workflow.

### 9.1. Persistent Decision Store

For distributed/restartable jobs, use an appropriately designed transactional repository/key-value store:

~~~java
public enum ClientVersion {
    LEGACY,
    CANDIDATE
}

public interface RouteDecisionStore {
    // Atomic get-or-create by globally unique operation ID;
    // otherwise use a tenant-scoped composite key.
    ClientVersion getOrAssign(
            String logicalOperationId,
            java.util.function.Supplier<ClientVersion> proposal);
}
~~~

`getOrAssign` must be **atomic**: two workers handling the same logical operation must never record different routes. Keys must be globally unique; if `logicalOperationId` is unique only **within a tenant**, use a composite key `(tenantId, logicalOperationId)` so tenants never share decisions accidentally. Where possible, store this decision in the same transaction as operation state/idempotency context per system design; verify transaction boundaries and uniqueness constraints.

An in-memory map suits unit tests and single-process demos only; it is **not** a persistent store for clusters or job restarts.

### 9.2. Illustrative Router

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class RoutingOrdersGateway implements OrdersGateway {
    private final OrdersGateway legacy;
    private final OrdersGateway candidate;
    private final Supplier<RolloutSettings> settings;
    private final RouteDecisionStore decisions;
    private final String rolloutSalt;

    public RoutingOrdersGateway(
            OrdersGateway legacy,
            OrdersGateway candidate,
            Supplier<RolloutSettings> settings,
            RouteDecisionStore decisions,
            String rolloutSalt) {

        this.legacy = Objects.requireNonNull(legacy);
        this.candidate = Objects.requireNonNull(candidate);
        this.settings = Objects.requireNonNull(settings);
        this.decisions = Objects.requireNonNull(decisions);
        this.rolloutSalt = Objects.requireNonNull(rolloutSalt);
    }

    @Override
    public OrderView findOrder(String orderId, CallContext ctx) {
        RolloutSettings snapshot = settings.get();
        ClientVersion route = choose(
                "find-order", ctx.tenantId(),
                snapshot.findOrderPercent(), snapshot);

        return target(route).findOrder(orderId, ctx);
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {

        if (ctx.logicalOperationId() == null
                || ctx.logicalOperationId().isBlank()
                || ctx.idempotencyKey() == null
                || ctx.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException(
                    "Stable operation ID and idempotency key required");
        }

        ClientVersion route = decisions.getOrAssign(
                ctx.logicalOperationId(),
                () -> {
                    RolloutSettings snapshot = settings.get();
                    return choose(
                            "create-order", ctx.tenantId(),
                            snapshot.createOrderPercent(), snapshot);
                });

        // Only one selected delegate receives this POST operation.
        return target(route).createOrder(command, ctx);
    }

    private ClientVersion choose(
            String operation,
            String tenant,
            int percentage,
            RolloutSettings snapshot) {

        if (snapshot.emergencyDisable()
                || !snapshot.globallyEnabled()) {
            return ClientVersion.LEGACY;
        }

        int bucket = StableCohort.bucket10k(
                tenant, operation, rolloutSalt);

        return StableCohort.candidate(percentage, bucket)
                ? ClientVersion.CANDIDATE
                : ClientVersion.LEGACY;
    }

    private OrdersGateway target(ClientVersion route) {
        return route == ClientVersion.CANDIDATE
                ? candidate : legacy;
    }
}
~~~

**Explicit scope limits of this example:** The router pins POST routes via the decision store, yet does not implement retries, deadlines, idempotency-key persistence, auth, metrics, or circuit breakers itself. Those belong to adapters/orchestrators and must be tested. For GET, route selection happens per method invocation; if a **logical read** has external retries, freeze its route before retrying or keep context across the invocation.

### 9.3. Testing Flag Changes While Operations Are Active

Critical tests:

- Initial POST selects `CANDIDATE`.
- Route `CANDIDATE` is persisted.
- Update flag to `0` / `emergencyDisable`.
- Worker resumes the **same operation ID**.
- Assert `getOrAssign` returns `CANDIDATE` for the existing operation; it does **not** send a fresh request to legacy.
- A **new** operation after the kill switch → `LEGACY`.
- If policy demands halting all candidate traffic urgently due to a security flaw, provide a dedicated quarantine/reconciliation flow for in-flight writes rather than silently flipping routes.

## 10. Spring Dependency Injection and Composition Root

A Spring configuration can provide the two named adapters and expose the router as the primary application bean:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class OrdersMigrationConfiguration {

    @Bean
    @Primary
    OrdersGateway ordersGateway(
            @Qualifier("legacyOrdersGateway") OrdersGateway legacy,
            @Qualifier("candidateOrdersGateway") OrdersGateway candidate,
            java.util.function.Supplier<RolloutSettings> settings,
            RouteDecisionStore decisionStore) {

        return new RoutingOrdersGateway(
                legacy, candidate, settings,
                decisionStore, "orders-migration-v1");
    }
}
~~~

This assumes `legacyOrdersGateway`, `candidateOrdersGateway`, the settings `Supplier`, and the decision store are declared separately. In Spring, injecting `Supplier<RolloutSettings>` is not automatic in all setups: declare the `Supplier` bean (or replace it with a `RolloutSettingsProvider` interface) and wire dependencies explicitly.

To prevent ambiguity/circular injection:

- Use explicit qualifiers.
- Mark only the router `@Primary` when consumers inject `OrdersGateway`.
- Never inject an unqualified `OrdersGateway` into the factory creating the router.
- Never build HTTP clients per method call.
- Give pools/connectors managed lifecycles and cleanup.
- Inject fake adapters in unit tests without touching the network.

### 10.1. Feature Flag Provider

A cleaner interface than `Supplier` in production:

~~~java
public interface RolloutSettingsProvider {
    RolloutSettings current();
}
~~~

The provider can read an atomic snapshot from verified configuration without querying a remote config service on **every** HTTP request. Ensure:

- Safe defaults when the provider fails.
- Bounded stale config or last-known-safe policy.
- Audit logs of who changed flags, when, and what changed.
- Propagation across all replicas.
- Flag restoration after restarts.
- Tests covering races between config updates and route selection.

## 11. Phased Rollout Roadmap

No single percentage schedule fits all systems. An **illustrative** roadmap:

**Phase 0:** Dark deploy (0% candidate).  
**Phase 1:** Synthetic/internal allowlist and smoke tests over an isolated test path before general traffic.  
**Phase 2:** Small canary around 1% GET traffic.  
**Phase 3:** 5% → 10% → 25% GET across gates.  
**Phase 4:** 50% → 100% GET, continued monitoring.  
**Phase 5:** POST with verified idempotency contracts; start separately, smaller, and soak longer.  
**Phase 6:** Quiesce/retire legacy only after recovery windows and rollback requirements expire.

Percentages are **not fixed prescriptions**. Under low traffic, 1% may yield only a few requests per day, too few to judge p99. With a whale tenant, 1% of tenants can drive far more load than expected. Ramp decisions should rest on **actual request counts**, operation/tenant distribution, observation windows, and rollback readiness.

### 11.1. Per-Phase Gates

Before advancing a phase, require:

1. Representative sample size across paths and statuses.
2. Zero severe correctness/security regressions.
3. Error categories, timeouts, retries, and HTTP attempts within tolerances.
4. p95/p99 latency within guardrails on sufficient sample size.
5. Zero pool/CPU/heap/GC saturation.
6. Metrics, logs, and traces active and separating candidate vs. legacy.
7. Kill switch and rollback runbook verified available.
8. Owner/SRE/on-call sign-off per change policy.

Holding at a phase is a **normal outcome** when evidence is insufficient. Never raise percentages solely because "the calendar milestone arrived."

## 12. Preflight Before Enabling Canary

### 12.1. Functional/Contract Parity

Verify identical fixtures on legacy and candidate:

- URL/path/query/percent-encoding.
- Methods and `Accept`/`Content-Type`.
- `Authorization`, correlation, tenant, and idempotency headers.
- JSON field names, enums/dates/timezones, null/unknown fields.
- Statuses 200/201/202/204, empty bodies/JSON `null`.
- 400/401/403/404/409/412/422/429/5xx mappings.
- Error response codes/bodies and redaction.
- Redirects 301/302/303/307/308 per policy.
- `Content-Encoding: gzip` and max decoded sizes.
- Streaming, partial responses, and cancellation.
- Retry counts, `Retry-After`, and deadlines.

### 12.2. Transport/Integration Parity

Use a controlled local HTTP/HTTPS test server, staging, or test proxy to verify:

- DNS/proxy/`CONNECT`.
- TLS certificate trust, hostname verification, mTLS if applicable.
- HTTP/1.1 vs. HTTP/2 negotiation.
- Connection reuse, pool pending, idle eviction.
- Connect timeout, response/read timeout, and deadlines.
- Connection resets, stale connections, truncated bodies.
- Streaming body close/release and cancellation.
- Gzip behavior with/without transparent decompression.
- Max concurrency, rate limiting, and bulkheads.
- Thread/event-loop resource cleanup.

`MockRestServiceServer` fits `RestClient`/`RestTemplate` request contracts, yet **does not prove TLS, pooling, proxies, or real socket timeouts**. For `WebClient`/JDK HttpClient use appropriate hooks/HTTP loopback servers.

### 12.3. Operational Readiness

- Old/new comparison dashboards built and verified with live data.
- Alerts have owners and severity levels.
- Kill switch permissions are scoped and tested.
- Runbook to revert to legacy requires no code rebuild.
- Autoscaling/pool capacity covers both engines running concurrently.
- Audit/change records link commit, config revision, and flag version.
- Rollback drill completes without dropping in-flight operations.
- Partner system is notified if connection counts/QPS may rise.
- Candidate secrets/tokens/TLS profiles are verified.

## 13. Shadow Testing: Only When Safe and Valuable

Shadowing compares request behavior/response mappings without using candidate results in business decisions.

~~~mermaid
sequenceDiagram
    participant App
    participant Old as Legacy client
    participant New as Candidate client
    participant API as Partner
    App->>Old: GET /orders/A-101
    Old->>API: Real GET
    API-->>Old: 200 + JSON
    Old-->>App: Authoritative result
    opt Safe, sampled shadow read
        App-->>New: Independent shadow GET
        New->>API: Secondary GET
        API-->>New: 200 + JSON
        New-->>App: Compare only; never return to caller
    end
~~~

### 13.1. Shadow Reads Still Carry Risks

A GET may be safe under HTTP semantics yet still:

- Consume quotas/rate limits.
- Write access logs or update last-access counters/caches.
- Touch sensitive data carrying privacy obligations.
- Incur per-call partner billing.
- Alter cache hit rates/warming.
- Trigger off-contract side effects.

Therefore require **explicit permission** per API contract, owner, and egress/rate/privacy policy. Shadow traffic needs its own rate cap, short timeout, zero latency impact on the authoritative response, and a kill switch.

### 13.2. Never Shadow POSTs by Firing Two Real Requests

Wrong:

~~~java
// WRONG: two side-effecting POSTs for one command.
OrderView result = legacy.createOrder(command, context);
candidate.createOrder(command, context); // May create a second order.
return result;
~~~

Use contract fixtures or recorded replay in a sandbox/mock upstream for POSTs. If server-side idempotency must be tested, run inside a partner-approved environment with explicit key/transaction semantics—never test "double-writes" in production.

### 13.3. Comparing Results Properly

Candidate and legacy GET results can differ if underlying data mutates between the two calls. When comparing:

- Compare versions/`ETag`s/snapshots or timestamps if supported by the API.
- Compare key semantic fields rather than raw JSON whitespace/key order.
- Distinguish eventual-consistency drift from codec/mapping bugs.
- Never log full PII to debug mismatches.
- Bound comparator latency, exceptions, and output retention.

## 14. Real Canary: Cohorts Must Have Data Quality

Canary returns candidate results to a slice of real traffic. Ensure control and canary are comparable in:

- Operation mix (GET vs. POST).
- Payload sizes, content types, and response distributions.
- Tenant tiers/regions.
- Token providers, proxy routes, TLS topologies.
- Request concurrency and time of day.
- Retry/status mix and upstream behavior.

If canary contains only internal test tenants, p95 looks great yet fails to represent tenants receiving 10 MiB responses or hitting rate limits.

### 14.1. Configured Percentage Differs from Actual Traffic Percentage

For instance, `candidatePercent=5` hashes tenants, yet 5% of tenants can generate 20% of requests. Dashboards should display:

- Configured cohort percentage.
- Actual percentage of logical operations routed to candidate.
- Actual percentage of physical HTTP attempts.
- Per-operation traffic split.
- Distributions by response size, status, region, or tenant tier in aggregated/non-sensitive form.

Never put raw tenant IDs in metric labels. When an operation needs auditability, persist protected operation records with route decisions instead of high-cardinality tags.

### 14.2. Noise Risk in Random Routing

Per-request random routing sends one tenant alternately through legacy and candidate; inconsistent outputs hide inside averages. Sticky cohorts yield stable comparisons, yet still watch for selection bias; fixed, controlled randomized cohorts work well over an experiment window.

## 15. Measuring Properly: Logical Operations Differ from HTTP Attempts

A single GET operation can fire three attempts on 503s, while a POST may call a token endpoint before the POST. Measure separately:

| Metric | Meaning | Avoid Confusing With |
| --- | --- | --- |
| Logical operations | Count of business calls | Does not equal HTTP attempts |
| Physical HTTP attempts | Requests sent by the client | May include retries/redirects |
| Retry count | Attempts after the initial send | Excludes initial attempt |
| Status distribution | Response codes per attempt | Does not reflect final outcome alone |
| Final application outcome | Success/business rejection/unknown | Not the same as last HTTP status |
| Operation latency | From caller start to terminal outcome | May include backoff |
| Attempt latency | Single HTTP exchange | Does not cover full operation |
| Pool acquire wait | Waiting for connection/stream slot | Not upstream latency |
| Response body bytes | Encoded/decoded per boundary | Not automatically wire bytes |
| In-flight operations | Active logical calls | Does not equal open connections |

### 15.1. Compact, Safe Metric Tags

Suggested **illustrative metric names**:

~~~text
integration.operation.total{
    downstream="orders",
    operation="find-order",
    client_version="candidate",
    outcome="success"}

integration.operation.duration{
    downstream="orders",
    operation="find-order",
    client_version="candidate"}

integration.http.attempts.total{
    downstream="orders",
    operation="find-order",
    client_version="candidate",
    status_class="5xx"}

integration.retry.total{downstream,operation,client_version,reason}
integration.pool.acquire.duration{downstream,client_version}
integration.pool.pending{downstream,client_version}
integration.client.errors{downstream,operation,client_version,error_category}
~~~

These are not default Micrometer/OpenTelemetry names; if your project already uses metric conventions, extend compatibly and avoid double instrumentation. Keep tags low-cardinality: no raw URLs, order IDs, idempotency keys, tokens, emails, or trace IDs.

### 15.2. Never Hide Errors Inside Aggregate Percentages

The same 1% error rate can hide two vastly different realities:

- 1% valid GET 404s.
- 1% POST transport timeouts after side effects may have committed.

Classify separately:

- Transport connect/I/O failures.
- Pool acquire timeouts.
- TLS/proxy/auth errors.
- 429 throttled.
- 5xx upstream errors.
- JSON/codec/protocol errors.
- Business rejections/404s per contract.
- `UNKNOWN` outcomes on side-effecting operations.
- Cancellations/deadlines exceeded.
- Retries exhausted.

A small, newly appearing uptick in **wrong-order/duplicate-writes** warrants an immediate halt even if latency and overall 5xx look healthy.

**Preparation Checkpoint:** Have stable routing, metrics split by operation and client version, predefined stop rules, and in-flight write handling ready before ramping candidate traffic.

## 16. Designing SLIs/SLOs and Guardrails Before Shifting Traffic

Never wait for an incident to decide "what counts as bad." Every canary step needs pre-approved criteria divided into:

- **Hard-stop correctness/security:** a single confirmed high-impact failure can demand immediate rollback even on a small sample.
- **Reliability guardrails:** timeouts, error categories, retry amplification, unexpected HTTP attempts, and queue saturation.
- **Performance guardrails:** p95/p99 logical operation latency, throughput, pool acquires, CPU, heap, GC.
- **Telemetry health:** missing metrics/traces blind monitoring → normally **HOLD**, never auto-ramp.
- **Business safety:** duplicate orders, inconsistent order state, wrong tenant, wrong idempotency key.

### 16.1. Stop / Hold / Promote Classification

| Signal | Reference Action | Why |
| --- | --- | --- |
| Confirmed cross-tenant data exposure | Roll back immediately, trigger incident process | Severe security breach |
| Confirmed duplicate write | Roll back, halt write route, reconcile | Side effects cannot auto-undo |
| Wrong `Authorization` audience/host | Roll back, audit secret exposure | Trust boundary violated |
| Confirmed JSON semantic corruption | Roll back, scope affected data | Correctness failed |
| Candidate timeout rate clearly above control | Roll back or hold canary per policy | Reliability regression |
| Sudden spike in retry attempts/operation | Hold/roll back, check nested retries | Traffic amplification |
| Pool pending/GC/CPU hitting danger thresholds | Hold/roll back | Resource saturation |
| Worse p95/p99 on small sample | Hold, gather more data | Insufficient confidence |
| Candidate metrics missing/lacking labels | Hold; roll back if visibility is lost | No evidence to promote |
| All guardrails pass, sufficient traffic and soak | Consider promoting | Not an unconditional auto-promote |

Hard-stops require rollback **faster than normal dashboard refresh intervals**. Have clear owners, flag permissions, notifications, and traffic-shift verification.

### 16.2. Exact SLI Definitions

Examples:

\[
\text{Logical success rate} =
\frac{\text{successful operations per application contract}}
{\text{total eligible operations in window}}
\]

\[
\text{Retry amplification} =
\frac{\text{physical HTTP attempts to business upstream}}
{\text{logical operations to business upstream}}
\]

\[
\text{Timeout rate} =
\frac{\text{logical operations ending in timeout}}
{\text{total eligible logical operations}}
\]

Denominators must stay consistent across operation, client version, time window, and traffic eligibility. When token fetches, redirects, or pagination exist, define whether they enter the retry-amplification numerator. Ideally keep separate metrics for business request attempts vs. auxiliary HTTP calls.

### 16.3. Illustrative Thresholds, Not Universal Defaults

A concrete plan might specify:

~~~yaml
rolloutGateExample:
  window: 30m
  operation: find-order
  minimumEligibleCandidateCalls: 2000
  criticalFailures:
    - confirmed-credential-leak
    - confirmed-cross-tenant-response
    - confirmed-duplicate-side-effect
  reliability:
    maxTimeoutAbsoluteIncreasePercentagePoints: 0.30
    maxUnexpectedAttemptIncreasePerOperation: 0.05
  performance:
    maxP95RelativeIncreasePercent: 15
    watchP99ButRequireSufficientSample: true
  telemetry:
    candidateMetricsPresent: true
    tracesSampledAndCorrelated: true
  actionIfInsufficientData: HOLD
~~~

This is an **example policy** with hypothetical numbers. Never drop it directly into production, as systems differ in SLOs, baselines, request distributions, and risk profiles. For payments/writes, tolerances must often be much tighter.

## 17. Comparing Canary vs. Control Without Fooling Yourself

### 17.1. Never Compare Aggregates With Different Traffic Mixes

Suppose candidate handles 90% simple GETs while legacy handles most large exports. A lower candidate p95 does not prove the new engine is faster. Conversely, candidate might receive tenants behind a slow proxy, raising p95 for reasons unrelated to the HTTP client.

Stratify by:

- Operation: find/create/list/export.
- Payload size buckets.
- Tenant tier/cohort (never tag tenant IDs).
- Region/zone/proxy route.
- Cold vs. reused connections where measured.
- 2xx/4xx/5xx distributions.
- Retry counts and response encodings.
- Time window/time of day.

When subgroups lack volume, document uncertainty instead of drawing sweeping conclusions from sparse percentiles.

### 17.2. Percentiles on Small Canaries Are Noisy

Suppose 20,000 GETs occur in a window and a 5% canary sees ~1,000 calls. A p99 over 1,000 samples reflects roughly the **10 slowest observations**. A single spike swings p99 dramatically.

Do not rely solely on one p99 over one short window:

- Use multiple windows with adequate traffic and load patterns.
- Examine histograms, p50/p95/p99, and error rates together.
- Verify config and sample size per operation.
- Compare candidate against control in the same time window.
- On sparse data, rely on error/correctness checks and hold rather than declaring "p99 passed."
- Avoid statistical conclusions from strongly correlated requests (same tenant/server incident).

### 17.3. Absolute Change vs. Relative Change

If timeout rate rises from 0.1% to 0.2%:

- Absolute increase: **0.1 percentage points**.
- Relative increase: **100%**.

Both metrics answer different questions. Policies should specify whether absolute, relative, or both apply. Near a zero baseline, relative ratios explode and distort decisions.

### 17.4. Concurrent Upstream Incidents

If both candidate and legacy spike in 503s due to an upstream outage, rolling back candidate will not fix the outage. However, if candidate also emits extra retries or triggers double POSTs during the outage, you must still stop that distinct regression.

Guardrails should compare:

- Candidate vs. control in the same window.
- Traffic volume and operation mix.
- Upstream status/latency and network/proxy events.
- Physical attempts per logical call.
- Engine-specific pool pending/connection errors.

## 18. Dashboarding and Tracing Parity

### 18.1. Minimum Dashboard

A monitoring board should display:

| Panel | Required Series |
| --- | --- |
| Traffic split | Logical operations legacy/candidate per operation |
| Final outcomes | Success, business failure, unknown, timeout |
| HTTP statuses | 2xx/4xx/429/5xx per attempt |
| Errors | TLS, DNS, connect, read, pool timeout, decode |
| Latency | Logical p50/p95/p99, attempt p95/p99 |
| Retries | Retries/operation, backoff duration, exhausted |
| Pool | Active/idle/pending/acquire wait, connection creations |
| Resources | CPU, heap, GC pauses, threads/event-loops |
| Body | Raw/encoded/decoded size buckets where instrumented |
| Auth/security | 401/403, token refreshes, rejected destinations |
| Deployment/flags | Versions, flag revisions, percentage history |

### 18.2. Correlation and Tracing

For one logical operation:

- Parent span represents the operation.
- Each HTTP attempt gets a child span/event where instrumentation allows.
- Route decision appears as a low-cardinality attribute like `client_version`.
- Retry reason and attempt index aid debugging.
- Never put operation IDs/idempotency keys in metric labels.
- Traces/logs can carry protected correlation identifiers per data policy.
- Sampling must capture sufficient error evidence without logging raw bodies.

### 18.3. Avoiding Double Instrumentation

When candidate enables Micrometer Observation auto-instrumentation while the app keeps manual wrapping:

- One request may emit two spans.
- Counters may increment twice.
- Operation latency gets measured at different boundaries.
- Error statuses may be recorded differently.

Before rollout, verify metrics/tracing parity against a local HTTP server and confirm event counts and meter tags make sense. Never compare identically named metrics blindly if semantic boundaries shifted.

### 18.4. Logs Supporting Rollback

Bounded, structured logging:

~~~text
timestamp
downstream=orders
operation=create-order
client_version=candidate
rollout_revision=r42
outcome=unknown
http_attempts=2
error_category=transport_timeout
duration_ms=...
correlation_ref=<redacted-safe-ref>
~~~

This is an illustrative schema; never put raw keys, tokens, customer IDs, bodies, or query secrets in logs. During rollback, you must be able to identify **which operations hit candidate**, with detailed identifiers stored safely in an appropriate protected audit store.

## 19. Release Controller: Rollout State Machine

An automation/control plane can track these states:

~~~mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> DARK_DEPLOYED: Deploy candidate, 0%
    DARK_DEPLOYED --> TESTING: Contract/integration smoke
    TESTING --> CANARY: Preflight PASS
    CANARY --> HOLD: Data insufficient / suspicious
    HOLD --> CANARY: Evidence resolved
    CANARY --> RAMPING: Gates PASS
    RAMPING --> HOLD: Any soft failure
    RAMPING --> FULL: Gates PASS at all stages
    CANARY --> ROLLBACK: Hard stop / guardrail breach
    RAMPING --> ROLLBACK: Hard stop / guardrail breach
    FULL --> ROLLBACK: Regression within rollback window
    ROLLBACK --> VERIFY_OLD: Flag 0% for new traffic
    VERIFY_OLD --> RECOVER: In-flight review + reconciliation
    RECOVER --> DISABLED: Stable, incident closed
~~~

**Full auto-promotion is unnecessary** if operators lack sufficient data or have not rehearsed the kill switch. Automation may halt/roll back on clear hard-stops, while promotion should obey change policies and business risk.

### 19.1. Illustrative Gate Evaluator

~~~java
public record CanaryWindow(
        long operations,
        long timeouts,
        long serverFailures,
        long httpAttempts,
        double p95Millis,
        boolean telemetryComplete) {

    public CanaryWindow {
        if (operations < 0 || timeouts < 0
                || serverFailures < 0 || httpAttempts < 0
                || !Double.isFinite(p95Millis)
                || p95Millis < 0) {
            throw new IllegalArgumentException("Invalid metrics window");
        }
    }

    double timeoutRate() {
        return operations == 0
                ? 0.0 : (double) timeouts / operations;
    }

    double attemptsPerOperation() {
        return operations == 0
                ? 0.0 : (double) httpAttempts / operations;
    }
}

public enum GateAction {
    HOLD, PROMOTE, ROLLBACK
}

public final class CanaryGate {
    // Demo policy only; thresholds must be defined per system.
    public GateAction evaluate(
            CanaryWindow candidate,
            CanaryWindow control,
            boolean confirmedCriticalFailure) {

        if (confirmedCriticalFailure) {
            return GateAction.ROLLBACK;
        }
        if (!candidate.telemetryComplete()
                || !control.telemetryComplete()
                || candidate.operations() < 2_000
                || control.operations() < 2_000) {
            return GateAction.HOLD;
        }

        double timeoutDelta =
                candidate.timeoutRate() - control.timeoutRate();

        if (timeoutDelta > 0.003) { // +0.3 percentage points.
            return GateAction.ROLLBACK;
        }

        double attemptsDelta =
                candidate.attemptsPerOperation()
                        - control.attemptsPerOperation();

        if (attemptsDelta > 0.05) {
            return GateAction.HOLD;
        }

        if (candidate.p95Millis()
                > control.p95Millis() * 1.15) {
            return GateAction.HOLD;
        }

        return GateAction.PROMOTE;
    }
}
~~~

Public records/classes must go in separate Java files when implemented. This **illustrates how to encode a gate**, not a production policy. It lacks confidence intervals, traffic stratification, business correctness checks, `serverFailure` rate evaluation, absolute SLOs, and time windows. Never ship it to production solely because it compiles.

### 19.2. Essential Gate Tests

- Confirmed critical failure → immediate `ROLLBACK`.
- Missing candidate metrics → `HOLD`.
- Insufficient candidate/control samples → `HOLD`.
- Timeout regression past threshold → `ROLLBACK`.
- Retry amplification past threshold → `HOLD`.
- p95 regression past threshold → `HOLD`.
- All gates pass → eligible to `PROMOTE`, still requiring operator sign-off if change policy mandates it.
- Selection bias in candidate traffic → `HOLD` even if raw numbers look good.

## 20. Rollback Triggers and Priority

### 20.1. Triggers That Never Wait for More Data

Roll back immediately / open incident when confirmed:

- `Authorization`/cookie leak to wrong origin.
- Disabled TLS hostname verification.
- Cross-tenant data exposure.
- Candidate mis-maps monetary amounts or order statuses.
- Duplicate side-effecting POST or missing idempotency key.
- Schema conversion corrupts business data.
- Severe deadlock/resource leak threatening availability.
- Candidate call amplification threatening upstream quotas.

Never wait for "2,000 samples" once a severe correctness/security defect is confirmed.

### 20.2. Triggers Needing Multiple Windows

- p95/p99 regression of unclear significance.
- Rising CPU/GC without saturation.
- Simultaneous 503 rise in control.
- Minor metric drift from differing instrumentation.
- Low candidate traffic volume.
- One outlier tenant skewing large payloads.

Hold canary or dial percentage down while investigating. Never auto-promote when observability is impaired.

## 21. Rollback Runbook: Before, During, and After

**Runbooks must be written and rehearsed before rollout.** This is a template procedure, not runnable commands for a specific system.

### 21.1. Before an Incident

Prepare:

- Primary owner, backup, on-call, and escalation path.
- Feature flag identifiers per operation/downstream.
- Procedure to set candidate share to 0 and flip the emergency kill switch.
- Access to dashboards, logs, traces, and config audits.
- Way to verify updates reached all replicas.
- Operation IDs, client versions, and idempotency/reconciliation records in a protected store.
- Bounds on in-flight operations.
- Legacy transport resources warm and sized for 100% traffic.
- Code/deployment rollback plan if flags prove insufficient.
- External partner/support contacts for side-effect discrepancies.
- Retention window for keeping legacy ready.

### 21.2. When a Regression Is Detected

1. **Declare incident and freeze promotion.** Stop raising percentages.
2. **Halt new routing to candidate** via kill switch or setting `percentage=0`.
3. **Record audit trail:** rollout revision, timestamp, operator, reason, affected operations.
4. **Verify actual traffic:** newly routed candidate logical operations drop to 0 after propagation window; do not trust the config UI alone.
5. **Do not blindly cancel in-flight POSTs:** classify sent vs. queued vs. unknown outcome.
6. **Hold or drain resources safely:** avoid closing the candidate pool while active response streams remain.
7. **Watch legacy capacity:** pending pool, max connections, errors/latency as traffic returns.
8. **Compare post-rollback metrics:** do guardrails recover to baseline?
9. **Reconcile business side effects:** flag `UNKNOWN_OUTCOME`, invoke status lookup by operation key where contract permits.
10. **Publish incident update** with impact scope, next steps, risks, and owners.

### 21.3. Once the System Stabilizes

- Identify root cause and write a reproducible test.
- Snapshot redacted configs, versions, and telemetry.
- Compile list of operations needing reconciliation (via protected audit store, never exporting PII ad-hoc).
- Confirm zero duplicate writes, missing writes, or data corruption.
- Add regression tests before attempting the next rollout.
- Refine gates, feature flags, and runbooks as needed.
- Never delete the legacy adapter or persistent decision records while unresolved operations remain.
- Resume canary only after new change approval and evidence.

### 21.4. "Config Saved" Does Not Mean "Traffic Shifted"

Saving `candidatePercent=0` does not instantaneously update every instance:

- Feature-flag providers have caches/TTLs.
- In-flight requests already selected candidate.
- Retried/resumed jobs hold persisted candidate routes.
- Event-loop streams keep open connections alive.
- Partitioned instances may miss config updates.

Measure **new route decisions** and **actual wire attempts** past the propagation window; separate legitimate in-flight recovery from unexpected new candidate calls.

## 22. Rollback of POSTs and In-Flight Operations

### 22.1. States to Distinguish

| State | Meaning | Appropriate Action |
| --- | --- | --- |
| Request not yet sent | New operation can route to legacy | Zero remote side effect |
| Sending / incomplete response | Outcome uncertain | Hold context, await deadline/reconcile |
| 2xx/accepted received | Server confirmed outcome per contract | Do not send creation again |
| Business rejection received | Operation rejected | Do not auto-retry as transient |
| Connection reset after POST sent | Possibly committed | `UNKNOWN_OUTCOME`, reconcile |

### 22.2. Never Fall Back New → Old When POST Outcome Is Unknown

~~~java
// WRONG if candidate POST may already be committed by partner.
try {
    return candidate.createOrder(command, context);
} catch (RuntimeException timeoutOrFailure) {
    return legacy.createOrder(command, context);
}
~~~

This can create the resource twice, especially if legacy and candidate use different idempotency keys or canonicalized request bodies.

If the provider **genuinely enforces** idempotency and both adapters send identical keys/bodies/audiences, safe replay may be considered under strict policies and tests. The safer conservative default is:

- Never auto-fallback side-effecting calls after ambiguous failures.
- Persist operation state `UNKNOWN_OUTCOME`.
- Reconcile via partner status/idempotency lookup where available.
- Replay with the exact same key only when server contract and total deadline permit.
- If unresolvable, route to an audited manual review/compensating workflow.

### 22.3. Flag Rollback Does Not Roll Back Data

If candidate sent a DELETE or created an order, switching the route back to legacy **does not undo** it. If candidate wrote a new schema legacy cannot read, rolling back traffic can also break consistency. Verify **data and protocol backward compatibility** before migrating write paths; use expand/contract rollouts on the provider, versioned DTOs, or read compatibility before switching writers.

### 22.4. Long-Lived Streams and Async Jobs

With `WebClient`/streaming uploads:

- Streams can outlive flipping a flag back to 0.
- Closing connectors/pools immediately truncates bodies.
- Cancellation does not guarantee server-side work stops.
- Quiesce/drain with explicit deadlines and check for resource leaks.
- Message redelivery/job resumes must honor persisted route/idempotency contexts or controlled reconciliation.

## 23. Even GET Fallback Has Conditions

GET is normally safe/idempotent, so falling back from candidate to legacy **may** be acceptable when:

- The operation is genuinely read-only per upstream contract.
- Total deadline has not expired.
- Total retry/fallback budget is bounded.
- Auth audience, tenant, and destination are identical and valid.
- Wrong data is never masked via silent fallback.
- Candidate failures are counted and alerted even when legacy succeeds.

If candidate suffers a JSON schema mismatch, fallback shields the user yet can hide the regression from dashboards tracking only final success. Metrics must record candidate attempt failures and final outcomes separately.

### 23.1. Bounded Read Fallback

Illustrative design (not a default policy):

~~~java
OrderView getWithFallback(
        String id,
        CallContext ctx,
        java.time.Duration remainingBudget) {

    if (remainingBudget.isZero()
            || remainingBudget.isNegative()) {
        throw new IllegalStateException("Deadline exhausted");
    }

    try {
        return candidate.findOrder(id, ctx);
    } catch (PartnerTransientException ex) {
        // Fallback only when remaining deadline suffices,
        // request is read-only, and within the same trust boundary.
        metrics.recordCandidateFailure("transient");
        return legacy.findOrder(id, ctx);
    }
}
~~~

`PartnerTransientException` and `metrics` are project-defined abstractions. This fragment illustrates error taxonomy; production must pass the real remaining deadline into both clients, avoid chaining two full request timeouts, and never auto-fallback on auth/security/protocol violations.

## 24. Testing Routers and Kill Switches With Fake Adapters

Before enabling network canaries, prove the router invokes **only one adapter** per invocation.

### 24.1. In-Memory Decision Store for Tests Only

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

public final class TestRouteDecisionStore
        implements RouteDecisionStore {

    private final ConcurrentMap<String, ClientVersion> routes =
            new ConcurrentHashMap<>();

    @Override
    public ClientVersion getOrAssign(
            String operationId,
            Supplier<ClientVersion> proposal) {

        return routes.computeIfAbsent(
                operationId, ignored -> proposal.get());
    }
}
~~~

`ConcurrentHashMap.computeIfAbsent` makes atomic choices within **one JVM**. It does not persist across restarts or sync across replicas; never use it as a production decision store.

### 24.2. Fake Gateway With Counters

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingOrdersGateway implements OrdersGateway {
    public final AtomicInteger finds = new AtomicInteger();
    public final AtomicInteger creates = new AtomicInteger();
    private final String version;

    public CountingOrdersGateway(String version) {
        this.version = version;
    }

    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        finds.incrementAndGet();
        return new OrderView(id, version);
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand cmd, CallContext ctx) {
        creates.incrementAndGet();
        return new OrderView(ctx.logicalOperationId(), version);
    }
}
~~~

### 24.3. JUnit: Rollback Affects New Operations While Keeping Assigned Routes

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class RoutingOrdersGatewayTest {

    @Test
    void killSwitchAffectsNewPostButKeepsPersistedRoute() {
        CountingOrdersGateway legacy =
                new CountingOrdersGateway("legacy");
        CountingOrdersGateway candidate =
                new CountingOrdersGateway("candidate");

        AtomicReference<RolloutSettings> flags =
                new AtomicReference<>(
                        new RolloutSettings(100, 100, true, false));

        RoutingOrdersGateway router = new RoutingOrdersGateway(
                legacy,
                candidate,
                flags::get,
                new TestRouteDecisionStore(),
                "fixed-salt");

        CreateOrderCommand command =
                new CreateOrderCommand("C-7", 12000);

        CallContext oldOperation =
                new CallContext("tenant-A", "op-1", "idem-1");

        OrderView initial = router.createOrder(
                command, oldOperation);

        assertEquals("candidate", initial.status());

        // Operator rolls back traffic for NEW operations.
        flags.set(new RolloutSettings(0, 0, true, true));

        // Simulate resume/retry of already assigned operation
        // without real HTTP side effects (fake gateway only).
        OrderView resumed = router.createOrder(
                command, oldOperation);

        assertEquals("candidate", resumed.status());

        CallContext newOperation =
                new CallContext("tenant-A", "op-2", "idem-2");

        OrderView newResult = router.createOrder(
                command, newOperation);

        assertEquals("legacy", newResult.status());
        assertEquals(2, candidate.creates.get());
        assertEquals(1, legacy.creates.get());
    }

    @Test
    void disabledFlagRoutesReadsToLegacy() {
        CountingOrdersGateway legacy =
                new CountingOrdersGateway("legacy");
        CountingOrdersGateway candidate =
                new CountingOrdersGateway("candidate");

        RoutingOrdersGateway router = new RoutingOrdersGateway(
                legacy, candidate,
                () -> new RolloutSettings(100, 100, false, false),
                new TestRouteDecisionStore(),
                "fixed-salt");

        OrderView result = router.findOrder(
                "A-101",
                new CallContext("tenant-A", "read-1", ""));

        assertEquals("legacy", result.status());
        assertEquals(1, legacy.finds.get());
        assertEquals(0, candidate.finds.get());
    }
}
~~~

This test uses fake adapters so there are no remote side effects. In a real app, **resuming a POST** must follow idempotency/reconciliation protocols; route persistence alone does not guarantee commands cannot run twice.

### 24.4. Additional Tests to Add

- 0% candidate: all new operations hit legacy.
- 100% candidate: all eligible new operations hit candidate.
- 1%/5%: deterministic bucketing and monotonic cohort assignment.
- Same tenant and operation → identical route while config stays unchanged.
- `emergencyDisable` overrides percentages.
- Flag provider error → fail-safe behavior per design.
- Two threads sharing an operation ID → single atomic stored decision.
- Two replicas/restart → route persists accurately, not reset in memory.
- Flag update mid-operation → route does not flip.
- Zero raw tenants/keys written to metrics.
- Sticky cohorts do not weaken authorization/scope checks.
- Kill switch can be toggled and its effect observed.

## 25. HTTP Characterization and Wire Tests Before Rollout

Fake router tests do not verify HTTP behavior. Run contract tests on both adapters using their **real transport**.

### 25.1. Shared Tests for Both Implementations

| Case | Legacy Expectation | Candidate Expectation |
| --- | --- | --- |
| GET 200 JSON | Same domain result | Same domain result |
| GET 404 | Same not-found mapping | Same |
| POST 201 | Same order result | Same |
| POST 409/422 | Business error | Same |
| HTTP 429 `Retry-After` | Parsed and bounded | Same |
| HTTP 503 GET retries | Same attempts/deadline | Same |
| HTTP 503 POST | Same idempotency safety | Same |
| Malformed JSON | Protocol error | Same |
| Cross-host redirect | Zero credential leak | Same |
| Timeout after POST body | `UNKNOWN_OUTCOME` | Same |
| Identity/gzip | Same decoded result | Same |
| Connection reset | Same safe error taxonomy | Same |
| Empty body/204 | Same contract | Same |
| Cancellation | Zero extra retries | Same |
| Pool limit/concurrency | Within allowed budget | Within allowed budget |

### 25.2. `MockWebServer` Example: Two Clients, One Response Contract

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

class MigrationHttpParityTest {

    @Test
    void legacyAndCandidateDecodeSameResult() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            String body = """
                    {"id":"A-101","status":"PAID"}
                    """;

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(body));

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(body));

            String base = upstream.url("/").toString();

            RestTemplate oldClient = new RestTemplate();
            RestClient newClient = RestClient.builder()
                    .baseUrl(base)
                    .build();

            OrderView oldResult = oldClient.getForObject(
                    base + "v1/orders/A-101", OrderView.class);

            OrderView newResult = newClient.get()
                    .uri("/v1/orders/{id}", "A-101")
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(OrderView.class);

            assertEquals(oldResult, newResult);
            assertEquals(2, upstream.getRequestCount());

            RecordedRequest oldWire =
                    upstream.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest newWire =
                    upstream.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(oldWire);
            assertNotNull(newWire);
            assertEquals("GET", oldWire.getMethod());
            assertEquals("GET", newWire.getMethod());
            assertEquals(oldWire.getPath(), newWire.getPath());

        } finally {
            upstream.shutdown();
        }
    }
}
~~~

This verifies basic decoding/method/path over HTTP loopback sockets. Real tests must use the **actual configured beans/request factories**—not bare `new RestTemplate()` and default `RestClient`—to prove production config. Add auth/headers/redirects/timeouts/TLS/observable spans per migration contract. This test does not verify connection pools, TLS, or side-effect idempotency.

### 25.3. Retry Amplification Test

If a decorator intends at most 3 GET attempts:

1. `MockWebServer` returns 503, 503, 200.
2. Send **one logical GET**.
3. Assert exactly one final success.
4. Assert `getRequestCount() == 3` when wire policy forbids hidden retries.
5. Assert request paths/methods/auth are accurate.
6. Assert retry delays/deadlines via an injected clock/scheduler.
7. Verify no separate transparent transport retries inflate the count.

For POST, failover/retry tests need an idempotency contract and must **never use a production partner** to test double side effects.

## 26. Managing Two Transport Engines Simultaneously

Running legacy and candidate side-by-side can **increase total resource consumption**, even at 1% candidate traffic.

### 26.1. Capacity Calculations

- Legacy pool must still handle full traffic on rollback.
- Candidate pool needs enough resources for its cohort with an explicit cap.
- Combined max connections (old + new) must stay within partner quotas.
- Event loops/worker threads must fit CPU/memory budgets.
- TLS handshakes spike when the candidate pool starts cold.
- Proxy max concurrent connections could be hit.
- Rate limiters may need to divide quotas across both adapters and multiple replicas.
- Shadow traffic counts toward upstream quotas where enabled.

### 26.2. Isolate Pools per Downstream

A single new pool shared across Orders, Payments, and Catalog allows long Catalog streams to exhaust resources and time out Orders. If legacy isolated pools by downstream, candidate should keep equivalent isolation unless proven otherwise.

### 26.3. Rolling Back When the Legacy Pool Is Idle

If 100% of traffic ran on candidate for a long stretch, legacy connections may have evicted/gone cold. To preserve rollback readiness:

- Keep legacy beans alive with valid trust/proxy configs.
- Ensure connections can re-establish safely when traffic shifts back.
- Reserve sufficient pool acquire and TLS handshake headroom.
- Never scale legacy capacity to 0 before the rollback window closes.
- Never fire side-effecting POSTs as health checks to keep pools warm.

## 27. Migrating Blocking to Reactive: Rollout Looks Very Different

Blocking `RestTemplate`/`RestClient` → reactive `WebClient` can alter:

- Thread-per-call vs. event-loop.
- Return values vs. `Mono`/`Flux`.
- Cancellation semantics.
- Backpressure.
- Codec/`DataBuffer` memory.
- Pool/stream concurrency.
- Tracing context propagation.
- Retry subscription semantics.
- Error mapping.
- Response body lifetimes.

If the application port remains blocking while the new adapter calls `WebClient.block()`, identify which thread blocks. **Never block the Reactor Netty event-loop**, never scale `boundedElastic` workers unboundedly, and never mistake cancellation for rolling back a remote POST.

### 27.1. Additional Reactive Migration Gates

- Event-loop utilization and blocked-thread detection.
- Pending connection/stream queues.
- Buffer allocation/discard/release.
- Codec max in-memory limits.
- `Flux` consumer backpressure.
- Cancelling active requests without leaks.
- Time-to-first-item and total stream completion.
- Exception vs. reactive error channel parity.
- Context propagation across scheduler switches.

### 27.2. Long-Lived Streams When Flags Flip Back to 0

Track which client owns active streams, plus drain policies, max stream durations, and shutdown deadlines. Never shut down the candidate connector immediately when flipping the flag, which truncates mid-stream; on critical security incidents, terminate cleanly and reconcile incomplete data.

## 28. Security and Compliance During Progressive Rollout

Feature flags and shadowing can route data onto new code paths, so check:

- Identical truststore/hostname verification/mTLS.
- `Authorization` tokens have exact audience/scope/tenant.
- Never forward tokens/cookies across cross-origin redirects.
- Candidate never logs raw requests/responses or sensitive trace baggage.
- Shadow sampling reads only permitted data with bounded retention.
- Candidate traffic stays within egress allowlists.
- Identical TLS/proxy posture; never trust-all certificates to "fix canary."
- Audit who changes percentages or kill switches.
- Never put customer/order IDs in telemetry labels.
- Flag configs cannot be altered via external user input.
- Test error-body redaction when 401/403/5xx return stack traces or PII.
- Protect idempotency keys and operation recovery records.

Any confirmed security flaw halts candidate immediately—never wait for latency numbers to look pretty.

## 29. Failure Injection Matrix

To prepare for rollback, inject faults before rollout:

| Failure Injection | Expectation |
| --- | --- |
| Candidate HTTP 503 GET | Bounded retry or typed error |
| Candidate HTTP 429 long `Retry-After` | Honors delay/deadline |
| Candidate connection refused | Zero infinite retries |
| Candidate TLS trust failure | Fails closed, no unsafe fallback |
| Candidate proxy authentication error | Clear error category |
| Candidate malformed JSON 200 | Protocol error, never silent success |
| Candidate 404 mismatch | Contract test FAILS |
| Candidate duplicate POST lost response | `UNKNOWN_OUTCOME` + same-key recovery |
| Flag provider unavailable | Fail-safe routing policy |
| Slow flag update propagation | Metrics reflect mixed route decisions |
| Concurrent identical operation ID | Single persisted route assignment |
| Candidate pool pending climbs | Gate `HOLD`/`ROLLBACK` |
| Candidate missing metrics/traces | Gate `HOLD` |
| Runtime rollback mid-stream | Controlled drain/cancel |
| Cold legacy pool | Capacity/handshake verified |
| Upstream outage affecting both | Do not misattribute all errors to candidate |
| Metrics backend outage | Never auto-promote while blind |
| Token rotation mid-canary | Retry/auth semantics never leak credentials |
| Config revision conflict | Audit + last-known-safe policy |

Tests can use `MockRestServiceServer` for `RestClient` request contracts and `MockWebServer`/WireMock for network behaviors. Production incident drills need controlled environments to avoid corrupting real data.

## 30. Example: Reading a Dashboard During Rollout

Suppose a window sees **20,000 logical GET operations**, with candidate serving **5% of real traffic** (~1,000 calls). Hypothetical numbers:

| Metric | Legacy (19,000) | Candidate (1,000) |
| --- | ---: | ---: |
| Final success rate | 99.7% | 99.6% |
| Timeout rate | 0.10% | 0.20% |
| Retry attempts per operation | 0.06 | 0.11 |
| p95 latency | 190 ms | 225 ms |
| p99 latency | 480 ms | 700 ms |
| Pool pending p95 | 2 ms | 27 ms |

These are **hypothetical numbers**, not a real run.

Reasonable observations:

- Candidate p95 is roughly **18.4%** higher than legacy (`225/190 - 1`).
- Timeouts rose by **0.1 percentage points**, doubling relatively though event counts remain small.
- Retry attempts per operation climbed, possibly due to retry policies or upstream cohort mix.
- Pool pending rose noticeably; inspect pool config and connection reuse.
- Candidate p99 over 1,000 samples fluctuates heavily; avoid concluding from a single window.
- With a 15% relative p95 gate, **`HOLD`** or roll back per policy and inspect pooling before promoting.

**You cannot conclude for certain candidate is slower solely due to the HTTP engine** if the cohort handles larger payloads or routes via a different proxy path. Check payload sizes, regions, upstream statuses, and time windows.

### 30.1. If a Duplicate Order Is Confirmed

Even if candidate p95 is 150 ms with near-zero error rate, a confirmed duplicate write mandates **rolling back the write cohort and reconciling**. Hard-stop correctness defects are never averaged away into a composite performance score.

## 31. Retiring Legacy After Full Rollout: Never Delete Too Early

100% candidate traffic does not mean legacy can be deleted immediately.

### 31.1. Rollback Window Exit Criteria

Before retiring legacy:

- 100% candidate operations ran long enough across traffic patterns/seasonality.
- Zero pending unknown outcomes remain from legacy or candidate.
- Zero scheduled jobs will resume with persisted `LEGACY` routes.
- Long-lived responses/uploads have drained.
- No trusted production fallback depends on legacy.
- Candidate dashboards/alerts replace legacy coverage.
- Capacity and resilience verified through peak traffic.
- Security/audit records have no code dependencies on legacy.
- Rollback dependency window closed per change policy.
- Old connection pools/threads/clients closed per lifecycle.

### 31.2. Cleanup Must Preserve Evidence

Deleting legacy code is distinct from deleting audit/recovery records. Retain decision docs, rollout revision history, postmortems, and sanitized contract evidence per retention policy. If operation records store a route version, manage its schema migration rather than dropping the column while jobs can still resume.

### 31.3. Practical Reverse Migration

If a bug surfaces after deleting legacy, rolling back requires **redeploying** an older release rather than flipping a kill switch. Therefore base legacy retirement on rollback horizons and risk, not merely eagerness to trim code duplication.

## 32. Rollout Plan Template for Change Reviews

~~~yaml
migrationPlanExample:
  downstream: orders-partner
  businessOwner: orders-team
  operationalOwner: on-call-team
  operation: find-order
  legacyAdapter: legacy-orders
  candidateAdapter: restclient-orders
  rolloutMechanism:
    type: stable-tenant-cohort
    saltVersion: orders-migration-v1
    safeDefault: LEGACY
    killSwitch: orders-candidate-disable
    initialPercent: 0
  prerequisites:
    characterizationTests: PASS
    httpsProxyTlsTests: PASS
    codecAndErrorContractTests: PASS
    metricsTraceParity: PASS
    rollbackDrill: PASS
  stages:
    - {name: dark, candidatePercent: 0}
    - {name: allowlist, candidatePercent: 0}
    - {name: canary, candidatePercent: 1}
    - {name: rampA, candidatePercent: 5}
    - {name: rampB, candidatePercent: 25}
    - {name: rampC, candidatePercent: 100}
  gate:
    window: 30m
    minimumSamplePerCohort: 2000
    hardStop: [confirmed-data-corruption, credential-leak]
    metrics: [logical-error-rate, timeout-rate, p95, p99, retries-per-operation, pool-pending]
    actionWhenInsufficientData: HOLD
  rollback:
    setNewTrafficCandidatePercent: 0
    retainPersistedWriteDecisions: true
    reviewInFlightOperations: true
    confirmLegacyCapacity: true
    reconcileUnknownOutcomes: true
  evidence:
    dashboard: internal-link-placeholder
    contractTestRun: internal-link-placeholder
    rolloutRevision: pending
~~~

This is a **lesson template**, not an actual Spring/feature-flag provider config schema. Replace placeholders with internally managed references if adopted, without storing secrets/tokens/PII. Stage parameters, thresholds, and owners must be decided by the project.

### 32.1. What a Decision Record Should Include

- Why migration is needed, plus old and new versions.
- Approved behavioral differences.
- All guardrails and hard-stop conditions.
- Baseline metrics and test results.
- Rollout unit/cohort strategy.
- Gate-driven timeline rather than fixed calendar dates alone.
- Owners and permissions for toggling flags.
- Rollback plan and in-flight recovery.
- Known unknowns and risk acceptances.
- Evidence links and status.

## 33. Production-Readiness Checklist

### Pre-Rollout

- [ ] Both adapters implement the same application port.
- [ ] Candidate alters no contracts without explicit decisions.
- [ ] Transport engine, pool, DNS, proxy, TLS, and timeouts inventoried.
- [ ] JSON/codec/error mappings tested with golden fixtures.
- [ ] Retries, `Retry-After`, idempotency, and body replayability tested.
- [ ] GET and POST have independent feature flags.
- [ ] Sticky routing by tenant/operation clearly defined.
- [ ] Persisted routes for restartable writes, keeping idempotency keys.
- [ ] Flags default safely to legacy and include an emergency disable.
- [ ] No shadowing of production side-effecting POSTs.
- [ ] Candidate has metrics/tracing/logging/redaction parity.
- [ ] Dashboards separate logical operations from HTTP attempts.
- [ ] Control/canary traffic mix visibility exists.
- [ ] Hard-stops and soft guardrails approved upfront.
- [ ] Minimum samples/time windows fit each operation.
- [ ] Legacy keeps capacity for 100% traffic on rollback.
- [ ] Rollback drill and reconciliation procedure ready.
- [ ] On-call, incident owner, and partner escalation clear.

### During Rollout

- [ ] Advance each phase only after gates PASS.
- [ ] Verify actual routed percentage, not just configured percentage.
- [ ] Never auto-promote if metrics vanish or samples are too small.
- [ ] Watch p95/p99, timeout/error categories, and retry amplification.
- [ ] Watch pool pending, TLS/connects, CPU/GC, and memory.
- [ ] Distinguish upstream outages from candidate-specific regressions.
- [ ] Never redirect credentials to wrong hosts.
- [ ] Any confirmed duplicate-write/data-leak triggers immediate hard-stop.
- [ ] Audit rollout revisions and flag changes.
- [ ] Handle in-flight POSTs and streams intentionally.

### Post-Rollout / Post-Rollback

- [ ] After rollback, verify new route decisions revert to legacy.
- [ ] Reconcile or manually review `UNKNOWN_OUTCOME` operations.
- [ ] Add regression tests for root causes before retrying migration.
- [ ] Do not remove legacy early before rollback window ends.
- [ ] Retire old pools/connectors only after active/restartable operations finish.
- [ ] Artifacts/reports contain zero secrets or PII.
- [ ] Baselines and decision records archived per retention policy.

## 34. Comprehensive Hands-On Exercise

You are migrating from `RestTemplate` + Apache HC5 to `RestClient` + JDK HttpClient for Orders Partner. The upstream offers a GET order lookup, a POST create order with `Idempotency-Key`, and a quota of 100 requests/second per credential. The system runs 4 replicas, each with its own connection pool.

1. List transport, converter, error-mapping, and observability behaviors to preserve.
2. Create `OrdersGateway`, both adapters, and `RoutingOrdersGateway`.
3. Split GET and POST feature flags, defaulting to 0% candidate.
4. Implement a stable tenant bucketing function; test 0/1/5/100%.
5. Prove ramping 1% to 5% keeps the initial 1% cohort on candidate rather than flipping back to legacy.
6. Add global disable and emergency kill switch; test precedence order.
7. Use an atomic/persistent decision store to freeze POST routes.
8. Flip the flag while resuming the same logical operation and verify its route stays unchanged.
9. Write shared contract tests for URL, method, JSON, headers, and 200/201/404.
10. Write tests for 429 `Retry-After`, 503 retry counts, and POST timeouts.
11. Use `MockWebServer` to count physical HTTP requests and catch unexpected transparent retries.
12. Use local HTTPS/proxy test servers to verify TLS/hostname verification.
13. Verify candidate keeps the same `Authorization` audience/tenant and never leaks via redirects.
14. Configure low-cardinality `client_version`/`operation`/`downstream` metrics.
15. Build dashboards for traffic split, p50/p95/p99, errors, retries, and pool pending.
16. Implement a `HOLD/PROMOTE/ROLLBACK` gate with correctness hard-stops.
17. Build a scenario with incomplete metrics → `HOLD`.
18. Build a scenario with rising candidate timeout rate → `ROLLBACK`.
19. Build a scenario with higher candidate p95 yet low sample count → `HOLD`.
20. Implement read-only shadow GET with its own shadow QPS cap; never return candidate results.
21. Explain why create-order POSTs must not be shadowed in production.
22. Enforce total deadlines so GET fallback never chains two full timeouts.
23. Simulate a committed POST with lost response, test flag rollback and reconciliation.
24. Rehearse a kill switch with propagation delay and in-flight operations.
25. Calculate combined max connections (old + new) and 4-replica quota at 50% canary.
26. Write a runbook with owner, triggers, steps, verification, in-flight recovery, and post-incident review.
27. Simulate an upstream outage hitting both legacy and candidate; compare metrics within the same window.
28. Define exit criteria for retiring legacy without breaking scheduled resumes.

## 35. Self-Check Questions

**1. Why deploy dark before canary?**  
To verify boot/wiring, pool resources, and metric availability before shifting any business traffic to candidate.

**2. How does canary differ from shadow?**  
Canary returns candidate results to real requests; shadow only compares candidate results without changing the authoritative response, yet still generates load and privacy risk.

**3. Why is per-retry random selection unsafe?**  
One logical operation can switch adapters mid-attempt, breaking stickiness, complicating diagnostics, and risking duplicate POSTs.

**4. Does rolling back the flag cancel a committed remote POST?**  
No. Rollback only adjusts new routing; in-flight and unknown outcomes require separate reconciliation.

**5. When a candidate POST times out, should you immediately fall back to legacy?**  
Not by default. The POST may have committed. Replay only if the partner guarantees idempotency with identical keys/bodies, or reconcile first.

**6. Why separate logical operation metrics from physical HTTP attempt metrics?**  
Retries, redirects, token refreshes, and transport behavior can emit multiple wire requests from a single operation.

**7. Why not make decisions from the p99 of 20 canary requests?**  
The sample is far too small and estimates are unstable; sufficient volume/time windows and proper cohort comparisons are needed.

**8. Should you ramp candidate from 5% to 10% while metrics are missing?**  
No. Missing telemetry is normally a `HOLD` condition because gates cannot be verified.

**9. Does a confirmed data leak wait for minimum sample size?**  
No. It is a hard-stop requiring halting candidate and triggering incident response immediately.

**10. After setting the flag to 0, why might candidate HTTP requests still appear?**  
Due to in-flight operations, persisted routes on retryable POSTs, config propagation delay, or long-lived streams. Classify them before concluding rollback failed.

**11. Why must the legacy pool keep capacity even at 100% candidate?**  
Rollback can return 100% of new traffic to legacy; a cold or undersized legacy pool triggers a secondary outage.

**12. Why can tenant percentage cohorts diverge from actual request percentages?**  
Tenants generate uneven traffic volumes. Measure actual logical operations and rates per cohort.

**13. When is it safe to remove the legacy adapter?**  
Once the policy rollback window ends, candidate has proven stable through peak traffic, zero unresolved/in-flight/restartable legacy operations remain, and retirement is approved.

**14. Why must contract tests run against both adapters?**  
To verify request/response/error semantics depended on by the application match, not merely that candidate passes a happy path.

**15. Why does reactive migration need extra gates?**  
Because changing the execution model, event loops, cancellation, backpressure, `DataBuffer` ownership, and context propagation introduces failure modes absent from blocking paths.

## Conclusion

**Incremental rollout** is safe only when canary percentages align with stable operation/cohort boundaries, application ports preserve contracts, retries and idempotency never switch routes inside a logical POST, and **every phase rests on solid metric evidence**. Metrics must separate logical outcomes, HTTP attempts, retry amplification, latency, resource pools, and security/business errors. **Rollback must be rehearsed beforehand**, backed by kill switches, owners, audits, verification of effect, and reconciliation for dispatched operations.

A successful migration does not merely reach 100% candidate traffic—it proves **the ability to detect regressions, contain blast radius, recover operations, and protect data** when real-world conditions diverge sharply from test environments.
