# Limitations of Automatic Modules When Building a Runtime with jlink

## 1. What Is an Automatic Module?

JPMS (Java Platform Module System) was introduced in Java 9. To support migrating traditional JAR libraries to modules, Java allows placing a JAR without a module descriptor onto the module path. The JAR is then treated as an *automatic module*.

An automatic module has the following characteristics:

- The JAR does not have a valid `module-info.class`.
- If the manifest has the `Automatic-Module-Name` attribute, that value is used as the module name.
- Without that attribute, the module name is derived from the JAR filename.
- When running in the module system, an automatic module is handled specially: it reads all observable modules and its packages are treated as exported/open.

Automatic modules allow a modularized application to depend on legacy libraries during migration. This remains a JPMS compatibility mechanism. However, it has an important limitation when creating a runtime image with `jlink`.

## 2. Distinguishing Classpath, Automatic Module, and Explicit Module

The same JAR without a module descriptor is handled differently depending on where it is placed:

| How the JAR is placed | How Java treats the JAR | Can it serve as a module root for `jlink`? |
| --- | --- | --- |
| On the classpath | Belongs to the unnamed module | No |
| On the module path, without `module-info.class` | Automatic module | No |
| On the module path, with a valid module descriptor | Explicit named module | Yes |

Example:

~~~powershell
# Inspect how Java identifies a JAR
jar --describe-module --file lib\legacy-json.jar
~~~

If the JAR has no module descriptor, the output typically indicates that no module descriptor was found and shows the derived automatic module name. If the JAR has an explicit module descriptor, the command displays the module name along with declarations such as `requires`, `exports`, `opens`, `uses`, or `provides`.

A JAR with `Automatic-Module-Name` is still an automatic module if it lacks `module-info.class`. That attribute only keeps the module name stable when the JAR is placed on the module path; it does not turn the JAR into an explicit module.

## 3. Why Does jlink Not Link Automatic Modules?

`jlink` creates a runtime image from linkable modules, consisting of:

- JDK modules provided as JMODs.
- Modular JARs with explicit module descriptors.
- Exploded modules with a valid module structure.

An automatic module has no explicit module descriptor fully describing dependencies, exported packages, and service contracts in the way `jlink` needs when linking an image. Therefore, automatic modules are not supported as inputs in the module graph used to create a runtime image.

When `jlink`'s module path contains an automatic module belonging to the graph to be linked, the command can fail with an error like:

~~~text
Error: automatic module cannot be used with jlink: legacy.json
~~~

For example, the application has the module descriptor:

~~~java
module com.example.app {
    requires legacy.json;
}
~~~

If `legacy-json.jar` is just a plain JAR recognized as automatic module `legacy.json`, the application can run on a full JDK with an appropriate module path. But when using `jlink` to link the application module along with that dependency, linking fails.

This is a limitation of the runtime image creation step, not evidence that automatic modules cannot run in the Java module system.

## 4. Automatic-Module-Name Does Not Overcome This Limitation

A library can declare a stable module name in its manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacyjson
~~~

Then the application module can write:

~~~java
module com.example.app {
    requires com.example.legacyjson;
}
~~~

This is useful to avoid having the module name change when the JAR filename changes. However, if the JAR still has no module descriptor, Java still treats it as an automatic module. `jlink` still cannot link that module.

Do not attempt to fix the error merely by adding or changing `Automatic-Module-Name`. To use a dependency as input to `jlink`, you need an explicit module with a real module descriptor.

## 5. How to Identify the Dependency Blocking jlink

When `jlink` reports an automatic module, identify which JAR produces that module and inspect all transitive dependencies.

**Step 1 — inspect the descriptor of each JAR on the module path:**

~~~powershell
jar --describe-module --file lib\legacy-json.jar
jar --describe-module --file lib\legacy-http.jar
~~~

**Step 2 — analyze static dependencies:**

~~~powershell
jdeps --list-deps --module-path "mods;lib" --module com.example.app
~~~

`jdeps` helps inspect modules referenced through bytecode and the module path. The results should be cross-checked against reflection, plugin, and service configurations because dependencies selected by string name may not appear in static analysis.

**Step 3 — check transitive dependencies as well.** An explicit module library might `requires` another automatic module. Even if the main module has a valid descriptor, `jlink` still cannot link if the required module graph contains an automatic module.

Make a list for each dependency:

| Library | Module kind | Action |
| --- | --- | --- |
| Library with `module-info.class` | Explicit module | Verify dependencies and continue using with `jlink` |
| JAR without descriptor, with `Automatic-Module-Name` | Automatic module | Upgrade, modularize, or keep on classpath |
| JAR without descriptor and without stable name | Automatic module, name derived from filename | Identify exact version, then upgrade or modularize |
| JAR placed on classpath | Unnamed module | Package as a classpath dependency; do not add to module roots |

## 6. Preferred Solution: Use a Library Version with an Explicit Module

If the library vendor has released a modular version, upgrade the dependency to a version containing `module-info.class`. Some libraries provide the module descriptor directly in the JAR; others use a multi-release JAR with the module descriptor in the appropriate versioned directory.

After upgrading:

1. Check the descriptor with `jar --describe-module`.
2. Inspect the new dependencies with `jdeps`.
3. Update `requires` in the application module if the module name changed.
4. Check API packages, services, and reflection permissions.
5. Re-run `jlink` and test the runtime image.

A multi-release JAR can contain `module-info.class` under `META-INF/versions/9` or an appropriate version directory. Therefore, do not simply look in the root directory with a ZIP tool and conclude the JAR is non-modular; use `jar --describe-module` to see how the JDK identifies it.

## 7. If You Own the Library Source, Create an Explicit Module Descriptor

If you control the library, you can add `module-info.java` and rebuild it as a modular JAR:

~~~java
module com.example.legacyjson {
    requires java.logging;

    exports com.example.legacyjson.api;
}
~~~

The descriptor must accurately reflect the design:

- `requires` declares the modules the library needs to read.
- `exports` exposes only the API packages needed by other modules to compile and call.
- `opens` is used only when a framework needs deep reflection into a package.
- `uses` and `provides` describe service contracts and providers if the library uses SPI.

After rebuilding the JAR, confirm the module descriptor was packaged:

~~~powershell
jar --describe-module --file build\legacy-json-modular.jar
~~~

The output must show an explicit module descriptor rather than a message stating no descriptor was found and deriving an automatic module.

Do not create a descriptor solely to silence `jlink` errors. If `requires`, `exports`, or services are missing, the application may compile yet fail at runtime. If packages are exported too broadly or the whole module is opened, encapsulation boundaries are weakened. Design the descriptor based on actual APIs and dependencies.

## 8. Using jdeps --generate-module-info as a Starting Point

For legacy libraries with many packages, `jdeps` can generate a draft module descriptor:

~~~powershell
jdeps --generate-module-info generated lib\legacy-json.jar
~~~

The tool analyzes the JAR and generates a `module-info.java` file in the output directory. This is only a draft to assist migration:

- Review the suggested dependencies.
- Confirm which packages actually need `exports`.
- Add or adjust `opens` for frameworks using reflection when needed.
- Verify service interfaces and providers.
- Handle other dependencies that remain automatic modules.
- Compile the descriptor into the JAR and re-verify with `jar --describe-module`.

`jdeps --generate-module-info` does not automatically convert the JAR into an explicit module and does not resolve all compatibility issues. It also does not replace integration testing after modularization.

## 9. If Dependencies Cannot Be Modularized, Switch to Classpath Packaging

A practical option is to deploy the application as a classpath application if the application architecture allows it. When a JAR resides on the classpath, it belongs to the unnamed module; it does not become an automatic module on the module path. `jlink` can create a runtime from only the required JDK modules, while `jpackage` packages the application JAR and classpath libraries.

Example input directory:

~~~text
input/
  app.jar
  legacy-json.jar
  legacy-http.jar
~~~

Create a runtime containing the required JDK modules:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods" --add-modules java.base,java.logging,java.net.http --output build\runtime
~~~

Package the classpath application with the runtime:

~~~powershell
jpackage --type app-image --name LegacyApp --input input --main-jar app.jar --main-class com.example.app.Main --runtime-image build\runtime --dest dist
~~~

In this approach:

- The JARs in the `input` directory are included in the application image.
- `jpackage` creates a launcher for `app.jar` and by default builds the classpath from the JARs in the input directory.
- `legacy-json.jar` and `legacy-http.jar` run on the classpath, not as automatic modules.
- The runtime image contains only the JDK modules selected with `jlink`.

The JDK module list in the example is illustrative. Use `jdeps` to analyze actual platform dependencies and test dynamic loading features.

If an application JAR contains `module-info.class` yet is launched with `--main-jar`, that descriptor is not used to create a named module; the classes run in the unnamed module on the classpath.

Important note: you cannot simply move a single dependency from the module path to the classpath while keeping the application as an explicit module if that module still declares `requires` for that dependency. A named module does not read the unnamed module in the usual way. Switching to classpath packaging may require changing how the application itself is launched and structured as modules.

## 10. If You Must Keep Both Modular Application and Automatic Module

Automatic modules can still be resolved when running on a full JDK. For example, the modularized application `com.example.app` can be run with the automatic module JAR on the module path:

~~~powershell
java --module-path "mods;lib\legacy-json.jar" --module com.example.app/com.example.app.Main
~~~

This is suitable when you need to maintain the current module graph and accept distributing a standard Java runtime with the full module system (such as the runtime accompanying a JDK release) in accordance with deployment policy. The Java launcher can resolve automatic modules; the limitation appears when attempting to link that module into a runtime image with `jlink`.

If a minimal runtime image created by `jlink` is a mandatory requirement, dependencies in the module graph must be converted to explicit modules or replaced with modular versions. Simply passing a pre-built runtime image to `jpackage` does not turn an automatic module into an explicit module.

## 11. Approaches That Do Not Solve the Problem

- **Only adding `Automatic-Module-Name`:** the module name becomes more stable, but the JAR remains an automatic module.
- **Only adding the name to `--add-modules`:** this option selects root modules; it does not create a module descriptor or turn an automatic module into an explicit module.
- **Changing module path order:** does not change the module kind.
- **Using `--bind-services`:** this option links service provider modules; it does not convert an automatic module into an explicit module.
- **Using `--ignore-missing-deps`:** does not resolve the automatic module limitation and can hide unanalyzed dependencies.
- **Putting the JAR on the classpath while keeping `requires`:** the application's module descriptor still demands a named module, whereas a JAR on the classpath belongs to the unnamed module.

Choose one of the controllable paths: upgrade the dependency, create an explicit module descriptor, switch the entire application to classpath if appropriate, or keep a full runtime and avoid using `jlink` on a module graph containing automatic modules.

## 12. Decision Workflow

| Situation | Approach |
| --- | --- |
| Dependency already has an explicit module | Use the module path and continue building the runtime with `jlink` |
| Dependency has a newer modularized release | Upgrade and verify compatibility |
| You control the library source code | Add a descriptor, rebuild, and test |
| Legacy library cannot be modularized, app can run on classpath | Package as a classpath application with a custom JDK runtime |
| Application must keep a module graph containing automatic modules | Run with a full runtime; do not link that graph with `jlink` |

**Remember:** Automatic modules are a compatibility bridge when placing legacy JARs on the module path, but `jlink` links only explicit modules, JMODs, and exploded modules. `Automatic-Module-Name` does not turn a JAR into an explicit module. Prefer modularized dependencies, or create tested descriptors; if not possible, consider classpath packaging or a full runtime suited to how the application is deployed.

## Official References

- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [JAR File Specification — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html)
- [ModuleFinder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [The jdeps Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Packaging Overview — JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
