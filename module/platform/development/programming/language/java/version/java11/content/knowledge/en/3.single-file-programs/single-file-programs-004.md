# Distinguishing Launcher Options from Application Arguments When Running Java Programs from a Source File

## 1. Two Groups of Arguments in the Same `java` Command

Starting in **Java 11**, the Java launcher supports running source files with the `.java` extension directly, for example `java LauncherArgsDemo.java`. This mechanism continues to be supported on modern JDKs. When invoked this way, a command line has the form:

```text
java [launcher/JVM options] LauncherArgsDemo.java [application arguments...]
```

In the example above, **`LauncherArgsDemo.java` is the boundary** between the two parts:

- **Before the source file name**: `java` processes launcher/JVM options such as `-Dkey=value` (system property), `-Xmx256m` (heap limit), `--class-path` or `-cp` (classpath), `--module-path` (module path), and `--source` (source version used for source-file mode). Some options take a following value, such as `--source 17`.
- **After the source file name**: program arguments are passed into `String[] args` of the `main` method. Strings shaped like JVM options, such as `-Dkey=value` or `-Xmx256m`, are merely **application argument strings** if placed after `.java`.

This distinction determines **who consumes the argument**: the Java launcher/JVM or your application code. `--port`, `--input`, and `--verbose` are examples of *application-defined* flags; Java neither interprets them automatically nor turns them into configuration.

## 2. Runnable Java 11+ Example

Create the file **`LauncherArgsDemo.java`** with the following content:

```java
public class LauncherArgsDemo {
    public static void main(String[] args) {
        System.out.println("env=" + System.getProperty("demo.env", "unset"));
        System.out.println("count=" + args.length);

        for (int i = 0; i < args.length; i++) {
            System.out.println("args[" + i + "]=" + args[i]);
        }
    }
}
```

The program reads a **system property** using `System.getProperty` and prints each **application argument** from `args`. These are two different data sources. Using JDK **11 or later**, open a terminal in the directory containing the file and run the commands below. There is no need to run `javac` first because the Java launcher can compile and run the source file directly.

### Case A — `-D` Placed Before the Source File

```bash
java -Ddemo.env=dev LauncherArgsDemo.java --port 8080
```

Exact output:

```text
env=dev
count=2
args[0]=--port
args[1]=8080
```

Explanation: the launcher handles `-Ddemo.env=dev`, so `System.getProperty("demo.env")` returns `dev`. The two arguments `--port` and `8080` appear after the file name, so they are passed to `main(String[] args)`. The program does **not** process the port value yet; it merely prints the two strings.

### Case B — Same `-D` String Placed After the Source File

```bash
java LauncherArgsDemo.java -Ddemo.env=dev --port 8080
```

Exact output (when `demo.env` is not set elsewhere):

```text
env=unset
count=3
args[0]=-Ddemo.env=dev
args[1]=--port
args[2]=8080
```

Here `-Ddemo.env=dev` **does not configure a system property** because it lies in the application-argument section. Java does not parse this string as a JVM option once it has selected the source file to run. This is a common cause when an application calls `System.getProperty(...)` and fails to see the expected value.

### Case C — Arguments That Look Like Launcher Options

```bash
java -Ddemo.env=prod LauncherArgsDemo.java -Xmx512m "--profile name"
```

Exact output:

```text
env=prod
count=2
args[0]=-Xmx512m
args[1]=--profile name
```

`-Xmx512m` appears **after** the source file, so it does not set the heap limit to 512 MB. It is just `args[0]`. Double quotes keep the string containing a space `--profile name` as a single argument when the shell parses the command line; the quotes are not included in the value of `args[1]`.

## 3. Quick Identification Table

| Command | Handled by Java Launcher/JVM | Received by Program |
| --- | --- | --- |
| `java -Ddemo.env=dev LauncherArgsDemo.java hello` | `-Ddemo.env=dev` | `args[0] = "hello"` |
| `java LauncherArgsDemo.java -Ddemo.env=dev` | No `-D` before the file | `args[0] = "-Ddemo.env=dev"` |
| `java -Xmx256m LauncherArgsDemo.java -Xmx1g` | `-Xmx256m` | `args[0] = "-Xmx1g"` |
| `java --source 17 LauncherArgsDemo.java --source 11` | `--source 17` | `args[0] = "--source"`, `args[1] = "11"` |
| `java LauncherArgsDemo.java --help` | Runs source file | `args[0] = "--help"` |
| `java --help` | Prints Java launcher help | Application does not run |

The line using `--source 17` requires a JDK that supports source level 17 (for instance, JDK 17 or later in releases that still support that level). This option specifies the language/API level of the compiled source code; it does **not** change the running JDK into JDK 17. For the example program, you can omit `--source` altogether and simply run `java LauncherArgsDemo.java`.

## 4. Options Taking Values Must Be on the Right Side

Some launcher options take a value in the next token:

```text
java --class-path "libs/*" LauncherArgsDemo.java input.txt
     └──── launcher ─────┘ └─ source file ─┘     └─ args[0] ─┘
```

Here `--class-path` and `"libs/*"` belong to class/library configuration for the Java launcher, while `input.txt` is an application argument. The `libs` directory is just an example for a real program with external libraries; **the sample program above does not require a custom classpath**.

If you move `--class-path` after `.java`, for example:

```bash
java LauncherArgsDemo.java --class-path libs
```

the application simply receives `args[0] = "--class-path"` and `args[1] = "libs"`. The launcher's classpath is unchanged by those two strings.

Similarly, `--source 17` must come before the source file name to apply when the launcher compiles the source. Runtime configuration options like `-D` or `-Xmx` must also precede the file name. If an option before the file requires a value, that value **still belongs to the option**, not as the file name or an argument to `main`.

## 5. `--help` and Confusing Application Flags

The two commands below serve different purposes:

```bash
java --help
java LauncherArgsDemo.java --help
```

The first asks the Java launcher to display help for the `java` command. The second **runs the application**, and for the sample program `args` contains the single string `"--help"`:

```text
env=unset
count=1
args[0]=--help
```

The Java launcher does not generate a help page for your application. If you want `--help`, `--port 8080`, or `--verbose` to have application meaning, **your application code or its argument-parsing library** must actively read `args` and implement that behavior.

For simple programs, you can recognize a flag manually:

```java
for (String arg : args) {
    if ("--verbose".equals(arg)) {
        System.out.println("Verbose mode requested");
    }
}
```

This is an illustrative snippet **inside `main`**, not a new standalone Java program. It shows that flag interpretation is decided by the application rather than performed by the JVM.

## 6. How It Works and How to Debug Unexpected Results

Command-line processing can be understood in this order:

1. **The shell** processes command-line syntax first: spaces, quotes, variable expansion, and shell-specific rules. Thus `"hello world"` is usually passed as a single argument.
2. **The Java launcher** receives the resulting tokens and parses its own options up to the token identifying the program to run: the `.java` file in source-file mode.
3. **The launcher/JVM** prepares the execution environment, compiles the source if needed, and invokes the program entry point.
4. **The application** receives arguments after the source file in `main(String[] args)`, then decides how to use them.

Precise note: mechanisms such as **`@argument-file`** can be expanded by the launcher under its own rules, so "arguments after the file name are passed into `args`" applies to the post-command-line-processing argument list; do not assume every typed character is preserved literally in all cases.

When debugging, follow these steps in order:

1. Identify the exact `.java` file name acting as the boundary between the two halves of the command.
2. Verify whether `-D`, `-Xmx`, `--source`, `-cp`, and other Java options sit **before** that boundary.
3. Print `System.getProperty("key")` or inspect runtime settings with an appropriate tool when verifying JVM options.
4. Print `args.length` and every `args[i]` to see the exact strings the program actually received.
5. If an application argument has multiple words, use quoting syntax appropriate for your shell.

## 7. Misconceptions to Avoid

- **"`-D` works anywhere."** False. After the source file name, `-D...` becomes an argument to `main`.
- **"`--port 8080` automatically changes the JVM port."** False. Those are two strings the application must handle itself. Their meaning depends on the program.
- **"`-Xmx512m` after `.java` limits the heap."** False. To adjust heap size, place that option before the source file name.
- **"Running `.java` directly means Java does not compile."** False. The launcher compiles the source code to run it; this mechanism skips a manual `javac` step and normally writes no `.class` files in the source directory for simple examples.
- **"Source-file mode forever reads strictly one source file."** Inaccurate for modern JDKs that support resolving additional dependent sources. This lesson uses **one file** to illustrate syntax and the argument boundary; the rule separating launcher options from `args` stays the same.
- **"`--source` always accepts any Java version number."** False. Supported source levels depend on the active JDK; check `java --help` or relevant documentation when specifying a version.

**Key takeaway:** In `java [options] File.java [args...]`, the position of **`File.java`** defines the boundary. Launcher/JVM options must precede the file; application arguments follow the file and are read by the program via `main(String[] args)`. This rule remains practical when running source code directly on modern JDKs.