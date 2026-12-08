# Module Path, Classpath, and Maven Modules vs. JPMS Modules

## 1. Problem: one word "module," two completely different mechanisms

In a Java project built with Maven, the word **module** can refer to two completely different things:

1. **Maven module**: a **Maven project/POM** listed in an aggregator's `<modules>` so the Maven reactor builds it alongside other projects. It has coordinates `groupId:artifactId:version` and may publish a JAR, WAR, or other artifact.
2. **JPMS module** (*Java Platform Module System*, Java 9+): a **Java encapsulation and access-control unit**, typically defined by `module-info.java` declaring its module name, required modules (`requires`), and exported packages (`exports`). The JVM and `javac` resolve it via the **module path** or an appropriate module mechanism.

Both types of modules **can coexist**, yet they are not equivalent:

- A 5-module Maven reactor **does not automatically** create 5 JPMS named modules.
- A JAR built by Maven from a project **is not naturally** an explicit named module; it needs `module-info.class` or automatic-module rules when placed on the module path.
- `<module>greeter-lib</module>` in a parent POM is a **project directory path**. `module org.example.greeter { ... }` in Java is a **module name resolved by Java**. Those two strings do not have to match.
- `<dependency>` in a POM controls which artifacts Maven resolves and which JARs enter the input classpath/module path. `requires` in `module-info.java` governs Java **module readability**; it never downloads artifacts from a Maven repository.
- `exports` does not publish an artifact to Maven Central; it governs **which packages are accessible from outside a named module** when running under JPMS.

**Quick mnemonic:** Maven modules solve **build orchestration and artifact dependencies**; JPMS modules solve **module readability, package visibility, and strong encapsulation**; classpath and module path are **two mechanisms Java tools use to locate and load classes/modules**.

This lesson clarifies that boundary, highlights where the two intersect, and provides a **multi-module Java 17 + Maven project** that you can compile, run via JPMS, and re-run via classpath to compare.

## 2. Direct side-by-side comparison

| Question | Maven module / project | JPMS module |
| --- | --- | --- |
| Where is it defined? | Each project has a `pom.xml`; aggregator lists paths in `<modules>`. | `src/main/java/module-info.java`, compiled to `module-info.class`; or an automatic module derived from a JAR on the module path. |
| Identifier? | Typically `groupId:artifactId:version`. | Java module name such as `org.example.greeter`. |
| Who processes it? | Maven model builder, dependency resolver, and reactor. | `javac`, `java`, JPMS resolver, and the Java module system. |
| Relationship mechanism? | `<dependencies>` with coordinates/scope/version; reactor sorts builds from this graph. | `requires`, `requires transitive`, `requires static`; module readability. |
| API sharing? | JAR/classes published by the project; does not control JPMS package visibility itself. | `exports package.name` (public access), `opens` for deep reflection, `uses`/`provides` for service binding. |
| Input configuration? | Maven dependency graph for compile/test/runtime. | `--module-path` and module graph, or `--class-path` for legacy mode. |
| Does one require the other? | No; Maven routinely builds Java 8 or non-modular Java 17 apps. | No; JPMS can be built with plain `javac`/`jar` or build tools other than Maven. |
| Automatically determines build order? | Reactor sorts by real project dependencies, plugin/build-extension relations, etc. | JPMS `requires` **does not teach the Maven reactor** Maven coordinates if the POM lacks `<dependency>`. |
| Launchable by Java module name? | Not merely by appearing in an aggregator. | Named modules can be launched via `java --module-path ... --module name/mainClass`. |
| Equivalent to a source package folder? | No; one Maven module often contains many Java packages. | Also no; one JPMS module can contain multiple packages and export only a subset. |

Name similarity in practice is purely a **convention**, not an automatic conversion. You can name the `artifactId` `greeter-lib` while naming the JPMS module `org.example.greeter`.

## 3. Maven multi-module: reactor, parent, and project dependencies

Typical Maven layout:

~~~text
root/
├── pom.xml                    # aggregator, contains <modules>
├── greeter-lib/
│   └── pom.xml                # separate Maven project
└── greeter-cli/
    └── pom.xml                # separate Maven project
~~~

Parent/aggregator snippet:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>greeter-lib</module>
    <module>greeter-cli</module>
</modules>
~~~

The `<module>greeter-lib</module>` element is a **relative path to the subproject**, not a JPMS name and not a Java import.

If `greeter-cli` uses classes from `greeter-lib`, `greeter-cli`'s POM must declare a project dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.training</groupId>
        <artifactId>greeter-lib</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

The Maven reactor uses this real dependency to build the library before the application. Having only `<modules>` without a dependency does **not put `greeter-lib` classes onto `greeter-cli`'s compiler classpath or module path** even though both belong to the same reactor.

**Parent and aggregator are also two distinct roles:**

- `<parent>` in a child POM enables **inheritance** of properties, plugin management, dependency management, etc.
- `<modules>` in an aggregator POM **groups multiple projects into one build**.
- One POM can serve as both parent and aggregator, yet the two concepts are not identical.
- `<dependencyManagement>` manages versions; it does not create a dependency edge between two projects and does not instruct the reactor to order builds from managed entries alone.

This holds independently of JPMS: a Maven project can contain many subprojects with no `module-info.java` at all.

## 4. JPMS module: `module-info.java` is Java's contract

An explicit named module typically has a descriptor:

~~~java
module org.example.greeter {
    exports org.example.greeter;
}
~~~

The file must sit at `src/main/java/module-info.java` of the modular project. After compilation, `module-info.class` resides in the output directory and modular JAR.

Core directives in `module-info.java`:

| Directive | Core meaning |
| --- | --- |
| `module name { ... }` | Declares the **named module's name**. |
| `requires other.module;` | Declaring module **reads** another named module. |
| `requires transitive other.module;` | Besides reading that module, lets modules reading you **transitively read** it too; useful when public APIs return types from it. |
| `requires static other.module;` | Module required at **compile time**, optional at runtime; suits intentional optional dependencies without changing Maven scopes. |
| `exports some.package;` | Allows other modules to access **public types** in that package under JPMS rules. |
| `exports some.package to a,b;` | **Qualified export** restricted to the named modules listed. |
| `opens some.package;` | Permits runtime **deep reflection** on the package; distinct from `exports`. |
| `opens some.package to framework.module;` | Scoped reflection access; common for frameworks and tests. |
| `uses service.Type;` | Declares consumption of a Java `ServiceLoader` service. |
| `provides service.Type with impl.Provider;` | Declares an implementation/provider for a service. |
| `open module name { ... }` | Opens all packages of the module for reflection; broad option—weigh encapsulation trade-offs. |

A Java `public class` **is not automatically accessible** to every named module. If the class belongs to an unexported package, external named modules cannot import it even when they have the JAR and `requires`.

**`java.base`** is implicitly read by every named module: you never write `requires java.base;` just to use `String`, `List`, or `System`. However, when using other JDK modules like `java.sql` or `java.net.http`, you normally must declare `requires java.sql;` or `requires java.net.http;`.

## 5. Classpath: Java's traditional lookup mechanism

The **classpath** is the set of directories and JARs searched by the Java launcher and compiler when running code in the **unnamed module**. Common flags:

~~~bash
javac --class-path "lib/a.jar:lib/b.jar" -d target/classes src/main/java/org/example/App.java
java --class-path "target/classes:lib/a.jar:lib/b.jar" org.example.App
~~~

This is an **illustrative Unix command pattern**, not a promise that `App` or those JARs exist at those paths. On Windows, the separator between classpath entries is `;` instead of `:`.

Equivalent forms:

- `-cp`, `-classpath`, and `--class-path` for the `java` launcher; `javac` supports corresponding options.
- Classpath directories are searched by package/class directory path.
- JARs and module descriptors placed on the **classpath** join the **unnamed module** of their classloader; `module-info.class` inside a JAR **does not turn it into a named module** when loaded from the classpath.
- The unnamed module reads all other modules broadly and is not restricted by its own `exports` rules the way explicit named modules are.
- Classpath does not resolve `requires`/module names; class availability and JAR conflicts depend on paths, classloaders, and search order.

Classpath remains fully supported in Java 17. **You do not need to convert every Java application to JPMS** merely because you use Maven or JDK 17.

Common runtime errors:

~~~text
java.lang.NoClassDefFoundError
java.lang.ClassNotFoundException
~~~

These occur when **the `java` command lacks required runtime JARs**, even though the Maven compiler had those dependencies at compile time. Declaring a Maven dependency does not make `java -cp target/classes ...` automatically load JARs from `~/.m2/repository`.

## 6. Module path: how the JVM resolves named modules

The **module path** is the set of locations (JARs or exploded directories) searched by the Java module system for **observable modules**. Flags:

~~~bash
java --module-path "libs/a.jar:libs/b.jar" --module com.example.app/com.example.app.Main
~~~

This illustrates Linux/macOS syntax. On Windows, use `;` to separate module path entries.

In this example, `--module com.example.app/com.example.app.Main` means:

- `com.example.app`: the JPMS module name chosen as the entry module.
- `com.example.app.Main`: the fully qualified class containing `public static void main(String[] args)`.

`-p` is the short form of `--module-path`, and `-m` is the short form of `--module`.

How the module path differs from classpath:

1. Java discovers observable modules on the module path.
2. The JVM/`javac` builds a **module graph** from root modules and `requires` edges.
3. For code in module A to use a public type in module B, **A must read B** and **B must export that package to A**.
4. Deep reflection additionally requires `opens` or matching JPMS configuration beyond readability and public access.
5. Not **every JAR placed on the module path** is automatically added to the runtime graph; inclusion depends on root modules, `requires`, `--add-modules`, and resolution rules.
6. A Maven dependency existing in your repository is not enough for `java -m`: the runtime launch command must supply the proper module path or use packaging/a launcher that constructs it.

**The module path is not "classpath by another name."** It enforces stricter checks on dependencies, readability, exports, duplicate module names, and split packages.

## 7. Two independent graphs that must remain consistent

A modular Maven Java project maintains two parallel graphs:

~~~text
MAVEN GRAPH
  org.example.training:greeter-cli:1.0.0
        |
        +-- org.example.training:greeter-lib:1.0.0
              |
              +-- (other dependencies if any)

JPMS GRAPH
  module org.example.cli
        |
        +-- requires org.example.greeter
              |
              +-- java.base (implicit)
~~~

Mapping in the example:

| Component | Maven coordinates | JPMS name |
| --- | --- | --- |
| Library | `org.example.training:greeter-lib:1.0.0` | `org.example.greeter` |
| Application | `org.example.training:greeter-cli:1.0.0` | `org.example.cli` |
| Parent aggregator | `org.example.training:jpms-parent:1.0.0` | **No JPMS module** when it is solely a parent POM with no Java module descriptor. |

For the app to use `Greeter`:

- **Maven must know about the library** via a child POM `<dependency>` to resolve the artifact for compiler/build.
- **JPMS must know the readability edge** via `requires org.example.greeter;`.
- **The library must expose the package** via `exports org.example.greeter;`.
- **The runtime module path must contain/observe the library** so the JVM resolves the module at startup.

Omitting any link produces its own failure mode. Remember that Maven `<dependency>` and Java `requires` **never generate each other**.

## 8. Runnable example: Maven 3 multi-module + Java 17 JPMS

We will build **two Maven child projects**, each providing **one explicit named JPMS module**. The parent serves as both aggregator and shared parent.

Environment: **JDK 17+** and Maven 3.9.x. The example uses Maven Compiler Plugin `3.13.0` and Maven JAR Plugin `3.4.2`, pinned explicitly so behavior does not depend on arbitrary plugin versions. Maven Compiler Plugin 3.13.0 provides `useModulePath`: with release/target 9+ and `module-info.java`, it defaults to `true`, letting the compiler use the module path per plugin rules. We write this explicitly so it is easy to observe.

Complete directory tree:

~~~text
jpms-vs-maven/
├── pom.xml
├── greeter-lib/
│   ├── pom.xml
│   └── src/main/java/
│       ├── module-info.java
│       └── org/example/greeter/Greeter.java
└── greeter-cli/
    ├── pom.xml
    └── src/main/java/
        ├── module-info.java
        └── org/example/cli/Main.java
~~~

**Note:** `greeter-lib` and `greeter-cli` are **directory / Maven module names**; the JPMS module names live **inside the two `module-info.java` files**. This project uses no libraries outside the JDK for its Java code, isolating pure JPMS mechanics.

### 8.1. Parent POM: jpms-vs-maven/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>jpms-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>greeter-lib</module>
        <module>greeter-cli</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                    <configuration>
                        <release>17</release>
                        <useModulePath>true</useModulePath>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Because the parent's packaging is `pom`, it produces no Java module or `jpms-parent.jar`. This parent/aggregator:

- Lists **two Maven modules** via `<modules>`.
- Supplies a shared Java release and encoding.
- Pins plugin versions; `pluginManagement` applies when Compiler/JAR Plugins run in child `jar` lifecycles. `pluginManagement` itself does not execute goals in the parent.
- Contains **no `module-info.java`**; therefore it has **no** named JPMS module `jpms-parent`.

### 8.2. Library child POM: greeter-lib/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.training</groupId>
        <artifactId>jpms-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeter-lib</artifactId>
</project>
~~~

`groupId` and `version` are omitted because they are inherited from the parent. Default packaging is `jar`.

This file needs **no** `<dependencies>` because the library only uses the JDK. The project remains a Maven module listed by the aggregator and can build independently once the parent POM is resolvable.

### 8.3. Library JPMS descriptor: greeter-lib/src/main/java/module-info.java

~~~java
module org.example.greeter {
    exports org.example.greeter;
}
~~~

The name `org.example.greeter` **differs from `artifactId` `greeter-lib`**. Later `java -m` commands and `requires` directives use the **JPMS name**, not the `artifactId`.

`exports org.example.greeter` lets **other named modules** read the public package when they declare `requires org.example.greeter;`. Removing `exports` leaves the class `public` in Java yet blocks access by external modules via the module path.

### 8.4. Library source: greeter-lib/src/main/java/org/example/greeter/Greeter.java

~~~java
package org.example.greeter;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        String cleaned = (name == null || name.isBlank())
                ? "guest"
                : name.strip();
        return "Hello, " + cleaned + "!";
    }
}
~~~

Valid Java 17 code:

- `String.isBlank()` checks for whitespace-only strings.
- `String.strip()` trims leading/trailing whitespace.
- `greet(" JPMS ")` returns `Hello, JPMS!`.
- `greet("   ")` returns `Hello, guest!`.

Both package and file path match. `Greeter` is `public` and sits in an **exported** package, so `org.example.cli` can call it.

### 8.5. CLI child POM: greeter-cli/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.training</groupId>
        <artifactId>jpms-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeter-cli</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.example.training</groupId>
            <artifactId>greeter-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Here, `greeter-cli` declares a real Maven dependency on `greeter-lib`. Because both projects live in the reactor, Maven orders `greeter-lib` to build before `greeter-cli`. You do not need a separate `mvn install` when building the full reactor from the root.

`artifactId` remains `greeter-cli`, distinct from JPMS module name `org.example.cli`.

### 8.6. CLI JPMS descriptor: greeter-cli/src/main/java/module-info.java

~~~java
module org.example.cli {
    requires org.example.greeter;
}
~~~

`requires org.example.greeter` makes the CLI module **read the library's named module**. It **does not** locate Maven artifact `greeter-lib` on its own; finding the library comes from Maven dependency resolution and the module path.

CLI **does not need** `exports org.example.cli;` merely for the Java launcher to invoke CLI's own `Main`. Exports exist for **other** modules consuming a package's public API. In this sample, CLI exposes no public API to other modules.

### 8.7. CLI source: greeter-cli/src/main/java/org/example/cli/Main.java

~~~java
package org.example.cli;

import org.example.greeter.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet(" JPMS "));
        System.out.println(Greeter.greet("   "));
        System.out.println("cli.module=" + Main.class.getModule().getName());
        System.out.println("lib.module=" + Greeter.class.getModule().getName());
    }
}
~~~

This code demonstrates both an **API call** and **JPMS runtime identity**:

- `Greeter` resides in module `org.example.greeter`.
- `Main` resides in module `org.example.cli` when launched via the module path as in Section 9.
- `Class.getModule().getName()` returns the module name when the class belongs to a named module, or `null` when it belongs to an unnamed module. Across the two launch modes, those module name lines change.

No unnecessary reflection, external dependencies, test providers, or `--add-opens` are used, keeping the example free of complex Surefire/JPMS test configuration.

## 9. Building and running via the module path: exact stdout

### 9.1. Build the entire Maven reactor

From `jpms-vs-maven/` containing the parent `pom.xml`, run:

~~~bash
mvn -B -ntp clean package
~~~

Maven processes parent, `greeter-lib`, and then `greeter-cli` in project dependency order. With JDK 17+, compatible Maven, and successful plugin resolution, the compiler produces `module-info.class` in each output directory.

Key outputs:

~~~text
greeter-lib/target/
├── classes/
│   ├── module-info.class
│   └── org/example/greeter/Greeter.class
└── greeter-lib-1.0.0.jar

greeter-cli/target/
├── classes/
│   ├── module-info.class
│   └── org/example/cli/Main.class
└── greeter-cli-1.0.0.jar
~~~

This tree is **abbreviated**; Maven also creates extra metadata, status outputs, and logs. Do not assume full `mvn` logs are fixed. Both JARs built by JAR Plugin will include module descriptors after a successful compile.

### 9.2. Run on Java 17 with named modules on Linux/macOS

From the project root directory right after building:

~~~bash
java --module-path "greeter-lib/target/greeter-lib-1.0.0.jar:greeter-cli/target/greeter-cli-1.0.0.jar" --module org.example.cli/org.example.cli.Main
~~~

**Exact stdout of the `java` command alone**, using the exact sample files:

~~~text
Hello, JPMS!
Hello, guest!
cli.module=org.example.cli
lib.module=org.example.greeter
~~~

In the command:

- `--module-path` supplies **both modular JARs**.
- `org.example.cli` is the CLI module name, not Maven `artifactId` `greeter-cli`.
- `org.example.cli.Main` is the class containing `main`.
- The CLI descriptor requires `org.example.greeter`; the library descriptor exports its package so CLI can import `Greeter`.

### 9.3. Running on Windows PowerShell/CMD

From the project root, the primary difference is the module path separator:

~~~powershell
java --module-path "greeter-lib\target\greeter-lib-1.0.0.jar;greeter-cli\target\greeter-cli-1.0.0.jar" --module org.example.cli/org.example.cli.Main
~~~

The Java output is expected to match **the exact same four stdout lines** from Section 9.2. The `;` on Windows separates path entries, not module names or Maven projects.

Short form:

~~~bash
java -p "greeter-lib/target/greeter-lib-1.0.0.jar:greeter-cli/target/greeter-cli-1.0.0.jar" -m org.example.cli/org.example.cli.Main
~~~

The short form above is for Unix; use only with the right shell and path separators.

## 10. Same two JARs, now run via classpath to compare

A very instructive test: **the exact same two packaged JARs** can be placed on the **classpath** instead of the module path. In this mode, `module-info.class` inside the JARs **does not put those classes into explicit named modules**; classes loaded by the application classloader from the classpath belong to the unnamed module.

On Linux/macOS:

~~~bash
java --class-path "greeter-lib/target/greeter-lib-1.0.0.jar:greeter-cli/target/greeter-cli-1.0.0.jar" org.example.cli.Main
~~~

With the exact sample code, stdout of the `java` command alone will be:

~~~text
Hello, JPMS!
Hello, guest!
cli.module=null
lib.module=null
~~~

**Why?** `Main.class.getModule().getName()` and `Greeter.class.getModule().getName()` return `null` when both classes reside in the unnamed module. The JVM runs in traditional classpath mode; the `requires`/`exports` constraints in both descriptors are not enforced as in module-path execution.

On Windows:

~~~powershell
java --class-path "greeter-lib\target\greeter-lib-1.0.0.jar;greeter-cli\target\greeter-cli-1.0.0.jar" org.example.cli.Main
~~~

Output also prints four lines, with `cli.module=null` and `lib.module=null`.

**Core comparison:**

| Launch mode | How main is specified | `Module.getName()` | Are JPMS descriptors used to build a named module graph? |
| --- | --- | --- | --- |
| `java -p ... -m org.example.cli/org.example.cli.Main` | JPMS module name + main class | `org.example.cli` / `org.example.greeter` | Yes |
| `java -cp ... org.example.cli.Main` | Fully qualified main class | `null` / `null` | No; classpath classes reside in the unnamed module |

This proves that **neither the Maven `artifactId` nor the presence of `module-info.class` in a JAR determines runtime mode by itself**. **How the JVM loads the artifact** determines whether a JAR behaves as a named module or legacy classpath code.

## 11. Verifying that a JAR actually contains a module descriptor

The JDK provides the `jar` command:

~~~bash
jar --describe-module --file greeter-lib/target/greeter-lib-1.0.0.jar
jar --describe-module --file greeter-cli/target/greeter-cli-1.0.0.jar
~~~

This does not execute the program. In the descriptions:

- Library shows module name `org.example.greeter` and `exports org.example.greeter`.
- CLI shows module name `org.example.cli` and `requires org.example.greeter`.
- `java.base` may appear as a `mandated` requirement because every module reads the base module.
- Exact output formatting/ordering varies across JDK versions, so **do not hardcode an entire `jar --describe-module` stdout string**.

Quick file listing inside the JAR:

~~~bash
jar --list --file greeter-lib/target/greeter-lib-1.0.0.jar
~~~

The listing must include `module-info.class` alongside `org/example/greeter/Greeter.class` when the sample build succeeds.

Use `jdeps` when analyzing real dependencies at the bytecode/module-graph level:

~~~bash
jdeps --module-path "greeter-lib/target/greeter-lib-1.0.0.jar" --describe-module greeter-cli/target/greeter-cli-1.0.0.jar
~~~

**The `jdeps` command above is only suggestive**: verify current flags with `jdeps --help` on your JDK because dependency analysis options and module description options do not always behave identically to `jar --describe-module`. In our lab workflow, the two `jar --describe-module` commands above already suffice to verify module descriptors without depending on `jdeps` flags.

## 12. Maven project dependency and JPMS `requires`: both are needed

There are four critical cases when CLI wants to use `Greeter`:

| CLI POM has `greeter-lib` dependency? | CLI `module-info.java` has `requires org.example.greeter;`? | Consequence when compiling with JPMS |
| --- | --- | --- |
| Yes | Yes | On the right track; still requires library package export and valid module path. |
| **No** | Yes | Maven does not fetch/build the library as a Maven dependency; compiler reports `module not found: org.example.greeter`. |
| Yes | **No** | JAR is resolved, yet CLI **does not read** JPMS module Greeter; compiler reports package not visible. |
| No | No | Neither artifact nor JPMS readability exists; import is invalid unless architecture/config changes. |

### Error experiment 1: remove Maven dependency, keep `requires`

In `greeter-cli/pom.xml`, remove the Greeter `<dependency>` while keeping:

~~~java
module org.example.cli {
    requires org.example.greeter;
}
~~~

The compiler cannot guess that `org.example.greeter` comes from Maven coordinates `org.example.training:greeter-lib:1.0.0`. Even when the parent has `<module>greeter-lib</module>`, there is no guarantee the library enters CLI's compile module path. Maven needs an explicit **dependency declaration**.

### Error experiment 2: keep Maven dependency, remove `requires`

In `greeter-cli/src/main/java/module-info.java`, remove `requires org.example.greeter;`:

~~~java
module org.example.cli {
}
~~~

When compiling via the JPMS module path, the compiler refuses to grant CLI access to Greeter's package if CLI does not read Greeter. Maven resolving the JAR **does not substitute for JPMS readability**.

### Error experiment 3: keep `requires`, remove `exports`

In the library descriptor, change it to:

~~~java
module org.example.greeter {
}
~~~

Even though CLI requires the library and Maven resolves the artifact, package `org.example.greeter` **is not exported**, so CLI code cannot access `Greeter` as a public API from another named module.

**Note:** All three are **intentional breaking edits** to learn how to read errors. Do not keep them in the final runnable project. Exact compiler diagnostics vary by JDK/plugin version; focus on "module not read" and "package not exported" rather than memorizing exact punctuation.

## 13. Maven Compiler Plugin and `useModulePath`

Maven Compiler Plugin receives project compile dependencies from Maven and forwards them to the compiler. In Maven Compiler Plugin `3.13.0`, there is a parameter:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <useModulePath>true</useModulePath>
    </configuration>
</plugin>
~~~

This is a **plugin config snippet**; in the sample POM, it already lives inside parent `pluginManagement`. Version 3.13.0 `compiler:compile` documentation states `useModulePath=true` (default): when release/target is 9+ and `module-info.java` or `module-info.class` exists, the plugin uses the module path.

- `<release>17</release>` sets the equivalent of `javac --release 17` for language and JDK APIs. It **does not install JDK 17** or change the JDK running Maven; check `mvn --version`/toolchains.
- `useModulePath=true` is a **compile plugin setting**, not Maven CLI converting every dependency into a JPMS module.
- For projects without module descriptors, compilation uses the project classpath like a standard non-modular app.
- For modular projects, `javac` additionally checks `requires`, `exports`, module names, and split packages.
- `useModulePath=false` forces classpath compilation, which is rarely the right fix for JPMS errors. If `module-info.java` remains in sources, disabling the module path can prevent the compiler from finding named modules or yield an invalid setup. Never use it to "bypass modularity" without understanding the consequences.
- Maven 4 and Compiler Plugin 4.x introduce significant modeling/dependency-type changes; this lesson uses **Maven 3 + Compiler Plugin 3.13.0** for concrete examples rather than mixing plugin generations.

Check the actual JDK Maven uses:

~~~bash
mvn --version
java --version
javac --version
~~~

Check `JAVA_HOME`/Maven toolchains if Maven and the terminal run different JDKs.

## 14. Testing with Surefire when `module-info.java` is present

If a project has `src/test/java` and uses Maven Surefire Plugin, distinguish the **test compiler classpath/module path** from **Surefire's test execution runtime**.

Surefire provides `useModulePath`: with JDK 9+ and `module-info.java`, it defaults to `true` in supporting Surefire versions; `false` forces classpath mode for test execution. Illustrative config:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <useModulePath>true</useModulePath>
    </configuration>
</plugin>
~~~

This **plugin is not required** in the current sample project because the sample has no test sources. If you add JUnit 5 or Mockito:

1. The module with tests must declare JUnit or the framework in **test-scoped project dependencies**.
2. The test compiler must see test APIs.
3. The test runtime requires module accessibility, potentially using module patching, opening packages to the framework, or corresponding flags.
4. Deep reflection on test classes/private members may require `opens` or `--add-opens` per framework/runtime.
5. Determine whether tests reside inside the **same JPMS module**, a dedicated test JPMS module, or on the classpath. All three have different setups.
6. `useModulePath=false` in Surefire only changes how the plugin constructs the test runtime; it does not alter compile-phase module descriptors.
7. Depending on plugin/JDK versions, Surefire may automatically add `--patch-module` or test classpath adjustments; consult the matching plugin version docs rather than blindly adding `--add-opens`.

Because modular testing introduces its own nuances, **the main project in Sections 8–10 intentionally omits JUnit/test modules**; building with `clean package` requires no test runtime or JPMS reflection setup. That choice keeps the runnable example and stdout straightforward, not because Maven lacks JPMS testing support.

## 15. Explicit, automatic, and unnamed modules: three cases to distinguish

### 15.1. Explicit named module

Has `module-info.class` declaring name and `requires`/`exports`; placed on the module path, it joins the JPMS graph per its descriptor.

Example: `greeter-lib-1.0.0.jar` in this lesson, carrying `module-info.class` at the JAR root. `java -p ... -m ...` executes with JPMS semantics.

### 15.2. Automatic named module

A **JAR without `module-info.class`** placed on the **module path** becomes an **automatic named module**:

- If the manifest defines `Automatic-Module-Name`, the JVM uses that name.
- Otherwise, the JVM derives a name from the filename via module naming rules.
- Automatic modules export/open all packages and read broadly to aid legacy migration.
- Filename-derived names can shift when artifact names, versions, or packaging conventions change, so **never guess** the name.
- Run `jar --describe-module --file legacy-library.jar` to inspect the recognized name; without a descriptor, the tool flags it as an automatic module.

Maven coordinates **are not guaranteed to equal automatic module names**. `groupId:artifactId` and JPMS automatic names are separate concepts.

### 15.3. Unnamed module

Code loaded from the **classpath** belongs to its classloader's unnamed module, having no JPMS name; `Class.getModule().getName()` returns `null`. In the example, the same `Greeter` and `Main` appear as unnamed when run via `java -cp ...`.

**An explicit named module cannot simply write `requires unnamed;`** because the unnamed module has no name to reference in `module-info.java`. This is a frequent hurdle when migrating projects using many legacy JARs to JPMS; check whether dependencies can move to the module path as automatic modules or if packaging must change. Escape hatches like `--add-reads` exist, yet should be used sparingly.

## 16. `exports`, `opens`, and strong encapsulation

Two easily confused directives:

~~~java
module org.example.greeter {
    exports org.example.greeter;
}
~~~

`exports` allows external modules to use **public types** in the package (given readability). It does not grant deep reflection into private members by default.

In applications using reflection frameworks (serialization, dependency injection, ORM, test engines), you may need:

~~~java
module org.example.greeter {
    exports org.example.greeter;
    opens org.example.greeter to some.framework.module;
}
~~~

**This is an illustrative snippet, not a descriptor from the runnable example.** `some.framework.module` is purely hypothetical; substitute the framework's **real module name** when applying. Do not copy verbatim into the sample project.

Differences:

- `exports`: grants compile-time and runtime access to public APIs under JPMS.
- `opens`: grants deep reflective access at runtime (scoped to target modules if `to` is specified).
- `open module`: opens all packages in the module for reflection; can be overly permissive.
- `--add-exports` and `--add-opens` on CLI: migration/legacy-framework escape hatches for runtime or compiler, not default architectural solutions.
- `public` is still required for a Java public API, yet **`public` cannot bypass an unexported JPMS package**.

Never add `--add-opens ALL-UNNAMED` indiscriminately in production. When hitting `InaccessibleObjectException` or `IllegalAccessException`, identify the exact source module, package, classloader, and target before granting temporary access.

## 17. Common errors and how to tell them apart

| Symptom | Where to check | Meaning |
| --- | --- | --- |
| `module not found: org.example.greeter` when compiling CLI | Maven dependency, module path, JPMS module name | Java cannot resolve the named module even though descriptor has `requires`. |
| `package org.example.greeter is not visible` | `requires` and `exports` | CLI does not read the library or library does not export the package, despite JAR presence. |
| `Cannot find symbol: Greeter` | Class/package import and project artifact | Source code, path, scope, or API mismatch; not necessarily JPMS. |
| Maven reactor builds app before library and fails | `greeter-cli/pom.xml` dependency | `<modules>` does not create project dependencies; add real project link. |
| `-pl :greeter-cli` build fails even though earlier root build passed | Reactor selection and artifact cache | Building alone may lack installed library; consider `-am`. |
| `java -m greeter-cli/...` cannot find module | Confused `artifactId` with JPMS name | Use `org.example.cli` from descriptor, not `greeter-cli`. |
| `java -p ... -m ...` reports Java cannot find module | Runtime module path | Supply modular JARs with right paths and names; verify artifacts exist. |
| `java -cp ...` prints `module=null` | Running in classpath mode | Code is in the unnamed module, not a Maven bug. |
| `NoClassDefFoundError` only at app runtime | Runtime path/JARs | Compile dependencies are not automatically loaded by the `java` launcher. |
| `FindException: Two versions of module ...` | Module path contains duplicate module name | Deduplicate modules and tighten resolution/packaging. |
| `LayerInstantiationException` or split package error | Two modules contain the same package | Eliminate split packages across named modules; redesign package/module boundaries. |
| Maven compile passes, yet Surefire tests fail reflection | Surefire JPMS mode, `opens`/patch-module | Test framework may need access beyond `exports`. |
| Legacy JAR dependency unrecognized by `module-info` | Automatic module name/manifest | Check `jar --describe-module` instead of guessing from Maven `artifactId`. |
| Java 17 build fails with older plugin | JDK / compiler plugin compatibility | Pin compatible plugin, check `mvn --version` and `release`. |
| Project has two Maven modules yet one JPMS module name | Duplicate descriptor names | Each named module must have a unique, consistent identity on the module path. |
| Setting `useModulePath=false` still fails `module-info` | Compiler module-aware behavior | Do not treat `false` as an off switch disabling JPMS constraints in source. |

**Systematic debugging order:** check which Maven POM/module lacks a dependency → verify `module-info.class` output → run `jar --describe-module` to inspect names/exports → check caller's `requires` → inspect `java --module-path`/`--class-path` → if testing, inspect Surefire JPMS settings → rerun a clean build. Never edit both POM and `module-info` randomly in the same pass or it becomes hard to isolate the root cause.

## 18. Maven CLI vs. Java CLI: non-equivalent options

Maven has project/reactor selection flags:

~~~bash
mvn -pl :greeter-cli -am clean package
mvn -pl :greeter-lib clean package
mvn -N validate
~~~

Meaning:

- `-pl`/`--projects` selects **Maven projects** by path or `:artifactId`.
- `-am`/`--also-make` includes upstream reactor project dependencies when needed.
- `-N`/`--non-recursive` operates only on the Maven project in the current directory without descending into the reactor.

These flags **never toggle JPMS exports**, add `requires`, or replace `--module-path`. For instance, `mvn -pl :greeter-cli -am clean package` builds CLI and its library using the **Maven dependency graph**, whereas `java -m org.example.cli/...` launches a **JPMS named module**.

Java has different flags:

~~~bash
java --module-path "greeter-lib/target/greeter-lib-1.0.0.jar:greeter-cli/target/greeter-cli-1.0.0.jar" --module org.example.cli/org.example.cli.Main
java --class-path "greeter-lib/target/greeter-lib-1.0.0.jar:greeter-cli/target/greeter-cli-1.0.0.jar" org.example.cli.Main
~~~

These two `java` commands differ in **selecting module path vs. classpath**, unrelated to Maven project-selection flags.

In CI, a frequent mistake is running `mvn -pl :greeter-cli package` before the library is installed in the local repository, while an earlier root `mvn package` passed because both projects were in the reactor. Pass `-am` when Maven should build upstream reactor dependencies from source.

## 19. Maven dependency scopes do not replace JPMS `requires`

Maven scopes and JPMS `requires` serve different purposes:

| Maven dependency scope | Classpath/module path per project resolution | Watch out in `module-info` |
| --- | --- | --- |
| `compile` (default) | Library present for main compile and usually runtime. | If modular code uses APIs from that named module, `requires` and matching `exports` are needed. |
| `provided` | Visible at compile/test; expected from runtime environment. | `requires` can still cause the JVM to demand the module at startup; provider must be supplied. |
| `runtime` | Absent from main compile classpath; present at runtime. | Do not reference runtime-only APIs directly in main compiled code without a compile dependency. |
| `test` | Strictly for test compilation/execution. | JPMS tests follow dedicated rules; never put JUnit in main `module-info` if production code doesn't use it. |
| `import` | Strictly for BOM POMs inside `dependencyManagement`. | Has no meaning for JPMS `requires`. |

Several reasoning examples:

- CLI code has `requires org.example.greeter;` while POM lacks `greeter-lib` → **JPMS cannot download Maven coordinates**, compilation fails.
- CLI POM declares `greeter-lib` while descriptor lacks `requires` → **Java does not automatically read the named module** just because Maven fetched the JAR.
- POM has a `scope=runtime` dependency for a dynamically loaded JDBC driver → you do not necessarily add `requires driver.module;` to the main module descriptor, depending on service loading/provider design.
- JPMS `requires static something;` does not automatically turn a Maven dependency into `provided` scope; choose Maven scope independently per runtime deployment.
- A Maven transitive dependency may be resolved by Maven, yet JPMS readability and transitive exports must still be satisfied. Never assume "Maven pulled the JAR so Java can import every package."

Conclusion: **The POM controls supplying artifacts to the build**, while the JPMS descriptor controls **readability and API visibility**. Both configuration layers must stay aligned.

## 20. Designing module boundaries in large projects

Introducing JPMS to a multi-module project tightens API control while exposing legacy assumptions:

1. **Choose Maven module boundaries by artifact and build responsibility**, not solely by package name. One Maven project can hold many packages.
2. **Choose JPMS boundaries by API/exports and dependency graph**; often 1 Maven JAR project ↔ 1 named JPMS module is a manageable starting point, though not mandatory.
3. **Do not export every package** just to appease the compiler. Export public API packages and keep implementation/internal packages unexported.
4. **Eliminate split packages** across named modules. If two JARs share a package name, refactor or merge modules.
5. **Audit automatic modules** when consuming third-party JARs. Prefer libraries with a module descriptor or stable `Automatic-Module-Name`; never guess names from Maven `artifactId`.
6. **Consult plugin/JDK docs for reflection**, frameworks, and test engines; apply `opens ... to ...` deliberately.
7. **Avoid abusing `--add-exports`, `--add-opens`, `--add-reads`, `--patch-module`** in CI to mask broken modular design.
8. **Keep Maven dependencies explicit** for APIs/modules directly used; avoid leaning accidentally on transitive dependencies just so the compiler sees a class.
9. **Pin Maven, JDK, Compiler, and Surefire plugin versions** to prevent shifts in module-path auto-detection.
10. **Run the actual packaged app in the intended runtime mode**; passing on the module path while production launches on the classpath runs under different semantics.
11. **Inspect module graphs and classpaths per module**; a Maven reactor contains multiple projects rather than one global classpath.
12. **Use CI tests** across compilation, unit tests, integration tests, and real runtime image/container startup before committing fully to JPMS.

For complex framework-based apps, migration typically starts by **stabilizing the Maven dependency graph**, then modularizing JARs with minimal reflection, and finally tackling framework and test-runtime modules. You do not have to convert every Maven module into a JPMS module in a single refactor.

## 21. Self-check questions

1. **A parent `pom.xml` lists two `<module>`s; is the project already using JPMS?**  
   Not yet. Those are two Maven child projects; without `module-info.java` or automatic modules placed on the module path, there are no explicit JPMS modules.

2. **Must the names `greeter-lib` and `org.example.greeter` match?**  
   No. One is the Maven `artifactId`/directory, and the other is the JPMS module name declared in the module descriptor.

3. **CLI's POM already depends on `greeter-lib`; does it still need `requires org.example.greeter;`?**  
   Yes, if CLI is an explicit JPMS module using the library's public API over the module path. A POM dependency does not establish JPMS readability.

4. **The library already has `exports org.example.greeter`; does CLI still need `requires`?**  
   Yes. Exporting a package does not make every named module automatically read the library.

5. **If a JAR contains `module-info.class` yet runs via `java -cp`, what does `Greeter.class.getModule().getName()` return?**  
   `null` for a JAR on the application classpath, because the class resides in the unnamed module rather than a named module from the descriptor.

6. **What changes when switching from `java -cp` to `java -p ... -m ...`?**  
   The JVM builds a named module graph, enforces `requires` and `exports`, and module names appear in runtime identity.

7. **Does `requires transitive` replace Maven transitive dependencies?**  
   No. It is a JPMS transitive readability rule, not Maven resolving artifact coordinates automatically.

8. **Does `<maven.compiler.release>17</maven.compiler.release>` automatically provision JDK 17 on the machine?**  
   No. The machine/build toolchain must provide a compatible compiler/JDK.

9. **Does `mvn -pl :greeter-cli -am` select JPMS module `org.example.cli`?**  
   No. It selects Maven projects and Maven dependencies to build inside the reactor.

10. **Can a named module simply write `requires unnamed;` to consume a JAR on the classpath?**  
    No. The unnamed module has no JPMS name to reference in `requires`; you need a migration/module-path/automatic-module strategy or an explicit escape hatch.

11. **Does Maven Compiler Plugin `useModulePath=false` delete `module-info.java` from source?**  
    No. It changes how the plugin passes paths to the compiler; it does not rewrite Java source or strip JPMS declarations.

12. **Why can tests fail with reflection errors even when sources compiled cleanly?**  
    Because the test runtime may require `opens`, module patching, or specific JPMS flags; `exports` only exposes public APIs and does not permit deep reflection by default.

## 22. Official references

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — Maven reactor, `<modules>`, sort order, `-pl`, and `-am`.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — parent, aggregation, dependencies, and plugin management.
- [Apache Maven Compiler Plugin 3.13.0 — compiler:compile](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html) — `useModulePath`, compile scope, Java release.
- [Apache Maven Compiler Plugin — Older projects with module-info](https://maven.apache.org/plugins/maven-compiler-plugin/examples/module-info.html) — `module-info` and compiling for older Java versions.
- [Apache Maven Surefire Plugin — JPMS in Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/jpms.html) — modular tests with Java 9+.
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html) — `useModulePath` and test execution.
- [Oracle Java SE 17 — java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html) — `--module-path`, `--class-path`, `-m`.
- [Oracle Java SE 17 — javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html) — compiling with classpath/module path.
- [Oracle Java SE 17 — jar Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html) — `--describe-module` and `--list`.
- [dev.java — Automatic Modules](https://dev.java/learn/organizing/modules/automatic-module/) — automatic module names, legacy migration, and unnamed module.
- [Java Language Specification, Java SE 17, Chapter 7](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html) — module declarations, `requires`, and `exports`.

**Summary:** Maven modules are **build/artifact units** managed by `pom.xml` and the reactor; JPMS modules are **Java readability/encapsulation units** managed by `module-info.java` and the JVM/`javac`. Classpath places code in the **unnamed module**; module path lets **named modules** form a graph governed by `requires` and `exports`. A Maven project may or may not use JPMS; when both are used, **Maven dependencies and JPMS `requires` must be configured consistently**. Use the Java 17 example, inspect `jar --describe-module`, and compare `java -p -m` with `java -cp` to observe the real behavioral difference.
