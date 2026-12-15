# Do Not Assume the System Class Loader Is a URLClassLoader

In Java, the **system class loader** is the class loader used to load application classes according to the JVM's launch configuration. It can be obtained via:

~~~java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
~~~

You should not cast the result to URLClassLoader or call URLClassLoader-specific methods such as getURLs(). The API only guarantees that the returned object is a ClassLoader; the concrete implementation type depends on the JVM, Java version, and launch configuration.

Since Java 9, the JDK's built-in class loader implementation changed alongside JPMS. On modern JDKs, the default application/system loader is typically an internal JDK implementation, not a URLClassLoader. Applications should use the general ClassLoader API, or create their own URLClassLoader when they genuinely need to load classes from an application-managed set of URLs.

## 1. What Is the System Class Loader?

The JVM uses class loaders to find, load, and define classes. Common loaders in a modern Java environment include:

| Class loader | Role |
|---|---|
| Bootstrap class loader | Loads Java's core platform classes. It is implemented at the JVM level and may be represented as null when querying a parent. |
| Platform class loader | Loads platform classes not belonging to the bootstrap loader; obtainable via ClassLoader.getPlatformClassLoader() since Java 9. |
| System / application class loader | Loads application classes according to the launch configuration, classpath, and modules assigned to this loader. Obtained via ClassLoader.getSystemClassLoader(). |
| Custom class loader | A loader created by an application or framework to load classes according to custom rules. |

The names above describe roles and class-loading relationships. You should not infer that a role must correspond to a specific implementation class.

### 1.1. The System Class Loader Is Not Contracted to Be a URLClassLoader

URLClassLoader is a specific ClassLoader implementation. It can load classes and resources from an array of URLs, such as class directories or JARs.

In older JDKs, the default application class loader used to be implemented with URLClassLoader. Since Java 9, the JDK uses built-in class loader implementations to support the module system. The implementation class name is an internal detail, not a contract that applications are allowed to rely on.

Additionally, the system class loader can be customized via the java.system.class.loader launch property. Therefore, even if a specific environment returns a URLClassLoader, it cannot be treated as a general guarantee across all JVMs.

The following code is unsafe:

~~~java
URLClassLoader loader =
        (URLClassLoader) ClassLoader.getSystemClassLoader();
~~~

If the system loader is not a URLClassLoader, the cast can throw ClassCastException. Even if the cast succeeds in one environment, using getURLs() to infer the entire classpath still fails to reflect the module path, custom loaders, nested JARs, or other class-loading sources.

**Rule:** use the ClassLoader type for general class-loading operations; only use URLClassLoader when the application itself created or received an instance of that type under an explicit contract.

## 2. Using the ClassLoader API Instead of Implementation Details

### 2.1. Obtaining the System Class Loader

~~~java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
~~~

Keep the variable typed as ClassLoader. You do not need to know the underlying implementation class to call standard APIs.

If you need the platform loader on Java 9 or later:

~~~java
ClassLoader platformLoader = ClassLoader.getPlatformClassLoader();
~~~

The platform loader and system loader serve different purposes. Do not substitute one for the other arbitrarily: applications typically use the system loader for application classes; the platform loader serves platform classes separated from the bootstrap loader.

### 2.2. Loading Classes

Use loadClass when you have the fully qualified class name:

~~~java
ClassLoader loader = ClassLoader.getSystemClassLoader();
Class<?> type = loader.loadClass("com.example.app.Main");
~~~

Or use Class.forName when you want to specify the loader and control class initialization:

~~~java
Class<?> type = Class.forName(
        "com.example.app.Main",
        false,
        ClassLoader.getSystemClassLoader()
);
~~~

The false argument requests not initializing the class immediately upon this call. Class initialization typically includes running static initializers and occurs when the class is used according to JVM rules.

loadClass and Class.forName can throw ClassNotFoundException if the loader cannot find the class. Linking or initialization errors may arise later if the class is missing dependencies or encounters an error during initialization.

### 2.3. Finding Resources

If the goal is to read a configuration file or resource on the classpath, use the resource APIs rather than retrieving URLs from URLClassLoader:

~~~java
ClassLoader loader = ClassLoader.getSystemClassLoader();

URL config = loader.getResource("config/app.properties");

if (config == null) {
    throw new IllegalStateException("Cannot find config/app.properties");
}

try (InputStream input = config.openStream()) {
    Properties properties = new Properties();
    properties.load(input);
}
~~~

A more complete example:

~~~java
import java.io.InputStream;
import java.net.URL;
import java.util.Properties;

public class ResourceExample {
    public static void main(String[] args) throws Exception {
        ClassLoader loader = ClassLoader.getSystemClassLoader();
        URL resource = loader.getResource("config/app.properties");

        if (resource == null) {
            throw new IllegalStateException("Resource not found");
        }

        Properties properties = new Properties();
        try (InputStream input = resource.openStream()) {
            properties.load(input);
        }

        System.out.println(properties.getProperty("app.name"));
    }
}
~~~

If a resource belongs to a specific class, SomeClass.class.getResource(...) or SomeClass.class.getResourceAsStream(...) is often more convenient because lookup is tied to that class and its corresponding path rules.

### 2.4. Finding All Resources with the Same Name

Use getResources when multiple resources may share the same name, for example when multiple JARs provide a configuration file:

~~~java
Enumeration<URL> resources =
        ClassLoader.getSystemClassLoader()
                .getResources("META-INF/services/com.example.spi.Plugin");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
~~~

getResource returns the first matching resource according to the loader's search order; getResources lets you iterate over the discovered resources.

In a JPMS environment, resources belonging to named modules are also subject to module encapsulation rules. Do not assume every resource in an internal package of a module is visible to every other module. Export or open packages appropriately as needed and use the proper APIs/modules.

## 3. When Should You Create a URLClassLoader?

If an application needs to load a plugin from a JAR at a user-configured path, it can create its own URLClassLoader.

Example:

~~~java
Path pluginJar = Path.of("plugins", "greeting-plugin.jar");
URL[] urls = { pluginJar.toUri().toURL() };

try (URLClassLoader pluginLoader = new URLClassLoader(
        urls,
        ClassLoader.getSystemClassLoader()
)) {
    Class<?> pluginClass = Class.forName(
            "com.example.plugin.GreetingPlugin",
            true,
            pluginLoader
    );

    Object plugin = pluginClass.getDeclaredConstructor().newInstance();
}
~~~

Here, the application explicitly creates a URLClassLoader with specific URLs. Using the URLClassLoader type is valid because that object was instantiated with its constructor; no assumption is made about the type of the system class loader.

### 3.1. Parent Delegation

The constructor accepting a parent specifies the parent loader. Under the standard delegation model, the loader queries the parent before searching for the class itself. If the parent has already loaded a class with the same name, the plugin loader can receive that class from the parent.

Example:

~~~java
URLClassLoader pluginLoader = new URLClassLoader(
        urls,
        ClassLoader.getSystemClassLoader()
);
~~~

This approach allows the plugin to use application APIs already present on the system classpath. If you need to isolate plugins or share a separate API, you must carefully design the parent and class identity boundaries. Two classes with the same name defined by two different class loaders are still two distinct types to the JVM.

### 3.2. Closing a URLClassLoader

URLClassLoader implements Closeable. When you no longer need to load classes or resources from the loader's URLs, close it, preferably with try-with-resources:

~~~java
try (URLClassLoader loader = new URLClassLoader(urls, parent)) {
    Class<?> plugin = loader.loadClass("com.example.plugin.GreetingPlugin");
}
~~~

Closing the loader releases resources such as open JAR files and prevents the loader from continuing to load new classes/resources from those URLs. Already loaded classes are not automatically unloaded immediately upon calling close(). Unloading also depends on whether the loader can be garbage-collected and no longer has retaining references.

Do not close the JVM-managed system class loader. An application should only close loaders that it created and owns under its lifecycle contract.

## 4. Complete Example: Loading a Plugin from a JAR with URLClassLoader

This example consists of two parts:

- The main application runs on the classpath and accepts the plugin JAR path as a command-line argument.
- The plugin is compiled into a separate JAR, not present on the main application's classpath.
- The application creates a separate URLClassLoader to load the plugin.

### 4.1. Directory Structure

~~~text
project/
├── app-src/
│   └── com/example/app/Main.java
├── plugin-src/
│   └── com/example/plugin/GreetingPlugin.java
├── app-out/
├── plugin-classes/
└── plugins/
    └── greeting-plugin.jar
~~~

### 4.2. Plugin Code

File plugin-src/com/example/plugin/GreetingPlugin.java:

~~~java
package com.example.plugin;

public final class GreetingPlugin {
    public GreetingPlugin() {
    }

    public String greet(String name) {
        return "Hello, " + name + " from plugin!";
    }
}
~~~

### 4.3. Application Loading the Plugin

File app-src/com/example/app/Main.java:

~~~java
package com.example.app;

import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class Main {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: Main <plugin-jar>"
            );
        }

        ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
        System.out.println("System loader available: " + (systemLoader != null));

        Path pluginPath = Path.of(args[0]).toAbsolutePath();
        URL[] pluginUrls = { pluginPath.toUri().toURL() };

        try (URLClassLoader pluginLoader =
                     new URLClassLoader(pluginUrls, systemLoader)) {

            Class<?> pluginType = Class.forName(
                    "com.example.plugin.GreetingPlugin",
                    true,
                    pluginLoader
            );

            Object plugin = pluginType.getDeclaredConstructor().newInstance();
            Method greet = pluginType.getMethod("greet", String.class);

            Object result = greet.invoke(plugin, "Ada");
            System.out.println(result);
        }
    }
}
~~~

The example uses reflection so the main application needs no compile-time dependency on GreetingPlugin. In larger systems, a shared SPI/interface is usually easier to maintain and more type-safe; the plugin implements the interface and the application casts to the shared interface.

### 4.4. Compiling and Packaging

From the project directory, create the output directories:

~~~bash
mkdir -p app-out plugin-classes plugins
~~~

Compile the main application:

~~~bash
javac -d app-out app-src/com/example/app/Main.java
~~~

Compile the plugin separately:

~~~bash
javac -d plugin-classes plugin-src/com/example/plugin/GreetingPlugin.java
~~~

Package the plugin into a JAR:

~~~bash
jar --create --file plugins/greeting-plugin.jar -C plugin-classes .
~~~

### 4.5. Running the Application

On Windows PowerShell:

~~~powershell
java -cp app-out com.example.app.Main plugins/greeting-plugin.jar
~~~

On Linux or macOS:

~~~bash
java -cp app-out com.example.app.Main plugins/greeting-plugin.jar
~~~

Stdout output:

~~~text
System loader available: true
Hello, Ada from plugin!
~~~

The application places only app-out on the classpath. The plugin JAR is opened by a separate URLClassLoader, so the application does not need to add the plugin JAR to the system classpath.

The line System loader available: true only confirms that the system loader is present. The example does not print or rely on a specific implementation name, because class loader names and types can change across JVMs.

## 5. Distinguishing ClassLoader, URLClassLoader, and Module Path

| Tool/API | When to use | What not to assume |
|---|---|---|
| ClassLoader | Loading classes, finding resources, accessing parent and loader via standard APIs | Does not have a getURLs() method |
| ClassLoader.getSystemClassLoader() | Obtaining the JVM-configured system loader | Not guaranteed to be a URLClassLoader |
| URLClassLoader | Creating your own loader to load classes/resources from one or more URLs | Not a way to retrieve the entire JVM classpath |
| ClassLoader.getPlatformClassLoader() | Obtaining the platform loader on Java 9+ | Not a replacement for the system loader for all applications |
| ModuleLayer | Working with module configurations and layers at runtime | Do not assume all modules are loaded by the same loader |

Classpath and module path are also two different configurations. URLClassLoader is not a general-purpose tool for listing or managing the module path. For JPMS modules, use the module system and APIs such as ModuleLayer when working with module layers.

Example of getting the loader associated with a module in the boot layer:

~~~java
ClassLoader moduleLoader =
        ModuleLayer.boot().findLoader("com.example.app");
~~~

The module name must exist in the layer; otherwise, the API may throw IllegalArgumentException. Modules within the same layer also do not necessarily each have a separate loader.

## 6. How to Inspect the Classpath If Needed?

Do not cast the system loader to URLClassLoader and call getURLs() to infer the classpath. If you only need to inspect the classpath value passed via the JVM configuration, you can read the system property:

~~~java
String configuredClasspath =
        System.getProperty("java.class.path");
System.out.println(configuredClasspath);
~~~

This value is the process's configured classpath string, not a complete list of every source that every class loader can use. It does not represent the module path, custom loaders, dynamically loaded plugin JARs, or all possible resource sources.

If the goal is to find a resource, use getResource or getResources. If the goal is to load a plugin, explicitly manage the plugin's URL list and create a separate loader. If the goal is to inspect modules, use the corresponding JPMS tools and APIs.

## 7. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| ClassCastException when casting system loader to URLClassLoader | The system loader implementation is not a URLClassLoader | Keep the ClassLoader type; do not cast to an implementation |
| getURLs() not found on ClassLoader | getURLs() exists only on URLClassLoader | Use the ClassLoader API or manage URLs yourself if creating your own loader |
| ClassNotFoundException when loading plugin | Plugin JAR is not in the loader's URLs, wrong class name, or wrong path | Check URLs, JAR contents, and fully qualified class name |
| NoClassDefFoundError after finding plugin class | Plugin is missing a runtime dependency or dependency is not visible to the loader | Add the required dependency and design parent/child loaders clearly |
| Resource returns null | Wrong resource path or resource is outside the loader's search scope | Check the path relative to the classpath/module root and use getResources if multiple results are needed |
| Plugin cannot be cast to an interface expected by the application | The API interface was loaded by two different loaders or the plugin does not implement the right interface | Place shared APIs in the parent loader and use the same class identity |
| JAR is locked or file cannot be released | Application-created URLClassLoader has not been closed | Use try-with-resources or close the loader when the plugin lifecycle ends |
| JAR file changed on disk, but old class is still used | Already loaded classes are not automatically replaced when the JAR changes on disk | Create a new loader for the new plugin version and manage the old loader's lifecycle |

## 8. Best Practices

- Use ClassLoader as the general reference type for the system loader.
- Do not cast the system loader to URLClassLoader.
- Do not rely on internal JDK implementation class names.
- Use getResource/getResources for resources and loadClass/Class.forName for classes.
- Create a dedicated URLClassLoader when you need to load plugins from specific URLs.
- Choose an appropriate parent loader to control shared APIs.
- Close application-created URLClassLoaders when finished.
- Do not close the JVM-managed system loader.
- Do not confuse classpath with module path; use JPMS APIs when working with module layers.
- Test across all JDKs and launch configurations that the application supports.

## 9. References

- [Java SE 26 API — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): system loader, platform loader, loading classes, and finding resources.
- [Java SE 26 API — URLClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLClassLoader.html): creating and closing a loader that loads classes from URLs.
- [Java SE 26 API — ModuleLayer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html): module layers and loaders associated with modules.
- [Java SE 26 — java command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): classpath, module path, and JVM configuration properties.
- [Dev.java — Class Loaders](https://dev.java/learn/jvm/tools/core/class-loaders/): overview of class loading in Java.
