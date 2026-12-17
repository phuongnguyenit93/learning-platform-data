# Why two classes with the same name can still fail to cast

In Java, having the same class name and even identical bytecode is still not enough for two objects to share the same runtime type. For a normal class or interface, **runtime type identity is determined by its binary name and defining class loader**. If two different class loaders each define a class `com.example.Message`, the JVM treats them as two distinct types.

This is the cause of confusing errors like `com.example.Message cannot be cast to com.example.Message`: the message displays the exact same name on both sides, yet those two names belong to two different class identities. Understanding this rule is especially important when working with plugins, application servers, frameworks with custom class loaders, hot reload, runtime modules, and dynamically loaded libraries.

## 1. A class name is not the entire type identity

In source code, developers typically identify types by names such as `String`, `Message`, or `com.example.api.Message`. When the JVM runs, a class or interface is also bound to the class loader that **defined** it.

For a normal reference type, remember the rule:

```text
Runtime class identity = (binary name, defining class loader)
```

For example, the following two class identities differ:

```text
("com.example.api.Message", PluginClassLoader-A)
("com.example.api.Message", PluginClassLoader-B)
```

Even if both class loaders read the exact same `Message.class` file, the same JAR version, and the same bytecode, the result is still two distinct types if each loader defines the class independently.

This also applies to interfaces. A class implementing `com.example.api.Plugin` defined by loader A is not automatically treated as implementing an identically named interface defined by loader B. Type compatibility is determined by class identity, not string name comparison.

### 1.1 Same name, same loader

If the same defining class loader has already loaded `com.example.api.Message`, subsequent requests to load that class normally return the same `Class<?>` object. The JVM does not create a new class identity every time a class is referenced.

Therefore, merely having two JARs containing the same `.class` file on the classpath does not necessarily cause a cast error. If a single class loader finds the class name at one location in its search order, that loader typically defines the single chosen version. Identity errors generally arise when multiple independent loaders each define that class name.

### 1.2 Same bytecode, different defining loaders

Suppose two plugins are loaded independently. Each plugin carries a copy of `com.example.api.Message`:

```text
Plugin A                         Plugin B
  Message.class                    Message.class
       |                                |
       v                                v
PluginClassLoader-A              PluginClassLoader-B
       |                                |
       v                                v
Message identity A               Message identity B
```

The two classes may have identical binary names, fields, methods, constructors, and bytecode. Yet their defining loaders differ, so `Message identity A` is not `Message identity B`.

## 2. Distinguishing defining loader and initiating loader

A class loader can request to load a class without defining that class itself. Under delegation, a child loader can ask its parent loader first. If the parent loader finds and defines the class, the child loader is only an **initiating loader** for that load; the **defining loader** remains the parent loader.

Example:

```text
ApplicationClassLoader requests com.example.api.Message
                |
                v
          Parent loader
                |
        defines Message
                |
                v
Class identity = (com.example.api.Message, Parent loader)
```

When calling `Message.class.getClassLoader()`, the result is the defining loader. It is not necessarily the loader that originally received the class loading request.

### 2.1 Common parent-first mechanism

The default `ClassLoader.loadClass()` implementation typically follows a parent-first model:

1. Check whether the class has already been loaded by this loader (`findLoadedClass`).
2. If not, ask the parent loader to load the class.
3. If the parent does not find it, the current loader tries to locate and define the class via `findClass()`.
4. If no loader finds it, loading fails with `ClassNotFoundException`.

This is the common model, though some plugin systems or application servers use child-first or custom priority rules for certain packages. The specific policy determines which classes are defined and shared among components.

### 2.2 Parent-first helps share APIs

A plugin architecture typically places shared APIs in a parent loader and private implementations in child loaders:

```text
                 Parent / Application loader
                 ----------------------------
                 com.example.spi.Plugin
                 com.example.api.Message
                         ^       ^
                         |       |
             ------------+       +------------
             |                               |
       Plugin loader A                 Plugin loader B
       implementation A                implementation B
```

Two plugins can have separate implementations while seeing the same `Plugin` interface and `Message` DTO defined by the parent loader. Then, an object from plugin A can be passed through the shared API to code running in plugin B if it actually conforms to the same interface/type identity.

If each plugin packages an extra copy of the API and a child-first loader defines that copy itself, the type boundary splits in two. An object may be rejected when cast to the identically named interface on the host side.

## 3. Practical example: same name `Message` yet failing to cast

Suppose `shared-api.jar` contains the following class:

```java
package example.api;

public final class Message {
    private final String text;

    public Message(String text) {
        this.text = text;
    }

    public String text() {
        return text;
    }
}
```

The following program loads the same class from the same JAR using two independent `URLClassLoader` instances. The parent is set to `null`, meaning both loaders use the bootstrap loader as parent and each loader locates the application class from the JAR itself:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL jar = Path.of("shared-api.jar").toUri().toURL();

        try (URLClassLoader loaderA = new URLClassLoader(new URL[]{jar}, null);
             URLClassLoader loaderB = new URLClassLoader(new URL[]{jar}, null)) {

            Class<?> typeA = Class.forName("example.api.Message", true, loaderA);
            Class<?> typeB = Class.forName("example.api.Message", true, loaderB);

            Object valueA = typeA.getConstructor(String.class).newInstance("hello");

            System.out.println(typeA.getName().equals(typeB.getName())); // true
            System.out.println(typeA == typeB);                          // false
            System.out.println(typeB.isInstance(valueA));                // false

            typeB.cast(valueA); // ClassCastException
        }
    }
}
```

The first three output lines are `true`, `false`, `false`. The final line throws `ClassCastException`, even though `typeA.getName()` and `typeB.getName()` are identical. The reason is:

- `typeA` was defined by `loaderA`.
- `typeB` was defined by `loaderB`.
- `valueA` is an instance of `typeA`, not `typeB`.

Closing `URLClassLoader` releases the JAR resources managed by the loader; closing the loader does not mean classes are unloaded immediately. Class unloading can only happen when the defining loader and related classes/objects are no longer reachable and GC performs appropriate reclamation.

## 4. Why can the error message show the same name on both sides?

A `ClassCastException` may display:

```text
class example.api.Message cannot be cast to class example.api.Message
```

The message focuses on the class name for human identification. It does not necessarily print the full defining loaders in an easily readable form. On some Java versions, the description may include module or loader information, but you should not rely solely on message formatting to diagnose.

When two classes share a name yet have different loaders, the following comparison still returns `false`:

```java
typeA == typeB
```

And runtime checks also reflect distinct identities:

```java
typeB.isInstance(valueA); // false
typeB.isAssignableFrom(typeA); // false
```

`Class.cast()` throws `ClassCastException` if the object is not an instance of the target class/interface under runtime type rules. `instanceof` likewise returns `false` in the corresponding scenario; it does not compare class names as strings.

## 5. Runtime packages also depend on the defining loader

One frequently overlooked consequence is that two classes with the same package name defined by two loaders do not necessarily belong to the same **runtime package**.

In Java, a runtime package is determined by both package name and defining class loader. Therefore:

```text
("com.example.internal", Loader-A)
("com.example.internal", Loader-B)
```

are two different runtime packages, even though both share the source package name `com.example.internal`.

This affects package-private access. One class may see the same package name as another class yet still be unable to access members lacking `public`, `protected`, or `private` modifiers as expected, because they do not belong to the same runtime package.

For example, `A` and `B` both declare `package com.example.internal;` but are defined by two loaders. If `A` invokes a package-private constructor or method of `B`, access can fail with `IllegalAccessError` or a related access error, depending on linkage and module circumstances. Merely having matching `package` lines in source code does not create the same runtime package.

## 6. Array types also carry the identity of their component type

Reference array types depend on their element type. If two loaders define two `Message` types with different identities, then `Message[]` created from those two types are also two distinct array types.

Example:

```java
Object arrayA = java.lang.reflect.Array.newInstance(typeA, 1);
Object arrayB = java.lang.reflect.Array.newInstance(typeB, 1);

System.out.println(arrayA.getClass() == arrayB.getClass()); // false
System.out.println(arrayB.getClass().isInstance(arrayA));   // false
```

For reference arrays, array type identity is determined from component type and dimensionality. Consequently, wrapping a class in an array does not resolve a class loader conflict.

## 7. When do class loader conflicts arise?

Common situations include:

- **Plugin architectures:** each plugin has its own class loader and packages a copy of shared APIs or DTOs.
- **Application servers:** multiple web applications are isolated by separate class loaders while depending on different versions of the same library.
- **Hot reload/dev tools:** each reload creates a new loader; objects from the previous run remain referenced and are passed to code from the new run.
- **Inconsistent shading/relocation:** a library is repackaged, with some components using the relocated copy and others using the original.
- **Reflection or ServiceLoader:** a framework loads implementations via a context class loader that differs from the loader used to load the API.
- **Thread context class loader:** a library locates providers/resources using the thread's loader, while the API type was loaded by another loader.
- **Containers or module frameworks:** loaders have differing parent-first/child-first policies for system, application, and library packages.

A special case is a class loader leak. An old loader remains retained by threads, `ThreadLocal`, static registries, callbacks, or long-lived objects. Classes from the previous deployment are not unloaded; if the application keeps creating new loaders, the number of identically named class identities and metadata can grow over time.

## 8. Class loader constraints and other linkage errors

Not every class loader issue appears as `ClassCastException`. The JVM also enforces **loader constraints** to guarantee type consistency in linking scenarios, especially when methods with identical signatures interact across class loaders.

For instance, an interface defined by a parent loader declares:

```java
package example.spi;

public interface Processor {
    example.api.Message process(example.api.Message input);
}
```

If an implementation is loaded by a child loader, yet the child loader defines its own copy of `example.api.Message` distinct from the type in the parent's interface, the JVM can detect a conflict when resolving the method or checking overrides. The result can be a `LinkageError` with a `loader constraint violation` message.

Loader constraints are not a mechanism for merging two class identities. They require types appearing at certain linkage positions to be consistent; if that cannot be satisfied, linking fails rather than allowing a method override with incompatible parameter or return types.

Distinguishing common errors:

| Error | Common meaning |
|---|---|
| `ClassNotFoundException` | An explicit class-loading API call could not find the class name. |
| `NoClassDefFoundError` | The JVM needed a referenced class but could not define or use it; can also appear after a prior initialization failure. |
| `ClassCastException` | An object is not an instance of the target type according to runtime class identity. |
| `LinkageError: loader constraint violation` | Types resolved across different loaders violate consistency constraints during linking. |
| `NoSuchMethodError` | Bytecode invokes a method missing from the class resolved at runtime, often due to version or classpath mismatches. |
| `IllegalAccessError` | Linked access to a member or class is not permitted under runtime/module access rules. |

## 9. How to diagnose two same-named yet incompatible classes

### 9.1 Print the defining loaders of both types

When you have two `Class<?>` objects, compare their names and defining loaders:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();

    System.out.println("name   = " + type.getName());
    System.out.println("module = " + type.getModule());
    System.out.println("loader = " + (loader == null ? "bootstrap" : loader));
    System.out.println("loader identity = " +
            (loader == null ? "bootstrap" :
                    Integer.toHexString(System.identityHashCode(loader))));
}
```

`Class.getClassLoader()` returns the defining loader; for classes defined by the bootstrap loader, the value is `null`. `System.identityHashCode()` is helpful for logging loader identity, though only as a supporting clue since hashes can collide; the exact check remains `loaderA == loaderB`.

### 9.2 Compare class identity and assignability

```java
System.out.println(typeA.getName().equals(typeB.getName()));
System.out.println(typeA == typeB);
System.out.println(typeA.getClassLoader() == typeB.getClassLoader());
System.out.println(typeA.isAssignableFrom(typeB));
```

If names match yet the `Class` objects or defining loaders differ, investigate the loader boundary before attempting workarounds with casts or reflection.

### 9.3 Inspect the loaded class source

You can check `ProtectionDomain` and `CodeSource` to learn which JAR or location a class came from:

```java
var source = type.getProtectionDomain().getCodeSource();
System.out.println(source == null ? "unknown source" : source.getLocation());
```

`CodeSource` may be `null`, especially for some bootstrap or runtime-defined classes. Having the same file source also does not prove identical identity; the same JAR can still be defined independently by two loaders.

### 9.4 Enable class loading logs

On modern HotSpot, unified logging supports tracking class loading:

```bash
java -Xlog:class+load=info,class+unload=info -jar application.jar
```

Logs can show class names, loaders, and load sources according to the JVM version's format. When investigating hot reload or plugins, compare logs around the time a new loader is created and when same-named classes are loaded.

Other tools can inspect class loader trees or per-loader class statistics, depending on JDK and framework. For example, `jcmd <pid> VM.classloader_stats` is available on some HotSpot builds; verify commands supported by the running runtime.

## 10. Designing plugin boundaries to avoid cast errors

A useful design rule is: **types crossing the boundary between host and plugin must be defined by a common loader used by both sides**.

Architecture example:

```text
Host / Parent loader
  ├── Plugin SPI interfaces
  ├── Shared DTOs
  └── API contracts
        ▲                  ▲
        │                  │
Plugin loader A       Plugin loader B
  └── Implementation A   └── Implementation B
```

Implementation steps:

1. Place SPI interfaces and shared DTOs in an API JAR loaded by the parent/application loader.
2. Configure plugin loaders to delegate shared API packages up to the parent.
3. Allow only plugin implementation classes and private libraries to be defined by the child loader.
4. Do not package a duplicate copy of the shared API inside each plugin if API objects must be exchanged directly between host and plugin.
5. Clearly define types crossing the boundary: stable interfaces/DTOs, primitives, `String`, byte arrays, or serialized protocols when strong isolation is needed.
6. When unloading a plugin, stop threads, unregister listeners, clear `ThreadLocal`, close resources, and drop references to old classes/loaders.

If full library version isolation is needed, each plugin can retain its private version inside its implementation without leaking those private types into shared API signatures. Transfer data through DTOs/APIs defined by the parent or across a serialization boundary.

## 11. Things not to use to conclude class identity

| Signal | Why it is insufficient |
|---|---|
| Two classes have the same `getName()` | `getName()` returns only the binary name; it excludes the defining loader. |
| Two class files have the same checksum | Identical bytecode can still be defined by two different loaders. |
| Two classes come from the same JAR | Two loaders can read the same URL and define two class identities. |
| Two classes have the same package declaration | Runtime packages also depend on the defining loader. |
| Two class loaders are both `URLClassLoader` | Same loader class does not mean same loader instance. |
| Two loaders have the same `toString()` or identity hash | Strings/hashes only assist logging; use `==` to compare loader objects. |
| Casting via reflection | `Class.cast()` still obeys the same JVM assignability rules. |

## 12. Points to remember

- For normal classes/interfaces, runtime identity consists of the binary name and defining class loader.
- Two class loaders can define two classes with identical names and identical bytecode; the JVM still treats them as two distinct types.
- Distinguish initiating loader from defining loader: a child loader may request loading while the parent is the loader that defines the class.
- Parent-first delegation facilitates sharing common APIs; child-first or independent loaders can create duplicate class identities.
- `ClassCastException` with the same name on both sides is usually a sign to inspect defining loaders and class sources.
- Runtime packages also depend on the defining loader; matching package names in source code do not guarantee package-private access.
- Array types depend on the identity of their component type, so arrays do not bypass loader conflicts.
- Loader constraints can cause linking to fail with `LinkageError` when types in method signatures disagree across loaders.
- Plugin design should place shared SPIs and DTOs in the parent loader, keep private implementations in child loaders, and clean up references upon unload.
- Diagnose using `Class.getClassLoader()`, comparing `Class` objects, `CodeSource`, and `-Xlog:class+load` logs instead of looking only at class names.
