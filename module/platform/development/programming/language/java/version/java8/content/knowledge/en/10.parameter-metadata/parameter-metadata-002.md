# Parameter and `getParameters`: Reading Parameter Metadata with Java Reflection

## 1. Objectives

Since Java 8, the Reflection API provides `java.lang.reflect.Parameter` and `Executable.getParameters()` to describe **each formal parameter** of a method or constructor. This feature is still used on modern JDKs and is helpful for logging, dependency injection, command mapping, serialization, request binding, API documentation, and contract-checking tools. Crucially, **parameter name information is not automatically always present in `.class` files**; you need to understand the `-parameters` compiler option and how to verify `isNamePresent()`.

This lesson focuses on **Parameter and `getParameters`** under *Parameter Metadata*, including:

- Finding a method or constructor via `Method` or `Constructor` and retrieving `Parameter[]`.
- Understanding parameter order, `getName()`, `isNamePresent()`, and class-file metadata.
- Distinguishing `getType()`, `getParameterizedType()`, and `getAnnotatedType()`, especially with generics and type-use annotations.
- Reading annotations on a **parameter declaration** with `getAnnotation()`, without confusing them with annotations **on the type**.
- Checking `isVarArgs()`, `isImplicit()`, `isSynthetic()`, modifiers, and compiler-generated parameters in certain constructs.
- Compiling a complete example, reading deterministic stdout, and testing with and without `-parameters`.
- Using metadata safely in systems with multiple toolchains/dependencies, avoiding reliance on `arg0` names as business data.

This API was added in Java 8 and is **not obsolete**. The standalone examples use only Java 8-origin APIs and can be compiled with `javac --release 8` on a supported JDK. For production projects, choose a release/JDK according to project policy; you do not need to install an unmaintained old JDK to learn this feature.

## 2. What Is a `Parameter` Object?

Consider the method:

~~~java
public String send(String recipient, int attempts) {
    return recipient + "/" + attempts;
}
~~~

In source code, `recipient` and `attempts` are two **formal parameters**. Once the class is loaded, Reflection can return the corresponding list of `Parameter` objects. Each `Parameter` holds information about one parameter position of **a specific executable**: its name (if the class file contains appropriate metadata), type, modifiers, annotations, and its link to the declaring method or constructor.

Diagram:

~~~text
Class Api
  └── Method send(String, int)            -> java.lang.reflect.Method
        ├── Parameter[0]                  -> type String, name recipient (*)
        └── Parameter[1]                  -> type int, name attempts (*)

(*) The source name is only available via getName() when name metadata is actually
    stored in the classfile; otherwise, getName() synthesizes arg0, arg1.
~~~

Both `Method` and `Constructor` extend `java.lang.reflect.Executable`, which defines `getParameters()` and `getParameterCount()`. There is no general `Parameter` object for arbitrary local variables inside a method body: `getParameters()` operates on **executable parameters**, not by scanning stack frames or local variables.

### Where Retrieval Begins

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

Method method = Api.class.getDeclaredMethod(
    "send", String.class, int.class
);
Parameter[] parameters = method.getParameters();

System.out.println(parameters.length); // 2
~~~

This is an illustrative snippet: a corresponding `Api` class must exist. `getDeclaredMethod` selects the **exact overload** by name and **runtime parameter types** (`Class<?>`) in order, without passing source parameter names. If both `send(String)` and `send(String,int)` exist, `getDeclaredMethod("send", String.class, int.class)` selects the two-parameter version.

- `getMethod(...)` looks up a **public method** per Reflection rules, including eligible inherited methods.
- `getDeclaredMethod(...)` looks up a method declared directly on the **specified class**, including non-public methods; it does not walk up superclasses automatically.
- `getDeclaredConstructor(...)` looks up a constructor declared on the class. Constructors are **not inherited**.
- `getParameters()` returns an array in the **order of parameters in the executable signature** represented by Reflection.
- `getParameterCount()` returns the parameter count according to the Reflection model; for special constructors with hidden/generated parameters, this count may differ from what a developer expects from source code.

Reflection introspection does not invoke `send` on its own. Reading `Parameter[]` inspects metadata; to execute the method, use `Method.invoke` with its own access and exception-handling rules.

## 3. Why `-parameters` Is Required When Original Names Are Needed

When compiling Java, the compiler does not necessarily preserve the **source names of formal parameters** in the metadata used by Java Reflection. For `javac`, the option:

~~~text
javac -parameters -encoding UTF-8 ParameterMetadataDemo.java
~~~

instructs the compiler to store the parameter names of compiled methods/constructors in the **`MethodParameters` class-file attribute**. Those names are returned by `Parameter.getName()`, and `Parameter.isNamePresent()` reports `true` when the metadata contains names.

Without name data from the class file, `Parameter.getName()` still returns positional synthesized strings:

~~~text
arg0
arg1
arg2
...
~~~

and `isNamePresent()` is `false` for those corresponding parameters. Do not equate the string `arg0` with the name written in source.

### `getParameters()` Still Works Without `-parameters`

This is a common misconception. Without `-parameters`:

- `getParameters().length` still gives the number of parameters modeled by Reflection.
- `getType()` still returns the runtime type.
- `getParameterizedType()` can still return generic type metadata if the generic signature is properly stored in the class file.
- Parameter annotations can still be read according to their retention and target.
- **Only the source name** is not guaranteed; therefore, check `isNamePresent()` before using the name as a key.

`isNamePresent()` does not ask "is `getName()` non-empty?". It checks whether the name is stored via `MethodParameters`. A name that looks like a source name is not a business guarantee if code has been obfuscated or transformed.

### `-g` or `-g:vars` Does Not Replace `-parameters`

`-g` generates debug information such as line numbers or local variable tables. Debug metadata serves a different purpose from `MethodParameters` and **is not the contract of `Executable.getParameters()`**. A library that relies on `getName()` should configure `-parameters` directly for the **module containing the class that declares the method/constructor** needing introspection, rather than trusting that an IDE/debug build is sufficient.

If application A uses reflection on a class compiled in library B, enabling `-parameters` only in A **cannot add names to already-packaged class files in B**. B itself must be compiled and packaged with the appropriate metadata.

## 4. Important APIs of `Parameter`

| API | Returns | What to Understand |
| --- | --- | --- |
| `getName()` | `String` | Name from the class file, or synthesized `argN` |
| `isNamePresent()` | `boolean` | Whether a formal parameter name is present in `MethodParameters` |
| `getType()` | `Class<?>` | Runtime type with generic arguments removed (*erasure*) |
| `getParameterizedType()` | `Type` | Generic type information of the parameter when available |
| `getAnnotatedType()` | `AnnotatedType` | Type tree and type-use annotations of the parameter |
| `getAnnotation(SomeAnnotation.class)` | annotation or `null` | Annotation on the **parameter declaration** with `RUNTIME` retention |
| `getAnnotations()` / `getDeclaredAnnotations()` | annotation array | Annotations attached to the parameter declaration |
| `getDeclaringExecutable()` | `Executable` | Method or constructor that declared the parameter |
| `getModifiers()` | `int` | Modifier flags of the formal parameter, inspectable with `Modifier` |
| `isVarArgs()` | `boolean` | Whether the parameter serves as the variable-arity parameter of a varargs method/constructor |
| `isImplicit()` | `boolean` | Parameter implicitly declared by the language per the JLS |
| `isSynthetic()` | `boolean` | Parameter generated by the compiler, neither explicitly nor implicitly declared in source per the JLS |

`Parameter` implements `AnnotatedElement`, so it also provides APIs for retrieving repeatable annotations by type. There is **no** `Parameter.getDefaultValue()` method for a formal parameter's default value: standard Java does not have default argument values in method declarations as some other languages do.

### How Do `getType()` and `getParameterizedType()` Differ?

Given:

~~~java
void accept(java.util.List<String> messages) {}
~~~

`getType()` returns `java.util.List.class`. `getParameterizedType()` can return a `ParameterizedType` describing `java.util.List<java.lang.String>`. This is **metadata about the generic signature**, and does not cause the JVM to create a separate class for `List<String>`. At runtime, generic type erasure still applies.

With a type variable `<T extends Number> void add(T amount)`, `getParameterizedType()` can provide a `TypeVariable` while `getType()` reflects the corresponding erasure. Therefore, do not cast every `Type` value to `Class<?>`.

### What Is `getAnnotatedType()` Used For?

Example:

~~~java
import java.util.List;

void accept(List<@TypeMark("item") String> messages) {}
~~~

If `@TypeMark` has `@Target(TYPE_USE)` and `@Retention(RUNTIME)`, the parameter's `getAnnotatedType()` reflects the type `List<...>`. For `List<@TypeMark String>`, the annotation is on the **type argument `String`**, so you must:

1. Cast the root `AnnotatedType` to `AnnotatedParameterizedType` when the actual type is a parameterized type.
2. Retrieve `getAnnotatedActualTypeArguments()[0]`.
3. Call `getAnnotation(TypeMark.class)` on the **`String` node**, not only on the root `List`.

Section 6 has a runnable program demonstrating this exact retrieval pattern.

## 5. Declaration Annotations vs. Type-Use Annotations

This is a frequent source of bugs when building mapping frameworks. Java distinguishes where an annotation is attached:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@interface BindingName {
    String value();
}

@Target(ElementType.TYPE_USE)
@interface TypeMark {
    String value();
}
~~~

When written as:

~~~java
void process(
    @BindingName("customer") java.util.List<@TypeMark("element") String> users
) {}
~~~

- `@BindingName("customer")` is a **parameter declaration annotation**. Read it with `Parameter.getAnnotation(BindingName.class)` (if retention is `RUNTIME`).
- `@TypeMark("element")` is a type-use annotation on **`String` as a generic argument**. Read it from the `Parameter.getAnnotatedType()` tree and descend into the annotated type argument.
- A type-use annotation placed directly on the root parameter type can be read via `getAnnotatedType().getAnnotation(...)`, and is not automatically a declaration annotation.
- If an annotation supports multiple targets, syntactic placement and Java rules can lead to different interpretations; pick a clear `@Target` and verify with reflection on the actual class file.

Do not call `Parameter.getAnnotations()` and claim "there are no type annotations" because that array does not traverse every node in `AnnotatedType`. Likewise, `getParameterizedType()` does not automatically return full type-use annotations; you need `getAnnotatedType()` when the goal is metadata on individual type uses.

**Retention matters:** With `@Retention(SOURCE)`, runtime reflection does not see it. With `CLASS`, the class file can store the metadata, but core reflection does not expose it as runtime-visible annotations. Only with `RUNTIME` and a reflection-supported location can the metadata be retrieved via `getAnnotation`/`AnnotatedType`.

## 6. Complete Java Example: `ParameterMetadataDemo.java`

Create **`ParameterMetadataDemo.java`** (UTF-8). The program uses Reflection on a method, constructor, varargs, declaration annotation, and nested type-use annotation. All related interfaces/annotations/classes reside inside a single public class, so only one file is needed.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.util.List;

public final class ParameterMetadataDemo {
    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface ParamLabel {
        String value();
    }

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface TypeMark {
        String value();
    }

    public static final class Api {
        public Api() {
        }

        public String send(
                @ParamLabel("destination") String destination,
                int retryCount) {
            return destination + "/" + retryCount;
        }

        public void batch(
                @ParamLabel("items")
                List<@TypeMark("element") String> items,
                String... tags) {
        }
    }

    public static void main(String[] args) throws Exception {
        Method send = Api.class.getDeclaredMethod(
            "send", String.class, int.class);

        System.out.println("send count: "
            + send.getParameterCount());

        for (Parameter p : send.getParameters()) {
            ParamLabel note = p.getAnnotation(ParamLabel.class);
            String label = note == null ? "-" : note.value();

            System.out.println("parameter: " + p.getName()
                + " / " + p.isNamePresent()
                + " / " + p.getType().getSimpleName()
                + " / " + label);
        }

        Method batch = Api.class.getDeclaredMethod(
            "batch", List.class, String[].class);
        Parameter[] bp = batch.getParameters();

        System.out.println("batch varargs: "
            + batch.isVarArgs() + "/"
            + bp[0].isVarArgs() + "/"
            + bp[1].isVarArgs());

        System.out.println("generic: "
            + bp[0].getParameterizedType().getTypeName());
        System.out.println("raw: "
            + bp[0].getType().getName());

        AnnotatedParameterizedType listType =
            (AnnotatedParameterizedType) bp[0].getAnnotatedType();
        AnnotatedType elementType =
            listType.getAnnotatedActualTypeArguments()[0];
        TypeMark elementMark =
            elementType.getAnnotation(TypeMark.class);

        System.out.println("type annotation: "
            + elementMark.value());

        Constructor<Api> ctor = Api.class.getDeclaredConstructor();
        System.out.println("constructor count: "
            + ctor.getParameters().length);
    }
}
~~~

**Compile and run** on a modern JDK whose `javac` supports target 8:

~~~text
javac --release 8 -parameters -encoding UTF-8 ParameterMetadataDemo.java
java ParameterMetadataDemo
~~~

You can compile against your project's JDK release instead of `8` if legacy bytecode compatibility is not required; the key element here is **`-parameters`**. When recompiling to compare with/without the flag, delete or overwrite all `.class` files of the example consistently to avoid mixing stale output. Do not alter production build files just for practice exercises.

**Exact stdout, 8 lines with `-parameters`:**

~~~text
send count: 2
parameter: destination / true / String / destination
parameter: retryCount / true / int / -
batch varargs: true/false/true
generic: java.util.List<java.lang.String>
raw: java.util.List
type annotation: element
constructor count: 0
~~~

### Explanation of Each Result

1. `getParameterCount()` for `send(String,int)` is **2**, matching the source signature.
2. The parameter `destination` has its name stored due to `-parameters`, so `getName()` returns `destination` and `isNamePresent() == true`. `getType().getSimpleName()` is `String`. `@ParamLabel("destination")` has `RUNTIME` retention, so `getAnnotation` reads the label.
3. `retryCount` also gets its name from the class file; its primitive type is `int`, and it has no `ParamLabel`, so its label is `-`.
4. `batch` is declared varargs: `Method.isVarArgs() == true`. The `items` parameter is **not** varargs, while `tags` is the final `String...` parameter, so the flags are `false/true`.
5. `getParameterizedType()` of `items` describes `java.util.List<java.lang.String>`; `getType()` returns the raw class `java.util.List`.
6. `getAnnotatedType()` on `items` is `AnnotatedParameterizedType`; the annotated actual argument is `String` carrying `@TypeMark("element")`, so it prints `element`.
7. `Api()` is a constructor with no formal parameters, so the returned array has length **0**.

This example does not depend on collection iteration order, network, or time, so stdout is deterministic with a compiler/JDK following the stated contract and flags. It does not prove that annotations automatically enforce business constraints; the annotations are merely read via Reflection.

## 7. Experimenting Without `-parameters`

Run another build **without `-parameters`**, ensuring `ParameterMetadataDemo.java` is recompiled rather than reusing stale class files:

~~~text
javac --release 8 -encoding UTF-8 ParameterMetadataDemo.java
java ParameterMetadataDemo
~~~

For regular methods like `Api.send` in the program, expect the primary difference:

~~~text
send count: 2
parameter: arg0 / false / String / destination
parameter: arg1 / false / int / -
~~~

These are only the **first three lines** to illustrate the change; the remaining lines of the program can remain identical to the `-parameters` run because generic signatures, annotation retention, and varargs metadata do not depend directly on formal parameter names.

**Analysis:**

- `getParameters()` still has two elements; the compiler does not "remove parameters".
- `getName()` returns the synthesized names `arg0` and `arg1`; `isNamePresent()` returns `false`.
- The annotation `@ParamLabel("destination")` is still readable because it is declared with `@Retention(RUNTIME)`, independent of `-parameters`.
- `getParameterizedType()` and `getAnnotatedType()` can still reflect generic/type-use metadata normally because that information resides in different class-file mechanisms.
- Do not use `arg0`/`arg1` as JSON keys or query parameter names if the application contract expects source names. A clear policy is needed when metadata is missing.

You can inspect the class file with:

~~~text
javap -v -p 'ParameterMetadataDemo$Api'
~~~

In shells that support single-quote literals (Bash/PowerShell), the command above preserves the `$` character in the nested class name. On `cmd.exe`, use the corresponding quoting rules. Look for the `MethodParameters` section of the `send` method. It shows the parameter names when the class was compiled with `-parameters`. Do not confuse it with `LocalVariableTable` from debug info.

**Limitation:** Some special constructs (e.g., record constructors, enums, or compiler/tool-generated classes) have different rules and metadata; do not extrapolate all executables of every compiler from this two-regular-method example. Check each actual class using `isNamePresent()`.

## 8. Constructors and `Executable.getParameters()`

`getParameters()` works for both methods and constructors because both are `Executable`:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

class Order {
    final String code;

    Order(String code) {
        this.code = code;
    }
}

// Inside a method:
Constructor<Order> ctor = Order.class.getDeclaredConstructor(String.class);
Parameter[] ctorParams = ctor.getParameters();
// ctorParams.length == 1
~~~

The snippet above is **illustrative code**; `Order` is not a standalone file with `main`. If compiled with `-parameters`, the name `code` can be read from this constructor when the class file contains the expected metadata.

Do not assume a compiler or framework can call `getParameters()` on every constructor and always see the exact **source signature list**. For a non-static class nested inside another class, the inner class constructor typically needs the **outer object**, and the binary signature may contain an additional parameter. Enum constructors and other compiler-generated cases have their own parameters and metadata. When writing a reflection mapper, handle these cases instead of assuming every `Parameter[]` consists solely of parameters directly written by the user.

### Distinguishing `getDeclaredConstructors()` and `getDeclaredConstructor(...)`

~~~java
java.lang.reflect.Constructor<?>[] all =
    SomeType.class.getDeclaredConstructors();
~~~

A class may have multiple overloaded constructors; inspect each constructor and its parameters individually, rather than grabbing the first element and assuming it is the "default constructor". The reflection array order of members is **not guaranteed to match source order**. If you need a specific constructor, select by signature; if iterating, sort by an explicit criterion rather than relying on an arbitrary index.

If a class has no zero-argument constructor, calling `getDeclaredConstructor()` throws `NoSuchMethodException`; the `-parameters` flag does not change whether that constructor exists.

## 9. `isVarArgs()` and the `String...` Type

In Java, a varargs method uses `...` on the last formal parameter:

~~~java
void log(String level, String... messages) {
}
~~~

In reflection:

- `getParameters()` has **two** elements, not one element per argument passed at runtime.
- `getType()` of parameter `messages` is `String[].class`, because varargs is backed by an array at runtime.
- `Method.isVarArgs()` returns `true`; `Parameter.isVarArgs()` returns `true` for the parameter representing the variable argument list (the last parameter).
- `getName()` of `messages` still requires name metadata just like other parameters.

~~~java
// Inside a method that already has Method m pointing to log:
for (java.lang.reflect.Parameter p : m.getParameters()) {
    System.out.println(p.getType().getTypeName()
        + " / " + p.isVarArgs());
}
~~~

When checking overloads via `getDeclaredMethod("log", String.class, String[].class)`, use **`String[].class`**; there is no separate `String...class` literal. If using `Method.invoke` for varargs, there are additional array-wrapping rules when passing through reflection's varargs API; that is a separate invocation concern and does not alter the `Parameter` model.

**Design point:** Seeing an array parameter does not allow a framework to infer it is `varargs`; it must inspect `isVarArgs()` metadata. Conversely, if individual element values need checking, inspect the array contents passed by the caller, not just the type metadata.

## 10. `isImplicit()` and `isSynthetic()`: Avoid Guessing

These two methods are easily confused with "missing name" or "compiler optimization":

- `isImplicit()`: the parameter is **implicitly declared according to Java language rules**, with no ordinary source declarator for that parameter.
- `isSynthetic()`: the parameter is a **compiler-generated construct**, neither explicitly nor implicitly declared in source as described by the JLS.
- `isNamePresent()`: **completely different** — it only asks whether the parameter name is present in class-file metadata.
- `isVarArgs()`: asks about the variable-arity role, unrelated to the two flags above.

For instance, constructors of non-static inner classes may have an enclosing-instance parameter at the binary level; enum constructors carry parameter information required by the language/compiler for enum mechanics. Specific flags and metadata depend on the situation, compiler, and class file. **Do not apply a rigid rule like "skip `Parameter[0]` if its name is `arg0`"**: it could be a normal business parameter that merely lacks name metadata.

A useful way to inspect them:

~~~java
// Code fragment inside an inspection tool:
for (java.lang.reflect.Parameter p : executable.getParameters()) {
    System.out.println(p.getName()
        + " | namePresent=" + p.isNamePresent()
        + " | implicit=" + p.isImplicit()
        + " | synthetic=" + p.isSynthetic()
        + " | varargs=" + p.isVarArgs());
}
~~~

For a binding API, design rules around **executable structure**, types, annotations, verified flags, and supported compiler versions. Do not guess based on `argN`. If you need to distinguish source-level and bytecode-level signatures of generated classes, add unit tests with the actual compiler/build.

### `getModifiers()` Is Not the Only Way to Understand a Parameter

`Parameter.getModifiers()` returns the modifier bitmask per the Reflection model. You can use `java.lang.reflect.Modifier` to inspect supported modifiers, but you should not infer annotations or name presence from this mask alone. `final` on a source parameter can be reflected when appropriate metadata is stored; whether a field or method is `final` is a separate matter.

## 11. Parameter Names and Generic/Type-Use Annotations in Frameworks

Frameworks using reflection often want to map:

~~~text
Request field name -> formal parameter -> converter -> value -> method invocation
~~~

If formal parameter names are part of the API contract, you need an explicit policy:

1. Enable `-parameters` for modules containing endpoints, dependency-injection constructors, or methods requiring name-based mapping.
2. At startup or in tests, check `Parameter.isNamePresent()` and fail early or fall back to an **explicit** annotation (such as the binding annotation of the framework actually in use).
3. Do not assume a framework/library automatically reads `getName()` in all cases; check documentation for your supported version, as some tools use indices or other annotations.
4. If passing through an obfuscator, bytecode optimizer, shading/relocation, or code generator, verify whether `MethodParameters` is preserved and whether names change.
5. In multi-module deployments, verify the **actual packaged and running artifact**, not just classes in the IDE.
6. Do not use reflected parameter names as a basis for **authorization** or input data validation. This is metadata for binding, not proof of safe data.

When a binding annotation such as `@ParamLabel` in the main example is used, distinguish that explicit label from the Java source name: `getAnnotation(ParamLabel.class).value()` can be independent of `getName()`, and a framework may prefer the annotation to keep the contract stable across source renames. That rule should be documented and tested, not guessed.

### Source Names Are Not a Stable Contract by Default

Renaming `recipient` to `target` in source and recompiling may **not** change the JVM method descriptor `(Ljava/lang/String;I)Ljava/lang/String;`, yet it changes the name metadata if the build stores `MethodParameters`. A name-binding application can break **in behavior** even though the binary method still exists. When renaming parameters of a public API, review whether clients or frameworks read that metadata.

## 12. Testing That Metadata Is Present in the Build

For reliable testing, separate two output directories to avoid stale class files:

~~~text
metadata-test/
  sources/ParameterMetadataDemo.java
  with-names/
  without-names/
~~~

From the `metadata-test` directory:

~~~text
javac --release 8 -parameters -encoding UTF-8 -d with-names sources/ParameterMetadataDemo.java
java -cp with-names ParameterMetadataDemo

javac --release 8 -encoding UTF-8 -d without-names sources/ParameterMetadataDemo.java
java -cp without-names ParameterMetadataDemo
~~~

On both Windows and Unix, passing a single directory to `-cp` has no classpath separator, so the syntax is identical. Create the output directories beforehand if required by the environment/compiler. Packages and nested classes generated by `javac` are placed in their respective output directories without mixing the two builds.

**Positive test criteria (`with-names`):** `send.getParameters()[0].isNamePresent()` must be `true`, and `getName()` must be `destination`. **Negative test criteria (`without-names`):** for the regular method in the example, `isNamePresent()` must be `false` and `getName()` must be `arg0`. In both runs, assert that length, types, and retrieved annotations are accurate.

For projects with multiple toolchains, you can integrate checks into maintained JUnit tests, but tests **must run against classes built** with the intended packaging configuration—do not recompile the negative fixture with a task that accidentally adds `-parameters`.

### Checking with `javap` and CI

~~~text
javap -v -p 'ParameterMetadataDemo$Api'
~~~

`javap` lets you inspect `MethodParameters` in the class file. CI can run checks for this mechanism on public artifacts; however, the mere presence of the attribute is **not enough** if names were altered by post-processing. Combine reflection assertions with an actual contract test proving the framework still receives the right names.

A test matrix should include:

| Scenario | Expectation |
| --- | --- |
| Build with `-parameters` | `isNamePresent() == true` for regular parameters |
| Build without flag | `getName()` may be `arg0`, `isNamePresent() == false` |
| Overloaded methods | `getDeclaredMethod` selects the exact signature/arity |
| Generic parameter `List<String>` | `getType()==List.class`; `getParameterizedType()` keeps generic info if signature is present |
| Type-use annotation on `String` in `List` | `getAnnotatedType()` and annotated type argument are readable |
| Declaration annotation on parameter | `Parameter.getAnnotation(...)` is readable if `RUNTIME` |
| Varargs method | `Method.isVarArgs()` and `Parameter.isVarArgs()` match |
| Special constructors | Do not guess index/hidden params; verify on target compiler |
| Obfuscated/packaged artifact | Verify names and annotations remain intact after packaging |

**Regression canary:** A test intentionally compiling a fixture without `-parameters` and confirming `isNamePresent()==false` verifies the flag actually makes a difference; a positive test on the deployed artifact catches build plugins that drop the flag.

### Maven, Gradle, and Modern Tools

Use the official compiler configuration mechanism of the Maven/Gradle version currently supported by your project to pass `-parameters` to the **`JavaCompile` task**/compiler. Do not assume one specific configuration snippet is "always valid for every version" when the project toolchain is unspecified. With multiple source sets, annotation processors, or modules, verify every task that produces classes inspected by reflection.

Frameworks that rely on explicit annotations for binding may not depend on parameter names; in that case, enabling the flag on **every** module is unnecessary. Base the decision on the deployment contract and actual metadata tests.

## 13. Common Mistakes

### Mistake 1: `getParameters()` Does Not Return Source Names

**Symptom:** `getName()` is `arg0`. **Common cause:** the class file lacks formal parameter names. **Fix:** enable `-parameters` for the module declaring the executable, perform a clean rebuild, and check `isNamePresent()`/`javap` on the real artifact.

### Mistake 2: Using `-g:vars` and Still Seeing `argN`

Debug info and `MethodParameters` are two different metadata sources. Use `-parameters` when you want the Reflection contract for names. Do not rely on debug flags as a substitute.

### Mistake 3: Looking Only at `Method`, Ignoring `Constructor`

Many dependency injection and serialization frameworks select constructors. If an API must support constructor binding, inspect `getDeclaredConstructors()` or a specific constructor signature, then retrieve `getParameters()` on each constructor.

### Mistake 4: Misreading Type Annotations via `Parameter.getAnnotations()`

The annotation in `List<@TypeMark String>` is on the nested type argument. Use `getAnnotatedType()` and `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()` instead of searching for all annotations on the root declaration.

### Mistake 5: Casting Every `getParameterizedType()` to `Class`

When a parameter uses generics, `Type` can be `ParameterizedType`, `TypeVariable`, `GenericArrayType`, or `WildcardType` in the corresponding positions. Check the type before casting, and use `getType()` if you only need the raw class.

### Mistake 6: Thinking `String...` Is Not an Array

Varargs is represented by an array at runtime; `getDeclaredMethod` uses `String[].class`, and `Parameter.isVarArgs()` identifies the variable argument list position. Do not invent a nonexistent class literal like `String...class`.

### Mistake 7: Guessing Implicit/Synthetic by Index or `argN`

A special constructor may contain language- or compiler-added parameters. Check actual flags and bytecode instead of blindly skipping the first parameter. Missing name metadata and compiler-generated parameters are **two different things**.

### Mistake 8: Tying Security Logic to Parameter Names

Source names can change during refactoring or obfuscation. Do not use `getName()` for data authentication, authorization, or validation. Use explicit binding annotations/contracts and validate actual runtime data.

### Mistake 9: Recompiling the Wrong Module

Enabling `-parameters` only on the application when the method resides in a dependency JAR compiled without the flag will not change `Parameter` for that dependency. Check where the **original class is built**, not just where reflection runs.

### Mistake 10: Treating Reflection `toString()` Output as a Cross-JDK Contract

`Parameter.toString()` is handy for debugging, but should not be used as a serialization protocol or business key. Use dedicated semantic APIs like `getType()`, and `getName()` together with `isNamePresent()`, storing an explicit application-defined contract.

## 14. Exercises with Guided Solutions

**Exercise 1 — Two compile modes:** Run the Section 6 example with and without `-parameters`. Record `getName()`/`isNamePresent()` for `destination`; expect **destination/true** and **arg0/false** for a regular method.

**Exercise 2 — Constructor:** Create `class Ticket { Ticket(String code,int quantity) {} }`. Call `getDeclaredConstructor(String.class,int.class).getParameters()` and print the parameter count. Answer: **2**; source names appear only if the class file stores corresponding name metadata.

**Exercise 3 — Overloading:** Add `void send(String)` alongside `send(String,int)`. Use `getDeclaredMethod` to look up each overload accurately and verify `getParameterCount()` returns **1** and **2**.

**Exercise 4 — Generics:** Create a method taking `List<String> names`. Compare `getType().getName()` (**java.util.List**) with `getParameterizedType().getTypeName()` (**java.util.List<java.lang.String>**) in a `javac` build with generic signatures.

**Exercise 5 — Declaration and type-use:** Put `@ParamLabel("input")` on the parameter declaration and `@TypeMark("leaf")` inside `List<@TypeMark String>`. Read both annotations via the two appropriate reflection paths; explain why the locations differ.

**Exercise 6 — Varargs:** Write `void log(int level, String... messages)`. Use reflection to verify `getParameterCount()==2`; parameter `messages` has `getType()==String[].class` and `isVarArgs()==true`.

**Exercise 7 — Synthetic names:** When `isNamePresent()==false`, write a mapper that fails fast with a clear diagnostic or uses an explicit binding annotation. Never silently expose `arg0` in a public API.

**Exercise 8 — Inner/enum:** Create a non-static inner class and an enum with a constructor. Use `getDeclaredConstructors()`/`getParameters()` to observe special parameters and flags. Compare on the compiler your project supports; avoid hard-coded index assumptions.

**Exercise 9 — CI matrix:** Design two output directories with/without the flag and test assertions. Add a check on the packaged artifact after obfuscation/shading. Explain why `javac -g` does not satisfy the same requirement.

**Exercise 10 — Framework review:** An endpoint needs to bind the name `customerId` to a method parameter. Check `isNamePresent()` metadata, refactoring/obfuscation impact, framework annotations, and migration tests when renaming parameters.

**Passing criteria:** You can retrieve `Parameter[]` from a method/constructor, distinguish source names from `argN`, understand the true effect of `-parameters`, read generic/type-use/declaration metadata through the proper APIs, handle varargs and compiler-generated parameters cautiously, and run `ParameterMetadataDemo.java` matching the eight stdout lines when using the right flags.

## 15. Official Documentation

- Java SE API `java.lang.reflect.Parameter` (modern JDK): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Parameter.html
- Java SE API `java.lang.reflect.Executable`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Executable.html
- Java SE API `java.lang.reflect.Method` and `Constructor`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/package-summary.html
- Java SE API `AnnotatedType`/`AnnotatedParameterizedType`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html
- `javac` option `-parameters` (JDK 17 official docs; semantics still apply): https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html
- JVM Specification, `4.7.24 MethodParameters attribute`: https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7.24
- Java Language Specification, `8.4.1 Formal Parameters`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1

**Remember:** `Executable.getParameters()` always starts from the **executable signature**, not from source code that tools might re-parse. When real names are needed, **compile the class declaring the method/constructor with `-parameters`**, verify `isNamePresent()`, and use `Parameter`/`AnnotatedType` at the right layer to read metadata. Do not mistake useful metadata for automatic data validation or security.