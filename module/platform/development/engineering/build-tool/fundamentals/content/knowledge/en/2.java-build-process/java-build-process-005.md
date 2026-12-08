# Adding JAR Libraries to a Manual Compilation and Execution Workflow

When writing a Java program that uses external libraries, source code often references classes not included in the JDK. Those classes may be provided as one or more JAR files. To compile and run the program with direct Java commands, you must tell the tools where to find these classes at both stages.

The mechanism used to specify those locations is called the **classpath**. Put simply: the classpath is a list of directories and JAR files that the compiler or JVM searches when it needs to load a class. A complete manual workflow typically consists of preparing the JARs, adding them to the classpath at compile time, adding the required JARs to the classpath at runtime, and verifying the result.

## 1. What Is a JAR and Why Does a Program Need a Classpath?

A JAR (Java ARchive) is a ZIP-formatted archive file typically containing **.class** bytecode files, resources, and descriptive metadata. A Java library is usually distributed as a JAR so other programs can use the classes it provides.

For example, source code might import a class from the Gson library:

~~~java
package com.example;

import com.google.gson.Gson;

public class Main {
    public static void main(String[] args) {
        Gson gson = new Gson();
        System.out.println(gson.toJson("Hello JAR"));
    }
}
~~~

The **Gson** class does not belong to the JDK. If you only invoke the compiler with the source file, **javac** does not know which JAR contains this class and may report missing package or symbol errors. At runtime, the JVM also needs to find the bytecode for **Gson** and any classes the library depends on.

Therefore, the JAR must be provided to both tools:

- **javac** needs to find the library to validate types, methods, and fields used in source code.
- **java** needs to find the library to load classes when the program executes.

Successful compilation does not mean the program already has all libraries available at runtime. External JARs usually remain in their own locations and are not automatically copied into the directory containing the application's **.class** files.

## 2. Preparing the Directory Structure

You can organize a small Java project like this:

~~~text
my-java-app/
├── lib/
│   └── gson-2.10.1.jar
├── src/
│   └── com/
│       └── example/
│           └── Main.java
└── out/
~~~

In this layout:

- **src/** contains source code.
- **lib/** contains external JAR libraries.
- **out/** is where **.class** files are stored after compilation.
- **gson-2.10.1.jar** is an example library. Replace the name and version with your project's actual JAR file.

Run commands from the root **my-java-app/** directory so the relative paths in these examples have the same meaning. If you run commands from another directory, adjust the paths accordingly or navigate back to the root directory first.

A JAR can contain many packages. Package paths inside a JAR correspond to package names in source code. For instance, the class **com.google.gson.Gson** is typically located at **com/google/gson/Gson.class** inside the JAR. When searching for this class, the classpath must point to the **JAR file**, not a hypothetical path to individual **.class** files inside it.

## 3. Adding a JAR to the Classpath When Compiling

The **-cp** or **-classpath** option of **javac** specifies the classpath used during compilation. You can use the short form **-cp** or the long form **--class-path**.

~~~text
javac -cp "library-path" -d output-directory source-file-path
~~~

With the example structure above, the compile command is:

~~~bash
javac -cp "lib/gson-2.10.1.jar" -d out src/com/example/Main.java
~~~

Meaning of each part:

- **javac**: invokes the Java compiler.
- **-cp "lib/gson-2.10.1.jar"**: adds the Gson JAR to the classpath so **javac** finds **com.google.gson.Gson**.
- **-d out**: writes **.class** files into the **out** directory, creating the necessary package subdirectories.
- **src/com/example/Main.java**: the source file to compile.

After compilation, the output structure looks like:

~~~text
my-java-app/
├── lib/
│   └── gson-2.10.1.jar
├── src/
│   └── com/
│       └── example/
│           └── Main.java
└── out/
    └── com/
        └── example/
            └── Main.class
~~~

The **out/** directory is the **classpath root** for the compiled application classes. When the fully qualified class name is **com.example.Main**, the JVM looks for **com/example/Main.class** underneath each classpath entry. Thus, the classpath needs to include **out/**, not **out/com/example/**.

### Compiling on Windows

On Windows, the separator between classpath entries is a semicolon (**;**). With a single JAR, the command is the same as above:

~~~powershell
javac -cp "lib/gson-2.10.1.jar" -d out src/com/example/Main.java
~~~

If the path contains spaces, wrap the path in quotes:

~~~powershell
javac -cp "third-party libraries/gson-2.10.1.jar" -d out src/com/example/Main.java
~~~

### Compiling on macOS and Linux

On macOS and Linux, the separator between classpath entries is a colon (**:**):

~~~bash
javac -cp "lib/gson-2.10.1.jar" -d out src/com/example/Main.java
~~~

Although the single-JAR example does not yet show the separator difference, this rule matters as soon as you add multiple classpath entries.

## 4. Adding Multiple JAR Libraries

An application may need multiple libraries at once. List all directories or JARs in the same classpath value and separate them with the character appropriate for the operating system.

For example, suppose a project has two libraries:

~~~text
lib/
├── gson-2.10.1.jar
└── commons-lang3-3.14.0.jar
~~~

On Windows:

~~~powershell
javac -cp "lib/gson-2.10.1.jar;lib/commons-lang3-3.14.0.jar" -d out src/com/example/Main.java
~~~

On macOS and Linux:

~~~bash
javac -cp "lib/gson-2.10.1.jar:lib/commons-lang3-3.14.0.jar" -d out src/com/example/Main.java
~~~

If the **lib/** directory contains only the JARs you need, you can use the wildcard **\*** to add all JARs directly in that directory to the classpath:

~~~text
javac -cp "lib/*" -d out src/com/example/Main.java
~~~

This syntax is supported on Windows, macOS, and Linux. Wrap the expression in quotes so the shell does not expand the wildcard before passing the argument to the Java tool.

The **\*** wildcard only includes JAR files directly inside the specified directory; it does not search JARs in subdirectories. If libraries are organized across multiple subdirectories, list each appropriate directory or JAR.

When multiple versions of the same library exist or multiple JARs contain classes with identical names, classpath ordering can affect which class is found first. In that situation, declare each JAR explicitly and verify versions to avoid loading the wrong class.

## 5. Adding JARs to the Classpath When Running the Program

After compiling, you need to specify both:

1. The directory containing the application's classes, e.g., **out/**.
2. The JARs the application needs during execution, e.g., **lib/gson-2.10.1.jar**.

General syntax:

~~~text
java -cp "classpath" fully-qualified-class-name
~~~

On macOS and Linux:

~~~bash
java -cp "out:lib/gson-2.10.1.jar" com.example.Main
~~~

On Windows:

~~~powershell
java -cp "out;lib/gson-2.10.1.jar" com.example.Main
~~~

Example output:

~~~text
"Hello JAR"
~~~

The name **com.example.Main** is the fully qualified class name, including the package. Do not append the **.class** extension and do not put the **.java** source file path in this position.

If the program needs multiple JARs, include them on the runtime classpath just like at compile time:

~~~text
# Windows
java -cp "out;lib/gson-2.10.1.jar;lib/commons-lang3-3.14.0.jar" com.example.Main

# macOS or Linux
java -cp "out:lib/gson-2.10.1.jar:lib/commons-lang3-3.14.0.jar" com.example.Main
~~~

You can use **lib/*** to load all JARs directly in the **lib/** directory:

~~~text
# Windows
java -cp "out;lib/*" com.example.Main

# macOS or Linux
java -cp "out:lib/*" com.example.Main
~~~

Crucially, the runtime classpath must include every library required at execution time. One library may depend on other libraries; in that case, transitive dependencies must also be included on the classpath if they are not already packaged otherwise.

## 6. Distinguishing Compile-Time and Runtime Classpaths

The classpaths for **javac** and **java** serve two different stages:

| Stage | Tool | What to Put on the Classpath |
|---|---|---|
| Compilation | **javac** | Directories or JARs containing classes referenced by source code |
| Execution | **java** | Directory containing application classes and all JARs needed to load classes at runtime |

The two classpaths often share the same libraries, but the runtime classpath must also include the application's compiled output. For example:

~~~text
Compile:
javac -cp "lib/gson-2.10.1.jar" -d out src/com/example/Main.java

Run on Windows:
java -cp "out;lib/gson-2.10.1.jar" com.example.Main

Run on macOS or Linux:
java -cp "out:lib/gson-2.10.1.jar" com.example.Main
~~~

Common scenarios:

- **JAR present at compile time but missing at runtime:** **javac** compiles successfully, yet the JVM reports a missing class when the program uses the library.
- **JAR present at runtime but missing at compile time:** if source code directly imports or references library classes, **javac** still cannot compile.
- **Missing transitive dependency:** the application finds the main library, but a class needed by that library is absent from the classpath. The error typically surfaces when the execution path actually reaches the missing class.
- **Wrong directory added to the classpath:** if a class has package **com.example**, the classpath must point to the directory immediately above **com/**.

Therefore, when verifying a manual workflow, inspect the compile command and the run command separately. Do not assume settings from the first command automatically apply to the second.

## 7. Using the CLASSPATH Environment Variable

Java also supports the **CLASSPATH** environment variable. When **-cp** or **-classpath** is omitted on the command line, Java tools can fall back to this environment variable's value. However, doing so makes compile and run commands dependent on the current terminal or machine configuration.

Example in PowerShell:

~~~powershell
$env:CLASSPATH = "out;lib/gson-2.10.1.jar"
java com.example.Main
~~~

On macOS or Linux:

~~~bash
export CLASSPATH="out:lib/gson-2.10.1.jar"
java com.example.Main
~~~

You can clear the environment variable in PowerShell:

~~~powershell
Remove-Item Env:CLASSPATH
~~~

And on macOS or Linux:

~~~bash
unset CLASSPATH
~~~

For exercises, tutorials, or scripts that need to run repeatably, specify the classpath explicitly in the command with **-cp**. That makes it easy for readers to see which libraries the program uses and reduces side effects from stale environment configuration.

When passing **-cp** on the command line, that value serves as the classpath for the current command. If you need the current working directory, add a dot (**.**) as a separate classpath entry. For example:

~~~text
# Windows
java -cp ".;out;lib/*" com.example.Main

# macOS or Linux
java -cp ".:out:lib/*" com.example.Main
~~~

## 8. Running a Class via Classpath vs. Running an App with java -jar

Not every JAR is a directly runnable application. A library JAR typically just contains classes for other programs to use; it may not declare a startup class.

### Running the Main Class via Classpath

When using the classpath, you specify the name of the class containing the **main** method:

~~~text
java -cp "out;lib/*" com.example.Main
~~~

On macOS or Linux, replace the semicolon with a colon:

~~~text
java -cp "out:lib/*" com.example.Main
~~~

This approach fits when the main class resides in an output directory and libraries are stored separately.

### Running an Executable JAR with java -jar

An executable JAR needs to declare the **Main-Class** attribute in its manifest file. Example contents of **MANIFEST.MF**:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/gson-2.10.1.jar

~~~

After compiling the application class into **out/**, you can create the application JAR:

~~~bash
jar --create --file app.jar --manifest MANIFEST.MF -C out .
~~~

Then run:

~~~bash
java -jar app.jar
~~~

The **Main-Class** attribute tells the JVM which class to run. The **Class-Path** attribute declares additional JARs the application needs. Paths in a manifest's **Class-Path** are resolved relative to the application JAR's location; in this example, **lib/gson-2.10.1.jar** must live inside a **lib/** directory next to **app.jar**.

One thing to remember: when using the **-jar** option, the JVM takes classpath information from the JAR and manifest according to that mode's rules; other classpath settings on the command line or from environment variables are not used to supplement the classpath. Therefore, the following command is not the way to add Gson to a JAR launched with **-jar**:

~~~text
java -cp "lib/gson-2.10.1.jar" -jar app.jar
~~~

Instead, declare dependencies in the manifest, package dependencies in an appropriate way, or run the main class using **-cp** instead of **-jar**.

A library JAR without **Main-Class** normally cannot be run with **java -jar**. That does not mean the JAR is broken; it is simply designed to be placed on another application's classpath.

## 9. Inspecting JAR Contents and Java Configuration

When you suspect an issue with paths or library contents, you can use tools included with the JDK to inspect them.

Check Java versions:

~~~text
java -version
javac -version
~~~

The two versions should be compatible with each other. If you compile with a newer JDK and run with an older runtime, the program may hit a bytecode version error.

List JAR contents:

~~~text
jar tf lib/gson-2.10.1.jar
~~~

The output lists the entries inside the JAR. You can look for the needed class path, such as **com/google/gson/Gson.class**, to confirm the JAR contains that class.

Inspect a public class in a library:

~~~text
javap -classpath lib/gson-2.10.1.jar com.google.gson.Gson
~~~

This command displays the class signature and public members visible to the compiler. It is a helpful way to verify package names, class names, or methods when code examples do not match the JAR version you have.

When a path contains spaces, wrap the entire path or classpath value in quotes. When using multiple classpath entries, check the OS-specific separator and verify each file actually exists.

## 10. Common Errors and Troubleshooting

| Message or Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| **package ... does not exist** | JAR is missing from the compile classpath, JAR path is wrong, or JAR does not contain the needed package | Check the path; use **jar tf** to inspect contents; add the JAR to **javac -cp** |
| **cannot find symbol** | Class, method, or field does not exist in the library version used; wrong import; missing compile dependency | Check imports, JAR version, and API signatures using **javap** |
| **Could not find or load main class** | Wrong main class name, mismatched package, or classpath does not point to the package root | Check fully qualified name, **.class** file location, and classpath entries |
| **NoClassDefFoundError** | JVM needs a class but cannot find it at runtime; often due to a missing JAR or missing transitive dependency | Add the required JAR to the runtime classpath; check dependent libraries |
| **ClassNotFoundException** | Application or framework code searches for a class by name, but the classloader cannot find it | Check the class name, classpath, and class-loading mechanism in use |
| **no main manifest attribute** | JAR does not declare **Main-Class** but was launched with **java -jar** | Add **Main-Class** to the manifest or run the main class with **java -cp** |
| **UnsupportedClassVersionError** | Bytecode was compiled with a newer Java version than the running runtime | Check **java -version** and **javac -version**; use a matching runtime or compile for a compatible target version |
| **NoSuchMethodError** | At runtime, the JVM loads a different library version than the one the code compiled against | Check order and versions of JARs on the classpath; remove duplicates or incompatible versions |

### A Short Diagnostic Routine

When the program fails to run, check in the following order:

1. Confirm the JAR exists at the exact path used by the command.
2. Use **jar tf** to verify the JAR contains the required class.
3. Check the **javac** command's classpath if the error happens during compilation.
4. Check the **java** command's classpath if the error happens during execution.
5. Check the package name and main class name; the classpath must point to the root of the package tree.
6. Check transitive dependencies and library versions if the error only appears when a specific feature is invoked.
7. Check JDK and runtime versions if the error message mentions bytecode versions.

## 11. Complete Sample Workflow

Suppose you have source file **src/com/example/Main.java** using Gson, the JAR is in **lib/**, and compilation output goes to **out/**.

**Step 1: Verify the project structure**

~~~text
my-java-app/
├── lib/
│   └── gson-2.10.1.jar
├── src/
│   └── com/
│       └── example/
│           └── Main.java
└── out/
~~~

**Step 2: Compile the source code**

~~~text
javac -cp "lib/gson-2.10.1.jar" -d out src/com/example/Main.java
~~~

**Step 3: Run the application**

Windows:

~~~powershell
java -cp "out;lib/gson-2.10.1.jar" com.example.Main
~~~

macOS or Linux:

~~~bash
java -cp "out:lib/gson-2.10.1.jar" com.example.Main
~~~

**Step 4: Verify the output**

If the program prints the expected JSON string, the JVM found both the application class and the library in the example. If an error occurs, identify whether it arose at compile time or runtime, then check the corresponding classpath.

## 12. Principles to Remember

- A library JAR must be added to **javac**'s classpath if source code references classes in that JAR.
- Required JARs must be present on the JVM's classpath when running the program.
- When running via classpath, include the root directory containing the application's packages on the classpath and invoke the main class by its fully qualified name.
- Use a semicolon (**;**) to separate classpath entries on Windows; use a colon (**:**) on macOS and Linux.
- You can use **lib/*** to add all JARs directly inside a directory to the classpath; this expression does not search subdirectories recursively.
- **java -jar** requires an executable JAR declaring **Main-Class**. If the application needs external JARs, declare them in the manifest or choose an appropriate launch method.
- Prefer writing the classpath explicitly in commands or scripts so the compile and run workflow can be reproduced on other machines.

Understanding how to add JARs to the classpath clarifies the manual Java workflow: source code is compiled into bytecode, libraries are referenced from specified locations, and the JVM loads required classes as the program runs. This is also the foundation for understanding how build tools like Maven or Gradle manage dependencies and classpaths automatically.
