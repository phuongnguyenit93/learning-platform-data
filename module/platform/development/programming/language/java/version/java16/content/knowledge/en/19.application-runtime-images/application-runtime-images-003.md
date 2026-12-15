# Using jdeps --print-module-deps to Generate an Initial Module List

## 1. Why Analyze Modules Before Using jlink?

When creating a runtime image with jlink, you must select the root modules that need to be present in the runtime. jlink resolves requires relationships and includes the necessary dependent modules in the image. If you omit a module that the application needs, the application might start up but fail when running a specific feature.

jdeps is a dependency analysis tool included in the JDK. The --print-module-deps option prints a comma-separated list of module names. This list can be used as an initial input for jlink's --add-modules option.

jdeps does not create a runtime image. It analyzes bytecode and reports the modules referenced through dependencies that the tool can detect. jlink is the tool that links modules and builds the runtime image.

## 2. Viewing the List of Modules Needed by an Application

For an application packaged as a JAR, you can run:

~~~powershell
jdeps --print-module-deps app.jar
~~~

Example output:

~~~text
java.base,java.logging,java.sql
~~~

This is the list of modules to consider for the runtime. java.base usually appears because most Java programs depend on fundamental platform types. java.logging and java.sql appear when bytecode references APIs belonging to those modules.

To view more readable information during analysis, use --list-deps:

~~~powershell
jdeps --list-deps app.jar
~~~

--list-deps presents module dependencies in list format. --print-module-deps is more suitable when you need a module-name string to pass along to build tools.

## 3. Analyzing Dependencies on the Classpath as Well

Applications often use third-party libraries located in a lib directory. If you analyze only the main JAR, jdeps may not inspect those libraries deeply. Specify the classpath and enable recursive analysis:

~~~powershell
jdeps --print-module-deps --recursive --class-path "lib/*" app.jar
~~~

Where:

- --class-path "lib/*" tells jdeps where to find dependent JAR libraries.
- --recursive requests continuing analysis across discovered dependencies, rather than examining only the directly specified classes.
- --print-module-deps outputs the required module names as a comma-separated string.

On Windows, multiple classpath entries are separated by semicolons. On Linux and macOS, the separator is usually a colon. The wildcard syntax lib/* is supported by Java tools for JARs inside that directory.

Note: third-party libraries on the classpath do not automatically turn into JDK modules and are not packaged by jlink simply because they appear in the analysis output. jdeps helps identify the Java platform modules referenced by the application and its dependencies; third-party JARs must still be distributed with the application using an appropriate classpath/module configuration.

## 4. Using the Output List as Module Roots for jlink

In PowerShell, you can store the analysis output in a variable and pass it to jlink:

~~~powershell
$modules = jdeps --print-module-deps --recursive --class-path "lib/*" app.jar
jlink --module-path "$env:JAVA_HOME\jmods" --add-modules $modules --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

Here:

1. jdeps analyzes the main JAR and the libraries in lib.
2. $modules receives a module-name string, such as java.base,java.logging,java.sql.
3. jlink looks up modules in the jmods directory of the JDK in use.
4. --add-modules selects the root modules; jlink resolves dependent modules in the module graph automatically.
5. --output specifies where to create the runtime image.

Before running jlink, print and inspect the value of $modules. If the output is empty or contains analysis warnings or errors, resolve the cause before using it as input. Do not silently replace an empty list with a guessed module list.

For a modular application, the application module must also be on the module path and selected as a root module. For example, if the main module is com.example.app, include the application module name in the root modules along with the required modules identified by analysis:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,java.logging,java.sql --output build\runtime
~~~

The module list in the example is illustrative. Use the actual module names from your application's module descriptor and analysis results.

## 5. Analyzing Modular Applications and Classpath Applications

The two application types need to be analyzed appropriately:

| Application | Analysis approach | What needs to go into the runtime |
| --- | --- | --- |
| JAR without a module descriptor | Analyze the JAR and classpath dependencies | Referenced Java platform modules; app and libraries are still distributed separately |
| Application with module-info.class | Analyze the module along with module path dependencies | Application module and required dependent modules |
| Application with plugins/dynamically loaded modules | Analyze static parts, then add modules from deployment config | Also dynamically loaded modules needed by the application |

For a modular application, you can specify the module to analyze and the module path:

~~~powershell
jdeps --print-module-deps --module-path mods --module com.example.app
~~~

Ensure the module path contains the application modules that the main module depends on. If using the module path for third-party libraries, verify they have valid module names and are resolved by the tool.

For classpath applications, jdeps results do not replace packaging dependent JARs. jlink only links modules; it does not turn all classpath libraries into runtime image modules.

## 6. Limitations of Static Analysis

jdeps analyzes references recognizable from bytecode. Some dependencies only appear at runtime and therefore may not be fully inferred:

- **Reflection:** classes or methods loaded using string names read from a configuration file.
- **ServiceLoader:** implementations discovered through service declarations and provider modules.
- **Plugins:** modules or JARs selected from a plugin directory when the application runs.
- **JNI:** native libraries loaded by name or path.
- **External configuration:** driver, provider, or adapter names read from configuration files or environment variables.

For these cases, add modules or dependencies based on the deployment configuration and test the actual features. When using service providers inside a runtime image, consider jlink's --bind-services option to link matching providers according to the module graph.

Do not use --ignore-missing-deps to hide unresolved dependencies and then treat the list as complete. Locate missing libraries, provide the right classpath/module path, or explicitly account for dynamically loaded dependencies.

## 7. Analyzing Internal APIs and Missing Dependencies

Beyond generating a module list, jdeps can also help detect issues affecting packaging:

~~~powershell
jdeps --missing-deps --class-path "lib/*" app.jar
~~~

This command reports dependency references that the tool could not find on the provided classpath/module path. Supply the missing dependencies before concluding the module list is complete.

To detect references to JDK internal APIs:

~~~powershell
jdeps --jdk-internals app.jar
~~~

If the application depends on internal packages such as sun.* or com.sun.* that are not supported as public APIs, find standard replacement APIs. Adding more modules to the runtime does not turn internal APIs into stable APIs.

jdeps output is analysis data, not a certification that an application is compatible with every JDK version. After replacing dependencies or APIs, re-analyze and re-test.

## 8. Handling Multi-Release JARs

A multi-release JAR can contain different versions of classes under META-INF/versions. When analyzing, select the version perspective matching the target runtime:

~~~powershell
jdeps --multi-release 16 --print-module-deps --recursive --class-path "lib/*" app.jar
~~~

The --multi-release 16 option tells jdeps to analyze the class versions appropriate for release 16 inside the multi-release JAR. If targeting a newer runtime, choose the corresponding release or use an analysis configuration matching the target JDK.

Do not default to analyzing only the base classes if the application will actually run alternative classes from META-INF/versions. Choosing the wrong perspective can produce module dependency results that do not reflect the code loaded on the intended runtime.

## 9. From jdeps Results to Testing the Runtime Image

The module list is the starting point for jlink. After creating the runtime image, check:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

Next, run the application using that runtime image and test key business flows, especially:

- Features that use third-party libraries.
- Features that load classes via reflection or plugins.
- Service providers discovered through ServiceLoader.
- Database access, logging, desktop, or other platform APIs used by the application.
- Platform-specific JNI/native library loading.

If a feature fails due to a missing module, determine the module actually required and add it to the root modules or service binding configuration. After making changes, recreate the runtime image and re-run tests.

## 10. Recommended Workflow

1. Build the application and identify the actual JARs, module path, and classpath dependencies.
2. Run jdeps --print-module-deps; use --recursive when transitive dependencies need to be analyzed.
3. Inspect the results with --list-deps and resolve missing dependencies.
4. Review dynamic loading paths, reflection, services, plugins, and JNI to add modules that cannot be inferred from bytecode.
5. Use the reviewed module list as input to jlink --add-modules.
6. Verify the runtime image with --list-modules.
7. Run the application and tests on the runtime image before packaging with jpackage.

**Remember:** jdeps --print-module-deps generates an initial list of module names from bytecode analysis; jlink uses that list of root modules to build a runtime image and resolves module dependencies automatically. jdeps results do not cover all dynamic dependencies, do not package third-party JARs, and do not replace testing on the actual runtime. Review reflection, services, plugins, JNI, and missing dependencies before releasing.
