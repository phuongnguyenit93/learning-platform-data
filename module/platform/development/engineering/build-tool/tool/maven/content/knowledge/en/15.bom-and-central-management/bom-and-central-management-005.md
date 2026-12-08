# Distinguishing using a POM as a parent vs importing it as a BOM

## 1. Two ways to reuse a POM, two different outcomes

In Maven, the same `pom.xml` file can be used **as a parent POM** for a project or, if structured appropriately, **imported as a BOM**. Both operations can help projects share dependency versions, yet their purposes and inheritance scopes are very different.

**As a parent:**

```xml
<parent>
    <groupId>dev.lesson</groupId>
    <artifactId>shared-platform</artifactId>
    <version>1.0.0</version>
</parent>
```

**Imported as a BOM:**

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>shared-platform</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

These are **two XML snippets placed in the consuming project's POM**, not two complete POMs. In both cases, `shared-platform` is an artifact with `packaging=pom` that already exists or can be resolved. However:

- **`<parent>` establishes a project-model inheritance relationship:** the child can inherit `groupId`, `version`, `properties`, `dependencyManagement`, build configuration, `pluginManagement`, applicable plugin executions, and many other parts of the parent.
- **BOM import brings in only the managed dependencies list** of the imported effective POM: it manages dependency versions/scopes and related metadata, **without inheriting build configuration, arbitrary properties, plugin versions, groupId, or project version** from that POM.

Therefore, the question is not "which way is better in every case?", but **"do I need to inherit the full build standard, or do I only want to use the dependency version set?"**.

## 2. Quick comparison of what is actually reused

| Aspect | Using `<parent>` | Importing POM as a BOM |
| --- | --- | --- |
| Declaration location | `<project><parent>` | `<project><dependencyManagement><dependencies>` |
| POM coordinates | `groupId:artifactId:version` | `groupId:artifactId:version` + `type=pom` + `scope=import` |
| Source POM packaging requirement | `pom` | `pom` in Maven 3.x / POM model 4.0.0 import |
| Relationship with consuming POM | **Inheritance** | **Import managed-dependency metadata** |
| Consumer's `groupId` and `version` | Can be inherited when child does not declare them | **Not** automatically inherited |
| Consumer's `artifactId` | Must have its own artifactId | Must have its own artifactId |
| Source POM's `<properties>` | Can be inherited | **Not** imported as consumer's properties |
| `<dependencyManagement>` | Inherited/merged | Managed entries from the effective BOM are imported |
| Source POM's `<dependencies>` | Can be inherited as child dependencies | **Does not** automatically import these dependencies |
| `<build><plugins>` and plugin executions | Can be inherited per `inherited`/merge rules | **No** |
| `<pluginManagement>` | Can be inherited | **No** |
| Source `<repositories>` | Can be inherited | Not imported as consumer repositories |
| Can multiple POMs be used together? | **One direct parent** | Can import **multiple BOMs** |
| Automatically adds all managed libraries to classpath? | Dependency management does not; inherited `dependencies` can | **No** |
| Primary purpose | Standardize child project model and build | Synchronize dependency versions/metadata across projects |

Distinguishing **"inheriting parent `<dependencies>`"** from **"importing `<dependencyManagement>` from a BOM"** is key. If a parent has an ordinary dependency in `<dependencies>`, the child can inherit that dependency. By contrast, a BOM import **does not automatically pull all JARs** listed in the source POM, even if the BOM contains `<dependencies>`.

## 3. Parent POM: standardizing both project coordinates and how to build

A parent POM can centralize many organizational standards such as:

- Default group/version for modules released together.
- `<properties>`: encoding, `maven.compiler.release`, environment names, or shared default parameters.
- `<dependencyManagement>`: standard dependency versions.
- `<pluginManagement>`: versions of Compiler, Surefire, Jar, JaCoCo, Checkstyle plugins.
- `<build><plugins>`: plugin configurations/executions intended to apply through inheritance.
- Repositories, plugin repositories, reporting, and appropriate metadata.

Parent POM example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>greeting-api</artifactId>
                <version>1.0.0</version>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

A child may only need to declare:

```xml
<parent>
    <groupId>dev.lesson</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
</parent>
<artifactId>order-service</artifactId>
<dependencies>
    <dependency>
        <groupId>dev.lesson</groupId>
        <artifactId>greeting-api</artifactId>
    </dependency>
</dependencies>
```

This is an **excerpt** to place inside a full `<project>`. The child omits top-level `groupId` and `version` because they can be inherited from the parent; the `greeting-api` dependency also needs no version because the parent manages it. The Java release property and compiler plugin version are inherited from the parent's build configuration.

### Does `pluginManagement` automatically run every plugin?

**No.** `pluginManagement` mainly provides configuration/versions for plugins when they are used—for example, explicitly invoked or bound into the lifecycle by packaging. It **does not** generate arbitrary plugin executions on its own. If you need a check that always runs at `verify`, configure the appropriate plugin execution and phase while accounting for inheritance rules.

Conversely, plugin executions placed inside `<build><plugins>` of the parent can be inherited by the child by default unless configured otherwise. **BOM import brings along none of those build plugins.**

### `relativePath` and how Maven finds the parent

```xml
<parent>
    <groupId>dev.lesson</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../company-parent/pom.xml</relativePath>
</parent>
```

`relativePath` helps Maven locate the parent POM **on the filesystem** before falling back to appropriate repository sources. The default is normally `../pom.xml`. To resolve via repositories instead, Maven 3 supports `<relativePath/>` to skip the local path check. Maven verifies parent coordinates; **do not point `relativePath` at a POM with a different GAV** even if the filename matches.

Condition for the parent to take effect: Maven must be able to build the **effective parent model**, even when the parent is not built in the same command. The parent can still come from a local/remote Maven repository.

## 4. BOM import: bringing only dependency management rules into the consumer

A common BOM (Bill of Materials) in Maven 3 is a POM with `<packaging>pom</packaging>` that centralizes `<dependencyManagement>` for a set of compatible libraries.

Example `greeting-bom/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson</groupId>
    <artifactId>greeting-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>greeting-api</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>greeting-client</artifactId>
                <version>1.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

An application that already inherits an organizational parent can **simultaneously** import the BOM of another library set:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeting-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
<dependencies>
    <dependency>
        <groupId>dev.lesson</groupId>
        <artifactId>greeting-client</artifactId>
    </dependency>
</dependencies>
```

Maven merges the **managed entries** from the BOM's effective POM into the consumer's dependency management process. `greeting-client` appears because the consumer declared it in `<dependencies>`, **not** because importing the BOM added it automatically.

### Rules for placing `scope=import`

In Maven 3 / POM model 4.0.0, `import` is a **special** scope used only with a dependency having **`<type>pom</type>`** inside **`<dependencyManagement>`**.

Incorrect usage:

```xml
<dependencies>
    <dependency>
        <groupId>dev.lesson</groupId>
        <artifactId>greeting-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
    </dependency>
</dependencies>
```

That places the import in regular `<dependencies>`, which is not where Maven handles BOM imports.

### `import` does not turn a dependency into `compile`

`compile`, `runtime`, `test`, and `provided` affect the classpath and transitivity of real dependencies. `import` is **not** a runtime/compile scope of a library: it instructs Maven to take a **list of managed dependencies** from another POM. A BOM does not create "one JAR containing all libraries," nor does it put BOM dependencies onto the classpath automatically.

## 5. Can the same POM act as both parent and imported BOM?

**Yes**, if the source POM is a suitable POM with `packaging=pom` and `<dependencyManagement>`. In Maven 3, a consuming project can use it in **either way**:

- A child using `<parent>`: receives parent inheritance, including managed dependencies and inherited build sections.
- Another project importing it with `<type>pom</type>`/`<scope>import</scope>`: receives only the applicable dependency management content, **not** properties or `pluginManagement` from the source POM.

Maven does not decide the scope based on whether the file is named `*-parent` or `*-bom`. **The location and reference syntax in the consuming POM** determine whether Maven treats it as a parent relationship or a BOM import.

While sharing one POM for both roles works in small projects, **combining them is not always advisable** in large systems. Reasons:

1. Changing the parent's compiler, test plugin, or reporting is a **build policy** change, which should not necessarily force other teams to upgrade dependency sets.
2. A BOM is a **version alignment** contract usable by projects that already have their own parents.
3. Separating parent POM and BOM makes upgrades, compatibility, testing, and release management more independent.
4. Combining them can mislead BOM users into thinking they are receiving build standards as well, when in fact they are not.

The next example intentionally uses **the exact same `shared-platform` POM for both roles** to demonstrate how the two mechanisms behave differently.

## 6. Java 17 hands-on: one platform POM, two consumption styles

This example consists of four independent Maven projects. Three things to observe:

1. Both `parent-app` and `bom-app` can use `greeting-api:1.0.0` **without declaring a version on the dependency**.
2. `parent-app` inherits `groupId/version`, the `platform.label` property, and compiler configuration from `shared-platform`.
3. `bom-app` receives only the managed dependency entry. It **must declare separately** its own project coordinates, Java release, and compiler plugin configuration/version if it wants to actively match the same build standards.

### 6.1. Directory structure

```text
inherit-vs-import/
├── greeting-api/
│   ├── pom.xml
│   └── src/main/java/dev/lesson/api/Greeting.java
├── shared-platform/
│   └── pom.xml
├── parent-app/
│   ├── pom.xml
│   └── src/main/java/dev/lesson/parent/App.java
└── bom-app/
    ├── pom.xml
    └── src/main/java/dev/lesson/bom/App.java
```

**Note:** There is no aggregator POM at `inherit-vs-import/`, and the four projects are **not** built as a single reactor in one command. The commands below use `mvn -f`. This cleanly separates **parent/BOM resolution** from **multi-module aggregation**.

### 6.2. Real library — `greeting-api/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>greeting-api</artifactId>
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
        </plugins>
    </build>
</project>
```

File `greeting-api/src/main/java/dev/lesson/api/Greeting.java`:

```java
package dev.lesson.api;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from shared API";
    }
}
```

The library has no external dependencies. `greeting-api` provides a static method for both applications to call; its real version is `1.0.0`.

### 6.3. Shared POM — `shared-platform/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>shared-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <platform.label>parent-inherited</platform.label>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>greeting-api</artifactId>
                <version>1.0.0</version>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

This POM **contains all of these**:

- Managed dependency metadata for `greeting-api:1.0.0`.
- Properties `maven.compiler.release=17` and `platform.label=parent-inherited`.
- Compiler Plugin version `3.13.0` in `pluginManagement`.
- Potential parent coordinates `dev.lesson:shared-platform:1.0.0`.

Because packaging is `pom`, it is not a JAR containing the `Greeting` class.

### 6.4. Application using `shared-platform` as parent — `parent-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.lesson</groupId>
        <artifactId>shared-platform</artifactId>
        <version>1.0.0</version>
        <relativePath>../shared-platform/pom.xml</relativePath>
    </parent>

    <artifactId>parent-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeting-api</artifactId>
        </dependency>
    </dependencies>
</project>
```

`parent-app` **does not declare** the following elements at the top level:

- `groupId`: inherits `dev.lesson`;
- `version`: inherits `1.0.0`;
- `maven.compiler.release`: inherits `17`;
- `platform.label`: inherits `parent-inherited`;
- compiler plugin version: receives `pluginManagement` from parent;
- version of `greeting-api`: inherits `dependencyManagement` from parent.

In the `jar` lifecycle, the default compiler plugin is used and the parent's managed configuration applies. Since `maven.compiler.release=17` is inherited, the module's code compiles targeting Java 17 if the JDK/toolchain is compatible.

File `parent-app/src/main/java/dev/lesson/parent/App.java`:

```java
package dev.lesson.parent;

import dev.lesson.api.Greeting;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("parent: " + Greeting.message());
    }
}
```

### 6.5. Application importing the same POM only as a BOM — `bom-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>bom-app</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>shared-platform</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeting-api</artifactId>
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
```

Why does `bom-app` need lines that `parent-app` does not?

- `<groupId>` and `<version>2.0.0</version>` are the coordinates of **`bom-app` itself**; BOM version `1.0.0` **does not become the application's version**.
- `<maven.compiler.release>17</maven.compiler.release>` and `project.build.sourceEncoding` are **declared directly** in the consumer because BOM import **does not inherit** those properties.
- Compiler Plugin version `3.13.0` is declared in the consumer; `pluginManagement` of `shared-platform` **does not** come along with the import.
- `greeting-api` needs no version because the imported managed entry from `shared-platform` already supplies `1.0.0`.

File `bom-app/src/main/java/dev/lesson/bom/App.java`:

```java
package dev.lesson.bom;

import dev.lesson.api.Greeting;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("bom: " + Greeting.message());
    }
}
```

### 6.6. Building the four projects

Requirements: JDK 17+, a Maven version compatible with Compiler Plugin `3.13.0`, and ability to download Maven plugins via repository/mirror if uncached.

From `inherit-vs-import/`:

```bash
mvn -version
mvn -f greeting-api/pom.xml clean install
mvn -f shared-platform/pom.xml install
mvn -f parent-app/pom.xml clean package
mvn -f bom-app/pom.xml clean package
```

**Why is this order right?**

1. `greeting-api` is installed into the local Maven repository so both applications can resolve the dependency.
2. `shared-platform` is installed as a **POM artifact**. `parent-app` can use `relativePath` to find its parent on the filesystem, whereas **`bom-app` must resolve the imported BOM** from a repository. Installing first avoids depending on an unpublished submodule.
3. Both applications build with Maven, yet **receive configuration through two different mechanisms**.

Main outputs after building:

```text
greeting-api/target/greeting-api-1.0.0.jar
parent-app/target/parent-app-1.0.0.jar
bom-app/target/bom-app-2.0.0.jar
```

There is no `shared-platform-1.0.0.jar` containing application libraries; `shared-platform` has packaging `pom`.

### 6.7. Running the Java programs and observing stdout

With **Linux/macOS/Bash**, from `inherit-vs-import/`:

```bash
java -cp "parent-app/target/parent-app-1.0.0.jar:greeting-api/target/greeting-api-1.0.0.jar" dev.lesson.parent.App
java -cp "bom-app/target/bom-app-2.0.0.jar:greeting-api/target/greeting-api-1.0.0.jar" dev.lesson.bom.App
```

Exact stdout of both applications, in command order:

```text
parent: Hello from shared API
bom: Hello from shared API
```

With **Windows PowerShell**, the classpath separator is `;`:

```powershell
java -cp "parent-app\target\parent-app-1.0.0.jar;greeting-api\target\greeting-api-1.0.0.jar" dev.lesson.parent.App
java -cp "bom-app\target\bom-app-2.0.0.jar;greeting-api\target\greeting-api-1.0.0.jar" dev.lesson.bom.App
```

**Important:** These are two separate applications; the output above represents the contents of two consecutive runs. Ordinary JARs do not package all dependencies inside themselves, so the Java command must put `greeting-api` on the runtime classpath. Do not assume `java -jar` works since no `Main-Class` manifest entry was configured.

### 6.8. Verifying inheritance vs import with Maven Help Plugin

Run:

```bash
mvn -f parent-app/pom.xml -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -f parent-app/pom.xml -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -f parent-app/pom.xml -q help:evaluate -Dexpression=platform.label -DforceStdout
```

Expect **three corresponding values**:

```text
dev.lesson
1.0.0
parent-inherited
```

Those are outputs from **three separate Maven invocations**, not three values printed automatically by one command.

For the BOM consumer:

```bash
mvn -f bom-app/pom.xml -q help:evaluate -Dexpression=project.version -DforceStdout
```

Expected value:

```text
2.0.0
```

This is the version declared by `bom-app` itself, **not** version `1.0.0` of the imported POM.

Try evaluating:

```bash
mvn -f bom-app/pom.xml help:evaluate -Dexpression=platform.label
```

Because `bom-app` does not declare `platform.label` itself and does not have `shared-platform` as its parent, the imported BOM **does not carry `platform.label` across**. Help Plugin may report the expression as having no value/invalid depending on version; do not assume it prints an exact empty string. This is an important check because BOMs sometimes contain internal properties used to compute managed entry versions.

### 6.9. Comparing effective POM and dependency tree

```bash
mvn -f parent-app/pom.xml help:effective-pom
mvn -f bom-app/pom.xml help:effective-pom

mvn -f parent-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
mvn -f bom-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

In `parent-app`'s effective POM, look for:

- inherited `groupId=dev.lesson` and `version=1.0.0`;
- property `platform.label`;
- property `maven.compiler.release=17`;
- managed dependency `greeting-api:1.0.0`;
- compiler plugin version `3.13.0` coming from `pluginManagement`.

In `bom-app`'s effective POM, you will see `groupId=dev.lesson`, `version=2.0.0` **declared by itself**; managed `greeting-api:1.0.0` appears due to import; Java release and compiler version are present because **the BOM app itself declared them**, not due to import. `platform.label` is not inherited.

Expected dependency tree content:

```text
dev.lesson:parent-app:jar:1.0.0
\ - dev.lesson:greeting-api:jar:1.0.0:compile

dev.lesson:bom-app:jar:2.0.0
\ - dev.lesson:greeting-api:jar:1.0.0:compile
```

Branch syntax and `[INFO]` log prefixes in actual output may differ. **`shared-platform` does not appear as a regular JAR dependency** in either application's tree: serving as parent or importing a BOM does not create a direct classpath dependency on the POM artifact.

## 7. What if the source POM contains `<dependencies>`?

This is a useful distinction in projects with large parents.

Suppose the shared POM directly declares:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>runtime-helper</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

This is only an **illustrative snippet** with hypothetical coordinates, not added to the runnable example above.

- If this POM is a **parent**, regular dependencies in the parent's `<dependencies>` **can be inherited as dependencies of the child**, per merge/inheritance rules.
- If **importing that POM as a BOM**, Maven only imports managed entries of `dependencyManagement`; regular `<dependencies>` entries **do not** become dependencies of the consumer.

Because inherited `dependencies` can bloat the classpath of every child, **shared parents should usually put versions in `dependencyManagement` and let children declare the dependencies they actually need** rather than putting every library into the parent's `<dependencies>`.

## 8. `dependencyManagement` is not `pluginManagement`

Both sections contain the word "management," yet control **two separate mechanisms**.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeting-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Manages **project dependencies** and can affect transitive dependencies.

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Manages **plugin version/configuration** for the compiler plugin when invoked/bound to the lifecycle.

**BOM import does not pull `pluginManagement` from the source POM.** A BOM managing `greeting-api` says nothing about the compiler plugin; conversely, a compiler plugin version placed in a parent does not change the version of dependency `greeting-api`.

Do not use dependency management expecting to "force a version of a Maven plugin's transitive dependency." Plugin dependencies live in the plugin's own classpath; handle them with appropriate plugin configuration mechanisms.

## 9. Inheritance, module aggregation, and BOM import are three different relationships

A POM can be:

- Designated as `<parent>` by child projects → **inheritance**.
- Declaring `<modules>` as an aggregator POM → **reactor aggregation**.
- Imported inside `<dependencyManagement>` → **managed-dependency import**.

The three relationships **do not imply one another**.

Example:

```xml
<modules>
    <module>service-a</module>
    <module>service-b</module>
</modules>
```

The `<modules>` block tells Maven which modules participate in the build reactor when invoked from the aggregator POM. It **does not require** `service-a` and `service-b` to inherit from the aggregator as parent. Conversely, a child can have an external parent from a repository and still participate in another aggregator's reactor.

A POM having `<packaging>pom</packaging>` is also **not enough** to make it a BOM in terms of usage. POM packaging is only the baseline requirement, whereas `dependencyManagement` contents and how consumers import it are what define it.

### Why must an imported BOM be available before the consumer builds its model?

Maven must construct the effective model, including BOM imports, **before running compile/package**. If a BOM is merely an unresolved module inside a reactor build and a consumer tries to import it immediately, model building may fail. Especially avoid circular references where a BOM imports a consumer POM or its ancestor.

In the demo above, `mvn -f shared-platform/pom.xml install` runs before `mvn -f bom-app/pom.xml clean package` to ensure the imported POM is present in the local repository.

## 10. Multiple BOMs, parents, and version overrides

An organization may place managed dependencies in a parent, in imported BOMs, and directly in the application POM. Maven must merge these declarations to determine the **managed version** and ultimately resolve the dependency tree.

### Consumer explicitly managing a dependency

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeting-api</artifactId>
            <version>1.1.0</version>
        </dependency>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>shared-platform</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **illustrative snippet**: if the consumer itself declares managed version `greeting-api:1.1.0`, it can override the matching dependency entry from the imported BOM. However, `greeting-api:1.1.0` must actually exist and be compatible; do not substitute this snippet into the demo files without publishing the new version first.

### Directly declaring a dependency with a version

```xml
<dependencies>
    <dependency>
        <groupId>dev.lesson</groupId>
        <artifactId>greeting-api</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
```

This is a **direct dependency** with a specified version; it does not leave the version blank for the BOM to fill in. When you want all versions to come from the BOM, normally omit `<version>` on managed direct dependencies.

### Two imported BOMs managing the same artifact

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>foundation-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>feature-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If both BOMs supply a managed entry for **the same dependency** and the consumer has no explicit entry overriding it, the standard Maven import rule is that **the earlier-imported BOM wins** for the duplicate entry. This is not a "pick the newer version" rule, and certainly not nearest definition in the dependency graph.

If a dependency resides in the parent's `dependencyManagement` and is also supplied via import in a child, the effective merge affects the actual version. Instead of guessing from isolated POM fragments, use:

```bash
mvn help:effective-pom
mvn dependency:tree
```

Run them on the exact project being inspected. **Effective POM** shows dependency/plugin management and properties after merging; **dependency tree** shows the final selected artifacts/versions/scopes.

### Dependency management also affects transitives

If a library is pulled in through a transitive dependency and the consumer manages that library's version, Maven can use the consumer's managed version instead of the version suggested by the intermediate dependency. Both parent and BOM can provide this type of management. That does not guarantee ABI compatibility; after changing versions, compile/test/runtime verification is needed.

## 11. How to choose a parent, BOM, or combination in real projects

### Case A: same organization, identical build standards

Multiple backend modules in one repository share Java 17, Surefire, JaCoCo, Checkstyle, release processes, and repositories. A **Parent POM** fits because it lets modules inherit one build standard. Place dependency versions in `dependencyManagement`; children only declare dependencies they actually need.

### Case B: sharing libraries across teams that already have their own parents

One team publishes a Java SDK consisting of `api`, `client`, and `testing`. Consuming teams have different company or framework parents. A **dedicated BOM** is appropriate because consumers import standard versions **without changing parents** or inheriting unwanted plugins.

### Case C: a project wants both build standards and external library versions

Entirely possible:

```xml
<parent>
    <groupId>dev.company</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>3.0.0</version>
</parent>

<artifactId>inventory-service</artifactId>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.vendor</groupId>
            <artifactId>vendor-sdk-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **illustrative excerpt**; `dev.company` and `dev.vendor` artifacts can only resolve if the organization actually publishes them.

The idea: parent manages **how to build**, BOM manages **SDK dependency versions**. This is usually the cleanest architecture when the two parts have independent upgrade lifecycles.

### Case D: the same POM used for both roles

Feasible as in the Java 17 example, yet you must document for users that **importing does not bring build policy**. As the number of consumers grows, consider splitting into two specialized artifacts to reduce coupling between plugin changes and dependency version changes.

## 12. Upgrading and version management

When changing parent:

```xml
<parent>
    <groupId>dev.lesson</groupId>
    <artifactId>shared-platform</artifactId>
    <version>1.1.0</version>
</parent>
```

Child projects can simultaneously receive changes to **managed dependencies, compiler/test plugins, build properties, and other inherited settings**. Therefore, upgrading a parent normally requires re-running builds, unit/integration tests, and checking the effective POM.

When upgrading a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>shared-platform</artifactId>
            <version>1.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If imported only as a BOM, the consuming project can receive **a new set of dependency versions**, yet **does not automatically receive a new compiler version, parent properties, or plugin executions** just because the source BOM also changed those settings.

**Release principle:** treat parents and BOMs as organizational configuration APIs. Write release notes, keep versions clear, test before upgrading, and avoid `LATEST`/uncontrolled dynamic versions. If sharing one POM for both roles, document clearly which changes affect parent consumers and which changes actually affect BOM consumers.

## 13. Common errors and diagnostics

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `Non-resolvable parent POM` | Parent not published/installed, wrong `relativePath`, wrong GAV, repo/auth error | Verify parent GAV, `relativePath`, or repository; do not rename a different POM as a "quick fix" |
| `Non-resolvable import POM` | BOM missing from local/remote repo, wrong type/version | Install/publish BOM separately first; check `type=pom`, GAV, and settings |
| `'dependencies.dependency.version' is missing` | Dependency lacks version and is not managed | Check effective `dependencyManagement`, valid BOM import, or parent |
| Imported BOM yet compiler did not change | Import does not inherit `pluginManagement` | Configure compiler directly or inherit a parent with build policy |
| Imported BOM yet `platform.label` is missing | BOM properties are not imported as consumer properties | Declare property in consumer/parent; inspect expressions in effective POM |
| Child version changed unexpectedly | Child omitted `version` so it inherited parent's | Declare child version if released separately; check `project.version` |
| Importing BOM does not make JARs appear | Management is not a dependency declaration | Declare needed libraries in `<dependencies>` |
| Version collision across multiple BOMs | Import order, local override, or parent management | Inspect effective POM and dependency tree |
| Reactor build fails immediately when BOM is unbuilt | Import must resolve POM during model building | Separate BOM and install/publish first; avoid dependency cycles |
| Tests pass yet production fails | Managed version compatibility not sufficiently verified, classpath differs | Run integration/smoke tests on final artifact |

**Do not use HTTP 401/403, Maven repository errors, or a test compilation failure to conclude that a POM cannot serve as both parent and BOM**; the issue may lie in access permissions or model building. Collect the exact error text and verify the GAV/source POM.

## 14. Misconceptions to avoid

**"Anything with `<packaging>pom</packaging>` is a BOM."** False. `pom` packaging can be used for parents, aggregators, BOMs, POM metadata, or combinations. BOM import is defined by `dependencyManagement` + `type=pom` + `scope=import`.

**"Importing a BOM is like inheriting a parent except omitting groupId."** False. BOM import does not inherit nearly the entire build model; it carries **dependency management**.

**"Importing a BOM puts every library in the BOM on the classpath."** False. `dependencyManagement` does not add dependencies automatically. JARs only enter the graph if there is an appropriate dependency declaration or qualifying transitive path.

**"Once you use a parent, you cannot import a BOM."** False. A project has one direct parent, yet it can import multiple BOMs and use BOMs different from its parent.

**"Every parent POM automatically builds its child modules."** False. The `<parent>` relationship does not equal declaring `<modules>` in an aggregator; both can exist independently.

**"BOM import manages the versions of all Maven plugins."** False. Plugin management is a separate mechanism. Do not confuse `dependencyManagement` with `pluginManagement`.

**"Properties defined in a BOM are definitely usable in the consuming project."** False. Expressions in a BOM are evaluated in the BOM's effective model; an imported BOM does not automatically pass its arbitrary properties to the consumer.

**"The BOM version must equal the application version."** False. A `1.0.0` BOM can manage `1.0.0` or other library versions while a project importing the BOM has version `2.0.0`, as in the example.

**"Upgrading a BOM is safe because only a version number changes."** Not guaranteed. Version upgrades can change API/ABI, transitive dependencies, and runtime behavior. Check the dependency tree and tests.

## 15. Hands-on checklist

- [ ] I know whether I need **inheritance of the build/project model** or only **managed dependency versions**.
- [ ] The source POM has `pom` packaging and appropriate managed dependencies when used as a Maven 3 BOM.
- [ ] `<parent>` is at the project level, and the parent POM resolves via `relativePath` or Maven repositories.
- [ ] BOM import is placed **inside `dependencyManagement`**, with `<type>pom</type>` and `<scope>import</scope>`.
- [ ] When importing a BOM, I do not expect to inherit compiler/test plugins, properties, `groupId`, or project version.
- [ ] The project declares libraries actually used inside `<dependencies>`, omitting versions only when managed.
- [ ] I distinguish `dependencyManagement` from `pluginManagement` and aggregator `<modules>`.
- [ ] I checked for managed-version conflicts when multiple BOMs or parent dependency management exist.
- [ ] I inspected `help:effective-pom` of **the exact consumer** to see the effective model.
- [ ] I inspected `dependency:tree` to see **which JARs are actually resolved**.
- [ ] When upgrading a parent or BOM, I run `mvn clean verify` and relevant integration tests.

**Conclusion:** Using a POM as a **parent** means **inheriting much of the project and build configuration model**. Importing it as a **BOM** means **taking managed-dependency entries to determine library versions/metadata**. Both approaches can reference **the exact same `packaging=pom` POM** yet produce different effects: `parent-app` receives both the property and compiler policy, whereas `bom-app` must configure its build itself even though both use the same `greeting-api:1.0.0`.

## Official documentation

- [Apache Maven — POM Reference: Inheritance, Parent POM, Dependency Management, Aggregation](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism: Importing Dependencies and BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)

> Version note: Maven 4 / model 4.1.0 adds dedicated BOM packaging in supported scenarios. This lesson intentionally uses common Maven 3 / POM model 4.0.0 syntax, which Maven 4 can process in compatibility mode; for new features, consult the guide for your exact Maven release.
