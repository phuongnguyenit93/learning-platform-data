# Configuring --add-modules for an Application's Runtime

## 1. Role of --add-modules

When creating a runtime image with `jlink` or letting `jpackage` create the bundled runtime for an application, you must determine which modules must be present in the runtime. Normally, the main module and dependencies declared via `requires` already form a sufficient module graph. However, an application may also need modules selected by configuration, loaded via reflection, or used as plugins that do not appear in static dependency relationships.

The `--add-modules` option is used to add the specified modules to the set of root modules (*root modules*) during runtime image creation. The tool links those root modules together with their transitive dependencies.

Example:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.shop --output build\runtime
~~~

This command selects `com.example.shop` as a root module. If this module declares `requires java.sql`, `jlink` automatically resolves `java.sql` and its transitive dependencies; there is no need to add `java.sql` to the list again.

`--add-modules` is not an option for adding an arbitrary JAR file to the classpath, nor does it grant access to packages or private members. It selects root modules for the runtime linking step.

## 2. When Do You Need to Add Modules Explicitly?

If the main module declares static dependencies:

~~~java
module com.example.shop.spi {
    exports com.example.shop.spi;
}
~~~

In the application's module descriptor:

~~~java
module com.example.shop {
    requires java.sql;
    requires com.example.shop.spi;
}
~~~

then when creating an image from module `com.example.shop`, `jlink` automatically resolves `java.sql` and transitive dependencies. There is no need to repeat every already-declared dependent module.

Additional modules typically need to be specified when the application uses them in ways static analysis cannot infer, for example:

- An implementation class is selected from a class name in a configuration file and loaded with `Class.forName`.
- A plugin is a named module chosen by deployment profile.
- A driver or adapter is discovered at runtime.
- The application needs an optional JDK API without having a static reference to the module containing that API.
- A module must be included in the runtime even though the main module does not declare `requires` directly or indirectly.

Example plugin module:

~~~java
module com.example.shop.plugin.csv {
    requires com.example.shop.spi;

    exports com.example.shop.plugin.csv;
}
~~~

The application reads the implementation name from configuration:

~~~properties
exporter.class=com.example.shop.plugin.csv.CsvExporter
~~~

Because the class name appears only in a configuration string, the plugin module might not be included in the static dependency set inferred by tooling. In that case, identify the actual module containing the class and add that module to the runtime roots.

## 3. Using --add-modules Directly with jlink

Suppose the main module is `com.example.shop`, and the CSV plugin is `com.example.shop.plugin.csv`. The modules have been compiled into `mods` and `plugins`.

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;plugins" --add-modules com.example.shop,com.example.shop.plugin.csv --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

Meaning:

- `--module-path` provides the JDK modules, application modules, and plugin modules.
- `--add-modules` selects the main module together with the plugin module as root modules.
- `jlink` includes the root modules and their transitive dependencies in the runtime image.
- `--output` specifies the runtime image directory.

The module list is comma-separated. Entries must be module names, not package names or class names. Module names should be confirmed from `module-info.java`, `module-info.class`, or module metadata.

If a module is not on the module path, `jlink` cannot add it. When encountering a module-not-found error, check the module name and the path containing the module before editing the list.

## 4. jpackage Uses --add-modules When Creating the Runtime Automatically

`jpackage` has its own `--add-modules` option. This list is passed to `jlink` when `jpackage` creates the runtime image.

For a modular application:

~~~powershell
jpackage --type app-image --name ShopApp --module-path "$env:JAVA_HOME\jmods;mods;plugins" --module com.example.shop/com.example.shop.Main --add-modules com.example.shop.plugin.csv --dest dist
~~~

When `--module` is specified, `jpackage` includes the main module and its transitive dependencies in the runtime. `--add-modules` adds extra root modules, such as plugins loaded from configuration.

For a non-modular application, specify the main JAR and explicitly list the JDK modules the application needs:

~~~powershell
jpackage --type app-image --name LegacyTool --input input --main-jar tool.jar --main-class com.example.tool.Main --module-path "$env:JAVA_HOME\jmods" --add-modules java.sql,java.naming --dest dist
~~~

Here `--input` points to the directory containing JARs and application resources; `--main-jar` is the JAR path relative to the input directory. `--add-modules` requests that the runtime image include `java.sql` and `java.naming`.

## 5. Distinguishing Modules Present in the Image from Modules Resolved at Runtime

These are two separate steps:

1. **Including the module in the runtime image:** `jlink --add-modules` or `jpackage --add-modules` ensures the module is present in the packaged runtime.
2. **Resolving the module into the module layer at launch:** the Java launcher uses the set of root modules to build the module configuration for that run. For an additional dynamically loaded module, you may need to pass `--add-modules` to the Java runtime itself.

Therefore, when a plugin is a named module and the application needs to load it via reflection, `jpackage`'s launcher configuration may need an extra Java option:

~~~powershell
jpackage --type app-image --name ShopApp --module-path "$env:JAVA_HOME\jmods;mods;plugins" --module com.example.shop/com.example.shop.Main --add-modules com.example.shop.plugin.csv --java-options "--add-modules=com.example.shop.plugin.csv" --dest dist
~~~

In this command:

- `--add-modules com.example.shop.plugin.csv` belongs to the runtime image creation options; it is forwarded to `jlink`.
- `--java-options "--add-modules=com.example.shop.plugin.csv"` is an option passed to the application's Java launcher; it tells the module system to resolve the plugin as a root module at runtime.

If the module is only needed for static dependencies, no separate launcher option is needed: the main module and its dependencies are already resolved through the module graph. Only add runtime `--add-modules` when a module must be resolved independently, such as a plugin looked up by configured name.

With a runtime image pre-built by `jlink`, add the module in the `jlink` step; then configure the launcher to resolve the module when needed:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;plugins" --add-modules com.example.shop,com.example.shop.plugin.csv --output build\runtime
jpackage --type app-image --name ShopApp --module-path "$env:JAVA_HOME\jmods;mods;plugins" --module com.example.shop/com.example.shop.Main --runtime-image build\runtime --java-options "--add-modules=com.example.shop.plugin.csv" --dest dist
~~~

Once `--runtime-image` is passed, `jpackage` uses the pre-created image. Finalize module selection in the `jlink` command; do not expect `jpackage --add-modules` to add modules to an existing runtime image.

## 6. --add-modules Does Not Replace requires, exports, or opens

Module options and directives serve different purposes:

| Mechanism | Purpose |
| --- | --- |
| `requires` | Declares a module dependency in a module descriptor |
| `jlink --add-modules` | Selects root modules to link into the runtime image |
| `jpackage --add-modules` | Passes additional root modules to `jlink` when `jpackage` creates the runtime itself |
| Java launcher `--add-modules` | Adds root modules to resolve when the application launches |
| `exports` | Allows other modules to access public types in the exported package |
| `opens` | Allows deep reflection into the opened package |

Including a module in the runtime image does not automatically make its packages accessible. If a framework needs to call public APIs, check readability and `exports`. If a framework needs to access private fields or constructors, open the exact package to the right module with `opens` when the design allows.

Do not use `--add-modules` to address `IllegalAccessException` or `InaccessibleObjectException`; those are access permission issues, not issues of whether the module is present in the image.

## 7. Distinguishing --add-modules from --bind-services

When an application uses SPI and `ServiceLoader`, provider modules can be selected via service binding instead of listing every provider manually, provided the module declares `uses` and providers declare `provides` appropriately.

Example application module:

~~~java
module com.example.shop {
    requires com.example.shop.spi;
    uses com.example.shop.spi.Exporter;
}
~~~

Provider module:

~~~java
module com.example.shop.exporter.csv {
    requires com.example.shop.spi;

    provides com.example.shop.spi.Exporter
            with com.example.shop.exporter.csv.CsvExporter;
}
~~~

The two mechanisms differ:

- `--add-modules` adds the root modules you explicitly specify.
- `--bind-services` instructs `jlink` to link service-provider modules and their dependencies according to the service graph.

In modern JDKs starting from JDK 25, `jpackage` no longer automatically includes service bindings in the runtime image it creates. If an application relies on providers discovered through service binding, pass `--bind-services` via `--jlink-options`:

~~~powershell
jpackage --type app-image --name ShopApp --module-path "$env:JAVA_HOME\jmods;mods;plugins" --module com.example.shop/com.example.shop.Main --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest dist
~~~

When specifying `--jlink-options` yourself, retain the default optimization options you still need. If you already created the runtime separately with `jlink`, use `jlink --bind-services` in that step and then pass the image to `jpackage --runtime-image`.

If a provider is loaded by class name from configuration and is not declared via SPI, `--bind-services` does not replace adding the specific module with `--add-modules`.

## 8. Choosing the Appropriate Module Path and Dependency Type

`jlink` only links modules observable on the module path, such as JMODs, modular JARs, or exploded modules. You cannot add an arbitrary classpath JAR to the runtime image by writing the JAR filename in `--add-modules`.

| Dependency | How to handle |
| --- | --- |
| Named module on module path | Add the module name to `--add-modules` if not pulled in through the dependency graph |
| JDK module | Use the module name, e.g., `java.sql`, `java.naming` |
| Classpath-only JAR | Package the JAR with the application and configure the classpath/launcher |
| Plugin outside the runtime image | Design a separate plugin distribution and loading mechanism; ensure module path and module layers are configured at runtime |
| Service provider declaring `provides` | Consider `--bind-services` and test `ServiceLoader` |

On Windows, module path entries are separated by semicolons (`;`); Linux and macOS typically use colons (`:`). Module names in `--add-modules` are separated by commas, not path separators.

Do not select all system modules or all modules on the module path just to dodge missing-module errors if the goal is a lean runtime. Identify the actually required modules and test the features that use them.

## 9. Verifying Packaged and Resolved Modules

After creating the runtime image, view the observable modules:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

The output helps confirm that a module such as `com.example.shop.plugin.csv` is present in the image. However, `--list-modules` does not prove that the module was resolved into the boot layer of a specific application run.

You can check the module layer inside the application:

~~~java
boolean pluginResolved = ModuleLayer.boot()
        .findModule("com.example.shop.plugin.csv")
        .isPresent();

System.out.println("Plugin resolved: " + pluginResolved);
~~~

Then run tests for the plugin loading or reflection feature itself. Check provider selection configuration, constructors, provider dependencies, and package access rights if a framework needs deep reflection.

## 10. Common Errors When Configuring --add-modules

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `Module ... not found` when running `jlink` | Module is not on module path or name is misspelled | Check module descriptor and `--module-path` |
| Runtime image lacks plugin module | Forgot to add root module, or dependency appears only in config | Check `--list-modules` output and config list |
| `ClassNotFoundException` when loading class | JAR/module missing from image or classpath | Locate where the class resides and check class loader mechanism |
| Module is in image but not found in boot layer | Module was not resolved at launch time | Add Java launcher `--add-modules` when appropriate |
| `ServiceLoader` does not find provider | Provider not in module graph or service binding not configured | Check `uses`/`provides`, module path, and `--bind-services` |
| `InaccessibleObjectException` | Package not opened for deep reflection | Review `opens` or `--add-opens` with an appropriate scope |
| Runtime image is too large | Too many root modules added | Remove unneeded modules after thorough testing |

## 11. Workflow for Selecting Root Modules

1. Identify the main module and static dependencies from `module-info.java`.
2. Analyze static dependencies with `jdeps` to produce an initial list.
3. Review configuration, reflection, plugins, and services to locate modules not statically referenced.
4. Add missed named modules to `jlink --add-modules`, or `jpackage --add-modules` when the tool creates the runtime itself.
5. If a dynamic module must be resolved at application startup, also pass Java launcher `--add-modules` via launcher configuration, such as `jpackage --java-options`.
6. If using service providers, define `uses`/`provides` clearly and configure `--bind-services` when needed.
7. Inspect modules in the runtime image, verify the module layer, and run tests on the exact package to be released.

**Remember:** `--add-modules` selects root modules for creating a runtime image; `requires` dependencies are resolved automatically. For dynamically loaded modules, also check whether the module needs to be resolved at startup and configure the launcher accordingly. `--bind-services` serves service providers, while `exports`/`opens` control access rights. Choosing the right mechanism for each goal keeps the runtime complete yet lean and easy to test.
