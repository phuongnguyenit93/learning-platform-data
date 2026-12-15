# Testing Parameter Metadata on Actual Built Artifacts in Java

**Parameter metadata** is information about method/constructor parameters stored in bytecode or queried via reflection. Writing proper parameter names in Java source **does not guarantee** that after building, packaging, optimizing, or publishing, consumers can actually retrieve those names from `.class` or `.jar` files.

Therefore, reliable testing cannot stop at inspecting source code or running an example in an IDE. You must **compile into an artifact**, apply the right compiler flags, **inspect the class file**, **run reflection against the exact distributed artifact**, and verify the contracts that frameworks or libraries actually require.

Three layers of information to distinguish:

1. **Parameter names**: `account`, `limit`, ... saved by compiler options such as `javac -parameters`, and exposed via `Parameter.getName()` and `isNamePresent()`.
2. **Parameter types, count, and signatures**: `String`, `int`, generic parameter types, varargs, etc., determined by method signatures/descriptors and related class-file attributes. **`-parameters` is not required for `getParameterTypes()` to report basic types.**
3. **Annotations on parameter declarations vs. type uses**: for example, `@ParamTag` on a parameter and `@TypeUseTag` on the `String` type. Whether reflection can read them depends on **placement, retention, and class-file metadata**; this is independent of parameter name availability.

This lesson belongs to **Parameter Metadata** in Java 8. `-parameters`, `java.lang.reflect.Parameter`, `MethodParameters`, and type-use annotations have existed since Java 8 and still apply in modern Java. The standalone example uses **JDK 17+**, running with **two separate JARs** to test both the properly configured path and the misconfigured path.

## 1. Defining "Actual Artifact" and Testing Objectives

In a Java project, an "artifact" may be:

- Compiled `.class` files.
- JARs produced by Maven, Gradle, or the `jar` tool.
- JAR/WAR archives processed by shading, relocation, bytecode weaving, instrumentation, obfuscation, or other packaging tools.
- Module/library outputs published to a repository and loaded by another application via a class loader.

**The right place to test is the output consumed by the application or ready for release**, not just the output of an initial compile step. If your pipeline transforms bytecode, re-verify after that transformation step.

### Example Test Contract

Consider the method:

~~~java
public static String normalize(
        @ParamTag("account") @ClassOnly("build")
        @TypeUseTag String account,
        @ParamTag("limit") int limit) {
    // ...
}
~~~

Tests must verify:

- **Exactly 2 parameters**, in the order `String` then `int`.
- When built with `-parameters`, `isNamePresent() == true` and the names are `account` and `limit`.
- When built without `-parameters`, for this fixture `isNamePresent() == false`; `getName()` returns synthesized names `arg0`, `arg1`.
- `@ParamTag` with `RUNTIME` retention must be readable on each corresponding parameter in **both builds**.
- `@ClassOnly` with `CLASS` retention must not appear via standard Java reflection, even though its attribute is stored in the class file.
- `@TypeUseTag` on the `String` type must be read via **`getAnnotatedParameterTypes()`**, not confused with a declaration annotation.
- The method executes with correct behavior, and failing assertions must fail the run.

The testing policy must catch **lost metadata** even when the business behavior of `normalize` stays correct. A program returning correct business output does not prove reflection metadata survived.

## 2. Where Are Parameter Names Stored?

Since Java 8, `javac -parameters` instructs the compiler to emit parameter name metadata for reflection:

~~~bash
javac --release 17 -encoding UTF-8 -parameters ArtifactParameterDemo.java
~~~

This flag writes formal parameter names of methods and constructors into the **`MethodParameters` attribute** in the class file per the JVM specification.

Corresponding Java reflection calls:

~~~java
Method method = ArtifactParameterDemo.class
        .getDeclaredMethod("normalize", String.class, int.class);

Parameter[] params = method.getParameters();
System.out.println(params[0].getName());
System.out.println(params[0].isNamePresent());
~~~

This is an illustrative snippet inside a method handling `NoSuchMethodException`, with `import java.lang.reflect.*;` and the corresponding class available. `getDeclaredMethod` must select **the exact method and parameter type list**, rather than selecting by parameter names.

### How Does `getName()` Differ from `isNamePresent()`?

| Class-File State | `isNamePresent()` | `getName()` |
| --- | --- | --- |
| Appropriate parameter names present in `MethodParameters` | `true` | Name from the class file, e.g., `account` |
| Names absent from class file (regular fixture compiled without `-parameters`) | `false` | Synthesized name like `argN`, e.g., `arg0` |

**Always check `isNamePresent()` if your contract genuinely requires original names.** Checking `getName()` alone is insufficient: `arg0` looks like a name, yet here it is a fallback rather than your authored source name.

`arg0`, `arg1` commonly appear when building without `-parameters`, but do not assume every compiler-generated parameter in every constructor follows that simple pattern. `Parameter` also exposes `isImplicit()`, `isSynthetic()`, `getModifiers()`, and `isVarArgs()`; some compiler-generated constructs follow special rules.

### `MethodParameters` vs. `LocalVariableTable`

Two class-file attributes serve different purposes:

| Attribute | When It Usually Appears | Purpose |
| --- | --- | --- |
| `MethodParameters` | `javac -parameters` for eligible source | Formal parameter names and flags for `Parameter` reflection |
| `LocalVariableTable` | Debug info, e.g., `-g`/`-g:vars` | Local variables, slot indices, and bytecode ranges for debuggers/tools |
| `RuntimeVisibleParameterAnnotations` | Parameter declaration annotations with `RUNTIME` retention | Exposes parameter declaration annotations to runtime reflection |
| `RuntimeInvisibleParameterAnnotations` | Parameter annotations with `CLASS` retention | Metadata in the class file, hidden from standard runtime reflection APIs |
| `RuntimeVisibleTypeAnnotations` | Type-use annotations with `RUNTIME` retention | Runtime metadata on type uses, including applicable parameter types |

**Enabling `-g` does not replace `-parameters`.** In the Section 10 experiment, both JARs are compiled with `-g`, so both contain `LocalVariableTable`; however, only the JAR compiled with `-parameters` contains `MethodParameters` for the tested method, and only that JAR yields `isNamePresent() == true`.

Some frameworks have fallback mechanisms based on debug bytecode in specific versions/ecosystems, but that is **tool-specific behavior**, not a guarantee of `java.lang.reflect.Parameter`. For standard reflection APIs, rely on `MethodParameters`/`isNamePresent()` and test the artifact.

## 3. Parameter Annotations Are Independent of Parameter Names

Consider two declaration annotations:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface ParamTag {
    String value();
}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.PARAMETER)
@interface ClassOnly {
    String value();
}
~~~

Both `ParamTag` and `ClassOnly` apply to parameter declarations. However:

- `RUNTIME`: queryable via reflection on `Parameter`/`Executable`.
- `CLASS`: stored by the compiler in the class file, yet omitted from standard Java runtime reflection.
- `SOURCE`: used only during source processing, not retained in the class file like `CLASS`/`RUNTIME`.

These annotations **do not force** the compiler to store the parameter name `account`. Therefore:
- A JAR **with `RUNTIME` annotations and without `-parameters`** still exposes `@ParamTag("account")` via reflection, while `getName()` returns `arg0`.
- A JAR **with `-parameters` and a `CLASS`-only annotation** retains the name `account`, while `getAnnotation(ClassOnly.class)` returns `null`.

Do not conclude that **all** metadata was lost just because one check fails. Inspect the corresponding attribute.

### `Parameter.getAnnotation` and `Executable.getParameterAnnotations`

Two ways to read parameter metadata:

~~~java
Parameter[] p = method.getParameters();
ParamTag tag = p[0].getAnnotation(ParamTag.class);

Annotation[][] perParameter = method.getParameterAnnotations();
Annotation[] forFirstParameter = perParameter[0];
~~~

This illustrative snippet assumes `method` was already retrieved via reflection. `getParameterAnnotations()` has an outer array in **parameter order**, with inner arrays containing runtime-visible annotations for each parameter. If you need only a single annotation type, `Parameter.getAnnotation(...)` is usually clearer.

A zero-parameter method has `getParameters().length == 0`. Do not access `[0]` without confirming parameter count or selecting the right overload.

## 4. Type-Use Annotations on Parameter Types: A Different Retrieval Path

Java 8 introduced type annotations. Annotations with `@Target(ElementType.TYPE_USE)` can attach to the **type of a parameter**, rather than only to the **parameter declaration**.

Example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TypeUseTag {}
~~~

Usage:

~~~java
public static void print(@TypeUseTag String text) { }
~~~

These are illustrative declarations inside a suitable class context. To read metadata on the type use:

~~~java
AnnotatedType[] types = method.getAnnotatedParameterTypes();
boolean tagged = types[0].isAnnotationPresent(TypeUseTag.class);
~~~

Do not replace this with:

~~~java
boolean tagged = method.getParameters()[0]
        .isAnnotationPresent(TypeUseTag.class);
~~~

and expect it to return `true`. For annotations **targeting only `TYPE_USE`**, the metadata sits on the type use; querying parameter declaration annotations is the wrong API.

Reading via `AnnotatedType` matters even more with generics:

~~~java
void accept(List<@TypeUseTag String> values) { }
~~~

If reflection needs the annotation on the **type argument `String`**, query the `AnnotatedParameterizedType` structure rather than asking `getAnnotatedParameterTypes()[0].getAnnotations()` only for annotations on the outer list type itself.

Model example:

~~~java
AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) method.getAnnotatedParameterTypes()[0];
AnnotatedType elementType =
        listType.getAnnotatedActualTypeArguments()[0];
boolean elementMarked = elementType.isAnnotationPresent(TypeUseTag.class);
~~~

This illustrative snippet depends on `method` actually accepting `List<@TypeUseTag String>`, having `RUNTIME` retention, and being built and read properly. Do not cast an arbitrary `AnnotatedType` to `AnnotatedParameterizedType` unless the signature matches.

## 5. Testing Artifacts, Not Just Source or IDE Output

A minimal reproducible workflow:

~~~text
ArtifactParameterDemo.java
       |
       +-- javac -g -parameters --> out/with/*.class
       |                                |
       |                               jar
       |                                |
       |                       with-parameters.jar
       |                                |
       |                    javap -v + java -cp jar
       |
       +-- javac -g ----------> out/without/*.class
                                        |
                                       jar
                                        |
                             without-parameters.jar
                                        |
                            javap -v + java -cp jar
~~~

Both branches start from **the exact same source**, differing by one compiler option. Building two separate JARs prevents stale class output or IDE classpaths from skewing results.

The purpose of the negative-control build **without `-parameters`** is not to recommend shipping artifacts without metadata. It proves **your test suite actually detects** the difference being verified. If both branches return `isNamePresent() == true` because you accidentally tested another file, your classpath, cache, or build is uncontrolled.

### Verification Path 1: Reflection

Run `java -cp with-parameters.jar ArtifactParameterDemo true` to load the class from the target JAR. The program self-verifies `isNamePresent`, names, types, annotations, and behavior. Run the JAR without `-parameters` passing `false` to verify the fallback.

### Verification Path 2: Class-File Inspection

Run:

~~~bash
javap -v -classpath with-parameters.jar ArtifactParameterDemo
javap -v -classpath without-parameters.jar ArtifactParameterDemo
~~~

Look for these attributes:

- `MethodParameters` on the method signature in the class compiled with `-parameters`.
- `RuntimeVisibleParameterAnnotations` for `@ParamTag`.
- `RuntimeInvisibleParameterAnnotations` for `@ClassOnly`.
- `RuntimeVisibleTypeAnnotations` for `@TypeUseTag`.
- `LocalVariableTable` from `-g` in both branches of the example.

`javap -v` displays the **class file** loaded from the specified classpath, without requiring an IDE. When multiple modules or JARs contain the same FQCN, ensure the path points to the right artifact.

**Do not depend on constant-pool entry numbers, bytecode offsets, or unrelated section ordering**, as those can vary across compilers and toolchains. Test the metadata contract at the reflection or class-file attribute level, rather than snapshotting the full `javap` output line by line.

## 6. Designing Assertions to Catch Missing Names in Artifacts

Do not stop at writing:

~~~java
System.out.println(method.getParameters()[0].getName());
~~~

That line only prints an observation; if metadata is wrong, the build can still succeed. Use explicit failure conditions:

~~~java
static void check(boolean condition, String message) {
    if (!condition) throw new AssertionError(message);
}
~~~

And in the test:

~~~java
Parameter[] params = method.getParameters();
check(params.length == 2, "parameter count");

check(params[0].isNamePresent(), "name missing");
check("account".equals(params[0].getName()), "wrong name");
check(params[0].getType() == String.class, "wrong type");

ParamTag label = params[0].getAnnotation(ParamTag.class);
check(label != null && "account".equals(label.value()),
      "missing runtime annotation");
~~~

These snippets are **illustrative code** and do not run standalone; the full program includes `check` and the `normalize` method.

Do not rely solely on `assert condition;` unless you control the `-ea` JVM option: Java assertions are disabled by default. `throw new AssertionError(...)` runs regardless of that flag; in JUnit, use the test engine's assertion methods.

### When Testing "Missing" Parameter Names

The without-`-parameters` case should verify **`!isNamePresent()`**, not merely `getName().equals("arg0")`, because the goal is testing whether the flag actually altered the class file:

~~~java
check(!params[0].isNamePresent(), "should not have real name");
check("arg0".equals(params[0].getName()), "unexpected fallback");
~~~

This is the expected outcome **for this simple fixture** with `javac`, not a claim that every class emitted by every compiler lacks names without that exact flag.

## 7. Constructors, Synthetic, and Implicit Parameters

`Method` and `Constructor` both extend `java.lang.reflect.Executable`; `getParameters()`, `getParameterTypes()`, and `getAnnotatedParameterTypes()` apply to both.

~~~java
Constructor<Order> ctor =
        Order.class.getDeclaredConstructor(String.class, int.class);
Parameter[] ctorParams = ctor.getParameters();
~~~

This is an illustrative snippet assuming `Order(String,int)` exists and reflection classes are imported. A thorough metadata test suite for an object-instantiating framework must inspect **the actual constructors used**, not just business methods.

Some class kinds carry compiler-added parameters:
- Non-static inner classes may include a reference to the enclosing instance.
- Enum constructors have compiler/JVM-mandated parameters.
- Certain constructs/desugaring emit parameters not written directly in source.

`Parameter.isImplicit()` and `isSynthetic()` help identify specific cases; `isVarArgs()` indicates a variable-argument parameter. **Do not automatically assume the reflected parameter count matches the number of names written in source** for these constructs.

For a **record canonical constructor** (records were introduced in Java 16), component names and constructors follow their own class-file/compiler rules. Do not use a record constructor's results to prove that ordinary methods retain parameter names without `-parameters`; test the exact artifact kind and JDK target.

If a framework matches parameters by name, write tests for the exact kinds of methods/constructors it uses: public constructors, declared constructors, generated proxy methods, overloaded methods, or post-build transformed methods.

## 8. Metadata Existing Does Not Mean Runtime Values Are Valid

The annotation `@ParamTag("account")` only states that metadata carries the label `"account"`. It does not prove the `String` parameter is **non-null** or **validated**.

~~~java
public static String normalize(String account, int limit) {
    String value = account.strip().toUpperCase(Locale.ROOT);
    return value.length() > limit ? value.substring(0, limit) : value;
}
~~~

This is illustrative logic: if `account == null` or `limit < 0`, the program can throw an exception; existing metadata cannot fix behavior on its own. In real applications, validate input requirements, especially at trust boundaries.

Likewise, `@Retention(RUNTIME)` makes an annotation visible to reflection; it does not automatically enforce authorization, serialization policies, validation, or dependency injection. A framework using metadata must **read, interpret, and enforce it under an explicit contract**.

### Risks of Sensitive Information in Parameter Names

If parameter names carry sensitive semantics, `-parameters` exposes them for querying from the artifact. While this does not directly leak runtime secret values, parameter names are **API structural information** anyone can inspect. Review code-distribution policies for method and parameter names; never put secrets in source code, annotation values, or artifacts.

## 9. Running Both Artifacts Without External Dependencies

The minimal test suite in Section 10 consists of a single file `ArtifactParameterDemo.java`. We compile it twice into **two separate directories**, then build two JARs. Below are commands for a POSIX shell (Linux/macOS, or Git Bash):

~~~bash
mkdir -p out/with out/without

javac --release 17 -g -parameters -encoding UTF-8 \
  -d out/with ArtifactParameterDemo.java
javac --release 17 -g -encoding UTF-8 \
  -d out/without ArtifactParameterDemo.java

jar --create --file with-parameters.jar -C out/with .
jar --create --file without-parameters.jar -C out/without .

java -cp with-parameters.jar ArtifactParameterDemo true
java -cp without-parameters.jar ArtifactParameterDemo false

javap -v -classpath with-parameters.jar ArtifactParameterDemo
javap -v -classpath without-parameters.jar ArtifactParameterDemo
~~~

Each `javac` invocation should return exit code 0, `jar` should produce the expected archives, and both `java` invocations must print **`checks=PASS`**. These commands assume **JDK 17+**, `PATH` configured, running from the directory containing the source file, and clean `out/with` and `out/without` directories free of stale class files. In CI, wipe output directories before each build.

**Never share one output directory between two builds** and test with an ambiguous classpath. If stale classes linger, tests can "pass" without actually checking the newly built artifact.

### Can This Be Done in Pure Java 8?

Yes. `-parameters`, `Parameter` reflection, `TYPE_USE`, `RUNTIME`, and `CLASS` retention all exist since Java 8. Because the **concrete runnable example** uses `String.strip()` (Java 11+) and modern `jar --create` syntax, this guide targets JDK 17. If your project targets Java 8, replace `strip()` with a Java 8-compatible API and use the `jar` flags supported by your Java 8 toolchain; the metadata and reflection principles remain unchanged.

Do not pass `--release 17` to JDK 8: `--release` was introduced after Java 8. To verify the right target APIs, build with the appropriate JDK or pass a `--release <target>` supported by your current JDK.

## 10. Standalone Java 17 Program Tested from a JAR

Below is **one complete file** containing the method, annotation declarations, parameter and type-use annotations, reflection checks, assertions, and output. Running both JARs tests the distributed metadata directly instead of guessing from source.

Save as **`ArtifactParameterDemo.java`**:

~~~java
import java.lang.annotation.*;
import java.lang.reflect.*;
import java.util.*;

public class ArtifactParameterDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    public @interface ParamTag { String value(); }

    @Retention(RetentionPolicy.CLASS)
    @Target(ElementType.PARAMETER)
    public @interface ClassOnly { String value(); }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface TypeUseTag {}

    public static String normalize(
            @ParamTag("account") @ClassOnly("build")
            @TypeUseTag String account,
            @ParamTag("limit") int limit) {
        String value = account.strip().toUpperCase(Locale.ROOT);
        return value.length() > limit ? value.substring(0, limit) : value;
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 1, "Pass expected name visibility: true/false");
        boolean expectNames = Boolean.parseBoolean(args[0]);
        Method method = ArtifactParameterDemo.class.getDeclaredMethod(
                "normalize", String.class, int.class);
        Parameter[] params = method.getParameters();

        check(params.length == 2, "parameter count");
        check(params[0].isNamePresent() == expectNames, "first name flag");
        check(params[1].isNamePresent() == expectNames, "second name flag");
        check(params[0].getName().equals(expectNames ? "account" : "arg0"), "first name");
        check(params[1].getName().equals(expectNames ? "limit" : "arg1"), "second name");
        check(params[0].getType() == String.class, "first type");
        check(params[1].getType() == int.class, "second type");
        check("account".equals(params[0].getAnnotation(ParamTag.class).value()),
                "runtime parameter annotation 0");
        check("limit".equals(params[1].getAnnotation(ParamTag.class).value()),
                "runtime parameter annotation 1");
        check(params[0].getAnnotation(ClassOnly.class) == null,
                "CLASS retention invisible to reflection");
        check(method.getAnnotatedParameterTypes()[0]
                .isAnnotationPresent(TypeUseTag.class), "type-use metadata");
        check(!params[0].isSynthetic() && !params[0].isImplicit(),
                "regular first parameter");
        check("JAVA".equals(normalize(" java ", 4)), "method behavior");

        System.out.println("namesPresent=" + params[0].isNamePresent());
        System.out.println("names=" + params[0].getName() + "," + params[1].getName());
        System.out.println("types=" + params[0].getType().getSimpleName() + ","
                + params[1].getType().getSimpleName());
        System.out.println("annotations=" + params[0].getAnnotation(ParamTag.class).value()
                + "," + params[1].getAnnotation(ParamTag.class).value());
        System.out.println("classOnlyVisible="
                + (params[0].getAnnotation(ClassOnly.class) != null));
        System.out.println("typeUseVisible=" + method.getAnnotatedParameterTypes()[0]
                .isAnnotationPresent(TypeUseTag.class));
        System.out.println("behavior=" + normalize(" java ", 4));
        System.out.println("checks=PASS");
    }
}
~~~

With the JAR **compiled with `-parameters`**, verified stdout:

~~~text
namesPresent=true
names=account,limit
types=String,int
annotations=account,limit
classOnlyVisible=false
typeUseVisible=true
behavior=JAVA
checks=PASS
~~~

With the JAR **compiled without `-parameters`, still with `-g`**, verified stdout:

~~~text
namesPresent=false
names=arg0,arg1
types=String,int
annotations=account,limit
classOnlyVisible=false
typeUseVisible=true
behavior=JAVA
checks=PASS
~~~

These lines are the result of **two separate compilations, packaging two separate JARs, and running `java -cp` directly on each JAR**. `checks=PASS` is printed only after every assertion succeeds. If an annotation is missing, a name is wrong, counts/types mismatch, or behavior fails, the program throws `AssertionError` and never reaches the last line.

### Reading Results and Pinpointing the Root Cause

- `namesPresent=true` and `names=account,limit`: the `-parameters` artifact contains the name metadata needed by reflection.
- `namesPresent=false` and `names=arg0,arg1`: the build without `-parameters` produces the reflection API's synthesized fallback names for this fixture.
- `types=String,int` in **both**: basic static/generic type information of the method does not depend on storing formal parameter names.
- `annotations=account,limit` in **both**: runtime-visible annotations remain readable even without original names.
- `classOnlyVisible=false` in **both**: `@ClassOnly` has `CLASS` retention, invisible to runtime reflection, yet inspectable in the class file.
- `typeUseVisible=true` in **both**: `@TypeUseTag` is stored on the parameter **type use** and read via `AnnotatedType`.
- `behavior=JAVA`: the method operates identically regardless of name metadata presence.
- `checks=PASS` confirms the entire contract was verified, not merely printed for visual inspection.

## 11. `javap -v` Comparison Between Both JARs

On those same two JARs, `javap -v` yields the following verified observations:

| Observation on `ArtifactParameterDemo` | With `-g -parameters` | With `-g`, without `-parameters` |
| --- | --- | --- |
| `MethodParameters` attribute on method `normalize` | Present | Absent |
| `LocalVariableTable` (debug local variables) | Present | Present |
| `RuntimeVisibleParameterAnnotations` | Present | Present |
| `RuntimeInvisibleParameterAnnotations` | Present | Present |
| `RuntimeVisibleTypeAnnotations` | Present | Present |
| `Parameter.isNamePresent` on `normalize` | `true` | `false` |
| `Parameter.getName` | `account, limit` | `arg0, arg1` |

**Note:** a class file can contain many methods and attributes; when checking `javap` on large classes, verify the attribute belongs to **the exact method under test**, rather than merely seeing the string `MethodParameters` somewhere in the constant pool. In this fixture, source, method reflection, and class-file checks agree.

When a JAR is packaged normally with `jar --create`, `.class` files are stored as compiled and metadata stays intact. If the artifact passes through an **obfuscator, bytecode transformer, instrumentation agent, or repackaging step** that modifies class files, rerun both checks on the **final artifact**. Never assume every tool preserves `MethodParameters` or annotation attributes.

### Inspecting JAR Contents

~~~bash
jar tf with-parameters.jar
~~~

The fixture contains these entries:
- `ArtifactParameterDemo.class`.
- `ArtifactParameterDemo$ParamTag.class`.
- `ArtifactParameterDemo$ClassOnly.class`.
- `ArtifactParameterDemo$TypeUseTag.class`.

These are nested classes and annotations generated by the compiler. If an annotation type is missing while the class file still references it, reflection and frameworks can fail due to missing classpath dependencies. Thus, **checking JAR entries and running from the exact artifact** both matter.

## 12. Testing Artifacts in Maven, Gradle, and CI

When building with Maven or Gradle, compiler flags must be configured on the **right module and source set**, especially modules declaring APIs reflected by frameworks.

### Maven Compiler Plugin

Modern configuration example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <release>17</release>
    <parameters>true</parameters>
  </configuration>
</plugin>
~~~

This is a **fragment inside `pom.xml`**, not a standalone POM; the plugin version should be managed/pinned per project policy. `<parameters>true</parameters>` instructs the plugin to pass `-parameters` to the compiler.

### Gradle Java Plugin

Groovy DSL example:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
~~~

This is a **Gradle build script fragment**; it requires `JavaCompile` from the Java plugin, an appropriate toolchain, and a compatible Gradle version. For complex multi-project builds, ensure the flag applies to **all necessary compile tasks**, not just test compilation.

### What Should the CI Pipeline Verify?

1. Clean build from the corresponding commit/source version.
2. Pin JDK/toolchain, dependency versions, and `-parameters` configuration.
3. Run unit tests on compiled classes.
4. Package the artifact using the real release tool.
5. **Run artifact metadata verification** on the packaged JAR/WAR/output.
6. Verify the classpath has no stale copies of the same class.
7. If shading or obfuscation runs, execute verification **after** that step.
8. Fail the pipeline if `isNamePresent()`, names, annotations, or parameter counts mismatch.
9. Record the tested artifact version/checksum for traceability.
10. Never reduce tests to "the code compiles", as the compiler can omit metadata while logic remains valid.

A **negative control** built without `-parameters` is valuable in practice exercises, whereas production CI does not necessarily need to build twice every run once the test suite is proven sensitive to lost metadata. Still, keep a final-artifact test asserting the contract that "real names must be present".

## 13. Real-World Testing Pitfalls That Mislead

| Mistake | Why the Test Can Mislead You | How to Avoid It |
| --- | --- | --- |
| Reading only the source signature | Source shows names, yet class file may drop them | Test `Parameter.isNamePresent` on the artifact |
| Testing only IDE-compiled classes | IDE classpath may use different output from published artifact | Run `java -cp final.jar` |
| Thinking `-g` equals `-parameters` | `LocalVariableTable` is not `MethodParameters` | Verify the exact class-file attribute |
| Thinking `getName()` is always the source name | Falls back to `arg0`, `arg1` | Assert both `isNamePresent()` and expected name |
| Testing parameter names without annotations | Two independent metadata sources | Assert both names and retention-visible annotations |
| Seeing `@ClassOnly` in source and expecting reflection to read it | `CLASS` retention is hidden from runtime reflection | Use `javap -v` or class-file tooling |
| Reading `@TypeUseTag` via `Parameter.getAnnotation` | Annotation sits on the type use | Use `getAnnotatedParameterTypes()` |
| Picking the wrong method overload | Querying method with wrong parameter types | Use `getDeclaredMethod(name, types...)` |
| Confirming attributes only by grepping the constant pool | Strings may match in unrelated regions | Read the specific method's `javap` block |
| Packaging a JAR then testing only the classes directory | Does not verify the real artifact | Load classes directly from the JAR |
| Two versions of the same FQCN on classpath | Class loader picks an unintended version | Use explicit classpaths and check code source if needed |
| Obfuscation renames or drops attributes | Reflection contract is broken | Retain needed metadata via tool-specific rules and test post-transform |
| Using a record constructor sample to prove ordinary methods | Compiler rules differ for special constructs | Test the exact methods/constructors the framework uses |
| Asserting only `params.length == 2` | Names/annotations can be lost while length stays valid | Assert multiple metadata dimensions |
| Using `assert` without `-ea` | Assertions may never run | Use explicit `AssertionError` or JUnit |
| Testing only runtime return values | Business behavior passes even when metadata is lost | Write dedicated metadata contract tests |
| Assuming `@Retention(RUNTIME)` enforces validation | Only retains metadata; does not validate data | Framework or guards must enforce policies |
| Enabling `-parameters` while another module's artifact lacks it | Compiler config does not cover all modules | Configure every task/module needing reflection |
| Storing metadata without checking the publish pipeline | Final artifact differs from tested artifact | Test the output immediately before release |
| Comparing full `javap -v` text across JDKs | Output varies with toolchain and constant pool | Assert required attributes, do not snapshot entire output |

## 14. Diagnosing "Reflection Cannot See Parameter Names"

When debugging a framework application:

**Step 1 — identify the exact object being reflected:** the concrete class and method/constructor signature. With proxies or frameworks, the method object may belong to a generated subclass rather than the source class you expect.

**Step 2 — verify the source class:** are there two overloaded methods, or a generated bridge/copy method? `getDeclaredMethods()` can include compiler-generated methods; when locating business methods, check `Method.isBridge()`/`isSynthetic()` as appropriate.

**Step 3 — verify the artifact:** use `Class.getProtectionDomain().getCodeSource()` when available to locate the code source; note that not every class loader or JPMS context provides a readable URI the same way. If unavailable at runtime, inspect manifests, dependency trees, package hashes, and classpath logs.

**Step 4 — inspect `MethodParameters`:** run `javap -v` on the suspect JAR and verify valid names exist for that method.

**Step 5 — check `Parameter.isNamePresent()`:** avoid treating `argN` names as if they were written in source.

**Step 6 — check annotations separately:** `PARAMETER` metadata with `RUNTIME` retention can still exist even when names are lost. If annotations are also absent, check `@Retention`/`@Target`, dependencies, and bytecode transformations.

**Step 7 — check build configuration:** the compiler task of the source module, stale incremental builds, and any shading/minification stripping attributes.

**Step 8 — add a CI test:** fail immediately if future artifacts violate the contract.

Never "fix" this by guessing parameter names in business code—such as assuming `arg0` always means `account` for every method. That breaks easily when parameters are reordered or overloaded.

## 15. Testing Typed and Generic Parameter Metadata

Parameter names are not the only metadata. A method may take `List<String>`:

~~~java
public static void process(List<@TypeUseTag String> recipients) { }
~~~

This is an illustrative snippet in a class where `TypeUseTag` has the right target and retention. Relevant APIs:

- `Parameter.getType()` returns `Class<?>` for the erased type, here typically `List.class`.
- `Parameter.getParameterizedType()` returns a `Type`, which can be a `ParameterizedType` containing the `String` type argument.
- `Parameter.getAnnotatedType()` or `Executable.getAnnotatedParameterTypes()` provides `AnnotatedType` to query nested type-use annotations on generic elements.
- `Method.getGenericParameterTypes()` provides generic type signature metadata per the reflection API.

For methods with **type variables** (`<T> void accept(List<T>)`), generic types are resolved against declarations and class-file generic signatures. Do not rely on `getType()` and expect to read `T` or detailed `@TypeUseTag` annotations: those require other APIs.

When packaging or build transforms optimize class files, generic signatures and type-use annotations can be affected independently of `MethodParameters`. Test **the exact metadata your framework consumes**, not just a single flag.

## 16. Pre-Release QA Checklist

- [ ] Confirm the actual module's compiler and JDK target.
- [ ] Confirm the real method/constructor signature inside the artifact.
- [ ] Perform a clean build into separate output directories.
- [ ] Verify methods/constructors needing reflected parameter names were compiled with `-parameters`.
- [ ] Verify `Parameter.isNamePresent()` is true for every required parameter.
- [ ] Verify `Parameter.getName()` matches expected names.
- [ ] Verify `getParameterTypes()` or `Parameter.getType()` matches expected parameter order and types.
- [ ] Verify runtime parameter annotations are read properly with `@Target(PARAMETER)`/`@Retention(RUNTIME)`.
- [ ] Verify `CLASS`-only annotations are not mistakenly expected to be reflection-visible.
- [ ] Verify type-use annotations are queried through `AnnotatedType`.
- [ ] Verify `javap -v` shows the required attributes on the exact method.
- [ ] Run tests with `java -cp` pointing directly to the final JAR.
- [ ] If transformations or obfuscation apply, re-run tests after transformation.
- [ ] Verify assertions genuinely fail the build when mismatches occur.
- [ ] Verify the classpath/module path does not accidentally load a different build output.
- [ ] Ensure CI logs the tested artifact/version and blocks release on failure.

## 17. Practice Exercises

1. Compile `ArtifactParameterDemo` twice, with and without `-parameters`, into two separate output directories. Explain why `getName()` differs while `getType()` does not.
2. Enable `-g` on both builds and run `javap -v`. Why does `LocalVariableTable` not substitute for `MethodParameters`?
3. Change `@ParamTag` retention from `RUNTIME` to `CLASS`, rebuild, and observe the reflection test fail. Which attribute remains visible in the class file?
4. Change `@TypeUseTag` from `TYPE_USE` to `PARAMETER`, then update the reflection API used. Why can you not just change the annotation name while keeping all the same read calls?
5. Add an overload `normalize(String)` and use `getDeclaredMethod(...)` to select the 2-parameter signature. What happens if wrong parameter types are passed?
6. Create a constructor taking `String id`, `int size`, and test its metadata with `Constructor.getParameters()`.
7. Add a method taking `List<@TypeUseTag String>` and use `AnnotatedParameterizedType` to read the annotation on the type argument.
8. Strip an unrelated attribute during a bytecode transformation and check whether metadata tests are affected; compare with stripping `MethodParameters`.
9. Write a JUnit test running against the packaged JAR rather than IDE class output. How do you ensure the class loader does not pick another class copy on the classpath?
10. Build a negative control deliberately omitting `-parameters` and verify the test fails when real names are expected; then use the two-branch test to distinguish each state accurately.
11. If a library needs only `@ParamTag` annotations without parameter names, should every module be forced to enable `-parameters`? Analyze the actual contract and metadata cost.
12. Propose a CI step verifying the artifact after shading/minification; why is testing before that step insufficient?
13. Explain why `Parameter.isNamePresent() == true` does not prove a runtime-visible `@ParamTag` exists, and why the reverse is also false.
14. If you observe the name `arg0`, which flags, methods, and classpaths should you inspect before blaming reflection?

## 18. Authoritative Current References

- [Oracle JDK 17 javac — `-parameters` and `-g`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
- [Oracle Java SE 17 — `java.lang.reflect.Parameter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Parameter.html)
- [Oracle Java SE 17 — `java.lang.reflect.Executable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Executable.html)
- [Oracle Java SE 17 — `java.lang.reflect.AnnotatedType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Java Virtual Machine Specification — `4.7.24 The MethodParameters Attribute`](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.7.24)
- [Java Virtual Machine Specification — `4.7 Class File Attributes`](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.7)
- [Oracle JDK 17 javap tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html)
- [Maven Compiler Plugin — parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Gradle JavaCompile — compiler options](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.JavaCompile.html)

**Conclusion:** **Testing parameter metadata on actual built artifacts** means compiling with the right flags, packaging, inspecting attributes with `javap -v`, and running reflection and assertions against **the exact distributed file**. Treat **parameter names**, **types/signatures**, **annotation retention**, and **type uses** as separate contracts. `-parameters` determines whether formal parameter names are available to standard reflection; `-g` is no substitute. A JAR that behaves correctly at runtime yet lacks `MethodParameters` can still break frameworks reading parameter names, so artifact-level tests belong in every modern build and CI pipeline.