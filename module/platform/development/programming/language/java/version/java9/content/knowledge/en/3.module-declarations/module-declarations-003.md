# Declaring requires, exports, opens, uses, and provides in JPMS

JPMS (Java Platform Module System) is the module system introduced in Java 9 and remains part of the modern Java platform. Each named module describes its module name, dependencies, and the parts of its API that other modules are allowed to use. These declarations are placed in the **module-info.java** file at the root directory of the source module.

This lesson focuses on five common directives: **requires**, **exports**, **opens**, **uses**, and **provides**. They govern which modules a module can read, which packages are exposed, which packages allow reflection access, and how modules exchange services.

## 1. Structure of module-info.java

A module descriptor has the general form:

~~~java
module com.example.orders {
    requires com.example.common;
    exports com.example.orders.api;
    opens com.example.orders.model to com.example.orm;
}
~~~

- **module com.example.orders** declares the module name. This name must be unique within the running module configuration.
- **requires** declares a module that the current module needs to read.
- **exports** exposes a package so modules reading it can use public types in that package.
- **opens** permits reflection access to types and members in the package, including non-public members, according to the declared scope.

Every named module has a module descriptor. When compiled, the descriptor becomes **module-info.class**. An application running on the classpath and belonging to the unnamed module has no such module descriptor.

The **java.base** module is implicitly required by every named module. Therefore, there is no need to write **requires java.base;** in module-info.java.

To understand the directives, distinguish between two questions:

1. Does the current module have permission to read types declared in another module?
2. Is the package containing that type exposed or opened by the owning module to the accessing party?

**requires** addresses module readability. **exports** and **opens** address package accessibility. Having **requires** does not mean every package of the required module can be used.

## 2. The requires directive

**requires** creates a dependency relationship and enables the current module to read another module. If source code uses a type belonging to another module, the current module typically must have **requires** pointing to the module that owns that type; the package containing the type must also be exported by its owning module.

~~~java
module com.example.orders {
    requires com.example.common;
}
~~~

In this example, source code in **com.example.orders** can reference public types belonging to packages exported by **com.example.common**.

### 2.1. requires transitive

**requires transitive** propagates readability to modules that depend on the current module.

Suppose an API module exposes a type that uses a type from a model module in its method signature:

~~~java
module com.example.api {
    requires transitive com.example.model;
    exports com.example.api;
}
~~~

Another module only needs to declare:

~~~java
module com.example.client {
    requires com.example.api;
}
~~~

Module **com.example.client** can read public types exported by **com.example.model** because **com.example.api** declared a transitive dependency.

Use **requires transitive** when a type from a required module appears in the public API that consumers of the current module need to access. Avoid adding transitive to every dependency: it increases the number of modules downstream modules must read and can unintentionally broaden dependency scope.

**requires transitive** only propagates readability. It does not automatically export packages of the required module. The required module still must export the necessary packages.

### 2.2. requires static

**requires static** expresses a dependency required at compile time that may be absent at runtime:

~~~java
module com.example.metrics.adapter {
    requires static com.example.metrics.api;
}
~~~

This declaration fits optional integrations, such as an adapter that is only used when the application includes an additional metrics module.

Important condition: if the required module is absent at runtime, executing code must not instantiate or directly invoke types from that module. If an execution path still loads a class referencing the missing type, the application may encounter linkage or class-loading errors. For optional integrations, check for the presence of the module before loading the dependent implementation; you can use reflection or an API boundary that does not force the core code to directly reference the optional library.

Both modifiers can be combined when both semantics are genuinely needed:

~~~java
requires transitive static com.example.optional.api;
~~~

### 2.3. When to use requires?

- Use **requires** for direct dependencies that the source code needs to read.
- Use **requires transitive** when the current module's public API exposes types from a required module and clients need to read those types.
- Use **requires static** for dependencies mandatory at compile time but designed to be optionally absent at runtime.
- Avoid declaring unused dependencies or adding transitive merely to silence compile errors without understanding the API relationship.

## 3. The exports directive

**exports** exposes a package of the module. Modules that can read the owning module can access public types in the exported package, along with their valid public members according to Java access rules.

~~~java
module com.example.orders {
    exports com.example.orders.api;
}
~~~

In this example, package **com.example.orders.api** is the API that other modules can use. Other packages of the module remain encapsulated inside the module and do not automatically become public API.

### 3.1. Qualified exports

A package can be exported only to specific designated modules:

~~~java
module com.example.orders {
    exports com.example.orders.spi to com.example.plugin;
}
~~~

In that case, **com.example.orders.spi** is only exported to **com.example.plugin**. Other modules do not receive access to this package through the export relationship.

Qualified exports are useful for internal SPIs, plugins, or controlled integration modules. They help avoid broadly exposing a package meant only for a coordinating group of modules.

### 3.2. exports does not replace opens

**exports** serves normal access according to Java access rules. It does not allow a library to use reflection for deep access to private members of classes in the package.

If a framework needs reflection to read or assign private fields, consider **opens** in the next section. Do not open packages broadly just to fix a missing export error; determine what kind of access is actually needed.

## 4. The opens directive

**opens** allows reflection to perform deep access into types in a package at runtime. This permission includes accessing non-public members when the reflection mechanism and access policy permit it.

~~~java
module com.example.orders {
    opens com.example.orders.model;
}
~~~

The declaration above opens package **com.example.orders.model** for reflection from other modules. It does not make the package an API that can be directly referenced in source code of other modules. For clients to use public types in the normal way, the package still needs **exports**.

### 4.1. Qualified opens

If only one framework or integration module needs reflection, restrict the scope:

~~~java
module com.example.orders {
    opens com.example.orders.model to com.example.orm;
}
~~~

In this example, the model package is only opened to module **com.example.orm**. Other modules do not gain reflection access via this declaration.

This is usually the right choice when a framework needs to map entities, read annotations, or access private fields. The target module name must match the actual module name of the integrated library.

### 4.2. open module

An entire module can be declared open:

~~~java
open module com.example.integration {
    requires com.example.core;
}
~~~

Every package in this module is opened for reflection. However, **an open module does not automatically export packages**; normal access from other modules' source code still requires appropriate **exports** directives.

Because opening all packages has a broad scope, only use **open module** when the entire module genuinely needs that reflection capability. An open module cannot declare individual **opens** directives; if only a few packages need to be opened, use corresponding **opens** directives inside a regular module.

### 4.3. Distinguishing exports and opens

| Declaration | Purpose | Normal source code access | Deep reflection |
|---|---|---|---|
| **exports p** | Expose package p | Yes, for public types | Does not grant access to private members |
| **exports p to m** | Expose p to module m | Yes, only for m | Does not grant deep access |
| **opens p** | Open p for reflection | No | Yes |
| **opens p to m** | Open p for reflection from m | No | Yes, only for m |
| **open module** | Open all packages for reflection | Does not automatically export packages | Yes |

A package can be both exported and opened if the application requires both normal API access and reflection. Choose the narrowest scope that satisfies actual requirements.

## 5. The uses and provides directives

**uses** and **provides** are two directives used for JPMS's service mechanism. They allow a module to consume an abstraction without depending directly on the implementation module.

- **uses** declares that the current module uses a service type.
- **provides ... with ...** declares that the current module provides one or more implementations for that service type.

This mechanism is typically used together with **java.util.ServiceLoader**.

### 5.1. uses in the service-consuming module

Example of an application module using the GreetingService interface:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
~~~

The application module must read the module containing the service type, here **com.example.spi**. The **uses** directive records the service requirement so the module system can discover corresponding providers.

The consuming module does not need to declare **requires com.example.provider** for each implementation. This is a key point enabling the application to depend on an abstraction rather than tightly coupling to a specific provider.

### 5.2. provides in the service-providing module

The implementation module declares the provider:

~~~java
module com.example.provider {
    requires com.example.spi;
    provides com.example.spi.GreetingService
        with com.example.provider.EnglishGreetingService;
}
~~~

The provider module must read the module containing the service type. In the common approach using an implementation class, the provider class must be public, non-abstract, and have a public no-arg constructor.

The package containing the provider class does not need to be exported to the consuming module solely for ServiceLoader to instantiate the provider. As a result, the implementation can remain encapsulated inside the provider module.

### 5.3. Provider method

In addition to a class directly implementing the service type, a provider can use a public factory class with a **public static provider()** method returning the service type:

~~~java
public final class GreetingProviderFactory {
    public static GreetingService provider() {
        return new EnglishGreetingService();
    }
}
~~~

The module descriptor still uses the form **provides ServiceType with ProviderClass;**. In this case, the provider class does not have to directly implement the service interface; the module system invokes the provider method to obtain the service instance.

Choose a clear and consistent way to provide the service. For the practical example below, we use an implementation class with a public no-arg constructor.

## 6. Complete example: ServiceLoader with three modules

The example has three independent modules:

- **com.example.spi** defines the service interface and exports the package containing the interface.
- **com.example.provider** provides an implementation using the **provides** directive.
- **com.example.app** consumes the service using the **uses** directive.

Directory structure:

~~~text
src/
├── com.example.spi/
│   ├── module-info.java
│   └── com/example/spi/GreetingService.java
├── com.example.provider/
│   ├── module-info.java
│   └── com/example/provider/EnglishGreetingService.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 6.1. SPI module

File **src/com.example.spi/module-info.java**:

~~~java
module com.example.spi {
    exports com.example.spi;
}
~~~

File **src/com.example.spi/com/example/spi/GreetingService.java**:

~~~java
package com.example.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

Package **com.example.spi** is exported because the application and provider need to reference the **GreetingService** interface.

### 6.2. Provider module

File **src/com.example.provider/module-info.java**:

~~~java
module com.example.provider {
    requires com.example.spi;
    provides com.example.spi.GreetingService
        with com.example.provider.EnglishGreetingService;
}
~~~

File **src/com.example.provider/com/example/provider/EnglishGreetingService.java**:

~~~java
package com.example.provider;

import com.example.spi.GreetingService;

public final class EnglishGreetingService implements GreetingService {
    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The provider module needs **requires com.example.spi** to read the service interface. Package **com.example.provider** does not need to be exported because the application does not call the **EnglishGreetingService** class directly; ServiceLoader locates the implementation via the **provides** declaration.

### 6.3. Application module

File **src/com.example.app/module-info.java**:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
~~~

File **src/com.example.app/com/example/app/Main.java**:

~~~java
package com.example.app;

import java.util.ServiceLoader;
import com.example.spi.GreetingService;

public final class Main {
    public static void main(String[] args) {
        GreetingService service = ServiceLoader.load(GreetingService.class)
            .findFirst()
            .orElseThrow(() -> new IllegalStateException(
                "No GreetingService provider found"
            ));

        System.out.println(service.greet("Java JPMS"));
    }
}
~~~

The application knows only **GreetingService**. It neither imports nor directly instantiates **EnglishGreetingService**. Choosing the implementation is delegated to ServiceLoader and the module system.

### 6.4. Compiling and running

Requires JDK 17 or later. Run the following commands from the directory containing **src**:

~~~bash
javac -d out --module-source-path src -m com.example.spi,com.example.provider,com.example.app
java --module-path out --add-modules com.example.provider -m com.example.app/com.example.app.Main
~~~

The first command compiles the three modules into the **out** directory. The second command runs the main class of the application module; **--add-modules com.example.provider** adds the provider into the module configuration when launching the example.

Stdout output:

~~~text
Hello, Java JPMS!
~~~

If the greeting text in **EnglishGreetingService** is changed, the application still does not need to know the provider class name. This is the primary benefit of service abstraction: providers can be swapped without modifying consuming code, as long as the provider still provides the same service type and is included in the runtime configuration.

## 7. Relationships between directives

A module descriptor can be read through the following questions:

1. **Which modules does the module need to read?** Declare with **requires**.
2. **Which packages does the module need to expose to external source code?** Declare with **exports**.
3. **Which frameworks need reflection into which packages?** Declare with **opens**, or **open module** if opening everything is genuinely required.
4. **Which services does the module need to consume?** Declare with **uses**.
5. **Which services does the module provide implementations for?** Declare with **provides ... with ...**.

Directives can appear together in a single descriptor. For example:

~~~java
module com.example.application {
    requires com.example.domain;
    requires transitive com.example.shared.api;

    exports com.example.application.api;
    opens com.example.application.model to com.example.orm;

    uses com.example.shared.api.AuditService;
}
~~~

The declaration above illustrates a module that has dependencies, exposes an API, opens a model package to a framework, and consumes a service. Each directive addresses a distinct kind of relationship; do not use **opens** instead of **requires**, or **exports** instead of **uses**.

## 8. Common errors and how to handle them

### 8.1. Module not found

**Cause:** the module declared in **requires** is not on the module path or the module name does not match.

**Resolution:** verify the name in module-info.java, the artifact location, and the **--module-path** argument when compiling or running.

### 8.2. Package not exported

**Cause:** the module already has **requires**, but the package containing the needed type has not been exported by the owning module.

**Resolution:** check the module descriptor of the module owning the type. Only export packages that truly belong to the public API; if there is no need to expose it, consider changing the design so it does not depend on an internal package.

### 8.3. Reflection denied

**Cause:** a framework needs to access non-public members, but the package has not been opened to the framework module.

**Resolution:** add **opens package.name to target.module;** with the exact package and target module needing access. Only use **open module** if all packages need to be opened.

### 8.4. ServiceLoader cannot find a provider

**Possible causes:**

- The consuming module has not declared **uses**.
- The provider module has not declared **provides** for the exact service type.
- The provider does not meet constructor or provider method requirements.
- The provider module is not on the module path or has not been included in the active module configuration.
- The service type is not exported by its module to the provider module and consuming module.

**Resolution:** inspect the descriptors of SPI, provider, and app in sequence; verify that the service type name matches identically; check the module path and root modules configuration at runtime. Do not work around this by directly importing the implementation into the application if the goal is to preserve the service discovery model.

### 8.5. Mixing up exports and opens

**Cause:** using **exports** to resolve a reflection error or using **opens** expecting source code in another module to directly reference types in the package.

**Resolution:** determine whether the error occurs at compile time or runtime. Errors accessing types in source code typically involve **requires** or **exports**. Deep access errors via reflection typically involve **opens**.

## 9. Checklist when writing module-info.java

- Module name and names in directives match the actual module descriptors.
- Only declare necessary dependencies; choose **requires**, **requires transitive**, or **requires static** according to exact intent.
- Only export API packages needed by other modules.
- Only open packages where frameworks genuinely need reflection.
- Consuming modules declare **uses** for the service type.
- Providing modules declare **provides** with a valid provider.
- All required modules are present in the module path configuration at runtime.
- Do not expose implementation packages if clients only need the service abstraction.

When designing for JPMS, start with the API the module must provide and the dependencies it truly needs to read. Then decide which packages are exported, which packages need opening for reflection, and which services should be discovered via ServiceLoader. This organization keeps module boundaries clear, reduces direct coupling between implementations and clients, and makes application components easier to replace.
