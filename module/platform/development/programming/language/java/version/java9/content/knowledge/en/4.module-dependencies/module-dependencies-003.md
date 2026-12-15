# requires static for Compile-Time-Only Dependencies

## 1. Purpose of requires static

In the Java Platform Module System (JPMS), the **requires** directive declares a dependent module that the current module needs to read. By default, that dependency must be found at compile time and when creating the module configuration at runtime.

The **requires static** directive expresses a dependency with different requirements across stages:

- **At compile time:** the declared module must still be present on the module path so javac can resolve types and check the source code.
- **At runtime:** the module is optional. The JVM can start the current module even if the dependent module is absent from the module path.

This syntax is suitable when the source code needs to know about a type at compile time, yet the application does not need that type to execute its normal flow. Common examples are annotation libraries with CLASS-level retention, or an optional integration that the application only uses when that component is installed.

**requires static** has been part of JPMS since Java 9 and remains supported in current JDKs.

## 2. Syntax and Declaration Placement

The directive is placed inside the body of the module-info.java file:

~~~java
module com.example.application {
    requires static com.example.annotations;
}
~~~

Where:

- **requires** declares a dependency relationship between modules.
- **static** marks the dependency as mandatory at compile time but optional at runtime.
- **com.example.annotations** is the name of the module to depend on.

It can be combined with **transitive**:

~~~java
module com.example.api {
    requires static transitive com.example.annotations;
}
~~~

This combination carries two meanings:

1. The current module requires the specified module at compile time.
2. Modules that read the current module also gain transitive readability to the specified module when that module is resolved.

Modifiers of requires can be combined according to the syntax of module declarations. Each module declares only one requires directive per target module; if multiple attributes are needed, combine the modifiers in the same directive.

Every normal named module has an implicit dependency on **java.base**. You do not need to declare requires static java.base.

## 3. Comparing requires and requires static

| Directive | Mandatory at Compile Time | Mandatory at Runtime | Primary Meaning |
|---|---|---|---|
| requires M | Yes | Yes | Dependency required in both phases |
| requires static M | Yes | No | Dependency needed for compilation, may be absent at runtime |
| requires transitive M | Yes | Yes | Mandatory dependency with readability propagated to modules reading the current module |
| requires static transitive M | Yes | No | Dependency needed at compile time, optional at runtime, and transitive |

**Readability** is the right of a module to read types exported by another module. It does not equate to access to every package or every member; access still follows exports, opens, and Java access rules.

An important point: requires static does not automatically make types from the dependent module disappear from bytecode. If the program actually loads or invokes a class belonging to the optional module while that module is absent, that operation can still fail with a linkage error or class-loading error. Optionality only means JPMS does not require that module to be present in order to resolve the current module.

## 4. Lifecycle of a static Dependency

### 4.1. At Compile Time

Suppose the application module declares:

~~~java
module com.example.application {
    requires static com.example.annotations;
}
~~~

During compilation, javac must locate the com.example.annotations module on the module path or in the module source path. If it cannot be found, the compiler cannot resolve the module and will report an error.

The reason is that application source code may import and use types provided by the dependent module. The compiler needs those type definitions to verify names, data types, annotations, and method signatures.

### 4.2. At Runtime

When building the module configuration, the JVM does not require finding a module requested via requires static.

There are two scenarios:

- **The module is present on the module path:** that module can be resolved and used according to the declared module relationships.
- **The module is absent:** the current module can still be resolved if all other mandatory dependencies are valid. Runtime code must not perform operations that require loading classes from the absent module.

For example, an annotation with CLASS retention is written into class files but is not exposed via the Core Reflection API at runtime. The application can compile against the annotation module, then run without packaging the annotation module if the program does not need to read that annotation via reflection.

### 4.3. When Runtime Code Actually Needs the Optional Module

requires static does not automatically supply a fallback implementation, generate stub classes, or handle missing dependency errors. If the program invokes a class belonging to an absent module, the JVM may throw NoClassDefFoundError or a corresponding linkage error.

Therefore, code using an optional dependency must be designed to load or invoke that class only when the module has been provided. You can isolate the optional integration into a separate module or check the deployment configuration before activating the feature.

## 5. Complete Example: Compile-Time-Only Annotation

The example consists of two modules:

- **com.example.trace** provides the BuildTrace annotation.
- **com.example.app** uses this annotation and declares requires static.

The annotation is given CLASS retention. It is stored in the class file but does not need to be loaded to run the normal program.

### 5.1. Directory Structure

~~~text
src/
├── com.example.trace/
│   ├── module-info.java
│   └── com/example/trace/BuildTrace.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 5.2. Annotation Module

File src/com.example.trace/module-info.java:

~~~java
module com.example.trace {
    exports com.example.trace;
}
~~~

File src/com.example.trace/com/example/trace/BuildTrace.java:

~~~java
package com.example.trace;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
public @interface BuildTrace {
    String value();
}
~~~

This annotation is written by the compiler into class metadata. Because the retention is CLASS, the annotation is not returned by standard reflection APIs at runtime.

### 5.3. Application Module

File src/com.example.app/module-info.java:

~~~java
module com.example.app {
    requires static com.example.trace;
}
~~~

File src/com.example.app/com/example/app/Main.java:

~~~java
package com.example.app;

import com.example.trace.BuildTrace;

@BuildTrace("compiled with optional metadata")
public final class Main {
    public static void main(String[] args) {
        System.out.println("Application runs without optional module.");
    }
}
~~~

Here, the application needs BuildTrace to compile, so the com.example.trace module must be present during the javac phase. At runtime, the CLASS annotation does not need to be loaded to execute main.

### 5.4. Compiling Both Modules

Run the command from the directory containing src:

~~~bash
javac --module-source-path src -d out -m com.example.trace,com.example.app
~~~

After this command, the out directory has the structure:

~~~text
out/
├── com.example.trace/
│   ├── module-info.class
│   └── com/example/trace/BuildTrace.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

The annotation module is present in out so javac can resolve the BuildTrace type. The application's module-info.class file records the requires static relationship.

### 5.5. Running When the Annotation Module Is Present

~~~bash
java --module-path out -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
Application runs without optional module.
~~~

### 5.6. Running When the Annotation Module Is Absent

To verify that the dependency is genuinely optional at runtime, create a new module path containing only the application's output.

On Linux or macOS:

~~~bash
mkdir runtime
cp -R out/com.example.app runtime/
java --module-path runtime -m com.example.app/com.example.app.Main
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory runtime
Copy-Item -Recurse out/com.example.app runtime/
java --module-path runtime -m com.example.app/com.example.app.Main
~~~

The output is still:

~~~text
Application runs without optional module.
~~~

The com.example.trace module is not present at runtime, yet the JVM still resolves and runs com.example.app. This is the behavior provided by requires static.

The example was compiled and tested with JDK 24.0.2 in both cases: with the annotation module present and with the annotation module absent.

## 6. When Should You Use requires static?

Consider this directive in the following cases:

- **Compile-time-only annotations:** source code uses annotations so the compiler or build tools can read metadata, while the application does not need the annotations at runtime. For example, CLASS retention is sufficient.
- **Optional integrations:** a module can compile against an integration's API, while the basic execution flow does not require that integration.
- **APIs with optional dependencies:** a module exposes an API with types related to another module and wants to propagate readability at compile time via requires static transitive. Runtime conditions must be designed clearly so API consumers do not accidentally call an absent type.

Do not use requires static for modules that the application always needs to start up or handle core business logic. In that case, use regular requires so the system detects a missing dependency right at module resolution.

## 7. requires static transitive in APIs

Suppose module com.example.api exposes an API that uses types from module com.example.annotations. If modules consuming the API need to read that annotation type during compilation, you can declare:

~~~java
module com.example.api {
    requires static transitive com.example.annotations;
    exports com.example.api;
}
~~~

Meaning:

- com.example.api strictly requires com.example.annotations at compile time.
- Modules reading com.example.api are propagated readability to com.example.annotations.
- At runtime, com.example.annotations remains an optional dependency.

Do not add transitive just to make a dependency visible to all downstream modules. This modifier affects the module graph of API-consuming modules and should only be used when it is genuinely part of the API contract.

If a type from an optional module appears in public signatures, API consumers must understand that they still have to provide that module when executing operations that require that type. Compile-time readability does not guarantee the class is present at runtime.

## 8. Distinguishing from Maven and Gradle Dependency Configurations

requires static is a JPMS directive. It controls module relationships and module resolution requirements at compile time/runtime.

It does not by itself decide whether a library is packaged into the application. Downloading, packaging, or excluding dependencies is still determined by the build tool and deployment configuration.

Some configurations such as compileOnly in Gradle or corresponding dependency scopes in build tools have similar goals regarding dependency lifecycle, but they do not replace module-info.java. Both the module graph and build dependencies must be configured when a project uses JPMS.

For example, if an annotation module is needed for javac but not at runtime, the project must ensure the compiler sees the annotation module during compilation. Meanwhile, the runtime package can exclude that module when the application does not need it. Simply writing requires static does not automatically exclude the JAR from the distribution directory.

## 9. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| javac reports module not found | The dependent module is not on the module path during compilation | Add the module to the module path or module source path |
| Compiles fine, but throws NoClassDefFoundError at runtime | Code actually loaded or invoked a type from the absent optional module | Only activate code needing the dependency when the dependency is present; or switch to regular requires if the dependency is mandatory |
| Application runs, but reflection cannot find the annotation | The annotation uses RetentionPolicy.CLASS, so it is absent from runtime annotation data | If reading the annotation via reflection is required, use RetentionPolicy.RUNTIME and provide the annotation module at runtime |
| Using requires static for core libraries | The dependency is actually always required at runtime | Use requires so the JVM detects the missing module during resolution |
| Confusing requires static with compileOnly | Assuming the JPMS directive automatically excludes the JAR from deployment packages | Configure the build tool's dependency scope and packaging separately |
| Declaring unnecessary transitive | Propagating readability to all consuming modules even though the API does not need it | Only use transitive when the dependency is part of the API contract |
| Missing module when running an optional feature | The feature directly calls classes from an absent module | Separate the integration into its own module or check configuration before loading classes |

Special note on annotations: RetentionPolicy.CLASS does not remove the annotation from the class file; it simply does not expose that annotation via reflection at runtime. If a tool or framework needs to read the annotation after the application starts, the annotation module and annotation type must be present when that operation runs.

## 10. Inspecting the Module Descriptor

After compilation, you can use JDK tools to inspect the requires static declaration in module-info.class.

View module information in the output:

~~~bash
jar --describe-module --file out/com.example.app/module-info.class
~~~

To view detailed class file structure:

~~~bash
javap -v out/com.example.app/module-info.class
~~~

In the javap output, the Module attribute section may show the **ACC_STATIC_PHASE** flag on the com.example.trace dependency. This is the binary representation of the static modifier in requires. If combined with transitive, the **ACC_TRANSITIVE** flag is also recorded.

When inspecting, verify:

- The target module name matches the name declared in module-info.java.
- The dependency has the static phase flag.
- The dependency was not mistakenly declared as a regular requires.
- The runtime configuration does not contain the optional module if you intend to test the absent-module scenario.

## 11. Usage Checklist

- Identify dependencies that are genuinely required only at compile time.
- Place the dependent module on the module path when running javac.
- Declare requires static in module-info.java.
- Do not use requires static for core dependencies needed at runtime.
- Check code paths to ensure optional types are not loaded when the module is absent.
- When using annotations, choose retention matching compile-time needs vs. runtime reflection needs.
- Add transitive only when the dependency belongs to the API contract.
- Configure packaging separately in Maven, Gradle, or the build tool in use.
- Test both cases: dependency present and dependency absent at runtime.
- Use javap or jar to verify the binary descriptor after compilation.

## References

- [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html) — module declaration syntax and requires directives.
- [Java Virtual Machine Specification — The Module Attribute](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html) — how requires modifiers are represented in module-info.class.