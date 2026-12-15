# Synchronous SPI Scope: Provider Timeout Responsibility and Limits for Libraries with Custom Resolvers

> **Chapter:** Resolver SPI  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Objectives:** Understand the synchronous boundaries of `InetAddressResolver` from JEP 418; identify who is responsible for DNS lookup timeouts, retries, and cancellation; distinguish applications using `InetAddress` from libraries performing their own name resolution. Design controlled resolver testing and operations on modern JDKs.

## 1. Real-World Problem: Application Calls DNS and Blocks Too Long

An application typically translates a hostname like `api.example.test` into an IP address before opening a TCP connection or sending a request. DNS can respond slowly, fail to respond, or be affected by network configuration, nameservers, caching, and retry logic.

Since Java 18, JEP 418 added a public SPI in `java.net.spi`, enabling applications to supply a resolver in place of the built-in one used by `java.net.InetAddress`. This remains a useful API on modern JDKs.

However, three distinct needs must be separated:

- **Name resolution routing:** which data source/resolver should `InetAddress` query?
- **Time limits:** how long is each address lookup allowed to take?
- **Coverage:** do all libraries in the same JVM actually go through `InetAddress`?

The SPI solves resolver selection for paths going through `InetAddress`. It does not automatically create an asynchronous DNS system with a shared deadline across all libraries.

This lesson focuses on the still-applicable contract; avoid internal `sun.*` DNS hooks, `jdk.internal.*` packages, or legacy workarounds as design choices.

## 2. Java SE Components of JEP 418

The following APIs belong to the `java.base` module and have existed since Java 18:

| Component | Role |
|---|---|
| `java.net.spi.InetAddressResolverProvider` | Service provider creating custom resolvers |
| `java.net.spi.InetAddressResolver` | Hostname ↔ IP lookup interface |
| `InetAddressResolver.LookupPolicy` | Requests IPv4/IPv6 address families and ordering |
| `InetAddressResolverProvider.Configuration` | Provides the built-in resolver and local hostname |
| `java.net.InetAddress` | API applications typically call to resolve names |

The provider is a factory; the resolver is the object executing lookups. The JVM maintains one system-wide resolver for `InetAddress` operations once the environment is fully initialized.

Discovery uses `ServiceLoader` with the system class loader. If multiple providers exist, provider discovery order is an implementation detail; the first provider is selected. If no provider is found, the built-in resolver is used. If initializing the chosen provider throws an error, the error propagates from the lookup that triggered initialization; it does not implicitly fall back to another provider.

**Consequence:** this is not a mechanism for every `InetAddress.getByName()` call to pick a different provider per request. If per-client/per-request decisions are needed, add an application-level abstraction or use the respective client's own API.

### 2.1. Providers Are Selected Only When an Actual Lookup Occurs

The API documentation states the system resolver is installed once the JVM has fully initialized and an `InetAddress` call triggers the first name lookup. Late provider loading means:

- A call too early during bootstrap may use the built-in resolver.
- The selected JVM resolver does not automatically change when network/JAR configuration changes mid-process.
- To test two independent provider configurations, launch **two separate JVMs**.
- Provider initialization should be simple; avoid circular lookups and deadlock-prone operations.

## 3. The InetAddressResolver Contract Is a Synchronous Interface

Two central methods:

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.util.stream.Stream;

interface ResolverShape extends InetAddressResolver {
    @Override
    Stream<InetAddress> lookupByName(
            String host,
            InetAddressResolver.LookupPolicy lookupPolicy)
            throws UnknownHostException;

    @Override
    String lookupByAddress(byte[] addr)
            throws UnknownHostException;
}
~~~

`ResolverShape` merely illustrates the signatures for readability; in real projects, implement `InetAddressResolver` directly.

Observations:

1. Both methods return results directly or throw an error; neither returns `CompletableFuture` nor `CompletionStage`.
2. Signatures have **no** `Duration`, `timeoutMillis`, or `deadline` parameter.
3. `lookupByName` takes a hostname and IPv4/IPv6 policy, returning `Stream<InetAddress>`.
4. `lookupByAddress` takes an IP byte array, returning the hostname for reverse lookup.
5. `UnknownHostException` is the declared checked exception when no mapping is found.

`Stream<InetAddress>` does not turn this API into an async DNS interface. A stream represents a result set; it can be constructed/consumed lazily. Providers should not hide uncontrolled network I/O inside stream operations that cause unpredictable blocking at the consumption site.

In typical `InetAddress.getAllByName(host)` usage, the caller invokes a synchronous API and may have to wait for the lookup to finish. If the resolver blocks, the calling thread may stay blocked for that entire duration.

## 4. Path of a Name Lookup Request

High-level diagram:

~~~text
Application code
    |
    +-- InetAddress.getByName(host)
    |       InetAddress.getAllByName(host)
    |               |
    |          Check cache / valid fast-paths
    |               |
    |          InetAddress system resolver
    |               |
    |       +-------+--------+
    |       |                |
    |  Custom provider   Built-in resolver
    |       |                |
    |   Custom network/  OS/network naming
    |   hosts/backend    configuration
    |       |                |
    |       +-------+--------+
    |               |
    |       IP or UnknownHostException
    |
    +-- Library sending its own DNS packets / DoH
            |
          Library's own resolver
            |
          Does not necessarily pass through InetAddress SPI
~~~

The diagram is architectural. Caching, name canonicalization, IP literal handling, or bootstrap details can cause an application call **not** to produce a new `lookupByName` invocation. Never write assertions requiring the provider to be called once per `InetAddress.getByName` call.

### 4.1. Scope of InetAddress Calls

APIs worth testing:

~~~java
InetAddress.getByName("fixture.test");
InetAddress.getAllByName("fixture.test");
address.getCanonicalHostName();
~~~

The first two calls can trigger a forward lookup. `getCanonicalHostName()` can trigger a reverse lookup, possibly accompanied by mapping re-verification depending on circumstances. Do not assume strictly one underlying reverse or forward call.

An `InetAddress` object created directly from an IP literal/binary address may require no DNS. For example:

~~~java
InetAddress address = InetAddress.getByAddress(
        new byte[] {(byte) 127, 0, 0, 1});
~~~

This constructs an object from address bytes without resolving a hostname through the resolver. Use it when fixed IP fixtures are needed without making tests depend on live DNS.

## 5. No API-Level Timeout in the SPI

The signatures `lookupByName(host, lookupPolicy)` and `lookupByAddress(addr)` carry no caller-supplied timeout. `LookupPolicy` specifies **address types and ordering**, not the maximum duration of a network request.

Consequently, a provider using a network backend must define its own policies, such as:

- Timeout per network attempt.
- Overall time budget (overall deadline) for the entire lookup.
- Maximum number of retries.
- Bounded backoff.
- Multiple DNS servers and failover strategy.
- Handling interrupts/cancellations.
- Rules for mapping failed outcomes to `UnknownHostException`.
- Tracking latency and error states for investigation.

This is the **provider's design and operational responsibility**, not an automatic guarantee enforced by `InetAddressResolverProvider`.

If a provider delegates via `configuration.builtinResolver()`, completion time depends on the built-in resolver and OS/JDK naming setup. Simply wrapping a deadline-less resolver in a Java class does not turn the underlying lookup into a strictly timed operation.

### 5.1. Easily Confused Timeout Types

| Timeout Type | What It Protects | Automatic SPI Policy? |
|---|---|---|
| DNS query/response timeout | Waiting for resolver backend response | No |
| DNS total deadline | Total time for retries and fallback | No |
| TCP connect timeout | Waiting to establish connection to IP | No |
| Socket read timeout | Waiting for data after connecting | No |
| HTTP request timeout | Whole or partial request per client API | No |
| Future `get(timeout)` | How long caller thread waits for a task | No; does not guarantee stopping inner lookup |
| Cache TTL | How long a result is reused | Not a lookup timeout |

These layers are independent. For instance, setting a 500 ms connect timeout does not guarantee hostname resolution finishes within 500 ms if resolution happens before TCP connect starts. Check the specific HTTP/TCP client contract before claiming an option bounds end-to-end latency.

## 6. Allocating a Time Budget for the Provider

When a provider must query DNS directly, compute an overall lookup deadline instead of merely setting a repeated read timeout per attempt.

Example design policy:

~~~text
Overall lookup budget:       800 ms
Max attempts:                2
Max one-attempt budget:      350 ms
Maximum retry/backoff:       remaining time
On timeout:                  stop retrying, return lookup failure
On cancellation:             attempt to cancel I/O via backend client
~~~

These are **illustrative numbers**, not `InetAddress` or JDK defaults. Production applications must select budgets based on latency objectives, network characteristics, and DNS sources.

### 6.1. Suggested Deadline Algorithm

~~~text
start = monotonicClock()
overallBudget = 800 ms

for each attempt while attempt < maxAttempts:
    remaining = overallBudget - elapsedSince(start)
    if remaining <= 0:
        fail lookup

    perAttemptBudget = min(remaining, configuredPerAttemptBudget)
    query DNS with real I/O timeout <= perAttemptBudget
    if successful:
        return addresses
    if timeout/transient failure:
        retry only while time remains

fail lookup with meaningful diagnostic
~~~

This is a design-level algorithm, **not a built-in Java SE API**. The `query DNS` step must use a network client supporting appropriate connect/read/deadline/cancellation controls. Checking the clock *before* a network call does not bound network call duration unless the network layer enforces the timeout.

Use a monotonic clock such as `System.nanoTime()` to measure elapsed duration. `System.currentTimeMillis()` is wall-clock time that can jump when the system clock is adjusted; it is unsuitable for short request deadlines.

### 6.2. Why Waiting-Layer Timeouts Alone Are Not Enough?

Suppose an application does:

~~~java
Future<InetAddress[]> task =
        executor.submit(() -> InetAddress.getAllByName(host));

try {
    return task.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    task.cancel(true);
    throw timeout;
}
~~~

This is a **common pattern snippet**, assuming `executor`, `host`, and return context are defined in the application; it is not a complete SPI method.

`Future.get(300, ...)` limits **how long the caller waits for the result**. `task.cancel(true)` merely requests an interrupt; if the underlying resolver or I/O does not support timely cancellation, the worker thread can remain blocked. When many lookups time out concurrently, the thread pool can become exhausted even though callers received `TimeoutException`.

Therefore, using a future timeout as an **outer guardrail** makes sense when its limits are understood, yet never use it to replace real network timeouts in the resolver backend. For providers performing I/O, design cancellation, retries, and deadlines at the layer controlling network operations.

## 7. Timeouts and the Meaning of UnknownHostException

`InetAddressResolver` declares `UnknownHostException` when a lookup fails to find a corresponding hostname or address. A failure can stem from:

- Host does not exist or has no matching record.
- Network or nameserver is unreachable.
- Backend timed out after configured retries.
- Invalid name service configuration or environment error.
- Reverse lookup has no corresponding name.

Depending on the provider and underlying layers, causes may be represented by `UnknownHostException` with different messages or causes. **There is no universal contract that every DNS timeout becomes a distinct exception subtype** from `InetAddress.getAllByName`.

A provider can wrap the cause to aid diagnostics:

~~~java
UnknownHostException problem =
        new UnknownHostException("DNS lookup failed for " + host);
problem.initCause(originalFailure);
throw problem;
~~~

In the example, `originalFailure` is the exception supplied by the DNS backend. Do not assume every provider preserves causes or messages in the same structure. When testing public contracts, assert only documented exceptions/types/conditions; causes and messages may be implementation-dependent diagnostics.

Avoid logging credentials, tokens, full URLs, or user data inside hostname error messages. Enforce length limits, classify, and sanitize untrusted input.

## 8. Synchronous Fixture Provider Example Without Real DNS

To illustrate how `InetAddress` can route through a provider without external network DNS, we use a stable fixture hostname and delegate other names to the built-in resolver.

This is a **lookup routing** example, not a timeout-enforcing DNS implementation. It intentionally opens no sockets to avoid mixing SPI testing with production latency handling.

### 8.1. TestResolverProvider.java

~~~java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class TestResolverProvider extends InetAddressResolverProvider {

    @Override
    public String name() {
        return "fixture-provider";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Retrieve built-in resolver upfront without calling InetAddress
        // to resolve names during provider creation.
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            private final byte[] fixtureIp =
                    new byte[] {127, 0, 0, 42};

            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {

                Objects.requireNonNull(host);
                Objects.requireNonNull(policy);

                if ("fixture.test".equalsIgnoreCase(host)) {
                    if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                        throw new UnknownHostException(
                                "No requested IP family for " + host);
                    }
                    // Construct InetAddress from bytes without calling resolver again.
                    InetAddress fixed =
                            InetAddress.getByAddress("fixture.test", fixtureIp);
                    return Stream.of(fixed);
                }

                // Non-fixture hostnames go through the built-in resolver.
                // This demo does NOT impose a deadline on built-in lookups.
                return builtin.lookupByName(host, policy);
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr);

                if (Arrays.equals(addr, fixtureIp)) {
                    return "fixture.test";
                }
                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

The example checks `LookupPolicy.IPV4` so it does not return IPv4 when the caller requests only IPv6. Real projects must honor both IPv4/IPv6 selection and `LookupPolicy` result ordering, especially when a provider has both A and AAAA records.

`InetAddress.getByAddress("fixture.test", fixtureIp)` **does not query DNS to verify the hostname**; it creates an object holding the passed address. This is how you avoid infinite recursion when implementing a provider.

### 8.2. Registering with ServiceLoader

For a classpath JAR, place the following entry in the provider JAR:

~~~text
META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

The file contains only the provider class name:

~~~text
demo.resolver.TestResolverProvider
~~~

For JPMS applications, register via the module descriptor:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with demo.resolver.TestResolverProvider;
}
~~~

The provider must be on the runtime and discovered by `ServiceLoader` per module/classpath setup. To test on the module path, ensure the module containing the provider is resolved; pass `--add-modules demo.resolver` when needed with the appropriate launch command.

### 8.3. Probe.java

~~~java
import java.net.InetAddress;

public class Probe {
    public static void main(String[] args) throws Exception {
        for (InetAddress address :
                InetAddress.getAllByName("fixture.test")) {
            System.out.println(address.getHostAddress());
        }
    }
}
~~~

In a **fresh JVM** with the provider properly registered and resolved, this example is expected to print:

~~~text
127.0.0.42
~~~

If you do not see the output, check service registration, module graph, classpath, and which provider was selected. Because caching and resolver selection are JVM-wide, do not toggle providers in the same running JVM expecting routing to change immediately.

Do not use this test to claim provider timeouts are guaranteed: it sends no real network requests, and the built-in delegation branch has no provider-controlled deadline.

## 9. Avoiding Loops When a Provider Calls Back into InetAddress

A common design mistake:

~~~java
// Wrong inside custom lookupByName:
return Arrays.stream(InetAddress.getAllByName(host));
~~~

Because `InetAddress.getAllByName(host)` already delegates to this provider, that call can cause recursion or mutual waiting; behavior is also affected by internal caches/locks.

Proper alternatives:

- Use `configuration.builtinResolver()` to explicitly delegate to the built-in resolver.
- If you have a custom DNS client, call that client directly without looping through the JVM's `InetAddress`.
- For fixed IP fixtures, use `InetAddress.getByAddress(...)` from IP bytes.
- Inside `get(Configuration)`, minimize operations that can trigger lookups or class-loading cycles.

Never use an `InetAddress` method that depends on the resolver currently initializing in order to initialize that provider. The Javadoc recommends keeping provider initialization as simple as possible.

## 10. Boundary with Libraries Having Their Own Resolvers

**This SPI governs paths through `InetAddress`; it does not automatically intercept all JVM DNS traffic.**

A library might:

1. Call `InetAddress.getByName` or `getAllByName` and receive results from Java's system resolver.
2. Expose a DNS abstraction whose default implementation still delegates to `InetAddress`.
3. Send raw UDP/TCP DNS packets itself or use DNS-over-HTTPS via another HTTP client.
4. Use a native library or custom naming API that bypasses `InetAddress`.
5. Receive pre-configured or cached IPs and perform no DNS lookup at all.
6. Rely on proxy or out-of-process network-layer hostname resolution.

Only cases that actually invoke `InetAddress` for the corresponding lookup fall within the Resolver SPI's scope.

### 10.1. Coverage Matrix

| Application / Library Path | Can `InetAddress` Provider Affect It? | Notes |
|---|---|---|
| `InetAddress.getAllByName(host)` | Yes, when system-wide lookup is needed | Cache/literals may avoid calling provider |
| `InetAddress.getByName(host)` | Yes, when system-wide lookup is needed | Same cache/initialization limits |
| `getCanonicalHostName()` | Yes, for reverse lookups | May include forward check/fallback |
| `DNS resolver` library delegating to `InetAddress` | Yes, on the delegation branch | Must check specific implementation |
| DNS client sending its own UDP/TCP queries | Not automatically | Must configure that client |
| Client using its own DoH | Not automatically | Must configure DoH client endpoint/timeout |
| Calling API with an existing IP, no name lookup | No resolver needed | Do not assert provider is called |
| Proxy resolving DNS server-side | Does not take local JVM path | Policy lives on proxy/server |
| Library with its own cache | May skip re-lookup | Distinguish library cache from JVM cache |

Real-world projects often include networking libraries with customizable DNS resolvers or DoH options. Never declare a specific library definitely uses/ignores the SPI based solely on product name; version, adapter, and configuration decide the path.

### 10.2. Why Does This Matter for Timeouts?

If your system installs a custom provider with a 500 ms budget, yet an HTTP library uses its own DNS client with a 5-second retry, requests from that library can still wait beyond 500 ms.

Conversely, an HTTP client with a 2-second request timeout does not prove a custom `InetAddress` provider will abort its network request after 2 seconds if the provider lacks cancellation support.

**Architectural conclusion:** DNS timeouts and observability must be configured and tested on **every name-resolution path actually in use**, not only on the registered provider.

## 11. Empirically Checking Whether a Library Goes Through the SPI

Do not infer from a class name or because the application succeeds. Recommended procedure:

1. Inventory the application's HTTP/database/message clients and networking SDKs.
2. Look up settings such as `DnsResolver`, `NameResolver`, `ResolverGroup`, or similar adapters in the documentation for the **exact library version**.
3. Determine whether the active implementation calls `InetAddress` or sends its own network queries.
4. Register a fixture provider as in Section 8 in a fresh test JVM.
5. Use a controlled fixture hostname, avoiding public DNS.
6. Observe provider-side results/markers if present. Do not demand exactly one call due to caching and runtime conditions.
7. Issue the same request through each client/transport in the application.
8. Compare which clients receive the fixture IP and which use a different resolver.
9. Record findings by client version, JDK vendor/version, OS, and configuration.

Separate direct `InetAddress` tests from library integration tests. A passing `InetAddress.getByName("fixture.test")` test only confirms the provider was called on that path; it does **not** prove all clients in the JVM use the provider.

To be certain a client goes through the provider, add instrumentation/metrics on the provider branch rather than inferring solely from the final IP address, since caches or overlapping configs may produce identical IPs.

## 12. Cache Is Not a Timeout

`InetAddress` caches both successful and failed lookups. Related security properties include:

- `networkaddress.cache.ttl`: positive cache lifetime.
- `networkaddress.cache.negative.ttl`: negative cache lifetime.
- `networkaddress.cache.stale.ttl`: stale-entry retention policy on JDKs that support it.

These are **cache TTLs**, distinct from network timeouts. Setting positive cache TTL to 30 seconds does not mean a new DNS lookup times out after 30 seconds.

Testing consequences:

- The first lookup may hit the provider, while subsequent lookups return cached results.
- A failure may be temporarily negative-cached and not immediately retry the network.
- An external library's cache is an extra layer with an independent TTL.
- Do not assume identical default cache TTLs across all JDKs/vendors/configurations.

When measuring provider latency, separate cache hits, cache misses, fresh network lookups, and retries. Never call the same hostname twice and time it to infer true timeouts.

### 12.1. Verifying with a Fresh JVM

Because the system-wide resolver and cache live at JVM scope, tests spawning a separate JVM per configuration are far more reproducible than trying to alter properties or providers within one process.

Production applications are not advised to mutate cache security properties at runtime to force fresh DNS calls; use explicit startup configuration, fixtures, and proper instrumentation.

## 13. LookupPolicy Is Not a Wait Timeout

`InetAddressResolver.LookupPolicy` holds IP family and ordering characteristics:

- `LookupPolicy.IPV4`
- `LookupPolicy.IPV6`
- `LookupPolicy.IPV4_FIRST`
- `LookupPolicy.IPV6_FIRST`

Use `lookupPolicy.characteristics()` to read the bitmask. A provider must return results matching the requested family while preserving ordering when both IPv4 and IPv6 exist.

Do not confuse:

- IPv4/IPv6 preference: policy for **which address types and order to return**.
- Timeout/retry: policy for **how long to wait and how many times to retry**.

A provider may perform A/AAAA lookups sequentially or in parallel depending on its design. Because the public API passes no deadline, to enforce an overall budget the provider must budget across both query types and retries.

### 13.1. Forward and Reverse Are Two Separate Operations

`lookupByName` translates a hostname into IP addresses. `lookupByAddress` takes 4-byte (IPv4) or 16-byte (IPv6) IP bytes and finds the corresponding hostname.

A reverse lookup can also be slow or fail. If a provider enforces timeouts only on forward lookups, calls to `getCanonicalHostName()` still risk blocking indefinitely. Timeout policies should cover **both directions** if the architecture uses both.

## 14. Handling Cancellation and Thread Resources

A synchronous resolver can occupy a thread while waiting for a backend response. This affects both latency and capacity, especially under high concurrency.

Guidelines:

1. Limit concurrent network lookups if the backend cannot absorb heavy bursts.
2. Apply timeouts at an I/O layer that can genuinely terminate the operation.
3. Enforce an overall deadline to avoid unbounded retries.
4. Release sockets/resources in `finally` or try-with-resources.
5. Do not assume `Thread.interrupt()` can immediately halt all native DNS calls.
6. Do not spawn unbounded worker threads merely because callers timed out.
7. Record latency metrics for the **actual lookup**, not just request-thread wait time.
8. Monitor active lookups, queue depth, timeout counts, failure counts, and fallback counts.

Virtual threads can simplify concurrency structure in suitable scenarios, yet they do not replace DNS backend deadline management or turn a synchronous SPI into one with a timeout parameter. Verify the actual implementation and cancellation support of the underlying I/O used.

Never use `Thread.stop()` or deprecated forced thread-stopping tricks to handle slow lookups.

## 15. Diagnosing End-to-End Timeouts

Suppose an HTTP API occasionally takes 8 seconds despite a configured 1-second connect timeout. Do not jump to the conclusion that the HTTP client's timeout is broken.

Record timestamps for each stage:

~~~text
T0: request starts
T1: hostname resolution starts
T2: resolution completes / retrieved from cache
T3: TCP connect starts
T4: connection succeeds or fails
T5: request sent
T6: response read
T7: request completes
~~~

Measure each phase where the library exposes instrumentation:

| Interval | Meaning | Component to Inspect |
|---|---|---|
| T1 → T2 | DNS resolution | InetAddress provider or client's own resolver |
| T3 → T4 | TCP connect | Connect timeout, network, proxy |
| T5 → T6 | Response latency | Server, HTTP request/read timeout |
| T0 → T7 | End-to-end latency | Overall request deadline and wait stages |

Not every library provides callbacks for every milestone. When exact measurements are unavailable, use fixtures/instrumentation at controllable layers and clearly document measurement limits.

For real incidents, record JDK version, client/library version, sanitized hostname, selected provider if observable, cache state, timeout/retry config, and OS environment. Avoid unbounded logging of sensitive data or untrusted hostnames.

## 16. Testing Timeout Behavior Under Control

### 16.1. Unit Tests for Budget Algorithms

Internet DNS is unnecessary. Use a fake clock/fake DNS transport to simulate:

- Result arriving before deadline.
- One attempt timing out, next attempt succeeding.
- Overall deadline expiring before the next attempt.
- Backend returning a non-retryable error.
- Cancellation while waiting.
- IPv4 and IPv6 sharing the same budget.

Assert these invariants:

- No new attempt starts after budget exhaustion.
- Never retry beyond the allowed count.
- Do not ignore cancellation if the transport supports it.
- Do not treat `UnknownHostException` as sole proof of NXDOMAIN.
- Never hit real networks in unit tests.

### 16.2. Integration Tests for the Provider SPI

Use the fixture provider from Section 8, a fresh JVM, and `InetAddress.getAllByName("fixture.test")`.

Verify:

- Provider is discovered via ServiceLoader.
- Fixture name receives the fixed IP from the provider.
- Non-fixture hostnames delegate to the designed branch without requiring external internet DNS in CI.
- Reverse lookup and LookupPolicy are verified with suitable fixtures.
- Caching/initialization may cause provider invocation counts to differ from API call counts.

### 16.3. Integration Tests for Libraries with Custom Resolvers

Each client may have a distinct resolution path. Test the exact version/configuration used in production:

- Does the `InetAddress`-based branch pick up the fixture provider?
- Does a custom-resolver branch bypass the fixture?
- Does the client's timeout apply to DNS, connect, or request?
- After a timeout, do any I/O operations or workers continue running?
- Do retries push total request duration past budget?
- Do the two client paths differ on cache hit vs. miss?

Do not slow down public DNS or hit production nameservers for testing. Use a fake transport, local stub DNS server, or controlled environment with short timeouts.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| JEP 418 makes DNS lookup an asynchronous API | The SPI has two synchronous lookup methods |
| `Stream<InetAddress>` implies async | Stream represents a result set, not a CompletionStage |
| SPI passes timeouts inside `LookupPolicy` | LookupPolicy carries only family/order, not deadlines |
| Setting TCP connect timeout ensures DNS expires within it | DNS may run before TCP connect with its own timeout |
| `Future.get(timeout)` reliably terminates blocking DNS | Caller stops waiting; underlying task may continue running |
| A provider with timeouts protects all libraries in the JVM | Only paths going through the InetAddress SPI are affected |
| Every `InetAddress.getByName` call invokes the provider | Cache, literals, and other paths can bypass lookups |
| `networkaddress.cache.ttl` is a DNS timeout | TTL is cache lifetime, not a latency budget |
| Custom resolvers can call `InetAddress.getByName` back to delegate | Can cause recursion; use `builtinResolver()` or a private DNS client |
| `UnknownHostException` always means the domain does not exist | Has multiple causes, including network/timeout errors depending on provider |
| Virtual threads solve DNS timeouts automatically | Real network backend timeouts and cancellation are still required |
| With two providers, you can rely on stable priority ordering | Discovery order is implementation-specific; avoid ambiguous configs |

## 18. Practice Exercises

### Exercise 1 — Reading the SPI Contract

Read the Javadoc of `InetAddressResolver` and `LookupPolicy` on your target JDK.

**Pass criterion:** Identify the two lookup methods, return types, declared exceptions, and the absence of timeout parameters.

### Exercise 2 — Registering a Fixture Provider

Use the `TestResolverProvider` example, package service registration, and run `Probe` in a fresh JVM.

**Pass criterion:** `fixture.test` resolves to the fixture address without public DNS; understand why checking the module graph may be necessary.

### Exercise 3 — Designing a DNS Budget

Propose a policy with an 800 ms overall budget, at most two attempts, and a 350 ms per-attempt cap.

**Pass criterion:** Account for remaining time before each attempt; understand that the transport must enforce timeouts, not just caller clock checks.

### Exercise 4 — Distinguishing Timeouts Across Layers

Given a 3-second DNS lookup, 100 ms TCP connect, and 200 ms HTTP response, where the client only has a 500 ms connect timeout.

**Pass criterion:** Explain why you cannot conclude end-to-end requests will always stay under 500 ms.

### Exercise 5 — Auditing Libraries with Custom Resolvers

Pick two networking clients your project actually uses and trace each client's DNS path via config/docs or a fixture provider.

**Pass criterion:** Do not assume every client automatically uses `InetAddressResolverProvider`; record evidence for each implementation.

### Exercise 6 — Reverse Lookup and Caching

Use a fixture IP and `getCanonicalHostName()` to explore reverse lookups; run tests in a fresh JVM and observe how caching affects call counts.

**Pass criterion:** Distinguish forward, reverse, cache hits, and provider invocations; do not assert exact network call counts when the contract does not guarantee them.

## 19. Project Adoption Checklist

- [ ] Confirm JDK version includes `InetAddressResolverProvider` (Java 18+).
- [ ] Determine whether hostname resolution actually passes through `InetAddress` or a separate resolver.
- [ ] Do not treat the SPI as async or having a built-in request deadline.
- [ ] Enforce an overall budget and per-attempt timeout for DNS backends under your control.
- [ ] Implement bounded retry/backoff policies.
- [ ] Provide resource cleanup and sensible cancellation handling.
- [ ] Do not confuse connect/read/request timeouts with DNS lookup timeouts.
- [ ] Do not confuse cache TTL with latency deadlines.
- [ ] Write timeout tests using a fake transport, independent of internet DNS.
- [ ] Include provider registration integration tests in a separate JVM.
- [ ] Verify `LookupPolicy` and reverse lookups where required.
- [ ] Never call `InetAddress.getByName` back from inside a custom provider.
- [ ] Audit DNS paths and timeouts for every networking library.
- [ ] Never depend on ServiceLoader order when multiple providers exist.
- [ ] Never use internal/legacy APIs instead of the public SPI.
- [ ] Emit latency, timeout, retry, and cache hit/miss metrics for production diagnostics.

## 20. Official References

1. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): goals and scope of changes since Java 18.
2. [InetAddressResolver — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): synchronous lookup signatures, LookupPolicy, UnknownHostException.
3. [InetAddressResolverProvider — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): JVM-wide resolver selection and ServiceLoader.
4. [InetAddressResolverProvider.Configuration — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html): `builtinResolver()` and `lookupLocalHostName()`.
5. [InetAddressResolver.LookupPolicy — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html): IPv4/IPv6 selection and ordering.
6. [InetAddress — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): system-wide resolver, lookup APIs, caching, and reverse lookup.
7. [Future — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): semantics of `get(timeout)` and `cancel(boolean)`.
8. [System — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): `nanoTime()` for measuring elapsed time.
9. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): modern concurrency context, does not replace DNS backend deadlines.

**Outcome:** You can distinguish the scope of `InetAddressResolverProvider` from custom DNS libraries, understand why the synchronous SPI does not carry built-in timeouts, and know where to place time limits in the backend/provider or appropriate client. When auditing systems, separate DNS latency, TCP connect, response time, and caching, while using fixtures and separate JVMs to verify resolver paths on modern JDKs.
