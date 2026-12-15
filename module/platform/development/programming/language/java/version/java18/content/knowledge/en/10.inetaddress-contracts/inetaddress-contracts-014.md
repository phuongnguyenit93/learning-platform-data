# Domain IP Changes, JVM Lifecycle, and the Impact of Caching on Observability

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson explains why a hostname whose IP changed in DNS may still return the old address or keep throwing `UnknownHostException` inside a running JVM. The focus is on distinguishing cache layers, understanding process-lifecycle scope, and designing counter-equipped tests to tell whether a lookup actually reached the resolver. Content uses APIs still supported on modern JDKs.

Suppose `api.example.test` initially points to `192.0.2.10`. After a deployment, the DNS record is updated to `192.0.2.20`. A terminal DNS lookup already shows the new address, yet the Java application keeps connecting to the old address. Another scenario: a hostname did not exist previously, so the application received `UnknownHostException`; DNS was later fixed, yet the same JVM continues receiving the error.

Both phenomena can occur because name resolution results are cached across multiple layers. `InetAddress`'s cache lives inside the JVM process; caches in the OS, recursive resolver, DNS servers, or networking libraries have their own lifecycles and policies. To explain it properly, you must know at which layer the current lookup stopped.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the path of a hostname lookup through cache layers.
2. Distinguish DNS record TTL from `InetAddress` positive/negative TTL.
3. Explain why a JVM can retain an old IP or `UnknownHostException` after DNS changes.
4. Distinguish in-JVM caching from OS, recursive resolver, and custom resolver provider caches.
5. Understand the role of the first lookup and resolver instance lifecycle in the JVM.
6. Use `InetAddressResolverProvider` to create a mutable-data fixture and count resolver invocations.
7. Design two-JVM experiments to isolate per-process caching.
8. Diagnose production incidents without inferring solely from timing or terminal DNS commands.

## 2. A Hostname Changes IP While a JVM Is Running

Consider the following sequence:

```text
T0  DNS: api.example.test -> 192.0.2.10
T1  JVM-A calls InetAddress.getAllByName("api.example.test")
T2  JVM-A receives 192.0.2.10 and stores a positive cache entry
T3  Authoritative DNS updates record to 192.0.2.20
T4  dig/nslookup on a machine or resolver already sees 192.0.2.20
T5  JVM-A calls InetAddress.getAllByName(...) again
T6  JVM-A may still return 192.0.2.10 from its in-process cache
T7  Once the JVM entry expires, a new lookup gets a chance to reach the underlying resolver
```

Updating authoritative DNS at T3 does not mean all caches update simultaneously. At T5, Java may not have called the resolver again at all. At T7, the JVM may call the resolver, yet the OS resolver or recursive DNS may still hold the old record.

`192.0.2.0/24` is an IPv4 range reserved for documentation. Addresses in the example illustrate the change process, not connectable Internet endpoints.

### 2.1. A Nonexistent Hostname Is Created Later

Negative caching creates a similar situation:

```text
T0  missing.example.test has no matching record
T1  JVM calls lookup and receives UnknownHostException
T2  The failure is stored in the negative cache
T3  Administrator creates a DNS record for the hostname
T4  A repeated lookup in the JVM may still receive UnknownHostException
T5  After the negative entry expires, a new lookup gets a chance to query the resolver again
```

Hence, a just-observed lookup error does not prove the hostname currently still does not exist. The error may reflect the state at the time of the earlier resolution.

## 3. Cache Layers to Distinguish

A typical name resolution path may involve several of the following layers. Not every environment has every layer, and the exact order depends on JDK, OS, resolver config, and provider.

| Layer | Scope / lifecycle | Data that may be retained |
|---|---|---|
| Authoritative DNS | Per DNS zone and record | Published A/AAAA records and TTL |
| Recursive DNS resolver | Shared across multiple clients | Cached DNS answers per TTL and resolver policy |
| OS/native resolver | Per machine, container, or network namespace | Results from DNS, hosts file, local resolver, or OS services |
| `InetAddress` JVM cache | One JVM process | Successful and failed resolution results |
| Custom resolver/provider cache | Designed by application/provider | Custom data in memory, files, Redis, or external services |
| HTTP client/connection pool | Per library and client instance | Resolved endpoints, open TCP/TLS sockets, or chosen routes |

### 3.1. Authoritative DNS Record TTL

The TTL in a resource record indicates how long DNS resolvers may cache the DNS answer under DNS policy. This TTL belongs to the DNS data published by the zone; it is not the TTL of `InetAddress`'s cache.

When a record changes, recursive resolvers can continue serving the old answer until the old TTL expires. Serve-stale policies or internal resolver caches can also affect when the new answer becomes visible.

### 3.2. Recursive Resolver Cache

A recursive resolver is often shared by many applications or clients. A fresh JVM can still receive an old IP if the recursive resolver it queries still caches the old answer.

A terminal lookup command might query a different DNS server, use a different resolver, or run on a different machine/network namespace. Therefore, fresh output in a terminal does not prove the resolver actually used by the Java process has seen the same data.

### 3.3. OS/Native Resolver Cache

The JDK's built-in resolver may combine local configuration info with the OS naming service, such as the hosts file and DNS. Specific behavior depends on the platform.

Some operating systems or local DNS services maintain caches; some resolution paths keep no separate cache at this layer. Inspect the real environment rather than assuming every OS has the same native cache.

### 3.4. `InetAddress` JVM Cache

`InetAddress` caches successful and failed name resolution results for performance and security policy. This cache resides in the JVM process, so repeated calls in the same JVM may not reach the resolver again.

The two relevant security properties are:

- `networkaddress.cache.ttl`: positive cache for successful lookups.
- `networkaddress.cache.negative.ttl`: negative cache for failed lookups.

This is the background needed to understand the example. Value rules, per-JDK defaults, and detailed configuration were covered in the lessons on TTLs and security properties; do not confuse these keys with system properties passed directly via `-Dnetworkaddress.cache.*`.

### 3.5. Custom Resolver/Provider Cache

Starting in Java 18, applications can install an `InetAddressResolverProvider` to replace the default resolver. The provider is installed as the JVM's system-wide resolver; the provider itself may keep an in-memory cache or call an external service with its own cache.

In that case, a new lookup from `InetAddress` might not generate a new DNS query. It might only call the provider, which can still return stale data from its own cache. If the provider delegates to the built-in resolver, the underlying OS/DNS layers continue to have effect.

### 3.6. HTTP Client Caching and Open Connections

Not every HTTP request calls `InetAddress` again. A client may have a connection pool holding open TCP/TLS sockets to the old IP and reusing those connections. Some libraries or service meshes also keep their own endpoint caches.

Thus, seeing requests still go to the old IP does not necessarily mean `InetAddress` just returned the old IP. Distinguish a fresh resolution from reusing an already open connection.

## 4. What Do Positive and Negative Caching Affect?

| Previous lookup outcome | Subsequent change | Possible observation in the same JVM |
|---|---|---|
| Succeeded with old IP | DNS changes to new IP | Continues returning old IP until positive entry expires or is replaced |
| Failed with `UnknownHostException` | Hostname is created or DNS is fixed | Continues throwing cached error during negative cache duration |
| Succeeded with old IP | Underlying resolver already has new IP | JVM may not query resolver yet and thus not see the new address |
| JVM entry expires | Underlying resolver still caches old IP | New lookup can still return old IP |
| JVM entry expires | Resolver/provider returns new IP | JVM can cache new result for subsequent calls |

Expiring an entry in the JVM only opens an opportunity to perform a new lookup. It does not force authoritative DNS, recursive resolvers, the OS, or a provider to return fresh data.

### 4.1. The Two TTLs Are Independent Policies

Positive caching retains successful results. Negative caching retains failed results. A system may want a relatively long positive TTL for stable hostnames alongside a shorter negative TTL so newly created names are retried sooner.

Do not set TTL to 0 just to force every request through DNS. That can increase resolver calls, raise latency, and cause load spikes. Also do not use infinite negative caching for hostnames that may appear after a service starts.

### 4.2. Stale Results on Supporting JDKs

Some modern JDKs add a policy to retain stale positive results when refresh fails. This behavior depends on the JDK version and corresponding security property; do not assume this feature is part of the Java 18 baseline. When diagnosing, check the documentation for the exact running JDK to know whether stale entries can be returned during resolver failures.

## 5. JVM Lifecycle and the First Lookup

The `InetAddress` cache is in-memory process state. Once a JVM has resolved a hostname, the result can be reused in subsequent calls for as long as the entry remains valid.

### 5.1. When Is the Resolver Provider Installed?

Per the `InetAddressResolverProvider` API, each JVM run maintains a single system-wide resolver instance used by `InetAddress`. This resolver instance is set up after VM initialization finishes and when an `InetAddress` method triggers the first lookup.

The JDK locates providers using `ServiceLoader` with the system class loader. If no suitable provider is found, the JDK uses the built-in resolver. Discovery order among multiple providers is implementation-specific; if an application packages multiple providers, control the classpath/module path and verify which provider is actually selected.

### 5.2. Resolver Instance and Cache Entries Have Different Lifecycles

- The resolver provider / system-wide resolver instance lives for the scope of a JVM run.
- Positive/negative cache entries are created per lookup result and TTL policy.
- Any private cache implemented by the provider has a lifecycle determined by the provider.
- Connection pools or sockets managed by an HTTP client have a lifecycle separate from `InetAddress`'s cache.

A new lookup after a cache entry expires can invoke the resolver instance installed in the JVM again. That does not mean the provider is instantiated again.

### 5.3. Configuring Before Lookup

Security properties governing positive/negative caching must be configured before the cache mechanism reads them. For a resolver provider, installing the system-wide resolver is also tied to the first lookup after VM initialization.

If a dependency performs an early lookup during bootstrap, configuration code running late in `main` may not produce the intended experiment. When comparing policies, configure at startup and use a fresh JVM per scenario.

## 6. Controlled Experiment Using a Custom Resolver

To decouple JVM caching from DNS/OS caching, you can build a test `InetAddressResolverProvider`. The resolver below handles only the `switch.test` hostname via a mapping file, reads the file each time the provider is called, and appends a line to a counter file. Other hostnames are forwarded to the built-in resolver.

This approach reveals precisely whether the provider was invoked again. This is a fixture for learning/testing; do not use this file-backed resolver in production.

### 6.1. Directory Structure

```text
inetaddress-cache-lab/
  src/
    demo/
      FileBackedResolverProvider.java
      ResolveFixture.java
  out/
  mapping.txt
  calls.log
  address-cache.security
```

Create `mapping.txt` with initial content:

```text
192.0.2.10
```

Create `address-cache.security`:

```properties
networkaddress.cache.ttl=300
networkaddress.cache.negative.ttl=20
```

The numbers in the fixture are only meant to keep the cache alive long enough for the experiment. Use values suitable for your test environment; these are not production configuration recommendations.

### 6.2. Provider Reading the Mapping and Counting Lookups

Create `src/demo/FileBackedResolverProvider.java`:

```java
package demo;

import java.io.IOException;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.stream.Stream;

public final class FileBackedResolverProvider
        extends InetAddressResolverProvider {

    @Override
    public String name() {
        return "file-backed-cache-lab";
    }

    @Override
    public InetAddressResolver get(
            InetAddressResolverProvider.Configuration configuration) {
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, InetAddressResolver.LookupPolicy lookupPolicy)
                    throws UnknownHostException {

                if (!"switch.test".equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, lookupPolicy);
                }

                try {
                    recordLookup(host);

                    if ((lookupPolicy.characteristics()
                            & InetAddressResolver.LookupPolicy.IPV4) == 0) {
                        throw new UnknownHostException(
                                "Fixture supports IPv4 lookups only");
                    }

                    String value = Files.readString(
                            requiredPath("demo.mapping"),
                            StandardCharsets.UTF_8).trim();

                    if ("FAIL".equalsIgnoreCase(value)) {
                        throw new UnknownHostException(
                                "Fixture marks " + host + " as unavailable");
                    }

                    byte[] addressBytes = parseIpv4(value);
                    InetAddress address =
                            InetAddress.getByAddress(host, addressBytes);

                    return Stream.of(address);
                } catch (UnknownHostException e) {
                    throw e;
                } catch (IOException | IllegalArgumentException e) {
                    UnknownHostException failure =
                            new UnknownHostException(
                                    "Fixture resolver failed for " + host);
                    failure.initCause(e);
                    throw failure;
                }
            }

            @Override
            public String lookupByAddress(byte[] address)
                    throws UnknownHostException {
                return builtin.lookupByAddress(address);
            }
        };
    }

    private static Path requiredPath(String property) throws IOException {
        String value = System.getProperty(property);
        if (value == null || value.isBlank()) {
            throw new IOException("Missing system property: " + property);
        }
        return Path.of(value);
    }

    private static void recordLookup(String host) throws IOException {
        Files.writeString(
                requiredPath("demo.counter"),
                host + System.lineSeparator(),
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND);
    }

    private static byte[] parseIpv4(String value) {
        String[] parts = value.split("\\.", -1);
        if (parts.length != 4) {
            throw new IllegalArgumentException("Expected IPv4 address");
        }

        byte[] result = new byte[4];
        for (int i = 0; i < parts.length; i++) {
            int octet = Integer.parseInt(parts[i]);
            if (octet < 0 || octet > 255) {
                throw new IllegalArgumentException("Invalid IPv4 octet");
            }
            result[i] = (byte) octet;
        }
        return result;
    }
}
```

The provider does not call `InetAddress.getByName` to parse the IPv4 address, because that would loop back into the resolver and invalidate the experiment. `InetAddress.getByAddress` creates the object from known bytes without performing a hostname lookup.

### 6.3. Program Calling Lookup Twice in the Same JVM

Create `src/demo/ResolveFixture.java`:

```java
package demo;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class ResolveFixture {
    public static void main(String[] args) throws Exception {
        lookup("Attempt 1");

        System.out.println(
                "Change mapping.txt to 192.0.2.20, "
                + "then press Enter in this terminal.");
        new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8))
                .readLine();

        lookup("Attempt 2 in same JVM");
    }

    private static void lookup(String label) {
        try {
            InetAddress[] addresses =
                    InetAddress.getAllByName("switch.test");
            System.out.println(label + ": " + Arrays.toString(addresses));
        } catch (UnknownHostException e) {
            System.out.println(label + ": UnknownHostException");
        }
    }
}
```

### 6.4. Registering the Service Provider

After compiling, create the service descriptor file:

```text
out/META-INF/services/java.net.spi.InetAddressResolverProvider
```

File contents should be only the provider class name:

```text
demo.FileBackedResolverProvider
```

The JDK uses `ServiceLoader` to discover the provider via the system class loader. Ensure the descriptor file is on the classpath output and no other provider takes precedence in the test environment.

### 6.5. Compiling and Running

From the `inetaddress-cache-lab` directory, compile both classes:

```powershell
javac -d out src/demo/FileBackedResolverProvider.java src/demo/ResolveFixture.java
New-Item -ItemType Directory -Force out/META-INF/services
Set-Content -Encoding ascii out/META-INF/services/java.net.spi.InetAddressResolverProvider 'demo.FileBackedResolverProvider'
```

Launch with JDK 18 or later. Replace the security properties file path with the absolute path on your machine:

```text
java -cp out -Djava.security.properties=file:/absolute/path/address-cache.security -Ddemo.mapping=./mapping.txt -Ddemo.counter=./calls.log demo.ResolveFixture
```

On Windows, use a valid file URI for security properties, e.g., `file:///C:/path/to/address-cache.security`. The two properties `demo.mapping` and `demo.counter` are system properties specific to this fixture; they do not configure `InetAddress` TTLs.

### 6.6. Observing Two Processes

**Process JVM-A**

1. Set `mapping.txt` to `192.0.2.10`.
2. Delete `calls.log` if present from a previous run.
3. Launch JVM-A.
4. Attempt 1 returns `192.0.2.10`; `calls.log` has one line `switch.test`.
5. While the program waits for Enter, change `mapping.txt` to `192.0.2.20`.
6. Press Enter to run Attempt 2 inside the same JVM-A.
7. Attempt 2 may still return `192.0.2.10` and `calls.log` still has only one line.

In this fixture, the provider has no cache of its own and always reads the file when called. The counter not increasing on Attempt 2 shows that the lookup was served from JVM-A's `InetAddress` cache; the provider was not called again.

**Process JVM-B**

1. Leave `mapping.txt` set to `192.0.2.20`.
2. Launch a fresh JVM-B with the same classpath and configuration flags.
3. JVM-B's first lookup returns `192.0.2.20`.
4. `calls.log` grows by one line because JVM-B has a fresh `InetAddress` cache and had to call the provider.

Expected outcomes:

| Observation | JVM-A | JVM-B |
|---|---|---|
| Mapping at first lookup | `192.0.2.10` | `192.0.2.20` |
| Repeated lookup result | Still `192.0.2.10` | Per mapping `192.0.2.20` |
| Provider invocation count in process | Once while entry is valid | Once for initial lookup |
| `InetAddress` cache | Retained inside JVM-A | Starts empty in JVM-B |

This experiment intentionally edits the mapping file while the process is alive. It isolates the JVM cache because the custom provider reads a local file instead of querying DNS or the OS resolver for the fixture hostname.

### 6.7. Variant Testing Negative Cache

To observe a cached `UnknownHostException`:

1. Write `FAIL` to `mapping.txt`.
2. Launch a fresh JVM with a negative TTL long enough for the test duration.
3. The first lookup throws `UnknownHostException` and the provider counter increases by one line.
4. While the program waits, change `mapping.txt` to `192.0.2.20`.
5. Perform the second lookup in the same JVM before the negative TTL expires.
6. If the JVM still throws `UnknownHostException` and the counter does not increase, the JVM negative cache is retaining the failure.
7. Launch a fresh JVM; its first lookup can return `192.0.2.20`.

If you want to test entry expiration, wait longer than the configured TTL and call again in the same process. The provider counter should increment when the resolver is called again. Use safe margins around wait times and record timestamps; do not draw conclusions from a single measurement right near the expiration boundary.

## 7. Experiments with Real DNS: More Control Is Required

The custom provider fixture in the previous section isolates the JVM cache. When testing against real DNS, you must also record the resolver and network namespace used by the process.

A real-DNS scenario might follow these steps:

1. Create a test hostname in a zone you manage.
2. Set initial A/AAAA records and record the record TTL.
3. Run a minimal Java program to look up the hostname and log addresses, timestamps, and PID.
4. Update the authoritative DNS record.
5. Check answers from the recursive resolver used by the application, from the OS resolver on the same machine/container, and from a terminal.
6. Repeat `InetAddress.getAllByName` in the same JVM and log results.
7. Wait for the JVM positive TTL and relevant DNS/resolver TTLs; look up again.
8. Launch a fresh JVM and compare results, continuing to inspect recursive/OS caches if the address is still old.

Do not use third-party hostnames as changing fixtures because you do not control their TTL, DNS provider, CDN, load balancer, or resolver policies.

## 8. What Does a Fresh JVM Reset and What Does It Not Reset?

Starting a fresh JVM is a simple way to get a clean `InetAddress` cache state, but it is not a command that flushes all DNS caches on the machine or network.

| State | When old JVM exits and new JVM starts |
|---|---|
| Positive/negative cache inside old JVM's `InetAddress` | Freed along with the old process |
| Old JVM's system-wide resolver instance | Terminates with the old process |
| Provider cache residing only in old JVM's heap | Terminates with the old process |
| External mapping file or counter file | Remains |
| OS/native resolver cache | May remain |
| Recursive DNS resolver cache | Remains until the resolver expires or refreshes per policy |
| Authoritative DNS record | Unaffected by JVM restart |
| Caches/connection pools in another process | Unaffected |
| Open sockets in another process | Unaffected |

In the file-backed fixture in section 6, the fresh JVM sees the new mapping because it initializes a fresh `InetAddress` cache and invokes the provider to read the file. With the built-in resolver on real DNS, a fresh JVM can still receive the old IP if the OS or recursive resolver has not updated.

## 9. Why Can a Terminal and a Java Application See Different Results?

Commands like `dig`, `nslookup`, or similar tools normally send queries through the resolver the tool is configured to use. They do not read the cache inside a running JVM's heap.

Therefore:

- Terminal sees the new IP while Java sees the old IP: may be the JVM's positive cache.
- Fresh JVM still sees the old IP: may be the OS/native resolver or recursive resolver.
- Provider counter increments yet still returns the old IP: the provider or underlying resolver layer is still returning stale data.
- Provider counter does not increment in a stateless fixture: lookup was served before the provider was called, e.g., from `InetAddress`'s cache.
- Java lookup already sees the new IP yet HTTP requests still go to the old server: the client may be reusing sockets or a connection pool connected to the old IP.

Do not use the output of a single terminal command to assert the exact state of every cache layer in your application.

## 10. Production Diagnostics

When an application still connects to an old IP or keeps reporting `UnknownHostException` after a DNS change, check in order:

1. **Identify the process:** record PID, JDK vendor, runtime version, container/network namespace, and process start time.
2. **Identify the addresses actually used:** log the hostname, returned `InetAddress` list, socket remote address, and lookup timestamps.
3. **Check connection pools:** determine whether the client performs a new lookup or reuses already open TCP/TLS sockets.
4. **Check JVM cache policy:** read the process's security properties and verify deployed positive/negative TTL configuration.
5. **Check the provider:** if using `InetAddressResolverProvider`, log the provider name, `lookupByName` invocation count, and any provider-owned cache.
6. **Check the OS resolver:** run diagnostic tools inside the same machine/container/network namespace as the application.
7. **Check recursive DNS:** query the exact resolver used by the application environment and record TTL/answer.
8. **Check authoritative DNS:** verify the record was updated in the authoritative zone.
9. **Retry after cache expiration:** distinguish JVM entry expiration from underlying resolver cache expiration.
10. **Compare with a fresh JVM:** treat this only as a test resetting in-process cache; do not take it as proof that OS/DNS caches are clear.

### 10.1. Symptoms and Hypotheses

| Symptom | Hypothesis to verify |
|---|---|
| Same JVM keeps returning old IP, provider counter does not increase | JVM positive cache is still active |
| Same JVM keeps throwing error after DNS is fixed | JVM negative cache is still active |
| Provider is called again yet IP is still old | Provider, OS resolver, or recursive resolver still holds stale data |
| Fresh JVM still returns old IP | External cache or DNS propagation has not converged |
| `InetAddress` returns new IP yet requests go to old IP | Old connection pool/socket or HTTP client's own cache |
| Terminal sees new IP, application does not | Terminal and JVM may use different resolver/cache paths |

### 10.2. Useful Logging

A diagnostic record might capture:

```text
timestamp:
process_id:
java_vendor:
java_runtime_version:
hostname:
lookup_api:
resolved_addresses:
remote_socket_address:
resolver_provider:
lookup_counter:
positive_cache_policy_source:
negative_cache_policy_source:
network_namespace:
```

Do not log passwords, tokens, or sensitive application data. When logging IP addresses, include the hostname and timestamp so they can be correlated with DNS changes.

## 11. Restarts, TTLs, and Rollouts During DNS Changes

Restarting a JVM drops that process's `InetAddress` cache and creates a new resolver instance. However, restarts also cause cold starts, close active connections, reinitialize pools, and can cause many instances to simultaneously send new lookups and connections.

For production systems:

- For planned endpoint migrations, review DNS TTL and JVM positive cache TTL prior to cutover.
- Do not assume lowering the DNS record TTL automatically lowers `InetAddress`'s positive TTL; these are two separate policies.
- If changing security properties, configure them before JVM startup via a verified deployment process.
- If restarts are necessary, use rolling restarts, readiness/health checks, and limit concurrent restarts.
- Check connection pools and socket lifetimes; DNS refresh does not automatically migrate an already open TCP connection to a new IP.
- Monitor lookup volume, resolver errors, and DNS load after changing TTLs; overly short TTLs can amplify lookup traffic.
- If a provider maintains its own cache, implement provider invalidation/TTL or update the backing data; a JVM restart only resets in-process caches.

Do not restart an entire fleet based solely on a single `nslookup` or timing observation. First identify which cache layer holds stale results and the scope of affected instances.

## 12. Common Hasty Conclusions

| Hasty conclusion | Why evidence is insufficient |
|---|---|
| "DNS changed so Java must see the new IP right away" | JVM, OS, and recursive resolvers have independent caches |
| "`dig` returns the new IP so the JVM cannot return the old IP" | `dig` does not read the cache inside the JVM heap |
| "Restarting the JVM clears all DNS caches" | Restart only resets in-process state; OS/recursive resolvers can still cache |
| "Calling `getByName` many times queries DNS many times" | Positive/negative caches can answer without calling the resolver |
| "A faster second call proves a JVM cache hit" | OS cache, recursive resolver, JIT, and system load also affect timing |
| "Provider logged nothing means the DNS server received no queries" | Lookup could have been served by JVM cache or provider cache before sending DNS |
| "`InetAddress` returned the new IP means HTTP requests go to the new IP" | HTTP client may reuse old sockets or connection pools |
| "A fresh JVM always sees fresh DNS" | External resolvers may not have expired their caches yet |

## 13. Self-Check Exercises

1. Why can a JVM continue returning an old IP after authoritative DNS has changed?
2. How does a DNS record TTL differ from `InetAddress` positive TTL?
3. How does negative caching explain a newly created hostname still throwing `UnknownHostException` in a JVM?
4. If a JVM cache entry expires while the recursive resolver still holds the old IP, what can the next result be?
5. Why does a fresh JVM have a new resolver instance yet can still receive an old IP?
6. When is `InetAddressResolverProvider` installed into the JVM, and how many system-wide resolver instances exist per JVM run?
7. In the file-backed fixture, why does the counter not increment on the second lookup in the same JVM?
8. Why must two processes be used to distinguish an old JVM's cache from a fresh process's state?
9. If the provider counter increments yet the IP is still old, which layers should you inspect?
10. If `InetAddress` returns the new IP yet HTTP requests still hit the old IP, which component should you inspect?
11. Why does timing alone not prove a cache hit?
12. During a DNS change rollout, what should be considered before restarting many JVMs simultaneously?

**Completion criteria:** You can trace the path through cache layers, explain stale IPs and negative errors within the same JVM, distinguish a JVM reset from external caches, and use a counter-equipped fixture to prove when the resolver is actually invoked.

## 14. Authoritative References

- [InetAddress — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): caching of successful/failed resolution results and the role of the resolver.
- [Networking Properties — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): positive/negative caching and security properties governing TTLs.
- [InetAddressResolver — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html): hostname/IP lookup contract and `InetAddress` delegating lookups to the system-wide resolver.
- [InetAddressResolverProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): `ServiceLoader`, resolver instance installation timing, and single-JVM scope.
- [InetAddressResolverProvider.Configuration — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html): how a provider accesses the built-in resolver to delegate when needed.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI added in Java 18.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): resource record structure and DNS TTL field.
- [RFC 2181 — Clarifications to the DNS Specification](https://www.rfc-editor.org/rfc/rfc2181): clarifying the semantics of DNS resource record TTLs.
