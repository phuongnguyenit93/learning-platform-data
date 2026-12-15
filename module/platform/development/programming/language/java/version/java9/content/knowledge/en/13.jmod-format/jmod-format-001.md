# Distinguishing JMOD from Modular JAR

In the Java Platform Module System (JPMS), both **modular JAR** and **JMOD** can package a Java module, but they serve different stages of the build and deployment process. A modular JAR is the standard archive format for distributing and running modules. JMOD is a specialized JDK packaging format that is especially useful when creating a runtime image with the **jlink** tool.

Key takeaway: **use a modular JAR when an application needs to load modules at runtime; use JMOD when you need to package a module together with additional components for JDK tools, especially jlink, to create a runtime image.** A JMOD is not a modular JAR with a renamed file extension.

## 1. What is a Modular JAR?

A modular JAR is a standard JAR file that contains **module-info.class** at the root of the archive. This file is compiled from **module-info.java** and describes the module: module name, required modules, exported packages, opened packages, and services used or provided.

A modular JAR typically contains:

- **module-info.class**.
- Compiled classes.
- Resources needed by the module at runtime.
- Standard JAR metadata, such as a manifest if the project uses one.

Example structure after compilation:

~~~text
out/
├── module-info.class
└── com/
    └── example/
        └── greeter/
            └── Main.class
~~~

When packaging the entire contents of the **out** directory into a JAR, **module-info.class** resides at the root of the archive. Java can recognize that JAR as an explicit module when the JAR is placed on the module path.

Modular JARs are used directly in common steps:

- Compiling dependent modules with **javac --module-path**.
- Running the application using the module system with **java --module-path**.
- Distributing Java libraries or applications as JARs.
- Inspecting the descriptor with **jar --describe-module**.

Example of running a module from the **mods** directory:

~~~bash
java --module-path mods --module com.example.greeter/com.example.greeter.Main
~~~

Here **com.example.greeter** is the module name; the part after the slash is the class containing the **main** method. The module is located from the artifacts on the module path.

**Note on JARs without a descriptor:** a JAR that does not contain **module-info.class** can still be placed on the module path and treated as an automatic module according to JPMS naming rules. However, it is not an explicit modular JAR. If a JAR is placed on the classpath, **module-info.class** is not used to create a module; the JAR's classes belong to the unnamed module.

## 2. What is JMOD?

JMOD is a specialized archive format managed by the JDK's **jmod** tool. A JMOD also packages a module's contents, but in addition to classes and resources, it can contain components that standard JARs lack a dedicated structure to manage, for example:

- Native libraries.
- Native commands or executables accompanying the module.
- Configuration files.
- Header files.
- Legal notices.
- Man pages.

JMOD has separate sections for these content groups. The **classes** section holds the module's classes and resources; other sections only appear when the JMOD package includes the corresponding components. Therefore, JMOD fits how JDK modules and modules requiring extra components for creating runtime images are packaged.

The **jmod** tool supports the main operations:

- **jmod create**: creates a JMOD from module contents.
- **jmod describe**: displays the descriptor and module information.
- **jmod list**: lists the archive contents.
- **jmod extract**: extracts JMOD contents.
- **jmod hash**: records module dependency hashes when required by the packaging workflow.

Modern JDKs continue to provide a **jmods** directory inside the JDK distribution. These JMODs are an essential input when **jlink** assembles a custom runtime image.

JMOD primarily serves module packaging and linking within the toolchain. The Java launcher does not load **.jmod** files directly as runtime modules. When an application needs modules to run, provide a modular JAR or a runtime image created with **jlink**.

## 3. Direct Comparison

| Criterion | Modular JAR | JMOD |
|---|---|---|
| File extension | **.jar** | **.jmod** |
| Format | Standard JAR | Dedicated packaging format managed by **jmod** |
| Module descriptor | **module-info.class** at the JAR root | Descriptor inside the JMOD's module contents |
| Primary contents | Classes, resources, and JAR metadata | Classes, resources, and additional sections such as native libraries, commands, config, headers, legal notices, and man pages |
| Typical purpose | Distributing libraries/applications and loading modules at runtime | Packaging modules for the toolchain, especially for creating runtime images |
| Common tools | **jar**, **javac**, **java** | **jmod**, **jlink** |
| Direct loading by Java launcher | Can be loaded from the runtime module path | Cannot be loaded directly from a JMOD file |
| Suitable for | Standard Java modules that need to be distributed or run | Modules that need to carry additional system components or are packaged for linking |

Both can represent a module in the JPMS ecosystem, but they are not interchangeable at every step. The most important difference lies in their intended purpose and JMOD's ability to package additional components.

## 4. Two Different Usage Flows

### 4.1. Modular JAR: Distributing and Running a Module

Common flow for a Java library or application:

~~~text
module-info.java + source code
          |
          | javac
          v
module-info.class + class files
          |
          | jar
          v
modular JAR (.jar)
          |
          | java --module-path
          v
Java application running on JPMS
~~~

A modular JAR is the right choice when you need to deliver a module to another application, store it in an artifact repository, or place it directly on the module path to run.

### 4.2. JMOD: Packaging and Creating a Runtime Image

Flow for creating a custom runtime image:

~~~text
module-info.java + source code
          |
          | javac
          v
module-info.class + class files
          |
          | jmod create
          v
JMOD (.jmod)
          |
          | jlink
          v
Custom runtime image
          |
          | java inside the image
          v
Application running on that runtime image
~~~

**jlink** analyzes the modules and required dependencies, then creates a runtime image containing the selected modules along with the necessary runtime. JMOD is a suitable input for this linking step, especially when the module has native libraries or additional sections.

**jlink** also works with modules provided as modular JARs or exploded modules when appropriate. Thus, not every module has to be converted into a JMOD. Choose JMOD when you need the additional packaging capabilities of this format or when the build/runtime image workflow requires it.

## 5. Example: Creating a Modular JAR and a JMOD from the Same Module

This example uses modern JDK syntax (Java 17+). Suppose the source has the following structure:

~~~text
src/
├── module-info.java
└── com/
    └── example/
        └── greeter/
            └── Main.java
~~~

Contents of **src/module-info.java**:

~~~java
module com.example.greeter {
}
~~~

Contents of **src/com/example/greeter/Main.java**:

~~~java
package com.example.greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from modular JAR!");
    }
}
~~~

### Step 1: Compile the Module

Create the **out**, **mods**, and **jmods** directories before running the command:

~~~bash
javac -d out src/module-info.java src/com/example/greeter/Main.java
~~~

After compilation, the **out** directory contains **module-info.class** and the **Main** class.

### Step 2: Create and Run the Modular JAR

~~~bash
jar --create --file mods/com.example.greeter.jar -C out .
java --module-path mods --module com.example.greeter/com.example.greeter.Main
~~~

Output:

~~~text
Hello from modular JAR!
~~~

You can inspect the module descriptor:

~~~bash
jar --describe-module --file mods/com.example.greeter.jar
~~~

### Step 3: Create and Inspect the JMOD

Use the same compiled contents to create the JMOD:

~~~bash
jmod create --class-path out jmods/com.example.greeter.jmod
~~~

View the descriptor and list of contents:

~~~bash
jmod describe jmods/com.example.greeter.jmod
jmod list jmods/com.example.greeter.jmod
~~~

These commands show the module packaged in the JMOD and the entries present in the archive. The JMOD still contains the module's class/resource contents; this format also allows adding other sections when the packaging workflow requires them.

### Step 4: Use the JMOD to Create a Runtime Image

JDK system modules are located in **$JAVA_HOME/jmods**. Add the **jmods** directory containing the newly created JMOD to **jlink**'s module path.

On Linux/macOS:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:jmods" --add-modules com.example.greeter --output runtime
runtime/bin/java --module com.example.greeter/com.example.greeter.Main
~~~

On Windows PowerShell:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;jmods" --add-modules com.example.greeter --output runtime
.\runtime\bin\java.exe --module com.example.greeter/com.example.greeter.Main
~~~

Output when running the application from the runtime image:

~~~text
Hello from modular JAR!
~~~

In the example, the JMOD is an input to **jlink**. The program is run using the Java launcher inside the created runtime image; the launcher does not run the **com.example.greeter.jmod** file directly.

## 6. Which Format to Choose?

Choose **modular JAR** when:

- You are developing a standard Java library or application.
- The artifact needs to be distributed via a Maven/Gradle repository or handed off to another application.
- The module needs to be compiled and loaded at runtime via the module path.
- The contents are primarily Java classes and resources.

Choose **JMOD** when:

- You need to package a module along with native libraries, commands, configuration, header files, or additional sections.
- You are building a custom runtime image with **jlink**.
- The JDK or toolchain module packaging workflow requires JMOD.

If you only have Java classes and resources, a modular JAR is usually the simpler and more appropriate distribution artifact. There is no need to create a JMOD for every library or application. If a JMOD contains native code, those components must match the target platform of the runtime image.

## 7. Common Misconceptions

1. **Renaming a JAR file to .jmod does not create a JMOD.** JMOD has its own format and must be created with **jmod**.
2. **Do not place a JMOD on the application's runtime module path.** The Java launcher does not load JMOD files directly; use a modular JAR or run the application from a runtime image created by **jlink**.
3. **Not every JAR on the module path is an explicit modular JAR.** A JAR without **module-info.class** can be treated as an automatic module; distinguish it from a module with an explicit descriptor.
4. **Do not confuse jmod with jlink.** **jmod** manages the JMOD format; **jlink** combines modules and dependencies to create a runtime image.
5. **Do not assume JMOD is always necessary.** Modular JARs satisfy most standard Java module distribution needs.

## 8. Conclusion

A modular JAR is a standard JAR containing a module descriptor, suited for distributing and loading modules when an application runs. JMOD is a specialized JDK packaging format that can carry native code and system components, primarily serving the toolchain and the runtime image creation step with **jlink**.

Decide based on where the artifact is used: **module needs to be loaded by an application at runtime → modular JAR; module needs to be packaged for linking into a runtime image → consider JMOD.**