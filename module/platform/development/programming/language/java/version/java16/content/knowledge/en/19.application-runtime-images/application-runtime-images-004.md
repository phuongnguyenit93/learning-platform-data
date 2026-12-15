# Adding Modules Loaded via Reflection That Static Analysis Misses

## 1. Why Can jdeps Miss Modules?

`jdeps` analyzes bytecode to find class and module references recorded by the compiler. The output of `jdeps --print-module-deps` is a useful starting point for selecting modules for `jlink`, but it does not reflect every dependency determined at runtime.

A common case is reflection. An application may read a class name from a configuration file and load the class using `Class.forName`:

~~~java
class DriverLoader {
    static Object create(String className)
            throws ReflectiveOperationException {
        Class<?> driverType = Class.forName(className);
        return driverType.getDeclaredConstructor().newInstance();
    }
}
~~~

If `className` has the value `"com.example.driver.impl.Driver"`, the class name exists as a string. This is not a regular type reference such as `new Driver()` or `Driver.class`, so you cannot rely on static dependency analysis to ensure the module containing that class is included in the runtime image.

If the module is not resolved and included in the runtime image, the reflection call can fail at runtime with `ClassNotFoundException` or a related linkage error. The application may start normally and fail only when a user selects the feature that requires that driver.

## 2. Documenting Reflection Dependencies from Configuration and Execution Paths

Before creating the runtime image, compile a list of dynamically loaded classes and modules. Sources of information typically reside in:

- Application configuration files containing implementation, driver, or adapter names.
- Environment variables and startup arguments that select providers.
- Frameworks that use annotations, class names, or conventions to locate implementations.
- Plugin directories and runtime class/module loading mechanisms.
- Business branches invoked only in production environments or for specific data types.

For example, an application has the configuration:

~~~properties
storage.driver=com.example.storage.jdbc.JdbcStorageDriver
document.converter=com.example.document.PdfConverter
~~~

Create a mapping table between class names and the modules containing them:

| Loaded class name | Containing module | Reason needed |
| --- | --- | --- |
| `com.example.storage.jdbc.JdbcStorageDriver` | `com.example.storage.jdbc` | Configured as storage driver |
| `com.example.document.PdfConverter` | `com.example.document.pdf` | Selected as converter |

Module names must be taken from the actual module descriptor or dependency metadata. Do not infer a module name simply by stripping the class portion from the package name.

If multiple configurations can select different implementations, the runtime must contain every module that could be chosen in that environment, or plugins must be distributed and loaded via a separate, tested mechanism.

## 3. Adding Modules Explicitly with jlink --add-modules

Suppose the application is module `com.example.app`, and the implementation loaded via reflection resides in module `com.example.storage.jdbc`. Both modules have been compiled or packaged as explicit modules in the `mods` and `lib-mods` directories.

You can create a runtime image with both modules as root modules:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;lib-mods" --add-modules com.example.app,com.example.storage.jdbc --output build\runtime
~~~

In this command:

- `--module-path` provides the JDK modules and the application/dependency modules.
- `--add-modules` requests including the listed modules in the runtime's root modules set.
- `jlink` continues resolving module dependencies declared with `requires`.
- `--output` specifies the runtime image directory.

If the reflection-loaded implementation additionally needs `java.sql`, `java.naming`, or another JDK module not detected by static analysis, add those modules to the list after verifying them from code, configuration, and tests:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;lib-mods" --add-modules com.example.app,com.example.storage.jdbc,java.sql,java.naming --output build\runtime
~~~

The list above is illustrative. Add only modules the application actually needs. Selecting root modules helps `jlink` retain dynamically loaded modules and their module dependencies; it does not automatically add non-module classpath JARs.

## 4. Difference Between a Module Being in the Image and Reflection Access Rights

Including a module in the runtime image only answers whether **the module is present to be loaded**. It does not automatically grant all access rights to packages and members inside that module.

Distinguish three concepts:

- **Present in the runtime:** the module is resolved and included in the runtime image; it may require adding a root module with `--add-modules`.
- **Readability and exports:** code in one module needs permission to read another module; packages containing public APIs must be exported appropriately.
- **Deep reflection:** if a framework needs to access non-public members or private state, the target package must be opened (`opens`) to the module performing reflection.

For example, the module containing the driver can declare:

~~~java
module com.example.storage.jdbc {
    exports com.example.storage.jdbc;
    opens com.example.storage.internal to com.example.framework;
}
~~~

`exports` allows other modules to use public types in the API package according to module rules. `opens` allows deep reflection from the specified module into the internal package.

Do not open an entire module just to work around a single reflection error. Open only the exact package and the exact module that needs access. If a framework only calls the public constructor of a public class in an already exported package, you do not need to open the package just because that operation uses reflection.

## 5. Declaring Dependencies When the Module Is Known

If the application always needs a dependency module and can declare the module relationship directly, use `requires` in `module-info.java`:

~~~java
module com.example.app {
    requires com.example.storage.api;
}
~~~

`requires` expresses the module relationship that the application needs to read. If a specific implementation is chosen via configuration and has no static reference, the module containing the implementation may still need to be added as a root module when creating the runtime image:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;lib-mods" --add-modules com.example.app,com.example.storage.jdbc --output build\runtime
~~~

If a dependency is optional depending on configuration, document which modules are deployed in each profile. Do not add a mandatory `requires` for a provider that is absent in some distributions if the application design permits the provider to be absent.

Another option is using SPI with `ServiceLoader` when the problem is selecting an implementation by service contract. With modularization, declaring `uses` and `provides` lets the module system represent service dependencies more clearly; when creating the runtime image, you can consider `jlink --bind-services`. Even then, providers must still be present on the module path and must be tested at runtime.

## 6. When the Dependency Is a JAR on the Classpath

Not every library loaded via reflection is a named module that can be linked with `jlink`.

| Dependency type | How to handle |
| --- | --- |
| Explicit named module | Place the module on the module path and add it to `--add-modules` if only dynamically loaded |
| Classpath JAR without module descriptor | Distribute the JAR with the application and configure the classpath/launcher; do not add that JAR as a root module for `jlink` |
| Automatic module | Do not use as input for runtime image linking with `jlink`; consider converting to an explicit module or keeping as an app dependency with appropriate packaging |
| Plugin loaded from an external directory | Distribute the plugin separately and define the module/class loader along with plugin dependencies |

`jlink` links modules; it does not combine arbitrary classpath JARs into a runtime module. `jpackage` can package JARs and application resources, but classpath dependencies must still be included in the application image and the launcher must be able to locate them.

If a dependency JAR has `Automatic-Module-Name` or an automatically derived module name, that does not turn it into an explicit module suitable for linking with `jlink`. Check the module kind before adding it to the tool's module path.

## 7. When jpackage Creates the Runtime Automatically

If `--runtime-image` is not passed, `jpackage` can invoke `jlink` to create the runtime during packaging. For dependency modules loaded only via reflection, add those modules to `jpackage`'s runtime configuration using `--add-modules`:

~~~powershell
jpackage --type app-image --name StorageApp --module-path mods --module com.example.app/com.example.app.Main --add-modules com.example.storage.jdbc,java.sql --dest dist
~~~

If you have already created a separate runtime with `jlink`, pass that runtime image:

~~~powershell
jpackage --type app-image --name StorageApp --module-path mods --module com.example.app/com.example.app.Main --runtime-image build\runtime --dest dist
~~~

In the second case, the reflection-loaded module must be included in the runtime image during the `jlink` step. `jpackage` uses the provided image and does not modify the module list inside that image.

## 8. Verifying Modules and Reflection Permissions After Image Creation

After creating the runtime image, verify that the module was included:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

Look for the module to be loaded, such as `com.example.storage.jdbc`. If the module is not in the list, review the module path and the `--add-modules` list.

Then run the exact reflection path the application uses:

~~~java
String configuredClass = "com.example.storage.jdbc.JdbcStorageDriver";
Object driver = Class.forName(configuredClass)
        .getDeclaredConstructor()
        .newInstance();
~~~

Verify each step individually:

1. The module is in the runtime image and the class can be found.
2. The constructor is found and can be invoked.
3. The package is exported/opened at the right level if the operation needs corresponding access rights.
4. Dependencies used by the constructor or initializer are also present.
5. The production configuration selects the same implementation as in tests.

Common errors have distinct meanings:

| Error | What to check |
| --- | --- |
| `ClassNotFoundException` | Class name, containing module/JAR, module path, classpath, and module roots |
| `NoClassDefFoundError` | Whether dependencies of the loaded class are missing or incompatible |
| `NoSuchMethodException` | Whether the requested constructor or method exists with the exact signature |
| `IllegalAccessException` | Whether the class/member is public and the package is exported appropriately |
| `InaccessibleObjectException` | Whether the framework needs deep reflection; whether the package is opened to the right module |
| `ExceptionInInitializerError` | Whether the implementation's static initializer fails or lacks a dependency |

Do not try to solve every error by adding modules. Access errors require fixing exports/opens; classpath errors require adding JARs; initialization errors require fixing the implementation or its dependencies.

## 9. Using Tests to Catch Missed Reflection Modules

A test suite that exercises only the main code path may miss missing dynamic dependencies. Write tests for each configuration option:

- Each driver, converter, or adapter that can be selected.
- Each deployment profile and relevant environment variable.
- Constructors and initialization methods of implementations.
- Member access via reflection performed by frameworks.
- Cases where an optional module or plugin is not installed.
- Running the application image on a clean machine without relying on a JDK or libraries accidentally present on the build machine.

Run these tests using the runtime image produced by `jlink`, not only using a full JDK on a development machine. A full JDK usually has more modules than a minimal image and can mask missing modules.

## 10. Implementation Workflow

1. Run `jdeps --print-module-deps` to obtain the module list from static dependencies.
2. Find class/module names loaded from configuration, reflection, plugins, or runtime selection.
3. Identify the actual module containing each implementation; check whether the dependency is an explicit module or a classpath JAR.
4. Add missed named modules to `jlink --add-modules`; include classpath JARs in the application package via the classpath mechanism.
5. Check `exports` and `opens` separately if reflection needs access to non-public APIs or members.
6. Create the runtime image, confirm with `--list-modules`, and run dynamic configuration tests.
7. Only after tests on the runtime image pass, package with `jpackage`.

**Remember:** Static analysis cannot reliably infer every class name taken from configuration or reflection strings. List dynamically loaded implementations, determine the actual modules, and add named modules with `jlink --add-modules`. Including a module in the image is different from granting `exports`/`opens` permissions; classpath JARs must also be packaged separately. Always test reflection paths on the exact runtime image to be released.
