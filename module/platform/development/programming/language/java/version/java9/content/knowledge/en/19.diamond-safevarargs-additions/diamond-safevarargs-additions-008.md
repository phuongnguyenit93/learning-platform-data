# Checking the Language Level to Avoid Confusion with Newer Syntax

## Objective

After this lesson, you will be able to:

- Distinguish the running JDK version, the compiler version, and the Java language level that source code is allowed to use.
- Choose the appropriate Java level when compiling an example involving Generics and type inference.
- Recognize syntax or APIs added after Java 9, even when a newer JDK is installed on the machine.
- Use `javac --release` to check syntax, bytecode, and the Java SE API of a target version.
- Read compile errors to determine whether code uses newer syntax or an API unavailable in the target version.

## 1. Why check the language level?

A machine may have JDK 17, 21, or newer installed, yet a project must remain compatible with Java 9. If you simply run `javac` with the latest JDK, the compiler may accept syntax added after Java 9. That code may fail to compile when built with JDK 9 or when a lower compatibility level is configured.

There are three versions to distinguish:

| Concept | Meaning | How to check |
|---|---|---|
| JDK/compiler version | Version of the toolchain used for compilation | `javac -version` |
| Runtime version | Version of the JVM running the program | `java -version` |
| Target/release level | Java version with which source and output must be compatible | The `--release` flag in the compile command or build configuration |

For example, `javac 24` can compile source targeting Java 9 using `--release 9`. In that case, the newer compiler enforces Java 9 restrictions. This does not mean the program has been tested on a Java 9 JVM; to test actual runtime behavior, you must run on the target JVM.

**Rule:** the JDK version installed on the machine does not automatically determine the Java version a project supports. The compatibility level must be declared and verified explicitly.

## 2. Generics syntax changes across versions

Generics were introduced in Java 5. Type inference syntax was added incrementally, so you need to know exactly which syntax is present in the Java level being used.

| Version | Generics-related addition | Example |
|---|---|---|
| Java 5 | Generic type declarations and type parameters | `List<String>` |
| Java 7 | Diamond operator in object creation | `new ArrayList<>()` |
| Java 9 | Diamond operator permitted with anonymous classes | `new Formatter<>() { ... }` |
| Java 10 | Local variable type inference with `var` | `var names = new ArrayList<String>();` |

### 2.1. Generic types and the diamond operator

Explicit generic type declaration:

~~~java
List<String> names = new ArrayList<String>();
~~~

Starting in Java 7, the diamond operator `<>` lets the compiler infer type arguments from context:

~~~java
List<String> names = new ArrayList<>();
~~~

In this example, the target type `List<String>` lets the compiler infer the created object as `ArrayList<String>`. The diamond operator only shortens the type arguments on the right-hand side; the variable still has an explicit generic type.

### 2.2. Diamond operator with anonymous classes: Java 9

Java 9 permits using the diamond operator when creating an anonymous class. Example:

~~~java
abstract class Formatter<T> {
    abstract T format(T value);
}

Formatter<String> formatter = new Formatter<>() {
    @Override
    String format(String value) {
        return value.trim().toUpperCase();
    }
};
~~~

The compiler infers the type argument as `String` from the target type `Formatter<String>`. This syntax is not supported at source level Java 8; when Java 8 compatibility is needed, write the type argument explicitly:

~~~java
Formatter<String> formatter = new Formatter<String>() {
    @Override
    String format(String value) {
        return value.trim().toUpperCase();
    }
};
~~~

Both forms use an anonymous class, but only the form using diamond inside the anonymous class requires language level Java 9 or later.

### 2.3. `var` is Java 10, not Java 9

Java 10 added local variable type inference:

~~~java
var names = new ArrayList<String>();
names.add("Java");
~~~

The compiler infers the local variable type as `ArrayList<String>`. `var` does not remove Generics: the type argument `String` still defines the list's element type.

`var` is only for local variables with an initializer. Do not use it to declare fields, method parameters, or method return types. A type cannot be inferred from a `null` initializer.

The following snippet is invalid at the Java 9 level:

~~~java
var names = new ArrayList<String>();
~~~

If the project requires Java 9, use an explicit variable type:

~~~java
List<String> names = new ArrayList<>();
~~~

## 3. Distinguishing language syntax from Java APIs

Not every version-related error is a syntax error. A program can use valid Java 9 syntax while calling an API that appeared only in Java 10 or Java 11.

Example:

~~~java
List<String> names = List.of("An", "Binh");
~~~

`List.of(...)` is a static factory method added to `java.util.List` in Java 9. This is a standard library API, not a new operator or Generics syntax. The method uses generic type inference to create a `List<String>` from the input elements. The returned list is unmodifiable: mutating operations such as `add` or `remove` are unsupported.

Another example:

~~~java
String clean = input.strip();
~~~

`String.strip()` was introduced in Java 11. If the target is Java 9, this API does not exist. For an example needing Java 9 compatibility, `trim()` can be used when `trim`'s whitespace-handling semantics are appropriate. The two methods are not completely equivalent: `strip` uses Unicode's whitespace definition, whereas `trim` removes characters with code points no greater than U+0020.

Classify the error before fixing it:

- **Syntax/language error:** the compiler does not recognize the source construct at the selected release level, e.g. `var` with `--release 9`.
- **API error:** the syntax is valid, but the method or class does not exist in the Java SE API of that release, e.g. `List.of` with `--release 8` or `String.strip` with `--release 9`.
- **Dependency error:** a third-party library used by the project requires a newer Java version. `--release` cannot automatically downgrade the bytecode or APIs of that dependency.

## 4. Using `javac --release` to verify

Since JDK 9, `javac` provides the `--release N` option. This is the recommended option when compiling for a specific Java version.

~~~bash
javac --release 9 -Xlint:all -d out src/Java9GenericLevelDemo.java
java -cp out Java9GenericLevelDemo
~~~

With `--release 9`, the compiler checks:

1. **Syntax/language:** only accepts features from Java 9 or earlier.
2. **Bytecode:** produces class files compatible with Java 9.
3. **Java SE API:** only allows public APIs present in Java SE 9.

To check Java 8 compatibility, use `--release 8`; to test `var` syntax, use `--release 10` or a newer level.

### 4.1. Why are `-source` and `-target` insufficient?

Separate options:

~~~bash
javac -source 9 -target 9 Example.java
~~~

`-source` restricts source syntax, while `-target` selects the bytecode format. When using them with a newer JDK, the compiler can still see the Java SE API of the installed JDK. Consequently, source code might call an API newer than Java 9 and compile successfully, only to fail when run on Java 9.

`--release 9` combines restricting the language, bytecode, and Java SE API of the target release, making it better suited for compatibility checks. You do not need to combine `--release` with `-source` or `-target`; the compiler does not allow using these options together.

Note: `--release` only controls the Java SE API provided by the compiler. It does not validate third-party library versions, OS environment, reflective access, or runtime behavior of the whole application. Dependencies and runtime still need to be tested separately.

### 4.2. Checking compiler and runtime

~~~bash
javac -version
java -version
~~~

The two commands can give different outputs if the machine has multiple JDKs or PATH points to two different installations. With Gradle or an IDE, check the JDK actually used by the Gradle daemon or build tool; the output of `java -version` in a terminal does not necessarily represent the IDE's JVM.

`--release` requires a compiler from JDK 9 or later. JDK 8 does not recognize this option. If using JDK 9+ to generate Java 8 output, you can specify `--release 8`.

## 5. Complete example: checking Java 9 and Java 10

Create the file **Java9GenericLevelDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class Java9GenericLevelDemo {

    static abstract class Formatter<T> {
        abstract T format(T value);
    }

    public static void main(String[] args) {
        // Diamond operator has existed since Java 7.
        List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Binh");
        System.out.println(names);

        // List.of is a Java 9 API returning an unmodifiable list.
        List<String> immutableNames = List.of("An", "Binh");
        System.out.println(immutableNames);

        // Diamond with anonymous classes is supported since Java 9.
        Formatter<String> formatter = new Formatter<>() {
            @Override
            String format(String value) {
                return value.trim().toUpperCase();
            }
        };
        System.out.println(formatter.format("  java 9  "));
    }
}
~~~

Compile targeting Java 9:

~~~bash
javac --release 9 -d out Java9GenericLevelDemo.java
java -cp out Java9GenericLevelDemo
~~~

Exact output:

~~~text
[An, Binh]
[An, Binh]
JAVA 9
~~~

If you compile this same file with `--release 8`, the compiler reports errors because `List.of` does not yet exist in the Java 8 API and diamond with anonymous classes is not supported at source level 8.

Create the file **VarLevelDemo.java** to check Java 10:

~~~java
import java.util.ArrayList;

public class VarLevelDemo {
    public static void main(String[] args) {
        var names = new ArrayList<String>();
        names.add("Java");
        System.out.println(names);
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 -d out VarLevelDemo.java
java -cp out VarLevelDemo
~~~

Exact output:

~~~text
[Java]
~~~

If you run the compile command with `--release 9`, source code using `var` will not compile. When Java 9 is required, write the variable type explicitly.

## 6. Verification workflow when reading or writing examples

1. **Identify the target version.** Read the project configuration, deployment requirements, or runtime environment that must be supported.
2. **Check the JDK actually used to build.** Inspect the compiler, Gradle/IDE JVM, and toolchain if configured.
3. **Inspect suspect syntax.** Determine which version introduced the feature; do not rely on whether a newer compiler accepts it.
4. **Check APIs.** Look up the version where each invoked method or class appeared. Older syntax can still call a newer API.
5. **Compile with the target `--release`.** For example, use `--release 9` for Java 9.
6. **Test on the target runtime when possible.** Compiling with the right release is important evidence, though it does not replace real-environment testing.
7. **State versions clearly in documentation.** If an example requires Java 10 or later, state that explicitly rather than labeling it Java 9.

## 7. Common errors and how to fix them

| Symptom | Common cause | How to fix |
|---|---|---|
| `var` is not recognized | Source level lower than Java 10 | Use an explicit type or raise release to 10+ |
| Diamond in anonymous class is not supported | Source level Java 8 or earlier | Use explicit type arguments or set release to 9+ |
| `List.of` not found | Target API lower than Java 9 | Use a collection creation method matching the target API or raise release |
| `String.strip` not found | Target API lower than Java 11 | Choose an available API with appropriate semantics |
| Build succeeds but older runtime fails with `NoSuchMethodError` | Code or dependency calls an API absent on the runtime | Check release/API and dependencies against the exact target |
| Terminal compiles fine but IDE build fails | Terminal and IDE use different JDKs or settings | Synchronize the Gradle JVM, toolchain, and compiler release |

Do not solve errors merely by upgrading the installed JDK if the project requirement remains Java 9. First identify which feature or API the code uses and the actual compatibility level needed.

## 8. Checklist

- [ ] Identified the Java release the project needs to support.
- [ ] Distinguished JDK compiler version from runtime version.
- [ ] Did not use `var` in source requiring Java 9.
- [ ] Understood that the regular diamond operator dates from Java 7 and diamond with anonymous classes dates from Java 9.
- [ ] Checked the version of APIs such as `List.of` and `String.strip`.
- [ ] Compiled using `javac --release N` with the right N.
- [ ] Checked dependencies and target runtime when needed.
- [ ] Documented examples state the exact required Java version.
