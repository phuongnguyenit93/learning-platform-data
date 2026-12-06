# Class Loader Scope and Visibility of Supporting Classes

## 1. Why must a Java agent understand class loaders?

A Java agent can transform a class's bytecode when the JVM defines the class. The transformed bytecode may invoke additional methods or reference a supporting class provided by the agent. In that situation, an important question is: **which class loader will locate and define that supporting class?**

The fact that the agent itself can load a class does not mean every class in the application can also see that class. Each class loader has its own search scope and namespace. If the target class cannot see the helper class referenced by the new bytecode, the application may encounter `NoClassDefFoundError`, `ClassNotFoundException`, or other linkage errors.

This lesson belongs to the **Java agent** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on class loader delegation, class identity, helper class visibility, the context class loader, and module boundaries on modern JDKs. This is knowledge still needed when writing agents, plugins, frameworks, and container applications. Java syntax examples maintain Java 5 compatibility; APIs added after Java 5 are explicitly marked with their version milestones.

## 2. How does a class loader define a class?

A class loader is responsible for finding bytecode and requesting the JVM to define the class. Each runtime class is identified not only by its binary name but also by its **defining class loader**.

It can be visualized as:

```mermaid
flowchart TD
    A["JVM"] --> B["Bootstrap loader"]
    A --> C["Platform loader (JDK 9+)"]
    A --> D["Application/System loader"]
    D --> E["Loader của plugin A"]
    D --> F["Loader của plugin B"]
    E --> G["Class của plugin A"]
    F --> H["Class của plugin B"]
```

The diagram illustrates common roles on modern JDKs. Custom class loaders can create additional branches and apply their own search rules.

### 2.1. Three common loader roles on modern JDKs

- **Bootstrap loader:** loads the core platform classes of the JVM. When calling `Class.getClassLoader()` on a class defined by the bootstrap loader, the result is usually `null`.
- **Platform class loader:** since Java 9, loads platform classes belonging to platform modules.
- **Application/System class loader:** typically loads application classes from the class path or module path according to runtime configuration.

The `ClassLoader.getPlatformClassLoader()` API was also added in Java 9. On Java 5, this platform loader API does not exist; Java 5-compatible code should only rely on class loader APIs that already existed at that baseline.

Since Java 9, you should not rely on the legacy Extension ClassLoader model. The extension mechanism was removed along with the extension directory mechanism. When a platform class loader is needed on newer JDKs, use the platform class loader API or appropriate module APIs.

### 2.2. Custom class loaders

An application can create its own class loader to load plugins, script engines, frameworks, or independently deployed modules.

A custom class loader usually extends `ClassLoader` or `URLClassLoader`. It may use parent delegation, child-first, or a selective policy by package.

Example of creating a loader from a JAR directory:

```java
URL[] urls = new URL[] {
        new File("/opt/plugins/reporting.jar").toURI().toURL()
};

URLClassLoader pluginLoader = new URLClassLoader(
        urls,
        ClassLoader.getSystemClassLoader()
);
```

`URLClassLoader` remains a standard API that can be used for plugin isolation. When managing plugins, there must be a procedure to close the loader, stop threads, and clear references so that classes can be unloaded. The `URLClassLoader.close()` method has existed since Java 7; Java 5-compatible code needs to manage resources according to the capabilities of the older runtime.

## 3. Parent delegation and class search order

By default, `ClassLoader.loadClass(String)` usually applies parent delegation:

1. Check whether the class has already been loaded by this loader.
2. If not, ask the parent loader.
3. If the parent does not find it, the current loader tries `findClass`.
4. If bytecode is found, the loader defines the class using `defineClass`.

This rule helps platform classes be shared consistently and restricts applications from redefining core classes on their own.

### 3.1. Parent-first

With parent-first, the loader prioritizes searching for the class in the parent. This is the default behavior of `ClassLoader` and is generally suitable for typical applications.

Advantages:

- Shared libraries can be shared.
- Platform classes are not easily shadowed by copies inside a plugin.
- Reduces the risk of the same API being defined multiple times across different loaders.

### 3.2. Child-first

Some plugin containers use child-first for certain packages to isolate library versions. The loader searches within its own scope first, and only then asks the parent.

Child-first can be useful when a plugin needs its own dependency version, but shared packages must be controlled. If the communication API between the host and the plugin is loaded separately in two loaders, objects passed across the boundary may not be type-compatible.

You should not implement child-first for all packages without rules protecting core classes, shared APIs, and platform packages.

### 3.3. Do not assume every loader is parent-first

Frameworks may change delegation by package or by resource type. When debugging, check the actual class loader via `Class.getClassLoader()` and container documentation. Do not just look at the class path and conclude which class will be loaded.

## 4. Class identity: the same name does not guarantee the same type

Two classes with the same binary name but defined by two different class loaders are two different runtime classes.

Conceptual example:

```text
com.example.api.Message + PluginLoaderA
com.example.api.Message + PluginLoaderB
=> hai kiểu runtime khác nhau
```

This affects:

- Type casting and `instanceof` checks.
- Comparing `Class` objects.
- Passing objects between host and plugin.
- Serialization/deserialization.
- Package-private access permissions.
- Method signature checks and linkage.

### 4.1. Why does ClassCastException occur even when the class name is the same?

If the host creates an object using loader A's version of `Message` and the plugin tries to cast it to loader B's version of `Message`, the JVM can throw `ClassCastException`. The two classes have the same name but do not share the same identity.

When designing a plugin API, place shared interfaces and DTOs in a parent loader visible to both the host and the plugin. Keep only plugin-specific implementations inside child loaders.

### 4.2. Runtime package is tied to the defining loader

Two classes with the same package name but defined by different loaders do not automatically belong to the same runtime package. Therefore, package-private access is not granted merely because two classes share the same package string.

This is why you should not split package-private internal classes across multiple plugin loaders and expect them to access one another.

## 5. When can a target class see a helper class?

Suppose an agent transforms `com.example.OrderService` and inserts the call:

```java
AgentBridge.record("order-created");
```

When the JVM links the transformed class, the loader that defines `OrderService` must be able to find `AgentBridge` according to its delegation rules.

If `AgentBridge` is only visible to the agent loader, the target class may not be able to resolve that name. The fact that the agent can call `AgentBridge` in the agent's own code does not prove that `OrderService`'s loader can also access it.

### 5.1. Rules for designing helpers

A helper called by application bytecode should:

- Have appropriate visibility, usually public.
- Be loaded by a loader visible to the target class.
- Only depend on classes with corresponding visibility.
- Have a small and stable API.
- Avoid reverse references to implementations that exist only in the agent loader.
- Not reside in reserved JDK packages such as `java.*`.

If the helper uses a dependent library, those dependencies must also be visible from the target class's loader. Adding only a helper JAR while forgetting a dependency can shift the error from the helper class to another dependency.

### 5.2. Avoid referencing a helper if not needed

If you only need to measure time, increment a counter, or record a simple event, consider inserting bytecode logic directly or using a minimal bridge API.

Do not put an entire large agent library into the bootstrap loader just so a business class can call a single method. The wider the scope, the higher the risk of namespace collisions and JVM-wide impact.

## 6. Bootstrap class loader and shared helpers

Classes defined by the bootstrap loader cannot see classes that exist only in the application class path. If a transformer affects platform classes or a very early class loader, a helper located in the application loader is usually insufficient.

Since Java 6, `Instrumentation` added `appendToBootstrapClassLoaderSearch(JarFile)` to add a helper JAR to the bootstrap loader's search path.

Java 6+ API example:

```java
JarFile helperJar = new JarFile(
        "/opt/agent/agent-bootstrap-bridge.jar"
);

instrumentation.appendToBootstrapClassLoaderSearch(helperJar);
```

This JAR should only contain small bridge classes with minimal dependencies and be designed so the bootstrap loader can load them. Do not place application classes or large libraries onto the bootstrap search path.

### 6.1. Why must a bootstrap helper be minimal?

The bootstrap loader cannot automatically see dependencies located only in the application class path. If a bridge class references a library that exists only in the application loader, linking the bridge may fail.

Bridge design should prioritize:

- Primitive types and platform types.
- A few small, stable interfaces.
- No dependencies on frameworks, logging implementations, or dependency containers.
- Avoiding holding onto application objects or class loaders long-term.
- Having its own namespace, without using `java.*` packages.

### 6.2. Risks when adding helpers to bootstrap

Classes defined by the bootstrap loader have JVM-wide scope. If two agents both place classes with the same name onto the bootstrap search path, class identity conflicts or search order issues can cause unpredictable behavior.

Only use this approach when it is truly necessary for target classes defined by the bootstrap loader to call the helper. Use a unique package name for the bridge and verify compatibility between agents.

## 7. System class loader search path

Since Java 6, `Instrumentation` has `appendToSystemClassLoaderSearch(JarFile)` to add a JAR to the system class loader's search path.

Example:

```java
JarFile helperJar = new JarFile(
        "/opt/agent/agent-system-bridge.jar"
);

instrumentation.appendToSystemClassLoaderSearch(helperJar);
```

This approach is suitable when the target class is loaded by the system/application loader or a child loader that delegates to the system loader.

It does not guarantee that every custom loader will see the helper. A child-first plugin loader may look up a class of the same name itself first or may not ask the system loader in the expected manner.

### 7.1. Comparing bootstrap and system search

| Criterion | Bootstrap search | System search |
| --- | --- | --- |
| API | `appendToBootstrapClassLoaderSearch` | `appendToSystemClassLoaderSearch` |
| Version milestone | Java 6 | Java 6 |
| Scope | Bootstrap loader | System/application loader |
| Impact reach | Broad, can affect all loaders via delegation | Narrower, depends on delegation |
| Risks | JVM-wide namespace and limited dependencies | Custom loaders may not see it |
| When to use | Platform classes need to call a bridge | Application classes use a shared bridge |

Do not use these two APIs to modify a class that has already been defined. They add a JAR to the search path for subsequent class lookups; they do not change the defining loader of existing classes.

## 8. Which class loader does a transformer receive?

The `ClassFileTransformer.transform` method receives the `loader` parameter. This is the loader currently defining the class being processed.

- If `loader` is non-null, the class is being defined by that loader.
- If `loader` is null, the class is being defined by the bootstrap loader.
- `className` uses the internal name with slashes.
- `classBeingRedefined` is non-null when processing an already-loaded class during a redefine/retransform operation; on initial load, the value is usually null.

Example of filtering a target class and recording the loader:

```java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {

    if ("com/example/OrderService".equals(className)) {
        System.out.println(
                "loader=" + loader
                + ", redefining=" + (classBeingRedefined != null)
        );
    }

    return null;
}
```

Do not hold references to every loader in a global collection for debugging. A strong reference from the agent can prevent old loaders from being reclaimed after a redeploy.

### 8.1. Avoid reloading the class currently being transformed

Inside the transform callback, do not call `Class.forName(className)` to obtain the class currently being defined. The class is not completely defined yet; requesting to load it again can cause recursion, deadlock, or linkage errors.

Use the `className`, `loader`, and input bytecode parameters to make decisions. If helper visibility needs to be checked, do so during agent initialization or inspect the loader in a way that does not trigger loading of the very class being transformed.

## 9. Checking class visibility via API

`Class.forName(String, boolean, ClassLoader)` lets you specify the loader and choose whether to initialize the class or not.

Example of checking whether a helper class can be seen by the target loader:

```java
public static boolean canLoad(
        String className,
        ClassLoader targetLoader) {

    try {
        Class.forName(className, false, targetLoader);
        return true;
    } catch (ClassNotFoundException e) {
        return false;
    } catch (LinkageError e) {
        return false;
    }
}
```

The false argument requests not to initialize the class. However, looking up the class can still trigger class loading and dependency linking. Only run this check during a safe phase; do not call it arbitrarily inside the transform callback.

When `targetLoader` is null, the call uses the bootstrap loader. Therefore, a helper that exists only in the application loader will not be found this way.

### 9.1. Distinguishing load, link, and initialize

The phases are commonly described as:

1. **Loading:** finding bytecode and creating the Class representation.
2. **Linking:** verifying, preparing, and resolving references as required by the JVM.
3. **Initialization:** running static initializers and assigning static initial values according to Java rules.

`Class.forName(name, false, loader)` avoids requiring immediate initialization at the call site, whereas `Class.forName(name)` has class-initialization semantics. Avoid arbitrarily initializing classes inside an agent because static initializers can run application code or produce side effects.

### 9.2. Class.forName and the context loader are different

`Class.forName(name, false, loader)` uses the directly passed loader. It does not automatically use the thread context class loader.

`Thread.currentThread().getContextClassLoader()` is a separate mechanism, commonly used by libraries to locate providers, plugins, or resources based on the thread's context.

Do not conflate these two concepts when investigating visibility errors.

## 10. Thread context class loader

The thread context class loader (TCCL) allows library code to find classes or resources according to the context of the thread calling it. It is commonly used in SPIs, plugin discovery, and frameworks.

Reading the TCCL:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

`ServiceLoader` was added in Java 6; the `ServiceLoader.load(Class)` overload uses the context class loader per the API contract. TCCL is useful when a library resides in a parent loader but needs to find implementations in an application or plugin loader.

### 10.1. Setting and restoring the TCCL

If you need to temporarily set the context loader, always restore the previous value in a finally block:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);

    // Gọi thư viện cần tìm provider trong pluginLoader.
} finally {
    thread.setContextClassLoader(previous);
}
```

Do not leave a thread pool's TCCL pointing to a plugin loader after the task finishes. Long-lived threads can retain the old loader and prevent class unloading.

### 10.2. TCCL does not replace bytecode visibility

Setting the TCCL does not make every symbolic reference in bytecode automatically see the new class. The JVM resolves class references according to the defining loader and delegation rules; TCCL is only used by code that explicitly queries it.

If transformed bytecode directly calls `AgentBridge.record()`, the helper must still be visible to the loader that defines the target class.

## 11. Resource lookup and class lookup

Class loaders also provide APIs for looking up resources:

- `getResource(String)` returns a resource URL according to the loader's rules.
- `getResources(String)` can return multiple resources with the same name.
- `Class.getResource(String)` finds resources relatively or absolutely by package/class.
- `ClassLoader.getSystemResource(String)` searches via the system loader.

Resource lookup and class lookup may follow different delegation depending on the implementation. A JAR may be found as a resource while the corresponding class still fails to load due to bytecode, dependencies, or module access.

### 11.1. Duplicate resource names across plugins

If multiple plugins contain a resource with the same name such as `META-INF/services/...`, the result may depend on the loader and the API used. When all providers are needed, use an API designed to enumerate multiple resources instead of taking only the first result.

Do not assume that finding a resource means the provider class can already be instantiated successfully.

## 12. Java 9+ module access is an additional control layer

Since Java 9, the module system adds access boundaries alongside class loaders. A class may be found by a loader, yet code in another module is still not permitted to access its package.

Distinguish between:

- **Class loader visibility:** can the loader find and define the class?
- **Module readability:** does the calling code's module read the module containing that class?
- **Package export:** is the package exported to the calling module?
- **Package open:** is the package opened for deep reflective access?

A public package in a module does not automatically mean every module can access it. `exports` serves normal access to public types; `opens` serves reflective access under module policy.

### 12.1. Agents and modules

On JDK 9+, the transformer overload also receives a `Module` object to identify the module of the class being transformed. `Instrumentation` also has `redefineModule` to add reads, exports, opens, uses, or provides relationships according to the API capability.

These are Java 9+ APIs and do not exist in Java 5. Add only the minimum permissions needed for a specific module; do not broadly open all packages or JDK modules.

### 12.2. Module access cannot fix class loader identity

Adding a read edge or export does not turn two classes with the same name from two loaders into one class. The module system and class loader identity solve two different problems.

If you encounter a ClassCastException caused by two defining loaders, adding `opens` will not fix it. You must fix how the API is shared or how the classes are loaded.

### 12.3. Checking reflective access errors

On newer JDKs, deep reflective access into an unopened package can fail even though the class loaded successfully. Diagnose by inspecting the module, package, and access mode; use `--add-opens` or Instrumentation module adjustments only when there is a clear, controlled reason.

Do not rely on accessing JDK internals via reflection as a default design. Prefer public APIs.

## 13. Distinguishing class loading errors and access errors

| Error | Common cause | Inspection direction |
| --- | --- | --- |
| `ClassNotFoundException` | API looking up a class by name did not find it | Check loader, class path, and delegation |
| `NoClassDefFoundError` | Class needed for linkage is missing or prior class initialization failed | Check dependencies and initial initialization errors |
| `ClassCastException` | Two classes have the same name but different defining loaders | Compare `getClassLoader()` on both Class objects |
| `LinkageError` | Definition, signature, or loader constraint conflict | Check duplicate classes and loader constraints |
| `IllegalAccessError` | Invalid type/member access at runtime | Check visibility, runtime package, and module exports |
| `InaccessibleObjectException` | Reflective access blocked by module encapsulation on newer JDKs | Check opens and alternative APIs |
| `UnsupportedClassVersionError` | Bytecode is newer than the runtime can understand | Check class-file version and target JDK |

`ClassNotFoundException` typically arises from an explicit class lookup operation. `NoClassDefFoundError` is a linkage error when the JVM needs a class during execution or class initialization. Read both the root cause and earlier logs, not just the final exception.

## 14. Managing plugin loader lifecycle

Custom class loaders are often used to isolate plugins. When unloading a plugin, merely calling a close method is not enough; references holding onto the loader must be released.

A typical shutdown procedure includes:

1. Stop accepting new work for the plugin.
2. Cancel or wait for running tasks.
3. Stop threads created by the plugin.
4. Remove registered listeners, callbacks, and MBeans.
5. Clear related ThreadLocals.
6. Clear caches holding plugin Classes, Methods, proxies, or objects.
7. Restore the thread pool's TCCL.
8. Close the URLClassLoader if the runtime supports it.
9. Clear all strong references to the loader and plugin objects.
10. Observe class unloading via metrics or runtime tools.

Class unloading depends on GC and reachability conditions; there is no standard API to request unloading an individual class by name.

### 14.1. Avoid retaining loaders in agent caches

Agents often keep caches keyed by class or loader to avoid repeated transformations. These caches can inadvertently retain a class loader after a redeploy.

If metadata needs to be attached to a Class or loader, consider an appropriate weak-reference structure along with a cleanup procedure. Do not store `ClassLoader` as a key in an unbounded global map if loaders are short-lived.

### 14.2. Do not rely on System.gc()

`System.gc()` is only a hint request to the JVM. It does not free a class loader that is still strongly referenced and does not guarantee class unloading happens immediately.

Fix the reference paths retaining the loader, then monitor unload trends via MXBeans or runtime tools.

## 15. Supporting helper classes across different loader types

The following table helps choose a strategy based on the target class's loader:

| Target class defined by | Visibility issue | Handling approach |
| --- | --- | --- |
| Bootstrap loader | Cannot see helpers located only in the application loader | Consider a minimal bootstrap bridge from Java 6+ |
| System/application loader | Can see helpers in the system search path | Consider `appendToSystemClassLoaderSearch` from Java 6+ |
| Child-first plugin loader | May not ask the system loader or may prefer its own copy | Place shared APIs in a common parent or use the official plugin mechanism |
| Isolated custom loader | No guarantee of seeing classes outside the loader's scope | Use the loader's extension points or avoid symbolic references to helpers |
| Named module | Loader may find the class but module access is still blocked | Check reads/exports/opens on JDK 9+ |

No single way of adding a JAR solves every loader. Before choosing bootstrap/system search, determine which loader defines the target class and where the helper's dependencies are visible from.

## 16. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Thinking that if the agent loader sees the helper, the app loader also sees it | Target class fails linkage | Check the defining loader of the target class |
| Comparing only class names | ClassCastException between two loaders | Compare both Class objects and loaders |
| Placing helpers in the `java.*` package | Violates namespace reserved for the platform | Use the agent's own package |
| Putting the entire agent library into bootstrap | Namespace and dependency conflicts | Put only a minimal bridge |
| Thinking system search path covers child-first loaders | Plugin still cannot see the helper | Check delegation or use a common parent |
| Confusing TCCL with defining loader | Class reference still fails to resolve | Distinguish TCCL from bytecode linkage |
| Calling Class.forName inside transform | Recursive loading or deadlock | Use callback metadata and check outside transform |
| Only closing URLClassLoader when unloading a plugin | Threads/caches/listeners still retain the loader | Perform the full shutdown lifecycle |
| Treating module export as changing class identity | Does not fix ClassCastException | Distinguish module access from loader identity |
| Using reflection into JDK internals by default | Encounters module encapsulation and implementation coupling | Prefer public APIs |
| Ignoring duplicate resources/services | Picks the wrong provider or plugin | Check loaders and enumerate resources with the right API |
| Using Java 6/9 APIs in Java 5 code | Fails to compile on the older baseline | Separate source sets or clearly mark versions |

## 17. Class loader design checklist for Java agents

- Have you identified the defining class loader of the target class?
- Does the transformer handle the null loader (bootstrap) case?
- Can the helper class be seen by the target loader?
- Do the helper's dependencies have the same visibility?
- Can helper references be avoided or can a smaller bridge be used?
- If using bootstrap search, is it truly necessary to affect bootstrap classes?
- If using system search, do custom loaders delegate to the system loader?
- Does the agent avoid `java.*` and platform packages?
- Is class name distinguished from class identity?
- Are runtime package and package-private access checked?
- Is TCCL restored after plugin operations?
- Does the transform callback avoid Class.forName for the class currently being processed?
- Are module reads/exports/opens considered on JDK 9+?
- Does plugin shutdown stop threads and clear caches, listeners, and ThreadLocals?
- Could the agent cache retain class loaders beyond their expected lifecycle?
- Is class unloading monitored and investigated by trends?

## 18. Self-check exercises

1. What components is a runtime class identified by?
2. Why can two classes with the same binary name be incompatible?
3. In what order does parent delegation operate?
4. In what cases is a child-first loader typically used?
5. Why does package-private access depend on the defining loader?
6. Why does the agent loader seeing a helper not mean the app loader sees it?
7. Through which parameter does a transformer receive the class loader?
8. What does a null value for loader in transform mean?
9. When should appendToBootstrapClassLoaderSearch be used?
10. Since which Java version has appendToSystemClassLoaderSearch existed?
11. Why does a bootstrap bridge need minimal dependencies?
12. What is TCCL used for?
13. Does TCCL change how the JVM resolves symbolic references in bytecode?
14. How does Class.forName(name, false, loader) differ from Class.forName(name)?
15. Why should Class.forName not be called for the class currently being transformed?
16. How does module readability differ from class loader visibility?
17. What two forms of access do exports and opens serve?
18. Why does adding module opens not fix a ClassCastException caused by two loaders?
19. Which references can retain a plugin class loader after shutdown?
20. Why does System.gc not guarantee class unloading?

**Suggested answers:**

1. Binary name and defining class loader.
2. Because each loader has its own namespace and creates its own Class object.
3. Check if already loaded, ask the parent, then the current loader searches/defines the class.
4. When a plugin needs to isolate dependencies or library versions.
5. Runtime package is tied to both package name and defining loader.
6. Because each loader has its own class search scope.
7. The loader parameter of transform.
8. The class is being defined by the bootstrap loader.
9. When classes defined by the bootstrap loader need to call a bridge helper.
10. Java 6.
11. The bootstrap loader cannot automatically see dependencies located only in the application loader.
12. Finding providers, plugins, or resources according to the thread's context.
13. No; TCCL only takes effect when code actively uses it.
14. The three-parameter overload lets you select the loader and avoid initialization; the one-parameter overload has initialization semantics.
15. It can cause recursion, deadlock, or linkage errors.
16. Visibility states whether a loader can find a class; readability states whether a module is permitted to read another module.
17. exports for normal access; opens for deep reflective access.
18. Because module access does not change loader class identity.
19. Threads, ThreadLocals, static caches, listeners, executors, MBeans, and TCCL.
20. Because GC does not clear strong references and does not guarantee immediate unloading.

## 19. References

- [Java SE API — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): delegation, loadClass, parent, resource lookup, and platform/system loaders.
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): class identity, getClassLoader, and Class.forName.
- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): transformer registration and bootstrap/system class loader search.
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): loader parameter and transform callback.
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): thread context class loader.
- [Java SE API — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): loader for URLs/JARs and close lifecycle.
- [Java Platform Module System](https://openjdk.org/projects/jigsaw/spec/): module readability, exports, opens, and encapsulation.
- [Java SE API — Instrumentation.redefineModule](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html#redefineModule(java.lang.Module,java.util.Set,java.util.Map,java.util.Map,java.util.Set,java.util.Map)): adjusting module relationships since JDK 9+.

**Key takeaway:** A class loader determines namespace and class lookup capability. Bytecode added by an agent can run only if the target class's loader can see the helper along with its dependencies. Inspect defining loader, delegation, TCCL, and module access separately; use bootstrap/system bridges selectively, keep helpers minimal, and manage plugin lifecycles to avoid unintentionally retaining class loaders.
