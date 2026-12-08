# `import` in `dependencyManagement` and what it means for BOMs (Maven)

## 1. Why is `scope=import` needed?

A Java application often uses an entire **suite of related libraries**: for example, an API, a client library, a JSON module, a logging module, or several components of the same framework. Those modules may release together or on different version schedules. If each project declares versions individually, it is easy to run into issues such as:

- the `client` module is at `2.4.0` while `model` stays on `2.1.0`;
- a transitive dependency pulls in an older version than expected;
- two microservices use inconsistent versions of the same library suite;
- every version bump requires editing dozens of `<version>` lines across multiple POMs.

Maven addresses version management through **`<dependencyManagement>`**. To share a **set of dependency management rules** across projects that do not necessarily share the same parent, Maven allows **importing a POM** via:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a typical **BOM (Bill of Materials) import** configuration for Maven 3.x and POM model 4.0.0. The coordinates `dev.example:example-bom:1.0.0` are illustrative only; they are not a public library you can automatically download. When imported successfully, Maven uses **the managed dependencies list from the BOM's effective POM** to participate in the consumer's dependency management.

**Key takeaway:** `import` is a way to **import dependency management metadata**. It is **not** a classpath scope like `compile`, `runtime`, or `test`; the BOM itself is not used as an application JAR.

## 2. Distinguishing `<dependencies>` and `<dependencyManagement>`

These two XML blocks look similar yet play very different roles:

| Where declared | How does Maven interpret it? | Automatically adds dependencies to classpath? |
| --- | --- | --- |
| `<dependencies>` | The project actually requires a direct dependency | Yes, subject to scope and resolution |
| `<dependencyManagement><dependencies>` | Supplies/manages version, scope, or metadata for a dependency **when it is used** | **Does not** add dependencies automatically |
| BOM imported with `import` inside `dependencyManagement` | Brings managed dependency declarations from another POM into the project's management | **Does not** automatically add all libraries in the BOM |

For example, suppose a BOM manages two artifacts:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>sample-api</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>sample-client</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If an application **only imports the BOM**, without declaring `sample-api` or `sample-client` in `<dependencies>` and without any transitive branch requiring them, Maven **does not** put those JARs onto the classpath just because they are listed in the BOM.

If the application declares:

```xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>sample-client</artifactId>
    </dependency>
</dependencies>
```

then Maven can obtain **version `1.0.0`** from dependency management after importing the BOM, avoiding repeating `<version>1.0.0</version>` in every consumer.

Having the BOM manage `sample-api` does not automatically make `sample-api` appear. However, if `sample-client`'s POM declares `sample-api` as an eligible transitive dependency, it can enter the graph; in that case, the consumer's management can also influence the selected version.

## 3. Why is `import` a "special" scope?

According to Maven's Dependency Mechanism, scopes such as `compile`, `provided`, `runtime`, and `test` affect **dependency usage stages and classpaths**. `import` is different:

- `import` is only supported on a **`<type>pom</type>`** dependency placed inside **`<dependencyManagement>`**.
- Maven replaces the import entry with the **effective managed-dependency list** of the referenced POM.
- A BOM import does not produce a JAR to compile/run, nor does it mean "download every library for compilation."
- The import mechanism can be recursive: one BOM can import another BOM and bring in its resolved managed dependencies.

Quick comparison table:

| Scope | Usually placed where | Typical meaning |
| --- | --- | --- |
| `compile` | Actual dependency in `<dependencies>` | Present on compile/runtime/test classpaths and can propagate transitively |
| `runtime` | Actual dependency | Needed at runtime/test; not needed on main compile classpath |
| `test` | Actual dependency | Only for compiling/running tests; does not propagate transitively by default |
| `provided` | Actual dependency | Present at compile/test; supplied by environment at runtime; does not propagate transitively |
| `import` | **`<dependencyManagement>` + `<type>pom</type>`** | Imports a managed dependencies list; **does not put the artifact on any classpath** |

Writing the following **is not a valid BOM import**:

```xml
<!-- Wrong usage: import is not inside dependencyManagement -->
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>example-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
    </dependency>
</dependencies>
```

Place `import` inside `<dependencyManagement>` as shown at the beginning of the lesson. Also do not omit `<type>pom</type>`, because dependencies default to type `jar`, whereas `import` requires a POM-type artifact.

## 4. What is a BOM, and how does it differ from a parent POM?

**BOM — Bill of Materials** is a POM publishing a **compatible set of versions for a group of artifacts** to be shared across applications. A Maven 3 BOM typically has `<packaging>pom</packaging>` and focuses on `<dependencyManagement>`.

A **Parent POM** is a POM selected via `<parent>`, which can pass many parts of the model down to child projects: properties, dependency management, plugin management, build settings, and inheritable declarations.

| Question | Parent POM | Imported BOM |
| --- | --- | --- |
| How many can a project choose? | One direct parent | Multiple BOMs can be imported |
| Syntax | `<parent>...</parent>` | `<dependencyManagement>` with `type=pom`, `scope=import` |
| Supplies managed dependency versions? | Yes | Yes |
| Inherits `<build><plugins>` or `<pluginManagement>` from that POM? | Yes, per inheritance rules | **No** |
| Inherits `<properties>` from that POM to consumers? | Parent properties can be inherited | **Not by default via normal import** |
| Automatically adds all of that POM's artifacts to runtime? | No, merely being a parent does not | No, merely importing a BOM does not |

Because Maven allows only one direct parent, BOMs are valuable when a project already inherits a corporate parent yet wants to adopt the version set of Spring, Jackson, Jakarta, or another framework.

**Watch out for properties:** if a BOM internally uses `${library.version}` in its managed entries, Maven evaluates them while building the BOM's effective model. However, consumers **should not assume** they can directly reference `${library.version}` properties defined inside the BOM by the same name. To control versions in a consumer, declare them in the consumer's `<dependencyManagement>` or follow the framework's documented mechanism; do not assume "BOM properties are imported automatically."

Version note: Maven 4 is introducing more dedicated BOM mechanisms (e.g., model 4.1.0, `bom` packaging, and compatible consumer POMs). This lesson focuses on the `type=pom` + `scope=import` syntax common in Maven 3.x/POM model 4.0.0; when upgrading to Maven 4, consult the documentation for the version in use.

## 5. Standard BOM structure in Maven 3.x

Suppose a team publishes two libraries:

```text
dev.lesson:api-model:1.0.0
dev.lesson:api-service:1.0.0
```

The BOM POM `dev.lesson:lesson-bom:1.0.0` can look like:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson</groupId>
    <artifactId>lesson-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>api-model</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>api-service</artifactId>
                <version>1.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Notable points:

- `<packaging>pom</packaging>`: this POM serves as version-management metadata; it is not expected to produce an application JAR.
- `api-model` and `api-service` sit inside **`dependencyManagement`**, not inside the BOM's `dependencies`.
- The BOM's `version` (`1.0.0`) and the versions of the libraries it manages can match or differ. A BOM has its own version so users can upgrade the entire rule set together.
- Consumers do not automatically receive **all** dependencies from the BOM. They only make use of managed versions when those dependencies actually enter the graph.

## 6. Consumer imports the BOM and uses dependencies without versions

In the application's POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>lesson-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>dev.lesson</groupId>
        <artifactId>api-service</artifactId>
    </dependency>
</dependencies>
```

The above is an excerpt placed inside `<project>` of a valid POM.

Step-by-step evaluation:

1. Maven selects `lesson-bom:1.0.0` and reads the BOM's **effective `dependencyManagement`**.
2. The BOM supplies management entries `dev.lesson:api-service → 1.0.0` and `dev.lesson:api-model → 1.0.0`.
3. The application's `<dependencies>` requests **`api-service`** (omitting `<version>`).
4. Maven resolves `api-service:1.0.0` using management and reads that library's POM.
5. If `api-service` depends on `api-model` in an eligible transitive scope, `api-model` enters the graph; the consumer's managed version can apply if conflicts arise.
6. The application's classpath contains **the resolved JARs**, not a "BOM JAR."

A BOM helps **align versions**, while `<dependencies>` and the dependency graph determine **which artifacts are included**.

## 7. Runnable Java 17 example: two libraries, one BOM, and one application

This example uses **four independent Maven projects in sibling directories**, without wiring them into a single reactor that imports an internal BOM. This arrangement intentionally avoids circular references and makes clear that **the BOM must already exist in local/remote repositories before the consumer resolves it**.

### 7.1. Project structure

```text
bom-workshop/
├── api-model/
│   ├── pom.xml
│   └── src/main/java/dev/lesson/model/Message.java
├── api-service/
│   ├── pom.xml
│   └── src/main/java/dev/lesson/service/Greetings.java
├── lesson-bom/
│   └── pom.xml
└── consumer/
    ├── pom.xml
    └── src/main/java/dev/lesson/app/App.java
```

Expected relationships:

```text
consumer:1.0.0
    └── api-service:1.0.0 (direct)
            └── api-model:1.0.0 (transitive)

lesson-bom:1.0.0
    └── manages versions of api-service and api-model;
        not a runtime dependency of consumer
```

### 7.2. `api-model/pom.xml` — data library

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>api-model</artifactId>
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

File `api-model/src/main/java/dev/lesson/model/Message.java`:

```java
package dev.lesson.model;

public record Message(String text) {
}
```

`record` is syntax supported in Java 17; the example needs no external libraries.

### 7.3. `api-service/pom.xml` — library using the model

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>api-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>api-model</artifactId>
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
        </plugins>
    </build>
</project>
```

File `api-service/src/main/java/dev/lesson/service/Greetings.java`:

```java
package dev.lesson.service;

import dev.lesson.model.Message;

public final class Greetings {
    private Greetings() {
    }

    public static Message welcome() {
        return new Message("BOM quan ly phien ban");
    }
}
```

This POM states that `api-service` **needs `api-model`**, so `api-model` can be pulled in when an application depends on `api-service`.

### 7.4. `lesson-bom/pom.xml` — version management only

Create `lesson-bom/pom.xml` following the exact XML in **section 5**, with `groupId=dev.lesson`, `artifactId=lesson-bom`, `version=1.0.0`, managing the two artifacts `api-model:1.0.0` and `api-service:1.0.0`.

Do not add the two libraries into `<dependencies>` of the BOM to "pull them in." A BOM is a **version list**, not an aggregator module pulling every JAR into the application.

### 7.5. `consumer/pom.xml` — imports the BOM and declares needed APIs

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.lesson</groupId>
                <artifactId>lesson-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>api-service</artifactId>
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

Observe: `consumer` declares `api-service` **without `<version>`**, because the BOM supplies the version. There is no direct dependency on `api-model`, yet it enters the graph because `api-service` depends on it.

File `consumer/src/main/java/dev/lesson/app/App.java`:

```java
package dev.lesson.app;

import dev.lesson.service.Greetings;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greetings.welcome().text());
    }
}
```

`App` uses the API of `api-service`. `welcome()` returns a `Message` from `api-model`, so at compile/run time the `Message` class must also be on the classpath; in this example it arrives via a transitive dependency.

### 7.6. Building each project in the right order

Requirements: Java Development Kit **17+**, modern Maven 3.x, Internet or repository mirror with Maven plugins on first run.

**From `bom-workshop/`**, run:

```bash
mvn -f api-model/pom.xml clean install
mvn -f api-service/pom.xml clean install
mvn -f lesson-bom/pom.xml install
mvn -f consumer/pom.xml clean package
```

Because these are **four independent projects**, order matters:

1. Install `api-model` so `api-service` has its dependency at compile time.
2. Install `api-service` into the local repository.
3. Install the **BOM POM** so `consumer` can resolve the `lesson-bom:1.0.0` import.
4. Build the application, now that both the JARs and the BOM POM are ready.

After the third step, the local repository contains a file similar to:

```text
~/.m2/repository/dev/lesson/lesson-bom/1.0.0/lesson-bom-1.0.0.pom
```

Do not expect a `lesson-bom-1.0.0.jar` containing all classes, because the BOM's packaging is `pom`. `-f` simply selects the POM of the project being run and does not turn the four independent projects into a reactor.

### 7.7. Inspecting the real dependency tree of `consumer`

Run from `bom-workshop/`:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

In terms of content, the expected tree is:

```text
dev.lesson:consumer:jar:1.0.0
\- dev.lesson:api-service:jar:1.0.0:compile
   \- dev.lesson:api-model:jar:1.0.0:compile
```

The plugin may print different branch characters and `[INFO]` lines. What matters is that **both JAR artifacts** appear in compile scope, while **`lesson-bom` does not appear as a JAR dependency**.

Check the effective POM:

```bash
mvn -f consumer/pom.xml help:effective-pom
```

Find `dependencyManagement` in the effective POM. You will see the managed entries originating from the BOM incorporated into the effective model. Compare that with `dependency:tree`: **managed entries are metadata only; the tree shows the actually resolved dependencies**.

### 7.8. Running Java and verifying the runtime classpath

With three separate JARs, the Java launcher does not auto-download Maven dependencies from the repository. From `bom-workshop/`, on **Linux/macOS/Bash**:

```bash
java -cp "consumer/target/consumer-1.0.0.jar:api-service/target/api-service-1.0.0.jar:api-model/target/api-model-1.0.0.jar" dev.lesson.app.App
```

On **Windows PowerShell**, use semicolons instead of colons between JARs:

```powershell
java -cp "consumer\target\consumer-1.0.0.jar;api-service\target\api-service-1.0.0.jar;api-model\target\api-model-1.0.0.jar" dev.lesson.app.App
```

**Exact stdout of the Java program:**

```text
BOM quan ly phien ban
```

The classpath **does not contain `lesson-bom`**, because the BOM only manages versions when Maven constructs the dependency graph and provides no bytecode at runtime.

**Thought experiment:** if you remove `api-service` completely from `consumer`'s `<dependencies>` (and remove the `Greetings` reference in source so the project still compiles), the BOM import remains, yet the dependency tree adds neither JAR. That proves `import` is **version management**, not "depending on every library."

## 8. When there are transitive dependencies and version conflicts

Suppose `consumer` depends on two intermediate modules:

```text
consumer
├── service-a:1.0.0
│   └── shared-core:1.1.0
└── service-b:1.0.0
    └── shared-core:1.4.0
```

Without version management, Maven applies the **nearest definition** rule, breaking ties at equal depth by declaration order. Do not assume Maven always chooses the **highest version**.

If the consumer's BOM/`dependencyManagement` manages:

```xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>shared-core</artifactId>
    <version>1.3.0</version>
</dependency>
```

then Maven can apply the managed version `1.3.0` to the eligible `shared-core` transitive dependency in the consumer's graph, overriding the versions coming from the two branches above. This aligns versions, though it is only safe when library APIs/ABIs are compatible.

**Note:** `dependencyManagement` does not guarantee a dependency lacking a graph path will appear. Nor does it pull in `test`/`provided`/`optional` dependencies that do not propagate through the graph under standard rules.

When consumer code **directly imports classes from `shared-core`**, consider declaring `shared-core` as a direct dependency in `<dependencies>` so the POM reflects what the source actually uses. The BOM can still supply the version for that direct declaration.

## 9. Precedence order: direct version, project-level management, parent, multiple BOMs

A tricky question is: when multiple places propose different versions, which one does Maven pick?

### 9.1. Direct dependency specifies a version

```xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>sample-client</artifactId>
        <version>2.5.0</version>
    </dependency>
</dependencies>
```

When a **direct dependency specifies `<version>2.5.0</version>`**, that is the version explicitly declared by the consumer for that dependency. A BOM managing `sample-client` at `2.4.0` does not override the direct version `2.5.0` here. To take full advantage of the BOM, **omit `<version>` on the direct dependency**.

### 9.2. Consumer declares an override in `dependencyManagement`

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>sample-client</artifactId>
            <version>2.5.1</version>
        </dependency>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A managed entry **explicitly declared in the consumer itself** can take precedence over an entry with the same coordinates imported from a BOM. This technique lets you upgrade **one** library without upgrading the entire BOM, though it can break the version matrix tested by the BOM publisher; run real integration tests.

### 9.3. Importing two BOMs that manage the same artifact

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>feature-bom</artifactId>
            <version>3.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Suppose both BOMs manage `org.example:shared-json` with different versions. Per Maven documentation, if **the consumer does not have its own managed entry for that artifact**, **the BOM imported first wins** in a conflict. Reordering imports can change the final version.

This rule governs **conflicts between BOM imports** and should not be confused with the "nearest definition" rule for dependency edges in the graph.

### 9.4. Parent POM and inheritance

A parent can declare `dependencyManagement`; a child project can override it with its own managed entries. When combining a parent and BOMs, inspect the **effective POM** because merging managed entries, imports, and parent management can influence the outcome. Do not read a single XML snippet in a child project and assume you know the precedence in all situations.

How to verify:

```bash
mvn help:effective-pom
mvn dependency:tree
```

The first command shows the effective management in the project; the second shows **the final dependencies** and the versions/scopes actually chosen.

## 10. Dependency `scope` still matters after importing a BOM

`import` **does not turn** every dependency into compile scope. Dependencies declared in the consumer's `<dependencies>` still have their scopes evaluated normally:

```xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>sample-client</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Assuming the BOM manages `sample-client`'s version, Maven can resolve the version from the BOM while **`scope=test` still restricts the dependency to test compilation/execution**. It does not become an application runtime dependency just because it is managed by a BOM.

Likewise, with `scope=runtime`, the dependency enters runtime/test classpaths but not the main compile classpath. Distinguish:

1. **BOM/`dependencyManagement`:** supplies version selection and sometimes default management metadata like scope when omitted.
2. **Actual declared / transitively pulled dependency:** determines whether the artifact enters the graph.
3. **Effective scope and classpath:** determines whether the artifact appears on compile, test, or runtime classpaths.

If a dependency inside a BOM carries a `<scope>`, the consumer must inspect the **effective scope**, rather than thinking "`import` is a scope applied to everything." These are two separate layers of logic.

## 11. Tools for inspecting BOMs and actual classpaths

### `help:effective-pom` — what has the BOM managed?

```bash
mvn -f consumer/pom.xml help:effective-pom
```

This command prints a fairly long effective POM. To save it to a file for searching in an editor (in your own project, not this lesson file):

```bash
mvn -f consumer/pom.xml help:effective-pom -Doutput=effective-pom.xml
```

Inspect managed entries, versions, scopes, BOM imports, and active overrides. This is a tool for inspecting the **model**, not an actual runtime classpath listing.

### `dependency:tree` — which artifacts and versions were selected?

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

You can filter to focus on a group:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=dev.lesson
```

`-Dincludes` syntax depends on the Dependency Plugin's pattern rules; plugin docs describe filtering by group/artifact/version/scope. Depending on version, the plugin can show omitted nodes when verbose/matching output is enabled.

### `dependency:build-classpath` — what classpath was constructed?

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
```

This command lets you inspect the paths of resolved dependencies for the project per the plugin's settings. It does not by default include the built project's own JAR in every case; when running Java manually, you still must include `target/classes` or the application JAR.

### `dependency:analyze` — does source use transitive libraries without direct declarations?

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:analyze
```

The plugin attempts to analyze used/declared dependencies from bytecode, which helps detect **used undeclared** or **unused declared** dependencies. However, reflection, service loaders, generated code, and dynamic loading can make results imprecise. Treat findings as **hints**, then verify with tests and domain knowledge.

## 12. Common errors when using BOM imports

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `'dependencies.dependency.version' is missing` | BOM failed to import, wrong artifactId/version, or dependency is not managed by the BOM | Check `type=pom`, `scope=import`, BOM coordinates, and actual managed entries |
| `Non-resolvable import POM` | BOM not yet published/installed, wrong repository, or network/auth issue | Check GAV, POM resolvability, repository/mirror, and settings |
| JAR does not appear after importing | Declared BOM only in `dependencyManagement` without declaring the actual dependency | Add the needed dependency inside `<dependencies>` |
| Version in tree differs from expectation | Consumer declared direct version, managed override, another BOM imported earlier, parent, or mediation | Compare effective POM and dependency tree |
| Tests/compile cannot see a class | Dependency is in `test`, `runtime`, `provided`, or excluded | Check effective scope and phase classpath |
| `ClassNotFoundException`/`NoClassDefFoundError` at runtime | Runtime lacks JAR, wrong scope, exclusion, or conflict | Inspect runtime dependency graph and launch classpath |
| Put `import` inside `<dependencies>` | Wrong XML placement | Move the entry into `<dependencyManagement><dependencies>` |
| Confused BOM with parent | Expected build plugins/properties inherited from BOM | Use a parent or explicit configuration; BOMs manage dependencies |
| Circular model/import error | Consumer and BOM reference each other or attempt to import an unavailable BOM inside the same reactor | Break the cycle and publish the BOM beforehand |

### Why can importing a BOM from one of your own submodules fail?

Maven builds **project models** (including BOM imports) before scheduling compile/package across the entire reactor. If you put a BOM in a submodule whose artifact is not yet available in a repository, and another project built in the same reactor tries to import that unresolved BOM, Maven can fail while building the model; you cannot expect reactor ordering to make the BOM appear "just in time."

Safe practice: **publish/install the BOM in a separate step beforehand**, or import a BOM already published in a repository. Especially, never create mutual import-parent cycles between a BOM and its consuming projects.

### Why don't BOM imports manage plugin versions?

A `<dependencyManagement>` imported from a BOM normally governs **project dependencies**, not **Maven plugin internal dependencies** or plugin versions under `<build><plugins>`. To manage Compiler/Surefire/Resources plugin versions, use `<pluginManagement>` in a parent or specify plugin versions directly. A BOM import **does not** replace plugin management.

### A BOM is not an absolute compatibility guarantee

A vendor-published BOM helps users pick a version set expected to work together. However, **aligning versions to a BOM does not automatically prove** there are no vulnerabilities, no ABI conflicts, or that your source code is compatible. You still must compile, run unit/integration tests, and inspect the dependency graph in CI.

## 13. Frequently asked questions

**Q: If I import a BOM, do I still need `<dependencies>`?**  
Yes. You still declare the libraries you actually need; you can just omit `<version>` when a matching managed entry exists.

**Q: Does a BOM end up on the runtime classpath?**  
Not via standard BOM importing. An imported POM carries **metadata**, not an application JAR.

**Q: Does `scope=import` mean dependencies propagate transitively like `compile`?**  
No. `import` scope applies only to `dependencyManagement` and `pom` types; it does not share classpath/transitivity behavior with `compile`, `runtime`, or `test`.

**Q: What if two BOMs manage the same artifact at different versions?**  
Under Maven's import rules, the entry from the **BOM imported first** wins when the consumer has no managed entry of its own for that artifact. Verify with the effective POM.

**Q: I want to upgrade one dependency while keeping my current BOM.**  
You can manage that dependency's version in the consumer's `dependencyManagement`; re-verify compatibility, tests, and release policy.

**Q: Can a BOM completely replace a parent POM?**  
Not completely. A BOM primarily manages dependencies; a parent also provides inheritance for build/plugin/properties and many other settings.

**Q: What if a BOM itself imports another BOM?**  
Managed entries can be imported recursively. Avoid cycles and verify the resulting effective model.

**Q: Does Maven 4 change BOMs?**  
Maven 4 introduces new BOM/model features; when working with POM model 4.0.0/Maven 3.x projects, the standard import syntax in this lesson remains foundational. Consult your Maven version's docs when using Maven 4-specific features.

## 14. Practical project checklist

- [ ] I understand `<dependencyManagement>` **manages** dependencies and does not add them automatically.
- [ ] The BOM exists and is resolvable from local/remote repositories **before** the consumer constructs its model.
- [ ] The BOM entry has **`<type>pom</type>`** and **`<scope>import</scope>`** inside `dependencyManagement`.
- [ ] I verified the list of artifacts/versions the BOM **actually manages**.
- [ ] The consumer declares artifacts it genuinely uses in `<dependencies>`, omitting version only when managed.
- [ ] With multiple BOMs, I intentionally control import order and overrides.
- [ ] I do not confuse parent properties/plugin management with imported dependency management.
- [ ] I compared **`help:effective-pom`** and **`dependency:tree`** for the specific project.
- [ ] I verified dependency scopes (`compile`/`runtime`/`test`/`provided`) and the actual classpath.
- [ ] I do not blindly rely on transitive dependencies that source code uses directly.
- [ ] When upgrading a BOM or overriding a version, I ran `mvn clean verify` and necessary integration tests.

**Summary:** `<scope>import</scope>` inside `dependencyManagement` means "import **dependency selection rules** from a POM," not "import **all of its JARs**." A BOM aligns versions across a library suite; `<dependencies>` determines which libraries are used; scopes and Maven Resolver determine the actual classpath. To see what is managed, inspect the **effective POM**; to see what is used, inspect the **dependency tree**.

## Official references

- [Apache Maven — Introduction to the Dependency Mechanism, Importing Dependencies and BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven — What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
