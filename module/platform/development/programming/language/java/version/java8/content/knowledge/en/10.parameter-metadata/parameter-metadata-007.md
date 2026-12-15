# Metadata Limitations When Dependencies Are Built with Different Settings

## 1. Context and Objectives

A Java application typically consumes **prebuilt dependencies** as `.class` files or `.jar` archives rather than recompiling all library source code from scratch. Java Reflection reads **information that remains in the class files loaded by the class loader at runtime**. Therefore, if a dependency was built with different compiler flags, annotation processors, bytecode transformers, or packaging settings, the application may observe different metadata from what the library author sees in source or an IDE.

This topic falls under **Parameter Metadata**. The focus is `java.lang.reflect.Executable`, `Parameter`, `Method`, and `Constructor` from Java 8, combined with generic signatures, annotations, debug information, and Java modules that still apply in modern Java.

After this lesson, you will be able to:

- Explain why `-parameters` must be enabled in **the module that actually compiles the dependency**, not only in the application module.
- Distinguish parameter names, erased parameter types, generic signatures, declaration annotations, type-use annotations, debug symbols, and implicit/synthetic flags.
- Use `Parameter.isNamePresent()` to determine whether real source names exist in the class file.
- Read `@Retention`, `@Target`, and the appropriate reflection entry points.
- Compare **two binaries from the same source** compiled with different flags using a runnable JDK 17+ example.
- Inspect the actual binary with `javap -v` and verify which dependency version is loaded.
- Design clear fallbacks for routing, binding, dependency injection, and frameworks that depend on metadata.

**Principle:** the source of truth for runtime Reflection is **the loaded artifact**, not source file contents, another module's configuration, or what an IDE shows.

## 2. Different Kinds of Metadata Have Different Survival Conditions

A method:

~~~java
public String format(String input, int times) {
    return input.repeat(times);
}
~~~

carries distinct kinds of information:

| Metadata | API or Storage Location | Meaning |
| --- | --- | --- |
| Method name and parameter types | `getName()`, `getParameterTypes()`, method descriptor | Required by the JVM for linking and invocation |
| Formal parameter names | `Parameter.getName()`, `isNamePresent()`, `MethodParameters` attribute | May be absent unless `-parameters` is used |
| Generic declaration | `getGenericParameterTypes()`, `Signature` attribute | Can preserve `List<String>` instead of only `List` |
| Parameter declaration annotations | `Parameter.getAnnotation(...)` | Depends on retention, target, and class-file attributes |
| Type-use annotations | `getAnnotatedParameterTypes()` | May sit on the parameter type, type arguments, or other levels |
| Debug metadata | `-g`, `LocalVariableTable`, line numbers | Serves debuggers; does not replace `MethodParameters` |
| Synthetic/implicit flags | `isSynthetic()`, `isImplicit()` | Reflects compiler/bytecode-generator constructs |
| Module metadata | `module-info.class`, `exports`, `opens` | Controls accessibility; does not recreate lost names |

If `getParameterTypes()` still returns `String.class` and `int.class`, that **does not** prove the names `input` and `times` exist. If `getGenericParameterTypes()` finds `List<String>`, that also does not prove runtime annotations exist.

**No single compiler flag makes every kind of metadata appear.** Each kind has its own storage and retrieval mechanism.

## 3. The `-parameters` Flag and Limitations When Dependencies Are Built Separately

With `javac`, `-parameters` instructs the compiler to keep formal parameter names of methods and constructors in the class file:

~~~bash
javac --release 17 -parameters DependencyApi.java
~~~

With a dependency built that way:

~~~java
Method m = DependencyApi.class.getMethod(
        "format", String.class, int.class);

Parameter first = m.getParameters()[0];

System.out.println(first.isNamePresent());
System.out.println(first.getName());
~~~

If the actual class file retains `MethodParameters` and the name `input`, those two lines print `true` and `input`, respectively. The lines above are **illustrative code**, requiring imports and handling `NoSuchMethodException`.

When name metadata is missing, `getName()` usually returns **synthesized** names such as `arg0`, `arg1`, and `isNamePresent()` reports `false`. Do not check `getName() != null` to guess whether real names exist, because `getName()` does not use `null` to signal missing metadata.

### Why Enabling `-parameters` in the Application Does Not Help a Dependency JAR

Suppose:

~~~text
module application ─ javac -parameters ─ application classes
module library ───── javac without flag ─ library classes
                                     |
                               runtime classpath
~~~

`-parameters` affects only **the source files compiled by that specific compiler task**. Once a library is published as a JAR, the application's compiler does not open the JAR and inject parameter names into its methods.

Consequences:

- Reflection can obtain source names for classes in the application, but not from the dependency.
- Recompiling only the consumer without recompiling the provider does not add `MethodParameters` to the library.
- The JVM cannot infer exact source names solely from types `(String,int)`.
- A decompiler might synthesize display names, but reconstructed names are not proof that real names were stored.

The solution is to update **the dependency's build pipeline and publish a new artifact**, or avoid depending on source names by using explicit annotation values, schemas, configuration, or well-defined positional contracts.

## 4. `-g` Is Not `-parameters`

`-g` and `-g:vars` enable **debugging attributes** such as `LocalVariableTable`. A debugger can read variable names from them, but the `Parameter.isNamePresent()` contract relies on the **`MethodParameters` attribute** in the class file, not on whether a debugger can display a name.

| Option | Target Data | Sufficient to Guarantee `isNamePresent()` Is `true`? |
| --- | --- | --- |
| `-parameters` | Formal parameter name metadata | Yes, when the artifact retains the attribute |
| `-g` | Debug information | No |
| `-g:vars` | Local-variable debug info | No |
| `-g:none` | Emits no debug info | Does not determine `MethodParameters` status by itself |

Some tools have their own mechanisms to read local-variable metadata. However, that is a **tool implementation detail**, not a guarantee of `java.lang.reflect.Parameter`.

When investigating, do not treat "source name visible in debugger" as a sign that `Parameter.getName()` in production will return that name.

## 5. Standalone Java 17+ Example: Same Client, Two Dependency Binaries

The two files below were tested on OpenJDK with `--release 17`. One file defines the dependency, and the other is the client using Reflection. They are compiled into separate directories so that only the **dependency binary** is swapped at runtime.

### `DependencyApi.java`

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;

public class DependencyApi {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    public @interface Role {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface TypeMark {
        String value();
    }

    public String format(
            @Role("text")
            @TypeMark("string-type") String input,
            int times) {
        return input.repeat(times);
    }

    public List<String> collect(
            List<@TypeMark("element-type") String> values) {
        return List.copyOf(values);
    }
}
~~~

Here:
- `input` and `times` are **formal parameter names** that can be stored via `-parameters`.
- `Role` is an annotation on the **parameter declaration** and has `RUNTIME` retention.
- `TypeMark` marks **type uses**, namely the `String` type of the first parameter and the `String` type argument inside `List<String>`.
- `String.repeat` was added in Java 11 and `List.copyOf` in Java 10: this program targets JDK 17+, not an older Java 8 runtime.

### `DependencyProbe.java`

~~~java
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class DependencyProbe {

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Method format = DependencyApi.class.getMethod(
                "format", String.class, int.class);

        System.out.println("count=" + format.getParameterCount());

        for (int i = 0; i < format.getParameterCount(); i++) {
            Parameter p = format.getParameters()[i];

            DependencyApi.Role role =
                    p.getAnnotation(DependencyApi.Role.class);

            DependencyApi.TypeMark marker =
                    p.getAnnotatedType()
                     .getAnnotation(DependencyApi.TypeMark.class);

            System.out.println("parameter." + i + ".name=" +
                    (p.isNamePresent() ? p.getName() : "<missing>"));

            System.out.println("parameter." + i + ".type=" +
                    p.getType().getSimpleName());

            System.out.println("parameter." + i + ".role=" +
                    (role == null ? "-" : role.value()));

            System.out.println("parameter." + i + ".typeMark=" +
                    (marker == null ? "-" : marker.value()));
        }

        Method collect = DependencyApi.class.getMethod(
                "collect", java.util.List.class);

        AnnotatedParameterizedType parameter =
                (AnnotatedParameterizedType)
                        collect.getAnnotatedParameterTypes()[0];

        DependencyApi.TypeMark item =
                parameter.getAnnotatedActualTypeArguments()[0]
                         .getAnnotation(DependencyApi.TypeMark.class);

        System.out.println("elementMark=" +
                (item == null ? "-" : item.value()));

        DependencyApi service = new DependencyApi();
        System.out.println("result=" + service.format("ha", 2));
    }
}
~~~

`main` declares `throws ReflectiveOperationException` to cover checked exceptions from `getMethod(...)`. `format("ha",2)` declares no checked exceptions. Missing names are displayed as `<missing>` rather than treating `arg0` as a contract name.

### Compiling and Running on Linux/macOS

~~~bash
mkdir -p out/plain out/named out/client

javac --release 17 -d out/plain DependencyApi.java
javac --release 17 -parameters -d out/named DependencyApi.java
javac --release 17 -cp out/named -d out/client DependencyProbe.java

java -cp out/plain:out/client DependencyProbe
java -cp out/named:out/client DependencyProbe
~~~

**Windows PowerShell:** the classpath separator is **`;`** instead of `:`. Replace the two run commands with:

~~~powershell
java -cp "out/plain;out/client" DependencyProbe
java -cp "out/named;out/client" DependencyProbe
~~~

Create the three output directories before compiling. Do not leave an extra copy of `DependencyApi.class` inside `out/client`, or the classpath may load the wrong dependency build and skew the comparison.

### Output 1: Dependency Built Without `-parameters`

~~~text
count=2
parameter.0.name=<missing>
parameter.0.type=String
parameter.0.role=text
parameter.0.typeMark=string-type
parameter.1.name=<missing>
parameter.1.type=int
parameter.1.role=-
parameter.1.typeMark=-
elementMark=element-type
result=haha
~~~

### Output 2: Dependency Built With `-parameters`

~~~text
count=2
parameter.0.name=input
parameter.0.type=String
parameter.0.role=text
parameter.0.typeMark=string-type
parameter.1.name=times
parameter.1.type=int
parameter.1.role=-
parameter.1.typeMark=-
elementMark=element-type
result=haha
~~~

**What to observe:** Both binaries come from the same source, and both runs use **the exact same client**. Only **parameter names** change. The `String`/`int` types, `RUNTIME`-retained annotations, nested annotation inside `List<...>`, and computed output stay identical. This illustrates that `-parameters` and annotation metadata are **two independent mechanisms**. This example was compiled and its stdout verified on OpenJDK.

## 6. Method Descriptors Still Exist When Names Disappear

A method `format(String input,int times)` needs a **JVM-level type list** so the JVM and compiler can link calls. Reflection:

~~~java
Class<?>[] rawTypes = method.getParameterTypes();
~~~

can supply `String.class` and `int.class` even when source names are absent from the class file.

Points to distinguish:
- Formal parameter names are **not** part of Java overload selection.
- `Class.getMethod(name, Class<?>... parameterTypes)` looks up signatures by method name and parameter types (in reflection), not by names like `input` or `times`.
- A method descriptor does not mean **generic type arguments** like `<String>` are reified at runtime.
- A method can execute properly under normal Java calls while a parameter-name-dependent framework binds requests incorrectly.

## 7. Generic `Signature` Is Not `MethodParameters`

Example:

~~~java
public void accept(java.util.List<String> values) {
}
~~~

Reflection provides multiple views:

~~~java
Class<?> raw = method.getParameterTypes()[0];
java.lang.reflect.Type generic =
        method.getGenericParameterTypes()[0];
~~~

`raw` is typically `List.class` due to **type erasure**. When the generic signature is preserved in the artifact, `generic` can be a `ParameterizedType` describing `List<String>`.

Such generic information typically lives in the **`Signature` attribute** in the class file, whereas the name `values` belongs to `MethodParameters` metadata when present.

- Enabling `-parameters` **does not** restore a stripped `Signature`.
- A library with a `Signature` does not necessarily have formal parameter names.
- Bytecode transformations can strip or alter generic signatures, leaving a framework reflecting generic types without information.
- An instance `new ArrayList<String>()` does not carry a separate runtime class for `String`; that is not how generic declaration metadata is recovered.

If a DI/serialization tool needs to distinguish `List<String>` from `List<Order>`, verify that the binary retains the generic metadata required by its contract.

## 8. Annotation Retention and Metadata Are Independent of Parameter Names

Annotations with `@Retention(RetentionPolicy.RUNTIME)` are retained for reading via Java runtime Reflection when placed at a valid location and not stripped.

| Retention | Meaning | Java Runtime Reflection |
| --- | --- | --- |
| `SOURCE` | Annotation is discarded before the class file | Not readable |
| `CLASS` | Written to the class file, not required to be exposed to runtime Reflection | Not a standard runtime source |
| `RUNTIME` | Retained so Reflection can read it | Yes, with the appropriate API/location |

If an annotation type omits `@Retention`, the default is `CLASS`. **No compiler flag in a consumer can turn `CLASS` into `RUNTIME`.**

Two distinct positions:

~~~java
@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface FieldName {
    String value();
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface ElementMark {
    String value();
}
~~~

A method:

~~~java
void submit(
        @FieldName("customer")
        java.util.List<@ElementMark("item") String> values) {
}
~~~

can be read as follows:

~~~java
Parameter p = method.getParameters()[0];

FieldName binding = p.getAnnotation(FieldName.class);

AnnotatedParameterizedType list =
        (AnnotatedParameterizedType) p.getAnnotatedType();

ElementMark element = list.getAnnotatedActualTypeArguments()[0]
        .getAnnotation(ElementMark.class);
~~~

These are **illustrative snippets**, requiring imports and an enclosing class. Annotations on the **parameter declaration** differ from annotations **on a type argument**. If you only read `p.getAnnotations()`, you may miss metadata inside `List<@ElementMark String>`.

**Do not assume the presence of an annotation automatically validates data**. A marker named `NonNull` or `Positive` carries validation semantics only when a checker or framework actively enforces it.

## 9. Class Files That Passed Through Transformation or Obfuscation

A dependency may pass through stages:

~~~text
source -> compiler -> .class -> optimizer/obfuscator/weaver
       -> packager/shader -> published JAR -> class loader
~~~

Post-compile tools **can** rename classes/members, generate bridge methods, or alter or drop metadata attributes. This depends on the tool and its configuration; never assume shading always strips all annotations or that obfuscation guarantees Reflection will break.

Key metadata to inspect in the final artifact:

- `MethodParameters` if the framework uses parameter names.
- `Signature` if the framework uses generic type information.
- `RuntimeVisibleParameterAnnotations` for runtime declaration annotations.
- `RuntimeVisibleTypeAnnotations` for runtime type-use annotations.
- Other annotations and attributes required by the framework's contract.
- Class/method/field names and descriptors when keep/renaming rules apply.

Write **integration tests running against the JAR after the final transformation step**, not just unit tests on `javac` output prior to obfuscation. If you use a specific tool, check the attribute-retention configuration docs for **that exact tool version**.

## 10. Using `javap -v` to Inspect the Actual Artifact

The `javap` tool bundled with the JDK inspects class files:

~~~bash
javap -v -p -classpath out/plain DependencyApi
javap -v -p -classpath out/named DependencyApi
~~~

Focus on the target method and these attributes:

- **`MethodParameters`**: whether parameter names (and flags) are retained.
- **`Signature`**: generic metadata, if present.
- **`RuntimeVisibleParameterAnnotations`**: annotations on parameter declarations.
- **`RuntimeVisibleTypeAnnotations`**: annotations on type-use locations.
- **`LocalVariableTable`** / **`LineNumberTable`**: debug metadata.

`javap -v` can print a large amount of output; not every class contains every attribute. Point to the exact JAR or classpath of the failing artifact. When verifying a published JAR, point to that JAR rather than a local build's output directory.

**Key distinction:** Build configuration describes how bytecode is *intended* to be produced. `javap` on the published JAR provides evidence of what **actually survived packaging**.

## 11. Is Runtime Loading the Right Dependency Version?

Sometimes an application compiles against library version A, yet the runtime classpath or module path loads version B:

- Method signatures differ, causing `NoSuchMethodException` on reflective lookup.
- Parameter names, annotations, or generic signatures differ.
- An artifact was optimized with metadata stripped.
- Module `exports`/`opens` rules differ from expectations.
- The class was defined by a different class loader.

You can inspect where a class was loaded from when the environment permits:

~~~java
Class<?> type = DependencyApi.class;

java.security.ProtectionDomain domain =
        type.getProtectionDomain();

if (domain != null && domain.getCodeSource() != null) {
    System.out.println(domain.getCodeSource().getLocation());
}
~~~

This is **illustrative code**, not an API guaranteed to always return a URL: `getCodeSource()` can be `null`. When investigating, also check the class loader, module, resolved dependency graph, and artifact version/hash.

In plugin or application-server systems, two classes with the same fully qualified name defined by two different class loaders are still two distinct runtime types. Comparing string names alone is not enough to verify identity.

## 12. Safe Fallbacks When Parameter Names Are Missing

### A. Fail Fast If the Contract Truly Requires Source Names

~~~java
static void requireNames(java.lang.reflect.Executable executable) {
    for (java.lang.reflect.Parameter parameter :
            executable.getParameters()) {
        if (!parameter.isNamePresent()) {
            throw new IllegalStateException(
                    "Missing parameter names: " +
                    executable.getDeclaringClass().getName()
                    + "#" + executable.getName());
        }
    }
}
~~~

If a framework genuinely binds by name, a clear configuration error at startup is far safer than silently using `arg0` as a request field name.

### B. Use an Annotation Value as the Public Name

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface RequestField {
    String value();
}

void handle(@RequestField("user_id") String id) {
}
~~~

When runtime has annotation metadata and the framework reads it properly, `"user_id"` does not depend on the source parameter name `id`. This keeps the contract stable when internal variable names are refactored.

### C. Use a Separate Descriptor, Schema, or Configuration

You can describe names, types, ordering, validation, and API versions in a schema or tested generated adapter. This helps when you do not control an external JAR. However, keep the schema synchronized with the actual signature.

### D. Positional Binding Only When the API Is Designed Positionally

If a protocol explicitly defines what parameters `0` and `1` mean, positional binding can be valid. Never automatically switch from name-based binding to positional binding when source names vanish: reordering method parameters could silently bind data to the wrong fields.

**Avoid:** relying on a name starting with `arg` to guess whether metadata is real. A developer can legitimately name a source parameter `arg0`; the proper check is `Parameter.isNamePresent()`.

## 13. Build Flags in Maven and Gradle: Place Them in the Module Producing Bytecode

For Maven, a typical configuration in the **POM of the module needing parameter names**:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <parameters>true</parameters>
  </configuration>
</plugin>
~~~

This XML snippet must sit inside a valid `build/plugins` structure. Manage the plugin version per your project's policy rather than copying a fixed old version.

With the Gradle Java plugin in **Groovy DSL**:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
~~~

Kotlin DSL uses different syntax; check all tasks that actually compile classes, as well as relevant source sets and toolchains.

**Setting the flag in the application does not rebuild a dependency from a Maven repository.** To change metadata of a published library, the library maintainer must release an updated artifact, or you must adopt a contract that does not depend on parameter names.

## 14. `-parameters` Suffices for Regular Methods, Not Every Edge Case

### Implicit/Synthetic Parameters

A non-static inner class constructor may require an enclosing-instance parameter, and compiler-generated or bridge methods also have special structures. Therefore:

- `Executable.getParameterCount()` may not match the number of parameters the author sees in a special declaration.
- `Parameter.isImplicit()` and `isSynthetic()` provide information when appropriate metadata is present.
- `Method.isBridge()` and `Method.isSynthetic()` help handle compiler-generated methods.
- Do not treat every reflected executable as a public API method written directly in source.

### Records and Generated Bytecode

Records (Java 16+) and other language compilers or code generators have their own metadata rules. Do not infer from regular methods compiled with `javac -parameters` that all constructors or generated members share identical naming and annotation behavior.

### Multi-Release JARs

If a JAR contains class variants for multiple Java versions, runtime may select different classes depending on the JDK. When investigating, identify the exact class entry loaded rather than inspecting a root JAR file and assuming it applies to every runtime.

## 15. Access Control / JPMS Is Not a Missing-Name Problem

Since Java 9, the Java Platform Module System (JPMS) enforces `exports` and `opens` rules. A dependency with full metadata can still deny deep reflective access from another module.

Distinguish the symptoms:

| Symptom | Root-Cause Category to Inspect |
| --- | --- |
| `isNamePresent() == false` | `MethodParameters` metadata is missing |
| `NoSuchMethodException` | Lookup used wrong name, signature, or scope |
| `IllegalAccessException` | Method/constructor access rules |
| `InaccessibleObjectException` | Deep reflection restricted by module/access boundaries |
| `ClassNotFoundException` | Class resolution or loading |
| `TypeNotPresentException` | Type referenced by metadata is unavailable |
| `GenericSignatureFormatError` | Invalid generic signature |

Passing `--add-opens` only relaxes certain module encapsulation constraints; it **does not** recreate lost source names. Do not open entire modules as a default workaround for what is actually a build metadata issue.

## 16. Practical Consequences for Dependency Injection and HTTP Binding

A DI framework may scan constructors:

~~~java
java.lang.reflect.Constructor<?> ctor =
        Service.class.getDeclaredConstructor(
                Repository.class, Config.class);
~~~

If the framework relies on **parameter types** and explicit qualifier annotations, it does not necessarily need source names. However, if it uses formal parameter names to disambiguate dependencies of the same type, missing `-parameters` can cause binding to fail.

For HTTP routing, if a framework wants to turn:

~~~json
{"input":"ha","times":2}
~~~

into a call to `format(String input,int times)` by **name**, then `arg0`/`arg1` cannot map to the JSON keys. The framework needs:
- Explicit annotation names;
- A verified schema or configuration;
- Parameter names preserved by the dependency; or
- A clear error when the contract is missing.

**A method running properly does not prove framework binding works.** A unit test calling `format("ha",2)` directly still passes on both binaries even though reflected parameter names differ.

## 17. Testing the Metadata Contract on the Packaged Artifact

If a framework depends on `-parameters`, add a test:

~~~java
Method m = DependencyApi.class.getMethod(
        "format", String.class, int.class);

Parameter[] parameters = m.getParameters();

if (!parameters[0].isNamePresent()) {
    throw new AssertionError(
            "Library must be compiled with parameter metadata");
}

if (!"input".equals(parameters[0].getName())) {
    throw new AssertionError("Unexpected parameter contract");
}
~~~

This is **illustrative code** requiring appropriate imports and `throws`/try-catch handling. Run the test against the **published JAR or final pipeline output**, not just intermediate compiler output.

You do not need to force every dependency to enable `-parameters` if your application does not use that metadata. Test exactly what the contract requires to avoid unnecessary build constraints.

If your app needs generic annotations, add tests on `getGenericParameterTypes()` and `getAnnotatedParameterTypes()`. If it needs deep reflection, add integration tests under real module boundaries. These metadata types do not substitute for one another.

## 18. Ordered Troubleshooting Workflow

When a framework fails to obtain parameter information from a library:

1. **Identify the exact method/constructor**: declaring class, name, erased parameter types, and overload.
2. **Verify the exact runtime binary**: JAR version, class loader, module, classpath/module path.
3. **Check names**: `getParameters()`, `isNamePresent()`; avoid guessing from `getName()`.
4. **Check generic types**: `getParameterTypes()` vs. `getGenericParameterTypes()`.
5. **Check annotations**: `@Retention`, `@Target`; declaration vs. type-use APIs.
6. **Run `javap -v`** on the actual artifact to inspect `MethodParameters`, `Signature`, and runtime annotation attributes.
7. **Compare compiler/build configs** of the module producing the dependency, not just the application.
8. **Check post-processors**: optimizer, obfuscator, bytecode weaving, shading, packaging.
9. **Check JPMS/access** separately if reflection encounters access errors.
10. **Reproduce with a minimal example** using the same client and two binary builds.
11. **Fix at the right layer**: dependency recompilation, keep rules, explicit annotations/schema, or contract fallback.
12. **Lock it down with an integration test** against the published artifact and target runtime JDK.

This workflow keeps you from fixing the wrong layer. A "missing parameter name" error cannot be solved by changing overloads, enabling debug flags, or opening modules.

## 19. Common Mistakes and Misconceptions

1. **If the application enables `-parameters`, dependencies get names too.** False: dependencies are built separately.
2. **`getName()` returns `null` when metadata is missing.** False: reflection returns synthesized names; check `isNamePresent()`.
3. **`arg0` can never be a real name.** False: source code can name a parameter `arg0`; do not use string heuristics.
4. **`-g` substitutes for `-parameters`.** False: `LocalVariableTable` differs from `MethodParameters`.
5. **Missing source names prevent invoking a method.** False: the JVM descriptor still has parameter types.
6. **Having a generic signature means having parameter names.** False: those are two separate attributes.
7. **`CLASS` annotations are readable by runtime Reflection.** No: appropriate retention/entry point is required, typically `RUNTIME`.
8. **`@Retention(RUNTIME)` automatically validates nullness.** False: metadata does not enforce rules by itself.
9. **Type-use annotations live in the same place as parameter declaration annotations.** False: reflection paths differ.
10. **Decompiling a JAR always recovers source parameter names.** False: decompilers may invent placeholder names.
11. **Every obfuscator always strips or always preserves metadata.** No: it depends on the tool and keep rules.
12. **Checking that source matches the right version is enough.** No: runtime may load a different binary.
13. **`--release` or upgrading the JDK patches an old JAR.** No: the artifact must be rebuilt properly.
14. **`setAccessible(true)` fixes missing names.** No: access control is separate from metadata.
15. **A `List<String>` object always retains its type argument in its runtime class.** False: generics mostly undergo erasure.
16. **Behavior unit tests passing proves metadata is intact.** No: introspection must be tested separately.
17. **Class loaders do not affect reflection.** False: runtime identity and the loaded artifact can differ.
18. **Every reflected parameter maps 1-to-1 to source.** Not strictly: implicit/synthetic parameters exist.

## 20. Practice Exercises

**Exercise 1:** Build `DependencyApi` with and without `-parameters`. Run the same `DependencyProbe`. Point out the exact stdout lines that differ and explain why types and annotations stay unchanged.

**Exercise 2:** Compile the dependency with `-g:vars` only, without `-parameters`. Use `javap -v` and `isNamePresent()` to compare debug names against reflection names.

**Exercise 3:** Change `Role` from `RUNTIME` to `CLASS`. Predict the result of `p.getAnnotation(Role.class)` and explain the retention mechanism.

**Exercise 4:** Given `void save(List<@TypeMark String> values)`, write the API chain from `getAnnotatedParameterTypes()[0]` to the annotation on the type argument.

**Exercise 5:** A framework needs to bind JSON key `user_id`, yet the dependency lacks parameter names. Design `@RequestField("user_id")` or an explicit descriptor and explain a safe fallback.

**Exercise 6:** An obfuscated JAR still runs, yet `getGenericParameterTypes()` returns only erased types. Which attribute should you inspect with `javap`? Why is `-parameters` not the right fix?

**Exercise 7:** An application builds with `-parameters`, but a dependency from a Maven repository lacks names. List three ways to verify the artifact and a long-term solution.

**Exercise 8:** `InaccessibleObjectException` occurs when accessing a private member of another module. Why is this distinct from `isNamePresent()==false`, and which module directives should be checked?

**Exercise 9:** Write a build test verifying the parameter-name contract on the packaged JAR. Explain why testing compiler class output before shading is insufficient.

**Exercise 10:** The same class name exists in two JAR versions. How do you verify the actual class loader/source binary and avoid relying on uncontrolled classpath ordering?

## 21. Conclusion

- **The dependency's build configuration determines what metadata exists in that dependency's binary.** Consumer compiler flags cannot retroactively alter metadata in already-published class files.
- **`-parameters` and `Parameter.isNamePresent()`** are the core mechanisms for detecting formal parameter names in modern Reflection.
- **`-g`, generic `Signature`, runtime annotations, type annotations, and implicit/synthetic flags** are distinct and can be present or absent independently.
- **`javap -v` and metadata integration tests on the final artifact** provide stronger proof than inspecting source code or build scripts alone.
- **Class loaders, module access, and bytecode transformations** can make runtime differ from development environments; separate causes when diagnosing issues.
- If a contract requires parameter names and metadata is missing, **fail fast or use explicit annotations/schemas**. Never silently use `argN` as a business name.
- These concepts remain valid and useful on modern JDKs; the code examples target Java 17+ to use currently supported APIs.

## 22. Official Documentation

1. Java SE 17 — `Parameter`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Parameter.html
2. Java SE 17 — `Executable`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Executable.html
3. Java SE 17 — `Method`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html
4. JDK 17 — `javac` command (`-parameters`, `-g`, `--release`): https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html
5. JDK 17 — `javap` command: https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html
6. Java SE 17 — `RetentionPolicy`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/RetentionPolicy.html
7. Java SE 17 — `AnnotatedType`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html
8. JVM Specification, Chapter 4 — class file attributes (`MethodParameters`, `Signature`, runtime annotations): https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html
9. Java Language Specification — `8.4.1 Formal Parameters`: https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.1

When encountering a Reflection issue in a real system, ask first: **which artifact is actually being loaded, and what metadata attributes does that artifact actually contain?** From that answer, choose to fix the build, configure bytecode transformations, or update the public data contract—rather than guessing from source or from the settings of a module that did not produce the failing class.