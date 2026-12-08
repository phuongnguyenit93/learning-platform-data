# Profile Content Restrictions When Declared in Maven settings.xml

## 1. Nature of Profiles in Settings

Maven uses **profiles** to apply a set of configurations when a condition is met or when a user activates them explicitly. However, **a profile placed in `settings.xml` does not have the full capabilities of a profile placed in `pom.xml`**. This is a deliberate design boundary: `settings.xml` describes the Maven execution environment (accounts, network, repositories, machine properties), while the POM describes the project and how to build it.

**Rule to remember:** a profile inside `settings.xml` has only these main elements: **`id`, `activation`, `properties`, `repositories`, and `pluginRepositories`**. The four supported content blocks are `activation`, `properties`, `repositories`, and `pluginRepositories`; `id` identifies the profile.

You cannot place full build plugin configurations, dependencies, or module lists into a settings profile and expect Maven to process them like a POM profile. Conversely, placing properties in a settings profile can **indirectly influence** build configuration if the POM or plugins explicitly reference those properties.

Architecture diagram:

```text
                    project/pom.xml
                           |
       project model: dependencies, plugins, build, modules
                           |
                           +------> Maven build
                           |
~/.m2/settings.xml         |
  profiles                 |
    - activation ----------+  enables profile conditionally
    - properties ----------+  supplies properties to model/filters
    - repositories --------+  locates dependencies
    - pluginRepositories --+  locates Maven plugins
  mirrors / servers / proxies (separate settings-level elements)
```

This lesson covers the **valid XML scope**, **practical impact scope**, **activation methods**, **property interpolation limits**, and **how to partition configuration between settings and POM**.

## 2. Comparison Table: Settings Profile vs. POM Profile

| Configuration / need | Profile in `settings.xml` | Profile in `pom.xml` |
| --- | --- | --- |
| `<id>` | Yes | Yes |
| `<activation>` | Yes | Yes |
| `<properties>` | Yes | Yes |
| `<repositories>` | Yes | Yes |
| `<pluginRepositories>` | Yes | Yes |
| `<dependencies>` | **No** | Yes |
| `<dependencyManagement>` | **No** | Yes |
| `<build>` | **No** | Yes |
| `<plugins>` or `<pluginManagement>` inside build | **No** | Yes |
| `<modules>` | **No** | Yes in a POM profile when appropriate |
| `<reporting>` | **No** | Yes |
| Change `finalName`, source directory, or goal bindings directly | **No** | Yes via suitable build config |
| Declare where to download dependencies/plugins | Yes | Yes |
| Pass values to a plugin already configured in POM via property | Yes, **indirectly** via `properties` | Yes |
| Depends on a private file on the runner machine | Yes | Discouraged, as it hurts reproducibility |

One frequent point of confusion: `<pluginRepositories>` in a settings profile **only declares where Maven looks for plugins**; it is **not** `<build><plugins>` for declaring plugin versions, parameters, or executions.

Nor does being forbidden **inside a profile** mean forbidden in **the entire settings file**. For instance, `<servers>`, `<mirrors>`, `<proxies>`, `<localRepository>`, and `<activeProfiles>` are valid **directly under `<settings>`**, not as child elements of `<profile>`.

## 3. Valid settings.xml Structure

Maven reads a global settings file, typically at `${maven.home}/conf/settings.xml`, and a user settings file, typically at `${user.home}/.m2/settings.xml`. When both exist, Maven merges them; user settings takes precedence for corresponding elements. Pass `-s /path/to/settings-lab.xml` to select an **alternative user settings** for a run, or `-gs` when swapping global settings.

A standalone settings file usable for the examples in this lesson:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <profiles>
        <profile>
            <id>course-env</id>
            <properties>
                <course.greeting>Chào từ settings</course.greeting>
            </properties>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>course-env</activeProfile>
    </activeProfiles>
</settings>
```

Save the example above at `~/.m2/settings-lab.xml` (or a dedicated path with appropriate read permissions); **do not modify or overwrite your machine's real settings if used for other work**.

Structure in the example:

- `<settings>` is the root element of settings XML.
- `<profiles>` is the list of environment profiles.
- `<profile><id>course-env</id>...` defines a named profile.
- `<properties>` supplies property `course.greeting` when the profile is active.
- `<activeProfiles>` sits at the **settings level**, not inside a profile; it requests activation of `course-env`.

Omitting `<repositories>` or `<pluginRepositories>` is still valid; those sections are **optional**, and you do not have to declare all four blocks. When no custom repository is needed, Maven continues using default repositories and active configurations.

**Do not copy a profile wholesale from a POM into settings.** Being valid in one XML document does not make it valid in the other, even though both share the element name `profile`.

## 4. The Four Allowed Content Blocks

### 4.1. activation: When Does the Profile Take Effect?

`<activation>` describes conditions that turn the profile on. Depending on Maven version, common conditions check JDK, operating system, properties, or file existence.

This is an **illustrative content fragment inside `<profile>`**, not a complete settings file:

```xml
<id>env-demo</id>
<activation>
    <property>
        <name>course.mode</name>
        <value>lab</value>
    </property>
</activation>
<properties>
    <course.greeting>Chào từ chế độ lab</course.greeting>
</properties>
```

When a profile contains the snippet above, you can run:

```bash
mvn -s "$HOME/.m2/settings-lab.xml" "-Dcourse.mode=lab" help:active-profiles
```

The flag `-Dcourse.mode=lab` serves as the **profile activation trigger**, unlike `-Dcourse.greeting=...` which directly sets the actual Maven property. For the lab command to work, save the `env-demo` definition in your settings file and match its ID. If you keep `course-env` from Section 3, that profile is enabled via `<activeProfiles>` without needing this condition.

Besides automatic activation, profiles can be selected with `-Pcourse-env` or listed in `<activeProfiles>` inside settings. Activating via `-P` applies **per run**; listing in `<activeProfiles>` applies consistently whenever that settings file is used.

**Impact note:** activation conditions do not expand which XML elements are permitted inside a settings profile. An activated profile still cannot contain `<build>` or `<dependencies>`.

### 4.2. properties: Passing Environment Values to the Model

`<properties>` is a list of named properties you define, for example:

```xml
<properties>
    <course.greeting>Chào từ settings</course.greeting>
    <course.channel>local</course.channel>
</properties>
```

This is also a **child fragment of a profile**, not a complete settings file.

When the profile is active, its properties can be referenced anywhere in the POM/plugins/resources that supports `${course.greeting}` expressions or matching placeholder filtering. However, Maven **creates no built-in behavior** for property `course.greeting` on its own. Your POM, plugin, or code must consume that value.

Two important limits:

1. Properties from a settings profile can participate in POM interpolation, yet **never use properties declared in a settings profile to interpolate `settings.xml` itself**. For instance, do not expect `<localRepository>${course.repo}</localRepository>` to receive a value from `<properties><course.repo>...</course.repo></properties>` in a profile.
2. Hardcoded POM fields that do not reference properties, such as `<artifactId>library</artifactId>` or a literal `<version>1.0.0</version>`, do not automatically change just because settings declares a property with a similar name.

You can use **system properties** like `${user.home}` and **environment variables** like `${env.HOME}` where interpolation is supported in settings. Still, do not confuse those sources with `<properties>` defined by a profile inside the same settings file.

### 4.3. repositories: Where to Download Dependencies

Inside a settings profile, `<repositories>` describes remote repositories Maven may use to resolve dependencies. Illustrative syntax:

```xml
<repositories>
    <repository>
        <id>team-dependencies</id>
        <url>https://repo.example.org/repository/maven-public/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

This is a child snippet of `<profile>`, and `repo.example.org` is **only an example**, not a real address for downloading artifacts. Replace it with an accessible repository or omit this block if unneeded.

`releases` and `snapshots` settings control which artifact types may resolve from that repository. Even when a profile defines a repository, Maven can still apply settings `mirror` entries and other effective repository rules.

**Data-direction note:** `<repositories>` is for **fetching dependencies**, not the default target of `mvn deploy`. A project's publish target is normally declared in `<distributionManagement>` in the POM or in Deploy Plugin config. Settings profiles do not permit `<distributionManagement>`.

### 4.4. pluginRepositories: Where to Download Maven Plugins

`<pluginRepositories>` describes remote repositories holding Maven plugins when plugins need resolution:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>team-build-plugins</id>
        <url>https://repo.example.org/repository/maven-plugins/</url>
    </pluginRepository>
</pluginRepositories>
```

This is also a dummy URL example, not meant to be run as-is. It does not enable a plugin, add an execution, or alter a project's plugin version. To configure `maven-compiler-plugin`, `maven-surefire-plugin`, or a goal, use `<build><plugins>` in the POM or a POM profile.

Key distinction:

- `repositories`: where to fetch **dependency artifacts**.
- `pluginRepositories`: where to fetch **plugin artifacts**.
- `build/plugins`: **which** plugins are configured and how they execute; forbidden in settings profiles.

## 5. Elements Forbidden in a Settings Profile

A POM profile can contain configuration modifying the **project model**, such as dependencies, build plugins, or reporting. Settings profiles **do not support** those sections.

Example that is **structurally invalid if placed in `settings.xml`**:

```xml
<profile>
    <id>bad-build-profile</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </build>
</profile>
```

This snippet is **intentionally invalid in settings**, shown only to help recognize the mistake. Maven may report unrecognized elements when parsing settings; never rely on Maven silently ignoring them and assume the build configuration took effect.

Structures that **do not belong in a settings profile** include:

- `<dependencies>`, `<dependencyManagement>`: adding or managing project library versions.
- `<build>`, `<plugins>`, `<pluginManagement>`, `<executions>`: plugin and build lifecycle configuration.
- `<modules>`: selecting reactor modules.
- `<reporting>`: declaring project reports.
- `<distributionManagement>`: artifact publishing targets.
- `<name>`, `<description>`, `<artifactId>` at project-model level: POM metadata.

Put those inside a `<profile>` in `pom.xml` when environment-specific selection is truly required, or put them in the main POM if they are standard across builds. Never use a settings profile to replace build logic that ought to be reviewed alongside source code.

## 6. Distinguishing Profile Limits from Whole-Settings Scope

Another issue is using the **right position in the XML tree**. The following elements sit **directly under `<settings>`**, not as children of a profile:

| Settings-level element | Purpose |
| --- | --- |
| `<localRepository>` | Local repository path on the machine running Maven |
| `<mirrors>` | Redirects repositories during remote downloads |
| `<servers>` | Configures authentication credentials by server/repository ID |
| `<proxies>` | Proxy settings for the Maven environment |
| `<offline>` | Default offline mode |
| `<interactiveMode>` | Whether interactive prompts are allowed |
| `<pluginGroups>` | Plugin groups searched when resolving short goal prefixes |
| `<profiles>` | Container for settings profiles |
| `<activeProfiles>` | List of activated profile IDs |

For example, if a company uses a shared proxy, **do not** place `<proxies>` inside a profile to toggle proxies on/off like a profile. Proxy configuration belongs at settings level; a separate settings file chosen via `-s` can carry environment-appropriate proxy config.

Similarly, to use a dedicated local repository:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <localRepository>${user.home}/.m2/repository-course</localRepository>
    <profiles>
        <profile>
            <id>course-env</id>
            <properties>
                <course.greeting>Chào từ settings</course.greeting>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>course-env</activeProfile>
    </activeProfiles>
</settings>
```

This is a **complete** settings XML with `<localRepository>` in its proper location. It gives Maven a separate repository without changing what is allowed inside a profile. The path uses `${user.home}`, a system property Maven can interpolate, without depending on property `course.greeting`.

## 7. Runnable Java 17 Example: Settings Profile Providing a Property to the Project

To verify **a settings profile acting through a property without declaring build plugins**, let us build a Java 17 application where Maven Resources Plugin filters a text file at build time.

Structure:

```text
settings-profile-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/dev/course/App.java
    │   └── resources/banner.properties
    └── test/
        └── java/dev/course/AppTest.java
```

### 7.1. Complete POM

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>settings-profile-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is `<build>` in the POM here?** Because settings profiles are not allowed to contain `<build>`. The POM decides **whether filtering runs**, while the settings profile only supplies the **value** filtered into the resource when the profile is active.

### 7.2. Resource Using the Property Supplied by the Settings Profile

Create `src/main/resources/banner.properties`:

```properties
greeting=@course.greeting@
```

In Maven Resources Plugin, `@course.greeting@` is a supported placeholder. When profile `course-env` in settings is active, Resources Plugin uses the property to generate `target/classes/banner.properties` containing:

```properties
greeting=Chào từ settings
```

The source file in `src/main/resources` **is untouched**. If the profile is inactive, the property has no fallback source in this example; the placeholder remains in the resource, so the program below explicitly raises a configuration error. This clearly illustrates the **environment dependency** of settings profiles.

### 7.3. Java Reading the Resource After Maven Filtering

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String messageFor(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không được để trống");
        }

        Properties properties = new Properties();
        try (InputStream stream =
                     App.class.getResourceAsStream("/banner.properties")) {
            if (stream == null) {
                throw new IllegalStateException("Thiếu banner.properties");
            }
            properties.load(new InputStreamReader(
                    stream, StandardCharsets.UTF_8));
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Không đọc được banner.properties", exception);
        }

        String greeting = properties.getProperty("greeting");
        if (greeting == null || greeting.isBlank()
                || greeting.contains("@course.greeting@")) {
            throw new IllegalStateException(
                    "Thiếu course.greeting từ settings profile");
        }
        return greeting + ", " + name.strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(messageFor("Lan"));
    }
}
```

Use `Properties.load(Reader)` with UTF-8, rather than the default `Properties.load(InputStream)` which reads characters as ISO-8859-1, so Vietnamese characters in the resource are not corrupted.

Create `src/test/java/dev/course/AppTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AppTest {
    @Test
    void usesGreetingFromSettings() {
        assertEquals("Chào từ settings, Lan!",
                App.messageFor("  Lan  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> App.messageFor("   "));
    }
}
```

The first test intentionally **requires the specific settings profile** to demonstrate environment configuration being applied. In real projects, consider providing defaults or keeping tests environment-independent; this is a lab to observe settings mechanics, not a recommended pattern for every application.

### 7.4. Running with the Dedicated Settings File

Save `settings-lab.xml` from Section 3 in your chosen location. On Linux/macOS, inside `settings-profile-demo`:

```bash
mvn -version
mvn -s "$HOME/.m2/settings-lab.xml" clean verify
java -cp target/classes dev.course.App
```

When the build succeeds, Surefire runs **2 tests**. The Java command prints **exactly**:

```text
Chào từ settings, Lan!
```

Maven transformed the resource into `target/classes/banner.properties`, compiled Java code into `target/classes/dev/course/App.class`, and ran tests from `target/test-classes`. To package, `mvn -s "$HOME/.m2/settings-lab.xml" package` builds the project JAR in `target/` (not runnable with `java -jar` without a Main-Class manifest entry; the `java -cp` command above works).

On Windows PowerShell, after creating the settings file in your user `.m2` directory:

```powershell
$settings = Join-Path $env:USERPROFILE ".m2/settings-lab.xml"
mvn -s "$settings" clean verify
java -cp target/classes dev.course.App
```

If you do not see the expected string, verify Maven actually read the settings via `-s`, profile `course-env` is active, and the resource was filtered. If the XML file has an error, fix settings before suspecting the Java code.

## 8. How Are Profiles Activated?

Settings profiles activate via `<activation>` conditions, `<activeProfiles>` entries, or CLI `-P`. None of those methods relax the XML restrictions.

| Method | Config / command | Meaning |
| --- | --- | --- |
| Auto-activate on condition | `<activation><property>...</property></activation>` | When condition matches |
| Active via settings | `<activeProfiles><activeProfile>course-env</activeProfile></activeProfiles>` | Default when using that settings file |
| Active via CLI | `mvn -s settings-lab.xml -Pcourse-env verify` | Requests enabling the profile for that run |
| Disable a selected profile | `mvn -P!course-env ...` (may need quoting `!` in some shells) | Depends on Maven/shell syntax; inspect active profiles |

For a simple test, use `<activeProfiles>` as in Section 3, then confirm with Maven Help Plugin:

```bash
mvn -s "$HOME/.m2/settings-lab.xml" help:active-profiles
```

You should see `course-env` in the active set. You can also run:

```bash
mvn -s "$HOME/.m2/settings-lab.xml" help:evaluate -Dexpression=course.greeting -q -DforceStdout
```

With the lab environment, the expected output is:

```text
Chào từ settings
```

Note that a profile defined **outside the POM** (in settings) is not packaged or carried with source code. A teammate cloning the project without matching settings may be unable to reproduce that profile's behavior. That is one reason core build logic must stay in the POM.

## 9. When Settings and the POM Have Profiles with the Same ID

Maven allows profiles with the same name in both the POM and settings. Maven documentation notes that **values from an active settings profile can take precedence over a POM profile with the matching ID** in applicable areas. When two profiles share an ID with different contents, learners easily get confused because inspecting the POM alone hides the effective config.

For example:

- The POM has profile `course-env` setting `course.greeting=Chào từ POM`.
- One machine's settings has profile `course-env` setting `course.greeting=Chào từ settings`.
- When the settings profile is active, overlapping keys can produce results different from reading the POM alone.

Do not rely on ID collisions as an ad-hoc override mechanism. Choose distinct names per responsibility, such as `project-fast-tests` for a POM profile and `company-repository` for a settings profile. If you must reuse an ID, document the intent explicitly and inspect **effective settings**, **active profiles**, and **build output** on your actual Maven version.

One additional point: profiles **are not inherited wholesale** as "new profile definitions" by child POMs; rather, the **effects of an already-active profile** apply to the resulting model. Conditional auto-activation only applies to the profile where it is defined, not automatically activating separate profiles with the same ID across every module.

## 10. You Cannot Use Properties to Bypass Restrictions Directly

People sometimes ask: "Since a settings profile cannot contain `<build>`, if I set `<properties><compiler.release>21</compiler.release></properties>`, isn't that the same as adding plugin config?"

**Not automatically.** It depends on the POM and plugin:

- If the POM has `<release>${compiler.release}</release>` in Maven Compiler Plugin, a matching property can supply the value for that parameter.
- If the POM hardcodes `<release>17</release>` without referencing a property, setting `compiler.release=21` in settings will not change it.
- Even if a plugin supports a user property like `maven.compiler.release`, check whether explicit plugin configuration overrides it. There is no blanket rule that "any settings property always overrides every POM element."
- A settings profile itself cannot add dependencies, plugin executions, or modules merely by inventing an arbitrary property name.
- Changing `maven.compiler.release` does not switch the JDK running Maven to a newer version; the actual JDK must support the requested release.

Illustration of **valid configuration in the POM**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>${compiler.release}</release>
    </configuration>
</plugin>
```

This is **a snippet inside `<build><plugins>` of the POM**, not something placed in settings. Then `compiler.release` can be defined in the POM or a profile, and Maven interpolates it in context. For reproducible builds, provide a default right in the POM rather than forcing everyone to maintain identical personal settings.

## 11. Special Note on settings.xml Interpolation

The Maven Settings Reference notes an easily overlooked limitation: **properties defined inside a settings profile are not used to interpolate `settings.xml` itself**. For example, the following is not a reliable way to set the local repository:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <localRepository>${my.local.repo}</localRepository>
    <profiles>
        <profile>
            <id>repo-lab</id>
            <properties>
                <my.local.repo>/tmp/maven-lab</my.local.repo>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>repo-lab</activeProfile>
    </activeProfiles>
</settings>
```

**The example above intentionally demonstrates a config that does not behave as hoped:** `my.local.repo` is not interpolated from the settings profile into `localRepository` in the same file. To set a dedicated local repository, specify the path directly (or use a supported system/env property), such as:

```xml
<localRepository>${user.home}/.m2/repository-lab</localRepository>
```

Or pass it from the CLI:

```bash
mvn "-Dmaven.repo.local=$HOME/.m2/repository-lab" verify
```

This differs from a property like `course.greeting` flowing from a settings profile into **the POM and resource filtering**, as demonstrated in the lab.

## 12. Working with Repositories Without Breaking Project Builds

You can add a settings profile dedicated to the network environment—for instance, adding only `<repositories>` or `<pluginRepositories>` so team dependencies/plugins resolve from an internal store. When configuring this:

1. Use real URLs, stable IDs, and proper releases/snapshots policies.
2. If the repository requires authentication, configure `<servers>` at the **settings level** with the matching ID; never put passwords inside `<profile><properties>`.
3. If mirroring Maven Central through a repository manager, prefer declaring `<mirrors>` at the **settings level** rather than adding an arbitrary repository hoping it always takes priority.
4. Keep `<dependencies>`, plugin versions, test configs, and packaging steps inside the POM committed with the project.
5. Test against a real provisioned repository manager rather than running the `example.org` URLs from examples.

In CI/CD, temporary settings can be generated from a secret store and passed via `-s`, while still using the same reviewed POM. This separates **environment configuration and authentication** from **product build logic**.

**Never place tokens in `pom.xml`, never put usernames/passwords in shared properties, and never publish effective settings or debug logs when they contain infrastructure details.**

## 13. Verification and Troubleshooting

These four diagnostic commands help when you are unsure whether a settings profile took effect. Run from the practice project directory:

```bash
mvn -s "$HOME/.m2/settings-lab.xml" help:active-profiles
mvn -s "$HOME/.m2/settings-lab.xml" help:effective-settings
mvn -s "$HOME/.m2/settings-lab.xml" help:effective-pom
mvn -s "$HOME/.m2/settings-lab.xml" help:evaluate -Dexpression=course.greeting -q -DforceStdout
```

Read them in order:

- `help:active-profiles` shows which profiles are active.
- `help:effective-settings` shows merged settings, including repository sources and active profiles.
- `help:effective-pom` shows the model after Maven combines the POM, inheritance, and profiles.
- `help:evaluate` reads a specific expression, such as `course.greeting`.

**The most important verification in the example** remains `target/classes/banner.properties` and Java stdout. A properly named profile whose properties are never consumed by the POM will not produce an observable change in the program.

Help Plugin commands may need to download the plugin to the local repository on the first run. Effective settings output can contain internal environment details; do not post it verbatim before checking for sensitive data.

### Common Errors Table

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Maven reports unrecognized `build` tag in settings | Copied a POM profile into settings | Move `<build>` to the POM or a POM profile |
| Maven does not run plugin despite `pluginRepositories` | Confused plugin download source with plugin execution declaration | Put `<build><plugins>` in the POM |
| Dependency not added despite `<dependencies>` in settings profile | Settings profiles do not support dependencies | Declare the dependency in the POM |
| Profile exists in settings but has no effect | Missing `<activeProfiles>`, `-P`, or unmet activation condition | Check `help:active-profiles` |
| `course.greeting` not substituted in resource | Filtering not enabled, wrong placeholder, or profile inactive | Check POM, `@course.greeting@`, and active profile |
| Property value right in settings, yet POM unchanged | POM does not reference the property | Add explicit property usage in the POM/plugin |
| Used settings profile property to set `localRepository` | Interpolation from same settings profile unsupported | Use system/env property or direct path |
| Maven still downloads from unwanted repository | Mirror, another profile repository, or active cache | Check effective settings, mirror config, and logs |
| Config works on machine A, fails on machine B | Different personal settings or missing profile | Move build logic to POM; document environment needs |
| `-Pprofile` fails to find profile | Typo in ID or profile undefined in current scope | Check Maven version and profile ID; Maven 4 may reject nonexistent IDs |
| Thought `<servers>` inside profile enables credentials | `servers` belongs at settings root level | Move `<servers>` outside `<profile>` |
| XML parses fine, yet result is wrong | Unused configuration outside profile, colliding property names | Inspect effective POM, active profiles, and actual artifacts |

## 14. How to Decide Where Configuration Belongs

Follow a simple design rule:

| Need | Where it belongs |
| --- | --- |
| Add JUnit or JDBC library | `pom.xml` → `dependencies` |
| Specify Compiler Plugin release, Surefire, Shade, executions | `pom.xml` → `build/plugins` or POM profile |
| Select modules for a build variant | `pom.xml` / POM profile per Maven config |
| Override an input property already referenced by POM/plugin | Settings profile, POM profile, or CLI `-D`, depending on who owns the value |
| Choose where Maven downloads dependencies on internal network | Settings profile → `repositories` |
| Choose where Maven downloads plugins | Settings profile → `pluginRepositories` |
| Declare mirrors, proxies, and credentials | `settings` root level, not inside profiles |
| Choose machine-local repository | `settings` root level or `-Dmaven.repo.local` |
| Need identical build on a freshly cloned machine | POM + source + managed wrapper/CI + environment docs |
| Configure publishing to remote repository | POM → `distributionManagement`, separate credentials in settings/CI |

Practical principle: **anything determining functionality, dependencies, and how the product is built belongs in the version-controlled POM; anything determining repository access environment, machine paths, and secrets belongs in settings or a secure configuration system.** Properties in settings should supply environmental parameters rather than replacing project build structure.

## 15. Questions and Exercises

1. Inside a settings profile, classify the following elements as **allowed** or **forbidden**: `id`, `activation`, `repositories`, `pluginRepositories`, `properties`, `dependencies`, `build`, `modules`, `reporting`.
2. Why can `<servers>` appear in `settings.xml` yet cannot appear under `<profile>`? Point out its exact level in the XML tree.
3. Using the runnable example: create `settings-lab.xml`, run `mvn -s ... clean verify`, inspect `target/classes/banner.properties`, and confirm Java prints `Chào từ settings, Lan!`.
4. Remove `<activeProfiles>` from settings and do not pass `-Pcourse-env`. In an environment with no other source for `course.greeting`, why does the example's test fail? Restore the configuration after testing.
5. A teammate placed `<build><plugins>...</plugins></build>` inside a settings profile to enable a plugin only on CI machines. How would you migrate that configuration to the POM / a POM profile?
6. Explain why `<pluginRepositories>` is not the place to add Maven Compiler Plugin to a build.
7. Use `help:active-profiles` and `help:effective-settings` to distinguish declared profiles from profiles that are actually active.
8. A settings profile has `<my.local.repo>/tmp/lab-repo</my.local.repo>` in properties, while top-level settings has `<localRepository>${my.local.repo}</localRepository>`. Why is that not a reliable way to choose the local repo? Name two proper ways.
9. List the risks when a project only builds if a machine has personal settings undocumented by the POM or docs; propose ways to make the project more reproducible.

**Conclusion:** A profile in `settings.xml` is a **narrowly scoped Maven environment configuration tool**, focused mainly on activation, properties, and artifact resolution sources. When you need to alter dependencies, plugins, modules, or build logic, use **profiles in `pom.xml`** and verify with the effective model and build outputs.

## 16. Official References

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven Settings Model — Profile](https://maven.apache.org/ref/3-LATEST/maven-settings/settings.html)
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Apache Maven — Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
