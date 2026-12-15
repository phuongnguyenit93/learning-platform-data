# Designing Explicit Fallback via builtinResolver and Verifying No Recursion Loops Occur

## 1. Objective and Why Explicit Fallback Is Needed

Since Java 18, the **Internet-Address Resolution SPI** (JEP 418) has allowed applications to install an `InetAddressResolverProvider` to replace `InetAddress`'s system-wide resolver. Once a provider is installed, name resolution calls via `InetAddress` use the resolver returned by that provider, rather than automatically retrying the built-in resolver if the custom resolver throws `UnknownHostException`.

In practice, a custom resolver may manage only part of the namespace, such as test environment hostnames or internal services. All remaining hostnames need an explicit policy: block, fail, or **intentionally delegate** to the JDK's built-in resolver.

This lesson designs a fallback using `InetAddressResolverProvider.Configuration.builtinResolver()` and proves that the fallback path never loops back into the currently installed resolver. This technique remains supported on modern JDKs and does not depend on internal APIs, reflection, or tampering with `InetAddress`.

Objectives after this lesson:

- Distinguish **provider discovery**, **custom lookup**, and **delegation to the built-in resolver**.
- Obtain `builtinResolver()` from `Configuration` at the proper time inside `get(Configuration)` and pass that reference directly to the custom resolver.
- Build a routing table: fixture hostnames → handled locally; allowlisted hostnames → built-in resolver; other hostnames → rejected.
- Preserve `LookupPolicy` when delegating forward lookups; delegate reverse lookups by IP bytes according to contract.
- Test with a counting fake built-in resolver without needing public DNS, and add a guard that fails if the resolver is re-entered on the same thread.
- Distinguish fully deterministic unit tests from integration tests that depend on OS hostname configuration.

## 2. Contract of Configuration.builtinResolver()

`InetAddressResolverProvider.get(Configuration configuration)` is invoked by the JDK when installing a custom resolver. The configuration object provides:

| API | Meaning |
| --- | --- |
| `configuration.builtinResolver()` | Returns the JDK's built-in `InetAddressResolver` so the provider can delegate to it |
| `configuration.lookupLocalHostName()` | Reads the local machine name from system configuration; not a fallback resolver |

`Configuration` is a sealed interface provided by the JDK. This lesson **does not** create a fake `Configuration` implementation. Instead, we test the custom resolver's logic by passing a fake `InetAddressResolver` implementation via its constructor; only the integration test obtains the real `builtinResolver()` from the JDK.

Standard pattern:

```java
@Override
public InetAddressResolver get(Configuration configuration) {
    InetAddressResolver builtin =
            Objects.requireNonNull(configuration.builtinResolver());
    return new ExplicitFallbackResolver(builtin);
}
```

Then, inside the custom resolver:

```java
return builtin.lookupByName(host, lookupPolicy);
```

**Do not implement fallback by calling back into the `InetAddress` facade:**

```java
// ANTI-PATTERN — easily re-enters the custom resolver itself once installed.
return Arrays.stream(InetAddress.getAllByName(host));
```

Why: `InetAddress.getAllByName(host)` invokes the system-wide resolver, which after provider installation is the custom resolver itself. The custom resolver calling `InetAddress.getAllByName` again creates a cycle `custom → InetAddress → custom → ...`. The result can be `StackOverflowError`, thread starvation, or hard-to-diagnose failures. Call `builtin.lookupByName` directly on the reference supplied by the JDK.

Important note: `builtinResolver()` does **not** guarantee local-only or network-free lookups. The built-in resolver follows the OS name resolution configuration and may use DNS or another naming service. Therefore, the fallback allowlist policy must be decided by the application.

## 3. Routing Policy of the Example

This lesson uses a dedicated fixture and a small fallback allowlist:

| Input | Rule | Result |
| --- | --- | --- |
| `fixture.team.invalid` | Handled by custom resolver | IPv4 `192.0.2.54` |
| `localhost` | Permitted to delegate to `builtinResolver()` | Depends on host config; typically loopback |
| `missing.team.invalid` | Neither fixture nor allowlisted | `UnknownHostException`; does not query built-in |
| Reverse `192.0.2.54` | Handled by custom resolver | `fixture.team.invalid` |
| Reverse `127.0.0.1` and `::1` | Permitted to delegate to built-in | Hostname if built-in resolves one |
| Reverse other IPs | Fallback disallowed | `UnknownHostException` |

`.invalid` names and `192.0.2.0/24` addresses are for the example; they are not tied to real endpoints. This policy intentionally **does not** fall back for arbitrary unknown hostnames. If production requires open fallback, that is a separate business decision: it can leak internal hostnames to external DNS unexpectedly.

Routing diagram:

```mermaid
flowchart TD
  A["InetAddress calls ExplicitFallbackResolver"] --> B{"In fixture?"}
  B -- Yes --> C["Return fixed mapping"]
  B -- No --> D{"Fallback allowed?"}
  D -- No --> E["UnknownHostException"]
  D -- Yes --> F["builtinResolver.lookupByName / lookupByAddress"]
  F --> G["Result or UnknownHostException from built-in"]
```

In the example, a `ThreadLocal` guard detects when the same resolver is entered recursively on the same thread; it lets tests catch re-entry bugs **before** an infinite loop forms. This is an illustrative safeguard, not a substitute for proper delegation design.

## 4. Example Project Layout

```text
resolver-explicit-fallback/
  src/demo/fallback/
    ResolverProbe.java
    ExplicitFallbackResolver.java
    ExplicitFallbackProvider.java
    FallbackUnitCheck.java
    FallbackIntegrationCheck.java
  out/
    META-INF/services/
      java.net.spi.InetAddressResolverProvider
```

`FallbackUnitCheck` uses a fake built-in resolver to verify logic without DNS or the host OS. `FallbackIntegrationCheck` uses a provider discovered by `ServiceLoader` in a fresh JVM, then tests the custom, allowlist, and reverse-mapping paths.

The examples use public APIs available since Java 18, so they can be compiled with `javac --release 18` on JDKs supporting that release flag.

## 5. Source Code: Resolver Using Built-in Delegation

### 5.1. Shared Counters in the Test JVM

Create `src/demo/fallback/ResolverProbe.java`:

```java
package demo.fallback;

import java.util.concurrent.atomic.AtomicInteger;

final class ResolverProbe {
    static final AtomicInteger PROVIDER_CREATED = new AtomicInteger();
    static final AtomicInteger PROVIDER_GETS = new AtomicInteger();
    static final AtomicInteger CUSTOM_FORWARD = new AtomicInteger();
    static final AtomicInteger CUSTOM_REVERSE = new AtomicInteger();
    static final AtomicInteger BUILTIN_FORWARD = new AtomicInteger();
    static final AtomicInteger BUILTIN_REVERSE = new AtomicInteger();
    static final AtomicInteger REENTRY_BLOCKED = new AtomicInteger();

    // Used only for integration testing within the same JVM.
    static volatile ExplicitFallbackResolver installed;

    private ResolverProbe() {
    }
}
```

These counters illustrate call paths; they are not meaningful as production monitoring metrics and do not replace tracing in real applications.

### 5.2. Resolver with Allowlist and Re-entry Guard

Create `src/demo/fallback/ExplicitFallbackResolver.java`:

```java
package demo.fallback;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class ExplicitFallbackResolver implements InetAddressResolver {
    static final String FIXTURE_HOST = "fixture.team.invalid";
    static final byte[] FIXTURE_IP = {(byte) 192, 0, 2, 54};
    static final byte[] IPV4_LOOPBACK = {127, 0, 0, 1};
    static final byte[] IPV6_LOOPBACK = {
        0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 1
    };

    private final InetAddressResolver builtin;
    private final ThreadLocal<Boolean> inLookup =
            ThreadLocal.withInitial(() -> Boolean.FALSE);

    public ExplicitFallbackResolver(InetAddressResolver builtin) {
        this.builtin = Objects.requireNonNull(builtin, "builtin");
    }

    private void enter() {
        if (Boolean.TRUE.equals(inLookup.get())) {
            ResolverProbe.REENTRY_BLOCKED.incrementAndGet();
            throw new IllegalStateException(
                    "Recursive resolution on ExplicitFallbackResolver");
        }
        inLookup.set(Boolean.TRUE);
    }

    private void exit() {
        inLookup.remove();
    }

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");
        enter();
        try {
            if (FIXTURE_HOST.equalsIgnoreCase(host)) {
                ResolverProbe.CUSTOM_FORWARD.incrementAndGet();
                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            "Fixture only provides an IPv4 address");
                }

                // Do not call InetAddress.getAllByName: use known bytes.
                return Stream.of(InetAddress.getByAddress(host, FIXTURE_IP));
            }

            if ("localhost".equalsIgnoreCase(host)) {
                ResolverProbe.BUILTIN_FORWARD.incrementAndGet();

                // This reference came from Configuration.builtinResolver().
                // Materialize stream inside guard to catch re-entry immediately.
                try (Stream<InetAddress> addresses =
                             builtin.lookupByName(host, policy)) {
                    return addresses.toList().stream();
                }
            }

            // Do not send arbitrary unknown names out to unexpected DNS.
            throw new UnknownHostException(
                    "Fallback not allowed for hostname: " + host);
        } finally {
            exit();
        }
    }

    @Override
    public String lookupByAddress(byte[] address)
            throws UnknownHostException {
        Objects.requireNonNull(address, "address");
        if (address.length != 4 && address.length != 16) {
            throw new IllegalArgumentException(
                    "Address must have 4 or 16 bytes");
        }

        enter();
        try {
            if (Arrays.equals(address, FIXTURE_IP)) {
                ResolverProbe.CUSTOM_REVERSE.incrementAndGet();
                return FIXTURE_HOST;
            }

            if (Arrays.equals(address, IPV4_LOOPBACK)
                    || Arrays.equals(address, IPV6_LOOPBACK)) {
                ResolverProbe.BUILTIN_REVERSE.incrementAndGet();
                return builtin.lookupByAddress(address);
            }

            throw new UnknownHostException(
                    "Fallback not allowed for address: "
                    + Arrays.toString(address));
        } finally {
            exit();
        }
    }
}
```

Key points to note:

1. The resolver receives `builtin` via its constructor, **never looking up the built-in via `InetAddress.getByName`**.
2. Fixture forward lookup uses `InetAddress.getByAddress(host, byte[])`. That API only constructs an address from raw bytes without calling the system-wide resolver to verify the hostname, so no nested lookup occurs.
3. On forward fallback, pass the **exact `LookupPolicy` object** to the built-in so the address families and priority order requested by the caller are preserved.
4. `try (Stream<InetAddress> addresses = ...)` consumes the stream into a list inside the guard's scope, preventing lazy operations from running after the guard exits. For a small test, this is explicit and easy to verify; in production applications, weigh address counts and materialization overhead.
5. `ThreadLocal` detects re-entering the same instance **on the same thread**. It does not prove absolute safety across other multi-threaded provider patterns; the primary safeguard remains passing the right built-in reference.
6. Reverse fallback calls `builtin.lookupByAddress(address)` directly, without calling `InetAddress.getCanonicalHostName` inside the resolver.

### 5.3. Provider Obtaining the Built-in from Configuration

Create `src/demo/fallback/ExplicitFallbackProvider.java`:

```java
package demo.fallback;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Objects;

public final class ExplicitFallbackProvider extends InetAddressResolverProvider {
    public ExplicitFallbackProvider() {
        // Perform no DNS lookups in the constructor.
        ResolverProbe.PROVIDER_CREATED.incrementAndGet();
    }

    @Override
    public String name() {
        return "explicit-builtin-fallback";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");

        InetAddressResolver builtin =
                Objects.requireNonNull(
                        configuration.builtinResolver(),
                        "configuration.builtinResolver()");

        ResolverProbe.PROVIDER_GETS.incrementAndGet();
        ExplicitFallbackResolver result =
                new ExplicitFallbackResolver(builtin);
        ResolverProbe.installed = result;
        return result;
    }
}
```

Register the provider on the classpath with file:

```text
META-INF/services/java.net.spi.InetAddressResolverProvider
```

Exact contents:

```text
demo.fallback.ExplicitFallbackProvider
```

Do not trigger name resolution in the constructor, static initializer, or `get(Configuration)`. The provider Javadoc recommends keeping initialization simple to reduce deadlock and class-loading cycle risks. The JDK uses the system class loader for provider discovery, and selecting the first provider when multiple exist is implementation-specific; this test registers only one provider.

## 6. Deterministic Unit Test Without Real DNS

Create `src/demo/fallback/FallbackUnitCheck.java`. The fake built-in below **does not** implement the sealed `Configuration`; it only implements `InetAddressResolver`, which is the dependency passed through the constructor.

```java
package demo.fallback;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

public final class FallbackUnitCheck {
    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    @FunctionalInterface
    private interface CheckedAction {
        void run() throws UnknownHostException;
    }

    private static void expectUnknown(CheckedAction action) {
        try {
            action.run();
            throw new AssertionError("Must throw UnknownHostException");
        } catch (UnknownHostException expected) {
            // Matches contract.
        }
    }

    private static final class CountingBuiltin implements InetAddressResolver {
        int forwardCalls;
        int reverseCalls;
        String receivedHost;
        LookupPolicy receivedPolicy;
        byte[] receivedAddress;

        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy) throws UnknownHostException {
            forwardCalls++;
            receivedHost = host;
            receivedPolicy = policy;

            if (!"localhost".equals(host)
                    || (policy.characteristics() & LookupPolicy.IPV4) == 0) {
                throw new UnknownHostException(host);
            }

            return Stream.of(InetAddress.getByAddress(
                    host, ExplicitFallbackResolver.IPV4_LOOPBACK));
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            reverseCalls++;
            receivedAddress = address.clone();
            if (Arrays.equals(
                    address, ExplicitFallbackResolver.IPV4_LOOPBACK)) {
                return "localhost";
            }
            throw new UnknownHostException("No reverse mapping");
        }
    }

    // This fake intentionally loops requests back to the custom resolver to test the guard.
    private static final class ReenteringBuiltin implements InetAddressResolver {
        ExplicitFallbackResolver target;

        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy) throws UnknownHostException {
            return target.lookupByName(host, policy);
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            return target.lookupByAddress(address);
        }
    }

    public static void main(String[] args) throws Exception {
        LookupPolicy policy = LookupPolicy.of(LookupPolicy.IPV4);
        CountingBuiltin spy = new CountingBuiltin();
        ExplicitFallbackResolver resolver =
                new ExplicitFallbackResolver(spy);

        // A. Fixture host is handled locally; does not call built-in.
        List<InetAddress> fixture = resolver.lookupByName(
                ExplicitFallbackResolver.FIXTURE_HOST, policy).toList();
        require(fixture.size() == 1
                        && fixture.get(0) instanceof Inet4Address
                        && Arrays.equals(
                            fixture.get(0).getAddress(),
                            ExplicitFallbackResolver.FIXTURE_IP),
                "Wrong fixture IPv4");
        require(spy.forwardCalls == 0,
                "Fixture must not reach built-in");

        // B. Disallowed fallback name must be blocked.
        expectUnknown(() -> resolver.lookupByName(
                "missing.team.invalid", policy));
        require(spy.forwardCalls == 0,
                "Blocked hostname must not be sent to built-in");

        // C. Allowlisted name delegates exactly once, preserving policy.
        List<InetAddress> local =
                resolver.lookupByName("localhost", policy).toList();
        require(local.size() == 1
                        && Arrays.equals(local.get(0).getAddress(),
                                ExplicitFallbackResolver.IPV4_LOOPBACK),
                "Wrong fake fallback result");
        require(spy.forwardCalls == 1,
                "Must delegate once, with no circular lookup");
        require("localhost".equals(spy.receivedHost),
                "Wrong hostname passed to built-in");
        require(spy.receivedPolicy == policy,
                "Must preserve LookupPolicy instance");

        // D. Fixture reverse mapping is handled by custom resolver.
        require(ExplicitFallbackResolver.FIXTURE_HOST.equals(
                        resolver.lookupByAddress(
                                ExplicitFallbackResolver.FIXTURE_IP)),
                "Wrong fixture reverse mapping");
        require(spy.reverseCalls == 0,
                "Fixture reverse must not call built-in");

        // E. Loopback reverse fallback enters built-in exactly once.
        byte[] loopback = ExplicitFallbackResolver.IPV4_LOOPBACK.clone();
        require("localhost".equals(resolver.lookupByAddress(loopback)),
                "Wrong reverse fallback");
        require(spy.reverseCalls == 1
                        && Arrays.equals(spy.receivedAddress, loopback),
                "Reverse fallback did not pass exact address bytes");

        // F. Non-allowlisted IP does not go to built-in.
        expectUnknown(() -> resolver.lookupByAddress(
                new byte[] {(byte) 192, 0, 2, 55}));
        require(spy.reverseCalls == 1,
                "Blocked reverse must not be delegated");

        // G. Invalid length contract differs from missing hostname error.
        try {
            resolver.lookupByAddress(new byte[3]);
            throw new AssertionError("Length 3 must be rejected");
        } catch (IllegalArgumentException expected) {
            // SPI contract.
        }

        // H. Buggy fake intentionally re-enters same resolver: guard catches immediately.
        ReenteringBuiltin wrong = new ReenteringBuiltin();
        ExplicitFallbackResolver protectedResolver =
                new ExplicitFallbackResolver(wrong);
        wrong.target = protectedResolver;

        try {
            protectedResolver.lookupByName("localhost", policy);
            throw new AssertionError("Guard must detect recursion");
        } catch (IllegalStateException expected) {
            require(expected.getMessage().contains("Recursive"),
                    "Guard must clearly report re-entry error");
        }

        try {
            protectedResolver.lookupByAddress(
                    ExplicitFallbackResolver.IPV4_LOOPBACK);
            throw new AssertionError("Reverse guard must detect recursion");
        } catch (IllegalStateException expected) {
            require(expected.getMessage().contains("Recursive"),
                    "Reverse guard must clearly report re-entry error");
        }

        require(ResolverProbe.REENTRY_BLOCKED.get() == 2,
                "Both re-entry cases must be caught");

        // Guard was released in finally after the exception.
        require(protectedResolver.lookupByName(
                ExplicitFallbackResolver.FIXTURE_HOST, policy)
                .count() == 1,
                "Guard must not remain stuck in error state");

        System.out.println("PASS: custom fixture no delegation");
        System.out.println("PASS: denied hostname no delegation");
        System.out.println("PASS: explicit forward fallback once");
        System.out.println("PASS: LookupPolicy identity preserved");
        System.out.println("PASS: reverse fixture and loopback fallback");
        System.out.println("PASS: bad length rejected");
        System.out.println("PASS: forward and reverse recursion detected");
    }
}
```

**What is proven:** in the unit test, `CountingBuiltin` receives exactly one forward call and one reverse call from the allowlist. With the looping fake built-in, the guard throws `IllegalStateException` on the first re-entry instead of waiting for `StackOverflowError`. Both fake-backed tests avoid public DNS and do not depend on the OS hosts file.

**Limitation:** this guard tracks only the same thread. It is not a global dependency-graph checker across all threads. In production, avoiding circular dependencies altogether is the right solution; re-entry unit tests help catch a common class of bugs.

## 7. Integration Test with the JDK's Real builtinResolver()

Create `src/demo/fallback/FallbackIntegrationCheck.java`:

```java
package demo.fallback;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.List;

public final class FallbackIntegrationCheck {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        // Do not mix hosts-file testing with SPI provider testing.
        require(System.getProperty("jdk.net.hosts.file") == null,
                "Do not enable jdk.net.hosts.file in integration test");
        require(ResolverProbe.PROVIDER_GETS.get() == 0,
                "Provider already invoked before test");

        InetAddress[] fixed = InetAddress.getAllByName(
                ExplicitFallbackResolver.FIXTURE_HOST);
        require(fixed.length == 1
                        && Arrays.equals(fixed[0].getAddress(),
                                ExplicitFallbackResolver.FIXTURE_IP),
                "Custom mapping was not used");

        require(ResolverProbe.PROVIDER_CREATED.get() == 1,
                "Provider was not instantiated by ServiceLoader");
        require(ResolverProbe.PROVIDER_GETS.get() == 1,
                "Provider.get(Configuration) must be called once");
        require(ResolverProbe.CUSTOM_FORWARD.get() >= 1,
                "Custom resolver was not called");

        ExplicitFallbackResolver installed = ResolverProbe.installed;
        require(installed != null, "Resolver installed by provider is missing");

        // Hostname outside allowlist never delegates.
        int beforeForward = ResolverProbe.BUILTIN_FORWARD.get();
        try {
            InetAddress.getAllByName("missing.team.invalid");
            throw new AssertionError("Blocked hostname must throw");
        } catch (UnknownHostException expected) {
            // Blocked by custom resolver.
        }
        require(ResolverProbe.BUILTIN_FORWARD.get() == beforeForward,
                "Blocked hostname leaked to built-in");

        // Call installed resolver directly to avoid cache effects
        // or localhost special-casing inside the InetAddress facade.
        LookupPolicy ipv4 = LookupPolicy.of(LookupPolicy.IPV4);
        try {
            List<InetAddress> local =
                    installed.lookupByName("localhost", ipv4).toList();
            System.out.println("INFO: built-in localhost result count="
                    + local.size());
        } catch (UnknownHostException environmentSpecific) {
            System.out.println("INFO: built-in cannot resolve localhost: "
                    + environmentSpecific.getMessage());
        }

        require(ResolverProbe.BUILTIN_FORWARD.get() == beforeForward + 1,
                "Must attempt forward delegation exactly once");
        require(ResolverProbe.REENTRY_BLOCKED.get() == 0,
                "Real built-in must not call back into custom resolver");

        // Fixture reverse does not go to built-in.
        int beforeReverse = ResolverProbe.BUILTIN_REVERSE.get();
        String host = installed.lookupByAddress(
                ExplicitFallbackResolver.FIXTURE_IP.clone());
        require(ExplicitFallbackResolver.FIXTURE_HOST.equals(host),
                "Wrong custom reverse mapping");
        require(ResolverProbe.BUILTIN_REVERSE.get() == beforeReverse,
                "Fixture reverse must not delegate");

        // Loopback reverse is permitted; actual name depends on OS config.
        try {
            String local = installed.lookupByAddress(
                    ExplicitFallbackResolver.IPV4_LOOPBACK.clone());
            System.out.println("INFO: built-in reverse result=" + local);
        } catch (UnknownHostException environmentSpecific) {
            System.out.println("INFO: no reverse hostname for loopback: "
                    + environmentSpecific.getMessage());
        }

        require(ResolverProbe.BUILTIN_REVERSE.get() == beforeReverse + 1,
                "Must attempt reverse delegation exactly once");
        require(ResolverProbe.REENTRY_BLOCKED.get() == 0,
                "No recursive delegation allowed");
        require(ResolverProbe.PROVIDER_GETS.get() == 1,
                "Delegation must not reinstall provider");

        System.out.println("PASS: provider installed from ServiceLoader");
        System.out.println("PASS: fixture mapping stays in custom resolver");
        System.out.println("PASS: denied host never reaches built-in");
        System.out.println("PASS: explicit built-in forward/reverse delegation");
        System.out.println("PASS: no recursion in integration");
    }
}
```

The test cleanly separates **two layers of evidence**. Calling `InetAddress.getAllByName("fixture.team.invalid")` verifies the JDK installed the provider and handled the custom fixture. Next, the test grabs the resolver reference returned by the provider and directly calls `lookupByName("localhost", policy)` and `lookupByAddress(loopbackBytes)` to exercise the built-in branch **without facade caching interference**.

The address and hostname returned by the built-in depend on each machine's naming service. The test requires only that the delegation branch is entered once without re-entry, while printing the actual mapping for observation. The unit test in section 6 is what deterministically verifies returned values and forwarded arguments.

If `localhost` cannot be resolved under the OS configuration, the integration test prints `INFO` rather than querying public DNS. That is not a delegation logic bug; applying retry policies in production warrants a separate test.

## 8. Compiling and Running on JDK 18+

From the `resolver-explicit-fallback` directory, create output directories and compile the five files using public APIs.

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path "out/META-INF/services" | Out-Null

javac --release 18 -d out src/demo/fallback/ResolverProbe.java src/demo/fallback/ExplicitFallbackResolver.java src/demo/fallback/ExplicitFallbackProvider.java src/demo/fallback/FallbackUnitCheck.java src/demo/fallback/FallbackIntegrationCheck.java

$descriptor = "out/META-INF/services/java.net.spi.InetAddressResolverProvider"
[System.IO.File]::WriteAllText(
  $descriptor,
  "demo.fallback.ExplicitFallbackProvider" + [Environment]::NewLine,
  [System.Text.UTF8Encoding]::new($false)
)

# Each java command starts an independent JVM.
java -Djava.net.preferIPv4Stack=true -cp out demo.fallback.FallbackUnitCheck
java -Djava.net.preferIPv4Stack=true -cp out demo.fallback.FallbackIntegrationCheck
```

### Bash / Linux / macOS

```bash
mkdir -p out/META-INF/services
javac --release 18 -d out \
  src/demo/fallback/ResolverProbe.java \
  src/demo/fallback/ExplicitFallbackResolver.java \
  src/demo/fallback/ExplicitFallbackProvider.java \
  src/demo/fallback/FallbackUnitCheck.java \
  src/demo/fallback/FallbackIntegrationCheck.java

printf '%s\n' 'demo.fallback.ExplicitFallbackProvider' \
  > out/META-INF/services/java.net.spi.InetAddressResolverProvider

java -Djava.net.preferIPv4Stack=true -cp out demo.fallback.FallbackUnitCheck
java -Djava.net.preferIPv4Stack=true -cp out demo.fallback.FallbackIntegrationCheck
```

The service configuration file must be named `META-INF/services/java.net.spi.InetAddressResolverProvider` and contain the exact provider class name. In Windows PowerShell 5.1, `Set-Content -Encoding UTF8` can emit a UTF-8 BOM; the example uses `UTF8Encoding(false)` to write a BOM-free descriptor.

Running in two fresh JVMs ensures static counters from the unit test do not interfere with the integration test. Do not add other provider JARs to the classpath when assuming only one provider will be discovered.

**Do not enable `-Djdk.net.hosts.file=...` in this integration test.** According to the Java Networking documentation, when this property is set, `InetAddress` resolves name mappings from the specified hosts file **instead of the system-wide resolver**, so the provider test no longer measures what it is supposed to verify. To test a static hosts file, use a separate suite and do not mix it with the SPI suite.

### Expected Output

Unit test:

```text
PASS: custom fixture no delegation
PASS: denied hostname no delegation
PASS: explicit forward fallback once
PASS: LookupPolicy identity preserved
PASS: reverse fixture and loopback fallback
PASS: bad length rejected
PASS: forward and reverse recursion detected
```

Integration test:

```text
INFO: built-in localhost result count=...
INFO: built-in reverse result=...
PASS: provider installed from ServiceLoader
PASS: fixture mapping stays in custom resolver
PASS: denied host never reaches built-in
PASS: explicit built-in forward/reverse delegation
PASS: no recursion in integration
```

`INFO` lines may instead display an `UnknownHostException` message depending on the machine. The `PASS` lines do not depend on which hostname the built-in returns; they verify only call paths and the guard. The unit test uses no public DNS; the integration test may consult the underlying naming service for `localhost`.

## 9. Common Fallback Design Pitfalls

### 9.1. Calling the InetAddress Facade to Fall Back

```java
// Wrong: once the custom resolver is installed, this calls back into itself.
return Arrays.stream(InetAddress.getAllByName(host));
```

Keep the `configuration.builtinResolver()` reference obtained in `get(Configuration)` and call `builtin.lookupByName(host, policy)`. No public API requires looking up the built-in resolver again via `InetAddress.getAllByName`.

### 9.2. Triggering DNS in the Provider Constructor or get(Configuration)

```java
// Wrong purpose: can trigger a lookup while the provider is still being installed.
InetAddress.getByName("service.example");
```

Before the system-wide resolver finishes installing, re-entrant operations can collide with bootstrap or class-loading state. Keep the constructor and `get(Configuration)` minimal; simply capture `builtinResolver()` and construct the custom resolver without performing name resolution.

### 9.3. Catching Every UnknownHostException and Automatically Falling Back

If you write:

```java
try {
    return resolveFixture(host, policy);
} catch (UnknownHostException ignored) {
    return builtin.lookupByName(host, policy);
}
```

every hostname outside the fixture — including hostnames that ought to be blocked — can leak to OS DNS. This lesson uses an **allowlist** instead to distinguish "no mapping" from "permitted to use the system naming service." In production, policies should rely on trusted domains or zones rather than overly broad wildcards.

### 9.4. Altering the Policy When Delegating to the Built-in

`LookupPolicy` encodes both IPv4/IPv6 families and priority ordering. Do not arbitrarily rewrite the policy to IPv4-only or alter its ordering unless your architecture has an explicit, tested rule for doing so. The fake built-in test verifies that the exact same policy object is forwarded to the delegate.

### 9.5. Confusing IP Literals and Reverse Lookups

`InetAddress.getByName("192.0.2.54")` handles an IP literal directly and is not a forward resolver test. `InetAddress.getByAddress(byte[])` creates an object from IP bytes without performing a reverse lookup. To test the reverse path through the facade, call `getCanonicalHostName()` on an object created from raw bytes; this lesson's unit test calls `lookupByAddress` directly to avoid caching and OS hostname differences.

### 9.6. Assuming the Guard Makes All Recursion Impossible

`ThreadLocal` prevents re-entering the same instance on the **same thread**. It does not protect against call cycles across multiple threads, executors, or indirect callbacks. The crucial safeguard is **never creating a backward dependency onto the `InetAddress` facade** from inside the custom resolver. With multi-layer proxies, add tracing/correlation IDs and deliberate interaction tests.

### 9.7. Confusing Discovery Errors with Lookup Errors

If `get(Configuration)` throws an exception or the provider fails to load properly, that is a **resolver installation** failure. If built-in fallback `lookupByName` throws `UnknownHostException`, that is a **hostname resolution** failure. Catching all exceptions indiscriminately and invoking another resolver masks the true cause and risks creating loops.

## 10. Checklist and Extension Exercises

- [ ] Provider obtains `configuration.builtinResolver()` inside `get(Configuration)`.
- [ ] Custom resolver receives the built-in reference through its constructor.
- [ ] Provider performs no DNS lookups in its constructor or `get(Configuration)`.
- [ ] Fixture forward/reverse lookups are handled in the custom resolver without calling built-in.
- [ ] Only `localhost` and loopback addresses fall back in the example.
- [ ] Blocked hostnames and IPs throw `UnknownHostException` without delegating.
- [ ] Forward fallback preserves the caller's `LookupPolicy`.
- [ ] Reverse fallback passes the exact address bytes to the built-in.
- [ ] Fake built-in counts exactly one forward call and one reverse call.
- [ ] Test intentionally triggers a cycle and receives `IllegalStateException` from the guard.
- [ ] Integration test proves the provider was created by `ServiceLoader` and not reinstalled by fallback.
- [ ] Integration test requires no public DNS server and does not depend on the hostname returned by built-in.
- [ ] `jdk.net.hosts.file` is not configured in the same SPI test suite.

**Exercise 1:** Open the allowlist to a dummy internal hostname, using a fake built-in instead of real DNS. Write assertions verifying that non-allowlisted names never delegate and that `UnknownHostException` from the fake built-in propagates to the caller.

**Exercise 2:** Convert the fixture to dual-stack and add `IPV4_FIRST` and `IPV6_FIRST` policies. Prove the policy is forwarded intact during fallback; the fixture itself must filter and sort IPs according to the policy it receives.

**Exercise 3:** Remove the guard in a separate copy of the resolver unit test, then simulate a dependency cycle using a fake built-in with a self-limiting depth counter. Analyze why calling `InetAddress` from inside a custom resolver is an unsafe design, without trying to trigger a real `StackOverflowError` in CI.

**Completion Criteria:** You have a custom resolver with explicit fallback via `Configuration.builtinResolver()`, govern fallback scope with an allowlist, verify forwarded arguments and delegation counts in a fully offline test, prove no loops exist on the real built-in path, and separate OS-dependent outputs from Java's general contract.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces resolver customization in Java 18.
- [InetAddressResolverProvider.Configuration – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html): `builtinResolver()` and `lookupLocalHostName()`.
- [InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): discovery, resolver installation, and guidance on avoiding class-loading cycles.
- [InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByName`, `lookupByAddress`, and `LookupPolicy`.
- [InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): facade, caching, IP literals, and name resolution mechanics.
- [Java Networking – Java SE 25](https://docs.oracle.com/en/java/javase/25/core/java-networking.html): `jdk.net.hosts.file` and using a hosts file instead of the system-wide resolver.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) and [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): `.invalid` domain and TEST-NET IPv4 addresses.
