# DynamicLinkerFactory and Linker Configuration in Dynalink

**DynamicLinkerFactory** belongs to the **jdk.dynalink** module, introduced into the JDK in Java 9. The factory creates a **DynamicLinker**, the component that orchestrates linking dynamic call sites to linkers (`GuardingDynamicLinker`) capable of handling each object type or language.

The factory allows configuring linker priority order, auto-discovering linkers via `ServiceLoader`, setting fallback linkers, selecting a class loader, and adjusting how call sites are relinked. It is infrastructure for language runtimes, expression engines, or systems using `invokedynamic`; it is not a general-purpose reflection API to replace ordinary Java calls.

## 1. What Problem Does Dynalink Solve?

A dynamic language may allow the same expression to access properties or invoke methods on many different object types. The actual type is only known when the program runs.

For example, an expression accessing the `name` property may receive a `Person` object, another JavaBean object, or an object belonging to the language's own data model. The runtime must determine how to perform the operation for each receiver type.

Dynalink provides an orchestration layer for that:

1. The runtime describes the operation using a `CallSiteDescriptor`.
2. `DynamicLinker` receives the call site and coordinates finding a suitable linker.
3. Each `GuardingDynamicLinker` gets a chance to provide a `GuardedInvocation`.
4. `GuardedInvocation` contains the `MethodHandle` that performs the operation and can include a guard to verify the receiver is still valid.
5. The call site stores the linked invocation; when the guard no longer holds, the call site asks the linker to relink.

This mechanism allows a single call site to be reused across multiple receivers while also being able to switch targets when the actual object type changes.

## 2. Main Components

| Component | Role |
|---|---|
| `DynamicLinkerFactory` | Accepts configuration and creates a `DynamicLinker` |
| `DynamicLinker` | Orchestrates linking a `RelinkableCallSite` to a `MethodHandle` |
| `GuardingDynamicLinker` | Attempts to handle a `LinkRequest` and returns a `GuardedInvocation` if applicable |
| `GuardedInvocation` | Wraps an execution `MethodHandle` with an optional guard, `SwitchPoint`, or invalidation condition |
| `LinkerServices` | Supports type conversions, delegating to subsequent linkers, and filtering internal objects |
| `CallSiteDescriptor` | Describes the `Lookup`, `Operation`, and `MethodType` of a call site |
| `RelinkableCallSite` | A call site that can be relinked by `DynamicLinker` |
| `SimpleRelinkableCallSite` | A call site with a monomorphic inline cache |
| `ChainedCallSite` | A call site with a polymorphic inline cache, retaining a chain of still-valid invocations |
| `BeansLinker` | Built-in linker for handling ordinary Java objects following the JavaBeans model |

A `GuardingDynamicLinker` typically does not handle every object type itself. If it does not support a request, it returns `null` so that `DynamicLinker` continues consulting the next linker.

## 3. Creating DynamicLinkerFactory and DynamicLinker

Basic usage:

~~~java
DynamicLinkerFactory factory = new DynamicLinkerFactory();
DynamicLinker dynamicLinker = factory.createLinker();
~~~

A new factory is created with the default configuration. You can call `setXxx()` methods to adjust the configuration before calling `createLinker()`.

`createLinker()` creates a `DynamicLinker` from the current configuration. It can be called multiple times to create multiple `DynamicLinker` instances; each invocation re-runs linker auto-discovery.

The factory is not thread-safe. Finish configuring it before sharing results or calling `createLinker()` from multiple threads. Avoid modifying the configuration concurrently with linker creation.

## 4. Linker Priority Order

A typical `DynamicLinker` coordinates three groups of linkers in order:

1. **Prioritized linkers:** linkers explicitly registered by the runtime using `setPrioritizedLinker()` or `setPrioritizedLinkers()`. They are consulted first.
2. **Automatically discovered linkers:** linkers found via `ServiceLoader` using `GuardingDynamicLinkerExporter`.
3. **Fallback linkers:** linkers registered using `setFallbackLinkers()`. They are consulted last.

The factory skips an auto-discovered linker if that linker's class is already explicitly registered in the prioritized or fallback group. Thus, a runtime can replace an auto-discovered implementation with an instance it manages itself.

You can set a single prioritized linker:

~~~java
factory.setPrioritizedLinker(languageLinker);
~~~

Or register multiple linkers:

~~~java
factory.setPrioritizedLinkers(
        firstLanguageLinker,
        secondLanguageLinker
);
~~~

The order in the list is the order used when trying prioritized linkers. Linkers should return `null` quickly when they do not recognize the operation or receiver they support.

## 5. Configuring Fallback and BeansLinker

**BeansLinker** is the built-in linker for handling ordinary Java objects. It supports operations in the property, method, and element namespaces based on Dynalink's rules.

You can explicitly specify `BeansLinker` as the fallback:

~~~java
factory.setFallbackLinkers(new BeansLinker());
~~~

Meaning of each configuration case:

| Fallback configuration | Behavior |
|---|---|
| `setFallbackLinkers()` not called | The factory creates a `BeansLinker` as the default fallback |
| Passing `null` | Uses the default `BeansLinker` fallback |
| Passing one or more linkers | Uses the provided linkers in order |
| Passing an empty list or empty array | Registers no fallback linkers |

When a runtime has its own linker for the language's object model, it typically puts that linker in the prioritized group and keeps `BeansLinker` at the end to handle Java objects when needed.

Avoid accidentally passing an empty list if you still need to access properties or methods of ordinary JavaBeans.

## 6. Auto-Discovering Linkers with ServiceLoader

Dynalink supports loading linkers provided by other runtimes through **GuardingDynamicLinkerExporter** and the **ServiceLoader** mechanism.

You can select the class loader used to find providers:

~~~java
factory.setClassLoader(
        Thread.currentThread().getContextClassLoader());
~~~

Rules:

- If `setClassLoader()` is not called, the factory uses the thread context class loader of the thread calling `createLinker()`.
- If a specific class loader is passed, `ServiceLoader` uses that class loader to locate exporters.
- If `setClassLoader(null)` is called, the factory uses `ServiceLoader.loadInstalled()` to find providers installed for the runtime environment.

An exporter provides a list of `GuardingDynamicLinker` instances. These linkers are added to the auto-discovered group, after the prioritized group and before the fallback group.

After `createLinker()`, you can inspect provider loading errors:

~~~java
List<ServiceConfigurationError> errors =
        factory.getAutoLoadingErrors();
~~~

Auto-discovery errors are not thrown directly from `createLinker()`. The factory attempts to continue by skipping faulty providers and storing `ServiceConfigurationError` instances for the application to inspect.

If the application packages its runtime with `jlink`, ensure that the required modules and providers are included in the runtime image.

## 7. Important Configuration Options

| Method | Meaning | When to use |
|---|---|---|
| `setClassLoader()` | Selects the class loader for `ServiceLoader` | When the runtime has multiple class loaders or needs to control plugin discovery |
| `setPrioritizedLinker(s)` | Sets linkers consulted first | When you have a custom object model or language |
| `setFallbackLinkers()` | Sets linkers consulted last | When you want to change or restrict the default fallback |
| `setSyncOnRelink(boolean)` | Calls `MutableCallSite.syncAll()` after relinking | Recommended when the runtime runs dynamically linked code across multiple threads |
| `setUnstableRelinkThreshold(int)` | Number of relinks before a call site is marked unstable | When tuning how linkers handle call sites whose receiver changes frequently |
| `setPrelinkTransformer()` | Adjusts the final `GuardedInvocation` before installing it into the call site | When advanced customization of conversion or deoptimization is needed |
| `setAutoConversionStrategy()` | Customizes conversion after custom language conversions | When the language has conversion rules different from Java method invocation conversions |
| `setInternalObjectsFilter()` | Filters `MethodHandle` so internal objects do not escape the runtime | When the runtime manages internal objects that must be protected |

### Synchronizing on Relink

~~~java
factory.setSyncOnRelink(true);
~~~

The default value is `false`. When enabled, `DynamicLinker` calls `MutableCallSite.syncAll()` after a call site is relinked. The API documentation recommends considering enabling this option if the runtime supports multi-threaded execution of dynamically linked code.

### Unstable Call Site Threshold

~~~java
factory.setUnstableRelinkThreshold(8);
~~~

The default is 8. The value must be non-negative; a value of 0 means a call site is never marked unstable. After exceeding the threshold, `LinkRequest.isCallSiteUnstable()` can inform linkers that the call site is changing targets frequently.

A linker can use this information to choose a linking strategy better suited for call sites with many receiver types.

### Advanced Hooks

`setPrelinkTransformer()` allows transforming a `GuardedInvocation` after a component linker creates it and before `DynamicLinker` attaches the invocation to the call site. When unconfigured, the factory uses a default transformer to adapt the invocation to the call site's `MethodType` via `LinkerServices`.

`setAutoConversionStrategy()` allows the runtime to change how method invocation conversions are applied after the language's custom conversions have been applied.

`setInternalObjectsFilter()` allows filtering a `MethodHandle` so internal runtime objects are not returned beyond allowed boundaries. These are specialized extension points; ordinary applications usually do not need to configure these hooks.

## 8. CallSiteDescriptor, Operation, and MethodType

`CallSiteDescriptor` contains three core pieces of information:

- The `MethodHandles.Lookup` of where the call site was created.
- The `Operation` describing the dynamic operation.
- The `MethodType` describing the call site's parameter types and return type.

Example of a call site reading the `name` property from a receiver:

~~~java
Operation getName = new NamedOperation(
        new NamespaceOperation(
                StandardOperation.GET,
                StandardNamespace.PROPERTY),
        "name");

CallSiteDescriptor descriptor = new CallSiteDescriptor(
        MethodHandles.lookup(),
        getName,
        MethodType.methodType(Object.class, Object.class));
~~~

`GET` and `SET` must be used inside a `NamespaceOperation`. `NamedOperation` attaches the property name to the operation; because the name is embedded in the descriptor, it is no longer a separate parameter in the `MethodType`.

For the example above, the call site has the equivalent type:

~~~text
(Object)Object
~~~

This means the call site accepts a receiver of type `Object` and returns `Object`. When accessing a method, element, or another namespace, use the corresponding `StandardOperation` and `StandardNamespace` according to the Dynalink contract.

## 9. Linking a Call Site and the Relink Mechanism

After creating a descriptor, create a `RelinkableCallSite` and pass it to `DynamicLinker`:

~~~java
SimpleRelinkableCallSite callSite =
        new SimpleRelinkableCallSite(descriptor);

dynamicLinker.link(callSite);

MethodHandle invoker = callSite.dynamicInvoker();
~~~

`dynamicLinker.link()` initializes the call site with a relink-and-invoke handle. Concrete linking can be deferred until the first invocation, when the actual receiver is present. This lets the linker choose an implementation based on the actual types and values of the arguments.

Once an invocation is installed:

1. The call site invokes the linked `MethodHandle`.
2. The guard checks whether the receiver is still compatible.
3. If the guard is valid, the invocation continues to be used.
4. If the guard fails or a `SwitchPoint` is invalidated, the call site asks `DynamicLinker` to relink.

**SimpleRelinkableCallSite** uses a monomorphic inline cache: it retains one `GuardedInvocation` at a time. When the receiver changes type, it can discard the old invocation and relink.

**ChainedCallSite** uses a polymorphic inline cache: it can retain a chain of still-valid invocations for multiple receiver types. The choice depends on the number of receiver types and the call site's behavior at runtime.

## 10. Complete Example: Prioritized Linker and BeansLinker Fallback

The program below creates a prioritized linker for the `Greeting` type. This linker handles the `name` property and prepends the prefix `priority:`. For the ordinary `Person` type, the custom linker returns `null` so the `BeansLinker` fallback handles the JavaBean property `getName()`.

Save the program as **DynamicLinkerFactoryDemo.java**.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

import jdk.dynalink.CallSiteDescriptor;
import jdk.dynalink.DynamicLinker;
import jdk.dynalink.DynamicLinkerFactory;
import jdk.dynalink.NamedOperation;
import jdk.dynalink.NamespaceOperation;
import jdk.dynalink.Operation;
import jdk.dynalink.StandardNamespace;
import jdk.dynalink.StandardOperation;
import jdk.dynalink.beans.BeansLinker;
import jdk.dynalink.linker.GuardedInvocation;
import jdk.dynalink.linker.GuardingDynamicLinker;
import jdk.dynalink.linker.LinkRequest;
import jdk.dynalink.linker.LinkerServices;
import jdk.dynalink.support.SimpleRelinkableCallSite;

public class DynamicLinkerFactoryDemo {
    public static final class Greeting {
        private final String name;

        public Greeting(String name) {
            this.name = name;
        }

        public String getName() {
            return name;
        }
    }

    public static final class Person {
        private final String name;

        public Person(String name) {
            this.name = name;
        }

        public String getName() {
            return name;
        }
    }

    private static final MethodHandle GREETING_NAME;
    private static final MethodHandle IS_GREETING;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            GREETING_NAME = lookup.findStatic(
                    DynamicLinkerFactoryDemo.class,
                    "greetingName",
                    MethodType.methodType(Object.class, Object.class));
            IS_GREETING = lookup.findStatic(
                    DynamicLinkerFactoryDemo.class,
                    "isGreeting",
                    MethodType.methodType(boolean.class, Object.class));
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    private static Object greetingName(Object receiver) {
        return "priority:" + ((Greeting) receiver).getName();
    }

    private static boolean isGreeting(Object receiver) {
        return receiver instanceof Greeting;
    }

    private static final class GreetingLinker
            implements GuardingDynamicLinker {
        @Override
        public GuardedInvocation getGuardedInvocation(
                LinkRequest request, LinkerServices services) {
            Operation operation =
                    request.getCallSiteDescriptor().getOperation();

            if (!"name".equals(NamedOperation.getName(operation))) {
                return null;
            }

            Operation baseOperation =
                    NamedOperation.getBaseOperation(operation);
            if (!(baseOperation instanceof NamespaceOperation)) {
                return null;
            }

            NamespaceOperation namespaceOperation =
                    (NamespaceOperation) baseOperation;
            if (!StandardOperation.GET.equals(
                    namespaceOperation.getBaseOperation())
                    || !namespaceOperation.contains(StandardNamespace.PROPERTY)) {
                return null;
            }

            if (!(request.getReceiver() instanceof Greeting)) {
                return null;
            }

            return new GuardedInvocation(GREETING_NAME, IS_GREETING);
        }
    }

    public static void main(String[] args) throws Throwable {
        DynamicLinkerFactory factory = new DynamicLinkerFactory();
        factory.setPrioritizedLinker(new GreetingLinker());
        factory.setFallbackLinkers(new BeansLinker());
        factory.setSyncOnRelink(true);

        DynamicLinker linker = factory.createLinker();

        Operation getName = new NamedOperation(
                new NamespaceOperation(
                        StandardOperation.GET,
                        StandardNamespace.PROPERTY),
                "name");

        CallSiteDescriptor descriptor = new CallSiteDescriptor(
                MethodHandles.lookup(),
                getName,
                MethodType.methodType(Object.class, Object.class));

        SimpleRelinkableCallSite callSite =
                linker.link(new SimpleRelinkableCallSite(descriptor));
        MethodHandle invoker = callSite.dynamicInvoker();

        Object custom = invoker.invokeExact((Object) new Greeting("Ada"));
        Object bean = invoker.invokeExact((Object) new Person("Lin"));

        System.out.println("prioritized linker result: " + custom);
        System.out.println("BeansLinker fallback result: " + bean);
        System.out.println("call site type: " + callSite.type());
        System.out.println("auto-loading errors: " +
                factory.getAutoLoadingErrors().size());
    }
}
~~~

Compile and run on JDK 9 or later:

~~~bash
javac --release 9 --add-modules jdk.dynalink DynamicLinkerFactoryDemo.java
java --add-modules jdk.dynalink DynamicLinkerFactoryDemo
~~~

Stdout result:

~~~text
prioritized linker result: priority:Ada
BeansLinker fallback result: Lin
call site type: (Object)Object
auto-loading errors: 0
~~~

Explanation:

- `GreetingLinker` is registered via `setPrioritizedLinker()`, so it is consulted first.
- `GreetingLinker` only accepts the `GET PROPERTY name` operation and receivers of type `Greeting`.
- `GuardedInvocation` contains the execution `MethodHandle` `greetingName()` and guard `isGreeting()`.
- For `Person`, the custom linker returns `null`; `BeansLinker` handles the JavaBean property `name` through `getName()`.
- The call site has type `Object → Object` and is relinked when the receiver switches from `Greeting` to `Person`.
- `getAutoLoadingErrors()` indicates whether any errors occurred during the most recent linker auto-discovery.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Consequence | How to fix |
|---|---|---|
| Putting a general-purpose linker in the prioritized group | It may intercept requests before specialized linkers | Put specialized linkers first and general-purpose linkers in fallback |
| Forgetting `BeansLinker` after replacing fallbacks | JavaBean properties/methods may no longer be handled | Register `BeansLinker` if the runtime still needs to interact with Java objects |
| Returning a `GuardedInvocation` without an appropriate guard | The invocation may be used with an incompatible receiver | Create a guard that verifies the proper receiver and linkage condition |
| Throwing an exception when a linker does not support an operation | Prevents subsequent linkers from being tried | Return `null` when the request cannot be handled |
| Using `GET` or `SET` without a `NamespaceOperation` | The operation does not follow Dynalink's standard structure | Combine `GET`/`SET` with the appropriate `PROPERTY`, `METHOD`, or `ELEMENT` namespace |
| Setting a `MethodType` that mismatches the invocation | Errors when converting or invoking the `MethodHandle` | Match the descriptor with the handle type and use `LinkerServices` when conversion is needed |
| Not checking `ServiceLoader` errors | A faulty linker provider may be skipped silently without the application knowing | Inspect `getAutoLoadingErrors()` after `createLinker()` |
| Modifying the factory concurrently from multiple threads | Configuration and linker creation may race | Finish configuring the factory before calling `createLinker()` |
| Using `SimpleRelinkableCallSite` for multiple receiver types without understanding caching | The call site may relink frequently when receiver types change | Consider `ChainedCallSite` for a polymorphic inline cache |

## 12. Key Takeaways

- `DynamicLinkerFactory` belongs to the `jdk.dynalink` module and has been available since Java 9.
- The factory creates a `DynamicLinker` from explicitly configured, auto-discovered, and fallback linkers.
- The default order is prioritized, auto-discovered, then fallback.
- `BeansLinker` is the default fallback if no other fallback is configured or if `null` is passed.
- `ServiceLoader` locates `GuardingDynamicLinkerExporter` providers using the configured class loader.
- `setSyncOnRelink(true)` is useful when a runtime executes dynamically linked code across multiple threads.
- `setUnstableRelinkThreshold()` adjusts the number of relinks before a call site is considered unstable.
- `CallSiteDescriptor` combines `Lookup`, `Operation`, and `MethodType`; `GET`/`SET` must be paired with `NamespaceOperation`.
- `DynamicLinker` links a `RelinkableCallSite` to a `GuardedInvocation` and relinks when the guard is no longer valid.
- Use prioritized linkers for the runtime's object model; keep fallbacks to handle general data types.
- The factory is not thread-safe; finish configuration before creating a `DynamicLinker`.
- This is a current JDK API; there is no need to rely on internal packages or legacy external Dynalink libraries for this example.

## References

- [DynamicLinkerFactory — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/jdk/dynalink/DynamicLinkerFactory.html)
- [DynamicLinkerFactory — Current Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.dynalink/jdk/dynalink/DynamicLinkerFactory.html)
- [Dynalink package — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/jdk/dynalink/package-summary.html)
- [StandardOperation — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/jdk/dynalink/StandardOperation.html)
- [SimpleRelinkableCallSite — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/jdk/dynalink/support/SimpleRelinkableCallSite.html)
