# Type identity by binary name and defining loader

## Lesson objectives

In Java, two classes with the same fully qualified name can still be two distinct types. This commonly occurs when an application uses plugins, application servers, frameworks with custom class loaders, or loads multiple versions of a library within the same process. If you only look at the class name in the logs, you may not understand why a cast fails or why a method accepting parameters with an identical-looking type name still throws a linkage error.

The JVM identifies a normal class by **its binary name combined with its defining class loader** — the loader that directly defined that class. This lesson explains this rule, distinguishes defining loaders from initiating loaders, and shows its impact on casting, packages, arrays, method calls, and plugin boundaries.

After this lesson, you will be able to:

- State and apply the JVM class identity rule.
- Distinguish binary name, defining class loader, and initiating class loader.
- Explain `ClassCastException` errors that show the same class name on both sides.
- Identify the defining loader using Java APIs.
- Understand how loaders affect runtime packages, package-private access, and array types.
- Recognize loading constraints and linkage errors caused by loaders disagreeing on types.
- Design shared API boundaries between host and plugins to avoid unintended duplicate type definitions.

## 1. A class name alone is not enough to identify a type

In source code, you usually identify a class by its fully qualified name, such as `com.example.Message`. This name is the class's **binary name**. However, in a JVM with multiple class loaders, each loader can define a class with the same binary name.

The JVM's type identity rule is:

\[
\text{Class identity} = (\text{binary name},\ \text{defining class loader})
\]

For example:

```text
com.example.Message defined by PluginLoader-A
com.example.Message defined by PluginLoader-B
```

These two classes have the same binary name but different defining loaders, so the JVM treats them as two separate types. An object created from the first definition does not automatically become an instance of the second definition.

This differs from multiple components requesting to use the same class. If multiple loaders request `java.lang.String`, delegation typically routes the request to the bootstrap loader; only one bootstrap definition is used. The number of loaders that requested a class is not the number of class definitions.

### 1.1. What is a binary name?

A binary name is the class name used in Java APIs and runtime type references, for example:

| Declaration | Binary name |
|---|---|
| `package com.example; class Message {}` | `com.example.Message` |
| `package com.example; class Outer { class Inner {} }` | `com.example.Outer$Inner` |
| Class not in a package, `class Main {}` | `Main` |

In class files, class names are typically stored in internal form with `/` instead of `.` — for instance, `com/example/Message`. When using `Class.forName`, `Class.getName`, or `ClassLoader.loadClass`, you normally work with dot-separated binary names.

Having the same class name does not mean the bytecode is identical. Two JARs can contain two different versions of `com.example.Message`; if their defining loaders differ, the JVM can hold both definitions simultaneously. Conversely, a single defining loader cannot arbitrarily define two independent classes with the same binary name within its own namespace; duplicate definition normally results in a `LinkageError`.

## 2. Defining loader and initiating loader

These two concepts must be distinguished when reading logs or investigating class identity.

- **Initiating loader:** the loader that initiates the request to load a class, such as the loader an application passes to `Class.forName(name, initialize, loader)`.
- **Defining loader:** the loader that actually creates the class definition, typically via `defineClass`. This is the loader that participates in class identity and is returned by `Class.getClassLoader()`.

With parent-first delegation, an initiating loader may ask its parent. If the parent finds the class, the parent becomes the defining loader; the original loader is only an initiating loader for that request.

```mermaid
sequenceDiagram
    participant App as Application loader
    participant Parent as Parent loader
    participant Boot as Bootstrap loader
    App->>App: loadClass("java.lang.String")
    App->>Parent: ask parent to load class
    Parent->>Boot: continue delegation
    Boot-->>Parent: define String
    Parent-->>App: return Class for String
    Note over Boot: Defining loader
    Note over App: Initiating loader of the initial request
```

The bootstrap loader is not represented by a normal Java `ClassLoader` object. Therefore, `Class.getClassLoader()` returns `null` for classes defined by the bootstrap loader. `null` does not mean the class has not been loaded.

### 2.1. Observing the defining loader

Example:

```java
public class LoaderIdentity {
    private static void printLoader(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();

        System.out.println("Class: " + type.getName());
        System.out.println("Defining loader: "
                + (definingLoader == null
                    ? "bootstrap (null)"
                    : definingLoader));
    }

    public static void main(String[] args) throws Exception {
        printLoader(String.class);
        printLoader(java.sql.Driver.class);
        printLoader(LoaderIdentity.class);
    }
}
```

On JDK 9 and later with standard configuration, `String` is defined by the bootstrap loader, `java.sql.Driver` is typically defined by the platform loader, and `LoaderIdentity` is typically defined by the application/system loader. Exact details may vary by JVM, module configuration, and how the application is launched.

### 2.2. A loader requesting a class does not mean it defines the class

`Class.forName` can illustrate an initiating loader:

```java
ClassLoader system = ClassLoader.getSystemClassLoader();
Class<?> stringType = Class.forName("java.lang.String", false, system);

System.out.println(stringType == String.class); // true
System.out.println(stringType.getClassLoader()); // null: bootstrap
```

The call requests the class through the system loader, but parent delegation routes the definition of `String` to the bootstrap loader. The returned result is still the same `Class` object as `String.class`.

When investigating, record both the loader that initiated the request and the loader that defined the class. Recording only a loader name from logs or looking only at the classpath is usually insufficient to explain class identity.

## 3. Two classes with the same name may not be castable to each other

Suppose a plugin contains `plugin.model.Message`. Both host and plugin may see a class bearing that name, but if two loaders define it separately, the two types are incompatible.

The error is typically reported as follows:

```text
plugin.model.Message cannot be cast to plugin.model.Message
```

The message looks paradoxical because the source and target names are identical. In reality, one side is `plugin.model.Message` defined by loader A, and the other side is the class of the same name defined by loader B.

### 3.1. Inspecting via Class objects

Suppose `plugin.jar` contains `demo.Message` and this class is not on the host's classpath. The following example creates two independent loaders to load the same JAR:

Create `plugin-src/demo/Message.java`:

```java
package demo;

public class Message {
    public Message() {
    }
}
```

Compile and package:

```bash
javac -d plugin-classes plugin-src/demo/Message.java
jar --create --file plugin.jar -C plugin-classes .
```

Then run the host below from the directory containing `plugin.jar`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class DuplicateTypeDemo {
    public static void main(String[] args) throws Exception {
        URL pluginUrl = Path.of("plugin.jar").toUri().toURL();
        ClassLoader parent = ClassLoader.getPlatformClassLoader();

        try (URLClassLoader loaderA = new URLClassLoader(
                     new URL[] { pluginUrl }, parent);
             URLClassLoader loaderB = new URLClassLoader(
                     new URL[] { pluginUrl }, parent)) {

            Class<?> typeA = Class.forName("demo.Message", true, loaderA);
            Class<?> typeB = Class.forName("demo.Message", true, loaderB);

            System.out.println(typeA.getName());
            System.out.println(typeB.getName());
            System.out.println(typeA == typeB); // false
            System.out.println(typeA.isAssignableFrom(typeB)); // false

            Object objectB = typeB.getDeclaredConstructor().newInstance();

            try {
                typeA.cast(objectB);
            } catch (ClassCastException e) {
                System.out.println("Different runtime types: " + e);
            }
        }
    }
}
```

This example requires JDK 9 or later because it uses `ClassLoader.getPlatformClassLoader()`. The parent is the platform loader so that the two child loaders do not pick up `demo.Message` from the application classpath. `URLClassLoader` uses parent-first, but the parent does not have the plugin class, so each child loader defines its own copy.

Key results:

- `typeA.getName()` and `typeB.getName()` are identical.
- `typeA == typeB` is `false` because the two `Class` objects represent two different definitions.
- `typeA.isAssignableFrom(typeB)` is `false` because type B is neither a subtype nor the same type as A.
- `typeA.cast(objectB)` throws `ClassCastException`.

Closing both `URLClassLoader` instances releases the JAR resources they manage. The variables `typeA`, `typeB`, and `objectB` remain referenced within the method scope; once they are no longer retained, the loaders can become eligible for class unloading in an appropriate GC cycle.

### 3.2. instanceof and cast use class identity

`instanceof`, type casts, and `Class.isInstance` all rely on runtime type identity. If an object was created from loader B's definition, it is not an instance of the same binary name defined by loader A.

When source code can reference both types through reflection APIs, use:

```java
boolean compatible = typeA.isInstance(objectB);
```

The result is equivalent to an `instanceof` check against the object and the target `Class`, without requiring the class to be present as a compile-time type in the host.

## 4. Impact on arrays and element types

Arrays are also types in the JVM. An array type's identity depends on its component type and dimensionality. Thus, if two loaders define two different `demo.Message` types, their corresponding array types also differ:

```text
demo.Message[] with component type defined by Loader-A
demo.Message[] with component type defined by Loader-B
```

Both arrays have the same display name, yet cannot be assigned across each other merely because their element binary names match. Reference arrays retain their runtime component type, and the JVM checks type compatibility on element stores.

Reflection example:

```java
Class<?> arrayA = java.lang.reflect.Array
        .newInstance(typeA, 0).getClass();
Class<?> arrayB = java.lang.reflect.Array
        .newInstance(typeB, 0).getClass();

System.out.println(arrayA.getName()); // [Ldemo.Message;
System.out.println(arrayB.getName()); // [Ldemo.Message;
System.out.println(arrayA == arrayB); // false
```

The array names are identical, but the component types differ, so the class identities of the two array types also differ. For primitive arrays such as `int[]`, the component type is primitive and does not depend on custom class loaders.

Primitive types such as `int`, `long`, or `boolean` are not defined by a class loader. `int.class.getClassLoader()` returns `null`; primitive types have a single unique identity in the JVM.

## 5. Runtime packages also depend on the defining loader

Java has package-private access rules: a non-`public` member or class can be accessed by classes in the same runtime package according to language and JVM conditions. A runtime package is not determined solely by the package name string; it is bound to **both the package name and the defining loader**.

Therefore:

```text
com.example.Helper defined by Loader-A
com.example.Service defined by Loader-B
```

Even though both share the package name `com.example`, they belong to two different runtime packages. Package-private members of `Helper` are not automatically accessible to `Service`.

This often causes surprises in plugins or frameworks when classes share a package name but are split across multiple loaders. Errors can appear as `IllegalAccessError`, `IllegalAccessException` in reflection, or other access errors depending on the call path.

Since Java 9, the module system adds readability, exports, and opens rules. Modules do not replace the defining-loader rule of runtime packages; applications must satisfy both package/loader conditions and module access conditions when applicable.

## 6. Types in method signatures and loading constraints

Class identity affects parameter types, return types, fields, and interfaces exchanged between classes. Two APIs both displaying the name `com.example.Message` but defined by two different loaders are not the same type in runtime signatures.

For example, the host might declare:

```java
package host.api;

public interface Plugin {
    void accept(com.example.Message message);
}
```

If a plugin was compiled against a different copy of `com.example.Message` and the plugin's loader defines that copy independently, connecting the implementation to the host API can fail. The JVM enforces **loading constraints** to ensure that certain type names appearing in linkage constraints between methods resolve consistently. When loaders attempt to bind two different definitions to a constrained type, the JVM may throw a `LinkageError` with a message related to a loader constraint violation.

Loading constraints protect method signature consistency across loader boundaries. They do not automatically merge two classes with the same name into one type. Application architecture must still decide which loader owns shared APIs.

### 6.1. Common errors at loader boundaries

| Symptom | Possible cause |
|---|---|
| `ClassCastException: X cannot be cast to X` | Object and target type share the same binary name but have different defining loaders |
| `LinkageError: loader constraint violation` | Two loaders resolved a type in a linked signature to incompatible definitions |
| `IllegalAccessError` on classes in the same package | Classes share a package name but have different defining loaders and thus different runtime packages; also check access flags and modules |
| `NoSuchMethodError` | Runtime method signature differs from the signature the caller was compiled against, or parameter types resolved differently |
| `ClassNotFoundException` | The loader used did not find the binary name in its own sources or parent chain |
| `NoClassDefFoundError` | A required class is unavailable during linking/use, or an earlier initialization failed |

Not every `NoSuchMethodError` is caused by class loaders; library version mismatches are also a common cause. Identify the defining loaders of the caller class, the method-declaring class, and the descriptor types.

## 7. Parent-first, child-first, and shared API areas

The delegation strategy determines which loader gets the chance to define a class. With the default parent-first strategy, a child loader asks its parent first. If the parent has already defined the shared API, both host and plugin receive the same `Class` object for that API.

With child-first, the child loader prioritizes searching its own sources before asking its parent. This strategy is useful when a plugin needs its own library version, but if applied to APIs communicating between host and plugin, each side can end up with a different definition.

A plugin architecture typically divides classes into two groups:

- **Shared API:** interfaces, DTOs, or communication types used jointly by the host and plugins. These types should be defined by a common loader (usually the parent/host API loader).
- **Private implementation:** internal plugin libraries, which may be defined by an isolated loader to isolate versions.

```mermaid
flowchart TD
    H["Host application"] --> API["Shared API loader\nPlugin, Message, Service"]
    P1["Plugin A loader"] --> API
    P2["Plugin B loader"] --> API
    P1 --> A["Plugin A implementation\nLibrary version A"]
    P2 --> B["Plugin B implementation\nLibrary version B"]
```

The diagram illustrates plugins sharing a single API definition from the parent, while internal implementations and dependencies reside in separate namespaces. In practice, custom loaders must route packages deliberately; blindly switching an entire loader to child-first can break type boundaries.

### 7.1. Rules for designing plugin boundaries

1. Clearly identify which packages belong to the shared API and which belong to private implementations.
2. Ensure the host and plugins see the same defining loader for types exchanged across interfaces.
3. Do not package a copy of the host API into a plugin JAR if the plugin loader can define it independently.
4. If a plugin needs private libraries, isolate those packages from the shared API using explicit delegation rules.
5. Avoid passing internal implementation objects across loader boundaries; convert to shared DTOs/APIs.
6. When unloading a plugin, clear callbacks, caches, ThreadLocals, TCCL, and tasks that might retain the old loader.

## 8. Inspecting class identity via Java APIs

Useful APIs:

| API | Question answered |
|---|---|
| `Class.getName()` | What is the binary name of the type? |
| `Class.getClassLoader()` | Which loader directly defined the class? `null` indicates bootstrap |
| `Class.getModule()` | Which module does the class belong to? |
| `Class.getPackageName()` | What is the package name of the class? |
| `Class.isInstance(object)` | Is the object an instance of this type by runtime identity? |
| `Class.isAssignableFrom(other)` | Can type `other` be assigned to a variable of the current type? |
| `Class.cast(object)` | Checks and casts object to this type, throwing `ClassCastException` if incompatible |
| `Class.forName(name, initialize, loader)` | Requests loading a class via the specified loader; the defining loader may be a parent |

Example identity-printing helper:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.printf(
            "name=%s, loader=%s, module=%s, package=%s%n",
            type.getName(),
            loader == null ? "bootstrap" : loader,
            type.getModule(),
            type.getPackageName());
}
```

When comparing two types, do not compare only `getName()`. Compare the two `Class` objects directly with `==`, inspect the defining loaders, and check `isAssignableFrom`:

```java
if (typeA != typeB) {
    System.out.println("The classes have different runtime identities");
    System.out.println("A loader: " + typeA.getClassLoader());
    System.out.println("B loader: " + typeB.getClassLoader());
}
```

Do not rely on `toString()` or a loader's display name to conclude that two loaders are the same instance. Two loaders can share the same implementation class and descriptive name yet be two distinct objects.

## 9. Investigation workflow for same-name, different-type errors

When encountering `ClassCastException`, `LinkageError`, or access errors in a plugin environment, investigate in order:

1. **Record the full binary names.** Capture the source and target class names from the stack trace or API.
2. **Retrieve the defining loaders.** Print `object.getClass().getClassLoader()` and `Target.class.getClassLoader()` or the loader from the corresponding `Class<?>`.
3. **Compare Class objects.** Use `==`, `isAssignableFrom`, and `isInstance` to confirm the type relationship.
4. **Identify the initiating loader.** Check the loader passed to `Class.forName`, `loadClass`, `ServiceLoader`, or the framework.
5. **Check delegation.** Determine whether parent-first or child-first is in effect and which packages are routed through the child loader.
6. **Check bytecode sources.** Find the JAR or directory providing each definition; use class loading logs to verify the actual source.
7. **Check signatures and loading constraints.** If the error involves invoke/interface calls or method descriptors, examine parameter and return types on both sides.
8. **Check runtime packages and modules.** For access errors, compare package names, defining loaders, module readability, exports, and opens.
9. **Fix type ownership boundaries.** Move shared APIs to a common loader or exchange data via stable DTOs/APIs.

On JDK 9 and later, enable class loading logs:

```bash
java -Xlog:class+load=info -jar app.jar
```

For JDK 8, use:

```bash
java -verbose:class -jar app.jar
```

Logs help determine which JAR/module a class came from and which loader defined it. If multiple copies share a name, correlate the log entries with `Class.getClassLoader()` at the exact point of failure.

## 10. Misconceptions to avoid

- **“Identical fully qualified names mean the same type.”** The JVM also considers the defining loader.
- **“The loader that calls `loadClass` is the loader that defines the class.”** A parent may define the class after delegation.
- **“Two loaders with the same name are one loader.”** You must compare actual loader instances.
- **“Putting the same JAR on the classpath twice creates two definitions.”** A single defining loader normally holds only one definition per binary name; distinct loader namespaces are required for two independent definitions.
- **“`ClassCastException` with the same name is a compiler bug.”** This is usually a sign to inspect class identity and loader boundaries.
- **“Same package name means package-private access is allowed.”** Runtime packages also depend on the defining loader.
- **“Module is the third component in the class identity formula.”** Normal class identity is based on binary name and defining loader; modules add organization and access-control rules.
- **“Closing a loader makes all plugin objects disappear.”** Loaders and classes are only reclaimed when no references retain them and GC performs appropriate unloading.

## 11. Lab exercise

Practice with JDK 17 or newer:

1. Create `demo.Message` in a plugin directory, compile, and package it into `plugin.jar`.
2. Create two independent `URLClassLoader` instances pointing to the JAR, using the platform loader as parent.
3. Load `demo.Message` through each loader via `Class.forName`.
4. Print `getName()` and `getClassLoader()` of both types. Confirm the names match while the `Class` objects differ.
5. Instantiate an object via reflection on the constructor from loader B and attempt `typeA.cast(objectB)`. Observe the `ClassCastException`.
6. Create `Message[]` for each component type using `Array.newInstance`; compare the two `Class` objects representing the array types.
7. Create an additional API class on the host's classpath. Load that class through a parent-first child loader and confirm the defining loader is the parent when the parent finds the class.
8. Close the loaders, drop all references to `Class`, instances, and loaders; observe class unloading in logs if the JVM performs an appropriate GC.

Upon completion, you should be able to explain why matching names are insufficient for casting, why shared APIs need a common defining loader, and why closing a JAR does not mean its classes have already been unloaded.

## Key takeaways

The identity of a normal JVM class is determined by its binary name and defining class loader. An initiating loader is simply a loader that initiated the loading request; a parent can become the defining loader through delegation. Two same-named definitions from two different loaders are two separate types, leading to differences in casts, `instanceof`, arrays, runtime packages, and method signatures. For safe host–plugin interaction, place shared APIs under a common loader, isolate private implementations, and inspect defining loaders when investigating errors.
