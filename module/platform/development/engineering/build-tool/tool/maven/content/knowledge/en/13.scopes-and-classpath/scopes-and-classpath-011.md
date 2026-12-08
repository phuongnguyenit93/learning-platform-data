# Resources on the classpath and duplicate class names across JARs

## 1. Common scenarios

A Java/Maven project can compile and run on a developer machine yet fail in CI, inside a packaged fat JAR, on an application server, or after a dependency upgrade. Symptoms vary widely:

- `getResourceAsStream("config/app.properties")` returns `null`, even though the file exists in the repository.
- The application reads the wrong `app.properties` from another JAR sharing the same path.
- Two libraries contain the **exact same fully qualified/binary class name** such as `com.example.json.Parser`, yet only one definition is loaded on the current classpath.
- On machine A the program runs, while on machine B it throws `NoSuchMethodError` or `NoClassDefFoundError` after a dependency/classpath change.
- Unit tests read the resource from `src/test/resources`, whereas the packaged production app reads the resource from `src/main/resources`.
- Merging multiple JARs into a shaded JAR drops part of `META-INF/services/...` declarations due to duplicate resource names.

To resolve these issues, distinguish three layers:

1. **Which artifacts Maven resolves** based on `dependencies`, scopes, dependency management, `optional`, and exclusions.
2. **Where build/packaging places `.class` files and resources**, such as `target/classes`, `target/test-classes`, or inside a JAR.
3. **How the Java ClassLoader searches for classes and resources** on the actual classpath of the Java process.

These are three related concerns, **not equivalent**. In particular, `mvn dependency:tree` displays only the **artifact dependency graph**; it does not automatically list every duplicate class or resource name across JARs.

## 2. What is the classpath? What is inside it?

In traditional Java, the **classpath** is the list of directories and JARs a class loader can search for classes and resources. For example:

```bash
java -cp "target/classes:lib/first.jar:lib/second.jar" demo.Main
```

On Linux/macOS, classpath entries are separated by `:`; on Windows, use `;`:

```powershell
java -cp "target\classes;lib\first.jar;lib\second.jar" demo.Main
```

In this example, Java receives three classpath entries: one directory `target/classes`, then two JARs. Classes/resources inside **JARs are not unpacked onto disk** when running; the class loader reads entries directly from inside the JARs.

A classpath can contain:

- Directories holding package trees, e.g., `target/classes/demo/Main.class`.
- JARs holding classes, e.g., `lib/first.jar` with entry `demo/util/Helper.class`.
- **Resources** that are not Java code, such as `config/app.properties`, `META-INF/services/...`, JSON/XML files, templates, images, data, and `.properties` translation files.

Maven only **constructs** classpaths for the compiler, test runner, and plugins; when you launch `java -cp` manually, **the `-cp` value itself determines the runtime classpath**. A JAR built by the standard Maven Jar Plugin does not automatically bundle all dependency JARs.

### Classpath differs from module path

This lesson focuses primarily on **traditional classpaths and class loaders**. When running under the Java Platform Module System (JPMS) via `--module-path`, module/package visibility, split-package detection, and resolution differ; do not mechanically apply the "first JAR wins" rule to every modular application.

## 3. Where does Maven get resources from?

Under the standard Maven layout:

```text
my-app/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/demo/Main.java
│   │   └── resources/
│   │       ├── config/app.properties
│   │       └── images/logo.png
│   └── test/
│       ├── java/demo/MainTest.java
│       └── resources/
│           └── config/app.properties
└── target/
    ├── classes/
    │   ├── demo/Main.class
    │   ├── config/app.properties
    │   └── images/logo.png
    └── test-classes/
        ├── demo/MainTest.class
        └── config/app.properties
```

Maven Resources Plugin handles:

| Default input | Typical phase | Goal | Default target |
| --- | --- | --- | --- |
| `src/main/resources` | `process-resources` | `resources:resources` | `target/classes` |
| `src/test/resources` | `process-test-resources` | `resources:testResources` | `target/test-classes` |

Maven Compiler Plugin compiles `src/main/java` into `target/classes` and `src/test/java` into `target/test-classes`. After `mvn package` on a `jar` project, eligible contents of `target/classes` are packed into the JAR. Normally **test classes/resources do not enter the production JAR**.

**Common point of confusion:** in Java, the path used to access a resource is the **path relative to the classpath root**, not a relative path from the shell's working directory.

If the file is `src/main/resources/config/app.properties`, after building the resource is normally accessed as:

```text
config/app.properties
```

Not:

```text
src/main/resources/config/app.properties
```

Because `src/main/resources` is the **source root**, while `config/app.properties` is the **resource name** as seen from the classpath.

### Resource filtering does not happen automatically for every file

Maven Resources Plugin supports *filtering* to substitute configured placeholders. However, do not assume every `.properties`/`.yaml` file automatically gets its contents replaced. To enable filtering, you must configure it explicitly and watch encoding, escape characters, and secret handling. Unfiltered resources are normally copied verbatim. Read the effective POM if output files differ unexpectedly from sources.

## 4. Maven scope decides which classpaths get a dependency

A Maven dependency's scope determines which stages include it on their classpaths:

| Common scope | Main compile classpath | Test compile/test runtime | Normal application runtime | Impact |
| --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | Usually propagates transitively per scope rules |
| `provided` | Yes | Yes | Not supplied automatically by Maven for runtime | Used when container/JDK/environment provides the artifact |
| `runtime` | Not a main compile dependency | Yes | Yes | Used for libraries needed at execution time |
| `test` | No | Yes | No | Used for test runners/mocks/assertions |
| `system` | Yes per local path config | Yes | Not via standard repository mechanism | Discouraged, hard to reproduce |

The table describes behavior in the classic Maven model. Actual classpaths also depend on plugins, exclusions, `optional`, profiles, and launchers. For instance, `provided` may appear at runtime **supplied by the container**, rather than via Maven bundling.

**Why does this matter for duplicate classes?** A JAR can only cause a collision on a **classpath that is actually in use**. If `conflict-b` is only in `test` scope, the test runner sees it while the production app does not. Conversely, a `runtime`-scoped JAR can appear during execution even though the compiler never used it to compile main code.

### Test resources can shadow main resources

According to the default classpath documented by Maven Surefire, test runtime normally searches in order:

1. `target/test-classes`;
2. `target/classes`;
3. resolved dependencies on the test classpath;
4. configured additional classpath elements.

Therefore, if **both `src/test/resources/config/app.properties` and `src/main/resources/config/app.properties`** exist, tests calling `ClassLoader.getResource("config/app.properties")` can pick up **the copy in `target/test-classes`**. This is handy for overriding test configs, yet can surprise you when packaging for production: the test copy is absent from the main JAR and the app reads the main copy.

Do not treat this order as an absolute rule across every IDE, custom test launcher, or container; always check the real classpath when an issue arises.

## 5. Duplicate **resource names** differ from duplicate **class names**

### 5.1. Two JARs share the same resource path

For example:

```text
lib-a.jar
├── demo/conflict/Welcome.class
└── demo/banner.txt              # contents: banner-A

lib-b.jar
├── demo/conflict/Welcome.class
└── demo/banner.txt              # contents: banner-B
```

Both resources have the same logical name `demo/banner.txt`. With a classpath-searching class loader, calling:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
java.net.URL first = loader.getResource("demo/banner.txt");
```

normally returns the **first resource** found by that loader according to its search rules. To see all matching resources returned, use:

```java
java.util.Enumeration<java.net.URL> matches =
        loader.getResources("demo/banner.txt");
```

`getResources` is a useful diagnostic tool because it lists **the URLs that the class loader actually sees**. It cannot list duplicate files on disk that are not on that classpath/loader.

For `.properties` files, `getResourceAsStream` returning the first resource **does not automatically merge keys** across multiple JARs. Merging requires explicit logic or an appropriate configuration framework.

### 5.2. Two JARs share the same fully qualified class name

Suppose both JARs contain the entry:

```text
demo/conflict/Welcome.class
```

This means both provide the **same binary name** `demo.conflict.Welcome`. On a **simple classpath** with a single application class loader and no previously loaded class definition, the JVM normally searches in classpath entry order and the class loader uses **one matching definition**; it does not merge bytecode from both copies.

Consequences:

- You may accidentally execute an old version even after adding a newer dependency.
- Compiler picks one API while runtime picks another → `NoSuchMethodError`, `NoSuchFieldError`, `IncompatibleClassChangeError`...
- If names match yet bytecode logic differs, the program may run and return wrong results **without** throwing an error immediately.
- Different class loaders can load identically named definitions into separate runtime namespaces. Passing instances between two loaders can throw `ClassCastException` even though the class names in the message look identical.

**Do not treat "the earlier JAR always wins" as a universal law everywhere.** Java has *parent delegation*, custom classloaders, module layers, application servers, and fat-JAR launchers. Actual loading order in a specific environment can differ from the dependency order visible in the POM.

### 5.3. Maven version selection does not detect duplicate classes across differently named artifacts

`dependency:tree` can help analyze conflicts within the **same GAV family** and version mediation. However, if `lib-a` and `lib-b` have different artifact IDs and both contain `demo.conflict.Welcome`, Maven normally treats them as **two valid artifacts**. Dependency mediation cannot automatically know they package the same class.

That explains why `dependency:tree` can show zero **version** conflicts while the classpath still suffers from **duplicate FQNs**.

## 6. Complete Java 17 example: two JARs containing the same class and resource

This exercise uses **three independent Maven projects** to avoid relying on unstable external libraries:

- `jar-a` provides `demo.conflict.Welcome` returning `jar-A` and resource `demo/banner.txt` containing `banner-A`.
- `jar-b` provides **the same** `demo.conflict.Welcome` returning `jar-B`, with a matching resource containing `banner-B`.
- `viewer-app` declares a dependency only on `jar-a` to compile. When launching Java **with a manual classpath**, you intentionally add `jar-b` to observe duplicate-JAR behavior.

### 6.1. Directory tree to create

```text
classpath-lab/
├── jar-a/
│   ├── pom.xml
│   └── src/main/
│       ├── java/demo/conflict/Welcome.java
│       └── resources/demo/banner.txt
├── jar-b/
│   ├── pom.xml
│   └── src/main/
│       ├── java/demo/conflict/Welcome.java
│       └── resources/demo/banner.txt
└── viewer-app/
    ├── pom.xml
    └── src/main/java/demo/app/Main.java
```

Each of the three directories has its own POM. There is no aggregator `pom.xml` at `classpath-lab/`; we use `mvn -f` to build each project in order.

### 6.2. POM of `jar-a`

File `classpath-lab/jar-a/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson</groupId>
    <artifactId>jar-a</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `classpath-lab/jar-a/src/main/java/demo/conflict/Welcome.java`:

```java
package demo.conflict;

public final class Welcome {
    private Welcome() {
    }

    public static String origin() {
        return "jar-A";
    }
}
```

File `classpath-lab/jar-a/src/main/resources/demo/banner.txt` is UTF-8 and contains only the line:

```text
banner-A
```

### 6.3. POM of `jar-b`

File `classpath-lab/jar-b/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson</groupId>
    <artifactId>jar-b</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `classpath-lab/jar-b/src/main/java/demo/conflict/Welcome.java`:

```java
package demo.conflict;

public final class Welcome {
    private Welcome() {
    }

    public static String origin() {
        return "jar-B";
    }
}
```

File `classpath-lab/jar-b/src/main/resources/demo/banner.txt`:

```text
banner-B
```

Both Java classes share the **exact same `package`, class name, and `origin()` method signature**, differing only in return value. They are built in **two separate projects**, so neither project's compiler sees both duplicate-FQN sources at once.

### 6.4. POM of `viewer-app`

File `classpath-lab/viewer-app/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson</groupId>
    <artifactId>viewer-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>jar-a</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`viewer-app` **does not** declare a dependency on `jar-b`. We will add JAR B **solely in the Java command at runtime**, highlighting the gap between the POM's dependency graph and the classpath actually supplied by the launcher.

### 6.5. Application class reading the class and resource

File `classpath-lab/viewer-app/src/main/java/demo/app/Main.java`:

```java
package demo.app;

import demo.conflict.Welcome;
import java.io.InputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Enumeration;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        System.out.println("class=" + Welcome.origin());

        ClassLoader loader = Main.class.getClassLoader();

        try (InputStream stream =
                     loader.getResourceAsStream("demo/banner.txt")) {
            if (stream == null) {
                throw new IllegalStateException("Missing demo/banner.txt");
            }
            String content = new String(
                    stream.readAllBytes(), StandardCharsets.UTF_8
            ).trim();
            System.out.println("first-resource=" + content);
        }

        Enumeration<URL> matches = loader.getResources("demo/banner.txt");
        int count = 0;
        while (matches.hasMoreElements()) {
            matches.nextElement();
            count++;
        }
        System.out.println("resource-count=" + count);
    }
}
```

Explanation:

- `Welcome.origin()` invokes a method with the same signature in both JARs, so the return value reveals which JAR Java loaded the class from.
- `Main.class.getClassLoader()` selects the class loader that loaded `Main`, avoiding the assumption that the thread context class loader always matches it.
- `getResourceAsStream("demo/banner.txt")` reads **one** resource found by the loader; `stream == null` provides a clear failure instead of a `NullPointerException`.
- `getResources("demo/banner.txt")` enumerates all resource URLs with that name visible to the loader. Counting results confirms both JARs contain the duplicate resource.
- `InputStream.readAllBytes()` and `StandardCharsets.UTF_8` are available in Java 17.
- `trim()` strips trailing newlines so stdout stays clean in the example.

### 6.6. Building in order

Requirements: JDK 17+; modern Maven 3.x; Maven able to resolve Compiler/Jar plugins from configured repositories or mirrors.

From `classpath-lab/`:

```bash
mvn -version
mvn -f jar-a/pom.xml clean install
mvn -f jar-b/pom.xml clean package
mvn -f viewer-app/pom.xml clean package
```

Why does this order matter?

1. `jar-a` is **installed** into the Maven local repository so `viewer-app` can resolve `dev.lesson:jar-a:1.0.0`.
2. `jar-b` only needs `package` to produce the JAR in `jar-b/target/`; the app has no POM dependency on `jar-b`.
3. `viewer-app` compiles against `Welcome.origin()` from `jar-a`, creating `target/classes` and the app JAR.

When the build succeeds, the key files are:

```text
classpath-lab/
├── jar-a/target/jar-a-1.0.0.jar
├── jar-b/target/jar-b-1.0.0.jar
└── viewer-app/target/viewer-app-1.0.0.jar
```

You can inspect entries inside each JAR with the tool bundled with the JDK:

```bash
jar tf jar-a/target/jar-a-1.0.0.jar
jar tf jar-b/target/jar-b-1.0.0.jar
```

**Both JARs** will list `demo/conflict/Welcome.class` and `demo/banner.txt`. You do not need to decompile bytecode to spot the duplicate entry names.

### 6.7. Running A first, B second

From `classpath-lab/`, on Linux/macOS/Bash:

```bash
java -cp "viewer-app/target/classes:jar-a/target/jar-a-1.0.0.jar:jar-b/target/jar-b-1.0.0.jar" demo.app.Main
```

In this **plain Java CLI classpath** example, expected output is:

```text
class=jar-A
first-resource=banner-A
resource-count=2
```

Because the classpath lists `jar-a` before `jar-b`, the standard application class loader finds `Welcome.class` and `demo/banner.txt` in JAR A first. `getResources` still enumerates **both** duplicate resources across the two JARs.

### 6.8. Swapping the two JARs

```bash
java -cp "viewer-app/target/classes:jar-b/target/jar-b-1.0.0.jar:jar-a/target/jar-a-1.0.0.jar" demo.app.Main
```

Expected output:

```text
class=jar-B
first-resource=banner-B
resource-count=2
```

**Only the classpath order changed, without editing any source, POM, or JAR.** The test demonstrates how a program's behavior can change when duplicate classes/resources exist across JARs.

**On Windows PowerShell**, use `;` to separate classpath entries:

```powershell
java -cp "viewer-app\target\classes;jar-a\target\jar-a-1.0.0.jar;jar-b\target\jar-b-1.0.0.jar" demo.app.Main
```

Swapping `jar-a`/`jar-b` works identically. The `;` is part of **one quoted classpath string**; omitting quotes can cause the shell to split the command improperly.

**Scope of this conclusion:** the A/B ordering and stdout above apply specifically to these explicit `java -cp` commands, the standard application class loader, and the two JARs created here. With `lib/*` wildcards, fat-JAR loaders, plugins running inside Maven, IDEs, or app servers, actual ordering can differ or remain unspecified.

### 6.9. Using `dependency:tree` and understanding its limits

From `classpath-lab/`:

```bash
mvn -f viewer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

With the sample app POM, the dependency graph shows only `jar-a`, **not `jar-b`**, because you added `jar-b` explicitly on **runtime `-cp`** rather than declaring it in the POM.

This does not contradict `resource-count=2`:

- `dependency:tree` answers "which artifacts did Maven resolve for this project?"
- `java -cp` answers "which classpath entries is this specific Java launcher seeing?"
- `getResources` answers "which resource URLs did this specific class loader find?"

To verify real runtime behavior, examine all three perspectives, especially in systems using custom launchers.

## 7. Reading resources properly in Java

### `ClassLoader.getResourceAsStream`: absolute path from classpath root

```java
try (InputStream in = Main.class.getClassLoader()
        .getResourceAsStream("demo/banner.txt")) {
    if (in == null) {
        throw new IllegalStateException("Resource not found");
    }
    // Read stream...
}
```

This is an **illustrative Java snippet**, not a standalone complete class. Resource names do not start with a leading `/` when using `ClassLoader.getResource...`.

### `Class.getResourceAsStream`: path can be relative to package

For `demo.app.Main.class`:

```java
Main.class.getResourceAsStream("/demo/banner.txt");
```

The leading `/` indicates a path **from the classpath root** when using `Class.getResourceAsStream`. If you write:

```java
Main.class.getResourceAsStream("demo/banner.txt");
```

then the relative form searches under `Main`'s package, equivalent to `demo/app/demo/banner.txt`, **not** the `demo/banner.txt` file you created. This is one of the most common resource-path bugs.

**Distinction:**

| API | Example | Path interpretation |
| --- | --- | --- |
| `ClassLoader.getResourceAsStream("demo/banner.txt")` | No leading `/` | From classpath root |
| `Main.class.getResourceAsStream("/demo/banner.txt")` | Leading `/` | From classpath root |
| `Main.class.getResourceAsStream("banner.txt")` | No leading `/` | Relative to package `demo.app` |

### Do not use `new File(...)` for resources inside a JAR

When resources sit in `target/classes`, `new File("src/main/resources/...")` might happen to work if the CWD aligns. Once packaged, however, resources live inside the JAR as archive entries, no longer as regular files at that disk path. For classpath resources, prefer `getResourceAsStream`/`getResource`.

Likewise, do not assume `Paths.get(resourceUrl.toURI())` creates a standard file `Path`: the URL may use the `jar:` scheme or come from a custom loader. Streams are the more portable choice for reading resources.

## 8. How to find which JAR actually supplies the class or resource in use

### 8.1. Printing a class's `CodeSource`

In Java, you can add a diagnostic snippet:

```java
var codeSource = demo.conflict.Welcome.class
        .getProtectionDomain().getCodeSource();
System.out.println(codeSource == null
        ? "Unknown code source"
        : codeSource.getLocation());
```

This is a diagnostic snippet **added inside a Java method**, not a standalone Java program. For classes loaded from a JAR by standard class loaders, the URL typically points to the corresponding JAR. However, certain security environments, frameworks, or dynamically generated classes may not provide a `CodeSource`.

To verify exactly how classes are loaded on Java 17, you can enable JVM diagnostic logging in a controlled environment:

```bash
java -Xlog:class+load=info -cp "viewer-app/target/classes:jar-a/target/jar-a-1.0.0.jar:jar-b/target/jar-b-1.0.0.jar" demo.app.Main
```

Logs will be verbose; filter by the class name under investigation. Do not enable excessive logging in production without evaluating performance and sensitive data exposure. Different class loaders may apply their own loading rules.

### 8.2. Listing all resource URLs

If you want to inspect resource origins instead of just counting them, run inside a method:

```java
ClassLoader loader = Main.class.getClassLoader();
Enumeration<URL> all = loader.getResources("demo/banner.txt");
while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
```

The URLs reveal which JAR each resource came from, e.g. `jar:file:/.../jar-a-1.0.0.jar!/demo/banner.txt`. That is an **illustrative format**, not fixed stdout, as paths vary by machine and launcher type.

### 8.3. Comparing Maven's dependency tree and classpath

```bash
mvn dependency:tree
mvn dependency:tree -Dscope=runtime
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
```

Run in the directory containing the POM or pass `-f path/to/pom.xml`. These commands inspect GAV/scope/paths of dependencies resolved by Maven. If a JAR comes from a custom IDE/container classpath or manual `java -cp`, it **may not appear in the Maven graph**.

Do not mistakenly think `mvn dependency:tree` detects two differently named artifactIds containing a duplicate-FQN class. You must **scan entries inside JARs** or use a dedicated duplicate-class plugin/tool.

### 8.4. Inspecting entries inside individual JARs

On a machine with a JDK:

```bash
jar tf lib-a.jar
jar tf lib-b.jar
```

Look for `demo/conflict/Welcome.class` and `demo/banner.txt` in the output. If the JAR is a Spring Boot executable JAR or uses nested JARs, check the internal packaging layout; do not draw conclusions as if scanning a flat JAR without understanding the app's loader.

With many dependencies, you can add a CI check using duplicate-classpath inspection tools. For example, **Maven Enforcer** with a third-party rule such as `BanDuplicateClasses` (from `extra-enforcer-rules` when configured compatibly) can help verify this. That is **not** `dependency:tree` and not a built-in Maven core rule.

## 9. What happens when packaging a fat JAR or shaded JAR?

In the exercise, the classpath held two separate JARs. However, projects sometimes use:

- Maven Shade Plugin to package multiple dependencies into one *uber/shaded JAR*;
- Maven Assembly Plugin with the `jar-with-dependencies` descriptor;
- Spring Boot Maven Plugin to build an executable JAR with nested JARs;
- application servers/containers with specialized class loaders.

These packaging styles **are not identical**. For example, the Shade Plugin combines entries from multiple artifacts into one JAR, causing **duplicate entry names** to collide right at packaging time. For duplicate resource names, an explicit policy is required to choose, merge, or transform them; you cannot expect every file to merge logically by itself.

### `META-INF/services` and `ServiceLoader`

Java SPI/`ServiceLoader` uses resource paths named:

```text
META-INF/services/com.example.spi.GreeterProvider
```

Each file lists implementation class names. When two JARs both provide implementations for a service, a normal classpath allows `ServiceLoader` to locate **multiple service configuration resources** and read all provider entries.

When **shading into one JAR**, if duplicate resources are handled simply by keeping only one file, providers from the other file get lost. Maven Shade Plugin provides `ServicesResourceTransformer` to **merge `META-INF/services` contents and update relocated class names**, for example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is a **plugin configuration snippet** placed inside `<build><plugins>` of an appropriate POM; not a standalone POM. It illustrates a transformer for service resources and **does not automatically ensure** all `.properties` files, YAML files, or duplicate classes are handled properly.

### Relocation differs from exclusion

- **Exclusion** in a dependency declaration removes a transitive artifact from the graph on a branch.
- **Relocation** in Maven Shade Plugin rewrites package/class names in packaged bytecode to avoid name collisions, though string-based references, resources, and framework reflection must be checked.
- **Resource transformers** merge/process specific resource groups according to concrete logic.

Do not pick a tool blindly just to "silence build warnings." Removing a library requires verifying no classes are missing at runtime; relocating requires testing all loading, serialization, and reflection paths.

## 10. Common errors and how to isolate them

| Symptom | Possible cause | Diagnostic step |
| --- | --- | --- |
| `getResourceAsStream` returns `null` | Wrong path syntax, resource not copied, not on classpath, wrong loader | Inspect `target/classes`/JAR, fix API path, print `getResources` |
| Reads right copy in tests, wrong copy when packaged | `src/test/resources` overrides main resource; test runner classpath differs from production | Compare `target/test-classes`, `target/classes`, and runtime launcher |
| App reads wrong config from a library | Colliding `config/app.properties` or library packages generic resource path | Namespace resource names, list all matching URLs |
| `NoSuchMethodError` | Compile and runtime load classes of different versions/APIs | Print `CodeSource`, check classpath and dependency mediation |
| `NoClassDefFoundError` | Runtime lacks class/JAR or class initialization failed | Inspect stack trace and root cause; cross-check runtime graph |
| `ClassCastException` for identical class names | Same binary name loaded by multiple distinct class loaders | Print `getClassLoader()` for each type; check modules/container |
| Shade build warns about overlaps | Multiple JARs share identical entry paths | Scan `jar tf`, decide exclusion/relocation/transform |
| `ServiceLoader` missing providers after shading | `META-INF/services` overwritten instead of merged | Configure `ServicesResourceTransformer`, test provider enumeration |
| Works on developer machine, fails in CI | Different JAR order, dependencies/versions, JDK, plugins, or launcher | Compare full runtime classpath, `mvn -version`, dependency tree |
| Maven reports no conflict yet classes collide | Two different artifactIds contain identical FQNs | Scan JAR entries, run duplicate-class check rule |

An error like `NoSuchMethodError` can stem from multiple causes (API incompatibility, compile/runtime mismatch); **do not jump to a cause from the exception name alone**. Gather the actual classpath, `CodeSource`, and JAR versions.

## 11. Designing to prevent resource and class collisions

### 11.1. Namespace your resources

Instead of every library using `config.properties` at the classpath root, scope names clearly:

```text
META-INF/my-company/my-library/defaults.properties
com/example/library/config/defaults.properties
```

Depending on the framework, framework-fixed paths cannot be renamed arbitrarily; in such cases, rely on the framework's override/merge mechanisms. The rule is **dedicated resource namespaces** when designing new libraries.

### 11.2. Declare dependencies based on real needs

- Directly declare libraries whose APIs your source code uses.
- Eliminate unwanted versions using controlled dependency management/exclusions; never use `systemPath` to hide dependencies.
- When multiple libraries embed identical classes from copy/shading, prefer official fixed releases or properly relocated packages.
- Never rely on unguaranteed JAR ordering as a permanent "fix."

### 11.3. Test against the real runtime classpath

Maven tests may place `target/test-classes` before main; container runtimes may use parent-first/child-first delegation. Hence passing tests do not guarantee production loads the same class/resource. For packaged applications, run smoke/integration tests **against the final artifact** using the launcher meant for deployment.

### 11.4. Add collision checks to CI

In large systems, you can add checks to:

1. Resolve all dependencies per target profile/runtime.
2. List class entries across all JARs actually on the classpath.
3. Group by path `.../Welcome.class` to detect multiple origins for a single FQN.
4. Scan sensitive resources such as `META-INF/services/*` and collision-prone config names.
5. Maintain an explicitly justified allowlist; fail the build on unacceptable collisions.
6. Run smoke tests on the fat JAR/container image to verify classes/resources load properly.

Not **every** duplicate resource has to be treated as an error: `META-INF/services` can legitimately be contributed by multiple JARs; license/notice files can also legitimately overlap. Build **separate policies for duplicate classes and duplicate resources**, instead of deleting JARs blindly.

## 12. Self-check questions

**Q1.** Given `src/main/resources/demo/banner.txt`, which API call reads it from the classpath root?

**Answer:** `Main.class.getClassLoader().getResourceAsStream("demo/banner.txt")` or `Main.class.getResourceAsStream("/demo/banner.txt")`. Do not rely on `src/main/resources/...` once the app is packaged.

**Q2.** Two JARs both contain `demo/conflict/Welcome.class`. Will Maven `dependency:tree` always warn about duplicate classes?

**Answer:** No. `dependency:tree` displays the artifact and version graph; you must scan JAR contents or use a dedicated tool to detect duplicate binary class names.

**Q3.** With `java -cp "A.jar:B.jar"` on Linux and the standard application class loader, if both JARs contain the same class, which one is usually found first?

**Answer:** A. Keep in mind this applies to a simple classpath scenario, not generalized across all class loaders, wildcards, JPMS, or fat-JAR launchers.

**Q4.** Why can `src/test/resources/config/app.properties` shadow `src/main/resources/config/app.properties` during tests?

**Answer:** The test classpath normally puts `target/test-classes` ahead of `target/classes`; the first resource lookup can pick the test copy. In production, the classpath normally omits `target/test-classes`.

**Q5.** If the Shade Plugin merges two JARs that both declare `META-INF/services/...`, what must you pay attention to?

**Answer:** Service configuration resources must be merged with an appropriate mechanism such as `ServicesResourceTransformer`; keeping only one file drops providers from the other.

## 13. Quick diagnostic checklist

- [ ] I distinguish the **process's actual classpath** from the POM's dependency graph.
- [ ] I verified the resource is present in `target/classes`, `target/test-classes`, or the right JAR.
- [ ] I use paths relative to the **classpath root**, not CWD or `src/main/resources`.
- [ ] I distinguish `ClassLoader.getResourceAsStream("...")` from `Class.getResourceAsStream("/...")`.
- [ ] I checked Maven dependency scopes across compile/test/runtime.
- [ ] I enumerated duplicate resource URLs using `getResources`.
- [ ] I identified which JAR loaded a class via `CodeSource`/JVM logs or behavioral testing.
- [ ] I do not assume `dependency:tree` detects duplicate FQNs across differently named artifacts.
- [ ] I checked the specific classloader behavior of the IDE/Surefire/container/fat JAR.
- [ ] For shaded JARs, I reviewed resource merging and `META-INF/services` policies.
- [ ] For runtime errors, I ran smoke tests on the exact final artifact and launcher.
- [ ] I prioritized fixing root causes (wrong dependency, stale version, class duplication) instead of randomly reordering JARs.

**Key takeaway:** Maven decides *which artifacts are resolved*, build plugins decide *where classes and resources live*, and the ClassLoader decides *which copy is actually seen/loaded at runtime*. Two JARs can validly coexist in the dependency graph while colliding on class or resource paths. To diagnose accurately, inspect **the dependency tree, JAR contents, and the actual classpath/classloader**.

## Official references

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Resources Plugin — Introduction](https://maven.apache.org/plugins/maven-resources-plugin/)
- [Apache Maven Resources Plugin — resources:resources](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Apache Maven Surefire Plugin — Configuring the Classpath](https://maven.apache.org/surefire-archives/surefire-3.5.5/maven-surefire-plugin/examples/configuring-classpath.html)
- [Apache Maven Shade Plugin — Resource Transformers](https://maven.apache.org/components/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Oracle Java API — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html)
- [Oracle Java API — Class](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html)
