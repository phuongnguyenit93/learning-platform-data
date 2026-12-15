# Object Instantiation and `main` Selection Rules at Startup

> **Scope:** Simple source files and instance `main` in **Java 24 — JEP 495, Fourth Preview**. Starting in **Java 25 — JEP 512**, the feature is **final** under the name *Compact Source Files and Instance Main Methods*. The `main` selection and object instantiation rules presented below remain valid on current JDKs. All JDK 24 commands are solely for reproducing or checking compatibility: Java 24 is a **non-LTS** release past its regular update cycle; long-lived applications should use a JDK still receiving patches, such as **Java 25 LTS**.

## 1. Having `main` Without Declaring a `class`

Before JEP 495, Java programs commonly started with `public static void main(String[] args)` inside an explicit class. Java 24 adds two **preview** capabilities to make small programs easier to read:

1. **Simple source files:** Write fields and methods at the file level without declaring an enclosing class. The compiler **implicitly declares a class** to contain those members.
2. **Instance `main`:** The program entry point can be a non-`static` method; `main` can also take no parameters and need not be `public`.

Example saved as `Greeting.java`:

```java
String greeting = "Xin chào Java!";

void main() {
    System.out.println(greeting);
}
```

`greeting` is actually an **instance field**; `main()` is an **instance method**. When the launcher selects `main()`, it **creates an instance of the implicitly declared class** before invoking the method.

**Run on JDK 24 — only for studying the preview version:**

```sh
java --enable-preview Greeting.java
```

**Run on JDK 25 and later — stabilized syntax:**

```sh
java Greeting.java
```

Expected output in both cases:

```text
Xin chào Java!
```

The examples use `System.out.println` because this syntax is stable across versions. **Do not mechanically copy JDK 24 I/O examples to JDK 25:** the `java.io.IO` utility once auto-imported in Java 24 simple source files was replaced by `java.lang.IO` in Java 25; the new syntax is `IO.println(...)`.

## 2. What Are the Characteristics of the Implicitly Declared Class?

When a file declares methods at the file level (outside an explicit class), the compiler treats it as a *simple/compact compilation unit* and generates an **implicitly declared class**.

| Property | Rule |
| --- | --- |
| Location | Top-level class in the **unnamed package**, within the **unnamed module** |
| Inheritance | `extends Object`, implements no interfaces |
| Inheritability | Class is `final` |
| Constructor | Only a compiler-generated **default no-argument constructor** |
| Members | Fields, methods, and member types declared at the file level become members of the class |
| Referenceability by name | **Cannot refer to the implicit class name in Java source code** to `new` it, extend it, or reference it statically |
| Entry point | Must declare at least one launchable **candidate `main`**; otherwise the compiler reports an error |

You cannot write an explicit constructor for the implicit class, nor place **instance initializer** `{ ... }` or **static initializer** `static { ... }` blocks at the file level. However, **field initializers** are valid and run according to standard initialization rules:

```java
static int commonCount = 10;  // Static field initialized when the class is initialized.
int localCount = 1;           // Instance field initialized when an object is instantiated.

void main() {
    System.out.println(commonCount + localCount);
}
```

The implicit class cannot be named in source code, yet the JDK still generates/recognizes a class file for the launcher to start. The class file name derived from the file name (e.g., `Greeting.class`) is an **implementation detail**; do not design APIs or library dependencies around this class name.

## 3. What Qualifies as a Valid `main` Candidate for the Launcher?

A method is a **candidate `main`** if it meets **all** of these criteria:

- Name is `main`, return type is **`void`**.
- Has **no parameters** or **exactly one `String[]` parameter** (writing `String... args` is equivalent to `String[] args`).
- Access level is **`public`**, **`protected`**, or **package access** (no access modifier). **`private` is not a candidate**.
- Can be **`static` or instance**. `throws` is permitted.

| Declaration | Candidate? | Notes |
| --- | --- | --- |
| `public static void main(String[] args)` | Yes | Traditional form continues to work |
| `static void main(String... args)` | Yes | Varargs equivalent to `String[]` |
| `void main(String[] args)` | Yes | Instance `main`, takes arguments |
| `protected void main()` | Yes | Instance `main`, no parameters |
| `static void main()` | Yes | Static `main`, no parameters |
| `void main() throws Exception` | Yes | Launcher does not forbid `throws` |
| `private void main()` | **No** | `private` does not participate in selection |
| `int main()` | **No** | Must return `void` |
| `void main(int value)` | **No** | Inappropriate parameter type |
| `void main(String a, String b)` | **No** | Has two parameters |

Do not confuse **candidate** with **selected**: a class may declare **multiple valid `main` overloads**, and the launcher still selects only **one**.

In a *simple/compact source file*, if no candidate `main` exists, the compiler reports an error immediately. In an explicit class, a class without `main` can still compile cleanly as a library, though **that class cannot be launched directly**.

## 4. Which `main` Does the Launcher Select First?

Precedence is determined by the **parameter signature**:

1. If a candidate `main(String[])` or `main(String...)` exists, **select that method**.
2. If no candidate taking `String[]` exists, select the **no-argument `main()`** candidate.
3. If no candidate belongs to either group, **launch fails**.

**`static` vs. instance, or `public` vs. package access, does not determine priority.** Even when the user passes **no** arguments, `main(String[])` still beats `main()`: in that case `args` is an empty array, **not `null`**.

```mermaid
flowchart TD
    A["Launch class or source file"] --> B["Load/link/initialize class"]
    B --> C{"Candidate main(String[])/main(String...) exists?"}
    C -->|Yes| D["Select main(String[])"]
    C -->|No| E{"Candidate main() exists?"}
    E -->|Yes| F["Select main()"]
    E -->|No| G["Report entry point error"]
    D --> H{"Is selected main static?"}
    F --> H
    H -->|Yes| I["Invoke directly; no instance created for main"]
    H -->|No| J["Instantiate object via no-arg constructor"]
    J --> K["Initialize instance fields"]
    K --> L["Invoke main on object"]
```

The diagram depicts the observable steps of selection and instantiation. The JVM performs finer-grained loading/linking steps; the key takeaway is that **class initialization comes first**, and **constructor/instance initialization only happens if an instance `main` is needed**.

### Example A: Static `main(String[])` Beats Instance `main()`

Save as `ChooseStatic.java`:

```java
String state = trace("Khởi tạo instance field");

static String trace(String message) {
    System.out.println(message);
    return message;
}

void main() {
    System.out.println("main() instance");
}

static void main(String[] args) {
    System.out.println("main(String[]) static; args = " + args.length);
}
```

Run on JDK 25 and later:

```sh
java ChooseStatic.java
```

Output:

```text
main(String[]) static; args = 0
```

Even though an instance `void main()` is present, **the launcher chooses the `String[]` version**. Because the selected method is **static**, no `ChooseStatic` instance is created by the launcher, so the print statement in the field initializer **does not appear**.

Run again with arguments:

```sh
java ChooseStatic.java Alice 42
```

Output:

```text
main(String[]) static; args = 2
```

### Example B: Instance `main(String[])` Beats Static `main()`

Save as `ChooseInstance.java`:

```java
String state = trace("Khởi tạo instance field");

static String trace(String message) {
    System.out.println(message);
    return message;
}

static void main() {
    System.out.println("main() static");
}

void main(String[] args) {
    System.out.println("main(String[]) instance; args = " + args.length);
}
```

Run:

```sh
java ChooseInstance.java Bob
```

Output:

```text
Khởi tạo instance field
main(String[]) instance; args = 1
```

Selection still depends on `String[]`, even though that method is **non-static**. The launcher must create an object first, so the field initializer runs.

### Example C: No Overload Taking `String[]`

```java
// OnlyNoArgs.java
static void main() {
    System.out.println("Chạy static main() không tham số");
}
```

```sh
java OnlyNoArgs.java ignored
```

Output:

```text
Chạy static main() không tham số
```

The launcher does not pass `ignored` into `main()`, because the method takes no parameters. If the program must accept CLI arguments, declare `main(String[] args)`.

**You cannot simultaneously declare `void main(String[] args)` and `void main(String... args)` in the same class**: they have the same Java signature. Likewise, you cannot declare both `static void main()` and `void main()` in the same class; `static` does not alter the signature used for overloading.

## 5. Initialization Order: Static Fields, Constructor, Instance Fields, `main`

When the JVM launches a class, it loads/links and **initializes the class** before invoking the entry-point method. Class initialization executes **static field initializers** (and static initializer blocks if present in an explicit class) in textual order. Then:

- If a **static `main`** is chosen, the JVM **invokes it directly**, without creating an instance of the class just to call `main`.
- If an **instance `main`** is chosen, the launcher **creates an instance using an eligible no-argument constructor**. Instantiation initializes instance fields according to Java rules, and then `main` runs on that object.
- If class initialization, the constructor, or a field initializer throws an exception, execution may terminate **before `main` starts**; there is no fallback mechanism that skips the error to try another `main` overload.

### Example Demonstrating Order

Save as `StartupOrder.java`:

```java
static String shared = trace("1. Khởi tạo static field");
String personal = trace("2. Khởi tạo instance field");

static String trace(String value) {
    System.out.println(value);
    return value;
}

void main() {
    System.out.println("3. Gọi instance main()");
    System.out.println("shared = " + shared);
    System.out.println("personal = " + personal);
}
```

Run on JDK 25 and later:

```sh
java StartupOrder.java
```

Output:

```text
1. Khởi tạo static field
2. Khởi tạo instance field
3. Gọi instance main()
shared = 1. Khởi tạo static field
personal = 2. Khởi tạo instance field
```

In a **simple/compact source file**, you cannot write an explicit constructor or initializer blocks for the implicit class. You can initialize state via **field initializer expressions**, or move to an explicit class when explicit constructor/invariant control is needed.

Common pitfall: `static` fields are initialized **even when the selected `main` is an instance method**; `instance` fields are initialized only when an object is created. The implicit class is initialized via standard class initialization mechanics, not instantiated when the compiler reads the file.

## 6. When Is a No-Argument Constructor Required?

### For Simple/Compact Source Files

The implicit class **is automatically provided a default no-argument constructor**. You neither need nor are permitted to write one yourself:

```java
// QuickCheck.java
int count = 3;

void main() {
    System.out.println("count = " + count);
}
```

`java QuickCheck.java` works on JDK 25+; the launcher calls the implicit class's default constructor and then invokes instance `main()`.

### For Explicit Classes

Instance `main` is **not exclusive** to simple source files. A normal class can also declare an instance `main` under Java 24 preview or Java 25+ final:

```java
// ExplicitApp.java
class ExplicitApp {
    private final String message;

    ExplicitApp() { // No-argument constructor, package access
        message = "Đã tạo đối tượng";
    }

    void main() {
        System.out.println(message);
    }
}
```

```sh
# JDK 25+
java ExplicitApp.java
```

Output:

```text
Đã tạo đối tượng
```

If an explicit class **only** declares parameterized constructors, the launcher **has no arguments to pass to the constructor** when invoking instance `main`; the program fails to launch instance `main`. To launch this way, ensure there is an **accessible no-argument constructor** (public/protected/package access) and that object construction succeeds.

Example fixing a class whose constructor requires an argument:

```java
class ServiceRunner {
    private final String environment;

    ServiceRunner(String environment) {
        this.environment = environment;
    }

    // Constructor usable by the launcher
    ServiceRunner() {
        this("development");
    }

    void main() {
        System.out.println("Môi trường: " + environment);
    }
}
```

**Practical note:** A `private` no-argument constructor does not satisfy the launcher's requirement for instance `main`. Do not assume that because Java reflection elsewhere can bypass access checks, the launcher will do the same. If initialization state is complex or requires dependency injection, an **explicit static `main(String[])`** is usually easier to control: construct objects manually and handle errors before invoking services.

## 7. Running Properly on JDK 24 and JDK 25+

### Reproducing on JDK 24: JEP 495 Preview

```sh
java --version
javac --version

# Run directly in source-file mode
java --enable-preview StartupOrder.java

# Or compile then run the class
javac --enable-preview --release 24 StartupOrder.java
java --enable-preview StartupOrder
```

These commands require **JDK 24** for both compiler and launcher. When compiling preview code in Java 24, class files carry the preview minor version `65535`; **do not move Java 24 preview class files directly to newer JDKs**.

### Current Usage on JDK 25 LTS or Newer Supported Releases

```sh
java --version
javac --version

# Run directly in source-file mode
java StartupOrder.java

# Or compile then run
javac --release 25 StartupOrder.java
java StartupOrder
```

The last two commands assume **JDK 25 compiler/runtime** for `--release 25`; on newer JDKs choose an appropriate `--release`. Now that the feature is final, examples using only compact source files and instance `main` **do not need `--enable-preview`**. Projects using *other preview features* must still evaluate flags for their target release.

That the Java 24 file was called a *simple source file* and Java 25 calls it a *compact source file* simply reflects the feature's maturation. **The `main` selection and instance creation rules are preserved in Java 25+**.

## 8. Scenarios Requiring Explicit Entry-Point Design

### Case 1: CLI Application Accepting Arguments

Prefer `main(String[] args)` so you can validate and parse arguments:

```java
// TaskCli.java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Cách dùng: java TaskCli.java <tên-tác-vụ>");
        return;
    }

    System.out.println("Đang xử lý tác vụ: " + args[0]);
}
```

Run `java TaskCli.java daily` on JDK 25+. The launcher instantiates the object to call instance `main(String[])`, and `args[0]` receives `"daily"`. If a small program needs no arguments, `void main()` requires less explanation.

### Case 2: Avoiding Initialization Side Effects Before `main`

If a class has instance fields that initialize resources, **do not assume `main()` runs before initializers**. Instead, organize the flow explicitly:

```java
// Boot.java
class Boot {
    public static void main(String[] args) {
        // Read configuration/validate first, then instantiate the object.
        App app = new App(args);
        app.run();
    }
}

class App {
    private final String[] args;

    App(String[] args) {
        this.args = args;
    }

    void run() {
        System.out.println("Nhận " + args.length + " đối số");
    }
}
```

This explicit class structure is convenient as an application expands into multiple modules, needs dependency injection, startup logging, or resource lifecycle management. Creating `App` is controlled by the program rather than tied to the `main` launch protocol.

### Case 3: Build / Test / Deployment Tools Requiring Traditional Entry Points

Some tools or plugins may assume a `public static void main(String[])` entry point, even though Java 25+ permits other forms. When packaging JARs or running frameworks, check **your actual launcher and plugins** rather than relying solely on the plain `java` command's capabilities. The traditional form remains supported and offers strong compatibility in multi-component applications.

You do not need to enable Stream Gatherers, the Class-File API, virtual thread improvements, AOT Class Loading & Linking, or post-quantum cryptography APIs to use this `main` selection behavior. Those are **independent JDK capabilities**: entry-point selection depends solely on **`main` signatures and JVM initialization rules**, while the support status of every other API/mechanism must be checked separately when upgrading.

## 9. Common Errors

| Symptom | Cause | Solution |
| --- | --- | --- |
| JDK 24 reports preview error for `void main()` in a simple source file | Preview is not enabled | Use `java --enable-preview File.java` or `javac --enable-preview --release 24` when reproducing on JDK 24 |
| JDK 25+ cannot find `main` | Only `main(int)`, `int main()`, `private main()`, or no candidate exists | Declare a `void main()` or `void main(String[])` with valid access |
| `main()` does not run as expected | A `main(String[])` candidate exists and takes precedence | Remove/rename the overload or move shared logic into a helper method called from the selected `main` |
| Instance field initializer is not called | Launcher selected **static `main`** | Check which overload was chosen; to instantiate the object use instance `main` or explicit `new` |
| Error calling instance `main` on an explicit class | No accessible no-argument constructor, or constructor/initializer failed | Provide an appropriate constructor and handle exceptions |
| Simple source file compiles but won't run | Missing candidate `main`, wrong Java version, or preview class/JDK mismatch | Verify `java --version`, `javac --version`, and preview/final status |
| Trying to reuse JDK 24 preview bytecode on JDK 25+ | Preview classes are tied to the JVM release | **Recompile from source** on a supported JDK and test on the new release |
| Java 24 doc uses `println(...)` but Java 25 rejects it | I/O helper changed from `java.io.IO` to `java.lang.IO` | Use `IO.println(...)` on Java 25+ or `System.out.println(...)` across versions |

## 10. Self-Check Exercises

**Exercise 1.** Look at the code:

```java
int value = 7;

static void main(String[] args) {
    System.out.println("static");
}

void main() {
    System.out.println(value);
}
```

When run on JDK 25+, what line is printed? Is the instance field initialized?

<details>
<summary>Answer and explanation</summary>

Prints `static`. `main(String[])` takes precedence over `main()`; because the selected method is static, the launcher creates no instance, and `value`'s initializer does not run.

</details>

**Exercise 2.** Look at the code:

```java
String id = "A";

static void main() {
    System.out.println("no-args");
}

void main(String[] args) {
    System.out.println(id + ":" + args.length);
}
```

What does `java Exercise.java x y` print?

<details>
<summary>Answer and explanation</summary>

Prints `A:2`. `main(String[])` is preferred; the launcher creates an instance and initializes `id` before calling the method.

</details>

**Exercise 3.** An explicit class only has `Runner(String path)` and `void main()`. What is missing for the launcher to run instance `main` automatically?

<details>
<summary>Answer and explanation</summary>

An **accessible no-argument constructor**. Provide `Runner() { this("..."); }` or change the entry point to static `main` to control object creation manually.

</details>

## 11. Checklist When Applying

- [ ] Identify version and status: **Java 24 preview**, **Java 25+ final**.
- [ ] `main` returns `void`, has valid parameters, and is not `private`.
- [ ] If both overloads exist, correctly accounted for **`main(String[])` taking precedence over `main()`**.
- [ ] Clearly know whether the launcher will instantiate an object of the entry class.
- [ ] Evaluated side effects and exceptions in static fields, constructors, and instance fields before `main` runs.
- [ ] For explicit classes using instance `main`, ensured an eligible no-argument constructor exists.
- [ ] Tested CLI commands, IDE, build tools, and JAR/container with the **actual deployment JDK and entry point**.
- [ ] When upgrading from JDK 24, recompiled from source, removed unneeded preview flags, and tested on a maintained JDK.

## Official References

- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): goals and launch protocol in Java 24.
- [Java SE 24 Language Guide — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): implicit class and `main` rules in JDK 24.
- [Java SE 24 JLS Preview — Simple Source Files and Instance Main Methods](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/simple-source-files-instance-main-methods-jls.html): definition of candidate `main`, selection order, constructors, and class initialization.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **final release in Java 25**.
- [Java SE 25 Language Guide — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): stable syntax and the `java.lang.IO` helper.
- [Java SE 25 JLS §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): `main` selection and instantiation protocol in the official specification.
- [Java SE 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): how to use `--enable-preview` on JDK 24.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): Java non-LTS/LTS lifecycle and choosing a maintained JDK.
