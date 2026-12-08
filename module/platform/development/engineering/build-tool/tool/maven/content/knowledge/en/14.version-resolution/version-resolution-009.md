# Diagnosing NoSuchMethodError or NoClassDefFoundError Caused by Maven Dependency Mismatches

## 1. The Problem: Build Succeeds, Yet the JVM Still Fails

A common scenario in Java projects using Maven:

- `mvn clean package` or `mvn verify` reports **BUILD SUCCESS**.
- Tests pass on the developer's machine, yet the application fails on the server or after packaging.
- Stack traces show `java.lang.NoSuchMethodError` or `java.lang.NoClassDefFoundError`.
- Multiple modules/libraries request **different versions of the same artifact**.

Both errors usually involve **binary linkage**: compiled bytecode contains a reference to a class/method, yet when the JVM runs, it loads a set of classes that does not satisfy that reference. Maven helps select and download dependencies, but what Maven resolves **does not guarantee** that the classpath used by the JVM in the actual runtime environment is identical.

The questions to answer are not just "is the dependency declared in the POM?" but:

1. **Which API was the bytecode compiled against?**
2. **Which version did Maven select in the effective dependency graph?**
3. **Which JAR/path did the JVM actually load the class from when failing?**
4. **Is the missing class/method actually present inside the loaded JAR?**

This lesson guides diagnosis across those four layers and provides a **reproducible Java 17 example** triggering both errors by running a program against the wrong old API version.

## 2. Distinguishing the Two Errors Before Editing the POM

| Criterion | `NoSuchMethodError` | `NoClassDefFoundError` |
| --- | --- | --- |
| What the JVM cannot find | A method with matching name and **descriptor** on a resolved class | The definition of a class required by bytecode or a classloader |
| Inheritance hierarchy | `NoSuchMethodError → IncompatibleClassChangeError → LinkageError` | `NoClassDefFoundError → LinkageError` |
| Typical scenario | Compiled against library v2 having `greet(String)`, runtime uses v1 lacking that method | Compiled against v2 having `Feature`, runtime only has v1 lacking `Feature.class` |
| When can the error appear? | When linking/executing an incompatible method invocation | When the JVM needs to load or use the class, or after a class initialization failure |
| What to check first | Which class owns the method? Which signature does bytecode expect? Which runtime JAR holds that class? | Missing class name, classloader, artifact providing the class, classpath, and root cause |
| Guaranteed to be Maven picking the wrong version? | No; could also be binary API changes, packaging, or a different runtime loader | No; could also be a missing JAR on classpath, class initialization error, or deploy/container bug |

Both types are **`Error`s** under `LinkageError`, not ordinary business exceptions, so you should never "handle" them with `catch` and keep running. The right fix is making the bytecode/classpath compatible and shipping the right artifacts.

### 2.1. Characteristic Signature of NoSuchMethodError

On Java 17, the message typically looks like:

~~~text
Exception in thread "main" java.lang.NoSuchMethodError:
  'java.lang.String demo.api.Greeter.greet(java.lang.String)'
    at demo.client.MethodDemo.main(MethodDemo.java:...)
~~~

This is an **illustrative excerpt**; line numbers and formatting depend on the JDK and source code. The JVM found `demo.api.Greeter`, yet could not find a method **with the exact bytecode-level signature** the client calls.

Look closely at:

- **Class owning the method**: `demo.api.Greeter`.
- **Method name**: `greet`.
- **Parameter type(s)**: `java.lang.String`.
- **Return type**: `java.lang.String`.
- **Call site**: `demo.client.MethodDemo.main`.

Merely seeing a method "with the same name" in source code is not enough. A JVM descriptor also distinguishes parameter lists and return type; static vs. instance, visibility, and class kind impose additional linkage rules. For instance, `greet()` **cannot substitute for** `greet(String)` simply because they share the same name.

### 2.2. Characteristic Signature of NoClassDefFoundError

Example:

~~~text
Exception in thread "main" java.lang.NoClassDefFoundError: demo/api/Feature
    at demo.client.ClassDemo.main(ClassDemo.java:...)
Caused by: java.lang.ClassNotFoundException: demo.api.Feature
    ...
~~~

In this case, `Feature` existed when the client was compiled, yet the runtime classpath does not supply the definition the JVM needs. `ClassNotFoundException` in the `Caused by` chain usually indicates the classloader tried loading the class and failed.

**Caution:** `NoClassDefFoundError: Could not initialize class ...` can appear **after a static initializer failed** (`ExceptionInInitializerError`). In that case, the class may **actually be present in the JAR**; the problem is that class initialization failed. Read **the first failure and the full `Caused by` chain**, rather than assuming every `NoClassDefFoundError` means a missing dependency.

### 2.3. How Does It Differ from ClassNotFoundException?

- `ClassNotFoundException` is a checked exception, typically thrown by APIs explicitly loading a class by name, such as `Class.forName("...")` or `ClassLoader.loadClass`.
- `NoClassDefFoundError` is a `LinkageError` thrown when the JVM cannot find or use a class definition required by bytecode, or when that class previously failed initialization.
- A `NoClassDefFoundError` caused by a missing class may carry **`ClassNotFoundException` as its cause**; the two names are not synonymous.

Never use `-DskipTests` or merely wipe the Maven cache as a "fix" for these two errors without checking bytecode and classpaths.

## 3. Why Can Maven Select a Different Version Than Expected?

Maven reads dependency POMs and builds a graph of **transitive dependencies**. For example:

~~~text
my-app
├── legacy-adapter:1.0.0
│   └── demo.linkage:linkage-api:1.0.0
└── modern-client:1.0.0
    └── demo.linkage:linkage-api:2.0.0
~~~

Two branches request **the same groupId/artifactId with different versions**. Maven must settle on one version for a single conflict identity in normal dependency resolution.

Maven's **dependency mediation** mechanism:

1. **Nearest definition wins**: the version on a shorter path from the current project is generally selected.
2. If two paths are at **equal depth**, the path declared first in dependency order usually wins.
3. Declaring a direct dependency in the project lets you control the version more explicitly.
4. `<dependencyManagement>` in the effective POM can manage versions of eligible transitive dependencies and takes precedence over mediation where applicable.
5. Scopes, optional flags, exclusions, profiles, and BOMs also change **which dependency paths participate** in the graph.

In the equal-depth two-branch example above, the order of `legacy-adapter` and `modern-client` can decide the selected version if no other management or declaration applies. The result is **not always the highest version**.

### Why Can the Build Still Succeed?

Suppose `modern-client` was built and published **earlier** using API 2.0. Application `my-app` calls only a method in `modern-client`, so `my-app`'s own source code **does not directly reference** the new method of API 2.0. Maven picks API 1.0 because of the dependency tree. Compilation of `my-app` does not notice that a method required inside `modern-client`'s bytecode does not exist in API 1.0. Only when execution reaches that branch does the JVM throw `NoSuchMethodError`.

Similarly, a `Feature` class present only in API 2.0 can go missing at runtime because API 1.0 was selected.

**A second, very important cause:** Maven may have **already** selected API 2.0 during the build, yet packaging/deployment or a server classloader puts API 1.0 onto the runtime classpath. In that case the build's dependency tree is **correct**, while the actual runtime classpath is **wrong**.

Therefore, do not stop at a single `mvn dependency:tree` result; when necessary, verify **the actual JAR loaded by the JVM**.

## 4. Reproducible Java 17 Example — Three Independent Maven Projects

We will create:

- `api-v1`: publishes artifact `demo.linkage:linkage-api:1.0.0`, having class `Greeter` **without** `greet(String)` or `Feature`.
- `api-v2`: publishes artifact `demo.linkage:linkage-api:2.0.0`, adding `greet(String)` and class `Feature`.
- `client`: compiles against `linkage-api:2.0.0`, with two separate programs using the two new APIs.

Then we **intentionally swap the runtime classpath to the v1 JAR**, without modifying client code, to observe the corresponding errors.

Directory layout:

~~~text
linkage-lab/
├── api-v1/
│   ├── pom.xml
│   └── src/main/java/demo/api/Greeter.java
├── api-v2/
│   ├── pom.xml
│   └── src/main/java/demo/api/
│       ├── Greeter.java
│       └── Feature.java
└── client/
    ├── pom.xml
    └── src/main/java/demo/client/
        ├── MethodDemo.java
        └── ClassDemo.java
~~~

**There is no parent POM at the root directory in this example.** Each `pom.xml` is an independent Maven project. They are built sequentially using `mvn -f ...` from `linkage-lab/`, avoiding confusion with a Maven Reactor containing two modules with the same artifactId and different versions.

### 4.1. Project api-v1 — Complete POM

Create `api-v1/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.linkage</groupId>
    <artifactId>linkage-api</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Create `api-v1/src/main/java/demo/api/Greeter.java`:

~~~java
package demo.api;

public final class Greeter {
    private Greeter() {
    }

    public static String greet() {
        return "Hello from v1";
    }
}
~~~

API 1.0 only has `greet()`. It **does not** define `greet(String)`. This is the difference we will use to reproduce `NoSuchMethodError`.

### 4.2. Project api-v2 — Complete POM

Create `api-v2/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.linkage</groupId>
    <artifactId>linkage-api</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Create `api-v2/src/main/java/demo/api/Greeter.java`:

~~~java
package demo.api;

public final class Greeter {
    private Greeter() {
    }

    public static String greet() {
        return "Hello from v1";
    }

    public static String greet(String name) {
        return "Hello " + name;
    }
}
~~~

API v2 keeps `greet()` and **adds** the `greet(String)` overload. This change is generally backward-compatible for clients using only `greet()`, yet **a client compiled against v2 that uses the new overload** will not run with v1.

Create `api-v2/src/main/java/demo/api/Feature.java`:

~~~java
package demo.api;

public final class Feature {
    private Feature() {
    }

    public static String status() {
        return "Feature ready";
    }
}
~~~

Class `demo.api.Feature` exists only in the v2 JAR. When client is compiled with v2 while runtime uses v1, this class will not be found.

### 4.3. Project client — Complete POM

Create `client/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.linkage</groupId>
    <artifactId>linkage-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>demo.linkage</groupId>
            <artifactId>linkage-api</artifactId>
            <version>2.0.0</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Note:** `client` declares only API 2.0, not API 1.0. Building client with Maven resolves 2.0.0 from the local/remote repository. Our **deliberately swapping the runtime JAR to 1.0.0** in a later step is an out-of-Maven test to demonstrate what happens when the runtime classpath differs from the compile classpath.

Create `client/src/main/java/demo/client/MethodDemo.java`:

~~~java
package demo.client;

import demo.api.Greeter;

public final class MethodDemo {
    private MethodDemo() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("Maven"));
    }
}
~~~

Create `client/src/main/java/demo/client/ClassDemo.java`:

~~~java
package demo.client;

import demo.api.Feature;

public final class ClassDemo {
    private ClassDemo() {
    }

    public static void main(String[] args) {
        System.out.println(Feature.status());
    }
}
~~~

The two main classes are **kept separate** so each test checks a single error without depending on how the JVM resolves other classes first. Both are valid Java 17 programs when compiled against API v2.

## 5. Build All Three Projects in the Right Order

Stand in `linkage-lab/`; the machine needs Maven and **JDK 17+**.

Run:

~~~bash
mvn -B -ntp -f api-v1/pom.xml clean package
mvn -B -ntp -f api-v2/pom.xml clean install
mvn -B -ntp -f client/pom.xml clean package
~~~

Meaning of each command:

1. Build **API v1**, creating `api-v1/target/linkage-api-1.0.0.jar`. **There is no need to install v1** to demonstrate the error.
2. Build **API v2** and `install` it into the Maven local repository so `client` resolves the exact version it declares.
3. Build **client** against API v2, producing bytecode referencing `Greeter.greet(String)` and `Feature.status()`.

If all three succeed, Maven prints `BUILD SUCCESS` for each build. `mvn package` **does not automatically run** `main` of the two client classes. We will run Java manually next.

Even though they share `groupId`/`artifactId`, v1 and v2 have **different versions**, so they are two distinct artifacts stored by Maven at different coordinates/versions. `client` requests only API v2; `api-v1` can exist on disk without Maven adding it to client's compile classpath.

The Maven Compiler Plugin versions are simply pinned for the example, not implied to be the latest release.

## 6. Run with API 2.0: Both Programs Succeed

### 6.1. Linux/macOS/Bash

In `linkage-lab/`, the classpath separator is **`:`**:

~~~bash
java -cp "client/target/classes:api-v2/target/linkage-api-2.0.0.jar" demo.client.MethodDemo
java -cp "client/target/classes:api-v2/target/linkage-api-2.0.0.jar" demo.client.ClassDemo
~~~

Stdout of the first command:

~~~text
Hello Maven
~~~

Stdout of the second command:

~~~text
Feature ready
~~~

### 6.2. Windows PowerShell or CMD

On Windows, the classpath separator is **`;`**, while forward slashes `/` in the example paths are still accepted by Java:

~~~powershell
java -cp "client/target/classes;api-v2/target/linkage-api-2.0.0.jar" demo.client.MethodDemo
java -cp "client/target/classes;api-v2/target/linkage-api-2.0.0.jar" demo.client.ClassDemo
~~~

Both commands produce the same program output as on Linux/macOS.

Conclusion from the valid run: the client code compiled cleanly and runs **when API 2.0 is actually on the runtime classpath**. This is the baseline to compare against the intentionally failing runs.

## 7. Run with the Wrong Version: Reproducing NoSuchMethodError

Keep `client/target/classes` unchanged, and **only replace API 2.0 with API 1.0** on the classpath.

Linux/macOS:

~~~bash
java -cp "client/target/classes:api-v1/target/linkage-api-1.0.0.jar" demo.client.MethodDemo
~~~

Windows:

~~~powershell
java -cp "client/target/classes;api-v1/target/linkage-api-1.0.0.jar" demo.client.MethodDemo
~~~

Expect the JVM to report something close to:

~~~text
Exception in thread "main" java.lang.NoSuchMethodError:
  'java.lang.String demo.api.Greeter.greet(java.lang.String)'
    at demo.client.MethodDemo.main(MethodDemo.java:...)
~~~

Do not expect fixed line numbers; stack traces depend on compilation and JVM version. **There is no `Hello Maven` stdout** because the JVM fails while linking the call before `System.out.println` can print anything.

Step-by-step cause:

1. During compilation, `MethodDemo.class` was generated against API v2, so its bytecode contains an invocation of `Greeter.greet(String)`.
2. At runtime, the JVM locates and loads `demo.api.Greeter` **from API v1**.
3. The v1 class exists, yet it only has `greet()`, lacking the `String` overload.
4. The JVM fails to link the symbolic reference to the expected method and throws `NoSuchMethodError`.

This is **not** a Java syntax error or a Java compiler bug. Client bytecode is valid against v2; the runtime environment fails the binary contract required by that bytecode.

**Correct fix in the example:** restore API v2 on the runtime classpath or rebuild the client so the APIs used are compatible with the supported runtime version. Do not tweak `maven.compiler.release` to fix a mismatch between two JARs.

## 8. Run with the Wrong Version: Reproducing NoClassDefFoundError

Continue using API v1 at runtime, but run the second program.

Linux/macOS:

~~~bash
java -cp "client/target/classes:api-v1/target/linkage-api-1.0.0.jar" demo.client.ClassDemo
~~~

Windows:

~~~powershell
java -cp "client/target/classes;api-v1/target/linkage-api-1.0.0.jar" demo.client.ClassDemo
~~~

Expect a trace close to:

~~~text
Exception in thread "main" java.lang.NoClassDefFoundError: demo/api/Feature
    at demo.client.ClassDemo.main(ClassDemo.java:...)
Caused by: java.lang.ClassNotFoundException: demo.api.Feature
    ...
~~~

Why?

1. `ClassDemo.class` was compiled while `demo.api.Feature` existed in API v2.
2. The runtime API v1 JAR **does not contain** `demo/api/Feature.class`.
3. When the JVM needs to define that class to invoke `status()`, it cannot find it and throws `NoClassDefFoundError`.
4. Switching the classpath back to API v2 provides `Feature.class` and prints `Feature ready`.

Note that the message `demo/api/Feature` uses `/` slashes because it is the JVM internal name, whereas Java source uses dots `demo.api.Feature`. When searching inside a JAR, look for the entry `demo/api/Feature.class`.

These two tests demonstrate a critical distinction:

- **NoSuchMethodError:** the class is present, the method signature is not.
- **NoClassDefFoundError:** the required class is absent from the runtime classpath (in this example).

## 9. Using javap to Compare Actual Signatures in Both JARs

When facing `NoSuchMethodError`, the method name in the stack trace is a clue, yet you must inspect the **bytecode descriptor**.

Use JDK 17's `javap` tool:

~~~bash
javap -classpath api-v1/target/linkage-api-1.0.0.jar -s demo.api.Greeter
javap -classpath api-v2/target/linkage-api-2.0.0.jar -s demo.api.Greeter
~~~

In v1's output, you will see:

~~~text
public static java.lang.String greet();
  descriptor: ()Ljava/lang/String;
~~~

In v2's output, besides `greet()`, there is:

~~~text
public static java.lang.String greet(java.lang.String);
  descriptor: (Ljava/lang/String;)Ljava/lang/String;
~~~

`-s` instructs javap to print the **JVM method descriptor**, which lets you check compatibility at the bytecode level rather than guessing from source. Descriptor `(Ljava/lang/String;)Ljava/lang/String;` means one `String` parameter returning `String`. This descriptor does not match v1's `()Ljava/lang/String;`.

To see what client bytecode actually invokes:

~~~bash
javap -classpath client/target/classes -c -p demo.client.MethodDemo
~~~

Inside `main`, a line pointing to `invokestatic ... Greeter.greet:(Ljava/lang/String;)Ljava/lang/String;` reveals the call to API v2 encoded by the client. Constant pool index formatting may vary, so look for **the method name and descriptor**, rather than memorizing bytecode offsets.

For `NoClassDefFoundError`, inspect the JARs with `jar tf`:

~~~bash
jar tf api-v1/target/linkage-api-1.0.0.jar
jar tf api-v2/target/linkage-api-2.0.0.jar
~~~

The v1 build contains `demo/api/Greeter.class` but lacks `demo/api/Feature.class`. The v2 build contains both classes. This is direct evidence of how the artifacts differ, without guessing from "1.0" or "2.0" filenames.

**If the actual artifact is a shaded/relocated JAR**, class package names may have been rewritten. In that case, check the relocated class entries rather than relying solely on the original POM coordinates.

## 10. Using dependency:tree to Find Which Version Maven Selected

The lab above changed the classpath manually on purpose. In real projects, a common cause is that Maven selected a different transitive version than the one a module/library was compiled against.

First run inside **the exact project encountering the error**:

~~~bash
mvn -B -ntp dependency:tree
~~~

For reproducible results independent of plugin version aliases, pin the Maven Dependency Plugin:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

This is a graph-inspection command; it does not add/remove dependencies in the POM.

### 10.1. Filtering by the Suspect Group/Artifact

If the stack trace mentions `demo.api.Greeter` and you identified `demo.linkage:linkage-api` as the suspect artifact, run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=demo.linkage:linkage-api
~~~

The plugin filters output by GAV pattern; full syntax allows `groupId:artifactId:type:version`. Use IDs from artifact POMs/metadata, **not** Java class names as patterns in `dependency:tree`.

In an application with a conflict, inspect the version **retained** and the path from the project root to that artifact. *Illustrative* excerpt:

~~~text
demo.linkage:service:jar:1.0.0
+- demo.linkage:legacy-adapter:jar:1.0.0:compile
|  \- demo.linkage:linkage-api:jar:1.0.0:compile
\- demo.linkage:modern-client:jar:1.0.0:compile
~~~

If Maven picks API 1.0 via mediation, the default dependency tree usually shows only the selected path; **do not infer that modern-client does not need API 2.0** merely because 2.0 does not appear in the short output.

### 10.2. Displaying Nodes Omitted Due to Conflicts

Per Maven Dependency Plugin 3.11.0 documentation, the `tree` goal supports `verbose` to include nodes omitted from the resolved tree:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

With the illustrative graph, you might see an explanation along the lines of:

~~~text
demo.linkage:modern-client:jar:1.0.0:compile
  \- (demo.linkage:linkage-api:jar:2.0.0:compile - omitted for conflict with 1.0.0)
~~~

The message above **only illustrates the meaning of an omitted node**; it is not real stdout from an executed project. Older versions of the Dependency Plugin went through periods without stable `verbose` support, so when reproducing diagnostics, check the exact plugin version/goal in use and its documentation. This lesson pins `3.11.0` to reduce ambiguity.

For large projects, export the graph to a file:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=dependency-tree.json
~~~

JSON format is supported in newer versions of the plugin; it helps compare two builds, though it may contain internal coordinates/artifacts. Do not expose the entire file publicly unless needed.

### 10.3. Mind the Scope and Project/Module

`dependency:tree` must be run on the right module: `app`'s classpath can differ from `library`'s classpath. In a multi-module Reactor, use `-pl` or `-f` to target the module, along with the same environment flags used by the failing build:

~~~bash
mvn -B -ntp -pl :my-app -Pci dependency:tree
~~~

This command is a **template for a project with module artifactId `my-app` and a valid `ci` profile**; do not run it verbatim in the standalone three-POM lab project. When resolving local reactor artifacts, `-am` can also build modules the target project depends on; depending on the goal and structure, local modules may need `install` first.

Do not conclude a dependency is absent at runtime merely because it is hidden by the active **scope or includes filter**. When in doubt, inspect the full tree.

## 11. Checking the Dependency Graph Is Not Enough: Verify the Real Class Loaded by the JVM

This is the step that separates **what Maven chose** from **what the JVM actually loaded**. Java 17 supports unified logging to trace class loading:

Linux/macOS, intentionally using API v1:

~~~bash
java -Xlog:class+load=info -cp "client/target/classes:api-v1/target/linkage-api-1.0.0.jar" demo.client.MethodDemo
~~~

Windows:

~~~powershell
java -Xlog:class+load=info -cp "client/target/classes;api-v1/target/linkage-api-1.0.0.jar" demo.client.MethodDemo
~~~

The log includes many JDK classes. Search for lines mentioning `demo.api.Greeter` and its load source, such as a URL like `file:/.../linkage-api-1.0.0.jar`. **Exact paths vary per machine**; there is no single fixed output.

With specialized application containers/classloaders, `-Xlog:class+load` generally still logs class loading, though URL formats, module layers, nested JAR loaders, or custom classloaders may display differently. You may need framework/container logs to see classloader precedence.

Another approach is printing `CodeSource` from the application itself, **added only when editing code for diagnostics is permitted**:

~~~java
System.out.println(
        demo.api.Greeter.class
                .getProtectionDomain()
                .getCodeSource()
                .getLocation()
);
~~~

This is an **illustrative expression placed inside a Java method**, not a standalone program file. It can print the URL containing `Greeter`. For some JDK classes/classloaders, `getCodeSource()` can be `null`; do not apply this blindly to every class. Do not ship internal path logging into production unnecessarily.

**Never rely on a JAR filename alone as proof of what the JVM loaded.** Two files can share the same name in different directories, or a container cache/parent classloader can load a class before the copy bundled with the application.

## 12. Cases Where Java 17 Method Descriptors Reveal What Source Does Not

When the JVM links a method call, it uses a symbolic reference in the constant pool. API changes can become incompatible in several ways:

| Library Change | Risk When Running Older Client | Possible Error Type |
| --- | --- | --- |
| Method removed or renamed | Client still calls the old symbol | `NoSuchMethodError` |
| Parameter or return type changed | Descriptor no longer matches | Potentially `NoSuchMethodError` |
| Static method changed to instance or vice versa | Bytecode invocation opcode mismatches | Potentially `IncompatibleClassChangeError` |
| Method/class visibility narrowed | Symbol exists, yet client lacks access | Potentially `IllegalAccessError` |
| Class removed or renamed | Class required by client does not exist | Potentially `NoClassDefFoundError` |
| Old method body references a vanished transitive class | Helper class only needed when branch executes | Potentially `NoClassDefFoundError` |
| Wrong dependency version yet compatible API | Not guaranteed to fail | May run normally; still verify |
| Duplicate class across multiple JARs | Classloader loads an unexpected copy | Various linkage errors depending on loaded class |

Not every signature change strictly produces `NoSuchMethodError`; the exact error also depends on opcodes, access rights, inheritance, interface/class kind, and classloaders. Still, when the stack trace gives the expected descriptor, **`javap -s`** is a powerful verification tool.

Incompatible method overloads can mislead you: in our example, v2 still contains `greet()`, so searching source or logs for `"greet"` is insufficient. You must check **`greet(java.lang.String)`**, the exact signature expected by the client.

## 13. Where Else Outside the POM Can Version Mismatches Occur?

| Mismatch Point | Example Scenario | Symptom |
| --- | --- | --- |
| Maven transitive conflict | A/B pull different versions of the same artifact | `dependency:tree` and mediation pick an unwanted version |
| `dependencyManagement`/BOM | Parent/BOM forces a version different from what a library compiled/tested with | Effective POM differs from child POM or tree differs from expectations |
| `provided` scope | Compile has the API, yet runtime container lacks it | Local tests pass, deployment misses classes |
| Wrong `runtime`/`test` scope | Launcher omits a required JAR from app runtime | `NoClassDefFoundError` at runtime |
| Shade/Assembly/exclusion | Final JAR drops classes, merges badly, or ships old copies | `jar tf` lacks needed classes/entries |
| Spring Boot/nested JAR | `BOOT-INF/lib` contains a different version or different launch setup | Build graph and executable JAR contents diverge |
| WAR/Servlet container | `WEB-INF/lib` has new API, yet server parent loader supplies old API | Fails only on specific servers |
| Hand-crafted `java -cp` | Forgot a runtime dependency or placed old JAR earlier | Maven `exec:java` works, manual Java command fails |
| Classloader/plugin realm | Maven plugin or agent runs classes in an isolated realm | Error occurs inside goal/plugin, not app runtime |
| Stale cache/deployment | Server still runs previous JAR, container image tag reused | New build is right, yet running process loads old copy |
| Duplicate classes/relocation | Two JARs supply same FQCN, or shading rewrote packages | Outcome depends on classloader/packaging |

**Note:** `mvn dependency:tree` reflects **the Maven project's dependency graph at the moment the goal runs**. It does not inspect running Docker images, full WAR/container libraries, custom module-paths, or dynamically loaded JARs.

When errors appear only after deployment, combine Maven checks with **artifact inspection** and **runtime environment investigation**. Simply forcing Maven to pick a newer version will not fix a stale classloader or an un-updated image.

## 14. Fixing Properly with Direct Declarations and dependencyManagement

Once a safe version is identified, you can enforce the right version in the project.

### 14.1. Direct Dependency Declaration

In `<dependencies>` of the application project (this is a **POM snippet**, not standalone XML):

~~~xml
<dependency>
    <groupId>demo.linkage</groupId>
    <artifactId>linkage-api</artifactId>
    <version>2.0.0</version>
    <scope>compile</scope>
</dependency>
~~~

A direct declaration gives Maven a root-adjacent path to API 2.0 and makes the application's API requirement transparent. However, **never upgrade to a newer version solely because the number is higher**: another framework or library might be incompatible. Check release notes, binary compatibility, and test the entire graph.

### 14.2. Centralized Management in the Parent POM

Example snippet inside `<project>` of the parent:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.linkage</groupId>
            <artifactId>linkage-api</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Modules inheriting the parent have their versions managed under Maven rules. This section **does not add** the API to the classpath without a valid dependency path. If a module directly declares a different version, check how direct declarations and management interact in the effective POM; do not assume dependency management always overrides every direct version.

The advantage is pinning a version across multiple modules rather than relying on "nearest wins" shifting with POM ordering. In projects using a framework BOM, adhere to the tested BOM or use one shared BOM with an upgrade policy instead of stacking multiple BOMs with unclear overlap.

### 14.3. BOM Import

Snippet used inside `<dependencyManagement>`:

~~~xml
<dependency>
    <groupId>example.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>1.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

`example.platform:platform-bom:1.0.0` here is **illustrative coordinates only**, with no claim that the artifact exists on Maven Central. A BOM aligns multiple versions consistently when a real BOM is published by a framework/organization. It does not check binary compatibility or add runtime JARs unless declared.

### 14.4. Intentional Exclusions

When a dependency drags in an unsuitable version, you can exclude a specific path:

~~~xml
<dependency>
    <groupId>demo.linkage</groupId>
    <artifactId>legacy-adapter</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>demo.linkage</groupId>
            <artifactId>linkage-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

This is a **POM snippet**. The exclusion blocks `linkage-api` along **the `legacy-adapter` path**, without removing other paths in the graph. If the adapter actually requires API v1, forcing it to run with API v2 must be compatibility-tested; do not delete paths blindly and assume a green build suffices.

If a dependency is `optional`, consuming projects do not receive it transitively. `NoClassDefFoundError` can occur when code uses an optional feature while the app never declared the dependency providing that class. In that case, **adding a direct dependency with the right scope** is usually clearer than modifying the library itself.

## 15. Re-Check Scope, Exclusions, and Packaging Before Changing Versions

Many `NoClassDefFoundError` failures are **missing classpath entries**, not necessarily wrong versions. Before upgrading, check:

- **`compile`**: present on main compile, test, and runtime classpaths in Maven.
- **`runtime`**: not needed for main compile, yet present on test and runtime classpaths.
- **`provided`**: present at compile/test, yet **not** placed on the standard application runtime classpath by Maven because the environment is expected to supply it.
- **`test`**: used for tests only, not an application runtime dependency.
- **`optional=true`**: not propagated automatically from a library to consumers along that transitive path.
- **`exclusions`**: blocks a dependency along a declared edge.
- **`import`** on a BOM: manages versions only, adds no classes.
- **`system`**: relies on local file paths, easily non-reproducible; avoid it.

For example, if an application compiles against `jakarta.servlet-api` with `provided` scope, the servlet container must actually supply a compatible API. Deploying the WAR to a container with a different API version can cause linkage errors. Do not fix it by switching to `compile` without reviewing the container's packaging/classloader policy.

A normal Maven **thin JAR** does not bundle all dependencies inside it; therefore `java -cp target/classes ...` will lack libraries unless all JARs are on the classpath. `java -jar app.jar` also does not automatically load Maven-resolved JARs unless a manifest/launcher or specific packaging sets that up.

**Inspect the final artifact:** run `jar tf target/your-app.jar` or the right tool for WAR/fat JARs. For framework executable JARs, look under the corresponding nested JAR folder; do not treat `target/classes` contents as proof the final artifact has the right dependencies.

## 16. Additional Verification Layers in Multi-Module Projects

A multi-module project can build multiple libraries in a Reactor, yet at release time the application may depend on previously published artifacts. Subtle causes include:

- Module A uses API v2 while Module B pins API v1 via its own `dependencyManagement`.
- The parent bumped the version, yet a child `pom.xml` declares an old direct version.
- CLI flags (`-pl`, `-am`, `-P`, `-D`) or settings differ between local and CI.
- A third-party library was compiled against a newer dependency version than the final version selected by the application.
- The local Maven repository cache or repository manager is out of sync with the source the current build expects.
- Runtime deployment is not running the newly built JAR, even though build logs succeeded.

Useful tools:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp dependency:tree
mvn -B -ntp dependency:analyze
~~~

`help:effective-pom` finds managed versions and plugin configs after inheritance/profiles. `dependency:tree` shows resolved versions. `dependency:analyze` flags some "used undeclared dependencies" and "unused declared dependencies", yet bytecode analysis can miss reflection, service loaders, or dynamic plugin loading; **never delete a dependency based solely on a single warning**.

Run diagnostics in **the exact failing module** with the same project, Maven/JDK, profiles, and settings as the real build. If the runtime classpath differs from the build graph, shift investigation to the launcher/container rather than endlessly tweaking POMs.

## 17. Enforcer Rules and Controlling Version Drift in CI

The Maven Enforcer Plugin provides useful rules:

- **`dependencyConvergence`**: can fail the build when the same dependency appears across branches at inconsistent versions, highlighting where dependency management needs pinning.
- **`requireUpperBoundDeps`**: checks whether the resolved version is lower than the highest version requested on related dependency paths, per the rule's semantics.

These are **two distinct checks**. `dependencyConvergence` focuses on convergence across paths; `requireUpperBoundDeps` focuses on the upper-bound condition. Neither **absolutely guarantees** binary compatibility, because the "highest" version can still remove old APIs or conflict with framework requirements.

This plugin snippet can be placed in `<build><plugins>` of the appropriate POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.7.0</version>
    <executions>
        <execution>
            <id>check-dependency-conflicts</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                    <requireUpperBoundDeps/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is not a complete POM. The `enforcer:enforce` goal usually runs in the `validate` phase by default binding, so conflicts can be caught **before compile/package**. In large projects, some framework libraries introduce paths requesting different versions; evaluate rules against policy and use justified dependency management/exclusions or configured conditions rather than disabling all rules just for a green build.

A trustworthy CI pipeline also includes **tests running in the corresponding runtime environment** after Maven resolution and packaging. Enforcer only inspects the dependency graph it checks; a different container or a JAR swapped post-build can still hit linkage errors.

## 18. "BUILD SUCCESS" Does Not Equal Production Compatibility

Why did the compiler miss the error? When compiling a module, the Java compiler checks source code against the APIs **present on the compile classpath at that moment**. It cannot verify that every pre-compiled library will find its expected version when the application is deployed later.

A practical verification matrix:

| Check | What Issues It Catches | What It Misses by Default |
| --- | --- | --- |
| `mvn compile` | Current source cannot compile against selected compile dependencies | Different runtime classpath, methods called only inside other libraries' binaries |
| `mvn test` | Failures in unit tests that actually run | Untested branches, production classloaders |
| `mvn verify` | Bound and executed verification goals | Does not automatically guarantee integration/binary compatibility tests exist |
| `dependency:tree` | Versions/scopes/paths Maven resolved for the project | Actual JARs loaded by server/custom launcher |
| `javap` | Classes and method descriptors inside bytecode/JARs | Which JAR file the JVM actually uses |
| `-Xlog:class+load` | Class load sources in the specific JVM run | Does not automatically explain why Maven chose that version |
| Real artifact smoke test | Failures running packaged artifact with exact launcher | Production scenarios outside test coverage |

For libraries published to third parties, checking API/binary compatibility between previous and new releases using dedicated tools like **Revapi** or **japicmp** (if applicable to the project) is also helpful. These tools require proper configuration; Maven does not run them automatically just because a `verify` phase exists.

**Never skip tests** to work around linkage errors. For issues occurring only after deployment, add a test running with the exact artifact/launcher/classpath users will run, not just Maven's test classpath.

## 19. An Actionable Diagnostic Workflow You Can Apply Immediately

### Step 1 — Pin Down the Error and Exact Artifact at the Time of Failure

Record:

- Exact error class: `NoSuchMethodError` or `NoClassDefFoundError`.
- Class/method/descriptor (if shown) from the stack trace.
- `Caused by`, especially `ClassNotFoundException` or `ExceptionInInitializerError`.
- Build ID, Git commit, artifact version, image tag/digest, and failing environment.
- JDK/Maven versions, Maven command, `-P` profiles, `-s` settings, and module.

Avoid capturing only a `BUILD FAILURE` line or pasting a stack trace with `Caused by` truncated.

### Step 2 — Identify Which Artifact Contains the Class

Check dependency documentation or repository metadata. Inspect each suspect JAR with `jar tf`. In our example:

~~~bash
jar tf api-v1/target/linkage-api-1.0.0.jar
jar tf api-v2/target/linkage-api-2.0.0.jar
~~~

Check for `demo/api/Feature.class`. For methods, use `javap -classpath ... -s ...` to confirm signatures. **Do not identify artifacts merely by matching package names**; some libraries changed artifactId/groupId or placed classes into shaded JARs.

### Step 3 — Inspect the Maven Dependency Graph

~~~bash
mvn -B -ntp dependency:tree
mvn -B -ntp dependency:tree -Dverbose=true
~~~

If the current plugin version does not support a parameter you need, pin a version documented to support it, such as `3.11.0` in Section 10. Look for **nearest definition**, equal depth, dependency management, BOMs, scopes, optional flags, and exclusions.

### Step 4 — Cross-Check Against the Runtime Classpath

Check:

- The actual `java -cp` or `java -jar` command used.
- Whether the JAR/WAR/fat JAR contains the expected dependencies.
- Which classes the JVM loads and from which files via `-Xlog:class+load=info` in a controlled environment.
- Whether a container/application server has its own libraries/parent loader taking precedence.
- Whether a cache or older artifact is being used instead of the new build.

This is the decisive step when `dependency:tree` shows the right version yet runtime still fails.

### Step 5 — Fix the Smallest Verifiable Root Cause

Common fixes:

- Directly declare the right dependency/version.
- Use a consistent parent/BOM/dependencyManagement to avoid accidental mediation.
- Consider `exclusions` if a branch should not pull in an old artifact.
- Ensure the launcher/container uses the right JAR and has no duplicate classes.
- Change scope to `compile` or `runtime` when classes are needed at runtime without a real external provider.
- Pick a compatible library pair per framework docs and testing, not merely "latest version".
- Rebuild and redeploy **the exact verified artifact**, rather than reusing stale outputs.

### Step 6 — Run Regression Tests

Execute a clean build and appropriate tests:

~~~bash
mvn -B -ntp clean verify
~~~

Then run **the exact built artifact** with the expected launcher and dependency set. A simple unit test might not reach the failing method/class branch, so run an integration/smoke test reproducing that path. Declare the fix complete only after the original error no longer occurs in the target environment.

## 20. When NoClassDefFoundError Is Not Caused by a Missing JAR

Not every `NoClassDefFoundError` is caused by a dependency missing from the classpath. Another case is that the class **already exists**, yet static initialization failed.

Illustrative class example:

~~~java
package demo.fail;

public final class BrokenConfig {
    static {
        if (System.getProperty("required.config") == null) {
            throw new IllegalStateException("required.config is missing");
        }
    }

    private BrokenConfig() {
    }

    public static String name() {
        return "ready";
    }
}
~~~

This snippet is **an illustrative class only**, not a fourth lab project to build. On first touch of `BrokenConfig` in a JVM lacking the `required.config` system property, class initialization can throw `ExceptionInInitializerError` caused by `IllegalStateException`. Subsequent uses of the class in the same classloader can then throw `NoClassDefFoundError: Could not initialize class demo.fail.BrokenConfig`.

Here, adding another JAR will not cure it. You must fix the runtime configuration or the failure inside static initialization. Therefore, when seeing `Could not initialize class`, look for **the root cause of the first initialization failure**, especially earlier in the logs.

In addition, `NoClassDefFoundError` can happen when a class exists in a JAR yet depends on **a superclass/interface or field type** that vanished. In that case, the class named in the trace may not be the only artifact to inspect. Read the full cause chain and classloader logs.

## 21. Distinguishing Failures in Application, Plugins, and Test Runners

Maven involves multiple classpaths/classloaders:

- **Project compile classpath**: main code dependencies used to compile.
- **Project test classpath**: main code, test code, test dependencies.
- **Application runtime classpath**: dependencies used by the launcher/container to run.
- **Plugin realm**: dependencies of a Maven plugin itself, with its own management mechanism.
- **Application server/container classloader**: can supply APIs/JARs distinct from the project.

If an error happens inside `maven-surefire-plugin` or another plugin **before the application starts**, check plugin versions and plugin dependencies. Project `<dependencyManagement>` **does not automatically manage every transitive dependency of plugins**. Editing `<dependencies>` will likely not fix an error inside a plugin realm.

If the error occurs only during tests, remember Surefire/Failsafe have their own test classpath and fork/classloader setup. A `test` dependency can exist during tests while missing from application runtime; conversely, a production failure may not reproduce if the test classpath happens to contain a compatible JAR.

If the error happens in a servlet container, before changing `provided` scope, compare JARs inside `WEB-INF/lib` against the container's classloader and version policy. A good fix ensures two incompatible versions do not compete inside classloaders unpredictably.

## 22. Warnings About Deleting Caches and Using SNAPSHOTs

Deleting `~/.m2/repository` or running `mvn -U` sometimes changes results because dependencies are re-downloaded, yet:

- **`-U` does not fix mediation logic** if the POM still picks the wrong version.
- Deleting the entire local repository is slow, increases network load, and **does not fix** stale JARs inside a Docker image/server.
- With **`-SNAPSHOT`**, the same version string can point to different binaries over time; inspect timestamps/build IDs/checksums/provenance rather than assuming "same SNAPSHOT".
- A release artifact should ideally be immutable; never arbitrarily overwrite published binaries under the same GAV as a "quick patch".

When suspecting a corrupted cache or stale SNAPSHOT, verify hashes/metadata and purge only the specific artifact after understanding the infrastructure. Afterward, **re-verify the dependency tree and runtime-loaded classes**. If the POM is wrong, fix the POM first.

Never delete or rename cache files on a colleague's machine or a CI runner out of trial-and-error without authorization and a reproducibility plan.

## 23. Preventive Practices for Library Releases

Measures that reduce binary linkage risk in large projects:

1. **Pin dependency versions via POM/parent/BOM** per policy; do not rely on accidental ordering of transitive dependencies.
2. **Declare direct dependencies** for libraries directly referenced by a module's source code.
3. **Run appropriate Enforcer rules**, reviewing false positives/valid paths and never treating rules as API compatibility guarantees.
4. **Verify binary API compatibility** when releasing shared libraries; method/class changes should follow the project's Semantic Versioning/contract.
5. **Run integration/smoke tests on the final artifact** using a runtime classpath matching the deployment target.
6. **Check for duplicate classes** in packaging, Shade/Assembly plugins, WARs, or container classpaths when conflicts appear.
7. **Link commits to artifact digests** and avoid deploying stale copies by mistake.
8. **Verify JDK versions and runtime environments**; linkage errors can also stem from incompatible bytecode/JDK APIs.
9. **Archive CI dependency trees/reports** and review dependency graph diffs during upgrades.
10. **Never log secrets** when using `-X`, dumping settings, or sharing full internal classpaths in public reports.

If an application has multiple modules released on independent schedules, define a **version compatibility matrix** across modules. Successful version resolution only means artifacts could be found and selected, not that all binary calls between them are compatible.

## 24. Self-Assessment Exercises

1. **Client built against API 2.0 having `greet(String)`, runtime uses API 1.0 having only `greet()`. Which error is likely?**  
   **Answer:** `NoSuchMethodError`; the JVM finds the class yet cannot find the method descriptor called by bytecode.

2. **Client imports `demo.api.Feature`, runtime JAR lacks `Feature.class`. Which error is likely?**  
   **Answer:** `NoClassDefFoundError`, potentially with `ClassNotFoundException` in `Caused by`.

3. **Maven `dependency:tree` displays the right API 2.0, yet production still loads API 1.0. What must you check?**  
   **Answer:** Runtime classpath, packaging, image/container, classloaders, and class-loading logs; the tree only reflects Maven's resolution graph.

4. **Maven sees two versions of the same artifact via two paths of different depths; which does it usually pick?**  
   **Answer:** `nearest definition` (the path closer to root), unless a management/direct decision differs.

5. **Two paths have equal depth; does Maven pick the higher version?**  
   **Answer:** No. Under normal mediation rules, the earlier declaration can win.

6. **Which JDK tool shows method descriptors?**  
   **Answer:** `javap -s`, optionally with `-classpath` pointing to the suspect JAR and `-c` to inspect client invocations.

7. **Does `NoSuchMethodError` guarantee a class is missing?**  
   **Answer:** No. The class was loaded; the method with the exact expected signature is missing.

8. **Does `NoClassDefFoundError: Could not initialize class` guarantee a JAR is missing?**  
   **Answer:** No. Class initialization may have failed on a prior call; look for `ExceptionInInitializerError` and the root cause.

9. **Does `dependencyManagement` automatically place JARs on the runtime classpath?**  
   **Answer:** No. It manages dependencies per Maven rules, while the dependency must still be declared or arrive via a valid path.

10. **A transitive dependency is declared `test` in a library; does the app receive it at runtime?**  
    **Answer:** Not via that transitive path; `test` scope is not a normal application runtime dependency.

11. **If a JAR has the right filename/version yet contains old classes, what should you do?**  
    **Answer:** Inspect contents with `jar tf`/`javap`, check checksums/provenance and release origin rather than trusting filenames alone.

12. **A service hits `NoSuchMethodError` inside a Maven plugin rather than the app. Should you immediately edit project `<dependencies>`?**  
    **Answer:** No. First inspect the plugin realm, plugin version, and plugin dependencies.

13. **Is the highest version always safe?**  
    **Answer:** No; binary APIs may have changed incompatibly. Check API contracts, related libraries, and tests.

14. **Why can running `java -cp target/classes ...` throw `NoClassDefFoundError` even though the Maven build succeeded?**  
    **Answer:** A manual JVM invocation does not automatically include runtime JAR dependencies on the classpath.

15. **After fixing the POM, what should you verify before closing the incident?**  
    **Answer:** New dependency graph, right bytecode/JAR, right runtime class-loading path, and that a test reproducing the original error now PASSES.

## 25. Short Incident-Handling Checklist

- [ ] Saved the **full stack trace** and accurately distinguished `NoSuchMethodError` from `NoClassDefFoundError`.
- [ ] Checked `Caused by` and ruled out/checked **static initialization** failures.
- [ ] Identified the class/method/descriptor and the artifact providing that API.
- [ ] Used `javap -s` or equivalent to compare binary APIs across JARs.
- [ ] Checked `jar tf` to see whether the class actually exists in the runtime artifact.
- [ ] Ran `dependency:tree` in **the right module**, with the same profiles/settings as the failing build.
- [ ] Evaluated nearest definition, equal depth, `dependencyManagement`, BOMs, scopes, exclusions, and optional flags.
- [ ] Verified the class actually loaded by the JVM via `-Xlog:class+load` or appropriate classloader inspection.
- [ ] Inspected fat/thin JARs, WARs, images/containers, and the actual launcher.
- [ ] Fixed versions or packaging **with justification**, not just bumping to latest.
- [ ] Ran a clean build and executed the reproduction test against the final artifact.
- [ ] Confirmed CI/production runs **the exact post-fix artifact**.
- [ ] Stripped sensitive information from logs, paths, and shared reports.

## Official Documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, nearest definition, scopes, exclusions, and dependency management.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved tree, `includes`, `verbose`, file output, and JSON format.
- [Apache Maven Dependency Plugin — Resolving Conflicts](https://maven.apache.org/plugins/maven-dependency-plugin/examples/resolving-conflicts-using-the-dependency-tree.html): finding dependency conflicts and understanding selected/omitted nodes.
- [Oracle Java SE 17 — NoSuchMethodError](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NoSuchMethodError.html): error when a method no longer has a compatible definition at runtime.
- [Oracle Java SE 17 — NoClassDefFoundError](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NoClassDefFoundError.html): class definition existed at compile time yet cannot be found when used.
- [Oracle Java SE 17 — javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): inspecting descriptors `-s`, bytecode `-c`, and `-classpath`.
- [Oracle Java SE 17 — java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): JVM options, classpaths, and class-loading logs.
- [Apache Maven Enforcer Plugin — Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/): `dependencyConvergence` and `requireUpperBoundDeps`.

**Conclusion:** `NoSuchMethodError` and `NoClassDefFoundError` are rarely "Java doesn't know how to compile". They indicate that **bytecode expects a different API from the API/classpath the JVM is using**, or that class initialization failed. Reliable diagnosis connects four pieces of evidence: **required method/class → compiled binary API → Maven-resolved version → actual JAR loaded at runtime**. Once all four align, the fix is clear and verifiable.
