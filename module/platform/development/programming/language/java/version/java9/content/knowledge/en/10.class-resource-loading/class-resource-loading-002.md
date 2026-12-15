# Getting the Platform Class Loader with Supported APIs

Since Java 9, applications can obtain the **platform class loader** directly through a public API:

~~~java
ClassLoader platformLoader = ClassLoader.getPlatformClassLoader();
~~~

This is the supported way to obtain the parent class loader of the system/application class loader in the standard launcher configuration. The platform class loader is responsible for loading Java platform classes that are not loaded by the bootstrap class loader. It allows custom code to clearly distinguish platform classes from application classes.

Use the abstract `ClassLoader` type and its public methods. There is no need to access internal JDK classes, reflect into implementations, or guess specific class loader names.

## 1. Position of the Platform Class Loader in the Hierarchy

In a typical Java launcher configuration, the parent-child order of built-in class loaders is:

~~~text
Bootstrap class loader
        |
        v
Platform class loader
        |
        v
System (application) class loader
        |
        v
Application-created class loaders
~~~

Each loader has its own search scope and role:

- **Bootstrap class loader** loads core platform classes, such as `java.lang.String`. In Java APIs, the bootstrap loader is represented by `null` when calling `Class.getClassLoader()` or `ClassLoader.getParent()`.
- **Platform class loader** loads Java platform classes not loaded by the bootstrap loader. For example, in the standard JDK, `java.sql.Driver` belongs to the `java.sql` module and is defined by the platform loader.
- **System class loader** is often called the application class loader. It loads application classes from the classpath and application modules according to the launcher configuration.
- **Custom class loader** is created by an application to load plugins, dynamic code, or classes from custom sources. It usually takes a parent loader to determine where to look for classes during delegation.

The platform loader is the parent of the system loader in the standard configuration. The platform loader's parent is the bootstrap loader, but `getParent()` returns `null` because the bootstrap loader is not a `ClassLoader` object that can be referenced directly.

## 2. Public API to Obtain the Platform Class Loader

The method to use:

~~~java
ClassLoader platformLoader = ClassLoader.getPlatformClassLoader();
~~~

Related methods:

| API | Meaning |
|---|---|
| `ClassLoader.getPlatformClassLoader()` | Returns the platform class loader |
| `ClassLoader.getSystemClassLoader()` | Returns the system/application class loader |
| `platformLoader.getParent()` | Returns the parent of the platform loader; in the standard configuration, this is `null` (bootstrap) |
| `systemLoader.getParent()` | Returns the parent of the system loader; in the standard configuration, this is the platform loader |
| `SomeClass.class.getClassLoader()` | Indicates the loader that defined that class; a `null` result represents the bootstrap loader |

`ClassLoader.getPlatformClassLoader()` was added in Java 9. Therefore, when compiling code that uses this API, the minimum target Java version must be Java 9. The example below uses Java 17 or later to align with current Java environments.

Do not depend on the specific implementation class of the platform loader. The JDK may change implementations across versions; the stable contract applications should rely on is the `ClassLoader` type and its published API methods.

## 3. Example: Obtaining and Inspecting Class Loaders

Create the file `PlatformLoaderDemo.java`:

~~~java
public final class PlatformLoaderDemo {

    private PlatformLoaderDemo() {
    }

    public static void main(String[] args) throws ClassNotFoundException {
        ClassLoader platform = ClassLoader.getPlatformClassLoader();
        ClassLoader system = ClassLoader.getSystemClassLoader();

        System.out.println(
                "system-parent-is-platform=" + (system.getParent() == platform)
        );

        System.out.println(
                "platform-parent-is-bootstrap=" + (platform.getParent() == null)
        );

        System.out.println(
                "String-loader-is-bootstrap=" + (String.class.getClassLoader() == null)
        );

        Class<?> driver = platform.loadClass("java.sql.Driver");

        System.out.println("Driver-module=" + driver.getModule().getName());

        System.out.println(
                "Driver-loader-is-platform=" + (driver.getClassLoader() == platform)
        );

        System.out.println(
                "Demo-loader-is-system="
                        + (PlatformLoaderDemo.class.getClassLoader() == system)
        );
    }
}
~~~

Compile and run with JDK 17 or later:

~~~powershell
javac --release 17 -d out PlatformLoaderDemo.java
java -cp out PlatformLoaderDemo
~~~

Stdout on a standard JDK:

~~~text
system-parent-is-platform=true
platform-parent-is-bootstrap=true
String-loader-is-bootstrap=true
Driver-module=java.sql
Driver-loader-is-platform=true
Demo-loader-is-system=true
~~~

Explanation of the output:

1. The system loader's parent is the platform loader.
2. The parent of the platform loader is the bootstrap loader, represented by `null`.
3. `String` is defined by the bootstrap loader.
4. `java.sql.Driver` belongs to the `java.sql` module.
5. In the tested JDK configuration, the platform loader defines `java.sql.Driver`.
6. The demo class is on the classpath, so it is defined by the system/application loader.

Loader object identity comparisons are more meaningful than printing internal implementation class names. Implementation names can vary by JDK or runtime environment.

## 4. Distinguishing the Platform Loader from the System Loader

These two loaders are not interchangeable:

~~~java
ClassLoader platform = ClassLoader.getPlatformClassLoader();
ClassLoader system = ClassLoader.getSystemClassLoader();
~~~

- Use the **platform loader** when you need to reference the Java platform class scope.
- Use the **system loader** when you need to reference the application class scope configured by the launcher.
- To load an application class from the classpath, normally use the system loader.
- To load a class belonging to a platform module, you can use the platform loader.

Example:

~~~java
Class<?> platformClass =
        ClassLoader.getPlatformClassLoader().loadClass("java.sql.Driver");

Class<?> applicationClass =
        ClassLoader.getSystemClassLoader().loadClass("com.example.app.Main");
~~~

The second call succeeds only when `com.example.app.Main` is actually present within the system loader's search scope. The class name must be the fully qualified name including the package.

Do not use the platform loader to load application business classes. The platform loader is the parent of the system loader, so it does not look downward for classes defined by the system loader.

## 5. Using the Platform Loader as a Parent for a Custom Class Loader

An application can create its own class loader and specify the platform loader as its parent:

~~~java
ClassLoader platform = ClassLoader.getPlatformClassLoader();

URLClassLoader pluginLoader = new URLClassLoader(
        pluginUrls,
        platform
);
~~~

This example uses `URLClassLoader` to load classes from plugin URLs. `pluginUrls` is an array of URLs pointing to JARs or directories containing plugin classes.

When using the platform loader as the parent:

- The plugin loader can delegate up to the platform loader to find Java platform classes.
- The plugin loader does not automatically see every class present only on the application classpath via the system loader.
- APIs shared between the application and plugins need to be arranged explicitly, such as placing them in a library/module readable by both sides or designing an appropriate common parent loader.
- You should close `URLClassLoader` when it is no longer needed to release open JAR resources.

If a plugin needs to directly use APIs provided by the application, choosing the system loader or a dedicated loader containing the shared API as the parent may be more suitable. The decision depends on the desired isolation boundary and the plugin's dependencies.

## 6. Relationship Between Class Loaders and JPMS Modules

In JPMS, a class is associated with a module and defined by a class loader. You can inspect both pieces of information:

~~~java
Class<?> type = java.sql.Driver.class;

Module module = type.getModule();
ClassLoader loader = type.getClassLoader();

System.out.println("module=" + module.getName());
System.out.println("platform-loaded="
        + (loader == ClassLoader.getPlatformClassLoader()));
~~~

Output on a standard JDK:

~~~text
module=java.sql
platform-loaded=true
~~~

Module name and class loader are two distinct attributes:

- The module name identifies the module to which the class belongs.
- The class loader identifies the loader that defined the class.
- Multiple modules can be defined by the same loader.
- A single class loader can define classes belonging to different modules depending on the runtime configuration.

Do not infer the module name from the class loader name, or infer the loader from the module name. Use `Class.getModule()` and `Class.getClassLoader()` to inspect them directly.

## 7. Troubleshooting and Notes

| Symptom | Common cause | Resolution |
|---|---|---|
| Compiler does not recognize `getPlatformClassLoader()` | Source/release target lower than Java 9 or compiler is too old | Use a JDK that supports the API and set the release target to 9 or higher |
| `loadClass` throws `ClassNotFoundException` | Class is not within the search scope of the loader in use, or the module is not provided/resolved | Identify the module/class to load and use the appropriate loader and module path |
| Platform loader cannot find an application class | The application class belongs to the system loader or a custom loader scope | Use the system loader or the loader owning the application class |
| `getParent()` returns `null` | The parent is the bootstrap loader | This is how the API represents the bootstrap loader, not an error |
| Class is loaded, but the module is not as expected | Confusing class loader with module, or picking up the class from another dependency | Check both `getClassLoader()` and `getModule()` |
| Plugin cannot see application APIs | The plugin loader has the platform loader as its parent and has no delegation path to system/application APIs | Place shared APIs in an appropriate parent or configure the plugin's dependencies explicitly |

A class may exist on the module path yet remain unresolved or outside the scope of the calling loader. When debugging, check the fully qualified class name, module configuration, and actual class loader rather than only checking whether the JAR file exists.

## 8. Usage Checklist

- Obtain the platform loader using `ClassLoader.getPlatformClassLoader()`.
- Use the API on Java 9 or later; prefer Java 17+ for examples and new applications.
- Use `ClassLoader.getSystemClassLoader()` for the launcher-configured application class scope.
- Understand that `null` from `getParent()` or `getClassLoader()` can denote the bootstrap loader.
- Do not depend on internal JDK implementation names or types.
- Do not use the platform loader to load business classes that exist only on the application classpath.
- When creating a custom loader, choose the parent based on actual dependencies and isolation boundaries.
- Inspect both the module via `getModule()` and the loader via `getClassLoader()` when diagnosing.
- Call `loadClass` with the fully qualified name and handle `ClassNotFoundException`.

`ClassLoader.getPlatformClassLoader()` is a public, direct, and stable API for obtaining the platform class loader. Combining it with `getSystemClassLoader()`, `getParent()`, `getClassLoader()`, and `getModule()` helps applications accurately determine class-loading scope in a modular Java environment without depending on internal JDK details.
