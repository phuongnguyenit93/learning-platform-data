# Practicing on a Supported JDK with APIs Originating in Java 6

An API introduced in Java 6 can still be a useful tool in modern JDKs. We learn **the problem the API solves and its current contract**, then practice on a JDK actively maintained by a vendor.

This lesson uses three small scenarios: ordered threshold lookup with `NavigableMap`, double-ended processing with `ArrayDeque`, and invoking the compiler via `JavaCompiler`. They connect the module's historical context to how Java is written and run today.

## 1. Separating Three Meanings of "Java Version"

| Question | Meaning |
| --- | --- |
| Which version did the API originate in? | Introduction milestone of the API, such as `Since: 1.6` |
| Which baseline level is the code compiled for? | Syntax level, API surface, and class file format allowed by compiler settings |
| Which JVM actually runs the program? | JDK/runtime currently used by the terminal or IDE |

The three questions can have three different answers. In this lesson:

- The core APIs originate in Java 6.
- The compile command uses `--release 17`.
- Examples were run and verified on Microsoft OpenJDK 21.0.9.

Thus, the outcome is practicing still-applicable APIs on a modern JDK; it does not claim the programs were tested on Java 6.

For a fresh learning environment, use a vendor-supported update of an appropriate JDK line, such as 21 or 25. Support status and update lifetimes depend on the vendor; "LTS" does not by itself ensure an older installed patch should continue to be used. For example, the [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) identifies 21 and 25 as LTS releases under Oracle's policy.

## 2. Selecting Still-Usable Knowledge

| API | Origin | Modern Problem |
| --- | --- | --- |
| `NavigableMap` | Java 6 | Finding nearest keys by less-than/greater-than relations |
| `ArrayDeque` | Java 6 | Double-ended queue, single-threaded FIFO or LIFO processing |
| `ToolProvider` and Java Compiler API | Java 6 | Java tools needing to invoke the compiler via API |
| `ServiceLoader` | Java 6 | Discovering service implementations distributed by convention |
| `Console` | Java 6 | Interacting with the console device if provided by environment |

The first three rows are practiced in full below. The last two rows are extension directions; each API has its own environment contract. For example, `System.console()` can return `null` if the launch method does not provide a console.

Read documentation per **method being used**, not only by looking at the class's `Since` badge: a class's API can be expanded across many versions. For instance, new methods on an old class do not automatically become Java 6 features.

Current references: [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html), [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html), [ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html), [ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html), [Console](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html).

## 3. Preparing the Environment and a Dedicated Directory

Open a terminal in the practice directory. Check:

```powershell
java -version
javac -version
Get-Command java
Get-Command javac
```

Both `java` and `javac` must point to the chosen JDK. Terminal and IDE may select different JDKs; check both project SDK and run configuration if results differ between them.

Create output directories:

```powershell
New-Item -ItemType Directory -Force out, generated | Out-Null
```

Final layout:

```text
java6-api-practice/
├── CollectionsPractice.java
├── CompilerPractice.java
├── GeneratedHello.java
├── out/
└── generated/
```

Save files as UTF-8 without BOM. The Java files in this lesson omit package declarations to stay focused on the APIs, and each `public` class has a matching filename.

`out` holds the practice programs. `generated` holds output produced by the Compiler API in the second experiment.

## 4. Experiment One: Threshold Lookup and Choosing the Right End of a Data Structure

### 4.1. The Problem Before Writing Code

There are three thresholds:

```text
0  -> START
50 -> PASS
80 -> DISTINCTION
```

For score `75`, the greatest threshold not exceeding the score is `50`. For a task list, adding A before B and processing in arrival order is FIFO. For undo history, the most recent action must be popped first, which is LIFO.

These are three different requirements; we use APIs that express the requirements directly instead of hand-writing search loops and index management.

### 4.2. Complete Program

File `CollectionsPractice.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.NavigableMap;
import java.util.TreeMap;

public class CollectionsPractice {
    public static void main(String[] args) {
        NavigableMap<Integer, String> grades = new TreeMap<>();
        grades.put(0, "START");
        grades.put(50, "PASS");
        grades.put(80, "DISTINCTION");
        System.out.println("floor(75)=" + grades.floorEntry(75));
        System.out.println("ceiling(75)=" + grades.ceilingEntry(75));
        System.out.println("lower(50)=" + grades.lowerKey(50));
        System.out.println("floor(50)=" + grades.floorKey(50));
        System.out.println("floor(-1)=" + grades.floorEntry(-1));

        Deque<String> queue = new ArrayDeque<>();
        queue.addLast("A");
        queue.addLast("B");
        System.out.println("queue=" + queue.pollFirst() + "," + queue.pollFirst());
        System.out.println("empty=" + queue.pollFirst());

        Deque<String> undo = new ArrayDeque<>();
        undo.push("edit-1");
        undo.push("edit-2");
        System.out.println("undo=" + undo.pop() + "," + undo.pop());
    }
}
```

Compile and run:

```powershell
javac --release 17 -d out CollectionsPractice.java
java -cp out CollectionsPractice
```

Stdout:

```text
floor(75)=50=PASS
ceiling(75)=80=DISTINCTION
lower(50)=0
floor(50)=50
floor(-1)=null
queue=A,B
empty=null
undo=edit-2,edit-1
```

Results were verified on the JDK 21 mentioned at the start of the lesson.

### 4.3. Reading Results Against the Contract

`floorEntry(75)` finds the entry with the greatest key **less than or equal to** `75`. `ceilingEntry(75)` finds the entry with the least key **greater than or equal to** `75`.

`lowerKey(50)` excludes `50` itself, whereas `floorKey(50)` allows equality. That is why the results are `0` and `50` respectively.

`floorEntry(-1)` returns `null` because no threshold matches. In real code, handle this case before calling `getValue()` on the result. See [NavigableMap navigation relations](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

For deque:

| Purpose | Insert | Remove |
| --- | --- | --- |
| FIFO | `addLast` | `pollFirst` |
| LIFO | `push` | `pop` |

`pollFirst()` returns `null` when empty, while `pop()` throws an exception when empty. `ArrayDeque` disallows `null` elements and does not guarantee safety under concurrent access. Therefore, the sample program uses a single thread and removes the exact number of elements added.

String concatenation in print statements evaluates left to right, so the two removals happen in the observed order. See [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

The applied takeaway is choosing by semantics: use an ordered structure to look up thresholds, and use the right deque end for the processing requirement.

## 5. Experiment Two: Invoking the Compiler via API

### 5.1. Mechanism to Observe

Normally the terminal invokes `javac`. In a tool written in Java, you can obtain `JavaCompiler` and submit a compilation request via API:

```text
CompilerPractice running
        |
        v
ToolProvider.getSystemJavaCompiler()
        |
        v
compile GeneratedHello.java
        |
        v
generated/GeneratedHello.class
        |
        v
separate java command runs compiled class
```

Compiling and running a class are two separate steps. The API does not automatically execute `main` of the newly compiled file.

### 5.2. File to Be Compiled

File `GeneratedHello.java`:

```java
public class GeneratedHello {
    public static void main(String[] args) {
        System.out.println("compiled.by.api");
    }
}
```

### 5.3. Program Invoking the Compiler

File `CompilerPractice.java`:

```java
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public class CompilerPractice {
    public static void main(String[] args) {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("A JDK with jdk.compiler is required");
        }
        int code = compiler.run(null, System.out, System.err,
                "--release", "17", "-d", "generated", "GeneratedHello.java");
        System.out.println("compile.exit=" + code);
        if (code != 0) {
            throw new IllegalStateException("Compilation failed");
        }
    }
}
```

`ToolProvider.getSystemJavaCompiler()` can return `null` when the environment does not supply a compiler. In modern JDKs, having the `jdk.compiler` module is the relevant condition; a stripped-down runtime might not include it. See [current ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html).

Arguments in `compiler.run(...)` are the parts of the compilation request. Paths are resolved relative to the program's current working directory, not automatically from the directory containing the `.class` file.

### 5.4. Build and Run in Two Steps

```powershell
javac --release 17 -d out CompilerPractice.java
java -cp out CompilerPractice
java -cp generated GeneratedHello
```

Stdout from running `CompilerPractice`:

```text
compile.exit=0
```

Stdout from running `GeneratedHello`:

```text
compiled.by.api
```

The results above were verified on Microsoft OpenJDK 21.0.9. Run the output class only after compilation succeeds; if the compiler reports errors, inspect diagnostics and exit code instead of running a stale leftover `.class` file.

Try editing `GeneratedHello.java` to contain a syntax error and re-run `CompilerPractice`. The goal is to observe the compiler returning a non-zero code, printing diagnostics, and the program reporting failure. Do not hardcode full error messages because diagnostic text can vary by JDK and locale.

## 6. Use --release to Set Baseline, Not to "Turn JDK Into Java 6"

`--release 17` requests compilation for the Java 17 baseline supported by the tool, including language rules, class files, and the corresponding platform API set. See [javac documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html#option-release).

In this lesson, it sets a clear compilation boundary; the focus APIs may still have older origins. Some syntax in the examples, such as the `<>` diamond when instantiating generics, appeared after Java 6, and `--release` is also a feature of newer JDKs. They are modern practice infrastructure and must not be misattributed as Java 6 features.

Only use `--release` values supported by the compiler you are running. Do not assume current JDKs accept `--release 6`. The goal of this lesson is applying still-useful knowledge, not setting up an obsolete toolchain.

In addition, `--release` does not automatically pick versions of external libraries outside the JDK and does not replace testing behavior on the project's target runtime.

## 7. Reading API Documentation in a Verifiable Way

For each API, write a brief note:

```text
Problem:
Class/interface used:
Specific method:
Input conditions:
Result when no data matches:
Important exceptions:
Threading/environment conditions:
Run command and observed stdout:
```

For instance, for `floorEntry` note "can return null," and for `ArrayDeque` note "cannot hold null; not thread-safe." For the compiler, note "environment must supply compiler; compilation result must be checked."

This reading method builds more durable knowledge than memorizing feature lists by release year.

If extending to `ServiceLoader`, learn both how service providers are distributed and how to handle none found. If extending to `Console`, check the result of `System.console()` before use. Those topics are valuable today without needing to crowd everything into the two existing experiments.

## 8. Common Mistakes When Learning Older APIs on Newer JDKs

| Symptom | What to Check |
| --- | --- |
| Terminal runs fine but IDE fails | Do project SDK and run configuration match? |
| Compiler API returns `null` | Does the running runtime include `jdk.compiler`? |
| Cannot find `GeneratedHello.java` | Is the working directory where the source file is saved? |
| Re-run still shows old output after compile error | Is an old class file from a previous success being executed? |
| `floorEntry` fails when reading value | Was the `null` result handled? |
| Deque produces reverse order than expected | Was the right FIFO vs. LIFO pair chosen? |
| Saw `Since: 1.6` and assumed every method is from Java 6 | Check per-method documentation |
| Modern example works so inferred it runs on JDK 6 | Separate compile syntax/API level from API origin |

## 9. Follow-Up Exercises

1. Change the lookup scores to `50`, `80`, `100`; predict `floorEntry` and `ceilingEntry` before running.
2. Add C to the queue, then explain why FIFO returns A first whereas the stack returns the newest item first.
3. Have the compiler compile a class printing a different message and only run the class after receiving `compile.exit=0`.
4. State clearly in personal notes: where the API originates, which compiler was used, and which JVM ran it.
5. Pick an extension API like `ServiceLoader` or `Console`, and list the environment conditions to check before using it.

A successful lab is not just "the code ran." You need to explain what problem the API solves, handle edge cases, and demonstrate results with run commands on a suitable actively maintained JDK.
