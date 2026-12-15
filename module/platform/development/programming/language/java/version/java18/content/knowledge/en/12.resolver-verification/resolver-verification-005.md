# Verifying That the Service File Is Actually in the JAR and the Provider Is Visible via the System Class Loader

## 1. Three Things to Verify

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, `InetAddress` can still use a custom resolver provided by a subclass of `InetAddressResolverProvider`.

For `InetAddress` to use a provider, merely compiling the class is not enough. For a JAR on the classpath, you must verify:

1. The JAR contains the right provider class and service descriptor.
2. The descriptor has the exact name, valid UTF-8 contents, and is located under `META-INF/services` at the root of the JAR.
3. Both the descriptor and the provider class are visible via the **system class loader**, because `InetAddress` uses this loader to locate `InetAddressResolverProvider`.
4. After discovery, `InetAddress` actually calls `get(Configuration)` to install the resolver and route queries into it.

```text
Provider source + service descriptor
               |
               v
       javac + JAR packaging
               |
               v
     jar --list --file provider.jar
       |                       |
       v                       v
Has service entry?       Has provider.class?
       |                       |
       +-----------+-----------+
                   |
                   v
  SystemClassLoader.getResources(serviceName)
                   |
                   v
 Read descriptor from URL inside JAR
                   |
                   v
 ServiceLoader.load(service, systemLoader).stream()
                   |
                   v
  Provider.type() / Class.forName(..., false, loader)
                   |
                   v
        InetAddress.getAllByName(host)
                   |
                   v
   Was provider.get(Configuration) called?
```

Each step yields different evidence. `jar --list` confirms entry names; `getResources` confirms the resource is visible through the system class loader; `ServiceLoader.Provider.type()` confirms the provider type can be discovered without instantiating it; and the signal from `get(Configuration)` confirms `InetAddress` actually installed the resolver returned by the provider.

## 2. Standard Classpath JAR Layout

The example uses a standalone provider JAR and a verification program outside the JAR:

```text
resolver-jar-check/
  src/
    provider/demo/resolver/JarResolverProvider.java
    check/demo/check/ProviderVisibilityCheck.java
  build/
    provider-classes/
      demo/resolver/JarResolverProvider.class
      META-INF/services/
        java.net.spi.InetAddressResolverProvider
    resolver-provider.jar
    check-classes/
      demo/check/ProviderVisibilityCheck.class
```

At minimum, the JAR must contain two entries:

```text
demo/resolver/JarResolverProvider.class
META-INF/services/java.net.spi.InetAddressResolverProvider
```

The descriptor name is composed of the fixed prefix `META-INF/services/` and the fully qualified service name: `java.net.spi.InetAddressResolverProvider`. The descriptor contents are the fully qualified binary name of the provider class, one provider per line:

```text
demo.resolver.JarResolverProvider
```

Do not append a `.txt` extension. Do not place the descriptor in the source directory and forget to copy it to the output before packaging. A JAR with provider bytecode but missing the service descriptor entry cannot be discovered by `ServiceLoader` under the classpath mechanism.

### Descriptor Content Rules

According to the `ServiceLoader` Javadoc:

- Provider configuration files on the classpath are **UTF-8** encoded.
- Each line is the fully qualified binary name of a provider.
- Leading/trailing spaces and tabs, as well as blank lines, are ignored.
- `#` begins a comment; the rest of the line is ignored.
- Duplicate provider names are ignored.
- The provider class may reside in the same JAR as the descriptor or in another JAR, but it must be visible from the initial class loader used to locate the descriptor.

Valid example:

```text
# Resolver used in integration tests
demo.resolver.JarResolverProvider
```

This test registers only one provider to prevent `InetAddress` from selecting another provider. When multiple providers are present, discovery order is implementation-dependent; do not rely on JAR order on the classpath as a portable contract.

## 3. Minimal Provider with Installation Signals

Create `src/provider/demo/resolver/JarResolverProvider.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class JarResolverProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.jarresolver.";
    private static final String HOST = "jar.qa.invalid";
    private static final byte[] ADDRESS = {(byte) 192, 0, 2, 55};

    private static final AtomicInteger GET_COUNT = new AtomicInteger();
    private static final AtomicInteger LOOKUP_COUNT = new AtomicInteger();

    static {
        System.setProperty(PREFIX + "initialized", "true");
    }

    public JarResolverProvider() {
        System.setProperty(PREFIX + "constructor", "true");
    }

    @Override
    public String name() {
        return "jar-classpath-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        System.setProperty(PREFIX + "get.count",
                Integer.toString(GET_COUNT.incrementAndGet()));
        return new JarResolver();
    }

    private static final class JarResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            System.setProperty(PREFIX + "lookup.count",
                    Integer.toString(LOOKUP_COUNT.incrementAndGet()));

            boolean ipv4Allowed =
                    (policy.characteristics() & LookupPolicy.IPV4) != 0;
            if (!HOST.equalsIgnoreCase(host) || !ipv4Allowed) {
                throw new UnknownHostException(host);
            }

            return Stream.of(InetAddress.getByAddress(HOST, ADDRESS));
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            Objects.requireNonNull(address, "address");
            if (address.length != 4 && address.length != 16) {
                throw new IllegalArgumentException("IP requires 4 or 16 bytes");
            }
            if (Arrays.equals(address, ADDRESS)) {
                return HOST;
            }
            throw new UnknownHostException("IP not present in fixture");
        }
    }
}
```

Hostname `jar.qa.invalid` and IP `192.0.2.55` are documentation/testing fixtures. Do not use TEST-NET addresses to verify TCP, HTTP, or real server reachability.

Signals in the provider:

- `initialized=true` proves only that the class was initialized.
- `constructor=true` proves the provider was instantiated.
- `get.count=1` proves `InetAddress` called `get(Configuration)` and received the resolver.
- `lookup.count=1` proves the resolver received the hostname query.

The properties are a test-only observation channel within a dedicated JVM. Do not use system properties as production metrics. The provider intentionally does not fall back to `configuration.builtinResolver()` so hostnames outside the fixture do not go out to public DNS.
## 4. Packaging the Provider JAR on Windows PowerShell

From the `resolver-jar-check` directory, create build directories and compile the provider:

```powershell
New-Item -ItemType Directory -Force -Path `
  "build/provider-classes", `
  "build/check-classes" | Out-Null

javac --release 18 -d build/provider-classes `
  src/provider/demo/resolver/JarResolverProvider.java

New-Item -ItemType Directory -Force -Path `
  "build/provider-classes/META-INF/services" | Out-Null
```

Create the service descriptor as UTF-8 **without BOM**. This deserves special attention in Windows PowerShell 5.1, where `Set-Content -Encoding UTF8` can write a BOM:

```powershell
$serviceFile = "build/provider-classes/META-INF/services/java.net.spi.InetAddressResolverProvider"
$serviceText = "demo.resolver.JarResolverProvider" + [Environment]::NewLine
[System.IO.File]::WriteAllText(
  $serviceFile,
  $serviceText,
  [System.Text.UTF8Encoding]::new($false)
)
```

Create the JAR from the output directory:

```powershell
jar --create --file build/resolver-provider.jar -C build/provider-classes .
```

`-C build/provider-classes .` places the contents of the build directory at the **root of the JAR**. Introducing an extra parent folder accidentally would make the entry `build/provider-classes/META-INF/services/...`, and `ServiceLoader` would fail to find it.

## 5. Inspecting JAR Contents Before Running

List entries:

```powershell
$entries = jar --list --file build/resolver-provider.jar
$entries
```

Verify the exact two required entries:

```powershell
$serviceEntry = "META-INF/services/java.net.spi.InetAddressResolverProvider"
$providerEntry = "demo/resolver/JarResolverProvider.class"

if ($entries -notcontains $serviceEntry) {
  throw "JAR is missing service descriptor: $serviceEntry"
}

if ($entries -notcontains $providerEntry) {
  throw "JAR is missing provider class: $providerEntry"
}

Write-Output "PASS: JAR has descriptor and provider class"
```

On Bash:

```bash
jar --list --file build/resolver-provider.jar
jar --list --file build/resolver-provider.jar | grep -F 'META-INF/services/java.net.spi.InetAddressResolverProvider'
jar --list --file build/resolver-provider.jar | grep -F 'demo/resolver/JarResolverProvider.class'
```

`jar --list` only verifies entry names. It does not prove the descriptor has valid content, the class can be loaded, or the system class loader sees the JAR. Therefore, further checks from a Java program running with the real classpath are required.

## 6. Distinguishing the System Class Loader from the Thread Context Class Loader

For `InetAddress`'s resolver, the `InetAddressResolverProvider` Javadoc specifies that providers are located via `ServiceLoader` using the **system class loader**. When verifying provider visibility, specify the loader explicitly:

```java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();

ServiceLoader<InetAddressResolverProvider> services =
        ServiceLoader.load(InetAddressResolverProvider.class, systemLoader);
```

Do not use the default `ServiceLoader.load(InetAddressResolverProvider.class)` as a substitute for this check. The overload without a loader parameter uses the thread context class loader (TCCL); the TCCL may be a child loader set on the thread by an application server, plugin framework, or test runner. A provider visible from the TCCL is not guaranteed to be visible from the system class loader.

| Component | Meaning |
| --- | --- |
| System class loader | Loader used by `InetAddress` to discover resolver providers |
| Thread context class loader | Per-thread contextual loader; commonly used by `ServiceLoader.load(service)` |
| Custom/child class loader | Loader specific to a plugin or framework; does not automatically become `InetAddress`'s loader |

A JAR on a child loader that is absent from the system classpath might be visible to plugin code yet invisible to `InetAddress`. For a resolver provider to be found in the standard classpath model, add the JAR to the classpath at JVM launch.
## 7. Checking Resources and Provider Types with the System Class Loader

Create `src/check/demo/check/ProviderVisibilityCheck.java`. The program performs three steps before calling `InetAddress`:

1. Uses `systemLoader.getResources(...)` to list **all** service descriptors visible to the system class loader.
2. Reads each descriptor as UTF-8 and confirms it contains the provider name being checked; a URL with the `jar` protocol proves the resource comes from a JAR.
3. Uses `ServiceLoader.Provider.type()` and `Class.forName(name, false, systemLoader)` to confirm the provider class is visible without initializing the provider.

```java
package demo.check;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.URL;
import java.net.spi.InetAddressResolverProvider;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.ServiceLoader;

public final class ProviderVisibilityCheck {
    private static final String PREFIX = "demo.jarresolver.";
    private static final String PROVIDER =
            "demo.resolver.JarResolverProvider";
    private static final String HOST = "jar.qa.invalid";
    private static final String SERVICE_RESOURCE =
            "META-INF/services/" + InetAddressResolverProvider.class.getName();

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean descriptorDeclares(URL resource)
            throws IOException {
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(resource.openStream(),
                        StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                int comment = line.indexOf('#');
                if (comment >= 0) {
                    line = line.substring(0, comment);
                }
                if (PROVIDER.equals(line.trim())) {
                    return true;
                }
            }
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        ClassLoader systemLoader = ClassLoader.getSystemClassLoader();

        // 1. Find resource using the system class loader directly.
        Enumeration<URL> foundResources =
                systemLoader.getResources(SERVICE_RESOURCE);
        List<URL> resources = Collections.list(foundResources);
        require(!resources.isEmpty(),
                "System class loader does not see service descriptor");

        boolean providerDeclaredInJar = false;
        for (URL resource : resources) {
            System.out.println("Service resource: " + resource);
            if (descriptorDeclares(resource)
                    && "jar".equals(resource.getProtocol())) {
                providerDeclaredInJar = true;
            }
        }
        require(providerDeclaredInJar,
                "Provider declaration not found in JAR URL");

        // 2. Discover via system class loader, retrieving type only.
        List<String> providerTypes = ServiceLoader
                .load(InetAddressResolverProvider.class, systemLoader)
                .stream()
                .map(provider -> provider.type().getName())
                .toList();

        require(providerTypes.contains(PROVIDER),
                "ServiceLoader does not see provider: " + providerTypes);

        // 3. Load class without initializing it.
        Class<?> providerClass =
                Class.forName(PROVIDER, false, systemLoader);
        require(InetAddressResolverProvider.class.isAssignableFrom(providerClass),
                "Class does not extend InetAddressResolverProvider");

        // type() and Class.forName(..., false, ...) do not instantiate the provider.
        require(System.getProperty(PREFIX + "initialized") == null,
                "Provider initialized before InetAddress was called");

        System.out.println("System loader: " + systemLoader);
        System.out.println("Provider class loader: "
                + providerClass.getClassLoader());
        System.out.println("Visible provider types: " + providerTypes);

        // 4. Only now trigger InetAddress's JVM-wide resolver.
        InetAddress[] addresses = InetAddress.getAllByName(HOST);
        require(addresses.length == 1, "Expected exactly one IP");
        require("192.0.2.55".equals(addresses[0].getHostAddress()),
                "Wrong IP from JAR provider: " + addresses[0].getHostAddress());

        require("true".equals(System.getProperty(PREFIX + "initialized")),
                "Provider was not initialized");
        require("true".equals(System.getProperty(PREFIX + "constructor")),
                "Provider constructor did not run");
        require("1".equals(System.getProperty(PREFIX + "get.count")),
                "InetAddress did not call provider.get(Configuration)");
        require("1".equals(System.getProperty(PREFIX + "lookup.count")),
                "Resolver did not receive forward lookup");

        System.out.println("PASS: descriptor is in JAR and visible to system loader");
        System.out.println("PASS: InetAddress installed provider from JAR");
    }
}
```

`ServiceLoader.stream()` returns `ServiceLoader.Provider` elements. Calling `Provider.type()` fetches the provider class without requiring instantiation; `Provider.get()` is what fetches an instance. This test does not call `get()` before `InetAddress`.

`Class.forName(PROVIDER, false, systemLoader)` asks the system loader to load the class without initializing it. After these two steps, the static marker must still be absent. Once `InetAddress.getAllByName` is called, the marker, constructor flag, `get.count`, and `lookup.count` must appear.

The `ServiceLoader` check is an independent discovery check; it **does not yet prove** that `InetAddress` selected the provider. Proof of selection comes from the `get(Configuration)` marker during a real `InetAddress` call.

## 8. Running the Program with the Provider JAR on the System Classpath

Compile the check program:

```powershell
javac --release 18 -d build/check-classes `
  src/check/demo/check/ProviderVisibilityCheck.java
```

Run with the provider JAR on the JVM's classpath:

```powershell
java -Djava.net.preferIPv4Stack=true `
  -cp "build/check-classes;build/resolver-provider.jar" `
  demo.check.ProviderVisibilityCheck
```

On Bash:

```bash
javac --release 18 -d build/check-classes src/check/demo/check/ProviderVisibilityCheck.java
java -Djava.net.preferIPv4Stack=true -cp "build/check-classes:build/resolver-provider.jar" demo.check.ProviderVisibilityCheck
```

Expected output:

```text
Service resource: jar:file:/.../resolver-provider.jar!/META-INF/services/java.net.spi.InetAddressResolverProvider
System loader: ...
Provider class loader: ...
Visible provider types: [demo.resolver.JarResolverProvider]
PASS: descriptor is in JAR and visible to system loader
PASS: InetAddress installed provider from JAR
```

JAR paths and loader strings depend on the operating system/JDK. Verify:

- The resource URL has protocol `jar` and points to the right service descriptor.
- The list of provider types contains `demo.resolver.JarResolverProvider`.
- The initialization marker is absent before the lookup.
- After the lookup, `get.count=1` and `lookup.count=1`.
- The returned IP matches the fixture.

`-Djava.net.preferIPv4Stack=true` is passed before the main class name so the example uses IPv4 only. If running in an IPv6-only environment, update the fixture and policy accordingly.
## 9. Common Failure Scenarios

| Symptom | Causes to Check |
| --- | --- |
| `jar --list` lacks `META-INF/services/...` | Resource was not copied to output or packaging command used wrong root |
| Descriptor is in JAR but `getResources` returns empty | Provider JAR is not on the process's system classpath |
| Resource URL is `file:` instead of `jar:` | Reading descriptor from a classes directory, not yet verifying the descriptor inside the JAR |
| Reading descriptor misses provider name | Wrong package/class name, encoding/BOM, comment line, or stale content packaged |
| `Class.forName` fails | Missing provider class, wrong package path, or missing provider dependency |
| `ServiceLoader` throws `ServiceConfigurationError` | Provider is not of the service type, wrong name, invalid constructor, or malformed descriptor |
| `ServiceLoader` sees the type but markers stay absent after lookup | `InetAddress` did not select this provider; another provider may be found first or resolver was initialized earlier |
| Initialization marker exists without `get.count` | Class was initialized by something else; no proof `InetAddress` installed the resolver |
| `get.count=1` yet hostname still fails | Check resolver logic, `LookupPolicy`, and fixture hostname |
| Hostname returns machine's default IP | Provider was not selected or name was cached; use a fresh JVM and an unused fixture hostname |
| Running with `java -jar` makes provider JAR disappear | `-jar` ignores classpath passed via `-cp` unlike classpath execution; use manifest `Class-Path` or run with `-cp` |

### Do Not Call getResource Only Once

`systemLoader.getResource(SERVICE_RESOURCE)` returns only the first matching resource found. If multiple JARs contain the same service descriptor, that call will not show the remaining descriptors. Use `getResources` to enumerate all matching resources and read each one's contents.

### Do Not Confuse TCCL with the System Class Loader

A framework may set the TCCL to a plugin loader so that `ServiceLoader.load(service)` finds a provider. That does not change the system class loader used by `InetAddress`. You can print both for diagnostics:

```java
System.out.println("TCCL: " + Thread.currentThread().getContextClassLoader());
System.out.println("System: " + ClassLoader.getSystemClassLoader());
```

The two loaders do not have to be the same object. What is required is that the provider class and descriptor be visible via the **system class loader**.

## 10. Classpath JAR vs. Named Module

This lesson verifies deploying a provider as a JAR **on the classpath**, using a `META-INF/services` file. If an application packages the provider as a **named module** on the module path, the standard registration mechanism is declaring it in `module-info.java`:

```java
module demo.resolver.provider {
    provides java.net.spi.InetAddressResolverProvider
        with demo.resolver.JarResolverProvider;
}
```

With a named module, the provider is described by the `provides` directive in the module descriptor. Do not use the presence of a service file on the classpath as a substitute for verifying that the module was resolved and the provider is properly declared on the module path. If a test program itself calls `ServiceLoader.load` from a named module, the consumer module also needs to declare `uses` for the corresponding service.

| Deployment Style | Registration Location | Launch Command |
| --- | --- | --- |
| Classpath JAR (this lesson) | `META-INF/services/java.net.spi.InetAddressResolverProvider` | `java -cp app-classes;provider.jar Main` |
| Named module | `provides ... with ...` in `module-info.java` | `java --module-path ... -m module/main` |

### Note on java -jar

When launching an application with `java -jar application.jar`, the `-cp` classpath option is not used as it is in standard classpath mode. For the provider JAR to be found, either launch the main class with `-cp` containing both the application and the provider JAR, or declare the provider JAR in the application JAR's manifest `Class-Path` according to manifest path rules.

In this test, using `-cp` explicitly makes it clear which JARs belong to the system classpath.

## 11. Checklist Before Concluding the Provider Was Loaded from the JAR

- [ ] `jar --list --file` displays `META-INF/services/java.net.spi.InetAddressResolverProvider` at the JAR root.
- [ ] The JAR contains class entry `demo/resolver/JarResolverProvider.class`.
- [ ] The descriptor is UTF-8 encoded and contains the fully qualified provider name.
- [ ] `ClassLoader.getSystemClassLoader().getResources(...)` locates the descriptor.
- [ ] Reading the descriptor via the `jar:` URL finds the expected provider class.
- [ ] `ServiceLoader.load(service, systemLoader).stream()` includes the expected provider type.
- [ ] `Class.forName(name, false, systemLoader)` succeeds.
- [ ] The static marker does not exist before `InetAddress` performs a lookup.
- [ ] After `InetAddress.getAllByName`, the marker and `get.count` appear.
- [ ] The IP result and lookup counter match the fixture.
- [ ] Only one resolver provider is on the test classpath to avoid unspecified discovery order.

**Completion Criteria:** You can pinpoint the service descriptor inside the JAR, read it via the system class loader, load the provider class without initializing it, and then prove `InetAddress` actually called the provider to install the resolver. The steps are repeatable on JDK 18 or later without relying on public DNS.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI API introduced in Java 18.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): `InetAddress` locates providers via `ServiceLoader` and the system class loader.
- [Javadoc ServiceLoader – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): provider configuration files on the classpath, UTF-8, discovery, and `Provider.type()`.
- [Javadoc ServiceLoader.Provider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.Provider.html): inspecting the provider type without instantiating it.
- [JDK 25 jar Tool Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): creating JARs and listing archive contents.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) and [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): domains and IPv4 ranges reserved for documentation/testing.
