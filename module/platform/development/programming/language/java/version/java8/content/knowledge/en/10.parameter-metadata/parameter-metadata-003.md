# `javac -parameters` and Retaining Parameter Names in Java

## Learning Objectives

Since Java 8, reflection provides **`java.lang.reflect.Parameter`** to query metadata about individual parameters of methods and constructors. One very important point: **the parameter names you write in Java source are not stored by default for runtime querying**.

The **`javac -parameters`** option tells the compiler to store formal parameter names in the class file via **`MethodParameters`** metadata, so **`Parameter.getName()`** can return the stored name. If name metadata is absent, **`getName()`** can return a synthesized name such as **`arg0`**, **`arg1`**; **`Parameter.isNamePresent()`** indicates whether the real name was stored.

This lesson helps you understand exactly what `-parameters` does; distinguish parameter name information from types, annotations, and debug information; read parameter names with reflection; verify results with and without `-parameters`; handle constructors, generics, varargs, and method overrides; configure builds; and design fallbacks. These rules still apply in modern Java, including JDK 17+. All standalone examples use syntax and APIs available since Java 8.

## 1. Why Store Formal Parameter Names?

Suppose you have a method:

~~~java
static String makeLabel(String accountId, int sequence) {
    return accountId + "-" + sequence;
}
~~~

This is an **illustrative snippet that must be placed inside a class**, not a standalone program. To someone reading source code, `accountId` and `sequence` have clear meanings. However, a framework or tool may only see the compiled **`.class`** file without source code.

Common needs include:

- Generating documentation from method or constructor signatures.
- Displaying error messages with readable parameter names.
- Supporting a framework configured for name-based mapping/binding when designed that way.
- Analyzing APIs via reflection and generating interface metadata descriptions.
- Retrieving constructor parameter names so tools can instantiate objects under a specific policy.

**`-parameters` only enables storing and reading names**. It does not automatically perform JSON binding, dependency injection, validation, or any business rule. Tools must actively consume this metadata.

Normal Java calls still pass arguments **positionally**:

~~~java
makeLabel("ACC", 7);
~~~

Java does not have a named-argument method call syntax like some other languages:

~~~java
// Not Java:
// makeLabel(accountId: "ACC", sequence: 7);
~~~

For Java overloading, **parameter names do not distinguish signatures**. Two methods with the same name and parameter type list do not become two overloads simply because the author used different parameter names.

## 2. `-parameters` Writes Metadata at Compile Time

The command:

~~~bash
javac -parameters Example.java
~~~

instructs **`javac`** to write the formal parameter names of compiled methods and constructors into the class file. This metadata is attached to the **`MethodParameters` attribute**.

Three layers of information to distinguish:

1. **Name in source:** `accountId`, `sequence`, `requestId`, etc.
2. **Name written into the class file:** present when the compiler is configured accordingly.
3. **Name returned by reflection:** `Parameter.getName()` retrieves the stored name, or an API-generated name if metadata is missing.

This does not change how a program passes arguments and does not alter the method's business logic. The class file still contains the method signature with the required parameter types even when names are **not** stored.

**Does not reopen `.java` files:** reflection reads information from the class loaded by the JVM, and does not search source files to guess names.

**Does not affect other libraries automatically:** if application A is compiled with `-parameters` but library JAR B did not store names, A cannot inject source names into B's classes at runtime.

**Does not store all local variables:** the flag targets **formal method/constructor parameters**, not variables inside a method body or every compiler-generated name.

## 3. Reflection APIs Used to Read Parameters

Both **`Method`** and **`Constructor`** extend **`java.lang.reflect.Executable`**, which provides parameter-related APIs.

| Method / API | Purpose |
| --- | --- |
| **`Executable.getParameters()`** | `Parameter` array in runtime signature order |
| **`Executable.getParameterCount()`** | Number of parameters |
| **`Parameter.getName()`** | Stored name or synthesized name |
| **`Parameter.isNamePresent()`** | Flag confirming whether a name was stored |
| **`Parameter.getType()`** | Runtime type as a `Class` |
| **`Parameter.getParameterizedType()`** | Generic type info as a `Type` when present |
| **`Parameter.getAnnotations()`** | Annotations on the parameter declaration per retention/target |
| **`Parameter.isVarArgs()`** | Whether the parameter is marked as varargs |
| **`Parameter.isImplicit()`** | Whether it is an implicit/mandated parameter per metadata |
| **`Parameter.isSynthetic()`** | Whether it is a synthetic parameter per metadata |

Example of retrieving a method by name and parameter types:

~~~java
java.lang.reflect.Method method =
    Example.class.getDeclaredMethod(
        "makeLabel", String.class, int.class);

java.lang.reflect.Parameter[] parameters =
    method.getParameters();
~~~

This is illustrative code requiring class `Example` with method `makeLabel(String,int)`. **`getDeclaredMethod`** searches by method name and parameter types; it does not rely on formal parameter names.

### `getName()` Is Not a Test for a Real Name

Do not check for name presence like this:

~~~java
// Do not treat this as a way to confirm a real name:
// if (parameter.getName() != null) { ... }
~~~

Because **`getName()` can return `arg0` or `arg1` even when name metadata is absent**. The right approach:

~~~java
if (parameter.isNamePresent()) {
    System.out.println("Real name: " + parameter.getName());
} else {
    System.out.println("Parameter name not stored");
}
~~~

These snippets require a `parameter` variable of type `java.lang.reflect.Parameter`.

Also avoid writing **`getName().startsWith("arg")`** and concluding it is a synthesized name: a programmer could legitimately name a parameter `arg0`. **`isNamePresent()`** is the official signal.

## 4. Complete Example: Compiling With and Without `-parameters`

Create the file **`ParameterFlagDemo.java`**:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class ParameterFlagDemo {

    public static String format(String customerId, int sequence) {
        return customerId + "-" + sequence;
    }

    public static void main(String[] args) throws Exception {
        Method method = ParameterFlagDemo.class.getDeclaredMethod(
            "format", String.class, int.class);

        System.out.println("Method: " + method.getName());

        for (Parameter parameter : method.getParameters()) {
            System.out.println(
                parameter.getName()
                + " | type=" + parameter.getType().getSimpleName()
                + " | present=" + parameter.isNamePresent());
        }

        System.out.println("Result: " + format("CUS", 7));
    }
}
~~~

### Compiling with Name Retention

~~~bash
javac -encoding UTF-8 -parameters ParameterFlagDemo.java
java ParameterFlagDemo
~~~

Output:

~~~text
Method: format
customerId | type=String | present=true
sequence | type=int | present=true
Result: CUS-7
~~~

### Recompiling Without the Flag

~~~bash
javac -encoding UTF-8 ParameterFlagDemo.java
java ParameterFlagDemo
~~~

Output with standard `javac`:

~~~text
Method: format
arg0 | type=String | present=false
arg1 | type=int | present=false
Result: CUS-7
~~~

**Exact analysis:**

- The method still takes `String` and `int` whether or not name metadata is present.
- With `-parameters`, the class file stores `customerId` and `sequence`; reflection reads those names and `present = true`.
- Without the flag, `getName()` provides synthesized names `arg0`, `arg1`; `present = false`.
- The method body still produces the same result `CUS-7`; name metadata does not change computation.
- When comparing, make sure you recompiled and that the program loads **the right class file**: if the classpath points to a different version, the output can be misleading.

**Conclusion:** parameter names are metadata controlled by compilation settings. Missing names do not cause normal Java calls to fail.

## 5. Inspecting `MethodParameters` in a Class File with `javap`

After running:

~~~bash
javac -parameters ParameterFlagDemo.java
javap -v ParameterFlagDemo
~~~

look for the section for the **`format`** method and the **`MethodParameters`** entry. An illustrative excerpt:

~~~text
MethodParameters:
  Name                           Flags
  customerId
  sequence
~~~

This is an example of the information to look for, **not the entire stdout of `javap`**. JDK versions may format sections differently. Without `-parameters`, this regular method may lack an entry storing the names above.

**`javap -v`** is useful because it inspects **the specific class file**, without relying on claims that an IDE or build script enabled the right option.

When using a JAR, you can extract or inspect the relevant class inside the JAR using your project's tools and classpath. The key is **inspecting the final artifact actually used by the application**.

## 6. Are `-g` and `-parameters` the Same?

No. This is one of the most common misunderstandings.

**`-g`** relates to debug information, such as source info, line numbers, and local variables depending on configuration. **`-g:vars`** requests debug local variable information. **`-parameters`** targets formal parameter names and the **`MethodParameters` attribute**.

| Command | Meaning | Should It Be Used to Guarantee `Parameter.isNamePresent()`? |
| --- | --- | --- |
| **`javac Example.java`** | Default compilation | No |
| **`javac -g Example.java`** | Debug information | Does not replace `-parameters` |
| **`javac -g:vars Example.java`** | Debug variable information | Does not replace `-parameters` |
| **`javac -parameters Example.java`** | Retain formal parameter names | Yes, in applicable cases |
| **`javac -g -parameters Example.java`** | Both kinds of information | Yes |

A debugger can display variable names from debug info. However, the `Parameter` API is not defined as a tool that reads the local variable table to guarantee formal parameter names.

If a program requires **`Parameter.getName()`** for a method/constructor, verify **`isNamePresent()`** on the actual class file compiled with **`-parameters`**.

## 7. Parameter Annotations Do Not Require `-parameters`

An annotation placed on a parameter declaration can exist at runtime if it has **`RetentionPolicy.RUNTIME`** and an appropriate target. It **does not require the `-parameters` flag** to store annotation values.

### Standalone Example: Synthesized Names, Yet Annotations Still Readable

Create the file **`ParameterAnnotationDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class ParameterAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface Key {
        String value();
    }

    static void lookup(@Key("user") String userId, int limit) {
    }

    public static void main(String[] args) throws Exception {
        Method method = ParameterAnnotationDemo.class
            .getDeclaredMethod("lookup", String.class, int.class);

        Parameter first = method.getParameters()[0];
        Key key = first.getAnnotation(Key.class);

        System.out.println("Name present: " + first.isNamePresent());
        System.out.println("Name: " + first.getName());
        System.out.println("Key: " + key.value());
        System.out.println("Count: " + method.getParameterCount());
    }
}
~~~

Compile **without** `-parameters`:

~~~bash
javac -encoding UTF-8 ParameterAnnotationDemo.java
java ParameterAnnotationDemo
~~~

Output:

~~~text
Name present: false
Name: arg0
Key: user
Count: 2
~~~

Why does this work?

- The formal parameter name `userId` was not stored, so reflection returns `arg0` / `present` false.
- The **`@Key("user")`** annotation has `RUNTIME` retention and `PARAMETER` target, so reflection reads **`Key.value() = "user"`**.
- `Method.getParameterCount()` is still 2; it does not need names to count parameters.
- Compiling with `-parameters` changes name metadata, and is not a prerequisite for storing the `Key` annotation.

**Additional note:** an annotation attached to a parameter's **type use** may require **`getAnnotatedParameterTypes()`**; do not confuse parameter declaration metadata with type-use metadata.

## 8. Generics, Varargs, and Name Metadata Are Orthogonal Aspects

Consider the method:

~~~java
static <T> void send(
        java.util.List<T> items,
        String... tags) {
}
~~~

This is an illustrative snippet. It has two formal parameters: `items` and `tags`. **`tags`** is varargs, though the runtime signature uses the array type **`String[]`**.

### Standalone Example

Create the file **`GenericParameterDemo.java`**:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.util.List;

public class GenericParameterDemo {

    static <T> void send(List<T> items, String... tags) {
    }

    public static void main(String[] args) throws Exception {
        Method method = GenericParameterDemo.class.getDeclaredMethod(
            "send", List.class, String[].class);

        System.out.println("Method varargs: " + method.isVarArgs());

        for (Parameter parameter : method.getParameters()) {
            System.out.println(
                parameter.getName()
                + " | generic=" +
                    parameter.getParameterizedType().getTypeName()
                + " | varargs=" + parameter.isVarArgs()
                + " | named=" + parameter.isNamePresent());
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 -parameters GenericParameterDemo.java
java GenericParameterDemo
~~~

Output:

~~~text
Method varargs: true
items | generic=java.util.List<T> | varargs=false | named=true
tags | generic=java.lang.String[] | varargs=true | named=true
~~~

Explanation:

1. **`getDeclaredMethod("send", List.class, String[].class)`** relies on runtime parameter types. `List<T>` undergoes type erasure to `List`.
2. **`getParameterizedType()`** can describe **`List<T>`** based on generic signature metadata; this information is not the formal parameter name.
3. **`isVarArgs()`** at the `Method` level is `true`; at the `Parameter` level it is `true` for `tags`, the final varargs parameter.
4. **`-parameters`** makes `isNamePresent` `true` and causes the names `items`/`tags` to be present. If the flag is omitted, generic and varargs information can still be queried normally.

A method declared with **`String[] tags`** is not automatically treated as varargs simply because it takes an array. The **`String... tags`** syntax is what marks a varargs declaration.

## 9. Constructors Also Support Parameter Names

The `-parameters` option stores formal parameter metadata not only for methods, but also for constructors. **`Constructor.getParameters()`** uses the same `Parameter` type.

### Standalone Example

Create the file **`ConstructorParametersDemo.java`**:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

public class ConstructorParametersDemo {

    static final class Order {
        private final String orderId;
        private final long createdAt;

        Order(String orderId, long createdAt) {
            this.orderId = orderId;
            this.createdAt = createdAt;
        }

        String describe() {
            return orderId + "@" + createdAt;
        }
    }

    public static void main(String[] args) throws Exception {
        Constructor<Order> ctor =
            Order.class.getDeclaredConstructor(
                String.class, long.class);

        for (Parameter parameter : ctor.getParameters()) {
            System.out.println(
                parameter.getName()
                + " | " + parameter.getType().getSimpleName()
                + " | named=" + parameter.isNamePresent());
        }

        System.out.println(new Order("ORD-1", 120L).describe());
    }
}
~~~

Compile:

~~~bash
javac -encoding UTF-8 -parameters ConstructorParametersDemo.java
java ConstructorParametersDemo
~~~

Output:

~~~text
orderId | String | named=true
createdAt | long | named=true
ORD-1@120
~~~

Object-creation tools can use constructor parameter names, but **`-parameters` does not automatically enable any framework**. Each framework has its own constructor-selection, mapping, annotation, and configuration contracts.

Some constructors of inner classes, enums, or compiler-generated code may contain implicit/synthetic parameters or special metadata. For general-purpose reflection tools, do not assume every `Parameter` corresponds to a parameter directly visible in source.

## 10. Interfaces and Implementations May Hold Different Names

Java does not require formal parameter names to match between an interface and an implementing class:

~~~java
interface Handler {
    void handle(String requestId);
}

class HandlerImpl implements Handler {
    @Override
    public void handle(String traceId) {
    }
}
~~~

These are two illustrative declarations. The override signature is still valid because the parameter has the same `String` type. If both are compiled with `-parameters`, reflection on the interface method can return `requestId`, while the implementation method returns `traceId`.

### Complete Program

Create the file **`OverrideNamesDemo.java`**:

~~~java
import java.lang.reflect.Method;

public class OverrideNamesDemo {

    interface Handler {
        void handle(String requestId);
    }

    static final class HandlerImpl implements Handler {
        @Override
        public void handle(String traceId) {
        }
    }

    public static void main(String[] args) throws Exception {
        Method contract = Handler.class.getDeclaredMethod(
            "handle", String.class);

        Method impl = HandlerImpl.class.getDeclaredMethod(
            "handle", String.class);

        System.out.println(
            "Interface: " + contract.getParameters()[0].getName());
        System.out.println(
            "Implementation: " + impl.getParameters()[0].getName());
        System.out.println(
            "Both present: " +
            (contract.getParameters()[0].isNamePresent()
             && impl.getParameters()[0].isNamePresent()));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 -parameters OverrideNamesDemo.java
java OverrideNamesDemo
~~~

Output:

~~~text
Interface: requestId
Implementation: traceId
Both present: true
~~~

This is a practical issue when designing a binding framework: if parameter names carry business meaning, you must define **which `Method` is the source of metadata**—the interface or the implementation. Reflection does not automatically rename the implementation's parameter to the interface's, nor does it treat differing names as an override error.

## 11. `-parameters` Is a Compile-Time Flag, Not a Runtime Flag

If you compile module A with `-parameters`, but module B is already a JAR without name metadata, when A reflects on B's classes it can still get **`isNamePresent() = false`**. A's flag does not modify B's class files.

There is no JVM runtime flag that turns a class without formal parameter names into one with real names. To obtain library B's names, the metadata must exist in artifact B or come from another framework-supported mapping source.

That is why multi-module builds must identify **which module produces the classes containing the methods/constructors whose names are read**. Enabling the flag on the wrong module will not fix the problem.

## 12. Configuring `javac` and Build Systems

With `javac`:

~~~bash
javac -encoding UTF-8 -parameters Example.java
~~~

With a **Maven Compiler Plugin** version supporting the `parameters` configuration, you can use this illustrative XML snippet in a valid `pom.xml`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

Choose an appropriate plugin version and verify that the configuration actually applies to the module containing the source.

With Gradle Groovy DSL, an example `JavaCompile` configuration:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
~~~

This is a **Groovy DSL snippet**, not Kotlin DSL; `build.gradle.kts` syntax differs. Specific Gradle or plugin versions may require adjustments to fit your project environment.

**IDE and CI:** if your IDE uses a different compiler or configuration from the official pipeline, build results may differ. Place compiler arguments in the official build system and verify the final artifact.

**JARs and transformations:** bytecode processing, shading, minification, or obfuscation can affect metadata. Verify the final published class files, rather than merely trusting that the initial command had `-parameters`.

## 13. Verifying the Right Artifact

A QA process can follow these steps:

1. Clean-build the module that actually declares the methods needing names.
2. Use **`javap -v`** to inspect `MethodParameters` of the built class.
3. Run reflection tests against **the exact class** used in production.
4. Check names and **`isNamePresent()`** for critical methods and constructors.
5. Also test the packaged JAR if bytecode processing occurs.
6. If metadata is missing, check compiler args, build cache, multi-module setup, and classpath.
7. Do not infer from `arg0` that a class was compiled with a particular compiler; check `isNamePresent`.

An illustrative method can require metadata right at initialization:

~~~java
static void requireParameterNames(
        java.lang.reflect.Executable executable) {
    for (java.lang.reflect.Parameter p : executable.getParameters()) {
        if (!p.isNamePresent()) {
            throw new IllegalStateException(
                "Missing parameter names for " +
                executable.getName() +
                "; compile declaring class with -parameters");
        }
    }
}
~~~

This makes sense when the system **requires** real names for binding. You should not necessarily apply it to every third-party method, since many APIs do not need to retain parameter names.

## 14. Handling Missing Metadata

If names are only for display, a clear fallback:

~~~java
static String displayName(
        java.lang.reflect.Parameter p, int index) {
    return p.isNamePresent()
        ? p.getName()
        : "parameter#" + index;
}
~~~

If a framework uses names to map input data by key, it is better to **raise a configuration error** or require explicit mapping rather than silently treating `arg0` as an author-chosen name.

A binding policy may specify names through an explicit framework-supported configuration annotation. Follow the contract of that specific framework rather than assuming all libraries use `-parameters` identically.

**Note on API changes:** renaming a formal parameter does not directly affect positional Java method calls, but it can affect a name-based framework. If the name is part of an external contract, document and test it.

## 15. Do Not Confuse Metadata with Validation

A method declares parameter **`age`** and is compiled with `-parameters`. Java still does not automatically check that `age` is non-negative.

~~~java
static void register(int age) {
    if (age < 0) {
        throw new IllegalArgumentException(
            "age must not be negative");
    }
}
~~~

This is an illustrative method. The **`if` condition** enforces the check; the name `age` in class-file metadata is not a validator.

Do not assume a framework automatically performs mapping or validation just because `getName()` returns `customerId`. Metadata is **data for tools to use**, not a runtime hook activated by default.

Identifier names should also never contain secrets; parameter names can be inspected by anyone reading the class file. Conversely, omitting names is **not** a security mechanism for protecting actual data values.

## 16. Edge Cases Requiring Caution

**Synthetic/implicit parameters:** some compiler-generated or processed methods/constructors may have extra formal parameters or special flags. Use **`isImplicit()`**, **`isSynthetic()`**, and **`isNamePresent()`** for their intended purposes; they do not mean the same thing.

**Instance methods:** the normal **`this`** receiver is not a separate `Parameter` entry in an instance method's signature. `getParameters()` describes formal parameters and does not automatically add `this` to the list.

**Overloads:** `getDeclaredMethod` uses the method name and types like `String.class`, `int.class` to find the right overload. It does not select an overload by names like `accountId` or `sequence`.

**Generics:** `Parameter.getType()` returns a runtime `Class`, which may have type arguments erased; `getParameterizedType()` can describe `List<T>` from the generic signature. `-parameters` does not replace generic metadata.

**Varargs:** `String...` is represented at runtime as `String[]` plus the varargs flag. Do not mistake a single varargs parameter for multiple `Parameter` objects.

**Lambda/synthetic methods:** details of compiler-generated methods should not become a public contract based on parameter names. Names may depend on how the compiler emits bytecode.

**Records on newer JDKs:** records (finalized in Java 16) have their own metadata for record components. Do not treat record component names as proof that all ordinary Java constructors/methods are compiled with `-parameters`.

**Obfuscation:** class-file processing tools may rename or strip metadata. Verify the final artifact when an application depends on parameter names.

## 17. Common Mistakes and Fixes

| Misconception | Reality | How to Handle It |
| --- | --- | --- |
| Source names are always accessible via reflection | `.class` files may not retain names | Enable `-parameters` |
| `getName()` returns `null` when names are missing | It may return `arg0`/`arg1` | Check `isNamePresent` |
| Names starting with `arg` prove synthesized names | Authors can write a parameter named `arg0` | Do not guess from string prefixes |
| `-g:vars` replaces `-parameters` | Debug metadata and `MethodParameters` differ | Use the right flag |
| `-parameters` is a JVM runtime option | It is a `javac` compile-time flag | Set it on the compile task |
| Enabling the flag in the app gives dependency JARs names | Metadata belongs to each class file | Check/adjust the library's build |
| Parameter names are used to select overloads | Method name and parameter types decide | Query by exact signature |
| Interfaces and implementations must share names | Overriding does not depend on formal parameter names | Define a policy for which `Method` to read |
| Annotations require `-parameters` | Retention/target are independent | Read annotations via the appropriate API |
| `getType()` gives full `List<String>` | Generic type arguments may be erased | Use `getParameterizedType` |
| `-parameters` stores all local variables | Only formal parameters use this mechanism | Do not use `Parameter` for locals |
| `-parameters` performs validation | Adds no checking logic | Write code or configure a validation framework |
| Having build config present is enough | The final artifact may differ | Inspect with `javap` and reflection |
| Formal parameter names are always part of the API contract | Java normally calls positionally | Document if binding relies on names |

## 18. Practice Exercises

**Exercise 1.** For the method **`void send(String topic, int retries)`** compiled with `-parameters`, what do `getName()`/`isNamePresent()` typically return?

**Answer:** `topic`/`true` and `retries`/`true`.

**Exercise 2.** For the same method compiled without the flag, what does standard `javac` produce?

**Answer:** `arg0`/`false` and `arg1`/`false`; the types `String`/`int` do not change.

**Exercise 3.** Does using only `-g:vars` guarantee `isNamePresent` is `true`?

**Answer:** no; debug information does not replace `MethodParameters` metadata.

**Exercise 4.** An app enables `-parameters`, but a library JAR lacks formal parameter names. Can the app read the JAR's source names via its own flag?

**Answer:** no; you must inspect and rebuild the library's artifact.

**Exercise 5.** Why can `@Key("user")` be read even when `Parameter.getName()` returns `arg0`?

**Answer:** annotations with `RUNTIME` retention and parameter name metadata are two independent mechanisms.

**Exercise 6.** How many `Parameter` objects does `send(List<T> items,String... tags)` have? What is the runtime type of `tags`?

**Answer:** two `Parameter` objects; `tags` is `String[]` and has the varargs flag.

**Exercise 7.** An interface declares `requestId` and its implementation declares `traceId`. Is the Java override valid?

**Answer:** yes; formal parameter names are not part of the override relationship.

**Exercise 8.** A system requires real names for binding, yet `isNamePresent` is `false`. Should it proceed with `arg0` or throw an error?

**Answer:** unless the framework has an explicit positional-binding contract, it should fail fast or require explicit mapping.

**Exercise 9.** Which tools should be used to confirm metadata on the final class file?

**Answer:** `javap -v` and a reflection test running against the exact class file actually used.

**Exercise 10.** Does storing the parameter name `age` automatically block `-1`?

**Answer:** no. Actual validation code is required.

## Summary

**`javac -parameters`** saves the formal parameter names of methods and constructors in the class file via **`MethodParameters`** metadata. Reflection **`Parameter.getName()`** can return the real name when metadata is present; **`isNamePresent()`** reports whether it is. When names are missing, `getName()` can still return `arg0`/`arg1`, while `isNamePresent()` is `false`.

This option **does not** replace `-g`, does not retroactively fix precompiled dependencies, does not alter method signatures or argument passing, does not store all local variables, and does not automatically perform validation. To use it safely in modern Java: **enable `-parameters` on the right module when needed, verify the final artifact, distinguish real names from synthesized names, and define clear fallbacks and contracts**.