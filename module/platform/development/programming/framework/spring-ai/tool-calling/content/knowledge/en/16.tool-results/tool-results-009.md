# Recording Data Sources and Retrieval Timestamps for Verification

A tool result may be accurate at query time yet already stale when the user reads the answer. The model can also interpret data without preserving source attribution if the callback returns only a plain string or number. Therefore, tool results should carry provenance and the timestamp when the application retrieved the data so users, systems, and auditors can verify the answer.

In Spring AI, the callback is responsible for returning a result to the tool calling flow. The application decides how that result is structured, how provenance is recorded, and how auditing is stored. A result can contain business data, an evidence ID, source name, retrieval timestamp, source update timestamp, and freshness status. The model can use these fields when explaining results; the backend still needs to maintain trustworthy records and map evidence IDs to verified sources.

## After this lesson, you will be able to

- Distinguish when the application read the data from when the source updated or published it.
- Design tool result DTOs with provenance and evidence IDs.
- Record UTC timestamps using `Instant` and `Clock`.
- Preserve source attribution when a tool aggregates multiple records or services.
- Handle sources lacking timestamps, cached data, and stale results.
- Provide evidence to the model without letting the model fabricate URLs or citations.
- Store audit records for verification without leaking sensitive data.
- Test retrieval timestamps, freshness, and evidence mapping.

## Why do tool results need provenance?

Suppose a user asks: "Where is order DH-1024 right now?". The tool queries the shipping service and returns status `IN_TRANSIT`. That status alone is insufficient to determine:

- Which shipping system did the data come from?
- What time did the application read the status?
- When did the source last update that status?
- Was the data read live or served from a cache?
- Is there a reference ID to inspect the original record?
- Is the result fresh enough to give a "current" answer?

Provenance answers these questions. It separates business content from evidence of where and when that content was obtained.

A tool result should carry at least two groups of information:

1. **Business data:** order status, balance, customer details, or computed output.
2. **Verification information:** source, retrieval timestamp, source update timestamp if available, record reference or evidence ID, and freshness status.

~~~mermaid
flowchart TD
    A[Tool receives request] --> B[Read data source]
    B --> C[Business data]
    B --> D[Source metadata and timestamps]
    C --> E[Result with provenance]
    D --> E
    E --> F[ToolCallback returns result]
    F --> G[Model interprets with evidence]
    E --> H[Audit store / evidence registry]
    G --> I[Answer with citations]
    H --> J[Application verifies evidence ID]
~~~

Provenance does not prove the data is guaranteed accurate. It tells reviewers where the data came from and when it was retrieved so they can assess reliability, freshness, and traceability.

## Distinguishing timestamp types

Do not overload a single timestamp field with multiple meanings. The following timestamps are usually distinct:

| Field | Meaning | Provided by |
|---|---|---|
| `sourcePublishedAt` | When the source published the document or record | Source system |
| `sourceUpdatedAt` | When the data at the source was most recently updated | Source system |
| `retrievedAt` | When the application read the data from the source | Application |
| `servedAt` | When the application returned the data to the caller | Application |
| `originFetchedAt` | When the data was fetched from the origin before entering cache | Cache/client metadata |
| `eventOccurredAt` | When the business event actually occurred | Event-emitting system |

For instance, an order is delivered at 09:00, the shipping system updates the record at 09:03, the application reads it at 09:05, and returns the answer at 09:05:02. These four instants are not interchangeable.

In particular:

- Do not label an upstream-supplied timestamp as `retrievedAt`.
- Do not substitute `Instant.now()` for a missing `sourceUpdatedAt`; doing so gives the false impression that the source just updated.
- Do not use the time the model answered as the time the data was read.
- If the source update time is unknown, represent it as absent or status `UNKNOWN`, while keeping the application-recorded `retrievedAt`.

## Designing a result DTO with provenance

For `@Tool` methods, return a structured DTO instead of a concatenated string. For example:

~~~java
public record SourceEvidence(
        String evidenceId,
        String sourceId,
        String sourceLabel,
        Instant retrievedAt,
        Instant sourceUpdatedAt,
        Freshness freshness,
        String sourceVersion,
        String recordReference,
        boolean cacheHit,
        Long cacheAgeSeconds
) {
}

public record OrderStatusToolResult(
        String orderId,
        String status,
        String currentLocation,
        SourceEvidence evidence
) {
}
~~~

Field meanings:

- `evidenceId`: unique ID generated by the application to look up the evidence record.
- `sourceId`: stable source identifier in the internal registry.
- `sourceLabel`: application-determined source name.
- `retrievedAt`: timestamp when the application fetched the data.
- `sourceUpdatedAt`: source-provided timestamp, optional.
- `sourceVersion`: version or revision if supported by the source.
- `recordReference`: sanitized record reference code.
- `cacheHit` and `cacheAgeSeconds`: cache details if the result came from cache.

Not every tool needs every field. Pick metadata meaningful for the specific source. If caching is not used, omit cache fields. If the source lacks versioning, leave that field absent rather than fabricating a dummy value.

The returned DTO must align with how Spring AI serializes tool results. For method-based tools, use serializable types; for function callbacks, use supported POJOs/records. If using a custom result converter, inspect the actual output the model receives to ensure provenance is not stripped out.

## Recording retrievedAt from the application

The application itself should record when reading from the source completed. Use `Instant` to store absolute UTC instants and inject `Clock` so tests can control time.

Example service reading order status:

~~~java
@Service
public class OrderQueryService {

    private final ShippingGateway shippingGateway;
    private final Clock clock;
    private final EvidenceIdGenerator evidenceIdGenerator;

    public OrderQueryService(
            ShippingGateway shippingGateway,
            Clock clock,
            EvidenceIdGenerator evidenceIdGenerator) {
        this.shippingGateway = shippingGateway;
        this.clock = clock;
        this.evidenceIdGenerator = evidenceIdGenerator;
    }

    public OrderStatusToolResult getStatusForTenant(String orderId, String tenantId) {
        ShippingSnapshot snapshot = shippingGateway.getStatus(orderId, tenantId);

        Instant retrievedAt = clock.instant();
        Freshness freshness = evaluateFreshness(
                snapshot.updatedAt(),
                retrievedAt,
                Duration.ofMinutes(5)
        );

        SourceEvidence evidence = new SourceEvidence(
                evidenceIdGenerator.nextId(),
                "shipping-provider",
                "Shipping System",
                retrievedAt,
                snapshot.updatedAt(),
                freshness,
                snapshot.version(),
                snapshot.reference(),
                false,
                null
        );

        return new OrderStatusToolResult(
                snapshot.orderId(),
                snapshot.status(),
                snapshot.currentLocation(),
                evidence
        );
    }
}
~~~

Here `snapshot.updatedAt()` is the timestamp supplied by the shipping source; `clock.instant()` is when the application finished reading the snapshot. Keeping the two fields separate tells readers how old the source data was at query time.

In a real project, `ShippingSnapshot`, `EvidenceIdGenerator`, and `ShippingGateway` are application types. Ensure the gateway returns source timestamps only after verifying the response and validating timestamp formats.

### Configuring Clock

You can provide a UTC clock as a Spring bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

In unit tests, use a fixed clock:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-27T13:00:00Z"),
        ZoneOffset.UTC
);
~~~

This keeps timestamp tests deterministic regardless of when tests run or the machine's timezone. Store timestamps in UTC; convert to local timezones only when displaying to users.

## Attaching provenance to @Tool methods

Tools should return results with evidence rather than business data alone:

~~~java
@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up order status and source update metadata")
    public OrderStatusToolResult getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");

        return orderQueryService.getStatusForTenant(orderId, tenantId);
    }
}
~~~

In this example, the tool receives `orderId` from model-generated JSON and `tenantId` from application-populated context. The service must verify permission to view the order before querying. Do not place tenant IDs in model-generated parameters.

The tool result carries `evidence` about the source and read time. When synthesizing the answer, the model can say: "According to the Shipping System, the order is in transit; the data was read at 20:00 UTC and the source updated it at 19:58 UTC." The application should convert timestamps to the user's timezone and validate formatting before display.

## Distinguishing direct reads from cache-served reads

When data comes from a cache, `retrievedAt` is easily misunderstood. If the application reads a cached entry at 10:05, that does not mean the origin data was just fetched at 10:05.

Record explicitly:

- `servedAt`: when the current request read the data from cache.
- `originFetchedAt`: when the cache/client fetched the data from the origin.
- `sourceUpdatedAt`: when the origin says the record was updated.
- `cacheAgeSeconds`: age of the cached entry at serve time.

Example:

~~~java
public record CachedSourceEvidence(
        String evidenceId,
        String sourceId,
        Instant servedAt,
        Instant originFetchedAt,
        Instant sourceUpdatedAt,
        long cacheAgeSeconds,
        boolean cacheHit
) {
}
~~~

If the cache returns `originFetchedAt=10:00` and the request reads the cache at 10:05, `cacheAgeSeconds` is approximately 300 seconds. Recording only `retrievedAt=10:05` could mislead the model into thinking the data came live from the origin at 10:05.

Cache metadata must originate from a trustworthy cache layer. Never let the model fill in `cacheHit` or `cacheAgeSeconds`. If the origin fetch time is unknown, record `UNKNOWN` or omit the field rather than guessing from the cache read time.

## Computing and expressing data freshness

Freshness can be evaluated from the difference between the current time and the appropriate timestamp. Pick the timestamp matching the data's semantics:

- For source records, use `sourceUpdatedAt`.
- For data determinable only at query time, use `retrievedAt` and state clearly that it is the read time.
- For caches, consider both `originFetchedAt` and `cacheAgeSeconds`.

Example simple policy:

~~~java
public enum Freshness {
    FRESH,
    STALE,
    UNKNOWN
}

public Freshness evaluateFreshness(
        Instant sourceUpdatedAt,
        Instant retrievedAt,
        Duration maxAge) {

    if (sourceUpdatedAt == null) {
        return Freshness.UNKNOWN;
    }

    Duration age = Duration.between(sourceUpdatedAt, retrievedAt);

    if (age.isNegative()) {
        return Freshness.UNKNOWN;
    }

    return age.compareTo(maxAge) <= 0
            ? Freshness.FRESH
            : Freshness.STALE;
}
~~~

A future timestamp can stem from clock skew or corrupt data; do not treat it as fresh. Mark it `UNKNOWN` and log the anomaly for investigation.

The `maxAge` threshold must match the business domain. Stock prices may require seconds; administrative record statuses may allow minutes; policy documents may allow days or months. Do not apply one freshness threshold across all tools.

If data is stale, the application can:

- Return the result tagged `STALE` so the model communicates it clearly.
- Attempt to refresh from the source if time budget permits.
- Refuse to state a "current" conclusion when data exceeds a critical threshold.
- Ask the user to confirm or trigger a fresh lookup.

Do not omit freshness metadata just because stale data still has reference value. The model must know the difference between "current state" and "state at last read."

## Preserving provenance when aggregating multiple sources

A single tool may read multiple sources, or the model may invoke multiple tools in one turn. Do not collapse multiple sources into a single `source` field when different parts of the data originate from different systems.

Example aggregated result:

~~~java
public record EvidenceReference(
        String evidenceId,
        String sourceId,
        Instant retrievedAt,
        Instant sourceUpdatedAt
) {
}

public record CustomerOverviewResult(
        CustomerSummary customer,
        List<OrderSummary> recentOrders,
        List<EvidenceReference> evidence
) {
}
~~~

If profile information comes from CRM and orders come from the Order Service, the evidence list must retain both sources. Each evidence ID links to a specific source record and its own retrieval timestamp.

When multiple tool calls run concurrently, each callback should generate metadata for its own result. When the application aggregates them, preserve each part's evidence ID and timestamp. Do not stamp the final conversation completion time onto every source because actual read times may differ.

If a combined timestamp is needed, you can add `assembledAt` or `responseGeneratedAt` while preserving each piece of evidence's individual `retrievedAt`.

## Letting the model cite by evidence ID

A safe pattern is exposing application-generated evidence IDs and metadata to the model and instructing it to cite those IDs when stating conclusions. The backend uses those IDs to look up verified references.

Example tool result content:

~~~json
{
  "orderId": "DH-1024",
  "status": "IN_TRANSIT",
  "evidence": {
    "evidenceId": "ev-8f13",
    "sourceLabel": "Shipping System",
    "retrievedAt": "2026-11-27T13:00:00Z",
    "sourceUpdatedAt": "2026-11-27T12:58:00Z",
    "freshness": "FRESH"
  }
}
~~~

The model can state that the status came from the shipping source and cite `[ev-8f13]`. The application verifies that the evidence ID exists in the current request's registry before rendering links or citations.

Never let the model synthesize citation URLs from a source name. Models can hallucinate broken URLs or link to untrusted domains. The backend should map `evidenceId` to a verified URL or detail page, enforce a domain allowlist, and strip query parameters that could contain tokens.

If tool results are passed back to the model as plain text, maintain JSON or a consistent structured format so the model recognizes evidence IDs reliably. Store the same metadata on the backend as well; never rely on what the model repeats as the sole audit record.

## Storing audit records for later verification

Tool results in conversation history do not replace audit logs. When investigations or answer reproducibility are needed, the application should persist a structured audit event:

~~~java
public record ToolEvidenceAuditEvent(
        String requestId,
        String conversationId,
        String toolName,
        String evidenceId,
        String sourceId,
        String userId,
        String tenantId,
        Instant retrievedAt,
        Instant sourceUpdatedAt,
        String sourceVersion,
        String outcome,
        long durationMillis
) {
}
~~~

These audit fields help answer:

- Which request invoked the tool?
- Which tool executed?
- Which user and tenant triggered it?
- Which source provided the data?
- When did the application read it and when did the source update it?
- Which version or revision was used?
- Did the tool succeed, fail, or return stale data?

Do not store raw tool inputs/outputs by default. Data may contain personal information, access tokens, or sensitive content. Store reference IDs, timestamps, statuses, and hashes when reconciliation is required; enforce retention, access control, and encryption per data policy.

If stronger integrity guarantees are needed, store a hash of the canonicalized payload alongside the schema version. A hash detects payload tampering when compared against an original; it does not prove that an external source was accurate or authenticated.

## Handling missing or untrusted sources

Not every source provides timestamps or stable identifiers. Represent limitations accurately:

| Scenario | Representation | Interpretation |
|---|---|---|
| Valid `sourceUpdatedAt` present | Record source timestamp | Data age can be computed |
| Source provides no timestamp | Leave absent and `freshness=UNKNOWN` | Only application read time is known |
| Malformed source timestamp | Flag metadata error | Do not use to judge freshness |
| Future timestamp | `Freshness=UNKNOWN` and log warning | Possible clock skew or source bug |
| Source provides only version | Store `sourceVersion` | Revision can be reconciled, not time |
| Source is a cache | Record `servedAt`, `originFetchedAt`, and `cacheAge` | Distinguish cache read time from origin fetch time |
| Unauthenticated source | Do not promote as trusted evidence | Halt or mark result unverified |

Do not elevate trust merely because data includes a URL or timestamp. Sources must be authenticated via the application's connection mechanisms: TLS, service authentication, payload signatures, or allowlists depending on the system.

## Testing provenance and timestamps

Injecting `Clock` makes read-time testing independent of the wall clock. Example:

~~~java
@Test
void shouldRecordReadTimeSeparatelyFromSourceUpdateTime() {
    Instant sourceUpdatedAt =
            Instant.parse("2026-11-27T12:58:00Z");
    Instant retrievedAt =
            Instant.parse("2026-11-27T13:00:00Z");

    Clock clock = Clock.fixed(retrievedAt, ZoneOffset.UTC);

    ShippingSnapshot snapshot = new ShippingSnapshot(
            "DH-1024",
            "IN_TRANSIT",
            "Da Nang",
            sourceUpdatedAt,
            "revision-17",
            "provider-ref-1024"
    );

    OrderQueryService service = new OrderQueryService(
            (orderId, tenantId) -> snapshot,
            clock,
            () -> "ev-8f13"
    );

    OrderStatusToolResult result = service.getStatusForTenant("DH-1024", "tenant-42");

    assertThat(result.evidence().retrievedAt()).isEqualTo(retrievedAt);
    assertThat(result.evidence().sourceUpdatedAt()).isEqualTo(sourceUpdatedAt);
    assertThat(result.evidence().evidenceId()).isEqualTo("ev-8f13");
}
~~~

Tests should cover:

- Read timestamps recorded from the application-managed clock.
- Source timestamps preserved separately rather than overwritten with `retrievedAt`.
- Sources lacking timestamps yielding `freshness = UNKNOWN`.
- Future timestamps never marked `FRESH`.
- Cache hits preserving `originFetchedAt` and calculating cache age properly.
- Multiple sources keeping separate evidence IDs and timestamps.
- Backend rendering citations only when the evidence ID exists and belongs to the current request.
- No secrets or personal data leaking into evidence or audit logs.
- Stale tool results labeled or handled per freshness policy.

Beyond unit tests, write integration tests verifying that the tool result converter preserves provenance fields. When the model receives JSON strings, verify the actual string contains `evidenceId`, `retrievedAt`, and `sourceUpdatedAt` whenever those fields are present.

## Common mistakes

- **Using `retrievedAt` in place of `sourceUpdatedAt`:** just because the application read the data now does not mean the source updated it now.
- **Not recording read time:** impossible to determine when the data was fetched to evaluate freshness.
- **Using `LocalDateTime` without timezone:** timestamps can be misinterpreted across machines or systems. Store UTC `Instant`.
- **Letting the model fabricate source URLs or timestamps:** metadata ceases to be trustworthy. The application must produce and verify it.
- **Collapsing multiple sources into one `source`:** loses the link between individual facts and their respective sources. Keep an evidence list.
- **Failing to distinguish cache reads from origin fetches:** stale cached data may be presented as freshly fetched from the origin.
- **Treating timestamps as authentication proof:** timestamps are only metadata; authenticate sources and verify integrity separately.
- **Not validating evidence IDs:** the model may cite nonexistent IDs or IDs from another request. The backend must check the registry.
- **Logging full payloads to audit:** risks exposing sensitive data and increases storage liability. Store minimal metadata.
- **Using current time when the source lacks a timestamp:** fabricates freshness. Use `UNKNOWN` and state the limitation clearly.

## Pre-release checklist for tools

- [ ] Tool results include business data and separate provenance metadata.
- [ ] Source IDs and evidence IDs are generated or verified on the backend.
- [ ] `retrievedAt` is recorded by the application after reading data.
- [ ] `sourceUpdatedAt` comes strictly from the source and may be absent.
- [ ] Timestamps use UTC `Instant` and an injectable `Clock` in tests.
- [ ] Cache metadata distinguishes `servedAt`, `originFetchedAt`, and cache age.
- [ ] Multiple sources keep separate evidence entries.
- [ ] Model receives only necessary metadata and never generates citation URLs itself.
- [ ] Backend maps evidence IDs to verified sources/links.
- [ ] Audit logs contain request ID, tool, source, timestamp, and outcome.
- [ ] Unnecessary secrets or sensitive payloads are never persisted.
- [ ] Tests cover timestamps, freshness, caching, evidence mapping, and converters.

## Design takeaways

Tool results may be used by the model to draw conclusions, yet users need to know where the data came from and when it was read. Keep application-recorded `retrievedAt`, source-provided `sourceUpdatedAt`, and business timestamps like `eventOccurredAt` separate. For caches, also record the origin fetch time and cache age.

Embed provenance into tool result DTOs, mint evidence IDs on the backend, store controlled audit logs, and let the backend map evidence IDs to verified sources. When source timestamps are missing, express `UNKNOWN` instead of guessing. This makes answers verifiable while preserving the boundary between model-interpreted data and application-managed evidence.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — Tool Calling and Tool Results](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Java SE — Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html)
- [Java SE — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
