# ServiceLoader.Provider, stream, and Instantiation Timing

JPMS allows a module to consume a service through an interface or abstraction without depending directly on individual implementation classes. **ServiceLoader** discovers registered providers; since Java 9, this API also provides **ServiceLoader.Provider<S>** and **ServiceLoader.stream()** so an application can inspect provider type information, filter, or sort choices before creating objects.

The key point of this lesson is distinguishing three moments:

1. Creating the **ServiceLoader** object.
2. Discovering providers and obtaining **Provider<S>** handles.
3. Creating the service instance with **Provider.get()** or obtaining an instance via **Iterator.next()**.

Understanding this order helps avoid instantiating unselected providers, reduces side effects, and controls when a framework or application executes a constructor or provider method.

## 1. ServiceLoader and the Provider Mechanism

A service is typically defined by an interface or supertype used by the application. A provider is the component that supplies an implementation of that service.

For example, an SPI module declares:

~~~java
package com.example.spi;

public interface GreetingService {
    String greet(String name);
}
~~~

The application module only needs to know **GreetingService**. Implementations can be supplied by independent modules and discovered at runtime.

In JPMS, the consuming module declares **uses**:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
~~~

The providing module declares **provides ... with ...**:

~~~java
module com.example.provider {
    requires com.example.spi;
    provides com.example.spi.GreetingService
        with com.example.provider.EnglishGreetingService;
}
~~~

For applications running on the classpath, ServiceLoader also supports provider configuration via the file **META-INF/services/<fully-qualified-service-name>**. For named modules, declare service relationships in **module-info.java** so the module system manages provider discovery.

ServiceLoader can find multiple providers for the same service. The application does not need to instantiate implementations directly by calling concrete constructors; it asks ServiceLoader to locate providers by service type.

## 2. What Is ServiceLoader.Provider<S>?

Introduced in Java 9, **ServiceLoader.Provider<S>** represents a provider as a handle whose type can be inspected before obtaining an instance.

Core API:

~~~java
public interface ServiceLoader.Provider<S>
        extends Supplier<S> {

    Class<? extends S> type();

    S get();
}
~~~

- **type()** returns the Class of the provider type. If the provider is a direct implementation class, this is the implementation class. If the provider uses a provider method, this is the return type of the **provider()** method.
- **get()** obtains a service instance from the provider. For a class provider, ServiceLoader instantiates the provider class. For a provider method, ServiceLoader invokes the declared factory method.
- Because **Provider<S>** extends **Supplier<S>**, the handle also has a **get()** method under the Supplier contract.

Difference between the service type and the provider type:

- **GreetingService.class** is the service type requested by the application.
- **EnglishGreetingService.class** or **VietnameseGreetingService.class** is the concrete provider type discovered by ServiceLoader.

Thanks to **type()**, the application can inspect the class name, annotations, or metadata of an implementation before calling **get()**.

## 3. ServiceLoader.stream()

**stream()** returns:

~~~java
Stream<ServiceLoader.Provider<S>>
~~~

It returns a stream of provider handles, not a stream of service instances. This is a crucial difference compared to iterating directly over **ServiceLoader<S>**.

Example:

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

loader.stream()
    .map(provider -> provider.type().getName())
    .forEach(System.out::println);
~~~

The snippet above inspects provider type names. Iterating the stream and calling **type()** does not require the application to invoke an implementation constructor or provider method to obtain a service instance.

### 3.1. Filtering Providers Before Instantiation

Suppose there are multiple implementations and you only want to use the provider with type **VietnameseGreetingService**:

~~~java
ServiceLoader.Provider<GreetingService> selectedProvider =
    loader.stream()
        .filter(provider ->
            provider.type().getSimpleName()
                .equals("VietnameseGreetingService"))
        .findFirst()
        .orElseThrow(() ->
            new IllegalStateException("No matching provider"));

GreetingService service = selectedProvider.get();
~~~

Processing flow:

1. ServiceLoader locates the provider handles.
2. **type()** supplies the type for the filter predicate to check.
3. **findFirst()** selects the matching handle.
4. **get()** only then requests an instance of the selected provider.

Providers eliminated by the filter predicate do not need to be instantiated just to inspect their types.

You can inspect all provider types before choosing:

~~~java
List<ServiceLoader.Provider<GreetingService>> providers =
    loader.stream().toList();

providers.forEach(provider ->
    System.out.println(provider.type().getName()));
~~~

**toList()** here collects the handles. It does not turn them into **GreetingService** instances. To obtain an instance, you must call **get()** on the corresponding handle.

## 4. Provider Discovery and Instantiation Timing

Finding a provider should be separated from instantiating the provider object.

| Operation | What Happens | Creates Service Instance? |
|---|---|---|
| **ServiceLoader.load(Service.class)** | Creates the loader and sets up the provider lookup context | No |
| **loader.stream()** | Creates a stream of provider handles | No |
| **stream.filter(...)** | Builds the stream filter stage | No; stream not traversed yet |
| Terminal operation such as **toList()**, **findFirst()** | Traverses required provider handles and discovers provider types | Does not call get() itself |
| **provider.type()** | Returns the provider type | No |
| **provider.get()** | Instantiates the provider or invokes the provider method | Yes |
| **iterator.hasNext()** | Checks for and may locate the next provider | Does not instantiate a new instance itself |
| **iterator.next()** | Returns the next provider instance | Yes if the instance is not yet cached |

### 4.1. Creating a ServiceLoader Does Not Instantiate Providers

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

System.out.println("loader ready");
~~~

Calling **load()** does not instantiate all implementations. Provider lookup and loading take place when the loader is traversed.

Therefore, if a provider has a constructor that logs or performs expensive work, merely creating the loader does not run those constructors.

### 4.2. Traversing the Provider Stream Does Not Call get()

~~~java
List<ServiceLoader.Provider<GreetingService>> handles =
    loader.stream().toList();
~~~

The terminal operation **toList()** forces the stream to traverse the required providers to build the list of handles. ServiceLoader may need to load or inspect provider types during this process, but creating handles does not mean creating service instances.

If a constructor or provider factory has side effects, they are not invoked simply because the application collected the handles.

### 4.3. get() Is Where an Instance Is Requested

~~~java
GreetingService service = handles.get(0).get();
~~~

This is when the application requests an instance. For a class provider, the public no-argument constructor is called. For a provider method, the **provider()** factory method is called to obtain the service object.

Do not assume all providers are pre-created when **load()** or **stream()** is called. Call **get()** at the exact point where the application actually needs the implementation.

## 5. Class Providers and Provider Methods

JPMS supports two common ways to declare providers.

### 5.1. Provider as a Service Implementation Class

~~~java
package com.example.provider;

import com.example.spi.GreetingService;

public final class EnglishGreetingService
        implements GreetingService {

    public EnglishGreetingService() {
        System.out.println("construct:English");
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Module descriptor:

~~~java
module com.example.provider {
    requires com.example.spi;

    provides com.example.spi.GreetingService
        with com.example.provider.EnglishGreetingService;
}
~~~

With a class provider, the provider class must meet ServiceLoader's requirements, including accessibility and a public no-argument constructor. When **Provider.get()** is called, ServiceLoader instantiates the implementation using that constructor.

### 5.2. Provider Method

A named module can also supply a factory class with a public static method named **provider()**. The method takes no parameters and returns a type that implements the service.

~~~java
package com.example.provider;

public final class VietnameseGreetingFactory {
    private VietnameseGreetingFactory() { }

    public static VietnameseGreetingService provider() {
        System.out.println("factory:Vietnamese");
        return new VietnameseGreetingService();
    }
}
~~~

Implementation:

~~~java
package com.example.provider;

import com.example.spi.GreetingService;

public final class VietnameseGreetingService
        implements GreetingService {

    VietnameseGreetingService() {
        System.out.println("construct:Vietnamese");
    }

    @Override
    public String greet(String name) {
        return "Xin chao, " + name + "!";
    }
}
~~~

Module descriptor:

~~~java
module com.example.provider {
    requires com.example.spi;

    provides com.example.spi.GreetingService
        with com.example.provider.VietnameseGreetingFactory;
}
~~~

In this case, the class listed after **with** is the factory class. When ServiceLoader calls **Provider.type()**, the returned type is the return type of the provider method—here, **VietnameseGreetingService**. When **Provider.get()** is called, ServiceLoader calls **VietnameseGreetingFactory.provider()** to obtain the service instance.

This approach is useful when a provider needs to create objects via a factory, needs configuration-based selection, or cannot use a public no-argument constructor on the implementation.

## 6. Complete Example: Filtering Providers and Instantiating at the Right Time

The example has three modules:

- **com.example.spi** defines **GreetingService**.
- **com.example.provider** supplies one class provider and one provider method.
- **com.example.app** traverses the Provider stream, inspects types, and retrieves an instance only for the selected provider.

Directory structure:

~~~text
src/
├── com.example.spi/
│   ├── module-info.java
│   └── com/example/spi/GreetingService.java
├── com.example.provider/
│   ├── module-info.java
│   └── com/example/provider/
│       ├── EnglishGreetingService.java
│       ├── VietnameseGreetingFactory.java
│       └── VietnameseGreetingService.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 6.1. SPI Module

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

### 6.2. Provider Module

File **src/com.example.provider/module-info.java**:

~~~java
module com.example.provider {
    requires com.example.spi;

    provides com.example.spi.GreetingService
        with com.example.provider.EnglishGreetingService,
             com.example.provider.VietnameseGreetingFactory;
}
~~~

File **src/com.example.provider/com/example/provider/EnglishGreetingService.java**:

~~~java
package com.example.provider;

import com.example.spi.GreetingService;

public final class EnglishGreetingService
        implements GreetingService {

    public EnglishGreetingService() {
        System.out.println("construct:English");
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

File **src/com.example.provider/com/example/provider/VietnameseGreetingService.java**:

~~~java
package com.example.provider;

import com.example.spi.GreetingService;

public final class VietnameseGreetingService
        implements GreetingService {

    VietnameseGreetingService() {
        System.out.println("construct:Vietnamese");
    }

    @Override
    public String greet(String name) {
        return "Xin chao, " + name + "!";
    }
}
~~~

File **src/com.example.provider/com/example/provider/VietnameseGreetingFactory.java**:

~~~java
package com.example.provider;

public final class VietnameseGreetingFactory {
    private VietnameseGreetingFactory() { }

    public static VietnameseGreetingService provider() {
        System.out.println("factory:Vietnamese");
        return new VietnameseGreetingService();
    }
}
~~~

### 6.3. Application Module

File **src/com.example.app/module-info.java**:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
~~~

The application requires only the SPI module. It does not need to declare a direct dependency on the provider module to reference implementations, because provider lookup happens through the service mechanism.

File **src/com.example.app/com/example/app/Main.java**:

~~~java
package com.example.app;

import java.util.List;
import java.util.ServiceLoader;
import com.example.spi.GreetingService;

public final class Main {
    public static void main(String[] args) {
        ServiceLoader<GreetingService> loader =
            ServiceLoader.load(GreetingService.class);

        System.out.println("loader-created");

        List<ServiceLoader.Provider<GreetingService>> providers =
            loader.stream().toList();

        System.out.println("provider-handles=" + providers.size());

        providers.stream()
            .map(provider -> provider.type().getName())
            .sorted()
            .forEach(type -> System.out.println("provider-type=" + type));

        System.out.println("before-get");

        GreetingService selected = providers.stream()
            .filter(provider -> provider.type().getSimpleName()
                .equals("VietnameseGreetingService"))
            .findFirst()
            .orElseThrow(() ->
                new IllegalStateException("No matching provider"))
            .get();

        System.out.println(selected.greet("JPMS"));
    }
}
~~~

### 6.4. Compiling and Running

Requires JDK 17 or later. Run from the directory containing **src**:

~~~bash
javac -d out --module-source-path src -m com.example.spi,com.example.provider,com.example.app
java --module-path out --add-modules com.example.provider -m com.example.app/com.example.app.Main
~~~

**--add-modules com.example.provider** brings the provider module into the runtime configuration while the application declares only **requires com.example.spi**.

Stdout output:

~~~text
loader-created
provider-handles=2
provider-type=com.example.provider.EnglishGreetingService
provider-type=com.example.provider.VietnameseGreetingService
before-get
factory:Vietnamese
construct:Vietnamese
Xin chao, JPMS!
~~~

Pay attention to the order:

- After **loader-created**, no constructor has run yet.
- After collecting both provider handles and printing their types, no constructor or factory has run yet.
- Only after **before-get** does the application call **get()** on the selected provider.
- The Vietnamese factory is invoked, and then the implementation is created and returns the greeting.

The English provider is not instantiated in this selection flow because the application only calls **get()** on the Vietnamese handle. The example illustrates how metadata can be used to choose an implementation before instantiating objects.

## 7. Comparing stream() with iterator()

ServiceLoader also implements **Iterable<S>**, so providers can be iterated directly using an iterator:

~~~java
ServiceLoader<GreetingService> loader =
    ServiceLoader.load(GreetingService.class);

Iterator<GreetingService> iterator = loader.iterator();

if (iterator.hasNext()) {
    GreetingService service = iterator.next();
    System.out.println(service.greet("JPMS"));
}
~~~

The two traversal styles serve different purposes:

- **iterator()** returns service instances. **hasNext()** checks for the next provider and may perform metadata discovery/loading; **next()** returns an instance and instantiates the provider when needed.
- **stream()** returns **Provider<S>**. The application can call **type()** to inspect an implementation first, and then call **get()** for the chosen provider.

An iterator may return instances already cached by ServiceLoader before discovering and instantiating subsequent providers. Therefore, when verifying instantiation timing, distinguish between previously created instances and newly discovered providers.

Use **iterator()** when the application wants to obtain service instances one by one. Use **stream()** when you need to filter, sort, or inspect provider types before instantiation.

## 8. Usages That Cause Premature Instantiation

### 8.1. Calling get() Before Filtering

The following approach can instantiate more providers than necessary:

~~~java
GreetingService selected = loader.stream()
    .map(ServiceLoader.Provider::get)
    .filter(service ->
        service.getClass().getSimpleName()
            .equals("VietnameseGreetingService"))
    .findFirst()
    .orElseThrow();
~~~

**map(Provider::get)** calls **get()** before the **filter** predicate checks the service instance. Consequently, every provider traversed by the stream before a match is found may be instantiated.

The right approach when filtering by type is to filter on the Provider handle first:

~~~java
GreetingService selected = loader.stream()
    .filter(provider ->
        provider.type().getSimpleName()
            .equals("VietnameseGreetingService"))
    .findFirst()
    .orElseThrow()
    .get();
~~~

### 8.2. Iterating ServiceLoader Directly When Only Metadata Is Needed

~~~java
for (GreetingService service : loader) {
    System.out.println(service.getClass().getName());
}
~~~

The loop above retrieves service instances. It is appropriate when the application genuinely needs to use each service, but not when you only want to inspect provider types or filter implementations before creating objects.

When only metadata is needed, use **loader.stream()** and **Provider.type()**.

### 8.3. Assuming stream() Always Has Zero Cost

A stream does not create service instances merely because the application obtains provider handles, but provider discovery still has a cost. ServiceLoader may need to read configuration, locate providers in a module layer or class loader, and load provider types to supply a **Class** for **type()**.

Thus, a stream defers service instance creation, which does not mean all discovery work is free or deferred until **get()**.

### 8.4. Not Handling Errors During Provider Discovery

ServiceLoader typically surfaces errors during traversal rather than immediately at the **load()** call. Situations such as missing providers, invalid configuration, incompatible types, or failing constructors/provider methods can lead to **ServiceConfigurationError** when providers are located or instantiated.

Place error handling where the stream is actually traversed or **get()** is called. If provider lookup is part of application startup, log the service type, provider type, and cause for clear diagnostics.

## 9. Practical Application Notes

- **Filter by stable metadata:** if selection must be based on capabilities, version, or implementation kind, define explicit metadata/annotations rather than depending on provider ordering.
- **Do not rely on discovery order:** when multiple providers coexist, sort or apply an explicit selection policy if order affects results.
- **Select ModuleLayer when needed:** if providers reside in a custom module layer, use the **ServiceLoader.load(layer, service)** overload to search providers in the specified layer.
- **Watch out for iterator caching:** the iterator may return instances previously created by ServiceLoader. **reload()** clears the loader cache so subsequent traversals reload providers.
- **Do not share ServiceLoader arbitrarily across threads:** ServiceLoader instances are not designed for safe concurrent use from multiple threads. Manage lifecycle and synchronization appropriately.
- **Manage lifecycle separately:** ServiceLoader locates and creates providers; it does not define rules for closing a service's resources. If implementations hold files, sockets, threads, or connections, the application needs an explicit lifecycle contract, such as an interface extending **AutoCloseable**.

## 10. Checklist for Provider Selection and Instantiation

- The service type is defined by the interface or abstraction needed by the application.
- The consuming module declares **uses** for the service type.
- The provider module declares **provides ... with ...** and valid providers.
- Use **ServiceLoader.load()** to create the loader.
- Use **stream()** when you need to inspect or filter providers before obtaining an instance.
- Use **Provider.type()** to inspect the provider type.
- Call **Provider.get()** only after choosing a provider.
- Use **iterator()** when obtaining service instances directly; remember that **next()** may instantiate providers.
- Do not call **map(Provider::get)** before filtering if you want to avoid instantiating rejected providers.
- Handle discovery and instantiation errors where the stream is traversed or **get()** is called.
- Manage service lifecycle and thread safety according to application requirements.

**Usage principle:** **ServiceLoader.stream()** lets the application decide which provider should be instantiated. **Provider.type()** is used to inspect the type; **Provider.get()** is the operation that obtains the instance. By filtering first and calling **get()** afterward, an application avoids instantiating unselected implementations and keeps object creation timing under control.