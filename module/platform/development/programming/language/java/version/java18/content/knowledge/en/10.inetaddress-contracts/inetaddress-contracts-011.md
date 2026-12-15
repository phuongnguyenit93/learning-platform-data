
# networkaddress.cache.ttl and networkaddress.cache.negative.ttl: Reading the Contract on Your Running JDK

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson guides you through identifying the exact JDK actually running, reading the two security properties that govern positive/negative caching, and verifying defaults against the exact vendor, version, and build. The content distinguishes the Java SE contract from specific implementation documentation; examples use APIs and mechanisms still applicable on modern JDKs.

When an application calls `InetAddress.getByName(host)`, the JVM may reuse a stored lookup result. The two key properties are `networkaddress.cache.ttl` for successful results and `networkaddress.cache.negative.ttl` for failed results. Both are **Java Security Properties**, not ordinary system properties.

Reading the contract on your running JDK is not just looking up a number in documentation. You need to identify the exact executable, vendor, version, and build; read the active security properties; understand the default if unset; and then test in a fresh JVM. Skipping these steps means a TTL number from documentation might not be the value the process actually enforces.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish positive cache and negative cache in `InetAddress`.
2. Interpret positive values, `0`, and negative numbers accurately.
3. Distinguish Java SE specification defaults from vendor/build-specific JDK defaults.
4. Identify the JDK executable and runtime actually used by an application.
5. Read both TTLs using `Security.getProperty` and JVM diagnostic options.
6. Configure security properties via a file loaded at startup.
7. Test behavior without confusing JVM cache with OS or DNS caches.

## 2. Two TTLs Controlling Two Kinds of Results

`InetAddress` caches both successful and failed name resolution results:

| Security property | Cache type | Retained content |
|---|---|---|
| `networkaddress.cache.ttl` | Positive cache | One or more IP addresses found for a hostname |
| `networkaddress.cache.negative.ttl` | Negative cache | Failed hostname lookup result |

Illustrative example:

```text
api.example.test -> 192.0.2.10
                    positive cache

missing.example.test -> UnknownHostException
                        negative cache
```

`192.0.2.0/24` is an IPv4 range reserved for documentation, not a reachable Internet service address.

Both TTLs apply to the cache inside the JVM process. They do not set the TTL on authoritative DNS records, do not flush recursive DNS resolver caches, and do not control the operating system's cache.

## 3. Reading Values According to the Contract

### 3.1. Positive Cache: `networkaddress.cache.ttl`

The `networkaddress.cache.ttl` property specifies the number of seconds to cache successful resolution results:

| Value | Contract |
|---:|---|
| Positive integer, e.g., `30` | Cache successful results for that many seconds |
| `0` | Do not cache successful results in the `InetAddress` cache |
| Negative number, e.g., `-1` | Cache successful results forever |

**The Java SE positive TTL default is implementation-specific in modern environments without a Security Manager.** Java SE does not guarantee that every JDK uses 30 seconds or another fixed number. JDK vendors may document their distribution's specific default.

For example, the Oracle Core Libraries Developer Guide for Oracle JDK 25 lists a default positive TTL of 30 seconds. That figure describes the corresponding Oracle JDK/documentation; do not generalize it as a rule for every OpenJDK build or other vendor.

### 3.2. Negative Cache: `networkaddress.cache.negative.ttl`

The `networkaddress.cache.negative.ttl` property specifies the number of seconds to cache failed lookup results:

| Value | Contract |
|---:|---|
| Positive integer, e.g., `5` | Cache failed results for that many seconds |
| `0` | Do not cache failed results |
| Negative number, e.g., `-1` | Cache failed results forever |

Java SE 18 and current Java SE documentation specify a default negative TTL of **10 seconds**. Unless overridden by configuration, this is the documented default for this property.

Negative caching is helpful when a name does not exist or the resolver temporarily fails to return an address. However, if a hostname was just created or DNS was just fixed, an active negative entry can keep causing `UnknownHostException` until the cache window expires.

### 3.3. Distinguishing `0` from Negative Numbers

| Configuration | Consequence |
|---|---|
| `networkaddress.cache.ttl=0` | Do not retain successful results in the JVM positive cache |
| `networkaddress.cache.ttl=-1` | Retain successful results forever |
| `networkaddress.cache.negative.ttl=0` | Do not retain failed results in the JVM negative cache |
| `networkaddress.cache.negative.ttl=-1` | Retain failed results forever |

"No caching" refers only to the `InetAddress` cache. The OS resolver, recursive DNS resolver, proxy, or custom resolver provider may still cache results. A TTL of `0` does not guarantee every Java call sends a new DNS query over the network.

## 4. Java SE Default vs. JDK Vendor Default

Do not conflate these three documentation layers:

| Source | Question answered |
|---|---|
| Java SE API/Javadoc | Contract every Java SE implementation must follow |
| Java SE Networking Properties | Meaning, units, special values, and specification defaults |
| Vendor Core Libraries Guide | Specific defaults/settings published by a vendor for their JDK |

Comparison examples:

- Java SE 18 describes positive TTL as implementation-specific when no Security Manager is present; negative TTL defaults to 10 seconds.
- Current Java SE continues to describe positive TTL as implementation-specific and negative TTL as defaulting to 10 seconds.
- The Oracle JDK 25 Core Libraries Guide lists 30 seconds for positive TTL and 10 seconds for negative TTL.

API Javadoc describes the Java SE contract. A vendor's Core Libraries Guide may describe specific defaults for the JDK they distribute. The two documentation levels answer two different questions; consult the exact vendor/build documentation when you need the actual runtime default.

Some older documentation also describes an infinite positive cache branch when a Security Manager is installed. The Security Manager has been permanently disabled since JDK 24. Do not use that historical branch as configuration guidance for modern JDKs; when supporting legacy runtimes, consult the documentation for that exact runtime.

**Rule:** if Java SE documentation states "implementation-specific", check vendor documentation and runtime configuration. Never replace that phrase with a guessed number.

## 5. Identifying the JDK the Application Actually Uses

A machine may have multiple JDKs installed; terminals, IDEs, service wrappers, containers, and deployment scripts may invoke different executables.

### 5.1. Checking from the Terminal

On Windows:

```powershell
java -version
where.exe java
```

On Linux/macOS:

```sh
java -version
command -v java
```

`java -version` shows the version and usually includes vendor/build info. However, if the application is launched by an IDE, service manager, or container, check the actual launch configuration; the `java` command in your terminal may point to a different JDK.

### 5.2. Printing Info from Inside the Application Process

Create `RuntimeIdentity.java`:

```java
public class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("java.version          = " +
                System.getProperty("java.version"));
        System.out.println("java.runtime.version  = " +
                System.getProperty("java.runtime.version"));
        System.out.println("java.vendor           = " +
                System.getProperty("java.vendor"));
        System.out.println("java.vm.name          = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.version       = " +
                System.getProperty("java.vm.version"));
        System.out.println("java.home             = " +
                System.getProperty("java.home"));
        System.out.println("Runtime.version       = " +
                Runtime.version());
    }
}
```

Run using the application's actual launcher:

```text
java RuntimeIdentity.java
```

When recording TTLs for production diagnostics, also record the vendor, runtime version, VM version, and `java.home`. Recording only "Java 25" is often insufficient to reproduce behavior across builds or vendors.

## 6. Read Security Properties, Do Not Misread System Properties

Both TTLs belong to security policy. The following do **not** configure them:

```text
java -Dnetworkaddress.cache.ttl=30 MyApp
```

```java
System.setProperty("networkaddress.cache.ttl", "30");
```

`-D` sets a system property; `System.setProperty` mutates system properties. Neither replaces the Java Security Properties mechanism for these two TTLs.

### 6.1. Using `Security.getProperty`

Create `ShowAddressCacheProperties.java`:

```java
import java.security.Security;

public class ShowAddressCacheProperties {
    public static void main(String[] args) {
        print("networkaddress.cache.ttl");
        print("networkaddress.cache.negative.ttl");
    }

    private static void print(String key) {
        String value = Security.getProperty(key);
        System.out.printf("%s = %s%n", key,
                value == null ? "<not explicitly set>" : value);
    }
}
```

Run:

```text
java ShowAddressCacheProperties.java
```

`Security.getProperty` returns the security property value, or `null` if no property with that key exists in the active configuration. `null` **does not mean the TTL is 0** and does not prove caching is disabled. The JDK may apply an implementation default when the property is not explicitly set.

`Security.getProperty` reports the configured value, yet there is no general public API to directly ask "how many seconds does the current cache entry have left" or force every implementation to publish a numeric default.

### 6.2. Using JVM Diagnostic Options

On supporting JDKs, run:

```text
java -XshowSettings:security -version
```

Look for `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` in the security properties section. Depending on the JDK/build, the command may display more details than just the values you need; save the output alongside runtime identity.

`-XshowSettings` is a JVM diagnostic option, not a Java SE API for applications to query. If an implementation does not support this option, use `Security.getProperty` and vendor documentation.

### 6.3. Debugging Security Properties Loading

The JDK can print security property loading details via:

```text
java -Djava.security.debug=properties MyApp
```

This log is useful when you need to see which files were loaded and the final parsed values. It can be verbose and contain other security configuration details; enable it only in an appropriate diagnostic environment.

## 7. Identifying the Actual Configuration File

### 7.1. The Master File

On modern JDKs, the main security properties file is normally located at:

```text
$JAVA_HOME/conf/security/java.security
```

Inside the application, `java.home` is the starting point for locating the runtime directory. Check the exact file belonging to the runtime printed in section 5; do not edit the file of another JDK just because it is the terminal default.

Look for the two keys:

```properties
networkaddress.cache.ttl
networkaddress.cache.negative.ttl
```

If a key is not explicitly set, consult the defaults section in the exact vendor/build documentation. Do not treat a missing value as `0`.

### 7.2. Supplemental File via `java.security.properties`

You can create a separate file, e.g., `inetaddress-cache.properties`:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

Load the supplemental file at startup:

```text
java -Djava.security.properties=file:/absolute/path/inetaddress-cache.properties MyApp
```

On Windows, use a valid file URI, for example:

```text
java -Djava.security.properties=file:///C:/config/inetaddress-cache.properties MyApp
```

A single `=` loads the supplemental security properties file on top of the master configuration. The double `==` form replaces the entire master security properties file:

```text
java -Djava.security.properties==file:/absolute/path/custom-security.properties MyApp
```

Do not use the full-replacement form merely to set two TTLs if your custom file omits the remaining security settings required by the JDK. For standalone TTL overrides, a supplemental file with a single equals sign is generally easier to manage.

### 7.3. Can It Be Set with `Security.setProperty`?

`Security.setProperty(key, value)` is an API to set a security property in-process. However, `InetAddress`'s cache policy may already have been read when networking classes initialized. Changing it afterward may not alter the active behavior; the API does not necessarily throw an exception to indicate the change came too late.

Therefore:

1. Prefer file configuration before the JVM starts.
2. If calling `Security.setProperty` during bootstrap, do so before the first hostname lookup.
3. Do not mutate the TTL between requests expecting existing cache entries to be rewritten under the new policy.
4. When comparing two policies, launch two separate JVM processes with separate configurations.

## 8. `InetAddress` TTL Differs from DNS TTL

Do not equate the cache layers:

| TTL / cache | Controlled by | Scope |
|---|---|---|
| `networkaddress.cache.ttl` | JVM security properties | Successful result cache inside the Java process |
| `networkaddress.cache.negative.ttl` | JVM security properties | Failed lookup cache inside the Java process |
| DNS record TTL | DNS zone owner | Duration DNS resolvers are instructed to cache the record |
| OS/resolver cache | Operating system or resolver service | Machine-level or network-namespace cache |
| Proxy/client cache | HTTP client, proxy, or service mesh | That component's individual policy |

For example: authoritative DNS changes an address from `192.0.2.10` to `192.0.2.20`. If the JVM still holds a positive cache entry, the application may keep receiving the old address until the JVM cache expires. Conversely, if the JVM does not cache yet the OS resolver still holds stale data, a fresh lookup from Java can still receive the old address.

When a hostname is newly added to DNS, the JVM's negative cache can hold the previous failure for a while. `networkaddress.cache.negative.ttl=0` only disables negative caching in the JVM; it does not clear negative caches in recursive DNS resolvers or the OS.

## 9. How Does Caching Affect the Resolver Provider?

Starting in Java 18, `InetAddressResolverProvider` can supply a custom resolver. The `InetAddress` cache affects how often the resolver is invoked:

| Call | State | Can provider be called? |
|---|---|---|
| First hostname lookup, cache miss | No entry yet | Yes |
| Repeat lookup within positive TTL | Positive cache hit | No need to call again |
| Repeat lookup within negative TTL | Negative cache hit | No need to call again |
| Lookup after entry expiration | Needs refresh | May be called again |

If the provider logs or counts `lookupByName` invocations, that count may be lower than the number of times the application called `InetAddress.getByName` or `getAllByName`. Reverse lookups are cached as well; forward lookups are not the only ones affected.

## 10. Proper Testing and Diagnostics

### 10.1. Test Matrix

| Configuration | Scenario | What to observe |
|---|---|---|
| Positive TTL `0` | Resolve the same hostname repeatedly | JVM cache does not retain positive results across lookups |
| Positive TTL `30` | Repeat lookup within a 30-second window | Results can be served from the JVM positive cache |
| Negative TTL `0` | Repeated failed lookup of a test hostname | JVM cache does not retain negative results |
| Negative TTL `5` | Failed lookup then retry within 5 seconds | Error result can be served from the negative cache |

Each configuration should run in a fresh JVM process. Use fixture hostnames you control; avoid relying on public DNS or unstable specific IPs.

### 10.2. Timing Measurements Alone Do Not Prove Caching

A faster second call does not conclusively prove an `InetAddress` cache hit. OS caches, recursive DNS resolvers, custom resolver providers, JIT warm-up, and system load can also cause timing variations.

If you need to verify how often the resolver was invoked, use a test `InetAddressResolverProvider` with a counter and a dedicated fixture hostname. Compare the number of application calls to `InetAddress` with the number of `lookupByName` invocations actually executed; JVM caching can make the two counts differ.

### 10.3. No Public API to Arbitrarily Clear the `InetAddress` Cache

`InetAddress` provides no general public API to clear a specific cache entry. When you need a clean state, use a fresh JVM, configure before the first lookup, and control caches at the resolver/OS layers if required by the test.

Do not use reflection to modify private caches, and do not use internal flags such as `sun.net.inetaddr.ttl` or `sun.net.inetaddr.negative.ttl` in production configurations. They are not standard security properties that applications should rely on.

### 10.4. Checklist When Results Differ from Expectations

1. Verify the exact JDK vendor, version, and build running.
2. Read Security Properties, not only system properties.
3. Inspect the master `java.security` file and any supplemental file loaded via `java.security.properties`.
4. Confirm values are in seconds, and distinguish `0` from negative numbers.
5. Check whether the application performed a hostname lookup before configuration took effect.
6. Check OS, DNS resolver, or custom provider caches.
7. Use a fresh JVM to repeat the controlled scenario.

## 11. Choosing TTLs Based on Operational Needs

| Need | Consideration | Risks to evaluate |
|---|---|---|
| Stable endpoints, infrequent changes | Longer positive TTL | Stale addresses may be kept after an emergency change |
| Frequently changing endpoints | Finite, shorter positive TTL | Higher lookup rate and greater resolver dependency |
| Hostnames often created after app startup | Finite, short negative TTL | Avoids holding failures long after the name appears |
| Resolver prone to transient failures | Moderate negative TTL | Too short increases retry load; too long retains errors |
| Fast failover required | TTL aligned with SLA and multi-address retry strategy | TTL does not replace fallback connection logic |

There is no single optimal TTL set for all services. Balance endpoint update speed, resolver fault tolerance, DNS load, lookup cost, and the risk of using stale addresses.

## 12. Procedure for Reading the Contract for a Runtime

When taking over a Java application and needing to determine its effective TTLs, follow these steps in order:

1. **Identify the runtime:** collect `java.vendor`, `java.runtime.version`, `java.vm.version`, and `java.home` from the application process itself.
2. **Read security properties:** use `-XshowSettings:security` or `Security.getProperty`.
3. **Check files:** inspect `$JAVA_HOME/conf/security/java.security` and any supplemental file loaded via `java.security.properties`.
4. **Consult documentation:** read Java SE Networking Properties, then the Core Libraries Guide for the exact vendor/version.
5. **Interpret defaults:** if positive TTL is unset and Java SE states implementation-specific, do not guess; check vendor/build documentation.
6. **Test:** use a fixture hostname and a fresh JVM process to verify configured cache behavior.
7. **Record:** save runtime identity, both security property values, configuration source, and collection timestamp.

A diagnostic record might look like:

```text
Vendor:
Runtime version:
VM version:
java.home:
networkaddress.cache.ttl:
networkaddress.cache.negative.ttl:
Security properties source:
Collected at:
```

Do not write "Java's default TTL" without specifying the vendor/version and documentation source.

## 13. Self-Check Exercises

1. Why does Java SE not guarantee an identical positive TTL across all implementations?
2. What is the default negative TTL described in Java SE documentation?
3. Why can the Oracle JDK 25 guide list 30 seconds without making 30 seconds a contract for every JDK?
4. Does `Security.getProperty` returning `null` mean caching is disabled?
5. Why is `-Dnetworkaddress.cache.ttl=30` not the right configuration?
6. Which command lets you inspect the security properties of the launching runtime?
7. How do single equals (`=`) and double equals (`==`) differ in `java.security.properties`?
8. Why should you use a fresh JVM when comparing two TTLs?
9. Why should you avoid internal properties `sun.net.inetaddr.*` in modern application configurations?

**Completion criteria:** You can identify the exact runtime, read both Security Properties, explain defaults per Java SE/vendor documentation, configure via startup files, and prove behavior with a controlled test.

## 14. Authoritative References

- [Networking Properties — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/doc-files/net-properties.html): positive/negative TTL contract in the Java 18 baseline.
- [InetAddress — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): caching of successful and failed lookups in `InetAddress`.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): current contract, negative/0 values, and implementation-specific defaults.
- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): description of successful and failed lookup caching.
- [Core Libraries Developer Guide — Oracle JDK 25](https://docs.oracle.com/en/java/javase/25/core/java-core-libraries-developer-guide.pdf): Address Cache Properties table and Oracle JDK 25-specific defaults.
- [The Security Properties File — Java SE 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html): master file, supplemental file, and limits on modifying security properties once runtime is initialized.
- [The java Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-XshowSettings:security` syntax and settings categories.
- [The Security Manager Is Permanently Disabled — JDK 24](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): change in JDK 24, helping interpret historical notes in older documentation.
