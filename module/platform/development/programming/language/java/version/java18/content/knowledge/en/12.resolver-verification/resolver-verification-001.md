# Building a Deterministic Hostname and IP Mapping Table for Public-DNS-Independent Testing

## Learning Objectives

After this lesson, you will be able to:

1. Explain why hostname resolution results from real DNS make tests flaky.
2. Create a hostname → IP mapping table with fixed inputs and expected outputs.
3. Use `jdk.net.hosts.file` for simple tests; use `InetAddressResolverProvider` (JEP 418, since Java 18) when precise control over resolver behavior is required.
4. Verify forward lookups, reverse lookups, IPv4/IPv6, non-existent host cases, and the boundary between name resolution and network connectivity.
5. Organize each test in an isolated environment to avoid effects from the JVM-wide resolver and caching.

## 1. Why Is a Deterministic Resolution Table Needed?

`InetAddress.getByName(host)` and `InetAddress.getAllByName(host)` convert a host name into IP addresses. With the default resolver, results can depend on machine configuration, the operating system's hosts file, internal DNS, public DNS, record changes, network state, and caching. The exact same test may therefore pass on a development machine yet fail in CI or when offline.

Since **Java 18**, [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418) has provided a standard extension mechanism in `java.net.spi`: `InetAddressResolverProvider` creates an `InetAddressResolver` for the JVM to use instead of the built-in resolver. This API remains supported on modern JDKs. For tests that only need a hostname/IP table, the JDK also supports the `jdk.net.hosts.file` property to specify a dedicated hosts file for the Java process.

The goal is to test **name resolution behavior**, not to send traffic to a real host. Using `*.invalid` names (a reserved domain) and IP ranges reserved for documentation helps avoid confusing examples with live systems.

### Fixed Dataset Used Throughout

| Hostname | Expected IPv4 | Expected IPv6 | Purpose |
| --- | --- | --- | --- |
| `api.qa.invalid` | `192.0.2.10` | `2001:db8::10` | Has both address families; used to check `LookupPolicy` |
| `db.qa.invalid` | `192.0.2.20` | None | IPv4 only |
| `missing.qa.invalid` | None | None | Must throw `UnknownHostException` |

`192.0.2.0/24` is TEST-NET-1; `2001:db8::/32` is the IPv6 prefix reserved for documentation. **Do not use these addresses to test successful TCP/HTTP connections.** Connectivity tests require a running test server, typically on loopback or in an isolated test network environment.

The flow to control:

```text
Test code
  |
  +--> InetAddress.getAllByName("api.qa.invalid")
          |
          +--> JVM resolver
                  |
                  +--> fixture table -> [192.0.2.10, 2001:db8::10]
                  +--> unknown name -> UnknownHostException
```

## 2. Option A: Using a Private Hosts File for the JVM

When only static mappings need to be simulated, the `jdk.net.hosts.file` property is the most concise approach. It uses a file managed by the test without editing `/etc/hosts` or the Windows hosts file, and without installing a DNS server.

Create `fixture.hosts`:

```text
# Syntax: IPAddress hostname [alias ...]
192.0.2.10 api.qa.invalid
192.0.2.20 db.qa.invalid
```

The example above intentionally includes only IPv4 so test results remain comparable across environments. You can add the line `2001:db8::10 api.qa.invalid` when a test needs IPv6 and the environment is configured to support it.

Create `CheckHostsFile.java`:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class CheckHostsFile {
    public static void main(String[] args) throws Exception {
        InetAddress[] found = InetAddress.getAllByName("api.qa.invalid");
        if (found.length != 1
                || !"192.0.2.10".equals(found[0].getHostAddress())) {
            throw new AssertionError("Wrong IP for api.qa.invalid");
        }

        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError("Undeclared hostname must fail");
        } catch (UnknownHostException expected) {
            System.out.println("PASS: hostname outside fixture was not found");
        }

        System.out.println("PASS: deterministic IPv4 mapping");
    }
}
```

Compile with JDK 18 or later and run in a **new JVM process**, passing the absolute path to the fixture file:

```bash
javac CheckHostsFile.java
java -Djdk.net.hosts.file=/absolute/path/to/fixture.hosts CheckHostsFile
```

On PowerShell/Windows, replace the argument with the actual path, for example: `"-Djdk.net.hosts.file=C:\test-data\fixture.hosts"`. If the path contains spaces, enclose the entire `-D...` argument in quotation marks.

When `jdk.net.hosts.file` is set, name lookups by the built-in resolver use the specified file's contents; hostnames not present in the file fail instead of querying public DNS. If a non-existent file is specified, the JDK treats it as an empty file and lookups fail. This is useful for verifying intentional negative cases.

**Limitation:** A hosts file cannot express programmatic test rules, such as simulating individual `LookupPolicy` branches or recording how many times the resolver was called. When that level of control is needed, use the SPI in the next section.

## 3. Option B: Building a Fixture Resolver with the Java 18 SPI

### 3.1. API Contract to Remember

| API | Role |
| --- | --- |
| `InetAddressResolverProvider` | Service provider with a no-arg constructor; implements `name()` and `get(Configuration)`. |
| `InetAddressResolver.lookupByName(host, policy)` | Returns a `Stream<InetAddress>` of addresses matching the name and address-family/ordering policy, or throws `UnknownHostException` if none match. |
| `InetAddressResolver.lookupByAddress(byte[])` | Reverse IP → hostname lookup; handles IPv4 (4-byte) and IPv6 (16-byte) arrays and unmapped addresses. |
| `InetAddressResolver.LookupPolicy` | Provides `IPV4`, `IPV6`, `IPV4_FIRST`, `IPV6_FIRST` flags, accessed via `characteristics()`. |
| `InetAddress.getByAddress(host, bytes)` | Creates an address object from raw bytes **without DNS verification**; suitable for fixtures. |
| `ServiceLoader` | Loads providers declared in `META-INF/services` or `module-info.java`. |

For this lesson, the resolver **does not forward unknown names** to `Configuration.builtinResolver()`. Forwarding them would cause the test to continue depending on the host machine's DNS configuration.

### 3.2. Example Layout

```text
src/
  main/
    java/
      demo/net/FixedResolverProvider.java
      demo/net/ResolverCheck.java
    resources/
      META-INF/services/java.net.spi.InetAddressResolverProvider
```

File `src/main/java/demo/net/FixedResolverProvider.java`:

```java
package demo.net;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class FixedResolverProvider extends InetAddressResolverProvider {
    private static final String API = "api.qa.invalid";
    private static final String DB = "db.qa.invalid";

    private static final byte[] API_V4 = {(byte) 192, 0, 2, 10};
    private static final byte[] DB_V4 = {(byte) 192, 0, 2, 20};
    private static final byte[] API_V6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0x10
    };

    // ServiceLoader requires a public provider class and a no-arg constructor.
    public FixedResolverProvider() {}

    @Override
    public String name() {
        return "fixed-qa-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Intentionally do not fall back to real DNS.
        return fixture();
    }

    // Entry point for directly testing LookupPolicy cases.
    public static InetAddressResolver fixture() {
        return new FixedResolver();
    }

    private static final class FixedResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            int flags = policy.characteristics();
            List<InetAddress> addresses = new ArrayList<>(2);

            if (API.equalsIgnoreCase(host)) {
                if ((flags & LookupPolicy.IPV4) != 0) {
                    addresses.add(InetAddress.getByAddress(API, API_V4));
                }
                if ((flags & LookupPolicy.IPV6) != 0) {
                    addresses.add(InetAddress.getByAddress(API, API_V6));
                }
            } else if (DB.equalsIgnoreCase(host)) {
                if ((flags & LookupPolicy.IPV4) != 0) {
                    addresses.add(InetAddress.getByAddress(DB, DB_V4));
                }
            }

            // Do not return Stream.empty() for an unresolvable hostname.
            if (addresses.isEmpty()) {
                throw new UnknownHostException(host);
            }

            if ((flags & LookupPolicy.IPV6_FIRST) != 0) {
                addresses.sort((a, b) -> Integer.compare(
                        a.getAddress().length == 16 ? 0 : 1,
                        b.getAddress().length == 16 ? 0 : 1));
            }
            // If IPV4_FIRST or no order is specified:
            // the fixture already returns IPv4 first, then IPv6.
            return addresses.stream();
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            Objects.requireNonNull(address, "address");
            if (address.length != 4 && address.length != 16) {
                throw new IllegalArgumentException(
                        "IP address must be 4 or 16 bytes long");
            }

            if (Arrays.equals(address, API_V4)
                    || Arrays.equals(address, API_V6)) {
                return API;
            }
            if (Arrays.equals(address, DB_V4)) {
                return DB;
            }
            throw new UnknownHostException(Arrays.toString(address));
        }
    }
}
```

Intentional design choices in the code:

- `API_V4`, `DB_V4`, and `API_V6` store raw IP bytes directly; no name resolution calls occur during provider initialization.
- When a hostname matches but has no IP in the requested family (for example, `db.qa.invalid` with `IPV6`), the resolver throws `UnknownHostException`.
- `IPV6_FIRST` moves IPv6 to the front. With `IPV4_FIRST`, the order is already IPv4 first. When neither ordering flag is set, the contract permits system-defined ordering; this example deterministically puts IPv4 first.
- `lookupByAddress` returns the defined hostname and rejects addresses not present in the table.
- `get(Configuration)` creates a resolver without using `builtinResolver()`, preventing hostnames outside the table from accidentally going out to public DNS.

### 3.3. Registering the Provider with ServiceLoader

Create a file **with no file extension** at `src/main/resources/META-INF/services/java.net.spi.InetAddressResolverProvider`, containing a single line:

```text
demo.net.FixedResolverProvider
```

The service file name must be the fully qualified name of the SPI class; its contents must be the fully qualified name of the provider class. When packaged into a JAR for the classpath, this resource must reside inside the JAR at `META-INF/services/java.net.spi.InetAddressResolverProvider`. When using a named module, it can be registered via `provides java.net.spi.InetAddressResolverProvider with demo.net.FixedResolverProvider;` in `module-info.java`.

### 3.4. End-to-End Verification and IPv4/IPv6 Policy Program

File `src/main/java/demo/net/ResolverCheck.java`:

```java
package demo.net;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.util.Arrays;

public final class ResolverCheck {
    public static void main(String[] args) throws Exception {
        // Test the real path: InetAddress -> provider via ServiceLoader.
        InetAddress[] db = InetAddress.getAllByName("db.qa.invalid");
        if (db.length != 1
                || !"192.0.2.20".equals(db[0].getHostAddress())) {
            throw new AssertionError("Wrong mapping: " + Arrays.toString(db));
        }

        // Directly test the API contract to explicitly supply LookupPolicy.
        InetAddressResolver resolver = FixedResolverProvider.fixture();
        var policy = InetAddressResolver.LookupPolicy.of(
                InetAddressResolver.LookupPolicy.IPV4
                | InetAddressResolver.LookupPolicy.IPV6
                | InetAddressResolver.LookupPolicy.IPV6_FIRST);
        var addresses = resolver.lookupByName("api.qa.invalid", policy).toList();
        if (addresses.size() != 2
                || !(addresses.get(0) instanceof Inet6Address)
                || !(addresses.get(1) instanceof Inet4Address)) {
            throw new AssertionError("Wrong IPv4/IPv6 filtering or ordering");
        }

        // Reverse lookup: compare IP bytes rather than IPv6 string formatting.
        String reverse = resolver.lookupByAddress(
                new byte[] {(byte) 192, 0, 2, 10});
        if (!"api.qa.invalid".equals(reverse)) {
            throw new AssertionError("Wrong reverse lookup hostname");
        }

        // Unknown hostname: must reject, not fall back to public DNS.
        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError("Missing UnknownHostException");
        } catch (UnknownHostException expected) {
            // Expected outcome.
        }

        System.out.println("PASS: provider, IPv4/IPv6, reverse, unknown host");
    }
}
```

Example PowerShell commands run from the project directory (with JDK 18 or later):

```powershell
javac --release 18 -d out src/main/java/demo/net/FixedResolverProvider.java src/main/java/demo/net/ResolverCheck.java
New-Item -ItemType Directory -Force out/META-INF/services | Out-Null
Copy-Item src/main/resources/META-INF/services/java.net.spi.InetAddressResolverProvider out/META-INF/services/
java -cp out demo.net.ResolverCheck
```

On Bash/Linux/macOS, replace the directory-creation/copy steps with `mkdir -p out/META-INF/services` and `cp src/main/resources/META-INF/services/java.net.spi.InetAddressResolverProvider out/META-INF/services/`. With Maven/Gradle, `src/main/resources` resources are packaged onto the classpath according to the standard build configuration; you should still verify that the service file is present in the build output.

Expected output:

```text
PASS: provider, IPv4/IPv6, reverse, unknown host
```

Re-run in a fresh JVM whenever you need to change the fixture table or swap providers. Do not combine `jdk.net.hosts.file` with the custom provider in the same test case, to avoid ambiguity over which mechanism is being verified.

## 4. Recommended Test Matrix

| Scenario | Input | Outcome to Verify |
| --- | --- | --- |
| IPv4 forward lookup | `db.qa.invalid`, `IPV4` allowed | Only `192.0.2.20` |
| Dual-family forward lookup | `api.qa.invalid`, `IPV4 \| IPV6` | Exactly two addresses, no extras |
| IPv6-preferred | `api.qa.invalid`, `IPV4 \| IPV6 \| IPV6_FIRST` | IPv6 precedes IPv4 |
| IPv6 only | `db.qa.invalid`, `IPV6` | `UnknownHostException` |
| Valid reverse lookup | Bytes of `192.0.2.10` | `api.qa.invalid` |
| Missing reverse lookup | Bytes of `192.0.2.99` | `UnknownHostException` |
| Invalid IP byte length | 3-byte array | `IllegalArgumentException` |
| Hostname outside table | `missing.qa.invalid` | `UnknownHostException`, no fallback |
| Case sensitivity | `API.QA.INVALID` | Same mapping as `api.qa.invalid` |
| SPI integration check | `InetAddress.getAllByName("db.qa.invalid")` | Provider loaded via `ServiceLoader` |

Distinguish the two types of tests: calling `FixedResolverProvider.fixture().lookupByName(...)` directly tests the resolver's algorithm; calling `InetAddress.getAllByName(...)` additionally verifies that the JVM loaded the right provider. IPv4/IPv6 policies can be tested directly because `InetAddress.getAllByName` uses the JVM's own policy and does not accept `LookupPolicy` as a parameter.

## 5. Keeping Tests Stable in CI

**Caching:** `InetAddress` caches both positive and negative lookup results. Stale results can persist for some time depending on JDK configuration. Run each resolver configuration scenario in an independent JVM and keep the fixture table immutable for the duration of the run; do not rely on modifying the hosts file or mutating a map and re-querying within the same process.

**JVM Scope:** The SPI selects a single JVM-wide resolver upon the first lookup after startup completes. Swapping a `ClassLoader` mid-test does not guarantee replacing the active resolver. If multiple providers are present, discovery order is unspecified; test environments should deploy **a single provider**.

**Safe Initialization:** The provider's constructor and `get` method should be simple. Avoid calling `InetAddress.getByName(...)` while creating the provider, as it can trigger a lookup loop or initialization cycle. `InetAddress.getByAddress(host, bytes)` constructs values from known bytes without DNS.

**Testing the Right Layer:** `InetAddress.getByName("192.0.2.10")` receives an IP literal and does not perform a hostname lookup like `InetAddress.getByName("api.qa.invalid")`. When the goal is to test the resolver, use fixture hostnames. External `ping`/`nslookup` commands and separate browsers do not necessarily use the JVM's resolver SPI.

**Name Resolution ≠ Opening a Connection:** A valid `InetAddress` result only indicates that the map returned an IP. It does not prove that the target host is listening on a port, has valid TLS, or returns HTTP 200. For connectivity tests, run a real test server on loopback or in an isolated environment; do not connect to the TEST-NET addresses used in documentation.

**No External Environment Leakage:** Do not edit the OS hosts file or use public domain names that might point to someone else's service. Use `.invalid`, documentation IPs, a test-owned fixture table, and an isolated JVM process; names absent from the table must fail immediately.

## 6. Extension Exercise

Add the hostname `cache.qa.invalid` → `192.0.2.30` to both the data table and the resolver. Then:

1. Write a forward lookup test for `cache.qa.invalid`; vary letter casing to verify case-insensitive matching.
2. Write a reverse lookup test for bytes `{(byte) 192, 0, 2, 30}`.
3. Ensure an `IPV6` query for an IPv4-only hostname throws `UnknownHostException`.
4. Run the full test suite on a machine with no Internet access or in CI with public DNS blocked; resolution results must be identical to when online.
5. Try removing the `META-INF/services` file from the classpath in a fresh process: the integration test looking up `db.qa.invalid` will no longer be served by the fixture provider. This distinguishes an SPI registration error from a resolver logic bug.

**Completion Criteria:** Forward/reverse mapping results and missing-hostname errors are deterministic; tests do not query public DNS for declared names; at least one case confirms the integration path through `InetAddress`; and all scenarios run on JDK 18 or newer.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): SPI design introduced in Java 18.
- [Javadoc `InetAddressResolverProvider`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider loading and selection, resolver lifecycle.
- [Javadoc `InetAddressResolver` and `LookupPolicy`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): forward/reverse lookup contract; [`LookupPolicy` details](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [Java SE Core Libraries – Java Networking](https://docs.oracle.com/en/java/javase/25/core/java-networking.html): `jdk.net.hosts.file` and hosts file syntax for testing.
- [Javadoc `InetAddress`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): name resolution and caching.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849): domain names and IP ranges reserved for testing, examples, and documentation.
