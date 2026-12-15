# Testing ServiceLoader: Missing Providers, Duplicate Configurations, and Failing Constructors

## 1. Testing objectives

`ServiceLoader` helps an application locate implementations (providers) of a service type without instantiating each class with `new`. For providers on the **classpath**, implementation class names are declared in the resource `META-INF/services/<fully-qualified binary name of service>`. This mechanism remains present and supported in modern Java.

The key when testing is not just "can a provider be loaded," but **accurately distinguishing three groups of scenarios**:

1. Provider **is not registered**: there is no descriptor for the service on the classpath visible to the class loader, or a valid descriptor contains no providers; iteration can return **empty**, without defaulting to an exception.
2. Descriptor **names a provider whose class does not exist/cannot be loaded**: this is a **broken configuration**, typically throwing `ServiceConfigurationError` when discovery is triggered.
3. A provider **is registered multiple times**: Java **ignores duplicate provider names** within a single file or across multiple configuration files for the same service. Duplicate entries **do not mean** creating multiple instances.
4. Provider **has a failing constructor**: when `ServiceLoader` instantiates the provider and its constructor throws an exception, iteration throws `ServiceConfigurationError`, typically preserving the original exception in `getCause()`.

These cases carry different operational meanings: **having no implementation** can be a valid state for an optional plugin; **having an invalid configuration** is a deployment bug needing investigation.

| Scenario | Test input | What to assert |
| --- | --- | --- |
| No provider registered | Class loader sees no `META-INF/services/lab.spi.Processor` | Iteration completes, provider count equals `0` |
| Non-existent class name | Descriptor lists `lab.providers.DoesNotExist` | Iteration throws `ServiceConfigurationError` |
| Duplicate names within one file and across two files | Same `lab.providers.GoodProcessor` appears multiple times | Only one corresponding provider is instantiated during traversal |
| Constructor throws exception | Descriptor lists `lab.providers.BadProcessor` whose constructor throws `IllegalStateException` | Iteration throws `ServiceConfigurationError`; `getCause()` is `IllegalStateException` |

**Scope:** the example runs entirely on the **classpath**, using `ServiceLoader.load(service, classLoader)` and provider descriptors under `META-INF/services`. Named modules have their own `uses`/`provides` semantics; do not mix `module-info.java` into this classpath fixture. Example code is compatible with **JDK 17 and later**.

## 2. Why build an isolated fixture for each scenario?

`ServiceLoader` reads resources visible to a **specific class loader**. If both the test application and dependencies place `META-INF/services` files on the same runtime classpath, results can be polluted by other pre-packaged plugins. Tests easily draw false conclusions if you only edit files in a source folder without checking the actual classpath.

Reliable approach:

- **Keep Java classes** in an output directory (`out`), yet **do not place test descriptors inside `out`**.
- Each test creates an **isolated resource directory** (e.g., `absent`, `missing`, `duplicate-1`, `duplicate-2`, `broken`).
- Create a fresh `URLClassLoader` per test and load descriptors strictly from that scenario's resource roots.
- Each scenario creates a fresh `ServiceLoader` via `load(service, classLoader)`, then **actually iterates** to force provider discovery and instantiation.
- Close the class loader, clean up temporary files, and raise failures clearly via `AssertionError` if results are wrong.

This fixture still uses the **standard API**; `URLClassLoader` is used to isolate test inputs inside a standard JVM. This mechanism still works on modern Java without relying on the old Java Extension Mechanism.

## 3. Contract and provider classes

Create the following directory layout:

~~~text
service-loader-cases/
└── src/
    └── lab/
        ├── spi/
        │   └── Processor.java
        ├── providers/
        │   ├── GoodProcessor.java
        │   └── BadProcessor.java
        └── app/
            └── ServiceLoaderCases.java
~~~

Do not pre-create `META-INF/services` inside `src`. The test program in Section 4 generates descriptors in a temporary directory for each case so tests do not depend on resources incidentally present in the environment.

### 3.1. Service contract

File `src/lab/spi/Processor.java`:

~~~java
package lab.spi;

public interface Processor {
    String process();
}
~~~

### 3.2. Valid provider with a constructor counter

File `src/lab/providers/GoodProcessor.java`:

~~~java
package lab.providers;

import lab.spi.Processor;

public final class GoodProcessor implements Processor {
    public static int instances;

    public GoodProcessor() {
        instances++;
    }

    @Override
    public String process() {
        return "OK";
    }
}
~~~

`instances` lets us assert not just the number of elements returned, but also **how many times the constructor ran** when duplicate registrations exist. In real systems, avoid using global static fields to track provider counts; here it serves strictly as an observation hook for a standalone test.

### 3.3. Provider with a failing constructor

File `src/lab/providers/BadProcessor.java`:

~~~java
package lab.providers;

import lab.spi.Processor;

public final class BadProcessor implements Processor {
    public BadProcessor() {
        throw new IllegalStateException("ctor boom");
    }

    @Override
    public String process() {
        return "never";
    }
}
~~~

This class is properly declared (`public`, implements `Processor`, public no-argument constructor). The failure occurs **inside the constructor**, demonstrating that even a valid descriptor and existing class can still fail at instantiation time.

## 4. Test program for the four scenarios with real assertions

File `src/lab/app/ServiceLoaderCases.java`:

~~~java
package lab.app;

import lab.spi.Processor;
import lab.providers.GoodProcessor;
import java.io.IOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Comparator;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;
import java.util.stream.Stream;

public final class ServiceLoaderCases {
    private static final String CONFIG =
            "META-INF/services/" + Processor.class.getName();

    private static Path config(Path root, String text) throws IOException {
        Path descriptor = root.resolve(CONFIG);
        Files.createDirectories(descriptor.getParent());
        Files.writeString(descriptor, text, StandardCharsets.UTF_8);
        return root;
    }

    private static URLClassLoader classLoader(Path... roots) throws IOException {
        URL[] urls = new URL[roots.length];
        for (int i = 0; i < roots.length; i++) {
            urls[i] = roots[i].toUri().toURL();
        }
        return new URLClassLoader(urls, Processor.class.getClassLoader());
    }

    private static int count(ClassLoader cl) {
        int n = 0;
        for (Processor provider : ServiceLoader.load(Processor.class, cl)) {
            if (!"OK".equals(provider.process())) {
                throw new AssertionError("Unexpected provider result");
            }
            n++;
        }
        return n;
    }

    private static void expectFailure(
            String label, ClassLoader cl, Class<? extends Throwable> cause) {
        try {
            count(cl);
        } catch (ServiceConfigurationError error) {
            if (cause != null && !cause.isInstance(error.getCause())) {
                throw new AssertionError("Wrong failure cause", error);
            }
            System.out.println(label + "=ServiceConfigurationError");
            return;
        }
        throw new AssertionError("Expected ServiceConfigurationError: " + label);
    }

    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("spi-test-");
        try {
            Path absent = Files.createDirectory(temp.resolve("absent"));
            Path missingClass = config(temp.resolve("missing"),
                    "lab.providers.DoesNotExist\n");
            Path first = config(temp.resolve("duplicate-1"),
                    "lab.providers.GoodProcessor\nlab.providers.GoodProcessor\n");
            Path second = config(temp.resolve("duplicate-2"),
                    "lab.providers.GoodProcessor\n");
            Path broken = config(temp.resolve("broken"),
                    "lab.providers.BadProcessor\n");

            try (URLClassLoader loader = classLoader(absent)) {
                if (count(loader) != 0) throw new AssertionError("Expected 0");
                System.out.println("absent=0");
            }
            try (URLClassLoader loader = classLoader(missingClass)) {
                expectFailure("missing class", loader, null);
            }
            GoodProcessor.instances = 0;
            try (URLClassLoader loader = classLoader(first, second)) {
                if (count(loader) != 1 || GoodProcessor.instances != 1) {
                    throw new AssertionError("Duplicate provider was instantiated");
                }
                System.out.println("duplicates=1");
            }
            try (URLClassLoader loader = classLoader(broken)) {
                expectFailure("bad constructor", loader, IllegalStateException.class);
            }
        } finally {
            try (Stream<Path> paths = Files.walk(temp)) {
                for (Path file : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(file);
                }
            }
        }
    }
}
~~~

### Explaining the test suite

**`CONFIG`:** built from `Processor.class.getName()`, so the resource name is strictly `META-INF/services/lab.spi.Processor`. That is the **service** identifier, not the provider class name. Configuration files must be UTF-8; `Files.writeString(..., StandardCharsets.UTF_8)` guarantees that.

**`classLoader(Path... roots)`:** `URLClassLoader` accepts one or more root directories containing descriptors. Setting the parent to `Processor.class.getClassLoader()` ensures provider classes and the service contract share the exact same Java type identity; if you accidentally load a duplicate copy of `Processor.class` in another class loader, the provider might not be assignable to the service type and the test would test the wrong thing.

**`count(ClassLoader)`:** the `for` loop actually invokes `ServiceLoader`'s iterator and uses each instance. Merely calling `ServiceLoader.load(...)` and concluding "no errors" would **miss lazy-loading failures**. The method also verifies the provider's `process()` behavior before returning the count.

**`expectFailure(...)`:** expects a `ServiceConfigurationError`; if none is thrown, it throws `AssertionError` to fail the test. For the failing constructor, it also checks the exact cause class via `error.getCause()`. When a provider class does not exist at all, `getCause()` may not carry information along one specific error path, so the test asserts the **contract error type** rather than relying on internal message strings.

**Duplicate-name scenario:** `duplicate-1` lists `GoodProcessor` twice; `duplicate-2` also registers that name. Both are added to the class loader to verify deduplication **both within one file and across files**. Asserting `count == 1` and `instances == 1` with a fresh class loader/ServiceLoader catches unintended duplicate instantiation.

**Cleanup:** `try-with-resources` closes `URLClassLoader`. The `finally` block deletes the temporary directory tree children-first. Each test run gets a fresh temporary path so runs do not collide; cleanup still runs even if an assertion fails.

## 5. Compiling, running, and exact output

Open a terminal in the `service-loader-cases` directory. These commands use `javac` built into JDK 17+; no Maven/Gradle or JUnit needed:

~~~bash
javac -encoding UTF-8 -d out src/lab/spi/Processor.java src/lab/providers/GoodProcessor.java src/lab/providers/BadProcessor.java src/lab/app/ServiceLoaderCases.java
java -cp out lab.app.ServiceLoaderCases
~~~

Output when all four assertions pass:

~~~text
absent=0
missing class=ServiceConfigurationError
duplicates=1
bad constructor=ServiceConfigurationError
~~~

If a discrepancy occurs (for example `duplicates=2` or the constructor fails to throw), the program throws `AssertionError` and exits unsuccessfully. Thus this is a **verification test suite**, not merely visual log output.

Run note: `out` holds the `.class` files compiled from the four sources above. **Do not copy a real descriptor for `lab.spi.Processor` into `out/META-INF/services`** when running this fixture, because if the parent class loader sees an unintended descriptor, the "absent" test will no longer be isolated. Each scenario's descriptor is generated by the program inside a temporary directory and attached only to its corresponding `URLClassLoader`.

### 5.1. Reading each result

- `absent=0`: resource root `absent` has no `META-INF/services/lab.spi.Processor`; no providers are discovered. This is the **empty registration** state, not a misdeclared provider.
- `missing class=ServiceConfigurationError`: config lists `lab.providers.DoesNotExist`, yet the class loader cannot load that class. Never interpret this case as "no providers."
- `duplicates=1`: identical registrations are recognized and skipped, so the valid provider appears only once during this traversal.
- `bad constructor=ServiceConfigurationError`: provider name and type are valid; during instantiation, the constructor throws `IllegalStateException("ctor boom")`, reported by `ServiceLoader` as a configuration error. The test verifies the cause via `getCause()`, without depending on error text.

## 6. API details that affect test accuracy

### 6.1. Errors can appear during traversal, not at `load()`

`ServiceLoader` works **lazily**: providers are located/loaded/instantiated when the iterator or processing stream demands them. Therefore, a test like the following is insufficient to prove valid configuration:

~~~java
// Does not necessarily load and instantiate providers yet:
ServiceLoader<Processor> loader = ServiceLoader.load(Processor.class);
~~~

To test a failing constructor, you must force the loader to **instantiate**. A `for (Processor p : loader)` loop is explicit. With the `stream()` API (since Java 9), the stream yields `ServiceLoader.Provider<Processor>` elements, and `Provider.get()` triggers instantiation. Simply counting descriptors/providers via stream **does not necessarily trigger constructors**; such a test for a failing constructor could report a false pass.

Example inside a method that already has `loader`:

~~~java
for (ServiceLoader.Provider<Processor> provider : loader.stream().toList()) {
    Processor instance = provider.get(); // forces provider instantiation
    System.out.println(instance.process());
}
~~~

This is an **illustrative snippet**, not a standalone Java file. With a descriptor pointing to `BadProcessor`, the error happens when the provider is instantiated; collecting provider types beforehand is not enough to assert constructor success.

### 6.2. `ServiceConfigurationError` is an `Error`

`ServiceConfigurationError` extends `java.lang.Error`, not `Exception`. Therefore `catch (Exception e)` will **not** catch it. In tests intentionally verifying broken SPI setups, using `catch (ServiceConfigurationError e)` or an equivalent assertion is right.

In real applications, do not automatically swallow this error and pretend no providers exist, as it can hide broken JARs, missing dependencies, or packaging gaps. When an error is severe, report the root cause and configuration context. Recovering and skipping broken providers after a `ServiceConfigurationError` is not guaranteed to succeed in every case; never design operational control flow around the iterator self-recovering.

### 6.3. Do not confuse caching with duplicate registration removal

Each `ServiceLoader` has a **cache of loaded providers**; `reload()` clears the cache. Deduplicating names across descriptors, on the other hand, is a rule of **provider discovery**. They are related yet not identical:

- Iterating the **same** `ServiceLoader` again can return cached instances; that does not prove the config file had duplicates.
- A test checking duplicate names should create a new `ServiceLoader`, a clean class loader, and count instantiations as in the example.
- `reload()` can cause providers to be instantiated again on traversal, yet **does not automatically update the runtime classpath** or make classes just added on disk visible to the current class loader.
- Separate `ServiceLoader` instances have separate caches; there is no guarantee a provider class has only one instance across the entire JVM.

### 6.4. Provider ordering and multiple configuration files

Within a single descriptor, provider names are processed in listed order. When descriptors span **multiple resource roots/JARs**, resource order depends on how the class loader returns URLs. Do not write assertions assuming invariant order across two JARs when the test's goal is merely checking **deduplication**.

If you want to test exact business-meaningful ordering, define a deterministic selection rule yourself (such as ID/priority in the contract) and test that rule rather than relying on classpath order.

### 6.5. Class loaders are part of the test input

If tests run in an IDE, Gradle, or another plugin framework, the thread context class loader may see more service descriptors than expected. To make inputs explicit, examples use the overload:

~~~java
ServiceLoader<Processor> loader =
        ServiceLoader.load(Processor.class, explicitlyChosenClassLoader);
~~~

This is an **illustrative snippet**; `explicitlyChosenClassLoader` must be an existing `ClassLoader` variable in the method. In this lab, `classLoader(...)` builds a `ClassLoader` strictly from fixture resource roots. Verify **both the configuration source and the ability to load provider classes**: having a descriptor is not enough if the provider class lies outside the lookup scope.

## 7. Extending the test suite into real projects

Valuable additional scenarios when a service is critical to the product:

| Additional case | Fixture | Required assertion |
| --- | --- | --- |
| Provider class does not implement service | Descriptor points to a class not assignable to the interface | `ServiceConfigurationError` on load |
| Non-public or missing no-arg constructor | **Classpath** provider lacks a public no-arg constructor | `ServiceConfigurationError` |
| Malformed descriptor | UTF-8 file contains invalid provider name | `ServiceConfigurationError` on parse |
| Good provider followed by failing provider | One descriptor registers a valid provider first, then a broken provider | Some instances may be received before failing; assert error upon reaching broken provider |
| Resource omitted from JAR packaging | Test artifact lacks `META-INF/services/<service>` at classpath root | No provider discovered from that artifact |
| Fat/shaded JAR drops descriptors | Two libraries share the service file name; merged build keeps only one | Inspect final descriptor and assert all required providers remain |

Real integration tests should construct the classpath from the **final artifact**, especially if the build uses shading/relocation plugins. Having a valid resource file in `src/main/resources` does not prove it survives intact in the deployed JAR.

With JUnit Jupiter (JUnit 5), you can use `assertThrows(ServiceConfigurationError.class, () -> { ... })`, provided the lambda body **actually iterates or instantiates providers**. Do not test for the exception merely by calling `ServiceLoader.load(...)`. When using `assertEquals(0, ...)` for unregistered cases, iterate through the loader completely; never use `loader != null` to conclude providers exist.

### 7.1. How to check whether a descriptor was actually found?

The following snippet can be placed in a Java method for diagnostics (required imports: `java.util.Enumeration`, `java.net.URL`, `java.io.IOException`):

~~~java
String path = "META-INF/services/" + Processor.class.getName();
Enumeration<URL> found = someClassLoader.getResources(path);
while (found.hasMoreElements()) {
    System.out.println(found.nextElement());
}
~~~

`someClassLoader` is the class loader to inspect, not a predefined program variable. The snippet can throw `IOException`. It helps confirm which descriptor URLs the class loader locates, though **it does not replace** verifying that provider classes can actually be loaded and instantiated.

## 8. Common mistakes and how to avoid them

1. **Conflating "no configuration file" with "file exists but provider class is missing."** The former normally yields empty results; the latter is a configuration error that must be caught.
2. **Calling only `load()` and treating the test as passed.** Due to lazy loading, you must iterate or call `Provider.get()` to catch instantiation errors.
3. **Using `catch (Exception)` to catch `ServiceConfigurationError`.** It is an `Error`; tests should catch the exact type being verified.
4. **Counting instantiations after re-iterating the same loader** without accounting for caching. Create a new fixture/loader or explicitly target caching as what you intend to test.
5. **Treating duplicate configuration entries as an error by default.** The API ignores duplicate provider class names within or across descriptors; tests should verify the resulting provider count.
6. **Asserting provider order across multiple JARs.** Resource lookup order depends on the class loader, so assert only application-defined business requirements.
7. **Letting all tests share the main application classpath** and accidentally discovering providers from other dependencies. Isolate each scenario's descriptors with a dedicated class loader.
8. **Comparing exact internal exception message strings.** They can change across versions or contexts. Assert **error type, cause, provider count, and observable behavior**.
9. **Failing to test the real deployment artifact.** When a build merges multiple service descriptors, confirm every provider line remains in `META-INF/services` inside the final JAR.

## 9. Self-practice exercises

**Exercise 1.** No configuration exists for `lab.spi.Processor`. Will `ServiceLoader.load(Processor.class, cl)` always throw `ServiceConfigurationError` immediately?

**Answer:** No. When no registered provider is visible to the class loader, normal iteration returns no elements; `ServiceLoader` does not require throwing an error merely because provider count is 0.

**Exercise 2.** One descriptor has three lines naming `lab.providers.GoodProcessor`. Another descriptor also contains that line. Using the Section 4 fixture, what are the provider count and constructor execution count?

**Answer:** One matching provider and one constructor execution during traversal of a fresh ServiceLoader. Duplicate names are ignored rather than creating four providers.

**Exercise 3.** A descriptor properly names `BadProcessor`, whose constructor throws `IllegalStateException`. Which error type does the consumer receive during iteration? Where can the root cause be found?

**Answer:** `ServiceConfigurationError`. `getCause()` lets you inspect `IllegalStateException` in this specific scenario.

**Exercise 4.** Is `ServiceLoader.load(Processor.class).stream().count() > 0` sufficient to assert that all provider constructors ran successfully?

**Answer:** No. `stream()` is a stream of `Provider<S>` metadata; to test instantiation you must call `Provider.get()` or iterate via `ServiceLoader`'s iterator.

**Exercise 5.** Why should error test cases use a new class loader and isolated resource fixtures?

**Answer:** To intentionally isolate descriptors, avoiding interference from external classpath resources and from the cache of a previously iterated ServiceLoader.

## 10. Current API documentation

- [Oracle Java SE 26 — `java.util.ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): provider-configuration files, duplicate names, lazy loading, error conditions, caching, and class loaders.
- [Oracle Java SE 26 — `ServiceConfigurationError`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceConfigurationError.html): error type for failed provider lookup/load/instantiation scenarios.
- [Oracle Java SE 17 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): contract reference still applicable when running examples on Java 17+.

The principles and tests in this lesson use currently supported APIs. Deprecated Java extension directory mechanisms or legacy provider deployment tools are not required.
