# Impact of `dependencyManagement` on Transitive Dependency Versions in Maven

## 1. The Problem: Why Can a Project Use a Different Version from a Library's POM?

Suppose application `app` depends on library `lib-a`, and `lib-a` declares `commons-lang3:3.12.0`. You read `lib-a`'s POM and assume the application definitely uses version 3.12.0. However, **`app`'s effective POM** may manage `commons-lang3:3.14.0` via `<dependencyManagement>`. As a result, when Maven resolves the dependency graph **for `app`**, the selected version can be **3.14.0**.

This is a key Maven mechanism: **`dependencyManagement` can control transitive dependency versions**, even when that version is declared in another library's POM. It helps a project actively govern its classpath, though it can also cause compatibility failures if it forces a version the intermediate library does not support.

Lesson objectives:

1. Understand direct dependencies, *transitive dependencies*, dependency mediation, and `dependencyManagement`.
2. Distinguish **nearest definition / first declaration** from **managed versions**.
3. Know why `dependencyManagement` does not automatically download/add libraries to the classpath.
4. Clearly see the difference between **`lib-a`'s version decision** and **the version decision when `app` uses `lib-a`**.
5. Practice with a multi-module Maven project in Java 17, inspect `dependency:tree`, and run the program.
6. Understand precedence among direct declarations, parent/child management, and BOMs imported via `import`.
7. Know how to verify version conflicts, scopes, version compatibility, and situations risking runtime failure.

This lesson primarily uses Maven 3.x, POM model 4.0.0, JDK 17+, and real artifacts on Maven Central. Versions are chosen so the lesson is reproducible, **and are not implied to be the latest or best fit for every project**.

## 2. Direct Dependencies and Transitive Dependencies

A **direct dependency** is a library declared under `<dependencies>` of the current project itself:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.training</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0-SNAPSHOT</version>
    </dependency>
</dependencies>
~~~

A **transitive dependency** is a library a project receives through another dependency's POM. If `lib-a` has a compile dependency on Commons Lang, `app`'s graph typically includes Commons Lang as well:

~~~text
app
└── lib-a:1.0-SNAPSHOT       (direct)
    └── commons-lang3:3.12.0 (transitive, per lib-a's original POM)
~~~

Maven resolves the graph from the relevant POMs, then computes the versions/scopes to place on the current project's classpath. Transitive dependencies save you from repeating every dependency in `app`'s POM, but relying on a library transitively must be understood clearly to avoid fragile implicit dependencies.

### Scope Still Affects Whether a Dependency Propagates Transitively

A dependency does not always propagate. For example:

- `compile` normally propagates to consumers and appears on compile/runtime classpaths.
- `runtime` can propagate with an appropriate scope.
- `provided` and `test` do not propagate like regular compile/runtime dependencies.
- `optional=true` prevents a dependency from being pulled into consumers automatically.
- `<exclusions>` can block a specific dependency branch.

**`dependencyManagement` does not recreate a dependency that has been excluded from the graph.** To control a version, the artifact must first actually be referenced via a direct/transitive dependency, or you must declare it directly.

## 3. Dependency Mediation Without a Managed Version

If multiple branches request different versions of the **same artifact coordinates**, Maven must select one version. For standard versions without special constraints, Maven relies on the **nearest definition** rule: the version on the shortest path from the project to the dependency takes precedence.

For example:

~~~text
app
├── lib-a
│   └── helper
│       └── common-lib:2.0 (depth 3)
└── lib-b
    └── common-lib:1.0     (depth 2)
~~~

If no management policy or direct declaration forces another version, Maven normally selects **`common-lib:1.0`** because it is closer to `app`. **Nearest does not mean newest**: Maven does not always choose the highest version number by default.

If two versions are at equal depth, **the branch declared first** in dependency resolution order usually wins under the *first declaration wins* rule. Thus, merely changing dependency order in a POM can sometimes alter mediation results.

Equal-depth example:

~~~text
app
├── lib-a
│   └── common-lib:2.0
└── lib-b
    └── common-lib:1.0
~~~

If `lib-a` is declared before `lib-b` and there is no managed version or other constraint, `2.0` is normally chosen. This is mediation behavior, **not version management**.

### Direct Declarations Can Control the Version

If `app` directly declares:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>common-lib</artifactId>
    <version>2.0</version>
</dependency>
~~~

then the path from `app` to `common-lib` has depth **1**, typically beating longer transitive paths. Direct declaration is well suited when `app`'s source code directly calls APIs in that library.

However, adding a direct dependency **solely to pick a version** can make a POM harder to read. That is why Maven provides `<dependencyManagement>`: managing versions without necessarily turning a dependency into a directly used library.

## 4. How Does `dependencyManagement` Change Version Selection Rules?

Project-level POM snippet:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Reading its meaning accurately:

- `<dependencyManagement>` defines a **management policy** for dependencies matching the coordinates.
- `org.apache.commons:commons-lang3:3.14.0` is the managed version.
- If `commons-lang3` is referenced **transitively** through a dependency of the current project, Maven can pick **3.14.0** instead of the version written in the intermediate library's POM.
- If the project directly declares `commons-lang3` **without a `<version>`**, the managed version can supply the version for that declaration.
- **With only `dependencyManagement` and no dependency path to the artifact, the artifact does not automatically appear on the classpath.**

The key point expressed in Maven's documentation: **dependency management takes precedence over dependency mediation for transitive dependencies**. In other words, rather than letting nearest/first pick based on graph shape, the project owner can pin transitive versions via policy in the effective POM.

### Before and After Illustration

Suppose `lib-a`'s POM declares:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
</dependency>
~~~

When `app` has **no** applicable version management, a single-path case can yield:

~~~text
app
└── lib-a:1.0-SNAPSHOT
    └── commons-lang3:3.12.0
~~~

When `app` has a management policy for `commons-lang3:3.14.0`:

~~~text
app
└── lib-a:1.0-SNAPSHOT
    └── commons-lang3:3.14.0  (managed version for app)
~~~

The published original POM of `lib-a` still states `3.12.0`. Maven **does not modify the intermediate library's POM file**: it only resolves the graph/classpath **within `app`'s context**.

### Do Not Confuse "Managing" with "Declaring Usage"

| Declaration Location | Meaning | Automatically Adds JAR to Graph? |
| --- | --- | --- |
| `<dependencies><dependency>` | The project actually uses the dependency directly. | Yes, per scope and resolution. |
| `<dependencyManagement><dependencies>` | Manages version/scope/exclusions/type and applicable attributes when the dependency is referenced. | **No**. |
| `<build><pluginManagement>` | Manages versions/configurations of build plugins. | Does not add project dependencies. |
| `<build><plugins>` | Declares/configures plugins used in the build. | Not equivalent to declaring application dependencies. |

**Special note:** A project's `dependencyManagement` **does not impose versions on Maven plugin dependencies**. Plugins have their own dependency graphs; if you need to control a plugin, use `pluginManagement`, plugin versions, and plugin configurations according to their documentation.

## 5. Precedence Order: Direct, Managed, Nearest, and Parent

When explaining results, first distinguish **a direct dependency in the current project** from **a transitive dependency**.

| Scenario | Version Selected Under Normal Mechanisms |
| --- | --- |
| `app` directly declares `commons-lang3:3.12.0` with a `<version>`. | **3.12.0** for that direct dependency; explicit version typically beats the managed 3.14.0. |
| `app` directly declares `commons-lang3` **without a version**, effective `dependencyManagement` manages 3.14.0. | **3.14.0**, filled in from management. |
| `app` depends only on `lib-a`, `lib-a` depends on `commons-lang3:3.12.0`, `app` manages 3.14.0. | **3.14.0** for the transitive path in `app`. |
| `app` has two branches pulling 3.12.0 and 3.14.0, no management, different depths. | Per **nearest definition**. |
| Two branches have equal depth, no management. | Per **first declaration wins** when no other constraints apply. |
| No branch references `commons-lang3` and `app` does not declare it directly, yet management specifies 3.14.0. | **No commons-lang3** in the graph from management alone. |

This table covers basic fixed versions and standard artifact coordinates. Maven also handles version ranges, scopes, exclusions, classifiers, types, profiles, and dependency mediation. Do not use the table above to overlook a special version constraint or a plugin-modified graph.

### Parent and Current POM

`dependencyManagement` often lives in a **parent POM** so modules inherit a consistent set of versions. If the parent manages `commons-lang3:3.14.0`, child modules use that managed version **unless the child module has a more specific declaration or management**.

If the same dependency is declared in `dependencyManagement` of both **the child POM** and **the parent**, management in the current POM generally takes precedence for that project itself. However, **a direct dependency with an explicit version** must still be distinguished from a management entry.

Specifically: when the parent manages 3.14.0 yet one module has an **explicit** direct dependency on 3.12.0, that module can use 3.12.0. **Another** module inheriting the same parent can have its transitive dependency managed to 3.14.0. This is the exact setup of the lab below.

## 6. Java 17 Practice: Multi-Module Project and Transitive Versions

We create a Maven reactor with three POMs: a parent at the root, `lib-a`, and `app`. This lesson can be built with Maven 3.x / JDK 17+ when the required artifacts and plugins are accessible.

Target layout:

~~~text
version-management-demo/
├── pom.xml                       # parent + aggregator
├── lib-a/
│   ├── pom.xml
│   └── src/main/java/com/example/lib/TextFormatter.java
└── app/
    ├── pom.xml
    └── src/main/java/com/example/app/App.java
~~~

**Dependency flow:**

~~~text
app (inherits parent managing commons-lang3:3.14.0)
   │
   ▼
lib-a:1.0-SNAPSHOT
   │
   ▼
commons-lang3:3.12.0 (version declared by lib-a)
   │
   ▼
app selects commons-lang3:3.14.0 for app's graph
~~~

`lib-a` and `app` are two different projects. Both inherit the parent, yet each resolves its dependencies according to its **effective POM and its own direct declarations**.

### 6.1. Parent/Aggregator: `version-management-demo/pom.xml`

Create the following file in the root directory:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>version-management-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>lib-a</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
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
                    <version>3.1.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Explanation:

- `<packaging>pom</packaging>` is the packaging type for a parent/aggregator; it does not produce a main Java JAR.
- `<modules>` declares modules belonging to the same Maven reactor.
- `dependencyManagement` manages **commons-lang3 3.14.0** for inheriting projects when applicable.
- `maven.compiler.release=17` and plugin versions pin consistent build settings.
- `pluginManagement` does not add application dependencies; it manages plugin versions/configurations used by corresponding lifecycle bindings or plugin declarations.

**Misconception to avoid:** merely placing `commons-lang3` in the parent's `dependencyManagement` **does not automatically add Commons Lang to parent, `lib-a`, or `app`**. The library is present only when a module's dependency graph actually requires it.

### 6.2. Module `lib-a`: Intentionally Declaring 3.12.0 Directly

Create `lib-a/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>version-management-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>lib-a</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.12.0</version>
        </dependency>
    </dependencies>
</project>
~~~

In `lib-a`, `commons-lang3` is a **direct** dependency with explicit version **3.12.0**. Even though the parent manages 3.14.0, `lib-a`'s explicit direct version is used when Maven resolves dependencies **for `lib-a` itself**.

Create `lib-a/src/main/java/com/example/lib/TextFormatter.java`:

~~~java
package com.example.lib;

import org.apache.commons.lang3.StringUtils;

public final class TextFormatter {
    private TextFormatter() {
    }

    public static String format(String value) {
        return StringUtils.capitalize(value);
    }
}
~~~

`TextFormatter.format("maven")` returns `"Maven"`. The `StringUtils.capitalize` API is present in both 3.12.0 and 3.14.0 used in this lesson, so the example does not depend on a method introduced only in a newer version. **A real project must still verify API/binary compatibility when changing versions**; this example does not prove all libraries are compatible across versions.

### 6.3. Module `app`: Declaring Only a Dependency on `lib-a`

Create `app/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>version-management-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.training</groupId>
            <artifactId>lib-a</artifactId>
            <version>1.0-SNAPSHOT</version>
        </dependency>
    </dependencies>
</project>
~~~

`app` **does not declare `commons-lang3` directly**. It receives this dependency through `lib-a`. The parent inherited by `app` manages version 3.14.0, so `app` can select `commons-lang3:3.14.0` for the transitive path.

Note: the child POM example above needs **one `schemaLocation` line fixed** to the proper namespace and XSD pair below (this line is already used in parent and `lib-a`):

~~~xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd"
~~~

Your `app/pom.xml` file should have this exact line in the `project` tag when you create the practice file. Ensure namespace and schemaLocation declarations are consistent; do not treat the fix snippet as a second POM.

Create `app/src/main/java/com/example/app/App.java`:

~~~java
package com.example.app;

import com.example.lib.TextFormatter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, " + TextFormatter.format("maven") + "!");
    }
}
~~~

Class `App` calls only `lib-a`'s API and does not import `StringUtils` directly. At runtime, `lib-a` still needs Commons Lang on the runtime classpath. The fact that `app` does not directly import Commons Lang does not mean that transitive dependency is unnecessary.

### 6.4. Build the Entire Reactor

Open a terminal in `version-management-demo`, where the parent `pom.xml` resides:

~~~bash
mvn --version
java -version
mvn clean install
~~~

`mvn clean install` builds the modules in the order the reactor computes from dependency relationships, then installs the POMs/JARs into the **local Maven repository**. Running `install` allows the per-module inspection commands in later steps to resolve the `com.example.training:lib-a:1.0-SNAPSHOT` artifact from the local repository.

When all plugins/dependencies download and the Java compiler is compatible, you will have files like:

~~~text
version-management-demo/
├── pom.xml
├── lib-a/target/lib-a-1.0-SNAPSHOT.jar
└── app/target/app-1.0-SNAPSHOT.jar
~~~

The tree is abbreviated and does not list classes, plugin state, or metadata. `mvn clean install` **does not mean uploading to Maven Central**; it only places artifacts into the local Maven repository of the active environment.

### 6.5. Observe Which Version `lib-a` Uses

Run from the **root** directory of the reactor:

~~~bash
mvn -f lib-a/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -Dincludes=org.apache.commons:commons-lang3
~~~

When run on `lib-a`'s POM, we check its direct dependency:

~~~text
com.example.training:lib-a:jar:1.0-SNAPSHOT
\- org.apache.commons:commons-lang3:jar:3.12.0:compile
~~~

The snippet above is **the result pattern to look for**, not fixed full Maven stdout. `[INFO]` prefixes, log ordering/verbosity, and tree drawing characters may vary by plugin or terminal.

### 6.6. Observe Which Transitive Version `app` Selects

Also from the root directory:

~~~bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -Dincludes=org.apache.commons:commons-lang3
~~~

The dependency tree of `app` will show the logical path:

~~~text
com.example.training:app:jar:1.0-SNAPSHOT
\- com.example.training:lib-a:jar:1.0-SNAPSHOT:compile
   \- org.apache.commons:commons-lang3:jar:3.14.0:compile
~~~

**Verification point:** beneath `lib-a`, the Commons Lang version selected for `app` is **3.14.0**, different from 3.12.0 in `lib-a`'s POM.

If you want to view extra details about managed or conflicting versions, the Maven Dependency Plugin has an option:

~~~bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -Dverbose -Dincludes=org.apache.commons:commons-lang3
~~~

The plugin may display annotations like `version managed from 3.12.0` or omitted branches. Display formatting varies by plugin version and filters, so **do not test by requiring the entire log to match a single exact string**. Verifying that the final artifact has coordinates `commons-lang3:3.14.0` is the main focus.

### 6.7. Run Java with the Right Runtime Classpath

A plain Maven JAR **does not automatically bundle all dependency JARs**. To run the program, `app`, `lib-a`, and Commons Lang are needed on the runtime classpath. After `mvn clean install`, you can have the Maven Dependency Plugin generate a file containing the classpath for `app`:

~~~bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-classpath.txt
~~~

This command creates the classpath file at `app/target/runtime-classpath.txt` for the `app` project; the file contains paths to the resolved dependency JARs, typically including `lib-a` and **commons-lang3 3.14.0**. `includeScope=runtime` asks to filter dependencies used at runtime (including applicable compile/runtime scopes). Input data comes from `app`'s graph, **not solely from `lib-a`'s POM**.

**Bash (Linux/macOS), standing at the reactor root:**

~~~bash
CP="$(cat app/target/runtime-classpath.txt)"
java -cp "app/target/classes:$CP" com.example.app.App
~~~

**PowerShell (Windows), standing at the reactor root:**

~~~powershell
$cp = (Get-Content -LiteralPath "app\target\runtime-classpath.txt" -Raw).Trim()
java -cp "app\target\classes;$cp" com.example.app.App
~~~

**Exact stdout of the Java command when the classpath has all dependencies:**

~~~text
Hello, Maven!
~~~

Notes:

- On Linux/macOS, the classpath separator is typically `:`; on Windows it is `;`. The Dependency Plugin generates the classpath appropriate for the environment where it runs.
- `app/target/classes` holds `App.class` of app; the Maven-generated classpath file holds the other dependency JARs.
- You can use `app/target/app-1.0-SNAPSHOT.jar` instead of `app/target/classes` in the `java -cp` command. However, **`java -jar` is not guaranteed to run** because the POM does not declare `Main-Class` and the JAR does not bundle dependencies.
- If the project uses a custom local repository, generating the classpath automatically depends less on the `~/.m2/repository` location than writing absolute paths manually.
- The `dependency:build-classpath` command may need to download the Maven Dependency Plugin if it is not yet cached. On offline machines or those using an internal mirror, ensure repositories are validly configured.

## 7. Experiment with Changing Policy and Predict the Result

### 7.1. Remove `dependencyManagement` from the Parent

To test the real effect, **only in your copy of the exercise**, temporarily remove the `commons-lang3:3.14.0` management entry in the parent; keep `lib-a`'s direct dependency at 3.12.0 and do not add Commons Lang directly to `app`.

With only one path to Commons Lang remaining, `app` is expected to receive `3.12.0` from `lib-a`. Re-run `mvn clean install`, then run `dependency:tree` on `app` to verify.

**Do not do this in a production project** without reviewing the impact of removing version management: other modules may be relying on the managed version.

### 7.2. Declare Directly Without a Version in `app`

Keep the parent managing 3.14.0. If `app` **actually imports and calls Commons Lang directly**, add to `app`'s `<dependencies>`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
</dependency>
~~~

This is an **XML snippet added inside `app`'s `<dependencies>`**, not a standalone POM. Maven takes version **3.14.0** from management because the direct dependency omits a version.

When a class in `app` directly imports `org.apache.commons.lang3.StringUtils`, declaring the dependency directly like this is also **good practice**: you do not depend on whether `lib-a` continues to carry that transitive dependency.

### 7.3. Declare Directly with a Different Version

If `app` declares:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
</dependency>
~~~

then the explicit version on `app`'s direct declaration is typically **used for that direct dependency**, even though the parent has managed version 3.14.0. When resolving the current project, distinguish **the direct version you wrote** from **the managed version policy intended for transitive dependencies**.

Do not add a direct dependency just to "defeat" the parent without explaining the intent. If the whole team needs a new version for all modules, updating the `dependencyManagement` policy may be clearer; if one module has a special compatibility requirement, document and test the reason for the override.

### 7.4. Place `dependencyManagement` in `app` Itself

If `app` adds a management entry for `commons-lang3:3.15.0` in **`app`'s POM `<dependencyManagement>`**, that entry normally takes precedence over the corresponding entry inherited from the parent for **`app`**.

Project-level configuration snippet example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.15.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If `app`'s dependency graph has a path to Commons Lang, the new managed version can be selected for `app`. **`lib-a` still keeps its own policy**, without modifying `lib-a`'s POM or already-built bytecode.

When trying a new version, verify that the artifact exists, is binary compatible, check its accompanying dependencies, and verify runtime behavior. Do not treat `dependency:tree` "picking the version" as proof that the application is guaranteed to be compatible.

## 8. BOM: Managing a Whole Version Set and Affecting Transitives

A **BOM (Bill of Materials)** is a POM used to manage a set of versions for multiple related artifacts. A project can import a BOM using `type=pom` and `scope=import` **inside `dependencyManagement`**.

Example **configuration snippet with real BOM coordinates**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.10.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

A project using that BOM can declare JUnit Jupiter API without repeating the version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-api</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

**Note:** the two snippets above are **configuration fragments** to be inserted at the proper level of an appropriate POM; do not insert both into `lib-a` or `app` of the lab unless you intend to test with JUnit.

Maven imports the list of managed dependencies from the BOM; a BOM **does not automatically put all the libraries it manages onto the classpath**. If an artifact is already brought into the graph via a transitive path, the managed version taken from the BOM can influence how the version is selected.

### BOM and Parent Differ

- **Parent POM:** passes configuration via `<parent>` and inheritance, including `dependencyManagement`, properties, pluginManagement, and other elements.
- **Imported BOM:** brings **dependency management entries** of another POM into the managed versions policy; does not replace the project's parent and does not automatically inherit all build/plugin settings from the BOM.
- A traditional Maven POM allows only one `<parent>` declaration per project, whereas multiple BOMs can be imported inside `dependencyManagement`.

If you want to keep an entire suite of libraries in a framework aligned, a BOM is very useful. However, a new BOM version does not guarantee that third-party modules in the project are already compatible. Read release notes and run tests.

### Conflicts Between Multiple BOMs

Suppose a POM imports BOM X and then BOM Y, and both manage the same artifact A with two different versions. According to official Maven examples, **if the current POM does not declare its own management for A, the BOM imported first can determine the version for A**.

Conversely, a managed entry for A declared **directly in the current POM** can take precedence over entries from imported BOMs. That is why BOM import order and project-level overrides should be inspected rather than guessed.

It is not guaranteed that "the BOM with the higher version automatically wins". Check `help:effective-pom` and `dependency:tree` in **the module that actually uses the library**.

## 9. Management by Coordinate Key: Not Just `artifactId` Alone

A management entry does not apply simply to every library with the same `artifactId` name. Maven uses coordinate information to identify managed dependencies, where the important fields generally include:

- `groupId` and `artifactId`;
- `type` (typically defaults to `jar` when omitted);
- `classifier` if present;
- managed fields such as version, scope, and exclusions where applicable.

For example, `org.example:tools:jar` does not necessarily have the same managed key as `org.example:tools:test-jar` with classifier `tests`. When a managed version "has no effect", check the full coordinates and artifact type/classifier, not just the name.

### Managed Scope and Exclusions Are Not Ignored

`dependencyManagement` can manage more information than `<version>`. For example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>service-client</artifactId>
            <version>2.3.0</version>
            <scope>runtime</scope>
            <exclusions>
                <exclusion>
                    <groupId>com.example</groupId>
                    <artifactId>legacy-bridge</artifactId>
                </exclusion>
            </exclusions>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative configuration snippet**, not an artifact guaranteed to exist. It shows that a managed entry can describe scope/exclusions for a dependency declared/referenced in an applicable context.

Do not conclude that putting `scope=runtime` in management creates a runtime dependency on its own. The artifact must be referenced. Furthermore, the effective scope still depends on transitive paths and scope mediation rules. Always inspect the actual graph.

**Distinction from exclusions on a direct dependency:** when you only want to remove a library from **one specific path**, placing `<exclusions>` on the dependency that pulls it in is usually clearer. If an exclusion removes a dependency actually needed at runtime, the application can fail. Do not overuse exclusions to mask version conflicts without identifying the cause.

## 10. Effective POM Does Not Replace Dependency Tree

The two tools answer two different questions.

| Tool | What Does It Ask? | Limitations |
| --- | --- | --- |
| `mvn help:effective-pom` | What does the current POM look like after inheritance, profiles, and merged dependency management? | Not a readable graph listing all final transitive paths. |
| `mvn dependency:tree` | Which dependencies were actually resolved and which versions/scopes were selected in the project? | Must inspect the right module, filters, and display options; output may be abbreviated. |
| `mvn dependency:build-classpath` | What is the classpath of selected dependencies for a given scope? | Does not include the app's own output classes; Java launcher setup is still needed. |
| `mvn help:active-profiles` | Which Maven profiles are active? | Does not automatically explain every version conflict. |
| `mvn --version` | Which Maven/JDK is performing resolution/build? | Not the dependency version policy. |

### Quick Check Commands

~~~bash
mvn -f app/pom.xml help:effective-pom -Doutput=effective-pom.xml
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -Dverbose
~~~

In `app`'s effective POM, locate the managed `commons-lang3 3.14.0` entry. In the dependency tree, locate the **final version** that `app` actually uses. If you still see 3.12.0, check whether the parent resolved properly, whether a profile altered the managed version, whether a direct dependency has an explicit version, and whether type/classifier match.

### Note When Running a Single Module in a Reactor

From the root, if you only run:

~~~bash
mvn -pl app package
~~~

while `lib-a` has not yet been built/installed into the local repository, Maven may not find the `lib-a:1.0-SNAPSHOT` artifact. When you need to build dependent modules in the same reactor, you can use:

~~~bash
mvn -pl app -am package
~~~

`-am` tells Maven to also build the reactor projects that the selected module depends on. In the main walkthrough, `mvn clean install` installed `lib-a` into the local repository so standalone `-f app/pom.xml` commands run smoothly.

## 11. Three Common Misconceptions That Cause Bugs

### 11.1. "I Managed Version 3.14.0, So Every Module Definitely Runs That Version"

Incorrect. Parent version management is an **inherited policy**, but a module can have an explicit direct version, its own management entry, or a different graph.

In practice:

~~~text
lib-a POM: direct commons-lang3:3.12.0
app POM:   transitive commons-lang3 managed to 3.14.0
~~~

Both can be true simultaneously. Inspect **the specific module and resolution context**.

### 11.2. "Putting a Dependency into `dependencyManagement` Makes Maven Download and Package It Automatically"

No. A management entry does not make a dependency appear in the graph without a referencing path. And Maven's **plain JAR** does not automatically bundle all dependencies, even those with `compile` scope. To run Java, you still need an appropriate classpath or a packaging plugin/launcher aligned with the application's architecture.

### 11.3. "Dependency Tree Selected the New Version, Which Means Runtime Is Guaranteed to Work"

No. The new version's API may be incompatible with an intermediate library, even though Maven compiles and resolves successfully. For example, code compiled against a class/method of 3.12.0 while runtime 3.14.0 changed the API incompatibly (this is a **hypothetical** scenario for any library). At runtime, `NoSuchMethodError`, `NoClassDefFoundError`, or behavioral bugs can occur.

**Mediation resolves version selection; it does not prove binary compatibility.** In a real project, run unit tests and integration tests after changing managed versions, and review advisories and release notes.

## 12. Managing Versions for Security Upgrades: Benefits and Limits

A practical reason to use `dependencyManagement` is controlling transitive dependencies when you need to avoid a problematic version.

Hypothetical example:

~~~text
app
└── client-sdk
    └── parser-lib:1.2 (version to replace)
~~~

You can manage `parser-lib:1.5` in app's effective POM, so Maven selects the new version provided the dependency remains validly referenced. However:

1. **Check the advisory source** to know which version actually contains the patch.
2. **Check binary/API compatibility** with client-sdk.
3. **Check other paths** that could pull in additional versions or differently named artifacts.
4. **Verify the actual runtime version** via the dependency tree, built artifact, and classpath/container.
5. **Re-test** before releasing.

Do not pick versions by gut feel or just because of a "larger number". Some upgrades require code changes or aligning an entire library family via a BOM. In an ecosystem governed by a framework BOM, updating a single dependency in isolation can break its compatibility matrix.

### Version Ranges and SNAPSHOTs

Some POMs use version ranges, version properties, or `-SNAPSHOT`. The effect of management can interact with version constraints and resolution policies. For reproducible builds:

- Prefer fixed versions approved for release.
- Avoid letting the build environment pull versions that change over time without a control process.
- Record the BOM/parent versions in use.
- Inspect the actual graph instead of inferring solely from properties.
- When strict version/range rules exist, consult the POM reference and resolver errors rather than forcing a conflicting version and assuming the build is safe.

## 13. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Added only `dependencyManagement`, yet code importing classes still fails to compile | Dependency not declared directly or no transitive path to the artifact. | Add to `<dependencies>` if source code actually uses the library; management only manages. |
| `lib-a` POM specifies 3.12.0, yet `app` uses 3.14.0 | `app` or its parent manages transitive version 3.14.0. | Inspect `app`'s effective POM and `dependency:tree`. |
| Changed managed version in parent, yet one module still uses the old version | Module has a direct version, its own management, or different coordinates/type. | Compare POMs and dependency trees **per module**. |
| Added a direct dependency with a version, expecting management to force it to another version | Direct declarations with an explicit version have their own precedence role. | Omit the direct version to use management if that is the policy, then test. |
| Looked only at nearest path and mispredicted the version | Managed version can take precedence over mediation for transitive dependencies. | Look for `dependencyManagement` policies and imported BOMs. |
| Two equal-depth branches select an "unexpected" version | `first declaration wins` when no management/other constraint exists. | Inspect dependency order in the POM and the full tree. |
| Imported two BOMs, yet version differs from expected | BOM import order and management entries in the current POM can decide. | Check import order, local overrides, and effective POM. |
| Managed `commons-lang3`, yet a plugin dependency fails | Project dependencyManagement does not govern plugin transitive dependencies. | Inspect `pluginManagement`, plugin versions, and plugin dependencies. |
| `mvn dependency:tree` shows only one version, seemingly no conflict | Maven mediation already chose one version; omitted branches may be hidden. | Use `-Dverbose` (if supported by plugin), remove filters, compare source POMs. |
| `NoSuchMethodError` after bumping a managed version | Intermediate library may not be binary compatible with the selected version. | Compare actual compile/runtime JARs, run integration tests, pick a compatible version. |
| `ClassNotFoundException` when running JAR | Java launcher classpath is missing dependencies or packaging differs from expected. | Use an appropriate dependency classpath; do not confuse a plain JAR with a fat JAR. |
| `mvn -f app/pom.xml` cannot resolve `lib-a` | Module `lib-a` is not installed or not in the invocation's reactor. | Build the reactor via `mvn clean install` or use `-pl app -am` appropriately. |
| Local and CI results differ | Different Maven/JDK/parent/profile/settings/BOM, updated snapshot, or separate cache. | Record build configuration, active profiles, and dependency tree in each environment. |
| Management has no effect on an artifact with a classifier | Management entry does not match the dependency's type/classifier. | Check full coordinates and the effective POM. |

## 14. Standard Verification Workflow in Real Projects

When a library appears with an unexpected version:

1. **Select the right module:** investigate the project that actually produces the failing artifact, not only the parent.
2. **Check direct dependencies:** does the module POM declare an explicit version?
3. **Check management:** what versions do the current POM, parent, active profiles, and imported BOMs manage?
4. **Check the graph:** run `dependency:tree` to identify paths and the final version.
5. **Check the runtime classpath:** which artifacts are actually placed into the launcher, WAR, container, or executable archive?
6. **Verify compatibility:** API/ABI, patches, framework matrices, integration tests.
7. **Fix at the right source:** policy in parent/BOM, direct declaration, or scope/exclusion as needed.
8. **Clean build and re-verify:** store the dependency tree alongside release artifacts if traceability is needed.

A simplified way to express the version decision:

~~~text
Is there a direct dependency with an explicit version?
   ├── Yes → check the direct version in the current POM.
   └── No
        ├── Is there a managed version matching the coordinates?
        │      └── Yes → apply the appropriate management policy.
        └── No → follow dependency mediation / version constraints.

Then: verify tree + tests + runtime artifact.
~~~

This is only a **quick mental diagram**, not full pseudocode for the Maven Resolver. For version ranges, scopes, exclusions, complex BOMs, or plugin-specific resolution, results must be verified using real Maven tools.

## 15. Exercises and Self-Assessment Questions

### Practice 1 — Reproduce the 3.12.0 and 3.14.0 Results

1. Create all three POMs and two Java 17 classes as instructed.
2. Run `mvn clean install` from the root.
3. Run dependency tree in `lib-a`, confirming it uses Commons Lang **3.12.0**.
4. Run dependency tree in `app`, confirming it uses Commons Lang **3.14.0**.
5. Use `dependency:build-classpath` to produce the runtime classpath, run `App`, and confirm **`Hello, Maven!`**.
6. Explain: why was `lib-a`'s POM not modified by Maven to 3.14.0?

### Practice 2 — Test Different Version Sources

1. On a copy of the exercise, remove the managed Commons Lang entry in the parent and check the transitive version in `app`.
2. Restore the 3.14.0 management, then add a direct Commons Lang dependency in `app` **without a version**. Observe which version management supplies.
3. Try declaring direct version 3.12.0 in `app`, and explain why it differs from the managed transitive case.
4. Put a different managed version in `app`'s POM and verify precedence against the parent.
5. Use an appropriate BOM for another library family, and explain why `import`ing a BOM **does not automatically add all JARs to the classpath**.

### Self-Check Questions

- When does Maven use nearest definition, and when does it use first declaration?
- Does `dependencyManagement` create a new dependency on its own?
- How can management in a parent affect transitive dependencies of a child module?
- Must a direct dependency with an explicit version always match the version managed by its parent?
- Does `dependencyManagement` change the versions of dependencies belonging to Maven plugins?
- Why is it necessary to use both `help:effective-pom` and `dependency:tree`?
- If the selected version differs from the version an intermediate library was compiled against, what risks remain?
- When should a dependency be declared directly even if the library already arrives via the transitive graph?

## 16. Conclusion

**`dependencyManagement` is not a list of JARs to install, but a policy managing dependency versions and select attributes.** When a transitive dependency appears in the graph, a managed version can take precedence over nearest/first mediation outcomes. Direct dependencies with explicit versions and parent/child/BOM management follow their own precedence rules.

In practice, `lib-a` declares Commons Lang **3.12.0** while `app` inherits management for **3.14.0**, so `app` can use 3.14.0 in its own graph without altering `lib-a`'s POM. Pinning the right version makes builds easier to control; **API/binary compatibility and the runtime classpath must still be verified through testing**.

**Remember:** *Check the effective POM to know the policy; check the dependency tree to know the selected version; check the artifact/runtime to know what the program actually uses.*

## Official Documentation

- Maven — Introduction to the Dependency Mechanism (dependency mediation, dependency management, BOM): https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Maven — POM Reference: https://maven.apache.org/pom.html
- Maven Dependency Plugin — `dependency:tree`: https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html
- Maven Dependency Plugin — `dependency:build-classpath`: https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html
- Maven Help Plugin — `help:effective-pom`: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
