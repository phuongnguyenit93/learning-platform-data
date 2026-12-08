# Maven `repositories` and `pluginRepositories`: Two Different Purposes

## 1. The core question

Maven uses **remote repositories** to download artifacts for builds. However, artifacts can serve two different roles:

- **Project dependency**: a library used by application or test code, such as `org.apache.commons:commons-lang3` or `org.junit.jupiter:junit-jupiter`.
- **Maven plugin**: a tool that executes Maven goals, such as `maven-compiler-plugin`, `maven-surefire-plugin`, `maven-resources-plugin`, or an internal company plugin.

Therefore, Maven has **two repository declaration groups** in the POM:

1. `<repositories><repository>...</repository></repositories>` — where Maven looks for **project dependencies**.
2. `<pluginRepositories><pluginRepository>...</pluginRepository></pluginRepositories>` — where Maven looks for **Maven plugins** and artifacts needed to run plugins.

These are not two mandatory distinct server formats. A Maven repository manager can host both libraries and plugins at the **same URL**; the difference lies in the **repository role during Maven resolution**, meaning which list Maven consults when searching for an artifact.

**Rule to remember:** Adding only `<repositories>` does not guarantee Maven finds a private plugin; adding only `<pluginRepositories>` does not guarantee Maven finds a private application library.

Maven Central is a special case that easily hides this confusion: the Super POM normally provides Central configuration for **both dependencies and plugins**. As a result, projects using only plugins and libraries available on Central typically build even without manually declaring either section.

## 2. Map: what does a Maven build need to resolve?

Suppose you run:

~~~bash
mvn clean verify
~~~

A simplified sequence of operations:

~~~text
                    Maven reads build model
                             |
                 project POM / parent / settings
                             |
           +-----------------+-------------------+
           |                                     |
     Project dependencies                   Build plugins
           |                                     |
     <repositories>                       <pluginRepositories>
           |                                     |
     commons-lang3.jar                  maven-compiler-plugin.jar
     junit-jupiter.jar                  maven-surefire-plugin.jar
     transitive deps POMs               plugin descriptor/metadata
           |                                     |
           +-----------------+-------------------+
                             |
                 Artifacts cached in
                     Maven local repository
                             |
                 Plugins execute appropriate goals
                             |
               compile / test / package / verify
~~~

This diagram does not mean Maven downloads everything from the network on every build: if the local cache already has valid artifacts, Maven can use local copies according to update check policies and configured repository sources.

A **Maven plugin is itself an artifact** with coordinates `groupId:artifactId:version`, a POM, and usually a JAR. The difference is that Maven needs a **plugin descriptor**, goal configuration, and the plugin's own dependency set to run it in a plugin realm. Application libraries and a plugin's internal libraries are not placed on the same Java classpath by default.

## 3. Comparison table of the two most important elements

| Question | `repositories` | `pluginRepositories` |
| --- | --- | --- |
| Primary purpose | Locate project dependencies | Locate Maven plugins for build/reporting |
| Child element | `<repository>` | `<pluginRepository>` |
| Placement in POM | `<project><repositories>` | `<project><pluginRepositories>` |
| Allowed in settings profile? | Yes | Yes |
| Example artifacts | Commons Lang, JUnit, JDBC driver | Compiler, Surefire, Checkstyle, internal plugin |
| Can use same physical URL? | Yes | Yes |
| Needs separate ID? | Each entry has an ID used in config/metadata and auth | Same; ID matches actual repository or mirror |
| Has release/snapshot policy? | Yes | Yes |
| Affects application code classpath? | Selected dependencies follow scope and graph | Plugins run in separate realms; plugin JARs do not enter app automatically |
| Used to upload artifacts? | Not a deploy target declaration | Not a deploy target declaration |

**Important:** Do not confuse `<pluginRepositories>` with `<build><plugins>`.

- `<build><plugins>` declares **which plugins will be used** and how to configure them.
- `<pluginRepositories>` declares **which repositories Maven is allowed to search for plugins**.
- `<build><pluginManagement>` manages plugin versions/configurations where appropriate; it does not replace a plugin repository.
- `<dependencies>` declares **libraries used by the project**.
- `<dependencyManagement>` manages version/scope of project dependencies; it does not declare repositories on its own.

## 4. POM syntax: repository for dependencies

The following snippet goes directly inside the `<project>` element of `pom.xml`:

~~~xml
<repositories>
    <repository>
        <id>company-libraries</id>
        <name>Company Libraries</name>
        <url>https://repo.example.org/repository/maven-libraries</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

Meaning:

- `id=company-libraries`: logical identifier; can link credentials in `settings.xml` or identify the source in logs and metadata cache.
- `url`: repository address; here it is an **illustrative URL**, not a live server.
- `releases.enabled=true`: allows using this repository for release artifacts.
- `snapshots.enabled=false`: do not look up snapshot artifacts at this repository.

A dependency looks like:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.internal</groupId>
        <artifactId>business-client</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
~~~

Maven can only download `com.example.internal:business-client:1.2.0` if the real artifact exists in an appropriate repository, is accessible, and is not blocked by mirrors/other policies. These are **illustrative coordinates**; do not assume they exist on Maven Central.

**If the POM only has this repository in `repositories`**, Maven does not automatically treat `company-libraries` as a plugin repository to find an organization's custom plugins. Plugins are still looked up from the effective plugin repositories list.

## 5. POM syntax: repository for Maven plugins

Snippet placed at the same level as `<repositories>` inside `<project>`:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-build-tools</id>
        <name>Company Maven Plugins</name>
        <url>https://repo.example.org/repository/maven-build-tools</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
~~~

Maven uses this declaration when resolving matching plugins, such as an internal plugin used by the project:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>com.example.build</groupId>
            <artifactId>quality-maven-plugin</artifactId>
            <version>1.4.0</version>
            <executions>
                <execution>
                    <id>run-quality-check</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>audit</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

This is an **illustrative configuration for a hypothetical plugin**: `com.example.build:quality-maven-plugin:1.4.0` and the `audit` goal only run when an organization actually releases a plugin with matching coordinates and goal. Do not copy verbatim and expect a successful build from Maven Central.

If a plugin exists only in `company-build-tools`, adding that URL to `<repositories>` **without declaring the corresponding plugin repository** typically will not fix downloading that plugin.

Conversely, if `business-client` resides only in `company-libraries`, adding `<pluginRepositories>` pointing to a plugin repository will not make application dependencies discoverable.

## 6. Same server for both purposes: do you need to declare it twice?

**Yes, if you want a specific remote repository to participate in both resolution lists and no other mechanism such as a mirror/centralized configuration already handles it.** For example, when the same Maven repository manager serves both libraries and plugins:

~~~xml
<repositories>
    <repository>
        <id>team-maven</id>
        <url>https://repo.example.org/repository/maven-all</url>
    </repository>
</repositories>

<pluginRepositories>
    <pluginRepository>
        <id>team-maven</id>
        <url>https://repo.example.org/repository/maven-all</url>
    </pluginRepository>
</pluginRepositories>
~~~

The two blocks share the **same URL and same ID, yet belong to two distinct list types**. That is valid; do not confuse it with declaring two repositories with duplicate IDs in the **same** effective list.

Why duplicate the details? Because these are **two separate places Maven searches**. A single physical repository can store all kinds of artifacts, yet when resolving project dependencies Maven consults the repositories list, and when resolving plugins Maven consults plugin repositories.

In enterprises, you do not necessarily want to repeat this configuration across hundreds of POMs. A **repository manager + mirror in user/global settings** is usually appropriate to centralize URLs, access control, and caching. Always verify actual mirror behavior rather than claiming every `mirrorOf` configuration behaves identically to individual declarations.

## 7. Runnable Java 17 hands-on: seeing both artifact types

To demonstrate without needing a real private repository, we create an application using **Commons Lang** as a dependency and **Compiler/Surefire/Exec Plugins** as build tools. These artifacts are on Maven Central, so it can run with Maven/JDK 17+ and suitable network access.

### 7.1. Project structure

~~~text
repository-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/example/App.java
    └── test/
        └── java/example/AppTest.java
~~~

This exercise uses default Maven Central. **Do not add `repo.example.org` URLs to this POM**, because that is a fake URL and can make resolution fail or slow down.

### 7.2. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example</groupId>
    <artifactId>repository-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <mainClass>example.App</mainClass>
                    <classpathScope>runtime</classpathScope>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Analyzing the artifacts to download:

- `commons-lang3`: project dependency with default `compile` scope; Maven consults project repositories.
- `junit-jupiter`: project dependency with `test` scope; Maven also consults project repositories when resolving test dependencies.
- `maven-compiler-plugin`, `maven-surefire-plugin`, `exec-maven-plugin`: **Maven plugins** located by Maven via plugin repositories.
- Dependencies **of the plugins themselves** needed for plugin execution belong to the plugin realm's resolution, distinct from the app's runtime dependencies.

For reproducible builds, the example pins critical plugin versions. Different Maven versions may carry different Super POM/lifecycle defaults; declaring explicit versions reduces risks from unpinned plugin versions.

### 7.3. `src/main/java/example/App.java`

~~~java
package example;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String title(String source) {
        return StringUtils.capitalize(StringUtils.trimToEmpty(source));
    }

    public static void main(String[] args) {
        System.out.println(title("  maven repositories  "));
    }
}
~~~

Main code uses `StringUtils`, so `commons-lang3` must be present on the application's compile classpath and runtime classpath. Maven does not "inject the compiler plugin into the code" just because the compiler plugin was downloaded to compile.

### 7.4. `src/test/java/example/AppTest.java`

~~~java
package example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsTitle() {
        assertEquals("Maven repositories", App.title("  maven repositories  "));
    }

    @Test
    void handlesNull() {
        assertEquals("", App.title(null));
    }
}
~~~

Surefire Plugin runs JUnit tests, while the `junit-jupiter` dependency supplies the needed API/test engine. **The Surefire plugin and the JUnit library serve different roles**: `<build><plugins>` selects the execution tool; `<dependencies>` selects the library used by test code.

### 7.5. Build and run

In the directory containing the POM:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp exec:java
~~~

With the files above and a compatible Maven/JDK, Maven compiles Java 17 code, runs the two tests, and builds the JAR. The second command uses Exec Plugin, configured with `classpathScope=runtime`, to run the app with Commons Lang on the classpath.

**The single line printed by `App.main`:**

~~~text
Maven repositories
~~~

This is the application's stdout, not the entire Maven log. Maven also prints plugin messages and build info. Do not run `java -cp target/classes example.App` to prove Maven runtime is broken, because that command **does not manually add the Commons Lang dependency** to the classpath.

### 7.6. Viewing the dependencies Maven selected

Run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

This command **invokes a Maven plugin**, yet the content it analyzes is the **project dependency graph**. Expected output includes `commons-lang3`, `junit-jupiter`, and transitive test dependencies. Do not be surprised when plugins like Compiler, Surefire, or Exec **do not appear as regular project dependencies** in this tree: they are declared/resolved as plugins.

Conversely, the POM lists plugins in `<build><plugins>`. Do not assume Maven failed to download or execute them merely because they do not appear in the application dependency tree.

## 8. Why is Maven Central available even when the POM declares no repositories?

Maven constructs the **effective POM** from the project POM, parent POMs, Super POM, and active profiles. The Super POM normally includes a Maven Central declaration in both:

~~~xml
<repositories>
    <repository>
        <id>central</id>
        <!-- Central URL configured by Maven/Super POM -->
    </repository>
</repositories>
~~~

and:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>central</id>
        <!-- Central URL configured by Maven/Super POM -->
    </pluginRepository>
</pluginRepositories>
~~~

Both snippets above are **structural explanation excerpts**, not declarations to copy directly since comments stand in for URLs. Maven Central has the official address `https://repo.maven.apache.org/maven2`, though the effective URL can be altered by Maven configuration, settings, or mirrors.

Inspect the effective model of the practice project:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

In the resulting file, check both `<repositories>` **and** `<pluginRepositories>`. If a mirror for `central` is active, the effective POM may still show the original ID while actual requests go to the mirror URL. Thus, the effective POM shows the **lists in the model**, not necessarily the final proof of network endpoints.

Maven Central can host both dependencies and plugins, yet that does not erase the boundary between the two repository types in Maven.

## 9. Settings profiles: declaring repositories by environment

Not every internal URL should be committed to every POM. Environment-dependent details can live in `~/.m2/settings.xml` or a CI-supplied settings file passed with `-s`.

Example **settings.xml** using an active profile:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>team-repositories</id>

            <repositories>
                <repository>
                    <id>team-libraries</id>
                    <url>https://repo.example.org/repository/libraries</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>

            <pluginRepositories>
                <pluginRepository>
                    <id>team-build-plugins</id>
                    <url>https://repo.example.org/repository/plugins</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </pluginRepository>
            </pluginRepositories>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>team-repositories</activeProfile>
    </activeProfiles>
</settings>
~~~

The `repo.example.org` URLs are examples; this configuration **cannot be used to run the practice project until the URLs are replaced with real repositories**. In internal projects, this profile is only used if actually active, e.g., via `<activeProfiles>` or another activation rule.

A settings profile supports only an environment-related subset of elements: `repositories`, `pluginRepositories`, `properties`, and `activation`. Do not copy `<build><plugins>` verbatim from a POM into a settings profile expecting Maven to accept it.

**Distinction:**

- Configuration in the **POM** travels with the source, making it convenient for recipients to know project-specific repositories.
- Configuration in **settings.xml** is managed by the user/CI, fitting repository managers, mirrors, network, credentials, and organizational policies.
- Repository configuration in settings can apply across multiple projects, but without matching settings in CI, builds are not guaranteed to be reproducible.

To specify settings for a single run:

~~~bash
mvn -B -ntp -s path/to/settings.xml clean verify
~~~

Do not commit a settings file containing real tokens to Git. If sharing a template, use environment variables and secure secret-injection instructions.

## 10. Mirroring: one URL standing in for multiple repositories

In enterprises, mirrors are often the preferred mechanism to route Maven connections through a centralized repository manager instead of letting each POM dictate endpoints.

Example settings snippet:

~~~xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>external:*</mirrorOf>
        <url>https://repo.example.org/repository/maven-group</url>
    </mirror>
</mirrors>
~~~

`external:*` applies to repositories outside file/localhost per Maven mirror syntax, so Maven can route many remote repositories through the mirror even when initially declared in the project POM.

Meaning:

1. Maven builds the effective repository and plugin repository lists.
2. Before making a remote request, Maven evaluates mirror rules.
3. If a mirror matches, requests go through the **mirror's** URL and ID, not necessarily the original repository's URL.
4. The repository manager receives the request and can proxy/cache or route to hosted repositories based on its own configuration.

`<mirrorOf>*</mirrorOf>` has a broader scope, including repositories you may want to keep separate for integration tests or local file repositories. `external:*` is often more suitable when targeting remote external repositories, though exceptions and internal policies must still be verified. For example:

~~~xml
<mirrorOf>external:*,!special-integration-repo</mirrorOf>
~~~

The ID `special-integration-repo` is excluded from the mirror group in the example. `mirrorOf` syntax is a selector expression matching repositories **by ID/rule**, not by URL path.

**Key takeaway:** A mirror can affect **both dependency and plugin resolution** whenever the corresponding repositories match. This differs from adding an entry only in `<repositories>`.

### A mirror does not automatically merge repository contents

Maven does not automatically merge contents from multiple remote repositories just because they point to one `mirror`. The repository manager behind the mirror URL must be configured to serve the required artifacts. If the mirror hosts libraries yet lacks company plugins, enabling the mirror for all remote repositories can break plugin resolution.

Verify whether your company's repository manager proxies Maven Central and appropriate hosted repositories; avoid "fixing" issues by adding an uncontrolled HTTP repository to the POM.

## 11. Credentials by repository ID and mirror ID

Repository URLs may require authentication. Maven uses `<servers>` in settings to bind credentials to the ID of the endpoint Maven actually selects.

Example section in `settings.xml`:

~~~xml
<servers>
    <server>
        <id>team-libraries</id>
        <username>${env.MAVEN_LIB_USER}</username>
        <password>${env.MAVEN_LIB_TOKEN}</password>
    </server>

    <server>
        <id>team-build-plugins</id>
        <username>${env.MAVEN_PLUGIN_USER}</username>
        <password>${env.MAVEN_PLUGIN_TOKEN}</password>
    </server>
</servers>
~~~

This is a **configuration template**; environment variables must be supplied by CI or the user per security policy. Maven supports `env.*` interpolation in settings where appropriate. Even when two repositories share credentials, follow least privilege and do not use a token with deploy permissions when only read access is needed.

When the mirror `company-mirror` replaces an original repository, credentials usually must match the **mirror ID**:

~~~xml
<servers>
    <server>
        <id>company-mirror</id>
        <username>${env.MAVEN_MIRROR_USER}</username>
        <password>${env.MAVEN_MIRROR_TOKEN}</password>
    </server>
</servers>
~~~

If only server ID `central` exists, yet Maven actually connects to `company-mirror`, do not expect `central`'s credentials to be used automatically. ID is the logical binding mechanism while URL is the endpoint; **secrets are not matched by hostname alone**.

**Note on newer Maven:** Maven versions supporting credential origin binding (scheme, host, port) also validate the allowed host scope, not just matching IDs. When using Maven 3.10+/4.0, consult the Settings Reference regarding `repositoryOrigins` and how to enable strict mode; do not broaden origins recklessly to bypass the safeguard.

Never print token values into logs, never commit settings containing passwords/tokens, and do not pass `-Dpassword=...secret...` if there is a risk of exposure via shell history or process listings.

## 12. Metadata: why does Maven need more than a JAR file?

Maven repositories store artifacts and metadata to support resolution. Example structure:

~~~text
repository/
└── org/
    └── apache/
        └── commons/
            └── commons-lang3/
                ├── maven-metadata.xml
                └── 3.14.0/
                    ├── commons-lang3-3.14.0.pom
                    └── commons-lang3-3.14.0.jar
~~~

The diagram only illustrates layout; real repositories can hold checksums/signatures and many versions. Maven uses an artifact's **POM** to find transitive dependencies, rather than downloading just the JAR and guessing accompanying libraries.

`maven-metadata.xml` supports metadata tasks such as version/snapshot discovery, plugin prefixes, and update policies. Metadata files exist at different levels: by `groupId`, by `artifactId`, or by `version`.

### 12.1. Plugin prefix mapping requires group-level metadata

The shorthand command:

~~~bash
mvn compiler:compile
~~~

uses the `compiler` prefix to locate `org.apache.maven.plugins:maven-compiler-plugin`. When invoking a custom plugin by prefix alone, Maven may need **plugin prefix metadata** in the repository—named `maven-metadata.xml` at the plugin's `groupId` path—to map prefix → `artifactId`.

Example *illustrative structure*:

~~~xml
<metadata>
    <groupId>com.example.build</groupId>
    <plugins>
        <plugin>
            <name>Quality Plugin</name>
            <prefix>quality</prefix>
            <artifactId>quality-maven-plugin</artifactId>
        </plugin>
    </plugins>
</metadata>
~~~

This is group-level metadata for plugin prefix discovery, **not an application POM**. Maven searches its configured plugin groups; `<pluginRepositories>` provides remote repositories for plugin metadata/artifacts, while `pluginGroups` in settings tells Maven which other **groupIds** to search for prefixes when running commands like `mvn quality:audit`.

### 12.2. If a plugin prefix is not found

The message may resemble:

~~~text
No plugin found for prefix 'quality' in the current project
and in the plugin groups ...
~~~

For a custom plugin, there are three things to check:

1. Do the plugin artifact and prefix metadata actually exist in an effective plugin repository?
2. Is the plugin's `groupId` searched by Maven, or is the plugin already declared in the POM?
3. Can you invoke the **full coordinates** instead of relying on prefix only, to distinguish prefix lookup failure from artifact resolution failure?

Full goal form:

~~~bash
mvn com.example.build:quality-maven-plugin:1.4.0:audit
~~~

This command is **illustrative** for a hypothetical plugin; if the plugin/goal does not exist, it will fail as expected. Specifying full `groupId:artifactId:version:goal` avoids the metadata prefix lookup step, **yet still requires resolving the plugin artifact** from plugin repositories and having the corresponding goal.

## 13. `pluginGroups` is not `pluginRepositories`

Settings can declare:

~~~xml
<pluginGroups>
    <pluginGroup>com.example.build</pluginGroup>
</pluginGroups>
~~~

This instructs Maven to inspect the `groupId` `com.example.build` when looking up plugin prefixes. It **does not add a repository URL**, does not download plugins in place of `<pluginRepositories>`, and does not automatically execute goals in the project.

Distinguishing the three settings:

| Setting | Job |
| --- | --- |
| `pluginGroups` | Which `groupId`s Maven searches when you invoke a goal by prefix |
| `pluginRepositories` | Which repositories Maven searches for plugin artifacts and metadata |
| `build.plugins` | Which plugins the project uses, with what version/configuration/execution |

You can have the right plugin repository yet still get `No plugin found for prefix` because the `groupId` is not in the search groups or prefix metadata does not exist. Conversely, having the right `pluginGroups` with a wrong plugin repository URL still fails to download the artifact.

Do not swap `pluginRepositories` for `pluginGroups` to fix `PluginResolutionException`.

## 14. Do plugin dependencies belong to `repositories`?

This is a frequent point of confusion. A Maven plugin may require libraries **for the plugin itself** to run a goal. For instance, Compiler Plugin, Surefire, or an internal plugin can have its own transitive dependencies.

In general:

- Maven resolves the plugin artifact from **plugin repositories**.
- Maven resolves **plugin dependencies** for the plugin realm via plugin resolution mechanisms, using repositories appropriate for plugins.
- Project dependencies are resolved from **project repositories** according to their scope, graph, and policies.
- A plugin goal may be designed specifically to resolve **project dependencies**—in which case that plugin may interact with the project repositories list to perform its job. This **does not erase** the boundary between plugin artifact resolution and project dependency resolution.

For example, Maven Dependency Plugin is a **plugin**, yet its `dependency:tree` goal displays **project dependencies**. A plugin analyzing/downloading project dependencies does not mean the plugin artifact itself was originally downloaded from `<repositories>`.

If an error log explicitly reports a **plugin dependency** failed to resolve, inspect the plugin artifact/POM, plugin repositories, endpoint permissions, and plugin transitive dependencies. Do not blindly change project dependency scopes.

## 15. Release, Snapshot, and repository access policies

Both repository entry types support common policies:

~~~xml
<releases>
    <enabled>true</enabled>
    <updatePolicy>daily</updatePolicy>
    <checksumPolicy>warn</checksumPolicy>
</releases>
<snapshots>
    <enabled>false</enabled>
</snapshots>
~~~

Meaning:

- `releases.enabled`: is the repository used for release artifacts?
- `snapshots.enabled`: is the repository used for SNAPSHOT artifacts?
- `updatePolicy`: Maven checks updates on `always`, `daily`, `interval:X`, or `never` per Maven rules.
- `checksumPolicy`: how to handle missing or mismatched checksums; can be `fail`, `warn`, or `ignore`.

If a project uses a **snapshot dependency**, yet `<repositories>` disables snapshots, that dependency may fail to download. If a **Maven plugin** has version `1.4.0-SNAPSHOT`, you must check the snapshot policy of **plugin repositories**, not just `repositories`.

Do not assume that because "a plugin has artifact type JAR", plugin snapshots follow the policy of project dependency repositories. Check the right repository type and the right plugin version.

Be careful with `updatePolicy=never`: metadata can change over time, especially for snapshots. `mvn -U` is often used to ask Maven to re-check snapshots/negative caches via supported mechanisms, yet it **cannot fix wrong URLs, wrong credentials, wrong mirrors, or nonexistent dependencies**.

## 16. The local repository is a shared cache, not two separate default directories

Maven's local repository typically resides at `~/.m2/repository`. Both project dependency JARs and plugin JARs are cached there under the GAV coordinate layout.

Example:

~~~text
~/.m2/repository/
├── org/apache/commons/commons-lang3/3.14.0/
├── org/junit/jupiter/junit-jupiter/5.11.4/
├── org/apache/maven/plugins/maven-compiler-plugin/3.13.0/
└── org/codehaus/mojo/exec-maven-plugin/3.5.0/
~~~

This is **one logical local repository** by default, not `~/.m2/dependencies` and `~/.m2/plugins`. The two remote repository lists tell Maven **where to download each artifact type** when needed; once resolved, they still share the machine's cache/repository metadata system.

Because of caching, you might see a plugin succeed on a laptop despite missing plugin repository configuration, because the artifact was downloaded previously. On a clean CI runner or under `mvn -o`, the issue surfaces immediately. When debugging "only one machine fails", inspect the local repository, plugin versions, and settings, **without wiping the entire cache unnecessarily**.

## 17. Diagnostics: dependencies download, yet a plugin fails

Scenario: the project fetches `business-client`, yet `mvn verify` stops at a custom plugin goal.

The message often looks like:

~~~text
Plugin com.example.build:quality-maven-plugin:1.4.0
or one of its dependencies could not be resolved
~~~

Steps:

1. **Read the exact plugin coordinates** in the error: `groupId`, `artifactId`, `version`.
2. Inspect `<build><plugins>`/`<pluginManagement>` and `help:effective-pom`: is the right plugin declared with the right version?
3. Check effective `<pluginRepositories>` (POM, parent, settings profiles, and Super POM), not just `<repositories>`.
4. If mirrors exist, check which mirror ID/URL Maven actually uses.
5. If login is needed, check `servers.server.id` against the repository/mirror ID; never print passwords.
6. Verify the plugin artifact exists in the real repository with valid packaging/descriptor.
7. If the plugin artifact exists yet a **plugin dependency** is missing, read the cause chain and corresponding repository manager/logs.
8. Re-run after fixing the right URL/permission/version, without trying untrusted repositories until one "happens to download".

Do not change all dependency scopes or upgrade the JDK when the failure happens **before compilation** because Maven could not download the Compiler Plugin. A plugin resolution failure is a build tooling issue, not necessarily a Java code issue.

## 18. Diagnostics: plugins run, yet an application dependency fails to download

Scenario: `maven-compiler-plugin` downloaded fine, yet the build reports:

~~~text
Could not resolve dependencies for project ...
Could not find artifact com.example.internal:business-client:jar:1.2.0
~~~

Steps:

1. Identify the **dependency coordinates** and version in `<dependencies>`.
2. Use `help:effective-pom` to verify project dependencies, dependency management, and repositories after inheritance/profiles.
3. Check effective `<repositories>` and release/snapshot policies.
4. Check mirrors and matching server credentials, including host/origin where supported by your Maven version.
5. Verify whether the artifact/POM itself has actually been published to the repository manager.
6. If the artifact **exists under a different version**, fix the version or publish the right artifact per workflow; do not enter arbitrary URLs.
7. For 401/403, distinguish missing authentication from insufficient permissions; for TLS errors, fix certificates/truststore properly instead of disabling verification.
8. Even if plugins run successfully, do not treat that as proof that `repositories` is right. Central/plugin repositories may be working independently.

`Could not find artifact` can also come from metadata, negative caching, a partial mirror, or a dependency's POM referencing an unavailable artifact. Read the full message before concluding.

## 19. Diagnostics: plugin prefix command is not recognized

Example:

~~~bash
mvn quality:audit
~~~

If Maven reports `No plugin found for prefix 'quality'`, possible causes include:

- The plugin is not declared in the current POM and Maven cannot infer the prefix from default groups.
- `com.example.build` is not yet in `<pluginGroups>` in settings (when using an internal plugin).
- Metadata mapping `quality → quality-maven-plugin` is missing/undownloadable in plugin repositories.
- The plugin repository/mirror denies access or the artifact does not exist.
- The declared prefix differs from the name you typed.

To separate **prefix mapping** from **artifact resolution**, try the full goal (only with an actual plugin/goal provided by your organization):

~~~bash
mvn com.example.build:quality-maven-plugin:1.4.0:audit
~~~

If full coordinates resolve while `quality:audit` does not, focus on plugin groups/prefix metadata. If neither downloads the plugin, focus on `pluginRepositories`, mirrors, URLs, credentials, and the artifact.

Some plugins have versions/goals declared in the POM, yet prefix lookup can still depend on context; do not infer a single root cause from a short error line.

## 20. Repository order and the impact of settings

In real Maven configurations, repositories can come from several places:

- User/global `settings.xml` and active profiles.
- Current project POM and profiles.
- Parent POMs and Super POM.
- POMs of dependencies along the resolution path, depending on build/resolver rules.

Maven has a defined repository selection order; sharing an ID between settings and a POM may follow precedence/override rules that differ from declaring duplicate IDs in the same source. **Do not try to guess which repository "wins" just by which appears first in a single file**, because mirrors and effective settings also participate.

Commands to inspect:

~~~bash
mvn -B -ntp help:active-profiles
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp help:effective-settings
~~~

If CI uses custom settings:

~~~bash
mvn -B -ntp -s path/to/ci-settings.xml help:active-profiles
mvn -B -ntp -s path/to/ci-settings.xml help:effective-pom -Doutput=ci-effective-pom.xml
mvn -B -ntp -s path/to/ci-settings.xml help:effective-settings
~~~

**Security:** effective settings may contain internal URLs, server details, and usernames. Although some outputs mask passwords by default, always review before sharing and do not enable flags that reveal passwords.

If you genuinely need to see which host Maven connects to, you can use debug logging `mvn -X ...` in an authorized environment, yet redact sensitive data before posting to issues or public docs.

## 21. Do not confuse download with deploy

`<repositories>` and `<pluginRepositories>` describe **sources for Maven to download/resolve** artifacts for building. They are **not** how you declare the target repository for `mvn deploy`.

The project's artifact upload target is usually specified via `<distributionManagement>`:

~~~xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
    <snapshotRepository>
        <id>team-snapshots</id>
        <url>https://repo.example.org/repository/snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is just an **illustrative POM snippet**; do not run deploy against the fake URL. Upload credentials must match the right server ID in settings and the account must have deploy permission. `mvn install` puts artifacts in the local repository, whereas `mvn deploy` publishes to the remote repository per deploy configuration.

For an **organization-developed Maven plugin**, the plugin itself is also an artifact published via the corresponding Maven workflow. When consumers download that plugin, the plugin's download source is `pluginRepositories`, not the consumer's `distributionManagement`.

## 22. Permission boundaries and safety when choosing repositories

Adding a remote repository is not merely changing a URL to make a build run. A repository is a **source of executable code** in the form of libraries and plugins. A plugin is even executed by Maven during the build; therefore, supply-chain risks require special attention.

Principles:

1. **Prefer Maven Central and organization-controlled repository managers**; never add forum URLs just because an artifact is missing.
2. **Use HTTPS only** and configure TLS/truststore properly; never disable certificate verification to bypass errors.
3. **Control plugin versions** and upgrade reasons; plugins are code executed on machines/runners.
4. **Separate read/write permissions** on tokens: build jobs usually need only read access to dependencies/plugins, while publish jobs need separate write permission.
5. **Never place credentials in POMs**, `https://user:token@...` URLs, or committed scripts.
6. **Be cautious with snapshots**: they can change over time and lead to non-reproducible builds.
7. **Do not set `checksumPolicy` to `ignore` just to silence integrity warnings** without understanding the artifact source.
8. **Review `mirrorOf`**: broad mirrors send many requests to one endpoint; that endpoint must be controlled and serve both dependencies and plugins.
9. **Pay attention to repository IDs and credential scopes** in newer Maven versions; matching IDs do not mean tokens should be sent to another host.
10. **Verify real artifacts**: a passing Maven build is necessary, not sufficient proof that a dependency/plugin is safe; combine provenance, checksums/signatures, and source control policies.

When using internal plugins, operators should manage plugin release workflows just like regular libraries, including versioning, binary compatibility, testing, and rollback. A silently upgraded plugin can change the entire build behavior even when application source code has not changed.

## 23. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "`repositories` is enough for both libraries and plugins." | Maven maintains a separate plugin repositories list; if a plugin exists only in an internal repo, ensure it is in plugin resolution |
| "`pluginRepositories` is only for developing Maven plugins." | It is needed whenever **any project must download a Maven plugin** from a non-default source |
| "Having the same URL in both is pointless duplication." | A single remote can participate in two distinct resolution lists |
| "`build.plugins` adds the plugin download URL." | `build.plugins` specifies plugin/version/execution; where to find plugins is decided by plugin repositories/mirrors |
| "`dependencyManagement` adds a repository." | It manages project dependencies, not download sources |
| "`pluginManagement` is a plugin repository." | It manages plugin versions/configurations, not URLs |
| "Plugin artifacts must appear in the project's `dependency:tree`." | Plugins have their own realm/resolution; the project dependency tree is not a list of Maven plugins |
| "Central only serves libraries, not plugins." | Central holds both; the Super POM normally declares Central for both purposes |
| "Adding a mirror only redirects dependency downloads." | Matching mirrors can apply to plugin repository requests as well |
| "One `<server>` matching any hostname is enough." | Credentials bind by repository/mirror ID and are origin-restricted in newer Maven |
| "`pluginGroups` tells Maven the plugin URL." | It lists `groupId`s to scan for prefixes; URLs come from plugin repositories |
| "`distributionManagement` is used to download dependencies." | It primarily defines where to **deploy/publish** artifacts |
| "A passing offline build proves the repository URL is right." | The local cache may already hold every artifact; test in a clean/controlled environment when diagnosing |
| "If Maven downloads plugins, dependencies will definitely download too." | The two processes use different repository lists and policies |

## 24. Self-check exercises with answers

1. **A project wants to use `com.example.internal:business-client:1.2.0` available only in a private repo. What should be declared?**  
   **Answer:** An appropriate repository in `<repositories>` or an organization-provided settings profile/mirror. Also declare the actual dependency in `<dependencies>`.

2. **A project uses `com.example.build:quality-maven-plugin:1.4.0` available only in a private plugin repo. What should be declared?**  
   **Answer:** The plugin in `<build><plugins>` (or direct goal invocation), and the repo hosting the plugin must be in effective `<pluginRepositories>` (or served by a matching mirror).

3. **One URL `https://repo.example.org/repository/maven-all` hosts both libraries and plugins. Can the same URL be used in both elements?**  
   **Answer:** Yes. They represent two distinct logical resolution lists.

4. **Why can a project declaring no repositories still build using Commons Lang and Compiler Plugin?**  
   **Answer:** Maven Central is usually in the Super POM for both dependency and plugin resolution, unless altered by other configuration.

5. **In `dependency:tree`, Maven Compiler Plugin does not appear—does that mean it did not run?**  
   **Answer:** No. That tree mainly describes project dependencies; plugins are managed in the build section.

6. **Does adding `<pluginRepositories>` automatically trigger the `quality` plugin?**  
   **Answer:** No. You still need to declare/invoke a real plugin and goal.

7. **Plugin prefix lookup fails, yet invoking the goal by full coordinates works. What do you suspect?**  
   **Answer:** Plugin group/prefix metadata or prefix invocation, not necessarily a missing plugin artifact.

8. **A server has ID `company-mirror`; the mirror replaces `central`. Which ID should credentials bind to?**  
   **Answer:** Typically `company-mirror`, i.e., the ID of the endpoint Maven actually connects to.

9. **A plugin version `2.0-SNAPSHOT` fails to download. Which policy should you check?**  
   **Answer:** Snapshot policy in effective **plugin repositories** or mirrors; not just project `repositories`.

10. **Does `mvn -o` succeeding prove the repo URL is online?**  
    **Answer:** No. Offline mode only uses required artifacts already present in the local repository.

11. **To publish release artifacts to a remote, should you add `distributionManagement` or `pluginRepositories`?**  
    **Answer:** `distributionManagement` or the corresponding deploy mechanism; `pluginRepositories` is for downloading plugins.

12. **Where is Maven Dependency Plugin downloaded from, and what does it analyze when running `dependency:tree`?**  
    **Answer:** The plugin itself resolves via plugin repositories, whereas the `tree` goal analyzes the project dependency graph.

13. **A plugin fails to download while project dependencies resolve fine. Will changing `compile` scope to `runtime` fix the root cause?**  
    **Answer:** No. Project dependency scopes do not fix a plugin repository's URL or permissions.

14. **If all requests go through a mirror yet a private plugin is missing from the proxy group, what should you do?**  
    **Answer:** Ask the repository manager administrators to provide the plugin or adjust allowed mirror rules; do not add untrusted URLs to bypass controls.

15. **Can you commit a token in `pom.xml` because the repository ID is internal-only?**  
    **Answer:** No. Credentials must be managed through settings/secret stores with least privilege.

## 25. Configuration and diagnostics checklist

- [ ] Determined whether the artifact to resolve is a **project dependency** or a **Maven plugin**.
- [ ] Project dependencies are declared in `<dependencies>`, plugins in `<build><plugins>` or appropriate goal invocations.
- [ ] Distinguished `repositories` and `pluginRepositories`; if sharing a repo, configured it to participate in both lists or ensured the mirror actually serves both.
- [ ] Checked Maven Central/Super POM, parent, profiles, and effective settings.
- [ ] Verified exact URL, repository ID, and release/snapshot policies.
- [ ] If mirrors are present, checked `mirrorOf` and the actual endpoint, not just POM IDs/URLs.
- [ ] If authentication is used, `servers.server.id` matches the repository/mirror ID Maven uses and the token has proper scope.
- [ ] Checked plugin prefix/metadata and `pluginGroups` if invoking plugins by prefix.
- [ ] Confirmed explicit plugin version and that the plugin artifact/goal actually exist.
- [ ] Distinguished **plugin dependencies** from **project dependencies**.
- [ ] Inspected `help:effective-pom`, `help:effective-settings`, and active profiles in the right context.
- [ ] Tested a clean build with proper settings/CI flags rather than relying entirely on local cache.
- [ ] Reviewed logs, ensuring no passwords/tokens or sensitive internal hosts are exposed publicly.
- [ ] Distinguished repositories for **downloading** from `distributionManagement` for **deploying**.

## Official Maven documentation

- [Apache Maven — POM Reference: Repositories and Plugin Repositories](https://maven.apache.org/pom.html): syntax, release/snapshot policy, `pluginRepositories`, and Super POM configuration.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local repositories and how Maven retrieves dependencies.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): settings profiles, `repositories`, `pluginRepositories`, `servers`, mirrors, and credential origin scope.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `external:*`, ID/URL, and mirror resolution.
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): plugin coordinates, version, and `<build><plugins>` placement.
- [Apache Maven — Introduction to Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html): `pluginGroups`, prefix, and metadata mechanism.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): metadata at group/artifact/version levels and plugin prefix mapping.
- [Apache Maven — Guide to Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html): repository precedence, effective POM/settings, and mirrors.

**Conclusion:** `<repositories>` answers "**where does application/test code get its dependencies?**", while `<pluginRepositories>` answers "**where does Maven get its build tools?**". Both artifact kinds can reside on the same server, even at the same URL, yet Maven uses **two separate repository resolution groups**. Check the right group, the right ID/mirror, and the right permissions before editing the POM; do not confuse artifact download URLs with `distributionManagement` configuration for publishing artifacts.
