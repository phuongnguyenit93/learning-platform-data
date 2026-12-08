# Distinguishing dependencies from dependencyManagement in Maven

## 1. Both contain `<dependency>`, but play different roles

Maven uses **`dependencies`** to know **which libraries a module actually needs**; it uses **`dependencyManagement`** to set **management policies** for those libraries, especially versions, scopes, and relevant information when they are used.

This is one of the most important distinctions when designing multi-module projects and importing a BOM (Bill of Materials).

- **`project/dependencies/dependency`**: creates a direct dependency of the module. Maven resolves the artifact and appropriate transitive dependencies, then builds the compile/test/runtime classpath.
- **`project/dependencyManagement/dependencies/dependency`**: defines a **managed dependency**, which does not automatically add the artifact to the dependency graph or classpath just by being declared.

This snippet **only manages** Commons Lang:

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

This snippet **declares usage** of Commons Lang:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

When both snippets appear in a valid POM, Maven takes version `3.14.0` from management for the direct dependency, and the default scope is **compile**. If only the first snippet is present, Commons Lang **does not automatically appear on the main compile classpath**, so Java code importing `StringUtils` may fail to compile.

**Rule of thumb to remember:** `dependencyManagement` = *if library X is needed, what rules apply*; `dependencies` = *this module actually needs X*.

## 2. Comparison table

| Criterion | `dependencies` | `dependencyManagement` |
| --- | --- | --- |
| Where is it placed? | Directly under `project`. | Under `project/dependencyManagement`. |
| Role | Declares module dependencies. | Manages metadata when a dependency is encountered. |
| Automatically adds dependency to classpath? | Yes, according to scope and the resolved graph. | **No**. |
| Does a dependency need a version? | Yes, unless the version is validly managed. | A specific managed entry provides a version or receives an appropriate version from another mechanism. |
| Can it affect transitive dependencies? | Yes: creates a dependency branch. | Yes: controls version/scope/defaults of matching dependencies already present in the graph. |
| Can it be inherited from parent? | Yes; parent dependencies can be inherited by children. | Yes; children receive **management rules** without being forced to use every library. |
| Role in BOM | Not the primary BOM import mechanism. | The place that holds managed dependencies and BOM imports. |
| Shown in `dependency:tree` | Selected artifacts appear in the graph. | Entries that are only managed do not automatically appear in the tree. |
| Used to manage plugins? | No: these are project dependencies. | Does not manage transitive dependencies of plugins. |

Note the difference in XML location. Both have a `<dependencies>` child tag, but **Maven does not treat them as the same list**. You can manage an artifact and also declare usage of it in the same POM without it being an invalid duplicate declaration.

## 3. Identity key and version resolution principles

Maven matches a dependency to a corresponding entry in `dependencyManagement` using these components:

**`groupId + artifactId + type + classifier`**

For ordinary JARs, `type` defaults to `jar` and `classifier` is absent, so the two attributes `groupId` and `artifactId` are usually enough to find a managed entry.

- **Version is not part of the matching key**: version is the value that management can supply or control.
- If `groupId:artifactId` is managed for the **default JAR** artifact, you should not assume that entry also manages a **test-jar** or an artifact with classifier `tests`.
- Scope and other valid metadata can be managed as defaults, but a direct dependency declaration with explicit fields must be evaluated under Maven merging rules; do not assume management always overrides everything.

### Three important cases

**A. Dependency has no version, management has a version:** Maven uses the managed version.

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
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

**B. Direct dependency specifies an explicit version:** the explicit value on the direct dependency is used for that dependency itself, and is not automatically replaced by a different managed version.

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
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.13.0</version>
    </dependency>
</dependencies>
~~~

Here there is an **intentional override** of the direct version to `3.13.0`; you must verify compatibility and inspect the dependency graph, and not use overrides merely to bypass centralized version management.

**C. Dependency has no version and is not managed:** Maven may reject the POM with an error similar to:

~~~text
'dependencies.dependency.version' for org.apache.commons:commons-lang3:jar is missing
~~~

This is an **error-identification snippet**, not a fixed stdout string. It can be fixed by specifying the version directly or defining/importing appropriate `dependencyManagement`. You do not need to repeat the version in every module if a parent/BOM already manages it properly.

## 4. Complete Java 17 example: management and usage working together

Let's create a `managed-deps-demo` project using **Commons Lang** in main code and **JUnit Jupiter** for testing. Versions are placed in `dependencyManagement`; the `dependencies` section selects the two libraries actually needed.

Requires JDK 17+, a Maven version compatible with the selected plugins, and a valid repository to download artifacts.

Structure:

~~~text
managed-deps-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/management/Greeting.java
    └── test/java/vn/example/management/GreetingTest.java
~~~

### 4.1. pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>managed-deps-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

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
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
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

What Maven understands:

1. `commons-lang3` has version **3.14.0**, scope **compile** because no scope is written on the used dependency.
2. `junit-jupiter` has version **5.10.2**, scope **test** because it is explicitly written on the used dependency.
3. The two managed entries are not two extra dependencies in addition to the two entries in `dependencies`.
4. The versions of Compiler/Surefire/JAR Plugin are configured separately under `build/plugins`: **they are not managed by project dependencyManagement**.

### 4.2. src/main/java/vn/example/management/Greeting.java

~~~java
package vn.example.management;

import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        return "Xin chào, " + StringUtils.capitalize(name) + "!";
    }

    public static void main(String[] args) {
        System.out.println(hello("maven"));
    }
}
~~~

`Greeting` needs Commons Lang to compile and run. `StringUtils.capitalize("maven")` produces **Maven**.

### 4.3. src/test/java/vn/example/management/GreetingTest.java

~~~java
package vn.example.management;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void formatsMessage() {
        assertEquals("Xin chào, Maven!", Greeting.hello("maven"));
    }
}
~~~

Test code needs JUnit, whereas main application code does not need JUnit during normal execution.

### 4.4. Running Maven and inspecting the dependency tree

From the directory containing the POM:

~~~bash
mvn --version
mvn -B clean verify
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
~~~

In a proper environment, Maven compiles both sources, runs JUnit, and builds the JAR. The dependency tree will contain branches similar to:

~~~text
vn.example:managed-deps-demo:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
~~~

This is an **illustrative excerpt**, not the full dependency tree because JUnit has transitive dependencies. Even though `dependencies` omits versions, the tree still reflects the managed versions.

### 4.5. Running Java code and the runtime classpath

A regular JAR does not automatically bundle all dependency JARs. Let's copy the dependencies needed for runtime:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/runtime-libs
~~~

`-DincludeScope=runtime` in the Dependency Plugin includes **compile + runtime dependencies**, not only entries tagged with runtime scope; it normally does not copy JUnit, which only has test scope.

**Linux/macOS**:

~~~bash
java -cp "target/classes:target/runtime-libs/*" vn.example.management.Greeting
~~~

**Windows PowerShell/cmd.exe**:

~~~powershell
java -cp "target\classes;target\runtime-libs\*" vn.example.management.Greeting
~~~

**Exact stdout of the Java command alone:**

~~~text
Xin chào, Maven!
~~~

The Java launcher does not read `pom.xml` automatically. `target/classes` provides the main class and `target/runtime-libs/*` adds external JARs to the classpath. Java 17 must be installed and the terminal must support Unicode to display Vietnamese characters accurately.

## 5. Proving that management does not automatically add libraries

In the sample POM from section 4, **keep** `dependencyManagement` unchanged, but **remove the Commons Lang dependency from `dependencies`**. Then the usage section only contains:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a **replacement snippet**, not a standalone POM. Run:

~~~bash
mvn -B clean compile
~~~

Java code still imports `StringUtils`, but the Commons Lang dependency is not declared for use and is not automatically placed on the main compile classpath. Maven Compiler Plugin may report:

~~~text
package org.apache.commons.lang3 does not exist
cannot find symbol: variable StringUtils
~~~

The error-identification snippet may differ in line count and formatting. **The right fix is to add Commons Lang to `dependencies`**, without needing to duplicate the version if it is already managed.

The opposite situation: if you remove `dependencyManagement` entirely while keeping Commons Lang in `dependencies` **with an explicit version**, the project still has a valid dependency. Management is not mandatory for every small project; it helps centralize versions as the number of dependencies/modules grows.

## 6. Parent POM and multi-module projects

A parent POM is usually a good place to manage shared versions. Child modules inherit `dependencyManagement` but only **select the dependencies they actually need**.

Illustrative structure:

~~~text
parent-project/
├── pom.xml          (parent + aggregator, packaging pom)
├── application/
│   └── pom.xml
└── batch/
    └── pom.xml
~~~

### 6.1. parent-project/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>parent-project</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>application</module>
        <module>batch</module>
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
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

The parent POM above supplies shared versions. It **does not automatically make Commons Lang/JUnit appear on the classpath of all modules**.

### 6.2. application module that wants to use Commons Lang

**application/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parent-project</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>application</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

This module receives Commons Lang `3.14.0` from parent management. The module's `groupId` and version can be inherited from the parent without repeating them.

### 6.3. batch module that does not need any library yet

**batch/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parent-project</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>batch</artifactId>
</project>
~~~

`batch` inherits the management rules but **does not get Commons Lang** on its classpath just because the parent listed it in `dependencyManagement`. When batch code needs a library, add the declaration in `batch/pom.xml`.

The POMs in section 6 are **configuration models**, containing no Java sources to run an application. An example with Java sources and exact stdout is already given in section 4.

### 6.4. Aggregator differs from parent

A POM that has `<modules>` to coordinate the reactor is an **aggregator**. A POM referenced by child modules via `<parent>` is a **parent**. They can be the same file as in the example, but **`<modules>` does not automatically create an inheritance relationship**. A module only inherits management if it specifies an appropriate parent (or receives it through another management mechanism).

## 7. Putting a dependency in parent `dependencies` behaves differently

Suppose the parent declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

Under normal inheritance, **direct dependencies of the parent are inherited into child POMs**. This can cause all child modules to receive Commons Lang, including the `batch` module that does not use the library.

If the same entry is placed in **parent `dependencyManagement`**, children only receive the **version policy**, and only the child that needs it places the corresponding entry in `dependencies`.

**Common design rule:** the parent manages versions in `dependencyManagement`; modules choose dependencies in `dependencies`. Putting a dependency in parent `dependencies` is not always wrong—for example if every module truly needs it—but you must understand its impact across all children.

## 8. A BOM is dependencyManagement shared via import

A **BOM** (Bill of Materials) is a POM artifact that provides a set of versions designed to work together. For the familiar Maven POM `4.0.0` model, how to import a BOM is:

- Place the BOM dependency **inside `dependencyManagement/dependencies`**.
- Specify **`<type>pom</type>`**.
- Specify **`<scope>import</scope>`**.
- Choose a real BOM artifact and version compatible with the project.

Example importing the **JUnit BOM**:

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

This is only a **snippet placed inside `<project>`**. `junit-bom` lets Maven know the corresponding versions for many JUnit artifacts; **it does not automatically add JUnit Jupiter to the test classpath**.

A module that wants to run JUnit Jupiter still declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The BOM supplies the version; the used dependency supplies the demand. If a module writes no JUnit tests, merely importing the BOM does not mean the module automatically gets the JUnit library.

**Do not place a BOM in regular `project/dependencies` with `scope=import`**: under the traditional Maven BOM model, import scope is only used inside `dependencyManagement` with type `pom`.

### BOM and parent do not completely replace each other

A project can only have **one direct parent**, yet it can **import multiple BOMs**. A parent can manage plugin configurations, resources, properties, modules, and dependency policies; BOM import mainly brings in **managed dependencies**, not the entire build configuration of that POM.

Maven 4 introduces additional dedicated BOM/packaging capabilities in its new model; when using Maven 4, check the corresponding documentation. The `type=pom` + `scope=import` syntax above remains the foundational approach for POM 4.0.0 / Maven 3.

## 9. Multiple BOMs, direct entries, and precedence order

If BOM X and BOM Y both manage the same artifact with different versions, **import order can affect the version used**.

According to Maven's dependency mechanism guide:

- A **managed dependency declared directly in the POM importing the BOM** can take precedence over imported entries for the same key.
- If there is no direct entry and two BOMs manage the same artifact, **the BOM listed first usually wins**.
- The import mechanism can occur recursively if a BOM imports another BOM.
- In projects with parent/child and overrides, inspect the effective model; **do not infer solely from the order visible in a single POM**.

Example of import structure:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>bom-x</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>bom-y</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is only a **snippet illustrating import order**; `vn.example:bom-x` and `bom-y` are not guaranteed to exist in a repository. To practice for real, you must use valid BOMs, publishing or installing them first.

**Do not change BOM order in production just to "pick a newer version"** without checking overlapping artifacts and running regression tests. A small change in import order can alter the versions of many different dependencies.

## 10. dependencyManagement affects transitive dependencies

Maven has **transitive dependencies**: if A uses B and B uses C, C can become a dependency of A subject to scope/optional/exclusions and mediation rules.

Suppose:

~~~text
Application A
  |
  +-- library-b:1.0
        |
        +-- library-d:2.0 (transitive)
~~~

A can declare `library-b` without declaring `library-d` directly. If A's POM has a managed entry for D:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>library-d</artifactId>
            <version>1.5.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

then Maven can use version **1.5.0** for dependency D appearing in the graph, because **the project's dependencyManagement applies to transitive project dependencies** when the key matches. This is a way to keep transitive libraries compatible without adding D as a direct dependency just to force a version.

**Two points not to forget:**

1. `dependencyManagement` **does not add D on its own** if D does not appear through any branch and is not declared directly.
2. The coordinates `vn.example:library-b:1.0` and `vn.example:library-d:1.5.0` here are only **conceptual examples**, not real downloadable artifacts.

### Compared with version mediation

If D arrives from multiple branches with different versions and no management decides it, Maven typically applies **nearest definition** (the dependency closer to the root); if depths are equal, **the first declaration wins** under standard rules. `dependencyManagement` helps control transitive versions beyond many default mediation outcomes.

A direct dependency with an explicit version has its own precedence behavior, so **do not assume a managed version overrides every direct version unconditionally**. Diagnose the result with `dependency:tree` on the module being built.

### Optional and exclusions remain in effect

If a dependency is marked **`optional=true`** or excluded from a branch via **`exclusions`**, management does not pull it back in on its own. Management is not a command to "force this artifact onto the classpath at any cost."

If A's source code **directly imports D's API**, it is better to declare D **directly** in A's `dependencies`. This accurately describes the module's needs and avoids accidental reliance on B's transitive structure.

## 11. Management can manage scope and exclusions

Example managing JUnit Jupiter as test scope:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

When a module declares JUnit without an explicit scope/version in an applicable context, Maven can take those managed values. However, in large codebases, **writing `<scope>test</scope>` right on the dependency using JUnit** helps readers see why the library is not in the application's runtime.

`dependencyManagement` also supports metadata such as `exclusions`, `type`, and `classifier`. **Type/classifier must match** the dependency to be managed. Centralized exclusions must be used carefully: an excluded library may still be needed at runtime and cause the JVM to throw `ClassNotFoundException` or `NoClassDefFoundError`.

There is no need to add optional fields to management just to make the configuration look "complete." Centralizing versions is usually the main goal; other defaults should only be present when the team truly agrees on a policy.

## 12. Distinguishing dependencyManagement from pluginManagement

A Maven POM also has:

~~~xml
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
~~~

**`pluginManagement`** manages versions/configuration for Maven plugins. **`dependencyManagement`** manages project dependencies. They **do not replace each other**.

Maven documentation explicitly states that dependencyManagement **does not affect transitive dependencies of plugins** used in the same effective POM. Plugins have their own classpath and dependencies mechanism; if you need to configure a plugin's libraries, check the plugin/dependencies mechanism and separate documentation.

Do not mistake adding `maven-compiler-plugin` to project `<dependencies>` for configuring the `compiler:compile` goal. Compiler is a Maven build plugin; it runs due to packaging/lifecycle binding or an appropriate execution, not because it was placed in application dependencies.

Some parent POMs contain both `dependencyManagement` for libraries and `pluginManagement` for plugin versions. This is a **sensible centralized management style**, provided child modules still select the right dependencies and plugins they need.

## 13. Inspecting with effective POM and dependency tree

To understand why a particular version is chosen, use **two perspectives**:

- **Effective POM**: what configuration does Maven see after inheriting parents, applying profiles, importing BOMs, and merging the model?
- **Dependency tree**: which dependencies does the module actually have, along with their versions/scopes and transitive paths?

### 13.1. Viewing the effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
~~~

When at the parent and wanting to inspect a specific module:

~~~bash
mvn -f application/pom.xml help:effective-pom -Doutput=effective-application-pom.xml
~~~

In Maven Help Plugin versions that support it, `-Dverbose` can add comments about configuration origin:

~~~bash
mvn help:effective-pom -Dverbose -Doutput=effective-verbose-pom.xml
~~~

**Do not edit the generated effective-pom file**; it is only for diagnosis. Seeing a Commons Lang entry in `dependencyManagement` of the effective POM does not mean the module uses Commons Lang. You must check `dependencies` and the corresponding graph.

### 13.2. Viewing the dependency tree

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
~~~

Filter specifically for Commons Lang:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dincludes=org.apache.commons:commons-lang3
~~~

If an artifact is only in managed entries and is not used directly/transitively, it will **not appear as a selected dependency**. When hunting down version conflicts, inspect the tree of the failing module itself rather than relying on another module in the reactor.

### 13.3. Version tracing workflow

1. Identify the **module POM** being built and which profiles are active.
2. Look for the artifact in direct **`dependencies`**; check whether a version is specified.
3. Look for a managed entry in the module POM, parent, and imported BOMs.
4. Match **groupId/artifactId/type/classifier**.
5. If multiple BOMs overlap, check import order and overriding managed entries.
6. Check which branches pull in transitive dependencies; inspect optional/exclusions.
7. Run `dependency:tree` to get the actual version/scope.
8. After fixing, run `mvn clean verify` and relevant functional tests.

For unresolvable dependencies, distinguish **version/model errors** from **repository/network/credentials errors**. A correct managed version whose artifact does not exist in the repository still causes the build to fail when that artifact must be resolved.

## 14. Common mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `package ... does not exist` despite being declared in dependencyManagement | Only managed, no actual dependency yet. | Add the dependency to `dependencies` of the module that needs it. |
| `dependency.version is missing` | No direct version and no matching management. | Declare a version or import/inherit the proper managed version. |
| Build uses a different version than expected from BOM | Module has a direct version, parent/management override, or another BOM was chosen. | Check effective POM, import order, and dependency tree. |
| Child module gets extra library without declaring it | Parent placed the library in **`dependencies`** and child inherited it. | Consider moving the policy to `dependencyManagement` if you do not want to force all modules. |
| Added BOM but JUnit is still missing from test classpath | BOM only manages versions; `junit-jupiter` is not yet declared in dependencies. | Add `junit-jupiter` dependency with test scope. |
| Imported BOM in the wrong place | `scope=import` placed in regular dependencies or missing `type=pom`. | Move to `dependencyManagement`, using `type=pom` + `scope=import`. |
| Management version not applied | Wrong type/classifier, artifact, or different POM/module/parent. | Match key `groupId:artifactId:type:classifier`; read effective POM. |
| A plugin still uses a different internal dependency version | Project dependencyManagement does not govern plugin dependencies. | Check the plugin's own configuration, version, and dependencies. |
| After excluding a transitive dependency, JVM fails | Exclusion/optional removed a needed runtime library. | Check the graph, distribution, and actual classpath. |
| Artifact fails to download despite managed version | Repository/mirror/credentials/network issue or unreleased artifact. | Read the specific resolution error; verify repository and that version exists. |

### Misconceptions to avoid

**"dependencyManagement is the list of libraries used by the application."** False: it is a list of management rules.

**"To use Commons Lang you must write the version in dependencies even if the parent already has it."** False: the version can be filled in from management.

**"Parent dependencies and parent dependencyManagement are the same."** False: real dependencies can be inherited by children and enter the classpath; managed entries do not create dependencies on their own.

**"A BOM is another parent or adds all framework libraries to the project."** False: BOM import brings in managed entries; the module still must select dependencies.

**"Management does not affect transitive dependencies."** False: it can control transitive versions when the artifact appears in the graph.

**"All managed versions always force every direct version."** False: explicitly declared direct dependencies, mediation, and management have distinct precedence rules.

**"dependencyManagement also manages Maven plugin dependencies."** False: Maven separates project dependencies from plugin internals.

**"If the effective POM contains Commons Lang, the runtime classpath definitely has it."** False: you must check its position in the model and dependency tree, and also ensure the launcher distributes the right JARs.

## 15. Dependency management design checklist

1. List the libraries **actually used** in each module.
2. Put shared versions in **parent `dependencyManagement`** or a controlled BOM.
3. Have each module declare the libraries it needs in **`dependencies`**.
4. Avoid repeating versions that are already managed, except for intentional, tested overrides.
5. Place BOM imports in the right location, ensuring `type=pom`, `scope=import`.
6. Review overlapping BOMs and import order; do not change them arbitrarily.
7. Use `pluginManagement` to manage build plugins separately; do not use project dependencyManagement to try to control plugin internals.
8. Avoid putting libraries in parent `dependencies` unless you truly want every child to inherit them.
9. Check transitive dependencies, optional flags, and exclusions before forcing versions.
10. Run `help:effective-pom` and `dependency:tree` on key modules.
11. Run `mvn clean verify`, and test the application with the actual runtime classpath when needed.
12. Document override decisions and centralized upgrade roadmaps.

### Practice exercises

**Exercise 1.** Build the POM in section 4; inspect `dependency:tree`. Verify that `commons-lang3` has compile scope and `junit-jupiter` has test scope, even though no versions are written on the used dependencies.

**Exercise 2.** Keep Commons Lang in management but remove it from `dependencies`; run `mvn clean compile`, and explain the missing `StringUtils` error. Then restore it.

**Exercise 3.** Remove the managed version of Commons Lang without writing a direct version; run validate, identify the missing version error, and restore valid management.

**Exercise 4.** Create a parent and two modules as in section 6. Have `application` use Commons Lang while `batch` declares none. Compare each module's tree to see that only the module that needs it receives the library.

**Exercise 5.** Use JUnit BOM `5.10.2` and declare JUnit Jupiter in dependencies without a version. Run tests to confirm the BOM supplies the version rather than adding the test framework on its own.

**Exercise 6.** In an environment with two real BOMs managing a shared artifact, try swapping import order on a test project and compare the effective POM; do not change production policy before testing.

## 16. Summary

**`dependencies` = libraries the module is using. `dependencyManagement` = information/policy used when that library appears.**

Small projects can put versions directly in dependencies. When there are multiple modules, a parent, and BOMs, placing versions in management and letting each module choose dependencies keeps the dependency graph clean, reduces version duplication, and enables consistent upgrades. In particular, **managing a version does not mean forcing library usage**.

Verify with **`help:effective-pom`** (the effective model) and **`dependency:tree`** (the actual graph) instead of merely spotting an artifact in a POM and assuming it is already on the classpath.

### Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Dependency Plugin — dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
