# Maven Profiles: Multiple Active Profiles and Configuration Value Conflicts

## 1. When Multiple Profiles Are Enabled Together, What Does Maven Do?

In Apache Maven, a **build profile** is a set of conditional adjustments to the Project Object Model (POM). A profile can modify `properties`, dependencies, plugin executions, repositories, and other Maven-allowed configuration elements. Profiles are useful for enabling integration tests, release configurations, or extra analysis tools, but they can easily create **conflicts** when two profiles define the same parameter with different values.

For example, suppose a POM has two profiles:

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <app.message>DEV</app.message>
        </properties>
    </profile>
    <profile>
        <id>qa</id>
        <properties>
            <app.message>QA</app.message>
        </properties>
    </profile>
</profiles>
```

This is a **POM fragment** that must sit inside `<project>`, not a standalone POM file. If you run:

```bash
mvn package -P dev,qa
```

Maven constructs **one effective POM** combining the effects of both active profiles; it does not run one build pass for `dev` and a second pass for `qa`. When both assign `app.message`, Maven must select an effective value. The rule for **profiles within the same POM** is: **the profile declared later in the file** takes precedence when writing the same single value; in this example, `qa` wins and `app.message=QA`.

Lesson objectives:

1. Identify all ways profiles can be activated: `-P`, `settings.xml`, `activeByDefault`, and property/JDK/OS/file activation.
2. Predict scalar property conflict outcomes when **multiple profiles are active simultaneously in one POM**, without confusing **`-P` order** with **XML declaration order**.
3. Understand the difference between **overriding a single value** and **merging lists/plugin configurations**.
4. Verify which profiles are actually active, which values are used, and the final artifact using the Maven Help Plugin.
5. Build a complete Java 17 example, produce a JAR, and observe the effects of `local`, `dev`, `qa`, and `audit`.
6. Organize profiles so builds on developer machines and CI remain consistent, avoiding wrong release configurations caused by implicit merges.

The hands-on section assumes **Maven 3.9.x and JDK 17+**. Certain features and profile inspection behaviors in Maven 4 differ from Maven 3; do not treat them as identical when writing pipelines.

## 2. Profile Activation Mechanisms That Can Occur Simultaneously

| Mechanism | Example | Notes |
| --- | --- | --- |
| Explicit CLI activation | `-P dev,qa` | A list of profile IDs; multiple IDs can be enabled |
| Enabled in settings | `<activeProfiles><activeProfile>company</activeProfile></activeProfiles>` | Can come from user/global `settings.xml` |
| Active by default | `<activeByDefault>true</activeByDefault>` | Can turn off when another profile in the same POM is activated |
| Property activation | `-Ddemo.target=qa` | Can activate alongside `-P dev` |
| JDK activation | `<jdk>[17,)</jdk>` | Checks the JDK running Maven; does not install JDKs |
| OS activation | `<os><family>Windows</family></os>` | Can differ between personal laptops and Linux CI |
| File activation | `<file><exists>...</exists></file>` | A file existing on only one machine can alter the build |
| Special conditions | Packaging activation in supported Maven versions | Check against the Maven version in use |

Maven profiles are declared in the **project POM**, **user settings** (`~/.m2/settings.xml`), or Maven **global settings**. Settings profiles have a **more restricted configuration scope**: primarily `activation`, `properties`, `repositories`, and `pluginRepositories`; they cannot arbitrarily declare `build/plugins` like POM profiles.

A single build can simultaneously have `dev` enabled via `-P`, `qa` activated via a property, and a repository profile active from settings. Merely seeing `-P dev` in the terminal is **not enough** to conclude that only one profile is active.

### 2.1. Property Activation Condition

Example **profile fragment**:

```xml
<profile>
    <id>qa</id>
    <activation>
        <property>
            <name>demo.target</name>
            <value>qa</value>
        </property>
    </activation>
    <properties>
        <app.message>QA</app.message>
    </properties>
</profile>
```

Running `mvn package -Ddemo.target=qa` can activate `qa` without `-P qa`. Running `-P dev -Ddemo.target=qa` simultaneously can activate both `dev` and `qa`. The variable controlling activation (`demo.target`) and the variable defined by the profile (`app.message`) are distinct items; separating them avoids self-referential activation designs that are hard to control.

### 2.2. `activeByDefault` Is Not an Always-True Condition

```xml
<profile>
    <id>local</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <app.message>LOCAL</app.message>
    </properties>
</profile>
```

When no other profile in the **same POM** is activated, `local` can be active by default. If the same POM has an `audit` profile enabled via `-P audit`, `local` is disabled even though `audit` does not declare `app.message` at all. In that case, `app.message` may revert to the baseline value outside `<profiles>`.

**Recommendation:** mandatory baseline values for the build should be placed in `<properties>` outside profiles. Do not define all baseline values solely inside `activeByDefault`, because enabling an auxiliary profile can make them vanish.

### 2.3. `-P` Is Not a Priority List

The two commands:

```bash
mvn validate -P dev,qa
mvn validate -P qa,dev
```

activate **the exact same two IDs**. Reordering names on the CLI is not a way to change precedence between profiles in the **same POM**. To change the outcome of the `app.message` conflict in the first example, you must change the POM structure/values or avoid activating both profiles together — do not rely on reordering `-P`.

## 3. Merge Rules When Multiple Profiles Are Active

### 3.1. Single Values with the Same Name: Later-Declared Profile Wins Within the Same POM

Suppose there is a baseline property:

```xml
<properties>
    <app.message>BASE</app.message>
</properties>
```

and the two profiles introduced in Section 1, with `qa` declared **after** `dev`. Within the same POM:

| Active Profiles | Value of `app.message` |
| --- | --- |
| No overriding profile | `BASE` |
| Only `dev` | `DEV` |
| Only `qa` | `QA` |
| `dev`, `qa` | `QA` |
| `qa`, `dev` | `QA` |

This table **assumes no other overrides** from CLI, settings, or additional conditions. Maven documentation states: when multiple profiles are activated in the **same POM or same external file**, the profile **defined later** takes precedence for overlapping elements. This is **XML order**, not activation order.

If you swap the order of two `<profile>` blocks in the POM, the outcome can change even if the build command stays identical. Therefore, for production configs, relying on "later profile wins" to resolve mutually exclusive environments is a latent design bug.

### 3.2. Non-Overlapping Keys: Effects Can Coexist

If `dev` sets `app.message=DEV` and `audit` only sets `audit.enabled=true`, running `-P dev,audit` can produce both `app.message=DEV` and `audit.enabled=true`. The two profiles are **combined**, not mutually exclusive.

A clean way to group profiles:

- **One environment axis:** `dev`, `qa`, `prod`; normally select **one** environment value.
- **Functional axes:** `audit`, `coverage`, `integration-tests`, `static-analysis`; can be enabled alongside an environment and ideally do not override environment properties.

Maven **does not reject `-P dev,prod` by default** just because the names look contradictory. If you want to safeguard deployments, add pipeline rules/checks verifying allowed profile combinations.

### 3.3. `-D` Is Another Override Source in Plugin Contexts

```bash
mvn package -P dev,qa -Dapp.message=CLI
```

In the **Maven Resources Plugin**, the user property `-Dapp.message=CLI` can be used to substitute `@app.message@` during resource filtering, even when active POM profiles also declare `app.message`. In the hands-on example below, the final value in the resource is `CLI`.

**Do not overgeneralize** that `-D` always replaces every field in the POM model. Interpolation and precedence order depend on the field type and plugin. The resource filtering example illustrates a specific case, not arbitrary editing of coordinates like `groupId:artifactId:version`.

### 3.4. Plugin Configurations and Collections Have More Complex Rules

Not every element inside a profile is a scalar property. Distinguish:

| Configuration Type | What Happens When Active Together | How to Verify |
| --- | --- | --- |
| `properties` with same key | Overlapping values are overridden in appropriate order | `help:evaluate`, effective POM, actual output |
| Plugins with different IDs | Both can be added to the build | Effective POM, plugin logs |
| Same plugin (`groupId:artifactId`) | Plugin configuration merges per model/XML rules | Effective POM and executed goals |
| Plugin executions | Check execution ID, phase, goals, inherited config | Effective POM and logs |
| Dependencies | Combined per model rules/dependency keys | Effective POM, `dependency:tree` |
| Repositories | Lists, IDs, settings/POM sources, and mirrors affect order | Effective settings/POM, resolver logs |
| `build.finalName` | Single value can be replaced by another profile | Effective POM and artifact filename |
| Plugin XML configuration | Can override/append partially, not wipe out the whole plugin | Effective POM and plugin output |

Example of two profiles touching **the same plugin** (both are fragments inside `<plugins>` of each profile):

```xml
<!-- profile fast -->
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <skipTests>true</skipTests>
    </configuration>
</plugin>
```

```xml
<!-- profile full -->
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <skipTests>false</skipTests>
        <trimStackTrace>false</trimStackTrace>
    </configuration>
</plugin>
```

When both `fast` and `full` are active, Maven merges the configuration by plugin identity and XML structure. The shared `skipTests` parameter can be replaced; `trimStackTrace`, present only on one side, may still be preserved. **Do not** assume the "winning profile" wipes out all other plugins and executions. Inspect the **effective POM** and run the test goal itself to confirm behavior.

Some plugin configurations support merge attributes such as `combine.self="override"` or `combine.children="append"` in applicable contexts. These are not universal switches to redefine ordering across all profiles; use them only when you understand the model and specific plugin.

## 4. Complete Java 17 Example: Four Testable Profiles

Create a JAR application that reads a `.properties` file **filtered by Maven at build time**. We use:

- `local`: `activeByDefault`, overrides `message=LOCAL`, `mode=local`.
- `dev`: sets `message=DEV`, `mode=dev`.
- `qa`: declared **after `dev`**, sets `message=QA`, `mode=qa`; also has activation via `-Ddemo.target=qa`.
- `audit`: only sets `audit=true`.
- POM outside profiles sets baseline `BASE`, `base`, `false`.

Java reads data packaged into the JAR; the output illustrates merge rules without external library dependencies.

### 4.1. Directory Structure

```text
profile-conflict-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/
        │       └── example/
        │           └── profiledemo/
        │               └── Main.java
        └── resources/
            └── build-info.properties
```

Requires JDK 17+ and Maven 3.9.x. Maven plugins are fetched from the repository if not yet cached; there is no need to create `target` manually beforehand.

### 4.2. Complete pom.xml File

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>profile-conflict-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.message>BASE</demo.message>
        <demo.mode>base</demo.mode>
        <audit.enabled>false</audit.enabled>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-info.properties</include>
                </includes>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.profiledemo.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>local</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <demo.message>LOCAL</demo.message>
                <demo.mode>local</demo.mode>
            </properties>
        </profile>

        <profile>
            <id>dev</id>
            <properties>
                <demo.message>DEV</demo.message>
                <demo.mode>dev</demo.mode>
            </properties>
        </profile>

        <profile>
            <id>qa</id>
            <activation>
                <property>
                    <name>demo.target</name>
                    <value>qa</value>
                </property>
            </activation>
            <properties>
                <demo.message>QA</demo.message>
                <demo.mode>qa</demo.mode>
            </properties>
        </profile>

        <profile>
            <id>audit</id>
            <properties>
                <audit.enabled>true</audit.enabled>
            </properties>
        </profile>
    </profiles>
</project>
```

**Structure explanation:**

1. Baseline values `BASE`, `base`, `false` always exist in the POM, even when `local` is not activated. Because `activeByDefault` can turn off, this is especially important.
2. `qa` is declared after `dev` in the same POM. When both are active, `qa` overrides the two colliding properties `demo.message` and `demo.mode`.
3. `audit` defines a different property, so it can supplement `dev` or `qa`.
4. Activation `<name>demo.target</name><value>qa</value>` activates `qa` when the corresponding user property equals `qa`. `demo.target` **is not** one of the two overridden properties.
5. The Maven Resources Plugin restricts filtering to the text file `build-info.properties` to avoid mistakenly filtering binary files. Never enable filtering on images, JARs, or binary documents.
6. The Maven JAR Plugin sets `Main-Class`, allowing `java -jar` since the application has no external runtime dependencies.

### 4.3. The src/main/resources/build-info.properties File

```properties
message=@demo.message@
mode=@demo.mode@
audit=@audit.enabled@
```

The Maven Resources Plugin supports the `@...@` delimiter. During `process-resources`, placeholders are replaced with effective property values, and the file is copied to `target/classes/build-info.properties`. The `package` phase packages that resource into the JAR.

The sample values are all ASCII, so Java's `Properties.load(InputStream)` reads and prints them reliably. For resources containing Unicode or framework-specific placeholders, verify encoding and delimiter/filtering configuration accordingly.

### 4.4. The src/main/java/com/example/profiledemo/Main.java File

```java
package com.example.profiledemo;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties config = new Properties();

        try (InputStream stream =
                     Main.class.getResourceAsStream("/build-info.properties")) {
            if (stream == null) {
                throw new IllegalStateException(
                        "Missing build-info.properties");
            }
            config.load(stream);
        }

        System.out.println("message=" + config.getProperty("message"));
        System.out.println("mode=" + config.getProperty("mode"));
        System.out.println("audit=" + config.getProperty("audit"));
    }
}
```

This is complete Java code, not pseudocode. The `package` name and `com/example/profiledemo` directory match. The application only reads filtered data from the JAR; it does not access the POM or directly know Maven profile names at runtime.

### 4.5. Default Build

In `profile-conflict-demo/`:

```bash
java -version
javac -version
mvn -version
mvn clean package
java -jar target/profile-conflict-demo-1.0.0.jar
```

Since no other profile is activated, `local` is active by default. **Exact stdout of the `java -jar` line** (excluding Maven logs):

```text
message=LOCAL
mode=local
audit=false
```

`mvn clean package` generates `target/classes/build-info.properties`, `target/classes/com/example/profiledemo/Main.class`, and `target/profile-conflict-demo-1.0.0.jar`.

### 4.6. Only dev

```bash
mvn clean package -P dev
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=DEV
mode=dev
audit=false
```

Enabling `dev` disables `local` activeByDefault in the same POM. `audit.enabled` takes the baseline value `false`.

### 4.7. Only qa

```bash
mvn clean package -P qa
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=QA
mode=qa
audit=false
```

### 4.8. Both dev and qa Active Together

```bash
mvn clean package -P dev,qa
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=QA
mode=qa
audit=false
```

Reversing the order of names:

```bash
mvn clean package -P qa,dev
java -jar target/profile-conflict-demo-1.0.0.jar
```

**Stdout is still:**

```text
message=QA
mode=qa
audit=false
```

Why? Because `qa` is **declared after `dev` in the POM**, not because of CLI order. If you swap the two profile blocks in the POM, the output can change for the same active profile set.

### 4.9. dev Combined with audit

```bash
mvn clean package -P dev,audit
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=DEV
mode=dev
audit=true
```

Both profiles affect distinct keys, so their configurations combine rather than excluding one another.

### 4.10. Only audit: Unexpected Side Effect of activeByDefault

```bash
mvn clean package -P audit
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=BASE
mode=base
audit=true
```

**Not `message=LOCAL`**: activating `audit` prevented `local` activeByDefault from applying. `demo.message` and `demo.mode` reverted to the baseline values in the POM. This is a strong reason **not to put all required default values inside an activeByDefault profile**.

### 4.11. dev, qa, and audit Together

```bash
mvn clean package -P dev,qa,audit
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=QA
mode=qa
audit=true
```

`qa` wins on the two keys shared with `dev`, while `audit` still applies its own effect.

### 4.12. Activating qa via -D While dev Is Enabled via -P

```bash
mvn clean package -P dev -Ddemo.target=qa
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=QA
mode=qa
audit=false
```

`qa` is enabled via property activation and `dev` is explicitly enabled; both are active simultaneously. Within the **same POM**, there is no rule that "a profile enabled via `-P` always overrides an auto-activated profile".

### 4.13. Overriding message Directly During Resource Filtering

```bash
mvn clean package -P dev,qa -Ddemo.message=CLI
java -jar target/profile-conflict-demo-1.0.0.jar
```

Stdout:

```text
message=CLI
mode=qa
audit=false
```

During resource filtering, the user property `-Ddemo.message=CLI` is used instead of `QA` from the POM. This does **not** mean Maven disabled `dev` or `qa`; it simply alters the value supplied to the plugin in this context.

### 4.14. Complete Results Table for the Lab

Assuming no external settings/environment profiles altering the sample:

| Build Command | Active POM Profiles | message | mode | audit |
| --- | --- | --- | --- | --- |
| `mvn clean package` | `local` | LOCAL | local | false |
| `mvn clean package -P dev` | `dev` | DEV | dev | false |
| `mvn clean package -P qa` | `qa` | QA | qa | false |
| `mvn clean package -P dev,qa` | `dev`, `qa` | QA | qa | false |
| `mvn clean package -P qa,dev` | `qa`, `dev` | QA | qa | false |
| `mvn clean package -P dev,audit` | `dev`, `audit` | DEV | dev | true |
| `mvn clean package -P audit` | `audit` | BASE | base | true |
| `mvn clean package -P dev,qa,audit` | `dev`, `qa`, `audit` | QA | qa | true |
| `mvn clean package -P dev -Ddemo.target=qa` | `dev`, `qa` | QA | qa | false |
| `mvn clean package -P dev,qa -Ddemo.message=CLI` | `dev`, `qa` | CLI | qa | false |

**Note:** for each case, you must run `mvn clean package` **again** before `java -jar`. An already built JAR will not change its message just because you later pass a different profile without rebuilding.

## 5. Practical Diagnostics: active-profiles, effective-pom, and Build Outputs

### 5.1. Seeing Exactly Which Profiles Are Active

Use the Maven Help Plugin:

```bash
mvn help:active-profiles
mvn help:active-profiles -P dev
mvn help:active-profiles -P dev,qa
mvn help:active-profiles -P dev -Ddemo.target=qa
```

`help:active-profiles` shows active profiles and usually their declaration source. In the example, the final command must list both `dev` and `qa` from the POM. **Appearance order in the output list is not proof of precedence order**: it only shows which profiles were activated.

### 5.2. Viewing the Effective POM After Profiles Apply

```bash
mvn help:effective-pom -P dev,qa -Doutput=effective-pom.xml
```

The resulting file reveals `demo.message=QA`, `demo.mode=qa`, `audit.enabled=false`, plugins, and merged versions. On supported Help Plugin versions, `-Dverbose` can hint at the source of elements in the effective POM.

To quickly check one property:

```bash
mvn help:evaluate -q -Dexpression=demo.message -DforceStdout -P dev,qa
```

With the sample POM and no external overrides, the expected value is `QA`. When using CLI `-Ddemo.message=CLI`, inspect **the filtered resource file as well**, because plugins and user properties determine what is written into the artifact.

### 5.3. Inspecting Effective Settings

```bash
mvn help:effective-settings
```

Be mindful of sensitive data in settings when sharing output. Cross-check user `~/.m2/settings.xml`, global settings, `-s` and `-gs` flags if used, as well as Maven Wrapper/IDE/CI. A settings profile with the same ID as a POM profile follows its own precedence rules; **do not infer simply from XML position across two different files**.

### 5.4. Inspecting the Actual Artifact

```bash
jar tf target/profile-conflict-demo-1.0.0.jar
java -jar target/profile-conflict-demo-1.0.0.jar
```

The archive must contain `com/example/profiledemo/Main.class`, `build-info.properties`, and `META-INF/MANIFEST.MF`. Inspecting `target/classes/build-info.properties` before packaging also confirms the filtered values:

```text
message=QA
mode=qa
audit=false
```

This is **illustrative output after `mvn clean package -P dev,qa`**, not the original source file. On Windows PowerShell, use `Get-Content .\target\classes\build-info.properties`; on Linux/macOS, use `cat target/classes/build-info.properties`.

## 6. Disabling a Profile That Activated Automatically

Simply omitting `qa` from `-P` may not be enough if it is still enabled by `-Ddemo.target=qa`, settings, or another activation condition.

For example:

```bash
mvn help:active-profiles -P dev -Ddemo.target=qa
```

In the example, both `dev` and `qa` can be active.

Maven supports deactivation via the `!` or `-` negation prefix. To avoid shells interpreting `!` specially, use the syntax:

```bash
mvn help:active-profiles -Ddemo.target=qa -P=-qa
```

To enable `dev` while simultaneously disabling `qa` in the same command:

```bash
mvn help:active-profiles -Ddemo.target=qa -P=dev,-qa
```

Always run `help:active-profiles` to verify the outcome on your exact Maven version and shell. In Maven 4, handling of nonexistent profile IDs and *optional profile* syntax differs from Maven 3; do not port flags blindly between versions without checking documentation.

## 7. Settings, Parent POMs, and Multi-Module Builds Make Conflicts Harder to Spot

### 7.1. Profiles from settings.xml

User/global `settings.xml` allows profiles to affect **properties** and **repositories**. **Illustrative fragment**:

```xml
<profiles>
    <profile>
        <id>company-repo</id>
        <repositories>
            <repository>
                <id>company-artifacts</id>
                <url>https://repo.example.invalid/maven/releases</url>
            </repository>
        </repositories>
    </profile>
</profiles>
<activeProfiles>
    <activeProfile>company-repo</activeProfile>
</activeProfiles>
```

The URL uses the example `.invalid` domain, not a real repository. If this settings profile is active, it can contribute repositories when Maven resolves dependencies. When a settings profile shares **the same ID** as a POM profile, the Maven Settings Reference notes that settings can take precedence for that matching profile ID. However, settings cannot declare `build/plugins` fully like a POM, and merging repositories/repeating elements has its own nuances.

**Correct approach:** inspect `help:active-profiles`, `help:effective-settings`, and `help:effective-pom` together. Do not apply the "later-declared profile in one POM" rule to predict all data coming from both settings and the POM.

### 7.2. Parent and Child: Profile Definitions Are Not Inherited Verbatim

In Maven, **the effects of active profiles** can be inherited as model configuration after profiles are applied, but **profile definition blocks** are not simply copied verbatim from parent to child. If parent and child both have profile ID `qa`, they do not automatically become a single profile with one global activation.

This matters in multi-module reactors: running `mvn -P qa package` at the root can produce different effects across each module's POM. When investigating, inspect the **effective POM per module**, not just the root POM.

### 7.3. Repositories and Lookup Order

Repositories contributed by settings, POMs, parents, profiles, and mirrors follow Maven Resolver's own ordering and ID rules. When multiple repositories share an ID or have different URLs, you cannot conclude solely from "last profile wins". Inspect `effective-settings`, `effective-pom`, and resolver logs; ensure repository IDs do not collide and mirrors are configured properly.

### 7.4. Profiles Auto-Activated by the Build Machine

One developer runs Maven on JDK 21, another on JDK 17; Windows/Linux can also trigger different OS activations. There may also be files present on only one laptop, different user settings, or `.mvn/maven.config` injecting flags. Consequently, builds with "identical-looking" commands can end up with different sets of active profiles.

Reliable CI configurations must pin Maven/JDK versions, valid settings/mirrors, `-P/-D` flags, and log active profiles. Never rely on files that happen to exist in a developer's home directory or local repository.

## 8. Designing Profiles to Reduce Conflicts

**Principle 1 — one environment at a time.** If `dev`, `qa`, and `prod` define different endpoints, build modes, or plugins, treat them as **mutually exclusive choices**. Release pipelines should verify that `dev` and `prod` are never active together. Maven does not block that combination by default.

**Principle 2 — auxiliary tasks should be independent.** `audit`, `coverage`, and `integration-tests` can be designed as additive profiles that avoid overriding environment-defining keys. The sample shows `audit` combines cleanly with `dev` or `qa` without overwriting the message.

**Principle 3 — keep baseline values outside activeByDefault.** Put mandatory properties in POM-level `<properties>`; if a local profile turns off when another profile is enabled, the build still has a well-defined state.

**Principle 4 — do not rely on implicit merges for production.** Even though the later-declared profile wins for scalar properties, that does not guarantee safe results when plugin configs, dependencies, or repositories also conflict. Add pipeline combination checks or appropriate rules.

**Principle 5 — keep secrets out of POMs, CLI, and filtered resources.** Credentials should be managed via a CI secret store or protected settings; CLI `-Dsecret=...` can leak in process lists and shell history/logs, while resource filtering embeds secrets straight into the JAR. Values that change per deployment environment should generally be supplied at runtime rather than building separate artifacts.

**Principle 6 — keep plugin/tool versions stable.** Pin plugin versions, use the Maven Wrapper/CI toolchain properly, and test supported profile combinations. Reordering profiles in a POM is a **behavioral change**, not merely formatting XML neatly.

## 9. Common Errors Table

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `-P dev,qa` produces QA even though dev is first | `qa` is declared later in the POM | Check profile order and effective POM |
| Changing `-P dev,qa` to `-P qa,dev` does not change the value | CLI order does not dictate precedence within the same POM | Do not reorder CLI flags to fix conflicts |
| `-P audit` loses the LOCAL property | `local` activeByDefault was disabled | Put mandatory defaults outside profiles |
| Only dev was enabled yet QA is also active | Property/settings/JDK/OS/file activation | Run `help:active-profiles` and remove the trigger |
| Resource in JAR does not match POM as expected | `-D` user property, extra filter, stale build | Check flags and `target/classes/*.properties` |
| Plugin runs twice or unexpected goal executes | Merged plugin executions, different IDs/phases | Read effective POM and goal logs |
| Tests are skipped in an unexpected environment | Profiles both edit Surefire/Failsafe config | Check `skipTests`, `maven.test.skip`, executions |
| Two machines build differently | Settings, Maven/JDK, or auto-activated profiles differ | Compare active profiles and effective settings |
| Dependencies downloaded from an unexpected repo | Active repository profile or mirror | Check repositories, IDs, mirrors, resolver logs |
| Child module differs from root despite same `-P qa` | Profile definitions and inheritance are per POM | View effective POM per module |
| `mvn validate` succeeds but artifact is wrong | `validate` phase does not run resources/package | Run `clean package` or `clean verify` and inspect artifact |
| Same profile ID in POM and settings gives confusing results | Source precedence and scopes differ | Check both effective settings and effective POM |
| Removed QA from `-P` yet QA still runs | QA is active via another condition | Use explicit deactivation, check with Help Plugin |

## 10. Knowledge Self-Check

**Question 1:** `dev` is declared before `qa` in the same POM, and both set `app.message`. Which value does `-P qa,dev` produce?  
**Answer:** `QA` (assuming no other overrides), because `qa` is declared later; CLI order does not make `dev` win.

**Question 2:** A POM has `local` activeByDefault and `audit` sets a different property. Why can `-P audit` change the message from LOCAL to BASE?  
**Answer:** Active `audit` disables `local`'s activeByDefault. The property reverts to the baseline value outside profiles.

**Question 3:** `dev` and `audit` set different keys; does Maven pick only one profile?  
**Answer:** No. The effects of both can coexist in the effective model.

**Question 4:** `qa` activates via `-Ddemo.target=qa` and you also pass `-P dev`. Does QA automatically turn off?  
**Answer:** No. Both can be active; check `help:active-profiles`.

**Question 5:** Two profiles define two different plugins; does the later profile delete the earlier profile's plugin?  
**Answer:** You cannot infer that. Build/plugin lists merge according to model structure, not simple whole-section last-wins.

**Question 6:** With `-Ddemo.message=CLI` in the example, what is the JAR stdout on the message line after building?  
**Answer:** `message=CLI` because the Maven Resources Plugin uses the user property during filtering.

**Question 7:** Can you deduce the entire order of plugin goals solely from `help:active-profiles`?  
**Answer:** No. You need the effective POM and build logs; the active-profiles list is not a goal schedule.

**Question 8:** Both parent and child have a profile named QA; is the profile definition inherited intact?  
**Answer:** No. Active profile effects can be inherited into the model, but definitions and activations do not automatically become a single global profile.

**Question 9:** Your machine and CI pass the same `-P qa` yet produce different outputs. What should you inspect?  
**Answer:** Settings, implicit activations, flags from IDE/`.mvn/maven.config`, JDK/Maven versions, parent profiles, and the filtered artifact.

**Question 10:** Can simply placing the `prod` profile at the end of the POM guarantee nobody accidentally builds `dev,prod` incorrectly?  
**Answer:** No. You need pipeline rules validating environment selection; merge order does not replace release build safeguards.

## 11. Practice and Operations Checklist

1. Identify **mutually exclusive environment** profiles vs. **additive functional** profiles, using clear IDs.
2. Place mandatory properties at POM level outside profiles or define explicit configuration requirements.
3. Never treat `activeByDefault` as always active; test enabling only an auxiliary profile as well.
4. For colliding properties within the same POM, check **XML declaration order**; do not rely on `-P` order.
5. For plugins/dependencies/repositories, inspect the **merged model** and outputs rather than applying scalar rules to every structure.
6. Run `help:active-profiles` and `help:effective-pom` with the **exact same flags** as the build.
7. Verify `settings.xml`, Maven/JDK versions, and profile activations from CI/IDE when results differ.
8. Run `mvn clean verify` for supported profile combinations; inspect artifacts and test results.
9. Keep secrets out of POMs, public CLI flags, and filtered resources.
10. For releases, block conflicting environment profile combinations and record the configuration used to build the artifact.

## 12. Official Documentation

- [Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
