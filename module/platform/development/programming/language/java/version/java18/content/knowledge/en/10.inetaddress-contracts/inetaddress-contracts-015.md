# Observing Resolution Time and Exceptions Without Assuming Every Call Triggers a DNS Query

## Lesson Objectives

In the **JAVA_VERSION_JAVA18** module, we explore aspects of Java 18 that remain valuable on modern JDKs and how to verify the contracts of APIs such as `InetAddress`. This lesson belongs to the **`InetAddress` Contracts** chapter: timing a name resolution call, recording its result or exception, and interpreting measurements accurately in light of what is actually observed.

After this lesson, you can:

- Measure the execution time of `InetAddress.getAllByName(String)` using `System.nanoTime()` and separate measurement time from logging time.
- Distinguish an **API name resolution call**, **resolver activity**, and **actual DNS query packets sent over the network**.
- Record `UnknownHostException` without jumping to conclusions that DNS returned NXDOMAIN, timed out, or issued a new query.
- Explain the role of literal IP addresses, the hosts file, caching, the OS resolver, and `InetAddressResolverProvider` on SPI-supporting JDKs.
- Design experiments with clearly stated conclusion boundaries, suitable for APIs still supported on modern JDKs.

## 1. What Exactly Is Being Observed?

The statement:

```java
InetAddress[] addresses = InetAddress.getAllByName("example.com");
```

asks Java to return the IP addresses corresponding to the passed name, or throw `UnknownHostException` if an address cannot be determined under the configured resolution mechanism. However, **an API call is not equivalent to a DNS query over the network**.

A call may pass through the following layers; the order and presence of each layer depend on the JDK, OS, and configuration:

```text
Java application
    |
    v
InetAddress.getAllByName(host)
    |
    +--> IP literal handling (if input qualifies)
    |
    +--> JVM resolution cache (if a usable result exists)
    |
    v
Resolver used by the JVM
    |    (built-in or InetAddressResolverProvider)
    |
    +--> Local name configuration, hosts file, OS cache, ...
    |
    +--> Network DNS query (only when needed and configured)
    v
Addresses / resolution error
```

The diagram shows **possibilities**, without asserting that every machine or every call traverses every branch. In particular:

| Operation | What can be observed | What cannot be inferred automatically |
| --- | --- | --- |
| `getAllByName("127.0.0.1")` | Receives IP address from numeric representation | That a DNS query was sent |
| `getAllByName("localhost")` | Receives one or more addresses per machine configuration | That a query definitely went to a DNS server |
| `getAllByName("example.com")` | Returns addresses or throws `UnknownHostException` | That each call corresponds to exactly one DNS packet |
| Calling the same name again | Duration and result may differ from previous call | That the first definitely missed cache or the next hit cache |
| `address.getHostAddress()` | Numeric IP string | That a reverse name lookup was performed |
| `address.getHostName()` / `getCanonicalHostName()` | Name or alternative representation depending on stored info and resolution capability | That every call performs a fresh reverse DNS query |

**Note:** `getHostName()` may use a name already attached to the object; `getCanonicalHostName()` may require an additional name resolution step. Therefore, when you want to measure only the `getAllByName` call, place timing **immediately around that call**, before formatting display strings, logging, or calling methods that could involve other name lookups.

## 2. Program for Measuring Time and Recording Exceptions

The following program uses only standard Java APIs still supported on modern JDKs. It attempts three calls per input to illustrate variability, while printing IP addresses in numeric form to avoid pulling reverse name lookups into the measurement.

Save as `ObserveInetAddress.java`:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.StringJoiner;

public class ObserveInetAddress {
    private static void lookup(String host, int attempt) {
        long started = System.nanoTime();

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            long elapsedNanos = System.nanoTime() - started;

            // Build message after capturing the API call's elapsed time.
            StringJoiner numericAddresses = new StringJoiner(", ");
            for (InetAddress address : addresses) {
                numericAddresses.add(address.getHostAddress());
            }

            System.out.printf(
                    "host=%s attempt=%d result=OK elapsed=%.3f ms addresses=[%s]%n",
                    host, attempt, elapsedNanos / 1_000_000.0, numericAddresses);
        } catch (UnknownHostException e) {
            long elapsedNanos = System.nanoTime() - started;

            System.out.printf(
                    "host=%s attempt=%d result=UnknownHostException "
                            + "elapsed=%.3f ms message=%s%n",
                    host, attempt, elapsedNanos / 1_000_000.0, e.getMessage());
        }
    }

    public static void main(String[] args) {
        String[] hosts = args.length == 0
                ? new String[] {"localhost", "127.0.0.1", "missing-host.invalid"}
                : args;

        for (String host : hosts) {
            for (int attempt = 1; attempt <= 3; attempt++) {
                lookup(host, attempt);
            }
        }
    }
}
```

Compile and run with JDK 18 or a newer JDK:

```bash
javac ObserveInetAddress.java
java ObserveInetAddress

# You can specify names belonging to your own test environment.
java ObserveInetAddress localhost 127.0.0.1
```

`missing-host.invalid` uses the `.invalid` top-level domain reserved for invalid examples. It helps illustrate the exception branch, **but does not guarantee** a specific environment will fail or emit DNS traffic: hosts configuration, custom resolvers, or network setups can alter the outcome. Do not use the program to generate bursts of random names and place load on live resolution infrastructure.

Key points of this measurement approach:

1. `System.nanoTime()` provides a value suitable for computing **elapsed time** via subtraction; do not treat a single value as an absolute wall-clock timestamp.
2. `elapsedNanos` is recorded immediately when `getAllByName` returns or throws `UnknownHostException`; string joining and `printf` sit outside the measured window.
3. Each line records the input name, attempt number, outcome, time in milliseconds, and numeric addresses (if any).
4. The program does **not** itself confirm whether a DNS query occurred, a cache hit happened, which TTL was in effect, or which DNS server answered.

The returned addresses, IPv4/IPv6 order, and actual durations depend on the environment. Even `localhost` does not necessarily produce the exact same list on every machine.

## 3. Interpreting `UnknownHostException` Properly

`UnknownHostException` is an API signal that an address for that input could not be successfully determined under the active resolution mechanism. **The exception name is not evidence of a single network cause.**

For example, the exception may relate to:

- The name having no suitable record under the active resolver and configuration.
- Errors or failures along the resolution path (configuration, server, network, or resolver provider).
- A cached failed result, causing subsequent calls to fail without repeating the external query.
- Invalid numeric address input; some methods creating addresses from bytes also throw `UnknownHostException` when the address array length is invalid, even though no DNS is involved.

From catching the exception once, there is **insufficient basis** to assert:

- The DNS server returned `NXDOMAIN`.
- A DNS query timed out or received no response.
- The JVM just sent a new DNS packet.
- That name is unresolvable on all networks or at all times.

You should also separate name resolution errors from **connection** errors. `UnknownHostException` when calling `getAllByName` differs from `ConnectException` or `SocketTimeoutException` that may appear when a program proceeds to open a socket to a known address. To study resolution time, the example measures only `getAllByName` and does not fold `Socket.connect` into the same result.

If deeper investigation is needed, preserve the exception type, message, input, timestamp, JDK version, and network environment. The exception message is for diagnostics; do not write logic depending on message text because it can vary across resolvers.

## 4. Why Can Measurements Be Fast, Slow, or Identical?

When repeating the same hostname within a JVM process, multiple factors come into play:

| Factor | Observable effect | Conclusion limit |
| --- | --- | --- |
| Literal IP address | Numeric address parsing usually needs no DNS | A fast measurement proves nothing about DNS server speed |
| Hosts file and local names | Name may be answered without querying external DNS | You cannot tell the result's source solely from the returned address string |
| Positive result cache in JVM | Subsequent calls **may** be faster | Fast timing does not prove a cache hit |
| Failed result cache | Subsequent calls **may** throw `UnknownHostException` quickly | Fast exception does not prove an earlier DNS NXDOMAIN |
| OS cache and resolver | JVM may receive results from underlying layers | Not every cache hit can be attributed to the JVM alone |
| JIT, class loading, CPU, thread scheduling, and system load | Measurements can fluctuate even when name and config stay constant | One or two measurements do not make a stable benchmark |
| Changes in config, TTL, address ordering, network | Results or latency may differ later | Never assume two calls are always equivalent |

`InetAddress` has a caching mechanism for successful and failed lookups. The two relevant security properties are `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`. Actual values depend on configuration/runtime; these are **security properties**, so do not assume setting them via `System.setProperty(...)` in test code will alter caching behavior as intended. When TTL verification is needed, explicitly record the JVM process configuration and underlying cache layers, and avoid assuming a single fixed default for all JDKs.

Java 18 added the name resolution SPI via **`java.net.spi.InetAddressResolverProvider`**. On JDKs supporting this mechanism, an application can use either the default resolver or one supplied by a configured provider. This reinforces the principle: `InetAddress`'s contract is to obtain addresses or report failure to resolve; how results are produced can vary by environment.

## 5. How to Build a Verifiable Experiment

**Step 1 — State the exact question.** For example: "Within the same JVM process and same network environment, how does the duration of `getAllByName("service.example")` change after the first call?" This question only asks to measure API duration without assuming network DNS traffic.

**Step 2 — Pick meaningful input groups.** Use a literal address (`127.0.0.1`), a local name (`localhost`), and a name you control in a test environment. If using a name expected not to exist, mark that as an expectation rather than treating failure as guaranteed. Avoid relying on a public website returning fixed IPs.

**Step 3 — Record the context.** Save the running JDK version, machine/OS, hosts configuration, resolver, and any cache/TTL changes actively set. Run multiple iterations and log each iteration; for performance analysis, use distributions and percentiles rather than a single measurement.

**Step 4 — Distinguish types of evidence.**

| What to prove | Minimum data required |
| --- | --- |
| How long the API call took | `nanoTime()` interval and input, plus result or exception |
| Repeated behavior inside the JVM | Logs across multiple iterations in the same process and configuration context |
| Whether actual DNS queries occurred | Query logs on a DNS server you control or network packet capture to correlate; Java logs alone are insufficient |
| Which cache layer answered the query | Configuration/observation data from each resolver/cache layer, with stated measurement limits |

**Step 5 — Write conclusions bounded by evidence.** A sound conclusion is: "Attempts 2 and 3 of `getAllByName` were faster than attempt 1 in this run; caching is a hypothesis to verify further." An unsupported conclusion is: "Attempt 1 sent DNS, attempt 2 did not send DNS" given only millisecond timings from a Java program.

## 6. Result Analysis Exercise

Consider three hypothetical scenarios, each run within the same JVM:

| Observation | Evidence-based interpretation | What needs further verification |
| --- | --- | --- |
| `localhost` returns a result in 0.08 ms | Addresses were returned very quickly | Was the name handled via hosts, cache, or which resolver? |
| `api.example` takes 40 ms first time, 0.15 ms next time | API duration dropped between the two runs | Which layer cached it, or is there another cause? |
| `missing-host.invalid` throws `UnknownHostException` after 0.12 ms | Call returned no addresses and took 0.12 ms | Did the failure come from config, negative cache, provider, or DNS? |

Numbers in the table are **illustrative data only**, not performance benchmarks or fixed Java 18 outcomes. Modify the program to also log wall-clock timestamps (`Instant.now()`) **outside the measured interval**, then compare runs at different times. `Instant` helps correlate logs with external systems; `nanoTime` continues to be used for elapsed duration.

## 7. Takeaways for Practical Application

1. `InetAddress.getAllByName` expresses a request to retrieve addresses for a name; it does **not** promise one call equals one DNS query.
2. `UnknownHostException` states that the operation could not determine an address under the active mechanism; the exception alone does not reveal the exact DNS response code or whether packets were sent.
3. `System.nanoTime()` measures Java-side call duration, including layers it had to wait on; it does not isolate network DNS processing time on its own.
4. Factors such as IP literals, hosts, positive/negative caches, OS resolver, and `InetAddressResolverProvider` can alter behavior across machines and calls.
5. To make claims about DNS traffic, add DNS or network observation evidence; to make claims about performance, measure repeatedly in a clearly documented environment.

These principles help verify **API contracts and observable behavior** on modern JDKs without relying on internal details, legacy configuration, or assumptions not guaranteed by the API.
