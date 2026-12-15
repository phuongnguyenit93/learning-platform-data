# Direct Resolver Testing vs. Integration Testing via InetAddress: Two Scopes to Separate

## 1. Objective and the Distinction to Make

Since Java 18, **JEP 418 – Internet-Address Resolution SPI** has added `java.net.spi.InetAddressResolver` and `InetAddressResolverProvider`. This mechanism remains applicable on modern JDKs for testing hostname resolution without depending on public DNS.

Suppose a deterministic fixture dataset is defined as follows:

| Host Name | IPv4 | IPv6 |
| --- | --- | --- |
| `api.qa.invalid` | `192.0.2.10` | `2001:db8::10` |
| `db.qa.invalid` | `192.0.2.20` | None |
| `missing.qa.invalid` | None | None |

`.invalid` is a reserved domain; `192.0.2.0/24` and `2001:db8::/32` are IP ranges reserved for documentation. The IPs here serve mapping verification and **must not be used to prove successful TCP or HTTP connectivity**.

We need to answer **two separate questions**:

1. **Does the resolver itself satisfy its contract?** When passed `LookupPolicy.IPV6`, does it filter out IPv4? When requested with `IPV6_FIRST`, does it prioritize IPv6? When a name or IP is absent, does it throw `UnknownHostException`? Does reverse lookup return the right hostname?
2. **Did the JVM actually use that resolver from `InetAddress`?** Did `ServiceLoader` find the provider, was `get(Configuration)` called, and did `InetAddress.getAllByName` receive the expected result?

If you only test (1), a wrong `META-INF/services` path can still slip through. If you only test (2), you cannot explicitly force `LookupPolicy` or exercise `lookupByAddress(byte[])` directly.

### Diagram of the Two Test Paths

```text
DIRECT TESTING (contract)
Test -> FixedProvider.newResolverForTest()
     -> resolver.lookupByName(hostname, policy)
     -> resolver.lookupByAddress(ipBytes)
     -> assert data, ordering, exceptions

INTEGRATION TESTING (SPI)
Test -> InetAddress.getAllByName(hostname)
     -> InetAddress cache / resolution path
     -> ServiceLoader -> FixedProvider.get(configuration)
     -> resolver.lookupByName(hostname, JVM-selected policy)
     -> assert result and evidence that provider was installed
```

Caching can cause an `InetAddress` call to be served without calling the resolver again. The JVM-wide resolver is selected when the first name resolution occurs after VM startup completes; subsequent calls do not create a new provider.

## 2. Scope Comparison Table

| Question to Verify | Direct Call to `InetAddressResolver` | Call via `InetAddress` |
| --- | --- | --- |
| Is the hostname → IP mapping correct? | Yes | Yes |
| Explicitly pass `LookupPolicy.IPV4`, `IPV6`, and ordering? | **Yes** | **No**, JVM decides |
| Directly test `lookupByAddress(byte[])`? | **Yes** | Not directly |
| Verify `UnknownHostException`? | Yes | Yes |
| Detect missing/wrong `META-INF/services`? | No | **Yes** |
| Prove the JVM selected the custom provider? | No | **Yes** |
| Affected by `InetAddress` cache? | No in direct tests | Possibly |
| Requires a fresh JVM process when switching providers? | No | **Yes** |
| Purpose | Contract/unit test | SPI integration/smoke test |

**Principle:** Direct tests catch bugs in the resolver's algorithm and contract. Integration tests catch wiring, classpath/module-path, lifecycle, and `InetAddress` call-path issues. Both are needed when implementing a real resolver.

## 3. Fixture Provider: One Data Source, Two Ways to Test

The example files target **JDK 18 or later**, with no external libraries required:

```text
resolver-demo/
  src/demo/resolver/
    FixedProvider.java
    ResolverUnitCheck.java
    ResolverIntegrationCheck.java
  resources/META-INF/services/
    java.net.spi.InetAddressResolverProvider
```

Create `src/demo/resolver/FixedProvider.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class FixedProvider extends InetAddressResolverProvider {
    private static final String API = "api.qa.invalid";
    private static final String DB = "db.qa.invalid";

    private static final byte[] API_V4 = {(byte) 192, 0, 2, 10};
    private static final byte[] DB_V4 = {(byte) 192, 0, 2, 20};
    private static final byte[] API_V6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0x10
    };

    private static final AtomicInteger INSTALLATIONS = new AtomicInteger();

    // Public no-arg constructor per ServiceLoader rules.
    public FixedProvider() {}

    @Override
    public String name() {
        return "fixed-test-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        INSTALLATIONS.incrementAndGet();
        return newResolverForTest();
    }

    // Unit tests can obtain a fresh resolver without using ServiceLoader.
    public static InetAddressResolver newResolverForTest() {
        return new FixedResolver();
    }

    // Signal for integration tests: JVM called get(Configuration).
    public static int installations() {
        return INSTALLATIONS.get();
    }

    private static final class FixedResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            int flags = policy.characteristics();
            List<InetAddress> found = new ArrayList<>(2);

            if (API.equalsIgnoreCase(host)) {
                if ((flags & LookupPolicy.IPV4) != 0) {
                    found.add(InetAddress.getByAddress(API, API_V4));
                }
                if ((flags & LookupPolicy.IPV6) != 0) {
                    found.add(InetAddress.getByAddress(API, API_V6));
                }
            } else if (DB.equalsIgnoreCase(host)) {
                if ((flags & LookupPolicy.IPV4) != 0) {
                    found.add(InetAddress.getByAddress(DB, DB_V4));
                }
            }

            if (found.isEmpty()) {
                throw new UnknownHostException(host);
            }
            // Entries are added IPv4 first; reverse if IPv6 is preferred.
            if ((flags & LookupPolicy.IPV6_FIRST) != 0) {
                Collections.reverse(found);
            }
            return found.stream();
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            Objects.requireNonNull(address, "address");
            if (address.length != 4 && address.length != 16) {
                throw new IllegalArgumentException(
                        "IP must be 4 bytes (IPv4) or 16 bytes (IPv6)");
            }
            if (Arrays.equals(address, API_V4)
                    || Arrays.equals(address, API_V6)) {
                return API;
            }
            if (Arrays.equals(address, DB_V4)) {
                return DB;
            }
            throw new UnknownHostException("IP not present in fixture");
        }
    }
}
```

Key details:

- `newResolverForTest()` lets you directly test a fresh instance without installing it as the JVM-wide resolver.
- `get(Configuration)` is the integration point that `InetAddress` calls after locating the provider. The `INSTALLATIONS` counter serves as observable evidence.
- `InetAddress.getByAddress(host, bytes)` creates an IP value from bytes **without querying DNS**, avoiding nested name resolution inside the resolver.
- Do not forward hostnames absent from the fixture to `configuration.builtinResolver()`: falling back could make tests depend on the real network.
- When the policy accepts none of the available address families, `lookupByName` throws `UnknownHostException`; `lookupByAddress` rejects invalid byte lengths with `IllegalArgumentException`.

## 4. Direct Testing of the Resolver Contract

Create `src/demo/resolver/ResolverUnitCheck.java`:

```java
package demo.resolver;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;

public final class ResolverUnitCheck {
    @FunctionalInterface
    interface CheckedCall {
        void run() throws UnknownHostException;
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new AssertionError(reason);
        }
    }

    private static void expectUnknown(CheckedCall operation) {
        try {
            operation.run();
            throw new AssertionError("Must throw UnknownHostException");
        } catch (UnknownHostException expected) {
            // Expected.
        }
    }

    public static void main(String[] args) throws Exception {
        InetAddressResolver resolver = FixedProvider.newResolverForTest();

        // Branch 1: IPv4 only, also testing uppercase hostname.
        var onlyV4 = resolver.lookupByName(
                "API.QA.INVALID", LookupPolicy.of(LookupPolicy.IPV4)).toList();
        require(onlyV4.size() == 1, "Expected exactly one IP");
        require(onlyV4.get(0) instanceof Inet4Address, "Wrong IP family");
        require("192.0.2.10".equals(onlyV4.get(0).getHostAddress()),
                "Wrong IPv4 data");

        // Branch 2: request both IPv4/IPv6 while preferring IPv6.
        var both = resolver.lookupByName("api.qa.invalid", LookupPolicy.of(
                LookupPolicy.IPV4 | LookupPolicy.IPV6
                | LookupPolicy.IPV6_FIRST)).toList();
        require(both.size() == 2, "Expected exactly two addresses");
        require(both.get(0) instanceof Inet6Address, "IPv6 must come first");
        require(both.get(1) instanceof Inet4Address, "IPv4 must come second");

        // Branch 3: direct reverse lookup on IP bytes.
        require("api.qa.invalid".equals(
                resolver.lookupByAddress(new byte[] {(byte) 192, 0, 2, 10})),
                "Wrong reverse lookup result");

        // Branch 4: hostname not in fixture.
        var ipv4 = LookupPolicy.of(LookupPolicy.IPV4);
        expectUnknown(() -> resolver.lookupByName(
                "missing.qa.invalid", ipv4).toList());

        // Branch 5: IPv4-only hostname queried with IPv6 only.
        var ipv6 = LookupPolicy.of(LookupPolicy.IPV6);
        expectUnknown(() -> resolver.lookupByName(
                "db.qa.invalid", ipv6).toList());

        // Branch 6: no reverse record.
        expectUnknown(() -> resolver.lookupByAddress(
                new byte[] {(byte) 192, 0, 2, 99}));

        // Branch 7: invalid byte length.
        try {
            resolver.lookupByAddress(new byte[] {1, 2, 3});
            throw new AssertionError("Must throw IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // Expected.
        }

        require(FixedProvider.installations() == 0,
                "Unit test must not trigger SPI registration");
        System.out.println("PASS: direct resolver contract");
    }
}
```

This test thoroughly exercises both `lookupByName(String, LookupPolicy)` and `lookupByAddress(byte[])`. Because we pass `IPV4`, `IPV6`, and `IPV6_FIRST` flags directly, we do not have to guess which address policy the JVM will use.

Passing an invalid flag combination to `LookupPolicy.of` (neither `IPV4` nor `IPV6`, or both `IPV4_FIRST` and `IPV6_FIRST`) must throw `IllegalArgumentException`. However, that is the **contract of the JDK's `LookupPolicy` class**, so test it only when exploring the API or verifying application policy-building logic; there is no need to repeat it in every resolver unit test.

**What remains unproven:** The JVM might not know this provider exists if the service registration file is missing. A passing unit test does not prove that the real application uses the SPI.

## 5. Integration Testing via InetAddress

### 5.1. Declaring the Provider

In a classpath-based project, create the file:

```text
resources/META-INF/services/java.net.spi.InetAddressResolverProvider
```

Exact file contents:

```text
demo.resolver.FixedProvider
```

This is the class name loaded by `ServiceLoader`. The provider must be a concrete, public class with a no-arg constructor. When packaging as a **named module**, you can register it with `provides java.net.spi.InetAddressResolverProvider with demo.resolver.FixedProvider;` in `module-info.java`.

The JVM selects a single system-wide `InetAddressResolver` when name resolution first runs after startup completes. If no suitable provider is found, the JVM uses the built-in resolver; if multiple providers exist, discovery order is implementation-specific. Provide a single provider in integration suites.

### 5.2. Exercising the Application's Real Entry Point

Create `src/demo/resolver/ResolverIntegrationCheck.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public final class ResolverIntegrationCheck {
    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new AssertionError(reason);
        }
    }

    public static void main(String[] args) throws Exception {
        // Call path where the JDK selects the resolver via SPI.
        InetAddress[] actual = InetAddress.getAllByName("api.qa.invalid");

        // Confirm the JVM installed the custom provider.
        require(FixedProvider.installations() == 1,
                "FixedProvider was not installed by InetAddress");

        // Do not assume the JDK/test machine necessarily enables both IP families.
        require(actual.length >= 1 && actual.length <= 2,
                "Unexpected address count: " + actual.length);

        InetAddress expectedV4 = InetAddress.getByAddress(
                new byte[] {(byte) 192, 0, 2, 10});
        InetAddress expectedV6 = InetAddress.getByAddress(new byte[] {
                0x20, 0x01, 0x0d, (byte) 0xb8, 0, 0, 0, 0,
                0, 0, 0, 0, 0, 0, 0, 0x10
        });

        for (InetAddress ip : actual) {
            require(ip.equals(expectedV4) || ip.equals(expectedV6),
                    "IP outside fixture: " + ip.getHostAddress());
        }

        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError("Missing hostname must fail");
        } catch (UnknownHostException expected) {
            // Expected.
        }

        require(FixedProvider.installations() == 1,
                "Provider was unexpectedly reinstalled");
        System.out.println("PASS: InetAddress -> ServiceLoader -> provider");
        System.out.println("Resolved: " + Arrays.toString(actual));
    }
}
```

Two important points:

- `InetAddress.getAllByName` is the application's **real access path**. Obtaining a positive result for `api.qa.invalid` and verifying `installations() == 1` catches a missing service descriptor, wrong provider, or the JVM using a different resolver.
- `InetAddress` chooses its IPv4/IPv6 policy based on the environment and system properties. Therefore, the integration test checks that the returned IPs belong to the fixture, while the direct test in section 4 verifies the exact `IPV6_FIRST` ordering.

Do not use a single negative case alone as proof of the SPI: `missing.qa.invalid` might also fail on the default resolver. There must be a **positive** case where only the fixture can supply the expected result.

### 5.3. Running with PowerShell on Windows

From the `resolver-demo` directory, run in two separate Java processes. `out/unit` **does not** contain the service descriptor; `out/it` **does**.

```powershell
$javaFiles = @(
  "src/demo/resolver/FixedProvider.java",
  "src/demo/resolver/ResolverUnitCheck.java",
  "src/demo/resolver/ResolverIntegrationCheck.java"
)

New-Item -ItemType Directory -Force out/unit | Out-Null
javac --release 18 -d out/unit $javaFiles
java -cp out/unit demo.resolver.ResolverUnitCheck

New-Item -ItemType Directory -Force out/it/META-INF/services | Out-Null
javac --release 18 -d out/it $javaFiles
Copy-Item "resources/META-INF/services/java.net.spi.InetAddressResolverProvider" "out/it/META-INF/services/"
java -cp out/it demo.resolver.ResolverIntegrationCheck
```

Two messages should appear:

```text
PASS: direct resolver contract
PASS: InetAddress -> ServiceLoader -> provider
```

The integration test also prints `Resolved: [...]`; the number of IPv4/IPv6 entries may vary by JVM policy. `--release 18` restricts the API to Java 18 so the code compiles and runs on JDK 18 and newer. On Linux/macOS, use the equivalent `mkdir -p`, `cp`, and `java -cp` commands.

With Maven/Gradle, configure the equivalent two suites with separate classpaths/resources and a forked JVM for the SPI case. **Do not run integration tests in the same JVM where another provider is already installed** or with `-Djdk.net.hosts.file`, as that makes it unclear which resolution path is being measured.

## 6. Interpreting Results and Detecting Bugs Using the Matrix

| Bug to Catch | Unit/Contract | Integration |
| --- | :---: | :---: |
| `IPV6_FIRST` fails to reorder | ✅ | Not guaranteed |
| IPv6-only query still returns IPv4 | ✅ | Not guaranteed |
| `lookupByAddress` returns wrong name | ✅ | Not directly tested |
| Name outside fixture returns an IP | ✅ | ✅ |
| Missing `META-INF/services` | ❌ | ✅ |
| Misspelled provider class name in service file | ❌ | ✅ |
| JVM selects built-in or another provider | ❌ | ✅ |
| `InetAddress` cache hides a fresh lookup | No | Possibly |
| Real TCP/HTTP connection to target host succeeds | ❌ | ❌ |

Also run a **wiring failure verification case**: run `java -cp out/unit demo.resolver.ResolverIntegrationCheck`. Without the service descriptor, the integration test will fail, confirming that the assertions can actually detect an unregistered provider. `.invalid` names along with documentation addresses keep the tests independent of public DNS.

## 7. Critical Pitfalls

### 7.1. Assuming newResolverForTest() Takes Effect JVM-Wide

```java
var resolver = FixedProvider.newResolverForTest();
var result = resolver.lookupByName("api.qa.invalid",
        InetAddressResolver.LookupPolicy.of(
                InetAddressResolver.LookupPolicy.IPV4));
```

This is a **unit test**; no provider installation occurs. `InetAddress.getAllByName` still uses the JVM-wide resolver configured for the running application.

### 7.2. Using String IP Addresses to Verify the SPI

```java
InetAddress.getByName("192.0.2.10");
```

For an IP literal, `InetAddress` can parse the IP directly without running a hostname lookup. Use the fixture name `api.qa.invalid` for SPI tests. `InetAddress.getByAddress(host, bytes)` also only creates an object from existing bytes without verifying the mapping through the resolver.

### 7.3. Confusing getHostName() with an Actual Reverse Lookup

An `InetAddress` created via `getByAddress("api.qa.invalid", bytes)` already carries a hostname. `getHostName()` can return this value without calling `lookupByAddress`. `getCanonicalHostName()` has its own semantics, may perform additional confirmation steps, and is subject to caching; do not treat it as a substitute for directly testing `lookupByAddress(byte[])`.

If you want to test **integrated** reverse lookup, design a dedicated test with an address that has no pre-attached hostname, understand `InetAddress` forward/reverse verification behavior and caching, and then verify the path.

### 7.4. Expecting to Swap Providers Within the Same JVM

Once `InetAddress` has installed the JVM-wide resolver, editing the service file, changing the class loader, or modifying a configuration map does not force it to pick a new provider. Run each SPI variant in a separate JVM; do not rely on test execution order inside the same JUnit process.

### 7.5. Equating Lookup Count with getAllByName() Call Count

`InetAddress` caches both positive and negative results; TTL depends on JDK configuration. Two consecutive `getAllByName` calls may result in only a single `lookupByName` call. The `INSTALLATIONS` counter in the example measures **provider installations**, not hostname lookups. Testing caching requires a dedicated suite with well-defined TTL conditions set before JVM startup.

### 7.6. Unintentionally Falling Back to Public DNS

`InetAddressResolverProvider.Configuration.builtinResolver()` allows delegating queries to the default resolver. This is valid for production applications, but for DNS-independent test fixtures it introduces unintended dependencies. The example intentionally rejects hostnames outside the table with `UnknownHostException`.

## 8. CI Adoption Strategy

A project whose components call `InetAddress.getAllByName` should maintain two groups:

1. **Contract tests:** instantiate a fresh resolver per case; use a fixed hostname/IP table; cover IPv4, IPv6, ordering, exceptions, reverse lookup, and null/invalid byte lengths if those are part of the guaranteed contract.
2. **SPI integration tests:** launch a fresh JVM with the packaged service descriptor; include exactly one provider; assert at least one positive case, one negative case, an IP value within the fixture, and evidence that `provider.get` was called.

These cases verify **name resolution behavior specifically**. To test TCP, HTTPS, TLS, or routing, you need a running test server on loopback or a dedicated test network; the resolver returning the right address is not sufficient to prove those protocols work.

### Self-Check Questions

- Why does deleting `META-INF/services` not cause `ResolverUnitCheck` to fail?
- What enables `ResolverIntegrationCheck` to detect a missing provider even though querying `missing.qa.invalid` still throws `UnknownHostException`?
- Why should the `IPV6_FIRST` check live in a contract test?
- Why does a call to `getCanonicalHostName()` not automatically prove that `lookupByAddress` was called?
- When caching is active, what happens if a test assumes `lookupByName` runs exactly twice?

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418) – introduces the SPI in Java 18.
- [Javadoc InetAddressResolver (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html) – `lookupByName`, `lookupByAddress`, and exceptions.
- [Javadoc LookupPolicy (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html) – address-family flags, ordering, and policy validation.
- [Javadoc InetAddressResolverProvider (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html) – `ServiceLoader`, constructors, single JVM-wide resolver.
- [Javadoc InetAddress (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html) – name resolution, literal addresses, caching, and reverse lookup.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849) – domain names and IP ranges reserved for testing and documentation.
