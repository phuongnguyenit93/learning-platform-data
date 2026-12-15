# Keeping Implementation Modules Independent from Service-Consuming Code

The Java Platform Module System (JPMS) supports service architectures through two directives in `module-info.java`: `uses` and `provides`. Combined with `ServiceLoader`, these directives let an application module depend on a stable service contract while implementation modules can be added, replaced, or removed independently.

The core idea is separating three roles:

- **Service API** defines the interface or abstract class understood by all parties.
- **Consumer module** uses the service through the Service API and declares `uses`.
- **Provider module** implements the service, depends on the Service API, and declares `provides ... with ...`.

The consumer does not need to `requires` the provider module and does not import implementation classes. At runtime, JPMS can link observable providers into the module graph via service binding.

## 1. Architecture and Dependency Direction

Suppose an application needs to format messages. The `MessageFormatter` contract resides in an API module. The application calls `ServiceLoader` to locate formatters. An implementation module supplies `UppercaseFormatter`.

```text
com.example.app
    | requires + uses
    v
com.example.message.api
    ^
    | requires + provides
com.example.message.provider.upper
```

Relationships to preserve:

1. The consumer reads the Service API because it invokes types defined in the API.
2. The provider reads the same Service API because its implementation class must fulfill the contract.
3. The consumer declares `uses` for the service type.
4. The provider declares `provides` and lists the implementation class.
5. The consumer does not declare `requires` on the provider; nor does the provider need to know the consumer module.

As a result, `com.example.message.provider.upper` can be replaced with another provider without editing the application's source code or `module-info.java`, as long as the new provider implements the same service contract.

## 2. `uses` and `provides` in JPMS

### `uses` — declaring service consumption

The consumer module declares the service type it wants to look up:

```java
module com.example.app {
    requires com.example.message.api;
    uses com.example.message.api.MessageFormatter;
}
```

`uses` does not create a direct dependency on a concrete implementation. It declares a service dependence so the module system knows this module requires providers of that service type.

For a named module, declaring `uses` is required when calling `ServiceLoader.load(...)` for the service type. Omitting this declaration can cause `ServiceLoader` to throw `ServiceConfigurationError` because the caller module has not declared that it uses the service.

### `provides ... with ...` — registering an implementation

The provider module declares the implementation class:

```java
module com.example.message.provider.upper {
    requires com.example.message.api;
    provides com.example.message.api.MessageFormatter
            with com.example.message.provider.upper.UppercaseFormatter;
}
```

`provides` specifies the service type and one or more provider classes. The provider module must read the module containing the service type. The provider class in the example is a `public` class implementing the service interface with a default public no-argument constructor.

The package containing the provider class does not need to be exported to the consumer just so `ServiceLoader` can instantiate the provider. This keeps the implementation encapsulated inside the provider module.

## 3. How Does ServiceLoader Find Providers?

`ServiceLoader` belongs to `java.util` in `java.base`. The consumer loads implementations via the service type:

```java
ServiceLoader<MessageFormatter> loader =
        ServiceLoader.load(MessageFormatter.class);

for (MessageFormatter formatter : loader) {
    // Use the contract without needing to know the concrete implementation class.
}
```

With named modules, the process consists of these steps:

1. The application is launched and the module graph is resolved.
2. The consumer module declares `uses MessageFormatter`.
3. JPMS searches observable provider modules that declare `provides MessageFormatter with ...`.
4. Service binding brings matching providers into the module graph during resolution.
5. `ServiceLoader` discovers and instantiates providers as the consumer traverses the results.

Iterating `ServiceLoader` is lazy: providers are discovered and instantiated when results are consumed. Multiple providers can supply the same service simultaneously; the consumer should handle each result rather than depending on one concrete implementation.

If no matching provider exists, the loop has zero elements. The application can use a fallback or report that the service is not configured.

## 4. Complete Example with Three Modules

The example below uses three independent modules. The consumer knows only the `MessageFormatter` interface; the provider can be replaced without editing consumer code.

### Directory Structure

```text
src/
├── com.example.message.api/
│   ├── module-info.java
│   └── com/example/message/api/MessageFormatter.java
├── com.example.message.provider.upper/
│   ├── module-info.java
│   └── com/example/message/provider/upper/UppercaseFormatter.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

### Service API Module

`src/com.example.message.api/module-info.java`:

```java
module com.example.message.api {
    exports com.example.message.api;
}
```

The API package is exported because both the consumer and the provider need access to the service type.

`src/com.example.message.api/com/example/message/api/MessageFormatter.java`:

```java
package com.example.message.api;

public interface MessageFormatter {
    String format(String message);
}
```

The interface is the shared contract. It does not reference any provider class.

### Provider Module

`src/com.example.message.provider.upper/module-info.java`:

```java
module com.example.message.provider.upper {
    requires com.example.message.api;
    provides com.example.message.api.MessageFormatter
            with com.example.message.provider.upper.UppercaseFormatter;
}
```

`src/com.example.message.provider.upper/com/example/message/provider/upper/UppercaseFormatter.java`:

```java
package com.example.message.provider.upper;

import com.example.message.api.MessageFormatter;
import java.util.Locale;

public final class UppercaseFormatter implements MessageFormatter {
    public String format(String message) {
        return "UPPER: " + message.toUpperCase(Locale.ROOT);
    }
}
```

The provider class is not exported from `module-info.java`. The consumer does not need to import or know the name of this class.

### Consumer Module

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.message.api;
    uses com.example.message.api.MessageFormatter;
}
```

Notice that the descriptor does not contain `requires com.example.message.provider.upper`.

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.message.api.MessageFormatter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        int count = 0;
        for (MessageFormatter formatter : ServiceLoader.load(MessageFormatter.class)) {
            count++;
            System.out.println(formatter.format("Java modules"));
        }
        if (count == 0) {
            System.out.println("No provider found");
        }
    }
}
```

Consumer code imports only `MessageFormatter` and `ServiceLoader`. It contains neither the name `UppercaseFormatter` nor any call to the implementation's constructor.

## 5. Compiling and Running

Run from the root directory containing `src/` using JDK 9 or later. Create the output directory:

```bash
mkdir -p out
```

Compile all three modules:

```bash
javac --module-source-path src -d out -m com.example.message.api,com.example.message.provider.upper,com.example.app
```

`--module-source-path src` specifies where the module source trees live; `-m` selects the modules to compile. After compilation, `out` contains three exploded module directories.

Run the consumer on the module path:

```bash
java --module-path out --module com.example.app/com.example.app.Main
```

Exact output:

```text
UPPER: JAVA MODULES
```

The application finds the provider and invokes it through the interface. There is no direct compile-time dependency from `com.example.app` to `com.example.message.provider.upper`.

### Observing Service Binding

Add `--show-module-resolution` to view the module graph at startup:

```bash
java --show-module-resolution --module-path out --module com.example.app/com.example.app.Main
```

The beginning of the output will include lines similar to:

```text
root com.example.app ...
com.example.app requires com.example.message.api ...
com.example.app binds com.example.message.provider.upper ...
com.example.message.provider.upper requires com.example.message.api ...
```

The paths and other `binds` lines depend on the JDK. The line `com.example.app binds com.example.message.provider.upper` shows that the provider was brought into the module graph via service binding.

### Inspecting Consumer and Provider Descriptors

```bash
java --module-path out --describe-module com.example.app
java --module-path out --describe-module com.example.message.provider.upper
```

The consumer descriptor has `requires com.example.message.api` and `uses com.example.message.api.MessageFormatter`. The provider descriptor has `requires com.example.message.api` and `provides ... with ...`. The provider package is shown as a package contained in the module; it has no `exports` directive.

## 6. Replacing or Removing a Provider Without Modifying the Consumer

You can replace `com.example.message.provider.upper` with another provider, such as a lowercase formatter provider. The new provider:

- Reads `com.example.message.api`.
- Supplies the same `MessageFormatter` service type via `provides`.
- Is placed on the module path at runtime.

The consumer still compiles and runs with the exact same `module-info.java` and `Main` code. If the module path contains only the consumer and the Service API without a provider, the application still starts and prints:

```text
No provider found
```

This demonstrates that a provider is an independently replaceable deployment component. The consumer decides how to handle the case when no service is installed.

## 7. Common Errors

| Error or Symptom | Cause | Resolution |
| --- | --- | --- |
| `ServiceConfigurationError` reporting the consumer does not declare `uses` | A named module calls `ServiceLoader` without a service dependence | Add `uses` with the exact service type to the consumer's `module-info.java` |
| No provider found | Provider module is not on the module path or does not declare `provides` for the exact service type | Check the module path and descriptor using `--describe-module` |
| Provider fails to compile | Provider module has not declared `requires` on the Service API module or the implementation does not satisfy the interface | Add the API dependency and fix the implementation signature |
| Consumer fails to compile when importing the service type | Consumer has not declared `requires` on the API module or the API package is not exported | Check `requires` and `exports` |
| Consumer has to import the implementation class | The design leaked provider details into the consumer | Switch the dependency type to the Service API and use `ServiceLoader` |
| Provider class cannot be instantiated | Provider does not meet provider class rules, such as lacking a public no-argument constructor in a regular class provider | Provide an appropriate constructor or use a provider method per the ServiceLoader API |
| Provider is found, but instantiation fails | Error in the constructor/provider method or runtime dependencies | Read the root cause of `ServiceConfigurationError` and inspect provider dependencies |

## 8. Service Design Principles

1. **Design the Service API first.** Place interfaces and data exchange types in a small, stable API module; avoid having the API reference providers back.
2. **Consumers depend only on the contract.** Use `requires` for the API module and `uses` for the service type; do not add `requires` to implementations.
3. **Providers depend only on the contract.** Providers use `requires` on the API and register via `provides`.
4. **Keep implementation packages closed.** Do not export provider packages if consumers do not need direct access to implementations.
5. **Place providers on the module path at deployment time.** Service binding can only select providers that are observable and resolvable by the module system.
6. **Handle missing providers.** Use a fallback, required configuration, or error message matching business requirements.
7. **Do not force provider ordering.** If the application needs to pick a concrete implementation, design explicit attributes/metadata or selection rules rather than relying on discovery order.
8. **Keep the contract compatible.** When replacing a provider, the new implementation must continue to satisfy the service API used by the consumer.

## 9. Takeaways

- `uses` declares that a consumer needs a service type.
- `provides ... with ...` registers an implementation in a provider module.
- `ServiceLoader.load(ServiceType.class)` locates providers through the service contract.
- Consumers must read the Service API, but do not need to read provider modules.
- Providers must read the Service API, but do not need to know consumer modules.
- JPMS service binding can resolve observable providers into the module graph at startup.
- Provider packages can remain unexported; consumers work only with the public interface.

## References

- [Java SE 24 API — `ServiceLoader`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/ServiceLoader.html)
- [Java Language Specification — Service Dependences, §7.7.4](https://docs.oracle.com/en/java/javase/24/docs/specs/jls/jls-7.html#jls-7.7.4)
- [Java Launcher — Module path and module resolution options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)