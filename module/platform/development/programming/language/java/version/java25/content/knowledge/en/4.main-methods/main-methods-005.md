# Access Modifiers and Inheritance of the main Method

## 1. Why Relearn the Rules of main in Java 25?

For many years, most Java documentation started with:

~~~java
public class App {
    public static void main(String[] args) {
        System.out.println("Hello!");
    }
}
~~~

This style **remains valid, fully supported, and appropriate for modern projects**. However, it is **no longer the only form** that the Java launcher can use to start a program.

Starting in **Java 25**, JEP 512 (*Compact Source Files and Instance Main Methods*) has been finalized as an official feature. It allows a program to have a `main` method that is an **instance method** or a `static method`, optionally without parameters and without requiring `public`. At the same time, `main` can be **inherited** from a superclass or even be a `default method` from an interface.

This lesson belongs to the **Main Methods** chapter in the **JAVA_VERSION_JAVA25** module. The goal is to understand **the access scope and inheritability of `main`** as specified by Java 25, rather than relying on older explanations that applied only to earlier Java versions. Other Java 25 features such as compact source files, module imports, flexible constructors, `ScopedValue`, the KDF API, AOT cache, or JFR remain useful in modern applications, though they are not the focus of this lesson.

### Learning Objectives

By the end of this lesson, learners can:

1. Identify which `main` methods qualify for Java 25 to launch.
2. Distinguish `public`, `protected`, *package-private*, and `private` with respect to entry points.
3. Explain the difference between `static main` and **instance main**, especially object creation before invoking an instance method.
4. Predict whether the launcher will select `main(String[] args)` or `main()` if both exist.
5. Run a subclass when `main` is **inherited**, **overridden**, or **hidden**.
6. Distinguish an instance `main` inherited from a **superclass** versus from an **interface's `default` method**.
7. Identify situations where compilation succeeds yet the launcher fails due to a missing entry point or inability to instantiate.
8. Write examples and test suites with JDK 25 **without needing** `--enable-preview`.

> **Scope:** this lesson uses the official syntax and rules of **Java SE 25**, specifically JLS §12.1.4 and JEP 512. Guides from the Java 21–24 *preview* period or old `main` selection orders are not used as rules for Java 25.

## 2. main Is an Entry Point, Not a Syntactically Special Kind of Method

A method named `main` still obeys standard Java language rules regarding:

- **Signature:** name and parameter types determine overloading.
- **Return type:** an entry point must return `void`.
- **Access scope:** `public`, `protected`, package-private, or `private`.
- **Classification:** `static` belongs to the class; instance methods belong to objects.
- **Inheritance, overriding, and hiding:** general class/interface rules apply.
- **Compile errors:** Java does not permit two methods with the same signature differing only in `static` or return type.

What is special lies in the **launch protocol**: when running `java TenLop`, the launcher must find an eligible method and decide how to invoke it.

Two concepts should be kept separate:

| Concept | Meaning |
| --- | --- |
| Valid method at Java source level | Code compiles cleanly, even if it cannot be used as an entry point |
| **Candidate/launchable main** | A `main` matching the pattern that the Java 25 launcher searches for and invokes |
| **Initial class** | The class/interface specified for the launcher to start, e.g., `java Runner` |
| **Inherited main** | A `main` method that the initial class obtains through valid inheritance |
| **Selected main** | One specific candidate chosen according to Java 25's priority order |

Therefore, a class containing only `private void main()` can still be **valid Java source**, but choosing that class as the startup program will fail if no other candidate `main` exists.

## 3. Complete Rules for a Candidate main in Java 25

According to JLS Java SE 25 §12.1.4, `main` is a **candidate** when it meets **all** requirements:

1. The method name is `main`.
2. The return type is `void`.
3. It has **no parameters** or exactly **one `String[]` parameter**; the `String...` syntax represents the same array parameter type.
4. Its access scope is `public`, `protected`, or **package-private** (no access modifier written).
5. It can be **`static` or instance**.
6. It can be declared directly or **validly inherited** by the initial class/interface.

No special `throws` rule applies; a candidate can declare `throws IOException` or `throws Exception` under normal Java rules.

### Table of 12 Basic main Forms

Multiplying the three valid access levels by two `static/instance` choices and two parameter forms:

| Access level | Static/instance | Example signature | Candidate in Java 25? |
| --- | --- | --- | --- |
| `public` | static | `public static void main(String[] args)` | Yes |
| `public` | static | `public static void main()` | Yes |
| `public` | instance | `public void main(String[] args)` | Yes |
| `public` | instance | `public void main()` | Yes |
| `protected` | static | `protected static void main(String[] args)` | Yes |
| `protected` | static | `protected static void main()` | Yes |
| `protected` | instance | `protected void main(String[] args)` | Yes |
| `protected` | instance | `protected void main()` | Yes |
| package-private | static | `static void main(String[] args)` | Yes |
| package-private | static | `static void main()` | Yes |
| package-private | instance | `void main(String[] args)` | Yes |
| package-private | instance | `void main()` | Yes |

`String... args` is accepted in place of `String[] args` on the parameterized rows, but **does not create an additional distinct overload signature**.

### Ineligible Forms

| Declaration | Compiles? | Usable as entry point? | Reason |
| --- | --- | --- | --- |
| `private static void main(String[] args)` | Yes | **No** | `private` is not a candidate access level |
| `private void main()` | Yes in an explicit class | **No** | `private` is not a candidate access level |
| `static int main(String[] args)` | Yes | **No** | Returns `int` instead of `void` |
| `void main(String name)` | Yes | **No** | Not `String[]` |
| `void main(String[] args, int code)` | Yes | **No** | Two parameters |
| `void Main(String[] args)` | Yes | **No** | Java is case-sensitive |
| `void main(Object[] args)` | Yes | **No** | `Object[]` differs from `String[]` |
| `void main(List<String> args)` | Yes if properly imported | **No** | Incorrect parameter type |

**Short rule:** `private` is immediately excluded from the candidate set; the launcher does not elevate a private method's access to make it an entry point.

## 4. Practicing Each Access Level

The following examples are **standalone files**. Create each file with the exact name below and run it with **JDK 25**.

### 4.1. public main

File `PublicMain.java`:

~~~java
public class PublicMain {
    public static void main(String[] args) {
        System.out.println("public static main");
    }
}
~~~

Run:

~~~bash
java PublicMain.java
~~~

Output:

~~~text
public static main
~~~

This is the familiar form. It is useful when you need an entry point with a clear class name, compatible with many build tools, IDEs, and frameworks.

### 4.2. protected instance main

File `ProtectedMain.java`:

~~~java
class ProtectedMain {
    protected void main(String[] args) {
        System.out.println("protected instance: " + args.length);
    }
}
~~~

Run:

~~~bash
java ProtectedMain.java a b
~~~

Output:

~~~text
protected instance: 2
~~~

The class `ProtectedMain` is **not `public`**, and `main` is **not `static`**. Java 25 can still launch it under the new protocol.

### 4.3. package-private main

File `PackageMain.java`:

~~~java
class PackageMain {
    void main() {
        System.out.println("package-private instance main");
    }
}
~~~

Run:

~~~bash
java PackageMain.java
~~~

Output:

~~~text
package-private instance main
~~~

Omitting an access modifier means **package-private**, not `private`. The Java launcher can accept this candidate, even though another class in a different package would not be allowed to call the method under normal Java access rules.

### 4.4. private main Is Ineligible

File `PrivateMain.java`:

~~~java
class PrivateMain {
    private void main() {
        System.out.println("Không phải launchable main");
    }
}
~~~

With an explicit class, the snippet above can be compiled:

~~~bash
javac --release 25 PrivateMain.java
~~~

However, running:

~~~bash
java PrivateMain
~~~

will fail at the **launch step** because there is no valid `main` candidate. The exact error message depends on the JDK build, so do not write tests asserting on exact message wording.

**Key distinction to remember:** the compiler allows a `private main` method as an ordinary class member; the Java launcher is under no obligation to treat it as an entry point.

## 5. How Do Static main and Instance main Differ?

### Static main

~~~java
class StaticProgram {
    static void main(String[] args) {
        System.out.println("Chạy mà không cần new");
    }
}
~~~

`static main` belongs to the class, so the launcher **does not have to create an instance** to invoke it. This makes sense when a class lacks a no-argument constructor or should not be instantiated just to run the application.

### Instance main

~~~java
class InstanceProgram {
    private final String label;

    InstanceProgram() {
        label = "đã chạy constructor";
    }

    void main(String[] args) {
        System.out.println(label);
        System.out.println("Số đối số: " + args.length);
    }
}
~~~

Run `java InstanceProgram.java mot hai`. Before calling `main`, the launcher must create an instance of the **initial class** using a usable no-argument constructor; field initializers and the constructor run as in normal object creation.

Output:

~~~text
đã chạy constructor
Số đối số: 2
~~~

`InstanceProgram` can use fields and call instance methods without making every member `static`. That is why instance `main` is useful for small programs with local state.

### Constructor Rules

If the launcher has selected an **instance main**, it must be able to create an instance of the initial class:

- Class has a usable no-argument constructor: can launch.
- Class declares no constructors: usually has a **default constructor** if it is a normal explicit class; verify appropriate accessibility.
- Class has only parameterized constructors: the launcher cannot supply arguments, so launching will fail.
- An `abstract` class cannot be instantiated directly to invoke an instance `main`.
- If the constructor throws an exception, the program can fail **before `main` runs**.
- A non-static inner class requires an enclosing instance, so it is not suitable for a standard instance entry point.

For clear and portable entry points across environments, provide a **non-private** no-argument constructor when using an instance `main`. Do not rely on implementation details or special reflective behavior of a particular JDK for private constructors.

File `NoDefaultConstructor.java` illustrates a failing launch case:

~~~java
class NoDefaultConstructor {

    NoDefaultConstructor(String config) {
        System.out.println(config);
    }

    void main() {
        System.out.println("Không chạy được theo giao thức instance");
    }
}
~~~

`javac --release 25 NoDefaultConstructor.java` can **compile successfully**. `java NoDefaultConstructor` cannot instantiate the object as required by the launcher.

**On the other hand:** if a class only has `static void main()`, the absence of a zero-argument constructor does not prevent the launcher from invoking the static method.

## 6. How Java 25 Selects main When Multiple Overloads Exist

A class can declare **both** `main(String[] args)` and `main()`. Java 25 allows this because their signatures differ.

**Priority order in Java 25:**

1. Look for a candidate `main` with **one `String[]` parameter**.
2. If none exists, look for a candidate `main` **with no parameters**.
3. If the selected method is **static**, invoke it directly.
4. If the selected method is **instance**, create an instance of the initial class and invoke it.
5. If no candidate is found or the required instance cannot be created, launching fails.

Crucial point: **priority is by parameter form, not static before instance**.

~~~mermaid
flowchart TD
    A[Launch initial class] --> B{Candidate main with String[] exists?}
    B -- Yes --> C[Select main String[]]
    B -- No --> D{Parameterless candidate main exists?}
    D -- Yes --> E[Select main()]
    D -- No --> F[Launch fails]
    C --> G{Static method?}
    E --> G
    G -- Yes --> H[Invoke main directly]
    G -- No --> I[Create instance via zero-arg constructor]
    I --> J{Instance created?}
    J -- Yes --> K[Invoke instance main]
    J -- No --> F
~~~

### 6.1. Instance main(String[]) Beats static main()

File `Selection.java`:

~~~java
class Selection {

    static void main() {
        System.out.println("static main không tham số");
    }

    void main(String[] args) {
        System.out.println("instance main(String[]): " + args.length);
    }
}
~~~

Run:

~~~bash
java Selection.java A B
~~~

Output:

~~~text
instance main(String[]): 2
~~~

Even though `static main()` exists, the launcher selects **instance `main(String[])`** because it has the array parameter. The default constructor of `Selection` allows object creation.

### 6.2. Static main(String[]) Beats instance main()

File `Selection2.java`:

~~~java
class Selection2 {

    void main() {
        System.out.println("instance main()");
    }

    static void main(String[] args) {
        System.out.println("static main(String[]): " + args.length);
    }
}
~~~

Run `java Selection2.java x` and get:

~~~text
static main(String[]): 1
~~~

### 6.3. Overloads Cannot Differ Solely by static/instance

The following snippet **cannot compile**:

~~~java
class InvalidDuplicate {
    static void main(String[] args) {}
    void main(String[] args) {}
}
~~~

The two declarations have the **same signature**; Java does not allow them to coexist even though one is static and one is instance. Similarly, `main(String[] args)` and `main(String... args)` **also have the same signature**, and cannot serve as two independent overloads.

### 6.4. Behavior Is Not "Whichever main Appears First in the Source File"

When running `java SomeClass`, the entry point is the **initial class** chosen by the launcher. When running `java SomeFile.java`, Java's source-file mode selects a class according to launcher rules for that source file. Do not use a single file containing multiple top-level classes to test inheritance/selection and guess which class gets launched; in the inheritance examples below, we **compile first and explicitly invoke the subclass**.

## 7. main Can Be Inherited from a Superclass

Java 25 allows the launcher to find a candidate `main` declared in the **initial class or inherited by that class**.

To avoid confusion with how source-file mode picks a class in a multi-class file, the exercises use `javac` and `java Child` separately.

### 7.1. Inheriting Instance main(String[])

File `BaseProgram.java`:

~~~java
class BaseProgram {

    protected void main(String[] args) {
        System.out.println("Base instance main: " + args.length);
    }
}
~~~

File `ChildProgram.java`:

~~~java
class ChildProgram extends BaseProgram {
    // Does not declare main
}
~~~

Compile and run:

~~~bash
javac --release 25 BaseProgram.java ChildProgram.java
java ChildProgram a b c
~~~

Output:

~~~text
Base instance main: 3
~~~

Explanation:

1. The initial class is `ChildProgram`, not `BaseProgram`.
2. `ChildProgram` **inherits** `protected void main(String[])` from the superclass.
3. The launcher selects the inherited candidate with `String[]`.
4. The launcher creates an **instance of `ChildProgram`**, not a bare `BaseProgram`.
5. The inherited method body runs on the `ChildProgram` object.

This is **ordinary method inheritance**, not a special rule exclusive to `main`.

### 7.2. Overriding Instance main

Modify `ChildProgram.java`:

~~~java
class ChildProgram extends BaseProgram {

    @Override
    public void main(String[] args) {
        System.out.println("Child override main: " + args.length);
    }
}
~~~

Run again:

~~~bash
javac --release 25 BaseProgram.java ChildProgram.java
java ChildProgram X
~~~

Output:

~~~text
Child override main: 1
~~~

`@Override` lets the compiler verify that the subclass method truly overrides a matching method from the superclass. Since the parent method is `protected`, the child can widen it to `public`. The child **cannot reduce visibility** from `protected` to package-private or `private`.

### 7.3. Note When Declaring a Same-Named main with Different Parameters

Suppose Base has `main(String[])`, and Child only declares `main()`:

~~~java
class BaseWithArgs {
    protected void main(String[] args) {
        System.out.println("Inherited args main");
    }
}

class ChildWithNoArgs extends BaseWithArgs {
    static void main() {
        System.out.println("Own no-args main");
    }
}
~~~

Compile `ChildWithNoArgs.java` containing the two classes above:

~~~bash
javac --release 25 ChildWithNoArgs.java
java ChildWithNoArgs test
~~~

Output:

~~~text
Inherited args main
~~~

Child has its own `main()` candidate **and** the inherited `main(String[])` candidate. Java 25 **prioritizes the `String[]` form**, regardless of whether that method was declared directly in Child or inherited.

**Do not conclude:** "a `main` method placed in a subclass always beats a `main` method in the superclass." Selection still depends on signature and overriding/hiding.

## 8. Inheriting Static main and the Concept of Method Hiding

A `static` method can be **inherited** from a superclass if access/inheritance rules allow it, but when a subclass declares a static method with the **same signature**, it is called **method hiding**, not overriding.

### 8.1. Running an Inherited Static main

File `StaticParent.java`:

~~~java
class StaticParent {

    public static void main(String[] args) {
        System.out.println("Static parent: " + args.length);
    }
}
~~~

File `StaticChild.java`:

~~~java
class StaticChild extends StaticParent {
    // Inherits static main
}
~~~

Compile and run:

~~~bash
javac --release 25 StaticParent.java StaticChild.java
java StaticChild a b
~~~

Output:

~~~text
Static parent: 2
~~~

The launcher can use the `static main(String[])` candidate **inherited** by Child. It invokes the static method without creating an instance of `StaticChild`.

### 8.2. Child Hides Parent's Static main

Modify `StaticChild.java`:

~~~java
class StaticChild extends StaticParent {

    public static void main(String[] args) {
        System.out.println("Static child: " + args.length);
    }
}
~~~

When running `java StaticChild a`:

~~~text
Static child: 1
~~~

That is **hiding**: there is no virtual dispatch like instance overriding. Both parent and child have separate static methods, and static method resolution at the Java level depends on the reference type.

To see the difference from overriding, look at:

~~~java
StaticParent parentReference = new StaticChild();
parentReference.main(new String[]{"x"}); // Valid syntax, but should not be used
~~~

Calling a static method through an instance variable **does not turn static dispatch into polymorphism**. The compiler resolves based on the static type of `parentReference`, so it calls `StaticParent.main`; in real code, write `StaticParent.main(...)` to avoid confusion.

### 8.3. Cannot Switch static to instance to Override the Same Signature

The following is a compile error:

~~~java
class ParentStatic {
    static void main(String[] args) {}
}

class ChildInstance extends ParentStatic {
    void main(String[] args) {}  // Compile error
}
~~~

Conversely, using `static` to "hide" an instance method with the same signature is also forbidden by Java. When designing a class hierarchy, keep the static/instance classification consistent if redefining a method with the same signature.

### Quick Comparison

| Characteristic | Instance main | Static main |
| --- | --- | --- |
| Can be inherited from superclass? | Yes, if Java inheritance rules allow | Yes, if Java inheritance rules allow |
| When subclass redefines same signature | **Overrides** | **Hides** |
| Virtual dispatch? | Yes | No |
| Launcher must create instance when selected? | Yes | No |
| Uses object state via `this`? | Yes | No |
| Can method be `final`? | Yes, prevents overriding | Yes, prevents hiding under Java rules |

## 9. How Do Protected and Package-Private Affect Inheritance?

**A candidate `main` having package-private access does not mean it is inherited across all packages.** Java's access and inheritance rules must be applied before considering the launcher protocol.

### 9.1. Protected main Across Two Packages

Structure:

~~~text
src/
├── base/
│   └── Startup.java
└── client/
    └── Client.java
~~~

`src/base/Startup.java`:

~~~java
package base;

public class Startup {
    protected void main(String[] args) {
        System.out.println("Protected từ base: " + args.length);
    }
}
~~~

`src/client/Client.java`:

~~~java
package client;

public class Client extends base.Startup {
    // No need to declare main
}
~~~

Compile and run from the example root directory:

~~~bash
javac --release 25 -d out src/base/Startup.java src/client/Client.java
java --class-path out client.Client one two
~~~

Output:

~~~text
Protected từ base: 2
~~~

`protected` allows a subclass in a different package to **inherit** the method. The launcher therefore sees the candidate in the initial class `client.Client`.

### 9.2. Package-Private Does Not Automatically Cross Packages

If `Startup.main` is changed to:

~~~java
void main(String[] args) {
    System.out.println("package-private");
}
~~~

and `Client` remains in `package client`, then `Client` **does not inherit** that package-private method under cross-package inheritance rules. With no other `main` candidate in `Client`, launching will fail.

If both `Startup` and `Client` are in the **same package**, the package-private method can be inherited and become a candidate when the remaining rules are met.

### 9.3. Private Is Not Inherited

When a superclass declares:

~~~java
class ParentPrivate {
    private void main(String[] args) {
        System.out.println("private parent");
    }
}
~~~

a subclass does not inherit this `main`. If the subclass declares a `main` with the same name/signature, it is not overriding the private parent method: `private` is not part of the inherited API.

**Conclusion:** evaluate in the order **inheritance/access rules → candidate main rules → overload selection**. Do not mechanically assume "the launcher sees every method in the superclass."

## 10. main Inherited from an Interface Default Method

Java 25 allows an **instance default method** from an interface to become a candidate `main` if the implementing class **inherits** that method.

File `Runner.java`:

~~~java
interface ProgramEntry {

    default void main(String[] args) {
        System.out.println("Interface default main: " + args.length);
    }
}

class Runner implements ProgramEntry {
    // Inherits default main(String[])
}
~~~

Compile and run:

~~~bash
javac --release 25 Runner.java
java Runner hello
~~~

Output:

~~~text
Interface default main: 1
~~~

Explanation:

1. The interface has a default method `void main(String[])`, which is an **instance method**.
2. Class `Runner` implements the interface without overriding the method, so it inherits the default method.
3. The Java launcher finds the `main(String[])` candidate on `Runner`, creates a `Runner`, and calls the default method.
4. `Runner`'s default no-argument constructor suffices for instantiation.

### 10.1. Overriding a Default main

~~~java
class Runner implements ProgramEntry {

    @Override
    public void main(String[] args) {
        System.out.println("Override trong Runner");
    }
}
~~~

Then running `java Runner` executes `Runner`'s overriding method. Because interface methods are `public` by default, the overriding method in the class must also be `public`; visibility cannot be reduced.

### 10.2. Static Methods in Interfaces Are Not Inherited

An interface can also declare a static method:

~~~java
interface StaticInterface {
    static void main(String[] args) {
        System.out.println("Interface static");
    }
}

class Implementer implements StaticInterface {
}
~~~

`Implementer` **does not inherit** `StaticInterface.main`, because static interface methods are not inherited the way instance default methods are.

If you run:

~~~bash
javac --release 25 Implementer.java
java Implementer
~~~

the launcher cannot find `main` in `Implementer`. An interface having a static `main` of its own does not turn it into an inherited `main` of the implementing class.

**Do not confuse the two relationships:** `implements SomeInterface` can bring along default instance methods, but **does not bring along static methods of the interface**.

## 11. Can main in a Compact Source File Be Inherited?

A prominent enhancement in Java 25 is the **compact source file**: top-level members can be written without an explicit class declaration.

`Hello.java`:

~~~java
String greeting(String name) {
    return "Xin chào, " + name;
}

void main(String[] args) {
    String name = args.length == 0 ? "Java 25" : args[0];
    IO.println(greeting(name));
}
~~~

Run:

~~~bash
java Hello.java Minh
~~~

Output:

~~~text
Xin chào, Minh
~~~

What happens?

- The compiler creates an **implicitly declared class** containing the source's fields and methods.
- That implicit class is **`final`**, belongs to the unnamed package and unnamed module.
- It has a default zero-argument constructor.
- It has no name that other Java source code can explicitly reference for inheritance; nor can it declare an arbitrary superclass or implement interfaces.
- Top-level methods can still carry normal modifiers; `void main` is a package-private **instance method** by default.
- `IO.println` belongs to `java.lang.IO` in Java 25.
- **No `--enable-preview` needed**: compact source files/instance `main` are official in JDK 25.

Therefore, although Java 25's `main` mechanism supports **inheritance**, a compact source file is **not** the right place to build an entry-point hierarchy. When `extends` or `implements` is needed, declare an explicit class.

### 11.1. Converting a Compact Source into an Explicit Class

From `Hello.java` above, convert to:

~~~java
class Hello {

    String greeting(String name) {
        return "Xin chào, " + name;
    }

    void main(String[] args) {
        String name = args.length == 0 ? "Java 25" : args[0];
        System.out.println(greeting(name));
    }
}
~~~

The explicit class can now `extends` or `implements` according to standard Java rules. It no longer automatically receives every convenience of a compact source: for example, when using types outside `java.lang`, import them explicitly or use `import module java.base;` if appropriate in Java 25.

### 11.2. Private main in a Compact Source File

If there is only:

~~~java
private void main() {
    IO.println("Không thể làm entry point");
}
~~~

then the compact source file lacks a **launchable main**. Unlike an explicit class, which can contain a private helper method of the same name, a compact source file must have an eligible `main` method to run; the compiler can immediately reject a source file without a suitable `main`.

## 12. Override/Hide Rules Remain Standard Java Rules

### 12.1. Cannot Reduce Access Level When Overriding

~~~java
class Parent {
    protected void main(String[] args) {}
}

class Child extends Parent {
    // Error: reduces visibility from protected to package-private.
    @Override
    void main(String[] args) {}
}
~~~

Change the overriding method to `protected` or `public` to make it valid.

### 12.2. final Prevents Overriding

~~~java
class Parent {
    public final void main(String[] args) {}
}

class Child extends Parent {
    // Cannot override main(String[]) because the parent method is final.
}
~~~

`Child` can still **inherit and run** the `final main` method if the class has a suitable constructor. `final` prevents changing the body in a subclass; it does not stop an inherited method from being a candidate.

### 12.3. Cannot Use static as a "Quick Override"

~~~java
class Parent {
    public void main(String[] args) {}
}

class Child extends Parent {
    // Error: static cannot hide an instance main with the same signature.
    public static void main(String[] args) {}
}
~~~

This is a compile-time error; the launcher never gets a chance to select a method.

### 12.4. A Subclass Can Still Provide Another Overload

~~~java
class Parent {
    protected void main(String[] args) {
        System.out.println("Parent args");
    }
}

class Child extends Parent {
    public static void main() {
        System.out.println("Child no args");
    }
}
~~~

The two methods have different signatures so they coexist. When launching `Child`, the inherited `String[]` form still takes priority. Use a different function name if you need to clarify business intent, avoiding overload combinations that make the entry point hard to predict.

## 13. What Needs to Be Tested When Using main in an Inheritance Architecture?

For a project with a class hierarchy or multiple `main` forms, separate three kinds of tests:

1. **Compile test:** is the class valid under Java source rules?
2. **Launch test:** does the Java 25 launcher select `main` and instantiate when needed?
3. **Behavior test:** does the selected method produce the expected output/side effects?

Example of a manual test:

~~~bash
javac --release 25 BaseProgram.java ChildProgram.java
java ChildProgram first second
~~~

Do not look only at compilation succeeding: a class can compile yet have **no `main` candidate**, or have an instance candidate that cannot be launched.

### 13.1. Test Matrix Table

| Case | Class containing main | Constructor / inheritance | Prediction |
| --- | --- | --- | --- |
| `public static void main(String[])` | Declared | No instance needed | Runs directly |
| `protected static void main()` | Declared | No instance needed | Runs directly |
| `void main()` | Declared | Has no-arg constructor | Creates instance, runs |
| `protected void main(String[])` | Declared | Has no-arg constructor | Creates instance, runs |
| `private void main()` | Declared | No other `main` | Launch fails |
| `int main(String[])` | Declared | No other `main` | Launch fails |
| `main(String[])` + `main()` | Declared | Two signatures | Selects `String[]` |
| Instance `main(String[])` on superclass | Inherited | Child has zero-arg constructor | Creates Child, calls inherited method |
| Static `main(String[])` on superclass | Inherited | Child constructor not needed | Runs inherited static method |
| Package-private `main` in another package | Not inherited | Child has no other `main` | Launch fails |
| Protected `main` in another package | Inherited | Valid Child constructor | Runs inherited method |
| Interface `default main(String[])` | Inherited | Class has zero-arg constructor | Runs inherited default method |
| Interface `static main(String[])` | Not inherited into implementer | Implementer has no other `main` | Launching Implementer fails |
| Instance `main` with only arg-taking ctor | Declared | No zero-arg constructor | Compile may pass, launch fails |
| Valid instance `main` override | Override | Child instantiable | Runs Child's implementation |
| Valid static `main` hide | Hide | No instance needed | Calls static method of initial class |

The table assumes no other candidates alter the selection outcome; inspect the full class hierarchy in real situations.

### 13.2. Creating a Simple Verification Script

Bash example running the compiled success cases:

~~~bash
javac --release 25 BaseProgram.java ChildProgram.java
java ChildProgram alpha

javac --release 25 StaticParent.java StaticChild.java
java StaticChild beta

javac --release 25 Runner.java
java Runner gamma
~~~

In Windows PowerShell, the `javac`/`java` commands are similar; simply run each command in order and check `$LASTEXITCODE`. Do not run scripts simultaneously in a directory containing **duplicate class names** such as `Parent`/`Child` from independent sections: create separate exercise directories, or keep only one example pair under test at a time.

### 13.3. Does a JUnit Test Replace a Launch Test?

Not completely. A JUnit test calling `new Child().main(args)` directly only proves the behavior of the Java method; it **does not prove that the launcher picks the right overload or accepts the candidate's access level**.

When you need to verify the launch protocol, run **a separate `java` process** against the compiled artifact, then inspect the exit code and stdout/stderr against the contract. This becomes even more important when upgrading build tools/IDEs or switching between direct source execution and JARs.

## 14. Common Misconceptions

### 14.1. "main must be public static"

That was the rule of the traditional launch protocol; **it is no longer a complete description for Java 25**. `public static void main(String[] args)` remains a good choice, but Java 25 also accepts `protected`/package-private, instance methods, and the parameterless form. Do not conclude that every `void main()` is wrong.

### 14.2. "private main will run because the JVM has reflection"

**False.** `private main` is not a candidate under JLS 25. The Java launcher does not treat private methods as entry points just because reflection mechanisms exist elsewhere.

### 14.3. "static main is always prioritized"

**False.** Java 25 prioritizes **the `String[]` form** before the parameterless form; static/instance only determines how the selected method is invoked. For instance, `instance main(String[])` beats `static main()`.

### 14.4. "A subclass will automatically run its own main()"

**Not necessarily.** If the subclass has `main()` while still inheriting a candidate `main(String[])`, the launcher picks the `String[]` form. Predictions must be based on the actual candidate set and priority order.

### 14.5. "protected and package-private are both inherited across packages"

**False.** `protected` can be inherited by a subclass in another package; package-private is not inherited across package boundaries like that. Visibility is a language prerequisite before evaluating `main`.

### 14.6. "Static methods are overridden according to runtime type"

**False.** A static method in a subclass **hides** a superclass method with the same signature; there is no virtual dispatch like instance overriding. Calling a static method via an object reference is misleading style.

### 14.7. "Interface static main is inherited when implementing"

**False.** Interface static methods are not inherited into implementing classes; an interface `default main` can be inherited and used to launch.

### 14.8. "Instance main does not need a constructor"

**False.** The launcher must instantiate the initial class before invoking it. A class with only parameterized constructors may compile yet fail to launch via instance `main` as expected.

### 14.9. "A compact source file is a normal class so it can be extended and overridden"

**False.** The implicit class of a compact source file is `final` and cannot be explicitly referenced by name in Java source. When a hierarchy is needed, switch to an explicit class declaration.

### 14.10. "Preview must be enabled for Java 25 instance main"

**No longer true.** JEP 512 is finalized in Java 25. Use JDK 25 and run/compile with the official syntax, without copying `--enable-preview` from guides for older JDKs.

## 15. Design Considerations for Entry Points in Modern Programs

Java 25 relaxes the launch protocol to simplify small programs, but that freedom does not mean **every application should inherit `main` from a superclass**.

### When to Use Instance main

- Short programs needing direct access to instance fields/helper methods.
- Basic Java teaching examples or small CLIs.
- A simple explicit class whose state is initialized by a zero-arg constructor.
- A compact source file program with `void main()` or `void main(String[])`.

### When to Continue Using public static main(String[])

- Applications with a public entry point easily recognized by IDEs and build tooling.
- Framework launchers using familiar conventions, such as Spring Boot applications.
- Wanting to make it explicit that bootstrapping lives on the class and does not depend on a constructor.
- Needing convenience when handing off JAR artifacts or Java modules with a main class.

### When to Avoid Inheriting main

- Hierarchies created solely to reuse an entry point with no domain-modeling meaning.
- Code with multiple inherited/overloaded `main` methods making launcher selection hard to predict.
- Independently deployed modules needing explicit entry points that are easy to maintain and debug.
- When shared bootstrap logic is desired: it is usually better to extract it into **a service/helper** and call it from an explicit entry point.

**Principle:** treat `main` as **the start of the application lifecycle**. Overriding/inheritance is valid Java behavior, but do not turn it into a complex inheritance architecture just to save a few lines of startup code.

## 16. Hands-On Exercises

### Exercise 1 — Three Valid Access Levels

Write three independent classes with `public`, `protected`, and package-private `main`. For each class, try one static and one instance version. Run with JDK 25, record stdout, and explain why `private` is not accepted by the launcher.

**Pass criterion:** successfully invoke all 6 cases and accurately explain the access levels.

### Exercise 2 — Priority Between Two Overloads

Create a class with `static void main()` and `void main(String[])`. Run with 0 and 2 arguments and see which method is chosen. Swap the source-code order of the two methods and run again.

**Pass criterion:** the result does not change with declaration order; the `String[]` form is always prioritized when eligible.

### Exercise 3 — Inheriting from a Superclass

Create `Base` with `protected void main(String[])`; `Child` does not declare `main`. Run `Child`, then override the method in `Child`. Observe the output before and after adding `@Override`.

**Pass criterion:** explain that the launcher creates a **`Child`** instance and performs virtual dispatch to the overriding method.

### Exercise 4 — Static Hiding

Create `Parent`/`Child` with an inherited static `main(String[])`, then declare a static `main` with the same signature in `Child`. Explain the difference between hiding and overriding.

**Pass criterion:** distinguish methods by class without confusing hiding with virtual dispatch.

### Exercise 5 — Package Boundaries

Move `Parent` and `Child` into two different packages. Try `protected main` and then switch it to package-private.

**Pass criterion:** explain why the `protected` case can be inherited while package-private cannot cross packages.

### Exercise 6 — Interface Default main

Create an interface with `default void main(String[])`; the implementing class does not declare `main`. Run the class and then override the method. Try replacing it with a `static main` in the interface.

**Pass criterion:** distinguish an inherited default instance method from a non-inherited interface static method.

### Exercise 7 — Compact Source File

Create `Hello.java` with only `void main()` and a helper method, and run `java Hello.java`. Convert to an explicit class, add `extends`/`implements`, and verify `main` on the subclass.

**Pass criterion:** know why an implicit class is unsuitable for inheritance, while instance `main` remains usable in an explicit class.

### End-of-Lesson Assessment Checklist

- [ ] Understand that a candidate `main` requires `void`, 0 parameters, or exactly one `String[]`.
- [ ] Know that `public`/`protected`/package-private are valid and `private` is invalid for an entry point.
- [ ] Distinguish static vs. instance methods and the need for a zero-argument constructor.
- [ ] Predict accurately when both `main(String[])` and `main()` are present.
- [ ] Understand that static `main` can be inherited from a superclass and hidden.
- [ ] Understand that instance `main` can be inherited and overridden.
- [ ] Understand how `protected`/package-private/private affect cross-package inheritance.
- [ ] Know that an interface's default `main` can be inherited, whereas an interface static method cannot.
- [ ] Know that Java 25 compact source files require no preview and do not form their own inheritance hierarchy.
- [ ] Have compile tests, launch tests, and output tests for key cases.
- [ ] Use only JDK 25/Java SE 25 rules, not outdated preview docs.

## 17. Official References

1. [Java Language Specification, Java SE 25 — §12.1.4 Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): defines candidates, overload selection, and inherited `main`.
2. [Java 25 Language Guide — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): instance `main`, compact sources, and running programs.
3. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): finalized changes in JDK 25.
4. [Java Language Specification, Java SE 25 — §8.4.8 Inheritance, Overriding, and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8): rules for inheriting, overriding, and hiding methods.
5. [Java Language Specification, Java SE 25 — §9.4 Interface Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4): default/static interface methods.
6. [Java 25 — java Launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): running source files, classes, and modules.

**Expected outcome:** learners can determine whether a `main` method is genuinely a Java 25 entry point, accurately predict how the launcher selects a method in the presence of overloads/inheritance, distinguish overriding from static hiding, and explain errors that appear only at launch time. This is a foundation still applicable to modern Java applications whether using compact source programs or explicit classes in large projects.
