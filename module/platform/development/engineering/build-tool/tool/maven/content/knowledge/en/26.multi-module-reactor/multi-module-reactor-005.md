# Why dependencyManagement Does Not Automatically Create an Execution Dependency Edge in Maven Reactor

## 1. The Problem: A Dependency Is "Managed," Yet the Reactor Does Not Change Order

In a multi-module Maven repository, development teams often put library versions in the parent POM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>library-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then they see `consumer-app` and `library-core` both inside `<modules>` and expect Maven to automatically understand:

~~~text
consumer-app depends on library-core
          |
          v
Reactor must build library-core before consumer-app
~~~

**That expectation is incorrect based on `dependencyManagement` alone.** This section **manages information for a dependency if that dependency is used**; it **does not automatically add** the dependency to an application module's direct list. Without an actually declared usage reference, the Maven Reactor **has no dependency edge between the two modules** to determine order.

According to Apache Maven's official documentation, when sorting the Reactor, Maven considers only **"instantiated"** references—meaning relationships that actually appear in the build model. Entries solely inside `dependencyManagement` and `pluginManagement` **do not alter Reactor order**.

This lesson clarifies four easily confused concepts:

1. **Aggregation**: `<modules>` specifies which modules join the same reactor build.
2. **Inheritance**: `<parent>` lets modules inherit configuration and creates a parent–child POM relationship.
3. **Dependency management**: `<dependencyManagement>` standardizes version, scope, and metadata when a dependency is used.
4. **Project dependency**: `<dependencies>` declares that this module actually depends on another module, creating a classpath relationship and a **build-order edge in the Reactor** when both belong to the reactor.

**Rule of thumb:** *Management decides "if used, how it is used"; dependencies decide "whether it is used or not."* The Reactor must rely on activated relationships rather than constructing edges from a version-management catalog that might never be used.

## 2. What Does the Reactor Do with a Multi-Module Build?

**Maven Reactor** is the mechanism that orchestrates Maven projects in a multi-module build session. In the traditional Maven 3 model, the Reactor:

1. **Collects** modules from aggregator POMs and relevant submodules.
2. **Orders** projects so projects needed by others are built first.
3. **Executes** lifecycles/goals for the selected projects, respecting the graph and parallel mode when enabled.

Example:

~~~text
reactor-lab/                 root POM: packaging=pom
├── pom.xml
├── consumer-app/
│   └── pom.xml
└── library-core/
    └── pom.xml
~~~

Declaring:

~~~xml
<modules>
    <module>consumer-app</module>
    <module>library-core</module>
</modules>
~~~

only means **two paths are brought into the reactor**. It **does not express** that consumer uses core's API. If no other edge exists, the order in `<modules>` is used as a **fallback rule** when the Reactor sorts.

**Note on parent:** if both `consumer-app` and `library-core` declare the root POM via `<parent>`, there is a parent-to-child relationship considered by the Reactor. Thus root is usually processed before children. This **does not imply an edge `consumer-app -> library-core`**; relationships between **two sibling modules** must be analyzed separately.

In a build with `-T 2`, independent modules can even execute **concurrently**. Do not use runtime observation of a single run or `System.out.println` to infer the dependency graph; inspect the POMs and build-order constraints.

## 3. Which Edges Actually Affect Reactor Sorting?

Apache Maven documentation lists the types of relationships respected by the Reactor when sorting:

| Reference in Build | Can Create Reactor Order Constraint? | Example |
| --- | --- | --- |
| **Direct project dependency** on another module in the reactor | **Yes** | `consumer-app` declares `library-core` under `<dependencies>`. |
| **Build plugin declared in use** that is another module in the reactor | **Yes** | A project uses an in-house plugin from module `company-maven-plugin`. |
| **Dependency of a plugin** referencing a module in the reactor | **Yes** | Plugin runtime has a plugin dependency sitting in the reactor. |
| **Build extension** referencing another module in the reactor | **Yes** | Project uses an extension built in the same reactor. |
| **Parent POM** that is a module in the reactor | **Yes** | `consumer-app` declares `<parent>` pointing to `reactor-lab`. |
| **Declaration order of `<modules>`** | **Fallback rule** | Used when no prior constraint distinguishes modules. |
| **Entry only in `<dependencyManagement>`** | **No** | Manages `library-core`'s version, but no actual dependency exists. |
| **Entry only in `<pluginManagement>`** | **No** | Manages version/config of a plugin not yet declared in use. |

Every edge above is considered **when the reference is an actual project relationship in the reactor**. Having an artifact with the same `groupId`/`artifactId` as another module appear merely as a managed value **is not enough**.

**Two points to distinguish:**

- "Does not create an edge" **does not mean `dependencyManagement` has no effect**. It still picks versions/scopes/exclusions for used dependencies and can influence transitive dependency resolution.
- "Has a Reactor edge" **does not strictly mean the library is used at runtime**. Dependencies in `test` or `provided` scope still represent real dependencies for part of the lifecycle, even though runtime classpaths differ from `compile`/`runtime`.

## 4. Graph Example: Before and After an Actual Declaration

Suppose the root POM lists `consumer-app` **before** `library-core`, while managing core's version.

**State A — management only:**

~~~text
     reactor-lab (parent)
         /         \
        v           v
 consumer-app     library-core

No edge consumer-app -> library-core
Uses <modules> fallback order between the two sibling modules
~~~

With a sequential Maven run and no other constraints, expected order:

~~~text
reactor-lab
consumer-app
library-core
~~~

**State B — declaring an actual project dependency:**

~~~text
     reactor-lab (parent)
         /         \
        v           v
 consumer-app ---> library-core
    requires        provides API

To build consumer-app, library-core must be built first
~~~

The arrow here indicates **dependency direction** (*consumer needs core*), so **build order runs opposite the arrow**:

~~~text
reactor-lab
library-core
consumer-app
~~~

It is **the presence of the dependency in `<dependencies>`** that creates the required build-order relationship between the two siblings. Reordering `<modules>` without declaring an actual dependency only changes the fallback order and **does not put the library onto the consumer's classpath**.

## 5. Three POM Constructs with Different Roles

### 5.1. `<modules>`: Collecting Projects

~~~xml
<modules>
    <module>consumer-app</module>
    <module>library-core</module>
</modules>
~~~

This is **aggregation**, not a list of dependencies. Paths lead to project POMs. One project can be both aggregator and parent, yet **aggregation and inheritance are two separate concepts**.

### 5.2. `<dependencyManagement>`: Metadata If Used

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>library-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The entry only **defines the managed version** for a matching dependency. It does not say which module needs `library-core`'s classes and does not force Maven to inject the JAR onto every child module's classpath.

### 5.3. `<dependencies>`: Declared Dependency

In `consumer-app`'s POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>vn.example.reactor</groupId>
        <artifactId>library-core</artifactId>
    </dependency>
</dependencies>
~~~

This is an **actual usage declaration**. The version comes from the inherited `dependencyManagement` in the parent so `1.0.0` does not have to be repeated in the child. When `library-core` is also in the reactor, Maven has the data to **order core before app**.

**A good choice:** centralize version management in the parent, yet **declare dependencies according to need in each child**. That keeps the graph transparent: a module not using core will not require core just because the parent has a managed dependency list.

## 6. Runnable Java 17 Project — State A: `dependencyManagement` Only

We create a reactor consisting of:

- **Root `reactor-lab`**: aggregator and parent, `pom` packaging, managing dependency versions and plugin versions.
- **`consumer-app`**: standalone Java application, initially **not using** core's API.
- **`library-core`**: small Java library.
- **JUnit Jupiter** to test both modules.

The initial version intentionally declares `consumer-app` before `library-core`. Both modules have a parent and thus depend on root for the POM model, yet there is **no dependency between the two siblings**.

**Requirements:** Maven 3.9+ and JDK 17+ in an environment able to download the specified plugins/JUnit. The configuration belongs to the Maven 3 branch with `<modules>`; Maven 4 has separate documentation for multiple subprojects.

Project tree:

~~~text
reactor-lab/
├── pom.xml
├── consumer-app/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/reactor/app/App.java
│       └── test/java/vn/example/reactor/app/AppTest.java
└── library-core/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/reactor/core/CoreMessage.java
        └── test/java/vn/example/reactor/core/CoreMessageTest.java
~~~

### 6.1. Root `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.reactor</groupId>
    <artifactId>reactor-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <!-- Intentionally place consumer before core to observe sorting. -->
    <modules>
        <module>consumer-app</module>
        <module>library-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>vn.example.reactor</groupId>
                <artifactId>library-core</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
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
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.2.5</version>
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

**Points to read carefully:**

- `<modules>` simply collects two modules, in the order **consumer before core**.
- `<dependencyManagement>` manages both `library-core` and JUnit versions. It **does not add core to consumer** and **does not automatically run JUnit**.
- `<pluginManagement>` pins Compiler, Surefire, and JAR Plugin versions when the lifecycle uses them; it **does not automatically create a project dependency**.
- Root `pom` packaging has no `src/main/java` and does not compile like a `jar` module.
- Because the children declare `<parent>` pointing to root, they **inherit** managed versions and the Java 17 property.
- Putting JUnit in `dependencyManagement` is only the version-management step; each child still must **declare JUnit in `<dependencies>`** to compile/run JUnit tests.

### 6.2. `consumer-app/pom.xml` — Not Yet Depending on Core

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>consumer-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

**Note on XML syntax:** in the actual `<project>` declaration, `xmlns:xsi` only needs to be declared **once**, as in the standardized complete POM below. Use this standardized version when creating the file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>consumer-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

In this POM, there is **no dependency with artifactId `library-core`**. Therefore consumer cannot use core's classes merely via root management. JUnit is a real dependency, yet it is a library outside the reactor and creates no edge between the two siblings.

### 6.3. `library-core/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>library-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### 6.4. `consumer-app/src/main/java/vn/example/reactor/app/App.java`

~~~java
package vn.example.reactor.app;

public final class App {
    private App() {
    }

    public static String describe() {
        return "APP_STANDALONE";
    }

    public static void main(String[] args) {
        System.out.println(describe());
    }
}
~~~

This code uses only standard Java and **does not reference `CoreMessage`**. Thus consumer is a genuinely independent module in State A, rather than trying to compile a class missing a dependency.

### 6.5. `consumer-app/src/test/java/vn/example/reactor/app/AppTest.java`

~~~java
package vn.example.reactor.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void standaloneBehavior() {
        assertEquals("APP_STANDALONE", App.describe());
    }
}
~~~

JUnit compiles/runs because the consumer POM has a real JUnit dependency in `<dependencies>` with its version managed by the parent.

### 6.6. `library-core/src/main/java/vn/example/reactor/core/CoreMessage.java`

~~~java
package vn.example.reactor.core;

public final class CoreMessage {
    private CoreMessage() {
    }

    public static String message() {
        return "ready";
    }

    public static void main(String[] args) {
        System.out.println("CORE: " + message());
    }
}
~~~

### 6.7. `library-core/src/test/java/vn/example/reactor/core/CoreMessageTest.java`

~~~java
package vn.example.reactor.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CoreMessageTest {
    @Test
    void returnsStableMessage() {
        assertEquals("ready", CoreMessage.message());
    }
}
~~~

The files in Section 6 combine into an **independent and runnable State A**. No extra modules need changing, and there is no database, Docker, or source generator.

## 7. Lab A: Build Succeeds, Yet There Is No Edge `consumer → core`

Run from the `reactor-lab` directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

With Maven 3.x, JDK 17+, and required dependencies, the Reactor collects root and the two modules. Because there is **no dependency between consumer and core**, the expected sequential build order under current POM constraints is:

~~~text
Reactor Build Order:
  reactor-lab
  consumer-app
  library-core
~~~

This is an **illustrative order structure**, not the complete Maven log or a guarantee that display-name formatting matches across every version.

Both children have one JUnit test. When Surefire runs properly, all assertions pass. Do not assert exact log line counts, as Maven/plugin versions and caching can vary.

### Running the Classes Independently

**Linux/macOS:**

~~~bash
java -cp consumer-app/target/classes vn.example.reactor.app.App
java -cp library-core/target/classes vn.example.reactor.core.CoreMessage
~~~

**Windows PowerShell:**

~~~powershell
java -cp consumer-app\target\classes vn.example.reactor.app.App
java -cp library-core\target\classes vn.example.reactor.core.CoreMessage
~~~

The **separate stdout of each Java command** is:

~~~text
APP_STANDALONE
~~~

and:

~~~text
CORE: ready
~~~

There is no need to add JUnit to the runtime classpath of the two main classes: they do not call JUnit APIs.

### Selecting Only Consumer with `-pl -am`

~~~bash
mvn -B -ntp -pl :consumer-app -am clean verify
~~~

`-pl :consumer-app` selects the module by artifactId, while `-am` (*also make*) adds upstream projects in the reactor that the selected module needs. In **State A**, `library-core` **is not an upstream dependency of consumer**, so it **is not pulled in merely due to the managed entry in root**.

The root parent POM may still appear in the processed set due to the parent relationship; the key takeaway of the experiment is **there is no dependency reason to add `library-core`**. Do not hard-compare parent name formatting across Maven versions; simply check whether `library-core` is present or absent.

**This experiment is very direct evidence:** seeing `library-core` in root `<dependencyManagement>` while `-pl -am` does not select core proves that a managed entry **is not a dependency edge**.

## 8. Lab B: Add the Actual Declaration and Watch the Reactor Change Order

Now suppose the application **actually needs core's API**. We update the **consumer POM** and application/test code so the build model reflects that need.

### 8.1. Replace `consumer-app/pom.xml` with the Following

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>consumer-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>library-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Notice that the **core dependency omits `<version>`**. Maven retrieves version `1.0.0` from root `dependencyManagement`. This is precisely the intended role of management: **not deciding whether core is used, only supplying the version once the child states it needs core**.

### 8.2. Replace `App.java` with Code Using Core's API

~~~java
package vn.example.reactor.app;

import vn.example.reactor.core.CoreMessage;

public final class App {
    private App() {
    }

    public static String describe() {
        return "APP_WITH_CORE: " + CoreMessage.message();
    }

    public static void main(String[] args) {
        System.out.println(describe());
    }
}
~~~

Now the source has `import vn.example.reactor.core.CoreMessage;`. Because the consumer POM has a direct dependency, this class is on the **compile classpath** when core is built properly.

### 8.3. Replace `AppTest.java`

~~~java
package vn.example.reactor.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void usesCoreLibrary() {
        assertEquals("APP_WITH_CORE: ready", App.describe());
    }
}
~~~

**No edits are needed in root `dependencyManagement` or `library-core`'s POM**. We only added an actual dependency to the child that needs it and updated the corresponding code/tests.

## 9. Lab B: Build Order Changes Even Though `<modules>` Remains Unchanged

Run again at root:

~~~bash
mvn -B -ntp clean verify
~~~

Root still lists:

~~~xml
<modules>
    <module>consumer-app</module>
    <module>library-core</module>
</modules>
~~~

yet the Reactor now has the edge **`consumer-app` depends on `library-core`**. Expected sequential build order:

~~~text
Reactor Build Order:
  reactor-lab
  library-core
  consumer-app
~~~

**Why?** Core must have its artifact ready for consumer during compile/test/package first. The actually declared relationship takes precedence over the fallback order in `<modules>`.

### Checking `-pl -am` After Adding the Edge

~~~bash
mvn -B -ntp -pl :consumer-app -am clean verify
~~~

In State B, this command **must include `library-core`** in the upstream project set to build before consumer, because consumer has a real direct project dependency.

Comparing with State A:

| Scenario | Managed entry in parent only? | Direct dependency in consumer? | Does `-pl :consumer-app -am` pull in core? |
| --- | --- | --- | --- |
| **A**: independent consumer | Yes | **No** | **No**; managed-only does not create an edge. |
| **B**: consumer uses core | Yes | **Yes** | **Yes**, because a project dependency exists. |

This is the right understanding of an **"execution dependency edge"**: the Reactor uses edges to decide which module must be ready before another. That edge **comes from a declared project dependency**, not from unused version metadata.

### Running App B with the Proper Classpath

**Linux/macOS:**

~~~bash
java -cp "consumer-app/target/classes:library-core/target/classes" vn.example.reactor.app.App
~~~

**Windows PowerShell:**

~~~powershell
java -cp "consumer-app\target\classes;library-core\target\classes" vn.example.reactor.app.App
~~~

**Exact** stdout:

~~~text
APP_WITH_CORE: ready
~~~

**OS classpath separator distinction:** Java uses `:` to separate classpath entries on Unix and `;` on Windows. Do not run the Unix command verbatim on Windows or vice versa.

The example runs from both modules' `target/classes` so JARs do not need to be installed into the local Maven repository. For real products, test runtime artifacts/JARs and packaged or appropriately deployed dependency graphs; classpaths from `target/classes` are **only for this build-order experiment**.

## 10. What If You Keep the Import Yet Delete the Direct Dependency?

This is a useful counter-proof. In **State B**, `App.java` currently has:

~~~java
import vn.example.reactor.core.CoreMessage;
~~~

If you **delete the `library-core` dependency from consumer's `<dependencies>`** while keeping root `dependencyManagement` and the source import, Maven **has no reason to put `library-core` on the compile classpath**. During compilation, errors like the following typically occur:

~~~text
package vn.example.reactor.core does not exist
cannot find symbol: variable CoreMessage
~~~

The lines above are **abbreviated illustrative messages**, not guaranteeing exact wording across compiler versions. Key point: **version management does not grant a classpath**.

This also explains why **a library already sitting in `.m2/repository` is not enough**. Maven does not automatically add every available JAR to the classpath. There must be an **actual dependency** (direct or via a valid transitive path) for it to resolve onto the appropriate classpath.

If an application happens to compile via a **transitive** dependency, a fragile "hidden" dependency can form that breaks when the graph changes. Apache Maven recommends **directly** declaring libraries whose APIs the project's source code directly uses.

## 11. What Does `dependencyManagement` Actually Manage?

When a dependency is activated, `dependencyManagement` can be used to:

- **Pin the version** of a dependency when the child omits `<version>`.
- **Manage scope** or dependency metadata in appropriate cases.
- **Manage exclusions/optional** according to the applied dependency management structure.
- **Influence version selection of transitive dependencies**, i.e., dependency mediation within an existing graph.
- **Standardize information** across multiple modules using the same library while avoiding copy-pasting versions.

Example:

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

If `consumer-app` **does not declare Commons Lang and has no matching transitive path**, that management entry **does not put Commons Lang on the runtime classpath**.

If consumer declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

then Maven picks the managed version for that dependency. **Now there is a real dependency on Commons Lang**, yet because Commons Lang is a library **outside the example reactor projects**, it **does not create an edge between `consumer-app` and `library-core`**.

### A Managed Dependency Can Be a Transitive Dependency

A managed dependency can influence the version of an artifact brought in via the transitive graph. However, that is **not the same** as management adding a new project dependency by itself. Distinguish:

- **Selecting the version of an artifact already participating in resolution**.
- **Creating a `project → artifact` edge** via a declared/actually used dependency.

For reactor sorting, Maven docs state that only **instantiated references** are considered. When investigating a complex graph with many transitive dependencies, inspect the **effective POM**, **dependency tree**, and actual Reactor order rather than inferring from a managed list.

## 12. `dependencyManagement` Differs from `<dependencies>` Placed in the Parent

This is a major trap when designing a parent POM.

**Placed in parent's `<dependencyManagement>`:**

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>library-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Only manages the version. Children **do not automatically receive `library-core`** as a dependency.

**Placed in parent's `<dependencies>`:**

~~~xml
<dependencies>
    <dependency>
        <groupId>vn.example.reactor</groupId>
        <artifactId>library-core</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

This is a real dependency **inherited by children**, which can inject `library-core` into many modules **including modules that do not use it**. Worse, if `library-core` also declares root as its parent, having the root project depend back on `library-core` can cause a **project/parent graph cycle** or an unresolvable build.

**Recommendation:** when you want all modules to use the same version yet **only certain modules actually use the library**, keep dependency versions in `dependencyManagement` and declare `<dependencies>` in the exact children needing that API. **Do not move the entire managed list into parent `<dependencies>` just to force Reactor order**.

## 13. `pluginManagement` Also Does Not Automatically Create Edges

A parent can manage an internal plugin:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>vn.example.build</groupId>
                <artifactId>company-check-plugin</artifactId>
                <version>1.0.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is an **illustrative** XML snippet, not part of the runnable project in Section 6. If plugin `company-check-plugin` has its own module in the reactor yet consumer **only inherits `pluginManagement`**, Maven **has no plugin-use edge** from this management list alone.

If consumer actually declares the plugin in `build/plugins`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>vn.example.build</groupId>
            <artifactId>company-check-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

then that is an **instantiated plugin declaration**, which can create a sort relationship if the plugin is another module in the reactor. The version can come from `pluginManagement`, just like a managed project dependency.

**Caution:** a plugin declaration is not a `project dependency` on the application's classpath. Plugins are run by Maven at build time inside the plugin realm, distinct from the runtime classpath used by main code. Do not use `<build><plugins>` as a substitute for `App.java`'s API dependencies.

## 14. Parent and Aggregator: One POM, Two Responsibilities

A root POM often has:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>consumer-app</module>
    <module>library-core</module>
</modules>
~~~

That is the **aggregator**: collecting modules.

Meanwhile, a child has:

~~~xml
<parent>
    <groupId>vn.example.reactor</groupId>
    <artifactId>reactor-lab</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

That is **inheritance**: receiving the effective model from the parent. Root in the demo is **both aggregator and parent**, yet the two functions are model-independent.

Misconceptions to avoid:

- Having `<module>consumer-app</module>` **does not automatically** make root the `<parent>` of consumer.
- Having `<parent>` **does not automatically** put the child into the reactor if the aggregator does not collect it.
- Having a parent relationship **does not mean** consumer depends on `library-core`; both may simply share the root POM model.
- Having `dependencyManagement` on the root aggregator when a child **does not inherit root** does not automatically give that child those managed entries (unless another valid import/management mechanism is used).

**Do not create "fake edges" by altering parent structure just to force module order.** Express real relationships using the proper Maven concepts.

## 15. Why Is Reordering `<modules>` Only a Band-Aid?

Suppose you change root to:

~~~xml
<modules>
    <module>library-core</module>
    <module>consumer-app</module>
</modules>
~~~

In State A (without a project dependency), the sequential fallback order becomes **core before app**. However:

1. **Consumer has no compile classpath containing core.**
2. `-pl :consumer-app -am` still **does not pull in core** if no other relationship exists.
3. `mvn -T 2` can build the two independent siblings concurrently.
4. A multi-module project changing `<modules>` order hides rather than fixes the graph.
5. When someone isolates consumer into a reactor subset, the assumption "core already built first" vanishes.

**The Reactor is not a sequential script described solely by `<modules>`**. It uses the relationship graph first; module order is only a tie-breaker. If code needs core, **declare core in dependencies**.

## 16. When Do `-pl -am` and `-amd` Help Verify the Graph?

These commands are especially useful for verifying whether the Reactor "knows" about a real dependency.

| Flag | Meaning | Scenario |
| --- | --- | --- |
| **`-pl :consumer-app`** | Selects a specific project by artifactId. | Builds only consumer (if upstream artifacts already exist). |
| **`-am`** | *Also make*: adds reactor projects needed by the selected project. | Selects consumer, pulls in `library-core` if a real project dependency exists. |
| **`-amd`** | *Also make dependents*: adds modules depending on the selected project. | Selects core, pulls in consumer if consumer declares using core. |
| **`-rf :consumer-app`** | Resumes from the selected project in the reactor sequence. | Continues after a failure; not used to construct the graph. |
| **`-T 2`** | Allows parallel execution of eligible modules. | Verifies the graph is safe under parallel builds. |

**Lab B:**

~~~bash
mvn -B -ntp -pl :consumer-app -am clean verify
~~~

will pull in core because consumer has an actual dependency. In State A, it does not.

In reverse:

~~~bash
mvn -B -ntp -pl :library-core -amd verify
~~~

includes consumer in State B because consumer **depends on** core, whereas in State A there is no such relationship to pull in consumer. Note with `-amd` when running goals requiring upstream artifacts: depending on graph selection and already-installed/built artifacts, earlier modules may need to be built first; do not interpret an artifact resolution error as proof that `-amd` failed to recognize the relationship.

**Do not use `-pl` as a way to resolve missing dependencies on its own**. If the selected module lacks an unbuilt upstream missing from repositories, add `-am` when the actual relationship exists, or set up resolution appropriately; `-pl` only selects projects.

## 17. Inspecting `effective-pom` to Distinguish Managed vs. Actual

A way to inspect without changing code is exporting consumer's effective POM:

~~~bash
mvn -pl :consumer-app help:effective-pom -Doutput=effective-consumer-pom.xml
~~~

In **State A**, the effective POM contains `dependencyManagement` inherited from the parent, including managed `library-core`, yet **consumer's `dependencies` does not contain `library-core`**.

In **State B**, the effective POM also has the **`library-core` entry inside `dependencies`**, populated with managed info such as version.

**Look in two different XML sections**:

~~~text
project/dependencyManagement/dependencies/dependency
    = management metadata
project/dependencies/dependency
    = project dependencies
~~~

This is an **XML location diagram**, not standardized XPath syntax. Do not simply text-search `library-core` across the whole file and conclude the module has a dependency, since that word could appear **only inside `dependencyManagement`**.

Using `-Dverbose` with a supporting Help Plugin version can print the inheritance origin of configurations; helpful when parents/BOMs/profiles are complex.

**Do not edit `effective-consumer-pom.xml` to change the project**. It is inspection output; configuration sources are the `pom.xml` files of parent, child, or imported BOMs/profiles.

## 18. Dependency Tree: Shows Only the Resolved Graph, Not the Managed Catalog

After building the reactor so required dependencies are resolved, you can run:

~~~bash
mvn -B -ntp -pl :consumer-app -am \
    org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
~~~

On Windows PowerShell, write the same command **on one line**:

~~~powershell
mvn -B -ntp -pl :consumer-app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
~~~

The goal of `dependency:tree` is to inspect the **actually resolved project dependencies graph**, including transitive paths if any, rather than printing every managed entry merely sitting in the catalog.

- **State A:** consumer's tree has JUnit test and transitive dependencies, yet **has no `consumer-app -> library-core` path**.
- **State B:** consumer's tree has `vn.example.reactor:library-core:jar:1.0.0` directly, because it was declared in `<dependencies>`.

**Operational limitation:** `dependency:tree` may require artifacts in the local repository or suitable reactor outputs. If you run the goal before artifacts are built and the resolver reports a missing JAR, build the required modules first. Do not conclude management creates an edge just because Maven downloads or sees metadata in `.m2`.

### Why Not Look Only at `mvn dependency:list`?

Dependency inspection goals display different data: dependency list, tree, effective model, plugins, managed entries. To investigate a **Reactor edge**, confirm specifically **whether the consumer module has an actual dependency**, rather than relying on a version list labeled "managed."

## 19. BOM Imports and Misconceptions in Multi-Module Builds

A **Bill of Materials (BOM)** is a POM describing a list of managed dependency versions. When imported:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Maven uses the BOM to add **dependency management rules**. This **does not add every artifact in the BOM to the application** and does not turn every dependency in the BOM into a Reactor edge.

**Two distinct caveats:**

1. **The imported BOM must be resolvable as a POM artifact** when Maven constructs the effective model. Do not confuse resolving the BOM POM with joining the runtime classpath.
2. Maven documentation notes **you should not try to import a BOM defined as a submodule of the very POM importing it**, as resolution/cyclic issues can arise. In multi-module repos, typically publish/import an already-available BOM or design direct parent management appropriately.

**A BOM is a version catalog, not a build-order directive**. With Maven 4 changes, organizing projects/BOMs may differ from Maven 3; check the guide for your major version.

## 20. Does Dependency Scope Turn Management into a Dependency?

No. Scope only applies when there is an **actual dependency**.

For example:

~~~xml
<dependency>
    <groupId>vn.example.reactor</groupId>
    <artifactId>library-core</artifactId>
    <scope>test</scope>
</dependency>
~~~

This is still an **actual dependency**, even though it is only needed for test compile/runtime. If core is a module in the reactor, this relationship can force core to build before consumer when running lifecycles needing that dependency. However, core's classes are **not automatically on the production runtime classpath**.

Common scopes:

| Scope | Approximate Purpose | Graph Relevance |
| --- | --- | --- |
| `compile` (default) | Application compile and runtime. | Actual dependency when declared under `<dependencies>`. |
| `provided` | Needed at compile time, yet deployment environment provides runtime. | Still an actual dependency; must check runtime provider. |
| `runtime` | Needed at runtime, usually not needed for direct API compilation. | Still an actual dependency. |
| `test` | Only for test compile/test runtime. | Still an actual dependency for test scope. |
| `system` | Legacy style relying on a local file, poor reproducibility. | Avoid; has special resolution rules. |
| `import` | Valid only with `type=pom` inside `dependencyManagement`. | Imports managed versions; **does not add all deps to the app**. |

**Do not conflate "actually declared dependency" with "dependency present on the product runtime classpath."** For this lesson's purpose, what creates a Reactor edge is an **actually used module relationship**, not merely version metadata.

## 21. Transitive Dependencies Do Not Replace Explicit Declarations

Suppose:

~~~text
consumer-app --> service-lib --> library-core
~~~

If consumer only directly depends on `service-lib`, Maven can resolve `library-core` via transitive dependencies per scope/optional/exclusion rules. For a reactor containing the corresponding modules, the graph is constructed from dependencies existing in actual POMs, not unused managed entries.

However, if `consumer-app`'s code **directly imports a class belonging to `library-core`**, consider declaring `library-core` directly in consumer:

~~~xml
<dependency>
    <groupId>vn.example.reactor</groupId>
    <artifactId>library-core</artifactId>
</dependency>
~~~

**Why?** `service-lib` could change its dependencies or mark one optional/excluded. Consumer would then lose its classpath even though its source still needs core. A direct dependency keeps each module's graph, ownership, and contract transparent.

Do not use `dependencyManagement` to "force" a transitive library to always appear when it **has no dependency path**. Management can choose the version for an artifact in the graph; **it cannot conjure a new path out of thin air**.

## 22. Different Maven Versions and Illustration Scope

This exercise uses **Maven 3.x** to declare `<modules>`. Maven 4 documentation has a separate guide on **multi-subproject builds**, including changes to the root model and subproject collection. However, the core principle **is documented similarly in Maven 4**: Reactor sorting considers only instantiated references; `dependencyManagement` and `pluginManagement` do not change order by themselves.

Some details can differ:

- How Maven 4 locates root/subprojects differs from Maven 3 in certain repository layouts.
- CLI flags and error/build-order messages can be extended.
- Model validation in newer Maven versions can be stricter.
- Parallel build or selection semantics can affect which projects actually run.

**When debugging, always record `mvn --version` and consult documentation for the exact major version.** Do not compare a Maven 3 build with Maven 4 and draw conclusions solely from console log order while ignoring differing graph/selection behavior.

## 23. Anti-Patterns: Replacing the Graph with Scripts or Flags

### 23.1. Forcing Core via a CI Script

~~~bash
mvn -pl :library-core install
mvn -pl :consumer-app verify
~~~

This is an **illustrative script pattern** that lets the app build if consumer already has a real dependency and core gets installed to the local repository, yet **it does not fix missing dependency declarations** if the POM truly lacks one. The script also creates `.m2` state that can mask resolution bugs across runners.

If consumer needs core, declare the dependency and use:

~~~bash
mvn -B -ntp -pl :consumer-app -am clean verify
~~~

when both belong to the reactor.

### 23.2. Using `<modules>` as a Sequential Runner List

If you reorder `<modules>` solely to make output look "right," parallel reactor runs and `-pl -am` will expose the false assumption. Declare actual dependencies.

### 23.3. Putting `library-core` into the Parent `<dependencies>` of All Modules

This spreads the library unnecessarily and creates unwanted relationships; it can even cause circular references in some parent/module models. Put dependencies only in the children that actually use them.

### 23.4. Managing the Version Only and Trying to Import Classes

If consumer imports classes from core while only the parent has a managed entry, compilation fails even if `library-core` happened to build first. **Right order does not automatically grant a classpath**.

### 23.5. Using `pluginManagement` to Run a Plugin

A managed plugin version does not mean a plugin goal is bound to the lifecycle. For an **internal plugin** from another module, getting a plugin-use relationship requires declaring it in `build` or via a valid lifecycle binding.

## 24. Common Errors and How to Read Them

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| Library module is in parent `dependencyManagement`, yet app cannot find class | No actual dependency in consumer. | Add dependency to `consumer-app/pom.xml`; version comes from management. |
| `-pl :consumer-app -am` does not build `library-core` | No instantiated edge between the two modules. | Check `consumer-app/dependencies`, not just parent management. |
| Maven builds core after app even though app "should" need core | No actual dependency declared; `<modules>` is only fallback. | Add project dependency and run a clean reactor. |
| `dependencies.dependency.version is missing` | Child uses dependency without direct version or effective management. | Check parent/BOM/identity; manage version properly. |
| Consumer fails compilation after deleting dependency | Code still imports core's API. | Restore real direct dependency or remove coupling in code. |
| Core builds before app, yet app still cannot see class | Build order does not provide compile classpath. | Check actual dependencies and scope. |
| Effective POM contains core's name, yet dependency tree does not | Name appears only in `dependencyManagement`. | Read `project/dependencies` separately. |
| Aggregator manages version, yet child does not get it | Aggregation differs from inheritance. | Child must use an appropriate parent/import mechanism. |
| Internal plugin is not built before consumer | Plugin exists only in `pluginManagement`, not instantiated. | Check plugin declarations in `build/plugins`. |
| Parent POM builds before child, yet two siblings remain independent | Parent edge does not create sibling edge. | Add dependency between the specific siblings when needed. |
| `mvn -T 2` causes random build failures | Shared files/processes or missing real graph edges; plugin not thread-safe. | Declare real dependencies, isolate outputs, verify plugin thread safety. |
| Standalone `mvn -pl` fails to resolve sibling artifact | Upstream not built/installed, or missing graph/selection. | Use `-am` when real dependency exists; verify resolution. |
| `dependency:tree` fails due to missing artifact | Goal needs resolved artifacts. | Build full reactor first; check `.m2`, repositories, and GAV. |
| BOM import cannot resolve | BOM POM unpublished, inappropriate cycle/same-reactor setup. | Use a resolvable BOM or properly designed parent management. |
| Reactor sort reports cycle | Cycle across project dependencies/parent/plugin references. | Remove circular design, extract interface/common module, or fix dependency direction. |

**Do not wipe the entire cache or reorder `<modules>` before checking POMs.** Start from the actual dependencies in consumer and the effective model.

## 25. Checklist for Reviewing a Maven Multi-Module Repository

1. **Identify the aggregator:** which modules are in `<modules>` and where is the real build root?
2. **Identify the parent:** which children inherit from root or another parent?
3. **Read `dependencyManagement`:** which versions are managed, and which entries are purely catalog?
4. **Read `project/dependencies`:** which module actually requires which module's classes/artifact?
5. **Read plugin declarations/build extensions** if the reactor has internal plugins.
6. **Never infer edges from `pluginManagement`/`dependencyManagement`**.
7. **Check scopes** to know compile/test/runtime classpaths of declared dependencies.
8. **Verify the graph is acyclic**, especially when the parent manages sibling dependencies.
9. **Centralize versions**, while letting children declare only the dependencies they actually need.
10. **Use `-pl -am`** to inspect the upstream set; use `-amd` for dependents when appropriate.
11. **Run `help:effective-pom`** and read managed and actual dependency sections separately.
12. **Run `dependency:tree`** after artifacts exist and distinguish the graph from the catalog.
13. **Run CI builds from a clean checkout**, not relying on stale artifacts in the local repository.
14. **Test `-T`** once the graph is sound; parallelism must not substitute for dependency declarations.
15. **Record Maven/JDK versions** in build reports to compare behavior accurately.
16. **Verify actual library usage** via compile/test, not merely by inspecting Reactor Build Order.
17. **Do not put dependencies into parent `<dependencies>` wholesale** if many children do not need them.
18. **Do not use BOM imports from an unbuilt sibling** to try to force build order.
19. **If a module is split out to build standalone**, ensure real dependencies resolve from the reactor or repositories.
20. **Review POM changes alongside source code**: importing a new API typically needs a new direct dependency.

## 26. Reinforcement Exercises

**Exercise 1 — Build State A.** Create the root POM and two modules in Section 6. Run `mvn -B -ntp clean verify`; observe consumer listed before core when there is no sibling dependency and `<modules>` lists consumer first.

**Exercise 2 — Project selection.** In A, run `mvn -pl :consumer-app -am clean verify`; check whether `library-core` is in the reactor selection. Explain why the managed entry does not pull it in.

**Exercise 3 — The single necessary change.** Add a direct dependency on `library-core` to consumer, then update `App.java`/`AppTest.java` per Section 8. Do not modify root `dependencyManagement` or `<modules>`. Run the build and observe core before consumer.

**Exercise 4 — Verify `-am`.** In B, run `mvn -pl :consumer-app -am clean verify`. Explain the upstream relationship Maven discovered.

**Exercise 5 — Compare runtime.** Run the main class of State A and State B with their respective classpaths. Verify stdout **APP_STANDALONE** before and **APP_WITH_CORE: ready** after.

**Exercise 6 — Management does not grant classpath.** In B, on an experimental branch, remove only the core dependency from consumer's POM while keeping the class import in `App.java`. Record the compiler error and explain why the JAR in `.m2` is not automatically added to the classpath.

**Exercise 7 — Parent vs. aggregator.** Remove `<parent>` from one child in an experimental copy and add the required `groupId`/`version`/Compiler configuration directly. Discuss why the child is still collected by the aggregator yet does not inherit `dependencyManagement`.

**Exercise 8 — `pluginManagement`.** Construct a hypothetical example of an internal Maven plugin in another module. Contrast merely managing the plugin version at the parent with consumer declaring the actual plugin in `build/plugins`.

**Exercise 9 — Using `-T`.** With two independent projects in State A, enable `-T 2`. Explain why runtime observed order is not a contract; after State B, core must be ready before the consumer that needs it.

**Exercise 10 — Real project.** Pick a module needing classes from another module; draw the graph from `<dependencies>` and parent relationships, and compare against the managed catalog. Identify redundant entries, missing edges, and which CI command verifies everything sufficiently.

### Summary

**`dependencyManagement` does not create an execution dependency edge because it is not a statement that the project uses the library.** It manages versions and metadata for a dependency **if that dependency is activated by a real relationship**. In Maven Reactor, only **instantiated references** such as project dependencies, used plugins, plugin dependencies, build extensions, and parent relationships can affect ordering; `<modules>` only supplies the project set and fallback order when constraints are absent.

When an application module genuinely needs a library module, declare the dependency in the **application module's `<dependencies>`**, while letting the parent manage the version. Only then does the Reactor know to build the library before the application, and `-pl :consumer-app -am` pulls the required module into the reactor selection. This is the sound design for classpath, build order, and maintainability of multi-module projects.

### Official Documentation

- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Working with Multiple Subprojects (Maven 4)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference: Dependency Management, Aggregation, Inheritance](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
