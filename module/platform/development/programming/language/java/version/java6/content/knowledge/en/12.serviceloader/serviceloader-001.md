# SPI and Decoupling the Service Contract from Providers with Java ServiceLoader

## Objectives

After this lesson, you will be able to:

- Distinguish between a **service contract (SPI)**, a **provider**, and a **consumer**.
- Explain why having the consumer depend only on the contract lets you swap providers without modifying business code.
- Register and discover providers using **java.util.ServiceLoader** in modern Java applications, for both **JPMS (named modules)** and the **classpath**.
- Handle provider selection, configuration errors, object lifecycles, and practical limits when building a plugin architecture.

The content uses syntax and APIs that still apply to **Java 17+**, including modern JDKs. ServiceLoader has existed since Java 6, but the examples below prioritize the organization and implementation patterns currently in use.

## 1. What is SPI and what problem does it solve?

Suppose an application needs to transform text, export reports, or integrate multiple storage providers. If business code instantiates an implementation class directly:

~~~java
// Illustrative example of direct dependency, not a standalone program:
UpperFormatter formatter = new UpperFormatter();
String result = formatter.format(input);
~~~

The consumer must know the concrete provider's name and how to instantiate it. When swapping providers, adding plugins, or repackaging, the consumer risks having to be recompiled and re-released.

A **Service Provider Interface (SPI)** is a contract that providers implement so a consumer can use them through a common type. In Java, the contract is usually a **public interface** or an **abstract class**. **ServiceLoader** is the JDK's standard mechanism for *discovering and creating* registered providers; SPI itself is a design decision, not a Java keyword.

Three roles:

| Role | Responsible for | Knows about |
| --- | --- | --- |
| **Contract/SPI** | Defining behavior, exchanged data, conditions, and common errors | Its own stable types |
| **Provider** | Implementing the contract, managing its own technical details | The contract and required libraries |
| **Consumer** | Invoking behavior through the contract, selecting a provider by policy | The contract and business needs |

Dependency direction at **compile time**:

~~~text
consumer  ───────►  contract/SPI  ◄───────  provider A
                          ▲
                          └───────────────  provider B
~~~

The consumer **does not import** provider class A or B. At runtime, the runtime delivers valid providers through ServiceLoader. *Packaging and supplying* providers remains the responsibility of the application or deployment environment; the discovery mechanism does not automatically download libraries from the Internet.

### How do API, SPI, and DI differ?

- An **API** describes the capabilities a component exposes to callers; an **SPI** emphasizes an extension point where third parties can *supply an implementation*. A Java interface can certainly act as an API from the consumer's perspective and an SPI from the provider's perspective.
- The **Dependency Inversion Principle** is the principle of pointing dependencies toward abstractions; SPI is one way to realize that principle.
- **Dependency Injection (DI)** determines how dependent objects are supplied. ServiceLoader can discover/instantiate providers, but it does not provide the full scoping, injection graph, configuration, or lifecycle management of DI containers. In a Spring application, DI is usually suited for internal beans; ServiceLoader is suited when you need framework-independent extension points or plugins.

## 2. Designing a contract that is truly decoupled from implementations

A good contract has these characteristics:

1. **Small, well-defined, and stable:** declare the behaviors the consumer actually needs, and avoid putting internal provider classes in parameter or return types.
2. **Shared data belongs to the contract or a shared API:** do not leak a single vendor's SDK types. For APIs returning complex results, use shared DTOs with business meaning.
3. **Providers depend on the contract:** providers manage their own SDKs, connections, and caches; consumers do not call internal provider methods.
4. **State semantics clearly:** nullability, possible exceptions, processing order, thread safety, side effects, input bounds, and behavior when no provider is present.
5. **Provide a selection mechanism:** discovering multiple implementations does not mean any particular order represents business priority. Selection should be based on ID, capability, configuration, or a clearly defined policy.

Decoupling the contract makes it possible to **swap providers**, **add implementations**, and **test with fake providers** without forcing the consumer to compile against implementation classes. It does not guarantee safe substitution if two providers violate the same contract in semantics or quality.

## 3. How does ServiceLoader work?

**java.util.ServiceLoader<S>** takes a service type and locates registered providers suitable for the runtime environment. The consumer calls **ServiceLoader.load(TextFormatter.class)**, iterates through the providers, and selects the one to use.

### Two still-supported ways to register providers

| Environment | Consumer declares | Provider declares |
| --- | --- | --- |
| **Named modules (JPMS, Java 9+)** | **uses** in module-info.java | **provides ... with ...** in module-info.java |
| **Traditional classpath, still valid** | Calls **ServiceLoader.load(...)** | Resource file **META-INF/services/<fully-qualified service name>** inside the JAR/classpath |

JPMS lets you hide implementation packages: the provider module does not need to **exports** the package containing the provider, yet still publishes the implementation via **provides**. The consumer module must declare **uses** for the service it loads. When running a modular application, provider modules must be present and resolved by the runtime.

### Key characteristics to understand

- **Lazy:** discovers and instantiates providers on demand as the iterator/stream is traversed; creating a ServiceLoader does not mean every provider has already been instantiated.
- **Per-instance caching:** ServiceLoader caches loaded providers; **reload()** clears that loader's discovery/instantiation cache so subsequent iterations search again. Reload **does not unload classes/modules**, does not revoke instances already handed to consumers, and is not a replacement for hot deployment.
- **Order is not a selection policy:** the order from ServiceLoader should not be used as business priority, especially when multiple providers exist.
- **Errors can occur during iteration:** a missing provider class, invalid configuration, instantiation failure, or contract violation can throw **ServiceConfigurationError**. Do not treat an empty list and a broken configuration as the same case.
- **ServiceLoader is not thread-safe:** if multiple threads access the same loader or call reload, external synchronization is required, or confine the loader to a single thread/startup phase. Provider thread safety is a separate concern.
- **Providers are not automatically trusted:** when instantiated, provider code runs inside the process with the application's privileges and resources; control library sources and dependencies.

## 4. Complete example: swapping providers without the consumer knowing implementation classes

This example runs on **JDK 17+**. There are three named modules: the contract, the provider containing two implementations, and the consumer application. Each module name is also the direct directory name under **src**.

~~~text
src/
├── com.example.format.spi/
│   ├── module-info.java
│   └── com/example/format/spi/TextFormatter.java
├── com.example.format.provider/
│   ├── module-info.java
│   └── com/example/format/provider/
│       ├── PlainFormatter.java
│       └── UpperFormatter.java
└── com.example.format.app/
    ├── module-info.java
    └── com/example/format/app/Main.java
~~~

### 4.1. Contract module: com.example.format.spi

**src/com.example.format.spi/module-info.java**

~~~java
module com.example.format.spi {
    exports com.example.format.spi;
}
~~~

**src/com.example.format.spi/com/example/format/spi/TextFormatter.java**

~~~java
package com.example.format.spi;

public interface TextFormatter {
    String id();
    String format(String text);
}
~~~

The contract only knows that each provider has an **id** and performs **format**. It imports no classes from any provider or consumer.

### 4.2. Provider module: com.example.format.provider

**src/com.example.format.provider/module-info.java**

~~~java
module com.example.format.provider {
    requires com.example.format.spi;

    provides com.example.format.spi.TextFormatter
        with com.example.format.provider.PlainFormatter,
             com.example.format.provider.UpperFormatter;
}
~~~

**src/com.example.format.provider/com/example/format/provider/PlainFormatter.java**

~~~java
package com.example.format.provider;

import com.example.format.spi.TextFormatter;

public final class PlainFormatter implements TextFormatter {
    public PlainFormatter() {}

    @Override
    public String id() {
        return "plain";
    }

    @Override
    public String format(String text) {
        return text;
    }
}
~~~

**src/com.example.format.provider/com/example/format/provider/UpperFormatter.java**

~~~java
package com.example.format.provider;

import com.example.format.spi.TextFormatter;
import java.util.Locale;

public final class UpperFormatter implements TextFormatter {
    public UpperFormatter() {}

    @Override
    public String id() {
        return "upper";
    }

    @Override
    public String format(String text) {
        return text.toUpperCase(Locale.ROOT);
    }
}
~~~

Both providers implement the same contract and have a public no-argument constructor. The implementation package is **not exported**; the consumer does not need and cannot directly import these classes across normal module boundaries. **Locale.ROOT** makes uppercase conversion independent of the machine's default locale.

### 4.3. Consumer module: com.example.format.app

**src/com.example.format.app/module-info.java**

~~~java
module com.example.format.app {
    requires com.example.format.spi;
    uses com.example.format.spi.TextFormatter;
}
~~~

**src/com.example.format.app/com/example/format/app/Main.java**

~~~java
package com.example.format.app;

import com.example.format.spi.TextFormatter;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        String selected = args.length == 0 ? "upper" : args[0];

        ServiceLoader<TextFormatter> loader =
            ServiceLoader.load(TextFormatter.class);

        TextFormatter formatter = loader.stream()
            .map(ServiceLoader.Provider::get)
            .filter(item -> item.id().equals(selected))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown formatter: " + selected));

        System.out.println(formatter.format("Hello Java"));
    }
}
~~~

Point to observe: **Main** only imports **TextFormatter** and **ServiceLoader**. It selects a provider by **id**, not by first position in the list and without using **new UpperFormatter()**. **Provider::get** triggers obtaining/instantiating the provider object when the pipeline executes.

### 4.4. Compiling and running

Run in the directory containing **src**, with **javac** and **java** from JDK 17 or later:

~~~bash
javac --module-source-path src -d mods -m com.example.format.spi,com.example.format.provider,com.example.format.app
java --module-path mods --add-modules com.example.format.provider -m com.example.format.app/com.example.format.app.Main upper
~~~

Standard output on stdout:

~~~text
HELLO JAVA
~~~

Try a different provider **without modifying or recompiling Main**:

~~~bash
java --module-path mods --add-modules com.example.format.provider -m com.example.format.app/com.example.format.app.Main plain
~~~

Stdout:

~~~text
Hello Java
~~~

**--add-modules com.example.format.provider** ensures the provider module is resolved in this example. In a production environment, supplying/resolving providers should be part of the packaging and launch configuration. The consumer still only declares **requires** on the contract, not **requires** on the provider.

**Processing flow:** The JVM resolves the required modules → ServiceLoader locates **provides** metadata of available providers → consumer iterates/obtains instances → filters by ID → calls contract methods → provider executes. Replacing a compatible provider or changing the selection policy only affects the appropriate configuration/selection step, without forcing the consumer to depend on implementation classes.

## 5. If the application uses the classpath and regular JARs

ServiceLoader still supports the classpath; JPMS is not a prerequisite for applying SPI. You can keep the exact same interface, implementation classes, and Main logic above, **without using `module-info.java` files** in the classpath setup. The provider JAR must contain the resource:

~~~text
META-INF/services/com.example.format.spi.TextFormatter
~~~

The contents of that **UTF-8** file list each fully qualified provider class name on its own line:

~~~text
com.example.format.provider.PlainFormatter
com.example.format.provider.UpperFormatter
~~~

This is an **illustration of classpath packaging configuration**, not a standalone set of build commands. The build system (Gradle/Maven) must package the file under the exact **META-INF/services/** path inside the runtime JAR; provider classes and their dependencies must be visible to the appropriate class loader. The consumer only needs to know the contract and call ServiceLoader. With this classpath registration approach, normal providers must be implementation classes instantiable via a public no-argument constructor.

For **named modules**, use **uses/provides** as shown in Section 4. Do not use the presence of a META-INF/services file as an excuse to omit the **provides** declaration from a provider module. When using module layers or custom class loaders, verify the actual discovery scope with integration tests.

## 6. Applying SPI in real-world projects

### Provider selection rules

Do not unconditionally use **iterator().next()** or **findFirst()** when multiple valid providers exist. Prefer:

- Explicitly declaring the provider ID/capability in application configuration.
- Checking for missing providers, duplicate IDs, and providers incompatible with the runtime version or conditions.
- Selecting exactly one provider when business rules allow only one; raising a contextual error when missing or conflicting.
- If fallback is desired, defining priority order **in application policy** with tests, rather than implicitly relying on discovery order.

The example in Section 4 intentionally selects only by ID for clarity; production code should detect duplicate IDs and decide on error/fallback during the startup phase.

### Lifecycle and compatibility

- Never assume a provider instance is a singleton or thread-safe. If a provider holds connections or resources, the contract must agree on **who owns and closes the resources**; consider using a factory SPI that returns **AutoCloseable** resources.
- When evolving a public contract, adding a new abstract method can break compatibility with existing providers. Consider **default methods** when a genuine default exists, a new versioned interface, or an explicit capability/version mechanism.
- Write shared **contract tests** for all providers, testing behavior and error cases rather than only checking that a provider was found.
- Use dependency constraints, artifact signing/verification, and least-privilege principles for plugins. ServiceLoader is an in-process code wiring mechanism; it **does not create a sandbox**.
- If a provider has its own configuration (endpoints, tokens, pools), supply it through a well-designed configuration/factory mechanism; do not force the contract to depend directly on implementation-specific configuration.

### When to use ServiceLoader, and when to consider alternatives?

**Good fit:** libraries/frameworks that want third parties to package plugins; JDK extension points; applications providing multiple implementations of a contract discovered via runtime packaging.

**Consider standard DI:** all providers are beans inside a Spring application and need deep lifecycle, configuration, proxying, or dependency injection. You can also combine them: use ServiceLoader to discover plugins and adapt them into the business layer if the architecture genuinely needs it.

## 7. Common errors and how to check them

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| No provider found | Missing **provides** or missing **META-INF/services/** resource; provider module not resolved | Check module-info.java, module path/classpath, JAR contents, and launch configuration |
| **ServiceConfigurationError** | Wrong class name, provider incompatible with service, instantiation error, or missing dependency | Read cause/stack trace, verify constructor or supported provider factory and accessibility |
| Wrong provider selected | Relying on unstable discovery order | Select by ID/capability and check for conflicts |
| Provider runs, but API leaks | Contract returns provider-internal/SDK types | Put shared business-meaningful DTOs/exceptions into the contract |
| Results vary under concurrency | Sharing ServiceLoader without synchronization, or provider holds non-thread-safe state | Synchronize loader lifecycle; evaluate provider thread safety separately |
| Replaced JAR, but app does not see new implementation | Mistaking **reload()** for hot deploy, or module/class loader cannot see changes | Design explicit reload/restart mechanisms and class loaders/layers |

A quick debugging check is to temporarily print the **provider types** being discovered (for example with **loader.stream().map(p -> p.type().getName())**). Only log non-sensitive diagnostic data; do not turn class names or appearance order into a business contract.

## 8. Self-practice exercises

1. Add a **LowerFormatter** with ID **lower** and register it in **provides** of the provider module. Run with Main passing argument **lower**; expected stdout is **hello java**.
2. Remove **--add-modules com.example.format.provider** or remove the provider from runtime and observe the behavior; identify the difference between **no provider found** and **misconfigured provider** in your runtime environment.
3. Try requesting a non-existent ID. Main currently throws **IllegalArgumentException** containing the requested ID; propose where to turn this error into a clearer configuration message.
4. Define a shared contract test suite to ensure **format(null)**, duplicate IDs, Unicode characters, and multithreaded usage have clearly documented behavior.

## Key takeaways

**The contract belongs to the shared module; providers implement the contract; consumers only call the contract.** ServiceLoader provides runtime provider discovery, while provider selection, versioning, error handling, and lifecycle remain the application's design responsibility. Separating dependency boundaries properly enables substitutability and extensibility without leaking implementation details into business logic.

**Official references:** [ServiceLoader Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html) and [javac command reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html).
