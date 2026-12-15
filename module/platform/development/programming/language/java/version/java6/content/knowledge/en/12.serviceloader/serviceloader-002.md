# Defining Service Types and Implementations in ServiceLoader (Java 17+)

`java.util.ServiceLoader<S>` is Java's standard API for **discovering and instantiating registered implementations** for a service type. The API was introduced in Java 6 and is still used in modern Java, including applications running on the **classpath** and applications using the **Java Platform Module System (JPMS)**.

The core idea of this lesson: **define the service type (contract), implement the provider, register the provider, and let the consumer depend only on the contract**. A class that merely `implements` an interface is not automatically discovered by ServiceLoader.

```text
Consumer ------> Service type <------ Provider A
      |                 ^             Provider B
      |                 |
      +---- ServiceLoader finds providers per runtime configuration
```

## 1. Three roles to distinguish

| Role | What is it? | Responsibility |
| --- | --- | --- |
| **Service type** | An `interface` or `abstract class` representing a service | Defines the methods and rules that all implementations obey |
| **Service provider** | A class or provider factory that produces a service object | Implements the contract and is registered for ServiceLoader discovery |
| **Consumer** | Code that uses one or more providers | Selects an implementation per business requirements, handles missing providers/instantiation errors |

A **service** in ServiceLoader is represented by a single Java type, usually an interface. A service type can be an abstract class if shared behavior is needed, but an interface makes it easy to keep the API small and implementation-independent. A service type is **not** an object instance or a "service" running over the network; it is a type contract in Java.

**ServiceLoader is a Service Provider Interface (SPI) mechanism**. It does not automatically perform full dependency injection, manage the lifecycle of a plugin system, choose the best provider, or scan all available classes.

## 2. Designing a good service type

Suppose an application needs to select a greeting generator by language. Create the API:

**`src/com/example/api/GreetingService.java`**

```java
package com.example.api;

public interface GreetingService {
    String languageTag();
    String greet(String name);
}
```

`greet` is the shared functionality; `languageTag` is metadata so the consumer can select a provider. ServiceLoader does not automatically understand languages, priority, or request-handling capability; the application itself must decide based on the contract.

### Important design rules

1. **Keep the API implementation-independent:** the contract imports no vendor-specific classes. Consumers compile only against the API; swapping providers does not force consumer changes.
2. **Define inputs and outputs clearly:** specify how `null`, empty strings, invalid data, possible exceptions, and return conditions are handled.
3. **Keep the contract consistent:** two providers must obey the same method semantics. `greet` should not unexpectedly delete files or send network requests if the contract only promises string formatting.
4. **Support selection when multiple providers exist:** metadata such as `id()`, `languageTag()`, `supports(Format)`, or `priority()` should have clearly defined meaning instead of relying on arbitrary order.
5. **Design a stable API:** adding an abstract method to an interface can break existing implementations. Use versioning, compatibility tests, and consider default methods when clearly justified.
6. **Document thread safety:** ServiceLoader does not make provider objects automatically safe to share across threads. Implementations must adhere to the published contract.
7. **Do not bloat the interface:** if each provider only supports a subset, consider splitting into multiple smaller service types instead of having many methods throw `UnsupportedOperationException`.

A provider may have additional internal methods, dependencies, configuration, or caches. The consumer should not need to know those details if they are not part of the contract.

## 3. Writing an implementation that fits the contract

A provider on the **classpath** is typically a `public` class implementing the interface with a **`public` no-argument constructor**.

**`src/com/example/provider/EnglishGreeting.java`**

```java
package com.example.provider;

import com.example.api.GreetingService;

public final class EnglishGreeting implements GreetingService {
    public EnglishGreeting() {
    }

    @Override
    public String languageTag() {
        return "en";
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

Why is it designed this way?

- `implements GreetingService` lets the compiler verify the contract's methods.
- A `public` class and `public` no-arg constructor allow ServiceLoader to instantiate it via **provider constructor**.
- `final` is a choice to restrict subclassing this implementation; it is **not required** by ServiceLoader.
- The constructor here needs no parameters. `ServiceLoader` does not automatically infer how to inject arbitrary dependencies into parameterized constructors.
- The `languageTag()` method provides selection capability; `greet()` provides the actual functionality.

**Note:** According to the ServiceLoader documentation, a provider type must be `public` and must not be an *inner class*. Top-level classes are easy to read and package. Whether a provider has state, caches, clients, or mutable data is not managed by ServiceLoader; it must be designed separately.

## 4. Registering on the classpath with `META-INF/services`

When running an application without explicit named modules, providers must be declared in a **service configuration file**:

```text
META-INF/services/<fully-qualified-service-type>
```

For the `GreetingService` example, the exact file name is:

```text
META-INF/services/com.example.api.GreetingService
```

The file contents are a list of **fully qualified provider class names**, one per line:

```text
com.example.provider.EnglishGreeting
```

Key rules:

- The file name is the fully qualified name of the **service type**, while each line inside is an **implementation** class name.
- The file is UTF-8 encoded; blank lines and comments starting with `#` are allowed. Duplicate provider names in metadata are ignored.
- The resource must actually reside in the output directory or JAR **on the runtime classpath**; placing it only in the source directory is not enough.
- The provider must be visible to the class loader performing the lookup, be a subtype of the service in provider-constructor mode, and have a qualifying constructor.
- Do not confuse this with `module-info.java`: that is the registration mechanism for **explicit named modules**, covered in Section 6.

### Complete classpath example, runnable on Java 17+

Create these exact files inside the `classpath-demo` directory:

```text
classpath-demo/
  src/
    com/example/api/GreetingService.java
    com/example/provider/EnglishGreeting.java
    com/example/app/Main.java
    META-INF/services/com.example.api.GreetingService
```

The contents of `GreetingService.java` and `EnglishGreeting.java` are the two complete files from Sections 2 and 3. Add the consumer:

**`src/com/example/app/Main.java`**

```java
package com.example.app;

import com.example.api.GreetingService;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
                ServiceLoader.load(GreetingService.class);

        boolean found = false;
        for (GreetingService provider : loader) {
            if ("en".equals(provider.languageTag())) {
                System.out.println(provider.greet("Lan"));
                found = true;
                break;
            }
        }
        if (!found) {
            throw new IllegalStateException("No English provider");
        }
    }
}
```

Notable point: `Main` imports `GreetingService` and `ServiceLoader`; it **does not import or call `new EnglishGreeting()`**. Provider creation is determined by ServiceLoader and runtime configuration.

From the `classpath-demo` directory, run with Bash:

```bash
mkdir -p out
javac -encoding UTF-8 -d out src/com/example/api/GreetingService.java src/com/example/provider/EnglishGreeting.java src/com/example/app/Main.java
cp -R src/META-INF out/
java -cp out com.example.app.Main
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 -d out src/com/example/api/GreetingService.java src/com/example/provider/EnglishGreeting.java src/com/example/app/Main.java
Copy-Item -Recurse -Force src/META-INF out/
java -cp out com.example.app.Main
```

**Exact stdout:**

```text
Hello, Lan!
```

`javac` compiles the classes into `out`. `cp` or `Copy-Item` copies the `META-INF` directory so ServiceLoader can locate the provider. If you omit the copy step, the program still compiles, but no provider is found at runtime in this example; the consumer throws `IllegalStateException`.

In real projects, the API, implementation, and app can be split into separate JARs. The provider JAR must contain the `META-INF/services/...` resource and the implementation class; build tools such as Maven/Gradle must package resources at the proper path. Quickly inspect with `jar tf provider.jar`.

## 5. When does ServiceLoader instantiate objects?

`ServiceLoader.load(GreetingService.class)` creates a loader; it does not guarantee that every provider is instantiated at that line. Locating and instantiating providers happens **lazily** when the consumer iterates via `iterator()`, `for-each`, `findFirst()`, or processes `stream()`.

- When no provider is found, iterating returns no implementations. This is not automatically a `ServiceLoader` error; the consumer must have a fallback or report an error if business rules require one.
- When multiple providers exist, ServiceLoader may return multiple implementations; the order across sources/modules **should not be used as the default selection policy**.
- Loaded providers are cached per loader instance. `reload()` clears the cache so the next iteration searches for providers again.
- If metadata is invalid, a provider cannot be loaded, the constructor is invalid, or the factory fails, Java may throw `ServiceConfigurationError` during iteration/loading.
- `ServiceLoader` is not thread-safe; do not share a single loader instance across multiple threads without an appropriate synchronization strategy.
- `ServiceLoader.load(ServiceType.class)` uses the thread's context class loader per the API contract. In plugin/container environments, the class loader and resource location can determine which providers are found.

If the service has multiple providers, use interface metadata to choose:

```java
// Illustrative snippet to place in the consumer when GreetingService exists.
GreetingService selected = ServiceLoader
        .load(GreetingService.class)
        .stream()
        .map(ServiceLoader.Provider::get)
        .filter(p -> "en".equals(p.languageTag()))
        .findFirst()
        .orElseThrow(() ->
                new IllegalStateException("No English provider"));
```

The snippet above uses `ServiceLoader.stream()`, available since Java 9 and still useful on Java 17+. In practice, if you only need metadata about the provider class without instantiating it yet, you can inspect `Provider::type` before calling `Provider::get`. However, with a provider factory method in a named module, `type()` describes the factory's return type, not necessarily the factory class declared in `provides`.

## 6. Defining services and implementations with Java modules

JPMS (Java 9+) brings the SPI mechanism into **module descriptors**. With explicit named modules:

- The **API** module `exports` the package containing the service type.
- The **provider** module `requires` the API and registers `provides ServiceType with ProviderClass`.
- The **consumer** module `requires` the API and declares `uses ServiceType`.
- The consumer **does not need** `requires` on the implementation module; service binding can pull matching providers into the module graph.

### Complete modular example (Java 17+)

This is a **separate project** from the classpath example in Section 4.

```text
module-demo/
  src/
    com.example.greet.api/
      module-info.java
      com/example/greet/api/Greeting.java
    com.example.greet.provider/
      module-info.java
      com/example/greet/provider/VietnameseGreeting.java
    com.example.greet.app/
      module-info.java
      com/example/greet/app/Main.java
```

**`src/com.example.greet.api/module-info.java`**

```java
module com.example.greet.api {
    exports com.example.greet.api;
}
```

**`src/com.example.greet.api/com/example/greet/api/Greeting.java`**

```java
package com.example.greet.api;

public interface Greeting {
    String greet(String name);
}
```

**`src/com.example.greet.provider/module-info.java`**

```java
module com.example.greet.provider {
    requires com.example.greet.api;
    provides com.example.greet.api.Greeting
            with com.example.greet.provider.VietnameseGreeting;
}
```

**`src/com.example.greet.provider/com/example/greet/provider/VietnameseGreeting.java`**

```java
package com.example.greet.provider;

import com.example.greet.api.Greeting;

public final class VietnameseGreeting implements Greeting {
    public VietnameseGreeting() {
    }

    @Override
    public String greet(String name) {
        return "Xin chao, " + name + "!";
    }
}
```

**`src/com.example.greet.app/module-info.java`**

```java
module com.example.greet.app {
    requires com.example.greet.api;
    uses com.example.greet.api.Greeting;
}
```

**`src/com.example.greet.app/com/example/greet/app/Main.java`**

```java
package com.example.greet.app;

import com.example.greet.api.Greeting;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        for (Greeting provider : ServiceLoader.load(Greeting.class)) {
            System.out.println(provider.greet("Lan"));
        }
    }
}
```

Compile and run from the `module-demo` directory, in Bash or PowerShell (single-line commands):

```bash
javac -encoding UTF-8 --module-source-path src -d mods src/com.example.greet.api/module-info.java src/com.example.greet.api/com/example/greet/api/Greeting.java src/com.example.greet.provider/module-info.java src/com.example.greet.provider/com/example/greet/provider/VietnameseGreeting.java src/com.example.greet.app/module-info.java src/com.example.greet.app/com/example/greet/app/Main.java
java --module-path mods --module com.example.greet.app/com.example.greet.app.Main
```

**Exact stdout:**

```text
Xin chao, Lan!
```

Why does this work?

1. `com.example.greet.api` defines and `exports` the `Greeting` type.
2. `com.example.greet.provider` implements that type and declares `provides`. The implementation package **does not need to be exported**.
3. `com.example.greet.app` only requires the API and declares `uses`, allowing ServiceLoader and the module system to locate providers through the module graph.
4. When `for-each` iterates the loader, the provider is instantiated via its constructor and returned as a `Greeting`.

**Registration difference:** classpath uses the `META-INF/services/com.example.api.GreetingService` resource; explicit named modules use `provides ... with ...`. Do not mechanically translate one into the other and assume discovery behaves identically.

## 7. Two mechanisms to create providers: constructor and method

An implementation must satisfy the **instantiation rules** corresponding to where the provider is deployed:

| Mechanism | Requirement | Where it applies |
| --- | --- | --- |
| **Provider constructor** | Provider class is a subtype of the service and has a `public` no-arg constructor | Classpath, automatic module, or explicit named module |
| **Provider method** | Registered class has a `public static provider()` method with no parameters returning a type assignable to the service | **Explicit named module** |

### Provider constructor

`VietnameseGreeting` in Section 6 is an example: it `implements Greeting` and has `public VietnameseGreeting()`.

If a constructor requires parameters and there is no `public` no-arg constructor, ServiceLoader **cannot** invoke it via the constructor mechanism. If complex configuration is needed, consider moving resource creation into a factory-style service or using a provider method in an explicit named module.

### Provider factory method for explicit named modules

In a provider module, the following factory class can be used as an **alternative** to `VietnameseGreeting`:

```java
package com.example.greet.provider;

import com.example.greet.api.Greeting;

// Separate illustration: not yet included in the Section 6 build.
public final class GreetingFactory {
    private GreetingFactory() {
    }

    public static Greeting provider() {
        return name -> "Factory says hello, " + name + "!";
    }
}
```

If you add this class to the actual sources, you can change `provides` in the provider module to:

```java
provides com.example.greet.api.Greeting
        with com.example.greet.provider.GreetingFactory;
```

The factory class **does not need to `implements Greeting`**; only the return value of `provider()` needs to be a `Greeting`. The method name `provider` and the `public static` no-parameter signature are part of ServiceLoader's contract. If the method returns `null` or throws an exception, discovery/instantiation can throw `ServiceConfigurationError`.

**Do not use this provider factory method for `META-INF/services` configurations on the classpath or in automatic modules**; those require a provider constructor. This remains an important distinction in current JDKs.

*Run note:* `GreetingFactory` is an extended illustration and is not listed in the sample project's `javac` command. To try it, you must create the additional source file and update `module-info.java` and the compile command accordingly.

## 8. Practical boundaries: designing extensible and safe providers

### 8.1. Place the API in an independent artifact

Separating `greeting-api`, `greeting-provider-x`, `greeting-provider-y`, and `greeting-app` keeps the consumer independent of implementations. Providers still need the API to compile, and at runtime the required JARs/modules along with the provider's dependencies must be distributed.

The service type should use stable data types understood consistently by all providers. Avoid having the API return vendor-specific internal types, as that forces all providers to depend on that vendor.

### 8.2. Choose a factory-style contract for expensive resources

If each provider must initialize a heavy client, connection, or codec, you can define the service type as `ClientFactory`/`CodecFactory` instead of immediately returning a single client. The consumer chooses the factory first and creates resources when needed.

**Do not confuse** a factory-style service contract with JPMS's `public static provider()` method: the former is business API design, while the latter is a mechanism for ServiceLoader to instantiate a provider.

### 8.3. Do not assume automatic selection of a single provider

ServiceLoader allows **zero, one, or many** providers. `findFirst()` is useful if business rules truly accept any provider; if a specific language, format, version, capability, or priority is needed, select using explicit metadata and rules.

### 8.4. Minimize side effects in provider constructors

Providers may be instantiated lazily at times the consumer does not expect. Constructors performing excessive I/O, network calls, or long-running tasks make provider lookup difficult to diagnose. Move expensive initialization into appropriate API/service methods, log errors clearly, and respect resource lifetimes.

### 8.5. Separate discovery from business execution

`ServiceLoader` does not guarantee isolation, sandboxing, authorization, or trust for plugins. Only install/allow providers from trusted sources, manage dependencies, and control runtime configuration. A provider can execute code upon instantiation or when its methods are called.

## 9. Testing implementations and common pitfalls

Test the **contract** directly, then test **SPI discovery** with the exact packaging the application will run with.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `ServiceLoader` returns no classpath provider | Missing resource or wrong `META-INF/services/<service type>` name | Verify exact binary name, UTF-8 content, output directory, and JAR via `jar tf` |
| Class `implements` service but is not discovered | Provider is not registered | Create the classpath resource or declare `provides` in an explicit named module |
| `ServiceConfigurationError` during iteration | Class not found, wrong subtype, missing constructor, or factory failure | Check fully qualified name, signature, cause, and runtime dependencies |
| Modular consumer does not see provider | Missing `uses`, `provides`, or provider module not distributed/resolved | Check module descriptors and `--module-path`; use `--show-module-resolution` to inspect the graph |
| App selects the wrong provider | Relying on first position in list or lacking metadata | Define an explicit provider selection policy |
| Consumer code imports `ConcreteProvider` | Consumer is coupled to an implementation | Import the API interface, use ServiceLoader, and register the provider |
| Provider fails under multithreaded access | Implementation state is not thread-safe | Ensure concurrency contract or control object sharing |
| Constructor throws unexpected error | Missing runtime dependency/config, constructor has side effects | Log root cause, test runtime environment, and design a clear lifecycle |

### Pre-release checklist

- [ ] The service type is published in an accessible package/API with a clear contract.
- [ ] Providers are valid implementations declaring a constructor or provider method appropriate for the mode.
- [ ] The `META-INF/services` resource or `provides` directive is present in the actual artifact.
- [ ] The consumer uses the API and handles the case where no provider exists.
- [ ] When multiple providers exist, selection criteria are tested.
- [ ] Discovery tests have been run using artifacts/module paths matching production.
- [ ] Observability for `ServiceConfigurationError`, error handling, and state/provider lifecycle management are in place.

## 10. Self-check questions

**Question 1.** Is writing `class EnglishGreeting implements GreetingService` alone enough for ServiceLoader to find it automatically?

**Answer:** No. It must be registered via a `META-INF/services` resource on the classpath or `provides` in an explicit named module.

**Question 2.** Why does a JPMS consumer need `uses Greeting` while it should not directly `requires` the provider module?

**Answer:** `uses` describes the service requirement to the module system; the provider module declares `provides`. The consumer only needs to depend on the module exporting the service API, allowing implementations to change independently.

**Question 3.** When is a provider method used?

**Answer:** In an explicit named module, when you want a class with `public static provider()` to produce the service object. The factory class does not have to implement the service; the method must return a compatible type. Classpath and automatic modules require a valid constructor.

**Question 4.** If two providers both implement `GreetingService`, what is a more reliable way to choose between them?

**Answer:** Select by `languageTag()` or another criterion defined in the contract and application, rather than relying on the order received during iteration.

**Question 5.** What if the classpath demo compiles but reports `No English provider`?

**Answer:** First check that `out/META-INF/services/com.example.api.GreetingService` exists, contains the exact name `com.example.provider.EnglishGreeting`, and `out` is on `-cp` at runtime.

## Official documentation

- [ServiceLoader — Oracle Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [ServiceLoader.Provider — Oracle Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html)
- [Decoupling Modules with Services — dev.java](https://dev.java/learn/organizing/modules/services/)
- [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7)

**Key takeaway:** define a stable **service type**, write an **implementation** satisfying the contract, **register the provider** for classpath or JPMS, and let the consumer locate and select providers via `ServiceLoader` without depending directly on implementation classes.
