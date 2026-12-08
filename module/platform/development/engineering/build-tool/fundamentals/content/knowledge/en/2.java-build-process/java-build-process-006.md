# Copying Resources and Packaging a Simple JAR Library

A Java program often contains many components beyond `.java` source files: configuration files, content templates, images, sample data, or files that need to be read at runtime. These files are collectively called **resources**. When compiling and packaging a Java library, you must put both compiled classes and resources in the right locations so applications using the library can find them.

This lesson walks through the process using the tools included in the JDK: compiling source code, copying resources into the output directory, creating a JAR, and inspecting the JAR. Through the example, you will understand directory structure, resource paths on the classpath, and how another project uses the newly created library.

## 1. What Are Resources in a Java Project?

Java source code is written in `.java` files. When compiling, `javac` transforms source code into bytecode and stores it in `.class` files. However, a program may need to read many other file types at runtime, such as:

- `.properties`: configuration or messages.
- `.json`, `.xml`: structured data or configuration.
- `.txt`, `.html`: text, content templates.
- `.png`, `.jpg`, `.svg`: images.
- Other binary or sample data files.

These files are not Java source code, so `javac` does not automatically compile them into `.class` files. If the program needs to use them, we must ensure they are placed where the application can find them at runtime.

A common directory structure for a Java project is:

```text
greeting-library/
├── src/
│   └── main/
│       ├── java/
│       │   └── com/
│       │       └── example/
│       │           └── greeting/
│       │               └── Greeter.java
│       └── resources/
│           └── com/
│               └── example/
│                   └── greeting/
│                       └── messages.properties
└── build/
```

This is a standard directory convention in Java projects, where:

- `src/main/java` holds Java source code.
- `src/main/resources` holds resources that need to be on the classpath at runtime.
- `build` is the output directory we create to store compilation results and the JAR.

The JDK does not require a project to follow this exact structure. When building manually, you can choose another layout as long as the compile, copy, and package commands use the matching paths. Maven and Gradle recognize directories following this convention automatically under their default configurations.

## 2. Why Must Resources Be Copied into the Output Directory?

Suppose we compile `Greeter.java` into `build/classes`:

```bash
javac -d build/classes src/main/java/com/example/greeting/Greeter.java
```

After this command, the output directory contains:

```text
build/
└── classes/
    └── com/
        └── example/
            └── greeting/
                └── Greeter.class
```

The `messages.properties` file still sits in `src/main/resources`, because `javac` only processes the source code passed to the command. If we create a JAR from `build/classes` alone, the resource will be missing from the JAR.

Therefore, the manual workflow needs an extra step to copy the contents of the resources directory into the output directory. After copying, the required structure is:

```text
build/
└── classes/
    └── com/
        └── example/
            └── greeting/
                ├── Greeter.class
                └── messages.properties
```

Pay close attention to the file's relative location. The resource is placed in `com/example/greeting` because the `Greeter` class belongs to the `com.example.greeting` package and the example will load the resource relative to that package.

The key rule is: **the path structure of resources inside the output directory must match how the Java code looks up those resources**. Simply copying a file into the wrong directory level can prevent the application from finding it even though the file exists on disk.

## 3. Creating a Java Library That Uses Resources

We will create a small library named `greeting-library`. The library provides a `Greeter` class with a method that builds a greeting. The greeting template is read from `messages.properties` instead of being hardcoded in source code.

### 3.1. Writing the Greeter Class

Create `src/main/java/com/example/greeting/Greeter.java`:

```java
package com.example.greeting;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.text.MessageFormat;
import java.util.Properties;

public final class Greeter {

    private Greeter() {
    }

    public static String greet(String name) {
        Properties messages = new Properties();

        try (InputStream input =
                     Greeter.class.getResourceAsStream("messages.properties")) {

            if (input == null) {
                throw new IllegalStateException(
                    "Cannot find messages.properties"
                );
            }

            try (Reader reader =
                         new InputStreamReader(input, StandardCharsets.UTF_8)) {
                messages.load(reader);
            }
        } catch (IOException exception) {
            throw new UncheckedIOException(
                "Cannot read greeting messages",
                exception
            );
        }

        String pattern = messages.getProperty("greeting", "Hello, {0}!");
        return MessageFormat.format(pattern, name);
    }
}
```

This class uses `Greeter.class.getResourceAsStream("messages.properties")` to open the resource. Because the path does not start with `/`, Java searches for the file relative to the package of the `Greeter` class. Hence, the corresponding resource path is:

```text
com/example/greeting/messages.properties
```

The method returns `null` if the resource is not found. That is why the example checks `input == null` and reports a clear error instead of attempting to read a non-existent stream.

The file is read via `InputStreamReader` with `StandardCharsets.UTF_8`. This lets us explicitly specify the text encoding. `Properties.load(InputStream)` has its own encoding rules based on ISO-8859-1; using the overload taking a `Reader` makes UTF-8 text reading explicit in the example.

### 3.2. Creating the Resource File

Create `src/main/resources/com/example/greeting/messages.properties`:

```properties
greeting=Hello, {0}!
```

Where:

- `greeting` is the property key.
- `Hello, {0}!` is the message template.
- `{0}` is the placeholder replaced by `MessageFormat` with the first argument.

Calling `Greeter.greet("Linh")` yields `Hello, Linh!`.

We place the resource in the same package structure as the class using it. This organization keeps resource names clear and avoids confusion when a project has multiple files with the same name.

## 4. Copying Resources and Compiling Source Code

Now we need to prepare a clean output directory, compile the Java class, and copy resources to the right location.

### 4.1. On macOS or Linux

From the root `greeting-library` directory, run:

```bash
rm -rf build/classes
mkdir -p build/classes

javac -d build/classes \
  src/main/java/com/example/greeting/Greeter.java

cp -R src/main/resources/. build/classes/
```

Explanation:

- `rm -rf build/classes` deletes previous outputs to avoid leftover stale resources or classes.
- `mkdir -p build/classes` creates the output directory.
- `javac -d build/classes ...` compiles the class and preserves the package structure under the output directory.
- `cp -R src/main/resources/. build/classes/` copies all contents of the resources directory, including subdirectories, into the output directory.

The trailing `.` on the source path means copying the contents inside `resources`. As a result, the `com` directory is placed directly under `build/classes`.

### 4.2. On Windows PowerShell

If using PowerShell, you can run the equivalent commands:

```powershell
Remove-Item build/classes -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path build/classes | Out-Null

javac -d build/classes src/main/java/com/example/greeting/Greeter.java

Copy-Item -Path src/main/resources/* -Destination build/classes -Recurse -Force
```

`Copy-Item` copies files and subdirectories from resources into the output directory. If the project has hidden files or special resource layouts, verify that all required inputs were copied.

After these steps, inspect the directory structure. Both `Greeter.class` and `messages.properties` must reside under:

```text
build/classes/com/example/greeting/
```

Do not put the `resources` folder itself inside `build/classes`, because then the path on the classpath would become `resources/com/example/greeting/messages.properties`, which differs from the path the `Greeter` class looks for.

## 5. Packaging into a JAR Library

**JAR (Java Archive)** is an archive file format used to bundle Java classes, resources, and metadata into a single file. Structurally, a JAR is based on the ZIP format and can be used by Java as an entry on the classpath.

Once the files are in `build/classes`, run the following command from the project root directory:

```bash
jar --create --file build/greeting-library.jar -C build/classes .
```

Meaning of the components:

- `jar` invokes the packaging tool bundled with the JDK.
- `--create` instructs it to create a new JAR.
- `--file build/greeting-library.jar` specifies the output file path and name.
- `-C build/classes` tells the tool to change into `build/classes` before collecting files.
- `.` selects the entire contents of that directory to include in the JAR.

The `-C` option is very important. Thanks to it, paths inside the JAR start from the `com/` package instead of including the `build/classes/` prefix. When Java searches for classes or resources on the classpath, this relative structure must be exact.

A JAR created this way typically has a layout similar to:

```text
greeting-library.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/
    └── example/
        └── greeting/
            ├── Greeter.class
            └── messages.properties
```

The `jar` tool generates a basic manifest automatically if needed. Because this is a library JAR, there is no need to declare `Main-Class`: a library provides classes and resources for another program to use, rather than necessarily being a standalone application runnable with `java -jar`.

If using an older JDK that does not support long options, you can use the traditional syntax:

```bash
jar cf build/greeting-library.jar -C build/classes .
```

## 6. Inspecting the Contents of the JAR

Successful packaging alone does not prove resources landed in the right location. We can list the contents of the JAR with:

```bash
jar --list --file build/greeting-library.jar
```

With the older syntax:

```bash
jar tf build/greeting-library.jar
```

The output should contain paths similar to:

```text
META-INF/
META-INF/MANIFEST.MF
com/
com/example/
com/example/greeting/
com/example/greeting/Greeter.class
com/example/greeting/messages.properties
```

The tool may show extra or fewer directory entries depending on how the archive was built. The two entries to look for are:

- `com/example/greeting/Greeter.class`: the compiled class of the library.
- `com/example/greeting/messages.properties`: the resource the class needs to read.

If the JAR only contains `Greeter.class` without `messages.properties`, the program will fail to load the greeting template. In that case, go back and inspect the resource copying step and the packaging command.

## 7. Using the JAR Library from Another Project

A library is only useful when another application can locate and use it. We can place `greeting-library.jar` on the classpath of the consuming program.

For example, create `src/consumer/java/demo/App.java`:

```java
package demo;

import com.example.greeting.Greeter;

public class App {
    public static void main(String[] args) {
        System.out.println(Greeter.greet("Linh"));
    }
}
```

Suppose the consumer program and the library live in the same workspace as follows:

```text
workspace/
├── greeting-library/
│   └── build/
│       └── greeting-library.jar
└── consumer/
    └── src/
        └── consumer/
            └── java/
                └── demo/
                    └── App.java
```

After compiling the library, change into the `consumer` directory and compile the application with the JAR on the classpath:

```bash
mkdir -p build/classes

javac -cp ../greeting-library/build/greeting-library.jar \
  -d build/classes \
  src/consumer/java/demo/App.java
```

When running, the classpath must include both the application's classes and the library:

```bash
java -cp "build/classes:../greeting-library/build/greeting-library.jar" demo.App
```

On Windows, the separator between classpath entries is a semicolon `;`, while on macOS and Linux it is a colon `:`. The run command on Windows will be:

```powershell
java -cp "build/classes;../greeting-library/build/greeting-library.jar" demo.App
```

Expected output:

```text
Hello, Linh!
```

This output demonstrates that the application found the `Greeter` class inside the JAR, and that class also successfully read `messages.properties` from the same JAR. When resources are on the classpath, you do not need to know which internal source folder the JAR came from; Java locates resources via the classpath mechanism.

If a library depends on other libraries, those dependencies must also be present on the compile or runtime classpath as needed. The JAR created here only contains this library's own classes and resources; it does not automatically bundle external dependencies.

## 8. Resource Paths in Java

A common mistake is confusing paths relative to a package with paths relative to the classpath root. Java provides several ways to load resources, each with its own rules.

| Call | How Path Is Interpreted |
|---|---|
| `Greeter.class.getResourceAsStream("messages.properties")` | Relative to the package of the `Greeter` class |
| `Greeter.class.getResourceAsStream("/com/example/greeting/messages.properties")` | Relative to the classpath root |
| `Greeter.class.getClassLoader().getResourceAsStream("com/example/greeting/messages.properties")` | Relative to the classpath root; do not add a leading `/` |

For example, the following two calls point to the same resource:

```java
Greeter.class.getResourceAsStream("messages.properties");

Greeter.class.getResourceAsStream(
    "/com/example/greeting/messages.properties"
);
```

When using `ClassLoader.getResourceAsStream`, do not put a leading `/` in the path:

```java
Greeter.class.getClassLoader().getResourceAsStream(
    "com/example/greeting/messages.properties"
);
```

Paths inside a JAR use forward slashes `/` as directory separators. Use relative resource names on the classpath rather than hardcoding absolute paths from your development machine, such as `C:\project\src\main\resources\...`. Absolute paths from a developer machine will no longer work when the library is used on another machine or loaded directly from a JAR.

## 9. Common Errors When Copying and Packaging

| Symptom | Possible Cause | How to Check or Fix |
|---|---|---|
| `getResourceAsStream` returns `null` | File was not packaged or path is incorrect | Use `jar tf` to check the resource location; compare with the path in code |
| Works when using directories, fails when using the JAR | Resource only sits in the source folder or was copied to the wrong level | Ensure resources are copied into the classpath output before creating the JAR |
| JAR contains paths like `build/classes/com/...` | Packaged from the root directory without using `-C` properly | Use `jar ... -C build/classes .` to collect contents from inside the output directory |
| Program reports library class not found | JAR was not added to the classpath | Add the JAR path to `-cp` when compiling and running |
| Vietnamese text or special characters are garbled | Mismatched encoding when writing and reading | Choose UTF-8 explicitly and read using `InputStreamReader` with `StandardCharsets.UTF_8` |
| Output still contains old files deleted from source | Output directory retains artifacts from a previous build | Delete the output directory, then recompile and copy resources from scratch |
| Works on one OS but fails on another | Wrong classpath separator or reliance on machine-specific paths | Use `;` on Windows, `:` on macOS/Linux, and avoid absolute paths |

In particular, rebuilding a JAR from a stale output directory can accidentally include files that no longer exist in source control. Therefore, when performing manual builds, clean the output directory before compiling and copying resources.

## 10. Complete Workflow to Remember

For a simple Java library with resources, the manual workflow can be summarized as a sequence of operations:

```mermaid
flowchart TD
    A[".java source code and resources"] --> B["Create clean output directory"]
    B --> C["Compile with javac"]
    C --> D["Copy resources into output"]
    D --> E["Package with jar"]
    E --> F["List and inspect JAR contents"]
    F --> G["Add JAR to application's classpath"]
    G --> H["Run application and read resources"]
```

Each step solves one part of the workflow:

1. **Compile** produces `.class` files from source code.
2. **Copy resources** places non-source files onto the output classpath.
3. **Package** bundles classes and resources into a JAR.
4. **Inspect** confirms the JAR contains the expected files and paths.
5. **Consume** adds the JAR to the classpath so another program can access its classes and resources.

As a project grows larger, these steps can become tedious and error-prone. Build tools like Maven or Gradle automate compilation, resource copying, and packaging according to project configuration. Even so, understanding the manual process tells you what the build tool needs to perform and makes it easier to diagnose why a resource fails to appear in the build output.

## 11. Self-Check

1. Why doesn't `javac` automatically place `.properties` files into the directory containing compiled classes?
2. If the `Greeter` class belongs to package `com.example.greeting`, what relative path is used to load `messages.properties`?
3. Why is it necessary to copy the contents of `src/main/resources` into the output directory before packaging?
4. What effect does the `-C build/classes .` option in the `jar` command have on paths inside the JAR?
5. What does another application need to do to call `Greeter.greet("Linh")` from the JAR library?
6. Why doesn't a simple library JAR necessarily need a `Main-Class` attribute in its manifest?

If you can answer these questions and explain why Java classes can still find resources after moving from an output directory into a JAR, you have mastered the process of copying resources and packaging a simple Java library.
