# Handling Missing Services or ServiceConfigurationError

## 1. Objectives

The Java Service Provider Interface (SPI) allows an application to discover implementations supplied independently from the calling module or library. The JDK provides java.util.ServiceLoader to discover providers at runtime.

When using SPI, it is important to distinguish two situations:

- **No provider:** no registered implementation is found. Iterating through ServiceLoader completes normally with zero elements.
- **Faulty provider configuration:** a provider is declared, but cannot be read, loaded, verified, or instantiated properly. ServiceLoader may throw ServiceConfigurationError.

Having no provider can be a valid state if the feature is optional. ServiceConfigurationError usually indicates a packaging, classpath/module path, class loader, or implementation issue and should be logged as a deployment configuration error.

## 2. How Does ServiceLoader Work?

ServiceLoader locates implementations of a service interface or abstract class. The application depends on the service contract; providers supply concrete implementations.

Example service contract:

~~~java
package com.acme.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

The application can discover providers without directly importing implementation classes:

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

for (GreetingService provider : loader) {
    System.out.println(provider.greet("Java"));
}
~~~

Key characteristics to keep in mind:

- Providers are discovered and instantiated lazily as the application traverses the iterator or stream.
- ServiceLoader caches loaded providers within its own instance.
- Multiple providers can register for the same service.
- ServiceLoader is not guaranteed to be safe for concurrent access to one instance from multiple threads. Create separate instances or synchronize access if needed.
- load(Class) uses the current thread's context class loader for class-loader-based provider lookup. You can pass an explicit class loader using load(Class, ClassLoader).
- For plugins in a custom ModuleLayer, use load(ModuleLayer, Class) to discover providers within that layer.

Do not assume calling load validates all providers. Many errors appear only when providers are traversed or instantiated.

## 3. When No Provider Is Found

If no provider is registered, ServiceLoader's iterator has no elements. hasNext() returns false and the loop finishes normally. This is not an error and does not automatically produce a ServiceConfigurationError.

The application must decide what this state means:

- If the service is optional, you can disable the related feature, use a fallback, or inform the user.
- If the service is required, you should halt feature initialization or report a clear configuration error.
- If the service is loaded from plugins, you can display a message indicating that the corresponding plugin is not installed.

Example checking the first provider:

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

Iterator<GreetingService> providers = loader.iterator();

if (!providers.hasNext()) {
    System.out.println("No provider found");
    return;
}

GreetingService service = providers.next();
System.out.println(service.greet("Java"));
~~~

If there is no provider, the output is:

~~~text
No provider found
~~~

Do not catch ServiceConfigurationError to handle the no-provider case. The two conditions have different causes and remedies.

## 4. What Is ServiceConfigurationError?

ServiceConfigurationError is a subclass of Error in java.util. ServiceLoader uses it to report errors related to configuring or loading providers.

Common causes:

- A malformed provider configuration file or invalid class name.
- A declared provider whose class does not exist on the classpath/module path.
- A provider that cannot be loaded by the active class loader.
- A provider class incompatible with the service type.
- A provider that does not satisfy the instantiation rules of the registration mechanism in use.
- A constructor or provider method that throws an error while creating the implementation.
- Incorrect uses/provides module declarations or a provider module absent from the searched module layer.

Because ServiceConfigurationError extends Error, catching Exception will not catch it. If the application needs to translate SPI configuration errors into messages at an initialization boundary, catch ServiceConfigurationError explicitly.

Errors can occur during lazy operations such as iterator.hasNext(), iterator.next(), stream traversal, or Provider.get(). Therefore, wrap the entire provider traversal and instantiation block in try/catch. Catching errors only around the ServiceLoader.load call is usually insufficient.

## 5. Pattern for Handling Both Situations

The example below handles the missing-provider case and the faulty-provider-configuration case separately:

~~~java
import java.util.Iterator;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;

public final class GreetingServiceDiscovery {
    private GreetingServiceDiscovery() {
    }

    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
            ServiceLoader.load(GreetingService.class);

        try {
            Iterator<GreetingService> providers = loader.iterator();

            if (!providers.hasNext()) {
                System.out.println("NO_PROVIDER");
                return;
            }

            GreetingService service = providers.next();
            System.out.println(service.greet("Java"));
        } catch (ServiceConfigurationError error) {
            System.out.println(
                "CONFIG_ERROR: " + error.getClass().getSimpleName()
            );
        }
    }
}
~~~

Results depending on the environment:

| Configuration | Output |
|---|---|
| No provider registered | NO_PROVIDER |
| Valid provider present | Hello, Java! |
| Provider declared but cannot be loaded | CONFIG_ERROR: ServiceConfigurationError |

The code catches errors across both hasNext() and next() because a provider can be validated or instantiated at either step. If a service has multiple providers and the application iterates over all of them, keep the entire loop inside the same try/catch block.

Do not convert ServiceConfigurationError into a missing-provider state by returning an empty list. Doing so hides deployment errors and makes the application hard to diagnose.

## 6. Registering Providers on the Classpath

With the traditional classpath mechanism, providers are declared in a file named exactly after the service's fully qualified name:

~~~text
META-INF/services/com.acme.spi.GreetingService
~~~

The file content is the fully qualified name of each provider class, one provider per line:

~~~text
com.acme.impl.EnglishGreetingService
com.acme.impl.FrenchGreetingService
~~~

Blank lines and comments starting with # are ignored. The file must reside inside a META-INF/services directory in a directory or JAR on the classpath.

A provider class for the classpath mechanism must be a concrete class, compatible with the service type, and have a public no-argument constructor. Example:

~~~java
package com.acme.impl;

import com.acme.spi.GreetingService;

public final class EnglishGreetingService implements GreetingService {
    public EnglishGreetingService() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

When packaging a JAR, verify that the service file is still in the right place:

~~~bash
jar --list --file greeting-provider.jar
~~~

The entry listing must contain META-INF/services/com.acme.spi.GreetingService and the provider class. If the service file is missing from the final JAR, ServiceLoader will not find the provider even if the file exists in the project's source directory.

If the service file contains a misspelled class name, a class lacks dependencies, or a provider cannot be instantiated, the error may surface only when the application traverses ServiceLoader.

## 7. Registering Providers with JPMS

In modular applications, services are declared directly in the module descriptor instead of a META-INF/services file.

Module containing the service API:

~~~java
module com.acme.spi {
    exports com.acme.spi;
}
~~~

Module consuming the service must declare uses:

~~~java
module com.acme.app {
    requires com.acme.spi;
    uses com.acme.spi.GreetingService;
}
~~~

Module supplying the implementation must declare provides:

~~~java
module com.acme.provider {
    requires com.acme.spi;

    provides com.acme.spi.GreetingService
        with com.acme.provider.EnglishGreetingService;
}
~~~

Provider class:

~~~java
package com.acme.provider;

import com.acme.spi.GreetingService;

public final class EnglishGreetingService implements GreetingService {
    public EnglishGreetingService() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

In a named module, a provider class can use a public no-argument constructor or a public static provider method according to ServiceLoader rules. A provider method allows a module to return an implementation without the provider class necessarily being the class that implements the service. The method must be named provider, be public static, take no parameters, and return a type compatible with the service.

Provider method example:

~~~java
package com.acme.provider;

import com.acme.spi.GreetingService;

public final class GreetingProviderFactory {
    private GreetingProviderFactory() {
    }

    public static GreetingService provider() {
        return new EnglishGreetingService();
    }
}
~~~

The descriptor then declares:

~~~java
provides com.acme.spi.GreetingService
    with com.acme.provider.GreetingProviderFactory;
~~~

When the application module calls ServiceLoader.load(GreetingService.class), JPMS searches for providers declared in the module layer matching the consuming module. The application module must declare uses; the provider module must declare provides. If you create a custom ModuleLayer to load plugins, specify the layer explicitly with ServiceLoader.load(layer, GreetingService.class).

You do not need to export the provider package solely so ServiceLoader can discover a named module's provider. Export the package only if other modules need to access public API in that package.

## 8. ServiceLoader.stream and Provider

In addition to iterator, ServiceLoader provides stream() to traverse Provider<S> objects. Provider lets you inspect the provider type before instantiating the implementation via Provider.get().

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

try {
    loader.stream().forEach(provider -> {
        Class<? extends GreetingService> type = provider.type();
        System.out.println("Provider type: " + type.getName());

        GreetingService service = provider.get();
        System.out.println(service.greet("Java"));
    });
} catch (ServiceConfigurationError error) {
    System.err.println("Cannot load service provider: " + error);
}
~~~

Provider.type() is useful when filtering implementations by metadata or class type before creating instances. Provider.get() actually requests the instance; configuration or instantiation errors can surface at this step.

The stream is still a lazy stream. To catch errors across the entire traversal, place try/catch around the terminal operation such as forEach, collect, or findFirst, not merely around the stream() call.

## 9. Fallback and Error Policy

A fallback should be used only when a service is genuinely optional and the fallback satisfies the contract. Example:

~~~java
GreetingService service = discoverOptionalService()
    .orElseGet(DefaultGreetingService::new);
~~~

If no provider is found, the application can use a default implementation. However, if ServiceLoader throws ServiceConfigurationError, do not silently fall back as though no provider existed. Log the full details and report a configuration error, or apply a deliberately designed recovery policy.

For a required service, you can turn the missing-provider state into a specific business/application error:

~~~java
if (!providers.hasNext()) {
    throw new IllegalStateException(
        "Required GreetingService provider is missing"
    );
}
~~~

For ServiceConfigurationError, preserve the cause when wrapping it into an application-level error:

~~~java
catch (ServiceConfigurationError error) {
    throw new IllegalStateException(
        "GreetingService configuration is invalid",
        error
    );
}
~~~

Do not catch Throwable or generic Error to keep the application running. That can swallow fatal JVM errors such as OutOfMemoryError. Catch only ServiceConfigurationError at an appropriate boundary for intentional SPI error handling.

## 10. Caching, reload, and Class Loaders

ServiceLoader caches loaded providers in its instance. If the application needs to rediscover providers after classpath or plugin configuration changes, it can call reload():

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

loader.reload();
~~~

reload() clears the provider cache; subsequent traversals will rediscover providers. It does not install additional JARs, fix the module path, change class loaders, or make an unresolved module available.

In a plugin system, pay attention to the thread's context class loader. A provider may exist in a plugin class loader yet not be visible to the current context class loader. You can pass a specific class loader:

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class, pluginClassLoader);
~~~

For plugins running in a custom ModuleLayer, use the overload taking ModuleLayer. Choose the discovery mechanism matching how plugins are packaged; do not mix classpath, module path, and class loaders arbitrarily.

## 11. Testing Scenarios

A minimal SPI test suite should include:

1. No service file or provider module: verify the application handles the missing-provider state according to policy.
2. Valid provider: verify the provider is discovered, instantiated, and invoked properly.
3. Non-existent provider class: verify ServiceConfigurationError is detected.
4. Provider incompatible with the service type or missing the required constructor: verify the configuration error is caught.
5. Multiple providers: verify the application handles ordering properly and does not assume only one provider exists.
6. Module provider: verify uses/provides and module path/module layer are configured properly.
7. Plugin class loader: verify the provider is visible from the right context class loader.

Do not test only ServiceLoader.load(), because provider loading normally happens when traversing the iterator or stream. Tests must perform an operation that actually forces ServiceLoader to discover and instantiate providers.

## 12. Standalone Runnable Example on JDK 17+

Create the following files:

~~~text
src/
├── com/acme/spi/GreetingService.java
├── com/acme/impl/EnglishGreetingService.java
└── com/acme/app/Main.java
resources-valid/
└── META-INF/services/
    └── com.acme.spi.GreetingService
resources-invalid/
└── META-INF/services/
    └── com.acme.spi.GreetingService
resources-empty/
~~~

Service interface:

~~~java
package com.acme.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

Provider implementation:

~~~java
package com.acme.impl;

import com.acme.spi.GreetingService;

public final class EnglishGreetingService implements GreetingService {
    public EnglishGreetingService() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Application:

~~~java
package com.acme.app;

import com.acme.spi.GreetingService;
import java.util.Iterator;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
            ServiceLoader.load(GreetingService.class);

        try {
            Iterator<GreetingService> providers = loader.iterator();

            if (!providers.hasNext()) {
                System.out.println("NO_PROVIDER");
                return;
            }

            GreetingService service = providers.next();
            System.out.println(service.greet("Java"));
        } catch (ServiceConfigurationError error) {
            System.out.println(
                "CONFIG_ERROR: " + error.getClass().getSimpleName()
            );
        }
    }
}
~~~

File resources-valid/META-INF/services/com.acme.spi.GreetingService:

~~~text
com.acme.impl.EnglishGreetingService
~~~

File resources-invalid/META-INF/services/com.acme.spi.GreetingService:

~~~text
com.acme.impl.MissingGreetingService
~~~

Compile from the project directory:

~~~bash
mkdir -p out resources-empty
javac --release 17 -d out \
  src/com/acme/spi/GreetingService.java \
  src/com/acme/impl/EnglishGreetingService.java \
  src/com/acme/app/Main.java
~~~

Run with a configuration that has no provider:

~~~bash
java -cp "out:resources-empty" com.acme.app.Main
~~~

Output:

~~~text
NO_PROVIDER
~~~

Run with a valid provider:

~~~bash
java -cp "out:resources-valid" com.acme.app.Main
~~~

Output:

~~~text
Hello, Java!
~~~

Run with a non-existent provider class:

~~~bash
java -cp "out:resources-invalid" com.acme.app.Main
~~~

Output:

~~~text
CONFIG_ERROR: ServiceConfigurationError
~~~

On Windows, classpath uses semicolons instead of colons:

~~~powershell
java -cp "out;resources-empty" com.acme.app.Main
java -cp "out;resources-valid" com.acme.app.Main
java -cp "out;resources-invalid" com.acme.app.Main
~~~

The example intentionally prints the error type name instead of the full message, because the message wording can vary by JDK and specific cause. In a real application, log the exception along with its stack trace and classpath/module layer information for investigation.

## 13. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No provider | Missing META-INF/services file or missing module provides | Check artifact and registration method |
| ServiceConfigurationError: Provider not found | Wrong provider name in service file or class missing from classpath | Check fully qualified name, dependencies, and class loader |
| Provider not a subtype | Provider class does not implement the service contract | Check implements clause and API version |
| Provider could not be instantiated | Wrong constructor/provider method or instantiation threw an error | Check constructor/provider method rules and cause |
| Module cannot find service | Consumer missing uses or provider missing provides | Check module-info.java and module layer |
| Works in IDE but fails in JAR | META-INF/services file was not packaged or runtime classpath differs | Inspect final JAR with jar --list |
| Plugin not discovered | Wrong context class loader or ModuleLayer | Pass the right ClassLoader or ModuleLayer |
| Error appears only during iteration | ServiceLoader loads providers lazily | Catch ServiceConfigurationError around iterator/stream traversal |

## 14. Implementation Checklist

- [ ] The service contract is stable and independent of implementations.
- [ ] Provider classes follow constructor or provider method rules.
- [ ] Classpath service files have the exact name and META-INF/services location.
- [ ] With JPMS, consumers declare uses and providers declare provides.
- [ ] Provider modules reside on the module path or in the searched ModuleLayer.
- [ ] The application clearly distinguishes missing providers from faulty provider configuration.
- [ ] try/catch covers hasNext, next, or the stream terminal operation.
- [ ] ServiceConfigurationError is logged with its root cause.
- [ ] Fallback is used only for optional services according to a defined policy.
- [ ] Tests cover valid providers, no providers, and faulty providers.
- [ ] A single ServiceLoader instance is not used concurrently across multiple threads without synchronization.

## References

- [ServiceLoader API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html)
- [ServiceConfigurationError API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceConfigurationError.html)
- [The Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)
- [The jar Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html)
- [Java Language Specification — Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html)