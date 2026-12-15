# Rules for Selecting main When Multiple Eligible Methods Exist

> **Chapter:** Main Methods  
> **Version:** Java 25 (JDK 25, official feature — no `--enable-preview` required).  
> **Focus:** Which `main` method the Java launcher selects when a class or compact source file has multiple methods named `main`, including `static`, instance, parameterized, and parameterless forms.

## 1. Problem Statement

A Java 25 class can simultaneously contain two valid methods for starting program execution:

~~~java
class TwoMains {
    static void main() {
        System.out.println("main khong tham so");
    }

    void main(String[] args) {
        System.out.println("main co tham so: " + args.length);
    }
}
~~~

When compiled and run:

~~~bash
javac TwoMains.java
java TwoMains alpha beta
~~~

Output:

~~~text
main co tham so: 2
~~~

Noticeably: **Java selects the instance method with `String[]`, even though the class also has a `static main()` method**. The selection rule is not based on how "traditional" the signature is or any priority for `static`. This behavior is specified in **Java Language Specification (JLS) 25, §12.1.4**.

Before practicing, check your tools:

~~~bash
java --version
javac --version
~~~

Both must report feature release **25**. The examples in this lesson use **compact source files and instance main methods** finalized in Java 25 (JEP 512), without using older preview forms or preview activation flags.

**Learning objectives:** know which methods qualify as candidates, understand the selection order when multiple candidates exist, explain when the launcher must create an object, and distinguish situations where code fails to compile from situations where compilation succeeds but launching fails.

## 2. Which main Methods Are Considered Candidates?

According to JLS 25 §12.1.4, a method named `main` declared in or **inherited by** the launched class/interface is considered a *candidate main method* when it simultaneously satisfies:

1. Return type is `void`.
2. Access level is `public`, `protected`, or **package-private** (no modifier written). `private` is invalid as an entry point.
3. Parameter list is **one** `String[]` (including the `String...` syntax) or **no** parameters.
4. The method may be `static` or **instance**. A `throws` clause is still permitted.

Summary table:

| Illustrative signature | Candidate in Java 25? | Why? |
|---|---|---|
| `public static void main(String[] args)` | Yes | Common form, returns `void` and takes `String[]` |
| `static void main(String... args)` | Yes | `String...` is represented by `String[]` |
| `protected void main(String[] args)` | Yes | Instance method, `protected` access |
| `void main(String[] args)` | Yes | Instance method, package-private |
| `public static void main()` | Yes | Static, no parameters |
| `void main()` | Yes | Instance, no parameters |
| `private static void main(String[] args)` | No | `private` is not an allowed access level |
| `private void main()` | No | `private` does not qualify |
| `static int main(String[] args)` | No | Return type is not `void` |
| `void main(Object[] args)` | No | `Object[]` is not `String[]` |
| `void main(String arg)` | No | Takes a single `String`, not an array |
| `void main(String[] args, int code)` | No | Two parameters |

There are **12 forms** in total when combining the three valid access levels, two `static`/instance options, and two parameter forms. You can write `String...` instead of `String[]` in the parameterized group, but this is not an additional signature kind that can overload with `String[]`.

**Distinguishing candidates from ordinary method calls:** Java still lets you declare `private void main()` or `int main(int n)` to use as ordinary methods; they simply are **not** valid entry points. The launcher only considers the candidate set.

## 3. Selection Rule: Prioritize Parameters, Then Consider static/instance

When the class/interface designated as the starting point has multiple candidates:

1. **Is there a `void main(String[] args)` (or `String... args`) candidate?** Select that method.
2. **If not**, look for a `void main()` candidate and select that method.
3. After selection: if it is `static`, invoke it directly; if it is **instance**, create an instance of the launched class using a no-argument constructor and invoke the method on that instance.
4. If there is no candidate, or the required instance cannot be created, the program does not launch successfully.

~~~mermaid
flowchart TD
    A["Class selected to run\njava ClassName / java File.java"] --> B{"Candidate main(String[])\nor main(String...) exists?"}
    B -->|Yes| C["Select main(String[])"]
    B -->|No| D{"Candidate main() exists?"}
    D -->|Yes| E["Select main()"]
    D -->|No| X["No valid main\n→ launch error"]
    C --> F{"Selected method is static?"}
    E --> F
    F -->|Yes| G["Invoke directly"]
    F -->|No| H["Create instance of launched class\nusing no-arg constructor"]
    H --> I{"Instance creation succeeded?"}
    I -->|Yes| J["Invoke main on instance"]
    I -->|No| X
~~~

**There is no "static before instance" ordering.** Between the two different parameter forms, the `String[]` form is prioritized. An `instance main(String[])` method can be selected before `static main()`.

| `main(String[])` candidate present? | `main()` candidate present? | Launcher selects |
|---|---|---|
| Yes — static | No | Static `main(String[])` |
| Yes — instance | No | Instance `main(String[])`, must create object |
| Yes — static | Yes — instance | Static `main(String[])` |
| Yes — instance | Yes — static | **Instance `main(String[])`** |
| No | Yes — static | Static `main()` |
| No | Yes — instance | Instance `main()` |
| No | No | Error: no suitable entry point |

All examples in the table assume the class and constructor are valid for the selected branch. This priority applies after Java has identified **candidates** based on name, return type, access level, and parameters.

### How Are Command-Line Arguments Passed?

With the command:

~~~bash
java TwoMains red blue
~~~

The launcher receives two arguments `red` and `blue`. If `main(String[] args)` is selected, the method receives an array with `args.length == 2`. If only `main()` exists, the invoked method **does not receive the array**; passing extra tokens after the class name does not turn `main()` into a parameterized method.

## 4. Example A — Static main(String[]) Beats Instance main()

Save as `StaticArgsWins.java`:

~~~java
class StaticArgsWins {
    public static void main(String[] args) {
        System.out.println("static String[]: " + args.length);
    }

    void main() {
        System.out.println("instance no-args");
    }
}
~~~

Run:

~~~bash
javac StaticArgsWins.java
java StaticArgsWins one two three
~~~

Output:

~~~text
static String[]: 3
~~~

The class has both `public static void main(String[])` and `void main()`. The form taking `String[]` is prioritized; the JVM does not need to create an instance because the selected method is `static`.

## 5. Example B — Instance main(String[]) Beats Static main()

Save as `InstanceArgsWins.java`:

~~~java
class InstanceArgsWins {
    static void main() {
        System.out.println("static no-args");
    }

    void main(String[] args) {
        System.out.println("instance String[]: " + String.join(",", args));
    }
}
~~~

Run:

~~~bash
javac InstanceArgsWins.java
java InstanceArgsWins apple pear
~~~

Output:

~~~text
instance String[]: apple,pear
~~~

This example clears up the most common misconception: the presence of a `static` method **does not guarantee** the launcher will choose it. Only when no candidate taking `String[]` exists does the launcher consider `main()`.

## 6. Example C — Two Valid Instance main Methods

Save as `BothInstance.java`:

~~~java
class BothInstance {
    private final String message = "instance da duoc tao";

    void main() {
        System.out.println("no-args: " + message);
    }

    protected void main(String... args) {
        System.out.println("varargs: " + args.length + " - " + message);
    }
}
~~~

Run:

~~~bash
javac BothInstance.java
java BothInstance A B
~~~

Output:

~~~text
varargs: 2 - instance da duoc tao
~~~

`String... args` has the same parameter type as `String[] args` in the method signature, so it takes priority over `main()`. The class has an implicit no-argument constructor, so the launcher can create an object and invoke the selected instance method.

### Difference from Two Methods with Duplicate Signatures

The following snippet **does not compile** (place it separately in `DuplicateSignature.java` to observe the error):

~~~java
class DuplicateSignature {
    static void main(String[] args) {}

    void main(String... args) {}
}
~~~

Both have the signature `main(String[])`; Java does not allow overloading solely by changing `static`/instance or changing array syntax to varargs. The error occurs in **`javac`**, before the launcher entry-point selection phase even begins.

## 7. Example D — Parameterless main() Only

Save `NoArgOnly.java`:

~~~java
class NoArgOnly {
    void main() {
        System.out.println("main() instance");
    }
}
~~~

Run:

~~~bash
javac NoArgOnly.java
java NoArgOnly alpha beta
~~~

Output:

~~~text
main() instance
~~~

This is a completely valid Java 25 entry point. The launcher creates an instance and calls `main()`. The tokens `alpha beta` are command-line arguments that `main()` does not directly receive; if the application needs to process arguments, declare `main(String[] args)` instead.

For a small startup program without arguments, `static void main()` is also valid:

~~~java
class StaticNoArg {
    static void main() {
        System.out.println("static main()");
    }
}
~~~

Run `javac StaticNoArg.java` and then `java StaticNoArg`; the output is `static main()`. No object instantiation is required on this `static` branch.

## 8. Example E — Private main(String[]) Excluded from Candidate Set

Save `PrivateArgsIgnored.java`:

~~~java
class PrivateArgsIgnored {
    private static void main(String[] args) {
        System.out.println("private String[]");
    }

    static void main() {
        System.out.println("package-private no-args");
    }
}
~~~

Run:

~~~bash
javac PrivateArgsIgnored.java
java PrivateArgsIgnored hidden
~~~

Output:

~~~text
package-private no-args
~~~

Even though the class contains `main(String[])`, it is **not considered** because it has `private` access. The remaining candidate is `static void main()`, so the launcher selects the parameterless method. Avoid writing too many `main` overloads with different access levels in real code because readers can easily misidentify the program's starting point.

If there is only a single `private static void main(String[] args)` method and no other candidate, `javac` can still compile the class, but the `java` command cannot launch it as an entry point.

## 9. Example F — Inheriting main Can Affect Selection

JLS 25 does not restrict candidates to methods written directly in the initial class: **an inherited method can also be a candidate**.

Create `InheritedEntry.java`:

~~~java
class BaseEntry {
    protected void main(String[] args) {
        System.out.println("inherited String[]: " + args.length);
    }
}

class InheritedEntry extends BaseEntry {
    static void main() {
        System.out.println("declared static no-args");
    }
}
~~~

Run:

~~~bash
javac InheritedEntry.java
java InheritedEntry X Y
~~~

Output:

~~~text
inherited String[]: 2
~~~

The `protected void main(String[])` method inherited from `BaseEntry` has valid access and is selected before the subclass's `static void main()`. The launcher creates an **instance of `InheritedEntry`**, then invokes the inherited method on that instance.

Similarly, an interface's `default void main(String[] args)` can be a candidate if the launched class inherits that method without signature conflicts. This follows Java's general method inheritance rules, not a special launcher mechanism for interfaces.

**Preventive practice:** if the application is a large CLI, avoid accidentally inheriting a `main` with a different parameter form from a superclass/interface; give the entry point an explicit signature and test launching the exact class intended to start.

## 10. How Does a Class's Constructor Affect Instance main?

When selecting an **instance `main`**, the Java launcher must create an instance of **the class chosen for launching**, using an accessible no-argument constructor. That class is not necessarily the class declaring the `main` method if the method is inherited.

### Successful Case

Save `ConstructedEntry.java`:

~~~java
class ConstructedEntry {
    ConstructedEntry() {
        System.out.println("constructor");
    }

    void main() {
        System.out.println("instance main");
    }
}
~~~

Run `javac ConstructedEntry.java` then `java ConstructedEntry`:

~~~text
constructor
instance main
~~~

This is a case where a package-private no-argument constructor successfully constructs the object. If `static main` were selected, the launcher would not have to instantiate an object under this rule.

### Case Where a Prioritized Candidate Exists but an Instance Cannot Be Created

Save `InaccessibleConstructor.java`:

~~~java
class InaccessibleConstructor {
    private InaccessibleConstructor() {
        System.out.println("private constructor");
    }

    void main(String[] args) {
        System.out.println("instance String[]");
    }

    static void main() {
        System.out.println("static fallback?");
    }
}
~~~

Compile and attempt to run:

~~~bash
javac InaccessibleConstructor.java
java InaccessibleConstructor demo
~~~

`javac` accepts the two overloads with different parameters. At launch time, the launcher **selects instance `main(String[])` first**, then fails to instantiate the object via a valid no-argument constructor because that constructor is `private`. The program **fails to launch**; it does not fall back to `static main()`. The exact error message depends on the launcher/JDK implementation.

Rule to remember: **candidate selection happens before instantiation**, and an instantiation failure does not cause the launcher to pick the second candidate.

If you write a class that only has parameterized constructors:

~~~java
class RequiresArgument {
    RequiresArgument(String name) {}

    void main() {
        System.out.println("will not launch");
    }
}
~~~

The class lacks a no-argument constructor, so `main()` cannot be successfully invoked by the launcher as an instance entry point. When complex object construction is truly needed, create an explicit `static` entry point to build dependencies yourself, or design an appropriate no-argument constructor.

## 11. Java 25 Compact Source Files Also Follow This Rule

Java 25 supports **compact source files** (JEP 512, finalized), allowing file-level field and method declarations without writing `class`. The compiler generates an implicit class in the unnamed package; this class has a default no-argument constructor.

Save `CompactSelection.java`:

~~~java
void main() {
    IO.println("compact no-args");
}

void main(String[] args) {
    IO.println("compact String[]: " + args.length);
}
~~~

Run directly:

~~~bash
java CompactSelection.java a b c
~~~

Output:

~~~text
compact String[]: 3
~~~

Because the compact source file has both candidates, the launcher still prioritizes `main(String[])`. No `--enable-preview` is needed on Java 25. In a compact source file, public types exported by `java.base` are imported automatically; `IO` in `java.lang` is also ready to use.

A compact source file containing only:

~~~java
void main() {
    IO.println("Hello Java 25");
}
~~~

can also be run via `java HelloCompact.java` (if saved as `HelloCompact.java`). This simple form is suited for examples, small utilities, or introductory guides. For applications with multiple classes, packages, dependency injection, or reusable libraries, explicit class/package declarations remain useful for managing architecture.

### Distinguishing Running Source vs. Running Compiled Classes

With `java CompactSelection.java a b`, the launcher compiles the source code to run it, without requiring the learner to compile beforehand. With `javac CompactSelection.java` followed by `java CompactSelection a b`, you compile first and run the generated class. In both cases, the language rules for selecting `main` are identical.

Place independent examples in **separate files**, running each with its corresponding file/class name. If you accidentally run an old class in another directory or with the wrong classpath, you might think the wrong `main` method was selected.

## 12. Invalid Situations and Common Confusions

| Symptom | Cause | Interpretation / Fix |
|---|---|---|
| `java` reports no entry point found | No `main` returning `void` with valid parameter type and access | Add a valid `main()` or `main(String[])` |
| `private main(String[])` exists, yet launcher picks `main()` | Private methods are not candidates | Use `public`/`protected`/package-private if meant to be an entry point |
| `static main()` does not run despite being in the class | A higher-priority `main(String[])` candidate exists | Inspect all overloads and inherited methods |
| Runtime error creating instance | Selected candidate is an instance method, but no usable no-arg constructor exists | Fix the constructor or choose a `static` entry point design |
| `javac` reports duplicate method | `String[]` and `String...` have the same signature; `static`/instance do not create separate overloads | Keep only one `main(String[])` per signature |
| `javac` reports conflicting return types | Invalid overload/override under Java method rules | Read compile errors before considering launcher behavior |
| `void main(Object[] args)` is not selected | `Object[]` is not `String[]` | Use `String[]` or no parameters |
| Command-line arguments do not appear in output | `main()` was selected and does not receive `args` | Use `main(String[] args)` and process the array |
| Same code selects a different `main` on another JDK | Different JDK version or language level/toolchain configuration | Verify `java --version`, `javac --version`, IDE/CI |
| Compiled and ran, seeing stale output | Running an un-recompiled class file or wrong classpath | Recompile the right file and run the right class |

Some errors are unrelated to `main` selection rules: `ClassNotFoundException`, `UnsupportedClassVersionError`, and incorrect classpath or module-path must be resolved at the class-loading/version layer before reasoning about entry points.

### Compilation Errors Independent of Launcher Selection

You cannot declare two methods differing only in return type:

~~~java
class InvalidReturnOverload {
    void main() {}
    int main() { return 1; } // Compile error: duplicate signature
}
~~~

Nor can `static` be used as the sole differentiator of a signature:

~~~java
class InvalidStaticOverload {
    static void main() {}
    void main() {} // Compile error: duplicate signature
}
~~~

The examples above are **intentionally invalid** to separate language overload rules from launcher entry-point selection rules. Do not include them in a test project that needs to compile cleanly.

## 13. Verification Workflow and Exercises

### 13.1. A Repeatable Test Workflow

For each example:

1. Save the source into the file named in the lesson.
2. Verify both `java --version` and `javac --version` are JDK 25.
3. Run `javac TenLop.java`; distinguish compiler errors (no new class file) from launcher errors.
4. Run `java TenLop` with sample arguments; record the exact output lines.
5. If two candidates exist, manually apply the rule **`String[]` first, `main()` second**; only then consider whether a constructor is needed.
6. If a method is not a candidate, exclude it before comparing priorities.

### 13.2. Predict the Output: Three Exercises

**Exercise 1:** File `CaseOne.java`:

~~~java
class CaseOne {
    protected static void main() {
        System.out.println("A");
    }

    void main(String[] args) {
        System.out.println("B:" + args.length);
    }
}
~~~

Predict what `java CaseOne x y` prints?

**Exercise 2:** File `CaseTwo.java`:

~~~java
class CaseTwo {
    private void main(String... args) {
        System.out.println("A");
    }

    protected void main() {
        System.out.println("B");
    }
}
~~~

Predict what `java CaseTwo input` prints?

**Exercise 3:** File `CaseThree.java`:

~~~java
class CaseThree {
    CaseThree() {
        System.out.println("constructed");
    }

    static void main(String[] args) {
        System.out.println("static");
    }

    void main() {
        System.out.println("instance");
    }
}
~~~

Predict whether `java CaseThree test` creates an object?

<details>
<summary>Self-check hints</summary>

- **Exercise 1:** Prints `B:2`. The candidate taking `String[]` is an instance method and is selected even though `main()` is static.
- **Exercise 2:** Prints `B`. `main(String...)` has `private` access so it is excluded; `protected void main()` is selected.
- **Exercise 3:** Prints `static`, **no object is created** by the `main` invocation mechanism. The selected method is `static main(String[])`, so the constructor is not called just to run the entry point.

</details>

### 13.3. Conceptual Check Questions

1. Why can `instance main(String[])` be invoked before `static main()`?
2. When both `String[]` and `String...` appear in two `main` overloads, why does the compiler reject it immediately?
3. Why is `private static void main(String[])` not considered a candidate while `protected void main()` is?
4. For an instance `main` inherited from a superclass, which class does the launcher instantiate?
5. Why does a failure when calling the no-argument constructor not cause the launcher to fall back to trying `static main()`?
6. When converting a small Java 25 program to a compact source file, do the `main` selection rules differ from explicit classes?

## 14. Recommendations for Real-World Applications

For simple command-line/console programs or Java 25 learning examples, `void main()` in a compact source file is very concise. When an application takes command-line arguments, use `void main(String[] args)` or `static void main(String[] args)` depending on the design.

For large projects, libraries, server applications, or programs requiring compatibility with multi-version toolchains, choose **one clear entry point** and avoid unnecessary `main` overloads. The `public static void main(String[] args)` form remains easy to recognize for many tools and readers; it is **not replaced or deprecated** in Java 25.

Do not treat changing the `main` signature as an automatic solution for other topics such as AOT cache, `ScopedValue`, the Key Derivation Function API, or JFR. Those features belong to separate programming/operational areas; this lesson only describes **how Java selects and invokes the entry point**.

## 15. Official Documentation

- [Java SE 25 JLS §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): defines candidates, `main(String[])` / `main()` priority, static/instance invocation, and handling instantiation failures.
- [Oracle JDK 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): source-file mode examples, compact source files, implicit classes, and how the launcher chooses `main`.
- [OpenJDK JEP 512 — Simple Source Files and Instance Main Methods](https://openjdk.org/jeps/512): design rationale and status of the feature finalized in JDK 25.
- [Java SE 25 JLS §8.4.2 — Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2): why `String[]` and `String...` do not create two distinct overloads.

> **Remember:** Java 25 selects a **candidate `main(String[])`/`main(String...)` before `main()`**, regardless of `static` or instance. Once an instance method is selected, the launcher must create an instance of the launched class using a no-argument constructor; if that fails, it does not switch to another overload.
