# Bootstrap, platform, and application class loaders

## Lesson objectives

In the JVM, a class loader is responsible for locating bytecode and defining a class so that the program can use that class. In a typical Java application, most classes are loaded through three built-in loaders: **bootstrap**, **platform**, and **application**. Understanding their roles and parent–child relationships helps you explain why a class is found or not found, why two classes with the same name can still be type-incompatible, and why applications running on JDK 8 have a different loader structure from JDK 9 and later.

After this lesson, you will be able to:

- Distinguish the responsibilities of the bootstrap, platform, and application class loaders.
- Describe the default parent-first class loading delegation mechanism.
- Inspect the loader that defined a class using Java APIs and JVM logs.
- Identify common errors related to class loaders, the classpath, the module path, and the context class loader.

## 1. What does a class loader do?

A `.class` file contains bytecode. Before the JVM can create an object from a class, the JVM must have a corresponding class definition in the process. A class loader locates the bytecode from a source such as a directory, JAR, module, or custom source, and then asks the JVM to define the class from those bytes.

The class loading process is typically described in three major phases:

1. **Loading:** locates the bytecode representation and creates the `Class<?>` object in the JVM.
2. **Linking:** verifies the bytecode (verification), allocates and sets up class structures (preparation), and resolves symbolic references when needed (resolution).
3. **Initialization:** executes static initializers and initial value assignments for `static` variables according to Java rules.

The class loader participates directly in the loading phase and can influence class resolution. The fact that a class has been loaded does not mean its static code paths have already executed; initialization occurs according to JVM activation triggers.

A class loader typically has two related responsibilities:

- **Locating a class:** determining where the bytecode resides, such as in a JAR or directory.
- **Defining a class:** turning bytecode into a class definition belonging to that class loader through a mechanism such as `defineClass`.

These two responsibilities explain why “finding a `.class` file” and “the JVM using the right class definition” are not always the same thing.

## 2. The three built-in loaders in JDK 9 and later

Since Java 9, the JDK has three main built-in loaders. Their default parent relationships are as follows:

```mermaid
flowchart BT
    B["Bootstrap class loader"]
    P["Platform class loader"]
    A["Application / system class loader"]
    C["Custom class loader (e.g., plugin or framework)"]
    P -->|"parent"| B
    A -->|"parent"| P
    C -->|"parent may be"| A
```

The arrows represent the relationship where **the loader above is the parent of the loader below**. Bootstrap sits at the root. In the JVM, the bootstrap loader is not represented by a normal Java `ClassLoader` object, so the API returns `null` when querying the parent of the platform loader or the class loader that defined a class loaded by bootstrap.

| Loader | Primary role | Common way to identify |
|---|---|---|
| Bootstrap | Loads core JVM and Java platform classes, especially classes in the `java.base` module | `Class.getClassLoader()` returns `null` |
| Platform | Loads Java platform classes that bootstrap does not define, such as many classes in modules like `java.sql` | Retrieved via `ClassLoader.getPlatformClassLoader()` |
| Application (system) | Loads application classes from the classpath and application modules on the module path | Retrieved via `ClassLoader.getSystemClassLoader()` |

### 2.1. Bootstrap class loader

The bootstrap class loader is the loader at the root of the system. It provides the core classes that the Java environment needs to start up and operate, such as classes in `java.lang`, `java.util`, and most of the contents of the `java.base` module.

In modern JDKs, the bootstrap loader works with the JDK's modular runtime image. Therefore, it should not be described as a loader that only reads `rt.jar`: `rt.jar` was an implementation detail of older JDK releases, whereas since Java 9 the runtime structure has changed.

The bootstrap loader is implemented at the JVM/native layer and has no public Java object representing it. Therefore:

```java
System.out.println(String.class.getClassLoader()); // null
```

`null` here means the class was defined by the bootstrap loader. It does not mean `String` was not loaded or has no class loader.

### 2.2. Platform class loader

The platform class loader is the parent of the application class loader. It is responsible for loading Java platform classes that the bootstrap loader does not load, including many APIs in Java SE modules other than `java.base`. For example, on a typical JDK, `java.sql.Driver` belongs to the `java.sql` module and is loaded by the platform loader.

You can obtain this loader via the API:

```java
ClassLoader platform = ClassLoader.getPlatformClassLoader();
System.out.println(platform);
System.out.println(platform.getParent()); // null: parent is bootstrap
```

The platform loader is not merely a new name for Java 8's extension class loader. Java 9 removed the JDK extension mechanism and introduced the platform loader within the new class loader architecture. Old guides relying on the `jre/lib/ext` directory or the `java.ext.dirs` property are no longer applicable to JDK 9 and later.

### 2.3. Application class loader

The application class loader, also called the system class loader, typically loads application code. Under the default configuration, it searches for classes on the classpath and loads application modules configured on the module path.

Retrieve this loader with:

```java
ClassLoader application = ClassLoader.getSystemClassLoader();
System.out.println(application);
System.out.println(application.getParent()); // platform loader in JDK 9+
```

A compiled application class, such as `com.example.Main`, is typically defined by the application loader when the application is launched in the standard way. If the application runs inside an application server, plugin host, or framework with its own class loader, application classes may be defined by a custom loader instead of the system loader.

### 2.4. Key differences between Java 8 and Java 9+

When reading older logs or documentation, you may encounter a different hierarchy:

| JDK | Default built-in loader chain |
|---|---|
| Java 8 | Bootstrap → Extension → Application |
| Java 9 and later | Bootstrap → Platform → Application |

In the table, arrows point from parent to child. Java 8 used the **extension class loader** to load libraries installed via the extension mechanism. Starting in Java 9, that extension mechanism was removed and the **platform class loader** took over the role of parent loader to the application loader in the new architecture. Therefore, when analyzing class loader behavior, verify the JDK version before applying a diagram or diagnostic command.

## 3. Parent-first delegation mechanism

By default, `ClassLoader` uses **parent-first delegation**: before searching for a class itself, a loader asks its parent. If the parent cannot find the class, the current loader searches the sources it manages.

The general flow of `loadClass(name, resolve)` is as follows:

1. Check whether the class has already been loaded by the current loader using `findLoadedClass`.
2. If not, ask the parent to load the class. If the parent is `null`, the JVM tries the bootstrap loader.
3. If the parent does not find it, the current loader calls `findClass` to locate and define the class.
4. If requested, call `resolveClass` to link the class.

This is the default behavior of `ClassLoader`; a custom loader can change the order by overriding `loadClass`, but this must be done carefully so as not to break the consistency of shared types.

For example, when the application loader needs `java.lang.String`, it asks the platform loader first. The platform loader in turn asks the bootstrap loader. The bootstrap loader finds the class and returns that definition. The application loader uses the parent's result and does not define a separate `String` copy itself.

```mermaid
sequenceDiagram
    participant App as Application loader
    participant Platform as Platform loader
    participant Boot as Bootstrap loader
    App->>App: findLoadedClass(name)
    App->>Platform: loadClass(name)
    Platform->>Platform: findLoadedClass(name)
    Platform->>Boot: ask bootstrap to load class
    Boot-->>Platform: Class if found
    Platform-->>App: Class
```

If bootstrap cannot find the class, the platform loader may search its own sources. If platform cannot find it either, the application loader then searches the application sources. If all fail, the load operation ends with `ClassNotFoundException`.

Parent-first provides two important benefits:

- **Consistency:** platform classes and shared APIs are usually defined in one place, allowing components to exchange objects of the same type.
- **Protecting platform boundaries:** applications cannot arbitrarily replace core classes like `java.lang.String` by placing a file with the same name on the classpath.

Some plugin systems, application servers, or frameworks use **child-first delegation** for certain groups of classes to isolate library versions. This approach can be useful when two applications need different library versions, but it can also easily create two incompatible type definitions. Custom loaders usually must keep the parent-first rule for platform APIs or APIs shared between the host and plugins.

## 4. Class identity: the class name alone is not enough to identify a type

A crucial point in the JVM is that the identity of a class is determined by **the binary name of the class and its defining class loader** (the loader that directly defined that class).

Suppose two plugins both contain `com.example.Message`, but each plugin is loaded by a different custom class loader. The JVM treats these as two distinct types:

```text
com.example.Message defined by PluginLoaderA
com.example.Message defined by PluginLoaderB
```

Even though their fully qualified names are identical, an object of the first type cannot be automatically cast to the second type. This is a common cause of errors of the form `ClassCastException: com.example.Message cannot be cast to com.example.Message`.

Distinguish between two concepts:

- **Initiating loader:** the loader that initiates the class loading request.
- **Defining loader:** the loader that actually creates the class definition. This is the loader returned by `SomeClass.class.getClassLoader()` and participates in determining class identity.

When parent delegation succeeds, the application loader may be the initiating loader, while the bootstrap or platform loader is the defining loader.

Common related errors:

| Error or symptom | Cause to inspect |
|---|---|
| `ClassCastException` with two identical-looking class names | The two definitions may belong to two different defining loaders |
| `ClassNotFoundException` | The loading call could not find the class name in the loader and the parent chain queried |
| `NoClassDefFoundError` | A required class is unavailable during linking or use; the class may also have failed initialization earlier |
| `LinkageError` | Definition conflict, loader type constraint violation, or incompatibility during the linking phase |

Do not fix every error above by immediately adding JARs to the classpath. First identify which loader is requesting the class, which loader defined the class, and the actual bytecode source of each copy.

## 5. Observing class loaders with Java

The following example requires JDK 9 or later because it uses the module API and platform loader:

```java
public class LoaderProbe {
    private static void printClassInfo(Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        String loaderName = loader == null
                ? "bootstrap (null)"
                : loader.toString();

        String moduleName = type.getModule().isNamed()
                ? type.getModule().getName()
                : "unnamed module";

        System.out.printf("%-30s loader=%s, module=%s%n",
                type.getName(), loaderName, moduleName);
    }

    public static void main(String[] args) {
        System.out.println("System loader: "
                + ClassLoader.getSystemClassLoader());
        System.out.println("Platform loader: "
                + ClassLoader.getPlatformClassLoader());
        System.out.println("System loader parent: "
                + ClassLoader.getSystemClassLoader().getParent());
        System.out.println("Platform loader parent: "
                + ClassLoader.getPlatformClassLoader().getParent());

        printClassInfo(String.class);
        printClassInfo(java.sql.Driver.class);
        printClassInfo(LoaderProbe.class);
    }
}
```

With a standard JDK and default launch configuration, the output demonstrates three cases:

- `java.lang.String` has loader `bootstrap (null)` and belongs to the `java.base` module.
- `java.sql.Driver` is typically defined by the platform loader and belongs to the `java.sql` module.
- `LoaderProbe` is typically defined by the application/system loader and belongs to the unnamed module if run from the classpath.

The exact names in `toString()` may vary across JDK builds and application packaging methods. Focus on the loader and module relationships rather than relying on the internal string representation of a specific implementation.

You can also print the entire parent chain of a loader:

```java
static void printParentChain(ClassLoader loader) {
    ClassLoader current = loader;
    while (current != null) {
        System.out.println(current);
        current = current.getParent();
    }
    System.out.println("bootstrap (null)");
}
```

Calling `printParentChain(ClassLoader.getSystemClassLoader())` on JDK 9 or later typically displays the application loader, platform loader, and then bootstrap. The loop stops at `null` because bootstrap has no Java object to return.

## 6. Class loaders and the Java Platform Module System

Starting in Java 9, the module system adds an organization and access-control layer at the module level. Class loaders and modules are related, but they solve two different problems:

- Class loaders locate and define classes.
- Modules govern dependencies, exported packages, and opened reflective access.

Classes on the classpath typically belong to the **unnamed module** of the corresponding loader. Named modules on the module path belong to the module layer created when the application runs. Multiple modules can share a single class loader; do not assume every module always has its own loader.

Therefore, finding the bytecode does not guarantee that code has permission to access that class or package. For example, a package might not be exported by its containing module to the calling module. When investigating errors on Java 9+, inspect the class loader, the containing module, and the module readability/export relationships.

## 7. Thread context class loader

In addition to a class's defining loader, Java has a **thread context class loader** (TCCL). This is a class loader attached to each thread and can be read via:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

TCCL serves libraries that need to locate classes or resources belonging to the application calling them. For example, a library loaded by a framework loader might need to locate an application implementation; using the library's own loader may not see the application classes, whereas the TCCL is often set by the host or framework to point to the appropriate application scope.

`ServiceLoader.load(MyService.class)` uses the current thread's TCCL by default. If explicit loader control is needed, you can pass the loader explicitly:

```java
ServiceLoader<MyService> services =
        ServiceLoader.load(MyService.class, chosenLoader);
```

TCCL is not a fixed tier in the bootstrap → platform → application chain. It can differ from `MyClass.class.getClassLoader()`, and frameworks may change it across the lifecycle of a request or task. When investigating provider or resource lookup failures, inspect both values.

## 8. How to diagnose class loading errors

When an application reports a missing class or encounters a casting error, follow this sequence:

1. **Confirm the JDK version.** Java 8 has an extension loader; Java 9 and later have a platform loader and the module system.
2. **Identify the class to be loaded.** Record the full binary name, such as `com.example.Message`, and where the bytecode is expected to reside.
3. **Print the defining loader.** For classes you can already reference, use `SomeClass.class.getClassLoader()`; `null` indicates bootstrap.
4. **Print the parent chain and TCCL.** Use `getParent()` to inspect the delegation chain and `Thread.currentThread().getContextClassLoader()` to inspect the loader used by libraries.
5. **Inspect the classpath, module path, and module access.** Verify that the JAR/directory is actually in the runtime configuration; if using named modules, also check module relationships.
6. **Read class loading logs.** Compare the class name, bytecode source, and loader recorded in the logs.

Useful logging options:

```bash
# JDK 9 and later: log loaded classes
java -Xlog:class+load=info -jar app.jar

# JDK 9 and later: also log unload events
java -Xlog:class+load=info,class+unload=info -jar app.jar

# JDK 8: common way to enable class loading logs
java -verbose:class -jar app.jar
```

For example, if `ClassCastException` states that `com.example.Message` cannot be cast to `com.example.Message` itself, log both `Class` objects involved and compare `getClassLoader()`. If the loaders differ, adding the same JAR to the classpath may not solve the problem; you need to review the loader boundary and the shared API exchanged between host and plugin.

If `ClassNotFoundException` occurs inside a library, check which loader the library uses to look up the class. In a server application or plugin environment, the class might be visible via TCCL but not via the library's own loader. If the class is found but the JVM reports a module access error, inspect `exports`, `opens`, and related module options instead of only modifying the classpath.

## 9. Misconceptions to avoid

- **“`null` means there is no loader.”** False. For classes like `String`, `null` is how the API represents the bootstrap loader.
- **“Every Java class is loaded by bootstrap.”** False. Platform and application loaders load many platform and application classes.
- **“The platform loader is just the extension loader.”** Incorrect. They belong to two different JDK architectures; Java 8's extension mechanism was removed in Java 9.
- **“Two classes with the same name are the same type.”** False. The defining loader also participates in determining class identity.
- **“Parent-first is an unchangeable rule.”** It is the default behavior of `ClassLoader`; custom loaders can change the strategy, but must preserve the consistency of shared types.
- **“A class loader is a complete security boundary.”** Do not treat a class loader as a standalone security sandbox. Isolating untrusted code requires security mechanisms and an architecture appropriate to the Java version in use.
- **“Being able to load a class means the module allows accessing it.”** False. Finding a class and module-level access permissions are two separate checks.

## 10. Short lab exercise

Create `LoaderProbe` as shown in the example above, compile, and run it with JDK 17 or newer. Then:

1. Record the loaders of `String.class`, `java.sql.Driver.class`, and `LoaderProbe.class`.
2. Print `getParent()` for the system loader and platform loader. Explain why the platform loader's result is `null`.
3. Run the program with `-Xlog:class+load=info`, find the lines corresponding to the three classes above, and compare the loading source with the API output.
4. If you have a sample plugin application, load the same JAR through two independent custom loaders. Compare the `Class` objects and defining loaders of identically named classes to observe the difference in class identity.

Upon completion, you should be able to explain the default parent chain on your JDK, identify the loader that defined a class, and distinguish between bytecode lookup failures and errors caused by two loaders creating two different type definitions.

## Key takeaways

On JDK 9 and later, bootstrap loads core classes, platform loads the remaining platform classes as assigned by the JDK, and application loads application code. Application usually asks platform first; platform in turn asks bootstrap. The parent-first mechanism ensures a shared definition for platform classes, while custom loaders allow plugin or server environments to create isolated loading scopes. When investigating errors, inspect the defining loader, parent chain, TCCL, and containing module together.
