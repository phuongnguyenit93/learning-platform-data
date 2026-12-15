# Organizing a Command-Line Utility and Multi-File Learning Example

## Running a Multi-File Java Program in Source-File Mode

In the `JAVA_VERSION_JAVA22` module, this content focuses on features introduced in Java 22 that remain useful on modern JDKs. JEP 458 extends the `java` command's source-file mode—available since JDK 11—so the launcher automatically locates and compiles other Java source files needed by the program. This feature was officially released in JDK 22; it is a stable capability of the Java launcher, not a preview or incubator feature.

Before JDK 22, source-file mode was mainly suited to programs contained in a single file. Starting in JDK 22, you can split a small utility into multiple files by responsibility and run the file containing the entry point with a single `java` command. The launcher compiles source code in memory and automatically searches for dependent source files in the source directory tree.

The example in this lesson builds a command-line utility that counts the number of lines, words, and characters in a text file. The program is separated into argument parsing, file processing, report formatting, and the `main` entry point.

## 1. How Does Source-File Mode Work?

When the first non-option argument on the command line is a path to an existing `.java` file, the launcher selects source-file mode. The launcher compiles that file along with other required source files in the source tree, then runs the first top-level class declared in the specified source file. This class must have a valid `main` entry point.

Simple example:

```bash
java Hello.java
```

For a multi-file program, still specify the file containing `main`:

```bash
java src/com/example/cli/Main.java
```

If `Main.java` references `Arguments`, `WordCounter`, and `ReportFormatter`, the launcher can locate the corresponding source files in the source tree and compile them with the program. There is no need to invoke `javac` beforehand or manually list all `.java` files on the command line.

Source-file mode can be understood approximately as compiling into a temporary in-memory storage area and then running the newly compiled classes. This is an explanatory model; the user does not need to create a `classes` directory or manage `.class` files for this run.

## 2. Directory and Package Organization

The launcher determines the source root from the package of the launched class. Directories beneath the source root must reflect the package structure. For example, if `Main.java` declares `package com.example.wordcount;` and resides in `src/com/example/wordcount/`, the source root is `src/`.

Directory structure of the word-count utility:

```text
wordcount/
├── data/
│   └── sample.txt
└── src/
    └── com/
        └── example/
            └── wordcount/
                ├── Main.java
                ├── Arguments.java
                ├── WordCounter.java
                └── ReportFormatter.java
```

All four source files declare the same `com.example.wordcount` package. This organization keeps the classes in a single package so they can call one another directly and makes source paths predictable.

Important rules:

- If the launched class declares a package, the file's path must reflect that package; the launcher walks back up the package components to find the source root.
- If the class belongs to the unnamed package, the directory containing the launched file is the source root.
- Dependent source files must reside in the source tree starting at the source root and at locations matching their packages.
- The launcher only needs to compile the source files referenced by the program; you should not assume every file in the directory is compiled unconditionally.

## 3. Building the Multi-File CLI Utility

### File `Arguments.java`

This class validates and converts command-line arguments into typed data. For example, requiring exactly one input file path:

```java
package com.example.wordcount;

import java.nio.file.Path;

public record Arguments(Path inputFile) {
    public static Arguments parse(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Cach dung: java Main.java <tep-can-dem>"
            );
        }

        return new Arguments(Path.of(args[0]));
    }
}
```

A `record` is well suited for representing small, immutable input data. `Path.of(...)` constructs a path from the user-supplied string.

### File `WordCounter.java`

This class handles reading a UTF-8 file and computing the statistics. The character count in the example counts Unicode code points and excludes newline characters:

```java
package com.example.wordcount;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class WordCounter {
    private WordCounter() { }

    public record Counts(long lines, long words, long characters) { }

    public static Counts count(Path file) throws IOException {
        long lines = 0;
        long words = 0;
        long characters = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            String line;

            while ((line = reader.readLine()) != null) {
                lines++;
                characters += line.codePointCount(0, line.length());

                String content = line.strip();
                if (!content.isEmpty()) {
                    words += content.split("\\s+").length;
                }
            }
        }

        return new Counts(lines, words, characters);
    }
}
```

`try-with-resources` ensures the reader is closed after reading finishes or when an error occurs. `readLine()` strips line-ending characters, so the character counter here does not add `\n` or `\r\n`. Splitting words on whitespace runs using the regular expression `\\s+` is suitable for a learning example; natural-language processing applications require more specialized tokenization rules.

### File `ReportFormatter.java`

Separates result presentation from file-reading logic:

```java
package com.example.wordcount;

import java.nio.file.Path;

public final class ReportFormatter {
    private ReportFormatter() { }

    public static String format(Path file, WordCounter.Counts counts) {
        return "Tệp: " + file + System.lineSeparator()
            + "Số dòng: " + counts.lines() + System.lineSeparator()
            + "Số từ: " + counts.words() + System.lineSeparator()
            + "Số ký tự (Unicode code point, không tính xuống dòng): "
            + counts.characters();
    }
}
```

### File `Main.java`

This is the entry-point class connecting the components:

```java
package com.example.wordcount;

import java.io.IOException;

public final class Main {
    private Main() { }

    public static void main(String[] args) {
        try {
            Arguments arguments = Arguments.parse(args);
            WordCounter.Counts counts = WordCounter.count(arguments.inputFile());
            System.out.println(
                ReportFormatter.format(arguments.inputFile(), counts)
            );
        } catch (IllegalArgumentException e) {
            System.err.println(e.getMessage());
            System.exit(2);
        } catch (IOException e) {
            System.err.println("Khong doc duoc tep: " + e.getMessage());
            System.exit(1);
        }
    }
}
```

Each class has a clear responsibility. The launcher automatically discovers the dependencies `Arguments`, `WordCounter`, and `ReportFormatter` when compiling `Main.java`.

## 4. Running the Program and Passing Arguments

From the `wordcount/` directory, run:

```bash
java src/com/example/wordcount/Main.java data/sample.txt
```

The path `src/com/example/wordcount/Main.java` identifies the source file to launch. Any arguments after the source file are passed to `main(String[] args)`, so `data/sample.txt` becomes `args[0]`.

If `data/sample.txt` has the contents:

```text
Hello Java
Source launcher
```

The output will look like:

```text
Tệp: data/sample.txt
Số dòng: 2
Số từ: 4
Số ký tự (Unicode code point, không tính xuống dòng): 25
```

If a path contains spaces, enclose it in quotes according to your shell:

```bash
java src/com/example/wordcount/Main.java "data/my notes.txt"
```

When the wrong number of arguments is passed, the utility prints usage instructions and exits with exit code `2`. When the file cannot be read, the program prints an error message and exits with code `1`.

## 5. Using External Libraries

Source-file mode supports options that affect the compilation environment, such as `--class-path` and `--module-path`. Place these options **before** the source file path:

```bash
java --class-path "lib/*" \
     src/com/example/wordcount/Main.java \
     data/sample.txt
```

In this example, JARs in `lib/` are added to the class path so the source files can reference compiled library classes. On Windows, the separator for multiple class path entries is a semicolon (`;`); on Linux and macOS it is a colon (`:`). The wildcard form `lib/*` is expanded by the launcher into the JARs in that directory.

Options related to the runtime and compilation must appear before the source file so the launcher can process them. Arguments after the source file are meant for the program, not as compiler options.

## 6. Using `module-info.java` When Modules Are Needed

If `module-info.java` resides directly at the source root, the launcher uses that module declaration for the classes compiled in the source tree. Example structure:

```text
wordcount/
└── src/
    ├── module-info.java
    └── com/example/wordcount/
        ├── Main.java
        ├── Arguments.java
        ├── WordCounter.java
        └── ReportFormatter.java
```

Contents of `src/module-info.java`:

```java
module com.example.wordcount {
    // Packages do not need to be exported if only used within this module.
}
```

When `module-info.java` is present, source files in the source tree are compiled inside the declared module. When this file is absent, classes are compiled in an unnamed module. This mechanism is useful for small single-module examples; if a project needs to compile multiple independent source modules, use `javac`'s module source path workflow or an appropriate build tool.

## 7. Limitations to Know

Source-file mode is designed for quickly running programs from source code. It does not replace the full build workflow of a large application.

| Limitation | Practical Impact |
| --- | --- |
| Annotation processing is disabled, equivalent to `-proc:none` | Processors such as code generators do not run in source-file mode. If the program needs compile-time generated code, use `javac` or a build tool. |
| Not all compiler-specific options can be passed | The launcher only handles compilation options supported in source-file mode; there is no mechanism to pass options such as `-processor` or `-Werror`. |
| The source tree is determined from the launched file's package | Dependent source files must reside inside that tree and follow the package structure. This is not a mechanism for automatically searching every directory in a repository. |
| Compiled classes are loaded by a custom class loader | Classes already on the application class path cannot reference back to classes compiled only from source files during that run. |
| Duplicate launched class name on the application class path causes an error | Avoid having a class with the same name as the launched class present on the class path. |
| The source tree is grouped into only one module via `module-info.java` at the source root | Multi-module projects require a full module compilation workflow. |

If a program requires annotation processors, multiple source modules, full control over compiler flags, automated testing, dependency locking, or producing release artifacts, use `javac` combined with Maven/Gradle or the project's build system. Source-file mode remains useful for experiments, demonstrations, internal scripts, and small CLI utilities.

## 8. Selecting the Source Version on Current JDKs

By default, source-file mode compiles against the version of the running JDK. You can use `--source N` before the source file to restrict the language version and APIs to a specific release:

```bash
java --source 27 src/com/example/wordcount/Main.java data/sample.txt
```

The example above is for JDK 27. The set of supported `N` values varies by JDK; newer JDKs only retain several prior releases. Therefore, when running on another JDK, check `java --help` or the `javac` documentation of that exact version rather than assuming `--source 22` is always still supported. The multi-file source launch feature from JDK 22 remains a stable feature; the examples in this lesson only use finalized Java syntax and APIs, without depending on preview or incubator features.

## 9. When Should You Use the Multi-File Source Launcher?

| Situation | Appropriate Approach |
| --- | --- |
| Lessons with a few separate classes demonstrating packages and responsibilities | Run with `java path/to/Main.java`. |
| Internal CLI utility needing to run from source without creating a separate build step | Use source-file mode if annotation processing or complex builds are not needed. |
| Program needing precompiled dependent JARs | Add JARs with `--class-path` or modules with `--module-path`. |
| Project needing annotation processors, multiple source modules, tests, and release artifacts | Use `javac` and a build tool. |
| Program needing long-term deployment to end users | Build and package the application; do not rely on users having the source tree and a JDK to compile at runtime. |

## Conclusion

The multi-file source launcher lets a small Java program grow from one file into multiple files without a manual compilation step before each run. Place source files according to their packages, launch the file containing `main`, add precompiled dependencies via the class path or module path when needed, and understand the limitations regarding annotation processing, class loaders, and modules. For CLI utilities or learning examples, this is a concise and direct way to run code; for applications requiring controlled builds and releases, switch to a full compilation and packaging workflow.

## References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Launching a Multi-File Program — dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
- [The `javac` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
