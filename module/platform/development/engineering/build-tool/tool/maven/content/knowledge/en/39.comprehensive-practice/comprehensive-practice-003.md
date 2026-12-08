# Creating a Version Conflict and Resolving It with Dependency Management in Maven

## 1. Objectives of This Comprehensive Practice

Maven can pull in **two intermediate libraries** that share a common underlying library, but at **two different versions**. The danger is that a project can **compile cleanly** yet fail at runtime with `NoSuchMethodError` because the actual classpath only holds the older version, while one library was compiled against the newer API.

This lesson creates a conflict using **self-written projects**, rather than relying on a public library whose dependency graph happens to change over time. You will:

1. Create `formatter-core` version **1.0.0** with a basic method.
2. Create `formatter-core` version **2.0.0** preserving the old API and adding a new method.
3. Create `legacy-client` depending on `formatter-core:1.0.0`.
4. Create `modern-client` depending on `formatter-core:2.0.0`.
5. Create `demo-app` depending on **`legacy-client` first, `modern-client` second**.
6. Read `dependency:tree` to see Maven pick **`formatter-core:1.0.0`** via nearest definition, preferring the earlier declaration at equal depth.
7. Run the application and observe the runtime **`NoSuchMethodError`** when `modern-client` calls an API present only in 2.0.0.
8. Add `<dependencyManagement>` to the app to **centrally manage `formatter-core:2.0.0`**.
9. Rebuild, and inspect the dependency graph and stdout after the fix.
10. Cover early detection techniques and cases where forcing a version arbitrarily is unsafe.

The example targets **Maven 3.9.x, JDK 17+**. You do not need any third-party library to create the conflict, though Maven still needs to download build plugins from a configured repository. If you already have a Maven Wrapper, you can replace `mvn` with `./mvnw`; this lesson does not generate Wrapper files.

**Core takeaway:** choosing the right version is not merely to "clear a conflict warning," but to **satisfy the ABI/API that all consumers actually require**.

## 2. Correctly Identifying a Version Conflict

A dependency graph scenario:

~~~text
demo-app:1.0.0
├── legacy-client:1.0.0
│   └── formatter-core:1.0.0
└── modern-client:1.0.0
    └── formatter-core:2.0.0
~~~

This represents **two version requests for the same coordinates `org.example.conflict:formatter-core`**. When scope/type/classifier match, Maven dependency mediation typically selects only **one version** for the project classpath, rather than letting both versions coexist with identical classes/packages for the JVM to choose arbitrarily.

Do not confuse a version conflict with other cases:

- Two artifacts with **different groupId/artifactId** containing identically named classes: duplicate classes; `dependencyManagement` for one GAV does not necessarily resolve this.
- Two modules with the **same artifactId but different groupId**: not the same coordinates; Maven can select both.
- A `test`-scope dependency does not appear in production runtime by default.
- A Maven **plugin dependency** lives on a separate plugin classpath; project `dependencyManagement` does not directly manage a plugin's transitive classpath.
- A project failing with HTTP 401, 404, or `.lastUpdated`: that can be a resolution/repository failure, not version mediation.
- `NoClassDefFoundError` and `ClassNotFoundException` indicate missing classes; `NoSuchMethodError` commonly relates to ABI mismatch, though actual bytecode/classpath must still be checked.

The lesson uses package name `org.example.conflict` to make the dependency tree easy to follow, **not coordinates of an artifact on Maven Central**.

## 3. Which Version Does Maven Choose? Two Key Rules

Per the Apache Maven Dependency Mechanism:

**Rule 1 — nearest definition:** Among paths from the project to the same artifact, Maven picks the version appearing at the **shortest depth** (closest to the project).

**Rule 2 — first declaration wins:** If paths have equal depth, the branch declared **earlier** in the relevant dependency order wins. This is why the order of `legacy-client` and `modern-client` in the demo POM affects the selected version.

Example with two 2-edge branches:

~~~text
demo-app
├── legacy-client          depth 1
│   └── formatter-core:1.0 depth 2
└── modern-client          depth 1
    └── formatter-core:2.0 depth 2
~~~

Because `legacy-client` is declared first, Maven selects `formatter-core:1.0.0` under the equal-depth rule. That **does not mean 1.0.0 is newer, safer, or more appropriate**. Maven mediation is a graph resolution rule, not a runtime compatibility checker.

Another example:

~~~text
demo-app
├── formatter-core:2.0.0      depth 1
└── legacy-client:1.0.0       depth 1
    └── formatter-core:1.0.0  depth 2
~~~

The **direct 2.0.0** version is chosen because it is closer to the project, regardless of order relative to the deeper transitive branch. However, declaring a direct dependency solely to force a version carries its own contract implications, examined in Section 28.

## 4. How Does `dependencyManagement` Change the Selection Rules?

`<dependencyManagement>` manages **default version/scope/exclusions for project dependencies that are used**, especially versions of **transitive** dependencies, and per the Maven guide **takes precedence over dependency mediation for transitive dependencies**.

When the app declares:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Maven applies version **2.0.0** to `formatter-core` appearing in the client branches before resolving the app's dependency graph. The app still will not download `formatter-core` if **no branch depends on it**: `dependencyManagement` **manages**, while `dependencies` **declares usage**.

**Important:** a direct dependency with an explicit version in the app itself should not be assumed to be unconditionally overridden by `dependencyManagement`. Explicit direct declarations have their own precedence; check effective POM/`dependency:tree`. In the demo, the app **does not** declare `formatter-core` directly, so the version-management mechanism for transitive dependencies is clearly observed.

## 5. Workspace Structure and Why Five Independent Projects Are Used

We create:

~~~text
maven-version-conflict/
├── formatter-v1/
│   ├── pom.xml
│   └── src/main/java/org/example/conflict/Formatter.java
├── formatter-v2/
│   ├── pom.xml
│   └── src/main/java/org/example/conflict/Formatter.java
├── legacy-client/
│   ├── pom.xml
│   └── src/main/java/org/example/legacy/LegacyClient.java
├── modern-client/
│   ├── pom.xml
│   └── src/main/java/org/example/modern/ModernClient.java
└── demo-app/
    ├── pom.xml
    └── src/main/java/org/example/app/Main.java
~~~

**Important to understand:** the two directories `formatter-v1` and `formatter-v2` share the **same groupId/artifactId** but have **different versions**. They are **two independent projects to build/install**, not a multi-module reactor where you run `mvn install` from the root directory. The root directory **has no POM** in this example. We install the two versions sequentially into the same dedicated local Maven repository, accurately simulating two published artifact releases.

The other modules also build independently because we want client 1.0.0 compiled **for real** against v1's API, and client 2.0.0 against v2's API. If everything recompiled together against a single formatter version, you could not reproduce the ABI mismatch demonstrated in this lesson.

## 6. Prerequisites and Isolated Local Repository

Check versions:

~~~bash
mvn -version
java -version
~~~

Maven 3.9.x and JDK 17+ are required. The Maven runtime may run on another compatible JDK, but the illustrative POMs use `maven.compiler.release=17`, so the compiler must have a toolchain/JDK supporting Java 17.

To avoid polluting the main `~/.m2/repository` with demo artifacts, all Maven commands in this lesson use the **same dedicated repo**. Linux/macOS Bash, run from `maven-version-conflict`:

~~~bash
REPO="$PWD/.demo-m2"
~~~

PowerShell, also from the root directory:

~~~powershell
$repo = Join-Path (Get-Location) ".demo-m2"
~~~

Use this exact `REPO` or `$repo` variable in all commands. If you change the repo path mid-way through the steps, Maven may report `Could not find artifact` because a client was installed in cache A while the app is using cache B — that is a **cache/registry error**, not a dependency conflict.

The first build may need internet access to download the Maven Compiler, JAR, Install, and Dependency plugins. Do not pass `-o` immediately when the cache is empty.

## 7. `formatter-core` v1.0.0: Complete POM

Create `formatter-v1/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>formatter-core</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Formatter API v1 Demo</name>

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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a pure Java library POM with no external runtime dependencies. `groupId:artifactId:version=org.example.conflict:formatter-core:1.0.0` causes Maven to install:

~~~text
.demo-m2/org/example/conflict/formatter-core/1.0.0/
    formatter-core-1.0.0.pom
    formatter-core-1.0.0.jar
~~~

The path illustrates the Maven repository layout. Do not assume the two files exist prior to running `install` successfully.

## 8. `formatter-core` v1.0.0: Old Java API

Create `formatter-v1/src/main/java/org/example/conflict/Formatter.java`:

~~~java
package org.example.conflict;

public final class Formatter {

    private Formatter() {
    }

    public static String decorate(String name) {
        return "Hello, " + name;
    }
}
~~~

The v1 class has only **one public static method** that clients use:

~~~java
Formatter.decorate("Maven")
~~~

Return value:

~~~text
Hello, Maven
~~~

There is no `decorateLoud(String)` method in v1. This is the **technical root cause** of the runtime failure in the later step when the JVM loads `Formatter.class` from the v1 JAR while `modern-client` tries to link a method that exists only in the v2 JAR.

Do not change the package or class name between the two versions, so the conflict on the same class/API is genuinely demonstrated.

## 9. `formatter-core` v2.0.0: Complete POM

Create `formatter-v2/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>formatter-core</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>
    <name>Formatter API v2 Demo</name>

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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Note that both v1 and v2 POMs have the **same** `groupId` and `artifactId`, differing only in `version`. Do not arbitrarily rename v2 to `formatter-core2` when the goal is observing Maven conflict mediation: changing `artifactId` makes Maven treat it as **different** coordinates, and the graph is no longer two versions of one artifact.

## 10. `formatter-core` v2.0.0: Keep Old API, Add New API

Create `formatter-v2/src/main/java/org/example/conflict/Formatter.java`:

~~~java
package org.example.conflict;

import java.util.Locale;

public final class Formatter {

    private Formatter() {
    }

    public static String decorate(String name) {
        return "Hello, " + name;
    }

    public static String decorateLoud(String name) {
        return "Hello, " + name.toUpperCase(Locale.ROOT) + "!";
    }
}
~~~

V2 **preserves** `decorate(String)` from v1 and **adds** `decorateLoud(String)`. Consequently, `legacy-client` compiled against v1 can still call `decorate` when running with v2, at least for this small example API.

If called:

~~~java
System.out.println(Formatter.decorate("Maven"));
System.out.println(Formatter.decorateLoud("Maven"));
~~~

when the class is loaded from the **v2** JAR, the stdout of those **two calls** is:

~~~text
Hello, Maven
Hello, MAVEN!
~~~

This is an API usage snippet, not a standalone Java `Main`. With v1, the second call **cannot compile** if only the v1 API is on the compile classpath. If code was compiled against v2 but runtime loads v1, the error appears when the JVM performs method linkage.

**Why choose a backward-compatible v2?** So that the `dependencyManagement=2.0.0` solution later on is **valid**. In real systems, a major version might remove/change methods, alter behavior, or require a newer JDK; in that case forcing the newer version does not necessarily resolve the conflict.

## 11. `legacy-client`: Complete POM Depending on `formatter` v1

Create `legacy-client/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`legacy-client` declares `formatter-core:1.0.0` directly. It has no parent/BOM/dependencyManagement altering the version when building the client itself, so its compiler only needs the v1 API.

The default `compile` scope makes `formatter-core:1.0.0` a **transitive dependency** when the app consumes `legacy-client:1.0.0`, unless the app manages/excludes it or scope/optional changes the conditions.

## 12. `legacy-client`: Complete Source Code

Create `legacy-client/src/main/java/org/example/legacy/LegacyClient.java`:

~~~java
package org.example.legacy;

import org.example.conflict.Formatter;

public final class LegacyClient {

    private LegacyClient() {
    }

    public static String render(String name) {
        return "legacy=" + Formatter.decorate(name);
    }
}
~~~

`LegacyClient.render("Maven")` returns:

~~~text
legacy=Hello, Maven
~~~

This client only calls `decorate(String)`, which exists in **both v1 and v2** of the demo. Keeping this method allows the app, once switched to v2, to keep running the legacy code without rebuilding the client source.

In real projects, however, binary compatibility can be more complex: method signatures, exceptions, class hierarchy, bytecode target, service providers, resource names, and runtime behavior must all be verified rather than inferred from a simple example.

## 13. `modern-client`: Complete POM Depending on `formatter` v2

Create `modern-client/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>modern-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
            <version>2.0.0</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Read carefully:** `modern-client` has **its own version 1.0.0**, while depending on `formatter-core:2.0.0`. Do not confuse the client's version with the underlying library's version.

`modern-client` must be compiled after `formatter` v2 has been installed in the local repo used by the Maven invocation.

## 14. `modern-client`: Code Calling an API Present Only in v2

Create `modern-client/src/main/java/org/example/modern/ModernClient.java`:

~~~java
package org.example.modern;

import org.example.conflict.Formatter;

public final class ModernClient {

    private ModernClient() {
    }

    public static String render(String name) {
        return "modern=" + Formatter.decorateLoud(name);
    }
}
~~~

`Formatter.decorateLoud` **does not exist** in formatter v1. When building `modern-client` against the proper formatter v2, the Java compiler emits bytecode calling the method signature:

~~~text
org.example.conflict.Formatter.decorateLoud(java.lang.String)
    -> java.lang.String
~~~

If at runtime `Formatter.class` is instead loaded from v1, the JVM fails to find the matching method, throwing `java.lang.NoSuchMethodError`. This is a classic example of a **binary linkage failure** caused by a transitive version conflict.

Do not "fix" `modern-client` code by removing the v2 call just to avoid the exception; the goal is fixing the **resolved runtime classpath** to satisfy the compiled library.

## 15. `demo-app` Before the Fix: Complete POM, Order Intentionally Causing Conflict

Create `demo-app/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>demo-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>legacy-client</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>modern-client</artifactId>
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
~~~

**Note the order:** `legacy-client` is declared before `modern-client`. Both formatter branches have depth **2 edges** from the app, so v1 wins under **first declaration wins**.

The app has **no direct formatter dependency**, **no `dependencyManagement`**, and no imported BOM. This lets you observe default dependency mediation without interference from other dependency management mechanisms.

**Do not change versions or order** at this step; you need to observe the failure first.

## 16. `demo-app`: Complete `Main.java` Source

Create `demo-app/src/main/java/org/example/app/Main.java`:

~~~java
package org.example.app;

import org.example.legacy.LegacyClient;
import org.example.modern.ModernClient;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(LegacyClient.render("Maven"));
        System.out.println(ModernClient.render("Maven"));
    }
}
~~~

The app only calls the **APIs of the two clients**, without importing `Formatter` directly. Hence the Java compiler does not need to check `decorateLoud` inside `modern-client`'s bytecode when compiling the app's `Main`. A project can build a JAR successfully before runtime class loading/linkage hits the missing method.

This is not an executable JAR: the POM neither creates a `Main-Class` manifest nor bundles dependencies. The lesson runs via `java -cp` with `target/classes` and the separately copied runtime JARs.

## 17. Building and Installing in the Right Order into the Shared Cache

On **Bash/Linux/macOS**, from the `maven-version-conflict` root directory, using `REPO` from Section 6:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f formatter-v1/pom.xml clean install
mvn -B -ntp -Dmaven.repo.local="$REPO" -f formatter-v2/pom.xml clean install
mvn -B -ntp -Dmaven.repo.local="$REPO" -f legacy-client/pom.xml clean install
mvn -B -ntp -Dmaven.repo.local="$REPO" -f modern-client/pom.xml clean install
~~~

Each command must finish successfully before running the next. The order matters:

- V1 and V2 are installed as two versions into the same local repository.
- `legacy-client` compiles against the v1 dependency.
- `modern-client` compiles against the v2 dependency.
- The app can then resolve both clients and their corresponding transitive dependencies.

If you run `modern-client install` before `formatter-v2 install`, you may see `Could not find artifact org.example.conflict:formatter-core:2.0.0`. That is an **uninstalled artifact**, not the nearest-definition conflict in the app.

### PowerShell on Windows

If using PowerShell, use `$repo` declared earlier:

~~~powershell
mvn -B -ntp "-Dmaven.repo.local=$repo" -f formatter-v1/pom.xml clean install
mvn -B -ntp "-Dmaven.repo.local=$repo" -f formatter-v2/pom.xml clean install
mvn -B -ntp "-Dmaven.repo.local=$repo" -f legacy-client/pom.xml clean install
mvn -B -ntp "-Dmaven.repo.local=$repo" -f modern-client/pom.xml clean install
~~~

These four invocations must not be run concurrently on the first build, because a client may request its dependency before that dependency has been installed.

## 18. Confirming Both Versions Are Actually Installed

Expected paths in the local repository:

~~~text
.demo-m2/org/example/conflict/
├── formatter-core/
│   ├── 1.0.0/
│   │   ├── formatter-core-1.0.0.jar
│   │   └── formatter-core-1.0.0.pom
│   └── 2.0.0/
│       ├── formatter-core-2.0.0.jar
│       └── formatter-core-2.0.0.pom
├── legacy-client/1.0.0/
│   ├── legacy-client-1.0.0.jar
│   └── legacy-client-1.0.0.pom
└── modern-client/1.0.0/
    ├── modern-client-1.0.0.jar
    └── modern-client-1.0.0.pom
~~~

The clients' `.pom` files are crucial: they record the **original dependency version** that Maven reads when the app resolves its transitive graph. If you only copy JARs manually into `target` without installing the POMs, you lack the metadata needed to reproduce Maven dependency mediation.

Check on Bash:

~~~bash
ls "$REPO/org/example/conflict/formatter-core/1.0.0"
ls "$REPO/org/example/conflict/formatter-core/2.0.0"
~~~

With PowerShell:

~~~powershell
Get-ChildItem (Join-Path $repo "org/example/conflict/formatter-core/1.0.0")
Get-ChildItem (Join-Path $repo "org/example/conflict/formatter-core/2.0.0")
~~~

If a POM/JAR is missing, go back and run `mvn install` on the right producer; do not edit `demo-app/pom.xml` to mask a missing artifact error.

## 19. Analyzing `dependency:tree` Before Running

From the workspace root in Bash:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree \
  -Dverbose
~~~

One-line PowerShell:

~~~powershell
mvn -B -ntp "-Dmaven.repo.local=$repo" -f demo-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose
~~~

Plugin version `3.8.1` supports `verbose=true` to show nodes omitted due to conflict depending on serializer capability. Formatting/log prefixes may differ across plugin versions, so this is an **expected semantic diagram**, not a verbatim console log:

~~~text
org.example.conflict:demo-app:jar:1.0.0
+- org.example.conflict:legacy-client:jar:1.0.0:compile
|  \- org.example.conflict:formatter-core:jar:1.0.0:compile   <-- selected
\- org.example.conflict:modern-client:jar:1.0.0:compile
   \- org.example.conflict:formatter-core:jar:2.0.0:compile   <-- omitted for conflict
~~~

Maven chooses `formatter` v1 because **both branches are at equal depth and `legacy-client` comes first**. Without `-Dverbose`, the omitted branch may not clearly appear, leading beginners to think `modern-client` does not require v2.

To filter for a specific artifact:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree \
  -Dverbose -Dincludes=org.example.conflict:formatter-core
~~~

`-Dincludes` restricts displayed nodes; to see the full paths from the clients, inspect the unfiltered tree first.

## 20. Building the App Before the Fix: Compiling Successfully Does Not Prove Runtime Correctness

Build `demo-app` and copy **only runtime dependencies** into project target:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  clean package \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies \
  -DincludeScope=runtime
~~~

Bash can copy multiple lines as above; in PowerShell on one line:

~~~powershell
mvn -B -ntp "-Dmaven.repo.local=$repo" -f demo-app/pom.xml clean package org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
~~~

If all producer JARs/POMs are installed, the app builds successfully even though `formatter` v1 will cause a runtime error. `copy-dependencies` copies the resolved runtime classpath, so at this step `demo-app/target/dependency` is expected to contain:

~~~text
formatter-core-1.0.0.jar
legacy-client-1.0.0.jar
modern-client-1.0.0.jar
~~~

The v2 JAR may still **exist in the local repository**, yet **it is not in the resolved app runtime copy**. This is the boundary between "artifact downloaded" and "artifact selected for the project."

Run `clean package` before `copy-dependencies` to avoid leftover `formatter` v2 files from a previous run inside `target/dependency` clouding the demo.

## 21. Running the App Before the Fix: Observing `NoSuchMethodError`

Bash/Linux/macOS from workspace root:

~~~bash
java -cp "demo-app/target/classes:demo-app/target/dependency/*" \
  org.example.app.Main
~~~

PowerShell/CMD on Windows:

~~~powershell
java -cp "demo-app\target\classes;demo-app\target\dependency\*" org.example.app.Main
~~~

The first call uses the old API present in `formatter` v1. **Expected stdout line before the program crashes:**

~~~text
legacy=Hello, Maven
~~~

Then the JVM throws an error similar to:

~~~text
Exception in thread "main" java.lang.NoSuchMethodError:
  'java.lang.String org.example.conflict.Formatter.decorateLoud(java.lang.String)'
~~~

The above is an **illustrative summary excerpt**. Actual stack traces and `.java` line numbers depend on files, JDK, and environment; do not fabricate a full stack trace. The Java process exits with a non-zero status. Do not claim this as a test run actually executed in the learner's workspace — this is the **expected result based on bytecode and dependency graph**.

Why does it happen? `ModernClient.class` was compiled against version 2's `Formatter.decorateLoud`, whereas the Java runtime classpath contains only `Formatter.class` from `formatter-core` **1.0.0**, which lacks that method.

This is a **binary compatibility** failure, not Maven failing to compile Java.

## 22. Inspecting the Exact JAR/Class with JDK Tools

To check method signatures inside each formatter JAR, use `javap` — a read-only class inspection tool that does not modify artifacts:

~~~bash
javap -classpath "$REPO/org/example/conflict/formatter-core/1.0.0/formatter-core-1.0.0.jar" \
  org.example.conflict.Formatter
~~~

For V2:

~~~bash
javap -classpath "$REPO/org/example/conflict/formatter-core/2.0.0/formatter-core-2.0.0.jar" \
  org.example.conflict.Formatter
~~~

Expected relevant signatures:

~~~text
V1: public static java.lang.String decorate(java.lang.String);
V2: public static java.lang.String decorate(java.lang.String);
V2: public static java.lang.String decorateLoud(java.lang.String);
~~~

This is a **description of the method lines**, not the complete `javap` output; the tool also displays the class constructor and flags depending on the JDK.

You can also inspect the files created by `copy-dependencies`, or run `jar tf`:

~~~bash
jar tf "$REPO/org/example/conflict/formatter-core/1.0.0/formatter-core-1.0.0.jar"
~~~

Make sure the JAR contains `org/example/conflict/Formatter.class` with no unintended relocation/shading. **If the runtime classpath contains multiple JARs both holding `Formatter.class`** due to fat-JAR/shading or leftover copied files, the error may differ and require separate classloading analysis; this demo avoids that via `clean` and having only one resolved formatter JAR.

## 23. Main Fix Step: Adding `dependencyManagement` in the App

Do not modify the POMs of `legacy-client`/`modern-client`. Only open `demo-app/pom.xml` and **insert one block** **directly under `<project>`**, for instance after `<properties>` and **before `<dependencies>`**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Because the app receives `formatter-core` **transitively** through the clients, this block manages the version to **2.0.0** at the consumer project. This is the core lesson: **there is no need to modify the POMs of the two already-published libraries**, yet the app selects a runtime version satisfying both APIs, thanks to v2 preserving v1's method.

Do not add `formatter-core` to `<dependencies>` just to "make sure the plugin sees it": that would be a **direct dependency**, a different mechanism; we want to clearly demonstrate `dependencyManagement`.

### Expected Git Diff

~~~diff
 <properties>
     <maven.compiler.release>17</maven.compiler.release>
     <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
 </properties>
+
+<dependencyManagement>
+    <dependencies>
+        <dependency>
+            <groupId>org.example.conflict</groupId>
+            <artifactId>formatter-core</artifactId>
+            <version>2.0.0</version>
+        </dependency>
+    </dependencies>
+</dependencyManagement>

 <dependencies>
~~~

The diff snippet is a **simulation of the configuration to insert**, not output from an executed Git command. `groupId/artifactId/version` must match `formatter-core`'s coordinates in both clients.

## 24. Complete App POM After the Fix

To avoid misplacing XML tags, here is the **complete `demo-app/pom.xml` after the fix**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.conflict</groupId>
    <artifactId>demo-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.example.conflict</groupId>
                <artifactId>formatter-core</artifactId>
                <version>2.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>legacy-client</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>modern-client</artifactId>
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
~~~

Everything else stays untouched: app version, client ordering, source files. Comparing baseline and after: **only the `<dependencyManagement>` block was added**. This proves causality without changing multiple factors at once.

If a parent POM already has `dependencyManagement` with a different formatter version, the child's managed version takes precedence per Maven rules; always check the effective POM of the real project.

## 25. Rebuilding, Inspecting the Dependency Tree, and Output After the Fix

Bash from root, keeping the same `REPO` variable:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree \
  -Dverbose
~~~

Semantic tree after the fix:

~~~text
demo-app
+- legacy-client:1.0.0
|  \- formatter-core:2.0.0   (managed from 1.0.0)
\- modern-client:1.0.0
   \- formatter-core:2.0.0  (other path may be omitted as duplicate)
~~~

**This is an illustrative diagram**, without guaranteeing that `dependency:tree`'s text output shows the exact parenthetical wording. What must be verified is **resolved `formatter-core` version 2.0.0**, no longer selecting v1 for runtime.

Then perform a clean build and copy the classpath:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  clean package \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies \
  -DincludeScope=runtime
~~~

Expected runtime files:

~~~text
demo-app/target/dependency/formatter-core-2.0.0.jar
demo-app/target/dependency/legacy-client-1.0.0.jar
demo-app/target/dependency/modern-client-1.0.0.jar
~~~

`formatter-core-1.0.0.jar` should no longer remain in `target/dependency` after `clean` when using the proper plugin/version/scope with no other copy step.

Run in Bash:

~~~bash
java -cp "demo-app/target/classes:demo-app/target/dependency/*" \
  org.example.app.Main
~~~

**Expected stdout, exact two lines:**

~~~text
legacy=Hello, Maven
modern=Hello, MAVEN!
~~~

Both clients work because `formatter` v2 supports **both `decorate` and `decorateLoud`**. The Java process exits normally when no other environment error occurs.

### Windows PowerShell Equivalent

~~~powershell
mvn -B -ntp "-Dmaven.repo.local=$repo" -f demo-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose
mvn -B -ntp "-Dmaven.repo.local=$repo" -f demo-app/pom.xml clean package org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
java -cp "demo-app\target\classes;demo-app\target\dependency\*" org.example.app.Main
~~~

Windows uses `;` as the classpath separator, whereas Unix uses `:`. In the Java launcher, the classpath wildcard `*` expands to JARs inside the directory rather than via shell glob expansion; therefore quote the entire classpath.

## 26. Stronger Verification with a JUnit Test After the Fix

Reliable practice does not stop at running `Main` manually. On the fixed app project, add a **test dependency** to `<dependencies>`:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

Inside `<build><plugins>`, add:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
~~~

Create `demo-app/src/test/java/org/example/app/CompatibilityTest.java`:

~~~java
package org.example.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.example.legacy.LegacyClient;
import org.example.modern.ModernClient;
import org.junit.jupiter.api.Test;

class CompatibilityTest {

    @Test
    void bothClientsWorkWithSelectedFormatter() {
        assertEquals(
            "legacy=Hello, Maven",
            LegacyClient.render("Maven"));
        assertEquals(
            "modern=Hello, MAVEN!",
            ModernClient.render("Maven"));
    }
}
~~~

Run with the app that already has `dependencyManagement`:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml clean verify
~~~

**Expected result:** one JUnit test method with two assertions passes. If you remove `dependencyManagement` from the app while keeping this test, JUnit can report `NoSuchMethodError` when calling `modern-client`. This is a very direct **regression test** for version conflicts.

**Note:** this is an **optional extension step** after the main runnable section; the baseline POM in Section 15 does not yet have JUnit. Do not run `mvn test` on the baseline and claim tests ran if the dependency/file above has not been added.

## 27. `dependencyManagement` Does Not Add a Dependency — Counterexample

If you remove **both** clients from `demo-app/pom.xml`, while keeping:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Maven **does not automatically place `formatter-core` onto the classpath** just because an entry appears in management. Distinguish:

- `<dependencies>`: declares artifacts the project needs (directly) and begins transitive traversal.
- `<dependencyManagement>`: defines version/scope/exclusions when an artifact appears in the dependency graph; it creates no new dependency edge.
- `<pluginManagement>`: manages plugin configuration; **does not mean the build plugin runs automatically**.
- `<build><plugins>`: declares plugins that can participate in the lifecycle or be invoked.

In the real example, `formatter-core` is present because both **`legacy-client`** and **`modern-client`** depend on it. Management only adjusts **which version is chosen**.

## 28. Alternative Approach: Direct Dependency and Its Limits

Instead of `dependencyManagement`, the app could declare `formatter` v2 as a **direct dependency**:

~~~xml
<dependency>
    <groupId>org.example.conflict</groupId>
    <artifactId>formatter-core</artifactId>
    <version>2.0.0</version>
</dependency>
~~~

When `formatter-core` appears directly at depth 1, Maven chooses v2 over the transitive branches at depth 2 per **nearest definition**.

**When is this reasonable?** If **the app's source code directly imports and uses `Formatter`**, declaring a direct dependency follows the "declare what you use" principle.

**When is `dependencyManagement` better?** If the app does not import `Formatter` itself, but wants to **uniformly select the transitive version** across multiple clients/modules. In that case `dependencyManagement` expresses a version policy without pretending the app directly uses that API.

Do not declare both a direct pin and management mindlessly. Both can be used together when the app genuinely uses the library directly and also wants to manage transitive versions, provided the purpose of each part is clear.

## 29. Reordering the Two Clients: Why Not to Use It as a "Solution"

In the pre-fix POM, if you declare `modern-client` **before** `legacy-client`, both formatter paths still have equal depth, so v2 can win via **first declaration wins**. With the demo's backward-compatible v2, the app will run.

However, this is **not a sustainable version policy**:

- Someone else may reorder dependencies during POM cleanup.
- A parent/BOM or a shorter dependency path can change the outcome.
- New dependencies can introduce other version branches.
- `dependency:tree` will change contextually, and CI could depend on a subtle ordering.
- A **non-backward-compatible** v2 can still break `legacy-client`.

When resolving a real version conflict, set an **explicit version policy** in `dependencyManagement`/BOM or declare a direct dependency when directly used, accompanied by **regression tests**.

## 30. Maven Enforcer: Catching Conflicts Before Production Runtime

Maven Enforcer Plugin offers several rules:

| Rule | What does it check? | Relevance to the demo |
| --- | --- | --- |
| `dependencyConvergence` | Dependency paths requesting an artifact must converge in version per rule. | Detects the 1.0.0 and 2.0.0 branches before/after management approaches. |
| `requireUpperBoundDeps` | The resolved version must be no lower than transitive requests as analyzed by the rule. | Warns if v1 was selected when a branch requires v2. |
| `bannedDependencies` | Bans specific GAVs/versions/scopes per policy. | Blocks `formatter` v1 if repo policy forbids it. |
| `requireJavaVersion` | Verifies the JDK running Maven. | Protects Java 17 builds. |
| `requireMavenVersion` | Verifies Maven runtime version. | Restricts unsupported Maven versions. |

A **configuration snippet you can add to the app's `<build><plugins>`**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>dependency-guardrails</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireUpperBoundDeps/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**This is an optional step.** If you add this rule to the POM **before demonstrating the runtime failure**, Maven will fail at `validate` and never reach `package`. That is valuable in production CI, but to observe `NoSuchMethodError` in this practice exercise, run the baseline demo first and enable the guardrail afterward.

### About `dependencyConvergence`

`dependencyConvergence` is stricter than "Maven chose the right version": if two libraries declare different versions, the rule can require **aligning declarations/exclusions**, not merely forcing one resolved version in every situation. Read the actual output and rule documentation; do not assume `dependencyManagement` always makes every convergence rule pass in all graphs.

`requireUpperBoundDeps` also does not prove v2 is API-compatible. It helps catch **selected versions that are too low**, but does not replace integration tests.

## 31. Multi-Module and Managing Versions in a Parent POM

If a real repo has the structure:

~~~text
parent/
├── pom.xml
├── service-api/pom.xml
├── service-core/pom.xml
└── service-web/pom.xml
~~~

When multiple modules use `formatter-core` transitively, management can be placed in the **parent POM**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

For this to take effect, child POMs **must inherit** from that parent or import a BOM containing that management; merely listing `<modules>` in an aggregator does not mean every module automatically inherits `dependencyManagement`.

If a parent manages a version and a child declares its own management for the same coordinates, Maven applies precedence per the effective POM; inspect the actual child. Do not duplicate v2 across every child POM when the goal is a single source of truth and multiple modules need the same policy.

Commands like `mvn -pl :service-web -am verify` only apply if the real project has matching reactor modules; **do not run** them on this lesson's workspace of five standalone POMs.

## 32. BOM and `import` Scope: Managing a Set of Versions

In systems with hundreds of dependencies, a BOM POM publishes a version policy set:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.platform</groupId>
    <artifactId>example-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.example.conflict</groupId>
                <artifactId>formatter-core</artifactId>
                <version>2.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

This is an **illustrative standalone BOM** and is not part of the five runnable projects unless you create/publish it. Consumers import the BOM POM with:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>example-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

`type=pom` and `scope=import` are required for importing a BOM inside `dependencyManagement`, not as a normal runtime dependency.

The BOM must be **resolved** from a local/remote repository; importing `example-bom` before installing it causes Maven to report `Non-resolvable import POM`. In the main lab, we place management directly in the app to avoid adding a sixth project.

## 33. Do Scope, Exclusions, and Optional Make Conflicts Disappear?

A few other controls can affect the graph:

- `scope=compile` (default) lets client dependencies propagate transitively into app compile/runtime.
- `scope=runtime` is for dependencies needed when running rather than compiling the app, and must match code usage.
- `scope=test` restricts to the test classpath; should not be used to hide production issues.
- `optional=true` on a producer prevents a transitive dependency from being pulled automatically into consumers, though consumers must re-declare it if code needs it. Do not use it as a hack to "turn off conflicts."
- `<exclusions>` on a dependency edge cuts a transitive branch; cutting the wrong branch can leave runtime missing a class.
- `provided` and `system` have different semantics/classpaths; they do not replace version management.

Example of an **exclusion fragment** on the `modern-client` dependency:

~~~xml
<dependency>
    <groupId>org.example.conflict</groupId>
    <artifactId>modern-client</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example.conflict</groupId>
            <artifactId>formatter-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

If the app is left with only the `legacy` branch pulling `formatter` v1, **`NoSuchMethodError` will still occur**. An exclusion does not pick a compatible formatter on its own. You still need the right direct/managed version for what is required.

**Do not treat exclusions as a universal cure-all**: they alter graph paths, can drop needed libraries, and mask compatibility problems rather than solving them.

## 34. `dependencyManagement` Does Not Control the Classpath of Maven Plugins

Maven has **multiple classpaths**:

~~~text
Application compile classpath
Application runtime classpath
Application test classpath
Maven build plugin classpaths (separate from application)
Maven core/extensions classloaders
~~~

`<dependencyManagement>` in `demo-app` manages **project dependencies**. It **does not automatically force** Maven Compiler Plugin or Surefire Plugin to use `formatter-core:2.0.0` inside the plugin's own dependencies.

If a plugin has a conflict, examine `<build><plugins><plugin><dependencies>`/`pluginManagement` and plugin version compatibility; do not look solely at the app's `dependency:tree` and assume the entire Maven JVM has only one version of every artifact.

Nor should you edit `~/.m2/repository` by hand to "force Maven plugins to use a newer version"; that causes cache inconsistency.

## 35. When the New Version Is Not Backward-Compatible

The demo intentionally kept `Formatter.decorate` in v2. Imagine instead that v2 **removed that method** or changed it from `static` to instance. When `dependencyManagement` selects v2, `modern-client` may run while `legacy-client` throws `NoSuchMethodError`/`IncompatibleClassChangeError`.

In that situation, **no single simple version** satisfies both binary clients. Practical options:

1. Upgrade `legacy-client` to a newer version compatible with `formatter` v2.
2. Pick a formatter version that offers a superset API with a support policy.
3. Upgrade BOM/platform modules together and rebuild clients against the new API.
4. If impossible, separate by classloader/process/service boundary rather than forcing both onto the same package classpath.
5. In certain managed architectures, Shade relocation can avoid duplicate package clashes, but you must account for service loaders/reflection/resources and never apply it blindly.
6. Write regression tests at app/integration/consumer runtime.

**Do not conclude "using the highest version is always right."** Higher versions often add new features, but can bring breaking changes, higher minimum JDKs, license changes, or security regressions. Choose versions based on **compatibility contracts**, advisories, runtime tests, and support policy.

## 36. Dependency Tree, Bytecode, and Runtime Classpath Must Match

A three-layer verification checklist:

| Layer | What to check? | Tools |
| --- | --- | --- |
| Declaration | Which versions do the clients' POMs request? | Open producer POMs, `help:effective-pom`. |
| Resolution | Which formatter version does the app actually pick? | `dependency:tree -Dverbose`, `dependency:build-classpath`. |
| Bytecode | Which method signatures do clients invoke? | `javap -c`/`javap` on JARs. |
| Runtime | Which JAR/class does the JVM actually load? | Inspect `target/dependency`, runtime smoke test. |
| Policy | Does the graph have conflict/upper-bound violations? | Maven Enforcer. |
| Build | Are tests and packaging consistent? | Maven verify, JUnit/Failsafe, consumer smoke. |

You can also use Dependency Plugin `build-classpath` to write the classpath to a file:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" -f demo-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile=demo-runtime-classpath.txt
~~~

Depending on the current working directory, output file path, and plugin parameter semantics, read the actual file to verify. Do not print raw machine paths/secrets in public logs. A classpath containing v2 does not guarantee there are no duplicate classes inside another fat-JAR; inspect classloading when scenarios are complex.

## 37. Common Errors During Reproduction

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Could not find artifact formatter-core:2.0.0` | v2 not installed or wrong local repo used. | Install `formatter-v2` using the same `REPO`. |
| `legacy-client` compile fails | `formatter` v1 not installed or wrong class/package. | Install v1; check `Formatter.java`. |
| `modern-client` compile fails on `decorateLoud` | Compiled against v1 due to wrong POM/cache/config. | Check modern POM version 2 and resolved graph. |
| `demo-app` compile fails missing client | `legacy`/`modern` not installed or wrong coordinates. | Build/install both client POMs. |
| App builds successfully but fails at runtime with `NoSuchMethodError` | v1 selected at runtime. | `dependency:tree` and management pin v2. |
| `NoClassDefFoundError: org/example/conflict/Formatter` | Runtime classpath missing formatter JAR. | Check `copy-dependencies`/classpath separator. |
| After fix, tree still shows v1 | Management misplaced, GAV typo, or direct version override. | Check app POM/`effective-pom`. |
| Tree shows v2, runtime still v1 | `target/dependency` has old JAR, fat-JAR, or other path. | `clean package copy-dependencies`, inspect JARs. |
| Windows `java -cp` fails to run | Used `:` separator instead of `;` or bad quoting. | Use one-line PowerShell classpath. |
| `ClassNotFoundException: Main` | Wrong main package/classpath `target/classes`. | Check `org.example.app.Main` and Java path. |
| Maven Enforcer blocks build before runtime | Upper-bound rule enabled too early. | Run baseline demo first; keep rule in production CI. |
| JUnit tests do not run | Missing test dependencies/Surefire/test file. | Follow Section 26, inspect Surefire reports. |
| POM BOM import fails | BOM not published or wrong type/scope. | Install/publish BOM, `type=pom`/`scope=import`. |
| Conflict remains after exclusion | Cutting one branch does not select the newer version. | Review resolved graph and compatibility. |
| Builds on laptop, fails on CI | Local artifacts only `install`ed, absent on CI. | Publish libs to approved repo or build proper reactor. |
| Unsupported class file version | Runtime JDK < Java 17 bytecode. | Run JDK 17+ or recompile with supported target. |
| v2 incompatible with v1 API | Old method removed/changed. | Upgrade clients/choose compatible API; test. |
| Duplicate classes in two artifacts with different GAVs | Maven mediation does not apply across different coordinates. | Check duplicate classes/shading policy. |

**Standard debug path:** POM sources → Maven effective dependencies → runtime JARs → Java class linkage → regression tests. Do not start by deleting all of `~/.m2` or forcing `-U`; neither changes the nearest-definition rule.

## 38. Practice Completion Checklist

- [ ] Verified Maven 3.9.x and JDK 17+.
- [ ] Created exact 5 standalone projects with given `groupId/artifactId/version`.
- [ ] `formatter` v1 has only `decorate(String)`.
- [ ] `formatter` v2 keeps `decorate(String)` and adds `decorateLoud(String)`.
- [ ] `legacy-client` compiled against `formatter` v1.
- [ ] `modern-client` compiled against `formatter` v2.
- [ ] All four libraries installed into the **same local repo `REPO`**.
- [ ] Initial app POM declares `legacy` before `modern` and **has no `dependencyManagement`**.
- [ ] `dependency:tree -Dverbose` before fix shows `formatter` 1 selected.
- [ ] App packaging before fix completes; runtime throws `NoSuchMethodError` on the new method.
- [ ] Did not manually add `formatter` v2 JAR to classpath to mask the conflict.
- [ ] Inserted exact `dependencyManagement` `formatter-core` v2 into app POM.
- [ ] Re-inspected effective POM and dependency tree after fix: resolved `formatter` v2.
- [ ] Ran `clean package copy-dependencies` to avoid stale JARs.
- [ ] Java `Main` prints exact two lines with no runtime error.
- [ ] If JUnit was added in Section 26, tests for both clients pass.
- [ ] If Enforcer was enabled, evaluated actual rules and output.
- [ ] Understand management does not add dependencies and does not affect Maven plugin classpaths.
- [ ] Understand direct dep vs transitive version pin vs BOM vs exclusion.
- [ ] Understand that if v2 removes v1 API, forcing v2 is unsafe.
- [ ] Have a plan for source dependency version alignment and regression tests in CI.

## 39. Self-Check Questions

1. **When an artifact in an app has two transitive versions, how does Maven choose by default?** By nearest-definition; on equal depth, first declaration wins.
2. **Why did v1 win in the demo even though `modern-client` used v2?** Both branches have equal depth, and `legacy` was declared first.
3. **Why did the app compile cleanly yet fail at runtime?** The app compiled against the clients' APIs; `modern-client` bytecode needs a method present only in v2, whereas runtime chose v1.
4. **What is the runtime error in the demo?** `NoSuchMethodError` when calling `Formatter.decorateLoud(String)`.
5. **Does `dependencyManagement` automatically pull `formatter` into the app if nothing depends on it?** No.
6. **What does placing `formatter` version 2.0.0 in the app's `dependencyManagement` do?** Manages `formatter`'s version across transitive paths before mediation.
7. **Is reordering clients so v2 wins a sustainable fix?** No; it depends on POM ordering and future graph changes.
8. **How does a direct `formatter` v2 dependency differ from management?** It adds a direct edge (and version) in the graph; management adds no edge.
9. **Is the highest version always binary-compatible?** No; major or even minor releases can be breaking.
10. **Does `dependency:tree` showing v1 mean v2 wasn't installed?** No; v2 may be installed yet omitted due to conflict.
11. **How is Dependency Plugin's `-Dverbose` helpful?** It shows omitted nodes so you can see versions that lost mediation.
12. **What is `copy-dependencies -DincludeScope=runtime` used for?** Copying resolved runtime dependencies to avoid constructing the classpath inaccurately by hand.
13. **Why run `clean` when retrying?** To prevent an old `formatter` JAR from lingering in `target/dependency`.
14. **How does `dependencyConvergence` differ from `requireUpperBoundDeps`?** One requires paths to converge; the other checks the selected upper bound.
15. **Does `dependencyManagement` force library versions inside Maven Compiler Plugin?** No; plugin classpaths are separate.
16. **If v2 removed `decorate(String)`, does selecting v2 fix everything?** No; `legacy-client` can fail, requiring upgrading/aligning clients.
17. **Can CI succeed if libs are only installed on a dev laptop?** No; CI needs artifacts in a registry or built in the same build.
18. **When should a BOM be used?** When you need to manage a set of versions across multiple modules/projects.
19. **Does using an exclusion to drop the v2 branch guarantee runtime is fixed?** No; it can leave only v1 and break `modern-client`.
20. **What are the criteria to declare a conflict thoroughly resolved?** Accurate resolved tree, accurate runtime bytes, all clients running together, and appropriate regression tests.

## 40. Official Documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): nearest definition, first declaration, transitive dependencies, and precedence of `dependencyManagement`.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencies`, `dependencyManagement`, scopes, exclusions, and BOMs.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote artifacts and roles of `install`/`deploy`.
- [Apache Maven — Repository Layout](https://maven.apache.org/repositories/layout.html): mapping `groupId/artifactId/version` to directories.
- [Apache Maven — Maven Dependency Plugin dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): `-Dverbose`, includes/omitted nodes, and serialized graph.
- [Apache Maven — Maven Dependency Plugin copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): `includeScope=runtime` and default output directory.
- [Apache Maven — Maven Dependency Plugin build-classpath](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html): inspecting the resolved classpath.
- [Apache Maven — Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/): installing local POM/JAR so other projects can resolve them.
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): configuring Java release and compiling classes.
- [Apache Maven — Maven Enforcer Rule dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): detecting multiple versions across paths.
- [Apache Maven — Maven Enforcer Rule requireUpperBoundDeps](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html): requiring selected version to be no lower than transitive bounds.
- [Apache Maven — Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/): binding rules to lifecycle/CI.
- [Apache Maven — Guide to Importing Dependencies (BOM)](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html#bill-of-materials-bom-poms): BOM import with `type=pom`/`scope=import`.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, plugin goals, `install`, and `verify`.
- [OpenJDK — Java `NoSuchMethodError` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NoSuchMethodError.html): method linkage failure at runtime.
- [Oracle Java Launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): classpath separator/wildcard and Java application launch.

**Conclusion:** In Maven, conflict resolution picks a version based on **dependency depth and declaration order**, without guaranteeing that version is compatible with every binary consumer. The demo shows the same `formatter-core` with two clients built against different versions; the app picks v1 and hits `NoSuchMethodError` even though the build succeeds. `dependencyManagement` in the app manages transitive `formatter` to backward-compatible v2, after which the resolved classpath holds the right JAR and both clients work. Do not substitute POM order, exclusions, or blindly forcing "the latest version" for **graph inspection, ABI/API review, runtime smoke tests, and CI regression tests**.
