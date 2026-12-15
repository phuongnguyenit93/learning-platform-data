# Verifying Classpath and Named Module Deployment Paths Using the Same Address Dataset

## 1. Objective: One Resolver, Two Packaging Models

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, `InetAddress` can still use an application-supplied resolver via `InetAddressResolverProvider`.

A provider can be deployed in two common ways:

- **Classpath JAR:** register the provider using `META-INF/services/java.net.spi.InetAddressResolverProvider`.
- **Named module:** register the provider using a `provides ... with ...` directive in `module-info.java`.

This lesson uses **the exact same provider source code and the same hostname/IP table** for both packaging models. We will verify the resource or module descriptor, discovery via the system class loader, and then invoke `InetAddress` to prove the resolver is truly installed.

Fixture data:

| Hostname | Fixed IP Address |
| --- | --- |
| `api.qa.invalid` | `192.0.2.10` |
| `db.qa.invalid` | `192.0.2.20` |
| `missing.qa.invalid` | None; must throw `UnknownHostException` |

`.invalid` is a reserved domain; `192.0.2.0/24` is an IPv4 range reserved for documentation. These addresses are used solely to test name resolution, not to assert that real TCP/HTTP servers are running.

**Expected outcome:** the same hostname must produce the same IP on both the classpath and as a named module. The difference lies in how the provider is packaged and declared, not in resolver logic or data.

## 2. Differences Between Classpath and Named Module

| Aspect | Classpath JAR | Named Module |
| --- | --- | --- |
| Provider declaration | Service descriptor file | `provides` directive in module descriptor |
| Registration location | `META-INF/services/java.net.spi.InetAddressResolverProvider` at JAR root | `module-info.java` |
| Content | Fully qualified provider class name, one per line | `provides java.net.spi.InetAddressResolverProvider with ...;` |
| Discovery | `ServiceLoader` reads provider configuration file | `ServiceLoader` reads module descriptor of resolved module |
| Visibility requirement | JAR on system classpath, provider class visible to system class loader | Provider module resolved into layer, provider class defined by module's loader |
| Consumer calling `ServiceLoader` directly | No module descriptor needed | Consumer module must declare `uses` |
| Consumer calling only `InetAddress` | No extra module metadata needed | `java.base` is the module using the SPI; consumer does not need `uses` just to call `InetAddress` |

For `InetAddress`'s resolver, the JDK uses `ServiceLoader` with the **system class loader**. Therefore, a provider being visible to a plugin loader or thread context class loader is not sufficient to prove `InetAddress` can find it.

Named modules distinguish two directives:

- `provides` belongs to the module containing the provider, declaring which implementation the module supplies.
- `uses` belongs to the module directly calling `ServiceLoader.load(...)`, declaring which service that module consumes.

In this lesson, the verification program itself calls `ServiceLoader.load` to inspect the provider before triggering the resolver, so the application module declares `uses`. If a named-module application only calls `InetAddress.getAllByName` without calling `ServiceLoader` directly, it does not need `uses` solely for using `InetAddress`; `java.base` already uses this SPI.

## 3. One Provider Source and One Shared Dataset

Overall layout:

```text
resolver-dual-deployment/
  src/
    provider/
      demo/resolver/FixtureProvider.java
    classpath/
      (service descriptor generated at build time)
    module-provider/
      module-info.java
    app/
      demo/check/ResolverCheck.java
    module-app/
      module-info.java
  build/
    classpath/
    mods/
    jars/
```

The `FixtureProvider.java` source is compiled twice:

1. Without `module-info.java` to build a classpath JAR.
2. With `module-info.java` to build an explicit named module.

Do not fork two copies of the resolver logic. This enables a fair comparison: if results differ, the cause is most likely packaging, descriptor, module resolution, or class loader behavior.

### 3.1. Shared Provider

Create `src/provider/demo/resolver/FixtureProvider.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class FixtureProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.fixture.resolver.";
    private static final Map<String, byte[]> ADDRESSES = Map.of(
            "api.qa.invalid", new byte[] {(byte) 192, 0, 2, 10},
            "db.qa.invalid",  new byte[] {(byte) 192, 0, 2, 20}
    );

    private static final AtomicInteger GET_COUNT = new AtomicInteger();
    private static final AtomicInteger LOOKUP_COUNT = new AtomicInteger();

    static {
        System.setProperty(PREFIX + "initialized", "true");
    }

    public FixtureProvider() {
        System.setProperty(PREFIX + "constructed", "true");
    }

    @Override
    public String name() {
        return "dual-deployment-fixture";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        System.setProperty(PREFIX + "get.count",
                Integer.toString(GET_COUNT.incrementAndGet()));
        return new FixtureResolver();
    }

    private static final class FixtureResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            System.setProperty(PREFIX + "lookup.count",
                    Integer.toString(LOOKUP_COUNT.incrementAndGet()));

            byte[] address = ADDRESSES.get(host.toLowerCase(Locale.ROOT));
            boolean ipv4Allowed =
                    (policy.characteristics() & LookupPolicy.IPV4) != 0;

            if (address == null || !ipv4Allowed) {
                throw new UnknownHostException(host);
            }

            // Create InetAddress from fixture bytes, no nested DNS call.
            return Stream.of(InetAddress.getByAddress(host, address));
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            Objects.requireNonNull(address, "address");
            if (address.length != 4 && address.length != 16) {
                throw new IllegalArgumentException("IP requires 4 or 16 bytes");
            }

            for (var entry : ADDRESSES.entrySet()) {
                if (Arrays.equals(address, entry.getValue())) {
                    return entry.getKey();
                }
            }
            throw new UnknownHostException("IP not present in fixture");
        }
    }
}
```

The dataset is a structurally unmodifiable map; byte arrays are kept internal and never exposed directly. The resolver returns IPv4 only when `LookupPolicy` allows `IPV4`. The launch commands pass `-Djava.net.preferIPv4Stack=true` before the main class so the example uses a consistent IPv4 policy.

Observation markers:

- `initialized=true`: provider class was initialized.
- `constructed=true`: provider constructor ran.
- `get.count=1`: `InetAddress` called `get(Configuration)`.
- `lookup.count`: number of queries that actually reached the resolver, not the number of API calls made by the application.

Markers are solely for tests in a fresh JVM; do not use system properties as production metrics.

### 3.2. Provider Module Descriptor

Create `src/module-provider/module-info.java`:

```java
module demo.resolver.provider {
    provides java.net.spi.InetAddressResolverProvider
        with demo.resolver.FixtureProvider;
}
```

The `provides` directive registers the provider for the JDK service. The provider module does not need `exports demo.resolver` merely for `ServiceLoader` to discover the implementation; the provider class remains a `public` class with a public no-arg constructor.

When compiled on the module path, this descriptor becomes metadata of an explicit named module. The named-module package **does not need** a classpath service configuration file.

### 3.3. Test Application Module Descriptor

Create `src/module-app/module-info.java`:

```java
module demo.resolver.app {
    uses java.net.spi.InetAddressResolverProvider;
}
```

`uses` is required because `ResolverCheck` calls `ServiceLoader.load(...)` directly to inspect discovery. If the `ServiceLoader` check were omitted and only `InetAddress` were called, this `uses` directive would not be needed for the `InetAddress` calls alone.
## 4. Common Verification Program for Both Packaging Models

Create `src/app/demo/check/ResolverCheck.java`. This code is compiled twice: once on the classpath, once inside the named module `demo.resolver.app`.

Before calling `InetAddress`, the program verifies the descriptor according to the deployment mode:

- For `classpath`, reads resources via `systemLoader.getResources` and verifies a `jar` protocol URL whose content contains the provider name.
- For `module`, looks up module `demo.resolver.provider` in the boot layer and checks that its module descriptor has a `provides` directive for the right service/provider.

Next, the program uses `ServiceLoader.Provider.type()` to inspect the provider class without instantiating it, and `Class.forName(..., false, systemLoader)` to load the class without initializing it. Finally, it invokes `InetAddress` with two positive hostnames and one negative hostname.

```java
package demo.check;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.module.ModuleDescriptor;
import java.net.InetAddress;
import java.net.URL;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolverProvider;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.ServiceLoader;

public final class ResolverCheck {
    private static final String SERVICE =
            InetAddressResolverProvider.class.getName();
    private static final String RESOURCE =
            "META-INF/services/" + SERVICE;
    private static final String PROVIDER =
            "demo.resolver.FixtureProvider";
    private static final String PROVIDER_MODULE =
            "demo.resolver.provider";
    private static final String PREFIX = "demo.fixture.resolver.";

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean descriptorDeclares(URL url)
            throws IOException {
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(url.openStream(),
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

    private static void verifyClasspathDescriptor(ClassLoader loader)
            throws IOException {
        Enumeration<URL> enumeration = loader.getResources(RESOURCE);
        List<URL> resources = Collections.list(enumeration);
        require(!resources.isEmpty(),
                "System class loader does not see service descriptor");

        boolean foundInJar = false;
        for (URL url : resources) {
            System.out.println("Service resource: " + url);
            if ("jar".equals(url.getProtocol())
                    && descriptorDeclares(url)) {
                foundInJar = true;
            }
        }
        require(foundInJar,
                "Provider declaration not found in JAR");
    }

    private static void verifyModuleDescriptor() {
        Module providerModule = ModuleLayer.boot()
                .findModule(PROVIDER_MODULE)
                .orElseThrow(() -> new AssertionError(
                        "Provider module was not resolved into boot layer"));

        ModuleDescriptor descriptor = providerModule.getDescriptor();
        boolean providesService = descriptor.provides().stream()
                .anyMatch(entry ->
                        SERVICE.equals(entry.service())
                        && entry.providers().contains(PROVIDER));

        require(!descriptor.isAutomatic(),
                "Provider must be an explicit named module");
        require(providesService,
                "module-info does not declare provides for the right provider");

        System.out.println("Provider module: " + providerModule.getName());
        System.out.println("Module descriptor: " + descriptor);
    }

    private static void verifyAddress(String host, String expected)
            throws UnknownHostException {
        InetAddress[] addresses = InetAddress.getAllByName(host);
        require(addresses.length == 1,
                host + " must return exactly one address");
        require(expected.equals(addresses[0].getHostAddress()),
                host + " expected " + expected
                        + " but got " + addresses[0].getHostAddress());
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1,
                "Usage: ResolverCheck <classpath|module>");
        String mode = args[0];
        require("classpath".equals(mode) || "module".equals(mode),
                "Mode must be classpath or module");

        ClassLoader systemLoader = ClassLoader.getSystemClassLoader();

        // 1. Verify metadata before InetAddress triggers the provider.
        if ("classpath".equals(mode)) {
            verifyClasspathDescriptor(systemLoader);
        } else {
            verifyModuleDescriptor();
        }

        // 2. Discover via the system class loader.
        List<String> providerTypes = ServiceLoader
                .load(InetAddressResolverProvider.class, systemLoader)
                .stream()
                .map(provider -> provider.type().getName())
                .toList();

        require(providerTypes.contains(PROVIDER),
                "System loader did not discover provider: " + providerTypes);

        // Load class without initializing, then verify owning module.
        Class<?> providerClass =
                Class.forName(PROVIDER, false, systemLoader);
        require(InetAddressResolverProvider.class.isAssignableFrom(providerClass),
                "Provider class does not implement expected SPI");

        if ("classpath".equals(mode)) {
            require(!providerClass.getModule().isNamed(),
                    "Classpath provider must belong to an unnamed module");
        } else {
            require(providerClass.getModule().isNamed()
                            && PROVIDER_MODULE.equals(
                                    providerClass.getModule().getName()),
                    "Provider class does not belong to expected named module");
        }

        // type() and Class.forName(..., false, ...) do not instantiate/init.
        require(System.getProperty(PREFIX + "initialized") == null,
                "Provider initialized before InetAddress call");

        // 3. The same dataset must yield the same results in both modes.
        verifyAddress("api.qa.invalid", "192.0.2.10");
        verifyAddress("db.qa.invalid", "192.0.2.20");

        require("true".equals(
                        System.getProperty(PREFIX + "initialized")),
                "Provider was not initialized");
        require("true".equals(
                        System.getProperty(PREFIX + "constructed")),
                "Provider constructor did not run");
        require("1".equals(System.getProperty(PREFIX + "get.count")),
                "InetAddress did not call provider.get(Configuration)");
        require("2".equals(System.getProperty(PREFIX + "lookup.count")),
                "Resolver must receive exactly two forward lookups");

        // 4. Hostname outside fixture must be rejected, no DNS fallback.
        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError(
                    "Hostname absent from fixture must fail");
        } catch (UnknownHostException expected) {
            // Expected outcome.
        }

        require("3".equals(System.getProperty(PREFIX + "lookup.count")),
                "Negative query did not enter resolver");

        System.out.println("Mode: " + mode);
        System.out.println("Provider type: " + providerClass.getName());
        System.out.println("Provider module: "
                + providerClass.getModule().getName());
        System.out.println("PASS: api.qa.invalid -> 192.0.2.10");
        System.out.println("PASS: db.qa.invalid -> 192.0.2.20");
        System.out.println("PASS: missing.qa.invalid -> UnknownHostException");
        System.out.println("PASS: InetAddress installed FixtureProvider");
    }
}
```

### What Do the Assertions Prove?

- `verifyClasspathDescriptor` checks the actual content of the service resource visible to the system class loader from the JAR.
- `verifyModuleDescriptor` checks that the module was resolved into the boot layer and that the module descriptor declares the right provider.
- `ServiceLoader.load(service, systemLoader).stream().map(Provider::type)` proves the provider type is discovered without creating an instance.
- `Class.forName(PROVIDER, false, systemLoader)` loads the class without initializing it.
- The `initialized` marker must be absent before calling `InetAddress`.
- `get.count=1` proves `InetAddress` called the provider to install the resolver; `lookup.count` confirms that two positive hostnames and one negative hostname reached the resolver.

Run the test in a fresh JVM for each mode. Do not run both modes in the same JVM because `InetAddress`'s JVM-wide resolver and cache are not designed to swap providers after initialization.
## 5. Building and Running the Classpath JAR Variant

From the `resolver-dual-deployment` directory, create output directories and compile the provider **without a module descriptor**:

```powershell
New-Item -ItemType Directory -Force -Path "build/classpath/provider-classes","build/classpath/app-classes" | Out-Null
javac --release 18 -d build/classpath/provider-classes src/provider/demo/resolver/FixtureProvider.java
New-Item -ItemType Directory -Force -Path "build/classpath/provider-classes/META-INF/services" | Out-Null
```

Create a UTF-8 service descriptor without BOM. The snippet below is compatible with Windows PowerShell 5.1:

```powershell
$serviceFile = "build/classpath/provider-classes/META-INF/services/java.net.spi.InetAddressResolverProvider"
$serviceText = "demo.resolver.FixtureProvider" + [Environment]::NewLine
[System.IO.File]::WriteAllText($serviceFile, $serviceText, [System.Text.UTF8Encoding]::new($false))
```

Package the provider JAR and compile the check program on the classpath:

```powershell
jar --create --file build/classpath/resolver-provider.jar -C build/classpath/provider-classes .
javac --release 18 -d build/classpath/app-classes src/app/demo/check/ResolverCheck.java
```

Verify archive contents:

```powershell
$entries = jar --list --file build/classpath/resolver-provider.jar
$entries
if ($entries -notcontains "META-INF/services/java.net.spi.InetAddressResolverProvider") { throw "JAR missing service descriptor" }
if ($entries -notcontains "demo/resolver/FixtureProvider.class") { throw "JAR missing provider class" }
Write-Output "PASS: JAR has descriptor and provider class"
```

Run with the provider JAR on the system classpath:

```powershell
java -Djava.net.preferIPv4Stack=true -cp "build/classpath/app-classes;build/classpath/resolver-provider.jar" demo.check.ResolverCheck classpath
```

On Bash/Linux/macOS:

```bash
mkdir -p build/classpath/provider-classes build/classpath/app-classes
javac --release 18 -d build/classpath/provider-classes src/provider/demo/resolver/FixtureProvider.java
mkdir -p build/classpath/provider-classes/META-INF/services
printf '%s\n' 'demo.resolver.FixtureProvider' > build/classpath/provider-classes/META-INF/services/java.net.spi.InetAddressResolverProvider
jar --create --file build/classpath/resolver-provider.jar -C build/classpath/provider-classes .
javac --release 18 -d build/classpath/app-classes src/app/demo/check/ResolverCheck.java
java -Djava.net.preferIPv4Stack=true -cp "build/classpath/app-classes:build/classpath/resolver-provider.jar" demo.check.ResolverCheck classpath
```

In this variant, `ResolverCheck` belongs to an unnamed module; the provider JAR is also loaded from the classpath. `ServiceLoader` reads the provider configuration file inside the JAR. There is no `module-info.java` in the provider artifact.

## 6. Building and Running the Explicit Named Module Variant

The module variant uses **the same `FixtureProvider.java` and `ResolverCheck.java`**, adding only the two module descriptors from section 3.

### 6.1. Compiling the Provider Module

```powershell
New-Item -ItemType Directory -Force -Path "build/mods/demo.resolver.provider","build/mods/demo.resolver.app","build/jars" | Out-Null
javac --release 18 -d build/mods/demo.resolver.provider src/module-provider/module-info.java src/provider/demo/resolver/FixtureProvider.java
```

Provider output structure:

```text
build/mods/demo.resolver.provider/
  module-info.class
  demo/resolver/FixtureProvider.class
```

### 6.2. Compiling the Consumer Module

Compile the application with the provider module on the module path:

```powershell
javac --release 18 --module-path build/mods -d build/mods/demo.resolver.app src/module-app/module-info.java src/app/demo/check/ResolverCheck.java
```

The consumer module declares `uses java.net.spi.InetAddressResolverProvider;` because `ResolverCheck` calls `ServiceLoader.load` directly. It **does not** need `requires demo.resolver.provider`; the provider binding is handled through service binding when the module graph is resolved.

### 6.3. Packaging Both Named Modules as JARs

```powershell
jar --create --file build/jars/demo.resolver.provider.jar -C build/mods/demo.resolver.provider .
jar --create --file build/jars/demo.resolver.app.jar -C build/mods/demo.resolver.app .
```

Inspect the module descriptor in the provider JAR:

```powershell
jar --describe-module --file build/jars/demo.resolver.provider.jar
```

The output must display module `demo.resolver.provider` and its provided service:

```text
demo.resolver.provider
requires java.base mandated
provides java.net.spi.InetAddressResolverProvider with demo.resolver.FixtureProvider
contains demo.resolver
```

The named module registers the provider via `provides` in `module-info.class`. This JAR does not need a `META-INF/services` file.

### 6.4. Running the Named Module

```powershell
java -Djava.net.preferIPv4Stack=true --show-module-resolution --module-path build/jars -m demo.resolver.app/demo.check.ResolverCheck module
```

On Bash:

```bash
java -Djava.net.preferIPv4Stack=true --show-module-resolution --module-path build/jars -m demo.resolver.app/demo.check.ResolverCheck module
```

`--show-module-resolution` prints module resolution steps, which is helpful for confirming that the provider module was included in the boot layer via service binding. The program also inspects `ModuleLayer.boot()` and `ModuleDescriptor.provides()` directly, so it does not rely solely on the log output.

## 7. Expected Results When Comparing

Both runs must produce the same address results:

```text
PASS: api.qa.invalid -> 192.0.2.10
PASS: db.qa.invalid -> 192.0.2.20
PASS: missing.qa.invalid -> UnknownHostException
PASS: InetAddress installed FixtureProvider
```

Packaging details will differ:

| Assertion | Classpath | Named Module |
| --- | --- | --- |
| Service descriptor resource | Present, `jar:` URL | Not used |
| Provider class | Unnamed module | `demo.resolver.provider` |
| Registration metadata | `META-INF/services` file | `ModuleDescriptor.provides()` |
| Discovery via system loader | Provider type present | Provider type present |
| `get.count` after lookup | `1` | `1` |
| Hostname/IP dataset | Same map | Same map |

## 8. Why Do the Two Discovery Mechanisms Differ?

### 8.1. Classpath: ServiceLoader Reads the Provider Configuration File

With a classpath JAR, `ServiceLoader` looks for a resource named:

```text
META-INF/services/java.net.spi.InetAddressResolverProvider
```

The contents are the fully qualified name of the provider class. The file is UTF-8 encoded; comments starting with `#` and blank lines are allowed. Write UTF-8 without BOM to avoid issues with build tools or runtimes reading the descriptor.

Common mistakes:

- Misspelling the filename by a single character or adding a `.txt` extension.
- Placing the descriptor under an extra parent directory inside the JAR.
- Missing provider class in the JAR or missing dependencies.
- Provider JAR present on the TCCL but not on the system classpath.
- Descriptor containing a BOM or content that is not a fully qualified binary name.

### 8.2. Named Module: ServiceLoader Reads the Module Descriptor

With an explicit named module, `provides` lives in `module-info.class`. When a resolved module declares `uses` for a service, module resolution can bind provider modules that have a matching `provides` directive. The provider module must be on the module path and included in the module graph; merely copying a JAR into a directory does not mean it was resolved.

A provider module does not need to export its implementation package just to register a service. The `ServiceLoader` Javadoc recommends **not exporting the package containing the provider**, keeping the implementation encapsulated. The provider class still needs to satisfy the public provider class and public no-arg constructor rules when using a provider constructor.

### 8.3. Provider Discovery Does Not Mean the Provider Was Installed

`ServiceLoader.load(...).stream().map(Provider::type)` checks discovery and type. It does not by itself prove `InetAddress` installed the resolver. The program intentionally avoids calling `Provider.get()` before lookup, so as not to instantiate the provider prematurely.

Integration evidence lies in:

- `initialized=true` after lookup.
- `constructed=true` after the provider is instantiated.
- `get.count=1` after `InetAddress` calls `get(Configuration)`.
- `lookup.count=3` after two positive queries and one negative query.

If the provider type is discovered yet `get.count` does not appear after the `InetAddress` call, check which provider was actually selected, whether the resolver was already initialized earlier, and whether another provider precedes it in the runtime environment.

## 9. Diagnosing Failures by Deployment Type

| Symptom | Check for Classpath | Check for Named Module |
| --- | --- | --- |
| Provider type missing | Descriptor, UTF-8, provider name, JAR on system classpath | `provides`, module path, provider module resolved |
| Descriptor resource not found | `META-INF/services` at JAR root | Normal: explicit modules use `module-info`, not this resource |
| Provider class fails to load | `demo/resolver/FixtureProvider.class` entry and dependencies | Class inside resolved provider module |
| `ServiceConfigurationError` | Malformed descriptor, non-assignable provider class, or missing public no-arg constructor | Wrong provider type, missing provider constructor, malformed module descriptor, or service use |
| `ServiceLoader` reports caller does not declare service use | Only occurs if caller is an explicit module | Add `uses java.net.spi.InetAddressResolverProvider;` to module calling `ServiceLoader` |
| Provider class is in unnamed module | Normal for classpath | Wrong for explicit named module mode |
| Provider module missing from boot layer | Not applicable | Check service binding, `uses`, and module path |
| `get.count` not equal to 1 | Check if wrong provider selected or resolver initialized earlier | Check which provider module was resolved/selected |
| IP does not match fixture | Check map, `LookupPolicy`, cache, and fallback | Check same factors; module descriptor does not change mapping logic |

### Distinguishing Descriptor Errors from Provider Class Errors

- `jar --list` shows the descriptor, yet `getResources` cannot find it: the JAR is not on the active system classpath or the resource path is wrong.
- `getResources` sees the descriptor, yet `ServiceLoader` yields no provider: inspect file contents, class name, class visibility, and configuration errors.
- `ServiceLoader` sees the provider type, yet the class is not assignable: verify the provider actually extends `InetAddressResolverProvider` and uses the right service class from `java.base`.
- `ServiceLoader` discovery succeeds, yet `InetAddress` does not use the expected provider: check discovery order and whether the JVM-wide resolver was already initialized earlier.

### Do Not Mix the Two Packaging Models

An explicit named module uses `provides`; a classpath JAR uses a provider configuration file. Do not treat a `META-INF/services` resource inside an arbitrary JAR as proof that a provider module was resolved. Likewise, do not register the same provider in both ways simultaneously and rely on discovery output as though selection order were always deterministic.

## 10. Notes on Class Loaders, Module Layers, and Caching

**System Class Loader vs. TCCL:** `InetAddress` uses the system class loader to locate resolver providers. `ServiceLoader.load(service)` without a loader argument uses the TCCL; results can differ when running inside a plugin framework or application server. This lesson uses `ServiceLoader.load(service, systemLoader)` to match the discovery path under test.

**Module Layers:** The named-module example runs in the boot layer and checks `ModuleLayer.boot().findModule(...)`. If an application creates custom module layers via `ModuleLayer.defineModules...` after JVM startup, whether a provider in a custom layer is used by `InetAddress` depends on the class loader and how the provider is exposed to system-wide discovery. Do not assume every custom module layer automatically becomes a provider source for `InetAddress`.

**Caching:** `InetAddress` caches both positive and negative results. The program uses distinct hostnames per call and runs each mode in a fresh JVM to avoid stale results. Do not infer resolver invocation counts solely from the number of `getAllByName` calls made by the application.

**No Fallback to Real DNS:** The fixture throws `UnknownHostException` for hostnames outside the map. This keeps tests reproducible without public DNS. If an application actually requires falling back to the built-in resolver, that is a separate policy and deserves its own test.

**The `java -jar` Command:** `-jar` mode does not use `-cp` classpath entries the way classpath main-class execution does. For the provider JAR to be discovered, launch the main class with an explicit `-cp` or declare the dependency in the application JAR's manifest `Class-Path`. Named modules use `--module-path` and `-m`.

**Verification Scope:** This lesson verifies packaging, discovery, and hostname resolution. It does not confirm that IP addresses accept TCP, TLS, or HTTP connections; connectivity tests require a dedicated test server and network.

## 11. Deployment Comparison Checklist

- [ ] The same `FixtureProvider.java` is compiled for both modes.
- [ ] The same `api.qa.invalid` and `db.qa.invalid` map is used in both modes.
- [ ] The classpath JAR has `META-INF/services/java.net.spi.InetAddressResolverProvider` at the archive root.
- [ ] The named provider JAR has `module-info.class` declaring `provides`.
- [ ] The named app declares `uses` because the check program calls `ServiceLoader` directly.
- [ ] The provider class is discovered via the system class loader in both modes.
- [ ] `Class.forName(..., false, systemLoader)` loads the class without initializing it.
- [ ] Before lookup, the initialization marker is absent.
- [ ] After lookup, `get.count=1` and IPs match the same fixture.
- [ ] `missing.qa.invalid` throws `UnknownHostException` in both modes.
- [ ] Each mode runs in a fresh JVM.

**Extension Exercise:** Add `cache.qa.invalid` → `192.0.2.30` to the same map. Do not change provider logic per mode. Re-run both the classpath and named-module variants; both must return the new IP. Next, intentionally delete the service descriptor from the classpath JAR and remove the `provides` directive from the module descriptor. Observe how the two deployment types fail at different stages and explain the corresponding diagnostic signals.

**Completion Criteria:** Both packaging models share one provider and one dataset; the classpath variant is verified by the service resource inside the JAR; the named-module variant is verified by the module descriptor and module resolution; the system class loader sees the provider; `InetAddress` actually installs the resolver and returns identical results on JDK 18 or later.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the resolver SPI in Java 18.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider discovery for the JVM-wide resolver.
- [Javadoc ServiceLoader – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): provider configuration files, UTF-8, `uses`, `provides`, and discovery in named modules.
- [Javadoc ServiceLoader.Provider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.Provider.html): inspecting the provider type without instantiating it.
- [Javadoc ModuleLayer – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html): module layers and resolved modules.
- [JLS 25, §7.7 – Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): language specification for `uses` and `provides`.
- [JDK 25 jar Tool Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): creating JARs, describing modules, and listing archives.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) and [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): domain names and IPv4 ranges reserved for documentation/testing.
