# Main-Class, Class-Path, and Requirements for Running java -jar

## 1. Why Does Maven Build the JAR Successfully Yet `java -jar` Still Fails?

After running `mvn package`, Maven may create a file such as:

```text
target/manifest-classpath-demo-1.0.0.jar
```

However, **building a JAR successfully does not automatically mean the JAR is runnable via `java -jar`**. An ordinary JAR is simply a structured ZIP containing class files, resources, and metadata. For the Java launcher to know the **application entry point** and for the application to find **external libraries**, you must distinguish:

1. **`Main-Class`** in `META-INF/MANIFEST.MF`: specifies the fully qualified name of the class having a `public static void main(String[] args)` method.
2. **`Class-Path`** in the manifest: lists **relative paths/URLs** to dependency JARs or directories needed by the application class loader.
3. **Runtime JDK, JAR contents, actual libraries on disk, and distribution structure**: must all align with the metadata above.

The minimum requirements for `java -jar application.jar` to succeed depend on the application's code, though typically include:

- The JAR file is readable and has a valid manifest.
- The manifest has `Main-Class` pointing to a class that can actually be loaded.
- The class has a `main` method with a signature supported by the Java launcher.
- The Java runtime supports the bytecode/APIs used by the class and its dependencies.
- All required classes, resources, and libraries at runtime are found on the **effective classpath of the `-jar` invocation**.
- Configurations, files, environment settings, and services needed by the application exist at runtime.

**A `.jar` file does not automatically become a fat/uber JAR** just because you add `Main-Class`. `<dependencies>` in a Maven POM are used by Maven to construct the dependency graph; they **are not automatically packed into a plain JAR** created by the Maven Jar Plugin.

## 2. What Is the Manifest and Where Does It Live?

A JAR is fundamentally a ZIP archive following Java conventions. The manifest file lives at:

```text
META-INF/MANIFEST.MF
```

A minimal manifest for an application:

```text
Manifest-Version: 1.0
Main-Class: dev.lesson.launcher.App

```

The blank line after the main attributes terminates the main section per the manifest format. The `jar` tool and Maven Archiver normally emit the proper syntax and line endings, so **let them generate the manifest rather than hand-editing packaged files**.

With an external dependency library, it might also include:

```text
Manifest-Version: 1.0
Main-Class: dev.lesson.launcher.App
Class-Path: lib/commons-lang3-3.14.0.jar

```

**These are just three condensed key attributes.** An actual manifest may contain `Created-By`, `Build-Jdk-Spec`, or other entries; line order does not have to match the example. Long lines in a manifest can be *folded* per the JAR manifest format, so actual output may wrap onto the next line starting with a single space.

### Three Things Not to Do When Declaring `Main-Class`

- Do not write `Main-Class: App.java` — the manifest needs a **class name**, not a source filename.
- Do not write `Main-Class: dev/lesson/launcher/App.class` — use the **fully qualified binary class name** with dots, e.g., `dev.lesson.launcher.App`.
- Do not write `Main-Class: target/classes/dev/lesson/launcher/App` — a build path is not a class name.

If a project has multiple classes containing `main`, the manifest selects only **one primary entry point** for `java -jar` invocations. Other main classes can still be invoked via `java -cp ... fully.qualified.OtherMain` when the classpath is set properly.

## 3. What Does `Main-Class` Tell the Java Launcher?

A Java 17 class with a valid entry point:

```java
package dev.lesson.launcher;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("READY");
    }
}
```

Details that must match:

- Package is `dev.lesson.launcher`.
- Class is `App`.
- Fully qualified name is `dev.lesson.launcher.App`.
- The JAR contains entry `dev/lesson/launcher/App.class`.
- The `main` method is `public static void`, taking `String[]`; the JVM launcher can invoke the exact signature.
- `Main-Class` in the manifest is `dev.lesson.launcher.App`.

If a JAR contains this class yet lacks `Main-Class`, users can still run it via `-cp` and pass the main class explicitly. However, `java -jar` **does not know which class to pick**.

**Distinction:**

```bash
java -cp app.jar dev.lesson.launcher.App
```

specifies the main class name **on the command line**, whereas:

```bash
java -jar app.jar
```

reads the main class name **from `app.jar`'s manifest**.

## 4. Key Differences Between `-cp` and `-jar`

| Command | Where Is the Main Class Taken From? | Where Is the Application Classpath Taken From? |
| --- | --- | --- |
| `java -cp "app.jar:lib/*" dev.lesson.launcher.App` | Class argument after `-cp` | From `-cp`, plus manifest classpath mechanisms of loaded JARs where applicable |
| `java -jar app.jar` | `Main-Class` of `app.jar` | The specified JAR and valid manifest `Class-Path` entries |
| `java -cp "app.jar" dev.lesson.launcher.App` | Class argument | `app.jar`, extensible via manifests of JARs on the classpath |
| `java -jar app.jar first second` | Manifest | Same as `-jar`; `first second` are passed into `main(args)` |

**Key point:** with `java -jar`, **other classpath settings from `-cp`/`-classpath` or the `CLASSPATH` environment variable are not used by the Java launcher to supply user classes**. Therefore, the following command **is not a reliable way to add dependencies to a JAR run with `-jar`**:

```bash
java -cp "lib/*" -jar app.jar
```

According to Java launcher documentation, when `-jar` mode is selected, other classpath settings are ignored; fix the packaging, the manifest `Class-Path`, or use `-cp` with an explicit main class.

### Classpath Separators Differ from Manifest `Class-Path` Separators

On **Linux/macOS**, the separator for the `-cp` option is a colon:

```bash
java -cp "app.jar:lib/*" dev.lesson.launcher.App
```

On **Windows**, the separator for `-cp` is a semicolon:

```powershell
java -cp "app.jar;lib/*" dev.lesson.launcher.App
```

In the **manifest**, however:

```text
Class-Path: lib/a.jar lib/b.jar
```

URL entries are separated by **spaces**, not `:` or `;`. `Class-Path` in a manifest has its own format, not a literal string copied from `java -cp`.

### The `*` Wildcard Is Not Standard Manifest Syntax

The Java launcher supports `lib/*` in the `-cp` option to expand JARs inside a directory. **Do not rely on `Class-Path: lib/*` in a manifest as an equivalent**; manifest classpath entries must point to JARs/directories as valid URLs and are not processed like launcher wildcards.

When using Maven Jar Plugin with `<addClasspath>true</addClasspath>`, Maven Archiver writes specific dependency JAR names:

```text
Class-Path: lib/commons-lang3-3.14.0.jar
```

If there are multiple dependencies:

```text
Class-Path: lib/api-1.0.0.jar lib/util-2.0.0.jar
```

These are **two separate manifest examples**, not a single manifest with two `Class-Path` headers. There should be only **one `Class-Path` header** per the JAR specification.

## 5. Where Does `Class-Path` Point?

Manifest `Class-Path` uses relative URLs **relative to the location of the JAR containing the manifest**, not relative to the shell's current working directory by default.

Suppose you have:

```text
/opt/my-app/
├── manifest-classpath-demo-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

and the manifest inside the app JAR has:

```text
Main-Class: dev.lesson.launcher.App
Class-Path: lib/commons-lang3-3.14.0.jar
```

The Java launcher can locate the library at:

```text
/opt/my-app/lib/commons-lang3-3.14.0.jar
```

Even when run from another directory:

```bash
cd /tmp
java -jar /opt/my-app/manifest-classpath-demo-1.0.0.jar
```

**Classpath entries still resolve from the JAR's context**, not `/tmp/lib`. Provided the runtime and actual files are valid.

### What Happens If You Move or Copy Only the JAR?

If you only copy:

```text
/home/user/downloads/manifest-classpath-demo-1.0.0.jar
```

**without bringing the `lib/` directory**, the manifest still points to `lib/commons-lang3-3.14.0.jar` relative to the new location—where the file no longer exists. Java may load the main class, yet upon calling `org.apache.commons.lang3.StringUtils` a `NoClassDefFoundError` occurs.

Therefore, distribute **the JAR together with its dependent libraries in the right layout**, or build another suitable distribution artifact such as a fat JAR. **Changing `Class-Path` in the manifest alone neither creates libraries nor downloads them from a Maven repository at runtime.**

### Relative Paths and JAR Specification Notes

- Entries are **relative URLs** to JARs/directories; a JAR is not a shell script.
- Use `/` in manifest URL paths, even on Windows.
- Avoid file paths with spaces or characters needing URL escaping unless you control encoding rules.
- Avoid absolute/remote URLs or `../` escaping past the JAR's directory as a default distribution design; the specification imposes constraints and exceptions depending on code base.
- Unresolved/missing JAR entries may be ignored while building the classpath; class-loading errors may surface only when code actually uses that dependency.
- Match exact filenames, versions, and classifiers. `commons-lang3-3.13.0.jar` **does not substitute** for `commons-lang3-3.14.0.jar` when the manifest explicitly names version 3.14.0.

## 6. What Does Maven Do on `mvn package`?

With `jar` packaging, the Maven lifecycle typically runs these goals:

```text
process-resources  -> resources:resources
compile            -> compiler:compile
test-compile       -> compiler:testCompile
test               -> surefire:test
package            -> jar:jar
```

The Maven Jar Plugin packages `target/classes` and resources into the primary JAR. However, **by default it is not a “bundle all dependencies into one executable JAR” plugin**.

A POM having only:

```xml
<groupId>dev.lesson</groupId>
<artifactId>my-app</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
```

is an **illustrative POM snippet**, not a complete POM. It can produce `target/my-app-1.0.0.jar`, yet does not automatically supply `Main-Class`.

### Two Different Configuration Layers

1. `maven-jar-plugin` (via Maven Archiver): creates/customizes the **manifest** and packages the JAR itself.
2. `maven-dependency-plugin` or an equivalent distribution tool: **copies/places actual dependency JARs** at the paths referenced by the manifest's `Class-Path`.

Setting `<addClasspath>true</addClasspath>` in the Jar Plugin only generates the list of paths. It **does not copy dependencies into `lib/`**. Conversely, running the Dependency Plugin to copy JARs without generating the manifest classpath does not tell `java -jar` where to find dependencies either.

## 7. Full Java 17 Hands-On: Executable JAR + `lib/` Directory

This example uses an application depending on **Apache Commons Lang**. We will create:

- A plain application JAR with `Main-Class` and `Class-Path`.
- A `lib` directory containing the actual dependency JAR.
- A `java -jar` command that succeeds when **both parts are in place**.

**Requirements:** JDK 17+, Maven compatible with Compiler Plugin 3.13.0 and the plugin versions in the POM, with access to download Maven plugins and `commons-lang3:3.14.0` from Maven Central or a valid repository mirror.

### 7.1. Pre- and Post-Build Structure

Create only the source files:

```text
manifest-classpath-demo/
├── pom.xml
└── src/main/java/dev/lesson/launcher/App.java
```

After `mvn clean package`, Maven produces:

```text
manifest-classpath-demo/
├── pom.xml
├── src/main/java/dev/lesson/launcher/App.java
└── target/
    ├── classes/
    │   └── dev/lesson/launcher/App.class
    ├── lib/
    │   └── commons-lang3-3.14.0.jar
    └── manifest-classpath-demo-1.0.0.jar
```

`target/lib` contains the actual JAR. `Class-Path` will point to `lib/commons-lang3-3.14.0.jar` **relative to the JAR file's location in `target`**.

### 7.2. Complete POM — `manifest-classpath-demo/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>manifest-classpath-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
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
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
                <executions>
                    <execution>
                        <id>copy-runtime-libraries</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <outputDirectory>${project.build.directory}/lib</outputDirectory>
                            <includeScope>runtime</includeScope>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.launcher.App</mainClass>
                            <addClasspath>true</addClasspath>
                            <classpathPrefix>lib/</classpathPrefix>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Each piece has a specific job:

- `commons-lang3:3.14.0` is a **required runtime** dependency; its default scope is `compile`, so it is present on both compile and runtime classpaths.
- `maven.compiler.release=17` selects Java 17 language/API/bytecode target.
- Dependency Plugin goal `copy-dependencies` runs in **`prepare-package`**, before `package`, copying runtime-relevant dependencies from the Maven repository to `target/lib`. `includeScope=runtime` includes dependencies effective on the runtime classpath (typically both compile and runtime), not solely dependencies literally declared with `<scope>runtime</scope>`.
- Jar Plugin configures `Main-Class` via `<mainClass>`.
- `<addClasspath>true</addClasspath>` instructs Maven Archiver to emit `Class-Path` from the selected dependency classpath.
- `<classpathPrefix>lib/</classpathPrefix>` prepends `lib/` to dependency filenames in the manifest.
- The two plugins cooperate: **one stages library files**, **the other writes reference paths into the manifest**.

**Design note:** this demo has only one compile/runtime dependency and no transitive runtime libraries to copy; with multiple dependencies, the Dependency Plugin also handles transitives appropriately by default. When using other flatten/rename/classifier settings, ensure **copied library filenames match every manifest entry**.

### 7.3. Java Source — `src/main/java/dev/lesson/launcher/App.java`

```java
package dev.lesson.launcher;

import java.util.Arrays;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String message = StringUtils.capitalize("jar manifest works");
        System.out.println("MESSAGE=" + message);
        System.out.println("ARGS=" + Arrays.toString(args));
    }
}
```

Semantic check:

1. The class is packaged as `dev/lesson/launcher/App.class`.
2. The `main` method has the signature accepted by the Java launcher.
3. `StringUtils.capitalize` genuinely comes from **Commons Lang 3**; if the Commons Lang JAR is absent from the runtime classpath, the program fails when loading that dependent class.
4. `Arrays.toString(args)` lets us see arguments passed **after the JAR name** into `main`.

### 7.4. Building and Inspecting Generated Files

From inside `manifest-classpath-demo/`:

```bash
mvn -version
mvn -B -ntp clean package
```

If Maven plugin/dependency resolution and compile/package succeed, look for:

```text
target/manifest-classpath-demo-1.0.0.jar
target/lib/commons-lang3-3.14.0.jar
```

These are **expected file paths**, not Maven stdout. If only the app JAR appears without `target/lib`, check the `copy-runtime-libraries` execution, the `prepare-package` phase, and Dependency Plugin logs.

Inspect app JAR contents:

```bash
jar tf target/manifest-classpath-demo-1.0.0.jar
```

Look for entries:

```text
META-INF/MANIFEST.MF
dev/lesson/launcher/App.class
```

These are the entries **to look for in a longer output**, not the complete `jar tf` list.

**Do not expect `org/apache/commons/lang3/StringUtils.class` inside the app JAR:** that class resides in the separate dependency JAR `target/lib/commons-lang3-3.14.0.jar`. It is not embedded into the app JAR by the Maven Jar Plugin in this skinny JAR packaging approach.

### 7.5. Reading the Actual Manifest

On Linux/macOS with `unzip` installed:

```bash
unzip -p target/manifest-classpath-demo-1.0.0.jar META-INF/MANIFEST.MF
```

In the output, look for the key attributes:

```text
Main-Class: dev.lesson.launcher.App
Class-Path: lib/commons-lang3-3.14.0.jar
```

The actual manifest may add `Manifest-Version`, `Created-By`, or other attributes; line ordering may also differ.

If `unzip` is unavailable, you can use `jar xf` inside a **separate inspection directory** to avoid overwriting project files:

```bash
mkdir -p inspect-jar
cd inspect-jar
jar xf ../target/manifest-classpath-demo-1.0.0.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
cd ..
```

This snippet is **Bash/Linux/macOS**. On Windows PowerShell, use a temporary working directory and `jar xf` with appropriate paths; do not run `cat`/`mkdir -p` verbatim assuming POSIX commands.

If a manifest has long wrapped lines, read **continuation lines** per the specification rather than assuming a JAR name was split into two entries.

### 7.6. Running with `java -jar`: Expected Output

At the project root, after building:

```bash
java -jar target/manifest-classpath-demo-1.0.0.jar
```

**Exact stdout of the Java program:**

```text
MESSAGE=Jar manifest works
ARGS=[]
```

Run with two arguments:

```bash
java -jar target/manifest-classpath-demo-1.0.0.jar alpha beta
```

**Exact stdout:**

```text
MESSAGE=Jar manifest works
ARGS=[alpha, beta]
```

Because the code prints only the results of `StringUtils.capitalize` and `Arrays.toString(args)`, the output has no time, environment, or OS dependency under standard runtime conditions.

**Note:** the JVM may print separate errors/warnings to stderr if the environment is misconfigured; the two output blocks above are **program stdout when running successfully**, not a promise that every Maven/JVM invocation emits only those lines.

### 7.7. Running with `-cp` for Comparison

Linux/macOS, from the project root:

```bash
java -cp "target/manifest-classpath-demo-1.0.0.jar:target/lib/*" dev.lesson.launcher.App
```

Windows PowerShell:

```powershell
java -cp "target/manifest-classpath-demo-1.0.0.jar;target/lib/*" dev.lesson.launcher.App
```

When libraries are present, `main`'s stdout remains:

```text
MESSAGE=Jar manifest works
ARGS=[]
```

Here the main class name is passed **explicitly**; the `-cp` option supplies the app JAR and all `*.jar` files in `target/lib` via a wildcard supported by the Java launcher. Even though the app JAR has a manifest, this `-cp` launch **does not use `Main-Class` to choose the entry point**.

### 7.8. Verifying a Missing Library — Perform on a Copy

Copy the distribution pair `app.jar + lib/` to another test directory, then rename/move `lib/` away from its expected location **on the copy**. Do not break the original `target/` layout if CI relies on it.

When running:

```bash
java -jar manifest-classpath-demo-1.0.0.jar
```

and `lib/commons-lang3-3.14.0.jar` is missing, the program will **not complete successfully**. Typical error:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

Stacktrace/prefixes may vary by Java version. This proves **`Main-Class` is correct yet runtime dependency conditions are still unmet**.

Move the `lib` folder back next to the JAR and re-run `java -jar`. This sequence clearly demonstrates **the manifest only references files**; it does not contain or fetch them for you.

## 8. Pure JDK Example: `Main-Class` Without External Dependencies

To isolate the role of `Main-Class`, you can use the Java 17 `jar` tool without Maven or external libraries.

Create `manual/src/demo/Hello.java`:

```java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("HELLO=java -jar");
    }
}
```

On Linux/macOS (Bash), from the directory containing `manual/`:

```bash
mkdir -p manual/classes
javac --release 17 -d manual/classes manual/src/demo/Hello.java
jar --create --file manual/hello.jar --main-class demo.Hello -C manual/classes .
java -jar manual/hello.jar
```

**Exact stdout:**

```text
HELLO=java -jar
```

`jar --main-class demo.Hello` writes the entry point into the manifest. Because the program uses no external libraries, no manifest `Class-Path` is needed.

Check the manifest with `unzip -p manual/hello.jar META-INF/MANIFEST.MF` if `unzip` is available. It will typically show `Main-Class: demo.Hello`.

If you omit `--main-class demo.Hello` during packaging, `hello.jar` is still a valid JAR but lacks an entry point. Then `java -jar manual/hello.jar` may report `no main manifest attribute`, while:

```bash
java -cp manual/hello.jar demo.Hello
```

still runs because class `demo.Hello` is inside the JAR.

**Windows:** `javac`, `jar`, and `java` use similar syntax; adjust directory creation commands for PowerShell and use Windows paths if needed. JDK 17 tools accept forward-slash `/` paths in practice as well, without relying on Bash-style shell expansion.

## 9. Maven Jar Plugin: Where to Configure `Main-Class` Properly

Core POM snippet:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <configuration>
                <archive>
                    <manifest>
                        <mainClass>dev.lesson.launcher.App</mainClass>
                    </manifest>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **POM snippet** that belongs inside a complete `<project>`. It creates `Main-Class` yet **does not ensure dependencies are found**.

To add dependency paths:

```xml
<configuration>
    <archive>
        <manifest>
            <mainClass>dev.lesson.launcher.App</mainClass>
            <addClasspath>true</addClasspath>
            <classpathPrefix>lib/</classpathPrefix>
        </manifest>
    </archive>
</configuration>
```

Remember:

- `archive/manifest/mainClass` belongs to **Maven Jar Plugin / Maven Archiver**, not `maven-compiler-plugin`.
- `<addClasspath>true</addClasspath>` instructs Maven Archiver to list dependencies per classpath layout.
- `<classpathPrefix>lib/</classpathPrefix>` adjusts **path names in the manifest**; it does not change compiler output directories or create `lib/`.
- You need a separate step to stage **physical libraries with matching names and layout** so `java -jar` works on another machine.

### When to Use `<manifestEntries>`?

Maven Archiver also lets you add arbitrary manifest attributes:

```xml
<archive>
    <manifestEntries>
        <Implementation-Title>Manifest Classpath Demo</Implementation-Title>
        <Implementation-Version>1.0.0</Implementation-Version>
    </manifestEntries>
</archive>
```

This is only an **illustrative metadata snippet**; it does not create `Main-Class` if the corresponding configuration is absent. For standard launcher attributes like `Main-Class`/`Class-Path`, prefer Archiver's `<manifest>` API rather than manually adding duplicate headers via `manifestEntries`.

Avoid multiple `Class-Path` headers, conflicting manifest sources, or an old manifest template accidentally overwriting `Main-Class`.

## 10. Distinguishing Thin/Skinny JAR, Fat/Uber JAR, and Custom Launchers

| Packaging Type | What Does the Main JAR Contain? | How to Run | Notes |
| --- | --- | --- | --- |
| **Plain/skinny JAR** with manifest | App classes/resources, no merged dependency classes | `java -jar app.jar` if `Class-Path` points to external JARs | Must distribute `app.jar + lib/` |
| **Fat/uber JAR** | App classes plus merged/transformed dependency classes | `java -jar all.jar` if it has an entry point | Requires a packaging plugin like Shade/Assembly and handling duplicate resources |
| **Executable framework JAR** | May contain nested JARs and a custom launcher | `java -jar app.jar` per framework conventions | `Main-Class` typically points to a launcher, not necessarily a user class |
| **Non-executable library JAR** | API/classes for other projects | Normally **not** launched with `java -jar` | No `Main-Class` needed |

**The Maven Jar Plugin normally does not produce fat JARs.** If you need **a single file** carrying dependencies, consider the Maven Shade Plugin or an appropriate framework packaging plugin.

### Maven Shade Plugin Example (Illustrative Configuration Snippet)

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>dev.lesson.launcher.App</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is **not part of the skinny JAR demo POM in Section 7**. If switching to Shade, proactively design the new distribution artifact, exclude duplicate metadata/signature files where needed, merge service descriptors with suitable transformers, and re-run tests.

**A JAR containing nested `lib/*.jar` entries does not automatically cause the standard Java launcher to load those nested JARs.** Frameworks like Spring Boot use custom launchers/class loaders to solve that. Never create a ZIP with JARs inside and assume `java -jar` loads them automatically.

### Fat JARs Also Have Limitations

- Duplicate `META-INF/services`, license/notice files, resources, or classes may require merge strategies.
- Signed JAR metadata can become invalid when merged/transformed.
- Larger file sizes make replacing individual dependencies harder.
- Native libraries and module metadata may require special handling.
- Not every JAR “with `Main-Class`” can be assumed self-contained with all dependencies.

Choose a packaging format based on operations and deployment needs, not merely as a quick fix for `NoClassDefFoundError`.

## 11. How Maven Scopes Affect Runtime `Class-Path`

When Maven builds the dependency graph, each dependency has a scope. In our demo, `commons-lang3` defaults to `compile`, so it is used both at compile time and runtime.

| Scope | Typical Role in App | Expected at Runtime? |
| --- | --- | --- |
| `compile` | Library API used by main code | Yes |
| `runtime` | Driver/implementation needed at runtime | Yes |
| `provided` | API supplied by container/JDK/environment | Normally **not** distributed as an app runtime dependency |
| `test` | JUnit, test utilities | **No** for normal app runtime |
| `system` | Special local file path, discouraged | Hard to reproduce; avoid misusing |
| `import` | Used only inside `dependencyManagement` with POM type | Not a runtime JAR |

Not every dependency in `pom.xml` is listed in manifest `Class-Path`. A standalone `jar` needs the **entire relevant runtime dependency closure** to run properly, with neither extra JARs nor missing JARs from faulty copy/distribution config.

**Common scenario:** an application uses the JDBC API while the actual driver is only needed at runtime. If the driver dependency has scope `runtime`, Maven Jar Plugin/Maven Archiver and the `copy-dependencies` step must include that driver in the distribution layout.

### Transitive Dependencies

If `client.jar` pulls in `core.jar` through the dependency graph, running the app may require both. Use:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

to inspect the actual graph. Do not look only at direct dependencies declared in the POM and overlook transitive JARs. With a `lib/` layout holding all resolved runtime JARs, you can inspect the list with a command, yet **still compare the manifest against physical files**.

### Filename Collisions

Two different artifacts can share the same filename when flattened into `lib` (rare, though possible with different `groupId`s and matching `artifactId`/`version`). In that case `copy-dependencies` may overwrite/collide depending on config. Use a layout including `groupId` or an appropriate packaging/distribution plugin, and **align `classpathLayoutType` with copied filenames** rather than assuming flattening is always safe.

## 12. Verifying a Complete Distribution

A build that runs locally does not guarantee the artifact works when copied to another machine. Test an isolated **distribution directory**.

Suppose after building you put the files in:

```text
release/
├── manifest-classpath-demo-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

Run from anywhere using the path to the JAR:

```bash
java -jar release/manifest-classpath-demo-1.0.0.jar
```

Expected if the Java runtime is right and libraries are complete:

```text
MESSAGE=Jar manifest works
ARGS=[]
```

After zipping `release/`, **extract it into a clean directory on another machine/runner** and run it again. Never rely on the Maven local repository on a developer machine as an “invisible” runtime dependency: `java -jar` **does not read `~/.m2/repository` just because Maven built there**.

### Questions to Answer Before Delivering the Application

1. Is `META-INF/MANIFEST.MF` present?
2. Is `Main-Class: dev.lesson.launcher.App` exact?
3. Does the JAR contain `App.class` at the right package path?
4. Does `App.main(String[])` exist with the proper access modifiers?
5. Does `Class-Path` list all required library JARs accurately?
6. Are the external JARs real and located at the right relative paths from the app JAR?
7. Does the runtime JDK on the target machine support the class files' major version?
8. Are required environment variables, config files, native libs, certificates, and service endpoints in place?
9. Does running from a different directory break the app due to its own **relative application config paths**? (Distinguish app config paths from manifest classpath.)
10. Does the CI build run a smoke test against **the final artifact and actual distribution layout**, not just `target/classes`?

## 13. Troubleshooting: From Manifest to Classpath

| Message / Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `no main manifest attribute` | No suitable `Main-Class` | Check `META-INF/MANIFEST.MF`, Maven Jar Plugin config |
| `Could not find or load main class ...` | `Main-Class` points to wrong class, class missing from JAR, dependency load failure | Check FQCN, `jar tf`, `Class-Path`, stacktrace |
| `Main method not found in class...` | Class lacks valid `public static void main(String[] args)` | Fix class/entry point; rebuild |
| `NoClassDefFoundError` | Missing runtime dependency or class, sometimes due to failed static init | Locate missing class in actual JARs; inspect full cause chain |
| `ClassNotFoundException` | Code/class loader attempted to load a class that could not be found | Check class name, dependency scope, and runtime classpath |
| `UnsupportedClassVersionError` | Runtime JVM too old for app/dependency bytecode | Check `java -version`, `javap -verbose`, target release |
| `Invalid or corrupt jarfile` | Corrupted JAR, invalid format, wrong file type | Inspect actual JAR, rebuild/checksum |
| Build succeeds yet wrong library version runs | Manifest filename/`lib` layout mismatches copied version, duplicate classes | Compare manifest against files in `lib` and dependency tree |
| `java -cp ... Main` works, `java -jar` fails | Missing `Main-Class`, wrong manifest classpath, or different runtime layout | Compare explicit classpath with manifest |
| `java -jar` runs locally, fails in production | Missing lib/config, different runtime JDK, different paths/permissions | Test clean extracted distribution on target runtime |
| `java -cp lib/* -jar ...` still fails | `-jar` ignores other classpath settings | Fix manifest/lib or run `-cp` + main class |
| JAR contains `lib/*.jar` internally yet fails to load | Nested JARs are not opened automatically by standard class loader | Use framework launcher/packaging or Shade |
| Output works then breaks when changing `cwd` | App reads relative config files based on working directory | Fix config path resolution; do not confuse with manifest `Class-Path` |

### Practical Inspection Order

**Step 1 — JAR file and Java runtime:**

```bash
java -version
jar tf target/manifest-classpath-demo-1.0.0.jar
```

**Step 2 — manifest:**

```bash
unzip -p target/manifest-classpath-demo-1.0.0.jar META-INF/MANIFEST.MF
```

**Step 3 — runtime libraries:**

```bash
jar tf target/lib/commons-lang3-3.14.0.jar
```

Find `org/apache/commons/lang3/StringUtils.class`.

**Step 4 — direct invocation test:**

```bash
java -cp "target/manifest-classpath-demo-1.0.0.jar:target/lib/*" dev.lesson.launcher.App
java -jar target/manifest-classpath-demo-1.0.0.jar
```

The two commands above use the Bash separator; on Windows use `;` with `-cp`. If `-cp` works yet `-jar` fails, re-check `Main-Class` and `Class-Path`. If both fail, inspect actual dependencies/JDK/cause chain.

**Step 5 — inspect what Maven resolved:**

```bash
mvn help:effective-pom
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

The Maven dependency tree helps explain the build-time graph; it **does not replace** inspecting the released files.

## 14. Misconceptions to Avoid

**“Having `Main-Class` means all libraries are bundled.”** False. `Main-Class` only selects the entry point. The demo app requires external `lib/commons-lang3-3.14.0.jar`.

**“Maven brings dependencies along when I copy `app.jar`.”** False for skinny JARs. Copy the entire distribution or use a different packaging type.

**“`-DskipTests` gives the JAR a `Main-Class`.”** False. Test skipping plays no role in configuring the manifest. Maven Jar Plugin/Maven Archiver handles the entry point for this example JAR.

**“Setting `CLASSPATH` is enough for `java -jar` to find libraries.”** False under `-jar` launcher semantics: other classpath settings are ignored. Use manifest `Class-Path` or another launch mode.

**“`Class-Path: lib/*` works like `java -cp lib/*`.”** False. The `-cp` launcher wildcard is not reliable manifest `Class-Path` syntax.

**“Libraries are in `~/.m2/repository`, so `java -jar` finds them automatically.”** False. The Maven local repository is a Maven mechanism; the standard Java launcher does not infer a runtime dependency graph from a POM.

**“I only need `mvn package` to get an executable JAR.”** False. `jar` packaging builds a JAR by default, yet entry point/dependencies must be configured per distribution goals.

**“Spring Boot JARs have nested dependencies, so any JAR can do that.”** False. Boot's custom launcher/packaging handles nested JAR class loading; standard `java -jar` does not automatically open arbitrary nested JARs.

**“`Class-Path` resolves from the directory where the terminal is open.”** False. It resolves relative to **the JAR containing the manifest**. The application's own config paths might resolve from the working directory; do not conflate the two.

**“As long as app classes target Java 17, every dependency runs on Java 17.”** Not guaranteed. The runtime must be able to load the bytecode of **all dependencies** actually used.

## 15. When to Use Which Packaging Approach?

### A. Simple CLI Tool, No External Dependencies

Only `Main-Class` is needed. Use Maven Jar Plugin or the JDK's `jar --create --main-class`. `Class-Path` is unnecessary if there are no external libs and the runtime JDK already includes required APIs.

### B. Small App with a Few Libraries, Wanting Easy Per-JAR Upgrades

The `app.jar + lib/` layout with manifest `Class-Path` makes sense. Use Maven Jar Plugin `mainClass/addClasspath/classpathPrefix` together with Dependency Plugin or distribution packaging. Individual JARs can be swapped in a controlled way, **provided versions/names/paths match**.

### C. Program Distributed as “One Single JAR File”

Consider Shade Plugin with a manifest transformer. Thoroughly test resources/services/duplicate classes. A single file is convenient to distribute yet does not guarantee all native/runtime dependencies are fully bundled.

### D. Framework App with a Specialized Launcher

Use the framework's official packaging plugin (e.g., Spring Boot). Manifest `Main-Class` may point to a launcher class, while the application main class sits in another attribute per framework convention. Do not apply skinny JAR manifest edits that break the launcher.

### E. Production Service in a Container

You can use an app JAR with `lib`, a fat JAR, a modular launch, or a native image depending on operational workflows. What matters is that **the container image contains a matching JDK/JRE, the right artifact, and complete dependencies**, and that the smoke test runs **the exact command** production will execute.

## 16. Self-Check Exercises

**Q1:** A JAR has `dev/lesson/launcher/App.class` and a valid `main`, yet the manifest lacks `Main-Class`. Will `java -jar` run?

**Answer:** Not with the standard launcher: it needs an entry point in the manifest. You can run `java -cp app.jar dev.lesson.launcher.App` if the classpath is sufficient.

**Q2:** The manifest has a valid `Main-Class` and `Class-Path: lib/a.jar`. What happens if the actual file is in `libs/a.jar`?

**Answer:** `Class-Path` points to the wrong path; if the app uses a class from `a.jar`, `NoClassDefFoundError` may occur. Fix the layout or the manifest so they match.

**Q3:** You run from `/tmp` with `java -jar /opt/apps/app.jar`. Where does `Class-Path: lib/a.jar` point?

**Answer:** Relative to the JAR file location: `/opt/apps/lib/a.jar`, not `/tmp/lib/a.jar`.

**Q4:** `java -cp "app.jar:lib/*" demo.Main` succeeds, yet `java -cp "lib/*" -jar app.jar` still misses dependencies. Why?

**Answer:** In `-jar` mode, the Java launcher ignores other classpath settings. You need a proper manifest `Class-Path` or `-cp` with an explicit main class.

**Q5:** Does `<addClasspath>true</addClasspath>` in Maven Jar Plugin copy library JARs to `target/lib`?

**Answer:** No. It writes manifest `Class-Path`; copying is handled by the Dependency Plugin, a distribution plugin, or another packaging step.

**Q6:** Does `java -jar` need manifest `Class-Path` for an app with no external libraries?

**Answer:** Not required. It only needs a valid entry point along with a suitable runtime and the program's own resources.

**Q7:** Need “a single runnable file” while dependencies currently sit in external `lib`. What are the options?

**Answer:** Use a fat/uber JAR with a tool like Maven Shade Plugin or a framework launcher, while checking merged resources and runtime compatibility; do not assume the plain Jar Plugin handles this automatically.

**Q8:** `jar tf` shows `META-INF/MANIFEST.MF`, yet `java -jar` reports no main manifest attribute. Why?

**Answer:** Having a manifest file does not mean the manifest has a **valid `Main-Class`**. You must read the manifest contents, not just check file existence.

## 17. Checklist Before Delivering a JAR to Run with `java -jar`

- [ ] `META-INF/MANIFEST.MF` is present with `Main-Class` set to the exact class name.
- [ ] The main class actually exists inside the JAR and has `public static void main(String[] args)`.
- [ ] Did not confuse `.java`, `.class`, or slash paths with a fully qualified class name.
- [ ] Identified whether the app is a skinny JAR, fat JAR, or specialized launcher.
- [ ] If a skinny JAR has external libraries, manifest `Class-Path` has matching entries.
- [ ] `Class-Path` entries use relative URL paths, space-separated, without abusing wildcards.
- [ ] Actual JARs are distributed alongside the app JAR with matching layout, names, and versions.
- [ ] Runtime libraries include required transitives, without unwanted `test` dependencies.
- [ ] Maven build pins appropriate Compiler/Jar/Dependency plugin versions.
- [ ] Did not expect `<addClasspath>` to copy libraries automatically.
- [ ] Did not expect `-cp` or `CLASSPATH` to supplement the classpath under `-jar`.
- [ ] Built cleanly and tested `java -jar` from a different directory using the final distribution artifact.
- [ ] Inspected the actual manifest via `unzip -p`/`jar xf` in a safe location.
- [ ] Used `jar tf` to verify `App.class` and dependency JAR entries.
- [ ] Checked that the target JDK/JRE is new enough for application and dependency bytecode.
- [ ] Kept config files/secrets in appropriate places without accidentally embedding credentials in the JAR/manifest.
- [ ] CI has a smoke test extracting the entire distribution and running the expected production command.

**Conclusion:** `Main-Class` specifies **the startup class**, `Class-Path` in the manifest specifies **external libraries/directories relative to the JAR**, and `java -jar` is **a launch mode that reads the manifest** and does not use `-cp/CLASSPATH` as an additional classpath. With Maven, **the Jar Plugin creates the manifest, and the Dependency Plugin (or another packaging step) puts the actual libraries in the right place**. Only when the manifest, class files, runtime libraries, and JVM all align will `java -jar` run successfully.

## Official Documentation

- [Java 17 — java launcher command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Java 17 — JAR File Specification: Main-Class and Class-Path](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html)
- [Apache Maven JAR Plugin — Manifest customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html)
- [Apache Maven Archiver — Set Up The Classpath](https://maven.apache.org/shared/maven-archiver/examples/classpath.html)
- [Apache Maven Dependency Plugin — Copy project dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-project-dependencies.html)
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
