# Correlating Request Traces with LDAP Operations

In **Spring Data LDAP**, a single HTTP request can trigger multiple LDAP operations: searching for a user by `uid`, reading groups via `member`, authenticating an account, modifying attributes, or updating a DN. When an endpoint responds slowly or fails, merely knowing "LDAP failed" is not enough; operators need to answer **which request triggered which LDAP operation, how long it took, which layer failed, and which part needs optimization**.

**Distributed tracing** provides the `trace` and `span` structure to link these steps together. In the Spring ecosystem, **Micrometer Observation + Micrometer Tracing** creates spans for HTTP, records timings, and passes correlation identifiers into logs; **Spring LDAP 3.3 and later** also supports observing `DirContext` calls. When properly configured, a query from `LdapRepository` or `LdapTemplate` can appear as a child span of the active request.

This lesson focuses on how to **correlate request traces with LDAP operations**, going beyond merely enabling logging. It covers the tracing model, instrumentation configuration, Java examples, safe metadata conventions, asynchronous execution, and correlating application logs with directory server logs.

After this lesson, you will be able to:

- Distinguish `traceId`, `spanId`, parent–child spans, log correlation, and metrics.
- Enable LDAP observability via `ContextSourceObservationPostProcessor` or `ObservationContextSource` in supported Spring LDAP versions.
- Create business observations for `LdapTemplate.search(...)` calls without needlessly duplicating low-level spans.
- Design operation names, tags, and logs with **low cardinality and without exposing sensitive DNs/filters/credentials**.
- Explain the boundary: LDAP **does not natively carry W3C `traceparent`** like HTTP; server log correlation requires separate mechanisms.
- Test traces under authentication errors, timeouts, pool exhaustion, multi-step operations, and thread handoffs.

## 1. How Does a Trace Flow from HTTP to LDAP?

Suppose a client calls an endpoint to view Lan's profile:

```http
GET /api/directory/users/lan
```

The execution flow might look like:

```text
Client
  │ GET /api/directory/users/lan
  ▼
Spring MVC Controller
  │
  ▼
DirectoryService.findPerson("lan")
  │
  ├── PersonRepository.findByUid("lan")
  │      └── Spring LDAP / DirContext.search(...)
  │
  └── LdapTemplate.search(...) to check groups
         └── DirContext.search(...)
                   │
                   ▼
               LDAP server
```

In the trace viewer, the goal is to see:

```text
TraceId: aaaa1111... (hypothetical example)

http.server.requests            180 ms  [server span]
└── directory.get-user          160 ms  [business observation, optional]
    ├── spring.ldap.dir.context.operations   35 ms  [search]
    └── spring.ldap.dir.context.operations   62 ms  [search]
```

Both the diagram and timings are **hypothetical for illustration**. A trace describes one logical journey; each **span** describes a single step with its own timing and status. Spans in the same trace normally share `traceId` while having different `spanId` values. The `parentSpanId` relationship explains why an LDAP operation belongs to the incoming request.

### 1.1. Terminology to Distinguish

| Concept | Purpose | Example |
| --- | --- | --- |
| `traceId` | Links spans belonging to one execution flow | Same ID in HTTP span, business span, and LDAP span |
| `spanId` | Identifies **one step** within a trace | LDAP search span differs from controller span |
| Parent span | Indicates which span invoked the current step | LDAP search is a child of request processing |
| Span duration | Measures duration of one step | LDAP search took 35 ms |
| Span attributes/tags | Safely describes operation type, outcome, endpoint | `ldap.operation=search` |
| Span error/event | Records exceptions or events for investigation | Communication error during search |
| MDC/log correlation | Attaches `traceId`/`spanId` to log lines | Find logs belonging to a corresponding request |
| Metric | Tracks trends and percentiles across many requests | p95 LDAP search duration |

**A trace is not an audit log**: traces may be sampled and are not guaranteed to retain every write/delete event; auditing requires an independent event stream with appropriate tamper-resistance and dedicated retention policies.

### 1.2. Why Timestamped Logs Alone Are Still Hard to Investigate

Standalone log lines:

```text
10:01:00 Search started
10:01:00 Search completed
10:01:00 HTTP request failed
```

do not tell you which request they belong to when hundreds of requests run concurrently. With correlation:

```text
traceId=8a7... spanId=1b2... event=http_request_started route=/api/directory/users/{uid}
traceId=8a7... spanId=2c3... event=ldap_search_completed operation=search durationMs=35
traceId=8a7... spanId=1b2... event=http_request_completed status=200
```

`route` should be a **path template** rather than containing the real `uid`. `traceId` helps retrieve logs and spans, but it is **not proof of user identity** and does not replace access control over logs.

## 2. Instrumentation Structure in Spring Data LDAP

An application may use repositories or `LdapTemplate`:

```text
HTTP server observation
        │
        ▼
DirectoryService (optional business observation)
        │
        ▼
PersonRepository / LdapTemplate
        │
        ▼
ContextSource
        │
        ▼
DirContext.search / getAttributes / modifyAttributes ...
        │
        ▼
LDAP server
```

**Micrometer Observation** records the lifecycle of a step: start, scope open, stop, and error. When the application configures a **Micrometer Tracing bridge** and exporter, eligible observations are exported as spans. Both pieces are required: an `ObservationRegistry` and handlers/tracers so observations become traces viewable in Zipkin, Jaeger, or a compatible OTLP backend.

Starting with **Spring LDAP 3.3+**, the library supports observing operations at the `DirContext` layer via `ObservationContextSource`. This is the key mechanism: instead of injecting tracing into every repository method, the application can **wrap the context source itself** used by repositories and templates.

### 2.1. Does Spring LDAP Automatically Create All Spans?

**Do not assume yes by default.** Having Spring Data LDAP and Micrometer on the classpath does not prove the `ContextSource` bean is wrapped with instrumentation.

Specifically verify:

1. Whether your Spring LDAP version includes `ObservationContextSource`/`ContextSourceObservationPostProcessor` (**3.3+**).
2. Whether the project has enabled Spring Boot Actuator/Tracing and has an `ObservationRegistry`/tracing handler/exporter.
3. Whether the `ContextSource` actually used by `LdapTemplate` and repositories is properly wrapped.
4. Whether requests are being sampled and the exporter is delivering data to the backend.
5. Whether any LDAP operations run outside a request or on another thread without a parent span.

Even when tracing is enabled, **the LDAP server does not automatically receive trace context from the client**. These LDAP spans primarily measure **client-side operations**.

## 3. Configuring Spring LDAP Observation with Spring Boot

### 3.1. Shortest Approach: BeanPostProcessor

Official Spring LDAP documentation guides registering `ContextSourceObservationPostProcessor`. On supported Spring LDAP versions:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.ContextSourceObservationPostProcessor;

@Configuration(proxyBeanMethods = false)
public class LdapObservationConfiguration {

    @Bean
    static ContextSourceObservationPostProcessor
    ldapContextSourceObservationPostProcessor(
            ObjectProvider<ObservationRegistry> registries) {
        return new ContextSourceObservationPostProcessor(registries);
    }
}
```

**Why is the bean method `static`?** That is how Spring LDAP documentation demonstrates registering a `BeanPostProcessor` early in the bean initialization lifecycle. When Spring Boot provides `LdapContextSource`, the processor can wrap it in `ObservationContextSource` so `DirContext` calls emit observations.

Intended effect:

```text
Spring Boot creates LdapContextSource
            │
            ▼
ContextSourceObservationPostProcessor
            │ wraps
            ▼
ObservationContextSource
            │ provides observed DirContext
            ▼
LdapTemplate / Spring Data LDAP Repository
```

**Verify the actual wiring**, not just the presence of a bean in the context. If the application has multiple `ContextSource` beans, connection pools, transaction proxies, or custom initialization, confirm which bean each `LdapTemplate` actually uses and ensure **observation is not wrapped twice**.

### 3.2. With a Manually Built ContextSource

When the application does not use Boot auto-configuration or configures multiple LDAP sources manually, you can directly wrap a `BaseLdapPathContextSource`:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.core.support.ObservationContextSource;

@Configuration
public class CustomLdapConfiguration {

    @Bean
    public ContextSource contextSource(
            ObservationRegistry registry,
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) throws Exception {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase("dc=example,dc=org");
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.afterPropertiesSet();

        // Choose manual wrapping ONLY if you are not using the post-processor above.
        return new ObservationContextSource(source, registry);
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

The `app.ldap.*` properties are only **illustrative application names**, not built-in Spring Boot keys. Configure valid TLS-encrypted connections and never hardcode passwords. When wrapping a context source manually, account for the lifecycle of the `LdapContextSource` you construct—for example, calling `afterPropertiesSet()` to apply configured values.

**Pick only one wiring strategy** along the same call path: post-processor **or** manual wrapper, unless deliberately designed together. If both wrap the same context, the system can emit duplicate spans and skew metrics.

### 3.3. Combining with a Connection Pool

Spring LDAP can use `PooledContextSource` to reuse `DirContext` instances. When deploying both pooling and observability, know the exact **wrapper ordering**:

```text
Application
  └── LdapTemplate
      └── ObservationContextSource
          └── PooledContextSource
              └── LdapContextSource
                  └── LDAP server
```

Alternatively, your library/bean factory may assemble another order. What matters is verifying that **all intended LDAP calls pass through the observation wrapper**, not just context borrowing. A slow pool borrow and a slow server query have different causes; `DirContext` observations primarily measure LDAP operations on the context and **do not necessarily capture full pool wait or connect/bind time**. Monitor the pool separately.

## 4. Spans and Tags Provided by Spring LDAP

Per Spring LDAP observability documentation, the observation is named:

```text
spring.ldap.dir.context.operations
```

with an illustrative contextual name `perform operation`. Example metadata from the library includes:

| Field | Example | Meaning |
| --- | --- | --- |
| `operation` | `get.attributes` | Type of call on `DirContext` |
| `base` | `dc=example,dc=org` | Base DN configured for the directory |
| `urls` | `[ldaps://directory.example.org:636]` | Configured LDAP endpoints |
| `name` | `uid=lan,ou=people` | Entry name in the operation, potentially sensitive |
| `attribute.ids` | Attribute list if present | Attributes requested/accessed |

Actual fields depend on **library version and operation type**; Spring LDAP documentation classifies some fields as **low-cardinality** (e.g., operation/base/urls) and others as **high-cardinality** (e.g., entry name). **Do not copy default telemetry configurations straight into production without reviewing data leakage.**

For example, `name=uid=lan,ou=people` contains a user identifier; `base` or `urls` may reveal organizational/infrastructure structure. Large numbers of distinct values also increase monitoring storage size and cost.

### 4.1. If Low-Level Spans Already Exist, Do We Need Service-Level Spans?

You can add a **business observation** when you need to see that a logical operation like "find profile" spans two or three LDAP operations:

```text
HTTP GET /api/directory/users/{uid}
└── directory.get-person
    ├── spring.ldap.dir.context.operations  (search user)
    └── spring.ldap.dir.context.operations  (search group)
```

A business observation shows the **total logical processing time**, while Spring LDAP's observation measures **each individual LDAP operation**. If you only need latency of individual LDAP commands, avoid creating a service span with a redundant name/purpose that clutters dashboards.

## 5. Creating Business Observations with Micrometer

Example of a service querying by `uid`, assuming `ObservationRegistry` is already configured by Spring Boot with tracing handlers:

```java
import java.util.List;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryProfileService {
    private final LdapTemplate ldapTemplate;
    private final ObservationRegistry observationRegistry;

    public DirectoryProfileService(
            LdapTemplate ldapTemplate,
            ObservationRegistry observationRegistry) {
        this.ldapTemplate = ldapTemplate;
        this.observationRegistry = observationRegistry;
    }

    public List<String> findNamesByUid(String uid) {
        Observation observation = Observation
                .createNotStarted("directory.get-person", observationRegistry)
                .contextualName("lookup directory person")
                .lowCardinalityKeyValue("directory.operation", "find-person")
                .lowCardinalityKeyValue("directory.branch", "people");

        return observation.observe(() -> {
            LdapQuery query = LdapQueryBuilder.query()
                    .base("ou=people")
                    .attributes("cn")
                    .where("objectClass").is("inetOrgPerson")
                    .and("uid").is(uid);

            return ldapTemplate.search(query,
                    (AttributesMapper<String>) attrs ->
                            (String) attrs.get("cn").get());
        });
    }
}
```

**What this example demonstrates:**

- `Observation.createNotStarted(...)` creates a dedicated observation for the business operation.
- `.observe(() -> ...)` opens the scope, executes the lambda, and records errors/closes the scope/stops the observation per Micrometer's lifecycle.
- On a request thread with an **active HTTP observation**, the business observation sits beneath the HTTP span; if `ContextSource` is wrapped by `ObservationContextSource`, `DirContext` calls can become child spans of the business observation.
- `directory.operation=find-person` and `directory.branch=people` are tags **with finite value sets**. Never pass the request's `uid` into a low-cardinality tag.
- `LdapQueryBuilder` escapes the `uid` value used in the equality filter, reducing the risk of LDAP filter injection.

This assumes `ContextSource` has base `dc=example,dc=org`, so `.base("ou=people")` is a relative branch. The snippet illustrates tracing and omits full handling for hidden/missing `cn` attributes; in production code, handle `null` checks and business error logic.

**Do not wrap `ldapTemplate.search` itself in another observation** when Spring LDAP already creates spans for `DirContext.search`, unless you intentionally need an independent metric layer. Use two observation levels only when they carry distinct business meaning.

## 6. Linking Logs with `traceId` and `spanId`

When Spring Boot configures **Micrometer Tracing**, tracing contexts can populate `traceId`/`spanId` in the logging system's **Mapped Diagnostic Context (MDC)**. Spring Boot configures correlation IDs so HTTP request logs and logs emitted by LDAP service code can be searched by the same trace ID.

Example **business-level** logging without personal data:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

private static final Logger log =
        LoggerFactory.getLogger(DirectoryProfileService.class);

// Called inside the Observation scope:
log.info("directory_lookup_completed operation=find-person branch=people count={}",
        people.size());
```

When MDC is configured and a current context exists, the logger can output a line like:

```text
[traceId=aaa... spanId=bbb...] INFO directory_lookup_completed
    operation=find-person branch=people count=1
```

**Never dump `uid`, user DNs, full LDAP filters, passwords, sensitive group memberships, or LDAP responses into logs** just for quick debugging. Many logging systems have long retention and broad team access; enforce data classification, retention limits, masking, and access controls.

### 6.1. Why Do Logs Lose `traceId`?

MDC is typically bound to the **current thread** or framework context-propagation mechanism. When execution moves to `@Async`, custom executors, thread pools, schedulers, or Reactor, the parent span may not propagate to the new thread unless **context propagation** is enabled/configured.

```text
HTTP Thread:     trace=A, span=HTTP
    │ submit task
    ▼
Worker Thread:   (lost context)
    └── ldap search => starts trace B or an unparented span
```

To preserve the same trace:

- Use executors or task decorators **instrumented** by the framework to propagate context.
- For custom asynchronous code, use **Micrometer Context Propagation** and explicit scope management.
- For Reactor, verify context propagation and how observations are wired into the reactive chain; do not assume `ThreadLocal` follows every scheduler.
- Test actual `traceId` values across HTTP spans, service spans, and LDAP spans; do not check only controller logs.

Never copy MDC via a globally shared map or leave `ThreadLocal` values lingering after a request completes: wrong scoping can cause two users' logs to share the same trace identifier.

## 7. What Trace Actually Reaches the LDAP Server?

HTTP uses headers such as `traceparent` in W3C Trace Context to propagate trace relationships between services. **The LDAP protocol per RFC 4511 has no standard equivalent to the HTTP `traceparent` header automatically injected by Micrometer into every search/bind/modify.**

Therefore, distinguish clearly:

```text
HTTP client  --traceparent-->  Spring application
                                  │
                                  ├─ HTTP + service + LDAP CLIENT spans
                                  │  in the same application trace
                                  │
                                  └─ LDAP request (RFC 4511)
                                          │
                                          ▼
                                     LDAP server
                              (does not receive traceId by default)
```

**Spring LDAP observability is primarily client-side.** An LDAP server may write its own access logs containing connection ID, message ID, operation, outcome, duration, and client address depending on the product/configuration. Do not expect to open LDAP server logs and see the HTTP request's `traceId` out of the box.

### 7.1. Correlating Client Traces with Server Access Logs

When investigating difficult bugs, correlate using:

| Application-Side Data | LDAP Server-Side Data | Reliability / Limitation |
| --- | --- | --- |
| Timestamp of LDAP span | Timestamp of LDAP operation in access log | Requires clock sync; many operations may overlap |
| Context endpoint/port address | Socket/connection receiving the request | Pooling may reuse one connection across many requests |
| Operation type `search`/`modify` | Operation type and result code | Requires knowing backend log format |
| Processing duration | Server execution time | Client duration also includes network, pool, scheduling |
| Appropriately **protected** DN or search base | Base DN/filter in server log if policy allows | Data may be sensitive; do not export indiscriminately |
| Request/trace ID in app logs | Absent by default | Only directly linked with explicit custom integration |

An LDAP server may log **connection ID + message ID**. Those two values help correlate operations **inside the server**, but they are **not** `traceId`. If the client can safely log matching connection/message identity and the provider supports it, correlation improves; the standard `LdapTemplate` API does not guarantee exposing the message ID of every LDAP request.

### 7.2. Do Not Use LDAP Filters as a `traceId` Carrier

Never inject a dummy condition like `(traceId=...)` into an LDAP filter or embed a trace ID into a DN to "propagate trace": doing so **alters query semantics**, can return wrong results, and creates data-leak risks. If a server supports a proprietary extension or control for correlation IDs, that is a **vendor-specific feature** that must be documented and tested independently, not a default Spring Data LDAP capability.

## 8. Choosing Safe Metadata with Controlled Cardinality

A tag used to slice metrics/traces should have a small set of possible values. Plan explicitly:

| Information | Put in Low-Cardinality Tag? | Example / Recommendation |
| --- | --- | --- |
| Operation type | **Yes** | `search`, `lookup`, `add`, `modify`, `delete`, `rename` |
| Business branch type | **Yes if finite** | `people`, `groups`, `services` |
| Outcome group | **Yes if coarse-grained** | `success`, `timeout`, `auth-error`, `other-error` |
| Logical LDAP server name | Yes if allowlisted | `directory-primary`, `directory-secondary` |
| Full entry DN | **No** | May contain names/emails and has huge cardinality |
| `uid`, `mail`, principal | **No** | User identifying data |
| Password / bind credential | **Strictly no** | Secret |
| Raw LDAP filter | **No** | Contains input, may hold PII; high cardinality |
| Group member list | **No** | May reveal authorization data |
| `traceId` | Do not put in **metric tags** | Already in trace context; unique per request |

**Micrometer distinguishes low-cardinality and high-cardinality key-values.** High-cardinality keys can be used on traces, yet **that does not mean PII can be stored freely**; establish clear policies on privacy, retention, access, and redaction before recording. For entry names and filters, the safest option in many environments is **not collecting them**.

### 8.1. Log a Filter Descriptor Instead of the Raw Filter

Instead of:

```text
ldap.filter=(&(objectClass=inetOrgPerson)(uid=lan@example.org))
```

use:

```text
ldap.operation=search
ldap.query.kind=person-by-uid
ldap.scope=subtree
ldap.branch=people
```

These tags describe intent and structure, letting you analyze p95/p99 by query kind without recording input values. If you need to distinguish errors where `uid` does not exist, use a generic business outcome category rather than logging the specific ID.

## 9. Distinguishing LDAP Timeouts, Network Errors, Permission Errors, and Pool Exhaustion

An HTTP endpoint can be slow for very different reasons:

```text
HTTP request 500 ms
├── Wait to acquire context from pool 250 ms
├── Connect/bind or TLS 60 ms
├── Client-side LDAP search 160 ms
└── Mapping + business logic 30 ms
```

These are **hypothetical illustrative numbers**, not a breakdown automatically collected by Spring LDAP. A service-method observation measures total duration; a `DirContext` observation measures LDAP method durations, but **does not necessarily include pool wait time**. To get the full picture, add metrics/tracing at the pool and connection layers.

| Symptom | What to Check | What Not to Infer |
| --- | --- | --- |
| Slow HTTP, short LDAP span | Pool wait, mapping, downstream HTTP, thread scheduling | "The LDAP server is definitely slow" |
| Slow LDAP span | Filter, indexes, search base/scope, network/read timeout, high server load | "Adding a pool will fix everything" |
| Missing LDAP span | Missing instrumentation, unsampled, lost async context, code path didn't call LDAP | "The application doesn't use LDAP" |
| `CommunicationException` | Network, TLS, server closed connection, read timeout | "Wrong password" |
| Auth/bind failure | Credentials, account status, ACL/policy | "Server crashed" |
| Context borrow timeout | Pool exhausted, leaked/unreturned contexts, high concurrency | "Search lacks an index" |
| `NameNotFoundException` | Missing DN/search base/entry or hidden by access policy | "Tracing infrastructure broke" |

**Record errors by layer:** track operation status, exception type, and a finite error-code group; do not log full stack traces with sensitive payloads by default. If stack traces must be stored for diagnostics, apply appropriate scrubbing and access controls.

## 10. Tracing Multiple LDAP Operations in One Request

A single use case can involve several steps:

```text
GET /api/directory/profiles/{uid}
  1. Search uid → locate user DN
  2. Lookup DN → read profile attributes
  3. Search groupOfNames → check membership
  4. Assemble DTO → JSON response
```

In the trace:

- Each intended `DirContext` call gets its own span when instrumentation is enabled.
- A service-level business observation covers the **entire workflow** if you want to separate business logic duration from client/server LDAP time.
- If step 3 fails, the HTTP response might still return partial success depending on product policy, so **span error and business outcome are not automatically identical**.
- Use stable span names; never embed per-request `uid` or DN in span names.

### 10.1. Write Operations Modifying LDAP

`Add`, `Modify`, `Delete`, and `Modify DN` operations can each produce spans, yet **tracing does not make them transactional**. If a service runs:

```text
Add user → Modify group member → Rename user
```

and the last step fails, the earlier two steps may already be committed. Traces help show ordering and cause; recovery must rely on **actual directory state**, not solely on seeing a failed span.

When `LdapRepository.save(...)` delegates to `LdapTemplate`/ODM, still verify the actual underlying operation. In particular, updating an entity with a changed DN can behave differently from an explicit Modify DN. Do not name a span `rename` simply because Java code updated a field without knowing which LDAP operation executed.

## 11. Sampling and Log Correlation Impact

**Sampling** keeps only a fraction of traces to control data volume. At 10% sampling, most requests will **not have full traces in the backend**, even while the application continues running normally. In test environments, you can temporarily raise the rate to 100% to verify instrumentation:

```yaml
# Sample Spring Boot config for testing; do not leave at 100% by default in production.
management:
  tracing:
    sampling:
      probability: 1.0
```

After testing, choose a rate based on traffic, cost, sensitivity, and observability goals. On high-throughput applications, overly high sampling can spike CPU, bandwidth, and backend storage.

### 11.1. Version and Exporter Notes

- With compatible Spring Boot/Micrometer versions, tracing integration can use **OpenTelemetry/OTLP** or **Brave/Zipkin**; dependencies and exporter properties depend on the **running Spring Boot version**.
- Do not assume a dependency or property from newer docs works verbatim across all Boot 3.x/4.x releases; check dependency management and version-specific docs.
- Having an `ObservationRegistry` without a tracing handler or exporter means observations may feed metrics while **not appearing in the tracing backend**.
- In some test setups, tracing exporters are not enabled automatically; register a test handler or proper tracing configuration to assert spans.
- When a trace does not appear, first check sampling, exporter, collector, and telemetry backend permissions/connectivity before concluding LDAP instrumentation is broken.

## 12. End-to-End Testing Workflow

Set up a test directory with synthetic data:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=mai
└── ou=groups
    └── cn=backend
```

**Step 1 — Enable HTTP tracing.** Send `GET /api/directory/users/lan` and verify the HTTP span appears in the backend.

**Step 2 — Enable Spring LDAP observability.** Register `ContextSourceObservationPostProcessor` or the manual wrapper. Ensure `LdapTemplate` and repositories use that `ContextSource`, then resend the request.

**Step 3 — Verify parent–child relationships.** Within the same trace, verify LDAP spans appear under the HTTP span or business observation with the expected operations. Compare `traceId` in logs and the trace backend; `spanId` values for each step should differ.

**Step 4 — Inspect tags.** Verify no raw DNs/user principals/filters/passwords appear in application-added tags. For default tags emitted by Spring LDAP, verify whether sensitive fields need adjustment or suppression per organizational policy.

**Step 5 — Simulate errors.** In the test directory, trigger missing DN, denied read access, and temporarily unresponsive server cases. Verify span error status, categorized exception info, and matching log correlation; ensure no secrets are printed.

**Step 6 — Check pooling.** Send concurrent requests and check `active/idle/waiters` on the Spring LDAP pool if used. Confirm that when pool wait rises, LDAP operation duration does not necessarily rise proportionally.

**Step 7 — Test async execution.** Run a directory call on an executor with context propagation and then on an uninstrumented executor; compare `traceId` and parent–child links.

**Step 8 — Check sampling.** Temporarily use 100% sampling to verify, then lower to operational levels and verify the system does not assume every request has a trace.

**Step 9 — Correlate with server.** With appropriate access to LDAP server logs, compare timestamps, operations, and connection IDs if available; **do not expect the server to see `traceId`** unless custom integration was built.

**Step 10 — Verify correctness.** Tracing must not alter search results, DNs, `objectClass`, filters, or ACLs. Test both repository and `LdapTemplate` operations, including connection pools, TLS, and error paths.

## 13. Common Observability Pitfalls

| Symptom | Likely Cause | Next Action |
| --- | --- | --- |
| HTTP span exists, LDAP span missing | `ContextSource` not wrapped, older framework version, sampling, or exporter | Check versions, bean wiring, tracing handler, backend |
| LDAP span appears in a separate trace | Context lost across thread handoff or improper scope handling | Enable context propagation, inspect active observation |
| Duplicate LDAP spans with identical op/duration | Same context wrapped twice or manual duplicate span created | Pick one wrapping mechanism, clarify business span hierarchy |
| Metrics appear without traces | Registry has metrics handler but lacks tracing bridge/exporter | Configure Micrometer Tracing and exporter |
| Traces missing for some requests | Sampling enabled or collector dropping spans | Check sampling rate and telemetry pipeline |
| LDAP server logs lack `traceId` | LDAP does not natively carry `traceparent` over RFC 4511 | Correlate via timestamps/connection ID; do not assume propagation |
| Traces contain emails or full DNs | Tags/logs record identifying data; default instrumentation has high-cardinality keys | Audit instrumentation, disable/redact disallowed fields |
| High HTTP p95 yet small LDAP spans | Pool wait, bind, uninstrumented network, or Java processing | Add pool/connection and service-level metrics |
| Logs inside `@Async` lack `traceId` | MDC/context not propagated | Instrument executor or use Context Propagation |
| Service throws exception while LDAP span succeeded | Failure occurred **after** the LDAP call, e.g., mapping/validation | Separate LDAP span and business span, inspect sanitized stack trace |
| Cannot search traces by `uid` | Policy excludes `uid` from traces for PII/cardinality | Search by approved correlation/request ID, time window, and operation |

## 14. Practice Questions

**Question 1.** An endpoint produces an HTTP span but no LDAP span despite calling `LdapTemplate.search`. What do you check first?

*Suggested answer:* Spring LDAP version, whether `ContextSource` is wrapped with `ObservationContextSource`, `ObservationRegistry`/tracing handler/exporter setup, sampling, and whether context was lost across async boundaries.

**Question 2.** How do `traceId` and `spanId` differ when one request triggers two LDAP operations?

*Suggested answer:* All spans in the same trace share `traceId`; each span (HTTP, business, each LDAP operation) has its own `spanId` and parent–child relationships.

**Question 3.** Should you add `uid=lan` via `lowCardinalityKeyValue("uid", uid)` to make dashboard filtering easier?

*Suggested answer:* No. `uid` has high cardinality and is identifying data. Use operation type, business branch, and a properly governed correlation ID instead.

**Question 4.** Does a 400 ms HTTP span with a 30 ms LDAP span prove the LDAP server only spent 30 ms?

*Suggested answer:* Not entirely. The LDAP span typically reflects client-side duration of one operation; server time is one component. Total HTTP time also includes pool wait, mapping, network, or other operations.

**Question 5.** Why don't LDAP server logs show the HTTP request's `traceparent`?

*Suggested answer:* LDAP RFC 4511 has no mechanism that automatically carries W3C HTTP trace headers. Spring LDAP instrumentation measures on the client side; server logs must be correlated separately or via vendor-specific extensions.

**Question 6.** A service adds a user, modifies a group, and renames the user, then fails on the final step. Does tracing roll back the first two steps?

*Suggested answer:* No. Tracing is an observability tool; independent LDAP operations are not automatically wrapped in a distributed transaction.

**Question 7.** Why must tracing tests cover both `LdapRepository` and `LdapTemplate` paths?

*Suggested answer:* Both may point to different `ContextSource` beans depending on configuration. Desired LDAP spans appear only when the actual call path passes through the observed wrapper.

## 15. Takeaways

- **Traces** link spans via `traceId`; `spanId` identifies each individual step. Log correlation depends on proper context propagation across layers and threads.
- **Spring LDAP 3.3+** provides `ObservationContextSource`/`ContextSourceObservationPostProcessor` to instrument `DirContext` operations; verify bean wiring, tracing bridge, sampling, and exporter.
- Business observations should cover **logical use cases**, whereas LDAP observations measure **each actual operation**. Avoid redundant instrumentation.
- **Never arbitrarily put DNs, UIDs, raw filters, passwords, or sensitive group data into metric tags/logs/traces.** Prefer finite-cardinality operation and branch metadata.
- Client-side LDAP traces **do not mean** the LDAP server automatically receives `traceparent`; server log correlation requires directory-side data and tooling.
- Complete observability combines **traces + logs + metrics** across HTTP, services, LDAP contexts, and connection pools, backed by tests for errors, async propagation, and sampling.

**Official References:**

- [Spring LDAP — Observability Support](https://docs.spring.io/spring-ldap/reference/observability.html): `ContextSourceObservationPostProcessor`, `ObservationContextSource`, `spring.ldap.dir.context.operations` observation.
- [Spring LDAP API — ObservationContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/ObservationContextSource.html).
- [Spring LDAP API — ContextSourceObservationPostProcessor](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/ContextSourceObservationPostProcessor.html).
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, log correlation, sampling, exporters, and custom observations.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): scopes, `ObservationRegistry`, low-/high-cardinality key-values.
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/).
- [OpenTelemetry — Context and Tracing](https://opentelemetry.io/docs/concepts/signals/traces/): trace/span/parent relationships.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations, no HTTP trace headers.
