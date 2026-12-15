# Registering a Provider on the Classpath via META-INF/services and Packaging the Exact Implementation Class Name

> **Scope:** This lesson belongs to the **Resolver SPI** chapter of `JAVA_VERSION_JAVA18`. JEP 418 (Java 18) lets applications supply an `InetAddressResolverProvider` to customize how `InetAddress` resolves names. This lesson covers registering a provider via a **service configuration file** on the classpath, compiling and packaging the proper JAR layout, verifying provider discovery, and troubleshooting configuration errors. These APIs and `ServiceLoader` rules still apply on modern JDKs; no internal or legacy mechanisms are used.

## 1. Two Distinct Objects: Service Provider and Resolver

JEP 418 defines two roles:

- `java.net.spi.InetAddressResolverProvider`: the **service provider**, discovered by the JDK and used to create the resolver.
- `java.net.spi.InetAddressResolver`: the **resolver**, whose `lookupByName(String, LookupPolicy)` and `lookupByAddress(byte[])` methods actually look up addresses and hostnames.

When an application calls an API such as `InetAddress.getByName("service.lab.invalid")` for the first time after the VM has fully booted, the JDK uses `ServiceLoader` with the **system class loader** to find `InetAddressResolverProvider`. The selected provider has `get(Configuration)` invoked to create the JVM-wide shared resolver.

~~~text
java -cp "app;provider.jar" Demo
                  │
                  ▼
      System class loader sees provider.jar
                  │
                  ▼
META-INF/services/java.net.spi.InetAddressResolverProvider
                  │
                  ▼
    example.resolver.DemoResolverProvider
                  │
                  ▼
       public no-argument constructor
                  │
                  ▼
       provider.get(Configuration)
                  │
                  ▼
          InetAddressResolver
                  │
                  ▼
     lookupByName / lookupByAddress
~~~

**Crucial distinction:** The *service* name used to name the file is `java.net.spi.InetAddressResolverProvider`; the *provider implementation* class name is written **inside** the file. The two names are not interchangeable.

## 2. The Service File Path Must Be Exact

In a JAR used on the classpath, `ServiceLoader` looks for the resource:

~~~text
META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

The filename is the **full binary name of the service class**, not the implementation class name, not a module name, and with no `.txt` extension.

Suppose the provider belongs to package `example.resolver` and has the class:

~~~java
package example.resolver;

public final class DemoResolverProvider
        extends java.net.spi.InetAddressResolverProvider {
    // ...
}
~~~

The content of the service configuration file is a single line:

~~~text
example.resolver.DemoResolverProvider
~~~

Comparison:

| Part | Correct Value | Do Not Use |
|---|---|---|
| Resource directory | `META-INF/services/` | `META-INF/service/`, `meta-inf/services/` |
| Service filename | `java.net.spi.InetAddressResolverProvider` | `InetAddressResolver`, `DemoResolverProvider` |
| File content | `example.resolver.DemoResolverProvider` | `DemoResolverProvider`, path `example/resolver/...` |
| Encoding | UTF-8 | Config file with wrong encoding or unrecognized BOM |
| Location in JAR | Resource at **archive root** | `resources/META-INF/services/...` nested deeper in archive |

Package and class names are **case-sensitive**, regardless of whether some development filesystems are case-insensitive.

### File Content Rules

Per the `ServiceLoader` specification, a provider configuration file:

- Must be encoded in **UTF-8**. Save as UTF-8 without BOM so no stray characters precede the first class name.
- Lists **one provider class name per line**; use the fully qualified binary name.
- Allows blank lines and spaces/tabs around the class name.
- Allows comments starting with `#`; text after `#` on the same line is ignored.
- May contain multiple provider names, though for the Resolver SPI this should be avoided because the JDK selects the first discovered provider and that order is not guaranteed.
- If the same provider name appears multiple times, `ServiceLoader` ignores duplicates.

Valid file example:

~~~text
# Service provider for lab exercise
example.resolver.DemoResolverProvider
~~~

To minimize packaging mistakes, one provider per configuration file is the easiest setup to control.

## 3. Illustrative Project Structure

We will build a provider that maps the hostname `service.lab.invalid` to documentation IPv4 address `203.0.113.17`, and delegates other hostnames/IPs to the JDK's built-in resolver. The `.invalid` domain and `203.0.113.0/24` range are appropriate for examples and do not target any real server.

Directory layout:

~~~text
classpath-resolver-demo/
├── src/
│   ├── example/
│   │   └── resolver/
│   │       └── DemoResolverProvider.java
│   └── Demo.java
├── resources/
│   └── META-INF/
│       └── services/
│           └── java.net.spi.InetAddressResolverProvider
└── build/                    # created during compilation
    ├── classes/
    ├── app/
    └── resolver-provider.jar
~~~

This is a **classpath** project: no `module-info.java` is created and `--module-path` is not used in the demo run commands. Differences from JPMS are explained later.

## 4. Implementing the Provider Class Per Contract

File `src/example/resolver/DemoResolverProvider.java`:

~~~java
package example.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class DemoResolverProvider
        extends InetAddressResolverProvider {

    private static final String MANAGED_HOST = "service.lab.invalid";
    private static final byte[] MANAGED_IP = {
            (byte) 203, 0, 113, 17
    };

    // Important for a classpath provider:
    // public, no-argument, no network init or DNS calls.
    public DemoResolverProvider() {
    }

    @Override
    public String name() {
        return "classpath-demo-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");

        // JDK-supplied resolver to delegate out-of-scope names.
        InetAddressResolver builtIn = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                if (!MANAGED_HOST.equalsIgnoreCase(host)) {
                    // Do NOT use InetAddress.getAllByName(host) here.
                    return builtIn.lookupByName(host, policy);
                }

                // Internal mapping only has an IPv4 address.
                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            "No requested address family for " + host);
                }

                // Construct InetAddress from known bytes, no DNS query.
                return Stream.of(
                        InetAddress.getByAddress(host, MANAGED_IP));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");
                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP must contain 4 or 16 bytes");
                }

                if (Arrays.equals(addr, MANAGED_IP)) {
                    return MANAGED_HOST;
                }

                // Do NOT call getCanonicalHostName() for fallback.
                return builtIn.lookupByAddress(addr);
            }
        };
    }
}
~~~

Points to remember when `ServiceLoader` instantiates a class on the classpath:

1. The provider class must be a `public` concrete class, loaded by the class loader used by the JDK, and a subtype of `InetAddressResolverProvider`.
2. It must have a **`public` no-argument constructor** for `ServiceLoader` to instantiate; avoid constructors expecting a DI container, database client, or configuration parameters.
3. Put the exact fully qualified name `example.resolver.DemoResolverProvider` into the service configuration file.
4. Implement `name()` and `get(Configuration)`. The name from `name()` aids diagnostics but does not govern provider selection order.
5. Keep the constructor and `get` lightweight. If the provider or resolver calls back into `InetAddress.getByName(...)` during initialization, it can cause class loading cycles or recursion.

This provider supports both forward and reverse lookups. For hostnames/IPs outside its managed scope, it delegates directly via `Configuration.builtinResolver()` to preserve system behavior without looping back through `InetAddress`.

## 5. Writing a Standalone Verification Application

File `src/Demo.java`:

~~~java
import java.net.InetAddress;
import java.net.spi.InetAddressResolverProvider;
import java.util.ServiceLoader;

public final class Demo {
    public static void main(String[] args) throws Exception {
        // Diagnostics: discover providers via the system class loader,
        // the exact loader InetAddress uses to locate the service.
        var providers = ServiceLoader.load(
                InetAddressResolverProvider.class,
                ClassLoader.getSystemClassLoader());

        providers.stream()
                .map(provider -> provider.type().getName())
                .forEach(name -> System.out.println(
                        "Discovered provider: " + name));

        // Normal application API: resolver is selected by the JDK.
        InetAddress result =
                InetAddress.getByName("service.lab.invalid");

        System.out.println("Resolved: " + result.getHostAddress());
    }
}
~~~

Output when the right provider is discovered and selected:

~~~text
Discovered provider: example.resolver.DemoResolverProvider
Resolved: 203.0.113.17
~~~

The diagnostic line `Discovered provider` proves `ServiceLoader` found the class, yet **does not guarantee** it will be the provider selected by the JDK if multiple providers exist. The `Resolved` line verifies the actual resolution result under the current JVM configuration.

This example targets JDK 18 and above. `var` and `ServiceLoader.Provider.type()` existed prior to Java 18 and do not depend on preview APIs.

## 6. Compiling, Packaging the JAR, and Running on the Classpath

The following commands are for **Windows PowerShell**, run from the `classpath-resolver-demo` directory. Neither Maven nor Gradle is needed to understand the classpath mechanism.

### 6.1. Creating Build Directories and Compiling

~~~powershell
New-Item -ItemType Directory -Force -Path build/classes, build/app | Out-Null

javac -d build/classes src/example/resolver/DemoResolverProvider.java

javac -d build/app src/Demo.java
~~~

In this step, `javac` only compiles Java files into `.class` files. **It does not automatically copy the `META-INF/services` resource into `build/classes`** simply because the resource sits in the `resources` directory.

### 6.2. Packaging Both Class Files and the Service Resource into the Same JAR

~~~powershell
jar --create --file build/resolver-provider.jar -C build/classes . -C resources .
~~~

Explanation:

- `-C build/classes .` adds the class files under `build/classes` to the archive root.
- `-C resources .` adds the contents of the `resources` directory to the archive root, including `META-INF/services/...`.
- The resulting JAR contains **both the implementation class and the provider configuration file**, making single-file deployment straightforward.

This packaging style is recommended in this lesson because it reduces the risk of having the service file in one JAR while the implementation class is missing from the classpath. However, the `ServiceLoader` specification still allows the resource and provider class to live in separate JARs **if the class loader can see both**.

### 6.3. Inspecting JAR Contents Before Running

~~~powershell
jar --list --file build/resolver-provider.jar
~~~

Minimum entries that must appear:

~~~text
META-INF/services/java.net.spi.InetAddressResolverProvider
example/resolver/DemoResolverProvider.class
~~~

`META-INF/MANIFEST.MF` and intermediate directories may also appear. That is normal.

If you see:

~~~text
resources/META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

then the JAR layout is wrong: the resource is nested under `resources`, and `ServiceLoader` will not find it at the standard path. Fix the packaging command to place the **contents** of the resources directory at the archive root.

### 6.4. Running the Application

~~~powershell
java -cp "build/app;build/resolver-provider.jar" Demo
~~~

The classpath separator on Windows is the semicolon `;`. On Linux/macOS, change it to a colon `:`:

~~~shell
java -cp "build/app:build/resolver-provider.jar" Demo
~~~

If both the application and provider are placed in a single combined JAR, still ensure the `META-INF/services/...` resource and provider class sit at the proper locations in that JAR. `Class-Path` in the manifest is unnecessary when the full `-cp` is passed on the command line.

## 7. Diagnostic Workflow When the Provider Is Not Loaded

When `service.lab.invalid` fails to resolve to `203.0.113.17`, do not rush to modify `lookupByName` logic. Check each layer in order:

| Symptom | Common Cause | How to Check |
|---|---|---|
| No `Discovered provider` line | JAR or service resource is not on the classpath. | Inspect `-cp` and `jar --list`. |
| JAR is present, yet provider is not discovered | Service file has wrong path or wrong service name. | Verify exact path `META-INF/services/java.net.spi.InetAddressResolverProvider`. |
| Provider name in file cannot be loaded | Wrong package, wrong class name, or missing dependency. | Match against `package` and `.class` location inside the JAR. |
| `ServiceConfigurationError` | Corrupted service file; class unloadable; invalid subtype/constructor. | Check UTF-8, file format, public no-args constructor, and classpath. |
| Provider discovered, yet results do not match expectations | JVM chose another provider because multiple providers exist. | List discovered providers and remove unintended ones. |
| Different result after updating JAR | Resolver was already installed in the current JVM or cached. | Run in a **fresh JVM process**. |
| Fails only when building a fat/uber-JAR | Service files overwrote each other while merging dependencies. | Configure the packaging tool's `META-INF/services` merge strategy. |
| Running via module path does not see provider | JAR deployed as JPMS/automatic module differs from classpath. | Use `module-info.java` with `provides ... with ...` for named modules. |

### Do Not Ignore ServiceConfigurationError

`ServiceLoader` can throw `ServiceConfigurationError` if the configuration file is invalid, the provider class does not exist, is not a subtype of the service, or lacks a suitable constructor.

If the JDK discovers a provider yet resolver creation fails, **there is no guarantee** the JDK will ignore the error and automatically fall back to the built-in resolver. The `InetAddressResolverProvider` Javadoc specifies that exceptions/errors from creating a custom resolver are propagated to the caller that triggered the lookup.

Therefore, keep these distinct:

- **No provider found:** the JDK can use the built-in resolver.
- **Provider found, yet loading/creating the resolver fails:** fix the provider or service configuration error; do not treat this as a fallback mechanism.

## 8. Classpath and Module Path Are Not Equivalent Invocation Modes

This lesson uses the `META-INF/services` resource, suited for providers in a JAR on the **application classpath**.

When deploying a provider as a **named module**, the standard declaration mechanism is:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
            with example.resolver.DemoResolverProvider;
}
~~~

In that case, the provider class is declared via `provides ... with ...` in `module-info.java`. The module must be present in the module graph when the JVM runs, such as via `--module-path` and appropriate module resolution.

| Deployment Mode | Where Service Is Declared |
|---|---|
| Classpath JAR | `META-INF/services/java.net.spi.InetAddressResolverProvider` |
| Named module (JPMS) | `module-info.java` with `provides ... with ...` |

Do not assume simply moving a JAR from `-cp` to `--module-path` preserves the exact same registration contract. Determine whether the application uses the classpath or module path so you choose the registration method explicitly. `ServiceLoader` has specific rules for automatic modules, yet deploying as a named module with `provides` is the most controllable approach when a project already uses JPMS.

## 9. Notes on Provider Ordering and Lifecycle in the JVM

The `InetAddressResolverProvider` Javadoc specifies:

- The JVM maintains **one shared resolver** for `InetAddress` after initialization.
- Providers are discovered via `ServiceLoader` using the system class loader.
- **The first provider** in implementation-defined discovery order is used to create the resolver.
- There is no contract selecting providers by `name()`, class name, JAR filename, or your expected classpath order.

If a system needs multiple resolution strategies, do not package multiple providers and rely on order to select one. Have **one coordinating provider** perform internal lookups first and delegate the remainder to `configuration.builtinResolver()`.

Another note: calling `ServiceLoader.reload()` in application code is not a mechanism to replace the shared resolver already installed by `InetAddress`. When modifying the provider JAR or service file, verify in a **fresh JVM**.

Lookups occurring before VM initialization completes may use the built-in resolver. Thus, placing provider-loading code inside an application's static initializer is not a reliable way to "force" earlier provider selection. Configure the classpath properly before launching the JVM.

## 10. Packaging and Verification Checklist

| Step | Criterion to Meet |
|---|---|
| 1. Provider class | `public`, concrete, `extends InetAddressResolverProvider`. |
| 2. Constructor | Has no-argument `public DemoResolverProvider()`, no networking. |
| 3. Service filename | Exact `META-INF/services/java.net.spi.InetAddressResolverProvider`. |
| 4. File content | Full name `example.resolver.DemoResolverProvider`, UTF-8. |
| 5. Resource location | Packaged at **JAR root**, not under `resources/`. |
| 6. Implementation class | `example/resolver/DemoResolverProvider.class` present in the JAR or a dependency visible to the class loader. |
| 7. Runtime classpath | `java -cp` includes the provider JAR and required dependencies. |
| 8. Provider discovery | `ServiceLoader` lists the exact implementation. |
| 9. Behavior | `InetAddress.getByName("service.lab.invalid")` returns `203.0.113.17`. |
| 10. Fallback | Out-of-scope hostnames delegate to the built-in resolver. |
| 11. No configuration errors | No `ServiceConfigurationError` or exceptions when creating the resolver. |
| 12. Retest | Use a fresh JVM after every JAR/service file change. |

## 11. Self-Assessment Questions

1. Why must the filename under `META-INF/services` be `java.net.spi.InetAddressResolverProvider` rather than `InetAddressResolver`?
2. Why must the service file contain `example.resolver.DemoResolverProvider` instead of `DemoResolverProvider`?
3. Does `javac -d build/classes` automatically copy files in `resources/META-INF/services`?
4. If `jar --list` shows `resources/META-INF/services/...`, where is the packaging error?
5. When multiple providers are present, does `name()` decide which provider is selected?
6. When encountering `ServiceConfigurationError`, can you assume the JDK will always fall back to the built-in resolver?
7. Why is calling `ServiceLoader.load(...)` in the application to list providers insufficient to prove `InetAddress` selected that provider?
8. When switching to a named module, how does the provider declaration change?
9. Why should you retest in a fresh JVM after replacing the JAR?

**Takeaway:** On the classpath, register a resolver provider with a UTF-8 **`META-INF/services/java.net.spi.InetAddressResolverProvider`** resource containing the full binary name **`example.resolver.DemoResolverProvider`**. Package both the resource and the implementation class in the right locations inside the JAR, place the JAR on `-cp`, and verify with `jar --list`, `ServiceLoader`, and actual `InetAddress` results. If the JDK discovers a provider yet the provider errors, do not rely on silent fallback; fix the configuration or implementation.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `ServiceLoader` – Deploying service providers on the class path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html).
- [Java SE 26: `InetAddressResolverProvider` – provider discovery and resolver initialization](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 26: `InetAddressResolver` – forward/reverse lookup contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
