# Tracing Requests Across Services and LDAP Operations in Spring LDAP

## 1. Goal: Seeing a Request's Full Path

In an application using **Spring LDAP**, a seemingly simple REST call like "view user profile" may pass through a controller, service, `ContextSource`, `LdapTemplate.search(...)`, entry-to-DTO mapping, and finally an HTTP response. A login request may further include DN lookup, binding with user credentials, reading attributes, and checking groups. When an API is slow or failing, scattered logs make it hard to tell where time is spent and which operation actually failed.

**Distributed tracing** connects processing steps under a shared **trace ID** and represents them as **spans** with start times, end times, status, and attributes. This lesson belongs to the **Operations** chapter of the **SPRING_LDAP** module, targeting learners who deploy and test Spring LDAP from DNs, filters, and authentication through TLS, pooling, and safe error handling.

After this lesson, learners will be able to:

1. Distinguish traces, spans, trace context, log correlation, and metrics.
2. Design a meaningful span tree for `HTTP → service → LDAP operation`.
3. Use Micrometer Observation with Spring Boot to create manual spans around `LdapTemplate`, `LdapClient`, or ODM.
4. Preserve parent–child relationships across retries, thread pools, and asynchronous tasks.
5. Attach useful metadata without leaking identities, passwords, DNs, filters, or sensitive attributes.
6. Analyze latency, network errors, failed binds, and cases where a modify was sent but the response was lost.

Examples use **Spring Boot 3.x, Spring Framework 6.x, Java 17+**, Micrometer Observation, and a trace backend via OpenTelemetry/OTLP. APIs and configuration properties can vary across versions; verify dependencies and configuration in your actual project before deploying.

## 2. How Do Traces Differ from Metrics and Logs?

| Mechanism | Question It Answers Best | Example |
| --- | --- | --- |
| **Metric** | "How many, how fast or slow, and what is the error rate?" | p95 search latency 380 ms over 5 minutes |
| **Log** | "Which specific event happened, and what cause was recorded?" | LDAP read timeout with error category and timestamp |
| **Trace** | "Which steps did one specific request take, and which step took the time?" | HTTP 700 ms → service 650 ms → search attempt 530 ms |

These three signals complement one another. A sampled trace only represents a subset of requests; therefore, **never compute system-wide availability or error rates solely from stored traces**. Metrics must cover all traffic, and logs require proper access controls.

### 2.1. Core Concepts

- **Trace ID:** identifier linking all spans belonging to the same request or workflow.
- **Span ID:** identifier for a single processing segment, such as `directory.user.lookup` or `directory.ldap.search`.
- **Parent span:** the enclosing or calling span of a child span. Parent–child links build the trace tree.
- **Span attributes/tags:** metadata such as `ldap.operation=search`, `ldap.query_kind=find_user_by_uid`, and `outcome=success`.
- **Trace context:** the active trace/span metadata enabling a lower-level call to attach the proper child span.
- **Sampling:** decides which traces are retained or exported. Sampling does not prevent requests from running; it only governs how much trace data is observed.
- **Baggage:** metadata that can propagate across services; use only for tightly controlled data. Never put user identities, passwords, or sensitive DNs into baggage.

Over HTTP, trace context is typically propagated using standard **W3C Trace Context** headers such as `traceparent` and `tracestate`. **The LDAP protocol itself does not guarantee propagating W3C trace context to an LDAP server.** Thus the application can emit client spans around LDAP calls, but will not automatically receive an LDAP server span joined to the same trace unless the directory server has matching additional observability support.

## 3. Defining Proper Span Boundaries with Spring LDAP

For an API looking up a user's display name, a sound span tree looks like:

~~~mermaid
flowchart TD
    A["HTTP GET /api/users/{id} (SERVER span)"] --> B["directory.user.lookup (service span)"]
    B --> C["directory.ldap.operation / search (logical CLIENT span)"]
    C --> D["LdapTemplate: context, bind if needed, search, mapping"]
    B --> E["DTO mapping or business validation"]
    A --> F["Serialize and send HTTP response"]
~~~

Blocks D and E in the diagram represent **processing phases**, not automatically generated framework spans for each sub-step. A span you create around `LdapTemplate.search(...)` may encompass:

- Waiting to borrow an LDAP context from a connection pool;
- Establishing TCP, TLS, and a service bind if no context existed;
- Sending the LDAP search request, waiting for responses, and mapping results;
- Closing or returning the context to the pool.

Consequently, an application-side "LDAP operation" span reflects **client-observed duration**, not internal CPU or processing time on the directory server.

### 3.1. Span Boundaries by Business Purpose

| Proposed Span | Work Measured | What Not to Infer |
| --- | --- | --- |
| `HTTP SERVER` (framework-created) | Request receipt through HTTP completion per framework instrumentation | Not solely LDAP latency |
| `directory.user.lookup` | User lookup business logic | Not solely LDAP server search execution |
| `directory.ldap.operation` with `operation=search` | One **attempt** calling `LdapTemplate.search` | Not guaranteed to separate bind/TLS/pool spans |
| `directory.ldap.operation` with `operation=bind` | One explicit bind executed by the application | Does not automatically count implicit pool service binds |
| `directory.ldap.operation` with `operation=modify` | One entry modification call from the client perspective | Client timeout does not prove the write failed to commit |
| `directory.pool.borrow` (if instrumentable) | Time to borrow a connection from the real pool | Not TCP connect time |
| `directory.search.logical` (optional) | Full lookup including retries/backoff | Cannot add child spans as disjoint intervals |

**Avoid duplicate spans:** if you use a Java agent / OpenTelemetry auto-instrumentation or a library that creates LDAP spans automatically, inspect real traces before adding wrappers. Instrumenting the same attempt at two layers can emit overlapping spans, misleading viewers into thinking two LDAP requests were sent.

### 3.2. Example with Two Retries

A request might produce spans like this:

~~~text
trace_id = 4bc... (illustrative; truncated)
└─ HTTP GET /api/directory/users/{id} [680 ms]
   └─ directory.user.lookup [620 ms]
      ├─ directory.ldap.operation: search, attempt=1 [180 ms, network error]
      ├─ backoff [140 ms] (may not create a separate span)
      └─ directory.ldap.operation: search, attempt=2 [230 ms, success]
~~~

**Total latency does not equal an arbitrary sum of span durations**: parents enclose children, spans can run concurrently, and the remainder belongs to mapping, queuing, backoff, or uninstrumented work. `attempt` can serve as a small-range span attribute in traces, though it normally does not belong as a high-cardinality metric tag.

## 4. Configuring Spring Boot, Micrometer Tracing, and OTLP

Spring Boot 3.x normally auto-instruments HTTP server/client boundaries when the appropriate tracing dependencies and configuration are present. For manual `Observation` instances to become exported traces/spans, a tracing bridge and exporter—or a compatible tracing backend—must be configured. `ObservationRegistry` **alone does not guarantee data export** without registered handlers and a tracing pipeline.

Example Maven dependencies in a version-managed Spring Boot project:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ldap</groupId>
        <artifactId>spring-ldap-core</artifactId>
    </dependency>
</dependencies>
~~~

Example configuration for **Spring Boot 3.x using the corresponding OTLP configuration path**:

~~~yaml
spring:
  application:
    name: directory-api

management:
  tracing:
    sampling:
      probability: 0.10  # example: export roughly 10% of traces per sampling policy
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces

# TLS from application to collector, endpoint authentication, resource attributes,
# batch/queue limits, and retention must be implemented per environment.
~~~

Here `otel-collector` is an **illustrative trace collector service**, not an LDAP server. When configuring a collector in real environments, use properly secured transport, authentication, and retention policies. Never expose login credentials or user data through a trace exporter.

Instrumentation behavior, property names, and sampling differ across Spring Boot 3.x minor versions or custom OpenTelemetry SDK setups. If the project already uses the OpenTelemetry Java agent, clarify which component owns HTTP spans, LDAP spans, and exporting so you do not create two pipelines or export duplicate traces.

### 4.1. Starting from an Existing HTTP Trace

Before adding LDAP spans, verify:

1. Call a test HTTP endpoint and inspect the trace in the backend.
2. Confirm an HTTP server span and sensible service name appear.
3. Verify the trace ID appears in log correlation when logging is configured appropriately.
4. Confirm sampling actually allows the test trace to show up; lab environments can set 100% sampling, while production must weigh cost.
5. Add child spans only once the trace ingestion pipeline is proven working.

A missing trace does not prove the request did not run: the trace may have been dropped by the sampler, the exporter may have lost connectivity, queues may be full, the collector may have rejected it, or the backend may not have indexed it yet.

## 5. Java Code: Creating a Span Around an LDAP Attempt

To avoid relying on automatic AOP aspects, use the **Micrometer Observation API** directly. When an `Observation` is started inside a parent observation's scope, the tracing handler links the new span as a child.

### 5.1. Reusable LDAP Instrumentation Class

~~~java
import java.util.Set;
import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class ObservedLdapOperations {

    private static final Set<String> OPERATIONS =
            Set.of("search", "lookup", "bind", "modify");

    private static final Set<String> QUERY_KINDS =
            Set.of("find_user_by_uid", "find_groups_by_member",
                   "user_bind", "replace_description");

    private final ObservationRegistry registry;

    public ObservedLdapOperations(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T execute(
            String operation, String queryKind, Supplier<T> action) {

        // Accept only bounded labels pre-defined in code.
        if (!OPERATIONS.contains(operation)
                || !QUERY_KINDS.contains(queryKind)) {
            throw new IllegalArgumentException(
                    "Unexpected LDAP span classification");
        }

        Observation observation = Observation
                .createNotStarted("directory.ldap.operation", registry)
                .lowCardinalityKeyValue("ldap.operation", operation)
                .lowCardinalityKeyValue("ldap.query_kind", queryKind)
                .lowCardinalityKeyValue("ldap.backend", "primary")
                .start();

        try (Observation.Scope scope = observation.openScope()) {
            T result = action.get();
            observation.lowCardinalityKeyValue("outcome", "success");
            return result;
        } catch (RuntimeException | Error failure) {
            observation.lowCardinalityKeyValue("outcome", "error");
            observation.error(failure);
            throw failure;
        } finally {
            observation.stop();
        }
    }
}
~~~

In this example:

- `directory.ldap.operation` is a stable observation name usable by both metric and trace handlers.
- `ldap.operation`, `ldap.query_kind`, and `ldap.backend` are a **fixed label set**, enabling trace filtering without exposing DNs, `uid`s, or filters.
- `openScope()` activates the current observation on the thread so nested operations attach as children.
- `observation.error(failure)` records the exception for caller analysis; do not turn credential failures into "LDAP infrastructure unavailable."
- The scope is closed and the observation stopped even when the operation throws. The caller still receives the original exception.
- Do not build a custom `ThreadLocal` to hold trace IDs. Observation/tracing libraries already manage context properly.

The `execute` method name is illustrative; in production code, represent operation kinds via enums/constants so HTTP request strings never enter labels. Before recording exception classes/details in traces, check security policy: exception messages can accidentally contain DNs/filters or sensitive data.

**Important detail:** in Micrometer Observation, key/value pairs recorded on the observation context can become span attributes or metric tags depending on handlers. Never create metric tags for high-cardinality values or identifying details.

### 5.2. Attaching a Child Span to a Service Span

Example service looking up `cn` by `uid`. The input value is used solely to construct a safe filter and **never enters trace attributes**.

~~~java
import java.util.List;
import java.util.Optional;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserService {

    private final LdapTemplate ldapTemplate;
    private final ObservedLdapOperations ldapTrace;
    private final ObservationRegistry observationRegistry;

    public DirectoryUserService(
            LdapTemplate ldapTemplate,
            ObservedLdapOperations ldapTrace,
            ObservationRegistry observationRegistry) {
        this.ldapTemplate = ldapTemplate;
        this.ldapTrace = ldapTrace;
        this.observationRegistry = observationRegistry;
    }

    public Optional<String> findCommonName(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        Observation serviceSpan = Observation
                .createNotStarted(
                        "directory.user.lookup", observationRegistry)
                .lowCardinalityKeyValue("use_case", "user_lookup")
                .start();

        try (Observation.Scope scope = serviceSpan.openScope()) {
            return ldapTrace.execute(
                    "search", "find_user_by_uid",
                    () -> searchOnce(uid));
        } catch (RuntimeException | Error failure) {
            serviceSpan.error(failure);
            throw failure;
        } finally {
            serviceSpan.stop();
        }
    }

    private Optional<String> searchOnce(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(2);
        controls.setTimeLimit(1200); // search limit; milliseconds

        String filter = new EqualsFilter("uid", uid).encode();

        List<String> names = ldapTemplate.search(
                "ou=people", filter, controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute value = attrs.get("cn");
                    if (value == null) {
                        throw new IllegalStateException(
                                "Expected cn is unavailable");
                    }
                    return String.valueOf(value.get());
                });

        if (names.size() > 1) {
            throw new IllegalStateException("uid is not unique");
        }
        return names.stream().findFirst();
    }
}
~~~

**Observation flow:** when `findCommonName(...)` runs inside a traced HTTP request, `directory.user.lookup` becomes a child of the HTTP span, and `directory.ldap.operation` becomes a child of the service span. If invoked from a background job with no parent trace, the service observation becomes the root span.

`EqualsFilter` encodes `uid`, avoiding direct concatenation of user input into an LDAP filter. `ou=people` is a relative DN under `ContextSource`'s base DN. `ONELEVEL_SCOPE` searches only immediate child entries; if users reside in nested OUs, select a scope and search bounds matching the directory layout.

**Observability limitation:** this code creates one span per **search call**. It does not automatically split into DNS/TCP/TLS/bind/pool/search/result-mapping spans; observing those layers requires instrumenting the corresponding APIs or correlating server-side telemetry.

### 5.3. When a Service Executes Multiple LDAP Operations

A login flow may:

1. Search for the user's DN using a service account;
2. Bind with the user's credentials;
3. Search relevant groups;
4. Produce the authentication result for the HTTP response.

If each step must be analyzed separately, create three child spans—`search`, `bind`, `search`—under one service span. The bind step can be instrumented by wrapping `ContextSource.getContext(userDn, password)` and **closing the context** after authentication. Never include passwords, user DNs, or specific group memberships in traces.

Do not create a fake "bind span" just from observing `LdapTemplate.search(...)`, because `LdapTemplate` may reuse an already-bound pooled context. In that case, the true span is a **client search operation**, while implicit binds must be measured at context creation or in LDAP server logs.

## 6. Recording Bind, Modify, and Ambiguous Outcomes

### 6.1. Explicit Application-Executed Bind

Structural example for a user bind:

~~~java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class BindExample {
    private final ContextSource contextSource;
    private final ObservedLdapOperations observed;

    public BindExample(
            ContextSource contextSource,
            ObservedLdapOperations observed) {
        this.contextSource = contextSource;
        this.observed = observed;
    }

    public void verifyCredentials(String userDn, String password) {
        observed.execute("bind", "user_bind", () -> {
            DirContext context = null;
            try {
                context = contextSource.getContext(userDn, password);
                return Boolean.TRUE;
            } finally {
                LdapUtils.closeContext(context);
            }
        });
    }
}
~~~

In production, validation of `userDn` and `password` must sit within a secure authentication flow; the DN must be resolved properly for the authenticating user. Never add an extra bind just to emit another span, as that adds LDAP load and can trigger account lockouts.

- **Invalid credentials** is an authentication failure, not by default a directory server outage.
- **Network timeout** is a connectivity issue; analyze alongside TLS, connect/read timeouts, and pooling.
- **TLS certificate error** requires fixing the truststore/certificate rather than retrying.
- **ACL denial** requires investigating least-privilege permissions rather than retrying repeatedly.

Client-side observations may flag an exception as an error; availability dashboards should filter and categorize errors by business meaning to avoid counting bad user passwords as LDAP infrastructure incidents.

### 6.2. Modify and Write Operations

When the application calls `LdapTemplate.modifyAttributes(...)`, a span capturing latency and client outcome is valuable:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class ModifyExample {
    private final LdapTemplate ldap;
    private final ObservedLdapOperations observed;

    public ModifyExample(
            LdapTemplate ldap, ObservedLdapOperations observed) {
        this.ldap = ldap;
        this.observed = observed;
    }

    public void replaceDescription(Name allowedDn, String description) {
        observed.execute("modify", "replace_description", () -> {
            ModificationItem update = new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("description", description));
            ldap.modifyAttributes(
                    allowedDn, new ModificationItem[] {update});
            return null;
        });
    }
}
~~~

Use this example strictly with **application-controlled DNs and attributes**, a service identity with scoped ACLs, and dummy data in a test environment. Never pass user-supplied DNs or attribute names directly into modify operations.

If the connection drops **after the server executes the modify but before the client receives the response**, the client span finishes with an error. That means only **the client could not confirm the outcome**, not that the change rolled back or failed to persist. Never auto-retry modify when status is ambiguous; inspect server logs/entry state with appropriate concurrency and replication rules.

To aid write investigations, you can tag `client_outcome=unknown` for timeout/connection failures **per system policy**, but never assume from the exception alone whether the server committed or not. Reconciliation must rely on actual data and authoritative sources.

## 7. Context Propagation Across Thread Pools and Async Flows

An LDAP span becomes a child of an HTTP/service span only if the **active trace context** is present when the span starts. On the same synchronous thread, `Observation.Scope` suffices. When work crosses into another thread, task executor, message consumer, or Reactor pipeline, parent–child linkage breaks unless context is propagated explicitly.

### 7.1. Common Executor Mistake

~~~text
HTTP thread:
  trace A → service span
       submit(() -> ldap.search(...))   // task dispatched to worker thread

worker thread:
  if context is not propagated → creates an independent trace B
  if context is properly propagated → creates a child span in trace A
~~~

The second outcome is desired when the subtask genuinely belongs to the same request. However, if a long-running job continues well after the HTTP response finishes, explicitly decide whether it should be modeled as an independent background trace linked via a span link rather than forcing it under an already-finished HTTP span.

### 7.2. Spring TaskDecorator for Executors (Spring Framework 6.1+)

Example using `ThreadPoolTaskExecutor` in a compatible Spring Boot project:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ObservedExecutorConfig {

    @Bean(name = "directoryTaskExecutor")
    ThreadPoolTaskExecutor directoryTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("directory-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

`ContextPropagatingTaskDecorator` propagates contexts integrated with Micrometer Context Propagation across task boundaries. Attach it to the **executor actually executing LDAP work** rather than defining a bean and assuming every `@Async` or background call picks it up automatically. Verify `@Async`, scheduling, and explicit executor wiring across the application.

A bounded queue avoids piling up work indefinitely when LDAP slows down; pair it with connect/read timeouts and concurrent LDAP operation caps. Context propagation does not replace timeouts or load control.

### 7.3. Reactor, WebFlux, and Other Transports

In WebFlux, trace context relies on Reactor Context and framework instrumentation; Java `ThreadLocal` scopes do not automatically propagate across every operator or scheduler. When calling synchronous LDAP APIs from a reactive service, **never block an event-loop thread**: offload to a bounded worker scheduler, ensure context propagation, and verify latency/capacity.

When publishing messages to a queue or making outbound HTTP calls, use the transport propagation mechanism supported by the framework. Never stuff trace IDs into LDAP DNs or LDAP filters to "propagate traces"; doing so alters query semantics, can break ACLs, and leaks metadata.

### 7.4. Why Traces Sometimes Split

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| HTTP and LDAP spans have different trace IDs | Context lost across executor, callback, or Reactor scheduler | Inspect active scope and propagation at exact async boundaries |
| LDAP span has no parent | Invoked outside HTTP, no root observation opened, or missing instrumentation | Check caller, initialization, and handlers |
| Span appears twice | Manual instrumentation overlaps Java agent/framework | Verify where spans are created and export pipelines |
| Logs contain trace ID but collector lacks trace | Sampling, exporter queue, endpoint, or send permissions | Check sampling decisions and exporter status |
| Trace has HTTP span without LDAP span | Code path bypassed wrapper or trace handler inactive | Exercise the exact use case; inspect registry and trace backend |

## 8. Choosing Useful and Safe Span Attributes

A good trace captures **operation semantics**, not users' LDAP data.

| Data | Include in Span? | Practice |
| --- | --- | --- |
| `ldap.operation=search/bind/modify` | Yes | Fixed set of values |
| `ldap.query_kind=find_user_by_uid` | Yes | Code enum/constant |
| `ldap.backend=primary` | Yes | Configured logical cluster name |
| `outcome=success/error` | Yes | Client-observed outcome |
| `error.category=network/auth/access/tls/schema` | Yes, after classification | Bounded values, not exception messages |
| `retry.attempt=1/2/3` | Optional | Small bounded integer in trace; omit from metric tags unless needed |
| `ldap.base_dn` or actual entry DN | Avoid by default | Can expose directory structure and identities |
| `ldap.filter` containing `uid` or email | No | Use `query_kind` instead of raw filters |
| Passwords, tokens, cookies, certificate private keys | Strictly never | Never collect or log/trace |
| Attributes `cn`, `mail`, `memberOf`, `userPassword` | Not by default | Collect only via separate secure data-handling workflows if truly required |
| Full exception message/stack trace | Not by default | May contain DNs and sensitive connection details; control emission |

To reduce risk, maintain an **allowlist** of span attributes. If libraries automatically attach exception events, logs, or raw query strings to traces, verify exporter output and masking in practice. Trace IDs are correlation identifiers, never authentication tokens or proof of authorization.

### 8.1. High Cardinality and Sensitive Data

Micrometer distinguishes low-cardinality and high-cardinality key values. Some tracing backends can store high-cardinality attributes that metrics reject as tags; even so, **never put `uid`, DNs, or emails into traces**. Traces are still exported, stored, and accessed across systems, so they must follow data governance policies just like logs.

Baggage requires even stricter care because it propagates to downstream services. Instead of putting user identities in baggage, use standard trace context to correlate telemetry and dedicated authorization mechanisms to pass identity claims.

## 9. Sampling, Exporters, and Operational Cost

Tracing consumes CPU, memory, network bandwidth, and storage. A system processing thousands of LDAP requests/second that creates spans for every lookup, bind, and modify needs an intentional sampling policy.

**Common approaches:**

- **Head sampling:** decides at trace start whether to retain based on probability or rules. Easy to budget, though it can miss rare error requests.
- **Tail sampling:** decides after observing multiple spans, prioritizing error or high-latency traces; requires collector/backend support and carries its own memory/latency cost.
- **Adaptive sampling:** adjusts rates based on traffic or policy; ensure investigative findings remain interpretable.
- **Full-coverage metrics:** even with low trace sampling, always capture operation counts, error rates, and latency histograms across 100% of traffic as supported by the registry.

For example, a sampling probability of `0.10` in config means roughly that fraction of traces is selected by the sampler; it does not guarantee exactly 10% of spans for every operation appear in every short window. Upstream trace headers, samplers, and collector policies all affect final retention.

### 9.1. Exporters Must Never Break Authentication Flows

When a collector slows down or disconnects, the telemetry pipeline must degrade gracefully: bounded queues/batches, export timeouts, and dropped-span counters. Never make a login request wait for trace export to finish before returning a response. Monitor:

- Exported, dropped, and retried span counts (if exposed by SDK/exporter);
- Buffer utilization, collector connection errors, and export latency;
- Sampling rates, storage retention, and backend access controls;
- Added CPU/memory overhead from creating many spans or attributes.

When running both a Java agent and Micrometer, clarify who creates observations, who creates spans, and who exports them so **double instrumentation** does not occur. Tracing itself must be load-tested, not merely checked for span tree shape.

## 10. Reading a Trace Waterfall to Locate Bottlenecks

Consider a hypothetical trace for a group-lookup API:

| Span / Phase | Relative Start | End | Duration |
| --- | ---: | ---: | ---: |
| HTTP GET /api/groups | 0 ms | 850 ms | 850 ms |
| `directory.groups.lookup` | 30 ms | 790 ms | 760 ms |
| LDAP search attempt 1 | 45 ms | 260 ms | 215 ms |
| Backoff between attempts | 260 ms | 410 ms | 150 ms |
| LDAP search attempt 2 | 410 ms | 745 ms | 335 ms |
| Post-search mapping / authorization | 745 ms | 790 ms | 45 ms |

Values are illustrative only. Reliable conclusions from this waterfall:

1. The first LDAP attempt failed, and the second completed after a backoff pause.
2. The **service span** encloses the sub-steps, so do not add service 760 ms + LDAP 215 ms + LDAP 335 ms to explain total latency.
3. The HTTP span includes overhead outside the service (routing, controller handling, serialization, middleware...).
4. Even though LDAP attempt 2 lasted 335 ms, you cannot assert the LDAP server spent 335 ms computing: it may include pool borrow, TLS, network, and mapping.
5. If retries live inside the service without per-attempt spans, one broad span can hide the backoff gap and mask why p95 rose.

### 10.1. Diagnostic Matrix

| Trace Observation | Primary Hypothesis | Independent Verification |
| --- | --- | --- |
| Slow HTTP, short service span | Delay in HTTP layer, queuing, serialization, or other logic | HTTP metrics, thread dumps, profiler, logs |
| Slow service, short LDAP span | Business logic, cache lock, downstream call, or uninstrumented wait | Trace meaningful segments, timing logs |
| Slow LDAP span; high pool pending | Waiting to borrow context or pool saturation | Real pool borrow/active/pending metrics |
| Slow LDAP span; server search also slow | Filter, index, search scope, or overloaded server | LDAP server logs/search metrics, query plan if supported |
| Bind error while network is healthy | Rejected credentials, locked account, or secret rotation | Authentication result codes, secured audit logs |
| Non-`not found` search error | ACL, schema, base DN, TLS, or network | Exception cause/result code + server logs |
| Modify span error after disconnect | Server commit state undetermined | Controlled re-read of entry + audit/replication check |
| Traces split after `@Async` | Missing context propagation | Inspect executor and context decorator |

Use these traces as **investigative leads**, then confirm with metrics and logs at the appropriate layer. A single request trace never replaces fleet-wide statistics or proper access-control tests.

## 11. Aligning Tracing with Timeouts, Retries, and Connection Pools

An LDAP call has multiple independent bounds:

- `com.sun.jndi.ldap.connect.timeout`: budget for opening a new TCP connection in the JNDI provider.
- `com.sun.jndi.ldap.read.timeout`: budget for waiting on socket responses.
- `SearchControls.setTimeLimit(...)`: search time limit enforced by provider/server.
- Pool borrow timeout: wait limit when borrowing a context/connection if supported by the pool.
- Application deadline: overall budget of a business operation or HTTP request.

None of these settings alone guarantees an absolute **total service call duration**. Tracing reveals which stage consumes the budget, but does not replace real timeouts at those layers.

### 11.1. Retries: Observe Each Attempt Separately

When a search fails on a transient network error and is retried, record:

- One service span for the overall business operation;
- One LDAP span per actual attempt;
- Outcome and error category of the initial attempt;
- Backoff interval (as bounded annotations/events or a visible waterfall gap);
- Total attempt count and final outcome;
- End-to-end duration against SLOs.

Retry only when the failure is recoverable and the operation is safe. Read-only searches can be retried within bounds; `modify` or `delete` may have committed before the client timed out and must never be auto-resent. Never treat `invalidCredentials`, ACL denials, TLS certificate mismatches, or schema errors as transient network errors to retry.

### 11.2. Connection Pools and Trace Context

When LDAP operations go through a pool, borrowing a context can become the bottleneck. If a real pool API is available, measure borrow latency at that boundary and emit a `directory.pool.borrow` span when analysis requires it. **Never name a span "TCP connect" if you are actually measuring pool borrow.**

With JNDI pooling via `LdapContextSource.setPooled(true)`, the library does not automatically expose active/pending/borrow details to traces. When using `PoolingContextSource` or a specific pool library, instrument that pool's API or consume its built-in telemetry. Never fabricate numbers by guessing connection counts from in-flight LDAP operations.

Stale connections closed after idle periods can fail the first attempt. A trace can show the first attempt failing slowly before a retry succeeds, but server logs and pool metrics are needed to prove a stale connection was the cause.

## 12. Hands-On Exercise: Observing Requests from HTTP to LDAP

**Scenario:** A Spring Boot application exposes `GET /api/users/{id}` using Spring LDAP to look up `cn`, plus a separate test endpoint for bind authentication. A test flow also modifies a dummy entry in a test environment. Traces are exported to an OpenTelemetry Collector and viewed in a waterfall backend such as Jaeger or Grafana Tempo.

**Preparation:**

1. Set up a test directory with valid LDAPS/StartTLS, dummy data, least-privilege ACLs, and securely managed secrets.
2. Enable Actuator and a tracing bridge/exporter compatible with your Boot version.
3. Set 100% sampling **only in a low-traffic lab environment**, protecting the collector/backend.
4. Wire `ObservedLdapOperations` and `DirectoryUserService` into an HTTP endpoint.
5. Call the endpoint and locate a trace containing HTTP → service → LDAP child spans.
6. Add a task using `directoryTaskExecutor` if testing async context propagation.

### 12.1. Test Matrix

| Case | Scenario | Expected Observation |
| --- | --- | --- |
| T1 | Search by existing `uid` | One trace with HTTP, child service, and LDAP search; outcome success |
| T2 | Valid search returns zero entries | Search succeeds; business layer may return not found without treating LDAP as down |
| T3 | Wrong DN/base/filter in lab | Span error recorded; error category derived from exception/result code |
| T4 | LDAP TCP timeout | LDAP span shows error and matching latency; HTTP outcome follows contract |
| T5 | Untrusted TLS certificate | TLS error recorded; certificate private keys never appear in spans |
| T6 | Bind with wrong credentials | Bind span records client error; no password/user DN logged |
| T7 | Successful bind | Bind span succeeds and context is closed properly |
| T8 | Successful modify on dummy entry | Modify span succeeds; data actually changes |
| T9 | Response lost after modify in lab | Span shows client error; commit status ambiguous, requires reconciliation |
| T10 | Search fails transiently then retry succeeds | One logical trace contains two LDAP attempt spans with the same trace ID |
| T11 | `ThreadPoolTaskExecutor` used without decorator | Context can be lost; child span splits into a separate trace |
| T12 | Context propagation enabled properly | Worker-thread span attaches to parent trace as designed |
| T13 | 10% trace sampler | Some requests have no stored trace; aggregate metrics still work |
| T14 | Collector temporarily unavailable | App continues serving LDAP per contract; exporter logs errors/drops gracefully |
| T15 | Invoke with 500 distinct `uid`s | Trace attributes contain no `uid` or filter; label set stays bounded |
| T16 | Java agent and Micrometer instrumentation both active | Verify no duplicate spans are created for the same attempt |

**Safety note:** every test intentionally inducing timeouts, disconnects, entry edits, or bad certificates must run in a controlled test environment; never mutate or disrupt a production directory to generate tracing errors.

### 12.2. Checking Completeness

For a sample trace, complete this table:

| Check Item | Target |
| --- | --- |
| Trace ID | HTTP span, service span, and LDAP attempts share one trace |
| Parent/child | Hierarchy matches call stack or propagated async context |
| Span name | Short, stable, and aligned with execution boundaries |
| Duration | Non-negative and cross-checkable with layer metrics/logs |
| Outcome | Distinguishes zero-result searches, auth failures, and network errors |
| Attributes | Free of identities, DNs, filters, passwords, or sensitive LDAP data |
| Retry attempts | Counts actual attempts accurately without double-counting parent spans |
| Collector/export | Traces retained strictly per configured sampling and policies |

### 12.3. Self-Assessment

1. Why does a span wrapping `LdapTemplate.search(...)` not prove the LDAP server processed the search in exactly that span's duration?
2. If the HTTP span and LDAP span have different trace IDs after `@Async`, what should you inspect?
3. Should you attach raw LDAP filters like `(uid=alice@example.org)` to a span to make traces easier to search? Why or why not?
4. Why does a modify span error not guarantee the entry remained unchanged?
5. If sampling retains only 10% of traces, which data source should you use to calculate service-wide error rates and p95 latency?
6. When two child spans named `directory.ldap.operation` appear with identical start times, how do you tell a real retry apart from double instrumentation?

**Completion criteria:** the HTTP → service → LDAP path is observable; trace context survives across required threads/executors; errors reflect true semantics; sensitive payloads are excluded; traces isolate slow segments and align with server metrics/logs; exporter behavior never blocks business processing.

## 13. Operational Checklist

- [ ] Configured the tracing pipeline and confirmed HTTP server spans reach the backend.
- [ ] Placed service spans and LDAP operation spans at exact measured boundaries.
- [ ] Distinguished explicit user binds from implicit service binds performed by `ContextSource`/pools.
- [ ] Emitted a separate span per retry attempt without duplicating spans across instrumentation layers.
- [ ] Enforced a fixed attribute allowlist: operation, query kind, backend, and outcome.
- [ ] Excluded passwords, cookies, tokens, personal DNs, emails, raw filters, and sensitive LDAP attributes.
- [ ] Protected trace stores with access controls, retention limits, and appropriate sampling.
- [ ] Verified context propagation across `@Async`, executors, Reactor, and messaging transports where used.
- [ ] Avoided assuming the LDAP server can read W3C trace context when protocol/infrastructure lacks support.
- [ ] Measured actual pool borrow time where APIs exist; never labeled total client time as server-side latency.
- [ ] Verified timeouts, retries, referrals, and paging produce spans matching actual operations.
- [ ] Never retried writes when commit status was unknown; reconciled entry/server audit logs instead.
- [ ] Configured exporter batching/queues/timeouts and safe degradation when collectors fail.
- [ ] Compared trace waterfalls against SLO metrics and LDAP server logs during troubleshooting.
- [ ] Executed fault-injection tests strictly in test LDAP environments using dummy data.

When tracing **Spring LDAP**, the most effective design is **one trace per business flow**, spans aligned to real boundaries with controlled metadata, and clarity on what the client observes versus what requires directory server metrics. This approach pinpoints latency, broken connections, and auth or write anomalies while keeping directory data safe.
