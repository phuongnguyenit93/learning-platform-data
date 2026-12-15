# ServiceLoader, Service Providers, and Binding Services in the Runtime

## 1. What Problem Do Services and Service Providers Solve?

An application may have multiple implementations for the same capability: multiple encoders, database drivers, document converters, or security providers. If application classes call each implementation directly, application code becomes coupled to concrete class names and must change whenever providers are added or replaced.

Java provides the Service Provider Interface (SPI) mechanism to decouple contracts from implementations:

- **Service:** an interface or abstract class describing a capability that the application needs.
- **Service provider:** an implementation that supplies that capability.
- **ServiceLoader:** an API that discovers and loads providers at runtime.

The application references only the service contract. Providers can be implemented in named modules or packaged as JARs on the classpath. This mechanism is useful for plugins, drivers, and extensible architectures.

`ServiceLoader` has been a stable API since older Java versions. Since Java 9, JPMS added declarations for services and providers in module descriptors via `uses` and `provides`. `jlink --bind-services` uses service information in the module graph to link provider modules into the runtime image.

## 2. Declaring a Service Contract

Suppose an application needs codec factories. The service contract can be:

~~~java
package com.example.codec.api;

public interface CodecFactory {
    String format();
    byte[] encode(byte[] input);
}
~~~

This interface resides in a separate API module:

~~~java
module com.example.codec.api {
    exports com.example.codec.api;
}
~~~

The module exports the API package so application and provider modules can reference the `CodecFactory` type. The interface does not need to know where providers live or how many implementations exist.

## 3. Declaring a Provider in a Module Descriptor

A modular provider declares the service it provides using the `provides ... with ...` directive.

Example module providing a codec for the PNG format:

~~~java
package com.example.codec.png;

import com.example.codec.api.CodecFactory;

public final class PngCodecFactory implements CodecFactory {
    public PngCodecFactory() {
    }

    @Override
    public String format() {
        return "png";
    }

    @Override
    public byte[] encode(byte[] input) {
        // Illustrative example: actual encoding is handled by a library.
        return input.clone();
    }
}
~~~

Module descriptor:

~~~java
module com.example.codec.png {
    requires com.example.codec.api;
    provides com.example.codec.api.CodecFactory
            with com.example.codec.png.PngCodecFactory;
}
~~~

Points to remember:

- The provider module must be present on the module path when resolving the module graph.
- The `provides` directive specifies the service type and the provider type.
- A regular provider class must be a public, concrete type with a public no-argument constructor; a module may also declare a `public static provider()` method following `ServiceLoader` rules.
- The package containing the provider implementation usually does not need to be exported. The application interacts through the service contract, keeping implementation details encapsulated.

Do not declare a provider module as a regular `requires` dependency of the application just to discover the provider. Service binding is designed so the application depends on the service contract and discovers implementations via `ServiceLoader`.

## 4. Declaring That an Application Uses a Service

The application module must read the API module and declare the service using the `uses` directive:

~~~java
module com.example.imageapp {
    requires com.example.codec.api;
    uses com.example.codec.api.CodecFactory;
}
~~~

`requires` allows the application to reference the `CodecFactory` interface. `uses` declares that the module will look up providers for that service.

If code in a named module calls `ServiceLoader.load(CodecFactory.class)` while its module descriptor lacks `uses`, provider lookup fails with `ServiceConfigurationError`. That is a module configuration error, not a missing-module error in the runtime image.

## 5. Discovering and Using Providers with ServiceLoader

The application obtains providers through the service contract:

~~~java
package com.example.imageapp;

import com.example.codec.api.CodecFactory;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader<CodecFactory> loader =
                ServiceLoader.load(CodecFactory.class);

        boolean found = false;
        for (CodecFactory factory : loader) {
            found = true;
            System.out.println("Provider: " + factory.getClass().getName());
            System.out.println("Format: " + factory.format());
        }

        if (!found) {
            System.out.println("No codec provider found");
        }
    }
}
~~~

`ServiceLoader` locates providers as the application iterates over the iterator or stream. Loading is generally lazy; creating a `ServiceLoader` instance does not mean all providers have been instantiated immediately.

If you need to inspect metadata or filter providers before instantiation, you can use `stream()`:

~~~java
ServiceLoader<CodecFactory> loader =
        ServiceLoader.load(CodecFactory.class);

loader.stream()
        .filter(provider -> provider.type().getSimpleName().contains("Png"))
        .map(ServiceLoader.Provider::get)
        .forEach(factory -> System.out.println(factory.format()));
~~~

The application should handle the case of no providers as well as provider configuration errors. When iterating providers, `ServiceLoader` can throw `ServiceConfigurationError` if a provider declaration or instantiation is invalid. Do not assume there is always exactly one provider; service design should allow choosing providers based on capabilities or implementation quality.

## 6. Providers Packaged on the Classpath

SPI does not require every provider to be a named module. A provider can be packaged inside a JAR on the classpath. In that case, Java discovers the provider via a configuration file in the `META-INF/services` directory.

For the service `com.example.codec.api.CodecFactory`, the provider JAR contains the file:

~~~text
META-INF/services/com.example.codec.api.CodecFactory
~~~

UTF-8 file contents, one provider class per line:

~~~text
com.example.codec.png.PngCodecFactory
~~~

The provider declared in this file must be a public, concrete class with a public no-argument constructor so `ServiceLoader` can instantiate it using the classpath mechanism.

A classpath application can discover providers using the same API:

~~~java
ServiceLoader<CodecFactory> loader =
        ServiceLoader.load(CodecFactory.class);
~~~

The difference is how the provider is declared:

| Deployment style | Provider declaration |
| --- | --- |
| Named module | `provides Service with Provider` directive in `module-info.java` |
| JAR on the classpath | `META-INF/services/<fully-qualified-service-name>` file |

Classpath provider JARs and provider modules are two different SPI deployment styles. With classpath JARs, the provider and its dependencies must be distributed with the application and placed on the classpath used by the launcher.

## 7. Service Binding and the Role of jlink --bind-services

When creating a minimal runtime image, `jlink` starts from the root modules selected with `--add-modules` and then resolves module dependencies. If a provider module is discovered only via `ServiceLoader`, it may not be in the application's direct `requires` dependencies.

The `jlink --bind-services` option instructs the tool to link service-provider modules together with their dependencies via service binding. The consumer module must declare `uses`; provider modules must declare `provides`; and providers must be observable on the module path.

Example:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;providers" --add-modules com.example.imageapp --bind-services --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

In this command:

1. `com.example.imageapp` is the root module.
2. `uses com.example.codec.api.CodecFactory` indicates the service needed by the application.
3. The provider module has a `provides` directive for that service and resides in `providers`.
4. `--bind-services` links matching provider modules along with their dependencies into the runtime image.

There is no need to list every provider manually if service binding can locate providers on the module path. If the application selects an implementation by class name from configuration without using SPI, `--bind-services` cannot infer that selection; the corresponding module must be added with `--add-modules`.

## 8. Discovering Available Providers on the Module Path

The JDK provides the `jlink --suggest-providers` option to suggest modules that provide a given service type:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;providers" --suggest-providers com.example.codec.api.CodecFactory
~~~

The output shows observable modules that declare providers for the requested service. This tool helps inspect the module path before building the runtime image.

If a provider does not appear:

- Check whether the provider JAR is on the module path or only on the classpath.
- Check whether the module descriptor has a `provides` directive for the exact service type.
- Check whether the API module containing the service type is included on the module path.
- Check whether the service name and provider name match the actual packages and modules.

`--suggest-providers` only suggests providers observable to the tool. It does not replace testing `ServiceLoader` on the final runtime image.

## 9. Default Behavior Change in jpackage Starting in JDK 25

This is an important detail when migrating applications across modern JDKs. Before JDK 25, `jpackage` automatically created runtime images with service bindings enabled. Starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings.

Consequently, a modular application using provider modules via `ServiceLoader` might work when packaged with an older JDK yet fail to find providers after moving to `jpackage` from JDK 25+ unless service binding is enabled.

To tell `jpackage` to pass `--bind-services` to `jlink`, use `--jlink-options`:

~~~powershell
jpackage --type app-image --name ImageApp --module-path "mods;providers" --module com.example.imageapp/com.example.imageapp.Main --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest dist
~~~

When specifying `--jlink-options`, keep the default optimization options you need. The example above preserves `--strip-native-commands`, `--strip-debug`, `--no-man-pages`, and `--no-header-files`, while adding `--bind-services`.

If you already created the runtime separately using `jlink --bind-services`, pass that runtime to `jpackage --runtime-image`. In that case `jpackage` uses the existing runtime image; service binding must be done during the `jlink` step.

Do not rely on older JDK `jpackage` defaults when deploying with JDK 25 or later. Configure service binding explicitly and test the application after packaging.

## 10. Classpath Service Providers Are Not Bound by jlink Like Provider Modules

`jlink --bind-services` works with service providers declared in module descriptors and observable on the module path. It does not inspect `META-INF/services` files inside classpath JARs to turn those JARs into provider modules in the runtime image.

If the provider is a classpath JAR:

- Place the provider JAR in `jpackage`'s input directory.
- Ensure the `META-INF/services` file is preserved inside the JAR.
- Ensure the launcher includes that JAR on the classpath.
- Test `ServiceLoader.load(Service.class)` using the application image's launcher.

For classpath applications, the runtime image contains the required JDK modules; the application and provider JARs still reside in the application image. `--bind-services` does not replace packaging classpath JARs.

If the provider is implemented in a named module, place the module on the module path and declare `provides`. Service binding can then include the provider module in the runtime image.

## 11. Verifying the Runtime Image and Service Discovery

After creating the runtime image, you can inspect linked modules:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

If using provider modules, verify the provider module name appears in the list. However, the module's presence in the image does not prove `ServiceLoader` finds or instantiates the provider successfully.

Run the application using the runtime image itself:

~~~powershell
.\build\runtime\bin\java.exe -m com.example.imageapp/com.example.imageapp.Main
~~~

Verify:

- The consumer module declares `uses` for the right service.
- The provider module declares `provides` for the right service and implementation.
- The provider module is resolved and present in the runtime image.
- The constructor or provider method initializes successfully.
- The provider's dependencies are present.
- If using a classpath provider, the JAR and `META-INF/services` file are inside the application image.
- The application handles the case of zero providers or multiple providers.

For plugin modules placed in a separate module layer, you can use `ServiceLoader.load(layer, Service.class)` to look up providers in that layer and its parent layers. This API finds providers in named modules of the layer, not providers in unnamed modules on the classpath.

## 12. Common Errors

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `ServiceConfigurationError` from consumer module | Missing `uses` directive | Add `uses` in the module descriptor |
| Provider module not found | Missing `provides` directive, or module absent from module path or runtime image | Check descriptor, `--module-path`, and `--bind-services` |
| Provider class fails to instantiate | Invalid constructor/provider method or missing dependency | Check provider type and dependencies |
| Works on full JDK but fails on runtime image | Provider module was not bound when creating the image | Use `jlink --bind-services` or `jpackage --jlink-options` |
| Providers disappear after upgrading to JDK 25+ | `jpackage` no longer binds services by default | Add `--bind-services` to `--jlink-options` |
| Classpath provider not found | JAR missing from classpath or missing `META-INF/services` | Check input directory, launcher, and service configuration file |
| `ServiceLoader` misses providers in plugin layer | Using overload with wrong class loader or layer | Use `ServiceLoader.load(layer, Service.class)` when providers belong to a separate layer |

## 13. Recommended Implementation Workflow

1. Define the service contract and a module exporting the service API.
2. Declare `uses` in the consumer module.
3. Declare `provides ... with ...` in each provider module; for classpath providers, create `META-INF/services` files.
4. Place provider modules on the module path or provider JARs on the classpath according to the deployment model.
5. For modular runtime images, use `jlink --bind-services` if automatic linking of provider modules is needed.
6. With `jpackage` JDK 25+, pass `--bind-services` via `--jlink-options` if the application needs service binding.
7. Inspect the module list and run `ServiceLoader` tests against the actual runtime/application image.
8. Test edge cases with no providers, multiple providers, and provider initialization failures.

**Remember:** `ServiceLoader` decouples service contracts from implementations; `uses` and `provides` describe service relationships in JPMS; `jlink --bind-services` links provider modules and their dependencies into the runtime image. Classpath provider JARs use `META-INF/services` and must be packaged separately. Starting in JDK 25, `jpackage` no longer binds services automatically by default, so enable `--bind-services` explicitly when your application relies on this mechanism.

## Official References

- [ServiceLoader — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [Packaging Overview — JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [JDK 25 Release Notes — jpackage service bindings](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html)
