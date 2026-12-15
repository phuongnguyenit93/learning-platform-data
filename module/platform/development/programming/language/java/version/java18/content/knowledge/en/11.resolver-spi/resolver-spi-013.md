# Registering a Provider in a Named Module Using `provides ... with` and Verifying Module Resolution

## Objectives

After this lesson, you will be able to:

- Distinguish **service declaration**, **bringing the provider module into the module graph** (resolution), and **selecting/activating the provider** at runtime.
- Register `java.net.spi.InetAddressResolverProvider` inside a **named module** using the JPMS `provides ... with` directive.
- Compile and run two independent modules, verifying that the provider module has been resolved using `--show-module-resolution` and `ModuleLayer.boot()`.
- Identify common causes why a valid provider declaration still results in `InetAddress` not using the expected provider.

**Context:** Java 18 introduced the Internet-Address Resolution SPI via JEP 418. The `java.net.spi.InetAddressResolverProvider` API continues to be useful on modern JDKs. This lesson focuses on how to register and verify a provider in JPMS; the implementation delegates to the built-in resolver to provide a safe, easy-to-observe example. When building a real resolver, you can return a custom `InetAddressResolver` implementation to handle forward and reverse lookups.

## 1. Three Easily Confused Steps

When an application calls `InetAddress.getByName(...)`, the JDK can use an `InetAddressResolverProvider` registered through the service mechanism. With named modules, there are three distinct conditions:

| Concept | Meaning | How to Verify |
| --- | --- | --- |
| **Declaration** | The provider's `module-info.java` contains `provides java.net.spi.InetAddressResolverProvider with ...;` | Inspect the compiled module declaration with `jar --describe-module` if packaged as a JAR, or check `module-info.java` in the example. |
| **Resolution** | The provider module actually belongs to the resolved module graph for that run; simply placing the module on `--module-path` does not guarantee this. | `java --show-module-resolution` and `ModuleLayer.boot().findModule(...)`. |
| **Activation (selection/initialization)** | When `InetAddress` initializes its resolution mechanism, the JDK finds an eligible provider and calls `get(Configuration)` to obtain the resolver. | Log a message inside `get(...)` and perform an address lookup. |

The `provides ... with` directive declares **which module provides which service**, yet by itself it is not equivalent to `requires` and does not prove the module was resolved. `requires` establishes a module readability dependency; `provides` registers one or more service implementation classes. `uses` is for modules that directly invoke the service lookup mechanism. In this example, the application only calls `InetAddress`, so declaring `uses InetAddressResolverProvider` in the application module is unnecessary; provider lookup is performed by JDK infrastructure.

## 2. Creating Two Named Modules

Suppose we have the following directory tree (paths relative to the project directory):

```text
src/
├── com.example.resolver/
│   ├── module-info.java
│   └── com/example/resolver/DelegatingResolverProvider.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

### 2.1. Declaring the Provider Module

File `src/com.example.resolver/module-info.java`:

```java
module com.example.resolver {
    provides java.net.spi.InetAddressResolverProvider
            with com.example.resolver.DelegatingResolverProvider;
}
```

The name after `with` is the fully qualified name of the implementation class. This is a **service provider declaration** in the module descriptor. `InetAddressResolverProvider` belongs to `java.base`, which every named module reads implicitly, so writing `requires java.base;` is unnecessary.

File `src/com.example.resolver/com/example/resolver/DelegatingResolverProvider.java`:

```java
package com.example.resolver;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;

public final class DelegatingResolverProvider
        extends InetAddressResolverProvider {

    public DelegatingResolverProvider() {
        // Public constructor for the service loader to instantiate.
    }

    @Override
    public String name() {
        return "delegating-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        System.err.println("[resolver-demo] provider da duoc kich hoat");
        // Delegate lookups back to the JDK's built-in resolver.
        return configuration.builtinResolver();
    }
}
```

The provider class extends `InetAddressResolverProvider` and implements two important methods:

- `name()` returns the provider name for identification.
- `get(Configuration)` supplies an `InetAddressResolver`. In the example, `configuration.builtinResolver()` obtains the built-in resolver, avoiding unnecessary custom DNS rules. When customization is needed, replace the returned object with an `InetAddressResolver` implementation providing `lookupByName(...)` and `lookupByAddress(...)`.

The provider class has a `public` no-argument constructor for clarity and to meet standard instantiation rules. Package `com.example.resolver` **does not need `exports`** merely for the JDK to load the provider declared with `provides`; `exports` exposes a package's API to other modules, not service registration.

### 2.2. Creating the Application Module

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    // Application only uses APIs in java.base.
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import java.net.InetAddress;
import java.net.UnknownHostException;

public final class Main {
    public static void main(String[] args) throws UnknownHostException {
        boolean resolved = ModuleLayer.boot()
                .findModule("com.example.resolver")
                .isPresent();
        System.out.println("Provider module resolved: " + resolved);

        InetAddress address = InetAddress.getByName("localhost");
        System.out.println("localhost -> " + address.getHostAddress());
    }
}
```

`ModuleLayer.boot()` reflects the modules resolved in the boot module layer. The line `InetAddress.getByName("localhost")` triggers a lookup so we can observe when the SPI is used. The returned address may be IPv4 or IPv6 depending on system configuration; do not test by hardcoding `127.0.0.1`.

## 3. Compiling and Running with the Provider Module Explicitly Resolved

This example uses JDK 18 or a modern JDK featuring `java.net.spi.InetAddressResolverProvider`. Run these commands in the directory containing `src`:

```shell
javac --module-source-path src -d mods -m com.example.resolver,com.example.app
```

Then run:

```shell
java --module-path mods \
  --add-modules com.example.resolver \
  --show-module-resolution \
  --module com.example.app/com.example.app.Main
```

On Windows PowerShell, write the `java` command on **one line** (the `\` above is only a line-continuation marker for Unix-style shells):

```powershell
java --module-path mods --add-modules com.example.resolver --show-module-resolution --module com.example.app/com.example.app.Main
```

Look for these signs in the output:

```text
root com.example.app ...
root com.example.resolver ...
Provider module resolved: true
[resolver-demo] provider da duoc kich hoat
localhost -> 127.0.0.1
```

This is **sample output**, not an exact string match requirement: `--show-module-resolution` prints many more modules and dependency edges; the order between `System.out` and `System.err` can differ; and the `localhost` address may be IPv6.

Explanation of each piece of evidence:

1. `--module-path mods` makes both modules observable.
2. `--add-modules com.example.resolver` adds the provider module to the root modules so it is definitely resolved for this run, even though the application does not declare `requires com.example.resolver`.
3. `--show-module-resolution` shows that resolution included the provider module. The line `Provider module resolved: true` confirms this directly from the boot layer.
4. The message inside `get(Configuration)` shows the JDK instantiated the provider and retrieved its resolver when handling address resolution.

**Key takeaway:** `--show-module-resolution` and `findModule(...)` only verify **resolution**. To verify **activation**, you also need evidence from `get(...)` or observable custom resolver behavior. Having the module name in the graph is insufficient to prove the provider was selected, especially when multiple providers exist in the environment.

## 4. Why Placing the JAR/Module on the Module Path Alone Is Not Enough?

JPMS distinguishes between an **observable module** and a **module in the resolved graph**. If you only run:

```shell
java --module-path mods --module com.example.app/com.example.app.Main
```

you cannot assume the provider is always resolved simply because `mods` contains `com.example.resolver`. The actual set of resolved modules depends on root modules, `requires` edges, service binding mechanics, and how runtime images are built. Rely on `--show-module-resolution` or `ModuleLayer.boot()` to draw conclusions for a **specific run**.

To explicitly control the demo, use `--add-modules com.example.resolver`. When building a runtime image with `jlink`, ensure the provider module is included in the image via an explicit module list or a service binding option such as `--bind-services`, then re-verify in the target environment. Never treat a successful build as proof that the provider will be present in every runtime.

## 5. Checking and Troubleshooting Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `ModuleLayer.boot().findModule(...)` returns `false` | Provider module was not resolved. | Check `--module-path`, add `--add-modules com.example.resolver`, and inspect `--show-module-resolution`. |
| Reports `Module ... not found` | Wrong module name, wrong output location, or no valid module on module path. | Cross-check names in `module-info.java`, the `mods` layout, and the `javac` command. |
| Provider module is resolved, yet no message from `get(...)` | Lookup has not initialized the provider yet, another provider was selected, or the resolver was initialized earlier. | Run in a fresh JVM, call `InetAddress.getByName(...)`, and inspect other providers active at runtime. |
| Provider message appears, yet resolution results look unchanged | The example delegates via `configuration.builtinResolver()`. | This is expected; to test custom behavior, write a custom `InetAddressResolver` and test thoroughly. |
| Module fails to compile provider declaration | Wrong class name declared or class does not properly extend `InetAddressResolverProvider`. | Verify `provides ... with` against the exact package, class, and API signature. |

In real applications, diagnostic commands can be combined with integration tests that launch a fresh JVM process. Avoid depending on provider selection order when multiple providers are available, as you must not assume an order not guaranteed by the API contract. Also, address resolution results can be affected by caching; do not use multiple `getByName(...)` calls in the same JVM to draw conclusions about swapping providers mid-run.

## 6. Verification Exercises

1. Run the example with `--add-modules` and capture both pieces of evidence: the resolved module (`true`) and the message inside `get(...)`.
2. Re-run in a fresh JVM without `--add-modules`, observing `--show-module-resolution` and the value of `findModule(...)`. Record the actual output rather than assuming defaults across all JDKs/packaging modes.
3. Rename the provider module in `module-info.java`, update `--add-modules`, recompile, and explain why the **module name** is distinct from the **provider class** name after `with`.
4. Explain in words why `module com.example.app {}` is valid even though the application calls `InetAddress`, and why `exports com.example.resolver` is not needed to register this provider.

### Self-Check

**Q:** Does `provides ... with` cause every module on the module path to be loaded immediately?

**A:** No. The declaration registers the service implementation in the module descriptor; the module must still participate in a suitable resolution graph, and provider selection/instantiation happens via the SPI mechanism at runtime.

**Q:** Can `findModule(...) == true` be used to confirm that `get(Configuration)` was called?

**A:** No. `findModule(...)` confirms the module is present in the boot layer. A log message or actual behavior from the provider gives evidence that it was activated.

**Q:** Why does the example return `configuration.builtinResolver()`?

**A:** To focus on named-module registration and resolution on modern JDKs while preserving the JDK's address resolution mechanism in the example. It serves as a starting point before implementing `lookupByName(...)` and `lookupByAddress(...)` yourself.

## References

- JEP 418 — *Internet-Address Resolution SPI* (Java 18): https://openjdk.org/jeps/418
- Java SE API — `java.net.spi.InetAddressResolverProvider`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html
- Java Platform Module System — `provides`, `uses`, and module resolution: https://docs.oracle.com/en/java/javase/specs/jls/se25/html/jls-7.html#jls-7.7
