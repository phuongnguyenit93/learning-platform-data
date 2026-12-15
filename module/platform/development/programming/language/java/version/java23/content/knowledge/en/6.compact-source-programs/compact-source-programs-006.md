# Rules for Selecting `main` and Instantiating Objects on Launch

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Compact Source Programs.
>
> **Objective:** understand which `main` method the launcher selects when multiple valid forms exist, when an instance of the launch class must be created, class/object initialization order, and errors caused by signatures or constructors. Apply these rules to **compact source files** and **ordinary classes** using a modern JDK.
>
> **Knowledge Milestone:** 29/11/2026. The feature originally named *Implicitly Declared Classes and Instance Main Methods* was prototyped in **Java 23** (JEP 477, third preview). Through Java 24 (JEP 495, fourth preview), it became **Compact Source Files and Instance Main Methods**, a **standard feature starting in Java 25** (JEP 512). When writing new code on JDK 25/26/27, **do not use `--enable-preview` just to use `void main()` or compact source files**. Study the Java 23 preview mechanism only to explain history, not by applying old preview instructions to modern projects.

## 1. `main` Is an Entry Point, Not Necessarily `public static void main(String[] args)`

In traditional Java, learners usually start with:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chào");
    }
}
~~~

This style **remains completely valid and useful** for large applications. However, starting in Java 25, a class can also have an entry method like:

~~~java
class Hello {
    void main() {
        System.out.println("Xin chào");
    }
}
~~~

And a compact source file `Hello.java` can even omit the class declaration altogether:

~~~java
void main() {
    System.out.println("Xin chào");
}
~~~

Although the syntax is shorter, **Java still has a real class at runtime**. In a compact file, the compiler declares an *implicit* (implicitly declared) class, and the launcher applies `main` selection rules, creates an object if `main` is an instance method, and only then executes the method body.

**Separate two questions:**

1. **Which method is selected?** Checks name, accessibility, return type, and parameter list; prioritizes the `String[]` version.
2. **How is that method invoked?** If `static`, invokes it on the class. If **instance**, creates an object of the launch class via a no-argument constructor and invokes it on that object.

Current specification basis: [JLS Java SE 27 §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4).

## 2. What Conditions Must a Valid `main` Satisfy for Launcher Selection?

Per JLS §12.1.4, a **candidate main method** in the selected launch class/interface must satisfy all of these conditions:

- Name is **exactly** `main` (Java is case-sensitive).
- Returns **`void`**.
- Has **one parameter of type `String[]`/`String...`** or **no parameters**.
- Access level is `public`, `protected`, or **package-private** (no modifier written); **not `private`**.
- Can be `static` **or an instance method** (without `static`).
- May declare `throws`; this does not disqualify it as a candidate.
- The method can be **declared in the class** or **inherited** under Java member rules, except in the compact source file case which must directly declare a `main` candidate.

### Quick Check Table

| Declaration in Suitable Class | Candidate? | Explanation |
| --- | --- | --- |
| `public static void main(String[] args)` | **Yes** | Traditional form |
| `static void main(String... args)` | **Yes** | Varargs `String...` has same parameter type as `String[]` array |
| `protected static void main()` | **Yes** | `static`, no parameters, non-`private` |
| `void main(String[] args)` | **Yes** | Instance method with parameter |
| `void main()` | **Yes** | Instance method without parameters |
| `public void main() throws Exception` | **Yes** | `throws` is permitted |
| `private static void main(String[] args)` | **No** | `private` is not selected |
| `private void main()` | **No** | `private` is not selected |
| `static int main(String[] args)` | **No** | Returns `int` instead of `void` |
| `void Main()` | **No** | Name differs from `main` |
| `void main(int[] args)` | **No** | Wrong parameter type |
| `void main(String first)` | **No** | Single `String` parameter, not `String[]` |
| `void main(String[] a, String[] b)` | **No** | Has two parameters |

**Do not confuse ordinary method overloading with entry points:** you can define `main(int x)` as a valid helper in Java, but the launcher **does not select** it as an entry point. Similarly, a `private main` method can be called from code inside the class, yet is not a candidate in the launch protocol.

`String... args` and `String[] args` have the **same signature** for this purpose; you cannot declare two overloads differing only between `...` and `[]`. Nor can `static void main()` and `void main()` coexist in the same class, since Java does not permit overloading differing only by the `static` modifier.

## 3. `main` Selection Algorithm: `String[]` Parameter Comes First

The JLS defines an order **checking method signatures**, not declaration order in the file:

1. Look for a **candidate `main` with one `String[]` parameter** (equivalent to `String...`). If found, **select that method**.
2. Otherwise, look for a **parameterless candidate `main`**. If found, **select that method**.
3. If no candidate exists, **launch fails**; the exact launcher error message may vary by JDK.
4. After selection: if `static`, call directly; if **instance**, create an object and then call it.

~~~text
                  Class/interface selected to run
                              │
                 Valid main(String[]) exists?
                     ┌────────┴────────┐
                    YES                NO
                     │                  │
             Select main(String[])  Valid main() exists?
                                    ┌──┴──┐
                                   YES    NO
                                    │      │
                              Select main() Error
                     └──────────────┘
                              │
                      Is main static?
                         ┌────┴────┐
                        YES        NO
                         │          │
                   Call directly  Create instance
                                   via () constructor
                                        │
                                    Call main
~~~

**There is no “static beats instance” rule.** For example, if a class contains `static void main()` and `void main(String[] args)`, the launcher selects **instance `main(String[])`**, because the parameterized version takes precedence.

This priority **does not** depend on the variable name `args`, the actual number of arguments passed by the user, method declaration order, or `public` vs. package-private modifier.

### 3.1. Important Example: Parameterized Instance Beats Parameterless Static

Create `Priority.java`:

~~~java
public class Priority {
    static {
        System.out.println("1. static initializer");
    }

    Priority() {
        System.out.println("2. constructor");
    }

    static void main() {
        System.out.println("KHONG CHAY: static main()");
    }

    void main(String[] args) {
        System.out.println("3. instance main(String[])");
        System.out.println("arguments=" + args.length);
    }
}
~~~

Using JDK 25+:

~~~bash
javac --release 25 Priority.java
java Priority mot hai
~~~

Output:

~~~text
1. static initializer
2. constructor
3. instance main(String[])
arguments=2
~~~

Explanation: both `main` methods are candidates, but the one accepting `String[]` **has higher priority**. Because the selected one is **non-static**, the launcher must instantiate a `Priority` via the no-argument constructor. That is why the `constructor` line appears. The `KHONG CHAY` line never appears on this run.

### 3.2. Conversely: Parameterized Static Beats Parameterless Instance

Create `StaticWins.java`:

~~~java
public class StaticWins {
    static {
        System.out.println("1. static initializer");
    }

    StaticWins() {
        System.out.println("KHONG CHAY: constructor");
    }

    static void main(String[] args) {
        System.out.println("2. static main(String[])");
        System.out.println("arguments=" + args.length);
    }

    void main() {
        System.out.println("KHONG CHAY: instance main()");
    }
}
~~~

~~~bash
javac --release 25 StaticWins.java
java StaticWins mot hai
~~~

Output:

~~~text
1. static initializer
2. static main(String[])
arguments=2
~~~

`static main(String[])` is selected; the launcher **does not create `new StaticWins()`**. The class still has to be initialized (`static initializer` runs), but the **constructor and instance main do not run**.

### 3.3. When Only `main()` Exists, Where Do Arguments Go?

~~~java
public class IgnoreArguments {
    static void main() {
        System.out.println("main khong co tham so");
    }
}
~~~

~~~bash
javac --release 25 IgnoreArguments.java
java IgnoreArguments mot hai ba
~~~

Output:

~~~text
main khong co tham so
~~~

The launcher does not pass `String[]` to `main()` because its signature **has no parameters**. Passing three command-line arguments **does not cause Java to pick an invalid overload** or synthesize an array into an undeclared variable. If arguments need to be handled, declare `main(String[] args)` (or `main(String... args)`).

## 4. When Must the JVM Create an Object Before Running `main`?

For `instance main`, the launcher **creates an instance of the exact selected launch class**, not by default an instance of a superclass defining the method. Semantically, this is equivalent to a **no-argument class instance creation expression** for the launch class.

Important practical conditions:

- The selected launch class must be **instantiable** (not an abstract class or interface).
- It needs a **no-argument constructor** usable by the launch protocol, with `public`, `protected`, or package-private access; a `private` constructor does not satisfy that launcher requirement.
- If no constructor is declared in an **ordinary class**, Java normally generates a **default no-argument constructor** with access matching the class.
- If a parameterized constructor is declared, Java **does not auto-generate** a no-argument constructor. To use instance `main`, you must write an appropriate no-argument constructor yourself.
- If the constructor throws an exception, object initialization fails; the launcher cannot invoke instance `main` normally.
- For a **compact source file**, the implicit class **always has a default no-argument constructor** and **does not allow declaring any other constructor**.

### 4.1. Observing Field Initializers Before Instance `main`

Create `InstanceOrder.java`:

~~~java
public class InstanceOrder {
    static {
        System.out.println("1. class init");
    }

    String message = buildMessage();

    String buildMessage() {
        System.out.println("2. instance field initializer");
        return "Xin chao";
    }

    InstanceOrder() {
        System.out.println("3. constructor body");
    }

    void main() {
        System.out.println("4. instance main: " + message);
    }
}
~~~

~~~bash
javac --release 25 InstanceOrder.java
java InstanceOrder
~~~

Output:

~~~text
1. class init
2. instance field initializer
3. constructor body
4. instance main: Xin chao
~~~

The `class init` line belongs to **class initialization**, not proving an object was created. The `instance field initializer` and `constructor body` lines prove the launcher created an object before invoking instance `main`.

For programs with a superclass, the full sequence also includes **superclass initialization, superclass constructor**, and initializer execution rules. To interpret complex behavior, consult [JLS SE 27 §12.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4) and [§12.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.5), rather than relying on simplified diagrams.

### 4.2. Case Without a Suitable Constructor

Example `NoDefaultConstructor.java`:

~~~java
public class NoDefaultConstructor {
    public NoDefaultConstructor(String label) {
        System.out.println(label);
    }

    void main() {
        System.out.println("instance main");
    }
}
~~~

`javac` can compile the class as valid Java, but when running `java NoDefaultConstructor`, the launcher **has no way to instantiate the object via a no-argument constructor**, so **launch fails**. The compiler is under no obligation to generate `NoDefaultConstructor()` once it sees `NoDefaultConstructor(String)`.

Fix:

~~~java
public class NoDefaultConstructor {
    public NoDefaultConstructor() {
        this("default");
    }

    public NoDefaultConstructor(String label) {
        System.out.println(label);
    }

    void main() {
        System.out.println("instance main");
    }
}
~~~

Now the launcher can instantiate the object, printing `default` and then `instance main`. Do not add a no-argument constructor just to bypass an error if the class design requires mandatory arguments; in that case keep `static main(String[] args)`, validate input, and **create the instance yourself** via the proper constructor.

### 4.3. A `private` Constructor Is Not a Shortcut for the Launcher

~~~java
public class PrivateConstructor {
    private PrivateConstructor() {}

    void main() {
        System.out.println("instance main");
    }
}
~~~

In Java, a `main()` method may be a candidate, yet the launcher **cannot use a private constructor under instance-main launch rules**. Having a candidate method is insufficient; **an object must be successfully instantiated**.

If you want a utility class that cannot be instantiated, the usual approach is keeping **static `main`**, or moving the entry point to another class.

### 4.4. `private main` Is Not a Candidate

~~~java
public class PrivateMain {
    private static void main(String[] args) {
        System.out.println("Khong phai entry point");
    }
}
~~~

This declaration is syntactically valid Java, but `private main` **does not** belong to the candidate set. Running `java PrivateMain` will not select that method and will fail with a launcher message.

Distinguish **failure to find a candidate** from **failure to instantiate the selected candidate**: the two situations require different fixes.

## 5. Compact Source File: No Written Class, Yet an Object Still Exists

Starting in Java 25, a **compact source file** allows declaring methods/fields without wrapping them inside `class`. Example `Greeting.java`:

~~~java
String greeting = prepare();

String prepare() {
    System.out.println("1. tao trang thai");
    return "Xin chao tu compact source file";
}

void main() {
    System.out.println("2. instance main: " + greeting);
}
~~~

Run with JDK 25+:

~~~bash
java Greeting.java
~~~

Output:

~~~text
1. tao trang thai
2. instance main: Xin chao tu compact source file
~~~

`java Greeting.java` uses **source-file mode**: the launcher compiles the source and runs it in a single step. No class declaration is needed, yet the compiler **implicitly creates a class** containing `greeting`, `prepare()`, and `main()`; `main` is an instance method, so the launcher creates the object, initializes the field, and calls the method. This is **not** a non-Java script and not “top-level functions” callable from any file.

### 5.1. What Characteristics Does the Implicit Class Have?

Per [JLS Java SE 27 §8.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8):

- Is a **top-level final class**, in the **unnamed package** and **unnamed module**, with no user-declared class name in source.
- Directly extends `Object`, with no custom `extends` or `implements` clauses.
- Fields, methods, and member types in the file are members of the implicit class; they can have `static` or instance modifiers per normal member rules.
- **Has a default no-argument constructor**, and **cannot declare other constructors** in the compact source file.
- Must **directly declare at least one `main` candidate**; otherwise, the compiler reports an error.
- **Cannot reference the implicit class name from Java source** to write `new Greeting()`, even though the compiler/JVM may name the class after the filename as an implementation detail.
- Can use `this` in instance methods; however, this is not a public API class that other packages can import and use as a regular type.

**Distinguish source file and classfile:** `javac Greeting.java` on JDK 25+ may create `Greeting.class` by filename convention, and `java Greeting` can typically launch that classfile. This does not turn the implicit class name `Greeting` into a **valid type name callable from another source file**. JavaDoc likewise does not generate standard public class API docs for an implicit class since it cannot be referenced by name externally.

### 5.2. Why Can You Not Write a Constructor Manually in a Compact File?

A compact compilation unit **does not allow declaring constructors, instance initializer blocks, or static initializer blocks at file level**; elements like **field initialization** and methods remain usable. Without a source-level name for the implicit class, there is also no way to declare a constructor following Java naming rules like an ordinary class.

Invalid example:

~~~java
// Invalid in compact source file: no Greeting class declaration exists.
// Cannot write an explicit constructor like this.
Greeting() {
    System.out.println("Khoi tao");
}

void main() {
    System.out.println("Hello");
}
~~~

If needing to validate initialization arguments, declare constructors, inherit, or implement interfaces, **switch to an ordinary class**. Compact source files are designed for small programs and simple entry points, not tools replacing large application architecture.

### 5.3. Compact Source Files Can Still Receive Command-Line Arguments

Create `CompactArgs.java`:

~~~java
void main(String[] args) {
    System.out.println("So tham so: " + args.length);
    for (String arg : args) {
        System.out.println("> " + arg);
    }
}
~~~

~~~bash
java CompactArgs.java do xanh
~~~

Output:

~~~text
So tham so: 2
> do
> xanh
~~~

Arguments after `CompactArgs.java` are passed by the launcher into the `String[]` array of instance `main`. If `void main()` is declared instead, the app does not receive an `args` variable in the method.

### 5.4. Automatic Import of `java.base` and the `IO` API

Java 25+ compact source files **automatically import on demand public top-level types** in packages exported by module `java.base`, equivalent in effect to `import module java.base;` at the top of the file.

Thus, a compact source file can write:

~~~java
void main() {
    List<String> names = List.of("Lan", "Minh");
    LocalDate date = LocalDate.of(2026, 11, 29);
    System.out.println(names + " | " + date);
}
~~~

**without needing** `import java.util.List;` and `import java.time.LocalDate;`. This mechanism applies to **compact source files**, not every ordinary Java class.

JDK 25 also provides **`java.lang.IO`** for basic console I/O operations. Example:

~~~java
void main() {
    IO.println("Xin chao");
}
~~~

Note: `IO` is accessed as a **type in `java.lang`**; static methods of `IO` **are not automatically static-imported** in Java 25. Use `IO.println(...)` or an explicit static import if wanting to call bare `println(...)`. Do not blindly copy Java 23 preview code that relied on a different set of automatic imports.

For examples running reliably across many file types and JDKs when `IO` is not needed, `System.out.println(...)` remains a clear choice.

## 6. `main` in an Ordinary Class vs. `main` in a Compact File: Similarities and Differences

| Aspect | Ordinary Class | Compact Source File |
| --- | --- | --- |
| Has `class Name {...}` in source | **Yes** | **No**; compiler creates implicit class |
| Can pick `static main` or instance `main` | **Yes** starting in Java 25 | **Yes** starting in Java 25 |
| Prioritizes `main(String[])` before `main()` | **Yes** | **Yes** |
| Can declare custom constructors | **Yes** | **No** |
| Default no-argument constructor | If **no constructor is declared** | **Always has** default constructor |
| Can reference class by name from other source | When type is accessible | **No** |
| Can be placed in named package/module | **Yes** | Implicit class in unnamed package/module |
| Can extend or implement interfaces | Per Java rules | Implicit class declares no supertype/interfaces |
| Must have a `main` candidate in file | Not needed if class is merely a library component | **Yes**, required when compiling compact source |
| Auto-imports types from exported packages of `java.base` | **No** in general, except `java.lang` per normal rules | **Yes**, like `import module java.base;` |

**Important:** the launcher's **candidate `main` selection rules** do not apply solely to compact files; they apply to **ordinary classes** (and within spec limits, interfaces) selected as the launch point. **Generating an implicit class** is what is specific to compact source files.

## 7. Inherited `main`: Whose Method Is Picked, Which Object Is Created?

JLS §12.1.4 includes candidate methods **inherited** by the launched class/interface. Thus, a class need not declare its own `main` to be runnable if it inherits a valid candidate.

Create `Child.java`:

~~~java
class Parent {
    void main(String[] args) {
        System.out.println("Main khai bao o Parent");
        System.out.println("Object runtime: " + getClass().getSimpleName());
        System.out.println("So args: " + args.length);
    }
}

public class Child extends Parent {
    Child() {
        System.out.println("Tao Child");
    }
}
~~~

~~~bash
javac --release 25 Child.java
java Child xanh do
~~~

Output:

~~~text
Tao Child
Main khai bao o Parent
Object runtime: Child
So args: 2
~~~

**Why?** `Child` inherits instance `Parent.main(String[])`. The launcher selects **the launch class `Child`**, creates a **`Child`** object via its no-argument constructor, and invokes the inherited `main` on that object. It **does not** create `new Parent()` merely because the method was defined in `Parent`.

Candidates can also come from inherited interface default methods, though that is an advanced case governed by full Java inheritance/override rules. For real CLI programs, place an explicit entry point in the launch class so maintainers understand it easily.

**Do not apply this example to compact files:** an implicit class is `final` and cannot declare `extends`/`implements`; moreover, a compact file must directly declare its own `main` candidate under compilation rules.

## 8. Launch Order: Class Initialization Differs From Instance Creation

The workflow can be modeled conceptually as:

~~~text
Select launch class/interface
           │
           ▼
Load + link class/interface
           │
           ▼
Initialize class/interface
(static fields and static initializers;
may require initializing superclass)
           │
           ▼
Find candidate main per JLS §12.1.4
(String[] first, parameterless second)
           │
           ▼
Is selected main candidate static?
    ┌──────┴──────┐
    │             │
   YES            NO
    │             │
    │           Instantiate launch class
    │           (superclass constructors, instance
    │            field initializers, constructor body)
    │             │
    ▼             ▼
      Invoke selected main
           │
           ▼
     Program executes
~~~

This diagram is a **causal mental model**, not attempting to detail every internal JVM implementation step or the exact moment the launcher inspects `main` metadata. Per the specification, the class/interface must be initialized before invoking the candidate; for instance `main`, instantiation must succeed. Runtime errors during load/link/init/constructor **can occur before the body of `main` runs**.

### 8.1. Static `main` Does Not Mean No Class Initialization

A program with only static `main` can still print logs from a static initializer before printing from `main`. That **does not** mean the launcher created an object. Distinguish:

- **Class initialization:** static fields, static initializer blocks.
- **Object initialization:** constructor chain, instance field initializers, instance initializer blocks in ordinary classes.

Compact source files support instance field initializers, though not explicit instance initializer blocks/constructors at file level; running field initializers still happens when the implicit object is created.

### 8.2. Constructor Throws Exception: `main` Does Not Run

~~~java
public class BrokenStartup {
    BrokenStartup() {
        throw new IllegalStateException("Khong khoi tao duoc");
    }

    void main() {
        System.out.println("KHONG CHAY");
    }
}
~~~

~~~bash
javac --release 25 BrokenStartup.java
java BrokenStartup
~~~

The launcher selects instance `main()` but fails while instantiating `BrokenStartup`. The exact stack trace depends on the JDK/launcher; **the point to verify** is that `main` never prints `KHONG CHAY`. When diagnosing, do not conclude “main not found” if the error actually came from the constructor.

## 9. Direct Execution and Precompilation: Two Valid Entry Paths

With JDK 25+ and a compact file `Greeting.java`:

**Method A — run source file directly:**

~~~bash
java Greeting.java
~~~

The launcher performs source compilation in source-file mode and then launches the implicit class.

**Method B — compile classfile then run:**

~~~bash
javac --release 25 Greeting.java
java Greeting
~~~

In standard JDK implementations, the classfile name is chosen from the filename and `java Greeting` launches that result. However, **the name of the implicit class is a host-system detail**, not a type name for other Java programs to `import` or use with `new Greeting()`.

**When comparing errors across two machines, record separately:**

- `java --version` and `javac --version`; the JDK running source directly and the JDK compiling classfiles may differ.
- Target `--release` in the `javac` step, or source level/JDK when the launcher runs source directly.
- Whether `--enable-preview` was passed; for **only** the finalized Java 25 feature, it is **unnecessary**.
- Source file, command-line args, classpath/module path, dependencies, and working directory.

For example, Java 25 typically compiles classfiles with **major 69, minor 0**. Java 21/23 cannot run major 69 classfiles directly. If older runtimes must be supported, keep **ordinary class + `public static main(String[])`** and code/APIs compatible with the target `--release` level.

### Only for Understanding Java 23 History

In **JDK 23**, this mechanism was **preview** JEP 477 and required the corresponding release flags when reproducing historically. That **does not** mean `--enable-preview` must be kept on Java 25/27. If you have a classfile **depending on JDK 23 preview** with minor `65535`, a newer JVM cannot load it directly; port the source to standard syntax and **recompile** instead of patching bytecode headers.

| Release | Status of Compact/Implicit Source and Instance `main` |
| --- | --- |
| Java 21 | First preview, JEP 445 (different initial naming) |
| Java 22 | Second Preview, JEP 463 |
| Java 23 | Third Preview, JEP 477 |
| Java 24 | Fourth Preview, JEP 495 |
| **Java 25** | **Standard feature**, JEP 512 |
| Java 26/27 | **Standardized** feature per target JLS/JDK |

## 10. Common Errors and Fixes

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| `void main()` fails to compile on JDK 21 | Instance main was preview in older releases and standard from 25 | For new projects use JDK 25+; if JDK 21 is required, use traditional entry point |
| `java App` reports no main | No valid candidate (wrong name/structure/visibility/signature) | Check `void`, name `main`, empty or `String[]` params, non-`private` |
| `private void main()` in compact file causes compile error | Implicit class must declare a **candidate main**; `private` is excluded | Change to package-private/public/protected and check signature |
| `static void main()` is not called despite being declared | A higher-priority `main(String[])` candidate exists | Inspect all overloads; confirm `String[]` is chosen first |
| `main()` does not receive CLI arguments | `main()` has no parameter to accept `String[]` | Use `main(String[] args)` or `main(String... args)` |
| Instance main selected yet app fails to run | Cannot instantiate object: missing/inaccessible no-arg constructor, abstract class, constructor exception | Check constructor and init logs, or pick a static entry point |
| Saw static initializer run and assumed launcher created object | Class static initialization differs from object construction | Log separately in constructor/instance field initializer |
| Cannot declare `Greeting()` in compact file | Implicit class has no source-level name and forbids explicit constructors | Switch to an ordinary class |
| Other source cannot access compact file's `Greeting` type | Implicit class cannot be named in Java source | Use an ordinary class with explicit name and access |
| `List` works in compact file yet errors in ordinary class | Implicit `java.base` import applies only to compact files | Add `import java.util.List;` in the ordinary class |
| Java 25+ errors on bare `println(...)` | No automatic static import of `IO.println` in standard form | Use `IO.println(...)` or `System.out.println(...)` |
| JDK 25 artifact fails on JVM 23 | Classfile major 69 is newer than runtime | Use runtime 25+, or downgrade source/APIs and target appropriately |

### Quick Diagnostic Checklist

1. Record `java --version`, `javac --version`, and the full launch command.
2. Identify the **initial class**: source file `App.java` run directly or class name `App` run from classpath?
3. List all declared or inherited `main` methods.
4. Eliminate methods that are **not candidates** per the Section 2 table.
5. Select `main(String[])` first; otherwise `main()`.
6. If instance `main`, check the **no-argument constructor**, accessibility, superclasses, and initialization exceptions.
7. Verify expected output in order: static initializer → object creation (if any) → main.
8. For compact files, verify **no explicit constructor**, at least one `main` candidate, and Java 25+ target.

## 11. When Should Compact Source Files Be Used?

**Use them** for initial lessons, algorithm experiments, small utilities, single-file examples, testing APIs, or ad hoc tools not needing package/module structure or DI frameworks.

**Move to ordinary classes/packages** when a program has reusable APIs, needs custom constructors, inheritance/interfaces, multiple modules, complex dependency graphs, package naming, multi-component test fixtures, or aims to publish a library.

Example evolving from compact file:

~~~java
String greeting = "Xin chao";

void main() {
    System.out.println(greeting);
}
~~~

to explicit class:

~~~java
public final class GreetingApp {
    private final String greeting = "Xin chao";

    public static void main(String[] args) {
        new GreetingApp().run(args);
    }

    private void run(String[] args) {
        System.out.println(greeting);
    }
}
~~~

The second style works across many older Java environments (when chosen APIs and `--release` are also compatible), and cleanly separates the `static` entry point from instance state/behavior.

**Do not interpret “compact” as speed optimization**: the feature primarily reduces boilerplate syntax for small programs. There is no guarantee that the same algorithm runs faster, uses less RAM, or starts faster solely by omitting the class declaration.

## 12. Hands-On Exercises With Expected Answers

### Exercise A — Predict Which `main` Is Called

Create `ExerciseA.java`:

~~~java
public class ExerciseA {
    static void main() {
        System.out.println("STATIC");
    }

    void main(String[] args) {
        System.out.println("INSTANCE " + args.length);
    }
}
~~~

Run `java ExerciseA xanh do` on JDK 25+. **Prediction:** `INSTANCE 2` because the `String[]` variant takes precedence. Verify by adding a log in the constructor to observe the instance actually being created.

### Exercise B — Flipping Priority via Signature

Create `ExerciseB.java`:

~~~java
public class ExerciseB {
    static void main(String[] args) {
        System.out.println("STATIC " + args.length);
    }

    void main() {
        System.out.println("INSTANCE");
    }
}
~~~

Run with one argument. **Prediction:** `STATIC 1`, no instantiation needed. Explain why that **does not** prove Java always prioritizes `static`.

### Exercise C — Distinguishing Field Initializer From `main`

Create compact file `ExerciseC.java`:

~~~java
String state = initialize();

String initialize() {
    System.out.println("FIELD");
    return "ready";
}

void main() {
    System.out.println("MAIN " + state);
}
~~~

Run `java ExerciseC.java` on JDK 25+. **Prediction:** two lines `FIELD` then `MAIN ready`. Explain why the implicit class needs an object for instance methods.

### Exercise D — Failure to Instantiate Object

Create an ordinary class with `void main()` and a sole constructor `App(String name)`. Compile and then run: record the symptom. Add a suitable no-argument constructor and run again. State the difference between **missing candidate** and **missing constructor**.

### Exercise E — Private Error

Compare two cases:

- An ordinary class having **only** `private static void main(String[] args)`.
- A compact source file having **only** `private void main()`.

The first case can compile yet has no launchable candidate; the second violates the requirement that **an implicit class must directly declare a candidate main**. Distinguish build-step errors from launcher-step errors.

### Self-Check Questions

- Which parameter forms count as `main` candidates?
- If both `static void main()` and `void main(String[] args)` exist, which runs? Why?
- Can `main(String[])` and `main(String...)` be declared together as two overloads?
- Are `public` and `static` still required in Java 25+?
- Why does a class with instance `main` need a no-argument constructor?
- When a `main` is inherited, which class's object does the launcher create?
- Does a compact source file truly have no class?
- In a compact file, why cannot you write custom constructors?
- How do `java Greeting.java` and `javac Greeting.java` followed by `java Greeting` differ in workflow?
- Why not use a Java 23 preview classfile directly on a Java 27 JVM?

## 13. Official Sources for Per-Release Verification

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): standardized in JDK 25.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): Java 23 milestone for historical understanding, not a protocol requiring preview flags on newer JDKs.
- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): Java 24 phase.
- [JLS Java SE 27 §12.1.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4): candidate rules, `String[]`-first selection, static call vs. instantiation.
- [JLS Java SE 27 §8.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8): implicit class, default constructor, unnamed package/module.
- [JLS Java SE 27 §12.4–12.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4): class initialization and object creation.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): writing/running compact files, `java.lang.IO`, `java.base` auto-import, `main` selection rules.
- [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html): preview scope in Java 23.
- [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) and [javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): source/class launch selection and target release selection.

> **Takeaway:** choose `main` by **valid signature, prioritizing `String[]` before parameterless**; distinguish `static` from **instance** to decide whether to create an object; understand constructors/field initializers can fail **before `main` runs**; and use the feature **standardized in JDK 25** instead of retaining Java 23 preview configurations.
