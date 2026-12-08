# Override and Merge Rules Between Parent POM and Child POM in Maven

## 1. Why Understand All Three: "Inheritance", "Override", and "Merge"?

In a multi-module Maven project, a **parent POM** centralizes shared rules: Java version, dependency versions, plugin configuration, repositories, and organization metadata. The **child POM** inherits the applicable parts and can declare custom values for its own module.

The final result is not simply "all of parent POM plus all of child POM." Maven constructs an **effective POM** across multiple layers:

~~~text
Super POM / Maven defaults
            |
            v
Parent POM (and higher ancestor parents, if any)
            |
            v
Child POM + effects of active profiles
            |
            v
Effective POM of the child
            |
            v
Goals/plugins in the build lifecycle use the effective configuration
~~~

For inheritable elements, in general **child configuration takes precedence when the same field conflicts**, while unreplaced fields remain preserved from the parent. For lists of dependencies, plugins, executions, or nested XML configuration, Maven applies **merging rules by identity/ID or element name**, so you must know which kind of data you are examining.

Four questions when reading a POM:

1. **Is this field inheritable?**
2. **Does the child redeclare the same key or element?**
3. **Will the child's declaration replace or merge with the parent's?**
4. **What result do the effective POM and actual execution show?**

This lesson covers the POM **inheritance/merge mechanism**, which differs from aggregation via **<modules>** or dependencies between two JARs.

## 2. How Does Maven Identify Parent and Child?

A child specifies its parent via **<parent>**:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
</parent>
<artifactId>billing-service</artifactId>
~~~

Maven uses the **parent's groupId:artifactId:version** to resolve the parent POM. By Maven 3 convention, it checks **../pom.xml** or a specified **<relativePath>**, then falls back to repositories if needed; the actual parent coordinates must match. An empty **<relativePath/>** can be used when skipping Maven 3's default filesystem parent lookup.

If the parent has **groupId=com.example** and **version=1.0.0**, a child omitting those two fields receives:

~~~text
Child groupId    = com.example
Child artifactId = billing-service
Child version    = 1.0.0
~~~

**The child's artifactId is not inherited** from the parent; the child must have its own artifactId. The child can directly specify its own **<groupId>** or **<version>** to change those two values.

**Packaging must also be read separately:** a typical parent has **<packaging>pom</packaging>**, whereas a child omitting packaging uses the default **jar**. The child does not automatically inherit **pom** from the parent. If the child is itself meant to be another parent/aggregator, explicitly declare **<packaging>pom</packaging>**.

Having **<modules>** in the parent lets the Maven reactor build those modules, but **does not automatically create an inheritance relationship**. A module listed in `modules` without a **<parent>** pointing to that POM does not receive parent configuration via that relationship.

## 3. Which Groups Are Inherited, and Which Must Be Declared Separately?

The table below summarizes rules for standard Maven 3 / POM 4.0.0 models:

| Element | Rule When Child Inherits | When Child Redeclares |
| --- | --- | --- |
| **groupId**, **version** | Inherited if omitted by child | Direct value in child becomes the child's value |
| **artifactId** | Not inherited | Child must declare its own artifactId |
| **packaging** | Does not adopt parent's packaging; defaults to **jar** | Child chooses its own packaging type |
| **name** | Not inherited under standard POM rules | Child sets its own display name |
| **properties** | Parent keys can be inherited | Same key in child usually replaces parent value |
| **dependencies** | Dependencies declared directly in parent can flow to child | Same-identity dependency is merged/overridden per model; distinct dependencies are added |
| **dependencyManagement** | Dependency management rules propagate down | Child can adjust managed entries with matching identity |
| **build/plugins** | Plugins and executions/configurations can be inherited | Same plugin is merged, same execution ID is merged; child takes precedence on conflict |
| **build/pluginManagement** | Managed plugin versions/configurations can propagate down | Child overrides or adds its own management entries |
| **build/resources**, **testResources**, reporting | Follow specific inheritance/merge rules | Inspect structure and effective POM for exact behavior |
| **repositories**, **pluginRepositories** | Can be inherited | Child can add/adjust entries by matching key |
| **profiles** | Profile definitions are not inherited as ordinary POM elements | Effects of **active** profiles on the parent can appear in the effective child |
| **modules** | Does not create a parent/child relationship | Serves aggregation/reactor; does not replace **<parent>** |

Other metadata such as **description, organization, licenses, developers, scm, url** can also be inherited. Maven applies special handling to certain inherited URLs, so not every URL remains character-for-character identical.

This table describes general behavior. When an element is a list or has multi-level XML configuration, inspect the actual outcome using **help:effective-pom**.

## 4. Overriding Single Values: Matching Keys in Child Usually Win

Parent example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <build.label>parent</build.label>
</properties>
~~~

Child:

~~~xml
<properties>
    <build.label>child</build.label>
</properties>
~~~

In the child's effective POM, the three expected values are:

~~~properties
maven.compiler.release=17
project.build.sourceEncoding=UTF-8
build.label=child
~~~

The child **only overrides build.label**, while the other two properties remain inherited. There is no need to copy the entire **<properties>** block from parent to child.

In model-level scalar fields (such as **<version>** or **<description>**), the child can likewise set its own value. For plugin goal configuration, a child element with the same tag name typically overrides the parent's value, though nested configuration still follows XML merge rules rather than wholesale replacement.

**A property only has effect if something reads it.** Creating a key **build.label** does not automatically rename a JAR or make a program print something different. If no plugin or POM expression reads that property, it is simply configuration metadata available for lookup.

## 5. Dependencies in Parent and Child: Adding, Merging, Managing Versions

Three cases must be distinguished.

### 5.1. Parent Declares a Dependency Directly in `dependencies`

Example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.16.0</version>
    </dependency>
</dependencies>
~~~

If this declaration sits directly in the parent's **<dependencies>**, the child inherits that dependency even if the child does not list it again. This helps for libraries truly needed by **every** module, though it easily saddles modules with unwanted dependencies.

If the child redeclares a dependency with the same identity and different fields, Maven applies merge/child-precedence rules for conflicting fields. For dependency identity in the model, parts such as **groupId, artifactId, type, classifier** matter—not just version. Two dependencies with different identities do not "replace each other"; they can coexist.

**Do not declare the same dependency twice in the same POM** to try creating an override effect. That differs from parent–child inheritance and can trigger model warnings or errors.

### 5.2. Parent Only Manages the Dependency in `dependencyManagement`

Parent example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

A child wishing to use JUnit declares it on its own:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

The child receives **version=5.11.4** and **scope=test** from the inherited `dependencyManagement`, subject to Maven's matching rules. **dependencyManagement does not automatically add JUnit to dependencies** if the child does not use it.

This is a best practice for multi-module projects: the parent controls versions, and each child chooses which libraries it needs.

### 5.3. Child Wants a Different Version Than the Parent

Suppose the parent manages JUnit Jupiter **5.11.4**, yet a child declares the dependency directly with its own version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.3</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

In the child, the direct version **5.11.3** wins over the managed value **5.11.4** for that dependency. A child can also define **dependencyManagement** with the same key to adjust the policy for unversioned dependencies in that child.

Do not change versions arbitrarily just to get a green build: transitive dependencies are also affected by dependency management and can cause runtime conflicts. Use **mvn dependency:tree** to inspect the actual resolved dependency graph.

## 6. `pluginManagement` and `plugins`: Where Management Differs from Activation

Parents typically set shared versions:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is plugin management configuration. Having a plugin **managed** does not mean all of its goals run automatically. A goal runs only when the plugin is bound to a lifecycle or invoked directly; plugins with **default lifecycle bindings** for the packaging still pick up the corresponding management settings.

If the parent has **build/plugins** for Surefire with shared configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <reuseForks>true</reuseForks>
                <trimStackTrace>true</trimStackTrace>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The child can declare the **same plugin** and override one setting:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <trimStackTrace>false</trimStackTrace>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The merged configuration visible in the child's effective POM is:

~~~xml
<configuration>
    <reuseForks>true</reuseForks>
    <trimStackTrace>false</trimStackTrace>
</configuration>
~~~

The child's **trimStackTrace** value wins; **reuseForks** is kept from the parent because the child did not redeclare it. This merge **does not duplicate the Surefire plugin**: in the model, a plugin is identified by **groupId:artifactId**.

**Note:** if the parent has a plugin in **pluginManagement** without placing it in **build/plugins**, declaring the plugin in the child's **build/plugins** is one way to make the managed configuration take effect when the goal is actually invoked or lifecycle-bound.

## 7. XML Merge Rules Inside Plugin Configuration

Maven merges elements inside **<configuration>** by **element name**, rather than understanding the Java list semantics a plugin might expect.

### 7.1. Default: Merge; Child Overrides Matching Element Names

Illustrating configuration for a hypothetical plugin purely to explain the model (not a standalone runnable plugin):

**Parent:**

~~~xml
<configuration>
    <options>
        <mode>safe</mode>
        <level>normal</level>
    </options>
</configuration>
~~~

**Child:**

~~~xml
<configuration>
    <options>
        <mode>fast</mode>
    </options>
</configuration>
~~~

In the effective configuration, **mode=fast** comes from the child and **level=normal** comes from the parent:

~~~xml
<configuration>
    <options>
        <mode>fast</mode>
        <level>normal</level>
    </options>
</configuration>
~~~

This differs from replacing the entire **<options>** block. If a child changes only **mode**, it can inadvertently still inherit **level** from the parent. That is the default **merge** rule.

### 7.2. `combine.children="append"`: Appending Child Elements

Suppose the parent has:

~~~xml
<configuration>
    <items>
        <item>parent-a</item>
        <item>parent-b</item>
    </items>
</configuration>
~~~

The child wants to append, keeping parent items before child items:

~~~xml
<configuration>
    <items combine.children="append">
        <item>child-c</item>
    </items>
</configuration>
~~~

Result:

~~~xml
<configuration>
    <items combine.children="append">
        <item>parent-a</item>
        <item>parent-b</item>
        <item>child-c</item>
    </items>
</configuration>
~~~

**combine.children="append"** is very useful when a plugin expects an XML list of multiple elements with the same tag name. Do not assume default merging always concatenates lists; when appending is required, mark it explicitly and verify the effective POM.

### 7.3. `combine.self="override"`: Replacing the Entire Block at That Position

Parent:

~~~xml
<configuration>
    <options>
        <mode>safe</mode>
        <level>normal</level>
    </options>
</configuration>
~~~

Child wants to discard all `options` elements from the parent:

~~~xml
<configuration>
    <options combine.self="override">
        <mode>fast</mode>
    </options>
</configuration>
~~~

The resulting `options` block contains only:

~~~xml
<options combine.self="override">
    <mode>fast</mode>
</options>
~~~

**level=normal** is no longer inherited in this block. When a parent configuration section must not apply to the child, **combine.self="override"** makes the intent much clearer than merely omitting XML nodes.

### 7.4. Scope and Precedence of `combine.*` Attributes

- **combine.children="merge"** and **combine.self="merge"** represent the respective default behaviors.
- **combine.children="append"** places parent child elements first, followed by child elements at the node carrying the attribute.
- **combine.self="override"** replaces the entire parent node content with the child node.
- If the same node specifies both **combine.self="override"** and **combine.children="append"**, override takes precedence; do not configure conflicting semantics.
- These attributes apply **at the node where they are declared**, and do not automatically switch deeply nested nodes to append/override.
- Combine attributes can be inherited to subsequent POM generations, so changes in a parent can affect grandchildren.
- They apply to **plugin configuration XML**, not as a general syntax for appending lists of **dependencies**, **modules**, or **repositories** in a POM.

Only use them when you know the exact configuration structure the target plugin expects. The **Effective POM** lets you verify the merged XML, though to confirm the plugin interprets the result as intended, you must run the goal and inspect the actual behavior.

## 8. Plugin Executions: Matching IDs Merge, Different IDs Remain Separate Executions

A plugin can have multiple **<execution>** blocks. For the same plugin, **execution ID** is the key Maven uses when merging configuration from parent and child.

**Parent:**

~~~xml
<executions>
    <execution>
        <id>check-quality</id>
        <phase>verify</phase>
        <goals>
            <goal>check</goal>
        </goals>
        <configuration>
            <failOnError>true</failOnError>
        </configuration>
    </execution>
</executions>
~~~

**Child:**

~~~xml
<executions>
    <execution>
        <id>check-quality</id>
        <configuration>
            <failOnError>false</failOnError>
        </configuration>
    </execution>
</executions>
~~~

This is an **illustrative XML snippet**; to run in practice, it must sit under a plugin that provides the **check** goal along with any required configuration. Because both executions share **id=check-quality**, Maven **merges by ID**; conflicting parts prefer the child, while unreplaced parts (such as the inherited phase and goal in the example) can remain. This is **not two independent execution runs** with the same ID.

If the child declares an execution with a new ID, such as **check-quality-child**, it adds a separate execution. When multiple goals bind to the same phase, check the resulting behavior and order in logs/effective POM for the actual configuration.

To avoid confusion:

- **Same plugin + same execution id**: Maven merges the execution model; child can replace conflicting fields.
- **Same plugin + different execution id**: both executions can appear in the effective model.
- **Two different plugins**: identical execution ID strings do not merge them into one plugin.
- **Two executions with the same ID in a single POM** is invalid or at best produces unexpected model behavior; do not use it as an override trick.

The **<phase>**, **<goals>**, and **<configuration>** fields inside an execution serve different roles; do not assume "overriding the same ID" wipes out all parent elements. Inspect the merged result before relying on it.

## 9. Preventing a Plugin or Execution from Being Inherited with `inherited=false`

Sometimes a plugin should run only at the parent, such as generating an aggregated report on an aggregator project.

In the **parent POM**, you can use:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <inherited>false</inherited>
    <executions>
        <execution>
            <id>parent-only-task</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target><echo message="parent-only"/></target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**<inherited>false</inherited>** on the plugin states that this plugin declaration **is not propagated down to children**. The plugin can still run on the parent when that phase is invoked; this flag does not mean "skip running the plugin at the parent."

To prevent **one specific execution** while allowing other executions of the same plugin to be inherited, place **<inherited>false</inherited>** directly inside the execution to block:

~~~xml
<execution>
    <id>parent-only-task</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <inherited>false</inherited>
    <configuration>
        <target><echo message="parent-only"/></target>
    </configuration>
</execution>
~~~

These two snippets illustrate options at **two different levels** and do not need to be combined. If a child genuinely needs the plugin on its own, the child can still declare its own plugin configuration.

**inherited=false** is not a way to turn an inherited dependency into "scope=provided", nor does it disable inheritance for the entire parent POM. Its scope is strictly the plugin or execution where the flag is declared.

## 10. Complete Example with Maven 3.9+ and Java 17

The following example creates a parent POM and a real child module. It demonstrates simultaneously:

- Child inherits **groupId/version** and **maven.compiler.release=17**.
- Child overrides property **build.label**.
- Child receives **JUnit's version/scope** from the parent's **dependencyManagement**.
- Parent manages versions of the Compiler, Surefire, and JAR plugins.
- Parent provides shared Surefire configuration; child alters **trimStackTrace** while keeping **reuseForks**.

### 10.1. Project Structure

~~~text
maven-merge-demo/
├── pom.xml
└── demo-app/
    ├── pom.xml
    └── src/
        ├── main/
        │   └── java/com/example/demo/App.java
        └── test/
            └── java/com/example/demo/AppTest.java
~~~

No need to create **target/** manually; Maven generates it during the build.

### 10.2. Parent POM: `maven-merge-demo/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>merge-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>demo-app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <build.label>parent</build.label>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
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
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <reuseForks>true</reuseForks>
                    <trimStackTrace>true</trimStackTrace>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The parent uses **pom** packaging to serve as aggregator/parent. **modules** builds **demo-app** in the same reactor; **<parent>** inside the child POM is what establishes inheritance.

### 10.3. Child POM: `maven-merge-demo/demo-app/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>merge-parent</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>demo-app</artifactId>

    <properties>
        <build.label>child</build.label>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <trimStackTrace>false</trimStackTrace>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The child omits **groupId**, **version**, **packaging**, and JUnit version/scope. Maven resolves:

| Effective Attribute | Value | Source |
| --- | --- | --- |
| **groupId** | **com.example** | Parent |
| **artifactId** | **demo-app** | Child |
| **version** | **1.0.0** | Parent |
| **packaging** | **jar** | Default when omitted by child |
| **maven.compiler.release** | **17** | Parent property |
| **build.label** | **child** | Child override |
| **JUnit Jupiter version** | **5.11.4** | Parent dependencyManagement |
| **JUnit Jupiter scope** | **test** | Parent dependencyManagement |
| **Surefire reuseForks** | **true** | Parent plugin configuration |
| **Surefire trimStackTrace** | **false** | Child plugin configuration |

### 10.4. Java 17 Classes in the Child Module

Create **demo-app/src/main/java/com/example/demo/App.java**:

~~~java
package com.example.demo;

public final class App {
    private App() {
    }

    public static String message() {
        return "POM merge works";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Create **demo-app/src/test/java/com/example/demo/AppTest.java**:

~~~java
package com.example.demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void inheritedJunitSettingsWork() {
        assertEquals("POM merge works", App.message());
    }
}
~~~

The test uses JUnit Jupiter because the child declared the dependency and the parent managed its version/scope. The main class does not require JUnit at runtime.

### 10.5. Compile, Run Tests, and Inspect the Artifact

Requirements: JDK 17+ and Maven 3.9+ able to resolve plugins/dependencies. Run inside **maven-merge-demo/**:

~~~bash
mvn -version
mvn clean verify
java -cp demo-app/target/classes com.example.demo.App
jar tf demo-app/target/demo-app-1.0.0.jar
~~~

When the build succeeds, Surefire runs **1 test**, **0 failures/0 errors**; exact log lines may vary by configuration. The Java command prints the exact stdout:

~~~text
POM merge works
~~~

The main JAR defaults to containing **com/example/demo/App.class** and does not include **AppTest.class**. The POM has not configured **Main-Class** in the manifest, so use **java -cp** rather than assuming **java -jar** will work.

### 10.6. Verifying the Merged Configuration with the Help Plugin

From **demo-app/**, run:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:evaluate -Dexpression=project.packaging -q -DforceStdout
mvn help:evaluate -Dexpression=build.label -q -DforceStdout
~~~

Expected values in exact order for the **five `help:evaluate` commands**:

~~~text
com.example
demo-app
1.0.0
jar
child
~~~

In **effective-pom.xml**, locate **maven-surefire-plugin** and verify **reuseForks=true**, **trimStackTrace=false**, along with the matching version/plugin configuration. Locate the **junit-jupiter** dependency under **dependencies** to verify the applied version/scope.

The **effective-pom.xml** file is diagnostic output, not a file for editing source configuration. Do not commit this file unless the repository specifically requires it.

## 11. Precedence Between Parent, Child, BOM, and Direct Dependencies

There is no single "XML precedence order" covering every case:

- **POM inheritance:** for inheritable scalar fields, child declarations generally take precedence on conflict.
- **dependencyManagement:** a managed dependency entry applies when a matching dependency needs managed defaults; a version declared directly on the dependency normally takes precedence over the managed value.
- **Management in child:** a child can manage a different version than the parent for a dependency with the same identity; this affects the child's dependency management scope.
- **BOM import:** declaring **scope=import**, **type=pom** inside `dependencyManagement` imports managed dependencies from the BOM, yet **does not inherit the BOM's `pluginManagement`/`properties`/`modules`** like a parent POM does.
- **pluginManagement:** manages versions/configuration, affecting plugins in use; does not automatically create lifecycle executions for arbitrary plugins.
- **plugin executions:** merged by plugin identity and execution ID; child can replace conflicting fields, while a new execution ID adds configuration.
- **plugin configuration:** XML merged by element name; use **combine.children** or **combine.self** when altering merge behavior.

**A BOM does not replace a parent:** each child POM has one direct parent, yet can import BOMs for dependency management. When multiple sources manage the same dependency, inspect the effective POM and dependency tree rather than guessing solely from appearance order in docs.

## 12. Profiles and Environment Properties Can Change Results

A parent POM can declare profiles to enable rules, plugins, or properties when JDK/OS/property conditions match.

**Profile definitions are not inherited by children as ordinary POM elements**, though the effects of an **active profile on the parent** can flow into the model received by the child. If active profiles differ between a laptop and CI, the effective POM or build output can differ as well.

Verify with:

~~~bash
mvn help:active-profiles
mvn help:effective-pom -Dverbose
~~~

The **-Dverbose** parameter on Help Plugin can provide annotations about the origin of certain settings. It helps trace effective values back to parent/child declarations, depending on the Help Plugin version.

User properties **-D...** or **settings.xml** can also affect version/repository resolution and plugin execution. Therefore, when debating "did the child override the parent?", verify under the same environment, active profiles, and exact command invocation.

## 13. Resolving Conflicts Without Making the POM Hard to Maintain

Some guidelines when designing parent/child POMs:

1. **Place shared compiler/JDK, encoding, and plugin versions in the parent.** Modules receive consistent defaults.
2. **Place shared dependency versions in `dependencyManagement`.** Each child declares the dependencies it actually uses.
3. **Override only the fields that need to differ in the child.** Do not copy the entire parent configuration just to flip one flag.
4. **Use `pluginManagement` to manage; `build/plugins` to select and configure actually executed plugins.** Understand default lifecycle bindings per packaging.
5. **Use meaningful, stable execution IDs.** If a child wants to customize a parent execution, reuse the same ID; to add independent work, use a distinct ID.
6. **Use `inherited=false` in the parent when an execution must not propagate to children.** Do not rely on children knowing to disable tasks outside their responsibility.
7. **Use `combine.children=append` when truly needing to append XML lists; `combine.self=override` when replacing an entire block.** Verify the plugin accepts the merged structure.
8. **Avoid declaring the same dependency or plugin twice in the same POM.** Merging between parent and child does not legitimize duplicate declarations at the same level.
9. **Use the effective POM to verify the model, and run goals/tests to verify behavior.** An effective POM alone does not prove a goal ran.
10. **Separate inheritance from aggregation.** A parent can manage configuration for modules in other repositories; an aggregator can build modules that do not inherit from it.

In organizations with multiple parent layers, a value seen by a child might originate from a **grandparent**, the direct parent, or the Super POM. Follow the inheritance chain to identify the most sustainable place for the setting.

## 14. Common Mistakes and How to Diagnose Them

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| Child compiles with an unexpected Java release | Child/property/profile overrode parent's release; compiler plugin uses different config | Inspect **maven.compiler.release**, compiler config, and effective POM |
| JUnit version mismatches parent management | Child declared a different version directly, or child management/BOM changed policy | Inspect **dependencies**, **dependencyManagement**, dependency tree |
| Plugin retains parent settings despite child declaring the plugin | Default XML merge keeps nodes the child did not replace | Check node configuration and use intentional override |
| An XML list loses parent values | Default merge matches by element name rather than appending lists | Consider **combine.children="append"** on the appropriate list node |
| Want to drop an entire parent sub-block while keeping child + parent elsewhere | **combine.self="override"** was not placed on the right node | Place override on the node to replace and check effective POM |
| Goal does not run even though `pluginManagement` has configuration | Missing plugin declaration, lifecycle binding, or actual execution | Check **build/plugins**, packaging, and execution plan |
| A goal runs in child despite thinking it belonged only to parent | Plugin/execution is inherited by default | Add **inherited=false** at the right level in the parent |
| An execution gets replaced when child uses the same ID | Executions with matching ID merge in the model | Change ID for an additional execution; keep ID when customizing |
| Build behaves differently locally vs CI | Profiles, -D properties, settings, or JDK/Maven versions differ | Compare active profiles, effective POM, and plugin logs |
| Child cannot resolve parent | Wrong parent coordinates, `relativePath`, cache, or repo | Check **<parent>**, POM location, and repository connectivity |
| Has `<modules>` but no inheritance | Aggregation does not automatically create inheritance | Check **<parent>** inside the module's POM |
| Effective POM is right, yet plugin behaves differently | Plugin interprets config specially, uses different version/goal, or skips | Check plugin logs, version, parameters, and build outputs |

A helpful diagnostic step is reducing the issue to **a single field**: for instance, **trimStackTrace**, **maven.compiler.release**, or the version of one dependency. Determine its value in the parent, in the child, and in the effective POM before inspecting execution results. Avoid bulk-editing XML at once, which obscures which change actually mattered.

## 15. Self-Check Exercise

Suppose the parent provides:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <service.region>global</service.region>
</properties>
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Child:

~~~xml
<properties>
    <service.region>apac</service.region>
</properties>
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

**Question 1:** Which compiler release does the child receive? **17**, because the parent property is inherited.

**Question 2:** What is the value of `service.region` in the child? **apac**, because the child overrides the same property key.

**Question 3:** Does the child have the JUnit dependency? **Yes**, because the child declares it in **dependencies**; the parent only provides version/scope.

**Question 4:** What are the version/scope of JUnit in the child? **5.11.4/test**, per inherited `dependencyManagement`.

**Question 5:** If the parent has plugin configuration with two nodes **mode** and **level**, and the child changes only **mode**, does **level** remain? **Normally yes**, per default XML merge. Use **combine.self="override"** when wanting to replace the entire parent node.

**Question 6:** If parent and child both have execution ID **check-quality** in the same plugin, does Maven treat them as two independent executions? **Not under model inheritance:** they are merged by ID; inspect the effective POM to see the final goal/phase/config.

## 16. Checklist for Reviewing Inherited POMs in Real Projects

1. Open the child **pom.xml**, inspect **<parent>** and **relativePath**.
2. Confirm the parent is the right artifact and resolvable; inspect any grandparent as well.
3. Identify non-inherited fields such as **artifactId**, **name**, and the child's default packaging.
4. Compare **properties**; note matching keys replaced by the child.
5. Compare **dependencies** against **dependencyManagement**; distinguish declaring library usage from merely managing versions.
6. Compare **build/plugins** against **pluginManagement** and execution IDs.
7. For nested plugin configurations, look for **combine.children**, **combine.self**, and **inherited=false**.
8. Check active **profiles**; do not merely read profile definitions inside the parent.
9. Run **mvn help:effective-pom -Dverbose**, **mvn help:evaluate**, and **mvn dependency:tree** as needed.
10. Run the relevant goals/lifecycle and inspect logs and output artifacts before concluding configuration works as intended.

The most useful mental model is separating three layers: **declarations in the parent**, **exceptions in the child**, and **effective values merged by Maven**. When all three layers are observed distinctly, you can cut POM duplication, share build policies, and let each module customize safely under control.

## References

- [Apache Maven — POM Reference: Inheritance and plugin configuration](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
