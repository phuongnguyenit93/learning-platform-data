# Inheriting `groupId` and `version` While Keeping a Separate `artifactId` in Maven POM

In a Maven project with multiple modules, there are typically multiple `pom.xml` files belonging to the same software group and sharing the same release cycle. If every module repeats `groupId` and `version`, merely renaming the group or bumping the version requires editing many places and easily produces modules with inconsistent coordinates.

**POM inheritance** allows a module to **inherit `groupId` and `version` from a parent POM**, while still declaring its own **`artifactId`** to preserve that module's identity.

Example:

```text
Parent POM:
    com.example.training:training-parent:1.0.0-SNAPSHOT

Child POM after inheritance:
    com.example.training:greeting-api:1.0.0-SNAPSHOT
```

Both projects share the same `groupId` and `version` but have different `artifactId`s. **`training-parent` is the artifact of the parent POM; `greeting-api` is the artifact of the child POM.** Maven does not automatically change the child POM's artifactId to the parent's artifactId.

This lesson explains how Maven identifies the parent, the exact coordinate inheritance rules, a runnable Maven/Java 17 example, how to inspect the effective POM, when to override, and common mistakes.

## 1. Reviewing Maven Coordinates and the Parent–Child Relationship

A Maven artifact is commonly identified by three components `groupId:artifactId:version`:

| Component | Meaning | Example |
| --- | --- | --- |
| `groupId` | Group/identifier namespace for a project or organization. | `com.example.training` |
| `artifactId` | Identifying name of the artifact within the group. | `greeting-api` |
| `version` | Artifact version. | `1.0.0-SNAPSHOT` |

When a POM file is a standalone project, you typically declare all three:

```xml
<groupId>com.example.training</groupId>
<artifactId>greeting-api</artifactId>
<version>1.0.0-SNAPSHOT</version>
```

This is only an **XML snippet inside the `<project>` element**, not a complete POM.

When using a parent, the child's `groupId` and `version` can be **inherited** instead of repeated. The child POM needs to point to the parent using the `<parent>` element, containing **the coordinates of the parent POM itself**:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>

<artifactId>greeting-api</artifactId>
```

Elements to distinguish:

- `<parent><groupId>`, `<parent><artifactId>`, and `<parent><version>` **identify who the parent is** so Maven can locate and load the parent model.
- `<project><artifactId>` outside `<parent>` **identifies the child project itself**.
- Because the child POM does not declare `<project><groupId>` and `<project><version>`, Maven takes both values from the parent.
- The child's final coordinates remain `com.example.training:greeting-api:1.0.0-SNAPSHOT`.

**Key takeaway:** `parent.artifactId` is the parent's name, whereas `project.artifactId` is the child's name. Do not use `training-parent` as the artifactId of every module simply because those modules inherit from the parent.

## 2. Exact Inheritance Rules

Maven uses the parent POM when building the child project's model. For the two `project`-level fields `groupId` and `version`:

1. If the **child POM does not declare** that field, Maven inherits the parent's value.
2. If the **child POM explicitly declares** that field, the child's value can override the inherited value.
3. The child POM's own `artifactId` **must still be declared separately** to identify the child artifact.
4. The `artifactId` inside `<parent>` **does not substitute** for `artifactId` at the `<project>` level.

Table of cases, assuming the parent has coordinates `com.example.training:training-parent:1.0.0`:

| Declared at the Child's `project` Level | Effective Coordinates of the Child |
| --- | --- |
| Only `<artifactId>api</artifactId>` | `com.example.training:api:1.0.0` |
| `<groupId>com.example.services</groupId>` and `<artifactId>api</artifactId>` | `com.example.services:api:1.0.0` |
| `<artifactId>api</artifactId>` and `<version>2.0.0</version>` | `com.example.training:api:2.0.0` |
| `<groupId>com.example.services</groupId>`, `<artifactId>api</artifactId>`, `<version>2.0.0</version>` | `com.example.services:api:2.0.0` |
| No `<artifactId>` on the child | The child POM lacks a required identifier; Maven does not automatically copy the parent's artifactId as a fallback. |

Overriding `groupId` or `version` is occasionally necessary, but it should be intentional. If the goal is a set of modules sharing a group and release cycle, **letting children inherit** reduces manual updates.

### Why Is `artifactId` Not Inherited Like the Other Two Fields?

Each Maven module is a project with its own identity. If the parent POM and every child POM all shared the same `groupId`, `artifactId`, and `version`, artifacts at the same coordinates could no longer be distinguished. Maven allows multiple projects to share a group and version, but `artifactId` must reflect the module itself.

For example, in an application:

```text
com.example.training:training-parent:1.0.0-SNAPSHOT   (packaging pom)
com.example.training:domain-model:1.0.0-SNAPSHOT      (packaging jar)
com.example.training:service-api:1.0.0-SNAPSHOT       (packaging jar)
com.example.training:cli-tool:1.0.0-SNAPSHOT          (packaging jar)
```

Modules can inherit from the same parent, but a dependency wanting `service-api` must point to `service-api`, not `training-parent`. The child's `artifactId` is what keeps artifacts distinct.

## 3. The Parent POM File and How to Declare `<parent>`

A parent POM used to share configuration usually has `<packaging>pom</packaging>`. It can simultaneously serve as an aggregator POM for multiple modules, but **inheritance** and **aggregation** are two separate relationships (see section 7).

A minimal child POM with a parent typically consists of `modelVersion`, `parent`, and `artifactId`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>training-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-api</artifactId>
</project>
```

This is a **structurally complete XML child POM**; to actually run a build, Maven must be able to find a parent POM with matching coordinates. In the example, the parent sits in the directory above, so `../pom.xml` is the appropriate path.

Notable details:

- `<parent>` is a **reference to the parent POM**. Maven must resolve the parent before finalizing the child project model.
- The three fields inside `<parent>` must match the parent's actual coordinates: `com.example.training:training-parent:1.0.0-SNAPSHOT`.
- `<relativePath>../pom.xml</relativePath>` specifies where to look for the parent POM in the local directory tree. This path is **relative to the location of the child POM**, not the working directory from which the Maven command is run.
- If `relativePath` is omitted, Maven normally checks `../pom.xml` by default. Writing it explicitly helps learners see the path relationship clearly.
- If the parent is fetched from a repository and you do not want Maven to look for a POM at the default local path, you can use `<relativePath/>`.
- If the parent cannot be resolved from the appropriate location or repository, Maven cannot build the child model properly and will report an error.

**Note:** `<version>` inside `<parent>` is the version of the **referenced parent**. It must be known in order to locate the parent; you cannot omit this field just because the child project wants to inherit `project.version`.

## 4. Complete Practical Example with Java 17

The following example creates a project consisting of a parent POM and a Java module named `greeting-api`. The goal is **to demonstrate that a child POM can omit `groupId`/`version` and still build with the exact expected coordinates**.

### 4.1. Directory Structure

```text
training-parent/
├── pom.xml
└── greeting-api/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── com/
                    └── example/
                        └── training/
                            └── App.java
```

`training-parent/pom.xml` is the parent POM and aggregator. `training-parent/greeting-api/pom.xml` is the child POM. `App.java` belongs to the Java package `com.example.training`; that package name may match the `groupId` convention, but these are **two independent concepts**. Maven does not require the Java package and `groupId` to be identical.

You can create the directories via an IDE or using commands:

Linux/macOS:

```bash
mkdir -p training-parent/greeting-api/src/main/java/com/example/training
cd training-parent
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path training-parent/greeting-api/src/main/java/com/example/training
Set-Location training-parent
```

### 4.2. Parent: `training-parent/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>greeting-api</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Analysis:

- `groupId` = `com.example.training` and `version` = `1.0.0-SNAPSHOT` are the two values the child POM can inherit.
- `artifactId` = `training-parent` is **the name of the parent artifact itself**.
- `packaging=pom` is the packaging type commonly used for parent POMs and required when a POM contains `<modules>` as an aggregator.
- `<modules>` declares the path to the module so the Maven Reactor can build it when run from the root. This configuration **does not itself create an inheritance relationship**; inheritance lives in the child's `<parent>`.
- `maven.compiler.release=17` makes the Java 17 configuration inheritable by the child and used by the Compiler Plugin.
- `pluginManagement` selects the Maven Compiler Plugin version when it is used. Simply placing a plugin in `pluginManagement` does not force arbitrary plugins to run; for a `jar` module, the standard compile phase has the Compiler Plugin bound to the lifecycle.

The example uses a Maven version capable of running Compiler Plugin 3.14.1 and JDK 17+. If the machine has not cached plugins and dependencies yet, Maven needs repository access to download them.

### 4.3. Child: `training-parent/greeting-api/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>training-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-api</artifactId>
    <name>Greeting API</name>
    <description>Module demonstrating groupId and version inheritance.</description>
</project>
```

Here is the core point of this lesson: **there is no direct `<groupId>` or `<version>` at the child's `<project>` level**. Maven inherits them from the parent. The child has its own `<artifactId>greeting-api</artifactId>` and keeps that name during the build.

Effective coordinates:

```text
Parent: com.example.training:training-parent:1.0.0-SNAPSHOT
Child:  com.example.training:greeting-api:1.0.0-SNAPSHOT
```

Because the child POM does not declare `<packaging>`, its default is `jar`, whereas the parent has `packaging=pom`. **`packaging` is not inherited like `groupId` and `version`**; the child project receives the default packaging type or its own declared value.

### 4.4. Java Class: `greeting-api/src/main/java/com/example/training/App.java`

```java
package com.example.training;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello from greeting-api";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

This is a self-contained Java 17+ program in source form, using no external libraries. The file and package match Maven's standard directory structure.

### 4.5. Build and Run

Inside the `training-parent` directory (the root containing the parent POM):

```bash
mvn -version
mvn clean package
java -cp greeting-api/target/classes com.example.training.App
```

After `mvn clean package` succeeds, the final Java command prints **exactly**:

```text
Hello from greeting-api
```

Maven logs may vary by JDK, Maven version, downloaded plugins, and environment; do not try to match the entire log. Maven outputs typically reside under `greeting-api/target`, such as `greeting-api/target/classes/com/example/training/App.class` and `greeting-api/target/greeting-api-1.0.0-SNAPSHOT.jar`.

You can build the child module specifically **from the aggregator POM** using:

```bash
mvn -pl :greeting-api -am clean package
```

`-pl` (projects list) selects a module in the reactor by `artifactId`, while `-am` (also make) instructs Maven to include related projects needed by reactor dependencies. In this example there is only one Java module, so the command mainly illustrates selection; `-am` does not replace declaring dependencies between modules.

On Windows PowerShell, `mvn` and `java` commands have similar syntax once Maven/JDK are in `PATH`. In projects using Maven Wrapper, you can replace `mvn` with `./mvnw` on Linux/macOS or `.\mvnw.cmd` in PowerShell.

## 5. Checking Whether Maven Actually Inherited the Expected Coordinates

Do not just look at the child POM and guess values. Maven has tools to inspect the processed model.

### 5.1. Using the Maven Help Plugin to Evaluate Properties

Standing in `training-parent`, use `-f` to point directly to the child POM:

```bash
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.version -q -DforceStdout
```

For the example above, the **three expected values** in order are:

```text
com.example.training
greeting-api
1.0.0-SNAPSHOT
```

These are three expected values **from three separate commands**, not a single combined stdout. On some versions/setups, the first run of Help Plugin may emit plugin download logs or warnings; `-q -DforceStdout` keeps output concise.

To inspect the referenced parent:

```bash
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.parent.artifactId -q -DforceStdout
```

The expected value is `training-parent`. Comparing it with `project.artifactId=greeting-api` clearly shows Maven distinguishing the **parent's artifact** from the **child's artifact**.

### 5.2. Inspecting the Effective POM

```bash
mvn -f greeting-api/pom.xml help:effective-pom
```

The effective POM is the consolidated Maven model after inheritance, defaults, and relevant configuration. In the child module's output, the effective coordinates will reflect `groupId=com.example.training`, `artifactId=greeting-api`, `version=1.0.0-SNAPSHOT`.

To write the model to a file for easier inspection:

```bash
mvn -f greeting-api/pom.xml help:effective-pom -Doutput=effective-pom.xml
```

Where the output file is written depends on how the Help Plugin resolves paths and the execution directory. Locate the file based on the plugin's log message, and **do not treat the generated output as a replacement source POM**. When inspecting another module, specify `-f` for that module to avoid viewing the parent's effective POM by mistake.

### 5.3. Do Not Confuse Differently Named Expressions

| Expression | Expected Value for Module `greeting-api` |
| --- | --- |
| `${project.groupId}` | `com.example.training` |
| `${project.artifactId}` | `greeting-api` |
| `${project.version}` | `1.0.0-SNAPSHOT` |
| `${project.parent.groupId}` | `com.example.training` |
| `${project.parent.artifactId}` | `training-parent` |
| `${project.parent.version}` | `1.0.0-SNAPSHOT` |
| `${project.basedir}` | The directory containing `greeting-api/pom.xml`, not the parent root. |

This example has only **one level of inheritance** and does not override `groupId`/`version`, so some `project` and `project.parent` values match. When a child overrides `groupId` or `version`, they can differ.

## 6. When Should a Child Declare Its Own `groupId` or `version`?

Inheriting these two fields is a good fit for modules in the same group and release lifecycle, though Maven **does not forbid a child from specifying different values**.

### 6.1. Overriding `groupId`

A child POM may contain:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>

<groupId>com.example.integrations</groupId>
<artifactId>external-adapter</artifactId>
```

This is an illustrative snippet inside `<project>`. The child POM will have coordinates `com.example.integrations:external-adapter:1.0.0-SNAPSHOT`. The parent's coordinates remain `com.example.training:training-parent:1.0.0-SNAPSHOT`.

Changing `groupId` can be useful when the child belongs to a different namespace while still sharing build configuration. However, this changes the artifact coordinates, so any dependencies, repository policies, scripts, or documentation referencing the module must be reviewed.

### 6.2. Overriding `version`

A child POM may declare:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>

<artifactId>experimental-tool</artifactId>
<version>0.5.0-SNAPSHOT</version>
```

Then the child's `project.version` is `0.5.0-SNAPSHOT`, while `project.parent.version` remains `1.0.0-SNAPSHOT`. There are two versions serving **two distinct roles**. The module still inherits configuration from the referenced parent; giving the child a different version does not cause Maven to change the parent version.

Although Maven permits this, modules released together usually avoid overriding `version` if they want to maintain a unified version. For independently released modules, the versioning strategy should be clearly documented and consistently managed.

### 6.3. Do Not Override Without a Reason

If every module needs the same `groupId`/`version`, the cleanest approach remains:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>
<artifactId>some-module</artifactId>
```

Reducing duplication makes release errors less likely, especially in repositories with many modules. Remember, however, that the child POM still must specify the **parent coordinates** in `<parent>`, including the parent version to resolve.

## 7. Inheritance and Aggregation Are Two Separate Relationships

This is the most common source of confusion in multi-module Maven projects.

**Inheritance:** the child module declares `<parent>`, and Maven merges the parent POM model into the child POM according to inheritance rules. This mechanism lets the child receive `groupId`, `version`, and various build configurations from the parent.

**Aggregation:** a POM has `<modules>` listing Maven projects belonging to the reactor so that when running from the aggregator, Maven can process them together. This mechanism does not automatically create `<parent>` in the module POMs.

Diagram:

```text
                    training-parent/pom.xml
                           |
           +---------------+----------------+
           |                                |
    <modules>                         <parent> in
    lists greeting-api                greeting-api/pom.xml
           |                                |
           v                                v
   Aggregation: includes         Inheritance: receives groupId,
   module in reactor build       version, and parent config
```

In the section 4 example, the same POM performs **both roles**:

- The root has `<modules><module>greeting-api</module></modules>`.
- `greeting-api/pom.xml` has `<parent>...training-parent...</parent>`.

If the root **only has `<modules>`** and the child POM **has no `<parent>`**, Maven can still collect and build the modules when they are fully declared, but the modules **do not automatically inherit** coordinates from the root.

If the child POM **has `<parent>`** but the root **does not list it in `<modules>`**, the child can still inherit configuration if Maven can resolve the parent; however, running `mvn package` from the root will not automatically pick up that child via aggregation.

**Git root and Maven root are not synonymous either.** One repository can contain multiple Maven projects that are not in the same reactor; each POM has its own `project.basedir`. To verify which project Maven is actually processing, use `-f` or `help:evaluate` as shown.

## 8. Updating the Parent Version and Modules

Suppose the entire project currently uses `1.0.0-SNAPSHOT` and needs to move to `1.1.0-SNAPSHOT`.

Initially, the parent has:

```xml
<groupId>com.example.training</groupId>
<artifactId>training-parent</artifactId>
<version>1.0.0-SNAPSHOT</version>
```

The child POM references:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>
<artifactId>greeting-api</artifactId>
```

When changing the parent version, **children must also reference the new parent version** as part of the POM update workflow. You cannot edit `<version>` only in the parent and assume `<parent><version>` in every child POM updates automatically. If a child still points to `1.0.0-SNAPSHOT` while the local parent is already `1.1.0-SNAPSHOT`, Maven may reject the local parent path due to mismatched coordinates or attempt to look up the old parent in a repository.

In multi-module projects, you can use the **Maven Versions Plugin** or a suitable release management tool to help update version references, then review the diff and inspect the effective POM. Do not run bulk version-replacement commands without first confirming which modules inherit uniformly and which intentionally carry their own versions.

A sensible verification workflow:

1. Identify the new parent and the modules that actually use it.
2. Update the parent POM version and `<parent><version>` references in the relevant child POMs.
3. Review explicitly declared versions at the child level; decide whether to update or keep them.
4. Run `mvn validate`/`mvn verify` appropriate for the reactor.
5. Inspect `help:evaluate` or `help:effective-pom` for key modules to verify the coordinates are right.

**Do not use an arbitrary property like `${project.version}` inside `<parent><version>` to avoid updates**: Maven must resolve the parent before having the complete child model. Maven has dedicated CI-friendly versioning mechanisms such as `${revision}` in supported scenarios, which is an advanced topic requiring consistent configuration and publishing setup.

## 9. Inheriting Coordinates Does Not Automatically Create Dependencies Between Modules

Suppose there are two modules:

```text
training-parent/
├── pom.xml
├── greeting-api/pom.xml
└── greeting-client/pom.xml
```

Both have:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>
```

However, one module **is not automatically added to the other module's classpath** simply because they share the same parent, groupId, and version. If `greeting-client` wants to use Java classes in `greeting-api`, it must declare an appropriate dependency:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.training</groupId>
        <artifactId>greeting-api</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

This is an illustrative snippet inside `greeting-client`'s POM, assuming **both modules share the same `project.version`**. `${project.version}` here is resolved according to the model of the **module declaring the dependency**, not by looking up every other module's version. If `greeting-api` has a different version, that reference will be wrong.

To avoid repeating dependency versions, the parent can also use `<dependencyManagement>`. However, that is a mechanism for **managing dependency versions**, distinct from the child inheriting `project.version` and distinct from actually adding the dependency to `<dependencies>`.

| Mechanism | Purpose | Automatically Puts Another Module's Code on the Classpath? |
| --- | --- | --- |
| `<parent>` | Selects parent POM; inherits `groupId`, `version`, and configuration. | No. |
| `<modules>` | Collects modules to build in the Maven reactor. | No. |
| `<dependencyManagement>` | Provides dependency config/versions when declared for use. | No. |
| `<dependencies>` | Declares dependencies a module actually requires. | Yes, according to scope and Maven rules. |

A multi-module build may succeed via the reactor, yet classpath resolution still relies on each module's actual dependencies and configuration.

## 10. Common Mistakes When Inheriting `groupId` and `version`

### Mistake 1. Omitting the child's `artifactId`, thinking Maven inherits all three coordinates

**Wrong:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>training-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>
</project>
```

The child POM is missing its own `artifactId`. You must declare it, for example:

```xml
<artifactId>greeting-api</artifactId>
```

This is a project identification error, not a dependency download error. The `artifactId` inside `<parent>` cannot be used instead of `project.artifactId`.

### Mistake 2. Writing the parent's `artifactId` at the child project level

For example, the child writes `<artifactId>training-parent</artifactId>` instead of `greeting-api`, causing the child's coordinates to collide with the parent's if `groupId`/`version` match. Set the child-level `artifactId` to the module's actual name, matching the artifact name consumers use.

### Mistake 3. Confusing `relativePath` with parent coordinates

If the parent is at `../pom.xml` but `<parent><artifactId>` is misspelled, Maven cannot accept that POM as the right parent merely because the file exists. `relativePath` is a **hint for where to look**, whereas the three parent coordinates are the **identity that must match**.

If the parent resides elsewhere, fix the relative path, e.g., `../parent/pom.xml`; if the parent is a released artifact in a repository, consider `<relativePath/>` and ensure the repository contains the matching parent artifact.

### Mistake 4. Changing the parent version while forgetting to update `<parent><version>` in the child

When the parent changes from `1.0.0` to `1.1.0`, a child POM still referencing `1.0.0` will keep trying to resolve the old parent version. Update the reference and verify the inherited result; do not treat the child's `project.version` and `parent.version` as a single shared field.

### Mistake 5. Manually declaring `groupId`/`version` in every child POM even when all match the parent

Not a syntax error, but it increases maintenance overhead and the risk of coordinate drift. If you want children to always follow the parent, omit the duplicate fields and keep only the unique `artifactId`.

### Mistake 6. Confusing aggregation with inheritance

Having `<modules>` while the child POM lacks `<parent>`: modules are collected into the reactor, yet do not inherit coordinates from the aggregator. Having `<parent>` without `<modules>`: inheritance still works, but the module is not built automatically when running the reactor from the root.

### Mistake 7. Treating `<parent>` as a Java library dependency

`<parent>` is for POM model inheritance and **does not add parent code to the classpath**. Parent POMs usually have `pom` packaging, not a JAR with business classes. To use code from another module, declare an actual dependency.

### Mistake 8. Relying on directory names instead of checking Maven coordinates

A directory named `greeting-api` may contain a POM declaring a different `artifactId`. Maven uses the POM as the model source; directory names do not automatically determine coordinates. Check `project.artifactId` with the Help Plugin.

### Mistake 9. Confusing the module's `project.version` with `project.parent.version`

When a child overrides `version`, these two values differ. Referencing another module via `${project.version}` is only safe when versioning aligns. Verify against the effective POM and target artifact coordinates.

### Mistake 10. Not checking whether the parent POM can be resolved in CI

A developer's machine might have installed the parent into the local repository, while a clean CI environment does not. If the parent is neither at the expected `relativePath` nor in accessible repositories, CI may fail with **Non-resolvable parent POM**. Check the project layout and parent publishing workflow rather than blindly editing `groupId`.

## 11. Workflow for Designing Clean and Stable Child POMs

For a repository with multiple modules sharing a group and version, follow this order:

1. **Choose the parent coordinates**: group name, parent artifactId, and shared version.
2. **Declare the parent with `pom` packaging** and truly shareable settings (Java version, encoding, plugin versions, etc.).
3. **In each child POM, declare `<parent>` with the exact three parent coordinates** and `relativePath` if needed.
4. **Assign a distinct `artifactId`** per module's responsibility; omit redundant `groupId`/`version` when intending to inherit.
5. **Only add `<groupId>` or `<version>` in a child** if the module has an independent naming or versioning strategy.
6. **Use `<modules>` on the aggregator** if you need to run multiple modules in the same Maven reactor.
7. **Declare separate dependencies** for code usage between modules.
8. **Run the build and inspect effective coordinates**, especially after parent/version changes.

To quickly verify a module:

```bash
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn -f greeting-api/pom.xml help:evaluate -Dexpression=project.version -q -DforceStdout
```

Expected output for the practice project remains `com.example.training`, `greeting-api`, and `1.0.0-SNAPSHOT`. If it differs, check whether the child POM overrides a value or whether Maven resolved the wrong parent/POM.

## 12. Self-Check Questions

**Question 1.** Parent has `groupId=org.example`, `artifactId=company-parent`, `version=2.3.0`. Child declares the exact `<parent>` pointing to that parent, then only `<artifactId>billing-service</artifactId>`. What are the child's coordinates?

**Answer:** `org.example:billing-service:2.3.0`. The child inherits `groupId`/`version` and keeps its own `artifactId`.

**Question 2.** Why must the child still declare `<parent><artifactId>company-parent</artifactId>` if it already has `<artifactId>billing-service</artifactId>`?

**Answer:** The two elements serve different roles: `artifactId` inside `parent` identifies the parent POM to resolve; `artifactId` at the `project` level identifies the child artifact.

**Question 3.** Child adds `<version>3.0.0</version>` outside `<parent>`, while the parent version is `2.3.0`. What are `project.version` and `project.parent.version`?

**Answer:** `project.version=3.0.0`; `project.parent.version=2.3.0`. The child overrides its own version while still referencing parent version `2.3.0`.

**Question 4.** Parent has `<modules><module>billing-service</module></modules>`, but `billing-service`'s POM has no `<parent>`. Does it automatically inherit `groupId`/`version` from the aggregator?

**Answer:** No. `modules` is aggregation, whereas inheritance requires the child to declare an appropriate `parent`.

**Question 5.** Parent changes its version from `2.3.0` to `2.4.0`, yet the child still writes `<parent><version>2.3.0</version>`. Is the child guaranteed to pick up the new version automatically?

**Answer:** No. The child still points to the old parent version. Update the parent reference and re-verify the effective version.

**Question 6.** Two modules `billing-api` and `billing-storage` share the same parent, `groupId`, and `version`. `billing-api` wants to import classes from `billing-storage`. Is inheriting the same parent enough?

**Answer:** No. An appropriate dependency on the `billing-storage` artifact is needed in `billing-api`'s POM; POM inheritance does not automatically create Java code dependencies.

**Question 7.** Why is running `help:evaluate` per module better than guessing from the parent POM?

**Answer:** Because the child POM may override `groupId`/`version`, the parent may differ from expectations, or you may be building the wrong POM. The effective model reveals the coordinates Maven actually uses.

## Official References

- [Apache Maven – Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): standard example of inheritance; omitting `groupId`/`version` in a child POM; distinguishing inheritance and aggregation.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): `parent`, `relativePath`, identifier fields, `dependencyManagement`, and `pluginManagement`.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, module ordering, and `-pl`, `-am` options.
- [Apache Maven – Help Plugin: evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): inspecting individual values such as `project.groupId`, `project.artifactId`, and `project.version`.
- [Apache Maven – Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the final POM model after inheritance.
- [Apache Maven – Versions Plugin](https://www.mojohaus.org/versions/versions-maven-plugin/): tool to assist updating versions across multiple POMs.
