# Declaring the Consumer Side with `uses` in JPMS

In the Java Platform Module System (JPMS), a module that consumes a service must declare that need with the `uses` directive in `module-info.java`. This directive states that the module requires an implementation of the named service type. The application typically discovers implementations using `ServiceLoader`, while the provider module registers an implementation with `provides ... with ...`.

`uses` helps the consumer depend on the service contract. The consumer knows the interface and behavior to invoke; it does not need to know the implementation class name or internal packages of the provider.

## 1. Role of `uses`

Syntax:

```java
module com.example.greeter.app {
    requires com.example.greeter.api;
    uses com.example.greeter.api.Greeter;
}
```

`uses` takes the fully qualified name of the service type. The service type is typically an interface or abstract class exported by an API module. The consumer must `requires` the module containing the service type in order to read and use that type; `uses` declares the need to locate providers for that type.

`uses` does not instantiate an implementation, does not select a provider, and does not replace `requires`. It is metadata in the module descriptor so JPMS and `ServiceLoader` know that this module intends to consume the service.

## 2. Three Parties in a Modular Service

A service design typically involves three roles:

| Role | Declaration in `module-info.java` | Responsibility |
| --- | --- | --- |
| API / service type | `exports` package containing the interface | Publishes the contract shared by consumer and provider. |
| Consumer | `requires` API and `uses` service type | Discovers and invokes implementations through the contract. |
| Provider | `requires` API and `provides ... with ...` | Registers the class that supplies an implementation. |

Overall relationship:

```text
com.example.greeter.app  --requires-->  com.example.greeter.api
          |                                  ^
          | uses Greeter                     | implements
          v                                  |
       ServiceLoader              com.example.greeter.english
                                             provides Greeter
```

The consumer does not need to declare `requires com.example.greeter.english`. It depends only on the API. The provider also depends on the API to implement the contract properly. When the application is resolved with service binding, matching providers on the module path can be brought into the module layer.

## 3. Complete Example with `ServiceLoader`

The example below has three modules: the API defines `Greeter`, the provider supplies an English greeting, and the application only declares `uses` and discovers the provider at runtime.

```text
src/
├── com.example.greeter.api/
│   ├── module-info.java
│   └── com/example/greeter/api/Greeter.java
├── com.example.greeter.english/
│   ├── module-info.java
│   └── com/example/greeter/english/EnglishGreeter.java
└── com.example.greeter.app/
    ├── module-info.java
    └── com/example/greeter/app/Main.java
```

**`src/com.example.greeter.api/module-info.java`**

```java
module com.example.greeter.api {
    exports com.example.greeter.api;
}
```

**`src/com.example.greeter.api/com/example/greeter/api/Greeter.java`**

```java
package com.example.greeter.api;

public interface Greeter {
    String greet(String name);
}
```

This is the public contract. The consumer only needs to know the `greet` method; the API does not depend on any concrete provider class.

**`src/com.example.greeter.english/module-info.java`**

```java
module com.example.greeter.english {
    requires com.example.greeter.api;

    provides com.example.greeter.api.Greeter
            with com.example.greeter.english.EnglishGreeter;
}
```

The provider declares that it supplies an implementation for the service type `Greeter`.

**`src/com.example.greeter.english/com/example/greeter/english/EnglishGreeter.java`**

```java
package com.example.greeter.english;

import com.example.greeter.api.Greeter;

public final class EnglishGreeter implements Greeter {
    public EnglishGreeter() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

With this provider class style, the implementation must be a public class with a public no-argument constructor. The implementation package does not need to be exported to the consumer.

**`src/com.example.greeter.app/module-info.java`**

```java
module com.example.greeter.app {
    requires com.example.greeter.api;
    uses com.example.greeter.api.Greeter;
}
```

This is the consumer-side declaration. The consumer reads the API and announces that it needs the `Greeter` service; it does not declare a direct dependency on the English provider module.

**`src/com.example.greeter.app/com/example/greeter/app/Main.java`**

```java
package com.example.greeter.app;

import com.example.greeter.api.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        Greeter greeter = ServiceLoader.load(Greeter.class)
                .findFirst()
                .orElseThrow(() -> new IllegalStateException("No Greeter provider found"));

        System.out.println(greeter.greet("Lan"));
    }
}
```

Compile from the directory containing `src`:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.greeter.api,com.example.greeter.english,com.example.greeter.app
```

Run the application:

```powershell
java --module-path out -m com.example.greeter.app/com.example.greeter.app.Main
```

STDOUT:

```text
Hello, Lan!
```

The consumer only invokes methods on the `Greeter` interface. When a different greeting style is needed, another provider can be added without modifying consumer code, as long as the provider conforms to the same contract and is placed on the module path / runtime layer.

## 4. What Happens If `uses` Is Missing?

When the consumer is a named module, `ServiceLoader.load(Greeter.class)` checks whether the calling module declares that it uses the service type. If `uses` is missing, attempting to look up providers can throw `ServiceConfigurationError` stating that the consumer module does not declare `uses` for that service.

Therefore, having only `requires com.example.greeter.api` is not enough. `requires` lets the consumer read the service type; `uses` declares that the consumer intends to look up providers of that service type.

Inspect the compiled descriptor by packaging the application into a JAR:

```powershell
New-Item -ItemType Directory -Force build | Out-Null
jar --create --file build/com.example.greeter.app.jar -C out/com.example.greeter.app .
jar --describe-module --file build/com.example.greeter.app.jar
```

The output should contain the corresponding lines:

```text
requires com.example.greeter.api
uses com.example.greeter.api.Greeter
```

This verifies that the `uses` directive is actually present in the descriptor of the packaged artifact.

## 5. How Do `uses` and `provides` Work Together?

`uses` is on the consumer side; `provides` is on the provider side. Both must name the exact same service type. The service type must be exported from the API module so other modules can read and use it.

Example:

```java
// Consumer
module com.example.greeter.app {
    requires com.example.greeter.api;
    uses com.example.greeter.api.Greeter;
}
```

```java
// Provider
module com.example.greeter.english {
    requires com.example.greeter.api;
    provides com.example.greeter.api.Greeter
            with com.example.greeter.english.EnglishGreeter;
}
```

The provider class in the example uses a public no-argument constructor. JPMS also supports a provider method: the class named in `provides` can declare a `public static provider()` method returning the service type or a compatible subtype. The provider method mechanism is useful when object creation requires a factory or custom configuration; the provider class does not necessarily have to implement the service interface itself in this case.

Do not export the provider package solely so `ServiceLoader` can see an implementation declared with `provides` in a named module. The consumer uses the public service type; JPMS handles the provider via the module descriptor.

## 6. Multiple Providers and Implementation Selection

A service can have multiple providers. `ServiceLoader` finds matching providers and loads them lazily. `findFirst()` suits an example with one provider or when the application accepts the first provider; discovery order should not be used as a business policy if the application needs to select a deterministic implementation.

When multiple providers exist, you can iterate over the results and apply the application's selection criteria. The `ServiceLoader.stream()` API provides `Provider<S>` to inspect the provider type before calling `get()` to instantiate it:

```java
ServiceLoader<Greeter> loader = ServiceLoader.load(Greeter.class);

loader.stream()
        .forEach(provider -> System.out.println(provider.type().getName()));
```

This snippet only prints the class names of discovered providers; it does not call `provider.get()` to create instances. If selection by configuration is needed, use application-defined names/metadata and handle the case where no matching provider exists.

`ServiceLoader` loads providers lazily and caches discovered providers within the loader instance. Calling `reload()` clears the cache so the next traversal reloads providers. A `ServiceLoader` instance is not designed for concurrent sharing across multiple threads; create an appropriate instance per thread or manage synchronized access if sharing is necessary.

## 7. When Using a Custom Module Layer

In an application that creates its own module layers, providers need to be resolved into that layer. `ServiceLoader.load(Greeter.class)` fits normal application flows; when querying a specific layer, the current API provides the overload `ServiceLoader.load(ModuleLayer layer, Class<S> service)`.

Provider discovery succeeds only if the provider has been included in the layer and its descriptor registers the right service. Placing a JAR in an arbitrary directory or simply having a JAR file on disk does not automatically make the provider appear in the running layer.

## 8. Classpath Applications vs. Named Module Applications

An application running on the classpath belongs to the unnamed module and therefore does not declare `uses` in `module-info.java`. The `ServiceLoader` mechanism still supports providers registered via a `META-INF/services/<service-name>` file on the classpath.

For modular applications using named modules, declare `uses` in the consumer and `provides ... with ...` in the provider within the module descriptors. The two provider registration mechanisms serve different deployment styles; there is no need to add a `META-INF/services` file for a provider already declared with `provides` in a named module.

## 9. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ServiceConfigurationError` reporting the consumer does not declare `uses` | A named module calls `ServiceLoader` but its descriptor is missing the `uses` directive. | Add `uses` with the exact service type to `module-info.java` and recompile. |
| No provider found | Provider is not on the module path/layer, lacks `provides`, specifies the wrong service type, or is not resolved. | Check the module descriptor, module name, and module path/layer configuration. |
| `package ... is not visible` | Consumer has not declared `requires` on the API module or the service package is not exported. | Check `requires` in the consumer and `exports` in the API module. |
| Provider cannot be instantiated | Provider class is not public, lacks a public no-argument constructor, or the provider method has the wrong signature. | Check the provider declaration for constructor or provider method rules. |
| Consumer depends on a concrete provider class | Consumer code imports the implementation instead of using the service type. | Depend only on the API and invoke the provider via `ServiceLoader`. |

Do not fix errors by exporting all implementation packages or adding a direct dependency from the consumer to each provider. Verify the three parts properly: the API exports the service type, the consumer declares `requires` + `uses`, and the provider declares `requires` + `provides`.

## 10. Checklist for Declaring the Consumer Side

1. The service type has a public package and is exported from the API module.
2. The consumer has `requires` for the module containing the service type.
3. The consumer has `uses` with the exact fully qualified name of the service type.
4. The provider has `requires` for the API and `provides ... with ...` matching the exact service type.
5. The provider is placed on the module path or in the module layer at runtime.
6. The consumer handles the case where no provider is found and defines a clear selection policy if multiple providers exist.
7. The package containing the implementation is kept unexported if the consumer does not need direct access.

Declaring `uses` makes a consuming module's service requirement explicit. Combining `requires` to read the API, `provides` to register implementations, and `ServiceLoader` to locate providers allows an application to replace or extend implementations without coupling the consumer to internal classes.