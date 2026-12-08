# How Profiles Affect Project Model Inheritance in Maven

A Maven project can inherit configuration from a **parent POM** while simultaneously using **build profiles** to alter how it builds depending on environment, invocation flags, or activation conditions. When combining both mechanisms, a crucial question arises: **are profiles defined in the parent passed down to child projects, and if so, what gets passed down?**

**Maven's core rule:** *`<profile>` declarations themselves are not inherited as profiles of the child. Maven activates and injects profiles early into the model where they are defined; afterward, **the configuration effects of active profiles** can be inherited along the parent–child chain under normal inheritance rules.*

This means:

- Parent has profile `strict-quality` and it is **inactive**: configurations inside that profile do not automatically become build configurations of the child.
- Parent has profile `strict-quality` **active**: properties, plugin executions, dependency management, or dependencies added by the profile to the parent model can appear in the child's **effective POM**.
- The child **does not receive a copy of the profile** to treat as its own local profile declaration. Do not confuse "inheriting applied effects" with "inheriting profile definitions".
- Profiles sharing the same `id` in parent, child, or settings are not automatically a single profile. In particular, **implicit activation** applies only within the context containing that profile declaration.

## 1. Distinguishing Inheritance, Profile Activation, and Effective POM

Maven uses the **POM model** to describe a build. A parent POM can manage shared values: library versions, plugin versions/configurations, properties, repositories, and certain metadata. A child specifies its parent via `<parent>`.

A build profile is a **conditional configuration** inside `<profiles>`. When a profile's condition is met or a user activates it directly, Maven injects the elements declared in that profile into the corresponding POM model.

The **effective POM** is the resulting configuration Maven uses after key steps such as reading the Super POM, parent inheritance, profile injection, merging, and interpolation. When evaluating a build, the effective POM is usually far more informative than reading individual `pom.xml` files by eye.

Simplified illustration:

```text
Parent pom.xml
  ├── shared configuration (properties, build, ...)
  └── <profiles>
       └── strict-quality
            ├── activation
            ├── properties
            └── build/plugins/executions
                  |
             Maven evaluates profile activation on parent
                  |
       +----------+-----------+
       |                      |
    Inactive                Active
       |                      |
  parent model has       parent model receives
  shared config          profile effects
       |                      |
       +----------+-----------+
                  |
          Maven applies inheritance
                  |
             Child effective POM
             (child can override/merge)
```

The diagram emphasizes **conceptual ordering**, not all internal phases of the Maven Model Builder. Profile conditions and merge behavior are evaluated according to model context, Maven version, and actual configuration.

### Comparison Table

| Question | Conclusion |
| --- | --- |
| Parent has `<profile id="ci">`; does child see that profile element as a local declaration? | **No.** Profile definitions are not automatically inherited |
| Parent profile is active and sets a property | The injected property is normally inherited unless child overrides it or higher-precedence config exists |
| Parent profile is active and adds a plugin execution in `<build><plugins>` | The plugin/execution can be inherited; `inherited` and merge rules still apply |
| Parent profile is inactive yet declares a dependency | Dependencies in that profile are not added to the parent model for that build |
| Child defines its own profile with the same ID | That profile is declared in the child; its implicit activation does not activate the parent profile |
| Parent is also an aggregator listing `<modules>` | Aggregation is a separate mechanism; it does not replace inheritance |
| Settings activates a profile | Settings can contribute properties/repositories; it does not provide full POM profile capabilities |

## 2. What from an Active Profile Can Affect the Child?

### 2.1. Properties

A profile in the parent can set properties used by plugins or resource filtering:

```xml
<profiles>
    <profile>
        <id>strict-quality</id>
        <activation>
            <property>
                <name>org.quality</name>
                <value>strict</value>
            </property>
        </activation>
        <properties>
            <training.quality.mode>strict</training.quality.mode>
        </properties>
    </profile>
</profiles>
```

This is an **XML snippet placed in the parent POM**, not a standalone POM. When Maven is invoked with the CLI property:

```bash
mvn -Dorg.quality=strict verify
```

the activation condition of the profile in the parent is satisfied. The property `training.quality.mode=strict` is injected into the model before the child inherits from it. If the child does not override the property with the same name, the child can use this value in its build configuration.

Do not conflate the two properties:

- `org.quality=strict`: **input flag** passed via CLI to activate the profile.
- `training.quality.mode=strict`: **profile output value** injected into the model; plugins or resources can read it.

Do not arbitrarily rely on interpolating a property just defined in the POM to trigger a sibling profile condition, because Maven evaluates profile activation very early. Use system/user properties, JDK/OS, or conditions permitted by Maven documentation.

### 2.2. dependencyManagement vs. dependencies

Suppose a parent profile contains:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If the profile is active, the child can receive JUnit version management. However, **dependencyManagement does not automatically add JUnit to the dependency graph**. The child only uses JUnit if it declares `<dependency>` in `<dependencies>` (or inherits a direct dependency declared elsewhere). If the profile is inactive and the child does not specify a version elsewhere, Maven may fail reporting a missing version for that dependency.

If the parent profile declares **`<dependencies>`** instead of management, the dependency can be inherited and alter the classpath of child modules. That has a much broader impact: it can pull in transitive libraries, version conflicts, security risks, or licensing issues.

### 2.3. pluginManagement vs. plugins

A profile can add:

- `<build><pluginManagement>`: manages plugin version/configuration when the plugin is used; goals do not automatically run merely by being managed.
- `<build><plugins>` and `<executions>`: can bind goals to lifecycle phases. When that effect is inherited, children may run extra checks in `validate`, `verify`, or other phases.

For example, the parent has a profile adding the Maven Enforcer Plugin in the `validate` phase. When the profile is active, a child running `mvn verify` passes through `validate` and executes the Enforcer goal. When inactive, that execution does not come from that profile.

An execution can specify `<inherited>false</inherited>` or be affected by plugin merge rules, so do not assume every plugin configuration in a profile always propagates unchanged to every child. **Inspect the effective POM and execution logs.**

### 2.4. Repositories, Profiles, and Environment Impact

An active profile can also add repositories or pluginRepositories. Children can then resolve dependencies/plugins from sources different from the normal environment. However, merely having a repository does not introduce new dependencies unless there is a corresponding declaration or resolution request.

Avoid putting organization-specific internal repositories in parent profiles if it ties builds to a corporate network and prevents external reproducibility. In organizations with a Maven repository manager, mirrors/credentials can be managed securely via `settings.xml`.

**Key point:** inheritance applies to **the parent configuration after profiles have been processed**; Maven does not copy the parent's profile list verbatim to the child.

## 3. How Are Profiles Activated in the Parent?

### 3.1. Explicit Activation with -P

`-P` selects profiles by ID:

```bash
mvn -Pstrict-quality verify
```

This command activates profiles with matching IDs across contexts Maven evaluates, including the parent during model construction. Still, do not assume matching IDs mean parent and child merged into one profile: they remain distinct declarations.

Starting in Maven 4, unresolvable profile IDs may be treated as errors rather than silently ignored; if intentionally referencing a profile absent in some modules, Maven 4 provides optional syntax like `-P?optional-profile`. For CI commands/docs targeting both Maven 3 and 4, keep defined profile IDs consistent and avoid ambiguous IDs.

### 3.2. Property Activation: Easy to Control in CI

Example:

```xml
<activation>
    <property>
        <name>org.quality</name>
        <value>strict</value>
    </property>
</activation>
```

Run:

```bash
mvn -Dorg.quality=strict clean verify
```

Because the CLI property is present when Maven evaluates profile activation, a parent profile using this condition can activate even though the child has no `<profile>` tag. This is useful when multiple services inherit from a shared parent.

**Do not put passwords or secret data in `-D...`** if commands are recorded in CI logs or shell history. Only use properties for non-sensitive configuration signals.

### 3.3. Implicit Activation by JDK, OS, and File

Maven also supports profile activation based on the JDK running Maven, operating system, file presence/absence, and eligible properties. Example:

```xml
<activation>
    <jdk>[17,)</jdk>
</activation>
```

Such a profile activates based on the **JDK version used by Maven**, not simply on `maven.compiler.release` in the POM. If CI uses a different JDK than a developer's machine, the parent may pass different effects down to children.

File-based activation can easily cause differences between parent and child checkouts: which paths/values are available during profile evaluation depends on the model and context. Per Maven documentation, interpolation for file activation is restricted; do not assume all POM properties are already interpolated. For standalone projects referencing a published parent, test file conditions carefully in the actual child environment.

### 3.4. activeByDefault Is Conditional, Not Always Active

```xml
<activation>
    <activeByDefault>true</activeByDefault>
</activation>
```

A profile with `activeByDefault` activates automatically within its **declaring context** when no other profile in the same POM is activated through applicable mechanisms. Another profile active in **that same POM** can cause `activeByDefault` profiles there to turn off.

**Avoid the trap:** a child enabling its own profile does not automatically prove an `activeByDefault` profile in the parent will turn off, because implicit activation is evaluated per container POM. Inspect the effective POM rather than drawing conclusions from similar profile names across modules.

## 4. Complete Java 17 Example: A Parent Profile Changing a Child's Build

Example goals:

1. The parent always manages Java 17, JUnit, and Maven plugin versions.
2. The parent defines a `strict-quality` profile that is **not active by default**.
3. When invoking Maven with `-Dorg.quality=strict`, the parent profile sets `training.quality.mode=strict` and adds a **Maven Enforcer goal in the validate phase**.
4. The child **declares no profiles** yet receives the effects of the active parent profile; the child runs unit tests and builds a JAR.

### 4.1. Directory Structure

```text
workspace/
├── organization-parent/
│   └── pom.xml
└── orders-app/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/orders/App.java
        └── test/java/vn/example/orders/AppTest.java
```

The two directories sit side by side so `orders-app/pom.xml` can point to the parent via `relativePath`. The parent **has no `<modules>`** and therefore does not act as an aggregator for the child.

### 4.2. Complete Parent POM: organization-parent/pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <training.quality.mode>standard</training.quality.mode>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.0</version>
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
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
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
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.3.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>

    <profiles>
        <profile>
            <id>strict-quality</id>
            <activation>
                <property>
                    <name>org.quality</name>
                    <value>strict</value>
                </property>
            </activation>

            <properties>
                <training.quality.mode>strict</training.quality.mode>
            </properties>

            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-enforcer-plugin</artifactId>
                        <version>3.5.0</version>
                        <executions>
                            <execution>
                                <id>require-approved-build-toolchain</id>
                                <phase>validate</phase>
                                <goals>
                                    <goal>enforce</goal>
                                </goals>
                                <configuration>
                                    <rules>
                                        <requireJavaVersion>
                                            <version>[17,)</version>
                                        </requireJavaVersion>
                                        <requireMavenVersion>
                                            <version>[3.9,)</version>
                                        </requireMavenVersion>
                                    </rules>
                                    <fail>true</fail>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
```

**Parent explanation:**

- `packaging=pom` indicates the parent is a POM artifact, not an application JAR.
- Property `training.quality.mode=standard` always exists. When `strict-quality` is active, the profile overrides it to `strict` in the parent model.
- `dependencyManagement` manages the JUnit version but **does not automatically add JUnit as a dependency** to children.
- `pluginManagement` manages versions of plugins called in the JAR lifecycle.
- The Maven Enforcer Plugin is declared inside **`<build><plugins>` of the profile**, with an execution at `validate`. Since it is not outside the profile, it only comes from this profile when active.
- Enforcer requires at least JDK 17 and Maven 3.9 **in the example**. Use Maven 3.9.x and JDK 17+ to practice. This parent POM may download the Maven Enforcer Plugin from the repository on the first strict run.

### 4.3. Complete Child POM: orders-app/pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.build</groupId>
        <artifactId>organization-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../organization-parent/pom.xml</relativePath>
    </parent>

    <groupId>vn.example.app</groupId>
    <artifactId>orders-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The child contains no `<profiles>`, nor does it directly declare `training.quality.mode` or the Maven Enforcer Plugin. It still inherits standard configurations from the parent: Java 17/UTF-8, managed JUnit version, and managed plugin versions.

`<relativePath>../organization-parent/pom.xml</relativePath>` points to the local parent POM. If projects live in separate repositories and the parent is published to a Maven repository, the child can use `<relativePath/>` so Maven resolves the parent from the local/remote repository instead of checking `../pom.xml` by default.

The child declares its own `groupId` and `version`, so the application artifact version **is not mechanically forced** to match the parent version, even though both happen to be `1.0.0` in the example. `packaging=jar` gives the lifecycle the JAR packaging goal.

### 4.4. Java Code and Unit Test

File `orders-app/src/main/java/vn/example/orders/App.java`:

```java
package vn.example.orders;

public final class App {
    private App() {
    }

    public static String message() {
        return "Profile inheritance demo OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

File `orders-app/src/test/java/vn/example/orders/AppTest.java`:

```java
package vn.example.orders;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Profile inheritance demo OK", App.message());
    }
}
```

This is compilable Java 17+. The test uses the JUnit Jupiter version managed by the parent; the Surefire Plugin executes unit tests during the JAR lifecycle via inherited configuration.

### 4.5. Building When the Parent Profile Is Inactive

From `workspace/orders-app`, with Maven 3.9.x and JDK 17+:

```bash
java -version
mvn --version
mvn -B clean verify
java -cp target/orders-app-1.0.0.jar vn.example.orders.App
```

The final Java command prints **exactly**:

```text
Profile inheritance demo OK
```

Because `org.quality` was not set to `strict` (and `-Pstrict-quality` was not used), the profile in the parent is **inactive**, so:

- `training.quality.mode` is inherited from the parent section outside profiles: `standard`.
- Enforcer execution `require-approved-build-toolchain` **is not added by that profile**.
- Plugin/compiler/JUnit versions from the non-profile parent configuration still take effect.

Note: `mvn verify` succeeding does not prove the strict profile ran. You must inspect logs, effects, or the effective POM.

### 4.6. Building When the Parent Profile Is Active

Still inside `workspace/orders-app`:

```bash
mvn -B -Dorg.quality=strict clean verify
java -cp target/orders-app-1.0.0.jar vn.example.orders.App
```

With Maven 3.9.x, JDK 17+, and resolvable plugins, the build passes through the Enforcer execution at the `validate` phase before compile/test/package. The JAR file and Java program stdout remain the same because the Java source does not depend on the quality mode property.

However, **the build model has changed**:

- `training.quality.mode` becomes `strict` in the child's effective model.
- `maven-enforcer-plugin` with execution `require-approved-build-toolchain` is injected into the child build as **an effect of the active parent profile**.
- If the Maven/JDK runtime fails Enforcer rules, the build can fail early at `validate` when the plugin is resolved and executed. That is a change in build behavior, not a change in Java code.

Maven logs printed by plugins may vary by version, terminal colors, and flags; do not assume a fixed log string. Focus on verifying that the Enforcer plugin is invoked and the corresponding execution appears.

### 4.7. Proving via Effective POM Instead of Guessing

After `target` exists (from `clean verify`), run two commands and **keep two separate files**:

```bash
mvn help:effective-pom -Doutput=target/effective-standard.xml
mvn -Dorg.quality=strict help:effective-pom -Doutput=target/effective-strict.xml
```

Note: `help:effective-pom` requires the Maven Help Plugin to be resolvable; if network access is blocked and the plugin is not cached, the command can fail independently of parent/child POM correctness.

Compare:

| Item to Check | effective-standard.xml | effective-strict.xml |
| --- | --- | --- |
| `training.quality.mode` | `standard` | `strict` |
| Enforcer execution `require-approved-build-toolchain` from parent profile | No | Yes |
| `maven.compiler.release` | `17` | `17` |
| JUnit version managed by parent outside profiles | `5.11.0` | `5.11.0` |
| Child artifact | `vn.example.app:orders-app:1.0.0` | Unchanged |

You can inspect the property value with the Help Plugin:

```bash
mvn -q help:evaluate -Dexpression=training.quality.mode -DforceStdout
mvn -q -Dorg.quality=strict help:evaluate -Dexpression=training.quality.mode -DforceStdout
```

Expected values are `standard` and `strict` respectively. The Help Plugin command may add log/ANSI output depending on the runtime; check the evaluated value rather than requiring byte-for-byte identical stdout across all environments.

**Lesson learned:** the child still contains no `<profile id="strict-quality">` declaration, yet its effective POM and lifecycle change depending on whether the profile **in the parent** is active.

## 5. Same Profile ID in Parent and Child Does Not Mean the Same Profile

Suppose the parent has:

```xml
<profile>
    <id>ci</id>
    <activation>
        <property>
            <name>parent.ci</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <quality.source>parent</quality.source>
    </properties>
</profile>
```

And the child has a `ci` profile:

```xml
<profile>
    <id>ci</id>
    <activation>
        <property>
            <name>child.ci</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <quality.child>enabled</quality.child>
    </properties>
</profile>
```

These two snippets must be placed under `<profiles>` in their respective POMs and only **illustrate ID/activation semantics**; they are not complete POM files.

If you only run `-Dchild.ci=true`, the child profile condition can match, yet `parent.ci=true` in the parent remains unsatisfied. Implicit activation of one profile does not propagate to another profile just because they share an ID. Conversely, `-Dparent.ci=true` can activate the parent profile so the child inherits `quality.source`, while the child profile itself remains inactive.

However, `-Pci` is **explicit activation by ID** and can activate matching `ci` profiles in the POMs Maven evaluates, so both contexts can become active together. Therefore, when the same ID appears in multiple POMs, clearly distinguish **explicit activation** from per-container implicit activation.

**Recommendation:** choose descriptive profile IDs and clear activation conditions. Avoid reusing the same ID for incompatible purposes between parent and child, especially when pipelines use `-Pci`.

## 6. Parent Inheritance vs. Aggregation and Settings Profiles

### 6.1. A Parent Is Not an Aggregator

In Maven:

- **Inheritance** happens when a child declares `<parent>`, regardless of whether the parent manages modules.
- **Aggregation** happens when an aggregator POM (`<packaging>pom</packaging>`) lists `<modules>`, letting Maven build multiple modules in the same reactor.

A root aggregator can simultaneously be a parent, though it is not required. **Running `mvn verify` on a standalone parent containing no `<modules>` will not automatically build dozens of child repositories**. Conversely, merely listing a module in an aggregator does not make that module inherit from the aggregator POM.

In a multi-module reactor, each module has its own POM and may have its own profiles and inheritance chain. Thus, running a root build with `-Pci` does not prove every module has the same configuration; inspect the effective POM of each affected module.

### 6.2. Settings Profiles Do Not Replace POM Profiles

Profiles in `~/.m2/settings.xml` or global settings primarily support:

- `properties` for the environment;
- `repositories` and `pluginRepositories`;
- activation conditions within settings scope.

They **cannot be used to arbitrarily declare** `<build><plugins><executions>` or project dependencies like a POM profile. An active settings profile can contribute properties/repositories into the effective model or alter plugin/dependency download routes, but it is not a true parent POM.

Consider settings precedence when properties/profiles share names. Avoid relying on "matching profile names" to guess which source applies; run `help:active-profiles` and `help:effective-pom` in the real environment.

## 7. Profile Interactions: Ordering and Overrides

A child project can receive the same property name or plugin configuration from:

1. Super POM and default values;
2. Parent POM outside profiles;
3. **Active and injected parent profiles**;
4. Child POM outside profiles;
5. **Active child profiles**;
6. Settings properties, system/user properties, or relevant CLI options.

This is a **list of configuration sources**, not an absolute linear precedence order for every element. Maven uses specific merge rules for properties, dependencies, plugins, execution IDs, and profile mechanisms; check the effective POM for the final result.

### Child Can Override Parent Effects

For example, an active parent profile sets:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

The child can declare:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

In this situation, the child value can win through inheritance/merge, causing modules to target Java 17 instead of 21. This is why an organization parent cannot automatically enforce policy on every child using properties alone.

If a requirement is mandatory, the organization needs proper enforcement mechanisms (such as Enforcer rules, CI checks, and project tests), while clearly specifying which child overrides are permitted.

### Multiple Active Profiles in the Same POM

When multiple profiles in the **same POM or an external settings file** are active simultaneously and modify the same field, Maven applies merge/override rules; Maven documentation notes that a profile declared later can take precedence for overlapping fields (while collections may be extended rather than strictly overwritten).

This makes "`-Pfirst,second` means first always wins" an incorrect assumption. Avoid overlapping profiles that modify the same dependency/plugin execution unless ordering and behavior have been verified.

### The activeByDefault Trap

If a POM has a `local` profile with `activeByDefault` and a `ci` profile is activated in **that same POM**, `local` can turn off automatically. When parent and child declare separate `activeByDefault` profiles, do not treat all default profiles as a single global pool.

## 8. When Profiles Modify Dependencies or Plugins: Real-World Risks

| Change from Active Parent Profile | Observable Impact on Child | How to Check |
| --- | --- | --- |
| Changes `maven.compiler.release` | Different Java source/target; build fails if JDK is incompatible | Effective POM, Java/Maven versions, compile |
| Adds `dependencyManagement` | Managed dependency versions in child can change | `dependency:tree`, dependency convergence |
| Adds `<dependencies>` | Child receives new classpath and transitive dependencies | Dependency tree, unit/integration tests |
| Adds Enforcer plugin to `validate` | Build fails early due to new policies | `validate` logs, effective POM |
| Adds plugin to `verify` | Slower build, additional quality gate | Test/CI pipeline and plugin reports |
| Adds repositories/pluginRepositories | Artifact download sources and security policies change | Effective POM/settings, repository trace |
| Uses JDK/OS-based profile | Developer machines and CI diverge on the same source | `mvn --version`, `help:active-profiles` |
| Activates profile via settings on CI | CI builds differ from local if settings lack an equivalent | `help:effective-settings` and effective POM |

**Organizational cost:** a change in a parent profile can trigger widespread failures across children **when they activate the corresponding profile**. With a pinned parent release version, publishing a new parent release **does not automatically update all children**; children must bump the parent coordinates or use another version resolution mechanism. If the parent is a SNAPSHOT or edited locally, be even more careful about reproducibility.

**Risk example:** a parent `ci` profile adds a new `maven-surefire-plugin` execution. If its version/config is incompatible with JUnit or a module has no tests, the child can fail even with unchanged source code. Test against representative child project types before releasing a new parent.

## 9. Diagnostic Workflow When Child Builds Differ from Expectations

### 9.1. Identify the POM and Parent Actually Used

In the child project:

```bash
mvn --version
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn help:active-profiles
```

If the Maven Help Plugin is not in the local repository or the network is unreachable, `help:*` commands can fail due to plugin resolution. That alone does not prove the POM is broken.

Check in the effective POM:

- `groupId/artifactId/version`, parent coordinates, and actual parent version.
- Which properties were injected/overridden.
- `dependencyManagement`, dependencies, and plugin executions.
- Actual plugin versions and phases used.
- Which profiles are active and their declared sources if reported by the tool/log.

### 9.2. Compare Toggling One Condition Off and On

```bash
# Without org.quality=strict
mvn help:effective-pom -Doutput=target/without-strict.xml

# Activating the parent profile in the example
mvn -Dorg.quality=strict help:effective-pom -Doutput=target/with-strict.xml
```

Do not overwrite the same output file when you want to diff. Avoid comparing raw line counts: look for the values or goals creating the difference, such as the Enforcer execution and `training.quality.mode`.

### 9.3. Distinguish Three Questions

1. **Where is the profile defined?** Parent POM, child POM, or settings?
2. **Is the profile active in this build?** Via `-P`, `-D`, JDK/OS/file, `activeByDefault`, or settings?
3. **Which effects entered the effective model and survived inheritance?** Properties, dependencies, plugins, executions, or repositories?

Skipping the third question easily leads to false conclusions like "active means Enforcer definitely ran": a plugin/execution might be disabled, overridden, or unbound to any executed phase.

### 9.4. Do Not Confuse the Maven Model with the Artifact

A Java class printing the same message across two builds **does not prove the effective POMs are identical**. A profile can alter test plugins, compiler flags, or repositories while the application still prints the same string. To verify profile inheritance, inspect the model/lifecycle, not just Java stdout.

Similarly, `mvn -Pci package` can succeed even if a parent profile failed to activate due to mismatched ID, settings, or environment; read the active profile list, effective POM, and specific goal logs.

## 10. Designing Maintainable Profiles in a Parent POM

1. **Keep the standard build path simple.** Outside profiles, the parent holds compiler release, encoding, and stable plugin/dependency versions. Profiles contain only genuinely conditional differences.
2. **Do not use profiles to hide critical application dependencies.** Essential dependencies belong clearly in the POM/parent or managed via a BOM; use profiles to swap dependencies only for clear environment requirements.
3. **Name profiles after their effects.** For example, `strict-quality`, `integration-tests`, `release-signing`; avoid `foo` or overloading `ci` with different meanings.
4. **Keep activation conditions explicit.** Prefer `-P` or transparent `-D...` properties in CI for important policies; limit implicit file/JDK/OS activations when reproducible builds are the goal.
5. **Pin plugin versions and parent versions.** Publish a new parent release rather than mutating old releases; upgrade children in batches with tests and a rollback plan.
6. **Test across diverse child types.** JAR/WAR apps, libraries, annotation-processor modules, testless modules, and multi-module projects can be affected differently.
7. **Limit plugin executions applied to every child.** Decide which goals are mandatory and which are opt-in. Use `<inherited>false</inherited>` where appropriate and verify behavior.
8. **Separate security from source profiles.** Secrets, proxies, and repository credentials belong in settings/CI secrets, not committed in the parent POM.
9. **Keep evidence.** For important parent/profile versions, record effective POMs, active profiles, logs, Maven/JDK versions, and test outcomes of representative children.
10. **Document permitted overrides.** If a child changes `maven.compiler.release` or plugin configuration, the organization must know whether that is valid configuration or a policy violation.

The goal of parent profiles is not making every project "identical", but sharing controlled build variants that are easy to activate, easy to verify, and free of hidden differences between laptops and CI.

## 11. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "If parent has a profile, child inherits that profile verbatim." | Child inherits **effects injected by active parent profiles**, not a copy of the profile definition |
| "Sharing the same ID propagates implicit activation from parent to child." | Implicit activation only checks the POM where the profile is declared |
| "`-Pci` and `-Dci=true` are always equivalent." | `-P` selects ID; `-D` only takes effect if activation has a matching property condition |
| "An inactive parent profile still adds the Enforcer plugin." | Items inside an inactive profile are not injected |
| "Having `dependencyManagement` in an active profile makes child download libraries automatically." | Management only supplies metadata when a dependency is used; it adds no dependencies by itself |
| "Declaring a plugin in pluginManagement makes goals run." | Plugin management does not bind goals; lifecycle binding or an actual plugin execution is required |
| "Child has no `<profiles>`, so parent profiles cannot affect it." | Active parent profiles can still alter the child model via inheritance |
| "`activeByDefault` means always active across all projects." | It is conditional and scoped to the POM where it is declared |
| "All children in an aggregator inherit root configuration." | Aggregation and inheritance are separate mechanisms; children must declare `<parent>` |
| "Maven settings profiles can contain build plugins like POM profiles." | Settings profiles have a limited set of allowed elements |
| "Application prints the same stdout so the profile had no effect." | Profiles can alter plugins/tests/dependencies without changing application stdout |
| "Updating a parent release immediately updates all children." | Children pinned to an older parent release version do not automatically upgrade |

## 12. Practice Questions and Answers

**Question 1.** Parent has profile `strict-quality` activated by property `org.quality=strict`. Child has no `<profiles>` section. Can `mvn -Dorg.quality=strict verify` on the child execute the plugin execution added by the parent profile?

**Answer:** Yes, if the parent profile is activated, the execution can be injected into the parent model and inherited by the child (unless prevented by inheritance/override rules). `verify` runs through the `validate` phase, so the Enforcer goal bound to `validate` can execute.

**Question 2.** Both parent and child have a profile with ID `ci`, but with different property conditions. Does activating only the child's property automatically activate the parent profile?

**Answer:** No. Property-based implicit activation of a profile checks only that profile's condition and does not propagate to profiles sharing the ID in another POM. However, explicit `-Pci` can activate matching `ci` declarations across applicable contexts.

**Question 3.** An active parent profile adds a JUnit version to `dependencyManagement`. Child does not declare JUnit in `dependencies`. Does the child automatically get JUnit on its test classpath?

**Answer:** No. `dependencyManagement` manages metadata/versions; the child must declare an actual dependency or inherit a direct dependency declared elsewhere.

**Question 4.** CI builds with JDK 21 and a laptop with JDK 17. A parent profile activates with `<jdk>[21,)</jdk>`. Why can the two effective POMs differ?

**Answer:** Activation depends on the Java runtime executing Maven. The profile is active on CI's JDK 21 but inactive on the laptop's JDK 17, so properties/plugins/dependencies from the profile are injected differently.

**Question 5.** Parent published version `2.0.0` with a new profile, while the child still pins parent `1.9.0`. When re-running the build without editing the POM, does the child automatically receive the new profile?

**Answer:** No, for immutable parent releases resolved accurately by coordinates. To receive changes from parent `2.0.0`, the child must update its parent version and re-test.

## Official Documentation

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Introduction to the POM: POM inheritance, aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Maven Model Builder: profile activation, profile injection, inheritance](https://maven.apache.org/ref/3.9.12/maven-model-builder/)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven Enforcer Plugin — Introduction](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
