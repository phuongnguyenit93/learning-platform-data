# ServiceLoader: Multiple Providers and Application Selection Policies

## 1. The problem: finding multiple providers does not tell you which one to pick

In the Java SPI (Service Provider Interface) architecture, a **service** is a shared contract (usually an `interface` or abstract class), a **provider** is an implementation of that contract, and the **application** is the service consumer. `java.util.ServiceLoader<S>` lets the application **discover and load providers present in the runtime environment** without hardcoding a list of implementation classes.

For example, a report-export application has `TextFormatter` implementations for plain text, uppercase text, and bracketed text. All three may exist simultaneously on the classpath or module path. In that situation:

- `ServiceLoader.load(TextFormatter.class)` creates a loader for **one service type**, which can find **0, 1, or multiple providers**.
- Iterating `for (TextFormatter p : loader)` yields provider objects sequentially as needed; `loader.stream()` provides `ServiceLoader.Provider<TextFormatter>` to inspect provider info and call `get()` when an object is needed.
- **ServiceLoader handles the discovery mechanism, not business policy**: the application must determine which provider fits configuration, capabilities, features, priority, and rules when a unique match is not found.

Separating the two responsibilities:

~~~text
Classpath / Module path
       ↓
ServiceLoader discovers available providers
       ↓
Application checks identity, capabilities, and conditions
       ↓
Application applies an explicit selection policy
       ↓
One provider is selected, multiple providers collaborate,
or an error is reported transparently
~~~

Do not assume that "whichever provider appears first is best" or that "ServiceLoader picks a default implementation on its own."

## 2. When multiple providers coexist: what is guaranteed?

### 2.1. Multiple providers can supply the same interface

Independent providers can implement the same service. On the **classpath**, `META-INF/services/<fully-qualified-service-name>` resource files declare provider class names. In **named modules**, each provider module declares `provides ... with ...` in `module-info.java`; the consuming module declares `uses ...`. Both are current Java mechanisms.

Providers can reside in different JARs or modules, as long as the respective loading environment can see them. Duplicate entries of the same provider class in classpath configuration declarations can be skipped by ServiceLoader; that **does not resolve conflicts between two different provider classes claiming the same business identifier**.

### 2.2. Discovery order is not a priority policy

ServiceLoader has ordering rules per discovery source (module/class loader/configuration file), yet **no universal business priority order**. In particular, the order of modules in the same layer is unspecified; on the classpath, the discovery order of configuration files depends on `ClassLoader.getResources()`, the environment, and packaging.

Therefore:

- `loader.findFirst()` only picks the **first provider in the current discovery order**. Use it when "any valid implementation is fine" or the contract explicitly defines order invariance; **do not use it to pick a business-preferred backend**.
- Line order within a single `META-INF/services` file may contribute to discovery order from that file, **but creates no system-wide ordering guarantee** when an application has multiple JARs/modules.
- `stream().findFirst()` also does not establish a selection policy; changing dependencies or module layers can change which provider is encountered first.
- For deterministic results, **filter and select by explicit key/criteria**; if ranking is needed, use a scoring rule with predefined tie-breaking or tie errors.

## 3. Practical selection policies

| Policy | How it decides | Best suited when | What must be specified |
| --- | --- | --- | --- |
| **By configured ID** | Read `provider.id` from config; take the provider whose `id()` matches | Backends, formatters, or payment adapters are chosen explicitly | Unique IDs, missing ID, invalid ID |
| **By capability** | Pick a provider supporting the input/request type (`supports(...)`) | Codecs, parsers, or drivers have varying support ranges | No matching provider, multiple matching providers |
| **By priority** | Filter matching providers, take highest/lowest `priority` score per contract | Selecting the optimal implementation under a fixed policy | Priority direction and tie handling |
| **Config + fallback** | Try the configured provider; switch to backup only if policy permits | Application needs controlled fallback | Allowed fallback conditions, logging, avoiding hidden errors |
| **Use all providers** | Iterate all to register, dispatch events, or process in a pipeline | Independent plugins must all participate | Ordering, per-plugin errors, duplicate effects, idempotency |

A typical policy should be written as a testable contract:

1. Find providers the application is actually permitted to use that support the current request.
2. Prefer an **explicitly configured ID** if present; if the ID does not exist, report an error or fall back as specified rather than picking a random provider.
3. If scoring is used, evaluate over **the same set of valid candidates**. Auto-select only when a unique winner exists; if two providers tie for highest score, apply a clear tie-breaker (such as ascending ID) **or** report an ambiguous configuration.
4. If no provider exists, choose an application-**explicitly supplied** default or fail with a clear error message.
5. Record the chosen provider (ID, version, environment) to aid incident troubleshooting; no need to expose sensitive data in logs.

**Distinguish discovery errors from selection errors:** `ServiceConfigurationError` can arise from broken provider declarations, unloadable classes, or instantiation failures. "No provider satisfies policy" is an application-defined business error. These two should be handled differently.

## 4. Java 17+ example: three providers, unique selection by ID

The complete example below illustrates **an application with multiple providers** and the policy "select by user-supplied ID, rejecting duplicate IDs and non-existent IDs." All classes are in package `demo`. The provider configuration file must be placed at the proper resource path when running on the classpath.

Project layout:

~~~text
service-loader-demo/
├── src/
│   └── demo/
│       ├── TextFormatter.java
│       ├── PlainFormatter.java
│       ├── UpperFormatter.java
│       ├── BracketFormatter.java
│       └── App.java
└── resources/
    └── META-INF/
        └── services/
            └── demo.TextFormatter
~~~

### 4.1. Defining the service contract

`src/demo/TextFormatter.java`:

~~~java
package demo;

public interface TextFormatter {
    String id();                 // Stable, unique ID within the application
    String format(String input);
}
~~~

ID belongs to the application contract, not a mandatory field of `ServiceLoader`. Putting ID on the SPI keeps the selection policy **independent of class names or JAR order**.

### 4.2. Three independent providers

`src/demo/PlainFormatter.java`:

~~~java
package demo;

public final class PlainFormatter implements TextFormatter {
    public String id() { return "plain"; }
    public String format(String input) { return input; }
}
~~~

`src/demo/UpperFormatter.java`:

~~~java
package demo;

import java.util.Locale;

public final class UpperFormatter implements TextFormatter {
    public String id() { return "upper"; }
    public String format(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
~~~

`src/demo/BracketFormatter.java`:

~~~java
package demo;

public final class BracketFormatter implements TextFormatter {
    public String id() { return "bracket"; }
    public String format(String input) {
        return "[" + input + "]";
    }
}
~~~

The providers are `public` classes with Java-generated public no-argument constructors. That matches the requirement for **classpath** provider registration in this example.

### 4.3. Registering the providers on the classpath

Create a UTF-8 file named exactly `resources/META-INF/services/demo.TextFormatter` with the full contents:

~~~text
demo.PlainFormatter
demo.UpperFormatter
demo.BracketFormatter
~~~

The file name is the fully qualified binary name of the **service**, while each line is the fully qualified binary name of a **provider class**. The file must appear under `META-INF/services` at the classpath root (or inside the JAR) at runtime. Compiling `.java` files without packaging this resource will prevent the application from discovering the providers from the classpath.

### 4.4. Application selecting by ID and checking for conflicts

`src/demo/App.java`:

~~~java
package demo;

import java.util.Map;
import java.util.Objects;
import java.util.ServiceLoader;
import java.util.TreeMap;

public final class App {
    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java -cp out demo.App <provider-id>");
        }

        // TreeMap keeps ID listing order deterministic,
        // independent of ServiceLoader provider discovery order.
        Map<String, TextFormatter> candidates = new TreeMap<>();

        for (TextFormatter provider : ServiceLoader.load(TextFormatter.class)) {
            String id = Objects.requireNonNull(
                    provider.id(), "Provider id must not be null");
            if (id.isBlank()) {
                throw new IllegalStateException("Blank provider id");
            }

            TextFormatter old = candidates.putIfAbsent(id, provider);
            if (old != null) {
                throw new IllegalStateException("Duplicate provider id: " + id);
            }
        }

        if (candidates.isEmpty()) {
            throw new IllegalStateException("No TextFormatter providers");
        }

        TextFormatter selected = candidates.get(args[0]);
        if (selected == null) {
            throw new IllegalArgumentException(
                    "Unknown provider id: " + args[0]
                    + "; available: " + candidates.keySet());
        }

        System.out.println("Available: " + candidates.keySet());
        System.out.println("Selected: " + selected.id());
        System.out.println("Output: " + selected.format("Hello Java"));
    }
}
~~~

**Why iterate all of them?** The policy must inspect all candidates to detect duplicate IDs; calling only `findFirst()` would miss hidden conflicts. `TreeMap` sorts **when listing IDs**, without altering ServiceLoader's internal discovery order. `putIfAbsent` catches **two distinct providers declaring the same ID**, which is an application-level check.

**Compile and run:** in the `service-loader-demo` directory, create `out`, then execute (one command per step):

~~~sh
mkdir out
javac -d out src/demo/TextFormatter.java src/demo/PlainFormatter.java src/demo/UpperFormatter.java src/demo/BracketFormatter.java src/demo/App.java
~~~

Copy the resource so the path `out/META-INF/services/demo.TextFormatter` exists.

On Linux/macOS:

~~~sh
cp -R resources/META-INF out/
~~~

On Windows PowerShell:

~~~powershell
Copy-Item -Recurse -Path resources/META-INF -Destination out
~~~

Run with the requested provider:

~~~sh
java -cp out demo.App upper
~~~

Exact result (compiled and run):

~~~text
Available: [bracket, plain, upper]
Selected: upper
Output: HELLO JAVA
~~~

If changed to `java -cp out demo.App bracket`:

~~~text
Available: [bracket, plain, upper]
Selected: bracket
Output: [Hello Java]
~~~

The `Available` list sorting is handled by `TreeMap`, so the output does not depend on which provider ServiceLoader happened to find first.

## 5. Beyond ID-only selection: capability and priority policies

In real applications, a service can extend its contract with capability-describing methods such as `supports(MediaType)`, `priority()`, `version()`, or configuration metadata. These are **application-designed APIs**, not built-in `ServiceLoader` methods.

Suppose three providers all handle `image/png`:

| ID | Supports PNG? | Application-defined priority score |
| --- | --- | ---: |
| `png-fast` | Yes | 90 |
| `png-safe` | Yes | 80 |
| `jpeg-only` | No | 100 |

If the policy is "supports PNG, then take the highest score," the application must **filter `supports(PNG)` first**, and only then compare scores. Provider `jpeg-only` is disqualified despite its higher score; the winner is `png-fast`. If two compatible providers both score 90, there must be a **tie-breaking rule**: for example, picking the lexicographically smallest ID **only if that is the published policy**, or throwing an error so the operator specifies a provider unambiguously.

For systems with fallback, distinguish:

- **Configured provider not found:** can use a clearly defined `defaultProviderId` if business rules permit.
- **Provider found but does not support the request:** can try the next provider in a configured list; log the reason for skipping.
- **Provider fails to instantiate or execute:** do not automatically swallow the error and switch providers if the operation has side effects (writing data, payments, external requests); retry/fallback must respect business semantics and idempotency.

If **all** providers must run (for example, multiple independent validation plugins), that is an orchestration policy, not a "select one" policy. The application must control execution order, latency, result aggregation, and behavior when one plugin fails.

## 6. `iterator()`, `stream()`, and instantiation timing

The two ways of obtaining providers serve different goals:

~~~java
ServiceLoader<TextFormatter> loader =
        ServiceLoader.load(TextFormatter.class);

// Iterate instances: each provider is retrieved/instantiated as reached.
for (TextFormatter formatter : loader) {
    System.out.println(formatter.id());
}

// Iterate Provider descriptors: can inspect type before calling get().
loader.stream()
        .map(provider -> provider.type().getName())
        .sorted()
        .forEach(System.out::println);
~~~

This is an **illustrative snippet placed in a program containing the classes from Section 4**, not a standalone `.java` file. With `stream()`, elements are `ServiceLoader.Provider<S>`; `provider.type()` reports the exposed type, while `provider.get()` retrieves/instantiates the object. Types or annotations can be used to filter **before instantiating heavy objects**. Note: when a named module's provider uses a static `provider()` factory, `type()` represents the *returned* provider type, not necessarily the factory class listed in `provides`.

`ServiceLoader` locates and loads providers **lazily** during iteration while caching loaded providers **per ServiceLoader instance**. Therefore:

- Creating a loader does not mean all providers are already instantiated.
- Full traversal as in the duplicate-ID check causes providers to be used/instantiated; avoid expensive constructors, network calls, or unnecessary side effects.
- `loader.reload()` **clears that loader's provider cache** so subsequent traversals re-locate/re-load; it **does not load additional JARs, alter the classpath, or create a ModuleLayer**. Conditions making new providers visible must be managed separately by the class-loading system.
- After `reload()`, discard old iterators/streams and create a new traversal; never use multiple threads concurrently on the same `ServiceLoader` because it is **not thread-safe**.

If selection must happen before instantiating an expensive provider, put selection metadata in annotations/types or use a **provider factory** SPI with lightweight metadata; create heavy resources only after selection. Calling `id()` on an instance as in the simple example requires instantiating the object to read its ID.

## 7. Classpath and named modules: different registration, selection policy still belongs to the app

The runnable example in Section 4 uses the **classpath** with `META-INF/services/demo.TextFormatter`. In a JPMS (**named modules**) application, organize the service module, application module, and provider modules. Illustrating `module-info.java` directives (not a standalone runnable set of files):

~~~java
// Module publishing the interface: com.example.format.api
module com.example.format.api {
    exports com.example.format.spi;
}

// Application module: com.example.format.app
module com.example.format.app {
    requires com.example.format.api;
    uses com.example.format.spi.TextFormatter;
}

// Module containing a provider: com.example.format.upper
module com.example.format.upper {
    requires com.example.format.api;
    provides com.example.format.spi.TextFormatter
            with com.example.format.upper.UpperFormatter;
}
~~~

Each `module { ... }` block above belongs in **its own `module-info.java` file within its respective module**. They illustrate different module/package names from `demo` in the classpath example; in a real implementation, code and package names must match. A provider module need not export its implementation package. From the application's side, `ServiceLoader.load(TextFormatter.class)` still locates providers appropriate to the loading environment; **ID/capability/priority rules remain implemented by the application**.

When an application has multiple class loaders (servers, plugin systems), `ServiceLoader.load(ServiceType.class)` uses the **thread context class loader**. To control discovery scope, use `load(ServiceType.class, classLoader)`; for custom module layers, use `load(moduleLayer, ServiceType.class)`. Choosing a class loader/layer is an architectural decision; it does not replace the selection policy among providers within that scope.

## 8. Error checking, operations, and safety with multiple plugins

**Scenarios that must be tested:**

1. **Zero providers discovered:** wrong configuration, unpackaged resource, provider module absent at runtime. The application should report the cause and relevant dependencies; fall back only if specified.
2. **Multiple providers with the same business ID:** report the conflict explicitly, like `Duplicate provider id` in the example. ServiceLoader has no knowledge of `id()`'s uniqueness contract.
3. **Requested ID does not exist:** report the invalid ID and valid IDs; do not silently fall back to `findFirst()`.
4. **Malformed provider or broken instantiation:** `ServiceConfigurationError` can occur **while iterating** `iterator()/stream()`, not only at `ServiceLoader.load(...)`; log both the root cause and deployment details.
5. **Tied scores:** test the published tie-breaker or ambiguity error; do not leave it to JAR/module order.
6. **Adding/removing providers at runtime:** re-evaluate class loader/module layer scope and caching. Do not treat `reload()` as a complete automatic hot-plug mechanism.
7. **Performance and side effects:** provider constructors can execute third-party code. Deploy plugins only from trusted sources, keep initialization contracts simple, and run health checks at business boundaries.
8. **Multithreading:** do not share one `ServiceLoader` for concurrent iteration/reload across threads; if needed, discover and finalize selection at startup and manage the selected provider's lifecycle. Provider thread safety must be evaluated separately.

A useful regression test is to **reverse the declaration order of the three providers** in `META-INF/services/demo.TextFormatter` and re-run `demo.App upper`. The selection must still be `upper`; `Available` must still be `[bracket, plain, upper]`. This proves the application selects by the ID contract rather than accidentally relying on configuration order.

## 9. Self-check questions

**Question 1:** Two JARs declare two different providers, both with `id() = "fast"`. Should `findFirst()` be used to "work around" the conflict?  
**Answer:** No. The application must handle duplicate IDs per policy, such as rejecting the configuration and requiring renaming an ID or removing one provider.

**Question 2:** One provider has a high priority score yet does not support the requested format; which provider wins?  
**Answer:** Compare scores only among providers that pass `supports(...)`. A provider that does not support the request is excluded despite a high score.

**Question 3:** Does `loader.reload()` automatically load a JAR newly copied to disk?  
**Answer:** No. It clears ServiceLoader's cache; whether new classes/modules appear still depends on how the class loader or module layer is configured and managed.

**Key takeaway:** `ServiceLoader` helps **discover and load multiple implementations**, while the application must **design transparent, reproducible selection rules**: validity filters, priority criteria, conflict handling, fallback, and error reporting. Never turn discovery order into business priority order.

### References

- [Oracle Java SE 26 API — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): SPI design, multi-provider implementations, registration, lookup order, laziness/caching, errors, and multithreading.
- [Oracle Java SE 26 API — ServiceLoader.Provider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html): `type()` and `get()`.
