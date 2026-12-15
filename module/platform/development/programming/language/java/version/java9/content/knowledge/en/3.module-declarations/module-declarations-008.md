# Inspecting Module Contents with the jar --describe-module Command

JPMS (Java Platform Module System) uses a module descriptor to describe a module's name, dependent modules, and exposed packages. When a library is packaged into a JAR, the compiled descriptor resides in the module-info.class file. The JDK's jar tool provides the --describe-module option to read module information directly from that JAR.

This command is useful when verifying whether a built artifact has the expected module name, requires, exports, opens, and service declarations. It also reports the automatic module name when a JAR has no explicit descriptor. Distinguish the output of inspecting a JAR from Maven or Gradle metadata: the two sources of information serve different purposes.

## 1. What does jar --describe-module do?

Basic syntax:

~~~bash
jar --describe-module --file path/to/library.jar
~~~

Options:

- --describe-module instructs jar to display the module descriptor or the automatic module name derived from the JAR.
- --file specifies the JAR file to inspect.
- Short forms -d and -f can be used, but the long forms are easier to read in scripts and documentation.

jar is a tool bundled with the JDK. Use jar from the same JDK as the build or runtime environment you are inspecting. You can confirm the versions with:

~~~bash
java --version
jar --version
~~~

The --describe-module command only reads the module structure of the artifact. It does not modify the JAR, does not rebuild the project, and does not read pom.xml or build.gradle to infer a module descriptor.

## 2. Inspecting a named module with an explicit descriptor

A modular JAR has a module-info.class file at the root directory of the archive. This file is compiled from module-info.java and contains JPMS directives.

For example, source structure of a library:

~~~text
src/
└── com.example.greeter/
    ├── module-info.java
    └── com/example/greeter/Greeting.java
~~~

Contents of module-info.java:

~~~java
module com.example.greeter {
    exports com.example.greeter;
}
~~~

Class in the exported package:

~~~java
package com.example.greeter;

public final class Greeting {
    public static String message() {
        return "Hello from JPMS";
    }
}
~~~

From the project directory, create output directories and compile the module:

~~~bash
mkdir -p out dist
javac -d out --module-source-path src -m com.example.greeter
~~~

On Windows PowerShell, you can create the two directories with the corresponding command:

~~~powershell
New-Item -ItemType Directory -Force out, dist
~~~

Package the compiled module contents into a JAR:

~~~bash
jar --create --file dist/greeter.jar -C out/com.example.greeter .
~~~

Inspect the descriptor of the newly created artifact:

~~~bash
jar --describe-module --file dist/greeter.jar
~~~

Illustrative output:

~~~text
com.example.greeter jar:file:///.../dist/greeter.jar!/module-info.class
exports com.example.greeter
requires java.base mandated
~~~

The URI path on the first line depends on the operating system and where the file is saved. The remaining lines indicate:

- com.example.greeter is the module name taken from the descriptor.
- exports com.example.greeter indicates that the module exposes this package to modules that read it.
- requires java.base mandated represents the implicit dependency on the foundational java.base module mandated by the system.

To verify that the descriptor is actually inside the archive, list the JAR contents:

~~~bash
jar --list --file dist/greeter.jar
~~~

In the listing, you should see module-info.class at the root directory alongside the compiled packages and classes. Having module-info.class in the JAR is direct evidence that the artifact contains an explicit descriptor.

## 3. Reading directives in the output

The output of --describe-module presents the directives declared by the module descriptor. Depending on the module's contents, you may see:

| Line in output | Meaning |
|---|---|
| requires module.name | Module declares a dependency and needs to read the named module |
| requires module.name transitive | Readability is propagated onward to modules depending on the current module |
| requires static module.name | Dependency required for compilation but optionally absent at runtime |
| exports package.name | Exposes the package to modules reading the current module |
| exports package.name to module.a | Exposes the package only to the listed modules |
| opens package.name | Opens the package for reflection access at runtime |
| opens package.name to module.a | Opens the package only to the specified modules |
| uses service.Type | Module declares consumption of a service |
| provides service.Type with implementation.Type | Module declares an implementation for a service |

Several additional keywords may appear after a module name or directive. For example, mandated marks dependencies required by the platform or compiler; transitive and static correspond to the identically named requires forms in module-info.java.

Do not merely see a module name in the output and conclude that every class inside can be accessed from another module. Normal API access still depends on exported packages and readability relationships. opens relates to runtime reflection and does not replace exports.

## 4. Inspecting an automatic module

A JAR without module-info.class can be recognized as an automatic module when placed on the module path. The module name is selected in the following order:

1. If the manifest has the Automatic-Module-Name attribute, that value becomes the automatic module name.
2. If that attribute is absent, the module name is derived from the JAR filename according to automatic module naming rules.

For example, a library JAR with a manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy
~~~

Suppose the JAR contains classes in package com.example.legacy without module-info.class. Inspect it with:

~~~bash
jar --describe-module --file libs/legacy-utils-2.4.jar
~~~

Illustrative output:

~~~text
No module descriptor found. Derived automatic module.

com.example.legacy automatic
requires java.base mandated
contains com.example.legacy
~~~

The lines indicate:

- There is no explicit module descriptor in the JAR.
- The JDK recognizes an automatic module.
- com.example.legacy is the module name taken from Automatic-Module-Name in the example's manifest.
- contains com.example.legacy indicates the archive contains that package.

If the manifest lacks Automatic-Module-Name, the module name is derived from the JAR filename. Derived names can change when the filename or artifact version changes. For libraries aiming to give module-path consumers a stable name, authors should declare Automatic-Module-Name explicitly.

An automatic module automatically exports and opens its packages, and can read all observable modules in the configuration. This behavior eases gradual migration, though encapsulation boundaries are not as strict as with an explicit named module.

**Note:** jar --describe-module describes the module a JAR can represent when placed on the module path. The command itself does not dictate how an application loads the JAR. If the same JAR is placed on the classpath, its classes belong to the class loader's unnamed module; the JAR does not participate in the automatic module graph in that run.

## 5. Distinguishing module descriptors from build tool metadata

These are two different layers of information, even though both can appear in the same Java project.

| Source of information | Example | Role | Does jar --describe-module read it? |
|---|---|---|---|
| JPMS module descriptor | module-info.java and module-info.class | Declares module name, requires, exports, opens, uses, and provides | Yes, when the descriptor is packaged in the JAR |
| JAR manifest | META-INF/MANIFEST.MF, Automatic-Module-Name, Main-Class, Implementation-Version | Archive metadata; Automatic-Module-Name supplies a name for an automatic module when no explicit descriptor exists | Can use Automatic-Module-Name to determine the automatic module name; do not treat the whole manifest as a module descriptor |
| Maven project metadata | pom.xml, groupId, artifactId, version, dependencies, plugin configuration | Describes artifact coordinates, dependencies, and how to build the project | No |
| Gradle build metadata | build.gradle, build.gradle.kts, dependencies, plugins, toolchain | Configures dependencies, plugins, toolchain, tasks, and build workflow | No |

### 5.1. Module descriptor

A module descriptor belongs to the JPMS model. Example:

~~~java
module com.example.app {
    requires com.example.greeter;
    exports com.example.app.api;
}
~~~

When compiled and packaged properly, module-info.class is placed at the root of the JAR. This is the information the compiler and module system use to establish readability relationships and package boundaries.

### 5.2. Maven or Gradle metadata

Maven can declare a dependency in pom.xml:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>legacy-utils</artifactId>
    <version>2.4</version>
</dependency>
~~~

Gradle can declare a similar dependency:

~~~kotlin
dependencies {
    implementation("org.example:legacy-utils:2.4")
}
~~~

These declarations help build tools resolve and place the library on the classpath or module path according to project configuration. They do not automatically replace module-info.java and do not prove that the output JAR has a JPMS descriptor.

Concepts to keep separate:

- groupId, artifactId, and version are artifact coordinates in dependency management systems; they are not necessarily JPMS module names.
- dependencies in Maven or Gradle describe build-time dependencies and their respective scopes. requires in a module descriptor describes readability relationships between JPMS modules.
- Compiler plugins, Java toolchains, and source/target or release settings control how builds run; they do not automatically generate exports or opens directives if the project declares no module descriptor.
- Automatic-Module-Name is an attribute in the JAR's manifest. It provides a stable name for an automatic module, but does not fully declare requires, exports, opens, uses, or provides like module-info.class.

Thus, a project can declare full dependencies in pom.xml or build.gradle and still produce a JAR without module-info.class. In that case, jar --describe-module reports no descriptor found and displays an automatic module if the JAR can be named under the corresponding rules.

Conversely, a JAR containing module-info.class still does not reveal the full original build configuration, such as test dependencies, Maven plugins, Gradle tasks, or how dependencies are resolved per environment.

## 6. Artifact inspection workflow after building

The following workflow can be used in CI or when inspecting an external library:

1. Verify the exact JDK in use with java --version and jar --version.
2. Run the project build to produce the final artifact. Inspect the exact JAR file the application will distribute or deploy.
3. Run jar --list --file path/to/library.jar to check the archive structure and locate module-info.class at the JAR root.
4. Run jar --describe-module --file path/to/library.jar to read the module name and directives.
5. Cross-check the module name, requires, exports, opens, uses, and provides against module-info.java in source control.
6. Check the manifest if the JAR lacks an explicit descriptor, especially Automatic-Module-Name.
7. Compare dependencies in pom.xml or build.gradle with dependencies actually declared in the module descriptor. Clarify differences in scope and intent.
8. If runtime resolution needs verification, run the application on the module path with the actual runtime configuration. --describe-module only inspects the metadata of a single JAR; it does not prove the entire application module graph will resolve successfully.

Example inspecting a module in the dist directory:

~~~bash
jar --list --file dist/greeter.jar
jar --describe-module --file dist/greeter.jar
~~~

When integrating into CI, you can archive the output of the second command as evidence for the released artifact. If the module name or directives change unexpectedly, the pipeline can alert maintainers for review before release.

## 7. Common errors and how to handle them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Error: Unable to access jarfile | Wrong path, file not yet built, or filename mismatch | Check the working directory and JAR path |
| No module descriptor found. Derived automatic module. | JAR lacks module-info.class | Determine whether an automatic module is intended; check Automatic-Module-Name |
| Displayed module name differs from expected | Name was derived from filename or manifest has a different Automatic-Module-Name | Check the manifest and JAR filename; use the module name reported in the output when configuring requires |
| pom.xml has dependency yet output lacks corresponding requires | Build dependencies and JPMS dependencies are separate declarations | Check module-info.java and how the build places dependencies on the module path |
| Project has module-info.java yet JAR lacks module-info.class | Build did not compile or package the descriptor into the final artifact | Check source sets, compiler configuration, and output JAR contents |
| Command succeeds yet application fails module resolution | Inspecting a single JAR does not guarantee remaining dependencies are present or version-compatible | Check the module path and run the application with the actual runtime configuration |

Do not treat the message No module descriptor found as an error in every case. For legacy libraries not yet modularized, an automatic module may be the expected state. What matters is identifying the module name, provided packages, and how the application actually loads the JAR.

## 8. Checklist when reading the output

- [ ] The exact built or released JAR is being inspected.
- [ ] JDK and jar tool versions have been confirmed.
- [ ] Confirmed whether the JAR has module-info.class or is an automatic module.
- [ ] Module name matches the name used in requires.
- [ ] Directives requires, exports, opens, uses, and provides match the design.
- [ ] If it is an automatic module, verified Automatic-Module-Name or the filename-derived name.
- [ ] Module descriptor is not confused with pom.xml, build.gradle, or artifact coordinates.
- [ ] Runtime configuration was checked separately when verifying the entire module graph.

## 9. References

- [Oracle JDK 26 — jar command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): syntax and options of the jar tool, including --describe-module.
- [Oracle JDK 26 — JAR File Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): JAR structure, manifest, and archive entries.
- [Dev.java — Organizing Code into Modules](https://dev.java/learn/organizing/modules/): how to organize modules and use JPMS.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): Maven metadata and dependency structure.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java build configuration in Gradle.
