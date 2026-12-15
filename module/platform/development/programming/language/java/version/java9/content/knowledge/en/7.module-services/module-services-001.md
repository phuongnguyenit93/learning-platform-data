# Separating the Service Interface from Its Implementation in the Java Module System

In a multi-module application, a module that uses a capability generally should not depend directly on a concrete implementation class. For example, an application needs to send notifications, but may choose a provider that sends via email, SMS, or another system. If the application directly imports the EmailNotifier class, switching to another provider will force changes to the application's source code and dependencies.

JPMS supports this model through the services mechanism:

- **Service interface / Service Provider Interface (SPI):** the contract known by both the consumer and the implementation side.
- **Service consumer:** the module that needs to use the service; declares the **uses** directive.
- **Service provider:** the module that provides one or more implementations; declares the **provides ... with ...** directive.
- **ServiceLoader:** the JDK API that discovers and loads a suitable implementation at runtime.

When these roles are separated, the consumer depends only on the service contract. Providers can be added, replaced, or removed without modifying the consumer's source code, as long as the implementation still conforms to the SPI.

## 1. Which Modules Make Up a Service Architecture?

A typical design consists of three modules:

| Module | Responsibility | Primary Dependency |
|---|---|---|
| com.example.greeting.api | Defines the service interface and exports the package containing the contract | java.base |
| com.example.greeting.english | Provides an implementation for the service interface | API module |
| com.example.app | Uses the service through ServiceLoader | API module |

Dependency relationships:

~~~text
                  +----------------------------+
                  | com.example.greeting.api   |
                  | GreetingService (SPI)      |
                  +-------------+--------------+
                                ^
                                |
                    +-----------+-----------+
                    |                       |
        +-----------+-----------+   +-------+----------------+
        | com.example.app       |   | com.example.greeting   |
        | uses GreetingService  |   | .english               |
        | ServiceLoader         |   | provides implementation|
        +-----------------------+   +------------------------+
~~~

Both the consumer and the provider depend on the API module. The consumer does not need to declare requires com.example.greeting.english and does not need to import the EnglishGreeting class. The module system finds the provider through the provides declaration when resolving the modules needed for the service.

This is the core point of the design: **depend on the abstraction (contract), not on a concrete implementation**.

## 2. Service Interface (SPI) as the Shared Contract

The service interface should reside in an exported package of the API module. The interface describes the operations that the consumer needs, without containing internal details of a specific provider.

Example:

~~~java
package com.example.greeting.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

The consumer only needs to know the greet method. A provider may use its own libraries, protocols, configurations, or algorithms to produce the greeting.

The API module declares:

~~~java
module com.example.greeting.api {
    exports com.example.greeting.spi;
}
~~~

The exports directive allows modules that read com.example.greeting.api to import and use the GreetingService type.

A good SPI typically has the following characteristics:

- Method names and signatures reflect the capability that the consumer needs.
- Parameter types and return types belong to the public API or stable platform types.
- It does not expose implementation classes, internal configuration, or provider-specific dependencies.
- It clearly specifies the meaning of results, possible errors, and how resources are managed if the service needs to open/close connections.
- It keeps the contract stable so independent providers can implement and upgrade.

If a service requires multiple operations or complex input data, design request/response types in the API package. Avoid putting types that exist only in a provider module into the SPI signature, because that forces the consumer to depend on the implementation.

## 3. Consumer Declares `uses`

The consumer module needs to declare the service it intends to use:

~~~java
module com.example.app {
    requires com.example.greeting.api;
    uses com.example.greeting.spi.GreetingService;
}
~~~

The two directives serve different purposes:

- requires com.example.greeting.api establishes a readability relationship to the module containing the service interface. The consumer can import GreetingService.
- uses com.example.greeting.spi.GreetingService declares that this module looks up and uses providers of that service.

uses is not merely a documentation note. It is part of the module descriptor so that the module system can support the service binding mechanism and so ServiceLoader works properly in a named module.

The consumer does not declare a specific provider name in requires. If it had to import EnglishGreeting or declare requires on the provider module, the consumer would depend directly on the implementation and lose the benefit of swappable providers.

## 4. Provider Declares `provides ... with ...`

The module supplying the implementation declares the service and the implementation class:

~~~java
module com.example.greeting.english {
    requires com.example.greeting.api;

    provides com.example.greeting.spi.GreetingService
        with com.example.greeting.english.EnglishGreeting;
}
~~~

The provides directive has the structure:

~~~java
provides service.Interface with provider.Implementation;
~~~

Meaning:

- The part after provides is the service type that the provider implements.
- The part after with is one or more declared provider classes, separated by commas.
- The provider module must read the module containing the service interface, typically via requires.
- The package containing the provider class does not need to be exported solely so ServiceLoader can discover the provider via the module declaration.

For a provider class in a named module, the provider class must satisfy JPMS rules: it can provide a public no-argument constructor to instantiate and implement the service; or declare a public static no-argument method named provider returning the service type. Using a constructor is the simpler and more common approach shown in the example below.

Implementation:

~~~java
package com.example.greeting.english;

import com.example.greeting.spi.GreetingService;

public final class EnglishGreeting implements GreetingService {
    public EnglishGreeting() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The package com.example.greeting.english does not need to appear in an exports directive. The consumer does not import EnglishGreeting; the module system and ServiceLoader are responsible for locating and instantiating the provider according to the provides declaration.

Keeping the implementation package unexported allows the provider to freely change internal classes without turning them into public API.

## 5. Consumer Discovers Providers with ServiceLoader

ServiceLoader is a standard API in the java.base module. The consumer can locate a provider without knowing the implementation class name:

~~~java
package com.example.app;

import com.example.greeting.spi.GreetingService;

import java.util.Iterator;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
                ServiceLoader.load(GreetingService.class);

        Iterator<GreetingService> providers = loader.iterator();

        if (!providers.hasNext()) {
            throw new IllegalStateException(
                    "No GreetingService provider found"
            );
        }

        GreetingService greeting = providers.next();
        System.out.println(greeting.greet("Ada"));
    }
}
~~~

Main steps:

1. ServiceLoader.load(GreetingService.class) creates a loader to find providers for the service interface.
2. iterator() provides a way to iterate through the providers.
3. hasNext() checks whether any provider was found.
4. next() obtains the provider instance.
5. The consumer invokes methods on the GreetingService interface; consumer code does not need to know the concrete class is EnglishGreeting.

Provider discovery and instantiation are lazy: a provider is typically loaded only when the consumer iterates to it. If no provider is present, the consumer should decide on appropriate behavior, such as reporting a configuration error, using a fallback, or skipping an optional feature.

### 5.1. Consumer Module Descriptor

The application's module-info.java file:

~~~java
module com.example.app {
    requires com.example.greeting.api;
    uses com.example.greeting.spi.GreetingService;
}
~~~

The consumer only knows the API module. If the provider is replaced with FrenchGreeting, the consumer does not need to modify its imports or module descriptor.

### 5.2. Obtaining Multiple Providers

A service can have multiple implementations. The consumer can iterate over all of them:

~~~java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);

for (GreetingService provider : loader) {
    System.out.println(provider.greet("Ada"));
}
~~~

Do not rely on provider order to represent priority. If the application needs to select a specific provider, define a selection rule in the API or separate metadata, such as via configuration, provider properties, or advertised capabilities.

Since Java 9, ServiceLoader also provides stream() and ServiceLoader.Provider to inspect the provider type before creating an instance. This is useful when the application needs to filter providers by class or metadata before calling get().

Example:

~~~java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);

loader.stream()
        .filter(provider ->
                provider.type().getSimpleName().startsWith("English"))
        .map(ServiceLoader.Provider::get)
        .forEach(service ->
                System.out.println(service.greet("Ada")));
~~~

Filtering by class name should only be used when it is a controlled convention within the application. If provider selection is a business requirement, an explicit property or method in the SPI is usually more durable than implementation names.

## 6. Complete Example with Three Modules

The following example has one service interface, one provider, and one consumer. The provider implementation is not exported; the consumer calls only the interface through ServiceLoader.

### 6.1. Directory Structure

~~~text
src/
├── com.example.greeting.api/
│   ├── module-info.java
│   └── com/example/greeting/spi/
│       └── GreetingService.java
├── com.example.greeting.english/
│   ├── module-info.java
│   └── com/example/greeting/english/
│       └── EnglishGreeting.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/
        └── Main.java
~~~

### 6.2. API Module

File src/com.example.greeting.api/module-info.java:

~~~java
module com.example.greeting.api {
    exports com.example.greeting.spi;
}
~~~

File src/com.example.greeting.api/com/example/greeting/spi/GreetingService.java:

~~~java
package com.example.greeting.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

### 6.3. Provider Module

File src/com.example.greeting.english/module-info.java:

~~~java
module com.example.greeting.english {
    requires com.example.greeting.api;

    provides com.example.greeting.spi.GreetingService
        with com.example.greeting.english.EnglishGreeting;
}
~~~

File src/com.example.greeting.english/com/example/greeting/english/EnglishGreeting.java:

~~~java
package com.example.greeting.english;

import com.example.greeting.spi.GreetingService;

public final class EnglishGreeting implements GreetingService {
    public EnglishGreeting() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Notice that the module descriptor does not have an exports com.example.greeting.english line. The implementation package is kept hidden from normal Java access by other modules.

### 6.4. Consumer Module

File src/com.example.app/module-info.java:

~~~java
module com.example.app {
    requires com.example.greeting.api;
    uses com.example.greeting.spi.GreetingService;
}
~~~

File src/com.example.app/com/example/app/Main.java:

~~~java
package com.example.app;

import com.example.greeting.spi.GreetingService;

import java.util.Iterator;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
                ServiceLoader.load(GreetingService.class);

        Iterator<GreetingService> providers = loader.iterator();

        if (!providers.hasNext()) {
            throw new IllegalStateException(
                    "No GreetingService provider found"
            );
        }

        GreetingService greeting = providers.next();
        System.out.println(greeting.greet("Ada"));
    }
}
~~~

### 6.5. Compiling and Running on Java 17+

From the directory containing src, create the output directory and compile all three modules:

~~~bash
mkdir -p out
javac -d out --module-source-path src -m com.example.greeting.api,com.example.greeting.english,com.example.app
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -d out --module-source-path src -m com.example.greeting.api,com.example.greeting.english,com.example.app
~~~

Run the consumer on the module path:

~~~bash
java --module-path out -m com.example.app/com.example.app.Main
~~~

Stdout output:

~~~text
Hello, Ada!
~~~

The provider module is placed on the module path together with the API and consumer modules. When the module system resolves the application that declares uses, a provider module with a matching provides declaration can be included in the service configuration. The consumer does not have to declare requires directly on the provider.

### 6.6. Replacing the Provider Without Modifying the Consumer

Suppose we add a module com.example.greeting.french with the implementation:

~~~java
package com.example.greeting.french;

import com.example.greeting.spi.GreetingService;

public final class FrenchGreeting implements GreetingService {
    public FrenchGreeting() {
    }

    @Override
    public String greet(String name) {
        return "Bonjour, " + name + "!";
    }
}
~~~

Module descriptor:

~~~java
module com.example.greeting.french {
    requires com.example.greeting.api;

    provides com.example.greeting.spi.GreetingService
        with com.example.greeting.french.FrenchGreeting;
}
~~~

Simply add the provider module to the module path and deployment configuration. The consumer still uses GreetingService and ServiceLoader; it does not need to import or know the name FrenchGreeting.

If both providers are placed on the module path simultaneously, ServiceLoader can return both implementations. The consumer needs a rule to select the appropriate provider rather than assuming the first provider is always the desired one.

## 7. Using ServiceLoader with the Classpath

JPMS does not eliminate the traditional way of registering services on the classpath. For applications or libraries that have not migrated to named modules, a provider can be registered in the configuration file:

~~~text
META-INF/services/com.example.greeting.spi.GreetingService
~~~

The file content consists of the fully qualified name of each provider class, one class per line:

~~~text
com.example.greeting.english.EnglishGreeting
~~~

The consumer can then use ServiceLoader.load(GreetingService.class) as usual, with the service interface and provider on the appropriate classpath.

Distinguish between the two mechanisms:

| Environment | How Providers Are Declared |
|---|---|
| Named module | Directive provides Service with Provider in module-info.java |
| Classpath | File META-INF/services/<fully-qualified-service-name> |

When migrating a library to JPMS, use the module descriptor for providers packaged as named modules. The META-INF/services file remains relevant for compatibility with the classpath and the non-modularized library ecosystem.

## 8. Lifecycle, Errors, and Caveats When Using ServiceLoader

### 8.1. No Provider Found

If no provider is found, the iterator has no elements. The consumer must handle this case explicitly. For example, it can throw IllegalStateException, use a fallback implementation, or report that the feature is not configured.

### 8.2. Invalid or Uninstantiable Provider

ServiceLoader can throw ServiceConfigurationError when the provider configuration is invalid, the provider does not satisfy instantiation requirements, or an error occurs during provider loading. Check:

- Whether the service type declared in uses is correct.
- Whether the provider module provides the right service interface.
- Whether the provider module can read the API module.
- Whether the provider class satisfies the constructor or provider method rules.
- Whether the provider module is placed on the module path and resolved by the module system.

### 8.3. ServiceLoader Is Stateful and Cached

A ServiceLoader caches providers that have been loaded during the loader's lifetime. reload() clears the cache so the loader can rediscover providers according to the current configuration.

ServiceLoader is not designed to be shared across multiple threads without synchronization. If concurrent access is needed, create a separate loader per thread or synchronize usage appropriately.

### 8.4. Do Not Use Implementation Names as a Contract

If the consumer checks the class name EnglishGreeting, imports that class, or declares requires on the provider module, the consumer becomes coupled to the concrete implementation again.

Place the information needed for selection into the service contract or external configuration. Implementation names should remain an interchangeable detail.

### 8.5. Do Not Export the Provider Package Just for ServiceLoader Discovery

In a named module, the provides declaration is the provider registration mechanism. The package containing the provider class does not need to be exported to the consumer. Exporting the implementation package widens the API surface and makes it easy for other modules to depend on internal details.

## 9. When Should You Separate a Service Interface?

The service model is appropriate when:

- There are multiple implementations for the same functionality.
- The application needs to select a provider based on the environment or deployment configuration.
- Providers can be developed independently of the consumer.
- You want to replace libraries or integrate plugins without modifying consumer code.
- You want a small, stable API module that does not pull implementation dependencies into the application.

You do not need to use ServiceLoader for every internal call. If an application always has a single fixed implementation and does not need provider replacement or discovery, a direct dependency may be simpler. Use a service abstraction when it solves a real extensibility or decoupling need.

## 10. JPMS Service Design Checklist

- [ ] The service interface resides in a separate API module or an exported API package.
- [ ] The API does not expose internal provider types.
- [ ] The consumer declares requires on the API module.
- [ ] The consumer declares uses for the service interface.
- [ ] The provider declares requires on the API module.
- [ ] The provider declares provides ... with ... with the exact service and implementation.
- [ ] The provider class satisfies JPMS constructor or provider method rules.
- [ ] The implementation package is not exported if consumers do not need direct access.
- [ ] The provider module is present on the module path / deployment configuration.
- [ ] The consumer handles missing providers and instantiation failures.
- [ ] Provider ordering is not assumed when multiple implementations exist.
- [ ] Tests exist that run the application with the expected provider and with the provider absent.

## 11. References

- [Java SE 26 API — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): API for discovering, iterating, and instantiating service providers.
- [Java Language Specification, Java SE 26 — Service Provider Modules](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.4): rules for uses, provides, and provider declarations in module descriptors.
- [Java Platform Module System — Module Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): syntax and semantics of module declarations.
