# Limitations of jdeps with Reflection, String Configuration, and Dynamically Generated Classes

**jdeps** is the JDK's static dependency analysis tool. It reads class files, class directories, and JARs to find dependency relationships at the package, class, or module level. It is very useful when auditing JDK internal APIs, preparing modularization, and determining modules needed for a runtime image.

However, jdeps does not execute the application and does not observe every way a class can be found at runtime. Dependencies that appear only through reflection, class names stored in configuration files, or bytecode generated in memory may not appear in the report. Therefore, the output is not a complete list of all classes an application might load.

This lesson explains the boundaries of static analysis, illustrates cases jdeps misses, and shows how to combine bytecode scanning, configuration inspection, runtime testing, and class loading monitoring to assess dependencies more reliably.

## 1. What does jdeps analyze?

jdeps reads the class files provided as input and identifies dependencies expressed in bytecode. Inputs can be:

- A `.class` file.
- A directory containing class files.
- A JAR.
- A module or artifacts specified via class path and module path.

Results are commonly used to:

- Inspect dependencies at the package or class level.
- Find references to JDK internal APIs.
- Detect missing static dependencies.
- View dependency relationships between modules.
- Generate module lists as input for jlink.

Example checking dependencies on JDK internal APIs:

~~~bash
jdeps --jdk-internals app.jar
~~~

Example viewing detailed class-level dependencies, including dependencies within the same archive:

~~~bash
jdeps -verbose:class -filter:none app.jar
~~~

Example analyzing recursively and supplying external libraries:

~~~bash
jdeps --recursive --class-path "lib/*" app.jar
~~~

These commands analyze the class files provided to jdeps and reachable via the class path or module path. They do not run the application to discover every class that will be loaded at runtime.

## 2. Why can static analysis not see every dependency?

A class file can contain explicit type references to other classes, such as field types, parameters, return values, object instantiation instructions, or method calls. These references leave traces that bytecode analysis tools can read.

However, a Java application can also select classes at runtime. Class names can come from:

- A string assembled from multiple values.
- Properties, YAML, JSON, or XML files.
- Databases or environment variables.
- Plugin or service provider lists.
- A custom class loader.
- A framework using reflection or method handles.
- Bytecode generated in memory from runtime data.

In those cases, the application's class file may contain only calls to general APIs like `Class.forName`, `ClassLoader.loadClass`, or `MethodHandles.Lookup.findClass`. The target class name does not necessarily appear as a class reference in bytecode.

jdeps does not execute these calls, does not read and interpret all application configuration files, and cannot predict values that external systems will supply at runtime.

Oracle explicitly notes that jdeps is a static analysis tool and may not provide a complete list of dependencies. For example, if code uses reflection to call a JDK internal API, jdeps does not warn about that dependency. See [Oracle's migration guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html) and [JDK 16 jdeps documentation](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html).

## 3. Limitations with reflection and Class.forName

Reflection allows an application to look up classes, constructors, fields, or methods while the program is running. This is a valid technique and continues to be used in modern frameworks, serializers, dependency injection containers, and plugin systems.

Example:

~~~java
String implementationName =
    System.getProperty("codec.implementation");

Class<?> implementationClass =
    Class.forName(implementationName);

Object implementation =
    implementationClass.getDeclaredConstructor().newInstance();
~~~

The bytecode of this snippet has direct dependencies on APIs such as:

- `java.lang.System`.
- `java.lang.Class`.
- `java.lang.reflect.Constructor`.

However, the class loaded depends on the value of property `codec.implementation`. If configuration contains the name `com.example.codec.FastCodec`, jdeps cannot infer that `FastCodec` will definitely be loaded solely from the generic `Class.forName` call.

Even when the class name is written directly as a string literal:

~~~java
Class<?> type =
    Class.forName("com.example.codec.FastCodec");
~~~

this name is still string data. It should not be treated as equivalent to a static class reference like:

~~~java
Class<?> type = com.example.codec.FastCodec.class;
~~~

The class literal form creates an explicit class reference in bytecode. The string form requires runtime interpretation of the class name, and thus does not give jdeps the same dependency trace.

### Reflection into JDK internal APIs

This limitation is especially important when auditing JDK encapsulation:

~~~java
Class<?> type =
    Class.forName("sun.someinternal.InternalType");
~~~

The following command is very useful for finding static references to JDK internal APIs:

~~~bash
jdeps --jdk-internals app.jar
~~~

However, if the internal class name appears only in a string and is used via reflection, the output may not warn. Therefore, a report with no internal dependencies does not prove the application does not access internal APIs via reflection. This limitation is also stated in [Oracle's migration guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html).

## 4. Reflection can fail even when jdeps reports no errors

The fact that jdeps finds no dependencies does not mean the runtime will definitely permit access.

Starting in JDK 17, strong encapsulation of the JDK is enforced more strictly. Reflective accesses to non-public members of JDK APIs may fail with `InaccessibleObjectException` if the package is not appropriately open. Deliberate package-opening mechanisms still exist, but they must be viewed as clearly scoped configuration decisions rather than proof that dependencies have been fully analyzed. See [the migration guide on strong encapsulation](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html).

Example:

~~~java
Field field = SomeJdkType.class.getDeclaredField("internalState");
field.setAccessible(true);
~~~

jdeps can see the static reference to `SomeJdkType` if the class appears directly in bytecode. However, accessing a private field via reflection is a different behavior; a class-level dependency report does not confirm that `setAccessible` will be permitted at runtime.

If both the class and member are looked up via strings, neither the target class nor the target member may be represented as a static dependency.

When upgrading the JDK, run integration tests on the exact target runtime to uncover encapsulation errors. Do not use jdeps results as a substitute for testing module access permissions.

## 5. Limitations with class names in string configuration

Many applications do not hardcode implementation names in source code. Instead, configuration selects implementations by environment or feature.

Example configuration file:

~~~yaml
codec:
  implementation: com.example.codec.FastCodec
~~~

Code reading configuration:

~~~java
String className = configuration.get("codec.implementation");
Class<?> type = Class.forName(className);
Object codec = type.getDeclaredConstructor().newInstance();
~~~

jdeps can find dependencies on the configuration library and reflection API, but cannot automatically know that a string in YAML is a class name that must be packaged with the application.

Similar configuration sources include:

| Source | Example Value Containing Class Name | Why Easily Missed |
| --- | --- | --- |
| Properties | codec.class=com.example.FastCodec | Class name is text content |
| YAML | implementation: com.example.FastCodec | Not a class reference in bytecode |
| JSON | {"handler":"com.example.JsonHandler"} | Value is only interpreted at runtime |
| XML | class="com.example.XmlHandler" | Class name resides in a resource |
| Environment variable | APP_PLUGIN=com.example.NativePlugin | Value can differ across environments |
| Database | Adapter name stored in config table | Dependency is absent from scanned artifacts |
| Script or expression | Class name constructed from runtime input | Target name may not exist before execution |

If an application supports multiple configuration profiles, a single bytecode scan cannot identify all implementations selected across every profile. You must inventory deployment configurations and test possible selections.

## 6. ServiceLoader and plugin providers

`ServiceLoader` is the standard API for discovering implementations of a service at runtime. The application only references the service interface; providers can be implemented and packaged separately.

Example:

~~~java
ServiceLoader<CodecProvider> providers =
    ServiceLoader.load(CodecProvider.class);

for (CodecProvider provider : providers) {
    provider.register();
}
~~~

The application's class files show dependencies on `CodecProvider` and `ServiceLoader`. However, actual providers may be discovered from different artifacts.

On the class path, providers can be declared via a resource:

~~~text
META-INF/services/com.example.CodecProvider
~~~

The file contents may list:

~~~text
com.example.codec.FastCodecProvider
com.example.codec.LegacyFormatProvider
~~~

Provider names reside in a resource and do not necessarily appear as class references in the application's bytecode. `ServiceLoader` reads provider-configuration files and loads providers lazily when needed. Details are described in the [ServiceLoader API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html).

For named modules, the module descriptor can declare:

~~~java
module com.example.codec.fast {
    requires com.example.codec.api;

    provides com.example.CodecProvider
        with com.example.codec.fast.FastCodecProvider;
}
~~~

The service-consuming application declares:

~~~java
module com.example.application {
    requires com.example.codec.api;

    uses com.example.CodecProvider;
}
~~~

The `uses` and `provides` directives are module metadata and must be managed alongside module descriptors. Even so, when inventorying providers, still inspect the module path, class path, and actual deployment resources. Do not infer that scanning only the application JAR covers every provider that can be loaded at runtime. See [ServiceLoader API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html).

## 7. Dynamically generated classes at runtime

Some frameworks create new classes at runtime using bytecode generation. Common examples:

- Dynamic proxies.
- Bytecode enhancement for ORM entities.
- Proxies for dependency injection or interception.
- Classes generated by Byte Buddy, ASM, or similar frameworks.
- Hidden classes defined from bytecode in memory.

Example creating a dynamic proxy:

~~~java
Object proxy = Proxy.newProxyInstance(
    serviceInterface.getClassLoader(),
    new Class<?>[] { serviceInterface },
    invocationHandler
);
~~~

jdeps can see dependencies on the Proxy API and `serviceInterface` if the interface is statically referenced. However, the proxy class generated when calling `newProxyInstance` does not necessarily exist in a JAR or class file directory at scan time.

Similarly, a framework can read metadata from a class, generate a subclass or adapter, and define bytecode in the JVM. jdeps sees dependencies on the framework and class references already inside the artifact; it cannot analyze a class created only later on the heap.

### Build-time generated classes vs runtime generated classes

Distinguish two cases:

| Class Type | Can be analyzed by jdeps? | Condition |
| --- | --- | --- |
| Class generated by annotation processor at build time | Yes | `.class` file has been compiled and resides in scanned directory/JAR |
| Class generated by framework and written to disk | Possibly | Generated artifact must be included in analysis input |
| Proxy class existing only in memory | Not via initial artifact scan | Class does not yet exist in static inputs |
| Hidden class defined from runtime bytecode | Not via initial artifact scan | No corresponding class file in scanned artifacts |
| Plugin JAR loaded from external directory | Possibly | That plugin JAR must also be scanned |

If a framework has a mode to dump generated classes to a directory, you can use jdeps to scan that directory after running tests. This is useful for analyzing classes generated during test scenarios; it still does not cover classes that can only be generated under other configurations or runtime branches.

## 8. Other dependencies outside the scope of bytecode analysis

Reflection, string configuration, and generated classes are not the only cases requiring attention.

jdeps analyzes class file dependencies. Consequently, certain information cannot be inferred solely from bytecode:

- Native libraries loaded via `System.load` or `System.loadLibrary`.
- Configuration file names or resources accessed only by string names.
- Classes loaded from plugin directories outside the main artifact.
- Dependencies fetched from a database, remote registry, or network.
- Classes created only when a specific feature flag or profile is enabled.
- Runtime module access, filesystem, or security policy conditions.

These cases require additional tooling and testing. jdeps is not a runtime tracer, not an all-resource scanner, and not a deployment configuration verifier.

## 9. jdeps options that can narrow the report scope

Even static dependencies can be missing from a report if the input scope or filters are off.

| Option | Effect | Interpretation Risk |
| --- | --- | --- |
| **-apionly** | Analyzes only dependencies from public/protected API signatures | May omit dependencies in private implementations |
| **--class-path** | Specifies where to find external classes | Missing libraries here can make results incomplete or report unresolved |
| **--module-path** | Specifies the module path | Excludes modules/plugins located elsewhere |
| **--no-recursive** | Does not traverse transitive dependencies | Sees only direct dependency layers in the chosen scope |
| **-include** | Limits analyzed classes by pattern | Excluded classes will not appear in the report |
| **-filter** | Filters dependencies by pattern | May hide dependency edges that need review |
| **--multi-release** | Selects class version in multi-release JAR | Picking the wrong target may analyze the wrong implementation |
| **--ignore-missing-deps** | Ignores missing dependencies | May mask issues that need attention |

These options are useful when answering a specific question. However, when auditing the entire application, record the exact inputs, class path, module path, multi-release version, and filters used. Do not mistake a filtered report for the full dependency graph.

## 10. Well-scoped static scanning workflow

A basic workflow to audit an application's dependencies:

### Step 1: Identify artifacts to be deployed

Collect:

- Application JAR or built class directories.
- All runtime libraries.
- Plugin JARs distributed with the application.
- Module path if the application uses named modules.
- Multi-release JARs and target Java version.
- Module descriptor files and service provider resources.

Do not scan only one JAR if the application actually runs with multiple libraries or plugins.

### Step 2: Find JDK internal APIs

~~~bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
~~~

Results help find static class references to internal APIs within the specified inputs and class path. Reflection and string configuration must still be audited separately.

### Step 3: Find class-level dependencies

~~~bash
jdeps -verbose:class -filter:none --recursive --class-path "lib/*" app.jar
~~~

Use the output to understand class-level relationships and detect dependencies inside implementations. For large projects, you can export DOT to inspect the graph:

~~~bash
jdeps --dot-output dependency-graph --recursive --class-path "lib/*" app.jar
~~~

### Step 4: Check missing dependencies

~~~bash
jdeps --missing-deps --class-path "lib/*" app.jar
~~~

This checks static dependencies that jdeps cannot resolve within the supplied scope. It does not detect class names that exist only in configuration or reflection.

### Step 5: Identify modules needed for a runtime image

~~~bash
jdeps --print-module-deps --recursive --class-path "lib/*" app.jar
~~~

The module list can serve as input to jlink. Before creating a minimal image, you must add modules that are required yet only referenced dynamically, such as plugin modules selected from configuration.

These options and outputs are described in the [JDK 16 jdeps documentation](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html) and [JDK 26 jdeps documentation](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html).

## 11. Auditing class names in resources and configurations

After scanning bytecode, inspect places containing class names or module names as data.

Checklist to audit:

- `META-INF/services` in all JARs.
- `application.properties` and profile-specific configuration files.
- YAML, JSON, XML.
- Scripts or expressions executed by the application.
- Environment variables and JVM arguments.
- Plugin directories and manifests.
- Framework, ORM, serializer, and dependency injection configuration files.
- Databases or registries storing implementation names.

You can search for application package names in resources using text search tools or inventory scripts. However, string searching only assists auditing; class names can be built from pieces, encoded, or fetched from external sources, so finding every one cannot be guaranteed.

For plugin systems, maintain a list of supported providers and verify each provider is present in deployable artifacts. If configuration allows loading arbitrary plugins, design distribution and dependency checking separately for those plugins.

## 12. Runtime checks to supplement what jdeps does not see

After static scanning, run the application on the target JDK with critical configuration profiles. Testing should exercise:

- Every supported plugin or provider.
- Every profile capable of selecting different implementations.
- Code paths using reflection.
- Features creating proxies or generated classes.
- Processing flows depending on modules or native libraries.
- Actual deployment configurations.

You can enable unified logging to observe class loading in a test environment:

~~~bash
java -Xlog:class+load=info -jar app.jar
~~~

Logs show classes loaded by the JVM during that run and their class sources where provided by the runtime. This provides supplemental data to cross-check against scanned class file lists.

However, runtime logs only report classes loaded in the executed scenario. An unselected plugin, a rare branch, or another profile may still not appear. Therefore, run sufficient test scenarios and record the profiles/configurations used.

## 13. Do not use standalone jdeps results to decide jlink

**jlink** creates a custom runtime image from JDK modules and their module dependencies. jdeps can generate a module list via **--print-module-deps**, but that list is based on static dependencies in the analyzed artifacts.

Example:

~~~bash
jdeps --print-module-deps --recursive --class-path "lib/*" app.jar
~~~

Suppose the output is:

~~~text
java.base,java.logging,java.sql
~~~

This list may fit execution paths represented in bytecode. However, if the application loads JDBC providers, serializers, or plugins via reflection and configuration, modules required by those providers may not appear in static results. jdeps documentation describes this output as a list of module dependencies inferred from analyzing artifact dependencies, usable as input to jlink.

Before creating a minimal runtime image:

1. Scan all class files and runtime libraries.
2. Inventory providers and plugins across module path, class path, and resources.
3. Check class names configured or loaded via reflection.
4. Determine which JDK modules those plugins require.
5. Add required modules to the jlink list.
6. Run integration tests on the newly created image itself, not just on the full JDK.

If the application supports plugins installed after packaging the image, determine clearly which runtime modules are allowed to be extended and test that workflow. Do not assume an image containing only jdeps results will run every plugin that might be configured later. Refer to [jdeps command reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html) and [jlink command reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html).

## 14. Checklist for assessing dependency report completeness

| Question | If Unconfirmed |
| --- | --- |
| Were all JARs and class directories in runtime scanned? | Dependencies from external libraries may be missed |
| Do class path and module path match the deployment environment? | jdeps may not resolve dependencies accurately |
| Was the right version selected for multi-release JARs? | Wrong class variant may be analyzed |
| Were reflection and Class.forName checked? | Target classes may not appear in the graph |
| Were class names in properties, YAML, JSON, XML checked? | Dependencies from configuration may be missed |
| Were META-INF/services and module provides checked? | Providers may remain uninventoried |
| Were plugins loaded from external directories checked? | Plugin artifacts may fall outside scan scope |
| Were classes generated at runtime considered? | Generated classes may not exist in static inputs |
| Were native libraries checked? | Native dependencies are not fully represented by class graphs |
| Were critical profiles and plugins executed? | Dynamic class-loading paths may remain untriggered |
| Was the custom runtime image tested? | Module list may be incomplete |

## 15. Conclusion

jdeps is an essential static dependency analysis tool in the JDK encapsulation workflow. It reads class files, directories, and JARs to detect class/package/module dependencies, find static references to JDK internal APIs, and assist generating module lists for jlink.

The tool's limitations lie in dependencies determined only at runtime: reflection with string class names, class names in configuration files or resources, dynamically discovered providers, and bytecode generated in memory. Oracle also warns that static analysis may be incomplete and jdeps cannot warn about certain cases calling internal APIs via reflection.

Combine jdeps scanning with resource/configuration inventory, plugin audits, testing on the target JDK, and monitoring class loading across representative scenarios. Only use results after verifying dynamic dependencies to decide which modules to keep in a custom runtime image. This approach helps avoid packaging missing modules or overlooking dependencies that appear only in one deployment profile.

## References

- [The jdeps Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html)
- [The jdeps Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Preparing for Migration — Run jdeps on Your Code, Java SE 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
- [ServiceLoader — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [JDK Migration Guide — Strong Encapsulation in the JDK](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [The jlink Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
