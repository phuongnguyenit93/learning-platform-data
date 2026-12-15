# javac -parameters and Verifying Metadata in Class Files

## 1. Goal: preserving parameter names for Java Reflection

In Java source code, a method can declare parameters with meaningful names:

```java
public static String greet(String customerName, int retryCount) {
    return customerName + ":" + retryCount;
}
```

The names `customerName` and `retryCount` clearly show intent when reading source. However, during compilation, the JVM primarily identifies a method by its method name and a **descriptor** containing parameter types and return type. Source parameter names do not automatically become reflection data in every `.class` file.

Since Java 8, `javac` has the **`-parameters`** option to record formal parameter names into class-file metadata. When a class is compiled with this option, Java Reflection can read the names back through `Executable.getParameters()` and `Parameter.getName()`.

Example:

```java
Method method = Service.class.getDeclaredMethod(
    "greet", String.class, int.class);

for (Parameter parameter : method.getParameters()) {
    System.out.println(parameter.getName()
        + " | present=" + parameter.isNamePresent());
}
```

When name metadata is present, the output can be `customerName | present=true` and `retryCount | present=true`. When name metadata is absent, `getName()` typically returns synthesized names such as `arg0`, `arg1`, and `isNamePresent()` returns `false`.

**Core point:** `-parameters` records metadata about **formal method/constructor parameters** for reflection to use. It does not record all local variable names, does not alter JVM signatures, and does not automatically enable any logging or framework mechanism.

## 2. Why might source names be absent from the class file?

A Java declaration:

```java
public void transfer(String sourceAccount, String targetAccount,
                     long amount) {
    // ...
}
```

is compiled into a method with a name, descriptor, and bytecode. The descriptor holds parameter types in order, for instance:

```text
(Ljava/lang/String;Ljava/lang/String;J)V
```

The descriptor states that the method takes two `String`s and a `long`, and returns `void`. **The names `sourceAccount`, `targetAccount`, and `amount` are not in this descriptor.**

Parameter names can be recorded in a separate class-file attribute named **`MethodParameters`**. This is method metadata added to the class file format in Java 8. The `javac -parameters` option instructs the compiler to emit parameter name information so reflection can query it.

The structure can be pictured as:

```text
Source code
  transfer(String sourceAccount, String targetAccount, long amount)
             |                  |                    |
             +------------------+--------------------+
                                |
                         javac -parameters
                                |
                                v
Class file (.class)
  Method descriptor: (String, String, long) -> void
  MethodParameters:
    sourceAccount
    targetAccount
    amount
                                |
                                v
Java Reflection
  Parameter.getName()
  Parameter.isNamePresent()
```

Without name metadata, the JVM still invokes the method normally. The method descriptor and bytecode are sufficient for execution; the only missing piece is name info for reflection to read.

## 3. `-parameters` and the `MethodParameters` attribute

### 3.1. Compiler option

Basic syntax:

```bash
javac -parameters MyClass.java
```

The `-parameters` option tells `javac` to generate metadata for reflection on method/constructor parameters in the compiled classes. This is a Java compiler option available since Java 8 and still supported in current JDKs.

It can be combined with output directory and encoding:

```bash
javac -parameters -encoding UTF-8 -d out src/com/example/Service.java
```

Parameter names are recorded in the class files produced by this compilation. If a class was already compiled earlier without metadata, merely running the application on a newer JVM or compiling only the class that calls reflection will **not add names** to the old class file.

### 3.2. Recorded attribute

In the class file, parameter names are stored in the `MethodParameters` attribute attached to the method or constructor. The `javap -v` tool can display this attribute.

Abbreviated example:

```text
public static java.lang.String greet(java.lang.String, int);
  descriptor: (Ljava/lang/String;I)Ljava/lang/String;
  flags: ACC_PUBLIC, ACC_STATIC
  MethodParameters:
    Name
    customerName
    retryCount
```

The `MethodParameters` table lists names in the order of the executable's parameters. The class-file format also stores flags for parameters such as `final`, `synthetic`, or `mandated` where applicable; reflection provides APIs to inspect those corresponding properties.

### 3.3. Only parameter names are recorded; method names do not change

`-parameters` does not change:

- Method or constructor names.
- Parameter order and types.
- Return type.
- Overload resolution rules.
- Method execution bytecode.
- How the method is invoked from Java or other bytecode.

It adds metadata so runtime tools can observe parameter names. Thus, a class can have the exact same descriptor as an earlier build yet produce different reflection results when newly compiled with `-parameters`.

## 4. How does `MethodParameters` differ from debug information?

This is the most common source of confusion. `javac` has several options related to debug information:

- `-g`: generate debugging information.
- `-g:lines`: line number info.
- `-g:vars`: local variable info.
- `-g:source`: source file name info.
- `-g:none`: generate no debugging information.
- `-parameters`: generate parameter name metadata for reflection.

Parameter names in `MethodParameters` **differ** from variable names in `LocalVariableTable`. `LocalVariableTable` is a debug attribute mapping local variable slots to names and bytecode ranges; Java Reflection's `Parameter.isNamePresent()` does not use that local variable table as the official name source.

### 4.1. Having `-g` does not mean `isNamePresent()` will be true

A class can contain debug information without having `MethodParameters`. Depending on the compiler and build tools, `LocalVariableTable` may hold some parameter names within method scope, but that does not replace the metadata queried via the `Parameter` API.

If a framework needs parameter names via Java Reflection, compile the class declaring the method with `-parameters` rather than only enabling debug symbols.

### 4.2. `-g:none` can still preserve `MethodParameters`

The two options control two distinct sets of metadata. The command:

```bash
javac --release 8 -parameters -g:none -d out src/Service.java
```

can still emit `MethodParameters` while stripping debugging information. This is a clear verification that reflection reads names from parameter metadata rather than relying on `LocalVariableTable`.

### 4.3. When is debug information needed?

Debug symbols are useful for debuggers, stack trace mapping, profilers, and analysis tools. `-parameters` is useful for reflection, dependency injection, argument binding, and frameworks that need formal parameter names.

A project may need both:

```bash
javac -parameters -g -d out src/Service.java
```

Or need only parameter metadata without full debug symbols:

```bash
javac -parameters -g:none -d out src/Service.java
```

The choice depends on runtime/debugging requirements and the application's build policy.

## 5. Java Reflection: `Executable.getParameters()`

Since Java 8, `java.lang.reflect.Executable` is the common superclass of `Method` and `Constructor`. It provides:

```java
Parameter[] getParameters()
```

Each `Parameter` element represents a formal parameter of a method or constructor. Commonly used APIs:

| API | Meaning |
| --- | --- |
| `Executable.getParameters()` | Returns the Parameter array in declaration order |
| `Parameter.getName()` | Returns the name recorded in the class file, or a synthesized name like `arg0` |
| `Parameter.isNamePresent()` | Checks whether the name is actually recorded in metadata |
| `Parameter.getType()` | Returns the raw type of the parameter |
| `Parameter.getParameterizedType()` | Returns the generic type if present |
| `Parameter.getModifiers()` | Returns the parameter's modifiers |
| `Parameter.isImplicit()` | Checks whether the parameter is implicit/mandated |
| `Parameter.isSynthetic()` | Checks whether the parameter is synthetic |
| `Parameter.getAnnotations()` | Returns runtime-visible annotations on the parameter |

These APIs have existed since Java 8. No external library is required to read parameter names.

### 5.1. Always check `isNamePresent()` before trusting the name

```java
for (Parameter parameter : method.getParameters()) {
    if (parameter.isNamePresent()) {
        System.out.println("Declared name: " + parameter.getName());
    } else {
        System.out.println("Name metadata is absent");
    }
}
```

Do not call `getName()` alone and assume the returned value is the source name. If metadata is absent, a string like `arg0` may merely be a positional synthesized name provided by reflection.

### 5.2. Parameter names are not a key for looking up methods

`Class.getDeclaredMethod` looks up methods by method name and parameter types:

```java
Method method = Service.class.getDeclaredMethod(
    "transfer", String.class, String.class, long.class);
```

Do not pass parameter names to `getDeclaredMethod`. Parameter names can only be read **after the executable has been retrieved**.

### 5.3. Using with constructors

`Executable` includes `Constructor` as well:

```java
Constructor<?> constructor =
    User.class.getDeclaredConstructor(String.class, int.class);

for (Parameter parameter : constructor.getParameters()) {
    System.out.println(parameter.getName()
        + ": " + parameter.isNamePresent());
}
```

Constructors must also be compiled with `-parameters` for declared names to be present in metadata. Depending on the kind of class/constructor, there may be extra implicit or synthetic parameters; frameworks should check those flags instead of assuming every parameter is a directly declared business parameter.

## 6. Complete reflection example

Create the file `ParameterMetadataDemo.java`:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class ParameterMetadataDemo {
    public static String greet(String customerName, int retryCount) {
        return customerName + ":" + retryCount;
    }

    public static void main(String[] args) throws Exception {
        Method method = ParameterMetadataDemo.class.getDeclaredMethod(
            "greet", String.class, int.class);

        for (Parameter parameter : method.getParameters()) {
            System.out.println(parameter.getName()
                + " | present=" + parameter.isNamePresent());
        }
    }
}
```

The program does not depend on any framework, database, or external file. It simply reads metadata of a method in the compiled class itself.

### 6.1. Compile with `-parameters`

```bash
javac --release 8 -parameters -g:none -encoding UTF-8 \
    -d out/with-parameters ParameterMetadataDemo.java

java -cp out/with-parameters ParameterMetadataDemo
```

Result:

```text
customerName | present=true
retryCount | present=true
```

Reflection names match source names because the compiler emitted the metadata.

### 6.2. Compile without `-parameters`

```bash
javac --release 8 -g:none -encoding UTF-8 \
    -d out/without-parameters ParameterMetadataDemo.java

java -cp out/without-parameters ParameterMetadataDemo
```

Result:

```text
arg0 | present=false
arg1 | present=false
```

The method still compiles and runs normally. Only the real parameter names are absent when read by reflection from metadata.

### 6.3. Why use two output directories?

Do not compile twice into the same directory and let the later class file overwrite the earlier one. Two output directories preserve two independent artifacts for comparison:

```text
out/
  with-parameters/
    ParameterMetadataDemo.class
  without-parameters/
    ParameterMetadataDemo.class
```

When running, `-cp` selects the exact class build to inspect. This prevents false conclusions from the classpath accidentally picking up a stale class.

## 7. Direct verification with `javap -v -p`

Reflection confirms runtime behavior. `javap` confirms that metadata actually exists in the bytecode.

### 7.1. Command to inspect the class file

```bash
javap -v -p -classpath out/with-parameters ParameterMetadataDemo
```

- `-v`: displays verbose information, including attributes.
- `-p`: displays all class members, including private ones.
- `-classpath`: specifies where to locate classes.
- `ParameterMetadataDemo`: name of the class to inspect.

In the output, locate the `greet` method and section:

```text
public static java.lang.String greet(java.lang.String, int);
  descriptor: (Ljava/lang/String;I)Ljava/lang/String;
  flags: ACC_PUBLIC, ACC_STATIC
  MethodParameters:
    Name
    customerName
    retryCount
```

The names shown under `MethodParameters` are proof that the compiler emitted parameter names.

### 7.2. Inspecting the build without the flag

Run:

```bash
javap -v -p -classpath out/without-parameters ParameterMetadataDemo
```

In the build without `-parameters`, the `greet` method typically does not have `MethodParameters` containing source names. If another compiler or tool generated the class, inspect the actual output rather than assuming the attribute is always absent.

### 7.3. Checking `MethodParameters` and `LocalVariableTable` separately

For a class compiled with:

```bash
javac -parameters -g:none -d out/with-parameters ParameterMetadataDemo.java
```

`javap -v` still shows `MethodParameters`, but has no debug `LocalVariableTable` due to `-g:none`. This is a clean verification separating the two mechanisms.

If compiled with `-g:vars`, `javap -v` or `javap -l` can display local variable debug information. Do not confuse that attribute with `MethodParameters`.

### 7.4. Inspecting a class inside a JAR

You can inspect a class directly from a JAR:

```bash
javap -v -p -classpath application.jar com.example.Service
```

Make sure the JAR is the exact artifact actually deployed. If you only inspect the build directory while the final package was shaded, obfuscated, instrumented, or transformed, metadata in the final artifact may differ.

## 8. Class-file version and Java 8 compatibility

Java 8 uses class-file major version **52**. When compiling with a newer JDK using:

```bash
javac --release 8 -parameters -d out src/Service.java
```

the compiler emits Java 8-compatible bytecode while also recording parameter metadata. `javap -v` displays the major version to verify the target class file.

Distinguish:

- `-parameters`: requests recording parameter names.
- `--release 8`: restricts platform APIs and target class-file version to Java 8 when using JDK 9+.
- `-source 8`/`-target 8`: older source/target settings that do not provide full platform API checks like `--release`.
- `-g`/`-g:none`: controls debug information.

### 8.1. On JDK 8 itself there is no `--release` flag

`--release` was added in JDK 9. If running directly on JDK 8, use:

```bash
javac -parameters -encoding UTF-8 -d out src/Service.java
```

Do not pass `--release 8` when running on JDK 8 itself; the compiler will report an unrecognized option. The `-parameters` option is already available in Java 8.

### 8.2. Compiling with a newer JDK for a Java 8 runtime

You can compile with a newer JDK using `--release 8` and run the class on Java 8, provided source only uses Java 8 APIs and no bytecode transformation step alters the artifact. Verify the class major version and test on the minimum supported runtime.

## 9. Maven configuration

If the project uses Maven Compiler Plugin, enable `parameters` in plugin configuration. Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>8</release>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

`parameters` instructs the compiler to emit parameter names. `release` selects Java 8 API/bytecode when Maven runs on JDK 9 or later. Choose a Maven Compiler Plugin version that is actively maintained and matches the project's Maven/JDK setup.

If building with JDK 8, configure source/target instead of release:

```xml
<configuration>
    <source>1.8</source>
    <target>1.8</target>
    <parameters>true</parameters>
</configuration>
```

Actual configuration may reside in a parent POM or plugin management. What matters is that the configuration applies to the module containing the class needing reflection, not only the application module calling it.

### 9.1. Checking effective configuration

A property in a POM is not guaranteed to apply if a profile, parent POM, or plugin configuration overrides it. Inspect the effective POM and compile logs of the module:

```bash
mvn help:effective-pom
mvn -pl service-module -am clean package
```

Then run `javap` on classes in the module's output or JAR. Compilation succeeding does not by itself prove `MethodParameters` is present.

## 10. Gradle configuration

With Gradle Groovy DSL, you can add the compiler argument to Java compile tasks:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
```

Place the configuration in the appropriate build script so it applies to the source sets/modules requiring metadata. If only enabled on one module's `compileJava` task, other modules may still compile without parameter names.

### 10.1. Checking the actual task

Inspect the compile task of the module to verify:

```bash
./gradlew :service:clean :service:compileJava --info
```

Then locate the class under `build/classes` and run `javap -v -p`. If the project uses toolchains, annotation processors, or custom tasks, confirm the actual compiler received `-parameters`.

### 10.2. Do not rely on individual IDE settings

An IDE may compile for running/debugging with different settings than the CI build. If reflection reads names locally yet CI artifacts lack them, compare compiler arguments and class files across both build paths. Configuration must be stored in build scripts under version control for reproducibility.

## 11. Multi-module builds and library dependencies

`-parameters` must be applied to **the class declaring the method/constructor** that the runtime wants to introspect.

Example:

- `api-model.jar` contains `User(String displayName)`.
- `application.jar` uses reflection to read `User`'s constructor.

If you only compile `application.jar` with `-parameters` while `api-model.jar` was previously built without metadata, reflection still cannot retrieve `displayName` from the old class. The module containing `User` must be rebuilt and an artifact with metadata published.

### 11.1. Third-party dependencies

You cannot add parameter names to an already-compiled dependency merely by passing `-parameters` for the current project. Inspect the dependency JAR with `javap`. If missing, options depend on control over the library: upgrade to a version with metadata, request a suitable artifact from the vendor, use explicit annotations/configuration, or avoid relying on reflection names.

Do not guess names from parameter ordering if a framework requires a stable contract.

### 11.2. Check all modules with executables needing introspection

In a multi-module build, list the modules containing:

- Constructors used for binding/injection.
- Endpoint or handler methods introspected by a framework.
- DTO/record-like classes instantiated by a framework via reflection.
- Public library APIs where consumers rely on parameter names.

Enable the flag for those exact modules and verify the final artifact. There is no need to turn it on blindly for every dependency outside your control.

## 12. How can frameworks use parameter names?

When parameter names are present, frameworks can use them for reflection-based features:

- Binding query/path/request parameter names to method arguments.
- Generating constructor argument mappings.
- Naming parameters in dependency injection or expression binding.
- Displaying method info in diagnostics, tracing, or schema generation.
- Associating annotation metadata with individual parameters.

Exact behavior depends on the framework, version, annotations, and configuration. Not every framework automatically uses parameter names; many frameworks require explicit annotations or different fallbacks.

### 12.1. Parameter names can become a runtime contract

Before enabling `-parameters`, a framework may require an annotation like `@RequestParam("customerId")`. Once metadata is present, the framework might infer the name if the annotation omits the value. At that point, renaming a parameter in source can alter binding behavior even though the JVM descriptor did not change.

For public APIs, if a name acts as a contract, consider declaring it explicitly via annotations/schemas rather than relying implicitly on source names.

### 12.2. Parameter annotations are different metadata

`-parameters` does not add annotations. Parameter annotations are recorded via separate class-file attributes and depend on the annotation's retention/target. They can be read via `Parameter.getAnnotations()`; enabling names does not change retention rules.

### 12.3. Not every parameter is a business parameter

Constructors/compilers can introduce implicit, mandated, or synthetic parameters in certain language constructs. General-purpose frameworks should check `Parameter.isImplicit()`, `Parameter.isSynthetic()`, modifiers, and related metadata before treating every element as a caller-declared input.

## 13. Parameters, local variables, fields, and generic types

| Concept | Example | How to inspect |
| --- | --- | --- |
| Method parameter | `find(String customerId)` | `Executable.getParameters()` |
| Constructor parameter | `User(String displayName)` | `Constructor.getParameters()` |
| Local variable | `String normalized = ...` | Debug info/tooling; not the Parameter API |
| Field | `private String displayName;` | `Class.getDeclaredFields()` |
| Method name | `find` | `Method.getName()` |
| Parameter type | `String customerId` | `Parameter.getType()` |
| Generic parameter type | `List<String> ids` | `Parameter.getParameterizedType()` |

`-parameters` targets formal parameter names only. It does not turn local variable names into a universal reflection API, nor does it record variable values at runtime.

### 13.1. Parameter names and parameter types are separate

Even without `MethodParameters`, reflection still knows the types and count of parameters from the descriptor:

```java
for (Parameter parameter : method.getParameters()) {
    System.out.println(parameter.getType().getName());
}
```

Therefore, missing names do not mean reflection cannot look up or invoke a method. Frameworks can still operate using order, types, annotations, or explicit configuration.

### 13.2. Generic signatures are also independent

A parameter may have a generic type like `List<String>`. The Generic Signature attribute and `MethodParameters` are two different kinds of metadata. `-parameters` does not replace generic info; if a framework needs generic types, use `getParameterizedType()` and ensure the compiler preserves generic signatures as normal.

## 14. Class transformation, shading, obfuscation, and final artifacts

In a build pipeline, class files may be processed after `javac`:

- Bytecode enhancement or instrumentation.
- Shading/relocation when packaging JARs.
- Shrinking and obfuscation.
- Weaving or code generation.
- Repackaging in plugins/build tasks.

These steps may preserve, alter, or strip metadata depending on the tool and configuration. If the application relies on parameter names at runtime, inspect **the artifact after the final step**, not just the output directory right after compilation.

### 14.1. Obfuscation can change observable names

An obfuscation tool can rename program elements and their corresponding metadata. If a runtime framework relies on original parameter names, check the tool's rules for preserving metadata/names. Do not assume source names remain intact in an obfuscated build.

### 14.2. Checking the exact deployed JAR version

A solid workflow:

1. Build the artifact from the intended commit/configuration.
2. Locate the actual class inside the JAR.
3. Run `javap -v -p -classpath app.jar com.example.Service`.
4. Confirm `MethodParameters` has the required names.
5. Run reflection integration tests against that exact artifact.
6. Repeat after shrinking/obfuscation if the pipeline includes those steps.

If a local build has metadata while the production artifact lacks it, the bug lies in pipeline/artifact differences rather than in `Parameter.getName()`.

## 15. Automated checks in tests

You can add tests to prevent build configuration changes from accidentally dropping metadata:

```java
Method method = Service.class.getDeclaredMethod(
    "transfer", String.class, long.class);

Parameter[] parameters = method.getParameters();

assertTrue(parameters[0].isNamePresent());
assertEquals("sourceAccount", parameters[0].getName());

assertTrue(parameters[1].isNamePresent());
assertEquals("amount", parameters[1].getName());
```

This is a test snippet requiring a `Service` class with the corresponding method and imported JUnit/assertion framework. The test must run against artifacts/class outputs compiled with the real configuration.

### 15.1. Test the exact required names

Checking `isNamePresent()` alone may not be enough. If a framework depends on specific names, assert the `getName()` values as well. That way, if someone renames a parameter, the test clearly flags that the runtime contract changed.

### 15.2. Test the producer module

Place tests in the module declaring the parameters, or test the consumer against the published module JAR. If you only test a method in the app module while a dependency class lacks metadata, tests may fail to catch the issue in the right dependency.

### 15.3. Test the packaged artifact

If Maven/Gradle produces a JAR different from the raw class output directory, add an integration test running against the final JAR or a CI step invoking `javap` to verify. The goal is to verify exactly what gets deployed.

## 16. Common mistakes and fixes

1. **Enabling `-parameters` on the module calling reflection instead of the module declaring the method.** Metadata lives in the compiled class; enabling the flag on the caller does not add it to dependencies.
2. **Thinking `-g` is equivalent to `-parameters`.** Debug info and MethodParameters are two different metadata types.
3. **Using `Parameter.getName()` without checking `isNamePresent()`.** You may receive synthesized `arg0`; check first before trusting it.
4. **Assuming the descriptor contains parameter names.** Descriptors hold types; names reside in a separate attribute.
5. **Recompiling consumer source without rebuilding the producer library.** The dependency JAR still lacks metadata.
6. **Enabling the flag only in the IDE.** CI or production builds may use different settings; store it in build scripts.
7. **Inspecting stale class output.** Incremental builds can keep old artifacts; clean build and inspect the right classpath.
8. **Compiling both builds into the same output folder.** The second build overwrites the first; use separate folders for comparison.
9. **Confusing local variable names with parameter names.** `LocalVariableTable` is not `MethodParameters`; inspect the right attribute.
10. **Running `javap` without `-v`.** Attribute details may not appear; use `javap -v -p`.
11. **Inspecting a different JAR than the deployed one.** Verify artifact path, version, and runtime classpath.
12. **Assuming all compilers share the same option.** `-parameters` is a javac option; check documentation for other compilers.
13. **Forgetting constructor parameters.** If a framework introspects constructors, the class declaring the constructor must also have metadata.
14. **Treating parameter names as part of the JVM method descriptor.** Renaming a parameter does not change the descriptor, though it can alter reflection-based framework behavior.
15. **Using parameter names as an uncontrolled API contract.** When stability is required, consider explicit annotations/config.
16. **Forgetting obfuscators/shrinkers.** Check metadata in the final artifact and configure preservation rules as needed.
17. **Assuming every framework automatically uses parameter names.** It depends on framework version, annotations, and configuration.
18. **Treating `arg0` as a real name.** `isNamePresent()` returning false means no name metadata is present.
19. **Ignoring synthetic/implicit flags.** General frameworks must recognize compiler-generated parameters.
20. **Only checking that compilation succeeds.** Compilation does not prove the class file has MethodParameters; use javap and reflection tests.
21. **Using `--release` on JDK 8 itself.** This option was added in JDK 9; JDK 8 uses `-parameters` directly.
22. **Thinking `-parameters` records parameter values.** It only records name/flag metadata, not runtime values.
23. **Thinking having parameter names lets you look up methods by parameter name.** `getDeclaredMethod` still looks up by method name and parameter types.
24. **Forgetting to check all compile tasks.** Test sources, generated sources, or separate modules may use different compiler tasks.
25. **Relying on a single local run.** Verify CI artifacts and the corresponding production runtime.

## 17. Implementation checklist

- [ ] Identified which methods/constructors need names via reflection.
- [ ] Identified the modules/JARs containing classes that declare those executables.
- [ ] Enabled `-parameters` in the actual compiler invocation.
- [ ] If using Java 8, confirmed the compiler supports the flag; Java 8 javac includes it.
- [ ] If using a newer JDK compiling for Java 8 target, set `--release 8` as appropriate.
- [ ] Distinguished `MethodParameters` from `LocalVariableTable`.
- [ ] Used `Executable.getParameters()` and `Parameter.isNamePresent()`.
- [ ] Trusted `getName()` as a source name only when `isNamePresent()` is true.
- [ ] Verified `javap -v -p` on the actual class/JAR.
- [ ] Verified class major version if Java 8 runtime is required.
- [ ] Enabled the flag in version-controlled Maven/Gradle configuration.
- [ ] Applied to producer modules, not just consumers.
- [ ] Verified the artifact after shading, instrumentation, shrinking, or obfuscation.
- [ ] Added reflection tests for parameter names that act as contracts.
- [ ] Used explicit annotations/config if a framework/API needs stable names.
- [ ] Did not rely on parameter names for security authorization or trust boundaries.

## 18. Review questions and solutions

**1. What does `javac -parameters` do?**  
Instructs the compiler to record formal parameter name metadata in class files so Java Reflection can read them.

**2. Which attribute stores this metadata?**  
`MethodParameters`.

**3. Which Java version introduced this feature?**  
Java 8.

**4. Which reflection API returns the parameters?**  
`Executable.getParameters()`, usable with both `Method` and `Constructor`.

**5. How do you know whether parameter names actually exist in the class file?**  
Call `Parameter.isNamePresent()`; or inspect `MethodParameters` using `javap -v -p`.

**6. Without metadata, what might `getName()` return?**  
Synthesized names like `arg0`, `arg1`; `isNamePresent()` returns false.

**7. Does `-g` replace `-parameters`?**  
No. Debug attributes and MethodParameters serve different purposes.

**8. Does `-g:none` strip MethodParameters?**  
No. The two options are independent; you can compile with `-parameters -g:none` and reflection still sees the names.

**9. Does `-parameters` alter the method descriptor?**  
No. The descriptor still contains method name and parameter/return types per class-file rules; parameter names are recorded in a separate attribute.

**10. Does compiling the caller with the flag fix a dependency class?**  
No. You must recompile the class declaring the method/constructor.

**11. Which `javap` options are needed to inspect the attribute?**  
`javap -v -p`.

**12. Why use two output directories when comparing?**  
So the two class builds do not overwrite each other and can be run/inspected independently.

**13. Does `--release 8` run on JDK 8 javac?**  
No. `--release` was added in JDK 9; JDK 8 uses `javac -parameters`.

**14. Is a parameter name a JVM contract?**  
It is not part of descriptors/linkage, though it can become an observable contract for reflection-based frameworks.

**15. Does `Parameter.getType()` work when names are missing?**  
Yes. Parameter types are determined from the method descriptor, independent of names.

**16. Does `-parameters` record local variable names?**  
No. Local variable debug info is a separate mechanism.

**17. Does `MethodParameters` apply to constructors?**  
Yes. A constructor is also an `Executable` and has formal parameters.

**18. Do frameworks always automatically use parameter names?**  
No. Behavior depends on the framework, version, annotations, and configuration.

**19. If a class is obfuscated, are reflection names guaranteed to remain intact?**  
No. Check transformation settings and the final artifact.

**20. What is a reliable verification method for CI?**  
Compile per build configuration, run reflection tests, and/or inspect `MethodParameters` with `javap` on the packaged artifact.

## 19. Official documentation and tools

- [`javac` — Java SE 25 compiler command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-parameters`, `-g`, `-g:none`, `--release` options and compiler invocation.
- [`javap` — Java SE 25 disassembler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-v`, `-p` options and reading class files.
- [`java.lang.reflect.Parameter` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Parameter.html): `getName`, `isNamePresent`, modifiers, synthetic/implicit, and parameter annotations.
- [`java.lang.reflect.Executable` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Executable.html): common API of Method and Constructor, including `getParameters()`.
- [`Parameter` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/reflect/Parameter.html): confirms the reflection parameter API has existed since Java 8.
- [JVMS `4.7.24 — MethodParameters Attribute](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7.24): class-file attribute structure and parameter flags.
- [Maven Compiler Plugin — parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html#parameters): plugin configuration for generating parameter metadata.
- [Gradle JavaCompile](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.JavaCompile.html): compiler arguments for Java compile tasks.

**Final principle:** if the runtime needs to read formal parameter names, compile **the class declaring the method/constructor** with `javac -parameters`, then verify `MethodParameters` in the class file using `javap -v -p` and check `Parameter.isNamePresent()`. Debug symbols `-g` are useful for debuggers, but they do not replace this reflection metadata.
